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
    # Reconnect with the same cookie after access is revoked: neither a
    # cached page refresh nor a queued media action may reach the backend.
    server._sessione_ok = lambda cookie: (cookie or "") in sessioni_valide
    sessioni_valide.clear()
    prima_get, prima_post = list(chiamate), list(ricevuti)
    h.path = "/api/stato"
    h.do_GET()
    assert risposte[-1][0] == 403
    h.path = "/api/fai"
    corpo = b'{"azione":"riproduci"}'
    h.headers["Content-Length"] = str(len(corpo))
    h.rfile = io.BytesIO(corpo)
    h.do_POST()
    assert risposte[-1][0] == 403
    assert chiamate == prima_get and ricevuti == prima_post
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
        with patch("core.profili.id_attivo", return_value="principale"):
            assert server._sessione_ok("mc=" + token)
        with patch("core.profili.id_attivo", return_value="altro"):
            assert not server._sessione_ok("mc=" + token)
    with patch("core.ui_web.impostazioni.carica", return_value={"web_sessioni": {
        impronta: {"scadenza": time.time() - 1}}}):
        assert not server._sessione_ok("mc=" + token)
    with patch("core.ui_web.impostazioni.carica", return_value={"web_sessioni": {
        impronta: {"creato": "15/12/2026 12:00"}}}):
        assert not server._sessione_ok("mc=" + token)
    with patch("core.ui_web.impostazioni.carica", return_value={"web_sessioni": {
        impronta: {"scadenza": time.time() + 60, "profilo": "altro"}}}):
        with patch("core.profili.id_attivo", return_value="principale"):
            assert not server._sessione_ok("mc=" + token)
        with patch("core.profili.id_attivo", return_value="altro"):
            assert server._sessione_ok("mc=" + token)
    return "POST vincolati all'origine e sessioni con scadenza server-side"


def prova_elenco_azioni_dal_telefono():
    from core.ui_web_pagine import Pagine
    p = object.__new__(Pagine)
    assert {"consigli_scarta", "consigli_ripristina"} <= Pagine.DAL_TELEFONO
    assert "notifiche" not in Pagine.IMPOSTA_DAL_TELEFONO
    p._impostazioni = lambda q: {"tmdb_chiave": "segreto", "cartella_dati": "C:/dati",
                                  "cartella_media": "D:/film", "backup_cartella": "E:/backup",
                                  "backup_errore": "errore in C:/dati", "ntfy_nome": "topic-privato",
                                  "backup_tentativo": "15/12/2026", "versione": "1.7.14",
                                  "riposo": {"sonno": "notte", "azione": "spegni", "da": "23:00"}}
    remoto = Pagine.p_impostazioni(p, {"_remoto": True})
    # when the PC sleeps is decided on the PC: the phone only gets the "are you awake" choice
    assert remoto == {"backup_tentativo": "15/12/2026", "versione": "1.7.14", "riposo": {"sonno": "notte"}}
    for nome in ("backup_ripristina", "backup_ora", "esci", "installa_aggiornamento", "profilo_usa", "telefono_pin",
                 "profilo_attiva", "profilo_crea", "profilo_migra", "backup_ripristina_profilo",
                 "raccolta_destinazione", "raccolta_annulla", "raccolta_modo"):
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



def prova_login_e_revoca_non_si_sovrascrivono():
    from concurrent.futures import ThreadPoolExecutor, TimeoutError
    from core import impostazioni
    from core.ui_web_pagine import Pagine

    server = _server_pin()
    dati = {"web_pin": "123456", "web_sessioni": {"revocata": {"scadenza": time.time() + 600}}}
    login_in_scrittura = threading.Event()
    sblocca_login = threading.Event()
    revoca_avviata = threading.Event()

    def salva(chiave, valore):
        if "revocata" in valore:
            login_in_scrittura.set()
            assert sblocca_login.wait(5)
        dati[chiave] = valore

    def revoca():
        revoca_avviata.set()
        return Pagine.a_telefono_togli(None, {"id": "revocata"})

    with tempfile.TemporaryDirectory() as cartella, \
            patch("core.ui_web.android.cartella_dati", return_value=cartella), \
            patch.object(impostazioni, "carica", side_effect=lambda: dict(dati)), \
            patch.object(impostazioni, "imposta", side_effect=salva), ThreadPoolExecutor(2) as pool:
        login = pool.submit(server.accedi, "123456", "Telefono di prova")
        try:
            assert login_in_scrittura.wait(5)
            rimozione = pool.submit(revoca)
            assert revoca_avviata.wait(5)
            try:
                rimozione.result(timeout=0.1)
            except TimeoutError:
                pass
            else:
                raise AssertionError("La revoca ha terminato mentre il login stava ancora scrivendo")
        finally:
            sblocca_login.set()
        token, errore = login.result(timeout=5)
        assert not errore and rimozione.result(timeout=5)["ok"]
    assert set(dati["web_sessioni"]) == {hashlib.sha256(token.encode()).hexdigest()}
    return "login e revoca concorrenti conservano soltanto la nuova sessione"


