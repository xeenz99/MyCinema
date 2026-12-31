"""Cleanup on a real folder: what may be proposed or removed, and everything that must stay."""
import os
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import pulizia_visti, riprese, sonno, visioni, visti  # noqa: E402
from prove.prove_sottotitoli_scaricati import Cartella  # noqa: E402


class Libreria(Cartella):
    def setUp(self):
        super().setUp()
        self.lib = self.dir / "libreria"
        self.applica(patch.object(pulizia_visti, "dai_lettori", return_value={}))
        self.applica(patch.dict(pulizia_visti._visti_da, clear=True))

    def file(self, rel, contenuto=b"x" * 10):
        p = self.lib / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(contenuto)
        return p

    def restano(self):
        return sorted(p.relative_to(self.lib).as_posix() for p in self.lib.rglob("*") if p.is_file())



class TitoliRecuperati(Libreria):
    """Owner, 29 Dec: after a Windows rollback the marks come back, but deleting those videos needs his yes."""
    def setUp(self):
        super().setUp()
        visioni._letto = None
        self.addCleanup(setattr, visioni, "_letto", None)
        self.ep = {n: self.file(f"Serie TV/Dark/Stagione 01/Dark - S01E0{n}.mkv", b"x" * (10 + n)) for n in range(1, 5)}
        self.film = self.file("Film/Ultron (2015).mkv")
        self.quando = time.time() - 3 * 86400

    def voce(self, n, quando=None):
        if n == "film":
            return {"tipo": "film", "titolo": "Ultron", "anno": 2015, "quando": quando or self.quando, "finito": True}
        return {"tipo": "episodio", "serie": "Dark", "stagione": 1, "episodio": n, "quando": quando or self.quando, "finito": True}

    def recupera(self, *quali):
        riprese._spunte_recuperate([self.voce(n) for n in quali])

    def giro(self):
        """What the automatic cleanup does: (deletes, has to ask, asks now for the first time)."""
        chiedere = []
        via = pulizia_visti.da_cancellare_in_automatico(str(self.lib), da_chiedere=chiedere)
        nuovi = pulizia_visti.aggiorna_da_decidere(chiedere)
        return [sorted(Path(v["percorso"]).name for v in x) for x in (via, pulizia_visti.da_decidere(), nuovi)]

    def test_si_chiede_una_volta_e_si_cancella_solo_con_un_si(self):
        self.recupera(1, 2, "film")
        self.assertEqual(visti.episodi_visti(visti.carica(), "Dark"), {(1, 1), (1, 2)})
        self.assertTrue(visti.film_visto(visti.carica(), "Ultron", 2015))
        # 2 is the last one watched: the usual rule keeps it, so there is nothing to ask about it.
        attesi = ["Dark - S01E01.mkv", "Ultron (2015).mkv"]
        self.assertEqual(self.giro(), [[], attesi, attesi])
        self.assertEqual(self.giro(), [[], attesi, []])
        self.assertEqual(pulizia_visti.decidi([str(self.film)], False), 1)
        self.assertEqual(self.giro(), [[], attesi[:1], []])
        self.assertEqual(pulizia_visti.decidi([str(self.ep[1])], True), 1)
        self.assertEqual(self.giro(), [attesi[:1], [], []])
        self.assertIn(pulizia_visti._norma(str(self.film)), pulizia_visti.tenuti())
        # Yes is not above the other rules: kept afterwards by hand, it stays.
        pulizia_visti.tieni([str(self.ep[1])])
        self.assertEqual(self.giro(), [[], [], []])

    def test_il_si_vale_per_quel_file(self):
        self.recupera(1, 2)
        self.giro()
        self.ep[1].write_bytes(b"another video")
        self.assertEqual(pulizia_visti.decidi([str(self.ep[1])], True), 0)   # changed after it was shown
        self.assertEqual(self.giro()[0::2], [[], ["Dark - S01E01.mkv"]])      # asked again
        self.assertEqual(pulizia_visti.decidi([str(self.ep[1]), "C:/inventato.mkv"], True), 1)
        self.assertEqual(self.giro()[0], ["Dark - S01E01.mkv"])
        self.ep[1].write_bytes(b"yet another one")
        self.assertEqual(self.giro()[0], [])

    def test_visto_di_nuovo_o_tolto_dopo(self):
        visti.segna("Dark", 1, 3, False)               # «not watched» today: later than the recovered viewing
        visti.segna_film("Ultron", False, 2015)
        self.recupera(1, 2, 3, "film")
        self.assertEqual(visti.episodi_visti(visti.carica(), "Dark"), {(1, 1), (1, 2)})
        self.assertFalse(visti.film_visto(visti.carica(), "Ultron", 2015))
        # Marked by hand or really watched already: the date stays and nothing is asked.
        visti.segna("Dark", 1, 1)
        self.recupera(1)
        self.assertEqual(visti.carica()["serie"]["dark"]["episodi"]["1x1"], "manuale")
        self.assertEqual(self.giro(), [["Dark - S01E01.mkv"], [], []])

    def test_storico_ricostruito_in_altro_modo_non_si_chiede(self):
        """Marks rebuilt from the Settings (Hunter x Hunter) have the same date but were never part of this question."""
        for n in (1, 2):
            visti.segna("Dark", 1, n, data=visti.RECUPERATO)
        self.assertEqual(self.giro(), [[], [], []])

    def test_scelte_illeggibili_niente_spunte(self):
        Path(pulizia_visti._file_stato()).parent.mkdir(parents=True, exist_ok=True)
        Path(pulizia_visti._file_stato()).write_text("{", encoding="utf-8")
        with self.assertLogs(level="ERROR"):
            self.recupera(1)
        self.assertEqual(visti.episodi_visti(visti.carica(), "Dark"), set())


