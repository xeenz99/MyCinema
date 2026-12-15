"""Pagina di un attore: solo ruoli veri (niente talk show o «sé stesso»), divisi fra protagonista e altri ruoli."""
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import tmdb  # noqa: E402


def film(id_, titolo, ordine, voti=1000, personaggio="Personaggio", generi=(28,)):
    return {"media_type": "movie", "id": id_, "title": titolo, "order": ordine, "vote_count": voti,
            "character": personaggio, "poster_path": f"/{id_}.jpg", "genre_ids": list(generi),
            "release_date": "2010-01-01", "popularity": 10}


def serie(id_, nome, episodi, personaggio="Personaggio", generi=(18,), popolarita=10, voti=500):
    return {"media_type": "tv", "id": id_, "name": nome, "episode_count": episodi, "vote_count": voti,
            "character": personaggio, "poster_path": f"/{id_}.jpg", "genre_ids": list(generi),
            "first_air_date": "2015-01-01", "popularity": popolarita}


CREDITI = {
    "cast": [
        # ospitate: popolarissime, tante puntate, ma non sono ruoli
        serie(1, "The Tonight Show Starring Jimmy Fallon", 7, "Self - Guest", (10767, 35), popolarita=900, voti=9000),
        serie(2, "Jimmy Kimmel Live!", 12, "Self", (10767,), popolarita=800, voti=9000),
        serie(3, "Un reality", 10, "Concorrente", (10764,)),
        film(4, "Documentario su di lui", 0, 50, "Himself", (99,)),
        # ruoli veri
        film(10, "Lo strappo", 0, 9000, "Turkish"),
        film(11, "Fast & Furious 7", 5, 12000, "Deckard Shaw"),       # importante ma non fra i primi tre
        film(12, "Crank", 0, 3000, "Chev Chelios"),
        film(13, "Cameo", 25, 800, "Uomo al bar"),
        film(14, "Mutiny", 0, 0, "Cole Reed"),                      # in uscita: nessun voto ancora
        serie(20, "Serie con lui fisso", 20, "Detective"),
        serie(21, "Serie con una comparsata", 2, "Cliente"),
        film(10, "Lo strappo", 0, 9000, "Turkish"),                 # doppione: una volta sola
        # crediti TMDB in cui non è davvero nel cast: comparsata non accreditata e spezzoni d'archivio
        film(40, "Fast & Furious 6", 30, 9000, "Deckard Shaw (uncredited)"),
        serie(41, "Conan O'Brien Must Go", 1, "Deckard Shaw (archive footage)", (35,), voti=200),
        # solo voce: è nel cast (doppiatori), ruolo scritto in italiano
        film(42, "Gnomeo & Giulietta", 3, 1500, "Tybalt (voice)", (16,)),
    ],
    "crew": [{"media_type": "movie", "id": 30, "title": "Diretto da lui", "job": "Director", "vote_count": 100,
              "poster_path": "/30.jpg", "release_date": "2020-01-01"},
             {"media_type": "movie", "id": 12, "title": "Crank", "job": "Director", "vote_count": 3000,
              "poster_path": "/12.jpg", "release_date": "2006-01-01"}],
}


def chiama_finta(percorso, **_):
    if percorso.endswith("/combined_credits"):
        return CREDITI
    if percorso == "/tv/21":
        return {"number_of_episodes": 6}
    if percorso.startswith("/tv/"):
        return {"number_of_episodes": 2}
    return {"id": 976, "name": "Jason Statham", "biography": "Attore.", "known_for_department": "Acting"}


