"""Videos kept on the iPhone: the MP4 the PC prepares, resuming, cancelling, cleaning up."""
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from core import controllo_file, scarico_iphone


def tracce(file):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,codec_type,codec_tag_string,channels:stream_tags=language", "-of", "json", file], capture_output=True, text=True, check=True)
    return [(s["codec_type"], s["codec_name"], (s.get("tags") or {}).get("language")) for s in json.loads(r.stdout)["streams"]]


def impronta(file):
    return subprocess.run(["ffmpeg", "-v", "error", "-i", file, "-map", "0:v:0", "-f", "framemd5", "-"], capture_output=True, text=True, check=True).stdout.split("\n", 20)


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class Preparazione(unittest.TestCase):
    def setUp(self):
        self.dove = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dove, True)
        t = patch.object(scarico_iphone, "_luoghi", return_value=[self.dove])
        t.start()
        self.addCleanup(t.stop)
        self.s = scarico_iphone.Scarichi()
        self.addCleanup(self.s.chiudi)

    def film(self, nome="Film.mkv", codec=("-c:v", "libx265", "-x265-params", "log-level=error", "-preset", "ultrafast"), secondi=4):
        srt, file = os.path.join(self.dove, "t.srt"), os.path.join(self.dove, nome)
        with open(srt, "w") as f:
            f.write("1\n00:00:01,000 --> 00:00:02,000\nciao\n")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=320x180:r=24:d={secondi}", "-f", "lavfi", "-i", f"sine=440:d={secondi}", "-f", "lavfi", "-i", f"sine=880:d={secondi}", "-i", srt,
                        "-map", "0:v", "-map", "1:a", "-map", "2:a", "-map", "3:s", *codec, "-c:a:0", "ac3", "-c:a:1", "flac", "-c:s", "srt", "-metadata:s:a:0", "language=eng", "-metadata:s:a:1", "language=ita",
                        "-metadata:s:s:0", "language=eng", file], check=True)
        os.remove(srt)
        return file, controllo_file.leggi(file)

    def test_contenitore_nuovo_immagini_uguali(self):
        file, info = self.film()
        with open(os.path.join(self.dove, "Film.it.srt"), "w", encoding="cp1252") as f:
            f.write("1\n00:00:01,000 --> 00:00:02,000\nperché\n")
        self.assertFalse(scarico_iphone.va_bene(file, info))
        self.assertEqual(self.s.stato(file)["stato"], "nuovo")
        vivo = []
        pronto = self.s.file(file, info, lambda: vivo.append(1))
        self.assertEqual(self.s.stato(file)["stato"], "pronto")
        self.assertEqual(tracce(pronto), [("video", "hevc", "und"), ("audio", "ac3", "eng"), ("audio", "aac", "ita"), ("subtitle", "mov_text", "eng"), ("subtitle", "mov_text", "ita")])
        prima, dopo = impronta(file), impronta(pronto)
        self.assertEqual([r.split(",")[-1] for r in prima[-1].split("\n")], [r.split(",")[-1] for r in dopo[-1].split("\n")])
        nomi = scarico_iphone.tracce(file, info)   # the order the phone relies on
        self.assertEqual([a["lingua"] for a in nomi["audio"]], ["eng", "ita"])
        self.assertEqual([s["lingua"] for s in nomi["sottotitoli"]], ["eng", "it"])
        self.assertEqual(self.s.file(file, info), pronto)   # asked again: nothing to redo
        self.assertTrue(scarico_iphone.va_bene(pronto, controllo_file.leggi(pronto)))

    def test_formato_che_non_legge(self):
        file, info = self.film(codec=("-c:v", "ffv1"))
        self.assertEqual(tracce(self.s.file(file, info))[0][1], "h264")

    def test_adattato_allo_schermo(self):
        """HEVC 10 bit at the size of the phone screen, HDR kept, and only when it is worth the work."""
        file = os.path.join(self.dove, "Grande.mkv")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=2560x1080:r=24:d=2,format=yuv420p10le,setparams=color_primaries=bt2020:color_trc=smpte2084:colorspace=bt2020nc", "-f", "lavfi", "-i", "sine=440:d=2", "-pix_fmt", "yuv420p10le", "-c:v", "libx265", "-preset", "ultrafast",
                        "-x265-params", "log-level=error:qp=4", "-color_primaries", "bt2020", "-color_trc", "smpte2084", "-colorspace", "bt2020nc", "-c:a", "ac3", file], check=True)
        info = controllo_file.leggi(file)
        with patch.object(scarico_iphone, "codificatori", return_value=["libx265"]):
            self.assertIsNone(scarico_iphone.adatta(file, info, 3120))   # 4K without a video card: a day of work
            self.assertIsNone(scarico_iphone.adatta(file, dict(info, video=dict(info["video"], dolby_vision=True, dv_profilo=5)), 1600))
            a = scarico_iphone.adatta(file, info, 1600)
            self.assertEqual(a["larghezza"], 1600)
            self.assertLess(a["byte"], os.path.getsize(file) * .7)
            pronto = self.s.file(file, info, largo=1600)
            self.assertEqual((self.s.stato(file, 1600)["stato"], self.s.stato(file)["stato"]), ("pronto", "nuovo"))
            v = controllo_file.leggi(pronto)["video"]
            self.assertEqual((v["codec"], v["larghezza"], v["profilo"], v["trasferimento"]), ("hevc", 1600, "Main 10", "smpte2084"))
            self.assertAlmostEqual(v["altezza"], 675, delta=1)
            self.assertLess(os.path.getsize(pronto), a["byte"] * 1.6)   # the promised size, on a clip this short
            piccolo, i2 = self.film()
            self.assertIsNone(scarico_iphone.adatta(piccolo, i2, 1600))
            with self.assertRaises(scarico_iphone.ErroreScarico):
                self.s.file(piccolo, i2, largo=1600)
            self.assertTrue(self.s.annulla(file))
            self.assertFalse(os.path.exists(pronto))

    def test_comando_delle_schede_video(self):
        info = {"video": {"codec": "hevc", "larghezza": 3840, "altezza": 1600, "trasferimento": "smpte2084"}, "audio": []}
        a = {"larghezza": 3120, "mbit": 11.6}
        for modo, colori in (("cuda", "scale_cuda=3120:-2:format=p010le"), ("hevc_nvenc", "format=p010le"), ("hevc_qsv", "format=p010le"), ("hevc_amf", "format=p010le"), ("libx265", "format=yuv420p10le")):
            c = scarico_iphone._argomenti("ffmpeg", "f.mkv", info, modo, {}, [], "u.mp4", a)
            self.assertIn(colori, c[c.index("-vf") + 1])
            self.assertIn("color_trc=smpte2084", c[c.index("-vf") + 1])
            self.assertEqual((c[c.index("-profile:v") + 1], c[c.index("-color_trc") + 1], c[c.index("-tag:v") + 1]), ("main10", "smpte2084", "hvc1"))
            self.assertNotIn("copy", c)

    def test_annulla_solo_la_propria_richiesta(self):
        from core import impostazioni
        file, info = self.film()
        token = impostazioni.dispositivo.set("primo")
        try:
            primo = self.s.avvia(file, info)
            impostazioni.dispositivo.set("secondo")
            self.assertIs(self.s.avvia(file, info), primo)
            self.assertTrue(self.s.annulla(file))
            self.assertFalse(primo.annullato)
            self.assertFalse(self.s.annulla(file))
            impostazioni.dispositivo.set("primo")
            self.assertTrue(os.path.isfile(self.s.file(file, info)))
        finally:
            impostazioni.dispositivo.reset(token)

    def test_si_toglie_dopo_la_consegna_e_alla_chiusura(self):
        file, info = self.film()
        pronto = self.s.file(file, info)
        fine = self.s.usa(pronto)
        self.assertFalse(self.s.annulla(file))
        self.assertTrue(os.path.isfile(pronto))
        fine()
        self.s.consegnato(pronto, False)
        with patch.object(scarico_iphone, "DOPO", -1):
            self.assertEqual(self.s.stato(file)["stato"], "pronto")   # half taken: it must be able to resume
            self.s.consegnato(pronto, True)
            self.assertEqual(self.s.stato(file)["stato"], "nuovo")
        for _ in range(50):
            if not os.path.exists(pronto):
                break
            time.sleep(.1)
        self.assertFalse(os.path.exists(pronto))
        altro = self.s.file(file, info)
        self.s.chiudi()
        self.assertFalse(os.path.exists(altro))
        with self.assertRaises(scarico_iphone.ErroreScarico):
            self.s.file(file, info)

    def test_annullato_mentre_si_guarda(self):
        """While someone watches FFmpeg is mostly stopped; a cancelled job ends at once and leaves nothing."""
        file, info = self.film(codec=("-c:v", "ffv1"), secondi=60)
        self.s.occupato = lambda: True
        esito = []

        def chiedi():
            try:
                self.s.file(file, info)
            except scarico_iphone.ErroreScarico as exc:
                esito.append(str(exc))
        # Both requests belong to one device even if earlier tests left a session active.
        from contextvars import copy_context
        from core import impostazioni
        token = impostazioni.dispositivo.set("phone-A")
        self.addCleanup(impostazioni.dispositivo.reset, token)
        t = threading.Thread(target=copy_context().run, args=(chiedi,))
        t.start()
        for _ in range(100):
            if self.s.stato(file)["stato"] == "preparo":
                break
            time.sleep(.05)
        time.sleep(1)
        altro = impostazioni.dispositivo.set("phone-B")
        try:
            self.assertFalse(self.s.annulla(file))
        finally:
            impostazioni.dispositivo.reset(altro)
        self.assertTrue(self.s.annulla(file))
        t.join(10)
        self.assertEqual(esito, ["Annullato"])
        self.assertEqual([x for x in os.listdir(self.dove) if x.startswith(scarico_iphone.NOME)], [])

    def test_percentuale_con_pochi_sottotitoli(self):
        """FFmpeg declares the time of the slowest track: with two lines of subtitles it stood still, then jumped."""
        file, info = self.film(secondi=100)
        righe = ["frame=600", "out_time_us=2000000", "frame=1200", "out_time_us=N/A", "frame=1100", "out_time_us=2000000", "frame=1800"]
        visti, lavoro = [], scarico_iphone.Lavoro(file, info)

        class Processo:
            returncode = 0
            stdout = None

            def poll(self):
                return 0

            def wait(self, _=None):
                return 0

        def uscita():
            for r in righe:
                yield r + "\n"
                visti.append(round(lavoro.frazione, 2))
        p = Processo()
        p.stdout = type("Uscita", (), {"__iter__": lambda s: uscita(), "close": lambda s: None})()
        vero = subprocess.Popen
        with patch.object(scarico_iphone.subprocess, "Popen", side_effect=lambda c, **k: p if c == ["ffmpeg", "prova"] else vero(c, **k)):
            self.assertTrue(self.s._ffmpeg(lavoro, ["ffmpeg", "prova"]))
        self.assertEqual(visti, [.25, .25, .5, .5, .5, .5, .75])

    def test_uno_alla_volta_in_ordine(self):
        """The others wait their turn, in the order they were asked, and the phone knows how many come first."""
        file = [self.film(f"{n}.mkv")[0] for n in range(3)]
        info, via, fatti = controllo_file.leggi(file[0]), threading.Event(), []

        def crea(l):
            fatti.append(os.path.basename(l.percorso))
            via.wait(20)
        with patch.object(self.s, "_crea", side_effect=crea):
            lavori = [self.s.avvia(f, info) for f in file]
            for _ in range(100):
                if fatti:
                    break
                time.sleep(.02)
            self.assertEqual([(self.s.stato(f)["stato"], self.s.stato(f)["prima"]) for f in file], [("preparo", 0), ("coda", 1), ("coda", 2)])
            self.assertTrue(self.s.annulla(file[1]))
            self.assertTrue(lavori[1].finito.wait(5))   # cancelled in the queue: gone at once
            self.assertEqual(self.s.stato(file[2])["prima"], 1)
            via.set()
            self.assertTrue(lavori[2].finito.wait(20))
        self.assertEqual(fatti, ["0.mkv", "2.mkv"])

    def test_prima_questo(self):
        """«Download this first»: ahead of the others of the same phone, never of the one being prepared nor of another phone."""
        from core import impostazioni
        file = [self.film(f"{n}.mkv")[0] for n in range(5)]
        info, via, fatti = controllo_file.leggi(file[0]), threading.Event(), []

        def crea(l):
            fatti.append(os.path.basename(l.percorso)[0])
            via.wait(20)
        token = impostazioni.dispositivo.set("A")
        try:
            with patch.object(self.s, "_crea", side_effect=crea):
                lavori = []
                for n, chi in enumerate("ABAAA"):
                    impostazioni.dispositivo.set(chi)
                    lavori.append(self.s.avvia(file[n], info))
                impostazioni.dispositivo.set("A")
                self.s.avvia(file[4], info, primo=True)
                self.s.avvia(file[0], info, primo=True)   # already working: nothing changes
                self.assertEqual([os.path.basename(l.percorso)[0] for l in self.s.fila], list("01423"))
                self.s.avvia(file[3], info, primo=True)
                self.assertEqual([os.path.basename(l.percorso)[0] for l in self.s.fila], list("01342"))
                via.set()
                self.assertTrue(all(l.finito.wait(20) for l in lavori))
        finally:
            impostazioni.dispositivo.reset(token)
        self.assertEqual("".join(fatti), "01342")

    def test_senza_spazio(self):
        file, info = self.film()
        with patch.object(scarico_iphone, "RISERVA", 10 ** 18), self.assertLogs(level="WARNING"), self.assertRaisesRegex(scarico_iphone.ErroreScarico, "spazio"):
            self.s.file(file, info)
        self.assertEqual(self.s.stato(file)["stato"], "errore")
        self.assertTrue(self.s.file(file, info))   # tried again with room: it works

    def test_dal_server_con_ripresa(self):
        """The same address as Android's, plus apple=1: the phone waits for the file, then resumes like any download."""
        import urllib.error
        import urllib.request
        from types import SimpleNamespace
        from core import ui_web
        file, info = self.film()
        server = ui_web.Server(SimpleNamespace(archivio_media=None, after=lambda _ms, f, *a: f(*a), _chiusura=None, ui=None, guardando=False))
        server.avvia()
        self.addCleanup(server.chiudi)
        rete = urllib.request.build_opener(urllib.request.ProxyHandler({}))

        def chiedi(percorso, corpo=None, **h):
            r = urllib.request.Request(f"http://127.0.0.1:{server.porta}{percorso}{'&' if '?' in percorso else '?'}t={server.chiave}", data=corpo, headers={k.replace("_", "-"): v for k, v in h.items()})
            try:
                r = rete.open(r, timeout=60)
            except urllib.error.HTTPError as e:
                r = e
            with r:
                return r.status, dict(r.headers), r.read()
        with patch.object(server.dati, "percorso", return_value=file), patch.object(server, "_segmenti", return_value=[{"tipo": "sigla", "inizio": 1, "fine": 2}]):
            stato = json.loads(chiedi("/api/scarica_stato?film=x")[2])
            self.assertEqual((stato["stato"], stato["byte"], len(stato["tracce"]["audio"]), len(stato["segmenti"])), ("nuovo", os.path.getsize(file), 2, 1))
            codice, h, dati = chiedi("/api/scarica?film=x&apple=1")
            self.assertEqual((codice, dati[4:8]), (200, b"ftyp"))
            codice, _, resto = chiedi("/api/scarica?film=x&apple=1", Range="bytes=500-", If_Range=h["ETag"])
            self.assertEqual((codice, dati[:500] + resto), (206, dati))
            self.assertNotEqual(chiedi("/api/scarica?film=x")[2], dati)   # Android still gets the original
            self.assertIsNone(json.loads(chiedi("/api/scarica_stato?film=x&largo=1600")[2])["adatto"])   # already small: no choice to offer
            self.assertEqual(chiedi("/api/scarica_stato?film=x&adatto=1600")[0], 409)
            with patch.object(scarico_iphone, "adatta", return_value={"larghezza": 160, "mbit": 1, "byte": 999}), patch.object(scarico_iphone, "codificatori", return_value=["libx265"]):
                stato = json.loads(chiedi("/api/scarica_stato?film=x&adatto=1600")[2])
                self.assertEqual((stato["stato"], stato["byte"]), ("nuovo", 999))
                self.assertEqual(json.loads(chiedi("/api/scarica_prepara", b'{"film":"x","adatto":1600}')[2]), {"ok": True})   # Android asks, then comes back
                for _ in range(200):
                    if json.loads(chiedi("/api/scarica_stato?film=x&adatto=1600")[2])["stato"] == "pronto":
                        break
                    time.sleep(.1)
                self.assertGreater(server.ultimo_telefono, 0)
                self.assertFalse(json.loads(chiedi("/api/scarica_prepara", b'{"film":"x"}')[2])["ok"])
                codice, _, piccolo = chiedi("/api/scarica?film=x&adatto=1600")
                self.assertEqual((codice, piccolo[4:8], piccolo != dati), (200, b"ftyp", True))
            self.assertEqual(json.loads(chiedi("/api/scarica_annulla", b'{"film":"x"}')[2]), {"ok": True})
            self.assertEqual(json.loads(chiedi("/api/scarica_stato?film=x")[2])["stato"], "nuovo")
            self.assertEqual(server.scarichi_iphone().stato(file, 1600)["stato"], "pronto")
            with patch.object(scarico_iphone, "RISERVA", 10 ** 18), self.assertLogs(level="WARNING"):
                codice, _, dati = chiedi("/api/scarica?film=x&apple=1")
            self.assertEqual(codice, 503)
            self.assertIn("spazio", json.loads(dati)["errore"])


if __name__ == "__main__":
    unittest.main()
