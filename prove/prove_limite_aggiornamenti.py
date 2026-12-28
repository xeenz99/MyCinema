"""Cache e limiti di GitHub, con orologio e risposte simulate."""
import datetime as dt
from email.utils import format_datetime
import io
import json
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from unittest.mock import patch

from core import aggiornamenti as agg, lingua


class Risposta(io.BytesIO):
    def __init__(self, dati, intestazioni=None):
        super().__init__(json.dumps(dati).encode())
        self.headers = intestazioni or {}


class ProveLimiteAggiornamenti(unittest.TestCase):
    def setUp(self):
        self.ora = 5000
        self.epoca = 1_800_000_000
        for nome, valore in {
            "_RISPOSTE_GITHUB": {}, "_TENTATIVI_GITHUB": {}, "_PAUSA_GITHUB": 0.0,
            "VERSIONE": "1.8.0-beta.12",
        }.items():
            patcher = patch.object(agg, nome, valore)
            patcher.start()
            self.addCleanup(patcher.stop)
        for oggetto, nome, kwargs in (
            (agg, "repo", {"return_value": "demo/repo"}),
            (agg.time, "monotonic", {"side_effect": lambda: self.ora}),
            (agg.time, "time", {"side_effect": lambda: self.epoca}),
            (lingua, "lingua_attiva", {"return_value": "it"}),
        ):
            patcher = patch.object(oggetto, nome, **kwargs)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_riusa_risultato_anche_senza_aggiornamenti(self):
        with patch.object(agg.rete_sicura, "apri_api", return_value=Risposta([])) as apri:
            self.assertIsNone(agg.controlla())
            self.assertIsNone(agg.controlla())
        apri.assert_called_once()

    def test_una_sola_richiesta_concorrente(self):
        partenza = threading.Barrier(6)

        def controlla():
            partenza.wait(timeout=5)
            return agg.controlla()

        with (patch.object(agg.rete_sicura, "apri_api", return_value=Risposta([])) as apri,
              ThreadPoolExecutor(max_workers=6) as pool):
            self.assertEqual(list(pool.map(lambda _: controlla(), range(6))), [None] * 6)
        apri.assert_called_once()

    def test_rate_limit_conserva_ultimo_risultato_e_sospende_altri_endpoint(self):
        release = {"tag_name": "v1.8.0-beta.13", "prerelease": True}
        limite = HTTPError("https://example.test", 403, "limite", {
            "X-RateLimit-Remaining": "0", "X-RateLimit-Reset": str(self.epoca + 900), "Retry-After": "1200",
        }, io.BytesIO(b"rate limit exceeded"))
        with patch.object(agg.rete_sicura, "apri_api", side_effect=[Risposta([release]), limite, Risposta([])]) as apri:
            self.assertEqual(agg.controlla()["versione"], "1.8.0-beta.13")
            self.ora += agg.INTERVALLO_CONTROLLO + 1
            with self.assertRaisesRegex(agg.ControlloNonDisponibile, "20 min"):
                agg.controlla()
            self.assertEqual(agg.novita_versione(), "")
            self.assertEqual(apri.call_count, 2)
            self.assertEqual(agg._RISPOSTE_GITHUB["demo/repo/releases?per_page=100"][1], [release])
            with patch.object(lingua, "lingua_attiva", return_value="en"), self.assertRaisesRegex(
                    agg.ControlloNonDisponibile, "temporarily limited"):
                agg.controlla()
            self.ora += 1201
            self.assertIsNone(agg.controlla())
        self.assertEqual(apri.call_count, 3)

    def test_metadati_github_redirect_solo_https_stesso_host(self):
        from email.message import Message
        from urllib.request import BaseHandler, ProxyHandler, build_opener
        from urllib.response import addinfourl

        origine = "https://api.github.com/repos/demo/repo/releases?per_page=100"
        seguente = "https://api.github.com/repositories/123/releases?per_page=100"
        release = {"tag_name": "v1.8.0-beta.13", "prerelease": True}
        contatti, rotte = [], {}

        class Trasporto(BaseHandler):
            handler_order = 50

            def https_open(self, req):
                url = req.full_url
                contatti.append(url)
                destinazione = rotte[url]
                intestazioni = Message()
                if isinstance(destinazione, str):
                    intestazioni["Location"] = destinazione
                    r = addinfourl(io.BytesIO(), intestazioni, url, 302)
                    r.msg = "Found"
                else:
                    r = addinfourl(io.BytesIO(json.dumps(destinazione).encode()), intestazioni, url, 200)
                    r.msg = "OK"
                return r

            http_open = https_open

        # No unguarded path may reach a real remote service in this regression.
        with patch.object(agg.urllib.request, "urlopen",
                          side_effect=AssertionError("unexpected unguarded metadata call")), \
             patch.object(agg.urllib.request, "build_opener",
                          side_effect=lambda handler: build_opener(ProxyHandler({}), handler, Trasporto())):
            rotte.update({origine: seguente, seguente: [release]})
            self.assertEqual(agg.controlla()["versione"], "1.8.0-beta.13")
            self.assertEqual(contatti, [origine, seguente])
            for vietato in ("https://example.invalid/releases", "http://api.github.com/releases",
                            "https://user@api.github.com/releases", "https://api.github.com:8443/releases",
                            "https://api.github.com.evil.invalid/releases"):
                with self.subTest(vietato=vietato):
                    self.ora += agg.INTERVALLO_CONTROLLO + 1
                    contatti.clear()
                    rotte[seguente] = vietato
                    with self.assertRaises(agg.ControlloNonDisponibile) as errore:
                        agg.controlla()
                    self.assertNotIn(vietato, str(errore.exception))
                    self.assertEqual(contatti, [origine, seguente])
                    self.assertEqual(agg._RISPOSTE_GITHUB["demo/repo/releases?per_page=100"][1], [release])
                    with self.assertRaises(agg.ControlloNonDisponibile):
                        agg.controlla()
                    self.assertEqual(contatti, [origine, seguente])
            self.ora += agg.INTERVALLO_CONTROLLO + 1
            rotte[seguente] = []
            self.assertIsNone(agg.controlla())

    def test_retry_after_in_formato_data(self):
        data = format_datetime(dt.datetime.fromtimestamp(self.epoca + 1800, dt.timezone.utc), usegmt=True)
        self.assertEqual(agg._ritardo_limite({"Retry-After": data}, self.epoca), 1800)

    def test_errore_di_rete_rallenta_i_nuovi_tentativi(self):
        with patch.object(agg.rete_sicura, "apri_api", side_effect=OSError("rete")) as apri:
            for _ in range(2):
                with self.assertRaises(agg.ControlloNonDisponibile):
                    agg.controlla()
        apri.assert_called_once()


if __name__ == "__main__":
    unittest.main()
