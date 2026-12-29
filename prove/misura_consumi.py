"""What the real program uses: CPU, memory and disk, at rest in the background, with its window open and while a movie is streamed.

    python prove/misura_consumi.py [seconds per phase]

Own data folder and invented movies: nothing of the user is read. Fails over the limits below, so that an extra timer or a leak shows up."""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[1]
FERMO = 40            # seconds left to the start, which is allowed to work
AVVIO = 30            # seconds to a ready Home, on a slow test machine
MBIT = 60             # a heavy 4K movie
# % of ONE core, MB of memory, MB written per minute
LIMITI = {"in sfondo": (2, 200, 3), "finestra aperta": (4, 220, 6), "film in rete": (20, 330, 6)}


class Programma:
    def __init__(self, casa, *argomenti):
        # No MYCINEMA_FOTO: it is the program as the user starts it.
        self.p = psutil.Popen([sys.executable, str(ROOT / "MyCinema.py"), *argomenti], cwd=ROOT, env=dict(os.environ, LOCALAPPDATA=str(casa)), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def conto(self):
        with self.p.oneshot():
            c, m = self.p.cpu_times(), self.p.memory_info()
            io = self.p.io_counters()
        return c.user + c.system, getattr(m, "private", m.rss), io.write_bytes, io.read_bytes

    def misura(self, secondi):
        prima, inizio = self.conto(), time.monotonic()
        time.sleep(secondi)
        dopo, passati = self.conto(), time.monotonic() - inizio
        return {"cpu": round(100 * (dopo[0] - prima[0]) / passati, 2), "ram": round(dopo[1] / 1e6), "scritti": round((dopo[2] - prima[2]) / 1e6 * 60 / passati, 2),
                "letti": round((dopo[3] - prima[3]) / 1e6 * 60 / passati, 1), "fili": self.p.num_threads()}

    def indirizzo(self):
        """The page of the window, from the command line of the browser it opened. Only a page of this program: it listens on that port."""
        fine = time.monotonic() + 60
        while time.monotonic() < fine:
            porte = {c.laddr.port for c in self.p.net_connections() if c.status == psutil.CONN_LISTEN}
            for f in psutil.process_iter(["cmdline"]):
                m = re.search(r"http://127\.0\.0\.1:(\d+)/\?[^\s\"]*t=[\w-]+", " ".join(f.info["cmdline"] or []))
                if m and int(m[1]) in porte:
                    return m[0]
            time.sleep(.5)
        raise SystemExit("the window did not open")

    def chiudi(self):
        for f in [*self.p.children(recursive=True), self.p]:
            try:
                f.kill()
            except psutil.NoSuchProcess:
                pass
        self.p.wait(20)


def guarda(base, chiave, secondi):
    """A device that takes the file at the speed of the movie."""
    with urllib.request.urlopen(f"{base}/api/home?t={chiave}", timeout=30) as r:
        film = json.load(r)["film"][0]["id"]
    with urllib.request.urlopen(f"{base}/api/scarica?film={film}&t={chiave}", timeout=30) as r:
        inizio, presi = time.monotonic(), 0
        while time.monotonic() - inizio < secondi:
            presi += len(r.read(1_000_000))
            time.sleep(max(0, presi * 8 / MBIT / 1e6 - (time.monotonic() - inizio)))
    return presi


def main(secondi=60):
    import threading
    casa = Path(tempfile.mkdtemp())
    film = casa / "libreria" / "Film"
    film.mkdir(parents=True)
    (casa / "arrivi").mkdir()
    for n in range(200):
        (film / f"Film numero {n} (20{n % 25:02d}).mkv").write_bytes(b"x")
    with open(film / "Aaa pesante (2020).mkv", "wb") as f:
        for _ in range(MBIT * (secondi + 15) // 8 + 1):
            f.write(os.urandom(1_000_000))
    for n in range(200):
        (film / f"Film numero {n} (20{n % 25:02d}).mkv").unlink() if n >= 60 else None
    dati = casa / "dati" / "MyCinema"
    dati.mkdir(parents=True)
    (dati / "impostazioni.json").write_text(json.dumps({"cartella_media": str(casa / "libreria"), "guida_fatta": True, "raccolta_cartelle": [{"percorso": str(casa / "arrivi"), "modo": "sposta"}]}), encoding="utf-8")
    esiti = {}
    p = Programma(casa / "dati", "--sfondo")
    try:
        time.sleep(FERMO)
        esiti["in sfondo"] = p.misura(secondi)
    finally:
        p.chiudi()
    partito = time.monotonic()
    p = Programma(casa / "dati")
    try:
        base, chiave = p.indirizzo().split("/?")
        while True:   # from the double click to the movies on the screen, new data folder
            with urllib.request.urlopen(f"{base}/api/home?{chiave}", timeout=30) as r:
                if json.load(r).get("pronta"):
                    break
            if time.monotonic() - partito > AVVIO * 2:
                raise SystemExit("the Home never became ready")
            time.sleep(.2)
        pronta = time.monotonic() - partito
        time.sleep(FERMO)
        esiti["finestra aperta"] = p.misura(secondi)
        t = threading.Thread(target=guarda, args=(base, re.search(r"t=([\w-]+)", chiave)[1], secondi + 5), daemon=True)
        t.start()
        esiti["film in rete"] = p.misura(secondi)
    finally:
        p.chiudi()
    print(f"start: Home ready after {pronta:.1f} s", flush=True)
    troppo = [f"start: {pronta:.1f} s > {AVVIO}"] if pronta > AVVIO else []
    for nome, e in esiti.items():
        cpu, ram, scritti = LIMITI[nome]
        print(f"{nome}: CPU {e['cpu']}% of one core, memory {e['ram']} MB, written {e['scritti']} MB/min, read {e['letti']} MB/min, threads {e['fili']}", flush=True)
        troppo += [f"{nome}: {k} {e[k]} > {m}" for k, m in (("cpu", cpu), ("ram", ram), ("scritti", scritti)) if e[k] > m]
    if esiti["film in rete"]["letti"] < MBIT * 60 / 8 * .5:
        troppo.append("the movie was not streamed")
    if troppo:
        raise SystemExit("Over the limits: " + "; ".join(troppo))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 60)
