"""Confronto prudente tra due copie dello stesso film, guardando le tracce vere e non il nome o il peso.

Una copia è «migliore» solo se lo è in modo netto e non fa perdere niente (lingue, canali, sottotitoli, HDR).
In ogni altro caso il verdetto è «dubbio» e si tengono tutte e due: decide la persona.
La copia superata non si cancella: va nella quarantena, da cui si può ripristinare."""
import json
import logging
import math
import os
import re
import subprocess
import time

from core import catalogo, controllo_file

MIGLIORE, PEGGIORE, UGUALE, DUBBIO = "migliore", "peggiore", "uguale", "dubbio"
SCARTO_DURATA_MIN = 1.0      # oltre un minuto di differenza può essere un altro montaggio
SCARTO_FORMATO = 0.05        # inquadratura: 2,39:1 e 16:9 dello stesso film non sono la stessa cosa
SALTO_BITRATE = 1.5          # a parità di risoluzione serve un divario netto
SALTO_BITRATE_STIMATO = 2.0  # quando il bitrate del video è solo stimato
# quanto rende un bit rispetto a H.264: serve solo a confrontare codec diversi
RESA = {"h264": 1.0, "hevc": 1.7, "h265": 1.7, "av1": 2.0, "vp9": 1.6, "vc1": 0.9, "mpeg4": 0.6, "msmpeg4v3": 0.5,
        "mpeg2video": 0.45, "mpeg1video": 0.35}
AUDIO_STIMATO = {"truehd": 4_000_000, "dts": 1_500_000, "flac": 2_000_000, "ac3": 640_000, "eac3": 640_000}
SENZA_PERDITA = {"truehd", "mlp", "flac", "alac"}

EDIZIONI = {
    "estesa": r"extended|estesa|versione integrale|uncut|integrale",
    "regista": r"director'?s?[ ._-]*cut|versione del regista",
    "finale": r"final[ ._-]*cut", "cinema": r"theatrical|cinematografica", "senza censura": r"unrated|uncensored",
    "imax": r"imax", "rimasterizzata": r"remaster(?:ed|izzat[ao])|restored|restaurat[ao]",
    "speciale": r"special[ ._-]*edition|ultimate|anniversary|collector'?s|redux|criterion",
    "open matte": r"open[ ._-]*matte", "3d": r"3d|h-?sbs|h-?ou", "fan": r"fan[ ._-]*edit|workprint",
    "colore": r"colorized|colorizzat[ao]|noir|black[ ._-]*(?:and|&)[ ._-]*(?:white|chrome)",
}
RE_EDIZIONI = {k: re.compile(rf"(?<![a-z0-9])(?:{v})(?![a-z0-9])", re.I) for k, v in EDIZIONI.items()}
RE_SCADENTE = re.compile(r"(?<![a-z0-9])(?:cam|hd-?cam|cam-?rip|ts|hd-?ts|telesync|tc|hd-?tc|telecine|scr|screener|dvd-?scr|"
                         r"r5|md|line[ ._-]*audio|upscaled?|ai[ ._-]*(?:upscale|enhanced))(?![a-z0-9])", re.I)


# --------------------------------------------------------------------------- lettura
def scheda(percorso, nomi=()):
    """Tutto quello che serve al confronto. nomi: altri nomi conosciuti del file (quello con cui è stato scaricato)."""
    info = controllo_file.leggi(percorso)
    testi = [os.path.basename(percorso), info.get("titolo") or "", *(os.path.basename(str(n).replace("\\", "/")) for n in nomi if n)]
    # il titolo del film non deve sembrare un'edizione: guardo solo quello che c'è dopo l'anno, se c'è
    code = []
    for t in testi:
        m = catalogo.RE_ANNO.search(t)
        code.append(t[m.end():] if m else t if t == testi[1] else "")
    return dict(info, edizioni=sorted(k for k, r in RE_EDIZIONI.items() if any(r.search(c) for c in code)),
                scadente=any(RE_SCADENTE.search(c) for c in code),
                esterni=len(controllo_file.sottotitoli_esterni(percorso)))


