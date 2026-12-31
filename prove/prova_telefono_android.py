"""The real app on an emulated Android phone, talking to the real PC server on a synthetic library.

    python prove/prova_telefono_android.py app.apk [folder for the screenshots] [APK of the previous version]

Uses only adb: the APK under test is the one that gets published. The phone language is English, texts come from the app.
It covers what tests on a computer cannot: system decoder, download manager, media session, process killed, PC absent,
update over the previous version, small window, large text.
"""
import json
import os
import re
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
TESTI, ITALIANO = ({s.get("name"): (s.text or "").replace("\\'", "'") for s in ET.parse(ROOT / f"android/app/src/main/res/{c}/strings.xml").getroot().iter("string")}
                  for c in ("values-en", "values"))
DURATA, EPISODIO = 240, 25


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

    def scelto(self, testo):
        """True if the row holding this text is the selected one."""
        lati = lambda n: list(map(int, re.findall(r"\d+", n["bounds"])))   # noqa: E731
        x1, y1, x2, y2 = lati(self.attendi(testo))
        return any("true" in (n.get("selected"), n.get("checked")) and a <= x1 and b <= y1 and c >= x2 and d >= y2 for n in self.nodi() for a, b, c, d in [lati(n)])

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

    def tocca(self, *testi, secondi=40, esatto=False, menu=False, senza_maiuscole=False):
        testi = testi + tuple(x.upper() for x in testi) if senza_maiuscole else testi   # old system dialogs write buttons in capitals
        n = self.attendi(*testi, secondi=secondi, esatto=esatto)
        if menu:   # the bottom menu comes last; the Home has titles with the same words
            n = [x for x in self.nodi() if testi[0] in (x.get("text"), x.get("content-desc"))][-1]
        x1, y1, x2, y2 = map(int, re.findall(r"\d+", n["bounds"]))
        adb("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))

    def campo(self):
        fine = time.monotonic() + 15   # the web version of the update step draws its page a moment after the title
        while time.monotonic() < fine:
            campo = next((n for n in self.nodi() if n.get("class") == "android.widget.EditText"), None)
            if campo:
                return campo
            time.sleep(.5)
        self.foto("senza-campo")
        raise Fallita("no text field")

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
        attivita = adb("shell", "cmd", "package", "resolve-activity", "--brief", "-c", "android.intent.category.LAUNCHER", APP).split()[-1]
        adb("shell", "am", "start", "-W", "-n", attivita)

    def video(self):
        """(playing, seconds) from the system media session, None without a player."""
        m = re.search(r"it\.mycinema\.app.*?state=PlaybackState \{state=(\w+)\((\d)\), position=(\d+)|it\.mycinema\.app.*?state=PlaybackState \{state=(\d+), position=(\d+)",
                      adb("shell", "dumpsys", "media_session"), re.S)
        if not m:
            return None
        return (m[2] or m[4]) == "3", int(m[3] or m[5]) / 1000

    def fermo(self, secondi=15):
        fine = time.monotonic() + secondi
        while time.monotonic() < fine:
            v = self.video()
            if v and not v[0]:
                time.sleep(1)   # the session publishes the last position a moment later
                return self.video()[1]
            time.sleep(.3)
        raise Fallita(f"still playing: {self.video()}")

    def tasto(self, nome):
        adb("shell", "input", "keyevent", nome)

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
    def __init__(self, apk, cartella, precedente=None):
        self.apk, self.precedente, self.t = apk, precedente, Telefono(cartella)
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
        film = Path(self.casa, "libreria", "Film")
        serie = Path(self.casa, "libreria", "Serie TV", "Dark", "Stagione 01")
        for c in (film, serie):
            c.mkdir(parents=True)
        testi = Path(self.casa, "testi.srt")
        testi.write_text("".join(f"{n}\n00:{n // 60:02d}:{n % 60:02d},000 --> 00:{n // 60:02d}:{n % 60:02d},900\nLINE {n}\n\n" for n in range(1, DURATA)))
        h264 = ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-g", "48", "-c:a", "aac"]

        def crea(destinazione, secondi, codec, tracce=()):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=640x360:r=24:d={secondi}", "-f", "lavfi", "-i", f"sine=440:d={secondi}",
                            *tracce, *codec, "-t", str(secondi), str(destinazione)], check=True)
        crea(film / "Thor (2011).mkv", DURATA, [*h264, "-c:s", "srt", "-map", "0:v", "-map", "1:a", "-map", "2:a", "-map", "3:s", "-metadata:s:a:0", "language=eng",
                                                "-metadata:s:a:1", "language=ita", "-metadata:s:s:0", "language=eng"],
             ("-f", "lavfi", "-i", f"sine=880:d={DURATA}", "-i", str(testi)))
        for n in (4, 5):
            crea(serie / f"Dark - S01E{n:02d}.mkv", EPISODIO, h264)
        crea(film / "Iron Man 3 (2013).mkv", 60, ["-c:v", "ffv1", "-c:a", "flac", "-c:s", "srt", "-map", "0:v", "-map", "1:a", "-map", "2:s", "-metadata:s:s:0", "language=eng"], ("-i", str(testi)))

    # ---------------------------------------------------------------- the steps
    @staticmethod
    def telefono_pronto():
        """Old images never finish their own first setup: its moving notification keeps the screen from being read."""
        adb("shell", "settings", "put", "global", "device_provisioned", "1")
        adb("shell", "settings", "put", "secure", "user_setup_complete", "1")
        # Held upright: the virtual sensor sometimes left the pages in landscape after a video, with the rows out of sight.
        adb("shell", "settings", "put", "system", "accelerometer_rotation", "0")
        adb("shell", "settings", "put", "system", "user_rotation", "0")
        presenti = set(re.findall(r"pkg=([\w.]+)", adb("shell", "dumpsys", "notification")))
        for pacchetto in sorted(p for p in presenti if re.search("setup|restore|partnersetup", p)):
            print("    system setup disabled:", pacchetto, adb("shell", "pm", "disable-user", "--user", "0", pacchetto).strip())
        for pacchetto in ("com.google.android.setupwizard", "com.google.android.apps.restore"):
            adb("shell", "pm", "disable-user", "--user", "0", pacchetto)

    def wifi(self):
        """Downloads wait for a Wi-Fi that Android has verified. The Internet check of the emulated one sometimes never
        answers and the download stayed at 0% for ever: here the check is off, so every connected Wi-Fi is a good one."""
        adb("shell", "settings", "put", "global", "captive_portal_mode", "0")
        adb("shell", "svc", "wifi", "disable")   # the setting is read when the network connects
        time.sleep(3)
        adb("shell", "svc", "wifi", "enable")
        for _ in range(40):
            if re.search(r"NetworkAgentInfo[^\n]*WIFI[^\n]*Capabilities:[^\n]*\bVALIDATED\b", adb("shell", "dumpsys", "connectivity")):
                return
            adb("shell", "cmd", "wifi", "connect-network", "AndroidWifi", "open")
            time.sleep(2)
        raise Fallita("the emulator has no Wi-Fi: " + adb("shell", "dumpsys connectivity | grep NetworkAgentInfo")[:600])

    def collega(self, sbagliato=False):   # up to 1.8 the app was called MyCinema
        t = self.t
        t.avvia()
        t.attendi(TESTI["address_title"], "MyCinema address", secondi=60)
        t.scrivi("http://10.0.2.2:47672" if not sbagliato else "10.0.2.2")
        t.tocca(TESTI["connect"], esatto=True, senza_maiuscole=True)
        t.attendi("PIN", secondi=60)
        if sbagliato:
            t.scrivi("111111")
            t.tocca(TESTI["enter"], esatto=True)
            t.attendi("PIN sbagliato")
        t.scrivi("246810")
        t.tasto("KEYCODE_ENTER")
        t.attendi("Dark", secondi=60)

    def aggiornamento(self):
        """Over the published version: same signature, higher number, address and sign-in still there."""
        if not self.precedente:
            print("    no previous version given")
            return
        for apk in (self.precedente, self.apk):
            esito = subprocess.run(["adb", "install", "-r", "-g", apk], capture_output=True, text=True, timeout=180)
            if "Success" not in esito.stdout:
                raise Fallita(f"{apk} not installed: {(esito.stdout + esito.stderr)[-400:]}")
            if apk == self.precedente:
                self.t.avvia()   # the first start of the old web version on a phone just switched on can stay blank
                try:
                    self.t.attendi(TESTI["address_title"], "MyCinema address", secondi=40)
                except Fallita:
                    adb("shell", "am", "force-stop", APP)
                self.collega()
                time.sleep(3)
                self.t.tasto("KEYCODE_HOME")   # leaving the app is when it saves the session
                time.sleep(3)
                adb("shell", "am", "force-stop", APP)
        self.t.avvia()
        self.t.attendi(TESTI["movies"], ITALIANO["movies"], secondi=60, esatto=True)   # the old version took the language of the PC
        self.t.attendi("Dark")
        self.t.foto("aggiornata")

    def accesso(self):
        adb("uninstall", APP)
        adb("install", "-g", self.apk, timeout=180)
        self.collega(sbagliato=True)
        self.t.foto("home")

    def in_verticale(self):
        """Android 14 emulator: after the landscape step the screen can stay turned although the setting says portrait, and the swipes fall outside."""
        for _ in range(10):
            if re.search(r"mCurrentRotation=(ROTATION_)?0\b", adb("shell", "dumpsys window displays | grep mCurrentRotation")):
                return
            adb("shell", "settings", "put", "system", "user_rotation", "1")   # a value that does not change is not read again
            adb("shell", "settings", "put", "system", "user_rotation", "0")
            time.sleep(1)
        print("--- the screen is still turned: " + adb("shell", "dumpsys window displays | grep -i rotation | head -20")[:1500])

    def da_capo(self, elenco, titolo):
        """Every step starts from a cold application, so one failure does not hide the next ones."""
        adb("shell", "cmd", "statusbar", "collapse")
        adb("shell", "am", "force-stop", APP)
        self.in_verticale()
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
        inizio = time.monotonic()   # a loaded emulator needs more than two seconds: the time is written, a window that never comes still fails
        while "pinned" not in adb("shell", "dumpsys", "activity", "activities"):
            if time.monotonic() - inizio > 10:
                t.foto("fuori-dall-app")
                print("--- no small window: " + adb("shell", "dumpsys activity activities | grep -iE 'ResumedActivity|PlayerActivity|windowingMode|autoEnter' | head -40")[:5000])
                raise Fallita("no small window when leaving the app during a video")
            time.sleep(.5)
        print(f"    small window after {time.monotonic() - inizio:.1f} s")
        time.sleep(2)
        t.foto("fuori-dall-app")
        t.avvia()
        time.sleep(2)

    def comandi(self):
        """Pause, jumps, tracks, touch lock, system media controls."""
        t = self.t
        self.da_capo("movies", "Thor")
        t.tocca(TESTI["resume_at"].split(" %")[0])
        t.in_riproduzione(5)
        t.tasto("KEYCODE_MEDIA_PAUSE")
        prima = t.fermo()
        t.tocca(TESTI["forward_n"].replace("%1$d", "10"), esatto=True)
        time.sleep(1.5)
        dopo = t.fermo()
        if not 8 <= dopo - prima <= 12:
            raise Fallita(f"forward 10 s went from {prima} to {dopo}")
        t.tocca(TESTI["audio_subtitles"], esatto=True)
        for voce in ("Italian", "English"):
            t.attendi(voce)
        t.foto("pannello")
        t.tocca("Italian")
        time.sleep(1)
        if not t.scelto("Italian") or t.scelto("English · Mono"):
            raise Fallita("audio not changed")
        # «LINE n» is written at the second n: two seconds later it is seen at n + 2 (the picture carries its own time).
        t.tocca("English", esatto=True)
        t.tocca(TESTI["sub_large"], esatto=True)
        for _ in range(4):
            t.tocca(TESTI["sub_later"], esatto=True)
        t.attendi("+2.0 s")
        t.foto("pannello-sottotitoli")
        t.indietro()
        t.tasto("KEYCODE_MEDIA_PLAY")
        t.in_riproduzione(dopo + 3)
        t.foto("sottotitoli-spostati")
        t.tasto("KEYCODE_MEDIA_PAUSE")
        salvati = [json.loads(f.read_text(encoding="utf-8")) for f in Path(self.casa).rglob("scarti_sottotitoli.json")]
        if not any(2.0 in v.values() for v in salvati):
            raise Fallita(f"the PC did not keep the subtitle shift: {salvati}")
        t.tasto("KEYCODE_MEDIA_PLAY")
        t.in_riproduzione(dopo + 4)
        t.tasto("KEYCODE_MEDIA_PAUSE")   # while it plays the notification redraws all the time and Android 9 never lets it be read
        sessione = adb("shell", "dumpsys", "media_session").split("it.mycinema.app", 1)[-1]
        if any(TESTI[k].replace("%1$d", "10") not in sessione for k in ("back_n", "forward_n")):   # what the shade and the lock screen show from Android 13
            raise Fallita("the system does not know the jumps: " + sessione[:1500])
        azioni = re.search(r"actions=(\d+)", sessione)
        if not azioni or int(azioni[1]) & 16:   # ACTION_SKIP_TO_PREVIOUS: it would start the movie again
            raise Fallita(f"previous is still offered: {azioni and azioni[0]}")
        adb("shell", "cmd", "statusbar", "expand-notifications")
        try:
            t.attendi("Thor")
            t.foto("notifica")
        finally:
            adb("shell", "cmd", "statusbar", "collapse")
        time.sleep(1)
        t.tasto("KEYCODE_MEDIA_PAUSE")
        t.fermo()
        t.tocca(TESTI["lock"], esatto=True)
        n = t.attendi(TESTI["unlock"])
        if t.trova(TESTI["play"], esatto=True):
            raise Fallita("commands still there with the touch locked")
        x1, y1, x2, y2 = map(int, re.findall(r"\d+", n["bounds"]))
        x, y = str((x1 + x2) // 2), str((y1 + y2) // 2)
        adb("shell", "input", "swipe", x, y, x, y, "1200")
        t.attendi(TESTI["play"], esatto=True)
        t.indietro()
        t.attendi("Thor")

    def serie(self):
        """An episode to its end: the next one starts by itself."""
        t = self.t
        self.da_capo("series", "Dark")
        t.tocca("S01E04")
        t.in_riproduzione(5)
        fine = time.monotonic() + EPISODIO + 60
        while "S01E05" not in adb("shell", "dumpsys", "media_session"):
            if time.monotonic() > fine:
                t.foto("prossimo-mancato")
                raise Fallita("the next episode did not start")
            time.sleep(1)
        t.in_riproduzione(3)
        t.indietro()
        t.attendi("4 of 10")   # the finished one is now watched
        t.foto("serie")

    def segna(self):
        t = self.t
        adb("shell", "am", "force-stop", APP)
        t.avvia()
        t.tocca(TESTI["search"], esatto=True, secondi=60)
        t.scrivi("hulk")
        t.tasto("KEYCODE_BACK")   # keyboard away
        t.foto("ricerca")
        t.tocca("incredibile Hulk")
        t.tocca(TESTI["mark_watched"], esatto=True)
        t.tocca(TESTI["undo"], esatto=True)
        t.attendi(TESTI["mark_watched"], esatto=True)
        t.tocca(TESTI["mark_watched"], esatto=True)
        t.attendi(TESTI["watched"], esatto=True)
        time.sleep(14)   # after the time to undo
        self.da_capo("movies", "L'incredibile Hulk")
        t.attendi(TESTI["watched"], esatto=True)

    def schermo(self):
        """Large text and landscape: everything still reachable."""
        t = self.t
        try:
            adb("shell", "settings", "put", "system", "font_scale", "1.5")
            self.da_capo("movies", "Thor")
            t.attendi(TESTI["mark_watched"], esatto=True)
            t.foto("testo-grande")
            adb("shell", "settings", "put", "system", "accelerometer_rotation", "0")
            adb("shell", "settings", "put", "system", "user_rotation", "1")
            time.sleep(3)
            t.attendi("Thor")
            t.foto("orizzontale")
        finally:
            adb("shell", "settings", "put", "system", "user_rotation", "0")
            adb("shell", "settings", "put", "system", "font_scale", "1.0")

    def non_leggibile(self):
        """A file the phone cannot decode: MyCinema prepares it and it plays."""
        t = self.t
        self.da_capo("movies", "Iron Man 3")
        t.tocca(TESTI["watch"], TESTI["resume_at"].split(" %")[0])
        t.in_riproduzione(3, secondi=90)
        t.foto("preparato-da-mycinema")
        t.tasto("KEYCODE_MEDIA_PAUSE")   # in pause the commands stay on the screen
        t.fermo()
        t.tocca(TESTI["audio_subtitles"], esatto=True)
        t.attendi("English")   # read together with the video
        t.indietro()
        t.indietro()
        t.attendi("Iron Man 3")

    def scarica(self):
        t = self.t
        self.da_capo("movies", "Thor")
        t.tocca(TESTI["download"], esatto=True)
        try:
            t.attendi(TESTI["on_phone"], secondi=150, esatto=True)
        except Fallita:
            for che, filtro in (("jobscheduler", "providers.downloads"), ("connectivity", "NetworkAgentInfo|Active default"), ("netpolicy", "Metered|metered|Restrict")):
                print(f"--- {che}\n" + adb("shell", f"dumpsys {che} | grep -E -A12 '{filtro}' | head -60")[:3500])
            print(adb("shell", "content query --uri content://downloads/all_downloads --projection _id:status:numfailed:control:allow_metered:errorMsg")[:800])
            raise
        t.foto("scaricato")
        attivi = adb("shell", "dumpsys activity services it.mycinema.app")
        if "ServizioScarichi" in attivi and "isForeground=true" in attivi:
            time.sleep(4)
            if "ServizioScarichi" in adb("shell", "dumpsys activity services it.mycinema.app"):
                raise Fallita("the download service is still there after the last download")

    def cancellato(self):
        """An episode deleted from «Downloads» is no longer marked as downloaded on the page of its series."""
        t = self.t
        self.da_capo("series", "Dark")
        riga = TESTI["download"] + ", "
        t.attendi("S01E")
        for _ in range(4):
            if t.trova(riga):
                break
            adb("shell", "input", "swipe", "500", "1500", "500", "900", "400")
            time.sleep(1)
        t.tocca(riga)
        t.tocca(TESTI["only_this"].split("%")[0])
        t.attendi(TESTI["on_phone"], TESTI["size_original"] + " · ", secondi=150)
        if t.trova(TESTI["size_original"] + " · "):   # another phone known by the PC: the sheet asks where to download
            t.tocca(TESTI["size_original"] + " · ")
        t.attendi(TESTI["on_phone"], secondi=150, esatto=True)
        t.foto("episodio-scaricato")
        t.tocca(riga)
        for _ in range(4):   # on a short screen the sheet scrolls
            if t.trova(TESTI["go_downloads"], esatto=True):
                break
            adb("shell", "input", "swipe", "500", "1500", "500", "900", "400")
            time.sleep(1)
        t.tocca(TESTI["go_downloads"], esatto=True)
        t.tocca(TESTI["delete_download"].split("%")[0] + "Dark")
        t.attendi("Thor")
        t.indietro()
        t.attendi(riga)
        t.foto("episodio-cancellato")
        if t.trova(TESTI["on_phone"], esatto=True):
            raise Fallita("a deleted episode is still marked as downloaded")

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
        dopo = self.punto("Thor", dopo - 11, secondi=60)
        # The PC goes away and comes back while the app is open: nobody restarts it, the point must arrive anyway.
        t.attendi(TESTI["home"], secondi=60, esatto=True)
        self.spegni()
        t.tocca(TESTI["more"], esatto=True, menu=True)
        t.tocca(TESTI["downloads"], esatto=True)
        t.tocca("Thor")
        ora = t.in_riproduzione(dopo + 8)
        t.indietro()
        t.attendi("Thor")
        self.accendi()
        self.punto("Thor", ora - 11, secondi=75)

    def esegui(self):
        self.video_veri()
        self.accendi()
        adb("logcat", "-b", "crash", "-c")
        punto, fallite = 0, []
        adb("shell", "settings", "put", "secure", "immersive_mode_confirmations", "confirmed")   # the hint covers the first video
        try:
            self.telefono_pronto()
            self.wifi()
            for nome, passo in (("update over the previous version", self.aggiornamento), ("connection and PIN", self.accesso), ("a movie played by the phone, point on the PC", self.film),
                                ("resume and return to the app", lambda: self.ripresa(punto)), ("player commands", self.comandi), ("an episode and the next one", self.serie),
                                ("search, watched and undo", self.segna), ("large text and landscape", self.schermo),
                                ("a file the phone cannot read", self.non_leggibile), ("download", self.scarica), ("a deleted download", self.cancellato),
                                ("PC off, then in sync again", self.senza_pc)):
                inizio = time.monotonic()
                try:
                    punto = passo() or punto
                    print(f"OK  {nome} ({time.monotonic() - inizio:.0f} s)", flush=True)
                except (Fallita, StopIteration, subprocess.TimeoutExpired) as e:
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
    sys.exit(0 if Prova(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "schermate_telefono", *sys.argv[3:4]).esegui() else 1)
