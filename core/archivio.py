"""Titoli che hai visto e poi cancellato dal PC.

Mentre una serie o un film è nella libreria ne teniamo una scheda breve (titolo, copertina, anno, episodi):
quando i file spariscono, Serie TV, Anime e Film continuano a mostrarli come «Non più sul PC».
Per quelli cancellati prima di questa versione la scheda si ricostruisce da TMDB, in sottofondo.
"""

import json
import logging
import os
import threading
import time

from core import android, catalogo

_blocco = threading.Lock()
_cerca_in_corso = threading.Lock()
TENTATIVI_PER_GIRO = 40   # ricerche TMDB al massimo per ogni giro in sottofondo


def _file():
    # schede dei titoli (non dati personali): una sola per tutti i profili; cosa hai visto resta nei visti del profilo
    return os.path.join(android.cartella_dati(), "archivio_titoli.json")


def carica():
    try:
        with open(_file(), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    d.setdefault("serie", {})   # {chiave: {"tipo", "titolo", "anno", "immagine", "voto", "trama", "totale", "tmdb"}}
    d.setdefault("film", {})
    d.setdefault("non_trovati", [])   # chiavi già cercate su TMDB senza risultato: non le cerchiamo più
    return d


def salva(d):
    percorso = _file()
    with _blocco:
        os.makedirs(os.path.dirname(percorso), exist_ok=True)
        tmp = percorso + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=1)
            os.replace(tmp, percorso)
        finally:
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass


def scheda_serie(s, totale):
    i = s.get("info") or {}
    return {"tipo": "anime" if s.get("anime") else "serie", "titolo": i.get("nome") or s["nome"],
            "anno": str(i.get("anno") or ""), "immagine": i.get("immagine"), "voto": i.get("voto"),
            "trama": (i.get("trama") or "")[:400], "totale": totale,
            "tmdb": i.get("id") if i.get("fonte") == "tmdb" else None,
            "identificazione_manuale": bool(i.get("identificazione_manuale"))}


def scheda_film(titolo, anno, fi):
    fi = fi or {}
    return {"tipo": "film", "titolo": titolo, "anno": str(anno or ""), "immagine": fi.get("immagine"),
            "voto": fi.get("voto"), "trama": (fi.get("trama") or "")[:400], "tmdb": fi.get("id"),
            "identificazione_manuale": bool(fi.get("identificazione_manuale"))}


def ricorda(serie, film):
    """serie/film: {chiave: scheda} di quello che è ora nella libreria. Scrive solo se qualcosa è cambiato."""
    d = carica()
    cambiato = False
    for sezione, nuove in (("serie", serie), ("film", film)):
        for k, v in nuove.items():
            vecchia = d[sezione].get(k) or {}
            # Una nuova associazione sostituisce i metadati del titolo precedente,
            # anche se il risultato corretto ha meno stagioni o nessuna immagine.
            if v.get("identificazione_manuale") and v.get("tmdb") and (
                v["tmdb"] != vecchia.get("tmdb") or not vecchia.get("identificazione_manuale")
            ):
                d[sezione][k] = dict(v)
                cambiato = True
                continue
            # non perdere copertina o episodi se questa volta TMDB/TVmaze non ha risposto
            unita = dict(v, **{c: vecchia[c] for c in ("immagine", "totale", "tmdb") if not v.get(c) and vecchia.get(c)})
            if sezione == "serie":
                # Dopo una pulizia o una scansione offline le sole puntate rimaste
                # sul disco non rappresentano più l'intera serie.
                unita["totale"] = max(vecchia.get("totale") or 0, unita.get("totale") or 0)
            if unita != vecchia:
                d[sezione][k] = unita
                cambiato = True
    if cambiato:
        salva(d)


def non_piu_sul_pc(dv, presenti_serie, presenti_film):
    """Titoli visti (almeno un episodio, o il film) che non sono più nella libreria.
    Ritorna (serie, film): liste di {"chiave", "nome", "visti", "anno"?, "scheda"|None}."""
    arch = carica()
    from core import identificazioni, visti
    associazioni = identificazioni.gruppi_serie()
    per_nome = {catalogo.chiave(n): v for v in associazioni.values() for n in v["nomi"]}
    serie, gia = [], set()
    for k, v in dv.get("serie", {}).items():
        gruppo = per_nome.get(k)
        principale = gruppo["principale"] if gruppo else v.get("nome") or k
        chiave = catalogo.chiave(principale) if gruppo else k
        alias = {catalogo.chiave(n) for n in gruppo["nomi"]} if gruppo else {k}
        if chiave in gia or alias & presenti_serie:
            continue
        n = len(visti.episodi_visti(dv, principale)) if gruppo else len(v.get("episodi") or {})
        if n:
            gia.add(chiave)
            scheda = arch["serie"].get(chiave) or arch["serie"].get(k)
            serie.append({"chiave": chiave, "nome": principale, "visti": n, "scheda": scheda})
    film = []
    for k, v in dv.get("film", {}).items():
        if k not in presenti_film:
            film.append({"chiave": k, "nome": v.get("nome") or k, "anno": v.get("anno"), "visti": 1,
                         "scheda": arch["film"].get(k)})
    return serie, film


