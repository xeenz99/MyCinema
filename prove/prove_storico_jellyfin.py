"""Convalida dell’inventario Jellyfin e isolamento della cache senza rete né profili reali."""

import unittest
from unittest.mock import patch

from core import identificazioni, streaming, visti


def episodio(id_item, visto):
    return {"Id": id_item, "Type": "Episode", "Name": "Primo episodio", "SeriesName": "Anime di prova",
            "ParentIndexNumber": 1, "IndexNumber": 1, "UserData": {"Played": visto}}


class ProveStoricoJellyfin(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(streaming, "_non_visti_ricordo", {}))
        self.enterContext(patch.object(streaming, "_positivi_ricordo", {}))
        self.enterContext(patch.object(streaming, "token_attivo", return_value="token-di-prova"))
        self.enterContext(patch.object(streaming, "in_esecuzione", return_value=True))
        self.enterContext(patch.object(streaming, "_id_utente", return_value="utente-di-prova"))
        self.enterContext(patch.object(streaming, "_ripristina_progressi_rinomina", return_value=set()))
        self.enterContext(patch.object(streaming.profili, "id_attivo", return_value="profilo-di-prova"))
        self.enterContext(patch.object(identificazioni, "indice_gruppi_serie", return_value={}))
        self.enterContext(patch.object(streaming, "_elementi", return_value=[]))

    def test_attivita_scartata_dopo_cambio_a_b_a(self):
        contesto = ("profilo-di-prova", 10)
        def inventario(*args, **kwargs):
            nonlocal contesto
            contesto = ("profilo-di-prova", 12)
            return [streaming._voce(episodio("vista", True))]
        with patch.object(streaming.profili, "contesto_attivo", side_effect=lambda: contesto), \
                patch.object(streaming, "_stati_visione", side_effect=inventario), \
                patch.object(streaming, "_elementi") as elementi:
            self.assertIsNone(streaming.attivita_jellyfin())
            elementi.assert_not_called()

    def test_richiesta_attivita_non_usa_server_subentrato(self):
        originale = "http://127.0.0.1:9"
        altro = "http://127.0.0.1:10"
        def risposta(metodo, percorso, corpo=None, **opzioni):
            self.assertEqual(opzioni["server"], originale)
            streaming.INDIRIZZO = altro
            return {"Items": [], "TotalRecordCount": 0}
        with patch.object(streaming, "INDIRIZZO", originale), \
                patch.object(streaming, "_richiesta", side_effect=risposta) as richiesta, \
                patch.object(streaming, "_elementi") as elementi:
            self.assertIsNone(streaming.attivita_jellyfin())
            richiesta.assert_called_once()
            elementi.assert_not_called()

    def test_titoli_coda_non_scrivono_dopo_cambio_profilo(self):
        contesto = ("profilo-di-prova", 10)
        attivita = {"continua": [{"id": "episodio", "tipo": "episodio", "posizione_s": 200}],
                    "_contesto_profilo": contesto, "_server_attivita": streaming.INDIRIZZO,
                    "_utente_attivita": "utente-di-prova"}
        def coda(item, richiedi):
            nonlocal contesto
            contesto = ("profilo-di-prova", 12)
            return 200
        with patch.object(streaming.profili, "contesto_attivo", side_effect=lambda: contesto), \
                patch.object(streaming.profili, "attivo", return_value={"jellyfin_id": "utente-di-prova"}), \
                patch.object(streaming, "inizio_titoli_coda", side_effect=coda), \
                patch.object(streaming, "_richiesta") as richiesta:
            self.assertEqual(streaming.visti_ai_titoli_di_coda(attivita), 0)
            richiesta.assert_not_called()

    def test_film_sostituito_resta_visto_se_jellyfin_lo_crede_nuovo(self):
        import json
        import os
        import tempfile
        from core import catalogo, raccolta
        with tempfile.TemporaryDirectory() as d:
            nuovo, altro = os.path.join(d, "Film (2008).mkv"), os.path.join(d, "Altro (2009).mkv")
            stato = os.path.join(d, "raccolta.json")
            with open(stato, "w", encoding="utf-8") as f:
                json.dump({"storico": [{"a": nuovo, "sostituito": {"origine": "x", "cartella": "y"}}, {"a": altro}]}, f)

            def giro(percorso, titolo, anno, revisione=None):
                k = catalogo.chiave(titolo)
                dati = {"serie": {}, "film": {k: {"nome": titolo, "anno": anno, "data": "2026-12-01"}}, "tolti": {}}
                if revisione:
                    dati["revisione_storico"] = revisione
                visti._tolti_da_jellyfin(dati, {"visti": [], "non_visti": [
                    {"tipo": "film", "titolo": titolo, "anno": anno, "percorso": percorso, "ultima_visione": None}]}, {})
                return k in dati["film"], bool(dati.get("conflitto_inventario"))
            with patch.object(raccolta, "_file_stato", return_value=stato):
                self.assertEqual(giro(nuovo, "Film", 2008), (True, False))
                self.assertEqual(giro(nuovo, "Film", 2008, 1), (True, False))
                self.assertEqual(giro(altro, "Altro", 2009), (False, False))   # tolto davvero da Jellyfin: come prima
                with open(stato, "w", encoding="utf-8") as f:
                    f.write("rovinato")
                self.assertEqual(giro(nuovo, "Film", 2008), (False, False))

    def test_rilettura_dopo_marcatura_soltanto_se_jellyfin_conferma(self):
        from unittest.mock import Mock
        from types import SimpleNamespace
        poi = Mock()
        def esegui_thread(target, **kw):
            return SimpleNamespace(start=target)
        voce = {"tipo": "episodio", "serie": "Prova", "stagione": 1, "episodio": 1}
        with patch.object(visti.threading, "Thread", side_effect=esegui_thread), \
                patch.object(streaming, "rifletti_visto", return_value=0):
            visti.rifletti([voce], True, poi=poi)
        poi.assert_not_called()
        with patch.object(visti.threading, "Thread", side_effect=esegui_thread), \
                patch.object(streaming, "rifletti_visto", return_value=1):
            visti.rifletti([voce], True, poi=poi)
        poi.assert_called_once_with()

    def test_archivio_non_pubblica_attivita_di_profilo_cambiato(self):
        from types import SimpleNamespace
        from ui.pagine_media import Archivio
        archivio = SimpleNamespace(attivita={"continua": []})
        prima = archivio.attivita
        with patch.object(streaming.profili, "contesto_attivo", side_effect=[("A", 1), ("B", 2)]), \
                patch.object(streaming, "attivita_jellyfin", return_value={"continua": [episodio("vista", True)]}), \
                patch.object(streaming, "visti_ai_titoli_di_coda") as coda, patch.object(visti, "unisci_jellyfin") as unisci:
            self.assertEqual(Archivio._leggi_jellyfin(archivio), 0)
            self.assertIs(archivio.attivita, prima)
            coda.assert_not_called()
            unisci.assert_not_called()

    def test_archivio_conserva_ultima_attivita_durante_errore_di_rete(self):
        from types import SimpleNamespace
        from ui.pagine_media import Archivio
        prima = {"continua": [episodio("vista", True)]}
        archivio = SimpleNamespace(attivita=prima)
        with patch.object(streaming.profili, "contesto_attivo", return_value=("A", 1)), \
                patch.object(streaming, "attivita_jellyfin", return_value=None), \
                patch.object(visti, "unisci_jellyfin") as unisci:
            self.assertEqual(Archivio._leggi_jellyfin(archivio), 0)
            self.assertIs(archivio.attivita, prima)
            unisci.assert_not_called()

    def test_riprese_incomplete_non_diventano_una_lista_vuota(self):
        for risposte in ([RuntimeError("Resume non disponibile")],
                         [[], RuntimeError("NextUp non disponibile")]):
            with self.subTest(risposte=risposte), \
                    patch.object(streaming, "_stati_visione", return_value=[]), \
                    patch.object(streaming, "_elementi", side_effect=risposte) as elementi, \
                    patch.object(streaming, "_non_visti") as non_visti:
                self.assertIsNone(streaming.attivita_jellyfin())
                self.assertTrue(all(c.kwargs["rigoroso"] for c in elementi.call_args_list))
                non_visti.assert_not_called()

    def test_f25_04_reset_film_persistente_rifiuta_conferme_vecchie(self):
        import tempfile
        import os
        from core import catalogo
        titolo = "Film fixture reset"
        k = catalogo.chiave(titolo)
        with tempfile.TemporaryDirectory() as tmp, patch.object(visti, "_file", return_value=os.path.join(tmp, "visti.json")):
            visti.segna_film(titolo, True, 2008)
            visti.segna_film(titolo, False, 2008)
            self.assertNotIn(k, visti.carica()["film"])
            self.assertEqual(visti.carica()["reset_film"][k]["anno"], 2008)
            voce = {"tipo": "film", "titolo": titolo, "anno": 2008,
                    "ultima_visione": "2000-01-01T00:00:00+00:00"}
            self.assertEqual(visti.unisci_jellyfin({"visti": [voce]}), 0)
            self.assertNotIn(k, visti.carica()["film"])
            voce["ultima_visione"] = "2099-01-01T00:00:00+00:00"
            voce["anno"] = 2010
            self.assertEqual(visti.unisci_jellyfin({"visti": [voce]}), 0)
            voce["anno"] = 2008
            self.assertEqual(visti.unisci_jellyfin({"visti": [voce]}), 1)
            self.assertIn(k, visti.carica()["film"])
            self.assertNotIn(k, visti.carica().get("reset_film", {}))

    def test_f25_04_non_visto_film_omonimo_non_cancella_storico(self):
        from core import catalogo
        from copy import deepcopy
        titolo = "Film fixture"
        k = catalogo.chiave(titolo)
        storico = {"serie": {}, "film": {k: {"nome": titolo, "anno": 2008,
                   "data": "2026-12-22"}}, "tolti": {}}
        for anno in (2025, None, 2008):
            with self.subTest(anno=anno):
                dati = deepcopy(storico)
                tolti = visti._tolti_da_jellyfin(dati, {"non_visti": [
                    {"tipo": "film", "titolo": titolo, "anno": anno}]}, {})
                self.assertEqual(tolti, int(anno == 2008))
                self.assertEqual(k in dati["film"], anno != 2008)

    def test_f25_04_snapshot_ripristinato_conserva_la_visione(self):
        self._snapshot_ripristinato(conserva=True)

    def test_f25_04_da_vedere_scelto_su_jellyfin_resta_valido(self):
        # Jellyfin clears the position when a title is marked unwatched: without one the choice still counts.
        from copy import deepcopy
        from core import catalogo
        episodio = {"tipo": "episodio", "serie": "Serie", "stagione": 1, "episodio": 2}
        storico = {"serie": {"serie": {"nome": "Serie", "episodi": {"1x2": "2026-12-22T09:00:00Z"}}},
                   "film": {catalogo.chiave("Film"): {"nome": "Film", "anno": 2008, "data": "2026-12-22T09:00:00Z"}}, "tolti": {}}
        for posizione, restano in ((0, False), (900, True)):
            d = deepcopy(storico)
            visti._tolti_da_jellyfin(d, {"visti": [], "non_visti": [
                dict(episodio, posizione_s=posizione), {"tipo": "film", "titolo": "Film", "anno": 2008, "posizione_s": posizione}]}, {})
            with self.subTest(posizione=posizione):
                self.assertEqual((bool(d["film"]), bool(d["serie"]["serie"]["episodi"])), (restano, restano))

    def test_f25_04_snapshot_contraddittorio_conserva_la_visione(self):
        self._snapshot_ripristinato(conserva=False)

    def _snapshot_ripristinato(self, conserva):
        # A non-watched inventory may mean rollback or intentional unwatch.
        from copy import deepcopy
        from core import catalogo
        titolo = "Film fixture rollback"
        k = catalogo.chiave(titolo)
        storico = {"serie": {}, "film": {k: {"nome": titolo, "anno": 2008,
                   "data": "2026-12-22T09:00:00Z"}}, "tolti": {}}
        vecchio = {"visti": [], "non_visti": [{"tipo": "film", "titolo": titolo,
                    "anno": 2008}], "continua": [{"tipo": "film", "titolo": titolo,
                    "posizione_s": 900}]}
        with patch.object(visti, "carica", return_value=deepcopy(storico)) as carica, patch.object(visti, "salva") as salva:
            visti.unisci_jellyfin(vecchio)
            if conserva:
                self.assertIn(k, carica.return_value["film"])
            self.assertEqual(storico["film"][k]["data"], "2026-12-22T09:00:00Z")
        # Conflicting positive/negative inventory must preserve confirmed viewing.
        with patch.object(visti, "carica", return_value=deepcopy(storico)) as carica, patch.object(visti, "salva"):
            visti.unisci_jellyfin(dict(vecchio, visti=[{"tipo": "film",
                "titolo": titolo, "anno": 2008, "data": "2026-12-22T09:00:00Z"}]))
            self.assertIn(k, carica.return_value["film"])

    def test_f25_04_riavvio_con_marcatura_locale_pendente(self):
        from types import SimpleNamespace
        from ui.pagine_media import Archivio
        manuale = {"serie": {"animediprova": {"nome": "Anime di prova",
                                             "episodi": {"1x1": "manuale"}}},
                   "film": {}, "tolti": {}}
        ghost = streaming._voce(episodio("vecchia-ripresa", False))
        prima = {"continua": [ghost], "prossimi": [], "visti": []}
        archivio = SimpleNamespace(attivita=prima)
        confermato = dict(episodio("nuovo-visto", True), IndexNumber=2)
        ripresa = dict(episodio("nuova-ripresa", False), IndexNumber=3,
                       UserData={"Played": False, "PlaybackPositionTicks": 470000000})
        non_confermato = streaming._voce(episodio("manuale-pendente", False))
        with patch.object(streaming.profili, "contesto_attivo", return_value=("profilo-di-prova", 1)), \
                patch.object(streaming, "in_esecuzione", return_value=False) as online, \
                patch.object(streaming, "_stati_visione",
                             return_value=[streaming._voce(confermato)]) as inventario, \
                patch.object(streaming, "_non_visti", return_value=[non_confermato]), \
                patch.object(visti, "carica", return_value=manuale), \
                patch.object(visti, "salva") as salva:
            self.assertEqual(Archivio._leggi_jellyfin(archivio), 0)
            self.assertIs(archivio.attivita, prima)
            inventario.assert_not_called()
            salva.assert_not_called()
            online.return_value = True
            # Server is back, but NextUp is not ready yet: do not publish partial data.
            with patch.object(identificazioni, "progressi_da_ripristinare", return_value=[]), \
                    patch.object(streaming, "_elementi",
                              side_effect=[[ripresa], RuntimeError("NextUp unavailable")]):
                self.assertEqual(Archivio._leggi_jellyfin(archivio, solo_lettura=True), 0)
            self.assertIs(archivio.attivita, prima)
            salva.assert_not_called()
            self.assertEqual(manuale["serie"]["animediprova"]["episodi"], {"1x1": "manuale"})
            # Full inventory, resume and next-up now agree. The unacknowledged
            # manual mark must survive and the stale resume must disappear.
            with patch.object(identificazioni, "progressi_da_ripristinare", return_value=[]), \
                    patch.object(streaming, "_elementi", side_effect=[[ripresa], [], [ripresa], []]):
                self.assertEqual(Archivio._leggi_jellyfin(archivio, solo_lettura=True), 1)
                self.assertEqual(Archivio._leggi_jellyfin(archivio, solo_lettura=True), 0)
            episodi = manuale["serie"]["animediprova"]["episodi"]
            self.assertEqual(episodi, {"1x1": "manuale", "1x2": "jellyfin"})
            self.assertEqual([v["id"] for v in archivio.attivita["continua"]], ["nuova-ripresa"])
            self.assertEqual(archivio.attivita["continua"][0]["posizione_s"], 47)
            self.assertEqual(archivio.attivita["continua"][0]["episodio"], 3)
            salva.assert_called_once()

    def test_archivio_non_pubblica_attivita_se_il_registro_non_si_salva(self):
        from types import SimpleNamespace
        from ui.pagine_media import Archivio
        prima = {"continua": [episodio("vista", True)]}
        archivio = SimpleNamespace(attivita=prima)
        chiave = ("server", "A", "uid")
        streaming._non_visti_ricordo[chiave] = 1000
        attivita = {"continua": [], "non_visti": [], "_contesto_profilo": ("A", 1),
                    "_server_attivita": "server", "_utente_attivita": "uid"}
        with patch.object(streaming, "attivita_jellyfin", return_value=attivita), \
                patch.object(visti, "unisci_jellyfin", side_effect=OSError("registro indisponibile")), \
                patch.object(streaming.profili, "contesto_attivo", return_value=("A", 1)):
            self.assertEqual(Archivio._leggi_jellyfin(archivio, solo_lettura=True), 0)
            self.assertIs(archivio.attivita, prima)
            self.assertNotIn(chiave, streaming._non_visti_ricordo)

    def test_aggiornamento_in_background_senza_riavvio_e_senza_doppie_richieste(self):
        import threading
        from types import SimpleNamespace
        from ui import pagine_media
        app = SimpleNamespace(_chiusura=threading.Event(), after=lambda *_: None)
        archivio = pagine_media.Archivio(app)
        archivio.analisi = []
        revisione = archivio.revisione_visione
        lavori = []

        def avvia(app, stop, fn, **kw):
            lavori.append(fn)
            return object()

        def leggi(solo_lettura=False):
            self.assertTrue(solo_lettura)
            archivio.attivita = {"continua": [{"serie": "Mr. Robot", "posizione_s": 900}]}
            return 0

        with patch.object(pagine_media.ciclo_vita, "avvia_thread", side_effect=avvia), \
                patch.object(archivio, "_leggi_jellyfin", side_effect=leggi), \
                patch.object(pagine_media.media, "applica_visti") as applica, \
                patch.object(pagine_media, "controlla_pulizia"), \
                patch.object(pagine_media.time, "monotonic_ns", return_value=revisione):
            self.assertTrue(archivio.aggiorna_visti(intervallo=10))
            self.assertFalse(archivio.aggiorna_visti(intervallo=10))
            lavori[0]()
            self.assertEqual(archivio.attivita["continua"][0]["posizione_s"], 900)
            self.assertNotEqual(archivio.revisione_visione, revisione)
            applica.assert_called_once_with(archivio.analisi)
            self.assertFalse(archivio.aggiorna_visti(intervallo=10))

    def test_attivita_obsoleta_non_modifica_storico(self):
        attivita = {"visti": [streaming._voce(episodio("vista", True))],
                    "_contesto_profilo": ("profilo-di-prova", 10)}
        with patch.object(streaming.profili, "contesto_attivo", return_value=("profilo-di-prova", 12)), \
                patch.object(visti, "carica") as carica, patch.object(visti, "salva") as salva:
            self.assertEqual(visti.unisci_jellyfin(attivita), 0)
            carica.assert_not_called()
            salva.assert_not_called()

    def test_sottrazione_sospesa_su_risposte_incomplete_e_ripresa_dopo_esito_valido(self):
        non_visto = {"Items": [episodio("copia-non-vista", False)], "TotalRecordCount": 1}
        risposte_incomplete = (
            {},
            {"Items": []},
            {"Items": [], "TotalRecordCount": 1},
            {"Items": [episodio("copia", True), episodio("copia", True)], "TotalRecordCount": 2},
            {"Items": [episodio("copia", False)], "TotalRecordCount": 1},
            {"Items": [dict(episodio("copia", True), IndexNumber=None)], "TotalRecordCount": 1},
        )
        for incompleta in risposte_incomplete:
            with self.subTest(risposta=incompleta):
                with patch.object(streaming, "_richiesta", return_value=incompleta) as richiesta:
                    attivita = streaming.attivita_jellyfin()
                    self.assertIsNone(attivita["non_visti"])
                    self.assertFalse(any("IsUnplayed" in args.args[1] for args in richiesta.call_args_list))

        convalida = [{"Items": [], "TotalRecordCount": 0}, non_visto]
        with patch.object(streaming, "_richiesta", side_effect=convalida):
            attivita = streaming.attivita_jellyfin()
        storico = {"serie": {"animediprova": {"nome": "Anime di prova", "episodi": {"1x1": "2026-12-17"}}},
                   "film": {}, "tolti": {}}
        with patch.object(visti, "carica", return_value=storico), patch.object(visti, "salva") as salva:
            self.assertEqual(visti.unisci_jellyfin(attivita), 0)
            salva.assert_called_once()
        self.assertNotIn("1x1", storico["serie"]["animediprova"]["episodi"])

    def test_copia_vista_prevale_su_copia_non_vista(self):
        viste = {"Items": [episodio("copia-vista", True)], "TotalRecordCount": 1}
        non_viste = {"Items": [episodio("altra-copia", False)], "TotalRecordCount": 1}
        with patch.object(streaming, "_richiesta", side_effect=[viste, non_viste]):
            attivita = streaming.attivita_jellyfin()
        d = {"serie": {"animediprova": {"nome": "Anime di prova", "episodi": {"1x1": "2026-12-17"}}},
             "film": {}, "tolti": {}}
        with patch.object(visti, "carica", return_value=d), patch.object(visti, "salva") as salva:
            self.assertEqual(visti.unisci_jellyfin(attivita), 0)
            salva.assert_not_called()
        self.assertIn("1x1", d["serie"]["animediprova"]["episodi"])

    def test_copia_vista_prevale_con_grafie_diverse_della_stessa_chiave(self):
        # I due nomi hanno la stessa chiave in visti.json: una copia non vista
        # non deve sottrarre la conferma positiva dell'altra copia.
        vista = dict(episodio("copia-vista", True), SeriesName="Anime di prova")
        altra = dict(episodio("altra-copia", False), SeriesName="ANIME.DI.PROVA")
        with patch.object(streaming, "_richiesta", side_effect=[
                {"Items": [vista], "TotalRecordCount": 1},
                {"Items": [altra], "TotalRecordCount": 1}]):
            attivita = streaming.attivita_jellyfin()
        d = {"serie": {}, "film": {}, "tolti": {}}
        with patch.object(visti, "carica", return_value=d), patch.object(visti, "salva") as salva:
            self.assertEqual(visti.unisci_jellyfin(attivita), 1)
            salva.assert_called_once()
        self.assertEqual(visti.episodi_visti(d, "Anime di prova"), {(1, 1)})

    def test_copia_non_vista_di_altra_serie_non_protetta(self):
        vista = dict(episodio("copia-vista", True), SeriesName="Anime di prova")
        altra = dict(episodio("altra-serie", False), SeriesName="Anime distinto")
        with patch.object(streaming, "_richiesta", side_effect=[
                {"Items": [vista], "TotalRecordCount": 1},
                {"Items": [altra], "TotalRecordCount": 1}]):
            attivita = streaming.attivita_jellyfin()
        d = {"serie": {"animedistinto": {"nome": "Anime distinto",
                                        "episodi": {"1x1": "2026-12-17"}}},
             "film": {}, "tolti": {}}
        with patch.object(visti, "carica", return_value=d), patch.object(visti, "salva"):
            visti.unisci_jellyfin(attivita)
        self.assertEqual(visti.episodi_visti(d, "Anime di prova"), {(1, 1)})
        self.assertEqual(visti.episodi_visti(d, "Anime distinto"), set())

    def test_indice_non_sceglie_arbitrariamente_copie_o_film_omonimi(self):
        copie = [dict(episodio("copia-a", True), Path="copia-a.mkv"),
                 dict(episodio("copia-b", False), Path="copia-b.mkv")]
        film = [{"Id": item, "Type": "Movie", "Name": "Film di prova", "ProductionYear": anno}
                for item, anno in (("primo", 2000), ("secondo", 2020), ("terzo", 2020))]
        chiave = ("server-di-prova", "profilo-di-prova", b"impronta")
        with patch.object(streaming, "_indice", {"t": 0, "percorsi": {}, "episodi": {}, "film": []}), \
                patch.object(streaming, "_identita_indice", return_value=(chiave, "token", "utente-di-prova")), \
                patch.object(streaming, "_elementi", return_value=copie + film), \
                patch.object(identificazioni, "storico_percorso", return_value=None):
            voce = {"tipo": "episodio", "serie": "Anime di prova", "stagione": 1, "episodio": 1}
            self.assertIsNone(streaming._id_di(voce))
            self.assertEqual(streaming._id_di(dict(voce, percorso="copia-b.mkv")), "copia-b")
            titolo = {"tipo": "film", "titolo": "Film di prova"}
            self.assertIsNone(streaming._id_di(titolo))
            self.assertIsNone(streaming._id_di(dict(titolo, anno=1990)))
            self.assertIsNone(streaming._id_di(dict(titolo, anno=2020)))
            self.assertEqual(streaming._id_di(dict(titolo, anno=2000)), "primo")

    def test_cache_per_server_profilo_account_e_nessun_blocco_dopo_errore(self):
        a = ("server-a", "profilo-a", "uid-a")
        b = ("server-a", "profilo-b", "uid-a")
        c = ("server-a", "profilo-a", "uid-b")
        d = ("server-b", "profilo-a", "uid-a")
        vuota = {"Items": [], "TotalRecordCount": 0}
        with patch.object(streaming, "_richiesta", side_effect=[{}, {}, vuota, vuota, vuota, vuota, vuota]) as richiesta:
            self.assertIsNone(streaming._non_visti("uid-a", "test", "", a))
            for chiave in (a, b, c, d):
                self.assertEqual(streaming._non_visti(chiave[2], "test", "", chiave), [])
            self.assertIsNone(streaming._non_visti("uid-a", "test", "", a))
            with patch.object(streaming.time, "monotonic",
                              return_value=streaming._non_visti_ricordo[a]):
                self.assertEqual(streaming._non_visti("uid-a", "test", "", a), [])
            self.assertEqual(richiesta.call_count, 7)

    def test_marcatura_manuale_protetta_finche_non_confermata(self):
        manuale = {"serie": {"animediprova": {"nome": "Anime di prova", "episodi": {"1x1": "manuale"}}},
                   "film": {}, "tolti": {}}
        visto = streaming._voce(episodio("uno", True))
        non_visto = streaming._voce(episodio("uno", False))
        with patch.object(visti, "carica", return_value=manuale), patch.object(visti, "salva"):
            visti.unisci_jellyfin({"visti": [], "non_visti": [non_visto]})
            self.assertEqual(manuale["serie"]["animediprova"]["episodi"]["1x1"], "manuale")
            visti.unisci_jellyfin({"visti": [visto], "non_visti": []})
            self.assertEqual(manuale["serie"]["animediprova"]["episodi"]["1x1"], "jellyfin")
            visti.unisci_jellyfin({"visti": [], "non_visti": [non_visto]})
        self.assertNotIn("1x1", manuale["serie"]["animediprova"]["episodi"])

    def test_marcatura_accodata_non_passata_al_profilo_successivo(self):
        from types import SimpleNamespace
        contesto = ("A", 10)
        lavori = []
        def accoda(target, **kw):
            return SimpleNamespace(start=lambda: lavori.append(target))
        with patch.object(visti.threading, "Thread", side_effect=accoda), \
                patch.object(streaming.profili, "contesto_attivo", side_effect=lambda: contesto), \
                patch.object(streaming.profili, "id_attivo", side_effect=lambda: contesto[0]), \
                patch.object(streaming, "segna_visto") as segna:
            visti.rifletti([{"tipo": "episodio", "serie": "Prova", "stagione": 1, "episodio": 1}])
            contesto = ("B", 11)
            lavori[0]()
            segna.assert_not_called()

    def test_sottrazione_esplicita_senza_attendere_scadenza(self):
        vista = streaming._voce(episodio("vista", True))
        non_vista = streaming._voce(episodio("vista", False))
        chiave = ("server", "profilo", "uid")
        with patch.object(streaming, "_stati_visione", side_effect=[[], None, [non_vista]]) as leggi:
            self.assertEqual(streaming._non_visti("uid", "token", "", chiave, positivi={vista["id"]}), [])
            self.assertIsNone(streaming._non_visti("uid", "token", "", chiave, positivi=set()))
            self.assertEqual(streaming._non_visti("uid", "token", "", chiave, positivi=set()), [non_vista])
            self.assertIsNone(streaming._non_visti("uid", "token", "", chiave, positivi=set()))
            self.assertEqual(leggi.call_count, 3)

    def test_rimozione_da_jellyfin_non_cancella_episodio_archiviato(self):
        vista = episodio("vista", True)
        with patch.object(streaming, "_richiesta", side_effect=[
                {"Items": [vista], "TotalRecordCount": 1}, {"Items": [], "TotalRecordCount": 0},
                {"Items": [], "TotalRecordCount": 0}, {"Items": [], "TotalRecordCount": 0}]):
            streaming.attivita_jellyfin()
            aggiornata = streaming.attivita_jellyfin()
        storico = {"serie": {"animediprova": {"nome": "Anime di prova", "episodi": {"1x1": "2026-12-17"}}},
                   "film": {}, "tolti": {}}
        with patch.object(visti, "carica", return_value=storico), patch.object(visti, "salva") as salva:
            self.assertEqual(visti.unisci_jellyfin(aggiornata), 0)
            salva.assert_not_called()
        self.assertIn("1x1", storico["serie"]["animediprova"]["episodi"])

    def test_fallback_alla_seconda_api_per_una_lista_parziale(self):
        parziale = {"Items": [], "TotalRecordCount": 2}
        valida = {"Items": [episodio("copia", True)], "TotalRecordCount": 1}
        with patch.object(streaming, "_richiesta", side_effect=[parziale, valida]) as richiesta:
            self.assertEqual(len(streaming._stati_visione("uid-a", "test", "", visto=True)), 1)
        self.assertIn("EnableTotalRecordCount=true", richiesta.call_args.args[1])

    def test_rilettura_player_usa_account_e_server_della_sessione(self):
        import time

        chiamate = []

        def risposta(metodo, percorso, *, token, timeout, server):
            chiamate.append(percorso)
            self.assertEqual((metodo, token, server), ("GET", "prova", "http://127.0.0.1:9"))
            self.assertGreater(timeout, 0)
            self.assertLessEqual(timeout, 3)
            return {"Items": [], "TotalRecordCount": 0}

        with patch.object(streaming, "_richiesta_vera", side_effect=risposta):
            attivita = streaming.attivita_dopo_player("http://127.0.0.1:9", "account", "prova",
                                                     time.monotonic() + 2)
        self.assertEqual(attivita, {"visti": [], "continua": [], "prossimi": [], "non_visti": None})
        self.assertEqual(len(chiamate), 3)
        self.assertTrue(all("account" in chiamata for chiamata in chiamate))

    def test_rilettura_player_rifiuta_una_risposta_ripresa_incompleta(self):
        import time

        with patch.object(streaming, "_richiesta_vera", side_effect=[
            {}, {},
        ]):
            with self.assertRaises(RuntimeError):
                streaming.attivita_dopo_player("http://127.0.0.1:9", "account", "prova",
                                              time.monotonic() + 2)

    def test_rilettura_player_conserva_i_titoli_di_coda_del_solo_episodio_chiuso(self):
        import time

        episodio = {"Id": "episodio", "Type": "Episode",
                    "UserData": {"PlaybackPositionTicks": 1_200_000_000}}
        altro = dict(episodio, Id="altro")
        for valido in (False, True):
            with self.subTest(valido=valido):
                richieste = []

                def rete(metodo, percorso, **_):
                    richieste.append((metodo, percorso))
                    if "Resume" in percorso and len(richieste) == 1:
                        return {"Items": [episodio, altro]}
                    return {"Items": [], "TotalRecordCount": 0}

                with patch.object(streaming, "_richiesta_vera", side_effect=rete), \
                        patch.object(streaming, "inizio_titoli_coda", return_value=125) as coda:
                    esito = streaming.attivita_dopo_player("http://127.0.0.1:9", "account", "prova",
                                                           time.monotonic() + 2, "episodio", lambda: valido)
                self.assertEqual(coda.call_count, 1)
                self.assertEqual(coda.call_args.args, ("episodio",))
                self.assertEqual([p for m, p in richieste if m == "POST"],
                                 ["/Users/account/PlayedItems/episodio"] if valido else [])
                self.assertEqual(esito is not None, valido)


