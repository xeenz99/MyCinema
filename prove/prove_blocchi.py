"""The PC must never stop answering: locks always in the same order, and many devices asking at the same moment.

Found on 23 Dec 2026 by the phone test: a resume point saved while the Home was read stopped the whole server."""
import json
import random
import sys
import threading
import time
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "prove")]
from esplora_app import Applicazione   # noqa: E402
from prove import ordine_blocchi   # noqa: E402

PAGINE = ("calendario", "statistiche", "attivita", "telefono_web", "da_recuperare", "raccolta")


class Controllo(unittest.TestCase):
    def test_un_incrocio_viene_visto(self):
        self.assertEqual(ordine_blocchi.incroci({("a", "b"): "", ("b", "c"): ""}), [])
        self.assertEqual(ordine_blocchi.incroci({("a", "b"): "", ("b", "c"): "", ("c", "a"): "", ("x", "a"): ""}), [("a", "b", "c")])


class ServerInsieme(unittest.TestCase):
    def setUp(self):
        self.app = Applicazione("libreria", MYCINEMA_ORDINE_BLOCCHI="1")
        self.addCleanup(self.chiudi)
        self.base, self.chiave = self.app.base.split("/?")

    def chiudi(self):
        if self.app:
            self.app.chiudi()

    def chiedi(self, percorso, corpo=None):
        r = urllib.request.Request(f"{self.base}{percorso}{'&' if '?' in percorso else '?'}{self.chiave}",
                                   None if corpo is None else json.dumps(corpo).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(r, timeout=30) as f:
            return json.load(f)

    def test_tante_richieste_insieme(self):
        film = next(f["id"] for f in self.chiedi("/api/home")["film"] if f["titolo"] == "Thor")

        def posizione(finito, aperto):
            ora = time.time()
            self.chiedi("/api/posizioni", {"adesso": ora, "dispositivo": "prova", "in_corso": aperto, "aperto": aperto, "voci": [
                {"serie": "dark", "st": 1, "ep": 4, "pos": 10, "durata": 100, "quando": ora, "finito": finito}]})
        azioni = [lambda: self.chiedi("/api/home"), lambda: self.chiedi("/api/serie?id=dark"), lambda: self.chiedi("/api/film?id=" + film),
                  lambda: self.chiedi("/api/riprese"), lambda: self.chiedi("/api/stato"), lambda: self.chiedi("/api/visto", {"film": film, "visto": True}),
                  lambda: self.chiedi("/api/visto", {"film": film, "visto": False}), lambda: self.chiedi("/api/visto", {"serie": "dark", "st": 1, "episodi": [5], "visto": True}),
                  lambda: posizione(True, False), lambda: posizione(False, True), *[lambda n=n: self.chiedi("/api/pagina?nome=" + n) for n in PAGINE]]
        for azione in azioni:   # one at a time: every order of the locks is written down
            azione()
        errori, fine = [], time.monotonic() + 4

        def dispositivo(seme):
            caso = random.Random(seme)
            try:
                while time.monotonic() < fine and not errori:
                    caso.choice(azioni)()
            except Exception as e:
                errori.append(repr(e))
        gruppo = [threading.Thread(target=dispositivo, args=(n,)) for n in range(8)]
        for t in gruppo:
            t.start()
        for t in gruppo:
            t.join()
        self.assertEqual(errori, [])
        self.app.p.stdin.close()
        esito = json.loads(self.app.p.stdout.readline())
        self.app.p.wait(20)
        self.app.p.stdout.close()
        self.app.registro.close()
        self.app = None
        self.assertGreater(esito["coppie"], 3, "the locks are no longer recorded")
        self.assertEqual(esito["incroci"], [], esito["racconto"])


if __name__ == "__main__":
    unittest.main()
