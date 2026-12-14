"""Programma finto per provare l'avviatore compilato su Windows (non fa parte di MyCinema).

Legge «comportamento.txt» accanto all'eseguibile: pronto | istanza | crash | uscita | lento.
Scrive in %MYCINEMA_FINTO_LOG% la versione avviata, gli argomenti e l'eventuale versione scartata."""
import os
import sys
import time

cartella = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
try:
    comportamento = open(os.path.join(cartella, "comportamento.txt"), encoding="utf-8").read().strip()
except OSError:
    comportamento = "pronto"
log = os.environ.get("MYCINEMA_FINTO_LOG")
if log:
    with open(log, "a", encoding="utf-8") as f:
        f.write(f"{os.path.basename(cartella)}|{comportamento}|{' '.join(sys.argv[1:])}|"
                f"{os.environ.get('MYCINEMA_LAUNCHER_FALLBACK', '')}\n")


def segnala(stato):
    marker = os.environ.get("MYCINEMA_LAUNCHER_READY")
    if marker:
        with open(marker + ".tmp", "w", encoding="utf-8") as f:
            f.write(stato)
        os.replace(marker + ".tmp", marker)


if comportamento == "crash":
    sys.exit(3)
if comportamento == "uscita":
    sys.exit(0)
if comportamento == "istanza":
    segnala("istanza")
    os._exit(0)
if comportamento == "lento":
    time.sleep(6)
segnala("pronto")
time.sleep(1)
