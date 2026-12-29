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


class Sfondo(unittest.TestCase):
    setUp = Regole.setUp

    def test_budget_riprende_senza_rileggere_e_non_registra_parziali(self):
        import numpy as np
        b = self.file.with_name("b.mkv")
        b.write_bytes(b"b" * 10)
        file = [str(self.file), str(b)]
        serie = [{"nome": "Prova", "locale": {1: dict(enumerate(file, 1))}}]
        estratti = []
        cache = segmenti.Impronte()

        def impronta(p, da, quanto, stop, ritmo):
            estratti.append((p, da, quanto))
            return np.arange(600, dtype=np.uint32)

        with patch.object(segmenti, "_guarda", return_value=([], 400)), patch.object(segmenti, "impronta", side_effect=impronta):
            self.assertEqual(segmenti.lavora(serie, cache=cache, avanti=lambda: len(estratti) < 2), 0)
            self.assertEqual(len(estratti), 2)
            self.assertTrue(all(segmenti.noti(p) is None for p in file))
            self.assertEqual(segmenti.lavora(serie, cache=cache), 1)
            self.assertEqual(len(estratti), 4)
            self.assertEqual(len(set(estratti)), 4)
            self.assertTrue(all(segmenti.noti(p) is not None for p in file))

    def test_cache_limitata_e_invalidata_anche_a_parita_di_dimensione(self):
        import numpy as np
        cache = segmenti.Impronte()
        cache.LIMITE = 2
        p = str(self.file)
        with patch.object(segmenti, "impronta", return_value=np.arange(100, dtype=np.uint32)) as estrai:
            cache.leggi(p, 0, 30, None, None)
            cache.leggi(p, 0, 30, None, None)
            self.assertEqual(estrai.call_count, 1)
            prima = self.file.stat()
            self.file.write_bytes(b"y" * 10)
            os.utime(p, ns=(prima.st_atime_ns, prima.st_mtime_ns + 2_000_000_000))
            cache.leggi(p, 0, 30, None, None)
            cache.leggi(p, 20, 30, None, None)
            self.assertEqual(estrai.call_count, 3)
            self.assertEqual(len(cache.voci), 2)

    def test_gruppo_gia_noto_non_viene_riaperto(self):
        import numpy as np
        file = []
        for n in range(13):
            p = self.file.with_name(f"{n}.mkv")
            p.write_bytes(b"x")
            file.append(str(p))
        for p in file[:12]:
            segmenti.ricorda(p, [], "audio")
        serie = [{"nome": "Prova", "locale": {1: dict(enumerate(file, 1))}}]
        with patch.object(segmenti, "_guarda", return_value=([], 400)) as guarda, patch.object(segmenti, "impronta", return_value=np.arange(600, dtype=np.uint32)):
            self.assertEqual(segmenti.lavora(serie), 1)
            self.assertEqual([c.args[0] for c in guarda.call_args_list], file[-2:])
            self.assertIsNotNone(segmenti.noti(file[-1]))

    def test_stop_sblocca_decoder_senza_output(self):
        stop = threading.Event()
        timer = threading.Timer(.2, stop.set)
        timer.start()
        self.addCleanup(timer.cancel)
        self.assertIsNone(segmenti._leggi_binario([sys.executable, "-c", "import time; time.sleep(20)"], 5, stop))

    def test_film_decoder_fallito_non_fissa_esito_vuoto(self):
        film = [("Film", 2020, str(self.file))]
        with patch.object(segmenti, "_guarda", return_value=([], 2000)), patch.object(segmenti, "_quadri", return_value=None):
            self.assertEqual(segmenti.lavora_film(film), 0)
            self.assertIsNone(segmenti.noti(str(self.file)))

    def test_scheduler_streaming_pausa_e_alternanza(self):
        from contextlib import nullcontext
        from types import SimpleNamespace
        from core import compiti, coordinatore
        app = SimpleNamespace(_chiusura=threading.Event(), guardando=True, gioco=False)
        callbacks, eseguiti = [], []
        app.after = lambda ms, fn: callbacks.append(fn)
        archivio = SimpleNamespace(in_corso=False, analisi=[{}], film=[("Film", 2020, str(self.file))])

        def lavoro(tipo):
            def esegui(*args, **kw):
                self.assertTrue(kw["ritmo"].guardando)
                self.assertTrue(kw["avanti"]())
                self.assertFalse(args[1].is_set())
                eseguiti.append(tipo)
            return esegui

        with (patch.object(compiti, "archivio", return_value=archivio),
              patch.object(compiti, "in_visione_ovunque", side_effect=lambda app: app.guardando),
              patch.object(compiti, "sta_per_riposare", return_value=True),
              patch.object(compiti.ciclo_vita, "avvia_thread", side_effect=lambda app, stop, fn, **kw: fn()),
              patch.object(coordinatore, "lavoro", return_value=nullcontext(None)),
              patch.object(coordinatore, "basso_regime", return_value=True),
              patch.object(segmenti, "da_fare", return_value=[1]),
              patch.object(segmenti, "lavora", side_effect=lavoro("serie")),
              patch.object(segmenti, "lavora_film", side_effect=lavoro("film")),
              patch.object(segmenti, "togli_persi")):
            compiti.avvia_sigle(app)
            callbacks.pop(0)()
            callbacks.pop(0)()
            self.assertEqual(eseguiti, ["serie", "film", "film", "serie"])
            with patch.object(coordinatore, "basso_regime", return_value=False):
                callbacks.pop(0)()
            app.gioco = True
            callbacks.pop(0)()
            self.assertEqual(len(eseguiti), 4)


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

    def test_un_episodio_solo_usa_la_sigla_gia_sentita(self):
        """The owner's episodes are deleted once watched: the last one left has nobody to be compared with."""
        def serie(file, stagione=1):
            return [{"nome": "Prova", "locale": {stagione: dict(enumerate(file, 1))}}]
        ultimo, (sigla, coda) = self.episodi[3], self.attesi[3]
        self.assertEqual(segmenti.da_fare(serie([ultimo])), [])   # nothing known yet: it waits for another episode
        segmenti.lavora(serie(self.episodi[:3]))
        self.assertEqual(segmenti.da_fare(serie([ultimo], 2)), [])   # another season has its own opening
        self.assertEqual(segmenti.lavora(serie([ultimo])), 1)
        trovati = {s["tipo"]: s for s in segmenti.noti(ultimo)}
        self.assertAlmostEqual(trovati["sigla"]["inizio"], sigla, delta=2.5)
        self.assertAlmostEqual(trovati["sigla"]["fine"], sigla + 40, delta=2.5)
        self.assertAlmostEqual(trovati["coda"]["inizio"], coda, delta=2.5)
        self.assertIsNone(segmenti.inizio_sicuro(trovati["coda"]))
        self.assertLess(os.path.getsize(segmenti._file_suoni()), 10_000)
        # An episode without that opening gets nothing, and a damaged register only means «not known».
        altro = str(self.suoni / "Altro.mkv")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", "3", "-i", str(self.suoni / "b.wav"), "-c:a", "aac", altro], check=True)
        segmenti.lavora(serie([altro]))
        self.assertEqual(segmenti.noti(altro), [])
        for nome in ("sigle_note.json", "sigle_note.json.prima"):
            Path(segmenti._file_suoni()).with_name(nome).write_text("{")
        self.assertEqual(segmenti.suoni_noti("Prova", 1), {})

    def test_gli_episodi_gia_segnati_si_completano_senza_rifarli(self):
        """The owner's library is already examined: known times stay, the missing ones are added, one episode teaches the others."""
        serie = [{"nome": "Prova", "locale": {1: dict(enumerate(self.episodi, 1))}}]
        nota = [{"tipo": "sigla", "inizio": 20.0, "fine": 60.0}]
        mio = [{"tipo": "sigla", "inizio": 1.0, "fine": 30.0}]   # already marked: never moved
        with patch.object(segmenti, "VERSIONE", 1):
            for p, s in zip(self.episodi, (nota, [], mio, [])):
                segmenti.ricorda(p, s, "audio")
        self.assertEqual(segmenti.da_fare(serie), [])
        with patch.object(segmenti, "analizza_stagione", side_effect=AssertionError("compared again")):
            self.assertEqual(segmenti.migliora(serie), 1)
        self.assertEqual([segmenti.noti(p) for p in (self.episodi[0], self.episodi[2])], [nota, mio])
        for n in (1, 3):
            s, = segmenti.noti(self.episodi[n])
            self.assertEqual(s["tipo"], "sigla")
            self.assertAlmostEqual(s["inizio"], self.attesi[n][0], delta=2.5)
        self.assertEqual((segmenti.da_migliorare(serie), segmenti.migliora(serie)), ([], 0))
        self.assertIn("sigla", segmenti.suoni_noti("Prova", 1))

    def test_si_correggono_solo_gli_episodi_non_visti(self):
        """Owner: the wrong times he noticed were in episodes already watched; the ones still to watch are checked against the season."""
        serie = [{"nome": "Prova", "locale": {1: dict(enumerate(self.episodi, 1))}}]
        def nota(n, sposta=0):
            return [{"tipo": "sigla", "inizio": self.attesi[n][0] + sposta, "fine": self.attesi[n][0] + sposta + 40.0}]
        visto, giusto, sbagliato, largo = self.episodi
        prima = {visto: nota(0, 30), giusto: nota(1, 1), sbagliato: nota(2, 60), largo: [{"tipo": "sigla", "inizio": 60.0, "fine": 130.0}]}
        def segna():
            with patch.object(segmenti, "VERSIONE", 1):
                for p, s in prima.items():
                    segmenti.ricorda(p, s, "audio")
        segna()
        # Stopped half way: nothing changes, and it starts again.
        giri = iter([True] * 6)
        self.assertEqual(segmenti.migliora(serie, avanti=lambda: next(giri, False), da_vedere={giusto, sbagliato, largo}), 0)
        self.assertEqual({p: segmenti.noti(p) for p in prima}, prima)
        self.assertEqual(segmenti.migliora(serie, da_vedere={giusto, sbagliato, largo}), 1)
        dopo = {p: next(s for s in segmenti.noti(p) if s["tipo"] == "sigla") for p in prima}
        self.assertEqual((dopo[visto], dopo[giusto]), (prima[visto][0], prima[giusto][0]))
        for p, n in ((sbagliato, 2), (largo, 3)):
            self.assertAlmostEqual(dopo[p]["inizio"], self.attesi[n][0], delta=2.5)
            self.assertAlmostEqual(dopo[p]["fine"], self.attesi[n][0] + 40, delta=2.5)
        self.assertEqual(segmenti.da_migliorare(serie), [])

    def test_chi_e_ancora_da_vedere(self):
        from types import SimpleNamespace
        from core import compiti, visti
        a = SimpleNamespace(film=[("Uno", 2020, "1.mkv"), ("Due", 2021, "2.mkv")],
                            analisi=[{"nome": "Prova", "locale": {1: {1: "a.mkv", 2: "b.mkv"}}}])
        with (patch.object(compiti, "archivio", return_value=a), patch.object(visti, "carica", return_value={}),
              patch.object(visti, "film_visto", side_effect=lambda d, t, anno: t == "Uno"),
              patch.object(visti, "episodi_visti", return_value={(1, 1)})):
            self.assertEqual(compiti.ancora_da_vedere(None), {"2.mkv", "b.mkv"})
            with patch.object(visti, "carica", side_effect=ValueError("damaged")), self.assertLogs(level="ERROR"):
                self.assertEqual(compiti.ancora_da_vedere(None), set())   # not known: nothing is corrected

    def test_due_episodi_non_bastano_per_correggere(self):
        serie = [{"nome": "Prova", "locale": {1: dict(enumerate(self.episodi[:2], 1))}}]
        prima = [{"tipo": "sigla", "inizio": 100.0, "fine": 130.0}]
        with patch.object(segmenti, "VERSIONE", 1):
            for p in self.episodi[:2]:
                segmenti.ricorda(p, prima, "audio")
        self.assertEqual(segmenti.migliora(serie, da_vedere=set(self.episodi)), 1)
        self.assertEqual([segmenti.noti(p) for p in self.episodi[:2]], [prima, prima])

    def test_un_altra_sigla_o_un_capitolo_restano(self):
        """A season may change its opening half way, and chapters written in the file are the best source."""
        altro = str(self.suoni / "Altra sigla.mkv")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", "3", "-i", str(self.suoni / "b.wav"), "-c:a", "aac", altro], check=True)
        file = [*self.episodi, altro]
        serie = [{"nome": "Prova", "locale": {1: dict(enumerate(file, 1))}}]
        prima = [{"tipo": "sigla", "inizio": 100.0, "fine": 130.0}]
        with patch.object(segmenti, "VERSIONE", 1):
            for p in file:
                segmenti.ricorda(p, prima, "capitoli" if p == file[0] else "audio")
        segmenti.migliora(serie, da_vedere=set(file))
        sigle = [next(s for s in segmenti.noti(p) if s["tipo"] == "sigla") for p in file]
        self.assertEqual((sigle[0], sigle[4]), (prima[0], prima[0]))
        self.assertAlmostEqual(sigle[1]["inizio"], self.attesi[1][0], delta=2.5)

    def test_migliora_interrotto_riprende(self):
        serie = [{"nome": "Prova", "locale": {1: dict(enumerate(self.episodi, 1))}}]
        with patch.object(segmenti, "VERSIONE", 1):
            for p in self.episodi:
                segmenti.ricorda(p, [], "audio")
        self.assertEqual(segmenti.migliora(serie, avanti=lambda: False), 0)
        self.assertEqual(len(segmenti.da_migliorare(serie)), 1)
        with patch.object(segmenti, "impronta", side_effect=AssertionError("nothing to learn, nothing to hear")):
            self.assertEqual(segmenti.migliora(serie), 1)
        self.assertEqual(segmenti.da_migliorare(serie), [])

    def test_impronta_adattiva_identica(self):
        import numpy as np
        from core import coordinatore, peso
        stop = threading.Event()
        p = self.episodi[0]
        normale = segmenti.impronta(p, 12, 20)
        with patch.object(peso, "in_affanno", return_value=False), patch.object(coordinatore, "_pressione_cpu", return_value=.2):
            adattiva = segmenti.impronta(p, 12, 20, stop, coordinatore.RitmoAnalisi(stop, True))
        self.assertIsNotNone(normale)
        self.assertGreater(len(normale), 100)
        np.testing.assert_array_equal(adattiva, normale)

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

    def test_immagini_adattive_identiche(self):
        import numpy as np
        from core import coordinatore, peso
        stop = threading.Event()
        normale = segmenti._quadri(self.film, 1240, 20, False)
        with patch.object(peso, "in_affanno", return_value=False), patch.object(coordinatore, "_pressione_cpu", return_value=.2):
            adattive = segmenti._quadri(self.film, 1240, 20, False, stop, coordinatore.RitmoAnalisi(stop, True))
        self.assertIsNotNone(normale)
        self.assertGreater(len(normale), 2)
        np.testing.assert_array_equal(adattive, normale)

    def test_si_ferma_senza_scrivere(self):
        stop = threading.Event()
        stop.set()
        segmenti.lavora_film([("Film", 2020, self.film)], stop)
        self.assertIsNone(segmenti.noti(self.film))


