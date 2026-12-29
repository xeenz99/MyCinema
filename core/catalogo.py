"""Riconosce serie TV e film dai nomi dei file e propone nomi e cartelle ordinati.

Esempi:
  Breaking.Bad.S01E03.720p.HDTV.x264.mkv      -> Serie TV/Breaking Bad/Stagione 01/Breaking Bad - S01E03.mkv
  the office 2x05 - Il basket.avi             -> Serie TV/The Office/Stagione 02/The Office - S02E05 - Il basket.avi
  Dark/Stagione 2/03 - Ritorno.mp4            -> Serie TV/Dark/Stagione 02/Dark - S02E03 - Ritorno.mp4
  Inception.2010.1080p.BluRay.mkv             -> Film/Inception (2010).mkv
I sottotitoli seguono il loro video (anche con la lingua: .ita.srt). I file non riconosciuti restano come sono.
"""

import collections
import json
import os
import re

VIDEO = {".mkv", ".mp4", ".avi", ".m4v", ".mov", ".wmv", ".ts", ".webm", ".mpg", ".mpeg", ".flv", ".3gp"}
SOTTOTITOLI = {".srt", ".sub", ".ass", ".ssa", ".vtt", ".idx"}
CARTELLA_SERIE, CARTELLA_FILM, CARTELLA_ANIME = "Serie TV", "Film", "Anime"

ETICHETTE = (r"2160p|1080p|1080i|720p|576p|480p|4k|uhd|hdr10\+?|hdr|dv|sdr|x264|x265|h ?264|h ?265|hevc|avc|xvid|divx|"
             r"web ?dl|webdl|webrip|web|bluray|blu ray|brrip|bdrip|bd ?rip|dvdrip|dvd|hdtv|hdrip|tvrip|satrip|dlmux|"
             r"bdmux|mux|ita|eng|en|it|sub|subs|subita|sub ita|multi|dual|aac|ac3|eac3|dts|ddp?5 1|ddp?2 0|ddp|dd|5 1|"
             r"7 1|10bit|8bit|proper|repack|internal|complete|completa|italian|english|amzn|nf|dsnp|hmax|atvp|pmtp|"
             r"rai ?play|mediaset|extended|uncut|remastered|imax|hc|cam|ts|ld|md")
RE_ETICHETTA = re.compile(rf"(?<![a-z0-9])(?:{ETICHETTE})(?![a-z0-9])", re.I)
RE_ANNO = re.compile(r"(?<!\d)(19[3-9]\d|20[0-4]\d)(?!\d)")
RE_LINGUA = re.compile(r"\.(ita|it|italian|eng|en|english|forced|spa|es|fre|fr|ger|de|sdh)$", re.I)

RE_EPISODIO = [
    # S01E02, s1e2, S01E02E03, S01E02-E03, S01 E02, S01.E02
    re.compile(r"(?<![a-z0-9])s(\d{1,2})[ ._-]*e(\d{1,3})(?:[ ._-]*-?[ ._-]*e(\d{1,3}))?", re.I),
    # 1x02, 01x02-03
    re.compile(r"(?<![a-z0-9])(\d{1,2})x(\d{2,3})(?:-(\d{2,3}))?(?![a-z0-9])", re.I),
    # Stagione 1 Episodio 2, Season 1 Episode 2, St 1 Ep 2
    re.compile(r"(?:stagione|season|serie|st\.?)[ ._-]*(\d{1,2})[ ._-]*(?:-[ ._-]*)?(?:episodio|episode|ep\.?|puntata)"
               r"[ ._-]*(\d{1,3})", re.I),
]
RE_SOLO_EPISODIO = re.compile(r"(?<![a-z0-9])(?:episodio|episode|ep\.?|puntata|e)[ ._-]*(\d{1,4})(?![0-9])", re.I)
RE_CARTELLA_STAGIONE = re.compile(r"(?:^|[ ._-])(?:stagione|season|serie|st\.?|s)[ ._-]*(\d{1,2})(?![0-9])", re.I)
RE_NUMERO_INIZIALE = re.compile(r"^(\d{1,3})(?![0-9])[ ._-]*")

