"""«Guarda su» una TV Samsung con MyCinema chiuso: il PC la accende, apre l'app e fa partire il video.

Si fa solo con una TV già collegata a MyCinema: quando la sua app parla con il PC se ne annota il codice di rete, letto dalla TV stessa.
Provato sulla TV del proprietario (UE50U8090F, 29 dicembre): in standby risponde ancora, ignora il «magic packet» e apre l'app a schermo
spento; si accende con il tasto del telecomando mandato via rete, dopo che dalla TV si è consentito una volta al PC. Quel tasto è lo stesso
che la spegne: parte solo se la TV ha appena detto di essere in standby, e una volta sola. Una TV che non risponde riceve il pacchetto.
Tutto resta nella rete di casa. Se non riesce entro il tempo previsto lo si dice, e non si insiste."""
import base64
import hashlib
import http.client
import ipaddress
import json
import logging
import os
import re
import socket
import ssl
import struct
import threading
import time

from core import android, dispositivi, lingua, registri

APP = "MyCinema per TV"
TELECOMANDO, TELECOMANDO_PRIMA = "CineFresh", "MyCinema"   # la TV lega il permesso al nome di chi lo chiede: quelli già dati restano con il vecchio
PROGRAMMA = "MyCinemaTV.MyCinema"   # lo stesso di tv/config.xml
PORTA = 8001
PORTA_TASTI = 8002
CONSENSO = 40        # secondi per rispondere sulla TV alla richiesta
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
                prima = next((v for v in note.values() if isinstance(v, dict) and v.get("mac") == tv["mac"]), {})
                note = {k: v for k, v in note.items() if isinstance(v, dict) and v.get("mac") != tv["mac"]}
                note[ident] = {**{k: prima[k] for k in ("permesso", "certificato") if k in prima}, "nome": str(nome or "TV")[:60], "ip": ip, "mac": tv["mac"], "vista": int(time.time())}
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
    return [{"sessione": "tv:" + k, "nome": lingua.t("tv_accendi.chiusa", name=v["nome"]), "app": dispositivi.nome_app(APP), "sta_guardando": None}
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


# ---------------------------------------------------------------- il telecomando via rete
class Rifiutato(OSError):
    """La TV non accetta ordini da questo PC."""


def _leggi_esatto(s, n):
    dati = b""
    while len(dati) < n:
        x = s.recv(n - len(dati))
        if not x:
            raise ConnectionError("chiuso dalla TV")
        dati += x
    return dati


def _messaggio(s):
    """Un messaggio di testo intero (WebSocket, RFC 6455)."""
    testo = b""
    while True:
        a, b = _leggi_esatto(s, 2)
        n = b & 127
        if n > 125:
            n = struct.unpack(">H" if n == 126 else ">Q", _leggi_esatto(s, 2 if n == 126 else 8))[0]
        if n + len(testo) > 262144:
            raise ConnectionError("risposta troppo lunga")
        maschera = _leggi_esatto(s, 4) if b & 128 else None
        dati = _leggi_esatto(s, n)
        if maschera:
            dati = bytes(x ^ maschera[i % 4] for i, x in enumerate(dati))
        tipo = a & 15
        if tipo == 8:
            raise ConnectionError("chiuso dalla TV")
        if tipo == 9:
            _manda(s, dati, 10)
        elif tipo in (0, 1, 2):
            testo += dati
            if a & 128:
                return testo.decode("utf-8", "replace")


def _manda(s, dati, tipo=1):
    maschera = os.urandom(4)
    lungo = bytes([128 | len(dati)]) if len(dati) < 126 else bytes([128 | 126]) + struct.pack(">H", len(dati))
    s.sendall(bytes([128 | tipo]) + lungo + maschera + bytes(x ^ maschera[i % 4] for i, x in enumerate(dati)))


def _telecomando(ip, permesso="", certificato="", tasto="", attesa=10, spedito=None, chi=TELECOMANDO):
    """(permesso, certificato) quando la TV accetta il PC, dopo aver premuto [tasto] se c'è.

    Il certificato della TV se lo fa lei: non si può verificare la prima volta, ma dopo deve restare lo stesso."""
    contesto = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    contesto.check_hostname, contesto.verify_mode = False, ssl.CERT_NONE
    contesto.set_ciphers("DEFAULT:@SECLEVEL=0")   # le chiavi delle TV sono corte
    fine = time.monotonic() + attesa
    with socket.create_connection((ip, PORTA_TASTI), timeout=5) as grezzo, contesto.wrap_socket(grezzo) as s:
        impronta = hashlib.sha256(s.getpeercert(binary_form=True) or b"").hexdigest()
        if certificato and impronta != certificato:
            raise Rifiutato("certificato diverso")
        nome = base64.b64encode(chi.encode()).decode()
        s.sendall((f"GET /api/v2/channels/samsung.remote.control?name={nome}{'&token=' + permesso if permesso else ''} HTTP/1.1\r\nHost: {ip}:{PORTA_TASTI}\r\n"
                   f"Upgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {base64.b64encode(os.urandom(16)).decode()}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        testa = b""
        while not testa.endswith(b"\r\n\r\n"):
            testa += _leggi_esatto(s, 1)
            if len(testa) > 8192:
                raise ConnectionError("risposta non valida")
        if b" 101 " not in testa.split(b"\r\n")[0]:
            raise ConnectionError("telecomando non disponibile")
        while True:
            s.settimeout(max(.1, fine - time.monotonic()))
            try:
                d = json.loads(_messaggio(s))
            except ValueError:
                continue
            evento = d.get("event") if isinstance(d, dict) else None
            if evento in ("ms.channel.unauthorized", "ms.channel.timeOut"):
                raise Rifiutato(evento)
            if evento == "ms.channel.connect":
                break
        nuovo = d.get("data") if isinstance(d.get("data"), dict) else {}
        nuovo = str(nuovo.get("token") or "")
        if nuovo and not re.fullmatch(r"\d{1,20}", nuovo):
            raise ConnectionError("permesso non valido")
        if tasto:
            if spedito is not None:
                spedito.append(tasto)
            _manda(s, json.dumps({"method": "ms.remote.control", "params": {"Cmd": "Click", "DataOfCmd": tasto, "Option": "false", "TypeOfRemote": "SendRemoteKey"}}).encode())
            time.sleep(1)   # chiudendo subito la TV a volte non lo esegue
        return nuovo or permesso, impronta


def _scrivi_permesso(mac, valori):
    with _blocco:
        note = registri.per_modificare(_file(), dict)
        for v in note.values():
            if isinstance(v, dict) and v.get("mac") == mac:
                for k in ("permesso", "certificato", "telecomando"):
                    v.pop(k, None)
                v.update(valori)
        registri.scrivi(_file(), note)


def _cifra(dati, cifra=True):
    from core.sottotitoli import _dpapi
    return _dpapi(dati, cifra)


def _permesso(v):
    """Il permesso dato dalla TV, "" se manca o se il file viene da un altro Windows."""
    try:
        p = _cifra(base64.b64decode(v["permesso"]), False).decode() if v.get("permesso") else ""
    except (OSError, ValueError, TypeError, AttributeError):
        return ""
    return p if re.fullmatch(r"\d{1,20}", p) else ""


def elenco():
    """Per le Impostazioni: le TV conosciute e se questo PC può accenderle."""
    return [{"id": k, "nome": v["nome"], "consentita": bool(_permesso(v))} for k, v in _note().items()]


def consenti(ident, log=lambda *_a: None):
    """Chiede alla TV, accesa, il permesso di usarla da qui: compare una richiesta sul suo schermo."""
    v = _note().get(ident)
    if v is None:
        raise RuntimeError(lingua.t("tv_accendi.non_nota"))
    tv = leggi(v["ip"])
    if not tv or tv["mac"] != v["mac"] or not tv["accesa"]:
        raise RuntimeError(lingua.t("tv_accendi.serve_accesa", name=v["nome"]))
    log(lingua.t("tv_accendi.guarda_tv"))
    try:
        permesso, certificato = _telecomando(v["ip"], attesa=CONSENSO)
        if not permesso:
            raise Rifiutato("nessun permesso")
    except (OSError, ValueError) as exc:
        logging.info("TV: permesso non dato (%s)", exc)
        raise RuntimeError(lingua.t("tv_accendi.rifiutata", name=v["nome"])) from exc
    _scrivi_permesso(v["mac"], {"permesso": base64.b64encode(_cifra(permesso.encode())).decode(), "certificato": certificato, "telecomando": TELECOMANDO})
    return lingua.t("tv_accendi.fatto", name=v["nome"])


def dimentica(ident):
    v = _note().get(ident)
    if v:
        _scrivi_permesso(v["mac"], {})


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
    inviati, premuto = [0.0], []
    permesso = _permesso(v)

    def risponde():
        tv = leggi(v["ip"])
        if tv and tv["mac"] and tv["mac"] != v["mac"]:   # quell'indirizzo adesso è di un'altra TV
            return "altra"
        if tv and tv["accesa"] or tv is None and _aperta(ident):
            return "accesa"
        if tv and permesso:
            if not premuto:   # una volta sola: due volte la rispegnerebbe
                try:
                    _telecomando(v["ip"], permesso, v.get("certificato") or "", "KEY_POWER", spedito=premuto, chi=v.get("telecomando") or TELECOMANDO_PRIMA)
                except (OSError, ValueError) as exc:
                    logging.info("TV: tasto di accensione non accettato (%s)", exc)
                    return "negata" if isinstance(exc, Rifiutato) else None
            return None
        if time.monotonic() - inviati[0] > 8:   # addormentata, un pacchetto solo può perdersi
            inviati[0] = time.monotonic()
            _sveglia(v["mac"], v["ip"])
        return None
    esito = _aspetta(risponde, ACCENSIONE if permesso else ACCENSIONE / 2, stop)
    if esito != "accesa":
        return lingua.t("tv_accendi.non_accesa" if permesso and esito != "negata" else "tv_accendi.da_consentire", name=v["nome"])
    if _aperta(ident):   # può restare aperta a schermo spento
        return ""
    for _ in range(3):   # appena accesa può non essere ancora pronta ad aprire le app
        try:
            stato, _dati = _chiedi(v["ip"], "/api/v2/applications/" + PROGRAMMA, "POST", 8)
            logging.info("TV: apro CineFresh, risposta %d", stato)
        except (OSError, http.client.HTTPException) as exc:
            logging.info("TV: CineFresh non aperto (%s)", exc)
        if _aspetta(lambda: _aperta(ident), APERTURA / 3, stop, .5):
            return ""
        if stop is not None and stop.is_set():
            break
    return lingua.t("tv_accendi.non_aperta", name=v["nome"])


def addormentata(ident):
    """L'app risponde ma lo schermo è spento: in standby la TV la può tenere aperta. Solo se si è avuto il permesso di accenderla."""
    v = _note().get(ident)
    if not v or not _permesso(v):
        return False
    tv = leggi(v["ip"])
    return bool(tv) and tv["mac"] == v["mac"] and not tv["accesa"]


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
