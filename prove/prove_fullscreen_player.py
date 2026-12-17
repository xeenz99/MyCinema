"""Prove del comando fullscreen del player con API browser simulate."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest

RADICE = Path(__file__).resolve().parents[1]


class ProveFullscreenPlayer(unittest.TestCase):
    def test_comando_fullscreen(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        sorgente = (RADICE / "ui_web/app.js").read_text(encoding="utf-8")
        self.assertIn('else if (az === "schermo") comandoSchermoPlayer(root, video);', sorgente)
        funzione = sorgente.split("function comandoSchermoPlayer(root, video) {", 1)[1]
        funzione = "function comandoSchermoPlayer(root, video) {" + funzione.split("function esciSchermoIntero() {", 1)[0]
        script = """
const assert = require("node:assert/strict");
let chiamate, ANDROID, pc, installata, document;
function cornicePc() { return pc; }
function appSchermoIntero() { return installata || !!ANDROID; }
function alternaSchermoIntero() { chiamate.push("pc"); }
function esciSchermoIntero() { chiamate.push("esci"); }
function schermoInteroOrizzontale() { chiamate.push("standard"); }
""" + funzione + """
function verifica(opzioni, atteso) {
  chiamate = [];
  ANDROID = opzioni.android || null;
  pc = !!opzioni.pc;
  installata = !!opzioni.installata;
  document = {fullscreenEnabled: opzioni.abilitato,
              fullscreenElement: opzioni.elemento};
  const root = opzioni.standard ? {requestFullscreen() {}} : {};
  const video = {currentTime: 123, paused: false,
    webkitDisplayingFullscreen: !!opzioni.nativoAttivo};
  if (opzioni.nativo) {
    video.webkitEnterFullscreen = function() {
      chiamate.push("entra-nativo");
      if (opzioni.errore) throw Error("non pronto");
    };
    video.webkitExitFullscreen = function() { chiamate.push("esci-nativo"); };
  }
  comandoSchermoPlayer(root, video);
  assert.deepEqual(chiamate, [atteso]);
  assert.equal(video.currentTime, 123);
  assert.equal(video.paused, false);
}
verifica({nativo: true}, "entra-nativo");
verifica({nativo: true, standard: true, abilitato: false}, "entra-nativo");
verifica({nativo: true, nativoAttivo: true}, "esci-nativo");
verifica({nativo: true, errore: true}, "entra-nativo");
verifica({pc: true, nativo: true}, "pc");
verifica({android: true, nativo: true}, "standard");
verifica({installata: true, nativo: true}, "standard");
verifica({standard: true, abilitato: true, nativo: true}, "standard");
verifica({elemento: true, nativo: true}, "esci");
verifica({}, "standard");
"""
        risultato = subprocess.run([node, "-e", script], capture_output=True,
                                    text=True, timeout=15)
        self.assertEqual(risultato.returncode, 0, risultato.stderr)


if __name__ == "__main__":
    unittest.main()