class TitoliColorati(unittest.TestCase):
    """Marvel, as the owner described it: names over moving colours, a scene, more names, a last scene. Never a black background."""
    setUp = Regole.setUp

    @classmethod
    def setUpClass(cls):
        import cv2
        import numpy as np
        cls.dove = Path(tempfile.mkdtemp())
        cls.film = str(cls.dove / "Eroi (2020).mkv")
        caso = np.random.default_rng(1)
        y, x = np.mgrid[0:360, 0:640].astype(np.float32)
        nomi = ["".join(caso.choice(list("ABCDEFGHILMNOPRSTUVZ"), 7)) + " " + "".join(caso.choice(list("ABCDEFGHILMNOPRSTUVZ"), 9)) for _ in range(400)]

        def quadro(t):
            fondo = 110 + 45 * np.sin(x / 70 + t / 3) + 40 * np.cos(y / 50 - t / 2) + 15 * np.sin((x + y) / 23 + t)
            fondo = np.clip(fondo, 0, 255).astype(np.uint8)
            if 1060 <= t < 1100 or t >= 1220 or t < 960:   # scenes: big moving shapes, a shop sign for a moment
                for n in range(12):
                    cv2.circle(fondo, (int(50 * n + 40 * np.sin(t + n)), int(180 + 120 * np.cos(t / 2 + n))), 18 + 3 * n, 30 + 18 * n, -1)
                if 925 <= t < 935:
                    cv2.putText(fondo, "GRAND HOTEL PARIS", (150, 90), cv2.FONT_HERSHEY_SIMPLEX, 1, 250, 2, cv2.LINE_AA)
            elif t < 1060:   # title cards of a few seconds, with a pause between them
                if (t - 960) % 6 < 5:
                    n = int((t - 960) // 6)
                    for riga, alto in ((nomi[n], 150), (nomi[n + 50], 190)):
                        cv2.putText(fondo, riga, (60 + 40 * (n % 5), alto), cv2.FONT_HERSHEY_SIMPLEX, .8, 252, 2, cv2.LINE_AA)
            else:   # rolling names
                for n in range(200):
                    alto = int(370 + n * 18 - (t - 1100) * 30)
                    if -10 < alto < 370:
                        cv2.putText(fondo, nomi[n], (190, alto), cv2.FONT_HERSHEY_SIMPLEX, .42, 252, 1, cv2.LINE_AA)
            return fondo.tobytes()
        with subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=2:d=900", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "640x360",
                               "-r", "2", "-i", "-", "-filter_complex", "[0]format=yuv420p[a];[1]format=yuv420p[b];[a][b]concat=n=2",
                               "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20", "-g", "20", cls.film], stdin=subprocess.PIPE) as p:
            for n in range(1800, 2520):
                p.stdin.write(quadro(n / 2))

    tearDownClass = classmethod(TitoliDeiFilm.tearDownClass.__func__)

    def test_due_tratti_e_nessuna_scena_saltata(self):
        film = [("Eroi", 2020, self.film)]
        self.assertEqual(segmenti.lavora_film(film), 1)
        trovati = segmenti.noti(self.film)
        self.assertEqual(len(trovati), 2, trovati)
        for s, (inizio, fine) in zip(trovati, ((960, 1060), (1100, 1220))):
            self.assertTrue(inizio - 3 <= s["inizio"] <= inizio + 12, trovati)
            self.assertTrue(fine - 14 <= s["fine"] <= fine + 1, trovati)   # skipping lands before the scene, never inside it
        self.assertEqual(segmenti.film_da_fare(film), [])

    def test_sottotitoli_impressi_e_scritte_ferme(self):
        import cv2
        import numpy as np
        caso = np.random.default_rng(2)
        fondi = [cv2.GaussianBlur(caso.integers(0, 200, (360, 640), dtype=np.uint8), (0, 0), 9) for _ in range(3)]

        def tre(alto):
            fuori = [f.copy() for f in fondi]
            for f in fuori:
                for n, testo in enumerate(("I never said that to him", "and you know it very well")):
                    cv2.putText(f, testo, (130, alto + 32 * n), cv2.FONT_HERSHEY_SIMPLEX, .8, 252, 2, cv2.LINE_AA)
            return np.stack(fuori)
        self.assertGreaterEqual(segmenti.righe_ferme(tre(150)), 2)
        self.assertEqual(segmenti.righe_ferme(tre(305)), 0)
        self.assertEqual(segmenti.righe_ferme(np.stack(fondi)), 0)

    def test_il_pulsante_non_dice_che_il_film_e_finito(self):
        """The start of the credits also decides when a film may be deleted: only the certain ones count."""
        from core.ui_web import Dati
        voce = {"percorso": self.film}
        segmenti.ricorda(self.film, [{"tipo": "coda", "inizio": 960, "fine": 1060, "sicuro": None}, {"tipo": "coda", "inizio": 1100, "fine": 1220, "sicuro": 1150}], "immagini")
        self.assertEqual(Dati._coda_di(voce, 1260), 1150)
        segmenti.ricorda(self.film, [{"tipo": "coda", "inizio": 960, "fine": 1060, "sicuro": None}], "immagini")
        self.assertEqual(Dati._coda_di(voce, 1260), 0)
        segmenti.ricorda(self.film, [{"tipo": "coda", "inizio": 1000, "fine": 1060}], "capitoli")   # chapters and earlier versions
        self.assertEqual(Dati._coda_di(voce, 1260), 1000)

    def test_da_un_tratto_gia_noto_si_guarda_solo_prima(self):
        noto = {"tipo": "coda", "inizio": 1150, "fine": 1220}
        with patch.object(segmenti, "_quadri", side_effect=segmenti._quadri) as letti:
            trovati = segmenti.titoli_film(self.film, 1260, gia=[noto])
        self.assertTrue(all(c.args[3] for c in letti.call_args_list), "the last quarter is not read again")
        self.assertEqual([s["sicuro"] for s in trovati], [None, 1150], trovati)
        for s, (inizio, fine) in zip(trovati, ((960, 1060), (1100, 1220))):
            self.assertTrue(inizio - 3 <= s["inizio"] <= inizio + 12 and fine - 14 <= s["fine"] <= fine + 1, trovati)
        # The known part ends long before the film: there may be more after it, and everything is looked at.
        with patch.object(segmenti, "_quadri", return_value=None) as letti:
            self.assertIsNone(segmenti.titoli_film(self.film, 1260, gia=[{"tipo": "coda", "inizio": 1000, "fine": 1100}]))
        self.assertFalse(letti.call_args.args[3])

    def test_i_film_non_visti_si_ricontrollano_da_capo(self):
        film = [("Film", 2020, self.film)]
        sbagliato, giusto = {"tipo": "coda", "inizio": 1000.0, "fine": 1050.0}, {"tipo": "coda", "inizio": 1098.5, "fine": 1218.0}
        def riguarda(prima, da_vedere):
            with patch.object(segmenti, "_letti", None):
                Path(segmenti._file()).unlink(missing_ok=True)
                with patch.object(segmenti, "VERSIONE", 1):
                    segmenti.ricorda(self.film, prima, "immagini")
                self.assertEqual(segmenti.lavora_film(film, da_vedere=da_vedere), 1)
                return [(s["inizio"], s["fine"]) for s in segmenti.noti(self.film)]
        nuovi = riguarda([sbagliato], {self.film})
        self.assertNotIn((1000.0, 1050.0), nuovi)
        self.assertEqual(len(nuovi), 2)
        self.assertIn((1098.5, 1218.0), riguarda([giusto], {self.film}))   # confirmed: not even a second is moved

    def test_un_tratto_giusto_non_si_tocca(self):
        """Some known times are already right (owner): looking again never moves, shortens or loses them."""
        giusto = {"tipo": "coda", "inizio": 1103.0, "fine": 1217.5}
        trovati = segmenti.titoli_film(self.film, 1260, gia=[giusto])
        self.assertIn((1103.0, 1217.5, 1103.0), [(s["inizio"], s["fine"], s["sicuro"]) for s in trovati])
        # Known, but not seen this time (the whole last quarter is looked at): it stays, next to the new ones.
        lontano = {"tipo": "coda", "inizio": 1070.0, "fine": 1090.0}
        trovati = segmenti.titoli_film(self.film, 1260, gia=[lontano])
        self.assertIn((1070.0, 1090.0, 1070.0), [(s["inizio"], s["fine"], s["sicuro"]) for s in trovati])
        self.assertGreater(len(trovati), 1)
        with patch.object(segmenti, "righe_fitte", return_value=0), patch.object(segmenti, "titoli_su_nero", return_value=[]):
            self.assertEqual(segmenti.titoli_film(self.film, 1260, gia=[lontano]), [lontano])

    def test_i_film_gia_guardati_si_riguardano_una_volta(self):
        film = [("Eroi", 2020, self.film)]
        for fonte, versione, atteso in (("immagini", 1, [self.film]), ("capitoli", 1, []), ("immagini", 2, [])):
            segmenti._letti = None
            Path(segmenti._file()).unlink(missing_ok=True)
            with patch.object(segmenti, "VERSIONE", versione):
                segmenti.ricorda(self.film, [], fonte)
            self.assertEqual(segmenti.film_da_fare(film), atteso, (fonte, versione))


if __name__ == "__main__":
    unittest.main()
