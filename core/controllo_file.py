"""Controllo dei file della libreria: la TV li legge? c'è l'audio italiano? ci sono i sottotitoli italiani?

Legge le tracce con ffprobe (installato con MyCinema; altrimenti quello del PC).
Regole per le TV Samsung (Tizen): non leggono l'audio DTS (tutte le versioni) né il Dolby TrueHD; il Dolby Vision
«puro» (profilo 5) va convertito; i sottotitoli grafici (PGS dei Blu-ray, VobSub dei DVD) e gli ASS, se li attivi,
costringono MyCinema a «stamparli» sul video. Il resto (H.264, HEVC anche 10 bit/HDR10, VP9, AV1, AAC, AC3, E-AC3,
MP3, FLAC) va diretto.
"""

import json
import logging
import os
import shutil
import subprocess
import sys
import threading
import time
import tempfile
import uuid

from core import android, catalogo, registri

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
AUDIO_NO_TV = {"dts", "truehd", "mlp"}
SUB_GRAFICI = {"hdmv_pgs_subtitle", "pgssub", "dvd_subtitle", "dvb_subtitle", "xsub"}
SUB_PESANTI = {"ass", "ssa"}
LINGUA_ITA = {"ita", "it", "italian", "italiano"}


# --------------------------------------------------------------------------- ffprobe / ffmpeg
def _strumento(nome):
    """Percorso di ffprobe/ffmpeg: quello installato con MyCinema, poi quello nel PATH."""
    exe = nome + (".exe" if os.name == "nt" else "")
    if getattr(sys, "frozen", False):   # MyCinema\\versions\\<versione>\\MyCinema.exe → MyCinema\\ffmpeg
        p = os.path.join(os.path.dirname(os.path.abspath(sys.executable)), "..", "..", "ffmpeg", exe)
        if os.path.isfile(p):
            return os.path.normpath(p)
    return shutil.which(nome)


def disponibile():
    return bool(_strumento("ffprobe"))


def leggi(percorso):
    """Tracce del file: {"video": {...}|None, "audio": [...], "sottotitoli": [...], "durata": minuti}."""
    ffprobe = _strumento("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe non trovato: reinstalla CineFresh")
    r = subprocess.run([ffprobe, "-v", "error", "-print_format", "json", "-show_streams", "-show_format", percorso],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
                       creationflags=NO_WINDOW)
    dati = json.loads(r.stdout or "{}")
    if r.returncode and not dati.get("streams"):
        raise RuntimeError("il file non si legge: forse è rovinato o ancora in arrivo")
    out = {"video": None, "audio": [], "sottotitoli": [], "durata": None}
    for s in dati.get("streams", []):
        tipo = s.get("codec_type")
        tag = {k.lower(): v for k, v in (s.get("tags") or {}).items()}
        bit = s.get("bit_rate") or next((v for k, v in tag.items() if k == "bps" or k.startswith("bps-")), None)
        voce = {"bitrate": int(bit) if str(bit or "").isdigit() else None, "indice": s.get("index"), "codec": (s.get("codec_name") or "").lower(),
                "lingua": (tag.get("language") or "").lower(), "titolo": tag.get("title") or ""}
        if tipo == "video" and out["video"] is None and not (s.get("disposition") or {}).get("attached_pic"):
            voce.update(trasferimento=(s.get("color_transfer") or "").lower(),
                        interlacciato=s.get("field_order") in ("tt", "bb", "tb", "bt"),
                        profilo=s.get("profile") or "", livello=s.get("level"), larghezza=s.get("width"),
                        altezza=s.get("height"), codificata=(s.get("coded_width"), s.get("coded_height")),
                        dolby_vision=any("dovi" in json.dumps(x).lower() or "dolby vision" in json.dumps(x).lower()
                                         for x in s.get("side_data_list") or []),
                        dv_profilo=next((x.get("dv_profile") for x in s.get("side_data_list") or []
                                         if x.get("dv_profile") is not None), None))
            out["video"] = voce
        elif tipo == "audio":
            voce.update(canali=s.get("channels"), commento=bool((s.get("disposition") or {}).get("comment")), predefinito=bool((s.get("disposition") or {}).get("default")), profilo=(s.get("profile") or ""))
            out["audio"].append(voce)
        elif tipo == "subtitle":
            righe = next((v for k, v in tag.items() if k.startswith("number_of_frames")), "")
            voce.update(forzati=bool((s.get("disposition") or {}).get("forced")), righe=int(righe) if str(righe).isdigit() else None)
            out["sottotitoli"].append(voce)
    contenitore = dati.get("format", {})
    out["titolo"] = next((v for k, v in (contenitore.get("tags") or {}).items() if k.lower() == "title"), "")
    out["bitrate"] = int(contenitore["bit_rate"]) if str(contenitore.get("bit_rate") or "").isdigit() else None
    try:
        out["durata"] = float(dati.get("format", {}).get("duration")) / 60
    except (TypeError, ValueError):
        pass
    return out


