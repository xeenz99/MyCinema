"""TMDB (themoviedb.org): titoli, trame e titoli degli episodi in italiano, film e consigli.

Serve una chiave personale gratuita (themoviedb.org › Impostazioni › API). Senza chiave MyCinema usa TVmaze
(solo inglese, solo serie). Le risposte restano in una cache sul PC per qualche ora.
"""

import datetime as dt
import difflib
import json
import logging
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import unicodedata

from core import android, catalogo, impostazioni, rete_sicura

API = "https://api.themoviedb.org/3"
IMG = "https://image.tmdb.org/t/p/w342"
DURATA = 12 * 3600
CONSERVA_S = 180 * 86400  # le condizioni d'uso di TMDB vietano di conservare i dati oltre 6 mesi
DURATA_VERIFICA = 3600  # Refresh missing metadata at most hourly, not on every observer tick.


def episodi_pubblicati_per_stagione(scheda, oggi=None):
    """Conta gli episodi pubblicati usando l'ultimo effettivamente trasmesso.

    Il numero complessivo TMDB può includere episodi futuri. Se l'ultimo
    episodio trasmesso manca, non inventiamo un denominatore.
    """
    oggi = (oggi or dt.date.today()).isoformat()
    ultimo = scheda.get("last_episode_to_air") or {}
    data = ultimo.get("air_date") or ""
    if not data or data > oggi:
        return None
    stagione, episodio = ultimo.get("season_number"), ultimo.get("episode_number")
    if type(stagione) is not int or stagione < 1 or type(episodio) is not int or episodio < 1:
        return None
    risultato = {}
    for s in scheda.get("seasons") or []:
        n, totale = s.get("season_number"), s.get("episode_count")
        if type(n) is not int or n < 1 or type(totale) is not int or totale < 0:
            continue
        if n < stagione:
            risultato[n] = totale
        elif n == stagione:
            risultato[n] = min(totale, episodio) if totale else episodio
        else:
            risultato[n] = 0
    risultato.setdefault(stagione, episodio)
    return risultato


def lingua_tmdb():
    """Codice lingua TMDB coerente con la preferenza attiva di MyCinema."""
    from core import lingua
    return "en-US" if lingua.lingua_pc() == "en" else "it-IT"


RE_TITOLO_SEGNAPOSTO = re.compile(r"^(?:episodio|episode)\s*\d+$", re.I)


def chiave():
    return (impostazioni.carica().get("tmdb_chiave") or "").strip()


def attivo():
    return bool(chiave())


def _cache_file():
    return os.path.join(android.cartella_dati(), "tmdb_cache.json")


_CACHE = None


def _cache():
    """Archivio di TMDB (in SQLite: si legge e si scrive solo quello che serve)."""
    global _CACHE
    if _CACHE is None:
        from core import archivio_db
        _CACHE = archivio_db.archivio("tmdb", _cache_file())
    return _CACHE


def salva_cache():
    if _CACHE is not None:
        try:
            _CACHE.salva()
        except Exception:
            pass


def elimina_vecchi(stop=None):
    """Toglie le risposte più vecchie di quanto TMDB permette di conservare: servivano solo senza internet."""
    cache, limite, tolte = _cache(), time.time() - CONSERVA_S, 0
    for k in list(cache):
        if stop is not None and stop.is_set():
            break
        voce = cache.get(k)
        if not isinstance(voce, dict) or not isinstance(voce.get("t"), (int, float)) or voce["t"] < limite:
            cache.pop(k, None)
            tolte += 1
    if tolte:
        cache.salva()
    return tolte


_FERMO_FINO = 0.0   # dopo un guasto che resiste ai tentativi, per un po' non si insiste: senza internet ogni pagina aspetterebbe


def _ritenta(tentativo, voce):
    """True dopo una breve attesa, se vale la pena richiedere. Con una risposta già in casa non si fa aspettare nessuno."""
    global _FERMO_FINO
    if voce or time.monotonic() < _FERMO_FINO:
        return False
    if tentativo >= 2:
        _FERMO_FINO = time.monotonic() + 20
        return False
    time.sleep(.4 * (tentativo + 1))
    return True


def _apri_api(req, timeout=12):
    return rete_sicura.apri_api(req, {"api.themoviedb.org"}, timeout)


def chiama(percorso, durata=DURATA, k=None, **parametri):
    """GET su TMDB in italiano, con cache. None se non trovato o senza internet (e senza cache)."""
    k = k or chiave()
    if not k:
        return None
    parametri.setdefault("language", lingua_tmdb())
    url = API + percorso + "?" + urllib.parse.urlencode(parametri)
    voce = _cache().get(url)
    if voce and time.time() - voce["t"] < durata:
        return voce["d"]
    intestazioni = {"User-Agent": "MyCinema", "Accept": "application/json"}
    if len(k) > 40:      # token «v4» (lungo): va nell'intestazione
        intestazioni["Authorization"] = f"Bearer {k}"
    else:                # chiave «v3» (32 caratteri): va nell'indirizzo
        url += "&api_key=" + urllib.parse.quote(k)
    for tentativo in range(3):
        try:
            with _apri_api(urllib.request.Request(url, headers=intestazioni), timeout=12) as r:
                dati = json.loads(r.read().decode("utf-8", "replace"))
            break
        except rete_sicura.DestinazioneNonConsentita:
            return voce["d"] if voce else None  # do not retry an unsafe destination
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                dati = None
                break
            if exc.code == 401:
                raise RuntimeError("chiave TMDB non valida") from exc
            if exc.code == 429:
                time.sleep(1 + tentativo)
                continue
            if exc.code >= 500 and _ritenta(tentativo, voce):
                continue
            return voce["d"] if voce else None
        except Exception:   # tempo scaduto o collegamento caduto: una risposta persa non deve fermare un film
            if _ritenta(tentativo, voce):
                continue
            return voce["d"] if voce else None
    else:
        return voce["d"] if voce else None
    _cache()[url.split("&api_key=")[0]] = {"t": time.time(), "d": dati}
    return dati


def in_parallelo(percorsi, durata=DURATA, fili=8):
    """Più richieste insieme invece che in fila: {percorso: risposta}, None per quelle non riuscite."""
    from concurrent.futures import ThreadPoolExecutor

    def una(p):
        try:
            return chiama(p, durata=durata)
        except Exception:
            logging.debug("TMDB in parallelo", exc_info=True)
            return None
    percorsi = list(dict.fromkeys(percorsi))
    with ThreadPoolExecutor(fili) as gruppo:
        return dict(zip(percorsi, gruppo.map(una, percorsi)))


def prova_chiave(k):
    """True se la chiave funziona."""
    try:
        return chiama("/configuration", durata=0, k=k.strip(), language="en-US") is not None
    except RuntimeError:
        return False


def _anime(d):
    generi = {g.get("id") for g in d.get("genres", [])} | set(d.get("genre_ids", []))
    paesi = set(d.get("origin_country") or []) | {d.get("original_language", "").upper()}
    return 16 in generi and ("JP" in paesi or "JA" in paesi)


PAUSA_TRA_STAGIONI = 60      # giorni senza episodi tra due blocchi: più di una pausa per le feste
EPISODI_MINIMI_BLOCCO = 6
STATI = {"Returning Series": "In corso", "Ended": "Conclusa", "Canceled": "Cancellata", "In Production": "In produzione",
         "Planned": "Annunciata", "Pilot": "Episodio pilota"}


SFONDO = "https://image.tmdb.org/t/p/w500"          # fotogrammi degli episodi
SFONDO_GRANDE = "https://image.tmdb.org/t/p/w1280"  # sfondi grandi per la nuova grafica


def _nome_identificazione(nome):
    testo = unicodedata.normalize("NFKD", str(nome or "").replace("×", "x")).casefold()
    return "".join(c for c in testo if c.isalnum())


