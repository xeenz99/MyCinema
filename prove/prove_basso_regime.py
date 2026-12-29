"""Mentre guardi: lavori a basso regime (o in pausa), copia sul telefono piano."""
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import coordinatore, impostazioni  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._env = patch.dict(os.environ, {"LOCALAPPDATA": self.tmp.name})
        self._env.start()
        impostazioni._cache.update({"firma": None, "dati": None})

    def tearDown(self):
        self._env.stop()
        self.tmp.cleanup()


class ProveCoordinatore(Base):
    def test_analisi_solo_ffmpeg_e_ritmo_positivo(self):
        from core import peso
        stop = threading.Event()
        ritmo = coordinatore.RitmoAnalisi(stop)
        comando = ["ffmpeg", "-threads", "2", "-i", "video"]
        with patch.object(peso, "in_affanno", return_value=False), patch.object(coordinatore, "_pressione_cpu", return_value=.2):
            self.assertEqual(ritmo.comando(comando), comando)
            ritmo.guardando = True
            self.assertEqual(ritmo.comando(comando), ["ffmpeg", "-threads", "2", "-readrate", "12", "-i", "video"])
            with patch.object(coordinatore, "_pressione_cpu", return_value=.95):
                self.assertEqual(ritmo.comando(comando), ["ffmpeg", "-threads", "1", "-readrate", "4", "-i", "video"])
            self.assertEqual(ritmo.comando(["ffprobe", "video"]), ["ffprobe", "video"])
            self.assertEqual(comando, ["ffmpeg", "-threads", "2", "-i", "video"])

    def test_analisi_cambio_priorita_senza_riavvio_e_stop_esplicito(self):
        import subprocess
        stop = threading.Event()
        ritmo = coordinatore.RitmoAnalisi(stop)
        p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        self.addCleanup(lambda: p.kill() if p.poll() is None else None)
        cambi = []
        pronto = threading.Event()

        def priorita(proc, bassa):
            cambi.append(bassa)
            pronto.set()

        with patch.object(ritmo, "pressione", side_effect=lambda: ritmo.guardando), patch.object(ritmo, "priorita_processo", side_effect=priorita):
            with coordinatore.sorveglia_analisi(p, stop, ritmo):
                self.assertTrue(pronto.wait(3))
                pronto.clear()
                ritmo.guardando = True
                self.assertTrue(pronto.wait(3))
                self.assertEqual(cambi, [False, True])
                self.assertIsNone(p.poll())
                stop.set()
                p.wait(3)
            self.assertIsNotNone(p.poll())

    def test_basso_regime_non_blocca(self):
        app = SimpleNamespace(guardando=True, pagine={})
        with patch.object(coordinatore, "lavori_pesanti", return_value=[]):
            self.assertEqual(coordinatore.occupato(app, ignora="Raccolta"), "")
            impostazioni.imposta("mentre_guardi", "pausa")
            self.assertEqual(coordinatore.occupato(app, ignora="Raccolta"), "stai guardando qualcosa")

    def test_un_lavoro_pesante_alla_volta_resta(self):
        app = SimpleNamespace(guardando=True, pagine={})
        with patch.object(coordinatore, "lavori_pesanti", return_value=["Backup: copio"]):
            self.assertEqual(coordinatore.occupato(app, ignora="Raccolta"), "Backup: copio")

    def test_lavoro_scaduto_segnalato_una_sola_volta(self):
        limite = coordinatore.BLOCCATO_DOPO_S
        lavori = [{"testo": "Backup: lento", "inizio": 0}, {"testo": "Telefono", "inizio": 1}]
        with patch.object(coordinatore.attivita, "adesso", return_value=(lavori, [])), \
                patch.object(coordinatore, "_segnalati", set()), patch("time.time", return_value=limite + 1), \
                self.assertLogs(level="WARNING") as registro:
            for _ in range(2):
                self.assertEqual(coordinatore.lavori_pesanti(), ["Telefono"])
        self.assertEqual(len(registro.records), 1)

    def test_modalita_sfondo_fallita_non_falsifica_annidamento(self):
        import ctypes
        from unittest.mock import Mock, call
        from core import attivita

        for primo_esito in (False, OSError("simulated priority failure")):
            with self.subTest(primo_esito=primo_esito):
                k = Mock()
                k.GetCurrentThread.return_value = 123
                k.SetThreadPriority.side_effect = [primo_esito, True, True]
                with (patch.object(ctypes, "windll", SimpleNamespace(kernel32=k), create=True),
                      patch.object(os, "name", "nt"),
                      patch.object(attivita, "_locale", threading.local())):
                    with attivita.lavoro("Telefono: failed begin"):
                        self.assertEqual(getattr(attivita._locale, "livello", 0), 0)
                    with attivita.lavoro("Telefono: retry"):
                        self.assertEqual(attivita._locale.livello, 1)
                        with attivita.lavoro("Telefono: nested transfer"):
                            self.assertEqual(attivita._locale.livello, 2)
                        self.assertEqual(attivita._locale.livello, 1)
                    self.assertEqual(attivita._locale.livello, 0)
                    self.assertEqual(k.SetThreadPriority.call_args_list, [
                        call(123, attivita._SFONDO_INIZIO),
                        call(123, attivita._SFONDO_INIZIO),
                        call(123, attivita._SFONDO_FINE),
                    ])

    def test_raccolta_in_sfondo_solo_mentre_giochi(self):
        """It paces itself block by block: only a game puts it at the lowest priority, and only while it lasts."""
        import ctypes
        from unittest.mock import Mock
        from core import attivita, peso
        k = Mock()
        k.SetThreadPriority.return_value = True
        app = SimpleNamespace(guardando=False, gioco=False)
        modi = lambda: [c.args[1] for c in k.SetThreadPriority.call_args_list]   # noqa: E731
        with patch.object(ctypes, "windll", SimpleNamespace(kernel32=k), create=True), patch.object(attivita, "_locale", threading.local()), \
                patch.object(coordinatore, "_disco_windows", return_value=None):
            r = coordinatore.RitmoRaccolta("a", "b", app)
            with patch.object(os, "name", "nt"), attivita.lavoro("Raccolta: prova"):
                self.assertTrue(r.prima())
                self.assertEqual(modi(), [])
                app.gioco = True
                self.assertTrue(r.prima() and r.prima())
                self.assertEqual(modi(), [attivita._SFONDO_INIZIO])
            self.assertEqual(modi(), [attivita._SFONDO_INIZIO, attivita._SFONDO_FINE])   # never left behind
        # Persistent reader pressure must produce short positive blocks, not a
        # five-second wait loop that starves Collection on every iteration.
        app.gioco, app.guardando, attese = False, True, []
        r.dormi = attese.append
        with patch.object(peso, "in_affanno", return_value=True):
            for _ in range(20):
                self.assertTrue(r.prima())
                self.assertEqual(r.dimensione_blocco(), r.BLOCCO_MIN)
        self.assertEqual(attese, [r.ATTESA_AFFANNO] * 20)
        with patch.object(peso, "in_affanno", return_value=False):
            self.assertTrue(r.prima())
            self.assertGreater(r.dimensione_blocco(), r.BLOCCO_MIN)

    def test_equilibrio_cpu_disco_e_recupero_senza_attesa_bloccante(self):
        from core import peso
        app = SimpleNamespace(guardando=True, gioco=False)
        clock = [1.0]
        with patch.object(coordinatore, "_disco_windows", return_value=None), \
             patch.object(coordinatore, "_pressione_cpu", side_effect=[.96, .20]) as cpu, \
             patch.object(peso, "in_affanno", return_value=False):
            r = coordinatore.RitmoRaccolta("a", "b", app)
            r.ora = lambda: clock[0]
            r.dormi = lambda _: self.fail("No extra sleep on block admission without player wait")
            r.completo, r.pressione = True, .15
            self.assertTrue(r.prima())
            self.assertEqual(r.dimensione_blocco(), 512*1024)
            self.assertTrue(r.prima())
            self.assertEqual(cpu.call_count, 1)
            clock[0] += 1.1
            self.assertTrue(r.prima())
            self.assertEqual(r.dimensione_blocco(), 4*1024*1024)
            r.pressione = .95
            self.assertEqual(r.dimensione_blocco(), 512*1024)
            r.pressione = .6
            self.assertEqual(r.dimensione_blocco(), 2*1024*1024)
            app.guardando = False
            self.assertTrue(r.prima())
            self.assertEqual(r.dimensione_blocco(), r.BLOCCO_MAX)

    def test_raccolta_rileva_visione_remota_prima_del_guardiano(self):
        from core import peso, riprese
        player = SimpleNamespace(in_uso=lambda: False)
        app = SimpleNamespace(guardando=False, gioco=False, ui=SimpleNamespace(_player=player))
        clock, visione = [10.0], [False]
        with (patch.object(player, "in_uso", side_effect=lambda: visione[0]) as live,
              patch.object(riprese, "in_uso", return_value=False),
              patch.object(coordinatore, "_disco_windows", return_value=None),
              patch.object(coordinatore, "_pressione_cpu", return_value=.95),
              patch.object(peso, "in_affanno", return_value=False)):
            r = coordinatore.RitmoRaccolta("a", "b", app)
            r.ora = lambda: clock[0]
            r.dormi = lambda _: self.fail("Adaptive mode must not wait for playback to end")
            self.assertTrue(r.prima())
            self.assertEqual(r.dimensione_blocco(), r.BLOCCO_MAX)
            self.assertEqual(live.call_count, 1)
            visione[0] = True
            clock[0] += .2
            self.assertTrue(r.prima())
            self.assertEqual(live.call_count, 1)
            clock[0] += .4
            self.assertTrue(r.prima())
            self.assertEqual(r.dimensione_blocco(), 512 * 1024)
            self.assertFalse(app.guardando)
            for _ in range(10):
                self.assertTrue(r.prima())
                self.assertGreater(r.dimensione_blocco(), 0)
            self.assertEqual(live.call_count, 2)
            visione[0] = False
            clock[0] += .6
            self.assertTrue(r.prima())
            self.assertEqual(r.dimensione_blocco(), r.BLOCCO_MAX)
            self.assertEqual(live.call_count, 3)
            # Explicit Pause remains effective even before guardian refresh.
            visione[0] = True
            clock[0] += .6
            impostazioni.imposta("mentre_guardi", "pausa")
            r.stop = threading.Event()
            def ferma(secondi):
                self.assertEqual(secondi, .25)
                r.stop.set()
                return False
            r._attendi = ferma
            self.assertFalse(r.prima())

    def test_decodifica_rileva_sessione_remota_senza_polling_extra(self):
        from core import peso, riprese
        app = SimpleNamespace(guardando=False, gioco=False, ui=SimpleNamespace(_player=SimpleNamespace(in_uso=lambda: True)))
        ritmo = coordinatore.RitmoAnalisi(None, app=app)
        cmd = ["ffmpeg", "-threads", "2", "-i", "video"]
        with (patch.object(app.ui._player, "in_uso", return_value=True) as live,
              patch.object(riprese, "in_uso", return_value=False),
              patch.object(peso, "in_affanno", return_value=False),
              patch.object(coordinatore, "_pressione_cpu", return_value=.2),
              patch("time.monotonic", return_value=10.0)):
            self.assertEqual(ritmo.comando(cmd), ["ffmpeg", "-threads", "2", "-readrate", "12", "-i", "video"])
            self.assertTrue(ritmo.pressione())
            self.assertTrue(ritmo.pressione())
            self.assertEqual(live.call_count, 1)
            self.assertFalse(app.guardando)

    def test_limite_telefono(self):
        self.assertEqual(coordinatore.limite_telefono(SimpleNamespace(guardando=True)), coordinatore.VELOCITA_TELEFONO)
        self.assertIsNone(coordinatore.limite_telefono(SimpleNamespace(guardando=False)))


