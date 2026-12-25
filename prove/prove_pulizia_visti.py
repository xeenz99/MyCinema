"""Prove mirate per la soglia della cancellazione automatica degli episodi."""
import os
import sys
import tempfile
import threading
from unittest import mock
QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(QUI))
from core import pulizia_visti  # noqa: E402

def prepara():
    cartella = tempfile.mkdtemp(prefix="mycinema_pulizia_")
    percorsi = {}
    for ep in (1, 2, 3):
        p = os.path.join(cartella, f"episodio_{ep}.mkv")
        with open(p, "wb") as f:
            f.write(b"x")
        percorsi[ep] = p
    pulizia_visti.stato = lambda rigorosa=False: {"tieni": []}
    pulizia_visti.media.libreria = lambda _: ({"Serie": {1: {1: percorsi[1], 2: percorsi[2], 3: percorsi[3]}}}, [])
    pulizia_visti.visti.carica = lambda *, rigorosa: {"film": {}}
    import core.sonno
    core.sonno.titoli_recenti = lambda rigorosa=False: set()
    return cartella, percorsi

def prova_soglia_predefinita_un_episodio():
    cartella, percorsi = prepara()
    pulizia_visti.visti.episodi_visti = lambda dati, nome: {(1, 1), (1, 2)}
    trovati = pulizia_visti.da_cancellare_in_automatico(cartella)
    assert [v["episodio"] for v in trovati] == [1], trovati
    assert trovati[0]["fonte"] == "visto, e anche il successivo"
    assert os.path.exists(percorsi[1])
    return "eliminabile solo dopo aver visto l'episodio successivo"

def prova_soglia_personalizzata():
    cartella, percorsi = prepara()
    quarto = os.path.join(cartella, "episodio_4.mkv")
    open(quarto, "wb").close()
    serie = {1: {1: percorsi[1], 2: percorsi[2], 3: percorsi[3], 4: quarto}}   # il 4 non è ancora visto
    pulizia_visti.media.libreria = lambda _: ({"Serie": serie}, [])
    pulizia_visti.visti.episodi_visti = lambda dati, nome: {(1, 1), (1, 2), (1, 3)}
    trovati = pulizia_visti.da_cancellare_in_automatico(cartella, avanti=2)
    assert [v["episodio"] for v in trovati] == [1], trovati
    return "la soglia personalizzata a 2 è rispettata"

def prova_rispetta_file_da_tenere():
    cartella, percorsi = prepara()
    pulizia_visti.visti.episodi_visti = lambda dati, nome: {(1, 1), (1, 2)}
    pulizia_visti.stato = lambda rigorosa=False: {"tieni": [percorsi[1]]}
    trovati = pulizia_visti.da_cancellare_in_automatico(cartella)
    assert not trovati, trovati
    return "non propone i file contrassegnati da tenere"

def prova_rispetta_episodio_andato_avanti_durante_il_sonno():
    cartella, _ = prepara()
    pulizia_visti.visti.episodi_visti = lambda dati, nome: {(1, 1), (1, 2)}
    import core.sonno
    core.sonno.titoli_recenti = lambda rigorosa=False: {"Serie S01E01"}
    trovati = pulizia_visti.da_cancellare_in_automatico(cartella)
    assert not trovati, trovati
    return "non propone episodi andati avanti mentre l'utente dormiva"

def prova_cancellazione_non_inizia_se_stop_attivo():
    with tempfile.TemporaryDirectory() as cartella:
        percorso = os.path.join(cartella, "episodio.mkv")
        with open(percorso, "wb") as f:
            f.write(b"contenuto")
        pulizia_visti.stato = lambda rigorosa=False: {"liberati": 0}
        pulizia_visti.salva = lambda s: None
        stop = threading.Event()
        stop.set()
        liberati, falliti = pulizia_visti.cancella(
            [{"percorso": percorso, "titolo": "Serie S01E01"}], cestino=False, stop=stop)
        assert liberati == 0
        assert not falliti
        assert os.path.isfile(percorso)


