"""«Watch on» a Samsung TV with MyCinema closed, against a pretend TV that sleeps, wakes with the packet and opens the app."""
import base64
import http.server
import json
import os
import re
import shutil
import socket
import ssl
import struct
import subprocess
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


class TastiFinti:
    """The remote of the TV over the network: TLS with its own certificate, permission, keys."""
    def __init__(self, tv, cartella, consente=True):
        self.tv, self.consente, self.permesso, self.tasti = tv, consente, "12345678", []
        self.chi = []   # the name each request came with
        c, k = os.path.join(cartella, "c.pem"), os.path.join(cartella, "k.pem")
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", k, "-out", c, "-days", "2", "-subj", "/CN=tv"], check=True, capture_output=True)
        self.contesto = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.contesto.load_cert_chain(c, k)
        self.s = socket.create_server(("127.0.0.1", 0))
        self.porta = self.s.getsockname()[1]
        threading.Thread(target=self.gira, daemon=True).start()

    def gira(self):
        while True:
            try:
                grezzo, _ = self.s.accept()
            except OSError:
                return
            try:
                with self.contesto.wrap_socket(grezzo, server_side=True) as s:
                    self.uno(s)
            except OSError:
                pass

    def dice(self, s, d, tipo=1):
        x = d if isinstance(d, bytes) else json.dumps(d).encode()
        s.sendall(bytes([128 | tipo]) + (bytes([len(x)]) if len(x) < 126 else bytes([126]) + struct.pack(">H", len(x))) + x)

    def uno(self, s):
        testa = b""
        while not testa.endswith(b"\r\n\r\n"):
            testa += s.recv(1)
        s.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n\r\n")
        self.dice(s, b"x", 9)   # a ping in the middle
        self.dice(s, {"event": "ed.edenTV.update", "data": "y" * 300})
        self.chi.append(base64.b64decode(re.search(rb"name=([^& ]+)", testa)[1]).decode())
        m = re.search(rb"token=(\d+)", testa)
        if m and m[1].decode() != self.permesso or not m and not self.consente:
            return self.dice(s, {"event": "ms.channel.unauthorized"})
        self.dice(s, {"event": "ms.channel.connect", "data": {} if m else {"token": self.permesso}})
        while True:
            a, b = accendi_tv._leggi_esatto(s, 2)
            n = b & 127
            n = struct.unpack(">H", accendi_tv._leggi_esatto(s, 2))[0] if n == 126 else n
            k = accendi_tv._leggi_esatto(s, 4)
            x = bytes(c ^ k[i % 4] for i, c in enumerate(accendi_tv._leggi_esatto(s, n)))
            if a & 15 == 1:
                self.tasti.append(json.loads(x)["params"]["DataOfCmd"])
                self.tv.stato = "riposo" if self.tv.stato == "accesa" else "accesa"   # the same key turns it off


