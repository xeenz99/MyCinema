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

from core import android, catalogo, registri

_blocco = threading.RLock()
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
            registri.sostituisci(tmp, percorso)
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
            "trama": catalogo.accorcia(i.get("trama") or "", 400), "totale": totale,
            "tmdb": i.get("id") if i.get("fonte") == "tmdb" else None,
            "identificazione_manuale": bool(i.get("identificazione_manuale"))}


def scheda_film(titolo, anno, fi):
    fi = fi or {}
    return {"tipo": "film", "titolo": titolo, "anno": str(anno or ""), "immagine": fi.get("immagine"),
            "voto": fi.get("voto"), "trama": catalogo.accorcia(fi.get("trama") or "", 400), "tmdb": fi.get("id"),
            "identificazione_manuale": bool(fi.get("identificazione_manuale"))}


def ricorda(serie, film, precedente=None):
    """serie/film: {chiave: scheda} di quello che è ora nella libreria. Scrive solo se qualcosa è cambiato."""
    with _blocco:
        d = carica()
        cambiato = False
        for sezione, nuove in (("serie", serie), ("film", film)):
            for k, v in nuove.items():
                attuale = d[sezione].get(k)
                if precedente is not None and attuale != precedente.get(sezione, {}).get(k):
                    continue  # una scheda concorrente verrà riletta al prossimo giro
                vecchia = attuale or {}
                # Una nuova associazione sostituisce i metadati del titolo precedente,
                # anche se il risultato corretto ha meno stagioni o nessuna immagine.
                if v.get("identificazione_manuale") and v.get("tmdb") and (
                    v["tmdb"] != vecchia.get("tmdb") or not vecchia.get("identificazione_manuale")
                ):
                    unita = dict(v)
                elif (vecchia.get("identificazione_manuale") and not v.get("identificazione_manuale")
                      and v.get("tmdb") != vecchia.get("tmdb")):
                    continue  # una scansione automatica non sostituisce un'associazione manuale
                else:
                    unita = dict(vecchia, **v)
                    if v.get("tmdb") and vecchia.get("tmdb") and v["tmdb"] != vecchia["tmdb"]:
                        unita = dict(v)  # nessun metadato di un titolo diverso
                    else:
                        for campo in ("immagine", "totale", "tmdb", "generi"):
                            if not v.get(campo) and vecchia.get(campo):
                                unita[campo] = vecchia[campo]
                        if sezione == "serie":
                            # Una scansione locale parziale non rappresenta l'intera serie.
                            unita["totale"] = max(vecchia.get("totale") or 0, unita.get("totale") or 0)
                        if vecchia.get("identificazione_manuale"):
                            unita["identificazione_manuale"] = True
                if unita != vecchia:
                    d[sezione][k] = unita
                    cambiato = True
                if k in d.get("non_trovati", []):
                    d["non_trovati"] = [x for x in d["non_trovati"] if x != k]
                    cambiato = True
        if cambiato:
            salva(d)


def aggiorna_generi(aggiornamenti):
    """Completa i generi soltanto per l'identità TMDB ancora associata al titolo."""
    with _blocco:
        d = carica()
        cambiato = False
        for sezione, voci in aggiornamenti.items():
            for chiave, (tmdb_id, generi) in voci.items():
                scheda = d[sezione].get(chiave)
                if (scheda is not None and tmdb_id and str(scheda.get("tmdb")) == str(tmdb_id)
                        and not scheda.get("generi")):
                    scheda["generi"] = generi
                    cambiato = True
        if cambiato:
            salva(d)