class AndatiAvantiDaSoli(Libreria):
    """Owner, 31 Dec: asleep with Loki on, the episodes went on by themselves and the cleanup deleted them."""
    def setUp(self):
        super().setUp()
        visioni._letto = None
        self.addCleanup(setattr, visioni, "_letto", None)
        self.applica(patch.object(visioni, "guardato_davvero", return_value=True))
        self.ep = {n: self.file(f"Serie TV/Loki/Stagione 01/Loki - S01E0{n}.mkv", b"x" * (10 + n)) for n in range(1, 7)}
        for n in range(1, 6):
            visti.segna("Loki", 1, n, True, data="2026-12-28T02:00:00+01:00")

    def da_soli(self, *quali):
        for n in quali:
            sonno._da_solo(f"Loki S01E0{n}", time.time())

    def giro(self):
        chiedere = []
        via = pulizia_visti.da_cancellare_in_automatico(str(self.lib), da_chiedere=chiedere)
        nuovi = pulizia_visti.aggiorna_da_decidere(chiedere)
        return [sorted(int(Path(v["percorso"]).stem[-1]) for v in x) for x in (via, pulizia_visti.da_decidere(), nuovi)]

    def test_non_si_cancellano_e_si_chiede_una_volta(self):
        self.assertEqual(self.giro(), [[1, 2, 3, 4], [], []])
        self.da_soli(3, 4, 5)
        self.assertEqual(self.giro(), [[1], [3, 4], [3, 4]])   # 2 is where one falls asleep: it waits; 5 has nothing after it
        self.assertEqual(self.giro()[2], [])
        proposti = {v["episodio"]: v["sicuro"] for v in pulizia_visti.candidati(str(self.lib))}
        self.assertEqual(proposti, {1: True, 2: True, 3: False, 4: False, 5: False})   # by hand they can be chosen, never ticked

    def test_non_li_ho_visti(self):
        self.da_soli(3, 4, 5)
        self.giro()
        self.assertEqual(pulizia_visti.decidi([str(self.ep[3]), str(self.ep[4])], False), 2)
        self.assertEqual(visti.episodi_visti(visti.carica(), "Loki"), {(1, 1), (1, 2), (1, 5)})
        self.assertEqual(sorted(sonno.andati_da_soli()), ["Loki S01E05"])
        self.assertEqual(self.giro()[:2], [[1], []])
        for n in (3, 4):   # watched for real afterwards, they follow the normal rules
            visti.segna("Loki", 1, n, True, data="2026-12-29T21:00:00+01:00")
        self.assertEqual(self.giro()[0], [1, 2, 3])

    def test_li_ho_visti(self):
        self.da_soli(3, 4)
        self.giro()
        self.assertEqual(pulizia_visti.decidi([str(self.ep[3]), str(self.ep[4])], True), 2)
        self.assertEqual(self.giro(), [[1, 2, 3, 4], [], []])

    def test_serie_finita_e_segnati_a_mano(self):
        visti.segna("Loki", 1, 6, True, data="2026-12-28T03:00:00+01:00")
        self.da_soli(5, 6)
        self.assertEqual(self.giro()[:2], [[1, 2, 3], [5, 6]])   # the last ones too are asked, none goes by itself
        visti.segna("Loki", 1, 6, False)
        visti.segna("Loki", 1, 6, True)                          # ticked by hand: the person decides
        self.assertEqual(self.giro()[:2], [[1, 2, 3], [5]])

    def test_annunciati_prima_e_si_possono_tenere(self):
        def giro(t, subito=False):
            pronti, nuovi = pulizia_visti.annuncia(pulizia_visti.da_cancellare_in_automatico(str(self.lib)), subito, adesso=t)
            return [sorted(v["episodio"] for v in x) for x in (pronti, nuovi)]
        self.assertEqual(giro(1000), [[], [1, 2, 3, 4]])
        self.assertEqual(giro(1000 + 3599, True), [[], []])            # said once
        self.assertEqual(giro(1000 + 3600, True), [[1, 2, 3, 4], []])   # «at once» still leaves an hour
        self.assertEqual(giro(1000 + 3600), [[], []])
        self.assertEqual(sorted(v["titolo"][-1] for v in pulizia_visti.in_partenza()), ["1", "2", "3", "4"])
        pulizia_visti.tieni([str(self.ep[2])])
        self.assertEqual(sorted(v["titolo"][-1] for v in pulizia_visti.in_partenza()), ["1", "3", "4"])
        self.ep[3].unlink()
        self.ep[3].write_bytes(b"another copy")                          # not the file that was announced
        self.assertEqual(giro(1000 + 12 * 3600), [[1, 4], [3]])
        pulizia_visti.scorda_annunci()                                  # turned off and on again
        self.assertEqual(giro(1000 + 13 * 3600), [[], [1, 3, 4]])
        self.assertEqual(giro(500), [[], [1, 3, 4]])                     # the clock went back: said again

    def test_registro_illeggibile_niente_cancellazioni(self):
        Path(sonno._file_da_soli()).write_text("{rotto", encoding="utf-8")
        with self.assertLogs(level="WARNING"):
            self.assertEqual(self.giro()[0], [])


