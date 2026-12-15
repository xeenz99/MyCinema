"""I generi mostrati sono sempre in italiano (TMDB lascia alcuni generi delle serie in inglese, TVmaze tutti)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import generi  # noqa: E402


class ProveGeneri(unittest.TestCase):
    def test_generi_tmdb_e_tvmaze_tradotti(self):
        self.assertEqual(generi.lista_it(["Action & Adventure", "Dramma", "Sci-Fi & Fantasy", "War & Politics"]),
                         ["Azione e avventura", "Dramma", "Fantascienza e fantasy", "Guerra e politica"])
        self.assertEqual(generi.lista_it(["Drama", "Science-Fiction", "Comedy"]), ["Dramma", "Fantascienza", "Commedia"])

    def test_doppioni_tolti_e_limite(self):
        self.assertEqual(generi.lista_it(["Kids", "Children", "Family", "Mystery"], 2), ["Bambini", "Famiglia"])

    def test_sconosciuti_e_vuoti(self):
        self.assertEqual(generi.lista_it(["Giallo", "", None]), ["Giallo"])
        self.assertEqual(generi.lista_it(None), [])

    def test_le_pagine_usano_la_traduzione(self):
        radice = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for nome in ("ui_web.py", "ui_web_pagine.py"):
            with open(os.path.join(radice, "core", nome), encoding="utf-8") as f:
                testo = f.read()
            self.assertIn("_generi.lista_it(", testo, nome)
            self.assertNotIn('"generi": (i.get("generi") or [])', testo, nome)


if __name__ == "__main__":
    unittest.main()