@unittest.skipUnless(shutil.which("openssl"), "needs openssl")
class Permesso(unittest.TestCase):
    """The owner's TV: awake on the network in standby, deaf to the packet, on with the key of the remote."""
    def setUp(self):
        AccendiTv.setUp(self)
        x = patch.object(accendi_tv, "_cifra", lambda d, cifra=True: b"#" + d if cifra else d[1:])
        x.start()
        self.addCleanup(x.stop)
        self.p = tempfile.TemporaryDirectory()
        self.addCleanup(self.p.cleanup)
        self.t = AccendiTv.tv(self, stato="accesa")
        self.t.sveglia = lambda *_a: self.t.fatti.append("sveglia")
        x = patch.object(accendi_tv, "_sveglia", self.t.sveglia)
        x.start()
        self.addCleanup(x.stop)
        self.tasti()
        AccendiTv.nota(self)

    def tasti(self, **k):
        self.r = TastiFinti(self.t, self.p.name, **k)
        self.addCleanup(self.r.s.close)
        x = patch.object(accendi_tv, "PORTA_TASTI", self.r.porta)
        x.start()
        self.addCleanup(x.stop)

    def test_permesso_poi_accende(self):
        self.t.stato = "riposo"
        with self.assertRaises(RuntimeError):   # the request would not be seen
            accendi_tv.consenti("tv-salotto")
        self.assertIn("TV del salotto", accendi_tv.apri("tv-salotto"))
        self.assertEqual((self.r.tasti, self.t.stato), ([], "riposo"))
        self.t.stato = "accesa"
        accendi_tv.consenti("tv-salotto")
        self.assertTrue(accendi_tv.elenco()[0]["consentita"])
        with open(accendi_tv._file(), encoding="utf-8") as f:
            self.assertNotIn(self.r.permesso, f.read())
        self.t.stato, self.t.fatti = "riposo", []
        self.assertEqual(accendi_tv.apri("tv-salotto"), "")
        self.assertEqual((self.r.tasti, self.t.stato), (["KEY_POWER"], "accesa"))
        self.assertEqual([f.split()[0] for f in self.t.fatti], ["apri"])
        dispositivi._aperti.clear()
        self.assertEqual(accendi_tv.apri("tv-salotto"), "")   # already on: the key would turn it off
        self.assertEqual(self.r.tasti, ["KEY_POWER"])
        accendi_tv.dimentica("tv-salotto")
        self.assertFalse(accendi_tv.elenco()[0]["consentita"])

    def test_permesso_dato_con_il_nome_di_prima(self):
        """The TV ties the permission to the name that asked for it: one given to MyCinema goes on with that name."""
        accendi_tv.consenti("tv-salotto")
        self.t.stato = "riposo"
        self.assertEqual(accendi_tv.apri("tv-salotto"), "")
        self.assertEqual(self.r.chi, ["CineFresh", "CineFresh"])
        with open(accendi_tv._file(), encoding="utf-8") as f:
            note = json.load(f)
        for v in note.values():
            self.assertEqual(v.pop("telecomando"), "CineFresh")   # as beta.38 wrote it
        with open(accendi_tv._file(), "w", encoding="utf-8") as f:
            json.dump(note, f)
        dispositivi._aperti.clear()
        self.t.stato = "riposo"
        self.assertEqual(accendi_tv.apri("tv-salotto"), "")
        self.assertEqual(self.r.chi[2:], ["MyCinema"])

    def test_app_aperta_a_schermo_spento(self):
        accendi_tv.consenti("tv-salotto")
        self.assertFalse(accendi_tv.addormentata("tv-salotto"))
        self.t.stato, self.t.fatti = "riposo", []
        dispositivi.ascolta("tv-salotto", "TV", accendi_tv.APP, None, 0)
        self.assertTrue(accendi_tv.addormentata("tv-salotto"))
        self.assertEqual(accendi_tv.apri("tv-salotto"), "")
        self.assertEqual((self.r.tasti, self.t.fatti), (["KEY_POWER"], []))

    def test_stato_che_non_cambia_un_tasto_solo(self):
        accendi_tv.consenti("tv-salotto")
        self.t.stato = "riposo"
        vero, accendi_tv_leggi = accendi_tv.leggi, lambda ip: {"mac": MAC, "accesa": False}
        with patch.object(accendi_tv, "leggi", accendi_tv_leggi):
            self.assertIn("TV del salotto", accendi_tv.apri("tv-salotto"))
        self.assertEqual(self.r.tasti, ["KEY_POWER"])
        self.assertTrue(vero("127.0.0.1")["accesa"])

    def test_rifiuto_e_altro_certificato(self):
        self.r.consente = False
        with self.assertRaises(RuntimeError):
            accendi_tv.consenti("tv-salotto")
        self.assertFalse(accendi_tv.elenco()[0]["consentita"])
        self.r.consente = True
        accendi_tv.consenti("tv-salotto")
        self.t.stato = "riposo"
        self.tasti()   # something else answers at that address: it gets neither the permission nor the key
        self.assertIn("TV del salotto", accendi_tv.apri("tv-salotto"))
        self.assertEqual((self.r.tasti, self.t.stato), ([], "riposo"))

    def test_permesso_di_un_altro_windows(self):
        accendi_tv.consenti("tv-salotto")
        with patch.object(accendi_tv, "_cifra", side_effect=OSError("DPAPI")):
            self.assertFalse(accendi_tv.elenco()[0]["consentita"])

    def test_il_permesso_resta_quando_la_tv_parla(self):
        accendi_tv.consenti("tv-salotto")
        accendi_tv.annota("tv-reinstallata", accendi_tv.APP, "TV del salotto", "127.0.0.1")
        for _ in range(100):
            if [x["id"] for x in accendi_tv.elenco()] == ["tv-reinstallata"]:
                break
            time.sleep(.05)
        self.assertEqual(accendi_tv.elenco(), [{"id": "tv-reinstallata", "nome": "TV del salotto", "consentita": True}])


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
        self.assertEqual([(d["sessione"], d["app"]) for d in accendi_tv.chiuse()], [("tv:tv-salotto", "CineFresh per TV")])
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