class SoloSeGuardato(Libreria):
    """Owner, 25 Dec: a film cut after 52 minutes was taken as watched and deleted for ever."""
    def setUp(self):
        super().setUp()
        self.film = self.file("Film/Ultron (2015).mkv")
        self.voce = {"tipo": "film", "titolo": "Ultron", "anno": 2015, "percorso": str(self.film)}
        self.ora = time.time() - 3 * 86400
        visioni._letto = None
        self.addCleanup(setattr, visioni, "_letto", None)

    def guarda(self, *punti, finito=False):
        """(clock, position): what the TV sends."""
        for t, pos in punti:
            riprese.registra([dict(self.voce, posizione_s=pos, durata_s=8475, quando=self.ora + t, finito=finito)], "TV")

    def via(self):
        visti.segna_film("Ultron", True, 2015, data="2026-12-20T22:56:00+01:00")
        return [x["titolo"] for x in pulizia_visti.da_cancellare_in_automatico(str(self.lib), subito=True)]

    def test_episodi_uniti_e_scansione_unica(self):
        from core import media
        p = self.file("Serie TV/Prova/Stagione 01/Prova - S01E01-E03.mkv")
        for ep in (1, 2):
            visti.segna("Prova", 1, ep)
        with patch.object(media, "elenco_locale", wraps=media.elenco_locale) as elenco:
            self.assertEqual(pulizia_visti.da_cancellare_in_automatico(str(self.lib)), [])
            self.assertEqual(elenco.call_count, 1)
        self.assertEqual(pulizia_visti.candidati(str(self.lib)), [])
        visti.segna("Prova", 1, 3)
        self.assertEqual([x["percorso"] for x in pulizia_visti.da_cancellare_in_automatico(str(self.lib))], [str(p)])

    def test_omonimi_e_vecchie_sessioni(self):
        visioni.aggiungi(dict(self.voce, anno=1984), 4500, self.ora, "TV")
        visioni.aggiungi(dict(self.voce, anno=None), 4500, self.ora + 4500, "TV")
        visioni.aggiungi(self.voce, 10, self.ora + 4510, "TV")
        self.assertFalse(visioni.guardato_davvero("Ultron", 8475, 2015))
        self.assertTrue(visioni.guardato_davvero("Ultron", 8475, 1984))

    def test_film_guardato_con_grafia_diversa_stesso_anno(self):
        ant = self.file("Film/Ant-Man (2015).mkv")
        voce = {"tipo": "film", "titolo": "ANT MAN", "anno": 2015, "percorso": str(ant)}
        import datetime as dt
        visti.segna_film("Ant-Man", True, 2015, data=dt.datetime.fromtimestamp(self.ora, dt.timezone.utc).isoformat())
        # Other editions, missing year, or a genuine different title cannot count.
        visioni.aggiungi(dict(voce, anno=2018), 5000, self.ora, "TV")
        visioni.aggiungi(dict(voce, anno=None), 5000, self.ora, "TV")
        visioni.aggiungi(dict(voce, titolo="Ant Man and the Wasp"), 5000, self.ora, "TV")
        visioni.aggiungi(voce, 100, self.ora, "TV")
        with patch.object(riprese, "di", return_value={"durata_s": 8000}):
            self.assertEqual(pulizia_visti.da_cancellare_in_automatico(str(self.lib)), [])
            visioni.aggiungi(voce, 3500, self.ora + 3500, "TV")
            self.assertEqual([x["percorso"] for x in pulizia_visti.da_cancellare_in_automatico(
                str(self.lib))], [str(ant)])
            # A second local copy still blocks cleanup.
            self.file("Film/Ant Man (2015).mp4")
            self.assertEqual(pulizia_visti.da_cancellare_in_automatico(str(self.lib)), [])
        self.assertTrue(ant.is_file())

    def test_lista_occupata_non_perde_titoli(self):
        from core import da_vedere, registri
        for nome in ("A", "B"):
            da_vedere.aggiungi({"tipo": "film", "nome": nome})
        with patch.object(registri, "_apri", side_effect=PermissionError("busy")), self.assertRaises(registri.Illeggibile):
            da_vedere.aggiungi({"tipo": "film", "nome": "C"})
        self.assertEqual([x["nome"] for x in da_vedere.elenco()], ["A", "B"])

    def test_interrotto_a_meta_resta(self):
        self.guarda(*((t, t) for t in range(0, 3130, 10)))
        self.guarda((3140, 8475), finito=True)
        self.assertEqual(self.via(), [])

    def test_guardato_tutto_se_ne_va(self):
        self.guarda(*((t, t) for t in range(0, 8480, 10)))
        self.assertEqual(self.via(), ["Ultron (2015)"])

    def test_film_tv_convertito_completato_candidato_dopo_giorno(self):
        import datetime as dt
        for t in range(0, 121, 10):
            # Two transport paths send the same progress during converted playback.
            with patch("core.riprese.time.time", return_value=self.ora + t):
                riprese.registra([dict(self.voce, posizione_s=t, durata_s=120,
                                      quando=self.ora + t)], "MyCinema", fallback_nativo=True)
            with patch("core.riprese.time.time", return_value=self.ora + t + .1):
                riprese.registra([dict(self.voce, posizione_s=t, durata_s=120,
                                      quando=self.ora + t + .1)], "TV Samsung")
        self.assertTrue(riprese.di(self.voce)["finito"])
        self.assertTrue(visioni.guardato_davvero("Ultron", 120, 2015))
        visti.segna_film("Ultron", True, 2015,
                         data=dt.datetime.fromtimestamp(self.ora + 120, dt.timezone.utc).isoformat())
        self.assertEqual([x["percorso"] for x in pulizia_visti.da_cancellare_in_automatico(
            str(self.lib))], [str(self.film)])
        self.assertTrue(self.film.is_file())  # candidate only, never delete fixture

    def test_a_velocita_doppia_vale(self):
        self.guarda(*((t, 2 * t) for t in range(0, 4240, 10)))
        self.assertEqual(self.via(), ["Ultron (2015)"])

    def test_riaperto_per_pochi_secondi_resta(self):
        self.guarda(*((t, t) for t in range(0, 8480, 10)))
        self.guarda((9000, 4.6))
        self.assertEqual(self.via(), [])

    def test_segnato_a_mano_decide_la_persona(self):
        visti.segna_film("Ultron", True, 2015)
        self.assertEqual([x["titolo"] for x in pulizia_visti.da_cancellare_in_automatico(str(self.lib), subito=True)], ["Ultron (2015)"])


