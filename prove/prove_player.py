"""Prove di sicurezza del proxy Jellyfin server-side."""
import sys
import collections
import json
import threading
import time
import unittest
import urllib.parse
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError, URLError
from urllib.request import urlopen
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.player import GestorePlayer, ErrorePlayer, _safe


class ProvePlayer(unittest.TestCase):
    def setUp(self):
        self.p = GestorePlayer()
        self.p.stop.set()
        # I singoli casi possono simulare urlopen, il trasporto Jellyfin reale resta escluso.
        self.enterContext(patch("core.player.urllib.request.urlopen", side_effect=OSError("Rete esclusa nella prova")))

    def tearDown(self):
        self.p.chiudi_tutte()

    def test_token_rimosso_dalle_url(self):
        url = _safe("http://127.0.0.1:8096/Videos/x/stream?api_key=SEGRETO&x=1")
        self.assertNotIn("SEGRETO", url)
        self.assertIn("x=1", url)

    def test_playlist_annidata_riscritta_senza_token(self):
        sid = "a" * 32
        base = "http://127.0.0.1:8096/Videos/id/master.m3u8"
        self.p._registra_sessione(sid, {
            "token": "TOKEN", "item": "id", "url": base, "base": base,
            "mode": "diretta", "last": 0, "resources": {},
            "access_suffix": "&t=chiave-locale",
        })
        testo = chr(10).join((
            '#EXTM3U',
            '#EXT-X-MEDIA:TYPE=SUBTITLES,URI="sub/list.m3u8?api_key=SEGRETO"',
            'seg/1.ts?api_key=SEGRETO',
        )) + chr(10)
        out = self.p._rewrite(testo, base, sid, "id")
        self.assertNotIn("SEGRETO", out)
        self.assertIn("t=chiave-locale", out)
        self.assertEqual(out.count("/api/video/risorsa?sid=" + sid), 2)
        self.assertIn(chr(10), out)

    def test_id_non_in_libreria_404(self):
        dati = type("D", (), {"percorso": lambda *a: None})()
        with self.assertRaises(ErrorePlayer) as errore:
            self.p._resolve(dati, "film", "id", "", "")
        self.assertEqual(errore.exception.codice, 404)
        presente = type("D", (), {"percorso": lambda *a: r"C:\\Media\\fuori-libreria.mkv"})()
        with patch("core.player.streaming._id_di", return_value=None), \
                patch("core.player.streaming._cerca_id_percorso", return_value=None):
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
            with patch("core.player.streaming._id_di", return_value=None), \
                patch("core.player.streaming._cerca_id_percorso", return_value=None):
                with self.assertRaises(ErrorePlayer) as errore:
                    self.p._resolve(dati, "episodio", "serie-id", "1", "3")
        self.assertEqual(errore.exception.codice, 404)
        self.assertEqual(str(errore.exception),
                         "Questo episodio non è ancora su Jellyfin: riprova tra poco")

    def test_errore_ricerca_jellyfin_non_equivale_a_episodio_mancante(self):
        dati = type("D", (), {"percorso": lambda *a: r"C:\Media\S01E03.mkv"})()
        casi = (
            (TimeoutError("TOKEN-PRIVATO"), 503, "Jellyfin non raggiungibile"),
            (OSError("TOKEN-PRIVATO"), 503, "Jellyfin non raggiungibile"),
            (RuntimeError("TOKEN-PRIVATO"), 502, "Richiesta Jellyfin rifiutata"),
            (ValueError("TOKEN-PRIVATO"), 502, "Richiesta Jellyfin rifiutata"),
        )
        for tipo, st, ep in (("episodio", "1", "3"), ("film", "", "")):
            for exc, codice, messaggio in casi:
                with self.subTest(tipo=tipo, eccezione=type(exc).__name__):
                    with patch("core.player.os.path.isfile", return_value=True):
                        with patch("core.player.streaming._id_di", side_effect=exc):
                            with self.assertLogs("root", level="WARNING") as registro:
                                with self.assertRaises(ErrorePlayer) as errore:
                                    self.p._resolve(dati, tipo, "id", st, ep)
                    self.assertEqual(errore.exception.codice, codice)
                    self.assertEqual(str(errore.exception), messaggio)
                    self.assertNotIn("TOKEN-PRIVATO", str(errore.exception))
                    self.assertNotIn("TOKEN-PRIVATO", "\n".join(registro.output))

    def test_ricerca_jellyfin_riprova_dopo_errore_temporaneo(self):
        percorso = r"C:\Media\S01E03.mkv"
        dati = type("D", (), {"percorso": lambda *a: percorso})()
        with patch("core.player.os.path.isfile", return_value=True):
            with patch("core.player.streaming._id_di",
                       side_effect=[TimeoutError(), "item-id"]) as mappa:
                with self.assertRaises(ErrorePlayer) as errore:
                    self.p._resolve(dati, "episodio", "id", "1", "3")
                self.assertEqual(errore.exception.codice, 503)
                self.assertEqual(self.p._resolve(dati, "episodio", "id", "1", "3"),
                                 (percorso, "item-id"))
                self.assertEqual(mappa.call_count, 2)

    def test_episodio_appena_indicizzato_disponibile_senza_riavvio(self):
        percorso = r"C:\Media\S01E03.mkv"
        dati = SimpleNamespace(percorso=lambda *_: percorso)
        with patch("core.player.os.path.isfile", return_value=True), \
                patch("core.player.streaming._id_di", return_value=None), \
                patch("core.player.streaming._cerca_id_percorso", return_value="nuovo") as cerca:
            self.assertEqual(self.p._resolve(dati, "episodio", "id", "1", "3"), (percorso, "nuovo"))
            cerca.assert_called_once_with(percorso)

    def test_indice_isolato_per_profilo_token_e_server(self):
        from core import streaming
        profilo = {"id": "p1", "jellyfin_id": "u1"}
        percorso = r"C:\Media\film.mp4"
        item = {"Id": "id1", "Type": "Movie", "Name": "Film", "Path": percorso}
        with patch.object(streaming, "_indice", {"t": 0.0, "percorsi": {}, "episodi": {}, "film": []}), \
             patch.object(streaming.profili, "attivo", side_effect=lambda: dict(profilo)), \
             patch.object(streaming, "_token", return_value="token1") as token, \
             patch.object(streaming, "_id_utente", side_effect=lambda tok: profilo["jellyfin_id"]), \
             patch.object(streaming, "_elementi", return_value=[item]) as elementi, \
             patch.object(streaming, "INDIRIZZO", "http://127.0.0.1:8096"):
            self.assertEqual(streaming._id_di({"percorso": percorso}), "id1")
            self.assertEqual(streaming._id_di({"percorso": percorso}), "id1")
            self.assertEqual(elementi.call_count, 1)
            profilo.update(id="p2", jellyfin_id="u2")
            elementi.return_value = []
            self.assertIsNone(streaming._id_di({"percorso": percorso}))
            self.assertIsNone(streaming._id_di({"percorso": percorso}))
            self.assertEqual(elementi.call_count, 2)
            token.return_value = "token2"
            self.assertIsNone(streaming._id_di({"percorso": percorso}))
            self.assertEqual(elementi.call_count, 3)
            with patch.object(streaming, "INDIRIZZO", "http://127.0.0.1:8097"):
                self.assertIsNone(streaming._id_di({"percorso": percorso}))
                self.assertEqual(elementi.call_count, 4)

    def test_indice_risposta_anomala_non_memorizzata(self):
        from core import streaming
        profilo = {"id": "p1", "jellyfin_id": "u1"}
        iniziale = {"t": 0.0, "percorsi": {}, "episodi": {}, "film": []}
        with patch.object(streaming, "_indice", iniziale), \
             patch.object(streaming.profili, "attivo", return_value=profilo), \
             patch.object(streaming, "_token", return_value="token1"), \
             patch.object(streaming, "_id_utente", return_value="u1"), \
             patch.object(streaming, "_richiesta", side_effect=[{}, None, {"Items": []}]):
            with self.assertRaises(RuntimeError):
                streaming._indice_jellyfin()
            self.assertIs(streaming._indice, iniziale)
            self.assertEqual(streaming._indice["t"], 0)
            self.assertEqual(streaming._indice_jellyfin()["percorsi"], {})
            self.assertGreater(streaming._indice["t"], 0)

    def test_indice_miss_percorso_rinnovo_limitato(self):
        from core import streaming
        percorso = r"C:\Media\nuovo.mp4"
        profilo = {"id": "p1", "jellyfin_id": "u1"}
        item = {"Id": "nuovo", "Type": "Movie", "Name": "Film", "Path": percorso}
        with patch.object(streaming, "_indice", {"t": 0.0, "percorsi": {}, "episodi": {}, "film": []}), \
             patch.object(streaming.profili, "attivo", return_value=profilo), \
             patch.object(streaming, "_token", return_value="token1"), \
             patch.object(streaming, "_id_utente", return_value="u1"), \
             patch.object(streaming, "_elementi", side_effect=[[], [item]]) as elementi:
            self.assertIsNone(streaming._id_di({"percorso": percorso}))
            self.assertIsNone(streaming._id_di({"percorso": percorso}))
            self.assertEqual(elementi.call_count, 1)
            streaming._indice["t"] -= streaming.INDICE_MISS_PERCORSO_S + 1
            self.assertEqual(streaming._id_di({"percorso": percorso}), "nuovo")
            self.assertEqual(elementi.call_count, 2)

    def test_indice_cambio_profilo_durante_richiesta_non_pubblicato(self):
        from core import streaming
        profilo = {"id": "p1", "jellyfin_id": "u1"}
        iniziale = {"t": 0.0, "percorsi": {}, "episodi": {}, "film": []}

        def cambia_profilo(*args, **kwargs):
            profilo.update(id="p2", jellyfin_id="u2")
            return []

        with patch.object(streaming, "_indice", iniziale), \
             patch.object(streaming.profili, "attivo", side_effect=lambda: dict(profilo)), \
             patch.object(streaming, "_token", return_value="token1"), \
             patch.object(streaming, "_id_utente", return_value="u1"), \
             patch.object(streaming, "_elementi", side_effect=cambia_profilo):
            with self.assertRaises(RuntimeError):
                streaming._indice_jellyfin()
            self.assertIs(streaming._indice, iniziale)

    def test_info_errore_identita_non_avvia_ricerca_o_flusso(self):
        for exc, codice in ((TimeoutError("TOKEN-PRIVATO"), 503),
                            (RuntimeError("TOKEN-PRIVATO"), 502)):
            with self.subTest(codice=codice):
                with patch("core.player.streaming.token_attivo", return_value="token"), \
                     patch("core.player.streaming._id_utente", side_effect=exc), \
                     patch.object(self.p, "_resolve") as ricerca, \
                     patch.object(self.p, "_json") as richiesta:
                    with self.assertLogs("root", level="WARNING") as registro:
                        with self.assertRaises(ErrorePlayer) as errore:
                            self.p.info(None, "film", "film")
                    self.assertEqual(errore.exception.codice, codice)
                    self.assertNotIn("TOKEN-PRIVATO", str(errore.exception))
                    self.assertNotIn("TOKEN-PRIVATO", "\n".join(registro.output))
                    ricerca.assert_not_called()
                    richiesta.assert_not_called()

    def test_info_connessione_iniziale_riprova_solo_la_lettura(self):
        dati = type("D", (), {"percorso": lambda *a: r"C:\Media\film.mp4"})()
        sorgente = {"Id": "media", "Name": "Film", "SupportsDirectPlay": True,
                    "DirectStreamUrl": "/Videos/item/stream", "RunTimeTicks": 900000000}
        def jellyfin(method, url, token, body=None, device=None):
            if method == "POST":
                self.assertEqual(body["StartTimeTicks"], 1250000000)
                return {"MediaSources": [sorgente]}
            return {}
        with patch("core.player.streaming.token_attivo", return_value="token"), \
             patch("core.player.streaming._id_utente", side_effect=[URLError(ConnectionRefusedError()), "u1"]) as identita, \
             patch.object(self.p.stop, "wait", return_value=False), \
             patch("core.player.streaming._id_di", return_value="item"), \
             patch.object(self.p, "_json", side_effect=jellyfin) as chiamate:
            info = self.p.info(dati, "film", "film", posizione=125)
        self.assertEqual(identita.call_count, 2)
        self.assertEqual(info["posizione_secondi"], 125)
        self.assertEqual(sum(c.args[0] == "POST" for c in chiamate.call_args_list), 1)
        self.assertEqual(len(self.p.sessions), 1)

    def test_info_connessione_iniziale_non_riprova_senza_contesto_valido(self):
        for caso, attese, codice in (("persistente", 2, 503), ("chiusura", 1, 503),
                                    ("profilo", 1, 403), ("server", 1, 403)):
            with self.subTest(caso=caso), \
                 patch("core.player.streaming.token_attivo", return_value="token"), \
                 patch("core.player.streaming.profili.id_attivo", side_effect=["p1", "p2" if caso == "profilo" else "p1"]), \
                 patch("core.player.streaming._id_utente", side_effect=URLError(ConnectionRefusedError())) as identita, \
                 patch.object(self.p.stop, "wait", return_value=caso == "chiusura") as attesa, \
                 patch.object(self.p, "_resolve") as ricerca, \
                 patch.object(self.p, "_json") as richiesta:
                from core import streaming
                server = streaming.INDIRIZZO
                def aspetta(_):
                    if caso == "server":
                        streaming.INDIRIZZO = server + "/changed"
                    return caso == "chiusura"
                attesa.side_effect = aspetta
                try:
                    with self.assertRaises(ErrorePlayer) as errore:
                        self.p.info(None, "film", "film")
                finally:
                    streaming.INDIRIZZO = server
                self.assertEqual(errore.exception.codice, codice)
                self.assertEqual(identita.call_count, attese)
                ricerca.assert_not_called()
                richiesta.assert_not_called()
                self.assertFalse(self.p.sessions)

    def test_info_profilo_cambiato_prima_della_ricerca(self):
        with patch("core.player.streaming.token_attivo", side_effect=["token1", "token2"]), \
             patch("core.player.streaming._id_utente", return_value="u1"), \
             patch.object(self.p, "_resolve") as ricerca:
            with self.assertRaises(ErrorePlayer) as errore:
                self.p.info(None, "film", "film")
            self.assertEqual(errore.exception.codice, 403)
            ricerca.assert_not_called()

    def test_playbackinfo_404_rinnova_id_esatto_una_sola_volta(self):
        percorso = r"C:\Media\film.mp4"
        dati = type("D", (), {"percorso": lambda *a: percorso})()
        sorgente = {"Id": "media", "Name": "Film", "SupportsDirectPlay": True,
                    "DirectStreamUrl": "/Videos/nuovo/stream", "RunTimeTicks": 900000000}
        def jellyfin(method, url, token, body=None, device=None):
            if "/Items/vecchio/PlaybackInfo" in url:
                raise ErrorePlayer("Richiesta Jellyfin rifiutata", 404) from HTTPError(url, 404, "", None, None)
            if method == "POST":
                self.assertIn("/Items/nuovo/PlaybackInfo", url)
                self.assertEqual(body["StartTimeTicks"], 1250000000)
                return {"MediaSources": [sorgente]}
            return {}
        with patch("core.player.streaming.token_attivo", return_value="token"), \
             patch("core.player.streaming._id_utente", return_value="u1"), \
             patch("core.player.streaming._id_di", return_value="vecchio"), \
             patch("core.player.streaming._rinnova_id_percorso", return_value="nuovo") as rinnovo, \
             patch.object(self.p, "_json", side_effect=jellyfin) as chiamate:
            info = self.p.info(dati, "film", "film", posizione=125)
        rinnovo.assert_called_once_with(percorso, "vecchio", "token")
        self.assertEqual(info["posizione_secondi"], 125)
        self.assertEqual(self.p.sessions[info["sessione"]]["item"], "nuovo")
        self.assertEqual(sum(c.args[0] == "POST" for c in chiamate.call_args_list), 2)

    def test_playbackinfo_non_riprova_400_o_secondo_404(self):
        dati = type("D", (), {"percorso": lambda *a: r"C:\Media\film.mp4"})()
        for codice, n in ((400, 1), (404, 2)):
            def jellyfin(method, url, token, body=None, device=None):
                raise ErrorePlayer("Richiesta Jellyfin rifiutata", 404) from HTTPError(url, codice, "", None, None)
            with self.subTest(codice=codice), \
                 patch("core.player.streaming.token_attivo", return_value="token"), \
                 patch("core.player.streaming._id_utente", return_value="u1"), \
                 patch("core.player.streaming._id_di", return_value="vecchio"), \
                 patch("core.player.streaming._rinnova_id_percorso", return_value="nuovo") as rinnovo, \
                 patch.object(self.p, "_json", side_effect=jellyfin) as chiamate:
                with self.assertRaises(ErrorePlayer):
                    self.p.info(dati, "film", "film")
                self.assertEqual(chiamate.call_count, n)
                self.assertEqual(rinnovo.call_count, n - 1)
                self.assertFalse(self.p.sessions)

    def test_rinnovo_id_non_sostituisce_un_file_con_altro(self):
        from core import streaming
        import os
        percorso = r"C:\Media\film.mp4"
        chiave = os.path.normcase(os.path.abspath(percorso))
        vecchio = {"t": time.time() - 30, "percorsi": {chiave: "vecchio"}}
        nuovo = {"t": time.time(), "percorsi": {"altro-file": "nuovo"}}
        self.enterContext(patch.object(streaming, "_rinnovi_404", {}))
        cerca = self.enterContext(patch.object(streaming, "_cerca_id_percorso", return_value=None))
        with patch.object(streaming, "_token", return_value="token"), \
             patch.object(streaming, "_indice_jellyfin", side_effect=[vecchio, nuovo]) as indice:
            self.assertIsNone(streaming._rinnova_id_percorso(percorso, "vecchio", "token"))
            self.assertEqual(indice.call_count, 2)
        vecchio["t"] = time.time()
        with patch.object(streaming, "_token", return_value="token"), \
             patch.object(streaming, "_indice_jellyfin", return_value=vecchio) as indice:
            self.assertIsNone(streaming._rinnova_id_percorso(percorso, "vecchio", "token"))
            indice.assert_called_once_with()
        self.assertEqual(cerca.call_count, 2)

    def test_rinnovo_404_indice_fresco_cerca_subito_lo_stesso_file(self):
        from core import streaming
        import os
        percorso = r"C:\Media\S01E03.mkv"
        chiave = os.path.normcase(os.path.abspath(percorso))
        vecchio = {"t": time.time(), "percorsi": {chiave: "vecchio"}}
        nuovo = {"t": time.time(), "percorsi": {chiave: "nuovo"}}
        with patch.object(streaming, "_token", return_value="token"), \
             patch.object(streaming, "_rinnovi_404", {}), \
             patch.object(streaming, "_indice_jellyfin", side_effect=[vecchio, nuovo]) as indice, \
             patch.object(streaming, "_cerca_id_percorso") as cerca:
            self.assertEqual(streaming._rinnova_id_percorso(percorso, "vecchio", "token"), "nuovo")
            indice.assert_called_with(forza=True, precedente=vecchio)
            cerca.assert_not_called()

    def test_rinnovo_404_ricerca_esatta_aggiorna_solo_il_percorso(self):
        from core import streaming
        import os
        percorso = r"C:\Media\S01E03.mkv"
        chiave = os.path.normcase(os.path.abspath(percorso))
        ep = ("serie", 1, 3)
        snapshot = {"t": time.time(), "chiave": ("server", "profilo", b"token"),
                    "percorsi": {chiave: "vecchio", "altro-file": "altro"},
                    "episodi": {ep: "vecchio"}, "film": []}
        with patch.object(streaming, "_token", return_value="token"), \
             patch.object(streaming, "_rinnovi_404", {}), \
             patch.object(streaming, "_indice", snapshot), \
             patch.object(streaming, "_identita_indice", return_value=(snapshot["chiave"], "token", "utente")), \
             patch.object(streaming, "_indice_jellyfin", side_effect=lambda **_: streaming._indice), \
             patch.object(streaming, "_cerca_id_percorso", return_value="nuovo") as cerca:
            self.assertEqual(streaming._rinnova_id_percorso(percorso, "vecchio", "token"), "nuovo")
            self.assertEqual(streaming._indice["percorsi"], {chiave: "nuovo", "altro-file": "altro"})
            self.assertIsNone(streaming._indice["episodi"][ep])
            self.assertEqual(snapshot["percorsi"][chiave], "vecchio")
            self.assertEqual(streaming._rinnova_id_percorso(percorso, "vecchio", "token"), "nuovo")
            cerca.assert_called_once_with(percorso)

    def test_ricerca_percorso_usa_server_originario_e_rifiuta_ambiguita(self):
        from core import streaming
        percorso = r"C:\Media\S01E03.mkv"
        chiave = ("http://127.0.0.1:9", "profilo", b"token")
        altri = {"Id": "altro", "Path": r"C:\Media\altra\S01E03.mkv"}
        giusto = {"Id": "nuovo", "Path": percorso}
        with patch.object(streaming, "_identita_indice", return_value=(chiave, "token", "utente")), \
             patch.object(streaming, "_id_utente", return_value="utente"), \
             patch.object(streaming, "_richiesta", side_effect=[{"Items": [altri, giusto]},
                 {"Items": [giusto, dict(giusto, Id="copia")]}]) as richiesta:
            self.assertEqual(streaming._cerca_id_percorso(percorso), "nuovo")
            self.assertIsNone(streaming._cerca_id_percorso(percorso))
            self.assertTrue(all(c.kwargs["server"] == chiave[0] for c in richiesta.call_args_list))

    def test_indice_non_sceglie_un_id_arbitrario_per_lo_stesso_percorso(self):
        from core import streaming
        percorso = r"C:\Media\S01E03.mkv"
        contesto = ("http://127.0.0.1:9", "profilo", b"token")
        item = {"Id": "uno", "Type": "Episode", "Path": percorso,
                "SeriesName": "Serie", "ParentIndexNumber": 1, "IndexNumber": 3}
        with patch.object(streaming, "_indice", {"t": 0, "percorsi": {}, "episodi": {}, "film": []}), \
             patch.object(streaming, "_identita_indice", return_value=(contesto, "token", "utente")), \
             patch.object(streaming, "_id_utente", return_value="utente"), \
             patch.object(streaming, "_elementi", return_value=[item, dict(item, Id="due")]):
            self.assertIsNone(streaming._id_di({"percorso": percorso}))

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

    def test_info_cambia_audio_mantiene_posizione_e_proxy_sottotitoli(self):
        dati = type("D", (), {"percorso": lambda self, c: r"C:\\Media\\film.mp4"})()
        sorgente = {
            "Id": "MEDIA-ID-PRIVATO", "Name": "Film", "RunTimeTicks": 900000000,
            "SupportsDirectPlay": True, "DirectStreamUrl": "/Videos/ITEM-PRIVATO/stream",
            "MediaStreams": [
                {"Type": "Audio", "Index": 0, "Language": "eng", "Title": "English"},
                {"Type": "Audio", "Index": 2, "Language": "ita", "Title": "Italiano"},
                {"Type": "Subtitle", "Index": 3, "Language": "ita", "Title": "Italiano", "Codec": "srt", "IsTextSubtitleStream": True},
                {"Type": "Subtitle", "Index": 4, "Language": "ita", "Title": "PGS", "Codec": "pgs", "IsTextSubtitleStream": False},
            ],
        }
        chiamate = []
        def jellyfin(method, url, token, body=None, device=None):
            chiamate.append((method, body, url))
            if method == "GET":
                return {"Name": "Film", "RunTimeTicks": 900000000, "UserData": {}}
            return {"MediaSources": [sorgente], "PlaySessionId": "PLAY-PRIVATO"}
        with patch("core.player.streaming.token_attivo", return_value="TOKEN-PRIVATO"):
            with patch("core.player.streaming._id_utente", return_value="UTENTE-PRIVATO"):
                with patch("core.player.streaming._id_di", return_value="ITEM-PRIVATO"):
                    with patch.object(self.p, "_json", side_effect=jellyfin):
                        info = self.p.info(dati, "film-locale", "film", audio="0", posizione="123.5")
        post = [c for c in chiamate if c[0] == "POST"]
        self.assertEqual(len(post), 2)
        self.assertEqual(post[-1][1]["AudioStreamIndex"], 0)
        self.assertFalse(post[-1][1]["EnableDirectPlay"])
        self.assertEqual(post[-1][1]["StartTimeTicks"], 1235000000)
        self.assertEqual(info["audio_selezionato"], 0)
        self.assertEqual(info["posizione_secondi"], 123.5)
        testo = repr(info)
        for segreto in ("TOKEN-PRIVATO", "ITEM-PRIVATO", "MEDIA-ID-PRIVATO", "127.0.0.1:8096", "/Videos/"):
            self.assertNotIn(segreto, testo)
        sottotitoli = info["sottotitoli"]
        self.assertEqual(len(sottotitoli), 2)
        self.assertTrue(sottotitoli[0]["url"].startswith("/api/video/risorsa?sid="))
        self.assertTrue(sottotitoli[1]["non_disponibile"])
        sessione = self.p.sessions[info["sessione"]]
        self.assertTrue(any("/Subtitles/3/0/Stream.vtt" in u for u in sessione["resources"].values()))
        self.assertFalse(any("/Subtitles/4/" in u for u in sessione["resources"].values()))
        url_locale = sottotitoli[0]["url"]
        rid = urllib.parse.parse_qs(urllib.parse.urlsplit(url_locale).query)["r"][0]
        class RispostaVtt:
            status = 200
            headers = {"Content-Type": "text/vtt", "Content-Length": "14"}
        with patch("core.player.urllib.request.urlopen", return_value=RispostaVtt()):
            risposta_vtt = self.p.apri(info["sessione"], rid)
        self.assertEqual(risposta_vtt["headers"]["Content-Type"], "text/vtt")
        self.assertIsNotNone(risposta_vtt["response"])

    def test_info_rifiuta_indice_audio_non_presente(self):
        dati = type("D", (), {"percorso": lambda self, c: r"C:\\Media\\film.mp4"})()
        sorgente = {"Id": "media-id", "SupportsDirectPlay": True, "DirectStreamUrl": "/Videos/item-id/stream",
                    "MediaStreams": [{"Type": "Audio", "Index": 0}]}
        with patch("core.player.streaming.token_attivo", return_value="TOKEN"):
            with patch("core.player.streaming._id_utente", return_value="utente"):
                with patch("core.player.streaming._id_di", return_value="item-id"):
                    with patch.object(self.p, "_json", return_value={"MediaSources": [sorgente]}):
                        with self.assertRaises(ErrorePlayer) as errore:
                            self.p.info(dati, "film", "film", audio="99")
        self.assertEqual(errore.exception.codice, 400)

    def test_url_jellyfin_con_videos_minuscolo_accettato(self):
        # Jellyfin restituisce TranscodingUrl come «/videos/<id>/master.m3u8» (minuscolo): il player
        # reale dava «URL Jellyfin non valido» su ogni video da convertire (collaudo beta.2).
        with patch("core.player.streaming.INDIRIZZO", "http://127.0.0.1:8096"):
            GestorePlayer._validate("http://127.0.0.1:8096/videos/abc123def/master.m3u8?MediaSourceId=x", "abc123def")
            GestorePlayer._validate("http://127.0.0.1:8096/videos/abc123def/hls1/main/0.ts", "ABC123DEF")
            # stesso ID in formato GUID con i trattini (come lo scrive Jellyfin negli URL di streaming)
            guid_n = "5f6329d73faade5f86b8c8019bdbfa8c"
            guid_d = "5f6329d7-3faa-de5f-86b8-c8019bdbfa8c"
            GestorePlayer._validate(f"http://127.0.0.1:8096/videos/{guid_d}/master.m3u8?x=1", guid_n)
            GestorePlayer._validate(f"http://127.0.0.1:8096/Videos/{guid_n.upper()}/stream", guid_d)
            with self.assertRaises(ErrorePlayer):
                GestorePlayer._validate("http://127.0.0.1:8096/videos/0" + guid_n[1:] + "/master.m3u8", guid_n)
            with self.assertRaises(ErrorePlayer):
                GestorePlayer._validate("http://127.0.0.1:8096/videos/altro/master.m3u8", "abc123def")
            with self.assertRaises(ErrorePlayer):
                GestorePlayer._validate("http://127.0.0.1:8096/Items/abc123def/master.m3u8", "abc123def")
            with self.assertRaises(ErrorePlayer):
                GestorePlayer._validate("http://127.0.0.1:8096/videos/abc123def/../../System/Info", "abc123def")

    def test_segmenti_sigla_riassunto_coda_in_secondi_senza_id(self):
        def finto(metodo, url, token, body=None, device=None):
            self.assertIn("/MediaSegments/item-x?", url)
            return {"Items": [
                None, "voce non valida", {"Type": "Intro", "StartTicks": "errore", "EndTicks": 900000000},
                {"Id": "SEG-PRIVATO", "ItemId": "item-x", "Type": "Outro", "StartTicks": 24000000000, "EndTicks": 25500000000},
                {"Id": "SEG-PRIVATO", "Type": "Intro", "StartTicks": 600000000, "EndTicks": 1500000000},
                {"Type": "Recap", "StartTicks": 0, "EndTicks": 450000000},
                {"Type": "Intro", "StartTicks": 100, "EndTicks": 200},          # troppo corto: scartato
                {"Type": "Commercial", "StartTicks": 0, "EndTicks": 900000000},  # tipo sconosciuto: scartato
            ]}
        with patch.object(self.p, "_json", side_effect=finto):
            seg = self.p._segmenti("item-x", "TOKEN")
        self.assertEqual(seg, [{"tipo": "riassunto", "inizio": 0.0, "fine": 45.0},
                               {"tipo": "sigla", "inizio": 60.0, "fine": 150.0},
                               {"tipo": "coda", "inizio": 2400.0, "fine": 2550.0}])
        self.assertNotIn("SEG-PRIVATO", repr(seg))
        with patch.object(self.p, "_json", side_effect=ErrorePlayer("x", 404)):
            self.assertEqual(self.p._segmenti("item-x", "TOKEN"), [])
        for risposta in ({"Items": 17}, {"Items": {"Type": "Intro"}}, ["voce"]):
            with self.subTest(risposta=risposta), patch.object(self.p, "_json", return_value=risposta):
                self.assertEqual(self.p._segmenti("item-x", "TOKEN"), [])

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
        for segreto in ("TOKEN-SEGRETO", "JELLYFIN-ID-SEGRETO", r"C:\Media", "/Videos/", "127.0.0.1:8096"):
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


    def test_validate_rifiuta_traversal_codifiche_e_backslash(self):
        base = "http://127.0.0.1:8096"
        percorsi = (
            "/Videos/id/../../System/Configuration",
            "/Videos/id/folder/../stream",
            "/Videos/id/%2e%2e/%2e%2e/System/Configuration",
            "/Videos/id/%2F..%2FSystem/Configuration",
            "/Videos/id\\..\\System\\Configuration",
            "/Videos/id/%255c..%255cSystem",
        )
        with self.assertRaises(ErrorePlayer):
            self.p._validate(base + "/Videos/id/stream" + chr(10), "id")
        for percorso in percorsi:
            with self.subTest(percorso=percorso):
                with self.assertRaises(ErrorePlayer) as errore:
                    self.p._validate(base + percorso, "id")
                self.assertEqual(errore.exception.codice, 404)

    def test_risorsa_rifiuta_rid_sconosciuto_e_di_altra_sessione(self):
        sid_a, sid_b = "1" * 32, "2" * 32
        base = "http://127.0.0.1:8096/Videos/id/master.m3u8"
        comune = {"token": "T", "item": "id", "url": base, "base": base,
                  "mode": "diretta", "last": 1, "resources": {}}
        self.p.sessions[sid_a] = dict(comune, resources={"a" * 32: base})
        self.p.sessions[sid_b] = dict(comune, resources={"b" * 32: base})
        with patch("core.player.urllib.request.urlopen") as apertura:
            for sid, rid in ((sid_a, "c" * 32), (sid_a, "b" * 32), (sid_b, "a" * 32)):
                with self.subTest(sid=sid, rid=rid):
                    with self.assertRaises(ErrorePlayer) as errore:
                        self.p.apri(sid, rid)
                    self.assertEqual(errore.exception.codice, 404)
            apertura.assert_not_called()

    def test_nested_playlist_master_media_e_segmenti_solo_rid(self):
        sid = "3" * 32
        base = "http://127.0.0.1:8096/Videos/ITEM-PRIVATO/master.m3u8"
        self.p._registra_sessione(sid, {
            "token": "TOKEN-PRIVATO", "item": "ITEM-PRIVATO", "url": base,
            "base": base, "mode": "diretta", "last": 1, "resources": {},
            "access_suffix": "&t=chiave-locale",
        })
        master = self.p._rewrite(
            chr(10).join(('#EXTM3U', '#EXT-X-STREAM-INF:BANDWIDTH=1000', 'media/list.m3u8')) + chr(10),
            base, sid, "ITEM-PRIVATO",
        )
        self.assertNotIn("ITEM-PRIVATO", master)
        self.assertNotIn("127.0.0.1:8096", master)
        self.assertNotIn("/Videos/", master)
        self.assertNotIn("TOKEN-PRIVATO", master)
        self.assertIn("t=chiave-locale", master)
        rid_master = urllib.parse.parse_qs(
            urllib.parse.urlsplit(master.splitlines()[-1]).query
        )["r"][0]
        class Risposta:
            status = 200
            headers = {"Content-Type": "application/vnd.apple.mpegurl"}
            def read(self, n=-1):
                return b"#EXTM3U" + bytes((10,)) + b"seg/0001.ts?api_key=TOKEN-PRIVATO" + bytes((10,))
            def close(self):
                pass
        with patch("core.player.urllib.request.urlopen", return_value=Risposta()):
            media = self.p.apri(sid, rid_master)
        self.assertIn(b"/api/video/risorsa?sid=", media["body"])
        testo = media["body"].decode()
        self.assertNotIn("ITEM-PRIVATO", testo)
        self.assertNotIn("127.0.0.1:8096", testo)
        self.assertNotIn("TOKEN-PRIVATO", testo)
        self.assertNotIn("/Videos/", testo)
        rid_segmento = urllib.parse.parse_qs(
            urllib.parse.urlsplit(testo.splitlines()[-1]).query
        )["r"][0]
        self.assertIn(rid_segmento, self.p.sessions[sid]["resources"])

    def test_pip_sleep_state_tracks_ordered_ping_pause_and_close(self):
        with patch("core.player.threading.Thread"):
            self.p = GestorePlayer()
        sid = "4" * 32
        self.p.sessions[sid] = {"last": 100.0, "pos": 0}
        with patch("core.player.time.monotonic", return_value=100.0), \
             patch.object(self.p, "_riporta", return_value=True), \
             patch.object(self.p, "_in_sottofondo", side_effect=lambda fn, *args: fn(*args)):
            self.assertFalse(self.p.in_riproduzione())
            self.p._risveglio_cleanup.clear()
            self.p.ping(sid, 1, False, sequenza=1)
            self.assertTrue(self.p.in_riproduzione())
            self.assertTrue(self.p._risveglio_cleanup.is_set())
            self.p._risveglio_cleanup.clear()
            self.p.ping(sid, 2, True, sequenza=2)
            self.assertFalse(self.p.in_riproduzione())
            self.assertTrue(self.p.in_uso())  # existing short-pause policy
            self.assertTrue(self.p._risveglio_cleanup.is_set())
            self.p._risveglio_cleanup.clear()
            self.p.ping(sid, 1, False, sequenza=1)
            self.assertFalse(self.p.in_riproduzione())
            self.assertFalse(self.p._risveglio_cleanup.is_set())
            self.p.ping(sid, 3, False, sequenza=3)
            self.assertTrue(self.p.in_riproduzione())
            self.p._risveglio_cleanup.clear()
            self.p.chiudi(sid)
            self.assertFalse(self.p.in_riproduzione())
            self.assertTrue(self.p._risveglio_cleanup.is_set())

    def test_player_cleanup_holds_and_releases_sleep_on_its_own_thread(self):
        with patch("core.player.threading.Thread"):
            self.p = GestorePlayer()
        stati = iter([True, True, False, True])
        def aspetta(_):
            if richieste.call_count == 4:
                self.p.stop.set()
        with patch.object(self.p, "_scadi"), \
             patch.object(self.p, "in_riproduzione", side_effect=lambda: next(stati)) as richieste, \
             patch.object(self.p._risveglio_cleanup, "wait", side_effect=aspetta), \
             patch("core.player.streaming.impostazioni.carica", return_value={"sveglio_streaming": True}), \
             patch("core.player.streaming.tieni_sveglio") as sveglio:
            self.p._cleanup()
        self.assertEqual([x.args for x in sveglio.call_args_list],
                         [(True,), (False,), (True,), (False,)])

    def test_player_cleanup_respects_disabled_sleep_inhibition(self):
        with patch("core.player.threading.Thread"):
            self.p = GestorePlayer()
        with patch.object(self.p, "_scadi"), \
             patch.object(self.p, "in_riproduzione", return_value=True), \
             patch.object(self.p._risveglio_cleanup, "wait", side_effect=lambda _: self.p.stop.set()), \
             patch("core.player.streaming.impostazioni.carica", return_value={"sveglio_streaming": False}), \
             patch("core.player.streaming.tieni_sveglio") as sveglio:
            self.p._cleanup()
        sveglio.assert_not_called()

    def test_ping_rinnova_ttl_oltre_120_secondi(self):
        sid = "4" * 32
        base = "http://127.0.0.1:8096/Videos/id/stream"
        self.p.sessions[sid] = {
            "token": "T", "item": "id", "url": base, "base": base,
            "mode": "diretta", "last": 100.0, "resources": {},
        }
        with patch("core.player.time.monotonic", return_value=220.0):
            self.assertTrue(self.p.ping(sid))
        with patch.object(self.p, "_stop_encoding") as stop:
            rimossi = self.p._scadi(230.0)
        self.assertEqual(rimossi, 0)
        stop.assert_not_called()
        self.assertIn(sid, self.p.sessions)

    def test_quarta_sessione_non_interrompe_le_tre_riproduzioni_attive(self):
        def sessione(indice, ultimo):
            return {"token": "T", "item": "id", "url": "http://127.0.0.1:8096/Videos/id/stream",
                    "base": "http://127.0.0.1:8096/Videos/id/stream", "mode": "conversione",
                    "device": "dev-" + str(indice), "play": "play-" + str(indice),
                    "last": ultimo, "resources": {}}
        with patch("core.player.time.monotonic", return_value=200.0), \
                patch.object(self.p, "_stop_encoding") as stop, patch.object(self.p, "_termina") as termina:
            for i in range(1, 4):
                self.p._registra_sessione(str(i)*32, sessione(i, 190.0 + i))
            with self.assertRaises(ErrorePlayer) as errore:
                self.p._registra_sessione("4"*32, sessione(4, 200.0))
            self.assertEqual(errore.exception.codice, 503)
            self.assertEqual(list(self.p.sessions), ["1"*32, "2"*32, "3"*32])
            termina.assert_not_called()
            stop.assert_called_once()
            self.assertEqual(stop.call_args.args[0]["device"], "dev-4")

    def test_sessione_scaduta_lascia_spazio_alla_nuova_senza_chiudere_le_altre(self):
        with patch("core.player.time.monotonic", return_value=200.0), \
                patch.object(self.p, "_stop_encoding") as stop, patch.object(self.p, "_termina") as termina:
            for i, ultimo in ((1, 50.0), (2, 195.0), (3, 199.0)):
                self.p._registra_sessione(str(i)*32, {"last": ultimo, "device": str(i)})
            self.p._registra_sessione("4"*32, {"last": 200.0, "device": "4"})
            self.assertEqual(list(self.p.sessions), ["2"*32, "3"*32, "4"*32])
            termina.assert_called_once()
            self.assertEqual(termina.call_args.args[0]["device"], "1")
            stop.assert_not_called()

    def test_mappa_risorse_hls_massimo_5000_e_sfratto_fifo(self):
        sid = "5" * 32
        base = "http://127.0.0.1:8096/Videos/id/master.m3u8"
        risorse = collections.OrderedDict(
            (f"{indice:032x}", f"http://127.0.0.1:8096/Videos/id/segment/{indice}.ts")
            for indice in range(5000)
        )
        self.p._registra_sessione(sid, {
            "token": "T", "item": "id", "url": base, "base": base,
            "mode": "diretta", "last": 1, "resources": risorse,
        })
        url = self.p._registra_risorsa(sid, "http://127.0.0.1:8096/Videos/id/nuovo.ts", "id")
        aggiornate = self.p.sessions[sid]["resources"]
        self.assertEqual(len(aggiornate), 5000)
        self.assertNotIn("00000000000000000000000000000000", aggiornate)
        self.assertIn("r=", url)

    def test_stop_encoding_tollera_sessione_senza_device(self):
        with patch("core.player.urllib.request.urlopen") as apertura:
            GestorePlayer._stop_encoding({
                "mode": "conversione", "token": "T", "play": "play-1",
            })
        apertura.assert_not_called()

    def test_creazione_gestore_player_serializzata(self):
        from core.ui_web import Server
        server = Server.__new__(Server)
        server._player_lock = threading.RLock()
        server._player = None
        creati = []
        class PlayerFinto:
            def __init__(self, alla_fine=None, al_punto=None):
                time.sleep(0.02)  # rende osservabile la finestra read-then-create se manca il lock
                creati.append(self)
        risultati = []
        with patch("core.player.GestorePlayer", PlayerFinto):
            thread = [threading.Thread(target=lambda: risultati.append(server._gestore_player()))
                      for _ in range(8)]
            for t in thread:
                t.start()
            for t in thread:
                t.join(timeout=2)
        self.assertEqual(len(creati), 1)
        self.assertEqual(len(risultati), 8)
        self.assertTrue(all(x is creati[0] for x in risultati))

    def test_handler_locale_usa_t_nelle_url_restituite(self):
        from core.ui_web import Server
        class PlayerFinto:
            def info(self, *args, audio=None, posizione=None, access_suffix="", larghezza=None, dispositivo=None):
                self.audio = audio
                self.posizione = posizione
                return {"sessione": "a" * 32,
                        "flusso": "/api/video/flusso?sid=" + "a" * 32 + access_suffix}
            def apri(self, sid, resource=None, range_header=None):
                return {"status": 200, "headers": {"Content-Type": "video/mp4"},
                        "body": b"vid", "response": None}
            def chiudi_tutte(self):
                pass
        server = Server.__new__(Server)
        server.chiave = "chiave-locale"
        server.app = server.dati = server.pagine = object()
        server.dati = SimpleNamespace(copertina=lambda tipo, ident: f"/img?u={tipo}-{ident}")
        server.motore_mycinema = lambda: False
        server.httpd = server.httpd_tel = server._thread_server = None
        server.porta = server.finestra = None
        server._player = PlayerFinto()
        with patch("core.ui_web.impostazioni.carica", return_value={}):
            server.avvia()
        try:
            root = f"http://127.0.0.1:{server.porta}"
            with self.assertRaises(HTTPError) as negato:
                urlopen(root + "/api/video/info?id=x&tipo=film", timeout=5)
            self.assertEqual(negato.exception.code, 403)
            with urlopen(
                root + "/api/video/info?id=x&tipo=film&audio=2&posizione=17.25&t=chiave-locale", timeout=5
            ) as risposta:
                info = json.loads(risposta.read().decode())
            self.assertEqual(info["copertina"], "/img?u=film-x")
            self.assertEqual(server._player.audio, "2")
            self.assertEqual(server._player.posizione, "17.25")
            self.assertIn("t=chiave-locale", info["flusso"])
            with urlopen(root + info["flusso"], timeout=5) as flusso:
                self.assertEqual(flusso.read(), b"vid")
        finally:
            server.chiudi()

    def test_handler_rifiuta_u_e_accetta_solo_rid(self):
        from core.ui_web import Server
        class PlayerFinto:
            def apri(self, *args, **kwargs):
                raise AssertionError("apri non deve ricevere URL dal browser")
            def chiudi_tutte(self):
                pass
        server = Server.__new__(Server)
        server.chiave = "chiave-locale"
        server.app = server.dati = server.pagine = object()
        server.httpd = server.httpd_tel = server._thread_server = None
        server.porta = server.finestra = None
        server._player = PlayerFinto()
        with patch("core.ui_web.impostazioni.carica", return_value={}):
            server.avvia()
        try:
            url = (
                f"http://127.0.0.1:{server.porta}/api/video/risorsa"
                f"?sid={'a' * 32}&u=http%3A%2F%2F127.0.0.1%3A8096%2FSystem%2FConfiguration"
                "&t=chiave-locale"
            )
            with self.assertRaises(HTTPError) as errore:
                urlopen(url, timeout=5)
            self.assertEqual(errore.exception.code, 400)
        finally:
            server.chiudi()

    def test_chiudi_via_post(self):
        from urllib.request import Request
        from core.ui_web import Server
        ricevuti = []
        class PlayerFinto:
            def ping(self, sid, pos=None, pausa=False, sequenza=None):
                ricevuti.append(("ping", pos, pausa, sequenza))
                return sid == "a" * 32
            def chiudi(self, sid, pos=None, sequenza=None):
                ricevuti.append(("chiudi", pos, sequenza))
                return sid == "a" * 32
            def chiudi_coda(self, sid, pos=None, sequenza=None):
                ricevuti.append(("attendi", pos, sequenza))
                return sid == "a" * 32
            def chiudi_tutte(self):
                pass
        server = Server.__new__(Server)
        server.chiave = "chiave-locale"
        server.app = server.dati = server.pagine = object()
        server.httpd = server.httpd_tel = server._thread_server = None
        server.porta = server.finestra = None
        server._player = PlayerFinto()
        with patch("core.ui_web.impostazioni.carica", return_value={}):
            server.avvia()
        try:
            ping_url = f"http://127.0.0.1:{server.porta}/api/video/ping?sid={'a' * 32}&pos=125.5&pausa=1&seq=1&t=chiave-locale"
            richiesta_ping = Request(ping_url, data=b"", method="POST")
            with urlopen(richiesta_ping, timeout=5) as risposta:
                self.assertEqual(json.loads(risposta.read().decode()), {"ok": True})
            url = f"http://127.0.0.1:{server.porta}/api/video/chiudi?sid={'a' * 32}&pos=130&seq=2&t=chiave-locale"
            richiesta = Request(url, data=b"", method="POST")
            with urlopen(richiesta, timeout=5) as risposta:
                self.assertEqual(json.loads(risposta.read().decode()), {"ok": True})
            with urlopen(Request(url + "&attendi=1", data=b"", method="POST"), timeout=5) as risposta:
                self.assertEqual(json.load(risposta), {"ok": True, "terminata": True})
            self.assertEqual(ricevuti, [("ping", "125.5", True, "1"), ("chiudi", "130", "2"), ("attendi", "130", "2")])
        finally:
            server.chiudi()


    def test_avanzamento_riportato_a_jellyfin(self):
        sid = "c" * 32
        self.p.sessions[sid] = {"token": "T", "item": "item-x", "url": "u", "base": "u", "device": "MyCinema-x",
                                "mode": "conversione", "play": "ps", "media_source_id": "m", "audio": 2,
                                "avviata": False, "pos": None, "last": time.monotonic()}
        eventi = []
        with patch.object(GestorePlayer, "_riporta", side_effect=lambda s, e, pausa=False: eventi.append((e, s.get("pos"), pausa))), \
             patch.object(self.p, "_in_sottofondo", side_effect=lambda fn, *a: fn(*a)), \
             patch.object(GestorePlayer, "_stop_encoding") as stop:
            self.p.ping(sid)                       # senza posizione: niente a Jellyfin
            self.assertEqual(eventi, [])
            self.p.ping(sid, "notanumber")         # posizione non valida: ignorata
            self.p.ping(sid, "-5")
            self.assertEqual(eventi, [])
            self.p.ping(sid, "61.5")               # primo: inizio + avanzamento
            self.p.ping(sid, "90", True)           # pausa
            self.assertTrue(self.p.chiudi(sid, "100"))
        self.assertEqual(eventi, [("inizio", 61.5, False), ("progresso", 61.5, False), ("progresso", 90.0, True),
                                  ("fine", 100.0, False)])
        stop.assert_called_once()

    def test_progressi_serializzati_con_ritardo_seek_e_retry_finale(self):
        sid = "c" * 32
        self.p.sessions[sid] = {"token": "test", "item": "episodio", "mode": "diretta", "last": time.monotonic()}
        lavori, eventi = [], []
        ritenta = False

        def invia(s, evento, pausa=False):
            nonlocal ritenta
            eventi.append((evento, s["pos"], pausa))
            if evento == "inizio":
                # Mentre è in volo l’inizio arrivano un seek indietro e la chiusura.
                self.p.ping(sid, "26")
                self.p.ping(sid, "12", True)
                self.assertTrue(self.p.chiudi(sid, "13"))
            if evento == "fine" and not ritenta:
                ritenta = True
                return False
            return True

        with (patch.object(self.p, "_in_sottofondo", side_effect=lambda f, *a: lavori.append((f, a))),
              patch.object(GestorePlayer, "_riporta", side_effect=invia),
              patch.object(GestorePlayer, "_stop_encoding") as stop):
            self.p.ping(sid, "30")
            self.assertEqual(len(lavori), 1)
            f, argomenti = lavori[0]
            f(*argomenti)
        self.assertEqual(len(lavori), 1)
        self.assertEqual(eventi, [("inizio", 30.0, False), ("progresso", 12.0, True),
                                  ("fine", 13.0, False), ("fine", 13.0, False)])
        self.assertFalse(self.p._invii)
        stop.assert_called_once()

    def test_sequenze_http_fuori_ordine_non_annullano_seek_e_chiusura(self):
        sid = "c" * 32
        self.p.sessions[sid] = {"token": "test", "item": "episodio", "mode": "diretta", "last": time.monotonic()}
        eventi = []
        with patch.object(GestorePlayer, "_riporta", side_effect=lambda s, e, pausa=False: eventi.append((e, s["pos"])) or True), \
             patch.object(self.p, "_in_sottofondo", side_effect=lambda f, *a: f(*a)), \
             patch.object(GestorePlayer, "_stop_encoding"):
            self.p.ping(sid, "100", sequenza="1")
            self.p.ping(sid, "30", sequenza="3")
            self.p.ping(sid, "125", sequenza="2")
            self.p.ping(sid, "140", sequenza="3")
            self.p.ping(sid, "150")
            self.assertTrue(self.p.ping(sid))  # heartbeat precedente ancora valido
            with self.assertRaises(ErrorePlayer) as errore:
                self.p.ping(sid, "90", sequenza="-1")
            self.assertEqual(errore.exception.codice, 400)
            self.assertTrue(self.p.chiudi(sid, "125", sequenza="2"))
        self.assertEqual(eventi, [("inizio", 100.0), ("progresso", 100.0), ("progresso", 30.0), ("fine", 30.0)])

    def test_chiudi_coda_ripetibile_dopo_rimozione_e_timeout(self):
        sid = "c" * 32
        self.p.sessions[sid] = {"token": "test", "item": "episodio", "mode": "diretta", "last": time.monotonic()}
        lavori, eventi = [], []
        with patch.object(self.p, "_in_sottofondo", side_effect=lambda f, *a: lavori.append((f, a))), \
             patch.object(GestorePlayer, "_riporta", side_effect=lambda s, e, pausa=False: eventi.append((e, s["pos"])) or True), \
             patch.object(GestorePlayer, "_stop_encoding"):
            self.p.ping(sid, "30", sequenza=1)
            self.p.chiudi(sid, "31", sequenza=2)
            fine = self.p._chiusure[sid]
            with patch.object(fine, "wait", return_value=False):
                self.assertFalse(self.p.chiudi_coda(sid, "31", sequenza=2))
            self.assertNotIn(sid, self.p.sessions)
            self.assertEqual(len(lavori), 1)
            f, argomenti = lavori[0]
            with patch.object(fine, "wait", side_effect=lambda _: f(*argomenti) or True):
                self.assertTrue(self.p.chiudi_coda(sid, "31", sequenza=2))
            self.assertTrue(self.p.chiudi_coda(sid, "31", sequenza=2))
            self.assertTrue(self.p.chiudi_coda("d" * 32))  # nessun invio pendente, non una conferma di visione
            self.assertFalse(self.p.chiudi("d" * 32))
        self.assertNotIn(sid, self.p._chiusure)
        self.assertEqual(eventi, [("inizio", 30.0), ("progresso", 30.0), ("fine", 31.0)])

    def test_fine_attende_un_worker_di_sessione_gia_rimossa(self):
        sid = "c" * 32
        self.p.sessions[sid] = {"token": "test", "item": "episodio", "mode": "diretta", "last": time.monotonic()}
        lavori = []
        with (patch.object(self.p, "_in_sottofondo", side_effect=lambda f, *a: lavori.append((f, a))),
              patch.object(GestorePlayer, "_riporta", return_value=True) as riporta,
              patch.object(GestorePlayer, "_stop_encoding")):
            self.p.ping(sid, "30")
            self.p.chiudi(sid, "31")
            fine = next(iter(self.p._invii.values()))[1]
            f, argomenti = lavori[0]
            with patch.object(fine, "wait", side_effect=lambda _: f(*argomenti) or True) as attesa:
                self.p.chiudi_tutte()
            attesa.assert_called_once()
            self.assertEqual(riporta.call_args.args[1], "fine")
            self.assertEqual(riporta.call_args.args[0]["pos"], 31)
        self.assertFalse(self.p._invii)

    def test_chiusura_impedisce_la_creazione_di_nuove_sessioni(self):
        from core.ui_web import Server

        self.p.chiudi_tutte()
        with patch.object(GestorePlayer, "_stop_encoding") as stop, self.assertRaises(ErrorePlayer) as errore:
            self.p._registra_sessione("a" * 32, {"mode": "conversione"})
        self.assertEqual(errore.exception.codice, 503)
        self.assertFalse(self.p.sessions)
        stop.assert_called_once()

        server = Server.__new__(Server)
        server._player = self.p
        server._player_lock = threading.RLock()
        server.httpd = None
        server.ferma_telefono = lambda: None
        self.assertTrue(server.chiudi())
        with self.assertRaises(ErrorePlayer) as errore:
            server._gestore_player()
        self.assertEqual(errore.exception.codice, 503)

    def test_riporta_manda_il_corpo_giusto_senza_errori(self):
        sessione = {"token": "T", "item": "item-x", "device": "MyCinema-x", "mode": "diretta", "play": "",
                    "media_source_id": "m", "audio": None, "pos": 12.5}
        mandati = []
        class Risposta:
            def __enter__(self): return self
            def __exit__(self, *a): return False
        def finta(req, timeout=6):
            mandati.append((req.full_url, json.loads(req.data.decode()), dict(req.headers)))
            return Risposta()
        with patch("core.player.urllib.request.urlopen", side_effect=finta):
            self.assertTrue(GestorePlayer._riporta(sessione, "progresso", True))
        url, corpo, intest = mandati[0]
        self.assertTrue(url.endswith("/Sessions/Playing/Progress"))
        self.assertEqual(corpo, {"ItemId": "item-x", "CanSeek": True, "IsPaused": True, "PlayMethod": "DirectPlay",
                                 "MediaSourceId": "m", "PositionTicks": 125000000, "EventName": "Pause"})
        self.assertIn("MyCinema-x", intest.get("Authorization", ""))
        with patch("core.player.urllib.request.urlopen", side_effect=OSError("giù")):
            self.assertFalse(GestorePlayer._riporta(sessione, "fine"))   # Jellyfin spento: nessuna eccezione

    def test_rid_sconosciuto_non_diventa_mai_url(self):
        sid = "6" * 32
        self.p.sessions[sid] = {
            "token": "T", "item": "id",
            "url": "http://127.0.0.1:8096/Videos/id/master.m3u8",
            "mode": "diretta", "last": 1, "resources": {},
        }
        with patch.object(self.p, "_validate") as valida:
            with patch("core.player.urllib.request.urlopen") as apertura:
                with self.assertRaises(ErrorePlayer):
                    self.p.apri(sid, "RID-SCONOSCIUTO")
                valida.assert_not_called()
                apertura.assert_not_called()

    def test_registra_risorsa_riusa_rid_per_url_gia_visto(self):
        sid = "7" * 32
        base = "http://127.0.0.1:8096/Videos/id/master.m3u8"
        self.p._registra_sessione(sid, {
            "token": "T", "item": "id", "url": base, "base": base,
            "mode": "diretta", "last": 1, "resources": collections.OrderedDict(),
        })
        prima = self.p._registra_risorsa(sid, base, "id")
        seconda = self.p._registra_risorsa(sid, base, "id")
        self.assertEqual(prima, seconda)
        self.assertEqual(len(self.p.sessions[sid]["resources"]), 1)

    def test_playlist_m3u8_con_query_viene_riscritta(self):
        sid = "8" * 32
        url = "http://127.0.0.1:8096/Videos/id/master.m3u8?session=abc"
        self.p._registra_sessione(sid, {
            "token": "T", "item": "id", "url": url, "base": url,
            "mode": "diretta", "last": 1, "resources": collections.OrderedDict(),
        })
        class Risposta:
            status = 200
            headers = {"Content-Type": "video/mp4"}
            def read(self, n=-1): return b"#EXTM3U\nsegment.ts\n"
            def close(self): pass
        with patch("core.player.urllib.request.urlopen", return_value=Risposta()):
            risultato = self.p.apri(sid)
        self.assertEqual(risultato["headers"]["Content-Type"], "application/vnd.apple.mpegurl")
        self.assertIn(b"/api/video/risorsa?sid=", risultato["body"])

    def test_statico_vendor_hls_servito_con_mime_javascript(self):
        from core.ui_web import Server
        server = Server.__new__(Server)
        server.chiave = "chiave-test"
        server.app = server.dati = server.pagine = object()
        server.httpd = server.httpd_tel = server._thread_server = None
        server._thread_server = None
        server.porta = server.finestra = None
        server._player = None
        with patch("core.ui_web.impostazioni.carica", return_value={}):
            server.avvia()
        try:
            with urlopen(f"http://127.0.0.1:{server.porta}/vendor/hls.min.js", timeout=5) as risposta:
                self.assertIn(risposta.headers.get_content_type(), ("application/javascript", "text/javascript"))
                self.assertGreater(int(risposta.headers.get("Content-Length") or 0), 1000)
        finally:
            server.chiudi()


    def test_dati_serie_include_stagione_zero(self):
        from core.ui_web import Dati
        from core import media, visti
        dati = Dati.__new__(Dati)
        serie = {
            "nome": "Serie test",
            "info": {},
            "locale": {0: {1: r"C:\Media\Speciale.mkv"}, 1: {1: r"C:\Media\Episodio.mkv"}},
        }
        dati._trova_serie = lambda ident: serie
        dati._serie_breve = lambda valore: {}
        dati.arc = lambda: SimpleNamespace(analisi=[serie], attivita=None)
        with patch("core.media.scheda_serie", return_value={}):
            with patch("core.media._carica_cache", return_value={}):
                with patch("core.media._data", return_value=None):
                    with patch("core.visti.carica", return_value={}):
                        with patch("core.visti.episodi_visti", return_value=set()):
                            risultato = dati.serie("serie-test")
        self.assertEqual([x["n"] for x in risultato["stagioni"]], [1, 0])
        self.assertTrue(risultato["stagioni"][1]["episodi"][0]["hai"])
        self.assertEqual(
            (risultato["prossimo_da_vedere"]["st"], risultato["prossimo_da_vedere"]["ep"]),
            (1, 1),
        )

    def test_speciali_mai_proposti_come_prossimo_episodio(self):
        # S01E01 già visto, S00E01 non visto: «Continua» non deve proporre lo speciale.
        from core.ui_web import Dati
        dati = Dati.__new__(Dati)
        serie = {
            "nome": "Serie test",
            "info": {},
            "locale": {0: {1: r"C:\Media\Speciale.mkv"}, 1: {1: r"C:\Media\Episodio.mkv"}},
        }
        dati._trova_serie = lambda ident: serie
        dati._serie_breve = lambda valore: {}
        dati.arc = lambda: SimpleNamespace(analisi=[serie], attivita=None)
        with patch("core.media.scheda_serie", return_value={}):
            with patch("core.media._carica_cache", return_value={}):
                with patch("core.media._data", return_value=None):
                    with patch("core.visti.carica", return_value={}):
                        with patch("core.visti.episodi_visti", return_value={(1, 1)}):
                            risultato = dati.serie("serie-test")
        self.assertIsNone(risultato["prossimo_da_vedere"])

    def test_continua_riprende_l_episodio_a_meta_anche_se_segnato_visto(self):
        # E13 segnato visto in MyCinema ma lasciato a metà sul telefono: «Continua» è E13, non E14.
        from core.ui_web import Dati
        dati = Dati.__new__(Dati)
        serie = {"nome": "Death Note", "info": {},
                 "locale": {1: {n: rf"C:\Media\E{n}.mkv" for n in range(1, 16)}}}
        dati._trova_serie = lambda ident: serie
        dati._serie_breve = lambda valore: {}
        arc = SimpleNamespace(analisi=[serie], attivita={"continua": [
            {"tipo": "episodio", "serie": "Death Note", "stagione": 1, "episodio": 13, "percentuale": 48}]})
        dati.arc = lambda: arc
        with patch("core.media.scheda_serie", return_value={}), patch("core.media._carica_cache", return_value={}), \
                patch("core.media._data", return_value=None), patch("core.visti.carica", return_value={}), \
                patch("core.visti.episodi_visti", return_value={(1, n) for n in range(1, 14)}), \
                patch("core.visti.nome_serie", side_effect=lambda v: v["serie"]):
            risultato = dati.serie("death-note")
        p = risultato["prossimo_da_vedere"]
        self.assertEqual((p["st"], p["ep"]), (1, 13))
        self.assertTrue(p["a_meta"])
        e13 = next(e for e in risultato["stagioni"][0]["episodi"] if e["n"] == 13)
        self.assertEqual(e13["pct"], 48)
        self.assertNotIn("pct", next(e for e in risultato["stagioni"][0]["episodi"] if e["n"] == 14))