# cartelle che contengono tante serie: non sono il nome di una serie
def accorcia(testo, massimo):
    """Taglia a fine parola, con i puntini. Un testo già salvato tagliato a metà parola resta com'è."""
    testo = (testo or "").strip()
    if len(testo) <= massimo:
        return testo
    intero = re.match(r"(?s).*(?=\s)", testo[:massimo])
    return (intero[0].rstrip(" ,;:.-–—\n") if intero and intero[0].strip() else testo[:massimo - 1]) + "…"


CONTENITORI = {"serie", "serie tv", "serietv", "series", "tv", "tv shows", "show", "shows", "anime", "cartoni",
               "cartoni animati", "film", "films", "movies", "movie", "video", "videos", "download", "downloads",
               "torrent", "torrents", "nuovi", "nuove", "da vedere", "visti", "completed", "complete", "media",
               "documentari", "telefilm", "fiction"}
RE_TITOLO_GENERICO = re.compile(r"^(?:episode|episodio|ep|puntata|capitolo|chapter)\s*\d+$", re.I)

PAROLE_MINUSCOLE = {"di", "da", "del", "della", "dei", "e", "il", "la", "le", "lo", "gli", "un", "una", "of", "the",
                    "and", "a", "an", "in", "on", "to", "for", "at"}


# --------------------------------------------------------------------------- pulizia dei nomi
def _spazi(testo):
    # sigle con i punti (S.W.A.T., N.C.I.S.) -> SWAT, NCIS
    testo = re.sub(r"(?<![A-Za-z])((?:[A-Za-z]\.){2,}[A-Za-z]?)\.?(?![A-Za-z])",
                   lambda m: m.group(1).replace(".", "") + " ", testo)
    testo = re.sub(r"[._]+", " ", testo)
    testo = re.sub(r"\s+", " ", testo)
    return testo.strip(" -–—_.,")


def _togli_parentesi(testo):
    return re.sub(r"[\[\{][^\]\}]*[\]\}]", " ", testo)


def pulisci(testo, tieni_anno=False):
    """Toglie qualità, codec, lingue, gruppi tra parentesi quadre e separatori."""
    t = _togli_parentesi(testo)
    t = _spazi(t)
    m = RE_ETICHETTA.search(t)
    if m:
        t = t[:m.start()]   # dalla prima etichetta (720p, ITA, x264…) in poi è tutto da togliere
    if not tieni_anno:
        t = re.sub(r"\(?\s*(?:19[3-9]\d|20[0-4]\d)\s*\)?\s*$", "", t)
    t = re.sub(r"\(\s*\)", "", t)
    return _spazi(t).rstrip(" ([{-–—").lstrip(" )]}-–—")


def maiuscole(testo):
    """Sistema le maiuscole solo se il nome è tutto minuscolo o tutto maiuscolo."""
    if not testo or (testo != testo.lower() and testo != testo.upper()):
        return testo
    if testo == testo.upper() and " " not in testo and len(testo) <= 5:
        return testo   # sigla: SWAT, NCIS
    parole = testo.lower().split()
    out = [p if (i and p in PAROLE_MINUSCOLE) else p[:1].upper() + p[1:] for i, p in enumerate(parole)]
    return " ".join(out)


def chiave(nome):
    """Chiave per riconoscere la stessa serie scritta in modi diversi (The.Office = the office = The Office)."""
    return re.sub(r"[^a-z0-9]", "", nome.lower())


def stesso_anno(a, b):
    """Lo stesso film: le date di uscita cambiano da un Paese all'altro anche di un anno, e a volte l'anno non si sa."""
    try:
        return not a or not b or abs(int(a) - int(b)) <= 1
    except (TypeError, ValueError):
        return str(a) == str(b)