class ProvePersona(unittest.TestCase):
    def setUp(self):
        with patch("core.tmdb.chiama", side_effect=chiama_finta):
            self.p = tmdb.persona(976)
        self.per_titolo = {t["titolo"]: t for t in self.p["titoli"]}

    def test_niente_talk_show_reality_o_se_stesso(self):
        for escluso in ("The Tonight Show Starring Jimmy Fallon", "Jimmy Kimmel Live!", "Un reality",
                        "Documentario su di lui"):
            self.assertNotIn(escluso, self.per_titolo)

    def test_niente_non_accreditati_ne_filmati_d_archivio(self):
        self.assertNotIn("Fast & Furious 6", self.per_titolo)
        self.assertNotIn("Conan O'Brien Must Go", self.per_titolo)
        self.assertIn("Gnomeo & Giulietta", self.per_titolo)        # la voce resta: è nel cast
        self.assertEqual(self.per_titolo["Gnomeo & Giulietta"]["ruolo"], "Tybalt (voce)")
        self.assertEqual(self.per_titolo["Gnomeo & Giulietta"]["parte"], "altro")

    def test_ricerca_veloce_senza_schede_delle_serie(self):
        chiamate = []
        def fake(percorso, **k):
            chiamate.append(percorso)
            return chiama_finta(percorso, **k)
        with patch("core.tmdb.chiama", side_effect=fake):
            breve = tmdb.persona(976, precisa=False)
        self.assertFalse([c for c in chiamate if c.startswith("/tv/")], chiamate)
        self.assertEqual({t["titolo"] for t in breve["titoli"]}, set(self.per_titolo))   # stessi titoli

    def test_niente_chiamate_per_serie_senza_locandina(self):
        dati = [dict(serie(300, "Senza locandina", 3), poster_path=None), serie(301, "Con locandina", 3)]
        chiamate = []
        def fake(percorso, **_):
            if percorso.endswith("/combined_credits"):
                return {"cast": dati, "crew": []}
            if percorso.startswith("/tv/"):
                chiamate.append(percorso)
                return {"number_of_episodes": 4}
            return {"id": 976, "name": "Attore"}
        with patch("core.tmdb.chiama", side_effect=fake):
            tmdb.persona(976)
        self.assertEqual(chiamate, ["/tv/301"])

    def test_protagonista_e_altri_ruoli(self):
        parti = {t: v["parte"] for t, v in self.per_titolo.items()}
        self.assertEqual(parti["Lo strappo"], "protagonista")
        self.assertEqual(parti["Crank"], "protagonista")          # attore e regista: vince protagonista
        self.assertEqual(parti["Mutiny"], "protagonista")
        self.assertEqual(parti["Serie con lui fisso"], "protagonista")
        self.assertEqual(parti["Fast & Furious 7"], "altro")
        self.assertEqual(parti["Cameo"], "altro")
        self.assertEqual(parti["Serie con una comparsata"], "altro")
        self.assertEqual(parti["Diretto da lui"], "regia")

    def test_niente_doppioni_e_i_piu_noti_prima(self):
        titoli = [t["titolo"] for t in self.p["titoli"]]
        self.assertEqual(titoli.count("Lo strappo"), 1)
        self.assertEqual(titoli[0], "Fast & Furious 7")           # più voti, non più «popolare» del momento
        self.assertEqual(titoli[-1], "Mutiny")

    
    def test_miniserie_sei_su_sei_protagonista_e_uno_su_sei_altro(self):
        dati = [serie(101, "Miniserie completa", 6), serie(102, "Comparsata breve", 1)]
        def fake(percorso, **_):
            if percorso.endswith("/combined_credits"):
                return {"cast": dati, "crew": []}
            if percorso == "/tv/101":
                return {"number_of_episodes": 6}
            if percorso == "/tv/102":
                return {"number_of_episodes": 6}
            return {"id": 976, "name": "Attore"}
        with patch("core.tmdb.chiama", side_effect=fake):
            persona = tmdb.persona(976)
        parti = {t["titolo"]: t["parte"] for t in persona["titoli"]}
        self.assertEqual(parti["Miniserie completa"], "protagonista")
        self.assertEqual(parti["Comparsata breve"], "altro")

    def test_chiamata_miniserie_fallita_usa_soglia_attuale(self):
        dati = [serie(103, "Serie sotto soglia", 6)]
        def fake(percorso, **_):
            if percorso.endswith("/combined_credits"):
                return {"cast": dati, "crew": []}
            if percorso == "/tv/103":
                raise OSError("rete non disponibile")
            return {"id": 976, "name": "Attore"}
        with patch("core.tmdb.chiama", side_effect=fake):
            persona = tmdb.persona(976)
        self.assertEqual(persona["titoli"][0]["parte"], "altro")

    def test_massimo_quindici_chiamate_alle_schede_serie(self):
        dati = [serie(200 + i, f"Serie {i}", 6, voti=1000 - i) for i in range(20)]
        chiamate = []
        def fake(percorso, **_):
            if percorso.endswith("/combined_credits"):
                return {"cast": dati, "crew": []}
            if percorso.startswith("/tv/"):
                chiamate.append(percorso)
                return {"number_of_episodes": 6}
            return {"id": 976, "name": "Attore"}
        with patch("core.tmdb.chiama", side_effect=fake):
            persona = tmdb.persona(976)
        self.assertEqual(len(chiamate), 15)
        self.assertEqual(chiamate, [f"/tv/{200+i}" for i in range(15)])
        parti = {t["titolo"]: t["parte"] for t in persona["titoli"]}
        for i in range(15):
            self.assertEqual(parti[f"Serie {i}"], "protagonista")
        for i in range(15, 20):
            self.assertEqual(parti[f"Serie {i}"], "altro")

    def test_pagina_divisa_in_gruppi(self):
        from core.ui_web_pagine import Pagine
        p = object.__new__(Pagine)
        p.dati = type("D", (), {"_cache": staticmethod(lambda chiave, durata, fn: fn())})()
        p._miei = lambda: (lambda tipo, id_, titolo: "#/film/x" if titolo == "Crank" else None)
        with patch("core.tmdb.chiama", side_effect=chiama_finta), patch("core.tmdb.attivo", return_value=True), \
                patch("core.da_vedere.contiene", return_value=False):
            d = Pagine.p_persona(p, {"id": ["976"]})
        self.assertEqual([g["titolo"] for g in d["gruppi"]], ["Da protagonista", "Altri ruoli", "Regia"])
        prot = [v["titolo"] for v in d["gruppi"][0]["voci"]]
        self.assertEqual(prot[0], "Crank")                         # quello che hai viene prima
        self.assertEqual(set(prot), {"Crank", "Lo strappo", "Mutiny", "Serie con lui fisso"})
        self.assertEqual([v["titolo"] for v in d["nella"]], ["Crank"])
        for g in d["gruppi"]:                                      # ogni titolo che non hai si apre e si aggiunge
            for v in g["voci"]:
                self.assertTrue(v.get("link") or (v.get("voce") and v["voce"]["tmdb_id"]), v)


if __name__ == "__main__":
    unittest.main()
