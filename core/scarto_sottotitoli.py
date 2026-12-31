"""Sottotitoli fuori tempo: di quanto spostarli, ricordato per ogni file. Più secondi: arrivano dopo.

Vale per quel video su ogni dispositivo. Il file non si tocca; se cambia, lo scarto non è più il suo."""
import os
import threading

from core import android, registri

MASSIMO = 30.0
PASSO = .5
_blocco = threading.Lock()


def _file():
    return os.path.join(android.cartella_dati(), "scarti_sottotitoli.json")


def _chiave(percorso):
    try:
        return f"{os.path.normcase(os.path.abspath(percorso))}|{os.path.getsize(percorso)}"
    except (OSError, TypeError):
        return ""


def di(percorso):
    k = _chiave(percorso)
    try:
        return max(-MASSIMO, min(MASSIMO, float(registri.leggi(_file(), dict).get(k) or 0))) if k else 0.0
    except (TypeError, ValueError):
        return 0.0


def imposta(percorso, secondi):
    """A mezzi secondi, zero lo toglie. Restituisce quello che vale adesso."""
    k = _chiave(percorso)
    if not k:
        raise ValueError("video non disponibile")
    v = max(-MASSIMO, min(MASSIMO, round(float(secondi) / PASSO) * PASSO))
    if v != v:
        raise ValueError("scarto non valido")
    with _blocco:
        voci = registri.per_modificare(_file(), dict)
        voci.pop(k, None)
        if v:
            voci[k] = v
        registri.scrivi(_file(), dict(list(voci.items())[-1000:]))
    return v