class ProveFineVisione(unittest.TestCase):
    """Dopo la visione «Continua a guardare» va riletto anche se il telefono non chiude il player."""

    def _sessione(self, p, sid):
        p._registra_sessione(sid, {"token": "T", "item": "id", "url": "u", "base": "u", "mode": "diretta",
                                   "last": time.monotonic(), "resources": {}, "avviata": True, "pos": 120.0})

    def test_chiusura_e_scadenza_avvisano_alla_fine(self):
        chiamate = []
        p = GestorePlayer(alla_fine=lambda: chiamate.append(1))
        try:
            with patch.object(GestorePlayer, "_riporta", return_value=True), \
                    patch.object(GestorePlayer, "_stop_encoding"):
                self._sessione(p, "a" * 32)
                p._termina(p.sessions.pop("a" * 32), in_sottofondo=False)
                self.assertEqual(chiamate, [1])
                self._sessione(p, "b" * 32)   # app lasciata: nessuna chiusura, la sessione scade
                with patch.object(p, "_termina", wraps=lambda s, in_sottofondo=True, sid=None: p.__class__._termina(p, s, False, sid=sid)):
                    p._scadi(time.monotonic() + p.TTL_SESSIONE + 5)
                self.assertEqual(chiamate, [1, 1])
        finally:
            p.chiudi_tutte()

    def test_chiusura_attende_worker_senza_trattenere_lock(self):
        entrato, libera, finito = threading.Event(), threading.Event(), threading.Event()
        risultati = []
        p = GestorePlayer(alla_fine=finito.set)
        sid = "a" * 32
        self._sessione(p, sid)

        def riporta(*args):
            entrato.set()
            return libera.wait(3)

        def chiudi():
            risultati.append(p.chiudi(sid, 130, attendi=True))

        t = threading.Thread(target=chiudi, daemon=True)
        try:
            with patch.object(p, "_riporta", side_effect=riporta), patch.object(p, "_stop_encoding"):
                t.start()
                self.assertTrue(entrato.wait(2))
                self.assertTrue(t.is_alive())
                self.assertFalse(finito.is_set())
                libera.set()
                t.join(3)
                self.assertFalse(t.is_alive())
                self.assertEqual(risultati, [True])
                self.assertTrue(finito.is_set())
        finally:
            libera.set()
            if t.ident is not None:
                t.join(3)
            p.chiudi_tutte()

    def test_chiusura_attesa_non_confonde_fallimento_con_successo(self):
        for esiti, atteso in [([False, False], False), ([False, True], True)]:
            with self.subTest(esiti=esiti):
                p = GestorePlayer()
                sid = "a" * 32
                self._sessione(p, sid)
                try:
                    with patch.object(p, "_riporta", side_effect=esiti) as invio, patch.object(p, "_stop_encoding"):
                        self.assertIs(p.chiudi(sid, 130, attendi=True), atteso)
                        self.assertEqual(invio.call_count, 2)
                finally:
                    p.chiudi_tutte()

    def test_chiusura_prima_del_primo_fotogramma_non_registra_visione(self):
        p = GestorePlayer()
        try:
            sid = "d" * 32
            p._registra_sessione(sid, {"token": "T", "item": "episodio", "mode": "diretta",
                                       "last": time.monotonic(), "resources": {}, "avviata": False,
                                       "pos": None})
            with patch.object(p, "_in_sottofondo", side_effect=lambda f, *a: f(*a)), \
                    patch.object(GestorePlayer, "_riporta") as riporta, \
                    patch.object(GestorePlayer, "_stop_encoding") as stop:
                p.ping(sid)
                self.assertTrue(p.chiudi(sid))
                riporta.assert_not_called()
                stop.assert_called_once()
        finally:
            p.chiudi_tutte()

    def test_visione_mai_iniziata_non_rilegge(self):
        chiamate = []
        p = GestorePlayer(alla_fine=lambda: chiamate.append(1))
        try:
            with patch.object(GestorePlayer, "_stop_encoding"):
                p._termina({"avviata": False}, in_sottofondo=False)
            self.assertEqual(chiamate, [])
        finally:
            p.chiudi_tutte()


