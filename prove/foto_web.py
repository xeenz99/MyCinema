"""Schermate della nuova grafica (prova su GitHub): una libreria finta, il server interno e Edge senza finestra
che fotografa ogni pagina. Uso: python prove/foto_web.py cartella_uscita"""
import atexit
import glob
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
USCITA = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "schermate_web")
os.makedirs(USCITA, exist_ok=True)
PARTE = os.environ.get("MYCINEMA_PARTE_WEB", "tutto")
from prove.unisci_foto_web import GRUPPI_SCHERMATE, PARTI_SCHERMATE, verifica_gruppo_schermate, GRUPPI_RESPONSIVE, verifica_gruppo_responsive  # noqa: E402
# One mandatory CI part runs several page groups after a single setup.
ATTIVI = frozenset(PARTI_SCHERMATE.get(PARTE, (PARTE,)))
GRUPPI = tuple(g for g in GRUPPI_SCHERMATE if g in ATTIVI)
RESP_GROUP = PARTE.removeprefix("responsive-") if PARTE.startswith("responsive-") else None
if RESP_GROUP is not None and RESP_GROUP not in GRUPPI_RESPONSIVE:
    raise SystemExit("Gruppo responsive non valido")
if PARTE not in ("tutto", "schermate", "390", "412", "player", "pagine", "native", "mutation-collection") and not GRUPPI and RESP_GROUP is None:
    raise SystemExit("Parte delle prove web non valida")
FOTO = PARTE in ("tutto", "schermate", "pagine")
def foto_gruppo(nome):
    return FOTO or any(nome in GRUPPI_SCHERMATE[g] for g in GRUPPI)

FOTO_NATIVE = FOTO or "native" in ATTIVI
FOTO_PLAYER = PARTE in ("tutto", "schermate") or "player" in ATTIVI
MISURE_PLAYER = PARTE in ("tutto", "390", "player")
INIZIO_PROVE = time.monotonic()
MISURE = PARTE in ("tutto", "390", "412") or RESP_GROUP is not None
MISURE_390 = PARTE in ("tutto", "390")
RAPPORTO = "risposte.json" if PARTE == "tutto" else f"risposte-{PARTE}.json"
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()


ATTESA_IMPOSTAZIONI = """new Promise(ok => {
  const scad=Date.now()+25000;
  (function attesa(){ if(document.querySelector('.impostazioni-menu') &&
     document.querySelector('#b-bk-ora')) return ok(true);
     if(Date.now()>scad) return ok(false); setTimeout(attesa,100); })();
})"""

def attendi_documento_misura(browser, url, *, report=False, secondi=60):
    """Wait for the requested document, never a result left by the preceding page."""
    atteso = json.dumps(url)
    codice = f"return location.href === new URL({atteso}).href && " + (
        "(document.getElementById('misura')?.textContent || '')" if report
        else "document.readyState === 'complete'")
    limite = time.monotonic() + secondi
    while time.monotonic() < limite:
        try:
            esito = browser.js(codice)
            if esito:
                return esito
        except RuntimeError:
            pass  # execution context can disappear during navigation
        time.sleep(.1)
    return None


def naviga_documento_misura(browser, url, nome):
    risposta = browser.comando("Page.navigate", url=url)
    if risposta.get("errorText"):
        # The URL contains a temporary fixture credential; never log it.
        errore = risposta["errorText"]
        codice = errore if re.fullmatch(r"net::ERR_[A-Z0-9_]+", errore) else "errore di navigazione"
        raise SystemExit(f"Navigazione responsive non riuscita ({nome}): {codice}")


def diagnostica_misura(browser, url):
    try:
        return browser.js("const f=document.querySelector('iframe'); "
            "let interno=null; try { interno=f?.contentDocument; } catch {} "
            f"return {{documentoAtteso:location.href===new URL({json.dumps(url)}).href,"
            " statoDocumento:document.readyState, appScript:!!document.querySelector('script[src=\"/app.js\"]'),"
            " iframe:!!f, statoIframe:interno?.readyState || null,"
            " faseIframe:interno?.documentElement?.dataset.misuraFase || null,"
            " misuraIframe:!!interno?.querySelector('#misura'), misura:!!document.querySelector('#misura')};")
    except RuntimeError:
        return {"documentoAccessibile": False}


def verifica_screenshot(percorso, nome):
    """Controlla che la cattura esista, non sia vuota e sia un PNG leggibile."""
    if not os.path.isfile(percorso) or os.path.getsize(percorso) < 1024:
        raise SystemExit(f"Screenshot mancante o vuoto: {nome}")
    from PIL import Image
    try:
        with Image.open(percorso) as immagine:
            immagine.verify()
    except Exception as exc:
        raise SystemExit(f"Screenshot non valido per {nome}: {exc}") from exc

from core import impostazioni, media, ui_web, visti  # noqa: E402
from prove.unisci_foto_web import errori_controlli_raggiungibili, errori_controlli_impostazioni, errori_controlli_genere, verifica_schermate_js, verifica_player_js  # noqa: E402

# libreria finta (i nomi veri servono per trovare locandine ed episodi online)
cart = tempfile.mkdtemp()
file = []
for nome, stagioni in (("Breaking Bad", {1: 7, 2: 4}), ("Dark", {1: 10}), ("The Office", {1: 6}),
                       ("Stranger Things", {1: 8}), ("Chernobyl", {1: 5})):
    for st, n in stagioni.items():
        for ep in range(1, n + 1):
            file.append(f"Serie TV/{nome}/Stagione {st:02d}/{nome} - S{st:02d}E{ep:02d}.mkv")
for nome in ("Frieren", "Spy x Family"):
    for ep in range(1, 7):
        file.append(f"Anime/{nome}/Stagione 01/{nome} - S01E{ep:02d}.mkv")
for t in ("Inception (2010)", "Interstellar (2014)", "Dune (2021)", "Oppenheimer (2023)", "Arrival (2016)"):
    file.append(f"Film/{t}.mkv")
for rel in file:
    p = os.path.join(cart, *rel.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "wb").close()
impostazioni.imposta("cartella_media", cart)
impostazioni.imposta("backup_cartella", tempfile.mkdtemp())   # the default would be the root of the real disk
for ep in (1, 2, 3, 4):
    visti.segna("Breaking Bad", 1, ep, True)
for ep in range(1, 11):
    visti.segna("Dark", 1, ep, True)
visti.segna_film("Inception", True, 2010)
visti.segna_film("Seguito che non hai", True, 2019)  # visto ma non più sul PC (saga della ricerca)
for ep in range(1, 7):   # serie vista e poi cancellata: deve restare in «Serie TV» come «Non più sul PC»
    visti.segna("Lost", 1, ep, True)
visti.segna("Cowboy Bebop", 1, 1, True)
from core import archivio  # noqa: E402
archivio.salva({"serie": {"lost": {"tipo": "serie", "titolo": "Lost", "anno": "2004", "immagine": None, "voto": 7.9,
                                   "trama": "Sopravvissuti su un'isola misteriosa.", "totale": 6, "tmdb": 4607}},
                "film": {}, "non_trovati": []})


class Finta:
    """Quanto basta dell'app per il server: after() esegue subito."""
    icona = None
    guardando = False
    osservatore_raccolta = None

    def after(self, ms, fn=None):
        if fn:
            threading.Timer(ms / 1000, fn).start()

    def notifica(self, *a):
        pass

    def controlla_aggiornamenti(self, manuale=False):
        pass


class ArchivioFinto:
    in_corso = False
    errore = ""

    def __init__(self):
        self.analisi, self.film = media.analizza_libreria(cart)
        from core import riprese
        ora = time.time()   # two episodes left half way
        riprese.registra([dict(self._episodio(s, 1, n), posizione_s=p - 60 + t, durata_s=2820, quando=ora - d - 60 + t) for s, n, p, d in
                          (("Breaking Bad", 5, 1140, 60), ("Stranger Things", 1, 420, 120)) for t in range(0, 61, 10)], "TV")

    def _episodio(self, nome, st, ep):
        s = next(x for x in self.analisi if x["nome"] == nome)
        return {"tipo": "episodio", "serie": nome, "stagione": st, "episodio": ep, "titolo": "", "percorso": s["locale"].get(st, {}).get(ep, "")}

    def carica(self, forza=False):
        pass

    def dopo_segna(self, tranne=None):
        media.applica_visti(self.analisi)


app = Finta()
app.archivio_media = ArchivioFinto()
# uscite finte (la libreria di prova non va online)
import datetime as _dt  # noqa: E402
_oggi = _dt.date.today()
for _s in app.archivio_media.analisi:
    _s.setdefault("info", {})
    if _s["nome"] == "Breaking Bad":
        _s["info"]["stato"] = "Conclusa"
    if _s["nome"] == "Stranger Things":
        _s["stagioni"].setdefault(2, {"hai": [], "mancano": [], "arrivo": [], "totale": 0})
        _s["stagioni"][2]["arrivo"] = [(n, f"Capitolo {n}", _oggi + _dt.timedelta(days=d)) for n, d in ((1, 0), (2, 1), (3, 5), (4, 12), (5, 30))]
    if _s["nome"] == "Dark":
        _s["stagioni"].setdefault(2, {"hai": [], "mancano": [], "arrivo": [], "totale": 0})
        _s["stagioni"][2]["mancano"] = [(n, f"Episodio {n}", _oggi - _dt.timedelta(days=d)) for n, d in ((1, 3), (2, 10))]
        _s["info"]["stato"] = "In attesa di rinnovo"
    _s["info"]["generi"] = {
        "Breaking Bad": ["Dramma", "Crime"], "Dark": ["Fantascienza", "Dramma"],
        "The Office": ["Commedia"], "Stranger Things": ["Fantascienza", "Horror"],
        "Frieren": ["Fantasy", "Avventura"], "Spy x Family": ["Animazione", "Commedia"],
        "Chernobyl": ["Dramma", "Storia"], "Lost": ["Dramma", "Avventura"],
    }.get(_s["nome"], ["Dramma"])
# dati finti per le altre pagine
from core import attivita, da_vedere, raccolta, sonno  # noqa: E402
scaricati = tempfile.mkdtemp()
dubbio = os.path.join(scaricati, "the.last.of.us.s02e03.1080p.WEB.mkv")
open(dubbio, "wb").close()
raccolta.aggiungi_cartella(scaricati, "sposta")
raccolta.aggiungi_cartella(os.path.join(scaricati, "Torrent"), "copia")
st_r = raccolta.stato()
st_r["da_controllare"][dubbio] = {"sorgente": dubbio, "rel": "the.last.of.us.s02e03.1080p.WEB.mkv", "tipo": "episodio",
                                  "nuovo": "Serie TV/The Last of Us/Stagione 02/The Last of Us - S02E03.mkv",
                                  "motivo": "dura 12 min, l'episodio ufficiale ne dura 58: forse è incompleto"}
st_r["storico"] = [{"da": os.path.join(scaricati, "x.mkv"), "a": os.path.join(cart, "x.mkv"), "modo": "sposta",
                    "nuovo": f"Serie TV/Dark/Stagione 01/Dark - S01E0{i}.mkv", "quando": f"2026-12-1{i} 21:0{i}"}
                   for i in range(1, 4)]
# a long history: the page shows the last ones, the others on request
st_r["storico"] = [dict(st_r["storico"][0], nuovo=f"The Last of Us/Stagione 02/The Last of Us - S02E{n:02d}.mkv", quando=f"{n:02d}/12 21:{n:02d}") for n in range(1, 19)] + st_r["storico"]
raccolta.salva_stato(st_r)
da_vedere.aggiungi({"tipo": "episodio", "nome": "Chernobyl", "stagione": 1, "episodio": 6, "titolo": ""},
                   {"tipo": "film", "nome": "Blade Runner 2049", "anno": "2017", "trama": "Trent'anni dopo, un nuovo "
                    "blade runner scopre un segreto che potrebbe far precipitare nel caos ciò che resta della società."})
sonno._salva([{"quando": time.time() - 3600, "dispositivo": "Samsung TV", "titolo": "Dark S01E05", "posizione": 1834,
               "titoli_avanti": ["Dark S01E05", "Dark S01E06"]}])
attivita.inizia("Raccolta: controllo i file nuovi")
for t in ("Telefono: confronto e copio i file nuovi", "Backup del giorno"):
    attivita.finisci(attivita.inizia(t))
# A request that stays open stops the virtual clock of the browser: here nobody gives orders from other devices.
ui_web.Server.comandi = lambda self, corpo, remoto: {"ok": False}
srv = ui_web.Server(app).avvia()
srv.pagine.controllo = [
    {"percorso": os.path.join(cart, "Film", "Dune (2021).mkv"), "rel": "Film/Dune (2021).mkv", "info": {},
     "problemi": [{"tipo": "tv_audio", "grave": True, "testo": "Audio DTS-HD MA: la TV non lo legge"}]},
    {"percorso": os.path.join(cart, "Anime", "Frieren", "x.mkv"), "rel": "Anime/Frieren/Stagione 01/Frieren - S01E01.mkv",
     "info": {}, "problemi": [{"tipo": "no_ita", "grave": False, "testo": "Solo audio giapponese"},
                              {"tipo": "no_sub_ita", "grave": False, "testo": "Nessun sottotitolo italiano"}]},
    {"percorso": os.path.join(cart, "Film", "Inception (2010).mkv"), "rel": "Film/Inception (2010).mkv", "info": {},
     "problemi": []}]
base = f"http://127.0.0.1:{srv.porta}/?t={srv.chiave}"
print("Server di prova locale avviato.")
# controllo delle risposte
esiti = {}
for nome, url in (("home", "/api/home"), ("stato", "/api/stato")):
    with urllib.request.urlopen(f"http://127.0.0.1:{srv.porta}{url}?t={srv.chiave}", timeout=60) as r:
        d = json.loads(r.read())
    esiti[nome] = {k: (len(v) if isinstance(v, list) else v) for k, v in d.items()} if isinstance(d, dict) else d
    if nome == "home":
        home = d
sid = home["serie"][0]["id"]
fid = home["film"][0]["id"]
with urllib.request.urlopen(
        f"http://127.0.0.1:{srv.porta}/api/pagina?nome=genere&genere=Dramma&t={srv.chiave}", timeout=60) as r:
    genere_test = json.loads(r.read())
if not genere_test.get("pronta") or not any(x.get("titolo") == "Breaking Bad" for x in genere_test.get("titoli") or []):
    raise SystemExit(f"Pagina API genere non restituisce la libreria di prova: {genere_test}")
esiti["pagina_genere_api"] = {"titoli": len(genere_test["titoli"]), "tmdb": genere_test["tmdb"]}
with urllib.request.urlopen(f"http://127.0.0.1:{srv.porta}/api/serie?id={sid}&t={srv.chiave}", timeout=60) as r:
    s = json.loads(r.read())
esiti["serie"] = {"titolo": s.get("titolo"), "stagioni": len(s.get("stagioni") or []), "errore": s.get("errore")}
# tutte le pagine nuove: nessun errore; i lavori lenti li preparo prima delle schermate
def chiedi_pagina(nome):
    with urllib.request.urlopen(f"http://127.0.0.1:{srv.porta}/api/pagina?nome={nome}&t={srv.chiave}", timeout=120) as r:
        return json.loads(r.read())


def fai(corpo):
    req = urllib.request.Request(f"http://127.0.0.1:{srv.porta}/api/fai?t={srv.chiave}",
                                 data=json.dumps(corpo).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())


for nome in ("avvisi", "da_recuperare", "uscite", "consigliati", "statistiche", "raccolta", "controllo", "attivita",
             "streaming", "streaming_ora", "telefono_web", "impostazioni", "lavori"):
    try:
        d = chiedi_pagina(nome)
        esiti["p_" + nome] = sorted(d)[:25] if isinstance(d, dict) else d
    except Exception as exc:
        esiti["p_" + nome] = f"ERRORE {exc}"
esiti["a_imposta"] = fai({"azione": "imposta", "chiave": "raccolta_auto", "valore": True})
esiti["a_tel_imposta"] = fai({"azione": "tel_imposta", "chiave": "titoli", "valore": True})
esiti["a_anteprima"] = fai({"azione": "anteprima"})
for chiave in ("streaming", "statistiche", "consigli", "anteprima"):
    for _ in range(150):
        if not srv.pagine.lavori.in_corso(chiave):
            break
        time.sleep(1)
    v = srv.pagine.lavori._v.get(chiave) or {}
    esiti["lavoro_" + chiave] = [v.get("esito"), v.get("testo")]
# ricerca globale senza internet: risultati finti con dentro titoli veri della libreria di prova
from core import tmdb as _tmdb
_film0, _serie0 = home["film"][0]["titolo"], home["serie"][0]["titolo"]
def _fp(i, titolo, tipo="film"):
    return {"id": 9000 + i, "titolo": titolo, "nome": titolo, "anno": str(2000 + i), "trama": "Trama di prova.",
            "immagine": None, "voto": 7.5, "anime": False, "tipo": tipo, "url": None}
_fake = {"persone": [{"id": 77, "nome": "Attore Di Prova", "foto": None, "mestiere": "Acting", "popolarita": 50}],
         "saghe": [{"id": 55, "nome": "Saga di prova", "sfondo": None,
                    "parti": [_fp(1, _film0), _fp(2, "Seguito che non hai"), _fp(3, "Terzo capitolo")]}],
         "titoli": [_fp(4, "Titolo online", "serie"), _fp(5, "Altro film online"),
                    dict(_fp(9, "Anime online", "serie"), anime=True), _fp(10, "Secondo film online")]}
_tmdb.cerca_globale = lambda testo: _fake
_tmdb.persona = lambda pid, precisa=True: {"titoli": [dict(_fp(6, _serie0, "serie"), ruolo="Protagonista"), _fp(7, "Film senza"), _fp(8, _film0)]}
_p_cerca = srv.pagine.p_cerca
def _p_cerca_finto(q):
    vero = _tmdb.attivo
    _tmdb.attivo = lambda: True
    try:
        return _p_cerca(q)
    finally:
        _tmdb.attivo = vero
srv.pagine.p_cerca = _p_cerca_finto
# scheda di un titolo che non hai: risposte TMDB finte
def _chiama_finto(percorso, *a, **k):
    if "/season/" in percorso:
        n = int(percorso.rsplit("/", 1)[1])
        return {"season_number": n, "id": 900 + n, "episodes": [
            {"id": n * 100 + e, "season_number": n, "episode_number": e, "name": f"Online {n}.{e}", "air_date": "2015-06-24",
             "runtime": 44, "overview": "Trama di prova.", "still_path": None} for e in range(1, 4)]}
    if percorso.startswith("/tv/"):
        stagioni_extra = [{"season_number": n, "name": f"Stagione {n}", "episode_count": 1,
                           "air_date": f"{1985+n}-01-01"} for n in range(3, 39)] if percorso == "/tv/4" else []
        return {"id": int(percorso.split("/")[2]), "name": "Titolo online", "original_name": "Titolo online",
                "first_air_date": "2015-06-24", "vote_average": 8.3, "genres": [{"name": "Crime"}, {"name": "Dramma"}],
                "overview": "Una serie di prova che non hai sul PC.", "networks": [{"name": "USA Network"}],
                "status": "Ended", "number_of_episodes": 45, "origin_country": ["US"],
                "seasons": [{"season_number": 0, "name": "Speciali", "episode_count": 2},
                            {"season_number": 1, "name": "Stagione 1", "episode_count": 10, "air_date": "2015-06-24"},
                            {"season_number": 2, "name": "Stagione 2", "episode_count": 12, "air_date": "2016-07-13"}, *stagioni_extra]}
    if percorso.startswith("/movie/"):
        return {"id": int(percorso.split("/")[2]), "title": "Seguito che non hai", "original_title": "Seguito che non hai",
                "release_date": "2002-05-01", "vote_average": 7.5, "genres": [{"name": "Azione"}], "runtime": 121,
                "overview": "Un film di prova.", "belongs_to_collection": {"id": 55, "name": "Saga di prova"}}
    return {}
_tmdb.saga = lambda sid: _fake["saghe"][0]["parti"]
_p_titolo = srv.pagine.p_titolo
def _p_titolo_finto(q):
    vero, vera = _tmdb.attivo, _tmdb.chiama
    _tmdb.attivo, _tmdb.chiama = (lambda: True), _chiama_finto
    try:
        return _p_titolo(q)
    finally:
        _tmdb.attivo, _tmdb.chiama = vero, vera
srv.pagine.p_titolo = _p_titolo_finto
_p_titolo_stagione = srv.pagine.p_titolo_stagione
def _p_titolo_stagione_finto(q):
    vero = _tmdb.chiama
    _tmdb.chiama = _chiama_finto
    try:
        return _p_titolo_stagione(q)
    finally:
        _tmdb.chiama = vero
srv.pagine.p_titolo_stagione = _p_titolo_stagione_finto
# uscite di quello che non hai: TMDB finto (serie in onda e film al cinema nei prossimi giorni)
import datetime as _dt  # noqa: E402
def _fra(g):
    return (_dt.date.today() + _dt.timedelta(days=g)).isoformat()
def _chiama_uscite(percorso, *a, **k):
    if percorso == "/tv/on_the_air":
        return {"results": [{"id": 501, "popularity": 80}, {"id": 502, "popularity": 60}]} if k.get("page") == 1 else {"results": []}
    if percorso.startswith("/tv/"):
        sid = int(percorso.split("/")[2])
        if sid not in (501, 502, 503, 504, 505):
            return {}
        giorni = {501: 2, 502: 9, 503: 2, 504: 2, 505: 2}[sid]
        return {"id": sid, "name": {501: "Serie in arrivo", 502: "Nuova serie di prova", 503: "Anime di prova",
                                    504: "Serie del giorno", 505: "Seconda serie del giorno"}.get(sid, "Altra"),
                "first_air_date": "2024-01-01", "vote_average": 8.1, "overview": "Trama.",
                "origin_country": ["JP"] if sid == 503 else ["US"], "genres": [{"id": 16}] if sid == 503 else [],
                "next_episode_to_air": {"air_date": _fra(giorni), "season_number": 2 if sid == 501 else 1,
                                        "episode_number": 4 if sid == 501 else 1, "name": "Episodio"}}
    if percorso == "/discover/tv":
        if k.get("with_genres") == "16":
            return {"results": [{"id": 503}]}
        return {"results": [{"id": 504}, {"id": 505}], "total_pages": 1}
    if percorso == "/discover/movie":
        return {"results": [{"id": 602, "title": "Altro film del giorno", "vote_average": 6.5}], "total_pages": 1}
    if percorso == "/movie/upcoming":
        return {"results": [{"id": 601, "title": "Film al cinema", "release_date": _fra(5), "popularity": 90, "vote_average": 0}]} \
            if k.get("page") == 1 else {"results": []}
    return {}
