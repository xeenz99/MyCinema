"""Migliora qualità: porta i video in 720p (o meno) a 1080p con l'intelligenza artificiale (Real-ESRGAN).

Come funziona, un pezzo da 1 minuto alla volta (così si può fermare e riprendere senza perdere il lavoro):
  1. ffmpeg estrae i fotogrammi del pezzo;
  2. Real-ESRGAN (sulla scheda video, gratuito) li ingrandisce 2 volte ricostruendo i dettagli;
  3. ffmpeg li riporta a 1080p e li comprime in HEVC con la scheda NVIDIA.
Alla fine i pezzi si uniscono, si rimettono audio, sottotitoli e capitoli dell'originale, e il file nuovo prende il
posto del vecchio con lo stesso nome (Jellyfin, visti e registro non cambiano). L'originale va nel Cestino.

Lavora solo quando può (di notte, oppure quando non usi il PC) e mai mentre stai guardando qualcosa.
"""
import hashlib
import json
import logging
import os
import shutil
import subprocess
import threading
import time
import urllib.request
import zipfile

from core import android, attivita, controllo_file

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
URL_STRUMENTO = ("https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/"
                 "realesrgan-ncnn-vulkan-20220424-windows.zip")
MODELLO = "realesr-animevideov3"   # il modello «video» di Real-ESRGAN: veloce, pensato per i video
ALTEZZA_MAX = 720                  # migliora i video fino a 720p...
ALTEZZA_FINALE = 1080              # ...e li porta a 1080p
PEZZO_S = 60                       # un minuto alla volta
NOTTE = (1, 8)                     # «di notte»: dall'1 alle 8
FPS_STIMATI = 12                   # fotogrammi al secondo che una RTX 2070 riesce a migliorare (stima)


# --------------------------------------------------------------------------- cartelle e stato
def _cartella(*parti):
    p = os.path.join(android.cartella_dati(), *parti)
    os.makedirs(p, exist_ok=True)
    return p


def _file_stato():
    return os.path.join(android.cartella_dati(), "migliora.json")


_blocco = threading.RLock()


def stato():
    with _blocco:
        try:
            with open(_file_stato(), encoding="utf-8") as f:
                s = json.load(f)
        except (OSError, ValueError):
            s = {}
        s.setdefault("coda", [])
        s.setdefault("fatti", {})
        s.setdefault("errori", {})
        s.setdefault("in_corso", None)
        s.setdefault("quando", "notte")      # notte / inattivo / sempre
        return s


def salva(s):
    with _blocco:
        tmp = _file_stato() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(s, f, indent=1, ensure_ascii=False)
        os.replace(tmp, _file_stato())


def metti_in_coda(percorsi):
    s = stato()
    for p in percorsi:
        if p not in s["coda"] and p not in s["fatti"]:
            s["coda"].append(p)
        s["errori"].pop(p, None)
    salva(s)


def togli_dalla_coda(p):
    s = stato()
    if p in s["coda"]:
        s["coda"].remove(p)
    in_lavorazione = (s.get("in_corso") or {}).get("percorso") == p
    if in_lavorazione:
        s["in_corso"] = None
    salva(s)
    if in_lavorazione:
        _ferma_file.set()
        interrompi()
    # il lavoro fatto resta nei temporanei: se lo rimetti in coda riparte da lì; lo togli tu con «Pulisci temporanei»


def stop(p):
    """Stop sul file in lavorazione: lo toglie dalla coda. Il lavoro fatto resta nei temporanei (rimettendolo in
    coda riparte da lì); l'originale resta intatto."""
    togli_dalla_coda(p)


def _dimensione(cartella):
    tot = 0
    for r, _, ns in os.walk(cartella):
        for n in ns:
            try:
                tot += os.path.getsize(os.path.join(r, n))
            except OSError:
                pass
    return tot