def risultati_identificazione(tipo, nome, anno=None, esatto=False):
    """Candidati distinti per ID, con eventuali titoli in più lingue."""
    if tipo not in ("tv", "movie"):
        raise ValueError("Tipo TMDB non valido")
    lingua_preferita = lingua_tmdb()
    lingue = dict.fromkeys((lingua_preferita, "en-US", "it-IT"))
    titolo = "name" if tipo == "tv" else "title"
    data = "first_air_date" if tipo == "tv" else "release_date"
    risultati = {}
    for lingua in lingue:
        parametri = {"query": nome, "language": lingua}
        if anno:
            parametri["first_air_date_year" if tipo == "tv" else "year"] = anno
        for r in (chiama(f"/search/{tipo}", **parametri) or {}).get("results") or []:
            if type(r.get("id")) is not int or r["id"] <= 0:
                continue
            voce = risultati.setdefault(r["id"], {
                "id": r["id"], "titolo": r.get(titolo) or r.get("original_" + titolo) or "",
                "originale": r.get("original_" + titolo) or "", "anno": (r.get(data) or "")[:4],
                "immagine": IMG + r["poster_path"] if r.get("poster_path") else None,
                "trama": catalogo.accorcia(r.get("overview") or "", 230), "anime": _anime(r), "nomi": set(),
            })
            voce["nomi"].update(filter(None, (_nome_identificazione(r.get(titolo)),
                                               _nome_identificazione(r.get("original_" + titolo)))))
        # Per il riconoscimento automatico la lingua corrente basta se il nome è esatto.
        if not esatto and any(_nome_identificazione(nome) in v["nomi"] for v in risultati.values()):
            break
    chiave = _nome_identificazione(nome)
    if esatto:
        # TMDB può restituire un titolo localizzato diverso dal nome alternativo cercato.
        for voce in [v for v in risultati.values() if chiave not in v["nomi"]][:5]:
            alternativi = chiama(f"/{tipo}/{voce['id']}/alternative_titles") or {}
            voce["nomi"].update(filter(None, (_nome_identificazione(a.get("title"))
                                               for a in alternativi.get("titles", alternativi.get("results", [])))))
    return sorted(risultati.values(), key=lambda v: (
        chiave not in v["nomi"], bool(anno and v["anno"] != str(anno))))



def dettaglio_identificazione(tipo, identificativo):
    """Informazioni confrontabili prima della conferma, anche cercando direttamente per ID."""
    d = chiama(f"/{tipo}/{identificativo}") or {}
    if d.get("id") != identificativo:
        return None
    nome, data = ("name", "first_air_date") if tipo == "tv" else ("title", "release_date")
    return {"id": identificativo, "titolo": d.get(nome) or d.get("original_" + nome),
            "originale": d.get("original_" + nome), "anno": (d.get(data) or "")[:4],
            "poster": IMG + d["poster_path"] if d.get("poster_path") else None,
            "trama": d.get("overview") or "",
            "stagioni": [{"n": st["season_number"], "episodi": st.get("episode_count") or 0}
                         for st in d.get("seasons") or [] if st.get("season_number") is not None],
            "anime": _anime(d)}

def cerca_serie(nome, anno=None, anime=False):
    """Accetta un nome esatto. Un prefisso può identificare uno spin-off.
    Tra omonimi decide solo un fatto certo: da una cartella «Anime» conta l'unico anime (Solo Leveling ha anche
    una serie dal vivo con lo stesso titolo). Altrimenti resta da controllare."""
    datazione = re.fullmatch(r"(.+?)\s+\(((?:19|20)[0-9]{2})\)", nome)
    if datazione:
        if anno and str(anno) != datazione[2]:
            return None
        nome, anno = datazione[1], datazione[2]
    chiave = _nome_identificazione(nome)
    if not chiave:
        return None
    risultati = risultati_identificazione("tv", nome, anno, esatto=True)
    esatti = [v for v in risultati if chiave in v["nomi"] and (not anno or v["anno"] == str(anno))]
    if len(esatti) > 1 and anime:
        esatti = [v for v in esatti if v["anime"]]
    return esatti[0]["id"] if len(esatti) == 1 else None


def _verification_data(path, **params):
    try:
        return chiama(path, durata=DURATA_VERIFICA, **params)
    except RuntimeError:
        # Keep verified metadata if optional recovery fails; do not switch identities.
        return None


def _season_episodes(payload, season):
    """Accept supplemental metadata only for the same provider season identity."""
    if not payload or payload.get("season_number") != season["season_number"]:
        return []
    if season.get("id") and payload.get("id") != season["id"]:
        return []
    episodes = {}
    for e in payload.get("episodes") or []:
        number, eid = e.get("episode_number"), e.get("id")
        if (type(number) is not int or number < 1 or type(eid) is not int or eid < 1
                or e.get("season_number", season["season_number"]) != season["season_number"]):
            continue
        if number in episodes and episodes[number]["id"] != eid:
            return []
        episodes[number] = e
    result = list(episodes.values())
    return result if _identities_agree([], result, "episode_number") else []


def _official_title(episode):
    title = (episode.get("name") or "").strip()
    return title if title and not RE_TITOLO_SEGNAPOSTO.match(title) else ""


def _completa_da_inglese(percorso, voci):
    """Le traduzioni italiane possono omettere la trama o il fotogramma anche quando l'episodio è già
    pubblicato: recupera i campi disponibili dalla stessa stagione TMDB in inglese."""
    oggi = dt.date.today().isoformat()
    if lingua_tmdb() == "en-US" or (voci and not any(
            (e.get("air_date") or "") <= oggi and (not e.get("overview") or not e.get("still_path")) for e in voci)):
        return voci
    try:
        inglese = chiama(percorso, language="en-US") or {}
    except RuntimeError:
        inglese = {}
    if not voci:
        return list({e.get("episode_number"): e for e in inglese.get("episodes") or []}.values())
    alternative = {e.get("episode_number"): e for e in inglese.get("episodes") or []}
    complete = []
    for e in voci:
        altra = alternative.get(e.get("episode_number")) or {}
        if e.get("id") and altra.get("id") and e["id"] != altra["id"]:
            altra = {}
        complete.append(dict(e, overview=e.get("overview") or altra.get("overview"),
                             still_path=e.get("still_path") or altra.get("still_path")))
    return complete


def episodi_stagione(sid, n):
    """Episodi di una stagione consultata online, in ordine. Una risposta di un'altra stagione è un errore."""
    percorso = f"/tv/{int(sid)}/season/{int(n)}"
    s = chiama(percorso) or {}
    if s.get("season_number") != n:
        raise RuntimeError("Stagione non disponibile su TMDB")
    voci = _completa_da_inglese(percorso, _season_episodes(s, {"season_number": n}))
    return [{"n": e["episode_number"], "titolo": _official_title(e), "data": e.get("air_date") or "",
             "durata": e.get("runtime"), "trama": catalogo.accorcia(e.get("overview") or "", 300),
             "immagine": SFONDO + e["still_path"] if e.get("still_path") else None}
            for e in sorted(voci, key=lambda e: e["episode_number"])]


def _fill_requested_titles(episodes, alternative, requested):
    """Fill missing titles only from the same verified episode ID."""
    by_number = {e["episode_number"]: e for e in alternative}
    result = []
    for e in episodes:
        n = e["episode_number"]
        other = by_number.get(n)
        if (n in requested and not _official_title(e) and other and e["id"] == other["id"]
                and _official_title(other)):
            e = dict(e, name=_official_title(other))
        result.append(e)
    return result


def _identities_agree(current, candidate, number_key):
    """Require a one-to-one mapping between provider IDs and numbering."""
    by_number, by_id = {}, {}
    for item in (*current, *candidate):
        number, identity = item.get(number_key), item.get("id")
        minimum = 0 if number_key == "season_number" else 1
        if type(number) is not int or number < minimum or type(identity) is not int or identity < 1:
            return False
        if (number in by_number and by_number[number] != identity
                or identity in by_id and by_id[identity] != number):
            return False
        by_number[number] = identity
        by_id[identity] = number
    return True


def _merge_verified_numbers(current, candidate, number_key):
    """Keep established metadata; append only verified new numbered identities."""
    if not _identities_agree(current, candidate, number_key):
        return current
    known = {item[number_key] for item in current}
    result = list(current)
    for item in candidate:
        number = item[number_key]
        if number not in known:
            result.append(item)
            known.add(number)
    return result