def prova_cancellazione_si_ferma_tra_file():
    with tempfile.TemporaryDirectory() as cartella:
        percorsi = []
        for nome in ("uno.mkv", "due.mkv"):
            percorso = os.path.join(cartella, nome)
            with open(percorso, "wb") as f:
                f.write(b"contenuto")
            percorsi.append(percorso)
        pulizia_visti.stato = lambda rigorosa=False: {"liberati": 0}
        pulizia_visti.salva = lambda s: None
        stop = threading.Event()
        remove_originale = os.remove

        def rimuovi_e_interrompi(percorso):
            remove_originale(percorso)
            if percorso == percorsi[0]:
                stop.set()

        with mock.patch.object(pulizia_visti.os, "remove", side_effect=rimuovi_e_interrompi):
            liberati, falliti = pulizia_visti.cancella(
                [{"percorso": p, "titolo": os.path.basename(p)} for p in percorsi],
                cestino=False, stop=stop)
        assert liberati == len(b"contenuto")
        assert not falliti
        assert not os.path.exists(percorsi[0])
        assert os.path.isfile(percorsi[1])


def prova_serie_finita_cancella_anche_l_ultimo():
    """Hai visto tutti gli episodi sul disco: vanno via tutti, anche l'ultimo (dal giorno dopo)."""
    import datetime as dt
    cartella, percorsi = prepara()
    pulizia_visti.visti.episodi_visti = lambda dati, nome: {(1, 1), (1, 2), (1, 3)}
    ieri = (dt.date.today() - dt.timedelta(days=1)).isoformat()
    pulizia_visti.visti.carica = lambda *, rigorosa: {"film": {}, "serie": {"serie": {"episodi": {"1x3": ieri}}}}
    trovati = pulizia_visti.da_cancellare_in_automatico(cartella)
    assert [v["episodio"] for v in trovati] == [1, 2, 3], trovati
    assert trovati[-1]["fonte"] == "serie finita"
    return "serie finita: cancellati tutti gli episodi"


def prova_serie_finita_oggi_ultimo_resta_fino_a_domani():
    import datetime as dt
    cartella, _ = prepara()
    pulizia_visti.visti.episodi_visti = lambda dati, nome: {(1, 1), (1, 2), (1, 3)}
    oggi = dt.date.today().isoformat()
    pulizia_visti.visti.carica = lambda *, rigorosa: {"film": {}, "serie": {"serie": {"episodi": {"1x3": oggi}}}}
    trovati = pulizia_visti.da_cancellare_in_automatico(cartella)
    assert [v["episodio"] for v in trovati] == [1, 2], trovati
    return "finale visto oggi: resta fino a domani"


def prova_serie_finita_rispetta_tieni_e_sonno():
    import core.sonno
    cartella, percorsi = prepara()
    pulizia_visti.visti.episodi_visti = lambda dati, nome: {(1, 1), (1, 2), (1, 3)}
    pulizia_visti.stato = lambda rigorosa=False: {"tieni": [percorsi[3]]}
    assert [v["episodio"] for v in pulizia_visti.da_cancellare_in_automatico(cartella)] == [1, 2]
    pulizia_visti.stato = lambda rigorosa=False: {"tieni": []}
    core.sonno.titoli_recenti = lambda rigorosa=False: {"Serie S01E03"}
    assert [v["episodio"] for v in pulizia_visti.da_cancellare_in_automatico(cartella)] == [1, 2]
    return "serie finita: rispetta «tieni» e «ti eri addormentato»"


def prova_serie_non_finita_l_ultimo_resta():
    cartella, _ = prepara()
    pulizia_visti.visti.episodi_visti = lambda dati, nome: {(1, 1), (1, 2)}   # il 3 non visto
    assert [v["episodio"] for v in pulizia_visti.da_cancellare_in_automatico(cartella)] == [1]
    return "serie non finita: nessuna cancellazione in più"