def classe(video):
    """2160, 1080, 720 o 480, senza farsi ingannare dalle bande nere tagliate."""
    w, h = video.get("larghezza") or 0, video.get("altezza") or 0
    for nome, largo, alto in ((2160, 3200, 1700), (1080, 1700, 900), (720, 1100, 620)):
        if w >= largo or h >= alto:
            return nome
    return 480


def dinamica(video):
    """0 normale, 1 HDR10/HLG, 2 Dolby Vision con base leggibile da tutti; None: Dolby Vision puro (profilo 5)."""
    if video.get("dolby_vision"):
        return None if video.get("dv_profilo") in (None, 5) else 2
    return 1 if video.get("trasferimento") in ("smpte2084", "arib-std-b67") else 0


def bitrate_video(info):
    """(bit al secondo equivalenti H.264, stimato). None se non si può sapere."""
    v = info.get("video") or {}
    valore, stimato = v.get("bitrate"), False
    if not valore:
        totale = info.get("bitrate")
        if not totale:
            return None, True
        valore = totale - sum(a.get("bitrate") or AUDIO_STIMATO.get(a["codec"], 300_000) for a in info.get("audio") or [])
        stimato = True
    if valore <= 0 or v.get("codec") not in RESA:
        return None, True
    return valore * RESA[v["codec"]], stimato


def descrivi(info):
    v = info.get("video")
    if not v:
        return "file non leggibile"
    d = {0: "", 1: " HDR", 2: " Dolby Vision", None: " Dolby Vision 5"}[dinamica(v)]
    b = v.get("bitrate") or info.get("bitrate")
    audio = ", ".join(dict.fromkeys(f"{a['lingua'] or '?'} {_canali(a.get('canali'))}".strip() for a in info.get("audio") or []))
    sub = ", ".join(dict.fromkeys(s["lingua"] or "?" for s in info.get("sottotitoli") or []))
    parti = [f"{classe(v)}p{d}", (v.get("codec") or "").upper(), f"{b / 1e6:.1f} Mb/s" if b else "",
             f"audio {audio}" if audio else "senza audio", f"sottotitoli {sub}" if sub else "",
             "edizione " + ", ".join(info["edizioni"]) if info.get("edizioni") else ""]
    return " · ".join(p for p in parti if p)


def _canali(n):
    return {1: "mono", 2: "2.0", 6: "5.1", 8: "7.1"}.get(n, f"{n} canali" if n else "")


# --------------------------------------------------------------------------- confronto
def _senza_perdita(a):
    return a["codec"] in SENZA_PERDITA or a["codec"].startswith("pcm_") or "ma" in (a.get("profilo") or "").lower().split()


def _commento(a):
    return bool(a.get("commento") or re.search(r"comment|commento", a.get("titolo") or "", re.I))


def _perdite(nuovo, vecchio):
    """Cosa si perderebbe tenendo solo il nuovo."""
    motivi = []
    ignota = ("", "und", "mul", "zxx")
    audio_n, audio_v = nuovo.get("audio") or [], vecchio.get("audio") or []
    if any(a["lingua"] in ignota for a in audio_v + audio_n):
        motivi.append("la lingua di una traccia audio non è indicata")
    for a in audio_v:
        if a["lingua"] in ignota:
            continue
        nome = ("commento audio " if _commento(a) else "audio ") + a["lingua"]
        pari = [n for n in audio_n if n["lingua"] == a["lingua"] and _commento(n) == _commento(a)]
        if not pari:
            motivi.append(f"si perderebbe: {nome}")
        elif not any((n.get("canali") or 0) >= (a.get("canali") or 0) and (_senza_perdita(n) or not _senza_perdita(a))
                     for n in pari):
            motivi.append(f"{nome}: la traccia attuale è più ricca")
        elif a["codec"] not in controllo_file.AUDIO_NO_TV and all(n["codec"] in controllo_file.AUDIO_NO_TV for n in pari):
            motivi.append(f"{nome}: la TV non leggerebbe quello nuovo")
    conta = lambda voci: sum(_commento(a) for a in voci)   # noqa: E731
    if conta(audio_v) > conta(audio_n):
        motivi.append("si perderebbe un commento audio")
    sub_n = {(s["lingua"], bool(s.get("forzati"))) for s in nuovo.get("sottotitoli") or []}
    for s in vecchio.get("sottotitoli") or []:
        if (s["lingua"], bool(s.get("forzati"))) not in sub_n:
            motivi.append(f"si perderebbero: sottotitoli {'forzati ' if s.get('forzati') else ''}{s['lingua'] or 'senza lingua'}")
    if vecchio.get("esterni"):
        motivi.append("ci sono sottotitoli separati fatti per la copia attuale")
    return list(dict.fromkeys(motivi))


