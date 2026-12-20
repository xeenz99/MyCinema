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


def prova_collisione_stessa_dimensione_non_elimina_originale():
    with tempfile.TemporaryDirectory() as d:
        sorg = os.path.join(d, "download")
        dest = os.path.join(d, "libreria")
        os.makedirs(sorg)
        os.makedirs(dest)
        da = os.path.join(sorg, "episodio.mkv")
        a = os.path.join(dest, "episodio.mkv")
        with open(da, "wb") as f:
            f.write(b"AAAA")
        with open(a, "wb") as f:
            f.write(b"BBBB")
        voce = _voce(da, a)
        voce["gia_presente"] = True  # classificazione ormai obsoleta
        assert not raccolta.trasferisci(voce, log=lambda _: None)
        with open(da, "rb") as f:
            assert f.read() == b"AAAA"
        with open(a, "rb") as f:
            assert f.read() == b"BBBB"

        # Anche un trasferimento appena classificato non deve sovrascrivere.
        voce.pop("gia_presente")
        with patch.object(raccolta, "_stesso_disco", return_value=True):
            assert not raccolta.trasferisci(voce, log=lambda _: None)
        assert os.path.isfile(da)
        with open(a, "rb") as f:
            assert f.read() == b"BBBB"

        # La vera copia identica resta recuperabile.
        with open(a, "wb") as f:
            f.write(b"AAAA")
        voce["gia_presente"] = True
        assert raccolta.trasferisci(voce)
        assert not os.path.exists(da)
        with open(a, "rb") as f:
            assert f.read() == b"AAAA"

        # Lo spostamento normale sullo stesso disco continua a funzionare.
        os.remove(a)
        with open(da, "wb") as f:
            f.write(b"CCCC")
        with patch.object(raccolta, "_stesso_disco", return_value=True):
            assert raccolta.trasferisci(_voce(da, a))
        assert not os.path.exists(da)
        with open(a, "rb") as f:
            assert f.read() == b"CCCC"


def prova_temporaneo_completo_ma_diverso_viene_ricopiato():
    with tempfile.TemporaryDirectory() as d:
        da = os.path.join(d, "episodio.mkv")
        a = os.path.join(d, "dest", "episodio.mkv")
        os.makedirs(os.path.dirname(a))
        tmp = a + ".dd_parziale"
        with open(da, "wb") as f:
            f.write(b"nuovo")
        with open(tmp, "wb") as f:
            f.write(b"vecch")
        ora = time.time() - 300
        os.utime(tmp, (ora, ora))
        with patch.object(raccolta, "_stesso_disco", return_value=False):
            assert raccolta.trasferisci(_voce(da, a))
        with open(a, "rb") as f:
            assert f.read() == b"nuovo"
        assert not os.path.exists(da)
        assert not os.path.exists(tmp)


def prova_collisione_durante_copia_e_sorgente_mutata():
    for collisione in (True, False):
        with tempfile.TemporaryDirectory() as d:
            da = os.path.join(d, "episodio.mkv")
            a = os.path.join(d, "dest", "episodio.mkv")
            originale = b"x" * (9 * 1024 * 1024)
            with open(da, "wb") as f:
                f.write(originale)
            voce = _voce(da, a)
            cambiato = False

            def durante_copia(fatti, totale):
                nonlocal cambiato
                if cambiato:
                    return
                cambiato = True
                if collisione:
                    with open(a, "wb") as f:
                        f.write(b"destinazione altrui")
                else:
                    with open(da, "r+b") as f:
                        f.write(b"y")
                    ora = time.time() + 10
                    os.utime(da, (ora, ora))

            with patch.object(raccolta, "_stesso_disco", return_value=False):
                assert not raccolta.trasferisci(voce, log=lambda _: None, avanzamento=durante_copia)
            assert cambiato
            assert os.path.isfile(da)
            if collisione:
                with open(a, "rb") as f:
                    assert f.read() == b"destinazione altrui"
                with open(da, "rb") as f:
                    assert f.read() == originale
            else:
                assert not os.path.exists(a)
                with open(da, "rb") as f:
                    assert f.read(1) == b"y"


def prova_collisione_diversa_finisce_da_controllare():
    with tempfile.TemporaryDirectory() as d:
        sorg = os.path.join(d, "download")
        dest = os.path.join(d, "libreria")
        os.makedirs(sorg)
        os.makedirs(dest)
        rel = "episodio.mkv"
        da, a = os.path.join(sorg, rel), os.path.join(dest, rel)
        for percorso, dati in ((da, b"AAAA"), (a, b"BBBB")):
            with open(percorso, "wb") as f:
                f.write(dati)
        v = {"rel": rel, "originale": rel, "nuovo": rel, "tipo": "episodio",
             "stato": raccolta.media.SICURO, "motivo": ""}
        with patch.object(raccolta, "cartelle", return_value=[{"percorso": sorg}]), \
                patch.object(raccolta, "nuovi", return_value={sorg: {rel: (4, da)}}), \
                patch.object(raccolta.media, "verifica_nomi", return_value=[v]), \
                patch.object(raccolta.catalogo, "correzioni", return_value={"conferma": set()}), \
                patch.object(raccolta, "controlla_contenuto", return_value=""):
            pronti, dubbi = raccolta.esamina(dest, {"fatti": {}, "ignorati": []})
            assert not pronti and len(dubbi) == 1
            assert dubbi[0]["stato"] == raccolta.media.CONTROLLARE
            with open(a, "wb") as f:
                f.write(b"AAAA")
            pronti, dubbi = raccolta.esamina(dest, {"fatti": {}, "ignorati": []})
            assert not dubbi and len(pronti) == 1 and pronti[0]["gia_presente"]


if __name__ == "__main__":
    prova_conferma_rispetta_stop()
    prova_stop_prima_dello_spostamento()
    prova_stop_durante_copia_preserva_originale_e_parziale()
    prova_file_completo_rilevato_durante_altro_download()
    prova_ricontrollo_stabilita_prima_del_trasferimento()
    prova_collisione_stessa_dimensione_non_elimina_originale()
    prova_temporaneo_completo_ma_diverso_viene_ricopiato()
    prova_collisione_durante_copia_e_sorgente_mutata()
    prova_collisione_diversa_finisce_da_controllare()
    print("9 prove Raccolta superate")
