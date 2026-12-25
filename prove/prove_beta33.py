"""Beta.33: title search, PCs with a single disk, power off asked from a device."""
import io
import sys
import unittest
import urllib.error
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import altri_telefoni, backup, impostazioni, media, raccolta, spegnimento, tmdb  # noqa: E402
from prove.prove_riprese import ComandaDalPC  # noqa: E402
from prove.prove_sottotitoli_scaricati import Cartella  # noqa: E402

ULTRON = {"id": 99861, "title": "Avengers: Age of Ultron", "original_title": "Avengers: Age of Ultron", "release_date": "2015-04-22"}


def film(ident, titolo, anno, originale=None):
    return {"id": ident, "title": titolo, "original_title": originale or titolo, "release_date": f"{anno}-05-01"}


class TitoliQuasiUguali(Cartella):
    def cerca(self, titolo, anno, trovati):
        with patch.object(tmdb, "chiama", return_value={"results": trovati}):
            return tmdb.film_vicini(titolo, anno)

    def test_solo_un_articolo_e_nessun_altro_simile(self):
        """Owner, 25 Dec: «The Avengers - Age of Ultron (2015)» waited to be checked by hand."""
        altri = [film(5, "Ant-Man", 2015), film(6, "Avengers: Age of Ultron", 2014)]
        self.assertEqual(self.cerca("The Avengers - Age of Ultron", 2015, [ULTRON, *altri])[0]["id"], 99861)
        self.assertEqual(self.cerca("Il Signore degli Anelli", 2001, [film(1, "Signore degli Anelli", 2001)])[0]["id"], 1)

    def test_chiede_se_c_e_un_dubbio(self):
        casi = {"two with the same name": ("The Avengers Age of Ultron", 2015, [ULTRON, dict(ULTRON, id=2)]),
                "a longer title of that year": ("The Avengers Age of Ultron", 2015, [ULTRON, film(3, "Avengers: Age of Ultron Extended", 2015)]),
                "another number": ("The Guardians Vol 2", 2023, [film(4, "Guardians Vol. 3", 2023)]),
                "another word": ("The Dark Knight", 2008, [film(7, "The Dark Night", 2008)]),
                "another year": ("The Avengers Age of Ultron", 2016, [ULTRON]),
                "no year": ("The Avengers Age of Ultron", None, [ULTRON]), "only an article": ("The", 2015, [ULTRON]), "no answer": ("The Avengers Age of Ultron", 2015, [])}
        for perche, caso in casi.items():
            with self.subTest(perche):
                self.assertIsNone(self.cerca(*caso)[0])
        self.assertIn("«Guardians Vol. 3»", self.motivo("The Guardians Vol 2", 2023, casi["another number"][2]))

    def motivo(self, titolo, anno, trovati):
        with patch.object(tmdb, "chiama", return_value={"results": trovati}):
            return tmdb.motivo_film_incerto(titolo, anno, tmdb.film_vicini(titolo, anno)[1])

    def test_la_raccolta_lo_mette_a_posto_solo_se_dura_giusto(self):
        nome = "The Avengers - Age of Ultron (2015) BDRip 2160p HEVC HDR ITA DTS ENG TrueHD Atmos 7.1 ITA ENG AC3 PirateMKV.mkv"
        arrivi, libreria = self.dir / "Arrivi", self.dir / "Libreria"
        arrivi.mkdir()
        libreria.mkdir()
        (arrivi / nome).write_bytes(b"x")

        def chiama(percorso, **_):
            return {"results": [ULTRON]} if percorso == "/search/movie" else dict(ULTRON, runtime=141) if percorso == "/movie/99861" else {"titles": []}
        for durata, pronto in ((141, True), (150, True), (60, False), (None, False)):
            with self.subTest(durata=durata), patch.object(raccolta, "nuovi", return_value={str(arrivi): {nome: (1, str(arrivi / nome))}}), \
                    patch.object(raccolta, "stato", return_value={"storico": []}), patch.object(raccolta, "cartelle", return_value=[]), \
                    patch.object(raccolta.analisi_video, "durata_minuti", return_value=durata), patch.object(raccolta, "_valuta_sostituzione"), \
                    patch.object(tmdb, "attivo", return_value=True), patch.object(tmdb, "chiama", side_effect=chiama), patch.object(tmdb, "salva_cache"):
                pronti, dubbi = raccolta.esamina(str(libreria), app=SimpleNamespace(archivio_media=SimpleNamespace(analisi=[])))
                self.assertEqual((len(pronti), len(dubbi)), (int(pronto), int(not pronto)))
                self.assertEqual((pronti + dubbi)[0]["nuovo"], "Film/Avengers Age of Ultron (2015).mkv")
        # The rename of the library never guesses: there nobody compares the length.
        with patch.object(tmdb, "attivo", return_value=True), patch.object(tmdb, "chiama", side_effect=chiama), patch.object(tmdb, "salva_cache"):
            [v] = media.verifica_nomi(str(arrivi), [nome])
        self.assertEqual(v["stato"], media.CONTROLLARE)