def confronta(nuovo, vecchio):
    """(verdetto sul nuovo rispetto al vecchio, motivi). Il dubbio vince sempre."""
    vn, vv = nuovo.get("video"), vecchio.get("video")
    if not vn or not vv or not nuovo.get("audio"):
        return DUBBIO, ["non riesco a leggere le tracce di una delle due copie"]
    dubbi = []
    dn, dv = nuovo.get("durata"), vecchio.get("durata")
    if not dn or not dv:
        dubbi.append("durata non leggibile")
    elif abs(dn - dv) > SCARTO_DURATA_MIN:
        dubbi.append(f"durano diversamente ({dn:.0f} e {dv:.0f} min): può essere un altro montaggio")
    if nuovo.get("edizioni") != vecchio.get("edizioni"):
        dubbi.append("sembrano edizioni diverse (" + (", ".join(sorted({*(nuovo.get("edizioni") or ()), *(vecchio.get("edizioni") or ())}))) + ")")
    forma = [v["larghezza"] / v["altezza"] if v.get("larghezza") and v.get("altezza") else None for v in (vn, vv)]
    if None in forma:
        return DUBBIO, ["dimensioni del video non leggibili"]
    if abs(forma[0] - forma[1]) / forma[1] > SCARTO_FORMATO:
        dubbi.append("inquadratura diversa")
    if nuovo.get("scadente"):
        dubbi.append("il nome dice che è una ripresa al cinema, una copia provvisoria o ingrandita")
    if bool(vn.get("interlacciato")) != bool(vv.get("interlacciato")):
        dubbi.append("una delle due è interlacciata")
    hn, hv = dinamica(vn), dinamica(vv)
    if hn is None or hv is None:
        dubbi.append("Dolby Vision profilo 5: non tutte le TV lo leggono")
    (bn, sn), (bv, sv) = bitrate_video(nuovo), bitrate_video(vecchio)
    if bn is None or bv is None:
        dubbi.append("non so quanto è compresso il video")
    if dubbi:
        return DUBBIO, dubbi
    cn, cv = classe(vn), classe(vv)
    salto = SALTO_BITRATE_STIMATO if sn or sv else SALTO_BITRATE
    if cn < cv and hn <= hv or cn == cv and hn <= hv and bn * salto <= bv or cn == cv and hn < hv and bn <= bv:
        return PEGGIORE, [f"la copia attuale si vede meglio ({cv}p contro {cn}p)" if cn < cv else "la copia attuale è meno compressa o ha l'HDR"]
    meglio = (cn > cv and hn >= hv and bn >= bv or cn == cv and hn > hv and bn >= bv * 0.9
              or cn == cv and hn == hv and bn >= bv * salto)
    if not meglio:
        if cn == cv and hn == hv:
            return UGUALE, ["qualità simile: tengo quella che c'è"]
        return DUBBIO, ["una è meglio in una cosa e l'altra in un'altra"]
    perdite = _perdite(nuovo, vecchio)
    if perdite:
        return DUBBIO, perdite
    return MIGLIORE, [f"{descrivi(nuovo)} al posto di {descrivi(vecchio)}"]


DECODE_STRUMENTI = "manca ffmpeg o ffprobe: reinstalla CineFresh"
DECODE_DURATA = "durata o traccia video non leggibile"
DECODE_ERRORE = "il video non si riproduce fino in fondo: può essere incompleto o rovinato"
DECODE_TEMPO = "la prova di riproduzione non è finita"
DECODE_STOP = "controllo interrotto"


