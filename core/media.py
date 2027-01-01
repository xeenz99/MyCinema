"""Film e serie TV: libreria dalla cartella del PC, episodi mancanti, uscite e consigli.

I dati delle serie (episodi, date di uscita, generi, locandine) vengono da TVmaze, gratuito e senza registrazione.
Tutto viene tenuto in una cache sul PC per qualche ora, così il programma resta veloce e funziona anche offline
con gli ultimi dati scaricati.
"""

import datetime as dt
import json
import logging
import os
import re
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

from core import android, cache_layout, catalogo, identificazioni, impostazioni, tmdb, rete_sicura
from core.sincronizza import elenco_locale

API = "https://api.tvmaze.com"
DURATA_CACHE = 12 * 3600
RE_EPISODIO_NUOVO = re.compile(r"^(Serie TV|Anime)/([^/]+)/Stagione (\d+)/.* - S(\d+)E(\d+)(?:-E(\d+))?", re.I)
RE_FILM_NUOVO = re.compile(r"^Film/(.+) \((\d{4})\)", re.I)


# --------------------------------------------------------------------------- libreria locale
def _edizioni_acquisite(film):
    """Recover a release label lost during a previous import only for the same verified file."""
    from core import raccolta
    try:
        operazioni = raccolta.stato(strict=True)["storico"]
    except (OSError, ValueError, TypeError, KeyError):
        return film
    origini = {o["a"]: o for o in operazioni if isinstance(o, dict) and isinstance(o.get("a"), str)
               and isinstance(o.get("da"), str) and o.get("identita") and not o.get("gia_presente")}
    for i, (titolo, anno, p) in enumerate(film):
        op = origini.get(p)
        if not op or catalogo.edizione(titolo):
            continue
        a = catalogo.analizza(os.path.basename(op["da"]))
        ed = catalogo.edizione(a.get("titolo"))
        if a["tipo"] != "film" or not ed or catalogo.chiave(ed[0]) != catalogo.chiave(titolo):
            continue
        try:
            if list(raccolta._impronta_temporaneo(p)) == op["identita"]:
                film[i] = a["titolo"], a["anno"], p
        except OSError:
            continue
    return film


def libreria(cartella, online=False, inventario=None, osservazione=None):
    """Serie e film nella cartella del PC.
    Restituisce ({serie: {stagione: {episodio: percorso}}}, [(titolo, anno, percorso)])."""
    locali = elenco_locale(cartella, osservazione) if osservazione is not None else elenco_locale(cartella)
    mappa = catalogo.nuovi_nomi_cartella(cartella, list(locali), True, online)
    serie, film = {}, []
    libreria.anime = set()
    for rel, nuovo in mappa.items():
        if os.path.splitext(nuovo)[1].lower() not in catalogo.VIDEO:
            continue
        m = RE_EPISODIO_NUOVO.match(nuovo)
        if m:
            nome = m.group(2)
            storico = identificazioni.storico_percorso(locali[rel][1], "serie")
            if storico and (not catalogo.anno_serie(nome) or catalogo.alias_stessa_edizione(nome, storico)):
                nome = storico
            st = int(m.group(4))
            if m.group(1).lower() == "anime":
                libreria.anime.add(nome)
            primo, ultimo = int(m.group(5)), int(m.group(6) or m.group(5))
            for ep in range(primo, ultimo + 1):
                percorso = locali[rel][1]
                serie.setdefault(nome, {}).setdefault(st, {})[ep] = percorso
                if inventario is not None:
                    copie = inventario.setdefault(nome, {}).setdefault((st, ep), [])
                    # Conserva tutte le copie, con la scelta precedente della libreria al primo posto.
                    if percorso in copie:
                        copie.remove(percorso)
                    copie.insert(0, percorso)
            continue
        m = RE_FILM_NUOVO.match(nuovo)
        if m:
            film.append((m.group(1), int(m.group(2)), locali[rel][1]))
    if osservazione is not None:
        from core.file_mancanti import chiave
        percorsi = {p for _, _, p in film}
        if inventario is not None:
            percorsi.update(p for episodi in inventario.values() for copie in episodi.values() for p in copie)
        else:
            percorsi.update(p for stagioni in serie.values() for eps in stagioni.values() for p in eps.values())
        osservazione["riconosciuti"] = {chiave(p) for p in percorsi}
    if film:
        film = _edizioni_acquisite(film)
    film.sort(key=lambda f: f[0].lower())
    return dict(sorted(serie.items(), key=lambda kv: kv[0].lower())), film


# --------------------------------------------------------------------------- TVmaze con cache
def _file_cache():
    return os.path.join(android.cartella_dati(), "media_cache.json")


def _carica_cache():
    """Archivio di TVmaze (in SQLite: si legge e si scrive solo quello che serve)."""
    from core import archivio_db
    return archivio_db.archivio("tvmaze", _file_cache())


def _salva_cache(cache):
    try:
        if hasattr(cache, "salva"):
            cache.salva()
        else:
            with open(_file_cache(), "w", encoding="utf-8") as f:
                json.dump(cache, f, ensure_ascii=False)
    except Exception:
        logging.exception("salvataggio archivio tvmaze")


def _controlla_stop(stop):
    if stop is not None and stop.is_set():
        raise InterruptedError("Verifica interrotta")


def _scarica(percorso, timeout=12, stop=None):
    req = urllib.request.Request(API + percorso, headers={"User-Agent": "MyCinema"})
    for tentativo in range(3):
        _controlla_stop(stop)
        try:
            with rete_sicura.apri_api(req, {"api.tvmaze.com"}, timeout) as r:
                dati = json.loads(r.read().decode("utf-8", "replace"))
                _controlla_stop(stop)
                return dati
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            if exc.code == 429:
                attesa = 2 + tentativo * 2
                if stop is not None:
                    if stop.wait(attesa):
                        raise InterruptedError("Verifica interrotta")
                else:
                    time.sleep(attesa)
                continue
            raise
    return None


def _ottieni(cache, chiave_cache, percorso, durata=DURATA_CACHE, forza=False, stop=None):
    _controlla_stop(stop)
    voce = cache.get(chiave_cache)
    if voce and not forza and time.time() - voce.get("t", 0) < durata:
        return voce["dati"]
    try:
        dati = _scarica(percorso, stop=stop)
    except InterruptedError:
        raise
    except Exception:
        _controlla_stop(stop)
        return voce["dati"] if voce else None
    _controlla_stop(stop)
    cache[chiave_cache] = {"t": time.time(), "dati": dati}
    return dati


def italiano():
    """Testi e nomi in italiano: servono la chiave TMDB e l'opzione accesa (di base è accesa)."""
    return tmdb.attivo() and impostazioni.carica().get("nomi_italiani", True)


def scheda_serie(nome, cache, forza=False, stop=None, anime=False):
    """Dati della serie con tutti gli episodi. None se non trovata o senza internet e senza cache.
    Con la chiave TMDB i testi sono in italiano; altrimenti TVmaze (in inglese)."""
    _controlla_stop(stop)
    manuale = identificazioni.leggi("serie", nome)
    if manuale:
        try:
            sc = tmdb.scheda_serie(nome, id_tmdb=manuale["id"], verifica_ordine_visuale=True) if tmdb.attivo() else None
        except RuntimeError:
            sc = None
        _controlla_stop(stop)
        return dict(sc, identificazione_manuale=True) if sc else None
    if tmdb.attivo():
        try:
            sc = tmdb.scheda_serie(nome, verifica_ordine_visuale=True, **({"anime": True} if anime else {}))
            _controlla_stop(stop)
            if sc:
                return sc
        except RuntimeError:
            _controlla_stop(stop)
    return None if catalogo.anno_serie(nome) else _scheda_tvmaze(nome, cache, forza, stop)


