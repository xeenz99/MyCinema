"""Prove di sicurezza del server web locale: loopback e chiave segreta."""
import hashlib
import io
import os
import sys
import time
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


def prova_telefono_solo_con_sessione_del_pin():
    """Server per il telefono: la chiave locale non apre le API, serve il cookie della sessione del PIN;
    un controllo che va in errore vale come rifiuto; le azioni arrivano marcate come remote."""
    server = object.__new__(Server)
    server.chiave = "chiave-di-prova"
    sessioni_valide = {"mc=buono"}
    server._sessione_ok = lambda cookie: (cookie or "") in sessioni_valide
    gestore = None

    def crea(indirizzo, g):
        nonlocal gestore
        gestore = g
        return ServerFinto(indirizzo, g)

    server.app = server.dati = server.pagine = object()
    server.httpd = server._thread_server = server.porta = server.finestra = None
    with patch("core.ui_web.ThreadingHTTPServer", side_effect=crea):
        server.avvia()
    h = gestore.__new__(gestore)
    h.server = type("Remoto", (), {"remoto": True})()
    risposte = []
    h._manda = lambda codice, corpo, *a, **k: risposte.append((codice, corpo))
    chiamate = []
    h._api_get = lambda percorso, query: chiamate.append(percorso)

    h.headers = {}
    h.path = "/api/stato?t=chiave-di-prova"     # la chiave del PC non basta dal telefono
    h.do_GET()
    assert risposte[-1][0] == 403 and not chiamate

    h.headers = {"Cookie": "mc=sbagliato"}
    h.do_GET()
    assert risposte[-1][0] == 403 and not chiamate

    h.headers = {"Cookie": "mc=buono"}
    h.do_GET()
    assert chiamate == ["/api/stato"]

    def guasto(_):
        raise RuntimeError("impostazioni illeggibili")
    server._sessione_ok = guasto                 # errore nel controllo = accesso negato, non 500
    h.do_GET()
    assert risposte[-1][0] == 403

    server._sessione_ok = lambda cookie: True
    h._api_get = lambda percorso, query: (_ for _ in ()).throw(RuntimeError("dettaglio interno segreto"))
    h.headers = {"Cookie": "mc=buono"}
    h.do_GET()
    assert risposte[-1] == (500, {"errore": "Operazione non riuscita"})
    h._api_get = lambda percorso, query: chiamate.append(percorso)
    ricevuti = []
    server.azione = lambda percorso, corpo: ricevuti.append(corpo) or {"ok": True}
    h.headers = {"Cookie": "mc=buono", "Content-Length": "2",
                 "Origin": "http://telefono.local", "Host": "telefono.local"}
    h.rfile = io.BytesIO(b"{}")
    h.path = "/api/fai"
    h.do_POST()
    assert ricevuti == [{"_remoto": True}]       # Pagine applica l'elenco DAL_TELEFONO
    return "telefono: solo sessione del PIN, errori = accesso negato, azioni marcate remote"


def prova_origine_e_scadenza_sessione():
    """POST remoti solo dalla stessa origine; le sessioni scadono dopo 30 giorni."""
    server = object.__new__(Server)
    server.app = server.dati = server.pagine = object()
    server.chiave = "chiave"
    server.httpd = server._thread_server = server.porta = server.finestra = server.httpd_tel = None
    with patch("core.ui_web.ThreadingHTTPServer", side_effect=lambda indirizzo, gestore: ServerFinto(indirizzo, gestore)), \
            patch("core.ui_web.impostazioni.carica", return_value={}):
        server.avvia()
    gestore = server._gestore
    h = gestore.__new__(gestore)
    h.server = type("Remoto", (), {"remoto": True})()
    h.headers = {"Origin": "http://telefono.local", "Host": "telefono.local"}
    assert h._origine_ok()
    h.headers["Origin"] = "http://sito-esterno.example"
    assert not h._origine_ok()
    h.headers = {"Host": "telefono.local"}
    assert not h._origine_ok()

    token = "sessione-test"
    impronta = hashlib.sha256(token.encode()).hexdigest()
    with patch("core.ui_web.impostazioni.carica", return_value={"web_sessioni": {
        impronta: {"scadenza": time.time() + 60}}}):
        assert server._sessione_ok("mc=" + token)
    with patch("core.ui_web.impostazioni.carica", return_value={"web_sessioni": {
        impronta: {"scadenza": time.time() - 1}}}):
        assert not server._sessione_ok("mc=" + token)
    with patch("core.ui_web.impostazioni.carica", return_value={"web_sessioni": {
        impronta: {"creato": "15/12/2026 12:00"}}}):
        assert not server._sessione_ok("mc=" + token)
    return "POST vincolati all'origine e sessioni con scadenza server-side"


def prova_elenco_azioni_dal_telefono():
    from core.ui_web_pagine import Pagine
    p = object.__new__(Pagine)
    assert {"consigli_scarta", "consigli_ripristina"} <= Pagine.DAL_TELEFONO
    assert "notifiche" not in Pagine.IMPOSTA_DAL_TELEFONO
    p._impostazioni = lambda q: {"tmdb_chiave": "segreto", "cartella_dati": "C:/dati",
                                  "cartella_media": "D:/film", "backup_cartella": "E:/backup",
                                  "backup_errore": "errore in C:/dati", "ntfy_nome": "topic-privato",
                                  "backup_tentativo": "15/12/2026", "versione": "1.7.14"}
    remoto = Pagine.p_impostazioni(p, {"_remoto": True})
    assert remoto == {"backup_tentativo": "15/12/2026", "versione": "1.7.14"}
    for nome in ("backup_ripristina", "backup_ora", "esci", "installa_aggiornamento", "profilo_usa", "telefono_pin"):
        r = Pagine.fai(p, {"azione": nome, "_remoto": True})
        assert r == {"ok": False, "errore": "Questa si fa dal PC."}, (nome, r)
    r = Pagine.fai(p, {"azione": "imposta", "chiave": "notifiche", "valore": False, "_remoto": True})
    assert r == {"ok": False, "errore": "Questa si fa dal PC."}
    for chiave in ("tmdb_chiave", "cartella_media", "jellyfin_password", "web_pin", "web_sessioni"):
        r = Pagine.fai(p, {"azione": "imposta", "chiave": chiave, "valore": "x", "_remoto": True})
        assert r == {"ok": False, "errore": "Questa si fa dal PC."}, (chiave, r)
    return "telefono: azioni e impostazioni del PC rifiutate"

if __name__ == "__main__":
    print("OK", prova_server_solo_locale_e_chiave())
    print("OK", prova_telefono_solo_con_sessione_del_pin())
    print("OK", prova_origine_e_scadenza_sessione())
    print("OK", prova_elenco_azioni_dal_telefono())
    print("OK", prova_riassunto_credenziali_non_espone_segreti())
