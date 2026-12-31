"""Le immagini che si vedono spostandosi sulla barra del video.

Le prepara il PC in background, a ritmo ridotto durante la visione (non durante un gioco): un'immagine ogni pochi secondi, raccolte in fogli da 25.
Stanno in una cartella con un limite di spazio: quando è piena escono quelle guardate meno di recente. I video non si toccano."""
import hashlib
import json
import logging
import math
import os
import shutil
import time

from core import android, cache_layout, cartelli, controllo_file, diretto, peso

VERSIONE = 2  # Rebuild old low-resolution preview sheets, never the source video.
COLONNE = RIGHE = 5
LARGO = 480
HDR = ("smpte2084", "arib-std-b67")
LIMITE = 1024 * 1024 * 1024
LIBERI = 5 * 1024 ** 3        # sotto questo spazio libero sul disco non se ne fanno altre


def cartella():
    return cache_layout.cartella(android.cartella_dati(), "anteprime")


def _posto(percorso):
    firma = json.dumps([peso._chiave(percorso), *peso._firma(percorso), VERSIONE])
    return os.path.join(cartella(), hashlib.sha256(firma.encode("utf-8", "surrogatepass")).hexdigest()[:32])


def passo(durata):
    """Ogni quanti secondi: 10 per un film, meno per un episodio corto."""
    return 5 if durata <= 1800 else 10


def di(percorso):
    """{"passo", "largo", "alto", "colonne", "righe", "fogli"} se sono pronte, altrimenti None."""
    try:
        with open(os.path.join(_posto(percorso), "indice.json"), encoding="utf-8") as f:
            d = json.load(f)
        return d if d.get("fogli") else None
    except (OSError, ValueError):
        return None


def foglio(percorso, n):
    """Il file di un foglio; None se non c'è."""
    d = di(percorso)
    if not d or type(n) is not int or not 0 <= n < d["fogli"]:
        return None
    p = os.path.join(_posto(percorso), f"{n}.jpg")
    if not os.path.isfile(p):
        return None
    try:
        os.utime(os.path.dirname(p))   # guardate da poco: escono per ultime
    except OSError:
        pass
    return p


def _provato(percorso):
    return os.path.isfile(os.path.join(_posto(percorso), "indice.json"))


def da_fare(percorsi):
    for p in percorsi:
        try:
            if not _provato(p):
                return True
        except OSError:
            continue
    return False


def dimensioni(largo, alto):
    """Keep the source aspect ratio and bound both sheet axes; never enlarge a small source."""
    scala = min(1, LARGO / max(largo, alto))
    return tuple(max(2, int(n * scala / 2) * 2) for n in (largo, alto))


def _comando(percorso, ogni, largo, alto, hdr, da, quante, uscita):
    colori = ",eq=contrast=1.25:saturation=1.6:brightness=.04" if hdr else ""   # l'HDR visto così com'è è grigio: basta per riconoscere la scena
    filtri = f"fps=1/{ogni}:start_time=0:round=down,scale={largo}:{alto},format=yuv420p{colori},tile={COLONNE}x{RIGHE}"
    # Solo i fotogrammi interi: si decodifica una piccola parte del film.
    return [controllo_file._strumento("ffmpeg"), "-v", "error", "-nostdin", "-y", "-threads", "2", "-filter_threads", "1", "-skip_frame", "nokey", "-ss", str(da), "-t", str(quante * ogni), "-i", percorso,
            "-map", "0:v:0", "-an", "-sn", "-dn", "-vf", filtri, "-frames:v", "1", "-q:v", "4", uscita]


ERRORI = 3   # un foglio che non riesce mai non deve tenere occupato il PC per sempre


def _altro_errore(lavoro):
    """Quante volte FFmpeg non è riuscito su questo video, compresa adesso."""
    p = os.path.join(lavoro, "errori")
    n = (os.path.getsize(p) if os.path.isfile(p) else 0) + 1
    with open(p, "ab") as f:
        f.write(b"x")
    return n


