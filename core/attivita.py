"""Cosa sta facendo MyCinema in questo momento (per la pagina «Cosa sta facendo»).

    with attivita.lavoro("Raccolta: sposto Spider-Man"):
        ...

Tiene anche gli ultimi lavori finiti, con quanto sono durati.
"""
import contextlib
import itertools
import threading
import time
from collections import deque

_blocco = threading.Lock()
_contatore = itertools.count(1)
_in_corso = {}                 # id -> {"testo", "inizio", "dettaglio"}
_finiti = deque(maxlen=30)     # {"testo", "inizio", "fine", "esito"}


def inizia(testo):
    with _blocco:
        i = next(_contatore)
        _in_corso[i] = {"testo": testo, "inizio": time.time(), "dettaglio": "", "ultimo_progresso": time.monotonic()}
        return i


def dettaglio(i, testo, frazione=None):
    """Testo in più e, se c'è, avanzamento (0–1) per la barra in «Cosa sta facendo»."""
    with _blocco:
        if i in _in_corso:
            if (_in_corso[i]["dettaglio"] != testo or
                    (frazione is not None and _in_corso[i].get("frazione") != frazione)):
                _in_corso[i]["ultimo_progresso"] = time.monotonic()
            _in_corso[i]["dettaglio"] = testo
            if frazione is not None:
                _in_corso[i]["frazione"] = max(0.0, min(1.0, float(frazione)))


def finisci(i, esito="ok"):
    with _blocco:
        v = _in_corso.pop(i, None)
        if v:
            _finiti.appendleft({"testo": v["testo"], "inizio": v["inizio"], "fine": time.time(), "esito": esito})


# lavori che pesano su disco e rete (stesso elenco di coordinatore.PESANTI)
PESANTI = ("Raccolta", "Telefono", "Backup", "Jellyfin: controllo")
# Lavori che girano in «modalità sfondo» di Windows (CPU e disco a priorità minima). Il backup no: con il disco
# a priorità «molto bassa» le scritture sul disco dei film, mentre Jellyfin lo legge per lo streaming, potevano
# restare ferme per ore (backup «in corso da 2 h»). Il backup pesa pochi MB: semplicemente non parte mentre guardi.
IN_SFONDO = ("Raccolta", "Telefono", "Jellyfin: controllo")
_SFONDO_INIZIO, _SFONDO_FINE = 0x00010000, 0x00020000   # THREAD_MODE_BACKGROUND_BEGIN / END


_locale = threading.local()


def _modalita_sfondo(attiva):
    """Windows: CPU, disco e memoria del thread a priorità minima (la riproduzione ha sempre la precedenza).
    Con lavori annidati la modalità si chiude solo all'uscita del più esterno."""
    import os
    if os.name != "nt":
        return False
    livello = getattr(_locale, "livello", 0)
    # Count only scopes that successfully acquired background mode. A failed
    # BEGIN must not make the next scope believe the OS priority was lowered.
    if attiva and livello > 0:
        _locale.livello = livello + 1
        return True
    if not attiva:
        if livello <= 0:
            return False
        _locale.livello = livello - 1
        if livello > 1:
            return True
    try:
        import ctypes
        k = ctypes.windll.kernel32
        riuscita = bool(k.SetThreadPriority(k.GetCurrentThread(), _SFONDO_INIZIO if attiva else _SFONDO_FINE))
    except Exception:
        return False
    if attiva and riuscita:
        _locale.livello = 1
    return riuscita


@contextlib.contextmanager
def lavoro(testo):
    i = inizia(testo)
    esito = "ok"
    sfondo = str(testo).startswith(IN_SFONDO) and _modalita_sfondo(True)
    try:
        yield i
    except Exception as exc:
        esito = f"errore: {exc}"
        raise
    finally:
        if sfondo:
            _modalita_sfondo(False)
        finisci(i, esito)


def adesso():
    """(in corso, finiti di recente) come liste di dizionari, i più recenti prima."""
    with _blocco:
        return ([dict(v) for _, v in sorted(_in_corso.items(), reverse=True)], [dict(v) for v in _finiti])


def durata(secondi):
    secondi = int(secondi)
    if secondi < 60:
        return f"{secondi} s"
    if secondi < 3600:
        return f"{secondi // 60} min {secondi % 60:02d} s"
    return f"{secondi // 3600} h {secondi % 3600 // 60:02d} min"


def chi_usa_il_disco(quanti=7, stop=None):
    """I programmi che leggono e scrivono di più, con processo PowerShell interrompibile."""
    import subprocess
    import sys
    if sys.platform != "win32" or (stop is not None and stop.is_set()):
        return []
    cmd = ("Get-CimInstance Win32_PerfFormattedData_PerfProc_Process | "
           "Where-Object { $_.Name -ne '_Total' -and $_.Name -ne 'Idle' } | "
           "Sort-Object IODataBytesPersec -Descending | Select-Object -First " + str(int(quanti)) + " | "
           "ForEach-Object { \"$($_.Name)|$($_.IODataBytesPersec)\" }")
    processo = None
    try:
        processo = subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        scadenza = time.monotonic() + 30
        while processo.poll() is None:
            if stop is not None and stop.is_set():
                from core.ciclo_vita import termina_processo
                termina_processo(processo, timeout=2)
                return []
            if time.monotonic() >= scadenza:
                from core.ciclo_vita import termina_processo
                termina_processo(processo, timeout=2)
                return []
            if stop is not None:
                stop.wait(0.2)
            else:
                time.sleep(0.2)
        stdout, _ = processo.communicate(timeout=1)
    except Exception:
        if processo is not None and processo.poll() is None:
            try:
                from core.ciclo_vita import termina_processo
                termina_processo(processo, timeout=2)
            except Exception:
                pass
        return []
    if stop is not None and stop.is_set():
        return []
    out = []
    for riga in (stdout or "").splitlines():
        nome, _, val = riga.strip().rpartition("|")
        if nome and val.isdigit():
            out.append((nome.split("#")[0], int(val)))
    return out
