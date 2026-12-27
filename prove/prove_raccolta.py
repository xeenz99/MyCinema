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
        with patch.object(raccolta, "cartelle", return_value=[{"percorso": sorg, "modo": "sposta"}]), patch.object(raccolta.in_uso, "aperto", return_value=None):
            for secondi in range(0, 221, 20):
                ora = inizio + secondi
                # Il secondo download continua a generare notifiche e a scrivere.
                with open(secondo, "ab") as f:
                    f.write(b"x")
                os.utime(secondo, (ora, ora))
                oss._cambiato(ora)
                if oss._da_fare(ora):
                    nuovi = raccolta.nuovi(dest, {"fatti": {}, "ignorati": []}, adesso=ora)
                    rilevati.append((secondi, sorted(nuovi.get(sorg, {}))))
        assert rilevati == [(60, []), (140, []), (220, ["episodio1.mkv"])], rilevati

        # The next check is counted from the last news: an earlier one would find the file still fresh.
        oss._cambiato(inizio + 230)
        assert oss._da_fare(inizio + 290)
        assert oss.ricontrolla_alle == inizio + 290 + osserva.DI_NUOVO_S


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
            os.unlink(a)
            os.link(da, a)
            pronti, dubbi = raccolta.esamina(dest, {"fatti": {}, "ignorati": []})
            assert not pronti and len(dubbi) == 1
            assert dubbi[0]["stato"] == raccolta.media.CONTROLLARE
            assert not dubbi[0].get("gia_presente")


def prova_ritmo_adattivo_carico_e_riproduzione():
    from types import SimpleNamespace
    from core import coordinatore
    M = 1024 * 1024

    def c(r, w, rt, wt):
        return SimpleNamespace(read_bytes=r*M, write_bytes=w*M, read_time=rt, write_time=wt)

    # In assenza di altri I/O non si impone una velocità; poi download concorrente,
    # dischi liberi, riproduzione, recupero della velocità.
    campioni = [
        {"nvme": c(0,0,0,0), "hdd": c(0,0,0,0)},
        {"nvme": c(8,0,900,0), "hdd": c(0,8,0,900)},
        {"nvme": c(16,16,1300,500), "hdd": c(0,16,0,1800)},
        {"nvme": c(24,16,1400,500), "hdd": c(0,24,0,1900)},
        {"nvme": c(32,16,2300,500), "hdd": c(0,32,0,2800)},
        {"nvme": c(40,16,3200,500), "hdd": c(0,40,0,3700)},
    ]
    app = SimpleNamespace(guardando=False, gioco=False)
    attese = []
    with patch.object(coordinatore, "_disco_windows", side_effect=["nvme", "hdd"]), \
            patch.object(coordinatore, "_contatori_dischi", side_effect=campioni):
        ritmo = coordinatore.RitmoRaccolta("sorgente", "destinazione", app)
        ora = 0
        ritmo.ora = lambda: ora
        ritmo.ultimo = 0
        ritmo.dormi = attese.append
        ora += 1
        ritmo.dopo(8*M, 0, 8*M, .1)
        assert not attese  # alta attività prodotta soltanto da Raccolta
        ora += 1
        ritmo.dopo(8*M, 0, 8*M, .1)
        assert len(attese) == 1 and 0 < attese[-1] <= .1
        ora += 1
        ritmo.dopo(8*M, 0, 8*M, .1)
        assert len(attese) == 1
        app.guardando = True
        ora += 1
        ritmo.dopo(8*M, 0, 8*M, .1)
        assert len(attese) == 2 and attese[-1] > 0
        app.guardando = False
        ora += 1
        ritmo.dopo(8*M, 0, 8*M, .1)
        assert len(attese) == 2

    # Senza sensore non si inventa una percentuale di carico; precedenza solo se serve.
    with patch.object(coordinatore, "_disco_windows", return_value=None):
        ritmo = coordinatore.RitmoRaccolta("sorgente", "destinazione", app)
        ritmo.dormi = attese.append
        ritmo.dopo(8*M, 0, 8*M, .1)
        assert len(attese) == 2
        app.guardando = True
        ritmo.dopo(8*M, 0, 8*M, .1)
        assert len(attese) == 3 and ritmo.pressione is None


def prova_blocchi_adattivi_preservano_controllo_zeri():
    from types import SimpleNamespace
    with tempfile.TemporaryDirectory() as d:
        da = os.path.join(d, "video.mkv")
        taglie = iter([256*1024, 512*1024, 256*1024, 256*1024, 512*1024] * 10)
        ritmo = SimpleNamespace(prima=lambda: True, dopo=lambda *x: None, dimensione_blocco=lambda: next(taglie, 256*1024))
        # Cross more than two small blocks, including several all-zero blocks.
        for quanti in (1024*1024 - 1, 1024*1024, 1024*1024 + 128):
            with open(da, "wb") as f:
                f.write(b"A" * 123 + bytes(quanti) + b"B" * 123)
            motivo = raccolta._verifica_preallocazione(da, raccolta._impronta(da), ritmo=ritmo)
            assert bool(motivo) == (quanti >= 1024*1024), (quanti, motivo)
            if motivo:
                assert "zona di dati vuoti" in motivo


def prova_ritmo_pausa_e_stop():
    from types import SimpleNamespace
    from core import coordinatore
    app = SimpleNamespace(guardando=True, gioco=False)
    stop = threading.Event()
    with patch.object(coordinatore, "_disco_windows", return_value=None), \
            patch.object(coordinatore, "basso_regime", return_value=False), \
            patch.object(stop, "wait", side_effect=lambda _: (stop.set(), True)[1]):
        ritmo = coordinatore.RitmoRaccolta("sorgente", "destinazione", app, stop)
        assert not ritmo.prima()
        assert stop.is_set()
    stop.clear()
    with patch.object(coordinatore, "_disco_windows", return_value=None), \
            patch.object(coordinatore, "basso_regime", return_value=False), \
            patch.object(stop, "wait", side_effect=lambda _: (setattr(app, "guardando", False), False)[1]):
        ritmo = coordinatore.RitmoRaccolta("sorgente", "destinazione", app, stop)
        assert ritmo.prima() and not stop.is_set()  # riprende senza riaprire o cancellare il file
    app.guardando = True
    with patch.object(coordinatore, "_disco_windows", return_value=None), \
            patch.object(coordinatore, "basso_regime", return_value=True):
        assert coordinatore.RitmoRaccolta("sorgente", "destinazione", app, stop).prima()


def prova_trasferimento_e_verifica_usano_ritmo():
    from types import SimpleNamespace
    from core import coordinatore
    with tempfile.TemporaryDirectory() as d:
        da = os.path.join(d, "originale.mkv")
        a = os.path.join(d, "dest", "originale.mkv")
        contenuto = b"x" * (9 * 1024 * 1024)
        with open(da, "wb") as f:
            f.write(contenuto)
        chiamate = []
        app = SimpleNamespace(guardando=False)
        ritmo = SimpleNamespace(prima=lambda: True, dopo=lambda *x: chiamate.append(x), dimensione_blocco=lambda: 512 * 1024)
        with patch.object(coordinatore, "RitmoRaccolta", return_value=ritmo) as crea, \
                patch.object(raccolta, "_stesso_disco", return_value=False):
            assert raccolta.trasferisci(_voce(da, a), app=app)
        crea.assert_called_once_with(da, a, app, None)
        assert sum(x[0] for x in chiamate) == len(contenuto)*3  # preflight + copia + verifica
        assert all(max(x[:3]) <= 512 * 1024 for x in chiamate)
        assert sum(x[1] for x in chiamate) == len(contenuto)
        assert sum(x[2] for x in chiamate) == len(contenuto)
        assert not os.path.exists(da)
        with open(a, "rb") as f:
            assert f.read() == contenuto


def _voci_progresso(d, n=2):
    sorg, dest = os.path.join(d, "download"), os.path.join(d, "libreria")
    os.makedirs(sorg)
    os.makedirs(dest)
    out = []
    ora = time.time() - 600
    for i in range(n):
        nome = f"episodio{i}.mkv"
        da, a = os.path.join(sorg, nome), os.path.join(dest, nome)
        with open(da, "wb") as f:
            f.write(b"video di prova")
        os.utime(da, (ora, ora))
        out.append(_voce(da, a))
    return sorg, dest, out