def _complete_requested_episodes(path, season, episodes, requested, recover_titles=False):
    """Refresh missing requested numbers/titles; never infer season numbering."""
    def contains(items):
        return requested.issubset({e.get("episode_number") for e in items})

    def complete(items):
        return contains(items) and (not recover_titles or all(
            _official_title(e) for e in items if e["episode_number"] in requested))

    if complete(episodes):
        return episodes
    fresh = _season_episodes(_verification_data(path), season)
    if fresh and _identities_agree(episodes, fresh, "episode_number"):
        if recover_titles:
            episodes = _fill_requested_titles(episodes, fresh, requested)
        episodes = _merge_verified_numbers(episodes, fresh, "episode_number")
    if complete(episodes) or lingua_tmdb() == "en-US":
        return episodes
    alternative = _season_episodes(_verification_data(path, language="en-US"), season)
    # Reject the entire alternative if numbered identities conflict in either direction.
    if not _identities_agree(episodes, alternative, "episode_number"):
        return episodes
    if recover_titles:
        episodes = _fill_requested_titles(episodes, alternative, requested)
    return _merge_verified_numbers(episodes, alternative, "episode_number")


def _episode_group_mapping(sid, payload, canonical):
    """Validate a complete TV order against canonical episode IDs, never titles or offsets."""
    groups = payload.get("groups") or []
    if not groups or any(type(g.get("order")) is not int for g in groups):
        return None
    groups = sorted(groups, key=lambda g: g["order"])
    if [g["order"] for g in groups] != list(range(len(groups))):
        return None
    result, seen = {}, set()
    for season, group in enumerate(groups, 1):
        episodes = group.get("episodes") or []
        if not episodes or any(type(e.get("order")) is not int for e in episodes):
            return None
        episodes = sorted(episodes, key=lambda e: e["order"])
        if [e["order"] for e in episodes] != list(range(len(episodes))):
            return None
        for number, episode in enumerate(episodes, 1):
            identity = episode.get("id")
            coordinate = (episode.get("season_number"), episode.get("episode_number"))
            if (type(identity) is not int or identity in seen
                    or any(type(n) is not int for n in coordinate) or canonical.get(coordinate) != identity
                    or episode.get("show_id", sid) != sid):
                return None
            seen.add(identity)
            result[(season, number)] = coordinate
    return result if seen == set(canonical.values()) else None


def _verified_episode_groups(sid, canonical):
    """Only explicit provider TV/air-date groups; conflicting or unavailable orders stay in review."""
    if not canonical or len(set(canonical.values())) != len(canonical):
        return []
    response = _verification_data(f"/tv/{sid}/episode_groups") or {}
    groups = [g for g in response.get("results") or [] if type(g.get("type")) is int and g["type"] in (1, 7)]
    if not groups or len(groups) > 8:
        return []
    matches = []
    for group in groups:
        gid = group.get("id")
        if not isinstance(gid, str) or not re.fullmatch(r"[a-zA-Z0-9_-]+", gid):
            return []
        detail = _verification_data(f"/tv/episode_group/{gid}") or {}
        if detail.get("id") != gid or detail.get("type") != group["type"]:
            return []
        mapping = _episode_group_mapping(sid, detail, canonical)
        if mapping is None:
            return []
        matches.append(mapping)
    return matches


def _verified_alternate_order(sid, canonical, requested):
    wanted = {(st, ep) for st, numbers in requested.items() for ep in numbers}
    if wanted.issubset(canonical):
        return {}
    matches = [mapping for mapping in _verified_episode_groups(sid, canonical)
               if wanted.issubset(mapping)
               and all(mapping[p] == p for p in wanted if p in canonical)]
    if not matches or any(mapping != matches[0] for mapping in matches[1:]):
        return {}
    return {f"{st}x{ep}": list(matches[0][(st, ep)]) for st, ep in wanted}


def _order_from_broadcast_pauses(episodes, requested):
    """Two cours listed by the provider as one season: the official air dates show where the second one starts.
    Only whole blocks separated by a long pause count, and every requested episode must exist in its block."""
    if any(e["season"] != 1 for e in episodes):
        return {}
    dates = []
    for number, e in enumerate(sorted(episodes, key=lambda e: e["number"]), 1):
        try:
            dates.append(dt.date.fromisoformat(e["airdate"] or ""))
        except ValueError:
            return {}
        if e["number"] != number or (number > 1 and dates[-1] < dates[-2]):
            return {}
    starts = [1] + [i + 1 for i in range(1, len(dates)) if (dates[i] - dates[i - 1]).days >= PAUSA_TRA_STAGIONI]
    sizes = [b - a for a, b in zip(starts, starts[1:] + [len(dates) + 1])]
    if len(starts) < 2 or min(sizes) < EPISODI_MINIMI_BLOCCO:
        return {}
    wanted = {(st, ep) for st, numbers in requested.items() for ep in numbers if st != 1}
    if not wanted or any(not 1 <= st <= len(starts) or not 1 <= ep <= sizes[st - 1] for st, ep in wanted):
        return {}
    return {f"{st}x{ep}": [1, starts[st - 1] + ep - 1] for st, ep in wanted}


def _verified_visual_order(sid, canonical):
    """A unique explicit split of one canonical season, without reordering episodes."""
    if len({st for st, _ in canonical}) != 1:
        return {}
    matches = [m for m in _verified_episode_groups(sid, canonical) if len({st for st, _ in m}) > 1]
    if (not matches or any(m != matches[0] for m in matches[1:])
            or [matches[0][p] for p in sorted(matches[0])] != sorted(canonical)):
        return {}
    return {f"{st}x{ep}": list(original) for (st, ep), original in matches[0].items()}


