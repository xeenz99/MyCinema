"""The phone on the USB cable: only a way to reach the server, opened by ADB, and nothing before both sides know each other."""
import hashlib
import hmac
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from core import android, cavo, impostazioni


class Prova(unittest.TestCase):
    def test_si_riconoscono_senza_mandare_la_sessione(self):
        k = hashlib.sha256(b"sessione").hexdigest()
        n = "0" * 32
        chi = hmac.new(k.encode(), f"app:{n}".encode(), hashlib.sha256).hexdigest()[:32]
        self.assertEqual(cavo.prova(["a" * 64, k], n, chi)[:8], "1adc9367")   # the same value is in the Android tests
        for impronte, a, b in (([], n, chi), (["a" * 64], n, chi), ([k], n, "0" * 32), ([k], "1" * 32, chi), ([k], "", ""), ([k], "x" * 32, chi), ([k], n, None)):
            self.assertEqual(cavo.prova(impronte, a, b), "")


class Giro(unittest.TestCase):
    def setUp(self):
        self.imp = {"cavo_telefono": True}
        self.telefoni = []
        self.aperte = set()
        self.comandi = []
        for ogg, nome, finto in ((impostazioni, "carica", lambda: self.imp), (android, "percorso_adb", lambda: "adb"), (android, "dispositivi", lambda stop=None: self.telefoni), (android, "adb", self.adb)):
            self.enterContext(patch.object(ogg, nome, finto))
        self.c = cavo.Cavo(47672)

    def adb(self, *args, seriale=None, **k):
        self.comandi.append((seriale, *args))
        if args[:2] == ("reverse", "--list"):
            return "UsbFfs tcp:47673 tcp:47672\n" if seriale in self.aperte else ""
        if args[:2] == ("reverse", "--remove"):
            self.aperte.discard(seriale)
        elif args[0] == "reverse":
            self.aperte.add(seriale)
        return ""

    def test_collegato_staccato_e_spento(self):
        self.c.giro()
        self.assertEqual(cavo.stato()["stato"], "nessuno")
        self.telefoni = [{"seriale": "R5", "stato": "unauthorized", "modello": ""}, {"seriale": "192.168.1.9:5555", "stato": "device", "modello": "Wi-Fi"}]
        self.c.giro()
        self.assertEqual((cavo.stato()["stato"], self.comandi), ("autorizza", []))
        self.telefoni = [{"seriale": "R5", "stato": "device", "modello": "S24 Ultra"}]
        self.c.giro()
        self.c.giro()
        self.assertEqual(cavo.stato(), {"stato": "pronto", "nome": "S24 Ultra"})
        self.assertIn(("R5", "reverse", "tcp:47673", "tcp:47672"), self.comandi)
        self.assertEqual([c for c in self.comandi if c[1] == "shell"], [("R5", "shell", "am broadcast -n it.mycinema.app/.CavoCollegato")])   # once per connection
        self.telefoni = []
        self.c.giro()
        self.aperte.clear()
        self.telefoni = [{"seriale": "R5", "stato": "device", "modello": "S24 Ultra"}]
        self.c.giro()
        self.assertEqual(sum(c[1] == "shell" for c in self.comandi), 2)
        self.imp["cavo_telefono"] = False
        self.c.giro()
        self.assertEqual((cavo.stato()["stato"], self.aperte), ("spento", set()))

    def test_senza_programmi_o_con_adb_guasto(self):
        with patch.object(android, "percorso_adb", lambda: None):
            self.c.giro()
        self.assertEqual(cavo.stato()["stato"], "programmi")
        self.telefoni = [{"seriale": "R5", "stato": "device", "modello": "S24"}]
        with patch.object(android, "adb", side_effect=OSError("staccato")):
            self.c.giro()
        self.assertEqual((cavo.stato()["stato"], self.c.pronti), ("nessuno", set()))


class Server(unittest.TestCase):
    def test_solo_dal_cavo_e_solo_a_chi_e_gia_collegato(self):
        import http.client
        import json
        import threading
        from http.server import ThreadingHTTPServer
        from core import ui_web
        s = ui_web.Server(SimpleNamespace(after=lambda *a: None)).avvia()
        s.httpd_tel = ThreadingHTTPServer(("127.0.0.1", 0), s._gestore)
        s.httpd_tel.remoto = True
        threading.Thread(target=s.httpd_tel.serve_forever, daemon=True).start()
        self.addCleanup(lambda: [x() for h in (s.httpd, s.httpd_tel) for x in (h.shutdown, h.server_close)])
        k, n = hashlib.sha256(b"tok").hexdigest(), "ab" * 16
        chi = hmac.new(k.encode(), f"app:{n}".encode(), hashlib.sha256).hexdigest()[:32]

        def chiedi(chi_):
            c = http.client.HTTPConnection("127.0.0.1", s.httpd_tel.server_address[1], timeout=5)
            c.request("GET", f"/api/cavo?n={n}&chi={chi_}")
            r = c.getresponse()
            return r.status, json.loads(r.read())
        with patch.object(s, "_impronte_valide", lambda: [k]):
            self.assertEqual(chiedi(chi), (200, {"prova": hmac.new(k.encode(), f"pc:{n}".encode(), hashlib.sha256).hexdigest()}))
            self.assertEqual(chiedi("0" * 32)[0], 404)


if __name__ == "__main__":
    unittest.main()