def prova_episodi_visti_oggi_restano_fino_a_domani():
    # visti 1 e 2 oggi: l'1 ha il successivo visto, ma resta fino a domani (se vuoi rivederne un pezzo)
    import datetime as dt
    cartella, _ = prepara()
    oggi = dt.date.today().isoformat()
    ieri = (dt.date.today() - dt.timedelta(days=1)).isoformat()
    pulizia_visti.visti.episodi_visti = lambda dati, nome: {(1, 1), (1, 2)}
    pulizia_visti.visti.carica = lambda *, rigorosa: {"film": {}, "serie": {"serie": {"episodi": {"1x1": oggi, "1x2": oggi}}}}
    assert pulizia_visti.da_cancellare_in_automatico(cartella) == []
    assert [v["episodio"] for v in pulizia_visti.da_cancellare_in_automatico(cartella, subito=True)] == [1]
    pulizia_visti.visti.carica = lambda *, rigorosa: {"film": {}, "serie": {"serie": {"episodi": {"1x1": ieri, "1x2": oggi}}}}
    assert [v["episodio"] for v in pulizia_visti.da_cancellare_in_automatico(cartella)] == [1]
    return "episodi visti oggi: restano fino al giorno dopo; l'ultimo visto resta sempre"

def prova_subito_cancella_finale_e_film_visti_oggi():
    """Impostazione «Subito»: finale della serie e film visti oggi vanno via senza aspettare domani."""
    import datetime as dt
    cartella, percorsi = prepara()
    film = os.path.join(cartella, "Dune (2021).mkv")
    with open(film, "wb") as f:
        f.write(b"x")
    serie = {1: {1: percorsi[1], 2: percorsi[2], 3: percorsi[3]}}
    pulizia_visti.media.libreria = lambda _: ({"Serie": serie}, [("Dune", 2021, film)])
    pulizia_visti.visti.episodi_visti = lambda dati, nome: {(1, 1), (1, 2), (1, 3)}
    oggi = dt.date.today().isoformat()
    pulizia_visti.visti.carica = lambda *, rigorosa: {"film": {"dune": {"nome": "Dune", "anno": 2021, "data": oggi}},
                                          "serie": {"serie": {"episodi": {"1x3": oggi}}}}
    giorno_dopo = pulizia_visti.da_cancellare_in_automatico(cartella)
    assert [v["titolo"] for v in giorno_dopo] == ["Serie S01E01", "Serie S01E02"], giorno_dopo
    subito = pulizia_visti.da_cancellare_in_automatico(cartella, subito=True)
    assert [v["titolo"] for v in subito] == ["Serie S01E01", "Serie S01E02", "Serie S01E03", "Dune (2021)"], subito
    senza_anno = pulizia_visti.visti.carica(rigorosa=True)
    del senza_anno["film"]["dune"]["anno"]
    with mock.patch.object(pulizia_visti.visti, "carica", return_value=senza_anno):
        assert not any(x["percorso"] == film for x in pulizia_visti.da_cancellare_in_automatico(cartella, subito=True))
    return "«Subito»: finale e film visti oggi cancellati subito; «Il giorno dopo»: aspettano"


def prova_f25_01_ripristino_identita_film():
    from core import identificazioni, sonno, catalogo
    from pathlib import Path
    with tempfile.TemporaryDirectory() as cartella:
        vecchio = Path(cartella) / "Film fixture (2008).mkv"
        nuovo = Path(cartella) / "Film fixture (2025).mkv"
        vecchio.write_bytes(b"old edition")
        nuovo.write_bytes(b"new unrelated film")
        storico = {"serie": {}, "film": {catalogo.chiave("Film fixture"):
                   {"nome": "Film fixture", "anno": 2008, "data": "2026-01-01"}}}
        inventario = ({}, [("Film fixture", 2008, str(vecchio)),
                          ("Film fixture", 2025, str(nuovo))])
        with mock.patch.object(pulizia_visti, "stato", return_value={"tieni": []}), mock.patch.object(pulizia_visti.media, "libreria", return_value=inventario), mock.patch.object(pulizia_visti.visti, "carica", return_value=storico), mock.patch.object(sonno, "titoli_recenti", return_value=set()), mock.patch.object(identificazioni, "gruppi_serie", return_value={}), mock.patch.object(identificazioni, "estendi_percorsi_da_tenere", return_value=set()), mock.patch.object(identificazioni, "percorsi_protetti", return_value=set()) as protetti:
            candidati = pulizia_visti.da_cancellare_in_automatico(cartella, subito=True)
            assert not candidati, candidati
            with mock.patch.object(pulizia_visti.media, "libreria",
                                   return_value=({}, [("Film fixture", 2025, str(nuovo))])):
                assert not pulizia_visti.da_cancellare_in_automatico(cartella, subito=True)
            with mock.patch.object(pulizia_visti.media, "libreria",
                                   return_value=({}, [("Film fixture", None, str(nuovo))])):
                assert not pulizia_visti.da_cancellare_in_automatico(cartella, subito=True)
            with mock.patch.object(pulizia_visti.media, "libreria",
                                   return_value=({}, [("Film fixture", 2008, str(vecchio))])):
                assert [v["percorso"] for v in pulizia_visti.da_cancellare_in_automatico(
                    cartella, subito=True)] == [str(vecchio)]
            # Explicit protection remains independent of identity checks.
            protetti.return_value = {identificazioni.percorso_canonico(str(p))
                                      for p in (vecchio, nuovo)}
            assert not pulizia_visti.da_cancellare_in_automatico(cartella, subito=True)
            assert vecchio.read_bytes() == b"old edition"
            assert nuovo.read_bytes() == b"new unrelated film"



