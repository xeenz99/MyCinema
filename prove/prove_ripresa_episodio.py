"""Regressione della selezione dell’episodio senza un server o libreria reali."""

import datetime as dt
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from core import visti
from core.ui_web import Dati


class ProveRipresaEpisodio(unittest.TestCase):
    def test_dopo_un_episodio_finito_viene_il_prossimo(self):
        """The next one is the first unseen episode on the PC, for the series watched lately."""
        serie = {"nome": "Dark", "locale": {0: {1: "s0"}, 1: {1: "a", 2: "b", 4: "d"}, 2: {1: "e"}}}
        altra = {"nome": "Lost", "locale": {1: {1: "x", 2: "y"}}}
        def finito(nome, st, ep, data="2026-12-23"):
            return {"tipo": "episodio", "serie": nome, "stagione": st, "episodio": ep, "percorso": "", "data": data, "ultima_visione": data + "T20:00:00+00:00"}
        dati = Dati(None)
        class Oggi(dt.date):
            @classmethod
            def today(cls):
                return cls(2026, 12, 24)
        gia = {"Dark": {(1, 1), (1, 2)}, "Lost": {(1, 1)}}
        with patch("core.visti.carica", return_value={}), patch("core.visti.episodi_visti", side_effect=lambda d, n, a=(): gia[n]), \
                patch("core.ui_web.dt.date", Oggi), patch("core.identificazioni.storico_percorso", return_value=None):
            def dopo(*finiti):
                return [(v["serie"], v["stagione"], v["episodio"]) for v in dati._prossimi(list(finiti), [serie, altra], visti.carica())]
            self.assertEqual(dopo(finito("Dark", 1, 2)), [("Dark", 1, 4)])   # 3 is not on the PC
            self.assertEqual(dopo(finito("Lost", 1, 1), finito("Dark", 1, 2), finito("Dark", 1, 1)), [("Lost", 1, 2), ("Dark", 1, 4)])
            self.assertEqual(dopo(finito("Lost", 1, 1, "2026-01-01")), [])   # left there months ago
            gia["Dark"] |= {(1, 4)}
            self.assertEqual(dopo(finito("Dark", 1, 4)), [("Dark", 2, 1)])
            gia["Dark"] |= {(2, 1)}
            self.assertEqual(dopo(finito("Dark", 2, 1)), [])
            gia["Lost"] = set()
            self.assertEqual(dopo(finito("Lost", 1, 1)), [])   # marked as unseen afterwards

    def test_gli_episodi_mancanti_non_si_saltano(self):
        """Loki: 1-3 watched, 4-6 and S02E01 not on the PC. The next one is S01E04, not S02E02."""
        from core import media
        from core.player import GestorePlayer
        n = lambda *eps: [(e, "", None) for e in eps]   # noqa: E731
        loki = {"nome": "Loki", "locale": {1: {2: "b"}, 2: {2: "h", 3: "i"}}, "stagioni": {0: {"mancano": n(1)}, 1: {"visti": [1, 2, 3], "mancano": n(4, 5, 6), "arrivo": []}, 2: {"visti": [], "mancano": n(1), "arrivo": n(4)}}}
        self.assertEqual(media.saltati(loki, (1, 3), (2, 2)), [(1, 4), (1, 5), (1, 6), (2, 1)])
        self.assertEqual(media.saltati(loki, (2, 2), (2, 3)), [])
        self.assertEqual(media.saltati(loki, (2, 3)), [], "not out yet")
        self.assertEqual(media.saltati(dict(loki, riconciliazione_incerta=True), (1, 3)), [])
        p = GestorePlayer._next(SimpleNamespace(_trova_serie=lambda _: loki), "x", 1, 3)
        self.assertEqual((p["st"], p["ep"], p["saltati"]), (2, 2, 4))
        self.assertEqual(GestorePlayer._next(SimpleNamespace(_trova_serie=lambda _: loki), "x", 2, 2)["saltati"], 0)
        e = lambda k, hai, visto, arrivo=False: {"n": k, "hai": hai, "visto": visto, "arrivo": arrivo}   # noqa: E731
        stagioni = [{"n": 1, "episodi": [e(1, False, True), e(2, True, True), e(3, False, True), e(4, False, False), e(5, False, False), e(6, False, False)]}, {"n": 2, "episodi": [e(1, False, False), e(2, True, False), e(4, False, False, True)]}, {"n": 0, "episodi": [e(1, False, False)]}]
        self.assertEqual(Dati._manca_prima(stagioni, {"st": 2, "ep": 2}), {"st": 1, "ep": 4, "quanti": 4})
        self.assertIsNone(Dati._manca_prima(stagioni, {"st": 2, "ep": 2, "a_meta": True}), "left half way: that one is the next")
        mai = [{"n": s["n"], "episodi": [dict(x, visto=False) for x in s["episodi"]]} for s in stagioni]
        self.assertIsNone(Dati._manca_prima(mai, {"st": 2, "ep": 2}), "old seasons watched elsewhere are not a hole")
        finito = {"tipo": "episodio", "serie": "Loki", "stagione": 1, "episodio": 3, "percorso": "", "data": dt.date.today().isoformat(), "ultima_visione": ""}
        with patch("core.visti.episodi_visti", return_value={(1, 1), (1, 2), (1, 3)}), patch("core.identificazioni.storico_percorso", return_value=None):
            self.assertEqual(Dati(None)._prossimi([finito], [loki], {}), [])

    def test_resume_non_iniziato_non_crea_titolo_fantasma(self):
        fantasma = dict(tipo="episodio", serie="Dexter", stagione=1, episodio=1,
                        posizione_s=0, percentuale=0)
        concluso = dict(fantasma, percentuale=100, visto=True)
        reale = dict(tipo="episodio", serie="Death Note", stagione=1, episodio=1,
                     posizione_s=30, percentuale=2)
        self.assertEqual(visti.voci_continua({"continua": [fantasma, concluso, reale]}, {}), [reale])

    def test_ripresa_con_alias_ambiguo_non_si_trasferisce_a_un_altra_serie(self):
        originale = {"nome": "Opera originale", "alias": ["Titolo comune"], "locale": {1: {1: "a1.mkv"}}}
        remake = {"nome": "Opera nuova", "alias": ["Titolo comune"], "locale": {1: {1: "b1.mkv"}}}
        voce = {"tipo": "episodio", "serie": "Titolo comune", "stagione": 1, "episodio": 1,
                "percentuale": 38, "percorso": "b1.mkv"}
        archivio = SimpleNamespace(analisi=[originale, remake], attivita={"continua": [voce]})
        dati = Dati(None)
        dati._attivita = lambda: archivio.attivita
        with patch.object(dati, "arc", return_value=archivio), \
                patch("core.identificazioni.storico_percorso", return_value=None):
            self.assertIsNone(dati._episodio_a_meta(originale))
            self.assertEqual(dati._episodio_a_meta(remake), (1, 1, 38, None))
            voce.pop("percorso")
            self.assertIsNone(dati._episodio_a_meta(remake))

    def test_copia_condivisa_non_risolve_l_omonimia(self):
        analisi = [{"nome": nome, "alias": ["Comune"], "locale": {1: {2: "comune.mkv"}}}
                   for nome in ("Opera A", "Opera B")]
        voce = {"tipo": "episodio", "serie": "Comune", "stagione": 1, "episodio": 2, "percorso": "comune.mkv"}
        with patch("core.identificazioni.storico_percorso", return_value=None):
            self.assertIsNone(Dati._serie_della_ripresa(Dati._indice_serie_per_ripresa(analisi), voce))

    def test_salta_la_ripresa_piu_recente_quando_l_episodio_non_e_sul_pc(self):
        serie = {"nome": "Serie di prova", "locale": {1: {3: "ep3.mkv"}}}
        voci = [dict(tipo="episodio", stagione=1, serie=serie["nome"], episodio=n, percentuale=p)
                for n, p in ((8, 24), (3, 60))]
        dati = Dati(None)
        dati._attivita = lambda: archivio.attivita
        archivio = SimpleNamespace(attivita={"continua": voci}, analisi=[serie])
        with patch.object(dati, "arc", return_value=archivio):
            self.assertEqual(dati._episodio_a_meta(serie), (1, 3, 60, None))


    def test_cambio_episodio_conserva_la_barra_di_ogni_parziale(self):
        """24.03: switching in either direction keeps both bars and a single resume target."""
        serie = {"nome": "Serie di prova", "info": {}, "locale": {1: {n: f"ep{n}.mkv" for n in range(1, 6)}}}
        def voce(ep, pct, **altro):
            return dict(dict(tipo="episodio", serie=serie["nome"], stagione=1, episodio=ep, percentuale=pct,
                             posizione_s=60, minuti_restanti=9), **altro)
        primo, secondo = voce(1, 40), voce(2, 15)
        estranee = [voce(3, 70, serie="Altra serie"), voce(4, 80, visto=True), voce(5, 0)]
        dati = Dati(None)
        dati._attivita = lambda: archivio.attivita
        for ordine, bersaglio in (([secondo, primo], 2), ([primo, secondo], 1)):
            archivio = SimpleNamespace(analisi=[serie], film=[], attivita={
                "continua": ordine + estranee, "prossimi": [voce(3, 55)]})
            with patch.object(dati, "arc", return_value=archivio), \
                    patch.object(dati, "_trova_serie", return_value=serie), \
                    patch.object(dati, "_serie_breve", return_value={}), \
                    patch.object(dati, "_calcola_aggiunto_serie", return_value=None), \
                    patch("core.media.scheda_serie", return_value={}), \
                    patch("core.media._carica_cache", return_value={}), \
                    patch("core.media._data", return_value=None), \
                    patch("core.visti.carica", return_value={}), \
                    patch("core.visti.episodi_visti", return_value=set()), \
                    patch("core.visti.voci_continua", side_effect=lambda att: att["continua"] + att["prossimi"]):
                scheda = dati.serie("serie")
            self.assertEqual({e["n"]: (e["pct"], e["resto"]) for e in scheda["stagioni"][0]["episodi"] if "pct" in e},
                             {1: (40, 9), 2: (15, 9)})
            self.assertEqual((scheda["prossimo_da_vedere"]["ep"], scheda["prossimo_da_vedere"]["a_meta"]),
                             (bersaglio, True))

    def test_menu_episodio_successivo_solo_se_presente_e_consecutivo(self):
        serie = {"nome": "Serie", "locale": {1: {1: "a", 2: "b", 4: "d", 5: "e"}, 2: {1: "f"}, 3: {2: "g"}},
                 "stagioni": {1: {"totale": 5}, 2: {"totale": 3}}}
        with patch("core.media.coordinata_visuale", side_effect=lambda s, st, ep: (st, ep)):
            for (st, ep), atteso in {(1, 1): (1, 2), (1, 2): None, (1, 5): (2, 1), (1, 4): (1, 5),
                                     (2, 1): None, (3, 2): None}.items():
                trovato = Dati._episodio_successivo(serie, st, ep)
                self.assertEqual(trovato and (trovato["st"], trovato["ep"]), atteso, (st, ep))

    def test_titoli_del_momento_distinguono_posseduti_e_online(self):
        def tendenza(n, tipo="serie", **altro):
            return dict({"id": n, "tipo": tipo, "nome": f"T{n}", "immagine": "p", "sfondo": "s"}, **altro)
        dati = Dati(None)
        dati.tendenze = [tendenza(1), tendenza(1, "film"), tendenza(9, sfondo=None), tendenza(2), tendenza(3), tendenza(4)]
        serie = [{"id": "ripresa", "tmdb": 1, "da_vedere": {"st": 1, "ep": 1}},
                 {"id": "nuova", "tmdb": 2, "da_vedere": {"st": 1, "ep": 1}}]
        with patch("core.da_vedere.contiene", return_value=False):
            voci = dati._titoli_del_momento(serie, [], [{"serie": "ripresa", "st": 2, "ep": 6}])
        self.assertEqual([v["id"] for v in voci], ["ripresa", "online-film-1", "nuova", "online-serie-3"])
        self.assertEqual(voci[0]["azione"], {"st": 2, "ep": 6})
        self.assertEqual(voci[2]["azione"], {"st": 1, "ep": 1, "nuovo": True})
        self.assertTrue(voci[1]["online"] and not voci[1]["azione"] and "online" not in voci[0])
        with patch("core.da_vedere.contiene", return_value=False):
            for punto, atteso in ((0, {"st": 2, "ep": 6, "nuovo": True}), (240, {"st": 2, "ep": 6})):
                voci = dati._titoli_del_momento(serie, [], [{"serie": "ripresa", "st": 2, "ep": 6, "punto_s": punto}])
                self.assertEqual(voci[0]["azione"], atteso)

    def test_righe_popolari_separano_online_e_libreria(self):
        from core.ui_web_pagine import Pagine
        dati = Dati(None)
        dati.tendenze = [{"id": 7, "tipo": "serie", "nome": "Mia"}, {"id": 8, "tipo": "film", "nome": "Online"}]
        analisi = [{"nome": n, "locale": {}, "info": {"id": i, "voto": voto}}
                   for n, i, voto in (("Alta", 1, 9), ("Bassa", 2, 3), ("Media", 3, 6), ("Mia", 7, 1))]
        pagine = Pagine(None, dati)
        with patch.object(dati, "arc", return_value=SimpleNamespace(analisi=analisi, film=[])), \
                patch.object(dati, "_serie_breve", side_effect=lambda s: {"id": s["nome"]}), \
                patch.object(pagine, "_aggiorna_tendenze", return_value=False), \
                patch.object(pagine, "_miei", return_value=lambda tipo, i, nome: "#" if i == 7 else None), \
                patch.object(pagine, "p_consigliati", return_value={"consigli": {
                    "serie": [{"titolo": "s1"}, {"titolo": "s2"}], "film": [{"titolo": "f1"}]}}), \
                patch("core.da_vedere.contiene", return_value=False), patch("core.visti.carica", return_value={}):
            r = pagine.p_home_scopri({})
        self.assertEqual([v["titolo"] for v in r["online"]], ["Online"])
        self.assertEqual([v["id"] for v in r["libreria"]], ["Mia", "Alta", "Media", "Bassa"])
        self.assertEqual([(v["titolo"], v["gruppo"]) for v in r["consigliati"]],
                         [("s1", "serie"), ("f1", "film"), ("s2", "serie")])
        self.assertFalse(r["attesa"])

    def test_non_cancellare_solo_dal_pc_e_reversibile(self):
        from core import pulizia_visti
        from core.ui_web_pagine import Pagine
        dati = Dati(None)
        pagine = Pagine(None, dati)
        memoria = {"tieni": ["altro.mkv"]}
        self.assertNotIn("titolo_proteggi", Pagine.DAL_TELEFONO)
        with patch.object(pulizia_visti, "stato", side_effect=lambda *a, **k: dict(memoria, tieni=list(memoria["tieni"]))), \
                patch.object(pulizia_visti, "salva", side_effect=memoria.update), \
                patch.object(dati, "percorso", side_effect=lambda c: "film.mkv" if c.get("film") == "f" else None), \
                patch.object(dati, "copie_film", return_value=[("F", 2020, "film.mkv")]):
            for rifiutata in ({"film": "f", "valore": True, "_remoto": True}, {"film": "f", "valore": 1},
                              {"film": "f"}, {"film": "sconosciuto", "valore": True}):
                self.assertFalse(pagine.fai(dict(rifiutata, azione="titolo_proteggi"))["ok"], rifiutata)
            self.assertEqual(memoria["tieni"], ["altro.mkv"])
            self.assertTrue(pagine.fai({"azione": "titolo_proteggi", "film": "f", "valore": True})["ok"])
            self.assertIn(pulizia_visti._norma("film.mkv"), pulizia_visti.tenuti())
            self.assertTrue(pagine.fai({"azione": "titolo_proteggi", "film": "f", "valore": False})["ok"])
            self.assertEqual(memoria["tieni"], ["altro.mkv"])

    def test_ripresa_vista_residua_non_prevale_su_visione_o_prossimo(self):
        serie = {"nome": "Serie di prova", "locale": {1: {1: "ep1", 5: "ep5", 7: "ep7"}}}
        def voce(ep, visto, posizione):
            return dict(tipo="episodio", serie=serie["nome"], stagione=1, episodio=ep,
                        visto=visto, posizione_s=posizione, percentuale=20)
        residua = voce(1, True, 1288)
        attiva = voce(5, False, 120)
        prossimo = voce(7, False, 0)
        archivio = SimpleNamespace(analisi=[serie], attivita={"continua": [residua, attiva], "prossimi": [prossimo]})
        dati = Dati(None)
        dati._attivita = lambda: archivio.attivita
        with patch.object(dati, "arc", return_value=archivio), \
                patch("core.visti.voci_continua", side_effect=lambda att: att["continua"] + att["prossimi"]):
            self.assertEqual(dati._episodio_a_meta(serie)[:2], (1, 5))
            archivio.attivita["continua"] = [residua]
            self.assertIsNone(dati._episodio_a_meta(serie))
            self.assertIs(dati._scelta_ripresa(serie)[0], prossimo)
            archivio.attivita["prossimi"] = []
            self.assertIs(dati._scelta_ripresa(serie)[0], residua)
        self.assertEqual(residua["posizione_s"], 1288)



if __name__ == "__main__":
    unittest.main()