def prova_coda_salva_e_notifica_ogni_file():
    with tempfile.TemporaryDirectory() as d:
        sorg, dest, (v1, v2) = _voci_progresso(d)
        stop = threading.Event()
        eventi = []

        def dopo(voci):
            # La callback vede il checkpoint persistito e il secondo file ancora in coda.
            v = voci[0]
            s = raccolta.stato()
            assert v["sorgente"] in s["fatti"]
            assert v["sorgente"] not in s["in_attesa"]
            assert len(voci) == 1
            eventi.append(v)
            if v == v1:
                assert os.path.isfile(v2["sorgente"])
                stop.set()

        with patch.object(raccolta, "_file_stato", return_value=os.path.join(d, "stato.json")), \
                patch.object(raccolta, "_stesso_disco", return_value=True), \
                patch.object(raccolta, "cartelle", return_value=[{"percorso": sorg}]):
            assert raccolta.esegui([v1, v2], log=lambda _: None, stop=stop, dopo=dopo) == [v1]
            assert eventi == [v1]
            assert list(raccolta.nuovi(dest)[sorg]) == [v2["rel"]]
            stop.clear()
            with patch.object(raccolta, "esamina", return_value=([v2], [])):
                assert raccolta.raccogli(dest, log=lambda _: None, stop=stop, dopo=dopo) == ([v2], [])
            assert eventi == [v1, v2]
            s = raccolta.stato()
            assert len(s["storico"]) == 2 and not s["in_attesa"]
            assert all(os.path.isfile(v["destinazione"]) for v in eventi)


def prova_arresto_durante_seconda_acquisizione():
    """Un errore successivo non deve far perdere lo storico del primo file."""
    with tempfile.TemporaryDirectory() as d:
        _, _, (v1, v2) = _voci_progresso(d)
        trasferisci = raccolta.trasferisci

        def interrompi_secondo(v, *args, **kwargs):
            if v == v2:
                raise RuntimeError("arresto durante seconda acquisizione")
            return trasferisci(v, *args, **kwargs)

        with patch.object(raccolta, "_file_stato", return_value=os.path.join(d, "stato.json")), \
                patch.object(raccolta, "_stesso_disco", return_value=True), \
                patch.object(raccolta, "trasferisci", side_effect=interrompi_secondo):
            try:
                raccolta.esegui([v1, v2], log=lambda _: None)
            except RuntimeError:
                pass
            else:
                raise AssertionError("arresto non simulato")
            assert os.path.isfile(v1["destinazione"]) and os.path.isfile(v2["sorgente"])
            s = raccolta.stato()
            assert v1["sorgente"] in s["fatti"]
            assert len(s["storico"]) == 1 and not s["in_attesa"]


def prova_recupero_dopo_pubblicazione():
    # Simula arresto dopo pubblicazione/eliminazione ma prima del salvataggio finale.
    # Stesso disco, copia tra dischi, copia senza cancellare, duplicato verificato.
    for modo, stesso, duplicato in (("sposta", True, False), ("sposta", False, False),
                                    ("copia", False, False), ("sposta", True, True)):
        with tempfile.TemporaryDirectory() as d:
            sorg, dest, (v,) = _voci_progresso(d, 1)
            v["modo"] = modo
            if duplicato:
                with open(v["destinazione"], "wb") as f:
                    f.write(b"video di prova")
                v["gia_presente"] = True
            salva = raccolta.salva_stato

            def arresto(s):
                if s["fatti"]:
                    raise OSError("arresto simulato prima del checkpoint finale")
                salva(s)

            with patch.object(raccolta, "_file_stato", return_value=os.path.join(d, "stato.json")), \
                    patch.object(raccolta, "_stesso_disco", return_value=stesso), \
                    patch.object(raccolta, "esamina", return_value=([], [])):
                eventi = []
                with patch.object(raccolta, "salva_stato", side_effect=arresto):
                    try:
                        raccolta.esegui([v], log=lambda _: None, dopo=eventi.extend)
                    except OSError:
                        pass
                    else:
                        raise AssertionError("checkpoint finale non interrotto")
                assert not eventi
                assert v["sorgente"] in raccolta.stato()["in_attesa"]
                assert not raccolta.stato()["storico"]
                assert os.path.isfile(v["destinazione"])
                assert os.path.exists(v["sorgente"]) == (modo == "copia")
                assert raccolta.raccogli(dest, log=lambda _: None, dopo=eventi.extend) == ([v], [])
                assert eventi == [v]
                assert raccolta.raccogli(dest, log=lambda _: None, dopo=eventi.extend) == ([], [])
                assert eventi == [v] and len(raccolta.stato()["storico"]) == 1
                assert not raccolta.stato()["in_attesa"]
                eventi_diagnostici = raccolta.stato()["diagnostica_trasferimenti"]
                assert len(eventi_diagnostici) == 1
                assert eventi_diagnostici[0]["esito"] == "recuperato"


def prova_recupero_richiede_decodifica_e_identita_attuali():
    from pathlib import Path
    with tempfile.TemporaryDirectory() as d:
        _, _, (v,) = _voci_progresso(d, 1)
        da, a = v["sorgente"], v["destinazione"]
        dati = Path(da).read_bytes()
        stop = threading.Event()
        eventi = []
        with patch.object(raccolta, "_file_stato", return_value=os.path.join(d, "stato.json")):
            firma = raccolta._impronta(da)
            raccolta._prepara_acquisizione(v, firma, firma)
            os.rename(da, a)
            s = raccolta.stato(strict=True)
            s.setdefault("sostituzioni", {})[a] = {"origine": a, "sorgente": da, "cartella": "quarantena"}
            raccolta.salva_stato(s)
            with patch.object(raccolta.qualita, "riproducibile", return_value=raccolta.qualita.DECODE_ERRORE) as prova:
                assert raccolta._recupera_acquisizioni(lambda _: None, eventi.extend, stop=stop) == []
                assert prova.call_args.args[0] == a
            raccolta._recupera_sostituzioni(lambda _: None)
            s = raccolta.stato(strict=True)
            assert da in s["in_attesa"] and a in s["sostituzioni"]
            assert not s["storico"] and not s["fatti"] and not eventi
            assert Path(a).read_bytes() == dati and not os.path.exists(da)
            def interrotto(*args, **kw):
                stop.set()
                return ""
            with patch.object(raccolta.qualita, "riproducibile", side_effect=interrotto):
                assert raccolta._recupera_acquisizioni(lambda _: None, eventi.extend, stop=stop) == []
            stop.clear()
            assert not raccolta.stato(strict=True)["storico"]
            def cambiato(*args, **kw):
                # The candidate is no longer the same file at the end of decoding.
                Path(a).write_bytes(dati + b"x")
                return ""
            with patch.object(raccolta.qualita, "riproducibile", side_effect=cambiato):
                assert raccolta._recupera_acquisizioni(lambda _: None, eventi.extend, stop=stop) == []
            assert not raccolta.stato(strict=True)["storico"] and not eventi
            assert Path(a).read_bytes() == dati + b"x"
            # Start a new verified journal for the now-current file.
            Path(a).write_bytes(dati)
            firma = raccolta._impronta(a)
            raccolta._prepara_acquisizione(v, firma, firma)
            with patch.object(raccolta.qualita, "riproducibile", return_value=""):
                assert raccolta._recupera_acquisizioni(lambda _: None, eventi.extend, stop=stop) == [v]
            s = raccolta.stato(strict=True)
            assert len(s["storico"]) == 1 and eventi == [v]
            assert not s["in_attesa"] and not s["sostituzioni"]
            assert Path(a).read_bytes() == dati and not os.path.exists(da)


def prova_recupero_non_riconosce_destinazione_diversa():
    with tempfile.TemporaryDirectory() as d:
        sorg, dest, (v,) = _voci_progresso(d, 1)
        da, a = v["sorgente"], v["destinazione"]
        with patch.object(raccolta, "_file_stato", return_value=os.path.join(d, "stato.json")), \
                patch.object(raccolta, "_stesso_disco", return_value=True), \
                patch.object(raccolta, "esamina", return_value=([], [])):
            # Il journal deve precedere la rimozione dell'originale.
            with patch.object(raccolta, "salva_stato", side_effect=OSError("disco non scrivibile")):
                assert raccolta.esegui([v], log=lambda _: None) == []
            assert os.path.isfile(da) and not os.path.exists(a)
            firma = raccolta._impronta(da)
            raccolta._prepara_acquisizione(v, firma, firma)
            os.rename(da, a)
            # Un altro processo ha sostituito il file dopo l'interruzione.
            sostituto = a + ".altro"
            with open(sostituto, "wb") as f:
                f.write(b"falso di prova")
            os.utime(sostituto, ns=(firma[3], firma[3]))
            os.replace(sostituto, a)
            eventi = []
            assert raccolta.raccogli(dest, log=lambda _: None, dopo=eventi.extend) == ([], [])
            assert not eventi and not raccolta.stato()["fatti"]
            assert v["sorgente"] in raccolta.stato()["in_attesa"]
            with open(a, "rb") as f:
                assert f.read() == b"falso di prova"


