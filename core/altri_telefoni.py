"""Scaricare un video anche sugli altri telefoni di casa.

Il PC non può chiamare un telefono con l'app chiusa: si segna che cosa deve scaricare e lui lo prende la prossima volta che la apre.
Se l'app è aperta lo sa subito."""
import datetime as dt
import os
import threading

from core import android, dispositivi, registri

APP = ("MyCinema per Android", "MyCinema per iPhone")
GIORNI = 90          # un telefono che non si vede da tanto non si propone più
MASSIMO = 200        # voci in attesa per telefono
_blocco = threading.Lock()
_visti = {}          # {ident: (nome, giorno)}: si riscrive solo quando cambia qualcosa


def _file():
    return os.path.join(android.cartella_dati(), "altri_telefoni.json")


def _leggi():
    d = registri.leggi(_file(), dict) or {}
    return {k: v for k, v in d.items() if isinstance(v, dict)}


def ricorda(ident, nome, app):
    """Un telefono con l'app MyCinema ha parlato con il PC."""
    ora = dt.datetime.now().isoformat(timespec="seconds")
    if app not in APP or _visti.get(ident) == (nome, ora[:13]):   # si riscrive al massimo una volta l'ora
        return
    with _blocco:
        d = registri.per_modificare(_file(), dict) or {}
        prima = d.get(ident) or {}
        d[ident] = dict(prima, nome=str(nome or "Telefono")[:60], app=app, visto=ora, dal=prima.get("dal") or ora)
        registri.scrivi(_file(), d)
        _visti[ident] = (nome, ora[:13])


def _sostituito(v, tutti):
    """L'app reinstallata ha un codice nuovo: quello di prima, che da allora non si vede più, è lo stesso telefono."""
    return any(x is not v and (x.get("nome"), x.get("app")) == (v.get("nome"), v.get("app")) and (x.get("dal") or "") > (v.get("visto") or "")
               for x in tutti)


def elenco(escluso=""):
    limite = (dt.date.today() - dt.timedelta(days=GIORNI)).isoformat()
    tutti = _leggi()
    return [{"id": k, "nome": v.get("nome") or "Telefono", "app": dispositivi.nome_app(v.get("app")), "in_attesa": len(v.get("attesa") or [])}
            for k, v in sorted(tutti.items(), key=lambda x: x[1].get("visto") or "", reverse=True)
            if k != escluso and (v.get("visto") or "") >= limite and not _sostituito(v, tutti.values())]


def _chiave(v):
    return tuple(v.get(k) for k in dispositivi.CAMPI)


def chiedi(a, voci):
    """Mette in attesa i titoli per questi telefoni. Restituisce i nomi di quelli che li scaricheranno."""
    buone = []
    for v in voci if isinstance(voci, list) else []:
        cosa = dispositivi._titolo(v)
        if cosa:
            buone.append({**{k: cosa[k] for k in dispositivi.CAMPI if k in cosa}, **{k: str(v.get(k) or "")[:300] for k in ("titolo", "sotto", "poster")}})
    nomi = []
    if not buone:
        return nomi
    with _blocco:
        d = registri.per_modificare(_file(), dict) or {}
        for ident in dict.fromkeys(a if isinstance(a, list) else []):
            if ident not in d:
                continue
            attesa = d[ident].get("attesa") or []
            gia = {_chiave(v) for v in attesa}
            d[ident]["attesa"] = (attesa + [v for v in buone if _chiave(v) not in gia])[:MASSIMO]
            nomi.append((ident, d[ident].get("nome") or "Telefono"))
        if nomi:
            registri.scrivi(_file(), d)
    for ident, _ in nomi:
        try:
            dispositivi.ordina(ident, {"ordine": "scarichi"})
        except RuntimeError:
            pass   # app chiusa: li prende quando si riapre
    return [n for _, n in nomi]


def per(ident):
    return (_leggi().get(ident) or {}).get("attesa") or []


def presi(ident, voci):
    """Il telefono li ha messi in fila: non si propongono più."""
    fatte = {_chiave(v) for v in voci if isinstance(v, dict)}
    with _blocco:
        d = registri.per_modificare(_file(), dict) or {}
        if ident not in d:
            return False
        d[ident]["attesa"] = [v for v in d[ident].get("attesa") or [] if _chiave(v) not in fatte]
        registri.scrivi(_file(), d)
    return True
