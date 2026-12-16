"""Prove lingua con preferenze isolate in un file JSON temporaneo."""
import ctypes
import json
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from core import lingua
from prove import controlla_traduzioni


class ProveLingua(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.preferenze = os.path.join(self.temp.name, "preferenze-temporanee.json")

        def carica():
            try:
                with open(self.preferenze, encoding="utf-8") as f:
                    return json.load(f)
            except (OSError, ValueError):
                return {}

        def imposta(chiave, valore):
            dati = carica()
            dati[chiave] = valore
            with open(self.preferenze, "w", encoding="utf-8") as f:
                json.dump(dati, f)

        self.patch_carica = patch.object(lingua.impostazioni, "carica", side_effect=carica)
        self.patch_imposta = patch.object(lingua.impostazioni, "imposta", side_effect=imposta)
        self.patch_carica.start()
        self.patch_imposta.start()
        self.addCleanup(self.patch_carica.stop)
        self.addCleanup(self.patch_imposta.stop)
        self.patch_windows = patch.object(lingua, "_lingua_windows", return_value=None)
        self.patch_windows.start()
        self.addCleanup(self.patch_windows.stop)
        self.old_dir = lingua._CARTELLA_LINGUE
        lingua._CARTELLA_LINGUE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "lingue")
        lingua._reset_cache()
        self.addCleanup(lingua._reset_cache)
        self.addCleanup(setattr, lingua, "_CARTELLA_LINGUE", self.old_dir)

    def test_preferenza_salvata_prevale_su_windows(self):
        with patch.object(lingua, "_lingua_windows", return_value="it"):
            self.assertEqual(lingua.imposta_lingua("en"), "en")
            self.assertEqual(lingua.lingua_attiva(), "en")
        with open(self.preferenze, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["lingua"], "en")

    def test_windows_simulato_viene_usato_se_non_esiste_preferenza(self):
        with patch.object(lingua, "_lingua_windows", return_value="en"):
            self.assertEqual(lingua.lingua_attiva(), "en")
        with patch.object(lingua, "_lingua_windows", return_value=None):
            self.assertEqual(lingua.lingua_attiva(), "it")

    def test_rilevamento_windows_da_langid_simulato(self):
        kernel = SimpleNamespace(GetUserDefaultUILanguage=lambda: 0x0409)
        with patch.object(lingua.sys, "platform", "win32"), \
             patch.object(lingua, "ctypes", SimpleNamespace(windll=SimpleNamespace(kernel32=kernel))), \
             patch.object(lingua.locale, "windows_locale", {0x0409: "en_US"}):
            self.assertEqual(lingua._lingua_windows(), "en")

    def test_rilevamento_windows_sconosciuto_ripiega_su_none(self):
        kernel = SimpleNamespace(GetUserDefaultUILanguage=lambda: 0x0411)
        with patch.object(lingua.sys, "platform", "win32"), \
             patch.object(lingua, "ctypes", SimpleNamespace(windll=SimpleNamespace(kernel32=kernel))), \
             patch.object(lingua.locale, "windows_locale", {0x0411: "ja_JP"}):
            self.assertIsNone(lingua._lingua_windows())

    def test_ricaduta_lingua_scelta_italiano_e_chiave(self):
        with patch.object(lingua, "lingua_attiva", return_value="en"), \
             patch.object(lingua, "_carica", side_effect=lambda c: {
                 "en": {"menu.home": "Start"},
                 "it": {"impostazioni.generale": "Generale"}
             }.get(c, {})):
            self.assertEqual(lingua.t("menu.home"), "Start")
            self.assertEqual(lingua.t("impostazioni.generale"), "Generale")
            self.assertEqual(lingua.t("chiave.assente"), "chiave.assente")

    def test_segnaposto_mancante_non_lancia_eccezioni(self):
        with patch.object(lingua, "lingua_attiva", return_value="en"), \
             patch.object(lingua, "_carica", return_value={"saluto": "Hello {nome}, {altro}"}):
            self.assertEqual(lingua.t("saluto", nome="Ada"), "Hello Ada, {altro}")

    def test_segnaposto_con_valori_e_brace_malformate(self):
        self.assertEqual(lingua._formatta("Hi {nome}", {"nome": "Ada"}), "Hi Ada")
        self.assertEqual(lingua._formatta("Hi {nome", {"nome": "Ada"}), "Hi {nome")

    def test_imposta_rifiuta_codici_non_supportati(self):
        with self.assertRaises(ValueError):
            lingua.imposta_lingua("fr")

    def test_controllo_traduzioni_correnti(self):
        errori = controlla_traduzioni.controlla()
        self.assertEqual(errori, [])

    def test_controllo_traduzioni_rileva_chiavi_e_placeholder_diversi(self):
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "it.json"), "w", encoding="utf-8") as f:
                json.dump({"testo": "Ciao {nome}", "solo.it": "x"}, f)
            with open(os.path.join(td, "en.json"), "w", encoding="utf-8") as f:
                json.dump({"testo": "Hello {utente}", "solo.en": "y"}, f)
            errori = controlla_traduzioni.controlla(td)
            self.assertTrue(any("solo in it.json" in e for e in errori))
            self.assertTrue(any("solo in en.json" in e for e in errori))
            self.assertTrue(any("segnaposto diversi" in e for e in errori))

    def test_controllo_traduzioni_rileva_json_non_valido(self):
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "it.json"), "w", encoding="utf-8") as f:
                f.write("{ non valido")
            with open(os.path.join(td, "en.json"), "w", encoding="utf-8") as f:
                f.write("{}")
            errori = controlla_traduzioni.controlla(td)
            self.assertTrue(any("JSON non valido" in e for e in errori))


if __name__ == "__main__":
    unittest.main()
