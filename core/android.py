"""Telefoni Android collegati con ADB (strumento ufficiale di Google): ricerca, cavo e Wi-Fi.

Sul telefono serve il "Debug USB":
  Impostazioni > Info sul telefono > Informazioni software > tocca 7 volte "Numero build"
  poi Impostazioni > Opzioni sviluppatore > attiva "Debug USB"
  e alla prima connessione accetta "Consentire debug USB?" sul telefono.
"""

import io
import os
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile

from core import rete_sicura

URL_PLATFORM_TOOLS = "https://dl.google.com/android/repository/platform-tools-latest-windows.zip"
MASSIMO_SCARICO, MASSIMO_APERTO = 64 << 20, 256 << 20   # today about 7 and 20 MB


NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class ErroreAndroid(Exception):
    pass


# =========================================================================== adb
def cartella_dati(*, crea=True):
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    p = os.path.join(base, "MyCinema")
    if crea:
        os.makedirs(p, exist_ok=True)
    return p


def percorso_adb():
    trovato = shutil.which("adb")
    if trovato:
        return trovato
    p = os.path.join(cartella_dati(), "platform-tools", "adb.exe" if os.name == "nt" else "adb")
    return p if os.path.exists(p) else None


def _installa_strumenti(dati, stop=None):
    """Only the platform-tools folder, prepared apart and put in place complete: this archive never touches the other data."""
    base = cartella_dati()
    destinazione = os.path.join(base, "platform-tools")
    provvisoria = tempfile.mkdtemp(prefix=".platform-tools-", dir=base)
    try:
        try:
            with zipfile.ZipFile(io.BytesIO(dati)) as z:
                voci = z.infolist()
                nomi = [v.filename.split("/") for v in voci]
                if (sum(v.file_size for v in voci) > MASSIMO_APERTO or ["platform-tools", "adb.exe"] not in nomi
                        or any(n[0] != "platform-tools" or len(n) < 2 or any(x in (".", "..") or "\\" in x or ":" in x for x in n) for n in nomi)):
                    raise ErroreAndroid("Gli strumenti Android scaricati non sono validi.")
                for v in voci:
                    if stop is not None and stop.is_set():
                        raise InterruptedError("Download ADB interrotto.")
                    z.extract(v, provvisoria)   # checks the CRC of every file
        except zipfile.BadZipFile as exc:
            raise ErroreAndroid("Gli strumenti Android scaricati non sono validi.") from exc
        vecchia = os.path.join(provvisoria, "precedente")
        if os.path.exists(destinazione):
            os.replace(destinazione, vecchia)
        try:
            os.replace(os.path.join(provvisoria, "platform-tools"), destinazione)
        except OSError:
            if os.path.exists(vecchia):
                os.replace(vecchia, destinazione)
            raise
    finally:
        shutil.rmtree(provvisoria, ignore_errors=True)


def scarica_adb(log=print, stop=None):
    """Scarica gli strumenti ufficiali Google (circa 7 MB) in modo interrompibile."""
    if stop is not None and stop.is_set():
        raise InterruptedError("Download ADB interrotto.")
    log("Scarico gli strumenti Android di Google (solo la prima volta)…")
    with rete_sicura.apri_api(urllib.request.Request(URL_PLATFORM_TOOLS), {"dl.google.com"}, 60) as r:
        parti, letti = [], 0
        while True:
            if stop is not None and stop.is_set():
                raise InterruptedError("Download ADB interrotto.")
            blocco = r.read(65536)
            if not blocco:
                break
            letti += len(blocco)
            if letti > MASSIMO_SCARICO:
                raise ErroreAndroid("Gli strumenti Android scaricati non sono validi.")
            parti.append(blocco)
        dati = b"".join(parti)
    _installa_strumenti(dati, stop)
    p = percorso_adb()
    if not p:
        raise ErroreAndroid("Download degli strumenti Android non riuscito.")
    log("Strumenti Android pronti.")
    return p


def _chiudi_processo(processo, timeout=2):
    """Termina il processo e limita anche l'attesa di chiusura delle pipe."""
    try:
        processo.terminate()
    except Exception:
        pass
    try:
        return processo.communicate(timeout=timeout)
    except subprocess.TimeoutExpired as primo:
        try:
            processo.kill()
        except Exception:
            pass
        try:
            return processo.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            # Un processo figlio può lasciare aperte le pipe: non bloccare MyCinema
            # all'infinito durante la chiusura o quando scade il timeout.
            for stream in (getattr(processo, "stdout", None), getattr(processo, "stderr", None)):
                try:
                    if stream is not None:
                        stream.close()
                except Exception:
                    pass
            try:
                processo.wait(timeout=timeout)
            except Exception:
                pass
            return primo.output or "", primo.stderr or ""


def esegui_comando(cmd, timeout=30, stop=None):
    """Esegue un comando ADB con timeout e cancellazione cooperativa."""
    import time
    processo = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    scadenza = time.monotonic() + timeout
    while True:
        if stop is not None and stop.is_set():
            _chiudi_processo(processo)
            raise InterruptedError("Operazione ADB interrotta.")
        residuo = scadenza - time.monotonic()
        if residuo <= 0:
            out, err = _chiudi_processo(processo)
            raise subprocess.TimeoutExpired(cmd, timeout, output=out, stderr=err)
        try:
            out, err = processo.communicate(timeout=min(0.2, residuo))
            return subprocess.CompletedProcess(cmd, processo.returncode, out, err)
        except subprocess.TimeoutExpired:
            continue


def adb(*args, seriale=None, timeout=30, stop=None):
    exe = percorso_adb()
    if not exe:
        raise ErroreAndroid("ADB non presente.")
    cmd = [exe] + (["-s", seriale] if seriale else []) + list(args)
    return esegui_comando(cmd, timeout=timeout, stop=stop).stdout


def shell(cmd, seriale=None, timeout=30, stop=None):
    return adb("shell", cmd, seriale=seriale, timeout=timeout, stop=stop)


def dispositivi(stop=None):
    """Elenco dei telefoni collegati: [{seriale, stato, modello}]."""
    out = adb("devices", "-l", stop=stop)
    lista = []
    for riga in out.splitlines()[1:]:
        parti = riga.split()
        if len(parti) < 2:
            continue
        modello = next((p.split(":", 1)[1] for p in parti if p.startswith("model:")), "")
        lista.append({"seriale": parti[0], "stato": parti[1], "modello": modello.replace("_", " ")})
    return lista


def e_wifi(seriale):
    return ":" in seriale or seriale.startswith("adb-")