def temporanei():
    """(byte, cartelle) del lavoro rimasto senza padrone: file tolti dalla coda o spariti dalla libreria,
    più la prova dei 20 secondi. Il lavoro dei file ancora in coda non si tocca (serve per riprendere)."""
    s = stato()
    tenere = {os.path.basename(_cartella_lavoro_se_c_e(p)) for p in s["coda"]}
    base = os.path.join(android.cartella_dati(), "migliora_lavoro")
    cartelle = []
    if os.path.isdir(base):
        cartelle = [os.path.join(base, n) for n in os.listdir(base) if n not in tenere]
    prova = os.path.join(android.cartella_dati(), "migliora_anteprima")
    if os.path.isdir(prova):
        cartelle.append(prova)
    return sum(_dimensione(c) for c in cartelle), cartelle


def pulisci_temporanei():
    """Cancella i temporanei senza padrone. Restituisce i byte liberati."""
    byte, cartelle = temporanei()
    for c in cartelle:
        shutil.rmtree(c, ignore_errors=True)
    return byte


def lavori_salvati():
    """Il lavoro salvato di ogni file: [{"percorso", "cartella", "fatti", "totale", "pct", "byte", "in_coda"}].
    I file la cui cartella non ha ancora la firma (versioni vecchie) compaiono con il nome sconosciuto."""
    s = stato()
    base = os.path.join(android.cartella_dati(), "migliora_lavoro")
    out = []
    if not os.path.isdir(base):
        return out
    for n in sorted(os.listdir(base)):
        cart = os.path.join(base, n)
        try:
            with open(os.path.join(cart, "fonte.json"), encoding="utf-8") as f:
                firma = json.load(f)
        except (OSError, ValueError):
            firma = {}
        pezzi = os.path.join(cart, "pezzi")
        fatti = len([x for x in os.listdir(pezzi) if x.endswith(".mkv") and ".tmp" not in x]) \
            if os.path.isdir(pezzi) else 0
        totale = firma.get("totale") or 0
        p = firma.get("percorso")
        out.append({"percorso": p, "cartella": cart, "fatti": fatti, "totale": totale,
                    "pct": (fatti / totale) if totale else None, "byte": _dimensione(cart),
                    "in_coda": bool(p and p in s["coda"])})
    return out


def percentuale(percorso):
    """Quanto è già migliorato questo file (0-1), o None se non c'è lavoro salvato."""
    cart = _cartella_lavoro_se_c_e(percorso)
    for v in lavori_salvati():
        if v["cartella"] == cart:
            return v["pct"]
    return None


def pulisci_lavoro(cartella):
    """Toglie il lavoro salvato di UN file (la sua cartella dei temporanei). Restituisce i byte liberati."""
    base = os.path.realpath(os.path.join(android.cartella_dati(), "migliora_lavoro"))
    cartella = os.path.realpath(cartella)
    if os.path.dirname(cartella) != base:   # solo dentro la cartella dei temporanei
        return 0
    byte = _dimensione(cartella)
    shutil.rmtree(cartella, ignore_errors=True)
    return byte


def sposta(p, verso):
    """Cambia l'ordine della coda: verso = "su", "giu" o "primo". Se diventa primo un altro file, quello in
    lavorazione si ferma (il suo lavoro resta) e parte subito quello nuovo."""
    s = stato()
    c = s["coda"]
    if p not in c:
        return
    i = c.index(p)
    j = {"su": i - 1, "giu": i + 1, "primo": 0}.get(verso, i)
    j = max(0, min(len(c) - 1, j))
    c.insert(j, c.pop(i))
    salva(s)


def in_pausa():
    return bool(stato().get("in_pausa"))


def pausa(si=True):
    """Pausa a mano (resta finché non premi Riprendi). Il pezzo a metà si rifà alla ripresa."""
    s = stato()
    s["in_pausa"] = bool(si)
    salva(s)
    if si:
        interrompi()


def imposta_quando(valore):
    s = stato()
    s["quando"] = valore
    salva(s)


