"""What the PC prepares for the iPhone app, and the shape of its project."""
import json
import os
import plistlib
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import controllo_file, conversione, diretto, ui_web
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
        self.assertTrue(conversione.piano(info("hevc"), d)["mp4"])   # HEVC opens on Apple devices only in MP4 pieces
        self.assertFalse(conversione.piano(info("h264"), d)["mp4"])
        self.assertFalse(conversione.piano(info("hevc"), leggi_dispositivo("h264,hevc,aac"))["mp4"])
        self.assertTrue(conversione.piano(info("hevc"), leggi_dispositivo("h264,hevc,aac"))["copia_video"])   # others unchanged

    def test_file_diretto_solo_in_un_contenitore_apple(self):
        d = leggi_dispositivo(DICHIARA)
        finto = type("D", (), {"percorso": lambda s, c: s.p, "_voce_ripresa": lambda s, c: None, "copertina": lambda s, *a: ""})()
        with patch.object(ui_web.os.path, "isfile", return_value=True), patch.object(diretto, "tracce", return_value=info("hevc")), patch("core.peso.scorta", return_value=0):
            for nome, atteso in (("a.mkv", False), ("a.MP4", True), ("a.mov", True)):
                finto.p = nome
                self.assertEqual(bool(ui_web.Dati.riproduci(finto, {"film": "x"}, d)), atteso, nome)


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class HevcIntatto(unittest.TestCase):
    def test_pezzi_mp4_uniti_uguali_al_file(self):
        """The pieces, joined as a player does, hold every picture of the file at its own time; jumping ahead gives the same clock."""
        dove = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, dove, True)
        file = os.path.join(dove, "a.mkv")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=24:d=20", "-f", "lavfi", "-i", "sine=440:d=20", "-c:v", "libx265", "-preset", "ultrafast", "-x265-params", "keyint=48:log-level=error",
                        "-c:a", "ac3", "-t", "20", file], check=True)
        i = controllo_file.leggi(file)
        lavoro = conversione.Conversione(file, i, leggi_dispositivo(DICHIARA))
        self.addCleanup(lavoro.chiudi)
        self.assertTrue(lavoro.mp4)
        self.assertIn('#EXT-X-MAP:URI="testa"', lavoro.elenco(str, "testa"))
        def tempi(*pezzi):
            unito = os.path.join(dove, "u.mp4")
            with open(unito, "wb") as f:
                f.write(lavoro.pezzo_mp4(None) + b"".join(lavoro.pezzo_mp4(n) for n in pezzi))
            r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "packet=pts_time:stream=codec_tag_string", "-of", "json", unito], capture_output=True, text=True, check=True)
            d = json.loads(r.stdout)
            self.assertEqual(d["streams"][0]["codec_tag_string"], "hvc1")
            return sorted(float(p["pts_time"]) for p in d["packets"])
        tutti = tempi(*range(lavoro.pezzi))
        self.assertEqual(len(tutti), 480)
        self.assertTrue(all(abs(b - a - 1 / 24) < .003 for a, b in zip(tutti, tutti[1:])))
        n = lavoro.pezzi - 1
        originale = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "packet=pts_time", "-of", "csv=p=0", lavoro.pezzo(n)], capture_output=True, text=True, check=True).stdout
        for a, b in zip(tempi(n), sorted(float(x.strip(",")) for x in originale.split()), strict=True):
            self.assertAlmostEqual(a, b, delta=.002)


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
