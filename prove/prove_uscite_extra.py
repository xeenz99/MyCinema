"""Prove di regressione per i consigli della pagina Uscite."""
import datetime as dt
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import tmdb, visti, ui_web_pagine  # noqa: E402


def fra(g):
    return (dt.date.today() + dt.timedelta(days=g)).isoformat()


def chiama_base(percorso, *a, **k):
    if percorso == "/tv/on_the_air":
        return {"results": [{"id": 2, "popularity": 50}, {"id": 3, "popularity": 50}, {"id": 4, "popularity": 1}]} \
            if k.get("page") == 1 else {}
    if percorso.startswith("/tv/"):
        sid = int(percorso.split("/")[2])
        giorni = {1: 3, 2: 10, 3: 45, 4: 2}[sid]
        return {"name": f"Serie {sid}", "next_episode_to_air": {"air_date": fra(giorni), "season_number": 1,
                                                                 "episode_number": 1}}
    if percorso == "/movie/upcoming":
        return {"results": [{"id": 9, "title": "Film mio", "release_date": fra(4), "popularity": 9},
                            {"id": 8, "title": "Film nuovo", "release_date": fra(6), "popularity": 5}]} \
            if k.get("page") == 1 else {}
    return {}


class ProveUsciteExtra(unittest.TestCase):
    def test_calcolo(self):
        # ripristinata (era stata tolta riscrivendo il file): finestra di 30 giorni, soglia di popolarità,
        # titoli che hai esclusi, ordine per data
        lavori = SimpleNamespace(risultato=lambda k: {"serie": [{"id": 1}]} if k == "consigli" else None)
        pag = SimpleNamespace(lavori=lavori, _miei=lambda: (lambda tipo, i, t: "#/film/x" if i == 9 else None))
        with mock.patch.object(tmdb, "chiama", side_effect=chiama_base), \
             mock.patch.object(visti, "carica", return_value={"serie": {}, "film": {"x": {}}}):
            r = ui_web_pagine.Pagine._calcola_uscite_extra(pag, lambda *a, **k: None)
        nomi = [(v["titolo"], v["motivo"]) for v in r["voci"]]
        # 3 fuori dai 30 giorni, 4 poco popolare, «Film mio» ce l'hai già
        self.assertEqual(sorted(nomi), sorted([("Serie 1", "Consigliata per te"), ("Serie 2", "Popolare"),
                                               ("Film nuovo", "Al cinema")]))
        self.assertEqual([v["iso"] for v in r["voci"]], sorted(v["iso"] for v in r["voci"]))

    def test_altri_consigli_del_giorno_con_gli_stessi_filtri(self):
        """«Altri consigli» di un giorno (pagina 2 in poi): niente talk, reality, quotidiani; prima it/en."""
        giorno = fra(5)

        def det(sid, nome, lingua, generi=(), ep=3):
            return {"name": nome, "original_language": lingua, "genres": [{"id": g} for g in generi],
                    "next_episode_to_air": {"air_date": giorno, "season_number": 1, "episode_number": ep},
                    "poster_path": "/p.jpg", "overview": "", "vote_average": 7}
        dettagli = {11: det(11, "Talk show", "en", (10767,)), 12: det(12, "Reality", "en", (10764,)),
                    13: det(13, "Quotidiano", "ko", ep=994), 14: det(14, "Drama coreano", "ko", (18,)),
                    15: det(15, "Drama inglese", "en", (18,))}

        def chiama(percorso, **k):
            if percorso == "/discover/tv":
                return {"results": [{"id": i, "popularity": 100 - i} for i in dettagli], "total_pages": 1}
            if percorso.startswith("/tv/"):
                return dettagli[int(percorso.split("/")[-1])]
            if percorso == "/discover/movie":
                return {"results": [{"id": 50, "title": "Film al cinema", "original_language": "it",
                                     "popularity": 1}], "total_pages": 1}
            raise AssertionError(percorso)

        p = SimpleNamespace(dati=SimpleNamespace(_cache=lambda chiave, durata, fn: fn()),
                            _miei=lambda: (lambda *_: None), lavori=SimpleNamespace(risultato=lambda k: None))
        with mock.patch.object(tmdb, "attivo", return_value=True), \
             mock.patch.object(tmdb, "chiama", side_effect=chiama), \
             mock.patch.object(tmdb, "_anime", return_value=False), \
             mock.patch.object(visti, "carica", return_value={"serie": {}, "film": {}}), \
             mock.patch("core.da_vedere.contiene", return_value=False):
            r = ui_web_pagine.Pagine.p_uscite_giorno(p, {"data": [giorno], "pagina": ["2"]})
        titoli = [v["titolo"] for v in r["voci"]]
        self.assertEqual(set(titoli), {"Drama coreano", "Drama inglese", "Film al cinema"}, titoli)
        # profilo senza visti: italiano e inglese prima dello straniero, anche se meno popolari
        self.assertLess(titoli.index("Film al cinema"), titoli.index("Drama coreano"))
        self.assertLess(titoli.index("Drama inglese"), titoli.index("Drama coreano"))

    def _dettaglio(self, sid, nome, lingua="en", generi=(), episodio=12):
        return {
            "id": sid, "name": nome, "original_name": nome, "original_language": lingua,
            "first_air_date": "2020-01-01",
            "genres": [{"id": g, "name": str(g)} for g in generi],
            "next_episode_to_air": {
                "air_date": (dt.date.today() + dt.timedelta(days=2)).isoformat(),
                "season_number": 1, "episode_number": episodio, "name": "Prossimo episodio",
            },
            "poster_path": "/poster.jpg", "overview": "Trama di prova", "vote_average": 7.5,
        }

    def _calcola(self, serie, film=(), dati_visti=None):
        lavori = SimpleNamespace(risultato=lambda nome: {} if nome == "consigli" else None)
        pagina = SimpleNamespace(lavori=lavori, _miei=lambda: (lambda *_: False))
        dettagli = {x["id"]: x for x in serie}
        popolari = [{"id": x["id"], "popularity": x.get("popularity", 50),
                     "original_language": x.get("original_language", "en")} for x in serie]
        film_api = [{"id": x["id"], "title": x["title"], "original_title": x["title"],
                     "release_date": (dt.date.today() + dt.timedelta(days=3)).isoformat(),
                     "original_language": x.get("original_language", "en"),
                     "popularity": x.get("popularity", 50), "poster_path": "/film.jpg",
                     "overview": "Trama film", "vote_average": 7.0} for x in film]

        def chiama(percorso, **kwargs):
            if percorso == "/tv/on_the_air":
                return {"results": popolari if kwargs.get("page") == 1 else []}
            if percorso == "/discover/tv":
                return {"results": []}
            if percorso == "/movie/upcoming":
                return {"results": film_api if kwargs.get("page") == 1 else []}
            if percorso.startswith("/tv/"):
                return dettagli[int(percorso.split("/")[-1])]
            raise AssertionError(f"Chiamata TMDB inattesa: {percorso}")

        with mock.patch.object(tmdb, "chiama", side_effect=chiama), \
             mock.patch.object(tmdb, "_anime", return_value=False), \
             mock.patch.object(visti, "carica", return_value=dati_visti or {"serie": {}, "film": {}}):
            return ui_web_pagine.Pagine._calcola_uscite_extra(pagina, lambda *_: None)["voci"]

    def test_esclude_talk_news_reality_e_quotidiani_ma_include_drama(self):
        serie = [
            self._dettaglio(1, "Talk", generi=(10767,)),
            self._dettaglio(2, "News", generi=(10763,)),
            self._dettaglio(3, "Reality", generi=(10764,)),
            self._dettaglio(4, "Quotidiano", episodio=994),
            self._dettaglio(5, "Drama", generi=(18,), episodio=12),
        ]
        voci = self._calcola(serie)
        self.assertEqual([x["titolo"] for x in voci], ["Drama"])

    def test_profilo_nuovo_privilegia_italiano_e_inglese_tra_i_popolari(self):
        serie = [
            self._dettaglio(10, "Serie francese", "fr"),
            self._dettaglio(11, "Serie inglese", "en"),
            self._dettaglio(12, "Serie italiana", "it"),
        ]
        for x, pop in zip(serie, (100, 20, 50)):
            x["popularity"] = pop
        film = [
            {"id": 20, "title": "Film francese", "original_language": "fr", "popularity": 100},
            {"id": 21, "title": "Film italiano", "original_language": "it", "popularity": 10},
            {"id": 22, "title": "Film inglese", "original_language": "en", "popularity": 50},
        ]
        voci = self._calcola(serie, film)
        nomi_serie = [x["titolo"] for x in voci if x["tipo"] == "serie"]
        nomi_film = [x["titolo"] for x in voci if x["tipo"] == "film"]
        self.assertEqual(nomi_serie, ["Serie italiana", "Serie inglese", "Serie francese"])
        self.assertEqual(nomi_film, ["Film inglese", "Film italiano", "Film francese"])
        self.assertTrue(all("_priorita_lingua" not in x for x in voci))

    def test_profilo_con_visti_mantiene_ordine_di_popolarita(self):
        serie = [
            self._dettaglio(30, "Serie francese", "fr"),
            self._dettaglio(31, "Serie italiana", "it"),
            self._dettaglio(32, "Serie inglese", "en"),
        ]
        for x, pop in zip(serie, (100, 50, 20)):
            x["popularity"] = pop
        visti_esistenti = {"serie": {"una-serie": {"episodi": {"1x1": "manuale"}}},
                           "film": {"un-film": {"data": "manuale"}}}
        voci = self._calcola(serie, dati_visti=visti_esistenti)
        self.assertEqual([x["titolo"] for x in voci], ["Serie francese", "Serie italiana", "Serie inglese"])

    def test_spento(self):
        with mock.patch("core.impostazioni.carica", return_value={"uscite_extra": False}):
            self.assertEqual(ui_web_pagine.Pagine.p_uscite_extra(None, {}), {"attivo": False})


if __name__ == "__main__":
    unittest.main()