# --------------------------------------------------------------------------- Real-ESRGAN
def strumento():
    base = os.path.join(android.cartella_dati(), "realesrgan")
    for radice, _, nomi in os.walk(base):
        for n in nomi:
            if n.lower() in ("realesrgan-ncnn-vulkan.exe", "realesrgan-ncnn-vulkan"):
                return os.path.join(radice, n)
    return None


def scarica_strumento(log=print):
    """Scarica Real-ESRGAN (circa 45 MB, una volta sola)."""
    if strumento():
        return strumento()
    base = _cartella("realesrgan")
    zp = os.path.join(base, "realesrgan.zip")
    log("Scarico Real-ESRGAN (una volta sola, circa 45 MB)…")
    req = urllib.request.Request(URL_STRUMENTO, headers={"User-Agent": "MyCinema"})
    with urllib.request.urlopen(req, timeout=120) as r, open(zp, "wb") as f:
        shutil.copyfileobj(r, f, 1024 * 1024)
    with zipfile.ZipFile(zp) as z:
        z.extractall(base)
    os.remove(zp)
    if not strumento():
        raise RuntimeError("Real-ESRGAN scaricato ma non trovo il programma dentro")
    return strumento()


# --------------------------------------------------------------------------- quali video
def info_video(percorso):
    """{"larghezza", "altezza", "fps", "fps_testo", "durata_s", "fotogrammi"} del primo video del file."""
    ffprobe = controllo_file._strumento("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe non trovato: installa Jellyfin dalla pagina TV e streaming")
    r = subprocess.run([ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,r_frame_rate,avg_frame_rate,nb_frames:format=duration",
                        "-print_format", "json", percorso], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=60, creationflags=NO_WINDOW)
    d = json.loads(r.stdout or "{}")
    st = (d.get("streams") or [{}])[0]
    testo = st.get("avg_frame_rate") if st.get("avg_frame_rate") not in (None, "0/0") else st.get("r_frame_rate")
    try:
        a, b = (testo or "25/1").split("/")
        fps = float(a) / float(b or 1)
    except (ValueError, ZeroDivisionError):
        testo, fps = "25/1", 25.0
    durata = float((d.get("format") or {}).get("duration") or 0)
    return {"larghezza": st.get("width") or 0, "altezza": st.get("height") or 0, "fps": fps, "fps_testo": testo,
            "durata_s": durata, "fotogrammi": int(durata * fps)}


def stima_ore(durata_min, fps_video=25):
    """Quanto ci vorrà, più o meno (dipende molto dalla scheda video)."""
    return (durata_min or 0) * 60 * fps_video / FPS_STIMATI / 3600


def candidati(cartella, avanzamento=None):
    """I video della libreria in 720p o meno, non ancora migliorati. Usa i dati del Controllo file (cache)."""
    s = stato()
    out = []
    for r in controllo_file.controlla_cartella(cartella, avanzamento):
        v = (r.get("info") or {}).get("video") or {}
        alt, lar = v.get("altezza") or 0, v.get("larghezza") or 0
        if not alt or alt > ALTEZZA_MAX or lar > 1280 or alt < 200:
            continue
        p = r["percorso"]
        out.append({"percorso": p, "rel": r["rel"], "larghezza": lar, "altezza": alt,
                    "durata": (r["info"].get("durata") or 0), "in_coda": p in s["coda"],
                    "fatto": p in s["fatti"], "errore": s["errori"].get(p)})
    return out


# --------------------------------------------------------------------------- il lavoro
_ferma_file = threading.Event()   # togli dalla coda il file in lavorazione


class Interrotto(Exception):
    """Il lavoro è stato fermato apposta (stai guardando, pausa o stop): non è un errore."""


_processo = None                   # il programma esterno che sta lavorando adesso (ffmpeg o Real-ESRGAN)
_interrotto = threading.Event()


def interrompi():
    """Ferma SUBITO il programma esterno in corso. Il pezzo a metà si rifà da capo dopo; l'originale non si tocca."""
    _interrotto.set()
    p = _processo
    if p and p.poll() is None:
        try:
            p.kill()
        except Exception:
            pass


