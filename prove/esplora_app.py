"""Automatic explorer: opens the real interface in random but repeatable order and checks rules that must always hold.

The pages are read from the application, so a new page is explored without touching this file. Nothing here lists the
expected content: the rules (invariants) are general. A failure prints its seed and steps; adding the seed to
`semi_esplorazione.json` repeats that walk forever. The explorer never edits its own rules.

    python prove/esplora_app.py                 # fixed and saved seeds
    python prove/esplora_app.py --semi 40       # forty new random walks
"""
import base64
import glob
import json
import os
import random
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SEMI = Path(__file__).with_name("semi_esplorazione.json")
SEMI_FISSI = (1, 2)
PASSI = 14


# --------------------------------------------------------------------------- the application, with synthetic data
def _servi(modo):
    """Child process: the real server on a small library shaped like the owner's one, without any network."""
    casa = os.environ.get("MYCINEMA_PROVA_CASA") or tempfile.mkdtemp()   # kept between two starts by the phone test
    os.environ["LOCALAPPDATA"] = casa
    if os.environ.get("MYCINEMA_PROVA_REGISTRO"):   # what the PC did, with the time, for whoever reads a failed test
        import logging
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    blocchi = os.environ.get("MYCINEMA_ORDINE_BLOCCHI") == "1"
    if blocchi:   # before any lock of the program exists
        from prove import ordine_blocchi
        ordine_blocchi.installa()
    import datetime as dt
    import threading
    from types import SimpleNamespace
    from core import impostazioni, media, tmdb, ui_web, visti

    def niente_rete(*_a, **_k):
        raise OSError("no network in the explorer")
    socket.create_connection = niente_rete
    tmdb.attivo = lambda: False
    archivio = SimpleNamespace(analisi=None, film=[], attivita=None, errore="", in_corso=False, fase="", iniziata=0,
                               ultimo_tentativo=0, revisione_visione=1, ascoltatori=[], quando=None)
    archivio.carica = archivio.dopo_segna = archivio.aggiorna_visti = lambda *_a, **_k: None
    if modo in ("libreria", "telefono"):
        lib = os.path.join(casa, "libreria") if modo == "telefono" else tempfile.mkdtemp()
        os.makedirs(lib, exist_ok=True)
        impostazioni.imposta("cartella_media", lib)
        copie = os.path.join(casa, "copie") if modo == "telefono" else tempfile.mkdtemp()
        os.makedirs(copie, exist_ok=True)
        impostazioni.imposta("backup_cartella", copie)
        # A long series with old gaps, a finished one, an anime; a movie owned twice under a bilingual name.
        file = [f"Serie TV/Dark/Stagione 01/Dark - S01E{n:02d}.mkv" for n in range(1, 11)]
        file += [f"Anime/Dragon Ball Super/Stagione 01/Dragon Ball Super - S01E{n:02d}.mkv" for n in range(1, 6)]
        file += ["Film/L'incredibile Hulk (2008).mkv", "Film/L'Incredibile Hulk - The Incredible Hulk (2008).mkv",
                 "Film/Thor (2011).mkv", "Film/Iron Man 3 (2013).mkv"]
        for rel in file:
            p = os.path.join(lib, *rel.split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            if not os.path.exists(p):   # the phone test puts real videos here before starting
                with open(p, "wb") as f:
                    f.write(rel[:6].encode() * 50)
        media.scheda_serie = lambda *_a, **_k: None
        archivio.analisi, archivio.film = media.analizza_libreria(lib)
        hulk = {"id": 1724, "titolo": "L'incredibile Hulk", "generi": ["Azione"]}
        info = {p: hulk if "Hulk" in p else {"id": abs(hash(p)) % 9999 + 2000, "titolo": t, "generi": ["Azione"]}
                for t, _, p in archivio.film}
        media.analizza_libreria.film_info = info
        # The identification gives the official title to both files, as on the owner PC.
        archivio.film = [(info[p]["titolo"], an, p) for _, an, p in archivio.film]
        vecchia = dt.date.today() - dt.timedelta(days=900)
        for s in archivio.analisi:
            if s["nome"] == "Dragon Ball Super":
                s["stagioni"][1]["mancano"] = [(n, f"Episodio {n}", vecchia + dt.timedelta(days=7 * n)) for n in range(6, 50)]
                s["mancanti"] = 44
        for ep in range(1, 4):
            visti.segna("Dark", 1, ep, True)
        visti.segna_film("Iron Man 3", True, 2013)
    if modo == "telefono":
        impostazioni.imposta("web_pin", "246810")
        impostazioni.imposta("web_telefono", True)
        from core import anteprime, controllo_file   # the pictures of the seek bar, as after a night of the PC
        if controllo_file._strumento("ffmpeg"):
            threading.Thread(target=anteprime.lavora, args=([p for _, _, p in archivio.film if os.path.getsize(p) > 10000],), daemon=True).start()
    app = SimpleNamespace(icona=None, guardando=False, osservatore_raccolta=None, archivio_media=archivio, sincronia=None,
                          _chiusura=threading.Event(), notifica=lambda *_a, **_k: None,
                          controlla_aggiornamenti=lambda *_a, **_k: None)

    def dopo(ms, fn=None, *a):
        if fn:
            t = threading.Timer(ms / 1000, fn, a)
            t.daemon = True
            t.start()
    app.after = dopo
    valore = lambda v: SimpleNamespace(get=lambda: v, set=lambda _v: None)   # noqa: E731
    telefono = SimpleNamespace(pc=valore(""), tel=valore("/sdcard/Movies/MyCinema"), wifi=[], in_corso=False, stop=threading.Event(),
                               ultimo_giro=0, righe=[], avanz=None, finito_testo="", salva=lambda: None, scrivi=lambda _m: None,
                               _telefono=lambda avvisa=True: None,
                               **{k: valore(False) for k in ("auto", "altrove", "prossimi", "togli_visti", "specchio", "doppia",
                                                             "ordina", "titoli", "ordina_pc")})
    app.telefono = lambda: telefono
    from core import pc   # the explorer and the TV round press «Shut down the PC» too: the machine that runs the test stays on
    pc.spegni = pc.sospendi = lambda *_a: True
    pc.secondi_inattivo = lambda: 9999
    app.ui = srv = ui_web.Server(app).avvia()
    import faulthandler   # a server that stops answering can be asked where it is
    if hasattr(faulthandler, "register"):
        faulthandler.register(signal.SIGUSR1, all_threads=True)
    print(json.dumps({"base": f"http://127.0.0.1:{srv.porta}/?t={srv.chiave}"}), flush=True)
    sys.stdin.read()   # the parent closes the pipe when it has finished
    if blocchi:
        print(json.dumps({"incroci": ordine_blocchi.incroci(), "coppie": len(ordine_blocchi.archi), "racconto": ordine_blocchi.racconto()}), flush=True)
    os._exit(0)


class Applicazione:
    def __init__(self, modo, **ambiente):
        env = dict(os.environ, PYTHONIOENCODING="utf-8", **ambiente)
        self.registro = tempfile.TemporaryFile(mode="w+", encoding="utf-8")
        self.p = subprocess.Popen([sys.executable, "-B", __file__, "--servi", modo], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=self.registro, text=True, encoding="utf-8", cwd=ROOT, env=env)
        while True:
            riga = self.p.stdout.readline()
            if riga.startswith('{"base"'):
                self.base = json.loads(riga)["base"]
                break
            if not riga:
                self.registro.seek(0)
                raise RuntimeError("application not started: " + self.registro.read()[-1500:])

    def chiudi(self):
        self.p.stdin.close()
        try:
            self.p.wait(10)
        except subprocess.TimeoutExpired:
            self.p.kill()
        self.p.stdout.close()
        self.registro.close()


# --------------------------------------------------------------------------- the browser
def trova_browser():
    return (next(iter(glob.glob(r"C:\Program Files*\Microsoft\Edge\Application\msedge.exe")), None)
            or shutil.which("msedge") or shutil.which("google-chrome") or shutil.which("chrome") or shutil.which("chromium"))


class Browser:
    """Minimal DevTools client: standard library only."""

    def __init__(self, percorso):
        self.profilo = tempfile.mkdtemp()
        self.p = subprocess.Popen([percorso, "--headless=new", "--no-sandbox", "--disable-gpu", "--no-first-run",
                                   "--remote-allow-origins=*", "--remote-debugging-port=0", f"--user-data-dir={self.profilo}",
                                   "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        attivo, scadenza = os.path.join(self.profilo, "DevToolsActivePort"), time.monotonic() + 40
        while True:
            try:
                with open(attivo, encoding="utf-8") as f:
                    porta = int(f.readline())
                with urllib.request.urlopen(f"http://127.0.0.1:{porta}/json", timeout=5) as r:
                    url = next(x for x in json.load(r) if x["type"] == "page")["webSocketDebuggerUrl"]
                break
            except (OSError, ValueError, StopIteration):
                if time.monotonic() > scadenza or self.p.poll() is not None:
                    raise RuntimeError("the browser did not start") from None
                time.sleep(0.1)
        u = urlparse(url)
        self.s = socket.create_connection((u.hostname, u.port), timeout=60)
        chiave = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall(f"GET {u.path} HTTP/1.1\r\nHost: {u.netloc}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                       f"Sec-WebSocket-Key: {chiave}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        testa = b""
        while b"\r\n\r\n" not in testa:
            testa += self._esatti(1)
        self.n, self.errori = 0, []
        for dominio in ("Runtime", "Page", "Log"):
            self.comando(dominio + ".enable")
        self.comando("Emulation.setFocusEmulationEnabled", enabled=True)   # without it no focus event is ever sent

    def _esatti(self, n):
        dati = b""
        while len(dati) < n:
            pezzo = self.s.recv(n - len(dati))
            if not pezzo:
                raise RuntimeError("browser connection closed")
            dati += pezzo
        return dati

    def _ricevi(self):
        testo = b""
        while True:
            a, b = self._esatti(2)
            n = b & 127
            n = struct.unpack("!H", self._esatti(2))[0] if n == 126 else struct.unpack("!Q", self._esatti(8))[0] if n == 127 else n
            testo += self._esatti(n)
            if a & 128:
                if a & 15 in (0, 1):
                    return json.loads(testo)
                testo = b""

    def comando(self, metodo, **parametri):
        self.n += 1
        dati = json.dumps({"id": self.n, "method": metodo, "params": parametri}).encode()
        n, m = len(dati), os.urandom(4)
        testa = bytes([129, 128 | n]) if n < 126 else bytes([129, 254]) + struct.pack("!H", n) if n < 65536 \
            else bytes([129, 255]) + struct.pack("!Q", n)
        self.s.sendall(testa + m + bytes(v ^ m[i & 3] for i, v in enumerate(dati)))
        while True:
            r = self._ricevi()
            if r.get("method") == "Runtime.exceptionThrown":
                d = r["params"]["exceptionDetails"]
                self.errori.append((d.get("exception") or {}).get("description") or d.get("text"))
            if r.get("id") == self.n:
                if "error" in r:
                    raise RuntimeError(f"{metodo}: {r['error']}")
                return r["result"]

    def js(self, codice):
        r = self.comando("Runtime.evaluate", expression="(async()=>{" + codice + "})()", awaitPromise=True, returnByValue=True,
                         userGesture=True)
        if r.get("exceptionDetails"):
            raise RuntimeError(str((r["exceptionDetails"].get("exception") or {}).get("description"))[:600])
        return r["result"].get("value")

    def apri(self, url, larghezza=1440, altezza=900):
        self.comando("Emulation.setDeviceMetricsOverride", width=larghezza, height=altezza, deviceScaleFactor=1, mobile=False)
        self.comando("Page.navigate", url="about:blank")
        self.comando("Page.navigate", url=url)
        for _ in range(200):
            try:
                if self.js("return typeof vai === 'function' && !!window.PAGINE_EXTRA && !!document.querySelector('#contenuto h1, #contenuto .vuoto, #contenuto .attesa, #contenuto .hero')"):
                    return
            except RuntimeError:
                pass
            time.sleep(0.05)
        raise RuntimeError("the interface did not open")

    def chiudi(self):
        self.s.close()
        self.p.terminate()
        try:
            self.p.wait(10)
        except subprocess.TimeoutExpired:
            self.p.kill()
        shutil.rmtree(self.profilo, ignore_errors=True)


# --------------------------------------------------------------------------- rules
# Answers can be made slow from the page; the open requests are counted, to know when nothing is left to arrive.
STRUMENTI = r"""
if (!window.__esplora) {
  window.__esplora = { attesa: () => 0, aperte: 0 };
  const vero = window.fetch.bind(window);
  window.fetch = async (u, o) => {
    if (String(u).includes('/api/comandi')) return vero(u, o);   // stays open on purpose, waiting for orders from other devices
    const e = window.__esplora, ms = o && o.method === "POST" ? 0 : e.attesa(String(u));
    e.aperte++;
    try { if (ms) await new Promise(r => setTimeout(r, ms)); return await vero(u, o); }
    finally { setTimeout(() => e.aperte--, 0); }
  };
  window.__quiete = async (ms = 9000) => {
    const fine = Date.now() + ms; let ferma = 0;
    while (Date.now() < fine) {
      await new Promise(r => setTimeout(r, 40));
      ferma = window.__esplora.aperte ? 0 : ferma + 1;
      if (ferma >= 5) return true;
    }
    return false;
  };
}"""
PAGINE_JS = """return [...new Set(["home", ...[...document.querySelectorAll('#barra a[data-pagina]')].map(a => a.getAttribute('href').slice(2)),
  ...Object.keys(window.PAGINE_EXTRA).filter(p => !['titolo', 'persona', 'anteprima'].includes(p))])];"""
STATO_JS = r"""
const visibile = el => el && el.getClientRects().length > 0 && getComputedStyle(el).visibility !== 'hidden';
const c = document.querySelector('#contenuto'), testo = c.innerText;
const nome = s => s.toLowerCase().normalize('NFKD').replace(/[^a-z0-9]/g, '');
const doppie = [];
for (const riga of c.querySelectorAll('.griglia, .scorri')) {
  const visti = new Set();
  for (const card of riga.querySelectorAll('.card')) {
    const k = nome(card.querySelector('.titolo')?.textContent || '') + '|' + (card.querySelector('.sotto')?.textContent.match(/(19|20)\d\d/)?.[0] || '');
    if (k !== '|' && visti.has(k)) doppie.push(k); visti.add(k);
  }
}
return { titolo: c.querySelector('h1')?.textContent.trim() || '', hash: location.hash,
  rotella: [...c.querySelectorAll('.attesa .rotella')].some(visibile),
  sporco: (testo.match(/undefined|\bNaN\b|\[object Object\]|\{\w+\}/g) || []).slice(0, 3),
  chiavi: (testo.match(/\b(?:web|page|settings|raccolta|home|stats|start|copies)\.[a-z_]+\b/g) || []).slice(0, 3),
  doppie, largo: document.documentElement.scrollWidth - innerWidth,
  menu: document.querySelector('#foglio-altro') ? !document.querySelector('#foglio-altro').hidden : null };"""


def regole(stato, atteso=None):
    """What must hold on any page once every answer has arrived."""
    guasti = []
    if stato["rotella"]:
        guasti.append("attesa-infinita: the page still shows the waiting wheel")
    if stato["sporco"] or stato["chiavi"]:
        guasti.append(f"testo-sporco: {stato['sporco'] + stato['chiavi']}")
    if stato["doppie"]:
        guasti.append(f"copertina-doppia: {stato['doppie']}")
    if stato["largo"] > 1:
        guasti.append(f"larghezza: {stato['largo']} px wider than the window")
    if atteso is not None and stato["titolo"] != atteso:
        guasti.append(f"pagina-sbagliata: shows «{stato['titolo']}», expected «{atteso}»")
    return guasti


class Esploratore:
    def __init__(self, browser, base):
        self.b, self.base = browser, base

    def apri(self):
        self.b.apri(self.base + "#/home")
        self.b.js(STRUMENTI)
        self.b.js("await __quiete()")
        self.b.errori.clear()

    def vai(self, pagina, attendi=True):
        self.b.js(f"location.hash = {json.dumps('#/' + pagina)};" + ("await new Promise(r => setTimeout(r, 30)); await __quiete();" if attendi else ""))

    def stato(self):
        return self.b.js(STATO_JS)

    def con_calma(self):
        """Every page alone. Returns the problems and the title each page has when nothing disturbs it."""
        self.apri()
        guasti, titoli = {}, {}
        for pagina in self.b.js(PAGINE_JS):
            self.vai(pagina)
            for _ in range(6):   # a page may ask again after a pause while a job is running
                stato = self.stato()
                if not stato["rotella"]:
                    break
                self.b.js("await new Promise(r => setTimeout(r, 900)); await __quiete();")
            titoli[pagina] = stato["titolo"]
            problemi = regole(stato) + [f"errore-javascript: {e[:300]}" for e in self.b.errori]
            self.b.errori.clear()
            if problemi:
                guasti[pagina] = problemi
        return guasti, titoli

    def coperta(self, pagina, altra, atteso):
        """Leave `pagina` while its answer is still travelling: the late answer must not cover the page opened meanwhile."""
        self.b.js("__esplora.attesa = u => /nome=(lavori|avvisi)|stato|visione/.test(u) ? 0 : 450;")
        self.vai(pagina, attendi=False)
        self.b.js("await new Promise(r => setTimeout(r, 60)); __esplora.attesa = () => 0;")
        self.vai(altra)
        stato = self.stato()
        self.b.errori.clear()
        return regole(stato, atteso)

    def menu_aperto(self, pagina):
        """The menu opened while a page is loading stays open when the page arrives."""
        self.b.js("__esplora.attesa = u => /nome=(lavori|avvisi)|stato|visione/.test(u) ? 0 : 450;")
        self.vai(pagina, attendi=False)
        aperto = self.b.js("""await new Promise(r => setTimeout(r, 60)); document.querySelector('#barra-altro').click();
          __esplora.attesa = () => 0; await __quiete(); const a = !document.querySelector('#foglio-altro').hidden;
          if (a) document.querySelector('#barra-altro').click(); return a;""")
        self.b.errori.clear()
        return [] if aperto else ["menu-chiuso: the menu closed by itself when the page finished loading"]

    def passeggiata(self, seme, titoli, passi=PASSI):
        """Random walk with random delays. The same seed gives the same walk."""
        caso, storia = random.Random(seme), []
        self.apri()
        pagine, pila = sorted(titoli), ["home"]
        for _ in range(passi):
            pagina, ritardo = caso.choice(pagine), caso.choice((0, 0, 150, 400, 700))
            gesto = caso.choice(("vai", "vai", "vai", "indietro", "menu"))
            if gesto == "indietro" and len(pila) < 2:
                gesto = "vai"   # nothing to go back to: it would leave the application
            if gesto == "indietro":
                pila.pop()
            elif pagina != pila[-1]:   # the same address again adds nothing to the history
                pila.append(pagina)
            storia.append(f"{gesto} {pagina} {ritardo}ms")
            self.b.js(f"__esplora.attesa = u => /nome=(lavori|avvisi)|stato|visione/.test(u) ? 0 : {ritardo};")
            if gesto == "indietro":
                self.b.js("history.back(); await new Promise(r => setTimeout(r, 40));")
            else:
                self.vai(pagina, attendi=False)
                if gesto == "menu":
                    self.b.js("""document.querySelector('#barra-altro').click(); await new Promise(r => setTimeout(r, 30));
                      document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));""")
            time.sleep(caso.choice((0, 0.05, 0.2, 0.5)))
        self.b.js("__esplora.attesa = () => 0; await __quiete(15000);")
        stato = self.stato()
        finale = (stato["hash"] or "#/home")[2:]
        guasti = regole(stato, titoli.get(finale))
        guasti += [f"errore-javascript: {e[:300]}" for e in self.b.errori]
        self.b.errori.clear()
        return [f"{g} | seed {seme}: " + " > ".join(storia) for g in guasti]


def semi_salvati():
    return [x["seme"] for x in json.loads(SEMI.read_text(encoding="utf-8"))] if SEMI.exists() else []


def principale(nuovi):
    percorso = trova_browser()
    if not percorso:
        raise SystemExit("No Chromium browser available")
    semi = [*SEMI_FISSI, *semi_salvati()] + [random.SystemRandom().randrange(10, 10 ** 9) for _ in range(nuovi)]
    trovati = []
    app, browser = Applicazione("libreria"), Browser(percorso)
    try:
        e = Esploratore(browser, app.base)
        guasti, titoli = e.con_calma()
        trovati += [f"{p}: {g}" for p, v in guasti.items() for g in v]
        for seme in semi:
            r = e.passeggiata(seme, titoli)
            trovati += r
            print(f"seed {seme}: {'FOUND' if r else 'ok'}", flush=True)
    finally:
        browser.chiudi()
        app.chiudi()
    print("\n".join(trovati) or "Nothing found")
    return bool(trovati)


if __name__ == "__main__":
    if "--servi" in sys.argv:
        _servi(sys.argv[-1])
    n = int(sys.argv[sys.argv.index("--semi") + 1]) if "--semi" in sys.argv else 0
    raise SystemExit(principale(n))
