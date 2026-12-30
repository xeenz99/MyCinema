"""The Collection from the arrival of a file to the library, through the pages, the automatic round and the phone buttons.
Real files and real moves; only the online lookup of names is simulated."""
import os
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import catalogo, ciclo_vita, compiti, coordinatore, impostazioni, media, notifiche_tel, osserva, raccolta, visti_telefono  # noqa: E402
from prove.prove_azioni_pagine import Azioni  # noqa: E402


class Dal(Azioni):
    def setUp(self):
        super().setUp()
        # Raw byte fixtures exercise the actual Collection and disk operations.
        self.applica(patch.object(raccolta.qualita, "riproducibile", return_value=""))
        self.arrivi = self.radice / "arrivi"
        self.arrivi.mkdir()
        self.applica(patch.object(compiti, "cartella_media", return_value=str(self.lib)))
        self.applica(patch.object(coordinatore, "occupato", return_value=False))
        self.applica(patch.object(ciclo_vita, "avvia_thread", side_effect=lambda a, s, f, args=(), kwargs=None, nome=None: f(*args, **(kwargs or {})) or True))
        self.app._chiusura = threading.Event()
        self.app.notifica = MagicMock()
        self.app.archivio_media = self.archivio
        self.archivio.carica = MagicMock()
        self.applica(patch.object(compiti, "archivio", return_value=self.archivio))
        self.applica(patch.object(catalogo, "nome_ufficiale", side_effect=lambda nome: "Dark" if nome.lower() == "dark" else None))
        # Only these names are known online.
        self.applica(patch.object(media, "scheda_serie", side_effect=lambda nome, *a, **k: {"name": "Dark", "id": 7, "_embedded": {"episodes": [{"season": 1, "number": n} for n in range(1, 11)]}} if nome.lower().startswith("dark") else None))
        impostazioni.imposta("cartella_media", str(self.lib))
        raccolta.aggiungi_cartella(str(self.arrivi), "sposta")

    def arriva(self, nome, contenuto=b"video", eta=3600):
        p = self.arrivi / nome
        p.write_bytes(contenuto)
        os.utime(p, (time.time() - eta,) * 2)
        return p

    def libreria(self):
        return sorted(p.relative_to(self.lib).as_posix() for p in self.lib.rglob("*") if p.is_file())

    def dubbi(self):
        return raccolta.stato()["da_controllare"]


