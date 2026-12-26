"""Sigla, riassunto e titoli di coda trovati da MyCinema.

Tre fonti, dalla più sicura: i capitoli scritti nel file, quelli copiati da Jellyfin fino alla beta 30 e il confronto
dell'audio: in una stagione la sigla è lo stesso suono in punti vicini di episodi diversi. FFmpeg calcola un'impronta
dell'audio (Chromaprint), qui si cerca il tratto uguale più lungo.
Un film non ha altri episodi con cui confrontarlo: i suoi titoli di coda si riconoscono dalle immagini, scritte su fondo nero."""
import json
import logging
import os
import re
import subprocess
import threading
from collections import OrderedDict

from core import android, controllo_file

PASSO = 4096 / 3 / 11025        # secondi per ogni numero dell'impronta
TESTA, CODA = 600, 330          # quanto si ascolta all'inizio e alla fine
CORTA, LUNGA = 15, 150          # una sigla dura tra questi secondi
VERSIONE = 1
_blocco = threading.RLock()
_letti = None
_NOMI = (("sigla", r"intro|opening|sigla|main title|titoli di testa|\bop\b"), ("riassunto", r"recap|previously|riassunto|nelle puntate"),
         ("coda", r"outro|ending|credits|titoli di coda|\bed\b"))


def _file():
    return os.path.join(android.cartella_dati(), "segmenti.json")


def _registro():
    global _letti
    if _letti is None or _letti[0] != _file():
        try:
            with open(_file(), encoding="utf-8") as f:
                voci = json.load(f)["voci"]
            assert isinstance(voci, dict)
        except FileNotFoundError:
            voci = {}
        except (OSError, ValueError, KeyError, TypeError, AssertionError):
            logging.exception("segmenti: registro non leggibile")
            voci = {}
        _letti = (_file(), voci)
    return _letti[1]


def _chiave(percorso):
    """Il file con il suo peso: sostituito con una versione diversa, i tempi non valgono più."""
    try:
        return f"{os.path.normcase(os.path.abspath(percorso))}|{os.path.getsize(percorso)}"
    except OSError:
        return None


def ricorda(percorso, segmenti, fonte):
    """[fonte]: «capitoli», «jellyfin» o «audio»; una meno sicura non copre una più sicura."""
    peso = {"capitoli": 3, "jellyfin": 2, "audio": 1, "immagini": 1}
    k = _chiave(percorso)
    if k is None:
        return False
    with _blocco:
        voci = _registro()
        prima = voci.get(k)
        if prima and prima.get("segmenti") and peso[prima.get("fonte", "audio")] > peso[fonte]:
            return False
        voci[k] = {"segmenti": segmenti, "fonte": fonte, "v": VERSIONE}
        tmp = _file() + ".tmp"
        os.makedirs(os.path.dirname(tmp), exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"versione": VERSIONE, "voci": voci}, f, ensure_ascii=False)
        os.replace(tmp, _file())
    return True


def noti(percorso):
    """None se il file non è mai stato guardato; altrimenti l'elenco, anche vuoto."""
    k = _chiave(percorso)
    with _blocco:
        voce = _registro().get(k) if k else None
        return None if voce is None else list(voce.get("segmenti") or [])


def togli_persi():
    """Dimentica i file che non ci sono più (solo se la loro cartella si vede: un disco staccato non cancella niente)."""
    with _blocco:
        voci = _registro()
        persi = [k for k in voci if not os.path.exists(p := k.rsplit("|", 1)[0]) and os.path.isdir(os.path.dirname(os.path.dirname(p)))]
        for k in persi:
            del voci[k]
    return len(persi)


