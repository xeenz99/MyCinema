"""Subtitles of foreign scenes stay until the shot changes: found once per movie, never over the next line."""
import shutil
import subprocess
import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import cartelli, controllo_file, conversione, esterni, peso  # noqa: E402
from prove.prove_difetti_beta27 import Base  # noqa: E402

SRT = "1\n00:00:01,000 --> 00:00:02,000\nLettera\n\n2\n00:00:07,000 --> 00:00:07,500\nInsegna\n\n3\n00:00:08,200 --> 00:00:08,900\nPorta\n"


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class Cartelli(Base):
    """The shot changes at 5 and 10 seconds."""
    def setUp(self):
        super().setUp()
        self.applica(patch.object(peso, "_letti", None))
        self.film = str(self.film_dir / "Scene.mkv")
        srt = self.film_dir / "x.txt"
        srt.write_text(SRT)
        scene = "testsrc2=s=320x180:r=24:d=5[a];color=white:s=320x180:r=24:d=5[b];mandelbrot=s=320x180:r=24,trim=duration=3,setpts=PTS-STARTPTS[c];[a][b][c]concat=n=3"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", scene, "-f", "lavfi", "-i", "sine=440:d=13", "-f", "srt", "-i", str(srt), "-map", "0:v", "-map", "1:a", "-map", "2:s", "-c:v", "libx264", "-preset", "ultrafast",
                        "-c:a", "aac", "-c:s", "srt", "-metadata:s:a:0", "language=ita", "-metadata:s:s:0", "language=ita", "-disposition:s:0", "forced", self.film], check=True)
        srt.unlink()
        self.info = controllo_file.leggi(self.film)

    def test_fino_al_cambio_di_inquadratura(self):
        self.assertEqual(cartelli.tracce(self.film, self.info), [2])
        self.assertEqual(cartelli.noti(self.film), [])
        self.assertTrue(cartelli.da_fare([self.film]))
        from core import coordinatore
        stop = threading.Event()
        with patch.object(peso, "in_affanno", return_value=False), patch.object(coordinatore, "_pressione_cpu", return_value=.2):
            cartelli.lavora([self.film], stop, ritmo=coordinatore.RitmoAnalisi(stop, True))
        self.assertFalse(cartelli.da_fare([self.film]))
        lettera, porta = cartelli.noti(self.film, 2)   # the second line has no room: the third comes before the shot changes
        self.assertEqual((lettera[:2], porta[:2]), ([1.0, 2.0], [8.2, 8.9]))
        self.assertAlmostEqual(lettera[2], 4.96, delta=.1)
        self.assertAlmostEqual(porta[2], 9.96, delta=.1)
        with patch.object(cartelli, "cerca") as cerca:
            cartelli.lavora([self.film])
            cerca.assert_not_called()   # once per movie
        with open(self.film, "ab") as f:
            f.write(b"x")
        self.assertEqual(cartelli.noti(self.film), [])   # another file

    def test_riprende_e_non_riprova_per_sempre(self):
        vero, visti = cartelli.cambio, []

        def uno(percorso, da, *a, **k):
            visti.append(da)
            if len(visti) == 2:
                stop.set()
            return vero(percorso, da, *a, **k)
        stop = threading.Event()
        with patch.object(cartelli, "cambio", uno):
            cartelli.lavora([self.film], stop)
            self.assertTrue(cartelli.da_fare([self.film]))
            stop = threading.Event()
            cartelli.lavora([self.film], stop)
        self.assertEqual([round(x, 1) for x in visti], [2.0, 7.5, 7.5, 8.9])   # only the interrupted line is searched again
        self.assertFalse(cartelli.da_fare([self.film]))
        self.assertFalse([s for s in cartelli._parziali if s[0] == peso._chiave(self.film)])
        with open(self.film, "ab") as f:
            f.write(b"x")
        with patch.object(cartelli, "cerca", side_effect=cartelli.AnalisiFallita("x")) as cerca:
            for _ in range(5):
                cartelli.lavora([self.film])
        self.assertEqual(cerca.call_count, cartelli.ERRORI)

    def test_nel_video_preparato_e_accanto(self):
        cartelli.lavora([self.film])
        with patch("core.impostazioni.carica", return_value={"sottotitoli_extra": 0}):   # the choice of who opened the video
            c = conversione.Conversione(self.film, self.info, {"video": ["h264"], "audio": ["aac"], "hdr": False})
            self.addCleanup(c.chiudi)
            c.pezzo(c.pezzi - 1)
            c.pezzo(0)
            testo = c.sottotitoli(2)
        self.assertRegex(testo, r"00:00:01\.000 --> 00:00:0[45]\.\d+\nLettera")
        self.assertIn("00:00:07.000 --> 00:00:07.500\nInsegna", testo)
        accanto = self.film_dir / "Scene.it.forced.srt"
        accanto.write_text(SRT)
        lunghe = cartelli.cerca(self.film, self.info)
        self.assertEqual(sorted(lunghe), ["2", "e0"])
        self.assertRegex(esterni.vtt(str(accanto), lunghe=lunghe["e0"]), r"00:00:08\.200 --> 00:00:(09\.9|10\.0)\d+\nPorta")

    def test_si_ferma_e_non_segna_a_meta(self):
        fermo = threading.Event()
        fermo.set()
        self.assertIsNone(cartelli.cerca(self.film, self.info, fermo))
        cartelli.lavora([self.film], fermo)
        self.assertTrue(cartelli.da_fare([self.film]))
        with patch.object(cartelli, "RIGHE", 2):
            self.assertEqual(cartelli.cerca(self.film, self.info), {})   # full subtitles are left alone


if __name__ == "__main__":
    unittest.main()