def prova_alias_non_elimina_file():
    # A directory alias can make two path strings refer to one directory entry.
    with tempfile.TemporaryDirectory() as d:
        reale = os.path.join(d, "libreria")
        alias = os.path.join(d, "alias")
        os.mkdir(reale)
        if os.name == "nt":
            import subprocess
            subprocess.run(["cmd", "/c", "mklink", "/J", alias, reale],
                           check=True, capture_output=True)
        else:
            os.symlink(reale, alias, target_is_directory=True)
        try:
            a = os.path.join(reale, "episodio.mkv")
            da = os.path.join(alias, "episodio.mkv")
            with open(a, "wb") as f:
                f.write(b"only copy")
            assert os.path.samefile(da, a)
            assert raccolta.conflitto(alias, reale)
            voce = _voce(da, a)
            voce["gia_presente"] = True
            journal = []
            assert not raccolta.trasferisci(voce, log=lambda _: None,
                                            prepara=lambda *args: journal.append(args))
            assert not journal
            with open(a, "rb") as f:
                assert f.read() == b"only copy"
            assert os.path.isfile(da)
        finally:
            if os.name == "nt":
                os.rmdir(alias)
            else:
                os.unlink(alias)

    # Real hard links also share a filesystem identity despite different names.
    with tempfile.TemporaryDirectory() as d:
        da = os.path.join(d, "source.mkv")
        a = os.path.join(d, "destination.mkv")
        with open(da, "wb") as f:
            f.write(b"shared content")
        os.link(da, a)
        voce = _voce(da, a)
        voce["gia_presente"] = True
        assert raccolta._stesso_file(da, a)
        assert not raccolta.trasferisci(voce, log=lambda _: None)
        assert os.path.samefile(da, a)


def prova_temporaneo_collegato_non_sovrascrive_file():
    # Hard links work on Windows without symlink privileges.
    # An old partial can point to a different file of the same size.
    for tipo in ("hardlink", "symlink") if os.name != "nt" else ("hardlink",):
        with tempfile.TemporaryDirectory() as d:
            da = os.path.join(d, "source.mkv")
            a = os.path.join(d, "dest", "episode.mkv")
            vittima = os.path.join(d, "existing.mkv")
            os.makedirs(os.path.dirname(a))
            tmp = a + ".dd_parziale"
            with open(da, "wb") as f:
                f.write(b"AAAA")
            with open(vittima, "wb") as f:
                f.write(b"BBBB")
            os.utime(vittima, (time.time() - 300,) * 2)
            if tipo == "hardlink":
                os.link(vittima, tmp)
            else:
                os.symlink(vittima, tmp)
            with patch.object(raccolta, "_stesso_disco", return_value=False):
                assert not raccolta.trasferisci(_voce(da, a), log=lambda _: None)
            assert os.path.samefile(vittima, tmp)
            with open(vittima, "rb") as f:
                assert f.read() == b"BBBB"
            with open(da, "rb") as f:
                assert f.read() == b"AAAA"
            assert not os.path.lexists(a)


def prova_temporaneo_comparso_durante_apertura():
    with tempfile.TemporaryDirectory() as d:
        da = os.path.join(d, "source.mkv")
        a = os.path.join(d, "dest", "episode.mkv")
        tmp = a + ".dd_parziale"
        with open(da, "wb") as f:
            f.write(b"AAAA")
        open_reale = open

        def collisione(percorso, modo="r", *args, **kwargs):
            if percorso == tmp and modo in ("wb", "xb"):
                with open_reale(tmp, "xb") as f:
                    f.write(b"BBBB")
            return open_reale(percorso, modo, *args, **kwargs)

        with patch.object(raccolta, "_stesso_disco", return_value=False), \
                patch("builtins.open", side_effect=collisione):
            assert not raccolta.trasferisci(_voce(da, a), log=lambda _: None)
        with open(tmp, "rb") as f:
            assert f.read() == b"BBBB"
        with open(da, "rb") as f:
            assert f.read() == b"AAAA"
        assert not os.path.lexists(a)


def prova_annulla_preserva_file_e_storico():
    with tempfile.TemporaryDirectory() as d:
        originale = os.path.join(d, "original.mkv")
        copia = os.path.join(d, "copy.mkv")
        op = {"da": originale, "a": copia, "modo": "copia"}
        st = {"storico": [op], "fatti": {originale: {}}, "ignorati": []}
        with open(originale, "wb") as f:
            f.write(b"AAAA")
        with open(copia, "wb") as f:
            f.write(b"BBBB")
        with patch.object(raccolta, "stato", return_value=st), \
                patch.object(raccolta, "salva_stato") as salva:
            try:
                raccolta.annulla(op)
            except OSError:
                pass
            else:
                raise AssertionError("unsafe undo accepted")
            assert st["storico"] == [op] and not salva.called
            with open(copia, "rb") as f:
                assert f.read() == b"BBBB"
            with open(copia, "wb") as f:
                f.write(b"AAAA")
            op["identita"] = list(raccolta._impronta_temporaneo(copia))
            raccolta.annulla(op)
            assert not os.path.exists(copia) and os.path.isfile(originale)
            assert not st["storico"] and salva.called


def prova_annulla_spostamento_collisione():
    with tempfile.TemporaryDirectory() as d:
        originale = os.path.join(d, "original.mkv")
        copia = os.path.join(d, "moved.mkv")
        op = {"da": originale, "a": copia, "modo": "sposta"}
        st = {"storico": [op], "fatti": {originale: {}}, "ignorati": []}
        for p in (originale, copia):
            with open(p, "wb") as f:
                f.write(b"data")
        with patch.object(raccolta, "stato", return_value=st), \
                patch.object(raccolta, "salva_stato") as salva:
            try:
                raccolta.annulla(op)
            except OSError:
                pass
            else:
                raise AssertionError("collision accepted")
            assert st["storico"] == [op] and not salva.called
            assert os.path.isfile(originale) and os.path.isfile(copia)
            os.remove(originale)
            op["identita"] = list(raccolta._impronta_temporaneo(copia))
            raccolta.annulla(op)
            assert os.path.isfile(originale) and not os.path.exists(copia)
            assert not st["storico"]


def prova_annulla_identita_storica():
    for modo in ("copia", "sposta"):
        with tempfile.TemporaryDirectory() as d:
            da, a = (os.path.join(d, n) for n in ("source", "dest"))
            with open(a, "wb") as f:
                f.write(b"AAAA")
            if modo == "copia":
                with open(da, "wb") as f:
                    f.write(b"BBBB")
            op = {"da": da, "a": a, "modo": modo}
            st = {"storico": [op], "fatti": {da: {}}, "ignorati": []}
            with patch.object(raccolta, "stato", return_value=st), patch.object(raccolta, "salva_stato") as salva:
                for legacy in (True, False):
                    if not legacy:
                        op["identita"] = list(raccolta._impronta_temporaneo(a))
                        os.rename(a, a + ".old")
                    with open(a, "wb") as f:
                        f.write(b"BBBB")
                    try:
                        raccolta.annulla(op)
                    except OSError:
                        pass
                    else:
                        raise AssertionError("unverified undo accepted")
                    assert st["storico"] == [op] and not salva.called
                    with open(a, "rb") as f:
                        assert f.read() == b"BBBB"


def prova_trasferimento_identita_attesa():
    with tempfile.TemporaryDirectory() as d:
        da, a = (os.path.join(d, n) for n in ("source", "dest"))
        with open(da, "wb") as f:
            f.write(b"AAAA")
        attesa = raccolta._impronta_temporaneo(da)
        os.rename(da, da + ".old")
        with open(da, "wb") as f:
            f.write(b"BBBB")
        voce = _voce(da, a)
        assert not raccolta.trasferisci(voce, identita_attesa=attesa)
        assert not os.path.lexists(a)
        with open(da, "rb") as f:
            assert f.read() == b"BBBB"


def prova_coordinatore_attivita_lunga():
    from core import attivita, coordinatore
    with patch.object(time, "monotonic", return_value=100):
        i = attivita.inizia("Raccolta: test progress")
    try:
        ora = 100 + coordinatore.BLOCCATO_DOPO_S + 1
        with patch.object(time, "monotonic", return_value=ora):
            attivita.dettaglio(i, "50%")
            assert "Raccolta: test progress" in coordinatore.lavori_pesanti()
        with patch.object(time, "monotonic", return_value=ora + coordinatore.BLOCCATO_DOPO_S + 1):
            attivita.dettaglio(i, "50%")
            assert "Raccolta: test progress" not in coordinatore.lavori_pesanti()
            attivita.dettaglio(i, "51%")
            assert "Raccolta: test progress" in coordinatore.lavori_pesanti()
            attivita.dettaglio(i, "51%", frazione=0.510)
        with patch.object(time, "monotonic", return_value=ora + 2 * coordinatore.BLOCCATO_DOPO_S + 2):
            attivita.dettaglio(i, "51%", frazione=0.511)
            assert "Raccolta: test progress" in coordinatore.lavori_pesanti()
    finally:
        attivita.finisci(i)


def prova_progressi_telefono_coordinatore():
    from core import attivita, coordinatore
    with patch.object(time, "monotonic", return_value=100):
        i = attivita.inizia("Telefono: test")
        attivita.dettaglio(i, "1", 0.1)
    try:
        with patch.object(time, "monotonic", return_value=101 + coordinatore.BLOCCATO_DOPO_S):
            attivita.dettaglio(i, "1", 0.101)
            assert "Telefono: test" in coordinatore.lavori_pesanti()
    finally:
        attivita.finisci(i)