def _scheda_tvmaze(nome, cache, forza=False, stop=None):
    q = urllib.parse.quote(nome)
    sc = _ottieni(cache, f"serie:{catalogo.chiave(nome)}", f"/singlesearch/shows?q={q}&embed[]=episodes"
                 f"&embed[]=nextepisode", forza=forza, stop=stop)
    if sc:
        titoli = [sc.get("name", "")] + [v.get("name", "") for v in sc.get("akas") or [] if isinstance(v, dict)]
        if any(tmdb._nome_identificazione(t) == tmdb._nome_identificazione(nome) for t in titoli if t):
            return sc
    return None


def _testo(html_breve):
    return re.sub(r"<[^>]+>", "", html_breve or "").strip()


def _data(s):
    try:
        return dt.date.fromisoformat(s) if s else None
    except ValueError:
        return None


def confronta(stagioni_locali, scheda, oggi=None):
    """Per ogni stagione: episodi che hai, che mancano (già usciti) e in arrivo.
    Restituisce {stagione: {"hai": [..], "mancano": [(n, titolo, data)], "arrivo": [(n, titolo, data)],
                            "totale": n_usciti}} e le info della serie."""
    oggi = oggi or dt.date.today()
    episodi = ((scheda or {}).get("_embedded") or {}).get("episodes") or []
    per_stagione = {}
    for e in episodi:
        if e.get("number") is None or e.get("type", "regular") != "regular":
            continue
        per_stagione.setdefault(e["season"], []).append(e)
    out = {}
    for st in sorted(set(per_stagione) | set(stagioni_locali)):
        hai = sorted(stagioni_locali.get(st, {}))
        mancano, arrivo, usciti = [], [], 0
        contati = set()
        for e in sorted(per_stagione.get(st, []), key=lambda x: x["number"]):
            if e["number"] in contati:
                continue
            contati.add(e["number"])
            data = _data(e.get("airdate"))
            if data and data > oggi:
                arrivo.append((e["number"], e.get("name", ""), data))
                continue
            if data is None and e["number"] not in hai:
                continue
            usciti += 1
            if e["number"] not in stagioni_locali.get(st, {}):
                mancano.append((e["number"], e.get("name", ""), data))
        out[st] = {"hai": hai, "mancano": mancano, "arrivo": arrivo, "totale": max(usciti, len(set(hai) - {n for n, _, _ in arrivo}))}
    return out


def info(scheda):
    if not scheda:
        return {}
    prossimo = ((scheda.get("_embedded") or {}).get("nextepisode")) or {}
    rating = (scheda.get("rating") or {}).get("average")
    rete = (scheda.get("network") or scheda.get("webChannel") or {}).get("name", "")
    return {"id": scheda.get("id"), "identificazione_manuale": bool(scheda.get("identificazione_manuale")),
            "nome": scheda.get("name", ""), "stato": scheda.get("stato_it") or {
        "Running": "In corso", "Ended": "Conclusa",
            "To Be Determined": "In attesa di rinnovo", "In Development": "In sviluppo"}.get(scheda.get("status"),
                                                                                            scheda.get("status", "")),
            "generi": scheda.get("genres") or [], "voto": rating, "rete": rete, "anno": (scheda.get("premiered") or "")[:4],
            "trama": catalogo.accorcia(_testo(scheda.get("summary")), 600), "immagine": (scheda.get("image") or {}).get("medium"),
            "sfondo": scheda.get("sfondo"),
            "url": scheda.get("url"), "tipo": scheda.get("type", ""), "lingua": scheda.get("language", ""),
            "anime": bool(scheda.get("anime")), "fonte": "tmdb" if scheda.get("stato_it") is not None else "tvmaze",
            "prossimo": (prossimo.get("season"), prossimo.get("number"), prossimo.get("name", ""),
                         _data(prossimo.get("airdate"))) if prossimo else None}


def _numeri_verificati(scheda):
    """({season: known numbers}, ambiguous seasons) according to the provider."""
    episodi = (scheda.get("_embedded") or {}).get("episodes") or []
    verificati, ambigui = {}, set()
    for e in episodi:
        st, n = e.get("season"), e.get("number")
        if type(st) is not int or st <= 0 or type(n) is not int or n <= 0:
            continue
        if e.get("type", "regular") != "regular":
            ambigui.add(st)
            continue
        numeri = verificati.setdefault(st, set())
        if n in numeri:
            ambigui.add(st)
        numeri.add(n)
    return verificati, ambigui


def lacune_da_vedere(s, stagioni, ordine=None):
    """Episodes still to watch that are missing in the seasons kept on the PC: the ones already watched are not missing.

    `stagioni` are the rows of the page, `ordine` the numbering it shows; a season with an uncertain numbering is left out."""
    if s.get("riconciliazione_incerta") or s.get("visti_archiviati"):
        return []
    scheda = s.get("_scheda")
    if not isinstance(scheda, dict) or not scheda.get("id"):
        return []
    verificati, ambigui = _numeri_verificati(scheda)
    out = []
    for stagione in stagioni:
        st, episodi = stagione["n"], stagione["episodi"]
        locali, noti = set((s.get("locale") or {}).get(st) or {}), verificati.get(st, set())
        if st <= 0 or st in ambigui or not locali or not locali <= noti:
            continue
        for e in episodi:
            if e["n"] not in noti or e["hai"] or e["visto"] or e.get("arrivo"):
                continue
            vs, vn = (ordine or {}).get((st, e["n"]), (st, e["n"]))
            if out and out[-1]["stagione"] == vs and out[-1]["al"] + 1 == vn:
                out[-1].update(al=vn, numero=out[-1]["numero"] + 1)
            else:
                out.append({"stagione": vs, "dal": vn, "al": vn, "numero": 1})
    return out


def lacune_episodi(stagioni, scheda):
    """Report only internal gaps supported by unambiguous regular provider coordinates."""
    if not isinstance(scheda, dict) or not scheda.get("id"):
        return []
    verificati, ambigui = _numeri_verificati(scheda)
    out = []
    for st, locali in sorted(stagioni.items()):
        if type(st) is not int or st <= 0 or st in ambigui:
            continue
        if any(type(n) is not int or n <= 0 for n in locali):
            continue
        presenti = sorted(locali)
        noti = verificati.get(st, set())
        if len(presenti) < 2 or not set(presenti).issubset(noti):
            continue
        for prima, dopo in zip(presenti, presenti[1:]):
            if dopo - prima <= 1:
                continue
            # Do not infer numbering where the provider itself has a gap.
            if dopo - prima - 1 > len(noti):
                continue
            if all(n in noti for n in range(prima + 1, dopo)):
                out.append({"stagione": st, "dal": prima + 1,
                            "al": dopo - 1, "numero": dopo - prima - 1})
    return out


def descrivi_serie(nome, stagioni, scheda, anime_locale=False, copie=None):
    """Rigenera i metadati senza cambiare nome della libreria o percorsi."""
    conf = confronta(stagioni, scheda)
    dettagli = info(scheda)
    anime = anime_locale or dettagli.get("anime") or "Anime" in dettagli.get("generi", []) or (
        dettagli.get("tipo") == "Animation" and dettagli.get("lingua") == "Japanese")
    return {"nome": nome, "locale": stagioni, "info": dettagli, "stagioni": conf,
            "mancanti": sum(len(v["mancano"]) for v in conf.values() if v["hai"]),
            "stagioni_assenti": [st for st, v in conf.items() if not v["hai"] and v["totale"]],
            "lacune_episodi": lacune_episodi(stagioni, scheda),
            "trovata": scheda is not None, "anime": anime, "_scheda": scheda, "copie": copie or {}}


