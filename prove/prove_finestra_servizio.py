"""The hidden service window: never shown instead of the real one, never able to leave the program half closed."""
import ast
import subprocess
import sys
import unittest
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))
from core import ui_web  # noqa: E402

T = ui_web.TITOLO_FINESTRA


class SceltaFinestra(unittest.TestCase):
    def test_hidden_or_own_window_is_never_chosen(self):
        self.assertIsNone(ui_web.scegli_finestra([(1, 50, False, T), (2, 10, True, T)], T, 50, 10))

    def test_window_of_the_graphics_process_wins(self):
        finestre = [(1, 10, True, T), (2, 77, True, T), (3, 50, True, "Other"), (4, 50, True, T)]
        self.assertEqual(ui_web.scegli_finestra(finestre, T, 50, 10), 4)

    def test_child_process_window_is_accepted(self):
        self.assertEqual(ui_web.scegli_finestra([(2, 77, True, T)], T, 50, 10), 2)


class FinestraDiServizio(unittest.TestCase):
    def setUp(self):
        albero = ast.parse((RADICE / "MyCinema.py").read_text(encoding="utf-8"))
        app = next(n for n in albero.body if isinstance(n, ast.ClassDef) and n.name == "App")
        self.metodi = {n.name: ast.unparse(n) for n in app.body if isinstance(n, ast.FunctionDef)}

    def test_title_differs_and_close_only_hides(self):
        self.assertNotIn("self.title(APP)", self.metodi["__init__"])
        self.assertIn("self.protocol('WM_DELETE_WINDOW', self.withdraw)", self.metodi["__init__"])

    def test_tray_icon_goes_away_with_the_loop(self):
        corpo = self.metodi["destroy"]
        self.assertLess(corpo.index("self.icona.chiudi()"), corpo.index("super().destroy()"))


class UscitaCompleta(unittest.TestCase):
    def processo(self, attesa, lavoro):
        codice = ("import sys, threading, time; sys.path.insert(0, sys.argv[1]); from core import ciclo_vita\n"
                  f"threading.Thread(target=time.sleep, args=({lavoro},)).start()\nciclo_vita.esci_entro({attesa})")
        return subprocess.run([sys.executable, "-c", codice, str(RADICE)], timeout=20, capture_output=True, text=True)

    def test_a_stuck_job_does_not_keep_the_program_alive(self):
        esito = self.processo(0.5, 60)
        self.assertEqual(esito.returncode, 0)
        self.assertIn("ancora in memoria", esito.stderr)

    def test_a_normal_exit_is_not_forced(self):
        self.assertNotIn("ancora in memoria", self.processo(15, 0).stderr)


if __name__ == "__main__":
    unittest.main()