class RispostePerse(Cartella):
    def setUp(self):
        super().setUp()
        impostazioni.imposta("tmdb_chiave", "k" * 32)
        self.pause = self.applica(patch.object(tmdb.time, "sleep"))
        self.applica(patch.object(tmdb, "_cache", side_effect=dict))   # nothing kept between the cases
        self.applica(patch.object(tmdb, "_FERMO_FINO", 0.0))

    def chiama(self, *esiti):
        def risposta(*_a, **_k):
            e = coda.pop(0)
            if isinstance(e, Exception):
                raise e
            return io.BytesIO(e)
        coda = list(esiti)
        with patch.object(tmdb.urllib.request, "urlopen", side_effect=risposta) as rete:
            return tmdb.chiama("/x"), rete.call_count

    def test_una_risposta_persa_non_ferma_un_film(self):
        guasto = urllib.error.HTTPError("u", 503, "x", {}, None)
        self.assertEqual(self.chiama(TimeoutError(), b'{"a": 1}'), ({"a": 1}, 2))
        self.assertEqual(self.chiama(guasto, guasto, b'{"a": 2}'), ({"a": 2}, 3))

    def test_senza_internet_non_insiste_a_ogni_richiesta(self):
        giu = [OSError("rete")] * 3
        self.assertEqual(self.chiama(*giu), (None, 3))
        self.assertEqual(self.chiama(*giu), (None, 1))


class UnDiscoSolo(Cartella):
    def test_beta_e_pulizia_con_un_disco_solo(self):
        """With one disk the beta was refused and the cleanup never ran, saying it only in the log."""
        import datetime as dt
        stesso = (r"C:\Backup", r"C:\Dati")
        with patch.object(backup.os.path, "splitdrive", side_effect=lambda p: (p[:2], p[2:])), patch.object(backup.os.path, "abspath", side_effect=lambda p: p):
            with patch.object(backup, "un_solo_disco", return_value=True):
                backup._valida_volume_backup_beta(*stesso)
            for esito in (False, None):
                with self.subTest(esito), patch.object(backup, "un_solo_disco", return_value=esito), self.assertRaises(RuntimeError):
                    backup._valida_volume_backup_beta(*stesso)
        recente, vecchio = (f"{dt.datetime.now() - dt.timedelta(days=g):%Y-%m-%d %H.%M.%S}" for g in (1, 9))
        for fisico, solo, ultimo, atteso in ((True, None, "", ""), (False, False, recente, "disco"), (None, None, recente, "disco"), (False, True, recente, ""), (False, True, vecchio, "backup"), (False, True, "", "backup")):
            impostazioni.imposta("backup_ultimo", ultimo)
            with self.subTest(fisico=fisico, solo=solo, ultimo=ultimo), patch.object(backup, "indipendenza_fisica", return_value=fisico), patch.object(backup, "un_solo_disco", return_value=solo):
                self.assertEqual(backup.ostacolo_pulizia(), atteso)