def prova_storico_non_verificabile_blocca_pulizia():
    from core import identificazioni, sonno
    from pathlib import Path
    with tempfile.TemporaryDirectory() as cartella:
        video = Path(cartella) / "film.mkv"
        video.write_bytes(b"fixture")
        with mock.patch.object(pulizia_visti, "stato", return_value={"tieni": []}), \
                mock.patch.object(identificazioni, "gruppi_serie", return_value={}), \
                mock.patch.object(identificazioni, "estendi_percorsi_da_tenere", return_value=set()), \
                mock.patch.object(identificazioni, "percorsi_protetti", return_value=set()), \
                mock.patch.object(sonno, "titoli_recenti", return_value=set()), \
                mock.patch.object(pulizia_visti.media, "libreria") as inventario:
            for errore in (ValueError("conflitto"), OSError("backup indisponibile"),
                           RuntimeError("registro mancante"), TypeError("schema invalido")):
                with mock.patch.object(pulizia_visti.visti, "carica", side_effect=errore) as leggi:
                    assert pulizia_visti.da_cancellare_in_automatico(cartella, subito=True) == []
                    assert pulizia_visti.residui_serie_finite(cartella) == []
                    assert leggi.call_count == 2
                    assert all(c.kwargs == {"rigorosa": True} for c in leggi.call_args_list)
                assert video.read_bytes() == b"fixture"
            inventario.assert_not_called()


def prova_rivalidazione_prima_di_ogni_file():
    from contextlib import contextmanager
    from pathlib import Path
    with tempfile.TemporaryDirectory() as cartella:
        a, b = [Path(cartella) / nome for nome in ("a.mkv", "b.mkv")]
        for p in (a, b):
            p.write_bytes(b"fixture")
        voci = [{"percorso": str(p), "titolo": p.name,
                 "identita_file": pulizia_visti.identita_file(p)} for p in (a, b)]
        controlli = []

        @contextmanager
        def verifica(v):
            controlli.append(v["percorso"])
            yield len(controlli) == 1

        with mock.patch.object(pulizia_visti, "stato", return_value={"tieni": []}), \
                mock.patch.object(pulizia_visti, "salva"):
            liberati, falliti = pulizia_visti.cancella(voci, False, cartella, verifica=verifica)
        assert controlli == [str(a), str(b)]
        assert liberati == 7 and not a.exists()
        assert len(falliti) == 1 and falliti[0][0] == voci[1]
        assert b.read_bytes() == b"fixture"


