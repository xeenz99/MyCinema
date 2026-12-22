"""Regressione della selezione dell’episodio senza un server o libreria reali."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from core import streaming, visti
from core.ui_web import Dati


class ProveRipresaEpisodio(unittest.TestCase):
    @staticmethod
    def episodio(n, data, posizione):
        return {"Id": str(n), "Name": f"Episodio {n}", "Type": "Episode",
                "SeriesName": "Serie di prova", "ParentIndexNumber": 1, "IndexNumber": n,
                "RunTimeTicks": 1_800 * 10_000_000,
                "UserData": {"LastPlayedDate": data, "PlaybackPositionTicks": posizione * 10_000_000}}

    def test_scheda_e_voci_riprendono_la_visione_piu_recente_con_posizione_invariata(self):
        vecchio = self.episodio(32, "2026-12-17T17:00:00+02:00", 830)
        recente = self.episodio(33, "2026-12-17T15:40:00.1234567Z", 140)
        prossimo = self.episodio(34, None, 0)
        with (patch.object(streaming, "token_attivo", return_value="prova"),
              patch.object(streaming, "in_esecuzione", return_value=True),
              patch.object(streaming, "_id_utente", return_value="utente"),
              patch.object(streaming.profili, "id_attivo", return_value="principale"),
              patch.object(streaming, "_ripristina_progressi_rinomina", return_value=set()),
              patch.object(streaming, "_stati_visione", return_value=[]),
              patch.object(streaming, "_elementi", side_effect=[[vecchio, recente], [prossimo]]),
              patch.object(streaming, "_non_visti", return_value=[])):
            attivita = streaming.attivita_jellyfin()
        self.assertEqual([(v["episodio"], v["posizione_s"]) for v in attivita["continua"]],
                         [(33, 140), (32, 830)])
        self.assertEqual([v["episodio"] for v in attivita["prossimi"]], [34])
        dati = Dati(None)
        serie = {"nome": "Serie di prova", "locale": {1: {32: "ep32.mkv", 33: "ep33.mkv"}}}
        archivio = SimpleNamespace(attivita=attivita, analisi=[serie])
        with patch.object(dati, "arc", return_value=archivio):
            ripresa = dati._episodio_a_meta(serie)
        self.assertEqual(ripresa[:2], (1, 33))

    def test_prossimi_richiedono_una_visione_precedente_verificata(self):
        def episodio(serie, st, ep, posizione=0):
            return dict(tipo="episodio", serie=serie, stagione=st, episodio=ep, posizione_s=posizione)

        ripresa = episodio("Serie interrotta", 1, 1, 30)
        finale = episodio("Serie avviata", 2, 1)
        mai_iniziata = episodio("Serie nuova", 1, 1)
        reset = episodio("Serie con reset", 1, 2)
        d = {"serie": {
            "serieavviata": {"episodi": {"1x8": "jellyfin"}},
            "serieconreset": {"episodi": {"1x1": "jellyfin"}},
        }, "tolti": {"serieconreset": ["1x1"]}}
        attivita = {"continua": [ripresa], "prossimi": [mai_iniziata, finale, reset]}
        with patch("core.identificazioni.indice_gruppi_serie", return_value={}), \
                patch("core.identificazioni.storico_percorso", return_value=None):
            self.assertEqual(visti.voci_continua(attivita, d), [ripresa, finale])
        self.assertEqual(attivita["prossimi"], [mai_iniziata, finale, reset])
        self.assertEqual(d["tolti"], {"serieconreset": ["1x1"]})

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
        with patch.object(dati, "arc", return_value=archivio), \
                patch("core.visti.voci_continua", side_effect=lambda att: att["continua"] + att["prossimi"]):
            self.assertEqual(dati._episodio_a_meta(serie)[:2], (1, 5))
            archivio.attivita["continua"] = [residua]
            self.assertIsNone(dati._episodio_a_meta(serie))
            self.assertIs(dati._scelta_ripresa(serie)[0], prossimo)
            archivio.attivita["prossimi"] = []
            self.assertIs(dati._scelta_ripresa(serie)[0], residua)
        self.assertEqual(residua["posizione_s"], 1288)

    def test_scheda_e_home_ignorano_attivita_memorizzata_di_altro_profilo(self):
        serie = {"nome": "Serie di prova", "locale": {1: {1: "ep1"}}}
        voce = dict(tipo="episodio", serie=serie["nome"], stagione=1, episodio=1, percentuale=20)
        attivita = {"continua": [voce], "_contesto_profilo": ("A", 1)}
        archivio = SimpleNamespace(analisi=[serie], attivita=attivita)
        dati = Dati(None)
        with patch.object(dati, "arc", return_value=archivio), \
                patch("core.profili.contesto_attivo", return_value=("B", 2)):
            self.assertIsNone(dati._episodio_a_meta(serie))
            self.assertEqual(visti.voci_continua(attivita, {}), [])
        self.assertEqual(attivita["continua"], [voce])

    def test_data_assente_o_non_valida_non_toglie_la_ripresa(self):
        eventi = [self.episodio(8, "malformata", 10), self.episodio(9, None, 20)]
        ordinati = sorted(eventi, key=streaming._ultima_riproduzione, reverse=True)
        self.assertEqual(ordinati, eventi)


if __name__ == "__main__":
    unittest.main()