def _esegui(cmd, timeout=None):
    global _processo
    if _interrotto.is_set():
        raise Interrotto()
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                         errors="replace", creationflags=NO_WINDOW)
    _processo = p
    try:
        out, err = p.communicate(timeout=timeout)
    finally:
        _processo = None
    if _interrotto.is_set():
        raise Interrotto()
    if p.returncode != 0:
        righe = (err or out or "").strip().splitlines()
        raise RuntimeError(righe[-1] if righe else f"errore {p.returncode}")
    return p


def _cartella_lavoro_se_c_e(percorso):
    h = hashlib.sha1(percorso.encode("utf-8")).hexdigest()[:12]
    return os.path.join(android.cartella_dati(), "migliora_lavoro", h)


def _cartella_lavoro(percorso):
    h = hashlib.sha1(percorso.encode("utf-8")).hexdigest()[:12]
    return _cartella("migliora_lavoro", h)


def _svuota(cartella):
    for n in os.listdir(cartella):
        try:
            os.remove(os.path.join(cartella, n))
        except OSError:
            pass


def _ingrandisci(entrata, uscita):
    """Real-ESRGAN x2 sui fotogrammi. Nelle prove senza scheda video (MYCINEMA_MIGLIORA_FINTO) usa ffmpeg."""
    if os.environ.get("MYCINEMA_MIGLIORA_FINTO"):
        ffmpeg = controllo_file._strumento("ffmpeg")
        _esegui([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", os.path.join(entrata, "%06d.jpg"),
                 "-vf", "scale=iw*2:ih*2:flags=lanczos", "-q:v", "2", os.path.join(uscita, "%06d.jpg")])
        return
    exe = strumento() or scarica_strumento(logging.info)
    _esegui([exe, "-i", entrata, "-o", uscita, "-n", MODELLO, "-s", "2", "-f", "jpg", "-j", "1:2:2"])


def _codifica(cartella_out, fps_testo, destinazione):
    """Fotogrammi ingranditi -> pezzo video 1080p. Prima la scheda NVIDIA, se non c'è il processore."""
    ffmpeg = controllo_file._strumento("ffmpeg")
    base = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-framerate", fps_testo,
            "-i", os.path.join(cartella_out, "%06d.jpg"),
            "-vf", f"scale=-2:{ALTEZZA_FINALE}:flags=lanczos,format=yuv420p"]
    try:
        _esegui(base + ["-c:v", "hevc_nvenc", "-preset", "p6", "-rc", "vbr", "-cq", "21", "-b:v", "0",
                        destinazione])
    except RuntimeError:
        _esegui(base + ["-c:v", "libx265", "-preset", "fast", "-crf", "21", "-x265-params", "log-level=error",
                        destinazione])


def _pezzo(percorso, info, i, lavoro):
    """Migliora il pezzo i (da 0). Restituisce il percorso del pezzo finito."""
    pezzi = _cartella(lavoro, "pezzi")
    fatto = os.path.join(pezzi, f"{i:05d}.mkv")
    if os.path.exists(fatto) and os.path.getsize(fatto) > 1024:
        return fatto   # fatto in un giro precedente
    entrata, uscita = _cartella(lavoro, "in"), _cartella(lavoro, "out")
    _svuota(entrata)
    _svuota(uscita)
    ffmpeg = controllo_file._strumento("ffmpeg")
    per_pezzo = max(1, round(PEZZO_S * info["fps"]))
    inizio = i * per_pezzo / info["fps"]
    if inizio >= info["durata_s"] - 0.5 / max(info["fps"], 1):
        return None   # finito il video
    try:
        _esegui([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{inizio:.6f}", "-i", percorso,
                 "-map", "0:v:0", "-frames:v", str(per_pezzo), "-fps_mode", "passthrough", "-q:v", "2",
                 os.path.join(entrata, "%06d.jpg")])
    except RuntimeError as exc:
        if "Nothing was written" in str(exc) or "received no packets" in str(exc):
            return None   # oltre la fine del video
        raise
    if not os.listdir(entrata):
        return None   # finito il video
    _ingrandisci(entrata, uscita)
    tmp = fatto + ".tmp.mkv"
    _codifica(uscita, info["fps_testo"], tmp)
    os.replace(tmp, fatto)
    _svuota(entrata)
    _svuota(uscita)
    return fatto