def _sicuro(nome):
    """Nome valido per Windows e Android."""
    nome = re.sub(r'[\\/:*?"<>|]+', " ", nome)
    return re.sub(r"\s+", " ", nome).strip(" .") or "Senza nome"


# --------------------------------------------------------------------------- riconoscimento
def stagione_da_cartella(nome):
    m = RE_CARTELLA_STAGIONE.search(_spazi(nome))
    return int(m.group(1)) if m else None


# Only explicit edition labels. Never strip sequel numbers or unknown subtitles.
_ETICHETTA_EDIZIONE = re.compile(
    r"(?i)(?:^|[\s:–—(\[\{-])(encore|extended(?: edition| cut)?|director['’]?s cut|special edition|"
    r"edizione (?:estesa|speciale)|versione estesa)(?=$|[\s)\]\}])")


def edizione(titolo):
    testo = _spazi(titolo or "")
    for m in _ETICHETTA_EDIZIONE.finditer(testo):
        radice = testo[:m.start()].rstrip(" :-–—([{")
        if radice and not testo[m.end():].strip(" )]}"):
            return radice, m[1].title().replace("'S", "'s").replace("’S", "’s")
    return None


def _titolo_con_edizione(base, anno):
    testo = _spazi(base)
    prima, _, dopo = testo.partition(str(anno))
    prima = prima.rstrip(" ([{-")
    prima = re.sub(r"[\[({]([^\])}]+)[\])}]", r" \1 ", prima).strip()
    scelta = edizione(prima)
    if not scelta:
        # Keep a marker following the year, including bracketed release labels.
        m = _ETICHETTA_EDIZIONE.search(dopo)
        if m and not dopo[:m.start()].strip(" -:()[]{}"):
            scelta = edizione(pulisci(prima) + " " + m[1])
    if not scelta:
        return None
    titolo = pulisci(scelta[0])
    if titolo:
        return maiuscole(titolo) + " - " + scelta[1]


def anno_serie(nome):
    """Only explicit terminal series edition years are identity qualifiers."""
    m = re.search(r"\s*\(((?:19[3-9]|20[0-4])\d)\)\s*$", nome or "")
    return m.group(1) if m else None


def nome_serie_con_anno(testo):
    pulito = pulisci(testo, tieni_anno=True)
    m = re.search(r"\s*\(((?:19[3-9]|20[0-4])\d)\)\s*$", pulito)
    if m:
        base = pulisci(pulito[:m.start()])
        if base:
            return f"{base} ({m[1]})"
    return pulisci(testo)


def alias_stessa_edizione(nome, alias):
    return bool(alias) and anno_serie(nome) == anno_serie(alias)


