"""Regressioni JavaScript del recupero sessione, eseguendo le funzioni reali del player."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


class ProveSessioneWeb(unittest.TestCase):
    def test_volume_persistente_e_ripristinato_alla_riapertura(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web" / "app.js").read_text(encoding="utf-8")
        a = app.index("  const volume = ")
        b = app.index("  // ogni 15 s", a)
        script = """
const assert = require("node:assert/strict");
const ANDROID = null;
const valori = new Map();
const localStorage = {getItem: k => valori.get(k) ?? null, setItem: (k,v) => valori.set(k,v)};
function apri() {
  let eventi = {};
  const root = {}, cursore = {value:"1", addEventListener: (n,f) => eventi[n]=f};
  const video = {volume:1, addEventListener: (n,f) => eventi[n]=f};
  const $ = () => cursore;
""" + app[a:b] + """
  return {video, cursore, eventi};
}
let p = apri();
p.eventi.input({target: {value:"0.35"}});
p.eventi.volumechange();
assert.equal(p.video.volume, 0.35);
p = apri();
assert.equal(p.video.volume, 0.35);
assert.equal(p.cursore.value, "0.35");
"""
        esito = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=15)
        self.assertEqual(esito.returncode, 0, esito.stderr)

    def test_riepilogo_serie_aggiorna_solo_comandi_e_barre(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web" / "app.js").read_text(encoding="utf-8")
        a = app.index("function pulsanteProssimoSerie")
        b = app.index("async function paginaSerie", a)
        script = """
const assert = require("node:assert/strict");
const tr = (k,f) => f, esc = x => String(x), sxey = (s,e) => "S"+s+"E"+e;
const ICONE = {play: "▶"};
let richiestaRipresa = 0, rimozioni = 0, inserimenti = 0;
const box = {querySelector: () => ({remove(){rimozioni++;}}),
  insertAdjacentHTML(pos, html) { inserimenti++; assert.match(html,/S1E2/); }};
const riepilogo = {innerHTML:"iniziale"};
const $ = s => s.endsWith(".azioni") ? box : s.endsWith(".per-stagione") ? riepilogo : null;
""" + app[a:b] + """
const prima = {id:"serie", titolo:"Serie", visti:0, prossimo_da_vedere:{st:1,ep:1},
  stagioni:[{n:1,visti:0,hai:2,episodi:[{},{}]}]};
const dopo = { ...prima, visti:1, prossimo_da_vedere:{st:1,ep:2},
  stagioni:[{n:1,visti:1,hai:2,episodi:[{},{}]}]};
assert(aggiornaComandiSerie(dopo, prima));
assert.equal(rimozioni, 1);
assert.equal(inserimenti, 1);
assert.match(riepilogo.innerHTML,/aria-valuenow="50"/);
aggiornaComandiSerie(dopo, dopo);
assert.equal(rimozioni, 1);
assert.equal(inserimenti, 1);
"""
        risultato = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=15)
        self.assertEqual(risultato.returncode, 0, risultato.stderr)

    def test_refresh_scheda_solo_dopo_conferma_e_con_contesto_corrente(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web" / "app.js").read_text(encoding="utf-8")
        chiusura = app[app.index("async function chiudiPlayer("):app.index("// ---", app.index("async function chiudiPlayer("))]
        script = """
