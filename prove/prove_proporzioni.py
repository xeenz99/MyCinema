"""Videos whose proportions change along the way: stretches of black bars, found in the background and hidden one by one."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import android, controllo_file, conversione, diretto, proporzioni  # noqa: E402

TV = {"video": ["h264", "hevc"], "audio": ["aac", "ac3", "eac3"], "hdr": True}
QUADRATO, LARGO, PIENO = (240, 0), (0, 138), (0, 0)


class Regole(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        p = patch.object(android, "cartella_dati", lambda: str(self.dir / "dati"))
        p.start()
        self.addCleanup(p.stop)

    def tratti(self, *giri, ogni=2, uguale=lambda *_: True):
        quadri = [m for m, n in giri for _ in range(n)]
        return proporzioni.tratti([(i * ogni, m) for i, m in enumerate(quadri)], 1920, 1080, len(quadri) * ogni, uguale)

    def test_un_tratto_per_formato(self):
        self.assertEqual(self.tratti((QUADRATO, 60), (LARGO, 60), (PIENO, 60)), [[0.0, 240, 0], [120, 0, 138], [240, 0, 0]])

    def test_una_scena_buia_non_e_un_formato(self):
        buie = [((300 + 7 * n, 200 + 5 * n), 1) for n in range(20)]
        self.assertEqual(self.tratti((LARGO, 60), *buie, (LARGO, 60)), [[0.0, 0, 138]])
        self.assertEqual(self.tratti((PIENO, 60), *buie, (PIENO, 60)), [[0.0, 0, 0]])
        self.assertEqual(self.tratti((PIENO, 60), (None, 10), (LARGO, 60)), [[0.0, 0, 0], [140, 0, 138]])   # all black: the careful side

    def test_un_attimo_a_schermo_pieno_non_si_taglia(self):
        self.assertEqual(self.tratti((LARGO, 60), (PIENO, 1), (LARGO, 60)), [[0.0, 0, 138], [120, 0, 0], [122, 0, 138]])
        # The other way round a moment of bars is not worth two changes.
        self.assertEqual(self.tratti((LARGO, 60), (PIENO, 60), (LARGO, 2), (PIENO, 60)), [[0.0, 0, 138], [120, 0, 0]])

    def test_cambio_lontano_da_un_fotogramma_chiave(self):
        """The new proportions start before the next key frame: until then only the bars both have."""
        self.assertEqual(self.tratti((QUADRATO, 60), (PIENO, 60), uguale=lambda *_: False), [[0.0, 240, 0], [118, 0, 0]])
        self.assertEqual(self.tratti((PIENO, 60), (QUADRATO, 60), uguale=lambda *_: False), [[0.0, 0, 0], [120, 240, 0]])

    def test_registro(self):
        file = self.dir / "Film" / "a.mkv"
        file.parent.mkdir()
        file.write_bytes(b"x")
        p, altro = str(file), str(file.with_name("b.mkv"))
        Path(altro).write_bytes(b"xy")
        self.assertIsNone(proporzioni.noti(p))
        self.assertEqual(proporzioni.da_fare([p, altro]), [p, altro])
        proporzioni.chiedi(altro)
        self.addCleanup(proporzioni._prima.clear)
        self.assertEqual(proporzioni.da_fare([p, altro]), [altro, p])   # someone is waiting for this one
        proporzioni.ricorda(altro, [[0.0, 0, 138], [10.0, 0, 0]])
        proporzioni.ricorda(p, [])
        self.assertEqual((proporzioni.noti(p), proporzioni.noti(altro), proporzioni.da_fare([p, altro])), ([], [[0.0, 0, 138], [10.0, 0, 0]], []))
        file.write_bytes(b"another version")
        self.assertIsNone(proporzioni.noti(p))
        for rotto in ("{", json.dumps({proporzioni.segmenti._chiave(altro): {"v": 1, "tratti": [["x"]]}})):
            for nome in ("proporzioni.json", "proporzioni.json.prima"):
                Path(proporzioni._file()).with_name(nome).write_text(rotto)
            self.assertIsNone(proporzioni.noti(altro))

    def test_indice_con_buchi(self):
        """The change falls on a key frame that the index of the file skips: a piece of its own holds it."""
        indice = [t for t in range(60) if t != 26]
        self.assertEqual(conversione.tagli(60, indice, [26])[5:10], [20, 24, 25, 27, 31])
        self.assertEqual(conversione.tagli(60, indice)[5:9], [20, 24, 28, 32])


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg missing")
class Video(unittest.TestCase):
    """0-23.3 s 4:3, then wide until 61.7, full screen until 90, 4:3 again: a key frame every 4 s, never on a change."""
    @classmethod
    def setUpClass(cls):
        cls.dir = Path(tempfile.mkdtemp())
        cls.film = str(cls.dir / "film.mkv")
        scene = ("testsrc2=s=480x360:r=24:d=23.3,pad=640:360:80:0,setsar=1[a];testsrc2=s=640x268:r=24:d=38.4,pad=640:360:0:46,setsar=1[b];"
                 "testsrc2=s=640x360:r=24:d=28.3,setsar=1[c];testsrc2=s=480x360:r=24:d=30,pad=640:360:80:0,setsar=1[d];[a][b][c][d]concat=n=4:v=1:a=0,format=yuv420p[v]")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=440:d=120", "-filter_complex", scene, "-map", "[v]", "-map", "0", "-c:v", "libx264", "-preset", "veryfast",
                        "-g", "96", "-sc_threshold", "0", "-c:a", "aac", cls.film], check=True)
        cls.attesi = [[0.0, 80, 0], [20.0, 0, 0], [24.0, 0, 46], [60.0, 0, 0], [92.0, 80, 0]]
        with patch.object(controllo_file, "_strumento", shutil.which):
            cls.info = controllo_file.leggi(cls.film)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def setUp(self):
        self.dati = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dati, True)
        for p in (patch.object(controllo_file, "_strumento", shutil.which), patch.object(android, "cartella_dati", lambda: self.dati)):
            p.start()
            self.addCleanup(p.stop)

    def test_trova_i_tratti(self):
        self.assertEqual(conversione.bande(self.film, self.info), (0, 0, 0, 0))   # what made the chosen format useless
        with patch.object(diretto, "tracce", return_value=self.info):
            stop = threading.Event()
            stop.set()
            self.assertEqual(proporzioni.lavora([self.film], stop), 0)
            self.assertIsNone(proporzioni.noti(self.film))
            self.assertEqual(proporzioni.lavora([self.film]), 1)
            self.assertEqual(proporzioni.noti(self.film), self.attesi)
            self.assertEqual(proporzioni.lavora([self.film]), 0)

    def test_bande_sempre_uguali_non_si_scansiona(self):
        with patch.object(conversione, "momenti", return_value=([(0, 46, 640, 314)] * 20, True)), patch.object(proporzioni, "_guarda", side_effect=AssertionError("read whole")):
            self.assertEqual(proporzioni.guarda(self.film, self.info), [])

    def test_ogni_tratto_senza_le_sue_bande(self):
        """All the pieces in a row: no frame lost, repeated or cut, sound without steps, no encoding."""
        proporzioni.ricorda(self.film, self.attesi)
        misure = {"bande": ["480x360", "640x360", "640x268", "640x360", "480x360"], "riempi": ["480x272", "640x360", "480x268", "640x360", "480x272"]}
        for taglio, attese in misure.items():
            v = conversione.Conversione(self.film, self.info, TV, taglio=taglio)
            self.addCleanup(v.chiudi)
            self.assertEqual(v.modalita, "copia")
            self.assertEqual([(t, f"{l}x{a}") for t, l, a in v.misure_nel_tempo()], [(t[0], m) for t, m in zip(self.attesi, attese)])
            tutto = str(self.dir / f"{taglio}.ts")
            with open(tutto, "wb") as f:
                for n in range(v.pezzi):
                    f.write(Path(v.pezzo(n)).read_bytes())
            r = subprocess.run(["ffmpeg", "-hide_banner", "-i", tutto, "-map", "0:v", "-vf", "showinfo", "-fps_mode", "passthrough", "-f", "null", "-"], capture_output=True, text=True)
            quadri = [(float(t), m) for t, m in re.findall(r" n: *\d+ pts:.*? pts_time:([\d.]+).*? s:(\d+x\d+)", r.stderr)]
            inizio = quadri[0][0]
            self.assertAlmostEqual(len(quadri), 120.08 * 24, delta=2)
            self.assertTrue(all(abs(b[0] - a[0] - 1 / 24) < .005 for a, b in zip(quadri, quadri[1:])))
            cambi = [(t - inizio, m) for n, (t, m) in enumerate(quadri) if not n or quadri[n - 1][1] != m]
            self.assertEqual([m for _, m in cambi], attese)
            for (t, _m), atteso in zip(cambi, self.attesi):
                self.assertAlmostEqual(t, atteso[0], delta=.03)
            suono = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "packet=pts_time", "-of", "csv=p=0", tutto], capture_output=True, text=True, check=True)
            tempi = [float(x.strip(",")) for x in suono.stdout.split()]
            self.assertTrue(all(.01 < b - a < .04 for a, b in zip(tempi, tempi[1:])))

    def test_un_salto_oltre_il_cambio(self):
        proporzioni.ricorda(self.film, self.attesi)
        v = conversione.Conversione(self.film, self.info, TV, taglio="bande")
        self.addCleanup(v.chiudi)
        for secondi, misura in ((100, "480,360"), (30, "640,268"), (70, "640,360"), (4, "480,360")):
            n = max(i for i, t in enumerate(v.tagli[:-1]) if t <= secondi)
            r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height", "-of", "csv=p=0", v.pezzo(n)], capture_output=True, text=True, check=True)
            self.assertEqual(r.stdout.split()[0].strip(","), misura, secondi)


@unittest.skipUnless(shutil.which("node"), "needs Node")
class Televisore(unittest.TestCase):
    def js(self, codice):
        testo = (ROOT / "tv/js/regole.js").read_text(encoding="utf-8") + codice
        return json.loads(subprocess.run(["node", "-e", testo], capture_output=True, text=True, check=True).stdout)

    def test_scelte(self):
        self.assertEqual(self.js('console.log(JSON.stringify(["originale","meta","allunga","riempi"].map(f=>Regole.taglio(f,[0,0],1920,1080,true))))'), ["", "bande", "bande", "riempi"])
        self.assertEqual(self.js('console.log(JSON.stringify(["allunga","riempi"].map(f=>Regole.taglio(f,[0,0],1920,1080))))'), ["", ""])
        self.assertEqual(self.js("const t=[[0,480,360],[20,640,360],[24,640,268]];console.log(JSON.stringify([0,19.9,20,500].map(s=>Regole.misureA(t,s))))"),
                         [[480, 360], [480, 360], [640, 360], [640, 268]])


if __name__ == "__main__":
    unittest.main()
