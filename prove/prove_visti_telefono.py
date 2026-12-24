"""«✓ L'ho visto»: le risposte alle notifiche mandate dalle versioni di prima contano ancora."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import impostazioni, notifiche_tel, streaming, visti, visti_telefono  # noqa: E402


class ProveVistiTelefono(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._env = patch.dict(os.environ, {"LOCALAPPDATA": self.tmp.name})
        self._env.start()
        impostazioni._cache.update({"firma": None, "dati": None})

    def tearDown(self):
        self._env.stop()
        self.tmp.cleanup()

    def test_andata_e_ritorno(self):
        # A notification sent by an earlier version, answered now.
        visti_telefono._salva_attesa({"ab12": {"tipo": "episodio", "serie": "Dark", "stagione": 1, "episodio": 3, "percorso": "x"}})
        risposta = "visto:ab12"
        with patch.object(notifiche_tel, "risposte", return_value=[risposta]), \
             patch.object(streaming, "id_elemento", return_value=None):
            self.assertEqual(visti_telefono.gestisci_risposte(), ["Dark S01E03"])
        self.assertIn((1, 3), visti.episodi_visti(visti.carica(), "Dark"))
        with patch.object(notifiche_tel, "risposte", return_value=[risposta]):
            self.assertEqual(visti_telefono.gestisci_risposte(), [])   # la stessa risposta conta una volta
        self.assertNotIn("tel_da_confermare", impostazioni.carica())   # non torna nelle impostazioni


if __name__ == "__main__":
    unittest.main()