def saltati(s, dopo, prima=None):
    """Gli episodi già usciti, non visti e non sul PC fra due episodi: andando dritti si salterebbe un pezzo di storia."""
    if s.get("riconciliazione_incerta"):
        return []
    fuori = []
    for st, v in (s.get("stagioni") or {}).items():
        if not st:
            continue
        no = set((s.get("locale") or {}).get(st, {})) | set(v.get("visti") or []) | {e[0] for e in v.get("arrivo") or []}
        fuori += [(st, e[0]) for e in v.get("mancano") or [] if e[0] not in no and (st, e[0]) > tuple(dopo) and (prima is None or (st, e[0]) < tuple(prima))]
    return sorted(fuori)


def numerazione_visuale(s):
    """Read-only canonical -> display mapping for a verified current inventory."""
    scheda = s.get("_scheda") or {}
    info = s.get("info") or {}
    ordine = scheda.get("ordine_visuale")
    if (not isinstance(ordine, dict) or not ordine or info.get("fonte") != "tmdb"
            or not info.get("id") or info.get("id") != scheda.get("id")
            or s.get("riconciliazione_incerta") or s.get("visti_archiviati")):
        return {}
    try:
        reverse = {tuple(p): tuple(map(int, key.split("x"))) for key, p in ordine.items()}
        online = {(e["season"], e["number"]) for e in (scheda.get("_embedded") or {}).get("episodes", [])
                  if e.get("season") and e.get("number") is not None and e.get("type", "regular") == "regular"}
        if (len(reverse) != len(ordine) or len(set(reverse.values())) != len(reverse) or set(reverse) != online
                or len({st for st, _ in online}) != 1
                or len({st for st, _ in reverse.values()}) < 2
                or [p for p, _ in sorted(reverse.items(), key=lambda item: item[1])] != sorted(online)):
            return {}
        for st, episodes in s["locale"].items():
            if st and any((st, n) not in reverse for n in episodes):
                return {}
        for st, state in s.get("stagioni", {}).items():
            if not st:
                continue
            numeri = set(state.get("hai", [])) | set(state.get("visti", []))
            for field in ("mancano", "arrivo", "visti_senza_file"):
                numeri.update(row[0] for row in state.get(field, []))
            if any((st, n) not in reverse for n in numeri):
                return {}
        prossimo = info.get("prossimo")
        if prossimo and tuple(prossimo[:2]) not in reverse:
            return {}
    except (TypeError, ValueError, KeyError):
        return {}
    return reverse


def lacune_visuali(s, ordine=None):
    """Project verified canonical gaps, splitting at display season boundaries."""
    if s.get("riconciliazione_incerta") or s.get("visti_archiviati"):
        return []
    lacune = lacune_episodi(s.get("locale", {}), s.get("_scheda"))
    ordine = numerazione_visuale(s) if ordine is None else ordine
    if not ordine:
        return lacune
    out = []
    for riga in lacune:
        for n in range(riga["dal"], riga["al"] + 1):
            st, ep = ordine[(riga["stagione"], n)]
            if out and out[-1]["stagione"] == st and out[-1]["al"] + 1 == ep:
                out[-1]["al"] = ep
                out[-1]["numero"] += 1
            else:
                out.append({"stagione": st, "dal": ep, "al": ep, "numero": 1})
    return out


def stagioni_visuali(s):
    """Independent view rows for classic UI and compact cards; never replace the inventory."""
    reverse = numerazione_visuale(s)
    if not reverse:
        return s.get("stagioni", {})
    gruppi = {}
    for (st, n), (vs, vn) in sorted(reverse.items(), key=lambda item: item[1]):
        origine = s["stagioni"].get(st, {})
        gruppo = gruppi.setdefault(vs, {"hai": [], "visti": [], "mancano": [], "arrivo": [],
                                        "visti_senza_file": [], "totale": 0, "coordinate": {}})
        gruppo["coordinate"][vn] = (st, n)
        for campo in ("hai", "visti"):
            if n in origine.get(campo, []):
                gruppo[campo].append(vn)
        for campo in ("mancano", "arrivo", "visti_senza_file"):
            gruppo[campo].extend((vn, *riga[1:]) for riga in origine.get(campo, []) if riga[0] == n)
        if (vn in gruppo["visti"] or (vn in gruppo["hai"] or any(
                row[0] == vn for row in gruppo["mancano"] + gruppo["visti_senza_file"]))
                and not any(row[0] == vn for row in gruppo["arrivo"])):
            gruppo["totale"] += 1
    if 0 in s["stagioni"]:
        gruppi[0] = s["stagioni"][0]
    return gruppi


def coordinata_visuale(s, st, ep):
    return numerazione_visuale(s).get((st, ep), (st, ep))


def chiavi_serie(serie):
    """Identità locali e titolo di catalogo riconosciuti da cronologia, Home e archivio."""
    nomi = [serie["nome"]] if serie.get("riconciliazione_incerta") else [
        serie["nome"], (serie.get("info") or {}).get("nome") or "", *serie.get("alias", [])]
    return {k for nome in nomi if catalogo.alias_stessa_edizione(serie["nome"], nome)
            and (k := catalogo.chiave(nome))}


def percorsi_episodio(serie, stagione, episodio):
    percorsi = serie.get("copie", {}).get((stagione, episodio))
    if percorsi:
        return percorsi
    percorso = serie["locale"].get(stagione, {}).get(episodio)
    return (percorso,) if percorso else ()


def riconcilia_serie(analisi):
    """Unisce file della stessa opera verificata, senza scrivere sui file o sui profili."""
    from collections import defaultdict
    registrati = identificazioni.gruppi_serie()
    univoci = identificazioni.gruppi_serie_non_ambigui(registrati)
    conflitti = {sid for sid, voce in registrati.items() if univoci.get(sid) != voce}
    nomi_incerti = {catalogo.chiave(n) for sid in conflitti for n in registrati[sid]["nomi"]}
    conosciuti = {nome: id_tmdb for id_tmdb, voce in univoci.items() for nome in voce["nomi"]}
    per_id, indipendenti, attuali, aggiornati = defaultdict(list), [], {}, {}
    parti = [p for s in analisi for p in (s.get("componenti") or [s])]
    for s in parti:
        info_serie = s.get("info") or {}
        trovato = info_serie.get("id")
        verificato = str(trovato) if info_serie.get("fonte") == "tmdb" and type(trovato) is int and trovato > 0 else None
        id_tmdb = verificato or conosciuti.get(s["nome"])
        if id_tmdb in conflitti or catalogo.chiave(s["nome"]) in nomi_incerti:
            # Do not merge a contested legacy group or silently rewrite its evidence.
            indipendenti.append(dict(s, riconciliazione_incerta=True))
            continue
        if verificato:
            attuali[s["nome"]] = verificato
        if id_tmdb:
            per_id[id_tmdb].append(s)
        else:
            indipendenti.append(s)
    for id_tmdb, membri in per_id.items():
        precedente = registrati.get(id_tmdb, {})
        anni = {s["info"]["anno"] for s in membri if s["info"].get("fonte") == "tmdb" and s["info"].get("anno")}
        if len(anni) > 1 or len({catalogo.anno_serie(s["nome"]) for s in membri}) > 1:
            indipendenti.extend(dict(s, riconciliazione_incerta=True) for s in membri)
            continue
        if len(membri) == 1 and not precedente:
            indipendenti.extend(membri)
            continue
        ordinati = sorted(membri, key=lambda s: (
            not bool((s.get("info") or {}).get("identificazione_manuale")), s["nome"].casefold()))
        principale = precedente.get("principale")
        if not principale or attuali.get(principale, id_tmdb) != id_tmdb:
            principale = ordinati[0]["nome"]
        nomi = {s["nome"] for s in membri}
        nomi.update(n for n in precedente.get("nomi", []) if attuali.get(n, id_tmdb) == id_tmdb
                    and catalogo.alias_stessa_edizione(ordinati[0]["nome"], n))
        if principale not in nomi:
            principale = ordinati[0]["nome"]
        if len(nomi) < 2:
            indipendenti.extend(membri)
            continue
        aggiornati[id_tmdb] = {"principale": principale, "nomi": sorted(nomi)}
        locali, copie = {}, {}
        # Prima il percorso della scheda già usata; tutte le altre copie restano accessibili.
        ordinati.sort(key=lambda s: s["nome"] != principale)
        for s in ordinati:
            for st, episodi in s["locale"].items():
                for ep, p in episodi.items():
                    locali.setdefault(st, {}).setdefault(ep, p)
                    dst = copie.setdefault((st, ep), [])
                    dst.extend(x for x in percorsi_episodio(s, st, ep) if x not in dst)
        scheda = next((s["_scheda"] for s in ordinati if s.get("_scheda")
                       and s["info"].get("fonte") == "tmdb" and s["info"].get("id") == int(id_tmdb)), None)
        if scheda is not None and any(s["info"].get("identificazione_manuale") for s in membri):
            scheda = dict(scheda, identificazione_manuale=True)
        unita = descrivi_serie(principale, locali, scheda, any(s.get("anime") for s in membri), copie)
        unita.update(alias=sorted(nomi - {principale}), componenti=membri)
        indipendenti.append(unita)
    if aggiornati or any(conosciuti.get(n, id_tmdb) != id_tmdb for n, id_tmdb in attuali.items()):
        try:
            identificazioni.ricorda_gruppi_serie(aggiornati, attuali)
        except (OSError, ValueError):
            logging.warning("Impossibile conservare la riconciliazione delle serie")
            return analisi
    return sorted(indipendenti, key=lambda s: s["nome"].casefold())


