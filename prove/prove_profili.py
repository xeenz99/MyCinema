"""Prove del registro profili e della separazione dalle credenziali."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import profili


class ProveProfili(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.patch = patch("core.android.cartella_dati", return_value=self.temp.name)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.temp.cleanup()

    def test_primo_avvio_espone_un_profilo_legacy_senza_scrivere_file(self):
        dati = profili.carica()
        self.assertEqual(dati["attivo"], "principale")
        self.assertEqual(len(dati["profili"]), 1)
        self.assertFalse(Path(self.temp.name, "profili.json").exists())

    def test_crea_e_seleziona_due_account_jellyfin_distinti(self):
        primo = profili.crea("Profilo A", "jf-id-a", "utente-a")
        secondo = profili.crea("Profilo B", "jf-id-b", "utente-b")
        profili.imposta_attivo(primo["id"])
        self.assertEqual(profili.attivo()["jellyfin_id"], "jf-id-a")
        profili.imposta_attivo(secondo["id"])
        self.assertEqual(profili.attivo()["jellyfin_utente"], "utente-b")
        testo = Path(self.temp.name, "profili.json").read_text(encoding="utf-8")
        self.assertNotIn("password", testo.lower())
        self.assertNotIn("token", testo.lower())

    def test_file_personali_separati_e_legacy_invariato(self):
        from core import da_vedere, visti
        principale_visti = visti._file()
        principale_lista = da_vedere._file()
        profilo_a = profili.crea("Profilo A", "jf-id-a", "utente-a")
        profilo_b = profili.crea("Profilo B", "jf-id-b", "utente-b")
        profili.imposta_attivo(profilo_a["id"])
        a_visti, a_lista = visti._file(), da_vedere._file()
        profili.imposta_attivo(profilo_b["id"])
        b_visti, b_lista = visti._file(), da_vedere._file()
        self.assertEqual(os.path.normcase(os.path.abspath(principale_visti)), os.path.normcase(os.path.abspath(os.path.join(self.temp.name, "visti.json"))))
        self.assertEqual(os.path.normcase(os.path.abspath(principale_lista)), os.path.normcase(os.path.abspath(os.path.join(self.temp.name, "da_vedere.json"))))
        self.assertNotEqual(a_visti, b_visti)
        self.assertNotEqual(a_lista, b_lista)
        self.assertTrue(Path(a_visti).parent.is_dir())
        self.assertTrue(Path(b_visti).parent.is_dir())

    def test_rifiuta_duplicati_e_profili_attivi_inesistenti(self):
        profili.crea("Profilo A", "jf-id-a", "utente-a")
        with self.assertRaises(ValueError):
            profili.crea("Duplicato", "jf-id-a", "utente-a")
        with self.assertRaises(KeyError):
            profili.imposta_attivo("inesistente")

    def test_rifiuta_registro_corrotto_senza_sovrascriverlo(self):
        percorso = Path(self.temp.name, "profili.json")
        percorso.write_text("{non-json", encoding="utf-8")
        with self.assertRaises(RuntimeError):
            profili.carica()
        self.assertEqual(percorso.read_text(encoding="utf-8"), "{non-json")


if __name__ == "__main__":
    unittest.main()