def completa_da_tmdb(serie, film, log=logging.info):
    """In sottofondo: cerca su TMDB le schede che mancano (titoli cancellati prima di questa versione)."""
    from core import tmdb
    if not tmdb.attivo() or not _cerca_in_corso.acquire(blocking=False):
        return False
    try:
        d = carica()
        saltare = set(d["non_trovati"])
        mancano = [("serie", x) for x in serie if x["chiave"] not in saltare and (
            not x["scheda"] or (x["scheda"].get("tmdb") and
            time.time() - x["scheda"].get("pubblicati_controllati", 0) > 86400))] + \
                  [("film", x) for x in film if not x["scheda"] and x["chiave"] not in saltare]
        trovati = 0
        for sezione, x in mancano[:TENTATIVI_PER_GIRO]:
            try:
                if sezione == "serie":
                    sid = (x.get("scheda") or {}).get("tmdb") or tmdb.cerca_serie(x["nome"])
                    r = tmdb.chiama(f"/tv/{sid}") if sid else None
                    pubblicati = tmdb.episodi_pubblicati_per_stagione(r) if r else None
                    scheda = {"tipo": "anime" if tmdb._anime(r) else "serie",
                              "titolo": r.get("name") or x["nome"], "anno": (r.get("first_air_date") or "")[:4],
                              "immagine": tmdb.IMG + r["poster_path"] if r.get("poster_path") else None,
                              "voto": round(r.get("vote_average") or 0, 1) or None,
                              "trama": (r.get("overview") or "")[:400],
                              "totale": sum(pubblicati.values()) if pubblicati is not None else (x.get("scheda") or {}).get("totale", 0),
                              "pubblicati_controllati": time.time(), "tmdb": sid} if r else None
                else:
                    f = tmdb.cerca_film(x["nome"], x.get("anno"))
                    scheda = {"tipo": "film", "titolo": f["titolo"], "anno": f["anno"], "immagine": f["immagine"],
                              "voto": f["voto"], "trama": (f["trama"] or "")[:400], "tmdb": f["id"]} if f else None
            except Exception:
                logging.exception("archivio: ricerca TMDB di %s", x["nome"])
                continue
            if scheda:
                d[sezione][x["chiave"]] = scheda
                trovati += 1
            elif not x.get("scheda"):
                d["non_trovati"].append(x["chiave"])
        if mancano:
            salva(d)
            log(f"Titoli non più sul PC: {trovati} schede ritrovate su TMDB")
        return bool(trovati)
    finally:
        _cerca_in_corso.release()


def presenti(analisi, film):
    """Chiavi di quello che è ora nella libreria (nome della cartella e nome ufficiale)."""
    from core import media
    ks = {k for s in analisi or [] for k in media.chiavi_serie(s)}
    kf = {catalogo.chiave(t) for t, _, _ in film or []}
    return ks, kf


def cerca_copertine(voci, log=logging.info):
    """In sottofondo: copertine dei titoli che non sono né nella libreria né nell'archivio
    (es. le Ultime riproduzioni). voci: [("serie" | "film", nome)]. Ritorna quante ne ha trovate."""
    from core import tmdb
    if not voci or not tmdb.attivo() or not _cerca_in_corso.acquire(blocking=False):
        return 0
    try:
        d = carica()
        saltare = set(d["non_trovati"])
        trovati, fatti = 0, 0
        for sezione, nome in voci:
            k = catalogo.chiave(nome)
            if not k or k in saltare or k in d[sezione] or fatti >= TENTATIVI_PER_GIRO:
                continue
            fatti += 1
            try:
                if sezione == "serie":
                    sid = tmdb.cerca_serie(nome)
                    r = tmdb.chiama(f"/tv/{sid}") if sid else None
                    scheda = {"tipo": "anime" if tmdb._anime(r) else "serie", "titolo": r.get("name") or nome,
                              "anno": (r.get("first_air_date") or "")[:4],
                              "immagine": tmdb.IMG + r["poster_path"] if r.get("poster_path") else None,
                              "voto": round(r.get("vote_average") or 0, 1) or None, "trama": "",
                              "totale": r.get("number_of_episodes") or 0, "tmdb": sid} if r else None
                else:
                    f = tmdb.cerca_film(nome)
                    scheda = {"tipo": "film", "titolo": f["titolo"], "anno": f["anno"], "immagine": f["immagine"],
                              "voto": f["voto"], "trama": "", "tmdb": f["id"]} if f else None
            except Exception:
                logging.exception("copertina di %s", nome)
                continue
            if scheda and scheda.get("immagine"):
                d[sezione][k] = scheda
                trovati += 1
            else:
                d["non_trovati"].append(k)
                saltare.add(k)
        if fatti:
            salva(d)
            log(f"Copertine ritrovate su TMDB: {trovati} di {fatti}")
        return trovati
    finally:
        _cerca_in_corso.release()