class ProveProposte(Libreria):
    def setUp(self):
        super().setUp()
        self.ep = [self.file(f"Serie TV/Dark/Stagione 01/Dark - S01E{n:02d}.mkv") for n in range(1, 5)]
        self.thor, self.dune = self.file("Film/Thor (2011).mkv"), self.file("Film/Dune (2021).mkv")
        for n in (1, 2):
            visti.segna("Dark", 1, n, True)
        visti.segna_film("Thor", True, 2011)

    def titoli(self, solo_sicuri=False):
        return [c["titolo"] for c in pulizia_visti.candidati(str(self.lib)) if c["sicuro"] or not solo_sicuri]

    def test_solo_i_visti_e_mai_quelli_protetti(self):
        self.assertEqual(self.titoli(), ["Dark S01E01", "Dark S01E02", "Thor (2011)"])
        pulizia_visti.tieni([str(self.thor)])
        pulizia_visti.tieni([str(self.thor)])
        self.assertEqual(len(pulizia_visti.stato()["tieni"]), 1)
        with patch.object(sonno, "titoli_recenti", return_value={"Dark S01E02"}):
            self.assertEqual(self.titoli(), ["Dark S01E01"])
        pulizia_visti.non_tenere([str(self.thor)])
        self.assertIn("Thor (2011)", self.titoli())
        self.assertEqual(pulizia_visti.candidati(str(self.dir / "manca")), [])

    def test_aperto_con_un_lettore_e_solo_un_forse(self):
        with patch.object(pulizia_visti, "dai_lettori", return_value={os.path.normcase(os.path.abspath(self.dune)): time.time()}):
            self.assertIn("Dune (2021)", self.titoli())
            self.assertNotIn("Dune (2021)", self.titoli(solo_sicuri=True))

    def test_avviso_dopo_il_ripensamento_e_non_troppo_spesso(self):
        ora = [1000.0]
        with patch.object(pulizia_visti.time, "monotonic", side_effect=lambda: ora[0]):
            self.assertEqual(pulizia_visti.da_avvisare(str(self.lib)), [])
            self.assertAlmostEqual(pulizia_visti.avviso_in_attesa(), 300)
            ora[0] += 200
            visti.segna("Dark", 1, 1, False)   # undone in time
            self.assertEqual(pulizia_visti.da_avvisare(str(self.lib)), [])
            ora[0] += 101
            self.assertEqual([c["titolo"] for c in pulizia_visti.da_avvisare(str(self.lib))], ["Dark S01E02", "Thor (2011)"])
            self.assertEqual(pulizia_visti.da_avvisare(str(self.lib)), [])

    def test_cancella_porta_via_i_sottotitoli_ma_non_i_file_di_altri(self):
        self.file("Serie TV/Dark/Stagione 01/Dark - S01E01.ita.srt")
        self.file("Serie TV/Dark/Stagione 01/Dark - S01E010.srt")
        self.file("Serie TV/Dark/Stagione 01/Dark - S01E01.zip")
        voci = [c for c in pulizia_visti.candidati(str(self.lib)) if c["episodio"] == 1]
        with patch.object(pulizia_visti, "_nel_cestino", side_effect=lambda f: [os.remove(x) for x in f] or True):
            liberati, falliti = pulizia_visti.cancella(voci, cartella=str(self.lib), log=lambda _m: None)
        self.assertEqual((liberati, falliti, pulizia_visti.stato()["liberati"]), (20, [], 20))
        restano = [Path(r).name for r in self.restano()]
        self.assertNotIn("Dark - S01E01.mkv", restano)
        self.assertNotIn("Dark - S01E01.ita.srt", restano)
        self.assertLessEqual({"Dark - S01E010.srt", "Dark - S01E01.zip", "Dark - S01E02.mkv"}, set(restano))

    def test_un_errore_non_ferma_gli_altri_e_le_cartelle_vuote_spariscono(self):
        voci = pulizia_visti.candidati(str(self.lib))
        (self.lib / "Vuota" / "Dentro").mkdir(parents=True)
        vero = os.remove

        def rimuovi(p):
            if "E01" in str(p):
                raise PermissionError("aperto")
            vero(p)
        with patch.object(pulizia_visti.os, "remove", side_effect=rimuovi):
            _, falliti = pulizia_visti.cancella(voci, cestino=False, cartella=str(self.lib), log=lambda _m: None)
        self.assertEqual([v["titolo"] for v, _ in falliti], ["Dark S01E01"])
        self.assertFalse(self.thor.exists())
        self.assertTrue(self.ep[0].exists() and self.dune.exists() and not (self.lib / "Vuota").exists())


