"""Prove tecniche beta.3: cache della data di aggiunta serie e messaggio installer."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.ui_web import Dati  # noqa: E402


class ProveAggiuntoSerie(unittest.TestCase):
    def _serie(self):
        return {
            "nome": "Serie test",
            "info": {},
            "locale": {1: {1: "episodio1.mkv", 2: "episodio2.mkv"}},
            "stagioni": {},
            "mancanti": 0,
            "n_visti": 0,
        }

    def test_home_riusa_aggiunto_e_invalida_solo_a_nuova_analisi(self):
        dati = Dati(None)
        analisi = [self._serie()]
        with patch("core.ui_web.os.path.isfile", return_value=True), \
             patch("core.ui_web.os.path.getmtime", side_effect=[100.0, 200.0, 300.0, 400.0]) as mtime:
            dati._prepara_aggiunti_serie(analisi)
            self.assertEqual(mtime.call_count, 2)
            prima = dati._serie_breve(analisi[0])
            seconda = dati._serie_breve(analisi[0])
            self.assertEqual(prima["aggiunto"], 200.0)
            self.assertEqual(seconda["aggiunto"], 200.0)
            dati._prepara_aggiunti_serie(analisi)
            self.assertEqual(mtime.call_count, 2, "la Home non deve ricontrollare gli episodi a ogni lettura")
            nuova_analisi = [self._serie()]
            dati._prepara_aggiunti_serie(nuova_analisi)
            self.assertEqual(mtime.call_count, 4, "una nuova analisi deve invalidare la cache")


class ProveMessaggioInstaller(unittest.TestCase):
    def test_messaggio_dopo_timeout_60_secondi(self):
        radice = Path(__file__).resolve().parent.parent
        testo = (radice / "installer" / "MyCinema.iss").read_text(encoding="utf-8")
        self.assertIn("Result := CustomMessage('CloseMyCinema');", testo)
        self.assertIn("italian.CloseMyCinema=Chiudi CineFresh dall'icona vicino all'orologio (tasto destro > Esci) e riprova.", testo)
        self.assertIn("english.CloseMyCinema=Close CineFresh from the system tray icon (right-click > Exit) and try again.", testo)
        self.assertNotIn("Attendi e riprova", testo)


if __name__ == "__main__":
    unittest.main()
