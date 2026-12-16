"""Disponibilità e visione si verificano separatamente, senza una libreria reale."""

import datetime
import unittest

from core import media
from core.ui_web import Dati


class ProveLocandine(unittest.TestCase):
    def test_dexter_84_assenti_e_12_disponibili_non_visti(self):
        locali = {1: {n: "campione" for n in range(1, 13)}}
        episodi = [{"season": st, "number": ep, "airdate": "2012-01-01"}
                   for st in range(1, 9) for ep in range(1, 13)]
        episodi += [episodi[-1], {"season": 9, "number": 1, "airdate": "2030-01-01"}]
        conf = media.confronta(locali, {"_embedded": {"episodes": episodi}}, datetime.date(2026, 1, 1))
        serie = {"nome": "Dexter", "locale": locali, "stagioni": conf}
        breve = Dati(None)._serie_breve(serie)
        self.assertEqual((breve["totale"], breve["mancanti"], breve["disponibili_da_vedere"]), (96, 84, 12))
        self.assertEqual(breve["da_vedere"], {"st": 1, "ep": 1})
        conf[1]["visti"] = [1, 1]
        conf[2]["visti"] = [3]
        breve = Dati(None)._serie_breve(serie)
        self.assertEqual((breve["visti"], breve["mancanti"], breve["disponibili_da_vedere"]), (2, 83, 11))

    def test_non_conta_speciali_futuri_doppioni_o_gia_visti(self):
        s = {"nome": "Serie", "locale": {0: {1: "extra"}, 1: {1: "primo"}},
             "stagioni": {0: {"mancano": [(2,)]},
                          1: {"mancano": [(1,), (2,), (2,), (3,), (4,)], "visti": [3], "arrivo": [(4,)]}}}
        breve = Dati(None)._serie_breve(s)
        self.assertEqual(breve["mancanti"], 1)
        self.assertEqual(breve["disponibili_da_vedere"], 1)


if __name__ == "__main__":
    unittest.main()
