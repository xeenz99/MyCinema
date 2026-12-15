"""Uscite: anche serie e film che non hai (consigliati, popolari, al cinema)."""
import datetime as dt
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import tmdb, ui_web_pagine  # noqa: E402


def fra(g):
    return (dt.date.today() + dt.timedelta(days=g)).isoformat()


def chiama(percorso, *a, **k):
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
        lavori = SimpleNamespace(risultato=lambda k: {"serie": [{"id": 1}]} if k == "consigli" else None)
        pag = SimpleNamespace(lavori=lavori, _miei=lambda: (lambda tipo, i, t: "#/film/x" if i == 9 else None))
        with patch.object(tmdb, "chiama", side_effect=chiama):
            r = ui_web_pagine.Pagine._calcola_uscite_extra(pag, lambda *a, **k: None)
        nomi = [(v["titolo"], v["motivo"]) for v in r["voci"]]
        # 3 fuori dai 30 giorni, 4 poco popolare, «Film mio» ce l'hai già
        self.assertEqual(sorted(nomi), sorted([("Serie 1", "Consigliata per te"), ("Serie 2", "Popolare"),
                                               ("Film nuovo", "Al cinema")]))
        self.assertEqual([v["iso"] for v in r["voci"]], sorted(v["iso"] for v in r["voci"]))

    def test_spento(self):
        with patch("core.impostazioni.carica", return_value={"uscite_extra": False}):
            self.assertEqual(ui_web_pagine.Pagine.p_uscite_extra(None, {}), {"attivo": False})


if __name__ == "__main__":
    unittest.main()
