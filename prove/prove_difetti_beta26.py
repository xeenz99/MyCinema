"""Checkup defects reproduced on data shaped like a real library, plus safety gaps found by mutation."""
import datetime as dt
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import (archivio, archivio_db, catalogo, da_vedere, identificazioni, impostazioni, media, pulizia_visti,  # noqa: E402
                  pc, qualita, raccolta, rollback, tmdb, visti)
from core.ui_web import Dati  # noqa: E402
from core.ui_web_pagine import Pagine  # noqa: E402
from prove.difetti_noti import DIFETTI, difetto_noto  # noqa: E402

VUOTO = {"serie": {}, "film": {}, "tolti": {}}


def browser_chromium():
    return (next(iter(glob.glob(r"C:\Program Files*\Microsoft\Edge\Application\msedge.exe")), None)
            or shutil.which("msedge") or shutil.which("chrome") or shutil.which("google-chrome"))


class Base(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.radice = Path(temp.name)
        self.addCleanup(self.chiudi_archivio)   # Windows cannot remove an open database
        self.applica(patch.dict(os.environ, {"LOCALAPPDATA": temp.name}))
        self.applica(patch.object(identificazioni, "_file", return_value=self.radice / "identita.json"))

    def chiudi_archivio(self):
        if archivio_db._percorso and Path(archivio_db._percorso).is_relative_to(self.radice):
            archivio_db.chiudi()

    def applica(self, prova):
        self.addCleanup(prova.stop)
        return prova.start()


class ProveRegistroDifetti(unittest.TestCase):
    def test_ogni_difetto_ha_una_prova_e_una_voce_in_roadmap(self):
        decorati = set()
        for f in (ROOT / "prove").glob("prove_*.py"):
            decorati |= set(re.findall(r'^    @difetto_noto\("([^"]+)"\)', f.read_text(encoding="utf-8"), re.M))
        self.assertEqual(decorati, set(DIFETTI))
        roadmap = "".join((ROOT / f).read_text(encoding="utf-8") for f in ("ROADMAP.md", "ROADMAP-PROVE.md"))
        self.assertEqual([c for c in DIFETTI if c not in roadmap], [])

    @patch.dict(DIFETTI, {"PROVA.1": "synthetic"})
    def test_decoratore_non_nasconde_correzioni_o_errori(self):
        class Finta(unittest.TestCase):
            @difetto_noto("PROVA.1")
            def presente(self):
                self.assertEqual(1, 2)

            @difetto_noto("PROVA.1")
            def corretto(self):
                self.assertEqual(1, 1)

            @difetto_noto("PROVA.1")
            def rotta(self):
                raise KeyError("fixture")

        def esito(nome):
            r = unittest.TestResult()
            with patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": ""}):
                Finta(nome).run(r)
            return r.testsRun, len(r.failures), len(r.errors)
        self.assertEqual([esito(n) for n in ("presente", "corretto", "rotta")], [(1, 0, 0), (1, 1, 0), (1, 0, 1)])
        with self.assertRaises(KeyError):
            difetto_noto("CK00.00")


class ProveLibreriaReale(Base):
    def test_raccolta_chiede_se_il_film_c_e_gia_con_un_altro_nome(self):
        arrivi, libreria = self.radice / "arrivi", self.radice / "libreria"
        (libreria / "Film").mkdir(parents=True)
        arrivi.mkdir()
        gia = libreria / "Film" / "L'Incredibile Hulk - The Incredible Hulk (2008).mkv"
        nuovo = arrivi / "L'incredibile Hulk (2008).mkv"
        gia.write_bytes(b"owned copy")
        nuovo.write_bytes(b"new copy, different bytes")
        film = {"id": 1724, "titolo": "L'incredibile Hulk", "anno": "2008"}
        for identificata in (True, False):   # with the library not analysed yet, the bilingual name is enough to ask
            with self.subTest(identificata=identificata):
                self._arrivo_doppio(arrivi, libreria, gia, nuovo, film, identificata)

    def _arrivo_doppio(self, arrivi, libreria, gia, nuovo, film, identificata):
        with (patch.object(raccolta, "nuovi", return_value={str(arrivi): {nuovo.name: (nuovo.stat().st_size, str(nuovo))}}),
              patch.object(raccolta, "stato", return_value={"storico": []}), patch.object(raccolta, "cartelle", return_value=[]),
              patch.object(raccolta, "controlla_contenuto", return_value=None),
              patch.object(tmdb, "attivo", return_value=True), patch.object(tmdb, "cerca_film", return_value=film),
              patch.object(tmdb, "film_per_rinomina", return_value=film), patch.object(tmdb, "salva_cache"),
              patch.object(qualita, "automatica", return_value=not identificata),
              patch.object(qualita, "scheda", return_value={}), patch.object(qualita, "descrivi", return_value="copia"),
              patch.object(qualita, "confronta", return_value=(qualita.MIGLIORE, [])),
              patch.object(pulizia_visti, "identita_file", return_value=(1, 2, 3)),
              patch.object(qualita, "_identificativi", return_value={
                  identificazioni.percorso_canonico(str(gia)): 1724} if identificata else {})):
            pronti, dubbi = raccolta.esamina(str(libreria))
        self.assertEqual((pronti, [v["rel"] for v in dubbi]), ([], [nuovo.name]))
        self.assertEqual(dubbi[0]["sostituisce"]["percorso"], str(gia))
        self.assertIn("il film c'è già", dubbi[0]["motivo"])
        # Even with automatic replacement on, a name alone never authorizes touching the owned copy.
        self.assertEqual((dubbi[0]["sostituisce"]["esito"], "autorizzata" in dubbi[0]["sostituisce"]),
                         (qualita.MIGLIORE if identificata else qualita.DUBBIO, False))

    def test_nome_in_due_lingue_solo_per_lo_stesso_film(self):
        cartella = self.radice / "Film"
        cartella.mkdir()
        gia = cartella / "L'Incredibile Hulk - The Incredible Hulk (2008).mkv"
        gia.write_bytes(b"x")
        for nome, ids, atteso in (("L'incredibile Hulk (2008).mkv", {}, 1), ("The Incredible Hulk (2008).mkv", {}, 1),
                                  ("L'incredibile Hulk (2003).mkv", {}, 0), ("Hulk (2008).mkv", {}, 0),
                                  ("L'incredibile Hulk (2008).mkv", {identificazioni.percorso_canonico(str(gia)): 99}, 0)):
            with self.subTest(nome=nome, ids=ids), patch.object(qualita, "_identificativi", return_value=ids):
                self.assertEqual(len(qualita.altre_copie(str(self.radice), str(cartella / nome), 1724)), atteso)

    def test_generi_gia_noti_compaiono_nell_elenco(self):
        percorso = str(self.radice / "Avengers - Age of Ultron (2015).mkv")
        a = SimpleNamespace(analisi=[], film=[("Avengers Age of Ultron", 2015, percorso)], in_corso=False,
                            completa=True)
        dati = Dati(SimpleNamespace(archivio_media=a))
        dati._archivio_quando = float("inf")
        info = {percorso: {"id": 99861, "titolo": "Avengers: Age of Ultron"}}   # library scan without genres
        cache = {"serie": {}, "non_trovati": [], "film": {catalogo.chiave("Avengers Age of Ultron"): dict(
            archivio.scheda_film("Avengers Age of Ultron", 2015, info[percorso]), generi=["Avventura"])}}
        with (patch.object(archivio, "carica", return_value=cache), patch.object(archivio, "salva"),
              patch.object(media.analizza_libreria, "film_info", info, create=True),
              patch.object(visti, "carica", return_value=VUOTO)):
            [film] = dati.home()["film"]
        self.assertEqual(film["generi"], ["Avventura"])

    def test_generi_letti_gia_nella_ricerca_del_film(self):
        trovato = {"id": 99861, "title": "Avengers: Age of Ultron", "release_date": "2015-04-22", "genre_ids": [28, 12, 5]}
        risposte = {"/search/movie": {"results": [trovato]},
                    "/genre/movie/list": {"genres": [{"id": 28, "name": "Azione"}, {"id": 12, "name": "Avventura"}]}}
        with patch.object(tmdb, "chiama", side_effect=lambda p, **_: risposte[p]):
            self.assertEqual(tmdb.cerca_film("Avengers Age of Ultron", 2015)["generi"], ["Azione", "Avventura"])

    def _verifica_dandadan(self, ultimo, pausa=196, locali=None, inizio=13, con_date=True):
        stagione = {"id": 10, "season_number": 1, "episode_count": 24}
        episodi = [{"id": 1000 + n, "season_number": 1, "episode_number": n, "name": f"Titolo {n}", "runtime": 24,
                     "air_date": (dt.date(2024, 10, 3) + dt.timedelta(
                         days=7 * (n - 1) + (pausa if n >= inizio else 0))).isoformat() if con_date else None}
                   for n in range(1, 25)]

        def api(percorso, **_):
            return {"/tv/240411": {"id": 240411, "name": "Dan Da Dan", "number_of_seasons": 1, "seasons": [stagione]},
                    "/tv/240411/season/1": dict(stagione, episodes=episodi),
                    "/tv/240411/episode_groups": {"results": []}}[percorso]

        libreria = [{"nome": "Dan Da Dan", "info": {"fonte": "tmdb", "id": 240411},
                     "locale": locali or {1: {n: f"{n}.mkv" for n in range(1, 13)}}}]
        file = [f"Dan Da Dan S02E{n:02d}.mkv" for n in range(1, ultimo + 1)]
        with (patch.object(tmdb, "chiama", side_effect=api), patch.object(tmdb, "attivo", return_value=True),
              patch.object(tmdb, "salva_cache"), patch.object(tmdb, "lingua_tmdb", return_value="en-US"),
              patch.object(media, "_carica_cache", return_value={}), patch.object(media, "_salva_cache")):
            return media.verifica_nomi(str(self.radice), file, serie_verificate=libreria)

    def test_seconda_stagione_dentro_la_stagione_unica(self):
        voci = self._verifica_dandadan(12)
        self.assertEqual([(v["stato"], v["stagione"], v["episodio"]) for v in voci],
                         [(media.SICURO, 1, n) for n in range(13, 25)])

    def test_numerazione_non_dimostrabile_resta_da_controllare(self):
        # No long pause, a short holiday break, a tiny block, missing dates, an episode beyond the block,
        # or a library already using season 2: any mapping would be a guess.
        for nome, caso in {"senza pausa": {"pausa": 0}, "pausa breve": {"pausa": 45}, "blocco minuscolo": {"inizio": 22},
                           "senza date": {"con_date": False}, "libreria diversa": {"locali": {2: {1: "x.mkv"}}}}.items():
            with self.subTest(nome):
                self.assertEqual({v["stato"] for v in self._verifica_dandadan(3, **caso)}, {media.CONTROLLARE})
        self.assertEqual({v["stato"] for v in self._verifica_dandadan(13)}, {media.CONTROLLARE})

    def test_solo_leveling_anime_tra_omonimi(self):
        anime = {"id": 127532, "name": "Solo Leveling", "first_air_date": "2024-01-07", "genre_ids": [16],
                 "original_language": "ja", "origin_country": ["JP"]}
        coreana = {"id": 9001, "name": "Solo Leveling", "first_air_date": "", "genre_ids": [18],
                   "original_language": "ko", "origin_country": ["KR"]}
        altra = dict(anime, id=9002)
        with patch.object(tmdb, "lingua_tmdb", return_value="it-IT"):
            for risultati, da_anime, atteso in (
                    ([coreana, anime], True, 127532), ([coreana, anime], False, None),
                    ([anime, altra], True, None), ([coreana, dict(coreana, id=9003)], True, None), ([coreana], True, 9001)):
                with self.subTest(ids=[r["id"] for r in risultati], anime=da_anime), \
                        patch.object(tmdb, "chiama", return_value={"results": risultati}):
                    self.assertEqual(tmdb.cerca_serie("Solo Leveling", anime=da_anime), atteso)

    def test_raccolta_usa_la_cartella_anime_per_riconoscere_solo_leveling(self):
        stagioni = {1: 12, 2: 13}
        elenco = [{"id": 20 + s, "season_number": s, "episode_count": n} for s, n in stagioni.items()]
        anime = {"id": 127532, "name": "Solo Leveling", "first_air_date": "2024-01-07", "genre_ids": [16],
                 "original_language": "ja"}

        def api(percorso, **_):
            if percorso == "/search/tv":
                return {"results": [dict(anime, id=9001, genre_ids=[18], original_language="ko", first_air_date=""), anime]}
            if percorso == "/tv/127532":
                return {"id": 127532, "name": "Solo Leveling", "seasons": elenco, "genres": [{"id": 16, "name": "Animazione"}],
                        "original_language": "ja"}
            s = int(percorso.rsplit("/", 1)[1])
            return dict(elenco[s - 1], episodes=[{"id": s * 100 + n, "season_number": s, "episode_number": n,
                                                  "name": f"Titolo {n}"} for n in range(1, stagioni[s] + 1)])

        # The library entry comes from the other provider, as on the owner PC.
        libreria = [{"nome": "Solo Leveling", "info": {"fonte": "tvmaze", "id": 5}, "locale": {1: {5: "x.mkv"}}}]
        file = ["Anime/Solo Leveling/S01/Episode 1 S01E01 [1080p].mp4", "Anime/Solo Leveling/S02/Episode 13 S02E13 [1080p].mp4"]
        with (patch.object(tmdb, "chiama", side_effect=api), patch.object(tmdb, "attivo", return_value=True),
              patch.object(tmdb, "salva_cache"), patch.object(tmdb, "lingua_tmdb", return_value="en-US"),
              patch.object(media, "_carica_cache", return_value={}), patch.object(media, "_salva_cache")):
            voci = media.verifica_nomi(str(self.radice), file, serie_verificate=libreria)
        self.assertEqual([(v["stato"], v["stagione"], v["episodio"]) for v in voci],
                         [(media.SICURO, 1, 1), (media.SICURO, 2, 13)], voci)

    def test_episodio_a_meta_vale_in_visione(self):
        serie = {"nome": "Mr. Robot", "trovata": True, "locale": {1: {1: "x.mkv"}}, "stagioni": {}, "mancanti": 0,
                 "info": {"nome": "Mr. Robot"}}
        a = SimpleNamespace(analisi=[serie], film=[], in_corso=False)
        note = {"continua": [
            {"tipo": "episodio", "serie": "Mr. Robot", "stagione": 1, "episodio": 1, "percentuale": 23,
             "posizione_s": 900}], "finiti": []}
        self.enterContext(patch("core.riprese.attivita", side_effect=lambda: note))
        app = SimpleNamespace(archivio_media=a)
        dati = Dati(app)
        self.assertEqual((dati._serie_breve(serie)["in_riproduzione"], Pagine(app, dati)._serie_mini(serie)["visione"]),
                         (True, "in_visione"))
        note = {"continua": [], "finiti": []}
        self.assertEqual((dati._serie_breve(serie)["in_riproduzione"], Pagine(app, dati)._serie_mini(serie)["visione"]),
                         (False, "non_iniziata"))

    def test_trama_mai_tagliata_a_meta_parola(self):
        trama = "Storia inspiegabilmente lunga " * 30
        voce = {"id": "v1", "tipo": "film", "nome": "Film", "anno": "2020", "immagine": None, "url": None, "trama": trama,
                "tmdb_id": 1}
        app = SimpleNamespace(archivio_media=SimpleNamespace(analisi=[], film=[], in_corso=False))
        with patch.object(da_vedere, "elenco", return_value=[voce]):
            testo = Pagine(app, Dati(app)).p_da_recuperare({})["voci"][0]["trama"].rstrip("… ")
        self.assertTrue(trama.startswith(testo))
        self.assertFalse(trama[len(testo):len(testo) + 1].isalnum(), testo[-30:])


class ProveComportamentiCheckup(Base):
    def test_schermo_intero_ignora_mycinema_sovrimpressioni_e_desktop(self):
        monitor = (0, 0, 1920, 1080)
        for atteso, mia, classe, stile, finestra in (
                (True, False, "UnrealWindow", 0, monitor), (True, False, "Gioco", 8, (-8, -8, 1928, 1088)),
                (False, True, "MyCinema", 0, monitor), (False, False, "Overlay", 0x20, monitor),
                (False, False, "Overlay", 0x08000000, monitor), (False, False, "WorkerW", 0, monitor),
                (False, False, "Chrome_WidgetWin_1", 0, (0, 0, 1920, 1032))):
            with self.subTest(classe=classe, stile=stile, mia=mia):
                self.assertIs(pc._finestra_di_gioco(mia, classe, stile, finestra, monitor), atteso)

    def test_il_video_di_cinefresh_non_e_un_gioco(self):
        """Windows says «Direct3D full screen» for our own player too: it stopped the video checks as if a game were open."""
        import ctypes
        tutto = (0, 0, 1920, 1080)
        noi, vlc = (os.getpid(), "CineFresh", 0, 0, tutto, tutto), (4242, "Gioco", 0, 0, tutto, tutto)
        ingrandita = (4242, "Chrome_WidgetWin_1", 0, 0x01C00000, (-8, -8, 1928, 1088), tutto)
        for stato, davanti, programma, atteso in ((3, noi, "", ""), (4, noi, "", ""), (2, noi, "", ""), (3, vlc, "vlc.exe", "vlc.exe"), (2, vlc, "", "?"), (4, ingrandita, "powerpnt.exe", "powerpnt.exe"),
                                                  (3, ingrandita, "chrome.exe", ""), (3, vlc, "NVIDIA Overlay.exe", ""), (3, None, "", ""), (5, vlc, "vlc.exe", "")):
            def rispondi(p, stato=stato):
                p._obj.value = stato
            finto = SimpleNamespace(shell32=SimpleNamespace(SHQueryUserNotificationState=rispondi))
            with self.subTest(stato=stato, programma=programma), patch.object(ctypes, "windll", finto, create=True), \
                    patch.object(pc, "_finestra_davanti", return_value=davanti), patch.object(pc, "_nome_programma", return_value=programma):
                self.assertEqual(pc.programma_a_schermo_intero(), atteso)
                self.assertIs(pc.schermo_intero_attivo(), bool(atteso))

    def test_avviso_gia_visti_aspetta_e_sparisce_con_annulla(self):
        voce = {"percorso": "a.mkv", "sicuro": True}
        registro = {}
        with (patch.object(pulizia_visti, "_visti_da", {}), patch.object(pulizia_visti, "stato", return_value=registro),
              patch.object(pulizia_visti, "salva"), patch.object(pulizia_visti, "candidati", return_value=[voce]) as candidati,
              patch.object(pulizia_visti.time, "monotonic", return_value=1000.0) as ora):
            self.assertEqual(pulizia_visti.da_avvisare("x"), [])
            self.assertEqual((pulizia_visti.avviso_in_attesa(), registro), (300, {}))
            candidati.return_value = []   # Annulla
            self.assertEqual((pulizia_visti.da_avvisare("x"), pulizia_visti.avviso_in_attesa()), ([], 0))
            candidati.return_value = [voce]
            pulizia_visti.da_avvisare("x")
            ora.return_value = 1301.0
            self.assertEqual(pulizia_visti.da_avvisare("x"), [voce])
            self.assertIn("ultimo_avviso", registro)

    def test_film_incerto_spiega_se_riprovare_correggere_o_scegliere(self):
        film = lambda n: {"id": n, "title": "Omonimo", "release_date": "2014-03-20"}   # noqa: E731
        for risposta, atteso in ((None, "TMDB non risponde"), ({"results": []}, "nessun film con questo nome nel 2014"),
                                 ({"results": [film(1), film(2)]}, "2 film con lo stesso nome e anno")):
            with self.subTest(atteso=atteso), patch.object(tmdb, "chiama", return_value=risposta):
                self.assertTrue(tmdb.motivo_film_incerto("Omonimo", "2014").startswith(atteso))

    def test_dati_tmdb_non_conservati_oltre_sei_mesi(self):
        import time
        ora = time.time()
        with patch.object(tmdb, "_CACHE", None):
            cache = tmdb._cache()
            for nome, voce in (("vecchia", {"t": ora - 181 * 86400, "d": 1}), ("recente", {"t": ora - 170 * 86400, "d": 2}),
                               ("rotta", "x"), ("nuova", {"t": ora, "d": None})):
                cache[nome] = voce
            cache.salva()
            fermo = threading.Event()
            fermo.set()
            self.assertEqual(tmdb.elimina_vecchi(fermo), 0)
            self.assertEqual(tmdb.elimina_vecchi(), 2)
            self.assertEqual(sorted(cache), ["nuova", "recente"])
            self.assertEqual(tmdb.elimina_vecchi(), 0)

    def test_generi_delle_serie_senza_doppioni_tra_fonti(self):
        from core import generi
        self.assertEqual(generi.lista_attiva(generi.per_serie(["Action", "Anime", "Adventure", "Fantasy", "Science-Fiction"])),
                         ["Azione e avventura", "Fantascienza e fantasy"])
        self.assertEqual(generi.lista_attiva(generi.per_serie(["Animazione", "Action & Adventure", "Dramma"])),
                         ["Animazione", "Azione e avventura", "Dramma"])

    def test_ultime_riproduzioni_senza_nome_ripetuto(self):
        from core import statistiche
        righe = [("2026-12-22T19:51:00", t, "Episode", "PC", 60) for t in (
            "DAN DA DAN - s01e01 - DAN DA DAN - S01E01 - Non è così che nasce l'amore", "Dark - s01e02 - Bugie",
            "Dark - s01e02 - Dark - s01e03 - Ieri")]
        self.assertEqual([r["titolo"] for r in statistiche.normalizza_cronologia(righe)],
                         ["DAN DA DAN - s01e01 - Non è così che nasce l'amore", "Dark - s01e02 - Bugie",
                          "Dark - s01e02 - Dark - s01e03 - Ieri"])

    def test_conferma_di_gruppo_solo_per_le_proposte_mostrate(self):
        def voce(n, **altro):
            return dict({"sorgente": f"{n}.mkv", "revisione": f"r{n}", "tipo": "episodio", "serie": "Dan Da Dan", "stagione": 1}, **altro)
        dubbi = {v["sorgente"]: v for v in (voce(1), voce(2), voce(3), voce(4, stagione=2), voce(5, tipo="film"), voce(6, sostituisce={}))}
        pag = Pagine(SimpleNamespace(archivio_media=None, _chiusura=None), SimpleNamespace())
        chiedi = lambda *n: {"voci": [{"sorgente": f"{x}.mkv", "revisione": f"r{x}"} for x in n]}   # noqa: E731
        with (patch.object(pag, "_voce_dubbia", side_effect=dubbi.get), patch.object(raccolta, "destinazione", return_value="x"),
              patch.object(raccolta, "confermabile", return_value=True), patch.object(pag, "_raccogli", side_effect=lambda f, _: f) as avvia,
              patch.object(raccolta, "conferma", side_effect=[["a"], OSError("file in uso"), ["c"]]) as conferma):
            dubbi["6.mkv"]["sostituisce"] = {"percorso": "x"}
            for errata in (chiedi(), chiedi(1, 4), chiedi(1, 5), chiedi(6), chiedi(1, 1), chiedi(9), {"voci": "1"},
                           {"voci": [{"sorgente": "1.mkv", "revisione": "vecchia"}]}, {"voci": [{"sorgente": "1.mkv"}]}):
                self.assertFalse(pag.a_raccolta_conferma_gruppo(errata)["ok"], errata)
            avvia.assert_not_called()
            registro = []
            self.assertEqual(pag.a_raccolta_conferma_gruppo(chiedi(1, 2, 3))(registro.append, None), ["a", "c"])
            self.assertEqual(conferma.call_count, 3)
            self.assertIn("1 file restano da controllare: file in uso", registro)


class ProveInterfacciaVisibile(unittest.TestCase):
    def test_pendenti_raggruppati_per_stagione_e_motivo(self):
        js = (ROOT / "ui_web" / "pagine.js").read_text(encoding="utf-8")
        funzione = js[js.index("function gruppiPendenti("):js.index("// ================================================================== Raccolta")]
        gruppi = self._node(funzione + """
const v = (serie, stagione, altro) => ({serie, stagione, episodio: true, nuovo: "x", motivo: "m", ...altro});
console.log(JSON.stringify(gruppiPendenti([v("Solo", 1), v("Solo", 1), v("Solo", 2), v("Solo", 1, {confermabile: false}),
  v("Solo", 1, {motivo: "altro"}), v("Solo", 1, {sostituisce: {}}), {episodio: false, nuovo: "f"}])
  .map(g => [g.stagione ?? null, g.voci.map(x => x[1]), g.confermabili])))""")
        self.assertEqual(gruppi, [[1, [0, 1, 3], [0, 1]], [2, [2], [2]], [1, [4], [4]], [1, [5], [5]], [None, [6], [6]]])

    def test_zoom_riempie_prima_le_bande_e_poi_taglia(self):
        app = (ROOT / "ui_web" / "app.js").read_text(encoding="utf-8")
        funzione = app[app.index("function ritaglioZoom("):app.index("function collegaFormato(")]
        tagli = self._node(funzione + """
console.log(JSON.stringify([[1920,1080,1920,1080,1],[1920,1080,1920,1080,2],[2400,1000,1600,1000,1],[2400,1000,1600,1000,1.5],[0,0,100,100,2]]
  .map(a => ritaglioZoom(...a).map(x => Math.round(x * 10) / 10))))""")
        self.assertEqual(tagli, [[0, 0], [25, 25], [0, 0], [0, 16.7], [0, 0]])

    def _motore(self, codice):
        app = (ROOT / "ui_web" / "app.js").read_text(encoding="utf-8")
        return self._node(app[app.index("function vistaFormato("):app.index("function collegaFormato(")] + codice)

    def test_formati_senza_deformare_quello_che_promettono(self):
        esiti = self._motore("""
const punto = (v, p) => v.scala.map((s, i) => { const x = p[i] * s; return v.curva[i] * x + (1 - v.curva[i]) * x * Math.abs(x); });
// quanto è larga rispetto all'alta una piccola forma quadrata disegnata in quel punto dello schermo (1 = non deformata)
const forma = (t, [w, h], p, z, c) => { const v = vistaFormato(t, w, h, 1600, 900, z, c), e = .001;
  const dx = punto(v, [p[0] + e, p[1]])[0] - punto(v, [p[0] - e, p[1]])[0], dy = punto(v, [p[0], p[1] + e])[1] - punto(v, [p[0], p[1] - e])[1];
  return Math.round(100 * (dy * h / 900) / (dx * w / 1600)) / 100; };
const q = [400, 300], cine = [2400, 1000], bordo = (t, m, z, c) => punto(vistaFormato(t, ...m, 1600, 900, z, c), [1, 1]).map(x => Math.round(100 * x) / 100);
let cresce = true; for (const m of [q, cine, [300, 900]]) { let prima = [-9, -9]; for (let p = -1; p <= 1.001; p += .05) { const s = punto(vistaFormato("graduale", ...m, 1600, 900, 1, 1), [p, p]); cresce &&= s[0] > prima[0] && s[1] > prima[1]; prima = s; } }
console.log(JSON.stringify({originale: [forma("originale", q, [0, 0]), forma("originale", q, [.5, .5]), bordo("originale", q)],
  riempi: [forma("riempi", cine, [.9, .9]), bordo("riempi", cine)], zoom: [forma("zoom", cine, [.3, .3], 1.5), bordo("zoom", cine, 1)],
  allunga: [forma("allunga", q, [0, 0]), bordo("allunga", q)],
  graduale: [forma("graduale", q, [0, 0], 1, 1), forma("graduale", cine, [0, 0], 1, 1), forma("graduale", q, [0, 0], 1, 0), bordo("graduale", q, 1, 1), bordo("graduale", cine, 1, 1)],
  cresce, vuoto: vistaFormato("riempi", 0, 0, 10, 10)}))""")
        self.assertEqual(esiti, {
            "originale": [1, 1, [1.33, 1]], "riempi": [1, [0.74, 1]], "zoom": [1, [1, 1.35]], "allunga": [1.33, [1, 1]],
            "graduale": [1, 1, 1.33, [1, 1], [1, 1]], "cresce": True, "vuoto": {"scala": [1, 1], "curva": [1, 1]}})

    def test_elaborazione_si_spegne_solo_se_il_dispositivo_non_regge(self):
        esiti = self._motore("""
const nodo = () => ({style: {}, setAttribute() {}, addEventListener() {}, remove() { this.tolto = true; }, replaceChildren() {}});
const gl = new Proxy({}, {get: (_, n) => typeof n === "string" && n === n.toUpperCase() ? 1 : () => ({loseContext() {}})});
globalThis.document = {createElement: () => Object.assign(nodo(), {getContext: () => gl})}; globalThis.window = {devicePixelRatio: 1};
const giro = (salto) => { let chiama, rinunce = 0, tele = [];
  const tracce = Object.assign([{mode: "showing", activeCues: []}], {addEventListener() {}});
  const video = {readyState: 4, videoWidth: 640, videoHeight: 360, clientWidth: 1280, clientHeight: 720, offsetLeft: 0, offsetTop: 0, textTracks: tracce,
    addEventListener() {}, after(...x) { tele = x; }, requestVideoFrameCallback(f) { chiama = f; return 1; }, cancelVideoFrameCallback() { chiama = null; }};
  const m = creaMotoreVideo(video, () => rinunce++, () => {}); m.imposta({tipo: "originale", nitidezza: .1});
  const nascosta = tracce[0].mode; let n = 1;
  for (let i = 0; i < 1000 && chiama; i++) chiama(0, {presentedFrames: n += salto(i)});
  const durante = tracce[0].mode; m.ferma(); return [rinunce, nascosta, durante, tracce[0].mode, tele.every(x => x.tolto)]; };
console.log(JSON.stringify([giro(() => 1), giro(i => i % 10 ? 1 : 2), giro(i => i < 100 ? 2 : 1), giro(() => 2)]))""")
        bene = [0, "hidden", "hidden", "showing", True]
        self.assertEqual(esiti, [bene, bene, bene, [1, "hidden", "showing", "showing", True]])

    def test_nomi_delle_tracce_in_una_lingua_sola(self):
        app = (ROOT / "ui_web" / "app.js").read_text(encoding="utf-8")
        funzione = app[app.index("function nomeTraccia("):app.index("function caricaHlsLocale(")]
        nomi = self._node('const LINGUA_WEB = "it";' + funzione + """
console.log(JSON.stringify([["Italian - AAC - Stereo - Default","ita"],["Commento - Italian - AC3","ita"],["Traccia 2",""],["Boh","xx-??"]]
  .map(([nome, lingua]) => nomeTraccia({nome, lingua}))))""")
        self.assertEqual(nomi, ["Italiano · AAC · Stereo", "Italiano · Commento · AC3", "Traccia 2", "Boh · xx-??"])

    def _node(self, codice):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        r = subprocess.run([node, "-e", codice], capture_output=True, text=True, encoding="utf-8", timeout=20)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_vetrina_film_iniziato_dice_riprendi(self):
        app = (ROOT / "ui_web" / "app.js").read_text(encoding="utf-8")
        etichetta = app[app.index("function puntoRipresa("):app.index("// Titoli presi da internet")]
        a = app.index('        ${guarda ? `<button type="button" class="b b-primario b-play" data-guarda=', app.index('$("#hero-testi").innerHTML'))
        pulsante = app[a:app.index("\n", a)]
        azione = app[app.index("function azioneHero("):app.index("function avviaHero(")]
        testi = self._node("const tr=(k,f)=>f,esc=String,ICONE={play:''},sxey=(s,e)=>`S${s}E${e}`;" + etichetta + azione
                           + "const f=(t,riprese=[])=>{const guarda=azioneHero(t,riprese);return `" + pulsante + "`.replace(/<[^>]*>/g,'').trim();};"
                           + "console.log(JSON.stringify([f({tipo:'film',id:'f',percentuale:21}),f({tipo:'film',id:'f'}),"
                           + "f({tipo:'serie',id:'s',azione:{st:1,ep:3}}),"
                           + "f({tipo:'film',id:'f',percentuale:21},[{film:'f',punto_s:80}]),"
                           + "f({tipo:'film',id:'f',percentuale:21},[{film:'f',punto_s:0}]),"
                           + "f({tipo:'serie',id:'s',azione:{st:0,ep:3,nuovo:true}})]))")
        self.assertEqual(testi, ["Resume", "Watch", "Resume S1E3", "Resume 1:20", "Watch", "Watch S0E3"])

    def test_scheda_anime_accende_anime_nel_menu(self):
        app = (ROOT / "ui_web" / "app.js").read_text(encoding="utf-8")
        funzione = app[app.index("function segnaMenu("):app.index("async function vai(")]
        accese = self._node("""const voci = ["home","serie","anime"].map(p => ({dataset:{pagina:p}, on:false, aria:null,
  classList:{toggle(_, v) { this.o.on = v; }}, setAttribute(_, v) { this.aria = v; }, removeAttribute() { this.aria = null; }}));
voci.forEach(v => v.classList.o = v); const $$ = () => voci, window = {};""" + funzione + """
const stato = () => voci.filter(v => v.on && v.aria === "page").map(v => v.dataset.pagina).join();
segnaMenu("serie"); const prima = stato(); segnaMenu("anime"); console.log(JSON.stringify([prima, stato()]));""")
        self.assertEqual(accese, ["serie", "anime"])
        scheda = app[app.index("async function paginaSerie("):]
        self.assertIn('if (s.tipo === "anime") segnaMenu("anime");', scheda[:scheda.index("contenuto.innerHTML = `<div class=\"pagina\">")])

    def test_zero_minuti_senza_barra(self):
        js = (ROOT / "ui_web" / "pagine.js").read_text(encoding="utf-8")
        barre = js[js.index("function barre("):js.index("function miniPoster(")]
        larghezze = self._node("const esc=String;" + barre + """
console.log(JSON.stringify([...barre([{nome:"a",valore:0,testo:"0"},{nome:"b",valore:1,testo:"1"},
{nome:"c",valore:200,testo:"200"}]).matchAll(/width:([\\d.]+)%/g)].map(m => Number(m[1]))))""")
        self.assertEqual(larghezze, [0, 2, 100])

    def test_comandi_nascosti_del_player_non_si_vedono(self):
        """Every player control marked hidden must have no box, on PC and phone. `hidden` alone proves nothing."""
        browser = browser_chromium()
        if not browser:
            self.skipTest("Browser Chromium non disponibile")
        app = (ROOT / "ui_web" / "app.js").read_text(encoding="utf-8")
        icone = app[app.index("const PIC = {"):]
        icone = icone[:icone.index("\n};") + 3] + app[app.index("let COMANDI ="):app.index("let PLAYER = null")]
        a = app.index('  root.innerHTML = `\n    <button type="button" class="player-chiudi"')
        struttura = app[a:app.index("  document.body.appendChild(root);", a)]
        interno = ('<!doctype html><meta charset="utf-8"><style>'
                   + (ROOT / "ui_web" / "app.css").read_text(encoding="utf-8") + "</style><body><script>"
                   + "const $=(s,r=document)=>r.querySelector(s),tr=(k,f)=>f,esc=String;" + icone + """
const visibili = {}, nome = "Film";
for (const classe of ["player-web player-pc", "player-web player-telefono", "player-web"]) {
  const root = document.createElement("section"); root.className = classe;
""" + struttura + """
  document.body.appendChild(root);
  const nascosti = [...root.querySelectorAll("[hidden]")];
  visibili[classe] = {provati: nascosti.length, visti: nascosti.filter(e => !e.parentElement.closest("[hidden]")
    && getComputedStyle(e).display !== "none").map(e => e.dataset.azione || e.className || Object.keys(e.dataset)[0])};
  root.remove();
}
document.body.innerHTML = '<pre id="esito">ESITO' + JSON.stringify(visibili) + "FINE</pre>";
</script>""")
        with tempfile.TemporaryDirectory() as cartella:
            file = Path(cartella) / "prova.html"
            file.write_text(interno, encoding="utf-8")
            r = subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-first-run", "--window-size=1280,800",
                                "--virtual-time-budget=4000", f"--user-data-dir={Path(cartella) / 'profilo'}",
                                "--dump-dom", file.as_uri()], capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=90)
        if 'id="esito">ESITO' not in (r.stdout or ""):
            raise RuntimeError((r.stdout or "")[-800:] + (r.stderr or "")[-800:])
        esito = json.loads(r.stdout.split('id="esito">ESITO')[1].split("FINE</pre>")[0])
        if any(v["provati"] < 3 for v in esito.values()):
            raise RuntimeError(f"fixture: {esito}")
        self.assertEqual({k: v["visti"] for k, v in esito.items() if v["visti"]}, {})


