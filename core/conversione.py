"""Video preparati da MyCinema con FFmpeg.

Il film è diviso in pezzi di pochi secondi elencati subito tutti; FFmpeg li prepara da dove si guarda in avanti e, dopo un
salto lontano, riparte da lì. Se il dispositivo legge il video si copia com'è (niente lavoro, qualità originale) e si
tagliano i pezzi sui fotogrammi chiave, letti dall'indice del file; altrimenti si ricodifica con la scheda video o il processore."""
import io
import itertools
import logging
import math
import os
import re
import shutil
import signal
import struct
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from core import controllo_file

PEZZO = 4.0            # secondi
AVANTI = 45            # pezzi pronti oltre i quali FFmpeg si ferma ad aspettare
AVANTI_BYTE = 1_500_000_000
LIBERI = 2_000_000_000   # sotto questo spazio sul disco non ci si porta avanti: Windows ne ha bisogno, e a disco pieno il video si fermerebbe
INDIETRO = 30          # pezzi già guardati che si tengono, per tornare indietro
GIRO = 600             # pezzi per ogni avvio: Windows limita la lunghezza dei comandi
ATTESA = 45
LENTO = 2.0            # secondi oltre i quali un pezzo che arriva tardi si annota: chi guarda può averlo visto fermarsi
RISERVA = 20           # secondi al massimo in cui il primo pezzo aspetta i successivi (iPhone)
SCARTO = .4            # uguale in ogni pezzo: senza, FFmpeg sposterebbe solo quelli del giro che parte da zero
TIPO = "video/mp2t"
WEB = {"video": ["h264"], "audio": ["aac"], "hdr": False}
NEL_TS = {"h264", "hevc", "mpeg2video"}                      # i video che stanno in un pezzo MPEG-TS
AUDIO_TS = ("eac3", "ac3", "aac")
LENTI = {"smpte2084", "arib-std-b67"}


# Il canale centrale, dove stanno le voci, sopra a tutto; un po' di bassi; poi i momenti forti si avvicinano a quelli piano.
VOCI_CHIARE = (",aformat=channel_layouts=5.1,pan=stereo|FL=.95*FC+.42*FL+.28*BL+.25*LFE|FR=.95*FC+.42*FR+.28*BR+.25*LFE"
               ",acompressor=threshold=-26dB:ratio=3.5:attack=8:release=220:makeup=2.8,alimiter=limit=.93:level=0")


class ErroreConversione(Exception):
    pass


# --------------------------------------------------------------------------- indice dei fotogrammi chiave (Matroska)
def _ebml(f, fine):
    """Gli elementi da qui a [fine]: (id, inizio dei dati, lunghezza o None se non è scritta)."""
    while f.tell() < fine:
        primo = f.read(1)
        if not primo or not primo[0]:
            return
        n = 9 - primo[0].bit_length()
        ident = int.from_bytes(primo + f.read(n - 1), "big")
        primo = f.read(1)
        if not primo or not primo[0]:
            return
        n = 9 - primo[0].bit_length()
        lungo = int.from_bytes(bytes([primo[0] & (0xFF >> n)]) + f.read(n - 1), "big")
        da = f.tell()
        lungo = None if lungo == (1 << 7 * n) - 1 else lungo
        yield ident, da, lungo
        f.seek(da + lungo if lungo is not None else fine)


def _figli(f, da, lungo):
    f.seek(da)
    for ident, d, n in _ebml(f, da + lungo):
        if n is None or n > 64 << 20:
            return
        dopo = f.tell()
        f.seek(d)
        yield ident, d, n, f
        f.seek(max(dopo, d + n))


def _intero(f, n):
    return int.from_bytes(f.read(n), "big")


def fotogrammi_chiave(percorso):
    """I secondi in cui un MKV si può tagliare senza ricodificare; None se l'indice manca o ha buchi troppo grandi."""
    try:
        with open(percorso, "rb") as f:
            grande = os.fstat(f.fileno()).st_size
            segmento = next(((d, n) for i, d, n in _ebml(f, grande) if i == 0x18538067), None)
            if not segmento:
                return None
            base, scala, video, indici = segmento[0], 1_000_000, None, None
            f.seek(base)
            for ident, d, n in _ebml(f, grande):
                if n is None or ident == 0x1F43B675:   # primo blocco di immagini: ciò che serve sta prima, o nell'elenco iniziale
                    break
                if ident == 0x114D9B74:
                    for i, _d, m, g in _figli(f, d, n):
                        if i == 0x4DBB:
                            voce = {k: g.read(q) for k, _x, q, g in _figli(f, _d, m)}
                            if voce.get(0x53AB) == b"\x1c\x53\xbb\x6b" and 0x53AC in voce:
                                indici = base + int.from_bytes(voce[0x53AC], "big")
                elif ident == 0x1549A966:
                    scala = next((_intero(g, m) for i, _d, m, g in _figli(f, d, n) if i == 0x2AD7B1), scala)
                elif ident == 0x1654AE6B:
                    for i, _d, m, g in _figli(f, d, n):
                        if i == 0xAE and video is None:
                            t = {k: _intero(g, q) for k, _x, q, g in _figli(f, _d, m) if k in (0xD7, 0x83)}
                            video = t.get(0xD7) if t.get(0x83) == 1 else None
                elif ident == 0x1C53BB6B:
                    indici = d - 4 if indici is None else indici
                f.seek(d + n)
            if indici is None or video is None:
                return None
            f.seek(indici)
            ident, d, n = next(_ebml(f, grande))
            if ident != 0x1C53BB6B or n is None or n > 64 << 20:
                return None
            tempi = set()
            for i, _d, m, _g in _figli(f, d, n):
                if i != 0xBB:
                    continue
                quando, tracce = None, set()
                for k, dd, q, g in _figli(f, _d, m):
                    if k == 0xB3:
                        quando = _intero(g, q)
                    elif k == 0xB7:
                        tracce |= {_intero(h, z) for y, _y, z, h in _figli(f, dd, q) if y == 0xF7}
                if quando is not None and video in tracce:
                    tempi.add(quando * scala / 1e9)
    except (OSError, ValueError, StopIteration, struct.error):
        return None
    tempi = sorted(tempi)
    if len(tempi) < 2 or tempi[0] > 1 or max(b - a for a, b in zip(tempi, tempi[1:])) > 20:
        return None
    return tempi


