"""Esegue i gruppi di prove locali qualificati, in processi con dati separati."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, ExitStack
from dataclasses import dataclass
import json
import os
import runpy
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest

RADICE = Path(__file__).resolve().parents[1]
# Ogni gruppo qui sotto è stato esaminato prima di abilitare il parallelismo.
GRUPPI = {
    "web-sorgenti": ("prove_accessibilita_web", "prove_cornice_web"),
    "versioni": ("prove_versioni",),
    "storico": ("prove_storico_jellyfin",),
    "ripristino": ("prove_ripristino",),
    "sqlite": ("prove_archivio_db",),
}
PROVE_AUTONOME = {"prove.prove_archivio_db"}
RAPIDI = ("web-sorgenti", "versioni")
VARIABILI_SISTEMA = {
    "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "PATH", "PATHEXT", "COMSPEC",
    "LANG", "LC_ALL", "LC_CTYPE", "TZ",
}
SCADENZA_SECONDI = 90

# Il processo aspetta l'assegnazione al contenitore prima di importare le prove.
AVVIO_FIGLIO = """
import runpy
import sys
if sys.stdin.buffer.read(1) != b'1':
    raise SystemExit(2)
script = sys.argv.pop(1)
runpy.run_path(script, run_name='__main__')
"""


@contextmanager
def _job_windows():
    """Un Job Object termina tutti i processi associati quando si chiude."""
    import ctypes as c
    from ctypes import wintypes as w

    class LimitiBase(c.Structure):
        _fields_ = [
            ("tempo_processo", c.c_longlong), ("tempo_job", c.c_longlong),
            ("flag", w.DWORD), ("memoria_min", c.c_size_t), ("memoria_max", c.c_size_t),
            ("processi", w.DWORD), ("affinita", c.c_size_t),
            ("priorita", w.DWORD), ("pianificazione", w.DWORD),
        ]

    class LimitiEstesi(c.Structure):
        _fields_ = [
            ("base", LimitiBase), ("contatori_io", c.c_ulonglong * 6),
            ("limite_processo", c.c_size_t), ("limite_job", c.c_size_t),
            ("picco_processo", c.c_size_t), ("picco_job", c.c_size_t),
        ]

    api = c.WinDLL("kernel32", use_last_error=True)
    api.CreateJobObjectW.argtypes = (c.c_void_p, w.LPCWSTR)
    api.CreateJobObjectW.restype = w.HANDLE
    api.SetInformationJobObject.argtypes = (w.HANDLE, c.c_int, c.c_void_p, w.DWORD)
    api.AssignProcessToJobObject.argtypes = (w.HANDLE, w.HANDLE)
    api.OpenProcess.argtypes = (w.DWORD, w.BOOL, w.DWORD)
    api.OpenProcess.restype = w.HANDLE
    api.CloseHandle.argtypes = (w.HANDLE,)
    job = api.CreateJobObjectW(None, None)
    if not job:
        raise c.WinError(c.get_last_error())
    try:
        limiti = LimitiEstesi()
        limiti.base.flag = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not api.SetInformationJobObject(job, 9, c.byref(limiti), c.sizeof(limiti)):
            raise c.WinError(c.get_last_error())

        def assegna(pid):
            processo = api.OpenProcess(0x0101, False, pid)  # PROCESS_SET_QUOTA | PROCESS_TERMINATE
            if not processo:
                raise c.WinError(c.get_last_error())
            try:
                if not api.AssignProcessToJobObject(job, processo):
                    raise c.WinError(c.get_last_error())
            finally:
                api.CloseHandle(processo)

        yield assegna
    finally:
        api.CloseHandle(job)


def _ambiente(cartella):
    ambiente = {k: v for k, v in os.environ.items() if k.upper() in VARIABILI_SISTEMA}
    for variabili, nome in [
        (("HOME", "USERPROFILE"), "profilo"), (("APPDATA",), "roaming"),
        (("LOCALAPPDATA",), "locale"), (("PROGRAMDATA", "ALLUSERSPROFILE"), "condivisi"),
        (("TEMP", "TMP", "TMPDIR"), "temporanei"),
        (("XDG_CONFIG_HOME",), "config"), (("XDG_CACHE_HOME",), "cache"),
        (("XDG_DATA_HOME",), "dati"),
    ]:
        percorso = cartella / nome
        percorso.mkdir()
        ambiente.update(dict.fromkeys(variabili, str(percorso)))
    return ambiente


def _esegui_processo(cartella, comando, scadenza):
    ambiente = _ambiente(cartella)
    with ExitStack() as stack:
        log = stack.enter_context((cartella / "prove.log").open("wb"))
        assegna = stack.enter_context(_job_windows()) if os.name == "nt" else None
        processo = subprocess.Popen(
            comando, stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT,
            cwd=cartella, env=ambiente, start_new_session=os.name != "nt",
        )
        try:
            if assegna:
                assegna(processo.pid)
            processo.stdin.write(b"1")
            processo.stdin.close()
            try:
                return processo.wait(timeout=scadenza), False
            except subprocess.TimeoutExpired:
                return None, True
        finally:
            # Pulizia anche se il processo principale è terminato lasciando un figlio.
            stack.close()
            if os.name != "nt":
                try:
                    os.killpg(processo.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            if processo.poll() is None:
                processo.kill()
            processo.wait()
            processo.stdin.close()


@dataclass
class Esito:
    gruppo: str
    moduli: tuple
    secondi: float
    codice: int | None = None
    stato: str = "errore"
    prove: list | None = None
    saltate: list | None = None
    motivo: str | None = None


def _esegui_gruppo(cartella, nome):
    radice = cartella / nome
    radice.mkdir()
    moduli = tuple("prove." + modulo for modulo in GRUPPI[nome])
    dettagli = radice / "risultato.json"
    comando = [sys.executable, "-IBu", "-X", "utf8", "-c", AVVIO_FIGLIO, str(Path(__file__).resolve()),
               "--figlio", str(dettagli), *moduli]
    iniziato = time.perf_counter()
    esito = Esito(nome, moduli, 0)
    try:
        esito.codice, scaduto = _esegui_processo(radice, comando, SCADENZA_SECONDI)
        if scaduto:
            esito.stato = "scaduto"
        elif dettagli.is_file():
            rapporto = json.loads(dettagli.read_text(encoding="utf-8"))
            esito.prove = rapporto["prove"]
            esito.saltate = rapporto["saltate"]
            if esito.codice == 0 and len(esito.prove) > len(esito.saltate):
                esito.stato = "passato"
            elif not esito.prove or len(esito.saltate) == len(esito.prove):
                esito.motivo = "Nessuna prova completata"
        else:
            esito.motivo = "Rapporto del processo assente"
    except (OSError, ValueError, KeyError) as errore:
        esito.motivo = f"Errore dell'esecutore ({type(errore).__name__}): {errore}"
    esito.secondi = round(time.perf_counter() - iniziato, 4)
    return esito


def _figlio(dettagli, moduli):
    sys.path.insert(0, str(RADICE))
    casi = []

    def limita(evento, _argomenti):
        # Controllo in aggiunta alle fixture, per le operazioni Python di questi gruppi.
        if evento in {"socket.connect", "socket.bind", "socket.getaddrinfo", "socket.gethostbyname",
                      "socket.gethostbyaddr", "socket.getnameinfo", "socket.sendto",
                      "subprocess.Popen", "os.system", "os.exec", "os.posix_spawn"}:
            raise RuntimeError(f"Operazione esterna non prevista per questo gruppo: {evento}")

    sys.addaudithook(limita)

    class Risultato(unittest.TextTestResult):
        def startTest(self, test):
            casi.append(test.id())
            super().startTest(test)

    class ProvaAutonoma(unittest.FunctionTestCase):
        def __init__(self, modulo):
            self.modulo = modulo
            super().__init__(lambda: runpy.run_module(modulo, run_name="__main__"))

        def id(self):
            return self.modulo + ".__main__"

    suite = unittest.TestSuite(
        ProvaAutonoma(modulo) if modulo in PROVE_AUTONOME
        else unittest.defaultTestLoader.loadTestsFromName(modulo)
        for modulo in moduli
    )
    risultato = unittest.TextTestRunner(verbosity=2, resultclass=Risultato).run(suite)
    dettagli.write_text(json.dumps({
        "prove": casi,
        "saltate": [(test.id(), motivo) for test, motivo in risultato.skipped],
    }, ensure_ascii=False), encoding="utf-8")
    return 0 if risultato.wasSuccessful() and casi else 1


def esegui_catalogo(cartella, nomi, lavoratori, modalita):
    """Esegue il catalogo richiesto e conserva il rapporto nella directory indicata."""
    iniziato = time.perf_counter()
    with ThreadPoolExecutor(max_workers=lavoratori) as esecutore:
        esiti = list(esecutore.map(lambda nome: _esegui_gruppo(cartella, nome), nomi))
    rapporto = {
        "modalita": modalita, "lavoratori": lavoratori,
        "python": sys.version.split()[0], "piattaforma": sys.platform,
        "secondi": round(time.perf_counter() - iniziato, 4),
        "gruppi": [vars(esito) for esito in esiti],
    }
    file_rapporto = cartella / "rapporto.json"
    file_rapporto.write_text(json.dumps(rapporto, indent=2, ensure_ascii=False), encoding="utf-8")
    return esiti, file_rapporto


def principale():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("modalita", choices=("rapida", "mirata", "completa"))
    parser.add_argument("--gruppo", action="append", choices=GRUPPI, default=[])
    parser.add_argument("--lavoratori", type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    if args.modalita == "mirata":
        if not args.gruppo:
            parser.error("Indica almeno un --gruppo per la modalità mirata.")
        nomi = tuple(dict.fromkeys(args.gruppo))
    else:
        if args.gruppo:
            parser.error("--gruppo vale solo per la modalità mirata.")
        nomi = RAPIDI if args.modalita == "rapida" else tuple(GRUPPI)

    cartella = Path(tempfile.mkdtemp(prefix="mycinema-prove-locali-"))
    esiti, file_rapporto = esegui_catalogo(cartella, nomi, args.lavoratori, args.modalita)
    for esito in esiti:
        print(f"{esito.gruppo} · {esito.stato} · {len(esito.prove or [])} prove · "
              f"{len(esito.saltate or [])} saltate · {esito.secondi:.2f} s")
    print(f"Rapporto: {file_rapporto}")
    return int(any(esito.stato != "passato" for esito in esiti))


if __name__ == "__main__":
    if len(sys.argv) > 3 and sys.argv[1] == "--figlio":
        raise SystemExit(_figlio(Path(sys.argv[2]), sys.argv[3:]))
    raise SystemExit(principale())
