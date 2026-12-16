"""«✓ L'ho visto» dal telefono: la richiesta salvata da chiedi() deve essere trovata da gestisci_risposte()."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import impostazioni, lingua, notifiche_tel, streaming, visti, visti_telefono  # noqa: E402


class ProveVistiTelefono(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._env = patch.dict(os.environ, {"LOCALAPPDATA": self.tmp.name})
        self._env.start()
        impostazioni._cache.update({"firma": None, "dati": None})

    def tearDown(self):
        self._env.stop()
        self.tmp.cleanup()

    def test_notifica_in_inglese(self):
        inviate = []
        with patch.object(lingua, "lingua_attiva", return_value="en"), \
             patch.object(notifiche_tel, "attive", return_value=True), \
             patch.object(notifiche_tel, "invia_con_pulsanti", side_effect=lambda *a, **k: inviate.append(a) or True):
            visti_telefono.chiedi([("Serie TV/Dark/Stagione 01/Dark - S01E03 - T.mkv", r"C:\\x\\d.mkv")])
        self.assertEqual(inviate[0][0], "Ready on your phone 📲")
        self.assertIn("When you finish it", inviate[0][1])
        self.assertEqual(inviate[0][2][0][0], "✓ Watched")

    def test_andata_e_ritorno(self):
        inviate = []
        with patch.object(notifiche_tel, "attive", return_value=True), \
             patch.object(notifiche_tel, "invia_con_pulsanti", side_effect=lambda *a, **k: inviate.append(a) or True):
            n = visti_telefono.chiedi([("Serie TV/Dark/Stagione 01/Dark - S01E03 - T.mkv", r"C:\x\d.mkv")])
        self.assertEqual(n, 1)
        risposta = inviate[0][2][0][1]                     # «visto:<token>» del pulsante
        with patch.object(notifiche_tel, "risposte", return_value=[risposta]), \
             patch.object(streaming, "id_elemento", return_value=None):
            self.assertEqual(visti_telefono.gestisci_risposte(), ["Dark S01E03"])
        self.assertIn((1, 3), visti.episodi_visti(visti.carica(), "Dark"))
        with patch.object(notifiche_tel, "risposte", return_value=[risposta]):
            self.assertEqual(visti_telefono.gestisci_risposte(), [])   # la stessa risposta conta una volta
        self.assertNotIn("tel_da_confermare", impostazioni.carica())   # non torna nelle impostazioni


if __name__ == "__main__":
    unittest.main()
