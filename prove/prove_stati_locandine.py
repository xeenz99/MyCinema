"""Disponibilità e visione si verificano separatamente, senza una libreria reale."""

import datetime
import unittest
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from core import archivio, catalogo

from core import media
from core.ui_web import Dati


class ProveLocandine(unittest.TestCase):
    def test_cache_sfondo_hd_conserva_risoluzione_dopo_compattazione(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as cartella, patch.object(media.android, "cartella_dati", return_value=cartella):
            cache = Path(cartella) / "locandine"
            cache.mkdir()
            hd = cache / "https_image_tmdb_org_t_p_original_abc_jpg.jpg"
            normale = cache / "https_image_tmdb_org_t_p_w1280_abc_jpg.jpg"
            for p in (hd, normale):
                # Large deterministic lossless fixture; no real media or network.
                Image.new("RGB", (3000, 1688), (20, 40, 60)).save(p, format="BMP")
            media.compatta_locandine()
            with Image.open(hd) as im:
                self.assertEqual(im.width, 2560)
            with Image.open(normale) as im:
                self.assertEqual(im.width, 1280)
            media.compatta_locandine()
            with Image.open(hd) as im:
                self.assertEqual(im.width, 2560)

    def test_stagione_online_solo_lettura_con_visti_futuri_e_ripiego_inglese(self):
        from core import tmdb, visti
        from core.ui_web_pagine import Pagine
        domani = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
        scheda = {"id": 7, "name": "Serie online", "original_name": "Online", "first_air_date": "2020-01-01", "status": "Returning Series",
                  "last_episode_to_air": {"air_date": "2020-01-02", "season_number": 2, "episode_number": 2},
                  "seasons": [{"season_number": n, "episode_count": 3, "air_date": "2020-01-01"} for n in (1, 2)]}

        def chiama(percorso, language=None, **_):
            richieste.append((percorso, language))
            if percorso == "/tv/7":
                return scheda
            n = int(percorso.rsplit("/", 1)[1])
            return {"id": 70 + n, "season_number": risposta or n, "episodes": [
                {"id": 100 + e, "episode_number": e, "season_number": risposta or n, "name": f"Titolo {e}",
                 "air_date": domani if e == 3 else "2020-01-02", "overview": "Plot" if language else "",
                 "still_path": "/a.jpg" if language else None} for e in (3, 1, 2)]}

        for risposta in (None, 9):
            richieste = []
            dati = Dati(None)
            pagine = Pagine.__new__(Pagine)
            pagine.dati, pagine._miei = dati, lambda: lambda *a: None
            dv = {"serie": {catalogo.chiave("Serie online"): {"episodi": {"2x1": "ora"}}}, "film": {}}
            with patch.object(tmdb, "attivo", return_value=True), patch.object(tmdb, "chiama", side_effect=chiama), \
                    patch.object(tmdb, "lingua_tmdb", return_value="it-IT"), patch.object(visti, "carica", return_value=dv), \
                    patch("core.da_vedere.contiene", return_value=False):
                r = pagine.p_titolo_stagione({"id": ["serie-7"], "st": ["2"]})
                if risposta:   # another season's answer is never shown as the requested one
                    self.assertIn("errore", r)
                    continue
                self.assertEqual(pagine.p_titolo({"id": ["serie-7"]})["produzione"], "attesa")   # last aired in 2020
                self.assertEqual([(e["n"], e["visto"], e["arrivo"], e["hai"], e["trama"]) for e in r["episodi"]],
                                 [(1, True, False, False, "Plot"), (2, False, False, False, "Plot"), (3, False, True, False, "Plot")])
                self.assertTrue(r["episodi"][0]["immagine"].startswith("/img?u="))
                prima = len(richieste)
                pagine.p_titolo_stagione({"id": ["serie-7"], "st": ["2"]})
                self.assertEqual(len(richieste), prima)   # cached
                for rif, st in (("serie-7", "8"), ("serie-7", "x"), ("film-7", "1"), ("serie-7", "../1")):
                    self.assertIn("errore", pagine.p_titolo_stagione({"id": [rif], "st": [st]}))
                self.assertEqual(len(richieste), prima)   # invalid input never reaches the provider

    def test_copertina_del_player_facoltativa(self):
        dati = Dati(None)
        serie = {"nome": "Serie", "info": {"immagine": "https://image.tmdb.org/t/p/w342/s.jpg"}}
        arc = SimpleNamespace(analisi=[serie], film=[("Film", 2020, "/f.mkv")])
        with patch.object(dati, "arc", return_value=arc, create=True), \
                patch.object(media.analizza_libreria, "film_info", {"/f.mkv": {"immagine": "https://image.tmdb.org/t/p/w342/f.jpg"}}, create=True):
            self.assertIn("s.jpg", dati.copertina("episodio", dati._id_serie(serie)))
            self.assertIn("f.jpg", dati.copertina("film", dati._id_film("Film", 2020)))
            self.assertIsNone(dati.copertina("film", "assente"))
            self.assertIsNone(dati.copertina("episodio", "assente"))
        with patch.object(dati, "arc", side_effect=RuntimeError("libreria in aggiornamento"), create=True), self.assertLogs(level="ERROR"):
            self.assertIsNone(dati.copertina("film", "x"))   # playback must start anyway

    def test_dexter_84_assenti_e_12_disponibili_non_visti(self):
        locali = {1: {n: "campione" for n in range(1, 13)}}
        episodi = [{"season": st, "number": ep, "airdate": "2012-01-01"}
                   for st in range(1, 9) for ep in range(1, 13)]
        episodi += [episodi[-1], {"season": 9, "number": 1, "airdate": "2030-01-01"}]
        conf = media.confronta(locali, {"_embedded": {"episodes": episodi}}, datetime.date(2026, 1, 1))
        serie = {"nome": "Dexter", "locale": locali, "stagioni": conf}
        breve = Dati(None)._serie_breve(serie)
        self.assertEqual((breve["totale"], breve["mancanti"], breve["disponibili_da_vedere"]), (96, 84, 12))
        self.assertEqual(breve["da_vedere"], {"st": 1, "ep": 1})
        conf[1]["visti"] = [1, 1]
        conf[2]["visti"] = [3]
        breve = Dati(None)._serie_breve(serie)
        self.assertEqual((breve["visti"], breve["mancanti"], breve["disponibili_da_vedere"]), (2, 83, 11))

    def test_non_conta_speciali_futuri_doppioni_o_gia_visti(self):
        s = {"nome": "Serie", "locale": {0: {1: "extra"}, 1: {1: "primo"}},
             "stagioni": {0: {"mancano": [(2,)]},
                          1: {"mancano": [(1,), (2,), (2,), (3,), (4,)], "visti": [3], "arrivo": [(4,)]}}}
        breve = Dati(None)._serie_breve(s)
        self.assertEqual(breve["mancanti"], 1)
        self.assertEqual(breve["disponibili_da_vedere"], 1)


    def test_sakamoto_ventidue_pubblicati_uno_annunciato(self):
        from core import tmdb
        oggi = datetime.date(2026, 12, 18)
        scheda = {"number_of_episodes": 23, "last_episode_to_air":
                  {"air_date": "2026-12-17", "season_number": 1, "episode_number": 22},
                  "seasons": [{"season_number": 1, "episode_count": 23}]}
        self.assertEqual(tmdb.episodi_pubblicati_per_stagione(scheda, oggi), {1: 22})
        scheda.pop("last_episode_to_air")
        self.assertIsNone(tmdb.episodi_pubblicati_per_stagione(scheda, oggi))

    def test_stato_personale_separato_dalla_produzione(self):
        from core.ui_web_pagine import Pagine
        dati = Dati(None)
        pag = SimpleNamespace(dati=dati)
        serie = {"nome": "Sakamoto Days", "trovata": True, "info": {"stato": "In corso"},
                 "locale": {1: {}}, "stagioni": {1: {"totale": 22, "visti": list(range(1, 23)),
                 "arrivo": [(23, "Annunciato", None)], "mancano": []}}}
        voce = Pagine._serie_mini(pag, serie)
        self.assertEqual((voce["visione"], voce["visti"], voce["totale"]), ("in_pari", 22, 22))
        serie["info"]["stato"] = "Conclusa"
        serie["stagioni"][1]["visti"].pop()
        self.assertEqual(Pagine._serie_mini(pag, serie)["visione"], "in_visione")
        serie["stagioni"][1]["visti"].append(22)
        self.assertEqual(Pagine._serie_mini(pag, serie)["visione"], "completata")
        serie["stagioni"][1]["visti"].clear()
        self.assertEqual(Pagine._serie_mini(pag, serie)["visione"], "non_iniziata")

    def test_serie_cancellata_vista_tutta_e_completata(self):
        from core.ui_web_pagine import Pagine
        serie = {"nome": "Chiusa", "trovata": True, "info": {"stato": "Cancellata"}, "locale": {1: {}},
                 "stagioni": {1: {"totale": 2, "visti": [1, 2], "arrivo": [], "mancano": []}}}
        voce = Pagine._serie_mini(SimpleNamespace(dati=Dati(None)), serie)
        self.assertEqual((voce["produzione"], voce["visione"]), ("cancellata", "completata"))
        serie["info"]["stato"] = "In corso"
        self.assertEqual(Pagine._serie_mini(SimpleNamespace(dati=Dati(None)), serie)["visione"], "in_pari")
        serie["info"] = {}
        voce = Pagine._serie_mini(SimpleNamespace(dati=Dati(None)), serie)
        self.assertEqual((voce["produzione"], voce["prossima"]), ("", None))   # unknown is never guessed

    def test_f25_05_stato_produttivo_da_date_reali(self):
        oggi = datetime.date(2026, 12, 22)
        fra = lambda n: oggi + datetime.timedelta(days=n)
        casi = [("In corso", fra(5), fra(-2), "in_corso"), ("In corso", None, fra(-21), "in_corso"),
                ("In corso", None, fra(-22), "attesa"), ("In corso", None, None, "in_corso"),
                ("In corso", oggi, fra(-400), "attesa"),            # not future: an old "next" date proves nothing
                ("In attesa di rinnovo", None, fra(-3), "attesa"), ("In attesa di rinnovo", fra(9), None, "in_corso"),
                ("Annunciata", None, None, "preparazione"), ("In produzione", fra(30), None, "in_corso"),
                ("Conclusa", fra(3), None, "conclusa"), ("Cancellata", None, fra(-1), "cancellata"),
                ("Stato mai visto", None, fra(-1), ""), (None, None, None, "")]
        for stato, prossima, ultima, atteso in casi:
            with self.subTest(stato=stato, prossima=prossima, ultima=ultima):
                self.assertEqual(media.codice_produzione(stato, prossima, ultima, oggi), atteso)

        def serie(date, prossimo=None):
            scheda = {"_embedded": {"episodes": [{"season": 1, "number": n, "airdate": d and d.isoformat()} for n, d in enumerate(date, 1)]
                      + [{"season": 0, "number": 1, "airdate": fra(4).isoformat()}]}}   # a special is not a new season
            return {"nome": "S", "info": {"stato": "In corso", "prossimo": prossimo}, "_scheda": scheda,
                    "stagioni": media.confronta({1: {1: "a"}}, scheda, oggi)}
        self.assertEqual(media.produzione_serie(serie([fra(-300), None]), oggi), ("attesa", None))
        self.assertEqual(media.produzione_serie(serie([fra(-300), fra(8)]), oggi), ("in_corso", fra(8)))
        self.assertEqual(media.produzione_serie(serie([fra(-300), fra(40)]), oggi), ("in_corso", fra(40)))   # postponed
        self.assertEqual(media.produzione_serie(serie([fra(-300)], (2, 1, "", fra(-1))), oggi), ("in_corso", None))
        self.assertEqual(media.produzione_serie({"nome": "S"}, oggi), ("", None))

    def test_annunciati_senza_data_in_fondo_senza_errori(self):
        oggi = datetime.date(2026, 12, 22)
        serie = [{"nome": n, "stagioni": {1: {"hai": [], "mancano": [], "arrivo": [(2, None, None), (1, "x", oggi + datetime.timedelta(days=g))]}}}
                 for n, g in (("B", 3), ("A", 9))]
        self.assertEqual([(x[1], x[3]) for x in media.uscite(serie, 30, oggi)[1]], [("B", 1), ("A", 1), ("A", 2), ("B", 2)])

    def test_sakamoto_days_storico_dopo_la_rimozione(self):
        chiave = catalogo.chiave("Sakamoto Days")
        scheda = {"nome": "Sakamoto Days", "tipo": "anime", "totale": 22}
        storico = {"serie": {chiave: {"nome": "Sakamoto Days", "episodi": {f"1x{i}": "m" for i in range(1, 10)}}}}
        with tempfile.TemporaryDirectory() as cartella, patch.object(
                archivio, "_file", return_value=str(Path(cartella) / "titoli.json")):
            archivio.ricorda({chiave: scheda}, {})
            archivio.ricorda({chiave: dict(scheda, totale=9)}, {})
            archivio_vuoto = SimpleNamespace(analisi=[], film=[])
            dati = Dati(None)
            ex = dati._non_piu_sul_pc(archivio_vuoto, [], {}, storico)["anime"][0]
            self.assertEqual((ex["visti"], ex["totale"], ex["episodi"], ex["mancanti"]), (9, 22, 0, 0))
            self.assertTrue(ex["ex"])
            self.assertEqual(len(storico["serie"][chiave]["episodi"]), 9)
            storico["serie"][chiave]["episodi"].update({f"1x{i}": "m" for i in range(10, 23)})
            ex = dati._non_piu_sul_pc(archivio_vuoto, [], {}, storico)["anime"][0]
            self.assertEqual(ex["visti"], ex["totale"])

    def test_stagione_rimossa_e_titolo_alternativo_conservano_lo_storico(self):
        serie = {"nome": "Sakamoto", "info": {"nome": "Sakamoto Days"}, "anime": True,
                 "locale": {2: {1: "campione"}}, "stagioni": {2: {"mancano": [], "hai": [1]}}}
        storico = {"serie": {catalogo.chiave("Sakamoto"): {"episodi": {"1x1": "m"}},
                             catalogo.chiave("Sakamoto Days"): {"episodi": {"1x1": "m", "1x2": "m"}}}}
        media.applica_visti([serie], storico)
        breve = Dati(None)._serie_breve(serie)
        self.assertEqual((breve["visti"], breve["totale"], breve["disponibili_da_vedere"]), (2, 3, 1))

    def test_scheda_serie_completata_consultabile_dopo_rimozione_ultimo_file(self):
        from core import identificazioni, tmdb, visti
        nome = "Serie anime di prova"
        chiave = catalogo.chiave(nome)
        storico = {"serie": {chiave: {"nome": nome, "episodi": {f"1x{i}": "m" for i in range(1, 23)}}}}
        archivio_titolo = {"serie": {chiave: {"titolo": nome, "tmdb": 42, "tipo": "anime", "totale": 22}}, "film": {}}
        online = {"id": 42, "name": nome, "stato_it": "In corso", "anime": True, "_embedded": {
            "episodes": [{"season": 1, "number": n, "airdate": "2026-01-01", "name": f"Episodio {n}",
                          "overview": "Descrizione di prova", "still": "https://image.tmdb.org/t/p/w500/prova.jpg"}
                         for n in range(1, 23)] + [{"season": 1, "number": 23, "airdate": "2999-01-01"}]}}
        app = SimpleNamespace(archivio_media=SimpleNamespace(analisi=[], film=[]))
        with (patch.object(archivio, "carica", return_value=archivio_titolo),
              patch.object(identificazioni, "gruppi_serie", return_value={}),
              patch.object(identificazioni, "indice_gruppi_serie", return_value={}),
              patch.object(visti, "carica", return_value=storico),
              patch.object(tmdb, "scheda_serie", return_value=online) as lookup):
            dati = Dati(app)
            risultato = dati.serie(chiave)
            self.assertTrue(risultato["ex"])
            self.assertEqual(risultato["id"], chiave)
            self.assertEqual((risultato["visti"], risultato["totale"]), (22, 22))
            st = risultato["stagioni"][0]
            self.assertEqual((st["visti"], st["totale"], st["hai"]), (22, 22, 0))
            self.assertEqual(len(st["episodi"]), 23)
            self.assertTrue(st["episodi"][-1]["arrivo"])
            self.assertTrue(all(e["visto"] and e["immagine"] and e["trama"] for e in st["episodi"][:-1]))
            self.assertIsNone(risultato["prossimo_da_vedere"])
            self.assertIsNone(dati.percorso({"serie": chiave, "st": 1, "ep": 1}))
            lookup.assert_called_once_with(nome, id_tmdb=42, completa_episodi=True)

            lookup.return_value = None
            offline = Dati(app).serie(chiave)
            self.assertEqual([e["n"] for e in offline["stagioni"][0]["episodi"]], list(range(1, 23)))
            self.assertTrue(all(e["visto"] and not e["hai"] for e in offline["stagioni"][0]["episodi"]))
            self.assertEqual(len(storico["serie"][chiave]["episodi"]), 22)

    def test_episodio_assente_conserva_trama_e_fotogramma_tvmaze(self):
        from core import identificazioni, visti
        nome = "Serie di prova"
        chiave = catalogo.chiave(nome)
        online = {"name": nome, "_embedded": {"episodes": [
            {"season": 1, "number": 1, "airdate": "2026-01-01", "name": "Primo",
             "summary": "<p>Trama di prova.</p>", "image": {"original": "https://static.tvmaze.com/prova.jpg"}},
            {"season": 1, "number": 2, "airdate": "2026-01-01", "name": "Secondo"}]}}
        serie = media.descrivi_serie(nome, {1: {2: "campione"}}, online)
        storico = {"serie": {chiave: {"nome": nome, "episodi": {"1x1": "m", "2x3": "m"}}}}
        app = SimpleNamespace(archivio_media=SimpleNamespace(analisi=[serie], film=[], attivita=None))
        with (patch.object(identificazioni, "indice_gruppi_serie", return_value={}),
              patch.object(visti, "carica", return_value=storico),
              patch.object(visti, "voci_continua", return_value=[]),
              patch.object(media, "scheda_serie") as lookup):
            media.applica_visti([serie], storico)
            risultato = Dati(app).serie(chiave)
            lookup.assert_not_called()
        ep = risultato["stagioni"][0]["episodi"][0]
        self.assertEqual((ep["visto"], ep["hai"], ep["trama"]), (True, False, "Trama di prova."))
        self.assertIn("static.tvmaze.com", ep["immagine"])
        self.assertEqual([(st["n"], [e["n"] for e in st["episodi"]]) for st in risultato["stagioni"]],
                         [(1, [1, 2]), (2, [3])])
        self.assertEqual(risultato["prossimo_da_vedere"]["ep"], 2)

    def test_tmdb_completa_solo_i_metadati_episodio_mancanti(self):
        from core import tmdb
        serie = {"id": 42, "seasons": [{"season_number": 1}]}
        stagione = {"episodes": [
            {"id": 11, "episode_number": 1, "air_date": "2026-01-01", "overview": "", "still_path": None},
            {"id": 12, "episode_number": 2, "air_date": "2026-01-01", "overview": "Italiano", "still_path": "/it.jpg"},
            {"id": 13, "episode_number": 3, "air_date": "2026-01-01"}]}
        inglese = {"episodes": [
            {"id": 11, "episode_number": 1, "overview": "Fallback", "still_path": "/en.jpg"},
            {"id": 12, "episode_number": 2, "overview": "Non sostituire", "still_path": "/alt.jpg"},
            {"id": 99, "episode_number": 3, "overview": "Altro episodio", "still_path": "/alt.jpg"}]}
        with (patch.object(tmdb, "lingua_tmdb", return_value="it-IT"),
              patch.object(tmdb, "chiama", side_effect=[serie, stagione, inglese]) as richiesta):
            scheda = tmdb.scheda_serie("Serie", id_tmdb=42, completa_episodi=True)
            richiesta.assert_called_with("/tv/42/season/1", language="en-US")
        e1, e2, e3 = scheda["_embedded"]["episodes"]
        self.assertEqual((e1["overview"], e1["still"]), ("Fallback", tmdb.SFONDO + "/en.jpg"))
        self.assertEqual((e2["overview"], e2["still"]), ("Italiano", tmdb.SFONDO + "/it.jpg"))
        self.assertEqual((e3["overview"], e3["still"]), ("", None))
        self.assertEqual(stagione["episodes"][0]["overview"], "")

    def test_storico_senza_totale_non_implica_completamento(self):
        senza_file = SimpleNamespace(analisi=[], film=[])
        storico = {"serie": {"titolo": {"nome": "Titolo", "episodi": {"1x1": "m"}}}}
        with patch.object(archivio, "carica", return_value={"serie": {"titolo": {"tipo": "serie"}}, "film": {}}):
            ex = Dati(None)._non_piu_sul_pc(senza_file, [], {}, storico)["serie"][0]
        self.assertEqual((ex["visti"], ex["totale"]), (1, 0))


if __name__ == "__main__":
    unittest.main()
