"""Beta.33: title search, PCs with a single disk, power off asked from a device."""
import datetime as dt
import io
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import altri_telefoni, anteprime, backup, coda, giudizi, impostazioni, lingua, media, raccolta, registri, riprese, segnalazione, spegnimento, tmdb  # noqa: E402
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
        with patch.object(tmdb, "_apri_api", side_effect=risposta) as rete:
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
        self.assertEqual(self.ordini("salta", ep, di=30)[1][0]["di"], 30)   # the player adds it to its own point
        self.assertAlmostEqual(self.ordini("salta", ep, di=30)[1][0]["pos"], 130, delta=2)
        self.assertEqual(self.ordini("salta", ep, di=-600), (True, [{"ordine": "vai", "di": -600, "pos": 0}]))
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

    def test_telefono_reinstallato_non_si_propone_due_volte(self):
        """A reinstalled app has a new code: the old one, silent since then, is the same phone. Two phones with one name both stay."""
        registri.scrivi(altri_telefoni._file(), {
            "tel-vecchio1": {"nome": "S24", "app": "MyCinema per Android", "visto": dt.datetime.now().isoformat()[:10], "dal": "2026-01-01T10:00:00"}})
        altri_telefoni.ricorda("tel-nuovo123", "S24", "MyCinema per Android")
        self.assertEqual(altri_telefoni.elenco("tel-nuovo123"), [])
        self.assertEqual([v["id"] for v in altri_telefoni.elenco("iph-1234567")], ["tel-nuovo123"])
        altri_telefoni._visti.clear()
        altri_telefoni.ricorda("tel-vecchio1", "S24", "MyCinema per Android")   # it answers again: it was a second phone
        self.assertEqual([v["id"] for v in altri_telefoni.elenco("tel-nuovo123")], ["tel-vecchio1"])

    def test_spegnere_dal_telefono(self):
        with patch.object(spegnimento, "avvia", side_effect=[{"id": "uno", "azione": "spegni", "fra": 60}, {"id": "due", "azione": "sospendi", "fra": 60}, False]) as avvia, patch.object(raccolta, "in_corso", return_value=False):
            self.tv(film=self.id)
            r = self.fai("arresto", scelta="spegni")
            self.assertFalse(r["ok"])
            self.assertIn("TV", r["motivi"][0])
            avvia.assert_not_called()
            avviato = self.fai("arresto", scelta="spegni", lo_stesso=True)
            self.assertTrue(avviato["ok"])
            self.assertEqual(avviato["arresto"]["id"], "uno")
            self.tv(film=self.id, pausa=True)
            self.assertEqual(self.fai("arresto", scelta="sospendi")["arresto"]["id"], "due")
            with patch.object(spegnimento, "in_corso", side_effect=[None, {"id": "due", "azione": "sospendi", "fra": 15}]):
                occupato = self.fai("arresto", scelta="spegni")
                self.assertFalse(occupato["ok"])
                self.assertEqual(occupato["arresto"]["id"], "due")
            self.assertEqual([c.args[1] for c in avvia.call_args_list], ["spegni", "sospendi", "spegni"])
            self.assertFalse(self.fai("arresto", scelta="riavvia")["ok"])
        self.assertFalse(self.fai("arresto", scelta="annulla")["ok"])
        corrente = spegnimento.Arresto("sospendi", False)
        with patch.object(spegnimento, "_attuale", corrente):
            with patch.object(spegnimento, "ostacoli") as ostacoli:
                attivo = self.fai("arresto", scelta="spegni")
                self.assertFalse(attivo["ok"])
                self.assertEqual(attivo["arresto"]["id"], corrente.ident)
                ostacoli.assert_not_called()
            for ident in ("vecchio", "", None, 12):
                self.assertFalse(self.fai("arresto", scelta="annulla", id_arresto=ident)["ok"])
                self.assertFalse(corrente.annullato.is_set())
            self.assertTrue(self.fai("arresto", scelta="annulla", id_arresto=corrente.ident)["ok"])
            self.assertTrue(corrente.annullato.is_set())
        with patch.object(spegnimento, "_attuale", spegnimento.Arresto("spegni", True)):
            self.assertTrue(self.fai("arresto", scelta="annulla")["ok"])  # older client



