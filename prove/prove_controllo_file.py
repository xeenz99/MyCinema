"""File check for the TV and audio repair, on real files made with FFmpeg; short look inside the video."""
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import analisi_video, android, controllo_file, media, pulizia_visti, registri  # noqa: E402
from prove.prove_sottotitoli_scaricati import Cartella  # noqa: E402

FFMPEG = shutil.which("ffmpeg") and shutil.which("ffprobe")


def tipi(info, esterni=()):
    return {(p["tipo"], p["grave"]) for p in controllo_file.valuta(info, esterni)}


class ProveValutazione(unittest.TestCase):
    ITA = {"codec": "ac3", "lingua": "ita"}

    def test_cosa_segnala(self):
        casi = (({"audio": [self.ITA], "video": {"codec": "hevc"}}, (), set()),
                ({"audio": [{"codec": "dts", "lingua": "ita"}]}, (), {("tv_audio", True)}),
                ({"audio": [self.ITA, {"codec": "truehd", "lingua": "eng"}]}, (), {("tv_audio", False)}),
                ({"audio": [self.ITA], "video": {"dolby_vision": True, "dv_profilo": 5}}, (), {("tv_video", True)}),
                ({"audio": [self.ITA], "video": {"dolby_vision": True, "dv_profilo": 8}}, (), set()),
                ({"audio": [self.ITA], "video": {"codec": "h264", "livello": 52}}, (), {("tv_video", False)}),
                ({"audio": [self.ITA], "sottotitoli": [{"codec": "hdmv_pgs_subtitle", "lingua": "ita"}]}, (), {("sub_grafici", False)}),
                ({"audio": [{"codec": "aac", "lingua": "eng"}]}, (), {("no_ita", True), ("no_sub_ita", True)}),
                ({"audio": [{"codec": "aac", "lingua": "eng"}]}, [{"lingua": "it"}], {("no_ita", True)}),
                ({"audio": [{"codec": "aac", "lingua": "und"}], "sottotitoli": [{"codec": "subrip", "lingua": "ita"}]}, (), {("lingua_ignota", False)}))
        for info, esterni, attesi in casi:
            with self.subTest(info=info):
                self.assertEqual(tipi(info, esterni), attesi)


