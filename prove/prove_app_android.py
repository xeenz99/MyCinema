"""Contract between the PC and the native Android app: same field names, allowed actions, same texts in both languages."""
import json
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

ANDROID = ROOT / "android" / "app" / "src"
APP = ANDROID / "main" / "java" / "it" / "mycinema" / "app"
ESEMPI = json.loads((ANDROID / "test" / "resources" / "pc.json").read_text(encoding="utf-8"))
SERVER = (ROOT / "core" / "ui_web.py").read_text(encoding="utf-8")
PAGINE = (ROOT / "core" / "ui_web_pagine.py").read_text(encoding="utf-8")
PLAYER = (ROOT / "core" / "player.py").read_text(encoding="utf-8") + (ROOT / "core" / "diretto.py").read_text(encoding="utf-8") + (ROOT / "core" / "impostazioni.py").read_text(encoding="utf-8")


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
        self.controlla(film["saga"]["parti"][0], "_parti")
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


class AppTuttaNativa(unittest.TestCase):
    def test_niente_pagine_web_e_solo_la_prima_schermata_aperta_da_fuori(self):
        ns = "{http://schemas.android.com/apk/res/android}"
        attivita = {a.get(ns + "name"): a for a in ET.parse(ANDROID / "main" / "AndroidManifest.xml").getroot().iter("activity")}
        self.assertEqual({n: a.get(ns + "exported") for n, a in attivita.items()}, {".AppActivity": "true", ".PlayerActivity": "false"})
        codice = "".join(f.read_text(encoding="utf-8") for f in (*APP.glob("*.kt"), *APP.glob("*.java")))
        self.assertNotIn("WebView(", codice)

    def test_ogni_pagina_e_azione_esiste_sul_pc_ed_e_permessa_dal_telefono(self):
        from core.ui_web_pagine import Pagine
        codice = (APP / "AppActivity.kt").read_text(encoding="utf-8")
        azioni = set(re.findall(r'(?:p\.fai|\bfai)\((?:if \(aggiungi\) )?"(\w+)"', codice)) | {"lista_togli"}
        self.assertGreater(len(azioni), 7)
        self.assertEqual([a for a in sorted(azioni) if a not in Pagine.DAL_TELEFONO or not hasattr(Pagine, "a_" + a)], [])
        chiavi = set(re.findall(r'g\.pc\("(\w+)"', (APP / "Pagine.kt").read_text(encoding="utf-8")))
        self.assertTrue(chiavi and chiavi <= Pagine.IMPOSTA_DAL_TELEFONO, chiavi)
        pagine = set(re.findall(r'p\.pagina\("(\w+)"', codice)) | {"statistiche", "raccolta", "attivita", "notifiche", "consigliati", "impostazioni"}
        self.assertEqual([p for p in sorted(pagine) if not hasattr(Pagine, "p_" + p)], [])


class RipreseConfermate(unittest.TestCase):
    def test_persistenza_prima_di_ack(self):
        codice = (APP / "Visioni.kt").read_text(encoding="utf-8")
        invio = codice.split("private suspend fun scambia(", 1)[1]
        self.assertIn('.put("recupero_confermato", true)', invio)
        self.assertLess(invio.index("pc.cookie() != sessione"), invio.index("confermate.conserva(r)"))
        self.assertLess(invio.index("confermate.conserva(r)"), invio.index("coda.remove("))
        self.assertIn('File(contesto.filesDir, "visioni-confermate.json")', codice)

    def test_scoperta_scoped_prima_di_eventi_offline(self):
        codice = (APP / "Visioni.kt").read_text(encoding="utf-8")
        domanda = codice.split("fun domanda(", 1)[1].split("suspend fun scopri(", 1)[0]
        self.assertIn('.put("recupero_ambito_solo", true)', domanda)
        self.assertIn('.put("voci", JSONArray())', domanda)
        invio = codice.split("private suspend fun scambia(", 1)[1]
        self.assertLess(invio.index("pc.posizioni(Ambiti.domanda(inCorso, aperto))"), invio.index("pc.posizioni(corpo)"))
        self.assertLess(invio.index("tutte.filter { Ambiti.spetta(it.ambito, attuale) }"), invio.index("pc.posizioni(corpo)"))
        self.assertIn(".aOrologio(adesso, contatore(), avvio, scartoPc).json() })", invio)   # never the scope of the single points
        self.assertLess(invio.index("confermate.preparaAmbito(scoperta, corpo)"), invio.index("pc.posizioni(corpo)"))
        self.assertLess(invio.index("confermate.confermaAmbito(corpo, r)"), invio.index("coda.remove("))
        self.assertIn('corpo.put("adesso", adesso)', invio)
        self.assertLess(invio.index("val adesso = ora()"), invio.index("it.aOrologio(adesso, contatore(), avvio, scartoPc)"))
        self.assertIn('if (i !in riprova && coda[v.posto] == v)', invio)


    def test_ambito_di_origine_di_video_e_copie(self):
        """The scope is taken when a playback or a download starts, and follows every point and every new download of the same copy."""
        player = (APP / "PlayerActivity.kt").read_text(encoding="utf-8")
        self.assertEqual(player.count("visioni.annota("), player.count("ambito = origine.orEmpty())"))
        self.assertIn("if (origine == null) origine = v.ambito", player)
        self.assertEqual(player.count("origine = null"), 1)   # only for a new viewing, never when the same one is reopened
        self.assertIn("origine = null", player.split("private fun apriDa(", 1)[1].split("private fun origineDellaCopia(", 1)[0])
        app = (APP / "AppActivity.kt").read_text(encoding="utf-8")
        prendi = app.split("private suspend fun prendi(", 1)[1]
        self.assertLess(prendi.index("Ambiti.scopri(p)"), prendi.index("scarichi.prepara("))
        for codice in (app, (APP / "Scarichi.kt").read_text(encoding="utf-8")):
            for riga in codice.splitlines():
                if "s.poster, s.automatico" in riga:   # the same copy, downloaded again
                    self.assertIn("s.ambito", riga)


class AppNuova(unittest.TestCase):
    def test_android_puo_leggere_il_pacchetto(self):
        """The package is where the app shares files from, and the app may ask Android to install it."""
        codice = (APP / "AggiornaApp.kt").read_text(encoding="utf-8")
        cartella = re.search(r'File\(c\.cacheDir, "(\w+/)MyCinema\.apk"\)', codice)[1]
        condivisi = ET.parse(ANDROID / "main" / "res" / "xml" / "condivisi.xml").getroot()
        self.assertIn(cartella, [n.get("path") for n in condivisi.findall("cache-path")])
        self.assertIn('c.packageName + ".condivisi"', codice)
        manifesto = (ANDROID / "main" / "AndroidManifest.xml").read_text(encoding="utf-8")
        self.assertIn('android:authorities="${applicationId}.condivisi"', manifesto)
        self.assertIn("android.permission.REQUEST_INSTALL_PACKAGES", manifesto)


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