const assert = require("node:assert/strict");
let PLAYER, REVISIONE_ROTTA, REVISIONE_VISTI, GENERAZIONE_PLAYER, SALVATAGGI_VISTI, HOME_T, route;
let esito, aggiornamenti, richieste, rimossa;
const location = {hash:"#/serie/a"};
const rotta = () => route;
const setTimeout = () => {};
const esciSchermoIntero = () => {};
const posizioneFinalePlayer = () => 10;
const window = {removeEventListener() {}}, document = window;
const navigator = {};
function chiudiSessionePlayer(...args) {
  richieste.push(args);
  return new Promise(resolve => { esito = resolve; });
}
async function paginaSerie(id, opzioni) { aggiornamenti.push([id, opzioni]); }
async function aggiornaHomeSilenziosa() { aggiornamenti.push(["home"]); }
""" + chiusura + """
function prepara() {
  PLAYER = {dati: {serie:"a"}, sid:"sid", video:{pause(){}, removeAttribute(){}, load(){}},
            root:{remove(){ rimossa = true; }}};
  route = {pagina:"serie", arg:"a"};
  REVISIONE_ROTTA = REVISIONE_VISTI = GENERAZIONE_PLAYER = SALVATAGGI_VISTI = 0;
  aggiornamenti = []; richieste = []; rimossa = false;
}
(async () => {
  prepara();
  const ok = chiudiPlayer();
  assert(rimossa);
  assert.equal(PLAYER, null);
  assert.deepEqual(richieste, [["sid", false, 10, true]]);
  assert.equal(aggiornamenti.length, 0);
  esito(true); await ok;
  assert.equal(aggiornamenti.length, 1);
  assert.equal(aggiornamenti[0][0], "a");
  assert(aggiornamenti[0][1].silenziosa && aggiornamenti[0][1].valida());
  REVISIONE_VISTI++;
  assert.equal(aggiornamenti[0][1].valida(), false);

  for (const cambia of [
    () => { REVISIONE_ROTTA++; },
    () => { GENERAZIONE_PLAYER++; },
    () => { REVISIONE_VISTI++; },
    () => { SALVATAGGI_VISTI++; },
    () => { route = {pagina:"serie", arg:"b"}; },
  ]) {
    prepara();
    const attesa = chiudiPlayer();
    cambia();
    esito(true); await attesa;
    assert.equal(aggiornamenti.length, 0);
  }
  prepara();
  route = {pagina:"home"};
  const home = chiudiPlayer();
  assert.equal(richieste[0][3], true);
  esito(true); await home;
  assert.deepEqual(aggiornamenti, [["home"]]);
  prepara();
  const fallita = chiudiPlayer(); esito(false); await fallita;
  assert.equal(aggiornamenti.length, 0);
  prepara();
  const cambio = chiudiPlayer(false);
  assert.equal(richieste[0][3], false);
  esito(false); await cambio;
})().catch(err => { console.error(err); process.exitCode = 1; });
"""
        with tempfile.TemporaryDirectory() as cartella:
            file = Path(cartella) / "prova.cjs"
            file.write_text(script, encoding="utf-8")
            esito = subprocess.run([node, str(file)], stdin=subprocess.DEVNULL,
                                   capture_output=True, text=True, timeout=15)
        self.assertEqual(esito.returncode, 0, esito.stderr)

    def test_ritorno_alla_scheda_usa_refresh_silenzioso(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web" / "app.js").read_text(encoding="utf-8")
        inizio = app.index("async function homeAggiornataAlRitorno(")
        fine = app.index('window.addEventListener("focus", homeAggiornataAlRitorno)', inizio)
        script = """
const assert = require("node:assert/strict");
const location = {hash:"#/serie/a"}, document = {hidden:false};
const contenuto = {scrollTop:300, scrollTo(){ throw Error("Scroll forzato"); }};
const rotta = () => ({pagina:"serie",arg:"a"}), $ = () => null;
let PLAYER = null, PAGINA_T = 0, HOME_T = 1, REVISIONE_ROTTA = 0;
let REVISIONE_VISTI = 0, SALVATAGGI_VISTI = 0, GENERAZIONE_PLAYER = 0;
let richieste = 0;
async function vai() { throw Error("Ridisegno completo"); }
async function paginaSerie(id, opzioni) {
  richieste++;
  assert.equal(id, "a");
  assert(opzioni.silenziosa && opzioni.valida());
  REVISIONE_ROTTA++;
  assert(!opzioni.valida());
  REVISIONE_ROTTA--;
  GENERAZIONE_PLAYER++;
  assert(!opzioni.valida());
}
""" + app[inizio:fine] + """
(async () => {
  await homeAggiornataAlRitorno();
  assert.equal(richieste, 1);
  assert.equal(contenuto.scrollTop, 300);
  PAGINA_T = 0; SALVATAGGI_VISTI = 1;
  await homeAggiornataAlRitorno();
  assert.equal(richieste, 1);
})().catch(err => { console.error(err); process.exitCode = 1; });
"""
        with tempfile.TemporaryDirectory() as cartella:
            file = Path(cartella) / "prova.cjs"
            file.write_text(script, encoding="utf-8")
            esito = subprocess.run([node, str(file)], stdin=subprocess.DEVNULL,
                                   capture_output=True, text=True, timeout=15)
        self.assertEqual(esito.returncode, 0, esito.stderr)

    def test_revisione_visione_consumata_solo_dopo_refresh_riuscito(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web" / "app.js").read_text(encoding="utf-8")
        inizio = app.index("let ultimaRevisioneVisione")
        fine = app.index("setInterval(controllaVisione,", inizio)
        script = """
