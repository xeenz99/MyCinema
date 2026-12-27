"""Subtitles: search and download from OpenSubtitles (simulated answers) and realignment to the speech of a real audio track."""
import io
import json
import math
import os
import shutil
import struct
import sys
import tempfile
import threading
import unittest
import urllib.error
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import backup, impostazioni, sincronia_sub, sottotitoli  # noqa: E402

FFMPEG = shutil.which("ffmpeg")


class Risposta(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


class Cartella(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        self.applica(patch.dict(os.environ, {"LOCALAPPDATA": temp.name}))
        # The default is a folder in the root of the media disk: tests must never write there.
        self.applica(patch.object(backup, "destinazione_predefinita", return_value=""))

    def applica(self, p):
        self.addCleanup(p.stop)
        return p.start()


class ProveOpenSubtitles(Cartella):
    def setUp(self):
        super().setUp()
        self.richieste, self.risposte = [], []
        self.applica(patch.object(sottotitoli, "_dpapi", side_effect=lambda dati, cifra=True: dati[::-1]))
        self.applica(patch.object(sottotitoli, "_token", {"valore": None, "base": sottotitoli.API}))
        self.applica(patch.object(sottotitoli, "_apri_api", side_effect=self.apri))
        self.applica(patch("urllib.request.build_opener", return_value=SimpleNamespace(open=self.apri)))
        sottotitoli.salva_account(" chiave ", " io ", "segreta")
        self.video = self.dir / "Dark - S01E01.mkv"
        self.video.write_bytes(os.urandom(200_000))

    def apri(self, req, timeout=None):
        self.richieste.append((req.get_method(), req.full_url, json.loads(req.data) if req.data else None, dict(req.header_items())))
        r = self.risposte.pop(0)
        if isinstance(r, int):
            raise urllib.error.HTTPError(req.full_url, r, "x", {}, io.BytesIO(b'{"message":"no"}'))
        return Risposta(r if isinstance(r, bytes) else json.dumps(r).encode())

    @staticmethod
    def voce(file_id, uguale=False, scaricati=0, ia=False):
        return {"attributes": {"moviehash_match": uguale, "download_count": scaricati, "ai_translated": ia, "files": [{"file_id": file_id, "file_name": f"{file_id}.srt"}]}}

    def test_password_mai_in_chiaro(self):
        self.assertNotIn("segreta", json.dumps(impostazioni.carica()))
        self.assertEqual((sottotitoli._password(), sottotitoli.configurato()), ("segreta", True))
        with patch.object(sottotitoli, "_dpapi", side_effect=OSError):   # another Windows account
            self.assertEqual(sottotitoli._password(), "")

    def test_scarica_il_migliore_accanto_al_video(self):
        self.risposte = [{"data": [self.voce(1, scaricati=900), self.voce(2, scaricati=5000, ia=True), self.voce(3, uguale=True, scaricati=1)]},
                         {"token": "T", "base_url": "vip.opensubtitles.com"}, {"link": "https://www.opensubtitles.com/download/test"}, "1\n00:00:01,000 --> 00:00:02,000\nCosì è".encode("cp1252")]
        srt, uguale = sottotitoli.scarica_migliore(str(self.video), serie="Dark", stagione=1, episodio=1)
        self.assertEqual((Path(srt).name, uguale, Path(srt).read_text(encoding="utf-8")), ("Dark - S01E01.it.srt", True, "1\n00:00:01,000 --> 00:00:02,000\nCosì è"))
        cerca, entra, scarica, link = self.richieste
        self.assertIn("moviehash=" + sottotitoli.impronta(str(self.video)), cerca[1])
        self.assertIn("season_number=1", cerca[1])
        self.assertEqual(entra[2], {"username": "io", "password": "segreta"})
        self.assertEqual((scarica[1], scarica[2], scarica[3]["Authorization"]), ("https://vip.opensubtitles.com/api/v1/download", {"file_id": 3}, "Bearer T"))
        self.assertEqual(link[1], "https://www.opensubtitles.com/download/test")
        self.assertFalse({k.lower() for k in link[3]} & {"authorization", "api-key", "cookie"})

    def test_ordine_automatici_in_fondo_e_film_per_id(self):
        self.risposte = [{"data": [self.voce(1, scaricati=9, ia=True), self.voce(2, scaricati=3), self.voce(3, scaricati=7)]}]
        self.assertEqual([x["file_id"] for x in sottotitoli.cerca(str(self.video), titolo="Thor", anno=2011, tmdb_id=10195)], [3, 2, 1])
        self.assertIn("tmdb_id=10195", self.richieste[0][1])
        self.assertNotIn("year", self.richieste[0][1])

    def test_sessione_scaduta_rientra_una_volta_sola(self):
        sottotitoli._token["valore"] = "vecchio"
        self.risposte = [401, {"token": "nuovo"}, {"link": "https://www.opensubtitles.com/download/test"}, b"1\n00:00:01,000 --> 00:00:02,000\na"]
        sottotitoli.scarica(str(self.video), 7)
        self.assertEqual(self.richieste[2][3]["Authorization"], "Bearer nuovo")
        self.risposte = [401, {"token": "nuovo"}, 401]
        with self.assertRaisesRegex(RuntimeError, "non validi"):
            sottotitoli.scarica(str(self.video), 7)

    def test_errori_chiari_e_nessun_file_a_meta(self):
        sottotitoli._token["valore"] = "T"
        for codice, testo in ((406, "domani"), (500, "500")):
            self.risposte = [codice]
            with self.subTest(codice), self.assertRaisesRegex(RuntimeError, testo):
                sottotitoli.scarica(str(self.video), 7)
        self.risposte = [{}]
        with self.assertRaisesRegex(RuntimeError, "non ha dato il file"):
            sottotitoli.scarica(str(self.video), 7)
        self.risposte = [{"data": []}]
        self.assertEqual(sottotitoli.scarica_migliore(str(self.video), titolo="Thor"), (None, False))
        self.assertEqual(list(self.dir.glob("*.srt")), [])

    def test_impronta_come_da_specifica(self):
        zeri = self.dir / "zeri"
        zeri.write_bytes(b"\0" * 131072)
        self.assertEqual(sottotitoli.impronta(str(zeri)), f"{131072:016x}")
        zeri.write_bytes(struct.pack("<Q", 5) + b"\0" * 131064)
        self.assertEqual(sottotitoli.impronta(str(zeri)), f"{131077:016x}")
        zeri.write_bytes(b"x")
        self.assertIsNone(sottotitoli.impronta(str(zeri)))


@unittest.skipUnless(FFMPEG, "FFmpeg non disponibile")
class ProveAllineamento(Cartella):
    """Bursts of tone stand for the speech: irregular, so only one shift fits."""
    BATTUTE = [(t, t + d) for t, d in zip((5, 9, 16, 21, 24, 33, 39, 47, 52, 60, 63, 71, 80, 84, 93, 101), (2, 3, 1.5, 1, 4, 2.5, 3, 1, 4, 1.2, 3.1, 2, 1.4, 3.3, 2.2, 3))]

    def setUp(self):
        super().setUp()
        self.video, self.srt = self.dir / "v.wav", self.dir / "v.it.srt"
        passo = 8000
        campioni = bytearray()
        for i in range(110 * passo):
            t = i / passo
            forte = any(a <= t < b for a, b in self.BATTUTE)
            campioni += struct.pack("<h", int((12000 if forte else 60) * math.sin(2 * math.pi * 700 * t)))
        with wave.open(str(self.video), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(passo)
            w.writeframes(bytes(campioni))

    def scrivi(self, trasforma):
        sincronia_sub.scrivi_srt(self.srt, [(*map(trasforma, b), f"battuta {n}") for n, b in enumerate(self.BATTUTE)])
        return self.srt.read_bytes()

    def sistema(self, **altro):
        return sincronia_sub.sincronizza(str(self.video), str(self.srt), FFMPEG, **altro)

    def scarto(self):
        return max(abs(b[0] - v[0]) for b, v in zip(sincronia_sub.leggi_srt(self.srt), self.BATTUTE))

    def test_in_ritardo_torna_al_suo_posto_e_l_originale_resta(self):
        prima = self.scrivi(lambda t: t + 7.4)
        self.assertRegex(self.sistema(), r"spostato di -7\.\d")
        self.assertLess(self.scarto(), .4)
        self.assertEqual((self.dir / "v.it.srt.bak").read_bytes(), prima)
        self.assertEqual([b[2] for b in sincronia_sub.leggi_srt(self.srt)][:2], ["battuta 0", "battuta 1"])

    def test_velocita_da_dvd_europeo(self):
        self.scrivi(lambda t: t * 23.976 / 25 + 2)
        self.assertIn("velocità", self.sistema())
        self.assertLess(self.scarto(), .5)

    def test_gia_giusto_o_incerto_non_si_tocca(self):
        prima = self.scrivi(lambda t: t)
        self.assertEqual(self.sistema(), "già in sincrono")
        self.assertEqual((self.srt.read_bytes(), list(self.dir.glob("*.bak"))), (prima, []))
        prima = self.scrivi(lambda t: t + 7.4)
        with patch.object(sincronia_sub, "calcola", return_value={"spostamento": -7.4, "rapporto": 1.0, "sicuro": False}):
            self.assertIn("lasciato com'era", self.sistema())
        self.assertEqual(self.srt.read_bytes(), prima)

    def test_troppo_corto_chiusura_ed_errori(self):
        self.srt.write_text("1\n00:00:01,000 --> 00:00:02,000\nciao\n")
        with self.assertRaisesRegex(RuntimeError, "troppo corto"):
            self.sistema()
        prima = self.scrivi(lambda t: t + 7.4)
        stop = threading.Event()
        stop.set()
        with self.assertRaises(InterruptedError):
            self.sistema(stop=stop)
        self.video.write_bytes(b"non un video")
        with self.assertRaises(RuntimeError):
            self.sistema()
        self.assertEqual(self.srt.read_bytes(), prima)


class ProveSrt(Cartella):
    def test_legge_formati_diversi_e_riscrive_uguale(self):
        f = self.dir / "a.srt"
        f.write_bytes("\ufeff1\r\n00:01:02.5 --> 01:00:03,250\r\nPerché\r\nno\r\n\r\nrotto\r\n\r\n2\r\n00:00:01,000 --> 00:00:02,000\r\nb".encode())
        blocchi = sincronia_sub.leggi_srt(f)
        self.assertEqual(blocchi, [[62.5, 3603.25, "Perché\nno"], [1.0, 2.0, "b"]])
        sincronia_sub.scrivi_srt(f, blocchi)
        self.assertEqual(sincronia_sub.leggi_srt(f), blocchi)
        f.write_bytes("1\n00:00:01,000 --> 00:00:02,000\nè".encode("cp1252"))
        self.assertEqual(sincronia_sub.leggi_srt(f)[0][2], "è")


if __name__ == "__main__":
    unittest.main()