def analizza(rel):
    """Cosa è il file. rel: percorso relativo con «/». Restituisce un dizionario con
    tipo ("episodio", "film", "sottotitolo-…", "altro"), serie, stagione, episodi, titolo, anno, lingua, est."""
    cartelle = rel.split("/")[:-1]
    nome_file = rel.split("/")[-1]
    base, est = os.path.splitext(nome_file)
    est = est.lower()
    lingua = ""
    if est in SOTTOTITOLI:
        m = RE_LINGUA.search(base)
        if m:
            lingua = m.group(1).lower()
            base = base[:m.start()]
    if est not in VIDEO and est not in SOTTOTITOLI:
        return {"tipo": "altro", "est": est}
    info = {"est": est, "lingua": lingua, "sottotitolo": est in SOTTOTITOLI}

    for regola in RE_EPISODIO:
        m = regola.search(base)
        if m:
            stagione, ep = int(m.group(1)), int(m.group(2))
            fine = int(m.group(3)) if m.lastindex and m.lastindex >= 3 and m.group(3) else None
            prima, dopo = base[:m.start()], base[m.end():]
            return _episodio(info, cartelle, prima, dopo, stagione, ep, fine)

    # solo numero di episodio: la stagione viene dalla cartella («Stagione 2/03 - Titolo.mkv»)
    stagione = next((stagione_da_cartella(c) for c in reversed(cartelle) if stagione_da_cartella(c)), None)
    if stagione:
        m = RE_SOLO_EPISODIO.search(base)
        if m:
            return _episodio(info, cartelle, base[:m.start()], base[m.end():], stagione, int(m.group(1)), None)
        m = RE_NUMERO_INIZIALE.match(_spazi(base))
        if m:
            resto = _spazi(base)[m.end():]
            return _episodio(info, cartelle, "", resto, stagione, int(m.group(1)), None)

    # «Episodio 1015» senza stagione (tipico degli anime): stagione 1, nome dalla cartella
    m = RE_SOLO_EPISODIO.search(base)
    if m and (cartelle or (pulisci(base[:m.start()]) and not RE_ANNO.search(base[m.end():]))) and (
            re.match(r"(?:episodio|episode|ep|puntata)", m.group(0), re.I)
            or anno_serie(nome_serie_con_anno(base[:m.start()]))):
        return _episodio(info, cartelle, base[:m.start()], base[m.end():], 1, int(m.group(1)), None)

    # film: titolo seguito dall'anno tra parentesi, oppure dall'anno e da etichette di qualità/lingua
    # («Video 2019.mp4» non è un film)
    pulito = _spazi(_togli_parentesi(base))
    m = RE_ANNO.search(pulito)
    tra_parentesi = re.search(r"\(\s*(?:19[3-9]\d|20[0-4]\d)\s*\)", base)
    stile_rilascio = re.search(r"\.(?:19[3-9]\d|20[0-4]\d)$", base)   # Matrix.1999
    ed = _titolo_con_edizione(base, m[1]) if m and m.start() > 0 else None
    if m and m.start() > 0 and (ed or tra_parentesi or stile_rilascio or RE_ETICHETTA.search(pulito[m.end():])):
        titolo = ed or pulisci(pulito[:m.start()])
        if titolo:
            return {**info, "tipo": "film", "titolo": maiuscole(titolo), "anno": int(m.group(1))}
    return {**info, "tipo": "altro"}


def serie_da_cartelle(cartelle):
    """Il nome della serie dalle cartelle, partendo da quella più vicina al file.
    Salta le cartelle di stagione («S01», «Stagione 2») e i contenitori («Serie», «Anime»);
    da una cartella-pacchetto («The.Last.of.Us.S02.1080p…») tiene la parte prima della stagione."""
    for c in reversed(cartelle):
        if c.strip().lower() in CONTENITORI:
            continue
        m = re.search(r"(?<![a-z0-9])s\d{1,2}(?:e\d{1,3})?(?![0-9])|(?:stagione|season)[ ._-]*\d", c, re.I)
        if m:
            nome = nome_serie_con_anno(c[:m.start()])
            if nome:
                return nome
            continue   # «S01», «Stagione 2»: si sale
        nome = nome_serie_con_anno(c)
        if nome and nome.lower() not in CONTENITORI:
            return nome
    return ""


def _episodio(info, cartelle, prima, dopo, stagione, ep, fine):
    davanti = nome_serie_con_anno(prima)
    da_cartella = serie_da_cartelle(cartelle)
    titolo = pulisci(_spazi(dopo).lstrip("-– "))
    # A dated filename is stronger than an undated or differently dated package folder.
    if anno_serie(davanti):
        serie = davanti
    elif da_cartella and davanti and chiave(davanti) != chiave(da_cartella) \
            and not chiave(davanti).startswith(chiave(da_cartella)):
        # «The Last of Us/S01/Abbandonata S01E07.mkv»: il testo davanti è il titolo dell'episodio
        serie = da_cartella
        titolo = titolo or davanti
    else:
        serie = davanti or da_cartella
    if titolo and RE_TITOLO_GENERICO.match(titolo):
        titolo = ""
    if titolo and (RE_ANNO.fullmatch(titolo) or len(titolo) > 70 or titolo.isdigit()):
        titolo = ""
    info = {**info, "anime": any(c.strip().lower() in ("anime", "animes", "cartoni giapponesi") for c in cartelle)}
    return {**info, "tipo": "episodio", "serie": maiuscole(serie) or "Serie senza nome", "stagione": stagione,
            "episodio": ep, "fine": fine if fine and fine > ep else None, "titolo": maiuscole(titolo)}


