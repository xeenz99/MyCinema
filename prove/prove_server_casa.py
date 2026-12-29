"""The server that phones and TV talk to: many requests together, silent connections, a port already taken."""
import os
import socket
import sys
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import ui_web  # noqa: E402


def server():
    s = object.__new__(ui_web.Server)
    s.app = s.dati = s.pagine = object()
    s.chiave, s.httpd, s._thread_server, s.porta, s.finestra, s._scarichi_iphone = "chiave", None, None, None, None, None
    return s


class ServerCasa(unittest.TestCase):
    def test_una_home_piena_di_locandine(self):
        """Sixty connections before the server has taken the first: none refused, none left waiting."""
        h = ui_web.ThreadingHTTPServer(("127.0.0.1", 0), ui_web.BaseHTTPRequestHandler)
        self.addCleanup(h.server_close)
        aperte = []
        self.addCleanup(lambda: [c.close() for c in aperte])
        for _ in range(60):
            aperte.append(socket.create_connection(h.server_address, timeout=2))

    def test_nessun_altro_sulla_stessa_porta(self):
        """On Windows two programs could listen on the same port, and the second receive the sessions of the phones."""
        h = ui_web.ThreadingHTTPServer(("127.0.0.1", 0), ui_web.BaseHTTPRequestHandler)
        self.addCleanup(h.server_close)
        with self.assertRaises(OSError):
            ui_web.ThreadingHTTPServer(h.server_address, ui_web.BaseHTTPRequestHandler).server_close()

    def test_chi_tace_viene_lasciato_ma_un_video_in_pausa_no(self):
        s = server()
        with patch.object(ui_web, "ATTESA_RICHIESTA", .4), patch.object(ui_web.impostazioni, "carica", return_value={}):
            s.avvia()
            self.addCleanup(s.httpd.server_close)
            self.addCleanup(s.httpd.shutdown)
            with socket.create_connection(("127.0.0.1", s.porta), timeout=5) as muto:
                muto.sendall(b"GET / HT")
                inizio = time.monotonic()
                self.assertEqual(muto.recv(100), b"")
                self.assertLess(time.monotonic() - inizio, 4)
            grande = b"x" * 30_000_000   # more than the network keeps: the server waits for whoever reads

            def statico(h, percorso):
                h._manda(200, grande, "video/mp2t")
            with patch.object(s._gestore, "_statico", statico), socket.create_connection(("127.0.0.1", s.porta), timeout=5) as c:
                c.sendall(b"GET /x HTTP/1.0\r\n\r\n")
                time.sleep(1.2)
                letti = 0
                while blocco := c.recv(1 << 20):
                    letti += len(blocco)
                self.assertGreater(letti, len(grande))

    def test_porta_occupata_all_avvio(self):
        s = server()
        s.httpd = finto = object()
        esiti = [False, False, True]
        with patch.object(ui_web.impostazioni, "carica", return_value={"web_telefono": True}), patch.object(s, "avvia_telefono", side_effect=lambda: esiti.pop(0), create=True):
            self.assertTrue(s._riprova_telefono(finto, 0))
            self.assertEqual(esiti, [])
        with patch.object(ui_web.impostazioni, "carica", return_value={"web_telefono": False}):   # switched off in the meantime
            self.assertFalse(s._riprova_telefono(finto, 0))
        s.httpd = None   # closing
        self.assertFalse(s._riprova_telefono(finto, 0))


if __name__ == "__main__":
    unittest.main()