class ProvePagina(Dal):
    def _avvia_controllo_in_coda(self, annulla=False, cambia=False):
        from core.ui_web_pagine import Pagine
        self.pagine._job = Pagine._job.__get__(self.pagine)
        worker = []
        in_attesa = threading.Event()
        stop = self.app._chiusura
        vero_wait = stop.wait

        def avvia(app, s, fn, **kw):
            t = threading.Thread(target=fn, daemon=True)
            worker.append(t)
            t.start()
            return t

        def attende(secondi):
            in_attesa.set()
            return vero_wait(secondi)

        nuovo = self.arriva("Dark.S01E01.mkv")
        try:
            with patch.object(ciclo_vita, "avvia_thread", side_effect=avvia), patch.object(stop, "wait", side_effect=attende):
                with coordinatore.lavoro("Raccolta: controllo automatico"):
                    r = self.pagine.a_raccogli({})
                    self.assertTrue(r["ok"])
                    self.assertTrue(in_attesa.wait(3))
                    self.assertTrue(self.pagine.p_raccolta({})["controllo_richiesto"])
                    for _ in range(3):
                        self.assertEqual(self.pagine.a_raccogli({}), r)
                    self.assertEqual(len(worker), 1)
                    self.assertTrue(nuovo.exists())
                    self.assertEqual(self.libreria(), [])
                    if annulla:
                        stop.set()
                    if cambia:
                        altra = self.radice / "altra"
                        altra.mkdir()
                        raccolta.imposta_destinazione(str(altra))
                worker[0].join(5)
                self.assertFalse(worker[0].is_alive())
                self.assertFalse(self.pagine.p_raccolta({})["controllo_richiesto"])
                if annulla or cambia:
                    self.assertTrue(nuovo.exists())
                    self.assertEqual(self.libreria(), [])
                    self.assertIsNone(self.pagine.lavori.risultato(r["lavoro"]))
                else:
                    self.assertFalse(nuovo.exists())
                    self.assertEqual(len(self.libreria()), 1)
                    self.assertIn("1 file portati", self.pagine.lavori.risultato(r["lavoro"]))
        finally:
            stop.set()
            for t in worker:
                t.join(5)

    def test_controllo_in_coda_unico_e_avviato_dopo_raccolta(self):
        self._avvia_controllo_in_coda()

    def test_controllo_in_coda_annullato_in_chiusura(self):
        self._avvia_controllo_in_coda(annulla=True)

    def test_controllo_in_coda_non_usa_destinazione_superata(self):
        self._avvia_controllo_in_coda(cambia=True)

    def test_quello_sicuro_va_da_solo_gli_altri_aspettano(self):
        self.arriva("Dark.S01E01.1080p.mkv", b"uno")
        boh = self.arriva("Boh.S01E02.mkv")
        in_arrivo = self.arriva("Dark.S01E03.mkv", eta=5)
        parziale = self.arriva("Dark.S01E04.mkv.crdownload")
        self.assertIn("1 file portati", self.pagine.a_raccogli({})["testo"])
        self.assertEqual(self.libreria(), ["Serie TV/Dark/Stagione 01/Dark - S01E01.mkv"])
        self.assertEqual((self.lib / self.libreria()[0]).read_bytes(), b"uno")
        self.assertEqual(sorted(p.name for p in self.arrivi.iterdir()), sorted(p.name for p in (boh, in_arrivo, parziale)))
        self.assertEqual(list(self.dubbi()), [str(boh)])
        self.assertTrue(self.archivio.carica.called)

    def test_nome_corretto_conferma_e_annulla(self):
        boh = self.arriva("Boh.S01E02.mkv", b"due")
        self.pagine.a_raccogli({})
        v = self.dubbi()[str(boh)]
        self.assertFalse(self.pagine.a_raccolta_conferma({"sorgente": str(boh), "revisione": "vecchia"})["ok"])
        self.assertFalse(self.pagine.a_raccolta_nome({"sorgente": str(boh), "revisione": v["revisione"], "nome": " "})["ok"])
        self.assertTrue(self.pagine.a_raccolta_nome({"sorgente": str(boh), "revisione": v["revisione"], "nome": "Lost"})["ok"])
        nuova = self.dubbi()[str(boh)]
        self.assertIn("Lost", nuova["nuovo"])
        self.assertFalse(self.pagine.a_raccolta_conferma({"sorgente": str(boh), "revisione": v["revisione"]})["ok"])   # the old proposal is no longer valid
        self.assertIn("1 file portati", self.pagine.a_raccolta_conferma({"sorgente": str(boh), "revisione": nuova["revisione"]})["testo"])
        self.assertEqual(self.libreria(), ["Serie TV/Lost/Stagione 01/Lost - S01E02.mkv"])
        operazione = raccolta.stato()["storico"][-1]
        self.assertEqual(raccolta.annulla(operazione, app=self.app), "")
        self.assertEqual((boh.read_bytes(), self.libreria()), (b"due", []))
        self.pagine.a_raccogli({})
        self.assertEqual(self.libreria(), [])   # undone means: leave it there

    def test_conferma_di_gruppo_e_lascia_stare(self):
        for n in (1, 2, 3):
            self.arriva(f"Boh.S01E0{n}.mkv", str(n).encode())
        altro = self.arriva("Altro.S01E01.mkv")
        self.pagine.a_raccogli({})
        voci = {Path(k).name: {"sorgente": k, "revisione": v["revisione"]} for k, v in self.dubbi().items()}
        self.assertFalse(self.pagine.a_raccolta_conferma_gruppo({"voci": list(voci.values())})["ok"])   # two different series
        self.assertTrue(self.pagine.a_raccolta_ignora(voci["Boh.S01E03.mkv"])["ok"])
        self.assertIn("2 file portati", self.pagine.a_raccolta_conferma_gruppo({"voci": [voci["Boh.S01E01.mkv"], voci["Boh.S01E02.mkv"]]})["testo"])
        self.assertEqual([Path(p).name for p in self.libreria()], ["Boh - S01E01.mkv", "Boh - S01E02.mkv"])
        self.assertEqual(list(self.dubbi()), [str(altro)])
        self.assertTrue((self.arrivi / "Boh.S01E03.mkv").exists())

    def test_non_sovrascrive_un_episodio_diverso(self):
        c_e_gia = self.file("Serie TV/Dark/Stagione 01/Dark - S01E01.mkv", b"quello di prima")
        nuovo = self.arriva("Dark.S01E01.mkv", b"un altro")
        self.pagine.a_raccogli({})
        self.assertEqual((Path(c_e_gia).read_bytes(), nuovo.read_bytes()), (b"quello di prima", b"un altro"))