def analizza_libreria(cartella, avanzamento=None, forza=False, osservazione=None):
    """Libreria completa con il confronto online. [{nome, locale, info, stagioni, mancanti, trovata}], film."""
    from core import controllo_file
    controllo_file.recupera_conversioni()   # un film rimasto a metà torna visibile già in questa lettura
    inventario = {}
    serie, film = libreria(cartella, inventario=inventario, osservazione=osservazione)
    cache = _carica_cache()
    out = []
    for i, (nome, stagioni) in enumerate(serie.items(), 1):
        if avanzamento:
            avanzamento(nome, i, len(serie))
        sc = scheda_serie(nome, cache, forza, **({"anime": True} if nome in libreria.anime else {}))
        out.append(descrivi_serie(nome, stagioni, sc, nome in libreria.anime, inventario.get(nome)))
    _salva_cache(cache)
    out = riconcilia_serie(out)
    applica_visti(out)
    film_it = []
    tmdb_attivo = tmdb.attivo()
    for i, (titolo, anno, percorso) in enumerate(film, 1):
        manuale = identificazioni.leggi("film", percorso)
        if avanzamento and tmdb_attivo:
            avanzamento(f"film «{titolo}»", i, len(film))
        f = None
        try:
            if tmdb_attivo:
                f = tmdb.film_per_id(manuale["id"]) if manuale else tmdb.cerca_film(titolo, anno)
        except RuntimeError:
            pass
        if manuale:
            if not catalogo.edizione(titolo):
                titolo = manuale.get("titolo_locale") or titolo
                anno = manuale.get("anno_locale", anno)
            if f:
                f = dict(tmdb.conserva_edizione(f, titolo, anno), identificazione_manuale=True)
        elif f:
            titolo = f["titolo"]
        film_it.append((titolo, anno, percorso, f))
    film = [(t, a, p) for t, a, p, _ in film_it]
    analizza_libreria.film_info = {p: f for _, _, p, f in film_it if f}
    from core import visti
    visti.imposta_nomi_doppi((f["titolo"], f["nome_doppio"]) for _, _, _, f in film_it if f and f.get("nome_doppio"))
    if tmdb_attivo:
        tmdb.salva_cache()
    return out, film


def applica_visti(analisi, d=None):
    """Segna gli episodi visti. Un episodio visto che non hai più non conta come mancante."""
    from core import visti
    d = d or visti.carica()
    for s in analisi:
        nome_ufficiale = (s.get("info") or {}).get("nome")
        alias = () if s.get("riconciliazione_incerta") else (*s.get("alias", []), nome_ufficiale)
        gia = visti.episodi_visti(d, s["nome"], alias)
        # Conserva anche le stagioni senza file quando il catalogo online non risponde.
        s["visti_archiviati"] = sum(1 for st, _ in gia if st and st not in s["stagioni"])
        mancanti = 0
        for st, v in s["stagioni"].items():
            tutti = v.get("_mancano_tutti", v["mancano"])
            v["_mancano_tutti"] = tutti
            v["visti"] = sorted(ep for (sst, ep) in gia if sst == st)
            v["mancano"] = [m for m in tutti if (st, m[0]) not in gia]
            v["visti_senza_file"] = [m for m in tutti if (st, m[0]) in gia]
            if v["hai"]:
                mancanti += len(v["mancano"])
        s["mancanti"] = mancanti
        s["n_visti"] = len(gia)
    return analisi


# --------------------------------------------------------------------------- stato produttivo
GIORNI_ANCORA_IN_ONDA = 21   # tra due episodi settimanali con una settimana di pausa la serie è ancora «in corso»
PRODUZIONE = {"In corso": "in_corso", "Conclusa": "conclusa", "Cancellata": "cancellata", "In attesa di rinnovo": "attesa",
              "In produzione": "preparazione", "In sviluppo": "preparazione", "Annunciata": "preparazione",
              "Episodio pilota": "preparazione"}


def codice_produzione(stato, prossima=None, ultima=None, oggi=None):
    """Stato della serie, indipendente da quanto ne hai visto: in_corso, attesa, conclusa, cancellata, preparazione
    o "" se non si sa. I fornitori dicono «in corso» anche tra una stagione e l'altra: senza un prossimo episodio
    con una data, e con l'ultimo uscito da settimane, la serie è in attesa di nuovi episodi."""
    codice = PRODUZIONE.get(str(stato or "").strip(), "")
    oggi = oggi or dt.date.today()
    if prossima and prossima > oggi:
        # una data futura vale più di uno stato non ancora aggiornato (tranne per una serie chiusa)
        return codice if codice in ("conclusa", "cancellata") else "in_corso"
    if codice == "in_corso" and ultima and (oggi - ultima).days > GIORNI_ANCORA_IN_ONDA:
        return "attesa"
    return codice


def produzione_serie(s, oggi=None):
    """(codice, data del prossimo episodio o None) dai soli dati già letti: nessuna richiesta online."""
    oggi = oggi or dt.date.today()
    i = s.get("info") or {}
    date = {_data(e.get("airdate")) for e in (((s.get("_scheda") or {}).get("_embedded") or {}).get("episodes") or [])
            if e.get("type", "regular") == "regular" and e.get("season")}
    for st, v in (s.get("stagioni") or {}).items():
        if st:
            date.update(riga[2] for campo in ("arrivo", "mancano", "visti_senza_file") for riga in v.get(campo) or [] if len(riga) > 2)
    prossimo = i.get("prossimo")
    if prossimo:
        date.add(prossimo[3])
    date.discard(None)
    prossima = min((d for d in date if d > oggi), default=None)
    ultima = max((d for d in date if d <= oggi), default=None)
    return codice_produzione(i.get("stato"), prossima, ultima, oggi), prossima