def _applica_ricerche(risultati):
    """Applica solo i campi ancora coerenti con lo snapshot precedente alla rete."""
    with _blocco:
        d = carica()
        cambiato = False
        trovati = 0
        for sezione, chiave, prima, scheda in risultati:
            attuale = d[sezione].get(chiave)
            if scheda is None:
                if prima is None and attuale is None and chiave not in d["non_trovati"]:
                    d["non_trovati"].append(chiave)
                    cambiato = True
                continue
            if prima is None:
                if attuale is not None:
                    continue
                unita = dict(scheda)
            else:
                if attuale is None or any(attuale.get(c) != prima.get(c)
                                          for c in ("tmdb", "identificazione_manuale")):
                    continue
                unita = dict(attuale)
                for campo, valore in scheda.items():
                    if campo == "pubblicati_controllati" and attuale.get("totale") != prima.get("totale"):
                        continue
                    if campo in ("immagine", "voto", "trama", "anno") and not valore and attuale.get(campo):
                        continue
                    if attuale.get(campo) == prima.get(campo):
                        unita[campo] = valore
            if unita != attuale:
                d[sezione][chiave] = unita
                trovati += 1
                cambiato = True
            if chiave in d["non_trovati"]:
                d["non_trovati"] = [x for x in d["non_trovati"] if x != chiave]
                cambiato = True
        if cambiato:
            salva(d)
        return trovati


def _anno_serie_coerente(nome, anno):
    """An explicit edition cannot use another premiere year or an unknown year."""
    richiesto = catalogo.anno_serie(nome)
    return not richiesto or richiesto == str(anno or "")


def non_piu_sul_pc(dv, presenti_serie, presenti_film):
    """Titoli visti (almeno un episodio, o il film) che non sono più nella libreria.
    Ritorna (serie, film): liste di {"chiave", "nome", "visti", "anno"?, "scheda"|None}."""
    arch = carica()
    from core import identificazioni, visti
    associazioni = identificazioni.gruppi_serie_non_ambigui(identificazioni.gruppi_serie())
    per_nome = {catalogo.chiave(n): v for v in associazioni.values() for n in v["nomi"]
                if catalogo.alias_stessa_edizione(v["principale"], n)}
    serie, gia = [], set()
    for k, v in dv.get("serie", {}).items():
        gruppo = per_nome.get(k)
        principale = gruppo["principale"] if gruppo else v.get("nome") or k
        chiave = catalogo.chiave(principale) if gruppo else k
        alias = {catalogo.chiave(n) for n in gruppo["nomi"]
                 if catalogo.alias_stessa_edizione(principale, n)} if gruppo else {k}
        if chiave in gia or alias & presenti_serie:
            continue
        n = len(visti.episodi_visti(dv, principale)) if gruppo else len(v.get("episodi") or {})
        if n:
            gia.add(chiave)
            scheda = arch["serie"].get(chiave) or arch["serie"].get(k)
            if scheda and not _anno_serie_coerente(principale, scheda.get("anno")):
                scheda = None  # show the historic identity, not another edition's metadata
            serie.append({"chiave": chiave, "nome": principale, "visti": n, "scheda": scheda})
    film = []
    for k, v in dv.get("film", {}).items():
        if k not in presenti_film:
            film.append({"chiave": k, "nome": v.get("nome") or k, "anno": v.get("anno"), "visti": 1,
                         "scheda": arch["film"].get(k)})
    return serie, film


def senza_generi(scheda):
    """Film ricordato prima che si salvassero i generi: si ricontrolla al massimo una volta al giorno."""
    return bool(scheda and scheda.get("tmdb") and not scheda.get("generi")
                and time.time() - (scheda.get("generi_controllati") or 0) > 86400)


