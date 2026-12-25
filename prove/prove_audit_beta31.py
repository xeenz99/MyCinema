"""Defects found by the audit after beta.31: each test failed before its correction."""
import builtins
import io
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from core import conversione, da_vedere, impostazioni, media, player, pulizia_visti, riprese, scarico_iphone, ui_web, visioni, visti
from prove.prove_difetti_beta27 import Base
from prove.prove_riprese import Preparazione

EP = {"tipo": "episodio", "serie": "Dark", "stagione": 1, "episodio": 1, "titolo": "", "percorso": ""}


def punto(n, pos=300, quando=None):
    return {"tipo": "film", "titolo": f"Film {n}", "anno": 2000 + n, "percorso": "", "posizione_s": pos, "durata_s": 6000, "quando": quando or time.time()}


def bloccato(nome):
    """Another program (antivirus, backup) holds the file: Windows refuses to open it."""
    vero = builtins.open

    def apri(f, *a, **k):
        if str(f).endswith(nome) and (not a or "r" in a[0]) and "w" not in str(k.get("mode", "")):
            raise PermissionError(13, "in uso", str(f))
        return vero(f, *a, **k)
    return patch.object(builtins, "open", apri)


class RegistriBloccati(Base):
    def test_un_file_bloccato_non_cancella_i_punti(self):
        riprese.registra([punto(n) for n in range(20)], "TV")
        riprese._letto = (None, None, {})   # MyCinema restarted, or the file changed
        with bloccato("riprese.json"), self.assertRaises(OSError):   # the device keeps its point and sends it again
            riprese.registra([punto(30)], "TV")
        self.assertEqual(len(riprese.tutte()), 20)
        self.assertEqual(len(riprese.registra([punto(30)], "TV")), 1)
        self.assertEqual(len(riprese.tutte()), 21)

    def test_un_blocco_non_resta_in_memoria(self):
        riprese.registra([punto(1)], "TV")
        riprese._letto = (None, None, {})
        with bloccato("riprese.json"):
            riprese.tutte()
        self.assertEqual(len(riprese.tutte()), 1)

    def test_file_rovinato_vale_la_copia_di_prima(self):
        riprese.registra([punto(n) for n in range(5)], "TV")
        riprese.registra([punto(6)], "TV")
        Path(riprese._file()).write_text("{", encoding="utf-8")
        with self.assertLogs(level="ERROR"):
            self.assertEqual(len(riprese.tutte()), 5)

    def test_lo_storico_bloccato_resta(self):
        visioni._letto = None
        self.addCleanup(setattr, visioni, "_letto", None)
        riprese.registra([dict(punto(1), quando=time.time() - 100)], "TV")
        riprese.registra([punto(1, 400)], "TV")
        visioni.salva()
        prima = Path(visioni._file()).read_text(encoding="utf-8")
        self.assertIn("Film 1", prima)
        visioni._letto = None
        with bloccato("visioni.json"):
            riprese.registra([punto(2)], "TV")   # the resume point is kept anyway
        self.assertEqual(Path(visioni._file()).read_text(encoding="utf-8"), prima)
        self.assertEqual(len(riprese.tutte()), 2)


