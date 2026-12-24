"""Cosa sta facendo MyCinema in questo momento (per la pagina «Cosa sta facendo»).

    with attivita.lavoro("Raccolta: sposto Spider-Man"):
        ...

Tiene anche gli ultimi lavori finiti, con quanto sono durati.
"""
import contextlib
import itertools
import threading
import time
from collections import deque

_blocco = threading.Lock()
_contatore = itertools.count(1)
_in_corso = {}                 # id -> {"testo", "inizio", "dettaglio"}
_finiti = deque(maxlen=30)     # {"testo", "inizio", "fine", "esito"}


_filo = threading.local()


def _pila():
    """Lavori aperti da questo thread, dal più esterno: solo questi sono davvero uno dentro l'altro."""
    if not hasattr(_filo, "pila"):
        _filo.pila = []
    return _filo.pila


@contextlib.contextmanager
def dentro(identificativo):
    """I lavori avviati qui dentro, nello stesso thread, fanno parte di questa operazione."""
    _pila().append(identificativo)
    try:
        yield
    finally:
        _pila().pop()


def raggruppa(voci):
    """Una riga per ogni cosa che succede: un'operazione che ne contiene un'altra lascia mostrare quella più
    precisa. Restano visibili i lavori indipendenti e ogni errore; solo lo stesso errore, che risale
    dall'operazione interna a quelle che la contengono, non si ripete."""
    padri = {v.get("padre") for v in voci if v.get("padre") is not None}
    per_id = {v["id"]: v for v in voci if v.get("id") is not None}
    fuori = []
    for v in voci:
        if v.get("id") in padri and (v.get("esito") in (None, "ok") or v.get("ripetuto")):
            continue
        v, sopra = dict(v), per_id.get(v.get("padre"))
        while sopra and not v.get("dettaglio") and v.get("frazione") is None:   # l'avanzamento può averlo quella esterna
            v.update(dettaglio=sopra.get("dettaglio") or "", frazione=sopra.get("frazione"))
            sopra = per_id.get(sopra.get("padre"))
        fuori.append(v)
    return fuori


def gia_segnalato(exc):
    """True se questo stesso errore è già stato scritto da un'operazione più interna; da ora in poi lo è."""
    prima = bool(getattr(exc, "_mycinema_segnalato", False))
    exc._mycinema_segnalato = True
    return prima


def inizia(testo):
    with _blocco:
        i = next(_contatore)
        _in_corso[i] = {"id": i, "padre": _pila()[-1] if _pila() else None, "testo": testo, "inizio": time.time(), "dettaglio": "", "ultimo_progresso": time.monotonic()}
        return i


def dettaglio(i, testo, frazione=None):
    """Testo in più e, se c'è, avanzamento (0–1) per la barra in «Cosa sta facendo»."""
    with _blocco:
        if i in _in_corso:
            if (_in_corso[i]["dettaglio"] != testo or
                    (frazione is not None and _in_corso[i].get("frazione") != frazione)):
                _in_corso[i]["ultimo_progresso"] = time.monotonic()
            _in_corso[i]["dettaglio"] = testo
            if frazione is not None:
                _in_corso[i]["frazione"] = max(0.0, min(1.0, float(frazione)))


def non_riuscito(i, motivo):
    """Il lavoro arriva in fondo senza eccezioni ma non ha fatto quello che doveva."""
    with _blocco:
        if i in _in_corso:
            _in_corso[i]["non_riuscito"] = str(motivo)


def finisci(i, esito="ok", ripetuto=False):
    with _blocco:
        v = _in_corso.pop(i, None)
        if v:
            if esito == "ok" and v.get("non_riuscito"):
                esito = v["non_riuscito"]
            _finiti.appendleft({"id": v["id"], "padre": v["padre"], "ripetuto": ripetuto, "testo": v["testo"], "inizio": v["inizio"], "fine": time.time(), "esito": esito})


# lavori che pesano su disco e rete (stesso elenco di coordinatore.PESANTI)
PESANTI = ("Raccolta", "Telefono", "Backup")
# Lavori che girano in «modalità sfondo» di Windows (CPU e disco a priorità minima). Il backup no: con il disco
# a priorità «molto bassa» le scritture sul disco dei film, mentre MyCinema lo legge per lo streaming, potevano
# restare ferme per ore (backup «in corso da 2 h»). Il backup pesa pochi MB: quello automatico non parte mentre guardi, quello chiesto
# da te limita la propria velocità (coordinatore.limite_backup).
# La Raccolta nemmeno: si regola da sola blocco per blocco (coordinatore.RitmoRaccolta) e va in sfondo solo durante un gioco.
IN_SFONDO = ("Telefono",)
_SFONDO_INIZIO, _SFONDO_FINE = 0x00010000, 0x00020000   # THREAD_MODE_BACKGROUND_BEGIN / END


