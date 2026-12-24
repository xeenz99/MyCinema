"""Consigliati: pesi delle sorgenti, motivazioni, righe «Perché hai visto…», titoli scartati."""
import datetime as dt
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import impostazioni, media, tmdb, ui_web_pagine  # noqa: E402

OGGI = dt.date(2026, 12, 15)


def serie(visti, hai=10, mancano=0):
    return {"n_visti": visti, "stagioni": {1: {"hai": list(range(hai)), "_mancano_tutti": list(range(mancano))}}}


class ProvePesi(unittest.TestCase):
    def test_finita_di_recente_pesa_di_piu(self):
        finita = media.peso_serie(serie(10), ["2026-12-10"], OGGI)
        a_meta = media.peso_serie(serie(5), ["2026-12-10"], OGGI)
        mai = media.peso_serie(serie(0), [], OGGI)
        mollata = media.peso_serie(serie(2), ["2026-06-01"], OGGI)
        vecchia = media.peso_serie(serie(10), ["2024-01-01"], OGGI)
        self.assertGreater(finita, a_meta)
        self.assertGreater(a_meta, mai)
        self.assertGreater(finita, vecchia)
        self.assertLess(mollata, 1)
        self.assertLess(mai, 1)

    def test_death_note_un_episodio_non_risulta_vista(self):
        death_note = {"n_visti": 1, "info": {"stato": "In corso"},
                      "stagioni": {1: {"hai": [1], "visti": [1], "totale": 37,
                                       "_mancano_tutti": [(n, "", None) for n in range(2, 38)]}}}
        self.assertFalse(media._serie_vista_per_consigli(death_note))
        inizio_serie = {"n_visti": 1, "info": {"stato": "In corso"},
                        "stagioni": {1: {"hai": [1], "visti": [1], "totale": 1,
                                         "arrivo": [(n, "", None) for n in range(2, 11)]}}}
        self.assertFalse(media._serie_vista_per_consigli(inizio_serie))

        tre_episodi = dict(death_note, n_visti=3)
        self.assertTrue(media._serie_vista_per_consigli(tre_episodi))

        un_quarto = {"n_visti": 10, "info": {"stato": "In corso"},
                     "stagioni": {1: {"hai": list(range(1, 11)), "visti": list(range(1, 11)),
                                      "totale": 37, "_mancano_tutti": []}}}
        self.assertTrue(media._serie_vista_per_consigli(un_quarto))

        finita = {"n_visti": 37, "info": {"stato": "Conclusa"},
                  "stagioni": {1: {"hai": list(range(1, 38)), "visti": list(range(1, 38)),
                                   "totale": 37, "_mancano_tutti": []}}}
        self.assertTrue(media._serie_vista_per_consigli(finita))

    def test_prima_stagione_corta_serve_piu_di_un_episodio(self):
        def corta(visti, stato="In corso"):
            return {"n_visti": visti, "info": {"stato": stato},
                    "stagioni": {1: {"hai": [1, 2, 3, 4], "visti": list(range(1, visti + 1)), "totale": 4,
                                     "_mancano_tutti": []}}}
        self.assertFalse(media._serie_vista_per_consigli(corta(1)))   # 1 su 4 è il 25%, ma è un episodio solo
        self.assertTrue(media._serie_vista_per_consigli(corta(2)))
        self.assertFalse(media._serie_vista_per_consigli(corta(0)))
        cancellata = {"n_visti": 2, "info": {"stato": "Cancellata"},
                      "stagioni": {1: {"hai": [1, 2], "visti": [1, 2], "totale": 2, "_mancano_tutti": []}}}
        self.assertTrue(media._serie_vista_per_consigli(cancellata))
        una_su_due = {"n_visti": 1, "info": {"stato": "Cancellata"},
                      "stagioni": {1: {"hai": [1, 2], "visti": [1], "totale": 2, "_mancano_tutti": []}}}
        self.assertFalse(media._serie_vista_per_consigli(una_su_due))

    def test_serie_vista_senza_file_resta_vista(self):
        # finita e poi cancellata dal disco: gli episodi visti contano ancora
        tolta = {"n_visti": 20, "info": {"stato": "Conclusa"},
                 "stagioni": {1: {"hai": [], "visti": list(range(1, 21)), "totale": 20,
                                  "_mancano_tutti": [(n, "", None) for n in range(1, 21)]}}}
        self.assertTrue(media._serie_vista_per_consigli(tolta))

    def test_date_non_valide_ignorate(self):
        self.assertGreater(media.peso_serie(serie(10), ["manuale", "telefono"], OGGI), 1)

    def test_film(self):
        self.assertGreater(media.peso_film(True, "2026-12-14", OGGI), media.peso_film(True, "2025-01-01", OGGI))
        self.assertLess(media.peso_film(False), 1)


