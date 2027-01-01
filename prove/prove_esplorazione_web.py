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

    def test_mai_due_copertine_dello_stesso_film(self):
        self.assertEqual(self.elenco("copertina-doppia"), [])

    def test_risposta_in_ritardo_non_copre_la_pagina_aperta_dopo(self):
        self.e.apri()
        guasti = {}
        for pagina in self.titoli:
            altra = "elenco/film" if pagina != "elenco/film" else "elenco/serie"
            r = [g for g in self.e.coperta(pagina, altra, self.titoli[altra]) if not g.startswith("copertina-doppia")]
            if r:
                guasti[pagina] = r
        self.assertEqual(guasti, {})

    def test_menu_aperto_resta_aperto_quando_la_pagina_arriva(self):
        self.e.apri()
        self.assertEqual([p for p in ("statistiche", "raccolta", "uscite") if self.e.menu_aperto(p)], [])

    def test_percorsi_casuali_ripetibili(self):
        guasti = [g for seme in (*esplora_app.SEMI_FISSI, *esplora_app.semi_salvati())
                  for g in self.e.passeggiata(seme, self.titoli) if not g.startswith("copertina-doppia")]
        self.assertEqual(guasti, [])

    def test_calendario_non_dice_hai_tutto_se_mancano_episodi(self):
        """Two pages must not contradict each other: the lists say 44 are missing."""
        self.e.apri()
        self.e.vai("uscite")
        testo, frase, mancanti = self.browser.js("""return [document.querySelector('#contenuto').innerText,
          CATALOGO_WEB['page.all_released_watched'],
          [...HOME.serie, ...HOME.anime].reduce((n, s) => n + (s.mancanti || 0), 0)];""")
        self.assertGreater(mancanti, 0, "the fixture must have missing episodes")
        self.assertNotIn(frase, testo)

    def test_impostazioni_tutte_presenti_e_spiegate(self):
        """Owner: the settings must be easy to understand. Few choices, each once and saying what it is for; what the
        program can decide by itself is not asked (eight rows removed on 29 Dec, their values and functions stay)."""
        self.e.apri()
        self.e.vai("impostazioni")
        chiavi, mute, grezze, scopi = self.browser.js("""const p = document.querySelector('.impostazioni-contenuto');
          const righe = [...p.querySelectorAll('.opzione')].map(o => [o, o.querySelector('[data-imposta],[data-sel],[data-segmento],[data-avvio]')]).filter(x => x[1]);
          const nome = (e) => e.dataset.imposta || e.dataset.sel || e.dataset.segmento || e.dataset.avvio;
          return [righe.map(x => nome(x[1])).sort(), righe.filter(x => !x[0].querySelector('small')?.textContent.trim()).map(x => nome(x[1])).sort(),
            (p.textContent.match(/(settings|impostazioni|start|report)\\.[a-z_.]+/g) || []),
            [...p.querySelectorAll('.impostazioni-scopo')].filter(x => x.textContent.trim().length > 15).length];""")
        attese = {"lingua", "avvio", "sfondo", "salto_s", "prossimo_dopo", "salta_sigle",
                  "sottotitoli_forzati", "sottotitoli_extra", "impianto", "notte_da", "notte_a", "notte", "notte_min", "sospendi_da_solo",
                  "riposo_min", "sveglio_streaming", "torna_a_dormire", "sonno_attivo", "sonno_film", "sonno_quando", "spegni_forzato", "auto_cancella",
                  "auto_cancella_dopo", "cancella_finiti", "pulizia_cestino", "quarantena_giorni", "notifiche", "riepilogo_settimana", "ntfy_attivo", "backup_auto", "aggiorna_da_solo"}
        self.assertEqual(chiavi, sorted(attese))   # each one, once
        self.assertEqual(mute, ["notte_a", "notte_da", "sonno_quando"])   # the title says it all
        self.assertEqual((grezze, scopi), ([], 9))

    def test_ogni_pagina_tiene_le_sue_opzioni(self):
        """Owner, 31 Dec: what concerns one page is grouped there, the settings hold only what is for the whole program."""
        attese = {"raccolta": ["raccolta_auto", "c-migliora", "b-dest", "b-agg-cart"], "coda": ["coda-suggerimenti"], "da_recuperare": ["recupera_nuovi"],
                  "uscite": ["uscite_extra"], "consigliati": ["consigli_altro"], "controllo": ["b-acc"], "streaming": ["riquadro_visione"]}
        self.e.apri()
        for pagina, voci in attese.items():
            self.e.vai(pagina)
            r = self.browser.js("""const b = document.querySelector('[data-opzioni]'), p = document.querySelector('.opzioni-pagina'); if (!b || !p) return null;
              const chiuse = p.hidden && b.getAttribute('aria-expanded') === 'false'; if (p.hidden) b.click();
              return [chiuse, p.checkVisibility() && b.getAttribute('aria-expanded') === 'true', [...document.querySelectorAll('#contenuto input[type=checkbox], #contenuto #b-dest, #contenuto #b-agg-cart, #contenuto #b-acc')]
                .filter(x => p.contains(x)).map(x => x.dataset.imposta || x.id), [...document.querySelectorAll('#contenuto input[type=checkbox]')].filter(x => !p.contains(x)).length];""")
            self.assertIsNotNone(r, pagina)
            self.assertTrue(r[0] or pagina == "raccolta", pagina)   # with no source folder those of the Collection open by themselves
            self.assertEqual((r[1], sorted(r[2]), r[3]), (True, sorted(voci), 0), pagina)
            if pagina != "raccolta":
                self.e.vai("home")
                self.e.vai(pagina)
                self.assertTrue(self.browser.js("return document.querySelector('.opzioni-pagina').hidden"), pagina)   # they do not stay in the way next time
        self.e.vai("impostazioni")
        trovate = self.browser.js("""const c = document.querySelector('#cerca-impostazione'), cerca = (q) => { c.value = q; c.dispatchEvent(new Event('input')); return [...document.querySelectorAll('#cerca-altrove a')].filter(a => a.checkVisibility()).map(a => a.getAttribute('href')); };
          return [cerca('popolari'), cerca('copia migliore'), document.querySelector('#impostazioni-vuoto').hidden, cerca(''), document.querySelector('#rete-casa').checkVisibility()];""")
        self.assertEqual(trovate, [["#/consigliati/opzioni"], ["#/raccolta/opzioni"], True, [], False])
        self.e.apri()
        self.e.vai("coda/opzioni")
        self.assertTrue(self.browser.js("return document.querySelector('.opzioni-pagina').checkVisibility()"))   # the link opens them

    def test_le_righe_spente_spariscono(self):
        """Every choice has its own switch; what depends on it is shown only while it is on."""
        self.e.apri()
        self.e.vai("impostazioni")
        r = self.browser.js("""selezionaSezioneImpostazioni('riposo'); const faiPrima = fai, chiamate = []; fai = async (a, d) => { chiamate.push([d.chiave, d.valore]); return { ok: true }; };
          const vede = (k) => { selezionaSezioneImpostazioni(k === 'sonno_quando' ? 'visione' : 'riposo'); return document.querySelector(`[data-segmento="${k}"]`).checkVisibility(); }, attesa = () => new Promise(r => setTimeout(r, 60));
          try {
            const esiti = [[vede('notte_min'), vede('riposo_min'), vede('sonno_quando')]];
            document.querySelector('[data-segmento="notte"][data-valore="Resta acceso"]').click(); await attesa(); esiti.push([vede('notte_min'), vede('riposo_min'), vede('sonno_quando')]);
            document.querySelector('[data-imposta="sospendi_da_solo"]').click(); await attesa(); esiti.push([vede('notte_min'), vede('riposo_min'), vede('sonno_quando')]);
            document.querySelector('[data-imposta="sonno_film"]').click(); document.querySelector('[data-imposta="sonno_attivo"]').click(); await attesa(); esiti.push([vede('notte_min'), vede('riposo_min'), vede('sonno_quando')]);
            document.querySelector('[data-segmento="notte"][data-valore="Spegni"]').click(); await attesa(); esiti.push([vede('notte_min'), vede('riposo_min'), vede('sonno_quando')]);
            return [esiti, chiamate];
          } finally { fai = faiPrima; }""")
        self.assertEqual(r[0], [[True, True, True], [False, True, True], [False, False, True], [False, False, False], [True, False, False]])
        self.assertEqual(r[1], [["notte", "Resta acceso"], ["sospendi_da_solo", False], ["sonno_film", False], ["sonno_attivo", False], ["notte", "Spegni"]])

    def test_cercare_un_impostazione_apre_quelle_chiuse(self):
        self.e.apri()
        self.e.vai("impostazioni")
        prima, trovata, dopo = self.browser.js("""const e = document.querySelector('[data-imposta="torna_a_dormire"]'), i = document.querySelector('#cerca-impostazione');
          const visibile = () => e.checkVisibility(), cerca = (t) => { i.value = t; i.dispatchEvent(new Event('input')); };
          const prima = visibile(); cerca(e.closest('.opzione').querySelector('.testo-op').firstChild.textContent.trim()); const trovata = visibile(); cerca('');
          return [prima, trovata, visibile()];""")
        self.assertEqual((prima, trovata, dopo), (False, True, False))

    def test_impostazioni_non_si_spostano_quando_arriva_il_disco(self):
        self.e.apri()
        self.e.vai("impostazioni")
        prima, dopo = self.browser.js("""const y = () => Math.round(document.querySelector('#b-agg').getBoundingClientRect().top + contenuto.scrollTop);
          const ferma = () => new Promise(r => setTimeout(r, 900));   // the page slides in when it opens
          document.querySelector('[data-sezione="backup"]').click(); await ferma(); const prima = y();
          await P.impostazioni('backup'); await __quiete(); await ferma(); return [prima, y()];""")
        self.assertEqual(prima, dopo)


class ProveProfiloVuoto(Base):
    """What a new user sees: no folder, no key."""
    MODO = "vuoto"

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
