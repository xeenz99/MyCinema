"""What the PC prepares for the iPhone app, and the shape of its project."""
import json
import plistlib
import re
import unittest
from pathlib import Path
from unittest.mock import patch

from core import conversione, diretto, ui_web
from core.player import leggi_dispositivo

ROOT = Path(__file__).resolve().parents[1]
DATI = (ROOT / "ios/MyCinema/Dati.swift").read_text(encoding="utf-8")
DICHIARA = re.search(r'dispositivo = "([^"]+)"', DATI)[1]


def info(codec, audio="ac3"):
    return {"durata": 10, "video": {"codec": codec, "larghezza": 1920, "altezza": 1080}, "audio": [{"indice": 1, "codec": audio, "canali": 6, "lingua": "ita"}], "sottotitoli": []}


class PerIPhone(unittest.TestCase):
    def test_dichiarazione(self):
        d = leggi_dispositivo(DICHIARA)
        self.assertTrue(d["apple"])
        self.assertNotIn("apple", leggi_dispositivo("h264,aac"))

    def test_copia_solo_cio_che_apple_legge_nei_pezzi(self):
        d = leggi_dispositivo(DICHIARA)
        self.assertTrue(conversione.piano(info("h264"), d)["copia_video"])
        self.assertTrue(conversione.piano(info("h264"), d)["copia_audio"])
        self.assertFalse(conversione.piano(info("hevc"), d)["copia_video"])   # HEVC in MPEG-TS does not open on Apple devices
        self.assertTrue(conversione.piano(info("hevc"), leggi_dispositivo("h264,hevc,aac"))["copia_video"])   # others unchanged

    def test_file_diretto_solo_in_un_contenitore_apple(self):
        d = leggi_dispositivo(DICHIARA)
        finto = type("D", (), {"percorso": lambda s, c: s.p, "_voce_ripresa": lambda s, c: None, "copertina": lambda s, *a: ""})()
        with patch.object(ui_web.os.path, "isfile", return_value=True), patch.object(diretto, "tracce", return_value=info("hevc")), patch("core.peso.scorta", return_value=0):
            for nome, atteso in (("a.mkv", False), ("a.MP4", True), ("a.mov", True)):
                finto.p = nome
                self.assertEqual(bool(ui_web.Dati.riproduci(finto, {"film": "x"}, d)), atteso, nome)


class Progetto(unittest.TestCase):
    def test_permessi_e_esempi(self):
        p = plistlib.loads((ROOT / "ios/Info.plist").read_bytes())
        self.assertIn("NSLocalNetworkUsageDescription", p)
        self.assertEqual(p["UIBackgroundModes"], ["audio"])
        self.assertEqual(json.loads((ROOT / "ios/MyCinemaTests/pc.json").read_text(encoding="utf-8")), json.loads((ROOT / "android/app/src/test/resources/pc.json").read_text(encoding="utf-8")))

    def test_niente_librerie_di_terzi(self):
        moduli = {m for f in (ROOT / "ios/MyCinema").glob("*.swift") for m in re.findall(r"^import (\w+)", f.read_text(encoding="utf-8"), re.M)}
        self.assertLessEqual(moduli, {"Foundation", "SwiftUI", "AVKit", "AVFoundation"})

    def test_due_lingue(self):
        for f in (ROOT / "ios/MyCinema").glob("*.swift"):
            for a, b in re.findall(r'tr\("((?:[^"\\]|\\.)*)", "((?:[^"\\]|\\.)*)"\)', f.read_text(encoding="utf-8")):
                self.assertTrue(a and b, f.name)


if __name__ == "__main__":
    unittest.main()