def _server_pin():
    from core.ui_web import Server
    server = object.__new__(Server)
    server._pin_lock = threading.RLock()
    return server


def prova_backoff_pin_per_ip_persistente():
    """2 errori concessi, poi attese 1/2/5/15 minuti per IP; il blocco sopravvive al riavvio; il PIN giusto azzera."""
    server = _server_pin()
    ip1, ip2 = "192.0.2.10", "192.0.2.11"
    with tempfile.TemporaryDirectory() as cartella, \
            patch("core.ui_web.android.cartella_dati", return_value=cartella), \
            patch("core.ui_web.impostazioni.carica", return_value={"web_pin": "123456"}), \
            patch("core.ui_web.impostazioni.imposta"):
        ora = [1000.0]
        with patch("core.ui_web.time.time", side_effect=lambda: ora[0]):
            # un errore di battitura non chiude fuori: i primi due errori non bloccano
            for _ in range(2):
                assert server.accedi("errato", "t", ip1) == (None, "PIN sbagliato.")
            attese = []
            for _ in range(5):   # 3°, 4°, 5°, 6°, 7° errore: ogni volta aspetto la fine del blocco
                assert server.accedi("errato", "t", ip1) == (None, "PIN sbagliato.")
                tok, errore = server.accedi("123456", "t", ip1)   # anche il PIN giusto è rifiutato durante il blocco
                assert tok is None and errore.startswith("Troppi tentativi"), errore
                attese.append(errore.split("fra ")[1])
                bloccato = server._carica_tentativi_pin()[hashlib.sha256(ip1.encode()).hexdigest()]["bloccato_fino"]
                ora[0] = bloccato + 1
            assert attese == ["1 minuto.", "2 minuti.", "5 minuti.", "15 minuti.", "15 minuti."], attese
            # un altro IP non è toccato dal blocco del primo
            tok, errore = server.accedi("123456", "t", ip2)
            assert tok and not errore
            # blocco attivo, poi «riavvio»: un server nuovo legge lo stesso blocco dal disco
            assert server.accedi("errato", "t", ip1) == (None, "PIN sbagliato.")
            riavviato = _server_pin()
            tok, errore = riavviato.accedi("123456", "t", ip1)
            assert tok is None and "15 minuti" in errore, errore
            ora[0] += 901
            tok, errore = riavviato.accedi("123456", "t", ip1)
            assert tok and not errore
            assert riavviato._carica_tentativi_pin() == {}   # il PIN giusto azzera il contatore
            with open(riavviato._file_tentativi_pin(), encoding="utf-8") as f:
                contenuto = f.read()
            assert "192.0.2." not in contenuto and "123456" not in contenuto
    return "PIN: 2 errori concessi, poi 1/2/5/15 minuti per IP, blocco persistente al riavvio, reset col PIN giusto"