class ProveConsigliPesati(unittest.TestCase):
    def chiama(self, percorso, **k):
        if percorso.startswith("/genre/"):
            return {"genres": [{"id": 18, "name": "Dramma"}, {"id": 80, "name": "Crime"}]}
        dati = {"/tv/1/recommendations": [10, 11, 12, 13, 14], "/tv/2/recommendations": [11, 20, 21, 22, 1],
                "/movie/5/recommendations": [50, 51, 52, 53]}
        return {"results": [{"id": i, "name": f"S{i}", "title": f"F{i}", "overview": "trama", "vote_average": 7,
                             "genre_ids": [18], "popularity": i} for i in dati.get(percorso, [])]}

    def test_motivi_punteggio_righe(self):
        sorgenti = [{"tipo": "tv", "id": 1, "nome": "Dark", "peso": 4},
                    {"tipo": "tv", "id": 2, "nome": "Lost", "peso": 0.4},
                    {"tipo": "movie", "id": 5, "nome": "Dune", "peso": 2}]
        with patch.object(tmdb, "chiama", side_effect=self.chiama):
            out = tmdb.consigli_pesati(sorgenti, gia_visti={("tv", 1), ("tv", 2), ("movie", 5)})
        nomi = [v["nome"] for v in out["serie"]]
        self.assertEqual(nomi[0], "S11")                     # consigliato da entrambe
        self.assertNotIn("S1", nomi)                         # già visto
        s11 = out["serie"][0]
        self.assertEqual(s11["perche"], ["Dark", "Lost"])    # prima la sorgente più pesante
        self.assertEqual(s11["generi"], ["Dramma"])
        self.assertLess(nomi.index("S10"), nomi.index("S20"))   # Dark pesa più di Lost
        self.assertEqual([r["sorgente"] for r in out["righe"]], ["Dark", "Dune", "Lost"])
        self.assertEqual(out["righe"][1]["gruppo"], "film")


    def test_mai_vista_niente_perche_hai_visto(self):
        """Dexter scaricata ma mai iniziata: niente riga «Perché hai visto Dexter» né «hai visto» nei motivi."""
        sorgenti = [{"tipo": "tv", "id": 1, "nome": "Dark", "peso": 4, "visto": True},
                    {"tipo": "tv", "id": 2, "nome": "Dexter", "peso": 0.3, "visto": False},
                    {"tipo": "movie", "id": 5, "nome": "Dune", "peso": 2, "visto": True}]
        with patch.object(tmdb, "chiama", side_effect=self.chiama):
            out = tmdb.consigli_pesati(sorgenti, gia_visti={("tv", 1), ("tv", 2), ("movie", 5)})
        self.assertNotIn("Dexter", [r["sorgente"] for r in out["righe"]])
        s11 = next(v for v in out["serie"] if v["nome"] == "S11")   # consigliato da Dark e da Dexter
        self.assertEqual(s11["perche"], ["Dark"])
        self.assertEqual(s11["perche_libreria"], ["Dexter"])
        s20 = next(v for v in out["serie"] if v["nome"] == "S20")   # solo da Dexter
        self.assertEqual((s20["perche"], s20["perche_libreria"]), ([], ["Dexter"]))

    def test_una_serie_sola_non_riempie_la_pagina(self):
        """Walking Dead with a huge weight: the other watched titles still show up among the first ones."""
        def chiama(p, **k):
            if p.startswith("/genre/"):
                return {"genres": []}
            n = {"/tv/1/recommendations": 100, "/tv/2/recommendations": 200, "/tv/3/recommendations": 300}[p]
            return {"results": [{"id": n + i, "name": f"S{n + i}", "overview": "t", "vote_average": 7} for i in range(12)]}
        sorgenti = [{"tipo": "tv", "id": 1, "nome": "Zombi", "peso": 5}, {"tipo": "tv", "id": 2, "nome": "Dark", "peso": 2}, {"tipo": "tv", "id": 3, "nome": "Lost", "peso": 2}]
        with patch.object(tmdb, "chiama", side_effect=chiama):
            serie_ = tmdb.consigli_pesati(sorgenti)["serie"]
        primi = [v["perche"][0] for v in serie_[:6]]
        self.assertEqual((primi[0], set(primi), len(serie_)), ("Zombi", {"Zombi", "Dark", "Lost"}, 36))
        self.assertLessEqual(primi.count("Zombi"), 3)

    def test_anche_titoli_non_legati_ai_visti(self):
        chieste = []

        def chiama(p, **k):
            chieste.append((p, k.get("with_genres")))
            if p.startswith("/genre/"):
                return {"genres": [{"id": 18, "name": "Dramma"}]}
            n = 500 if p.startswith("/trending") else 700
            r = [{"id": n + i, "name": f"T{n + i}", "title": f"T{n + i}", "overview": "t", "poster_path": "/a.jpg", "genre_ids": [18]} for i in range(5)]
            return {"results": r + [{"id": 1, "name": "Gia vista", "overview": "t", "poster_path": "/a", "genre_ids": [18]}, {"id": 900, "name": "Talk", "overview": "t", "poster_path": "/a", "genre_ids": [10767]}]}
        miei = [{"chiave": f"tv:{i}", "nome": f"S{i}", "generi": ["Dramma"], "perche": ["Dark"]} for i in range(10, 16)]
        out = {"serie": list(miei), "anime": [], "film": [], "righe": []}
        with patch.object(tmdb, "chiama", side_effect=chiama):
            tmdb.aggiungi_altro(out, {("tv", 1)})
        motivi = [v.get("motivo") for v in out["serie"]]
        self.assertEqual(motivi[:6], [None, None, "tendenza", None, None, "votati"])
        self.assertEqual([v["chiave"] for v in out["serie"] if v in miei], [v["chiave"] for v in miei])   # none lost, same order
        chiavi = [v["chiave"] for v in out["serie"]]
        self.assertEqual((len(chiavi), "tv:1" in chiavi, "tv:900" in chiavi), (len(set(chiavi)), False, False))
        self.assertTrue(out["film"])
        self.assertIn(("/discover/tv", "18"), chieste)   # the top rated ones are looked for in the genres you like
        with patch.object(tmdb, "chiama", side_effect=RuntimeError("rete")):
            senza = {"serie": list(miei), "anime": [], "film": [], "righe": []}
            tmdb.aggiungi_altro(senza, set())
        self.assertEqual(senza["serie"], miei)

    def test_contano_anche_i_titoli_cancellati(self):
        visti_ = {"serie": {"dark": {"nome": "Dark", "episodi": {f"1x{i}": "2026-12-01" for i in range(1, 9)}}, "provata": {"nome": "Provata", "episodi": {"1x1": "manuale"}},
                            "ignota": {"nome": "Ignota", "episodi": {}}, "sulpc": {"nome": "Sul PC", "episodi": {"1x1": "manuale"}}},
                  "film": {"dune": {"nome": "Dune", "data": "2026-12-20"}}}
        schede = {"serie": {"dark": {"tmdb": 7, "titolo": "Dark", "totale": 8}, "provata": {"tmdb": "8", "titolo": "Provata", "totale": 10}, "sulpc": {"tmdb": 9}}, "film": {"dune": {"tmdb": 5, "titolo": "Dune"}}}
        gia = {("tv", 9)}
        with patch("core.archivio.carica", lambda: schede):
            out = media._visti_e_non_piu_sul_pc(visti_, gia)
        self.assertEqual([(x["tipo"], x["id"], x["visto"]) for x in out], [("tv", 7, True), ("tv", 8, False), ("movie", 5, True)])
        self.assertGreater(out[0]["peso"], 3)
        self.assertEqual(gia, {("tv", 9), ("tv", 7), ("tv", 8), ("movie", 5)})   # already seen: never suggested again