const assert = require("node:assert/strict");
const document = {hidden:false}, $ = () => null;
const rotta = () => ({pagina:"serie"});
let PLAYER = null, REVISIONE_ROTTA = 0, SALVATAGGI_VISTI = 0;
const api = async () => ({revisione:"123"});
let riuscito = false, tentativi = [];
async function homeAggiornataAlRitorno(forza) { tentativi.push(forza); return riuscito; }
""" + app[inizio:fine] + """
(async () => {
  await controllaVisione();
  assert.equal(ultimaRevisioneVisione, null);
  riuscito = true;
  await controllaVisione();
  assert.equal(ultimaRevisioneVisione, "123");
  await controllaVisione();
  assert.deepEqual(tentativi, [true, true, undefined]);
})().catch(err => { console.error(err); process.exitCode = 1; });
"""
        with tempfile.TemporaryDirectory() as cartella:
            file = Path(cartella) / "prova.cjs"
            file.write_text(script, encoding="utf-8")
            esito = subprocess.run([node, str(file)], stdin=subprocess.DEVNULL,
                                   capture_output=True, text=True, timeout=15)
        self.assertEqual(esito.returncode, 0, esito.stderr)

    def test_refresh_home_non_concorrente_e_scarta_rotta_obsoleta(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web/app.js").read_text(encoding="utf-8")
        inizio = app.index("let refreshHomeInCorso")
        fine = app.index("async function paginaHome(", inizio)
        script = """
const assert = require("node:assert/strict");
const document = {hidden:false}, $ = () => null;
let PLAYER = null, REVISIONE_ROTTA = 0, GENERAZIONE_PLAYER = 0, PAGINA_T = 0;
const rotta = () => ({pagina:"home"});
let richieste = 0, fine, opzioni;
const paginaHome = async opts => { richieste++; opzioni = opts; await new Promise(ok => fine = ok); };
""" + app[inizio:fine] + """
(async () => {
  const prima = aggiornaHomeSilenziosa();
  await aggiornaHomeSilenziosa();
  assert.equal(richieste, 1);
  assert(opzioni.valida() && opzioni.silenziosa);
  REVISIONE_ROTTA++;
  assert(!opzioni.valida());
  fine();
  await prima;
  PLAYER = {};
  await aggiornaHomeSilenziosa();
  assert.equal(richieste, 1);
})().catch(err => { console.error(err); process.exitCode = 1; });
"""
        with tempfile.TemporaryDirectory() as cartella:
            file = Path(cartella) / "prova.cjs"
            file.write_text(script, encoding="utf-8")
            esito = subprocess.run([node, str(file)], stdin=subprocess.DEVNULL,
                                   capture_output=True, text=True, timeout=15)
        self.assertEqual(esito.returncode, 0, esito.stderr)

    def test_refresh_parziale_preserva_carosello_focus_e_scroll(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web/app.js").read_text(encoding="utf-8")
        inizio = app.index("function aggiornaFilaContinuaHome(")
        fine = app.index("async function aggiornaHomeSilenziosa", inizio)
        script = """
