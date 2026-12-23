"""Controlli di regressione per accessibilità e layout delle schede serie."""
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "ui_web" / "app.js").read_text(encoding="utf-8")
CSS = (ROOT / "ui_web" / "app.css").read_text(encoding="utf-8")


class ProveAccessibilitaWeb(unittest.TestCase):
    def test_sfondo_hd_solo_schede_grandi_con_fallback(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        funzioni = JS[JS.index("function varianteSfondoScheda("):JS.index("function sxey(")]
        script = r"""
const assert = require("node:assert/strict");
const proxy = url => "/img?u=" + encodeURIComponent(url);
const base = proxy("https://image.tmdb.org/t/p/w1280/abc.jpg");
const hd = proxy("https://image.tmdb.org/t/p/original/abc.jpg");
const esc = s => s, tinta = () => "none", conChiave = url => url + "&t=test";
let width = 412, richieste = [], corrente;
const window = {devicePixelRatio: 3, addEventListener() {}};
const document = {querySelector: () => corrente};
class Image {
  constructor() { richieste.push(this); }
}
const nodo = () => ({dataset: {sfondoHd: hd}, style: {backgroundImage: "base"}, isConnected: true,
  getBoundingClientRect: () => ({width})});
""" + funzioni + r"""
assert.equal(varianteSfondoScheda(base), hd);
assert.equal(varianteSfondoScheda(proxy("https://image.tmdb.org.evil.test/t/p/w1280/abc.jpg")), "");
assert.equal(varianteSfondoScheda(proxy("https://image.tmdb.org/t/p/w342/poster.jpg")), "");
assert.ok(sfondoScheda({poster: base, sfondo: base}).includes('data-sfondo-hd=""'));
corrente = nodo();
aggiornaSfondoScheda();
assert.equal(richieste.length, 0);
width = 1100; window.devicePixelRatio = 1;
aggiornaSfondoScheda();
assert.equal(richieste.length, 0);
width = 1600;
aggiornaSfondoScheda();
aggiornaSfondoScheda();
assert.equal(richieste.length, 1);
assert.equal(richieste[0].src, conChiave(hd));
assert.equal(corrente.style.backgroundImage, "base"); // keep fallback until actual load
richieste[0].naturalWidth = 1280; richieste[0].onload();
assert.equal(corrente.style.backgroundImage, "base");
richieste[0].naturalWidth = 1920; richieste[0].onload();
assert.ok(corrente.style.backgroundImage.includes(conChiave(hd)));
const vecchio = corrente = nodo();
window.devicePixelRatio = 2; width = 900;
aggiornaSfondoScheda();
assert.equal(richieste.length, 2);
vecchio.isConnected = false; corrente = nodo();
richieste[1].naturalWidth = 1920; richieste[1].onload();
assert.equal(vecchio.style.backgroundImage, "base");
assert.equal(corrente.style.backgroundImage, "base");
"""
        risultato = subprocess.run([node, "-"], input=script, text=True, encoding="utf-8",
                                    capture_output=True, timeout=15)
        self.assertEqual(risultato.returncode, 0, risultato.stderr)

    def test_da_recuperare_apre_la_scheda_del_titolo(self):
        pagine = (ROOT / "ui_web" / "pagine.js").read_text(encoding="utf-8")
        blocco = pagine[pagine.index("P.da_recuperare ="):pagine.index("async function extraRiga")]
        # poster e titolo sono link alla scheda TMDB (anche per i titoli che non hai), con un nome accessibile
        self.assertEqual(blocco.count('href="${linkTitolo(v.tipo_tmdb, v.tmdb)}"'), 2)
        self.assertIn('aria-label="${tr("web.open_title_for"', blocco)
        self.assertIn("a.mini-poster", CSS)
        # tutta la riga apre la scheda, ma i pulsanti, le espansioni e «Dove guardarlo» restano indipendenti
        self.assertIn('data-apri-scheda="${linkTitolo(v.tipo_tmdb, v.tmdb)}"', blocco)
        self.assertIn('if (ev.target.closest("a, button, details, .dove")) return;', blocco)

    def test_trascinamento_finestra_accetta_i_discendenti_dello_stato(self):
        self.assertIn('ev.target.closest("#stato")', JS)
        self.assertIn('ev.target === testata ||', JS)

    def test_selettore_stagioni_esposto_ai_lettori_di_schermo(self):
        self.assertIn('id="stagioni" role="group" aria-label="${tr("web.selezione_stagione", "Season selection")}"', JS)
        self.assertIn('data-st="${st.n}" aria-pressed="${st.n === n}"', JS)
        self.assertNotIn('selettore-stagioni', JS + CSS)   # un solo selettore, mai la tendina accanto al riepilogo
        self.assertIn('id="b-stagione-vista" aria-pressed=', JS)

    def test_cambio_stagione_annunciato(self):
        self.assertIn('id="episodi" aria-live="polite"', JS)
        self.assertIn('$("#episodi").setAttribute("aria-label", `${tr("web.stagione", "Season")} ${st.n} · ${tr("web.episodi", "episodes")}`)', JS)

    def test_avanzamento_stagioni_esposto_come_progressbar(self):
        # La stagione 0 si chiama «Speciali» (17B-1): l'etichetta resta descrittiva per entrambe.
        self.assertIn('role="progressbar" aria-label="${st.n === 0 ? tr("web.specials_progress"', JS)
        self.assertIn('aria-valuemin="0" aria-valuemax="100"', JS)
        self.assertIn('aria-valuenow="${Math.min(100, p)}"', JS)

    def test_riepilogo_stagioni_riordinato_su_smartphone(self):
        self.assertIn('.stagioni-elenco { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }', CSS)
        self.assertIn('.titolo-stagione, .comandi-stagione .b { flex: 1 1 100%; }', CSS)
        self.assertIn('id="prossima-uscita"', JS)


    def test_schede_episodio_utilizzabili_da_tastiera(self):
        self.assertIn('tabindex="0" role="group" aria-label="${tr("web.episode_open_details"', JS)
        self.assertIn('ev.key === "Enter" || ev.key === " "', JS)
        self.assertIn('tr("web.nessun_episodio", "No episodes available")', JS)

    def test_griglia_episodi_adatta_agli_smartphone(self):
        self.assertIn('.episodi { grid-template-columns: minmax(0, 1fr); gap: 14px; }', CSS)

    def test_stato_episodi_ripristinato_se_il_salvataggio_fallisce(self):
        self.assertIn("const precedenti = new Map(", JS)
        self.assertIn("precedenti.get(episodio.n)", JS)
        self.assertIn('avviso(tr("web.episode_save_failed"', JS)

    def test_stato_film_ripristinato_se_il_salvataggio_fallisce(self):
        self.assertIn("segnaVistoDaHome({ film: f.id }, f.titolo, () => { if (bottoneVisto.isConnected) mostraVisto(false); });", JS)
        self.assertIn("bottoneVisto.disabled = true;", JS)
        self.assertIn("mostraVisto(true);\n      avviso(tr(\"web.save_failed\"", JS)
        self.assertIn("bottoneVisto.setAttribute(\"aria-pressed\", String(f.visto));", JS)
        self.assertIn("bottoneVisto.disabled = false;", JS)


    def test_focus_programmatico_del_titolo_non_mostra_un_bordo_decorativo(self):
        self.assertIn('#contenuto h1[tabindex="-1"]:focus { outline: none; }', CSS)


    def test_navigazione_porta_il_focus_al_titolo_della_pagina(self):
        self.assertIn('const titolo = contenuto.querySelector("h1");', JS)
        self.assertIn('titolo.setAttribute("tabindex", "-1");', JS)
        self.assertIn('titolo.focus({ preventScroll: true });', JS)
        self.assertIn('if (pagina === "cerca") { $("#cerca-input").focus();', JS)


    def test_cast_usa_carosello_condiviso_accessibile(self):
        self.assertIn('el.innerHTML = fila(tr("web.cast", "Cast"), r.cast', JS)
        self.assertIn('descrizione: tr("web.cast_description"', JS)
        self.assertIn('aria-controls="${listaId}"', JS)
        self.assertIn('aria-label="${tr("web.titoli_sezione", "Titles in section")} ${esc(titolo)}"', JS)


    def test_hero_collega_tab_e_slide_con_ruoli_accessibili(self):
        self.assertIn('id="hero-slide-${i}" role="group" aria-roledescription="slide"', JS)
        self.assertIn('aria-labelledby="hero-tab-${i}"', JS)
        self.assertIn('id="hero-tab-${i}" aria-controls="hero-slide-${i}"', JS)
        self.assertIn('aria-selected="${i === 0}" tabindex="${i === 0 ? "0" : "-1"}"', JS)


    def test_selettori_multipli_pagine_extra_usano_queryselectorall(self):
        import re
        pagine = (ROOT / "ui_web" / "pagine.js").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r'(?<!\$)\$\([^)]*\)\.forEach', pagine))
        self.assertIn('$$("[data-sposta-da]", el).forEach', pagine)


    def test_kpi_condiviso_disponibile_anche_nella_scheda_streaming(self):
        pagine = (ROOT / "ui_web" / "pagine.js").read_text(encoding="utf-8")
        self.assertIn('function kpi(v, t, spento = false)', pagine)
        self.assertNotIn('const kpi = (v, t, spento)', pagine)
        self.assertIn('const pannelloRisorse = r ?', pagine)
        self.assertIn('const pannelloRete =', pagine)


    def test_home_e_pagine_standard_non_sforano_su_mobile(self):
        self.assertIn('.hero-poster { display: none !important; }', CSS)
        self.assertIn('.pagina-std { padding: calc(88px + env(safe-area-inset-top, 0px)) 18px 24px; }', CSS)
        self.assertIn('.cerca-veloce { flex: 1 1 auto; min-width: 0; width: auto; max-width: 420px; height: 40px; }', CSS)
        self.assertIn('.scheda-info { width: 100%; min-width: 0; max-width: none; }', CSS)
        self.assertIn('.pagina-std { width: 100%; padding: calc(88px + env(safe-area-inset-top, 0px)) 18px 24px; }', CSS)
        self.assertIn('.riepilogo { display: flex; flex-wrap: wrap; gap: 8px; max-width: 100%; }', CSS)
        self.assertIn('.riepilogo > .etic {', CSS)
        self.assertIn('flex: 1 1 100%;', CSS)
        self.assertIn('overflow-wrap: anywhere;', CSS)
        self.assertIn('grid-template-columns: repeat(2, minmax(0, 1fr));', CSS)
        self.assertIn('justify-content: center;', CSS)
        self.assertIn('.hero { width: 100vw; max-width: 100vw; }', CSS)
        self.assertIn('width: calc(100vw - 40px);', CSS)
        self.assertIn('.hero-testi > *, .hero p.trama { max-width: 100%; min-width: 0; }', CSS)


    def test_nota_titoli_non_piu_sul_pc_non_esce_dalla_scheda(self):
        self.assertIn(".card .stato-pc.assente {", CSS)
        self.assertIn('class="stato-pc assente"', JS)


    def test_screenshot_responsive_include_home_serie_e_film_su_smartphone(self):
        foto = (ROOT / "prove" / "foto_web.py").read_text(encoding="utf-8")
        self.assertIn('("mobile_home", "#/home")', foto)
        self.assertIn('("mobile_serie", f"#/serie/{sid}")', foto)
        self.assertIn('("mobile_film", f"#/film/{fid}")', foto)
        self.assertIn('("mobile_streaming", "#/streaming")', foto)
        self.assertIn('"--window-size=390,844"', foto)


    def test_screenshot_web_falliscono_se_il_browser_registra_errori_js(self):
        foto = (ROOT / "prove" / "foto_web.py").read_text(encoding="utf-8")
        self.assertIn('errori = {nome: righe for nome, righe in esiti.get("errori_js", {}).items() if righe}', foto)
        self.assertIn('raise SystemExit("Errori JavaScript nella nuova grafica: " + dettagli)', foto)
        self.assertIn("verifica_schermate_js(esiti)", foto)


    def test_selettori_multipli_usano_queryselectorall(self):
        import re
        self.assertIsNone(re.search(r'(?<!\$)\$\([^)]*\)\.forEach', JS))
        self.assertIn('$$("#barra a[data-pagina]").forEach', JS)
        self.assertIn('ev.target.closest("[data-st]")', JS)
        self.assertIn('$$("#episodi .ep").forEach', JS)
        self.assertIn('const attuali = $$("[data-filtro]", gruppo)', JS)
        self.assertIn('attuali.forEach(b =>', JS)
        self.assertIn('ev.target.closest("[data-filtro], [data-filtro-reset]")', JS)


    def test_caroselli_conservano_nome_specifico_della_sezione(self):
        self.assertIn('if (!s.hasAttribute("aria-label")) s.setAttribute("aria-label", tr("web.title_scroller"', JS)
        self.assertIn('aria-label="${tr("web.titoli_sezione", "Titles in section")} ${esc(titolo)}"', JS)
        self.assertIn('web.titoli_sezione', JS)

    def test_selettore_consigliati_comunica_categoria_attiva(self):
        pagine = (ROOT / "ui_web" / "pagine.js").read_text(encoding="utf-8")
        self.assertIn('role="group" aria-label="${tr("cons.categories", "Recommendation categories")}"', pagine)
        self.assertIn('data-scheda="${k}" aria-pressed="${k === SCHEDA_CONS}"', pagine)

    def test_selettore_streaming_comunica_sezione_attiva(self):
        pagine = (ROOT / "ui_web" / "pagine.js").read_text(encoding="utf-8")
        self.assertIn('role="group" aria-label="${tr("streaming.tabs", "TV & Streaming sections")}"', pagine)
        self.assertIn('data-st-scheda="${s}" aria-pressed="${s === SCHEDA_ST}"', pagine)

    def test_azioni_controllo_file_identificano_il_file_interessato(self):
        pagine = (ROOT / "ui_web" / "pagine.js").read_text(encoding="utf-8")
        self.assertRegex(pagine, r'aria-label="\$\{tr\("files\.fix_audio_for"[^\n]+?esc\(v\.rel\)\)\}" data-audio=')
        self.assertRegex(pagine, r'aria-label="\$\{tr\("files\.download_subtitles_for"[^\n]+?esc\(v\.rel\)\)\}" data-sub=')

    def test_calendario_uscite_mostra_trenta_giorni_e_sette_colonne(self):
        pagine = (ROOT / "ui_web" / "pagine.js").read_text(encoding="utf-8")
        self.assertIn("Array.from({ length: 30 }", pagine)
        self.assertIn('tr("page.next_30_days", "Next 30 days")', pagine)
        self.assertIn('giorni.reduce((n, g) => n + (perGiorno[iso(g)] || []).filter((x) => !x.extra).length, 0)', pagine)
        self.assertIn(".calendario { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr));", CSS)

    def test_calendario_uscite_espone_date_e_episodi_ai_lettori_di_schermo(self):
        pagine = (ROOT / "ui_web" / "pagine.js").read_text(encoding="utf-8")
        # il giorno si apre con un vero <button> (tastiera: Invio e Spazio li gestisce il browser), con la data
        # letta per intero e il numero di titoli; anche «+N» è un pulsante con la sua etichetta
        self.assertIn('<button class="g-testa" type="button" data-apri-giorno="${iso(g)}" aria-label="${tr("web.open_releases_on"', pagine)
        self.assertIn('<button type="button" class="g-altri" data-apri-giorno="${iso(g)}" aria-label="${tr("web.more_titles_on"', pagine)
        self.assertIn('$$("[data-apri-giorno]").forEach', pagine)   # tutti i pulsanti, non solo il primo
        # ogni titolo nel calendario dice nome, episodio (o «Film») e perché è lì
        self.assertIn('aria-label="${esc(nome)}, ${esc(meta)}${motivo}"', pagine)


    def test_controlli_e_testi_mobile_rispettano_dimensioni_minime(self):
        self.assertIn(".interr { height: 44px; margin-top: 0; }", CSS)
        self.assertIn(".filtri button, .chip-generi button {", CSS)
        self.assertIn("min-height: 40px;", CSS)
        self.assertIn(".riga .fine {", CSS)
        self.assertIn("flex: 1 1 100%;", CSS)
        self.assertIn(".g-titolo, .g-meta", CSS)
        self.assertIn(".g-etichetta { font-size: 11px; }", CSS)

    def test_misurazione_attende_css_effettivamente_applicato(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        stato_css = JS[JS.index("  const statoCss = () => {"):JS.index("  const misura = () => {")]
        script = """
const assert = require("node:assert/strict");
let sheet = null, fondo = "";
const document = { documentElement: {}, querySelector: () => ({ sheet }) };
const getComputedStyle = () => ({ getPropertyValue: () => fondo });
""" + stato_css + """
assert.equal(statoCss().cssApplicato, false);
sheet = { cssRules: [], disabled: false };
assert.equal(statoCss().cssApplicato, false);
sheet.cssRules.push({});
assert.equal(statoCss().css, true);
assert.equal(statoCss().cssApplicato, false);
fondo = "#07070b";
assert.equal(statoCss().cssApplicato, true);
sheet.disabled = true;
assert.equal(statoCss().cssApplicato, false);
"""
        risultato = subprocess.run([node, "-"], input=script, text=True, encoding="utf-8",
                                    capture_output=True, timeout=15)
        self.assertEqual(risultato.returncode, 0, risultato.stderr)

    def test_contenitore_misura_non_avvia_seconda_app(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        avvio = JS[JS.index("function contenitoreMisuraMobile("):JS.index("// App Android: si annota")]
        script = """
const assert = require("node:assert/strict");
let location = {search: "?misura=1&larghezza=412"}, callback, chiamate = [];
const window = {addEventListener: (_, fn) => { callback = fn; }};
window.top = window;
const caricaLinguaWeb = async () => chiamate.push("lingua");
const verificaGeneriBrowser = () => chiamate.push("generi");
const registraServiceWorker = () => chiamate.push("sw");
const vai = () => chiamate.push("vai");
const aggiornaStato = () => chiamate.push("stato");
const menuTelefono = () => {}, proponiHttps = () => {}, preparaSveglia = () => {};
""" + avvio + """
(async () => {
  await callback();
  assert.deepEqual(chiamate, []);
  location.search = "?misura=1";
  await callback();
  assert.deepEqual(chiamate, ["lingua", "generi", "sw", "vai", "stato"]);
  chiamate = [];
  location.search = "?larghezza=412";
  await callback();
  assert.ok(chiamate.includes("vai"));
  chiamate = [];
  location.search = "?misura=1&larghezza=412";
  window.top = {};
  await callback();
  assert.ok(chiamate.includes("vai"));
})().catch(e => { console.error(e); process.exitCode = 1; });
"""
        risultato = subprocess.run([node, "-"], input=script, text=True, encoding="utf-8",
                                    capture_output=True, timeout=15)
        self.assertEqual(risultato.returncode, 0, risultato.stderr)

    def test_timeout_iframe_riporta_fase_e_copia_risultato_pronto(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        predicato = JS[JS.index("function contenitoreMisuraMobile("):JS.index('window.addEventListener("DOMContentLoaded", async () => {', JS.index("function contenitoreMisuraMobile("))]
        contenitore = JS[JS.index("(function verificaResponsive()"):JS.index('  const mutazione = parametri.get("mutazione");', JS.index("(function verificaResponsive()"))] + "})();"
        script = """
const assert = require("node:assert/strict");
let ora = 0, prossimo, avvia, risultato, interno, caricato, docCorrente, erroreLettura = false;
const location = new URL("http://localhost/?misura=1&larghezza=412&altezza=915#/genere/Dramma");
const window = {addEventListener: (_, fn) => { avvia = fn; }};
window.top = window;
Date.now = () => ora;
const setTimeout = fn => { prossimo = fn; };
const documento = {
  readyState: "complete", fonts: {status: "loading"},
  documentElement: {dataset: {misuraFase: "attesa CSS/font"}, clientWidth: 412},
  querySelector: () => null, querySelectorAll: () => [],
  getElementById: () => interno
};
docCorrente = documento;
const document = {
  createElement: tag => tag === "iframe" ? {
    style: {}, addEventListener: (evento, fn) => { if (evento === "load") caricato = fn; },
    get contentDocument() { if (erroreLettura) throw new Error("TOKEN_FITTIZIO"); return docCorrente; }
  } : {},
  body: {appendChild: el => { if (el.id === "misura") risultato = JSON.parse(el.textContent); }}
};
""" + predicato + contenitore + """
avvia();
assert.equal(risultato, undefined);
caricato();
ora = 17000;
prossimo();
assert.equal(risultato.errore, "Misurazione mobile non pronta");
assert.equal(risultato.diagnostica.fase, "attesa CSS/font");
assert.equal(risultato.diagnostica.iframeAccessibile, true);
assert.equal(risultato.diagnostica.iframeCaricato, true);
assert.equal(risultato.diagnostica.css, false);
assert.equal(risultato.diagnostica.appScript, false);
assert.equal(risultato.diagnostica.font, "loading");
assert.equal(risultato.diagnostica.trascorsiMs, 17000);
ora = 0; risultato = undefined;
avvia();
interno = {textContent: JSON.stringify({viewport: {larghezza: 412}})};
ora = 250;
prossimo();
assert.equal(risultato.viewport.larghezza, 412);
ora = 0; risultato = undefined; interno = undefined;
avvia();
interno = {textContent: JSON.stringify({viewport: {larghezza: 412}})};
ora = 17001;
prossimo();
assert.equal(risultato.errore, "Misurazione mobile non pronta");
assert.equal(risultato.diagnostica.trascorsiMs, 17001);
ora = 0; risultato = undefined; interno = undefined; docCorrente = null;
avvia();
ora = 17000; prossimo();
assert.equal(risultato.diagnostica.iframeAccessibile, false);
assert.equal(risultato.diagnostica.iframeCaricato, false);
assert.equal(risultato.diagnostica.erroreLetturaIframe, undefined);
ora = 0; risultato = undefined; erroreLettura = true;
avvia();
ora = 17000; prossimo();
assert.equal(risultato.diagnostica.iframeAccessibile, false);
assert.equal(risultato.diagnostica.erroreLetturaIframe, true);
assert.ok(!JSON.stringify(risultato).includes("TOKEN_FITTIZIO"));
"""
        risultato = subprocess.run([node, "-"], input=script, text=True, encoding="utf-8",
                                    capture_output=True, timeout=15)
        self.assertEqual(risultato.returncode, 0, risultato.stderr)

    def test_misura_non_accetta_layout_stabilizzato_oltre_scadenza(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        inizio = JS.index('  window.addEventListener("DOMContentLoaded", () => {\n    const player = parametri.get("foto_player")')
        attesa = JS[inizio:JS.index("})();", inizio)]
        script = """
const assert = require("node:assert/strict");
let ora = 0, prossimo, avvia, esito, misure = 0, nodo = null;
const parametri = new URLSearchParams("");
const window = {addEventListener: (_, fn) => { avvia = fn; }};
Date.now = () => ora;
const setTimeout = fn => { prossimo = fn; };
const contenuto = {querySelector: () => null, get firstElementChild() { return nodo; }};
const document = {
  documentElement: {dataset: {}}, fonts: {status: "loaded"}, readyState: "complete",
  createElement: () => ({}), body: {appendChild: el => { esito = JSON.parse(el.textContent); }}
};
const statoCss = () => ({cssApplicato: true});
const misura = () => { misure++; };
""" + attesa + """
avvia();
ora = 14900; nodo = {}; prossimo();
assert.equal(document.documentElement.dataset.misuraFase, "attesa stabilizzazione");
ora = 15550; prossimo();
assert.equal(misure, 0);
assert.equal(esito.errore, "Pagina o stile non pronti per la misurazione");
assert.equal(esito.diagnostica.trascorsiMs, 15550);
ora = 0; esito = undefined;
avvia();
ora = 650; prossimo();
assert.equal(misure, 1);
assert.equal(esito, undefined);
"""
        risultato = subprocess.run([node, "-"], input=script, text=True, encoding="utf-8",
                                    capture_output=True, timeout=15)
        self.assertEqual(risultato.returncode, 0, risultato.stderr)

    def test_misurazione_responsive_attiva_solo_con_parametro_e_mutazione(self):
        self.assertIn('parametri.get("misura") !== "1"', JS)
        self.assertIn('mutazione === "raccolta"', JS)
        foto = (ROOT / "prove" / "foto_web.py").read_text(encoding="utf-8")
        # il browser senza finestra non scende sotto 500 px: si misura dentro un riquadro largo esattamente così,
        # e la prova controlla che la larghezza misurata sia davvero quella del telefono
        self.assertIn("misura=1&larghezza={larghezza}&altezza={altezza}", foto)
        self.assertIn('dati["viewport"]["larghezza"] != larghezza', foto)
        self.assertIn('riquadro.style.cssText', JS)
        self.assertIn('else if (nodo && stilePronto())', JS)
        self.assertIn('if (nodo === nodoPronto() && stilePronto()) {', JS)
        self.assertIn('const stilePronto = () => statoCss().cssApplicato', JS)
        self.assertIn('document.fonts.status === "loaded"', JS)
        self.assertIn('}, 650)', JS)
        self.assertIn('Pagina o stile non pronti per la misurazione', JS)
        self.assertIn('setTimeout(misuraQuandoPronta,', JS)
        self.assertIn('Misurazione mobile non pronta', JS)
        self.assertIn('"overflowOrizzontale"', foto)
        self.assertIn('"controlliPiccoli"', foto)
        self.assertIn('"testiPiccoli"', foto)
        self.assertIn("responsive mutazione Raccolta", foto)


if __name__ == "__main__":
    unittest.main(verbosity=2)
