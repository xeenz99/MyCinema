"""Identificazione TMDB con catalogo, cronologia e libreria simulati."""

import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from core import archivio, catalogo, identificazioni, media, rinomina_identificazione as nomi, riprese, tmdb, visti
from core.ui_web import Dati
from core.ui_web_pagine import Pagine


class ProveIdentificazione(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.radice = Path(temp.name)
        self.registro = self.radice / "identificazioni_tmdb.json"
        prova = patch.object(identificazioni, "_file", return_value=self.registro)
        prova.start()
        self.addCleanup(prova.stop)

    def test_root_episode_names_preserve_remake_year_and_pending_proposal(self):
        from core import raccolta
        files = [f"HunterxHunter(2011)_Ep_{n}_ITA.mp4" for n in range(19, 23)]
        files += ["HunterxHunter(1999)_EP19_ITA.mp4",
                  "Anime/HunterxHunter(2011)/Season 2/Episode 3.mkv"]
        for file in files:
            a = catalogo.analizza(file)
            self.assertEqual(a["tipo"], "episodio", file)
            self.assertEqual(catalogo.anno_serie(a["serie"]), "1999" if "1999" in file else "2011")
        self.assertEqual(catalogo.analizza(files[-1])["stagione"], 2)
        self.assertEqual(catalogo.analizza("Film di prova (2011) ITA.mp4")["tipo"], "film")
        self.assertEqual(catalogo.analizza("Film Episode 1 (2011).mp4")["tipo"], "film")
        self.assertEqual(catalogo.analizza("HunterxHunter(2011)_E19_ITA.mp4")["tipo"], "episodio")
        identificazioni.salva("serie", "HunterxHunter", 1999)
        archive = [{"nome": "HunterxHunter", "info": {"fonte": "tmdb", "id": 1999, "nome": "HunterxHunter"}}]

        def lookup(name, id_tmdb=None, **kwargs):
            self.assertIsNone(id_tmdb)  # old unqualified manual association cannot select the remake
            year = catalogo.anno_serie(name)
            return {"id": int(year), "name": "Hunter × Hunter", "premiered": year + "-01-01",
                    "anime": True, "_embedded": {"episodes": [
                        {"season": 1, "number": n} for n in range(19, 23)]}}

        with (patch.object(catalogo, "correzioni", return_value={"serie": {}, "conferma": set(), "escludi": set()}),
              patch.object(tmdb, "attivo", return_value=True),
              patch.object(tmdb, "scheda_serie", side_effect=lookup),
              patch.object(tmdb, "salva_cache"), patch.object(media, "italiano", return_value=True),
              patch.object(media, "_carica_cache", return_value={}), patch.object(media, "_salva_cache")):
            records = media.verifica_nomi(str(self.radice), files[:5], serie_verificate=archive)
        self.assertEqual(len(records), 5)
        for record in records:
            self.assertEqual(record["stato"], media.SICURO, record)
            year = "1999" if "1999" in record["rel"] else "2011"
            self.assertIn(f"Anime/Hunter × Hunter ({year})/Stagione 01/", record["nuovo"])
            self.assertEqual(record["serie"], f"Hunter × Hunter ({year})")
        pending = {"rel": files[0], "tipo": "film", "nuovo": "Film/HunterxHunter (2011).mp4",
                   "dimensione": 42}
        self.assertTrue(raccolta._proposta_tipo_obsoleta(pending))
        self.assertFalse(raccolta.confermabile(pending, str(self.radice)))
        with (patch.object(raccolta, "stato", return_value={"da_controllare": {"p": pending}}),
              patch.object(raccolta, "nuovi", return_value={"src": {files[0]: (42, "p")}})):
            self.assertTrue(raccolta.da_fare(str(self.radice))[0])
        self.assertFalse(raccolta._proposta_tipo_obsoleta(dict(pending, tipo="episodio",
                         serie="Hunter × Hunter (2011)", nuovo=records[0]["nuovo"])))

    def test_wrong_year_cannot_be_authorized_by_old_confirmation(self):
        file = "HunterxHunter(2011)_Ep_19_ITA.mp4"
        with (patch.object(catalogo, "correzioni", return_value={"serie": {}, "conferma": {file}, "escludi": set()}),
              patch.object(tmdb, "attivo", return_value=True),
              patch.object(tmdb, "scheda_serie", return_value={"id": 1999, "name": "Hunter × Hunter",
                          "premiered": "1999-01-01", "_embedded": {"episodes": [{"season": 1, "number": 19}]}}),
              patch.object(tmdb, "salva_cache"), patch.object(media, "italiano", return_value=True),
              patch.object(media, "_carica_cache", return_value={}), patch.object(media, "_salva_cache")):
            [record] = media.verifica_nomi(str(self.radice), [file], serie_verificate=[])
        self.assertEqual(record["stato"], media.CONTROLLARE)
        self.assertNotIn("Film/", record["nuovo"])

    def test_manual_remake_split_preserves_62_historic_episodes(self):
        old = "Hunter × Hunter"
        new = "Hunter × Hunter (2011)"
        history = {"serie": {catalogo.chiave(old): {"nome": old, "episodi": {
            f"1x{n}": "manuale" for n in range(1, 63)}}}, "film": {}, "tolti": {}}
        paths = {1: {n: str(self.radice / f"episode{n}.mp4") for n in range(1, 19)}}
        existing = media.descrivi_serie(old, paths, {"id": 1999, "name": old,
            "premiered": "1999-01-01", "stato_it": "Conclusa"})
        identificazioni.salva("serie", old, 1999)
        a = SimpleNamespace(analisi=[existing], film=[], in_corso=False)
        app = SimpleNamespace(archivio_media=a)
        dati = Dati(app)
        pag = Pagine(app, dati)
        metadata = {"id": 2011, "name": old, "premiered": "2011-01-01", "stato_it": "Conclusa",
                    "_embedded": {"episodes": [{"season": 1, "number": n} for n in range(1, 149)]}}
        with (patch.object(tmdb, "attivo", return_value=True),
              patch.object(tmdb, "scheda_serie", return_value=metadata),
              patch.object(tmdb, "salva_cache"), patch.object(visti, "carica", return_value=history)):
            self.assertTrue(pag.fai({"azione": "correggi_identificazione", "tipo": "serie",
                          "id": dati._id_serie(existing), "tmdb": 2011})["ok"])
        self.assertEqual(a.analisi[0]["nome"], new)
        self.assertEqual(a.analisi[0]["n_visti"], 0)
        self.assertEqual(identificazioni.leggi("serie", old)["id"], 1999)
        self.assertEqual(identificazioni.leggi("serie", new)["id"], 2011)
        self.assertEqual(identificazioni.storico_percorso(paths[1][1], "serie"), new)
        self.assertEqual(len(visti.episodi_visti(history, old)), 62)
        self.assertEqual(visti.episodi_visti(history, new, (old,)), set())
        present, _ = archivio.presenti(a.analisi, [])
        with patch.object(archivio, "carica", return_value={"serie": {catalogo.chiave(old): {
                "tmdb": 1999, "anno": "1999"}}, "film": {}}):
            archived, _ = archivio.non_piu_sul_pc(history, present, set())
        self.assertEqual([(v["nome"], v["visti"], v["scheda"]["tmdb"]) for v in archived], [(old, 62, 1999)])
        self.assertEqual(len(history["serie"][catalogo.chiave(old)]["episodi"]), 62)

    def test_remake_split_with_missing_local_metadata_and_verified_archive(self):
        old = "Hunter × Hunter"
        new = "Hunter × Hunter (2011)"
        locale = {"nome": old, "info": {}}
        metadata = {"id": 2011, "name": old, "premiered": "2011-01-01"}
        arch = {"tmdb": 1999, "anno": "1999", "titolo": old, "identificazione_manuale": True}
        def risultato(scheda, locale=locale):
            with patch.object(archivio, "carica", return_value={"serie": {catalogo.chiave(old): scheda}}):
                return identificazioni.riferimento_correzione_serie(locale, metadata)
        self.assertEqual(risultato(arch), old)  # archive alone is insufficient
        identificazioni.salva("serie", old, 1999)
        self.assertEqual(risultato(arch), new)
        self.assertEqual(risultato(dict(arch, identificazione_manuale=False)), old)
        self.assertEqual(risultato(dict(arch, tmdb=2011)), old)
        self.assertEqual(risultato(dict(arch, anno="")), old)
        self.assertEqual(risultato(arch, {"nome": old, "info": {"fonte": "tmdb", "id": 2011}}), old)
        self.assertEqual(identificazioni.leggi("serie", old)["id"], 1999)

    def test_legacy_misfiled_edition_is_not_an_automatic_cleanup_candidate(self):
        from core import pulizia_visti, raccolta
        name = "HunterxHunter"
        p = self.radice / "old-folder.mp4"
        p.write_bytes(b"synthetic video")
        history = {"serie": {catalogo.chiave(name): {"nome": name, "episodi": {
            f"1x{n}": "manuale" for n in range(1, 63)}}}, "film": {}, "tolti": {}}
        entry = {"da": "HunterxHunter(2011)_Ep_01_ITA.mp4", "a": str(p)}
        with (patch.object(media, "libreria", return_value=({name: {1: {1: str(p)}}}, [])),
              patch.object(pulizia_visti, "stato", return_value={"tieni": []}),
              patch("core.sonno.titoli_recenti", return_value=set()),
              patch.object(visti, "carica", return_value=history),
              patch.object(visti, "in_corso_di_nuovo", return_value=False),
              patch.object(raccolta, "stato", return_value={"storico": [entry]}) as journal):
            self.assertEqual(pulizia_visti.da_cancellare_in_automatico(str(self.radice), subito=True), [])
            journal.return_value = {"storico": []}
            self.assertTrue(pulizia_visti.da_cancellare_in_automatico(str(self.radice), subito=True))
        self.assertTrue(p.is_file())

    def test_attack_on_titan_non_diventa_junior_high(self):
        spin_off = {"id": 71, "name": "Attack on Titan: Junior High", "first_air_date": "2015-10-04"}
        originale = {"id": 72, "name": "Attack on Titan", "first_air_date": "2013-04-07"}
        with (patch.object(tmdb, "lingua_tmdb", return_value="it-IT"),
              patch.object(tmdb, "chiama", side_effect=[{"results": [spin_off]}, {"results": [spin_off, originale]}, {"results": []}])):
            self.assertEqual(tmdb.cerca_serie("Attack on Titan"), 72)
        with patch.object(tmdb, "chiama", return_value={"results": [spin_off]}):
            self.assertIsNone(tmdb.cerca_serie("Attack on Titan"))
        with patch.object(tmdb, "chiama", return_value={"results": [spin_off, originale]}):
            self.assertEqual([v["id"] for v in tmdb.risultati_identificazione("tv", "Attack on Titan")], [72, 71])

    def test_exact_title_with_competing_alternative_title_is_ambiguous(self):
        def api(path, **params):
            if path == "/search/tv":
                return {"results": [{"id": 101, "name": "Shared Title"},
                                    {"id": 202, "name": "Different Title"}]}
            self.assertEqual(path, "/tv/202/alternative_titles")
            return {"results": [{"title": "Shared Title"}]}

        with (patch.object(tmdb, "lingua_tmdb", return_value="en-US"),
              patch.object(tmdb, "chiama", side_effect=api)):
            self.assertIsNone(tmdb.cerca_serie("Shared Title"))

    def test_shared_legacy_alias_is_not_used_for_history_or_archived_cards(self):
        gruppi = {
            "101": {"principale": "Serie A", "nomi": ["Serie A", "Alias comune", "Alias A"]},
            "202": {"principale": "Serie B", "nomi": ["Serie B", "Alias comune", "Alias.comune"]},
            "303": {"principale": "Titolo condiviso", "nomi": ["Titolo condiviso", "Alias C"]},
            "404": {"principale": "Serie D", "nomi": ["Serie D", "Titolo condiviso"]},
        }
        identificazioni.ricorda_gruppi_serie(gruppi, {})
        indice = identificazioni.indice_gruppi_serie()
        for nome in ("Alias comune", "Alias.comune", "Alias C", "Titolo condiviso"):
            self.assertNotIn(nome, indice)
        self.assertEqual(indice["Serie A"]["nomi"], ["Serie A", "Alias A"])
        self.assertEqual(visti._nomi_verificati("ALIAS COMUNE"), ("ALIAS COMUNE", ("ALIAS COMUNE",)))
        storia = {"serie": {catalogo.chiave(nome): {"nome": nome, "episodi": {f"1x{ep}": "manuale"}}
                            for nome, ep in (("Serie A", 1), ("Alias A", 2), ("Serie B", 3), ("Alias comune", 4))},
                  "film": {}, "tolti": {}}
        self.assertEqual(visti.episodi_visti(storia, "Serie A"), {(1, 1), (1, 2)})
        self.assertEqual(visti.episodi_visti(storia, "Serie B"), {(1, 3)})
        self.assertEqual(visti.episodi_visti(storia, "Alias comune"), {(1, 4)})
        with patch.object(archivio, "carica", return_value={"serie": {}, "film": {}}):
            schede, _ = archivio.non_piu_sul_pc(storia, {catalogo.chiave("Serie B")}, set())
        self.assertEqual({v["nome"]: v["visti"] for v in schede}, {"Serie A": 2, "Alias comune": 1})
        self.assertEqual(identificazioni.gruppi_serie(), gruppi)  # original evidence untouched

    def test_collection_reuses_verified_alias_and_library_identity(self):
        identificazioni.ricorda_gruppi_serie(
            {"101": {"principale": "Solo Leveling", "nomi": ["Solo Leveling", "Ore dake Level Up na Ken"]}}, {})
        files = ["Ore dake Level Up na Ken S01E01.mkv", "Ore dake Level Up na Ken S01E02.mkv",
                 "Dan Da Dan S02E01.mkv"]
        archive = [{"nome": "DAN DA DAN", "info": {"fonte": "tmdb", "id": 202, "nome": "DAN DA DAN"}}]

        def lookup(name, id_tmdb=None, episodi_richiesti=None):
            self.assertIn(id_tmdb, (101, 202))
            episodes = [{"season": 1 if id_tmdb == 101 else 2, "number": i} for i in (1, 2)]
            self.assertEqual(episodi_richiesti, {1: {1, 2}} if id_tmdb == 101 else {2: {1}})
            return {"id": id_tmdb, "name": name, "anime": True, "_embedded": {"episodes": episodes}}

        with (patch.object(catalogo, "_file_correzioni", return_value=str(self.radice / "correzioni.json")),
              patch.object(tmdb, "scheda_serie", side_effect=lookup) as provider,
              patch.object(tmdb, "attivo", return_value=True),
              patch.object(tmdb, "salva_cache"),
              patch.object(media, "_carica_cache", return_value={}),
              patch.object(media, "_salva_cache"), patch.object(media, "italiano", return_value=False)):
            result = media.verifica_nomi(str(self.radice), files, serie_verificate=archive)
        self.assertEqual(provider.call_count, 2)
        self.assertEqual(len(result), 3)
        self.assertTrue(all(v["stato"] == media.SICURO for v in result))

    def test_collection_conflicting_alias_stays_manual(self):
        identificazioni.ricorda_gruppi_serie(
            {"101": {"principale": "Shared Alias", "nomi": ["Shared Alias", "Title A"]}}, {})
        archive = [{"nome": "Shared Alias", "info": {"fonte": "tmdb", "id": 202}}]
        files = ["Shared Alias S01E01.mkv"]
        with (patch.object(catalogo, "_file_correzioni", return_value=str(self.radice / "correzioni.json")),
              patch.object(tmdb, "attivo", return_value=True),
              patch.object(tmdb, "scheda_serie") as provider,
              patch.object(tmdb, "salva_cache"),
              patch.object(media, "_carica_cache", return_value={}),
              patch.object(media, "_salva_cache"), patch.object(media, "italiano", return_value=False)):
            [record] = media.verifica_nomi(str(self.radice), files, serie_verificate=archive)
            self.assertEqual(record["stato"], media.CONTROLLARE)
            self.assertIn("più identificazioni", record["motivo"])
            provider.assert_not_called()
            identificazioni.salva("serie", "Shared Alias", 303)
            provider.return_value = {"id": 303, "name": "Shared Alias", "_embedded": {"episodes": [
                {"season": 1, "number": 1}]}}
            [record] = media.verifica_nomi(str(self.radice), files, serie_verificate=archive)
            self.assertEqual(record["stato"], media.SICURO)
            provider.assert_called_once_with("Shared Alias", id_tmdb=303, episodi_richiesti={1: {1}})

    def test_collection_recovers_requested_season_and_missing_episode(self):
        season1 = {"id": 10, "season_number": 1}
        season2 = {"id": 20, "season_number": 2}
        e1 = {"id": 201, "episode_number": 1, "season_number": 2, "name": "One"}
        e2 = {"id": 202, "episode_number": 2, "season_number": 2, "name": "Two"}
        detail = {"id": 100, "name": "Example", "seasons": [season1]}
        calls = []

        def api(path, **params):
            calls.append((path, params))
            if path == "/tv/100":
                return dict(detail, seasons=[season1, season2]) if "durata" in params else detail
            if path.endswith("/season/1"):
                return dict(season1, episodes=[{"id": 111, "episode_number": 1, "season_number": 1}])
            if path.endswith("/season/2"):
                return dict(season2, episodes=[e1, e2] if params.get("language") == "en-US" else [e1])
            raise AssertionError(path)

        with (patch.object(tmdb, "chiama", side_effect=api),
              patch.object(tmdb, "lingua_tmdb", return_value="it-IT")):
            result = tmdb.scheda_serie("Example", id_tmdb=100, episodi_richiesti={2: {1, 2}})
        self.assertEqual(media._episodi_online(result), {1: {1}, 2: {1, 2}})
        self.assertEqual(calls.count(("/tv/100/season/1", {})), 1)
        self.assertIn(("/tv/100", {"durata": tmdb.DURATA_VERIFICA}), calls)
        self.assertIn(("/tv/100/season/2", {"language": "en-US", "durata": tmdb.DURATA_VERIFICA}), calls)

    def test_partial_refresh_preserves_verified_seasons_episodes_and_titles(self):
        first = {"id": 10, "season_number": 1}
        second = {"id": 20, "season_number": 2}
        def episode(season, n):
            return {"id": season * 100 + n, "season_number": season,
                    "episode_number": n, "name": f"Title {season}/{n}"}

        def api(path, **params):
            fresh = "durata" in params
            if path == "/tv/100":
                return {"id": 100, "name": "Example", "seasons": [second] if fresh else [first]}
            if path == "/tv/100/season/1":
                numbers = range(7, 13) if fresh else range(1, 7)
                return dict(first, episodes=[episode(1, n) for n in numbers])
            if path == "/tv/100/season/2":
                return dict(second, episodes=[episode(2, n) for n in range(1, 13)])
            raise AssertionError(path)

        with (patch.object(tmdb, "chiama", side_effect=api),
              patch.object(tmdb, "lingua_tmdb", return_value="en-US")):
            result = tmdb.scheda_serie("Example", id_tmdb=100,
                                      episodi_richiesti={1: set(range(1, 13)), 2: {1}})
        self.assertEqual(result["stagioni_dichiarate"], [1, 2])
        self.assertEqual(media._episodi_online(result), {1: set(range(1, 13)), 2: set(range(1, 13))})
        self.assertEqual({(e["season"], e["number"]): e["name"]
                          for e in result["_embedded"]["episodes"]},
                         {(st, n): f"Title {st}/{n}" for st in (1, 2) for n in range(1, 13)})

    def test_refresh_rejects_reused_provider_identity_at_another_number(self):
        season = {"id": 10, "season_number": 1}
        first = {"id": 101, "episode_number": 1, "season_number": 1, "name": "One"}
        def api(path, **params):
            fresh = "durata" in params
            if path == "/tv/100":
                return {"id": 100, "name": "Example",
                        "seasons": [dict(season, season_number=2)] if fresh else [season]}
            if path == "/tv/100/season/1":
                return dict(season, episodes=[dict(first, episode_number=2)] if fresh else [first])
            raise AssertionError(path)

        with (patch.object(tmdb, "chiama", side_effect=api),
              patch.object(tmdb, "lingua_tmdb", return_value="en-US")):
            result = tmdb.scheda_serie("Example", id_tmdb=100, episodi_richiesti={1: {2}, 2: {1}})
        self.assertEqual(result["stagioni_dichiarate"], [1])
        self.assertEqual(media._episodi_online(result), {1: {1}})
        self.assertEqual(result["_embedded"]["episodes"][0]["name"], "One")

    def test_verified_alternative_tv_order_keeps_canonical_collection_paths(self):
        season = {"id": 10, "season_number": 1, "episode_count": 24}
        episodes = [{"id": 1000 + n, "season_number": 1, "episode_number": n,
                     "name": f"Official title {n}", "runtime": 24} for n in range(1, 25)]
        groups = [{"order": i, "episodes": [dict(e, order=j, show_id=100)
                   for j, e in enumerate(episodes[i * 12:(i + 1) * 12])]} for i in range(2)]

        def api(path, **params):
            if path == "/tv/100":
                return {"id": 100, "name": "Example", "seasons": [season]}
            if path == "/tv/100/season/1":
                return dict(season, episodes=episodes)
            if path == "/tv/100/episode_groups":
                return {"results": [{"id": "tv-order", "type": 7}]}
            if path == "/tv/episode_group/tv-order":
                return {"id": "tv-order", "type": 7, "groups": groups}
            raise AssertionError(path)

        archive = [{"nome": "Example", "info": {"fonte": "tmdb", "id": 100}}]
        files = ["Example S02E01.mkv", "Example S02E01.ita.srt"]
        with (patch.object(catalogo, "_file_correzioni", return_value=str(self.radice / "correzioni.json")),
              patch.object(tmdb, "chiama", side_effect=api),
              patch.object(tmdb, "lingua_tmdb", return_value="en-US"),
              patch.object(tmdb, "attivo", return_value=True), patch.object(tmdb, "salva_cache"),
              patch.object(media, "_carica_cache", return_value={}), patch.object(media, "_salva_cache"),
              patch.object(media, "italiano", return_value=True)):
            sc = tmdb.scheda_serie("Example", id_tmdb=100, episodi_richiesti={2: {1}})
            self.assertEqual(sc["numerazione_alternativa"], {"2x1": [1, 13]})
            detail = tmdb.scheda_serie("Example", id_tmdb=100, completa_episodi=True)
            self.assertEqual(detail["ordine_visuale"], {f"{st}x{n}": [1, (st - 1) * 12 + n]
                                                        for st in (1, 2) for n in range(1, 13)})
            inventory = tmdb.scheda_serie("Example", id_tmdb=100, verifica_ordine_visuale=True)
            self.assertEqual(inventory["ordine_visuale"], detail["ordine_visuale"])
            self.assertEqual(media._episodi_online(detail), {1: set(range(1, 25))})
            self.assertEqual(media._episodi_online(sc), {1: set(range(1, 25))})
            records = media.verifica_nomi(str(self.radice), files, serie_verificate=archive)
            self.assertTrue(all(v["stato"] == media.SICURO for v in records))
            self.assertTrue(all((v["stagione"], v["episodio"]) == (1, 13) for v in records))
            self.assertTrue(all("Stagione 01/Example - S01E13 - Official title 13" in v["nuovo"]
                                for v in records))
            self.assertTrue(next(v for v in records if v["sottotitolo"])["nuovo"].endswith(".ita.srt"))
            with patch.object(media, "italiano", return_value=False):
                [record] = media.verifica_nomi(str(self.radice), ["Example S02E01.mkv"],
                                               serie_verificate=archive)
                self.assertEqual(record["stato"], media.SICURO)
                self.assertIn("Stagione 01/Example - S01E13", record["nuovo"])
            for evidence in ({"locale": {2: {1: "existing.mkv"}}},
                             {"stagioni": {2: {"visti": [1]}}}, {"visti_archiviati": 1}):
                with self.subTest(evidence=evidence):
                    [record] = media.verifica_nomi(str(self.radice), [files[0]],
                                                   serie_verificate=[dict(archive[0], **evidence)])
                    self.assertEqual(record["stato"], media.CONTROLLARE)
                    self.assertEqual((record["stagione"], record["episodio"]), (2, 1))

    def test_alternate_order_rejects_duplicate_wrong_series_and_competing_ids(self):
        canonical = {(1, n): 100 + n for n in range(1, 5)}
        episodes = [{"id": 100 + n, "season_number": 1, "episode_number": n, "show_id": 100}
                    for n in range(1, 5)]
        def detail(gid, order):
            return {"id": gid, "type": 7, "groups": [
                {"order": i, "episodes": [dict(episodes[n], order=j) for j, n in enumerate(pair)]}
                for i, pair in enumerate(order)]}

        good = detail("first", [(0, 1), (2, 3)])
        wrong_series = detail("first", [(0, 1), (2, 3)])
        wrong_series["groups"][1]["episodes"][0]["show_id"] = 999
        duplicate = detail("first", [(0, 1), (1, 3)])
        conflict = detail("second", [(0, 1), (3, 2)])
        for candidate in (good, wrong_series, duplicate):
            with self.subTest(candidate=candidate):
                def api(path, **params):
                    if path == "/tv/100/episode_groups":
                        return {"results": [{"id": "first", "type": 7}]}
                    return candidate
                with patch.object(tmdb, "_verification_data", side_effect=api):
                    result = tmdb._verified_alternate_order(100, canonical, {2: {1}})
                self.assertEqual(result, {"2x1": [1, 3]} if candidate is good else {})

        def competing(path, **params):
            if path == "/tv/100/episode_groups":
                return {"results": [{"id": "first", "type": 7}, {"id": "second", "type": 7}]}
            return good if path.endswith("/first") else conflict
        with patch.object(tmdb, "_verification_data", side_effect=competing):
            self.assertEqual(tmdb._verified_alternate_order(100, canonical, {2: {1}}), {})
            self.assertEqual(tmdb._verified_visual_order(100, canonical), {})

    def test_collection_recovers_only_same_series_alternative_season(self):
        season1 = {"id": 10, "season_number": 1}
        season2 = {"id": 20, "season_number": 2}
        detail = {"id": 100, "name": "Example", "seasons": [season1]}
        for alternative in (
            dict(detail, seasons=[season1, season2]),
            dict(detail, id=999, seasons=[season1, season2]),
            dict(detail, seasons=[dict(season1, id=99), season2]),
        ):
            def api(path, **params):
                if path == "/tv/100":
                    return alternative if params.get("language") == "en-US" else detail
                season = season1 if path.endswith("/season/1") else season2
                return dict(season, episodes=[{"id": season["id"] + 1, "episode_number": 1,
                                               "season_number": season["season_number"]}])
            with (patch.object(tmdb, "chiama", side_effect=api),
                  patch.object(tmdb, "lingua_tmdb", return_value="it-IT")):
                sc = tmdb.scheda_serie("Example", id_tmdb=100, episodi_richiesti={2: {1}})
            expected = [1, 2] if alternative["id"] == 100 and alternative["seasons"][0] == season1 else [1]
            self.assertEqual(sc["stagioni_dichiarate"], expected)
            self.assertEqual(sorted(media._episodi_online(sc)), expected)

    def test_collection_never_guesses_episode_number_or_accepts_conflicting_provider_data(self):
        season = {"id": 10, "season_number": 1}
        e1 = {"id": 101, "episode_number": 1, "season_number": 1}
        e2 = {"id": 102, "episode_number": 2, "season_number": 1}
        detail = {"id": 100, "name": "Dan Da Dan", "seasons": [season]}
        for alternative in (
            {"id": 11, "season_number": 1, "episodes": [e1, e2]},  # wrong season ID
            dict(season, episodes=[dict(e1, id=999), e2]),  # conflicting overlap
            dict(season, episodes=[e1, dict(e2, season_number=2)]),  # wrong episode season
        ):
            def api(path, **params):
                if path == "/tv/100":
                    return detail
                if path.endswith("/season/1"):
                    return alternative if params.get("language") == "en-US" else dict(season, episodes=[e1])
                raise AssertionError(path)
            with (patch.object(tmdb, "chiama", side_effect=api),
                  patch.object(tmdb, "lingua_tmdb", return_value="it-IT")):
                result = tmdb.scheda_serie("Dan Da Dan", id_tmdb=100, episodi_richiesti={1: {2}, 2: {1}})
            self.assertEqual(media._episodi_online(result), {1: {1}})
            self.assertEqual(result["stagioni_dichiarate"], [1])
        # A provider using one season with 24 episodes must not silently map S02E01 to S01E13.
        sc = {"id": 100, "name": "Dan Da Dan", "stagioni_dichiarate": [1], "_embedded": {
            "episodes": [{"season": 1, "number": i} for i in range(1, 25)]}}
        with (patch.object(catalogo, "_file_correzioni", return_value=str(self.radice / "correzioni.json")),
              patch.object(tmdb, "attivo", return_value=True),
              patch.object(tmdb, "scheda_serie", return_value=sc),
              patch.object(tmdb, "salva_cache"),
              patch.object(media, "_carica_cache", return_value={}),
              patch.object(media, "_salva_cache"), patch.object(media, "italiano", return_value=False)):
            [record] = media.verifica_nomi(str(self.radice), ["Dan Da Dan S02E01.mkv"], serie_verificate=[])
        self.assertEqual(record["stato"], media.CONTROLLARE)
        self.assertEqual(record["stagione"], 2)
        self.assertIn("numerazione", record["motivo"])


    def test_collection_refresh_rejects_conflicting_same_language_identities(self):
        season = {"id": 10, "season_number": 1}
        season2 = {"id": 20, "season_number": 2}
        e1 = {"id": 101, "episode_number": 1, "season_number": 1, "name": "One"}
        e2 = {"id": 102, "episode_number": 2, "season_number": 1, "name": "Two"}
        detail = {"id": 100, "name": "Example", "seasons": [season]}

        for conflict in (False, True):
            with self.subTest(conflict=conflict):
                def api(path, **params):
                    refresh = "durata" in params and params.get("language") != "en-US"
                    if path == "/tv/100":
                        if refresh:
                            first = dict(season, id=99) if conflict else season
                            return dict(detail, seasons=[first, season2])
                        return detail
                    if path == "/tv/100/season/1":
                        if refresh:
                            first = dict(e1, id=999, name="Wrong episode") if conflict else e1
                            return dict(season, episodes=[first, e2])
                        return dict(season, episodes=[e1])
                    if path == "/tv/100/season/2":
                        return dict(season2, episodes=[{"id": 201, "episode_number": 1,
                                                       "season_number": 2, "name": "Three"}])
                    raise AssertionError(path)

                with (patch.object(tmdb, "chiama", side_effect=api),
                      patch.object(tmdb, "lingua_tmdb", return_value="it-IT")):
                    # Isolate episode refresh from series-level season refresh.
                    episodes = tmdb.scheda_serie("Example", id_tmdb=100, episodi_richiesti={1: {2}})
                    seasons = tmdb.scheda_serie("Example", id_tmdb=100, episodi_richiesti={2: {1}})
                with self.subTest(level="episode"):
                    self.assertEqual([(e["season"], e["number"], e["name"])
                                      for e in episodes["_embedded"]["episodes"]],
                                     [(1, 1, "One")] if conflict else [(1, 1, "One"), (1, 2, "Two")])
                with self.subTest(level="season"):
                    self.assertEqual(seasons["stagioni_dichiarate"], [1] if conflict else [1, 2])
                    self.assertEqual([(e["season"], e["number"]) for e in seasons["_embedded"]["episodes"]],
                                     [(1, 1)] if conflict else [(1, 1), (2, 1)])

    def test_collection_pending_files_receive_verified_official_titles(self):
        from core import raccolta
        import time

        source, dest = self.radice / "download", self.radice / "library"
        source.mkdir()
        dest.mkdir()
        files = {"Alias S01E01.mkv": b"one", "Alias S01E02.mkv": b"two",
                 "Alias S01E02.ita.srt": b"subtitle"}
        now = time.time()
        for name, data in files.items():
            path = source / name
            path.write_bytes(data)
            os.utime(path, (now - 600, now - 600))
        identificazioni.ricorda_gruppi_serie(
            {"100": {"principale": "Official Series", "nomi": ["Official Series", "Alias"]}}, {})
        season = {"id": 10, "season_number": 1}
        e1 = {"id": 101, "episode_number": 1, "season_number": 1, "name": "Titolo ufficiale"}
        e2 = {"id": 102, "episode_number": 2, "season_number": 1, "name": "Episodio 2"}
        detail = {"id": 100, "name": "Official Series", "seasons": [season], "origin_country": ["JP"],
                  "genres": [{"id": 16, "name": "Animation"}]}
        calls = []

        def api(path, **params):
            calls.append((path, params))
            if path == "/tv/100":
                return detail
            if path == "/tv/100/season/1":
                if params.get("language") == "en-US":
                    return dict(season, episodes=[dict(e1, name="English One"),
                                                  dict(e2, name="Official English Two")])
                return dict(season, episodes=[e1, e2])
            raise AssertionError(path)

        with (patch.object(catalogo, "_file_correzioni", return_value=str(self.radice / "correzioni.json")),
              patch.object(raccolta, "_file_stato", return_value=str(self.radice / "raccolta.json")),
              patch.object(raccolta, "cartelle", return_value=[{"percorso": str(source), "modo": "sposta"}]),
              patch.object(raccolta, "controlla_contenuto", return_value=""),
              patch.object(raccolta.qualita, "riproducibile", return_value=""),
              patch.object(media.impostazioni, "carica", return_value={"nomi_italiani": True}),
              patch.object(tmdb, "attivo", return_value=True),
              patch.object(tmdb, "lingua_tmdb", return_value="it-IT"),
              patch.object(tmdb, "chiama", side_effect=api), patch.object(tmdb, "salva_cache"),
              patch.object(media, "_carica_cache", return_value={}), patch.object(media, "_salva_cache")):
            s = raccolta.stato()
            for name in files:
                s["da_controllare"][str(source / name)] = {"sorgente": str(source / name), "nuovo": "old name"}
            raccolta.salva_stato(s)
            moved, pending = raccolta.raccogli(str(dest), log=lambda _: None, adesso=now)
            self.assertEqual(len(moved), 3)
            self.assertEqual(pending, [])
            self.assertFalse(raccolta.stato()["in_attesa"])
            self.assertEqual(len(raccolta.stato()["storico"]), 3)
        target = dest / "Anime" / "Official Series" / "Stagione 01"
        expected = {"Official Series - S01E01 - Titolo ufficiale.mkv": b"one",
                    "Official Series - S01E02 - Official English Two.mkv": b"two",
                    "Official Series - S01E02 - Official English Two.ita.srt": b"subtitle"}
        self.assertEqual({p.name: p.read_bytes() for p in target.iterdir()}, expected)
        self.assertEqual(list(source.iterdir()), [])
        self.assertEqual(calls.count(("/tv/100/season/1", {"language": "en-US", "durata": tmdb.DURATA_VERIFICA})), 1)

    def test_collection_title_recovery_respects_preference_and_episode_identity(self):
        season = {"id": 10, "season_number": 1}
        e1 = {"id": 101, "episode_number": 1, "season_number": 1, "name": "Episode 1"}
        detail = {"id": 100, "name": "Official", "seasons": [season]}
        calls = []

        def api(path, **params):
            calls.append((path, params))
            if path == "/tv/100":
                return detail
            if path.endswith("/season/1"):
                alt = dict(e1, id=999, name="Wrong episode title")
                return dict(season, episodes=[alt if params.get("language") == "en-US" else e1])
            raise AssertionError(path)

        archive = [{"nome": "Alias", "info": {"fonte": "tmdb", "id": 100}}]
        with (patch.object(catalogo, "_file_correzioni", return_value=str(self.radice / "correzioni.json")),
              patch.object(tmdb, "attivo", return_value=True),
              patch.object(tmdb, "lingua_tmdb", return_value="it-IT"),
              patch.object(tmdb, "chiama", side_effect=api), patch.object(tmdb, "salva_cache"),
              patch.object(media, "_carica_cache", return_value={}), patch.object(media, "_salva_cache"),
              patch.object(media.impostazioni, "carica", return_value={"nomi_italiani": False}) as settings):
            [record] = media.verifica_nomi(str(self.radice), ["Alias S01E01 - Local title.mkv"],
                                           serie_verificate=archive)
            self.assertEqual(record["nuovo"], "Serie TV/Alias/Stagione 01/Alias - S01E01 - Local title.mkv")
            self.assertFalse(any(params for _, params in calls))
            settings.return_value = {"nomi_italiani": True}
            calls.clear()
            [record] = media.verifica_nomi(str(self.radice), ["Alias S01E01 - Local title.mkv"],
                                           serie_verificate=archive)
            self.assertEqual(record["stato"], media.SICURO)
            self.assertEqual(record["nuovo"], "Serie TV/Official/Stagione 01/Official - S01E01 - Local title.mkv")
            self.assertTrue(any(params.get("language") == "en-US" for _, params in calls))
            calls.clear()
            [record] = media.verifica_nomi(str(self.radice), ["Alias S01E01 - Local title.mkv"], titoli=False,
                                           serie_verificate=archive)
            self.assertEqual(record["nuovo"], "Serie TV/Official/Stagione 01/Official - S01E01.mkv")
            self.assertFalse(any(params for _, params in calls))
            calls.clear()

            def refreshed(path, **params):
                calls.append((path, params))
                if path == "/tv/100":
                    return detail
                self.assertNotEqual(params.get("language"), "en-US")
                return dict(season, episodes=[dict(e1, name="Titolo recuperato") if "durata" in params else e1])

            with patch.object(tmdb, "chiama", side_effect=refreshed):
                [record] = media.verifica_nomi(str(self.radice), ["Alias S01E01 - Local title.mkv"],
                                               serie_verificate=archive)
            self.assertEqual(record["nuovo"], "Serie TV/Official/Stagione 01/Official - S01E01 - Titolo recuperato.mkv")
            self.assertTrue(any("durata" in params for _, params in calls))


    def test_serie_anime_corregge_metadati_preservando_file_e_storico(self):
        storia = self.radice / "visti.json"
        storia.write_bytes(b'{"campione":"da conservare"}')
        locale = {1: {1: "episodio-di-prova.mkv"}}
        vecchia = {"nome": "Attack on Titan", "locale": locale,
                   "info": {"id": 71, "fonte": "tmdb", "nome": "Junior High"},
                   "stagioni": {}, "mancanti": 0}
        a = SimpleNamespace(analisi=[vecchia], film=[], in_corso=False)
        app = SimpleNamespace(archivio_media=a)
        dati = Dati(app)
        pag = Pagine(app, dati)
        sid = dati._id_serie(vecchia)
        scheda = {"id": 72, "name": "L’attacco dei giganti", "stato_it": "Conclusa", "anime": True,
                  "summary": "Trama corretta", "image": {"medium": "https://example.test/giusta.jpg"},
                  "_embedded": {"episodes": [{"season": 1, "number": 1, "name": "Episodio corretto"}]}}
        with (patch.object(tmdb, "attivo", return_value=True),
              patch.object(tmdb, "scheda_serie", return_value=scheda) as lookup,
              patch.object(tmdb, "salva_cache"), patch.object(media, "applica_visti")):
            self.assertEqual(pag.fai({"azione": "correggi_identificazione", "tipo": "serie",
                                      "id": sid, "tmdb": 72}), {"ok": True})
            lookup.assert_called_once_with("Attack on Titan", id_tmdb=72)
            self.assertEqual(media.scheda_serie("Attack on Titan", {})["id"], 72)
            lookup.assert_called_with("Attack on Titan", id_tmdb=72, verifica_ordine_visuale=True)
        nuova = a.analisi[0]
        self.assertEqual(dati._id_serie(nuova), sid)
        self.assertIs(nuova["locale"], locale)
        self.assertEqual(nuova["info"]["trama"], "Trama corretta")
        self.assertEqual(nuova["info"]["immagine"], "https://example.test/giusta.jpg")
        self.assertEqual(storia.read_bytes(), b'{"campione":"da conservare"}')
        self.assertEqual(identificazioni.leggi("serie", "Attack on Titan")["id"], 72)

    def test_film_conserva_identita_locale_dopo_nuova_scansione(self):
        film = ("Titolo già usato per i visti", 1999, str(self.radice / "Film prova (1999).mkv"))
        a = SimpleNamespace(analisi=[], film=[film], in_corso=False)
        app = SimpleNamespace(archivio_media=a)
        dati = Dati(app)
        pag = Pagine(app, dati)
        metadati = {"id": 5, "titolo": "Titolo corretto", "anno": "1998", "trama": "Nuova",
                    "generi": ["Dramma"], "immagine": "https://example.test/film.jpg"}
        sid = dati._id_film(*film[:2])
        with (patch.object(tmdb, "attivo", return_value=True), patch.object(tmdb, "film_per_id", return_value=metadati),
              patch.object(media.analizza_libreria, "film_info", {}, create=True),
              patch.object(media, "libreria", return_value=({}, [("Nome dal file", 1999, film[2])])),
              patch.object(media, "_carica_cache", return_value={}), patch.object(media, "_salva_cache"),
              patch.object(media, "applica_visti"), patch.object(tmdb, "salva_cache"),
              patch("core.visti.film_visto", return_value=True) as visto):
            self.assertEqual(pag.fai({"azione": "correggi_identificazione", "tipo": "film",
                                      "id": sid, "tmdb": 5}), {"ok": True})
            _, dopo = media.analizza_libreria(str(self.radice))
            self.assertEqual(dopo, [film])
            voce = dati._film_breve(*film, media.analizza_libreria.film_info, {})
        self.assertEqual((voce["id"], voce["titolo"], voce["anno"], voce["tmdb"]),
                         (sid, "Titolo corretto", "1998", 5))
        self.assertEqual(visto.call_args.args[1], film[0])


    def test_metadati_archivio_non_riusano_locandina_e_totale_di_altra_serie(self):
        precedente = {"serie": {"titolo": {"tmdb": 1, "totale": 70, "immagine": "vecchia"}}, "film": {}}
        corretta = {"tmdb": 2, "totale": 24, "immagine": None, "identificazione_manuale": True}
        with patch.object(archivio, "carica", return_value=precedente), patch.object(archivio, "salva") as salva:
            archivio.ricorda({"titolo": corretta}, {})
        self.assertEqual(salva.call_args.args[0]["serie"]["titolo"], corretta)

    def test_rifiuta_azione_remota_e_file_non_valido_non_sovrascritto(self):
        app = SimpleNamespace()
        pag = Pagine(app, Dati(app))
        self.assertFalse(pag.fai({"azione": "correggi_identificazione", "_remoto": True,
                                 "tipo": "film", "id": "test", "tmdb": 10})["ok"])
        self.assertFalse(self.registro.exists())
        self.registro.write_bytes(b"contenuto non valido")
        with self.assertRaises(ValueError):
            identificazioni.salva("serie", "test", 11)
        self.assertEqual(self.registro.read_bytes(), b"contenuto non valido")


    def test_omonimi_anno_e_titoli_italiano_inglese_giapponese(self):
        originale = {"id": 11, "name": "L’attacco dei giganti", "original_name": "進撃の巨人",
                     "first_air_date": "2013-04-07"}
        remake = {**originale, "id": 12, "first_air_date": "2036-01-01"}
        with patch.object(tmdb, "chiama", return_value={"results": [originale, remake]}):
            self.assertIsNone(tmdb.cerca_serie("進撃の巨人"))
            self.assertEqual(tmdb.cerca_serie("L'attacco dei giganti", 2013), 11)
        def cerca(percorso, **parametri):
            if percorso.endswith("/alternative_titles"):
                return {"results": [{"title": "Attack on Titan"}]}
            return {"results": [originale]}
        with patch.object(tmdb, "chiama", side_effect=cerca):
            self.assertEqual(tmdb.cerca_serie("Attack on Titan"), 11)
        film = {"id": 30, "title": "Omonimo", "release_date": "1997-01-01"}
        with patch.object(tmdb, "chiama", return_value={"results": [film, {**film, "id": 31, "release_date": "2002-01-01"}]}):
            self.assertEqual(tmdb.film_per_rinomina("Omonimo", 2002)["id"], 31)
            self.assertIsNone(tmdb.film_per_rinomina("Omonimo", 2021))

    # -------------------------------------------------- 24.16: nome in due lingue
    HULK = {"id": 1001, "title": "L'incredibile Hulk", "original_title": "The Incredible Hulk", "release_date": "2008-06-12"}

    @staticmethod
    def _tmdb_finto(film, alternativi=None):
        """Come il sito vero: il nome doppio intero non trova niente, le singole parti sì."""
        def chiama(percorso, **p):
            if percorso == "/search/movie":
                k = tmdb._nome_identificazione(p["query"])
                return {"results": [f for f in film if any(k in tmdb._nome_identificazione(f[c]) for c in
                                                           ("title", "original_title"))]}
            if percorso.endswith("/alternative_titles"):
                return {"titles": [{"title": t} for t in (alternativi or {}).get(int(percorso.split("/")[2]), [])]}
            return next((dict(f, genres=[]) for f in film if percorso == f"/movie/{f['id']}"), None)
        return chiama

    def test_film_con_nome_in_due_lingue_e_sigle_di_rilascio(self):
        altro = {"id": 1002, "title": "Hulk", "original_title": "Hulk", "release_date": "2003-06-19"}
        cap = {"id": 1003, "title": "Captain America - Il primo Vendicatore",
               "original_title": "Captain America: The First Avenger", "release_date": "2011-07-22"}
        with patch.object(tmdb, "chiama", side_effect=self._tmdb_finto([self.HULK, altro, cap])):
            for nome, atteso in (
                    ("L'Incredibile Hulk - The Incredible Hulk (2008) 2160p H265 DV HDR10 ITA ENG AC3 DTS-HD MA 5.1 Sub Ita.mkv", 1001),
                    ("The Incredible Hulk - L'Incredibile Hulk (2008) [1080p x264 AC3].mkv", 1001),
                    ("Captain America - Il primo Vendicatore - The First Avenger (2011) 2160p HEVC HDR.mkv", 1003)):
                a = catalogo.analizza(nome)
                with self.subTest(nome=nome):
                    self.assertEqual(tmdb.cerca_film(a["titolo"], a["anno"])["id"], atteso)
                    self.assertEqual(tmdb.film_per_rinomina(a["titolo"], a["anno"])["id"], atteso)

    def test_nome_doppio_non_indovina(self):
        gemello = dict(self.HULK, id=1009)
        doppio = "L'Incredibile Hulk - The Incredible Hulk"
        casi = (("due film diversi con gli stessi nomi", [self.HULK, gemello], doppio, 2008),
                ("anno diverso", [self.HULK], doppio, 2003),
                ("anno mancante", [self.HULK], doppio, None),
                ("seconda parte sconosciuta", [self.HULK], "L'Incredibile Hulk - Scene tagliate", 2008),
                ("due film in un file", [self.HULK, dict(self.HULK, id=5, title="Iron Man", original_title="Iron Man")],
                 "Iron Man - L'Incredibile Hulk", 2008))
        for perche, film, titolo, anno in casi:
            with self.subTest(perche), patch.object(tmdb, "chiama", side_effect=self._tmdb_finto(film)):
                self.assertIsNone(tmdb.cerca_film(titolo, anno))
                self.assertIsNone(tmdb.film_per_rinomina(titolo, anno))

    def test_nome_doppio_conserva_i_visti_scritti_col_nome_del_file(self):
        import copy
        doppio = "L'Incredibile Hulk - The Incredible Hulk"
        percorso = str(self.radice / (doppio + " (2008).mkv"))
        storia = {"serie": {}, "film": {catalogo.chiave(doppio): {"nome": doppio, "anno": 2008, "data": "manuale"}}, "tolti": {}}
        prima = copy.deepcopy(storia)
        self.addCleanup(visti.imposta_nomi_doppi, ())
        with (patch.object(tmdb, "attivo", return_value=True), patch.object(tmdb, "salva_cache"),
              patch.object(tmdb, "chiama", side_effect=self._tmdb_finto([self.HULK])),
              patch.object(media.analizza_libreria, "film_info", {}, create=True),
              patch.object(media, "libreria", return_value=({}, [(doppio, 2008, percorso)])),
              patch.object(media, "_carica_cache", return_value={}), patch.object(media, "_salva_cache"),
              patch.object(visti, "carica", return_value=storia), patch.object(visti, "salva"),
              patch.object(archivio, "carica", return_value={"serie": {}, "film": {}, "non_trovati": []})):
            _, film = media.analizza_libreria(str(self.radice))
            self.assertEqual(film, [("L'incredibile Hulk", 2008, percorso)])
            dati = Dati(SimpleNamespace(archivio_media=SimpleNamespace(analisi=[], film=film, in_corso=False)))
            breve = dati._film_breve(*film[0], media.analizza_libreria.film_info, storia)
            self.assertEqual((breve["tmdb"], breve["visto"]), (1001, True))
            self.assertEqual(storia, prima)
            # una scheda sola: il vecchio nome non ricompare tra i titoli tolti dal PC
            self.assertEqual(archivio.non_piu_sul_pc(storia, *archivio.presenti([], film)), ([], []))
            visti.segna_film(film[0][0], False, 2008)
            self.assertFalse(visti.film_visto(storia, film[0][0]))

    def test_ricerca_manuale_per_id_e_anno_mostra_stagioni(self):
        film = ("Titolo", 2013, str(self.radice / "Titolo (2013).mp4"))
        app = SimpleNamespace(archivio_media=SimpleNamespace(analisi=[], film=[film]))
        dati = Dati(app)
        pag = Pagine(app, dati)
        with (patch.object(tmdb, "attivo", return_value=True),
              patch.object(tmdb, "dettaglio_identificazione",
                           return_value={"anno": "2013", "poster": None, "stagioni": [{"n": 1, "episodi": 25}]}) as det):
            q = {"tipo": ["film"], "id": [dati._id_film(*film[:2])], "cerca": ["id: 117"], "anno": ["2013"]}
            self.assertEqual(pag.p_identificazione(q)["risultati"][0]["stagioni"][0]["episodi"], 25)
            det.assert_called_once_with("movie", 117)
            self.assertEqual(pag.p_identificazione(dict(q, anno=["2015"]))["risultati"], [])

    def _anime_errato(self):
        nome = "Attack on Titan Junior High"
        rubrica = self.radice / "Anime" / nome / "Stagione 01"
        rubrica.mkdir(parents=True)
        video = rubrica / f"{nome} - S01E01-E02.mkv"
        video.write_bytes(b"video")
        video.with_suffix(".it.srt").write_bytes(b"testo")
        locale = {"nome": nome, "locale": {1: {1: str(video), 2: str(video)}}, "anime": True}
        scheda = {"name": "Attack on Titan", "anime": True, "_embedded": {"episodes": [
            {"season": 1, "number": 1, "name": "Episodio corretto"}]}}
        return video, locale, scheda

    def test_anteprima_nomi_e_riavvio_non_perdono_episodi_senza_file(self):
        video, locale, scheda = self._anime_errato()
        storico = {"serie": {catalogo.chiave(locale["nome"]): {"nome": locale["nome"],
                   "episodi": {"1x1": "manuale", "1x3": "manuale"}}}, "film": {}}
        piano, firma, righe = nomi.anteprima(self.radice, "serie", locale, scheda)
        self.assertIn("Junior High", righe[0][0])
        self.assertIn("S01E01-E02", righe[0][1])
        self.assertIn("it.srt", righe[1][1])
        self.assertTrue(video.is_file())
        self.assertEqual(len(firma), 64)
        identificazioni.salva("serie", locale["nome"], 11)
        nomi.applica(self.radice, "serie", locale, piano)
        nuovo = Path(piano[0][1])
        self.assertFalse(video.exists())
        self.assertFalse(video.parent.exists())
        self.assertEqual(nuovo.read_bytes(), b"video")
        self.assertEqual(Path(piano[1][1]).read_bytes(), b"testo")
        serie, _ = media.libreria(str(self.radice))
        self.assertEqual(serie[locale["nome"]][1], {1: str(nuovo), 2: str(nuovo)})
        self.assertEqual(visti.nome_serie({"percorso": str(nuovo)}), locale["nome"])
        self.assertEqual(visti.episodi_visti(storico, locale["nome"]), {(1, 1), (1, 3)})
        self.assertEqual(identificazioni.leggi("serie", locale["nome"])["id"], 11)
        self.assertIn(str(nuovo), identificazioni._leggi()["rinomine"][0]["a"])
        self.assertIn(os.path.normcase(str(nuovo)),
                      identificazioni.estendi_percorsi_da_tenere([os.path.normcase(str(video))]))

    def test_radice_abbreviata_riconosciuta_ma_percorsi_esterni_rifiutati(self):
        video, _, _ = self._anime_errato()
        canonica = self.radice.with_name("Nome esteso della libreria")
        reale = Path.resolve

        def risolvi(p, *args, **kwargs):
            if p.is_relative_to(self.radice):
                return canonica / p.relative_to(self.radice)
            return reale(p, *args, **kwargs)

        with patch.object(Path, "resolve", risolvi):
            self.assertEqual(nomi._dentro(self.radice, video), video)
            with self.assertRaises(ValueError):
                nomi._dentro(self.radice, self.radice.parent / "fuori.mkv")
        with patch.object(Path, "is_junction", side_effect=[True]), self.assertRaises(ValueError):
            nomi._dentro(self.radice, video)

    def test_conflitti_file_e_cartella_non_sovrascrivono(self):
        _, locale, scheda = self._anime_errato()
        piano, _, _ = nomi.anteprima(self.radice, "serie", locale, scheda)
        destinazione = Path(piano[0][1])
        destinazione.parent.mkdir(parents=True)
        destinazione.write_bytes(b"altra copia")
        with self.assertRaises(FileExistsError):
            nomi.anteprima(self.radice, "serie", locale, scheda)
        self.assertEqual(destinazione.read_bytes(), b"altra copia")
        destinazione.unlink()
        destinazione.parent.rmdir()
        destinazione.parent.touch()
        with self.assertRaises(FileExistsError):
            nomi.anteprima(self.radice, "serie", locale, scheda)

    def test_anteprima_obbligatoria_e_metadati_correggibili_durante_la_visione(self):
        video, locale, scheda = self._anime_errato()
        scheda.update(id=11, stato_it="Conclusa")
        archivio_media = SimpleNamespace(analisi=[locale], film=[], in_corso=False)
        app = SimpleNamespace(archivio_media=archivio_media, guardando=True)
        dati = Dati(app)
        pag = Pagine(app, dati)
        azione = {"azione": "correggi_identificazione", "tipo": "serie", "id": dati._id_serie(locale), "tmdb": 11}
        _, firma, _ = nomi.anteprima(self.radice, "serie", locale, scheda)
        with (patch.object(tmdb, "attivo", return_value=True),
              patch.object(tmdb, "scheda_serie", return_value=scheda), patch.object(tmdb, "salva_cache"),
              patch.object(media, "applica_visti"), patch("core.ui_web_pagine.cartella_media", return_value=str(self.radice)),
              patch.object(riprese, "sposta") as progresso):
            self.assertFalse(pag.fai(dict(azione, firma=firma))["ok"])
            self.assertFalse(pag.fai(dict(azione, firma=firma, conferma_rinomina=True))["ok"])
            self.assertTrue(pag.fai(azione)["ok"])
            app.guardando = False
            self.assertFalse(pag.fai(dict(azione, firma="anteprima superata", conferma_rinomina=True))["ok"])
            progresso.assert_not_called()
        self.assertEqual(video.read_bytes(), b"video")
        self.assertEqual(dati._id_serie(archivio_media.analisi[0]), azione["id"])

    def test_riconoscimento_incerto_escluso_dalla_rinomina_automatica(self):
        file = "Attack on Titan S01E01.mkv"
        (self.radice / file).touch()
        film = "Omonimo (2001).mkv"
        (self.radice / film).touch()
        with (patch.object(catalogo, "correzioni", return_value={"serie": {}, "conferma": set(), "escludi": set()}),
              patch.object(tmdb, "attivo", return_value=True), patch.object(tmdb, "scheda_serie", return_value=None),
              patch.object(tmdb, "film_per_rinomina", return_value=None), patch.object(tmdb, "salva_cache"),
              patch.object(media, "_carica_cache", return_value={}), patch.object(media, "_salva_cache")):
            voci = media.verifica_nomi(str(self.radice), [file, film])
            self.assertEqual([v["stato"] for v in voci], [media.CONTROLLARE] * 2)
            self.assertEqual(media.mappa_sicura(str(self.radice), [file, film]), {file: file, film: film})

    def test_interruzione_e_ripristino_dopo_riavvio(self):
        video, locale, scheda = self._anime_errato()
        piano, _, _ = nomi.anteprima(self.radice, "serie", locale, scheda)
        originale = nomi._sposta
        def interrotto(da, a):
            if da.suffix == ".srt":
                raise KeyboardInterrupt
            originale(da, a)
        identificazioni.salva("serie", locale["nome"], 11)
        with patch.object(nomi, "_sposta", side_effect=interrotto), self.assertRaises(KeyboardInterrupt):
            nomi.applica(self.radice, "serie", locale, piano)
        self.assertFalse(video.exists())
        self.assertTrue(identificazioni.spostamento_in_corso())
        self.assertTrue(nomi.ripristina(self.radice))
        self.assertEqual(video.read_bytes(), b"video")
        self.assertFalse(Path(piano[0][1]).exists())
        self.assertFalse(identificazioni.spostamento_in_corso())
        self.assertEqual(identificazioni.leggi("serie", locale["nome"])["id"], 11)

    def test_pulizia_automatica_rispetta_preferenza_e_non_opera_durante_ripristino(self):
        from core import compiti
        from core import impostazioni, pulizia_visti
        app = SimpleNamespace()
        with (patch.object(identificazioni, "spostamento_in_corso", return_value={"tipo": "serie"}),
              patch.object(pulizia_visti, "cancella") as cancella,
              patch.object(impostazioni, "carica") as preferenze):
            compiti.cancella_in_automatico(app)
            cancella.assert_not_called()
            preferenze.assert_not_called()
        with (patch.object(impostazioni, "carica", return_value={"auto_cancella": False}),
              patch.object(impostazioni, "imposta") as imposta,
              patch.object(pulizia_visti, "da_cancellare_in_automatico") as calcola):
            compiti.cancella_in_automatico(app)
            calcola.assert_not_called()
            imposta.assert_not_called()


if __name__ == "__main__":
    unittest.main()
