"""What the PC prepares for the iPhone app, and the shape of its project."""
import json
import os
import plistlib
import re
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from core import controllo_file, conversione, diretto, ui_web
from core.player import leggi_dispositivo

ROOT = Path(__file__).resolve().parents[1]
DATI = (ROOT / "ios/MyCinema/Dati.swift").read_text(encoding="utf-8")
DICHIARA = re.search(r'dispositivo = "([^"]+)"', DATI)[1]


def info(codec, audio="ac3"):
    return {"durata": 10, "video": {"codec": codec, "larghezza": 1920, "altezza": 1080}, "audio": [{"indice": 1, "codec": audio, "canali": 6, "lingua": "ita"}], "sottotitoli": []}


class PerIPhone(unittest.TestCase):
    def test_dichiarazione(self):
        d = leggi_dispositivo(DICHIARA)
        self.assertTrue(d["apple"])
        self.assertNotIn("apple", leggi_dispositivo("h264,aac"))

    def test_copia_solo_cio_che_apple_legge_nei_pezzi(self):
        d = leggi_dispositivo(DICHIARA)
        self.assertTrue(conversione.piano(info("h264"), d)["copia_video"])
        self.assertTrue(conversione.piano(info("h264"), d)["copia_audio"])
        self.assertTrue(conversione.piano(info("hevc"), d)["mp4"])   # HEVC opens on Apple devices only in MP4 pieces
        self.assertFalse(conversione.piano(info("h264"), d)["mp4"])
        self.assertFalse(conversione.piano(info("hevc"), leggi_dispositivo("h264,hevc,aac"))["mp4"])
        self.assertTrue(conversione.piano(info("hevc"), leggi_dispositivo("h264,hevc,aac"))["copia_video"])   # others unchanged

    def test_formato_compatibile_esplicito(self):
        codice = re.search(r'if compatibile \{ return "([^"]+)" \}', DATI)[1]
        d = leggi_dispositivo(codice)
        self.assertTrue(d["apple"])
        self.assertFalse(d["hdr"])
        self.assertFalse(conversione.piano(info("hevc"), d)["copia_video"])
        self.assertFalse(conversione.piano(info("hevc"), d)["mp4"])
        self.assertTrue(conversione.piano(info("h264", "aac"), d)["copia_video"])
        self.assertFalse(conversione.piano(info("h264", "ac3"), d)["copia_audio"])
        self.assertTrue(conversione.piano(info("hevc"), leggi_dispositivo(DICHIARA))["mp4"])

    def test_diagnostica_e_riprova_senza_cambiare_preferenze(self):
        pc = (ROOT / "ios/MyCinema/Pc.swift").read_text(encoding="utf-8")
        player = (ROOT / "ios/MyCinema/Player.swift").read_text(encoding="utf-8")
        self.assertIn('if percorso == "/api/riproduci"', pc)
        self.assertIn('== .timedOut', pc)
        self.assertIn('Video preparation is taking too long.', pc)
        self.assertIn('Regole.formatoVideo(hdr: hdr, compatibile: compatibile)', pc)
        self.assertIn('guard puoProvareCompatibile else { return }', player)
        self.assertIn('qualita != "originale"', player)
        self.assertIn('converti: convertito || traccia != nil || compatibile', player)
        self.assertIn('compatibile = false; pos = 0', player)
        self.assertIn('puntoApertura ?? (pos > 0 ? pos : nil)', player)

    def test_file_diretto_solo_in_un_contenitore_apple(self):
        d = leggi_dispositivo(DICHIARA)
        finto = type("D", (), {"percorso": lambda s, c: s.p, "_voce_ripresa": lambda s, c: None, "copertina": lambda s, *a: ""})()
        with patch.object(ui_web.os.path, "isfile", return_value=True), patch.object(diretto, "tracce", return_value=info("hevc")), patch("core.peso.scorta", return_value=0):
            for nome, atteso in (("a.mkv", False), ("a.MP4", True), ("a.mov", True)):
                finto.p = nome
                self.assertEqual(bool(ui_web.Dati.riproduci(finto, {"film": "x"}, d)), atteso, nome)


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class HevcIntatto(unittest.TestCase):

    def test_l_audio_non_ha_buchi_fra_un_pezzo_e_l_altro(self):
        """Audio of every kind, copied or converted, also where one FFmpeg run follows another."""
        with tempfile.TemporaryDirectory() as dove:
            file = os.path.join(dove, "a.mkv")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=24:d=24", "-f", "lavfi", "-i", "sine=440:r=48000:d=24", "-map", "0:v", "-map", "1:a", "-map", "1:a", "-map", "1:a",
                            "-c:v", "libx265", "-preset", "ultrafast", "-x265-params", "keyint=48:log-level=none", "-c:a:0", "eac3", "-c:a:1", "aac", "-c:a:2", "dca", "-strict", "-2", file], check=True)
            info = controllo_file.leggi(file)
            for voce in info["audio"]:
                with self.subTest(voce["codec"]), patch.object(conversione, "GIRO", 3):
                    lavoro = conversione.Conversione(file, info, leggi_dispositivo(DICHIARA), audio=voce["indice"])
                    try:
                        self.assertTrue(lavoro.mp4)
                        prima = None
                        for n in range(lavoro.pezzi):
                            unito = lavoro.pezzo_mp4(n)   # AAC once failed here
                            self.assertEqual(unito.count(b"moof"), 1, "one block for each piece")
                            r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "packet=pts,duration", "-of", "json", lavoro.pezzo(n)], capture_output=True, text=True, check=True)
                            p = [(int(x["pts"]), int(x.get("duration") or 1920)) for x in json.loads(r.stdout)["packets"]]
                            if prima is not None and p:
                                self.assertLess(abs(p[0][0] - prima), 90 * 22, f"piece {n}")   # at most one frame
                            prima = p[-1][0] + p[-1][1] if p else prima
                    finally:
                        lavoro.chiudi()

    def test_pezzi_convertiti_senza_pacchetti_mancanti(self):
        """Owner, 31 Dec: small gaps in the sound at every piece. The packets of each piece were numbered from zero again: to a
        player some were missing. Now they go on from one piece to the next, and each piece can still be opened alone."""
        with tempfile.TemporaryDirectory() as dove:
            file = os.path.join(dove, "a.mkv")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=24000/1001:d=20", "-f", "lavfi", "-i", "sine=440:r=48000:d=20", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "eac3", "-ac", "6", file], check=True)
            for incidi, banda in ((None, 4), (None, None)):   # converted, and copied as it is
                lavoro = conversione.Conversione(file, controllo_file.leggi(file), leggi_dispositivo(DICHIARA), banda=banda)
                try:
                    self.assertFalse(lavoro.mp4)
                    self.assertEqual(lavoro.piano["copia_video"], banda is None)
                    lavoro.modi = [m for m in lavoro.modi if m in ("copia", "libx264")]
                    ultimi, mancanti = {}, []
                    for n in range(lavoro.pezzi):
                        with open(lavoro.pezzo(n), "rb") as f:
                            dati = f.read()
                        self.assertEqual(len(dati) % 188, 0)
                        for i in range(0, len(dati), 188):
                            pid, conta = (dati[i + 1] & 31) << 8 | dati[i + 2], dati[i + 3] & 15
                            if dati[i + 3] & 16:
                                if pid in ultimi and conta != (ultimi[pid] + 1) % 16:
                                    mancanti.append((n, pid))
                                ultimi[pid] = conta
                        solo = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", lavoro.pezzo(n)], capture_output=True, text=True)
                        self.assertEqual((sorted(set(x.strip(",") for x in solo.stdout.split())), solo.stderr), (["audio", "video"], ""), f"piece {n} alone")
                    self.assertGreater(lavoro.pezzi, 3 if banda else 1)
                    self.assertEqual(mancanti, [])
                finally:
                    lavoro.chiudi()

    def test_l_hdr_dice_che_cos_e(self):
        """Without the names of its formats an HDR video was closed by the iPhone as soon as it was opened."""
        with tempfile.TemporaryDirectory() as dove:
            file = os.path.join(dove, "a.mkv")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=24:d=9", "-f", "lavfi", "-i", "sine=440:d=9", "-c:v", "libx265", "-pix_fmt", "yuv420p10le", "-preset", "ultrafast",
                            "-x265-params", "keyint=48:log-level=none:colorprim=bt2020:transfer=smpte2084:colormatrix=bt2020nc", "-c:a", "eac3", file], check=True)
            lavoro = conversione.Conversione(file, controllo_file.leggi(file), leggi_dispositivo("h264,hevc,aac,ac3,eac3,hdr,apple"))
            try:
                self.assertTrue(lavoro.mp4 and lavoro.piano["hdr"])
                lavoro.pezzo_mp4(None)
                riga = next(x for x in lavoro.elenco_completo(lambda r: "u").splitlines() if x.startswith("#EXT-X-STREAM-INF"))
                self.assertRegex(riga, r',VIDEO-RANGE=PQ,CODECS="hvc1\.2\.4\.L\d+(\.[0-9A-F]+)*,ec-3",RESOLUTION=320x180$')
            finally:
                lavoro.chiudi()

    def test_pezzi_mp4_uniti_uguali_al_file(self):
        """The pieces, joined as a player does, hold every picture of the file at its own time; jumping ahead gives the same clock."""
        dove = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, dove, True)
        file = os.path.join(dove, "a.mkv")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=24:d=20", "-f", "lavfi", "-i", "sine=440:d=20", "-c:v", "libx265", "-preset", "ultrafast", "-x265-params", "keyint=48:log-level=error",
                        "-c:a", "ac3", "-t", "20", file], check=True)
        i = controllo_file.leggi(file)
        lavoro = conversione.Conversione(file, i, leggi_dispositivo(DICHIARA))
        self.addCleanup(lavoro.chiudi)
        self.assertTrue(lavoro.mp4)
        self.assertIn('#EXT-X-MAP:URI="testa"', lavoro.elenco(str, "testa"))
        def tempi(*pezzi):
            unito = os.path.join(dove, "u.mp4")
            with open(unito, "wb") as f:
                f.write(lavoro.pezzo_mp4(None) + b"".join(conversione.PezzoInArrivo.RIEMPITIVO[True] + lavoro.pezzo_mp4(n) for n in pezzi))
            r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "packet=pts_time:stream=codec_tag_string", "-of", "json", unito], capture_output=True, text=True, check=True)
            d = json.loads(r.stdout)
            self.assertEqual(d["streams"][0]["codec_tag_string"], "hvc1")
            return sorted(float(p["pts_time"]) for p in d["packets"])
        tutti = tempi(*range(lavoro.pezzi))
        self.assertEqual(len(tutti), 480)
        self.assertTrue(all(abs(b - a - 1 / 24) < .003 for a, b in zip(tutti, tutti[1:])))
        n = lavoro.pezzi - 1
        originale = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "packet=pts_time", "-of", "csv=p=0", lavoro.pezzo(n)], capture_output=True, text=True, check=True).stdout
        for a, b in zip(tempi(n), sorted(float(x.strip(",")) for x in originale.split()), strict=True):
            self.assertAlmostEqual(a, b, delta=.002)


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class PezzoLento(unittest.TestCase):
    def test_riempitivi_che_non_cambiano_il_video(self):
        """A piece that takes long: something valid arrives at once, and the piece is still the same video."""
        dove = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, dove, True)
        file = os.path.join(dove, "a.ts")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=24:d=2", "-c:v", "libx264", file], check=True)
        def lento(n, lasciato=None):
            time.sleep(2.5)
            return file
        finto = type("L", (), {"mp4": False, "pezzo": staticmethod(lento)})()
        p, inizio = conversione.PezzoInArrivo(finto, 0), time.monotonic()
        primo = p.read(65536)
        self.assertLess(time.monotonic() - inizio, 1.5)
        self.assertEqual(len(primo), 188)
        dati = primo
        while x := p.read(65536):
            dati += x
        p.close()
        with open(os.path.join(dove, "b.ts"), "wb") as f:
            f.write(dati)
        conta = [subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", x], capture_output=True, text=True).stdout for x in (file, f.name)]
        self.assertEqual(*conta)
        testa = conversione.Conversione.TESTA_VTT
        def testo(i, n):
            time.sleep(1.5)
            return testa + "00:01.000 --> 00:02.000\nciao\n"
        t = conversione.PezzoInArrivo(type("L", (), {"mp4": False, "TESTA_VTT": testa, "testo_del_pezzo": staticmethod(testo)})(), 3, "2")
        self.assertEqual("".join(iter(lambda: t.read(99).decode(), "")), testa + "NOTE\n\n00:01.000 --> 00:02.000\nciao\n")
        def rotto(n, lasciato=None):
            raise conversione.ErroreConversione("x")
        with self.assertLogs(level="WARNING"):
            self.assertEqual(conversione.PezzoInArrivo(type("L", (), {"mp4": False, "pezzo": staticmethod(rotto)})(), 0).read(9), b"")


class SchedeRapide(unittest.TestCase):
    def test_scheda_prima_dei_dettagli_opzionali(self):
        pc = (ROOT / "ios/MyCinema/Pc.swift").read_text(encoding="utf-8")
        viste = (ROOT / "ios/MyCinema/Schermate.swift").read_text(encoding="utf-8")
        self.assertIn('URLQueryItem(name: "base", value: "1")', pc)
        film = viste.split("struct PaginaFilm:", 1)[1].split("struct ContenutoFilm:", 1)[0]
        self.assertIn("film(id, soloBase: true)", film)
        self.assertIn("return try await pc.film(id)", film)
        lettura = viste.split("struct Lettura<", 1)[1].split("struct FrecciaEpisodio:", 1)[0]
        self.assertLess(lettura.index("dati = d"), lettura.index("try await arricchisci(pc, d)"))
        self.assertLess(lettura.index("try Task.checkCancellation()", lettura.index("let extra")), lettura.index("dati = extra"))
        self.assertIn('catch { Registro.scrivi("scheda: dettagli aggiuntivi non disponibili") }', lettura)


class RipreseConfermate(unittest.TestCase):
    def test_persistenza_prima_di_ack(self):
        codice = (ROOT / "ios/MyCinema/Pc.swift").read_text(encoding="utf-8")
        invio = codice.split("func sincronizza(", 1)[1]
        self.assertIn('"recupero_confermato": true', invio)
        self.assertLess(invio.index("sessione == gettone()"), invio.index(".conserva(r)"))
        self.assertLess(invio.index(".conserva(r)"), invio.index("coda[Posto(cosa: v.cosa, ambito: v.ambito)] = nil"))
        self.assertIn('appendingPathExtension("confermate.json")', invio)
        self.assertIn('let indici = r.d["riprova"] as? [NSNumber]', invio)

    def test_scoperta_scoped_prima_di_eventi_offline(self):
        codice = (ROOT / "ios/MyCinema/Pc.swift").read_text(encoding="utf-8")
        invio = codice.split("func sincronizza(", 1)[1]
        domanda = codice.split("static func domanda(", 1)[1].split("static func vero(", 1)[0]
        self.assertIn('"recupero_ambito_solo": true', domanda)
        self.assertIn('"voci": [[String: Any]]()', domanda)
        self.assertLess(invio.index("chiedi(Ambiti.domanda("), invio.index("chiedi(corpo)"))
        self.assertLess(invio.index("tutte.filter { Ambiti.spetta($0.ambito, attuale) }"), invio.index("chiedi(corpo)"))
        self.assertLess(invio.index("confermate.preparaAmbito(risposta, &corpo)"), invio.index("chiedi(corpo)"))
        self.assertLess(invio.index("confermate.confermaAmbito(corpo, r)"), invio.index("coda[Posto(cosa: v.cosa, ambito: v.ambito)] = nil"))
        self.assertIn('corpo["adesso"] = adesso', invio)
        self.assertLess(invio.index("let adesso = Date().timeIntervalSince1970"), invio.index("v.aOrologio(adesso, mono, Contatore.avvio, scartoOra)"))
        self.assertIn('!riprova.contains(i) && coda[Posto(cosa: v.cosa, ambito: v.ambito)] == v', invio)


    def test_ambito_di_origine_di_video_e_copie(self):
        """The scope is taken when a playback or a download starts, follows every point, and never makes an older saved list unreadable."""
        cartella = ROOT / "ios/MyCinema"
        player, scarichi, pc = ((cartella / n).read_text(encoding="utf-8") for n in ("Player.swift", "Scarichi.swift", "Pc.swift"))
        self.assertEqual(player.count("Visioni.qui.annota("), player.count("finito: finito, ambito: o)"))
        self.assertEqual(player.count("origine = nil"), 1)   # only for a new viewing, never when the same one is reopened
        passa = player.split("func passaA(", 1)[1]
        self.assertLess(passa.index("lasciaSessione(fino: fino)"), passa.index("origine = nil"))   # the last point still belongs to the old one
        # Swift refuses a whole saved list if a new field is not optional: that would lose every download and pending point.
        self.assertIn("    var ambito: String?\n", scarichi.split("struct Scaricato:", 1)[1].split("enum EliminaVisti", 1)[0])
        self.assertIn("    var ambito: String?\n", pc.split("struct Visione:", 1)[1].split("struct VisioniConfermate", 1)[0])
        scarica = scarichi.split("func scarica(", 1)[1]
        self.assertLess(scarica.index("Ambiti.scopri(pc)"), scarica.index("elenco.append(s)"))
        self.assertIn("origine: Origine(ambito: s.ambito))", scarichi.split("func riprova(", 1)[1])


class ProssimoEpisodioCompatto(unittest.TestCase):
    def test_variante_compatta_prima_dello_scroll(self):
        codice = (ROOT / "ios/MyCinema/Player.swift").read_text(encoding="utf-8")
        corsia = codice.split("if m.errore == nil, m.domanda == nil, m.salta != nil || prossimo", 1)[1]
        self.assertLess(corsia.index("offerte(ridotta: true).fixedSize"),
                        corsia.index("ScrollView { offerte(ridotta: true) }"))
        scheda = codice.split("struct SchedaProssimo: View", 1)[1].split("struct Comandi: View", 1)[0]
        self.assertIn('HStack(spacing: ridotta ? 4 : 8)', scheda)
        self.assertIn('azioneCompatta(tr("Annulla", "Cancel")', scheda)
        self.assertIn('azioneCompatta(tr("Guarda ora", "Watch now")', scheda)
        self.assertIn("minHeight: 44", scheda)
        self.assertIn("alignment: prossimo ? .topTrailing", corsia)
        self.assertIn(".padding(.top, prossimo ? layout.inizioProssimo : 0)", corsia)
        self.assertNotIn("if compatta", scheda)
        self.assertEqual(scheda.count("azioneCompatta(tr("), 2)
        self.assertIn("let largoAnteprima = prossimo ? layout.anteprimaConProssimo", codice)


class Progetto(unittest.TestCase):
    def test_permessi_e_esempi(self):
        p = plistlib.loads((ROOT / "ios/Info.plist").read_bytes())
        self.assertIn("NSLocalNetworkUsageDescription", p)
        self.assertEqual(p["UIBackgroundModes"], ["audio", "fetch"])   # playing, and asking the PC for alerts
        self.assertIn('lavoro = "%s"' % p["BGTaskSchedulerPermittedIdentifiers"][0], (ROOT / "ios/MyCinema/Avvisi.swift").read_text(encoding="utf-8"))
        self.assertEqual(json.loads((ROOT / "ios/MyCinemaTests/pc.json").read_text(encoding="utf-8")), json.loads((ROOT / "android/app/src/test/resources/pc.json").read_text(encoding="utf-8")))

    def test_niente_librerie_di_terzi(self):
        moduli = {m for f in (ROOT / "ios/MyCinema").glob("*.swift") for m in re.findall(r"^import (\w+)", f.read_text(encoding="utf-8"), re.M)}
        self.assertLessEqual(moduli, {"Foundation", "SwiftUI", "AVKit", "AVFoundation", "UIKit", "BackgroundTasks", "MediaPlayer", "Network", "UserNotifications"})

    def test_righe_con_un_nome_loro(self):
        """Two lists on the same page both numbered from zero: iOS takes row 0 of one for row 0 of the other and leaves the second empty."""
        soli = {"s.stagioni", "p.gruppi", "t"}   # the only list of their page
        for nome in ("Pagine", "Casa"):
            testo = (ROOT / f"ios/MyCinema/{nome}.swift").read_text(encoding="utf-8")
            trovati = {m[1] for riga in testo.splitlines() if "HStack { ForEach" not in riga for m in re.finditer(r"ForEach\(Array\((.+?)\.enumerated\(\)\), id: \\\.offset", riga)}
            self.assertLessEqual(trovati, soli, nome)

    def test_due_lingue(self):
        for f in (ROOT / "ios/MyCinema").glob("*.swift"):
            for a, b in re.findall(r'tr\("((?:[^"\\]|\\.)*)", "((?:[^"\\]|\\.)*)"\)', f.read_text(encoding="utf-8")):
                self.assertTrue(a and b, f.name)


if __name__ == "__main__":
    unittest.main()
