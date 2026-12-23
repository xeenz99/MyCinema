"""Contract between the PC and the native Android app: same field names, same web route, same texts in both languages."""
import json
import re
import shutil
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

ANDROID = ROOT / "android" / "app" / "src"
APP = ANDROID / "main" / "java" / "it" / "mycinema" / "app"
ESEMPI = json.loads((ANDROID / "test" / "resources" / "pc.json").read_text(encoding="utf-8"))
WEB = (ROOT / "ui_web" / "app.js").read_text(encoding="utf-8")
SERVER = (ROOT / "core" / "ui_web.py").read_text(encoding="utf-8")
PAGINE = (ROOT / "core" / "ui_web_pagine.py").read_text(encoding="utf-8")
PLAYER = (ROOT / "core" / "player.py").read_text(encoding="utf-8")


class CampiDelPc(unittest.TestCase):
    """The example answers used by the app tests must have the shape of the real ones."""
    def campi(self, funzione):
        """Literal keys written by a server function."""
        inizio = re.search(rf"\n    def {funzione}\(", SERVER)
        testo = SERVER if inizio else PAGINE
        inizio = inizio or re.search(rf"\n    def {funzione}\(", PAGINE)
        corpo = testo[inizio.start() + 1:]
        fine = re.search(r"\n    (?:def |@|# -{10})", corpo)
        corpo = corpo[:fine.start() if fine else None]
        return {a or b or c for a, b, c in re.findall(r'"(\w+)":|\["(\w+)"\] =|\b(\w+)=', corpo)}

    def controlla(self, esempio, *funzioni):
        noti = set().union(*(self.campi(f) for f in funzioni))
        self.assertEqual(sorted(set(esempio) - noti), [], funzioni)

    def test_home(self):
        home = ESEMPI["home"]
        self.controlla(home, "home")
        for voce in home["continua"]:
            self.controlla(voce, "home")
        for gruppo in ("evidenza", "nuovi", "uscita", "serie", "anime", "film"):
            for t in home[gruppo]:
                self.controlla(t, "_film_breve" if t["tipo"] == "film" else "_serie_breve", "voce_online", "home")

    def test_righe_da_internet(self):
        self.controlla(ESEMPI["scopri"], "p_home_scopri")
        self.controlla(ESEMPI["scopri"]["consigliati"][0], "p_consigliati", "p_home_scopri")

    def test_schede(self):
        film, serie, divisa = ESEMPI["film"], ESEMPI["serie"], ESEMPI["serie_divisa"]
        self.controlla(film, "film", "_film_breve")
        self.controlla(film["saga"], "film")
        self.controlla(film["saga"]["parti"][0], "film")
        self.controlla(serie, "serie", "_serie_breve")
        for vista, funzioni in ((serie, ("serie",)), (divisa["visualizzazione_stagioni"], ("serie", "_visualizzazione_stagioni"))):
            self.controlla(vista["prossimo_da_vedere"], *funzioni)
            for stagione in vista["stagioni"]:
                self.controlla(stagione, *funzioni)
                for episodio in stagione["episodi"]:
                    self.controlla(episodio, *funzioni)

    def test_ogni_campo_letto_dall_app_e_negli_esempi_o_sul_pc(self):
        letti = set(re.findall(r'(?:testo|testoONull|intero|optBoolean|percentuale|testi|oggetti|titoli|optJSONObject|opt|has)\("(\w+)"\)',
                               (APP / "Dati.kt").read_text(encoding="utf-8")))
        self.assertGreater(len(letti), 40)
        self.assertEqual([k for k in sorted(letti) if f'"{k}"' not in SERVER + PAGINE + PLAYER and f"{k}=" not in SERVER + PAGINE + PLAYER], [])


class PassaggioAlleWeb(unittest.TestCase):
    def test_guarda_apre_il_video_giusto(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        funzione = WEB[WEB.index("function videoDaApp("):WEB.index("async function guardaDaApp(")]
        casi = ["#/guarda/film/ilfaro/Il%20faro%2F2", "#/guarda/serie/a%2Fb/1/13/Drago%20S01E13", "#/guarda/film/", "#/guarda/serie/x/uno/2", "#/guarda/altro/x"]
        r = subprocess.run([node, "-e", funzione + f"console.log(JSON.stringify({json.dumps(casi)}.map(videoDaApp)))"],
                           capture_output=True, text=True, encoding="utf-8", timeout=20)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), [
            {"scheda": "#/film/ilfaro", "dati": {"film": "ilfaro"}, "nome": "Il faro/2"},
            {"scheda": "#/serie/a%2Fb", "dati": {"serie": "a/b", "st": 1, "ep": 13}, "nome": "Drago S01E13"}, None, None, None])

    def test_le_pagine_aperte_dall_app_esistono(self):
        testo = "".join(f.read_text(encoding="utf-8") for f in APP.glob("*.kt"))
        pagine = (ROOT / "ui_web" / "pagine.js").read_text(encoding="utf-8")
        nomi = set(re.findall(r'"#/(\w+)', testo))
        self.assertIn("impostazioni", nomi)
        interne = {"home", "film", "serie", "elenco", "cerca", "guarda"}
        self.assertEqual([n for n in sorted(nomi - interne) if f"P.{n} = " not in pagine], [])

    def test_la_posizione_si_salva_prima_di_chiudere(self):
        corpo = WEB[WEB.index("async function chiudiPlayer("):]
        self.assertLess(corpo.index("await chiusura.promessa"), corpo.index("chiudiDaApp()"))

    def test_solo_la_schermata_nativa_si_apre_da_fuori(self):
        ns = "{http://schemas.android.com/apk/res/android}"
        attivita = {a.get(ns + "name"): a for a in ET.parse(ANDROID / "main" / "AndroidManifest.xml").getroot().iter("activity")}
        self.assertEqual({n: a.get(ns + "exported") for n, a in attivita.items()}, {".AppActivity": "true", ".MainActivity": "false", ".PlayerActivity": "false"})


class TestiNelleDueLingue(unittest.TestCase):
    def test_stesse_chiavi_segnaposto_e_nessun_testo_inutile(self):
        def leggi(cartella):
            return {s.get("name"): s.text for s in ET.parse(ANDROID / "main" / "res" / cartella / "strings.xml").getroot()}
        it, en = leggi("values"), leggi("values-en")
        self.assertEqual(set(en), set(it))
        self.assertEqual([k for k in set(it) & set(en) if sorted(re.findall(r"%\d\$\w", it[k])) != sorted(re.findall(r"%\d\$\w", en[k]))], [])
        codice = "".join(f.read_text(encoding="utf-8") for f in (*APP.glob("*.kt"), *APP.glob("*.java"), ANDROID / "main" / "AndroidManifest.xml"))
        self.assertEqual([k for k in it if f"R.string.{k}" not in codice and f"@string/{k}" not in codice], [])


if __name__ == "__main__":
    unittest.main()