class ProveProtezioniMutazioni(Base):
    """AP26.02: conditions that could be inverted without any test noticing."""

    def test_candidati_esclude_solo_episodi_andati_avanti_mentre_dormivi(self):
        file = {}
        for n in (1, 2):
            file[n] = str(self.radice / f"{n}.mkv")
            Path(file[n]).write_bytes(b"x")
        with (patch.object(pulizia_visti, "stato", return_value={"tieni": []}),
              patch.object(media, "libreria", return_value=({"Serie": {1: file}}, [])),
              patch.object(visti, "carica", return_value=VUOTO), patch.object(pulizia_visti, "dai_lettori", return_value=set()),
              patch.object(visti, "episodi_visti", return_value={(1, 1), (1, 2)}),
              patch.object(visti, "in_corso_di_nuovo", return_value=False),
              patch("core.sonno.titoli_recenti", return_value={"Serie S01E01"})):
            self.assertEqual([v["episodio"] for v in pulizia_visti.candidati(str(self.radice))], [2])

    def test_ritorno_versione_non_copia_file_danneggiati(self):
        cartella = self.radice / "principale"
        cartella.mkdir()
        (cartella / "visti.json").write_text('{"nuovo": 1}', encoding="utf-8")
        (cartella / "preferenze.json").write_text('{"troncato": ', encoding="utf-8")
        for nome in ("visti.json", "preferenze.json"):
            (self.radice / nome).write_text('{"vecchio": 1}', encoding="utf-8")
        with (patch.object(rollback, "_migrato", return_value=True),
              patch.object(rollback, "_file_personali_principale", return_value=(
                  str(self.radice), str(cartella), ["assente.json", "preferenze.json", "visti.json"]))):
            self.assertEqual(rollback.esporta_per_versione_precedente(lambda *_: None), ["visti.json"])
        self.assertEqual(json.loads((self.radice / "visti.json").read_text(encoding="utf-8")), {"nuovo": 1})
        self.assertEqual(json.loads((self.radice / "preferenze.json").read_text(encoding="utf-8")), {"vecchio": 1})

    def test_ritorno_versione_solo_se_i_dati_sono_migrati(self):
        for voci, atteso in (([], False), ([{"id": "principale"}], False), ([{"id": "altro", "dati_migrati": True}], False),
                             ([{"id": "principale", "dati_migrati": True}], True)):
            with patch.object(rollback.profili, "elenco", return_value=voci):
                self.assertIs(rollback._migrato(), atteso)

    def test_preferenze_del_principale_non_passano_agli_altri_profili(self):
        chiave = "consigli_scartati"
        self.assertIn(chiave, impostazioni.CHIAVI_PERSONALI)
        globale = {chiave: ["n:privato"], "cartella_media": "X"}
        for profilo, atteso in (("principale", ["n:privato"]), ("altro", None)):
            preferenze = self.radice / f"pref-{profilo}.json"
            impostazioni._cache.update(firma=None, dati=None)
            self.addCleanup(impostazioni._cache.update, firma=None, dati=None)
            percorso = self.radice / "impostazioni.json"
            percorso.write_text(json.dumps(globale), encoding="utf-8")
            with (patch.object(impostazioni, "_file", return_value=str(percorso)),
                  patch.object(impostazioni, "_file_preferenze", return_value=str(preferenze)),
                  patch.object(impostazioni, "_file_preferenze_legacy", return_value=str(self.radice / "manca.json")),
                  patch.object(impostazioni, "_profilo_id", return_value=profilo),
                  patch.object(impostazioni, "_firma", return_value=((1, profilo), profilo, None))):
                dati = impostazioni.carica()
                self.assertEqual(dati.get(chiave) or None, atteso, profilo)
                self.assertEqual(dati["cartella_media"], "X")

    def test_preferenze_di_versioni_senza_profili_valgono_solo_per_il_principale(self):
        chiave, legacy = "consigli_scartati", self.radice / "legacy.json"
        legacy.write_text(json.dumps({chiave: ["n:privato"]}), encoding="utf-8")
        for profilo, atteso in (("principale", ["n:privato"]), ("altro", None)):
            preferenze = self.radice / f"nuove-{profilo}.json"
            percorso = self.radice / f"globali-{profilo}.json"
            percorso.write_text('{"cartella_media": "X"}', encoding="utf-8")
            self.addCleanup(impostazioni._cache.update, firma=None, dati=None)
            with (patch.object(impostazioni, "_file", return_value=str(percorso)),
                  patch.object(impostazioni, "_file_preferenze", return_value=str(preferenze)),
                  patch.object(impostazioni, "_file_preferenze_legacy", return_value=str(legacy)),
                  patch.object(impostazioni, "_profilo_id", return_value=profilo),
                  patch.object(impostazioni, "_firma", return_value=((1, profilo), profilo, None))):
                impostazioni._cache.update(firma=None, dati=None)
                self.assertEqual(impostazioni.carica().get(chiave) or None, atteso, f"carica {profilo}")
                impostazioni.salva({"cartella_media": "Y", "uscite_extra": False})
                salvate = json.loads(preferenze.read_text(encoding="utf-8"))
            self.assertEqual((salvate.get(chiave), salvate["uscite_extra"]), (atteso, False), f"salva {profilo}")
            self.assertEqual(json.loads(percorso.read_text(encoding="utf-8")), {"cartella_media": "Y"})

    def test_ignora_file_dubbio_una_volta_sola(self):
        voce = {"sorgente": str(self.radice / "x.mkv")}
        stato = {"da_controllare": {voce["sorgente"]: voce}, "ignorati": []}
        with patch.object(raccolta, "stato", return_value=stato), patch.object(raccolta, "salva_stato"):
            raccolta.ignora(voce)
            stato["da_controllare"][voce["sorgente"]] = voce
            raccolta.ignora(voce)
        self.assertEqual((stato["ignorati"], stato["da_controllare"]), ([voce["sorgente"]], {}))


if __name__ == "__main__":
    unittest.main()