def codec_hevc(testa):
    """Il nome completo del video HEVC («hvc1.2.4.L153.B0»), letto dall'inizio di un MP4; vuoto se non c'è."""
    i = testa.find(b"hvcC")
    if i < 0 or len(testa) < i + 17:
        return ""
    profilo, compatibili, vincoli, livello = testa[i + 5], struct.unpack(">I", testa[i + 6:i + 10])[0], testa[i + 10:i + 16].rstrip(b"\0"), testa[i + 16]
    return ".".join(["hvc1", " ABC"[profilo >> 6].strip() + str(profilo & 31), f"{int(f'{compatibili:032b}'[::-1], 2):X}", ("H" if profilo & 32 else "L") + str(livello), *(f"{b:X}" for b in vincoli)])


def tagli(durata, chiave=None, cambi=()):
    """Dove comincia ogni pezzo, più la fine del film. Un pezzo nuovo comincia anche dove cambiano le bande nere ([cambi])."""
    if not chiave:
        # Come con i fotogrammi chiave: un ultimo pezzo di un attimo può non avere nemmeno un fotogramma, e sarebbe vuoto.
        return [n * PEZZO for n in range(max(1, math.ceil(round((durata - .5) / PEZZO, 3))))] + [durata]
    fuori = [0.0]
    # L'indice può saltare qualche fotogramma chiave: allora il cambio sta tutto in un pezzo, tra quello prima e quello dopo.
    cambi = {t for c in cambi for t in (max((k for k in chiave if k <= c + .02), default=None), min((k for k in chiave if k >= c - .02), default=None))}
    for t in chiave:
        if (t - fuori[-1] >= PEZZO - .5 or t in cambi and t > fuori[-1]) and durata - t > .5:
            fuori.append(t)
    return fuori + [durata]


# --------------------------------------------------------------------------- cosa fare di ogni traccia
def scegli_audio(info, richiesto=None):
    """La traccia chiesta, o quella nella lingua del programma."""
    voci = info.get("audio") or []
    if richiesto not in (None, ""):
        voce = next((a for a in voci if str(a["indice"]) == str(richiesto)), None)
        if voce is None:
            raise ErroreConversione("Traccia audio non disponibile")
        return voce
    from core import diretto
    return diretto.scegli_audio(info)


def piano(info, dispositivo=None, audio=None, larghezza=None):
    """Quanto lavoro serve: {"copia_video", "audio", "copia_audio", "larghezza", "hdr", "canali", "codec_audio"}."""
    d = dispositivo or WEB
    v = info.get("video")
    if not v:
        raise ErroreConversione("Il file non contiene un video leggibile")
    hdr = v.get("trasferimento") in LENTI
    copia = (v["codec"] in d["video"] and v["codec"] in (("h264", "hevc") if d.get("apple") else NEL_TS) and not (hdr and not d["hdr"])
             and not (v["codec"] == "h264" and "10" in (v.get("profilo") or ""))
             and not (v.get("dolby_vision") and v.get("dv_profilo") == 5) and not v.get("interlacciato"))
    voce = scegli_audio(info, audio)
    leggibili = [c for c in AUDIO_TS if c in d["audio"]]
    canali = (voce or {}).get("canali") or 2
    copia_audio = bool(voce) and voce["codec"] in leggibili and (dispositivo is not None or canali <= 2)
    # Il browser riceve lo stereo; un impianto collegato alla TV resta 5.1 se il lettore lo sa leggere.
    codec = "aac" if canali <= 2 or not dispositivo else next((c for c in ("eac3", "ac3") if c in leggibili), "aac")
    try:
        schermo = max(1280, int(larghezza))
    except (TypeError, ValueError):
        schermo = 1920
    largo = v.get("larghezza") or 0
    return {"copia_video": copia, "mp4": copia and bool(d.get("apple")) and v["codec"] == "hevc", "continui": bool(d.get("apple")), "audio": voce, "copia_audio": copia_audio, "codec_audio": codec,
            "canali": min(canali, 6) if codec != "aac" or dispositivo else min(canali, 2),
            "hdr": hdr, "interlacciato": bool(v.get("interlacciato")), "larghezza": schermo if largo > schermo else None,
            "altezza_video": v.get("altezza") or 0, "larghezza_video": largo}


# --------------------------------------------------------------------------- bande nere dentro il video
_bande = {}


