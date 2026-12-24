"""TMDB asks for its exact notice in the information page of every app."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AVVISO = "This product uses the TMDB API but is not endorsed or certified by TMDB."


class Fonti(unittest.TestCase):
    def test_avviso_in_ogni_app_e_lingua(self):
        for nome in ("ui_web/traduzioni/it.json", "ui_web/traduzioni/en.json", "android/app/src/main/res/values/strings.xml", "android/app/src/main/res/values-en/strings.xml", "tv/js/schermate.js"):
            self.assertIn(AVVISO, (ROOT / nome).read_text(encoding="utf-8"), nome)
        ios = ROOT / "ios/MyCinema/Schermate.swift"
        if ios.exists():
            self.assertIn(AVVISO, ios.read_text(encoding="utf-8"))
        self.assertRegex((ROOT / "android/app/src/main/java/it/mycinema/app/Pagine.kt").read_text(encoding="utf-8"), re.escape("R.string.sources_text"))


if __name__ == "__main__":
    unittest.main()