def scheda_serie(nome, id_tmdb=None, completa_episodi=False, episodi_richiesti=None, titoli_richiesti=False, verifica_ordine_visuale=False, anime=False):
    """Serie e stagioni nel formato usato dall’analisi della libreria."""
    datazione = re.fullmatch(r"(.+?)\s+\(((?:19|20)[0-9]{2})\)", nome)
    sid = id_tmdb if id_tmdb is not None else (
        cerca_serie(datazione[1], datazione[2], anime=anime) if datazione else cerca_serie(nome, anime=anime))
    if not sid:
        return None
    d = chiama(f"/tv/{sid}")
    if (not d or ((id_tmdb is not None or episodi_richiesti or datazione) and d.get("id") != sid)
            or (datazione and (d.get("first_air_date") or "")[:4] != datazione[2])):
        return None
    requested = episodi_richiesti or {}
    seasons = d.get("seasons") or []
    if requested and not set(requested).issubset({st.get("season_number") for st in seasons}):
        fresh = _verification_data(f"/tv/{sid}")
        if fresh and fresh.get("id") == sid:
            seasons = _merge_verified_numbers(seasons, fresh.get("seasons") or [], "season_number")
    if (requested and lingua_tmdb() != "en-US"
            and not set(requested).issubset({st.get("season_number") for st in seasons})):
        alternative = _verification_data(f"/tv/{sid}", language="en-US") or {}
        if alternative.get("id") == sid:
            candidates = alternative.get("seasons") or []
            if _identities_agree(seasons, candidates, "season_number"):
                seasons = _merge_verified_numbers(
                    seasons, [st for st in candidates if st["season_number"] in requested], "season_number")
    # Alternative numbering is recovered only when a requested season is absent
    # and every canonical regular episode can be verified against its season ID.
    alternate_needed = bool(requested and set(requested) - {st.get("season_number") for st in seasons})
    canonical = {}
    visual_needed = bool((completa_episodi or verifica_ordine_visuale) and not requested and d.get("id") == sid
                         and len([st for st in seasons if st.get("season_number")]) == 1)
    canonical_complete = alternate_needed or visual_needed
    episodi = []
    for st in seasons:
        n = st.get("season_number")
        if not n:   # stagione 0 = speciali
            continue
        percorso = f"/tv/{sid}/season/{n}"
        s = chiama(percorso) or {}
        voci = _season_episodes(s, st) if n in requested else s.get("episodes") or []
        if n in requested:
            voci = _complete_requested_episodes(percorso, st, voci, requested[n], titoli_richiesti)
        if alternate_needed or visual_needed:
            verified = voci if n in requested else _season_episodes(s, st)
            count = st.get("episode_count")
            if (type(count) is not int or count < 1 or type(st.get("id")) is not int
                    or st["id"] < 1 or len(verified) != count
                    or {e["episode_number"] for e in verified} != set(range(1, count + 1))):
                canonical_complete = False
            else:
                canonical.update({(n, e["episode_number"]): e["id"] for e in verified})
        if completa_episodi:
            voci = _completa_da_inglese(percorso, voci)
        for e in voci:
            titolo = _official_title(e)
            episodi.append({"season": n, "number": e.get("episode_number"), "airdate": e.get("air_date"),
                            "name": titolo, "type": "regular",
                            "runtime": e.get("runtime"), "overview": e.get("overview") or "",
                            "still": SFONDO + e["still_path"] if e.get("still_path") else None})
    verified_order = canonical_complete and _identities_agree([], seasons, "season_number")
    alternate_order = _verified_alternate_order(sid, canonical, requested) if verified_order and alternate_needed else {}
    if verified_order and alternate_needed and not alternate_order and not _verified_episode_groups(sid, canonical):
        alternate_order = _order_from_broadcast_pauses(episodi, requested)
    visual_order = _verified_visual_order(sid, canonical) if verified_order and visual_needed else {}
    prossimo = d.get("next_episode_to_air") or None
    reti = d.get("networks") or []
    return {
        "id": sid, "name": d.get("name") or nome, "akas": [{"name": d.get("original_name", "")}],
        "stagioni_dichiarate": [st["season_number"] for st in seasons if st.get("season_number")],
        "conteggi_stagioni": ({str(st["season_number"]): st.get("episode_count")
                               for st in seasons if st.get("season_number")}
                              if d.get("id") == sid and d.get("number_of_seasons") ==
                              len([st for st in seasons if st.get("season_number")]) else {}),
        **({"numerazione_alternativa": alternate_order} if alternate_order else {}),
        **({"ordine_visuale": visual_order} if visual_order else {}),
        "status": d.get("status"), "stato_it": STATI.get(d.get("status"), d.get("status", "")),
        "genres": [g["name"] for g in d.get("genres", [])], "rating": {"average": round(d.get("vote_average") or 0, 1)
                                                                       or None},
        "network": {"name": reti[0]["name"]} if reti else None, "premiered": d.get("first_air_date") or "",
        "summary": d.get("overview") or "", "image": {"medium": IMG + d["poster_path"]} if d.get("poster_path") else None,
        "sfondo": SFONDO_GRANDE + d["backdrop_path"] if d.get("backdrop_path") else None,
        "url": f"https://www.themoviedb.org/tv/{sid}?language={lingua_tmdb()}", "anime": _anime(d),
        "_embedded": {"episodes": episodi, "nextepisode": {"season": prossimo.get("season_number"),
                                                           "number": prossimo.get("episode_number"),
                                                           "name": prossimo.get("name", ""),
                                                           "airdate": prossimo.get("air_date")} if prossimo else None},
    }


RE_DUE_TITOLI = re.compile(r"\s+(?:[-–—|]|a\.?k\.?a\.?)\s+", re.I)


def _film_bilingue(titolo, anno):
    """«L'incredibile Hulk - The Incredible Hulk»: lo stesso film scritto in due lingue.
    Vale solo se un unico film di quell'anno si chiama in tutti e due i modi; due film diversi nello stesso
    nome, o un sottotitolo che TMDB non conosce, restano da controllare."""
    if not anno:
        return None
    parti = [p.strip() for p in RE_DUE_TITOLI.split(str(titolo or "")) if p.strip()]
    trovati = {}
    for i in range(1, len(parti)):
        sinistra, destra = " - ".join(parti[:i]), " - ".join(parti[i:])
        # la parte comune si scrive spesso una volta sola: «Captain America - Il primo Vendicatore - The First Avenger»
        secondi = {_nome_identificazione(destra)} | ({_nome_identificazione(parti[0] + destra)} if i > 1 else set())
        primo = _nome_identificazione(sinistra)
        if not primo or "" in secondi or primo in secondi:
            continue
        for v in risultati_identificazione("movie", sinistra, anno, esatto=True):
            if v["anno"] == str(anno) and primo in v["nomi"] and secondi & v["nomi"]:
                trovati[v["id"]] = v
    return next(iter(trovati.values())) if len(trovati) == 1 else None


def _edizione_film(titolo, anno):
    """Use a unique original for artwork only, never for identity or watched marks."""
    ed = catalogo.edizione(titolo)
    if not ed or not str(anno).isdigit():
        return None
    base, etichetta = ed
    chiave = _nome_identificazione(base)
    risultati = risultati_identificazione("movie", base, esatto=True)
    uguali = [v for v in risultati if chiave in v["nomi"] and v["anno"].isdigit() and int(v["anno"]) <= int(anno)]
    stesso = [v for v in uguali if v["anno"] == str(anno)]
    if len(stesso or uguali) != 1:
        return None
    opera = (stesso or uguali)[0]
    dati = film_per_id(opera["id"]) or {k: v for k, v in opera.items() if k != "nomi"}
    dati.setdefault("voto", None)
    return dict(dati, id=None, opera_id=opera["id"], edizione=etichetta,
                titolo=titolo, anno=str(anno), anno_opera=opera["anno"])


def conserva_edizione(dati, titolo, anno):
    """Manual links may supply artwork for a newer edition of the same film."""
    ed = catalogo.edizione(titolo)
    if not ed or not dati or (str(dati.get("anno")) == str(anno) and
                              _nome_identificazione(dati.get("titolo")) == _nome_identificazione(titolo)):
        return dati
    return dict(dati, titolo=titolo, anno=str(anno), edizione=ed[1],
                anno_opera=dati.get("anno"), opera_id=dati.get("id"), id=None)


def cerca_film(titolo, anno=None):
    """Film su TMDB: {id, titolo (italiano), originale, anno, trama, locandina, voto, generi, anime, url} o None."""
    parametri = {"query": titolo}
    if anno:
        parametri["year"] = anno
    ris = (chiama("/search/movie", **parametri) or {}).get("results", [])
    k = _nome_identificazione(titolo)
    esatti = {r["id"]: r for r in ris if r.get("id")
              and k and k in (_nome_identificazione(r.get("title")), _nome_identificazione(r.get("original_title")))
              and (not anno or (r.get("release_date") or "")[:4] == str(anno))}
    if len(esatti) == 1:
        r = next(iter(esatti.values()))
        nomi = generi("movie") if r.get("genre_ids") else {}
        noti = [nomi[g] for g in r.get("genre_ids") or [] if nomi.get(g)]
        dati = _film(r)
        if catalogo.edizione(titolo):
            dati["titolo"] = titolo
        return dict(dati, **({"generi": noti} if noti else {}))
    if esatti or not anno:
        return None
    # Match the collection preview, including localized and alternative titles.
    candidato = film_per_rinomina(titolo, anno)
    if not candidato or candidato.get("opera_id"):
        return candidato
    trovato = film_per_id(candidato["id"])
    if trovato and catalogo.edizione(titolo):
        return dict(trovato, titolo=titolo, anno=str(anno))
    # il nome del file resta agganciato: con quello può essere già stato segnato come visto
    return dict(trovato, nome_doppio=titolo) if trovato else None



def film_per_rinomina(titolo, anno):
    """Una corrispondenza esatta e univoca, anche nell'anno."""
    k = _nome_identificazione(titolo)
    esatti = [v for v in risultati_identificazione("movie", titolo, anno, esatto=True)
              if k in v["nomi"] and v["anno"] == str(anno)]
    if len(esatti) == 1:
        return dict(esatti[0], titolo=titolo) if catalogo.edizione(titolo) else esatti[0]
    if not esatti and catalogo.edizione(titolo):
        return _edizione_film(titolo, anno)
    return None if esatti else _film_bilingue(titolo, anno)


NON_RISPONDE = "TMDB non risponde: ci riprovo da solo fra qualche minuto"
ARTICOLI = frozenset("the a an il lo la i gli le l un uno una".split())


