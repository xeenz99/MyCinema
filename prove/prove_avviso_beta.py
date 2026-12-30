"""Avvisi beta con impostazioni fittizie e rete simulata."""

import io
import json
import unittest
from unittest.mock import patch

from core import notifiche_tel


class ProveAvvisoBeta(unittest.TestCase):
    def setUp(self):
        self.dati = {"ntfy_attivo": True, "ntfy_argomento": "canale-di-prova"}
        lettura = patch.object(notifiche_tel.impostazioni, "carica", return_value=self.dati)
        self.leggi = lettura.start()
        self.addCleanup(lettura.stop)
        scrittura = patch.object(notifiche_tel.impostazioni, "imposta", side_effect=AssertionError)
        self.scrivi = scrittura.start()
        self.addCleanup(scrittura.stop)
        rete = patch.object(notifiche_tel.rete_sicura, "apri_api")
        self.rete = rete.start()
        self.addCleanup(rete.stop)
        self.rete.return_value.__enter__.return_value.status = 200

    def avvisa(self, testo="Prova del player", da_provare=True):
        return notifiche_tel.avvisa_beta("1.8.0-beta.99", testo, da_provare=da_provare)

    def test_sintesi_e_link_con_priorita_alta(self):
        self.assertIn("accettata", self.avvisa("Prova del\nplayer"))
        self.rete.assert_called_once()
        self.assertEqual(self.rete.call_args.args[1:], ({"ntfy.sh"}, 15))
        self.assertEqual(self.rete.call_args.kwargs, {"consenti_redirect": False})
        richiesta = self.rete.call_args.args[0]
        messaggio = json.loads(richiesta.data)
        link = "https://github.com/xeenz99/CineFresh/releases/tag/v1.8.0-beta.99"
        self.assertEqual(messaggio["topic"], "canale-di-prova")
        self.assertEqual(messaggio["title"], "Nuova beta CineFresh 1.8.0-beta.99")
        self.assertEqual(messaggio["priority"], 4)
        self.assertEqual(messaggio["message"], "Prova del player\n" + link)
        self.assertEqual(messaggio["click"], link)

    def test_interna_e_testi_non_ammessi(self):
        self.avvisa(da_provare=False)
        for testo in ("PIN", "password", "chiave", "https://esempio.invalid"):
            self.avvisa(testo)
        self.leggi.assert_not_called()
        self.rete.assert_not_called()

    def test_nessuna_creazione_del_canale(self):
        self.dati.clear()
        self.assertIn("non configurato", self.avvisa())
        self.dati["ntfy_argomento"] = "canale-di-prova"
        self.assertIn("disattivate", self.avvisa())
        self.scrivi.assert_not_called()
        self.rete.assert_not_called()

    def test_errore_di_rete_senza_dettagli_privati(self):
        self.rete.side_effect = OSError("dettagli privati")
        self.assertEqual(self.avvisa(), "Invio ntfy non riuscito.")

    def test_priorita_ordinaria_invariata(self):
        notifiche_tel.invia("Prova", "Messaggio", attendi=True)
        self.assertEqual(json.loads(self.rete.call_args.args[0].data)["priority"], 3)

    def test_tutte_le_operazioni_vietano_redirect(self):
        with patch.object(notifiche_tel, "_avvia", side_effect=lambda fn, *_: fn()):
            self.assertTrue(notifiche_tel.invia_con_pulsanti("Prova", "Test", [("OK", "ok")]))
        self.rete.return_value.__enter__.return_value.read.return_value = b""
        self.assertEqual(notifiche_tel.risposte(), [])
        self.assertEqual(self.rete.call_count, 2)
        for chiamata in self.rete.call_args_list:
            self.assertEqual(chiamata.args[1:], ({"ntfy.sh"}, 15))
            self.assertEqual(chiamata.kwargs, {"consenti_redirect": False})

    def test_redirect_stesso_host_e_esterno_negati(self):
        from core import rete_sicura
        import urllib.request
        req = urllib.request.Request("https://ntfy.sh/canale-di-prova/json")
        for destinazione in ("https://ntfy.sh/altro", "https://example.invalid/"):
            with self.subTest(destinazione=destinazione):
                corpo = io.BytesIO()
                handler = rete_sicura._RedirectAPI("ntfy.sh", False)
                with self.assertRaises(rete_sicura.DestinazioneNonConsentita):
                    handler.redirect_request(req, corpo, 302, "Found", {}, destinazione)
                self.assertTrue(corpo.closed)

    def test_risposta_rifiutata_non_avanza_cursore(self):
        self.rete.side_effect = notifiche_tel.rete_sicura.DestinazioneNonConsentita()
        with self.assertRaises(notifiche_tel.rete_sicura.DestinazioneNonConsentita):
            notifiche_tel.risposte()
        self.scrivi.assert_not_called()


if __name__ == "__main__":
    unittest.main()
