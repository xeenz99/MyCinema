"""L'app della TV Samsung aggiornata da qui, premendo un pulsante sul PC.

Samsung accetta l'app solo se firmata con il certificato di chi la usa: servono gli stessi programmi e lo stesso profilo della prima
installazione (Tizen Studio). Il pacchetto è quello ufficiale della versione di MyCinema installata qui. Si fa solo con la TV già
collegata e l'app aperta, mai mentre guarda qualcosa; qui non si accende la modalità sviluppatore e non si toglie mai l'app."""
import ipaddress
import logging
import os
import re
import socket
import subprocess
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
import zipfile

from core import aggiorna_app, android, dispositivi, lingua, registri
from core.versione import VERSIONE

APP = "MyCinema per TV"
PACCHETTO = "MyCinemaTV"
PROFILI = ("MyCinema", "CineFresh")   # quello di ISTRUZIONI.txt; prima il nome vecchio: la TV vuole sempre lo stesso certificato
PORTA_TV = 26101
PORTA_SDB = 26099            # il programma di collegamento, su questo PC
MASSIMO = 20 * 1024 * 1024
_blocco = threading.Lock()
_viste = {}                  # {id: {"versione", "ip"}}: solo le TV che hanno parlato da quando MyCinema è aperto


class Impossibile(RuntimeError):
    def __init__(self, chiave, **valori):
        super().__init__(lingua.t("tv_app." + chiave, **valori))


def numero(versione):
    """Lo stesso numero di strumenti/pacchetto_tv.py: 1.8.0-beta.38 → (1, 8, 38). None se non è una versione."""
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)(?:-(beta|rc)\.(\d+))?", str(versione or ""))
    if not m:
        return None
    a, b, c, tipo, n = m.groups()
    return int(a), int(b), int(c) * 1000 + (999 if tipo is None else int(n) + (900 if tipo == "rc" else 0))


def _letta(versione):
    """Il numero che dice la TV. Le app di prima non lo dicevano: valgono come vecchie."""
    m = re.fullmatch(r"(\d{1,4})\.(\d{1,4})\.(\d{1,5})", str(versione or ""))
    return tuple(map(int, m.groups())) if m else (0, 0, 0)


def _vecchia(voce):
    mia = numero(VERSIONE)
    return mia is not None and voce["versione"] < mia


# ---------------------------------------------------------------- le TV
def leggibile(versione):
    """(2, 0, 2) → «2.0.0-beta.2»: il contrario di numero(). Vuoto per le app di prima, che non lo dicevano."""
    a, b, c = versione
    if (a, b, c) == (0, 0, 0):
        return ""
    patch, n = divmod(c, 1000)
    return f"{a}.{b}.{patch}" + ("" if n == 999 else f"-rc.{n - 900}" if n > 900 else f"-beta.{n}")


def _file_versioni():
    return os.path.join(android.cartella_dati(), "versioni_tv.json")


def elenco():
    """Per le Impostazioni: ogni TV conosciuta con la versione che aveva l'ultima volta, anche se adesso è spenta."""
    with _blocco:
        note, viste = registri.leggi(_file_versioni(), dict) or {}, dict(_viste)
    aperte = {d["id"]: d for d in dispositivi.elenco() if d["app"] == APP and d["id"] in viste}
    fuori = []
    for ident, v in note.items():
        if not isinstance(v, dict):
            continue
        voce = viste.get(ident) or {"versione": _letta(v.get("versione"))}
        aperta = aperte.get(ident)
        fuori.append({"id": ident, "nome": (aperta or v).get("nome") or "TV Samsung", "versione": leggibile(voce["versione"]),
                      "vecchia": _vecchia(voce), "aperta": aperta is not None, "occupata": bool(aperta and aperta["video"])})
    return sorted(fuori, key=lambda x: x["nome"].lower())


def ricorda(ident, app, versione, ip, nome=""):
    """Una TV collegata ha parlato con il PC. True se è il momento di dire che l'app è da aggiornare: una volta per versione."""
    if app != APP or not isinstance(ident, str) or not dispositivi._ID.fullmatch(ident):
        return False
    try:
        indirizzo = ipaddress.ip_address(ip)
    except ValueError:
        return False
    if indirizzo.version != 4 or not indirizzo.is_private or indirizzo.is_loopback:   # la TV si aggiorna solo dalla rete di casa
        return False
    voce = {"versione": _letta(versione), "ip": str(indirizzo)}
    with _blocco:
        if _viste.get(ident) == voce:
            return False
        _viste[ident] = voce
        note = registri.leggi(_file_versioni(), dict) or {}
        nota = {"nome": str(nome or (note.get(ident) or {}).get("nome") or "")[:80], "versione": ".".join(map(str, voce["versione"]))}
        if note.get(ident) != nota:
            registri.scrivi(_file_versioni(), dict(note, **{ident: nota}))
        if not _vecchia(voce):
            return False
        percorso = os.path.join(android.cartella_dati(), "app_tv.json")
        detto = registri.leggi(percorso, dict) or {}
        if detto.get(ident) == VERSIONE:
            return False
        registri.scrivi(percorso, dict(detto, **{ident: VERSIONE}))
        return True


