"""B38.6b: the Android app gets its update from the PC. Only the official package of the installed MyCinema version, whole and with the published digest."""
import hashlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import aggiorna_app, aggiornamenti, android  # noqa: E402
from core.versione import REPO  # noqa: E402
from prove import prove_app_tv  # noqa: E402

V = "1.8.0-beta.38"
DATI = bytes(range(256)) * 3000
NOME = f"CineFresh_Android_{V}.apk"
URL = f"https://github.com/{REPO}/releases/download/v{V}/{NOME}"


def rilascio(**altro):
    a = dict({"name": NOME, "size": len(DATI), "digest": "sha256:" + hashlib.sha256(DATI).hexdigest(), "browser_download_url": URL}, **altro)
    return {"tag_name": "v" + V, "assets": [{"name": "MyCinema_Setup.exe"}, a]}


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir, self.chieste, self.scaricati, self.dati = d.name, [], [], DATI
        self.rel = rilascio()

        def github(percorso, *_a):
            self.chieste.append(percorso)
            if isinstance(self.rel, Exception):
                raise self.rel
            return self.rel

        def apri(richiesta, timeout=0):
            self.scaricati.append(richiesta.full_url)
            return io.BytesIO(self.dati)
        for t in (patch.object(aggiorna_app, "VERSIONE", V), patch.object(android, "cartella_dati", lambda: self.dir), patch.object(aggiornamenti, "_risposta_github", github),
                  patch("urllib.request.OpenerDirector.open", lambda _s, r, *_a, **k: apri(r, **k))):
            t.start()
            self.addCleanup(t.stop)

    def file(self):
        c = Path(self.dir, "app_dispositivi")
        return sorted(os.listdir(c)) if c.is_dir() else []


class Pacchetto(Base):
    def test_si_propone_solo_a_un_app_piu_vecchia(self):
        self.assertEqual(aggiorna_app.nuova("1.8.0-beta.37"), {"versione": V, "byte": len(DATI), "sha256": hashlib.sha256(DATI).hexdigest()})
        self.assertEqual(self.chieste, [f"{aggiornamenti.repo()}/releases/tags/v{V}"])
        for v in (V, "1.8.0-beta.39", "1.8.0", "0.0.0-locale", "?", "", None):
            self.assertIsNone(aggiorna_app.nuova(v), v)
        self.assertEqual(len(self.chieste), 1)   # an app already in order never makes the PC go online

    def test_pubblicazione_incompleta_o_estranea(self):
        for altro in ({"digest": None}, {"digest": "sha256:abc"}, {"size": 0}, {"size": True}, {"size": aggiorna_app.MASSIMO + 1}, {"name": "MyCinema_Android_1.8.0-beta.37.apk"},
                      {"browser_download_url": "https://altro.test/" + NOME}, {"browser_download_url": URL.replace("https", "http")},
                      {"browser_download_url": URL + "?x=1"}, {"browser_download_url": URL.replace(REPO, "altri/MyCinema")}):
            self.rel = rilascio(**altro)
            self.assertIsNone(aggiorna_app.nuova("1.8.0-beta.37"), altro)
            self.assertIsNone(aggiorna_app.pacchetto(), altro)
        for rel in (None, {}, dict(rilascio(), draft=True), dict(rilascio(), tag_name="v9.9.9"), OSError("rete"), aggiornamenti.ControlloNonDisponibile("updates.check_failed")):
            self.rel = rel
            self.assertIsNone(aggiorna_app.nuova("1.8.0-beta.37"), rel)
        self.assertEqual(self.scaricati, [])

    def test_si_scarica_una_volta_e_ne_resta_uno(self):
        c = Path(self.dir, "app_dispositivi")
        c.mkdir()
        (c / "MyCinema_Android_1.8.0-beta.37.apk").write_bytes(b"x")
        p = aggiorna_app.pacchetto()
        self.assertEqual(Path(p).read_bytes(), DATI)
        self.assertEqual(aggiorna_app.pacchetto(), p)
        self.assertEqual((self.scaricati, self.file()), ([URL], [NOME]))
        Path(p).write_bytes(DATI[:-1] + b"?")   # damaged on the disk: downloaded again
        self.assertEqual(Path(aggiorna_app.pacchetto()).read_bytes(), DATI)
        self.assertEqual(len(self.scaricati), 2)

    def test_scaricato_diverso_non_si_consegna(self):
        for dati in (DATI[:-1], DATI + b"x", b"y" + DATI[1:], b""):
            self.dati = dati
            self.assertIsNone(aggiorna_app.pacchetto())
            self.assertEqual(self.file(), [])
        self.dati = DATI   # and the next try works
        self.assertIsNotNone(aggiorna_app.pacchetto())


class PacchettoTV(Base):
    def test_stessa_strada_e_file_separati(self):
        apk = aggiorna_app.pacchetto()
        nome = f"CineFresh_TV_Samsung_Tizen_{V}.zip"
        self.assertIsNone(aggiorna_app.pacchetto(aggiorna_app.TV))   # not published
        self.rel = rilascio(name=nome, browser_download_url=URL.replace(NOME, nome))
        self.assertEqual(Path(aggiorna_app.pacchetto(aggiorna_app.TV)).read_bytes(), DATI)
        self.assertEqual(self.file(), [NOME, nome])
        self.assertTrue(os.path.isfile(apk))