class ProveGioco(unittest.TestCase):
    def test_gioco_a_schermo_intero(self):
        from types import SimpleNamespace
        from core import coordinatore
        app = SimpleNamespace(guardando=False, gioco=True, pagine={})
        with patch.object(coordinatore, "lavori_pesanti", return_value=[]):
            self.assertEqual(coordinatore.occupato(app, ignora="Backup"), "c'è un gioco a schermo intero")
            with patch("core.raccolta.in_corso", return_value=False):
                self.assertEqual(coordinatore.occupato(app, ignora="Raccolta"), "")   # continua piano
            app.gioco = False
            self.assertEqual(coordinatore.occupato(app, ignora="Backup"), "")


class GiocoAppenaAperto(unittest.TestCase):
    """The guardian looks at the screen once a minute: a job already running must notice the game by itself."""
    def setUp(self):
        from core import pc
        self.ora, self.schermo, self.letture = [1000.0], [False], [0]

        def leggi():
            self.letture[0] += 1
            if self.schermo[0] is None:
                raise OSError("no desktop")
            return self.schermo[0]
        for t in (patch.dict(coordinatore._gioco, prossimo=0.0, fino=0.0), patch.object(time, "monotonic", lambda: self.ora[0]), patch.object(pc, "schermo_intero_attivo", leggi)):
            t.start()
            self.addCleanup(t.stop)
        self.app = SimpleNamespace(guardando=False, gioco=False)

    def test_entro_due_secondi_e_senza_leggere_di_continuo(self):
        for _ in range(50):
            self.assertFalse(coordinatore.in_gioco(self.app))
        self.assertEqual(self.letture[0], 1)
        self.schermo[0] = True
        self.ora[0] += coordinatore.OGNI_GIOCO_S
        self.assertTrue(coordinatore.in_gioco(self.app))
        self.assertEqual(self.letture[0], 2)

    def test_un_caricamento_non_fa_ripartire_i_lavori(self):
        self.schermo[0] = True
        self.assertTrue(coordinatore.in_gioco(self.app))
        self.schermo[0] = False
        self.ora[0] += coordinatore.CODA_GIOCO_S - 1
        self.assertTrue(coordinatore.in_gioco(self.app))
        self.ora[0] += 2
        self.assertFalse(coordinatore.in_gioco(self.app))

    def test_ammissione_backup_e_raccolta(self):
        with patch.object(coordinatore, "lavori_pesanti", return_value=[]), patch("core.raccolta.in_corso", return_value=False):
            self.assertEqual(coordinatore.occupato(self.app, ignora="Backup"), "")
            self.assertIsNone(coordinatore.limite_backup(self.app))
            self.schermo[0] = True
            self.ora[0] += 2
            self.assertEqual(coordinatore.occupato(self.app, ignora="Backup"), "c'è un gioco a schermo intero")
            self.assertEqual(coordinatore.occupato(self.app, ignora="Raccolta"), "")
            self.assertEqual(coordinatore.limite_backup(self.app), coordinatore.VELOCITA_BACKUP)
        self.assertTrue(coordinatore.RitmoAnalisi(None, app=self.app).pressione())

    def test_guardiano_e_schermo_non_leggibile(self):
        self.schermo[0] = None
        self.assertFalse(coordinatore.in_gioco(self.app))
        self.assertFalse(coordinatore.in_gioco(None))
        self.app.gioco = True   # what the guardian saw still counts
        self.assertTrue(coordinatore.in_gioco(self.app))


class ProveLavoroBloccato(unittest.TestCase):
    def test_lavoro_fermo_da_ore_non_blocca_gli_altri(self):
        from core import attivita, coordinatore
        adesso = time.time()
        voci = [{"testo": "Backup di MyCinema", "inizio": adesso - 3 * 3600},
                {"testo": "Telefono: copio", "inizio": adesso - 60}]
        with patch.object(attivita, "adesso", return_value=(voci, [])):
            self.assertEqual(coordinatore.lavori_pesanti(), ["Telefono: copio"])


if __name__ == "__main__":
    unittest.main()
