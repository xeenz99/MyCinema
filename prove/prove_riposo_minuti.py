"""Riposo automatico: minuti personalizzati."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import impostazioni, pc, ui_web_pagine  # noqa: E402


class ProveRiposoMinuti(unittest.TestCase):
    def test_minuti(self):
        f = ui_web_pagine.minuti_riposo
        self.assertEqual([f("45 min"), f("45"), f(720), f("1 min")], [45, 45, 720, 1])
        self.assertEqual([f("0"), f("721"), f("tanti"), f(""), f(None)], [None] * 5)

    def test_imposta(self):
        salvati, applicati = {}, []
        with patch.object(impostazioni, "imposta", side_effect=lambda k, v: salvati.update({k: v})), \
             patch.object(pc, "imposta_riposo", side_effect=applicati.append), \
             patch("threading.Thread", side_effect=lambda target, daemon: SimpleNamespace(start=target)):
            P = ui_web_pagine.Pagine
            self.assertTrue(P.a_imposta(None, {"chiave": "riposo_min", "valore": " 45 "})["ok"])
            self.assertEqual((salvati["riposo_min"], applicati[-1]), ("45 min", 45))
            self.assertTrue(P.a_imposta(None, {"chiave": "riposo_min", "valore": "Mai"})["ok"])
            self.assertEqual((salvati["riposo_min"], applicati[-1]), ("Mai", 0))
            self.assertFalse(P.a_imposta(None, {"chiave": "riposo_min", "valore": "9999"})["ok"])
            self.assertEqual(salvati["riposo_min"], "Mai")

    def test_ogni_scelta_per_conto_suo(self):
        """What beta 37 tied together («as by day», «Never») becomes separate choices, with the same effect, when one is touched."""
        P = ui_web_pagine.Pagine
        for prima, chiave, valore, dopo, windows in (
                ({"notte": "Come di giorno", "sospendi_da_solo": True, "riposo_min": "45 min"}, "sospendi_da_solo", False,
                 {"notte": "Sospendi", "notte_min": "45 min", "sospendi_da_solo": False, "riposo_min": "45 min"}, [0]),
                ({"notte": "Come di giorno", "sospendi_da_solo": False, "riposo_min": "45 min"}, "sospendi_da_solo", True,
                 {"notte": "Resta acceso", "sospendi_da_solo": True, "riposo_min": "45 min"}, [45]),
                ({"notte": "Come di giorno", "riposo_min": "Mai"}, "sospendi_da_solo", True, {"notte": "Resta acceso", "sospendi_da_solo": True, "riposo_min": "30 min"}, [30]),
                ({"notte": "Spegni", "sospendi_da_solo": False, "riposo_min": "30 min"}, "riposo_min", "60 min",
                 {"notte": "Spegni", "sospendi_da_solo": False, "riposo_min": "60 min"}, [0]),
                ({"notte": "Sospendi", "riposo_min": "30 min"}, "notte", "Resta acceso", {"notte": "Resta acceso", "riposo_min": "30 min"}, [])):
            salvate, applicati = dict(prima), []
            with self.subTest(prima=prima, chiave=chiave), patch.object(impostazioni, "carica", lambda salvate=salvate: dict(salvate)), \
                 patch.object(impostazioni, "imposta", side_effect=lambda k, v, salvate=salvate: salvate.update({k: v})), \
                 patch.object(pc, "imposta_riposo", side_effect=applicati.append), \
                 patch("threading.Thread", side_effect=lambda target, daemon: SimpleNamespace(start=target)):
                mostrate = {o["chiave"]: o["valore"] for g in P._riposo(salvate).values() for o in g}
                self.assertNotIn(mostrate["notte"], ("Come di giorno",))
                self.assertNotEqual(mostrate["riposo_min"], "Mai")
                self.assertTrue(P.a_imposta(None, {"chiave": chiave, "valore": valore})["ok"])
                self.assertEqual((salvate, applicati), (dopo, windows))


if __name__ == "__main__":
    unittest.main()