class StessoTitolo(Base):
    """Dune (1984) and Dune (2021)."""
    def setUp(self):
        super().setUp()
        self.file = {}
        for anno in (1984, 2021):
            self.file[anno] = self.film_dir / f"Dune ({anno}).mkv"
            self.file[anno].write_bytes(b"x" * 100)
        self.archivio.film = [("Dune", a, str(p)) for a, p in self.file.items()]
        self.archivio.dopo_segna = lambda: None

    def visto(self, anno):
        return visti.film_visto(visti.carica(), "Dune", anno)

    def test_ognuno_ha_il_suo_segno(self):
        visti.segna_film("Dune", True, 1984)
        self.assertEqual((self.visto(1984), self.visto(2021)), (True, False))
        visti.segna_film("Dune", True, 2021)
        self.assertEqual((self.visto(1984), self.visto(2021)), (True, True))
        visti.segna_film("Dune", False, 1984)
        self.assertEqual((self.visto(1984), self.visto(2021)), (False, True))
        visti.segna_film("Dune", True, 1984)
        visti.segna_film("Dune", False, 2021)
        self.assertEqual((self.visto(1984), self.visto(2021)), (True, False))
        visti.carica(rigorosa=True)

    def test_anno_sconosciuto_o_vicino_e_lo_stesso_film(self):
        visti.segna_film("Dune", True, 2021)
        self.assertTrue(visti.film_visto(visti.carica(), "Dune"))
        self.assertTrue(self.visto(2020))      # release dates differ by country
        self.assertTrue(self.visto("2021"))
        visti.segna_film("Dune", False, 2020)
        self.assertFalse(self.visto(2021))

    def test_le_schede_mostrano_il_segno_giusto(self):
        visti.segna_film("Dune", True, 1984)
        self.assertEqual([self.dati._film_breve("Dune", a, str(p), {}, visti.carica())["visto"] for a, p in self.file.items()], [True, False])

    def test_un_giro_di_punti_li_segna_tutti(self):
        visti.segna_film("Dune", True, 1984)
        ora = time.time()
        voci = [{"film": self.dati._id_film("Dune", 2021), "pos": 5990, "durata": 6000, "quando": ora, "finito": True}]
        self.dati.posizioni({"adesso": ora, "dispositivo": "TV", "voci": voci})
        self.assertTrue(self.visto(2021))

    def test_ripresa_del_secondo_dopo_il_reset_del_primo(self):
        visti.segna_film("Dune", True, 1984)
        visti.segna_film("Dune", True, 2021)
        visti.segna_film("Dune", False, 2021)
        voce = {"tipo": "film", "titolo": "Dune", "anno": 2021, "ultima_visione": "2020-01-01T00:00:00+00:00"}
        d = visti.carica()
        d["revisione_storico"] = 1
        self.assertFalse(visti.ripresa_ammessa(voce, d))   # older than the mark removed by hand

    def test_la_pulizia_propone_solo_quello_visto(self):
        visti.segna_film("Dune", True, 1984)
        with patch.object(media, "libreria", return_value=({}, self.archivio.film)), patch.object(pulizia_visti, "dai_lettori", return_value={}):
            self.assertEqual([c["titolo"] for c in pulizia_visti.candidati(str(self.film_dir))], ["Dune (1984)"])

    def test_la_lista_aspetta_il_film_giusto(self):
        da_vedere.aggiungi({"tipo": "film", "nome": "Dune", "anno": "2021"})
        self.assertEqual(da_vedere.arrivati([], [("Dune", 1984, "a.mkv")]), [])
        self.assertEqual(len(da_vedere.arrivati([], [("Dune", 2021, "b.mkv")])), 1)


    def test_i_consigli_contano_solo_quello_visto(self):
        visti.segna_film("Dune", True, 1984)
        for n, (anno, p) in enumerate(self.file.items()):
            media.analizza_libreria.film_info[str(p)] = {"id": n, "titolo": "Dune", "anno": anno}
        with patch.object(media.tmdb, "attivo", return_value=True), patch.object(media.tmdb, "in_parallelo"), patch.object(media.tmdb, "salva_cache"), \
                patch.object(media.tmdb, "aggiungi_altro"), patch.object(media.tmdb, "consigli_pesati") as consigli:
            media.consigliati_divisi([])
        self.assertEqual({x["id"]: x["visto"] for x in consigli.call_args[0][0]}, {0: True, 1: False})

    def test_quello_online_non_apre_l_altro(self):
        self.archivio.film = self.archivio.film[:1]
        media.analizza_libreria.film_info[str(self.file[1984])] = {"id": 841, "titolo": "Dune"}
        mio = self.pagine._miei()
        self.assertIsNotNone(mio("film", 841, "Dune"))
        self.assertIsNone(mio("film", 438631, "Dune"))


