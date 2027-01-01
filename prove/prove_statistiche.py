"""Prove sulle statistiche di visione basate sulle sessioni Playback Reporting."""
import datetime as dt
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import statistiche


class ProveStatistiche(unittest.TestCase):

    def test_lo_stesso_titolo_conta_una_volta(self):
        from unittest.mock import patch
        gruppi = {"1": {"principale": "L'attacco dei giganti", "nomi": ["L'attacco dei giganti", "Attack on Titan"]}}
        with patch("core.identificazioni.gruppi_serie", return_value=gruppi):
            self.assertEqual(statistiche.nomi_uniti([("Dan da Dan", 400), ("Attack on Titan", 1000), ("DAN DA DAN", 183), ("L'attacco dei giganti", 20), ("Film", 50)]),
                             [("L'attacco dei giganti", 1020), ("Dan da Dan", 583), ("Film", 50)])

    def test_il_sonno_del_pc_non_e_tempo_di_lavoro(self):
        import time
        from core.ui_web_pagine import Lavori
        lavori = Lavori()
        lavori._v["sigle"] = {"id": "op-1", "chiave": "sigle", "titolo": "Sigle", "testo": "", "inizio": time.time() - 3700, "fine": None, "esito": None, "frazione": None}
        lavori.pausa(3600)
        self.assertLess(lavori.elenco()[0]["da"], 110)

    def test_statistiche_web_scartano_cache_del_profilo_precedente(self):
        from types import SimpleNamespace
        from unittest.mock import Mock, patch
        from core.ui_web_pagine import Pagine
        lavori = SimpleNamespace(risultato=Mock(return_value={"cronologia": [{"titolo": "privato"}],
                                                                "_contesto_profilo": ("A", 1)}),
                                 in_corso=Mock(return_value=False))
        pagina = SimpleNamespace(lavori=lavori, _calcola_statistiche=Mock(), _copertine_cronologia=Mock())
        with patch("core.profili.contesto_attivo", return_value=("B", 2)):
            self.assertEqual(Pagine.p_statistiche(pagina, {}), {"pronta": False})
        pagina._calcola_statistiche.assert_called_once_with(silenzioso=True)
        pagina._copertine_cronologia.assert_not_called()

    def test_periodi_giornalieri_e_confronti_sono_calcolati_sui_secondi_reali(self):
        oggi = dt.date(2026, 12, 14)
        dati = [
            ("2026-12-14", 3600),
            ("2026-12-13", 1800),
            ("2026-12-08", 7200),
            ("2026-12-07", 900),
            ("2026-11-14", 5400),
            ("2026-12-15", 9999),
            ("data-non-valida", 600),
        ]
        r = statistiche.riepilogo_riproduzione(dati, oggi)
        self.assertEqual(r["minuti_oggi"], 60)
        self.assertEqual(r["minuti_7"], 210)
        self.assertEqual(r["minuti_7_precedenti"], 15)
        self.assertEqual(r["minuti_30"], 225)
        self.assertEqual(r["minuti_30_precedenti"], 90)
        self.assertEqual(len(r["per_giorno"]), 30)
        self.assertEqual(r["per_giorno"][-1], ("14/12", 60))
        self.assertEqual(len(r["per_mese"]), 6)
        self.assertTrue(r["disponibile"])

    def test_cronologia_normalizza_data_tipo_durata_e_campi_mancanti(self):
        righe = statistiche.normalizza_cronologia([
            ("2026-12-14T18:30:00Z", "Film di prova", "Movie", "Samsung S24", 3600),
            ("data-non-valida", None, "Episode", None, 90),
        ])
        self.assertEqual(righe[0]["titolo"], "Film di prova")
        self.assertEqual(righe[0]["tipo"], "Film")
        self.assertEqual(righe[0]["durata"], "1 h 00 min")
        self.assertEqual(righe[1]["tipo"], "Episodio")
        self.assertEqual(righe[1]["dispositivo"], "Dispositivo non indicato")
        self.assertEqual(righe[1]["durata"], "2 min")

    def test_riproduzioni_future_e_dati_non_validi_non_inquinano_i_periodi(self):
        oggi = dt.date(2026, 12, 14)
        r = statistiche.riepilogo_riproduzione([
            ("2026-12-15", 7200), ("non-una-data", 300), ("2026-12-14", -100)
        ], oggi)
        self.assertEqual(r["minuti_oggi"], 0)
        self.assertEqual(r["minuti_30"], 0)


if __name__ == "__main__":
    unittest.main()