class Coda(DaUnAltroDispositivo):
    test_telecomando = test_scaricare_sugli_altri_telefoni = test_telefono_reinstallato_non_si_propone_due_volte = test_spegnere_dal_telefono = None

    def test_ordine_aggiunte_e_film_spariti(self):
        for f in ("a", "b", "c", "b"):
            coda.aggiungi(f)
        self.assertEqual(coda.elenco(), ["a", "b", "c"])
        self.assertEqual(coda.ordina(["c", "a", "mai vista"]), ["c", "a", "b"])   # b arrived meanwhile from another device
        self.assertEqual(coda.aggiungi("b", subito=True), ["b", "c", "a"])
        self.assertEqual(coda.togli("c"), ["b", "a"])

    def test_coda_piena_e_duplicati(self):
        with patch.object(coda, "MASSIMO", 1):
            coda.aggiungi("prima")
            self.assertFalse(self.fai("coda", cosa="aggiungi", film=self.id)["ok"])
            self.assertEqual(coda.elenco(), ["prima"])
            coda.svuota()
            for _ in range(2):
                self.assertTrue(self.fai("coda", cosa="aggiungi", film=self.id)["ok"])
            self.assertEqual(coda.elenco(), [self.id])
            self.assertTrue(self.fai("coda", cosa="togli", film=self.id)["ok"])
            self.assertEqual(coda.elenco(), [])

    def test_suggerimenti_facoltativi_a_fine_film(self):
        saga = {"saga": {"nome": "Saga", "parti": [{"questo": True},
                {"hai": True, "visto": False, "film": "altro", "titolo": "Altro", "anno": 2020, "poster": None}]}}
        with patch.object(self.dati, "film", return_value=saga) as scheda:
            coda.svuota()
            self.assertFalse(self.pagina("coda")["suggerimenti"])
            self.assertFalse(self.fai("coda", cosa="suggerimenti", valore="false")["ok"])
            self.assertEqual(self.dati.film_dopo("fine"), {})
            scheda.assert_not_called()
            self.assertTrue(self.fai("coda", cosa="suggerimenti", valore=True)["ok"])
            coda.aggiungi(self.id)
            self.assertEqual(self.dati.film_dopo("fine")["film"], self.id)
            scheda.assert_not_called()
            coda.svuota()
            self.assertTrue(self.pagina("coda")["suggerimenti"])
            self.assertEqual(self.dati.film_dopo("fine")["film"], "altro")
            coda.aggiungi(self.id)
            self.assertTrue(self.fai("coda", cosa="suggerimenti", valore=False)["ok"])
            self.assertEqual(self.dati.film_dopo("fine")["film"], self.id)
            self.assertEqual(self.dati.film_dopo(self.id), {})
            coda.svuota()
            self.assertEqual(self.dati.film_dopo("fine"), {})
            scheda.assert_called_once_with("fine")

    def test_dal_dispositivo_e_a_film_finito(self):
        self.assertFalse(self.fai("coda", cosa="aggiungi", film="non-esiste")["ok"])
        self.assertFalse(self.fai("coda", cosa="ordina", film="x")["ok"])
        self.assertEqual(self.fai("coda", cosa="aggiungi", film=self.id)["n"], 1)
        coda.aggiungi("film cancellato", subito=True)
        self.assertEqual([v["id"] for v in self.pagina("coda")["voci"]], [self.id])
        self.assertTrue(self.dati.film(self.id)["in_coda"])
        self.assertEqual(self.dati.film_dopo("un altro")["film"], self.id)
        self.assertNotEqual(self.dati.film_dopo(self.id).get("film"), self.id)
        t, anno, _ = self.dati.copie_film(self.id)[0]
        self.dati._dopo_visione([{"tipo": "film", "titolo": t, "anno": anno, "finito": True, "quando": 1.8e9}])
        self.assertNotIn(self.id, coda.elenco())


