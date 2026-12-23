"""Prove del passaggio episodio con video e rete simulati."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

class ProvePassaggioEpisodio(unittest.TestCase):
    def test_isola_sessioni_e_posizioni(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node non disponibile")
        sorgente = (Path(__file__).resolve().parents[1] / "ui_web/app.js").read_text(encoding="utf-8")
        self.assertIn("await passaEpisodioPlayer(stato, info.prossimo, sganciaFlusso, avviaFlusso)", sorgente)
        self.assertIn("stato.posizione = posizioneAvvioPlayer(posizione, info);", sorgente)
        inizio = sorgente.index("function posizioneFinalePlayer(")
        fine = sorgente.index("async function apriPlayer(", inizio)
        inizio_chiusura = sorgente.index("async function chiudiPlayer(")
        fine_chiusura = sorgente.index("// ------------------------------------------------------------------ Guarda su", inizio_chiusura)
        script = sorgente[inizio:fine] + sorgente[inizio_chiusura:fine_chiusura] + """
const assert = require('node:assert/strict');
let PLAYER, CHIUSURA_PLAYER, eventi, s, rispondi, rimossa, aggiornate;
let comandiAndroid;
const android = (...args) => comandiAndroid.push(args);
let REVISIONE_ROTTA = 0, REVISIONE_VISTI = 0, GENERAZIONE_PLAYER = 0, SALVATAGGI_VISTI = 0, HOME_T = 0;
const location = {hash:"#/serie/a"};
const rotta = () => ({pagina:"serie", arg:"a"});
const setTimeout = () => {};
const window = {removeEventListener() {}}, document = window;
const navigator = {};
function esciSchermoIntero() {}
async function paginaSerie(id, opzioni) {
  assert.equal(id, "a");
  assert(opzioni.silenziosa && opzioni.valida());
  aggiornate++;
}
async function chiudiSessionePlayer(sid, beacon, pos, conferma = false, attendi = false, seq) {
  eventi.push([sid, pos]);
  assert.equal(s.sid, null);
  assert.equal(beacon, false);
  if (conferma) await new Promise(resolve => { rispondi = resolve; });
  assert(conferma || attendi);
  assert(Number.isSafeInteger(seq));
  return true;
}
function prepara() {
  eventi = [];
  comandiAndroid = [];
  s = {sid:'ep1', riproduzioneIniziata:true, video:{currentSrc:'vecchio', readyState:4,currentTime:1150},
       offset:200, posizione:1340, dati:{st:1,ep:1}, info:{durata_secondi:1350}};
  PLAYER = s;
}
async function prova() {
  assert.equal(posizioneAvvioPlayer(0, {posizione_secondi: 480}), 0);
  assert.equal(posizioneAvvioPlayer(null, {posizione_secondi: 480}), 480);
  prepara();
  const sgancia = () => {
    assert.equal(s.sid,null);
    s.video.currentTime=0;
    s.video.readyState=0;
    s.posizione=0;
  };
  let avvii=0;
  const avvia = async pos => {
    avvii++;
    assert.equal(pos,0);
    assert.equal(s.posizione,0);
    assert.equal(s.offset,0);
    assert.equal(s.dati.ep,2);
    s.sid='ep2';
  };
  await Promise.all([passaEpisodioPlayer(s,{st:1,ep:2},sgancia,avvia),
                     passaEpisodioPlayer(s,{st:1,ep:2},sgancia,avvia)]);
  assert.deepEqual(eventi,[['ep1',1350]]);
  assert.equal(avvii,1);
  assert.equal(posizioneFinalePlayer(s),null);
  s.posizione=450;
  assert.equal(posizioneFinalePlayer(s),null);
  s.video={currentSrc:'nuovo',readyState:4,currentTime:7};
  assert.equal(posizioneFinalePlayer(s),null);
  s.riproduzioneIniziata=true;
  assert.equal(posizioneFinalePlayer(s),7);
  s.video.currentTime=0;
  assert.equal(posizioneFinalePlayer(s),0);
  prepara();
  await passaEpisodioPlayer(s,{st:1,ep:2},()=>{s.chiuso=true},avvia);
  assert.equal(avvii,1);
  assert.deepEqual(eventi,[['ep1',1350]]);

  // L'uscita deve inviare la posizione del vecchio video prima che pause/load la azzerino.
  prepara();
  s.dati.serie = "a";
  rimossa = false; aggiornate = 0;
  Object.assign(s.video, {
    pause() { this.currentTime = 0; }, removeAttribute() { this.currentSrc = ""; },
    load() { this.readyState = 0; }
  });
  s.root = {remove() {
    assert.deepEqual(comandiAndroid, [["playerAttivo", false]]);
    rimossa = true;
  }};
  const chiusura = chiudiPlayer();
  assert(rimossa);
  assert.equal(PLAYER, null);
  assert.deepEqual(eventi, [["ep1", 1350]]);
  assert.equal(typeof rispondi, "function");
  assert.equal(aggiornate, 0);
  rispondi();
  await chiusura;
  assert.equal(aggiornate, 1);
}
prova().catch(e=>{console.error(e);process.exitCode=1});
"""
        with tempfile.TemporaryDirectory() as cartella:
            file = Path(cartella) / "prova.cjs"
            file.write_text(script, encoding="utf-8")
            risultato = subprocess.run([node, str(file)], stdin=subprocess.DEVNULL,
                                       capture_output=True, text=True, timeout=15)
        self.assertEqual(risultato.returncode, 0, risultato.stderr)


    def test_f25_03_seek_audio_disconnessione_e_prossimo(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node non disponibile")
        sorgente = (Path(__file__).resolve().parents[1] / "ui_web/app.js").read_text(encoding="utf-8")
        a = sorgente.index("function posizioneFinalePlayer(")
        b = sorgente.index("async function apriPlayer(", a)
        c = sorgente.index("  const riavviaFlusso =")
        d = sorgente.index('  sottotitoliSelect.addEventListener("change"', c)
        script = sorgente[a:b] + """
