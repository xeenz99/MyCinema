"""Regressioni JavaScript del recupero sessione, eseguendo le funzioni reali del player."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


class ProveSessioneWeb(unittest.TestCase):
    def test_proposta_film_scartata_dopo_nuova_riproduzione_o_coda_vuota(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web" / "app.js").read_text(encoding="utf-8")
        funzione = app[app.index("let RICHIESTA_FILM_DOPO ="):app.index("async function chiudiPlayer(")]
        script = r"""
const assert=require("node:assert/strict");
let PLAYER=null,GENERAZIONE_PLAYER=1,richieste=[],risposte=[],modali=[];
const modal={hidden:true}, button={};
const $=s=>s==="#modale"?modal:button, tr=(k,v)=>v, esc=x=>x, immagine=()=>"", ICONE={};
const api=p=>{richieste.push(p);return new Promise(r=>risposte.push(r));};
const apriModale=(t,html)=>{modali.push(html)};
""" + funzione + r"""
(async()=>{
  const a=filmDopo("fine",1);GENERAZIONE_PLAYER=2;
  risposte.shift()({film:"vecchio",titolo:"Vecchio"});await a;
  assert.equal(modali.length,0);
  await filmDopo("fine",1);assert.equal(richieste.length,1);
  const b=filmDopo("fine2",2),c=filmDopo("fine2",2);
  risposte.pop()({});await c;
  risposte.shift()({film:"vecchio",titolo:"Vecchio"});await b;
  assert.equal(modali.length,0);
  const d=filmDopo("fine2",2);risposte.shift()({film:"nuovo",titolo:"Nuovo"});await d;
  assert.equal(modali.length,1);assert.match(modali[0],/Nuovo/);
  PLAYER={};const e=filmDopo("fine2",2);risposte.shift()({film:"altro"});await e;assert.equal(modali.length,1);assert.equal(richieste.length,5);
})().catch(e=>{console.error(e);process.exitCode=1;});
"""
        r = subprocess.run([node, "-"], input=script, capture_output=True, text=True, timeout=15, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("filmDopo(filmFinito, playerPrima)", app)

    def test_indice_anteprime_riprova_solo_su_interazione_e_senza_risposte_vecchie(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web" / "app.js").read_text(encoding="utf-8")
        funzione = app[app.index("async function richiediIndiceAnteprime("):app.index("async function apriPlayer(")]
        script = r"""
const assert = require("node:assert/strict");
""" + funzione + r"""
(async () => {
  let ora = 100, richieste = [], risposte = [];
  const stato = {}, now = () => ora, carica = chi => { richieste.push(chi); return new Promise(r=>risposte.push(r)); };
  const chiedi = chi => richiediIndiceAnteprime(stato, chi, carica, now);
  const a = chiedi("ep1");
  assert.equal(await chiedi("ep1"), false); assert.deepEqual(richieste, ["ep1"]);
  risposte.shift()({}); assert.equal(await a, false);
  ora += 14999; assert.equal(await chiedi("ep1"), false);
  ora += 1; const b = chiedi("ep1"), c = chiedi("ep2");
  risposte.shift()({fogli:1}); assert.equal(await b,false); assert.equal(stato.anteprime.d,null);
  risposte.shift()({fogli:2}); assert.equal(await c,true);
  ora += 30000; assert.equal(await chiedi("ep2"),false); assert.equal(stato.anteprime.d.fogli,2);
  const d = chiedi("ep3"); stato.chiuso=true; risposte.shift()({fogli:3});
  assert.equal(await d,false); assert.equal(stato.anteprime.d,null);
  assert.equal(await chiedi("ep4"),false);
  assert.deepEqual(richieste,["ep1","ep1","ep2","ep3"]);
})().catch(e=>{console.error(e);process.exitCode=1;});
"""
        risultato = subprocess.run([node, "-"], input=script, capture_output=True, text=True, timeout=15, encoding="utf-8")
        self.assertEqual(risultato.returncode, 0, risultato.stderr)

    def test_vetrina_guarda_riprendi_e_speciali(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web" / "app.js").read_text(encoding="utf-8")
        funzioni = app[app.index("function puntoRipresa("):app.index("function testoSaga(")]
        funzioni += app[app.index("function azioneHero("):app.index("function avviaHero(")]
        script = r"""
const assert = require("node:assert/strict");
const tr = (k, fallback) => fallback, sxey = (st, ep) => st + "/" + ep;
""" + funzioni + r"""
const film = {tipo:"film", id:"f", percentuale:25};
assert.deepEqual(azioneHero(film, [{film:"other",punto_s:900},{film:"f",punto_s:0,pct:25}]), {cosa:{film:"f"},testo:"Watch"});
assert.equal(azioneHero(film, [{film:"f",punto_s:80}]).testo,"Resume 1:20");
assert.equal(azioneHero(film, []).testo,"Resume"); // older Home payload
const serie = {tipo:"anime", id:"s", azione:{st:0,ep:3,st_visuale:2,ep_visuale:12,nuovo:true}};
assert.deepEqual(azioneHero(serie, []),{cosa:{serie:"s",st:0,ep:3},testo:"Watch 2/12"});
serie.azione.nuovo = false;
assert.equal(azioneHero(serie, []).testo,"Resume 2/12");
assert.equal(azioneHero({...serie, online:true}, []),null);
assert.equal(azioneHero({...serie, azione:{}}, []),null);
"""
        risultato = subprocess.run([node, "-"], input=script, capture_output=True, text=True, timeout=15, encoding="utf-8")
        self.assertEqual(risultato.returncode, 0, risultato.stderr)

    def test_guarda_su_esclude_se_stesso_e_scarta_risposte_vecchie(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web" / "app.js").read_text(encoding="utf-8")
        a = app.index("async function guardaSu(")
        b = app.index("// ------------------------------------------------------------------ ordini dagli altri dispositivi", a)
        script = """