class Giudizi(Cartella):
    def test_pesi_e_titoli_non_piu_sul_pc(self):
        giudizi.segna("film", 1, 1, "Uno")
        giudizi.segna("serie", 2, -1, "Due")
        giudizi.segna("film", 9, 1, "Nove")
        giudizi.segna("film", 9, 0)
        self.assertEqual((giudizi.di("film", 1), giudizi.di("serie", 2), giudizi.di("film", 9), giudizi.di("film", None)), (1, -1, 0, 0))
        gia = set()
        out = giudizi.applica([{"tipo": "movie", "id": 1, "nome": "Uno", "visto": False, "peso": .3}, {"tipo": "movie", "id": 5, "nome": "Cinque", "visto": True, "peso": 2}], gia)
        self.assertEqual([(s["id"], s["peso"]) for s in out], [(1, giudizi.PESO_SU), (5, 2), (2, giudizi.PESO_GIU)])
        self.assertEqual(gia, {("tv", 2)})
        with self.assertRaises(ValueError):
            giudizi.segna("film", 1, 5)

    def test_un_pollice_giu_toglie_i_simili(self):
        def r(i):
            return {"id": i, "title": f"F{i}", "overview": "x", "vote_average": 7, "genre_ids": []}
        simili = {"/movie/1/recommendations": [r(10), r(11)], "/movie/2/recommendations": [r(10), r(12)]}
        with patch.object(tmdb, "chiama", side_effect=lambda p, **_: {"results": simili.get(p, [])}), patch.object(tmdb, "generi", return_value={}):
            def nomi(peso):
                return [v["id"] for v in tmdb.consigli_pesati([{"tipo": "movie", "id": 1, "nome": "Uno", "peso": 2, "visto": True}, {"tipo": "movie", "id": 2, "nome": "Due", "peso": peso, "visto": True}])["film"]]
            self.assertEqual(set(nomi(1)), {10, 11, 12})
            self.assertEqual(nomi(giudizi.PESO_GIU), [11])


class Storia(unittest.TestCase):
    def storia(self, prossimo, visti):
        from core.ui_web import Dati
        eps = {(1, 1): "a", (1, 2): "b", (2, 1): "c", (2, 2): "d"}
        stagioni = [{"n": st, "episodi": [{"n": e, "titolo": "", "trama": t, "visto": (s, e) in visti} for (s, e), t in eps.items() if s == st]} for st in (0, 1, 2)]
        finto = SimpleNamespace(serie=lambda _: {"titolo": "X", "stagioni": stagioni, "prossimo_da_vedere": prossimo and {"st": prossimo[0], "ep": prossimo[1]}})
        r = Dati.storia(finto, "x")
        return "".join(e["trama"] for s in r["stagioni"] for e in s["episodi"])

    def test_mai_oltre_il_punto(self):
        self.assertEqual(self.storia((2, 1), {(1, 1), (1, 2)}), "ab")
        self.assertEqual(self.storia((2, 1), {(1, 1)}), "a")             # half way: the plot of this episode is not told
        self.assertEqual(self.storia((1, 2), {(1, 1), (1, 2), (2, 1), (2, 2)}), "a")   # watching it again
        self.assertEqual(self.storia(None, {(1, 1), (1, 2), (2, 1), (2, 2)}), "abcd")
        self.assertEqual(self.storia((1, 1), set()), "")