def prova_file_sostituito_non_cancellato():
    from contextlib import nullcontext
    from pathlib import Path
    with tempfile.TemporaryDirectory() as cartella:
        p = Path(cartella) / "film.mkv"
        p.write_bytes(b"vecchio")
        voce = {"percorso": str(p), "titolo": p.name,
                "identita_file": pulizia_visti.identita_file(p)}
        sostituto = p.with_suffix(".tmp")
        sostituto.write_bytes(b"nuovo film")
        sostituto.replace(p)
        with mock.patch.object(pulizia_visti, "stato", return_value={"tieni": []}), mock.patch.object(pulizia_visti, "salva"):
            liberati, falliti = pulizia_visti.cancella([voce], False, cartella,
                                                       verifica=lambda v: nullcontext(True))
        assert liberati == 0 and len(falliti) == 1
        assert p.read_bytes() == b"nuovo film"


def prova_compagni_non_verificati_restano():
    from contextlib import nullcontext
    from pathlib import Path
    with tempfile.TemporaryDirectory() as cartella:
        p = Path(cartella) / "film.mkv"
        s = p.with_suffix(".srt")
        p.write_bytes(b"video")
        s.write_bytes(b"sub")
        voce = {"percorso": str(p), "titolo": p.name,
                "identita_file": pulizia_visti.identita_file(p)}
        with mock.patch.object(pulizia_visti, "stato", return_value={"tieni": []}), mock.patch.object(pulizia_visti, "salva"):
            liberati, falliti = pulizia_visti.cancella([voce], False, cartella,
                                                       verifica=lambda v: nullcontext(True))
        assert liberati == 5 and not falliti and not p.exists()
        assert s.read_bytes() == b"sub"
    assert not pulizia_visti._data_verificabile("jellyfin")
    assert not pulizia_visti._data_verificabile(None)
    assert pulizia_visti._data_verificabile("2026-12-22T09:00:00Z")


def prova_residui_storico_revisionato_conservati():
    from pathlib import Path
    from core import identificazioni, catalogo
    with tempfile.TemporaryDirectory() as cartella:
        p = Path(cartella) / catalogo.CARTELLA_SERIE / "Fixture" / "nuovo.srt"
        p.parent.mkdir(parents=True)
        p.write_bytes(b"nuovo sottotitolo")
        storico = {"revisione_storico": 1, "serie": {
            catalogo.chiave("Fixture"): {"episodi": {"1x1": "2026-12-22"}}}}
        with mock.patch.object(identificazioni, "gruppi_serie", return_value={}), \
             mock.patch.object(pulizia_visti, "stato", return_value={"tieni": []}), \
             mock.patch.object(pulizia_visti.visti, "carica", return_value=storico):
            assert pulizia_visti.residui_serie_finite(cartella) == []
        assert p.read_bytes() == b"nuovo sottotitolo"


def prova_isolamento_handle_windows():
    if os.name != "nt":
        return
    import json
    from pathlib import Path
    with tempfile.TemporaryDirectory() as cartella:
        p = Path(cartella) / "film.mkv"
        p.write_bytes(b"originale")
        identita = pulizia_visti.identita_file(p)
        assert identita == pulizia_visti.identita_file(p)
        q = Path(pulizia_visti._isola_windows(str(p), identita))
        assert not p.exists() and q.read_bytes() == b"originale"
        manifesto = json.loads((q.parent / "manifesto.json").read_text(encoding="utf-8"))
        assert manifesto["origine"] == str(p)
        p.write_bytes(b"sostituto")
        try:
            pulizia_visti._isola_windows(str(p), identita)
        except OSError:
            pass
        else:
            raise AssertionError("Handle obsoleto accettato")
        assert p.read_bytes() == b"sostituto" and q.read_bytes() == b"originale"
        try:
            pulizia_visti.recupera_quarantena_windows(str(q.parent))
        except OSError:
            pass
        else:
            raise AssertionError("Ripristino ha sovrascritto il sostituto")
        assert p.read_bytes() == b"sostituto" and q.read_bytes() == b"originale"
        p.rename(p.with_suffix(".salvato"))
        lexists = os.path.lexists
        def collisione(percorso):
            if os.path.abspath(percorso) == str(p):
                p.write_bytes(b"concorrente")
                return False
            return lexists(percorso)
        with mock.patch.object(os.path, "lexists", side_effect=collisione):
            try:
                pulizia_visti.recupera_quarantena_windows(str(q.parent))
            except OSError:
                pass
            else:
                raise AssertionError("Collisione concorrente accettata")
        assert p.read_bytes() == b"concorrente" and q.read_bytes() == b"originale"
        p.rename(p.with_suffix(".concorrente"))
        assert pulizia_visti.recupera_quarantena_windows(str(q.parent)) == str(p)
        assert p.read_bytes() == b"originale" and not q.exists()
        assert p.with_suffix(".salvato").read_bytes() == b"sostituto"