const assert = require("node:assert/strict");
let PLAYER, offline = false, ritarda = null;
const eventi = [], avvii = [], errori = [];
const tr = (k, fallback) => fallback;
const messaggioPlayerErrore = msg => errori.push(msg);
async function chiudiSessionePlayer(sid, beacon, pos, conferma, attendi, seq) {
  eventi.push({sid, pos, seq});
  if (ritarda) await ritarda;
  return !offline;
}
function prepara(stato) {
  const video = stato.video, root = {}, retry = {};
  const $ = () => retry;
  let audioChange;
  const audioSelect = {value:"2", disabled:false, addEventListener(n, fn) {audioChange=fn;}};
  const salvaTracce = () => {};
  const descrivi = t => t;
  const sganciaFlusso = () => {
    assert.equal(stato.sid, null);
    video.currentTime = 0;
    video.readyState = 0;
  };
  const avviaFlusso = async (pos, play = true) => {
    avvii.push({ep:stato.dati.ep, pos, play, audio:stato.audio});
    stato.sid = "ep" + stato.dati.ep + "-new";
    stato.offset = pos;
    stato.posizione = pos;
    video.currentTime = 0;
    video.readyState = 4;
    stato.riproduzioneIniziata = true;
  };
""" + sorgente[c:d] + """
  return {audioChange, retry: retry.onclick, sganciaFlusso, avviaFlusso, audioSelect};
}
async function prova() {
  const stato = {sid:"ep1", dati:{st:1, ep:1}, audio:1,
    audioEsplicito:false, posizione:250, offset:200, riproduzioneIniziata:true,
    info:{modalita:"conversione", durata_secondi:1350},
    video:{currentSrc:"old", currentTime:50, readyState:4, duration:1150, paused:true}};
  PLAYER = stato;
  const h = prepara(stato);
  // Intro seek is inside the current stream; outro seek crosses its origin.
  assert.deepEqual(destinazioneSeekPlayer(stato, 320), {posizione:320, relativo:120, riavvia:false});
  assert.equal(destinazioneSeekPlayer(stato, 90).riavvia, true);
  stato.video.currentTime=120;
  stato.posizione=320;
  offline=true;
  await h.audioChange();
  assert.equal(stato.sid,null);
  assert.equal(stato.audio,2);
  assert.equal(h.audioSelect.disabled,false);
  assert.equal(avvii.length,0);
  assert.equal(errori.length,1);
  assert.equal(stato.chiusureInAttesa.length,1);
  const old = {...eventi[0]};
  assert.equal(old.sid,"ep1");
  assert.equal(old.pos,320);
  offline=false;
  await h.retry();
  assert.deepEqual(eventi,[old,old]); // identical sequence and position on retry
  assert.deepEqual(avvii,[{ep:1,pos:320,play:false,audio:2}]);
  assert.equal(stato.chiusureInAttesa.length,0);
  // Seek to the outro and advance through the real episode transition.
  stato.video.currentTime=1020;
  stato.posizione=1340;
  assert.equal(posizioneFinalePlayer(stato),1340);
  await passaEpisodioPlayer(stato,{st:1,ep:2},h.sganciaFlusso,h.avviaFlusso);
  assert.equal(eventi[2].sid,"ep1-new");
  assert.equal(eventi[2].pos,1340);
  assert(eventi[2].seq>old.seq);
  assert.deepEqual(avvii[1],{ep:2,pos:0,play:true,audio:null});
  assert.equal(stato.audioEsplicito,false);
  // Delayed network completion must never start a flow on a detached player.
  let libera;
  ritarda = new Promise(resolve=>{libera=resolve;});
  const cambio = passaEpisodioPlayer(stato,{st:1,ep:3},h.sganciaFlusso,h.avviaFlusso);
  const nuovo = {sid:"other",dati:{st:4,ep:5},posizione:77};
  PLAYER=nuovo;
  libera();
  await cambio;
  assert.equal(avvii.length,2);
  assert.equal(stato.dati.ep,2);
  assert.deepEqual(PLAYER,{sid:"other",dati:{st:4,ep:5},posizione:77});
  assert.equal(eventi[3].sid,"ep2-new");
}
prova().catch(e=>{console.error(e);process.exitCode=1;});
"""
        with tempfile.TemporaryDirectory() as cartella:
            file = Path(cartella) / "prova.cjs"
            file.write_text(script, encoding="utf-8")
            risultato = subprocess.run([node, str(file)], stdin=subprocess.DEVNULL,
                                       capture_output=True, text=True, timeout=15)
        self.assertEqual(risultato.returncode, 0, risultato.stderr)


if __name__ == "__main__":
    unittest.main()
