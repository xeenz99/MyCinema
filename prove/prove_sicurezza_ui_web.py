"""Prove di sicurezza del server web locale: loopback e chiave segreta."""
import hashlib
import io
import os
import sys
import tempfile
import threading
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
    h.headers = {"Origin": "https://telefono.local", "Host": "telefono.local"}   # se un giorno ci sarà HTTPS
    assert h._origine_ok()
    h.headers = {"Origin": "http://telefono.local:47672", "Host": "telefono.local"}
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


def prova_pagine_remote_senza_segreti_ne_percorsi():
    """Ogni pagina e risposta verso il telefono passa da ripulisci_remoto: niente chiavi, PIN o percorsi del PC."""
    from core.ui_web_pagine import Pagine
    p = object.__new__(Pagine)
    p.p_finta = lambda q: {"os_utente": "mario", "os_chiave": "chiave-os", "pin": "123456",
                           "voci": [{"titolo": "Dune", "token": "t", "errore": "file in uso: C:\\Users\\x\\db.sqlite"}],
                           "errore": "GET /3/search?api_key=segreto&query=x non riuscito"}
    locale = Pagine.pagina(p, "finta", {})
    assert locale["os_chiave"] == "chiave-os" and locale["pin"] == "123456"   # sul PC non cambia nulla
    remoto = Pagine.pagina(p, "finta", {"_remoto": ["1"]})
    testo = repr(remoto)
    for segreto in ("chiave-os", "123456", "'token'", "C:\\", "Users", "api_key=segreto"):
        assert segreto not in testo, (segreto, remoto)
    assert remoto["os_utente"] == "mario" and remoto["voci"][0]["titolo"] == "Dune"
    p.a_finta = lambda c: {"ok": False, "errore": "manca F:\\Film\\Dune.mkv"}
    Pagine.DAL_TELEFONO = Pagine.DAL_TELEFONO | {"finta"}
    try:
        assert "Film" not in Pagine.fai(p, {"azione": "finta", "_remoto": True})["errore"]
        assert "F:\\Film" in Pagine.fai(p, {"azione": "finta"})["errore"]
    finally:
        Pagine.DAL_TELEFONO = Pagine.DAL_TELEFONO - {"finta"}
    assert "uscite_extra" in Pagine.IMPOSTA_DAL_TELEFONO   # lo switch «Consigli uscite» funziona anche dal telefono
    return "telefono: pagine e risposte senza segreti né percorsi"


def prova_accesso_ripulisce_sessioni_scadute():
    """Al login le sessioni scadute o senza scadenza escono dal file (e dall'elenco dispositivi)."""
    server = object.__new__(Server)
    server._tentativi = []
    salvate = {}
    dati = {"web_pin": "123456", "web_sessioni": {
        "vecchia": {"creato": "01/01/2026 10:00"}, "scaduta": {"scadenza": time.time() - 5},
        "rotta": {"scadenza": "non-un-numero"}, "buona": {"scadenza": time.time() + 600}}}
    with tempfile.TemporaryDirectory() as cartella, \
            patch("core.ui_web.android.cartella_dati", return_value=cartella), \
            patch("core.ui_web.impostazioni.carica", return_value=dati), \
            patch("core.ui_web.impostazioni.imposta", side_effect=lambda k, v: salvate.__setitem__(k, v)):
        tok, errore = server.accedi("123456", "S24")
        assert tok and not errore
        assert not server._sessione_ok("mc=x")   # scadenza illeggibile: nessuna eccezione, solo «no»
    rimaste = salvate["web_sessioni"]
    assert set(rimaste) == {"buona", hashlib.sha256(tok.encode()).hexdigest()}, rimaste
    return "login: sessioni scadute e vecchie tolte"