class PuntiCheNonSiPerdono(Preparazione):
    """Owner, 25 Dec 00:27: what else can lose the point reached on the devices."""
    def posizioni(self, **v):
        ora = time.time()
        return self.dati.posizioni({"adesso": ora, "dispositivo": "TV", "voci": [dict({"film": self.id, "pos": 3000, "durata": 6000, "quando": ora - 1}, **v)]})

    def continua(self):
        return {v["titolo"]: v["posizione_s"] for v in visti.voci_continua(self.dati._attivita())}

    def visto(self):
        return visti.film_visto(visti.carica(), "Prova", 2020)

    def test_pc_appena_partito_non_lo_butta(self):
        film, self.archivio.film, self.archivio.analisi = self.archivio.film, [], None
        with self.assertRaises(ui_web.NonAncora):   # the devices keep it and send it again
            self.posizioni()
        self.archivio.film, self.archivio.analisi = film, []
        self.posizioni()
        self.assertEqual(self.continua(), {"Prova": 3000})

    def test_orologio_del_pc_nel_futuro(self):
        with patch("time.time", return_value=time.time() + 365 * 86400):
            self.posizioni()
        self.posizioni(pos=4000)
        self.assertEqual(self.continua(), {"Prova": 4000})

    def test_un_quarto_d_ora_prima_non_e_finito(self):
        self.posizioni(pos=7670, durata=8475, finito=True)   # 90.5%, said by an app of beta.31
        self.assertEqual((self.visto(), self.continua()), (False, {"Prova": 7670}))
        with patch("core.segmenti.noti", return_value=[{"tipo": "coda", "inizio": 8100, "fine": 8400}]):
            self.posizioni(pos=8000, durata=8475, quando=time.time() + 1)
            self.assertFalse(self.visto())
            time.sleep(.01)
            self.posizioni(pos=8110, durata=8475, quando=time.time() + 2)
        self.assertTrue(self.visto())

    def test_segnato_a_mano_e_poi_riguardato(self):
        for revisione in (0, 1):
            with self.subTest(revisione):
                visti.segna_film("Prova", True, 2020)
                d = visti.carica()
                if revisione:
                    d["revisione_storico"] = 1
                time.sleep(.01)
                self.posizioni(pos=2000 + revisione, quando=time.time())
                self.assertEqual([visti.ripresa_ammessa(v, d) for v in self.dati._attivita()["continua"]], [True])

    def test_un_guasto_dopo_il_salvataggio_si_completa(self):
        """The point was written but the mark failed: the same message sent again must finish the work."""
        quando = time.time() - 5
        with patch.object(visti, "segna_film", side_effect=OSError), self.assertRaises(OSError):
            self.posizioni(pos=6000, quando=quando, **{"finito": True})
        self.assertFalse(self.visto())
        ora = time.time()
        with patch("time.time", return_value=ora):
            voce = riprese.tutte()[next(iter(riprese.tutte()))]
            self.dati.posizioni({"adesso": ora, "dispositivo": "TV", "voci": [{"film": self.id, "pos": 6000, "durata": 6000, "quando": voce["quando"], "finito": True}]})
        self.assertTrue(self.visto())


class Sessioni(Base):
    def setUp(self):
        super().setUp()
        self.server = ui_web.Server(self.app)

    def scadenza(self):
        return next(iter(impostazioni.carica()["web_sessioni"].values()))["scadenza"]

    def test_chi_usa_l_app_non_rimette_il_pin(self):
        tok, inizio = self.server._nuova_sessione("Telefono"), time.time()
        with patch.object(ui_web.time, "time", return_value=inizio + 20 * 86400):
            self.assertTrue(self.server._gettone_ok(tok))
        with patch.object(ui_web.time, "time", return_value=inizio + 45 * 86400):
            self.assertTrue(self.server._gettone_ok(tok))
        with patch.object(ui_web.time, "time", return_value=inizio + 80 * 86400):   # 30 days without using it
            self.assertFalse(self.server._gettone_ok(tok))

    def test_si_scrive_al_massimo_una_volta_al_giorno(self):
        tok = self.server._nuova_sessione("Telefono")
        self.server._gettone_ok(tok)   # the first time its own settings are written
        with patch.object(impostazioni, "aggiorna_sessioni_web") as scrivi:
            for _ in range(5):
                self.assertTrue(self.server._gettone_ok(tok))
        scrivi.assert_not_called()

    def test_la_tv_resta_un_anno(self):
        tok, inizio = self.server._nuova_sessione("TV", "tv", 365), time.time()
        with patch.object(ui_web.time, "time", return_value=inizio + 200 * 86400):
            self.assertTrue(self.server._gettone_ok(tok))
        self.assertGreater(self.scadenza(), inizio + 560 * 86400)

    def test_un_gettone_sbagliato_non_rinnova(self):
        self.server._nuova_sessione("Telefono")
        prima = self.scadenza()
        with patch.object(ui_web.time, "time", return_value=time.time() + 5 * 86400):
            self.assertFalse(self.server._gettone_ok("x" * 40))
        self.assertEqual(self.scadenza(), prima)


