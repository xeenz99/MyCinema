"""The real app on an emulated Android phone, talking to the real PC server on a synthetic library.

    python prove/prova_telefono_android.py app.apk [folder for the screenshots]

Uses only adb: the APK under test is the one that gets published. The phone language is English, texts come from the app.
It covers what tests on a computer cannot: system decoder, download manager, media session, process killed, PC absent.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "prove"))
from esplora_app import Applicazione   # noqa: E402

APP = "it.mycinema.app"
TESTI = {s.get("name"): (s.text or "").replace("\\'", "'") for s in
         ET.parse(ROOT / "android/app/src/main/res/values-en/strings.xml").getroot().iter("string")}
DURATA = 240


class Fallita(AssertionError):
    pass


def adb(*comando, testo=True, timeout=60):
    r = subprocess.run(["adb", *comando], capture_output=True, timeout=timeout)
    return r.stdout.decode("utf-8", "replace") if testo else r.stdout


class Telefono:
    def __init__(self, cartella):
        self.cartella = Path(cartella)
        self.cartella.mkdir(parents=True, exist_ok=True)
        self.numero = 0

    def nodi(self):
        for _ in range(4):
            uscita = adb("exec-out", "uiautomator", "dump", "/dev/tty")
            i, j = uscita.find("<?xml"), uscita.rfind("</hierarchy>")
            if i >= 0 and j > i:
                return [n.attrib for n in ET.fromstring(uscita[i:j + 12]).iter("node")]
            time.sleep(.5)
        return []

    def trova(self, *testi, esatto=False):
        """First visible node with one of the texts (as text or as spoken description)."""
        nodi = self.nodi()
        for t in testi:
            for n in nodi:
                for valore in (n.get("text", ""), n.get("content-desc", "")):
                    if valore == t or not esatto and t in valore:
                        return n
        return None

    def attendi(self, *testi, secondi=40, esatto=False):
        fine = time.monotonic() + secondi
        while time.monotonic() < fine:
            n = self.trova(*testi, esatto=esatto)
            if n:
                return n
            time.sleep(.4)
        self.foto("non-trovato")
        visti = [n.get("text") or n.get("content-desc") for n in self.nodi()]
        raise Fallita(f"{testi} not shown; on screen: {[v for v in visti if v][:40]}")

    def tocca(self, *testi, secondi=40, esatto=False, menu=False):
        n = self.attendi(*testi, secondi=secondi, esatto=esatto)
        if menu:   # the bottom menu comes last; the Home has titles with the same words
            n = [x for x in self.nodi() if testi[0] in (x.get("text"), x.get("content-desc"))][-1]
        x1, y1, x2, y2 = map(int, re.findall(r"\d+", n["bounds"]))
        adb("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))

    def campo(self):
        campo = next((n for n in self.nodi() if n.get("class") == "android.widget.EditText"), None)
        if not campo:
            raise Fallita("no text field")
        return campo

    def scrivi(self, testo):
        for _ in range(4):   # keys sent by adb can overtake each other on a slow phone
            campo = self.campo()
            x1, y1, x2, y2 = map(int, re.findall(r"\d+", campo["bounds"]))
            adb("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))
            time.sleep(1)
            if campo.get("text"):
                adb("shell", "input", "keyevent", "KEYCODE_MOVE_END")
                time.sleep(.5)
                adb("shell", "input", "keyevent", *["KEYCODE_DEL"] * (len(campo["text"]) + 2))
                time.sleep(.5)
            adb("shell", "input", "text", testo)
            time.sleep(1)
            if len(self.campo().get("text", "")) == len(testo):
                return
        raise Fallita(f"cannot write {testo}: {self.campo().get('text')!r}")

    def indietro(self):
        adb("shell", "input", "keyevent", "KEYCODE_BACK")

    def foto(self, nome):
        self.numero += 1
        (self.cartella / f"{self.numero:02d}-{nome}.png").write_bytes(adb("exec-out", "screencap", "-p", testo=False))

    def avvia(self):
        adb("shell", "am", "start", "-W", "-n", f"{APP}/.AppActivity")

    def video(self):
        """(playing, seconds) from the system media session, None without a player."""
        m = re.search(r"it\.mycinema\.app.*?state=PlaybackState \{state=(\w+)\((\d)\), position=(\d+)|it\.mycinema\.app.*?state=PlaybackState \{state=(\d+), position=(\d+)",
                      adb("shell", "dumpsys", "media_session"), re.S)
        if not m:
            return None
        return (m[2] or m[4]) == "3", int(m[3] or m[5]) / 1000

    def in_riproduzione(self, almeno=0, secondi=45):
        fine, ultimo = time.monotonic() + secondi, None
        while time.monotonic() < fine:
            ultimo = self.video()
            if ultimo and ultimo[0] and ultimo[1] >= almeno:
                return ultimo[1]
            time.sleep(.5)
        self.foto("video-fermo")
        raise Fallita(f"video not playing: {ultimo}; on screen: {[n.get('text') for n in self.nodi() if n.get('text')][:20]}")


class Prova:
    def __init__(self, apk, cartella):
        self.apk, self.t = apk, Telefono(cartella)
        self.casa = tempfile.mkdtemp()
        self.pc = None

    def accendi(self):
        self.pc = Applicazione("telefono", MYCINEMA_PROVA_CASA=self.casa)

    def spegni(self):
        if self.pc:
            self.pc.chiudi()
            self.pc = None

    def chiedi(self, percorso):
        base, chiave = self.pc.base.split("/?")
        with urllib.request.urlopen(f"{base}{percorso}?{chiave}", timeout=20) as r:
            return json.load(r)

    def punto(self, titolo, almeno, secondi=30):
        """Resume point of a movie on the PC."""
        ident = next(f["id"] for f in self.chiedi("/api/home")["film"] if f["titolo"] == titolo)
        fine, voce = time.monotonic() + secondi, None
        while time.monotonic() < fine:
            voce = next((r for r in self.chiedi("/api/riprese")["riprese"] if r.get("film") == ident), None)
            if voce and voce["pos"] >= almeno:
                return voce["pos"]
            time.sleep(.5)
        raise Fallita(f"PC resume point of {titolo}: {voce}, expected at least {almeno}")

    def video_veri(self):
        comune = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=640x360:r=24:d={DURATA}", "-f", "lavfi", "-i", f"sine=440:d={DURATA}", "-shortest"]
        film = Path(self.casa, "libreria", "Film")
        serie = Path(self.casa, "libreria", "Serie TV", "Dark", "Stagione 01")
        for c in (film, serie):
            c.mkdir(parents=True)
        h264 = ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-g", "48", "-c:a", "aac"]
        subprocess.run([*comune, *h264, str(film / "Thor (2011).mkv")], check=True)
        for n in (4, 5):
            shutil.copy(film / "Thor (2011).mkv", serie / f"Dark - S01E{n:02d}.mkv")
        subprocess.run([*comune, "-t", "20", "-c:v", "ffv1", "-c:a", "flac", str(film / "Iron Man 3 (2013).mkv")], check=True)

    # ---------------------------------------------------------------- the steps
    def accesso(self):
        t = self.t
        adb("shell", "cmd", "wifi", "set-wifi-enabled", "enabled")   # downloads wait for it
        for _ in range(40):
            if "Wifi is connected" in adb("shell", "cmd", "wifi", "status"):
                break
            adb("shell", "cmd", "wifi", "connect-network", "AndroidWifi", "open")
            time.sleep(2)
        else:
            raise Fallita("the emulator has no Wi-Fi: " + adb("shell", "cmd", "wifi", "status")[:300])
        adb("shell", "settings", "put", "secure", "immersive_mode_confirmations", "confirmed")   # the hint covers the first video
        adb("install", "-r", "-g", self.apk, timeout=180)
        t.avvia()
        t.attendi(TESTI["address_title"], secondi=60)
        t.scrivi("10.0.2.2")
        t.tocca(TESTI["connect"], esatto=True)
        t.attendi(TESTI["pin_title"])
        t.scrivi("111111")
        t.tocca(TESTI["enter"], esatto=True)
        t.attendi("PIN sbagliato", "Wrong PIN", "wrong")
        t.scrivi("246810")
        t.tocca(TESTI["enter"], esatto=True)
        t.attendi("MyCinema", secondi=60, esatto=True)
        t.attendi("Dark")
        t.foto("home")

    def da_capo(self, elenco, titolo):
        """Every step starts from a cold application, so one failure does not hide the next ones."""
        adb("shell", "am", "force-stop", APP)
        self.t.avvia()
        self.t.attendi(TESTI["home"], secondi=60, esatto=True)
        self.t.tocca(TESTI[elenco], esatto=True, menu=True)
        self.t.tocca(titolo, esatto=True)

    def film(self):
        t = self.t
        self.da_capo("movies", "Thor")
        t.tocca(TESTI["watch"], esatto=True)
        t.in_riproduzione(36, 70)   # under half a minute it is not a started movie
        t.foto("player")
        t.indietro()
        return self.punto("Thor", 34)

    def ripresa(self, punto):
        t = self.t
        self.da_capo("movies", "Thor")
        t.tocca(TESTI["resume_at"].split(" %")[0])
        dove = t.in_riproduzione(punto - 3)
        if dove > punto + 25:
            raise Fallita(f"resumed at {dove}, left at {punto}")
        adb("shell", "input", "keyevent", "KEYCODE_HOME")   # the video becomes a small window or stops: the app must come back
        time.sleep(2)
        t.foto("fuori-dall-app")
        t.avvia()
        time.sleep(2)

    def serie(self):
        t = self.t
        self.da_capo("series", "Dark")
        t.tocca("S01E04")
        t.in_riproduzione(5)
        t.indietro()
        t.attendi("S01E04")
        t.foto("serie")

    def non_leggibile(self):
        """A file the phone cannot decode, without a converter: a clear message, never a crash or an endless wheel."""
        t = self.t
        self.da_capo("movies", "Iron Man 3")
        t.tocca(TESTI["watch"], TESTI["resume_at"].split(" %")[0])
        t.attendi(TESTI["retry"], secondi=60)
        t.foto("non-leggibile")
        t.indietro()
        t.attendi("Iron Man 3")

    def scarica(self):
        t = self.t
        self.da_capo("movies", "Thor")
        t.tocca(TESTI["download"], esatto=True)
        t.attendi(TESTI["on_phone"], secondi=120, esatto=True)
        t.foto("scaricato")

    def senza_pc(self):
        t = self.t
        prima = self.punto("Thor", 1)
        self.spegni()
        adb("shell", "am", "force-stop", APP)
        t.avvia()
        t.attendi(TESTI["offline_title"], secondi=60)
        t.foto("senza-pc")
        t.tocca(TESTI["downloads"], esatto=True)
        t.tocca("Thor")
        dopo = t.in_riproduzione(prima + 8)
        t.indietro()
        t.attendi("Thor")
        t.foto("scaricati")
        adb("shell", "am", "force-stop", APP)   # what was watched must survive
        self.accendi()
        t.avvia()
        self.punto("Thor", dopo - 11, secondi=60)

    def esegui(self):
        self.video_veri()
        self.accendi()
        adb("logcat", "-b", "crash", "-c")
        punto, fallite = 0, []
        try:
            for nome, passo in (("connection and PIN", self.accesso), ("a movie played by the phone, point on the PC", self.film),
                                ("resume and return to the app", lambda: self.ripresa(punto)), ("an episode", self.serie),
                                ("a file the phone cannot read", self.non_leggibile), ("download", self.scarica),
                                ("PC off, then in sync again", self.senza_pc)):
                inizio = time.monotonic()
                try:
                    punto = passo() or punto
                    print(f"OK  {nome} ({time.monotonic() - inizio:.0f} s)", flush=True)
                except (Fallita, StopIteration) as e:
                    print(f"FALLITA {nome}: {e!r}", flush=True)
                    self.t.foto("fallita")
                    fallite.append(nome)
                    if passo == self.accesso:
                        break
            guasti = adb("logcat", "-b", "crash", "-d")
            if APP in guasti:
                print("FALLITA: the app crashed\n" + guasti[-6000:])
                fallite.append("crash")
            if fallite:
                print(adb("shell", "logcat -d -t 4000 | grep -iE 'mycinema|ExoPlayer|AndroidRuntime|DownloadManager' | tail -80"))
        finally:
            self.spegni()
        return not fallite


if __name__ == "__main__":
    sys.exit(0 if Prova(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "schermate_telefono").esegui() else 1)