class Ripresa(unittest.TestCase):
    def test_quanto_indietro(self):
        with patch.object(riprese, "di", return_value={"quando": 1000}):
            self.assertEqual([riprese.indietro({}, 1000 + x) for x in (10, 299, 300, 3599, 3600, 86400)], [0, 0, 5, 5, 10, 20])
        with patch.object(riprese, "di", return_value=None):
            self.assertEqual(riprese.indietro({}), 0)


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg")
class Anteprime(Cartella):
    def test_dimensioni_fogli_e_versione_cache(self):
        for sorgente, attese in (((3840, 2160), (480, 270)),
                                  ((2160, 3840), (270, 480)),
                                  ((160, 90), (160, 90)),
                                  ((1920, 800), (480, 200))):
            with self.subTest(sorgente=sorgente):
                w, h = anteprime.dimensioni(*sorgente)
                self.assertEqual((w, h), attese)
                self.assertLessEqual(w * anteprime.COLONNE, 2400)
                self.assertLessEqual(h * anteprime.RIGHE, 2400)
        film = str(self.dir / "fonte.mkv")
        Path(film).write_bytes(b"fixture")
        nuovo = anteprime._posto(film)
        with patch.object(anteprime, "VERSIONE", 1):
            vecchio = anteprime._posto(film)
            Path(vecchio).mkdir(parents=True)
            (Path(vecchio) / "indice.json").write_text('{"fogli":1}', encoding="utf-8")
        self.assertNotEqual(nuovo, vecchio)
        self.assertTrue(anteprime.da_fare([film]))
        self.assertEqual(Path(film).read_bytes(), b"fixture")

    def test_fogli_giusti_e_spazio(self):
        film = str(self.dir / "film.mkv")
        # The level of grey tells the second: the picture for a time must come from that time.
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=black:s=160x90:r=4:d=640,geq=lum='16+mod(T\\,200)':cb=128:cr=128", "-c:v", "libx264", "-preset", "ultrafast", "-g", "8", film], check=True)
        self.assertTrue(anteprime.da_fare([film]))
        anteprime.lavora([film])
        d = anteprime.di(film)
        self.assertEqual((d["passo"], d["fogli"], d["largo"], d["alto"], d["colonne"], d["righe"]),
                         (5, 6, 160, 90, 5, 5))
        self.assertFalse(anteprime.da_fare([film]))
        grezzo = subprocess.run(["ffmpeg", "-v", "error", "-i", anteprime.foglio(film, 1), "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
        x, y = 80, 45   # first picture of the second sheet: 125 s
        self.assertAlmostEqual(grezzo[y * (d["largo"] * d["colonne"]) + x], 125 * 255 / 219, delta=8)
        self.assertIsNone(anteprime.foglio(film, 6))
        self.assertGreater(anteprime.spazio(), 0)
        self.assertGreater(anteprime.fai_posto([film]), 0)
        self.assertEqual(anteprime.fai_posto([film], limite=0), 0)
        self.assertIsNone(anteprime.di(film))

    def test_anteprime_durante_visione(self):
        from core import coordinatore, peso
        film = str(self.dir / "film.mkv")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=black:s=640x360:r=2:d=122", "-c:v", "libx264", "-preset", "ultrafast", "-g", "4", film], check=True)
        stop = threading.Event()
        with patch.object(peso, "in_affanno", return_value=False), patch.object(coordinatore, "_pressione_cpu", return_value=.2):
            self.assertTrue(anteprime.prepara(film, stop, coordinatore.RitmoAnalisi(stop, True)))
        d = anteprime.di(film)
        self.assertEqual((d["fogli"], d["largo"], d["alto"], d["colonne"], d["righe"]), (1, 480, 270, 5, 5))
        foglio = anteprime.foglio(film, 0)
        self.assertTrue(Path(foglio).is_file())
        grezzo = subprocess.run(["ffmpeg", "-v", "error", "-i", foglio, "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                                capture_output=True, check=True).stdout
        self.assertEqual(len(grezzo), 2400 * 1350)
        self.assertFalse(stop.is_set())

    def test_un_film_lungo_riprende_da_dove_era(self):
        """Stopped at every sheet it still gets to the end; a sheet that never comes out does not start again forever."""
        from core import cartelli
        film = str(self.dir / "film.mkv")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=black:s=160x90:r=4:d=480", "-c:v", "libx264", "-preset", "ultrafast", "-g", "8", film], check=True)
        vero, fatti = cartelli._leggi, []

        def uno_alla_volta(comando, stop, ritmo=None):
            if fatti and fatti[-1] == giro:
                return None   # the second sheet of this round: someone started a game
            fatti.append(giro)
            return vero(comando, stop, ritmo)
        with patch.object(cartelli, "_leggi", uno_alla_volta):
            for giro in range(8):
                pronte = anteprime.prepara(film)
                anteprime.fai_posto([film])   # the housekeeping between rounds keeps the half-done work
                if pronte:
                    break
        self.assertTrue(pronte)
        self.assertEqual(anteprime.di(film)["fogli"], len(fatti))
        self.assertGreater(len(fatti), 2)
        self.assertEqual(sorted(os.listdir(anteprime._posto(film))), sorted([f"{n}.jpg" for n in range(len(fatti))] + ["indice.json"]))
        anteprime.fai_posto([])
        with patch.object(cartelli, "_leggi", side_effect=cartelli.AnalisiFallita("x")) as leggi:
            for _ in range(6):
                anteprime.lavora([film])
        self.assertEqual(leggi.call_count, anteprime.ERRORI)
        self.assertFalse(anteprime.da_fare([film]))

    def test_fermato_a_meta_non_lascia_niente(self):
        film = str(self.dir / "film.mkv")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=black:s=160x90:r=4:d=200", "-c:v", "libx264", "-preset", "ultrafast", film], check=True)
        stop = threading.Event()
        stop.set()
        self.assertFalse(anteprime.prepara(film, stop))
        self.assertTrue(anteprime.da_fare([film]))
        self.assertEqual(anteprime.spazio(), 0)



class LinguaPerDispositivo(DaUnAltroDispositivo):
    test_telecomando = test_scaricare_sugli_altri_telefoni = test_telefono_reinstallato_non_si_propone_due_volte = test_spegnere_dal_telefono = None

    def test_un_telefono_in_inglese_non_cambia_il_pc(self):
        lingua.imposta_lingua("it")
        impostazioni.imposta("web_sessioni", {"tel": {"nome": "S24", "preferenze": impostazioni.preferenze_iniziali()}, "tv": {"nome": "TV", "preferenze": {}}})
        segno = impostazioni.dispositivo.set("tel")
        try:
            self.assertEqual(lingua.lingua_attiva(), "it")
            self.assertEqual(self.fai("imposta", chiave="lingua", valore="en")["lingua_effettiva"], "en")
            self.assertEqual((lingua.lingua_attiva(), lingua.lingua_pc(), tmdb.lingua_tmdb()), ("en", "it", "it-IT"))   # the library keeps one language
            self.assertFalse(self.fai("imposta", chiave="lingua", valore="fr")["ok"])
            impostazioni.dispositivo.set("tv")
            self.assertEqual(lingua.lingua_attiva(), "it")
            impostazioni.dispositivo.set("tel")
            self.fai("imposta", chiave="lingua", valore="auto")
            self.assertEqual(lingua.lingua_attiva(), "it")
        finally:
            impostazioni.dispositivo.reset(segno)
        self.assertEqual(impostazioni.carica()["lingua"], "it")


class Segnalazione(DaUnAltroDispositivo):
    test_telecomando = test_scaricare_sugli_altri_telefoni = test_telefono_reinstallato_non_si_propone_due_volte = test_spegnere_dal_telefono = None

    def test_dentro_non_c_e_niente_di_privato(self):
        impostazioni.imposta("web_pin", "482913")
        impostazioni.imposta("ntfy_argomento", "mycinema-canale-segreto")
        impostazioni.imposta("web_sessioni", {"a" * 64: {"nome": "S24"}})
        registro = [r"apro C:\Users\mario\Film\Dune (2021)\Dune.mkv dal 192.168.1.20", "PIN 482913 sbagliato", "Cookie: mc=abcdef", r"\\NAS\video\Dark\e1.mkv", "/data/user/0/it.mycinema.app/files/x.mkv",
                    "scrivi a mario@example.com", "canale mycinema-canale-segreto", "scheda AA:BB:CC:DD:EE:FF", "gettone " + "Zz9" * 12]
        r = self.fai("segnala", cosa="Il film si ferma", dispositivo={"app": "MyCinema per Android", "versione": "1.8.0", "modello": "S24", "registro": registro})
        testo = r["contenuto"]
        for privato in ("482913", "mario", "192.168", "abcdef", "NAS", "canale-segreto", "AA:BB", "Zz9Zz9", "a" * 64, "/data/user", "Users"):
            with self.subTest(privato):
                self.assertNotIn(privato, testo)
        for utile in ("Il film si ferma", "CineFresh per Android", "Dune.mkv", "salto_s", "Versione: "):
            self.assertIn(utile, testo)

    def test_dove_finisce(self):
        casa = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (casa / "Downloads").mkdir()
        with patch.object(segnalazione.os.path, "expanduser", return_value=str(casa)):
            r = self.fai("segnala", cosa="x", salva=True, dispositivo="storto")
        self.assertNotIn("contenuto", r)
        self.assertIn("Che cosa succede", (casa / "Downloads" / r["nome"]).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
