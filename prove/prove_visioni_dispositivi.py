"""Viewing history, devices with MyCinema open, profiles."""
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
from core import android, dispositivi, impostazioni, profili, riprese, segmenti, sonno, visioni  # noqa: E402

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

    def test_native_conversion_ping_preserves_actual_viewing_and_fallback(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from core.player import GestorePlayer
        from core.ui_web import Dati
        d = SimpleNamespace(_voce_ripresa=lambda _: FILM, _coda_di=lambda *a: 0,
                            _dopo_visione=Mock())
        with patch("core.player.threading.Thread"):
            player = GestorePlayer(al_punto=lambda *a: Dati.annota_punto(d, *a))
        self.addCleanup(player.chiudi_tutte)
        sid = "a" * 32
        player.sessions[sid] = {"lavoro": Mock(), "titolo": {"film": "x"}, "durata": 9000,
                                "dal_pc": False, "last": time.monotonic(), "in_visione": time.monotonic(),
                                "contesto_profilo": profili.contesto_attivo()}
        da = time.time() - 1000
        # The ping and the TV's own report arrive interleaved throughout the film.
        for n in range(5):
            pos = n * 10
            with patch("core.riprese.time.time", return_value=da + pos):
                player.ping(sid, pos, sequenza=n + 1)
            with patch("core.riprese.time.time", return_value=da + pos + .1):
                riprese.registra([dict(FILM, posizione_s=pos, durata_s=9000, quando=da + pos + .1)], "TV Samsung")
        self.assertAlmostEqual(visioni.riproduzione()["secondi_totali"], 40, delta=1)
        self.assertEqual(riprese.di(FILM)["dispositivo"], "TV Samsung")
        self.assertFalse(riprese.di(FILM).get("fallback_nativo"))
        # When the native reports disappear, server pings still retain the resume point.
        with patch("core.riprese.time.time", return_value=da + 90):
            player.ping(sid, 90, sequenza=6)
        self.assertEqual(riprese.di(FILM)["posizione_s"], 90)
        self.assertTrue(riprese.di(FILM)["fallback_nativo"])
        self.assertAlmostEqual(visioni.riproduzione()["secondi_totali"], 40, delta=1)
        with patch("core.riprese.time.time", return_value=da + 100):
            player.ping(sid, 100, sequenza=7)
        self.assertAlmostEqual(visioni.riproduzione()["secondi_totali"], 50, delta=1)
        # Reconnection must not count the same interval again, and the next ping cannot replace it.
        with patch("core.riprese.time.time", return_value=da + 100.1):
            riprese.registra([dict(FILM, posizione_s=100, durata_s=9000, quando=da + 100.1)], "TV Samsung")
        with patch("core.riprese.time.time", return_value=da + 110):
            player.ping(sid, 110, sequenza=8)
        with patch("core.riprese.time.time", return_value=da + 110.1):
            riprese.registra([dict(FILM, posizione_s=110, durata_s=9000, quando=da + 110.1)], "TV Samsung")
        self.assertAlmostEqual(visioni.riproduzione()["secondi_totali"], 60, delta=1)
        self.assertEqual(riprese.di(FILM)["posizione_s"], 110)
        self.assertEqual(riprese.di(FILM)["dispositivo"], "TV Samsung")
        self.assertFalse(visioni.guardato_davvero("Dune", 9000, 2021))
        d._dopo_visione.assert_not_called()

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

    def test_registro_rovinato(self):
        Path(visioni._file()).parent.mkdir(parents=True, exist_ok=True)
        Path(visioni._file()).write_text("{", encoding="utf-8")
        self.guarda(FILM, [(0, 10), (5, 15)])
        visioni.salva()
        self.assertTrue(Path(visioni._file() + ".rovinato").exists())


class Dispositivi(Base):
    def apri(self, ident="tv-12345", video=None, app="MyCinema per TV", **k):
        return dispositivi.ascolta(ident, "TV", app, video, 0, **k)

    def test_elenco_esclude_solo_il_dispositivo_richiedente(self):
        from core.ui_web import Server
        self.apri("tv-12345")
        self.apri("tv-67890")
        self.apri("tel-12345", app="MyCinema per Android")
        server = Server.__new__(Server)
        tutti = server.dispositivi()["dispositivi"]
        self.assertEqual({d["sessione"] for d in tutti}, {"mc:tv-12345", "mc:tv-67890", "mc:tel-12345"})
        altri = server.dispositivi("tv-12345")["dispositivi"]
        self.assertEqual({d["sessione"] for d in altri}, {"mc:tv-67890", "mc:tel-12345"})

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
        self.assertEqual(impostazioni.comandi_player(), {"salto": 10, "prossimo_dopo": 10, "salta_sigle": False, "torna_indietro": True})
        self.assertTrue(all((prova("salto_s", "30"), prova("prossimo_dopo", "0"), prova("salta_sigle", True), prova("barra_1", "raccolta"), prova("barra_2", ""))))
        self.assertEqual(impostazioni.comandi_player(), {"salto": 30, "prossimo_dopo": 0, "salta_sigle": True, "torna_indietro": True})
        self.assertEqual((impostazioni.carica()["barra_1"], impostazioni.carica()["barra_2"]), ("raccolta", ""))
        for k, v in (("salto_s", "7"), ("salto_s", None), ("prossimo_dopo", "-1"), ("sonno_attesa_s", "1"), ("auto_cancella_dopo", "0"), ("barra_1", "home"), ("barra_2", "<b>")):
            self.assertFalse(prova(k, v), (k, v))

    def test_riquadro_in_visione(self):
        from core.ui_web import _in_breve
        self.apri("tv-12345", {"film": "a/b 1", "pos": 1800, "durata": 7200, "pausa": True})
        d = dispositivi.elenco()[0]
        r = _in_breve({"titolo": "A", "nome": "TV", "sessione": "mc:tv-12345", "video": d["video"]})
        self.assertEqual(r, {"titolo": "A", "dove": "TV", "sessione": "mc:tv-12345", "pausa": True, "mancano": 90, "pct": 25, "pos": 1800, "durata": 7200, "prima": False, "dopo": False, "vai": "#/film/a%2Fb%201"})
        self.assertEqual(_in_breve({"titolo": "A", "nome": "TV"}), {"titolo": "A", "dove": "TV", "sessione": "", "pausa": False, "mancano": 0, "pct": 0, "pos": 0, "durata": 0, "prima": False, "dopo": False, "vai": ""})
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
        self.assertEqual((tipo, sid, sonno.titolo_di(seg["item"])["ep"]), ("pausa", "mc:tv-12345", 2))
        coda = lambda v, durata: 1900 if (v["episodio"], durata) == (3, 2400.0) else 0   # noqa: E731
        self.assertEqual(sonno.sessioni_nostre(dispositivi.elenco(), lambda v: dict(EP, episodio=v["ep"]), coda)[0]["NowPlayingItem"]["CodaS"], 1900)
        self.apri(app="MyCinema web")
        self.assertEqual(sonno.sessioni_nostre(dispositivi.elenco(), lambda v: EP), [])


class Passaggio(Base):

    def test_profilo_locale(self):
        voce = profili.crea("  Sara ")
        self.assertEqual(voce["nome"], "Sara")
        for nome in ("sara", "", "   "):
            with self.assertRaises(ValueError):
                profili.crea(nome)
        profili.imposta_attivo(voce["id"])
        self.assertIn(voce["id"], visioni._file())

if __name__ == "__main__":
    unittest.main()
