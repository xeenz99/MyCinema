"""Video per le app native letti direttamente dal file."""
import logging
import os
import re
import threading

from core import controllo_file

# Come i file scrivono le lingue: due lettere, tre lettere o il nome.
CODICI = {"it": ("it", "ita", "italian", "italiano"), "en": ("en", "eng", "english", "inglese")}
_letti = {}
_blocco = threading.Lock()
_nomi = {"mpeg1video": "mpeg2video", "msmpeg4v3": "mpeg4"}


def tracce(percorso):
    """Come controllo_file.leggi, ricordato finché il file non cambia. None se non si riesce a leggere."""
    try:
        st = os.stat(percorso)
        firma = (percorso, st.st_mtime_ns, st.st_size)
        with _blocco:
            if firma in _letti:
                return _letti[firma]
        info = controllo_file.leggi(percorso)
        if not info.get("video"):
            return None
    except Exception as exc:
        logging.info("diretto: tracce non lette (%s)", type(exc).__name__)
        return None
    with _blocco:
        if len(_letti) > 200:
            _letti.clear()
        _letti[firma] = info
    return info


def _della_lingua(traccia, lingua):
    """La traccia è in questa lingua? Vale anche il titolo, quando la lingua non è scritta."""
    codici = next((c for c in CODICI.values() if lingua in c), (lingua,))
    scritta = (traccia.get("lingua") or "").split("-")[0]
    return scritta in codici or scritta in ("", "und") and any(re.search(rf"\b{c}\b", (traccia.get("titolo") or "").lower()) for c in codici)


def scegli_audio(info, lingua=""):
    """La traccia da far partire: la lingua chiesta, quella del programma, quella predefinita del file, la prima. Mai un commento."""
    from core import lingua as programma
    voci = info.get("audio") or []
    buone = [a for a in voci if not a.get("commento") and not re.search(r"comment", a.get("titolo") or "", re.I)] or voci
    for l in (lingua, programma.lingua_attiva()):
        trovata = next((a for a in buone if l and _della_lingua(a, l)), None)
        if trovata:
            return trovata
    return next((a for a in buone if a.get("predefinito")), buone[0] if buone else None)


def sottotitolo_forzato(info, audio):
    """I sottotitoli delle sole scene in lingua straniera, nella lingua dell'audio: accesi da soli. None se non ci sono.

    Chi prepara i file spesso non li segna come forzati: li tradisce il nome, o le poche righe accanto a quelli completi."""
    from core import impostazioni
    if not audio or not impostazioni.del_dispositivo().get("sottotitoli_forzati", True):
        return None
    lingua = next((l for l in CODICI if _della_lingua(audio, l)), audio.get("lingua") or "")
    if not lingua or lingua == "und":
        return None
    voci = [s for s in info.get("sottotitoli") or [] if _della_lingua(s, lingua)]
    segnati = [s for s in voci if s.get("forzati")] or [s for s in voci if re.search(r"forced|forzat|foreign|signs", s.get("titolo") or "", re.I)]
    if segnati:
        return segnati[0]
    contati = sorted((s for s in voci if s.get("righe")), key=lambda s: s["righe"])
    if len(contati) > 1 and contati[0]["righe"] < contati[-1]["righe"] * .25:
        return contati[0]
    return None


def leggibile(info, dispositivo, lingua=""):
    """True se il dispositivo può leggere il file com'è: video, colori e una traccia audio nella lingua giusta."""
    video = info["video"]
    if _nomi.get(video["codec"], video["codec"]) not in dispositivo["video"]:
        return False
    if video.get("dolby_vision") and video.get("dv_profilo") == 5:
        return False   # senza una base compatibile i colori sarebbero sbagliati
    if video.get("trasferimento") in ("smpte2084", "arib-std-b67") and not dispositivo["hdr"]:
        return False
    if video["codec"] == "h264" and "10" in (video.get("profilo") or ""):
        return False   # H.264 a 10 bit: quasi nessun telefono o TV lo decodifica
    audio = [a for a in info.get("audio") or [] if not a.get("commento")] or info.get("audio") or []
    if not audio:
        return True
    voluto = scegli_audio(info, lingua)
    pari = [a for a in audio if a.get("lingua") == voluto.get("lingua")]   # stessa lingua, un'altra codifica: va bene
    return any(a["codec"] in dispositivo["audio"] for a in pari)


def misura_file(info):
    """"4K", "1080p"…: how big the picture of the file is, by either side (films lose their black bars). Empty if not known."""
    v = info.get("video") or {}
    lati = [int(v.get(k) or 0) for k in ("larghezza", "altezza")]
    largo, alto = max(lati), min(lati)
    return next((nome for l, a, nome in ((3200, 1700, "4K"), (2200, 1300, "1440p"), (1700, 950, "1080p"), (1100, 650, "720p"), (1, 1, "480p")) if largo >= l or alto >= a), "")


def nomi(info, lingua=""):
    """Le tracce, con quelle da far partire: «preferita» per l'audio, «predefinito» per i sottotitoli. Sono nell'ordine in cui le conta un lettore: la TV sa scegliere una traccia ma non sempre dirne la lingua."""
    def voce(t):
        return {"indice": t.get("indice"), "lingua": t.get("lingua") or "", "titolo": t.get("titolo") or "", "canali": t.get("canali"), "forzati": bool(t.get("forzati")),
                "immagine": t["codec"] in controllo_file.SUB_GRAFICI}
    video, audio = info.get("video") or {}, scegli_audio(info, lingua)
    forzato = sottotitolo_forzato(info, audio)
    return dict(audio=[dict(voce(a), preferita=a is audio) for a in info.get("audio") or []],
                sottotitoli=[dict(voce(s), predefinito=s is forzato) for s in info.get("sottotitoli") or []],
                video={"larghezza": video.get("larghezza"), "altezza": video.get("altezza"), "hdr": video.get("trasferimento") in ("smpte2084", "arib-std-b67")})