def prova_cestino_non_ripiega_su_eliminazione():
    if os.name != "nt":
        return
    from contextlib import nullcontext
    from pathlib import Path
    with tempfile.TemporaryDirectory() as cartella:
        p = Path(cartella) / "film.mkv"
        p.write_bytes(b"fixture")
        voce = {"percorso": str(p), "titolo": p.name,
                "identita_file": pulizia_visti.identita_file(p)}
        with mock.patch.object(pulizia_visti, "stato", return_value={"tieni": []}), \
             mock.patch.object(pulizia_visti, "salva"), \
             mock.patch.object(pulizia_visti, "_elimina_windows_verificato") as elimina, \
             mock.patch.object(pulizia_visti, "_nel_cestino") as ricicla:
            for scelta in (None, 0, "false"):
                liberati, falliti = pulizia_visti.cancella([voce], scelta, cartella,
                                                           verifica=lambda v: nullcontext(True))
                assert liberati == 0 and len(falliti) == 1
                assert p.read_bytes() == b"fixture"
            liberati, falliti = pulizia_visti.cancella([voce], True, cartella,
                                                       verifica=lambda v: nullcontext(True))
            assert liberati == 0 and not falliti and not p.exists()
            inventario = pulizia_visti.inventario_quarantena_windows(cartella)
            assert len(inventario) == 1 and inventario[0]["verificata"]
            pulizia_visti.recupera_quarantena_windows(inventario[0]["cartella"])
            assert p.read_bytes() == b"fixture"
            elimina.assert_not_called()
            ricicla.assert_not_called()


def prova_svuotamento_quarantena_esplicito():
    if os.name != "nt":
        return
    from pathlib import Path
    with tempfile.TemporaryDirectory() as cartella:
        p = Path(cartella) / "film.mkv"
        p.write_bytes(b"fixture")
        q = Path(pulizia_visti._isola_windows(str(p), pulizia_visti.identita_file(str(p))))
        assert (q.parent / ".ignore").is_file()
        from core.sincronizza import elenco_locale
        assert not elenco_locale(cartella)
        assert not elenco_locale(str(q.parent))
        inventario = pulizia_visti.inventario_quarantena_windows(cartella)
        assert len(inventario) == 1 and inventario[0]["verificata"]
        assert inventario[0]["dimensione"] == 7
        try:
            pulizia_visti.svuota_voce_quarantena_windows(str(q.parent), conferma=True, attesa=("altra voce", inventario[0]["identita"]))
        except OSError:
            pass
        else:
            raise AssertionError("Conferma obsoleta accettata")
        assert q.read_bytes() == b"fixture"
        for conferma in (False, None, 1):
            try:
                pulizia_visti.svuota_voce_quarantena_windows(str(q.parent), conferma=conferma)
            except ValueError:
                pass
            else:
                raise AssertionError("Svuotamento senza conferma")
            assert q.read_bytes() == b"fixture"
        assert pulizia_visti.svuota_voce_quarantena_windows(str(q.parent), conferma=True) == 7
        assert not q.exists()
        assert not pulizia_visti.inventario_quarantena_windows(cartella) and os.listdir(cartella) == []
        # A folder written until beta.30 joins the others, through the real system calls.
        p.write_bytes(b"fixture")
        vecchia = Path(cartella) / ".mycinema-quarantena-abcdefgh"
        vecchia.mkdir()
        import json
        (vecchia / ".ignore").touch()
        (vecchia / "manifesto.json").write_text(json.dumps({"origine": str(p), "destinazione": str(vecchia / p.name),
                                                             "identita": list(pulizia_visti.identita_file(str(p)))}), encoding="utf-8")
        os.rename(p, vecchia / p.name)
        assert pulizia_visti.raccogli_quarantena(cartella) == 1 and not vecchia.exists()
        assert pulizia_visti.recupera_quarantena_windows(str(vecchia)) == str(p) and p.read_bytes() == b"fixture"
        assert os.listdir(cartella) == [p.name]