def _senza_articoli(nome):
    testo = "".join(c for c in unicodedata.normalize("NFKD", str(nome or "")).casefold() if not unicodedata.combining(c))
    return [p for p in re.findall(r"[^\W_]+", testo) if p not in ARTICOLI]


def film_vicini(titolo, anno):
    """(film, simili): il film dello stesso anno che si chiama così a parte gli articoli, se è l'unico, e gli altri titoli
    simili di quell'anno. Un numero o una parola vera diversi non sono mai lo stesso film: «Vol. 2» e «Vol. 3»."""
    parole = _senza_articoli(titolo)
    chiave_film = "".join(parole)
    if not anno or not chiave_film:
        return None, []
    trovati = {}
    for testo in dict.fromkeys((str(titolo), " ".join(parole))):
        for lingua in dict.fromkeys((lingua_tmdb(), "en-US", "it-IT")):
            for r in (chiama("/search/movie", query=testo, language=lingua, year=anno) or {}).get("results") or []:
                if type(r.get("id")) is int and (r.get("release_date") or "")[:4] == str(anno):
                    voce = trovati.setdefault(r["id"], {"id": r["id"], "titolo": r.get("title") or r.get("original_title") or "",
                                                        "anno": str(anno), "chiavi": set()})
                    voce["chiavi"].update(filter(None, ("".join(_senza_articoli(r.get(c))) for c in ("title", "original_title"))))
    uguali = [v for v in trovati.values() if chiave_film in v["chiavi"]]
    corta = len(chiave_film) >= 4
    simili = [v for v in trovati.values() if v not in uguali and any(
        difflib.SequenceMatcher(None, chiave_film, k).ratio() >= .8 or corta and len(k) >= 4 and (chiave_film in k or k in chiave_film)
        for k in v["chiavi"])]
    return (uguali[0] if len(uguali) == 1 and not simili else None), uguali + simili


def prepara_film(titoli, stop=None):
    """Chiede insieme i film da riconoscere: poi il controllo, uno alla volta, trova le risposte già pronte."""
    from concurrent.futures import ThreadPoolExecutor

    def uno(x):
        if stop is None or not stop.is_set():
            try:
                film_per_rinomina(*x)
            except Exception:
                logging.debug("TMDB: ricerca anticipata", exc_info=True)
    titoli = list(dict.fromkeys(titoli))
    if len(titoli) > 1:
        with ThreadPoolExecutor(4) as gruppo:
            list(gruppo.map(uno, titoli))


def motivo_film_incerto(titolo, anno, simili=()):
    """Perché un film non è stato riconosciuto: chi conferma sa se riprovare, correggere il nome o scegliere."""
    if chiama("/search/movie", query=titolo, language=lingua_tmdb(), year=anno) is None:
        return NON_RISPONDE
    k = _nome_identificazione(titolo)
    uguali = [v for v in risultati_identificazione("movie", titolo, anno, esatto=True)
              if k in v["nomi"] and v["anno"] == str(anno)]
    if len(uguali) > 1:
        return f"{len(uguali)} film con lo stesso nome e anno: scegli quello giusto"
    if simili:
        return f"film simili nel {anno}: " + ", ".join(f"«{v['titolo']}»" for v in simili[:4]) + ". Controlla il nome"
    return f"nessun film con questo nome nel {anno} su TMDB: controlla nome e anno"


def film_per_id(id_tmdb):
    """Metadati completi del film associato, compresi generi e sfondo."""
    dati = chiama(f"/movie/{id_tmdb}")
    if not dati or dati.get("id") != id_tmdb:
        return None
    return dict(_film(dati), generi=[g["name"] for g in dati.get("genres") or []])


def _film(r):
    return {"id": r["id"], "titolo": r.get("title") or r.get("original_title", ""), "originale": r.get("original_title"),
            "anno": (r.get("release_date") or "")[:4], "trama": r.get("overview") or "",
            "immagine": IMG + r["poster_path"] if r.get("poster_path") else None,
            "sfondo": SFONDO_GRANDE + r["backdrop_path"] if r.get("backdrop_path") else None,
            "voto": round(r.get("vote_average") or 0, 1) or None, "anime": _anime(r),
            "url": f"https://www.themoviedb.org/movie/{r['id']}?language={lingua_tmdb()}", "tipo": "film"}


def _serie_breve(r):
    return {"id": r["id"], "nome": r.get("name") or r.get("original_name", ""), "anno": (r.get("first_air_date") or "")[:4],
            "trama": r.get("overview") or "", "immagine": IMG + r["poster_path"] if r.get("poster_path") else None,
            "voto": round(r.get("vote_average") or 0, 1) or None, "anime": _anime(r),
            "url": f"https://www.themoviedb.org/tv/{r['id']}?language={lingua_tmdb()}", "tipo": "serie"}


def generi(tipo):
    """{id: nome} dei generi TMDB in italiano. tipo: "tv" o "movie"."""
    d = chiama(f"/genre/{tipo}/list", durata=30 * 24 * 3600) or {}
    return {g["id"]: g["name"] for g in d.get("genres") or [] if g.get("id")}


def _alternati(punti, motivi, in_libreria):
    """Dal più adatto, ma ogni consiglio dello stesso titolo vale meno del precedente: una serie sola non riempie la pagina."""
    da = {k: (motivi.get(k) or in_libreria.get(k) or [""])[0] for k in punti}
    file, usate, out = {}, {}, []
    for k, p in sorted(punti.items(), key=lambda kv: -kv[1]):
        file.setdefault((k[0], da[k]), []).append((p, k))
    while file:
        scelta = max(file, key=lambda f: file[f][0][0] * .55 ** usate.get(f, 0))
        out.append(file[scelta].pop(0)[1])
        usate[scelta] = usate.get(scelta, 0) + 1
        if not file[scelta]:
            del file[scelta]
    return out