def prova_ammissione_atomica():
    """Two competing worker threads must produce exactly one winner."""
    from core import coordinatore
    partenza, verifica = threading.Barrier(2), threading.Barrier(2)
    esiti, errori = [], []

    def worker(testo):
        try:
            partenza.wait(timeout=5)
            try:
                with coordinatore.lavoro(testo):
                    esiti.append("ammesso")
                    verifica.wait(timeout=5)
            except coordinatore.Occupato:
                esiti.append("rimandato")
                verifica.wait(timeout=5)
        except Exception as exc:
            errori.append(exc)

    threads = [threading.Thread(target=worker, args=(t,), daemon=True)
               for t in ("Backup: simulated", "Cerco sigle: simulated")]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)
    assert not errori and not any(t.is_alive() for t in threads), errori
    assert sorted(esiti) == ["ammesso", "rimandato"], esiti
    with coordinatore.lavoro("Telefono: next"):
        pass


def prova_prenotazione_stop_errore_e_stallo():
    from core import coordinatore
    stop = threading.Event()
    with patch.object(time, "monotonic", return_value=100):
        with coordinatore.lavoro("Backup: owner", stop=stop):
            stop.set()  # requesting cancellation is not completion
            with patch.object(time, "monotonic", return_value=101 + coordinatore.BLOCCATO_DOPO_S):
                assert coordinatore.occupato(ignora="Backup") == "Backup: owner"
                for testo in ("Backup: owner", "Raccolta: other"):
                    try:
                        with coordinatore.lavoro(testo):
                            raise AssertionError("Owner bypass")
                    except coordinatore.Occupato:
                        pass
    try:
        with coordinatore.lavoro("Telefono: cancelled", stop=stop):
            raise AssertionError("Cancelled worker started")
    except InterruptedError:
        pass
    try:
        with coordinatore.lavoro("Telefono: error"):
            raise ValueError("simulated failure")
    except ValueError:
        pass
    with coordinatore.lavoro("Backup: next"):
        pass


def prova_registro_legacy_fermo_non_autorizza():
    """Only explicit completion permits another worker, even for legacy registrations."""
    from core import attivita, coordinatore
    with patch.object(time, "monotonic", return_value=100):
        i = attivita.inizia("Backup: legacy")
    try:
        with patch.object(time, "monotonic", return_value=101 + coordinatore.BLOCCATO_DOPO_S):
            assert "Backup: legacy" not in coordinatore.lavori_pesanti()
            try:
                with coordinatore.lavoro("Telefono: competing"):
                    raise AssertionError("Stale registration bypassed")
            except coordinatore.Occupato:
                pass
    finally:
        attivita.finisci(i)
    with coordinatore.lavoro("Telefono: after completion"):
        pass


def prova_ammissione_priorita_streaming():
    from types import SimpleNamespace
    from core import coordinatore
    app = SimpleNamespace(guardando=True, gioco=False)
    with patch.object(coordinatore, "basso_regime", return_value=True):
        for testo in ("Aggiornamento", "Raccolta: annullamento"):
            try:
                with coordinatore.lavoro(testo, app):
                    raise AssertionError("Operation admitted during playback: " + testo)
            except coordinatore.Occupato:
                pass
        for testo in ("Raccolta", "Telefono", "Backup"):
            with coordinatore.lavoro(testo, app):
                pass
        assert coordinatore.limite_telefono(app) == coordinatore.VELOCITA_TELEFONO
    with patch.object(coordinatore, "basso_regime", return_value=False):
        for testo in ("Raccolta", "Telefono", "Backup"):
            try:
                with coordinatore.lavoro(testo, app):
                    raise AssertionError("Playback pause ignored")
            except coordinatore.Occupato:
                pass


def prova_ammissione_priorita_gioco():
    from types import SimpleNamespace
    from core import coordinatore
    app = SimpleNamespace(guardando=False, gioco=True)
    for testo in ("Backup", "Cerco sigle", "Aggiornamento"):
        try:
            with coordinatore.lavoro(testo, app):
                raise AssertionError("Operation admitted during fullscreen game: " + testo)
        except coordinatore.Occupato:
            pass
    for testo in ("Raccolta", "Telefono"):
        with coordinatore.lavoro(testo, app):
            pass
    assert coordinatore.occupato(app, ignora="Backup") == "c'è un gioco a schermo intero"
    app.gioco = False
    with coordinatore.lavoro("Backup", app):
        pass


def prova_raccolta_rispetta_prenotazione():
    from core import coordinatore
    with patch.object(raccolta, "_raccogli", return_value=([], [])) as giro, \
            patch.object(raccolta.catalogo, "correzioni") as correzioni:
        with coordinatore.lavoro("Backup: owner"):
            for fn in (lambda: raccolta.raccogli("dest"), lambda: raccolta.conferma({}),
                       lambda: raccolta.annulla({})):
                try:
                    fn()
                    raise AssertionError("Collection bypassed admission")
                except coordinatore.Occupato:
                    pass
            giro.assert_not_called()
            correzioni.assert_not_called()
        assert raccolta.raccogli("dest") == ([], [])
        giro.assert_called_once()


def prova_cambio_destinazione_conserva_pendenti_e_rifiuta_conferme_vecchie():
    with tempfile.TemporaryDirectory() as d:
        sorg, dest, (v1, _) = _voci_progresso(d)
        nuova = os.path.join(d, "nuova")
        os.makedirs(nuova)
        v1 = dict(v1, stato=raccolta.media.CONTROLLARE, motivo="Titolo incerto", revisione="prima")
        config = {"raccolta_destinazione": dest, "cartella_media": dest,
                  "racc_da_confermare": {"old": {"sorgente": v1["sorgente"], "revisione": "prima"}}}
        with patch.object(raccolta, "_file_stato", return_value=os.path.join(d, "stato.json")), \
                patch.object(raccolta.impostazioni, "carica", return_value=config), \
                patch.object(raccolta.impostazioni, "imposta", side_effect=lambda k, v: config.update({k: v})), \
                patch.object(raccolta, "cartelle", return_value=[{"percorso": sorg, "modo": "sposta"}]), \
                patch.object(raccolta.catalogo, "correzioni", return_value={"conferma": set()}) as correzioni, \
                patch.object(raccolta.catalogo, "salva_correzioni"), \
                patch.object(raccolta, "esegui", return_value=[]) as trasferimenti:
            stato = raccolta.stato()
            stato["da_controllare"][v1["sorgente"]] = v1
            raccolta.salva_stato(stato)
            raccolta.imposta_destinazione(nuova)
            pendente = raccolta.stato()["da_controllare"][v1["sorgente"]]
            assert pendente["nuovo"] == v1["nuovo"] and pendente["richiede_verifica"]
            assert not pendente["destinazione"] and pendente["revisione"] != "prima"
            assert not raccolta.confermabile(pendente, nuova)
            for proposta in (v1, pendente):
                try:
                    raccolta.conferma(proposta)
                except OSError:
                    pass
                else:
                    raise AssertionError("Conferma obsoleta accettata")
            correzioni.assert_not_called()
            trasferimenti.assert_not_called()

            verificata = dict(v1, destinazione=os.path.join(nuova, v1["nuovo"]))
            verificata.pop("revisione")
            with patch.object(raccolta, "esamina", return_value=([], [verificata])):
                raccolta.raccogli(nuova, log=lambda _: None)
            corrente = raccolta.stato()["da_controllare"][v1["sorgente"]]
            assert raccolta.confermabile(corrente, nuova)
            assert corrente["revisione"] != "prima" and not corrente.get("richiede_verifica")
            assert raccolta.gestisci_risposte(["racc:ok:old"]) == 0
            trasferimenti.reset_mock()
            raccolta.conferma(corrente)
            assert trasferimenti.call_args.args[0] == [corrente]
            assert os.path.isfile(v1["sorgente"]) and not os.path.exists(v1["destinazione"])


def prova_cambio_destinazione_non_interferisce_con_raccolta_attiva():
    with tempfile.TemporaryDirectory() as d:
        config = {"raccolta_destinazione": d}
        with patch.object(raccolta.impostazioni, "carica", return_value=config), \
                patch.object(raccolta.impostazioni, "imposta") as imposta:
            with raccolta._in_corso:
                try:
                    raccolta.imposta_destinazione(os.path.join(d, "altra"))
                except OSError:
                    pass
                else:
                    raise AssertionError("Destinazione cambiata durante un trasferimento")
            imposta.assert_not_called()