class ProveResidui(Libreria):
    def setUp(self):
        super().setUp()
        # An old history, not yet enrolled in the independent register.
        self.storico = {"serie": {"dark": {"nome": "Dark", "episodi": {"1x1": "2026-01-01"}}}, "film": {}, "tolti": {}}
        self.applica(patch.object(visti, "carica", side_effect=lambda *a, **k: self.storico))

    def residui(self):
        return sorted(Path(v["percorso"]).name for v in pulizia_visti.residui_serie_finite(str(self.lib)))

    def test_solo_cartelle_senza_piu_episodi_e_con_file_conosciuti(self):
        self.file("Serie TV/Dark/Stagione 01/Dark - S01E01.srt"), self.file("Serie TV/Dark/poster.jpg"), self.file("Serie TV/Dark/sample.mkv")
        self.file("Serie TV/Mai vista/poster.jpg")
        self.assertEqual(self.residui(), ["Dark - S01E01.srt", "poster.jpg", "sample.mkv"])
        pulizia_visti.tieni([str(self.lib / "Serie TV/Dark/poster.jpg")])
        self.assertEqual(self.residui(), ["Dark - S01E01.srt", "sample.mkv"])
        for altro in ("Dark - S01E02.mkv", "tesi.docx"):
            with self.subTest(altro):
                p = self.file("Serie TV/Dark/" + altro)
                self.assertEqual(self.residui(), [])
                p.unlink()
        for blocco in ({"revisione_storico": 3}, {"conflitto_inventario": True}):
            with self.subTest(blocco), patch.dict(self.storico, blocco):
                self.assertEqual(self.residui(), [])

    def test_un_sample_enorme_e_un_film(self):
        self.file("Serie TV/Dark/sample.mkv")
        with patch.object(pulizia_visti, "SAMPLE_MAX", 5):
            self.assertEqual(self.residui(), [])