# --------------------------------------------------------------------------- valutazione
def sottotitoli_esterni(percorso):
    """File .srt/.ass… accanto al video, con la lingua (Episodio.it.srt → «it»)."""
    cartella = os.path.dirname(percorso)
    base = os.path.splitext(os.path.basename(percorso))[0].lower()
    out = []
    try:
        nomi = os.listdir(cartella)
    except OSError:
        return out
    for n in nomi:
        b, est = os.path.splitext(n)
        if est.lower() in catalogo.SOTTOTITOLI and b.lower().startswith(base) and b[len(base):][:1] in ("", ".", "-", "_"):   # «Film 1» non prende quelli di «Film 10»
            lingua = b[len(base):].strip(".").lower().split(".")[0] if len(b) > len(base) else ""
            out.append({"percorso": os.path.join(cartella, n), "lingua": lingua})
    return out


def valuta(info, esterni=()):
    """Problemi del file. [{"tipo", "testo", "grave"}]  tipi: tv_audio, tv_video, sub_grafici, no_ita, lingua_ignota,
    no_sub_ita."""
    problemi = []
    v = info.get("video") or {}
    audio = info.get("audio") or []
    if audio and all(a["codec"] in AUDIO_NO_TV for a in audio):
        nomi = ", ".join(sorted({a["codec"].upper() for a in audio}))
        problemi.append({"tipo": "tv_audio", "grave": True,
                         "testo": f"audio {nomi}: la TV non lo legge, CineFresh deve convertirlo ogni volta"})
    elif any(a["codec"] in AUDIO_NO_TV for a in audio):
        problemi.append({"tipo": "tv_audio", "grave": False,
                         "testo": "una delle tracce audio è DTS/TrueHD: se scegli quella, CineFresh la converte"})
    if v.get("dolby_vision") and v.get("dv_profilo") == 5:
        problemi.append({"tipo": "tv_video", "grave": True,
                         "testo": "Dolby Vision profilo 5: la TV non lo legge, serve la conversione al volo"})
    if v.get("codec") == "h264" and (v.get("livello") or 0) > 51:
        problemi.append({"tipo": "tv_video", "grave": False,
                         "testo": f"H.264 livello {v['livello'] / 10:.1f}: alcune TV Samsung si bloccano"})
    grafici = [s for s in info.get("sottotitoli") or [] if s["codec"] in SUB_GRAFICI | SUB_PESANTI]
    if grafici:
        problemi.append({"tipo": "sub_grafici", "grave": False,
                         "testo": "sottotitoli grafici/ASS: se li attivi CineFresh deve disegnarli sul video"})
    lingue_audio = [a["lingua"] for a in audio]
    ha_ita_audio = any(x in LINGUA_ITA for x in lingue_audio)
    if audio and not ha_ita_audio:
        if all(x in ("", "und") for x in lingue_audio):
            problemi.append({"tipo": "lingua_ignota", "grave": False,
                             "testo": "la lingua dell'audio non è indicata nel file"})
        else:
            problemi.append({"tipo": "no_ita", "grave": True,
                             "testo": "senza audio italiano (" + ", ".join(sorted(set(lingue_audio))) + ")"})
    ha_sub_ita = any(s["lingua"] in LINGUA_ITA for s in info.get("sottotitoli") or []) or \
        any(e["lingua"] in LINGUA_ITA for e in esterni)
    if not ha_ita_audio and not ha_sub_ita:
        problemi.append({"tipo": "no_sub_ita", "grave": True, "testo": "nessun sottotitolo italiano"})
    return problemi