def aggiungi_altro(out, gia, ogni=3):
    """Consigli che non dipendono da un titolo visto: i più seguiti della settimana e i più votati nei tuoi generi, uno ogni tre."""
    from collections import Counter
    presenti = {x["chiave"] for g in ("serie", "anime", "film") for x in out[g]} | {f"{t}:{i}" for t, i in gia}
    altri = {"serie": [], "anime": [], "film": []}

    def metti(r, tipo, nomi, motivo):
        v = _film(r) if tipo == "movie" else _serie_breve(r)
        chiave = f"{tipo}:{r['id']}"
        if chiave in presenti or not v["trama"] or not v["immagine"]:
            return
        presenti.add(chiave)
        v.update({"sfondo": SFONDO_GRANDE + r["backdrop_path"] if r.get("backdrop_path") else None, "perche": [], "motivo": motivo, "punteggio": 0,
                  "popolarita": r.get("popularity") or 0, "chiave": chiave, "generi": [nomi[g] for g in r.get("genre_ids") or [] if nomi.get(g)]})
        altri["anime" if v["anime"] else "film" if tipo == "movie" else "serie"].append(v)

    for tipo in ("tv", "movie"):
        try:
            nomi, liste = generi(tipo), []
            per_nome = {n: i for i, n in nomi.items()}
            gruppo = out["film"] if tipo == "movie" else out["serie"] + out["anime"]
            miei = [per_nome[n] for n, _ in Counter(g for x in gruppo[:40] for g in x["generi"] if g in per_nome).most_common(3)]
            for pagina in (1, 2):
                liste.append(("tendenza", (chiama(f"/trending/{tipo}/week", durata=6 * 3600, page=pagina) or {}).get("results") or []))
                filtro = {"with_genres": "|".join(map(str, miei))} if miei else {}
                liste.append(("votati", (chiama(f"/discover/{tipo}", durata=3 * 24 * 3600, sort_by="vote_average.desc", page=pagina,
                                                **{"vote_count.gte": 1500}, **filtro) or {}).get("results") or []))
            if tipo == "tv":   # gli anime non arrivano quasi mai in cima alle tendenze
                liste.append(("votati", (chiama("/discover/tv", durata=3 * 24 * 3600, sort_by="vote_average.desc", with_genres="16", with_original_language="ja",
                                                **{"vote_count.gte": 500}) or {}).get("results") or []))
            for i in range(max(len(x) for _, x in liste)):   # uno di tendenza, uno tra i più votati
                for motivo, lista in liste:
                    if i < len(lista) and not GENERI_NON_RUOLI & set(lista[i].get("genre_ids") or []):
                        metti(lista[i], tipo, nomi, motivo)
        except (RuntimeError, KeyError, TypeError):
            logging.debug("consigli non legati ai visti", exc_info=True)
    for g, nuovi in altri.items():
        suoi, misti = out[g], []
        nuovi = nuovi[:max(20, len(suoi) // (ogni - 1) + 1)]
        while suoi or nuovi:
            misti += suoi[:ogni - 1]
            suoi = suoi[ogni - 1:]
            misti += nuovi[:1]
            nuovi = nuovi[1:]
        out[g] = misti


def consigli_pesati(sorgenti, gia_visti=(), quanti=60, righe=6, per_riga=15):
    """Consigli di TMDB pesati su quanto ti è piaciuta ogni sorgente.

    sorgenti: [{"tipo": "tv"|"movie", "id", "nome", "peso", "visto"}] (peso alto = finita, vista di recente,
    guardata molto; «visto» False = solo in libreria: niente riga «Perché hai visto…»).
    Ogni consiglio porta «perche» (i nomi delle sorgenti che lo hanno suggerito, la più pesante prima), «generi»,
    «punteggio» e «popolarita». In più «righe»: per le sorgenti più pesanti, i loro consigli («Perché hai visto…»)."""
    visti = set(gia_visti)
    punti, dati, motivi, in_libreria, per_sorgente = {}, {}, {}, {}, []
    nomi_generi = {"tv": generi("tv"), "movie": generi("movie")}
    for s in sorted(sorgenti, key=lambda x: -x["peso"]):   # quelli che non ti sono piaciuti (peso sotto zero) alla fine: tolgono punti ai simili
        if not s["peso"]:
            continue
        risultati = (chiama(f"/{s['tipo']}/{s['id']}/recommendations") or {}).get("results", [])[:20]
        suoi = []
        for pos, r in enumerate(risultati):
            k = (s["tipo"], r["id"])
            if k in visti:
                continue
            # più in alto nella lista della sorgente = più simile
            if s["peso"] < 0:
                if k in punti:
                    punti[k] += s["peso"] * 2 * (1 - pos / 40)
                    if punti[k] <= 0:
                        for d in (punti, dati, motivi, in_libreria):
                            d.pop(k, None)
                continue
            punti[k] = punti.get(k, 0) + s["peso"] * (1 + (r.get("vote_average") or 0) / 10) * (1 - pos / 40)
            dati[k] = r
            # «Perché hai visto X» solo se X l'hai visto davvero: una serie solo scaricata (mai iniziata) conta
            # poco nei punti e compare come «che hai in libreria», mai come «hai visto»
            dove = motivi if s.get("visto", True) else in_libreria
            dove.setdefault(k, [])
            if s["nome"] not in dove[k]:
                dove[k].append(s["nome"])
            suoi.append(k)
        if s["peso"] > 0 and s.get("visto", True):
            per_sorgente.append((s, suoi))

    def voce(k):
        tipo, rid = k
        r = dati[k]
        v = _film(r) if tipo == "movie" else _serie_breve(r)
        v.setdefault("sfondo", SFONDO_GRANDE + r["backdrop_path"] if r.get("backdrop_path") else None)
        v.update({"perche": motivi.get(k, [])[:3], "perche_libreria": in_libreria.get(k, [])[:2],
                  "punteggio": round(punti.get(k, 0), 3),
                  "popolarita": r.get("popularity") or 0, "chiave": f"{tipo}:{rid}",
                  "generi": [nomi_generi[tipo].get(g) for g in r.get("genre_ids") or [] if nomi_generi[tipo].get(g)]})
        return v

    out = {"serie": [], "anime": [], "film": [], "righe": []}
    for k in _alternati(punti, motivi, in_libreria):
        v = voce(k)
        if not v["trama"]:
            continue
        gruppo = "anime" if v["anime"] else "film" if k[0] == "movie" else "serie"
        if len(out[gruppo]) < quanti:
            out[gruppo].append(v)
    for s, suoi in per_sorgente[:righe]:
        voci = [voce(k) for k in suoi if k in dati and dati[k].get("overview")][:per_riga]
        if len(voci) >= 4:
            anime = sum(1 for v in voci if v["anime"]) * 2 > len(voci)
            gruppo = "anime" if anime else "film" if s["tipo"] == "movie" else "serie"
            out["righe"].append({"sorgente": s["nome"], "gruppo": gruppo, "voci": voci})
    return out


def tendenze(pagine=2):
    """Titoli più seguiti della settimana su TMDB, serie e film alternati, nella lingua scelta."""
    gruppi = []
    for tipo in ("tv", "movie"):
        nomi, voci = generi(tipo), []
        for pagina in range(1, pagine + 1):
            for r in (chiama(f"/trending/{tipo}/week", durata=6 * 3600, page=pagina) or {}).get("results") or []:
                v = _film(r) if tipo == "movie" else _serie_breve(r)
                v["nome"] = v.get("nome") or v.get("titolo") or ""
                if not v["nome"] or not v["immagine"]:
                    continue
                v["sfondo"] = SFONDO_GRANDE + r["backdrop_path"] if r.get("backdrop_path") else None
                v["generi"] = [nomi[g] for g in r.get("genre_ids") or [] if nomi.get(g)]
                voci.append(v)
        gruppi.append(voci)
    out, chiavi = [], set()
    for i in range(max(map(len, gruppi))):
        for voci in gruppi:
            if i < len(voci) and (voci[i]["tipo"], voci[i]["id"]) not in chiavi:
                chiavi.add((voci[i]["tipo"], voci[i]["id"]))
                out.append(voci[i])
    return out


def dettagli_film(id_film):
    """Durata, generi, sfondo e saga di un film: {durata, generi, sfondo, saga: {id, nome} | None}."""
    d = chiama(f"/movie/{id_film}") or {}
    saga = d.get("belongs_to_collection") or None
    return {"durata": d.get("runtime"), "generi": [g["name"] for g in d.get("genres") or []],
            "sfondo": SFONDO_GRANDE + d["backdrop_path"] if d.get("backdrop_path") else None,
            "saga": {"id": saga["id"], "nome": saga.get("name", "")} if saga else None,
            "trama": d.get("overview") or ""}


def saga(id_saga):
    """I film di una saga, in ordine di uscita: [_film(...)]."""
    d = chiama(f"/collection/{id_saga}") or {}
    parti = [_film(p) for p in d.get("parts") or [] if p.get("release_date")]
    return sorted(parti, key=lambda f: f["anno"] or "9999")


# Le parole chiave che raccolgono i film collegati («marvel cinematic universe (mcu)»), non quelle sul tema («parallel universe»).
_UNIVERSI = re.compile(r"\b(cinematic|extended|conjuring|dc|marvel) universe\b|\bmonsterverse\b|\bwizarding world\b|\((mcu|dceu|dcu)\)", re.I)


_NON_STORIE = "99,10763,10764,10767"   # documentari, notiziari, reality e talk show


def _uscite(tipo, pagine_massime=6, **filtri):
    """Film o serie di /discover con una data di uscita: {(tipo, id): scheda}."""
    data, breve = ("release_date", _film) if tipo == "movie" else ("first_air_date", _serie_breve)
    out, pagina, pagine = {}, 1, 1
    while pagina <= min(pagine, pagine_massime):
        d = chiama("/discover/" + tipo, 7 * 86400, without_genres=_NON_STORIE, page=pagina, **filtri) or {}
        out.update({(tipo, r["id"]): dict(breve(r), uscita=r[data]) for r in d.get("results") or [] if r.get(data)})
        pagine, pagina = d.get("total_pages") or 1, pagina + 1
    return out


def _case_marvel():
    """(Marvel Studios, tutte le altre case Marvel): i loro numeri su TMDB."""
    trovate = (chiama("/search/company", 30 * 86400, query="Marvel") or {}).get("results") or []
    studios = next((c["id"] for c in trovate if (c.get("name") or "").strip().lower() == "marvel studios"), None)
    return studios, [c["id"] for c in trovate if re.match(r"marvel\b", c.get("name") or "", re.I)]


def _parole_chiave(tipo, id_tmdb):
    """Le etichette di un titolo. TMDB le chiama in due modi: «keywords» per i film, «results» per le serie."""
    d = chiama(f"/{'movie' if tipo == 'film' else 'tv'}/{id_tmdb}/keywords", 7 * 86400) or {}
    return [p for p in d.get("keywords") or d.get("results") or [] if _UNIVERSI.search(p.get("name") or "")]


def universo(id_tmdb, tipo="film"):
    """Film e serie collegati oltre la saga (Marvel, DC…): {nome, parti, altre} in ordine di uscita, None se non ce ne sono.
    Uguale da qualunque titolo del gruppo si parta, film o serie. Una serie Marvel fuori da quella storia ha solo «altre» (parti è vuoto).

    Una serie sta dove è uscita la prima volta. Per la Marvel, tra i film ci sono solo le serie della stessa storia,
    cioè quelle dei Marvel Studios segnate come parte dell'universo; le altre serie Marvel sono in «altre»."""
    trovate, solo_altre = _parole_chiave(tipo, id_tmdb), False
    if not trovate and tipo == "serie":
        # X-Men, Spider-Man…: la casa c'è scritta nella scheda della serie, l'etichetta dell'universo no.
        produttori = {c.get("id") for c in (chiama(f"/tv/{id_tmdb}") or {}).get("production_companies") or []}
        if produttori and produttori & set(_case_marvel()[1]):
            cercate = (chiama("/search/keyword", 30 * 86400, query="marvel cinematic universe") or {}).get("results") or []
            trovate, solo_altre = [p for p in cercate if (p.get("name") or "").lower().startswith("marvel cinematic universe")][:1], True
    if not trovate:
        return None
    parola = max(trovate, key=lambda p: "cinematic" in p["name"].lower())
    parti, altre = _uscite("movie", with_keywords=parola["id"], sort_by="primary_release_date.asc", **{"with_runtime.gte": 60}), {}
    serie = {"with_keywords": parola["id"], "sort_by": "first_air_date.asc"}
    if "marvel" in parola["name"].lower():
        studios, case = _case_marvel()
        della_storia = _uscite("tv", with_companies=studios, **serie) if studios else {}
        altre = _uscite("tv", **serie) | (_uscite("tv", 2, with_companies="|".join(map(str, case)), sort_by="popularity.desc") if case else {})
        altre = {k: v for k, v in altre.items() if k not in della_storia}
        parti.update(della_storia)
    else:
        parti.update(_uscite("tv", **serie))
    altre = dict(altre)
    if solo_altre:
        if ("tv", id_tmdb) not in altre:   # poco nota: fuori dalle prime pagine, ma è della stessa casa
            propria = chiama(f"/tv/{id_tmdb}") or {}
            if propria.get("first_air_date"):
                altre["tv", id_tmdb] = dict(_serie_breve(propria), uscita=propria["first_air_date"])
        parti = {}
    if len(parti) < 2 and (not solo_altre or len(altre) < 2):
        return None
    nome = re.sub(r"\s*\([^)]*\)", "", parola["name"]).strip()
    return {"nome": " ".join(x.upper() if x.lower() == "dc" else x.capitalize() for x in nome.split()),
            "parti": sorted(parti.values(), key=lambda f: f["uscita"]), "altre": sorted(altre.values(), key=lambda f: f["uscita"])}


def dove_guardarlo(tipo, id_tmdb, paese="IT"):
    """Su quali servizi si trova in Italia. tipo: "tv" o "movie".
    {"abbonamento": [...], "gratis": [...], "noleggio": [...], "acquisto": [...], "link": url} o None.
    (I dati sono di JustWatch, tramite TMDB.)"""
    if not id_tmdb:
        return None
    d = chiama(f"/{'tv' if tipo in ('tv', 'serie', 'anime', 'episodio') else 'movie'}/{id_tmdb}/watch/providers",
               durata=24 * 3600) or {}
    r = (d.get("results") or {}).get(paese)
    if not r:
        return {"abbonamento": [], "gratis": [], "noleggio": [], "acquisto": [], "link": None}

    def nomi(chiave):
        voci = sorted(r.get(chiave) or [], key=lambda x: x.get("display_priority", 99))
        return [v.get("provider_name", "") for v in voci if v.get("provider_name")]
    return {"abbonamento": nomi("flatrate"), "gratis": nomi("free") + nomi("ads"), "noleggio": nomi("rent"),
            "acquisto": nomi("buy"), "link": r.get("link")}


FOTO = "https://image.tmdb.org/t/p/w185"


def cast(tipo, id_tmdb, quanti=18):
    """Gli attori principali di una serie ("tv") o di un film ("movie"): [{id, nome, ruolo, foto}]."""
    if not id_tmdb:
        return []
    if tipo == "tv":
        d = chiama(f"/tv/{id_tmdb}/aggregate_credits", durata=7 * 86400) or {}
        out = []
        for a in (d.get("cast") or [])[:quanti]:
            ruoli = [r.get("character") for r in a.get("roles") or [] if r.get("character")]
            out.append({"id": a["id"], "nome": a.get("name", ""), "ruolo": ruoli[0] if ruoli else "",
                        "foto": FOTO + a["profile_path"] if a.get("profile_path") else None,
                        "episodi": a.get("total_episode_count")})
        return out
    d = chiama(f"/movie/{id_tmdb}/credits", durata=7 * 86400) or {}
    return [{"id": a["id"], "nome": a.get("name", ""), "ruolo": a.get("character") or "",
             "foto": FOTO + a["profile_path"] if a.get("profile_path") else None} for a in (d.get("cast") or [])[:quanti]]


# Talk show (10767), notiziari (10763) e reality (10764): ospitate, non ruoli.
GENERI_NON_RUOLI = {10763, 10764, 10767}
_SE_STESSO = re.compile(r"(?i)\b(self|himself|herself|themselves|host|guest|sé stess[oa]|se stess[oa]|ospite|conduttore)\b")
# Non accreditato o solo spezzoni d'archivio: su TMDB è un credito, ma la persona non è nel cast del titolo.
_NON_NEL_CAST = re.compile(r"(?i)\b(uncredited|archive footage|archival footage|archival|non accreditat[oa]|"
                           r"filmati d'archivio|immagini d'archivio)\b")
ORDINE_PARTI = {"protagonista": 0, "regia": 1, "altro": 2}


def fa_parte_del_cast(r):
    """Un ruolo vero in un film o in una serie: no talk show, reality, notiziari, né «sé stesso» nei documentari."""
    if r.get("_parte") == "regia":
        return True
    if GENERI_NON_RUOLI & set(r.get("genre_ids") or []):
        return False
    personaggio = r.get("character") or ""
    return not _SE_STESSO.search(personaggio) and not _NON_NEL_CAST.search(personaggio)


def _ruolo_leggibile(personaggio):
    """«Tybalt (voice)» -> «Tybalt (voce)»."""
    return re.sub(r"(?i)\((?:voice|voce)\)", "(voce)", personaggio or "").strip()


def parte_nel_cast(r, episodi_totali=None):
    """«protagonista» o «altro». Film: fra i primi tre; serie: almeno 8 episodi,
    oppure almeno metà degli episodi totali quando la serie è una miniserie verificata."""
    if r.get("media_type") == "movie":
        ordine = r.get("order")
        return "protagonista" if isinstance(ordine, int) and ordine <= 2 else "altro"
    episodi = r.get("episode_count") or 0
    if episodi >= 8:
        return "protagonista"
    if isinstance(episodi_totali, int) and episodi_totali > 0:
        return "protagonista" if episodi * 2 >= episodi_totali else "altro"
    return "altro"


def _episodi_totali_miniserie(cast):
    """Recupera il totale episodi per le 15 serie brevi più conosciute; None = usa la soglia storica."""
    candidate = {}
    for r in cast:
        # solo le serie che finiranno davvero nella pagina (con locandina): niente chiamate sprecate
        if r.get("media_type") != "tv" or not r.get("id") or not r.get("poster_path") or not fa_parte_del_cast(r):
            continue
        episodi = r.get("episode_count") or 0
        if 0 < episodi < 8:
            rid = r["id"]
            voto = r.get("vote_count") or 0
            if rid not in candidate or voto > candidate[rid][0]:
                candidate[rid] = (voto, episodi)
    scelti = sorted(candidate.items(), key=lambda voce: (-voce[1][0], str(voce[0])))[:15]
    totali = {}
    for rid, (_, _) in scelti:
        try:
            d = chiama(f"/tv/{rid}", durata=7 * 86400) or {}
            totale = d.get("number_of_episodes")
            if isinstance(totale, int) and totale > 0:
                totali[rid] = totale
        except Exception:
            # Una scheda non disponibile non deve interrompere la pagina dell'attore.
            continue
    return totali


def persona(id_persona, precisa=True):
    """Un attore: dati, biografia e i titoli in cui ha recitato (i più noti prima)."""
    p = chiama(f"/person/{id_persona}", durata=7 * 86400) or {}
    if p and not p.get("biography"):   # spesso la biografia c'è solo in inglese
        en = chiama(f"/person/{id_persona}", durata=7 * 86400, language="en-US") or {}
        p["biography"] = en.get("biography") or ""
    c = chiama(f"/person/{id_persona}/combined_credits", durata=7 * 86400) or {}
    titoli = {}
    # la ricerca vuole solo l'elenco (precisa=False): niente schede delle serie, che costano fino a 15 chiamate
    totali_miniserie = _episodi_totali_miniserie(c.get("cast") or []) if precisa else {}
    regia = [dict(r, character="Regia", _parte="regia") for r in c.get("crew") or []
             if r.get("job") in ("Director", "Creator")]
    for r in (c.get("cast") or []) + regia:
        tipo = "film" if r.get("media_type") == "movie" else "serie"
        if not r.get("poster_path") or not r.get("id") or not fa_parte_del_cast(r):
            continue
        parte = r.get("_parte") or parte_nel_cast(r, totali_miniserie.get(r.get("id")))
        chiave_t = (tipo, r["id"])
        gia = titoli.get(chiave_t)
        # stesso titolo due volte (attore e regista, o due personaggi): tengo la parte più importante
        if gia and ORDINE_PARTI[gia["parte"]] <= ORDINE_PARTI[parte]:
            continue
        titoli[chiave_t] = {"tipo": tipo, "id": r["id"], "titolo": r.get("title") or r.get("name") or "",
                            "anno": (r.get("release_date") or r.get("first_air_date") or "")[:4],
                            "ruolo": _ruolo_leggibile(r.get("character")), "parte": parte,
                            "voto": round(r.get("vote_average") or 0, 1) or None,
                            "trama": r.get("overview") or "", "immagine": IMG + r["poster_path"],
                            "noto": (r.get("vote_count") or 0, r.get("popularity") or 0),
                            "url": f"https://www.themoviedb.org/{'movie' if tipo == 'film' else 'tv'}/{r['id']}?language={lingua_tmdb()}"}
    # i più conosciuti prima (voti ricevuti, non la popolarità del momento che premia i talk show)
    titoli = sorted(titoli.values(), key=lambda t: (-t["noto"][0], -t["noto"][1]))
    for t in titoli:
        del t["noto"]
    return {"id": p.get("id"), "nome": p.get("name", ""), "bio": p.get("biography") or "",
            "mestiere": p.get("known_for_department") or "",
            "nascita": p.get("birthday"), "luogo": p.get("place_of_birth") or "",
            "foto": "https://image.tmdb.org/t/p/h632" + p["profile_path"] if p.get("profile_path") else None,
            "titoli": titoli[:150]}


POCHI = 4   # con meno risultati di così può esserci un errore di battitura


def cerca_globale(testo):
    """Come _cerca_globale, ma un errore di battitura («interstelar», «tom hidleston») trova lo stesso il titolo o la persona."""
    testo = (testo or "").strip()
    r = _cerca_globale(testo)
    if len(r["persone"]) + len(r["titoli"]) >= POCHI:
        return r
    nome = _forse_cercavi(testo)
    if not nome:
        return r
    giusto = _cerca_globale(nome)
    for k in ("persone", "saghe", "titoli"):   # prima quello che si voleva scrivere, poi il resto
        gia = {(x.get("tipo"), x.get("id")) for x in giusto[k]}
        giusto[k] += [x for x in r[k] if (x.get("tipo"), x.get("id")) not in gia]
    return dict(giusto, corretto=nome)


def _forse_cercavi(testo):
    """Il nome più conosciuto che somiglia a quello scritto. TMDB non perdona gli errori ma completa l'ultima parola:
    si cerca con l'inizio delle parole, che di solito è giusto, e si tiene solo quello che somiglia davvero."""
    parole = testo.split()
    if not parole or len(parole) > 6 or len(parole[-1]) < 5:
        return None
    k = catalogo.chiave(testo)
    migliore, esatto = None, 0   # quello scritto proprio così, se esiste ed è più conosciuto, era giusto
    for lunghezza in dict.fromkeys((max(4, round(len(parole[-1]) * .6)), 3)):
        for r in (chiama("/search/multi", query=" ".join(parole[:-1] + [parole[-1][:lunghezza]]), durata=86400) or {}).get("results") or []:
            for nome in {r.get("name"), r.get("title"), r.get("original_name"), r.get("original_title")} - {None, ""}:
                altro = catalogo.chiave(nome)
                if altro == k:
                    esatto = max(esatto, r.get("popularity") or 0)
                if altro == k or difflib.SequenceMatcher(None, k, altro).ratio() < .85:
                    continue
                if migliore is None or (r.get("popularity") or 0) > migliore[0]:
                    migliore = (r.get("popularity") or 0, nome)
        if migliore or esatto:
            return migliore[1] if migliore and migliore[0] > esatto else None
    return None


def _cerca_globale(testo):
    """Ricerca su TMDB per la barra in alto: persone, saghe e titoli (in italiano)."""
    if len(testo) < 2:
        return {"persone": [], "saghe": [], "titoli": []}
    persone = [r for r in (chiama("/search/person", query=testo, durata=86400) or {}).get("results") or []
               if r.get("profile_path") and (r.get("popularity") or 0) >= 1][:3]
    saghe = []
    for r in ((chiama("/search/collection", query=testo, durata=86400) or {}).get("results") or [])[:2]:
        c = chiama(f"/collection/{r['id']}", durata=7 * 86400) or {}
        parti = sorted((x for x in c.get("parts") or [] if x.get("poster_path")),
                       key=lambda x: x.get("release_date") or "9999")
        if len(parti) >= 2:
            saghe.append({"id": c.get("id"), "nome": c.get("name") or r.get("name") or "",
                          "sfondo": SFONDO_GRANDE + c["backdrop_path"] if c.get("backdrop_path") else None,
                          "parti": [_film(x) for x in parti]})
    titoli = []
    for r in ((chiama("/search/multi", query=testo, durata=86400) or {}).get("results") or [])[:20]:
        if r.get("media_type") == "movie" and r.get("poster_path"):
            titoli.append(_film(r))
        elif r.get("media_type") == "tv" and r.get("poster_path"):
            titoli.append(_serie_breve(r))
    return {"persone": [{"id": r["id"], "nome": r.get("name") or "", "foto": FOTO + r["profile_path"],
                         "mestiere": r.get("known_for_department") or "", "popolarita": r.get("popularity") or 0}
                        for r in persone], "saghe": saghe, "titoli": titoli}


def trailer(tipo, id_tmdb):
    """Indirizzo YouTube del trailer: prima in italiano, poi in inglese. None se non c'è."""
    if not id_tmdb:
        return None
    percorso = f"/{'tv' if tipo in ('tv', 'serie', 'anime', 'episodio') else 'movie'}/{id_tmdb}/videos"
    for lingua in ("it-IT", "en-US"):
        d = chiama(percorso, durata=7 * 24 * 3600, language=lingua) or {}
        video = [v for v in d.get("results") or [] if v.get("site") == "YouTube" and v.get("key")]
        video.sort(key=lambda v: (v.get("type") != "Trailer", not v.get("official"), v.get("type") != "Teaser"))
        if video:
            return f"https://www.youtube.com/watch?v={video[0]['key']}"
    return None
