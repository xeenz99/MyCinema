"""Disponibilità e visione si verificano separatamente, senza una libreria reale."""

import datetime
import unittest
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from core import archivio, catalogo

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


    def test_sakamoto_ventidue_pubblicati_uno_annunciato(self):
        from core import tmdb
        oggi = datetime.date(2026, 12, 18)
        scheda = {"number_of_episodes": 23, "last_episode_to_air":
                  {"air_date": "2026-12-17", "season_number": 1, "episode_number": 22},
                  "seasons": [{"season_number": 1, "episode_count": 23}]}
        self.assertEqual(tmdb.episodi_pubblicati_per_stagione(scheda, oggi), {1: 22})
        scheda.pop("last_episode_to_air")
        self.assertIsNone(tmdb.episodi_pubblicati_per_stagione(scheda, oggi))

    def test_stato_personale_separato_dalla_produzione(self):
        from core.ui_web_pagine import Pagine
        dati = Dati(None)
        pag = SimpleNamespace(dati=dati)
        serie = {"nome": "Sakamoto Days", "trovata": True, "info": {"stato": "In corso"},
                 "locale": {1: {}}, "stagioni": {1: {"totale": 22, "visti": list(range(1, 23)),
                 "arrivo": [(23, "Annunciato", None)], "mancano": []}}}
        voce = Pagine._serie_mini(pag, serie)
        self.assertEqual((voce["visione"], voce["visti"], voce["totale"]), ("in_pari", 22, 22))
        serie["info"]["stato"] = "Conclusa"
        serie["stagioni"][1]["visti"].pop()
        self.assertEqual(Pagine._serie_mini(pag, serie)["visione"], "in_visione")
        serie["stagioni"][1]["visti"].append(22)
        self.assertEqual(Pagine._serie_mini(pag, serie)["visione"], "completata")
        serie["stagioni"][1]["visti"].clear()
        self.assertEqual(Pagine._serie_mini(pag, serie)["visione"], "non_iniziata")

    def test_sakamoto_days_storico_dopo_la_rimozione(self):
        chiave = catalogo.chiave("Sakamoto Days")
        scheda = {"nome": "Sakamoto Days", "tipo": "anime", "totale": 22}
        storico = {"serie": {chiave: {"nome": "Sakamoto Days", "episodi": {f"1x{i}": "m" for i in range(1, 10)}}}}
        with tempfile.TemporaryDirectory() as cartella, patch.object(
                archivio, "_file", return_value=str(Path(cartella) / "titoli.json")):
            archivio.ricorda({chiave: scheda}, {})
            archivio.ricorda({chiave: dict(scheda, totale=9)}, {})
            archivio_vuoto = SimpleNamespace(analisi=[], film=[])
            dati = Dati(None)
            ex = dati._non_piu_sul_pc(archivio_vuoto, [], {}, storico)["anime"][0]
            self.assertEqual((ex["visti"], ex["totale"], ex["episodi"], ex["mancanti"]), (9, 22, 0, 0))
            self.assertTrue(ex["ex"])
            self.assertEqual(len(storico["serie"][chiave]["episodi"]), 9)
            storico["serie"][chiave]["episodi"].update({f"1x{i}": "m" for i in range(10, 23)})
            ex = dati._non_piu_sul_pc(archivio_vuoto, [], {}, storico)["anime"][0]
            self.assertEqual(ex["visti"], ex["totale"])

    def test_stagione_rimossa_e_titolo_alternativo_conservano_lo_storico(self):
        serie = {"nome": "Sakamoto", "info": {"nome": "Sakamoto Days"}, "anime": True,
                 "locale": {2: {1: "campione"}}, "stagioni": {2: {"mancano": [], "hai": [1]}}}
        storico = {"serie": {catalogo.chiave("Sakamoto"): {"episodi": {"1x1": "m"}},
                             catalogo.chiave("Sakamoto Days"): {"episodi": {"1x1": "m", "1x2": "m"}}}}
        media.applica_visti([serie], storico)
        breve = Dati(None)._serie_breve(serie)
        self.assertEqual((breve["visti"], breve["totale"], breve["disponibili_da_vedere"]), (2, 3, 1))

    def test_storico_senza_totale_non_implica_completamento(self):
        senza_file = SimpleNamespace(analisi=[], film=[])
        storico = {"serie": {"titolo": {"nome": "Titolo", "episodi": {"1x1": "m"}}}}
        with patch.object(archivio, "carica", return_value={"serie": {"titolo": {"tipo": "serie"}}, "film": {}}):
            ex = Dati(None)._non_piu_sul_pc(senza_file, [], {}, storico)["serie"][0]
        self.assertEqual((ex["visti"], ex["totale"]), (1, 0))


if __name__ == "__main__":
    unittest.main()
