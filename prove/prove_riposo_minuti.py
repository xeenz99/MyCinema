"""Riposo automatico: minuti personalizzati."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import impostazioni, streaming, ui_web_pagine  # noqa: E402


class ProveRiposoMinuti(unittest.TestCase):
    def test_minuti(self):
        f = ui_web_pagine.minuti_riposo
        self.assertEqual([f("45 min"), f("45"), f(720), f("1 min")], [45, 45, 720, 1])
        self.assertEqual([f("0"), f("721"), f("tanti"), f(""), f(None)], [None] * 5)

    def test_imposta(self):
        salvati, applicati = {}, []
        with patch.object(impostazioni, "imposta", side_effect=lambda k, v: salvati.update({k: v})), \
             patch.object(streaming, "imposta_riposo", side_effect=applicati.append), \
             patch("threading.Thread", side_effect=lambda target, daemon: SimpleNamespace(start=target)):
            P = ui_web_pagine.Pagine
            self.assertTrue(P.a_imposta(None, {"chiave": "riposo_min", "valore": " 45 "})["ok"])
            self.assertEqual((salvati["riposo_min"], applicati[-1]), ("45 min", 45))
            self.assertTrue(P.a_imposta(None, {"chiave": "riposo_min", "valore": "Mai"})["ok"])
            self.assertEqual((salvati["riposo_min"], applicati[-1]), ("Mai", 0))
            self.assertFalse(P.a_imposta(None, {"chiave": "riposo_min", "valore": "9999"})["ok"])
            self.assertEqual(salvati["riposo_min"], "Mai")


if __name__ == "__main__":
    unittest.main()
