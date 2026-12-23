"""Findings of the owner on beta.27: player controls lost over the video and slow resume of converted movies."""
import json
import re
import shutil
import subprocess
import sys
import unittest
import urllib.parse
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.player import GestorePlayer, _limita_larghezza, leggi_dispositivo  # noqa: E402

APP = (ROOT / "ui_web" / "app.js").read_text(encoding="utf-8")
CSS = (ROOT / "ui_web" / "app.css").read_text(encoding="utf-8")


def sorgente(codec="hevc", larghezza=3840, diretta=False):
    return {"Id": "media", "SupportsDirectPlay": diretta, "RunTimeTicks": 67231650000,
            "DirectStreamUrl": "/Videos/item/stream?mediaSourceId=media" if diretta else None,
            "TranscodingUrl": "/videos/item/master.m3u8?MediaSourceId=media&VideoCodec=h264&api_key=SEGRETO",
            "MediaStreams": [{"Type": "Video", "Index": 0, "Codec": codec, "Width": larghezza},
                             {"Type": "Audio", "Index": 1, "Language": "ita", "IsDefault": True}]}


class ConversioneAllaMisuraDelloSchermo(unittest.TestCase):
    def larghezza(self, schermo, **dati):
        url = _limita_larghezza("http://x/videos/item/master.m3u8?a=1&maxwidth=9", sorgente(**dati), schermo)
        return urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)

    def test_4k_su_schermo_full_hd(self):
        self.assertEqual(self.larghezza("1920"), {"a": ["1"], "MaxWidth": ["1920"]})

    def test_non_tocca_cio_che_non_serve(self):
        invariata = {"a": ["1"], "maxwidth": ["9"]}
        self.assertEqual(self.larghezza("3840"), invariata)                      # schermo 4K
        self.assertEqual(self.larghezza("1920", larghezza=1920), invariata)      # film già Full HD
        self.assertEqual(self.larghezza("1920", codec="h264"), invariata)        # verrebbe solo copiato
        for guasto in (None, "", "abc"):
            self.assertEqual(self.larghezza(guasto), invariata)
        self.assertEqual(self.larghezza("1")["MaxWidth"], ["1280"])              # valore assurdo: mai un francobollo

    def flusso(self, voce, **parametri):
        gestore = GestorePlayer()
        self.addCleanup(gestore.stop.set)
        dati = type("D", (), {"percorso": lambda self, c: r"C:\Media\film.mkv"})()

        def risposta(metodo, url, *_):
            return {"MediaSources": [voce], "PlaySessionId": "gioco"} if metodo == "POST" else {"UserData": {}}
        with patch("core.player.streaming.token_attivo", return_value="TOKEN"), \
                patch("core.player.streaming._id_utente", return_value="utente"), \
                patch("core.player.streaming._id_di", return_value="item"), \
                patch.object(gestore, "_segmenti", return_value=[]), patch.object(gestore, "_json", side_effect=risposta):
            info = gestore.info(dati, "Film", "film", **parametri)
        return gestore.sessions[info["sessione"]]["url"]

    def test_la_misura_arriva_a_jellyfin(self):
        self.assertIn("MaxWidth=1920", self.flusso(sorgente(), larghezza="1920"))
        self.assertNotIn("MaxWidth", self.flusso(sorgente()))
        self.assertNotIn("MaxWidth", self.flusso(sorgente(codec="vp9", diretta=True), larghezza="1920"))

    def test_il_player_manda_la_misura(self):
        corpo = APP[APP.index("const urlInfo = "):APP.index("const avviaFlusso = ")]
        self.assertIn('q.set("larghezza", String(larghezzaSchermo()))', corpo)
        self.assertIn('"larghezza"', re.search(r'"/api/video/info": \{[^}]*\}',
                                               (ROOT / "core" / "ui_web.py").read_text(encoding="utf-8")).group(0))


class LettoreDelTelefono(unittest.TestCase):
    """The native app declares what it can decode: the PC must not convert what the phone reads."""
    def richieste(self, voce, **parametri):
        viste = []
        gestore = GestorePlayer()
        self.addCleanup(gestore.stop.set)
        dati = type("D", (), {"percorso": lambda self, c: "film.mkv"})()

        def risposta(metodo, _url, _token, corpo=None, _device=None):
            if metodo != "POST":
                return {"UserData": {}}
            viste.append(json.loads(json.dumps(corpo)))
            return {"MediaSources": [voce], "PlaySessionId": "gioco"}
        with patch("core.player.streaming.token_attivo", return_value="TOKEN"), \
                patch("core.player.streaming._id_utente", return_value="utente"), \
                patch("core.player.streaming._id_di", return_value="item"), \
                patch.object(gestore, "_segmenti", return_value=[]), patch.object(gestore, "_json", side_effect=risposta):
            info = gestore.info(dati, "Film", "film", **parametri)
        return viste, gestore.sessions[info["sessione"]]["url"]

    def test_dichiarazione_solo_con_nomi_conosciuti(self):
        d = leggi_dispositivo("h264,hevc,aac,ac3,hdr,../x,rm")
        self.assertEqual(d, {"video": ["h264", "hevc"], "audio": ["aac", "ac3"], "hdr": True})
        for guasta in (None, "", "hevc", "h264", "x" * 300, 3):
            self.assertIsNone(leggi_dispositivo(guasta))

    def test_lingua_scelta_senza_preparare_un_flusso_apposta(self):
        voce = sorgente(diretta=True)
        voce["MediaStreams"].insert(1, {"Type": "Audio", "Index": 2, "Language": "eng", "IsDefault": True})
        voce["MediaStreams"][2]["IsDefault"] = False
        d = leggi_dispositivo("h264,hevc,aac,ac3,hdr")
        viste, _ = self.richieste(voce, dispositivo=d)
        self.assertTrue(all(c["EnableDirectPlay"] for c in viste))
        self.assertEqual(viste[-1]["AudioStreamIndex"], 1)
        self.assertFalse(self.richieste(voce)[0][-1]["EnableDirectPlay"])   # il browser ne ha ancora bisogno
        profilo = viste[0]["DeviceProfile"]
        self.assertIn("mkv", profilo["DirectPlayProfiles"][0]["Container"])
        self.assertEqual(profilo["TranscodingProfiles"][0]["VideoCodec"], "hevc,h264")
        self.assertIn("HDR10", profilo["CodecProfiles"][0]["Conditions"][0]["Value"])

    def test_hdr_solo_se_lo_schermo_lo_mostra(self):
        viste, _ = self.richieste(sorgente(), dispositivo=leggi_dispositivo("h264,hevc,aac"))
        self.assertNotIn("HDR10", viste[0]["DeviceProfile"]["CodecProfiles"][0]["Conditions"][0]["Value"])

    def test_un_video_copiato_non_si_rimpicciolisce(self):
        self.assertNotIn("MaxWidth", self.richieste(sorgente(), larghezza="1920", dispositivo=leggi_dispositivo("h264,hevc,aac"))[1])
        self.assertIn("MaxWidth", self.richieste(sorgente(), larghezza="1920", dispositivo=leggi_dispositivo("h264,aac"))[1])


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
