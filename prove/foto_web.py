"""Schermate della nuova grafica (prova su GitHub): una libreria finta, il server interno e Edge senza finestra
che fotografa ogni pagina. Uso: python prove/foto_web.py cartella_uscita"""
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
USCITA = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "schermate_web")
os.makedirs(USCITA, exist_ok=True)
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()

from core import impostazioni, media, ui_web, visti  # noqa: E402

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
for ep in (1, 2, 3, 4):
    visti.segna("Breaking Bad", 1, ep, True)
for ep in range(1, 11):
    visti.segna("Dark", 1, ep, True)
visti.segna_film("Inception", True, 2010)


class Finta:
    """Quanto basta dell'app per il server: after() esegue subito."""
    def after(self, ms, fn=None):
        if fn:
            threading.Timer(ms / 1000, fn).start()

    def stato(self, testo):
        print(testo)

    def notifica(self, *a):
        pass


class ArchivioFinto:
    in_corso = False

    def __init__(self):
        self.analisi, self.film = media.analizza_libreria(cart)
        self.attivita = {"visti": [], "prossimi": [], "continua": [
            {"tipo": "episodio", "serie": "Breaking Bad", "stagione": 1, "episodio": 5, "titolo": "Gray Matter",
             "percentuale": 40, "minuti_restanti": 28},
            {"tipo": "episodio", "serie": "Stranger Things", "stagione": 1, "episodio": 1, "titolo": "",
             "percentuale": 12, "minuti_restanti": 40}]}

    def carica(self, forza=False):
        pass

    def dopo_segna(self, tranne=None):
        media.applica_visti(self.analisi)


app = Finta()
app.archivio_media = ArchivioFinto()
srv = ui_web.Server(app).avvia()
base = f"http://127.0.0.1:{srv.porta}/?t={srv.chiave}"
print("server:", base)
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
with urllib.request.urlopen(f"http://127.0.0.1:{srv.porta}/api/serie?id={sid}&t={srv.chiave}", timeout=60) as r:
    s = json.loads(r.read())
esiti["serie"] = {"titolo": s.get("titolo"), "stagioni": len(s.get("stagioni") or []), "errore": s.get("errore")}
with open(os.path.join(USCITA, "risposte.json"), "w", encoding="utf-8") as f:
    json.dump(esiti, f, indent=1, ensure_ascii=False, default=str)

edge = next((p for p in glob.glob(r"C:\Program Files*\Microsoft\Edge\Application\msedge.exe")), None) or \
    shutil.which("msedge") or shutil.which("chrome")
print("browser:", edge)
pagine = [("01_home", "#/home"), ("02_home_scorri", "#/home"), ("03_serie", f"#/serie/{sid}"),
          ("04_film", f"#/film/{fid}"), ("05_elenco_serie", "#/elenco/serie"), ("06_elenco_film", "#/elenco/film"),
          ("07_anime", "#/elenco/anime"), ("08_cerca", "#/cerca")]
for nome, hash_ in pagine:
    dest = os.path.join(USCITA, f"{nome}.png")
    altezza = 2400 if nome == "02_home_scorri" else 900
    cmd = [edge, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={tempfile.mkdtemp()}",
           f"--window-size=1440,{altezza}", "--virtual-time-budget=9000", f"--screenshot={dest}", base + hash_]
    r = subprocess.run(cmd, timeout=120, capture_output=True, text=True)
    print(nome, os.path.exists(dest), (r.stderr or "")[-300:])
print(json.dumps(esiti, ensure_ascii=False, default=str)[:2000])