class ProveDaSola(Dal):
    def setUp(self):
        super().setUp()
        self.applica(patch.object(osserva.Osservatore, "start"))
        self.applica(patch.object(raccolta.in_uso, "aperto", return_value=None))   # Windows would answer for real
        compiti.avvia_raccolta_automatica(self.app)
        self.oss = self.app.osservatore_raccolta

    def test_giro_automatico_avvisi_e_telefono(self):
        self.applica(patch.object(notifiche_tel, "attive", return_value=True))
        pulsanti = self.applica(patch.object(notifiche_tel, "invia_con_pulsanti"))
        self.assertEqual(self.oss.cartelle(), [str(self.arrivi)])
        self.arriva("Dark.S01E01.mkv")
        boh, no = self.arriva("Boh.S01E02.mkv"), self.arriva("Mah.S01E01.mkv")
        self.oss.quando_cambia()
        self.assertEqual(len(self.libreria()), 1)
        titoli = [c.args[0] for c in self.app.notifica.call_args_list]
        self.assertIn("Raccolta: da controllare", titoli)
        self.assertEqual(pulsanti.call_count, 2)
        self.oss.quando_cambia()
        self.assertEqual(pulsanti.call_count, 2)   # one notification per file
        risposte = {}
        for c in pulsanti.call_args_list:
            risposte[c.args[1].splitlines()[0]] = [r for _, r in c.args[2]]
        portati = []
        self.assertEqual(raccolta.gestisci_risposte([risposte["Boh.S01E02.mkv"][0], risposte["Mah.S01E01.mkv"][-1], "racc:ok:falso", "ciao"], dopo=portati.extend, app=self.app), 2)
        self.assertEqual((len(portati), boh.exists(), no.exists(), self.dubbi()), (1, False, True, {}))
        self.assertEqual(raccolta.gestisci_risposte([risposte["Boh.S01E02.mkv"][0]], app=self.app), 0)   # the same tap twice

    def test_aspetta_se_occupata_o_spenta(self):
        self.arriva("Dark.S01E01.mkv")
        with patch.object(coordinatore, "occupato", return_value=True):
            self.oss.quando_cambia()
        self.assertEqual(self.libreria(), [])
        self.assertAlmostEqual(self.oss.ricontrolla_alle, time.time() + 30, delta=5)
        impostazioni.imposta("raccolta_auto", False)
        self.oss.quando_cambia()
        self.assertEqual((self.libreria(), self.oss.cartelle()), ([], []))
        impostazioni.imposta("raccolta_auto", True)
        self.app._chiusura.set()
        self.oss.quando_cambia()
        self.assertEqual(self.libreria(), [])


    def test_un_file_appena_finito_non_resta_dimenticato(self):
        """The case of 24 December: a check too close to the end of the download found the file still fresh, and nobody looked again for two hours."""
        f = self.arriva("Dark.S01E01.mkv")
        ora = time.time()
        os.utime(f, (ora - 20, ora - 20))
        self.oss._cambiato(ora - 100)
        self.oss.ricontrolla_alle = ora + 5   # planned by an earlier download
        self.assertTrue(self.oss._da_fare(ora))
        self.oss.quando_cambia()
        self.assertEqual(self.libreria(), [])
        self.assertAlmostEqual(self.oss.ricontrolla_alle, ora + 161, delta=5)
        os.utime(f, (ora - 200, ora - 200))
        self.app.guardando = True   # somebody is watching: it goes anyway
        self.oss.quando_cambia()
        self.assertEqual(len(self.libreria()), 1)

    def test_perso_il_nome_provvisorio_e_subito_pronto(self):
        f = self.arriva("Dark.S01E01.mkv")
        os.rename(f, str(f) + ".!qB")
        self.assertEqual(raccolta.da_fare(raccolta.destinazione()), (False, None))
        os.rename(str(f) + ".!qB", f)
        os.utime(f, (time.time() - 6,) * 2)
        self.assertEqual(raccolta.da_fare(raccolta.destinazione()), (True, None))

    def test_un_file_mai_pronto_non_si_ricontrolla_ogni_cinque_secondi(self):
        """30 December: a file that never became ready made the Collection look again every five seconds, for ever."""
        dove, vecchio = raccolta.destinazione(), (time.time() - 3600,) * 2
        campione, vuoto = self.arriva("Dark.S01E01.sample.mkv"), self.arriva("Dark.S01E02.mkv")
        open(vuoto, "wb").close()
        for f in (campione, vuoto):
            os.utime(f, vecchio)
        self.assertEqual(raccolta.da_fare(dove), (False, None))
        bloccato = self.arriva("Dark.S01E03.mkv")
        os.utime(bloccato, vecchio)
        with patch.object(raccolta, "_pronto", return_value=False), patch.object(raccolta.time, "monotonic", return_value=1000.0) as ora:
            self.assertEqual(raccolta.da_fare(dove), (False, 16))
            ora.return_value = 1005.0   # another file woke it up earlier: the wait does not grow
            self.assertEqual(raccolta.da_fare(dove), (False, 11))
            attese = []
            for _ in range(9):
                fra = raccolta.da_fare(dove)[1]
                attese.append(round(fra - 1))
                ora.return_value += fra
        self.assertEqual(attese, [10, 30, 60, 120, 240, 480, 960, 1800, 1800])
        self.assertTrue(raccolta.da_fare(dove)[0])   # free again: it goes
        self.assertEqual(raccolta._bloccati, {})

    def test_nessuno_lo_tiene_aperto(self):
        f = self.arriva("Dark.S01E01.mkv")
        os.utime(f, (time.time() - 40,) * 2)
        with patch.object(raccolta.in_uso, "aperto", return_value=True):
            self.assertFalse(raccolta.da_fare(raccolta.destinazione())[0])
        with patch.object(raccolta.in_uso, "aperto", return_value=False):
            self.assertTrue(raccolta.da_fare(raccolta.destinazione())[0])

    def test_chi_aspetta_una_risposta_non_fa_ripartire_il_giro(self):
        self.arriva("Boh.S01E02.mkv")
        self.oss.quando_cambia()
        with patch.object(raccolta, "raccogli") as giro:
            self.oss.quando_cambia()
            giro.assert_not_called()
            self.oss.completo = True
            giro.return_value = ([], [])
            self.oss.quando_cambia()
            giro.assert_called_once()


