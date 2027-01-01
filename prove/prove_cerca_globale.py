"""Ricerca globale: attori e saghe divisi tra quello che hai e quello che manca."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import impostazioni, tmdb, ui_web_pagine  # noqa: E402

P = ui_web_pagine.Pagine


def film(i, titolo):
    return {"id": i, "titolo": titolo, "anno": "2017", "trama": "t", "immagine": None, "voto": 7, "anime": False,
            "tipo": "film", "url": None}


class ProveCercaGlobale(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._env = patch.dict(os.environ, {"LOCALAPPDATA": self.tmp.name})
        self._env.start()
        impostazioni._cache.update({"firma": None, "dati": None})
        serie = {"nome": "The Last of Us", "info": {"fonte": "tmdb", "id": 100088, "nome": "The Last of Us"}}
        arc = SimpleNamespace(analisi=[serie], film=[("Spider-Man Homecoming", 2017, "F:/h.mkv")])
        self.dati = SimpleNamespace(arc=lambda: arc, _id_serie=lambda s: "thelastofus",
                                    film_uniti=lambda: [(*f, [f]) for f in arc.film],
                                    _id_film=lambda t, a: "spidermanhomecoming2017",
                                    _cache=lambda chiave, durata, fn: fn())
        self.pag = SimpleNamespace(dati=self.dati)
        self.pag._miei = lambda: P._miei(self.pag)

    def tearDown(self):
        self._env.stop()
        self.tmp.cleanup()

    def cerca(self, risultato, persona=None):
        with patch.object(tmdb, "attivo", return_value=True), \
             patch.object(tmdb, "cerca_globale", return_value=risultato), \
             patch.object(tmdb, "persona", return_value=persona or {"titoli": []}), \
             patch("core.media.analizza_libreria", SimpleNamespace(film_info={"F:/h.mkv": {"id": 315635}})), \
             patch("core.da_vedere.contiene", return_value=False):
            return P.p_cerca(self.pag, {"q": ["spider"]})

    def test_saga_quanti_ne_hai(self):
        d = self.cerca({"persone": [], "titoli": [], "saghe": [{"id": 531241, "nome": "Spider-Man (MCU)", "sfondo": None,
                        "parti": [film(315635, "Spider-Man: Homecoming"), film(429617, "Far from Home"),
                                  film(634649, "No Way Home")]}]})
        s = d["saghe"][0]
        self.assertEqual(s["hai"], 1)
        self.assertEqual(s["parti"][0]["link"], "#/film/spidermanhomecoming2017")
        self.assertIsNone(s["parti"][1]["link"])
        self.assertEqual(s["parti"][1]["voce"]["tmdb_id"], 429617)

    def test_saga_film_visto_anche_se_cancellato(self):
        with patch("core.visti.carica", return_value={"film": {"spidermanfarfromhome": {"nome": "Far from Home"}},
                                                     "serie": {}}), \
             patch("core.catalogo.chiave", side_effect=lambda t: "".join(c for c in t.lower() if c.isalnum())):
            d = self.cerca({"persone": [], "titoli": [], "saghe": [{"id": 1, "nome": "S", "sfondo": None,
                            "parti": [film(429617, "Spider-Man: Far from Home"), film(634649, "No Way Home")]}]})
        self.assertEqual([x["visto"] for x in d["saghe"][0]["parti"]], [True, False])

    def test_attore_con_i_titoli_che_hai(self):
        persona = {"titoli": [{"tipo": "serie", "id": 100088, "titolo": "The Last of Us", "anno": "2023", "ruolo": "Joel",
                               "immagine": None, "voto": 8.6, "trama": "", "url": None},
                              {"tipo": "film", "id": 1, "titolo": "Gladiator II", "anno": "2024", "ruolo": "Marcus",
                               "immagine": None, "voto": 6.8, "trama": "", "url": None}]}
        d = self.cerca({"persone": [{"id": 1253360, "nome": "Pedro Pascal", "foto": None, "mestiere": "Acting"}],
                        "saghe": [], "titoli": []}, persona)
        p = d["persone"][0]
        self.assertEqual((p["mestiere"], p["totale"]), ("Attore", 2))
        self.assertEqual([t["titolo"] for t in p["nella"]], ["The Last of Us"])
        self.assertEqual(p["nella"][0]["link"], "#/serie/thelastofus")

    def test_titoli_online_solo_quelli_che_non_hai(self):
        d = self.cerca({"persone": [], "saghe": [], "titoli": [film(315635, "Spider-Man: Homecoming"),
                                                                film(9, "Spider-Man: Un nuovo universo")]})
        self.assertEqual([t["titolo"] for t in d["titoli"]], ["Spider-Man: Un nuovo universo"])

    def test_ricerca_anche_contenuti_archiviati(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node non disponibile")
        js = (Path(__file__).resolve().parent.parent / "ui_web" / "app.js").read_text(encoding="utf-8")
        ricerca = js[js.index("function norm("):js.index("async function paginaCerca")]
        script = ricerca + """
const assert = require("node:assert/strict");
const home = {anime: [], serie: [], film: [], ex: {anime: [
  {titolo: "Sakamoto Days", tipo: "anime", ex: true, visti: 22, totale: 22}
]}};
const risultati = cerca(titoliCercabili(home), "Sakamoto Days");
assert.equal(risultati.length, 1);
assert.equal(risultati[0].t.visti, 22);
assert.equal(risultati[0].t.ex, true);
"""
        risultato = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=15)
        self.assertEqual(risultato.returncode, 0, risultato.stderr)

    def test_risposta_di_ricerca_vecchia_non_sovrascrive_quella_corrente(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node non disponibile")
        js = (Path(__file__).resolve().parent.parent / "ui_web" / "app.js").read_text(encoding="utf-8")
        ricerca = js[js.index("function norm("):js.index("async function cercaOnline")]
        script = """
