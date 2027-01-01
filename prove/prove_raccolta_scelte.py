"""«Che cos'è?», cosa sta arrivando e i file lasciati stare: file veri in cartelle temporanee, TMDB finto."""
import os
import sys
import tempfile
import time
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import android, catalogo, identificazioni, media, raccolta, raccolta_scelte, tmdb  # noqa: E402
from core.ui_web_pagine import Pagine  # noqa: E402


def scheda(nome, anno, stagioni):
    return {"name": nome, "premiered": f"{anno}-01-01", "stato_it": "", "anime": nome == "Frieren",
            "_embedded": {"episodes": [{"season": s, "number": e, "name": f"Titolo {e}"} for s, n in stagioni.items() for e in range(1, n + 1)]}}


class Scelte(unittest.TestCase):
    def setUp(self):
        self.pile = ExitStack()
        self.addCleanup(self.pile.close)
        base = self.pile.enter_context(tempfile.TemporaryDirectory())
        self.sorg, self.lib, dati = (os.path.join(base, n) for n in ("scaricati", "libreria", "dati"))
        for c in (self.sorg, self.lib, dati):
            os.makedirs(c)
        for p in (patch.object(android, "cartella_dati", return_value=dati), patch.dict(os.environ, LOCALAPPDATA=dati),
                  patch.object(raccolta, "_file_stato", return_value=os.path.join(dati, "raccolta.json")),
                  patch.object(raccolta, "cartelle", return_value=[{"percorso": self.sorg, "modo": "sposta"}]),
                  patch.object(raccolta, "_destinazione_attuale", return_value=self.lib), patch.object(raccolta, "destinazione", return_value=self.lib),
                  patch.object(raccolta, "MIN_SCONOSCIUTI", 5), patch.object(raccolta, "_ritmo", return_value=None),
                  patch.object(raccolta, "controlla_contenuto", return_value=""), patch.object(raccolta.analisi_video, "descrivi", return_value={}),
                  patch.object(raccolta.qualita, "altre_copie", return_value=[]), patch.object(raccolta.qualita, "riproducibile", return_value=""),
                  patch.object(tmdb, "attivo", return_value=True), patch.object(tmdb, "salva_cache"), patch.object(tmdb, "prepara_film"),
                  patch.object(tmdb, "film_per_rinomina", return_value=None), patch.object(tmdb, "film_vicini", return_value=(None, ())),
                  patch.object(tmdb, "motivo_film_incerto", return_value="non trovato"),
                  patch.object(tmdb, "film_per_id", side_effect=lambda i: {"id": i, "titolo": "Un film: vero", "anno": "1999", "originale": "A Film"}),
                  patch.object(tmdb, "scheda_serie", side_effect=lambda nome, id_tmdb=None, **k: scheda("Frieren", 2023, {1: 28}) if id_tmdb == 77 else scheda("Daredevil", 2015, {1: 13}) if id_tmdb == 88 else None),
                  patch.object(media, "italiano", return_value=True)):
            self.pile.enter_context(p)
        self.app = SimpleNamespace(guardando=False)

    def file(self, rel, testo="contenuto del video", vecchio=True):
        p = os.path.join(self.sorg, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        Path(p).write_text(testo, encoding="utf-8")
        if vecchio:
            os.utime(p, (time.time() - 3600,) * 2)
        return p

    def giro(self):
        raccolta.raccogli(self.lib, lambda _: None, app=self.app)
        return {v["rel"]: v for v in raccolta.stato()["da_controllare"].values()}

    def arrivati(self):
        return sorted(os.path.relpath(os.path.join(r, n), self.lib).replace(os.sep, "/") for r, _, nn in os.walk(self.lib) for n in nn)

    def porta(self, voci, tipo, ident, **k):
        for v, sub in raccolta_scelte.scegli(voci, tipo, ident, self.lib, app=self.app, **k):
            self.assertTrue(raccolta.confermabile(v, self.lib))
            self.assertTrue(raccolta.conferma(v, app=self.app, seguito=sub, log=lambda _: None))

    def test_film_non_riconosciuto_con_i_suoi_sottotitoli_e_annulla(self):
        origine = self.file("cartella strana/abcd.1080p.mkv")
        self.file("cartella strana/abcd.1080p.ita.srt", "sottotitoli")
        self.file("cartella strana/abcdef.srt", "di un altro")
        v = self.giro()["cartella strana/abcd.1080p.mkv"]
        self.assertFalse(v["nuovo"])
        self.porta([(v, None, None)], "film", 5)
        self.assertEqual(self.arrivati(), ["Film/Un film vero (1999).ita.srt", "Film/Un film vero (1999).mkv"])
        self.assertEqual(identificazioni.leggi("film", os.path.join(self.lib, "Film", "Un film vero (1999).mkv"))["id"], 5)
        self.assertEqual(raccolta.stato()["da_controllare"], {})
        video = next(o for o in raccolta.stato()["storico"] if o["nuovo"].endswith(".mkv"))
        raccolta.annulla(video, app=self.app)
        self.assertTrue(os.path.isfile(origine))

    def test_serie_intera_e_i_prossimi_episodi(self):
        for n in (5, 6):
            self.file(f"[Gruppo] Frieren - {n:02d} (1080p).mkv", f"video {n}")
        v = self.giro()
        self.assertEqual(len(v), 2)
        indizi = [raccolta_scelte.indizio(rel) for rel in v]
        self.assertEqual({(i["cerca"], i["stagione"]) for i in indizi}, {("Frieren", 1)})
        self.porta([(x, i["stagione"], i["episodio"]) for x, i in zip(v.values(), indizi)], "serie", 77)
        self.assertEqual(self.arrivati(), ["Anime/Frieren/Stagione 01/Frieren - S01E05 - Titolo 5.mkv", "Anime/Frieren/Stagione 01/Frieren - S01E06 - Titolo 6.mkv"])
        self.assertEqual(identificazioni.leggi("serie", "Frieren")["id"], 77)

    def test_nome_di_serie_sbagliato_si_ricorda(self):
        self.file("Sousou.no.F.S01E02.mkv")
        with patch.object(catalogo, "nome_ufficiale", return_value=None):
            v = next(iter(self.giro().values()))
        self.porta([(v, 1, 2)], "serie", 77)
        self.assertEqual(catalogo.correzioni()["serie"][catalogo.chiave(catalogo.analizza("Sousou.no.F.S01E02.mkv")["serie"])], "Frieren")

    def test_episodio_che_tmdb_non_ha(self):
        self.file("[Gruppo] Frieren - 40 (1080p).mkv")
        v = next(iter(self.giro().values()))
        with self.assertRaises(raccolta_scelte.Manca):
            raccolta_scelte.scegli([(v, 1, 40)], "serie", 77, self.lib, app=self.app)
        self.assertEqual(raccolta.stato()["da_controllare"][v["sorgente"]], v)   # niente cambia finché non insiste
        self.porta([(v, 1, 40)], "serie", 77, comunque=True)
        self.assertEqual(self.arrivati(), ["Anime/Frieren/Stagione 01/Frieren - S01E40.mkv"])

    def test_due_serie_con_lo_stesso_nome_non_si_mescolano(self):
        identificazioni.salva("serie", "Daredevil", 11)
        self.file("boh - 03.mkv")
        self.porta([(next(iter(self.giro().values())), 1, 3)], "serie", 88)
        self.assertEqual(self.arrivati(), ["Serie TV/Daredevil (2015)/Stagione 01/Daredevil (2015) - S01E03 - Titolo 3.mkv"])

    def test_niente_si_sovrascrive_e_la_scelta_resta(self):
        gia = Path(self.lib, "Film", "Un film vero (1999).mkv")
        gia.parent.mkdir()
        gia.write_text("quello di prima")
        self.file("abcd.mkv")
        v = next(iter(self.giro().values()))
        self.assertEqual(raccolta_scelte.scegli([(v, None, None)], "film", 5, self.lib, app=self.app), [])
        scelta = raccolta.stato()["da_controllare"][v["sorgente"]]
        self.assertIn("c'è già", scelta["motivo"])
        self.assertEqual(self.giro()["abcd.mkv"], scelta)   # il giro dopo non la dimentica
        self.assertEqual(gia.read_text(), "quello di prima")
        with self.assertRaises(ValueError):   # la lista vista prima non vale più
            raccolta_scelte.scegli([(v, None, None)], "film", 5, self.lib, app=self.app)

    def test_due_file_non_diventano_lo_stesso_episodio(self):
        self.file("aa - 01.mkv", "video uno")
        self.file("bb - 01.mkv", "video due")
        v = list(self.giro().values())
        with self.assertRaises(ValueError):
            raccolta_scelte.scegli([(x, 1, 1) for x in v], "serie", 77, self.lib, app=self.app)
        self.assertEqual(self.arrivati(), [])

    def test_cosa_sta_arrivando(self):
        self.file("Loki.S01E01.mkv.!qB", vecchio=False)
        self.file("nota.txt")
        self.file("archivio.zip.crdownload")
        self.file("Loki.S01E02.mkv", vecchio=False)
        self.file("Loki.S01E03.mkv")
        with patch.object(raccolta.in_uso, "aperto", return_value=True):
            voci = {v["nome"]: v for v in raccolta_scelte.in_arrivo(self.lib)}
        self.assertEqual({k: v["stato"] for k, v in voci.items()}, {"Loki.S01E01.mkv": "scarica", "Loki.S01E02.mkv": "attesa", "Loki.S01E03.mkv": "pronto"})
        self.assertTrue(0 < voci["Loki.S01E02.mkv"]["manca_s"] <= raccolta.ATTESA_S)

    def test_riscaricato_uguale(self):
        """The same file downloaded again (same name, same size) comes back; the one already copied and still shared does not."""
        nome = "Frieren.S01E04.ITA.1080p.mkv"
        for modo in ("sposta", "copia"):
            with self.subTest(modo), patch.object(raccolta, "cartelle", return_value=[{"percorso": self.sorg, "modo": modo}]), patch.object(tmdb, "cerca_serie", return_value=None, create=True):
                p = self.file(nome)
                v = {"sorgente": p, "dimensione": os.path.getsize(p), "modo": modo, "destinazione": os.path.join(self.lib, "x.mkv"), "nuovo": "x.mkv"}
                if modo == "sposta":
                    os.remove(p)
                s = raccolta.stato()
                raccolta._registra_acquisizione(s, v)
                raccolta.salva_stato(s)
                Path(v["destinazione"]).write_text("in libreria", encoding="utf-8")
                if modo == "copia":
                    self.assertEqual(raccolta.nuovi(self.lib), {}, "still shared: not taken twice")
                    self.assertEqual(raccolta_scelte.lasciati(), [])
                    os.remove(v["destinazione"])
                    self.assertEqual(raccolta.nuovi(self.lib), {}, "deleted from the library: it does not come back by itself")
                    self.assertEqual(raccolta_scelte.lasciati(), [p])
                    self.assertEqual(raccolta_scelte.riguarda([p]), 1)
                    self.assertTrue(raccolta.nuovi(self.lib))
                    s = raccolta.stato(); raccolta._registra_acquisizione(s, v); raccolta.salva_stato(s)
                    os.remove(p)
                self.file(nome)
                os.utime(p, (time.time() - 1800,) * 2)
                self.assertTrue(raccolta.nuovi(self.lib), "downloaded again: it is new")
                self.assertEqual([x["stato"] for x in raccolta_scelte.in_arrivo(self.lib)], ["pronto"])
                # Taken by a version that did not write it: only the time is known.
                s = raccolta.stato(); s["fatti"][p] = {"dimensione": v["dimensione"], "quando": time.strftime("%Y-%m-%d %H:%M"), "modo": modo}; raccolta.salva_stato(s)
                self.assertEqual(raccolta.nuovi(self.lib), {})
                s["fatti"][p]["quando"] = "2020-01-01 10:00"; raccolta.salva_stato(s)
                self.assertTrue(raccolta.nuovi(self.lib))
                os.remove(p)
                if os.path.exists(v["destinazione"]):
                    os.remove(v["destinazione"])

    def test_lasciato_stare_e_ripensato(self):
        p = self.file("abcd.mkv")
        raccolta.ignora(next(iter(self.giro().values())))
        self.assertEqual(self.giro(), {})
        self.assertEqual(raccolta_scelte.lasciati(), [p])
        self.assertEqual(raccolta_scelte.in_arrivo(self.lib), [])
        self.assertEqual(raccolta_scelte.riguarda([p, "/altro"]), 1)
        self.assertIn("abcd.mkv", self.giro())

    def test_azione_controlla_quello_che_arriva(self):
        self.file("abcd - 02.mkv")
        v = next(iter(self.giro().values()))
        pag = Pagine.__new__(Pagine)
        pag.app, lavori = self.app, []
        pag._raccogli = lambda fn, titolo, chiave="raccolta": lavori.append(fn) or {"ok": True}
        r = {"sorgente": v["sorgente"], "revisione": v["revisione"], "stagione": 1, "episodio": 2}
        for corpo in ({}, {"voci": [r], "tipo": "serie", "id": "77"}, {"voci": [dict(r, revisione="x")], "tipo": "serie", "id": 77},
                      {"voci": [dict(r, sorgente="/etc/passwd")], "tipo": "serie", "id": 77}, {"voci": [r, r], "tipo": "serie", "id": 77},
                      {"voci": [dict(r, episodio=None)], "tipo": "serie", "id": 77}):
            self.assertFalse(pag.a_raccolta_titolo(corpo)["ok"], corpo)
        self.assertIn("S01E40", pag.a_raccolta_titolo({"voci": [dict(r, episodio=40)], "tipo": "serie", "id": 77})["manca"])
        self.assertEqual(lavori, [])
        self.assertTrue(pag.a_raccolta_titolo({"voci": [r], "tipo": "serie", "id": 77})["ok"])
        self.assertEqual(len(lavori[0](lambda _: None, None)), 1)
        self.assertEqual(self.arrivati(), ["Anime/Frieren/Stagione 01/Frieren - S01E02 - Titolo 2.mkv"])


if __name__ == "__main__":
    unittest.main()