const assert = require("node:assert/strict");
let firmaContinuaHome = null, scritture = 0, collegamenti = 0, pulizie = 0;
const eroe = {slide: 3};
const contenuto = {scrollTop: 240, scrollTo: ({top}) => assert.equal(top, 240)};
const vecchio = {getAttribute: n => n === "href" ? "#/serie/a" : null, classList: {contains: () => false}};
const nuovo = {getAttribute: vecchio.getAttribute, focus: o => assert(o.preventScroll)};
const document = {activeElement: vecchio};
const scorri = {scrollLeft: 130, scrollTo: ({left}) => assert.equal(left, 130)};
const radice = {contains: el => el === vecchio, focus(){}, set innerHTML(valore){ scritture++; }};
const fila = {_scollegaFila: () => pulizie++};
const $ = (s,r) => s === "#continua-home" ? radice : s === ".scorri" ? scorri : s === ".fila" ? fila : null;
const $$ = (s,r) => { assert.equal(r,radice); return [nuovo]; };
const filaContinuaHome = elementi => JSON.stringify(elementi);
const collegaFile = r => { assert.equal(r,radice); collegamenti++; };
""" + app[inizio:fine] + """
assert(aggiornaFilaContinuaHome({continua:[{ep:5}]}));
assert.equal(scritture,1);
assert(aggiornaFilaContinuaHome({continua:[{ep:5}]}));
assert.equal(scritture,1);
assert(aggiornaFilaContinuaHome({continua:[]}));
assert(aggiornaFilaContinuaHome({continua:[{ep:6}]}));
assert.equal(scritture,3);
assert.equal(collegamenti,3);
assert.equal(pulizie,3);
assert.equal(eroe.slide,3);
"""
        with tempfile.TemporaryDirectory() as cartella:
            file = Path(cartella) / "prova.cjs"
            file.write_text(script, encoding="utf-8")
            esito = subprocess.run([node, str(file)], stdin=subprocess.DEVNULL,
                                   capture_output=True, text=True, timeout=15)
        self.assertEqual(esito.returncode, 0, esito.stderr)

    def test_refresh_home_dom_reale(self):
        import glob
        browser = next(iter(glob.glob(r"C:\Program Files*\Microsoft\Edge\Application\msedge.exe")), None)
        browser = browser or shutil.which("msedge") or shutil.which("chrome") or shutil.which("google-chrome")
        if not browser:
            self.skipTest("Browser Chromium non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web/app.js").read_text(encoding="utf-8")
        inizio = app.index("function aggiornaFilaContinuaHome(")
        fine = app.index("async function aggiornaHomeSilenziosa", inizio)
        pagina = """
<!doctype html><meta charset="utf-8">
<style>
#contenuto{height:320px;overflow:auto}.scorri{width:180px;overflow:auto;white-space:nowrap}
.card{display:inline-block;width:240px;height:80px}.spazio{height:600px}
</style>
<div id="contenuto"><div class="spazio"></div><div id="hero" data-slide="3">Eroe</div>
<div id="continua-home" tabindex="-1"></div><div id="altra">Altra fila</div><div class="spazio"></div></div>
<pre id="esito">NON ESEGUITO</pre><script>
const $ = (s,r=document) => r.querySelector(s), $$ = (s,r=document) => [...r.querySelectorAll(s)];
const contenuto = $("#contenuto"), hero = $("#hero"), altra = $("#altra");
let firmaContinuaHome = null, pulizie = 0;
const filaContinuaHome = elementi => elementi.length ? '<section class="fila"><div class="scorri">' +
  elementi.map(e => '<a class="card" href="#/serie/'+e.id+'">'+e.ep+'</a>').join("")+'</div></section>' : "";
const collegaFile = r => { if ($(".fila",r)) $(".fila",r)._scollegaFila = () => pulizie++; };
""" + app[inizio:fine] + """
try {
  const radice = $("#continua-home");
  const verifica = (cond, msg) => { if (!cond) throw new Error(msg); };
  aggiornaFilaContinuaHome({continua:[{id:"a",ep:1},{id:"b",ep:2}]});
  const primo = $('a[href="#/serie/a"]', radice);
  primo.focus({preventScroll:true});
  contenuto.scrollTop = 500;
  $(".scorri",radice).scrollLeft = 100;
  aggiornaFilaContinuaHome({continua:[{id:"a",ep:3},{id:"b",ep:2}]});
  verifica($("#hero") === hero && hero.dataset.slide === "3" && $("#altra") === altra, "carosello o altra fila ricostruiti");
  verifica(contenuto.scrollTop === 500 && $(".scorri",radice).scrollLeft === 100, "scroll perso");
  verifica(document.activeElement.getAttribute("href") === "#/serie/a", "focus perso");
  const corrente = $(".fila",radice);
  aggiornaFilaContinuaHome({continua:[{id:"a",ep:3},{id:"b",ep:2}]});
  verifica($(".fila",radice) === corrente, "ridisegno inutile");
  aggiornaFilaContinuaHome({continua:[]});
  verifica(!$(".fila",radice) && document.activeElement === radice, "transizione vuota");
  aggiornaFilaContinuaHome({continua:[{id:"a",ep:4}]});
  verifica($(".fila",radice) && pulizie === 2, "transizione piena o pulizia");
  $("#esito").textContent = "SUPERATO";
} catch(e) { $("#esito").textContent = "FALLITO: " + e.message; }
</script>
"""
        with tempfile.TemporaryDirectory() as cartella:
            file = Path(cartella) / "prova.html"
            file.write_text(pagina, encoding="utf-8")
            profilo = Path(cartella) / "profilo"
            risultato = subprocess.run([browser, "--headless=new", "--disable-gpu",
                                        "--no-first-run", f"--user-data-dir={profilo}", "--dump-dom", file.as_uri()],
                                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        self.assertIn('<pre id="esito">SUPERATO</pre>', risultato.stdout, risultato.stdout[-1000:])

    def test_pausa_seek_riparte_solo_se_era_in_riproduzione(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web/app.js").read_text(encoding="utf-8")
        inizio = app.index("  const eventiSeek =")
        fine = app.index("  barra.addEventListener(\"input\"", inizio)
        script = """
