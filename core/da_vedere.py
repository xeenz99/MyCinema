"""Lista «da recuperare»: episodi, stagioni e film che vuoi procurarti o guardare.

Quando un elemento della lista arriva nella cartella dei film (per esempio con la Raccolta) lo tolgo
dalla lista e te lo dico.
"""

import time
import threading

from core import catalogo, profili, percorsi_profili, registri


_blocco = threading.RLock()


def _file():
    return percorsi_profili.percorso_personale("da_vedere.json")


def elenco():
    return registri.leggi(_file(), list)


def _modificabile():
    return registri.leggi(_file(), list, rigorosa=True)


def _salva(voci):
    registri.scrivi(_file(), voci)


def chiave_voce(v):
    if v["tipo"] == "episodio":
        return f"ep|{catalogo.chiave(v['nome'])}|{v['stagione']}|{v['episodio']}"
    if v["tipo"] == "film":
        return f"film|{catalogo.chiave(v['nome'])}|{v.get('anno') or ''}"
    return f"serie|{catalogo.chiave(v['nome'])}"


def aggiungi(*voci):
    """voce: {"tipo": "episodio"|"film"|"serie", "nome", "stagione", "episodio", "titolo", "anno", "uscita",
    "immagine", "trama", "url"}. Restituisce quante sono nuove."""
    with profili.mantieni_attivo(), _blocco:
        lista = _modificabile()
        gia = {chiave_voce(v) for v in lista}
        nuove = 0
        for v in voci:
            v = dict(v)
            v["id"] = chiave_voce(v)
            if v["id"] in gia:
                continue
            v["aggiunto"] = time.strftime("%Y-%m-%d")
            v["aggiunto_ts"] = time.time()
            if isinstance(v.get("uscita"), (tuple, list)) or hasattr(v.get("uscita"), "isoformat"):
                v["uscita"] = v["uscita"].isoformat() if hasattr(v["uscita"], "isoformat") else None
            lista.append(v)
            gia.add(v["id"])
            nuove += 1
        _salva(lista)
        return nuove


def togli(*ids):
    with profili.mantieni_attivo(), _blocco:
        _salva([v for v in _modificabile() if v["id"] not in ids])


def contiene(v):
    return chiave_voce(v) in {x["id"] for x in elenco()}


def arrivati(analisi, film):
    """Toglie dalla lista quello che adesso è nella libreria. Restituisce le voci arrivate."""
    with profili.mantieni_attivo(), _blocco:
        lista = _modificabile()
        if not lista:
            return []
        episodi = {}
        for s in analisi or []:
            for k in {catalogo.chiave(s["nome"]), catalogo.chiave(s["info"].get("nome") or s["nome"])}:
                episodi[k] = s["locale"]
        film_k = {}
        for t, anno, _ in film or []:
            film_k.setdefault(catalogo.chiave(t), []).append(anno)
        restano, arrivate = [], []
        for v in lista:
            k = catalogo.chiave(v["nome"])
            if v["tipo"] == "episodio" and v["episodio"] in episodi.get(k, {}).get(v["stagione"], {}):
                arrivate.append(v)
            elif v["tipo"] == "film" and any(catalogo.stesso_anno(v.get("anno"), a) for a in film_k.get(k, [])):
                arrivate.append(v)
            elif v["tipo"] == "serie" and k in episodi:
                arrivate.append(v)
            else:
                restano.append(v)
        if arrivate:
            _salva(restano)
        return arrivate
