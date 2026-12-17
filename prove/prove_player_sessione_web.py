"""Regressioni JavaScript del recupero sessione, eseguendo le funzioni reali del player."""
import shutil
import subprocess
import unittest
from pathlib import Path


class ProveSessioneWeb(unittest.TestCase):
    def test_recupero_e_ping_sessione_corrente(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        app = (Path(__file__).resolve().parents[1] / "ui_web" / "app.js").read_text(encoding="utf-8")
        riprova = app[app.index("  const riprova = async () => {"):
                      app.index("  $('[data-player-riprova]', root).onclick = riprova;")]
        ping = app[app.index("  function pingaPosizione(uscendo = false) {"):
                   app.index('  video.addEventListener("pause", () => { if (video.currentSrc')]
        script = """
const assert = require("node:assert/strict");
let stato, PLAYER, video, document, chiuse, avvii, messaggi, attese, sganci;
const conChiave = x => x, tr = (k, v) => v;
const messaggioPlayerErrore = m => messaggi.push(m);
const sganciaFlusso = () => { assert.equal(stato.sid, null); sganci++; };
const chiudiSessionePlayer = (sid, beacon, pos) => {
  chiuse.push([sid, pos]);
  return new Promise(ok => attese.push(ok));
};
const avviaFlusso = async da => { avvii.push(da); stato.sid = "nuova"; };
let richieste;
const fetch = () => new Promise(ok => richieste.push(ok));
const reset = () => {
  stato = { sid: "vecchia", posizione: 100, offset: 20, chiuso: false };
  PLAYER = stato;
  video = { currentSrc: "flusso", currentTime: 85, paused: true, readyState: 1 };
  document = { hidden: false };
  chiuse = []; avvii = []; messaggi = []; attese = []; sganci = 0; richieste = [];
};
""" + riprova + ping + """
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
        risultato = subprocess.run([node, "-"], input=script, text=True,
                                    capture_output=True, timeout=30, encoding="utf-8")
        self.assertEqual(risultato.returncode, 0, risultato.stdout + risultato.stderr)


if __name__ == "__main__":
    unittest.main()