def prova_pin_dimentica_ripulisce_e_sopravvive_al_file_rovinato():
    server = _server_pin()
    with tempfile.TemporaryDirectory() as cartella, \
            patch("core.ui_web.android.cartella_dati", return_value=cartella), \
            patch("core.ui_web.impostazioni.carica", return_value={"web_pin": "123456"}), \
            patch("core.ui_web.impostazioni.imposta"):
        ora = [5000.0]
        with patch("core.ui_web.time.time", side_effect=lambda: ora[0]):
            for _ in range(2):
                server.accedi("errato", "t", "10.0.0.1")
            for i in range(50):   # tanti dispositivi che sbagliano una volta sola
                server.accedi("errato", "t", f"10.0.1.{i}")
            assert len(server._carica_tentativi_pin()) == 51
            # dopo un giorno senza errori: chi aveva sbagliato riparte da zero e il file torna piccolo
            ora[0] += 24 * 3600 + 1
            assert server.accedi("errato", "t", "10.0.0.1") == (None, "PIN sbagliato.")
            assert server.accedi("errato", "t", "10.0.0.1") == (None, "PIN sbagliato.")   # 2° errore del nuovo giro
            assert len(server._carica_tentativi_pin()) == 1
            # file rovinato: messo da parte, il telefono può ancora entrare (prima restava fuori per sempre)
            with open(server._file_tentativi_pin(), "w", encoding="utf-8") as f:
                f.write("{rotto")
            tok, errore = server.accedi("123456", "t", "10.0.0.2")
            assert tok and not errore, errore
            assert os.path.exists(server._file_tentativi_pin() + ".corrotto")
            with open(server._file_tentativi_pin(), "w", encoding="utf-8") as f:
                f.write("[1, 2]")   # JSON valido ma del tipo sbagliato
            tok, errore = server.accedi("123456", "t", "10.0.0.2")
            assert tok and not errore, errore
    return "PIN: contatore dimenticato dopo 24 ore, file che non cresce, file rovinato messo da parte"


def prova_pin_accessi_contemporanei():
    """Molti tentativi insieme (server a thread): nessun errore perso, file sempre leggibile."""
    server = _server_pin()
    with tempfile.TemporaryDirectory() as cartella, \
            patch("core.ui_web.android.cartella_dati", return_value=cartella), \
            patch("core.ui_web.impostazioni.carica", return_value={"web_pin": "123456"}), \
            patch("core.ui_web.impostazioni.imposta"):
        risposte = []
        def prova(i):
            risposte.append(server.accedi("errato", "t", f"10.9.{i % 4}.1"))
        fili = [threading.Thread(target=prova, args=(i,)) for i in range(40)]
        for f in fili:
            f.start()
        for f in fili:
            f.join()
        dati = server._carica_tentativi_pin()
        # ogni IP: 10 tentativi; dopo il 3° errore è bloccato, quindi 3 contati e 7 rifiutati senza controllo
        assert len(dati) == 4 and all(v["conteggio"] == 3 for v in dati.values()), dati
        assert sum(1 for r in risposte if r == (None, "PIN sbagliato.")) == 12
        assert not any(r[1] == "Accesso temporaneamente non disponibile." for r in risposte)
    return "PIN: 40 tentativi contemporanei contati giusti, file integro"


def prova_percorsi_dal_telefono_e_ritorno():
    """Un percorso del PC arriva al telefono come segnaposto; rimandato, l'azione riceve il percorso vero.
    Un segnaposto inventato non diventa un percorso. Gli URL restano intatti."""
    from core.ui_web_pagine import Pagine
    p = object.__new__(Pagine)
    sorgente = "D:\\Download\\Death Note\\Death Note - 01.mkv"
    p.p_finta = lambda q: {"dubbi": [{"sorgente": sorgente, "rel": "Death Note - 01.mkv"}],
                           "immagine": "https://image.tmdb.org/t/p/w500/x.jpg", "disco": "C:\\",
                           "errore": "PermissionError: 'C:\\Users\\Mario Rossi\\AppData\\db.sqlite'"}
    d = Pagine.pagina(p, "finta", {"_remoto": ["1"]})
    segnaposto = d["dubbi"][0]["sorgente"]
    assert "Download" not in repr(d) and "Mario" not in repr(d) and "Rossi" not in repr(d), d
    assert segnaposto.startswith("…\\Death Note - 01.mkv #"), segnaposto
    assert d["immagine"] == "https://image.tmdb.org/t/p/w500/x.jpg" and d["disco"] == "C:\\", d
    ricevuto = []
    p.a_finta = lambda c: ricevuto.append(c.get("sorgente")) or {"ok": True, "fatto": c.get("sorgente")}
    Pagine.DAL_TELEFONO = Pagine.DAL_TELEFONO | {"finta"}
    try:
        r = Pagine.fai(p, {"azione": "finta", "sorgente": segnaposto, "_remoto": True})
        assert ricevuto[-1] == sorgente, ricevuto
        assert r["fatto"] == segnaposto   # e la risposta torna di nuovo coperta
        non_valido = "…\\x #0000000000"
        prima = len(ricevuto)
        r = Pagine.fai(p, {"azione": "finta", "dettagli": {"sorgente": ["percorso: " + non_valido]}, "_remoto": True})
        assert r == {"ok": False, "errore": "La pagina è vecchia (MyCinema sul PC è stato riavviato): aggiornala e riprova."}, r
        assert len(ricevuto) == prima, ricevuto                 # l'azione non deve partire

        # il caso reale più comune: la Raccolta rimanda il segnaposto da solo, ma il PC è stato riavviato
        prima = len(ricevuto)
        r = Pagine.fai(p, {"azione": "finta", "sorgente": non_valido, "_remoto": True})
        assert r["ok"] is False and "La pagina è vecchia" in r["errore"], r
        assert len(ricevuto) == prima, ricevuto
        # un segnaposto VALIDO ma dentro altro testo non si può ritradurre: bloccato anche lui
        r = Pagine.fai(p, {"azione": "finta", "sorgente": "vedi " + segnaposto, "_remoto": True})
        assert r["ok"] is False and "La pagina è vecchia" in r["errore"], r
        assert len(ricevuto) == prima, ricevuto
        # dal PC (non remoto) nessun controllo: lì i segnaposto non esistono
        Pagine.fai(p, {"azione": "finta", "sorgente": non_valido})
        assert ricevuto[-1] == non_valido

        normale = "…testo normale"
        r = Pagine.fai(p, {"azione": "finta", "sorgente": normale, "_remoto": True})
        assert r["ok"] and ricevuto[-1] == normale, (r, ricevuto)
    finally:
        Pagine.DAL_TELEFONO = Pagine.DAL_TELEFONO - {"finta"}
    return "telefono: percorsi come segnaposto, ritradotti solo se dati dal PC; URL e dischi intatti"


