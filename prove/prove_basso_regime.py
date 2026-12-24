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
        # The video had to wait for the disk: the copy steps aside, then goes on.
        app.gioco, app.guardando, attese = False, True, []
        r.dormi = attese.append
        with patch.object(peso, "in_affanno", side_effect=[True, True, False]):
            self.assertTrue(r.prima())
        self.assertEqual(len(attese), 2)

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
