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


def inizia(testo):
    with _blocco:
        i = next(_contatore)
        _in_corso[i] = {"testo": testo, "inizio": time.time(), "dettaglio": ""}
        return i


def dettaglio(i, testo):
    with _blocco:
        if i in _in_corso:
            _in_corso[i]["dettaglio"] = testo


def finisci(i, esito="ok"):
    with _blocco:
        v = _in_corso.pop(i, None)
        if v:
            _finiti.appendleft({"testo": v["testo"], "inizio": v["inizio"], "fine": time.time(), "esito": esito})


@contextlib.contextmanager
def lavoro(testo):
    i = inizia(testo)
    esito = "ok"
    try:
        yield i
    except Exception as exc:
        esito = f"errore: {exc}"
        raise
    finally:
        finisci(i, esito)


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


def chi_usa_il_disco(quanti=7):
    """I programmi che in questo momento leggono e scrivono di più (disco e rete), solo su Windows.
    [(nome, byte_al_secondo)]. Usa i contatori di Windows (nomi non tradotti, funziona anche in italiano)."""
    import subprocess
    import sys
    if sys.platform != "win32":
        return []
    cmd = ("Get-CimInstance Win32_PerfFormattedData_PerfProc_Process | "
           "Where-Object { $_.Name -ne '_Total' -and $_.Name -ne 'Idle' } | "
           "Sort-Object IODataBytesPersec -Descending | Select-Object -First " + str(int(quanti)) + " | "
           "ForEach-Object { \"$($_.Name)|$($_.IODataBytesPersec)\" }")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd], capture_output=True,
                           text=True, timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception:
        return []
    out = []
    for riga in (r.stdout or "").splitlines():
        nome, _, val = riga.strip().rpartition("|")
        if nome and val.isdigit():
            out.append((nome.split("#")[0], int(val)))
    return out