def prova_tutte_le_pagine_remote_senza_dati_trappola():
    """Solo il dispatcher: ogni nome p_* passa dalla pulizia. Le pagine VERE si provano in foto_web.py."""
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



def prova_html_e_js_serviti_senza_segreti_jellyfin():
    """Le risposte statiche HTML/JS non incorporano token, identificativi o indirizzi Jellyfin."""
    from core.ui_web import cartella_web
    server = object.__new__(Server)
    server.app = server.dati = server.pagine = object()
    server.chiave = "chiave-locale-test"
    server.httpd = server.httpd_tel = server._thread_server = None
    server.porta = server.finestra = None
    creati = []
    def crea(indirizzo, gestore):
        finto = ServerFinto(indirizzo, gestore)
        creati.append(finto)
        return finto
    with patch("core.ui_web.ThreadingHTTPServer", side_effect=crea):
        server.avvia()
    gestore = server._gestore
    h = gestore.__new__(gestore)
    risposte = []
    h._manda = lambda codice, corpo, tipo="application/json", cache=None: risposte.append((codice, corpo, tipo))
    with patch("core.ui_web.cartella_web", return_value=cartella_web()):
        for percorso in ("/index.html", "/app.js", "/pagine.js", "/sw.js", "/vendor/hls.min.js"):
            risposte.clear()
            h._statico(percorso)
            assert risposte and risposte[0][0] == 200, percorso
            corpo = risposte[0][1]
            testo = corpo.decode("utf-8") if isinstance(corpo, bytes) else str(corpo)
            for segreto in ("TOKEN-JELLYFIN-TRAPPOLA", "ID-JELLYFIN-TRAPPOLA",
                            "127.0.0.1:8096", "api_key=", "X-Emby-Token",
                            "C:\\\\Users\\\\Privato", "/Videos/"):
                assert segreto not in testo, (percorso, segreto)
    server.chiudi()
    return "HTML e JS statici serviti senza token, ID, host o percorsi Jellyfin"