# --------------------------------------------------------------------------- nomi nuovi
def _file_correzioni():
    from core import android
    return os.path.join(android.cartella_dati(), "correzioni_nomi.json")


def correzioni():
    """Le scelte fatte a mano nell'anteprima: nomi di serie corretti, file da non toccare, file confermati."""
    import json
    try:
        with open(_file_correzioni(), encoding="utf-8") as f:
            c = json.load(f)
    except (OSError, ValueError):
        c = {}
    return {"serie": c.get("serie", {}), "escludi": set(c.get("escludi", [])), "conferma": set(c.get("conferma", []))}


def _scrivi_json_atomico(percorso, dati):
    """Pubblica un JSON completo senza rischiare di troncare la versione precedente."""
    temporaneo = percorso + ".tmp"
    try:
        with open(temporaneo, "w", encoding="utf-8") as f:
            json.dump(dati, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporaneo, percorso)
    except Exception:
        try:
            if os.path.exists(temporaneo):
                os.remove(temporaneo)
        except OSError:
            pass
        raise


def salva_correzioni(c):
    _scrivi_json_atomico(_file_correzioni(),
                         {"serie": c["serie"], "escludi": sorted(c["escludi"]),
                          "conferma": sorted(c["conferma"])})


def nuovi_nomi(percorsi, titoli=True, online=False):
    """{rel_vecchio: rel_nuovo} per tutti i percorsi (quelli non riconosciuti restano uguali).

    Le serie scritte in modi diversi finiscono nella stessa cartella, con il nome scritto meglio."""
    analisi = {rel: analizza(rel) for rel in percorsi}
    nomi_fissati = correzioni()["serie"]
    for a in analisi.values():   # nome della serie corretto a mano: vale sempre
        if a["tipo"] == "episodio" and chiave(a["serie"]) in nomi_fissati:
            corretto = nomi_fissati[chiave(a["serie"])]
            if alias_stessa_edizione(a["serie"], corretto):
                a["serie"] = corretto
                a["fissato"] = True
    varianti = collections.defaultdict(collections.Counter)
    for a in analisi.values():
        if a["tipo"] == "episodio":
            varianti[chiave(a["serie"])][a["serie"]] += 1

    ufficiali = {}
    if online and varianti:
        fissate = {chiave(a["serie"]) for a in analisi.values() if a.get("fissato")}
        verifica = controlla_online([max(c, key=c.get) for k, c in varianti.items() if k not in fissate])
        ufficiali = {chiave(n): u for n, u in verifica.items() if u}

    def bel_nome(nome):
        if chiave(nome) in ufficiali:
            return ufficiali[chiave(nome)]
        conti = varianti.get(chiave(nome))
        if not conti:
            return nome
        # il più usato; a parità quello con le maiuscole sistemate e più lungo
        return max(conti.items(), key=lambda kv: (kv[1], kv[0] != kv[0].lower(), len(kv[0])))[0]

    # se almeno un file di una serie sta in una cartella «Anime», tutta la serie è un anime
    anime = {chiave(a["serie"]) for a in analisi.values() if a["tipo"] == "episodio" and a.get("anime")}
    anime |= {chiave(bel_nome(a["serie"])) for a in analisi.values() if a["tipo"] == "episodio" and a.get("anime")}
    out, usati = {}, set()
    for rel in sorted(percorsi):
        a = analisi[rel]
        if a["tipo"] == "episodio":
            serie = _sicuro(bel_nome(a["serie"]))
            codice = f"S{a['stagione']:02d}E{a['episodio']:02d}" + (f"-E{a['fine']:02d}" if a.get("fine") else "")
            nome = f"{serie} - {codice}" + (f" - {a['titolo']}" if titoli and a.get("titolo") else "")
            radice = CARTELLA_ANIME if a.get("anime") or chiave(serie) in anime else CARTELLA_SERIE
            cartella = f"{radice}/{serie}/Stagione {a['stagione']:02d}"
        elif a["tipo"] == "film":
            nome = f"{a['titolo']} ({a['anno']})"
            cartella = CARTELLA_FILM
        else:
            out[rel] = rel
            usati.add(rel.lower())
            continue
        nome = _sicuro(nome)
        if a.get("lingua"):
            nome += f".{a['lingua']}"
        nuovo = f"{cartella}/{nome}{a['est']}"
        n = 2
        while nuovo.lower() in usati:   # due file con lo stesso nome finale: il secondo prende (2)
            nuovo = f"{cartella}/{nome} ({n}){a['est']}"
            n += 1
        usati.add(nuovo.lower())
        out[rel] = nuovo
    return out