def prova_pubblicazione_windows_write_through():
    import ctypes
    from unittest.mock import Mock
    move = Mock(return_value=1)
    dll = Mock(MoveFileExW=move)
    with patch.object(ctypes, "WinDLL", return_value=dll, create=True):
        raccolta._sposta_windows("source", "destination")
        move.assert_called_once_with("source", "destination", 0x8)
        move.reset_mock()
        raccolta._sposta_windows("journal.tmp", "journal.json", sostituisci=True)
        move.assert_called_once_with("journal.tmp", "journal.json", 0x9)
        move.return_value = 0
        with patch.object(ctypes, "get_last_error", return_value=183, create=True), \
                patch.object(ctypes, "WinError", return_value=FileExistsError("collision"), create=True):
            try:
                raccolta._sposta_windows("source", "destination")
            except FileExistsError:
                pass
            else:
                raise AssertionError("Windows publication failure ignored")
    if os.name == "nt":
        with tempfile.TemporaryDirectory() as d:
            da, a = os.path.join(d, "source"), os.path.join(d, "destination")
            with open(da, "wb") as f:
                f.write(b"source")
            with open(a, "wb") as f:
                f.write(b"existing")
            try:
                raccolta._pubblica_senza_sovrascrivere(da, a)
            except OSError:
                pass
            else:
                raise AssertionError("Existing destination overwritten")
            with open(da, "rb") as f:
                assert f.read() == b"source"
            with open(a, "rb") as f:
                assert f.read() == b"existing"
            os.unlink(a)
            assert raccolta._pubblica_senza_sovrascrivere(da, a)
            assert not os.path.exists(da)
            with open(a, "rb") as f:
                assert f.read() == b"source"


def prova_persistenza_file_riutilizzati():
    for duplicato in (True, False):
        with tempfile.TemporaryDirectory() as d:
            _, _, (v,) = _voci_progresso(d, 1)
            da, a = v["sorgente"], v["destinazione"]
            v["modo"] = "sposta"
            v["gia_presente"] = duplicato
            riuso = a if duplicato else a + ".dd_parziale"
            with open(riuso, "wb") as f:
                f.write(b"video di prova")
            ora = time.time() - 600
            os.utime(riuso, (ora, ora))
            journal = []
            with patch.object(raccolta, "_stesso_disco", return_value=False):
                with patch.object(raccolta.os, "fsync", side_effect=OSError("flush failed")):
                    assert not raccolta.trasferisci(v, log=lambda _: None,
                                                   prepara=lambda *args: journal.append(args))
                assert not journal and os.path.isfile(da) and os.path.isfile(riuso)
                with open(riuso, "rb") as f:
                    assert f.read() == b"video di prova"
                assert raccolta.trasferisci(v, log=lambda _: None,
                                            prepara=lambda *args: journal.append(args))
                assert len(journal) == 1 and not os.path.exists(da)
                with open(a, "rb") as f:
                    assert f.read() == b"video di prova"


def prova_persistenza_identita_handle():
    with tempfile.TemporaryDirectory() as d:
        da = os.path.join(d, "file")
        with open(da, "wb") as f:
            f.write(b"content")
        attesa = raccolta._impronta(da)
        assert raccolta._persisti_file(da, attesa)
        # A stale path identity must fail before any flush.
        diversa = attesa[:1] + (attesa[1] + 1,) + attesa[2:]
        with patch.object(raccolta.os, "fsync") as flush:
            assert not raccolta._persisti_file(da, diversa)
            flush.assert_not_called()


def prova_persistenza_spostamento_stesso_disco():
    with tempfile.TemporaryDirectory() as d:
        _, _, (v,) = _voci_progresso(d, 1)
        da, a = v["sorgente"], v["destinazione"]
        v["modo"] = "sposta"
        journal = []
        with patch.object(raccolta, "_stesso_disco", return_value=True):
            with patch.object(raccolta.os, "fsync", side_effect=OSError("flush failed")):
                assert not raccolta.trasferisci(v, log=lambda _: None,
                                               prepara=lambda *args: journal.append(args))
            assert not journal and os.path.isfile(da) and not os.path.exists(a)
            assert raccolta.trasferisci(v, log=lambda _: None,
                                        prepara=lambda *args: journal.append(args))
            assert len(journal) == 1 and not os.path.exists(da)
            with open(a, "rb") as f:
                assert f.read() == b"video di prova"


def prova_diagnostica_esiti_e_limite():
    with tempfile.TemporaryDirectory() as d:
        _, _, (v1, v2, v3) = _voci_progresso(d, 3)
        stop = threading.Event()
        with patch.object(raccolta, "_file_stato", return_value=os.path.join(d, "stato.json")), \
                patch.object(raccolta, "_stesso_disco", return_value=True):
            assert raccolta.esegui([v1], log=lambda _: None) == [v1]
            # Real collision: neither existing file is touched.
            with open(v2["destinazione"], "wb") as f:
                f.write(b"collisione")
            assert raccolta.esegui([v2], log=lambda _: None) == []
            assert os.path.isfile(v2["sorgente"])
            with open(v2["destinazione"], "rb") as f:
                assert f.read() == b"collisione"

            def interrompi(fatti, totale):
                stop.set()

            with patch.object(raccolta, "_stesso_disco", return_value=False):
                assert raccolta.esegui([v3], log=lambda _: None, stop=stop,
                                       avanzamento=lambda i, n, f, t: interrompi(f, t)) == []
            assert os.path.isfile(v3["sorgente"])
            s = raccolta.stato()
            eventi = s["diagnostica_trasferimenti"]
            assert [e["esito"] for e in eventi] == ["completato", "fallito", "interrotto"]
            assert all(d not in str(e) for e in eventi)
            assert len(s["storico"]) == 1
            for i in range(510):
                raccolta._evento_trasferimento(s, v2, "fallito", "test", str(i))
            raccolta.salva_stato(s)
            eventi = raccolta.stato()["diagnostica_trasferimenti"]
            assert len(eventi) == 500 and eventi[0]["id"] == "10" and eventi[-1]["id"] == "509"
            assert len(raccolta.stato()["storico"]) == 1
            # A diagnostic-only write failure cannot prevent a later safe transfer.
            salva = raccolta.salva_stato
            def errore_diagnostica(s):
                if s["diagnostica_trasferimenti"][-1]["esito"] == "in_corso":
                    raise OSError("diagnostic write failure")
                salva(s)
            os.remove(v2["destinazione"])
            with patch.object(raccolta, "salva_stato", side_effect=errore_diagnostica):
                assert raccolta.esegui([v2], log=lambda _: None) == [v2]
            assert not os.path.exists(v2["sorgente"])
            assert raccolta.stato()["diagnostica_trasferimenti"][-1]["esito"] == "completato"


def prova_diagnostica_arresto_prima_del_journal():
    with tempfile.TemporaryDirectory() as d:
        _, _, (v,) = _voci_progresso(d, 1)
        with patch.object(raccolta, "_file_stato", return_value=os.path.join(d, "stato.json")):
            # Simulate termination before any verified publication journal exists.
            raccolta._salva_evento_trasferimento(v, "in_corso", "avviato")
            assert raccolta._recupera_acquisizioni(lambda _: None) == []
            assert raccolta._recupera_acquisizioni(lambda _: None) == []
            s = raccolta.stato()
            assert len(s["diagnostica_trasferimenti"]) == 1
            assert s["diagnostica_trasferimenti"][0]["esito"] == "interrotto"
            assert not s["storico"] and not s["in_attesa"]
            assert os.path.isfile(v["sorgente"]) and not os.path.exists(v["destinazione"])


def prova_stato_corrotto_blocca_mutazioni_e_trasferimenti():
    # An unreadable or structurally corrupt journal is not a new profile.
    for contenuto in (b'{"in_attesa":', b'{"in_attesa": []}', b'{"storico": {}}'):
        with tempfile.TemporaryDirectory() as d:
            _, dest, (v,) = _voci_progresso(d, 1)
            percorso = os.path.join(d, "stato.json")
            with open(percorso, "wb") as f:
                f.write(contenuto)
            with patch.object(raccolta, "_file_stato", return_value=percorso), \
                 patch.object(raccolta, "trasferisci", side_effect=AssertionError("transfer must not start")):
                for azione in (lambda: raccolta.esegui([v], log=lambda _: None),
                               lambda: raccolta._recupera_acquisizioni(lambda _: None),
                               lambda: raccolta._raccogli(dest, lambda _: None, None, None),
                               lambda: raccolta.ignora(v)):
                    try:
                        azione()
                    except ValueError:
                        pass
                    else:
                        raise AssertionError("corrupt Collection state accepted")
                with open(percorso, "rb") as f:
                    assert f.read() == contenuto
                assert os.path.isfile(v["sorgente"]) and not os.path.exists(v["destinazione"])


def prova_corruzione_dopo_verifica_preserva_originale():
    with tempfile.TemporaryDirectory() as d:
        _, _, (v,) = _voci_progresso(d, 1)
        percorso = os.path.join(d, "stato.json")
        contenuto = b'{"in_attesa":'
        # Simulate a state failure after transfer admission, before publication.
        def corrompi(*args):
            with open(percorso, "wb") as f:
                f.write(contenuto)
            return True

        with patch.object(raccolta, "_file_stato", return_value=percorso), \
             patch.object(raccolta, "_stesso_disco", return_value=True), \
             patch.object(raccolta, "_persisti_file", side_effect=corrompi), \
             patch.object(raccolta, "_pubblica_senza_sovrascrivere") as pubblica:
            try:
                raccolta.esegui([v], log=lambda _: None)
            except ValueError:
                pass
            else:
                raise AssertionError("publication permitted with corrupt journal")
            pubblica.assert_not_called()
            with open(percorso, "rb") as f:
                assert f.read() == contenuto
            assert os.path.isfile(v["sorgente"]) and not os.path.exists(v["destinazione"])