def prova_proxy_tailscale_fidato_solo_su_loopback_telefono():
    """PIN remoto resta legato al server; gli header proxy sono fidati solo dal loopback di httpd_tel."""
    server = object.__new__(Server)
    server.app = server.dati = server.pagine = object()
    server.chiave = "chiave"
    server.httpd = server._thread_server = server.porta = server.finestra = server.httpd_tel = None
    with patch("core.ui_web.ThreadingHTTPServer", side_effect=lambda indirizzo, gestore: ServerFinto(indirizzo, gestore)), \
            patch("core.ui_web.impostazioni.carica", return_value={}):
        server.avvia()
    gestore = server._gestore
    proxy = type("ProxyTelefono", (), {"remoto": True})()
    server.httpd_tel = proxy
    h = gestore.__new__(gestore)
    h.server = proxy
    h.client_address = ("127.0.0.1", 443)
    h.headers = {"X-Forwarded-For": "100.101.102.103", "Tailscale-User-Login": "utente@example.test",
                 "X-Forwarded-Proto": "https"}
    assert h.remoto                         # 127.0.0.1 non trasforma la richiesta in locale
    assert h._proxy_locale()
    server._sessione_ok = lambda cookie: cookie == "mc=sessione-valida"
    assert not h._ok({"t": "chiave"})          # anche dietro il proxy il PIN/sessione resta obbligatorio
    h.headers["Cookie"] = "mc=sessione-valida"
    assert h._ok({})
    h.headers.pop("Cookie")
    assert h._ip_pin() == "100.101.102.103|tailscale:utente@example.test"
    assert h._https_proxy()
    h.headers = {"X-Forwarded-For": "100.101.102.103", "X-Forwarded-Proto": "https"}
    assert h._ip_pin() == "100.101.102.103"

    # Un header falsificato da un client LAN viene ignorato, anche se il server è quello del telefono.
    h.client_address = ("192.168.1.50", 50000)
    h.headers = {"X-Forwarded-For": "1.2.3.4", "Tailscale-User-Login": "falso@example.test",
                 "X-Forwarded-Proto": "https"}
    assert not h._proxy_locale()
    assert h._ip_pin() == "192.168.1.50"
    assert not h._https_proxy()

    # Il flag remoto dipende dal server in ascolto e non dall'indirizzo IP del peer.
    locale = type("ServerLocale", (), {"remoto": False})()
    h.server = locale
    h.client_address = ("127.0.0.1", 50001)
    assert not h.remoto

    # Host e Origin HTTPS devono coincidere; il nome MagicDNS è ammesso.
    h.server = proxy
    h.client_address = ("127.0.0.1", 443)
    h.headers = {"Origin": "https://my-pc.example.ts.net", "Host": "my-pc.example.ts.net"}
    assert h._origine_ok()

    # La sessione ottenuta via proxy HTTPS riceve Secure; la stessa intestazione falsificata dalla LAN no.
    inviati = []
    server.accedi = lambda pin, nome, ip, modo="": ("token-test", None)
    h.path = "/api/accedi"
    h.headers.update({"Content-Length": "13", "User-Agent": "Chrome", "X-Forwarded-Proto": "https"})
    h.rfile = io.BytesIO(b'{"pin":"123"}')
    h.wfile = io.BytesIO()
    h.send_response = lambda codice: inviati.append(("status", codice))
    h.send_header = lambda nome, valore: inviati.append((nome, valore))
    h.end_headers = lambda: None
    h.do_POST()
    cookie = next(v for k, v in inviati if k == "Set-Cookie")
    assert "; Secure" in cookie
    h.client_address = ("192.168.1.50", 50000)
    inviati.clear()
    h.rfile = io.BytesIO(b'{"pin":"123"}')
    h.wfile = io.BytesIO()
    h.do_POST()
    cookie = next(v for k, v in inviati if k == "Set-Cookie")
    assert "; Secure" not in cookie
    server.chiudi()
    return "PIN remoto via loopback, header proxy non falsificabili dalla LAN, Origin ts.net e cookie Secure"