def _prova_processo(cmd, stop, timeout, ritmo=None):
    """Bound the probe/decoder and reap it before releasing Collection ownership."""
    flags = controllo_file.NO_WINDOW | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
    if ritmo is not None:
        cmd = ritmo.comando(cmd)
    with subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, encoding="utf-8", errors="replace", creationflags=flags) as p:
        scadenza = time.monotonic() + timeout
        precedente = None
        try:
            while True:
                if stop is not None and stop.is_set():
                    raise InterruptedError(DECODE_STOP)
                if ritmo is not None:
                    bassa = ritmo.pressione()
                    if bassa != precedente:
                        ritmo.priorita_processo(p, bassa)
                        precedente = bassa
                resta = scadenza - time.monotonic()
                if resta <= 0:
                    raise subprocess.TimeoutExpired(cmd[0], timeout)
                try:
                    out, err = p.communicate(timeout=min(0.5, resta))
                    if stop is not None and stop.is_set():
                        raise InterruptedError(DECODE_STOP)
                    return p.returncode, out, err
                except subprocess.TimeoutExpired:
                    continue
        finally:
            if p.poll() is None:
                p.kill()
                p.communicate()


def riproducibile(percorso, durata=None, stop=None, prima=None, *, app=None):
    """Strict sampled decode at start/middle/tail, not a full-stream integrity proof."""
    ffmpeg, ffprobe = controllo_file._strumento("ffmpeg"), controllo_file._strumento("ffprobe")
    if not ffmpeg or not ffprobe:
        return DECODE_STRUMENTI
    from core import coordinatore
    ritmo = coordinatore.RitmoAnalisi(stop, app=app) if app is not None else None

    def verifica_stop():
        if (stop is not None and stop.is_set()) or (prima is not None and not prima()):
            raise InterruptedError(DECODE_STOP)

    try:
        verifica_stop()
        if durata is None:
            code, out, err = _prova_processo([ffprobe, "-v", "error", "-select_streams", "V:0", "-show_entries",
                                             "stream=duration:format=duration", "-of", "json", percorso], stop, 60, ritmo)
            if code or err.strip():
                return DECODE_DURATA
            dati = json.loads(out)
            if not dati.get("streams"):
                return DECODE_DURATA
            durate = (dati["streams"][0].get("duration"), dati.get("format", {}).get("duration"))
            secondi = 0
            for n in durate:
                try:
                    valore = float(n)
                except (ValueError, TypeError):
                    continue
                if math.isfinite(valore) and valore > 0:
                    secondi = valore
                    break
        else:
            secondi = float(durata) * 60
        if not math.isfinite(secondi) or secondi <= 0:
            return DECODE_DURATA
        # Short/low-FPS videos need only one decoded frame per window. Seek
        # close to the actual tail while leaving room for slow frame cadence.
        punti = {0: 2, max(0, secondi / 2 - 1): 2, max(0, secondi - 3): 3}
        for punto, finestra in punti.items():
            verifica_stop()
            code, out, err = _prova_processo([ffmpeg, "-nostdin", "-v", "error", "-xerror", "-threads", "2",
                                              "-ss", f"{punto:.3f}", "-i", percorso, "-t", str(finestra), "-map", "0:V:0",
                                              "-map", "0:a:0?", "-f", "null", "-progress", "pipe:1", "-"], stop, 180, ritmo)
            fotogrammi = [int(x) for x in re.findall(r"^frame=\s*(\d+)", out or "", re.M)]
            if code or err.strip() or not fotogrammi or fotogrammi[-1] < 1:
                return DECODE_ERRORE
    except InterruptedError:
        return DECODE_STOP
    except (ValueError, TypeError, KeyError, IndexError):
        return DECODE_DURATA
    except (OSError, subprocess.TimeoutExpired):
        return DECODE_TEMPO
    return ""


