"""Opening and closing credits found by comparing the sound of real files made here."""
import os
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
from core import android, controllo_file, segmenti  # noqa: E402


class Regole(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        for p in (patch.object(android, "cartella_dati", lambda: str(self.dir / "dati")), patch.object(segmenti, "_letti", None)):
            p.start()
            self.addCleanup(p.stop)
        self.file = self.dir / "Serie" / "S01" / "a.mkv"
        self.file.parent.mkdir(parents=True)
        self.file.write_bytes(b"x" * 10)

    def test_capitoli(self):
        voci = [("Intro", 60, 150), ("Part 1", 150, 900), ("Opening Credits", 0, 3), ("End Credits", 2400, 2700), ("Previously on", 0, 55), ("Introduzione al dramma", 900, 2300)]
        self.assertEqual([(s["tipo"], s["inizio"]) for s in segmenti.da_capitoli(voci)], [("sigla", 60), ("coda", 2400), ("riassunto", 0)])

    def test_registro(self):
        self.assertIsNone(segmenti.noti(str(self.file)))
        buono = [{"tipo": "sigla", "inizio": 10, "fine": 90}]
        segmenti.ricorda(str(self.file), buono, "jellyfin")
        self.assertFalse(segmenti.ricorda(str(self.file), [], "audio"))   # a guess never covers a better source
        with patch.object(segmenti, "_letti", None):
            self.assertEqual(segmenti.noti(str(self.file)), buono)
        self.file.write_bytes(b"another version")   # different file, other times
        self.assertIsNone(segmenti.noti(str(self.file)))

    def test_registro_rovinato_e_file_spariti(self):
        segmenti.ricorda(str(self.file), [], "audio")
        self.assertEqual(segmenti.togli_persi(), 0)
        self.file.unlink()
        self.assertEqual(segmenti.togli_persi(), 1)
        Path(segmenti._file()).write_text("{", encoding="utf-8")
        with patch.object(segmenti, "_letti", None):
            self.assertIsNone(segmenti.noti(str(self.file)))

    def test_disco_staccato_non_cancella(self):
        segmenti.ricorda(str(self.file), [], "audio")
        shutil.rmtree(self.dir / "Serie")
        self.assertEqual(segmenti.togli_persi(), 0)


def chromaprint():
    r = shutil.which("ffmpeg") and subprocess.run(["ffmpeg", "-hide_banner", "-muxers"], capture_output=True, text=True)
    return bool(r) and "chromaprint" in r.stdout


@unittest.skipUnless(chromaprint(), "FFmpeg with Chromaprint missing")
class Suoni(Regole):
    """Four episodes: different music everywhere, the same 40 s at different points near the start and 30 s near the end."""
    def setUp(self):
        super().setUp()
        p = patch.object(controllo_file, "_strumento", shutil.which)
        p.start()
        self.addCleanup(p.stop)

    @classmethod
    def setUpClass(cls):
        cls.suoni = Path(tempfile.mkdtemp())

        def musica(nome, seme, secondi):
            import numpy as np
            import wave
            caso, onda = np.random.default_rng(seme), []
            for _ in range(int(secondi * 4)):
                t = np.arange(2756) / 11025
                onda.append(sum(np.sin(2 * np.pi * f * t) for f in 220 * 2 ** (caso.integers(0, 36, 3) / 12)) * np.linspace(1, .4, len(t)))
            dati = (np.concatenate(onda) / 3 * 20000).astype("<i2")
            with wave.open(str(cls.suoni / nome), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(11025)
                w.writeframes(dati.tobytes())
        musica("sigla.wav", 1, 40)
        musica("coda.wav", 2, 30)
        cls.episodi, cls.attesi = [], []
        for n, prima in enumerate((20, 55, 8, 90)):
            musica("a.wav", 10 + n, prima)
            musica("b.wav", 30 + n, 330 - prima)
            musica("c.wav", 50 + n, 6)
            file = cls.suoni / f"Prova - S01E{n + 1:02d}.mkv"
            subprocess.run(["ffmpeg", "-v", "error", "-y", *sum((["-i", str(cls.suoni / f)] for f in ("a.wav", "sigla.wav", "b.wav", "coda.wav", "c.wav")), []),
                            "-filter_complex", "concat=n=5:v=0:a=1", "-c:a", "aac", "-b:a", "128k", str(file)], check=True)
            cls.episodi.append(str(file))
            cls.attesi.append((prima, 370))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.suoni, ignore_errors=True)

    def test_trova_sigla_e_coda(self):
        self.assertEqual(segmenti.lavora([{"nome": "Prova", "locale": {1: dict(enumerate(self.episodi, 1))}}]), 1)
        for file, (sigla, coda) in zip(self.episodi, self.attesi):
            trovati = {s["tipo"]: s for s in segmenti.noti(file)}
            self.assertAlmostEqual(trovati["sigla"]["inizio"], sigla, delta=2.5)
            self.assertAlmostEqual(trovati["sigla"]["fine"], sigla + 40, delta=2.5)
            self.assertAlmostEqual(trovati["coda"]["inizio"], coda, delta=2.5)
        self.assertEqual(segmenti.da_fare([{"nome": "Prova", "locale": {1: dict(enumerate(self.episodi, 1))}}]), [])

    def test_niente_in_comune_niente_segmenti(self):
        a, b = (segmenti.impronta(p, 0, 7) for p in self.episodi[:2])
        self.assertIsNone(segmenti.comune(a, b))

    def test_si_ferma_senza_scrivere(self):
        stop = threading.Event()
        stop.set()
        segmenti.lavora([{"nome": "Prova", "locale": {1: dict(enumerate(self.episodi, 1))}}], stop)
        self.assertTrue(all(segmenti.noti(p) is None for p in self.episodi))


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class TitoliDeiFilm(unittest.TestCase):
    """A 21-minute film: scenes, a long night scene, credits, a scene in the middle, more credits to the end."""
    setUp = Regole.setUp

    @classmethod
    def setUpClass(cls):
        cls.dove = Path(tempfile.mkdtemp())
        cls.film = str(cls.dove / "Film (2020).mkv")
        # Letterboxed as cinema films are; the credits are moving rows of small bright marks on black.
        righe = "geq=lum='if(gt(Y,60)*lt(Y,300)*lt(mod(Y+N*3,40),8)*gt(X,220)*lt(X,420)*lt(mod(X,9),5),220,16)':cb=128:cr=128"
        notte = "geq=lum='16+30*X/W+12*sin(Y/20+N/3)+random(1)*10':cb=128:cr=128"
        ingressi, filtri = [], []
        for n, (sorgente, secondi, filtro) in enumerate((("testsrc2", 900, "null"), ("color=black", 120, notte), ("color=black", 120, righe), ("testsrc2", 40, "null"), ("color=black", 80, righe))):
            ingressi += ["-f", "lavfi", "-i", f"{sorgente}{'=' if '=' not in sorgente else ':'}s=640x360:r=2:d={secondi}"]
            filtri.append(f"[{n}]{filtro},format=yuv420p,drawbox=y=0:h=40:c=black:t=fill,drawbox=y=320:h=40:c=black:t=fill[v{n}]")
        subprocess.run(["ffmpeg", "-v", "error", "-y", *ingressi, "-filter_complex", ";".join(filtri) + ";" + "".join(f"[v{n}]" for n in range(5)) + "concat=n=5",
                        "-c:v", "libx264", "-preset", "ultrafast", "-g", "10", cls.film], check=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dove, ignore_errors=True)

    def test_titoli_e_scena_in_mezzo(self):
        film = [("Film", 2020, self.film)]
        self.assertEqual(segmenti.lavora_film(film), 1)
        trovati = segmenti.noti(self.film)
        self.assertEqual([s["tipo"] for s in trovati], ["coda", "coda"], trovati)
        for s, (inizio, fine) in zip(trovati, ((1020, 1140), (1180, 1260))):
            self.assertAlmostEqual(s["inizio"], inizio, delta=6)
            self.assertAlmostEqual(s["fine"], fine, delta=6)
        self.assertEqual(trovati[-1]["fine"], 1260)
        self.assertEqual((segmenti.film_da_fare(film), segmenti.lavora_film(film)), ([], 0))

    def test_si_ferma_senza_scrivere(self):
        stop = threading.Event()
        stop.set()
        segmenti.lavora_film([("Film", 2020, self.film)], stop)
        self.assertIsNone(segmenti.noti(self.film))


if __name__ == "__main__":
    unittest.main()
