"""What MyCinema now does by itself: viewing history, devices with MyCinema open, profiles, copy from Jellyfin and the switch."""
import shutil
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import android, autonomia, dispositivi, impostazioni, profili, riprese, segmenti, sonno, streaming, visioni  # noqa: E402

FILM = {"tipo": "film", "titolo": "Dune", "anno": 2021, "percorso": ""}
EP = {"tipo": "episodio", "serie": "Dark", "stagione": 1, "episodio": 2, "titolo": "", "percorso": ""}


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.imp = {}
        for p in (patch.object(android, "cartella_dati", lambda: str(self.dir)), patch.object(visioni, "_letto", None), patch.object(riprese, "_letto", (None, None, {})),
                  patch.object(segmenti, "_letti", None), patch.object(dispositivi, "_aperti", {}),
                  patch.object(impostazioni, "carica", lambda: dict(self.imp)), patch.object(impostazioni, "imposta", self.imp.__setitem__)):
            p.start()
            self.addCleanup(p.stop)

    def guarda(self, voce, punti, chi="TV", da=None):
        """punti: [(seconds passed, position)]"""
        da = da or time.time() - 10
        for passati, pos in punti:
            riprese.registra([dict(voce, posizione_s=pos, durata_s=9000, quando=da + passati)], chi)


class Storico(Base):
    def test_tempo_vero(self):
        da = time.time()
        self.guarda(FILM, [(0, 100), (10, 110), (20, 120), (30, 2000), (40, 2010), (640, 2010), (650, 2020)], da=da)   # a jump and a pause
        r = visioni.riproduzione()
        self.assertAlmostEqual(r["secondi_totali"], 40, delta=1)
        self.assertEqual(len(visioni._dati()["sessioni"]), 1)

    def test_telefono_senza_rete_e_segni_a_mano(self):
        self.guarda(FILM, [(0, 3000)], "Telefono", time.time() - 7200)
        riprese.dimentica([EP], True)
        riprese.registra([dict(EP, posizione_s=500, durata_s=2500, quando=time.time())], "Jellyfin")
        self.assertAlmostEqual(visioni.riproduzione()["secondi_totali"], 3000)

    def test_recupera_i_film_guardati_prima(self):
        with patch.object(visioni, "aggiungi"), patch.object(visioni, "recupera"):   # the version without this register
            self.guarda(FILM, [(0, 5000)], "TV", time.time() - 90000)
            self.guarda(EP, [(0, 900)], "a mano", time.time() - 80000)
        self.assertIsNone(visioni.riproduzione())
        riprese.registra([])
        riprese.registra([])
        r = visioni.riproduzione()
        self.assertEqual((r["secondi_totali"], [c[1] for c in r["cronologia"]]), (5000, ["Dune"]))

    def test_importa_senza_doppioni(self):
        self.guarda(FILM, [(0, 10), (100, 110)], "MyCinema", time.time() - 200)
        adesso = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 190))
        righe = [("2025-03-01 21:00:00.1234567", "Dark - s01e01 - Segreti", "Episode", "TV salotto", 3000, "Jellyfin Tizen"),
                 (adesso, "Dune", "Movie", "PC", 100, "MyCinema"), ("rotta", "X", "Movie", "", 10, ""), ("2025-03-02 21:00:00", "Y", "Movie", "", None, "")]
        self.assertEqual((visioni.importa(righe), visioni.importa(righe)), (1, 0))
        r = visioni.riproduzione()
        self.assertEqual(dict(r["serie"])["Dark"], 50)
        self.assertEqual(r["giorni"][0][0], "2025-03-01")

    def test_registro_rovinato(self):
        Path(visioni._file()).parent.mkdir(parents=True, exist_ok=True)
        Path(visioni._file()).write_text("{", encoding="utf-8")
        self.guarda(FILM, [(0, 10), (5, 15)])
        visioni.salva()
        self.assertTrue(Path(visioni._file() + ".rovinato").exists())


