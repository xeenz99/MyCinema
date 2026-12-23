"""General rules checked on the real interface by the automatic explorer (`esplora_app.py`): every page, slow answers, empty profile."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import android  # noqa: E402
from prove import esplora_app  # noqa: E402
from prove.difetti_noti import difetto_noto  # noqa: E402


class Base(unittest.TestCase):
    MODO = "libreria"

    @classmethod
    def setUpClass(cls):
        percorso = esplora_app.trova_browser()
        if not percorso:
            raise unittest.SkipTest("Chromium browser not available")
        cls.app = esplora_app.Applicazione(cls.MODO)
        cls.addClassCleanup(cls.app.chiudi)
        cls.browser = esplora_app.Browser(percorso)
        cls.addClassCleanup(cls.browser.chiudi)
        cls.e = esplora_app.Esploratore(cls.browser, cls.app.base)
        cls.guasti, cls.titoli = cls.e.con_calma()

    def elenco(self, *tipi, escluso=False):
        return [f"{p}: {g}" for p, v in self.guasti.items() for g in v if (g.split(":")[0] in tipi) != escluso]


class ProveLibreria(Base):
    def test_ogni_pagina_e_stata_visitata(self):
        self.assertGreaterEqual(len(self.titoli), 14, self.titoli)
        self.assertEqual([p for p, t in self.titoli.items() if not t and p != "home"], [], "pages without a title")

    def test_pagine_senza_difetti(self):
        self.assertEqual(self.elenco("copertina-doppia", escluso=True), [])

    @difetto_noto("CK27.01")
    def test_mai_due_copertine_dello_stesso_film(self):
        self.assertEqual(self.elenco("copertina-doppia"), [])

    @difetto_noto("CK27.05")
    def test_risposta_in_ritardo_non_copre_la_pagina_aperta_dopo(self):
        self.e.apri()
        guasti = {}
        for pagina in self.titoli:
            altra = "elenco/film" if pagina != "elenco/film" else "elenco/serie"
            r = [g for g in self.e.coperta(pagina, altra, self.titoli[altra]) if not g.startswith("copertina-doppia")]
            if r:
                guasti[pagina] = r
        self.assertEqual(guasti, {})

    @difetto_noto("CK27.05-menu")
    def test_menu_aperto_resta_aperto_quando_la_pagina_arriva(self):
        self.e.apri()
        self.assertEqual([p for p in ("statistiche", "raccolta", "uscite") if self.e.menu_aperto(p)], [])

    @difetto_noto("CK27.05-percorsi")
    def test_percorsi_casuali_ripetibili(self):
        guasti = [g for seme in (*esplora_app.SEMI_FISSI, *esplora_app.semi_salvati())
                  for g in self.e.passeggiata(seme, self.titoli) if not g.startswith("copertina-doppia")]
        self.assertEqual(guasti, [])

    @difetto_noto("CK27.02")
    def test_calendario_non_dice_hai_tutto_se_mancano_episodi(self):
        """Two pages must not contradict each other: the lists say 44 are missing."""
        self.e.apri()
        self.e.vai("uscite")
        testo, frase, mancanti = self.browser.js("""return [document.querySelector('#contenuto').innerText,
          CATALOGO_WEB['page.all_released_watched'],
          [...HOME.serie, ...HOME.anime].reduce((n, s) => n + (s.mancanti || 0), 0)];""")
        self.assertGreater(mancanti, 0, "the fixture must have missing episodes")
        self.assertNotIn(frase, testo)

    @difetto_noto("CK27.04")
    def test_impostazioni_non_si_spostano_quando_arriva_il_disco(self):
        self.e.apri()
        self.e.vai("impostazioni")
        prima, dopo = self.browser.js("""const y = () => Math.round(document.querySelector('#b-agg').getBoundingClientRect().top + contenuto.scrollTop);
          document.querySelector('[data-sezione="backup"]').click(); await new Promise(r => setTimeout(r, 100)); const prima = y();
          await P.impostazioni('backup'); await __quiete(); return [prima, y()];""")
        self.assertEqual(prima, dopo)


class ProveProfiloVuoto(Base):
    """What a new user sees: no folder, no key, no Jellyfin."""
    MODO = "vuoto"

    @difetto_noto("CK27.B1")
    def test_nessuna_pagina_resta_in_attesa_per_sempre(self):
        self.assertEqual(self.elenco("attesa-infinita"), [])

    def test_nessun_altro_difetto(self):
        self.assertEqual(self.elenco("attesa-infinita", escluso=True), [])


class ProveIsolamento(unittest.TestCase):
    def test_i_dati_di_chi_lancia_le_prove_non_si_toccano(self):
        temp = os.path.realpath(tempfile.gettempdir())
        self.assertTrue(os.path.realpath(android.cartella_dati(crea=False)).startswith(temp + os.sep))
        # Without this setting the pages tests wrote «Backup MyCinema» in the root of the disk, shared by every run.
        self.assertIn('imposta("backup_cartella", tempfile.mkdtemp())', (ROOT / "prove" / "foto_web.py").read_text(encoding="utf-8"))


class ProveRegistroPercorsi(unittest.TestCase):
    def test_ogni_percorso_salvato_dice_cosa_ha_trovato(self):
        voci = json.loads(esplora_app.SEMI.read_text(encoding="utf-8"))
        self.assertEqual([v for v in voci if not (isinstance(v.get("seme"), int) and v.get("difetto") and v.get("trovato"))], [])
        self.assertEqual(len({v["seme"] for v in voci}), len(voci))

    def test_le_regole_riconoscono_ogni_guasto(self):
        sano = {"titolo": "Film", "rotella": False, "sporco": [], "chiavi": [], "doppie": [], "largo": 0}
        self.assertEqual(esplora_app.regole(sano, "Film"), [])
        for cambio, atteso in (({"rotella": True}, "attesa-infinita"), ({"sporco": ["undefined"]}, "testo-sporco"),
                               ({"chiavi": ["web.x"]}, "testo-sporco"), ({"doppie": ["hulk|2008"]}, "copertina-doppia"),
                               ({"largo": 40}, "larghezza"), ({"titolo": "Serie"}, "pagina-sbagliata")):
            with self.subTest(atteso):
                (g,) = esplora_app.regole(dict(sano, **cambio), "Film")
                self.assertTrue(g.startswith(atteso + ":"), g)


if __name__ == "__main__":
    unittest.main()