class DaUnAltroDispositivo(ComandaDalPC):
    """The phone as remote control, downloads on the other phones, power off from the sofa."""
    test_episodi_e_punto = test_un_film_non_ha_prima_e_dopo = None

    def pagina(self, nome, **q):
        return self.pagine.pagina(nome, dict({k: [v] for k, v in q.items()}, _remoto=["1"]))

    def fai(self, azione, **dati):
        return self.pagine.fai(dict(dati, azione=azione, _remoto=True))

    def test_telecomando(self):
        ep = {"serie": self.sid, "st": 1, "ep": 4}
        self.assertEqual(self.ordini("salta", ep, di=-30)[1][0]["ordine"], "vai")
        self.assertAlmostEqual(self.ordini("salta", ep, di=30)[1][0]["pos"], 130, delta=2)
        self.assertEqual(self.ordini("salta", ep, di=-600), (True, [{"ordine": "vai", "pos": 0}]))
        self.assertEqual(self.ordini("ferma", ep), (True, [{"ordine": "ferma"}]))
        self.assertEqual(self.ordini("tasto", ep, tasto="ok"), (True, [{"ordine": "tasto", "tasto": "ok"}]))
        for storto in (("tasto", dict(tasto="spegni")), ("salta", dict(di="x")), ("salta", dict(di=9999)), ("volume", dict(di=1)), ("testo", dict(testo=" "))):
            with self.subTest(storto):
                self.assertEqual(self.ordini(storto[0], ep, **storto[1]), (False, []))
        self.server.app.ui = self.pagine.app.ui = self.server
        self.disp.ascolta("tel-12345", "S24", "MyCinema per Android", None, 0)
        [tv] = self.pagina("telecomando", dispositivo="tel-12345")["voci"]
        self.assertEqual((tv["nome"], tv["tasti"], tv["volume"], tv["video"]["titolo"], tv["video"]["prima"]), ("TV", True, False, "Dark S01E04", True))
        self.disp.ascolta("tv-12345", "TV", "MyCinema per TV", None, 0)   # on the pages, no video: keys and text still work
        self.assertTrue(self.server.azione("/api/comanda", {"sessione": "mc:tv-12345", "comando": "testo", "testo": "dune"})["ok"])
        self.assertFalse(self.server.azione("/api/comanda", {"sessione": "mc:tv-12345", "comando": "pausa"})["ok"])
        self.assertFalse(self.server.azione("/api/comanda", {"sessione": "mc:tel-12345", "comando": "tasto", "tasto": "ok"})["ok"])

    def test_scaricare_sugli_altri_telefoni(self):
        for ident, nome, app in (("tel-android", "S24", "MyCinema per Android"), ("iph-1234567", "iPhone", "MyCinema per iPhone"), ("tv-12345678", "TV", "MyCinema per TV")):
            altri_telefoni.ricorda(ident, nome, app)
        self.assertEqual([v["nome"] for v in self.pagina("altri_telefoni", dispositivo="tel-android")["telefoni"]], ["iPhone"])
        voci = [{"serie": self.sid, "st": 1, "ep": n, "titolo": "Dark", "sotto": f"S01E0{n}", "poster": "/api/img?u=x"} for n in (1, 2)]
        self.disp.ascolta("iph-1234567", "iPhone", "MyCinema per iPhone", None, 0)
        self.assertEqual(self.fai("scarica_su", telefoni=["iph-1234567", "sconosciuto"], voci=voci + [{"serie": "x"}])["nomi"], ["iPhone"])
        self.assertEqual(self.disp.ascolta("iph-1234567", "iPhone", "MyCinema per iPhone", None, 0), [{"ordine": "scarichi"}])
        self.fai("scarica_su", telefoni=["iph-1234567"], voci=voci)   # asked twice, kept once
        per_me = self.pagina("altri_telefoni", dispositivo="iph-1234567")["per_me"]
        self.assertEqual([(v["ep"], v["sotto"], v["poster"]) for v in per_me], [(1, "S01E01", "/api/img?u=x"), (2, "S01E02", "/api/img?u=x")])
        self.assertTrue(self.fai("scarichi_presi", dispositivo="iph-1234567", voci=per_me[:1])["ok"])
        self.assertEqual([v["ep"] for v in self.pagina("altri_telefoni", dispositivo="iph-1234567")["per_me"]], [2])
        self.assertFalse(self.fai("scarica_su", telefoni=["sconosciuto"], voci=voci)["ok"])
        self.assertFalse(self.fai("scarica_su", telefoni="iph-1234567", voci="x")["ok"])

    def test_spegnere_dal_telefono(self):
        with patch.object(spegnimento, "avvia") as avvia, patch.object(raccolta, "in_corso", return_value=False):
            self.tv(film=self.id)
            r = self.fai("arresto", scelta="spegni")
            self.assertFalse(r["ok"])
            self.assertIn("TV", r["motivi"][0])
            avvia.assert_not_called()
            self.assertTrue(self.fai("arresto", scelta="spegni", lo_stesso=True)["ok"])
            self.tv(film=self.id, pausa=True)
            self.assertTrue(self.fai("arresto", scelta="sospendi")["ok"])
            self.assertEqual([c.args[1] for c in avvia.call_args_list], ["spegni", "sospendi"])
            self.assertFalse(self.fai("arresto", scelta="riavvia")["ok"])
        self.assertFalse(self.fai("arresto", scelta="annulla")["ok"])


if __name__ == "__main__":
    unittest.main()
