"""Sigla, riassunto e titoli di coda trovati da MyCinema.

Tre fonti, dalla più sicura: i capitoli scritti nel file, quelli copiati da Jellyfin fino alla beta 30 e il confronto
dell'audio: in una stagione la sigla è lo stesso suono in punti vicini di episodi diversi. FFmpeg calcola un'impronta
dell'audio (Chromaprint), qui si cerca il tratto uguale più lungo.
Un film non ha altri episodi con cui confrontarlo: i suoi titoli di coda si riconoscono dalle immagini. Su fondo nero basta
quello; su fondo colorato o animato (Marvel) si cercano le righe di nomi, prima fitte, poi i cartelli che le precedono.
Quello che viene solo dalle righe fa comparire il pulsante ma non dice che il film è finito («sicuro», si veda [inizio_sicuro])."""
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
VERSIONE = 2                    # 2: titoli di coda su qualunque fondo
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


# --------------------------------------------------------------------------- la sigla già sentita
# Gli episodi visti si cancellano: spesso ne resta uno solo e non c'è con chi confrontarlo. Di ogni stagione si tiene il suono
# della sigla e della coda trovate insieme agli altri episodi (pochi kB, solo l'impronta: da lì l'audio non si riascolta).
STAGIONI = 400


def _file_suoni():
    return os.path.join(android.cartella_dati(), "sigle_note.json")


def _chiave_stagione(nome, stagione):
    from core import catalogo
    return f"{catalogo.chiave(nome)}|{int(stagione)}"