def prova_finalizzazione_errore_riprova_e_duplicato():
    with tempfile.TemporaryDirectory() as d:
        da = os.path.join(d, "film.mkv")
        a = os.path.join(d, "dest", "film.mkv")
        contenuto = b"fixture finalizzazione"
        with open(da, "wb") as f:
            f.write(contenuto)
        v = _voce(da, a)
        progressi = []
        def progresso(fatti, totale):
            progressi.append((fatti, totale))
            if fatti == totale:
                assert os.path.isfile(da)
                assert not os.path.exists(a)
        with patch.object(raccolta, "_stesso_disco", return_value=False):
            with patch.object(raccolta, "_pubblica_senza_sovrascrivere", return_value=False):
                assert not raccolta.trasferisci(v, avanzamento=progresso)
            assert progressi[-1] == (len(contenuto), len(contenuto))
            assert os.path.isfile(da) and not os.path.exists(a)
            tmp = a + ".dd_parziale"
            with open(tmp, "rb") as f:
                assert f.read() == contenuto
            passato = time.time() - 180
            os.utime(tmp, (passato, passato))
            assert raccolta.trasferisci(v)
            assert not raccolta.trasferisci(v)
            assert not os.path.exists(da) and not os.path.exists(tmp)
            assert os.listdir(os.path.dirname(a)) == ["film.mkv"]
            with open(a, "rb") as f:
                assert f.read() == contenuto


def prova_conferme_simultanee():
    from core import coordinatore
    with tempfile.TemporaryDirectory() as d:
        da = os.path.join(d, "film.mkv")
        a = os.path.join(d, "dest", "film.mkv")
        with open(da, "wb") as f:
            f.write(b"fixture")
        v = _voce(da, a)
        entrato, libera = threading.Event(), threading.Event()
        esiti = []
        def esegui(*args, **kwargs):
            entrato.set()
            assert libera.wait(5)
            return [v]
        def primo():
            try:
                esiti.append(raccolta.conferma(v))
            except Exception as exc:
                esiti.append(exc)
        with patch.object(raccolta, "stato", return_value={"da_controllare": {da:v}}), \
             patch.object(raccolta, "confermabile", return_value=True), \
             patch.object(raccolta, "_destinazione_attuale", return_value=os.path.dirname(a)), \
             patch.object(raccolta, "cartelle", return_value=[{"percorso":d,"modo":"sposta"}]), \
             patch.object(raccolta, "conflitto", return_value=False), \
             patch.object(raccolta.catalogo, "correzioni", return_value={"conferma":set()}), \
             patch.object(raccolta.catalogo, "salva_correzioni"), \
             patch.object(raccolta, "esegui", side_effect=esegui) as trasferimento:
            t = threading.Thread(target=primo, daemon=True)
            t.start()
            try:
                assert entrato.wait(5), esiti
                try:
                    raccolta.conferma(v)
                except coordinatore.Occupato:
                    pass
                else:
                    raise AssertionError("Second confirmation admitted")
            finally:
                libera.set()
                t.join(5)
            assert not t.is_alive() and esiti == [[v]], esiti
            assert trasferimento.call_count == 1


def prova_snapshot_finalizzazione_attivita():
    from core import attivita
    from collections import deque
    with tempfile.TemporaryDirectory() as d:
        _, _, (v,) = _voci_progresso(d, 1)
        osservati = []
        def trasferimento(voce, log, avanzamento, **kwargs):
            avanzamento(voce["dimensione"], voce["dimensione"])
            attive, finite = attivita.adesso()
            osservati.extend(attive)
            assert not finite
            assert not os.path.exists(voce["destinazione"])
            return False
        with patch.object(attivita, "_in_corso", {}), \
             patch.object(attivita, "_finiti", deque(maxlen=30)), \
             patch.object(raccolta, "_file_stato", return_value=os.path.join(d, "stato.json")), \
             patch.object(raccolta, "trasferisci", side_effect=trasferimento):
            with attivita.lavoro("Sposto il file"), attivita.lavoro("Raccolta: conferma file"):
                assert raccolta.esegui([v], log=lambda _: None) == []
            attive, finite = attivita.adesso()
            assert not attive
            assert raccolta.stato()["diagnostica_trasferimenti"][-1]["esito"] == "fallito"
            assert os.path.isfile(v["sorgente"])
            assert all((x.get("frazione") or 0) < 1 for x in osservati), osservati
            righe = attivita.raggruppa(osservati)
            assert len(righe) == 1 and righe[0]["testo"].startswith("Raccolta: sposto"), righe
            righe = attivita.raggruppa(finite)
            assert len(righe) == 1 and righe[0]["esito"].startswith("non completato"), righe


def prova_avanzamento_reale_non_finisce_prima_della_pubblicazione():
    from core import attivita
    from collections import deque
    with tempfile.TemporaryDirectory() as d:
        _, _, (v,) = _voci_progresso(d, 1)
        passi, originale = [], attivita.dettaglio

        def dettaglio(i, testo, frazione=None):
            assert not os.path.exists(v["destinazione"])
            passi.append((testo, frazione))
            originale(i, testo, frazione)
        with patch.object(attivita, "_in_corso", {}), patch.object(attivita, "_finiti", deque(maxlen=30)), \
                patch.object(raccolta, "_file_stato", return_value=os.path.join(d, "stato.json")), \
                patch.object(raccolta, "_stesso_disco", return_value=False), \
                patch.object(attivita, "dettaglio", side_effect=dettaglio):
            assert raccolta.esegui([v], log=lambda _: None) == [v]
            frazioni = [f for _, f in passi]
            assert frazioni == sorted(frazioni) and frazioni[-1] < 1, passi
            assert [t.split(":")[0] for t, _ in passi] == ["controllo del file", "prova di riproduzione", "copia", "controllo della copia", "concludo"], passi
            assert frazioni[0] == 0.0, passi
            assert [x["esito"] for x in attivita.adesso()[1]] == ["ok"]


def prova_attivita_una_riga_errori_e_lavori_indipendenti():
    from core import attivita
    from core.ui_web_pagine import Lavori
    from collections import deque

    def giro(fn):
        with patch.object(attivita, "_in_corso", {}), patch.object(attivita, "_finiti", deque(maxlen=30)):
            lavori = Lavori()
            assert lavori.avvia("raccolta", "Sposto il file", fn)
            fine = time.time() + 5
            while lavori.in_corso("raccolta") and time.time() < fine:
                time.sleep(0.01)
            return [(x["testo"], x["esito"]) for x in attivita.raggruppa(attivita.adesso()[1] + lavori.storico())]

    def interno(errore=None, fuori=None, altro=False):
        def fn(log):
            with attivita.lavoro("Raccolta: conferma file"), attivita.lavoro("Raccolta: sposto A"):
                if altro:   # un altro thread non fa parte di questa operazione, anche se parte adesso
                    t = threading.Thread(target=lambda: attivita.finisci(attivita.inizia("Backup del giorno")))
                    t.start()
                    t.join()
                if errore:
                    raise OSError(errore)
            if fuori:
                raise OSError(fuori)
        return fn
    assert giro(interno()) == [("Raccolta: sposto A", "ok")]
    assert sorted(giro(interno(altro=True))) == [("Backup del giorno", "ok"), ("Raccolta: sposto A", "ok")]
    assert giro(interno("disco pieno")) == [("Raccolta: sposto A", "errore: disco pieno")]
    # un errore nato dopo, fuori dal trasferimento riuscito, non si nasconde
    assert giro(interno(fuori="registro")) == [("Raccolta: sposto A", "ok"), ("Non riuscito: registro", "errore")]
    # l'avanzamento scritto dall'operazione esterna resta visibile sull'unica riga
    padre = {"id": 1, "padre": None, "testo": "giro", "dettaglio": "3 di 9", "frazione": 0.3}
    assert attivita.raggruppa([{"id": 2, "padre": 1, "testo": "file", "dettaglio": ""}, padre]) == [
        {"id": 2, "padre": 1, "testo": "file", "dettaglio": "3 di 9", "frazione": 0.3}]