def _unisci(percorso, info, lavoro, pezzi, log):
    """Unisce i pezzi e rimette audio, sottotitoli e capitoli dell'originale. Il nuovo prende il posto del vecchio."""
    ffmpeg = controllo_file._strumento("ffmpeg")
    lista = os.path.join(lavoro, "pezzi.txt")
    with open(lista, "w", encoding="utf-8") as f:
        for p in pezzi:
            f.write("file '" + p.replace("\\", "/").replace("'", "'\\''") + "'\n")
    base, est = os.path.splitext(percorso)
    mp4 = est.lower() in (".mp4", ".m4v")
    tmp = base + ".mycinema_in_lavorazione.tmp"   # nome che Jellyfin non prende per un video
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lista,
           "-i", percorso, "-map", "0:v:0", "-map", "1:a?", "-map", "1:s?", "-map_metadata", "1",
           "-map_chapters", "1", "-c", "copy"]
    if mp4:
        cmd += ["-c:s", "mov_text", "-tag:v", "hvc1", "-movflags", "+faststart"]
    else:
        cmd += ["-map", "1:t?"]
    try:
        _esegui(cmd + ["-f", "mp4" if mp4 else "matroska", tmp])
    except BaseException:
        try:   # fermato o non riuscito: niente file a metà accanto all'originale
            os.remove(tmp)
        except OSError:
            pass
        raise
    nuova = info_video(tmp)
    if abs(nuova["durata_s"] - info["durata_s"]) > 5 or nuova["altezza"] < ALTEZZA_FINALE - 100:
        os.remove(tmp)
        raise RuntimeError(f"il file migliorato non torna (durata {nuova['durata_s']:.0f}s invece di "
                           f"{info['durata_s']:.0f}s): tengo l'originale")
    finale = base + est   # stesso nome e stessa estensione: per Jellyfin è lo stesso file
    vecchio = percorso + ".originale"
    os.replace(percorso, vecchio)
    os.replace(tmp, finale)
    if os.name == "nt":
        from core import pulizia_visti
        if not pulizia_visti._nel_cestino([vecchio]):
            log("  l'originale è rimasto accanto, con «.originale» in fondo al nome")
    else:
        os.remove(vecchio)
    return finale