# --------------------------------------------------------------------------- uscite
def uscite(analisi, giorni_passati=14, oggi=None):
    """(usciti di recente che non hai, in arrivo) su tutte le serie della libreria."""
    oggi = oggi or dt.date.today()
    recenti, arrivo = [], []
    for s in analisi:
        for st, v in s["stagioni"].items():
            for n, titolo, data in v["mancano"]:
                if data and (oggi - data).days <= giorni_passati:
                    recenti.append((data, s["nome"], st, n, titolo))
            for n, titolo, data in v["arrivo"]:
                # L'analisi può essere di ieri: passata la mezzanotte un episodio «in arrivo» è uscito.
                if data is None or data > oggi:
                    arrivo.append((data, s["nome"], st, n, titolo))
                elif n not in v["hai"] and (oggi - data).days <= giorni_passati:
                    recenti.append((data, s["nome"], st, n, titolo))
    # annunciati senza data: in fondo
    return sorted(recenti, reverse=True), sorted(arrivo, key=lambda x: (x[0] is None, x[0] or oggi, *x[1:4]))


# --------------------------------------------------------------------------- consigli
def _ultima_data(date):
    """Il giorno più recente tra quelli dei visti ("2026-12-14"; "manuale" e simili non contano)."""
    giorni = []
    for v in date:
        try:
            giorni.append(dt.date.fromisoformat(str(v)[:10]))
        except ValueError:
            pass
    return max(giorni) if giorni else None


def _serie_vista_per_consigli(s):
    """Una serie diventa sorgente «vista» dopo 3 episodi, il 25% della prima stagione (almeno 2 episodi)
    o se è finita e l'hai vista tutta."""
    if (s.get("n_visti") or 0) >= 3:
        return True
    stagioni = s.get("stagioni") or {}
    prima = stagioni.get(1) or stagioni.get("1") or {}
    visti_prima = len(prima.get("visti") or [])
    totale_prima = max(
        prima.get("totale") or 0,
        len(prima.get("hai") or []) + len(prima.get("_mancano_tutti", prima.get("mancano")) or [])
        + len(prima.get("arrivo") or []),
    )
    # almeno 2 episodi: con una prima stagione corta il 25% sarebbe un solo episodio (il caso Death Note)
    if totale_prima and visti_prima >= 2 and visti_prima / totale_prima >= 0.25:
        return True
    info_serie = s.get("info") or {}
    if info_serie.get("stato") in ("Conclusa", "Cancellata"):
        totale = sum(max(v.get("totale") or 0,
                         len(v.get("hai") or []) + len(v.get("_mancano_tutti", v.get("mancano")) or []))
                     for v in stagioni.values())
        if totale and (s.get("n_visti") or 0) >= totale:
            return True
    return False


def peso_serie(s, date_visti=(), oggi=None):
    """Quanto conta una serie per i consigli: finita o guardata molto e di recente pesa di più;
    mai iniziata poco; iniziata e mollata da tempo pochissimo."""
    oggi = oggi or dt.date.today()
    visti_n = s.get("n_visti", 0)
    if not visti_n:
        return 0.3
    usciti = sum(len(v.get("hai") or []) + len(v.get("_mancano_tutti", v.get("mancano")) or [])
                 for v in (s.get("stagioni") or {}).values())
    frazione = min(1.0, visti_n / max(usciti, visti_n, 1))
    ultima = _ultima_data(date_visti)
    giorni = (oggi - ultima).days if ultima else None
    if frazione < 0.3 and giorni is not None and giorni > 60:
        return 0.4                       # iniziata e lasciata lì
    peso = 1 + 2 * frazione + (1 if frazione >= 0.9 else 0)
    if giorni is not None:
        peso += 1 if giorni <= 30 else 0.5 if giorni <= 180 else 0
    return round(peso, 2)


def peso_film(visto, data=None, oggi=None):
    oggi = oggi or dt.date.today()
    if not visto:
        return 0.3
    ultima = _ultima_data([data])
    return 2 + (1 if ultima and (oggi - ultima).days <= 60 else 0)


def _visti_e_non_piu_sul_pc(d, gia):
    """I titoli visti e poi cancellati contano come gli altri: con la pulizia automatica sono quasi tutta la storia. Aggiorna gia."""
    from core import archivio
    schede, out = archivio.carica(), []
    for sezione, tipo in (("serie", "tv"), ("film", "movie")):
        for k, v in (d.get(sezione) or {}).items():
            x = schede[sezione].get(k) or {}
            ident = x.get("tmdb")
            if not str(ident or "").isdigit() or (tipo, int(ident)) in gia:
                continue
            gia.add((tipo, int(ident)))
            episodi = v.get("episodi") or {}
            if tipo == "tv":
                visto = len(episodi) >= 3
                s = {"n_visti": len(episodi), "stagioni": {1: {"hai": range(max(x.get("totale") or 0, len(episodi)))}}}
                peso = peso_serie(s, episodi.values()) if visto else 0.3
            else:
                visto, peso = True, peso_film(True, v.get("data"))
            out.append({"tipo": tipo, "id": int(ident), "nome": x.get("titolo") or v.get("nome") or "", "visto": visto, "peso": peso})
    return out


def consigliati_divisi(analisi, film=(), forza=False):
    """{"serie": [...], "anime": [...], "film": [...], "righe": [...]} di schede da mostrare.
    Con TMDB: consigli veri e in italiano, pesati su quanto ti sono piaciuti i titoli che hai.
    Senza: serie in onda con i tuoi generi (TVmaze, in inglese)."""
    if tmdb.attivo():
        try:
            from core import giudizi, visti as modulo_visti
            d = modulo_visti.carica()
            sorgenti, gia = [], set()
            for s in analisi:
                i = s["info"]
                if i.get("fonte") != "tmdb" or not i.get("id"):
                    continue
                voce_visti = (d.get("serie") or {}).get(catalogo.chiave(s["nome"])) or {}
                visto = _serie_vista_per_consigli(s)
                sorgenti.append({"tipo": "tv", "id": i["id"], "nome": i.get("nome") or s["nome"], "visto": visto,
                                 "peso": peso_serie(s, (voce_visti.get("episodi") or {}).values()) if visto else 0.3})
                gia.add(("tv", i["id"]))
            for percorso, f in getattr(analizza_libreria, "film_info", {}).items():
                if f.get("id") is None:
                    continue
                titolo = f.get("titolo") or ""
                v = next((d["film"][k] for k in modulo_visti.chiavi_del_film(d.get("film") or {}, titolo, f.get("anno"))), None)
                sorgenti.append({"tipo": "movie", "id": f["id"], "nome": titolo, "visto": bool(v),
                                 "peso": peso_film(bool(v), (v or {}).get("data"))})
                gia.add(("movie", f["id"]))
            sorgenti += _visti_e_non_piu_sul_pc(d, gia)
            sorgenti = giudizi.applica(sorgenti, gia)
            # I «non mi piace» non restano mai fuori dal conto: sono pochi e pesano al contrario.
            sorgenti = [x for x in sorgenti if x["peso"] < 0][:20] + sorted((x for x in sorgenti if x["peso"] >= 0), key=lambda x: -x["peso"])[:80]
            tmdb.in_parallelo([f"/{x['tipo']}/{x['id']}/recommendations" for x in sorgenti])
            out = tmdb.consigli_pesati(sorgenti, gia)
            if impostazioni.carica().get("consigli_altro", True):
                tmdb.aggiungi_altro(out, gia)
            tmdb.salva_cache()
            return out
        except RuntimeError:
            pass
    out = {"serie": [], "anime": [], "film": [], "righe": []}
    for c in consigliati(analisi, forza=forza):
        i = c["info"]
        voce = {"nome": i["nome"], "anno": i.get("anno"), "trama": i.get("trama", ""), "immagine": i.get("immagine"),
                "voto": i.get("voto"), "url": i.get("url"), "stato": i.get("stato"), "perche": c["perche"],
                "perche_generi": True, "generi": i.get("generi") or [], "punteggio": c.get("punteggio", 0),
                "chiave": "n:" + catalogo.chiave(i["nome"])}
        out["anime" if "Anime" in i.get("generi", []) else "serie"].append(voce)
    return out