def prova_arresto_improvviso_copia_e_prepubblicazione():
    import subprocess
    from pathlib import Path

    # A separate interpreter exits without running finally blocks or closing Python files.
    child = r"""
import os, sys
from unittest.mock import patch
from core import raccolta
da, a, fase = sys.argv[1:]
voce = dict(sorgente=da, destinazione=a, modo="sposta",
            dimensione=os.path.getsize(da), rel=os.path.basename(da))
def avanzamento(fatti, totale):
    if fase == "copia" and 0 < fatti < totale:
        os._exit(73)
def prepara(*args):
    if fase == "prepubblicazione":
        os._exit(73)
with patch.object(raccolta, "_stesso_disco", return_value=False), patch.object(raccolta.qualita, "riproducibile", return_value=""):
    raccolta.trasferisci(voce, avanzamento=avanzamento, prepara=prepara)
sys.exit(74)
"""
    for fase in ("copia", "prepubblicazione"):
        with tempfile.TemporaryDirectory() as d:
            da = Path(d) / "originale.mkv"
            a = Path(d) / "dest" / "originale.mkv"
            tmp = Path(str(a) + ".dd_parziale")
            dati = b"a" * (8 * 1024 * 1024) + b"b" * (2 * 1024 * 1024)
            da.write_bytes(dati)
            voce = _voce(str(da), str(a))
            esito = subprocess.run(
                [sys.executable, "-c", child, str(da), str(a), fase],
                cwd=os.path.dirname(QUI), timeout=60, capture_output=True)
            assert esito.returncode == 73, (fase, esito.returncode, esito.stderr)
            assert da.read_bytes() == dati and not a.exists()
            assert tmp.is_file()
            if fase == "copia":
                assert 0 < tmp.stat().st_size < len(dati)
            else:
                assert tmp.read_bytes() == dati
            # Simulate expiry of the existing 120-second active-copy guard.
            vecchio = time.time() - 180
            os.utime(tmp, (vecchio, vecchio))
            with patch.object(raccolta, "_stesso_disco", return_value=False):
                assert raccolta.trasferisci(voce), fase
                assert not raccolta.trasferisci(voce), fase
            assert a.read_bytes() == dati and not da.exists() and not tmp.exists()
            assert list(a.parent.iterdir()) == [a]



def prova_arresto_improvviso_dopo_pubblicazione():
    import json
    import subprocess

    child = r"""
import json, os, sys
from unittest.mock import patch
from core import raccolta
voce, stato, stesso = json.loads(sys.argv[1])
salva = raccolta.salva_stato
def arresto(s):
    if s["fatti"]:
        os._exit(73)
    salva(s)
with patch.object(raccolta, "_file_stato", return_value=stato), \
        patch.object(raccolta, "_stesso_disco", return_value=stesso), \
        patch.object(raccolta, "salva_stato", side_effect=arresto), \
        patch.object(raccolta.qualita, "riproducibile", return_value=""):
    raccolta.esegui([voce], log=lambda _: None)
sys.exit(74)
"""
    for modo, stesso in (("sposta", True), ("sposta", False), ("copia", False)):
        with tempfile.TemporaryDirectory() as d:
            sorg, dest, (v,) = _voci_progresso(d, 1)
            v["modo"] = modo
            stato = os.path.join(d, "stato.json")
            esito = subprocess.run(
                [sys.executable, "-c", child, json.dumps([v, stato, stesso])],
                cwd=os.path.dirname(QUI), timeout=60, capture_output=True)
            assert esito.returncode == 73, (modo, stesso, esito.stderr)
            assert os.path.exists(v["sorgente"]) == (modo == "copia")
            with open(v["destinazione"], "rb") as f:
                assert f.read() == b"video di prova"
            with patch.object(raccolta, "_file_stato", return_value=stato), \
                    patch.object(raccolta, "esamina", return_value=([], [])):
                assert v["sorgente"] in raccolta.stato()["in_attesa"]
                assert not raccolta.stato()["storico"]
                eventi = []
                assert raccolta.raccogli(dest, log=lambda _: None, dopo=eventi.extend) == ([v], [])
                assert raccolta.raccogli(dest, log=lambda _: None, dopo=eventi.extend) == ([], [])
                assert eventi == [v]
                finale = raccolta.stato()
                assert len(finale["storico"]) == 1 and not finale["in_attesa"]
                assert len(finale["diagnostica_trasferimenti"]) == 1
                assert finale["diagnostica_trasferimenti"][0]["esito"] == "recuperato"
            assert os.listdir(dest) == [os.path.basename(v["destinazione"])]



def prova_f25_02_dimensione_non_dimostra_qualita():
    # A bigger or smaller version is not evidence of equivalent streams,
    # edition or a safe upgrade. Existing collision protection must hold.
    with tempfile.TemporaryDirectory() as d:
        sorg, dest = os.path.join(d, "download"), os.path.join(d, "libreria")
        os.makedirs(sorg)
        os.makedirs(dest)
        rel = "Film fixture (2008).mkv"
        da, a = os.path.join(sorg, rel), os.path.join(dest, rel)
        originale = b"original video and unique tracks"
        with open(a, "wb") as f:
            f.write(originale)
        v = {"rel": rel, "originale": rel, "nuovo": rel, "tipo": "film",
             "stato": raccolta.media.SICURO, "motivo": ""}
        for candidato in (b"short", b"different edition" * 100):
            with open(da, "wb") as f:
                f.write(candidato)
            with patch.object(raccolta, "cartelle", return_value=[{"percorso": sorg}]), \
                    patch.object(raccolta, "nuovi", return_value={sorg: {rel: (len(candidato), da)}}), \
                    patch.object(raccolta.media, "verifica_nomi", return_value=[v]), \
                    patch.object(raccolta.catalogo, "correzioni", return_value={"conferma": set()}), \
                    patch.object(raccolta.tmdb, "attivo", return_value=True), \
                    patch.object(raccolta.tmdb, "cerca_film", return_value={"id": 1001}), \
                    patch.object(raccolta.tmdb, "dettagli_film", return_value={"durata": 120}), \
                    patch.object(raccolta.analisi_video, "durata_minuti", return_value=120):
                pronti, dubbi = raccolta.esamina(dest, {"fatti": {}, "ignorati": []})
            assert not pronti and len(dubbi) == 1
            assert dubbi[0]["stato"] == raccolta.media.CONTROLLARE
            assert not dubbi[0].get("gia_presente")
            assert not raccolta.trasferisci(dubbi[0], log=lambda _: None)
            with open(a, "rb") as f:
                assert f.read() == originale
            with open(da, "rb") as f:
                assert f.read() == candidato