def migliora_file(percorso, puo_lavorare=lambda: True, log=print, avanzamento=None):
    """Migliora un file intero, pezzo per pezzo. Se puo_lavorare() diventa False si ferma (e riprende dopo
    dal pezzo dove era arrivato). Restituisce il percorso finale, o None se si è fermato prima."""
    info = info_video(percorso)
    if not info["durata_s"]:
        raise RuntimeError("non riesco a leggere la durata del video")
    if info["altezza"] > ALTEZZA_MAX:
        raise RuntimeError(f"è già in {info['altezza']}p")
    libero = shutil.disk_usage(os.path.dirname(percorso)).free
    if libero < os.path.getsize(percorso) * 3 + 2 * 1024**3:
        raise RuntimeError("poco spazio sul disco del video")
    if shutil.disk_usage(android.cartella_dati()).free < 4 * 1024**3:
        raise RuntimeError("serve qualche GB libero sul disco C: per i fotogrammi")
    lavoro = _cartella_lavoro(percorso)
    st = os.stat(percorso)
    firma = {"dimensione": st.st_size, "modificato": int(st.st_mtime), "pezzo_s": PEZZO_S}
    per_pezzo = max(1, round(PEZZO_S * info["fps"]))
    totale = max(1, -(-info["fotogrammi"] // per_pezzo))
    f_firma = os.path.join(lavoro, "fonte.json")
    try:
        with open(f_firma, encoding="utf-8") as f:
            vecchia = json.load(f)
    except (OSError, ValueError):
        vecchia = None
    if isinstance(vecchia, dict):
        vecchia = {k: vecchia.get(k) for k in firma}
    if vecchia != firma:   # il file è cambiato (o lavoro di prima senza firma): ricomincio da capo
        shutil.rmtree(lavoro, ignore_errors=True)
        lavoro = _cartella_lavoro(percorso)
    with open(f_firma, "w", encoding="utf-8") as f:   # serve anche per mostrare la percentuale di ogni file
        json.dump(dict(firma, percorso=percorso, totale=totale), f)
    pezzi, i = [], 0
    _ferma_file.clear()
    while True:
        if _ferma_file.is_set() or not os.path.exists(percorso):
            return None
        if not puo_lavorare():
            return None
        if avanzamento:
            avanzamento(i, totale)
        try:
            p = _pezzo(percorso, info, i, lavoro)
        except Interrotto:
            return None   # fermato apposta: riprende da questo pezzo
        if p is None:
            break
        pezzi.append(p)
        i += 1
    if not pezzi:
        raise RuntimeError("nessun fotogramma estratto")
    if avanzamento:
        avanzamento(totale, totale)
    try:
        finale = _unisci(percorso, info, lavoro, pezzi, log)
    except Interrotto:
        return None
    shutil.rmtree(lavoro, ignore_errors=True)
    return finale


def anteprima(percorso, secondi=20, inizio_pct=0.3):
    """Un pezzetto migliorato da confrontare: (originale.mkv, migliorato.mkv) nella cartella delle anteprime."""
    _interrotto.clear()
    info = info_video(percorso)
    cart = _cartella("migliora_anteprima")
    _svuota(cart)
    entrata, uscita = _cartella("migliora_anteprima", "in"), _cartella("migliora_anteprima", "out")
    _svuota(entrata)
    _svuota(uscita)
    ffmpeg = controllo_file._strumento("ffmpeg")
    da = max(0.0, info["durata_s"] * inizio_pct)
    n = max(1, round(secondi * info["fps"]))
    _esegui([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{da:.3f}", "-i", percorso, "-map", "0:v:0",
             "-frames:v", str(n), "-fps_mode", "passthrough", "-q:v", "2", os.path.join(entrata, "%06d.jpg")])
    _ingrandisci(entrata, uscita)
    migliorato = os.path.join(cart, "migliorato.mkv")
    _codifica(uscita, info["fps_testo"], migliorato)
    originale = os.path.join(cart, "originale.mkv")   # lo stesso pezzo ingrandito normalmente, per confronto
    _esegui([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{da:.3f}", "-i", percorso, "-map", "0:v:0",
             "-frames:v", str(n), "-vf", f"scale=-2:{ALTEZZA_FINALE}:flags=bicubic", "-c:v", "libx264", "-crf", "16",
             "-preset", "veryfast", originale])
    shutil.rmtree(entrata, ignore_errors=True)
    shutil.rmtree(uscita, ignore_errors=True)
    # confronto nello stesso video: a sinistra com'era (ingrandito normalmente), a destra migliorato
    confronto = os.path.join(cart, "confronto - sinistra prima, destra dopo.mkv")
    try:
        _esegui([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", originale, "-i", migliorato,
                 "-filter_complex",
                 "[0:v]scale=-2:" + str(ALTEZZA_FINALE) + ",crop=iw/2:ih:0:0[a];"
                 "[1:v]scale=-2:" + str(ALTEZZA_FINALE) + ",crop=iw/2:ih:iw/2:0[b];"
                 "[a][b]hstack=inputs=2,drawbox=x=iw/2-2:y=0:w=4:h=ih:color=white@0.8:t=fill[v]",
                 "-map", "[v]", "-c:v", "libx264", "-crf", "16", "-preset", "veryfast", confronto])
    except RuntimeError:
        logging.exception("confronto")
        confronto = None
    return originale, migliorato, confronto


# --------------------------------------------------------------------------- in sottofondo
def puo_lavorare_adesso(guardando=False, secondi_inattivo=0, quando=None, ora=None):
    """Regole: mai mentre guardi; «notte» = dall'1 alle 8; «inattivo» = nessuno usa il PC da 10 minuti."""
    if guardando:
        return False
    quando = quando or stato()["quando"]
    if quando == "sempre":
        return True
    h = (ora or time.localtime()).tm_hour
    di_notte = NOTTE[0] <= h < NOTTE[1]
    if quando == "notte":
        return di_notte
    return di_notte or secondi_inattivo >= 600   # «inattivo» vale anche di notte


class Lavoratore(threading.Thread):
    """Prende i file dalla coda uno alla volta e li migliora quando può."""

    def __init__(self, permesso, avvisa=None):
        super().__init__(daemon=True, name="migliora")
        self.permesso = permesso          # funzione -> True se adesso si può lavorare
        self.avvisa = avvisa or (lambda titolo, testo: None)
        self.ferma = threading.Event()
        self.attivo = False               # sta lavorando in questo momento (tiene sveglio il PC)
        self.file = None                  # il file che sta migliorando adesso

    def _sveglio(self, si):
        """Il PC non va a riposo mentre lavoro (vale solo per questo thread)."""
        try:
            import ctypes
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | (0x00000001 if si else 0))
        except Exception:
            pass

    def run(self):
        while not self.ferma.wait(30):
            try:
                self._giro()
            except Exception:
                logging.exception("migliora")
            finally:
                if self.attivo:
                    self.attivo = False
                    self._sveglio(False)

    def _puo(self):
        if self.ferma.is_set() or in_pausa() or not self.permesso():
            return False
        # se nel frattempo hai messo per primo un altro file, questo si ferma (il lavoro resta) e passa a quello
        return not self.file or stato()["coda"][:1] == [self.file]

    def _sorveglia(self, finito):
        """Mentre lavoro, ogni 5 secondi: se inizi a guardare qualcosa o premi Pausa, fermo subito tutto."""
        while not finito.wait(5):
            if not self._puo():
                interrompi()
                return

    def _giro(self):
        s = stato()
        self.file = None
        if not s["coda"] or not self._puo():
            return
        _interrotto.clear()
        p = s["coda"][0]
        self.file = p
        if not os.path.exists(p):
            s["coda"].pop(0)
            salva(s)
            return
        self.attivo = True
        self._sveglio(True)
        lav = attivita.inizia(f"Migliora qualità: {os.path.basename(p)}")

        def av(i, tot):
            s2 = stato()
            s2["in_corso"] = {"percorso": p, "pezzo": i, "pezzi": tot, "da": time.time()}
            salva(s2)
            attivita.dettaglio(lav, f"minuto {i} di {tot} ({i / max(tot, 1):.0%})")
        finito = threading.Event()
        threading.Thread(target=self._sorveglia, args=(finito,), daemon=True).start()
        try:
            finale = migliora_file(p, self._puo, logging.info, av)
            s = stato()
            if finale:
                s["in_corso"] = None
                if p in s["coda"]:
                    s["coda"].remove(p)
                s["fatti"][p] = {"quando": time.strftime("%Y-%m-%d %H:%M"), "file": finale}
                salva(s)
                self.avvisa("Qualità migliorata ✨", f"{os.path.basename(p)} ora è in 1080p")
            else:
                salva(s)
        except Interrotto:
            pass
        except Exception as exc:
            if p not in stato()["coda"]:   # fermato con Stop mentre lavorava: non è un errore
                return
            logging.exception("migliora %s", p)
            s = stato()
            s["in_corso"] = None
            if p in s["coda"]:
                s["coda"].remove(p)
            s["errori"][p] = str(exc)
            salva(s)
            self.avvisa("Migliora qualità: non riuscito", f"{os.path.basename(p)}: {exc}")
        finally:
            finito.set()
            attivita.finisci(lav)


def in_lavoro(app):
    lav = getattr(app, "migliora", None)
    return bool(lav and lav.attivo)

