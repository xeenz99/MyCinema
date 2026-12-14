"""Prove di sicurezza del server web locale: loopback e chiave segreta."""
import io
import os
import sys
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.ui_web import Server
from core.ui_web_pagine import riepilogo_credenziali_jellyfin


class ServerFinto:
    def __init__(self, indirizzo, gestore):
        self.indirizzo = indirizzo
        self.gestore = gestore
        self.server_address = ("127.0.0.1", 45678)
        self.daemon_threads = False
        self.chiuso = False

    def serve_forever(self):
        return None

    def shutdown(self):
        self.chiuso = True

    def server_close(self):
        self.chiuso = True


def prova_riassunto_credenziali_non_espone_segreti():
    testo = riepilogo_credenziali_jellyfin("profilo-test")
    assert "profilo-test" in testo
    assert "password configurata (non mostrata)" in testo
    assert "token" not in testo.lower()
    return "riepilogo account senza password o token"


def prova_server_solo_locale_e_chiave():
    server = object.__new__(Server)
    server.app = object()
    server.dati = object()
    server.pagine = object()
    server.chiave = "chiave-di-prova"
    server.httpd = None
    server._thread_server = None
    server.porta = None
    server.finestra = None
    creati = []

    def crea(indirizzo, gestore):
        finto = ServerFinto(indirizzo, gestore)
        creati.append(finto)
        return finto

    with patch("core.ui_web.ThreadingHTTPServer", side_effect=crea):
        server.avvia()
        assert creati[0].indirizzo == ("127.0.0.1", 0)
        assert server.indirizzo == "http://127.0.0.1:45678/?t=chiave-di-prova"
        gestore = creati[0].gestore
        h = gestore.__new__(gestore)
        risposte = []
        h._manda = lambda codice, corpo, *args, **kwargs: risposte.append((codice, corpo))

        h.path = "/api/stato?t=errata"
        h.do_GET()
        assert risposte[-1][0] == 403

        chiamate_get = []
        h._api_get = lambda percorso, query: chiamate_get.append((percorso, query))
        h.path = "/api/stato?t=chiave-di-prova"
        h.do_GET()
        assert chiamate_get and chiamate_get[-1][0] == "/api/stato"

        h.path = "/api/fai?t=errata"
        h.do_POST()
        assert risposte[-1][0] == 403

        chiamate_post = []
        server.azione = lambda percorso, corpo: chiamate_post.append((percorso, corpo)) or {"ok": True}
        h.path = "/api/fai?t=chiave-di-prova"
        h.headers = {"Content-Length": "2"}
        h.rfile = io.BytesIO(b"{}")
        h.do_POST()
        assert chiamate_post == [("/api/fai", {})]
        assert risposte[-1] == (200, {"ok": True})

        vecchia = server.chiave
        assert server.chiudi()
        assert creati[0].chiuso
        assert server.chiave != vecchia
    return "server vincolato a localhost, API protette e chiave rinnovata alla chiusura"


if __name__ == "__main__":
    print("OK", prova_server_solo_locale_e_chiave())
    print("OK", prova_riassunto_credenziali_non_espone_segreti())