class ProveOsservatore(unittest.TestCase):
    def test_calma_scritture_continue_e_ricontrollo(self):
        o = osserva.Osservatore(lambda: [], lambda: None, completo_s=7200, primo_s=90)
        o.prossimo_completo = 10_000
        o._cambiato(1000)
        self.assertFalse(o._da_fare(1010))
        self.assertTrue(o._da_fare(1061))   # quiet
        self.assertFalse(o._da_fare(1100))
        self.assertTrue(o._da_fare(1061 + osserva.DI_NUOVO_S))
        self.assertFalse(o._da_fare(1400))
        for t in range(2000, 2000 + osserva.MAX_ATTESA_S, 10):
            o._cambiato(t)
            self.assertFalse(o._da_fare(t))
        self.assertTrue(o._da_fare(2000 + osserva.MAX_ATTESA_S))   # another download never stops: look anyway
        o.ricontrolla_alle = None
        self.assertTrue(o._da_fare(10_000))
        self.assertFalse(o._da_fare(10_001))

    def test_vede_un_file_nuovo_davvero(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            chiamato = threading.Event()
            o = osserva.Osservatore(lambda: [d, "/non/esiste"], chiamato.set, primo_s=9999)
            vera = o.ferma.wait
            with patch.object(osserva, "CALMA_S", 0), patch.object(o.ferma, "wait", side_effect=lambda s=None: vera(min(s or .05, .05))):
                o.start()
                fine = time.monotonic() + 15
                while not chiamato.is_set() and time.monotonic() < fine:
                    Path(d, f"{time.monotonic_ns()}.mkv").write_bytes(b"x")
                    time.sleep(.1)
                self.assertTrue(chiamato.is_set())
                self.assertTrue(o.chiudi())


class ProveLibreria(Dal):
    """The shared archive read by every page."""
    def setUp(self):
        super().setUp()
        self.a = compiti.Archivio(self.app)
        self.avvisate = []
        self.a.ascoltatori.append(lambda: self.avvisate.append(1))
        self.applica(patch.object(compiti, "controlla_pulizia"))

    def test_legge_avvisa_e_dice_perche_non_ci_riesce(self):
        self.file("Serie TV/Dark/Stagione 01/Dark - S01E01.mkv"), self.file("Film/Dune (2021).mkv")
        self.a.carica()
        self.assertEqual(([s["nome"] for s in self.a.analisi], [t for t, _, _ in self.a.film], self.a.in_corso, len(self.avvisate)), (["Dark"], ["Dune"], False, 1))
        with patch.object(media, "analizza_libreria", side_effect=OSError("disco staccato")):
            self.a.carica()
        self.assertEqual((self.a.errore, [s["nome"] for s in self.a.analisi]), ("disco staccato", ["Dark"]))   # the old data stay visible
        with patch.object(compiti, "cartella_media", return_value=str(self.radice / "manca")):
            self.a.carica()
            self.assertIn("non si apre", self.a.errore)

    def test_una_lettura_alla_volta_e_poi_si_rifa(self):
        vere = []

        def analizza(*_a):
            vere.append(1)
            if len(vere) == 1:
                self.a.carica()   # a file disappeared while reading
            return [], []
        with patch.object(media, "analizza_libreria", side_effect=analizza):
            self.a.carica()
        self.assertEqual(len(vere), 2)

    def test_arrivi_dalla_lista(self):
        from core import da_vedere
        da_vedere.aggiungi({"tipo": "film", "nome": "Dune", "anno": 2021})
        self.file("Film/Dune (2021).mkv")
        self.a.carica()
        self.assertEqual(self.app.notifica.call_args.args, ("Arrivati dalla tua lista", "Dune"))
        self.assertEqual(da_vedere.elenco(), [])

    def test_solo_i_visti(self):
        self.assertFalse(self.a.aggiorna_visti())   # nothing read yet
        self.a.carica()
        self.avvisate.clear()
        with patch.object(compiti, "cancella_in_automatico") as pulisci:
            self.assertTrue(self.a.aggiorna_visti())
            pulisci.assert_called_once()
        self.assertEqual(len(self.avvisate), 1)


class FileMancanti(unittest.TestCase):
    def setUp(self):
        import tempfile
        from core import file_mancanti
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.radice = Path(temp.name)
        self.lib = self.radice / "Libreria"
        self.lib.mkdir()
        self.enterContext(patch.dict(os.environ, {"LOCALAPPDATA": temp.name}))
        self.enterContext(patch.object(file_mancanti, "_ultime", {}))
        self.enterContext(patch.object(file_mancanti, "_iniziali", {}))
        self.m = file_mancanti

    def video(self, nome="Film/A (2020).mkv"):
        p = self.lib / nome
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"fixture")
        return p

    def foto(self):
        from core.sincronizza import elenco_locale
        foto = {}
        elenco_locale(str(self.lib), foto)
        foto["riconosciuti"] = set(foto["video"])
        return foto

    def osserva(self, ora):
        return self.m.aggiorna(self.foto(), ora)

    def test_due_scansioni_e_conferma_unica_anche_dopo_riavvio(self):
        p = self.video()
        self.assertEqual(self.osserva(1000), [])
        p.unlink()
        self.assertEqual(self.osserva(1001), [])
        self.assertEqual(self.osserva(1030), [])
        self.m._ultime.clear()   # restart: persisted first missing observation remains
        avvisi = self.osserva(1061)
        self.assertEqual(len(avvisi), 1)
        self.assertTrue(self.m.attuale(avvisi[0], str(self.lib)))
        self.m.conferma(avvisi)
        self.assertEqual(self.osserva(1200), [])
        p = self.video()
        self.osserva(1300)
        p.unlink()
        self.osserva(1301)
        self.assertEqual(len(self.osserva(1361)), 1)

    def test_rinomina_rimozione_volontaria_e_ripristino(self):
        from core import pulizia_visti
        p = self.video()
        q = self.video("Film/B (2020).mkv")
        r = self.video("Film/C (2020).mkv")
        self.osserva(1000)
        p.rename(p.with_name("A rinominato (2020).mkv"))
        # Actual application deletion, not a mock of the advisory registry.
        pulizia_visti.cancella([{"percorso": str(q), "titolo": "B"}], cestino=False)
        self.assertFalse(q.exists())
        firma = self.m.firma(r.stat())
        r.unlink()
        self.m.rimossi([(str(r), firma)])
        self.assertEqual(self.osserva(1001), [])
        self.assertEqual(self.osserva(1100), [])
        self.video("Film/C (2020).mkv")
        self.osserva(1101)
        r.unlink()
        self.osserva(1102)
        avvisi = self.osserva(1162)
        self.assertEqual([x[0] for x in avvisi], [self.m.chiave(r)])
        self.video("Film/C (2020).mkv")
        self.assertFalse(self.m.attuale(avvisi[0], str(self.lib)))

    def test_cartella_intera_e_disco_sostituito_o_scansione_incompleta(self):
        import shutil
        p = self.video("Film/A (2020)/A (2020).mkv")
        self.osserva(1000)
        shutil.rmtree(p.parent)
        incompleta = self.foto()
        incompleta["completa"] = False
        self.assertEqual(self.m.aggiorna(incompleta, 1001), [])
        self.assertEqual(self.osserva(1100), [])
        avvisi = self.osserva(1160)
        self.assertEqual(len(avvisi), 1)
        self.lib.rename(self.radice / "scollegata")
        self.lib.mkdir()
        self.assertFalse(self.m.attuale(avvisi[0], str(self.lib)))
        self.assertEqual(self.osserva(1200), [])
        self.assertEqual(self.osserva(1300), [])

    def test_rimozione_dopo_sostituzione_non_avvisa(self):
        from core import pulizia_visti
        p = self.video()
        self.osserva(1000)
        vecchia = self.foto()
        p.write_bytes(b"new replacement")
        pulizia_visti.cancella([{"percorso": str(p), "titolo": "A"}], cestino=False)
        self.assertFalse(p.exists())
        self.assertEqual(self.m.aggiorna(vecchia, 1001), [])
        self.assertEqual(self.osserva(1100), [])
        self.assertEqual(self.osserva(1200), [])

    def test_notifica_con_nome_originale_e_senza_doppione(self):
        from core import compiti, lingua, notifiche_recenti
        p = self.video("Film/Titolo Maiuscolo (2020).mkv")
        self.osserva(1000)
        p.unlink()
        self.osserva(1001)
        app = MagicMock()
        app._chiusura = threading.Event()
        with patch.object(compiti, "cartella_media", return_value=str(self.lib)), patch.object(self.m, "ATTESA", 0):
            app.notifica.side_effect = notifiche_recenti.annota
            compiti._controlla_file_mancanti(app, str(self.lib), self.foto())
            app.notifica.assert_called_once()
            titolo, testo = app.notifica.call_args.args
            self.assertEqual(titolo, lingua.t("files.missing_title"))
            self.assertIn(p.name, testo)
            self.assertEqual(notifiche_recenti.ultimo_file_mancante()["testo"], testo)
            compiti._controlla_file_mancanti(app, str(self.lib), self.foto())
            app.notifica.assert_called_once()

    def test_scansioni_nello_stesso_tick_e_marca_di_rimozione(self):
        # Windows monotonic()/time() may share a tick between distinct disk inventories.
        # Neither an earlier inventory nor a removal mark may hide a restored file.
        p = self.video()
        with patch.object(self.m.time, "monotonic_ns", return_value=12345), patch.object(self.m.time, "time", return_value=2000):
            prima = self.foto()
            self.assertEqual(self.m.aggiorna(prima, 2000), [])
            vecchia = self.foto()
            f = self.m.firma(p.stat())
            p.unlink()
            self.m.rimossi([(str(p), f)])
            self.assertEqual(self.m.aggiorna(vecchia, 2001), [])
            p = self.video()
            ripristinata = self.foto()
            self.assertGreater(ripristinata["ordine"], vecchia["ordine"])
            self.assertEqual(self.m.aggiorna(ripristinata, 2002), [])
            self.assertIn(self.m.chiave(p), self.m._carica()["voci"])
            # A late older result cannot resurrect a stale warning or overwrite a newer scan.
            self.assertEqual(self.m.aggiorna(prima, 2003), [])
            p.unlink()
            self.assertEqual(self.osserva(2004), [])
            self.assertEqual(self.osserva(2063), [])
            self.assertEqual(len(self.osserva(2064)), 1)

    def test_marca_disco_di_processo_precedente_non_nasconde_ripristino(self):
        from itertools import count
        p = self.video()
        self.osserva(1000)
        f = self.m.firma(p.stat())
        p.unlink()
        self.m.rimossi([(str(p), f)])
        p = self.video()
        self.m._ultime.clear()
        with patch.object(self.m, "_sessione", "nuovo-processo"), patch.object(self.m, "_ordini", count(1)):
            self.assertEqual(self.osserva(1001), [])
            self.assertIn(self.m.chiave(p), self.m._carica()["voci"])
            p.unlink()
            self.assertEqual(self.osserva(1002), [])
            self.assertEqual(len(self.osserva(1062)), 1)

    def test_scansione_vecchia_non_reintroduce_rimozione(self):
        p = self.video()
        self.osserva(1000)
        vecchia = self.foto()
        f = self.m.firma(p.stat())
        p.unlink()
        self.m.rimossi([(str(p), f)])
        self.assertEqual(self.m.aggiorna(vecchia, 1001), [])
        self.assertEqual(self.osserva(1100), [])
        self.assertEqual(self.osserva(1200), [])

    def test_avvisi_limitati_conservati_e_senza_doppione(self):
        for i in range(5):
            self.video(f"Film/{i} (2020).mkv")
        self.osserva(1000)
        for p in (self.lib / "Film").iterdir():
            p.unlink()
        self.osserva(1001)
        a = self.osserva(1061)
        self.assertEqual(len(a), 3)
        self.m.conferma(a)
        b = self.osserva(1062)
        self.assertEqual(len(b), 2)
        self.assertFalse({x[0] for x in a} & {x[0] for x in b})
        self.m.conferma(b)
        self.assertEqual(self.osserva(1063), [])


class ProveRisposteDalTelefono(Dal):
    def test_visto_dal_telefono(self):
        from core import visti
        visti_telefono._salva_attesa({"ab12": {"tipo": "episodio", "serie": "Dark", "stagione": 1, "episodio": 1, "percorso": "x"}})
        risposta = "visto:ab12"
        with patch.object(notifiche_tel, "risposte", return_value=[risposta, "visto:falso", "spam"]):
            fatti = visti_telefono.gestisci_risposte(lambda _p: None, app=self.app)
        self.assertEqual((len(fatti), visti.episodi_visti(visti.carica(), "Dark")), (1, {(1, 1)}))


if __name__ == "__main__":
    unittest.main()