const assert = require("node:assert/strict");
const eventi = {}, finestra = {};
const barra = {addEventListener: (n,f) => eventi[n] = f};
const window = {addEventListener: (n,f) => finestra[n] = f};
const stato = {sid:"a"};
let riprese = 0, pause = 0;
const video = {paused:false, ended:false, pause(){ this.paused = true; pause++; },
  play(){ this.paused = false; riprese++; return Promise.resolve(); }};
""" + app[inizio:fine] + """
const giu = id => eventi.pointerdown({button:0,pointerId:id});
const su = id => finestra.pointerup({pointerId:id});
giu(1); giu(2);
assert(video.paused && cercaPosizione());
assert.equal(pause, 1);
su(1);
assert.equal(riprese, 0);
su(2);
assert.equal(riprese, 1);
video.paused = true;
giu(3); su(3);
assert.equal(riprese, 1);
video.paused = false;
giu(4); finestra.pointercancel({pointerId:4});
assert.equal(riprese, 2);
giu(5); stato.sid = "b"; su(5);
assert.equal(riprese, 2);
"""
        with tempfile.TemporaryDirectory() as cartella:
            file = Path(cartella) / "prova.cjs"
            file.write_text(script, encoding="utf-8")
            esito = subprocess.run([node, str(file)], stdin=subprocess.DEVNULL,
                                   capture_output=True, text=True, timeout=15)
        self.assertEqual(esito.returncode, 0, esito.stderr)

    def test_autoplay_sospeso_durante_seek(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web" / "app.js").read_text(encoding="utf-8")
        inizio = app.index("  const posizioneDaProssimo =")
        fine = app.index("  // Nel riquadro PiP", inizio)
        script = """
const assert = require("node:assert/strict");
const video = {ended:false, duration:300, currentTime:290, addEventListener() {}};
const stato = {offset:0, prossimo:true};
const cartaProssimo = {}, testoProssimo = {};
const root = {classList:{contains:()=>false}};
const tr = (k,v) => v, etichettaProssimo = () => "";
const aggiornaAzioniPip = () => {};
let contoProssimo = null, inSeek = false, callback, avvii = 0, annullati = 0;
const cercaPosizione = () => inSeek;
const setInterval = fn => { callback = fn; return 1; };
const vaiAlProssimo = () => { avvii++; contoProssimo = null; };
const nascondiProssimo = () => { annullati++; contoProssimo = null; };
""" + app[inizio:fine] + """
avviaContoProssimo();
inSeek = true;
for (let i=0; i<20; i++) callback();
assert.equal(avvii, 0);
inSeek = false;
video.currentTime = 120;
callback();
assert.equal(annullati, 1);
assert.equal(avvii, 0);
video.ended = true;
avviaContoProssimo();
for (let i=0; i<10; i++) callback();
assert.equal(avvii, 1);
"""
        with tempfile.TemporaryDirectory() as cartella:
            file = Path(cartella) / "prova.cjs"
            file.write_text(script, encoding="utf-8")
            esito = subprocess.run([node, str(file)], stdin=subprocess.DEVNULL,
                                   capture_output=True, text=True, timeout=15)
        self.assertEqual(esito.returncode, 0, esito.stderr)

    def test_recupero_e_ping_sessione_corrente(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web" / "app.js").read_text(encoding="utf-8")
        riprova = app[app.index("  const riprova = async () => {"):
                      app.index("  $('[data-player-riprova]', root).onclick = riprova;")]
        ping = app[app.index("  function pingaPosizione(uscendo = false) {"):
                   app.index('  video.addEventListener("pause", () => { if (video.currentSrc')]
        posizione = app[app.index("function posizioneFinalePlayer("):
                        app.index("async function passaEpisodioPlayer(")]
        avvio = app[app.index("  const avviaFlusso = async (posizione) => {"):
                    app.index('    $("#player-errore", root).hidden = true;', app.index("  const avviaFlusso = async (posizione) => {"))]
        script = """