def prepara(percorso, stop=None, ritmo=None):
    """True se fatte (o impossibili da fare: si ricorda), False se fermato a metà."""
    if stop is not None and stop.is_set():
        return False
    info = diretto.tracce(percorso)
    video, durata = (info or {}).get("video") or {}, float((info or {}).get("durata") or 0) * 60
    posto = _posto(percorso)
    lavoro = posto + ".lavoro"   # i fogli già fatti restano: un film lungo in 4K vuole molti minuti, e un giro solo può non bastare
    os.makedirs(lavoro, exist_ok=True)
    indice = {"fogli": 0}
    try:
        largo, alto = video.get("larghezza") or 0, video.get("altezza") or 0
        if durata >= 120 and largo and alto:
            ogni = passo(durata)
            w, h = dimensioni(largo, alto)
            per_foglio = COLONNE * RIGHE
            fogli = max(1, math.ceil((durata - 1) / ogni / per_foglio))
            fatti = 0
            for n in range(fogli):
                pronto, parte = os.path.join(lavoro, f"{n}.jpg"), os.path.join(lavoro, "parte.jpg")
                if not os.path.isfile(pronto):
                    if os.path.isfile(parte):
                        os.remove(parte)
                    try:
                        esito = cartelli._leggi(_comando(percorso, ogni, w, h, video.get("trasferimento") in HDR, n * per_foglio * ogni, per_foglio, parte), stop, ritmo)
                    except cartelli.AnalisiFallita:
                        if _altro_errore(lavoro) < ERRORI:
                            raise
                        esito = ()   # sempre lo stesso foglio: ci si accontenta di quelli riusciti
                    if esito is None:
                        return False
                    if esito == () or not os.path.isfile(parte):
                        break
                    os.replace(parte, pronto)
                fatti += 1
            # L'audio può durare un po' più del video: può mancare solo l'ultimo foglio.
            if fatti and fatti >= fogli - 1:
                indice = {"passo": ogni, "largo": w, "alto": h, "colonne": COLONNE, "righe": RIGHE, "fogli": fatti}
        if (stop is not None and stop.is_set()) or _posto(percorso) != posto:
            return False
        with open(os.path.join(lavoro, "indice.json"), "w", encoding="utf-8") as f:
            json.dump(indice, f)
        for avanzo in ("errori", "parte.jpg"):
            if os.path.isfile(os.path.join(lavoro, avanzo)):
                os.remove(os.path.join(lavoro, avanzo))
        shutil.rmtree(posto, ignore_errors=True)
        os.replace(lavoro, posto)
        return True
    finally:
        try:
            os.rmdir(lavoro)   # solo se è vuota
        except OSError:
            pass


def _pesi():
    out = []
    try:
        voci = list(os.scandir(cartella()))
    except OSError:
        return out
    for v in voci:
        try:
            if v.is_dir(follow_symlinks=False):
                out.append((v.stat().st_mtime, sum(f.stat().st_size for f in os.scandir(v.path)), v.path))
        except OSError:
            continue
    return out


def spazio():
    return sum(b for _, b, _ in _pesi())


def fai_posto(vivi, limite=LIMITE):
    """Toglie quelle dei video che non ci sono più, poi le meno guardate finché si sta nel limite."""
    buoni = set()
    for p in vivi:
        try:
            posto = os.path.normcase(_posto(p))
            buoni.update((posto, posto + ".lavoro"))
        except OSError:
            continue
    restano = []
    for quando, byte, p in _pesi():
        if os.path.normcase(p) in buoni:
            restano.append((quando, byte, p))
        else:
            shutil.rmtree(p, ignore_errors=True)
    totale = sum(b for _, b, _ in restano)
    for _, byte, p in sorted(restano):
        if totale <= limite:
            break
        shutil.rmtree(p, ignore_errors=True)
        totale -= byte
    return totale


def lavora(percorsi, stop=None, avanti=None, avanzamento=None, ritmo=None):
    """Un video alla volta, finché avanti() dice di sì e c'è posto."""
    for p in percorsi:
        if stop is not None and stop.is_set() or avanti is not None and not avanti():
            return False
        try:
            if _provato(p):
                continue
            os.makedirs(cartella(), exist_ok=True)
            if spazio() >= LIMITE * .95 or shutil.disk_usage(cartella()).free < LIBERI:
                return False
            if avanzamento:
                avanzamento(p)
            inizio = time.monotonic()
            if not prepara(p, stop, ritmo):
                return False
            logging.info("anteprime della barra: %s in %d s", os.path.basename(p), time.monotonic() - inizio)
        except OSError:
            logging.debug("anteprime non fatte", exc_info=True)