def prova_ripristino_protegge_prima_e_annulla_se_fallisce():
    """F25.01: a restored video is still «watched», so the next cycle would take it again."""
    import importlib
    from types import SimpleNamespace   # noqa: F401
    vero = importlib.util.spec_from_file_location("pulizia_isolata", pulizia_visti.__file__)
    p = importlib.util.module_from_spec(vero)
    vero.loader.exec_module(p)
    archivio = {"tieni": []}
    p.stato = lambda rigorosa=False: {"tieni": list(archivio["tieni"])}
    p.salva = lambda s: archivio.update(tieni=list(s["tieni"]))
    voce = {"cartella": "q", "origine": os.path.abspath("film.mkv"), "identita": (1, 2)}
    momenti = []

    def recupera(cartella, *, attesa):
        momenti.append((cartella, attesa, list(archivio["tieni"])))
        if fallisce:
            raise OSError("cambiata")
        return voce["origine"]
    p.recupera_quarantena_windows = recupera
    fallisce = True
    try:
        p.ripristina_e_tieni(voce)
    except OSError:
        pass
    else:
        raise AssertionError("Errore nascosto")
    assert archivio["tieni"] == []
    fallisce = False
    assert p.ripristina_e_tieni(voce) == voce["origine"]
    assert archivio["tieni"] == [voce["origine"]]
    assert all(m == ("q", (voce["origine"], (1, 2)), [voce["origine"]]) for m in momenti), momenti
    fallisce = True   # già protetto a mano: un errore non toglie quella scelta
    try:
        p.ripristina_e_tieni(voce)
    except OSError:
        pass
    assert archivio["tieni"] == [voce["origine"]]


def prova_antenati_ordine_e_rilascio():
    """Root-first pinning; every handle is released and the body never runs after a refusal."""
    eventi = []
    def apri(percorso):
        if os.path.basename(percorso) == "vietata":
            raise OSError("reparse")
        eventi.append(("apri", percorso))
        return lambda: eventi.append(("chiudi", percorso))
    base = os.path.abspath(os.sep)
    media = os.path.join(base, "media")
    with mock.patch.object(pulizia_visti, "_apri_directory_windows", side_effect=apri):
        with pulizia_visti._antenati_bloccati_windows(os.path.join(media, "film")):
            assert eventi == [("apri", p) for p in (base, media, os.path.join(media, "film"))]
            eventi.append("corpo")
        assert eventi[4:] == [("chiudi", p) for p in (os.path.join(media, "film"), media, base)]
        eventi.clear()
        try:
            with pulizia_visti._antenati_bloccati_windows(os.path.join(media, "vietata", "film")):
                raise AssertionError("Operazione eseguita dopo un rifiuto")
        except OSError:
            pass
        assert eventi == [("apri", base), ("apri", media), ("chiudi", media), ("chiudi", base)]