# --------------------------------------------------------------------------- capitoli
def da_capitoli(capitoli):
    """[(titolo, inizio, fine)] → segmenti; solo nomi che non lasciano dubbi."""
    fuori = []
    for titolo, inizio, fine in capitoli:
        tipo = next((t for t, r in _NOMI if re.search(r, str(titolo or ""), re.I)), None)
        if tipo and 5 <= fine - inizio <= (900 if tipo == "coda" else 240):
            fuori.append({"tipo": tipo, "inizio": round(inizio, 2), "fine": round(fine, 2)})
    return fuori


def leggi_capitoli(percorso):
    return _guarda(percorso)[0]


def _guarda(percorso, stop=None, ritmo=None):
    """(segmenti scritti nei capitoli, durata in secondi)"""
    ffprobe = controllo_file._strumento("ffprobe")
    if not ffprobe:
        return [], 0.0
    try:
        comando = [ffprobe, "-v", "error", "-print_format", "json", "-show_chapters", "-show_format", percorso]
        if stop is not None or ritmo is not None:
            testo = _leggi_binario(comando, 40, stop, ritmo)
            if testo is None:
                return [], 0.0
        else:  # Existing player chapter lookup; no background pacing on startup.
            r = subprocess.run(comando, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=40, creationflags=controllo_file.NO_WINDOW)
            testo = r.stdout
        dati = json.loads(testo or "{}")
        voci, durata = dati.get("chapters") or [], float((dati.get("format") or {}).get("duration") or 0)
        return da_capitoli([((c.get("tags") or {}).get("title"), float(c["start_time"]), float(c["end_time"])) for c in voci]), durata
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
        return [], 0.0


# --------------------------------------------------------------------------- impronte e confronto
def _leggi_binario(comando, limite, stop=None, ritmo=None):
    """Bounded decoder; explicit cancellation also wakes a blocked stdout read."""
    from core import coordinatore
    if stop is not None and stop.is_set():
        return None
    if ritmo is not None:
        comando = ritmo.comando(comando)
    try:
        with subprocess.Popen(comando, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              creationflags=controllo_file.NO_WINDOW | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)) as p:
            with coordinatore.sorveglia_analisi(p, stop, ritmo):
                dati, _ = p.communicate(timeout=limite)
                if p.returncode or (stop is not None and stop.is_set()):
                    return None
                return dati
    except (OSError, subprocess.TimeoutExpired):
        return None


