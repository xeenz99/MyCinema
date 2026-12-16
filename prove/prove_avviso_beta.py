"""Avvisi beta con impostazioni fittizie e rete simulata."""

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
        rete = patch.object(notifiche_tel.urllib.request, "urlopen")
        self.rete = rete.start()
        self.addCleanup(rete.stop)
        self.rete.return_value.__enter__.return_value.status = 200

    def avvisa(self, testo="Prova del player", da_provare=True):
        return notifiche_tel.avvisa_beta("1.8.0-beta.99", testo, da_provare=da_provare)

    def test_sintesi_e_link_con_priorita_alta(self):
        self.assertIn("accettata", self.avvisa("Prova del\nplayer"))
        self.rete.assert_called_once()
        richiesta = self.rete.call_args.args[0]
        messaggio = json.loads(richiesta.data)
        link = "https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.99"
        self.assertEqual(messaggio["topic"], "canale-di-prova")
        self.assertEqual(messaggio["title"], "Nuova beta MyCinema 1.8.0-beta.99")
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


if __name__ == "__main__":
    unittest.main()