def momenti(percorso, info, ritmo=None):
    """L'immagine senza bande in venti momenti: [(sinistra, sopra, destra, sotto)], le scene troppo buie no; e se tutti sono riusciti."""
    v = info["video"]
    largo, alto, durata = v["larghezza"], v["altezza"], float(info["durata"]) * 60
    ffmpeg = controllo_file._strumento("ffmpeg")

    def guarda(parte):
        try:
            c = [ffmpeg, "-hide_banner", "-nostdin", "-ss", f"{durata * parte:.2f}", "-i", percorso, "-an", "-sn", "-frames:v", "2",
                 "-vf", "cropdetect=limit=0.094:round=2:reset=0:skip=0", "-f", "null", "-"]
            r = subprocess.run(c, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=40, creationflags=controllo_file.NO_WINDOW)
            return [tuple(map(int, m)) for m in re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", r.stderr)][-1:]
        except (OSError, subprocess.TimeoutExpired):
            return None
    with ThreadPoolExecutor(1 if ritmo is not None else 3) as gruppo:
        giri = list(gruppo.map(guarda, [.04 + .9 * n / 19 for n in range(20)]))
    return [(x, y, x + w, y + h) for voci in giri for w, h, x, y in voci or [] if w >= largo * .5 and h >= alto * .5], None not in giri


def bande(percorso, info):
    """Quanti punti neri ci sono (sinistra, sopra, destra, sotto). Si guardano più momenti e vale l'immagine più grande trovata:
    una scena buia o un film che cambia formato non fanno tagliare immagine vera."""
    v = info.get("video") or {}
    largo, alto, durata = v.get("larghezza") or 0, v.get("altezza") or 0, float(info.get("durata") or 0) * 60
    ffmpeg = controllo_file._strumento("ffmpeg")
    if not (largo and alto and durata and ffmpeg):
        return 0, 0, 0, 0
    st = os.stat(percorso)
    chiave = percorso, st.st_mtime_ns, st.st_size
    if chiave in _bande:
        return _bande[chiave]

    viste, riuscito = momenti(percorso, info)
    esito = 0, 0, 0, 0
    if len(viste) >= 8:   # troppe scene buie: meglio lasciare le bande che tagliare immagine
        x1, y1, x2, y2 = (f(c[n] for c in viste) for n, f in enumerate((min, min, max, max)))
        # Le bande vere sono uguali dalle due parti: se non lo sono vale la più piccola.
        lato, sopra = min(x1, largo - x2) // 2 * 2, min(y1, alto - y2) // 2 * 2
        esito = (lato if lato > largo * .01 else 0, sopra if sopra > alto * .01 else 0) * 2
    if len(_bande) > 300:
        _bande.clear()
    if riuscito:   # non riuscito adesso (disco lento, PC occupato): la prossima volta si riprova
        _bande[chiave] = esito
    return esito


def ritaglio(info, nere, tutto):
    """I punti da nascondere per lato: solo le bande, o anche i bordi finché l'immagine riempie uno schermo 16:9."""
    lato, sopra = nere[0], nere[1]
    if tutto:
        largo, alto = info["video"]["larghezza"] - 2 * lato, info["video"]["altezza"] - 2 * sopra
        if largo / alto > 16 / 9:
            lato += int((largo - alto * 16 / 9) / 4) * 2
        else:
            sopra += int((alto - largo * 9 / 16) / 4) * 2
    return lato, sopra


# --------------------------------------------------------------------------- FFmpeg
_capacita = {}
_capacita_blocco = threading.Lock()   # chi preme Guarda mentre si prova la scheda video aspetta quella prova, non ne comincia un'altra


def _prova(ffmpeg, *argomenti):
    try:
        return subprocess.run([ffmpeg, "-v", "error", "-nostdin", *argomenti], capture_output=True, timeout=20,
                              creationflags=controllo_file.NO_WINDOW).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def capacita(ffmpeg):
    """Codificatori che funzionano davvero su questo PC (non solo presenti in FFmpeg) e filtri per l'HDR; provati una volta."""
    with _capacita_blocco:
        return _capacita_di(ffmpeg)


def _capacita_di(ffmpeg):
    if ffmpeg not in _capacita:
        prova = ("-f", "lavfi", "-i", "color=black:s=640x360:r=24:d=0.2", "-pix_fmt", "yuv420p")
        codificatori = [c for c in ("h264_nvenc", "h264_qsv", "h264_amf", "libx264") if _prova(ffmpeg, *prova, "-c:v", c, "-f", "null", "-")]
        try:
            filtri = subprocess.run([ffmpeg, "-hide_banner", "-filters"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                                    timeout=20, creationflags=controllo_file.NO_WINDOW).stdout
        except (OSError, subprocess.TimeoutExpired):
            filtri = ""
        _capacita[ffmpeg] = {"codificatori": codificatori, "filtri": {f for f in ("zscale", "tonemap", "tonemap_cuda", "scale_cuda") if f" {f} " in filtri}}
        logging.info("conversione: %s", _capacita[ffmpeg])
    return _capacita[ffmpeg]


def modi(p, cap):
    """I modi di preparare questo video, dal migliore; se uno non parte si passa al successivo."""
    if p["copia_video"]:
        return ["copia"] + (["libx264"] if "libx264" in cap["codificatori"] else [])
    cuda = ["cuda"] if "h264_nvenc" in cap["codificatori"] and "scale_cuda" in cap["filtri"] and not p["interlacciato"] \
        and (not p["hdr"] or "tonemap_cuda" in cap["filtri"]) else []
    return cuda + cap["codificatori"]


def _banda(p):
    """Mbit/s massimi per la misura di uscita, o quelli che regge la rete."""
    if p.get("banda"):
        return max(2, int(p["banda"]))
    larghezza = p["larghezza"] or p["larghezza_video"]
    return 40 if larghezza > 2600 else 16 if larghezza > 1400 else 8


def filtri_video(p, modo):
    largo, filtri = p["larghezza"], []
    if modo == "cuda":
        filtri.append(f"scale_cuda={largo or 'iw'}:-2" + ("" if p["hdr"] else ":format=yuv420p"))
        if p["hdr"]:
            filtri.append("tonemap_cuda=format=yuv420p:p=bt709:t=bt709:m=bt709:tonemap=bt2390:peak=100:desat=0")
    else:
        if p["interlacciato"]:
            filtri.append("yadif")
        if largo:
            filtri.append(f"scale={largo}:-2")   # prima si rimpicciolisce: i colori dell'HDR costano per ogni punto
        if p["hdr"] and p.get("colori", True):
            filtri.append("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv")
        filtri.append("format=yuv420p")
    return filtri


def codifica(p, modo):
    """Il codificatore di [modo] con le sue impostazioni."""
    m = _banda(p)
    codificatore = "h264_nvenc" if modo == "cuda" else modo
    return ["-c:v", codificatore, *{"h264_nvenc": ["-preset", "p4", "-rc", "vbr", "-cq", "22", "-forced-idr", "1"], "h264_qsv": ["-preset", "veryfast", "-global_quality", "22", "-forced_idr", "1"],
                                "h264_amf": ["-quality", "speed"], "libx264": ["-preset", "veryfast", "-crf", "21", "-sc_threshold", "0"]}[codificatore],
        *(["-b:v", f"{m // 2}M"] if codificatore == "h264_amf" else []), "-maxrate", f"{m}M", "-bufsize", f"{2 * m}M", "-profile:v", "high",
        "-g", "600", "-force_key_frames", f"expr:gte(t,n_forced*{PEZZO:g})"]


def comando(ffmpeg, percorso, p, modo, da, tempi, primo, cartella, pezzi=None):
    """FFmpeg da [da] secondi: pezzi numerati da [primo], che finiscono ai [tempi]; l'ultimo tempo è la fine del giro."""
    c = [ffmpeg, "-v", "error", "-nostdin", "-y"]
    if modo == "cuda":
        c += ["-hwaccel", "cuda", "-hwaccel_output_format", "cuda"]
    elif modo != "copia":
        c += ["-hwaccel", "auto"]
    if da:
        # Copiando si parte dal fotogramma chiave: FFmpeg cerca un po' prima del punto chiesto e finirebbe su quello precedente.
        c += ["-ss", f"{da + (.2 if modo == 'copia' else 0):.3f}", *(["-noaccurate_seek"] if modo == "copia" else [])]
    incidi = p.get("incidi")
    c += ["-copyts", "-i", percorso, "-map", "0:v:0" if incidi is None else "[pronto]"]
    if p["audio"]:
        c += ["-map", f"0:{p['audio']['indice']}"]
    c += ["-dn", "-map_metadata", "-1", "-map_chapters", "-1"]
    if modo == "copia":
        c += ["-c:v", "copy"]
        if p.get("ritaglio"):
            # Il video resta com'è: cambia solo la nota che dice al lettore quale parte mostrare.
            (lato, sopra), (w, h), (cw, ch) = p["ritaglio"], (p["larghezza_video"], p["altezza_video"]), p["codificata"]
            c += ["-bsf:v", f"{p['codec']}_metadata=crop_left={lato}:crop_right={cw - w + lato}:crop_top={sopra}:crop_bottom={ch - h + sopra}"
                  # Fotogrammi che si appoggiano a quelli del giro prima: da soli non si possono leggere.
                  + (f",noise=drop='lt(pts*tb,{da - .001:.3f})'" if da else "")
                  # Fermandosi qui, FFmpeg metterebbe in fondo anche i primi fotogrammi del giro dopo, e si vedrebbero fuori posto.
                  + (f",noise=drop='st(0,max(ld(0),key*gte(pts*tb,{tempi[-1] - .001:.3f})))'" if p.get("cambia_dopo") else "")]
    else:
        largo, filtri = p["larghezza"], filtri_video(p, modo)
        if incidi is None:
            c += ["-vf", ",".join(filtri)]
        else:
            # I sottotitoli fatti di immagini (Blu-ray, DVD) si disegnano sul video. Allineati in basso: su un film senza
            # bande la loro tela è più alta dell'immagine e le scritte finirebbero fuori.
            if modo == "cuda":
                filtri.append("hwdownload,format=yuv420p")
            c += ["-filter_complex", f"[0:v:0]{','.join(filtri)}[v];[0:{incidi}]scale={largo or p['larghezza_video']}:-2[s];"
                  "[v][s]overlay=x=(W-w)/2:y=H-h:eof_action=pass,format=yuv420p[pronto]"]
        c += codifica(p, modo)
    if p["audio"]:
        # Un giro che ne segue un altro: l'audio già dato dal precedente non si ripete, e non resta un buco.
        dopo = ["-bsf:a", f"noise=drop='lt(pts*tb,{da - .001:.3f})'"] if da else []
        if p["copia_audio"] and modo == "copia":   # ricodificando il video, l'audio copiato comincerebbe prima
            c += ["-c:a", "copy", *dopo]
        else:
            c += ["-c:a", p["codec_audio"], *dopo, "-ac", str(p["canali"]), "-b:a", "192k" if p["canali"] <= 2 else "640k",
                  # Rimette a tempo l'audio che nel file ha piccoli buchi.
                  "-af", ("aresample=async=1:first_pts=0" if not da else f"atrim=start={da:.3f},aresample=async=1") + (VOCI_CHIARE if p.get("voci") else "")]
    # I tempi dei pezzi sono contati dall'inizio del giro.
    fine = [] if len(tempi) < 2 else ["-segment_times", ",".join(f"{t - da:.3f}" for t in tempi[:-1])]
    sottotitoli = []
    for indice in p.get("sottotitoli", ()):   # si leggono insieme al video: cercarli dopo vorrebbe dire rileggere tutto il file
        sottotitoli += ["-map", f"0:{indice}", "-c:s", "webvtt", "-to", f"{tempi[-1]:.3f}", "-flush_packets", "1", "-f", "webvtt",
                        os.path.join(cartella, f"s{indice}_{primo}.vtt")]
    return c + ["-to", f"{tempi[-1]:.3f}", "-avoid_negative_ts", "disabled", "-output_ts_offset", f"{SCARTO:g}", "-max_muxing_queue_size", "4096", "-muxdelay", "0", "-muxpreload", "0",
                "-f", "segment",
                # Senza, ogni pezzo riparte con la numerazione dei pacchetti da zero: per un lettore è come se ne mancassero, e l'iPhone
                # lo faceva sentire a ogni pezzo. Così continuano da un pezzo all'altro; l'inizio leggibile da solo lo dà il fotogramma chiave.
                *(["-individual_header_trailer", "0", "-segment_format_options", "mpegts_flags=+pat_pmt_at_frames"] if p.get("continui") else []), "-segment_format", "mpegts", "-segment_time_delta", "0.03", *(fine or ["-segment_time", "99999"]),
                "-segment_start_number", str(primo), os.path.join(pezzi or cartella, "%d.ts"), *sottotitoli]


def _sospendi(processo, fermo):
    """Il lavoro in anticipo non serve: FFmpeg aspetta senza perdere il punto."""
    if os.name == "nt":
        import ctypes
        dll = ctypes.WinDLL("ntdll")
        (dll.NtSuspendProcess if fermo else dll.NtResumeProcess)(ctypes.c_void_p(int(processo._handle)))
    else:
        processo.send_signal(signal.SIGSTOP if fermo else signal.SIGCONT)


def togli_avanzi(ore=6):
    """I pezzi rimasti se MyCinema o il PC si sono spenti durante un film."""
    try:
        for voce in os.scandir(tempfile.gettempdir()):
            if voce.name.startswith("mycinema-video-") and voce.is_dir(follow_symlinks=False) and time.time() - voce.stat().st_mtime > ore * 3600:
                shutil.rmtree(voce.path, ignore_errors=True)
    except OSError:
        pass


LETTERE_AL_SECONDO = 15   # quanto si legge senza fatica


class PezzoInArrivo:
    """Un pezzo da leggere mentre FFmpeg lo prepara.

    Il lettore dell'iPhone chiude tutto se per 4 secondi non arriva niente: finché il pezzo non c'è gli si mandano
    riempitivi che il formato prevede e che ogni lettore salta (pacchetti nulli in MPEG-TS, scatole «free» in MP4)."""
    RIEMPITIVO = {False: b"\x47\x1f\xff\x10" + b"\xff" * 184, True: b"\0\0\0\x08free"}

    def __init__(self, lavoro, n, sottotitoli=None):
        self.dati, self.errore = None, None
        self.da, self.byte = None, 0   # quando è cominciato il video vero, e quanto ne è partito
        self.riempitivo = self.RIEMPITIVO[lavoro.mp4]
        self.pronto, self.lasciato = threading.Event(), threading.Event()
        # Un pezzo di sottotitoli comincia dalla sua intestazione, sempre uguale; poi, aspettando, note che nessuno mostra.
        self.inizio = b"" if sottotitoli is None else (lavoro.TESTA_VTT).encode()

        def prepara():
            inizio = time.monotonic()
            try:
                if sottotitoli is not None:
                    self.riempitivo = b"NOTE\n\n"
                    self.dati = io.BytesIO(lavoro.testo_del_pezzo(sottotitoli, n)[len(lavoro.TESTA_VTT):].encode())
                else:
                    self.dati = io.BytesIO(lavoro.pezzo_mp4(n, self.lasciato)) if lavoro.mp4 else open(lavoro.pezzo(n, self.lasciato), "rb")
            except (ErroreConversione, OSError, subprocess.TimeoutExpired) as exc:
                self.errore = exc
                if not self.lasciato.is_set():
                    logging.warning("conversione: pezzo %d non arrivato (%s)", n, exc)
            finally:
                self.pronto.set()   # anche per un errore imprevisto: chi legge non resta ad aspettare
            quanto = time.monotonic() - inizio
            if sottotitoli is None and quanto > LENTO:
                logging.info("player: pezzo %d %s dopo %.1f s (%s)", n, "lasciato da chi guardava" if self.lasciato.is_set() else "non arrivato" if self.errore else "pronto", quanto, getattr(lavoro, "modalita", ""))
        threading.Thread(target=prepara, daemon=True, name="pezzo-in-arrivo").start()

    def read(self, quanto):
        if self.inizio:
            primo, self.inizio = self.inizio, b""
            return primo
        if not self.pronto.wait(1):
            return self.riempitivo
        blocco = self.dati.read(quanto) if self.dati else b""
        self.da = self.da or time.monotonic()
        self.byte += len(blocco)
        return blocco

    def velocita(self):
        """(byte, secondi) del solo video, senza l'attesa: quanto regge la rete di chi guarda. Vale anche per un pezzo lasciato a metà."""
        return self.byte, time.monotonic() - self.da if self.da else 0

    def close(self):
        self.lasciato.set()
        if self.pronto.is_set() and self.dati:
            self.dati.close()


class Conversione:
    """Un film aperto da un dispositivo."""
    TESTA_VTT = f"WEBVTT\nX-TIMESTAMP-MAP=MPEGTS:{int(SCARTO * 90000)},LOCAL:00:00:00.000\n\n"

    def __init__(self, percorso, info, dispositivo=None, audio=None, larghezza=None, taglio=None, incidi=None, voci=False, banda=None):
        self.ffmpeg = controllo_file._strumento("ffmpeg")
        if not self.ffmpeg:
            raise ErroreConversione("FFmpeg non trovato")
        self.percorso, self.info = percorso, info
        self.durata = float(info.get("durata") or 0) * 60
        if self.durata <= 0:
            raise ErroreConversione("Durata del video sconosciuta")
        self.piano = piano(info, dispositivo, audio, larghezza)
        if voci and self.piano["audio"]:   # per le casse della TV: due canali, voci in primo piano; il video non cambia
            self.piano.update(voci=True, copia_audio=False, codec_audio="aac", canali=2)
        if banda and not taglio:   # la rete non regge il file com'è: si rifà più leggero, e più piccolo quando i punti in più si vedrebbero sgranati
            largo = 1920 if banda >= 8 else 1280 if banda >= 3.5 else 854
            self.piano.update(copia_video=False, banda=banda, larghezza=min(self.piano["larghezza"] or largo, largo) if (self.piano["larghezza_video"] or 0) > largo else self.piano["larghezza"])
        if incidi not in (None, ""):
            voce = next((s for s in info.get("sottotitoli") or [] if str(s["indice"]) == str(incidi) and s["codec"] in controllo_file.SUB_GRAFICI), None)
            if voce is None or taglio:
                raise ErroreConversione("Sottotitoli non disponibili")
            self.piano.update(incidi=voce["indice"], copia_video=False)
        chiave = fotogrammi_chiave(percorso) if self.piano["copia_video"] else None
        if self.piano["copia_video"] and not chiave:
            self.piano["copia_video"] = False   # senza un indice i pezzi non combacerebbero
        v = info["video"]
        self.misure, self.tratti = (v.get("larghezza") or 0, v.get("altezza") or 0), []
        if taglio:
            codificata = v.get("codificata") or (0, 0)
            if v["codec"] == "h264":   # FFmpeg qui dà le misure già tagliate: nel video sono sempre multiple di 16
                codificata = tuple(-(-(m or 0) // 16) * 16 for m in self.misure)
            if not self.piano["copia_video"] or v["codec"] not in ("h264", "hevc") or not all(codificata):
                raise ErroreConversione("Formato non disponibile per questo video")
            from core import proporzioni
            tratti = proporzioni.noti(percorso) or [[0.0, *bande(percorso, info)[:2]]]
            if self.piano["mp4"]:   # qui le misure stanno nell'inizio comune a tutti i pezzi: non possono cambiare
                tratti = [[0.0, min(t[1] for t in tratti), min(t[2] for t in tratti)]]
            self.tratti = tratti
            self.piano.update(codificata=codificata, codec=v["codec"])
        self.piano["sottotitoli"] = [s["indice"] for s in info.get("sottotitoli") or [] if s["codec"] not in controllo_file.SUB_GRAFICI][:30]
        cap = capacita(self.ffmpeg)
        self.piano["colori"] = {"zscale", "tonemap"} <= cap["filtri"]
        self.modi = modi(self.piano, cap)
        if not self.modi:
            raise ErroreConversione("FFmpeg non sa preparare questo video")
        self.tagli = tagli(self.durata, chiave, [t[0] for t in self.tratti[1:]])
        self.ritagli = []
        if self.tratti:
            fine = [t[0] for t in self.tratti[1:]] + [self.durata + 1]
            for da, a in zip(self.tagli, self.tagli[1:]):   # le bande che ci sono per tutto il pezzo: mai tagliare un'immagine vera
                nere = [t[1:] for t, dopo in zip(self.tratti, fine) if t[0] < a - .02 and dopo > da + .02]
                self.ritagli.append(ritaglio(info, (min(x[0] for x in nere), min(x[1] for x in nere)), taglio == "riempi"))
            self.piano["ritaglio"] = self.ritagli[0]
            self.misure = self._misure(self.ritagli[0])
        self.mp4 = bool(self.piano["mp4"] and self.piano["copia_video"])   # l'iPhone apre l'HEVC solo in pezzi MP4
        self.testa, self.partenza = None, 0
        from core import impostazioni, scarto_sottotitoli
        self.scarto_sub = scarto_sottotitoli.di(percorso)
        self.extra = float(impostazioni.del_dispositivo().get("sottotitoli_extra", 1) or 0)   # di chi sta guardando
        self.impaziente = bool((dispositivo or {}).get("apple"))
        self.dato = None                   # l'ultimo pezzo consegnato all'iPhone
        togli_avanzi()
        self.cartella = tempfile.mkdtemp(prefix="mycinema-video-")
        # Ogni giro di FFmpeg scrive in una cartella sua: su Windows un pezzo vecchio può non cancellarsi subito (l'antivirus lo
        # tiene aperto) e sembrerebbe quello nuovo, già finito. [salvi]: i pezzi interi dei giri passati.
        self.giro, self.pezzi_giro, self.salvi = 0, self.cartella, {}
        self.blocco = threading.RLock()
        self.processo = None
        self.primo = self.ultimo = 0       # pezzi del giro in corso
        self.chiesto = 0
        self.turni, self.attese, self.servito = itertools.count(1), set(), 0   # chi aspetta un pezzo, in ordine di arrivo
        self.fermo = self.chiusa = False
        self.registro = None

    def _misure(self, tolti):
        v = self.info["video"]
        return (v.get("larghezza") or 0) - 2 * tolti[0], (v.get("altezza") or 0) - 2 * tolti[1]

    def misure_nel_tempo(self):
        """[[da, larghezza, altezza]] se l'immagine cambia misure strada facendo; [] altrimenti."""
        fuori = [[t, *self._misure(r)] for n, (t, r) in enumerate(zip(self.tagli, self.ritagli)) if not n or r != self.ritagli[n - 1]]
        return fuori if len(fuori) > 1 else []

    @property
    def pezzi(self):
        return len(self.tagli) - 1

    @property
    def modalita(self):
        return self.modi[0]

    def elenco(self, indirizzo, testa=""):
        """La lista HLS del film intero; [indirizzo](n) dà quello del pezzo, [testa] quello dell'inizio comune dei pezzi MP4."""
        durate = [b - a for a, b in zip(self.tagli, self.tagli[1:])]
        righe = ["#EXTM3U", f"#EXT-X-VERSION:{7 if testa else 3}", f"#EXT-X-TARGETDURATION:{math.ceil(max(durate))}", "#EXT-X-MEDIA-SEQUENCE:0", "#EXT-X-PLAYLIST-TYPE:VOD"]
        if testa:
            righe.append("#EXT-X-INDEPENDENT-SEGMENTS")   # ogni pezzo comincia da un fotogramma intero
            righe.append(f'#EXT-X-MAP:URI="{testa}"')
        for n, d in enumerate(durate):
            righe += [f"#EXTINF:{d:.3f},", indirizzo(n)]
        return "\n".join([*righe, "#EXT-X-ENDLIST", ""])

    def _file(self, n):
        if self.giro and self.primo <= n <= self.ultimo:
            return os.path.join(self.pezzi_giro, f"{n}.ts")
        return self.salvi.get(n) or os.path.join(self.cartella, f"{n}.ts")   # il secondo non esiste mai

    def _finito(self, n):
        """Un pezzo è intero quando FFmpeg è passato al successivo, o ha finito bene."""
        if not os.path.exists(self._file(n)):
            return False
        if self.processo and self.primo <= n <= self.ultimo:
            return os.path.exists(self._file(n + 1)) and n < self.ultimo or self.processo.poll() == 0
        return True

    def _avvia(self, n):
        self._ferma()
        for vecchio in [k for k in self.salvi if k >= n]:   # li rifà questo giro
            self._togli(vecchio)
        self.giro += 1
        self.primo, self.ultimo = n, min(n + GIRO, self.pezzi) - 1
        if self.ritagli:   # FFmpeg scrive un ritaglio solo: dove cambia finisce il giro
            self.piano["ritaglio"] = self.ritagli[n]
            self.ultimo = next((k - 1 for k in range(n + 1, self.ultimo + 1) if self.ritagli[k] != self.ritagli[n]), self.ultimo)
            self.piano["cambia_dopo"] = self.ultimo + 1 < self.pezzi
        self.pezzi_giro = os.path.join(self.cartella, f"g{self.giro}")
        os.makedirs(self.pezzi_giro)
        c = comando(self.ffmpeg, self.percorso, self.piano, self.modi[0], self.tagli[n], self.tagli[n + 1:self.ultimo + 2], n, self.cartella, self.pezzi_giro)
        self.registro = tempfile.TemporaryFile()
        self.processo = subprocess.Popen(c, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=self.registro,
                                         creationflags=controllo_file.NO_WINDOW | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))
        self.fermo = False

    def _ferma(self):
        p, self.processo = self.processo, None
        if not p:
            return
        intero = p.poll() == 0
        if p.poll() is None:
            if self.fermo:
                _sospendi(p, False)
            p.kill()
            p.wait(10)
        scritti = {n: self._file(n) for n in range(self.primo, self.ultimo + 1) if os.path.exists(self._file(n))}
        if scritti and not intero:
            ultimo = max(scritti)   # stava scrivendo questo: è a metà
            self._togli(ultimo)
            del scritti[ultimo]
        self.salvi.update(scritti)
        self.registro.close()

    def _togli(self, n):
        file = self._file(n)
        self.salvi.pop(n, None)
        try:
            os.remove(file)
        except OSError:
            pass

    def _regola(self):
        """Ferma FFmpeg quando è molto avanti, lo fa ripartire quando serve; cancella ciò che è già stato visto."""
        # A full disk stops FFmpeg halfway: with little room those already seen go at once, and only the next ones are prepared.
        stretto = self._liberi() < LIBERI
        for n in range(max(0, self.chiesto - INDIETRO - 200), self.chiesto - (2 if stretto else INDIETRO)):
            self._togli(n)
        if not self.processo or self.processo.poll() is not None:
            return
        pronti = byte = 0
        for n in range(max(self.chiesto, self.primo), self.ultimo + 1):
            try:
                byte += os.path.getsize(self._file(n))
            except OSError:
                break
            pronti += 1
        troppo = pronti >= (5 if stretto else AVANTI) or byte >= AVANTI_BYTE
        if troppo != self.fermo and (troppo or stretto or pronti < AVANTI // 2 or byte < AVANTI_BYTE // 2):
            _sospendi(self.processo, troppo)
            self.fermo = troppo

    def _liberi(self):
        try:
            return shutil.disk_usage(self.cartella).free
        except (OSError, AttributeError):
            return LIBERI   # not known: as always

    def pezzo(self, n, lasciato=None):
        """Il percorso del pezzo, appena è pronto; [lasciato] si accende quando chi lo voleva se n'è andato."""
        file = self._pezzo(n, lasciato)
        if self.impaziente and lasciato is not None:
            self._riserva(n, lasciato)
        return file

    def _riserva(self, n, lasciato):
        """Il lettore dell'iPhone aspetta con calma il primo pezzo, ma se uno dei successivi ci mette più di quanto dura scarta il
        video e resta fermo per sempre (CoreMedia -12880). All'inizio e dopo un salto il primo si consegna con i prossimi già pronti."""
        with self.blocco:
            segue, self.dato = self.dato is not None and n == self.dato + 1, n
        fine = time.monotonic() + (0 if segue else RISERVA)
        ultimo = min(n + (1 if self.mp4 else 2), self.pezzi - 1)
        while time.monotonic() < fine and not lasciato.wait(.04):
            with self.blocco:
                mancano = [k for k in range(n + 1, ultimo + 1) if not self._finito(k)]
                # Non li sta preparando nessuno: aspettare non serve.
                if self.chiusa or not mancano or not self.processo or self.processo.poll() is not None or not self.primo <= mancano[0] <= self.ultimo:
                    return

    def _pezzo(self, n, lasciato=None):
        """Il pezzo, quando FFmpeg l'ha finito.

        Dopo un salto il lettore può aver lasciato in sospeso il pezzo di prima: se anche quello spostasse FFmpeg, i due se lo
        ruberebbero di continuo e non arriverebbe nessuno. Lo sposta solo l'ultimo arrivato; gli altri dopo un po' che è servito."""
        if not 0 <= n < self.pezzi:
            raise ErroreConversione("Pezzo inesistente")
        scadenza = time.monotonic() + ATTESA
        with self.blocco:
            turno, saltato = next(self.turni), False
            self.attese.add(turno)
        try:
            while True:
                with self.blocco:
                    if self.chiusa or lasciato and lasciato.is_set():
                        raise ErroreConversione("Video chiuso")
                    saltato = saltato or turno < max(self.attese)
                    comanda = turno == max(self.attese) and not (saltato and time.monotonic() < self.servito + 2)
                    if comanda:
                        self.chiesto = n
                    if self._finito(n):
                        self._regola()
                        if comanda:
                            self.servito = time.monotonic()
                        return self._file(n)
                    vivo = self.processo and self.processo.poll()
                    if self.processo and vivo not in (None, 0) and n >= self.primo:
                        self._fallito()
                        self._avvia(n)
                    elif not self.processo or vivo == 0 or not self.primo <= n <= self._arrivato() + 6:
                        if comanda:
                            self._avvia(n)
                    else:
                        self._regola()
                if time.monotonic() > scadenza:
                    raise ErroreConversione("Il video non è pronto in tempo")
                time.sleep(.04)
        finally:
            with self.blocco:
                self.attese.discard(turno)

    def pezzo_mp4(self, n, lasciato=None):
        """Lo stesso pezzo in un altro contenitore, senza toccare video e audio. None: solo l'inizio comune a tutti.

        Ogni pezzo nasce da solo, quindi porta i suoi tempi assoluti (frag_discont)."""
        if n is None and self.testa:
            return self.testa
        pronto = self.pezzo(self.partenza if n is None else n, lasciato)
        if not self.mp4:   # la copia non è riuscita prima di cominciare: da qui in poi i pezzi sono quelli di tutti
            return b""
        aac = bool(self.piano["audio"]) and (self.piano["audio"]["codec"] if self.piano["copia_audio"] else self.piano["codec_audio"]) == "aac"
        r = subprocess.run([self.ffmpeg, "-v", "error", "-nostdin", "-copyts", "-i", pronto, "-map", "0", "-c", "copy", "-tag:v", "hvc1",
                            *(["-bsf:a", "aac_adtstoasc"] if aac else []),   # nei pezzi l'AAC porta un'intestazione che qui non è ammessa
                            # Un blocco solo per pezzo: divisi a ogni fotogramma chiave, l'audio si spezzava allo stesso passo dei singhiozzi sentiti sull'iPhone.
                            "-movflags", "+frag_custom+empty_moov+default_base_moof+frag_discont+delay_moov+skip_sidx+skip_trailer", "-use_editlist", "0", "-avoid_negative_ts", "disabled", "-f", "mp4", "pipe:1"],
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=ATTESA, creationflags=controllo_file.NO_WINDOW)
        dati, i = r.stdout, 0
        while i + 8 <= len(dati) and dati[i + 4:i + 8] != b"moof":
            i += max(8, struct.unpack(">I", dati[i:i + 4])[0])
        if r.returncode or i + 8 > len(dati):
            raise ErroreConversione("Pezzo non riuscito")
        self.testa = self.testa or dati[:i]
        return self.testa if n is None else dati[i:]

    def _arrivato(self):
        n = self.primo
        while n < self.ultimo and os.path.exists(self._file(n + 1)):
            n += 1
        return n

    def _fallito(self):
        self.registro.seek(0)
        errore = self.registro.read()[-600:].decode("utf-8", "replace").strip()
        logging.warning("conversione %s non riuscita: %s", self.modi[0], errore)
        if "No space left" in errore or self._liberi() < 50_000_000:   # another encoder would stop in the same way
            raise ErroreConversione("Il disco del PC è pieno: libera un po' di spazio e riprova")
        if len(self.modi) < 2:
            raise ErroreConversione("FFmpeg non riesce a preparare questo video")
        # Un lettore che ha già l'inizio in HEVC non può passare a pezzi di un altro formato: riapre il video, convertito.
        if self.modi[0] == "copia" and (self.piano.get("ritaglio") or self.mp4 and self.testa):
            raise ErroreConversione("Formato non disponibile per questo video")
        if self.modi[0] == "copia":
            # I pezzi ricodificati non si mescolano a quelli copiati: stesse durate, si riparte da questo.
            self.piano["copia_video"] = self.mp4 = False
        self.modi = self.modi[1:]

    def elenco_completo(self, indirizzo):
        """Per i lettori che sanno usare i sottotitoli dentro HLS: video e tracce di testo insieme."""
        def pulito(testo):
            return re.sub(r'["\r\n]', "", str(testo or ""))
        righe = ["#EXTM3U", "#EXT-X-VERSION:3"]
        for s in self.info.get("sottotitoli") or []:
            if s["indice"] in self.piano["sottotitoli"]:
                nome = pulito(s.get("titolo") or s.get("lingua") or f"Traccia {s['indice']}") + (" · Forzati" if s.get("forzati") else "")
                lingua = f',LANGUAGE="{pulito(s["lingua"])}"' if s.get("lingua") else ""
                righe.append(f'#EXT-X-MEDIA:TYPE=SUBTITLES,GROUP-ID="s",NAME="{s["indice"]}: {nome}"{lingua},DEFAULT=NO,AUTOSELECT=NO,FORCED=NO,URI="{indirizzo("t%d" % s["indice"])}"')
        gruppo = ',SUBTITLES="s"' if len(righe) > 2 else ""
        gamma = f",VIDEO-RANGE={'PQ' if self.info['video'].get('trasferimento') == 'smpte2084' else 'HLG'}" if self.mp4 and self.piano["hdr"] else ""
        codec = codec_hevc(self.testa or b"") if self.mp4 else ""
        if codec:   # chi deve mostrare un HDR vuole sapere prima che cos'è: senza, l'iPhone chiudeva il video appena aperto
            suono = self.piano["audio"] and {"aac": "mp4a.40.2", "ac3": "ac-3", "eac3": "ec-3", "mp3": "mp4a.40.34", "alac": "alac"}.get(self.piano["audio"]["codec"] if self.piano["copia_audio"] else self.piano["codec_audio"])
            if suono or not self.piano["audio"]:
                gamma += f',CODECS="{",".join(x for x in (codec, suono) if x)}"' + (f",RESOLUTION={self.misure[0]}x{self.misure[1]}" if all(self.misure) else "")
        return "\n".join([*righe, f"#EXT-X-STREAM-INF:BANDWIDTH=40000000{gruppo}{gamma}", indirizzo(None), ""])

    def testo_del_pezzo(self, indice, n):
        """Le battute di un pezzo, quando il video è arrivato fin lì. Non sposta mai FFmpeg: decide solo chi chiede il video."""
        fine = time.monotonic() + ATTESA
        while not self.chiusa and time.monotonic() < fine:
            with self.blocco:
                if self._finito(n):
                    break
            time.sleep(.1)
        da, a = self.tagli[n], self.tagli[n + 1]
        def secondi(t):
            return sum(float(x) * 60 ** i for i, x in enumerate(reversed(t.split(":"))))
        # L'iPhone mostra da sé questi testi: lo scarto scelto per il file si applica qui. Gli altri lettori lo fanno per conto loro.
        scarto = self.scarto_sub if self.impaziente else 0
        if scarto < 0:   # servono anche le battute dei secondi dopo: di solito FFmpeg è già più avanti
            for _ in range(20):
                with self.blocco:
                    if self.chiusa or n + 1 >= self.pezzi or self._finito(n + 1):
                        break
                time.sleep(.1)
        blocchi = self.sottotitoli(indice, scarto).split("\n\n")[1:] if not self.chiusa else []
        buoni = [b for b in blocchi if "-->" in b and secondi(b.split(" ")[0]) < a and secondi(b.split("--> ")[1].split()[0]) > da]
        return self.TESTA_VTT + "\n\n".join(buoni) + "\n"

    @staticmethod
    def _con_calma(battute, extra=None):
        """[(da, a, testo)] → le stesse, a schermo più a lungo (scelta nelle impostazioni) ma mai sopra la battuta dopo.

        L'ultima letta resta com'è: non si sa ancora quando arriva la prossima."""
        if extra is None:
            from core import impostazioni
            extra = float(impostazioni.del_dispositivo().get("sottotitoli_extra", 1) or 0)
        if not extra:
            return battute
        fuori = []
        for n, (da, a, testo) in enumerate(battute):
            if n + 1 < len(battute):
                lettura = da + len(re.sub(r"<[^>]+>", "", testo)) / LETTERE_AL_SECONDO
                a = max(a, min(max(a + extra, lettura), a + 4, battute[n + 1][0] - .05))
            fuori.append((da, a, testo))
        return fuori

    def sottotitoli(self, indice, scarto=0):
        """Le battute lette finora di una traccia: arrivano insieme al video, chi le mostra le richiede ogni tanto."""
        from core import cartelli
        battute = {}
        for nome in os.listdir(self.cartella):
            if re.fullmatch(rf"s{int(indice)}_\d+\.vtt", nome):
                with open(os.path.join(self.cartella, nome), encoding="utf-8", errors="replace") as f:
                    for blocco in f.read().split("\n\n"):
                        if "-->" in blocco:
                            quando, _, testo = blocco.strip("\n").partition("\n")
                            if testo.strip():
                                battute[quando] = testo.strip()
        def secondi(t):
            return sum(float(x) * 60 ** i for i, x in enumerate(reversed(t.split(":"))))
        def scritto(s):
            return f"{int(s // 3600):02d}:{int(s // 60 % 60):02d}:{s % 60:06.3f}"
        ordine = sorted((secondi(q.split(" ")[0]), secondi(q.split("--> ")[1].split()[0]), t) for q, t in battute.items())
        return "WEBVTT\n\n" + "".join(f"{scritto(max(0, da + scarto))} --> {scritto(a + scarto)}\n{t}\n\n" for da, a, t in cartelli.allunga(self._con_calma(ordine, self.extra), cartelli.noti(self.percorso, indice)) if a + scarto > 0)

    def scorta(self):
        """In words, for the log: how far the PC is ahead of who watches. It tells a PC that is late from a network that is."""
        with self.blocco:
            pronti = next((k for k in range(self.pezzi - self.chiesto) if not self._finito(self.chiesto + k)), self.pezzi - self.chiesto)
            return f"{self.modalita}: chiesto il pezzo {self.chiesto} di {self.pezzi}, {pronti} pronti da lì, FFmpeg {'in attesa' if self.fermo else 'al lavoro' if self.processo and self.processo.poll() is None else 'fermo'}"

    def in_lavoro(self):
        with self.blocco:
            return bool(self.processo) and self.processo.poll() is None and not self.fermo

    def chiudi(self):
        with self.blocco:
            self.chiusa = True
            self._ferma()
        for _ in range(20):   # Windows tiene occupato per un attimo il pezzo che FFmpeg stava scrivendo
            shutil.rmtree(self.cartella, ignore_errors=True)
            if not os.path.exists(self.cartella):
                return
            time.sleep(.1)
        logging.warning("conversione: cartella temporanea non tolta, ci riprovo più tardi")
