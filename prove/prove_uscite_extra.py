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
        return {"results": [{"id": 2, "popularity": 50, "original_language": "en"},
                            {"id": 3, "popularity": 50, "original_language": "en"},
                            {"id": 4, "popularity": 1, "original_language": "en"}]} \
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
    def test_calendario_dati_gia_disponibili_non_attendono_la_rete(self):
        import shutil
        import subprocess
        from pathlib import Path
        node = shutil.which("node")
        if not node:
            self.skipTest("Node non disponibile")
        js = (Path(__file__).resolve().parents[1] / "ui_web" / "pagine.js").read_text(encoding="utf-8")
        a = js.index("async function giornoUscite(")
        b = js.index("let firmaUscite", a)
        script = """
const assert = require("node:assert/strict");
const LINGUA_WEB = "it", tr = (k,f) => f, esc = x => String(x), sxey = (s,e) => "S"+s+"E"+e;
const IC = {piu:"+",aggiorna:"+"}, miniPoster = () => "", bp = () => "<button></button>";
const $ = () => null, $$ = () => [];
let chiamate = 0, html = "";
const pagina = async () => { chiamate++; throw Error("rete non necessaria"); };
function apriModale(t, h) { html = h; }
""" + js[a:b] + """
(async () => {
  // La prima formattazione carica i dati ICU di Node: nella pagina il calendario
  // ha già formattato i giorni prima che l'utente apra il dettaglio.
  new Date("2026-12-18T12:00").toLocaleDateString("it-IT", {weekday:"long", day:"numeric", month:"long"});
  const inizio = performance.now();
  const apertura = giornoUscite("2026-12-18", [], true, [{titolo:"Titolo locale", link:"#/titolo/serie-42", tipo:"serie"}]);
  // La modale deve essere già visibile prima della risoluzione di qualsiasi promessa.
  assert.match(html,/Titolo locale/);
  assert.equal(chiamate,0);
  const durata = performance.now()-inizio;
  assert(durata < 1000, `Apertura locale: ${durata} ms`);
  await apertura;
  assert.equal(chiamate,0);
  console.log("Dati locali visualizzati in", Math.round(performance.now()-inizio), "ms");
})().catch(e=>{console.error(e);process.exitCode=1;});
"""
        risultato = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=15)
        self.assertEqual(risultato.returncode, 0, risultato.stderr)

    def test_richieste_insieme(self):
        """Dozens of series one after the other kept the calendar waiting."""
        import threading
        import time
        insieme, massimo, blocco = [0], [0], threading.Lock()

        def lenta(percorso, **k):
            with blocco:
                insieme[0] += 1
                massimo[0] = max(massimo[0], insieme[0])
            time.sleep(.02)
            with blocco:
                insieme[0] -= 1
            if percorso == "/tv/3":
                raise RuntimeError("rete")
            return {"id": percorso}
        with mock.patch.object(tmdb, "chiama", side_effect=lenta):
            r = tmdb.in_parallelo([f"/tv/{n}" for n in range(30)] + ["/tv/1"])
        self.assertEqual((len(r), r["/tv/3"], r["/tv/7"]), (30, None, {"id": "/tv/7"}))
        self.assertGreater(massimo[0], 4)

    def test_quelle_dell_ultima_volta_si_vedono_subito(self):
        import datetime
        import tempfile
        import time
        oggi = datetime.date.today()
        voce = lambda n, g: {"tipo": "serie", "tmdb": n, "titolo": f"S{n}", "iso": (oggi + datetime.timedelta(days=g)).isoformat()}   # noqa: E731
        avviati = []
        lavori = SimpleNamespace(risultato=lambda k: None, in_corso=lambda k: False, avvia=lambda *a, **k: avviati.append(a[0]))
        pag = ui_web_pagine.Pagine.__new__(ui_web_pagine.Pagine)
        pag.lavori, pag._miei = lavori, lambda: (lambda *a: None)
        with tempfile.TemporaryDirectory() as cartella, mock.patch("core.android.cartella_dati", return_value=cartella), \
                mock.patch.object(tmdb, "attivo", return_value=True), mock.patch.object(visti, "carica", return_value={"serie": {}, "film": {}}), \
                mock.patch("core.impostazioni.carica", return_value={}), mock.patch("core.da_vedere.contiene", return_value=False):
            self.assertFalse(pag.p_uscite_extra({})["pronta"])
            pag._salva_uscite({"quando": time.time() - 13 * 3600, "voci": [voce(1, -1), voce(2, 3)]})
            r = pag.p_uscite_extra({})
            self.assertEqual([v["titolo"] for v in r["voci"]], ["S2"])   # yesterday's one is gone
            self.assertEqual(avviati, ["uscite_extra", "uscite_extra"])   # and the new ones are on their way
            pag._salva_uscite({"quando": time.time(), "voci": [voce(2, 3)]})
            pag.p_uscite_extra({})
            self.assertEqual(len(avviati), 2)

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
                    15: det(15, "Drama inglese", "en", (18,)), 16: det(16, "Anime giapponese", "ja", (16,)),
                    17: det(17, "Soap", "it", (10766,))}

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
             mock.patch.object(tmdb, "_anime", side_effect=lambda d: d.get("original_language") == "ja"), \
             mock.patch.object(visti, "carica", return_value={"serie": {}, "film": {}}), \
             mock.patch("core.da_vedere.contiene", return_value=False):
            r = ui_web_pagine.Pagine.p_uscite_giorno(p, {"data": [giorno], "pagina": ["2"]})
        titoli = [v["titolo"] for v in r["voci"]]
        self.assertEqual(set(titoli), {"Drama inglese", "Anime giapponese", "Film al cinema"}, titoli)
        self.assertNotIn("Drama coreano", titoli)
        self.assertNotIn("Soap", titoli)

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

    def _calcola(self, serie, film=(), dati_visti=None, consigli=(), anime=()):
        lavori = SimpleNamespace(risultato=lambda nome: {"serie": [{"id": i} for i in consigli]}
                                 if nome == "consigli" else None)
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
                return {"results": [{"id": i} for i in anime]}
            if percorso == "/movie/upcoming":
                return {"results": film_api if kwargs.get("page") == 1 else []}
            if percorso.startswith("/tv/"):
                return dettagli[int(percorso.split("/")[-1])]
            raise AssertionError(f"Chiamata TMDB inattesa: {percorso}")

        with mock.patch.object(tmdb, "chiama", side_effect=chiama), \
             mock.patch.object(visti, "carica", return_value=dati_visti or {"serie": {}, "film": {}}):
            return ui_web_pagine.Pagine._calcola_uscite_extra(pagina, lambda *_: None)["voci"]

    def test_esclude_talk_news_reality_e_quotidiani_ma_include_drama(self):
        serie = [
            self._dettaglio(1, "Talk", generi=(10767,)),
            self._dettaglio(2, "News", generi=(10763,)),
            self._dettaglio(3, "Reality", generi=(10764,)),
            self._dettaglio(4, "Quotidiano", episodio=994),
            self._dettaglio(5, "Drama", generi=(18,), episodio=12),
            self._dettaglio(6, "Soap", generi=(10766,), episodio=12),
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
        self.assertEqual(nomi_serie, ["Serie italiana", "Serie inglese"])
        # i film «Al cinema» escono nei cinema italiani: anche un film francese resta, ma dopo it/en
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
        self.assertEqual([x["titolo"] for x in voci], ["Serie italiana", "Serie inglese"])


    def test_popolari_solo_it_en_ma_consigliata_coreana_e_anime_giapponese_restano(self):
        serie = [
            self._dettaglio(40, "Drama coreano", "ko", (18,)),
            self._dettaglio(41, "Serie francese", "fr", (18,)),
            self._dettaglio(42, "Serie tedesca", "de", (18,)),
            self._dettaglio(43, "Serie inglese", "en", (18,)),
            self._dettaglio(44, "Anime giapponese", "ja", (16,)),
        ]
        for x in serie:
            x["popularity"] = 80
        voci = self._calcola(serie, consigli=(40,), anime=(44,))
        per_titolo = {x["titolo"]: x["motivo"] for x in voci}
        self.assertEqual(per_titolo.get("Drama coreano"), "Consigliata per te")
        self.assertNotIn("Serie francese", per_titolo)
        self.assertNotIn("Serie tedesca", per_titolo)
        self.assertEqual(per_titolo.get("Serie inglese"), "Popolare")
        self.assertEqual(per_titolo.get("Anime giapponese"), "Anime in onda")

    def test_f25_05_rinvio_data_mancante_e_duplicati(self):
        serie = self._dettaglio(61, "Serie rinviata", episodio=7)
        assente = self._dettaglio(62, "Data assente")
        assente["next_episode_to_air"]["air_date"] = None
        oggi = self._dettaglio(63, "Oggi")
        oggi["next_episode_to_air"]["air_date"] = fra(0)
        limite = self._dettaglio(64, "Ultimo giorno")
        limite["next_episode_to_air"]["air_date"] = fra(30)
        fuori = self._dettaglio(65, "Fuori finestra")
        fuori["next_episode_to_air"]["air_date"] = fra(31)
        ieri = self._dettaglio(66, "Ieri")
        ieri["next_episode_to_air"]["air_date"] = fra(-1)
        dati = [serie, serie, assente, oggi, limite, fuori, ieri]
        prima = self._calcola(dati, consigli=(61, 61))
        self.assertEqual([(v["tmdb"], v["iso"]) for v in prima],
                         [(63, fra(0)), (61, fra(2)), (64, fra(30))])
        serie["next_episode_to_air"]["air_date"] = fra(8)
        dopo = self._calcola(dati, consigli=(61, 61))
        rinviata = [v for v in dopo if v["tmdb"] == 61]
        self.assertEqual(len(rinviata), 1)
        self.assertEqual((rinviata[0]["iso"], rinviata[0]["st"], rinviata[0]["ep"]),
                         (fra(8), 1, 7))
        self.assertNotIn(fra(2), [v["iso"] for v in dopo])
        serie["next_episode_to_air"].pop("air_date")
        self.assertEqual([v["tmdb"] for v in self._calcola(dati)], [63, 64])

    def test_f25_05_refresh_fuori_ordine_e_giorno_locale(self):
        import os
        import shutil
        import subprocess
        node = shutil.which("node")
        if not node:
            self.skipTest("Node non disponibile")
        js = (Path(__file__).resolve().parents[1] / "ui_web" / "pagine.js").read_text(encoding="utf-8")
        a = js.index("let firmaUscite")
        b = js.index("function paginaSenzaCartella", a)
        script = """
const assert = require("node:assert/strict");
const DataReale = Date;
global.Date = class extends DataReale {
  constructor(...args) { super(...(args.length ? args : ["2026-12-22T10:05:00Z"])); }
};
const P = {}, richieste = [], contenuto = {innerHTML:"",scrollTop:0};
const window = {matchMedia:()=>({matches:false})};
const document = {documentElement:{lang:"en"}};
const $ = () => ({addEventListener(){}});
const $$ = () => [];
const tr = (k,f) => f, esc = x => String(x), sxey = (s,e) => "S"+s+"E"+e;
const IC = {aggiorna:"",piu:""}, TICK = "";
const bOpzioni = () => "", opzioniPagina = () => "", bp = () => "", testa = () => "", etic = () => "", immagine = () => "", miniPoster = () => "";
const attendi = x => x, setTimeout = (fn, ms) => ms < 1000 ? global.setTimeout(fn, ms) : 0, clearTimeout = () => {};
const sfondoApp = () => {}, ancoraQui = () => true, apri = fn => fn();
function pagina(nome) { return new Promise(resolve=>richieste.push({nome,resolve})); }
""" + js[a:b] + """
function giorno(offset) {
  const d = new Date();
  d.setHours(0,0,0,0); d.setDate(d.getDate()+offset);
  return [d.getFullYear(),String(d.getMonth()+1).padStart(2,"0"),String(d.getDate()).padStart(2,"0")].join("-");
}
const voce = (offset) => ({id:"serie-61", serie:"Serie rinviata", st:1, ep:7,
  titolo:"Episodio", iso:giorno(offset), giorni:offset, giorno:Number(giorno(offset).slice(-2))});
function rispondi(indice, offset) {
  richieste[indice].resolve({pronta:true,arrivo:[voce(offset)],recenti:[],serie_stato:[]});
  richieste[indice+1].resolve({attivo:false});
}
(async()=>{
  assert.equal(giorno(0), process.env.TZ === "Pacific/Honolulu" ? "2026-12-22" : "2026-12-23");
  const vecchia=P.uscite(), nuova=P.uscite();
  rispondi(2,8); await nuova;
  const html=contenuto.innerHTML;
  assert(html.includes('data-apri-giorno="'+giorno(8)+'"'));
  const celle=html.split('<div class="giorno ');
  const schede=celle.filter(c=>c.includes('class="g-titolo">Serie rinviata'));
  assert.equal(schede.length,1);
  assert(schede[0].includes('data-apri-giorno="'+giorno(8)+'"'));
  assert(schede[0].includes("S1E7"));
  rispondi(0,2); await vecchia;
  assert.equal(contenuto.innerHTML,html);
})().catch(e=>{console.error(e);process.exitCode=1;});
"""
        for zona in ("Pacific/Honolulu", "Pacific/Kiritimati"):
            with self.subTest(zona=zona):
                risultato = subprocess.run([node, "-e", script],
                                           env={**os.environ, "TZ": zona},
                                           capture_output=True, text=True, timeout=15)
                self.assertEqual(risultato.returncode, 0, risultato.stderr)

    def test_f25_05_mezzanotte_con_analisi_di_ieri(self):
        import datetime as dt
        from core import media
        ieri = dt.date(2026, 12, 22)
        scheda = {"_embedded": {"episodes": [
            {"season": 1, "number": n, "name": f"E{n}", "airdate": (ieri + dt.timedelta(days=g)).isoformat()}
            for n, g in ((1, -1), (2, 0), (3, 1), (4, 1), (5, 2))]}}
        locali = {1: {1: "a.mkv", 4: "anticipato.mkv"}}
        vecchia = [{"nome": "Serie", "stagioni": media.confronta(locali, scheda, ieri)}]
        for scarto in range(4):   # la stessa analisi, letta nei giorni dopo, vale come una appena fatta
            oggi = ieri + dt.timedelta(days=scarto)
            nuova = [{"nome": "Serie", "stagioni": media.confronta(locali, scheda, oggi)}]
            with self.subTest(scarto=scarto):
                self.assertEqual(media.uscite(vecchia, 30, oggi), media.uscite(nuova, 30, oggi))
        recenti, arrivo = media.uscite(vecchia, 30, ieri + dt.timedelta(days=1))
        self.assertEqual([x[3] for x in recenti], [3, 2])
        self.assertEqual([x[3] for x in arrivo], [5])

    def test_calendario_mostra_oggi_e_non_taglia_i_30_giorni(self):
        import datetime as dt
        from types import SimpleNamespace
        oggi = dt.date.today()
        giorno = lambda n: oggi + dt.timedelta(days=n)
        quotidiana = {"nome": "Quotidiana", "stagioni": {1: {"hai": [], "mancano": [(1, "Oggi", oggi), (0, "Ieri", giorno(-1))],
                      "arrivo": [(n + k * 100, "x", giorno(n)) for n in range(1, 29) for k in range(3)]}}}
        altra = {"nome": "Altra", "stagioni": {1: {"hai": [], "mancano": [], "arrivo": [(7, "Finale", giorno(29)), (8, "Oltre", giorno(90))]}}}
        pagina = ui_web_pagine.Pagine.__new__(ui_web_pagine.Pagine)
        pagina.dati = SimpleNamespace(arc=lambda: SimpleNamespace(analisi=[quotidiana, altra]))
        pagina._serie_mini = lambda s: {}
        with mock.patch.object(ui_web_pagine, "cartella_media", return_value=str(Path(__file__).parent)), \
                mock.patch("core.da_vedere.contiene", return_value=False):
            r = pagina.p_uscite({})
        self.assertEqual([(x["serie"], x["ep"], x["giorni"]) for x in r["oggi"]], [("Quotidiana", 1, 0)])
        self.assertEqual([x["ep"] for x in r["recenti"]], [1, 0])
        self.assertIn(("Altra", 7), [(x["serie"], x["ep"]) for x in r["arrivo"]])
        self.assertEqual(len(r["arrivo"]), 28 * 3 + 1)

    def test_spento(self):
        with mock.patch("core.impostazioni.carica", return_value={"uscite_extra": False}):
            self.assertEqual(ui_web_pagine.Pagine.p_uscite_extra(None, {}), {"attivo": False})


if __name__ == "__main__":
    unittest.main()
