"""Prove della sincronia MyCinema ⇄ Jellyfin, con un Jellyfin finto (server locale): girano ovunque, anche senza Windows.

    python prove/prove_sincronia.py
"""
import json
import os
import re
import sys
import tempfile
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(QUI))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="mycinema_prova_")

from core import credenziali, impostazioni, profili, streaming, visti  # noqa: E402

# ----------------------------------------------------------------------------- Jellyfin finto
BIB = [  # id, tipo, nome, serie, stagione, episodio, anno, percorso
    ("e1", "Episode", "Pilot", "Dark", 1, 1, 2017, r"D:\Film\Serie TV\Dark\Stagione 1\Dark S01E01.mkv"),
    ("e2", "Episode", "Secrets", "Dark", 1, 2, 2017, r"D:\Film\Serie TV\Dark\Stagione 1\Dark S01E02.mkv"),
    ("e3", "Episode", "Uno", "Naruto", 1, 1, 2002, r"D:\Film\Anime\Naruto\Stagione 1\Naruto S01E01.mkv"),
    ("m1", "Movie", "Dune", None, None, None, 1984, r"D:\Film\Film\Dune (1984)\Dune (1984).mkv"),
    ("m2", "Movie", "Dune", None, None, None, 2021, r"D:\Film\Film\Dune (2021)\Dune (2021).mkv"),
]
STATO = {"giocati": {"e1"}, "chiamate": [], "uid": "u1"}


def _item(r):
    i, tipo, nome, serie, st, ep, anno, p = r
    d = {"Id": i, "Type": tipo, "Name": nome, "ProductionYear": anno, "Path": p,
         "UserData": {"Played": i in STATO["giocati"], "PlayCount": 1 if i in STATO["giocati"] else 0}}
    if serie:
        d.update(SeriesName=serie, ParentIndexNumber=st, IndexNumber=ep)
    return d


class Finto(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _rispondi(self, codice, corpo=None):
        dati = json.dumps(corpo).encode() if corpo is not None else b""
        self.send_response(codice)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(dati)))
        self.end_headers()
        self.wfile.write(dati)

    def _gestisci(self, metodo):
        url = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(url.query)
        lunghezza = int(self.headers.get("Content-Length") or 0)
        corpo = json.loads(self.rfile.read(lunghezza) or b"null") if lunghezza else None
        STATO["chiamate"].append((metodo, url.path, q, corpo))
        p = url.path
        if p == "/System/Info/Public":
            return self._rispondi(200, {"StartupWizardCompleted": True})
        if p == "/Users/Me":
            return self._rispondi(200, {"Id": STATO["uid"]})
        if re.fullmatch(r"/Users/[^/]+/PlayedItems/\w+", p):   # indirizzo vecchio: Jellyfin recente risponde 404
            return self._rispondi(404, {"errore": "non esiste"})
        m = re.fullmatch(r"/UserPlayedItems/(\w+)", p)
        if m:
            (STATO["giocati"].add if metodo == "POST" else STATO["giocati"].discard)(m.group(1))
            return self._rispondi(200, {})
        if p in ("/Library/Media/Updated", "/Library/Refresh"):
            return self._rispondi(204)
        if re.fullmatch(r"/Users/[^/]+/Items/Resume", p) or p == "/Shows/NextUp":
            return self._rispondi(200, {"Items": []})
        if re.fullmatch(r"/Users/[^/]+/Items", p):
            voci = [r for r in BIB if r[1] in q.get("IncludeItemTypes", ["Episode,Movie"])[0].split(",")]
            if q.get("IsPlayed") == ["true"]:
                voci = [r for r in voci if r[0] in STATO["giocati"]]
            if q.get("Filters") == ["IsUnplayed"]:
                voci = [r for r in voci if r[0] not in STATO["giocati"]]
            return self._rispondi(200, {"Items": [_item(r) for r in voci], "TotalRecordCount": len(voci)})
        return self._rispondi(404, {})

    def do_GET(self):
        self._gestisci("GET")

    def do_POST(self):
        self._gestisci("POST")

    def do_DELETE(self):
        self._gestisci("DELETE")


def quante(metodo, inizio):
    return sum(1 for c in STATO["chiamate"] if c[0] == metodo and c[1].startswith(inizio))


# ----------------------------------------------------------------------------- le prove
esiti = []


