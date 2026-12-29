"""«Watch on» a Samsung TV with MyCinema closed, against a pretend TV that sleeps, wakes with the packet and opens the app."""
import http.server
import json
import os
import re
import socket
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import accendi_tv, dispositivi, registri  # noqa: E402

MAC = "a0d7f3112233"
FILM = {"film": "thor"}


class TvFinta:
    def __init__(self, stato="spenta", apre=1, mac="A0:D7:F3:11:22:33", tipo="Samsung SmartTV"):
        self.stato, self.apre, self.mac, self.tipo, self.fatti = stato, apre, mac, tipo, []
        tv = self

        class G(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _manda(self, d):
                x = json.dumps(d).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(x)))
                self.end_headers()
                self.wfile.write(x)

            def do_GET(self):
                if tv.stato == "spenta":
                    return self.connection.close()
                self._manda({"type": tv.tipo, "device": {"wifiMac": tv.mac, "PowerState": "on" if tv.stato == "accesa" else "standby"}})

            def do_POST(self):
                tv.fatti.append("apri " + self.path)
                if tv.apre and len([f for f in tv.fatti if f.startswith("apri")]) >= tv.apre:
                    threading.Thread(target=dispositivi.ascolta, args=("tv-salotto", "TV", accendi_tv.APP, None, 1), daemon=True).start()
                self._manda({"ok": True})
        self.s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), G)
        threading.Thread(target=self.s.serve_forever, daemon=True).start()

    def sveglia(self, mac, ip):
        self.fatti.append("sveglia " + mac)
        if self.stato in ("spenta", "riposo"):
            self.stato = "accesa"


class AccendiTv(unittest.TestCase):
    def setUp(self):
        p = tempfile.TemporaryDirectory()
        self.addCleanup(p.cleanup)
        for x in (patch.dict(os.environ, LOCALAPPDATA=p.name), patch.object(accendi_tv, "_di_casa", lambda ip: ip == "127.0.0.1"),
                  patch.object(accendi_tv, "ACCENSIONE", 2.5), patch.object(accendi_tv, "APERTURA", 3)):
            x.start()
            self.addCleanup(x.stop)
        accendi_tv._lette.clear()
        dispositivi._aperti.clear()
        self.addCleanup(dispositivi._aperti.clear)

    def tv(self, **k):
        t = TvFinta(**k)
        self.addCleanup(t.s.server_close)
        self.addCleanup(t.s.shutdown)
        for x in (patch.object(accendi_tv, "PORTA", t.s.server_address[1]), patch.object(accendi_tv, "_sveglia", t.sveglia)):
            x.start()
            self.addCleanup(x.stop)
        return t

    def nota(self, mac=MAC, vista=None):
        registri.scrivi(accendi_tv._file(), {"tv-salotto": {"nome": "TV del salotto", "ip": "127.0.0.1", "mac": mac, "vista": int(time.time()) if vista is None else vista}})

    def test_la_tv_si_ricorda_quando_parla(self):
        t = self.tv(stato="accesa")
        self.assertTrue(accendi_tv.annota("tv-salotto", accendi_tv.APP, "TV del salotto", "127.0.0.1"))
        self.assertFalse(accendi_tv.annota("tv-salotto", accendi_tv.APP, "TV del salotto", "127.0.0.1"))   # once
        for _ in range(100):
            if accendi_tv.chiuse():
                break
            time.sleep(.05)
        self.assertEqual([(d["sessione"], d["app"]) for d in accendi_tv.chiuse()], [("tv:tv-salotto", accendi_tv.APP)])
        self.assertEqual(accendi_tv.chiuse({"tv-salotto"}), [])   # open now: it is among the others already
        self.assertEqual(t.fatti, [])   # reading neither wakes nor opens
        for ident, app, ip in (("tv-salotto2", "MyCinema per iPhone", "127.0.0.1"), ("x", accendi_tv.APP, "127.0.0.1"), ("tv-salotto2", accendi_tv.APP, "8.8.8.8")):
            self.assertFalse(accendi_tv.annota(ident, app, "x", ip))

    def test_non_una_samsung(self):
        self.tv(stato="accesa", tipo="Altro")
        self.assertIsNone(accendi_tv.leggi("127.0.0.1"))

    def test_dal_riposo_al_film(self):
        for stato in ("spenta", "riposo"):
            with self.subTest(stato):
                dispositivi._aperti.clear()
                t = self.tv(stato=stato)
                self.nota()
                detti = []
                accendi_tv.guarda("tv-salotto", FILM, "Thor", avvisa=detti.append)
                with self.assertRaises(RuntimeError):   # pressed twice
                    accendi_tv.guarda("tv-salotto", FILM, "Thor")
                fine = time.monotonic() + 12
                while accendi_tv._in_corso and time.monotonic() < fine:
                    time.sleep(.05)
                self.assertEqual(detti, [])
                self.assertEqual(t.fatti, ["sveglia " + MAC, "apri /api/v2/applications/" + accendi_tv.PROGRAMMA])

    def test_gia_accesa_non_si_manda_niente(self):
        t = self.tv(stato="accesa", apre=2)   # the first request goes lost
        self.nota()
        self.assertEqual(accendi_tv.apri("tv-salotto"), "")
        self.assertEqual({f.split()[0] for f in t.fatti}, {"apri"})
        self.assertEqual(len(t.fatti), 2)

    def test_quando_non_riesce_lo_dice(self):
        self.nota()
        t = self.tv(stato="accesa", mac="A0:D7:F3:99:99:99")   # the address belongs to another TV now
        self.assertIn("TV del salotto", accendi_tv.apri("tv-salotto"))
        self.assertEqual(t.fatti, [])
        t = self.tv(stato="accesa", apre=0)
        self.assertIn("TV del salotto", accendi_tv.apri("tv-salotto"))
        self.assertEqual(len(t.fatti), 3)
        t = self.tv(stato="morta")
        self.assertIn("TV del salotto", accendi_tv.apri("tv-salotto"))
        self.assertNotIn("apri", " ".join(t.fatti))
        fermo = threading.Event()
        fermo.set()
        inizio = time.monotonic()
        accendi_tv.apri("tv-salotto", fermo)   # closing MyCinema does not wait for a TV
        self.assertLess(time.monotonic() - inizio, 1.5)

    def test_note_vecchie_o_rovinate(self):
        self.nota(vista=int(time.time()) - 91 * 86400)
        self.assertEqual(accendi_tv.chiuse(), [])
        for mac in ("", "ffffffffffff", "000000000000", "010000000000", "a0d7f31122", None):
            self.nota(mac=mac)
            self.assertEqual(accendi_tv.chiuse(), [], mac)
        with self.assertRaises(RuntimeError):
            accendi_tv.guarda("tv-salotto", FILM)

    def test_pacchetto(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as r:
            r.bind(("127.0.0.1", 0))
            r.settimeout(3)
            vera = socket.socket.sendto
            with patch.object(accendi_tv.socket, "socket") as finto:
                finto.return_value.__enter__.return_value.sendto = lambda d, a: vera(r, d, r.getsockname()) if a[1] == 9 else None
                accendi_tv._sveglia(MAC, "127.0.0.1")
            self.assertEqual(r.recv(200), b"\xff" * 6 + bytes.fromhex(MAC) * 16)

    def test_stesso_programma_della_tv(self):
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tv", "config.xml"), encoding="utf-8") as f:
            self.assertEqual(re.search(r'tizen:application id="([^"]+)"', f.read())[1], accendi_tv.PROGRAMMA)


if __name__ == "__main__":
    unittest.main()