def prova_backoff_pin_per_ip_persistente():
    """Il blocco è indipendente per IP, cresce e sopravvive alla ricreazione del server."""
    from core.ui_web import Server
    server = object.__new__(Server)
    server._pin_lock = threading.RLock()
    with tempfile.TemporaryDirectory() as cartella, \
            patch("core.ui_web.android.cartella_dati", return_value=cartella), \
            patch("core.ui_web.impostazioni.carica", return_value={"web_pin": "123456"}), \
            patch("core.ui_web.impostazioni.imposta"), \
            patch("core.ui_web.time.time", return_value=1000):
        tok, errore = server.accedi("errato", "telefono", "192.0.2.10")
        assert tok is None and errore == "PIN sbagliato."
        # Il primo errore blocca per 1 minuto; un secondo tentativo immediato è rifiutato.
        tok, errore = server.accedi("123456", "telefono", "192.0.2.10")
        assert tok is None and "1 minuti" in errore
        # Un altro IP mantiene un contatore indipendente.
        tok, errore = server.accedi("errato", "telefono", "192.0.2.11")
        assert tok is None and errore == "PIN sbagliato."
        with patch("core.ui_web.time.time", return_value=1060):
            tok, errore = server.accedi("errato", "telefono", "192.0.2.10")
            assert tok is None and errore == "PIN sbagliato."
        # Simula il riavvio: il nuovo oggetto rilegge il blocco persistito su disco.
        riavviato = object.__new__(Server)
        riavviato._pin_lock = threading.RLock()
        with patch("core.ui_web.time.time", return_value=1061):
            tok, errore = riavviato.accedi("123456", "telefono", "192.0.2.10")
            assert tok is None and "2 minuti" in errore
            # PIN corretto da un IP non bloccato azzera il suo contatore.
            tok, errore = riavviato.accedi("123456", "telefono", "192.0.2.11")
            assert tok and not errore
            dati = riavviato._carica_tentativi_pin()
            hash_ip2 = __import__("hashlib").sha256(b"192.0.2.11").hexdigest()
            assert hash_ip2 not in dati
        # Terzo e quarto errore portano rispettivamente a 5 e 15 minuti.
        with patch("core.ui_web.time.time", return_value=1180):
            tok, errore = riavviato.accedi("errato", "telefono", "192.0.2.10")
            assert tok is None and errore == "PIN sbagliato."
        with patch("core.ui_web.time.time", return_value=1480):
            tok, errore = riavviato.accedi("errato", "telefono", "192.0.2.10")
            assert tok is None and errore == "PIN sbagliato."
        with patch("core.ui_web.time.time", return_value=1481):
            tok, errore = riavviato.accedi("123456", "telefono", "192.0.2.10")
            assert tok is None and "15 minuti" in errore
        # Scaduto anche il quarto backoff, il PIN corretto azzera il contatore.
        with patch("core.ui_web.time.time", return_value=2380):
            tok, errore = riavviato.accedi("123456", "telefono", "192.0.2.10")
            assert tok and not errore
            hash_ip1 = __import__("hashlib").sha256(b"192.0.2.10").hexdigest()
            assert hash_ip1 not in riavviato._carica_tentativi_pin()
        # Il file non deve contenere indirizzi IP, PIN o nomi dei dispositivi.
        with open(riavviato._file_tentativi_pin(), encoding="utf-8") as f:
            contenuto = f.read()
        assert "192.0.2." not in contenuto and "123456" not in contenuto and "telefono" not in contenuto
    return "PIN: IP indipendenti, attese 1/2/5/15 minuti, blocco persistente al riavvio e reset con PIN corretto"




def prova_tutte_le_pagine_remote_senza_dati_trappola():
    """Passa dal dispatcher ogni pagina p_* con risposte finte e verifica la pulizia ricorsiva."""
    from core.ui_web_pagine import Pagine
    p = object.__new__(Pagine)
    trappola = {
        "os_utente": "utente-di-prova",
        "os_chiave": "chiave-trappola",
        "password": "password-trappola",
        "voci": [{"titolo": "Dune", "percorso": "C:\\TRAPPOLA\\film.mkv",
                  "token": "token-trappola", "nota": "richiesta api_key=chiave-trappola"}],
        "dettagli": {"errore": "File non accessibile: D:\\TRAPPOLA\\privato.db"},
    }
    nomi = sorted(nome for nome in dir(Pagine) if nome.startswith("p_") and callable(getattr(Pagine, nome)))
    assert nomi, "Non sono state trovate pagine p_*"
    for nome in nomi:
        # Ogni handler viene instradato dal dispatcher reale, mentre i dati dipendenti dal PC restano finti.
        setattr(p, nome, lambda q, _nome=nome: dict(trappola, pagina=_nome))
        risposta = Pagine.pagina(p, nome[2:], {"_remoto": True})
        testo = repr(risposta)
        for segreto in ("chiave-trappola", "password-trappola", "token-trappola", "TRAPPOLA", "privato.db"):
            assert segreto not in testo, (nome, segreto, risposta)
        assert risposta["os_utente"] == "utente-di-prova"
        assert risposta["voci"][0]["titolo"] == "Dune"
    return f"telefono: {len(nomi)} dispatcher p_* verificati con dati finti, nessun segreto o percorso"


if __name__ == "__main__":
    print("OK", prova_server_solo_locale_e_chiave())
    print("OK", prova_telefono_solo_con_sessione_del_pin())
    print("OK", prova_origine_e_scadenza_sessione())
    print("OK", prova_elenco_azioni_dal_telefono())
    print("OK", prova_riassunto_credenziali_non_espone_segreti())
    print("OK", prova_pagine_remote_senza_segreti_ne_percorsi())
    print("OK", prova_accesso_ripulisce_sessioni_scadute())
    print("OK", prova_backoff_pin_per_ip_persistente())
    print("OK", prova_tutte_le_pagine_remote_senza_dati_trappola())
