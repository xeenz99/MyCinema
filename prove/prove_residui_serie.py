"""Avanzi nelle cartelle delle serie finite: sottotitoli, immagini, sample. Mai se c'è altro."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import pulizia_visti  # noqa: E402


class ProveResidui(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.lib = Path(self.tmp.name)
        self.dark = self.lib / "Serie TV" / "Dark" / "Stagione 01"
        self.dark.mkdir(parents=True)
        for nome, dati in (("Dark - S01E01.ita.srt", b"1"), ("poster.jpg", b"22"), ("sample-dark.mkv", b"333"),
                           ("desktop.ini", b"4")):
            (self.dark / nome).write_bytes(dati)
        self.p = [patch.object(pulizia_visti, "stato", return_value={"tieni": []}),
                  patch.object(pulizia_visti.visti, "carica",
                               return_value={"serie": {"dark": {"nome": "Dark", "episodi": {"1x1": "2026-12-01"}}},
                                             "film": {}})]
        for x in self.p:
            x.start()

    def tearDown(self):
        for x in self.p:
            x.stop()
        self.tmp.cleanup()

    def test_trova_gli_avanzi(self):
        r = pulizia_visti.residui_serie_finite(str(self.lib))
        self.assertEqual(sorted(Path(v["percorso"]).name for v in r),
                         ["Dark - S01E01.ita.srt", "desktop.ini", "poster.jpg", "sample-dark.mkv"])

    def test_episodio_ancora_presente_non_tocca_nulla(self):
        (self.dark / "Dark - S01E02.mkv").write_bytes(b"video")
        self.assertEqual(pulizia_visti.residui_serie_finite(str(self.lib)), [])

    def test_file_sconosciuto_non_tocca_nulla(self):
        (self.dark / "foto ricordo.zip").write_bytes(b"z")
        self.assertEqual(pulizia_visti.residui_serie_finite(str(self.lib)), [])

    def test_serie_mai_vista_non_si_tocca(self):
        altra = self.lib / "Serie TV" / "Nuova" / "Stagione 01"
        altra.mkdir(parents=True)
        (altra / "poster.jpg").write_bytes(b"x")
        nomi = {v["serie"] for v in pulizia_visti.residui_serie_finite(str(self.lib))}
        self.assertEqual(nomi, {"Dark"})

    def test_file_da_tenere(self):
        tieni = str(self.dark / "poster.jpg")
        with patch.object(pulizia_visti, "stato", return_value={"tieni": [tieni]}):
            r = pulizia_visti.residui_serie_finite(str(self.lib))
        self.assertNotIn(tieni, [v["percorso"] for v in r])

    def test_cancella_e_toglie_le_cartelle_vuote(self):
        r = pulizia_visti.residui_serie_finite(str(self.lib))
        with patch.object(pulizia_visti, "salva"):
            liberati, falliti = pulizia_visti.cancella(r, cestino=False, cartella=str(self.lib), log=lambda *_: None)
        self.assertEqual((liberati, falliti), (7, []))
        self.assertFalse((self.lib / "Serie TV" / "Dark").exists())


if __name__ == "__main__":
    unittest.main()