def consigliati(analisi, quanti=60, forza=False):
    """Serie simili a quelle che hai: stessi generi, buon voto, ancora in corso o recenti.
    Candidati: le serie in onda in questi giorni (TVmaze) più quelle collegate per genere."""
    cache = _carica_cache()
    pesi = {}
    for s in analisi:
        for g in s["info"].get("generi", []):
            pesi[g] = pesi.get(g, 0) + 1
    if not pesi:
        return []
    hai = {catalogo.chiave(s["nome"]) for s in analisi} | {catalogo.chiave(s["info"].get("nome", "")) for s in analisi}
    candidati = {}
    oggi = dt.date.today()
    for giorni in range(-7, 8, 2):
        data = (oggi + dt.timedelta(days=giorni)).isoformat()
        for percorso in (f"/schedule/web?date={data}", f"/schedule?country=US&date={data}",
                         f"/schedule?country=IT&date={data}"):
            for voce in _ottieni(cache, f"sched:{percorso}", percorso, durata=24 * 3600, forza=forza) or []:
                show = voce.get("show") or (voce.get("_embedded") or {}).get("show")
                if show and show.get("id"):
                    candidati[show["id"]] = show
    _salva_cache(cache)
    out = []
    for show in candidati.values():
        if catalogo.chiave(show.get("name", "")) in hai or show.get("type") in ("News", "Talk Show", "Sports",
                                                                                  "Game Show", "Award Show"):
            continue
        generi = show.get("genres") or []
        comuni = sum(pesi.get(g, 0) for g in generi)
        voto = (show.get("rating") or {}).get("average") or 0
        if not comuni or voto < 7:
            continue
        punteggio = comuni * 2 + voto + (1 if show.get("status") == "Running" else 0) \
            + min(2, (show.get("weight") or 0) / 50)
        out.append((punteggio, info(show), [g for g in generi if g in pesi]))
    out.sort(key=lambda x: -x[0])
    return [{"info": i, "perche": comuni, "punteggio": round(p, 3)} for p, i, comuni in out[:quanti]]


# --------------------------------------------------------------------------- locandine
def immagine_permessa(url):
    """Dalla pagina arrivano solo le copertine dei due cataloghi: mai un file del PC o un indirizzo della rete di casa."""
    try:
        u = urllib.parse.urlsplit(url or "")
        host = (u.hostname or "").lower()
        return (isinstance(url, str) and u.scheme in ("http", "https") and u.port is None
                and u.username is None and u.password is None
                and (host == "image.tmdb.org" or host.endswith(".tvmaze.com")))
    except (TypeError, ValueError, AttributeError):
        return False


class _RedirectLocandina(urllib.request.HTTPRedirectHandler):
    """Apply the catalogue allowlist before every redirected network request."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not immagine_permessa(newurl) or (req.type == "https" and urllib.parse.urlsplit(newurl).scheme != "https"):
            if fp is not None:
                fp.close()
            raise urllib.error.HTTPError(req.full_url, code, "Redirect immagine non consentito", headers, None)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _apri_locandina(req):
    return urllib.request.build_opener(_RedirectLocandina()).open(req, timeout=12)


def locandina(url, lato=180, stop=None):
    """Scarica la locandina in modo interrompibile e pubblica il file solo a copia completa."""
    if not immagine_permessa(url):
        return None
    _controlla_stop(stop)
    cartella = cache_layout.cartella(android.cartella_dati(), "locandine")
    os.makedirs(cartella, exist_ok=True)
    nome = re.sub(r"[^a-z0-9]+", "_", url.lower())[-80:] + ".jpg"
    p = os.path.join(cartella, nome)
    if os.path.exists(p):
        return p
    temporaneo = None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "MyCinema"})
        # Each concurrent request owns its temporary file, including cleanup.
        with _apri_locandina(req) as risposta, tempfile.NamedTemporaryFile(
                dir=cartella, prefix=nome + ".", suffix=".part", delete=False) as f:
            temporaneo = f.name
            presi = 0
            while True:
                _controlla_stop(stop)
                blocco = risposta.read(64 * 1024)
                if not blocco:
                    break
                presi += len(blocco)
                if presi > 40 * 1024 * 1024:
                    raise ValueError("immagine troppo grande")
                f.write(blocco)
        _controlla_stop(stop)
        comprimi_immagine(temporaneo)
        os.replace(temporaneo, p)
        return p
    except InterruptedError:
        raise
    except Exception:
        return None
    finally:
        try:
            if temporaneo is not None and os.path.exists(temporaneo):
                os.remove(temporaneo)
        except OSError:
            pass


SOGLIA_COMPRIMI = 60 * 1024          # sotto questa dimensione un'immagine resta com'è
LATO_MAX = 1280                      # regular image variants
LATO_MAX_HD = 2560                   # detail-only TMDB originals
LIMITE_LOCANDINE = 400 * 1024 * 1024  # oltre, si cancellano le copertine usate meno di recente


def comprimi_immagine(percorso, qualita=82):
    """Ricomprime una copertina pesante (JPEG progressivo, lato massimo 1280/2560 px).
    Tiene la versione nuova solo se è davvero più leggera; se Pillow manca o il file non è un'immagine, non tocca nulla."""
    try:
        if os.path.getsize(percorso) <= SOGLIA_COMPRIMI:
            return False
        from PIL import Image
        with Image.open(percorso) as im:
            im.load()
            if im.mode not in ("RGB", "L"):
                im = im.convert("RGB")
            # Cache names retain the provider/variant for TMDB's standard image paths.
            # Keep HD originals sharp even when background cache compaction runs later.
            hd = re.fullmatch(r"https_image_tmdb_org_t_p_original_\w+_jpg\.jpg(?:\.(?:[a-z0-9_]+\.)?part)?", os.path.basename(percorso))
            lato_max = LATO_MAX_HD if hd else LATO_MAX
            if max(im.size) > lato_max:
                im.thumbnail((lato_max, lato_max))
            nuovo = percorso + ".z"
            im.save(nuovo, "JPEG", quality=qualita, optimize=True, progressive=True)
        if os.path.getsize(nuovo) < os.path.getsize(percorso) * 0.9:
            os.replace(nuovo, percorso)
            return True
        os.remove(nuovo)
    except Exception:
        try:
            if os.path.exists(percorso + ".z"):
                os.remove(percorso + ".z")
        except OSError:
            pass
    return False