def da_aggiornare():
    """Le TV con l'app aperta adesso e più vecchia di MyCinema."""
    with _blocco:
        viste = dict(_viste)
    return [{"id": d["id"], "nome": d["nome"], "versione": VERSIONE} for d in dispositivi.elenco()
            if d["app"] == APP and d["id"] in viste and _vecchia(viste[d["id"]])]


def _pronta(ident):
    """L'indirizzo della TV, se adesso si può aggiornare."""
    d = next((d for d in dispositivi.elenco() if d["id"] == ident and d["app"] == APP), None)
    with _blocco:
        voce = _viste.get(ident)
    if d is None or voce is None:
        raise Impossibile("spenta")
    if d["video"]:
        raise Impossibile("occupata")
    return voce["ip"]


# ---------------------------------------------------------------- i programmi di Samsung
def programmi():
    """(tizen.bat, sdb.exe, cartella di Tizen Studio), dove li cerca anche INSTALLA.cmd."""
    casa = os.path.expanduser("~")
    for c in (os.environ.get("TIZEN_STUDIO"), r"C:\tizen-studio", os.path.join(casa, "tizen-studio"), r"D:\tizen-studio"):
        if c:
            tizen, sdb = os.path.join(c, "tools", "ide", "bin", "tizen.bat"), os.path.join(c, "tools", "sdb.exe")
            if os.path.isfile(tizen) and os.path.isfile(sdb):
                return tizen, sdb, c
    raise Impossibile("programmi")


def profilo(cartella):
    """Il certificato da usare: quello delle istruzioni, altrimenti quello scelto in Tizen Studio."""
    dati = [os.path.join(os.path.expanduser("~"), "tizen-studio-data"), cartella + "-data"]
    try:
        with open(os.path.join(cartella, "sdk.info"), encoding="utf-8", errors="replace") as f:
            m = re.search(r"^TIZEN_SDK_DATA_PATH=(.+)$", f.read(), re.M)
        if m:
            dati.insert(0, m[1].strip())
    except OSError:
        pass
    for d in dati:
        try:
            radice = ET.parse(os.path.join(d, "profile", "profiles.xml")).getroot()
        except (OSError, ET.ParseError):
            continue
        nomi = [p.get("name") for p in radice.iter("profile")]
        nome = next((p for p in PROFILI if p in nomi), radice.get("active"))
        if nome in nomi and re.fullmatch(r"[\w .-]{1,60}", nome):
            return nome
    return PROFILI[-1]


def _riga(comando):
    """Un .bat passa da cmd: ogni pezzo tra virgolette, così spazi e & nei nomi delle cartelle restano testo."""
    if not comando[0].lower().endswith(".bat"):
        return comando
    if any(c in p for p in comando for c in '"%\r\n'):
        raise Impossibile("cartella")
    return f'"{os.environ.get("COMSPEC") or "cmd.exe"}" /d /s /c "' + " ".join(f'"{p}"' for p in comando) + '"'


def _esegui(comando, secondi, stop=None):
    """(codice, testo). Il testo va in un file: sdb lascia acceso un suo programma, che terrebbe aperto un tubo per sempre."""
    fd, uscita = tempfile.mkstemp(".txt", "mycinema-tv-")
    try:
        with os.fdopen(fd, "w+b") as f:
            p = subprocess.Popen(_riga(comando), stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, creationflags=android.NO_WINDOW)
            fine = time.monotonic() + secondi
            while p.poll() is None:
                if time.monotonic() > fine or (stop is not None and stop.is_set()):
                    _ferma(p)
                    raise Impossibile("lenta")
                time.sleep(0.2)
            f.seek(0)
            testo = f.read(200_000).decode("utf-8", "replace")
        logging.info("TV: %s → %s", os.path.basename(comando[0]) + " " + comando[1], p.returncode)
        return p.returncode, testo
    finally:
        try:
            os.remove(uscita)
        except OSError:   # Windows: lo tiene ancora il programma rimasto acceso
            pass