# --------------------------------------------------------------------------- protezioni e quarantena
def automatica():
    """Sostituzioni e doppioni da soli: spento finché non lo accendi tu."""
    from core import impostazioni
    return impostazioni.carica().get("raccolta_migliora") is True


def vietato(percorso, app=None):
    """Perché questo file non si può mettere da parte adesso ("" se si può). Nel dubbio, non si tocca."""
    from core import identificazioni, pulizia_visti
    try:
        tieni = identificazioni.estendi_percorsi_da_tenere(pulizia_visti.tenuti(rigorosa=True))
        pendenti = identificazioni.percorsi_protetti()
    except Exception:
        logging.exception("protezioni non leggibili")
        return "non riesco a leggere l'elenco dei file protetti"
    if pulizia_visti._norma(percorso) in tieni:
        return "hai scelto di tenere la copia attuale"
    if identificazioni.percorso_canonico(percorso) in pendenti:
        return "la copia attuale aspetta la conferma dopo una rinomina"
    player = getattr(getattr(app, "ui", None), "_player", None)
    try:
        if getattr(app, "guardando", False) or (player and player.in_uso()):
            return "stai guardando qualcosa: riprovo dopo"
    except Exception:
        return "non so se stai guardando qualcosa: riprovo dopo"
    return ""


def metti_da_parte(percorso, identita):
    """Quarantena recuperabile, sullo stesso disco. Ritorna la cartella della voce."""
    from core import pulizia_visti
    if os.name != "nt":
        raise OSError("Quarantena disponibile solo su Windows")
    return os.path.dirname(pulizia_visti._isola_windows(percorso, tuple(identita)))


def in_quarantena(cartella):
    """La copia messa da parte c'è ancora? Dopo i giorni scelti si elimina da sola."""
    from core import pulizia_visti
    try:
        return bool(cartella) and os.path.isfile(pulizia_visti._manifesto(pulizia_visti._trova_voce(cartella))["destinazione"])
    except (OSError, ValueError, KeyError, TypeError):
        return False


def rimetti(cartella):
    """Riporta il file al suo posto e toglie la cartella di quarantena rimasta vuota."""
    from core import pulizia_visti
    pulizia_visti.recupera_quarantena_windows(cartella)
    if os.path.isdir(cartella):
        pulizia_visti._pulisci_voce(cartella)


def cerca_quarantena(origine):
    """La voce di quarantena verificata di un file, cercata accanto a dove stava."""
    from core import pulizia_visti
    base = os.path.dirname(origine)
    try:
        cartelle = [os.path.join(base, n) for n in os.listdir(base) if n.casefold().startswith(pulizia_visti.VOCE_VECCHIA)]
    except OSError:
        return None
    while True:
        cartelle += pulizia_visti._voci_del_contenitore(os.path.join(base, pulizia_visti.CONTENITORE))
        if os.path.dirname(base) == base:
            break
        base = os.path.dirname(base)
    for cartella in cartelle:
        try:
            m = pulizia_visti._manifesto(cartella)
            if pulizia_visti._norma(m["origine"]) == pulizia_visti._norma(origine) and os.path.isfile(m["destinazione"]):
                return cartella
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return None


# --------------------------------------------------------------------------- copie dello stesso film in libreria
def _identificativi():
    from core import media
    from core.identificazioni import percorso_canonico
    return {percorso_canonico(p): f.get("id") for p, f in (getattr(media.analizza_libreria, "film_info", {}) or {}).items()
            if f.get("id")}


def _stesso_nome_in_due_lingue(a, b):
    """«Titolo - Title (2008)» e «Titolo (2008)»: stesso anno e una delle due metà uguale."""
    from core import tmdb
    pezzi = [re.fullmatch(r"(.+?)\s*\(((?:19|20)\d\d)\)", x.strip()) for x in (a, b)]
    if not all(pezzi) or pezzi[0][2] != pezzi[1][2]:
        return False
    meta = [{catalogo.chiave(x) for x in tmdb.RE_DUE_TITOLI.split(m[1]) if x.strip()} for m in pezzi]
    return sorted(map(len, meta)) == [1, 2] and bool(meta[0] & meta[1])


