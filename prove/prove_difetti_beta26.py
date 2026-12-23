"""Checkup defects reproduced on data shaped like a real library, plus safety gaps found by mutation."""
import glob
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
from core import (archivio, archivio_db, catalogo, da_vedere, identificazioni, impostazioni, media, pulizia_visti,  # noqa: E402
                  qualita, raccolta, rollback, tmdb, visti)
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
            decorati |= set(re.findall(r'^\s*@difetto_noto\("([^"]+)"\)', f.read_text(encoding="utf-8"), re.M))
        self.assertEqual(decorati, set(DIFETTI))
        roadmap = "".join((ROOT / f).read_text(encoding="utf-8") for f in ("ROADMAP.md", "ROADMAP-PROVE.md"))
        self.assertEqual([c for c in DIFETTI if c not in roadmap], [])

    def test_decoratore_non_nasconde_correzioni_o_errori(self):
        class Finta(unittest.TestCase):
            @difetto_noto("CK26.19")
            def presente(self):
                self.assertEqual(1, 2)

            @difetto_noto("CK26.19")
            def corretto(self):
                self.assertEqual(1, 1)

            @difetto_noto("CK26.19")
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
    @difetto_noto("CK26.01")
    def test_raccolta_chiede_se_il_film_c_e_gia_con_un_altro_nome(self):
        arrivi, libreria = self.radice / "arrivi", self.radice / "libreria"
        (libreria / "Film").mkdir(parents=True)
        arrivi.mkdir()
        gia = libreria / "Film" / "L'Incredibile Hulk - The Incredible Hulk (2008).mkv"
        nuovo = arrivi / "L'incredibile Hulk (2008).mkv"
        gia.write_bytes(b"owned copy")
        nuovo.write_bytes(b"new copy, different bytes")
        film = {"id": 1724, "titolo": "L'incredibile Hulk", "anno": "2008"}
        with (patch.object(raccolta, "nuovi", return_value={str(arrivi): {nuovo.name: (nuovo.stat().st_size, str(nuovo))}}),
              patch.object(raccolta, "stato", return_value={}), patch.object(raccolta, "cartelle", return_value=[]),
              patch.object(raccolta, "controlla_contenuto", return_value=None),
              patch.object(tmdb, "attivo", return_value=True), patch.object(tmdb, "cerca_film", return_value=film),
              patch.object(tmdb, "film_per_rinomina", return_value=film), patch.object(tmdb, "salva_cache"),
              patch.object(qualita, "automatica", return_value=False),
              patch.object(qualita, "_identificativi", return_value={
                  identificazioni.percorso_canonico(str(gia)): 1724})):
            pronti, dubbi = raccolta.esamina(str(libreria))
        self.assertEqual(len(pronti) + len(dubbi), 1)
        if not pronti and not dubbi[0].get("sostituisce"):
            raise RuntimeError(f"fixture: {dubbi}")   # held back for an unrelated reason
        self.assertEqual([v["rel"] for v in pronti], [])

    @difetto_noto("CK26.04")
    def test_generi_gia_noti_compaiono_nell_elenco(self):
        percorso = str(self.radice / "Avengers - Age of Ultron (2015).mkv")
        a = SimpleNamespace(analisi=[], film=[("Avengers Age of Ultron", 2015, percorso)], in_corso=False,
                            attivita=None, completa=True)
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

    def _verifica_dandadan(self, ultimo, locali=range(1, 13)):
        stagione = {"id": 10, "season_number": 1, "episode_count": 24}
        episodi = [{"id": 1000 + n, "season_number": 1, "episode_number": n, "name": f"Titolo {n}", "runtime": 24}
                   for n in range(1, 25)]

        def api(percorso, **_):
            return {"/tv/240411": {"id": 240411, "name": "Dan Da Dan", "number_of_seasons": 1, "seasons": [stagione]},
                    "/tv/240411/season/1": dict(stagione, episodes=episodi),
                    "/tv/240411/episode_groups": {"results": []}}[percorso]

        libreria = [{"nome": "Dan Da Dan", "info": {"fonte": "tmdb", "id": 240411},
                     "locale": {1: {n: f"{n}.mkv" for n in locali}}}]
        file = [f"Dan Da Dan S02E{n:02d}.mkv" for n in range(1, ultimo + 1)]
        with (patch.object(tmdb, "chiama", side_effect=api), patch.object(tmdb, "attivo", return_value=True),
              patch.object(tmdb, "salva_cache"), patch.object(tmdb, "lingua_tmdb", return_value="en-US"),
              patch.object(media, "_carica_cache", return_value={}), patch.object(media, "_salva_cache")):
            return media.verifica_nomi(str(self.radice), file, serie_verificate=libreria)

    @difetto_noto("CK26.05")
    def test_seconda_stagione_dentro_la_stagione_unica(self):
        voci = self._verifica_dandadan(12)
        self.assertEqual([(v["stato"], v["stagione"], v["episodio"]) for v in voci],
                         [(media.SICURO, 1, n) for n in range(13, 25)])

    def test_numerazione_non_dimostrabile_resta_da_controllare(self):
        # Without a complete first half, or beyond the known episodes, any mapping would be a guess.
        for ultimo, locali in ((13, range(1, 13)), (12, range(1, 12)), (12, ())):
            with self.subTest(ultimo=ultimo, locali=len(locali)):
                self.assertEqual({v["stato"] for v in self._verifica_dandadan(ultimo, locali)}, {media.CONTROLLARE})

    @difetto_noto("CK26.06")
    def test_episodio_a_meta_vale_in_visione(self):
        serie = {"nome": "Mr. Robot", "trovata": True, "locale": {1: {1: "x.mkv"}}, "stagioni": {}, "mancanti": 0,
                 "info": {"nome": "Mr. Robot"}}
        a = SimpleNamespace(analisi=[serie], film=[], in_corso=False, attivita={"continua": [
            {"tipo": "episodio", "serie": "Mr. Robot", "stagione": 1, "episodio": 1, "percentuale": 23,
             "posizione_s": 900}]})
        app = SimpleNamespace(archivio_media=a)
        dati = Dati(app)
        breve = {"titolo": "Mr. Robot", "id": "mrrobot", "poster": None, "visti": 0, "totale": 10}
        with (patch.object(dati, "_serie_breve", return_value=breve),
              patch.object(visti, "attivita_profilo", side_effect=lambda x: x)):
            self.assertEqual(Pagine(app, dati)._serie_mini(serie)["visione"], "in_visione")

    @difetto_noto("CK26.13")
    def test_trama_mai_tagliata_a_meta_parola(self):
        trama = "Storia inspiegabilmente lunga " * 30
        voce = {"id": "v1", "tipo": "film", "nome": "Film", "anno": "2020", "immagine": None, "url": None, "trama": trama,
                "tmdb_id": 1}
        app = SimpleNamespace(archivio_media=SimpleNamespace(analisi=[], film=[], in_corso=False))
        with patch.object(da_vedere, "elenco", return_value=[voce]):
            testo = Pagine(app, Dati(app)).p_da_recuperare({})["voci"][0]["trama"].rstrip("… ")
        self.assertTrue(trama.startswith(testo))
        self.assertFalse(trama[len(testo):len(testo) + 1].isalnum(), testo[-30:])


