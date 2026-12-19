"""Prove mirate della Raccolta: stabilità dei file, rilevamento indipendente e arresto sicuro."""
import os
import sys
import tempfile
import threading
import time
from unittest.mock import patch

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(QUI))
from core import osserva, raccolta  # noqa: E402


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


def prova_file_completo_rilevato_durante_altro_download():
    with tempfile.TemporaryDirectory() as d:
        sorg = os.path.join(d, "download")
        dest = os.path.join(d, "libreria")
        os.makedirs(sorg)
        primo = os.path.join(sorg, "episodio1.mkv")
        secondo = os.path.join(sorg, "episodio2.mkv")
        parziale = os.path.join(sorg, "episodio3.mkv.!qb")
        inizio = int(time.time()) - 1000
        for p in (primo, secondo, parziale):
            with open(p, "wb") as f:
                f.write(b"dati di prova")
            os.utime(p, (inizio, inizio))
        rilevati = []
        oss = osserva.Osservatore(lambda: [sorg], lambda: None)
        oss.prossimo_completo = inizio + 7200
        with patch.object(raccolta, "cartelle", return_value=[{"percorso": sorg, "modo": "sposta"}]):
            for secondi in range(0, 181, 20):
                ora = inizio + secondi
                # Il secondo download continua a generare notifiche e a scrivere.
                with open(secondo, "ab") as f:
                    f.write(b"x")
                os.utime(secondo, (ora, ora))
                oss._cambiato(ora)
                if oss._da_fare(ora):
                    nuovi = raccolta.nuovi(dest, {"fatti": {}, "ignorati": []}, adesso=ora)
                    rilevati.append((secondi, sorted(nuovi.get(sorg, {}))))
        assert rilevati == [(180, ["episodio1.mkv"])], rilevati

        # Un nuovo gruppo di notifiche non deve rinviare la verifica già pianificata.
        oss._cambiato(inizio + 190)
        assert oss._da_fare(inizio + 250)
        assert oss.ricontrolla_alle == inizio + 180 + osserva.DI_NUOVO_S


def prova_ricontrollo_stabilita_prima_del_trasferimento():
    with tempfile.TemporaryDirectory() as d:
        adesso = int(time.time())
        voci = []
        for nome in ("pronto.mkv", "ripreso.mkv", "dimensione_modificata.mkv"):
            sorgente = os.path.join(d, nome)
            with open(sorgente, "wb") as f:
                f.write(b"video")
            os.utime(sorgente, (adesso - 600, adesso - 600))
            voci.append(_voce(sorgente, os.path.join(d, "dest", nome)))
        # Simula scrittura ripresa dopo il riconoscimento e modifica della dimensione.
        os.utime(voci[1]["sorgente"], (adesso, adesso))
        with open(voci[2]["sorgente"], "ab") as f:
            f.write(b"nuovi dati")
        os.utime(voci[2]["sorgente"], (adesso - 600, adesso - 600))
        with patch.object(raccolta, "stato", return_value={"fatti": {}, "da_controllare": {}, "storico": []}), \
                patch.object(raccolta, "salva_stato"), \
                patch.object(raccolta, "trasferisci", return_value=False) as trasferisci:
            raccolta.esegui(voci, log=lambda _: None, adesso=adesso)
        trasferisci.assert_called_once()
        assert trasferisci.call_args.args[0] == voci[0]


if __name__ == "__main__":
    prova_conferma_rispetta_stop()
    prova_stop_prima_dello_spostamento()
    prova_stop_durante_copia_preserva_originale_e_parziale()
    prova_file_completo_rilevato_durante_altro_download()
    prova_ricontrollo_stabilita_prima_del_trasferimento()
    print("5 prove Raccolta superate")
