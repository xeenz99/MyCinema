"""I dispositivi con MyCinema aperto (TV, telefono, browser): che cosa stanno guardando e gli ordini per loro.

Ogni app tiene aperta una richiesta (/api/comandi) che risponde appena c'è un ordine: «guarda questo», «pausa», un messaggio.
Il PC non può chiamare lui: su telefono e TV nessun programma può restare in ascolto. Solo in memoria."""
import collections
import re
import threading
import time

VIVO = 50            # senza notizie da questi secondi il dispositivo non c'è più
ATTESA = 20          # quanto resta aperta una richiesta
_cambio = threading.Condition()
_aperti = {}
_ID = re.compile(r"[A-Za-z0-9_-]{6,64}")
CAMPI = ("film", "serie", "st", "ep")


def _numero(v):
    try:
        v = float(v)
        return v if 0 <= v <= 86400 else 0.0
    except (TypeError, ValueError):
        return 0.0


def _titolo(video):
    """Solo i campi noti e del tipo giusto: arrivano dalla rete."""
    if not isinstance(video, dict):
        return None
    out = {k: str(video[k])[:300] for k in ("film", "serie") if video.get(k)}
    if "serie" in out:
        try:
            out.update(st=int(video["st"]), ep=int(video["ep"]))
        except (KeyError, TypeError, ValueError):
            return None
    if len(out) not in (1, 3):
        return None
    return dict(out, pos=_numero(video.get("pos")), durata=_numero(video.get("durata")), pausa=video.get("pausa") is True)


def ascolta(ident, nome, app, video, attesa=ATTESA, chiusura=None, sveglio=False):
    """Annota lo stato del dispositivo e aspetta un ordine: [] se in questo tempo non ce n'è."""
    if not isinstance(ident, str) or not _ID.fullmatch(ident):
        raise ValueError("dispositivo non valido")
    fine = time.monotonic() + max(0, min(ATTESA, _numero(attesa)))
    with _cambio:
        d = _aperti.setdefault(ident, {"coda": collections.deque(maxlen=10), "giro": 0})
        d["giro"] += 1
        giro = d["giro"]
        d.update(nome=str(nome or "Dispositivo")[:60], app=str(app or "")[:40], video=_titolo(video), contatto=time.monotonic(), aggiornato=time.monotonic())
        if sveglio:
            d["sveglio"] = time.monotonic()
        _cambio.notify_all()   # la richiesta di prima di questo dispositivo finisce subito
        for k in [k for k, x in _aperti.items() if time.monotonic() - x["contatto"] > 600]:
            del _aperti[k]
        while True:
            d["contatto"] = time.monotonic()
            if d["giro"] != giro:         # lo stesso dispositivo ha già fatto un'altra richiesta: gli ordini vanno a quella
                return []
            if d["coda"]:
                ordini = list(d["coda"])
                d["coda"].clear()
                return ordini
            resta = fine - time.monotonic()
            if resta <= 0 or (chiusura is not None and chiusura.is_set()):
                return []
            _cambio.wait(min(resta, 1))


def saluta(ident):
    """L'app si chiude o va in secondo piano."""
    with _cambio:
        _aperti.pop(ident, None)
        _cambio.notify_all()


def _vivi():
    ora = time.monotonic()
    return {k: d for k, d in _aperti.items() if ora - d["contatto"] < VIVO}


def _adesso(d):
    """Dove è arrivato ora: tra una notizia e l'altra il video è andato avanti."""
    v = d["video"]
    if v is None:
        return None
    pos = v["pos"] + (0 if v["pausa"] else time.monotonic() - d["aggiornato"])
    return dict(v, pos=min(pos, v["durata"]) if v["durata"] else pos)


def nome_app(app):
    """Il nome da mostrare: tra loro i dispositivi si presentano ancora con quello di prima, che riconoscono anche le versioni vecchie."""
    return str(app or "").replace("MyCinema", "CineFresh")


def elenco():
    with _cambio:
        return [{"id": k, "nome": d["nome"], "app": d["app"], "video": _adesso(d), "sveglio": d.get("sveglio")} for k, d in _vivi().items()]


def ordina(ident, ordine):
    with _cambio:
        d = _vivi().get(ident)
        if d is None:
            raise RuntimeError("Il dispositivo non è più collegato: apri CineFresh lì e riprova.")
        d["coda"].append(ordine)
        _cambio.notify_all()


def apri_pagina(pagina):
    """Una pagina da aprire nella finestra del PC. Se è ridotta a icona non ascolta: la trova appena torna davanti."""
    with _cambio:
        for d in _aperti.values():
            if d.get("app") == "MyCinema" and d.get("nome") == "PC":
                d["coda"].append({"ordine": "pagina", "pagina": pagina})
        _cambio.notify_all()


def guarda(ident, corpo, posizione=None, nome=""):
    video = _titolo(corpo)
    if video is None:
        raise RuntimeError("Titolo non valido.")
    ordine = {"ordine": "guarda", **{k: video[k] for k in CAMPI if k in video}}
    if nome:
        ordine["nome"] = nome
    if posizione is not None:
        ordine["posizione"] = round(max(0, posizione), 1)
    ordina(ident, ordine)


def sposta(da, a, nome=lambda video: ""):
    """Lo stesso video, dallo stesso punto, su un altro dispositivo; quello di prima si ferma."""
    with _cambio:
        vivi = _vivi()
        video = _adesso(vivi[da]) if da in vivi else None
    if video is None or a not in vivi or a == da:
        raise RuntimeError("Il dispositivo o la riproduzione non ci sono più.")
    guarda(a, video, video["pos"] - 3, nome(video))
    ordina(da, {"ordine": "ferma"})


def in_visione():
    return any(d["video"] for d in elenco())
