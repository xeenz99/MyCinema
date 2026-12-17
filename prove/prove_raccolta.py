"""Prove mirate: l'arresto della Raccolta non deve perdere o cancellare l'originale."""
import os
import sys
import tempfile
import threading
import time
from unittest.mock import patch

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(QUI))
from core import raccolta  # noqa: E402


def _voce(sorgente, destinazione):
    return {
        "sorgente": sorgente,
        "destinazione": destinazione,
        "modo": "sposta",
        "dimensione": os.path.getsize(sorgente),
        "rel": os.path.basename(sorgente),
        "nuovo": os.path.basename(destinazione),
        "cartella": os.path.dirname(sorgente),
    }


def prova_conferma_rispetta_stop():
    stop = threading.Event()
    stop.set()
    assert raccolta.conferma({}, stop=stop) == []


def prova_stop_prima_dello_spostamento():
    with tempfile.TemporaryDirectory() as d:
        sorgente = os.path.join(d, "originale.mkv")
        destinazione = os.path.join(d, "dest", "originale.mkv")
        with open(sorgente, "wb") as f:
            f.write(b"contenuto originale")
        stop = threading.Event()
        stop.set()
        with patch.object(raccolta, "_stesso_disco", return_value=True):
            ok = raccolta.trasferisci(_voce(sorgente, destinazione), stop=stop)
        assert not ok
        assert os.path.isfile(sorgente)
        assert not os.path.exists(destinazione)


def prova_stop_durante_copia_preserva_originale_e_parziale():
    with tempfile.TemporaryDirectory() as d:
        sorgente = os.path.join(d, "film.mkv")
        destinazione = os.path.join(d, "dest", "film.mkv")
        with open(sorgente, "wb") as f:
            f.write(b"x" * (10 * 1024 * 1024))
        voce = _voce(sorgente, destinazione)
        stop = threading.Event()

        def interrompi_al_primo_blocco(fatti, totale):
            stop.set()

        with patch.object(raccolta, "_stesso_disco", return_value=False):
            ok = raccolta.trasferisci(voce, avanzamento=interrompi_al_primo_blocco, stop=stop)

        parziale = destinazione + ".dd_parziale"
        assert not ok
        assert os.path.isfile(sorgente)
        assert os.path.isfile(parziale)
        assert 0 < os.path.getsize(parziale) < voce["dimensione"]
        assert not os.path.exists(destinazione)
        assert os.path.getmtime(parziale) < time.time() - 120

        # Al giro successivo il temporaneo interrotto non deve essere scambiato per una copia ancora attiva.
        stop.clear()
        with patch.object(raccolta, "_stesso_disco", return_value=False):
            ok = raccolta.trasferisci(voce, stop=stop)
        assert ok
        assert not os.path.exists(sorgente)
        assert os.path.isfile(destinazione)
        assert os.path.getsize(destinazione) == voce["dimensione"]
        assert not os.path.exists(parziale)


if __name__ == "__main__":
    prova_conferma_rispetta_stop()
    prova_stop_prima_dello_spostamento()
    prova_stop_durante_copia_preserva_originale_e_parziale()
    print("3 prove arresto sicuro Raccolta superate")
# Sonda temporanea del selettore: storico e raccolta.