def compatta_locandine(limite=LIMITE_LOCANDINE, stop=None):
    """Una volta in sottofondo: comprime le copertine già scaricate e, se la cartella supera il limite,
    cancella le meno usate (si riscaricano da sole quando servono). Ritorna (byte prima, byte dopo)."""
    cartella = cache_layout.cartella(android.cartella_dati(), "locandine")
    if not os.path.isdir(cartella):
        return 0, 0
    file = []
    for nome in os.listdir(cartella):
        p = os.path.join(cartella, nome)
        if nome.endswith((".part", ".z")) or not os.path.isfile(p):
            continue
        file.append(p)
    prima = sum(os.path.getsize(p) for p in file)
    for p in file:
        if stop is not None and stop.is_set():
            break
        comprimi_immagine(p)
    voci = sorted(((os.stat(p).st_atime, os.path.getsize(p), p) for p in file if os.path.exists(p)), reverse=True)
    totale = 0
    for _, dim, p in voci:
        totale += dim
        if totale > limite:
            try:
                os.remove(p)
                totale -= dim
            except OSError:
                pass
    dopo = sum(os.path.getsize(p) for p in file if os.path.exists(p))
    return prima, dopo


# --------------------------------------------------------------------------- avvisi
def _file_visti():
    return os.path.join(android.cartella_dati(), "uscite_avvisate.json")


def nuove_da_avvisare(analisi):
    """Episodi usciti negli ultimi giorni che non hai e di cui non ho ancora avvisato."""
    try:
        with open(_file_visti(), encoding="utf-8") as f:
            visti = set(json.load(f))
    except (OSError, ValueError):
        visti = set()
    recenti, _ = uscite(analisi, giorni_passati=3)
    nuove = [r for r in recenti if f"{r[1]}|{r[2]}|{r[3]}" not in visti]
    if nuove:
        visti |= {f"{r[1]}|{r[2]}|{r[3]}" for r in nuove}
        try:
            catalogo._scrivi_json_atomico(_file_visti(), sorted(visti))
        except OSError:
            pass
    return nuove


# --------------------------------------------------------------------------- nomi verificati (rinomina prudente)
SICURO, CONTROLLARE, ESCLUSO = "sicuro", "da controllare", "escluso"


def _episodi_online(scheda):
    out = {}
    for e in ((scheda or {}).get("_embedded") or {}).get("episodes") or []:
        if e.get("number") is not None:
            out.setdefault(e["season"], set()).add(e["number"])
    return out


def _verified_series_index(series):
    """Reuse exact aliases of verified TMDB identities; conflicting IDs stay ambiguous."""
    index = {}

    def add(name, sid):
        key = tmdb._nome_identificazione(name)
        if key and type(sid) is int and sid > 0:
            index.setdefault(key, set()).add(sid)

    for sid, group in identificazioni.gruppi_serie().items():
        for name in group["nomi"]:
            add(name, int(sid))
    for item in series:
        info = item.get("info") or {}
        if info.get("fonte") != "tmdb" or item.get("riconciliazione_incerta"):
            continue
        for name in (item.get("nome"), info.get("nome"), *item.get("alias", [])):
            add(name, info.get("id"))
    return index


def _collection_canonical_range(sc, snapshot, season, first, last):
    """Translate a verified alternate range into the established catalog numbering."""
    mapping = sc.get("numerazione_alternativa") or {}
    if not mapping:
        return None
    current = [(season, n) for n in range(first, last + 1)]
    target = [tuple(mapping.get(f"{st}x{n}", ())) for st, n in current]
    if not all(len(p) == 2 for p in target):
        return None
    canonical = _episodi_online(sc)
    if any(n not in canonical.get(st, set()) for st, n in target):
        return None
    if len({st for st, _ in target}) != 1 or [n for _, n in target] != list(
            range(target[0][1], target[0][1] + len(target))):
        return None
    # A library already using a different numbering scheme needs explicit review,
    # not a second copy filed under new coordinates.
    for item in snapshot:
        info = item.get("info") or {}
        if info.get("fonte") == "tmdb" and info.get("id") == sc.get("id"):
            if (item.get("visti_archiviati") or item.get("riconciliazione_incerta")
                    or any(n not in canonical.get(st, set()) for st, episodes in item.get("locale", {}).items()
                           for n in episodes)
                    or any(n not in canonical.get(st, set()) for st, state in item.get("stagioni", {}).items()
                           for n in state.get("visti", []))):
                return None
    return target[0][0], target[0][1], target[-1][1]


def _replace_episode_coordinates(path, match, season, first, last):
    """Keep the original title, language suffix and extension when official titles are disabled."""
    code = f"S{season:02d}E{first:02d}" + (f"-E{last:02d}" if last != first else "")
    return (path[:match.start(3)] + f"{season:02d}" + path[match.end(3):match.start(4) - 1]
            + code + path[match.end():])