class ProveScartati(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._env = patch.dict(os.environ, {"LOCALAPPDATA": self.tmp.name})
        self._env.start()
        impostazioni._cache.update({"firma": None, "dati": None})

    def tearDown(self):
        self._env.stop()
        self.tmp.cleanup()

    def test_non_mi_interessa_e_rimetti(self):
        v = lambda n: {"nome": n, "chiave": f"tv:{n}", "tipo": "serie", "id": n, "trama": "t", "perche": ["Dark"]}
        risultato = {"serie": [v(1), v(2)], "anime": [], "film": [], "righe": [{"sorgente": "Dark", "gruppo": "serie",
                                                                              "voci": [v(1), v(2), v(3), v(4), v(5)]}]}
        pag = SimpleNamespace(dati=SimpleNamespace(arc=lambda: SimpleNamespace(analisi=[])),
                              lavori=SimpleNamespace(risultato=lambda k: risultato, in_corso=lambda k: False))
        P = ui_web_pagine.Pagine
        with patch("core.da_vedere.contiene", return_value=False):
            self.assertTrue(P.a_consigli_scarta(pag, {"chiave": "tv:1"})["ok"])
            d = P.p_consigliati(pag, {})
        self.assertEqual([c["titolo"] for c in d["consigli"]["serie"]], [2])
        self.assertEqual(len(d["righe"][0]["voci"]), 4)
        self.assertEqual(d["scartati"], 1)
        # A fresh provider snapshot still contains the dismissed title.
        risultato["serie"] = [v(2), v(1), v(3)]
        with patch("core.da_vedere.contiene", return_value=False):
            aggiornato = P.p_consigliati(pag, {})
            self.assertEqual([c["chiave"] for c in aggiornato["consigli"]["serie"]],
                             ["tv:2", "tv:3"])
            self.assertEqual(aggiornato["scartati"], 1)
        risultato["serie"] = [v(1), v(2)]
        P.a_consigli_ripristina(pag, {})
        with patch("core.da_vedere.contiene", return_value=False):
            self.assertEqual(len(P.p_consigliati(pag, {})["consigli"]["serie"]), 2)


if __name__ == "__main__":
    unittest.main()