class DispositiviCollegati(unittest.TestCase):
    def test_versione_e_ultimo_uso(self):
        """The newest access first, with the version the app has now: an old or double one is easy to spot."""
        import time
        from core import impostazioni, ui_web
        from core.ui_web_pagine import Pagine
        ora, giorno = time.time(), 86400
        vecchio = "MyCinemaAndroid/1.9.0-beta.1 (Linux; Android 17; SM-S928B)"
        stato = {"web_sessioni": {"a" * 64: {"nome": vecchio, "scadenza": ora + 14 * giorno, "giorni": 30}, "b" * 64: {"nome": vecchio, "scadenza": ora + 30 * giorno, "giorni": 30},
                                  "c" * 64: {"nome": "TV", "modo": "tv", "scadenza": ora + 300 * giorno, "giorni": 365}, "d" * 64: "broken"}}
        with patch.object(impostazioni, "carica", lambda: stato), patch.object(impostazioni, "aggiorna_sessioni_web", lambda f: stato.update(web_sessioni=f(dict(stato["web_sessioni"])))), \
                patch("core.versione.VERSIONE", "2.0.0-beta.2"):
            nuovo = vecchio.replace("1.9.0-beta.1", "2.0.0-beta.2")
            ui_web.Server._annota_app("b" * 64, nuovo)
            ui_web.Server._annota_app("b" * 64, "Mozilla/5.0 Chrome")   # a browser with the same cookie does not rename it
            ui_web.Server._annota_app("z" * 64, nuovo)   # revoked: it does not come back
            self.assertEqual(len(stato["web_sessioni"]), 4)
            self.assertEqual([(x["id"][0], x["versione"], x["vecchia"], x["tv"]) for x in Pagine._dispositivi_collegati(stato)],
                             [("b", "2.0.0-beta.2", False, False), ("a", "1.9.0-beta.1", True, False), ("c", "", False, True)])


class Server(prove_app_tv.Accesso):
    """The same addresses as the phone calls, on the real server."""
    def test_solo_con_l_accesso(self):
        for percorso in ("/api/app?versione=1.8.0-beta.37", "/api/app_pacchetto"):
            self.assertEqual(self.chiedi("GET", percorso)[0], 403, percorso)

    def test_la_tv_viene_annotata_senza_perdere_gli_ordini(self):
        from core import aggiorna_tv
        _tok, testa = self.entra()
        visti, avvisi = [], []
        corpo = {"dispositivo": "tv-prova-annotata", "nome": "TV", "app": "MyCinema per TV", "versione": "1.8.37", "attesa": 0}
        with patch.object(self.srv.app, "notifica", lambda *a: avvisi.append(a)):
            with patch.object(aggiorna_tv, "ricorda", lambda *a: visti.append(a) or True):
                self.assertEqual(self.chiedi("POST", "/api/comandi", corpo, **testa)[:2], (200, {"ok": True, "ordini": []}))
            with patch.object(aggiorna_tv, "ricorda", side_effect=OSError("disco")):
                self.assertEqual(self.chiedi("POST", "/api/comandi", corpo, **testa)[:2], (200, {"ok": True, "ordini": []}))
        self.assertEqual(visti, [("tv-prova-annotata", "MyCinema per TV", "1.8.37", "127.0.0.1", "TV")])
        self.assertEqual(len(avvisi), 1)

    def test_risposta_e_file(self):
        _tok, testa = self.entra()
        voce = {"versione": V, "byte": len(DATI), "sha256": "a" * 64}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, NOME)
            p.write_bytes(DATI)
            with patch.object(aggiorna_app, "nuova", lambda v: voce if v == "1.8.0-beta.37" else None), patch.object(aggiorna_app, "pacchetto", lambda: str(p)):
                self.assertEqual(self.chiedi("GET", "/api/app?versione=1.8.0-beta.37", **testa)[:2], (200, {"nuova": voce}))
                self.assertEqual(self.chiedi("GET", "/api/app", **testa)[:2], (200, {"nuova": None}))
                stato, dati, h = self.chiedi("GET", "/api/app_pacchetto", **testa)
                self.assertEqual((stato, dati, h["Content-Type"]), (200, DATI, "application/vnd.android.package-archive"))
        for guasto in (lambda: None, lambda: (_ for _ in ()).throw(OSError("rete"))):
            with patch.object(aggiorna_app, "pacchetto", guasto):
                self.assertEqual(self.chiedi("GET", "/api/app_pacchetto", **testa)[0], 503)


for _n in [n for n in dir(prove_app_tv.Accesso) if n.startswith("test_") and n not in Server.__dict__]:
    setattr(Server, _n, None)   # only the server is shared: its own tests run in their file


def load_tests(loader, _standard, _modello):
    return unittest.TestSuite(loader.loadTestsFromTestCase(c) for c in (Pacchetto, PacchettoTV, Server))


if __name__ == "__main__":
    unittest.main()