class ProveInterfacciaVisibile(unittest.TestCase):
    @difetto_noto("CK26.19")
    def test_zero_minuti_senza_barra(self):
        js = (ROOT / "ui_web" / "pagine.js").read_text(encoding="utf-8")
        barre = js[js.index("function barre("):js.index("function miniPoster(")]
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        uscita = subprocess.run([node, "-e", "const esc=String;" + barre + """
console.log(JSON.stringify([...barre([{nome:"a",valore:0,testo:"0"},{nome:"b",valore:1,testo:"1"},
{nome:"c",valore:200,testo:"200"}]).matchAll(/width:([\\d.]+)%/g)].map(m => Number(m[1]))))"""],
                                capture_output=True, text=True, timeout=20)
        if uscita.returncode:
            raise RuntimeError(uscita.stderr)
        zero, piccola, piena = json.loads(uscita.stdout)
        if piena != 100 or piccola <= 0:
            raise RuntimeError(f"fixture: {uscita.stdout}")
        self.assertEqual(zero, 0)

    @difetto_noto("CK26.03")
    def test_comandi_nascosti_del_player_non_si_vedono(self):
        """Every player control marked hidden must have no box, on PC and phone. `hidden` alone proves nothing."""
        browser = browser_chromium()
        if not browser:
            self.skipTest("Browser Chromium non disponibile")
        app = (ROOT / "ui_web" / "app.js").read_text(encoding="utf-8")
        icone = app[app.index("const PIC = {"):]
        icone = icone[:icone.index("\n};") + 3]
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
