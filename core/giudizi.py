"""Pollice su o giù a un film o a una serie: serve ai consigli. Per ogni profilo."""
import threading
import time

from core import percorsi_profili, profili, registri

_blocco = threading.RLock()
PESO_SU = 6.0        # più di qualunque titolo solo guardato (peso_serie arriva a 5)
PESO_GIU = -4.0


def _file():
    return percorsi_profili.percorso_personale("giudizi.json")


def _leggi():
    return registri.leggi(_file(), dict)


def chiave(tipo, tmdb):
    return f"{'movie' if tipo in ('film', 'movie') else 'tv'}:{int(tmdb)}"


def di(tipo, tmdb):
    """1, -1 o 0."""
    try:
        v = _leggi().get(chiave(tipo, tmdb)) if tmdb else None
    except (TypeError, ValueError):
        return 0
    return v.get("voto") if isinstance(v, dict) and v.get("voto") in (1, -1) else 0


def segna(tipo, tmdb, voto, nome=""):
    if voto not in (1, 0, -1):
        raise ValueError("voto non valido")
    with profili.mantieni_attivo(), _blocco:
        d = registri.per_modificare(_file(), dict)
        d.pop(chiave(tipo, tmdb), None)
        if voto:
            d[chiave(tipo, tmdb)] = {"voto": voto, "nome": str(nome)[:200], "quando": time.strftime("%Y-%m-%d")}
        registri.scrivi(_file(), d)


def applica(sorgenti, gia):
    """I giudizi cambiano il peso delle sorgenti dei consigli; un titolo giudicato ma non più sul PC conta lo stesso. Aggiorna gia."""
    voti = {k: v for k, v in _leggi().items() if isinstance(v, dict) and v.get("voto") in (1, -1)}
    out = []
    for s in sorgenti:
        v = voti.pop(f"{s['tipo']}:{s['id']}", None)
        out.append(dict(s, peso=PESO_SU if v["voto"] > 0 else PESO_GIU, visto=s.get("visto", True) or v["voto"] > 0) if v else s)
    for k, v in voti.items():
        tipo, _, ident = k.partition(":")
        if tipo in ("tv", "movie") and ident.isdigit():
            gia.add((tipo, int(ident)))
            out.append({"tipo": tipo, "id": int(ident), "nome": v.get("nome") or "", "visto": True, "peso": PESO_SU if v["voto"] > 0 else PESO_GIU})
    return out