const assert = require("node:assert/strict");
let stato, PLAYER, video, document, chiuse, avvii, messaggi, attese, sganci;
let generazioneFlusso = 0, eventiFlusso = null;
const conChiave = x => x, tr = (k, v) => v;
const messaggioPlayerErrore = m => messaggi.push(m);
const sganciaFlusso = () => { assert.equal(stato.sid, null); sganci++; };
const chiudiSessionePlayer = (sid, beacon, pos) => {
  chiuse.push([sid, pos]);
  return new Promise(ok => attese.push(ok));
};
""" + avvio + """
  avvii.push(posizione); stato.sid = "nuova"; stato.riproduzioneIniziata = false;
};
let richieste;
const fetch = url => { assert.match(url, /[?&]pos=105\.0(?:&|$)/); return new Promise(ok => richieste.push(ok)); };
const reset = () => {
  stato = { sid: "vecchia", posizione: 100, offset: 20, chiuso: false, riproduzioneIniziata: true };
  PLAYER = stato;
  video = { currentSrc: "flusso", currentTime: 85, paused: true, readyState: 1 };
  stato.video = video;
  document = { hidden: false };
  chiuse = []; avvii = []; messaggi = []; attese = []; sganci = 0; richieste = [];
};
""" + posizione + riprova + ping + """
(async () => {
  reset();
  const a = riprova(), b = riprova();
  assert.equal(sganci, 1);
  assert.deepEqual(chiuse, [["vecchia", 105]]);
  attese.shift()();
  await Promise.all([a, b]);
  assert.deepEqual(avvii, [105]);
  assert.equal(stato.sid, "nuova");

  reset();
  stato.offset = 0;
  video.currentTime = 0;
  const zero = riprova();
  assert.deepEqual(chiuse, [["vecchia", 0]]);
  attese.shift()();
  await zero;
  assert.deepEqual(avvii, [0]);
  video.readyState = 0;
  const nuovoErrore = riprova();
  assert.deepEqual(chiuse.at(-1), ["nuova", null]);
  attese.shift()();
  await nuovoErrore;
  assert.deepEqual(avvii, [0, 0]);

  reset();
  video.readyState = 0;
  video.currentTime = 0;
  const interrotto = riprova();
  assert.deepEqual(chiuse, [["vecchia", 100]]);
  attese.shift()();
  await interrotto;
  assert.deepEqual(avvii, [100]);

  reset();
  stato.riproduzioneIniziata = false;
  const nonAvviato = riprova();
  assert.deepEqual(chiuse, [["vecchia", null]]);
  attese.shift()();
  await nonAvviato;
  assert.deepEqual(avvii, [null]);

  reset();
  const c = riprova();
  stato.chiuso = true;
  attese.shift()();
  await c;
  assert.equal(avvii.length, 0);

  reset();
  pingaPosizione();
  stato.sid = "nuova";
  richieste.shift()({status: 404});
  await Promise.resolve();
  assert.equal(messaggi.length, 0);
  pingaPosizione();
  richieste.shift()({status: 404});
  await Promise.resolve();
  assert.equal(messaggi.length, 1);
  video.paused = false; video.readyState = 4;
  pingaPosizione();
  richieste.shift()({status: 404});
  await Promise.resolve();
  assert.equal(messaggi.length, 1);
  video.paused = true;
  document.hidden = true;
  pingaPosizione();
  richieste.shift()({status: 404});
  await Promise.resolve();
  assert.equal(messaggi.length, 1);
})().catch(err => { console.error(err); process.exitCode = 1; });
"""
        with tempfile.TemporaryDirectory() as cartella:
            file = Path(cartella) / "prova.cjs"
            file.write_text(script, encoding="utf-8")
            risultato = subprocess.run([node, str(file)], stdin=subprocess.DEVNULL,
                                       capture_output=True, text=True, timeout=30, encoding="utf-8")
        self.assertEqual(risultato.returncode, 0, risultato.stdout + risultato.stderr)


    def test_errore_player_esclude_caricamento_e_conto_successivo(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web" / "app.js").read_text(encoding="utf-8")
        errore = app[app.index("function messaggioPlayerErrore(testo) {"):
                     app.index("async function chiudiSessionePlayer(")]
        toggle = next(r.strip() for r in app.splitlines()
                      if 'root.classList.toggle("in-caricamento"' in r)
        reset = app[app.index('    $("#player-errore", root).hidden = true;'):
                    app.index('    $("#player-errore", root).hidden = true;') + 200]
        reset = reset[:reset.index("    try {")]
        script = """