_p_uscite_extra = srv.pagine.p_uscite_extra
def _p_uscite_extra_finto(q):
    vero, vera = _tmdb.attivo, _tmdb.chiama
    _tmdb.attivo, _tmdb.chiama = (lambda: True), _chiama_uscite
    try:
        r = _p_uscite_extra(q)
        for _ in range(50):   # il calcolo gira in un thread: aspetto che finisca con il TMDB finto
            if not srv.pagine.lavori.in_corso("uscite_extra"):
                break
            time.sleep(0.1)
        return _p_uscite_extra(q) if not r.get("pronta") and r.get("attivo") else r
    finally:
        _tmdb.attivo, _tmdb.chiama = vero, vera
srv.pagine.p_uscite_extra = _p_uscite_extra_finto
_p_uscite_giorno = srv.pagine.p_uscite_giorno
def _p_uscite_giorno_finto(q):
    vero, vera = _tmdb.attivo, _tmdb.chiama
    _tmdb.attivo, _tmdb.chiama = (lambda: True), _chiama_uscite
    try:
        return _p_uscite_giorno(q)
    finally:
        _tmdb.attivo, _tmdb.chiama = vero, vera
srv.pagine.p_uscite_giorno = _p_uscite_giorno_finto
# senza internet i consigli sono vuoti: per le schermate ne metto di finti (stessa forma di tmdb.consigli_pesati)
_c = (srv.pagine.lavori._v.get("consigli") or {})
if not any((_c.get("risultato") or {}).get(g) for g in ("serie", "anime", "film")):
    def _finto(n, gruppo, generi, perche):
        return {"id": 1000 + n, "nome": f"Consiglio {n}", "titolo": f"Consiglio {n}", "anno": str(2010 + n % 15),
                "trama": "Una storia avvincente che ti terrà incollato allo schermo episodio dopo episodio. " * (1 + n % 4),
                "immagine": None, "voto": round(6 + (n % 40) / 10, 1), "anime": gruppo == "anime",
                "tipo": "film" if gruppo == "film" else "serie", "perche": perche, "generi": generi,
                "punteggio": 100 - n, "popolarita": n, "chiave": f"{'movie' if gruppo == 'film' else 'tv'}:{1000 + n}"}
    _gen = [["Dramma", "Crime"], ["Fantascienza", "Mistero"], ["Azione", "Avventura"], ["Commedia"]]
    _ris = {g: [_finto(i + k * 100, g, _gen[i % 4], ["Breaking Bad", "Dark"][: 1 + i % 2]) for i in range(30)]
            for k, g in enumerate(("serie", "anime", "film"))}
    _ris["righe"] = [{"sorgente": "Breaking Bad", "gruppo": "serie", "voci": _ris["serie"][5:15]},
                     {"sorgente": "Dark", "gruppo": "serie", "voci": _ris["serie"][10:20]}]
    srv.pagine.lavori._v["consigli"] = {"id": "op-prova", "chiave": "consigli", "titolo": "Cerco i consigli", "testo": "", "inizio": time.time(),
                                        "fine": time.time(), "esito": "ok", "risultato": _ris, "frazione": None,
                                        "silenzioso": True}
# titoli del momento finti (stessa forma di tmdb.tendenze): vetrina e righe «Popolari» senza internet
srv.dati.tendenze = [{"id": 5000 + n, "tipo": "film" if n % 2 else "serie", "nome": f"Titolo del momento {n}", "anno": "2026",
                      "trama": "Il titolo più seguito della settimana.", "voto": 8.1, "anime": n % 4 == 2, "url": None,
                      "generi": ["Dramma"], "immagine": None,
                      "sfondo": "https://image.tmdb.org/t/p/w1280/finto.jpg"} for n in range(8)]
from core import notifiche_recenti as _nr  # noqa: E402
_nr.registra("Raccolta: da controllare", "1 file nuovo aspetta una conferma")
_nr.registra("Nuovi episodi usciti", "Dark S02E03; Frieren S01E07")
# ---- telefono: le pagine VERE, chiamate come dal telefono, non devono lasciar uscire segreti o percorsi del PC.
# Metto valori «trappola» dove le pagine li leggono davvero; prima controllo che sul PC compaiano (altrimenti
# la prova passerebbe a vuoto), poi che dal telefono non ci siano. Su Windows anche i percorsi della libreria.
from core.ui_web_pagine import Pagine as _Pagine  # noqa: E402
_trappole = {"os_chiave": "chiave-trappola-os", "os_password": "password-trappola", "os_utente": "utente-di-prova",
             "ntfy_argomento": "argomento-trappola", "web_pin": "987654"}
_vecchie = {k: impostazioni.carica().get(k) for k in _trappole}
for _k, _v in _trappole.items():
    impostazioni.imposta(_k, _v)
_vietati = ["chiave-trappola-os", "password-trappola", "argomento-trappola", "987654"]
if os.name == "nt":
    _vietati += [cart, os.environ["LOCALAPPDATA"]]
_remote, _saltate, _visti_locale = {}, {}, set()
for _nome in sorted(n[2:] for n in dir(_Pagine) if n.startswith("p_")):
    try:
        _locale = json.dumps(srv.pagine.pagina(_nome, {}), ensure_ascii=False, default=str)
        _tel = json.dumps(srv.pagine.pagina(_nome, {"_remoto": ["1"]}), ensure_ascii=False, default=str)
    except Exception as exc:   # pagine che vogliono parametri (id di una serie…): dichiarate, non nascoste
        _saltate[_nome] = f"{type(exc).__name__}: {exc}"[:160]
        continue
    _visti_locale |= {v for v in _vietati if v in _locale or v.replace("\\", "\\\\") in _locale}
    _trovati = [v for v in _vietati if v in _tel or v.replace("\\", "\\\\") in _tel]
    _remote[_nome] = _trovati
for _k, _v in _vecchie.items():
    impostazioni.imposta(_k, _v)
esiti["telefono_pagine_vere"] = {"provate": len(_remote), "saltate": _saltate,
                                 "trappole_viste_sul_pc": sorted(_visti_locale)}
print("telefono: pagine vere provate", len(_remote), "saltate", _saltate)
assert "chiave-trappola-os" in _visti_locale, "la prova non è significativa: nessuna pagina mostra la chiave trappola sul PC"
if os.name == "nt":
    assert cart in _visti_locale, "la prova non è significativa: nessuna pagina mostra i percorsi sul PC"
_esposte = {n: t for n, t in _remote.items() if t}
assert not _esposte, f"dati del PC esposti al telefono: {_esposte}"
assert len(_remote) >= 15, f"troppe pagine saltate: {_saltate}"
assert not {"attivita", "lavori", "raccolta"} & set(_saltate), f"pagine del telefono saltate: {_saltate}"

with open(os.path.join(USCITA, RAPPORTO), "w", encoding="utf-8") as f:
    json.dump(esiti, f, indent=1, ensure_ascii=False, default=str)

if "--resta" in sys.argv:   # solo per provarla a mano: il server resta acceso
    app.ui = srv
    impostazioni.imposta("web_pin", "123456")
    srv.avvia_telefono()
    srv.pagine.agg_info = {"versione": "9.9.9", "dimensione": 98_000_000,
                           "novita": "**Nuova grafica**\n- Prima cosa con **grassetto**\n- Seconda cosa\n\n**Correzioni**\n- Terza"}
    with open(os.path.join(USCITA, "indirizzo.txt"), "w") as f:
        f.write(base)
    while True:
        time.sleep(60)
time.sleep(9)   # gli avvisi dei lavori appena finiti spariscono
edge = next((p for p in glob.glob(r"C:\Program Files*\Microsoft\Edge\Application\msedge.exe")), None) or \
    shutil.which("msedge") or shutil.which("chrome") or shutil.which("google-chrome")