class Dispositivi(Base):
    def apri(self, ident="tv-12345", video=None, app="MyCinema per TV", **k):
        return dispositivi.ascolta(ident, "TV", app, video, 0, **k)

    def test_ordine_arriva_subito(self):
        fuori = []
        t = threading.Thread(target=lambda: fuori.extend(dispositivi.ascolta("tv-12345", "TV", "MyCinema per TV", None, 10)))
        inizio = time.monotonic()
        t.start()
        while not dispositivi.elenco():
            time.sleep(.01)
        dispositivi.guarda("tv-12345", {"serie": "s1", "st": 1, "ep": 2, "altro": "no"}, nome="Dark · S01E02")
        t.join(3)
        self.assertLess(time.monotonic() - inizio, 2)
        self.assertEqual(fuori, [{"ordine": "guarda", "serie": "s1", "st": 1, "ep": 2, "nome": "Dark · S01E02"}])

    def test_richiesta_nuova_chiude_quella_vecchia(self):
        t = threading.Thread(target=dispositivi.ascolta, args=("tv-12345", "TV", "", None, 15))
        t.start()
        time.sleep(.1)
        self.apri()
        t.join(1.5)
        self.assertFalse(t.is_alive())

    def test_rifiuta(self):
        for ident in ("", "x", None, "../../etc", "a" * 80):
            with self.assertRaises(ValueError):
                self.apri(ident)
        with self.assertRaises(RuntimeError):
            dispositivi.guarda("assente-1", {"film": "x"})
        self.apri(video={"film": "a", "serie": "b", "st": 1, "ep": 1})
        self.assertIsNone(dispositivi.elenco()[0]["video"])

    def test_scelte_dei_player(self):
        from types import SimpleNamespace
        from core.ui_web_pagine import Pagine
        p = SimpleNamespace(app=SimpleNamespace())
        prova = lambda k, v: Pagine.a_imposta(p, {"chiave": k, "valore": v})["ok"]   # noqa: E731
        self.assertEqual(impostazioni.comandi_player(), {"salto": 10, "prossimo_dopo": 10, "salta_sigle": False})
        self.assertTrue(all((prova("salto_s", "30"), prova("prossimo_dopo", "0"), prova("salta_sigle", True), prova("barra_1", "raccolta"), prova("barra_2", ""))))
        self.assertEqual(impostazioni.comandi_player(), {"salto": 30, "prossimo_dopo": 0, "salta_sigle": True})
        self.assertEqual((impostazioni.carica()["barra_1"], impostazioni.carica()["barra_2"]), ("raccolta", ""))
        for k, v in (("salto_s", "7"), ("salto_s", None), ("prossimo_dopo", "-1"), ("sonno_attesa_s", "1"), ("auto_cancella_dopo", "0"), ("barra_1", "home"), ("barra_2", "<b>")):
            self.assertFalse(prova(k, v), (k, v))

    def test_riquadro_in_visione(self):
        from core.ui_web import _in_breve
        self.apri("tv-12345", {"film": "a/b 1", "pos": 1800, "durata": 7200, "pausa": True})
        d = dispositivi.elenco()[0]
        r = _in_breve({"titolo": "A", "nome": "TV", "sessione": "mc:tv-12345", "video": d["video"]})
        self.assertEqual(r, {"titolo": "A", "dove": "TV", "sessione": "mc:tv-12345", "pausa": True, "mancano": 90, "pct": 25, "vai": "#/film/a%2Fb%201"})
        self.assertEqual(_in_breve({"titolo": "A", "nome": "TV"}), {"titolo": "A", "dove": "TV", "sessione": "", "pausa": False, "mancano": 0, "pct": 0, "vai": ""})
        self.assertEqual(_in_breve({"titolo": "A", "nome": "TV", "video": {"serie": "s1", "st": 1, "ep": 2}})["vai"], "#/serie/s1")

    def test_sposta(self):
        self.apri("tv-12345", {"film": "f1", "pos": 500, "durata": 9000, "pausa": True})
        self.apri("tel-1234")
        dispositivi.sposta("tv-12345", "tel-1234")
        self.assertEqual(self.apri("tel-1234"), [{"ordine": "guarda", "film": "f1", "posizione": 497.0}])
        self.assertEqual(self.apri("tv-12345"), [{"ordine": "ferma"}])
        with self.assertRaises(RuntimeError):
            dispositivi.sposta("tv-12345", "tel-1234")   # nothing is playing there any more

    def test_sonno_dalla_tv(self):
        def giro(ep, pos, t, **k):
            self.apri(video={"serie": "s1", "st": 1, "ep": ep, "pos": pos, "durata": 2400, "pausa": False}, **k)
            voce = lambda v: dict(EP, episodio=v["ep"])   # noqa: E731
            return guardiano.controlla(sonno.sessioni_nostre(dispositivi.elenco(), voce), t)
        guardiano = sonno.Guardiano()
        impostazioni.imposta("sonno_quando", "sempre")
        giro(1, 2380, 1000)
        self.assertEqual(giro(2, 5, 1030)[0][0], "chiedi")
        giro(2, 25, 1050, sveglio=True)
        self.assertEqual(giro(2, 115, 1140), [])   # answered: nothing happens
        giro(2, 2380, 3405)
        self.assertEqual(giro(3, 5, 3430)[0][0], "chiedi")
        tipo, sid, seg = giro(3, 85, 3510)[0]
        self.assertEqual((tipo, sid, sonno.nostro(seg), sonno.titolo_di(seg["item"])["ep"]), ("pausa", "mc:tv-12345", True, 2))
        self.apri(app="MyCinema web")
        self.assertEqual(sonno.sessioni_nostre(dispositivi.elenco(), lambda v: EP), [])


