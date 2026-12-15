"""Titoli visti e poi cancellati: restano nelle sezioni come «Non più sul PC»."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import archivio, impostazioni  # noqa: E402


class ProveArchivio(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._env = patch.dict(os.environ, {"LOCALAPPDATA": self.tmp.name})
        self._env.start()
        impostazioni._cache.update({"firma": None, "dati": None})

    def tearDown(self):
        self._env.stop()
        self.tmp.cleanup()

    def test_ricorda_e_ritrova_dopo_la_cancellazione(self):
        s = {"nome": "Lost", "anime": False, "info": {"nome": "Lost", "anno": "2004", "immagine": "http://x/p.jpg",
                                                     "fonte": "tmdb", "id": 4607}}
        archivio.ricorda({"lost": archivio.scheda_serie(s, 121)}, {})
        dv = {"serie": {"lost": {"nome": "Lost", "episodi": {"1x1": "m", "1x2": "m"}},
                        "dark": {"nome": "Dark", "episodi": {"1x1": "m"}},
                        "vuota": {"nome": "Vuota", "episodi": {}}},
              "film": {"inception": {"nome": "Inception", "anno": 2010}}}
        serie, film = archivio.non_piu_sul_pc(dv, {"dark"}, set())
        self.assertEqual([x["chiave"] for x in serie], ["lost"])   # Dark è ancora sul PC, «Vuota» mai vista
        self.assertEqual((serie[0]["visti"], serie[0]["scheda"]["totale"], serie[0]["scheda"]["tmdb"]), (2, 121, 4607))
        self.assertEqual(film[0]["nome"], "Inception")
        self.assertIsNone(film[0]["scheda"])

    def test_non_perde_la_copertina_se_manca_una_volta(self):
        archivio.ricorda({}, {"inception": {"tipo": "film", "titolo": "Inception", "immagine": "http://x/i.jpg", "tmdb": 27205}})
        archivio.ricorda({}, {"inception": {"tipo": "film", "titolo": "Inception", "immagine": None, "tmdb": None}})
        self.assertEqual(archivio.carica()["film"]["inception"]["immagine"], "http://x/i.jpg")

    def test_completa_da_tmdb_e_non_ricerca_i_non_trovati(self):
        from core import tmdb
        film = [{"chiave": "inception", "nome": "Inception", "anno": 2010, "scheda": None},
                {"chiave": "boh", "nome": "Boh", "anno": None, "scheda": None}]
        trovato = {"id": 27205, "titolo": "Inception", "anno": "2010", "immagine": "http://x/i.jpg", "voto": 8.4, "trama": ""}
        with patch.object(tmdb, "attivo", return_value=True), \
             patch.object(tmdb, "cerca_film", side_effect=lambda t, a=None: trovato if t == "Inception" else None) as cf:
            self.assertTrue(archivio.completa_da_tmdb([], film, log=lambda *_: None))
            d = archivio.carica()
            self.assertEqual(d["film"]["inception"]["tmdb"], 27205)
            self.assertEqual(d["non_trovati"], ["boh"])
            film[0]["scheda"] = d["film"]["inception"]
            archivio.completa_da_tmdb([], film, log=lambda *_: None)
            self.assertEqual(cf.call_count, 2)   # «Boh» non viene cercato di nuovo

    def test_cerca_copertine_mancanti(self):
        from core import tmdb
        trovato = {"id": 1, "titolo": "Arrival", "anno": "2016", "immagine": "http://x/a.jpg", "voto": 8}
        with patch.object(tmdb, "attivo", return_value=True), \
             patch.object(tmdb, "cerca_film", return_value=trovato), \
             patch.object(tmdb, "cerca_serie", return_value=None) as cs:
            n = archivio.cerca_copertine([("film", "Arrival"), ("serie", "Boh"), ("serie", "Boh")], log=lambda *_: None)
            self.assertEqual(n, 1)
            self.assertEqual(archivio.carica()["film"]["arrival"]["immagine"], "http://x/a.jpg")
            archivio.cerca_copertine([("serie", "Boh")], log=lambda *_: None)
            self.assertEqual(cs.call_count, 1)   # non trovata: non la cerca di nuovo

    def test_comprimi_copertine_pesanti(self):
        from PIL import Image
        from core import media
        p = os.path.join(self.tmp.name, "sfondo.jpg")
        Image.effect_noise((2000, 1125), 60).convert("RGB").save(p, "JPEG", quality=100)
        prima = os.path.getsize(p)
        self.assertTrue(media.comprimi_immagine(p))
        self.assertLess(os.path.getsize(p), prima)
        with Image.open(p) as im:
            self.assertEqual(max(im.size), 1280)
        piccola = os.path.join(self.tmp.name, "piccola.jpg")
        Image.new("RGB", (100, 150), "red").save(piccola)
        self.assertFalse(media.comprimi_immagine(piccola))


if __name__ == "__main__":
    unittest.main()