@unittest.skipUnless(FFMPEG, "FFmpeg non disponibile")
class ProveFileVeri(Cartella):
    def setUp(self):
        super().setUp()
        self.applica(patch.object(controllo_file, "_strumento", side_effect=shutil.which))
        self.film = self.crea("Film (2020).mkv", "-c:a", "dca", "-strict", "-2")

    def crea(self, nome, *audio, lingua="ita"):
        p = self.dir / "libreria" / nome
        p.parent.mkdir(exist_ok=True)
        subprocess.run([shutil.which("ffmpeg"), "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=24:d=6", "-f", "lavfi", "-i", "sine=440:r=48000:d=6",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", *audio, "-ac", "2", "-metadata:s:a:0", f"language={lingua}", str(p)], check=True)
        return p

    def test_legge_le_tracce_e_ricorda_i_file_gia_controllati(self):
        self.crea("Altro (2021).mkv", "-c:a", "aac", lingua="eng")
        (self.dir / "libreria" / "Altro (2021).it.srt").write_text("x")
        (self.dir / "libreria" / "Rotto (2022).mkv").write_bytes(b"niente")
        visti = []
        voci = {v["rel"]: v for v in controllo_file.controlla_cartella(str(self.dir / "libreria"), lambda i, n, nome: visti.append((i, n)))}
        self.assertEqual(visti, [(1, 3), (2, 3), (3, 3)])
        self.assertEqual({p["tipo"] for p in voci["Film (2020).mkv"]["problemi"]}, {"tv_audio"})
        self.assertEqual({p["tipo"] for p in voci["Altro (2021).mkv"]["problemi"]}, {"no_ita"})   # external subtitles count
        info = voci["Film (2020).mkv"]["info"]
        self.assertEqual((info["video"]["codec"], info["video"]["larghezza"], info["audio"][0]["canali"], round(info["durata"], 1)), ("h264", 320, 2, .1))
        self.assertIn("non si legge", voci["Rotto (2022).mkv"]["info"]["errore"])
        self.assertEqual(voci["Rotto (2022).mkv"]["problemi"], [])
        (self.dir / "libreria" / "Rotto (2022).mkv").unlink()
        with patch.object(controllo_file, "leggi", side_effect=AssertionError("already checked")):
            self.assertEqual([v["info"].get("errore") for v in controllo_file.controlla_cartella(str(self.dir / "libreria"))], [None, None])
        self.film.write_bytes(self.film.read_bytes() + b"x")
        with patch.object(controllo_file, "leggi", return_value={"errore": "x"}) as leggi:
            controllo_file.controlla_cartella(str(self.dir / "libreria"))
        leggi.assert_called_once_with(str(self.film))
        self.assertEqual(controllo_file.controlla_cartella(str(self.dir / "libreria"), ferma=lambda: True), [])

    def test_audio_convertito_video_identico_e_originale_nel_cestino(self):
        prima = controllo_file.leggi(str(self.film))
        avanti = []
        with patch.object(pulizia_visti, "_nel_cestino", side_effect=lambda f: [os.remove(x) for x in f] or True) as cestino:
            nuovo = controllo_file.sistema_audio(str(self.film), lambda _m: None, avanti.append)
        dopo = controllo_file.leggi(nuovo)
        self.assertEqual((nuovo, dopo["audio"][0]["codec"], dopo["audio"][0]["lingua"], dopo["video"]["codec"]), (str(self.film), "eac3", "ita", prima["video"]["codec"]))
        self.assertEqual([p.name for p in self.film.parent.iterdir()], ["Film (2020).mkv"])
        self.assertEqual(cestino.called, os.name == "nt")
        self.assertTrue(avanti and avanti[-1] <= 1)
        self.assertFalse(controllo_file.sistema_audio(str(self.film), lambda _m: None))   # nothing left to convert

    def test_copia_originale_preesistente_intatta(self):
        vecchio = Path(str(self.film) + ".originale")
        vecchio.write_bytes(b"precedente")
        with patch.object(pulizia_visti, "_nel_cestino", return_value=False):
            controllo_file.sistema_audio(str(self.film), lambda _: None)
        self.assertEqual(vecchio.read_bytes(), b"precedente")
        self.assertEqual(controllo_file.leggi(str(self.film))["audio"][0]["codec"], "eac3")

    def test_non_sovrascrive_un_altro_film_e_se_fallisce_resta_tutto(self):
        avi = self.film.with_suffix(".avi")
        shutil.copy(self.film, avi)
        prima = {p.name: p.read_bytes() for p in self.film.parent.iterdir()}
        with self.assertRaisesRegex(RuntimeError, "c'è già"):
            controllo_file.sistema_audio(str(avi), lambda _m: None)
        vero = controllo_file._sposta_esclusivo

        def replace(a, b):
            if str(a).endswith("audio.mkv"):
                raise PermissionError("open")
            return vero(a, b)
        with patch.object(controllo_file, "_sposta_esclusivo", side_effect=replace), self.assertRaises(PermissionError):
            controllo_file.sistema_audio(str(self.film), lambda _m: None)
        self.assertEqual({p.name: p.read_bytes() for p in self.film.parent.iterdir()}, prima)
        info = controllo_file.leggi(str(self.film))
        with patch.object(controllo_file, "leggi", return_value=info), patch.object(controllo_file.subprocess, "Popen", side_effect=lambda cmd, **k: ORIGINALE([sys.executable, "-c", "import sys;print('disco pieno',file=sys.stderr);sys.exit(1)"], **k)):
            with self.assertRaisesRegex(RuntimeError, "disco pieno"):
                controllo_file.sistema_audio(str(self.film), lambda _m: None)
        self.assertEqual({p.name: p.read_bytes() for p in self.film.parent.iterdir()}, prima)

    def _spento(self, punto, film=None):
        """The conversion runs in another process that dies without any cleaning, as when the PC loses power."""
        codice = f"""
import os, shutil, sys
sys.path.insert(0, {str(Path(controllo_file.__file__).parents[1])!r})
from core import android, controllo_file, pulizia_visti
android.cartella_dati = lambda **k: {android.cartella_dati()!r}
controllo_file._strumento = shutil.which
vero, volte = controllo_file._sposta_esclusivo, []
def sposta(da, a):
    volte.append(1)
    if len(volte) == {punto}:
        os._exit(9)
    vero(da, a)
controllo_file._sposta_esclusivo = sposta
controllo_file._togli_originale = lambda p: os._exit(9)
controllo_file.sistema_audio({str(film or self.film)!r}, lambda _m: None)
"""
        r = subprocess.run([sys.executable, "-c", codice], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 9, r.stderr)

    def test_spegnimento_durante_la_conversione(self):
        """Whatever the moment, the next reading of the library finds the film and no leftovers."""
        cartella, impronta = self.film.parent, self.film.read_bytes()
        cestino = patch.object(pulizia_visti, "_nel_cestino", side_effect=lambda f: [os.remove(x) for x in f] or True)
        for punto, codec in ((1, "dts"), (2, "dts"), (3, "eac3")):   # before the exchange, in the middle, before the Recycle Bin
            with self.subTest(punto):
                self._spento(punto)
                self.assertEqual(self.film.exists(), punto != 2)
                self.assertGreater(len(list(cartella.iterdir())), 1)
                with cestino, patch("core.media.scheda_serie", return_value=None), patch("core.tmdb.attivo", return_value=False):
                    _, film = media.analizza_libreria(str(cartella))
                self.assertEqual([f[2] for f in film], [str(self.film)])
                self.assertEqual([p.name for p in cartella.iterdir()], [self.film.name])
                self.assertEqual(controllo_file.leggi(str(self.film))["audio"][0]["codec"], codec)
                self.assertEqual(self.film.read_bytes() == impronta, codec == "dts")
                self.assertEqual(registri.leggi(controllo_file._file_giornale(), dict), {})

    def test_recupero_nel_dubbio_non_tocca_i_video(self):
        cartella = self.film.parent
        self._spento(2)
        vecchio, = cartella.glob("*.originale")
        buono = vecchio.read_bytes()
        # A different file with the same name is not the film that was being converted.
        vecchio.rename(self.dir / "vero")
        vecchio.write_bytes(b"altro")
        controllo_file.recupera_conversioni()
        self.assertEqual((vecchio.read_bytes(), self.film.exists()), (b"altro", False))
        vecchio.unlink()
        (self.dir / "vero").rename(self.film)
        # A damaged copy never sends the original away.
        self._spento(3)
        self.film.write_bytes(b"rovinato")
        with patch.object(pulizia_visti, "_nel_cestino") as cestino, self.assertLogs(level="WARNING"):
            controllo_file.recupera_conversioni()
        cestino.assert_not_called()
        self.assertEqual(vecchio.read_bytes(), buono)
        # The disk is disconnected, then a work folder that is not ours.
        voce = {"percorso": str(self.dir / "staccato" / "a.mkv"), "vecchio": "x", "nuovo": "y", "identita": [0, 0, 0, 0]}
        registri.scrivi(controllo_file._file_giornale(), {"z": voce, str(cartella): dict(voce, percorso=str(cartella / "b.mkv"))})
        with self.assertLogs(level="ERROR"):
            controllo_file.recupera_conversioni()
        self.assertEqual(len(registri.leggi(controllo_file._file_giornale(), dict)), 2)
        self.assertEqual(vecchio.read_bytes(), buono)

    def test_senza_giornale_non_si_converte(self):
        prima = self.film.read_bytes()
        with patch.object(registri, "scrivi", side_effect=OSError("full")), self.assertRaises(OSError):
            controllo_file.sistema_audio(str(self.film), lambda _m: None)
        self.assertEqual(([p.name for p in self.film.parent.iterdir()], self.film.read_bytes()), ([self.film.name], prima))

    def test_durata_e_tipo(self):
        if analisi_video._cv2() is None:
            self.skipTest("OpenCV non disponibile")
        d = analisi_video.descrivi(str(self.film))
        self.assertAlmostEqual(d["durata"], .1, delta=.02)
        self.assertTrue(0 <= d["animazione"] <= 1)
        rotto = self.dir / "x.mkv"
        rotto.write_bytes(b"x")
        self.assertEqual(analisi_video.descrivi(str(rotto)), {"durata": None, "animazione": None, "sembra": None})
        for minuti, animazione, atteso in ((100, .1, "film"), (45, .1, "episodio"), (5, .1, None), (24, .9, "anime/cartone")):
            with patch.object(analisi_video, "durata_minuti", return_value=minuti), patch.object(analisi_video, "stima_animazione", return_value=animazione):
                self.assertEqual(analisi_video.descrivi("x")["sembra"], atteso)


ORIGINALE = subprocess.Popen

if __name__ == "__main__":
    unittest.main()