_locale = threading.local()


def _modalita_sfondo(attiva):
    """Windows: CPU, disco e memoria del thread a priorità minima (la riproduzione ha sempre la precedenza).
    Con lavori annidati la modalità si chiude solo all'uscita del più esterno."""
    import os
    if os.name != "nt":
        return False
    livello = getattr(_locale, "livello", 0)
    # Count only scopes that successfully acquired background mode. A failed
    # BEGIN must not make the next scope believe the OS priority was lowered.
    if attiva and livello > 0:
        _locale.livello = livello + 1
        return True
    if not attiva:
        if livello <= 0:
            return False
        _locale.livello = livello - 1
        if livello > 1:
            return True
    try:
        import ctypes
        k = ctypes.windll.kernel32
        riuscita = bool(k.SetThreadPriority(k.GetCurrentThread(), _SFONDO_INIZIO if attiva else _SFONDO_FINE))
    except Exception:
        return False
    if attiva and riuscita:
        _locale.livello = 1
    return riuscita


def sfondo(attivo):
    """Il lavoro di questo thread passa a priorità minima, o torna normale, mentre è in corso."""
    if attivo != getattr(_locale, "scelto", False) and (_modalita_sfondo(attivo) or not attivo):
        _locale.scelto = attivo


@contextlib.contextmanager
def lavoro(testo):
    i = inizia(testo)
    esito, ripetuto = "ok", False
    minimo = str(testo).startswith(IN_SFONDO) and _modalita_sfondo(True)
    try:
        with dentro(i):
            yield i
    except Exception as exc:
        esito, ripetuto = f"errore: {exc}", gia_segnalato(exc)
        raise
    finally:
        if minimo:
            _modalita_sfondo(False)
        if len(_pila()) == 0:
            sfondo(False)
        finisci(i, esito, ripetuto)


def adesso():
    """(in corso, finiti di recente) come liste di dizionari, i più recenti prima."""
    with _blocco:
        return ([dict(v) for _, v in sorted(_in_corso.items(), reverse=True)], [dict(v) for v in _finiti])


def durata(secondi):
    secondi = int(secondi)
    if secondi < 60:
        return f"{secondi} s"
    if secondi < 3600:
        return f"{secondi // 60} min {secondi % 60:02d} s"
    return f"{secondi // 3600} h {secondi % 3600 // 60:02d} min"


def chi_usa_il_disco(quanti=7, stop=None):
    """I programmi che leggono e scrivono di più, con processo PowerShell interrompibile."""
    import subprocess
    import sys
    if sys.platform != "win32" or (stop is not None and stop.is_set()):
        return []
    cmd = ("Get-CimInstance Win32_PerfFormattedData_PerfProc_Process | "
           "Where-Object { $_.Name -ne '_Total' -and $_.Name -ne 'Idle' } | "
           "Sort-Object IODataBytesPersec -Descending | Select-Object -First " + str(int(quanti)) + " | "
           "ForEach-Object { \"$($_.Name)|$($_.IODataBytesPersec)\" }")
    processo = None
    try:
        processo = subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        scadenza = time.monotonic() + 30
        while processo.poll() is None:
            if stop is not None and stop.is_set():
                from core.ciclo_vita import termina_processo
                termina_processo(processo, timeout=2)
                return []
            if time.monotonic() >= scadenza:
                from core.ciclo_vita import termina_processo
                termina_processo(processo, timeout=2)
                return []
            if stop is not None:
                stop.wait(0.2)
            else:
                time.sleep(0.2)
        stdout, _ = processo.communicate(timeout=1)
    except Exception:
        if processo is not None and processo.poll() is None:
            try:
                from core.ciclo_vita import termina_processo
                termina_processo(processo, timeout=2)
            except Exception:
                pass
        return []
    if stop is not None and stop.is_set():
        return []
    out = []
    for riga in (stdout or "").splitlines():
        nome, _, val = riga.strip().rpartition("|")
        if nome and val.isdigit():
            out.append((nome.split("#")[0], int(val)))
    return out
