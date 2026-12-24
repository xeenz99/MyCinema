"""Findings of the owner on beta.27: player controls lost over the video and slow resume of converted movies."""
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import conversione  # noqa: E402
from core.player import leggi_dispositivo  # noqa: E402

APP = (ROOT / "ui_web" / "app.js").read_text(encoding="utf-8")
CSS = (ROOT / "ui_web" / "app.css").read_text(encoding="utf-8")


class MisuraDelloSchermo(unittest.TestCase):
    def test_il_player_manda_la_misura(self):
        corpo = APP[APP.index("const urlInfo = "):APP.index("const avviaFlusso = ")]
        self.assertIn('q.set("larghezza", String(larghezzaSchermo()))', corpo)
        self.assertIn('"larghezza"', re.search(r'"/api/video/info": \{[^}]*\}',
                                               (ROOT / "core" / "ui_web.py").read_text(encoding="utf-8")).group(0))


class LettoreDelTelefono(unittest.TestCase):
    """The native app declares what it can decode: the PC must not convert what the phone reads."""
    def test_dichiarazione_solo_con_nomi_conosciuti(self):
        d = leggi_dispositivo("h264,hevc,aac,ac3,hdr,../x,rm")
        self.assertEqual(d, {"video": ["h264", "hevc"], "audio": ["aac", "ac3"], "hdr": True})
        for guasta in (None, "", "hevc", "h264", "x" * 300, 3):
            self.assertIsNone(leggi_dispositivo(guasta))

    def test_si_converte_solo_quello_che_serve_e_alla_misura_dello_schermo(self):
        def piano(dispositivo, larghezza="1920", codec="hevc", largo=3840, **video):
            info = {"durata": 100, "video": dict({"codec": codec, "larghezza": largo, "altezza": largo * 9 // 16}, **video), "audio": [{"indice": 1, "codec": "ac3", "canali": 6, "lingua": "ita"}]}
            p = conversione.piano(info, leggi_dispositivo(dispositivo), None, larghezza)
            return p["copia_video"], p["larghezza"]
        hdr = {"trasferimento": "smpte2084"}
        self.assertTrue(piano("h264,hevc,aac,ac3")[0])
        self.assertTrue(piano("h264,hevc,aac,ac3,hdr", **hdr)[0])
        self.assertFalse(piano("h264,hevc,aac,ac3", **hdr)[0])                    # the screen does not show HDR
        self.assertEqual(piano("h264,aac"), (False, 1920))                        # to convert: at the size of the screen
        self.assertEqual(piano("h264,aac", "3840"), (False, None))
        self.assertEqual(piano("h264,aac", "1"), (False, 1280))                   # an absurd value: never a postage stamp
        for guasto in (None, "", "abc"):
            self.assertEqual(piano("h264,aac", guasto), (False, 1920))
        self.assertEqual(piano("h264,aac", largo=1920), (False, None))


class RipresaSenzaDoppiaConversione(unittest.TestCase):
    def test_hls_parte_dal_punto_di_ripresa(self):
        a = APP.index("          stato.hls = new Hls({")
        blocco = APP[a:APP.index("          stato.hls.loadSource(", a)]
        funzioni = APP[APP.index("function flussoRelativo("):APP.index("function prossimaSequenzaPlayer(")]
        r = self._node(funzioni + """
const prova = (posizione, durataFlusso) => { const fatti = [];
  class Hls { constructor(c) { fatti.push(c.startPosition); } once(_e, f) { this.f = f; }
    stopLoad() { fatti.push("ferma"); } startLoad(p) { fatti.push(p); } }
  Hls.Events = {LEVEL_LOADED: "l"};
  const stato = {posizione}, info = {durata_secondi: 6723}, corrente = () => true;
""" + blocco + """
  stato.hls.f("l", {details: {totalduration: durataFlusso}}); return fatti; };
console.log(JSON.stringify([prova(2281, 6723), prova(2281, 4442), prova(0, 6723)]));""")
        # Timeline completa: un solo avvio, già al punto giusto. Flusso già tagliato: si parte dal suo inizio.
        self.assertEqual(r, [[2281], [2281, "ferma", 0], [-1]])

    def _node(self, codice):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        r = subprocess.run([node, "-e", codice], capture_output=True, text=True, encoding="utf-8", timeout=20)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)


class ComandiSopraIlVideo(unittest.TestCase):
    def test_il_video_non_riempie_la_finestra(self):
        """WebView2 #5574: a video within 2 px of the window size hides every element drawn above it."""
        regola = next(r for r in re.findall(r"([^{}]+)\{([^{}]+)\}", CSS) if "margin: 3px" in r[1] and ".player-video" in r[0])
        self.assertIn("body.pc-pieno", regola[0])
        self.assertIn(".player-web.player-pc", regola[0])
        self.assertIn("calc(100% - 6px)", regola[1])
        dopo = CSS[CSS.index(regola[0]) + len(regola[0]):]
        self.assertNotRegex(dopo, r"\.player-pc[^{}]*\.player-video\s*\{[^}]*width:\s*100%")

    def test_i_tre_secondi_partono_dall_immagine(self):
        self.assertIn('video.addEventListener("playing", mostraComandi)', APP)


if __name__ == "__main__":
    unittest.main()
