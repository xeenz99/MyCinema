"""Migrazione da DeviceDesk esclusivamente in cartelle temporanee."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import migrazione


class ProveMigrazione(unittest.TestCase):
    def setUp(self):
        temporanea = tempfile.TemporaryDirectory()
        self.addCleanup(temporanea.cleanup)
        base = Path(temporanea.name)
        radice = patch.object(migrazione, "_base", return_value=str(base))
        radice.start()
        self.addCleanup(radice.stop)
        self.vecchia = base / "DeviceDesk"
        self.nuova = base / "MyCinema"
        self.vecchia.mkdir()
        self.nuova.mkdir()
        self.segno = self.nuova / "migrato_da_devicedesk.json"

    def test_interruzione_durante_copia_e_ripresa(self):
        def interrompi(origine, destinazione):
            Path(destinazione).write_bytes(b"parziale")
            raise OSError("Disco pieno")

        sorgente = self.vecchia / "visti.json"
        sorgente.write_bytes(b"{}")
        with patch.object(migrazione.shutil, "copy2", side_effect=interrompi), self.assertLogs(level="WARNING"):
            self.assertEqual(migrazione.da_devicedesk(), [])
        self.assertFalse(self.segno.exists())
        self.assertFalse((self.nuova / sorgente.name).exists())
        self.assertEqual(migrazione.da_devicedesk(), ["visti.json"])
        self.assertEqual((self.nuova / sorgente.name).read_bytes(), sorgente.read_bytes())
        self.assertTrue(self.segno.exists())
        self.assertEqual(migrazione.da_devicedesk(), [])

    def test_cartella_interrotta_non_blocca_la_ripresa(self):
        def interrompi(origine, destinazione):
            Path(destinazione).mkdir()
            raise PermissionError()

        (self.vecchia / "locandine").mkdir()
        (self.vecchia / "sync_demo.json").write_bytes(b"[]")
        with patch.object(migrazione.shutil, "copytree", side_effect=interrompi), self.assertLogs(level="WARNING"):
            self.assertEqual(migrazione.da_devicedesk(), ["sync_demo.json"])
        self.assertFalse(self.segno.exists())
        self.assertFalse((self.nuova / "locandine").exists())
        (self.nuova / "sync_demo.json").write_bytes(b"[1]")
        self.assertEqual(migrazione.da_devicedesk(), ["locandine/"])
        self.assertEqual((self.nuova / "sync_demo.json").read_bytes(), b"[1]")

    def test_json_illeggibile_preservato_e_precedenza_ai_dati_correnti(self):
        (self.vecchia / "impostazioni.json").write_bytes(b'{"tema":"Scuro","modo":1,"sfondo":true}')
        attuale = self.nuova / "impostazioni.json"
        for contenuto in (b"{", b"[]"):
            attuale.write_bytes(contenuto)
            with self.assertLogs(level="WARNING"):
                migrazione.da_devicedesk()
            self.assertEqual(attuale.read_bytes(), contenuto)
            self.assertFalse(self.segno.exists())
        attuale.write_bytes(b'{"tema":"Chiaro"}')
        self.assertEqual(migrazione.da_devicedesk(), ["impostazioni.json"])
        self.assertEqual(json.loads(attuale.read_text()), {"tema": "Chiaro", "sfondo": True})

    def test_errore_scrittura_del_segno_non_blocca_avvio(self):
        with patch.object(migrazione.impostazioni, "_scrivi_atomico", side_effect=OSError()), \
                self.assertLogs(level="WARNING"):
            migrazione.da_devicedesk()
        self.assertFalse(self.segno.exists())
        migrazione.da_devicedesk()
        self.assertTrue(self.segno.exists())


if __name__ == "__main__":
    unittest.main()
