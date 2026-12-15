"""Prove di sicurezza del proxy Jellyfin server-side."""
import sys
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.player import GestorePlayer, ErrorePlayer, _safe


class ProvePlayer(unittest.TestCase):
    def setUp(self):
        self.p = GestorePlayer()
        self.p.stop.set()

    def tearDown(self):
        self.p.chiudi_tutte()

    def test_token_rimosso_dalle_url(self):
        url = _safe("http://127.0.0.1:8096/Videos/x/stream?api_key=SEGRETO&x=1")
        self.assertNotIn("SEGRETO", url)
        self.assertIn("x=1", url)

    def test_playlist_annidata_riscritta_senza_token(self):
        sid = "a" * 32
        base = "http://127.0.0.1:8096/Videos/id/master.m3u8"
        testo = '#EXTM3U\n#EXT-X-MEDIA:TYPE=SUBTITLES,URI="sub/list.m3u8?api_key=SEGRETO"\nseg/1.ts?api_key=SEGRETO\n'
        out = self.p._rewrite(testo, base, sid, "id")
        self.assertNotIn("SEGRETO", out)
        self.assertEqual(out.count("/api/video/risorsa?sid=" + sid), 2)
        self.assertIn("\n", out)

    def test_id_non_in_libreria_404(self):
        dati = type("D", (), {"percorso": lambda *a: None})()
        with self.assertRaises(ErrorePlayer) as errore:
            self.p._resolve(dati, "film", "id", "", "")
        self.assertEqual(errore.exception.codice, 404)
        presente = type("D", (), {"percorso": lambda *a: r"C:\\Media\\fuori-libreria.mkv"})()
        with patch("core.player.streaming._id_di", return_value=None):
            with self.assertRaises(ErrorePlayer) as errore:
                self.p._resolve(presente, "film", "id", "", "")
        self.assertEqual(errore.exception.codice, 404)

    def test_stagione_zero_valida_e_episodio_doppio(self):
        # Usa il vero Dati.percorso: S01E01-E02 viene indicizzato su entrambi gli episodi.
        from core.ui_web import Dati
        dati = Dati.__new__(Dati)
        percorso_doppio = r"C:\Media\Serie - S01E01-E02.mkv"
        dati._trova_serie = lambda sid: {
            "locale": {1: {1: percorso_doppio, 2: percorso_doppio},
                       0: {1: r"C:\Media\Speciale.mkv"}}
        }
        with patch("core.player.os.path.isfile", return_value=True):
            with patch("core.player.streaming._id_di", return_value="jf-episodio-doppio") as mappa:
                percorso, item = self.p._resolve(dati, "episodio", "serie-id", "1", "2")
        self.assertEqual(item, "jf-episodio-doppio")
        self.assertEqual(percorso, percorso_doppio)
        mappa.assert_called_once_with({"percorso": percorso_doppio})

        # Gli speciali di stagione 0 sono validi (episodio sempre >= 1).
        with patch("core.player.os.path.isfile", return_value=True):
            with patch("core.player.streaming._id_di", return_value="jf-speciale"):
                percorso, item = self.p._resolve(dati, "serie", "serie-id", "0", "1")
        self.assertEqual(item, "jf-speciale")
        self.assertEqual(percorso, r"C:\Media\Speciale.mkv")

    def test_stagione_episodio_non_interi_o_fuori_intervallo_404_senza_dettagli(self):
        dati = type("D", (), {"percorso": lambda *a: self.fail("non deve consultare la libreria")})()
        casi = [("", "1"), ("-1", "1"), ("1.0", "1"), (" 1", "1"),
                ("1", ""), ("1", "0"), ("1", "-2"), ("1", "1.5"), ("1", " 2"), ("1234567", "1"), ("1", "1234567")]
        for st, ep in casi:
            with self.subTest(st=st, ep=ep):
                with self.assertRaises(ErrorePlayer) as errore:
                    self.p._resolve(dati, "episodio", "serie-id", st, ep)
                self.assertEqual(errore.exception.codice, 404)
                self.assertEqual(str(errore.exception), "Video non disponibile")

    def test_episodio_locale_assente_o_non_indicizzato_messaggio_chiaro(self):
        dati = type("D", (), {"percorso": lambda *a: None})()
        with self.assertRaises(ErrorePlayer) as errore:
            self.p._resolve(dati, "episodio", "serie-id", "1", "3")
        self.assertEqual(errore.exception.codice, 404)
        self.assertEqual(str(errore.exception),
                         "Questo episodio non è ancora su Jellyfin: riprova tra poco")

        dati_file_mancante = type("D", (), {
            "percorso": lambda *a: r"C:\Media\episodio-non-piu-presente.mkv"
        })()
        with patch("core.player.os.path.isfile", return_value=False):
            with patch("core.player.streaming._id_di") as mappa:
                with self.assertRaises(ErrorePlayer) as errore:
                    self.p._resolve(dati_file_mancante, "episodio", "serie-id", "1", "3")
        self.assertEqual(errore.exception.codice, 404)
        self.assertEqual(str(errore.exception),
                         "Questo episodio non è ancora su Jellyfin: riprova tra poco")
        mappa.assert_not_called()

        dati = type("D", (), {"percorso": lambda *a: r"C:\Media\S01E03.mkv"})()
        with patch("core.player.os.path.isfile", return_value=True):
            with patch("core.player.streaming._id_di", return_value=None):
                with self.assertRaises(ErrorePlayer) as errore:
                    self.p._resolve(dati, "episodio", "serie-id", "1", "3")
        self.assertEqual(errore.exception.codice, 404)
        self.assertEqual(str(errore.exception),
                         "Questo episodio non è ancora su Jellyfin: riprova tra poco")

    def test_versione_predefinita_jellyfin_prima_nella_risposta(self):
        dati = type("D", (), {"percorso": lambda self, c: r"C:\Media\film.mp4"})()
        default = {
            "Id": "media-default", "Name": "Film - 1080p (Default)",
            "SupportsDirectPlay": True, "DirectStreamUrl": "/Videos/item-id/stream?mediaSourceId=media-default",
            "RunTimeTicks": 900000000,
        }
        alternativa = {
            "Id": "media-4k", "Name": "Film - 4K",
            "SupportsDirectPlay": True, "DirectStreamUrl": "/Videos/item-id/stream?mediaSourceId=media-4k",
            "RunTimeTicks": 900000000,
        }
        with patch("core.player.streaming.token_attivo", return_value="TOKEN"):
            with patch("core.player.streaming._id_utente", return_value="utente"):
                with patch("core.player.streaming._id_di", return_value="item-id"):
                    with patch.object(self.p, "_json", side_effect=[
                        {"MediaSources": [default, alternativa]},
                        {"Name": "Film", "RunTimeTicks": 900000000, "UserData": {}},
                    ]):
                        info = self.p.info(dati, "id-film", "film")
        self.assertEqual(info["versione"], "Film - 1080p (Default)")
        self.assertIn("media-default", self.p.sessions[info["sessione"]]["url"])
        self.assertNotIn("media-4k", self.p.sessions[info["sessione"]]["url"])

    def test_id_jellyfin_arbitrario_rifiutato(self):
        with self.assertRaises(ErrorePlayer):
            self.p._validate("http://127.0.0.1:8096/Videos/altro/stream", "giusto")

    def test_sessione_inesistente_rifiutata(self):
        with self.assertRaises(ErrorePlayer):
            self.p.apri("a" * 32)

    def test_range_206_inoltrato_e_token_non_esposto(self):
        sid = "b" * 32
        self.p.sessions[sid] = {
            "token": "SEGRETO", "item": "id",
            "url": "http://127.0.0.1:8096/Videos/id/stream",
            "base": "http://127.0.0.1:8096/Videos/id/stream",
            "mode": "diretta", "last": 0,
        }

        class Risposta:
            status = 206
            headers = {
                "Content-Type": "video/mp4", "Content-Length": "3",
                "Content-Range": "bytes 0-2/9", "Accept-Ranges": "bytes",
            }

        ricevuti = {}

        def finta(req, timeout=30):
            ricevuti.update(req.headers)
            return Risposta()

        with patch("core.player.urllib.request.urlopen", side_effect=finta):
            risposta = self.p.apri(sid, range_header="bytes=0-2")
        self.assertEqual(risposta["status"], 206)
        self.assertEqual(risposta["headers"]["Content-Range"], "bytes 0-2/9")
        self.assertEqual(ricevuti.get("Range") or ricevuti.get("range"), "bytes=0-2")
        self.assertNotIn("SEGRETO", repr(risposta))

    def test_info_non_espone_token_id_o_percorso(self):
        dati = type("D", (), {"percorso": lambda self, c: r"C:\Media\film.mp4"})()
        sorgente = {
            "Id": "JELLYFIN-ID-SEGRETO", "Name": "Film", "RunTimeTicks": 900000000,
            "SupportsDirectPlay": True,
            "DirectStreamUrl": "/Videos/JELLYFIN-ID-SEGRETO/stream?api_key=TOKEN-SEGRETO",
        }
        dettaglio = {
            "Name": "Film", "RunTimeTicks": 900000000,
            "UserData": {"PlaybackPositionTicks": 120000000},
        }
        with patch("core.player.streaming.token_attivo", return_value="TOKEN-SEGRETO"):
            with patch("core.player.streaming._id_utente", return_value="utente"):
                with patch("core.player.streaming._id_di", return_value="JELLYFIN-ID-SEGRETO"):
                    with patch.object(self.p, "_json", side_effect=[{"MediaSources": [sorgente]}, dettaglio]):
                        info = self.p.info(dati, "id-film", "film")
        serializzato = repr(info)
        for segreto in ("TOKEN-SEGRETO", "JELLYFIN-ID-SEGRETO", r"C:\Media"):
            self.assertNotIn(segreto, serializzato)
        self.assertEqual(info["posizione_ticks"], 120000000)
        self.assertEqual(info["modalita"], "diretta")

    def test_api_video_da_telefono_senza_sessione_403(self):
        from core.ui_web import Server
        server = Server.__new__(Server)
        server.chiave = "chiave-test"
        server.httpd = None
        server.httpd_tel = None
        server._thread_server = None
        server.porta = None
        server.finestra = None
        server._sessione_ok = lambda cookie: False
        with patch("core.ui_web.impostazioni.carica", return_value={}):
            server.avvia()
        remoto = ThreadingHTTPServer(("127.0.0.1", 0), server._gestore)
        remoto.remoto = True
        server.httpd_tel = remoto
        threading.Thread(target=remoto.serve_forever, daemon=True).start()
        try:
            url = f"http://127.0.0.1:{remoto.server_address[1]}/api/video/info?id=non-valido&tipo=film"
            with self.assertRaises(HTTPError) as errore:
                urlopen(url, timeout=5)
            self.assertEqual(errore.exception.code, 403)
        finally:
            server.chiudi()

    def test_info_preferisce_traccia_audio_italiana(self):
        dati = type("D", (), {"percorso": lambda self, c: r"C:\Media\film.mp4"})()
        sorgente = {
            "Id": "media-id", "Name": "Film", "RunTimeTicks": 900000000,
            "SupportsDirectPlay": True, "DirectStreamUrl": "/Videos/item-id/stream",
            "MediaStreams": [
                {"Type": "Audio", "Index": 0, "Language": "eng", "Title": "English"},
                {"Type": "Audio", "Index": 2, "Language": "ita", "Title": "Italiano"},
            ],
        }
        chiamate = []
        def jellyfin(method, url, token, body=None, device=None):
            chiamate.append((method, body, token, device))
            if method == "GET":
                return {"UserData": {"PlaybackPositionTicks": 0}, "RunTimeTicks": 900000000}
            return {"MediaSources": [sorgente], "PlaySessionId": "play"}
        with patch("core.player.streaming.token_attivo", return_value="TOKEN"):
            with patch("core.player.streaming._id_utente", return_value="utente"):
                with patch("core.player.streaming._id_di", return_value="item-id"):
                    with patch.object(self.p, "_json", side_effect=jellyfin):
                        self.p.info(dati, "id-film", "film")
        post = [c for c in chiamate if c[0] == "POST"]
        self.assertEqual(len(post), 2)
        self.assertEqual(post[1][1]["MediaSourceId"], "media-id")
        self.assertEqual(post[1][1]["AudioStreamIndex"], 2)
        self.assertEqual(post[1][2], "TOKEN")
        self.assertTrue(post[1][3].startswith("MyCinema-"))

    def test_stop_conversione_usa_device_e_play_session(self):
        chiamata = {}
        class Risposta:
            def __enter__(self): return self
            def __exit__(self, *args): return False
        def finta(req, timeout=8):
            chiamata["url"] = req.full_url
            chiamata["headers"] = dict(req.header_items())
            return Risposta()
        sessione = {"mode": "conversione", "token": "TOKEN-SERVER",
                    "device": "device-123", "play": "play-456"}
        with patch("core.player.urllib.request.urlopen", side_effect=finta):
            GestorePlayer._stop_encoding(sessione)
        self.assertIn("deviceId=device-123", chiamata["url"])
        self.assertIn("playSessionId=play-456", chiamata["url"])
        self.assertIn("TOKEN-SERVER", repr(chiamata["headers"]))

    def test_playlist_non_esce_dall_item(self):
        with self.assertRaises(ErrorePlayer):
            self.p._rewrite(
                "http://127.0.0.1:8096/Videos/altro/seg.ts",
                "http://127.0.0.1:8096/Videos/id/master.m3u8", "c" * 32, "id",
            )


if __name__ == "__main__":
    unittest.main()
