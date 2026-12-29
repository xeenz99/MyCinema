"""Quanto pesa un video da mandare in rete, quanto regge il collegamento e quanta scorta serve per non scattare.

Ogni file si legge per intero una volta sola, quando entra in libreria o appena il PC è libero: peso medio, tratti pesanti e
difetti. La velocità vera di ogni dispositivo si misura mentre guarda. I video non si toccano mai."""
import collections
import json
import logging
import math
import os
import queue
import subprocess
import threading
import time

from core import android, controllo_file, registri

PASSO = 5              # secondi di film per ogni misura
VERSIONE = 1
ATTESA_AVVIO = 8       # secondi che si aspettano volentieri prima che il film parta
SCORTE = (0, 45)       # secondi: 0 lascia quella del lettore
_blocco = threading.RLock()
_letti = None
_dischi = {}
_BASSA = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0) | controllo_file.NO_WINDOW


def _file():
    return os.path.join(android.cartella_dati(), "pesi.json")


def _registro():
    """Si usa con _blocco preso."""
    global _letti
    if _letti is None or _letti[0] != _file():
        d = {}
        try:
            with open(_file(), encoding="utf-8") as f:
                d = json.load(f)
        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            logging.exception("peso: registro non leggibile, si rifà")
        d = d if isinstance(d, dict) else {}
        _letti = (_file(), {k: d[k] if isinstance(d.get(k), dict) else {} for k in ("video", "reti", "scatti", "cartelli")})
    return _letti[1]


def _salva():
    tmp = _file() + ".tmp"
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(_registro(), f, ensure_ascii=False)
    registri.sostituisci(tmp, _file())


def _chiave(percorso):
    return os.path.normcase(os.path.abspath(percorso))


def _firme(percorso):
    st = os.stat(percorso)
    return [st.st_mtime_ns, st.st_size], [st.st_dev, st.st_ino, st.st_ctime_ns]


def _firma(percorso):
    return _firme(percorso)[0]


def _corrente(v, percorso):
    if not v or v.get("versione") != VERSIONE:
        return False
    firma, identita = _firme(percorso)
    # Legacy entries remain usable; upgrade the identity on the next real
    # analysis, not by forcing a library-wide reread after an update.
    return v.get("firma") == firma and ("identita" not in v or v["identita"] == identita)


def _firma_avviso(v):
    firma, identita = v.get("firma"), v.get("identita", [])
    if not isinstance(firma, list) or not isinstance(identita, list):
        return ()
    return tuple(firma) + tuple(identita)


