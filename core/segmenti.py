"""Sigla, riassunto e titoli di coda trovati da MyCinema, senza plugin di Jellyfin.

Tre fonti, dalla più sicura: i capitoli scritti nel file, quelli già trovati da Jellyfin (copiati una volta sola) e il confronto
dell'audio: in una stagione la sigla è lo stesso suono in punti vicini di episodi diversi. FFmpeg calcola un'impronta
dell'audio (Chromaprint), qui si cerca il tratto uguale più lungo."""
import json
import logging
import os
import re
import subprocess
import threading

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
    peso = {"capitoli": 3, "jellyfin": 2, "audio": 1}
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


def _guarda(percorso):
    """(segmenti scritti nei capitoli, durata in secondi)"""
    ffprobe = controllo_file._strumento("ffprobe")
    if not ffprobe:
        return [], 0.0
    try:
        r = subprocess.run([ffprobe, "-v", "error", "-print_format", "json", "-show_chapters", "-show_format", percorso], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=40, creationflags=controllo_file.NO_WINDOW)
        dati = json.loads(r.stdout or "{}")
        voci, durata = dati.get("chapters") or [], float((dati.get("format") or {}).get("duration") or 0)
        return da_capitoli([((c.get("tags") or {}).get("title"), float(c["start_time"]), float(c["end_time"])) for c in voci]), durata
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
        return [], 0.0


# --------------------------------------------------------------------------- impronte e confronto
def impronta(percorso, da, quanto, stop=None):
    """L'impronta dell'audio di un tratto, un numero ogni ~0,12 s; None se non si riesce."""
    import numpy as np
    ffmpeg = controllo_file._strumento("ffmpeg")
    if not ffmpeg:
        return None
    try:
        p = subprocess.Popen([ffmpeg, "-v", "error", "-nostdin", "-ss", f"{max(0, da):.2f}", "-t", f"{quanto:.2f}", "-i", percorso, "-map", "0:a:0", "-ac", "2", "-f", "chromaprint", "-fp_format", "raw", "-"],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=controllo_file.NO_WINDOW | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))
    except OSError:
        return None
    sorveglia = threading.Timer(300, p.kill)
    sorveglia.start()
    try:
        dati = b""
        while pezzo := p.stdout.read(65536):
            dati += pezzo
            if stop is not None and stop.is_set():
                p.kill()
                return None
        if p.wait(10):
            return None
        return np.frombuffer(dati[:len(dati) // 4 * 4], dtype="<u4")
    except (OSError, subprocess.TimeoutExpired):
        return None
    finally:
        sorveglia.cancel()
        p.stdout.close()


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


def analizza_stagione(file, durate, stop=None, avanzamento=None):
    """[file] degli episodi in ordine: {percorso: [segmenti]} per quelli confrontati. Meno di due episodi non bastano."""
    fuori = {}
    file = [p for p in file if durate.get(p, 0) >= 300]
    if len(file) < 2:
        return fuori
    teste, code, inizio_coda = {}, {}, {}
    for n, p in enumerate(file):
        if stop is not None and stop.is_set():
            return {}
        if avanzamento:
            avanzamento(n, len(file))
        teste[p] = impronta(p, 0, min(TESTA, durate[p] * .4), stop)
        inizio_coda[p] = max(durate[p] * .6, durate[p] - CODA)
        code[p] = impronta(p, inizio_coda[p], CODA, stop)
    for n, p in enumerate(file):
        if stop is not None and stop.is_set():
            return {}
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


def lavora(analisi, stop=None, avanzamento=None, massimo=None):
    """Guarda le stagioni nuove, una alla volta; si può fermare in ogni momento e riprende dopo. Ritorna quante ne ha finite."""
    fatte = 0
    for nome, st, file in da_fare(analisi)[:massimo]:
        if stop is not None and stop.is_set():
            break
        if avanzamento:
            avanzamento(nome, st)
        durate = {}
        for p in file:
            c, durate[p] = _guarda(p)
            if c and noti(p) is None:
                ricorda(p, c, "capitoli")
        # Con stagioni lunghissime si confronta a gruppi di episodi vicini.
        for n in range(0, len(file), 12):
            gruppo = file[n:n + 12] if len(file) - n > 1 or n == 0 else file[n - 1:]
            if all(noti(p) is not None for p in gruppo):
                continue
            esito = analizza_stagione(gruppo, durate, stop)
            if stop is not None and stop.is_set():
                return fatte
            for p in gruppo:
                if noti(p) is None:
                    ricorda(p, esito.get(p, []), "audio")
        fatte += 1
    return fatte
