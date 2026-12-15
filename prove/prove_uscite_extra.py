"""Prove di regressione per i consigli della pagina Uscite."""
import datetime as dt
import unittest
from types import SimpleNamespace
from unittest import mock

from core import tmdb, visti, ui_web_pagine


class ProveUsciteExtra(unittest.TestCase):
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
