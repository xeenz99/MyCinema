"""Prove Blocco 20: dati server-side, normalizzazione e struttura della pagina Generi."""

import json
import os
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("LOCALAPPDATA", tempfile.mkdtemp(prefix="mycinema_generi_"))

from core.ui_web_pagine import Pagine  # noqa: E402
from core.ui_web import Dati  # noqa: E402


def dati_finti():
    return {
        "pronta": True,
        "serie": [{"id": "serie-pc", "tipo": "serie", "titolo": "Serie PC", "generi": ["Dramma", "Crime"],
                   "visti": 2, "totale": 8, "aggiunto": 100, "poster": None}],
        "anime": [{"id": "anime-pc", "tipo": "anime", "titolo": "Anime PC", "generi": ["Dramma"],
                   "visti": 8, "totale": 8, "aggiunto": 90, "poster": None}],
        "film": [{"id": "film-pc", "tipo": "film", "titolo": "Film PC", "generi": ["DRÁMMA"],
                  "visto": False, "aggiunto": 80, "poster": None}],
        "ex": {"serie": [{"id": "ex-serie", "tipo": "serie", "titolo": "Serie ex", "generi": ["Dramma"],
                          "ex": True, "visti": 4, "totale": 8}],
               "anime": [], "film": [{"id": "ex-film", "tipo": "film", "titolo": "Film ex",
                                       "generi": ["Dramma"], "ex": True, "visto": True}]},
    }


def pagina_finta():
    dati = SimpleNamespace(home=dati_finti, _cache=lambda _k, _s, fn: fn())
    p = Pagine(SimpleNamespace(), dati)
    p._miei = lambda: (lambda _tipo, _id, _titolo: None)
    return p


def prova_generi_locali_include_tipi_ed_ex_e_ignora_accenti():
    p = pagina_finta()
    with patch("core.tmdb.attivo", return_value=False), patch("core.tmdb.chiama") as chiamata:
        r = p.p_genere({"genere": ["dràmma"], "scoperta": ["0"]})
        chiamata.assert_not_called()
    titoli = {x["titolo"] for x in r["titoli"]}
    assert r["pronta"] and not r["tmdb"]
    assert titoli == {"Serie PC", "Anime PC", "Film PC", "Serie ex", "Film ex"}, titoli
    assert "Crime" in r["altri_generi"]
    return "serie, anime, film ed ex inclusi; confronto senza maiuscole/accenti"


def prova_generi_inglesi_trovati_col_nome_italiano():
    """Il chip mostra «Azione e avventura» (tradotto); i dati possono avere ancora «Action & Adventure»."""
    def home():
        d = dati_finti()
        d["serie"][0]["generi"] = ["Action & Adventure", "Drama"]
        return d
    p = pagina_finta()
    p.dati.home = home
    with patch("core.lingua.lingua_attiva", return_value="it"), \
         patch("core.tmdb.attivo", return_value=False):
        r = p.p_genere({"genere": ["Azione e avventura"], "scoperta": ["0"]})
    assert [x["titolo"] for x in r["titoli"]] == ["Serie PC"], r["titoli"]
    assert r["titoli"][0]["generi"] == ["Azione e avventura", "Dramma"]
    return "genere inglese di TMDB/TVmaze trovato e mostrato in italiano"


def prova_ricerca_genere_inglese_con_interfaccia_inglese():
    p = pagina_finta()
    def home():
        d = dati_finti()
        for tipo in ("serie", "anime", "film"):
            for voce in d[tipo]:
                voce["generi"] = []
            for voce in d["ex"][tipo]:
                voce["generi"] = []
        d["serie"][0]["generi"] = ["Drama"]
        return d
    p.dati.home = home
    with patch("core.lingua.lingua_attiva", return_value="en"), patch("core.tmdb.attivo", return_value=False):
        r = p.p_genere({"genere": ["Drama"], "scoperta": ["0"]})
    assert r["genere"] == "Drama"
    assert [x["titolo"] for x in r["titoli"]] == ["Serie PC"]
    assert r["titoli"][0]["generi"][0] == "Drama"
    return "filtro e nome genere funzionano in inglese"


def prova_ricerca_genere_accetta_entrambi_i_nomi_in_ogni_lingua():
    def home():
        d = dati_finti()
        for tipo in ("serie", "anime", "film"):
            for voce in d[tipo]:
                voce["generi"] = []
            for voce in d["ex"][tipo]:
                voce["generi"] = []
        d["serie"][0]["generi"] = ["Drama"]
        return d
    for lingua_ui, genere_cercato in (("it", "Drama"), ("it", "Dramma"),
                                      ("en", "Drama"), ("en", "Dramma")):
        p = pagina_finta()
        p.dati.home = home
        with patch("core.lingua.lingua_attiva", return_value=lingua_ui), \
             patch("core.tmdb.attivo", return_value=False):
            r = p.p_genere({"genere": [genere_cercato], "scoperta": ["0"]})
        assert [x["titolo"] for x in r["titoli"]] == ["Serie PC"], (lingua_ui, genere_cercato, r)
    return "nome inglese e italiano accettati sia con interfaccia italiana sia inglese"