def altre_copie(destinazione, percorso, id_tmdb):
    """File in libreria che sono lo stesso film: stesso nome (anche con un'altra estensione), stesso ID di TMDB, o
    nome in due lingue («italiano - inglese») che contiene quello nuovo, con lo stesso anno e nessun altro ID."""
    from core import media
    from core.identificazioni import percorso_canonico
    trovati, noti = {}, _identificativi()
    cartella, base = os.path.split(percorso)
    base = os.path.splitext(base)[0].casefold()
    try:
        for n in os.listdir(cartella):
            b, est = os.path.splitext(n)
            if est.lower() not in catalogo.VIDEO:
                continue
            p = os.path.join(cartella, n)
            k = percorso_canonico(p)
            if b.casefold() == base or (not catalogo.edizione(catalogo.RE_ANNO.split(b)[0].rstrip(" ("))
                                        and not catalogo.edizione(catalogo.RE_ANNO.split(base)[0].rstrip(" ("))
                                        and _stesso_nome_in_due_lingue(b, base) and noti.get(k) in (None, id_tmdb)):
                trovati[k] = p
    except OSError:
        pass
    radice = percorso_canonico(destinazione) + os.sep
    for p, f in (getattr(media.analizza_libreria, "film_info", {}) or {}).items():
        k = percorso_canonico(p)
        if id_tmdb and f.get("id") == id_tmdb and k.startswith(radice) and os.path.isfile(p):
            trovati.setdefault(k, p)
    return list(trovati.values())


def nomi_originali(percorso):
    """Come si chiamava il file quando è stato scaricato: lì resta scritta l'edizione, tolta poi dal nome."""
    from core import pulizia_visti, raccolta
    n = pulizia_visti._norma(percorso)
    return [o.get("da") for o in raccolta.stato()["storico"] if o.get("a") and pulizia_visti._norma(o["a"]) == n]


def stesso_contenuto(a, b, stop=None, avanzamento=None, blocco=4 * 1024 * 1024):
    """True solo se i due file sono uguali byte per byte. Legge finché trova una differenza."""
    totale = os.path.getsize(a)
    if totale != os.path.getsize(b):
        return False
    letti = 0
    with open(a, "rb") as fa, open(b, "rb") as fb:
        while True:
            if stop is not None and stop.is_set():
                raise InterruptedError("confronto interrotto")
            x, y = fa.read(blocco), fb.read(blocco)
            if x != y:
                return False
            if not x:
                return letti == totale
            letti += len(x)
            if avanzamento:
                avanzamento(letti / totale)