def prova(nome):
    def deco(fn):
        try:
            fn()
            esiti.append((nome, True, ""))
            print(f"  ok   {nome}")
        except Exception as exc:   # noqa: BLE001
            esiti.append((nome, False, repr(exc)))
            print(f"  FALLITA {nome}: {exc!r}")
        return fn
    return deco


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Finto)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    streaming.INDIRIZZO = f"http://127.0.0.1:{server.server_address[1]}"
    impostazioni.imposta("jellyfin_token", "token-finto")
    streaming.REFRESH_MIN_S = 1
    print("Sincronia MyCinema ⇄ Jellyfin")

    @prova("un «visto» a mano arriva su Jellyfin (episodio e film)")
    def _():
        assert "e2" not in STATO["giocati"]
        n = streaming.rifletti_visto([{"tipo": "episodio", "serie": "Dark", "stagione": 1, "episodio": 2}], True)
        assert n == 1 and "e2" in STATO["giocati"], STATO["giocati"]
        n = streaming.rifletti_visto([{"tipo": "film", "titolo": "Dune", "anno": 2021}], True)
        assert n == 1 and "m2" in STATO["giocati"] and "m1" not in STATO["giocati"], "i due Dune vanno distinti"

    @prova("un «non visto» a mano arriva su Jellyfin")
    def _():
        streaming.rifletti_visto([{"tipo": "episodio", "serie": "Dark", "stagione": 1, "episodio": 2}], False)
        assert "e2" not in STATO["giocati"]

    @prova("il nome della serie scritto in modo diverso (the.dark) si riconosce")
    def _():
        assert streaming.rifletti_visto([{"tipo": "episodio", "serie": "DARK", "stagione": 1, "episodio": 2}], True) == 1
        streaming.rifletti_visto([{"tipo": "episodio", "serie": "dark", "stagione": 1, "episodio": 2}], False)

    @prova("un episodio che Jellyfin non ha non dà errore")
    def _():
        assert streaming.rifletti_visto([{"tipo": "episodio", "serie": "Boh", "stagione": 9, "episodio": 9}], True) == 0

    @prova("la mappa dei file si legge una volta sola per tante richieste")
    def _():
        streaming._indice["t"] = 0
        prima = quante("GET", "/Users/u1/Items")
        for ep in (1, 2, 1, 2):
            streaming.rifletti_visto([{"tipo": "episodio", "serie": "Dark", "stagione": 1, "episodio": ep}], True)
        assert quante("GET", "/Users/u1/Items") - prima == 1, quante("GET", "/Users/u1/Items") - prima
        streaming.rifletti_visto([{"tipo": "episodio", "serie": "Dark", "stagione": 1, "episodio": 2}], False)

    @prova("id_elemento trova il file dal percorso (senza scorrere tutta la libreria)")
    def _():
        prima = quante("GET", "/Users/u1/Items")
        assert streaming.id_elemento(r"D:\Film\Anime\Naruto\Stagione 1\Naruto S01E01.mkv") in (None, "e3")
        assert quante("GET", "/Users/u1/Items") - prima <= 2

    @prova("dopo la Raccolta Jellyfin rilegge solo i file nuovi (nessuna lettura completa)")
    def _():
        STATO["chiamate"].clear()
        streaming._refresh.update(ultimo=0.0, timer=None)
        streaming.aggiorna_librerie([(r"D:\Film\Film\X (2020)\X (2020).mkv", "Created")])
        assert quante("POST", "/Library/Media/Updated") == 1 and quante("POST", "/Library/Refresh") == 0
        corpo = next(c[3] for c in STATO["chiamate"] if c[1] == "/Library/Media/Updated")
        # anche la cartella nuova del film, così Jellyfin non deve aspettare di scoprirla da solo
        assert corpo == {"Updates": [{"Path": r"D:\Film\Film\X (2020)", "UpdateType": "Created"},
                                     {"Path": r"D:\Film\Film\X (2020)\X (2020).mkv", "UpdateType": "Created"}]}, corpo
        STATO["chiamate"].clear()
        streaming.aggiorna_librerie([(r"D:\Film\Anime\Death Note\Stagione 01\Death Note - S01E01.mp4", "Created")])
        corpo = next(c[3] for c in STATO["chiamate"] if c[1] == "/Library/Media/Updated")
        assert [u["Path"] for u in corpo["Updates"]][:2] == [r"D:\Film\Anime\Death Note",
                                                            r"D:\Film\Anime\Death Note\Stagione 01"], corpo

    @prova("molte richieste di «aggiorna librerie» ravvicinate diventano una sola lettura (poi al massimo una in coda)")
    def _():
        STATO["chiamate"].clear()
        streaming._refresh.update(ultimo=0.0, timer=None)
        for _ in range(6):
            streaming.aggiorna_librerie()
        time.sleep(0.3)
        assert quante("POST", "/Library/Refresh") == 1, quante("POST", "/Library/Refresh")
        time.sleep(1.6)
        assert quante("POST", "/Library/Refresh") == 2, quante("POST", "/Library/Refresh")   # quella messa in coda
        time.sleep(1.2)
        assert quante("POST", "/Library/Refresh") == 2

    @prova("i «non visti» si rileggono solo ogni mezz'ora")
    def _():
        streaming._non_visti_ricordo.clear()
        a1 = streaming.attivita_jellyfin()
        a2 = streaming.attivita_jellyfin()
        assert a1["non_visti"] is not None and a2["non_visti"] is None

    @prova("tolto «visto» dalla TV → lo toglie anche MyCinema; i segni a mano restano")
    def _():
        d = visti.carica()
        d["serie"] = {"dark": {"nome": "Dark", "episodi": {"1x1": "2026-12-01", "1x2": "manuale"}}}
        d["film"] = {}
        visti.salva(d)
        STATO["giocati"].clear()   # sulla TV hai tolto tutto
        streaming._non_visti_ricordo.clear()
        visti.unisci_jellyfin(streaming.attivita_jellyfin())
        ep = visti.carica()["serie"]["dark"]["episodi"]
        assert "1x1" not in ep, ep
        assert ep.get("1x2") == "manuale", ep

    @prova("visto sulla TV → lo aggiunge MyCinema; senza novità non scrive sul disco")
    def _():
        STATO["giocati"].add("e3")
        a = streaming.attivita_jellyfin()
        assert visti.unisci_jellyfin(a) == 1
        scritture = []
        originale = visti.salva
        visti.salva = lambda d: scritture.append(1) or originale(d)
        try:
            assert visti.unisci_jellyfin(a) == 0
        finally:
            visti.salva = originale
        assert not scritture, "ha riscritto visti.json senza cambiamenti"

    @prova("Jellyfin spento: nessun errore e nessuna attesa")
    def _():
        vecchio = streaming.INDIRIZZO
        streaming.INDIRIZZO = "http://127.0.0.1:9"
        try:
            t = time.time()
            assert streaming.rifletti_visto([{"tipo": "film", "titolo": "Dune", "anno": 2021}], True) == 0
            streaming.aggiorna_librerie([("x", "Created")])
            assert time.time() - t < 5
        finally:
            streaming.INDIRIZZO = vecchio

    @prova("lettura token di profilo non effettua richieste o salvataggi")
    def _():
        profilo = {"id": "secondario", "jellyfin_id": None, "nome": "Secondario"}
        archivio = {"token": "token-profilo", "jellyfin_id": None}
        with mock.patch.object(profili, "attivo", return_value=profilo), \
             mock.patch.object(credenziali, "carica", return_value=archivio), \
             mock.patch.object(streaming, "_richiesta") as richiesta, \
             mock.patch.object(profili, "aggiorna_identita") as aggiorna, \
             mock.patch.object(impostazioni, "salva") as salva:
            assert streaming.token_attivo() == "token-profilo"
            richiesta.assert_not_called()
            aggiorna.assert_not_called()
            salva.assert_not_called()

    @prova("lettura token legacy è compatibile ma non migra né salva")
    def _():
        profilo = {"id": "principale", "jellyfin_id": None, "nome": "Casa"}
        with mock.patch.object(profili, "attivo", return_value=profilo), \
             mock.patch.object(credenziali, "carica", return_value=None), \
             mock.patch.object(impostazioni, "carica", return_value={"jellyfin_token": "token-legacy"}), \
             mock.patch.object(streaming, "_richiesta") as richiesta, \
             mock.patch.object(credenziali, "salva") as salva:
            assert streaming.token_attivo() == "token-legacy"
            richiesta.assert_not_called()
            salva.assert_not_called()

    server.shutdown()
    bocciate = [e for e in esiti if not e[1]]
    print(f"\n{len(esiti) - len(bocciate)} prove su {len(esiti)} riuscite")
    return 1 if bocciate else 0


if __name__ == "__main__":
    sys.exit(main())