const assert = require("node:assert/strict");
const classi = new Set(["in-caricamento"]);
const root = {classList: {add: x => classi.add(x), remove: x => classi.delete(x),
  contains: x => classi.has(x), toggle: (x, v) => v ? classi.add(x) : classi.delete(x)}};
const msg = {};
const box = {hidden: true, closest: () => root, querySelector: () => msg};
root.querySelector = () => box;
const $ = () => box;
let cancellazioni = 0;
const PLAYER = {root, nascondiProssimo: () => cancellazioni++};
const pronto = false;
""" + errore + """
messaggioPlayerErrore("Riprova");
assert.equal(box.hidden, false);
assert.equal(msg.textContent, "Riprova");
assert.equal(cancellazioni, 1);
assert.equal(classi.has("in-errore"), true);
assert.equal(classi.has("in-caricamento"), false);
""" + toggle + """
assert.equal(classi.has("in-caricamento"), false);
""" + reset + """
assert.equal(box.hidden, true);
assert.equal(classi.has("in-errore"), false);
assert.equal(classi.has("in-caricamento"), true);
"""
        risultato = subprocess.run([node, "-"], input=script, text=True,
                                    capture_output=True, timeout=30, encoding="utf-8")
        self.assertEqual(risultato.returncode, 0, risultato.stdout + risultato.stderr)
        css = (Path(__file__).resolve().parents[1] / "ui_web" / "app.css").read_text(encoding="utf-8")
        for selettore in ("player-carica", "player-centro", "player-salta", "player-prossimo", "player-pip-barra"):
            self.assertIn(".player-web.in-errore ." + selettore, css)

    def test_errore_avvio_non_modifica_il_flusso_subentrato(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web" / "app.js").read_text(encoding="utf-8")
        avvio = app[app.index("  const avviaFlusso = async (posizione) => {"):
                    app.index("  const riprova = async () => {")]
        gestione = avvio[avvio.rindex("    } catch (errore) {") + len("    } catch (errore) {"):
                         avvio.rindex("    }\n  };")]
        script = """
const assert = require("node:assert/strict");
const stato = {sid: "vecchia", ping: 7};
let attiva = true, completa, chiuse = [], messaggi = [], timer = [];
const corrente = () => attiva;
const clearInterval = id => timer.push(id);
const posizioneFinalePlayer = () => 42;
const chiudiSessionePlayer = (sid, beacon, pos) => {
  chiuse.push([sid, pos]);
  return new Promise(ok => { completa = ok; });
};
const messaggioPlayerErrore = msg => messaggi.push(msg);
const tr = (k, v) => v;
const gestisci = async (errore) => {
""" + gestione + """
};
(async () => {
  const vecchia = gestisci(Error("vecchio errore"));
  assert.equal(stato.sid, null);
  assert.deepEqual(timer, [7]);
  assert.deepEqual(chiuse, [["vecchia", 42]]);
  attiva = false;
  stato.sid = "nuova";
  completa();
  await vecchia;
  assert.equal(stato.sid, "nuova");
  assert.deepEqual(messaggi, []);

  attiva = true;
  const attuale = gestisci(Error("errore corrente"));
  completa();
  await attuale;
  assert.equal(stato.sid, null);
  assert.deepEqual(messaggi, ["errore corrente"]);
})().catch(err => { console.error(err); process.exitCode = 1; });
"""
        risultato = subprocess.run([node, "-"], input=script, text=True,
                                    capture_output=True, timeout=30, encoding="utf-8")
        self.assertEqual(risultato.returncode, 0, risultato.stdout + risultato.stderr)


if __name__ == "__main__":
    unittest.main()