class ProveSincronizzazioneProfiliNonAttivi(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.cartella = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(streaming, "_non_visti_ricordo", {}))
        self.enterContext(patch.object(streaming, "_positivi_ricordo", {}))
        self.enterContext(patch("core.android.cartella_dati", return_value=self.cartella))
        self.a = streaming.profili.crea("Profilo A", "utente-a", "utente-a")["id"]
        self.b = streaming.profili.crea("Profilo B", "utente-b", "utente-b")["id"]
        streaming.profili.imposta_attivo(self.a)
        self.enterContext(patch.object(streaming.credenziali, "carica", side_effect=lambda pid:
            {"jellyfin_id": "utente-b", "token": "token-b"} if pid == self.b else None))
        self.enterContext(patch.object(identificazioni, "indice_gruppi_serie", return_value={}))
        self.enterContext(patch.object(identificazioni, "storico_percorso", return_value=None))

    def test_importa_conferme_solo_nel_profilo_autorizzato(self):
        storico_a = {"serie": {}, "film": {"film-a": {"data": "manuale"}}, "tolti": {}}
        storico_b = {"serie": {}, "film": {}, "tolti": {"animediprova": ["1x2"]},
                     "tolti_quando": {"animediprova": {"1x2": "2026-12-18T21:00:00Z"}}}
        visti.salva(storico_a)
        visti.salva(storico_b, self.b)
        v1 = episodio("uno", True)
        v2 = dict(episodio("due", True), IndexNumber=2,
                  UserData={"Played": True, "LastPlayedDate": "2026-12-17T00:00:00Z"})

        def richiesta(metodo, percorso, **kw):
            self.assertEqual(metodo, "GET")
            self.assertEqual(kw["token"], "token-b")
            self.assertEqual(kw["server"], streaming.INDIRIZZO)
            if percorso == "/Users/Me":
                return {"Id": "utente-b"}
            self.assertIn("/Users/utente-b/Items?", percorso)
            if "Filters=IsUnplayed" in percorso:
                return {"Items": [], "TotalRecordCount": 0}
            self.assertIn("IsPlayed=true", percorso)
            return {"Items": [v1, v2], "TotalRecordCount": 2}

        with patch.object(streaming, "_richiesta", side_effect=richiesta) as rete:
            self.assertEqual(streaming._sincronizza_profilo_non_attivo(self.b), 1)
        self.assertEqual(rete.call_count, 3)
        self.assertEqual(streaming.profili.id_attivo(), self.a)
        self.assertEqual(visti.carica(), storico_a)
        d = visti.carica(self.b)
        self.assertEqual(set(d["serie"]["animediprova"]["episodi"]), {"1x1"})
        self.assertEqual(d["tolti"], storico_b["tolti"])

    def test_rimozione_confermata_soltanto_nel_profilo_non_attivo(self):
        storico = {"serie": {"animediprova": {"nome": "Anime di prova", "episodi": {"1x1": "jellyfin"}}},
                   "film": {}, "tolti": {}}
        visti.salva(storico)
        visti.salva(storico, self.b)
        def richiesta(metodo, percorso, **kw):
            self.assertEqual((metodo, kw["token"]), ("GET", "token-b"))
            if percorso == "/Users/Me":
                return {"Id": "utente-b"}
            if "IsPlayed=true" in percorso:
                return {"Items": [], "TotalRecordCount": 0}
            self.assertIn("IsUnplayed", percorso)
            return {"Items": [episodio("uno", False)], "TotalRecordCount": 1}
        with patch.object(streaming, "_richiesta", side_effect=richiesta):
            streaming._sincronizza_profilo_non_attivo(self.b)
        self.assertIn("1x1", visti.carica()["serie"]["animediprova"]["episodi"])
        self.assertNotIn("1x1", visti.carica(self.b)["serie"]["animediprova"]["episodi"])

    def test_account_non_corrispondente_e_cambio_profilo_non_scrivono(self):
        with patch.object(streaming, "_richiesta", return_value={"Id": "altro"}) as rete, \
                patch.object(visti, "salva") as salva:
            self.assertEqual(streaming._sincronizza_profilo_non_attivo(self.b), 0)
            rete.assert_called_once()
            salva.assert_not_called()
        def cambia(*args, **kwargs):
            streaming.profili.imposta_attivo(self.b)
            return {"Id": "utente-b"}
        with patch.object(streaming, "_richiesta", side_effect=cambia), patch.object(visti, "salva") as salva:
            with self.assertRaisesRegex(RuntimeError, "Contesto"):
                streaming._sincronizza_profilo_non_attivo(self.b)
            salva.assert_not_called()

    def test_registro_non_attivo_corrotto_restava_intatto(self):
        from pathlib import Path
        from core import percorsi_profili
        file = Path(percorsi_profili.percorso_personale("visti.json", self.b))
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(b'{"serie":')
        def richiesta(metodo, percorso, **kw):
            return {"Id": "utente-b"} if percorso == "/Users/Me" else {
                "Items": [episodio("uno", True)], "TotalRecordCount": 1}
        with patch.object(streaming, "_richiesta", side_effect=richiesta):
            with self.assertRaises(ValueError):
                streaming._sincronizza_profilo_non_attivo(self.b)
        self.assertEqual(file.read_bytes(), b'{"serie":')

    def test_dispositivi_di_altro_account_non_sono_comandabili(self):
        sessioni = [{"Id": "tv-a", "UserId": "utente-a", "SupportsRemoteControl": True},
                    {"Id": "tv-b", "UserId": "utente-b", "SupportsRemoteControl": True},
                    {"Id": "ignoto", "SupportsRemoteControl": True}]
        with patch.object(streaming, "_token", return_value="token-a"), \
                patch.object(streaming, "_id_utente", return_value="utente-a"), \
                patch.object(streaming, "id_elemento", return_value="episodio"), \
                patch.object(streaming, "_richiesta", return_value=sessioni) as rete:
            self.assertEqual([d["sessione"] for d in streaming.dispositivi_jellyfin()], ["tv-a"])
            with self.assertRaisesRegex(RuntimeError, "account"):
                streaming.riproduci_su("tv-b", "campione.mkv")
            self.assertTrue(all(c.args[0] == "GET" for c in rete.call_args_list))
            streaming.riproduci_su("tv-a", "campione.mkv")
            self.assertEqual(rete.call_args.args[0], "POST")
            self.assertIn("/Sessions/tv-a/Playing?", rete.call_args.args[1])

    def test_stesso_episodio_su_due_account_restano_due_sessioni(self):
        sessioni = [{"Id": "tv-a", "UserId": "utente-a", "NowPlayingItem": {"Id": "ep"}},
                    {"Id": "tv-b", "UserId": "utente-b", "NowPlayingItem": {"Id": "ep"}},
                    {"Id": "ignoto", "UserId": "altro", "NowPlayingItem": {"Id": "ep"}}]
        with patch.object(streaming, "token_attivo", return_value="prova"), \
                patch.object(streaming, "_richiesta", side_effect=[sessioni, sessioni[:1], None]):
            prima = streaming.fotografia_visione()
            dopo = streaming.fotografia_visione()
            self.assertEqual(prima, {("tv-a", "ep", self.a), ("tv-b", "ep", self.b), ("ignoto", "ep", None)})
            self.assertEqual(prima - dopo, {("tv-b", "ep", self.b), ("ignoto", "ep", None)})
            self.assertIsNone(streaming.fotografia_visione())

    def test_scheduler_limita_le_richieste_e_ruota_i_profili(self):
        terzo = streaming.profili.crea("Profilo C", "utente-c", "utente-c")["id"]
        with patch.object(streaming, "_sync_profili_ultimo", float("-inf")), \
                patch.object(streaming, "_sync_profili_precedente", None), \
                patch.object(streaming, "in_esecuzione", return_value=True), \
                patch.object(streaming, "_sincronizza_profilo_non_attivo", return_value=1) as sync, \
                patch.object(streaming.time, "monotonic", side_effect=[1000, 1001, 1301]):
            self.assertEqual(streaming.sincronizza_profili_non_attivi(), 1)
            self.assertEqual(streaming.sincronizza_profili_non_attivi(), 0)
            self.assertEqual(streaming.sincronizza_profili_non_attivi(), 1)
        self.assertEqual({c.args[0] for c in sync.call_args_list}, {self.b, terzo})
        self.assertEqual(streaming.profili.id_attivo(), self.a)