const assert = require("node:assert/strict");
const m = {hidden:true}, titolo = {};
let rotella, html;
const corpo = {set innerHTML(s) {html=s; rotella=s.includes("rotella") ? {} : null;}};
const $ = s => ({"#modale":m,"#modale-titolo":titolo,"#modale-corpo":corpo,"#modale-corpo .rotella":rotella})[s];
const $$ = () => [];
const tr = (k,f) => f, esc = String, ICONE = {tv:"tv",tel:"tel",pc:"pc"}, Ascolto = {id:()=>"web-1"};
const richieste = [];
const api = url => new Promise(resolve => richieste.push({url, resolve}));
""" + app[a:b] + """
(async () => {
    const vecchia = guardaSu({film:"a"},"Primo");
    const nuova = guardaSu({film:"b"},"Secondo");
    assert.equal(richieste[1].url,"/api/dispositivi?io=web-1");
    richieste[1].resolve({dispositivi:[{sessione:"mc:web-1",nome:"Self"},{sessione:"mc:tv-1",nome:"TV"}]});
    await nuova;
    assert.ok(html.includes("Secondo") && html.includes("TV") && !html.includes("Self"));
    const prima = html;
    richieste[0].resolve({dispositivi:[{sessione:"mc:pc-1",nome:"Vecchio"}]});
    await vecchia;
    assert.equal(html,prima);
    const chiusa = guardaSu({film:"c"},"Terzo");
    m.hidden=true; const attesa=html;
    richieste[2].resolve({dispositivi:[]}); await chiusa;
    assert.equal(html,attesa);
    const sostituita = guardaSu({film:"d"},"Quarto");
    corpo.innerHTML="Altra finestra"; richieste[3].resolve({dispositivi:[]}); await sostituita;
    assert.equal(html,"Altra finestra");
})().catch(err=>{console.error(err);process.exitCode=1;});
"""
        esito = subprocess.run([node, "-"], input=script, capture_output=True, text=True, timeout=15, encoding="utf-8")
        self.assertEqual(esito.returncode, 0, esito.stderr)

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
const document = {activeElement: null};
let richiestaRipresa = 0, rimozioni = 0, inserimenti = 0;
const box = {querySelector: () => ({remove(){rimozioni++;}}),
  insertAdjacentHTML(pos, html) { inserimenti++; assert.match(html,/S1E2/); }};
const riepilogo = {innerHTML:"iniziale", querySelector: () => null};
const $ = s => s.endsWith(".azioni") ? box : s.endsWith(".per-stagione") ? riepilogo : null;
let ripresa;
const mostraPuntoDaRiprendere = (e,cosa) => ripresa = [e,cosa];
""" + app[a:b] + """
const prima = {id:"serie", titolo:"Serie", visti:0, prossimo_da_vedere:{st:1,ep:1},
  stagioni:[{n:1,visti:0,hai:2,episodi:[{},{}]}]};
const dopo = { ...prima, visti:1, prossimo_da_vedere:{st:1,ep:2},
  stagioni:[{n:1,visti:1,hai:2,episodi:[{},{}]}]};
assert.match(pulsanteProssimoSerie(prima), /Start/);
assert.match(pulsanteProssimoSerie({...prima, prossimo_da_vedere:{st:1,ep:1,a_meta:true}}), /Resume/);
assert.match(pulsanteProssimoSerie(dopo), /Continue/);
assert.match(pulsanteProssimoSerie({...dopo, prossimo_da_vedere:{st:1,ep:2,a_meta:true}}), /Resume/);
const parziale = {n:1,pct:7,resto:20};
mostraRipresaSerie({...prima, prossimo_da_vedere:{st:1,ep:1,a_meta:true}, stagioni:[{n:1,episodi:[parziale]}]});
assert.deepEqual(ripresa,[parziale,"S1E1"]);
mostraRipresaSerie(prima);
assert.equal(ripresa[0],undefined);
assert(aggiornaComandiSerie(dopo, prima));
assert.equal(rimozioni, 1);
assert.equal(inserimenti, 1);
const lunga = {...dopo, stagioni: Array.from({length:38}, (_,i) => ({n:i+1,visti:1,hai:2,episodi:[{data_iso:"2001-01-01"},{}]}))};
const html = sceltaStagioni(vociStagioniSerie(lunga), 38);
assert.equal((html.match(/aria-pressed="true"/g)||[]).length,1);
assert.match(html, /data-st="38" aria-pressed="true"/);
assert.match(html, /Season 38 · 2001/);
assert.match(html, /1 of 2 watched · 2 on PC/);
assert.match(html, /aria-expanded="false" aria-controls="stagioni-elenco">All seasons \\(38\\)</);
assert.doesNotMatch(sceltaStagioni(vociStagioniSerie(dopo), 1), /altre-stagioni|striscia/);
assert.doesNotMatch(html, /<select/);
assert.equal((html.match(/data-riepilogo-st=/g)||[]).length,38);
assert.match(riepilogo.innerHTML,/aria-valuenow="50"/);
aggiornaComandiSerie(dopo, dopo);
assert.equal(rimozioni, 1);
assert.equal(inserimenti, 1);
"""
        risultato = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=15)
        self.assertEqual(risultato.returncode, 0, risultato.stderr)

    def test_home_alternate_resume_label_keeps_canonical_payload(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web/app.js").read_text(encoding="utf-8")
        fun = app[app.index("function cardContinua("):app.index("function fila(")]
        script = r"""
const assert = require("node:assert/strict");
const tr = (k,f) => f, esc = x => String(x), immagine = () => "", ICONE = {};
const sxey = (s,e) => "S"+s+"E"+e;
""" + fun + r"""
const c = {tipo:"episodio", serie:"x", titolo:"Serie", st:1, ep:13, st_visuale:2, ep_visuale:1, pct:86, puoi_guardare:true};
const html = cardContinua(c);
assert.match(html,/S2E1/);
assert.match(html,/"st":1,"ep":13/);
assert.match(html,/width:86%/);
assert.doesNotMatch(html,/"st":2,"ep":1/);
delete c.st_visuale; delete c.ep_visuale;
assert.match(cardContinua(c),/S1E13/);
"""
        risultato = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=15)
        self.assertEqual(risultato.returncode, 0, risultato.stderr)

    def test_alternate_season_labels_send_canonical_play_and_watch_coordinates(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web/app.js").read_text(encoding="utf-8")
        comandi = app[app.index("function pulsanteProssimoSerie"):app.index("function mostraRipresaSerie")]
        episodi = app[app.index("function disegnaEpisodi("):app.index("function schedaEpisodio(")]
        marcatura = app[app.index("async function segnaVisto("):app.index("async function extra(")] + app[app.index("function mancaPrima("):app.index("function mostraLacuneSerie(")] + "const mostraLacuneSerie = () => {};"
        script = r"""
const assert = require("node:assert/strict");
const tr = (k,f) => f, esc = x => String(x), sxey = (s,e) => "S"+s+"E"+e;
const ICONE = {}, tinta = () => "", conChiave = x => x;
const SERIE = {id:"s", titolo:"Example", visti:0, prossimo_da_vedere:{st:2,ep:1,st_canonica:1,ep_canonico:13,a_meta:true},
  stagioni:[{n:2,st_canonica:1,episodi:[
    {n:1,st_canonica:1,ep_canonico:13,hai:true,visto:false,pct:42},
    {n:2,st_canonica:1,ep_canonico:14,hai:true,visto:false}]}]};
const STAGIONE = {n:2}, box = {setAttribute(){}, classList:{toggle(){}}, dataset:{}};
const $ = () => box, $$ = () => [];
let REVISIONE_VISTI=0, SALVATAGGI_VISTI=0, HOME={}, calls=[];
let risposta, errore = false;
const api = async (path, body) => {calls.push([path,body]);return errore ? new Promise(resolve => risposta = resolve) : {ok:true};};
const contenuto = {scrollTop: 333, scrollTo({top, behavior}) {assert.equal(behavior,"instant"); this.scrollTop = top;}};
const rotta = () => ({pagina:"serie",arg:"s"});
const avviso = () => {}, aggiornaComandiSerie = () => {contenuto.scrollTop = 0;}, disegnaStagioni = () => {};
""" + comandi + episodi + marcatura + r"""
(async () => {
  const button = pulsanteProssimoSerie(SERIE);
  assert.match(button,/S2E1/);
  assert.match(button,/"st":1,"ep":13/);
  disegnaEpisodi();
  assert.match(box.innerHTML,/"st":1,"ep":13/);
  assert.match(box.innerHTML,/"st":1,"ep":14/);
  assert.match(box.innerHTML,/data-n="1"/);
  await segnaVisto(2,[1,2],true);
  assert.deepEqual(calls,[["/api/visto",{serie:"s",st:1,episodi:[13,14],visto:true}]]);
  assert.equal(SERIE.stagioni[0].episodi[0].pct,42);
  assert.equal(SERIE.stagioni[0].visti,2);
  assert.equal(contenuto.scrollTop,333);
  errore = true;
  const pendente = segnaVisto(2,[1],false);
  assert.equal(contenuto.scrollTop,333);
  contenuto.scrollTop = 517; // user moved during the write
  risposta({ok:false});
  await pendente;
  assert.equal(contenuto.scrollTop,517);
  assert.equal(SERIE.stagioni[0].episodi[0].visto,true);
  assert.equal(SERIE.stagioni[0].episodi[0].pct,42);
  assert.equal(SALVATAGGI_VISTI,0);
})().catch(err=>{console.error(err);process.exitCode=1;});
"""
        esito = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=15)
        self.assertEqual(esito.returncode, 0, esito.stderr)

    def test_refresh_scheda_conserva_focus_e_aggiorna_prossimo(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web/app.js").read_text(encoding="utf-8")
        inizio = app.index("function mostraLacuneSerie(")
        fine = app.index("function disegnaStagioni(", inizio)
        script = """
const assert = require("node:assert/strict");
let RICHIESTA_SERIE = 3, richieste = 0, ridisegni = 0, focus = 0, pronta = false;
const contenuto = {scrollTop: 290, scrollTo: p => assert.equal(p.top, 290),
  set innerHTML(v) { throw Error("Scheda ricostruita"); }};
const episodio = {dataset: {n: 2}};
const pulsante = {closest: s => s.startsWith("#episodi") ? episodio : null,
  hasAttribute: a => a === "data-visto"};
const document = {activeElement: pulsante};
const nuovo = {focus: p => {assert(p.preventScroll); focus++;}};
const scheda = {querySelector: s => {assert.equal(s,"[data-visto]"); return nuovo;}};
const nota = {hidden:true, textContent:""};
const tr = (k, fallback) => k === "web.lacune_episodi" ? "Episodi mancanti" : fallback;
const $ = s => s === "#lacune-episodi" ? nota : s === '#episodi [data-n="2"]' ? scheda : pronta ? {} : null;
const rotta = () => ({pagina:"serie", arg:"s"});
let SERIE = {id:"s", stagioni:[{n:1,episodi:[{n:1},{n:2}]}], prossimo_da_vedere:{st:1,ep:1}};
let STAGIONE = {id:"s",n:1};
const risposta = {...SERIE, prossimo_da_vedere:{st:1,ep:2}, lacune_episodi:[{stagione:1,dal:30,al:43,numero:14}]};
const api = async () => {richieste++; return risposta;};
const aggiornaComandiSerie = () => true;
const disegnaStagioni = silenziosa => {assert(silenziosa); ridisegni++;};
const mostraRipresaSerie = () => {}, sxey = () => "S1E2";
""" + app[inizio:fine] + """
(async () => {
  await paginaSerie("s", {silenziosa:true});
  assert.equal(RICHIESTA_SERIE, 3);
  assert.equal(richieste, 0);
  pronta = true;
  assert(await paginaSerie("s", {silenziosa:true}));
  assert.equal(STAGIONE.n, 1);
  assert.equal(ridisegni, 1);
  assert.equal(focus, 1);
  assert.equal(nota.hidden, false);
  assert.equal(nota.textContent, "Episodi mancanti: S01 E30–E43 (14)");
  risposta.lacune_episodi = [];
  assert(await paginaSerie("s", {silenziosa:true}));
  assert.equal(ridisegni, 1);
  assert.equal(focus, 1);
  assert.equal(nota.hidden, true);
  assert.equal(nota.textContent, "");
})().catch(err => {console.error(err); process.exitCode = 1;});
"""
        esito = subprocess.run([node, "-"], input=script, capture_output=True, text=True,
                               encoding="utf-8", timeout=15)
        self.assertEqual(esito.returncode, 0, esito.stderr)

    def test_refresh_scheda_solo_dopo_conferma_e_con_contesto_corrente(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web" / "app.js").read_text(encoding="utf-8")
        chiusura = app[app.index("async function chiudiPlayer("):app.index("// ---", app.index("async function chiudiPlayer("))]
        flusso = app[app.index("function prossimaSequenzaPlayer("):app.index("function destinazioneSeekPlayer(")]
        script = """
const assert = require("node:assert/strict");
let PLAYER, CHIUSURA_PLAYER, REVISIONE_ROTTA, REVISIONE_VISTI, GENERAZIONE_PLAYER, SALVATAGGI_VISTI, HOME_T, route;
let esito, aggiornamenti, richieste, rimossa, media;
const android = (...args) => media.push(args);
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
""" + flusso + chiusura + """
function prepara() {
  PLAYER = {dati: {serie:"a"}, sid:"sid", video:{pause(){}, removeAttribute(){}, load(){}},
            root:{remove(){ rimossa = true; }}};
  route = {pagina:"serie", arg:"a"};
  REVISIONE_ROTTA = REVISIONE_VISTI = GENERAZIONE_PLAYER = SALVATAGGI_VISTI = 0;
  aggiornamenti = []; richieste = []; media = []; rimossa = false; CHIUSURA_PLAYER = null;
}
(async () => {
  prepara();
  const ok = chiudiPlayer();
  assert(rimossa);
  assert.deepEqual(media, [["playerAttivo", false]]);
  assert.equal(PLAYER, null);
  assert.deepEqual(richieste, [["sid", false, 10, true, false, 1]]);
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
  const fallita = chiudiPlayer(); esito(false);
  await Promise.resolve();
  assert.deepEqual(richieste[1], ["sid", false, 10, false, true, 1]);
  esito(true); await fallita;
  assert.equal(aggiornamenti.length, 0);
  prepara();
  const cambio = chiudiPlayer(false);
  assert.equal(richieste[0][3], false);
  assert.equal(richieste[0][4], true);
  esito(false); await cambio;
  assert(CHIUSURA_PLAYER.stato.chiusureInAttesa.length === 1);
  const chiusuraPendente = CHIUSURA_PLAYER;
  const primaApertura = attendiChiusuraPlayer();
  await Promise.resolve();
  esito(false);
  assert.equal(await primaApertura, false);
  assert.equal(CHIUSURA_PLAYER, chiusuraPendente);
  const secondaApertura = attendiChiusuraPlayer();
  await Promise.resolve();
  esito(true);
  assert.equal(await secondaApertura, true);
  assert.equal(CHIUSURA_PLAYER, null);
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
        fine = app.index("\nif (!contenitoreMisuraMobile()) {", inizio)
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
        fine = app.index("\nif (!contenitoreMisuraMobile()) setInterval(controllaVisione,", inizio)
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
        inizio = app.index("function aggiornaFilaHome(")
        fine = app.index("async function aggiornaHomeSilenziosa", inizio)
        script = """
const assert = require("node:assert/strict");
const firmeFileHome = new Map();
let scritture = 0, collegamenti = 0, pulizie = 0;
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
const FILE_HOME = {continua: elementi => JSON.stringify(elementi)};
const collegaFile = r => { assert.equal(r,radice); collegamenti++; };
""" + app[inizio:fine] + """
aggiornaFilaHome(radice, "continua", [{ep:5}]);
assert.equal(scritture,1);
aggiornaFilaHome(radice, "continua", [{ep:5}]);
assert.equal(scritture,1);
aggiornaFilaHome(radice, "continua", []);
aggiornaFilaHome(radice, "continua", [{ep:6}]);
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
        card = (app[app.index("function idsCodaHome("):app.index("function cardTitolo(")]
                + app[app.index("function cardContinua("):app.index("function fila(")])
        inizio = app.index("function filaContinuaHome(")
        fine = app.index("async function aggiornaHomeSilenziosa", inizio)
        pagina = """
<!doctype html><meta charset="utf-8">
<style>
#contenuto{height:320px;overflow:auto}.scorri{width:180px;overflow:auto;white-space:nowrap}
.card{display:inline-block;width:240px;height:80px}.spazio{height:600px}
</style>
<div id="contenuto"><div class="spazio"></div><div id="hero" data-slide="3">Eroe</div>
<div id="continua-home" tabindex="-1"></div><div id="nuovi-home" tabindex="-1"></div>
<div id="uscita-home"></div><div id="serie-home"></div><div id="anime-home"></div><div id="film-home"></div>
<div id="vuoto-home"></div><div id="altra">Altra fila</div><div class="spazio"></div></div>
<pre id="esito">NON ESEGUITO</pre><script>
const $ = (s,r=document) => r.querySelector(s), $$ = (s,r=document) => [...r.querySelectorAll(s)];
const contenuto = $("#contenuto"), hero = $("#hero"), altra = $("#altra");
let pulizie = 0, HOME = {coda_ids: []}, HOME_T = 0;
const tr = (k, fallback) => fallback;
const cardTitolo = e => '<a class="card" href="#/serie/'+e.id+'">'+e.ep+'</a>';
const esc = x => String(x), sxey = (s,e) => "S"+s+"E"+e, ICONE = {play:"▶"};
const immagine = url => '<img src="'+url+'">';
const fila = (titolo, elementi, card) => elementi.length ? '<section class="fila"><h2>' + titolo +
  '</h2><div class="scorri">' + elementi.map(card).join("")+'</div></section>' : "";
const collegaFile = r => { if ($(".fila",r)) $(".fila",r)._scollegaFila = () => pulizie++; };
""" + card + app[inizio:fine] + """
try {
  const radice = $("#continua-home");
  const verifica = (cond, msg) => { if (!cond) throw new Error(msg); };
  const aggiorna = (continua, nuovi = []) => verifica(aggiornaFileHome({
    continua: continua.map(e => ({tipo:"episodio", serie:e.id, titolo:e.id, st:1,
      sfondo:"data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7",
      puoi_guardare:true, ...e})), nuovi, uscita:[], serie:[], anime:nuovi, film:[]
  }), "refresh fallito");
  aggiorna([{id:"a",ep:1},{id:"b",ep:2}]);
  const primo = $('a[href="#/serie/a"]', radice);
  primo.focus({preventScroll:true});
  contenuto.scrollTop = 500;
  $(".scorri",radice).scrollLeft = 100;
  aggiorna([{id:"a",ep:3},{id:"b",ep:2}]);
  verifica($("#hero") === hero && hero.dataset.slide === "3" && $("#altra") === altra, "carosello o altra fila ricostruiti");
  verifica(contenuto.scrollTop === 500 && $(".scorri",radice).scrollLeft === 100, "scroll perso");
  verifica(document.activeElement.getAttribute("href") === "#/serie/a", "focus perso");
  const corrente = $(".fila",radice);
  aggiorna([{id:"a",ep:3},{id:"b",ep:2}], [{id:"nuova",ep:1}]);
  verifica($(".fila",radice) === corrente, "ridisegno inutile");
  verifica($('#nuovi-home a[href="#/serie/nuova"]') && $("#vuoto-home").hidden, "nuovo arrivo non mostrato");
  verifica($("#nuovi-home h2").textContent === "Appena arrivati", "fila nuovi errata");
  verifica(document.activeElement.getAttribute("href") === "#/serie/a" && contenuto.scrollTop === 500,
    "il nuovo arrivo ha spostato focus o scroll");
  const arrivati = $("#nuovi-home .fila");
  aggiorna([], [{id:"nuova",ep:1}]);
  verifica(!$(".fila",radice) && document.activeElement === radice, "transizione vuota");
  aggiorna([{id:"a",ep:4}], [{id:"nuova",ep:1}]);
  verifica($(".fila",radice) && pulizie === 2, "transizione piena o pulizia");
  verifica($("#nuovi-home .fila") === arrivati, "nuove card ricostruite inutilmente");
  const carta = $(".card-larga", radice), imm = $("img", carta), bottone = $(".play", carta);
  bottone.focus({preventScroll:true});
  aggiorna([{id:"a",ep:4,pct:25,resto:12}], [{id:"nuova",ep:1}]);
  verifica($(".card-larga",radice) === carta && $("img",carta) === imm &&
    $(".avanz i",carta).style.width === "25%" && document.activeElement === bottone,
    "progresso: miniatura o focus ricreati");
  aggiorna([{id:"a",ep:4,pct:63,resto:5}], [{id:"nuova",ep:1}]);
  verifica($("img",carta) === imm && $(".avanz i",carta).style.width === "63%", "progresso non aggiornato");
  aggiorna([{id:"a",ep:4,pct:0}], [{id:"nuova",ep:1}]);
  verifica($(".card-larga",radice) === carta && !$(".avanz",carta), "azzeramento non gestito");
  aggiorna([{id:"a",ep:5,pct:3}], [{id:"nuova",ep:1}]);
  verifica($(".card-larga",radice) !== carta &&
    JSON.parse($(".play",radice).getAttribute("data-guarda")).ep === 5, "episodio cambiato non aggiornato");
  aggiorna([{id:"f",tipo:"film",film:"f",pct:20,resto:30}], [{id:"nuova",ep:1}]);
  const film = $(".card-larga",radice), fotogramma = $("img",film);
  aggiorna([{id:"f",tipo:"film",film:"f",pct:50,resto:15}], [{id:"nuova",ep:1}]);
  verifica($(".card-larga",radice) === film && $("img",film) === fotogramma &&
    $(".sovra .s",film).textContent === "15 min left" && $(".avanz i",film).style.width === "50%",
    "film: tempo residuo o progresso non aggiornato");
  aggiorna([{id:"f",tipo:"film",film:"f",pct:50,resto:15,sfondo:"nuova.jpg"}], [{id:"nuova",ep:1}]);
  verifica($(".card-larga",radice) !== film && $("img",radice).getAttribute("src") === "nuova.jpg",
    "nuova immagine non sostituita");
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

    def test_refresh_episodi_e_spazio_comandi_player_pc_dom_reale(self):
        import glob
        browser = next(iter(glob.glob(r"C:\Program Files*\Microsoft\Edge\Application\msedge.exe")), None)
        browser = browser or shutil.which("msedge") or shutil.which("chrome") or shutil.which("google-chrome")
        if not browser:
            self.skipTest("Browser Chromium non disponibile")
        web = Path(__file__).resolve().parents[1] / "ui_web"
        app = (web / "app.js").read_text(encoding="utf-8")
        coordinate = app[app.index("function coordinateEpisodioSerie("):app.index("function mostraRipresaSerie(")]
        episodi = coordinate + app[app.index("function disegnaEpisodi("):app.index("function schedaEpisodio(")]
        marcatura = app[app.index("async function segnaVisto("):app.index("async function extra(")]
        misure = app[app.index('  const comandi = $(".player-comandi", root);'):app.index("  const fmt = ", app.index('  const comandi = $(".player-comandi", root);'))]
        inizio_offerte = app.index('<div class="player-offerte">')
        offerte = app[inizio_offerte:app.index('<div id="player-errore"', inizio_offerte)]
        css = (web / "app.css").read_text(encoding="utf-8")
        pagina = f'<!doctype html><meta charset="utf-8"><style>{css}</style>' + """
<div id="contenuto"><div style="height:420px"></div><div id="episodi" class="episodi"></div><div style="height:1400px"></div></div><pre id="esito">NON ESEGUITO</pre>
<script>
const $ = (s,r=document) => r.querySelector(s), $$ = (s,r=document) => [...r.querySelectorAll(s)];
const tr = (k,f) => f, esc = x => String(x), conChiave = x => x, tinta = () => "black", ICONE = {};
const sxey = (s,e) => "S"+s+"E"+e;
const SERIE = {id:"s", titolo:"Serie", stagioni:[{n:1,episodi:[
  {n:1, titolo:"Primo", hai:true, visto:true, pct:10, immagine:"data:image/gif;base64,R0lGODdhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"},
  {n:2,titolo:"Secondo",hai:true,visto:false,pct:0}]}, {n:2,episodi:[{n:1,titolo:"Altra stagione",hai:true,visto:false,pct:0}]}],
  prossimo_da_vedere:{st:1,ep:1,a_meta:true}};
const STAGIONE = {id:"s",n:1};
let aperta = null, REVISIONE_VISTI = 0, SALVATAGGI_VISTI = 0, HOME = {};
const contenuto = $("#contenuto");
const api = async () => ({ok:true}), avviso = () => {}, aggiornaComandiSerie = () => {};
const disegnaStagioni = silenziosa => disegnaEpisodi(silenziosa);
const schedaEpisodio = (s,e) => aperta = e;
""" + episodi + marcatura + """
window.addEventListener("load", async () => { try {
  const verifica = (cond,msg) => {if (!cond) throw new Error(msg);};
  // La prova del flash riproduce l'impostazione di movimento normale anche sui runner
  // Windows che disattivano le animazioni tramite le preferenze di sistema.
  for (const regola of document.styleSheets[0].cssRules)
    if (regola.media?.mediaText === "(prefers-reduced-motion: reduce)") regola.media.mediaText = "not all";
  disegnaEpisodi();
  const secondo = $('[data-n="2"]'), immagine = $('[data-n="1"] img');
  verifica(getComputedStyle(secondo).animationName !== "none", "animazione apertura assente");
  SERIE.stagioni[0].episodi[0].pct = 44;
  disegnaEpisodi(true);
  verifica($('[data-n="2"]') === secondo, "episodio invariato ricostruito");
  verifica($('[data-n="1"] img') === immagine, "immagine ricaricata");
  verifica(getComputedStyle($('[data-n="1"]')).animationName === "none", "animazione riavviata nel refresh");
  verifica($('[data-n="1"] .ep-avanz').getAttribute("aria-valuenow") === "44", "progresso obsoleto");
  secondo.click();
  verifica(aperta === SERIE.stagioni[0].episodi[1], "comando scheda obsoleto");
  const visto = $('[data-n="1"] [data-visto]');
  contenuto.scrollTo({top:350, behavior:"instant"});
  visto.focus({preventScroll:true});
  visto.click();
  await Promise.resolve();
  verifica(SERIE.stagioni[0].episodi[0].visto === false && SERIE.stagioni[0].visti === 0, "marcatura manuale non aggiornata");
  verifica($('[data-n="2"]') === secondo && $('[data-n="1"] img') === immagine, "marcatura ha ricostruito schede invariate o immagini");
  verifica(document.activeElement === $('[data-n="1"] [data-visto]'), "focus perso dopo marcatura");
  verifica(contenuto.scrollTop === 350, "posizione persa dopo marcatura");
  verifica($('[data-n="1"] .ep-avanz').getAttribute("aria-valuenow") === "44", "progresso perso dopo marcatura");
  verifica(getComputedStyle($('[data-n="1"]')).animationName === "none", "flash dopo marcatura manuale");
  STAGIONE.n = 2;
  disegnaEpisodi();
  verifica($('[data-n="1"] .t').textContent === "Altra stagione", "contenuto errato dopo cambio stagione");
  verifica(getComputedStyle($('[data-n="1"]')).animationName === "none", "flash dopo cambio stagione");
  STAGIONE.n = 1;
  disegnaEpisodi();
  verifica($('[data-n="1"] .t').textContent === "Primo" && getComputedStyle($('[data-n="1"]')).animationName === "none", "ritorno alla stagione con flash o contenuto errato");
  const root = document.createElement("section"), stato = {};
  root.className = "player-web player-pc";
  root.innerHTML = `<div class="player-palco"><video class="player-video"></video>
    """ + offerte + """</div>
    <div class="player-comandi"><button>Play</button><input type="range" data-azione="barra"></div>`;
  document.body.append(root);
  const salta = $("[data-salta]", root), prossimo = $(".player-prossimo", root);
  salta.textContent = "Salta sigla";
  $("[data-prossimo-testo]", prossimo).textContent = "Prossimo episodio";
  salta.hidden = prossimo.hidden = false;
""" + misure + """
  const verificaSpazio = () => {
    const top = comandi.getBoundingClientRect().top;
    const a=salta.getBoundingClientRect(), b=prossimo.getBoundingClientRect();
    verifica(a.width>0 && a.height>0 && b.width>0 && b.height>0, "offerte nascoste");
    verifica(!(a.left<b.right && a.right>b.left && a.top<b.bottom && a.bottom>b.top), "offerte sovrapposte");
    for (const el of [salta,prossimo]) {
      const r=el.getBoundingClientRect();
      verifica(r.bottom + 9 <= top, "sovrapposizione con i comandi: " + el.className + " " + JSON.stringify({bottom:r.bottom,top}));
    }
    for (const el of [salta,...prossimo.querySelectorAll("button")]) {
      const r=el.getBoundingClientRect(), hit=document.elementFromPoint((r.left+r.right)/2,(r.top+r.bottom)/2);
      verifica(el.contains(hit), "offerta non raggiungibile: " + el.className);
    }
  };
  verificaSpazio();
  comandi.style.paddingBottom = "120px";
  misuraComandi();
  verificaSpazio();
  stato.osservatoreComandi?.disconnect();
  $("#esito").textContent = "SUPERATO";
} catch(e) { $("#esito").textContent = "FALLITO: " + e.message; }});
</script>"""
        with tempfile.TemporaryDirectory() as cartella:
            file = Path(cartella) / "prova.html"
            file.write_text(pagina, encoding="utf-8")
            risultato = subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-first-run",
                                        "--window-size=1280,900", f"--user-data-dir={Path(cartella) / 'profilo'}",
                                        "--dump-dom", file.as_uri()], capture_output=True, text=True,
                                       encoding="utf-8", errors="replace", timeout=60)
        self.assertIn('<pre id="esito">SUPERATO</pre>', risultato.stdout, risultato.stdout[-3000:])

    def test_comandi_player_pc_visibili_a_mezza_larghezza_dom_reale(self):
        """24.05: actual markup and CSS, one iframe viewport per width; controls and panel must be reachable."""
        import glob
        import json
        browser = next(iter(glob.glob(r"C:\Program Files*\Microsoft\Edge\Application\msedge.exe")), None)
        browser = browser or shutil.which("msedge") or shutil.which("chrome") or shutil.which("google-chrome")
        if not browser:
            self.skipTest("Browser Chromium non disponibile")
        web = Path(__file__).resolve().parents[1] / "ui_web"
        app = (web / "app.js").read_text(encoding="utf-8")
        icone = app[app.index("const PIC = {"):]
        icone = icone[:icone.index("\n};") + 3] + app[app.index("let COMANDI ="):app.index("let PLAYER = null")]
        a = app.index('  root.innerHTML = `\n    <button type="button" class="player-chiudi"')
        struttura = app[a:app.index("  document.body.appendChild(root);", a)]
        b = app.index('  const comandi = $(".player-comandi", root);')
        misure = app[b:app.index("  const fmt = ", b)]
        interno = ('<!doctype html><meta charset="utf-8"><style>' + (web / "app.css").read_text(encoding="utf-8")
                   + "</style><script>\n" + """
const $ = (s,r=document) => r.querySelector(s), $$ = (s,r=document) => [...r.querySelectorAll(s)];
const tr = (k,f) => f, esc = x => String(x);
""" + icone + """
window.addEventListener("load", async () => {
  const errori = [], nome = "Serie con un titolo piuttosto lungo · S01E02", stato = {};
  const root = document.createElement("section");
  root.className = "player-web player-pc";
""" + struttura + """
  document.body.appendChild(root);
""" + misure + """
  const raggiungibile = (el, etichetta) => {
    if (!el || !el.getClientRects().length) return errori.push(etichetta + ": assente");
    const r = el.getBoundingClientRect();
    if (r.left < -1 || r.top < -1 || r.right > innerWidth + 1 || r.bottom > innerHeight + 1)
      return errori.push(etichetta + ": fuori vista");
    const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    if (!hit || !(hit === el || el.contains(hit) || hit.contains(el) && hit.matches("label")))
      errori.push(etichetta + ": coperto da " + (hit && hit.className));
  };
  const assesta = () => new Promise(ok => setTimeout(ok, 60));
  try {
    $('.player-comandi [data-azione="successivo"]', root).hidden = false;
    $('.player-comandi [data-azione="pip"]', root).hidden = false;
    const t = $("[data-player-tempo]", root); t.classList.add("due"); t.innerHTML = "<span>1:02:03</span><i> / </i><span>2:04:05</span>";
    root.classList.remove("in-caricamento");
    await assesta(); misuraComandi();
    for (const n of ["barra","volume","tracce","ingranaggio","pip","schermo","successivo"])
      raggiungibile($(`.player-comandi [data-azione="${n}"]`, root), n);
    for (const n of ["play","indietro","avanti"]) raggiungibile($(`.player-centro [data-azione="${n}"]`, root), n);
    for (const ora of $$("[data-player-tempo] span", root)) raggiungibile(ora, "tempo");
    raggiungibile($(".player-chiudi", root), "chiudi");
    raggiungibile($(".player-riduci", root), "riduci");
    const pannello = $(".player-pannello", root);
    $("[data-player-audio-wrap]", root).hidden = false;
    $("[data-player-sottotitoli-wrap]", root).hidden = false;
    // il caso più alto: anche i cursori che compaiono solo con il loro formato
    $("[data-player-zoom-wrap]", root).hidden = $("[data-player-centro-wrap]", root).hidden = false;
    pannello.hidden = false;
    await assesta();
    const p = pannello.getBoundingClientRect(), c = comandi.getBoundingClientRect();
    if (p.top < 0 || p.left < 0 || p.right > innerWidth || p.bottom > c.top) errori.push("pannello fuori posto");
    for (const el of $$("select, input, .player-pannello-voce", pannello)) {
      el.scrollIntoView({block:"nearest"});
      raggiungibile(el, "pannello " + (el.dataset.azione || Object.keys(el.dataset)[0]));
    }
    if (root.scrollTop) errori.push("il player scorre");
    // Negative control: the same check must detect a covered control.
    const prima = errori.length;
    $(".player-video", root).style.cssText = "position:fixed;inset:0;z-index:99";
    raggiungibile($('.player-centro [data-azione="play"]', root), "controllo");
    if (errori.length !== prima + 1) errori.push("controllo negativo inefficace"); else errori.pop();
  } catch (e) { errori.push(String(e)); }
  stato.osservatoreComandi?.disconnect();
  parent.postMessage({larghezza: innerWidth, errori}, "*");
});
</script><body></body>""")
        larghezze = [1440, 960, 768, 641, 624, 600, 500]
        pagina = ('<!doctype html><meta charset="utf-8"><pre id="esito">NON ESEGUITO</pre><script>const esiti={};'
                  'addEventListener("message",e=>{esiti[e.data.larghezza]=e.data.errori;'
                  'document.querySelector("#esito").textContent="ESITO"+JSON.stringify(esiti)+"FINE";});</script>'
                  + "".join(f'<iframe src="interno.html" style="display:block;border:0;width:{n}px;height:680px"></iframe>'
                            for n in larghezze))
        with tempfile.TemporaryDirectory() as cartella:
            (Path(cartella) / "interno.html").write_text(interno, encoding="utf-8")
            file = Path(cartella) / "prova.html"
            file.write_text(pagina, encoding="utf-8")
            risultato = subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-first-run",
                                        "--window-size=1500,5200", "--virtual-time-budget=8000",
                                        f"--user-data-dir={Path(cartella) / 'profilo'}",
                                        "--dump-dom", file.as_uri()], capture_output=True, text=True,
                                       encoding="utf-8", errors="replace", timeout=90)
        self.assertIn('id="esito">ESITO', risultato.stdout, risultato.stdout[-1500:] + risultato.stderr[-1500:])
        esiti = json.loads(risultato.stdout.split('id="esito">ESITO')[1].split("FINE</pre>")[0])
        self.maxDiff = None
        self.assertEqual(esiti, {str(n): [] for n in larghezze})

    def test_righe_home_aggiornate_senza_ricreare_schede_dom_reale(self):
        """24.01/24.14: actual cards and row code; progress, arrivals and removals keep nodes, images, focus and scroll."""
        import glob
        browser = next(iter(glob.glob(r"C:\Program Files*\Microsoft\Edge\Application\msedge.exe")), None)
        browser = browser or shutil.which("msedge") or shutil.which("chrome") or shutil.which("google-chrome")
        if not browser:
            self.skipTest("Browser Chromium non disponibile")
        web = Path(__file__).resolve().parents[1] / "ui_web"
        app = (web / "app.js").read_text(encoding="utf-8")
        def pezzo(inizio, fine):
            a = app.index(inizio)
            return app[a:app.index(fine, a)]
        codice = (pezzo("const ICONE = {", "\n// colore di ripiego") + pezzo("function statoVisione(", "// ------------------------------------------------------------------ home")
                  + pezzo("function filaContinuaHome(", "async function aggiornaHomeSilenziosa")
                  + pezzo("function copertineIntere(", "\n}\nfunction collegaFile") + "\n}\n" + pezzo("function collegaFile(", "\n}\n") + "\n}\n")
        pagina = '<!doctype html><meta charset="utf-8"><style>' + (web / "app.css").read_text(encoding="utf-8") + """</style>
<div id="contenuto"><div class="pagina"><div style="height:500px"></div><div id="continua-home" tabindex="-1"></div><div id="nuovi-home" tabindex="-1"></div><div style="height:1500px"></div></div></div><pre id="esito">NON ESEGUITO</pre><script>
const $ = (s,r=document) => r.querySelector(s), $$ = (s,r=document) => [...r.querySelectorAll(s)];
const tr = (k,f) => f, esc = x => String(x ?? "").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
let HOME = {coda_ids: []}, HOME_T = 0;
const sxey = (s,e) => "S"+s+"E"+e, contenuto = $("#contenuto"), linkTitolo = () => "#", sfondoApp = () => {};
const GIF = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7";
const immagine = u => `<img alt="" src="${u}">`;
""" + codice + """
window.addEventListener("load", async () => { try {
  const verifica = (c,m) => { if (!c) throw new Error(m); };
  for (const regola of document.styleSheets[0].cssRules)
    if (regola.media?.mediaText === "(prefers-reduced-motion: reduce)") regola.media.mediaText = "not all";
  const nuovi = $("#nuovi-home"), continua = $("#continua-home");
  const film = (n, altro = {}) => ({id:"f"+n, tipo:"film", titolo:"Film "+n, poster:GIF, voto:7, ...altro});
  const schede = r => $$(".scorri > .card", r);
  let elenco = Array.from({length:14}, (_, n) => film(n));
  aggiornaFilaHome(nuovi, "nuovi", elenco);
  const prima = schede(nuovi), immagini = prima.map(c => $("img", c)), riga = $(".fila", nuovi);
  const scorri = $(".scorri", nuovi);
  scorri.scrollTo({left:300, behavior:"instant"});
  const linkFilm = $("a.card-link", prima[3]);
  verifica(linkFilm?.getAttribute("href") === "#/film/f3", "collegamento film");
  linkFilm.focus({preventScroll:true});
  contenuto.scrollTo({top:260, behavior:"instant"});
  const x0 = scorri.scrollLeft, y0 = contenuto.scrollTop;   // scroll snapping may adjust the requested values
  verifica(x0 > 100 && y0 > 100 && document.activeElement === linkFilm, "condizioni iniziali: " + [x0, y0]);
  let mutazioni = 0;
  const spia = new MutationObserver(m => mutazioni += m.filter(x => [...x.addedNodes, ...x.removedNodes].some(n => n.nodeName === "IMG" || n.classList?.contains("card"))).length);
  spia.observe(document.body, {childList:true, subtree:true});
  const intatto = m => {
    verifica($(".fila", nuovi) === riga && schede(nuovi).filter(c => prima.includes(c)).length >= 13, m + ": schede ricreate");
    verifica(document.activeElement === linkFilm, m + ": fuoco perso");
    verifica(Math.abs(scorri.scrollLeft - x0) <= 2 && contenuto.scrollTop === y0, m + ": posizione persa " + [x0, scorri.scrollLeft, y0, contenuto.scrollTop]);
    verifica(schede(nuovi).every(c => getComputedStyle(c).animationName === "none"), m + ": animazione riavviata");
  };
  // Repeated progress of the film being played, including the first one that creates the bar.
  for (const pct of [1, 2, 40, 41, 97]) {
    elenco = elenco.map((f, n) => n === 1 ? {...f, percentuale:pct} : f);
    aggiornaFilaHome(nuovi, "nuovi", elenco);
    intatto("avanzamento " + pct);
    verifica($(".avanz i", prima[1]).style.width === pct + "%" && $(".stato-visione", prima[1]).classList.contains("iniziato"), "avanzamento non mostrato " + pct);
  }
  await Promise.resolve();
  verifica(mutazioni === 0 && schede(nuovi).every((c, n) => $("img", c) === immagini[n]), "copertine o schede toccate: " + mutazioni);
  elenco = elenco.map((f, n) => n === 1 ? {...f, percentuale:0, visto:true} : f);
  aggiornaFilaHome(nuovi, "nuovi", elenco);
  verifica(!$(".avanz", prima[1]) && $(".stato-visione", prima[1]).classList.contains("completo"), "film finito non aggiornato");
  // Arrival, removal and reorder.
  elenco = [film(99), ...elenco.slice(0, 13)];
  aggiornaFilaHome(nuovi, "nuovi", elenco);
  verifica(schede(nuovi).length === 14 && schede(nuovi)[0].textContent.includes("Film 99") && schede(nuovi)[4] === prima[3] && !prima[13].isConnected, "arrivo e uscita errati");
  verifica(document.activeElement === linkFilm && contenuto.scrollTop === y0, "arrivo: fuoco o pagina persi");
  verifica(getComputedStyle(schede(nuovi)[5]).animationName === "none", "arrivo: animazione riavviata");
  aggiornaFilaHome(nuovi, "nuovi", [elenco[2], elenco[0], elenco[1]]);
  verifica(schede(nuovi).map(c => $(".titolo", c).textContent).join() === "Film 1,Film 99,Film 0" && $(".conta", nuovi).textContent === "3", "ordine o conteggio errati");
  // Changed artwork is a new card; a locally replaced broken cover survives an unrelated progress update.
  const uno = schede(nuovi)[0], ripiego = document.createElement("div");
  ripiego.className = "segnaposto"; $("img", uno).replaceWith(ripiego);
  aggiornaFilaHome(nuovi, "nuovi", [{...elenco[2], visto:false, percentuale:5}, elenco[0], {...elenco[1], poster:GIF + "#nuova"}]);
  verifica(schede(nuovi)[0] === uno && ripiego.isConnected && $(".avanz", uno), "copertina di ripiego persa");
  verifica($("img", schede(nuovi)[2]).getAttribute("src").endsWith("#nuova"), "copertina nuova non mostrata");
  // Arrows keep exactly one listener after many updates and never leave a dark band.
  let passi = 0; $(".scorri", nuovi).scrollTo = () => passi++;
  const dx = $(".freccia.dx", nuovi); dx.disabled = false; dx.click();
  verifica(passi === 1, "freccia collegata piu volte: " + passi);
  verifica(getComputedStyle(dx).backgroundImage === "none", "fascia scura della freccia");
  // Continue watching: one title leaves, the other card stays the same node.
  const ep = (id, n, altro = {}) => ({tipo:"episodio", serie:id, titolo:id, st:1, ep:n, pct:10, punto_s:60, poster:GIF, gruppo:"serie", serie_visti:1, serie_totale:9, puoi_guardare:true, ...altro});
  aggiornaFilaHome(continua, "continua", [ep("a",1), ep("b",2)]);
  const b = schede(continua)[1];
  aggiornaFilaHome(continua, "continua", [ep("b",2,{pct:12})]);
  verifica(schede(continua).length === 1 && schede(continua)[0] === b && $(".cc-ep b", b).textContent === "12%", "Continua: scheda rimasta ricreata");
  aggiornaFilaHome(continua, "continua", [ep("c",1,{gruppo:"anime"}), ep("b",2,{pct:12})]);
  verifica(schede(continua)[1] === b && $$("[data-filtro-home]", continua).length === 4, "Continua: aggiunta o filtri errati");
  $("#esito").textContent = "SUPERATO";
} catch(e) { $("#esito").textContent = "FALLITO: " + e.message; } });
</script>"""
        with tempfile.TemporaryDirectory() as cartella:
            file = Path(cartella) / "prova.html"
            file.write_text(pagina, encoding="utf-8")
            risultato = subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-first-run",
                                        "--window-size=1280,900", f"--user-data-dir={Path(cartella) / 'profilo'}",
                                        "--dump-dom", file.as_uri()], capture_output=True, text=True,
                                       encoding="utf-8", errors="replace", timeout=60)
        self.assertIn('<pre id="esito">SUPERATO</pre>', risultato.stdout,
                      risultato.stdout[risultato.stdout.find('<pre id="esito"'):][:600] + risultato.stderr[-800:])

    def test_preferenza_sottotitoli_film_non_indice(self):
        import shutil
        if not shutil.which("node"):
            self.skipTest("Node non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web/app.js").read_text(encoding="utf-8")
        codice = app[app.index("function chiavePreferenzaSub("):app.index("function nomeTraccia(")]
        js = 'const assert = require("node:assert/strict");\n' + codice + r"""
assert.equal(chiavePreferenzaSub({film:"a"}),chiavePreferenzaSub({film:"b"}));
assert.notEqual(chiavePreferenzaSub({film:"a"}),chiavePreferenzaSub({serie:"a"}));
assert.notEqual(chiavePreferenzaSub({serie:"a"}),chiavePreferenzaSub({serie:"b"}));
const pref = descriviSub({indice:4,lingua:"ita",nome:"Full",forzati:false});
const prossimo=[{indice:4,lingua:"ita",nome:"Forced",forzati:true},{indice:8,lingua:"ita",nome:"Completi",disegna:true,forzati:false}];
assert.equal(trovaPreferenzaSub(prossimo,pref),null); // no new burn-in for a text preference
assert.equal(trovaPreferenzaSub(prossimo,{...pref,disegna:true}).indice,8);
assert.equal(trovaPreferenzaSub(prossimo,"off"),null);
assert.equal(trovaPreferenzaSub(prossimo,{lingua:"fra",nome:"French"}),null);
assert.equal(trovaPreferenzaSub(prossimo,{lingua:"ita",nome:"Forced"}).indice,4);
"""
        r = subprocess.run([shutil.which("node"), "-"], input=js, capture_output=True, text=True, timeout=15, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_menu_e_filtri_continua_a_guardare_dom_reale(self):
        """Home 2.0: actual card, menu, undo and filter code; only network and navigation are simulated."""
        import glob
        browser = next(iter(glob.glob(r"C:\Program Files*\Microsoft\Edge\Application\msedge.exe")), None)
        browser = browser or shutil.which("msedge") or shutil.which("chrome") or shutil.which("google-chrome")
        if not browser:
            self.skipTest("Browser Chromium non disponibile")
        web = Path(__file__).resolve().parents[1] / "ui_web"
        app = (web / "app.js").read_text(encoding="utf-8")
        def pezzo(inizio, fine):
            a = app.index(inizio)
            return app[a:app.index(fine, a)]
        codice = (pezzo("const ICONE = {", "\n// colore di ripiego")
                  + pezzo("function idsCodaHome(", "function cardTitolo(")
                  + pezzo("function cardContinua(", "// ------------------------------------------------------------------ home")
                  + pezzo("function filaContinuaHome(", "async function aggiornaHomeSilenziosa")
                  + pezzo("let MENU_SCHEDA = null;", "function collegaFile(")
                  + pezzo("function copertineIntere(", "\n}\nfunction collegaFile") + "\n}\n" + pezzo("function collegaFile(", "\n}\n") + "\n}\n")
        self.assertEqual(codice.count("const ATTESA_VISTO = 8000;"), 1)
        codice = codice.replace("const ATTESA_VISTO = 8000;", "const ATTESA_VISTO = 150;")
        pagina = '<!doctype html><meta charset="utf-8"><style>' + (web / "app.css").read_text(encoding="utf-8") + """</style>
<div id="contenuto"><div class="pagina"><div id="continua-home" tabindex="-1"></div></div></div><div id="avvisi"></div><pre id="esito">NON ESEGUITO</pre><script>
const $ = (s,r=document) => r.querySelector(s), $$ = (s,r=document) => [...r.querySelectorAll(s)];
const tr = (k,f) => f, esc = x => String(x ?? "").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
const sxey = (s,e) => "S"+s+"E"+e, immagine = () => "", conChiave = x => x, TELEFONO = false, contenuto = $("#contenuto");
const linkTitolo = () => "#", cardTitolo = () => "";
let HOME = {coda_ids: ["f"]}, HOME_T = 1, rete = true, REVISIONE_VISTI = 0;
const rotta = () => ({pagina:"home"}), richiesteContinua = [];
const api = async (url, corpo) => { richiesteContinua.push([url,corpo]); return {ok:rete,annulla:"token"}; };
const lettori = [], tv = [], azioni = [], richieste = [], messaggi = [];
const apriPlayer = (...a) => lettori.push(a), guardaSu = (...a) => tv.push(a);
const fai = async (...a) => { azioni.push(a); return {ok:true}; }, avviso = t => messaggi.push(t);
const aggiornaHomeSilenziosa = async () => {};
window.fetch = async (url, o) => { richieste.push([url, o.keepalive, JSON.parse(o.body)]); return {ok:rete, json:async()=>({ok:rete})}; };
""" + codice + """
window.addEventListener("load", async () => { try {
  const verifica = (c,m) => { if (!c) throw new Error(m); };
  const attesa = ms => new Promise(ok => setTimeout(ok, ms));
  const radice = $("#continua-home");
  const voci = [
    {tipo:"episodio", serie:"a", titolo:"L'attacco <b>", st:2, ep:6, pct:60, punto_s:872, gruppo:"anime", serie_visti:34, serie_totale:100, puoi_guardare:true, successivo:{st:2,ep:7}, protetto:false},
    {tipo:"film", film:"f", titolo:"Film", pct:20, resto:30, punto_s:3723, gruppo:"film", puoi_guardare:true, protetto:true}];
  const disegna = v => aggiornaFilaHome(radice, "continua", v);
  disegna(voci);
  const [serie, film] = $$(".card-continua");
  verifica(!$(".coda-rapida", serie) && $(".coda-rapida", film)?.getAttribute("aria-pressed") === "true", "stato coda film");
  verifica($(".cc-etichetta",serie).textContent === "Resume 14:32" && $(".cc-etichetta",film).textContent === "Resume 1:02:03", "minuto di ripresa errato");
  verifica($(".cc-ep b",serie).textContent === "60%" && $(".cc-serie b",serie).textContent === "34%" && !$(".cc-serie",film), "avanzamenti errati");
  verifica(!$(".t b",serie), "titolo non protetto");
  document.getAnimations().forEach(a => a.finish());   // the entry animation scales the card
  // Geometry: artwork beside the text, every action fully inside the card and reachable.
  for (const card of [serie, film]) {
    const c = card.getBoundingClientRect(), i = $(".imm",card).getBoundingClientRect(), t = $(".cc-corpo",card).getBoundingClientRect();
    verifica(i.right <= t.left + 1 && i.height >= c.height - 4 && i.width > 80, "copertina non affiancata");
    for (const b of $$("button",card)) {
      const r = b.getBoundingClientRect(), sotto = document.elementFromPoint(r.left + r.width/2, r.top + r.height/2);
      verifica(r.width >= 40 && r.height >= 40 && r.left >= t.left && r.right <= c.right && r.bottom <= c.bottom && b.contains(sotto), "pulsante tagliato o coperto: " + [b.className, r.left, r.top, r.width, r.height, c.right, c.bottom, t.left, sotto?.className]);
    }
  }
  // Progress and minute update in place.
  disegna([{...voci[0], pct:61, punto_s:900}, voci[1]]);
  verifica($(".card-continua") === serie && $(".cc-etichetta",serie).textContent === "Resume 15:00"
    && $(".play",serie).getAttribute("aria-label").includes("15:00") && $(".cc-ep b",serie).textContent === "61%", "aggiornamento non sul posto");
  // Filters
  const filtro = v => $(`[data-filtro-home][data-valore="${v}"]`);
  verifica(filtro("serie") && filtro("film") && filtro("anime"), "manca un filtro");
  FILTRI_HOME.continua = "serie"; applicaStatoFila(radice, "continua");
  verifica($$(".niente-filtro").length === 1 && serie.hidden && film.hidden, "filtro vuoto senza spiegazione");
  // The delegated click handler lives with the online rows: apply the same state directly.
  FILTRI_HOME.continua = "film"; applicaStatoFila(radice, "continua");
  verifica(!$(".niente-filtro") && serie.hidden && !film.hidden && filtro("film").getAttribute("aria-pressed") === "true", "filtro non applicato");
  disegna([{...voci[0], ep_titolo:"cambiato"}, voci[1]]);
  verifica($$(".card-continua")[0].hidden, "filtro perso dopo il ridisegno");
  disegna([voci[0]]);
  verifica(!$(".card-continua").hidden && FILTRI_HOME.continua === "tutti", "filtro rimasto su un gruppo assente");
  disegna(voci);
  // Menu: keyboard, geometry, dismissal
  const punti = i => $$("[data-menu-continua]")[i];
  const testi = () => $$("#menu-scheda button").map(b => b.textContent);
  const scegli = n => $$("#menu-scheda button")[n].click();
  punti(0).click();
  verifica(testi().length === 7 && testi()[3] === "Next episode (S2E7)" && testi()[5] === "Remove from Continue watching" && testi()[6] === "Details", "voci serie: " + testi());
  verifica(punti(0).getAttribute("aria-expanded") === "true" && document.activeElement === $$("#menu-scheda button")[0], "fuoco iniziale");
  const q = $("#menu-scheda").getBoundingClientRect();
  verifica(q.left >= 0 && q.top >= 0 && q.right <= innerWidth && q.bottom <= innerHeight, "menu fuori vista");
  const tasto = k => document.activeElement.dispatchEvent(new KeyboardEvent("keydown", {key:k, bubbles:true, cancelable:true}));
  tasto("ArrowUp"); verifica(document.activeElement === $$("#menu-scheda button")[6], "freccia su");
  tasto("Escape"); verifica(!$("#menu-scheda") && document.activeElement === punti(0), "Esc non restituisce il fuoco");
  punti(0).click(); document.body.dispatchEvent(new PointerEvent("pointerdown", {bubbles:true}));
  verifica(!$("#menu-scheda"), "clic esterno non chiude");
  punti(1).click();
  verifica(testi().length === 6 && testi()[4] === "Remove from Continue watching" && testi()[5] === "Details" && !testi().some(t => t.startsWith("Next")), "voci film");
  verifica($('#menu-scheda [role="menuitemcheckbox"]').getAttribute("aria-checked") === "true", "protezione non indicata");
  scegli(3); await attesa(0);
  verifica(JSON.stringify(azioni) === '[["titolo_proteggi",{"film":"f","valore":false}]]', "protezione errata " + JSON.stringify(azioni));
  punti(0).click(); scegli(1);
  punti(0).click(); scegli(2);
  punti(0).click(); scegli(3);
  verifica(lettori[0][2] === "inizio" && lettori[0][0].ep === 6 && lettori[1][0].ep === 7 && tv[0][0].ep === 6, "azioni di visione errate");
  // Hide/undo uses its own endpoint and token, never the watched or delete endpoints.
  punti(1).click(); scegli(4); await attesa(0);
  verifica(richiesteContinua.length === 1 && richiesteContinua[0][0] === "/api/continua" && richiesteContinua[0][1].film === "f" && !richieste.length && $(".avviso-annulla button"), "rimozione non inviata");
  $(".avviso-annulla button").click(); await attesa(0);
  verifica(richiesteContinua.length === 2 && richiesteContinua[1][1].annulla === "token" && richiesteContinua[1][1].film === "f" && !richieste.length && !$(".avviso-annulla"), "annullamento rimozione errato");
  rete = false; punti(0).click(); scegli(5); await attesa(0);
  verifica(messaggi.at(-1).includes("Not saved") && !$(".avviso-annulla") && !richieste.length, "rimozione fallita non segnalata");
  rete = true;
  // Watched: undo sends nothing; confirmation is sent once and only after the delay.
  punti(0).click(); scegli(0);
  verifica($$(".card-continua")[0].classList.contains("in-attesa") && !richieste.length, "visto inviato subito");
  $(".avviso-annulla button").click();
  await attesa(250);
  verifica(!richieste.length && !$(".in-attesa") && !$(".avviso-annulla"), "annullamento non rispettato");
  punti(0).click(); scegli(0); await attesa(250);
  verifica(richieste.length === 1 && richieste[0][1] === true && JSON.stringify(richieste[0][2]) === '{"serie":"a","st":2,"ep":6,"visto":true}', "conferma errata");
  verifica($$(".card-continua")[0].hidden && !$$(".card-continua")[1].hidden, "scheda vista ancora presente");
  rete = false;
  punti(1).click(); scegli(0); await attesa(250);
  verifica(messaggi.at(-1).includes("not saved") && !$$(".card-continua")[1].hidden && !$$(".card-continua")[1].classList.contains("in-attesa"), "errore non recuperato");
  rete = true;
  punti(1).click(); scegli(0);
  window.dispatchEvent(new Event("pagehide"));
  verifica(richieste.length === 3 && richieste[2][2].film === "f", "visto perso chiudendo la pagina");
  $("#esito").textContent = "SUPERATO";
} catch(e) { $("#esito").textContent = "FALLITO: " + e.message; } });
</script>"""
        with tempfile.TemporaryDirectory() as cartella:
            file = Path(cartella) / "prova.html"
            file.write_text(pagina, encoding="utf-8")
            risultato = subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-first-run",
                                        "--window-size=1280,900", "--virtual-time-budget=6000",
                                        f"--user-data-dir={Path(cartella) / 'profilo'}",
                                        "--dump-dom", file.as_uri()], capture_output=True, text=True,
                                       encoding="utf-8", errors="replace", timeout=60)
        self.assertIn('<pre id="esito">SUPERATO</pre>', risultato.stdout,
                      risultato.stdout[risultato.stdout.find('<pre id="esito"'):][:600] + risultato.stderr[-800:])

    def test_menu_in_alto_su_pc_e_in_basso_sul_telefono_dom_reale(self):
        """Actual page, CSS and menu code at desktop, snapped and phone widths, with native window buttons."""
        import glob
        import json
        browser = next(iter(glob.glob(r"C:\Program Files*\Microsoft\Edge\Application\msedge.exe")), None)
        browser = browser or shutil.which("msedge") or shutil.which("chrome") or shutil.which("google-chrome")
        if not browser:
            self.skipTest("Browser Chromium non disponibile")
        web = Path(__file__).resolve().parents[1] / "ui_web"
        app = (web / "app.js").read_text(encoding="utf-8")
        a = app.index("let BARRA =")
        codice = app[a:app.index("if (!contenitoreMisuraMobile()) { setInterval(aggiornaStato", a)]
        codice += app[app.index("let VISIONI_CHIUSE"):app.index("async function aggiornaStato(")]
        pic = app.index("const PIC = {")
        codice += app[pic:app.index("\n};", pic) + 3] + "\nvar api = async () => ({ ok: true }), aggiornaStato = () => {}, avviso = () => {};"
        fila = app.index("function copertineIntere(")
        codice += "\n" + app[fila:app.index("\n}\n", app.index("function collegaFile(", fila)) + 3] + "\nconst ICONE = {}, applicaStatoFila = () => {}, sfondoApp = () => {};"
        pagine = (web / "pagine.js").read_text(encoding="utf-8")
        seguono = pagine.index("window.avvisiSeguono")
        codice += "\nvar " + pagine[seguono + len("window."):pagine.index("\n};", seguono) + 3]
        interno = (web / "index.html").read_text(encoding="utf-8")
        interno = interno.replace('<link rel="stylesheet" href="/app.css">', "<style>" + (web / "app.css").read_text(encoding="utf-8") + "</style>")
        self.assertEqual(interno.count('<script src="/app.js"></script>'), 1)
        interno = interno.replace('<script src="/pagine.js"></script>', "").replace('<script src="/app.js"></script>', "<script>" + """
const $ = (s,r=document) => r.querySelector(s), $$ = (s,r=document) => [...r.querySelectorAll(s)];
const tr = (k,f) => f, esc = x => String(x), ANDROID = null, Ascolto = { id: () => "questo" };
""" + codice + """
window.addEventListener("load", async () => {
  const errori = [], pc = innerWidth > 640;
  const attesa = () => new Promise(ok => setTimeout(ok, 80));
  const vede = (el, nome) => {
    const r = el?.getBoundingClientRect();
    if (!r || !r.width) { errori.push(nome + ": assente"); return null; }
    if (r.left < -1 || r.top < -1 || r.right > innerWidth + 1 || r.bottom > innerHeight + 1) errori.push(nome + ": fuori vista");
    const h = document.elementFromPoint(r.left + r.width/2, r.top + r.height/2);
    if (!h || !(el === h || el.contains(h))) errori.push(nome + ": coperto da " + (h?.id || h?.className));
    return r;
  };
  try {
    if (pc) { document.body.classList.add("cornice"); $("#comandi-finestra").hidden = false; }
    $("#stato").innerHTML = '<button class="pillola agg">Aggiorna alla 1.8.0-beta.25</button><span class="pillola"><span class="rotella"></span>Aggiorno la libreria</span>';
    $("#campana-nuove").hidden = false; $("#campana-nuove").textContent = "9+";
    menuTelefono();
    scegliBarra(["da_recuperare", "attivita"]);   // the longest names there are
    $('#barra a[data-pagina="uscite"]').classList.add("attiva");
    segnaAltro();
    await attesa();
    const attese = ["home","serie","anime","film"].concat(pc ? ["uscite"] : [], innerWidth >= 1840 ? BARRA : []);
    const visibili = $$("#barra .voci a[data-pagina]").filter(x => x.getClientRects().length).map(x => x.dataset.pagina);
    if (visibili.slice().sort().join() !== attese.slice().sort().join()) errori.push("voci: " + visibili);
    const altro = $("#barra-altro");
    const zone = attese.map(k => vede($(`#barra a[data-pagina="${k}"]`), k)).concat([vede(altro, "altro"), vede($(".cerca-veloce"), "ricerca"), vede($("#campana"), "campana")], innerWidth > 760 ? [vede($("#vai-impostazioni"), "impostazioni")] : []);
    if (pc) for (const id of ["cf-riduci","cf-ingrandisci","cf-chiudi"]) zone.push(vede($("#" + id), id));
    zone.forEach((r, i) => zone.slice(i + 1).forEach(q => {
      if (r && q && r.left < q.right - 1 && q.left < r.right - 1 && r.top < q.bottom - 1 && q.top < r.bottom - 1) errori.push("sovrapposti " + i);
    }));
    if (pc && zone.some(r => r && r.top > 66)) errori.push("menu non in alto");
    if (!pc && zone[0].top < innerHeight / 2) errori.push("menu del telefono non in basso");
    const casella = $(".cerca-veloce").getBoundingClientRect(), campo = $("#cerca-input").getBoundingClientRect();
    if (campo.right > casella.right) errori.push("testo della ricerca fuori dal riquadro");
    if ($(".cerca-veloce").getBoundingClientRect().width < 100) errori.push("ricerca troppo stretta");
    if (altro.classList.contains("attiva") === pc) errori.push("sezione attiva segnalata nel posto sbagliato");
    for (const k of $$("#barra a[data-pagina]")) if (!k.querySelector("svg *")) errori.push(k.dataset.pagina + ": senza icona");
    for (const k of attese) if (!$(`#barra a[data-pagina="${k}"]`).textContent.trim()) errori.push(k + ": senza nome");
    altro.click();
    // Read focus at once: the other iframes of this fixture take it away as soon as they run.
    const fuocoNelPannello = $("#foglio-altro").contains(document.activeElement);
    await attesa();
    const pannello = $$("#foglio-altro a").filter(x => x.getClientRects().length).map(x => x.dataset.paginaFoglio);
    const tutte = $$("#barra a[data-pagina]").map(x => x.dataset.pagina);
    if ([...new Set(attese.concat(pannello, innerWidth > 760 ? ["impostazioni"] : []))].length !== new Set(tutte).size || pannello.includes("impostazioni") === innerWidth > 760) errori.push("pagine irraggiungibili: " + pannello);
    if (pc) {
      const r = $(".foglio-corpo").getBoundingClientRect();
      if (r.left < 0 || r.right > innerWidth || r.top < 60 || r.bottom > innerHeight) errori.push("pannello fuori vista");
      if (!fuocoNelPannello) errori.push("fuoco non nel pannello");
      $("#foglio-altro a").dispatchEvent(new KeyboardEvent("keydown", {key:"Escape", bubbles:true}));
      if (!$("#foglio-altro").hidden || document.activeElement !== altro) errori.push("Esc non chiude o perde il fuoco");
    }
    if (document.documentElement.scrollWidth > innerWidth) errori.push("scorrimento orizzontale");
    // What is playing elsewhere: a small card only while it lasts; hidden by hand it comes back with the next title.
    const film = { titolo: "Un film dal titolo davvero molto lungo che non ci sta", dove: "Samsung TV", sessione: "mc:tv", vai: "#/film/x", pct: 40, mancano: 70 };
    const carte = () => $$("#visione .visione").filter(x => x.getClientRects().length).length, quante = innerWidth > 640 ? 1 : 0;
    mostraVisione([film, { titolo: "Mio", dove: "PC", sessione: "mc:questo" }]);
    if (carte() !== quante) errori.push("riquadro di quello in visione: " + carte());
    if (quante) {
      vede($("#visione a"), "in visione"); vede($("#visione button"), "nascondi");
      $("#visione button").click(); if (carte()) errori.push("nascosto ma ancora lì");
      mostraVisione([film]); if (carte()) errori.push("tornato da solo");
      mostraVisione([{ ...film, titolo: "Un altro" }]); if (carte() !== 1) errori.push("non torna col titolo dopo");
    }
    if (quante) {   // commands inside the card: a film has no other episodes, nothing is cut, the bar in the hand is not taken away
      const ep = { titolo: "Dark S01E02 con un titolo molto lungo", dove: "TV Samsung UE50U8090FUXZT", sessione: "mc:tv2", vai: "#/serie/x", pausa: true, mancano: 40, pos: 600, durata: 3000, prima: true, dopo: true };
      const tasti = () => $$("#visione [data-visione-cmd]").map(x => x.dataset.visioneCmd).join();
      mostraVisione([ep]); if (tasti() !== "prima,riprendi,dopo") errori.push("comandi della serie: " + tasti());
      if ($$("#visione b, #visione small").some(x => x.scrollWidth > x.clientWidth || x.scrollHeight > x.clientHeight + 1)) errori.push("testo tagliato");
      if ($(".visione").offsetHeight > 150 || $(".visione").offsetWidth > 380) errori.push("riquadro troppo grande: " + $(".visione").offsetHeight);
      if ($(".visione-tempo").textContent !== "10:00") errori.push("tempo: " + $(".visione-tempo").textContent);
      const mandati = [], prima = window.api; window.api = async (p, c) => { mandati.push(p + JSON.stringify(c)); return { ok: true, visione: [ep] }; };
      const barra = $("#visione input"); barra.value = 1200; barra.dispatchEvent(new Event("input", { bubbles: true }));
      mostraVisione([{ ...ep, mancano: 39 }]); if ($("#visione input") !== barra || barra.value !== "1200") errori.push("barra persa mentre si trascina");
      barra.dispatchEvent(new Event("change", { bubbles: true })); $('[data-visione-cmd="dopo"]').click(); await attesa();
      window.api = prima;
      if (mandati.join() !== '/api/comanda{"sessione":"mc:tv2","comando":"vai","pos":1200},/api/comanda{"sessione":"mc:tv2","comando":"dopo"}') errori.push("ordini: " + mandati);
      mostraVisione([{ ...ep, prima: false, dopo: false, pausa: false }]); if (tasti() !== "pausa") errori.push("comandi del film: " + tasti());
    }
    mostraVisione([]); if ($("#visione").innerHTML) errori.push("resta a visione finita");
    // On the PC every row shows whole posters only (owner, 25 Dec), at the start, after an arrow and at the end.
    if (innerWidth > 640) {
      document.body.insertAdjacentHTML("beforeend", `<div class="fila" id="riga-intera" style="position:fixed;left:0;right:0;top:0"><div class="scorri senza-animazione">${'<div class="card"><div class="imm"></div></div>'.repeat(40)}</div></div>`);
      collegaFile();
      const r = $("#riga-intera .scorri"); r.style.scrollBehavior = "auto";
      const interi = (quando) => {
        const f = r.getBoundingClientRect(), viste = $$(".card", r).map(x => x.getBoundingClientRect()).filter(x => x.right > f.left + 1 && x.left < f.right - 1);
        if (viste.length < 3 || viste.some(x => x.left < f.left - 1 || x.right > f.right + 1)) errori.push("copertine tagliate " + quando);
        return viste.length;
      };
      const n = interi("all'inizio");
      r.scrollLeft = r.clientWidth + 2; await attesa(); interi("dopo una pagina");
      if (Math.round($$(".card", r)[n].getBoundingClientRect().left - r.getBoundingClientRect().left) !== 7) errori.push("la freccia salta delle copertine");
      // The arrow moves a whole block, and two quick clicks two blocks (owner, 25 Dec: «not one title at a time»).
      const mete = [], freccia = $("#riga-intera .freccia.dx"), blocco = r.clientWidth + 2, max = r.scrollWidth - r.clientWidth;
      r.scrollLeft = 0; await attesa();
      r.scrollTo = ({ left }) => mete.push(left);   // still moving: the second click counts from where the first one is going
      freccia.click(); freccia.click();
      delete r.scrollTo;
      if (Math.abs(mete[0] - blocco) > 1 || Math.abs(mete[1] - Math.min(2 * blocco, max)) > 1) errori.push(`frecce a blocchi: ${mete} invece di ${blocco}`);
      r.scrollLeft = 1e6; await attesa(); interi("in fondo");
      $("#riga-intera").remove();
    }
    // The row on the Home stayed at the minute it had when the Home was opened (owner, 25 Dec: TV at 12:39, row at minute 2).
    let riletti = 0;
    window.avvisiHome = () => { riletti++; };
    document.body.insertAdjacentHTML("beforeend", `<div id="avvisi-home"><small data-minuto="mc:tv|Dan da Dan S01E09">2</small></div>`);
    const riga = $("[data-minuto]"), tv = { titolo: "Dan da Dan S01E09", dove: "TV", sessione: "mc:tv", pos: 759 };
    avvisiSeguono([tv]); if (!/12/.test(riga.textContent) || riletti) errori.push("minuto fermo: " + riga.textContent + " " + riletti);
    avvisiSeguono([{ ...tv, titolo: "Dan da Dan S01E10" }]); if (riletti !== 1) errori.push("episodio cambiato, riga di prima");
    avvisiSeguono([]); if (riletti !== 2) errori.push("visione finita, la riga resta");
  } catch (e) { errori.push(String(e)); }
  parent.postMessage({larghezza: innerWidth, errori}, "*");
});
</script>""")
        larghezze = [1920, 1840, 1839, 1481, 1480, 1440, 1424, 1400, 1381, 1300, 1200, 1101, 1000, 861, 860, 761, 760, 641, 640, 390]
        pagina = ('<!doctype html><meta charset="utf-8"><pre id="esito">NON ESEGUITO</pre><script>const esiti={};'
                  'addEventListener("message",e=>{esiti[e.data.larghezza]=e.data.errori;'
                  'document.querySelector("#esito").textContent="ESITO"+JSON.stringify(esiti)+"FINE";});</script>'
                  + "".join(f'<iframe src="interno.html" style="display:block;border:0;width:{n}px;height:700px"></iframe>'
                            for n in larghezze))
        with tempfile.TemporaryDirectory() as cartella:
            (Path(cartella) / "interno.html").write_text(interno, encoding="utf-8")
            file = Path(cartella) / "prova.html"
            file.write_text(pagina, encoding="utf-8")
            risultato = subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-first-run",
                                        "--window-size=2000,8200", "--virtual-time-budget=9000",
                                        f"--user-data-dir={Path(cartella) / 'profilo'}",
                                        "--dump-dom", file.as_uri()], capture_output=True, text=True,
                                       encoding="utf-8", errors="replace", timeout=90)
        self.assertIn('id="esito">ESITO', risultato.stdout, risultato.stdout[-800:] + risultato.stderr[-800:])
        esiti = json.loads(risultato.stdout.split('id="esito">ESITO')[1].split("FINE</pre>")[0])
        self.maxDiff = None
        self.assertEqual(esiti, {str(n): [] for n in larghezze})

    def test_scheda_serie_archiviata_mostra_episodi_senza_comandi_non_disponibili(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web/app.js").read_text(encoding="utf-8")
        card = app[app.index("function cardEx("):app.index("function statoStagioneBreve(")]
        coordinate = app[app.index("function coordinateEpisodioSerie("):app.index("function mostraRipresaSerie(")]
        episodi = coordinate + app[app.index("function disegnaEpisodi("):app.index("function schedaEpisodio(")]
        script = r"""
const assert = require("node:assert/strict");
const tr = (k, fallback) => fallback, esc = s => String(s), conChiave = s => s;
const immagine = () => "", statoVisione = () => "", disponibilitaTitolo = () => "";
const linkTitolo = () => "#/titolo/film-42", tinta = () => "", ICONE = {};
const SERIE = {id:"serie-prova", tipo:"anime", titolo:"Serie di prova", ex:true,
  visti:1, totale:1, stagioni:[{n:1,episodi:[{n:1, titolo:"Primo", trama:"Descrizione",
    immagine:"/img?prova", visto:true, hai:false, arrivo:false}]}]};
const STAGIONE = {id:SERIE.id,n:1}, box = {setAttribute(){}, classList:{toggle(){}}, dataset:{}};
const $ = () => box, $$ = () => [];
""" + card + episodi + r"""
assert.match(cardEx({...SERIE,id:"ex-serie-prova"}), /href="#\/serie\/serie-prova"/);
disegnaEpisodi();
assert.match(box.innerHTML, /Descrizione/);
assert.match(box.innerHTML, /src="\/img\?prova"/);
assert.match(box.innerHTML, /Watched/);
assert.doesNotMatch(box.innerHTML, /data-(?:guarda|apri-pc|visto)=/);
SERIE.ex = false;
disegnaEpisodi();
assert.match(box.innerHTML, /data-visto="1"/);
assert.doesNotMatch(box.innerHTML, /data-(?:guarda|apri-pc)=/);
"""
        with tempfile.TemporaryDirectory() as cartella:
            file = Path(cartella) / "prova.cjs"
            file.write_text(script, encoding="utf-8")
            esito = subprocess.run([node, str(file)], stdin=subprocess.DEVNULL,
                                   capture_output=True, text=True, timeout=15)
        self.assertEqual(esito.returncode, 0, esito.stderr)

    def test_pausa_seek_riparte_solo_se_era_in_riproduzione(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web/app.js").read_text(encoding="utf-8")
        inizio = app.index("  const eventiSeek =")
        fine = app.index("  const volume =", inizio)
        calcola = app[app.index("function destinazioneSeekPlayer("):app.index("async function passaEpisodioPlayer(")]
        comandi = app[app.index("  const saltaDi ="):app.index("  let ultimoStatoMedia =")]
        script = """
const assert = require("node:assert/strict");
const eventi = {}, finestra = {};
const barra = {style: {setProperty() {}}, addEventListener: (n,f) => eventi[n] = f};
const window = {addEventListener: (n,f) => finestra[n] = f};
const stato = {sid:"a", offset:100, info:{modalita:"conversione",durata_secondi:300}};
const anteprimaBarra = () => {};
let riprese = 0, pause = 0, ping = 0, riavvii = [], spostamenti = [], posizione = 50;
const pingaPosizione = () => { ping++; };
const riavviaFlusso = (pos, play) => riavvii.push([pos, play]);
const aggiornaTempo = () => {};
const video = {paused:false, ended:false, readyState:4, duration:200,
  buffered:{length:1,start:()=>0,end:()=>80},
  get currentTime(){ return posizione; }, set currentTime(t){ posizione=t; spostamenti.push(t); },
  pause(){ this.paused = true; pause++; },
  play(){ this.paused = false; riprese++; return Promise.resolve(); }};
stato.video = video;
""" + calcola + comandi + app[inizio:fine] + """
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
video.paused = false;
giu(6); vaiAlSecondo(120); vaiAlSecondo(245); vaiAlSecondo(160);
assert.deepEqual(spostamenti, []);
assert.deepEqual(riavvii, []);
su(6);
assert.deepEqual(spostamenti, [60]);
assert.equal(riprese, 3);
giu(7); vaiAlSecondo(145); vaiAlSecondo(250); su(7);
assert.deepEqual(riavvii, [[250, true]]);
assert.deepEqual(spostamenti, [60]);
assert.equal(riprese, 3);
giu(8); vaiAlSecondo(10); su(8);
assert.deepEqual(riavvii, [[250, true], [10, false]]);
stato.info.modalita = "diretta"; stato.offset = 0;
giu(9); vaiAlSecondo(15); vaiAlSecondo(120); su(9);
assert.deepEqual(spostamenti, [60,120]);
assert.equal(video.paused, true);
assert.equal(riprese, 3);

// A native asynchronous seek must finish before playback resumes.
video.paused = false;
let completamento;
video.addEventListener = (n,f) => { if(n === "seeked") completamento = f; };
video.removeEventListener = () => {};
giu(10); vaiAlSecondo(130); video.seeking = true; su(10);
assert.equal(riprese, 3);
completamento();
assert.equal(riprese, 3);
// A second drag while the first native seek is pending retains play intent.
giu(11); vaiAlSecondo(130); su(11);
assert.equal(riprese, 3);
video.seeking = false;
completamento();
assert.equal(riprese, 4);
video.paused = true;
spostamenti.pop();
spostamenti.pop();
posizione = 120; // Restore the preceding direct-stream fixture.

// A single input without an active pointer (keyboard or late touch input)
// must not seek within the discarded HLS segments.
stato.info.modalita = "conversione"; stato.offset = 100;
barra.value = "800"; eventi.input();
assert.deepEqual(riavvii.at(-1), [240,false]);
assert.deepEqual(spostamenti, [60,120]);
video.paused = false;
saltaDi(10); // relative target 130, outside buffered [0,80)
assert.deepEqual(riavvii.at(-1), [230,true]);
assert.deepEqual(spostamenti, [60,120]);
barra.value = "500"; eventi.input();
assert.deepEqual(spostamenti, [60,120,50]);
assert.equal(riavvii.length, 4);
// Direct streams continue to use the native seek without an HLS restart.
stato.info.modalita = "diretta"; stato.offset = 0;
barra.value = "600"; eventi.input();
assert.deepEqual(spostamenti, [60,120,50,180]);
assert.equal(riavvii.length, 4);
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
const COMANDI = { prossimo_dopo: 10 };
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

    def test_seek_assoluto_oltre_offset_preserva_pausa_e_segnala_attesa(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web/app.js").read_text(encoding="utf-8")
        calcola = app[app.index("function destinazioneSeekPlayer("):app.index("async function passaEpisodioPlayer(")]
        comandi = app[app.index("  const saltaDi ="):app.index("  let ultimoStatoMedia =")]
        script = """
const assert = require("node:assert/strict");
const video = {currentTime: 50, duration: 200, readyState: 4, paused: false};
const stato = {sid: "vecchia", video, offset: 100, info: {modalita: "conversione", durata_secondi: 300}};
let riavvii = [], feedback = 0, scadenza, timerAnnullati = [];
const riavviaFlusso = (pos, play) => riavvii.push([pos, play]);
const aggiornaTempo = () => feedback++;
const setTimeout = (fn, ms) => { assert(ms > 2500); scadenza = fn; return 7; };
const clearTimeout = id => timerAnnullati.push(id);
""" + calcola + comandi + """
vaiAlSecondo(170);
assert.equal(video.currentTime, 70);
assert.deepEqual(riavvii, []);
vaiAlSecondo(30);
assert.deepEqual(riavvii, [[30,true]]);
video.paused = true;
vaiAlSecondo(0);
assert.deepEqual(riavvii, [[30,true],[0,false]]);
stato.inSeek = true;
vaiAlSecondo(20); vaiAlSecondo(10);
assert.equal(stato.seekInAttesa, 10);
assert.equal(riavvii.length, 2);
vaiAlSecondo(140);
assert.equal(stato.seekInAttesa, 140);
assert.equal(video.currentTime, 70);
stato.inSeek = false;
stato.riprovaInCorso = true;
vaiAlSecondo(200);
assert.equal(video.currentTime, 70);
assert.equal(feedback, 1);
assert(stato.seekBloccatoFino > Date.now());
stato.riprovaInCorso = false; stato.cambioEpisodio = true;
vaiAlSecondo(50);
assert.equal(riavvii.length, 2);
assert.equal(feedback, 2);
assert.equal(timerAnnullati.at(-1), 7);
stato.seekBloccatoFino = 0;
scadenza();
assert.equal(feedback, 3);
"""
        risultato = subprocess.run([node, "-"], input=script, text=True,
                                    capture_output=True, timeout=15, encoding="utf-8")
        self.assertEqual(risultato.returncode, 0, risultato.stdout + risultato.stderr)

    def test_due_salti_veloci_durante_la_ricarica_si_sommano(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web/app.js").read_text(encoding="utf-8")
        calcola = app[app.index("function destinazioneSeekPlayer("):app.index("async function passaEpisodioPlayer(")]
        comandi = app[app.index("  const saltaDi ="):app.index("  let ultimoStatoMedia =")]
        script = """
const assert = require("node:assert/strict");
const video = {currentTime: 2, duration: 200, readyState: 4, paused: false};
const stato = {sid: "a", video, offset: 915, info: {modalita: "conversione", durata_secondi: 2861}, riproduciInAttesa: true};
const riavvii = [], aggiornaTempo = () => {}, setTimeout = () => 1, clearTimeout = () => {};
const riavviaFlusso = (pos) => { riavvii.push(pos); stato.riprovaInCorso = true; stato.posizioneInAttesa = pos; stato.sid = null; video.readyState = 0; video.currentTime = 0; };
""" + calcola + comandi + """
saltaDi(-10);
assert.deepEqual(riavvii, [907]);
assert.equal(stato.saltoScelto, 907);
saltaDi(-10); saltaDi(-10);
assert.equal(stato.seekRimandato.posizione, 887);
stato.applicaSeekRimandato();
assert.equal(riavvii.length, 1);   // still loading
stato.riprovaInCorso = false; stato.sid = "b"; video.readyState = 4; stato.offset = 907;
stato.applicaSeekRimandato();
assert.deepEqual(riavvii, [907, 887]);
assert.equal(stato.seekRimandato, null);
stato.posizioneInAttesa = 5; saltaDi(-60);
assert.equal(stato.seekRimandato.posizione, 0);
"""
        risultato = subprocess.run([node, "-"], input=script, text=True, capture_output=True, timeout=15, encoding="utf-8")
        self.assertEqual(risultato.returncode, 0, risultato.stdout + risultato.stderr)

    def test_seek_e_intento_play_prima_del_primo_fotogramma(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web/app.js").read_text(encoding="utf-8")
        calcola = app[app.index("function destinazioneSeekPlayer("):app.index("async function passaEpisodioPlayer(")]
        comandi = app[app.index("  const saltaDi ="):app.index("  let ultimoStatoMedia =")]
        eventi = app[app.index('  video.addEventListener("pause", () => { if (video.currentSrc'):
                     app.index('  video.addEventListener("play", () => $$')]
        sgancio = app[app.index("  let generazioneFlusso ="):app.index("  stato.sganciaFlusso =")]
        script = """
const assert = require("node:assert/strict");
const handlers = new Map(), pings = [];
const video = {currentTime:20, duration:300, readyState:4, paused:true,
  currentSrc:"stream", seeking:false, addEventListener(n,f){
    handlers.set(n,[...(handlers.get(n)||[]),f]);
  }, pause(){this.paused=true;}, querySelectorAll(){return [];},
  removeAttribute(){this.currentSrc="";}, load(){this.currentTime=0;}};
const stato = {sid:"a", video, offset:0, info:{modalita:"diretta",durata_secondi:300},
  posizione:20, posizioneInAttesa:20, riproduciInAttesa:false, riproduzioneIniziata:false};
const pingaPosizione = () => pings.push(video.currentTime);
const riavviaFlusso = () => assert.fail("unexpected restart");
const aggiornaTempo = () => {};
const emit = n => (handlers.get(n)||[]).forEach(f=>f());
""" + calcola + comandi + eventi + sgancio + """
vaiAlSecondo(80);
assert.equal(stato.posizioneInAttesa,80);
assert.equal(stato.destinazioneSeekInCorso,80);
assert.equal(stato.riproduciInAttesa,false);
video.seeking=true; emit("seeked"); // obsolete event, later seek still pending
assert.equal(stato.destinazioneSeekInCorso,80);
video.seeking=false; emit("seeked");
assert.equal(stato.destinazioneSeekInCorso,null);
assert.equal(stato.posizioneInAttesa,80);
video.paused=false; emit("play");
assert.equal(stato.riproduciInAttesa,true); // playback requested, first frame not yet ready
emit("pause"); // stale pause notification from the drag
assert.equal(stato.riproduciInAttesa,true);
assert.equal(stato.riproduzioneIniziata,false);
video.paused=true; emit("pause"); emit("playing"); // stale playing notification
assert.equal(stato.riproduciInAttesa,false);
assert.equal(stato.riproduzioneIniziata,false);
assert.equal(stato.posizioneInAttesa,80);
video.paused=false; emit("play"); emit("playing");
assert.equal(stato.riproduciInAttesa,true);
assert.equal(stato.riproduzioneIniziata,true);
assert.equal(stato.posizioneInAttesa,null);
// A new episode/session must not inherit the previous seek destination.
vaiAlSecondo(200);
assert.equal(stato.destinazioneSeekInCorso,200);
stato.sid=null; sganciaFlusso();
assert.equal(stato.destinazioneSeekInCorso,null);
assert.equal(video.currentSrc,"");
"""
        risultato = subprocess.run([node, "-"], input=script, text=True,
                                    capture_output=True, timeout=15, encoding="utf-8")
        self.assertEqual(risultato.returncode, 0, risultato.stdout + risultato.stderr)

    def test_beacon_rifiutato_ripiega_su_post_con_sequenza(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web/app.js").read_text(encoding="utf-8")
        chiudi = app[app.index("async function chiudiSessionePlayer("):app.index("// Acquisisce la posizione")]
        script = """
const assert = require("node:assert/strict");
const conChiave = x => x;
const navigator = {sendBeacon: () => false};
let chiamate = [];
const fetch = async (url, opts) => { chiamate.push([url, opts]); return {ok: true, json: async () => ({terminata:true})}; };
""" + chiudi + """
(async () => {
  await chiudiSessionePlayer("sid", true, 12, false, false, 8);
  assert.equal(chiamate.length, 1);
  assert.match(chiamate[0][0], /[?&]seq=8(?:&|$)/);
  assert.equal(chiamate[0][1].method, "POST");
  assert.equal(chiamate[0][1].keepalive, true);
  assert.equal(await chiudiSessionePlayer("sid", false, 12, false, true, 8), true);
  assert.match(chiamate[1][0], /[?&]attendi=1(?:&|$)/);
})().catch(err => { console.error(err); process.exitCode = 1; });
"""
        risultato = subprocess.run([node, "-"], input=script, text=True,
                                    capture_output=True, timeout=15, encoding="utf-8")
        self.assertEqual(risultato.returncode, 0, risultato.stdout + risultato.stderr)

    def test_recupero_e_ping_sessione_corrente(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web" / "app.js").read_text(encoding="utf-8")
        riprova = app[app.index("  const riavviaFlusso = async (da, riproduci = true) => {"):
                      app.index("  $('[data-player-riprova]', root).onclick = riprova;")]
        ping = app[app.index("  function pingaPosizione(uscendo = false) {"):
                   app.index('  video.addEventListener("pause", () => { if (video.currentSrc')]
        posizione = app[app.index("function posizioneFinalePlayer("):
                        app.index("async function passaEpisodioPlayer(")]
        avvio = app[app.index("  const avviaFlusso = async (posizione, riproduci = true) => {"):
                    app.index('    $("#player-errore", root).hidden = true;', app.index("  const avviaFlusso = async (posizione, riproduci = true) => {"))]
        script = """
const assert = require("node:assert/strict");
let stato, PLAYER, video, document, chiuse, avvii, messaggi, attese, sganci, sequenze, conferme;
let generazioneFlusso = 0, eventiFlusso = null;
const conChiave = x => x, tr = (k, v) => v;
const messaggioPlayerErrore = m => messaggi.push(m);
const sganciaFlusso = () => { assert.equal(stato.sid, null); sganci++; };
const chiudiSessionePlayer = (sid, beacon, pos, conferma, attendi, seq) => {
  chiuse.push([sid, pos]);
  assert(attendi || conferma); sequenze.push(seq); conferme.push(conferma);
  return new Promise(ok => attese.push(ok));
};
""" + avvio + """
  avvii.push(posizione); stato.sid = "nuova"; stato.riproduzioneIniziata = false;
};
let richieste;
const fetch = url => { assert.match(url, /[?&]pos=105\\.0(?:&|$)/); return new Promise(ok => richieste.push(ok)); };
const reset = () => {
  stato = { sid: "vecchia", posizione: 100, offset: 20, chiuso: false, riproduzioneIniziata: true };
  PLAYER = stato;
  video = { currentSrc: "flusso", currentTime: 85, paused: true, readyState: 1 };
  stato.video = video;
  document = { hidden: false };
  chiuse = []; avvii = []; messaggi = []; attese = []; sganci = 0; richieste = []; sequenze = []; conferme = [];
};
""" + posizione + riprova + ping + """
(async () => {
  reset();
  const a = riprova(), b = riprova();
  assert.equal(sganci, 1);
  assert.deepEqual(chiuse, [["vecchia", 105]]);
  attese.shift()(true);
  await Promise.all([a, b]);
  assert.deepEqual(avvii, [105]);
  assert.equal(stato.sid, "nuova");

  reset();
  stato.offset = 0;
  video.currentTime = 0;
  const zero = riprova();
  assert.deepEqual(chiuse, [["vecchia", 0]]);
  attese.shift()(true);
  await zero;
  assert.deepEqual(avvii, [0]);
  video.readyState = 0;
  const nuovoErrore = riprova();
  assert.deepEqual(chiuse.at(-1), ["nuova", null]);
  attese.shift()(true);
  await nuovoErrore;
  assert.deepEqual(avvii, [0, 0]);

  reset();
  video.readyState = 0;
  video.currentTime = 0;
  const interrotto = riprova();
  assert.deepEqual(chiuse, [["vecchia", 100]]);
  attese.shift()(true);
  await interrotto;
  assert.deepEqual(avvii, [100]);

  reset();
  stato.riproduzioneIniziata = false;
  const nonAvviato = riprova();
  assert.deepEqual(chiuse, [["vecchia", null]]);
  attese.shift()(true);
  await nonAvviato;
  assert.deepEqual(avvii, [null]);

  reset();
  const c = riprova();
  stato.chiuso = true;
  attese.shift()(true);
  await c;
  assert.equal(avvii.length, 0);

  reset();
  const timeout = riprova();
  attese.shift()(false);
  await timeout;
  assert.equal(avvii.length, 0);
  assert.equal(stato.chiusureInAttesa.length, 1);
  const recupero = riprova();
  assert.deepEqual(chiuse, [["vecchia", 105], ["vecchia", 105]]);
  assert.deepEqual(sequenze, [1, 1]);
  attese.shift()(true);
  await recupero;
  assert.deepEqual(avvii, [105]);

  // A late ping from the detached stream must not interrupt a seek restart,
  // even when the replacement stream is paused and has not buffered yet.
  reset();
  pingaPosizione();
  const saltoAsincrono = riavviaFlusso(180, false);
  richieste.shift()({status: 404});
  await Promise.resolve();
  assert.equal(messaggi.length, 0);
  attese.shift()(true);
  await saltoAsincrono;
  assert.deepEqual(avvii, [180]);
  assert.equal(stato.sid, "nuova");
  assert.equal(stato.riproduciInAttesa, false);
  assert.equal(messaggi.length, 0);

  // A failed close barrier must not replace the requested seek with the old position.
  reset();
  const salto = riavviaFlusso(180, false);
  attese.shift()(false);
  await salto;
  assert.equal(stato.sid, null);
  const nuovoSalto = riprova();
  attese.shift()(true);
  await nuovoSalto;
  assert.deepEqual(avvii, [180]);
  assert.equal(stato.riproduciInAttesa, false);

  // Retry during an uncompleted native seek uses its requested destination,
  // but the close still reports only the last confirmed playback position.
  reset();
  video.seeking = true;
  stato.destinazioneSeekInCorso = 180;
  stato.riproduciInAttesa = false;
  const seekInterrotto = riprova();
  assert.deepEqual(chiuse, [["vecchia", 100]]);
  attese.shift()(true);
  await seekInterrotto;
  assert.deepEqual(avvii, [180]);
  assert.equal(stato.riproduciInAttesa, false);

  reset();
  const prima = chiudiFlussoPlayer(stato, "a", 10);
  const seconda = chiudiFlussoPlayer(stato, "b", 20);
  const conferma = chiudiFlussoPlayer(stato, "b", 99, true);
  assert.deepEqual(chiuse, [["a", 10]]);
  attese.shift()(false);
  assert.equal((await prima).terminata, false);
  assert.equal((await seconda).terminata, false);
  assert.equal((await conferma).terminata, false);
  assert.equal(stato.chiusureInAttesa.length, 2);
  const ripetuta = chiudiFlussoPlayer(stato);
  attese.shift()(true);
  await Promise.resolve();
  assert.deepEqual(chiuse, [["a", 10], ["a", 10], ["b", 20]]);
  assert.deepEqual(sequenze, [1, 1, 2]);
  assert.deepEqual(conferme, [false, false, true]);
  attese.shift()(true);
  assert.deepEqual(await ripetuta, {terminata:true, aggiornata:true});
  assert.equal(stato.chiusureInAttesa.length, 0);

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
        avvio = app[app.index("  const avviaFlusso = async (posizione, riproduci = true) => {"):
                    app.index("  const riavviaFlusso = async (da, riproduci = true) => {")]
        gestione = avvio[avvio.rindex("    } catch (errore) {") + len("    } catch (errore) {"):
                         avvio.rindex("    }\n  };")]
        script = """
const assert = require("node:assert/strict");
const stato = {sid: "vecchia", ping: 7};
let attiva = true, completa, chiuse = [], messaggi = [], timer = [];
const corrente = () => attiva;
const clearInterval = id => timer.push(id);
const posizioneFinalePlayer = () => 42;
const chiudiFlussoPlayer = (stato, sid, pos) => {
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



    def test_letture_navigazione_scadono_anche_durante_il_corpo_senza_abortire_scritture(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web/app.js").read_text(encoding="utf-8")
        script = """
const assert = require("node:assert/strict");
const conChiave = x => x, timers = new Map(), chiamate = [];
let id = 0, fase = "body";
const setTimeout = (fn, ms) => { assert.equal(ms,30000); timers.set(++id,fn); return id; };
const clearTimeout = n => timers.delete(n);
const fetch = async (url, opts) => {
  chiamate.push(opts);
  if (!opts.signal || fase === "ok") return {ok:true,json:async()=>({ok:true})};
  const bloccata = () => new Promise((ok,ko) => opts.signal.addEventListener("abort",()=>ko(new Error("abort")), {once:true}));
  if (fase === "fetch") return bloccata();
  return {ok:true,json:bloccata};
};
""" + app[app.index("async function api("):app.index("const ICONE =")] + """
(async () => {
  for (const [url, modo] of [["/api/home","body"],["/api/stato","fetch"],["/api/visione","body"],["/api/pagina?nome=genere&genere=A","fetch"]]) {
    fase = modo;
    const lavoro = api(url);
    await Promise.resolve();
    assert.equal(timers.size,1);
    [...timers.values()][0]();
    await assert.rejects(lavoro,/abort/);
    assert.equal(timers.size,0);
  }
  fase = "ok";
  assert.deepEqual(await api("/api/home"),{ok:true});
  assert.equal(timers.size,0);
  await api("/api/home",{azione:"scrivi"});
  assert.equal(chiamate.at(-1).method,"POST");
  assert.equal(chiamate.at(-1).signal,undefined);
  await api("/api/pagina?nome=calendario");
  assert.equal(chiamate.at(-1).signal,undefined);
})().catch(err=>{console.error(err);process.exitCode=1;});
"""
        risultato = subprocess.run([node, "-"], input=script, text=True, capture_output=True, timeout=15, encoding="utf-8")
        self.assertEqual(risultato.returncode, 0, risultato.stderr)

    def test_risposte_vecchie_non_ridisegnano_filtri_e_stato_non_si_accumula(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web/app.js").read_text(encoding="utf-8")
        script = """
const assert = require("node:assert/strict");
const location = {hash:"#/genere/A?tipo=film"}, contenuto = {innerHTML:"", querySelector:()=>null};
let REVISIONE_ROTTA = 0, HOME = null, richieste = [], timer = [], errori = [];
const api = () => new Promise((ok,ko)=>richieste.push({ok,ko}));
const homeFresca = api, paginaHome = () => { contenuto.innerHTML="home"; };
const filtriDaHash = () => ({dove:"pc"}), tr = (k,f)=>f, attendi = x=>x;
const errorePagina = e => errori.push(e.message), setTimeout = fn=>timer.push(fn);
""" + app[app.index("let richiestaElenco ="):app.index("// ------------------------------------------------------------------ pagina genere")] + app[app.index("let richiestaGenere ="):app.index("// ------------------------------------------------------------------ ricerca")] + app[app.index("let richiestaStato ="):app.index("// ------------------------------------------------------------------ navigazione")] + """
(async () => {
  const vecchia = paginaGenere("A");
  location.hash="#/genere/A?tipo=anime"; REVISIONE_ROTTA++;
  const nuova = paginaGenere("A");
  richieste[1].ok({pronta:false,messaggio:"nuova"});
  await nuova;
  richieste[0].ko(new Error("vecchia"));
  await vecchia;
  assert.equal(contenuto.innerHTML,"nuova"); assert.deepEqual(errori,[]);
  location.hash="#/home"; REVISIONE_ROTTA++;
  timer[0](); assert.equal(richieste.length,2);
  location.hash="#/genere/A?tipo=film"; REVISIONE_ROTTA++;
  const lenta = paginaGenere("A");
  location.hash="#/genere/A?tipo=serie"; REVISIONE_ROTTA++;
  const rapida = paginaGenere("A");
  richieste[3].ok({pronta:false,messaggio:"rapida"}); await rapida;
  richieste[2].ok({pronta:false,messaggio:"lenta"}); await lenta;
  assert.equal(contenuto.innerHTML,"rapida");
  assert.equal(timer.length,2);
  location.hash="#/elenco/film"; REVISIONE_ROTTA++;
  const elenco = paginaElenco("film");
  location.hash="#/home"; REVISIONE_ROTTA++;
  richieste[4].ko(new Error("elenco vecchio")); await elenco;
  assert.deepEqual(errori,[]);
  const prima = aggiornaStato();
  await aggiornaStato(); assert.equal(richieste.length,6);
  richieste[5].ko(new Error("rete")); await prima;
  const dopo = aggiornaStato(); assert.equal(richieste.length,7);
  richieste[6].ko(new Error("rete")); await dopo;
})().catch(err=>{console.error(err);process.exitCode=1;});
"""
        risultato = subprocess.run([node, "-"], input=script, text=True, capture_output=True, timeout=15, encoding="utf-8")
        self.assertEqual(risultato.returncode, 0, risultato.stderr)

    def test_film_risposte_obsolete_non_sovrascrivono_la_rotta(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web/app.js").read_text(encoding="utf-8")
        script = """
const assert = require("node:assert/strict");
const location = {hash:"#/film/1"}, contenuto = {innerHTML:""};
let REVISIONE_ROTTA = 0, richieste = [], errori = [];
const api = () => new Promise((ok,ko)=>richieste.push({ok,ko}));
const tr = (k,f)=>f, errorePagina = e => errori.push(e.message);
const sfondoApp = () => { throw Error("scheda obsoleta ridisegnata"); };
""" + app[app.index("let richiestaFilm ="):app.index("// ------------------------------------------------------------------ elenchi")] + """
(async () => {
  const uno = paginaFilm("1");
  location.hash="#/film/2"; REVISIONE_ROTTA++;
  const due = paginaFilm("2");
  richieste[1].ok({errore:"corrente"}); await due;
  richieste[0].ok({titolo:"obsoleto"}); await uno;
  assert.deepEqual(errori,["corrente"]);
  const tre = paginaFilm("2");
  location.hash="#/home"; REVISIONE_ROTTA++;
  contenuto.innerHTML="home";
  richieste[2].ko(new Error("obsoleto")); await tre;
  assert.equal(contenuto.innerHTML,"home");
  assert.deepEqual(errori,["corrente"]);
  location.hash="#/film/2"; REVISIONE_ROTTA++;
  const quattro = paginaFilm("2"), cinque = paginaFilm("2");
  richieste[3].ok({titolo:"obsoleto"}); await quattro;
  richieste[4].ok({errore:"ultimo"}); await cinque;
  assert.deepEqual(errori,["corrente","ultimo"]);
})().catch(err=>{console.error(err);process.exitCode=1;});
"""
        risultato = subprocess.run([node, "-"], input=script, text=True, capture_output=True, timeout=15, encoding="utf-8")
        self.assertEqual(risultato.returncode, 0, risultato.stderr)

    def test_filtri_non_sostituiscono_i_controlli_o_mostrano_attesa_dom_reale(self):
        import glob
        browser = next(iter(glob.glob(r"C:\Program Files*\Microsoft\Edge\Application\msedge.exe")), None)
        browser = browser or shutil.which("msedge") or shutil.which("chrome") or shutil.which("google-chrome")
        if not browser:
            self.skipTest("Browser Chromium non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web/app.js").read_text(encoding="utf-8")
        pagina = """
<!doctype html><meta charset="utf-8">
<style>#contenuto{height:200px;overflow:auto}.griglia{min-height:600px}</style>
<div id="contenuto"></div><pre id="esito">NON ESEGUITO</pre><script>
const $ = (s,r=document) => r.querySelector(s), $$ = (s,r=document) => [...r.querySelectorAll(s)];
const contenuto = $("#contenuto"), tr=(k,f)=>f, esc=x=>String(x), norm=x=>String(x).toLowerCase();
let REVISIONE_ROTTA=0, fondi=0, richieste=[];
let HOME={pronta:true,film:[{titolo:"A",visto:true},{titolo:"B",visto:false}]};
const homeFresca=async()=>HOME, sfondoApp=()=>fondi++, paginaHome=()=>{throw Error("home");};
const errorePagina=e=>{throw e;}, cardTitolo=t=>'<article>'+t.titolo+'</article>';
const attendi=x=>'<div class="attesa">'+x+'</div>';
const api=()=>new Promise(ok=>richieste.push(ok));
const verifica=(cond,msg)=>{if(!cond) throw Error(msg);};
""" + app[app.index("const NOMI ="):app.index("// ------------------------------------------------------------------ ricerca")] + """
(async()=>{
  location.hash="#/elenco/film";
  await paginaElenco("film");
  const radice=$(".pagina-elenco"), titolo=$("h1"), b=$('[data-filtro="visti"]');
  b.focus({preventScroll:true}); contenuto.scrollTop=100;
  await radice.onclick({target:b});
  verifica(radice===$(".pagina-elenco") && titolo===$("h1") && b===$('[data-filtro="visti"]'),"controlli sostituiti");
  verifica(document.activeElement===b && contenuto.scrollTop===100 && fondi===1,"focus, scroll o sfondo");
  verifica(b.getAttribute("aria-pressed")==="true" && $("article").textContent==="A","filtro non applicato");
  const griglia=$(".griglia"); await paginaElenco("film");
  verifica(griglia===$(".griglia"),"griglia identica ridisegnata");
  // 24.13: generi combinabili tra loro e con lo stato, conteggi, focus, permanenza e azzeramento.
  verifica($(".generi-elenco").hidden,"riga generi senza generi");
  const titoli=()=>$$("article").map(x=>x.textContent).join(""), chip=g=>$$("[data-genere-elenco]").find(x=>x.dataset.genereElenco===g);
  const filtri=$(".filtri");
  HOME={pronta:true,film:[{titolo:"A",visto:true,generi:["Dramma","Crime"]},{titolo:"B",visto:false,generi:["Dramma"]},
    {titolo:"C",visto:true,generi:["Crime"]},{titolo:"D",visto:true,generi:["Horror","Dramma"]}]};
  await paginaElenco("film");
  verifica(titoli()==="ACD","filtro di stato perso all'arrivo dei generi");
  verifica(chip("Dramma").textContent.trim().endsWith("2"),"conteggio genere: "+chip("Dramma").textContent);
  chip("Dramma").focus({preventScroll:true}); await radice.onclick({target:chip("Dramma")});
  verifica(titoli()==="AD","stato e genere non combinati");
  verifica(document.activeElement===chip("Dramma") && chip("Dramma").getAttribute("aria-pressed")==="true","focus o stato del genere");
  await radice.onclick({target:chip("Crime")});
  verifica(titoli()==="A" && chip("Horror").disabled && !chip("Crime").disabled,"due generi o vicolo cieco");
  verifica(filtri===$(".filtri") && radice===$(".pagina-elenco"),"controlli sostituiti dai generi");
  contenuto.innerHTML="altra pagina"; await paginaElenco("film");
  verifica(titoli()==="A" && $$('[data-genere-elenco][aria-pressed="true"]').length===2,"filtri persi cambiando pagina");
  HOME={pronta:true,film:HOME.film.filter(t=>!t.generi.includes("Crime"))};
  await paginaElenco("film");
  verifica(titoli()==="D","un genere sparito nasconde i titoli");
  const ora=$(".pagina-elenco"); await ora.onclick({target:$(".generi-elenco [data-filtro-reset]")});
  verifica(titoli()==="BD" && !$('[data-genere-elenco][aria-pressed="true"]') && !$("[data-filtro-reset]"),"azzeramento incompleto");
  verifica(document.activeElement===$('[data-filtro="tutti"]'),"focus perso dopo l'azzeramento");
  location.hash="#/genere/A"; REVISIONE_ROTTA++;
  const dati={pronta:true,titoli:[{titolo:"A",tipo:"film",generi:["A"]},{titolo:"B",tipo:"anime",generi:["A"]}]};
  const prima=paginaGenere("A"); richieste.shift()(dati); await prima;
  const genere=$(".pagina-genere"), filtro=$('[data-genere-filtro="tipo:film"]');
  filtro.focus({preventScroll:true}); contenuto.scrollTop=80;
  filtro.click(); verifica(location.hash.includes("tipo=film"),"chiave filtro dipende dalla lingua"); REVISIONE_ROTTA++;
  const seconda=paginaGenere("A");
  verifica(genere===$(".pagina-genere") && !$(".attesa") && genere.getAttribute("aria-busy")==="true","flash di attesa");
  richieste.shift()(dati); await seconda;
  verifica(!$(".attesa") && $(".pagina-genere").getAttribute("aria-busy")===null,"attesa non rimossa");
  verifica(document.activeElement===$('[data-genere-filtro="tipo:film"]') && contenuto.scrollTop===80,"focus o scroll genere");
  verifica($$("article").length===1 && $("article").textContent==="A","filtro genere non applicato");
  $("#esito").textContent="SUPERATO";
})().catch(e=>$("#esito").textContent="FALLITO: "+e.message);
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

    def test_home_offline_usa_solo_memoria_e_riprende_senza_ridisegno_dom_reale(self):
        import glob
        browser = next(iter(glob.glob(r"C:\Program Files*\Microsoft\Edge\Application\msedge.exe")), None)
        browser = browser or shutil.which("msedge") or shutil.which("chrome") or shutil.which("google-chrome")
        if not browser:
            self.skipTest("Browser Chromium non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web/app.js").read_text(encoding="utf-8")
        pagina = """
<!doctype html><meta charset="utf-8">
<div id="contenuto">elenco precedente</div><pre id="esito">NON ESEGUITO</pre><script>
const $ = (s,r=document)=>r.querySelector(s), $$=(s,r=document)=>[...r.querySelectorAll(s)];
const contenuto=$("#contenuto"), tr=(k,f)=>f, esc=x=>String(x);
const dati=titolo=>({pronta:true, serie:[titolo], anime:[], film:[], evidenza:[]});
let HOME=dati("ultimo titolo"), HOME_T=42, REVISIONE_ROTTA=0, timerHero=null, richieste=[], avvisi=0;
const FILE_HOME={serie: x=>x.join(", ")}, firmeFileHome=new Map();
const rotta=()=>({pagina:location.hash.slice(2)});
const api=()=>new Promise((ok,ko)=>richieste.push({ok,ko}));
const scheletroHome=()=>'<div class="pagina">caricamento</div>', collegaFile=()=>{};
window.avvisiHome=()=>avvisi++;
const aggiornaFileHome=d=>{
  const r=$("#serie-home"); if(!r)return false; r.textContent=d.serie.join(", "); return true;
};
const aggiornaHomeSilenziosa=()=>paginaHome({silenziosa:true});
const verifica=(cond,msg)=>{if(!cond) throw Error(msg);};
""" + app[app.index("let richiestaHome ="):app.index("function avviaHero(")] + """
(async()=>{
  location.hash="#/home";
  const prima=paginaHome(); richieste.shift().ko(new TypeError("Failed to fetch")); await prima;
  verifica($("#serie-home").textContent==="ultimo titolo" && HOME_T===42 && avvisi===0,"cache non preservata");
  const nodo=$("#serie-home"), banner=$("#home-connessione");
  verifica(banner && !banner.textContent.includes("Failed to fetch") && banner.textContent.includes("Riprova"),"errore non localizzato");
  const ancora=paginaHome({silenziosa:true}); richieste.shift().ko(new TypeError("rete")); await ancora;
  verifica(nodo===$("#serie-home") && banner===$("#home-connessione"),"ridisegno offline");
  const retry=$("button",banner).onclick(); richieste.shift().ok(dati("titolo aggiornato")); await retry;
  verifica(!$("#home-connessione") && nodo===$("#serie-home") && nodo.textContent==="titolo aggiornato" && HOME_T>42,"ripresa");
  const negato=paginaHome({silenziosa:true}); richieste.shift().ko(Object.assign(new Error("401"),{status:401})); await negato;
  verifica(HOME===null && HOME_T===0 && !$("#serie-home") && $("#home-connessione").dataset.tipo==="accesso","cache dopo accesso negato");
  const fredda=paginaHome(); richieste.shift().ko(new TypeError("rete")); await fredda;
  verifica(!$("#serie-home") && $("#home-connessione").dataset.tipo==="rete","home fredda offline");
  const recupero=$("button",$("#home-connessione")).onclick(); richieste.shift().ok(dati("online")); await recupero;
  verifica(!$("#home-connessione") && $("#serie-home").textContent==="online","riprova fredda");
  const vecchia=paginaHome(); location.hash="#/elenco/film"; REVISIONE_ROTTA++;
  contenuto.innerHTML="altra pagina"; richieste.shift().ko(new TypeError("rete")); await vecchia;
  verifica(contenuto.innerHTML==="altra pagina","errore obsoleto");
  $("#esito").textContent="SUPERATO";
})().catch(e=>$("#esito").textContent="FALLITO: "+e.message);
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

    def test_comandi_media_play_pause_non_sono_toggle(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web/app.js").read_text(encoding="utf-8")
        inizio = app.index("stato.comando =")
        fine = app.index("\n  };", inizio) + len("\n  };")
        script = """
const assert = require("node:assert/strict");
const stato = {}, salti = [], COMANDI = { salto: 15 };
let play = 0, pause = 0;
const video = {paused:true, play(){play++; this.paused=false; return Promise.resolve();},
  pause(){pause++; this.paused=true;}};
const saltaDi = n => salti.push(n);
""" + app[inizio:fine] + """
stato.comando("play"); stato.comando("play");
assert.equal(play,1); assert.equal(video.paused,false);
stato.comando("pause"); stato.comando("pause");
assert.equal(pause,1); assert.equal(video.paused,true);
stato.comando("pausa"); assert.equal(play,2);
stato.comando("indietro"); stato.comando("avanti");
assert.deepEqual(salti,[-15,15]);   // the jump chosen in Settings
"""
        risultato = subprocess.run([node, "-"], input=script, text=True, capture_output=True, timeout=15, encoding="utf-8")
        self.assertEqual(risultato.returncode, 0, risultato.stderr)


    def test_native_player_state_ignores_delayed_events_and_detached_player(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web/app.js").read_text(encoding="utf-8")
        start = app.index("stato.comando =")
        start = app.index("\n  };", start) + len("\n  };")
        state_events = app[start:app.index("  // Dopo lo sgancio", start)]
        wake_events = app[app.index("  stato.blocchiSchermo = null;"):app.index("  stato.visibilita =")]
        script = """
const assert = require("node:assert/strict");
const ANDROID = true, calls = [];
let PLAYER;
const android = (name, value) => calls.push([name, value]);
let emit;
function player() {
  const handlers = new Map(), video = {paused:true, ended:false, addEventListener(name, callback) {
    handlers.set(name, [...(handlers.get(name)||[]), callback]);
  }};
  const stato = {video, chiuso:false};
""" + state_events + wake_events + """
  return {stato, video, emit(name) { for (const callback of handlers.get(name)||[]) callback(); }};
}
const first = player();
PLAYER = first.stato;
first.video.paused = false;
first.emit("play"); first.emit("playing");
assert.deepEqual(calls, [["statoRiproduzione", true], ["schermoAcceso", true], ["videoInCorso", true]]);
calls.length=0;
first.emit("pause"); // pause event queued during a drag, playback already resumed
assert.deepEqual(calls, [["statoRiproduzione", true]]);
calls.length=0;
// A replacement is already playing when callbacks from the detached video arrive.
first.stato.chiuso = true;
const next = player(); PLAYER = next.stato;
next.video.paused = false;
next.emit("play"); next.emit("playing");
calls.length=0;
first.video.paused = true;
first.emit("pause"); first.emit("ended"); first.emit("play");
assert.deepEqual(calls, []);
// A genuine pause and end still reach the native notification and release wake flags.
next.video.paused = true;
next.emit("pause");
assert.deepEqual(calls, [["statoRiproduzione", false], ["schermoAcceso", false], ["videoInCorso", false]]);
calls.length=0;
next.emit("play"); // delayed play while now paused
assert.deepEqual(calls, [["statoRiproduzione", false]]);
calls.length=0;
next.video.paused = false; next.video.ended = true;
next.emit("ended");
assert.deepEqual(calls, [["statoRiproduzione", false], ["schermoAcceso", false], ["videoInCorso", false]]);
"""
        risultato = subprocess.run([node, "-"], input=script, text=True, capture_output=True, timeout=15, encoding="utf-8")
        self.assertEqual(risultato.returncode, 0, risultato.stdout + risultato.stderr)

    def test_notifica_nativa_titolo_copertina_e_tempo_solo_quando_cambiano(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web/app.js").read_text(encoding="utf-8")
        inizio = app.index("  let ultimoStatoMedia = 0")
        media = app[inizio:app.index('  if ("mediaSession" in navigator) {\n    const azione', inizio)]
        comando = app[app.index("  stato.comando = (cmd) => {"):]
        comando = comando[:comando.index("\n  };") + 5]
        script = """
const assert = require("node:assert/strict");
let ora = 1000, inviati = [], salti = [];
const Date = {now: () => ora}, ANDROID = {}, android = (nome, testo) => inviati.push([nome, JSON.parse(testo)]);
const conChiave = u => u + "&t=k";
class MediaMetadata { constructor(d) { Object.assign(this, d); } }
const nav = {mediaSession: {setPositionState() {}}};
Object.defineProperty(globalThis, "navigator", {value: nav, configurable: true});
const root = {classList: {contains: () => false}}, video = {paused:false, ended:false, seeking:false, readyState:4, playbackRate:1};
const stato = {nome:"Serie · con punto · S01E05", chiuso:false, info:null, prossimo:null};
const saltaDi = () => {}, vaiAlSecondo = s => salti.push(s), vaiAlProssimo = () => salti.push("prossimo");
""" + media + comando + """
aggiornaInfoMedia(); aggiornaInfoMedia();
assert.deepEqual(inviati, [["mediaInfo", {t:"Serie · con punto", s:"S01E05", i:"", n:false}]]);
inviati = [];
stato.info = {copertina:"/img?u=a"}; stato.prossimo = {st:1, ep:6}; aggiornaInfoMedia();
assert.deepEqual(inviati, [["mediaInfo", {t:"Serie · con punto", s:"S01E05", i:"/img?u=a", n:true}]]);
assert.equal(nav.mediaSession.metadata.artwork[0].src, "/img?u=a&t=k");
// Automatic next episode: the browser lock screen used to keep the first episode title.
stato.nome = "Serie · S01E06"; stato.prossimo = null; aggiornaInfoMedia();
assert.equal(nav.mediaSession.metadata.artist, "S01E06");
stato.nome = "Un film"; aggiornaInfoMedia();
assert.deepEqual(inviati.at(-1)[1], {t:"Un film", s:"", i:"/img?u=a", n:false});
inviati = [];
const passa = (s, p) => { ora += s * 1000; aggiornaSessioneMedia(600, p); };
aggiornaSessioneMedia(0, 0); assert.equal(inviati.length, 0);          // unknown duration
passa(0, 100); for (let i = 1; i <= 60; i++) passa(1, 100 + i);         // one minute of normal playback
assert.deepEqual(inviati, [["mediaTempo", [100000, 600000, 1]]]);
passa(1, 300); assert.deepEqual(inviati.at(-1), ["mediaTempo", [300000, 600000, 1]]);
video.paused = true; passa(0.2, 300); passa(50, 300);
assert.deepEqual(inviati.at(-1), ["mediaTempo", [300000, 600000, 0]]); assert.equal(inviati.length, 3);
stato.inSeek = true; passa(1, 450); assert.equal(inviati.length, 3);    // drag preview is not a position
stato.inSeek = false; stato.chiuso = true; passa(1, 450); aggiornaInfoMedia(); assert.equal(inviati.length, 3);
stato.comando("vai:83"); stato.comando("vai:-1"); stato.comando("vai:1e9"); stato.comando("vai:9999999"); stato.comando("prossimo");
assert.deepEqual(salti, [83, "prossimo"]);
"""
        risultato = subprocess.run([node, "-"], input=script, text=True, capture_output=True, timeout=15, encoding="utf-8")
        self.assertEqual(risultato.returncode, 0, risultato.stdout + risultato.stderr)


if __name__ == "__main__":
    unittest.main()
