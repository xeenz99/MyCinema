"""Prove di migrazione DeviceDesk con cartelle temporanee."""
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from core import migrazione


class ProveMigrazione(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = self.temp.name
        self.vecchia = os.path.join(self.base, "DeviceDesk")
        self.nuova = os.path.join(self.base, "MyCinema")
        os.makedirs(self.vecchia)
        self.env = patch.dict(os.environ, {"LOCALAPPDATA": self.base})
        self.env.start()
        self.addCleanup(self.env.stop)

    def _json(self, cartella, nome, dati):
        with open(os.path.join(cartella, nome), "w", encoding="utf-8") as f:
            json.dump(dati, f)

    def test_migrazione_copia_file_e_preserva_preferenze_nuove(self):
        self._json(self.vecchia, "visti.json", {"film": ["A"]})
        self._json(self.vecchia, "impostazioni.json", {"tema": "Chiaro", "modo": "legacy"})
        os.makedirs(self.nuova)
        self._json(self.nuova, "impostazioni.json", {"tema": "Scuro"})
        copiati = migrazione.da_devicedesk()
        self.assertIn("visti.json", copiati)
        with open(os.path.join(self.nuova, "visti.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"film": ["A"]})
        with open(os.path.join(self.nuova, "impostazioni.json"), encoding="utf-8") as f:
            impostazioni = json.load(f)
        self.assertEqual(impostazioni["tema"], "Scuro")
        self.assertNotIn("modo", impostazioni)
        self.assertTrue(os.path.isfile(os.path.join(self.nuova, "migrato_da_devicedesk.json")))

    def test_json_impostazioni_vecchie_corrotto_non_blocca_copia(self):
        with open(os.path.join(self.vecchia, "impostazioni.json"), "w", encoding="utf-8") as f:
            f.write("{ non-json")
        self._json(self.vecchia, "visti.json", {"film": ["B"]})
        self.assertIn("visti.json", migrazione.da_devicedesk())

    def test_json_impostazioni_destinazione_corrotto_non_blocca_copia(self):
        os.makedirs(self.nuova)
        with open(os.path.join(self.nuova, "impostazioni.json"), "w", encoding="utf-8") as f:
            f.write("{ rotto")
        self._json(self.vecchia, "impostazioni.json", {"tema": "Chiaro"})
        self.assertIn("impostazioni.json", migrazione.da_devicedesk())

    def test_cartella_dati_senza_permessi_simulata(self):
        with patch.object(migrazione.os, "makedirs", side_effect=PermissionError("accesso negato")):
            with self.assertRaises(PermissionError):
                migrazione.da_devicedesk()

    def test_interruzione_a_meta_deve_poter_riprendere_al_secondo_avvio(self):
        # Il requisito è che un'interruzione non scriva il marcatore di completamento.
        self._json(self.vecchia, "correzioni_nomi.json", {"A": "B"})
        self._json(self.vecchia, "da_vedere.json", ["C"])
        originale = migrazione.shutil.copy2
        chiamate = {"n": 0}

        def interrompi_una_volta(src, dst):
            chiamate["n"] += 1
            if chiamate["n"] == 2:
                raise OSError("interruzione simulata")
            return originale(src, dst)

        with patch.object(migrazione.shutil, "copy2", side_effect=interrompi_una_volta):
            migrazione.da_devicedesk()
        segno = os.path.join(self.nuova, "migrato_da_devicedesk.json")
        self.assertFalse(os.path.exists(segno), "una migrazione incompleta non deve risultare completata")
        copiati = migrazione.da_devicedesk()
        self.assertIn("da_vedere.json", copiati)

    def test_copia_interrotta_a_meta_file_non_lascia_un_file_incompleto(self):
        # un file mezzo copiato non deve essere scambiato per già copiato al secondo avvio
        self._json(self.vecchia, "da_vedere.json", ["X", "Y"])

        def copia_a_meta(src, dst):
            with open(dst, "w", encoding="utf-8") as f:
                f.write('["X"')
            raise OSError("disco staccato")

        with patch.object(migrazione.shutil, "copy2", side_effect=copia_a_meta):
            migrazione.da_devicedesk()
        self.assertFalse(os.path.exists(os.path.join(self.nuova, "da_vedere.json")))
        self.assertIn("da_vedere.json", migrazione.da_devicedesk())
        with open(os.path.join(self.nuova, "da_vedere.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f), ["X", "Y"])
        self.assertTrue(os.path.isfile(os.path.join(self.nuova, "migrato_da_devicedesk.json")))


if __name__ == "__main__":
    unittest.main()