def verifica_nomi(cartella, percorsi=None, titoli=True, forza=False, stop=None, serie_verificate=None):
    """Per ogni file riconosciuto: nome nuovo e quanto è sicuro.

    «sicuro» solo se la serie esiste online e quella stagione e quell'episodio esistono davvero
    (oppure se l'hai confermato tu). Tutto il resto è «da controllare» e non viene rinominato da solo."""
    _controlla_stop(stop)
    if percorsi is None:
        percorsi = list(elenco_locale(cartella))
    orig = catalogo.originali(cartella)
    corr = catalogo.correzioni()
    mappa = catalogo.nuovi_nomi_cartella(cartella, percorsi, titoli, online=False)
    cache = _carica_cache()
    schede, fissate = {}, set()
    # Collection only: reuse the read-only library snapshot and check missing metadata once per series.
    collect = serie_verificate is not None
    identities = _verified_series_index(serie_verificate) if collect else {}
    requested = {}
    if collect:
        for path in mappa.values():
            match = RE_EPISODIO_NUOVO.match(path)
            if match:
                first, last = int(match.group(5)), int(match.group(6) or match.group(5))
                requested.setdefault(match.group(2), {}).setdefault(int(match.group(4)), set()).update(
                    range(first, last + 1))
    voci = []
    if tmdb.attivo():
        analisi = (catalogo.analizza(orig.get(rel, rel)) for rel in percorsi)
        tmdb.prepara_film([(a["titolo"], a["anno"]) for a in analisi if a["tipo"] == "film"], stop)
    for rel in sorted(percorsi):
        _controlla_stop(stop)
        sorgente = orig.get(rel, rel)
        nuovo = mappa[rel]
        a = catalogo.analizza(sorgente)
        if a["tipo"] not in ("episodio", "film"):
            continue
        voce = {"rel": rel, "originale": sorgente, "nuovo": nuovo, "tipo": a["tipo"], "sottotitolo": a["sottotitolo"],
                "stato": SICURO, "motivo": ""}
        m = RE_EPISODIO_NUOVO.match(nuovo)
        if a["tipo"] == "episodio" and m:
            serie, st = m.group(2), int(m.group(4))
            primo, ultimo = int(m.group(5)), int(m.group(6) or m.group(5))
            voce.update(serie=serie, stagione=st, episodio=primo)
            if serie not in schede:
                manuale = identificazioni.leggi("serie", serie)
                if not manuale and cartella:
                    percorso = os.path.join(cartella, *rel.split("/"))
                    alias = identificazioni.storico_percorso(percorso, "serie")
                    manuale = identificazioni.leggi("serie", alias) if catalogo.alias_stessa_edizione(serie, alias) else None
                if manuale:
                    fissate.add(serie)
                known = identities.get(tmdb._nome_identificazione(serie), set())
                sid = manuale["id"] if manuale else next(iter(known)) if len(known) == 1 else None
                if collect and not manuale and len(known) > 1:
                    # Do not let another provider silently resolve a conflicting saved identity.
                    schede[serie] = None
                elif sid or tmdb.attivo():
                    try:
                        kwargs = {"episodi_richiesti": requested.get(serie, {})} if collect else {}
                        if a.get("anime") and not sid:
                            kwargs["anime"] = True
                        if collect and titoli and italiano():
                            kwargs["titoli_richiesti"] = True
                        schede[serie] = tmdb.scheda_serie(serie, id_tmdb=sid, **kwargs)
                    except RuntimeError:
                        # An identified series must not fall back to another provider.
                        ufficiale = None if sid or catalogo.anno_serie(serie) else catalogo.nome_ufficiale(serie)
                        schede[serie] = _scheda_tvmaze(ufficiale, cache, forza, stop) if ufficiale else None
                else:
                    ufficiale = None if catalogo.anno_serie(serie) else catalogo.nome_ufficiale(serie)
                    schede[serie] = scheda_serie(ufficiale, cache, forza, stop=stop) if ufficiale else None
                _controlla_stop(stop)
            sc = schede[serie]
            anno = catalogo.anno_serie(serie)
            if anno and sc and (sc.get("premiered") or "")[:4] != anno:
                sc = None  # An explicit year cannot be overridden by aliases or an unverified provider.
            ep_online = _episodi_online(sc)
            if (collect and sc is not None
                    and any(n not in ep_online.get(st, set()) for n in range(primo, ultimo + 1))):
                mapped = _collection_canonical_range(sc, serie_verificate, st, primo, ultimo)
                if mapped:
                    st, primo, ultimo = mapped
                    nuovo = _replace_episode_coordinates(nuovo, m, st, primo, ultimo)
                    voce.update(stagione=st, episodio=primo, nuovo=nuovo)
            if sc is None:
                conflict = collect and serie not in fissate and len(identities.get(tmdb._nome_identificazione(serie), set())) > 1
                voce.update(stato=CONTROLLARE, motivo="più identificazioni per lo stesso titolo: controlla la serie"
                            if conflict else "serie non trovata online: controlla il nome")
            elif a.get("anime") and sc.get("stato_it") is not None and not sc.get("anime") and serie not in fissate:
                voce.update(stato=CONTROLLARE, motivo="il risultato TMDB non è un anime")
            elif st not in ep_online:
                if collect:
                    motivo = (f"dati online della stagione {st} incompleti: controlla gli episodi"
                              if st in sc.get("stagioni_dichiarate", []) else
                              f"numerazione della stagione {st} non confermata online: controlla la serie")
                else:
                    motivo = f"online la serie non ha la stagione {st}"
                voce.update(stato=CONTROLLARE, motivo=motivo)
            elif any(n not in ep_online[st] for n in range(primo, ultimo + 1)):
                missing = next(n for n in range(primo, ultimo + 1) if n not in ep_online[st])
                motivo = (f"episodio E{missing:02d} non verificato nella stagione {st}: controlla la numerazione"
                          if collect else f"la stagione {st} online ha {len(ep_online[st])} episodi: E{ultimo:02d} non esiste")
                voce.update(stato=CONTROLLARE, motivo=motivo)
            if sc is not None and voce["stato"] == SICURO:   # durata ufficiale (per controllare il file)
                for e in (sc.get("_embedded") or {}).get("episodes") or []:
                    if e.get("season") == st and e.get("number") == primo and e.get("runtime"):
                        voce["durata_attesa"] = e["runtime"] * (ultimo - primo + 1)
                        break
            if sc is not None and (italiano() or serie in fissate) and voce["stato"] == SICURO:
                voce["nuovo"] = _nome_italiano(nuovo, a, sc, st, primo, ultimo, titoli)
                voce["serie"] = RE_EPISODIO_NUOVO.match(voce["nuovo"]).group(2)
        elif a["tipo"] == "film":
            voce.update(serie="Film")
            _controlla_stop(stop)
            if tmdb.attivo():
                riferimento = os.path.join(cartella, *rel.split("/")) if cartella else rel
                manuale = identificazioni.leggi("film", riferimento)
                try:
                    f = tmdb.film_per_id(manuale["id"]) if manuale else tmdb.film_per_rinomina(a["titolo"], a["anno"])
                    _controlla_stop(stop)
                except RuntimeError:
                    _controlla_stop(stop)
                    f = None
                simili = ()
                if not f and collect and not manuale:
                    # Solo nella Raccolta, che dopo confronta anche la durata del video.
                    f, simili = tmdb.film_vicini(a["titolo"], a["anno"])
                    if f:
                        voce["vicino"] = f
                if not f:
                    voce.update(stato=CONTROLLARE, motivo="film senza una corrispondenza TMDB univoca" if manuale else
                                tmdb.motivo_film_incerto(a["titolo"], a["anno"], simili))
                if f and manuale:
                    f = tmdb.conserva_edizione(f, a["titolo"], a["anno"])
                if f and f["titolo"] and (italiano() or manuale or voce.get("vicino")):
                    nome = catalogo._sicuro(f"{f['titolo']} ({f.get('anno') or a['anno']})") + (f".{a['lingua']}" if a.get("lingua")
                                                                                 else "")
                    voce["nuovo"] = f"{catalogo.CARTELLA_FILM}/{nome}{a['est']}"
        if voce["stato"] == CONTROLLARE and voce["sottotitolo"]:
            voce["motivo"] = "controlla l’identificazione del video associato"
        if (sorgente in corr["conferma"] and voce["stato"] == CONTROLLARE
                and not (a["tipo"] == "episodio" and catalogo.anno_serie(a["serie"]))):
            voce.update(stato=SICURO, motivo="confermato da te")
        if sorgente in corr["escludi"]:
            voce.update(stato=ESCLUSO, motivo="lasciato com'è per tua scelta")
        voci.append(voce)
    _controlla_stop(stop)
    _salva_cache(cache)
    if tmdb.attivo():
        tmdb.salva_cache()
    # i sottotitoli seguono il loro video
    per_base = {os.path.splitext(v["nuovo"])[0].lower(): v["stato"] for v in voci if not v["sottotitolo"]}
    for v in voci:
        if v["sottotitolo"]:
            base = os.path.splitext(v["nuovo"])[0].lower()
            base = re.sub(r"\.(ita|it|italian|eng|en|english|forced|spa|es|fre|fr|ger|de|sdh)$", "", base)
            if base in per_base and v["stato"] != ESCLUSO:
                v["stato"] = per_base[base]
    return voci


def _nome_italiano(nuovo, a, sc, st, primo, ultimo, titoli):
    """Stesso percorso, ma con il nome italiano della serie e il titolo italiano dell'episodio (se c'è)."""
    serie = catalogo._sicuro(sc.get("name") or "")
    anno = catalogo.anno_serie(a["serie"])
    if anno and not catalogo.anno_serie(serie):
        serie = f"{serie} ({anno})"
    if not serie:
        return nuovo
    radice = nuovo.split("/", 1)[0]
    if sc.get("anime"):
        radice = catalogo.CARTELLA_ANIME
    titolo = ""
    if titoli:
        for e in (sc.get("_embedded") or {}).get("episodes") or []:
            if e.get("season") == st and e.get("number") == primo and e.get("name"):
                titolo = e["name"]
                break
        titolo = titolo or a.get("titolo", "")
    codice = f"S{st:02d}E{primo:02d}" + (f"-E{ultimo:02d}" if ultimo != primo else "")
    nome = catalogo._sicuro(f"{serie} - {codice}" + (f" - {titolo}" if titolo else ""))
    if a.get("lingua"):
        nome += f".{a['lingua']}"
    return f"{radice}/{serie}/Stagione {st:02d}/{nome}{a['est']}"


def mappa_sicura(cartella, percorsi, titoli=True):
    """{rel: nuovo} applicando SOLO i nomi sicuri o confermati; gli altri file restano come sono."""
    voci = {v["rel"]: v for v in verifica_nomi(cartella, percorsi, titoli)}
    return {rel: (voci[rel]["nuovo"] if rel in voci and voci[rel]["stato"] == SICURO else rel) for rel in percorsi}
