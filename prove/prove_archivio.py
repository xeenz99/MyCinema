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

    def test_tmdb_aggiorna_pubblicati_senza_perdere_modifiche_concorrenti(self):
        from core import tmdb
        iniziale = {"tipo": "anime", "titolo": "Serie", "tmdb": 7, "totale": 23,
                    "immagine": "vecchia", "identificazione_manuale": True}
        archivio.ricorda({"serie": iniziale}, {})

        def risposta(*args, **kw):
            archivio.aggiorna_generi({"serie": {"serie": (7, ["Animazione"])}})
            archivio.ricorda({"serie": dict(iniziale, immagine="contemporanea")},
                            {"film": {"titolo": "Film", "tmdb": 9}})
            return {"name": "Serie", "poster_path": "/tmdb.jpg", "number_of_episodes": 23,
                    "last_episode_to_air": {"air_date": "2026-01-01", "season_number": 1, "episode_number": 22},
                    "seasons": [{"season_number": 1, "episode_count": 23}]}

        con = [{"chiave": "serie", "nome": "Serie", "scheda": iniziale}]
        with patch.object(tmdb, "attivo", return_value=True), patch.object(tmdb, "chiama", side_effect=risposta):
            self.assertTrue(archivio.completa_da_tmdb(con, [], log=lambda *_: None))
        d = archivio.carica()
        scheda = d["serie"]["serie"]
        self.assertEqual((scheda["totale"], scheda["immagine"], scheda["generi"]),
                         (22, "contemporanea", ["Animazione"]))
        self.assertTrue(scheda["identificazione_manuale"])
        self.assertGreater(scheda["pubblicati_controllati"], 0)
        self.assertEqual(d["film"]["film"]["tmdb"], 9)

    def test_tmdb_obsoleto_non_sovrascrive_una_correzione_manuale(self):
        from core import tmdb
        iniziale = {"tipo": "serie", "titolo": "Serie", "tmdb": 7, "totale": 23}
        corretta = dict(iniziale, tmdb=8, totale=10, identificazione_manuale=True)
        archivio.ricorda({"serie": iniziale}, {})

        def risposta(*args, **kw):
            archivio.ricorda({"serie": corretta}, {})
            return {"name": "Serie vecchia", "number_of_episodes": 23}

        con = [{"chiave": "serie", "nome": "Serie", "scheda": iniziale}]
        with patch.object(tmdb, "attivo", return_value=True), patch.object(tmdb, "chiama", side_effect=risposta):
            self.assertFalse(archivio.completa_da_tmdb(con, [], log=lambda *_: None))
        self.assertEqual(archivio.carica()["serie"]["serie"], corretta)
        archivio.aggiorna_generi({"serie": {"serie": (7, ["Genere vecchio"])}})
        self.assertNotIn("generi", archivio.carica()["serie"]["serie"])
        archivio.aggiorna_generi({"serie": {"serie": (8, ["Genere corretto"])}})
        archivio.aggiorna_generi({"serie": {"serie": (8, ["Genere concorrente"])}})
        self.assertEqual(archivio.carica()["serie"]["serie"]["generi"], ["Genere corretto"])

    def test_copertina_non_trovata_non_blocca_un_titolo_arrivato_durante_la_ricerca(self):
        from core import tmdb
        nuova = {"tipo": "film", "titolo": "Film", "tmdb": 9, "immagine": "nuova"}

        def risposta(*args, **kw):
            archivio.ricorda({}, {"film": nuova})
            return None

        with patch.object(tmdb, "attivo", return_value=True), patch.object(tmdb, "cerca_film", side_effect=risposta):
            self.assertEqual(archivio.cerca_copertine([("film", "Film")], log=lambda *_: None), 0)
        d = archivio.carica()
        self.assertEqual(d["film"]["film"], nuova)
        self.assertNotIn("film", d["non_trovati"])

    def test_ricorda_snapshot_obsoleto_non_perde_le_schede_nuove(self):
        archivio.ricorda({}, {"film": {"titolo": "Film", "tmdb": 1, "immagine": "vecchia"}})
        prima = archivio.carica()
        archivio.ricorda({}, {"film": {"titolo": "Film", "tmdb": 1, "immagine": "nuova"}})
        archivio.ricorda({}, {"film": prima["film"]["film"], "altro": {"titolo": "Altro", "tmdb": 2}}, precedente=prima)
        d = archivio.carica()
        self.assertEqual(d["film"]["film"]["immagine"], "nuova")
        self.assertEqual(d["film"]["altro"]["tmdb"], 2)

    def test_copertina_serie_conta_solo_episodi_pubblicati(self):
        from core import tmdb
        r = {"name": "Serie", "poster_path": "/poster.jpg", "number_of_episodes": 23,
             "last_episode_to_air": {"air_date": "2026-01-01", "season_number": 1, "episode_number": 22},
             "seasons": [{"season_number": 1, "episode_count": 23}]}
        with patch.object(tmdb, "attivo", return_value=True), patch.object(tmdb, "cerca_serie", return_value=7), \
                patch.object(tmdb, "chiama", return_value=r):
            self.assertEqual(archivio.cerca_copertine([("serie", "Serie")], log=lambda *_: None), 1)
        self.assertEqual(archivio.carica()["serie"]["serie"]["totale"], 22)

    def test_archivio_edizione_esplicita_non_mostra_metadati_di_un_remake(self):
        from core import catalogo, tmdb
        nome = "Hunter × Hunter (1999)"
        k = catalogo.chiave(nome)
        errata = {"tipo": "anime", "titolo": "Hunter × Hunter", "anno": "2011",
                  "tmdb": 2011, "totale": 148, "immagine": "sbagliata"}
        archivio.ricorda({k: errata}, {})
        dv = {"serie": {k: {"nome": nome, "episodi": {"1x1": "manuale"}}}, "film": {}}
        serie, _ = archivio.non_piu_sul_pc(dv, set(), set())
        self.assertEqual([(v["nome"], v["visti"], v["scheda"]) for v in serie], [(nome, 1, None)])
        risposta = {"id": 2011, "name": "Hunter × Hunter", "first_air_date": "2011-01-01",
                    "poster_path": "/remake.jpg"}
        with patch.object(tmdb, "attivo", return_value=True), patch.object(tmdb, "chiama", return_value=risposta):
            self.assertFalse(archivio.completa_da_tmdb(serie, [], log=lambda *_: None))
        self.assertEqual(archivio.carica()["serie"][k], errata)  # preserve evidence; no silent rewrite

    def test_ricerca_archivio_non_memorizza_anno_errato_o_ignoto(self):
        from core import catalogo, tmdb
        nome = "Hunter × Hunter (1999)"
        k = catalogo.chiave(nome)
        voce = {"chiave": k, "nome": nome, "scheda": None}
        risposta = {"name": "Hunter × Hunter", "poster_path": "/poster.jpg", "number_of_episodes": 62,
                    "last_episode_to_air": {"air_date": "2001-01-01", "season_number": 1, "episode_number": 62},
                    "seasons": [{"season_number": 1, "episode_count": 62}]}
        with patch.object(tmdb, "attivo", return_value=True), patch.object(tmdb, "cerca_serie", return_value=1999), \
                patch.object(tmdb, "chiama") as dettagli:
            for anno in ("2011-01-01", ""):
                dettagli.return_value = dict(risposta, first_air_date=anno)
                self.assertFalse(archivio.completa_da_tmdb([voce], [], log=lambda *_: None))
                self.assertEqual(archivio.cerca_copertine([("serie", nome)], log=lambda *_: None), 0)
                self.assertNotIn(k, archivio.carica()["serie"])
                self.assertNotIn(k, archivio.carica()["non_trovati"])
            dettagli.return_value = dict(risposta, first_air_date="1999-01-01")
            self.assertTrue(archivio.completa_da_tmdb([voce], [], log=lambda *_: None))
            self.assertEqual(archivio.carica()["serie"][k]["anno"], "1999")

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
