"""The video engine of MyCinema on real files made here: exact pieces, jumps, black bars hidden without encoding, subtitles."""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import controllo_file, conversione  # noqa: E402

TV = {"video": ["h264", "hevc"], "audio": ["aac", "ac3", "eac3"], "hdr": True}


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg missing")
class SottotitoliConCalma(unittest.TestCase):
    """Foreign scenes subtitles went away before they could be read."""
    def test_un_po_di_piu_ma_mai_sopra_il_prossimo(self):
        battute = [(1.0, 2.0, "Fermo!"), (2.5, 3.0, "Chi sei?"), (10.0, 11.0, "a" * 45), (30.0, 31.0, "Ultima")]
        for extra, attesi in ((1, [2.45, 4.0, 13.0, 31.0]), (0, [2.0, 3.0, 11.0, 31.0]), (2, [2.45, 5.0, 13.0, 31.0])):
            with patch("core.impostazioni.carica", lambda extra=extra: {"sottotitoli_extra": extra}):
                self.assertEqual([round(a, 2) for _, a, _ in conversione.Conversione._con_calma(battute)], attesi)


class Motore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = Path(tempfile.mkdtemp())
        testi = cls.dir / "t.srt"
        testi.write_text("1\n00:00:03,000 --> 00:00:05,000\nUno\n\n2\n00:00:41,000 --> 00:00:43,000\n<i>Due</i>\n\n", encoding="utf-8")
        cls.film = str(cls.dir / "film.mkv")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x268:r=24000/1001:d=60,pad=640:360:0:46:black", "-f", "lavfi", "-i", "sine=440:d=60",
                        "-f", "lavfi", "-i", "sine=880:d=60", "-i", str(testi), "-map", "0", "-map", "1", "-map", "2", "-map", "3", "-c:v", "libx264", "-preset", "ultrafast",
                        "-g", "50", "-pix_fmt", "yuv420p", "-c:a", "aac", "-c:s", "srt", "-metadata:s:a:0", "language=eng", "-metadata:s:a:1", "language=ita", cls.film], check=True)
        with patch.object(controllo_file, "_strumento", shutil.which):
            cls.info = controllo_file.leggi(cls.film)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def setUp(self):
        p = patch.object(controllo_file, "_strumento", shutil.which)
        p.start()
        self.addCleanup(p.stop)

    def apri(self, info=None, dispositivo=TV, **altro):
        v = conversione.Conversione(self.film, info or self.info, dispositivo, **altro)
        self.addCleanup(v.chiudi)
        return v

    def tempi(self, file, quale="v"):
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", quale, "-show_entries", "packet=pts_time,flags", "-of", "csv=p=0", file], capture_output=True, text=True, check=True)
        voci = sorted((float(x.split(",")[0]), x.split(",")[1][0]) for x in r.stdout.split())
        return voci[0][0] - conversione.SCARTO, voci[-1][0] - conversione.SCARTO, voci[0][1]

    def pezzi_giusti(self, v, numeri):
        for n in numeri:
            f = v.pezzo(n)
            da, a, primo = self.tempi(f)
            self.assertEqual(primo, "K")
            self.assertAlmostEqual(da, v.tagli[n], delta=.09)   # encoding, newer FFmpeg may cut one frame later
            self.assertLess(a, v.tagli[n + 1] + .05)
            self.assertGreater(a, v.tagli[n + 1] - .1)
            self.assertAlmostEqual(self.tempi(f, "a")[0], v.tagli[n], delta=.2)

    def test_indice_come_ffprobe(self):
        r = subprocess.run(["ffprobe", "-v", "error", "-skip_frame", "nokey", "-select_streams", "v", "-show_entries", "frame=pts_time", "-of", "csv=p=0", self.film], capture_output=True, text=True, check=True)
        self.assertEqual(conversione.fotogrammi_chiave(self.film), [float(x.strip(",")) for x in r.stdout.split()])
        rovinato = self.dir / "rovinato.mkv"
        rovinato.write_bytes(Path(self.film).read_bytes()[:3000])
        self.assertIsNone(conversione.fotogrammi_chiave(str(rovinato)))
        self.assertIsNone(conversione.fotogrammi_chiave(str(self.dir / "t.srt")))

    def test_copia_con_salti(self):
        v = self.apri()
        self.assertEqual((v.modalita, v.piano["audio"]["lingua"]), ("copia", "ita"))
        self.pezzi_giusti(v, (6, 7, 1, 2, v.pezzi - 2))

    def test_un_pezzo_a_meta_non_si_consegna(self):
        """Pieces 8 and 9 were left by an earlier jump: 7 is ready only when this round has passed it."""
        v = self.apri()
        v.pezzo(8)
        v.pezzo(9)
        v.pezzo(2)
        self.pezzi_giusti(v, range(3, 10))

    def test_quanto_e_avanti_il_pc(self):
        """Owner's iPhone, 29 Dec: three stops on Loki and nothing in the log about who was late."""
        v = self.apri()
        self.assertIn(", 0 pronti", v.scorta())
        v.pezzo(2)
        for _ in range(200):
            if "chiesto il pezzo 2 di" in v.scorta() and ", 0 pronti" not in v.scorta():
                break
            time.sleep(.05)
        self.assertRegex(v.scorta(), rf"chiesto il pezzo 2 di {v.pezzi}, [1-9]\d* pronti da lì, FFmpeg (al lavoro|in attesa|fermo)")

    def test_disco_quasi_pieno(self):
        """With little room the PC keeps only the next pieces; the video goes on to the end, and with no room at all the reason is said."""
        with patch.object(conversione.shutil, "disk_usage", return_value=type("D", (), {"free": 1_000_000_000})()):
            v = self.apri()
            for n in range(v.pezzi):
                self.assertTrue(os.path.getsize(v.pezzo(n)) > 0)
                if n == 6:
                    self.assertFalse(os.path.exists(v._file(0)))
        v = self.apri()
        v.pezzo(0)
        v.registro = tempfile.TemporaryFile()
        v.registro.write(b"av_interleaved_write_frame(): No space left on device")
        prima = list(v.modi)
        with self.assertRaisesRegex(conversione.ErroreConversione, "pieno"), self.assertLogs(level="WARNING"):
            v._fallito()
        self.assertEqual(v.modi, prima)

    def test_due_salti_di_fila(self):
        """The player leaves the first jump pending: the two requests used to steal FFmpeg from each other until both timed out."""
        v = self.apri()
        v.pezzo(0)
        vecchio = conversione.PezzoInArrivo(v, v.pezzi - 2)
        time.sleep(.03)
        inizio = time.monotonic()
        v.pezzo(v.pezzi // 2)
        self.assertLess(time.monotonic() - inizio, 8)
        self.assertTrue(vecchio.pronto.wait(15))   # nobody is left behind
        self.assertIsNone(vecchio.errore)
        vecchio.close()
        with self.assertRaises(conversione.ErroreConversione):   # whoever hung up asks for nothing more
            v.pezzo(1, vecchio.lasciato)

    def test_iphone_il_primo_pezzo_arriva_con_i_prossimi(self):
        """AVPlayer drops the whole video when a piece after the first takes longer than it lasts (reproduced in Apple's simulator:
        CoreMedia -12880 and -15628). The first one, at the start and after a jump, waits for a small reserve."""
        v = self.apri(dispositivo=dict(TV, apple=True))
        self.assertFalse(v.mp4)
        pronti, chiusi = {4}, threading.Event()
        with patch.object(v, "_pezzo", side_effect=lambda n, _l=None: f"p{n}"), patch.object(v, "_finito", side_effect=lambda n: n in pronti), \
                patch.object(v, "processo", unittest.mock.Mock(poll=lambda: None)), patch.object(v, "ultimo", v.pezzi - 1), patch.object(v, "_ferma"):
            def dopo(secondi, *n):
                t = threading.Timer(secondi, lambda: pronti.update(n))
                t.start()
                self.addCleanup(t.cancel)

            def quanto(n):
                inizio = time.monotonic()
                self.assertEqual(v.pezzo(n, chiusi), f"p{n}")
                return time.monotonic() - inizio
            dopo(.4, 5)
            dopo(.8, 6)
            self.assertGreater(quanto(4), .7)
            self.assertLess(quanto(5), .2)            # the following ones never wait
            with patch.object(conversione, "RISERVA", .5):
                self.assertTrue(.4 < quanto(9) < 1)   # after a jump, but not for ever
            self.assertLess(quanto(v.pezzi - 1), .2)  # nothing after the last one
            v.dato = None
            threading.Timer(.3, chiusi.set).start()
            self.assertLess(quanto(9), 1)             # whoever left does not keep it waiting
        altro = self.apri()
        with patch.object(altro, "_riserva", side_effect=AssertionError("only for the iPhone")):
            altro.pezzo(0, threading.Event())

    def test_iphone_la_rete_si_misura(self):
        """The speed of the network was never known for pieces sent while being prepared: a heavy video kept starting whole."""
        v = self.apri(dispositivo=dict(TV, apple=True))
        p = conversione.PezzoInArrivo(v, 0)
        self.assertEqual(p.velocita(), (0, 0))
        dati = b""
        while blocco := p.read(65536):
            dati += blocco
        time.sleep(.3)
        byte, secondi = p.velocita()
        p.close()
        self.assertEqual(byte, len(dati) - dati.count(p.riempitivo) * 188)
        self.assertGreater(secondi, .25)   # the clock of Windows moves in steps of 16 ms

    def test_pezzo_vecchio_che_non_si_cancella(self):
        """An antivirus may hold a file of the round before a jump back: it must never pass for the new one."""
        v = self.apri(taglio="bande")
        v.pezzo(3)
        with patch("os.remove", side_effect=PermissionError):
            v.pezzo(1)
            for n in (3, 1, 0, 5):
                self.assertEqual(Path(v.pezzo(n)).parent.name, f"g{v.giro}")
        self.pezzi_giusti(v, (0, 4, 2))

    def test_ricodifica_con_salti(self):
        info = dict(self.info, video=dict(self.info["video"], codec="vc1"))
        with patch.object(conversione, "capacita", lambda _f: {"codificatori": ["libx264"], "filtri": set()}):
            v = self.apri(info)
            self.pezzi_giusti(v, (6, 7, 1, v.pezzi - 2))

    def test_un_modo_che_non_parte_lascia_il_posto(self):
        info = dict(self.info, video=dict(self.info["video"], codec="vc1"))
        with patch.object(conversione, "capacita", lambda _f: {"codificatori": ["h264_nvenc", "libx264"], "filtri": set()}):
            v = self.apri(info)
            self.pezzi_giusti(v, (2,))
            self.assertEqual(v.modalita, "libx264")

    def test_elenco_intero_da_subito(self):
        v = self.apri()
        righe = v.elenco(lambda n: f"p{n}").splitlines()
        self.assertAlmostEqual(sum(float(x[8:-1]) for x in righe if x.startswith("#EXTINF")), 60, delta=.2)
        self.assertEqual([x for x in righe if x.startswith("p")], [f"p{n}" for n in range(v.pezzi)])
        self.assertEqual(righe[-1], "#EXT-X-ENDLIST")

    def test_bande_tolte_senza_ricodificare(self):
        self.assertEqual(conversione.bande(self.film, self.info), (0, 46, 0, 46))
        for taglio, misure in (("bande", (640, 268)), ("riempi", (480, 268))):
            v = self.apri(taglio=taglio)
            self.assertEqual((v.modalita, v.misure), ("copia", misure))
            r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height", "-of", "csv=p=0", v.pezzo(3)], capture_output=True, text=True, check=True)
            self.assertEqual(r.stdout.split()[0].strip(","), "%d,%d" % misure)

    def test_nessun_taglio_se_il_film_cambia_formato(self):
        def finto(c, **_k):
            quando = float(c[c.index("-ss") + 1])
            return subprocess.CompletedProcess(c, 0, "", "crop=640:360:0:0" if quando > 50 else "crop=640:268:0:46")
        with patch.object(conversione.subprocess, "run", finto), patch.dict(conversione._bande, clear=True):
            self.assertEqual(conversione.bande(self.film, self.info), (0, 0, 0, 0))
        buio = lambda c, **_k: subprocess.CompletedProcess(c, 0, "", "crop=-640:-350:320:180")   # noqa: E731
        with patch.object(conversione.subprocess, "run", buio), patch.dict(conversione._bande, clear=True):
            self.assertEqual(conversione.bande(self.film, self.info), (0, 0, 0, 0))

    def test_sottotitoli_insieme_al_video(self):
        v = self.apri()
        for n in (v.pezzi - 1, *range(v.pezzi)):
            v.pezzo(n)
        fine = time.monotonic() + 5
        while "Due" not in (testo := v.sottotitoli(v.piano["sottotitoli"][0])) and time.monotonic() < fine:
            time.sleep(.1)
        self.assertEqual(testo.count("-->"), 2)
        self.assertLess(testo.index("Uno"), testo.index("Due"))

    def test_sottotitoli_dentro_al_flusso(self):
        v = self.apri()
        indice = v.piano["sottotitoli"][0]
        elenco = v.elenco_completo(lambda r: r or "video.m3u8")
        self.assertIn(f'URI="t{indice}"', elenco)
        self.assertTrue(elenco.rstrip().endswith("video.m3u8"))
        n = next(i for i, t in enumerate(v.tagli) if t > 41) - 1
        v.pezzo(n)
        testo = v.testo_del_pezzo(indice, n)
        self.assertIn("<i>Due</i>", testo)
        self.assertNotIn("Uno", testo)
        self.assertIn(f"MPEGTS:{int(conversione.SCARTO * 90000)}", testo)
        # The text of a far piece waits for the video, it never moves FFmpeg there.
        with patch.object(conversione, "ATTESA", .3):
            primo = v.primo
            self.assertNotIn("-->", v.testo_del_pezzo(indice, 0))
            self.assertEqual(v.primo, primo)

    def test_sottotitoli_fuori_tempo(self):
        """Moved by half seconds and remembered for that file. The PC moves only those the iPhone draws by itself."""
        from core import scarto_sottotitoli
        with patch("core.android.cartella_dati", return_value=str(self.dir)):
            self.assertEqual([scarto_sottotitoli.imposta(self.film, v) for v in (1.4, -99, 0.1)], [1.5, -30, 0])
            scarto_sottotitoli.imposta(self.film, 3)
            self.assertEqual((scarto_sottotitoli.di(self.film), scarto_sottotitoli.di(self.film + "x")), (3, 0))
            info = controllo_file.leggi(self.film)
            for chi, attesi in ((dict(TV, apple=True), ("00:00:06.000", "00:00:44.000")), (TV, ("00:00:03.000", "00:00:41.000"))):
                lavoro = conversione.Conversione(self.film, info, chi)
                try:
                    for n in range(lavoro.pezzi):
                        lavoro.pezzo(n)
                    indice = lavoro.piano["sottotitoli"][0]
                    pezzi = [lavoro.testo_del_pezzo(indice, n) for n in range(lavoro.pezzi)]
                    for t in attesi:
                        dove = [n for n, x in enumerate(pezzi) if t + " -->" in x]
                        self.assertTrue(dove, (t, pezzi))
                        s = float(t[6:]) + 60 * int(t[3:5])
                        self.assertTrue(any(lavoro.tagli[n] <= s < lavoro.tagli[n + 1] for n in dove))
                finally:
                    lavoro.chiudi()
            scarto_sottotitoli.imposta(self.film, -2)
            lavoro = conversione.Conversione(self.film, info, dict(TV, apple=True))
            try:
                for n in range(lavoro.pezzi):
                    lavoro.pezzo(n)
                self.assertIn("00:00:01.000 --> ", lavoro.testo_del_pezzo(lavoro.piano["sottotitoli"][0], 0))
            finally:
                lavoro.chiudi()
            scarto_sottotitoli.imposta(self.film, 0)

    def test_la_scheda_video_si_prova_una_volta_sola(self):
        """Who presses Watch while the card is being tried at start waits for that trial and does not begin another."""
        prove = []
        with patch.dict(conversione._capacita, clear=True), patch.object(conversione, "_prova", side_effect=lambda *a: prove.append(a) or time.sleep(.05) or True):
            giri = [threading.Thread(target=conversione.capacita, args=("ffmpeg",)) for _ in range(4)]
            for g in giri:
                g.start()
            for g in giri:
                g.join()
            self.assertEqual(len(prove), 4)   # one for each encoder

    def test_sottotitoli_di_immagini_disegnati(self):
        """A Blu-ray subtitle made of pixels (a white bar from 10 to 20 s) is drawn on the video, also after a jump."""
        import struct
        def parte(t, tipo, dati):
            return b"PG" + struct.pack(">IIBH", int(t * 90000), 0, tipo, len(dati)) + dati
        def scena(t, n, oggetti):
            return parte(t, 0x16, struct.pack(">HHBHBBBB", 640, 360, 0x10, n, 0x80, 0, 0, len(oggetti)) + b"".join(oggetti))
        riga = bytes([0, 0x80 | 0x40 | (400 >> 8), 400 & 255, 1, 0, 0])
        dati = riga * 40
        sup = self.dir / "s.sup"
        sup.write_bytes(scena(10, 0, [struct.pack(">HBBHH", 0, 0, 0, 120, 300)]) + parte(10, 0x17, struct.pack(">BBHHHH", 1, 0, 120, 300, 400, 40))
                        + parte(10, 0x14, bytes([0, 0, 1, 235, 128, 128, 255])) + parte(10, 0x15, struct.pack(">HBB", 0, 0, 0xC0) + (len(dati) + 4).to_bytes(3, "big") + struct.pack(">HH", 400, 40) + dati)
                        + parte(10, 0x80, b"") + scena(20, 1, []) + parte(20, 0x17, struct.pack(">BBHHHH", 1, 0, 120, 300, 400, 40)) + parte(20, 0x80, b""))
        film = str(self.dir / "bluray.mkv")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-copyts", "-f", "lavfi", "-i", "color=black:s=640x360:r=24:d=40", "-i", str(sup), "-map", "0", "-map", "1", "-c:v", "libx264", "-preset", "ultrafast", "-c:s", "copy", film], check=True)
        info = controllo_file.leggi(film)
        indice = info["sottotitoli"][0]["indice"]
        for partenza in (0, 2):
            c = conversione.Conversione(film, info, TV, incidi=indice)
            self.addCleanup(c.chiudi)
            self.assertFalse(c.piano["copia_video"])
            luce = {}
            for n in (partenza, 3, 6):
                r = subprocess.run(["ffmpeg", "-v", "error", "-i", c.pezzo(n), "-vf", "crop=400:40:120:300,scale=1:1,format=gray", "-f", "rawvideo", "-"], capture_output=True, check=True)
                luce[n] = r.stdout[len(r.stdout) // 2]
            self.assertGreater(luce[3], 200, luce)
            self.assertLess(max(luce[partenza] if partenza == 0 else 0, luce[6]), 40, luce)
        with self.assertRaises(conversione.ErroreConversione):
            conversione.Conversione(film, info, TV, incidi=0)

    def test_voci_piu_chiare(self):
        """7.1 with a quiet voice in the centre and a loud blast around: the voice comes nearer to the blast, the video is copied."""
        film = str(self.dir / "surround.mkv")
        esp = "|".join(".05*sin(2*PI*1000*t)" if n == 2 else ".8*sin(2*PI*150*t)*between(t,8.5,16)" for n in range(8))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=24:d=24", "-f", "lavfi", "-i", f"aevalsrc='{esp}':c=7.1:s=48000:d=24", "-c:v", "libx264", "-preset", "ultrafast", "-g", "24",
                        "-pix_fmt", "yuv420p", "-c:a", "flac", film], check=True)
        info = controllo_file.leggi(film)

        def livelli(voci):
            c = conversione.Conversione(film, info, TV, voci=voci)
            self.addCleanup(c.chiudi)
            self.assertTrue(c.piano["copia_video"])
            fuori = []
            for n in (1, 3):   # voice alone, then with the blast
                r = subprocess.run(["ffmpeg", "-v", "info", "-i", c.pezzo(n), "-vn", "-ac", "2", "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True, check=True).stderr
                fuori.append(float(r.split("mean_volume:")[1].split()[0]))
            return fuori
        voce, scoppio = livelli(True)
        prima, scoppio_prima = livelli(False)
        self.assertLess(scoppio - voce, scoppio_prima - prima - 8)
        self.assertGreater(voce, prima + 6)

    def test_chiuso_non_lascia_niente(self):
        v = self.apri()
        v.pezzo(0)
        v.chiudi()
        self.assertFalse(os.path.exists(v.cartella))
        self.assertRaises(conversione.ErroreConversione, v.pezzo, 1)

    def test_fermo_quando_e_avanti(self):
        with patch.object(conversione, "AVANTI", 3), patch.object(conversione, "capacita", lambda _f: {"codificatori": ["libx264"], "filtri": set()}):
            v = self.apri(dict(self.info, video=dict(self.info["video"], codec="vc1")))
            fine = time.monotonic() + 20
            while not v.fermo and v._arrivato() < v.pezzi - 1 and time.monotonic() < fine:
                v.pezzo(0)
                time.sleep(.02)
            if v.fermo:   # a very fast PC may finish first
                self.assertFalse(v.in_lavoro())
                self.pezzi_giusti(v, range(v.pezzi - 1))


if __name__ == "__main__":
    unittest.main()
