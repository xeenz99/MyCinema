"""Prove mirate dell'avviatore versionato."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import launcher


class ProveLauncher(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.radice = Path(self.tmp.name)
        self.manifest = self.radice / "active.txt"

    def tearDown(self):
        self.tmp.cleanup()

    def test_manifest_legge_versione_attiva_e_precedente(self):
        self.manifest.write_text("1.8.0-beta.1\n1.7.8\n", encoding="utf-8")
        self.assertEqual(launcher.leggi_manifest(self.manifest), ("1.8.0-beta.1", "1.7.8"))

    def test_manifest_mancante_non_seleziona_versioni(self):
        self.assertEqual(launcher.leggi_manifest(self.manifest), ("", ""))

    def test_manifest_malformato_viene_rifiutato(self):
        self.manifest.write_text("../fuori\n1.7.8\n", encoding="utf-8")
        self.assertEqual(launcher.leggi_manifest(self.manifest), ("", ""))

    def test_manifest_scrittura_atomica_e_roundtrip(self):
        launcher.scrivi_manifest(self.manifest, "1.8.0-beta.2", "1.8.0-beta.1")
        self.assertEqual(launcher.leggi_manifest(self.manifest), ("1.8.0-beta.2", "1.8.0-beta.1"))
        self.assertFalse(self.manifest.with_name("active.txt.nuovo").exists())

    def test_manifest_rifiuta_traversal(self):
        with self.assertRaises(ValueError):
            launcher.scrivi_manifest(self.manifest, "../dati", "1.7.8")

    def test_risoluzione_versione_non_esce_dalla_cartella_installazione(self):
        self.assertIsNone(launcher.eseguibile_versione(self.radice, "../dati"))

    def test_risoluzione_versione_richiede_eseguibile(self):
        cartella = self.radice / "versions" / "1.8.0-beta.1"
        cartella.mkdir(parents=True)
        self.assertIsNone(launcher.eseguibile_versione(self.radice, "1.8.0-beta.1"))
        exe = cartella / "MyCinema.exe"
        exe.write_bytes(b"test")
        self.assertEqual(launcher.eseguibile_versione(self.radice, "1.8.0-beta.1"), exe)


    def test_avvio_fallito_torna_alla_versione_precedente(self):
        for versione in ("1.8.0-beta.1", "1.7.8"):
            cartella = self.radice / "versions" / versione
            cartella.mkdir(parents=True)
            (cartella / "MyCinema.exe").write_bytes(b"programma")
        launcher.scrivi_manifest(self.manifest, "1.8.0-beta.1", "1.7.8")

        class ProcessoFinto:
            def wait(self):
                return 0

        with patch.object(launcher, "radice_installazione", return_value=self.radice), \
             patch.object(launcher, "_avvia_e_attendi",
                          side_effect=[(ProcessoFinto(), False), (ProcessoFinto(), True)]), \
             patch.object(launcher.sys, "argv", ["MyCinemaLauncher.exe"]):
            self.assertEqual(launcher.main(), 0)

        self.assertEqual(launcher.leggi_manifest(self.manifest), ("1.7.8", "1.8.0-beta.1"))

    def test_versione_attiva_mancante_seleziona_precedente(self):
        cartella = self.radice / "versions" / "1.7.8"
        cartella.mkdir(parents=True)
        (cartella / "MyCinema.exe").write_bytes(b"programma")
        launcher.scrivi_manifest(self.manifest, "1.8.0-beta.1", "1.7.8")

        class ProcessoFinto:
            def wait(self):
                return 0

        with patch.object(launcher, "radice_installazione", return_value=self.radice), \
             patch.object(launcher, "_avvia_e_attendi", return_value=(ProcessoFinto(), True)), \
             patch.object(launcher.sys, "argv", ["MyCinemaLauncher.exe"]):
            self.assertEqual(launcher.main(), 0)

        self.assertEqual(launcher.leggi_manifest(self.manifest), ("1.7.8", "1.8.0-beta.1"))

    def test_legacy_punta_all_eseguibile_nella_radice(self):
        exe = self.radice / "MyCinema.exe"
        exe.write_bytes(b"legacy")
        self.assertEqual(launcher.eseguibile_versione(self.radice, "legacy"), exe)


if __name__ == "__main__":
    unittest.main()