def doppioni(cartella, stop=None, avanzamento=None, solo=None, contenuto=False):
    """Gruppi di copie dello stesso film: [{"titolo", "anno", "copie": [...]}]. Legge soltanto.
    Ogni copia ha "superata_da" (percorso) solo se un'altra è nettamente migliore.
    solo: percorsi canonici di un film, per guardare soltanto quello. contenuto: aggiunge "identici"."""
    from core import media, pulizia_visti
    from core.identificazioni import percorso_canonico
    _, film = media.libreria(cartella)
    if solo is not None:
        film = [f for f in film if percorso_canonico(f[2]) in solo]
    ids = _identificativi()
    per_nome = {}
    for titolo, anno, p in film:
        per_nome.setdefault((catalogo.chiave(titolo), anno), []).append((titolo, anno, p, ids.get(percorso_canonico(p))))
    gruppi = {}
    for k, voci in per_nome.items():
        noti = {v[3] for v in voci if v[3]}
        for v in voci:
            i = v[3] or (next(iter(noti)) if len(noti) == 1 else None)
            gruppi.setdefault(("id", i) if i else k, []).append(v)
    out = []
    da_fare = [v for v in gruppi.values() if len(v) > 1]
    for i, voci in enumerate(da_fare, 1):
        if stop is not None and stop.is_set():
            break
        if avanzamento:
            avanzamento(f"{voci[0][0]}", i / len(da_fare))
        copie, visti = [], set()
        for titolo, anno, p, _ in voci:
            try:
                identita = pulizia_visti.identita_file(p)
                if identita[:2] in visti:   # lo stesso file raggiunto da due nomi non è un doppione
                    continue
                visti.add(identita[:2])
                s = scheda(p, nomi_originali(p))
            except Exception:
                logging.warning("doppioni: una copia non è leggibile")
                s, identita = {}, None
            copie.append({"percorso": p, "identita": list(identita) if identita else None, "scheda": s,
                          "dimensione": identita[2] if identita else 0, "descrizione": descrivi(s)})
        if len(copie) < 2:
            continue
        for c in copie:
            verdetti = [(altra, *confronta(altra["scheda"], c["scheda"])) for altra in copie if altra is not c]
            meglio = next((a for a, v, _ in verdetti if v == MIGLIORE), None)
            c["superata_da"] = meglio["percorso"] if meglio else None
            c["motivi"] = [] if meglio else list(dict.fromkeys(
                "qualità simile: scegli tu quale tenere" if v == UGUALE else m
                for _, v, ms in verdetti if v in (DUBBIO, UGUALE) for m in ms))
        if all(c["superata_da"] for c in copie):
            for c in copie:
                c["superata_da"] = None
        gruppo = {"titolo": voci[0][0], "anno": voci[0][1], "copie": copie}
        if contenuto:
            gruppo["identici"] = all(stesso_contenuto(copie[0]["percorso"], c["percorso"], stop,
                                                      avanzamento and (lambda x: avanzamento("Confronto i file", x)))
                                     for c in copie[1:])
            if gruppo["identici"]:
                for c in copie:
                    c["superata_da"], c["motivi"] = None, []
        out.append(gruppo)
    return out


def togli_copia(copia, altre, app=None, stop=None):
    """Mette da parte una copia solo se ne resta almeno un'altra invariata che si riproduce davvero."""
    from core import peso, pulizia_visti
    if not copia.get("identita"):
        raise OSError("copia non verificabile")
    motivo = vietato(copia["percorso"], app)
    if motivo:
        raise OSError(motivo)

    def superstite_valido(a):
        return (a.get("identita") and os.path.normcase(os.path.abspath(a["percorso"])) != os.path.normcase(os.path.abspath(copia["percorso"]))
                and list(pulizia_visti.identita_file(a["percorso"])) == list(a["identita"])
                and not peso.difetto_grave(a["percorso"]))

    resta = None
    for a in altre:
        try:
            if superstite_valido(a) and not riproducibile(a["percorso"], a["scheda"].get("durata"), stop, app=app) and superstite_valido(a):
                resta = a
                break
        except OSError:
            continue
    if resta is None:
        raise OSError("l'altra copia non si riproduce, ha un difetto noto o è cambiata: non tolgo niente")
    if stop is not None and stop.is_set():
        raise InterruptedError("controllo interrotto")
    # Playback, keep flags and identity may change while the samples are decoded.
    motivo = vietato(copia["percorso"], app)
    if motivo:
        raise OSError(motivo)
    if list(pulizia_visti.identita_file(copia["percorso"])) != list(copia["identita"]):
        raise OSError("il file è cambiato: ricontrolla i doppioni")
    if not superstite_valido(resta):
        raise OSError("l'altra copia è cambiata o ha un difetto noto: non tolgo niente")
    voce = metti_da_parte(copia["percorso"], copia["identita"])
    _segue_scheda(copia["percorso"], [a["percorso"] for a in altre], voce)
    return voce


def _segue_scheda(percorso, altre, voce):
    """La scheda .nfo della copia tolta la accompagna in quarantena, se non serve anche a un'altra copia."""
    base = os.path.splitext(percorso)[0]
    if any(os.path.normcase(os.path.splitext(a)[0]) == os.path.normcase(base) for a in altre):
        return
    scheda_nfo = base + ".nfo"
    try:
        if os.path.isfile(scheda_nfo) and not os.path.islink(scheda_nfo):
            os.rename(scheda_nfo, os.path.join(voce, os.path.basename(scheda_nfo)))
    except OSError:
        logging.warning("doppioni: la scheda .nfo è rimasta accanto ai film")