def impronta(percorso, da, quanto, stop=None, ritmo=None):
    """L'impronta dell'audio di un tratto, un numero ogni ~0,12 s; None se non si riesce."""
    import numpy as np
    ffmpeg = controllo_file._strumento("ffmpeg")
    if not ffmpeg:
        return None
    dati = _leggi_binario([ffmpeg, "-v", "error", "-nostdin", "-threads", "1", "-filter_threads", "1",
                         "-ss", f"{max(0, da):.2f}", "-t", f"{quanto:.2f}", "-i", percorso,
                         "-map", "0:a:0", "-ac", "2", "-f", "chromaprint", "-fp_format", "raw", "-"], 300, stop, ritmo)
    return None if dati is None else np.frombuffer(dati[:len(dati) // 4 * 4], dtype="<u4")


def _firma_lavoro(p):
    try:
        st = os.stat(p)
        return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns
    except OSError:
        return None


class Impronte:
    """Small in-memory LRU of completed extracts, across scheduler time slices.

    At most 48 head/tail extracts (under 1 MiB at TESTA/PASSO), never persists audio or partial data.
    Identity and extraction interval are part of the key.
    """
    LIMITE = 48

    def __init__(self):
        self.voci = OrderedDict()

    def leggi(self, p, da, quanto, stop, ritmo):
        firma = _firma_lavoro(p)
        k = (p, firma, da, quanto)
        if firma is not None and k in self.voci:
            self.voci.move_to_end(k)
            return self.voci[k]
        dati = impronta(p, da, quanto, stop, ritmo)
        if dati is not None and firma is not None and _firma_lavoro(p) == firma and not (stop is not None and stop.is_set()):
            self.voci[k] = dati
            while len(self.voci) > self.LIMITE:
                self.voci.popitem(last=False)
        return dati


def comune(a, b):
    """Il tratto uguale più lungo tra due impronte: (inizio in a, inizio in b, durata) in secondi, o None."""
    import numpy as np
    if a is None or b is None or len(a) < 50 or len(b) < 50:
        return None
    # Gli spostamenti probabili: quelli con più numeri identici. Il silenzio (sempre lo stesso numero) non dice niente.
    posti = {}
    for i, v in enumerate(b.tolist()):
        posti.setdefault(v, []).append(i)
    voti = {}
    for i, v in enumerate(a.tolist()):
        dove = posti.get(v, ())
        if len(dove) <= 12:
            for j in dove:
                voti[i - j] = voti.get(i - j, 0) + 1
    migliore = None
    for sposta in sorted(voti, key=voti.get, reverse=True)[:12]:
        da, a_fine = max(0, sposta), min(len(a), len(b) + sposta)
        if a_fine - da < CORTA / PASSO:
            continue
        diversi = np.bitwise_xor(a[da:a_fine], b[da - sposta:a_fine - sposta])
        bit = np.unpackbits(diversi.view(np.uint8)).reshape(-1, 32).sum(1)
        uguali = np.flatnonzero(bit <= 7)
        if not len(uguali):
            continue
        # Brevi differenze (una voce sopra la musica) non spezzano il tratto.
        rotture = np.flatnonzero(np.diff(uguali) > 2.5 / PASSO)
        for primo, ultimo in zip(np.r_[0, rotture + 1], np.r_[rotture, len(uguali) - 1]):
            i, f = uguali[primo], uguali[ultimo] + 1
            if (ultimo - primo + 1) < .55 * (f - i) or len(np.unique(a[da + i:da + f])) < .3 * (f - i):
                continue
            durata = (f - i) * PASSO
            if CORTA <= durata <= LUNGA and (migliore is None or durata > migliore[2]):
                migliore = (float((da + i) * PASSO), float((da + i - sposta) * PASSO), float(durata))
    return migliore


def _accordo(trovati):
    """Tra i risultati dei confronti con altri episodi vale quello su cui sono d'accordo in più."""
    if not trovati:
        return None
    gruppi = [[t for t in trovati if abs(t[0] - x[0]) < 4 and abs(t[0] + t[1] - x[0] - x[1]) < 6] for x in trovati]
    gruppo = max(gruppi, key=lambda g: (len(g), sum(t[1] for t in g)))
    if len(gruppo) == 1 and len(trovati) > 2:
        return None
    ordinati = sorted(gruppo, key=lambda t: t[1])
    return ordinati[len(ordinati) // 2]


def analizza_stagione(file, durate, stop=None, avanzamento=None, ritmo=None, cache=None, avanti=None):
    """[file] degli episodi in ordine: {percorso: [segmenti]} per quelli confrontati. Meno di due episodi non bastano."""
    fuori = {}
    file = [p for p in file if durate.get(p, 0) >= 300]
    if len(file) < 2:
        return fuori
    teste, code, inizio_coda = {}, {}, {}
    cache = cache if cache is not None else Impronte()

    def continua():
        return not (stop is not None and stop.is_set()) and (avanti is None or avanti())
    for n, p in enumerate(file):
        if not continua():
            return None
        if avanzamento:
            avanzamento(n, len(file))
        teste[p] = cache.leggi(p, 0, min(TESTA, durate[p] * .4), stop, ritmo)
        if not continua():
            return None
        inizio_coda[p] = max(durate[p] * .6, durate[p] - CODA)
        code[p] = cache.leggi(p, inizio_coda[p], CODA, stop, ritmo)
    for n, p in enumerate(file):
        if stop is not None and stop.is_set():
            return None
        vicini = sorted((x for x in file if x != p), key=lambda x: abs(file.index(x) - n))[:4]
        sigla = _accordo([(r[0], r[2]) for x in vicini if (r := comune(teste[p], teste[x]))])
        coda = _accordo([(r[0], r[2]) for x in vicini if (r := comune(code[p], code[x]))])
        segmenti = []
        if sigla:
            segmenti.append({"tipo": "sigla", "inizio": round(sigla[0], 2), "fine": round(sigla[0] + sigla[1], 2)})
        if coda:
            da = inizio_coda[p] + coda[0]
            segmenti.append({"tipo": "coda", "inizio": round(da, 2), "fine": round(min(durate[p], da + coda[1]), 2)})
        if teste[p] is not None:
            fuori[p] = segmenti
    return fuori


# --------------------------------------------------------------------------- lavoro in sottofondo
def di(percorso):
    """Per il player: subito quelli noti; se il file è nuovo si leggono i capitoli, il confronto arriverà dopo."""
    trovati = noti(percorso)
    if trovati is None:
        trovati = leggi_capitoli(percorso)
        if trovati:
            ricorda(percorso, trovati, "capitoli")
    return trovati or []


def da_fare(analisi):
    """Le stagioni con almeno un episodio mai guardato, le più nuove per prime: [(serie, stagione, [file])]."""
    fuori = []
    for s in analisi or []:
        for st, episodi in (s.get("locale") or {}).items():
            file = [p for _, p in sorted(episodi.items()) if isinstance(p, str) and os.path.isfile(p)]
            nuovi = [p for p in file if noti(p) is None]
            if nuovi and len(file) > 1:
                fuori.append((max(os.path.getmtime(p) for p in nuovi), s["nome"], st, file))
    return [(nome, st, file) for _, nome, st, file in sorted(fuori, key=lambda x: -x[0])]


def lavora(analisi, stop=None, avanzamento=None, massimo=None, ritmo=None, cache=None, avanti=None):
    """Guarda le stagioni nuove, un gruppo alla volta; il budget si verifica tra estrazioni."""
    fatte = 0

    def continua():
        return not (stop is not None and stop.is_set()) and (avanti is None or avanti())

    for nome, st, file in da_fare(analisi)[:massimo]:
        if not continua():
            break
        if avanzamento:
            avanzamento(nome, st)
        # A known group needs neither a chapter probe nor another fingerprint.
        for n in range(0, len(file), 12):
            gruppo = file[n:n + 12] if len(file) - n > 1 or n == 0 else file[n - 1:]
            if all(noti(p) is not None for p in gruppo):
                continue
            firme = {p: _firma_lavoro(p) for p in gruppo}
            durate = {}
            for p in gruppo:
                if not continua():
                    return fatte
                c, durate[p] = _guarda(p, stop, ritmo)
                if stop is not None and stop.is_set():
                    return fatte
                if c and noti(p) is None and firme[p] is not None and _firma_lavoro(p) == firme[p]:
                    ricorda(p, c, "capitoli")
            if all(noti(p) is not None for p in gruppo):
                continue
            esito = analizza_stagione(gruppo, durate, stop, ritmo=ritmo, cache=cache, avanti=avanti)
            if esito is None or (stop is not None and stop.is_set()):
                return fatte
            # Every comparison depends on its reference episodes as well.
            if any(firme[p] is None or _firma_lavoro(p) != firme[p] for p in gruppo):
                continue
            for p in gruppo:
                if stop is not None and stop.is_set():
                    return fatte
                if noti(p) is None and durate[p] > 0:
                    ricorda(p, esito.get(p, []), "audio")
        fatte += 1
    return fatte


# --------------------------------------------------------------------------- titoli di coda dei film
OGNI = 2                        # secondi tra un'immagine guardata e l'altra
LATO = (64, 36)
FILA = 45                       # scritte su nero più brevi di così non sono titoli di coda


def _immagini(percorso, da, stop=None, ritmo=None):
    """Una piccola immagine in grigio ogni [OGNI] secondi, senza le bande nere sopra e sotto. Legge solo i fotogrammi chiave."""
    import numpy as np
    ffmpeg = controllo_file._strumento("ffmpeg")
    if not ffmpeg:
        return None
    largo, alto = LATO
    dati = _leggi_binario([ffmpeg, "-v", "error", "-nostdin", "-threads", "2", "-filter_threads", "1",
                         "-skip_frame", "nokey", "-ss", f"{da:.2f}", "-i", percorso, "-map", "0:v:0", "-an", "-sn",
                         "-vf", f"fps=1/{OGNI}:round=down,crop=iw:ih*0.7,scale={largo}:{alto}:flags=area,format=gray",
                         "-f", "rawvideo", "-"], 600, stop, ritmo)
    if dati is None:
        return None
    n = len(dati) // (largo * alto)
    return np.frombuffer(dati[:n * largo * alto], dtype=np.uint8).reshape(n, alto, largo)


def titoli_su_nero(immagini, da, durata):
    """I tratti con scritte su un fondo nero e uguale dappertutto. Una scena di notte ha sfumature, e non inganna.

    Se tra due tratti c'è una scena restano due segmenti: saltando il primo si arriva alla scena, che non si perde."""
    import numpy as np
    if immagini is None or not len(immagini):
        return []
    x = immagini.astype(np.int16)
    fondo = np.median(x, axis=(1, 2))
    diversi = (np.abs(x - fondo[:, None, None]) > 5).mean(axis=(1, 2))
    nero = (fondo <= 40) & (diversi <= .4)
    scritte = nero & (diversi >= .004)
    fuori, i, buchi = [], 0, max(1, 8 // OGNI)
    while i < len(nero):
        if not scritte[i]:
            i += 1
            continue
        ultimo = j = i
        while j < len(nero) and j - ultimo <= buchi:
            if nero[j]:
                ultimo = j
            j += 1
        if (ultimo + 1 - i) * OGNI >= FILA and scritte[i:ultimo + 1].mean() >= .5:
            inizio, fine = da + i * OGNI, da + (ultimo + 1) * OGNI
            fuori.append({"tipo": "coda", "inizio": round(inizio, 2), "fine": round(durata if durata - fine < 20 else fine, 2)})
        i = ultimo + 1
    return fuori


def film_da_fare(film):
    """[(titolo, anno, percorso)]: i film mai guardati, i più nuovi per primi."""
    file = [p for p in {f[2] for f in film or []} if isinstance(p, str) and os.path.isfile(p) and noti(p) is None]
    return sorted(file, key=os.path.getmtime, reverse=True)


def lavora_film(film, stop=None, avanzamento=None, massimo=None, ritmo=None, avanti=None):
    """Cerca i titoli di coda dei film nuovi, uno alla volta. Ritorna quanti ne ha guardati."""
    fatti = 0
    for p in film_da_fare(film)[:massimo]:
        if (stop is not None and stop.is_set()) or (avanti is not None and not avanti()):
            break
        if avanzamento:
            avanzamento(os.path.splitext(os.path.basename(p))[0])
        firma = _firma_lavoro(p)
        trovati, durata = _guarda(p, stop, ritmo)
        if stop is not None and stop.is_set():
            break
        if durata <= 0:
            continue
        fonte = "capitoli"
        if not any(s["tipo"] == "coda" for s in trovati):
            fonte = "immagini"
            if durata >= 20 * 60:
                if avanti is not None and not avanti():
                    break
                da = durata - min(25 * 60, durata * .25)
                immagini = _immagini(p, da, stop, ritmo)
                if stop is not None and stop.is_set():
                    break
                if immagini is None:
                    continue
                trovati = trovati + titoli_su_nero(immagini, da, durata)
        if firma is None or _firma_lavoro(p) != firma or (stop is not None and stop.is_set()):
            continue
        ricorda(p, trovati, fonte)
        fatti += 1
    return fatti
