"""«Guarda su» una TV Samsung con MyCinema chiuso: il PC la accende, apre l'app e fa partire il video.

Si fa solo con una TV già collegata a MyCinema: quando la sua app parla con il PC se ne annota il codice di rete, letto dalla TV stessa.
L'accensione è un pacchetto «magic packet», che una TV accesa ignora: qui non si manda mai il tasto di accensione, che la spegnerebbe.
Tutto resta nella rete di casa. Se non riesce entro il tempo previsto lo si dice, e non si insiste."""
import http.client
import ipaddress
import json
import logging
import os
import re
import socket
import threading
import time

from core import android, dispositivi, lingua, registri

APP = "MyCinema per TV"
PROGRAMMA = "MyCinemaTV.MyCinema"   # lo stesso di tv/config.xml
PORTA = 8001
ACCENSIONE = 45      # secondi al massimo perché la TV risponda
APERTURA = 40        # e perché l'app si colleghi
DIMENTICA = 90       # giorni: una TV che non si vede più esce dall'elenco
_blocco = threading.RLock()
_lette = {}          # {id: ip} lette da quando MyCinema è aperto
_in_corso = set()


def _file():
    return os.path.join(android.cartella_dati(), "tv_note.json")


def _di_casa(ip):
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return a.version == 4 and a.is_private and not a.is_loopback and not a.is_unspecified


def _mac(testo):
    m = re.sub(r"[:-]", "", str(testo or "")).lower()
    return m if re.fullmatch(r"[0-9a-f]{12}", m) and m not in ("0" * 12, "f" * 12) and not int(m[:2], 16) & 1 else ""


def _chiedi(ip, percorso, metodo="GET", attesa=3):
    """La risposta della TV; nessun rinvio seguito, niente oltre 64 KB."""
    c = http.client.HTTPConnection(ip, PORTA, timeout=attesa)
    try:
        c.request(metodo, percorso)
        r = c.getresponse()
        return r.status, r.read(65536)
    finally:
        c.close()


def leggi(ip):
    """{"mac", "accesa"} se a quell'indirizzo risponde una TV Samsung, altrimenti None."""
    try:
        stato, dati = _chiedi(ip, "/api/v2/")
        d = json.loads(dati) if stato == 200 else None
    except (OSError, ValueError, http.client.HTTPException):
        return None
    if not isinstance(d, dict) or not isinstance(d.get("device"), dict) or "samsung" not in str(d.get("type") or d["device"].get("type") or "").lower():
        return None
    return {"mac": _mac(d["device"].get("wifiMac")), "accesa": str(d["device"].get("PowerState") or "on").lower() == "on"}


def annota(ident, app, nome, ip):
    """La sua app sta parlando con il PC: la TV si ricorda, in sottofondo e una volta per avvio."""
    if app != APP or not isinstance(ident, str) or not dispositivi._ID.fullmatch(ident) or not _di_casa(ip):
        return False
    with _blocco:
        if _lette.get(ident) == ip:
            return False
        _lette[ident] = ip

    def lavora():
        try:
            tv = leggi(ip)
            if not tv or not tv["mac"]:
                return
            with _blocco:
                note = registri.per_modificare(_file(), dict)
                # La stessa TV con l'app reinstallata ha un altro nome interno: resta solo quello nuovo.
                note = {k: v for k, v in note.items() if isinstance(v, dict) and v.get("mac") != tv["mac"]}
                note[ident] = {"nome": str(nome or "TV")[:60], "ip": ip, "mac": tv["mac"], "vista": int(time.time())}
                registri.scrivi(_file(), note)
        except OSError:
            logging.debug("TV non annotata", exc_info=True)
    threading.Thread(target=lavora, daemon=True, name="tv-nota").start()
    return True


def _note():
    with _blocco:
        note = registri.leggi(_file(), dict)
    return {k: v for k, v in note.items() if isinstance(v, dict) and _mac(v.get("mac")) and _di_casa(v.get("ip"))
            and isinstance(v.get("vista"), int) and time.time() - v["vista"] < DIMENTICA * 86400}