const assert = require("node:assert/strict");
const window = {};
const tr = (k,f) => f, esc = x => String(x), attendi = x => x, cardTitolo = t => t.titolo;
const HOME = {anime:[{titolo:"Sakamoto Days",tipo:"anime"},{titolo:"Death Note",tipo:"anime"}]};
const contenuto = {innerHTML:""};
const attese = [];
let pagina = "cerca";
const rotta = () => ({pagina});
const homeFresca = () => new Promise(ok => attese.push(ok));
const setTimeout = () => 1, clearTimeout = () => {};
""" + ricerca + """
(async () => {
  const prima = paginaCerca("Sakamoto");
  const seconda = paginaCerca("Death Note");
  attese[1](); await seconda;
  const risultato = contenuto.innerHTML;
  assert.match(risultato, /Death Note/);
  attese[0](); await prima;
  assert.equal(contenuto.innerHTML, risultato);
  const terza = paginaCerca("Sakamoto");
  pagina = "home";
  attese[2](); await terza;
  assert.equal(contenuto.innerHTML, risultato);
})().catch(e => { console.error(e); process.exitCode = 1; });
"""
        risultato = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=15)
        self.assertEqual(risultato.returncode, 0, risultato.stderr)

    def test_titoli_online_divisi_per_tipo_con_la_posizione_originale(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node non disponibile")
        js = (Path(__file__).resolve().parent.parent / "ui_web" / "app.js").read_text(encoding="utf-8")
        script = """
const assert = require("node:assert/strict");
const NOMI = {serie: 1, anime: 1, film: 1};
""" + js[js.index("function gruppiOnline("):js.index("async function cercaOnline")] + """
const t = ["serie", "film", "anime", "film", "documentario"].map((tipo, i) => ({tipo, titolo: "T" + i}));
const g = gruppiOnline(t);
assert.deepEqual(g.map(x => x.tipo), ["film", "anime", "serie"]);
assert.deepEqual(g.map(x => x.voci.map(v => v.i)), [[1, 3], [2], [0, 4]]);
assert(g.every(x => x.voci.every(v => t[v.i] === v.t)));
assert.deepEqual(gruppiOnline([t[1]]).map(x => x.tipo), ["film"]);
assert.deepEqual(gruppiOnline([]), []);
"""
        risultato = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=15)
        self.assertEqual(risultato.returncode, 0, risultato.stderr)

    def test_aggiunta_e_rimozione_da_ricerca_tramite_identita(self):
        from core import da_vedere
        voce = {"tipo": "serie", "nome": "Serie di prova", "tmdb_id": 42}
        self.assertTrue(P.a_lista_aggiungi(self.pag, {"voci": [voce]})["ok"])
        self.assertTrue(da_vedere.contiene(voce))
        self.assertEqual(P.p_da_recuperare(self.pag, {})["voci"][0]["ids"],
                         [da_vedere.chiave_voce(voce)])
        self.assertTrue(P.a_lista_togli(self.pag, {"voci": [voce]})["ok"])
        self.assertFalse(da_vedere.contiene(voce))
        self.assertEqual(P.p_da_recuperare(self.pag, {})["voci"], [])

    def test_senza_tmdb(self):
        with patch.object(tmdb, "attivo", return_value=False):
            self.assertEqual(P.p_cerca(self.pag, {"q": ["x"]}), {"tmdb": False})


class ErroriDiBattitura(unittest.TestCase):
    TITOLI = [("Interstellar", "movie", 1, 90), ("Interstellar Wars", "movie", 2, 1), ("Interceptor", "movie", 3, 20), ("Tom Hiddleston", "person", 4, 30), ("Tom Hardy", "person", 5, 60)]

    def tmdb(self, percorso, query="", **altro):
        """Like the real one: every word must match exactly, only the last one is completed."""
        *prime, ultima = query.lower().split()
        trovati = []
        for nome, tipo, ident, popolarita in self.TITOLI:
            parole = nome.lower().split()
            if all(p in parole for p in prime) and any(p.startswith(ultima) for p in parole):
                trovati.append({"id": ident, "media_type": tipo, "popularity": popolarita, "title" if tipo == "movie" else "name": nome, "poster_path": "/p", "profile_path": "/f"})
        if percorso == "/search/person":
            return {"results": [x for x in trovati if x["media_type"] == "person"]}
        return {"results": trovati if percorso == "/search/multi" else []}

    def test_trova_quello_che_si_voleva_scrivere(self):
        with patch.object(tmdb, "chiama", self.tmdb):
            r = tmdb.cerca_globale("interstelar")
            self.assertEqual((r["corretto"], [x["id"] for x in r["titoli"]]), ("Interstellar", [1, 2]))
            r = tmdb.cerca_globale("tom hidleston")
            self.assertEqual((r["corretto"], [x["id"] for x in r["persone"]]), ("Tom Hiddleston", [4]))
            for testo in ("interstellar", "zzzzzz", "tom", "x", ""):
                with self.subTest(testo):
                    self.assertNotIn("corretto", tmdb.cerca_globale(testo))


if __name__ == "__main__":
    unittest.main()
