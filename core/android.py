"""Telefoni Android collegati con ADB (strumento ufficiale di Google): ricerca, cavo e Wi-Fi.

Sul telefono serve il "Debug USB":
  Impostazioni > Info sul telefono > Informazioni software > tocca 7 volte "Numero build"
  poi Impostazioni > Opzioni sviluppatore > attiva "Debug USB"
  e alla prima connessione accetta "Consentire debug USB?" sul telefono.
"""

import io
import os
import re
import shutil
import subprocess
import urllib.request
import zipfile

URL_PLATFORM_TOOLS = "https://dl.google.com/android/repository/platform-tools-latest-windows.zip"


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


def scarica_adb(log=print, stop=None):
    """Scarica gli strumenti ufficiali Google (circa 7 MB) in modo interrompibile."""
    if stop is not None and stop.is_set():
        raise InterruptedError("Download ADB interrotto.")
    log("Scarico gli strumenti Android di Google (solo la prima volta)…")
    with urllib.request.urlopen(URL_PLATFORM_TOOLS, timeout=60) as r:
        parti = []
        while True:
            if stop is not None and stop.is_set():
                raise InterruptedError("Download ADB interrotto.")
            blocco = r.read(65536)
            if not blocco:
                break
            parti.append(blocco)
        dati = b"".join(parti)
    with zipfile.ZipFile(io.BytesIO(dati)) as z:
        z.extractall(cartella_dati())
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


def dispositivi(unici=False, stop=None):
    """Elenco dei telefoni collegati: [{seriale, stato, modello}].

    unici=True: lo stesso telefono collegato sia via cavo sia via Wi-Fi compare una volta sola (via cavo)."""
    if stop is not None and stop.is_set():
        raise InterruptedError("Ricerca dispositivi interrotta.")
    lista = _dispositivi(stop=stop)
    if not unici:
        return lista
    cavo = [d for d in lista if d["stato"] == "device" and not e_wifi(d["seriale"])]
    wifi = [d for d in lista if e_wifi(d["seriale"])]
    if not cavo or not wifi:
        return lista
    id_cavo = {id_stabile(d["seriale"], stop=stop) for d in cavo}
    doppi = {d["seriale"] for d in wifi if d["stato"] == "device" and id_stabile(d["seriale"], stop=stop) in id_cavo}
    return [d for d in lista if d["seriale"] not in doppi]


def _dispositivi(stop=None):
    out = adb("devices", "-l", stop=stop)
    lista = []
    for riga in out.splitlines()[1:]:
        parti = riga.split()
        if len(parti) < 2:
            continue
        modello = next((p.split(":", 1)[1] for p in parti if p.startswith("model:")), "")
        lista.append({"seriale": parti[0], "stato": parti[1], "modello": modello.replace("_", " ")})
    return lista


# =========================================================================== lettura dati
def parse_df(testo):
    """df -k /data -> (totale, usato, libero) in byte."""
    for riga in testo.splitlines()[1:]:
        p = riga.split()
        if len(p) >= 4 and p[1].isdigit():
            return int(p[1]) * 1024, int(p[2]) * 1024, int(p[3]) * 1024
    return None


# =========================================================================== collegamento Wi-Fi (debug wireless)
def id_stabile(seriale, stop=None):
    """Lo stesso telefono ha un seriale diverso via cavo e via Wi-Fi: questo invece non cambia."""
    try:
        s = shell("getprop ro.serialno", seriale, stop=stop).strip()
        return s or seriale
    except InterruptedError:
        raise
    except Exception:
        return seriale


def e_wifi(seriale):
    return ":" in seriale or seriale.startswith("adb-")


def ip_telefono(seriale, stop=None):
    out = shell("ip -f inet addr show wlan0", seriale, stop=stop)
    m = re.search(r"inet (\d+\.\d+\.\d+\.\d+)", out)
    return m.group(1) if m else None


def attiva_wifi_da_cavo(seriale, log=print, stop=None):
    """Con il telefono collegato via cavo: apre il collegamento Wi-Fi sulla porta 5555 (valido fino al riavvio)."""
    if stop is not None and stop.is_set():
        raise InterruptedError("Attivazione Wi-Fi interrotta.")
    ip = ip_telefono(seriale, stop=stop)
    if not ip:
        raise ErroreAndroid("Il telefono non risulta collegato a una rete Wi-Fi.")
    adb("tcpip", "5555", seriale=seriale, stop=stop)
    import time
    if stop is not None and stop.wait(2):
        raise InterruptedError("Attivazione Wi-Fi interrotta.")
    if stop is None:
        time.sleep(2)
    indirizzo = f"{ip}:5555"
    out = adb("connect", indirizzo, timeout=15, stop=stop)
    if "connected" not in out:
        raise ErroreAndroid(f"Connessione Wi-Fi non riuscita: {out.strip()}")
    log(f"Collegamento Wi-Fi attivo: {indirizzo}. Ora puoi staccare il cavo.")
    return indirizzo


def associa(indirizzo_associazione, codice, log=print, stop=None):
    """Android 11+: Debug wireless › «Associa dispositivo con codice di accoppiamento»."""
    if stop is not None and stop.is_set():
        raise InterruptedError("Associazione Wi-Fi interrotta.")
    out = adb("pair", indirizzo_associazione.strip(), codice.strip(), timeout=30, stop=stop)
    if "Successfully paired" not in out:
        raise ErroreAndroid(f"Associazione non riuscita: {out.strip() or 'nessuna risposta'}")
    log("Telefono associato.")
    return True


def connetti(indirizzo, stop=None):
    out = adb("connect", indirizzo.strip(), timeout=15, stop=stop)
    return "connected" in out and "cannot" not in out and "failed" not in out


def servizi_wifi(stop=None):
    """Telefoni con debug wireless attivo trovati sulla rete (mDNS): ['192.168.1.23:37123', ...]."""
    out = adb("mdns", "services", timeout=10, stop=stop)
    return re.findall(r"_adb-tls-connect\._tcp\.?\s+(\d+\.\d+\.\d+\.\d+:\d+)", out)


def riconnetti(indirizzi_salvati=(), log=None, stop=None):
    """Prova a ricollegare via Wi-Fi: prima gli indirizzi salvati, poi quelli trovati in rete."""
    if stop is not None and stop.is_set():
        raise InterruptedError("Riconnessione Wi-Fi interrotta.")
    candidati = list(indirizzi_salvati) + servizi_wifi(stop=stop)
    for ind in candidati:
        if stop is not None and stop.is_set():
            raise InterruptedError("Riconnessione Wi-Fi interrotta.")
        try:
            if connetti(ind, stop=stop):
                if log:
                    log(f"Ricollegato via Wi-Fi: {ind}")
                return ind
        except InterruptedError:
            raise
        except Exception:
            pass
    return None