class ProveRegistroIndipendente(unittest.TestCase):
    def test_indipendenza_fisica_backup(self):
        from core import backup
        from unittest.mock import patch
        for dischi, atteso in [((0, 0), False), ((0, 1), True), ((0, None), None)]:
            with patch.object(backup, "_disco_fisico_windows", side_effect=dischi):
                self.assertIs(backup.indipendenza_fisica("origine", "copia"), atteso)

    def setUp(self):
        from pathlib import Path
        import tempfile
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch("core.android.cartella_dati", return_value=str(self.root / "dati")))
        self.enterContext(patch("core.backup.destinazione", return_value=str(self.root / "backup")))
        self.a = visti.profili.crea("Fixture A", "a", "a")["id"]
        self.b = visti.profili.crea("Fixture B", "b", "b")["id"]
        visti.profili.imposta_attivo(self.a)

    def test_timestamp_jellyfin_conservato(self):
        from core import catalogo
        voce = {"tipo": "film", "titolo": "Fixture timestamp", "anno": 2008,
                "data": "2026-12-22", "ultima_visione": "2026-12-22T09:00:00Z"}
        visti.unisci_jellyfin({"visti": [voce]})
        self.assertEqual(visti.carica()["film"][catalogo.chiave(voce["titolo"])]["data"],
                         voce["ultima_visione"])
        self.assertFalse(visti.ripresa_ammessa(dict(voce, ultima_visione="2026-12-22T08:00:00Z")))
        self.assertTrue(visti.ripresa_ammessa(dict(voce, ultima_visione="2026-12-22T10:00:00Z")))

    def test_ripresa_film_identita_ambigua(self):
        visti.segna_film("Film fixture", True, 2008,
                         data="2026-12-22T09:00:00Z")
        voce = {"tipo": "film", "titolo": "Film fixture",
                "ultima_visione": "2026-12-22T08:00:00Z"}
        self.assertFalse(visti.ripresa_ammessa(voce))
        self.assertFalse(visti.ripresa_ammessa(dict(voce, anno=2008)))
        self.assertTrue(visti.ripresa_ammessa(dict(voce, anno=2018)))
        self.assertTrue(visti.ripresa_ammessa(dict(voce, anno=2008,
                              ultima_visione="2026-12-22T10:00:00Z")))
        visti.segna_film("Film fixture", False, 2008)
        self.assertFalse(visti.ripresa_ammessa(voce))

    def test_ripristino_windows_simulato_storico_e_inventario(self):
        from pathlib import Path
        from core import catalogo, pulizia_visti
        locale = Path(visti._file())
        visti.segna_film("Iron Man fixture", True, 2008,
                         data="2026-12-22T09:00:00Z")
        visti.segna_film("Hulk fixture", True, 2008)
        precedente = locale.read_bytes()
        visti.segna_film("Hulk fixture", False, 2008)
        visti.segna_film("Captain fixture", True, 2011,
                         data="2026-12-22T10:00:00Z")
        atteso = visti.carica(rigorosa=True)
        copia = Path(visti._registro_indipendente(self.a))
        indipendente = copia.read_bytes()
        locale.write_bytes(precedente)
        self.assertEqual(visti.carica(rigorosa=True), atteso)
        self.assertEqual(locale.read_bytes(), indipendente)
        self.assertEqual(copia.read_bytes(), indipendente)
        visti.unisci_jellyfin({"non_visti": [
            {"tipo": "film", "titolo": "Iron Man fixture", "anno": 2008},
            {"tipo": "film", "titolo": "Captain fixture", "anno": 2011}]})
        corrente = visti.carica(rigorosa=True)
        self.assertIn(catalogo.chiave("Iron Man fixture"), corrente["film"])
        self.assertIn(catalogo.chiave("Captain fixture"), corrente["film"])
        self.assertNotIn(catalogo.chiave("Hulk fixture"), corrente["film"])
        self.assertIn(catalogo.chiave("Hulk fixture"), corrente["reset_film"])
        self.assertTrue(corrente.get("conflitto_inventario"))
        video = self.root / "Iron Man fixture.mkv"
        video.write_bytes(b"fixture")
        self.assertEqual(pulizia_visti.da_cancellare_in_automatico(str(self.root), subito=True), [])
        self.assertEqual(video.read_bytes(), b"fixture")

    def test_recupero_rollback_reset_e_isolamento(self):
        from pathlib import Path
        from core import catalogo
        locale = Path(visti._file())
        visti.segna_film("Fixture", True, 2008)
        vecchio = locale.read_bytes()
        visti.segna_film("Fixture", False, 2008)
        atteso = visti.carica()
        copia = Path(visti._registro_indipendente(self.a))
        originale = copia.read_bytes()
        altro = visti.carica(self.b)
        self.assertNotEqual(copia, Path(visti._registro_indipendente(self.b)))
        for contenuto in (vecchio, b'{"serie":', None):
            with self.subTest(contenuto=contenuto):
                if contenuto is None:
                    locale.unlink()
                else:
                    locale.write_bytes(contenuto)
                self.assertEqual(visti.carica(), atteso)
                self.assertEqual(locale.read_bytes(), originale)
                self.assertEqual(copia.read_bytes(), originale)
                self.assertEqual(visti.carica(self.b), altro)
        self.assertNotIn(catalogo.chiave("Fixture"), atteso["film"])
        self.assertIn(catalogo.chiave("Fixture"), atteso["reset_film"])

    def test_copia_indipendente_invalida_non_sovrascritta(self):
        from pathlib import Path
        import json
        atteso = visti.carica()
        locale = Path(visti._file())
        prima = locale.read_bytes()
        copia = Path(visti._registro_indipendente(self.a))
        for dati in (b'{"serie":', json.dumps(dict(atteso, film={"x": []})).encode(),
                     json.dumps(dict(atteso, revisione_storico=True)).encode(),
                     json.dumps(dict(atteso, film={"x": {"data": "manuale"}})).encode()):
            with self.subTest(dati=dati):
                copia.write_bytes(dati)
                with self.assertRaises(ValueError):
                    visti.carica()
                self.assertEqual(copia.read_bytes(), dati)
                self.assertEqual(locale.read_bytes(), prima)



    def test_scritture_obsolete_e_backup_indisponibile(self):
        from pathlib import Path
        from copy import deepcopy
        vecchio = visti.carica()
        visti.segna_film("Fixture", True, 2008)
        corrente = visti.carica()
        locale = Path(visti._file())
        copia = Path(visti._registro_indipendente(self.a))
        prima = locale.read_bytes(), copia.read_bytes()
        senza = deepcopy(corrente)
        senza.pop("revisione_storico")
        for dati in (vecchio, senza):
            with self.assertRaises(ValueError):
                visti.salva(dati)
            self.assertEqual((locale.read_bytes(), copia.read_bytes()), prima)
        with patch("core.backup.destinazione", return_value=""):
            with self.assertRaises(RuntimeError):
                visti.carica(rigorosa=True)
            with self.assertRaises(RuntimeError):
                visti.salva(corrente)
        self.assertEqual((locale.read_bytes(), copia.read_bytes()), prima)
        copia.unlink()
        with self.assertRaises(ValueError):
            visti.carica()
        self.assertFalse(copia.exists())
        self.assertEqual(locale.read_bytes(), prima[0])



    def test_pulizia_bloccata_backup_non_indipendente(self):
        from core import backup, pulizia_visti
        from ui import pagine_media
        from types import SimpleNamespace
        from unittest.mock import patch
        for esito in (False, None):
            with patch.object(backup, "indipendenza_fisica", return_value=esito), \
                 patch.object(pagine_media.impostazioni, "carica", return_value={"auto_cancella": True}), \
                 patch.object(pulizia_visti, "da_cancellare_in_automatico") as candidati:
                pagine_media._cancella_in_automatico(SimpleNamespace())
                candidati.assert_not_called()

    def test_pulizia_integrata_reset_e_cambio_profilo(self):
        from core import pulizia_visti, identificazioni, streaming, backup
        from ui import pagine_media
        from types import SimpleNamespace
        from unittest.mock import patch
        for cambio in ("reset", "profilo", "cestino"):
            visti.profili.imposta_attivo(self.a)
            visti.segna_film("Film fixture", True, 2008)
            p = self.root / (cambio + ".mkv")
            p.write_bytes(b"fixture")
            voce = {"percorso": str(p), "titolo": "Film fixture"}
            preferenze = {"auto_cancella": True, "pulizia_cestino": False}
            def candidati(*args, **kwargs):
                if cambio == "reset":
                    visti.segna_film("Film fixture", False, 2008)
                elif cambio == "profilo":
                    visti.profili.imposta_attivo(self.b)
                else:
                    preferenze["pulizia_cestino"] = True
                return [voce]
            with patch.object(backup, "indipendenza_fisica", return_value=True), \
                 patch.object(pagine_media, "cartella_media", return_value=str(self.root)), \
                 patch.object(pagine_media.impostazioni, "carica", side_effect=lambda: dict(preferenze)), \
                 patch.object(pulizia_visti, "da_cancellare_in_automatico", side_effect=candidati), \
                 patch.object(pulizia_visti, "residui_serie_finite", return_value=[]), \
                 patch.object(identificazioni, "percorsi_protetti", return_value=set()), \
                 patch.object(pulizia_visti, "stato", return_value={"tieni": []}), \
                 patch.object(pulizia_visti, "salva"), \
                 patch.object(streaming, "aggiorna_librerie") as aggiorna:
                pagine_media._cancella_in_automatico(SimpleNamespace())
                aggiorna.assert_not_called()
            self.assertEqual(p.read_bytes(), b"fixture")

    def test_audit_scritture_e_data_film(self):
        from pathlib import Path
        from copy import deepcopy
        from core import catalogo
        corrente = visti.carica()
        copia = Path(visti._registro_indipendente(self.a))
        locale = Path(visti._file())
        prima = locale.read_bytes(), copia.read_bytes()
        senza = deepcopy(corrente)
        senza.pop("revisione_storico")
        with self.assertRaises(ValueError):
            visti.salva(senza)
        alterato = deepcopy(corrente)
        alterato["film"]["x"] = {"nome": "X", "data": None}
        with self.assertRaises(ValueError):
            visti.salva(alterato)
        with self.assertRaises(ValueError):
            visti.copia_storico_indipendente(alterato)
        self.assertEqual((locale.read_bytes(), copia.read_bytes()), prima)
        self.assertEqual(visti.copia_storico_indipendente(corrente), str(copia))
        visti.unisci_jellyfin({"visti": [{"tipo": "film", "titolo": "Fixture",
                                         "anno": 2008, "data": None}]})
        self.assertEqual(visti.carica()["film"][catalogo.chiave("Fixture")]["data"], "jellyfin")
        with self.assertRaises(ValueError):
            visti.copia_storico_indipendente(corrente)



    def test_migrazione_legacy_e_conflitto_pari_revisione(self):
        import json
        from pathlib import Path
        from core import catalogo
        locale = Path(visti._file())
        locale.parent.mkdir(parents=True, exist_ok=True)
        k = catalogo.chiave("Fixture")
        legacy = {"serie": {}, "film": {k: {"nome": "Fixture", "anno": 2008,
                                             "data": "manuale"}}, "tolti": {}}
        locale.write_text(json.dumps(legacy), encoding="utf-8")
        copia = Path(visti._registro_indipendente(self.a))
        self.assertFalse(copia.exists())
        corrente = visti.carica()
        self.assertEqual(corrente, dict(legacy, revisione_storico=1))
        prima = copia.read_bytes()
        divergente = dict(corrente, film={})
        locale.write_text(json.dumps(divergente), encoding="utf-8")
        locale_prima = locale.read_bytes()
        with self.assertRaises(ValueError):
            visti.carica(rigorosa=True)
        self.assertEqual(copia.read_bytes(), prima)
        self.assertEqual(locale.read_bytes(), locale_prima)



    def test_inventario_negativo_ripristinato_conserva_storico(self):
        from core import catalogo, pulizia_visti
        visti.segna_film("Fixture", True, 2008, data="2026-12-22")
        visti.segna("Serie fixture", 1, 1, data="2026-12-22")
        negativo = {"non_visti": [{"tipo": "film", "titolo": "Fixture", "anno": 2008},
                                  {"tipo": "episodio", "serie": "Serie fixture",
                                   "stagione": 1, "episodio": 1}]}
        visti.unisci_jellyfin(negativo)
        d = visti.carica()
        self.assertIn(catalogo.chiave("Fixture"), d["film"])
        self.assertIn((1, 1), visti.episodi_visti(d, "Serie fixture"))
        self.assertTrue(d["conflitto_inventario"])
        self.assertEqual(pulizia_visti.da_cancellare_in_automatico(str(self.root), subito=True), [])
        visti.segna_film("Fixture", False, 2008)
        self.assertNotIn(catalogo.chiave("Fixture"), visti.carica()["film"])



    def test_riprese_obsolete_e_conferma_conflitto(self):
        visti.segna_film("Fixture", True, 2008, data="2026-12-22T09:00:00Z")
        voce = {"tipo": "film", "titolo": "Fixture", "anno": 2008,
                "posizione_s": 900, "ultima_visione": "2026-12-22T08:00:00Z"}
        self.assertEqual(visti.voci_continua({"continua": [voce]}), [])
        nuova = dict(voce, ultima_visione="2026-12-22T10:00:00Z")
        self.assertEqual(visti.voci_continua({"continua": [nuova]}), [nuova])
        visti.unisci_jellyfin({"non_visti": [voce]})
        self.assertTrue(visti.carica()["conflitto_inventario"])
        with self.assertRaises(ValueError):
            visti.risolvi_conflitto_inventario()
        self.assertTrue(visti.carica()["conflitto_inventario"])
        self.assertTrue(visti.risolvi_conflitto_inventario(conferma=True))
        self.assertFalse(visti.carica().get("conflitto_inventario"))
        self.assertFalse(visti.risolvi_conflitto_inventario(conferma=True))
        visti.unisci_jellyfin({"non_visti": [voce]})
        self.assertTrue(visti.carica()["conflitto_inventario"])



    def test_ripresa_episodio_e_conferma_obsoleta(self):
        visti.segna("Serie fixture", 1, 1, data="2026-12-22T09:00:00Z")
        voce = {"tipo": "episodio", "serie": "Serie fixture", "stagione": 1,
                "episodio": 1, "posizione_s": 900, "ultima_visione": "2026-12-22T08:00:00Z"}
        self.assertFalse(visti.ripresa_ammessa(voce))
        self.assertTrue(visti.ripresa_ammessa(dict(voce, ultima_visione="2026-12-22T10:00:00Z")))
        visti.unisci_jellyfin({"non_visti": [voce]})
        d = visti.carica()
        contesto = visti.profili.contesto_attivo()
        visti.segna_film("Altro", True, 2008)
        with self.assertRaises(ValueError):
            visti.risolvi_conflitto_inventario(conferma=True,
                                              revisione=d["revisione_storico"], contesto=contesto)
        self.assertTrue(visti.carica()["conflitto_inventario"])
        visti.profili.imposta_attivo(self.b)
        with self.assertRaises(ValueError):
            visti.risolvi_conflitto_inventario(conferma=True, contesto=contesto)


    NEGATIVO = [{"tipo": "film", "titolo": "Fixture", "anno": 2008, "percorso": "F:/Film/Fixture.mkv"},
                {"tipo": "episodio", "serie": "Serie fixture", "stagione": 1, "episodio": 2}]

    def _in_conflitto(self):
        visti.segna_film("Fixture", True, 2008, data="2026-12-22T09:00:00Z")
        visti.segna("Serie fixture", 1, 1, data="2026-12-22T09:00:00Z")
        visti.segna("Serie fixture", 1, 2, data="2026-12-22T09:00:00Z")
        visti.unisci_jellyfin({"visti": [], "non_visti": self.NEGATIVO})
        d = visti.carica()
        self.assertEqual([visti.nome_voce(v) for v in d["conflitti_inventario"]], ["Fixture (2008)", "Serie fixture S01E02"])
        return d, {"revisione": d["revisione_storico"], "contesto": visti.profili.contesto_attivo()}

    def test_f25_04_scelta_storico_resta_visto_e_non_torna_in_dubbio(self):
        from core import catalogo
        prima, dati = self._in_conflitto()
        voci = visti.decidi_conflitto("storico", **dati)
        self.assertEqual(len(voci), 2)
        d = visti.carica()
        self.assertEqual((d["film"], d["serie"]), (prima["film"], prima["serie"]))
        # Jellyfin aggiornato: la lettura successiva concorda e non riapre il conflitto.
        ora = "2026-12-22T12:00:00Z"
        visti.unisci_jellyfin({"visti": [dict(v, ultima_visione=ora) for v in self.NEGATIVO], "non_visti": []})
        d = visti.carica()
        self.assertFalse(d.get("conflitto_inventario"))
        self.assertIn(catalogo.chiave("Fixture"), d["film"])
        # Se invece Jellyfin non ha ricevuto niente, la cancellazione torna sospesa.
        visti.unisci_jellyfin({"visti": [], "non_visti": self.NEGATIVO})
        self.assertTrue(visti.carica()["conflitto_inventario"])

    def test_f25_04_scelta_jellyfin_toglie_solo_quelli_e_resta_deciso(self):
        from core import catalogo
        _, dati = self._in_conflitto()
        visti.decidi_conflitto("jellyfin", **dati)
        for _ in range(2):
            d = visti.carica()
            self.assertNotIn(catalogo.chiave("Fixture"), d["film"])
            self.assertEqual(visti.episodi_visti(d, "Serie fixture"), {(1, 1)})
            self.assertFalse(d.get("conflitto_inventario") or d.get("conflitti_inventario"))
            visti.unisci_jellyfin({"visti": [], "non_visti": self.NEGATIVO})   # same inventory again: already settled
        # Una conferma vecchia non li fa ricomparire, una visione nuova sì.
        futuro = "2099-01-01T00:00:00Z"
        for quando, atteso in (("2026-12-22T09:00:00Z", False), (futuro, True)):
            visti.unisci_jellyfin({"visti": [dict(v, ultima_visione=quando) for v in self.NEGATIVO]})
            d = visti.carica()
            self.assertEqual((catalogo.chiave("Fixture") in d["film"], (1, 2) in visti.episodi_visti(d, "Serie fixture")), (atteso, atteso))

    def test_f25_04_scelta_rifiutata_se_qualcosa_e_cambiato(self):
        prima, dati = self._in_conflitto()
        for scelta, modifica in (("altro", {}), ("storico", {"revisione": dati["revisione"] - 1}), ("jellyfin", {"contesto": ("x", 1)})):
            with self.subTest(scelta=scelta), self.assertRaises(ValueError):
                visti.decidi_conflitto(scelta, **dict(dati, **modifica))
            self.assertEqual(visti.carica(), prima)
        visti.profili.imposta_attivo(self.b)
        with self.assertRaises(ValueError):
            visti.decidi_conflitto("jellyfin", **dati)
        visti.profili.imposta_attivo(self.a)
        self.assertEqual(visti.carica()["film"], prima["film"])

    def test_f25_01_riguardare_non_e_un_conflitto_e_non_si_cancella(self):
        from core import pulizia_visti
        for n in (1, 2, 3):
            visti.segna("Serie fixture", 1, n, data="2026-12-20T09:00:00Z")
        visti.segna_film("Fixture", True, 2008, data="2026-12-20")
        libreria = self.root / "libreria"
        libreria.mkdir()
        file = {n: libreria / f"{n}.mkv" for n in (1, 2, 3, "film")}
        for p in file.values():
            p.write_bytes(b"x")
        self.enterContext(patch.object(pulizia_visti.media, "libreria", return_value=(
            {"Serie fixture": {1: {n: str(file[n]) for n in (1, 2, 3)}}}, [("Fixture", 2008, str(file["film"]))])))
        cancellabili = lambda: {v["percorso"].rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
                                for v in pulizia_visti.da_cancellare_in_automatico(str(libreria), subito=True)}
        self.assertEqual(cancellabili(), {"1.mkv", "2.mkv", "3.mkv", "film.mkv"})
        ripresi = [{"tipo": "episodio", "serie": "Serie fixture", "stagione": 1, "episodio": 1, "ultima_visione": "2026-12-22T20:00:00Z"},
                   {"tipo": "film", "titolo": "Fixture", "anno": 2008, "ultima_visione": "2026-12-22T20:00:00Z"}]
        visti.unisci_jellyfin({"visti": [], "non_visti": ripresi})
        d = visti.carica()
        self.assertFalse(d.get("conflitto_inventario"))
        self.assertEqual(visti.episodi_visti(d, "Serie fixture"), {(1, 1), (1, 2), (1, 3)})
        self.assertEqual(cancellabili(), {"2.mkv", "3.mkv"})
        self.assertNotIn(str(file["film"]), {v["percorso"] for v in pulizia_visti.candidati(str(libreria))})
        revisione = d["revisione_storico"]
        visti.unisci_jellyfin({"visti": [], "non_visti": ripresi})
        visti.unisci_jellyfin({"visti": [], "non_visti": None})
        self.assertEqual(visti.carica()["revisione_storico"], revisione)   # nothing new, nothing written
        visti.unisci_jellyfin({"visti": [dict(ripresi[0], ultima_visione="2026-12-22T21:00:00Z")], "non_visti": None})
        self.assertEqual(cancellabili(), {"1.mkv", "2.mkv", "3.mkv"})   # finished again; the film is still open

    def test_f25_04_senza_copia_indipendente_un_ripristino_non_toglie_i_visti(self):
        from copy import deepcopy
        storico = {"serie": {}, "film": {"fixture": {"nome": "Fixture", "anno": 2008, "data": "2026-12-22T09:00:00Z"}}, "tolti": {}}
        for visione, resta in (("2026-12-21T08:00:00Z", True), (None, False)):
            with patch.object(visti, "carica", return_value=deepcopy(storico)) as carica, patch.object(visti, "salva"):
                visti.unisci_jellyfin({"visti": [], "non_visti": [{"tipo": "film", "titolo": "Fixture", "anno": 2008, "ultima_visione": visione}]})
                self.assertEqual("fixture" in carica.return_value["film"], resta)

    def test_scelta_web_segna_in_jellyfin_solo_lo_storico(self):
        from core.ui_web_pagine import Pagine
        pagina = object.__new__(Pagine)
        for scelta, chiamate in (("storico", 1), ("jellyfin", 0)):
            _, dati = self._in_conflitto()
            richiesta = {"azione": "verifica_storico", "conferma": True, "revisione": dati["revisione"],
                         "contesto": list(dati["contesto"]), "scelta": scelta}
            with patch.object(visti, "rifletti") as rifletti:
                self.assertFalse(pagina.fai(dict(richiesta, _remoto=True))["ok"])
                self.assertFalse(pagina.fai(dict(richiesta, scelta="altro"))["ok"])
                self.assertTrue(pagina.fai(richiesta)["ok"])
                self.assertEqual(rifletti.call_count, chiamate)
            self.assertFalse(visti.carica().get("conflitto_inventario"))

    def test_autorizzazione_web_verifica_storico(self):
        from core.ui_web_pagine import Pagine
        pagina = object.__new__(Pagine)
        visti.segna("Serie fixture", 1, 1, data="2026-12-22T09:00:00Z")
        visti.unisci_jellyfin({"non_visti": [{"tipo": "episodio", "serie": "Serie fixture",
                                             "stagione": 1, "episodio": 1}]})
        d = visti.carica()
        self.assertTrue(d["conflitto_inventario"])
        richiesta = {"azione": "verifica_storico", "conferma": True,
                     "revisione": d["revisione_storico"],
                     "contesto": list(visti.profili.contesto_attivo())}
        for modifica in ({"_remoto": True}, {"conferma": False}, {"conferma": 1},
                         {"revisione": -1}, {"revisione": True}, {"contesto": []}):
            self.assertFalse(pagina.fai(dict(richiesta, **modifica))["ok"])
            self.assertEqual(visti.carica(), d)
        self.assertTrue(pagina.fai(richiesta)["ok"])
        self.assertFalse(visti.carica().get("conflitto_inventario", False))
        self.assertFalse(pagina.fai(richiesta)["ok"])


if __name__ == "__main__":
    unittest.main()
