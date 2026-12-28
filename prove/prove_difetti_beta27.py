"""Findings of the physical check of beta.26 (CK27.01-07) and first start, on data shaped like the owner library."""
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import archivio, archivio_db, backup, identificazioni, media, qualita, raccolta, tmdb, ui_web, visti  # noqa: E402
from core.ui_web import Dati  # noqa: E402
from core.ui_web_pagine import Pagine  # noqa: E402

PAGINE = (ROOT / "ui_web" / "pagine.js").read_text(encoding="utf-8")
APP = (ROOT / "ui_web" / "app.js").read_text(encoding="utf-8")


class Base(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.radice = Path(temp.name)
        self.addCleanup(self.chiudi_archivio)   # Windows cannot remove an open database
        self.applica(patch.dict(os.environ, {"LOCALAPPDATA": temp.name}))
        # The default is a folder in the root of the media disk: tests must never write there.
        self.applica(patch.object(backup, "destinazione_predefinita", return_value=""))
        self.applica(patch.object(identificazioni, "_file", return_value=self.radice / "identita.json"))
        self.film_dir = self.radice / "libreria" / "Film"
        self.film_dir.mkdir(parents=True)
        self.archivio = SimpleNamespace(analisi=[], film=[], errore="", in_corso=False, fase="", iniziata=0,
                                        carica=lambda **_: None)
        self.app = SimpleNamespace(_chiusura=None, after=lambda _ms, f, *a: f(*a))
        self.dati = Dati(self.app)
        self.dati.arc = lambda: self.archivio
        self.pagine = Pagine(self.app, self.dati)
        self.info = {}
        self.applica(patch.object(media.analizza_libreria, "film_info", self.info, create=True))

    def chiudi_archivio(self):
        if archivio_db._percorso and Path(archivio_db._percorso).is_relative_to(self.radice):
            archivio_db.chiudi()

    def applica(self, prova):
        self.addCleanup(prova.stop)
        return prova.start()

    def film(self, titolo, anno, tmdb_id, contenuto=b"x", ufficiale=None, ext=".mkv"):
        p = self.film_dir / f"{titolo} ({anno}){ext}"
        p.write_bytes(contenuto)
        self.archivio.film.append((titolo, anno, str(p)))
        if tmdb_id:
            self.info[str(p)] = {"id": tmdb_id, "titolo": ufficiale or titolo, "generi": ["Azione"]}
        return str(p)


class SchedaFilmRapida(Base):
    def test_scheda_locale_indipendente_dai_collegati_online(self):
        self.film("Captain Marvel", 2019, 123)
        fid = self.dati._id_film("Captain Marvel", 2019)
        dettagli = {"durata": 120, "trama": "Dettagli", "saga": {"id": 456, "nome": "Saga"}}
        with patch.object(tmdb, "attivo", return_value=True), \
                patch.object(tmdb, "dettagli_film", return_value=dettagli) as det, \
                patch.object(tmdb, "saga", return_value=[]) as saga, \
                patch.object(self.dati, "_collegati", return_value=({"nome": "Universo", "parti": []}, None)) as universo:
            base = self.dati.film(fid, solo_base=True)
            self.assertEqual((base["id"], base["titolo"], base["tmdb"]), (fid, "Captain Marvel", 123))
            self.assertIsNone(base["saga"])
            self.assertIsNone(base["collegati"])
            det.assert_not_called()
            saga.assert_not_called()
            universo.assert_not_called()
            piena = self.dati.film(fid)
            self.assertEqual(piena["id"], base["id"])
            self.assertEqual(piena["durata"], 120)
            self.assertEqual(piena["collegati"]["nome"], "Universo")
            det.assert_called_once_with(123)
            saga.assert_called_once_with(456)
            universo.assert_called_once_with(123)
        self.assertIn("errore", self.dati.film("inesistente", solo_base=True))


class EdizioniERimozione(Base):
    def test_riedizione_non_diventa_il_film_base(self):
        from core import catalogo
        base = "Avengers Endgame"
        originale = self.film(base, 2019, 1)
        opera = {"id": 1, "title": "Avengers: Endgame", "release_date": "2019-04-24", "poster_path": "/poster.jpg"}
        def ricerca(path, **q):
            if path == "/movie/1":
                return opera
            if path == "/search/movie":
                return {"results": [opera]}
            return {}
        with patch.object(tmdb, "chiama", side_effect=ricerca):
            for nome in ("Avengers.Endgame.Encore.2026.1080p.mkv", "Avengers Endgame (2026) [Encore].mkv",
                         "Avengers Endgame Encore 2026.mkv", "Avengers Endgame - Encore (2026).mkv"):
                a = catalogo.analizza(nome)
                self.assertEqual((a["titolo"], a["anno"]), (base + " - Encore", 2026))
                f = tmdb.cerca_film(a["titolo"], a["anno"])
                self.assertEqual((f["opera_id"], f["id"], f["anno"]), (1, None, "2026"))
                self.assertEqual(tmdb.film_per_rinomina(a["titolo"], 2026)["titolo"], a["titolo"])
            p = self.film(a["titolo"], 2026, None)
            self.info[p] = f
            self.assertEqual(len(self.dati.film_uniti()), 2)
            self.assertNotIn(originale, qualita.altre_copie(str(self.film_dir.parent), p, None))
            self.assertIsNone(tmdb.cerca_film("Avengers Endgame 2", 2026))
            self.assertIsNone(tmdb.cerca_film(base, 2026))
            self.assertIsNone(tmdb.cerca_film(base + " - Scene", 2026))
        with patch.object(tmdb, "risultati_identificazione", return_value=[
                {"id": i, "anno": str(i), "nomi": {"dune"}} for i in (1984, 2021)]):
            self.assertIsNone(tmdb._edizione_film("Dune - Encore", 2026))

    def test_edizione_da_storico_solo_per_file_verificato(self):
        p = self.film("Esempio", 2019, 1)
        op = {"da": "Esempio.Encore.2026.1080p.mkv", "a": p, "identita": list(raccolta._impronta_temporaneo(p))}
        with patch.object(raccolta, "stato", return_value={"storico": [op]}):
            self.assertEqual(media.libreria(str(self.film_dir.parent))[1], [("Esempio - Encore", 2026, p)])
            Path(p).write_bytes(b"altra versione")
            self.assertEqual(media.libreria(str(self.film_dir.parent))[1], [("Esempio", 2019, p)])

    def test_rimozione_conferma_unica_file_protetto_e_cambio(self):
        from core import pulizia_visti, riprese
        self.applica(patch("core.ui_web_pagine.cartella_media", return_value=str(self.film_dir.parent)))
        self.applica(patch.object(pulizia_visti, "_windows", return_value=True))
        self.applica(patch.object(riprese, "in_uso", return_value=False))
        self.applica(patch("core.in_uso.aperto", return_value=False))
        isola = self.applica(patch.object(qualita, "metti_da_parte"))
        p = self.film("Titolo", 2024, 88)
        richiesta = {"azione": "titolo_rimuovi", "film": self.dati._id_film("Titolo", 2024)}
        fai = self.pagine.fai
        self.assertFalse(fai(dict(richiesta, _remoto=True))["ok"])
        self.assertFalse(fai(dict(richiesta, ticket="non valido", confermato=True))["ok"])
        def conferma():
            voce = fai(richiesta)["file"][0]
            self.assertNotIn(str(self.radice), voce["nome"])
            return dict(richiesta, ticket=voce["ticket"], confermato=True)
        prima = conferma()
        Path(p).write_bytes(b"cambiato")
        self.assertFalse(fai(prima)["ok"])
        seconda = conferma()
        pulizia_visti.tieni([p])
        self.assertFalse(fai(seconda)["ok"])
        pulizia_visti.non_tenere([p])
        isola.assert_not_called()
        terza = conferma()
        self.assertTrue(fai(terza)["ok"])
        self.assertFalse(fai(terza)["ok"])
        isola.assert_called_once_with(p, pulizia_visti.identita_file(p))
        episodio = self.film_dir / "Serie S01E01-E02.mkv"
        episodio.write_bytes(b"due episodi")
        self.archivio.analisi = [{"nome": "Serie", "locale": {1: {1: str(episodio), 2: str(episodio)}}}]
        domanda = dict(azione="titolo_rimuovi", serie="serie", st=1, ep=1)
        self.assertFalse(fai(domanda)["ok"])
        singolo = self.film_dir / "Serie S01E01.mkv"
        singolo.write_bytes(b"uno")
        self.archivio.analisi[0]["locale"][1][1] = str(singolo)
        token = fai(domanda)["file"][0]["ticket"]
        self.assertTrue(fai(dict(azione="titolo_rimuovi", ticket=token, confermato=True))["ok"])
        self.assertEqual(isola.call_args.args[0], str(singolo))


class ProveFilmInPiuFile(Base):
    def hulk(self, a=b"uguale" * 50, b=None):
        lungo = self.film("L'Incredibile Hulk - The Incredible Hulk", 2008, 1724, a, "L'incredibile Hulk")
        corto = self.film("L'incredibile Hulk", 2008, 1724, a if b is None else b, "L'incredibile Hulk")
        return lungo, corto

    def test_una_scheda_sola_per_id_e_nome_ufficiale_davanti(self):
        lungo, corto = self.hulk()
        self.film("Thor", 2011, 10195)
        uniti = self.dati.film_uniti()
        self.assertEqual([x[0] for x in uniti], ["L'incredibile Hulk", "Thor"])
        # Either old address opens the same page, and the page knows about both files.
        for t in ("L'incredibile Hulk", "L'Incredibile Hulk - The Incredible Hulk"):
            self.assertEqual([x[2] for x in self.dati.copie_film(self.dati._id_film(t, 2008))], [corto, lungo])
        with patch.object(tmdb, "attivo", return_value=False):
            scheda = self.dati.film(self.dati._id_film("L'incredibile Hulk", 2008))
        self.assertEqual((scheda["copie"], scheda["titolo"]), (2, "L'incredibile Hulk"))

    def test_film_diversi_non_si_uniscono(self):
        self.film("Hulk", 2003, 1927)
        self.film("Hulk", 2008, 1724)
        self.film("Senza dati", 2001, None)
        self.film("Senza dati", 2002, None)
        self.assertEqual(len(self.dati.film_uniti()), 4)

    def test_copia_senza_id_segue_quella_con_lo_stesso_nome(self):
        self.film("Thor", 2011, 10195)
        self.film("Thor", 2011, None, ext=".mp4")
        self.assertEqual([len(x[3]) for x in self.dati.film_uniti()], [2])

    def test_si_guarda_la_copia_piu_grande_ma_si_riprende_quella_iniziata(self):
        lungo, corto = self.hulk(b"grande" * 90, b"piccolo")
        fid = self.dati._id_film("L'incredibile Hulk", 2008)
        self.assertEqual(self.dati.percorso({"film": fid}), lungo)
        with patch("core.riprese.attivita", return_value={"continua": [{"tipo": "film", "percorso": corto}], "finiti": []}):
            self.assertEqual(self.dati.percorso({"film": fid}), corto)
        os.remove(lungo)
        self.assertEqual(self.dati.percorso({"film": fid}), corto)

    def test_visto_vale_per_il_film_e_si_toglie_da_ogni_nome(self):
        self.hulk()
        server = ui_web.Server.__new__(ui_web.Server)
        server.app, server.dati, server.pagine = self.app, self.dati, self.pagine
        self.archivio.dopo_segna = self.archivio.aggiorna_visti = lambda **_: None
        fid = self.dati._id_film("L'incredibile Hulk", 2008)
        visto = lambda: self.dati._film_breve(*self.dati.film_uniti()[0][:3], self.info, visti.carica(),   # noqa: E731
                                              copie=self.dati.film_uniti()[0][3])["visto"]
        visti.segna_film("L'Incredibile Hulk - The Incredible Hulk", True, 2008)
        self.assertTrue(visto())
        server._azione("/api/visto", {"film": fid, "visto": False})
        self.assertFalse(visto())
        server._azione("/api/visto", {"film": fid, "visto": True})
        self.assertTrue(visto())
        self.assertEqual(len(visti.carica()["film"]), 1)

    def test_identici_solo_dopo_aver_confrontato_il_contenuto(self):
        casi = ((b"a" * 9000, b"a" * 9000, True), (b"a" * 9000, b"a" * 8999 + b"b", False), (b"a" * 10, b"a" * 11, False))
        for i, (a, b, atteso) in enumerate(casi):
            with self.subTest(i):
                x, y = self.radice / "x", self.radice / "y"
                x.write_bytes(a), y.write_bytes(b)
                self.assertIs(qualita.stesso_contenuto(x, y, blocco=4096), atteso)

    def test_pagina_dice_identici_dopo_il_confronto_e_il_telefono_non_vede_i_percorsi(self):
        self.hulk()
        fid = self.dati._id_film("L'incredibile Hulk", 2008)
        prima = self.pagine.p_copie_film({"id": [fid]})
        self.assertEqual((prima["n"], prima["confrontato"], prima["identici"]), (2, False, False))
        self.assertEqual(self.pagine.p_copie_film({"id": [fid], "_remoto": ["1"]}), {"n": 2, "remoto": True})
        self.assertFalse(self.pagine.fai({"azione": "copie_film", "film": fid, "_remoto": True})["ok"])
        svolto = {}
        with patch.object(self.pagine, "_job", side_effect=lambda k, t, fn: svolto.update(r=fn(lambda *a: None)) or {"ok": True}), \
                patch("core.ui_web_pagine.cartella_media", return_value=str(self.radice / "libreria")), \
                patch.object(qualita, "scheda", return_value={}), patch.object(qualita, "descrivi", return_value="4K"), \
                patch.object(qualita, "_identificativi", return_value={identificazioni.percorso_canonico(p): 1724 for p in self.info}):
            self.assertTrue(self.pagine.a_copie_film({"film": fid})["ok"])
        dopo = self.pagine.p_copie_film({"id": [fid]})
        self.assertEqual((dopo["confrontato"], dopo["identici"], svolto["r"]), (True, True, "I file sono identici"))
        self.assertTrue(all(c["identita"] for c in dopo["copie"]))

    def test_nfo_segue_la_copia_in_quarantena_solo_se_e_sua(self):
        voce = self.radice / "quarantena"
        voce.mkdir()
        a, b, c = (self.film_dir / n for n in ("A (2008).mkv", "B (2008).mkv", "A (2008).mp4"))
        nfo = self.film_dir / "A (2008).nfo"
        nfo.write_text("scheda")
        qualita._segue_scheda(str(a), [str(c)], str(voce))
        self.assertTrue(nfo.exists(), "shared with another copy")
        qualita._segue_scheda(str(a), [str(b)], str(voce))
        self.assertEqual((nfo.exists(), (voce / nfo.name).read_text()), (False, "scheda"))


class ProvePagine(Base):
    def test_calendario_non_dice_hai_tutto_se_mancano_episodi_vecchi(self):
        oggi = dt.date.today()
        self.archivio.analisi = [
            {"nome": "Dragon Ball Super", "info": {}, "stagioni": {1: {"mancano": [(n, "", dt.date(2016, 1, n)) for n in range(1, 5)], "arrivo": [], "hai": []}, 0: {"mancano": [(1, "", dt.date(2016, 1, 1))], "arrivo": [], "hai": []}}},
            {"nome": "Dark", "info": {}, "stagioni": {1: {"mancano": [(3, "", oggi - dt.timedelta(days=5))], "arrivo": [], "hai": []}}}]
        with patch("core.ui_web_pagine.cartella_media", return_value=str(self.radice)), \
                patch.object(Pagine, "_serie_mini", return_value={}):
            d = self.pagine.p_uscite({})
        self.assertEqual([(x["titolo"], x["n"]) for x in d["mancanti_prima"]], [("Dragon Ball Super", 4)])
        self.assertEqual([x["serie"] for x in d["recenti"]], ["Dark"])
        self.assertNotIn("arrivo_tutto", d)

    def test_calendario_delle_app_copertine_e_uscite_consigliate(self):
        oggi = dt.date.today()
        g = [(oggi + dt.timedelta(days=n)).isoformat() for n in range(4)]
        vecchi = lambda da, a: [(n, "", dt.date(2016, 1, n)) for n in range(da, a)]   # noqa: E731
        self.archivio.analisi = [
            {"nome": "Drago", "info": {"immagine": "https://image.tmdb.org/t/p/w500/a.jpg"}, "stagioni": {
                0: {"mancano": vecchi(1, 9), "arrivo": [], "hai": [], "totale": 8}, 1: {"mancano": [], "arrivo": [], "hai": [1, 2, 3], "totale": 3},
                **{n: {"mancano": vecchi(1, 5), "arrivo": [], "hai": [], "totale": 4} for n in (3, 4, 6)}}},
            {"nome": "Dark", "info": {}, "stagioni": {1: {"mancano": [(1, "", oggi)], "arrivo": [(3, "Tre", oggi + dt.timedelta(days=2))], "hai": [], "totale": 1}}}]
        consigli = {"attivo": True, "tmdb": True, "pronta": True, "voci": [
            {"tipo": "film", "tmdb": 7, "titolo": "Nuovo film", "iso": g[2], "motivo": "Al cinema", "poster": None, "voce": {"nome": "Nuovo film"}, "in_lista": True},
            {"tipo": "serie", "tmdb": 5, "titolo": "Altra", "iso": g[0], "st": 1, "ep": 2, "ep_titolo": "Due", "motivo": "Consigliata per te", "poster": None, "voce": {"nome": "Altra"}, "in_lista": False}]}
        with patch("core.ui_web_pagine.cartella_media", return_value=str(self.radice)), patch.object(Pagine, "_serie_mini", return_value={}), \
                patch.object(Pagine, "p_uscite_extra", return_value=consigli):
            d = self.pagine.p_uscite({"extra": ["1"]})
            with patch.object(Pagine, "p_uscite_extra", return_value={"attivo": False}):
                spente = self.pagine.p_uscite({"extra": ["1"]})
        m = d["mancanti_prima"][0]
        self.assertEqual([m[k] for k in ("n", "hai", "usciti", "stagioni")], [12, 3, 15, "3-4, 6"])   # specials do not count
        self.assertTrue(m["poster"])
        self.assertEqual([(x["serie"], x["iso"], x.get("extra"), x.get("rif")) for x in d["arrivo_tutto"]],
                         [("Dark", g[0], None, None), ("Altra", g[0], "per_te", "serie-5"), ("Dark", g[2], None, None), ("Nuovo film", g[2], "cinema", "film-7")])
        self.assertEqual((d["consigli"], d["consigli_in_arrivo"]), (True, False))
        self.assertEqual(([x["serie"] for x in spente["arrivo_tutto"]], spente["consigli"]), (["Dark", "Dark"], False))

    def test_generi_ritrovati_per_i_film_non_piu_sul_pc(self):
        archivio.salva({"serie": {}, "film": {"ironman": {"tipo": "film", "titolo": "Iron Man", "anno": "2008", "tmdb": 1726}},
                        "non_trovati": []})
        voce = [{"chiave": "ironman", "nome": "Iron Man", "anno": 2008}]
        with patch.object(tmdb, "attivo", return_value=True), \
                patch.object(tmdb, "dettagli_film", return_value={"generi": ["Azione", "Avventura"]}) as chiesti:
            archivio.completa_da_tmdb([], voce, log=lambda *_: None)
            archivio.completa_da_tmdb([], voce, log=lambda *_: None)
        scheda = archivio.carica()["film"]["ironman"]
        self.assertEqual((scheda["generi"], scheda["titolo"], chiesti.call_count), (["Azione", "Avventura"], "Iron Man", 1))

    def test_raccolta_avvisa_finche_non_ricontrolla(self):
        with patch.object(raccolta, "_esaminata", False):
            self.assertFalse(raccolta.esaminata())
            with patch.object(raccolta, "_recupera_acquisizioni", return_value=[]), patch.object(raccolta, "_recupera_sostituzioni"), \
                    patch.object(raccolta, "esamina", return_value=([], [])), patch.object(raccolta, "esegui", return_value=[]), \
                    patch.object(raccolta, "stato", return_value={"da_controllare": {}, "ignorati": []}), \
                    patch.object(raccolta, "salva_stato"):
                raccolta._raccogli(str(self.radice), lambda *_: None, None, None)
            self.assertTrue(raccolta.esaminata())

    def test_primo_avvio_senza_cartella(self):
        self.archivio.analisi = None
        with patch("core.compiti.cartella_media", return_value=""):
            self.assertEqual(self.dati.home(), {"pronta": False, "primo_avvio": True})
        with patch("core.compiti.cartella_media", return_value="D:/Film"):
            self.assertNotIn("primo_avvio", self.dati.home())
        with patch("core.ui_web_pagine.cartella_media", return_value=str(self.radice)):
            d = self.pagine.p_inizio({})
            self.assertEqual((d["cartella_ok"], d["libreria"]["pronta"]), (True, False))
            self.assertEqual(self.pagine.p_inizio({"_remoto": ["1"]}), {"remoto": True})

    def test_disco_del_backup_si_chiede_a_parte(self):
        """Recognizing the disks can take seconds: reading Settings must not do it, and the phone must not know."""
        from core import backup
        with patch.object(backup, "indipendenza_fisica", return_value=False) as chiesto:
            self.pagine.p_impostazioni({"sezione": ["backup"]})
            self.assertEqual((self.pagine.p_disco_backup({"_remoto": ["1"]}), chiesto.call_count), ({}, 0))
            self.assertIs(self.pagine.p_disco_backup({})["indipendente"], False)

    def test_nessun_modello_di_telefono_nei_testi(self):
        for f in (ROOT / "ui_web" / "traduzioni").glob("*.json"):
            with self.subTest(f.name):
                self.assertIsNone(re.search(r"S\d\d Ultra|Galaxy S\d", f.read_text(encoding="utf-8")))


class ProveInterfaccia(unittest.TestCase):
    def test_ogni_pagina_ricontrolla_dopo_aver_aspettato(self):
        """The TV page opened and a late Settings answer covered it. Every page must check where it is after its first read."""
        pagine = re.split(r"(?m)^(?=P\.\w+ = )", PAGINE)[1:]
        controllate = []
        for blocco in pagine:
            nome = re.match(r"P\.(\w+)", blocco)[1]
            righe = blocco[:blocco.find("\n});") if "\n});" in blocco else None].split("\n")
            attesa = next((i for i, r in enumerate(righe) if "await pagina(" in r), None)
            if attesa is None:
                continue
            controllate.append(nome)
            with self.subTest(nome):
                self.assertRegex("\n".join(righe[attesa + 1:attesa + 4]), r"if \(!(ancoraQui\(|qui\(|valida\()")
        self.assertGreaterEqual(len(controllate), 12, controllate)

    def test_risposta_in_ritardo_delle_impostazioni_non_copre_la_pagina(self):
        inizio = PAGINE.index("let richiestaImpostazioni")
        testa = PAGINE[inizio:PAGINE.index("  const sez = (titolo", inizio)]
        r = self._node("""let dove = "impostazioni", scritte = []; const attese = [];
const ancoraQui = n => n === dove, P = {}, apri = f => f(), pagina = () => new Promise(ok => attese.push(ok));
""" + testa + """scritte.push(sezioneIniziale); });
(async () => { P.impostazioni("a"); P.impostazioni("b"); attese[1]({}); attese[0]({}); await 0; await 0;
  P.impostazioni("c"); dove = "streaming"; attese[2]({}); await new Promise(r => setTimeout(r, 5));
  console.log(JSON.stringify(scritte)); })();""")
        self.assertEqual(r, ["b"])

    def test_elenco_aperto_durante_la_lettura_compare_da_solo(self):
        a = APP.index("    setTimeout(() => {\n      if (!corrente()) return;")
        r = self._node("""const fatti = []; let pagina = "", HOME = 1; const corrente = () => true, rotta = () => ({pagina, arg: "film"}),
  paginaHome = () => fatti.push("home"), paginaElenco = t => fatti.push(t), setTimeout = f => f();
for (pagina of ["home", "elenco", "cerca"]) {""" + APP[a:APP.index("}, 4000);", a)] + """}, 4000); }
console.log(JSON.stringify([fatti, HOME]));""")
        self.assertEqual(r, [["home", "film"], None])

    def test_controllo_silenzioso_non_rifa_le_impostazioni(self):
        self.assertIn('=== "impostazioni") { if (!l.silenzioso) P.impostazioni(', PAGINE)

    def test_pagina_pronta_non_chiude_il_menu_aperto(self):
        a = APP.index('  const titolo = contenuto.querySelector("h1");\n  if (titolo && $("#barra")')
        coda = APP[a:APP.index("\n}\n", a)]
        r = self._node("""const prova = dentro => { let fuochi = 0;
  const h1 = {setAttribute(){}, focus(){ fuochi++; }}, contenuto = {querySelector: () => h1}, $ = () => ({contains: () => false}), ridisegna = false;
  const document = {activeElement: {blur(){}, closest: s => dentro && s.includes(dentro) ? {} : null}};
""" + coda + """
  return fuochi; }; console.log(JSON.stringify([prova(""), prova("#foglio-altro"), prova("#modale")]));""")
        self.assertEqual(r, [1, 0, 0])

    def _node(self, codice):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        r = subprocess.run([node, "-e", codice], capture_output=True, text=True, encoding="utf-8", timeout=20)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)


if __name__ == "__main__":
    unittest.main()
