"""Local ntfy, TVmaze and rejected-key TMDB for the mandatory suite.

Requests really travel over HTTP to a loopback server: only the host changes, so the
application still builds URLs, headers and bodies and parses the replies itself.
Unknown paths answer 404 and are recorded, never forwarded to the Internet.
Real services stay covered by the separate, non-blocking servizi-esterni.yml workflow.
"""
import json
import threading
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

OSPITI = {"ntfy.sh": "ntfy", "api.tvmaze.com": "tvmaze", "api.themoviedb.org": "tmdb"}


def _serie(numero, nome, generi, stato, stagioni, durata, **altro):
    episodi = [{"season": st, "number": n, "name": f"Episode {n}", "type": "regular", "runtime": durata,
                "airdate": f"{2010 + st}-01-{n:02d}"} for st, quanti in stagioni.items() for n in range(1, quanti + 1)]
    return dict({"id": numero, "name": nome, "genres": generi, "status": stato, "type": "Scripted",
                 "language": "English", "premiered": "2011-01-01", "rating": {"average": 8.8}, "weight": 90,
                 "image": None, "summary": "<p>Synthetic plot.</p>", "akas": [], "url": f"https://example.test/{numero}",
                 "_embedded": {"episodes": episodi}}, **altro)


SERIE = [
    _serie(1, "Breaking Bad", ["Drama", "Crime"], "Ended", {1: 7}, 60),
    _serie(2, "The Last of Us", ["Drama", "Horror"], "Running", {1: 9, 2: 7}, 60),
    _serie(3, "Sakamoto Days", ["Action", "Anime"], "Running", {1: 22}, 25, type="Animation", language="Japanese"),
]
IN_ONDA = [_serie(50, "Synthetic Drama", ["Drama"], "Running", {1: 1}, 45),
           _serie(51, "Synthetic News", ["Drama"], "Running", {1: 1}, 45, type="News"),
           _serie(52, "Synthetic Low Rating", ["Drama"], "Running", {1: 1}, 45, rating={"average": 3})]


class Servizi:
    def __init__(self):
        self.messaggi, self.richieste, self.sconosciute, self.guasto = {}, [], [], None
        self._blocco = threading.Lock()
        esterno = self

        class Gestore(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _rispondi(self, codice, corpo):
                self.send_response(codice)
                self.send_header("Content-Length", str(len(corpo)))
                self.end_headers()
                self.wfile.write(corpo)

            def _tutto(self):
                corpo = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                self._rispondi(*esterno._risposta(self.command, self.path, corpo))

            do_GET = do_POST = _tutto

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Gestore)
        self._server.daemon_threads = True
        self._filo = threading.Thread(target=self._server.serve_forever, daemon=True, name="servizi-simulati")

    def _risposta(self, metodo, percorso, corpo):
        _, servizio, resto = percorso.split("/", 2)
        parti = urllib.parse.urlsplit("/" + resto)
        q = urllib.parse.parse_qs(parti.query)
        with self._blocco:
            self.richieste.append((servizio, metodo, parti.path))
            if self.guasto:
                return self.guasto, b"{}"
            dati = getattr(self, "_" + servizio)(metodo, parti.path, q, corpo)
            if dati is None:
                self.sconosciute.append((servizio, metodo, parti.path))
                return 404, b"null"
            return dati if isinstance(dati, tuple) else (200, json.dumps(dati).encode())

    def _tmdb(self, *_):
        return 401, b'{"status_code": 7, "status_message": "Invalid API key"}'

    def _tvmaze(self, metodo, percorso, q, corpo):
        nome = (q.get("q") or [""])[0].casefold()
        trovate = [s for s in SERIE if s["name"].casefold() == nome]
        if percorso == "/search/shows":
            return [{"score": 1, "show": {k: v for k, v in s.items() if k != "_embedded"}} for s in trovate]
        if percorso == "/singlesearch/shows":
            return trovate[0] if trovate else (404, b"null")
        if percorso == "/schedule/web":
            return [{"_embedded": {"show": s}} for s in IN_ONDA]
        return [{"show": s} for s in IN_ONDA] if percorso == "/schedule" else None

    def _ntfy(self, metodo, percorso, q, corpo):
        nomi = [p for p in percorso.split("/") if p]
        if metodo == "POST":
            if nomi:
                canale, testo = nomi[0], corpo.decode()
            else:   # JSON publishing: ntfy rejects a message without a topic
                dati = json.loads(corpo)
                canale, testo = dati.get("topic"), dati.get("message", "")
                if not canale:
                    return 400, b'{"error": "topic required"}'
            coda = self.messaggi.setdefault(canale, [])
            voce = {"id": f"{canale}-{len(coda) + 1}", "event": "message", "topic": canale, "message": testo}
            coda.append(voce)
            return voce
        if len(nomi) == 2 and nomi[1] == "json":
            coda, da = self.messaggi.get(nomi[0], []), (q.get("since") or ["all"])[0]
            ids = [m["id"] for m in coda]
            nuove = coda[ids.index(da) + 1:] if da in ids else coda
            return 200, "\n".join(json.dumps(m) for m in nuove).encode()
        return None

    def __enter__(self):
        self._filo.start()
        self._apri = vero = urllib.request.urlopen
        radice = f"http://127.0.0.1:{self._server.server_port}/"

        def apri(richiesta, *a, **k):
            url = richiesta.full_url if isinstance(richiesta, urllib.request.Request) else richiesta
            parti = urllib.parse.urlsplit(url)
            if parti.hostname not in OSPITI:
                return vero(richiesta, *a, **k)
            nuovo = radice + OSPITI[parti.hostname] + (parti.path or "/") + ("?" + parti.query if parti.query else "")
            if isinstance(richiesta, urllib.request.Request):
                nuovo = urllib.request.Request(nuovo, data=richiesta.data, headers=dict(richiesta.header_items()),
                                               method=richiesta.get_method())
            return vero(nuovo, *a, **k)

        # Simulated services also cover callers using the guarded API transport.
        # Only the test fixture translates validated provider requests into loopback HTTP.
        from core import rete_sicura
        self._apri_api = vero_api = rete_sicura.apri_api

        def apri_api(req, hosts, timeout, *, consenti_redirect=True):
            host = rete_sicura.host_https(req.full_url)
            if host in OSPITI:
                if host not in hosts:
                    raise rete_sicura.DestinazioneNonConsentita()
                return apri(req, timeout=timeout)
            return vero_api(req, hosts, timeout, consenti_redirect=consenti_redirect)

        urllib.request.urlopen = apri
        rete_sicura.apri_api = apri_api
        return self

    def __exit__(self, *_):
        from core import rete_sicura
        urllib.request.urlopen = self._apri
        rete_sicura.apri_api = self._apri_api
        self._server.shutdown()
        self._server.server_close()
        self._filo.join(5)
