"""Film fermati sui titoli di coda: visti anche sotto il 90% di Jellyfin (titoli lunghi dei film)."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import streaming  # noqa: E402

MIN = 60


class ProveTitoliCoda(unittest.TestCase):
    def test_film_marvel_fermati_all_inizio_dei_titoli(self):
        # durate e titoli riconosciuti dal plugin sul PC dell'utente (14/12)
        self.assertTrue(streaming.film_finito(122 * MIN, 133.4 * MIN, 126.0 * MIN))    # Homecoming
        self.assertTrue(streaming.film_finito(113.9 * MIN, 124 * MIN, 114.5 * MIN))    # Far from Home
        self.assertTrue(streaming.film_finito(140 * MIN, 148.8 * MIN, 143.6 * MIN))    # No Way Home

    def test_film_lasciato_a_meta_non_e_visto(self):
        self.assertFalse(streaming.film_finito(70 * MIN, 133.4 * MIN, 126.0 * MIN))
        self.assertFalse(streaming.film_finito(110 * MIN, 133.4 * MIN, 126.0 * MIN))   # 82%: mai prima dell'85%

    def test_film_corto_senza_titoli_riconosciuti(self):
        self.assertTrue(streaming.film_finito(85 * MIN, 95 * MIN))       # 10 min alla fine (10,5%)
        self.assertFalse(streaming.film_finito(82 * MIN, 95 * MIN))      # 13 min = 13,7%: forse sta ancora guardando

    def test_senza_durata_vale_solo_il_plugin(self):
        self.assertTrue(streaming.film_finito(3000, 0, 3010))
        self.assertFalse(streaming.film_finito(2000, 0, 3010))

    def test_segna_solo_quelli_finiti(self):
        attivita = {"continua": [
            {"id": "a", "tipo": "film", "titolo": "Homecoming", "posizione_s": 122 * MIN, "durata_s": 133.4 * MIN},
            {"id": "b", "tipo": "film", "titolo": "Dune", "posizione_s": 40 * MIN, "durata_s": 155 * MIN},
            {"id": "c", "tipo": "episodio", "serie": "Dark", "titolo": "E1", "posizione_s": 2900, "durata_s": 3100},
        ]}
        coda = {"a": 126.0 * MIN, "b": 150 * MIN, "c": 2910}
        segnati = []
        with patch.object(streaming, "inizio_titoli_coda", side_effect=lambda i: coda[i]), \
             patch.object(streaming, "segna_visto", side_effect=lambda i: segnati.append(i) or True):
            self.assertEqual(streaming.visti_ai_titoli_di_coda(attivita, log=lambda *_: None), 2)
        self.assertEqual(segnati, ["a", "c"])


if __name__ == "__main__":
    unittest.main()
