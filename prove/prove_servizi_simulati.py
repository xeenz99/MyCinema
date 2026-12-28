"""The local services must exercise the application's real request code, and fail loudly."""
import os
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import catalogo, media, notifiche_tel, rete_sicura  # noqa: E402
from prove.servizi_simulati import Servizi  # noqa: E402


class ProveServiziSimulati(unittest.TestCase):
    def setUp(self):
        cartella = tempfile.TemporaryDirectory()
        self.addCleanup(cartella.cleanup)
        ambiente = patch.dict(os.environ, {"LOCALAPPDATA": cartella.name})
        ambiente.start()
        self.addCleanup(ambiente.stop)

    def test_tvmaze_percorsi_reali_e_serie_inesistente(self):
        with Servizi() as s:
            self.assertEqual(catalogo.nome_ufficiale("The Last of Us"), "The Last of Us")
            self.assertEqual(catalogo.nome_ufficiale("Nome Inventato"), "")
            scheda = media._scheda_tvmaze("The Last of Us", {})
            self.assertEqual(len([e for e in scheda["_embedded"]["episodes"] if e["season"] == 1]), 9)
            self.assertIsNone(media._scheda_tvmaze("Nome Inventato", {}))
            self.assertEqual(s.sconosciute, [])

    def test_tvmaze_redirect_protetto_e_cache_offline(self):
        import io
        import json
        from email.message import Message
        from urllib.request import BaseHandler, ProxyHandler, build_opener
        from urllib.response import addinfourl

        origine = "https://api.tvmaze.com/search/shows?q=Fixture"
        scheda = "https://api.tvmaze.com/singlesearch/shows?q=Fixture"
        seguente = "https://api.tvmaze.com/fixture"
        risultati = [{"show": {"id": 1, "name": "Fixture"}}]
        contatti, rotte = [], {}

        class Trasporto(BaseHandler):
            handler_order = 50

            def https_open(self, req):
                url = req.full_url
                contatti.append(url)
                valore = rotte[url]
                intestazioni = Message()
                if isinstance(valore, str):
                    intestazioni["Location"] = valore
                    r = addinfourl(io.BytesIO(), intestazioni, url, 302)
                    r.msg = "Found"
                else:
                    r = addinfourl(io.BytesIO(json.dumps(valore).encode()), intestazioni, url, 200)
                    r.msg = "OK"
                return r

            http_open = https_open

        with patch.object(urllib.request, "urlopen", side_effect=AssertionError("unexpected network")), \
             patch.object(urllib.request, "build_opener",
                          side_effect=lambda handler: build_opener(ProxyHandler({}), handler, Trasporto())):
            rotte.update({origine: seguente, seguente: risultati})
            self.assertEqual(catalogo.nome_ufficiale("Fixture"), "Fixture")
            self.assertEqual(contatti, [origine, seguente])
            dati = {"id": 1, "name": "Fixture"}
            rotte.update({scheda: seguente, seguente: dati})
            cache = {}
            self.assertEqual(media._ottieni(cache, "fixture", "/singlesearch/shows?q=Fixture"), dati)
            precedente = dict(cache)
            for url in ("https://example.invalid/fixture", "http://api.tvmaze.com/fixture",
                        "https://user@api.tvmaze.com/fixture", "https://api.tvmaze.com.evil.invalid/fixture"):
                with self.subTest(url=url):
                    rotte[seguente] = url
                    contatti.clear()
                    self.assertIsNone(catalogo.nome_ufficiale("Fixture"))
                    self.assertEqual(media._ottieni(cache, "fixture", "/singlesearch/shows?q=Fixture", forza=True), dati)
                    self.assertEqual(contatti, [origine, seguente, scheda, seguente])
                    self.assertEqual(cache, precedente)

    def test_ntfy_consegna_una_volta_e_guasto(self):
        dati = {"ntfy_argomento": "prova", "ntfy_attivo": True}
        with Servizi() as s, patch.object(notifiche_tel.impostazioni, "carica", side_effect=lambda: dict(dati)), \
                patch.object(notifiche_tel.impostazioni, "imposta", side_effect=dati.__setitem__):
            self.assertTrue(notifiche_tel.invia("Titolo", "Testo", attendi=True))
            self.assertEqual([m["message"] for m in s.messaggi["prova"]], ["Testo"])
            richiesta = urllib.request.Request(f"{notifiche_tel.SERVER}/prova-r", data=b"visto:1", method="POST")
            self.assertEqual(urllib.request.urlopen(richiesta, timeout=5).status, 200)
            self.assertEqual(notifiche_tel.risposte(), ["visto:1"])
            self.assertEqual(notifiche_tel.risposte(), [])
            s.guasto = 503
            with self.assertRaises(urllib.error.HTTPError):
                notifiche_tel.invia("Titolo", "Testo", attendi=True)

    def test_percorso_sconosciuto_resta_locale_e_ripristina_urlopen(self):
        prima = urllib.request.urlopen
        prima_api = rete_sicura.apri_api
        with Servizi() as s:
            with self.assertRaises(urllib.error.HTTPError):
                urllib.request.urlopen("https://api.tvmaze.com/nuovo", timeout=5)
            self.assertEqual(s.sconosciute, [("tvmaze", "GET", "/nuovo")])
            req = urllib.request.Request("https://api.tvmaze.com/guardato")
            with self.assertRaises(rete_sicura.DestinazioneNonConsentita):
                rete_sicura.apri_api(req, {"api.themoviedb.org"}, 5)
            with self.assertRaises(urllib.error.HTTPError):
                rete_sicura.apri_api(req, {"api.tvmaze.com"}, 5)
            self.assertEqual(s.sconosciute, [("tvmaze", "GET", "/nuovo"), ("tvmaze", "GET", "/guardato")])
        self.assertIs(urllib.request.urlopen, prima)
        self.assertIs(rete_sicura.apri_api, prima_api)


if __name__ == "__main__":
    unittest.main()