class ProveRiletturaDuranteVisione(unittest.TestCase):
    def test_post_attende_stopped_e_rilettura_confermata(self):
        from types import SimpleNamespace
        from urllib.request import Request
        from core.ui_web import Server

        server = Server(SimpleNamespace())
        server._player = GestorePlayer()
        sid = "a" * 32
        sessione = {"profilo": "A", "utente": "uid", "token": "prova",
                    "server": "http://127.0.0.1:9", "item": "episodio",
                    "last": time.monotonic(), "avviata": True, "pos": 120.0}
        server._player._registra_sessione(sid, sessione)
        ordine = []
        entrata, libera, risposto = threading.Event(), threading.Event(), threading.Event()
        risposte = []

        def invia(_sessione, evento, _pausa):
            ordine.append(evento)
            return True

        def rileggi(copia, _scadenza):
            ordine.append(copia["profilo"])
            entrata.set()
            return libera.wait(3)

        def post(url):
            with urlopen(Request(url, data=b"", method="POST"), timeout=5) as r:
                risposte.append(json.load(r))
            risposto.set()

        with patch("core.ui_web.impostazioni.carica", return_value={}):
            server.avvia()
        url = f"http://127.0.0.1:{server.porta}/api/video/chiudi?sid={sid}&pos=130&conferma=1&t={server.chiave}"
        t = threading.Thread(target=post, args=(url,), daemon=True)
        try:
            with patch.object(server._player, "_riporta", side_effect=invia), \
                    patch.object(server, "rileggi_dopo_chiusura", side_effect=rileggi):
                t.start()
                self.assertTrue(entrata.wait(2))
                self.assertFalse(risposto.is_set())
                libera.set()
                t.join(3)
            self.assertEqual(ordine, ["fine", "A"])
            self.assertEqual(risposte, [{"ok": True, "aggiornata": True}])
        finally:
            libera.set()
            if t.ident:
                t.join(3)
            server.chiudi()

    def test_stopped_fallito_non_innesca_rilettura_confermata(self):
        p = GestorePlayer()
        sid = "b" * 32
        p._registra_sessione(sid, {"token": "prova", "item": "episodio",
                                   "last": time.monotonic(), "avviata": True, "pos": 120.0})
        try:
            with patch.object(p, "_riporta", return_value=False) as invia, patch.object(p, "_stop_encoding"), \
                    patch("core.ui_web.Server.rileggi_dopo_chiusura") as rileggi:
                self.assertFalse(p.chiudi(sid, 130, attendi=True, conferma=rileggi))
                rileggi.assert_not_called()
                self.assertEqual(invia.call_count, 2)
        finally:
            p.chiudi_tutte()

    def test_rilettura_scartata_se_cambia_profilo_durante_rete(self):
        from types import SimpleNamespace
        from core import streaming
        from core.ui_web import Server

        server = Server(SimpleNamespace())
        profilo = ["A"]
        sessione = {"profilo": "A", "utente": "uid", "token": "prova", "server": streaming.INDIRIZZO}
        attivita = {"visti": [], "continua": [], "prossimi": []}

        def leggi(*_, **__):
            profilo[0] = "B"  # Stesso token, profilo locale differente.
            return attivita

        with patch("core.profili.id_attivo", side_effect=lambda: profilo[0]), \
                patch("core.streaming.token_attivo", return_value="prova"), \
                patch("core.streaming.attivita_dopo_player", side_effect=leggi), \
                patch.object(server.dati, "arc") as archivio, patch("core.visti.unisci_jellyfin") as scrivi:
            self.assertFalse(server.rileggi_dopo_chiusura(sessione, time.monotonic() + 2))
        archivio.assert_not_called()
        scrivi.assert_not_called()

    def test_rilettura_confermata_applica_registro_e_riepiloghi_prima_di_rispondere(self):
        from types import SimpleNamespace
        from core import streaming
        from core.ui_web import Server

        archivio = SimpleNamespace(analisi=[], attivita=None)
        server = Server(SimpleNamespace(archivio_media=archivio))
        sessione = {"profilo": "A", "utente": "uid", "token": "prova", "server": streaming.INDIRIZZO}
        attivita = {"visti": [], "continua": [], "prossimi": []}
        with patch("core.profili.id_attivo", return_value="A"), \
                patch("core.streaming.token_attivo", return_value="prova"), \
                patch("core.streaming.attivita_dopo_player", return_value=attivita), \
                patch("core.visti.unisci_jellyfin") as scrivi, patch("core.media.applica_visti") as riepiloga:
            self.assertTrue(server.rileggi_dopo_chiusura(sessione, time.monotonic() + 2))
        scrivi.assert_called_once_with(attivita)
        riepiloga.assert_called_once_with(archivio.analisi)
        self.assertIs(archivio.attivita, attivita)

    def test_rilettura_fallita_o_scaduta_non_conferma(self):
        from types import SimpleNamespace
        from core import streaming
        from core.ui_web import Server

        server = Server(SimpleNamespace())
        sessione = {"profilo": "A", "utente": "uid", "token": "prova", "server": streaming.INDIRIZZO}
        with patch("core.profili.id_attivo", return_value="A"), \
                patch("core.streaming.token_attivo", return_value="prova"), \
                patch("core.streaming.attivita_dopo_player", return_value=None) as leggi, \
                patch.object(server.dati, "arc") as arc:
            self.assertFalse(server.rileggi_dopo_chiusura(sessione, time.monotonic() - 1))
            leggi.assert_not_called()
            self.assertFalse(server.rileggi_dopo_chiusura(sessione, time.monotonic() + 2))
            arc.assert_not_called()

    def test_rilettura_aggiorna_anche_riepiloghi_stagioni(self):
        from types import SimpleNamespace
        from core.ui_web import Server
        server = Server.__new__(Server)
        ordine = []
        analisi = [{"nome": "Serie di prova"}]
        archivio = SimpleNamespace(analisi=analisi, _leggi_jellyfin=lambda: ordine.append("lettura"))
        server.dati = SimpleNamespace(arc=lambda: archivio)
        server._rilettura_player_lock = threading.Lock()
        def applica(dati):
            self.assertIs(dati, analisi)
            ordine.append("riepiloghi")
        with patch("core.ui_web.time.sleep"), patch("core.media.applica_visti", side_effect=applica), \
                patch("core.ui_web.threading.Thread") as thread:
            thread.return_value.start.side_effect = lambda: thread.call_args.kwargs["target"]()
            server.rileggi_continua()
        self.assertEqual(ordine, ["lettura", "riepiloghi"])

    def test_a_video_aperto_rilegge_al_massimo_una_volta_al_minuto(self):
        from core.ui_web import Server
        server = Server.__new__(Server)
        chiamate = []
        server.rileggi_continua = lambda: chiamate.append(1)
        self.assertTrue(server.rileggi_continua_ogni(60))
        for _ in range(5):
            self.assertFalse(server.rileggi_continua_ogni(60))
        self.assertEqual(chiamate, [1])
        server._ultima_rilettura_continua -= 61
        self.assertTrue(server.rileggi_continua_ogni(60))
        self.assertEqual(chiamate, [1, 1])

if __name__ == "__main__":
    unittest.main()