def prova_antenati_non_scambiabili_windows():
    """Actual race: rename an ancestor before the first file open of each quarantine operation."""
    if os.name != "nt":
        return
    from pathlib import Path
    with tempfile.TemporaryDirectory() as cartella:
        libreria = Path(cartella) / "libreria"
        p = libreria / "film" / "film.mkv"
        p.parent.mkdir(parents=True)
        p.write_bytes(b"fixture")
        altrove = Path(cartella) / "scambiata"
        with pulizia_visti._antenati_bloccati_windows(str(p.parent)):
            for bloccata in (p.parent, libreria):
                try:
                    os.rename(bloccata, altrove)
                except OSError:
                    pass
                else:
                    raise AssertionError(f"Antenato rinominato durante il blocco: {bloccata.name}")
        # Positive control: the same rename succeeds once the handles are released.
        os.rename(libreria, altrove)
        os.rename(altrove, libreria)

        apri = pulizia_visti._apri_identita_windows
        tentativi = []
        def con_scambio(percorso, accesso):
            try:
                os.rename(libreria, altrove)
            except OSError:
                tentativi.append("rifiutato")
            else:
                os.rename(altrove, libreria)
                tentativi.append("scambiato")
            return apri(percorso, accesso)
        def esegui(operazione):
            tentativi.clear()
            with mock.patch.object(pulizia_visti, "_apri_identita_windows", side_effect=con_scambio):
                esito = operazione()
            assert tentativi and set(tentativi) == {"rifiutato"}, tentativi
            return esito
        identita = pulizia_visti.identita_file(str(p))
        q = Path(esegui(lambda: pulizia_visti._isola_windows(str(p), identita)))
        assert q.read_bytes() == b"fixture" and not p.exists()
        esegui(lambda: pulizia_visti.recupera_quarantena_windows(str(q.parent)))
        assert p.read_bytes() == b"fixture"
        q = Path(pulizia_visti._isola_windows(str(p), pulizia_visti.identita_file(str(p))))
        assert esegui(lambda: pulizia_visti.svuota_voce_quarantena_windows(str(q.parent), conferma=True)) == 7
        assert not q.exists() and not p.exists()


def prova_junction_antenata_rifiutata_windows():
    if os.name != "nt":
        return
    import _winapi
    from pathlib import Path
    with tempfile.TemporaryDirectory() as cartella:
        reale = Path(cartella) / "reale"
        reale.mkdir()
        p = reale / "film.mkv"
        p.write_bytes(b"fixture")
        ponte = Path(cartella) / "ponte"
        _winapi.CreateJunction(str(reale), str(ponte))
        try:
            identita = pulizia_visti.identita_file(str(p))
            # Lock alone must refuse, independently of the lstat preflight.
            with mock.patch.object(pulizia_visti, "_senza_reparse_windows"):
                try:
                    pulizia_visti._isola_windows(str(ponte / "film.mkv"), identita)
                except OSError:
                    pass
                else:
                    raise AssertionError("Junction antenata accettata")
            assert p.read_bytes() == b"fixture" and os.listdir(reale) == ["film.mkv"]
            q = Path(pulizia_visti._isola_windows(str(p), identita))
            for operazione in (pulizia_visti.recupera_quarantena_windows,
                               lambda c: pulizia_visti.svuota_voce_quarantena_windows(c, conferma=True)):
                try:
                    operazione(str(ponte / q.parent.relative_to(reale)))
                except OSError:
                    pass
                else:
                    raise AssertionError("Quarantena raggiunta tramite junction")
                assert q.read_bytes() == b"fixture"
        finally:
            os.rmdir(ponte)


if __name__ == "__main__":
    prova_ripristino_protegge_prima_e_annulla_se_fallisce()
    prova_antenati_ordine_e_rilascio()
    prova_antenati_non_scambiabili_windows()
    prova_junction_antenata_rifiutata_windows()
    prova_svuotamento_quarantena_esplicito()
    prova_cestino_non_ripiega_su_eliminazione()
    prova_isolamento_handle_windows()
    prova_residui_storico_revisionato_conservati()
    prova_compagni_non_verificati_restano()
    prova_file_sostituito_non_cancellato()
    prova_rivalidazione_prima_di_ogni_file()
    prova_storico_non_verificabile_blocca_pulizia()
    prova_f25_01_ripristino_identita_film()
    prova_soglia_predefinita_un_episodio()
    prova_soglia_personalizzata()
    prova_rispetta_file_da_tenere()
    prova_rispetta_episodio_andato_avanti_durante_il_sonno()
    prova_cancellazione_non_inizia_se_stop_attivo()
    prova_cancellazione_si_ferma_tra_file()
    prova_serie_finita_cancella_anche_l_ultimo()
    prova_serie_finita_oggi_ultimo_resta_fino_a_domani()
    prova_serie_finita_rispetta_tieni_e_sonno()
    prova_serie_non_finita_l_ultimo_resta()
    prova_episodi_visti_oggi_restano_fino_a_domani()
    prova_subito_cancella_finale_e_film_visti_oggi()
    print("14 prove pulizia automatica e arresto sicuro superate")
