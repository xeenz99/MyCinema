"""How heavy a video is, how fast each device really gets it, and how much to keep ready before it starts."""
import io
import os
import shutil
import subprocess
import sys
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import compiti, impostazioni, peso  # noqa: E402
from prove.prove_difetti_beta27 import Base  # noqa: E402

FFMPEG = shutil.which("ffmpeg")


class Orologio:
    def __init__(self):
        self.ora = 0.0

    def __call__(self):
        return self.ora


class Pesi(Base):
    def setUp(self):
        super().setUp()
        self.applica(patch.object(peso, "_letti", None))
        self.film = self.film_dir / "Pesante.mkv"
        self.film.write_bytes(b"0" * 1000)

    def ricorda(self, medio, picco, percorso=None):
        with patch.object(peso, "analizza", return_value={"medio": medio, "picco": picco, "durata": 7200, "tratti": [], "difetto": ""}):
            peso.lavora([str(percorso or self.film)])

    def rete(self, mbit, chi="tv"):
        o = Orologio()
        m = peso.Misura(chi, o)
        for _ in range(20):
            o.ora += 1
            m.mandati(int(mbit * 1e6 / 8))
        m.fine()

    def test_sfondo_alterna_analisi_anche_durante_streaming(self):
        from contextlib import nullcontext
        from core import anteprime, cartelli, coordinatore
        app = SimpleNamespace(_chiusura=threading.Event(), guardando=False, gioco=False)
        app.after = lambda ms, fn: callbacks.append(fn)
        callbacks, eseguiti = [], []
        archivio = SimpleNamespace(in_corso=False, film=True, analisi=False)
        files = ["a.mkv", "b.mkv"]

        def esegui(tipo):
            def lavoro(percorsi, stop, avanti, dettaglio, ritmo):
                self.assertTrue(avanti())
                self.assertFalse(stop.is_set())
                eseguiti.append((tipo, percorsi[0], ritmo.guardando))
                app.guardando = True
                return [] if tipo == "peso" else None
            return lavoro

        with (patch.object(compiti, "archivio", return_value=archivio),
              patch.object(compiti, "in_visione_ovunque", side_effect=lambda app: app.guardando),
              patch.object(compiti, "sta_per_riposare", side_effect=lambda: app.guardando),
              patch.object(compiti, "file_da_pesare", return_value=files),
              patch.object(compiti.ciclo_vita, "avvia_thread", side_effect=lambda app, stop, fn, **kw: fn()),
              patch.object(coordinatore, "lavoro", return_value=nullcontext(None)),
              patch.object(coordinatore, "basso_regime", return_value=True),
              patch.object(anteprime, "da_fare", return_value=True),
              patch.object(anteprime, "fai_posto"),
              patch.object(anteprime, "lavora", side_effect=esegui("anteprime")),
              patch.object(cartelli, "da_fare", return_value=True),
              patch.object(cartelli, "lavora", side_effect=esegui("cartelli")),
              patch.object(peso, "da_fare", return_value=files),
              patch.object(peso, "lavora", side_effect=esegui("peso")),
              patch.object(peso, "togli_persi")):
            compiti.avvia_pesi(app)
            callbacks.pop(0)()
            self.assertEqual(eseguiti, [(t, f, t != "anteprime" or f != "a.mkv")
                                        for f in files for t in ("anteprime", "peso", "cartelli")])
            # Explicit Pause remains effective even for a remote player.
            with patch.object(coordinatore, "basso_regime", return_value=False):
                callbacks.pop(0)()
            self.assertEqual(len(eseguiti), 6)

    def _difetti(self, quanti):
        file = [self.film_dir / f"difetto-{n}.mkv" for n in range(quanti)]
        for p in file:
            p.write_bytes(b"x" * 10)
        esito = {"medio": 1, "picco": 1, "durata": 10, "tratti": [], "difetto": "rovinato"}
        with patch.object(peso, "analizza", return_value=esito):
            self.assertEqual(len(peso.lavora(map(str, file))), quanti)
        return list(map(str, file))

    def test_avvisi_non_persi_oltre_tre_e_non_ripetuti(self):
        file = self._difetti(5)
        ricevuti, callbacks = [], []
        app = SimpleNamespace(_chiusura=threading.Event(), notifica=lambda t, m: ricevuti.append(m),
                              after=lambda ms, fn: callbacks.append(fn))
        compiti._avvisa_difetti(app, file)
        compiti._avvisa_difetti(app, file)  # two callbacks already queued, only one delivery each
        callbacks.pop(0)()
        callbacks.pop(0)()
        self.assertEqual(len(ricevuti), 3)
        peso._letti = None  # restart: the remaining two were not discarded
        self.assertEqual(len(peso.avvisi_pendenti(file)), 2)
        compiti._avvisa_difetti(app, file)
        callbacks.pop(0)()
        peso._letti = None
        self.assertEqual(len(ricevuti), 5)
        self.assertEqual(len(set(ricevuti)), 5)
        self.assertEqual(peso.avvisi_pendenti(file), [])
        compiti._avvisa_difetti(app, file)
        self.assertEqual(callbacks, [])

    def test_avviso_non_spedisce_file_sostituito_o_rimosso(self):
        file = self._difetti(3)
        ricevuti, callbacks = [], []
        app = SimpleNamespace(_chiusura=threading.Event(), notifica=lambda t, m: ricevuti.append(m),
                              after=lambda ms, fn: callbacks.append(fn))
        compiti._avvisa_difetti(app, file)
        Path(file[0]).write_bytes(b"versione nuova")
        Path(file[1]).unlink()
        callbacks.pop(0)()
        self.assertEqual(len(ricevuti), 1)
        self.assertIn("difetto-2", ricevuti[0])
        self.assertEqual(peso.avvisi_pendenti(file), [])
        self.assertIn(file[0], peso.da_fare(file))
        self.assertEqual(peso.difetto_grave(file[0]), "")
        self.assertEqual(peso.difetto_grave(file[2]), "rovinato")

    def test_avviso_fallito_rimane_in_attesa_e_chiusura_non_lo_consuma(self):
        file = self._difetti(1)
        callbacks = []
        app = SimpleNamespace(_chiusura=threading.Event(), after=lambda ms, fn: callbacks.append(fn))
        def fallisce(*args):
            raise OSError("notifica non disponibile")
        app.notifica = fallisce
        compiti._avvisa_difetti(app, file)
        with self.assertLogs(level="ERROR"):
            callbacks.pop(0)()
        self.assertEqual(len(peso.avvisi_pendenti(file)), 1)
        compiti._avvisa_difetti(app, file)
        app._chiusura.set()
        callbacks.pop(0)()
        self.assertEqual(len(peso.avvisi_pendenti(file)), 1)

    def test_conferma_non_persa_se_scrittura_fallisce(self):
        file = self._difetti(1)
        avvisi = peso.avvisi_pendenti(file)
        with patch.object(peso, "_salva", side_effect=OSError("disco non disponibile")):
            with self.assertRaises(OSError):
                peso.conferma_avvisi(avvisi)
        self.assertEqual(peso.avvisi_pendenti(file), avvisi)
        peso._letti = None
        self.assertEqual(peso.avvisi_pendenti(file), avvisi)
        peso.conferma_avvisi(avvisi)
        peso._letti = None
        self.assertEqual(peso.avvisi_pendenti(file), [])

    def test_vecchio_registro_non_ripete_avvisi_e_conferma_non_tocca_nuovo(self):
        file = self._difetti(2)
        avvisi = peso.avvisi_pendenti(file)
        with peso._blocco:
            peso._registro()["video"][peso._chiave(file[0])].pop("avviso_in_attesa")
            peso._salva()
        self.assertEqual(len(peso.avvisi_pendenti(file)), 1)
        p = file[1]
        Path(p).write_bytes(b"altra versione")
        esito = {"medio": 1, "picco": 1, "durata": 10, "tratti": [], "difetto": "muto"}
        with patch.object(peso, "analizza", return_value=esito):
            peso.lavora([p])
        peso.conferma_avvisi(avvisi)
        self.assertEqual([(x[0], x[2]) for x in peso.avvisi_pendenti(file)], [(p, "muto")])

    def test_avvisi_restano_spedibili_senza_nuove_analisi(self):
        from core import anteprime, cartelli, coordinatore
        file = self._difetti(1)
        ricevuti, callbacks = [], []
        app = SimpleNamespace(_chiusura=threading.Event(), guardando=False, gioco=False,
                              notifica=lambda t, m: ricevuti.append(m), after=lambda ms, fn: callbacks.append(fn))
        archivio = SimpleNamespace(in_corso=False, film=True, analisi=False)
        with (patch.object(compiti, "archivio", return_value=archivio),
              patch.object(compiti, "in_visione_ovunque", return_value=False),
              patch.object(compiti, "sta_per_riposare", return_value=False),
              patch.object(compiti, "file_da_pesare", return_value=file),
              patch.object(compiti.ciclo_vita, "avvia_thread", side_effect=lambda app, stop, fn, **kw: fn()),
              patch.object(anteprime, "da_fare", return_value=False),
              patch.object(cartelli, "da_fare", return_value=False),
              patch.object(coordinatore, "lavoro") as lavoro):
            compiti.avvia_pesi(app)
            callbacks.pop(0)()
            callbacks.pop(0)()
            lavoro.assert_not_called()
        self.assertEqual(len(ricevuti), 1)
        self.assertEqual(peso.avvisi_pendenti(file), [])

    def test_medio_picco_e_tratti_pesanti(self):
        """The owner's movie stuttered around minute 38 only: a short heavy stretch, not the whole file."""
        byte = lambda mbit: int(mbit * 1e6 / 8)   # noqa: E731
        righe = [f"{s}.0,{s}.0,{byte(90 if 38 * 60 <= s < 40 * 60 else 40)}" for s in range(7200)] + ["N/A,7199.5,10", "sporco", "N/A,N/A,5"]
        esito = peso.misura(righe)
        self.assertEqual((esito["medio"], esito["picco"], esito["durata"], esito["tratti"]), (40.8, 90.0, 7200, [[2280, 2400, 90.0]]))
        self.assertIsNone(peso.misura(["x"]))

    def test_intervalli_sparsi_non_allocano_il_vuoto(self):
        # A discontinuous or damaged timestamp must not allocate a billion
        # empty buckets. Ordinary bitrate/gap semantics remain unchanged.
        esito = peso.misura(["0,0,625000", "1000000000,1000000000,625000",
                             "inf,0,625000", "NaN,0,625000", "5,5,-100"])
        self.assertEqual(esito, {"medio": 0.0, "picco": 1.0, "durata": 1000000005,
                                 "tratti": [[0, 5, 1.0], [1000000000, 1000000005, 1.0]]})
        self.assertIsNone(peso.misura(["inf,0,1", "NaN,0,1", "0,0,-1"]))

    def test_sostituzione_stessa_dimensione_e_data_non_riusa_analisi(self):
        p = str(self.film)
        esito = {"medio": 1, "picco": 1, "durata": 10, "tratti": [], "difetto": "rovinato"}
        with patch.object(peso, "analizza", return_value=esito):
            peso.lavora([p])
        vecchi = peso.avvisi_pendenti([p])
        self.assertEqual(len(vecchi), 1)
        firma = self.film.stat()
        altro = self.film.with_name("nuovo.mkv")
        altro.write_bytes(b"x" * firma.st_size)
        os.utime(altro, ns=(firma.st_atime_ns, firma.st_mtime_ns))
        os.replace(altro, self.film)
        self.assertEqual(peso._firma(p), [firma.st_mtime_ns, firma.st_size])
        self.assertIsNone(peso.noto(p))
        self.assertEqual(peso.da_fare([p]), [p])
        self.assertEqual(peso.avvisi_pendenti([p]), [])
        with patch.object(peso, "analizza", return_value=esito):
            peso.lavora([p])
        peso.conferma_avvisi(vecchi)
        self.assertEqual(len(peso.avvisi_pendenti([p])), 1)
        peso._letti = None
        self.assertEqual(len(peso.avvisi_pendenti([p])), 1)
        # Existing two-field entries remain compatible without a global scan.
        with peso._blocco:
            peso._registro()["video"][peso._chiave(p)].pop("identita")
            peso._salva()
        self.assertIsNotNone(peso.noto(p))
        self.assertEqual(peso.da_fare([p]), [])

    def test_analisi_interrotta_o_uscita_anomala_non_e_sana(self):
        from core import coordinatore
        from contextlib import nullcontext
        class Processo:
            def __init__(self, codice):
                self.stdout = io.StringIO("0,0,1000000\n5,5,1000000\n")
                self.stderr = io.StringIO("")
                self.codice = codice
                self.atteso = False
            def wait(self, timeout=None):
                self.atteso = True
                return self.codice

        p = str(self.film)
        processo = Processo(1)
        with (patch.object(peso.controllo_file, "leggi", return_value={"durata": 10 / 60, "audio": True}),
              patch.object(peso.controllo_file, "_strumento", return_value="ffprobe"),
              patch.object(peso.subprocess, "Popen", return_value=processo),
              patch.object(coordinatore, "sorveglia_analisi", return_value=nullcontext())):
            self.assertEqual(peso.analizza(p)["difetto"], "illeggibile")
        self.assertTrue(processo.atteso)

        # A budget callback can stop the packet iteration without setting the
        # outer event. Partial packets must never produce a persisted result.
        processo = Processo(0)
        passi = iter([True, False])
        blocchi = SimpleNamespace(prima=lambda: next(passi), dimensione_blocco=lambda: 1,
                                 dopo=lambda *args: None)
        ritmo = SimpleNamespace(blocchi=lambda _: blocchi)
        with (patch.object(peso.controllo_file, "leggi", return_value={"durata": 10 / 60, "audio": True}),
              patch.object(peso.controllo_file, "_strumento", return_value="ffprobe"),
              patch.object(peso.subprocess, "Popen", return_value=processo),
              patch.object(coordinatore, "sorveglia_analisi", return_value=nullcontext())):
            self.assertIsNone(peso.analizza(p, ritmo=ritmo))
        self.assertFalse(processo.atteso)

    def test_scorta_secondo_film_e_rete(self):
        p = str(self.film)
        self.ricorda(12, 20)
        self.assertEqual(peso.scorta(p, "tv"), 0)                       # light movie: starts at once
        self.ricorda_di_nuovo(50, 90)
        self.assertEqual(peso.scorta(p, "tv"), 25)                      # heavy, network not known yet
        self.rete(110)
        self.assertEqual(peso.scorta(p, "tv"), 17)                      # little margin, but no more than about 8 s of waiting
        self.rete(400, "svelta")
        self.assertEqual(peso.scorta(p, "svelta"), 0)                   # same movie, fast network
        self.assertEqual((peso.scorta(p, "tv", scelta="normale"), peso.scorta(p, "svelta", scelta="grande")), (0, 30))

    def ricorda_di_nuovo(self, medio, picco):
        self.film.write_bytes(b"1" * (self.film.stat().st_size + 1))     # another version of the file: the old analysis is gone
        self.assertIsNone(peso.noto(str(self.film)))
        self.ricorda(medio, picco)

    def test_dopo_uno_scatto_piu_scorta(self):
        p = str(self.film)
        self.ricorda(12, 20)
        with patch.object(peso.time, "time", side_effect=[600_000, 600_020, 900_000]):
            peso.scatto(p, "TV", 2300)
            peso.scatto(p, "TV", 2310)
            self.assertEqual(peso.scorta(p, "tv"), 10)                   # seconds apart: the same trouble
            peso.scatto(p, "TV", 2300)
        self.assertEqual(peso.scorta(p, "tv"), 20)

    def test_velocita_solo_da_file_veri(self):
        o = Orologio()
        m = peso.Misura("tv", o)
        o.ora = 4
        m.mandati(1_000_000)
        m.fine()
        self.assertIsNone(peso.rete("tv"))                               # too little to judge
        for v in (100, 20, 110):
            self.rete(v)
        self.assertEqual(peso.rete("tv"), 100.0)                         # one bad evening does not count

    def test_qualita_secondo_la_rete(self):
        """The file as it is whenever the network takes it; lighter when it does not; a choice made by hand always wins."""
        for d in (peso._pezzi, peso._adesso, peso._reti_ora):
            self.applica(patch.dict(d, clear=True))
        p = str(self.film)
        self.ricorda(30, 60)
        self.assertIsNone(peso.limite(p, "tel"))                          # never measured: the original
        self.rete(100, "tel")
        self.assertIsNone(peso.limite(p, "tel"))
        self.rete(20, "tel")
        self.assertEqual(peso.limite(p, "tel"), 14.0)
        self.assertEqual((peso.limite(p, "tel", scelta="originale"), peso.limite(p, "casa", scelta="5"), peso.limite(p, "casa", ridotta=9)), (None, 5.0, 9))
        for _ in range(3):
            peso.pezzo("tel", 5_000_000, .4)                              # the light version arrives at 100 Mbit/s: back to the original
        self.assertIsNone(peso.limite(p, "tel"))
        peso._pezzi.clear()
        peso._reti_ora["tel"] = (20, peso.time.monotonic() - peso.FRESCA - 1)
        self.assertIsNone(peso.limite(p, "tel"))                          # an old measure decides nothing
        self.ricorda_di_nuovo(1, 2)
        self.assertIsNone(peso.limite(p, "tel", scelta="5"))              # already lighter than the choice

    def test_ferma_a_meta_continua_piu_leggero(self):
        for d in (peso._pezzi, peso._adesso, peso._reti_ora):
            self.applica(patch.dict(d, clear=True))
        self.applica(patch.object(peso, "_affanno", -1e9))
        p = str(self.film)
        self.ricorda(30, 60)
        self.assertIsNone(peso.riduci(p, "tel"))                          # nothing known: wait
        peso._adesso["tel"] = (12, peso.time.monotonic())
        self.assertEqual(peso.riduci(p, "tel"), 8.4)
        self.assertIsNone(peso.riduci(p, "tel", attuale=5))               # already light: only a hiccup
        with patch.object(peso, "in_affanno", return_value=True):
            self.assertIsNone(peso.riduci(p, "tel"))                      # the disk was late, not the network
        peso._adesso["tel"] = (45, peso.time.monotonic())
        self.assertIsNone(peso.riduci(p, "tel"))
        peso.scatto(p, "tel", 100), peso.scatto(p, "tel", 200)
        self.assertEqual(peso.riduci(p, "tel"), 21.0)                     # twice in five minutes: the heavy stretches do not fit

    @unittest.skipUnless(FFMPEG, "needs ffmpeg")
    def test_il_video_preparato_sta_nella_rete(self):
        from core import controllo_file, conversione
        f = self.film_dir / "Vero.mkv"
        subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=2560x1440:r=24:d=5", "-f", "lavfi", "-i", "sine=440:d=5", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(f)], check=True)
        info = controllo_file.leggi(str(f))
        for banda, largo in ((12, 1920), (5, 1280), (2, 854)):
            c = conversione.Conversione(str(f), info, {"video": ["h264"], "audio": ["aac"], "hdr": False}, None, 3840, banda=banda)
            self.addCleanup(c.chiudi)
            c.modi = ["libx264"]
            self.assertEqual(controllo_file.leggi(c.pezzo(0))["video"]["larghezza"], largo)
            self.assertLess(os.path.getsize(c.pezzo(0)) * 8 / c.tagli[1] / 1e6, banda * 1.6)

    def test_lettura_anticipata(self):
        dati = os.urandom(5_000_000)
        for meccanico in (True, False):
            f = io.BytesIO(dati)
            f.seek(100)
            self.assertEqual(b"".join(peso.in_anticipo(f, 4_000_000, meccanico, dopo=1_000_000)), dati[100:4_000_100])
        prima = threading.active_count()
        g = peso.in_anticipo(io.BytesIO(dati), 5_000_000, dopo=100_000, grande=50_000)
        next(g), next(g)
        g.close()                                                        # the TV left: nobody goes on reading
        self.assertEqual(threading.active_count(), prima)

        class Staccato(io.BytesIO):
            def read(self, n=-1):
                if self.tell() > 2_000_000:
                    raise OSError("disco staccato")
                return super().read(n)
        with self.assertRaises(OSError):
            b"".join(peso.in_anticipo(Staccato(dati), 5_000_000, dopo=1_000_000))

    def test_attesa_inizio_lettura_segnalata_senza_attese_artificiali(self):
        dati = b"video" * 1000
        clock = [10.0]
        class Lento(io.BytesIO):
            def read(self, n=-1):
                clock[0] += .4
                return super().read(n)
        with patch.object(peso, "_affanno", -1e9), patch.object(peso.time, "monotonic", side_effect=lambda: clock[0]):
            self.assertEqual(b"".join(peso.in_anticipo(io.BytesIO(dati), len(dati))), dati)
            self.assertFalse(peso.in_affanno())
            self.assertEqual(b"".join(peso.in_anticipo(Lento(dati), len(dati))), dati)
            self.assertTrue(peso.in_affanno())
            clock[0] += 4
            self.assertFalse(peso.in_affanno())

    def test_disco(self):
        for vale, atteso in ((True, "ssd"), (False, "hdd"), (None, "")):
            with patch.object(peso, "_dischi", {}), patch.object(peso, "_ssd", return_value=vale):
                self.assertEqual(peso.disco(str(self.film)), atteso)

    def test_si_ferma_e_riprende(self):
        altri = [self.film_dir / f"{n}.mkv" for n in range(3)]
        for a in altri:
            a.write_bytes(b"0" * 10)
        fatti, giri = [], iter([True, True, False])
        with patch.object(peso, "analizza", side_effect=lambda p, stop: fatti.append(p) or {"medio": 1, "picco": 1, "durata": 1, "tratti": [], "difetto": "muto" if p.endswith("1.mkv") else ""}):
            guasti = peso.lavora(map(str, altri), avanti=lambda: next(giri))
            self.assertEqual((len(fatti), [Path(p).name for p, _ in guasti]), (2, ["1.mkv"]))
            peso.lavora(map(str, altri))
        self.assertEqual([Path(p).name for p in fatti], ["0.mkv", "1.mkv", "2.mkv"])   # next day: only the missing one

    @unittest.skipUnless(FFMPEG, "ffmpeg")
    def test_file_veri(self):
        buono, tronco, muto = (self.film_dir / n for n in ("buono.mkv", "tronco.mkv", "muto.mkv"))
        base = [FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:d=40", "-f", "lavfi", "-i", "sine=d=40", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac"]
        subprocess.run([*base, str(buono)], check=True)
        subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(buono), "-an", "-c", "copy", str(muto)], check=True)
        tronco.write_bytes(buono.read_bytes()[:buono.stat().st_size // 2])
        firma = buono.stat()
        self.assertEqual([peso.analizza(str(p))["difetto"] for p in (buono, tronco, muto)], ["", "incompleto", "muto"])
        esito = peso.analizza(str(buono))
        from core import coordinatore
        stop = threading.Event()
        with patch.object(peso, "in_affanno", return_value=False):
            self.assertEqual(peso.analizza(str(buono), stop, coordinatore.RitmoAnalisi(stop, True)), esito)
        self.assertAlmostEqual(esito["medio"], firma.st_size * 8 / 40 / 1e6, delta=.3)
        self.assertEqual((buono.stat().st_mtime_ns, buono.stat().st_size), (firma.st_mtime_ns, firma.st_size))
        fermo = threading.Event()
        fermo.set()
        self.assertIsNone(peso.analizza(str(buono), fermo))


class QuandoLavora(Base):
    def test_il_pc_puo_andare_a_dormire(self):
        """Late at night it finishes the current file and lets the PC switch off."""
        impostazioni.imposta("notte", "Spegni")
        with patch.object(compiti.time, "localtime", return_value=SimpleNamespace(tm_hour=2, tm_min=0)), patch("core.pc.secondi_inattivo") as fermo:
            fermo.return_value = 21 * 60
            self.assertTrue(compiti.sta_per_riposare())
            fermo.return_value = 60
            self.assertFalse(compiti.sta_per_riposare())


if __name__ == "__main__":
    unittest.main()
