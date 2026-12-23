"""The local services must exercise the application's real request code, and fail loudly."""
import os
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import catalogo, media, notifiche_tel  # noqa: E402
from prove.servizi_simulati import Servizi  # noqa: E402


class ProveServiziSimulati(unittest.TestCase):
    def setUp(self):
        cartella = tempfile.TemporaryDirectory()
        self.addCleanup(cartella.cleanup)
        ambiente = patch.dict(os.environ, {"LOCALAPPDATA": cartella.name})
        ambiente.start()
        self.addCleanup(ambiente.stop)

    def test_tvmaze_percorsi_reali_e_serie_inesistente(self):
        with Servizi() as s:
            self.assertEqual(catalogo.nome_ufficiale("The Last of Us"), "The Last of Us")
            self.assertEqual(catalogo.nome_ufficiale("Nome Inventato"), "")
            scheda = media._scheda_tvmaze("The Last of Us", {})
            self.assertEqual(len([e for e in scheda["_embedded"]["episodes"] if e["season"] == 1]), 9)
            self.assertIsNone(media._scheda_tvmaze("Nome Inventato", {}))
            self.assertEqual(s.sconosciute, [])

    def test_ntfy_consegna_una_volta_e_guasto(self):
        dati = {"ntfy_argomento": "prova", "ntfy_attivo": True}
        with Servizi() as s, patch.object(notifiche_tel.impostazioni, "carica", side_effect=lambda: dict(dati)), \
                patch.object(notifiche_tel.impostazioni, "imposta", side_effect=dati.__setitem__):
            self.assertTrue(notifiche_tel.invia("Titolo", "Testo", attendi=True))
            self.assertEqual([m["message"] for m in s.messaggi["prova"]], ["Testo"])
            richiesta = urllib.request.Request(f"{notifiche_tel.SERVER}/prova-r", data=b"visto:1", method="POST")
            self.assertEqual(urllib.request.urlopen(richiesta, timeout=5).status, 200)
            self.assertEqual(notifiche_tel.risposte(), ["visto:1"])
            self.assertEqual(notifiche_tel.risposte(), [])
            s.guasto = 503
            with self.assertRaises(urllib.error.HTTPError):
                notifiche_tel.invia("Titolo", "Testo", attendi=True)

    def test_percorso_sconosciuto_resta_locale_e_ripristina_urlopen(self):
        prima = urllib.request.urlopen
        with Servizi() as s:
            with self.assertRaises(urllib.error.HTTPError):
                urllib.request.urlopen("https://api.tvmaze.com/nuovo", timeout=5)
            self.assertEqual(s.sconosciute, [("tvmaze", "GET", "/nuovo")])
        self.assertIs(urllib.request.urlopen, prima)


if __name__ == "__main__":
    unittest.main()