def verifica_impostazioni_dom():
    """Controlla collegamento reale, visibilità dei pannelli e assenza di rerender tra schede."""
    import base64
    import socket
    import struct
    from urllib.parse import urlparse

    profilo = tempfile.mkdtemp()
    proc = subprocess.Popen(
        [edge, "--headless=new", "--no-sandbox", "--remote-allow-origins=*",
         "--remote-debugging-port=0", f"--user-data-dir={profilo}",
         "--window-size=1440,1000", "--disable-gpu", "--no-first-run",
         base + "#/impostazioni/backup"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None

    def ricevi_esatti(sock, quanti):
        dati = bytearray()
        while len(dati) < quanti:
            pezzo = sock.recv(quanti - len(dati))
            if not pezzo:
                raise RuntimeError("Connessione WebSocket interrotta")
            dati.extend(pezzo)
        return bytes(dati)

    def ricevi_frame(sock):
        testa = ricevi_esatti(sock, 2)
        lunghezza = testa[1] & 0x7f
        if lunghezza == 126:
            lunghezza = struct.unpack("!H", ricevi_esatti(sock, 2))[0]
        elif lunghezza == 127:
            lunghezza = struct.unpack("!Q", ricevi_esatti(sock, 8))[0]
        maschera = ricevi_esatti(sock, 4) if testa[1] & 0x80 else None
        dati = bytearray()
        while len(dati) < lunghezza:
            dati.extend(ricevi_esatti(sock, lunghezza - len(dati)))
        if maschera:
            dati = bytearray(v ^ maschera[i % 4] for i, v in enumerate(dati))
        return testa[0] & 0x0f, bytes(dati)

    def invia_frame(sock, testo, opcode=1):
        dati = testo if isinstance(testo, bytes) else testo.encode("utf-8")
        maschera = os.urandom(4)
        n = len(dati)
        if n < 126:
            testa = bytes((0x80 | opcode, 0x80 | n))
        elif n < 65536:
            testa = bytes((0x80 | opcode, 0x80 | 126)) + struct.pack("!H", n)
        else:
            testa = bytes((0x80 | opcode, 0x80 | 127)) + struct.pack("!Q", n)
        sock.sendall(testa + maschera + bytes(v ^ maschera[i % 4] for i, v in enumerate(dati)))

    def cdp_comando(sock, identificativo, metodo, parametri=None):
        invia_frame(sock, json.dumps({"id": identificativo, "method": metodo,
                                      "params": parametri or {}}))
        while True:
            op, dati = ricevi_frame(sock)
            if op == 9:
                invia_frame(sock, dati, opcode=10)
                continue
            if op != 1:
                continue
            msg = json.loads(dati.decode("utf-8"))
            if msg.get("id") != identificativo:
                continue
            if "error" in msg:
                raise RuntimeError(msg["error"])
            return msg.get("result", {})

    def cdp_eval(sock, identificativo, espressione, gesto=False):
        risposta = cdp_comando(sock, identificativo, "Runtime.evaluate",
                               {"expression": espressione, "returnByValue": True,
                                "awaitPromise": True, "userGesture": gesto})
        if risposta.get("exceptionDetails"):
            raise AssertionError(risposta["exceptionDetails"])
        return risposta.get("result", {}).get("value")

    try:
        attivo = os.path.join(profilo, "DevToolsActivePort")
        scadenza = time.monotonic() + 30
        porta = None
        while time.monotonic() < scadenza:
            if proc.poll() is not None:
                raise AssertionError("Edge si è chiuso prima di avviare DevTools")
            try:
                # Su Windows Edge può creare il file prima di rilasciarne l'accesso.
                with open(attivo, encoding="utf-8") as f:
                    candidata = int(f.readline().strip())
                if 0 < candidata <= 65535:
                    porta = candidata
                    break
            except (FileNotFoundError, PermissionError, ValueError):
                pass
            time.sleep(.2)
        if porta is None:
            raise AssertionError("DevToolsActivePort non leggibile entro 30 secondi")
        scadenza = time.time() + 35
        pagina_target = None
        while time.time() < scadenza:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{porta}/json/list", timeout=2) as r:
                    targets = json.loads(r.read())
                pagina_target = next((x for x in targets if x.get("type") == "page"), None)
                if pagina_target:
                    break
            except Exception:
                pass
            time.sleep(.25)
        if not pagina_target:
            raise AssertionError("Target pagina DevTools non disponibile")
        u = urlparse(pagina_target["webSocketDebuggerUrl"])
        sock = socket.create_connection((u.hostname, u.port), timeout=10)
        sock.settimeout(35)
        chiave = base64.b64encode(os.urandom(16)).decode("ascii")
        richiesta = (f"GET {u.path} HTTP/1.1\r\nHost: {u.hostname}:{u.port}\r\n"
                     f"Upgrade: websocket\r\nConnection: Upgrade\r\n"
                     f"Sec-WebSocket-Key: {chiave}\r\nSec-WebSocket-Version: 13\r\n"
                     f"Origin: http://localhost\r\n\r\n")
        sock.sendall(richiesta.encode("ascii"))
        risposta = b""
        while b"\r\n\r\n" not in risposta:
            risposta += sock.recv(4096)
        if b" 101 " not in risposta.split(b"\r\n", 1)[0]:
            raise AssertionError("Handshake DevTools WebSocket fallito")
        ws = sock
        # La pagina può ancora essere in navigazione: «Execution context was destroyed» → si riprova.
        pronto = None
        for tentativo in range(6):
            try:
                pronto = cdp_eval(ws, 100 + tentativo, ATTESA_IMPOSTAZIONI)
                break
            except RuntimeError as e:
                if "context was destroyed" not in str(e) or tentativo == 5:
                    raise
                time.sleep(1)
        if not pronto:
            raise AssertionError("Pagina Impostazioni non ha caricato menu e pulsante backup")
        verifica = cdp_eval(ws, 2, """(() => {
          const menu=document.querySelector('.impostazioni-menu');
          const pannelli=[...document.querySelectorAll('[data-sezione-pannello]')];
          const backup=document.querySelector('#impostazioni-backup');
          const pulsante=document.querySelector('#b-bk-ora');
          return {menu:!!menu, backupVisibile:!!backup && !backup.hidden && backup.getClientRects().length>0,
            altriNascosti:pannelli.filter(p=>p!==backup).every(p=>p.hidden),
            pulsantePresente:!!pulsante, pulsanteVisibile:!!pulsante && !pulsante.closest('[hidden]') && pulsante.getClientRects().length>0,
            storicoVisibile:backup.innerText.includes(tr("settings.history_review")) && backup.innerText.includes(tr("settings.history_state")),
            pannelli:pannelli.length};
        })()""")
        assert verifica and verifica.get("menu"), f"Menu impostazioni assente: {verifica}"
        assert verifica.get("storicoVisibile"), f"Verifica storico assente: {verifica}"
        assert verifica.get("backupVisibile"), f"Pannello backup non visibile: {verifica}"
        assert verifica.get("altriNascosti") and verifica.get("pannelli") == 9, f"Visibilità sezioni errata: {verifica}"
        assert verifica.get("pulsantePresente") and verifica.get("pulsanteVisibile"), f"#b-bk-ora assente/nascosto: {verifica}"
        storico_interazione = cdp_eval(ws, 201, """(async () => {
          const paginaPrima=pagina, faiPrima=fai, confermaPrima=conferma;
          const chiamate=[];
          let accetta=false;
          try {
            pagina=async (...args)=>{
              if(args[0]==='disco_backup') return {indipendente:false};
              const d=await paginaPrima(...args);
              return args[0]==='impostazioni' ? {...d,verifica_storico:{conflitto:true,revisione:17,contesto:['fixture',2]}} : d;
            };
            fai=async (...args)=>{chiamate.push(args);return {ok:false};};
            conferma=async ()=>accetta;
            await P.impostazioni('profili');
            const b=document.querySelector('#b-verifica-storico');
            if(!b || !b.getClientRects().length || b.closest('[hidden]')) return {errore:'pulsante assente'};
            await b.onclick();
            const annullato=chiamate.length===0;
            accetta=true;
            await b.onclick();
            await P.impostazioni('backup');
            for (let i=0;i<300 && !document.body.innerText.includes(tr('settings.backup_disk_same'));i++) await new Promise(r=>setTimeout(r,50));
            return {annullato,chiamate,riabilitato:!b.disabled, discoVisibile:document.querySelector('[data-pannello="backup"]')?.innerText.includes(tr('settings.backup_disk_same')) || document.body.innerText.includes(tr('settings.backup_disk_same'))};
          } finally {
            pagina=paginaPrima; fai=faiPrima; conferma=confermaPrima;
            await P.impostazioni('backup');
          }
        })()""")
        assert storico_interazione and storico_interazione.get("annullato"), storico_interazione
        assert storico_interazione.get("riabilitato"), storico_interazione
        assert storico_interazione.get("discoVisibile"), storico_interazione
        assert storico_interazione.get("chiamate") == [["verifica_storico", {
            "conferma": True, "revisione": 17, "contesto": ["fixture", 2]}]], storico_interazione
        recupero = cdp_eval(ws, 291, """(async () => {
          const paginaPrima=pagina, faiPrima=fai, chiamate=[];
          try {
            pagina=async (...args)=>{
              const d=await paginaPrima(...args);
              return args[0]==='impostazioni' ? {...d,verifica_storico:{conflitto:false,revisione:17,contesto:['f',2]}} : d;
            };
            fai=async (azione,dati={})=>{
              chiamate.push([azione,dati]);
              if(azione==='recupero_storico_anteprima') return {ok:true,token:'fixture',nome:'<b>Serie</b> (1999)',tmdb:11,
                titolo_catalogo:'<b>Serie</b>',da_aggiungere:['1x2'],gia_visti:['1x1'],reset_da_rispettare:['1x3']};
              return {ok:true,aggiunti:1};
            };
            await P.impostazioni('profili');
            async function anteprima(){
              $('#b-recupero-storico').click();
              $('#recupero-titolo').value='Serie'; $('#recupero-anno').value='1999'; $('#recupero-al').value='3';
              await $('#recupero-storico-form').onsubmit({preventDefault(){}});
              return !!$('#b-recupero-conferma') && !$('#modale-corpo h3 b') && $('#modale-corpo h3').textContent==='<b>Serie</b> (1999)'
                && ['1x1','1x2','1x3'].every(x=>$('#modale-corpo').textContent.includes(x));
            }
            const prima=await anteprima();
            $('#modale-corpo [data-chiudi]').click();
            const annullato=$('#modale').hidden && chiamate.length===1;
            const seconda=await anteprima();
            await $('#b-recupero-conferma').onclick();
            return {prima,seconda,annullato,chiuso:$('#modale').hidden,chiamate};
          } catch(e) { return {errore:String(e),chiamate}; }
          finally {pagina=paginaPrima; fai=faiPrima; chiudiModale(); await P.impostazioni('backup');}
        })()""")
        assert recupero and all(recupero.get(k) for k in ("prima", "seconda", "annullato", "chiuso")), recupero
        assert recupero["chiamate"] == [
            ["recupero_storico_anteprima", {"titolo": "Serie", "anno": "1999", "stagione": 1, "dal": 1, "al": 3}],
            ["recupero_storico_anteprima", {"titolo": "Serie", "anno": "1999", "stagione": 1, "dal": 1, "al": 3}],
            ["recupero_storico_conferma", {"token": "fixture", "conferma": True}]], recupero
        # Quarantine dialog: synthetic entries only, no real action reaches the server.
        quarantena = cdp_eval(ws, 202, """(async () => {
          const faiPrima=fai, confermaPrima=conferma, chiamate=[];
          let accetta=false;
          const voce={cartella:'D:/m/.mycinema-quarantena-a',origine:'D:/m/<b>film</b>.mkv',peso:'7 MB',verificata:true,
            identita:['3','9223372036854775809','7','1766422800123456789','1766422800123456791']};
          try {
            fai=async (azione,dati={})=>{
              if(azione==='quarantena_elenco') return {ok:true,totale:'7 MB',voci:[voce,{...voce,cartella:'D:/m/.mycinema-quarantena-c'},{cartella:'D:/m/.mycinema-quarantena-b',verificata:false,identita:[]}]};
              chiamate.push([azione,dati]); return {ok:false};
            };
            conferma=async ()=>accetta;
            await P.impostazioni('pulizia');
            const b=document.querySelector('#b-quarantena');
            if(!b) return {errore:'pulsante quarantena assente'};
            const etichetta=document.querySelector('[data-imposta="pulizia_cestino"]').closest('label').innerText || document.querySelector('[data-imposta="pulizia_cestino"]').closest('label').textContent;
            await b.onclick();
            const bottoni=()=>[...document.querySelectorAll('#quarantena-voci [data-quarantena]')];
            const visibili=bottoni().length===4 && bottoni().every(x=>x.getClientRects().length>0);
            const sicuro=!document.querySelector('#quarantena-voci b');
            await bottoni()[1].onclick();
            const annullato=chiamate.length===0;
            accetta=true;
            await bottoni()[1].onclick();
            await bottoni()[0].onclick();
            await document.querySelector('#b-quarantena-tutto').onclick();
            const tutto=chiamate.pop();
            return {tutto:tutto[0]==='quarantena_svuota' && tutto[1].conferma===true && tutto[1].voci.length===2 && tutto[1].voci.every(v=>v.origine===voce.origine && !('peso' in v)),visibili,sicuro,annullato,chiamate,identita:voce.identita,
              semantica:etichetta.includes(tr('settings.cestino')) && !/Cestino|Recycle/.test(etichetta)};
          } finally {
            fai=faiPrima; conferma=confermaPrima; chiudiModale();
            await P.impostazioni('backup');
          }
        })()""")
        assert quarantena and quarantena.get("visibili") and quarantena.get("sicuro"), quarantena
        assert quarantena.get("annullato") and quarantena.get("semantica") and quarantena.get("tutto"), quarantena
        assert [(a, d["operazione"], d["conferma"], d["identita"]) for a, d in quarantena["chiamate"]] == [
            ("quarantena_voce", "elimina", True, quarantena["identita"]),
            ("quarantena_voce", "ripristina", True, quarantena["identita"])], quarantena
        guida = cdp_eval(ws, 290, """(async () => {
          const paginaPrima=pagina, faiPrima=fai, chiamate=[], esito={};
          const attendi=async (f,nome)=>{ for(let i=0;i<120;i++){ const v=f(); if(v) return v; await new Promise(ok=>setTimeout(ok,50)); } throw new Error("attesa scaduta: "+nome); };
          const apriPasso=async (passo,titolo)=>{
            location.hash='#/inizio/'+passo;
            await attendi(()=>$('.pagina-guida h1')?.textContent===tr(titolo) && $('#g-avanti'),passo);
            return $('#g-avanti');
          };
          let libera, valida=false;
          try {
            const reale=await paginaPrima('inizio');
            pagina=async (...a)=>a[0]==='inizio' ? {...reale, remoto:false, cartella:valida?reale.cartella:'', cartella_ok:valida, tmdb:false, libreria:{...reale.libreria, pronta:true}} : paginaPrima(...a);
            fai=async (nome,...a)=>{ chiamate.push(nome); if(nome==='cartella_media') return new Promise(ok=>libera=ok); return {ok:false}; };
            let b=await apriPasso('fine','guide.incomplete');
            esito.fineSenzaCartella=b.getAttribute('href')==='#/inizio/cartella';
            b.click();
            b=await attendi(()=>$('.pagina-guida h1')?.textContent===tr('guide.folder') && $('#g-avanti'),'cartella richiesta');
            esito.cartellaObbligatoria=!b.hasAttribute('href') && b.getAttribute('aria-disabled')==='true';
            const scelta=$('#g-cartella');
            scelta.click(); scelta.click();
            esito.singolaScelta=scelta.disabled && chiamate.join()==='cartella_media';
            libera({ok:false});
            await attendi(()=>$('#g-cartella')!==scelta && !$('#g-cartella')?.disabled,'chiusura selettore');
            b=await apriPasso('tmdb','guide.tmdb');
            esito.salto=b.textContent===tr('guide.skip') && $('.pagina-guida').innerText.includes(tr('guide.optional')) && b.getAttribute('href')==='#/inizio/dispositivi';
            b.click();
            await attendi(()=>$('.pagina-guida h1')?.textContent===tr('guide.devices'),'salto TMDB');
            esito.saltoSenzaScritture=chiamate.join()==='cartella_media';
            await apriPasso('raccolta','guide.collection');
            const aggiungi=document.querySelector('[data-g-raccolta=""]');
            aggiungi.click();
            esito.raccoltaCollegata=chiamate.join()==='cartella_media,raccolta_aggiungi';
            await attendi(()=>document.querySelector('[data-g-raccolta=""]')!==aggiungi,'chiusura raccolta');
            valida=true;
            b=await apriPasso('fine','guide.done');
            esito.fineValida=b.getAttribute('href')==='#/home' && b.textContent===tr('start.go');
            return esito;
          } catch(e) { return {errore:String(e),esito}; }
          finally {
            pagina=paginaPrima; fai=faiPrima;
            history.replaceState(history.state, '', '#/impostazioni/backup');
            await P.impostazioni('backup');
          }
        })()""")
        assert guida and all(guida.get(k) is True for k in (
            "fineSenzaCartella", "cartellaObbligatoria", "singolaScelta",
            "salto", "saltoSenzaScritture", "raccoltaCollegata", "fineValida")), guida
        esiti["guida_dom"] = guida
        # Coming back to the window: a movie page is redrawn only if something changed, never through the spinner (it flashed).
        ritorno_film = cdp_eval(ws, 221, """(async () => {
          const apiPrima=api, esito={}, attendi=async (f)=>{ for(let i=0;i<160 && !f();i++) await new Promise(ok=>setTimeout(ok,50)); };
          let cambia=false, rotella=false;
          const collegati={nome:'Marvel Cinematic Universe',parti:[{tipo:'film',titolo:'A',anno:'2014',questo:true,hai:true,voce:{tmdb_id:1}},
            {tipo:'serie',titolo:'B',anno:'2015',serie:'dark',hai:true,prossimo:true},{tipo:'serie',titolo:'C',anno:'2016',tmdb:9,hai:false},{tipo:'film',titolo:'D',anno:'2017',hai:false,in_lista:false,id_lista:'film|d|2017',voce:{tipo:'film',nome:'D',tmdb_id:5}}]};
          const mandati=[], richiesteCoda=[];
          const occhio=new MutationObserver(()=>{ if($('.rotella',contenuto)) rotella=true; });
          try {
            api=async (p,...a)=>{
              if(p==='/api/fai' && a[0]?.azione==='coda'){ richiesteCoda.push(a[0].cosa+':'+a[0].film); return {ok:true}; }
              if(p==='/api/fai' && /^lista_/.test(a[0]?.azione)){ mandati.push(a[0].azione+':'+a[0].voci[0].nome); return {ok:true}; }
              const d=await apiPrima(p,...a); return p.startsWith('/api/film?') ? {...d,collegati,visto:cambia} : d; };
            location.hash='#/film/FILM'; await attendi(()=>$('.scheda-poster') && $('.card[data-questo]'));
            const prima=$('.scheda-poster');
            contenuto.scrollTop=300; const y=contenuto.scrollTop;
            occhio.observe(contenuto,{childList:true,subtree:true});
            await homeAggiornataAlRitorno(true); esito.ferma=$('.scheda-poster')===prima && contenuto.scrollTop===y;
            cambia=true; await homeAggiornataAlRitorno(true); await new Promise(ok=>setTimeout(ok,120));
            esito.aggiornata=$('.scheda-poster')!==prima && $('#b-visto-film').getAttribute('aria-pressed')==='true' && contenuto.scrollTop===y;
            esito.senzaRotella=!rotella;
            const carte=$$('.card').filter(x=>x.parentElement.querySelector('[data-questo]'));
            esito.link=carte.slice(1).map(x=>x.querySelector('a').getAttribute('href')).join()==='#/serie/dark,#/titolo/serie-9,#/titolo/film-5';
            const b=$('.badge.nuovo',carte[1]).getBoundingClientRect(), q=$('.badge.nuovo',carte[0]).getBoundingClientRect();
            esito.unaRiga=Math.abs(b.height-q.height)<1 && b.right<=carte[1].getBoundingClientRect().right-8;
            // Only what is missing has the button on its poster; it does not open the page.
            const tasto=$('.tondo-lista',carte[3]), dove=location.hash, t=tasto.getBoundingClientRect(), im=$('.imm',carte[3]).getBoundingClientRect();
            tasto.click(); await attendi(()=>tasto.getAttribute('aria-pressed')==='true' && !tasto.disabled); const nome=tasto.getAttribute('aria-label');
            tasto.click(); await attendi(()=>tasto.getAttribute('aria-pressed')==='false');
            esito.lista=$$('.tondo-lista').length===1 && mandati.join()==='lista_aggiungi:D,lista_togli:D' && location.hash===dove && nome.endsWith(': D') && t.right<=im.right && t.bottom<=im.bottom && t.top>im.top+im.height/2;
            const prova=document.createElement('div');
            prova.innerHTML=cardTitolo({tipo:'film',id:'locale-test',titolo:'Esempio'})+cardTitolo({tipo:'serie',id:'serie-test',titolo:'Serie'});
            contenuto.append(prova);
            const coda=prova.querySelector('[data-coda-film]');
            coda.click(); await attendi(()=>coda.getAttribute('aria-pressed')==='true' && !coda.disabled);
            coda.click(); await attendi(()=>coda.getAttribute('aria-pressed')==='false' && !coda.disabled);
            esito.coda=prova.querySelectorAll('[data-coda-film]').length===1 && location.hash===dove && richiesteCoda.join()==='aggiungi:locale-test,togli:locale-test';
            prova.remove();
            // A row longer than the window can be moved with the mouse too.
            const fila=carte[0].closest('.fila'), sc=$('.scorri',fila), dx=$('.freccia.dx',fila), sx=$('.freccia.sx',fila);
            sc.scrollTo({left:0,behavior:'instant'}); sc.style.maxWidth='300px'; sc.dispatchEvent(new Event('scroll')); await attendi(()=>dx && !dx.disabled && sx.disabled);
            dx.click(); await attendi(()=>sc.scrollLeft>50 && !sx.disabled); sx.click(); await attendi(()=>sc.scrollLeft<=2);
            esito.frecce=sc.scrollLeft<=2; sc.style.maxWidth='';
            const c=$('#campana').getBoundingClientRect(), g=$('#vai-impostazioni').getBoundingClientRect();
            esito.ordine=!g.width || c.right<=g.left+1;
            // The same row from a series: it arrives after the page, with its own «+» button.
            const gruppo={nome:'Universo',parti:[{tipo:'film',titolo:'A',anno:'2014',hai:true,film:'locale',voce:{tmdb_id:1}},{tipo:'serie',titolo:'Dark',anno:'2015',serie:'dark',hai:true,questo:true},
              {tipo:'serie',titolo:'C',anno:'2016',tmdb:9,hai:false,in_lista:false,id_lista:'serie|c|2016',voce:{tipo:'serie',nome:'C',anno:'2016',tmdb_id:9}}]};
            const chieste=[];
            api=async (p,...a)=>{ if(p.startsWith('/api/collegati?')){ chieste.push(p); return {collegati:gruppo}; }
              if(p==='/api/fai' && /^lista_/.test(a[0]?.azione)){ mandati.push(a[0].azione+':'+a[0].voci[0].nome); return {ok:true}; }
              const d=await apiPrima(p,...a); return p.startsWith('/api/serie?') ? {...d,tmdb:70523} : d; };
            location.hash='#/serie/dark'; await attendi(()=>$('#collegati .card[data-questo]'));
            const righe=$$('#collegati .card'), piu=$('#collegati [data-parte-lista]');
            piu.click(); await attendi(()=>mandati.length===3 && piu.getAttribute('aria-pressed')==='true');
            esito.serie=chieste.join()==='/api/collegati?tipo=tv&id=70523' && $('#collegati h2').textContent==='Universo' && $('.badge',righe[1]).textContent.length>0 && !$('a',righe[1])
              && $('a',righe[0]).getAttribute('href')==='#/film/locale' && $('a',righe[2]).getAttribute('href')==='#/titolo/serie-9' && mandati.at(-1)==='lista_aggiungi:C'
              && $('#episodi').compareDocumentPosition($('#collegati'))===Node.DOCUMENT_POSITION_FOLLOWING;
            return esito;
          } catch(e) { return {errore:String(e),esito}; } finally { occhio.disconnect(); api=apiPrima; location.hash='#/impostazioni/backup'; await attendi(()=>$('#b-bk-ora')); }
        })()""".replace("FILM", fid))
        assert len(ritorno_film or {}) == 10 and all(ritorno_film.values()), ritorno_film
        # 24.07: online results by type, each list button bound to its own title; 24.13: genre filter across navigation.
        ricerca = cdp_eval(ws, 206, """(async () => {
          const attendi=async (f,nome)=>{ for(let i=0;i<160;i++){ const v=f(); if(v) return v; await new Promise(ok=>setTimeout(ok,50)); } throw new Error("attesa scaduta: "+nome); };
          const apiPrima=api, inviati=[], esito={};
          try {
            api=async (p,corpo)=>{ if(p==='/api/fai' && corpo?.azione==='lista_aggiungi'){ inviati.push(corpo.voci.map(v=>v.nome)); return {ok:true}; } return apiPrima(p,corpo); };
            location.hash='#/cerca'; await attendi(()=>$('.pagina-elenco h1'),'ricerca');
            const campo=$('#cerca-input'); campo.value='online'; campo.dispatchEvent(new Event('input',{bubbles:true}));
            await attendi(()=>$('#cerca-online .gruppo-online'),'risultati online');
            esito.gruppi=$$('.gruppo-online').map(g=>[g.dataset.gruppo,$('h3',g).textContent.trim(),$$('.card .titolo',g).map(x=>x.textContent)]);
            for(const b of $$('.gruppo-online [data-cerca-lista]')) b.click();
            await attendi(()=>inviati.length===4,'aggiunte alla lista');
            esito.inviati=inviati.flat();
            esito.ordine=$$('.gruppo-online .card .titolo').map(x=>x.textContent);
            api=apiPrima;
            location.hash='#/elenco/serie'; await attendi(()=>$('[data-elenco="serie"] [data-genere-elenco]'),'generi serie');
            const nomi=()=>$$('[data-elenco="serie"] .griglia .card .titolo').map(x=>x.textContent).sort();
            const chip=$('[data-genere-elenco]'), genere=chip.dataset.genereElenco;
            const attesi=(HOME.serie.concat(HOME.ex.serie)).filter(t=>t.generi.includes(genere)).map(t=>t.titolo).sort();
            const totale=nomi().length;
            chip.click(); await attendi(()=>$('[data-genere-elenco][aria-pressed="true"]'),'genere scelto');
            esito.filtrati=JSON.stringify(nomi())===JSON.stringify(attesi) && attesi.length>0;
            location.hash='#/elenco/film'; await attendi(()=>$('[data-elenco="film"]'),'film');
            esito.altroLibero=!$('[data-genere-elenco][aria-pressed="true"]');
            location.hash='#/elenco/serie'; await attendi(()=>$('[data-elenco="serie"]'),'ritorno serie');
            esito.permane=JSON.stringify(nomi())===JSON.stringify(attesi) && $('[data-genere-elenco][aria-pressed="true"]')?.dataset.genereElenco===genere;
            $('.generi-elenco [data-filtro-reset]').click(); await attendi(()=>!$('[data-genere-elenco][aria-pressed="true"]'),'azzera');
            esito.azzerato=nomi().length===totale;
            return esito;
          } catch(e) { return {errore:String(e), esito}; } finally { api=apiPrima; }
        })()""")
        assert [(g[0], g[2]) for g in ricerca.get("gruppi", [])] == [
            ("film", ["Altro film online", "Secondo film online"]), ("anime", ["Anime online"]), ("serie", ["Titolo online"])], ricerca
        assert sorted(ricerca["inviati"]) == sorted(ricerca["ordine"]) and ricerca["inviati"] == ricerca["ordine"], ricerca
        assert all(ricerca.get(x) for x in ("filtrati", "altroLibero", "permane", "azzerato")), ricerca
        # P2.10/P2.11/F25.05: calendar opens without waiting for recommendations, updates in place and survives midnight.
        try:
            for larghezza, altezza in ((390, 844), (1440, 900)):
                invia_frame(ws, json.dumps({"id": 211, "method": "Emulation.setDeviceMetricsOverride",
                    "params": {"width": larghezza, "height": altezza, "deviceScaleFactor": 1, "mobile": False}}))
                calendario = cdp_eval(ws, 212, """(async () => {
                  const attendi=async (f,nome)=>{ for(let i=0;i<160;i++){ const v=f(); if(v) return v; await new Promise(ok=>setTimeout(ok,25)); } throw new Error("attesa scaduta: "+nome); };
                  const paginaPrima=pagina, DataVera=Date, esito={larghezza:innerWidth};
                  const iso=n=>{ const g=new Date(); g.setHours(12,0,0,0); g.setDate(g.getDate()+n); return `${g.getFullYear()}-${String(g.getMonth()+1).padStart(2,'0')}-${String(g.getDate()).padStart(2,'0')}`; };
                  const mia=(serie,ep,n)=>({id:serie.toLowerCase(),serie,st:1,ep,titolo:'T'+ep,iso:iso(n),giorni:n,giorno:Number(iso(n).slice(-2)),mese:'',poster:null});
                  const consiglio={tipo:'film',tmdb:9,titolo:'Consiglio',iso:iso(4),motivo:'Al cinema',link:'#/titolo/film-9',poster:null,voce:{},in_lista:false};
                  const st=(titolo,produzione,visione,prossima=null)=>({titolo,id:titolo.toLowerCase(),poster:null,produzione,visione,prossima,visti:1,totale:2});
                  const base={pronta:true,recenti:[],serie_stato:[st('Zeta','conclusa','completata'),st('Ignota','','non_iniziata'),st('Ferma','attesa','in_pari'),
                    st('Tardi','in_corso','in_visione',iso(9)),st('Presto','in_corso','non_iniziata',iso(2)),st('Chiusa','cancellata','in_visione'),st('SenzaData','in_corso','in_visione')],oggi:[mia('Oggi',1,0)],arrivo:[mia('Domani',2,1),mia('Dopo',3,3),mia('Ultimo',4,29),mia('Oltre',5,30)]};
                  let d=base, liberaConsigli, chiamate=0, richiesti=0;
                  const casella=n=>$(`.giorno:has([data-apri-giorno="${iso(n)}"])`), titoli=n=>$$('.g-titolo',casella(n)).map(x=>x.textContent);
                  try {
                    if(location.hash!=='#/home') location.hash='#/home';
                    await attendi(()=>!$('.pagina-uscite') && $('.hero h1'),'home prima del calendario');
                    USCITE_PRIMA=null;
                    pagina=async (nome,q)=>{ if(nome==='uscite'){ chiamate++; return JSON.parse(JSON.stringify(d)); }
                      if(nome==='uscite_extra'){ richiesti++; await new Promise(ok=>liberaConsigli=ok); return {attivo:true,tmdb:true,pronta:true,voci:[consiglio]}; } return paginaPrima(nome,q); };
                    location.hash='#/uscite';
                    await attendi(()=>$('.pagina-uscite .calendario'),'calendario senza consigli');
                    esito.subito=titoli(0).join()==='Oggi' && titoli(1).join()==='Domani' && !document.body.innerText.includes('Consiglio');
                    esito.conteggio=/(^|\\D)4 /.test($('.pagina-uscite .r-testa .etic').textContent);   // today + three upcoming, not the one after 30 days
                    esito.stati=$$('.gruppo-stato').map(g=>[g.dataset.stato,$$('.mini-serie b',g).map(x=>x.textContent).join()].join(':')).join(' ');
                    esito.testi=$$('.gruppo-stato .gruppo-titolo').every(x=>x.textContent.trim().length>1) && !/undefined|null/.test($('.gruppo-stato').parentElement.textContent)
                      && $$('.gruppo-stato[data-stato=in_corso] small')[0].textContent.includes(String(Number(iso(2).slice(-2))));
                    const cella=casella(1), voce=$('.g-voce',cella), striscia=$('.calendario');
                    $('.g-testa',cella).focus({preventScroll:true}); contenuto.scrollTo({top:60,behavior:'instant'}); striscia.scrollLeft=40;
                    const scorri=[contenuto.scrollTop,striscia.scrollLeft];
                    await new Promise(ok=>setTimeout(ok,1300));   // slow answer: periodic polling must not discard it
                    esito.unaRichiesta=richiesti===1;
                    liberaConsigli(); await attendi(()=>$$('.g-titolo').some(x=>x.textContent==='Consiglio'),'consigli arrivati');
                    esito.stessiNodi=cella===casella(1) && voce===$('.g-voce',casella(1)) && striscia===$('.calendario') && document.activeElement===$('.g-testa',cella);
                    esito.posizione=JSON.stringify(scorri)===JSON.stringify([contenuto.scrollTop,striscia.scrollLeft]);
                    // rinvio: l'episodio cambia giorno e non resta nel vecchio
                    d={...base,arrivo:[mia('Domani',2,1),mia('Dopo',3,5)]};
                    const agg=P.uscite(true); await new Promise(ok=>setTimeout(ok,30)); liberaConsigli(); await agg;
                    esito.rinvio=!titoli(3).includes('Dopo') && titoli(5).includes('Dopo') && $$('.g-titolo').filter(x=>x.textContent==='Dopo').length===1;
                    // mezzanotte con dati ancora di ieri
                    const ieri=iso(0), domani=iso(1);
                    window.Date=class extends DataVera { constructor(...a){ super(...(a.length?a:[DataVera.now()+864e5])); } static now(){ return DataVera.now()+864e5; } };
                    const notte=P.uscite(true); await new Promise(ok=>setTimeout(ok,30)); liberaConsigli(); await notte;
                    esito.mezzanotte=$('.giorno.oggi [data-apri-giorno]').dataset.apriGiorno===domani && $('.giorno.oggi .g-titolo').textContent==='Domani' && !$(`[data-apri-giorno="${ieri}"]`);
                    window.Date=DataVera;
                    // riapertura immediata, prima di qualunque risposta
                    location.hash='#/da_recuperare'; await attendi(()=>location.hash==='#/da_recuperare' && !$('.pagina-uscite'),'altra pagina');
                    pagina=async (nome,q)=>nome==='uscite' ? new Promise(()=>{}) : paginaPrima(nome,q);
                    location.hash='#/uscite'; await attendi(()=>$('.pagina-uscite .calendario'),'riapertura');
                    esito.riapre=titoli(1).join()==='Domani';
                    if(innerWidth<=640){
                      const s=$('.calendario'); s.scrollLeft=0; const r=s.getBoundingClientRect();
                      esito.giorniVisibili=$$('.giorno').filter(g=>g.getBoundingClientRect().right<=r.right+1).length;
                      esito.tocco=$$('.g-testa').every(b=>{const x=b.getBoundingClientRect(); return x.height>=44 && x.width>=44;});
                      esito.dentro=document.documentElement.scrollWidth<=innerWidth+1;
                    }
                    return esito;
                  } catch(e) { return {errore:String(e), esito}; } finally { window.Date=DataVera; pagina=paginaPrima; USCITE_PRIMA=null; location.hash='#/home';
                    for(let i=0;i<120 && !($('#film-home .card') && $('.hero h1'));i++) await new Promise(ok=>setTimeout(ok,50));
                    await new Promise(ok=>setTimeout(ok,800)); }
                })()""")
                assert calendario.get("larghezza") == larghezza and all(calendario.get(x) for x in (
                    "subito", "conteggio", "unaRichiesta", "stessiNodi", "posizione", "rinvio", "mezzanotte", "riapre", "testi")), calendario
                assert calendario["stati"] == "in_corso:Presto,Tardi,SenzaData attesa:Ferma conclusa:Chiusa,Zeta :Ignota", calendario
                if larghezza == 390:
                    assert calendario["giorniVisibili"] >= 2 and calendario["tocco"] and calendario["dentro"], calendario
        finally:
            invia_frame(ws, json.dumps({"id": 213, "method": "Emulation.clearDeviceMetricsOverride"}))
        # 24.12: the "PC not responding" notice starts below the fixed search bar and covers nothing, with or without cached rows.
        try:
            for larghezza, altezza in ((390, 844), (412, 915), (720, 800), (1440, 900)):
                invia_frame(ws, json.dumps({"id": 208, "method": "Emulation.setDeviceMetricsOverride",
                    "params": {"width": larghezza, "height": altezza, "deviceScaleFactor": 1, "mobile": False}}))
                fuori_linea = cdp_eval(ws, 209, """(async () => {
                  const attendi=async (f,nome)=>{ for(let i=0;i<160;i++){ const v=f(); if(v) return v; await new Promise(ok=>setTimeout(ok,50)); } throw new Error("attesa scaduta: "+nome); };
                  try {
                    location.hash='#/home'; await attendi(()=>location.hash==='#/home' && $('#film-home .card') && $('.hero h1'),'home');
                    const esito={larghezza:innerWidth};
                    for(const mantieni of [true,false]){
                      // The fixture server is online: a Home reply still in flight correctly removes the notice. Show it again.
                      for(let i=0;i<20;i++){
                        mostraAvvisoHome(true,mantieni); contenuto.scrollTo({top:0,behavior:'instant'});
                        await new Promise(ok=>setTimeout(ok,100));
                        if($('#home-connessione') && (!mantieni || $('.hero'))) break;
                      }
                      const a=$('#home-connessione'), limite=Math.max($('#cerca-input').getBoundingClientRect().bottom,innerWidth>640?$('#barra').getBoundingClientRect().bottom:0);
                      const visibile=e=>{ const r=e.getBoundingClientRect(); return r.top>=limite && r.bottom<=innerHeight &&
                        [[.5,.5],[.1,.2],[.9,.8]].every(([x,y])=>e.contains(document.elementFromPoint(r.left+r.width*x,r.top+r.height*y))); };
                      const hero=$('.hero'), sotto=a.getBoundingClientRect();
                      esito[mantieni?'conDati':'senzaDati']={testo:[...a.querySelectorAll('p')].every(visibile), pulsante:visibile($('button',a)),
                        vicino:sotto.top-limite<=48, ordine:!mantieni || hero.getBoundingClientRect().top>=sotto.bottom};
                    }
                    return esito;
                  } catch(e) { return {errore:String(e)}; } finally { HOME=null; await paginaHome(); }
                })()""")
                assert fuori_linea.get("larghezza") == larghezza and all(
                    v for fase in ("conDati", "senzaDati") for v in (fuori_linea.get(fase) or {"assente": False}).values()), fuori_linea
        finally:
            invia_frame(ws, json.dumps({"id": 210, "method": "Emulation.clearDeviceMetricsOverride"}))
        # Owner finding on beta.25: posters keep 2:3 and the featured backdrop shows most of its height, top included.
        try:
            for larghezza, altezza in ((390, 844), (1000, 700), (1440, 900), (1920, 1019)):
                invia_frame(ws, json.dumps({"id": 218, "method": "Emulation.setDeviceMetricsOverride",
                    "params": {"width": larghezza, "height": altezza, "deviceScaleFactor": 1, "mobile": False}}))
                misure = cdp_eval(ws, 219, """(async () => {
                  for(let i=0;i<160 && !($('.hero-slide.attiva .hero-img') && $('.card-continua > .imm'));i++) await new Promise(ok=>setTimeout(ok,50));
                  const img=$('.hero-slide.attiva .hero-img'), era=img.classList.contains('locandina');
                  img.classList.remove('locandina');
                  const r=img.getBoundingClientRect(), hero=$('.hero').getBoundingClientRect(), y=parseFloat(getComputedStyle(img).backgroundPositionY);
                  const intera=Math.max(r.height, r.width*9/16);
                  const esito={larghezza:innerWidth, vista:r.height/intera, sopra:(intera-r.height)*y/100/intera, bordo:Math.abs(r.right-hero.right),
                    copertine:$$('.card-continua > .imm').map(e=>{const q=e.getBoundingClientRect(); return q.height/q.width;})};
                  img.classList.toggle('locandina', era); return esito;
                })()""")
                assert misure["larghezza"] == larghezza and misure["copertine"] and all(1.47 <= x <= 1.53 for x in misure["copertine"]), misure
                assert larghezza == 390 or (misure["vista"] >= .6 and misure["sopra"] <= .06 and misure["bordo"] <= 2), misure
        finally:
            invia_frame(ws, json.dumps({"id": 220, "method": "Emulation.clearDeviceMetricsOverride"}))
        # 24.09: online seasons are selectable, read only; a late answer never replaces the current season.
        online = cdp_eval(ws, 204, """(async () => {
          const attendi=async (f,nome)=>{ for(let i=0;i<120;i++){ const v=f(); if(v) return v; await new Promise(ok=>setTimeout(ok,50)); } throw new Error("attesa scaduta: "+nome); };
          const paginaPrima=pagina, titoli=()=>$$('#episodi .ep .t').map(x=>x.textContent);
          const tessera=n=>$(`#stagioni [data-st="${n}"]`), scelta=()=>$('#stagioni [aria-pressed="true"]').dataset.st;
          try {
            location.hash='#/titolo/serie-4';
            await attendi(()=>titoli()[0]==='Online 1.1','prima stagione');
            const esito={iniziale:scelta(),comandi:$$('#episodi button').length};
            tessera(2).click();
            await attendi(()=>titoli()[0]==='Online 2.1','seconda stagione');
            esito.seconda=scelta(); esito.titolo=$('.titolo-stagione').textContent; esito.episodi=titoli().length;
            $('#episodi .ep').click();
            esito.dettaglio=$('#modale, .modale')?.innerText.includes('Trama di prova') && !$('#ep-visto') && !$('#ep-guarda');
            chiudiModale();
            let libera; const blocco=new Promise(ok=>libera=ok);
            pagina=async (nome,q)=>{ const d=await paginaPrima(nome,q); if(q.endsWith('st=3')) await blocco; return d; };
            tessera(3).click(); tessera(5).click();
            await attendi(()=>titoli()[0]==='Online 5.1','quinta stagione');
            libera(); await new Promise(ok=>setTimeout(ok,300));
            esito.dopoGara=[scelta(),titoli()[0]];
            pagina=async (nome,q)=>{ if(nome==='titolo_stagione') throw new Error('rete assente'); return paginaPrima(nome,q); };
            tessera(6).click();
            await attendi(()=>$('#episodi [role=alert] button'),'errore');
            pagina=paginaPrima; $('#episodi [role=alert] button').click();
            await attendi(()=>titoli()[0]==='Online 6.1','riprova');
            return esito;
          } catch(e) { return {errore:String(e), testo:$('#contenuto').innerText.slice(0,300)}; }
          finally { pagina=paginaPrima; }
        })()""")
        assert online == {"iniziale": "1", "comandi": 0, "seconda": "2", "titolo": online.get("titolo"), "episodi": 3,
                          "dettaglio": True, "dopoGara": ["5", "Online 5.1"]}, online
        assert "2" in online["titolo"] and "3" in online["titolo"], online
        # 24.04/24.08: season command inside the content column at half width, text contrast on both tile states.
        meta = cdp_eval(ws, 205, """(async () => {
          const attendi=async f=>{ for(let i=0;i<120;i++){ const v=f(); if(v) return v; await new Promise(ok=>setTimeout(ok,50)); } throw new Error('attesa scaduta'); };
          const lum=c=>{ const v=c.match(/[\\d.]+/g).slice(0,3).map(x=>{x/=255; return x<=.03928?x/12.92:((x+.055)/1.055)**2.4;}); return .2126*v[0]+.7152*v[1]+.0722*v[2]; };
          const contrasto=(a,b)=>{ const [x,y]=[lum(a),lum(b)].sort((p,q)=>q-p); return (x+.05)/(y+.05); };
          const cornice=document.createElement('iframe');
          cornice.style.cssText='position:fixed;left:0;top:0;width:960px;height:800px;z-index:9999';
          cornice.src=location.href.split('#')[0]+'#/serie/'+encodeURIComponent('SERIE_PROVA');
          document.body.append(cornice);
          try {
            const d=await attendi(()=>cornice.contentDocument?.querySelector('#b-stagione-vista') && cornice.contentDocument);
            const r=x=>d.querySelector(x).getBoundingClientRect(), bottone=r('#b-stagione-vista'), colonna=r('#episodi'), titolo=r('.titolo-stagione');
            const contrasti=[...d.querySelectorAll('.ps-riga button')].flatMap(b=>{ const f=cornice.contentWindow.getComputedStyle(b).backgroundColor;
              return [b,...b.children].map(x=>contrasto(cornice.contentWindow.getComputedStyle(x).color,f)); });
            // Wide window, few seasons (two, whatever the provider returned): choice and command share one row.
            cornice.style.width='1400px';
            cornice.contentWindow.eval("SERIE={...SERIE,stagioni:SERIE.stagioni.slice(0,2)}; disegnaStagioni()");
            await new Promise(ok=>setTimeout(ok,300));
            const largo=r('#b-stagione-vista'), tessera=r('.ps-riga'), rigaUnica=largo.top<tessera.bottom && largo.bottom>tessera.top
              && r('#episodi').top-tessera.top<=110 && Math.abs(largo.right-r('#episodi').right)<=1;
            return {rigaUnica, allineato:Math.abs(bottone.right-colonna.right)<=1 && Math.abs(titolo.left-colonna.left)<=1
              && Math.abs((bottone.top+bottone.bottom)/2-(titolo.top+titolo.bottom)/2)<=2 && bottone.bottom<=colonna.top,
              contrasto:Math.min(...contrasti), quanti:contrasti.length};
          } catch(e) { return {errore:String(e)}; } finally { cornice.remove(); }
        })()""".replace("SERIE_PROVA", sid))
        assert meta.get("allineato") and meta.get("rigaUnica") and meta.get("quanti", 0) >= 6 and meta.get("contrasto", 0) >= 4.5, meta
        # F25.04: contradicted titles are listed as text and the owner decides who is right.
        conflitto = cdp_eval(ws, 214, """(async () => {
          const paginaPrima=pagina, faiPrima=fai, chiamate=[], esito={};
          try {
            pagina=async (...a)=>{ const d=await paginaPrima(...a); return a[0]==='impostazioni' ? {...d,verifica_storico:{conflitto:true,revisione:5,contesto:['f',1],voci:['<b>Film</b> (2008)','Serie S01E02']}} : d; };
            fai=async (...a)=>{ chiamate.push(a); return {ok:true}; };
            location.hash='#/impostazioni/backup';
            for(let i=0;i<120 && !(location.hash==='#/impostazioni/backup' && $('#b-bk-ora'));i++) await new Promise(ok=>setTimeout(ok,50));
            for(const scelta of ['storico','da_vedere']){
              await P.impostazioni('profili');
              await $('#b-verifica-storico').onclick();
              const righe=$$('.elenco-conflitto li');
              esito[scelta]=righe.map(x=>x.textContent).join('|')==='<b>Film</b> (2008)|Serie S01E02' && !$('.elenco-conflitto b') && !$('#modale').hidden && $$('[data-conflitto]').length===2;
              await $(`[data-conflitto="${scelta}"]`).onclick();
              esito[scelta]=esito[scelta] && $('#modale').hidden;
            }
            return {...esito,chiamate};
          } catch(e) { return {errore:String(e),esito}; } finally { pagina=paginaPrima; fai=faiPrima; await P.impostazioni('backup'); }
        })()""")
        assert conflitto.get("storico") and conflitto.get("da_vedere"), conflitto
        assert conflitto["chiamate"] == [["verifica_storico", {"conferma": True, "revisione": 5, "contesto": ["f", 1], "scelta": x}]
                                         for x in ("storico", "da_vedere")], conflitto
        # 24.06 and bell: the running application, real routes, links and history.
        ritorno = cdp_eval(ws, 203, """(async () => {
          const esito={}, pausa=ms=>new Promise(ok=>setTimeout(ok,ms));
          const attendi=async (f,nome)=>{ for(let i=0;i<120;i++){ const v=f(); if(v) return v; await pausa(50); } throw new Error("attesa scaduta: "+nome); };
          const casa=()=>attendi(()=>location.hash==='#/home' && $('#film-home .card') && $('.hero h1'),'home');
          let fase='', destinazione='';
          const scheda=()=>attendi(()=>$('.scheda-indietro') && $('.scheda-info h1'),'scheda');
          const apriScheda=async (p,nome)=>{
            fase=nome; destinazione=p.href;
            esito.linkConnesso=p.link.isConnected;
            if (nome==='ricambio') {
              // Replace the clicked node and change both scroll offsets before hashchange,
              // as an asynchronous Home refresh can do after the user activates a card.
              p.link.addEventListener('click', ev=>{
                ev.preventDefault();
                const riga=p.link.closest('.scorri');
                p.link.replaceWith(p.link.cloneNode(true));
                riga.scrollTo({left:0,behavior:'instant'});
                contenuto.scrollTo({top:0,behavior:'instant'});
                esito.ricambioStaccato=!p.link.isConnected;
                location.hash=p.href;
              },{once:true});
            }
            p.link.click(); await scheda();
          };
          const alto=()=>Math.round(contenuto.scrollTop), dove=href=>{const a=$$('#scopri-libreria a.card, #scopri-libreria .card > a.card-link').find(x=>x.getAttribute('href')===href).getBoundingClientRect(); return [Math.round(a.top),Math.round(a.left)];};
          const prepara=async ()=>{
            const riga=await attendi(()=>$('#scopri-libreria .scorri'),'libreria');
            await pausa(700);
            riga.scrollTo({left:200,behavior:'instant'});
            contenuto.scrollTo({top:contenuto.scrollTop+riga.getBoundingClientRect().top-innerHeight/3,behavior:'instant'});
            await pausa(400);
            const link=$$('a.card, .card > a.card-link',riga).find(a=>{const r=a.getBoundingClientRect(); return r.left>200 && r.right<innerWidth-80;});
            const href=link.getAttribute('href');
            return {punto:dove(href), href, link, scorso:alto()};
          };
          try {
            location.hash='#/home'; await casa();
            for(const [nome,torna] of [['pulsante',()=>$('.scheda-indietro').click()],['cronologia',()=>history.back()],['ricambio',()=>$('.scheda-indietro').click()],['attesa',()=>history.back()],['tardi',()=>history.back()]]){
              const p=await prepara();
              if(nome==='attesa'){
                // The PC answers «still preparing, no rows» while a card has the focus: the rows on screen stay known.
                const vera=window.fetch; let servita=false;
                window.fetch=async(u,o)=>{ if(!String(u).includes('home_scopri')||servita) return vera(u,o); servita=true; return new Response(JSON.stringify({attesa:true,consigliati:[],online:[],libreria:[]}),{headers:{'Content-Type':'application/json'}}); };
                p.link.focus({preventScroll:true}); await caricaScopriHome(); window.fetch=vera; esito.attesaServita=servita;
              }
              await apriScheda(p,nome); esito[nome+'Scheda']=alto();
              if(nome==='tardi') SCOPRI=null;   // the rows arrive only after the page: the place is found again then
              // For whoever reads a failure: every drawing of the page and every movement after the return.
              const eventi=[], t0=performance.now(), nota=x=>eventi.length<40&&eventi.push(Math.round(performance.now()-t0)+' '+x);
              const vede=new MutationObserver(m=>{ if(m.some(x=>x.target===contenuto)) nota('page '+(contenuto.firstElementChild?.className||'')+' '+Math.round(contenuto.scrollHeight)); });
              vede.observe(contenuto,{childList:true});
              const corre=()=>nota('scroll '+alto()), cambia=()=>nota('hash '+location.hash.slice(0,8)), fuoca=ev=>nota('focus '+(ev.target.tagName||'')+' '+(ev.target.getAttribute?.('href')===p.href));
              contenuto.addEventListener('scroll',corre); window.addEventListener('hashchange',cambia,true); document.addEventListener('focusin',fuoca);
              torna(); await casa();
              // The rows come with an answer of their own, late on a busy computer: what is measured is where they put the card.
              await attendi(()=>$$('#scopri-libreria a.card, #scopri-libreria .card > a.card-link').some(x=>x.getAttribute('href')===p.href),'righe '+nome); await pausa(400);
              vede.disconnect(); contenuto.removeEventListener('scroll',corre); window.removeEventListener('hashchange',cambia,true); document.removeEventListener('focusin',fuoca);
              esito[nome]=[p.scorso,p.punto,dove(p.href),document.activeElement?.getAttribute('href')===p.href];
              if(!esito[nome][3]) esito[nome+'Eventi']=eventi;
            }
            // A row above appears or goes away while one looks further down: the row in front stays where it is.
            await prepara();
            const ferma=()=>Math.round($('#scopri-libreria').getBoundingClientRect().top), vuota={...HOME,continua:[]}, piena={...HOME};
            esito.sopra=[ferma()]; aggiornaFileHome(vuota); esito.sopra.push(ferma()); aggiornaFileHome(piena); esito.sopra.push(ferma(), $('#continua-home').offsetHeight);
            const p=await prepara(); await apriScheda(p,'menu');
            $('#barra a[data-pagina="home"]').click(); await casa(); await pausa(400);
            esito.menu=alto();
            // Bell: open, content, keyboard dismissal, read state and destination.
            const campana=$('#campana'); await aggiornaStato(); esito.nuovePrima=!$('#campana-nuove').hidden;
            campana.click(); await attendi(()=>$('#pannello-notifiche .notifica'),'notifiche');
            esito.voci=$$('#pannello-notifiche .notifica').length;
            const q=$('#pannello-notifiche').getBoundingClientRect(); esito.dentro=q.left>=0&&q.right<=innerWidth&&q.bottom<=innerHeight;
            await attendi(()=>$('#campana-nuove').hidden,'lette'); await aggiornaStato(); esito.nuoveDopo=!$('#campana-nuove').hidden;
            document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));
            esito.chiusa=!$('#pannello-notifiche') && document.activeElement===campana && campana.getAttribute('aria-expanded')==='false';
            campana.click(); (await attendi(()=>$('#pannello-notifiche a.notifica[href="#/uscite"]'),'collegamento')).click();
            await attendi(()=>location.hash==='#/uscite','calendario'); await pausa(150); esito.portaAlCalendario=!$('#pannello-notifiche');
            campana.click(); const via=await attendi(()=>$('#pannello-notifiche [data-notifica-via]'),'cancella');
            const rv=via.getBoundingClientRect(); esito.viaGrande=rv.width>=44&&rv.height>=44&&rv.right<=innerWidth;
            via.click(); await attendi(()=>$$('#pannello-notifiche .notifica').length===esito.voci-1,'una in meno');
            $('[data-notifiche-via]').click(); await attendi(()=>$('#pannello-notifiche .notifiche-vuote')&&!$('#pannello-notifiche .notifica'),'tutte via');
            esito.cancellate=(await api('/api/pagina?nome=notifiche')).voci.length===0; document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));
          } catch(e) {
            esito.errore=String(e);
            esito.diagnosi={fase,rotta:rotta().pagina,destinazione:destinazione.split('/')[1]||'',
              rottaAttesa:location.hash===destinazione,linkConnesso:esito.linkConnesso,
              home:!!$('#scopri-libreria'),scheda:!!$('.scheda-info'),indietro:!!$('.scheda-indietro'),
              titolo:!!$('.scheda-info h1'),attesa:!!$('.attesa'),modale:!!$('#modale:not([hidden])')};
          }
          location.hash='#/impostazioni/backup';
          await attendi(()=>$('.impostazioni-menu') && $('#b-bk-ora') && !$('#impostazioni-backup').hidden,'impostazioni');
          return esito;
        })()""")
        print("Home return and bell:", json.dumps(ritorno))
        assert ritorno and not ritorno.get("errore"), ritorno
        assert ritorno["viaGrande"] and ritorno["cancellate"], ritorno
        assert ritorno["ricambioStaccato"] and ritorno["attesaServita"], ritorno
        for modo in ("pulsante", "cronologia", "ricambio", "attesa", "tardi"):
            scorso, prima, dopo, fuoco = ritorno[modo]   # what counts is where the opened card is on screen
            assert scorso > 300 and all(abs(a - b) <= 2 for a, b in zip(prima, dopo)) and fuoco and ritorno[modo + "Scheda"] == 0, ritorno
        assert ritorno["menu"] == 0, ritorno
        assert max(ritorno["sopra"][:3]) - min(ritorno["sopra"][:3]) <= 2 and ritorno["sopra"][3] > 100, ritorno["sopra"]
        assert ritorno["voci"] >= 2 and ritorno["dentro"] and ritorno["nuovePrima"] and not ritorno["nuoveDopo"], ritorno
        assert ritorno["chiusa"] and ritorno["portaAlCalendario"], ritorno
        esiti["ritorno_home_campanella"] = ritorno
        clic = cdp_eval(ws, 3, """(async () => {
          const input=document.querySelector('#cerca-impostazione');
          if(!input) return {errore:'input ricerca assente'};
          window.__inputPrima=input;
          document.querySelector('[data-sezione="generale"]').click();
          await new Promise(ok=>setTimeout(ok,350));
          const stessoNodo=document.querySelector('#cerca-impostazione')===window.__inputPrima;
          const hash=location.hash;
          input.value='__nessuna_impostazione_con_questo_nome__';
          input.dispatchEvent(new Event('input',{bubbles:true}));
          await new Promise(ok=>setTimeout(ok,150));
          const messaggioVuoto=!document.querySelector('#impostazioni-vuoto').hidden;
          input.value='';
          input.dispatchEvent(new Event('input',{bubbles:true}));
          await new Promise(ok=>setTimeout(ok,150));
          const schedeRipristinate=[...document.querySelectorAll('.impostazioni-tab')].every(b=>!b.hidden);
          const generaleRipristinata=!document.querySelector('#impostazioni-generale').hidden;
          history.back();
          await new Promise(ok=>setTimeout(ok,450));
          return {stessoNodo,hash,messaggioVuoto,schedeRipristinate,generaleRipristinata,
            indietro:location.hash,backupDopoIndietro:!document.querySelector('#impostazioni-backup').hidden,
            stessoNodoDopoIndietro:document.querySelector('#cerca-impostazione')===window.__inputPrima};
        })()""")
        assert clic and clic.get("stessoNodo"), f"Il clic su una scheda ha ridisegnato la pagina: {clic}"
        assert clic.get("hash") == "#/impostazioni/generale" and clic.get("generaleRipristinata"), f"Hash/pannello non aggiornati: {clic}"
        assert clic.get("messaggioVuoto") and clic.get("schedeRipristinate"), f"Ricerca vuota o reset ricerca non funzionante: {clic}"
        assert clic.get("indietro") == "#/impostazioni/backup" and clic.get("backupDopoIndietro") and clic.get("stessoNodoDopoIndietro"), f"Indietro non ripristina la sezione senza rerender: {clic}"
        # Q25.05: actual browser Tab traversal, without activating any action.
        cdp_eval(ws, 70, """(() => {
          document.querySelector('#cerca-impostazione').focus();
          return true;
        })()""")
        percorso_focus = []
        for passo in range(18):
            for tipo in ("keyDown", "keyUp"):
                cdp_comando(ws, 71, "Input.dispatchKeyEvent",
                            {"type": tipo, "key": "Tab", "code": "Tab",
                             "windowsVirtualKeyCode": 9, "nativeVirtualKeyCode": 9})
            focus = cdp_eval(ws, 72, """(() => {
              const e = document.activeElement;
              return {sezione:e.dataset.sezione || "", id:e.id,
                nascosto:!!e.closest('[hidden], [inert]'),
                disabilitato:!!e.disabled};
            })()""")
            assert focus and not focus["nascosto"] and not focus["disabilitato"], focus
            percorso_focus.append(focus)
        print("Q25.05 keyboard traversal:", json.dumps(percorso_focus))
        esiti["q25_tastiera"] = percorso_focus
        assert {f["sezione"] for f in percorso_focus} >= {
            "generale", "visione", "riposo", "pulizia", "notifiche", "telefono", "profili", "backup", "avanzate"
        }, percorso_focus
        # End the keyboard fixture in the document, not in browser chrome.
        cdp_comando(ws, 73, "Page.bringToFront")
        assert cdp_eval(ws, 74, """(() => {
          const input = document.querySelector('#cerca-impostazione');
          input.focus();
          return document.activeElement === input && document.hasFocus();
        })()"""), "Settings keyboard fixture did not restore document focus"
        # Q25.05: measure rendered text and theme tokens, not screenshot existence.
        accessibilita = cdp_eval(ws, 75, """(() => {
          const root = getComputedStyle(document.documentElement);
          const rgb = name => root.getPropertyValue(name).trim().match(/^#[0-9a-f]{6}$/i)?.[0];
          const lum = hex => [1,3,5].map(i => parseInt(hex.slice(i,i+2),16)/255)
            .map(v => v<=.04045?v/12.92:((v+.055)/1.055)**2.4)
            .reduce((a,v,i)=>a+v*[.2126,.7152,.0722][i],0);
          const fondo = rgb('--fondo');
          const contrasto = {};
          for (const nome of ['--testo','--tenue','--debole']) {
            const colore = rgb(nome);
            if (!fondo || !colore) throw Error('Theme token missing: '+nome);
            const a=lum(fondo), b=lum(colore);
            contrasto[nome]=(Math.max(a,b)+.05)/(Math.min(a,b)+.05);
          }
          const testi = [...document.querySelectorAll('.impostazioni-menu [data-sezione]')]
            .filter(e=>e.getClientRects().length).map(e=>({
              sezione:e.dataset.sezione, testo:e.textContent.trim(),
              tagliato:e.scrollWidth>e.clientWidth+1 || e.scrollHeight>e.clientHeight+1
            }));
          return {lingua:document.documentElement.lang, contrasto, testi};
        })()""")
        assert accessibilita and accessibilita["testi"], accessibilita
        assert all(v >= 4.5 for v in accessibilita["contrasto"].values()), accessibilita
        print("Q25.05 theme and current-language clipping:", json.dumps(accessibilita))
        esiti["q25_accessibilita"] = accessibilita
        assert not any(t["tagliato"] for t in accessibilita["testi"]), accessibilita
        # Q25.05: measure actual foreground and composited solid ancestor backgrounds.
        composito = cdp_eval(ws, 76, """(() => {
          const rgba = s => {
            const m = s.match(/^rgba?\\(([^)]+)\\)$/);
            if (!m) throw Error('Unsupported computed color: '+s);
            const v=m[1].split(',').map(Number);
            return [v[0],v[1],v[2],v.length===4?v[3]:1];
          };
          const over=(a,b)=>a.slice(0,3).map((v,i)=>v*a[3]+b[i]*(1-a[3])).concat(1);
          const lum=c=>c.slice(0,3).map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4)
            .reduce((a,v,i)=>a+v*[.2126,.7152,.0722][i],0);
          return [...document.querySelectorAll('.impostazioni-menu [data-sezione]')]
            .filter(e=>e.getClientRects().length).map(e=>{
              const chain=[]; for(let n=e;n;n=n.parentElement) chain.unshift(getComputedStyle(n));
              const unsupported=chain.some(s=>s.backgroundImage!=='none'||Number(s.opacity)!==1);
              let bg=[255,255,255,1]; for(const s of chain) bg=over(rgba(s.backgroundColor),bg);
              const fg=over(rgba(getComputedStyle(e).color),bg);
              const a=lum(bg),b=lum(fg);
              return {sezione:e.dataset.sezione,unsupported,ratio:(Math.max(a,b)+.05)/(Math.min(a,b)+.05)};
            });
        })()""")
        print("Q25.05 composited solid backgrounds:", json.dumps(composito))
        assert composito and all(x["unsupported"] or x["ratio"] >= 4.5 for x in composito), composito
        esiti["q25_contrasto_composito"] = composito
        # Q25.06: repeated real settings navigation, with browser heap and resource counts.
        cdp_comando(ws, 77, "Performance.enable")
        campioni_nav = []
        try:
            for ciclo in range(3):
                misura_nav = cdp_eval(ws, 78, """(async () => {
                  const before=performance.getEntriesByType('resource').length;
                  const start=performance.now();
                  for(const section of ['generale','backup']) {
                    const tab=document.querySelector('[data-sezione="'+section+'"]');
                    if(!tab) throw Error('Missing settings tab '+section);
                    tab.click();
                    const deadline=performance.now()+2000;
                    while(location.hash!=='#/impostazioni/'+section ||
                          document.querySelector('#impostazioni-'+section).hidden) {
                      if(performance.now()>deadline) throw Error('Navigation incomplete '+section);
                      await new Promise(ok=>setTimeout(ok,25));
                    }
                  }
                  await new Promise(ok=>setTimeout(ok,150));
                  return {elapsed_ms:performance.now()-start,
                    resource_entries_delta:performance.getEntriesByType('resource').length-before,
                    same_input:document.querySelector('#cerca-impostazione')===window.__inputPrima,
                    dialogs:document.querySelectorAll('dialog[open]').length};
                })()""")
                assert misura_nav and misura_nav["same_input"], misura_nav
                metriche = cdp_comando(ws, 79, "Performance.getMetrics")
                campioni_nav.append({"navigation": misura_nav, "metrics": metriche})
        finally:
            cdp_comando(ws, 77, "Performance.disable")
        print("Q25.06 repeated settings navigation:", json.dumps(campioni_nav))
        esiti["q25_navigazione"] = campioni_nav
        # Q25.05: English label geometry stress fixture, restoring the real Italian DOM.
        # This is not a substitute for switching the real translation catalog.
        bilingue = cdp_eval(ws, 83, """(() => {
          const labels={generale:'General',visione:'Playback',pulizia:'Cleanup and space',
            notifiche:'Notifications',telefono:'Phone and TV',profili:'Profiles',backup:'Backup and versions',
            riposo:'Sleep and night',avanzate:'Advanced'};
          const tabs=[...document.querySelectorAll('.impostazioni-menu [data-sezione]')];
          const results=[];
          for(const tab of tabs) {
            const walker=document.createTreeWalker(tab,NodeFilter.SHOW_TEXT);
            const nodes=[]; while(walker.nextNode()) if(walker.currentNode.nodeValue.trim()) nodes.push(walker.currentNode);
            if(nodes.length!==1) throw Error('Unexpected label structure '+tab.dataset.sezione);
            const node=nodes[0], original=node.nodeValue;
            try {
              node.nodeValue=labels[tab.dataset.sezione];
              results.push({section:tab.dataset.sezione,text:node.nodeValue,
                clipped:tab.scrollWidth>tab.clientWidth+1||tab.scrollHeight>tab.clientHeight+1});
            } finally {node.nodeValue=original;}
          }
          return results;
        })()""")
        assert bilingue and len(bilingue)==9 and not any(x["clipped"] for x in bilingue), bilingue
        print("Q25.05 English geometry fixture:", json.dumps(bilingue))
        esiti["q25_inglese_fixture"] = bilingue
        # Exercise the actual language loader and renderer with real catalog files,
        # intercepting only the active-catalog endpoint in this isolated browser.
        cambio = cdp_eval(ws, 84, """(async () => {
          const originalFetch=window.fetch;
          const originalLang=LINGUA_WEB;
          const originalCatalog=CATALOGO_WEB;
          const results=[];
          try {
            for(const lang of ['en','it']) {
              const response=await originalFetch('/traduzioni/'+lang+'.json',{cache:'no-store'});
              if(!response.ok) throw Error('Catalog unavailable '+lang);
              const catalog=await response.json();
              window.fetch=(url,options)=>String(url)==='/traduzioni/attiva.json'
                ? Promise.resolve(new Response(JSON.stringify({...catalog,__lingua__:lang}),
                    {headers:{'Content-Type':'application/json'}}))
                : originalFetch(url,options);
              await sincronizzaLingua(lang);
              const tabs=[...document.querySelectorAll('.impostazioni-menu [data-sezione]')];
              results.push({lang:document.documentElement.lang,expected:lang,
                tabs:tabs.map(e=>({section:e.dataset.sezione,text:e.textContent.trim(),
                  clipped:e.scrollWidth>e.clientWidth+1||e.scrollHeight>e.clientHeight+1}))});
            }
          } finally {
            window.fetch=originalFetch;
            CATALOGO_WEB=originalCatalog;
            LINGUA_WEB=originalLang;
            document.documentElement.lang=originalLang;
            await vai({ridisegna:true});
            window.__inputPrima=document.querySelector('#cerca-impostazione');
          }
          return results;
        })()""")
        assert cambio and len(cambio)==2, cambio
        assert all(x["lang"]==x["expected"] and len(x["tabs"])==9
                   and not any(t["clipped"] for t in x["tabs"]) for x in cambio), cambio
        assert cambio[0]["tabs"] != cambio[1]["tabs"], cambio
        print("Q25.05 actual catalog rendering:", json.dumps(cambio))
        esiti["q25_cambio_lingua"] = cambio
        # Q25.07: actual browser video decode, isolated generated clip.
        # Baseline only: no arbitrary performance thresholds or live media.
        with tempfile.TemporaryDirectory(prefix="q25-video-copy-") as directory:
            source = Path(directory) / "source.bin"
            target = Path(directory) / "target.bin"
            payload = bytes(range(256)) * 4096
            source.write_bytes(payload * 16)
            expected = hashlib.sha256(source.read_bytes()).hexdigest()
            stop_copy = threading.Event()
            ready_copy = threading.Event()
            def disk_copy():
                count = 0
                started = time.perf_counter()
                while not stop_copy.is_set():
                    with source.open("rb") as inp, target.open("wb") as out:
                        for chunk in iter(lambda: inp.read(1024 * 1024), b""):
                            out.write(chunk)
                    assert hashlib.sha256(target.read_bytes()).hexdigest() == expected
                    count += 1
                    ready_copy.set()
                    stop_copy.wait(.02)
                return {"verified_copies": count, "bytes": count * source.stat().st_size,
                        "elapsed_s": time.perf_counter() - started}
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(disk_copy)
                try:
                    assert ready_copy.wait(10), "Disk copy did not start"
                    playback = cdp_eval(ws, 85, """(async () => {
                      const canvas=document.createElement('canvas');
                      canvas.width=320; canvas.height=180;
                      const ctx=canvas.getContext('2d');
                      const stream=canvas.captureStream(24);
                      const video=document.createElement('video');
                      video.muted=true; video.playsInline=true;
                      video.style.cssText='position:fixed;left:0;top:0;width:320px;height:180px;z-index:99999';
                      let url, timer, recorder;
                      try {
                        const chunks=[];
                        recorder=new MediaRecorder(stream);
                        const recorded=new Promise((resolve,reject)=>{
                          recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)};
                          recorder.onstop=resolve; recorder.onerror=reject;
                        });
                        let frame=0;
                        const draw=()=>{ctx.fillStyle=frame++%2?'#123456':'#abcdef';
                          ctx.fillRect(0,0,320,180);ctx.fillStyle='white';ctx.fillRect(frame%300,20,20,20)};
                        draw(); recorder.start(); timer=setInterval(draw,1000/24);
                        await new Promise(ok=>setTimeout(ok,1500));
                        clearInterval(timer); recorder.stop(); await recorded;
                        const blob=new Blob(chunks,{type:recorder.mimeType});
                        if(!blob.size)throw Error('Empty generated video');
                        url=URL.createObjectURL(blob); document.body.append(video);
                        const result=[];
                        for(const concurrent of [false,true]){
                          let waiting=0, stalled=0, bytes=0, copyTimer;
                          const onWait=()=>waiting++, onStall=()=>stalled++;
                          video.addEventListener('waiting',onWait);video.addEventListener('stalled',onStall);
                          try {
                            video.src=url;
                            const start=performance.now();
                            
                            const ended=new Promise((resolve,reject)=>{
                              video.onended=resolve;video.onerror=()=>reject(Error('Video decode failed'));
                            });
                            if(concurrent)copyTimer=setInterval(()=>{
                              const a=new Uint8Array(1024*1024);a.fill(37);
                              const b=a.slice();if(b[0]!==37||b[b.length-1]!==37)throw Error('Copy mismatch');
                              bytes+=b.length;
                            },20);
                            await video.play();
                            await Promise.race([ended,new Promise((_,reject)=>setTimeout(()=>reject(Error('Playback timeout')),12000))]);
                            const q=video.getVideoPlaybackQuality();
                            result.push({concurrent,waiting,stalled,frames:q.totalVideoFrames,
                              dropped:q.droppedVideoFrames,elapsed_ms:performance.now()-start,copy_bytes:bytes});
                          } finally {
                            clearInterval(copyTimer);video.pause();
                            video.removeEventListener('waiting',onWait);video.removeEventListener('stalled',onStall);
                          }
                        }
                        return result;
                      } finally {
                        clearInterval(timer);
                        if(recorder&&recorder.state!=='inactive')recorder.stop();
                        stream.getTracks().forEach(t=>t.stop());
                        video.pause();video.removeAttribute('src');video.load();video.remove();
                        if(url)URL.revokeObjectURL(url);
                      }
                    })()""", gesto=True)
                finally:
                    stop_copy.set()
                disk_metrics = future.result(timeout=30)
            assert disk_metrics["verified_copies"] > 1, disk_metrics
            print("Q25.07 concurrent disk copy:", json.dumps(disk_metrics))
            esiti["q25_disk_copy"] = disk_metrics
        assert playback and len(playback)==2 and all(x["frames"]>0 for x in playback), playback
        assert playback[1]["copy_bytes"]>0, playback
        print("Q25.07 generated video decode and concurrent memory copy:", json.dumps(playback))
        esiti["q25_video_baseline"] = playback





        # Q25.04: reuse this live browser, resizing the same document via CDP.
        ridimensionamenti = []
        try:
            for larghezza, altezza in ((390, 844), (412, 915), (1440, 900)):
                invia_frame(ws, json.dumps({"id": 80, "method": "Emulation.setDeviceMetricsOverride",
                    "params": {"width": larghezza, "height": altezza, "deviceScaleFactor": 1, "mobile": False}}))
                misura = cdp_eval(ws, 81, """(async () => {
                  await new Promise(ok => setTimeout(ok, 250));
                  const menu = document.querySelector('.impostazioni-menu');
                  const input = document.querySelector('#cerca-impostazione');
                  return {larghezza:innerWidth, altezza:innerHeight,
                    overflow:document.documentElement.scrollWidth > innerWidth + 1,
                    menu:!!menu && menu.getClientRects().length > 0,
                    stessoInput:!!input && input === window.__inputPrima,
                    hash:location.hash};
                })()""")
                assert misura and misura["larghezza"] == larghezza and misura["altezza"] == altezza, misura
                assert misura["menu"] and misura["stessoInput"] and not misura["overflow"], misura
                ridimensionamenti.append(misura)
        finally:
            invia_frame(ws, json.dumps({"id": 82, "method": "Emulation.clearDeviceMetricsOverride"}))
        esiti["q25_ridimensionamento"] = ridimensionamenti
        print("Q25.04 dynamic resize:", json.dumps(ridimensionamenti))
        # Synthetic device API only: never forward a playback request.
        interazioni = cdp_eval(ws, 4, """(async () => {
          const originale = api;
          let richieste = 0, libera;
          const attesa = new Promise(ok => { libera = ok; });
          try {
            api = async (url, ...args) => {
              if (String(url).startsWith("/api/dispositivi")) return {dispositivi:[{nome:"Fixture", sessione:"fixture"}]};
              if (url === "/api/guarda") { richieste++; await attesa; return {ok:false, errore:"fixture"}; }
              return originale(url, ...args);
            };
            document.querySelector("#cerca-impostazione")?.scrollIntoView({block:"nearest", inline:"nearest", behavior:"instant"});
            const origineFocus = document.querySelector("#cerca-impostazione");
            origineFocus.focus();
            await guardaSu({}, "Fixture");
            const b = document.querySelector("#modale-corpo .dispositivo");
            if (!b) return {errore:"dispositivo assente"};
            const punti = el => {
              const r = el.getBoundingClientRect();
              return [[.5,.5],[.25,.25],[.75,.25],[.25,.75],[.75,.75]].map(([x,y]) => {
                const hit = document.elementFromPoint(r.left+r.width*x,r.top+r.height*y);
                return !!hit && (hit===el || el.contains(hit));
              });
            };
            const pulito = punti(b);
            const r = b.getBoundingClientRect();
            const copertura = document.createElement("div");
            Object.assign(copertura.style, {position:"fixed", zIndex:"2147483647",
              left:(r.left+r.width*.15)+"px", top:(r.top+r.height*.15)+"px",
              width:(r.width*.2)+"px", height:(r.height*.2)+"px", pointerEvents:"auto"});
            document.body.append(copertura);
            let mutato;
            try { mutato = punti(b); } finally { copertura.remove(); }
            const ripristinato = punti(b);
            const sfondo = document.querySelector("#cerca-impostazione");
            const sr = sfondo?.getBoundingClientRect();
            const hitSfondo = sr && document.elementFromPoint(sr.left+sr.width/2,sr.top+sr.height/2);
            const sfondoBloccato = !!hitSfondo && document.querySelector("#modale").contains(hitSfondo);
            const raggiungibile = pulito.every(Boolean);
            b.click(); b.click();
            const durante = richieste;
            libera();
            await new Promise(ok=>setTimeout(ok,50));
            return {focusRipristinato:document.activeElement===origineFocus, raggiungibile, pulito, mutato, ripristinato, sfondoBloccato, richieste:durante, chiusa:document.querySelector("#modale").hidden};
          } finally { libera(); api = originale; chiudiModale(); }
        })()""")
        assert interazioni and interazioni.get("raggiungibile") and interazioni.get("chiusa"), f"Modale Guarda su non accessibile: {interazioni}"
        assert interazioni.get("pulito") == [True] * 5 and interazioni.get("ripristinato") == [True] * 5, f"Modal hit-test clean/restored: {interazioni}"
        assert interazioni.get("mutato") == [True, False, True, True, True], f"Modal partial overlay negative control: {interazioni}"
        assert interazioni.get("sfondoBloccato"), f"Modal background not blocked: {interazioni}"
        # Record known ordinary defect without changing the mandatory gate in session 0.
        esiti["q25_guarda_su"] = interazioni
        print("Q25.02 Guarda su synthetic duplicate requests:", interazioni)
        # Exercise the actual activity renderer with isolated API snapshots. Known
        # presentation defects are recorded separately from mandatory positive controls.
        attivita_dom = cdp_eval(ws, 5, """(async () => {
          const originale = api, hash = location.hash;
          const attivo = (testo, frazione, dettaglio = "", origine = "Attività di sistema") =>
            ({testo, frazione, dettaglio, origine, da:"5 s"});
          const finito = (testo, ok, esito = "ok") =>
            ({testo, ok, esito, ora:"12:00", durata:"6 s", origine:"Attività di sistema"});
          const correlati = [attivo("Raccolta: Fixture A trasferimento", 0.5, "50%")];
          const indipendenti = [
            attivo("Raccolta: Fixture B indipendente", 0.25, "25%"),
            attivo("Telefono: Fixture C indipendente", 0.4, "40%")
          ];
          let snapshot, richieste = 0;
          const render = async (in_corso, finiti = [], disco_in_corso = false) => {
            snapshot = {in_corso, finiti, attese:[], guardando:false,
              basso_regime:false, disco:null, disco_in_corso};
            await P.attivita();
            clearTimeout(window.timerPagina);
            const sezioni = document.querySelectorAll("#att-corpo section.riquadro");
            if (sezioni.length !== 4) throw Error("Activity sections missing");
            const leggi = (sezione) => [...sezione.querySelectorAll(".riga")].map(r => ({
              testo:r.querySelector(".t")?.textContent || "",
              dettaglio:r.querySelector(".s")?.textContent || "",
              barra:r.querySelector(".barra-av i")?.style.width || null,
              errore:!!r.querySelector(".etic.bad"),
              successo:!!r.querySelector(".etic.ok"),
              visibile:r.getClientRects().length > 0 && getComputedStyle(r).visibility !== "hidden"
            }));
            const disco = document.querySelector("#b-disco");
            return {attivi:leggi(sezioni[0]), finiti:leggi(sezioni[2]), discoDisabilitato:disco?.disabled,
              discoVisibile:!!disco && disco.getClientRects().length > 0};
          };
          try {
            api = async (url, ...args) => {
              if (url === "/api/pagina?nome=attivita") { richieste++; return snapshot; }
              return originale(url, ...args);
            };
            // Avoid navigation-event races; P.attivita is the real route renderer.
            history.replaceState(history.state, "", "#/attivita");
            const copia = await render([...correlati, ...indipendenti]);
            const finalizzazione = await render([
              {...correlati[0], frazione:0.98, dettaglio:"concludo"}, ...indipendenti
            ], [], true);
            const errore = await render(indipendenti, [
              finito(correlati[0].testo, false, "errore fixture pubblicazione"),
              finito("Fixture D riuscita", true)
            ]);
            const conta = (righe, nome) => righe.filter(r => r.testo.includes(nome));
            const trasferimento = conta(finalizzazione.attivi, "Fixture A trasferimento")[0];
            const errori = conta(errore.finiti, "Fixture A");
            const riusciti = conta(errore.finiti, "Fixture D");
            return {
              richieste, copia, finalizzazione, errore,
              discoStatoCorretto:[copia, finalizzazione, errore].every(s => s.discoVisibile) &&
                copia.discoDisabilitato === false && finalizzazione.discoDisabilitato === true &&
                errore.discoDisabilitato === false,
              indipendentiConservati:[copia, finalizzazione, errore].every(s =>
                ["Fixture B", "Fixture C"].every(n => {
                  const r = conta(s.attivi,n); return r.length === 1 && r[0].visibile;
                })),
              copiaVisibile:conta(copia.attivi,"Fixture A trasferimento").some(r => r.visibile && r.barra === "50%"),
              nessunSuccessoPrematuro:conta(finalizzazione.finiti,"Fixture A").length === 0,
              erroreEsplicito:errori.length === 1 && errori[0].visibile && errori[0].errore &&
                !errori[0].successo && errori[0].dettaglio.includes("errore fixture pubblicazione"),
              successoEsplicito:riusciti.length === 1 && riusciti[0].visibile && riusciti[0].successo && !riusciti[0].errore,
              conclusioneNonCompleta:trasferimento?.barra === "98%" && trasferimento.dettaglio.includes("concludo")
            };
          } finally {
            clearTimeout(window.timerPagina);
            api = originale;
            history.replaceState(history.state, "", hash);
          }
        })()""")
        assert attivita_dom and attivita_dom.get("richieste") == 3, f"Activity fixture not rendered: {attivita_dom}"
        for controllo in ("indipendentiConservati", "copiaVisibile", "nessunSuccessoPrematuro",
                           "erroreEsplicito", "successoEsplicito", "discoStatoCorretto", "conclusioneNonCompleta"):
            assert attivita_dom.get(controllo), f"Activity DOM {controllo}: {attivita_dom}"
        esiti["q25_attivita_dom"] = attivita_dom
        print("Q25.02 activity DOM diagnostic:", json.dumps(attivita_dom, ensure_ascii=False))
        # Same page fed by the real registry: button, admission and transfer are one row, before and after a failure.
        aperto, chiudi = threading.Event(), threading.Event()

        def lavoro_annidato(log):
            with attivita.lavoro("Raccolta: Fixture E conferma"), attivita.lavoro("Raccolta: Fixture E trasferimento") as lav:
                attivita.dettaglio(lav, *raccolta._passo("copia", 1))
                aperto.set()
                chiudi.wait(60)
                raise OSError("Fixture E disco pieno")
        righe_e = """(async () => {
          const d = await api("/api/pagina?nome=attivita");
          return [d.in_corso, d.finiti].map(l => l.filter(v => (v.testo + v.esito).includes("Fixture E"))
            .map(v => ({testo:v.testo, frazione:v.frazione, ok:v.ok, esito:v.esito})));
        })()"""
        assert srv.pagine.lavori.avvia("q25_e", "Fixture E pulsante", lavoro_annidato)
        try:
            assert aperto.wait(10)
            durante = cdp_eval(ws, 215, righe_e)
        finally:
            chiudi.set()
        for _ in range(100):
            if not srv.pagine.lavori.in_corso("q25_e"):
                break
            time.sleep(.05)
        dopo_e = cdp_eval(ws, 216, righe_e)
        assert [len(x) for x in durante] == [1, 0] and durante[0][0]["testo"] == "Raccolta: Fixture E trasferimento" \
            and durante[0][0]["frazione"] < 1, durante
        assert [len(x) for x in dopo_e] == [0, 1] and not dopo_e[1][0]["ok"] and "disco pieno" in dopo_e[1][0]["esito"], dopo_e
        print("Q25.02 one row per transfer:", json.dumps([durante, dopo_e], ensure_ascii=False))
        # 24.17: real Collection page. Off by default, every destructive choice confirmed, exact item sent.
        esito_q = cdp_eval(ws, 217, """(async () => {
          const hash = location.hash, vera = pagina, veraFai = fai, attendi = (ms) => new Promise(r => setTimeout(r, ms));
          const inviate = [];
          const copia = (nome, superata, motivi) => ({percorso:"E:\\\\FILM\\\\Film\\\\" + nome + " con un nome davvero molto lungo per il telefono.mkv",
            peso:"8,1 GB", descrizione:"1080p · H264 · audio ita 5.1", superata, motivi, identita:["18446744073709551615", nome]});
          try {
            const reale = await vera("raccolta");
            const base = {...reale, dubbi:[
                {sorgente:"s1", rel:"Film.2008.2160p.mkv", nuovo:"Film/Film (2008).mkv", motivo:"quella nuova è migliore", episodio:false,
                 confermabile:false, revisione:"r1", sostituisce:{esito:"migliore", nuova:"2160p HDR", attuale:"1080p"}},
                {sorgente:"s2", rel:"Altro.mkv", nuovo:"Film/Altro (2008).mkv", motivo:"dubbio", episodio:false, confermabile:true, revisione:"r2", sostituisce:null}],
              doppioni:[{titolo:"Film", anno:2008, copie:[copia("A", false, ["sembrano edizioni diverse"]), copia("B", true, [])]}]};
            window.fai = fai = async (azione, dati) => { inviate.push([azione, dati]); return {ok:true}; };
            pagina = async (nome, ...r) => nome === "raccolta" ? base : vera(nome, ...r);
            history.replaceState(history.state, "", "#/raccolta");
            await P.raccolta();
            const premi = async (sel, si) => { $(sel).click(); await attendi(60); $(si ? "#c-si" : "#c-no").click(); await attendi(60); };
            const spento = !reale.migliora && !$("#c-migliora").checked;
            await premi("#c-migliora", false);
            const annullato = !$("#c-migliora").checked && !inviate.length;
            await premi("#c-migliora", true);
            await premi("[data-sostituisci]", false);
            await premi("[data-sostituisci]", true);
            await premi('[data-copia="1"]', true);
            // only the last arrivals, ten more on request; the other sections behind their tab
            const visti = () => $$('[data-racc="arrivi"] .righe:has([data-annulla]) > .riga').filter(e => e.getClientRects().length).length;
            const arrivi = [visti()]; $("#b-altri-arrivi").click(); arrivi.push(visti());
            const sezioni = $$("[data-racc]").filter(e => e.getClientRects().length).map(e => e.dataset.racc);
            $('[data-racc-scheda="copie"]').click(); sezioni.push(...$$("[data-racc]").filter(e => e.getClientRects().length).map(e => e.dataset.racc));
            const larga = [...document.querySelectorAll("#copia-migliore, #acquisizioni-pendenti")].some(e => e.scrollWidth > e.clientWidth + 1);
            const conti = {sostituisci:$$("[data-sostituisci]").length, accetta:$$("[data-ok]").length, copie:$$("[data-doppione]").length};
            base.in_corso = true; base.controllo_richiesto = false;
            await P.raccolta();
            const puoChiedere = !$("#b-racc").disabled;
            window.fai = fai = async (azione, dati) => { inviate.push([azione, dati]); base.controllo_richiesto = true; return {ok:true}; };
            $("#b-racc").click(); await attendi(60);
            const accodato = $("#b-racc").disabled;
            $("#b-racc").click(); await attendi(60);
            return {...conti, arrivi, sezioni, spento, annullato, larga, inviate, puoChiedere, accodato, tasti:[...$$("#copia-migliore button, #acquisizioni-pendenti button")].map(b => b.textContent.trim())};

          } finally { pagina = vera; window.fai = fai = veraFai; history.replaceState(history.state, "", hash); }
        })()""")
        assert esito_q["spento"] and esito_q["annullato"] and not esito_q["larga"], esito_q
        assert esito_q["arrivi"] == [6, 16] and esito_q["sezioni"] == ["arrivi", "copie"], esito_q
        assert (esito_q["sostituisci"], esito_q["accetta"], esito_q["copie"]) == (1, 1, 2), esito_q
        assert esito_q["puoChiedere"] and esito_q["accodato"], esito_q
        assert [x[0] for x in esito_q["inviate"]] == ["imposta", "raccolta_sostituisci", "doppione_togli", "raccogli"], esito_q
        assert esito_q["inviate"][0][1] == {"chiave": "raccolta_migliora", "valore": True}, esito_q
        assert esito_q["inviate"][1][1] == {"sorgente": "s1", "revisione": "r1", "conferma": True}, esito_q
        assert esito_q["inviate"][2][1]["identita"] == ["18446744073709551615", "B"] and esito_q["inviate"][2][1]["conferma"], esito_q
        print("24.17 Collection page:", json.dumps(esito_q["tasti"], ensure_ascii=False))
        # Q25.04: real catalog renderer, isolated snapshots from the existing fake library.
        catalogo = []
        try:
            for larghezza, altezza in ((390, 844), (412, 915), (1440, 900)):
                invia_frame(ws, json.dumps({"id": 90, "method": "Emulation.setDeviceMetricsOverride",
                    "params": {"width": larghezza, "height": altezza, "deviceScaleFactor": 1, "mobile": False}}))
                esito = cdp_eval(ws, 91, """(async () => {
                  const precedente = HOME, tempo = HOME_T, filtro = FILTRI_ELENCO.film, hash = location.hash;
                  const dati = await api("/api/home");
                  const campione = dati.film[0];
                  if (!campione) throw new Error("Missing catalog fixture");
                  const titoli = Array.from({length: 240}, (_, i) => ({
                    ...campione, id:"q25-film-" + i, tipo:"film", visto:i % 2 === 0,
                    titolo:"Q25 " + i + " " + "Titolo molto lungo senza copertina ".repeat(5),
                    poster:null, sfondo:null
                  }));
                  const misura = () => {
                    const pagina = contenuto.querySelector('.pagina-elenco[data-elenco="film"]');
                    const cards = [...pagina.querySelectorAll(".griglia .card")];
                    const grid = pagina.querySelector(".griglia");
                    const gr = grid?.getBoundingClientRect();
                    const status = pagina.querySelector('.vuoto[role="status"]');
                    return {numero:cards.length, vuoto:!!status && status.getBoundingClientRect().height>0,
                      filtri:pagina.querySelectorAll("[data-filtro]").length,
                      overflow:document.documentElement.scrollWidth > innerWidth+1 ||
                        contenuto.scrollWidth > contenuto.clientWidth+1,
                      copertine:cards.filter(c => {
                        const p = c.querySelector(".imm .segnaposto");
                        return p && p.getBoundingClientRect().width>0 && p.getBoundingClientRect().height>0 &&
                          p.textContent === c.querySelector(".titolo").textContent;
                      }).length,
                      titoli:cards.every(c => c.querySelector(".titolo").textContent.length > 120),
                      geometria:cards.every(c => {
                        const r = c.getBoundingClientRect();
                        return r.width>0 && r.height>0 && r.left>=gr.left-1 && r.right<=gr.right+1;
                      }),
                      unici:new Set(cards.map(c => (c.matches("a") ? c : c.querySelector("a.card-link")).getAttribute("href")).filter(h => h && h.startsWith("#/film/"))).size};
                  };
                  try {
                    history.replaceState(history.state, "", "#/elenco/film");
                    FILTRI_ELENCO.film = "tutti";
                    HOME = {...dati, pronta:true, film:[], ex:{...dati.ex, film:[]}}; HOME_T = Date.now();
                    await paginaElenco("film");
                    const vuota = misura();
                    HOME = {...HOME, film:titoli}; HOME_T = Date.now();
                    await paginaElenco("film");
                    const grande = misura();
                    FILTRI_ELENCO.film = "visti";
                    await paginaElenco("film");
                    const filtrata = misura();
                    FILTRI_ELENCO.film = "tutti";
                    await paginaElenco("film");
                    return {larghezza:innerWidth, altezza:innerHeight, vuota, grande, filtrata, ripristinata:misura()};
                  } finally {
                    HOME = precedente; HOME_T = tempo; FILTRI_ELENCO.film = filtro;
                    history.replaceState(history.state, "", hash);
                  }
                })()""")
                assert esito and (esito["larghezza"], esito["altezza"]) == (larghezza, altezza), esito
                assert esito["vuota"]["vuoto"] and esito["vuota"]["numero"] == 0, esito
                for nome, numero in (("vuota", 0), ("grande", 240), ("filtrata", 120), ("ripristinata", 240)):
                    fase = esito[nome]
                    assert fase["numero"] == fase["unici"] == fase["copertine"] == numero, (nome, esito)
                    assert fase["filtri"] == 3 and not fase["overflow"] and fase["geometria"], (nome, esito)
                    if numero:
                        assert fase["titoli"] and not fase["vuoto"], (nome, esito)
                catalogo.append(esito)
        finally:
            invia_frame(ws, json.dumps({"id": 92, "method": "Emulation.clearDeviceMetricsOverride"}))
        esiti["q25_catalogo_dom"] = catalogo
        print("Q25.04 catalog DOM:", json.dumps(catalogo))
        # Actual browser fullscreen transitions with the existing media-free player preview.
        # Bring the page to the foreground after keyboard/resize fixtures. A real
        # CDP mouse click supplies fresh browser activation for each transition.
        cdp_comando(ws, 95, "Page.bringToFront")
        pieno = cdp_eval(ws, 93, """(async () => {
          await apriPlayer({film:"anteprima"}, "Q25 fullscreen fixture", 0, true);
          const root = document.querySelector("#player-web");
          if (!root || !PLAYER || PLAYER.root !== root) throw new Error("Preview player missing");
          const b = root.querySelector('[data-azione="schermo"]');
          if (!b) throw new Error("Fullscreen control missing");
          window.__q25Player = root;
          window.__q25Fullscreen = {click:[], eventi:[], errori:[]};
          b.addEventListener("click", e => {
            window.__q25Fullscreen.click.push({trusted:e.isTrusted,
              activation:navigator.userActivation.isActive, focus:document.hasFocus()});
          }, true);
          document.addEventListener("fullscreenchange", () => {
            window.__q25Fullscreen.eventi.push(document.fullscreenElement === root);
          });
          document.addEventListener("fullscreenerror", e => {
            window.__q25Fullscreen.errori.push({target:e.target.id || e.target.nodeName,
              focus:document.hasFocus(), enabled:document.fullscreenEnabled});
          });
          return {focus:document.hasFocus(), enabled:document.fullscreenEnabled,
            iniziale:!!document.fullscreenElement, appFullscreen:appSchermoIntero(),
            cornice:!!cornicePc(), visibilita:document.visibilityState};
        })()""")
        print("Q25.04 fullscreen initial:", json.dumps(pieno))
        assert pieno and pieno["focus"] and pieno["enabled"] and not pieno["iniziale"], pieno
        assert not pieno["appFullscreen"] and not pieno["cornice"], pieno
        transizioni = []
        for passo, atteso in enumerate((True, False, True, False), 1):
            # Recompute geometry after every transition; fullscreen changes viewport.
            punto = cdp_eval(ws, 96, """(() => {
              const root = window.__q25Player;
              const b = root.querySelector('[data-azione="schermo"]');
              const r = b.getBoundingClientRect();
              const x = r.left + r.width/2, y = r.top + r.height/2;
              const hit = document.elementFromPoint(x,y);
              return {x,y, raggiungibile:!!hit && (hit===b || b.contains(hit)),
                prima:document.fullscreenElement === root, focus:document.hasFocus(),
                attivo:!b.disabled, viewport:[innerWidth,innerHeight],
                hit:hit?.tagName, hitAzione:hit?.closest('[data-azione]')?.dataset.azione};
            })()""")
            assert punto and punto["raggiungibile"] and punto["attivo"] and punto["focus"], (passo, punto)
            assert punto["prima"] is not atteso, (passo, punto)
            coordinate = {"x": punto["x"], "y": punto["y"]}
            cdp_comando(ws, 97, "Input.dispatchMouseEvent", {"type": "mouseMoved", **coordinate})
            cdp_comando(ws, 98, "Input.dispatchMouseEvent",
                        {"type": "mousePressed", "button": "left", "buttons": 1, "clickCount": 1, **coordinate})
            cdp_comando(ws, 99, "Input.dispatchMouseEvent",
                        {"type": "mouseReleased", "button": "left", "buttons": 0, "clickCount": 1, **coordinate})
            fase = cdp_eval(ws, 94, """(async () => {
              const root = window.__q25Player, d = window.__q25Fullscreen;
              const passo = """ + str(passo) + """;
              const atteso = """ + json.dumps(atteso) + """;
              const limite = performance.now() + 3000;
              while ((document.fullscreenElement === root) !== atteso || d.eventi.length < passo) {
                if (d.errori.length || performance.now() >= limite) break;
                await new Promise(ok => setTimeout(ok, 50));
              }
              const barra = root.querySelector('[data-azione="barra"]');
              return {passo, atteso, pieno:document.fullscreenElement === root,
                nessunAltro:!document.fullscreenElement || document.fullscreenElement === root,
                stessoPlayer:!!PLAYER && PLAYER.root === root && root.isConnected,
                barra:!!barra && barra.getBoundingClientRect().width>0,
                margine:(r => Math.min(r.left, r.top, innerWidth-r.right, innerHeight-r.bottom))(root.querySelector(".player-video").getBoundingClientRect()),
                click:d.click.slice(), eventi:d.eventi.slice(), errori:d.errori.slice(),
                focus:document.hasFocus(), enabled:document.fullscreenEnabled,
                appFullscreen:appSchermoIntero(), viewport:[innerWidth,innerHeight]};
            })()""")
            print("Q25.04 fullscreen phase:", json.dumps({"prima": punto, "dopo": fase}))
            assert fase and fase["pieno"] == atteso and fase["nessunAltro"] and fase["stessoPlayer"] and fase["barra"], fase
            # A video as large as the window makes WebView2 drop the controls (WebView2Feedback #5574).
            assert fase["margine"] >= 2, fase
            assert not fase["errori"] and fase["eventi"] == [True, False, True, False][:passo], fase
            assert len(fase["click"]) == passo and all(
                c["trusted"] and c["activation"] and c["focus"] for c in fase["click"]), fase
            transizioni.append(fase)
        esiti["q25_fullscreen_dom"] = transizioni
        print("Q25.04 fullscreen DOM:", json.dumps(transizioni))
        esiti["impostazioni_dom"] = {"backup": verifica, "navigazione_ricerca_indietro": clic}
        print("impostazioni DOM: menu, pannelli, b-bk-ora e navigazione senza rerender OK")
    finally:
        if ws:
            try:
                ws.close()
            except Exception:
                pass
        proc.terminate()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()


def verifica_chiavi_impostazioni_nel_blocco():
    """Le chiavi persistenti devono appartenere al corpo effettivo di P.impostazioni."""
    with open(os.path.join(os.path.dirname(os.path.dirname(__file__)), "ui_web", "pagine.js"),
              encoding="utf-8") as f:
        sorgente = f.read()
    inizio = sorgente.index("P.impostazioni =")
    fine = sorgente.index("// ================================================================== profili", inizio)
    blocco = sorgente[inizio:fine]
    chiavi = ("lingua", "avvio", "sfondo",
              "notifiche", "ntfy_attivo", "riepilogo_settimana", "auto_cancella",
              "cancella_finiti", "pulizia_cestino", "backup_auto", "aggiorna_da_solo")
    mancanti = [k for k in chiavi if k not in blocco]
    assert not mancanti, f"Chiavi non presenti in P.impostazioni: {mancanti}"
    return len(chiavi)


print("browser:", edge)

if FOTO or {"home", "catalogo"} & ATTIVI:
    # Prova JS reale nel browser: chip link, filtri con dati finti e normalizzazione accenti/maiuscole.
    url_test_generi = base.split("#", 1)[0] + "&prova_generi=1#/home"
    cmd_test_generi = [edge, "--headless=new", "--no-sandbox", "--disable-gpu",
                       f"--user-data-dir={tempfile.mkdtemp()}", "--window-size=900,700",
                       "--virtual-time-budget=12000", "--dump-dom", url_test_generi]
    r_test_generi = subprocess.run(cmd_test_generi, timeout=90, capture_output=True, text=True, encoding="utf-8", errors="replace")
    match_test_generi = re.search(r'<pre id="prova-generi"[^>]*>(.*?)</pre>', r_test_generi.stdout or "", re.S)
    if not match_test_generi:
        raise SystemExit("Prova JS Generi: output browser assente")
    test_generi = json.loads(html.unescape(match_test_generi.group(1)))
    if not all(test_generi.values()):
        raise SystemExit(f"Prova JS Generi non superata: {test_generi}")
    esiti["prova_js_generi"] = test_generi
    print("prova JS Generi: chip, filtri e accenti OK")

pagine = [("01_home", "#/home"), ("02_home_scorri", "#/home"), ("03_serie", f"#/serie/{sid}"),
          ("04_film", f"#/film/{fid}"), ("05_elenco_serie", "#/elenco/serie"), ("06_elenco_film", "#/elenco/film"),
          ("07_anime", "#/elenco/anime"), ("08_cerca", "#/cerca"), ("09_da_recuperare", "#/da_recuperare"),
          ("10_uscite", "#/uscite"), ("11_consigliati", "#/consigliati"), ("12_statistiche", "#/statistiche"),
          ("13_raccolta", "#/raccolta"), ("14_controllo", "#/controllo"), ("15_tv_ora", "#/streaming"),
          ("16_raccolta_opzioni", "#/raccolta/opzioni"), ("17_calendario_opzioni", "#/uscite/opzioni"),
          ("20_anteprima", "#/anteprima"), ("21_attivita", "#/attivita"),
          ("22_impostazioni_generale", "#/impostazioni/generale"),
          ("23_impostazioni_visione", "#/impostazioni/visione"),
          ("23b_impostazioni_riposo", "#/impostazioni/riposo"),
          ("24_impostazioni_pulizia", "#/impostazioni/pulizia"),
          ("25_impostazioni_notifiche", "#/impostazioni/notifiche"),
          ("26_impostazioni_telefono", "#/impostazioni/telefono"),
          ("27_impostazioni_profili", "#/impostazioni/profili"),
          ("28_impostazioni_backup", "#/impostazioni/backup"),
          ("28b_impostazioni_avanzate", "#/impostazioni/avanzate"),
          ("29_genere_dramma", "#/genere/Dramma"), ("31_coda", "#/coda"), ("32_guida", "#/inizio/dispositivi")]
from core import coda as _coda  # noqa: E402
for _f in home["film"][:3]:
    _coda.aggiungi(_f["id"])
if FOTO or GRUPPI:
    for nome, hash_ in pagine:
        if not foto_gruppo(nome):
            continue
        dest = os.path.join(USCITA, f"{nome}.png")
        altezza = 2400 if nome in ("02_home_scorri", "12_statistiche", "13_raccolta", "15_tv_ora",
                                   "22_impostazioni_generale", "23_impostazioni_visione", "23b_impostazioni_riposo", "24_impostazioni_pulizia", "25_impostazioni_notifiche", "26_impostazioni_telefono", "27_impostazioni_profili", "28_impostazioni_backup", "28b_impostazioni_avanzate", "29_genere_dramma") else 900
        cmd = [edge, "--headless=new", "--no-sandbox", "--force-prefers-reduced-motion", "--enable-logging=stderr", "--v=1", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={tempfile.mkdtemp()}",
               f"--window-size=1440,{altezza}", "--virtual-time-budget=9000", f"--screenshot={dest}", base + hash_]
        r = subprocess.run(cmd, timeout=120, capture_output=True, text=True)
        verifica_screenshot(dest, nome)
        errori_js = [riga for riga in (r.stderr or "").splitlines() if "Uncaught" in riga or ("CONSOLE" in riga and "rror" in riga)]
        print(nome, os.path.exists(dest), errori_js[:5])
        esiti.setdefault("errori_js", {})[nome] = errori_js[:5]


    # Measure real desktop detail layout, including an online-only title.
    for nome, hash_ in (("serie", f"#/serie/{sid}"), ("film", f"#/film/{fid}"),
                        ("non_posseduto", "#/titolo/serie-4")):
        if not FOTO and "schede" not in ATTIVI:
            continue
        url = base.split("#", 1)[0] + "&misura=1" + hash_
        with tempfile.TemporaryDirectory(prefix="mycinema-scheda-") as profilo:
            cmd = [edge, "--headless=new", "--no-sandbox", "--force-device-scale-factor=1",
                   "--force-prefers-reduced-motion", "--disable-gpu", "--hide-scrollbars",
                   f"--user-data-dir={profilo}", "--window-size=1440,900",
                   "--virtual-time-budget=20000", "--dump-dom", url]
            risultato = subprocess.run(cmd, timeout=120, capture_output=True, text=True, encoding="utf-8", errors="replace")
        match = re.search(r'<pre id="misura"[^>]*>(.*?)</pre>', risultato.stdout or "", re.S)
        assert risultato.returncode == 0 and match, f"Misura scheda desktop assente: {nome}; {(risultato.stderr or '')[-1000:]}"
        dati = json.loads(html.unescape(match.group(1)))
        assert not dati.get("errore"), f"{nome}: {dati}"
        misure = dati["misurePixel"]
        assert all(misure[x] for x in ("#testata", ".scheda-indietro", ".scheda-poster", ".scheda-info")), f"{nome}: controlli mancanti"
        testata, indietro, poster, info = (misure[x][0] for x in ("#testata", ".scheda-indietro", ".scheda-poster", ".scheda-info"))
        assert (indietro["sopra"] >= testata["sotto"] and indietro["altezza"] >= 44
                and 0 <= poster["sopra"] - indietro["sotto"] <= 12
                and abs(indietro["sinistra"] - poster["sinistra"]) <= 1
                and abs(poster["sopra"] - info["sopra"]) <= 1
                and abs(poster["altezza"] / poster["larghezza"] - 1.5) <= .02
                and not dati["overflowOrizzontale"]), f"{nome}: layout scheda non compatto: {testata, indietro, poster, info}"
        if nome == "non_posseduto":
            altre = dati.get("riepilogoOnline") or {}
            assert (altre.get("chiuso") and altre.get("aperto") and altre.get("righe") == 38 and altre.get("tendine") == 0
                    and altre.get("sceltaVisibile") and altre.get("sceltaVisibileAperta")
                    and 0 < altre.get("altezzaAperta", 0) <= 341 < altre.get("altezzaTotale", 0)), f"Stagioni online non compatte: {altre}"
        esiti.setdefault("schede_desktop", {})[nome] = {"indietro": indietro, "poster": poster, "info": info}

    # Tutte le sezioni Impostazioni hanno una cattura dedicata a 390 px.
    pagine_mobile_impostazioni = [
        ("mobile_impostazioni_generale", "#/impostazioni/generale"),
        ("mobile_impostazioni_visione", "#/impostazioni/visione"),
        ("mobile_impostazioni_riposo", "#/impostazioni/riposo"),
        ("mobile_impostazioni_pulizia", "#/impostazioni/pulizia"),
        ("mobile_impostazioni_notifiche", "#/impostazioni/notifiche"),
        ("mobile_impostazioni_telefono", "#/impostazioni/telefono"),
        ("mobile_impostazioni_profili", "#/impostazioni/profili"),
        ("mobile_impostazioni_backup", "#/impostazioni/backup"),
        ("mobile_impostazioni_avanzate", "#/impostazioni/avanzate"),
    ]
    for nome, hash_ in pagine_mobile_impostazioni:
        if not foto_gruppo(nome):
            continue
        dest = os.path.join(USCITA, f"{nome}.png")
        cmd = [edge, "--headless=new", "--no-sandbox", "--force-device-scale-factor=1",
               "--enable-logging=stderr", "--v=1", "--disable-gpu", "--hide-scrollbars",
               f"--user-data-dir={tempfile.mkdtemp()}", "--window-size=390,844",
               "--virtual-time-budget=9000", f"--screenshot={dest}", base + hash_]
        r = subprocess.run(cmd, timeout=120, capture_output=True, text=True)
        verifica_screenshot(dest, nome)
        errori_js = [riga for riga in (r.stderr or "").splitlines()
                     if "Uncaught" in riga or ("CONSOLE" in riga and "rror" in riga)]
        esiti.setdefault("errori_js", {})[nome] = errori_js[:5]
        print(nome, os.path.exists(dest), errori_js[:5])


    if FOTO or "impostazioni" in ATTIVI or PARTE == "tv":   # once per run, not in every part
        # Verifiche strutturali del Blocco 18: falliscono se la pagina reale non usa il nuovo layout.
        esiti["impostazioni_chiavi_nel_blocco"] = verifica_chiavi_impostazioni_nel_blocco()
        verifica_impostazioni_dom()

    # Verifica responsive su smartphone: Home, scheda serie e scheda film.
    # La larghezza ridotta attiva i breakpoint mobile senza dipendere dallo user-agent.
    pagine_mobile = [
        ("mobile_home", "#/home"),
        ("mobile_serie", f"#/serie/{sid}"),
        ("mobile_film", f"#/film/{fid}"),
        ("mobile_streaming", "#/streaming"),
        ("mobile_genere_dramma", "#/genere/Dramma"),
    ]
    for nome, hash_ in pagine_mobile:
        if not foto_gruppo(nome):
            continue
        dest = os.path.join(USCITA, f"{nome}.png")
        cmd = [edge, "--headless=new", "--no-sandbox", "--force-device-scale-factor=1",
               "--enable-logging=stderr", "--v=1", "--disable-gpu", "--hide-scrollbars",
               f"--user-data-dir={tempfile.mkdtemp()}", "--window-size=390,844",
               "--virtual-time-budget=9000", f"--screenshot={dest}", base + hash_]
        r = subprocess.run(cmd, timeout=120, capture_output=True, text=True)
        verifica_screenshot(dest, nome)
        errori_js = [riga for riga in (r.stderr or "").splitlines()
                     if "Uncaught" in riga or ("CONSOLE" in riga and "rror" in riga)]
        print(nome, os.path.exists(dest), errori_js[:5])
        esiti.setdefault("errori_js", {})[nome] = errori_js[:5]



if FOTO_PLAYER:
    # Player web: schermate dedicate a 390 px e desktop, con tracce audio/sottotitoli visibili.
    url_player = base.split("#", 1)[0] + "&foto_player=1#/home"
    esiti["player_screenshot"] = {}
    for nome, larghezza, altezza in (("player_390", 390, 844), ("player_desktop", 1440, 900)):
        dest = os.path.join(USCITA, f"{nome}.png")
        cmd = [edge, "--headless=new", "--no-sandbox", "--force-device-scale-factor=1",
               "--enable-logging=stderr", "--v=1", "--disable-gpu", "--hide-scrollbars",
               f"--user-data-dir={tempfile.mkdtemp()}", f"--window-size={larghezza},{altezza}",
               "--virtual-time-budget=12000", f"--screenshot={dest}", url_player]
        r = subprocess.run(cmd, timeout=120, capture_output=True, text=True)
        verifica_screenshot(dest, nome)
        errori_js = [riga for riga in (r.stderr or "").splitlines()
                     if "Uncaught" in riga or ("CONSOLE" in riga and "rror" in riga)]
        esiti["player_screenshot"][nome] = {"larghezza": larghezza, "altezza": altezza,
                                             "file": os.path.basename(dest), "errori_js": errori_js[:5]}
        print(nome, os.path.exists(dest), errori_js[:5])


# Audit responsive: 390x844 è la misura ordinaria; 412x915 solo su richiesta completa.
if MISURE:
    esiti["responsive_mobile"] = {}
    # Titolo con voto deterministico nella fila dei nuovi arrivi, anche senza TMDB.
    home_originale = srv.dati.home
    def home_con_voto():
        dati = home_originale()
        if dati.get("pronta") and dati.get("serie"):
            nuovi = dati.get("nuovi") or dati["serie"][:1]
            dati["nuovi"] = [dict(nuovi[0], voto=8.5), *nuovi[1:]]
        return dati
    srv.dati.home = home_con_voto
    recuperare_originale = srv.pagine.p_da_recuperare
    extra_originale = srv.dati.extra
    id_recupero = 980001
    def recuperare_con_trama(q):
        dati = recuperare_originale(q)
        for voce in dati["voci"]:
            if voce["tipo"] == "film":
                voce.update(tmdb=id_recupero, trama="Una trama lunga su un titolo da recuperare. " * 9)
        return dati
    def extra_recupero(tipo, id_tmdb):
        if str(id_tmdb) == str(id_recupero):
            return {"trailer": "https://example.com/trailer", "dove": {"abbonamento": ["Servizio A", "Servizio B", "Servizio C"], "gratis": ["Servizio D", "Servizio E"]}}
        return extra_originale(tipo, id_tmdb)
    srv.pagine.p_da_recuperare = recuperare_con_trama
    srv.dati.extra = extra_recupero
    serie_originale = srv.dati.serie
    id_serie_lunga = "serie-prova-38-stagioni"
    def serie_con_stagioni(id_serie):
        if id_serie != id_serie_lunga:
            dati = serie_originale(id_serie)
            return dict(dati, voto=8) if id_serie == sid and not dati.get("errore") else dati
        dati = serie_originale(sid)
        episodio = dati["stagioni"][0]["episodi"][0]
        stagioni = [{"n": n, "visti": 0, "hai": 1, "totale": 1,
                     "episodi": [dict(episodio, n=1, visto=False, hai=True, arrivo=False, data_iso=f"{1988+n}-01-01")]}
                    for n in range(1, 39)]
        return dict(dati, id=id_serie_lunga, titolo="Serie di prova · 38 stagioni", voto=8.5, stagioni=stagioni,
                    prossimo_da_vedere={"st": 17, "ep": 1}, prossimo=None, tmdb=None)
    srv.dati.serie = serie_con_stagioni
    pagine.append(("30_serie_lunga", f"#/serie/{id_serie_lunga}"))
    dimensioni_mobile = [(390, 844)] if MISURE_390 or RESP_GROUP else []
    if RESP_GROUP or PARTE == "412" or (PARTE == "tutto" and os.environ.get("MYCINEMA_MISURE_COMPLETE") == "1"):
        dimensioni_mobile.append((412, 915))
    from prove.esplora_app import Browser
    misuratore = Browser(edge)
    atexit.register(misuratore.chiudi)
    for nome, hash_ in pagine:
        if RESP_GROUP and nome not in GRUPPI_RESPONSIVE[RESP_GROUP]:
            continue
        for larghezza, altezza in dimensioni_mobile:
            base_query = base.split("#", 1)[0]
            sep = "&" if "?" in base_query else "?"
            # il browser senza finestra non scende sotto 500 px: la pagina gira in un riquadro largo «larghezza»
            url = f"{base_query}{sep}misura=1&larghezza={larghezza}&altezza={altezza}{hash_}"
            # Tempo vero, non virtuale: quello virtuale correva mentre il server rispondeva e ogni tanto scadeva da solo.
            naviga_documento_misura(misuratore, "about:blank", nome)
            # Page.navigate returns before the navigation commits. Finish tearing down
            # the previous app/iframe before clearing origin storage and loading the next.
            if not attendi_documento_misura(misuratore, "about:blank", secondi=15):
                raise SystemExit(f"Documento precedente non chiuso: {nome} a {larghezza}px")
            misuratore.comando("Storage.clearDataForOrigin", origin="/".join(base.split("/", 3)[:3]), storageTypes="all")
            misuratore.comando("Emulation.setDeviceMetricsOverride", width=800, height=altezza, deviceScaleFactor=1, mobile=False)
            naviga_documento_misura(misuratore, url, nome)
            testo = attendi_documento_misura(misuratore, url, report=True)
            if not testo:
                raise SystemExit(f"Misura responsive assente: {nome} a {larghezza}px. "
                                 f"{diagnostica_misura(misuratore, url)}; errori JS: {len(misuratore.errori)}")
            dati = json.loads(testo)
            chiave = f"{nome}@{larghezza}"
            if dati.get("errore"):
                diagnostica = dati.get("diagnostica", {k: dati.get(k) for k in
                                       ("dom", "css", "cssRegole", "cssApplicato", "font")})
                raise SystemExit(f"{chiave}: {dati['errore']} | diagnostica: {diagnostica}")
            if dati["viewport"]["larghezza"] != larghezza:   # la prova deve misurare davvero la larghezza del telefono
                raise SystemExit(f"Misura a larghezza sbagliata ({chiave}): {dati['viewport']}")
            esiti["responsive_mobile"][chiave] = dati
            errori = []
            if "impostazioni_" in nome:
                errori.extend(errori_controlli_impostazioni(dati))
            errori.extend(errori_controlli_raggiungibili(dati, nome))
            if dati["overflowOrizzontale"]: errori.append("overflow orizzontale")
            if dati["elementiFuori"]: errori.append(f"elementi fuori: {dati['elementiFuori'][:5]}")
            if dati["controlliPiccoli"]: errori.append(f"controlli piccoli: {dati['controlliPiccoli'][:5]}")
            if dati["testiPiccoli"]: errori.append(f"testi sotto 12px: {dati['testiPiccoli'][:5]}")
            for selettore in (".filtri button", ".chip-generi button", ".schede button", ".scheda-info .azioni .b"):
                piccoli = [x for x in dati["misurePixel"][selettore] if x["altezza"] < 44 or x["larghezza"] < 44]
                if piccoli:
                    errori.append(f"Filtri o azioni sotto 44px ({selettore}): {piccoli[:5]}")
            if nome in ("03_serie", "04_film", "30_serie_lunga"):
                misure = dati["misurePixel"]
                indietro, poster, testata = (misure[s] for s in (".scheda-indietro", ".scheda-poster", "#testata"))
                if not indietro or not poster or not testata or not (
                    indietro[0]["altezza"] >= 44 and indietro[0]["sopra"] >= testata[0]["sotto"]
                    and 0 <= poster[0]["sopra"] - indietro[0]["sotto"] <= 12
                    and abs(indietro[0]["sinistra"] - poster[0]["sinistra"]) <= 1
                ):
                    errori.append("Indietro non posizionato sopra la locandina con area touch accessibile")
            if nome in ("03_serie", "30_serie_lunga"):
                misure = dati["misurePixel"]
                stella, valore = (misure[s] for s in (".scheda-info .voto-stella", ".scheda-info .voto > span:last-child"))
                if not stella or not valore or abs(stella[0]["sopra"] + stella[0]["altezza"] / 2
                                                   - valore[0]["sopra"] - valore[0]["altezza"] / 2) > 1:
                    errori.append("Stella e voto non centrati verticalmente")
            if nome == "30_serie_lunga":
                riepilogo = dati.get("riepilogoLungo") or {}
                if not riepilogo or not (riepilogo["righe"] == 38 and riepilogo["tendine"] == 0 and riepilogo["premute"] == 1
                                        and riepilogo["iniziale"] == "17" and riepilogo["chiuso"] and riepilogo["sceltaVisibile"]
                                        and riepilogo["aperto"] and riepilogo["sceltaVisibileAperta"] and not riepilogo["overflowAperto"]
                                        and riepilogo["altezzaChiusa"] <= 110 < riepilogo["altezzaAperta"] <= 341 < riepilogo["altezzaTotale"]
                                        and riepilogo["ultima"] == riepilogo["corrente"] == riepilogo["episodi"] == riepilogo["fuoco"] == "38"
                                        and "38" in riepilogo["titolo"] and riepilogo["ancoraAperto"]
                                        and riepilogo["scorriPrima"] > 0 and riepilogo["scorriDopo"] == riepilogo["scorriPrima"]):
                    errori.append(f"Riepilogo 38 stagioni non compatto o selezione/sfondo non conservati: {riepilogo}")
            if nome == "01_home":
                misure = dati["misurePixel"]
                badge = misure["#nuovi-home .badge-coppia > .badge"]
                voto = misure["#nuovi-home .badge-coppia > .voto-angolo"]
                if not badge or not voto or any(abs(b["sopra"] - v["sopra"]) > 1 or b["destra"] > v["sinistra"]
                                               for b, v in zip(badge, voto)):
                    errori.append("Badge Nuovo e voto disallineati o sovrapposti")
            if nome == "10_uscite":
                misure = dati["misurePixel"]
                poster = misure[".mini-serie .mini-poster"]
                immagini = misure[".mini-serie .mini-poster img"]
                if not poster or any(x["larghezza"] > 35 or x["altezza"] > 52 for x in poster + immagini):
                    errori.append("locandine Stato delle tue serie sovradimensionate o assenti")
            if nome == "09_da_recuperare":
                corpo = dati["misurePixel"][".pagina-recuperare .riga .corpo"]
                if not corpo or any(x["larghezza"] < 160 for x in corpo):
                    errori.append("testo Da recuperare in colonna troppo stretta o assente")
                for selettore in (".recupero-trama", ".recupero-piattaforme"):
                    espansione = dati["espansioniRecupero"].get(selettore, {})
                    if not espansione or not (espansione["aperto"] and espansione["richiusa"] and espansione["stessaPagina"]
                                              and espansione["aperta"] > espansione["chiusa"] and espansione["altezzaSommario"] >= 40):
                        errori.append(f"Espansione Da recuperare non funzionante: {selettore} {espansione}")
                    if selettore == ".recupero-piattaforme" and espansione.get("servizi") != 5:
                        errori.append("Piattaforme non conservate nell'elenco espanso")
            if nome == "11_consigliati":
                poster = dati["misurePixel"][".consiglio > .imm"]
                corpo = dati["misurePixel"][".consiglio > .corpo"]
                if not poster or not corpo or any(abs(p["altezza"] - p["larghezza"] * 1.5) > 1
                                                   or abs(p["sopra"] - c["sopra"]) > 1 for p, c in zip(poster, corpo)):
                    errori.append("Locandine Consigliati non in proporzione 2:3 o disallineate")
                schede = dati["misurePixel"][".schede button"]
                if len(schede) < 3 or len({round(s["sopra"]) for s in schede[:3]}) == 3:
                    errori.append("Schede dei Consigliati ingombranti, categorie su una colonna")
            if nome == "29_genere_dramma":
                errori.extend(errori_controlli_genere(dati))
            if errori:
                raise SystemExit(f"Layout mobile non superato ({chiave}): " + "; ".join(errori) +
                                 f" | diagnostica: {dati.get('diagnostica')}")
            print("responsive", chiave, "OK")
    srv.dati.home = home_originale
    srv.pagine.p_da_recuperare = recuperare_originale
    srv.dati.extra = extra_originale
    srv.dati.serie = serie_originale
    pagine.pop()
    if RESP_GROUP:
        verifica_gruppo_responsive(esiti, RESP_GROUP)

if MISURE_PLAYER:
    # Audit del player a 390 px: controlli, testi e bordi devono restare interamente visibili.
    base_query = base.split("#", 1)[0]
    sep = "&" if "?" in base_query else "?"
    url = f"{base_query}{sep}misura=1&larghezza=390&altezza=844&foto_player=1#/home"
    cmd = [edge, "--headless=new", "--no-sandbox", "--force-device-scale-factor=1", "--disable-gpu",
           "--hide-scrollbars", f"--user-data-dir={tempfile.mkdtemp()}", "--window-size=800,844",
           "--virtual-time-budget=22000", "--dump-dom", url]
    r = subprocess.run(cmd, timeout=120, capture_output=True, text=True, encoding="utf-8", errors="replace")
    match = re.search(r'<pre id="misura"[^>]*>(.*?)</pre>', r.stdout or "", re.S)
    if not match:
        raise SystemExit("Misura responsive player assente")
    misura_player = json.loads(html.unescape(match.group(1)))
    if misura_player.get("errore"):   # not measured is not a layout defect: keep the phase
        raise SystemExit(f"Player a 390 px non misurato: {misura_player}")
    esiti["responsive_player_390"] = misura_player
    problemi_player = []
    if misura_player["overflowOrizzontale"]: problemi_player.append("overflow orizzontale")
    if misura_player["elementiFuori"]: problemi_player.append(f"elementi fuori: {misura_player['elementiFuori'][:5]}")
    if misura_player["controlliPiccoli"]: problemi_player.append(f"controlli piccoli: {misura_player['controlliPiccoli'][:5]}")
    if misura_player["testiPiccoli"]: problemi_player.append(f"testi sotto 12px: {misura_player['testiPiccoli'][:5]}")
    def verifica_offerte(misura, schermo):
        offerte = misura.get("offertePlayer") or {}
        controlli = offerte.get("controlli", [])
        if (offerte.get("sovrapposte") is not False or {c.get("azione") for c in controlli} != {"salta", "guarda", "annulla"}
                or not all(c.get("dentro") and c.get("raggiungibile") for c in controlli)):
            raise SystemExit(f"Offerte player sovrapposte o non raggiungibili ({schermo}): {offerte}")

    if problemi_player:
        raise SystemExit("Player non supera l'audit a 390 px: " + "; ".join(problemi_player))
    verifica_offerte(misura_player, "390x844")
    # Same real player and CSS, in a short landscape window and on a desktop.
    for larg, alt in ((844, 390), (1440, 900)):
        url = f"{base_query}{sep}misura=1&larghezza={larg}&altezza={alt}&foto_player=1#/home"
        cmd = [edge, "--headless=new", "--no-sandbox", "--force-device-scale-factor=1", "--disable-gpu",
               "--hide-scrollbars", f"--user-data-dir={tempfile.mkdtemp()}", f"--window-size={max(800, larg + 40)},{max(844, alt + 100)}",
               "--virtual-time-budget=22000", "--dump-dom", url]
        r = subprocess.run(cmd, timeout=120, capture_output=True, text=True, encoding="utf-8", errors="replace")
        match = re.search(r'<pre id="misura"[^>]*>(.*?)</pre>', r.stdout or "", re.S)
        if not match:
            raise SystemExit(f"Misura offerte player assente ({larg}x{alt})")
        misura = json.loads(html.unescape(match.group(1)))
        if misura.get("errore"):
            raise SystemExit(f"Offerte player non misurate ({larg}x{alt}): {misura}")
        verifica_offerte(misura, f"{larg}x{alt}")
        esiti[f"offerte_player_{larg}x{alt}"] = misura["offertePlayer"]
    print("responsive player 390px OK, simultaneous offers accessible in portrait, landscape and desktop")


if MISURE_390 or PARTE == "mutation-collection":
    # Mutazione: forzare i comandi Raccolta a 520px deve essere rilevato dal misuratore.
    base_query = base.split("#", 1)[0]
    sep = "&" if "?" in base_query else "?"
    url = f"{base_query}{sep}misura=1&larghezza=390&altezza=844&mutazione=raccolta#/raccolta"
    cmd = [edge, "--headless=new", "--no-sandbox", "--force-device-scale-factor=1", "--disable-gpu",
           "--hide-scrollbars", f"--user-data-dir={tempfile.mkdtemp()}", "--window-size=800,844",
           "--virtual-time-budget=20000", "--dump-dom", url]
    r = subprocess.run(cmd, timeout=120, capture_output=True, text=True, encoding="utf-8", errors="replace")
    match = re.search(r'<pre id="misura"[^>]*>(.*?)</pre>', r.stdout or "", re.S)
    if not match: raise SystemExit("Prova di mutazione responsive: misura assente")
    mutata = json.loads(html.unescape(match.group(1)))
    if mutata.get("errore"):
        raise SystemExit(f"Prova di mutazione non misurata: {mutata}")
    if not mutata["overflowOrizzontale"] and not mutata["elementiFuori"]:
        raise SystemExit("Mutazione responsive non rilevata: riga Raccolta forzata a 520px")
    esiti["responsive_mutazione_raccolta"] = "rilevata"
    print("responsive mutazione Raccolta: rilevata")


def prova_finestra():
    """Verifica la finestra reale con attese a condizione e un solo retry completo."""
    import ctypes
    import secrets
    from ctypes import wintypes
    from urllib.parse import parse_qs, urlsplit

    u = ctypes.windll.user32
    radice = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    richiesti = ("aperta", "barra_integrata", "webview_pronta", "si_trascina", "si_ingrandisce", "si_chiude")

    def attendi(condizione, timeout=8, intervallo=0.1):
        """Restituisce il valore della condizione appena diventa vero, o None al timeout."""
        limite = time.monotonic() + timeout
        while time.monotonic() < limite:
            try:
                valore = condizione()
                if valore:
                    return valore
            except Exception:
                pass
            time.sleep(intervallo)
        return None

    def finestra_del_processo(pid):
        trovate = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def ogni(hw, _):
            if not u.IsWindow(hw):
                return True
            proprietario = wintypes.DWORD()
            u.GetWindowThreadProcessId(hw, ctypes.byref(proprietario))
            titolo = ctypes.create_unicode_buffer(256)
            u.GetWindowTextW(hw, titolo, 256)
            if proprietario.value == pid and titolo.value == "CineFresh" and u.IsWindowVisible(hw):
                trovate.append(hw)
            return True

        u.EnumWindows(ogni, 0)
        return trovate[0] if trovate else None

    def tentativo(numero):
        risultato = {"tentativo": numero, **{nome: False for nome in richiesti}}
        proc = None
        premuto = False
        inizio = time.monotonic()
        risultato["tempi_s"] = {}
        cartella = tempfile.mkdtemp(prefix="mycinema-webview-prova-")
        log = os.path.join(cartella, "processo.log")
        ambiente = os.environ.copy()
        # Profilo del runtime distinto per tentativo: non riusare i lock/cache
        # del processo appena chiuso o terminato forzatamente. Solo nella prova.
        ambiente["WEBVIEW2_USER_DATA_FOLDER"] = os.path.join(cartella, "profilo")

        # Il server finto serve la pagina reale con una sola sonda aggiuntiva,
        # riservata alla URL univoca di questo tentativo. Nessuna modifica al
        # prodotto: i comandi e il ponte nativo restano quelli originali.
        nonce = secrets.token_urlsafe(18)
        pronta = threading.Event()
        puntatore_trascinabile = threading.Event()
        lock_sonda = threading.Lock()
        traccia_sonda = {}
        stadi_sonda = {"pagina_servita", "script_avviato", "api_presente", "cornice_dom",
                       "controlli_visibili", "ponte_integrato", "ponte_risponde", "pronta", "scadenza",
                       "puntatore_trascinabile"}

        def registra_sonda(stadio):
            with lock_sonda:
                traccia_sonda.setdefault(stadio, round(time.monotonic() - inizio, 3))

        gestore = srv.httpd.RequestHandlerClass
        get_originale = gestore.do_GET
        percorso_sonda = "/__prova_finestra_pronta"
        sonda = """<script>
(async function provaFinestraPronta() {
  const limite = performance.now() + 20000;
  const inviati = new Set();
  function segnala(stadio) {
    if (inviati.has(stadio)) return;
    inviati.add(stadio);
    fetch(PERCORSO_SONDA + "&stadio=" + stadio, {cache: "no-store"}).catch(() => inviati.delete(stadio));
  }
  document.addEventListener("pointermove", ev => {
    const testata = document.querySelector("#testata");
    if (ev.target === testata || ev.target instanceof Element && ev.target.closest("#stato"))
      fetch(PERCORSO_SONDA + "&stadio=puntatore_trascinabile", {cache: "no-store"}).catch(() => {});
  });
  segnala("script_avviato");
  while (performance.now() < limite) {
    const api = window.pywebview && window.pywebview.api;
    const testata = document.querySelector("#testata");
    const pulsante = document.querySelector("#cf-ingrandisci");
    const comandi = document.querySelector("#comandi-finestra");
    const apiPresente = api && typeof api.integrata === "function" && typeof api.ingrandita === "function";
    const cornice = document.body.classList.contains("cornice");
    const controlli = testata && pulsante && comandi && !comandi.hidden &&
        pulsante.getBoundingClientRect().width > 0 && testata.getBoundingClientRect().width > 0 &&
        typeof pulsante.onclick === "function";
    if (apiPresente) segnala("api_presente");
    if (cornice) segnala("cornice_dom");
    if (controlli) segnala("controlli_visibili");
    if (apiPresente && cornice && controlli) {
      try {
        if (await api.integrata()) {
          segnala("ponte_integrato");
          if (typeof (await api.ingrandita()) === "boolean") {
            segnala("ponte_risponde");
            const r = await fetch(PERCORSO_SONDA + "&stadio=pronta", {cache: "no-store"});
            if (r.ok) return;
          }
        }
      } catch (_) { /* ponte ancora in inizializzazione */ }
    }
    await new Promise(ok => setTimeout(ok, 100));
  }
  segnala("scadenza");
})();
</script>""".replace("PERCORSO_SONDA", json.dumps(percorso_sonda + "?nonce=" + nonce))

        def get_con_sonda(self):
            u = urlsplit(self.path)
            q = parse_qs(u.query)
            if u.path == percorso_sonda and q.get("nonce") == [nonce]:
                stadi = q.get("stadio", [])
                if len(stadi) != 1 or stadi[0] not in stadi_sonda or stadi[0] == "pagina_servita":
                    return self._manda(400, {"ok": False})
                registra_sonda(stadi[0])
                if stadi[0] == "pronta":
                    pronta.set()
                elif stadi[0] == "puntatore_trascinabile":
                    puntatore_trascinabile.set()
                return self._manda(200, {"ok": True})
            if u.path in ("/", "/index.html") and q.get("prova_finestra") == [nonce]:
                with open(os.path.join(ui_web.cartella_web(), "index.html"), "rb") as f:
                    pagina = f.read()
                if pagina.count(b"</body>") != 1:
                    return self._manda(500, "Sonda finestra: body non univoco", "text/plain")
                pagina = pagina.replace(b"</body>", sonda.encode("utf-8") + b"</body>", 1)
                registra_sonda("pagina_servita")
                return self._manda(200, pagina, "text/html; charset=utf-8")
            return get_originale(self)

        def fase(nome):
            risultato["fase"] = nome
            risultato["tempi_s"][nome] = round(time.monotonic() - inizio, 3)

        try:
            fase("avvio")
            gestore.do_GET = get_con_sonda
            indirizzo = base + ("&" if "?" in base else "?") + "prova_finestra=" + nonce
            with open(log, "wb") as uscita:
                proc = subprocess.Popen([sys.executable, os.path.join(radice, "MyCinema.py"), "--finestra", indirizzo],
                                        env=ambiente, stdout=uscita, stderr=subprocess.STDOUT)

            h = attendi(lambda: finestra_del_processo(proc.pid) if proc.poll() is None else None, timeout=60)
            risultato["aperta"] = bool(h)
            fase("finestra_rilevata")
            if not h:
                risultato["motivo"] = "finestra non comparsa entro 60 secondi"
                return risultato

            def rett():
                r = wintypes.RECT()
                if not u.GetWindowRect(h, ctypes.byref(r)):
                    return None
                return [r.left, r.top, r.right, r.bottom]

            def client():
                r = wintypes.RECT()
                pt = wintypes.POINT(0, 0)
                if not u.GetClientRect(h, ctypes.byref(r)) or not u.ClientToScreen(h, ctypes.byref(pt)):
                    return None
                return [pt.x, pt.y, r.right, r.bottom]

            def rett_dimensionata(larghezza, altezza):
                r = rett()
                return r if r and r[2] - r[0] >= larghezza and r[3] - r[1] >= altezza else None

            def client_pronta():
                c = client()
                return c if c and c[2] > 900 and c[3] > 500 else None

            # Porta la finestra in uno stato interattivo e attendi che sia realmente pronta.
            u.ShowWindow(h, 9)  # SW_RESTORE
            u.BringWindowToTop(h)
            u.SetForegroundWindow(h)
            if not attendi(lambda: u.GetForegroundWindow() == h, timeout=5):
                risultato["motivo"] = "finestra non ha ottenuto il focus"
                return risultato

            if not u.SetWindowPos(h, None, 0, 0, 1100, 720, 0x0004):
                risultato["motivo"] = "SetWindowPos iniziale non riuscito"
                return risultato
            dimensioni = attendi(lambda: rett_dimensionata(1000, 650), timeout=8)
            if not dimensioni:
                risultato["motivo"] = "dimensioni iniziali della finestra non stabilizzate"
                return risultato

            area = attendi(client_pronta, timeout=8)
            if not area:
                risultato["motivo"] = "area client non pronta"
                return risultato

            # Il caricamento della cornice integrata è la condizione osservabile che
            # sostituisce la vecchia attesa fissa di otto secondi.
            barra = attendi(lambda: True if (rett() and client() and
                            client()[1] - rett()[1] <= 10) else None, timeout=20)
            if not barra:
                risultato["motivo"] = "barra integrata non pronta entro 20 secondi"
                return risultato
            risultato["barra_integrata"] = bool(barra)
            fase("attesa_webview")
            # Una HWND senza cornice non dimostra che DOM e ponte rispondano.
            # Non eseguire gesti alla cieca: attendere la sonda della pagina.
            risultato["webview_pronta"] = bool(attendi(pronta.is_set, timeout=20))
            if not risultato["webview_pronta"]:
                risultato["motivo"] = "DOM o ponte WebView2 non pronti entro 20 secondi"
                return risultato
            fase("webview_pronta")
            # Il ripristino della geometria di WebView2 può avvenire durante l'avvio,
            # dopo il primo SetWindowPos. Disponi la finestra quando il ponte risponde.
            if not u.SetWindowPos(h, None, 0, 0, 1100, 720, 0x0004):
                risultato["motivo"] = "SetWindowPos dopo inizializzazione WebView2 non riuscito"
                return risultato
            if not attendi(lambda: (r := rett()) and abs(r[0]) <= 2 and abs(r[1]) <= 2
                          and abs(r[2] - r[0] - 1100) <= 2 and abs(r[3] - r[1] - 720) <= 2, timeout=8):
                risultato["motivo"] = "geometria non stabilizzata dopo inizializzazione WebView2"
                return risultato
            posizione = rett()
            area = client()
            risultato["finestra"], risultato["area_app"] = posizione, area
            from PIL import ImageGrab
            ImageGrab.grab(bbox=tuple(posizione)).save(os.path.join(USCITA, "23_finestra.png"))

            fase("trascinamento")
            # Trascinamento reale dalla fascia libera della barra, attendendo il movimento effettivo.
            # Il punto fisso precedente poteva cadere nel campo di ricerca. Attendi
            # un vero evento del puntatore sulla superficie trascinabile prima del clic.
            if not attendi(lambda: u.GetForegroundWindow() == h, timeout=4):
                risultato["motivo_trascinamento"] = "focus perso prima del trascinamento"
                return risultato
            # La grafica è una pagina web (WebView2): prima deve ricevere il movimento del puntatore sulla barra,
            # poi il clic; il trascinamento parte quando la pagina chiama CorniceSenzaBarra.trascina, quindi il
            # pulsante resta premuto un po' prima di muovere. Sono i tempi della versione che passava: senza
            # queste pause il clic arriva prima del movimento e la finestra non si sposta mai.
            for dx, dy in ((640, 8), (640, 12), (800, 24), (480, 8)):
                x, y = area[0] + min(dx, area[2] - 100), area[1] + dy
                u.SetCursorPos(x, y + 100)
                puntatore_trascinabile.clear()
                u.SetCursorPos(x, y)
                if attendi(puntatore_trascinabile.is_set, timeout=1.5):
                    break
            else:
                risultato["motivo_trascinamento"] = "puntatore non ricevuto dalla zona trascinabile"
                return risultato
            risultato["punto_trascinamento"] = [x, y]
            time.sleep(.2)
            u.SetCursorPos(x, y)
            time.sleep(.3)
            u.mouse_event(0x0002, 0, 0, 0, 0)  # LEFTDOWN
            premuto = True
            time.sleep(.2)
            for i in range(1, 21):
                time.sleep(.05)
                u.SetCursorPos(x + i * 8, y + i * 5)
            time.sleep(.3)
            u.mouse_event(0x0004, 0, 0, 0, 0)  # LEFTUP
            premuto = False
            dopo = attendi(lambda: (rett() if rett() and
                                    (rett()[0] - posizione[0] > 60 and rett()[1] - posizione[1] > 40)
                                    else None), timeout=5)
            risultato["dopo_trascinamento"] = rett()
            # conta la posizione dopo il rilascio: con «mostra il contenuto durante il trascinamento» spento
            # (come sulle macchine di GitHub) Windows sposta la finestra solo quando si lascia il pulsante
            risultato["si_trascina"] = bool(dopo)
            if not risultato["si_trascina"]:
                risultato["motivo_trascinamento"] = "la finestra non si è spostata oltre 60x40 pixel"

            fase("ingrandimento")
            # Riposiziona e verifica che la dimensione sia effettivamente aggiornata prima del click.
            u.SetWindowPos(h, None, 0, 0, 1000, 640, 0x0004)
            if not attendi(lambda: (rett() if rett() and rett()[2] - rett()[0] >= 990 and
                                    rett()[3] - rett()[1] >= 630 else None), timeout=8):
                risultato["motivo_ingrandimento"] = "finestra non riposizionata prima del pulsante"
            else:
                u.ShowWindow(h, 9)
                u.BringWindowToTop(h)
                u.SetForegroundWindow(h)
                if attendi(lambda: u.GetForegroundWindow() == h, timeout=4):
                    c = client()
                    u.SetCursorPos(c[0] + c[2] - 69, c[1] + 19)
                    u.mouse_event(0x0002, 0, 0, 0, 0)
                    premuto = True
                    u.mouse_event(0x0004, 0, 0, 0, 0)
                    premuto = False
                    risultato["si_ingrandisce"] = bool(attendi(lambda: True if u.IsZoomed(h) else None, timeout=6))
                else:
                    risultato["motivo_ingrandimento"] = "focus perso prima del pulsante Ingrandisci"

            ImageGrab.grab().save(os.path.join(USCITA, "24_finestra_ingrandita.png"))
            fase("chiusura")
            u.PostMessageW(h, 0x0010, 0, 0)  # WM_CLOSE
            risultato["si_chiude"] = bool(attendi(lambda: True if proc.poll() is not None else None, timeout=8))
            if not risultato["si_chiude"]:
                risultato["motivo_chiusura"] = "il processo non è terminato dopo WM_CLOSE"
            return risultato
        except Exception:
            risultato["errore"] = traceback.format_exc()
            return risultato
        finally:
            gestore.do_GET = get_originale
            if premuto:
                u.mouse_event(0x0004, 0, 0, 0, 0)
            if proc is not None:
                risultato["uscita_forzata"] = proc.poll() is None
                if risultato["uscita_forzata"]:
                    try:
                        proc.kill()
                        proc.wait(timeout=5)
                    except (OSError, subprocess.TimeoutExpired) as exc:
                        risultato["errore_terminazione"] = type(exc).__name__
                risultato["codice_uscita"] = proc.poll()
            # Non pubblicare stdout/stderr grezzi: potrebbero contenere URL di
            # sessione. Le sole sentinelle costanti permettono di distinguere
            # un guasto di inizializzazione da un gesto non riconosciuto.
            segnali = {"webview_init_failed": False, "e_abort": False}
            try:
                with open(log, "rb") as lettura:
                    for riga in lettura:
                        riga = riga.lower()
                        segnali["webview_init_failed"] |= b"webview2 initialization failed" in riga
                        segnali["e_abort"] |= b"e_abort" in riga or b"0x80004004" in riga
            except OSError as exc:
                risultato["errore_log"] = type(exc).__name__
            risultato["segnali_runtime"] = segnali
            risultato["profilo_rimosso"] = False
            # Il processo browser può liberare i file subito dopo il processo
            # padre. Ritentare la pulizia per al massimo tre secondi.
            limite_pulizia = time.monotonic() + 3
            while True:
                try:
                    shutil.rmtree(cartella)
                    risultato["profilo_rimosso"] = True
                    break
                except FileNotFoundError:
                    if not os.path.exists(cartella):
                        risultato["profilo_rimosso"] = True
                        break
                except OSError as exc:
                    risultato["errore_pulizia"] = type(exc).__name__
                if time.monotonic() >= limite_pulizia:
                    break
                time.sleep(.2)
            with lock_sonda:
                risultato["traccia_sonda_s"] = dict(traccia_sonda)
            risultato["durata_s"] = round(time.monotonic() - inizio, 3)
            print("Finestra desktop: " + json.dumps({k: risultato.get(k) for k in (
                "tentativo", "fase", "tempi_s", "traccia_sonda_s", "segnali_runtime", "codice_uscita",
                "uscita_forzata", "profilo_rimosso", "durata_s", "motivo", "motivo_trascinamento",
                "finestra", "area_app", "punto_trascinamento", "dopo_trascinamento", *richiesti)}, ensure_ascii=False), flush=True)

    primo = tentativo(1)
    if all(primo.get(nome) for nome in richiesti):
        primo["tentativi_totali"] = 1
        primo["retry_usato"] = False
        return primo

    secondo = tentativo(2)
    secondo["tentativi_totali"] = 2
    secondo["retry_usato"] = True
    secondo["primo_tentativo"] = primo
    return secondo


if FOTO_NATIVE and sys.platform == "win32":
    esiti["finestra_vera"] = prova_finestra()
with open(os.path.join(USCITA, RAPPORTO), "w", encoding="utf-8") as f:
    json.dump(esiti, f, indent=1, ensure_ascii=False, default=str)

# Le schermate non bastano se il browser ha registrato errori JavaScript:
# il workflow deve fallire, così non si archivia una UI apparentemente acquisita ma inutilizzabile.
errori = {nome: righe for nome, righe in esiti.get("errori_js", {}).items() if righe}
if errori:
    dettagli = "; ".join(f"{nome}: {righe[0]}" for nome, righe in errori.items())
    raise SystemExit("Errori JavaScript nella nuova grafica: " + dettagli)

if FOTO:
    try:
        if FOTO_PLAYER:
            verifica_schermate_js(esiti)
        else:
            verifica_schermate_js(esiti, includi_player=False)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc

if FOTO_NATIVE and sys.platform == "win32":
    finestra = esiti.get("finestra_vera", {})
    richiesti = ("aperta", "barra_integrata", "webview_pronta", "si_trascina", "si_ingrandisce", "si_chiude")
    mancanti = [nome for nome in richiesti if not finestra.get(nome)]
    if mancanti:
        raise SystemExit("Verifica finestra desktop non superata: " + ", ".join(mancanti))

if GRUPPI:
    verifica_gruppo_schermate(esiti, *GRUPPI)
if FOTO_PLAYER:
    verifica_player_js(esiti)
print(f"Durata prove web {PARTE}: {time.monotonic() - INIZIO_PROVE:.3f}s")
print(json.dumps(esiti, ensure_ascii=False, default=str)[:3000])
