"""The history of what was watched: two copies that check each other, resets, doubts, and what may be deleted."""
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from core import backup, catalogo, compiti, identificazioni, pulizia_visti, riprese, visioni, visti


class ProveRegistroIndipendente(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch("core.android.cartella_dati", return_value=str(self.root / "dati")))
        self.enterContext(patch("core.backup.destinazione", return_value=str(self.root / "backup")))
        self.a = visti.profili.crea("Fixture A")["id"]
        self.b = visti.profili.crea("Fixture B")["id"]
        visti.profili.imposta_attivo(self.a)

    def test_arrivato_qui_rifiuta_identita_incerta_senza_scritture(self):
        from core.ui_web import Dati
        dati = object.__new__(Dati)
        nome = "Serie fixture (1999)"
        visti.segna(nome, 1, 1)
        visti.segna("Serie fixture (2011)", 1, 2)
        locale, copia = Path(visti._file()), Path(visti._registro_indipendente(self.a))
        prima = locale.read_bytes(), copia.read_bytes()
        s = {"nome": nome, "riconciliazione_incerta": True}
        with patch.object(dati, "_trova_serie", return_value=s), \
             patch.object(dati, "serie") as metadati, \
             patch.object(riprese, "segna_reset_serie") as reset:
            self.assertFalse(dati.arrivato_qui({"serie": "x", "st": 1, "ep": 2})["ok"])
            self.assertFalse(dati.arrivato_qui({"serie": "x", "annulla": "vecchio"})["ok"])
            metadati.assert_not_called()
            reset.assert_not_called()
        self.assertEqual((locale.read_bytes(), copia.read_bytes()), prima)

    def test_firma_arrivato_qui_isola_altra_edizione(self):
        from core.ui_web import Dati
        nome, altra = "Serie fixture (1999)", "Serie fixture (2011)"
        s = {"nome": nome, "alias": [altra], "info": {"nome": altra}}
        visti.segna(nome, 1, 1)
        with patch.object(riprese, "tutte", return_value={}):
            firma, gia = Dati._stato_arrivo(s)
            self.assertEqual(gia, {(1, 1)})
            visti.segna(altra, 1, 2)
            self.assertEqual(Dati._stato_arrivo(s), (firma, gia))
            visti.segna(nome, 1, 3)
            firma2, gia2 = Dati._stato_arrivo(s)
            self.assertNotEqual(firma2, firma)
            self.assertEqual(gia2, {(1, 1), (1, 3)})

    def test_recupero_edizione_aggiunge_solo_coordinate_confermate(self):
        vecchia, nuova = "Hunter x Hunter (1999)", "Hunter x Hunter (2011)"
        k1, k2 = catalogo.chiave(vecchia), catalogo.chiave(nuova)
        episodi = [(1, n) for n in range(1, 63)]
        scheda = {"id": 11, "premiered": "1999-10-16", "stato_it": "Conclusa",
                  "_embedded": {"episodes": [{"season": st, "number": ep} for st, ep in episodi]}}
        visti.segna(vecchia, 1, 1, data="2026-12-22")
        visti.segna(vecchia, 1, 2, visto=False)
        visti.segna(nuova, 1, 5, data="2026-12-27")
        d = visti.carica()
        altro = visti.carica(self.b)
        locale, copia = Path(visti._file()), Path(visti._registro_indipendente(self.a))
        prima = locale.read_bytes(), copia.read_bytes()
        piano = visti.anteprima_recupero_edizione(vecchia, 11, scheda, episodi)
        self.assertEqual(piano["gia_visti"], ["1x1"])
        self.assertEqual(piano["reset_da_rispettare"], ["1x2"])
        self.assertEqual(piano["da_aggiungere"], [f"1x{ep}" for ep in range(3, 63)])
        self.assertEqual((locale.read_bytes(), copia.read_bytes()), prima)
        with self.assertRaises(ValueError):
            visti.applica_recupero_edizione(vecchia, 11, scheda, episodi, piano)
        self.assertEqual((locale.read_bytes(), copia.read_bytes()), prima)
        self.assertEqual(visti.applica_recupero_edizione(vecchia, 11, scheda, episodi, piano, conferma=True), 60)
        dopo = visti.carica()
        self.assertEqual(dopo["serie"][k1]["episodi"]["1x1"], "2026-12-22")
        self.assertEqual(dopo["serie"][k1]["episodi"]["1x3"], visti.RECUPERATO)
        self.assertEqual(len(visti.episodi_visti(dopo, vecchia)), 61)
        self.assertEqual(dopo["serie"][k2], d["serie"][k2])
        self.assertEqual(dopo["tolti"], d["tolti"])
        self.assertEqual(dopo["tolti_quando"], d["tolti_quando"])
        self.assertEqual(visti.carica(self.b), altro)
        self.assertEqual(locale.read_bytes(), copia.read_bytes())
        self.assertFalse(pulizia_visti._data_verificabile(visti.RECUPERATO))
        self.assertFalse(pulizia_visti._guardato_davvero(visti.RECUPERATO, {}, ""))
        ripetuto = visti.anteprima_recupero_edizione(vecchia, 11, scheda, episodi)
        self.assertEqual(visti.applica_recupero_edizione(vecchia, 11, scheda, episodi, ripetuto, conferma=True), 0)
        self.assertEqual(visti.carica(), dopo)

    def test_recupero_edizione_rifiuta_ambiguita_e_anteprima_obsoleta(self):
        nome = "Serie fixture (1999)"
        episodi = [(1, 1)]
        scheda = {"id": 11, "premiered": "1999-01-01", "stato_it": "Conclusa",
                  "_embedded": {"episodes": [{"season": 1, "number": 1}]}}
        for titolo, sid, sc, eps in (
                ("Serie fixture", 11, scheda, episodi),
                (nome, 12, scheda, episodi),
                (nome, 11, dict(scheda, premiered="2011-01-01"), episodi),
                (nome, 11, scheda, [(1, 2)]),
                (nome, 11, scheda, [(True, 1)])):
            with self.subTest(titolo=titolo, sid=sid, eps=eps), self.assertRaises(ValueError):
                visti.anteprima_recupero_edizione(titolo, sid, sc, eps)
        piano = visti.anteprima_recupero_edizione(nome, 11, scheda, episodi)
        visti.segna("Altro titolo (2011)", 1, 1)
        with self.assertRaises(ValueError):
            visti.applica_recupero_edizione(nome, 11, scheda, episodi, piano, conferma=True)
        piano = visti.anteprima_recupero_edizione(nome, 11, scheda, episodi)
        visti.profili.imposta_attivo(self.b)
        visti.profili.imposta_attivo(self.a)
        with self.assertRaises(ValueError):
            visti.applica_recupero_edizione(nome, 11, scheda, episodi, piano, conferma=True)
        piano = visti.anteprima_recupero_edizione(nome, 11, scheda, episodi)
        identificazioni.ricorda_gruppi_serie(
            {"12": {"principale": nome, "nomi": [nome, "Alias (1999)"]}}, {})
        with self.assertRaises(ValueError):
            visti.applica_recupero_edizione(nome, 11, scheda, episodi, piano, conferma=True)
        self.assertNotIn(catalogo.chiave(nome), visti.carica()["serie"])

    def test_recupero_storico_web_solo_pc_con_token_e_catalogo_server(self):
        from core import tmdb
        from core.ui_web_pagine import Pagine
        pagina = object.__new__(Pagine)
        pagina.app = SimpleNamespace()
        nome = "Serie fixture (1999)"
        richiesta = {"azione": "recupero_storico_anteprima", "titolo": "Serie fixture",
                     "anno": "1999", "stagione": 1, "dal": 1, "al": 2}
        scheda = {"id": 11, "name": "Serie fixture", "premiered": "1999-01-01", "stato_it": "Conclusa",
                  "_embedded": {"episodes": [{"season": 1, "number": n} for n in (1, 2)]}}
        visti.segna("Serie fixture (2011)", 1, 1)
        prima = visti.carica()
        with (patch.object(tmdb, "attivo", return_value=True),
              patch.object(tmdb, "cerca_serie", return_value=11) as cerca,
              patch.object(tmdb, "scheda_serie", return_value=scheda) as info):
            self.assertFalse(pagina.fai(dict(richiesta, _remoto=True))["ok"])
            self.assertFalse(pagina.fai(dict(richiesta, dal=True))["ok"])
            cerca.assert_not_called()
            self.assertFalse(pagina.fai({"azione": "recupero_storico_conferma", "conferma": True, "token": "fake"})["ok"])
            piano = pagina.fai(dict(richiesta, scheda={"id": 999}))
            self.assertTrue(piano["ok"], piano)
            cerca.assert_called_once_with(nome)
            info.assert_called_once_with(nome, id_tmdb=11, episodi_richiesti={1: {1, 2}})
            self.assertEqual(piano["da_aggiungere"], ["1x1", "1x2"])
            self.assertEqual(visti.carica(), prima)
            conferma = {"azione": "recupero_storico_conferma", "token": piano["token"], "conferma": True}
            for modifica in ({"_remoto": True}, {"token": "fake"}, {"conferma": 1}):
                self.assertFalse(pagina.fai(dict(conferma, **modifica))["ok"])
                self.assertEqual(visti.carica(), prima)
            self.assertEqual(pagina.fai(dict(conferma, titolo="Altra", scheda={"id": 999})), {"ok": True, "aggiunti": 2})
            self.assertEqual(cerca.call_count, 2)
            self.assertEqual(info.call_count, 2)
            self.assertFalse(pagina.fai(conferma)["ok"])
            self.assertEqual(visti.episodi_visti(visti.carica(), nome), {(1, 1), (1, 2)})
            self.assertEqual(visti.carica()["serie"][catalogo.chiave("Serie fixture (2011)")],
                             prima["serie"][catalogo.chiave("Serie fixture (2011)")])

    def test_remake_visti_tolti_a_mano_e_vecchia_edizione_recuperata(self):
        """Owner, 29 Dec: 62 episodes of 1999 ended on the 2011 card; he took them all off there and saw only the first of 2011."""
        from core import archivio, tmdb
        from core.ui_web_pagine import Pagine
        vecchia = "Hunter x Hunter (1999)"
        scheda = {"id": 11, "name": "Hunter × Hunter", "premiered": "1999-10-16", "stato_it": "Conclusa",
                  "_embedded": {"episodes": [{"season": 1, "number": n} for n in range(1, 63)]}}
        gruppo = {"11": {"principale": "Hunter x Hunter", "nomi": ["Hunter x Hunter", "Hunter × Hunter"]}}
        # How the PC may call the 2011 series, and what it may still remember of the old one.
        casi = [("Hunter x Hunter (2011)", {}, {}), ("Hunter x Hunter", {}, {}),
                ("Hunter x Hunter", {"22": {"principale": "Hunter x Hunter", "nomi": ["Hunter x Hunter", "HunterxHunter (2011)"]}}, {}),
                ("Hunter x Hunter (2011)", gruppo, {}), ("Hunter x Hunter (2011)", {}, {"Hunter x Hunter": 11})]
        for n, (nuova, gruppi, manuali) in enumerate(casi):
            with self.subTest(n=n, nuova=nuova):
                visti.profili.imposta_attivo(visti.profili.crea(f"Caso {n}")["id"])
                with patch.object(identificazioni, "_file", return_value=self.root / f"identita{n}.json"):
                    identificazioni.ricorda_gruppi_serie(gruppi, {})
                    for nome, sid in manuali.items():
                        identificazioni.salva("serie", nome, sid)
                    visti.segna_episodi(nuova, 1, range(1, 63))
                    visti.segna_episodi(nuova, 1, range(1, 63), False)
                    visti.segna(nuova, 1, 1)
                    pagina = object.__new__(Pagine)
                    pagina.app = SimpleNamespace()
                    with (patch.object(tmdb, "attivo", return_value=True), patch.object(tmdb, "cerca_serie", return_value=11),
                          patch.object(tmdb, "scheda_serie", return_value=scheda)):
                        piano = pagina.fai({"azione": "recupero_storico_anteprima", "titolo": "Hunter x Hunter", "anno": "1999",
                                            "stagione": 1, "dal": 1, "al": 62})
                        self.assertEqual(len(piano.get("da_aggiungere", [])), 62, piano)
                        self.assertEqual(pagina.fai({"azione": "recupero_storico_conferma", "token": piano["token"], "conferma": True}),
                                         {"ok": True, "aggiunti": 62})
                    d = visti.carica()
                    self.assertEqual(visti.episodi_visti(d, nuova), {(1, 1)})
                    self.assertEqual(len(visti.episodi_visti(d, vecchia)), 62)
                    presenti, _ = archivio.presenti([{"nome": nuova, "locale": {}}], [])
                    self.assertEqual([(s["nome"], s["visti"]) for s in archivio.non_piu_sul_pc(d, presenti, set())[0]], [(vecchia, 62)])
        # If the old group still has its own history, nothing is doubled.
        with patch.object(identificazioni, "_file", return_value=self.root / "identita-piena.json"):
            visti.profili.imposta_attivo(self.a)
            identificazioni.ricorda_gruppi_serie(gruppo, {})
            visti.segna("Hunter x Hunter", 1, 1)
            with self.assertRaises(ValueError):
                visti.anteprima_recupero_edizione(vecchia, 11, scheda, [(1, 2)])

    def test_recupero_storico_web_rifiuta_catalogo_cambiato_e_token_scaduto(self):
        from core import tmdb
        from core.ui_web_pagine import Pagine
        pagina = object.__new__(Pagine)
        pagina.app = SimpleNamespace()
        richiesta = {"azione": "recupero_storico_anteprima", "titolo": "Serie fixture",
                     "anno": "1999", "stagione": 1, "dal": 1, "al": 1}
        scheda = {"id": 11, "premiered": "1999-01-01", "stato_it": "Conclusa",
                  "_embedded": {"episodes": [{"season": 1, "number": 1}]}}
        prima = visti.carica()
        with (patch.object(tmdb, "attivo", return_value=True),
              patch.object(tmdb, "cerca_serie", return_value=11),
              patch.object(tmdb, "scheda_serie", return_value=scheda) as info):
            for caso in ("catalogo", "scadenza", "profilo"):
                with self.subTest(caso=caso):
                    piano = pagina.fai(richiesta)
                    self.assertTrue(piano["ok"], piano)
                    conferma = {"azione": "recupero_storico_conferma", "token": piano["token"], "conferma": True}
                    azione = (patch.object(tmdb, "scheda_serie", return_value=dict(scheda, premiered="2011-01-01"))
                              if caso == "catalogo" else patch("core.ui_web_pagine.time.monotonic", return_value=pagina._recupero_storico[1] + 1)
                              if caso == "scadenza" else patch.object(visti.profili, "contesto_attivo", return_value=(self.b, 999)))
                    with azione:
                        self.assertFalse(pagina.fai(conferma)["ok"])
                    self.assertEqual(visti.carica(), prima)

    def test_indipendenza_fisica_backup(self):
        for dischi, atteso in [((0, 0), False), ((0, 1), True), ((0, None), None)]:
            with patch.object(backup, "_disco_fisico_windows", side_effect=dischi):
                self.assertIs(backup.indipendenza_fisica("origine", "copia"), atteso)

    def test_ripresa_film_identita_ambigua(self):
        visti.segna_film("Film fixture", True, 2008,
                         data="2026-12-22T09:00:00Z")
        voce = {"tipo": "film", "titolo": "Film fixture",
                "ultima_visione": "2026-12-22T08:00:00Z"}
        self.assertFalse(visti.ripresa_ammessa(voce))
        self.assertFalse(visti.ripresa_ammessa(dict(voce, anno=2008)))
        self.assertTrue(visti.ripresa_ammessa(dict(voce, anno=2018)))
        self.assertTrue(visti.ripresa_ammessa(dict(voce, anno=2008,
                              ultima_visione="2026-12-22T10:00:00Z")))
        visti.segna_film("Film fixture", False, 2008)
        self.assertFalse(visti.ripresa_ammessa(voce))

    def test_recupero_rollback_reset_e_isolamento(self):
        locale = Path(visti._file())
        visti.segna_film("Fixture", True, 2008)
        vecchio = locale.read_bytes()
        visti.segna_film("Fixture", False, 2008)
        atteso = visti.carica()
        copia = Path(visti._registro_indipendente(self.a))
        originale = copia.read_bytes()
        altro = visti.carica(self.b)
        self.assertNotEqual(copia, Path(visti._registro_indipendente(self.b)))
        for contenuto in (vecchio, b'{"serie":', None):
            with self.subTest(contenuto=contenuto):
                if contenuto is None:
                    locale.unlink()
                else:
                    locale.write_bytes(contenuto)
                self.assertEqual(visti.carica(), atteso)
                self.assertEqual(locale.read_bytes(), originale)
                self.assertEqual(copia.read_bytes(), originale)
                self.assertEqual(visti.carica(self.b), altro)
        self.assertNotIn(catalogo.chiave("Fixture"), atteso["film"])
        self.assertIn(catalogo.chiave("Fixture"), atteso["reset_film"])

    def test_copia_indipendente_invalida_non_sovrascritta(self):
        atteso = visti.carica()
        locale = Path(visti._file())
        prima = locale.read_bytes()
        copia = Path(visti._registro_indipendente(self.a))
        for dati in (b'{"serie":', json.dumps(dict(atteso, film={"x": []})).encode(),
                     json.dumps(dict(atteso, revisione_storico=True)).encode(),
                     json.dumps(dict(atteso, film={"x": {"data": "manuale"}})).encode()):
            with self.subTest(dati=dati):
                copia.write_bytes(dati)
                with self.assertRaises(ValueError):
                    visti.carica()
                self.assertEqual(copia.read_bytes(), dati)
                self.assertEqual(locale.read_bytes(), prima)

    def test_scritture_obsolete_e_backup_indisponibile(self):
        vecchio = visti.carica()
        visti.segna_film("Fixture", True, 2008)
        corrente = visti.carica()
        locale = Path(visti._file())
        copia = Path(visti._registro_indipendente(self.a))
        prima = locale.read_bytes(), copia.read_bytes()
        senza = deepcopy(corrente)
        senza.pop("revisione_storico")
        for dati in (vecchio, senza):
            with self.assertRaises(ValueError):
                visti.salva(dati)
            self.assertEqual((locale.read_bytes(), copia.read_bytes()), prima)
        with patch("core.backup.destinazione", return_value=""):
            with self.assertRaises(RuntimeError):
                visti.carica(rigorosa=True)
            with self.assertRaises(RuntimeError):
                visti.salva(corrente)
        self.assertEqual((locale.read_bytes(), copia.read_bytes()), prima)
        copia.unlink()
        with self.assertRaises(ValueError):
            visti.carica()
        self.assertFalse(copia.exists())
        self.assertEqual(locale.read_bytes(), prima[0])

    def test_pulizia_bloccata_backup_non_indipendente(self):
        for esito in (False, None):
            with patch.object(backup, "indipendenza_fisica", return_value=esito), \
                 patch.object(compiti.impostazioni, "carica", return_value={"auto_cancella": True}), \
                 patch.object(pulizia_visti, "da_cancellare_in_automatico") as candidati:
                compiti._cancella_in_automatico(SimpleNamespace())
                candidati.assert_not_called()

    def test_pulizia_integrata_reset_e_cambio_profilo(self):
        for cambio in ("reset", "profilo", "cestino", "tieni"):
            visti.profili.imposta_attivo(self.a)
            visti.segna_film("Film fixture", True, 2008)
            p = self.root / (cambio + ".mkv")
            p.write_bytes(b"fixture")
            voce = {"percorso": str(p), "titolo": "Film fixture"}
            preferenze = {"auto_cancella": True, "pulizia_cestino": False}
            tenuti = []
            def candidati(*args, **kwargs):
                if cambio == "reset":
                    visti.segna_film("Film fixture", False, 2008)
                elif cambio == "profilo":
                    visti.profili.imposta_attivo(self.b)
                elif cambio == "tieni":
                    tenuti.append(str(p))
                else:
                    preferenze["pulizia_cestino"] = True
                return [voce]
            with patch.object(backup, "indipendenza_fisica", return_value=True), \
                 patch.object(compiti, "cartella_media", return_value=str(self.root)), \
                 patch.object(compiti.impostazioni, "carica", side_effect=lambda: dict(preferenze)), \
                 patch.object(pulizia_visti, "da_cancellare_in_automatico", side_effect=candidati), \
                 patch.object(pulizia_visti, "residui_serie_finite", return_value=[]), \
                 patch.object(identificazioni, "percorsi_protetti", return_value=set()), \
                 patch.object(pulizia_visti, "annuncia", side_effect=lambda voci, _subito: (voci, [])), \
                 patch.object(pulizia_visti, "stato", return_value={"tieni": tenuti}), \
                 patch.object(pulizia_visti, "salva"):
                compiti._cancella_in_automatico(SimpleNamespace())
            self.assertEqual(p.read_bytes(), b"fixture")

    def test_audit_scritture_e_data_film(self):
        corrente = visti.carica()
        copia = Path(visti._registro_indipendente(self.a))
        locale = Path(visti._file())
        prima = locale.read_bytes(), copia.read_bytes()
        senza = deepcopy(corrente)
        senza.pop("revisione_storico")
        with self.assertRaises(ValueError):
            visti.salva(senza)
        alterato = deepcopy(corrente)
        alterato["film"]["x"] = {"nome": "X", "data": None}
        with self.assertRaises(ValueError):
            visti.salva(alterato)
        with self.assertRaises(ValueError):
            visti.copia_storico_indipendente(alterato)
        self.assertEqual((locale.read_bytes(), copia.read_bytes()), prima)
        self.assertEqual(visti.copia_storico_indipendente(corrente), str(copia))

    def test_migrazione_legacy_e_conflitto_pari_revisione(self):
        locale = Path(visti._file())
        locale.parent.mkdir(parents=True, exist_ok=True)
        k = catalogo.chiave("Fixture")
        legacy = {"serie": {}, "film": {k: {"nome": "Fixture", "anno": 2008,
                                             "data": "manuale"}}, "tolti": {}}
        locale.write_text(json.dumps(legacy), encoding="utf-8")
        copia = Path(visti._registro_indipendente(self.a))
        self.assertFalse(copia.exists())
        corrente = visti.carica()
        self.assertEqual(corrente, dict(legacy, revisione_storico=1))
        prima = copia.read_bytes()
        divergente = dict(corrente, film={})
        locale.write_text(json.dumps(divergente), encoding="utf-8")
        locale_prima = locale.read_bytes()
        with self.assertRaises(ValueError):
            visti.carica(rigorosa=True)
        self.assertEqual(copia.read_bytes(), prima)
        self.assertEqual(locale.read_bytes(), locale_prima)

    NEGATIVO = [{"tipo": "film", "titolo": "Fixture", "anno": 2008, "percorso": "F:/Film/Fixture.mkv"},
                {"tipo": "episodio", "serie": "Serie fixture", "stagione": 1, "episodio": 2}]

    def _in_conflitto(self):
        """A doubt left by the versions that also read another program: it stays until the owner decides."""
        visti.segna_film("Fixture", True, 2008, data="2026-12-22T09:00:00Z")
        visti.segna("Serie fixture", 1, 1, data="2026-12-22T09:00:00Z")
        visti.segna("Serie fixture", 1, 2, data="2026-12-22T09:00:00Z")
        d = visti.carica()
        d.update(conflitto_inventario=True, conflitti_inventario=deepcopy(self.NEGATIVO))
        visti.salva(d)
        d = visti.carica()
        self.assertEqual([visti.nome_voce(v) for v in d["conflitti_inventario"]], ["Fixture (2008)", "Serie fixture S01E02"])
        return d, {"revisione": d["revisione_storico"], "contesto": visti.profili.contesto_attivo()}

    def test_un_dubbio_ferma_la_cancellazione(self):
        self._in_conflitto()
        self.assertEqual(pulizia_visti.da_cancellare_in_automatico(str(self.root), subito=True), [])
        with self.assertRaises(ValueError):
            visti.risolvi_conflitto_inventario()
        self.assertTrue(visti.risolvi_conflitto_inventario(conferma=True))
        self.assertFalse(visti.carica().get("conflitto_inventario"))
        self.assertFalse(visti.risolvi_conflitto_inventario(conferma=True))

    def test_scelta_li_ho_visti(self):
        prima, dati = self._in_conflitto()
        self.assertEqual(len(visti.decidi_conflitto("storico", **dati)), 2)
        d = visti.carica()
        self.assertEqual((d["film"], d["serie"]), (prima["film"], prima["serie"]))
        self.assertFalse(d.get("conflitto_inventario") or d.get("conflitti_inventario"))

    def test_scelta_da_vedere_toglie_solo_quelli_finche_non_si_riguardano(self):
        _, dati = self._in_conflitto()
        visti.decidi_conflitto("da_vedere", **dati)
        d = visti.carica()
        self.assertNotIn(catalogo.chiave("Fixture"), d["film"])
        self.assertEqual(visti.episodi_visti(d, "Serie fixture"), {(1, 1)})
        self.assertFalse(d.get("conflitto_inventario") or d.get("conflitti_inventario"))
        visti.segna("Serie fixture", 1, 2, data="2026-12-24T21:00:00+01:00")
        visti.segna_film("Fixture", True, 2008, data="2026-12-24T21:00:00+01:00")
        d = visti.carica()
        self.assertTrue(catalogo.chiave("Fixture") in d["film"] and (1, 2) in visti.episodi_visti(d, "Serie fixture"))

    def test_f25_04_scelta_rifiutata_se_qualcosa_e_cambiato(self):
        prima, dati = self._in_conflitto()
        for scelta, modifica in (("altro", {}), ("storico", {"revisione": dati["revisione"] - 1}), ("da_vedere", {"contesto": ("x", 1)})):
            with self.subTest(scelta=scelta), self.assertRaises(ValueError):
                visti.decidi_conflitto(scelta, **dict(dati, **modifica))
            self.assertEqual(visti.carica(), prima)
        visti.profili.imposta_attivo(self.b)
        with self.assertRaises(ValueError):
            visti.decidi_conflitto("da_vedere", **dati)
        visti.profili.imposta_attivo(self.a)
        self.assertEqual(visti.carica()["film"], prima["film"])

    def test_autorizzazione_web_verifica_storico(self):
        from core.ui_web_pagine import Pagine
        pagina = object.__new__(Pagine)
        pagina.app = SimpleNamespace()
        d, dati = self._in_conflitto()
        richiesta = {"azione": "verifica_storico", "conferma": True, "revisione": dati["revisione"], "contesto": list(dati["contesto"])}
        for modifica in ({"_remoto": True}, {"conferma": False}, {"conferma": 1},
                         {"revisione": -1}, {"revisione": True}, {"contesto": []}):
            self.assertFalse(pagina.fai(dict(richiesta, **modifica))["ok"])
            self.assertEqual(visti.carica(), d)
        self.assertTrue(pagina.fai(richiesta)["ok"])
        self.assertFalse(visti.carica().get("conflitto_inventario", False))
        self.assertFalse(pagina.fai(richiesta)["ok"])

    def test_ripresa_dopo_averlo_visto(self):
        visti.segna("Serie fixture", 1, 1, data="2026-12-22T09:00:00Z")
        voce = {"tipo": "episodio", "serie": "Serie fixture", "stagione": 1, "episodio": 1, "posizione_s": 900, "ultima_visione": "2026-12-22T08:00:00Z"}
        self.assertEqual(visti.voci_continua({"continua": [voce]}), [])
        nuova = dict(voce, ultima_visione="2026-12-22T10:00:00Z")
        self.assertEqual(visti.voci_continua({"continua": [nuova]}), [nuova])

    def test_f25_01_quello_che_stai_riguardando_non_si_cancella(self):
        for n in (1, 2, 3):
            visti.segna("Serie fixture", 1, n, data="2026-12-20T09:00:00Z")
        visti.segna_film("Fixture", True, 2008, data="2026-12-20")
        libreria = self.root / "libreria"
        libreria.mkdir()
        file = {n: libreria / f"{n}.mkv" for n in (1, 2, 3, "film")}
        for f in file.values():
            f.write_bytes(b"x")
        self.enterContext(patch.object(pulizia_visti.media, "libreria", return_value=(
            {"Serie fixture": {1: {n: str(file[n]) for n in (1, 2, 3)}}}, [("Fixture", 2008, str(file["film"]))])))
        # Watched for real: here only the rules about watching again (the other ones are in prove_pulizia_regole).
        self.enterContext(patch.object(visioni, "guardato_davvero", return_value=True))

        def cancellabili():
            return {Path(v["percorso"]).name for v in pulizia_visti.da_cancellare_in_automatico(str(libreria), subito=True)}
        self.assertEqual(cancellabili(), {"1.mkv", "2.mkv", "3.mkv", "film.mkv"})
        episodio = {"tipo": "episodio", "titolo": "", "serie": "Serie fixture", "stagione": 1, "episodio": 1, "durata_s": 3000}
        film = {"tipo": "film", "titolo": "Fixture", "anno": 2008, "durata_s": 6000}
        riprese.registra([dict(episodio, posizione_s=900, quando=1000), dict(film, posizione_s=900, quando=1000)], "TV")
        self.assertEqual(visti.episodi_visti(visti.carica(), "Serie fixture"), {(1, 1), (1, 2), (1, 3)})
        self.assertEqual(cancellabili(), {"2.mkv", "3.mkv"})
        self.assertNotIn(str(file["film"]), {v["percorso"] for v in pulizia_visti.candidati(str(libreria))})
        riprese.registra([dict(episodio, posizione_s=2950, quando=2000)], "TV")
        self.assertEqual(cancellabili(), {"1.mkv", "2.mkv", "3.mkv"})   # finished again; the film is still open


if __name__ == "__main__":
    unittest.main()