# --------------------------------------------------------------------------- nomi originali e controllo online
REGISTRO = ".devicedesk_rinomina.json"


def originali(cartella):
    """{nome_attuale: nome_originale} per i file che MyCinema ha già spostato nella cartella del PC."""
    import json
    if not cartella:
        return {}
    try:
        with open(os.path.join(cartella, REGISTRO), encoding="utf-8") as f:
            fatti = json.load(f)
    except (OSError, ValueError):
        return {}
    attuale_a_orig = {}
    for vecchio, nuovo in fatti:   # in ordine: segue le catene di più riordini
        attuale_a_orig[nuovo] = attuale_a_orig.pop(vecchio, vecchio)
    return attuale_a_orig


def nuovi_nomi_cartella(cartella, percorsi, titoli=True, online=False):
    """Come nuovi_nomi, ma per i file già spostati in passato ragiona sul nome originale
    (così un riordino sbagliato si corregge da solo)."""
    orig = originali(cartella) if cartella else {}
    sorgente = {rel: orig.get(rel, rel) for rel in percorsi}
    mappa = nuovi_nomi(list(sorgente.values()), titoli, online)
    return {rel: mappa[sorgente[rel]] for rel in percorsi}


def _file_cache_online():
    from core import android
    return os.path.join(android.cartella_dati(), "serie_online.json")


def nome_ufficiale(nome, cache=None, timeout=6):
    """Cerca la serie su TVmaze (gratuito). Restituisce il nome ufficiale, "" se non esiste, None se offline."""
    import json
    import urllib.parse
    import urllib.request
    from core import rete_sicura
    k = chiave(nome)
    if cache is not None and k in cache:
        return cache[k]
    try:
        url = "https://api.tvmaze.com/search/shows?q=" + urllib.parse.quote(nome)
        req = urllib.request.Request(url, headers={"User-Agent": "MyCinema"})
        with rete_sicura.apri_api(req, {"api.tvmaze.com"}, timeout) as r:
            risultati = json.loads(r.read().decode("utf-8", "replace"))
    except Exception:
        return None
    esatti = {}
    for x in risultati:
        show = x.get("show") or {}
        nomi = [show.get("name", "")] + [a.get("name", "") for a in (show.get("akas") or []) if isinstance(a, dict)]
        if any(chiave(n) == k for n in nomi if n):
            esatti[show.get("id")] = show.get("name", "")
    trovato = next(iter(esatti.values())) if len(esatti) == 1 else ""
    if cache is not None:
        cache[k] = trovato
    return trovato