class OgnunoLeSue(Base):
    """Each TV and phone keeps its own player settings (owner decision, 24 Dec 23:43)."""
    def setUp(self):
        super().setUp()
        self.server = ui_web.Server(self.app)
        self.addCleanup(impostazioni.dispositivo.set, "")
        impostazioni.imposta("salto_s", 30)
        self.tv, self.telefono = self.server._nuova_sessione("TV", "tv", 365), self.server._nuova_sessione("Telefono")

    def da(self, tok, **scelte):
        impostazioni.dispositivo.set("")
        self.assertTrue(tok is None or self.server._gettone_ok(tok))
        for k, v in scelte.items():
            self.assertTrue(self.pagine.fai({"azione": "imposta", "chiave": k, "valore": v, **({"_remoto": True} if tok else {})})["ok"])
        return impostazioni.comandi_player()

    def test_la_scelta_di_uno_non_cambia_gli_altri(self):
        self.assertEqual([self.da(t)["salto"] for t in (self.tv, self.telefono)], [30, 30])   # they start like the PC
        self.assertEqual(self.da(self.tv, salta_sigle=True, salto_s=5), {"salto": 5, "prossimo_dopo": 10, "salta_sigle": True, "torna_indietro": True})
        self.da(None, salto_s=15, prossimo_dopo=0)
        self.assertEqual(self.da(self.telefono), {"salto": 30, "prossimo_dopo": 10, "salta_sigle": False, "torna_indietro": True})
        self.assertEqual(self.da(None), {"salto": 15, "prossimo_dopo": 0, "salta_sigle": False, "torna_indietro": True})
        self.assertEqual(self.da(self.tv)["salto"], 5)

    def test_valori_sbagliati_rifiutati(self):
        self.assertTrue(self.server._gettone_ok(self.tv))
        self.assertFalse(self.pagine.fai({"azione": "imposta", "chiave": "salto_s", "valore": 7, "_remoto": True})["ok"])

    def test_i_sottotitoli_seguono_chi_guarda(self):
        self.da(self.tv, sottotitoli_extra=0)
        battute = [(1.0, 2.0, "Ciao"), (9.0, 10.0, "Fine")]
        self.assertEqual(conversione.Conversione._con_calma(battute), battute)
        self.da(self.telefono)
        self.assertEqual(conversione.Conversione._con_calma(battute)[0][1], 3.0)

    def test_il_biglietto_dice_di_chi_e(self):
        self.assertEqual(len({self.server.tv.di_chi(self.server.biglietto_tv(t), self.server._impronte_valide()) for t in (self.tv, self.telefono)}), 2)
        self.assertEqual(self.server.tv.di_chi("x", self.server._impronte_valide()), "")


class Piccoli(Base):
    def test_dopo_uno_speciale_non_si_torna_al_primo_episodio(self):
        dati = SimpleNamespace(_trova_serie=lambda _: {"locale": {0: {1: "a.mkv", 2: "b.mkv"}, 1: {1: "c.mkv"}}})
        self.assertEqual(player.GestorePlayer._next(dati, "x", 0, 1)["ep"], 2)
        self.assertIsNone(player.GestorePlayer._next(dati, "x", 0, 2))

    def test_bande_non_riuscite_si_riprovano(self):
        p = self.film_dir / "a.mkv"
        p.write_bytes(b"x")
        info = {"video": {"larghezza": 1920, "altezza": 1080}, "durata": 100}
        conversione._bande.clear()
        with patch.object(conversione.controllo_file, "_strumento", return_value="ffmpeg"):
            with patch.object(conversione.subprocess, "run", side_effect=OSError):
                self.assertEqual(conversione.bande(str(p), info), (0, 0, 0, 0))
            buono = SimpleNamespace(stderr="crop=1920:800:0:140", returncode=0)
            with patch.object(conversione.subprocess, "run", return_value=buono):
                self.assertEqual(conversione.bande(str(p), info), (0, 140, 0, 140))

    def test_copia_hevc_non_riuscita(self):
        """The first pieces of a copied HEVC video fail: before anything was sent the PC converts, later the player opens it again."""
        def lavoro(testa):
            c = conversione.Conversione.__new__(conversione.Conversione)
            c.registro, c.modi, c.piano, c.mp4, c.testa = io.BytesIO(b"guasto"), ["copia", "libx264"], {"copia_video": True}, True, testa
            return c
        prima = lavoro(None)
        prima._fallito()
        self.assertEqual((prima.mp4, prima.modi, prima.piano["copia_video"]), (False, ["libx264"], False))
        with self.assertRaises(conversione.ErroreConversione):
            lavoro(b"inizio")._fallito()

    def test_la_copia_resta_finche_un_telefono_la_prende(self):
        s = scarico_iphone.Scarichi()
        l = scarico_iphone.Lavoro("film.mkv", {})
        l.file, l.preso, l.usato = "pronto.mp4", True, time.monotonic() - 2 * scarico_iphone.DOPO
        l.finito.set()
        s.lavori["k"] = l
        fine = s.usa("pronto.mp4")
        s._giro()
        self.assertIn("k", s.lavori)
        fine()
        l.usato -= 2 * scarico_iphone.DOPO
        s._giro()
        self.assertNotIn("k", s.lavori)

    def test_dati_di_tipo_sbagliato_sono_un_errore_di_chi_chiede(self):
        self.assertTrue(issubclass(ui_web.RichiestaSbagliata, ValueError))
        server = ui_web.Server(self.app)
        for percorso, corpo in (("/api/visto", {"serie": {"a": 1}, "st": 1, "ep": 1}), ("/api/posizioni", {"voci": -1}), ("/api/segmenti", {"serie": "x", "ep": "../x"}), ("/api/arrivato", {"serie": [1]})):
            with self.subTest(percorso), self.assertRaises(ui_web.RichiestaSbagliata):
                server.azione(percorso, corpo)


if __name__ == "__main__":
    unittest.main()