class ProveLettori(Cartella):
    def test_vlc_finiti_e_a_meta(self):
        self.applica(patch.dict(os.environ, {"APPDATA": str(self.dir)}))
        self.assertEqual(pulizia_visti._vlc(), [])
        ini = self.dir / "vlc" / "vlc-qt-interface.ini"
        ini.parent.mkdir()
        ini.write_text("[General]\nx=1\n[RecentsMRL]\nlist=file:///C:/Film/Il%20faro.mkv, file:///C:/Film/Dune.mkv, https://x/y, file:///C:/Film/Senza.mkv\ntimes=0, 83000, 0\n[Altro]\n")
        self.assertEqual([(Path(p.replace("\\", "/")).name, f) for p, f, _ in pulizia_visti._vlc()], [("Il faro.mkv", True), ("Dune.mkv", False), ("Senza.mkv", True)])
        ora = time.time()
        with patch.object(pulizia_visti, "_vlc", return_value=[("a.mkv", True, ora), ("b.mkv", False, ora), ("c.mkv", True, ora - 20 * 86400)]), \
             patch.object(pulizia_visti, "_mpc", return_value=[("d.mkv", True, ora)]):
            self.assertEqual({Path(p).name for p in pulizia_visti.dai_lettori()}, {"a.mkv", "d.mkv"})

    def test_mpc_dal_registro(self):
        chiavi = {r"Software\MPC-HC\MPC-HC\MediaHistory": ["k1", "k2", "k3"], "k1": [("Filename", "a.mkv", 1), ("FilePosition", "0", 1), ("LastOpened", "123.5", 1)],
                  "k2": [("Filename", "b.mkv", 1), ("FilePosition", "77", 1)], "k3": [("Altro", 1, 1)]}

        def apri(radice, nome):
            if nome not in chiavi:
                raise OSError
            return nome

        def voce(k, i):
            if i >= len(chiavi[k]):
                raise OSError
            return chiavi[k][i]
        registro = type(sys)("winreg")
        registro.HKEY_CURRENT_USER, registro.OpenKey, registro.EnumKey, registro.EnumValue = 0, apri, voce, voce
        with patch.dict(sys.modules, {"winreg": registro}):
            v = pulizia_visti._mpc()
        self.assertEqual([(p, f) for p, f, _ in v], [("a.mkv", True), ("b.mkv", False)])
        self.assertEqual(v[0][2], 123.5)


if __name__ == "__main__":
    unittest.main()