def prova_quarantena_solo_dal_pc_e_voce_mostrata():
    """Quarantena dal desktop web: mai dal telefono, conferma esplicita e identità intera oltre 2^53."""
    import json
    from core import pulizia_visti
    from core.ui_web_pagine import Pagine
    p = object.__new__(Pagine)
    identita = (3, 2 ** 63 + 1, 7, 1766422800123456789, 1766422800123456791)
    verificata = {"cartella": "D:/media/.mycinema-quarantena-a", "origine": "D:/media/film.mkv",
                  "dimensione": 7, "identita": identita, "verificata": True}
    irrisolta = {"cartella": "D:/media/.mycinema-quarantena-b", "verificata": False}
    assert not {"quarantena_elenco", "quarantena_voce"} & Pagine.DAL_TELEFONO
    with patch("core.ui_web_pagine.cartella_media", return_value="D:/media"), \
         patch.object(pulizia_visti, "inventario_quarantena_windows", return_value=[verificata, irrisolta]) as inventario, \
         patch.object(pulizia_visti, "recupera_quarantena_windows") as recupera, \
         patch.object(pulizia_visti, "svuota_voce_quarantena_windows", return_value=7) as svuota:
        for azione in ("quarantena_elenco", "quarantena_voce"):
            assert not Pagine.fai(p, {"azione": azione, "_remoto": True})["ok"]
            assert not getattr(p, "a_" + azione)({"_remoto": True})["ok"]   # seconda barriera nel gestore
        inventario.assert_not_called()
        elenco = json.loads(json.dumps(Pagine.fai(p, {"azione": "quarantena_elenco"})))
        assert elenco["ok"] and [v["verificata"] for v in elenco["voci"]] == [True, False]
        voce = elenco["voci"][0]
        assert voce["identita"] == [str(x) for x in identita]
        richiesta = {"azione": "quarantena_voce", "operazione": "elimina", "conferma": True,
                     **{k: voce[k] for k in ("cartella", "origine", "identita")}}
        vicina = [str(x) for x in identita[:3]] + [str(identita[3] + 1), str(identita[4])]
        for modifica in ({"conferma": False}, {"conferma": 1}, {"conferma": None}, {"operazione": "svuota"},
                         {"operazione": None}, {"cartella": irrisolta["cartella"]}, {"cartella": "D:/altro"},
                         {"origine": "D:/media/altro.mkv"}, {"identita": vicina}, {"identita": []},
                         {"identita": list(identita)}):
            assert not Pagine.fai(p, dict(richiesta, **modifica))["ok"], modifica
        recupera.assert_not_called()
        svuota.assert_not_called()
        attesa = (verificata["origine"], identita)
        assert Pagine.fai(p, richiesta)["ok"]
        svuota.assert_called_once_with(verificata["cartella"], conferma=True, attesa=attesa)
        recupera.assert_not_called()
        assert Pagine.fai(p, dict(richiesta, operazione="ripristina"))["ok"]
        recupera.assert_called_once_with(verificata["cartella"], attesa=attesa)
        svuota.side_effect = OSError("D:/segreto cambiato")
        r = Pagine.fai(p, richiesta)
        assert not r["ok"] and "segreto" not in r["errore"]
    return "quarantena: solo dal PC, solo la voce mostrata e confermata"


def prova_scelta_manuale_non_cambia_pulizia_automatica():
    """Eliminare a mano senza Cestino non deve rendere definitiva anche la pulizia automatica."""
    from core import pulizia_visti
    from core.ui_web_pagine import Pagine
    p = object.__new__(Pagine)
    p._job = lambda chiave, titolo, fn, poi=None: {"ok": True}
    with patch("core.ui_web_pagine.cartella_media", return_value="D:/media"), \
         patch.object(pulizia_visti, "candidati", return_value=[]), \
         patch("core.ui_web_pagine.impostazioni.imposta") as imposta:
        for scelta in (True, False):
            assert Pagine.fai(p, {"azione": "pulizia_cancella", "percorsi": [], "cestino": scelta})["ok"]
        imposta.assert_not_called()
    return "pulizia manuale: preferenza automatica invariata"


if __name__ == "__main__":
    print("OK", prova_quarantena_solo_dal_pc_e_voce_mostrata())
    print("OK", prova_scelta_manuale_non_cambia_pulizia_automatica())
    print("OK", prova_html_e_js_serviti_senza_segreti_jellyfin())
    print("OK", prova_proxy_tailscale_fidato_solo_su_loopback_telefono())
    print("OK", prova_server_solo_locale_e_chiave())
    print("OK", prova_telefono_solo_con_sessione_del_pin())
    print("OK", prova_origine_e_scadenza_sessione())
    print("OK", prova_elenco_azioni_dal_telefono())
    print("OK", prova_riassunto_credenziali_non_espone_segreti())
    print("OK", prova_pagine_remote_senza_segreti_ne_percorsi())
    print("OK", prova_accesso_ripulisce_sessioni_scadute())
    print("OK", prova_login_e_revoca_non_si_sovrascrivono())
    print("OK", prova_backoff_pin_per_ip_persistente())
    print("OK", prova_pin_dimentica_ripulisce_e_sopravvive_al_file_rovinato())
    print("OK", prova_pin_accessi_contemporanei())
    print("OK", prova_percorsi_dal_telefono_e_ritorno())
    print("OK", prova_tutte_le_pagine_remote_senza_dati_trappola())
