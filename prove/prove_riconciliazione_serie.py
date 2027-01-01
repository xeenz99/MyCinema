"""Regressione beta.14: riunire episodi per ID TMDB senza modificare file e profili."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from core import archivio, catalogo, identificazioni, media, pulizia_visti, tmdb, visti
from core.ui_web import Dati
from core.ui_web_pagine import Pagine

ERRATO = "Attack on Titan Junior High"
ORIGINALE = "Attack on Titan"
TITOLO = "L’attacco dei giganti"


def scheda(id_tmdb=11, manuale=False, anno="2013"):
    episodi = [{"season": 1, "number": ep, "airdate": "2013-04-07", "name": f"Episodio {ep}"}
               for ep in range(1, 26)]
    return {"id": id_tmdb, "name": TITOLO, "premiered": anno + "-04-07", "stato_it": "Conclusa", "anime": True,
            "identificazione_manuale": manuale, "_embedded": {"episodes": episodi}}


class ProveLacuneEpisodi(unittest.TestCase):
    def test_lacuna_interna_verificata(self):
        dati = scheda()
        dati["_embedded"]["episodes"] = [
            {"season": 1, "number": n, "type": "regular"} for n in range(1, 89)]
        locali = {1: {n: "file" for n in range(1, 88) if not 30 <= n <= 43}}
        self.assertEqual(media.lacune_episodi(locali, dati),
                         [{"stagione": 1, "dal": 30, "al": 43, "numero": 14}])

    def test_mancano_solo_quelli_ancora_da_vedere(self):
        """Loki: S01E01 and E03 watched and gone, S02E01 never had: only the last one is missing."""
        ep = lambda n, hai, visto=False, arrivo=False: {"n": n, "hai": hai, "visto": visto, "arrivo": arrivo}   # noqa: E731
        s = {"locale": {1: {2: "b", 4: "d"}, 2: {2: "h", 3: "i"}}, "_scheda": {"id": 1, "_embedded": {"episodes":
             [{"season": st, "number": n, "type": "regular"} for st in (1, 2, 3) for n in range(1, 5)]}}}
        stagioni = [{"n": 1, "episodi": [ep(1, False, True), ep(2, True, True), ep(3, False, True), ep(4, True)]},
                    {"n": 2, "episodi": [ep(1, False), ep(2, True), ep(3, True), ep(4, False, arrivo=True)]},
                    {"n": 3, "episodi": [ep(n, False) for n in range(1, 5)]}]   # a season not on the PC at all is not a gap
        self.assertEqual(media.lacune_da_vedere(s, stagioni), [{"stagione": 2, "dal": 1, "al": 1, "numero": 1}])
        self.assertEqual(media.lacune_da_vedere(s, stagioni, {(2, 1): (1, 5)}), [{"stagione": 1, "dal": 5, "al": 5, "numero": 1}])
        self.assertEqual(media.lacune_da_vedere(dict(s, riconciliazione_incerta=True), stagioni), [])

    def test_lacuna_attraversa_stagioni_visuali(self):
        dati = scheda()
        s = {"locale": {1: {10: "a", 15: "b"}}, "_scheda": dati}
        ordine = {(1, n): (1, n) if n <= 12 else (2, n - 12) for n in range(1, 26)}
        self.assertEqual(media.lacune_visuali(s, ordine),
                         [{"stagione": 1, "dal": 11, "al": 12, "numero": 2},
                          {"stagione": 2, "dal": 1, "al": 2, "numero": 2}])
        s["riconciliazione_incerta"] = True
        self.assertEqual(media.lacune_visuali(s, ordine), [])

    def test_speciali_stagioni_e_numerazione_incerta(self):
        dati = scheda()
        locali = {0: {1: "a", 3: "b"}, 1: {1: "a", 3: "b"},
                  2: {1: "a", 3: "b"}}
        self.assertEqual(media.lacune_episodi(locali, dati),
                         [{"stagione": 1, "dal": 2, "al": 2, "numero": 1}])
        self.assertEqual(media.lacune_episodi(locali, None), [])
        self.assertEqual(media.lacune_episodi({1: {1: "a", 99: "b"}}, dati), [])
        dati["_embedded"]["episodes"][1]["type"] = "special"
        self.assertEqual(media.lacune_episodi(locali, dati), [])
        dati["_embedded"]["episodes"].pop(1)
        self.assertEqual(media.lacune_episodi(locali, dati), [])


class ProveRiconciliazione(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.base = Path(temp)
        self.radice = self.base / "Libreria"
        self.registro = self.base / "identificazioni_tmdb.json"
        self.enterContext(patch.object(identificazioni, "_file", return_value=self.registro))
        self.enterContext(patch.object(catalogo, "correzioni", return_value={"serie": {}, "conferma": set(), "escludi": set()}))
        self.enterContext(patch.object(media, "_carica_cache", return_value={}))
        self.enterContext(patch.object(media, "_salva_cache"))
        self.enterContext(patch.object(tmdb, "attivo", return_value=False))
        self.enterContext(patch.object(tmdb, "salva_cache"))
        self.primo = self.file(ERRATO, range(1, 13))
        self.secondo = self.file(ORIGINALE, range(13, 26))
        self.profilo = self.base / "profilo1.json"
        self.secondo_profilo = self.base / "profilo2.json"
        self.enterContext(patch.object(visti, "_file", side_effect=lambda: str(self.profilo)))
        visti.salva({"serie": {catalogo.chiave(ERRATO): {"nome": ERRATO, "episodi": {"1x1": "manuale"}},
                               catalogo.chiave(ORIGINALE): {"nome": ORIGINALE, "episodi": {"1x2": "manuale"}}},
                     "film": {}, "tolti": {}})
        self.vecchi_visti = self.profilo.read_bytes()

    def file(self, nome, numeri):
        cartella = self.radice / "Anime" / nome / "Stagione 01"
        cartella.mkdir(parents=True, exist_ok=True)
        out = {}
        for n in numeri:
            p = cartella / f"{nome} - S01E{n:02d}.mkv"
            p.write_bytes(f"{nome} {n}".encode())
            out[n] = str(p)
        return out

    def scansiona(self, lookup):
        with patch.object(media, "scheda_serie", side_effect=lambda *a, anime=False, **k: lookup(*a, **k)):
            return media.analizza_libreria(str(self.radice))[0]

    def _dati(self, serie, voci=()):
        archivio_media = SimpleNamespace(analisi=serie, film=[], in_corso=False)
        dati = Dati(SimpleNamespace(archivio_media=archivio_media))
        dati._locandine_compattate = True
        self.enterContext(patch.object(archivio, "carica", return_value={"serie": {}, "film": {}}))
        self.enterContext(patch.object(archivio, "ricorda"))
        self.enterContext(patch("core.raccolta.stato", return_value={}))
        self.enterContext(patch("core.riprese.attivita", return_value={"continua": list(voci), "finiti": []}))
        self.enterContext(patch.object(dati, "_indice_attori"))
        return dati

    def test_scansione_persistente_e_home_25_disponibili_due_visti(self):
        prima, _ = media.libreria(str(self.radice))
        self.assertEqual(len(prima), 2)
        errato = next(n for n, st in prima.items() if min(st[1]) == 1)
        identificazioni.salva("serie", errato, 11)
        serie = self.scansiona(lambda n, *a: scheda(manuale=n == errato))
        self.assertEqual(len(serie), 1)
        voce = {"tipo": "episodio", "percorso": self.primo[3], "stagione": 1, "episodio": 3,
                "percentuale": 42, "posizione_s": 720}
        dati = self._dati(serie, [voce])
        home = dati.home()
        self.assertEqual(len(home["anime"]), 1)
        unica = home["anime"][0]
        self.assertEqual((unica["episodi"], unica["visti"], unica["disponibili_da_vedere"]), (25, 2, 23))
        self.assertEqual((home["continua"][0]["ep"], home["continua"][0]["pct"]), (3, 42))
        self.assertEqual(dati.serie(unica["id"])["prossimo_da_vedere"]["ep"], 3)
        for nome in prima:
            self.assertIs(dati._trova_serie(catalogo.chiave(nome)), serie[0])
        iniziale = self.registro.read_bytes()
        nuova = self.scansiona(lambda *_: None)
        self.assertEqual(len(nuova), 1)
        self.assertEqual(nuova[0]["nome"], serie[0]["nome"])
        self.assertEqual(nuova[0]["locale"], serie[0]["locale"])
        self.assertEqual(self.registro.read_bytes(), iniziale)
        tvmaze = self.scansiona(lambda *_: {"id": 11, "name": ORIGINALE, "premiered": "2015-02-01"})
        self.assertEqual(len(tvmaze), 1)
        self.assertEqual(tvmaze[0]["locale"], serie[0]["locale"])
        self.assertEqual(self.registro.read_bytes(), iniziale)
        self.assertEqual(self.profilo.read_bytes(), self.vecchi_visti)
        self.assertEqual(len(list(self.radice.rglob("*.mkv"))), 25)


    def test_nuova_stagione_dopo_riconciliazione(self):
        def metadati(*_):
            sc = scheda()
            sc["_embedded"]["episodes"].extend(
                {"season": 2, "number": ep, "airdate": "2017-04-01", "name": f"Episodio {ep}"}
                for ep in range(1, 13))
            return sc

        prima = self.scansiona(metadati)
        self.assertEqual(len(prima), 1)
        identita = prima[0]["nome"]
        registro_prima = self.registro.read_bytes()
        voce = {"tipo": "episodio", "percorso": self.primo[3], "stagione": 1, "episodio": 3,
                "percentuale": 86, "posizione_s": 1200}
        dati = self._dati(prima, [voce])
        sid = dati.home()["anime"][0]["id"]
        cartella = self.radice / "Anime" / ORIGINALE / "Stagione 02"
        cartella.mkdir(parents=True)
        nuovi = {}
        for ep in range(1, 10):
            p = cartella / f"{ORIGINALE} - S02E{ep:02d}.mkv"
            p.write_bytes(f"stagione 2 episodio {ep}".encode())
            nuovi[ep] = str(p)
            p.with_suffix(".nfo").write_text("metadati", encoding="utf-8")
        # Stessa istanza web dopo un nuovo inventario, con ripresa ancora attiva.
        for lookup in (metadati, lambda *_: None, metadati):
            with self.subTest(lookup=lookup):
                aggiornata = self.scansiona(lookup)
                dati.arc().analisi = aggiornata
                self.assertEqual(len(aggiornata), 1)
                unica = aggiornata[0]
                self.assertEqual(unica["nome"], identita)
                self.assertEqual(len(unica["locale"][1]), 25)
                self.assertEqual(unica["locale"][2], nuovi)
                home = dati.home()
                self.assertEqual(len(home["anime"]), 1)
                breve = home["anime"][0]
                self.assertEqual(breve["id"], sid)
                self.assertEqual((breve["episodi"], breve["visti"], breve["disponibili_da_vedere"]),
                                 (34, 2, 32))
                self.assertEqual({s["n"]: s["hai"] for s in breve["per_stagione"]}, {1: 25, 2: 9})
                self.assertEqual(len(home["continua"]), 1)
                self.assertEqual((home["continua"][0]["st"], home["continua"][0]["ep"],
                                  home["continua"][0]["pct"]), (1, 3, 86))
                self.assertEqual(dati.percorso({"serie": sid, "st": 1, "ep": 3}), self.primo[3])
                self.assertEqual(dati.percorso({"serie": sid, "st": 2, "ep": 9}), nuovi[9])
        self.assertEqual(self.registro.read_bytes(), registro_prima)
        self.assertEqual(self.profilo.read_bytes(), self.vecchi_visti)
        self.assertEqual(len(list(self.radice.rglob("*.mkv"))), 34)
        self.assertEqual(len(list(self.radice.rglob("*.nfo"))), 9)



    def test_visual_order_preserves_canonical_history_progress_and_paths(self):
        sc = scheda()
        sc["_embedded"]["episodes"] = sc["_embedded"]["episodes"][:24]
        sc["ordine_visuale"] = {f"{st}x{n}": [1, (st - 1) * 12 + n]
                               for st in (1, 2) for n in range(1, 13)}
        paths = {**self.primo, **self.secondo}
        paths.pop(25)
        s = media.descrivi_serie(ORIGINALE, {1: paths}, sc, True)
        media.applica_visti([s])
        voce = {"tipo": "episodio", "percorso": paths[13], "stagione": 1, "episodio": 13,
                "percentuale": 86, "posizione_s": 1200}
        dati = self._dati([s], [voce])
        sid = dati._id_serie(s)
        with patch.object(tmdb, "scheda_serie", return_value=sc):
            result = dati.serie(sid)
        self.assertEqual([st["n"] for st in result["stagioni"]], [1])
        visual = result["visualizzazione_stagioni"]
        self.assertEqual([(st["n"], st["totale"], st["hai"]) for st in visual["stagioni"]],
                         [(1, 12, 12), (2, 12, 12)])
        resume = visual["prossimo_da_vedere"]
        self.assertEqual((resume["st"], resume["ep"], resume["st_canonica"], resume["ep_canonico"]),
                         (2, 1, 1, 13))
        episode = visual["stagioni"][1]["episodi"][0]
        self.assertEqual((episode["n"], episode["ep_canonico"], episode["pct"]), (1, 13, 86))
        self.assertTrue(visual["stagioni"][0]["episodi"][1]["visto"])
        self.assertEqual(dati.percorso({"serie": sid, "st": 1, "ep": 13}), paths[13])
        self.assertEqual(s["locale"], {1: paths})
        self.assertEqual(self.profilo.read_bytes(), self.vecchi_visti)
        historical = result["stagioni"] + [{"n": 2, "episodi": [{"n": 1, "visto": True}]}]
        self.assertIsNone(Dati._visualizzazione_stagioni(historical, sc["ordine_visuale"], None, None))
        # Home consumes only the verified inventory, without new provider requests.
        with patch.object(tmdb, "scheda_serie", side_effect=AssertionError("Home must not fetch metadata")):
            home = dati.home()
        self.assertEqual([(st["n"], st["totale"], st["hai"]) for st in home["anime"][0]["per_stagione"]],
                         [(1, 12, 12), (2, 12, 12)])
        cont = home["continua"][0]
        self.assertEqual((cont["st"], cont["ep"], cont["st_visuale"], cont["ep_visuale"], cont["pct"]),
                         (1, 13, 2, 1, 86))
        self.assertEqual(home["evidenza"][0]["azione"], {"st": 1, "ep": 13, "st_visuale": 2, "ep_visuale": 1})
        prima = repr(s)
        vista_classica = media.stagioni_visuali(s)
        self.assertEqual(vista_classica[2]["coordinate"][1], (1, 13))
        self.assertEqual(vista_classica[2]["hai"], list(range(1, 13)))
        self.assertIn(2, vista_classica[1]["visti"])
        self.assertEqual(repr(s), prima)
        # Noncanonical historical or local coordinates must force the original view.
        for modifica in ({"visti_archiviati": 1}, {"riconciliazione_incerta": True},
                         {"locale": {**s["locale"], 2: {1: paths[13]}}},
                         {"stagioni": {1: dict(s["stagioni"][1], visti=[2, 25])}}):
            ambiguo = dict(s, **modifica)
            self.assertEqual(media.numerazione_visuale(ambiguo), {})
            self.assertIs(media.stagioni_visuali(ambiguo), ambiguo["stagioni"])
            self.assertEqual(media.coordinata_visuale(ambiguo, 1, 13), (1, 13))
        self.assertEqual(dati.percorso({"serie": sid, "st": 1, "ep": 13}), paths[13])
        self.assertEqual(self.profilo.read_bytes(), self.vecchi_visti)

    def test_copie_nella_stessa_identita_locale(self):
        originale = Path(self.primo[3])
        seconda = originale.with_suffix(".mp4")
        seconda.write_bytes(b"seconda copia")
        accessorio = originale.with_suffix(".nfo")
        accessorio.write_text("metadati", encoding="utf-8")
        inventario = {}
        locali, _ = media.libreria(str(self.radice), inventario=inventario)
        nome = next(n for n, st in locali.items() if 3 in st[1])
        copie = inventario[nome][(1, 3)]
        self.assertEqual(set(copie), {str(originale), str(seconda)})
        self.assertEqual(copie[0], locali[nome][1][3])
        # La stessa identità conserva le copie anche quando non viene riconciliata con altre.
        separate = self.scansiona(lambda n, *a: scheda(11 if n == nome else 12))
        s = next(s for s in separate if s["nome"] == nome)
        self.assertEqual(set(media.percorsi_episodio(s, 1, 3)), set(copie))
        # Dopo la riconciliazione, tre copie reali, ma sempre 25 episodi univoci.
        terza = self.file(ORIGINALE, [3])[3]
        serie = self.scansiona(lambda *_: scheda())
        self.assertEqual(len(serie), 1)
        s = serie[0]
        self.assertEqual(len(s["locale"][1]), 25)
        self.assertEqual(set(media.percorsi_episodio(s, 1, 3)), set(copie) | {terza})
        dati = self._dati(serie, [{"tipo": "episodio", "percorso": str(seconda),
                                   "stagione": 1, "episodio": 3, "percentuale": 86}])
        self.assertEqual(dati.percorso({"serie": dati._id_serie(s), "st": 1, "ep": 3}), str(seconda))
        self.assertEqual(dati.home()["anime"][0]["episodi"], 25)
        self.assertTrue(all(Path(p).is_file() for p in set(copie) | {terza}))
        self.assertTrue(accessorio.is_file())
        self.assertEqual(self.profilo.read_bytes(), self.vecchi_visti)


    def test_sovrapposizione_conserva_copie_e_riprende_dal_percorso_giusto(self):
        copia = self.file(ORIGINALE, [3])[3]
        serie = self.scansiona(lambda *_: scheda())
        s = serie[0]
        self.assertEqual(len(s["locale"][1]), 25)
        self.assertEqual(set(media.percorsi_episodio(s, 1, 3)), {self.primo[3], copia})
        dati = self._dati(serie, [{"tipo": "episodio", "percorso": copia, "stagione": 1, "episodio": 3}])
        self.assertEqual(dati.percorso({"serie": dati._id_serie(s), "st": 1, "ep": 3}), copia)
        self.assertTrue(Path(copia).is_file() and Path(self.primo[3]).is_file())

    def test_omonimi_id_distinti_e_anni_contraddittori_restavano_separati(self):
        due = self.scansiona(lambda n, *a: scheda(11 if catalogo.chiave(n) == catalogo.chiave(ORIGINALE) else 12))
        self.assertEqual(len(due), 2)
        self.assertFalse(identificazioni.gruppi_serie())
        due = self.scansiona(lambda n, *a: scheda(11, anno="2013" if n == ORIGINALE else "2015"))
        self.assertEqual(len(due), 2)
        self.assertTrue(all(s["riconciliazione_incerta"] for s in due))
        self.assertFalse(identificazioni.gruppi_serie())

    def test_scansione_non_unisce_gruppi_legacy_con_alias_condiviso(self):
        gruppi = {
            "11": {"principale": ORIGINALE, "nomi": [ORIGINALE, "Alias comune"]},
            "12": {"principale": ERRATO, "nomi": [ERRATO, "Alias.comune"]},
        }
        identificazioni.ricorda_gruppi_serie(gruppi, {})
        prima = self.registro.read_bytes()
        alias = self.file("Alias comune", [26])
        due = self.scansiona(lambda *_: None)
        self.assertEqual(len(due), 3)
        self.assertTrue(all(s["riconciliazione_incerta"] for s in due))
        self.assertEqual({catalogo.chiave(s["nome"]): s["locale"][1] for s in due},
                         {catalogo.chiave(ORIGINALE): self.secondo, catalogo.chiave(ERRATO): self.primo,
                          catalogo.chiave("Alias comune"): alias})
        self.assertEqual(self.registro.read_bytes(), prima)
        # Even with catalogue metadata the contested groups remain separate.
        verificate = self.scansiona(lambda n, *a: scheda(11 if n == ORIGINALE else 12))
        self.assertEqual(len(verificate), 3)
        self.assertTrue(all(s["riconciliazione_incerta"] for s in verificate))
        self.assertEqual(self.registro.read_bytes(), prima)
        # An uncertain card must not attach the other edition's historical labels.
        s = dict(media.descrivi_serie(ORIGINALE, {1: self.secondo}, scheda()), riconciliazione_incerta=True, alias=[ERRATO])
        self.assertEqual(media.chiavi_serie(s), {catalogo.chiave(ORIGINALE)})
        media.applica_visti([s])
        self.assertEqual(s["stagioni"][1]["visti"], [2])
        self.assertEqual(self.profilo.read_bytes(), self.vecchi_visti)

    def test_scheda_archiviata_non_usa_episodi_del_remake(self):
        vecchia, nuova = "Hunter x Hunter (1999)", "Hunter x Hunter (2011)"
        storico = visti.carica()
        storico["serie"][catalogo.chiave(vecchia)] = {
            "nome": vecchia, "episodi": {f"1x{ep}": "manuale" for ep in range(1, 63)}}
        visti.salva(storico)
        prima = self.profilo.read_bytes()
        sc_nuova = dict(scheda(12, anno="2011"), name=nuova)
        s = media.descrivi_serie(nuova, {1: self.file(nuova, range(1, 19))}, sc_nuova, True)
        media.applica_visti([s])
        self.assertEqual(s["n_visti"], 0)
        dati = self._dati([s])
        sid = catalogo.chiave(vecchia)
        for errata in (sc_nuova, dict(sc_nuova, premiered="")):
            with self.subTest(premiered=errata["premiered"]), patch.object(media, "scheda_serie", return_value=errata):
                archiviata, _ = dati._serie_archiviata(sid, storico)
                self.assertIsNone(archiviata["_scheda"])
                self.assertEqual(archiviata["info"]["anno"], "1999")
                self.assertEqual(archiviata["n_visti"], 62)
                dettaglio = dati.serie(sid)
                self.assertEqual(dettaglio["anno"], "1999")
                self.assertEqual(len(dettaglio["stagioni"][0]["episodi"]), 62)
                self.assertTrue(all(ep["visto"] and not ep["hai"] for ep in dettaglio["stagioni"][0]["episodi"]))
        corretta = dict(scheda(11, anno="1999"), name=vecchia)
        with patch.object(media, "scheda_serie", return_value=corretta):
            archiviata, _ = dati._serie_archiviata(sid, storico)
        self.assertIs(archiviata["_scheda"], corretta)
        self.assertEqual(archiviata["info"]["id"], 11)
        self.assertEqual(self.profilo.read_bytes(), prima)

    def test_dettaglio_incerto_non_espone_alias_di_altra_serie(self):
        sc = dict(scheda(), name=ERRATO)
        s = dict(media.descrivi_serie(ORIGINALE, {1: self.secondo}, sc),
                 riconciliazione_incerta=True, alias=[ERRATO])
        media.applica_visti([s])
        dati = self._dati([s])
        self.assertIsNone(dati._trova_serie(catalogo.chiave(ERRATO)))
        with patch.object(tmdb, "scheda_serie", return_value=sc):
            dettaglio = dati.serie(dati._id_serie(s))
        self.assertEqual([ep["n"] for ep in dettaglio["stagioni"][0]["episodi"] if ep["visto"]], [2])
        self.assertEqual(self.profilo.read_bytes(), self.vecchi_visti)

    def test_profili_tombstone_storico_senza_file_e_nessuna_scrittura_di_visione(self):
        serie = self.scansiona(lambda *_: scheda())
        nome = serie[0]["nome"]
        d = visti.carica()
        d["serie"][catalogo.chiave(ERRATO)]["episodi"]["5x2"] = "2024-01-11"
        self.assertEqual(visti.episodi_visti(d, nome), {(1, 1), (1, 2), (5, 2)})
        self.profilo = self.secondo_profilo
        visti.salva({"serie": {catalogo.chiave(ERRATO): {"nome": ERRATO, "episodi": {"1x13": "manuale", "1x1": "manuale"}}},
                     "film": {}, "tolti": {catalogo.chiave(ORIGINALE): ["1x1"]}})
        prima = self.profilo.read_bytes()
        media.applica_visti(serie)
        self.assertEqual(serie[0]["stagioni"][1]["visti"], [13])
        self.assertEqual(self.profilo.read_bytes(), prima)
        visti.segna(nome, 1, 13, visto=False)
        self.assertEqual(visti.episodi_visti(visti.carica(), nome), set())
        visti.segna(nome, 1, 13, visto=True)
        self.assertEqual(visti.episodi_visti(visti.carica(), nome), {(1, 13)})
        with patch.object(archivio, "carica", return_value={"serie": {}, "film": {}}):
            assenti, _ = archivio.non_piu_sul_pc(d, set(), set())
            self.assertEqual(len(assenti), 1)
            self.assertEqual(assenti[0]["visti"], 3)

    def test_riconcilia_dopo_la_conferma_dei_soli_metadati(self):
        prima = self.scansiona(lambda n, *a: scheda(11 if n == ORIGINALE else 12))
        dati = self._dati(prima)
        vecchia = next(s for s in prima if s["info"]["id"] == 12)
        pag = Pagine(dati.app, dati)
        with (patch.object(tmdb, "attivo", return_value=True),
              patch.object(tmdb, "scheda_serie", return_value=scheda()),
              patch("core.riprese.sposta") as progressi):
            self.assertTrue(pag.fai({"azione": "correggi_identificazione", "tipo": "serie",
                                     "id": dati._id_serie(vecchia), "tmdb": 11})["ok"])
            progressi.assert_not_called()
        self.assertEqual(len(dati.arc().analisi), 1)
        self.assertEqual(len(dati.serie(dati._id_serie(vecchia))["stagioni"][0]["episodi"]), 25)
        self.assertEqual(self.profilo.read_bytes(), self.vecchi_visti)
        self.assertEqual(len(list(self.radice.rglob("*.mkv"))), 25)

    def test_la_pulizia_non_tocca_un_gruppo_riconciliato(self):
        self.scansiona(lambda *_: scheda())
        d = visti.carica()
        for nome, numeri in ((ERRATO, self.primo), (ORIGINALE, self.secondo)):
            d["serie"][catalogo.chiave(nome)]["episodi"].update({f"1x{n}": "manuale" for n in numeri})
        visti.salva(d)
        with (patch.object(pulizia_visti, "stato", return_value={"tieni": []}),
              patch("core.sonno.titoli_recenti", return_value=set())):
            self.assertEqual(pulizia_visti.da_cancellare_in_automatico(str(self.radice), subito=True), [])
        self.assertEqual(len(list(self.radice.rglob("*.mkv"))), 25)

    def test_pulizia_protegge_varianti_normalizzate_dei_gruppi(self):
        d = visti.carica()
        for nome, numeri in ((ERRATO, self.primo), (ORIGINALE, self.secondo)):
            d["serie"][catalogo.chiave(nome)]["episodi"].update({f"1x{n}": "manuale" for n in numeri})
        visti.salva(d)
        prima = self.profilo.read_bytes()
        with (patch.object(pulizia_visti, "stato", return_value={"tieni": []}),
              patch("core.sonno.titoli_recenti", return_value=set())):
            def candidati():
                return {x["percorso"] for x in pulizia_visti.da_cancellare_in_automatico(str(self.radice), subito=True)}
            tutti = set(self.primo.values()) | set(self.secondo.values())
            self.assertEqual(candidati(), tutti)
            for alias in ("ATTACK ON TITAN", "Attack.On.Titan"):
                with self.subTest(alias=alias):
                    identificazioni.ricorda_gruppi_serie(
                        {"11": {"principale": alias, "nomi": [alias, "Alias verificato"]}}, {})
                    registro = self.registro.read_bytes()
                    self.assertEqual(candidati(), set(self.primo.values()))
                    self.assertEqual(self.registro.read_bytes(), registro)
        self.assertEqual(self.profilo.read_bytes(), prima)
        self.assertTrue(all(Path(p).is_file() for p in tutti))

    def test_registro_gruppi_non_valido_blocca_pulizia(self):
        self.scansiona(lambda *_: scheda())
        d = visti.carica()
        for nome, numeri in ((ERRATO, self.primo), (ORIGINALE, self.secondo)):
            d["serie"][catalogo.chiave(nome)]["episodi"].update({f"1x{n}": "manuale" for n in numeri})
        residua = "Serie residua"
        cartella = self.radice / "Anime" / residua
        cartella.mkdir()
        accessorio = cartella / "serie.nfo"
        accessorio.write_text("test", encoding="utf-8")
        d["serie"][catalogo.chiave(residua)] = {"nome": residua, "episodi": {"1x1": "manuale"}}
        visti.salva(d)
        with (patch.object(pulizia_visti, "stato", return_value={"tieni": []}),
              patch("core.sonno.titoli_recenti", return_value=set())):
            # Un registro valido ma senza gruppi non cambia la pulizia ordinaria.
            self.registro.write_text("{}", encoding="utf-8")
            self.assertTrue(pulizia_visti.da_cancellare_in_automatico(str(self.radice), subito=True))
            self.assertIn(str(accessorio), {x["percorso"] for x in pulizia_visti.residui_serie_finite(str(self.radice))})
            # JSON sintatticamente valido ma schema gruppi danneggiato.
            for registro in ('{"gruppi_serie": []}', '{"gruppi_serie": {"11": {"nomi": []}}}', "{"):
                self.registro.write_text(registro, encoding="utf-8")
                with self.subTest(registro=registro):
                    self.assertEqual(pulizia_visti.da_cancellare_in_automatico(str(self.radice), subito=True), [])
                    self.assertEqual(pulizia_visti.residui_serie_finite(str(self.radice)), [])
        self.assertEqual(len(list(self.radice.rglob("*.mkv"))), 25)
        self.assertTrue(accessorio.is_file())


if __name__ == "__main__":
    unittest.main()
