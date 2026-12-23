"""Video per le app native letti direttamente dal file, senza Jellyfin."""
import logging
import os
import threading

from core import controllo_file

ITALIANO = ("it", "ita", "italian")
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


def leggibile(info, dispositivo):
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
    italiane = [a for a in audio if a.get("lingua") in ITALIANO]
    return any(a["codec"] in dispositivo["audio"] for a in italiane or audio)


def nomi(info):
    """Le tracce del file nell'ordine in cui le conta un lettore: la TV sa scegliere una traccia ma non sempre dirne la lingua."""
    def voce(t):
        return {"indice": t.get("indice"), "lingua": t.get("lingua") or "", "titolo": t.get("titolo") or "", "canali": t.get("canali"), "forzati": bool(t.get("forzati")),
                "immagine": t["codec"] in controllo_file.SUB_GRAFICI}
    video = info.get("video") or {}
    return dict({k: [voce(t) for t in info.get(k) or []] for k in ("audio", "sottotitoli")},
                video={"larghezza": video.get("larghezza"), "altezza": video.get("altezza")})
