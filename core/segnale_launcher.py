"""Segnali dal programma all'avviatore versionato (launcher.py).

L'avviatore passa in MYCINEMA_LAUNCHER_READY il percorso di un file: il programma lo crea quando è pronto
(«pronto») oppure quando si chiude perché un'altra copia era già aperta («istanza»). Il segnale si manda
una volta sola e la variabile viene tolta, così i processi figli (finestra, installer, riavvii) non la ereditano.
"""

import logging
import os

ENV_PRONTO = "MYCINEMA_LAUNCHER_READY"
ENV_RIPIEGO = "MYCINEMA_LAUNCHER_FALLBACK"
PRONTO = "pronto"
ISTANZA = "istanza"


def segnala(stato=PRONTO, contenuto=""):
    """Scrive il segnale in modo atomico. Restituisce True se l'avviatore lo stava aspettando."""
    marker = os.environ.pop(ENV_PRONTO, None)
    if not marker:
        return False
    temporaneo = marker + ".tmp"
    try:
        with open(temporaneo, "w", encoding="utf-8") as f:
            f.write(f"{stato} {contenuto}".strip())
        os.replace(temporaneo, marker)
        return True
    except OSError:
        logging.exception("Impossibile segnalare lo stato all'avviatore")
        return False


def versione_scartata():
    """Se l'avviatore è tornato a questa versione perché un'altra non partiva, restituisce quella scartata."""
    return os.environ.get(ENV_RIPIEGO) or None