def controlla_online(nomi_serie):
    """{nome: nome_ufficiale o "" (non trovata) o None (senza internet)} con una piccola cache sul PC."""
    import json
    try:
        with open(_file_cache_online(), encoding="utf-8") as f:
            cache = json.load(f)
    except (OSError, ValueError):
        cache = {}
    out = {n: nome_ufficiale(n, cache) for n in nomi_serie}
    try:
        with open(_file_cache_online(), "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False)
    except OSError:
        pass
    return out


def riordina_pc(cartella, mappa, log=print):
    """Sposta i file dopo aver salvato in modo sicuro il registro per poter annullare."""
    import json
    pianificati = []
    for vecchio, nuovo in mappa.items():
        if vecchio == nuovo:
            continue
        da = os.path.join(cartella, *vecchio.split("/"))
        a = os.path.join(cartella, *nuovo.split("/"))
        if not os.path.exists(a) and os.path.exists(da):
            pianificati.append([vecchio, nuovo])
    if not pianificati:
        log("Riordinati 0 file nella cartella del PC.")
        return 0

    # Prima registro le operazioni previste: se la scrittura fallisce non sposto
    # nulla senza una traccia utilizzabile per annullare.
    registro = os.path.join(cartella, ".devicedesk_rinomina.json")
    prima = []
    try:
        with open(registro, encoding="utf-8") as f:
            prima = json.load(f)
        if not isinstance(prima, list):
            raise ValueError("struttura inattesa")
    except FileNotFoundError:
        pass
    except ValueError:   # rovinato: non si può più usare, ma non si cancella. Se è solo occupato ci si ferma (OSError)
        prima = []
        os.replace(registro, registro + ".rovinato")
    _scrivi_json_atomico(registro, prima + pianificati)
    try:
        import ctypes
        ctypes.windll.kernel32.SetFileAttributesW(registro, 0x02)
    except Exception:
        pass

    fatti = 0
    for vecchio, nuovo in pianificati:
        da = os.path.join(cartella, *vecchio.split("/"))
        a = os.path.join(cartella, *nuovo.split("/"))
        try:
            os.makedirs(os.path.dirname(a), exist_ok=True)
            os.rename(da, a)
            fatti += 1
        except OSError:
            log(f"  saltato (aperto in un altro programma): {vecchio}")
    # cartelle rimaste vuote
    for radice, dirs, files in os.walk(cartella, topdown=False):
        if radice != cartella and not os.listdir(radice):
            try:
                os.rmdir(radice)
            except OSError:
                pass
    log(f"Riordinati {fatti} file nella cartella del PC.")
    return fatti


def annulla_riordino(cartella, log=print):
    import json
    p = os.path.join(cartella, ".devicedesk_rinomina.json")
    with open(p, encoding="utf-8") as f:
        fatti = json.load(f)
    n, bloccati = 0, []
    for vecchio, nuovo in reversed(fatti):
        da = os.path.join(cartella, *nuovo.split("/"))
        a = os.path.join(cartella, *vecchio.split("/"))
        base = os.path.abspath(cartella) + os.sep
        if not all(os.path.abspath(x).startswith(base) for x in (da, a)):   # il registro sta nella libreria: chiunque può averlo toccato
            continue
        if os.path.exists(da) and not os.path.exists(a):
            try:
                os.makedirs(os.path.dirname(a), exist_ok=True)
                os.rename(da, a)
                n += 1
            except OSError:   # file aperto da un altro programma: lo salto e vado avanti
                bloccati.append([vecchio, nuovo])
    try:
        import ctypes
        ctypes.windll.kernel32.SetFileAttributesW(p, 0x80)
    except Exception:
        pass
    if bloccati:   # restano da rimettere: riprovando più tardi si completano
        _scrivi_json_atomico(p, list(reversed(bloccati)))
    else:
        os.remove(p)
    for radice, _, _ in os.walk(cartella, topdown=False):
        if radice != cartella and not os.listdir(radice):
            try:
                os.rmdir(radice)
            except OSError:
                pass
    log(f"Rimessi {n} file com'erano." + (f" {len(bloccati)} file sono aperti in un altro programma: chiudilo e "
                                          "premi di nuovo «Annulla il riordino del PC»." if bloccati else ""))
    return n