# --------------------------------------------------------------------------- controllo della libreria (con cache)
def _file_cache():
    return os.path.join(android.cartella_dati(), "controllo_cache.json")


def _cache():
    try:
        with open(_file_cache(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _salva_cache(c):
    tmp = _file_cache() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(c, f, ensure_ascii=False)
    registri.sostituisci(tmp, _file_cache())


def controlla_cartella(cartella, avanzamento=None, ferma=None):
    """Controlla tutti i video della cartella (quelli già visti e non cambiati vengono dalla cache).
    Restituisce [{"percorso", "rel", "info", "problemi"}]."""
    video = []
    for radice, dirs, nomi in os.walk(cartella):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for n in nomi:
            if os.path.splitext(n)[1].lower() in catalogo.VIDEO:
                video.append(os.path.join(radice, n))
    video.sort()
    cache = _cache()
    out = []
    for i, p in enumerate(video, 1):
        if ferma and ferma():
            break
        if avanzamento:
            avanzamento(i, len(video), os.path.basename(p))
        try:
            st = os.stat(p)
        except OSError:
            continue
        chiave = f"{st.st_size}|{int(st.st_mtime)}"
        voce = cache.get(p)
        if voce and voce.get("k") == chiave:
            info = voce["info"]
        else:
            try:
                info = leggi(p)
                cache[p] = {"k": chiave, "info": info}
            except Exception as exc:
                info = {"errore": str(exc)}   # non si ricorda: la prossima volta potrebbe leggersi
        problemi = [] if info.get("errore") else valuta(info, sottotitoli_esterni(p))
        out.append({"percorso": p, "rel": os.path.relpath(p, cartella).replace(os.sep, "/"), "info": info,
                    "problemi": problemi})
        if i % 25 == 0:
            _salva_cache(cache)
    _salva_cache(cache)
    return out


# --------------------------------------------------------------------------- sistemare l'audio
def _copia_non_buona(prima, tmp):
    """Perché la copia non può prendere il posto dell'originale; vuoto se è intera."""
    try:
        dopo = leggi(tmp)
    except Exception as exc:   # noqa: BLE001 - qualunque dubbio vale come «no»
        return f"non si legge ({exc})"
    if len(dopo["audio"]) != len(prima["audio"]):
        return "mancano delle tracce audio"
    if (prima.get("durata") or 0) - (dopo.get("durata") or 0) > max(0.1, 0.01 * (prima.get("durata") or 0)):
        return "è più corta dell'originale"
    return ""


def _sposta_esclusivo(da, a):
    if os.name == "nt":
        os.rename(da, a)  # Windows refuses an existing destination.
    else:
        os.link(da, a)
        os.unlink(da)


# Il giornale delle conversioni: se il PC si spegne durante lo scambio, il film avrebbe solo il nome «.originale», che la
# libreria non riconosce, e la copia di lavoro resterebbe sul disco per sempre.
_conversione = threading.Lock()
_LAVORO = ".mycinema-audio-"


def _file_giornale():
    return os.path.join(android.cartella_dati(), "conversione_audio.json")


def _annota(lavoro, voce=None):
    """Scrive o, senza [voce], toglie una conversione dal giornale."""
    d = registri.per_modificare(_file_giornale(), dict)
    if voce is None and lavoro not in d:
        return
    d.pop(lavoro, None)
    if voce is not None:
        d[lavoro] = voce
    registri.scrivi(_file_giornale(), d)


def _togli_originale(vecchio):
    from core import pulizia_visti
    if os.name == "nt":
        return pulizia_visti._nel_cestino([vecchio])
    os.remove(vecchio)
    return True


def _togli_lavoro(lavoro, percorso):
    """Solo la cartella fatta da MyCinema accanto al film, e solo ciò che ci ha messo dentro."""
    if not os.path.lexists(lavoro):
        return
    if (os.path.islink(lavoro) or not os.path.basename(lavoro).startswith(_LAVORO)
            or os.path.normcase(os.path.dirname(lavoro)) != os.path.normcase(os.path.dirname(os.path.abspath(percorso)))):
        raise OSError("cartella di lavoro non riconosciuta")
    for nome in ("audio.mkv", "audio.mp4"):
        if os.path.lexists(os.path.join(lavoro, nome)):
            os.remove(os.path.join(lavoro, nome))
    os.rmdir(lavoro)


def _recupera(lavoro, voce):
    """True se di questa conversione non resta più niente da sistemare. Nel dubbio non tocca nessun video."""
    from core import pulizia_visti
    percorso, vecchio, nuovo = voce["percorso"], voce["vecchio"], voce["nuovo"]
    if not os.path.isdir(os.path.dirname(percorso)):
        return False   # disco scollegato: si riprova quando torna
    if os.path.lexists(vecchio) and list(pulizia_visti.identita_file(vecchio)[:4]) == voce["identita"]:
        if os.path.lexists(nuovo):   # lo scambio era finito, mancava solo il Cestino
            if _copia_non_buona(leggi(vecchio), nuovo):
                logging.warning("conversione audio interrotta: tengo sia l'originale sia la copia")
                return False
            if not _togli_originale(vecchio):
                return False
        elif not os.path.lexists(percorso):
            _sposta_esclusivo(vecchio, percorso)
            logging.warning("conversione audio interrotta: rimesso al suo posto il film originale")
    _togli_lavoro(lavoro, percorso)
    return True


def recupera_conversioni():
    """Prima di leggere la libreria: rimette a posto le conversioni dell'audio interrotte da uno spegnimento."""
    if not os.path.exists(_file_giornale()) or not _conversione.acquire(blocking=False):
        return
    try:
        for lavoro, voce in list(registri.leggi(_file_giornale(), dict).items()):
            try:
                if _recupera(lavoro, voce):
                    _annota(lavoro)
            except Exception:   # noqa: BLE001 - una voce storta non ferma le altre né la libreria
                logging.exception("conversione audio interrotta: non riesco ancora a sistemarla")
    except OSError:
        logging.exception("giornale delle conversioni non leggibile")
    finally:
        _conversione.release()


def sistema_audio(percorso, log=print, avanzamento=None):
    """Converte SOLO le tracce audio DTS/TrueHD in Dolby Digital Plus (E-AC3, lo legge ogni TV), copiando video
    e sottotitoli così come sono (veloce, nessuna perdita di qualità). L'originale va nel Cestino."""
    ffmpeg = _strumento("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg non trovato: reinstalla CineFresh")
    info = leggi(percorso)
    da_convertire = [i for i, a in enumerate(info["audio"]) if a["codec"] in AUDIO_NO_TV]
    if not da_convertire:
        return False
    base, est = os.path.splitext(percorso)
    est_out = ".mp4" if est.lower() == ".mp4" else ".mkv"
    with _conversione:
        lavoro = None
        try:
            with tempfile.TemporaryDirectory(prefix=_LAVORO, dir=os.path.dirname(os.path.abspath(percorso))) as lavoro:
                tmp = os.path.join(lavoro, "audio" + est_out)
                return _converti_audio(percorso, log, avanzamento, info, da_convertire, base, est, tmp, ffmpeg)
        finally:
            # Se il film non è tornato al suo posto la voce resta: ci pensa la prossima lettura della libreria.
            if lavoro and not os.path.lexists(lavoro) and (os.path.lexists(percorso) or os.path.lexists(base + est_out)):
                try:
                    _annota(lavoro)
                except OSError:
                    logging.exception("giornale delle conversioni non aggiornato")


def _converti_audio(percorso, log, avanzamento, info, da_convertire, base, est, tmp, ffmpeg):
    cmd = [ffmpeg, "-hide_banner", "-y", "-i", percorso, "-map", "0", "-c", "copy"]
    for i in da_convertire:
        canali = min(info["audio"][i].get("canali") or 6, 6)
        cmd += [f"-c:a:{i}", "eac3", f"-b:a:{i}", "640k" if canali > 2 else "256k", f"-ac:a:{i}", str(canali)]
    if est.lower() == ".mp4":
        cmd += ["-c:s", "mov_text"]
    cmd += ["-progress", "pipe:1", "-nostats", tmp]
    nuovo = base + os.path.splitext(tmp)[1]
    if os.path.normcase(nuovo) != os.path.normcase(percorso) and os.path.exists(nuovo):
        raise RuntimeError(f"accanto c'è già {os.path.basename(nuovo)}: non lo sovrascrivo")
    from core import pulizia_visti
    prima = pulizia_visti.identita_file(percorso)
    if shutil.disk_usage(os.path.dirname(os.path.abspath(percorso))).free < os.path.getsize(percorso) + 500 * 1024 ** 2:
        raise RuntimeError("non c'è abbastanza spazio sul disco")
    vecchio_tmp = percorso + ".originale"
    if os.path.lexists(vecchio_tmp):
        vecchio_tmp = percorso + "." + uuid.uuid4().hex + ".originale"
    _annota(os.path.dirname(tmp), {"percorso": os.path.abspath(percorso), "vecchio": os.path.abspath(vecchio_tmp),
                                   "nuovo": os.path.abspath(nuovo), "identita": list(prima[:4])})
    log(f"Sistemo l'audio di {os.path.basename(percorso)}…")
    durata, fatto = (info.get("durata") or 0) * 60, 0
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                         errors="replace", creationflags=NO_WINDOW)
    for riga in p.stdout:
        # Il tempo è quello della traccia più indietro: con pochi sottotitoli resta fermo. Il peso scritto va sempre avanti.
        if riga.startswith(("out_time_ms=", "total_size=")) and durata and avanzamento:
            try:
                n = int(riga.split("=")[1])
                fatto = max(fatto, min(n / 1e6 / durata if riga[0] == "o" else n / os.path.getsize(percorso), .99))
                avanzamento(fatto)
            except ValueError:
                pass
    errori = p.stderr.read()
    if p.wait() != 0 or not os.path.exists(tmp) or os.path.getsize(tmp) < 1024:
        try:
            os.remove(tmp)
        except OSError:
            pass
        ultima = errori.strip().splitlines()[-1] if errori.strip() else "errore sconosciuto"
        raise RuntimeError("conversione non riuscita: " + ultima)
    motivo = _copia_non_buona(info, tmp)
    if not motivo and pulizia_visti.identita_file(percorso) != prima:
        motivo = "il file è cambiato durante la conversione"
    if motivo:
        os.remove(tmp)
        raise RuntimeError(f"conversione scartata, l'originale resta com'era: {motivo}")
    with open(tmp, "r+b") as f:   # davvero sul disco prima di togliere l'originale
        os.fsync(f.fileno())
    # l'originale nel Cestino, il nuovo al suo posto (stesso nome: visti e registro non cambiano)
    _sposta_esclusivo(percorso, vecchio_tmp)
    try:
        _sposta_esclusivo(tmp, nuovo)
    except OSError:
        _sposta_esclusivo(vecchio_tmp, percorso)   # il film resta al suo posto, com'era
        os.remove(tmp)
        raise
    if not _togli_originale(vecchio_tmp):
        log("  l'originale è rimasto accanto, con «.originale» in fondo al nome")
    time.sleep(0.2)
    return nuovo
