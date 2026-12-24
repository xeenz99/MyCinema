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

    def test_si_toglie_dopo_la_consegna_e_alla_chiusura(self):
        file, info = self.film()
        pronto = self.s.file(file, info)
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
        t = threading.Thread(target=chiedi)
        t.start()
        for _ in range(100):
            if self.s.stato(file)["stato"] == "preparo":
                break
            time.sleep(.05)
        time.sleep(1)
        self.assertTrue(self.s.annulla(file))
        t.join(10)
        self.assertEqual(esito, ["Annullato"])
        self.assertEqual([x for x in os.listdir(self.dove) if x.startswith(scarico_iphone.NOME)], [])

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
            self.assertEqual(json.loads(chiedi("/api/scarica_annulla", b'{"film":"x"}')[2]), {"ok": True})
            self.assertEqual(json.loads(chiedi("/api/scarica_stato?film=x")[2])["stato"], "nuovo")
            with patch.object(scarico_iphone, "RISERVA", 10 ** 18), self.assertLogs(level="WARNING"):
                codice, _, dati = chiedi("/api/scarica?film=x&apple=1")
            self.assertEqual(codice, 503)
            self.assertIn("spazio", json.loads(dati)["errore"])


if __name__ == "__main__":
    unittest.main()
