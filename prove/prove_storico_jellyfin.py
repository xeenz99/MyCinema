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
        self.enterContext(patch.object(streaming, "token_attivo", return_value="token-di-prova"))
        self.enterContext(patch.object(streaming, "in_esecuzione", return_value=True))
        self.enterContext(patch.object(streaming, "_id_utente", return_value="utente-di-prova"))
        self.enterContext(patch.object(streaming, "_ripristina_progressi_rinomina", return_value=set()))
        self.enterContext(patch.object(streaming.profili, "id_attivo", return_value="profilo-di-prova"))
        self.enterContext(patch.object(identificazioni, "indice_gruppi_serie", return_value={}))
        self.enterContext(patch.object(streaming, "_elementi", return_value=[]))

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

    def test_fallback_alla_seconda_api_per_una_lista_parziale(self):
        parziale = {"Items": [], "TotalRecordCount": 2}
        valida = {"Items": [episodio("copia", True)], "TotalRecordCount": 1}
        with patch.object(streaming, "_richiesta", side_effect=[parziale, valida]) as richiesta:
            self.assertEqual(len(streaming._stati_visione("uid-a", "test", "", visto=True)), 1)
        self.assertIn("EnableTotalRecordCount=true", richiesta.call_args.args[1])


if __name__ == "__main__":
    unittest.main()
