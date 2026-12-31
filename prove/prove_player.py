"""The sessions of the player: who is watching, where, and when the PC may rest."""
import json
import sys
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.player import ErrorePlayer, GestorePlayer  # noqa: E402


def sessione(ultimo=None, **altro):
    return dict({"lavoro": Mock(), "titolo": {"film": "x"}, "durata": 6000, "dal_pc": True, "contesto_profilo": ("principale", 0), "mode": "copia", "last": time.monotonic() if ultimo is None else ultimo, "in_visione": time.monotonic()}, **altro)


class ProvePlayer(unittest.TestCase):
    def setUp(self):
        self.profilo = self.enterContext(patch("core.profili.contesto_attivo", return_value=("principale", 0)))
        with patch("core.player.threading.Thread"):   # the clean-up thread stays still
            self.p = GestorePlayer(al_punto=lambda *a: self.punti.append(a[1:]))
        self.punti = []

    def tearDown(self):
        self.p.chiudi_tutte()

    def test_pip_sleep_state_tracks_ordered_ping_pause_and_close(self):
        sid = "4" * 32
        self.p.sessions[sid] = sessione(100.0, pos=0, in_visione=100.0)
        with patch("core.player.time.monotonic", return_value=100.0):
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
        stati = iter([True, True, False, True])
        def aspetta(_):
            if richieste.call_count == 4:
                self.p.stop.set()
        with patch.object(self.p, "_scadi"), \
             patch.object(self.p, "in_riproduzione", side_effect=lambda: next(stati)) as richieste, \
             patch.object(self.p._risveglio_cleanup, "wait", side_effect=aspetta), \
             patch("core.player.impostazioni.carica", return_value={"sveglio_streaming": True}), \
             patch("core.player.pc.tieni_sveglio") as sveglio:
            self.p._cleanup()
        self.assertEqual([x.args for x in sveglio.call_args_list],
                         [(True,), (False,), (True,), (False,)])

    def test_player_cleanup_respects_disabled_sleep_inhibition(self):
        with patch.object(self.p, "_scadi"), \
             patch.object(self.p, "in_riproduzione", return_value=True), \
             patch.object(self.p._risveglio_cleanup, "wait", side_effect=lambda _: self.p.stop.set()), \
             patch("core.player.impostazioni.carica", return_value={"sveglio_streaming": False}), \
             patch("core.player.pc.tieni_sveglio") as sveglio:
            self.p._cleanup()
        sveglio.assert_not_called()

    def test_ping_rinnova_ttl_oltre_120_secondi(self):
        sid = "4" * 32
        self.p.sessions[sid] = sessione(100.0)
        with patch("core.player.time.monotonic", return_value=220.0):
            self.assertTrue(self.p.ping(sid))
        self.assertEqual(self.p._scadi(230.0), 0)
        self.assertIn(sid, self.p.sessions)
        lavoro = self.p.sessions[sid]["lavoro"]
        self.assertEqual(self.p._scadi(500.0), 1)
        self.attendi(lambda: lavoro.chiudi.called)

    def attendi(self, pronto):
        fine = time.monotonic() + 5
        while not pronto() and time.monotonic() < fine:
            time.sleep(.01)
        self.assertTrue(pronto())

    def test_quarta_sessione_non_interrompe_le_tre_riproduzioni_attive(self):
        with patch("core.player.time.monotonic", return_value=200.0):
            for i in range(1, 4):
                self.p._registra_sessione(str(i) * 32, sessione(190.0 + i))
            with self.assertRaises(ErrorePlayer) as errore:
                self.p._registra_sessione("4" * 32, sessione(200.0))
        self.assertEqual(errore.exception.codice, 503)
        self.assertEqual(list(self.p.sessions), ["1" * 32, "2" * 32, "3" * 32])
        self.assertFalse(any(s["lavoro"].chiudi.called for s in self.p.sessions.values()))

    def test_un_dispositivo_caduto_non_resta_fuori(self):
        """An app that fell leaves its video open: the same device takes its own place back, nobody else's."""
        voci = [dict(sessione(150.0 + n), chi=chi) for n, chi in enumerate(("telefono", "tv", "telefono"))]
        with patch("core.player.time.monotonic", return_value=200.0):
            for i, s in enumerate(voci, 1):
                self.p._registra_sessione(str(i) * 32, s)
            self.p._registra_sessione("4" * 32, dict(sessione(200.0), chi="telefono"))
            self.assertEqual(list(self.p.sessions), ["2" * 32, "3" * 32, "4" * 32])
            with self.assertRaises(ErrorePlayer):
                self.p._registra_sessione("5" * 32, dict(sessione(200.0), chi="altro"))
            # On the PC more windows may be open: only one that has been silent for a while gives way.
            for s, last in zip(self.p.sessions.values(), (195.0, 199.0, 170.0)):
                s.update(chi="", last=last)
            self.p._registra_sessione("6" * 32, dict(sessione(200.0), chi=""))
            self.assertEqual(list(self.p.sessions), ["2" * 32, "3" * 32, "6" * 32])
            with self.assertRaises(ErrorePlayer):
                self.p._registra_sessione("7" * 32, dict(sessione(200.0), chi=""))
        self.attendi(lambda: voci[0]["lavoro"].chiudi.called)

    def test_sessione_scaduta_lascia_spazio_alla_nuova_senza_chiudere_le_altre(self):
        prima = sessione(50.0)
        with patch("core.player.time.monotonic", return_value=200.0):
            for i, s in ((1, prima), (2, sessione(195.0)), (3, sessione(199.0)), (4, sessione(200.0))):
                self.p._registra_sessione(str(i) * 32, s)
        self.assertEqual(list(self.p.sessions), ["2" * 32, "3" * 32, "4" * 32])
        self.attendi(lambda: prima["lavoro"].chiudi.called)

    def test_sequenze_http_fuori_ordine_non_annullano_seek_e_chiusura(self):
        sid = "c" * 32
        self.p.sessions[sid] = sessione()
        self.p.ping(sid, "100", sequenza="1")
        self.p.ping(sid, "30", sequenza="3")
        self.p.ping(sid, "125", sequenza="2")
        self.p.ping(sid, "140", sequenza="3")
        self.p.ping(sid, "150")
        self.assertTrue(self.p.ping(sid))   # an old heartbeat is still valid
        with self.assertRaises(ErrorePlayer) as errore:
            self.p.ping(sid, "90", sequenza="-1")
        self.assertEqual(errore.exception.codice, 400)
        self.assertTrue(self.p.chiudi(sid, "125", sequenza="2"))
        self.assertEqual(self.punti, [(100.0, 6000), (30.0, 6000), (30.0, 6000, True, True)])   # the end is noted once, where they really were

    def test_il_punto_e_gia_scritto_quando_la_chiusura_risponde(self):
        """The page asks for the Home right after closing: waiting for FFmpeg to stop must not delay it."""
        sid, lento = "d" * 32, threading.Event()
        s = sessione()
        s["lavoro"].chiudi.side_effect = lambda: lento.wait(5)
        self.p.sessions[sid] = s
        inizio = time.monotonic()
        self.assertTrue(self.p.chiudi(sid, "42", sequenza="1"))
        self.assertLess(time.monotonic() - inizio, 1)
        self.assertEqual(self.punti, [(42.0, 6000, True, False)])
        self.assertFalse(self.p.chiudi(sid, "50", sequenza="2"))   # already gone
        lento.set()
        self.attendi(lambda: s["lavoro"].chiudi.called)

    def test_dalle_app_la_fine_non_si_segna_due_volte(self):
        sid = "e" * 32
        self.p.sessions[sid] = sessione(dal_pc=False)
        self.p.ping(sid, "10", sequenza="1")
        self.p.chiudi(sid)
        self.assertEqual(self.punti, [(10.0, 6000, False, False, True)])   # fallback only; native app owns the finished mark

    def test_riprese_player_non_passano_ad_altro_profilo(self):
        for dal_pc in (True, False):
            with self.subTest(dal_pc=dal_pc):
                self.punti.clear()
                self.profilo.return_value = ("principale", 0)
                sid = "a" * 32
                self.p.sessions[sid] = sessione(dal_pc=dal_pc)
                self.p.ping(sid, 10, sequenza=1)
                self.assertEqual(len(self.punti), 1)
                self.profilo.return_value = ("altro", 1)
                self.p.ping(sid, 20, sequenza=2)
                self.assertEqual(len(self.punti), 1)
                # Returning to the original profile does not make an old session current.
                self.profilo.return_value = ("principale", 2)
                self.p.chiudi(sid, 30, sequenza=3)
                self.assertEqual(len(self.punti), 1)
                sid = "b" * 32
                self.p.sessions[sid] = sessione(dal_pc=dal_pc, contesto_profilo=("principale", 2))
                self.p.ping(sid, 40, sequenza=1)
                self.assertEqual(len(self.punti), 2)
                self.p.chiudi(sid)

    def test_sessione_inesistente_rifiutata(self):
        for sid in ("", "x", "a" * 32, "../" + "a" * 29, None):
            with self.assertRaises(ErrorePlayer):
                self.p.ping(sid)
            with self.assertRaises(ErrorePlayer):
                self.p.apri(sid)
        self.assertFalse(self.p.chiudi("a" * 32))

    def test_chiusura_impedisce_la_creazione_di_nuove_sessioni(self):
        from core.ui_web import Server
        aperta = sessione()
        self.p.sessions["b" * 32] = aperta
        self.p.chiudi_tutte()
        aperta["lavoro"].chiudi.assert_called_once_with()   # FFmpeg never outlives the program
        with self.assertRaises(ErrorePlayer) as errore:
            self.p._registra_sessione("a" * 32, sessione())
        self.assertEqual(errore.exception.codice, 503)
        self.assertFalse(self.p.sessions)
        server = Server.__new__(Server)
        server._player = self.p
        server._player_lock = threading.RLock()
        server.httpd = None
        server.ferma_telefono = lambda: None
        self.assertTrue(server.chiudi())
        with self.assertRaises(ErrorePlayer) as errore:
            server._gestore_player()
        self.assertEqual(errore.exception.codice, 503)

    def test_creazione_gestore_player_serializzata(self):
        from core.ui_web import Server
        server = Server.__new__(Server)
        server._player_lock = threading.RLock()
        server._player = None
        creati = []
        class PlayerFinto:
            def __init__(self, al_punto=None):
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

    def test_handler_segnala_attesa_lettura_solo_su_pezzo_pronto(self):
        import io
        from core import peso
        from core.ui_web import Server
        dati = b"fixture HLS segment"
        class LetturaLenta(io.BytesIO):
            def read(self, n=-1):
                if self.tell() == 0:
                    time.sleep(.35)
                return super().read(n)
        class PlayerFinto:
            pronto = True
            def apri(self, *args):
                h = {"Content-Type": "video/mp2t"}
                if self.pronto:
                    h["Content-Length"] = len(dati)
                return {"status": 200, "headers": h, "body": None, "response": LetturaLenta(dati)}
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
            url = f"http://127.0.0.1:{server.porta}/api/video/risorsa?sid={'a' * 32}&r=p0&t=chiave-locale"
            for pronto in (True, False):
                server._player.pronto = pronto
                with patch.object(peso, "_affanno", -1e9):
                    with urlopen(url, timeout=5) as r:
                        self.assertEqual(r.read(), dati)
                    self.assertEqual(peso.in_affanno(), pronto)
        finally:
            server.chiudi()

    def test_chiudi_via_post(self):
        from core.ui_web import Server
        ricevuti = []
        class PlayerFinto:
            def ping(self, sid, pos=None, pausa=False, sequenza=None):
                ricevuti.append(("ping", pos, pausa, sequenza))
                return sid == "a" * 32
            def chiudi(self, sid, pos=None, sequenza=None):
                ricevuti.append(("chiudi", pos, sequenza))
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
                self.assertEqual(json.loads(risposta.read().decode()), {"ok": True, "aggiornata": True, "terminata": True})
            with urlopen(Request(url + "&attendi=1", data=b"", method="POST"), timeout=5) as risposta:
                self.assertEqual(json.load(risposta), {"ok": True, "aggiornata": True, "terminata": True})
            self.assertEqual(ricevuti, [("ping", "125.5", True, "1"), ("chiudi", "130", "2"), ("chiudi", "130", "2")])
        finally:
            server.chiudi()

    def test_info_senza_chiave_o_senza_titolo(self):
        from core.ui_web import Server
        server = Server.__new__(Server)
        server.chiave = "chiave-locale"
        server.app = server.pagine = object()
        server.dati = SimpleNamespace(percorso=lambda corpo: None)
        server.httpd = server.httpd_tel = server._thread_server = None
        server.porta = server.finestra = None
        server._player = Mock()
        with patch("core.ui_web.impostazioni.carica", return_value={}):
            server.avvia()
        try:
            radice = f"http://127.0.0.1:{server.porta}/api/video/info?"
            for domanda, codice in (("id=x&tipo=film", 403), ("tipo=film&t=chiave-locale", 400), ("id=x&tipo=serie&st=1&t=chiave-locale", 400), ("id=x&tipo=film&t=chiave-locale", 404)):
                with self.subTest(domanda), self.assertRaises(HTTPError) as errore:
                    urlopen(radice + domanda, timeout=5)
                self.assertEqual(errore.exception.code, codice)
        finally:
            server.chiudi()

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
        dati = Dati.__new__(Dati)
        serie = {
            "nome": "Serie test",
            "info": {},
            "locale": {0: {1: r"C:\Media\Speciale.mkv"}, 1: {1: r"C:\Media\Episodio.mkv"}},
        }
        dati._attivita = lambda: {"continua": [], "finiti": []}
        dati._trova_serie = lambda ident: serie
        dati._serie_breve = lambda valore: {}
        dati.arc = lambda: SimpleNamespace(analisi=[serie])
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
        dati._attivita = lambda: {"continua": [], "finiti": []}
        dati._trova_serie = lambda ident: serie
        dati._serie_breve = lambda valore: {}
        dati.arc = lambda: SimpleNamespace(analisi=[serie])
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
        arc = SimpleNamespace(analisi=[serie])
        dati._attivita = lambda: {"continua": [
            {"tipo": "episodio", "serie": "Death Note", "stagione": 1, "episodio": 13, "percentuale": 48}]}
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


class MisuraDelFile(unittest.TestCase):
    def test_nome_della_qualita_massima(self):
        """Owner, 29 Dec: his films are in 4K, and the choices seemed to stop at 1080p."""
        from core import diretto
        casi = {(3840, 2160): "4K", (3840, 1608): "4K", (4096, 1716): "4K", (2560, 1440): "1440p", (1920, 1080): "1080p", (1920, 800): "1080p", (1440, 1080): "1080p",
                (1280, 720): "720p", (1280, 536): "720p", (720, 576): "480p", (2160, 3840): "4K", (None, None): ""}
        self.assertEqual({k: diretto.misura_file({"video": {"larghezza": k[0], "altezza": k[1]}}) for k in casi}, casi)
        self.assertEqual(diretto.misura_file({}), "")


if __name__ == "__main__":
    unittest.main()