def prova_generi_nella_lingua_attiva_nella_home_web():
    dati = Dati(SimpleNamespace())
    serie = {"nome": "Serie test", "locale": {1: {1: "episodio.mkv"}}, "stagioni": {},
             "info": {"generi": ["Drama"], "nome": "Serie test"}}
    with patch("core.lingua.lingua_attiva", return_value="en"):
        r = dati._serie_breve(serie)
    assert r["generi"] == ["Drama"], r["generi"]
    with patch("core.lingua.lingua_attiva", return_value="it"):
        r = dati._serie_breve(serie)
    assert r["generi"] == ["Dramma"], r["generi"]
    return "i generi restituiti dalla Home web seguono la lingua selezionata"


def prova_tutti_i_generi_disponibili_ai_filtri():
    """Tagliare l'elenco a 3 o 4 generi faceva sparire il titolo da filtri e pagina del genere."""
    generi = ["Drama", "Crime", "Mystery", "Western", "Horror"]
    serie = {"nome": "Serie test", "locale": {1: {1: "episodio.mkv"}}, "stagioni": {},
             "info": {"generi": generi, "nome": "Serie test"}}
    dati = Dati(SimpleNamespace())
    with patch("core.lingua.lingua_attiva", return_value="it"):
        r = dati._serie_breve(serie)
        f = dati._film_breve("Film test", 2020, "/assente/film.mkv", {"/assente/film.mkv": {"generi": generi}},
                             {"film": {}, "serie": {}})
    assert r["generi"] == f["generi"] == ["Dramma", "Crime", "Mistero", "Western", "Horror"], (r["generi"], f["generi"])
    return "serie e film conservano tutti i generi"


def prova_discover_server_side_senza_esporre_chiave():
    p = pagina_finta()
    def chiama(percorso, **_kw):
        if percorso == "/discover/movie":
            return {"results": [{"id": 901, "genre_ids": [18], "title": "Film da scoprire",
                                 "release_date": "2024-01-01", "poster_path": None}]}
        if percorso == "/discover/tv":
            return {"results": [{"id": 902, "genre_ids": [18], "name": "Serie da scoprire",
                                 "first_air_date": "2023-01-01", "poster_path": None}]}
        return {}
    with patch("core.tmdb.attivo", return_value=True), \
         patch("core.tmdb.generi", side_effect=lambda tipo: {18: "Dramma"}), \
         patch("core.tmdb.chiama", side_effect=chiama), \
         patch("core.tmdb._film", return_value={"id": 901, "titolo": "Film da scoprire", "anno": "2024",
             "trama": "Trama", "immagine": None, "voto": 7.5, "url": None}), \
         patch("core.tmdb._serie_breve", return_value={"id": 902, "nome": "Serie da scoprire", "anno": "2023",
             "trama": "Trama", "immagine": None, "voto": 8, "url": None}), \
         patch("core.tmdb._anime", return_value=False), \
         patch("core.visti.carica", return_value={"film": {}, "serie": {}}), \
         patch("core.visti.film_visto", return_value=False), \
         patch("core.da_vedere.contiene", return_value=False):
        r = p.p_genere({"genere": ["Dramma"], "scoperta": ["1"]})
    assert r["tmdb"] and len(r["scoperta"]) == 2, r
    assert {x["titolo"] for x in r["scoperta"]} == {"Film da scoprire", "Serie da scoprire"}
    assert all(x["voce"]["tmdb_id"] and x["link"] is None for x in r["scoperta"])
    assert "tmdb_chiave" not in json.dumps(r) and "api_key" not in json.dumps(r)
    return "discover movie/TV eseguito dal backend; card con ID TMDB e nessuna chiave nel JSON"


def prova_struttura_chip_filtri_e_assenza_tmdb_nel_javascript():
    with open(os.path.join(ROOT, "ui_web", "app.js"), encoding="utf-8") as f:
        js = f.read()
    with open(os.path.join(ROOT, "ui_web", "app.css"), encoding="utf-8") as f:
        css = f.read()
    with open(os.path.join(ROOT, "ui_web", "pagine.js"), encoding="utf-8") as f:
        pagine = f.read()
    assert 'href="#/genere/${encodeURIComponent(g)}"' in js
    assert 'tr("web.see_all_titles_for", "See all titles for {genre}")' in js
    assert "function filtraTitoliGenere(" in js and "data-genere-filtro" in js
    assert "data-genere-altro" in js and 'tr("web.genre_reset_filters", "Reset filters")' in js
    assert "metaTitolo(t)" in js and "metaTitolo(t)" in pagine
    assert "function paginaGenere(" in js and "aggiornaHashGenere" in js
    assert "genere-filtro-riga" in css and "overflow-x: auto" in css
    assert "button:focus-visible" in css and "min-height: 40px" in css
    assert "api.themoviedb.org" not in js and "tmdb_chiave" not in js and "api_key" not in js
    return "chip link, filtri URL/AND, layout scorrevole e nessuna chiave TMDB nel JS"


def main():
    prove = (prova_generi_locali_include_tipi_ed_ex_e_ignora_accenti, prova_generi_inglesi_trovati_col_nome_italiano,
             prova_ricerca_genere_inglese_con_interfaccia_inglese, prova_ricerca_genere_accetta_entrambi_i_nomi_in_ogni_lingua,
             prova_generi_nella_lingua_attiva_nella_home_web, prova_tutti_i_generi_disponibili_ai_filtri,
             prova_discover_server_side_senza_esporre_chiave,
             prova_struttura_chip_filtri_e_assenza_tmdb_nel_javascript)
    for fn in prove:
        print("OK", fn.__name__ + ":", fn())
    print(f"\n{len(prove)} prove Generi superate")


if __name__ == "__main__":
    main()