def prova_f25_02_tracce_edizioni_reali():
    # Real synthetic containers with different streams and edition tags.
    # No external media or network; missing tools are explicitly reported.
    import json
    import shutil
    import subprocess
    from pathlib import Path
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        print("F25.02 stream/edition fixture SKIPPED: ffmpeg/ffprobe unavailable")
        return

    def genera(path, size, lingue, edizione):
        cmd = [ffmpeg, "-nostdin", "-v", "error", "-f", "lavfi", "-i",
               f"color=c=blue:s={size}:r=10:d=1"]
        for i in range(len(lingue)):
            cmd += ["-f", "lavfi", "-i", f"sine=frequency={440 + 110*i}:duration=1"]
        cmd += ["-map", "0:v:0"]
        for i, lingua in enumerate(lingue):
            cmd += ["-map", f"{i+1}:a:0", f"-metadata:s:a:{i}", f"language={lingua}"]
        cmd += ["-c:v", "mpeg4", "-c:a", "pcm_s16le", "-metadata",
                f"title={edizione}", "-t", "1", str(path)]
        subprocess.run(cmd, check=True, capture_output=True, timeout=30)

    def descrivi(path):
        dati = json.loads(subprocess.run(
            [ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
            check=True, capture_output=True, timeout=30).stdout)
        video = next(s for s in dati["streams"] if s["codec_type"] == "video")
        audio = {s.get("tags", {}).get("language") for s in dati["streams"]
                 if s["codec_type"] == "audio"}
        return (video["width"], video["height"], audio,
                dati["format"].get("tags", {}).get("title"))

    with tempfile.TemporaryDirectory() as d:
        sorg, dest = Path(d) / "download", Path(d) / "libreria"
        sorg.mkdir()
        dest.mkdir()
        rel = "Film fixture (2008).mkv"
        da, a = sorg / rel, dest / rel
        genera(a, "320x240", ["ita", "eng"], "Theatrical")
        originale = a.read_bytes()
        assert descrivi(a) == (320, 240, {"ita", "eng"}, "Theatrical")
        for size, lingue, edizione, dimensioni in (
                ("160x120", ["ita", "eng"], "Theatrical", (160, 120)),
                ("640x480", ["eng"], "Theatrical", (640, 480)),
                ("640x480", ["ita", "eng"], "Extended", (640, 480))):
            genera(da, size, lingue, edizione)
            candidato = da.read_bytes()
            assert descrivi(da) == (*dimensioni, set(lingue), edizione)
            v = {"rel": rel, "originale": rel, "nuovo": rel, "tipo": "film",
                 "stato": raccolta.media.SICURO, "motivo": ""}
            # Keep title matching/duration independent of the one-second fixture;
            # real stream metadata above is verified, not provided to the app.
            with patch.object(raccolta, "cartelle", return_value=[{"percorso": str(sorg)}]), \
                    patch.object(raccolta, "nuovi", return_value={str(sorg): {rel: (len(candidato), str(da))}}), \
                    patch.object(raccolta.media, "verifica_nomi", return_value=[v]), \
                    patch.object(raccolta.catalogo, "correzioni", return_value={"conferma": set()}), \
                    patch.object(raccolta.tmdb, "attivo", return_value=True), \
                    patch.object(raccolta.tmdb, "cerca_film", return_value={"id": 1001}), \
                    patch.object(raccolta.tmdb, "dettagli_film", return_value={"durata": 120}), \
                    patch.object(raccolta.analisi_video, "durata_minuti", return_value=120):
                pronti, dubbi = raccolta.esamina(str(dest), {"fatti": {}, "ignorati": []})
            assert not pronti and len(dubbi) == 1
            assert dubbi[0]["stato"] == raccolta.media.CONTROLLARE
            assert not dubbi[0].get("gia_presente")
            assert not raccolta.trasferisci(dubbi[0], log=lambda _: None)
            assert a.read_bytes() == originale and da.read_bytes() == candidato
            da.unlink()
        print("F25.02 stream/edition fixture: 3 verified collisions preserved")


def prova_f25_02_ripristino_registro_collisione_film():
    # Simulate a restored pre-acquisition journal with both files still present.
    from pathlib import Path
    with tempfile.TemporaryDirectory() as d:
        sorg, dest, (v,) = _voci_progresso(d, 1)
        da, a = Path(v["sorgente"]), Path(v["destinazione"])
        a.parent.mkdir(parents=True, exist_ok=True)
        originale = da.read_bytes()
        diverso = bytes(b ^ 255 for b in originale)
        assert diverso != originale and len(diverso) == len(originale)
        a.write_bytes(diverso)
        os.utime(a, ns=(da.stat().st_atime_ns, da.stat().st_mtime_ns))
        with patch.object(raccolta, "_file_stato", return_value=os.path.join(d, "stato.json")), patch.object(raccolta, "_stesso_disco", return_value=True):
            for _ in range(2):
                assert not raccolta.trasferisci(v, log=lambda _: None)
                assert da.read_bytes() == originale
                assert a.read_bytes() == diverso
                assert not raccolta.stato()["fatti"]
        print("F25.02 restored journal: equal-size different files preserved twice", flush=True)


def prova_preallocazione_e_ripresa():
    # A full-size but paused file, with an empty region crossing the read boundary.
    for stesso in (True, False):
        with tempfile.TemporaryDirectory() as d:
            da, a = os.path.join(d, "film.mkv"), os.path.join(d, "lib", "film.mkv")
            dati = b"a" * (8 * 1024 * 1024 - 512 * 1024) + bytes(1024 * 1024) + b"b" * 512 * 1024
            with open(da, "wb") as f:
                f.write(dati)
            v = _voce(da, a)
            messaggi = []
            with patch.object(raccolta, "_stesso_disco", return_value=stesso), patch.object(raccolta.in_uso, "aperto", return_value=False):
                assert not raccolta.trasferisci(v, log=messaggi.append)
                assert any("zona di dati vuoti" in m for m in messaggi)
                assert os.path.isfile(da) and not os.path.lexists(a)
                assert not os.path.lexists(a + ".dd_parziale")
                with patch.object(raccolta, "_file_stato", return_value=os.path.join(d, "stato.json")), \
                     patch.object(raccolta, "_pronto", return_value=True):
                    assert raccolta.esegui([v], log=lambda _: None) == []
                    evento = raccolta.stato()["diagnostica_trasferimenti"][-1]
                    assert evento["motivo"] == "video_dati_vuoti" and evento["esito"] == "fallito"
                    assert d not in str(evento)
                    assert os.path.isfile(da) and not os.path.lexists(a)
                with open(da, "r+b") as f:
                    f.seek(8 * 1024 * 1024 - 512 * 1024)
                    f.write(b"c" * 1024 * 1024)
                assert raccolta.trasferisci(v)
                assert not os.path.exists(da)
                with open(a, "rb") as f:
                    assert f.read() == dati.replace(bytes(1024 * 1024), b"c" * 1024 * 1024)


def prova_originale_aperto_copia_registrata():
    for stesso in (True, False):
        with tempfile.TemporaryDirectory() as d:
            _, _, (v,) = _voci_progresso(d, 1)
            percorso = os.path.join(d, "stato.json")
            with patch.object(raccolta, "_file_stato", return_value=percorso), \
                 patch.object(raccolta, "_stesso_disco", return_value=stesso), \
                 patch.object(raccolta.in_uso, "aperto", return_value=True):
                risultati = raccolta.esegui([v], log=lambda _: None)
                assert len(risultati) == 1 and risultati[0]["modo"] == "copia"
                assert v["modo"] == "sposta"
                assert raccolta.stato()["storico"][-1]["modo"] == "copia"
                assert raccolta._file_identici(v["sorgente"], v["destinazione"])
                assert not raccolta.stato()["in_attesa"]


def prova_originale_aperto_durante_copia():
    with tempfile.TemporaryDirectory() as d:
        _, _, (v,) = _voci_progresso(d, 1)
        aperto = False
        registri = []
        def prepara(*_):
            nonlocal aperto
            registri.append(v["modo"])
            aperto = True
        with patch.object(raccolta, "_stesso_disco", return_value=False), \
             patch.object(raccolta.in_uso, "aperto", side_effect=lambda _: aperto):
            assert raccolta.trasferisci(v, prepara=prepara)
        assert v["modo"] == "copia" and registri == ["sposta", "copia"]
        assert raccolta._file_identici(v["sorgente"], v["destinazione"])


if __name__ == "__main__":
    prova_f25_02_tracce_edizioni_reali()
    # These are byte/journal/fault fixtures, not encoded media. Keep the actual
    # byte screening, identity checks and all publication assertions; only the
    # decoder boundary is simulated here. Real media is tested in prove_qualita.
    with patch.object(raccolta.qualita, "riproducibile", return_value=""):
        prova_preallocazione_e_ripresa()
        prova_originale_aperto_copia_registrata()
        prova_originale_aperto_durante_copia()
        prova_f25_02_ripristino_registro_collisione_film()
        prova_f25_02_dimensione_non_dimostra_qualita()
        prova_arresto_improvviso_dopo_pubblicazione()
        prova_arresto_improvviso_copia_e_prepubblicazione()
        prova_snapshot_finalizzazione_attivita()
        prova_avanzamento_reale_non_finisce_prima_della_pubblicazione()
        prova_attivita_una_riga_errori_e_lavori_indipendenti()
        prova_conferme_simultanee()
        prova_finalizzazione_errore_riprova_e_duplicato()
        prova_stato_corrotto_blocca_mutazioni_e_trasferimenti()
        prova_corruzione_dopo_verifica_preserva_originale()
        prova_diagnostica_esiti_e_limite()
        prova_diagnostica_arresto_prima_del_journal()
        prova_persistenza_spostamento_stesso_disco()
        prova_persistenza_identita_handle()
        prova_persistenza_file_riutilizzati()
        prova_pubblicazione_windows_write_through()
        prova_conferma_rispetta_stop()
        prova_stop_prima_dello_spostamento()
        prova_stop_durante_copia_preserva_originale_e_parziale()
        prova_file_completo_rilevato_durante_altro_download()
        prova_ricontrollo_stabilita_prima_del_trasferimento()
        prova_collisione_stessa_dimensione_non_elimina_originale()
        prova_temporaneo_completo_ma_diverso_viene_ricopiato()
        prova_collisione_durante_copia_e_sorgente_mutata()
        prova_collisione_diversa_finisce_da_controllare()
        prova_ritmo_adattivo_carico_e_riproduzione()
        prova_blocchi_adattivi_preservano_controllo_zeri()
        prova_ritmo_pausa_e_stop()
        prova_trasferimento_e_verifica_usano_ritmo()
        prova_coda_salva_e_notifica_ogni_file()
        prova_arresto_durante_seconda_acquisizione()
        prova_recupero_dopo_pubblicazione()
        prova_recupero_richiede_decodifica_e_identita_attuali()
        prova_recupero_non_riconosce_destinazione_diversa()
        prova_alias_non_elimina_file()
        prova_temporaneo_collegato_non_sovrascrive_file()
        prova_temporaneo_comparso_durante_apertura()
        prova_annulla_preserva_file_e_storico()
        prova_annulla_spostamento_collisione()
        prova_annulla_identita_storica()
        prova_trasferimento_identita_attesa()
        prova_coordinatore_attivita_lunga()
        prova_progressi_telefono_coordinatore()
        prova_ammissione_atomica()
        prova_prenotazione_stop_errore_e_stallo()
        prova_registro_legacy_fermo_non_autorizza()
        prova_ammissione_priorita_streaming()
        prova_ammissione_priorita_gioco()
        prova_raccolta_rispetta_prenotazione()
        prova_cambio_destinazione_conserva_pendenti_e_rifiuta_conferme_vecchie()
        prova_cambio_destinazione_non_interferisce_con_raccolta_attiva()
        print("Prove Raccolta superate; fixture tracce/edizioni: esito separato sopra")