class Passaggio(Base):
    def test_interruttore(self):
        with patch.object(streaming.credenziali, "carica", lambda _: {"token": "t"}):
            self.assertTrue(streaming.token_disponibile())
            self.imp["senza_jellyfin"] = True
            with patch.object(streaming.urllib.request, "urlopen", side_effect=AssertionError("Jellyfin called")):
                self.assertFalse(streaming.token_disponibile())
                self.assertIsNone(streaming.token_attivo())
                self.assertIsNone(streaming.in_esecuzione())
                self.assertIsNone(streaming.attivita_jellyfin())
            self.assertEqual(streaming.credenziali.carica("x"), {"token": "t"})   # going back stays possible

    def test_profilo_locale(self):
        voce = profili.crea_locale("  Sara ")
        self.assertEqual((voce["nome"], voce["jellyfin_id"]), ("Sara", None))
        for nome in ("sara", "", "   "):
            with self.assertRaises(ValueError):
                profili.crea_locale(nome)
        profili.imposta_attivo(voce["id"])
        self.assertIn(voce["id"], visioni._file())

    def test_copia(self):
        file = self.dir / "Dark" / "S01" / "e.mkv"
        file.parent.mkdir(parents=True)
        file.write_bytes(b"x")
        attivita = {"visti": [{"tipo": "film"}], "continua": [dict(FILM, ultima_visione="2026-12-01T20:00:00Z", posizione_s=600, durata_s=9000), dict(EP, ultima_visione=None, posizione_s=90)]}
        segni = [{"tipo": "sigla", "inizio": 5, "fine": 60}]
        with patch.object(streaming, "token_disponibile", lambda: True), patch.object(streaming, "token_attivo", lambda: "t"), patch.object(streaming, "attivita_jellyfin", lambda **k: attivita), \
                patch.object(streaming, "_id_di", lambda v: "id"), patch.object(autonomia, "righe_visioni", lambda: [("2025-03-01 21:00:00", "Dune", "Movie", "TV", 3000, "x")]), \
                patch("core.visti.unisci_jellyfin"):
            esiti = [autonomia.copia([{"nome": "Dark", "locale": {1: {1: str(file)}}}], [], lambda i, t: segni, lambda t: None) for _ in range(2)]
            self.assertEqual(esiti, [{"visti": 1, "riprese": 1, "visioni": 1, "sigle": 1}, {"visti": 1, "riprese": 0, "visioni": 0, "sigle": 0}])
            self.assertEqual(riprese.di(FILM)["posizione_s"], 600)
            self.assertEqual(segmenti.noti(str(file)), segni)
            with patch.object(streaming, "attivita_jellyfin", lambda **k: None), self.assertRaises(RuntimeError):
                autonomia.copia([], [], None, lambda t: None)


if __name__ == "__main__":
    unittest.main()
