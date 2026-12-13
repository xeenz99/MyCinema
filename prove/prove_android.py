"""Prove dei timeout e dell'interruzione cooperativa dei comandi ADB."""
import os
import sys
import tempfile
import threading
import unittest
from unittest import mock

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(QUI))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="mycinema_android_")

from core import android


class ProcessoFinto:
    def __init__(self, *args, **kwargs):
        self.returncode = None
        self.terminato = False
        self.ucciso = False

    def communicate(self, timeout=None):
        if self.terminato or self.ucciso:
            self.returncode = -15 if self.terminato else -9
            return "", ""
        raise android.subprocess.TimeoutExpired("adb", timeout)

    def terminate(self):
        self.terminato = True

    def kill(self):
        self.ucciso = True


class ProveADB(unittest.TestCase):
    def test_interruzione_termina_il_processo_e_segnala_stop(self):
        stop = threading.Event()
        stop.set()
        processo = ProcessoFinto()
        with mock.patch.object(android.subprocess, "Popen", return_value=processo):
            with self.assertRaises(InterruptedError):
                android.esegui_comando(["adb", "push"], timeout=10, stop=stop)
        self.assertTrue(processo.terminato)
        self.assertFalse(processo.ucciso)

    def test_comando_completato_restituisce_output_e_codice(self):
        class Completato:
            returncode = 0
            def communicate(self, timeout=None):
                return "ok", ""
        processo = Completato()
        with mock.patch.object(android.subprocess, "Popen", return_value=processo):
            r = android.esegui_comando(["adb", "devices"], timeout=2)
        self.assertEqual(r.stdout, "ok")
        self.assertEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