def chiuse(aperte=None):
    """Le TV conosciute dove MyCinema adesso non è aperto."""
    aperte = {d["id"] for d in dispositivi.elenco()} if aperte is None else aperte
    return [{"sessione": "tv:" + k, "nome": lingua.t("tv_accendi.chiusa", name=v["nome"]), "app": APP, "sta_guardando": None}
            for k, v in _note().items() if k not in aperte]


def _sveglia(mac, ip):
    pacchetto = b"\xff" * 6 + bytes.fromhex(mac) * 16
    for dove in ("255.255.255.255", ip.rsplit(".", 1)[0] + ".255", ip):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                s.sendto(pacchetto, (dove, 9))
        except OSError:
            logging.debug("accensione della TV: %s", dove, exc_info=True)


def _aspetta(vero, secondi, stop, ogni=1.0):
    fine = time.monotonic() + secondi
    while True:
        r = vero()
        if r:
            return r
        if time.monotonic() >= fine or stop is not None and stop.is_set():
            return None
        if stop is not None:
            stop.wait(ogni)
        else:
            time.sleep(ogni)


def _aperta(ident):
    return any(d["id"] == ident for d in dispositivi.elenco())


def apri(ident, stop=None):
    """Accende la TV e apre MyCinema. "" se l'app si è collegata, altrimenti il motivo da dire."""
    v = _note().get(ident)
    if v is None:
        return lingua.t("tv_accendi.non_nota")
    if _aperta(ident):
        return ""
    inviati = [0.0]

    def risponde():
        tv = leggi(v["ip"])
        if tv and tv["mac"] and tv["mac"] != v["mac"]:   # quell'indirizzo adesso è di un'altra TV
            return "altra"
        if tv and tv["accesa"]:
            return "accesa"
        if time.monotonic() - inviati[0] > 8:   # addormentata, un pacchetto solo può perdersi
            inviati[0] = time.monotonic()
            _sveglia(v["mac"], v["ip"])
        return None
    if _aspetta(risponde, ACCENSIONE, stop) != "accesa":
        return lingua.t("tv_accendi.non_accesa", name=v["nome"])
    for _ in range(3):   # appena accesa può non essere ancora pronta ad aprire le app
        try:
            stato, _dati = _chiedi(v["ip"], "/api/v2/applications/" + PROGRAMMA, "POST", 8)
            logging.info("TV: apro MyCinema, risposta %d", stato)
        except (OSError, http.client.HTTPException) as exc:
            logging.info("TV: MyCinema non aperto (%s)", exc)
        if _aspetta(lambda: _aperta(ident), APERTURA / 3, stop, .5):
            return ""
        if stop is not None and stop.is_set():
            break
    return lingua.t("tv_accendi.non_aperta", name=v["nome"])


def guarda(ident, corpo, nome="", stop=None, avvisa=None):
    """In sottofondo: chi ha premuto non aspetta. Se qualcosa non va lo dice [avvisa]."""
    if ident not in _note():
        raise RuntimeError(lingua.t("tv_accendi.non_nota"))
    if dispositivi._titolo(corpo) is None:
        raise RuntimeError("Titolo non valido.")
    with _blocco:
        if ident in _in_corso:
            raise RuntimeError(lingua.t("tv_accendi.in_corso"))
        _in_corso.add(ident)

    def lavora():
        try:
            errore = apri(ident, stop)
            if not errore:
                dispositivi.guarda(ident, corpo, nome=nome)
            elif avvisa and not (stop is not None and stop.is_set()):
                avvisa(errore)
        except Exception:   # noqa: BLE001 - un guasto qui non deve toccare il resto
            logging.exception("accensione della TV")
        finally:
            with _blocco:
                _in_corso.discard(ident)
    threading.Thread(target=lavora, daemon=True, name="tv-accendi").start()