def _ferma(p):
    if os.name == "nt":   # tizen.bat avvia Java: va fermato anche quello
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=android.NO_WINDOW)
    else:
        p.kill()
    p.wait(10)


def _sdb_acceso():
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", PORTA_SDB)) == 0


# ---------------------------------------------------------------- l'aggiornamento
def _estrai(zip_tv, cartella):
    """L'app dentro lo zip ufficiale, solo se è quella di questa versione."""
    with zipfile.ZipFile(zip_tv) as z:
        if z.getinfo("MyCinema.wgt").file_size > MASSIMO:
            raise ValueError("pacchetto troppo grande")
        dati = z.read("MyCinema.wgt")
    percorso = os.path.join(cartella, "MyCinema.wgt")
    with open(percorso, "wb") as f:
        f.write(dati)
    with zipfile.ZipFile(percorso) as z:
        if z.getinfo("config.xml").file_size > 100_000:
            raise ValueError("config.xml troppo grande")
        radice = ET.fromstring(z.read("config.xml"))
    a = radice.find("{http://tizen.org/ns/widgets}application")
    if a is None or a.get("package") != PACCHETTO or _letta(radice.get("version")) != numero(VERSIONE):
        raise ValueError("non è l'app della TV di questa versione")
    return percorso


def aggiorna(ident, log=lambda *_a: None, stop=None):
    """Firma e installa sulla TV scelta. Ogni errore prima dell'ultimo passo lascia l'app com'era."""
    ip = _pronta(ident)
    tizen, sdb, cartella = programmi()
    log(lingua.t("tv_app.scarico"))
    try:
        zip_tv = aggiorna_app.pacchetto(aggiorna_app.TV)
    except (OSError, aggiorna_app.aggiornamenti.ControlloNonDisponibile):
        logging.warning("TV: pacchetto non disponibile", exc_info=True)
        zip_tv = None
    if zip_tv is None:
        raise Impossibile("pacchetto")
    tv, gia_acceso, gia_collegata = f"{ip}:{PORTA_TV}", _sdb_acceso(), False

    def collegata():
        return re.search(rf"^{re.escape(tv)}\s+device\b", _esegui([sdb, "devices"], 30, stop)[1], re.M) is not None
    with tempfile.TemporaryDirectory(prefix="mycinema-tv-", ignore_cleanup_errors=True) as d:
        try:
            wgt = _estrai(zip_tv, d)
        except (KeyError, ValueError, OSError, zipfile.BadZipFile, ET.ParseError):
            logging.warning("TV: pacchetto non valido", exc_info=True)
            raise Impossibile("pacchetto") from None
        try:
            log(lingua.t("tv_app.collego"))
            _esegui([sdb, "start-server"], 30, stop)
            gia_collegata = collegata()
            if not gia_collegata:
                _esegui([sdb, "connect", tv], 60, stop)
                if not collegata():
                    raise Impossibile("rifiuta")
            log(lingua.t("tv_app.firmo"))
            nome, firmata = profilo(cartella), os.path.join(d, "firmata")
            os.mkdir(firmata)
            _codice, testo = _esegui([tizen, "package", "-t", "wgt", "-s", nome, "-o", firmata, "--", wgt], 180, stop)
            if not os.path.isfile(os.path.join(firmata, "MyCinema.wgt")):
                logging.warning("TV: firma non riuscita: %s", testo[-1500:])
                raise Impossibile("firma", profilo=nome)
            _pronta(ident)   # nel frattempo qualcuno può aver fatto partire un film
            log(lingua.t("tv_app.installo"))
            _codice, testo = _esegui([tizen, "install", "-n", "MyCinema.wgt", "-s", tv, "--", firmata], 300, stop)
            if "successfully installed" not in testo.lower():
                logging.warning("TV: installazione non riuscita: %s", testo[-1500:])
                raise Impossibile("certificato" if "certificate" in testo.lower() else "non_installata")
            with _blocco:
                _viste.pop(ident, None)   # la versione nuova la dirà l'app, quando si riapre
            try:
                _esegui([tizen, "run", "-p", PACCHETTO + ".MyCinema", "-s", tv], 60, stop)
            except Impossibile:   # è installata: al massimo la si apre con il telecomando
                pass
            return lingua.t("tv_app.fatto")
        finally:
            for serve, comando in ((not gia_collegata, [sdb, "disconnect", tv]), (not gia_acceso, [sdb, "kill-server"])):
                if serve:   # si lascia tutto com'era
                    try:
                        _esegui(comando, 15)
                    except (OSError, Impossibile):
                        logging.debug("TV: chiusura del collegamento", exc_info=True)