def _suoni():
    from core import registri
    try:
        d = registri.leggi(_file_suoni(), dict)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def suoni_noti(nome, stagione):
    """{"sigla": impronta, "coda": impronta} della stagione, quello che c'è."""
    import base64
    import numpy as np
    fuori = {}
    voce = _suoni().get(_chiave_stagione(nome, stagione))
    for tipo in ("sigla", "coda"):
        try:
            dati = base64.b64decode(voce[tipo], validate=True)
            fuori[tipo] = np.frombuffer(dati[:len(dati) // 4 * 4], dtype="<u4")
        except (TypeError, KeyError, ValueError):
            pass
    return fuori


def ricorda_suoni(nome, stagione, suoni):
    import base64
    from core import registri
    if not suoni:
        return
    with _blocco:
        voci = _suoni()
        k = _chiave_stagione(nome, stagione)
        voce = dict(voci.pop(k, None) or {})
        voce.update({t: base64.b64encode(x.astype("<u4").tobytes()).decode() for t, x in suoni.items()})
        voci[k] = voce   # in fondo: le più vecchie escono per prime
        while len(voci) > STAGIONI:
            voci.pop(next(iter(voci)))
        registri.scrivi(_file_suoni(), voci)


def _tratto(tipo, durata):
    """(da, quanto) si ascolta di un episodio per la sigla o per la coda."""
    return (0, min(TESTA, durata * .4)) if tipo == "sigla" else (max(durata * .6, durata - CODA), CODA)


def con_i_suoni(percorso, durata, segmenti, suoni, cache, stop=None, ritmo=None):
    """Aggiunge a [segmenti] quello che si riconosce dai suoni della stagione; None se non si è potuto ascoltare."""
    fuori = list(segmenti)
    for tipo, noto in suoni.items():
        if durata < 300 or any(s["tipo"] == tipo for s in fuori):
            continue
        da, quanto = _tratto(tipo, durata)
        sentito = cache.leggi(percorso, da, quanto, stop, ritmo)
        if sentito is None:
            return None
        r = comune(sentito, noto)
        if r and r[2] >= .7 * len(noto) * PASSO:
            fuori.append({"tipo": tipo, "inizio": round(da + r[0], 2), "fine": round(min(durata, da + r[0] + r[2]), 2)})
            if tipo == "coda":
                fuori[-1]["sicuro"] = None   # riconosciuta da sola, senza altri episodi d'accordo: solo per il pulsante
    return fuori


def _suoni_di(esito, durate, cache, stop=None, ritmo=None):
    """Le impronte della sigla e della coda appena trovate, dall'episodio in cui durano di più."""
    fuori = {}
    for tipo in ("sigla", "coda"):
        trovati = [(s["fine"] - s["inizio"], p, s) for p, segmenti in esito.items() for s in segmenti if s["tipo"] == tipo]
        if trovati:
            _lungo, p, s = max(trovati, key=lambda x: x[0])
            da, quanto = _tratto(tipo, durate[p])
            suono = cache.leggi(p, da, quanto, stop, ritmo)
            if suono is not None:
                fuori[tipo] = suono[round((s["inizio"] - da) / PASSO):round((s["fine"] - da) / PASSO)]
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
    """Le stagioni con almeno un episodio mai guardato, le più nuove per prime: [(serie, stagione, [file])]. Uno da solo vale se la sigla è già nota."""
    fuori = []
    for s in analisi or []:
        for st, episodi in (s.get("locale") or {}).items():
            file = [p for _, p in sorted(episodi.items()) if isinstance(p, str) and os.path.isfile(p)]
            nuovi = [p for p in file if noti(p) is None]
            if nuovi and (len(file) > 1 or suoni_noti(s["nome"], st)):
                fuori.append((max(os.path.getmtime(p) for p in nuovi), s["nome"], st, file))
    return [(nome, st, file) for _, nome, st, file in sorted(fuori, key=lambda x: -x[0])]


def suono_condiviso(estratti, segnati):
    """Il suono che torna in più episodi, con i bordi su cui sono d'accordo in più; None se non lo dicono almeno tre.
    [estratti]: {percorso: impronta}; [segnati]: {percorso: (inizio, fine)} nell'impronta, per partire da quello che si conosce."""
    import numpy as np
    chi = [p for p, x in estratti.items() if x is not None]
    if len(chi) < 3:
        return None
    tratti = [(p, *segnati[p]) for p in chi if p in segnati]
    tratti += [(p, r[0], r[0] + r[2]) for p, q in zip(chi, chi[1:]) if (r := comune(estratti[p], estratti[q]))]
    migliore = None
    for p, inizio, fine in tratti:
        suono = estratti[p][max(0, round(inizio / PASSO)):round(fine / PASSO)]
        uguali = [r for q in chi if q != p and (r := comune(estratti[q], suono))]
        punti = sum(r[2] for r in uguali)
        if len(uguali) >= 2 and (migliore is None or punti > migliore[0]):
            da, a = np.median([r[1] for r in uguali]), np.median([r[1] + r[2] for r in uguali])
            migliore = (punti, suono[round(da / PASSO):round(a / PASSO)])
    return migliore[1] if migliore and len(migliore[1]) * PASSO >= CORTA else None


def _ricontrolla(file, prima, da_vedere, cache, stop, ritmo, continua):
    """I tempi già segnati degli episodi [da_vedere] messi a confronto con tutta la stagione: ({percorso: [segmenti]} da correggere, suoni).
    Si corregge solo con almeno tre episodi d'accordo; chi ha un'altra sigla resta com'è. None se ci si è fermati prima della fine."""
    corretti, suoni, durate = {}, {}, {}
    for p in file:
        if not continua():
            return None
        durate[p] = _guarda(p, stop, ritmo)[1]
    for tipo in ("sigla", "coda"):
        estratti, segnati = {}, {}
        for p in file:
            if durate[p] < 300:
                continue
            if not continua():
                return None
            da, quanto = _tratto(tipo, durate[p])
            estratti[p] = cache.leggi(p, da, quanto, stop, ritmo)
            for s in prima[p]:
                if s["tipo"] == tipo and da <= s["inizio"] and CORTA <= s["fine"] - s["inizio"] <= LUNGA:
                    segnati[p] = (s["inizio"] - da, s["fine"] - da)
        if not continua():
            return None
        suono = suono_condiviso(estratti, segnati)
        if suono is None:
            continue
        suoni[tipo] = suono
        for p in estratti:
            vecchio = next((s for s in prima[p] if s["tipo"] == tipo), None)
            if vecchio is None or p not in da_vedere or (_voce(p)[1] or {}).get("fonte", "audio") != "audio" or estratti[p] is None:
                continue
            r = comune(estratti[p], suono)
            if not r or r[2] < .7 * len(suono) * PASSO:
                continue
            da = _tratto(tipo, durate[p])[0]
            inizio, fine = round(da + r[0], 2), round(min(durate[p], da + r[0] + r[2]), 2)
            if abs(inizio - vecchio["inizio"]) > SCARTO or abs(fine - vecchio["fine"]) > SCARTO:
                corretti[p] = [{"tipo": tipo, "inizio": inizio, "fine": fine} if s is vecchio else s for s in corretti.get(p, prima[p])]
    return corretti, suoni


def da_migliorare(analisi):
    """Le stagioni guardate prima della beta 38: [(serie, stagione, [file])]. I tempi già segnati restano, si completano soltanto."""
    fuori = []
    for s in analisi or []:
        for st, episodi in (s.get("locale") or {}).items():
            file = [p for _, p in sorted(episodi.items()) if isinstance(p, str) and (v := _voce(p)[1]) and v.get("v", 1) < VERSIONE and os.path.isfile(p)]
            if file:
                fuori.append((s["nome"], st, file))
    return fuori


def migliora(analisi, stop=None, avanzamento=None, massimo=None, ritmo=None, cache=None, avanti=None, da_vedere=()):
    """Impara la sigla e la coda di ogni stagione dagli episodi già segnati e la cerca in quelli dove manca. Ritorna quante stagioni.
    I tempi già segnati si ricontrollano soltanto negli episodi [da_vedere]."""
    fatte = 0
    cache = cache if cache is not None else Impronte()

    def continua():
        return not (stop is not None and stop.is_set()) and (avanti is None or avanti())
    for nome, st, file in da_migliorare(analisi)[:massimo]:
        if not continua():
            break
        if avanzamento:
            avanzamento(nome, st)
        prima = {p: noti(p) or [] for p in file}
        for n in range(0, len(file), 12):
            gruppo = file[n:n + 12] if len(file) - n > 2 or n == 0 else file[max(0, len(file) - 3):]
            if len(gruppo) < 3 or not any(p in da_vedere and prima[p] for p in gruppo):
                continue
            esito = _ricontrolla(gruppo, prima, da_vedere, cache, stop, ritmo, continua)
            if esito is None:
                return fatte
            prima.update(esito[0])
            ricorda_suoni(nome, st, esito[1])
        suoni = suoni_noti(nome, st)
        for tipo in ("sigla", "coda"):
            # Basta un episodio: quello con il tratto più lungo tra quelli che si ascoltano davvero.
            for _lungo, p, s in sorted(((s["fine"] - s["inizio"], p, s) for p in file for s in prima[p] if s["tipo"] == tipo), key=lambda x: -x[0]):
                if tipo in suoni or not CORTA <= _lungo <= LUNGA:
                    continue
                if not continua():
                    return fatte
                durata = _guarda(p, stop, ritmo)[1]
                da, quanto = _tratto(tipo, durata)
                if durata >= 300 and da <= s["inizio"] and s["fine"] <= da + quanto:
                    nuovi = _suoni_di({p: [s]}, {p: durata}, cache, stop, ritmo)
                    ricorda_suoni(nome, st, nuovi)
                    suoni.update(nuovi)
        for p in file:
            if not continua():
                return fatte
            completo, firma = prima[p], _firma_lavoro(p)
            if any(all(s["tipo"] != tipo for s in completo) for tipo in suoni):
                completo = con_i_suoni(p, _guarda(p, stop, ritmo)[1], completo, suoni, cache, stop, ritmo) or completo
            if stop is not None and stop.is_set():
                return fatte
            if firma is not None and _firma_lavoro(p) == firma:
                ricorda(p, completo, (_voce(p)[1] or {}).get("fonte", "audio"))
        fatte += 1
    return fatte


def lavora(analisi, stop=None, avanzamento=None, massimo=None, ritmo=None, cache=None, avanti=None):
    """Guarda le stagioni nuove, un gruppo alla volta; il budget si verifica tra estrazioni."""
    fatte = 0
    cache = cache if cache is not None else Impronte()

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
            ricorda_suoni(nome, st, _suoni_di(esito, durate, cache, stop, ritmo))
            suoni = suoni_noti(nome, st)
            for p in gruppo:
                if noti(p) is None and durate[p] > 0:
                    completo = con_i_suoni(p, durate[p], esito.get(p, []), suoni, cache, stop, ritmo)
                    if completo is not None:
                        esito[p] = completo
            if stop is not None and stop.is_set():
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
SCARTO = 4                      # secondi: sotto, un tempo ricontrollato è quello che c'era già
SCARTO_FILM = 12                # le immagini sono meno precise del suono
FILA = 45                       # scritte su nero più brevi di così non sono titoli di coda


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


# Titoli su qualunque fondo: contano le righe di lettere, non il colore dietro.
QUADRO = (640, 360)
FITTE = 8                       # righe nello stesso quadro: nelle scene succede per un attimo, nei titoli per minuti
PRIMA = 8 * 60                  # quanto si guarda con attenzione prima dei nomi fitti: cartelli animati e scena in mezzo


def _quadri(percorso, da, quanto, attento, stop=None, ritmo=None):
    """I quadri in grigio di un tratto: uno ogni [OGNI] secondi dai fotogrammi chiave, oppure ([attento]) due al secondo."""
    import numpy as np
    ffmpeg = controllo_file._strumento("ffmpeg")
    if not ffmpeg:
        return None
    largo, alto = QUADRO
    salta = ["-skip_frame", "noref", "-skip_loop_filter", "all"] if attento else ["-skip_frame", "nokey"]
    dati = _leggi_binario([ffmpeg, "-v", "error", "-nostdin", "-threads", "2", "-filter_threads", "1", *salta,
                         "-ss", f"{da:.2f}", "-t", f"{quanto:.2f}", "-i", percorso, "-map", "0:v:0", "-an", "-sn",
                         "-vf", f"fps={2 if attento else f'1/{OGNI}'}:round=down,scale={largo}:{alto}:flags=area,format=gray",
                         "-f", "rawvideo", "-"], 1200, stop, ritmo)
    if dati is None:
        return None
    n = len(dati) // (largo * alto)
    return np.frombuffer(dati[:n * largo * alto], dtype=np.uint8).reshape(n, alto, largo)


def _righe(tratti, unisci, alte, minima):
    """Le altezze a cui stanno righe di lettere: tanti stacchi tra segno e vuoto, larghe più che alte, né piene né vuote."""
    import cv2
    import numpy as np
    unite = cv2.morphologyEx(tratti, cv2.MORPH_CLOSE, np.ones((1, unisci), np.uint8))
    _n, _e, pezzi, _c = cv2.connectedComponentsWithStats(unite, connectivity=4)
    fuori = set()
    for x, y, w, h, area in pezzi[1:].tolist():
        if not (alte[0] <= h <= alte[1] and w >= max(minima, 3 * h) and area >= .5 * w * h):
            continue
        z = tratti[y:y + h, x:x + w]
        stacchi = np.sort(np.count_nonzero(np.diff(z.astype(np.int8), axis=1), axis=1))[h // 2]
        if stacchi >= max(8, 1.2 * w / h) and .15 <= z.mean() <= .7:
            fuori.add((x // 160, (y + h // 2) // 6))
    return fuori


def righe_fitte(quadro):
    """Quante righe di lettere ci sono in un quadro, chiare o scure."""
    import cv2
    import numpy as np
    nucleo = np.ones((7, 9), np.uint8)
    return max(len(_righe((cv2.morphologyEx(quadro, come, nucleo) > 45).astype(np.uint8), 9, (3, 26), 14))
               for come in (cv2.MORPH_TOPHAT, cv2.MORPH_BLACKHAT))


def righe_ferme(tre):
    """Righe di lettere rimaste ferme per tre quadri (un secondo), mentre dietro lo sfondo può muoversi."""
    import cv2
    import numpy as np
    sotto, sopra = tre.min(0), tre.max(0)
    fermo = cv2.subtract(sopra, sotto) < 45
    nucleo, migliori = np.ones((9, 15), np.uint8), 0
    for tratti in (cv2.morphologyEx(sotto, cv2.MORPH_TOPHAT, nucleo), cv2.morphologyEx(sopra, cv2.MORPH_BLACKHAT, nucleo)):
        b = ((tratti > 40) & fermo).astype(np.uint8)
        b[int(len(b) * .76):] = 0   # lì stanno i sottotitoli impressi nel video
        migliori = max(migliori, len(_righe(b, 9, (4, 40), 24) | _righe(b, 17, (4, 40), 24)))
    return migliori


def tratti_fitti(conti, passo=OGNI):
    """[(da, a)] in secondi: i tratti lunghi con tante righe, senza contare i vuoti brevi."""
    fuori, i, n = [], 0, len(conti)
    while i < n:
        if conti[i] < FITTE:
            i += 1
            continue
        ultimo = i
        for j in range(i, n):
            if conti[j] >= FITTE:
                ultimo = j
            elif (j - ultimo) * passo > 10:
                break
        if (ultimo + 1 - i) * passo >= FILA and sum(c >= FITTE for c in conti[i:ultimo + 1]) >= .6 * (ultimo + 1 - i):
            fuori.append((i * passo, (ultimo + 1) * passo))
        i = ultimo + 1
    return fuori


def tratti_cartelli(conti):
    """[(da, a)] in secondi, con un conto al secondo: cartelli uno dopo l'altro. Un'insegna o un libro in una scena non bastano."""
    import numpy as np
    c = np.asarray(conti)
    if len(c) < 15:
        return []
    una, due = (np.convolve(c >= k, np.ones(15), "same") / 15 for k in (1, 2))
    dentro = np.flatnonzero((una >= .5) & (due >= .3))
    fuori = []
    for pezzo in np.split(dentro, np.flatnonzero(np.diff(dentro) > 12) + 1) if len(dentro) else []:
        segni = pezzo[0] + np.flatnonzero(c[pezzo[0]:pezzo[-1] + 1] >= 1)
        if len(segni):
            fuori.append((int(segni[0]), int(segni[-1]) + 1))
    return fuori


def titoli_film(percorso, durata, stop=None, ritmo=None, avanti=None, gia=()):
    """I titoli di coda di un film, su qualunque fondo; None se non si è potuto guardare.
    [gia]: quelli su nero già trovati da una versione precedente. Se arrivano in fondo al film si guarda solo quello che viene prima.
    Un tratto già segnato non sparisce, non si accorcia e non si ritocca di pochi secondi: cambia solo se accanto ci sono altri titoli per almeno [FILA] secondi."""
    import cv2
    import numpy as np

    def leggi(da, a, pezzo, attento):
        for x in np.arange(da, a, pezzo):
            if (stop is not None and stop.is_set()) or (avanti is not None and not avanti()):
                return
            yield float(x), _quadri(percorso, float(x), min(pezzo, a - float(x)), attento, stop, ritmo)

    inizio = durata - min(25 * 60, durata * .25)
    segnati = [s for s in gia if s["tipo"] == "coda" and s["inizio"] < s["fine"] <= durata + 2]
    neri = [s for s in segnati if inizio <= s["inizio"]]
    if not neri or durata - max(s["fine"] for s in neri) > 60:   # dopo c'è una scena, o titoli che non si vedevano
        neri = None
    piccoli, conti, attesi = [], [], len(np.arange(inizio, durata, 300))
    for n, (da, q) in enumerate(leggi(inizio, durata, 300, False) if neri is None else (), 1):
        if q is None:
            return None
        # Ogni pezzo occupa il suo posto anche se il video finisce un po' prima del file.
        posti = round(min(300, durata - da) / OGNI)
        q = q[:posti]
        alto = QUADRO[1]
        piccoli += [cv2.resize(x[int(alto * .15):int(alto * .85)], LATO, interpolation=cv2.INTER_AREA) for x in q]
        conti += [righe_fitte(x) for x in q]
        if n < attesi and len(q) < posti:
            piccoli += [np.full(LATO[::-1], 255, np.uint8)] * (posti - len(q))
            conti += [0] * (posti - len(q))
    if (neri is None and not conti) or (stop is not None and stop.is_set()) or (avanti is not None and not avanti()):
        return None
    if neri is None:
        # Un fondo nero senza neanche una riga di nomi è una scena buia, non i titoli.
        neri = [s for s in titoli_su_nero(np.array(piccoli), inizio, durata)
                if np.mean([c > 0 for c in conti[int((s["inizio"] - inizio) / OGNI):int((s["fine"] - inizio) / OGNI)]] or [1]) >= .1]
    tratti = [[inizio + a, inizio + b] for a, b in tratti_fitti(conti)] + [[s["inizio"], s["fine"]] for s in neri]
    if not tratti:
        return segnati
    primo = min(t[0] for t in tratti)
    da = max(durata * .5, primo - PRIMA)
    ferme = []
    for x, q in leggi(da, primo, 120, True):
        if q is None:
            return None
        # I nomi che scorrono su un fondo colorato non stanno fermi, ma sono tanti.
        ferme += [max(righe_ferme(q[i:i + 3]), 2 * (righe_fitte(q[i + 1]) >= FITTE)) for i in range(0, len(q) - 2, 2)]
        ferme += [0] * (round(x - da + min(120, primo - x)) - len(ferme))
    if (stop is not None and stop.is_set()) or (avanti is not None and not avanti()):
        return None
    for a, b in tratti_cartelli(ferme):
        # Attaccati ai nomi fitti sono lo stesso tratto; prima di una scena devono reggersi da soli.
        if primo - (da + b) <= 15 and b - a >= 6:
            tratti.append([da + a, primo])
        elif b - a >= FILA:
            tratti.append([da + a, da + b])
    fuori = []
    for a, b in sorted(tratti):
        if fuori and a - fuori[-1][1] <= 4:
            fuori[-1][1] = max(b, fuori[-1][1])
        else:
            fuori.append([a, b])
    for t in fuori:
        # Un fotogramma chiave ogni dieci secondi allungherebbe i titoli dentro la scena che viene dopo: la fine si guarda da vicino.
        if durata - t[1] < 8:
            continue
        da = max(t[0], t[1] - 20)
        for x, q in leggi(da, t[1] + 2, 30, True):
            if q is None:
                return None
            segni = [n for n, i in enumerate(range(0, len(q) - 2, 2)) if max(righe_fitte(q[i + 1]), righe_ferme(q[i:i + 3])) >= 2]
            if segni:
                t[1] = min(t[1], x + segni[-1] + 1)
    for s in segnati:
        dentro = [t for t in fuori if t[0] < s["fine"] and s["inizio"] < t[1]]
        a, b = (min(t[0] for t in dentro), max(t[1] for t in dentro)) if dentro else (s["inizio"], s["fine"])
        fuori = [t for t in fuori if t not in dentro]
        fuori.append([a if s["inizio"] - a >= FILA else s["inizio"], b if b - s["fine"] >= FILA else s["fine"]])
    fuori.sort()
    neri = neri + segnati
    return [{"tipo": "coda", "inizio": round(a, 2), "fine": round(durata if durata - b < 8 else b, 2),
             "sicuro": min((s["inizio"] for s in neri if a <= s["inizio"] < b), default=None)} for a, b in fuori]


def inizio_sicuro(segmento):
    """Da dove si può dire che il titolo è finito (e quindi, più avanti, cancellabile); None se il tratto vale solo per il pulsante."""
    return segmento.get("sicuro") if "sicuro" in segmento else segmento["inizio"]


def film_da_fare(film):
    """[(titolo, anno, percorso)]: i film mai guardati, o guardati prima della beta 38 quando si cercava solo il nero; i più nuovi per primi."""
    file = [p for p in {f[2] for f in film or []} if isinstance(p, str) and os.path.isfile(p) and _da_guardare(p)]
    return sorted(file, key=os.path.getmtime, reverse=True)


def _voce(percorso):
    k = _chiave(percorso)
    with _blocco:
        return k, _registro().get(k) if k else None


def _da_guardare(percorso):
    k, voce = _voce(percorso)
    return k is not None and (voce is None or voce.get("fonte") == "immagini" and voce.get("v", 1) < VERSIONE)


def _confronta(vecchi, nuovi):
    """Un film ancora da vedere si riguarda da capo: dove il tempo di prima è confermato resta quello, altrimenti vale il nuovo."""
    return [next((v | {"sicuro": n["sicuro"] and v["inizio"]} for v in vecchi if v["tipo"] == "coda" and abs(v["inizio"] - n["inizio"]) <= SCARTO_FILM
                  and abs(v["fine"] - n["fine"]) <= SCARTO_FILM), n) for n in nuovi]


def lavora_film(film, stop=None, avanzamento=None, massimo=None, ritmo=None, avanti=None, da_vedere=()):
    """Cerca i titoli di coda dei film nuovi, uno alla volta. Ritorna quanti ne ha guardati.
    Di quelli già guardati da una versione precedente si ricontrollano da capo solo i film [da_vedere]."""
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
                vecchi = noti(p) or []
                coda = titoli_film(p, durata, stop, ritmo, avanti, () if p in da_vedere else vecchi)
                if stop is not None and stop.is_set():
                    break
                if coda is None:
                    continue
                trovati = trovati + (_confronta(vecchi, coda) if p in da_vedere else coda)
        if firma is None or _firma_lavoro(p) != firma or (stop is not None and stop.is_set()):
            continue
        ricorda(p, trovati, fonte)
        fatti += 1
    return fatti