def completa_da_tmdb(serie, film, log=logging.info):
    """In sottofondo: cerca su TMDB le schede che mancano (titoli cancellati prima di questa versione)."""
    from core import tmdb
    if not tmdb.attivo() or not _cerca_in_corso.acquire(blocking=False):
        return False
    try:
        d = carica()
        saltare = set(d["non_trovati"])
        mancano = []
        for sezione, voci in (("serie", serie), ("film", film)):
            for x in voci:
                prima = d[sezione].get(x["chiave"])
                if x["chiave"] not in saltare and (not prima or (
                    sezione == "serie" and prima.get("tmdb") and
                    time.time() - (prima.get("pubblicati_controllati") or 0) > 86400
                ) or sezione == "film" and senza_generi(prima)):
                    mancano.append((sezione, x, prima))
        risultati = []
        for sezione, x, prima in mancano[:TENTATIVI_PER_GIRO]:
            try:
                if sezione == "serie":
                    sid = (prima or {}).get("tmdb") or tmdb.cerca_serie(x["nome"])
                    r = tmdb.chiama(f"/tv/{sid}") if sid else None
                    if r and not _anno_serie_coerente(x["nome"], (r.get("first_air_date") or "")[:4]):
                        continue  # contradictory evidence is neither a match nor a permanent miss
                    pubblicati = tmdb.episodi_pubblicati_per_stagione(r) if r else None
                    scheda = {"tipo": "anime" if tmdb._anime(r) else "serie",
                              "titolo": r.get("name") or x["nome"], "anno": (r.get("first_air_date") or "")[:4],
                              "immagine": tmdb.IMG + r["poster_path"] if r.get("poster_path") else None,
                              "voto": round(r.get("vote_average") or 0, 1) or None,
                              "trama": catalogo.accorcia(r.get("overview") or "", 400),
                              "totale": sum(pubblicati.values()) if pubblicati is not None else (prima or {}).get("totale", 0),
                              "tmdb": sid} if r else None
                    if scheda is not None and pubblicati is not None:
                        scheda["pubblicati_controllati"] = time.time()
                elif prima:
                    dettagli = tmdb.dettagli_film(prima["tmdb"]) or {}
                    scheda = {"generi": dettagli.get("generi") or [], "generi_controllati": time.time()}
                else:
                    f = tmdb.cerca_film(x["nome"], x.get("anno"))
                    scheda = {"tipo": "film", "titolo": f["titolo"], "anno": f["anno"], "immagine": f["immagine"],
                              "voto": f["voto"], "trama": catalogo.accorcia(f["trama"] or "", 400), "tmdb": f["id"],
                              "generi": f.get("generi") or []} if f else None
            except Exception:
                logging.exception("archivio: ricerca TMDB di %s", x["nome"])
                continue
            risultati.append((sezione, x["chiave"], prima, scheda))
        trovati = _applica_ricerche(risultati) if risultati else 0
        if mancano:
            log(f"Titoli non più sul PC: {trovati} schede ritrovate su TMDB")
        return bool(trovati)
    finally:
        _cerca_in_corso.release()


def presenti(analisi, film):
    """Chiavi di quello che è ora nella libreria (nome della cartella e nome ufficiale)."""
    from core import media, visti
    ks = {k for s in analisi or [] for k in media.chiavi_serie(s)}
    kf = {k for t, _, _ in film or [] for k in visti.chiavi_film(t)}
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
        risultati, fatti = [], 0
        for sezione, nome in voci:
            k = catalogo.chiave(nome)
            if not k or k in saltare or k in d[sezione] or fatti >= TENTATIVI_PER_GIRO:
                continue
            fatti += 1
            saltare.add(k)
            try:
                if sezione == "serie":
                    sid = tmdb.cerca_serie(nome)
                    r = tmdb.chiama(f"/tv/{sid}") if sid else None
                    if r and not _anno_serie_coerente(nome, (r.get("first_air_date") or "")[:4]):
                        continue
                    pubblicati = tmdb.episodi_pubblicati_per_stagione(r) if r else None
                    scheda = {"tipo": "anime" if tmdb._anime(r) else "serie", "titolo": r.get("name") or nome,
                              "anno": (r.get("first_air_date") or "")[:4],
                              "immagine": tmdb.IMG + r["poster_path"] if r.get("poster_path") else None,
                              "voto": round(r.get("vote_average") or 0, 1) or None, "trama": "",
                              "totale": sum(pubblicati.values()) if pubblicati is not None else 0,
                              "tmdb": sid} if r else None
                    if scheda is not None and pubblicati is not None:
                        scheda["pubblicati_controllati"] = time.time()
                else:
                    f = tmdb.cerca_film(nome)
                    scheda = {"tipo": "film", "titolo": f["titolo"], "anno": f["anno"], "immagine": f["immagine"],
                              "voto": f["voto"], "trama": "", "tmdb": f["id"]} if f else None
            except Exception:
                logging.exception("copertina di %s", nome)
                continue
            risultati.append((sezione, k, None, scheda if scheda and scheda.get("immagine") else None))
        trovati = _applica_ricerche(risultati) if risultati else 0
        if fatti:
            log(f"Copertine ritrovate su TMDB: {trovati} di {fatti}")
        return trovati
    finally:
        _cerca_in_corso.release()