# --------------------------------------------------------------------------- analisi del file
def misura(righe):
    """Righe «pts,dts,byte» dei pacchetti → {"medio", "picco", "durata", "tratti"}: Mbit/s, e i tratti pesanti [da, a, Mbit/s]."""
    conti = collections.Counter()
    for riga in righe:
        campi = riga.strip().split(",")
        try:
            quando = campi[0] if campi[0] != "N/A" else campi[1]
            secondi, byte = float(quando), int(campi[2])
            if not math.isfinite(secondi) or byte <= 0:
                continue
            conti[int(max(0.0, secondi) // PASSO)] += byte
        except (ValueError, IndexError, OverflowError):
            continue
    if not conti:
        return None
    # Empty time buckets contribute zero to the mean but must not be allocated.
    # A damaged timestamp or a long gap must not turn a packet scan into a
    # huge list of empty entries.
    durata = (max(conti) + 1) * PASSO
    curva = [(i, n * 8 / PASSO / 1e6) for i, n in sorted(conti.items())]
    medio, tratti = sum(v for _, v in curva) / (durata // PASSO), []
    for i, v in curva:
        if v < medio * 1.5:
            continue
        if tratti and tratti[-1][1] == i * PASSO:
            tratti[-1][1:] = [(i + 1) * PASSO, max(tratti[-1][2], round(v, 1))]
        else:
            tratti.append([i * PASSO, (i + 1) * PASSO, round(v, 1)])
    pesanti = sorted(sorted(tratti, key=lambda t: -t[2])[:20])
    return {"medio": round(medio, 1), "picco": round(max(v for _, v in curva), 1), "durata": durata, "tratti": pesanti}


def analizza(percorso, stop=None, ritmo=None):
    """Legge tutto il file. {"medio", "picco", "durata", "tratti", "difetto"}; None se fermato prima della fine."""
    from core import coordinatore
    if stop is not None and stop.is_set():
        return None
    blocchi = ritmo.blocchi(percorso) if ritmo is not None else None
    if blocchi is not None and not blocchi.prima():
        return None
    info = controllo_file.leggi(percorso)
    if stop is not None and stop.is_set():
        return None
    p = subprocess.Popen([controllo_file._strumento("ffprobe"), "-v", "error", "-show_entries", "packet=pts_time,dts_time,size", "-of", "csv=p=0", percorso],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", creationflags=_BASSA)
    errori = collections.deque(maxlen=5)
    lettore = threading.Thread(target=lambda: errori.extend(p.stderr), daemon=True)
    lettore.start()

    lettura_completa = False

    def righe():
        nonlocal lettura_completa
        letti = n = 0
        inizio = time.monotonic()
        for riga in p.stdout:
            if stop is not None and stop.is_set():
                return
            yield riga
            if blocchi is not None:
                try:
                    letti += max(0, int(riga.strip().split(",")[2]))
                except (ValueError, IndexError):
                    pass
                n += 1
                if n >= 128 or letti >= blocchi.dimensione_blocco():
                    blocchi.dopo(letti, 0, 0, time.monotonic() - inizio)
                    if not blocchi.prima():
                        return
                    letti = n = 0
                    inizio = time.monotonic()
        lettura_completa = True
    try:
        with coordinatore.sorveglia_analisi(p, stop, ritmo):
            esito = misura(righe())
            if not lettura_completa or (stop is not None and stop.is_set()):
                return None
            codice = p.wait(30)
    finally:
        lettore.join(5)
        p.stdout.close()
        p.stderr.close()
    durata = (info.get("durata") or 0) * 60
    difetto = ""
    if codice != 0 and not errori:
        # A silent abnormal exit is not evidence that the file is corrupt,
        # nor that the measured packets represent the entire file.
        return {"medio": 0, "picco": 0, "durata": 0, "tratti": [], "difetto": "illeggibile"}
    if esito is None:
        difetto = "vuoto"
    elif durata and esito["durata"] < durata * .97 - PASSO:
        difetto = "incompleto"   # il film finisce prima di quanto dichiara
    elif errori:
        difetto = "rovinato"
        logging.info("peso: errori di lettura (%s)", errori[0].strip()[:200])
    elif not info.get("audio"):
        difetto = "muto"
    return dict(esito or {"medio": 0, "picco": 0, "durata": 0, "tratti": []}, difetto=difetto)


def noto(percorso):
    """L'analisi già fatta di questo file, None se manca o se il file è cambiato."""
    try:
        with _blocco:
            v = _registro()["video"].get(_chiave(percorso))
        return v if _corrente(v, percorso) else None
    except OSError:
        return None


def da_fare(percorsi):
    """I file ancora da analizzare, nell'ordine dato."""
    with _blocco:
        video = dict(_registro()["video"])
    fuori = []
    for p in percorsi:
        try:
            v = video.get(_chiave(p))
            if not _corrente(v, p):
                fuori.append(p)
        except OSError:
            continue
    return fuori


def lavora(percorsi, stop=None, avanti=None, avanzamento=None, ritmo=None):
    """Un file alla volta finché avanti() dice di sì. Restituisce [(percorso, difetto)] dei file con un problema."""
    guasti = []
    for p in da_fare(percorsi):
        if stop is not None and stop.is_set() or avanti is not None and not avanti():
            break
        if avanzamento:
            avanzamento(p)
        try:
            firma, identita = _firme(p)
            esito = analizza(p, stop, ritmo) if ritmo is not None else analizza(p, stop)
            if esito is None:
                break
            if _firme(p) != (firma, identita):   # sta ancora arrivando o è stato sostituito
                continue
        except OSError:
            continue
        except Exception as exc:
            if stop is not None and stop.is_set():
                break
            logging.info("peso: file non letto (%s)", type(exc).__name__)
            esito = {"medio": 0, "picco": 0, "durata": 0, "tratti": [], "difetto": "illeggibile"}
        if stop is not None and stop.is_set():
            break
        try:
            if _firme(p) != (firma, identita):
                continue
        except OSError:
            continue
        with _blocco:
            d = _registro()
            d["video"][_chiave(p)] = dict(esito, firma=firma, identita=identita, versione=VERSIONE,
                                          avviso_in_attesa=bool(esito["difetto"]))
            _salva()
        if esito["difetto"]:
            guasti.append((p, esito["difetto"]))
    return guasti


def difetto_grave(percorso):
    """Known packet-analysis fault for the current version; silence alone is not corruption."""
    v = noto(percorso) or {}
    difetto = v.get("difetto")
    return difetto if difetto in ("vuoto", "incompleto", "rovinato") else ""


def avviso_attuale(percorso, firma, difetto):
    """Check that the pending fault still belongs to this file version."""
    v = noto(percorso)
    return bool(v and v.get("avviso_in_attesa") is True
                and _firma_avviso(v) == tuple(firma) and v.get("difetto") == difetto)


def avvisi_pendenti(percorsi, massimo=3):
    """Bound notifications per round; leave the remainder in the existing registry."""
    if massimo <= 0:
        return []
    with _blocco:
        video = dict(_registro()["video"])
    fuori, visti = [], set()
    for p in percorsi:
        k = _chiave(p)
        if k in visti:
            continue
        visti.add(k)
        v = video.get(k) or {}
        if not v.get("avviso_in_attesa") or not v.get("difetto") or not v.get("firma"):
            continue
        firma, difetto = _firma_avviso(v), v["difetto"]
        if avviso_attuale(p, firma, difetto):
            fuori.append((p, firma, difetto))
            if len(fuori) >= massimo:
                break
    return fuori


def conferma_avvisi(avvisi):
    """Acknowledge only delivered versions; persist together, never acknowledge a new analysis."""
    with _blocco:
        modificati = []
        for p, firma, difetto in avvisi:
            if avviso_attuale(p, firma, difetto):
                v = _registro()["video"][_chiave(p)]
                v["avviso_in_attesa"] = False
                modificati.append(v)
        if modificati:
            try:
                _salva()
            except BaseException:
                for v in modificati:
                    v["avviso_in_attesa"] = True
                raise


def togli_persi():
    """I file che non ci sono più; un disco staccato non cancella niente."""
    with _blocco:
        d = _registro()
        persi = [k for k in d["video"] if not os.path.exists(k) and os.path.isdir(os.path.dirname(os.path.dirname(k)))]
        for k in persi:
            d["video"].pop(k, None)
            d["scatti"].pop(k, None)
            d["cartelli"].pop(k, None)
        if persi:
            _salva()


# --------------------------------------------------------------------------- velocità vera del collegamento
class Misura:
    """La velocità migliore tenuta per qualche secondo da un dispositivo mentre riceve un file.

    Quando la sua scorta è piena il dispositivo rallenta da solo: contano solo i momenti in cui prende tutto quello che può."""
    TRATTO = 3.0
    MINIMO = 30_000_000

    def __init__(self, dispositivo, orologio=time.monotonic):
        self.dispositivo, self.orologio = str(dispositivo), orologio
        self.inizio, self.byte, self.totale, self.migliore = orologio(), 0, 0, 0.0

    def mandati(self, n):
        self.byte += n
        self.totale += n
        passati = self.orologio() - self.inizio
        if passati >= self.TRATTO:
            adesso = self.byte * 8 / passati / 1e6
            self.migliore = max(self.migliore, adesso)
            _adesso[self.dispositivo] = (adesso, time.monotonic())
            self.inizio, self.byte = self.orologio(), 0

    def fine(self):
        if self.totale < self.MINIMO or not self.migliore:
            return
        with _blocco:
            d = _registro()
            prima = d["reti"].get(self.dispositivo)
            _reti_ora[self.dispositivo] = (self.migliore, time.monotonic())
            d["reti"][self.dispositivo] = ([*(prima if isinstance(prima, list) else []), round(self.migliore, 1)])[-7:]
            _salva()


_adesso = {}          # dispositivo -> (Mbit/s dell'ultimo tratto, quando): quando la scorta è vuota è la velocità vera
_pezzi = {}           # dispositivo -> ultime velocità dei pezzi di un video preparato, già pronti sul disco
FRESCA = 30 * 60      # una misura più vecchia non decide più: si riprova con l'originale
QUALITA = ("auto", "originale", "12", "5", "2")   # scelta a mano: Mbit/s, circa 1080p, 720p e 480p


def pezzo(dispositivo, byte, secondi):
    """Un pezzo già pronto è arrivato al dispositivo: va veloce quanto la rete."""
    if byte >= 1_000_000 and secondi > .02:
        with _blocco:
            _pezzi.setdefault(str(dispositivo), collections.deque(maxlen=5)).append((byte * 8 / secondi / 1e6, time.monotonic()))


def velocita(dispositivo, eta=FRESCA):
    """Mbit/s misurati da poco, None se non si sa: allora si parte con l'originale."""
    ora = time.monotonic()
    with _blocco:
        v = sorted(x for x, quando in _pezzi.get(str(dispositivo), ()) if ora - quando < eta)
        a = _adesso.get(str(dispositivo))
        migliore = _reti_ora.get(str(dispositivo))
    if v:
        return v[len(v) // 2]
    if eta >= FRESCA:
        return migliore[0] if migliore and ora - migliore[1] < eta else None   # «adesso» può essere basso solo perché la scorta è piena
    return a[0] if a and ora - a[1] < eta else None


_reti_ora = {}


def _medio(percorso, durata):
    try:
        return (noto(percorso) or {}).get("medio") or (os.path.getsize(percorso) * 8 / durata / 1e6 if durata else 0)
    except OSError:
        return 0


def limite(percorso, dispositivo, durata=0, scelta="auto", ridotta=0):
    """A quanti Mbit/s preparare il video; None: il file com'è. La scelta a mano vince sempre; [ridotta]: l'ha appena chiesta chi guardava."""
    medio = _medio(percorso, durata)
    if scelta == "originale" or not medio:
        return None
    if scelta != "auto":
        return float(scelta) if medio > float(scelta) else None
    v = velocita(dispositivo)
    tetto = min(x for x in (ridotta or 1e9, v * .7 if v and v < medio * 1.1 else 1e9))
    return round(max(1.5, tetto), 1) if tetto < medio * .9 else None


def riduci(percorso, dispositivo, durata=0, attuale=0):
    """Il video si è fermato: a quanti Mbit/s continuare perché non succeda più. None se la colpa non è della rete, o se basta la scorta."""
    v, ora = velocita(dispositivo, 20), attuale or _medio(percorso, durata)
    if not v or not ora or in_affanno(20):   # ha aspettato il disco: una qualità più bassa non cambierebbe niente
        return None
    with _blocco:
        fermate = [x for x in _registro()["scatti"].get(_chiave(percorso)) or [] if time.time() - (x.get("quando") or 0) < 300]
    if v < ora * 1.05 or len(fermate) >= 2 and v < ora * 2:
        nuovo = round(max(1.5, min(v, ora) * .7), 1)
        return nuovo if nuovo < ora * .9 else None
    return None


def rete(dispositivo):
    """Mbit/s che questo dispositivo regge di solito, None se non si sa ancora."""
    with _blocco:
        v = _registro()["reti"].get(str(dispositivo))
    v = sorted(x for x in v or [] if isinstance(x, (int, float)))
    return v[len(v) // 2] if v else None


# --------------------------------------------------------------------------- disco
def _ssd(volume):
    """True se Windows dice che il disco non perde tempo a cercare (SSD), False se lo perde, None se non lo sa."""
    if os.name != "nt" or volume.startswith("\\\\"):
        return None
    import ctypes
    from ctypes import wintypes as w
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype = w.HANDLE
    k.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
    k.DeviceIoControl.argtypes = [w.HANDLE, w.DWORD, w.LPVOID, w.DWORD, w.LPVOID, w.DWORD, w.LPVOID, w.LPVOID]
    k.CloseHandle.argtypes = [w.HANDLE]
    h = k.CreateFileW("\\\\.\\" + volume.rstrip("\\/"), 0, 3, None, 3, 0, None)   # nessun accesso ai dati: non servono permessi
    if h in (None, w.HANDLE(-1).value):
        return None
    try:
        domanda, risposta, letti = (ctypes.c_ulong * 3)(7, 0, 0), (ctypes.c_ubyte * 12)(), w.DWORD()   # StorageDeviceSeekPenaltyProperty
        if not k.DeviceIoControl(h, 0x002D1400, domanda, 12, risposta, 12, ctypes.byref(letti), None) or letti.value < 9:
            return None
        return not risposta[8]
    finally:
        k.CloseHandle(h)


def disco(percorso):
    """"ssd", "hdd" o "" se non si sa (USB, rete): nel dubbio si tratta come un disco meccanico."""
    volume = os.path.splitdrive(os.path.abspath(percorso))[0]
    ora = time.monotonic()
    if volume not in _dischi or ora - _dischi[volume][1] > 3600:   # una lettera può passare a un altro disco
        try:
            v = _ssd(volume)
        except Exception:
            logging.debug("tipo di disco", exc_info=True)
            v = None
        _dischi[volume] = ("" if v is None else "ssd" if v else "hdd", ora)
    return _dischi[volume][0]


# --------------------------------------------------------------------------- scorta
def scatto(percorso, dispositivo, pos):
    """La scorta è finita mentre si guardava: la prossima volta questo film parte con più margine."""
    with _blocco:
        d = _registro()
        elenco = d["scatti"].setdefault(_chiave(percorso), [])
        elenco.append({"pos": round(float(pos), 1), "quando": round(time.time()), "dispositivo": str(dispositivo)[:60]})
        del elenco[:-20]
        _salva()


def scorta(percorso, dispositivo, durata=0, scelta="auto"):
    """Secondi di film da avere pronti prima di partire; 0 lascia la scorta normale del lettore."""
    if scelta == "normale":
        return 0
    v = noto(percorso)
    try:
        medio = (v or {}).get("medio") or (os.path.getsize(percorso) * 8 / durata / 1e6 if durata else 0)
    except OSError:
        medio = 0
    picco = (v or {}).get("picco") or medio * 1.8
    velocita = rete(dispositivo)
    with _blocco:
        scatti = _registro()["scatti"].get(_chiave(percorso)) or []
    # Gli scatti vicini nel tempo sono lo stesso episodio.
    episodi = len({int(x.get("quando") or 0) // 600 for x in scatti})
    if scelta == "grande":
        secondi = 30
    elif velocita:
        margine = velocita / max(picco, .1)
        secondi = 0 if margine >= 3 else 15 if margine >= 1.8 else 25 if margine >= 1.2 else 40
    else:
        secondi = 0 if picco < 25 else 15 if picco < 60 else 25
    secondi += 10 * min(episodi, 3)
    if velocita and medio:   # riempirla non deve far aspettare troppo
        secondi = min(secondi, max(10, ATTESA_AVVIO * velocita / medio))
    return int(max(SCORTE[0], min(SCORTE[1], secondi)))


# --------------------------------------------------------------------------- lettura anticipata
_affanno = -1e9


def in_affanno(secondi=3):
    """Un video ha appena dovuto aspettare il disco: chi copia file deve lasciargli il passo."""
    return time.monotonic() - _affanno < secondi


def segnala_lettura(durata):
    """Only source read delay, never the time spent sending to the client."""
    global _affanno
    if durata > .3:
        _affanno = time.monotonic()


def in_anticipo(fh, resta, meccanico=True, pezzo=262_144, dopo=8_000_000, grande=2_097_152):
    """I pezzi di un file aperto. Dopo i primi MB (non una richiesta di pochi byte) un filo legge avanti
    (96 MB con un disco meccanico, 24 con un SSD): un disco lento non ferma il film."""
    letti = 0
    while resta > 0 and letti < dopo:
        inizio = time.monotonic()
        blocco = fh.read(min(pezzo, resta))
        segnala_lettura(time.monotonic() - inizio)
        if not blocco:
            return
        letti += len(blocco)
        resta -= len(blocco)
        yield blocco
    if resta <= 0:
        return
    pronti, fermo = queue.Queue(maxsize=48 if meccanico else 12), threading.Event()

    def metti(x):
        while not fermo.is_set():
            try:
                pronti.put(x, timeout=.5)
                return True
            except queue.Full:
                continue
        return False

    def leggi():
        manca = resta
        try:
            while manca > 0 and not fermo.is_set():
                blocco = fh.read(min(grande, manca))
                if not blocco:
                    break
                manca -= len(blocco)
                if not metti(blocco):
                    return
            metti(None)
        except Exception as exc:   # un disco staccato: chi riceve chiude e riprende da qui
            metti(exc)
    filo = threading.Thread(target=leggi, daemon=True, name="lettura-anticipata")
    filo.start()
    try:
        while True:
            chiesto = time.monotonic()
            x = pronti.get()
            segnala_lettura(time.monotonic() - chiesto)
            if x is None:
                return
            if isinstance(x, Exception):
                raise x if isinstance(x, OSError) else OSError(str(x))
            for i in range(0, len(x), pezzo):
                yield x[i:i + pezzo]
    finally:
        fermo.set()
        filo.join(10)   # il file si chiude solo quando nessuno lo legge più
