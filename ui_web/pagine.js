/* MyCinema — nuova grafica: tutte le pagine oltre a Home e schede.
   Usa le utilità di app.js (esc, api, avviso, ICONE, immagine, tinta, sfondoApp, contenuto, $, $$). */
"use strict";

const IC = {
  cursori: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h9M18 7h2M4 17h2M11 17h9"/><circle cx="15.5" cy="7" r="2.3"/><circle cx="8.5" cy="17" r="2.3"/></svg>',
  guarda: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="m10 9 5 3-5 3z"/></svg>',
  telefono: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="M11 18.5h2"/></svg>',
  persona: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8" r="4"/><path d="M4 20c1.5-4 4.5-6 8-6s6.5 2 8 6"/></svg>',
  aggiorna: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 4v7h-7"/></svg>',
  cartella: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>',
  piu: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>',
  x: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg>',
  giu: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12M7 10l5 5 5-5M4 19h16"/></svg>',
  annulla: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 14 4 9l5-5"/><path d="M4 9h11a5 5 0 0 1 0 10h-3"/></svg>',
  luna: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/></svg>',
  scopa: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 3 9 13M6 13h8l2 8H4z"/><path d="M8 17v4M12 17v4"/></svg>',
  live: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="2"/><path d="M16.2 7.8a6 6 0 0 1 0 8.4M7.8 16.2a6 6 0 0 1 0-8.4M19 5a10 10 0 0 1 0 14M5 19A10 10 0 0 1 5 5"/></svg>',
  ferma: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>',
  sinc: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12a8 8 0 0 1 14-5.3L20 9"/><path d="M20 4v5h-5"/><path d="M20 12a8 8 0 0 1-14 5.3L4 15"/><path d="M4 20v-5h5"/></svg>',
  wifi: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2 8.8a15 15 0 0 1 20 0M5 12.5a10 10 0 0 1 14 0M8.5 16a5 5 0 0 1 7 0"/><circle cx="12" cy="19.5" r="1"/></svg>',
  confronta: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 3v18M16 3v18M3 8h5M16 16h5"/></svg>',
  occhio: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>',
  copia: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/></svg>',
  disco: '<svg viewBox="0 0 24 24" aria-hidden="true"><ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/></svg>',
  orologio: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>',
  chiave: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="8" cy="15" r="4"/><path d="m11 12 9-9M17 6l3 3M15 8l2 2"/></svg>',
  campana: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 16V11a6 6 0 1 1 12 0v5l2 2H4z"/><path d="M10 21h4"/></svg>',
  cestino: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/></svg>',
  scudo: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3 4 6v6c0 4.5 3.4 8.3 8 9 4.6-.7 8-4.5 8-9V6z"/></svg>',
  github: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 19c-4 1.5-4-2-6-2.5M15 21v-3.5c0-1 .1-1.4-.5-2 2.8-.3 5.5-1.4 5.5-6a4.6 4.6 0 0 0-1.3-3.2 4.2 4.2 0 0 0-.1-3.2s-1.1-.3-3.5 1.3a12 12 0 0 0-6.2 0C6.5 2.8 5.4 3.1 5.4 3.1a4.2 4.2 0 0 0-.1 3.2A4.6 4.6 0 0 0 4 9.5c0 4.6 2.7 5.7 5.5 6-.6.6-.6 1.2-.5 2V21"/></svg>',
};
const TICK = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5 12.5 4.5 4.5L19 7.5"/></svg>';
window.PAGINE_EXTRA = {};
const P = window.PAGINE_EXTRA;
let ROTTA_PAGINA_ATTUALE = "";
let PAGINA_ATTUALE = null;    // funzione che ridisegna la pagina aperta (dopo un lavoro finito)

// ================================================================== utilità comuni
async function pagina(nome, extra = "") { return api(`/api/pagina?nome=${nome}${extra}`); }
function attendi(testo) {
  return `<div class="attesa" style="height:60vh"><div><div class="rotella"></div>${esc(testo)}</div></div>`;
}
function testa(titolo, sotto, azioni = "", occhiello = "") {
  return `<div class="testa-pagina"><div>${occhiello ? `<div class="occhiello">${esc(occhiello)}</div>` : ""}<h1>${esc(titolo)}</h1>
    ${sotto ? `<div class="sottotitolo">${sotto}</div>` : ""}</div>${azioni ? `<div class="azioni">${azioni}</div>` : ""}</div>`;
}
function bp(testo, attr = "", cls = "") { return `<button type="button" class="bp ${cls}" ${attr}>${testo}</button>`; }
function etic(testo, colore = "") { return `<span class="etic ${colore}">${esc(testo)}</span>`; }
function interr(chiave, valore, testo, sotto = "", attr = "data-imposta") {
  return `<label class="opzione"><span class="interr"><input type="checkbox" ${attr}="${esc(chiave)}" ${valore ? "checked" : ""}><i></i></span>
    <span class="testo-op">${esc(testo)}${sotto ? `<small>${sotto}</small>` : ""}</span></label>`;
}
// Opzioni di una pagina: stesso pulsante e stesso riquadro ovunque. In Impostazioni resta solo ciò che vale per tutto il programma.
const OPZIONI_APERTE = new Set();
window.apriOpzioni = (pag) => OPZIONI_APERTE.add(pag);
window.chiudiOpzioni = () => OPZIONI_APERTE.clear();   // cambiando pagina si richiudono: non devono ingombrare la volta dopo
const bOpzioni = (pag, attenzione = false) => `<button type="button" class="bp" data-opzioni="${pag}" aria-expanded="${OPZIONI_APERTE.has(pag)}" aria-controls="opzioni-${pag}">${IC.cursori}${tr("page.options", "Options")}${attenzione ? ' <span class="etic warn">!</span>' : ""}</button>`;
const opzioniPagina = (pag, html) => `<section class="riquadro opzioni-pagina" id="opzioni-${pag}" aria-label="${tr("page.options", "Options")}" ${OPZIONI_APERTE.has(pag) ? "" : "hidden"}>${html}</section>`;
document.addEventListener("click", (ev) => {
  const b = ev.target.closest("[data-opzioni]");
  if (!b) return;
  const pag = b.dataset.opzioni, apre = !OPZIONI_APERTE.has(pag);
  OPZIONI_APERTE[apre ? "add" : "delete"](pag);
  b.setAttribute("aria-expanded", String(apre));
  const el = document.getElementById("opzioni-" + pag);
  if (el) el.hidden = !apre;
});
function segmenti(chiave, valori, valore, attr = "data-segmento", nomi = valori) {
  return `<span class="segmenti" role="group">${valori.map((v, i) => `<button type="button" ${attr}="${esc(chiave)}" data-valore="${esc(v)}" class="${v === valore ? "attivo" : ""}">${esc(nomi[i])}</button>`).join("")}</span>`;
}
// scelta con «Altro…»: un numero di minuti a piacere (es. riposo dopo 45 min)
function sceltaMinuti(o) {
  const altro = !o.valori.includes(o.valore);
  const n = altro ? parseInt(o.valore, 10) || "" : "";
  const seg = segmenti(o.chiave, o.valori, o.valore).replace(/<\/span>$/,
    `<button type="button" data-altro="${esc(o.chiave)}" class="${altro ? "attivo" : ""}">${altro && n ? `${n} min` : "Altro…"}</button></span>`);
  return `<span class="scelta-minuti">${seg}<span class="min-perso" data-per="${esc(o.chiave)}" ${altro ? "" : "hidden"}>
    <input class="campo" type="number" inputmode="numeric" min="${o.personalizzabile.min}" max="${o.personalizzabile.max}" value="${n}" data-minuti="${esc(o.chiave)}" aria-label="${esc(o.testo)}: minuti">
    <span>min</span></span></span>`;
}
function kpi(v, t, spento = false) {
  return `<div class="kpi ${spento ? "spento" : ""}"><b>${esc(v)}</b><span>${esc(t)}</span></div>`;
}
function barre(voci, vuoto = "Ancora niente da mostrare.") {
  if (!voci || !voci.length) return `<div class="mini-vuoto">${esc(vuoto)}</div>`;
  const max = Math.max(...voci.map((v) => v.valore), 1);
  return `<div class="barre">${voci.map((v) => `<div class="b-riga"><span class="n" title="${esc(v.nome)}">${esc(v.nome)}</span>
    <span class="barra-av"><i style="width:${v.valore > 0 ? Math.max(2, Math.round(100 * v.valore / max)) : 0}%"></i></span><span class="v">${esc(v.testo)}</span></div>`).join("")}</div>`;
}
function miniPoster(url, titolo) { return `<span class="mini-poster">${immagine(url, titolo)}</span>`; }

// azione sul programma: errori, conferme e lavori lunghi gestiti qui
async function fai(azione, dati = {}) {
  let r;
  try { r = await api("/api/fai", Object.assign({ azione }, dati)); } catch (e) { avviso(tr("web.action_failed", "Failed: ") + e.message, "errore"); return { ok: false }; }
  if (r.conferma) {
    if (await conferma(r.conferma)) return fai(azione, Object.assign({}, dati, { confermato: true }));
    return r;
  }
  if (r.errore && r.errore !== "account") avviso(r.errore, "errore");
  else if (r.testo) avviso(r.testo);
  if (r.lavoro) {
    visti[r.lavoro] = true;
    seguiLavori();
  }
  return r;
}
function apriModale(titolo, html, larga = false) {
  $("#modale-titolo").textContent = titolo;
  $("#modale-corpo").innerHTML = html;
  $(".modale-scatola").classList.toggle("larga", larga);
  $("#modale").hidden = false;
}
function correggiIdentificazione(tipo, id) {
  apriModale(tr("identificazione.titolo", "Correggi identificazione"), `
    <p class="nota">${esc(tr("identificazione.spiega", "Scegli il titolo corretto. La cronologia di visione resta invariata."))}</p>
    <form id="identificazione-ricerca" role="search">
      <label class="etichetta-campo" for="identificazione-testo">${esc(tr("identificazione.titolo_o_id", "Titolo o ID TMDB"))}</label>
      <input id="identificazione-testo" class="campo" type="search" maxlength="160" autocomplete="off">
      <label class="etichetta-campo" for="identificazione-anno">${esc(tr("identificazione.anno", "Anno (facoltativo)"))}</label>
      <input id="identificazione-anno" class="campo" inputmode="numeric" pattern="[12][0-9]{3}" maxlength="4">
      <button class="bp primario">${esc(tr("identificazione.cerca", "Cerca su TMDB"))}</button>
    </form>
    <p id="identificazione-stato" role="status" aria-live="polite"></p>
    <button id="identificazione-ripristina" type="button" class="bp" hidden>${esc(tr("identificazione.ripristina", "Ripristina una rinomina interrotta"))}</button>
    <ul class="identificazione-risultati" id="identificazione-risultati"></ul>
    <section id="identificazione-anteprima" hidden></section>`, true);
  const form = $("#identificazione-ricerca");
  const campo = $("#identificazione-testo");
  const stato = $("#identificazione-stato");
  const elenco = $("#identificazione-risultati");
  const anteprima = $("#identificazione-anteprima");
  const ripristina = $("#identificazione-ripristina");
  let tentativo = 0, salvando = false;

  ripristina.onclick = async () => {
    const esito = await fai("identificazione_ripristina");
    if (esito.ok) {
      ripristina.hidden = true;
      cerca(campo.value.trim());
    }
  };

  async function salva(voce, firma) {
    if (salvando) return;
    salvando = true;
    const parametri = { tipo, id, tmdb: voce.id };
    if (firma) Object.assign(parametri, { firma, conferma_rinomina: true });
    const r = await fai("correggi_identificazione", parametri);
    salvando = false;
    if (!r.ok) {
      if (firma) ripristina.hidden = false;
      return;
    }
    if (form.isConnected && !$("#modale").hidden) chiudiModale();
    HOME = null;
    HOME_T = 0;
    const corrente = rotta();
    if (corrente.pagina === tipo && corrente.arg === id) await vai({ ridisegna: true });
    avviso(tr("identificazione.salvata", "Identificazione aggiornata"));
  }

  async function mostraAnteprima(voce) {
    if (salvando) return;
    const richiesta = ++tentativo;
    stato.textContent = tr("identificazione.caricamento", "Cerco i risultati…");
    const q = new URLSearchParams({ tipo, id, tmdb: voce.id });
    const r = await pagina("identificazione_anteprima", "&" + q);
    if (richiesta !== tentativo || !form.isConnected) return;
    stato.textContent = r.errore || r.avviso || "";
    if (!r.dettaglio) return;
    form.hidden = true;
    elenco.hidden = true;
    anteprima.hidden = false;
    const dettagli = r.dettaglio;
    anteprima.innerHTML = `
      <h3 id="identificazione-conferma-titolo" tabindex="-1">${esc(dettagli.titolo)}</h3>
      <p>${esc([dettagli.originale, dettagli.anno].filter(Boolean).join(" · "))}</p>
      <p>${esc(dettagli.trama || "")}</p>
      <ul>${(dettagli.stagioni || []).map(s => `<li>${esc(tr("identificazione.stagione", "Season {n} · {count} episodes")
        .replace("{n}", s.n).replace("{count}", s.episodi))}</li>`).join("")}</ul>
      ${r.spostamenti?.length ? `<h4>${esc(tr("identificazione.nomi", "Anteprima file e cartelle"))}</h4>
        <ol class="identificazione-spostamenti">${r.spostamenti.map(([da, a]) => `<li><del>${esc(da)}</del><ins>${esc(a)}</ins></li>`).join("")}</ol>` : ""}
      <div class="identificazione-azioni">
        <button class="bp" id="identificazione-indietro">${esc(tr("identificazione.indietro", "Torna ai risultati"))}</button>
        <button class="bp" id="identificazione-metadati">${esc(tr("identificazione.metadati", "Salva solo i metadati"))}</button>
        ${r.spostamenti?.length ? `<button class="bp primario" id="identificazione-rinomina">${esc(tr("identificazione.rinomina", "Conferma e rinomina"))}</button>` : ""}
      </div>`;
    $("#identificazione-conferma-titolo").focus();
    $("#identificazione-indietro").onclick = () => {
      anteprima.hidden = true;
      form.hidden = false;
      elenco.hidden = false;
      campo.focus();
    };
    $("#identificazione-metadati").onclick = () => salva(voce);
    if (r.spostamenti?.length) $("#identificazione-rinomina").onclick = () => salva(voce, r.firma);
  }

  async function cerca(testo) {
    if (salvando) return;
    const richiesta = ++tentativo;
    stato.textContent = tr("identificazione.caricamento", "Cerco i risultati…");
    elenco.replaceChildren();
    form.hidden = false;
    elenco.hidden = false;
    anteprima.hidden = true;
    const q = new URLSearchParams({ tipo, id });
    if (testo !== undefined) q.set("cerca", testo);
    q.set("anno", $("#identificazione-anno").value.trim());
    try {
      const risultato = await pagina("identificazione", "&" + q);
      if (richiesta !== tentativo || !form.isConnected) return;
      if (testo === undefined && !campo.value) campo.value = risultato.ricerca || "";
      stato.textContent = risultato.errore || (risultato.risultati?.length
        ? "" : tr("identificazione.nessun_risultato", "Nessun risultato. Prova con un altro titolo."));
      ripristina.hidden = !risultato.recupero;
      if (risultato.errore) return;
      for (const voce of risultato.risultati || []) {
        const riga = document.createElement("li");
        const titolo = [voce.titolo, voce.anno].filter(Boolean).join(" · ");
        riga.innerHTML = `${voce.poster ? `<img src="${esc(conChiave(voce.poster))}" alt="" loading="lazy">` : ""}
          <div class="identificazione-info"><strong>${esc(titolo)}</strong>
          ${voce.originale && voce.originale !== voce.titolo ? `<span>${esc(voce.originale)}</span>` : ""}
          <span>TMDB ${esc(voce.id)}</span>
          ${voce.trama ? `<p>${esc(voce.trama)}</p>` : ""}
          <button type="button" class="bp" aria-label="${esc(tr("identificazione.usa_titolo", "Usa {title}").replace("{title}", titolo))}">${esc(tr("identificazione.usa", "Usa questo risultato"))}</button></div>`;
        riga.querySelector("button").onclick = () => mostraAnteprima(voce).catch(() => {
          stato.textContent = tr("identificazione.tmdb_non_risponde", "TMDB non risponde. Riprova più tardi.");
        });
        elenco.appendChild(riga);
      }
    } catch (e) {
      if (richiesta === tentativo && form.isConnected) {
        stato.textContent = tr("identificazione.tmdb_non_risponde", "TMDB non risponde. Riprova più tardi.");
      }
    }
  }
  form.onsubmit = (e) => { e.preventDefault(); cerca(campo.value.trim()); };
  campo.focus();
  cerca();
}

function conferma(testo, si = "Procedi", titolo = "Confermi?") {
  return new Promise((risolvi) => {
    apriModale(titolo, `<p class="nota" style="font-size:14.5px;line-height:1.55;color:var(--testo)">${esc(testo)}</p>
      <div class="piede">${bp(tr("web.annulla", "Cancel"), 'id="c-no"', "fantasma")}${bp(esc(si), 'id="c-si"', "primario")}</div>`);
    let fatto = false;
    window.alChiudereModale = () => { if (!fatto) risolvi(false); };
    $("#c-no").onclick = () => chiudiModale();
    $("#c-si").onclick = () => { fatto = true; chiudiModale(); risolvi(true); };
  });
}
function chiedi(titolo, nota, campi, si = "Salva") {
  return new Promise((risolvi) => {
    apriModale(titolo, `${nota ? `<p class="nota">${nota}</p>` : ""}${campi.map((c, i) => `
      <label class="etichetta-campo" for="ch-${i}">${esc(c.testo)}</label>
      <input class="campo" id="ch-${i}" type="${c.tipo || "text"}" placeholder="${esc(c.esempio || "")}" value="${esc(c.valore || "")}" autocomplete="off">`).join("")}
      <div class="piede">${bp(tr("web.annulla", "Cancel"), 'id="c-no"', "fantasma")}${bp(esc(si), 'id="c-si"', "primario")}</div>`);
    let fatto = false;
    window.alChiudereModale = () => { if (!fatto) risolvi(null); };
    $("#c-no").onclick = () => chiudiModale();
    const ok = () => { fatto = true; const v = campi.map((_, i) => $("#ch-" + i).value); chiudiModale(); risolvi(v); };
    $("#c-si").onclick = ok;
    $$("#modale-corpo .campo").forEach((el) => el.addEventListener("keydown", (e) => { if (e.key === "Enter") ok(); }));
    setTimeout(() => { const f = $("#ch-0"); if (f) f.focus(); }, 60);
  });
}
// caselle e scelte delle impostazioni: salvate subito
document.addEventListener("change", (ev) => {
  const m = ev.target.closest("[data-minuti]");
  if (m) {
    const n = parseInt(m.value, 10);
    if (!(n >= +m.min && n <= +m.max)) { avviso(tr("web.minutes_range_error", "Enter a number of minutes between {min} and {max}").replace("{min}", m.min).replace("{max}", m.max), "errore"); return; }
    fai("imposta", { chiave: m.dataset.minuti, valore: `${n} min` }).then((r) => {
      if (!r.ok) return;
      avviso(tr("web.minutes_saved", "Saved: {count} min").replace("{count}", n));
      const al = $(`[data-altro="${m.dataset.minuti}"]`);
      if (al) al.textContent = `${n} min`;
    });
  }
  const el = ev.target.closest("[data-imposta]");
  if (el) fai("imposta", { chiave: el.dataset.imposta, valore: el.checked }).then((r) => { if (r.ok) { avviso(tr("raccolta.saved", "Saved")); if (el.dataset.imposta === "consigli_altro") P.consigliati(); if (el.dataset.imposta === "ntfy_attivo" && ancoraQui("impostazioni")) P.impostazioni("notifiche"); } });
});
document.addEventListener("click", (ev) => {
  const s = ev.target.closest("[data-segmento]");
  const al = ev.target.closest("[data-altro]");
  if (al) {
    $$(`[data-segmento="${al.dataset.altro}"]`).forEach((b) => b.classList.remove("attivo"));
    al.classList.add("attivo");
    const box = $(`.min-perso[data-per="${al.dataset.altro}"]`);
    if (box) { box.hidden = false; $("input", box).focus(); }
  }
  if (s) {
    $$(`[data-altro="${s.dataset.segmento}"]`).forEach((b) => { b.classList.remove("attivo"); b.textContent = tr("web.other", "Other…"); });
    $$(`.min-perso[data-per="${s.dataset.segmento}"]`).forEach((b) => { b.hidden = true; });
    $$(`[data-segmento="${s.dataset.segmento}"]`).forEach((b) => b.classList.toggle("attivo", b === s));
    fai("imposta", { chiave: s.dataset.segmento, valore: s.dataset.valore }).then((r) => { if (r.ok) avviso(tr("raccolta.saved", "Saved")); });
  }
  const u = ev.target.closest("[data-url]");
  if (u) { ev.preventDefault(); apriUrl(u.dataset.url); }
  const c = ev.target.closest("[data-apri-cartella]");
  if (c) fai("apri_cartella", { percorso: c.dataset.apriCartella });
});

// ================================================================== lavori in sottofondo
let timerLavori = null, visti = {};
async function seguiLavori() {
  clearTimeout(timerLavori);
  let r;
  try { r = await pagina("lavori"); } catch (e) { timerLavori = setTimeout(seguiLavori, 4000); return; }
  const box = $("#lavori");
  const attivi = r.lavori.filter((l) => l.attivo);
  // aggiorno i riquadri che ci sono già (niente lampeggi), aggiungo i nuovi, tolgo quelli finiti da un po'
  const presenti = new Set();
  for (const l of r.lavori) {
    if (l.silenzioso) continue;   // partito da solo aprendo una pagina: niente riquadro
    presenti.add(l.chiave);
    let el = box.querySelector(`[data-lavoro="${CSS.escape(l.chiave)}"]`);
    if (!el) { el = document.createElement("div"); el.dataset.lavoro = l.chiave; box.appendChild(el); }
    const stato = l.attivo ? "attivo" : l.esito;
    const html = `<div class="lt">${l.attivo ? '<span class="rotella"></span>' : (l.esito === "ok" ? ICONE.ok : ICONE.errore)}<span>${esc(l.titolo)}</span></div>
      <div class="ls">${esc(l.testo)}</div>${l.attivo && l.frazione != null ? '<div class="barra-av"><i></i></div>' : ""}`;
    if (el.dataset.stato !== stato || el.dataset.testo !== l.testo || !!el.querySelector(".barra-av") !== (l.attivo && l.frazione != null)) {
      el.className = "lavoro " + (l.attivo ? "" : l.esito);
      el.dataset.stato = stato; el.dataset.testo = l.testo;
      el.innerHTML = html;
    }
    const barra = el.querySelector(".barra-av i");
    if (barra) barra.style.width = Math.round(l.frazione * 100) + "%";
  }
  $$("[data-lavoro]", box).forEach((el) => { if (!presenti.has(el.dataset.lavoro)) el.remove(); });
  // un lavoro appena finito: ridisegno la pagina aperta
  for (const l of r.lavori) {
    if (!l.attivo && visti[l.chiave] === true && PAGINA_ATTUALE) {
      if (rotta().pagina === "impostazioni" && l.chiave === "backup") aggiornaEsitoBackup();
      else if (rotta().pagina === "uscite" && l.chiave === "uscite_extra") P.uscite(true);
      else if (rotta().pagina === "impostazioni") { if (!l.silenzioso) P.impostazioni(rotta().arg || "generale"); }
      else if (location.hash === ROTTA_PAGINA_ATTUALE) PAGINA_ATTUALE();
    }
    visti[l.chiave] = l.attivo;
  }
  timerLavori = setTimeout(seguiLavori, attivi.length ? 1200 : (r.lavori.length ? 4000 : 15000));
}
window.seguiLavori = seguiLavori;
function apri(fn) {   // registra il ridisegno della pagina e la disegna
  ROTTA_PAGINA_ATTUALE = location.hash;
  PAGINA_ATTUALE = fn;
  return fn();
}
function ancoraQui(nome) { return rotta().pagina === nome; }

// ================================================================== home: avvisi
window.avvisiHome = async function () {
  let d;
  try { d = await pagina("avvisi"); } catch (e) { return; }
  const el = $("#avvisi-home");
  if (!el) return;
  const parti = [];
  for (const s of d.sonno || []) {
    parti.push(`<div class="avviso-home sonno"><span class="ic-riga">${IC.luna}</span><div class="corpo">
      ${s.ripristinato ? `<b>${tr("page.sonno_ripristinato", "You fell asleep on {device}").replace("{device}", esc(s.dispositivo))}</b>${tr("page.sonno_pausa", ": I paused and rewound {title} to {position}").replace("{title}", esc(s.titolo)).replace("{position}", esc(s.punto))}`
        : `<b>${tr("page.sonno_domanda", "Did you fall asleep on {device}?").replace("{device}", esc(s.dispositivo))}</b> ${tr("page.sonno_ripresa", "You were at {title} ({position})").replace("{title}", esc(s.titolo)).replace("{position}", esc(s.punto))}`}
      ${s.avanti.length ? `<small>${s.ripristinato ? tr("page.non_risultano_visti", "None marked as watched") : tr("page.poi_avanti_da_solo", "It kept playing afterwards")}: ${esc(s.avanti.join(", "))}</small>` : ""}</div>
      ${s.ripristinato ? "" : bp(tr("page.torna_dove_eri", "Resume where you left off"), `data-sonno-torna="${s.quando}"`, "primario")}
      ${bp(s.ripristinato ? "OK" : tr("page.ignora", "Dismiss"), `data-sonno-ignora="${s.quando}"`, "fantasma")}</div>`);
  }
  if (d.esito_riavvio) {
    const e = d.esito_riavvio;
    parti.push(`<div class="avviso-home${e.ok ? "" : " live"}"><span class="ic-riga">${e.ok ? ICONE.spunta : ICONE.errore}</span><div class="corpo"><b>${esc(e.testo)}</b></div>
      ${bp(tr("web.ok", "OK"), "data-esito-letto", "fantasma")}</div>`);
  }
  for (const x of (d.in_onda || []).filter((v) => v.sessione !== "mc:" + (typeof Ascolto === "undefined" ? "" : Ascolto.id()))) {
    parti.push(`<div class="avviso-home live"><span class="ic-riga">${IC.live}</span><div class="corpo">
      <b>${tr("page.in_riproduzione_su", "Playing on {device}").replace("{device}", esc(x.dove))}</b>: ${esc(x.titolo)}<small data-minuto="${esc(x.sessione + "|" + x.titolo)}">${tr("page.al_minuto", "at minute {minute}").replace("{minute}", x.minuto)}</small></div>
      ${bp(tr("page.sposta_su", "Move to…"), `data-sposta="${esc(x.sessione)}" data-titolo="${esc(x.titolo)}"`)}</div>`);
  }
  tieniFermo(() => { el.innerHTML = parti.join(""); });
  $$("[data-sonno-torna]", el).forEach((b) => b.onclick = () => fai("sonno_torna", { quando: +b.dataset.sonnoTorna }).then(() => avvisiHome()));
  $$("[data-sonno-ignora]", el).forEach((b) => b.onclick = () => fai("sonno_ignora", { quando: +b.dataset.sonnoIgnora }).then(() => avvisiHome()));
  $$("[data-sposta]", el).forEach((b) => b.onclick = () => spostaSu(b.dataset.sposta, b.dataset.titolo));
  $$("[data-esito-letto]", el).forEach((b) => b.onclick = () => fai("esito_riavvio_letto").then(() => avvisiHome()));
};
/** Il riquadro «In riproduzione su…» segue il video: restava al minuto di quando si era aperta la Home. */
window.avvisiSeguono = function (voci) {
  const el = $("#avvisi-home");
  if (!el) return;
  // di quello che si guarda su questo schermo non serve dirlo qui
  voci = voci.filter((v) => v.sessione !== "mc:" + (typeof Ascolto === "undefined" ? "" : Ascolto.id()));
  const chiave = (v) => (v.sessione || "") + "|" + v.titolo, righe = $$("[data-minuto]", el);
  if (righe.map((r) => r.dataset.minuto).sort().join("\n") !== voci.map(chiave).sort().join("\n")) { avvisiHome(); return; }   // cominciato, finito o un altro episodio
  righe.forEach((r) => {
    const testo = tr("page.al_minuto", "at minute {minute}").replace("{minute}", Math.floor((voci.find((v) => chiave(v) === r.dataset.minuto).pos || 0) / 60));
    if (r.textContent !== testo) r.textContent = testo;
  });
};
async function spostaSu(sessione, titolo) {
  const o = await pagina("streaming_ora");
  const v = (o.visione || []).find((x) => x.sessione === sessione);
  const altri = v ? v.altri : [];
  apriModale(tr("page.sposta_su", "Move to…"), `<p class="nota">${tr("page.sposta_stesso_punto", "{title}: playback resumes from the same position.").replace("{title}", esc(titolo))}</p>` + (altri.length ? altri.map((d) => `
    <button type="button" class="dispositivo" data-a="${esc(d.sessione)}"><span class="ic">${ICONE.tv}</span><span><b>${esc(d.nome)}</b></span></button>`).join("")
    : `<div class="vuoto" style="padding:20px 0">${tr("page.open_app_device", "Open CineFresh on the other device (TV or phone) and try again.")}</div>`));
  $$("#modale-corpo [data-a]").forEach((b) => b.onclick = async () => {
    chiudiModale();
    const r = await fai("sposta", { da: sessione, a: b.dataset.a });
    if (r.ok) avviso(tr("page.spostato", "Moved"));
  });
}
function finestraPulizia(p) {
  let gruppo = null;
  const righe = p.voci.map((v, i) => {
    let titoloGruppo = "";
    if (v.gruppo !== gruppo) { gruppo = v.gruppo; titoloGruppo = `<div class="gruppo-titolo">${esc(gruppo)}</div>`; }
    return titoloGruppo + `<label class="spunta"><input type="checkbox" data-i="${i}" ${v.sicuro ? "checked" : ""}>
      <span class="corpo">${esc(v.titolo)}${v.sicuro ? "" : `<small class="warn">${esc(v.fonte)}</small>`}</span><span class="etic dim">${esc(v.peso)}</span></label>`;
  }).join("");
  apriModale(tr("page.gia_visti_cancello", "Already watched: delete them?"), `<p class="nota">${tr("page.gia_visti_descrizione", "The checked items are finished. Check the others yourself; they remain marked as watched.")}</p><div>${righe}</div>
    <div class="piede"><label class="opzione" style="border:0;padding:0;margin-right:auto"><span class="interr"><input type="checkbox" id="pul-cestino" ${p.cestino ? "checked" : ""}><i></i></span>
      <span class="testo-op">${tr("page.cestino_recuperabile", "In Recycle Bin (can be restored)")}</span></label>
      ${bp(tr("page.tienili_non_chiedere", "Keep them"), 'id="pul-tieni"', "fantasma")}${bp(tr("page.cancella", "Delete"), 'id="pul-canc"', "primario")}</div>`, true);
  const scelti = () => $$("#modale-corpo input[data-i]").filter((c) => c.checked).map((c) => p.voci[+c.dataset.i]);
  const conta = () => {
    const s = scelti();
    const byte = s.reduce((a, v) => a + v.byte, 0);
    $("#pul-canc").textContent = `${tr("page.cancella", "Delete")} ${s.length} (${byte >= 1073741824 ? (byte / 1073741824).toFixed(1) + " GB" : Math.round(byte / 1048576) + " MB"})`;
    $("#pul-canc").disabled = !s.length;
  };
  $$("#modale-corpo input[data-i]").forEach((c) => c.addEventListener("change", conta));
  conta();
  $("#pul-tieni").onclick = async () => {
    const s = scelti();
    await fai("pulizia_tieni", { percorsi: (s.length ? s : p.voci).map((v) => v.percorso) });
    chiudiModale(); if (PAGINA_ATTUALE) PAGINA_ATTUALE();
  };
  $("#pul-canc").onclick = async () => {
    const s = scelti(), cestino = $("#pul-cestino").checked;
    chiudiModale();
    if (!cestino && !(await conferma(tr("page.delete_permanently_confirm", "Permanently delete {count} files without using the Recycle Bin? They cannot be recovered.").replace("{count}", s.length), tr("page.cancella", "Delete")))) return;
    await fai("pulizia_cancella", { percorsi: s.map((v) => v.percorso), cestino });
  };
}

// L'elenco di quello che la pulizia automatica sta per cancellare: si può solo salvare qualcosa, il resto va da sé.
function finestraInPartenza(voci) {
  apriModale(tr("settings.leaving"), `<p class="nota">${tr("settings.leaving_note")}</p>
    <div>${voci.map((v, i) => `<label class="spunta"><input type="checkbox" data-parte="${i}"><span class="corpo">${esc(v.titolo)}</span><span class="etic dim">${esc(v.peso)}</span></label>`).join("")}</div>
    <div class="piede">${bp(tr("settings.leaving_all"), 'id="parte-tutti"', "fantasma")}${bp(tr("settings.leaving_keep"), 'id="parte-tieni" disabled', "primario")}</div>`, true);
  const scelti = () => $$("#modale-corpo input[data-parte]").filter((c) => c.checked).map((c) => voci[+c.dataset.parte].percorso);
  const tieni = async (percorsi) => { chiudiModale(); const r = await fai("pulizia_tieni", { percorsi }); if (r.ok) avviso(tr("settings.leaving_kept")); if (PAGINA_ATTUALE) PAGINA_ATTUALE(); };
  $$("#modale-corpo input[data-parte]").forEach((c) => c.addEventListener("change", () => { $("#parte-tieni").disabled = !scelti().length; }));
  $("#parte-tieni").onclick = () => tieni(scelti());
  $("#parte-tutti").onclick = () => tieni(voci.map((v) => v.percorso));
}
// Nothing is ticked beforehand: deleting needs a choice, title by title.
// Quelli andati avanti da soli arrivano già spuntati: di solito la risposta è una sola per tutti.
function finestraRecuperati(voci, daSoli = false) {
  apriModale(daSoli ? tr("settings.alone_title") : tr("settings.recovered_title", "Recovered titles: delete them?"), `<p class="nota">${daSoli ? tr("settings.alone_note") : tr("settings.recovered_note", "Tick the ones to choose for. Deleted ones go away with the next automatic cleanup, with its usual checks; kept ones are never asked again.")}</p>
    <div>${voci.map((v, i) => `<label class="spunta"><input type="checkbox" data-rec="${i}" ${daSoli ? "checked" : ""}><span class="corpo">${esc(v.titolo)}</span><span class="etic dim">${esc(v.peso)}</span></label>`).join("")}</div>
    <div class="piede">${bp(daSoli ? tr("settings.alone_yes") : tr("page.cancella", "Delete"), `id="rec-canc" ${daSoli ? "" : "disabled"}`, daSoli ? "fantasma" : "primario")}${bp(daSoli ? tr("settings.alone_no") : tr("page.tienili_non_chiedere", "Keep them"), `id="rec-tieni" ${daSoli ? "" : "disabled"}`, daSoli ? "primario" : "fantasma")}</div>`, true);
  const scelti = () => $$("#modale-corpo input[data-rec]").filter((c) => c.checked).map((c) => voci[+c.dataset.rec].percorso);
  $$("#modale-corpo input[data-rec]").forEach((c) => c.addEventListener("change", () => { $("#rec-tieni").disabled = $("#rec-canc").disabled = !scelti().length; }));
  const decidi = async (cancella) => {
    const percorsi = scelti();
    chiudiModale();
    await fai("pulizia_decidi", { percorsi, cancella });
    if (PAGINA_ATTUALE) PAGINA_ATTUALE();
  };
  $("#rec-tieni").onclick = () => decidi(false);
  $("#rec-canc").onclick = () => decidi(true);
}

// Solo sul PC: una voce alla volta, con l'identità mostrata rimandata tale e quale al programma.
// Titoli con uno storico contraddittorio (vengono dalle versioni che leggevano anche un altro programma): decide chi guarda.
function finestraRecuperoStorico() {
  const titolo = tr("settings.history_recovery", "Recupera visioni");
  const campo = (id, label, attrs) => `<label class="etichetta-campo" for="${id}">${esc(label)}</label><input class="campo" id="${id}" ${attrs} required>`;
  apriModale(titolo, `<p class="nota">${esc(tr("settings.history_recovery_desc"))}</p>
    <form id="recupero-storico-form">
      ${campo("recupero-titolo", tr("settings.history_recovery_title"), 'type="text" maxlength="160" autocomplete="off"')}
      ${campo("recupero-anno", tr("settings.history_recovery_year"), 'inputmode="numeric" pattern="[12][0-9]{3}" maxlength="4"')}
      ${campo("recupero-stagione", tr("settings.history_recovery_season"), 'type="number" min="1" max="500" step="1" value="1"')}
      ${campo("recupero-dal", tr("settings.history_recovery_first"), 'type="number" min="1" max="10000" step="1" value="1"')}
      ${campo("recupero-al", tr("settings.history_recovery_last"), 'type="number" min="1" max="10000" step="1"')}
      <div class="piede"><button type="button" class="bp fantasma" data-chiudi>${esc(tr("web.annulla","Cancel"))}</button>
        <button id="b-recupero-anteprima" class="bp primario">${esc(tr("settings.history_recovery_preview"))}</button></div>
    </form>`, true);
  const form = $("#recupero-storico-form"), b = $("#b-recupero-anteprima");
  form.onsubmit = async ev => {
    ev.preventDefault();
    if (b.disabled || !form.reportValidity()) return;
    b.disabled = true;
    const c = {titolo: $("#recupero-titolo").value.trim(), anno: $("#recupero-anno").value.trim(),
      stagione: Number($("#recupero-stagione").value), dal: Number($("#recupero-dal").value), al: Number($("#recupero-al").value)};
    const r = await fai("recupero_storico_anteprima", c);
    b.disabled = false;
    if (!r.ok || !form.isConnected || $("#modale").hidden) return;
    const lista = (chiave, voci) => `<p class="nota"><b>${esc(tr(chiave).replace("{count}", voci.length))}</b>${voci.length ? ": " + esc(voci.join(", ")) : ""}</p>`;
    apriModale(titolo, `<h3>${esc(r.nome)}</h3><p class="nota">${esc(r.titolo_catalogo)} · TMDB #${esc(r.tmdb)}</p>
      ${lista("settings.history_recovery_add", r.da_aggiungere)}
      ${lista("settings.history_recovery_existing", r.gia_visti)}
      ${lista("settings.history_recovery_reset", r.reset_da_rispettare)}
      <p class="nota">${esc(tr("settings.history_recovery_safety"))}</p>
      <div class="piede"><button type="button" class="bp fantasma" data-chiudi>${esc(tr("web.annulla","Cancel"))}</button>
        <button id="b-recupero-riprova" type="button" class="bp">${esc(tr("settings.history_recovery_preview"))}</button>
        ${r.da_aggiungere.length ? `<button id="b-recupero-conferma" type="button" class="bp primario">${esc(tr("settings.history_recovery_confirm"))}</button>` : ""}</div>`, true);
    $("#b-recupero-riprova").onclick = finestraRecuperoStorico;
    const salva = $("#b-recupero-conferma");
    if (salva) salva.onclick = async () => {
      if (salva.disabled) return;
      salva.disabled = true;
      const esito = await fai("recupero_storico_conferma", {token:r.token, conferma:true});
      if (!esito.ok) return;
      if (salva.isConnected && !$("#modale").hidden) chiudiModale();
      HOME = null; HOME_T = 0;
      avviso(tr("settings.history_recovery_done").replace("{count}", esito.aggiunti));
      if (ancoraQui("impostazioni")) await P.impostazioni("backup");
    };
  };
}
function finestraConflitto(v) {
  apriModale(tr("settings.history_review", "History review"), `<p class="nota">${esc(tr("settings.history_review_list", "It is not certain that these were watched."))}</p>
    <ul class="elenco-conflitto">${v.voci.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
    <div class="piede">${bp(esc(tr("settings.history_review_unwatched", "I haven't watched them")), 'data-conflitto="da_vedere"')}${bp(esc(tr("settings.history_review_keep", "I have watched them")), 'data-conflitto="storico"', "primario")}</div>`, true);
  const bottoni = $$("[data-conflitto]");
  bottoni.forEach((b) => b.onclick = async () => {
    bottoni.forEach((x) => { x.disabled = true; });
    const r = await fai("verifica_storico", { conferma: true, revisione: v.revisione, contesto: v.contesto, scelta: b.dataset.conflitto });
    chiudiModale();
    if (r.ok) avviso(tr("settings.history_review_done", "History settled"));
    P.impostazioni("backup");
  });
}
async function finestraQuarantena() {
  const r = await fai("quarantena_elenco");
  if (!r.ok) return;
  const buone = r.voci.filter((v) => v.verificata);
  const righe = r.voci.map((v, i) => `<div class="opzione" style="cursor:default;align-items:center;flex-wrap:wrap"><span class="testo-op" style="overflow-wrap:anywhere">${esc(v.verificata ? v.origine : v.cartella)}<small>${v.verificata ? esc(v.peso + (v.giorni == null ? "" : " · " + (v.giorni > 1 ? tr("settings.quarantine_goes", "deleted by itself in {n} days").replace("{n}", v.giorni) : tr("settings.quarantine_goes_soon", "deleted by itself within a day")))) : esc(tr("settings.quarantine_unverified", "Item cannot be verified: no operation allowed"))}</small></span>
    ${v.verificata ? bp(esc(tr("settings.quarantine_restore", "Restore")), `data-quarantena="ripristina" data-i="${i}"`, "piccolo") + bp(esc(tr("settings.quarantine_delete", "Delete permanently")), `data-quarantena="elimina" data-i="${i}"`, "piccolo") : ""}</div>`).join("");
  apriModale(tr("settings.quarantine_manage", "Manage quarantine"), `<p class="nota">${esc(tr("settings.quarantine_total", "Verified space used: {size}").replace("{size}", r.totale))}</p>
    ${buone.length > 1 ? `<div class="azioni" style="margin:0 0 10px">${bp(esc(tr("settings.quarantine_empty_all", "Empty all ({size})").replace("{size}", r.totale)), 'id="b-quarantena-tutto"')}</div>` : ""}
    <div id="quarantena-voci">${righe || `<div class="vuoto" style="padding:20px 0">${esc(tr("settings.quarantine_empty", "Quarantine is empty."))}</div>`}</div>`, true);
  if ($("#b-quarantena-tutto")) $("#b-quarantena-tutto").onclick = async () => {
    const domanda = tr("settings.quarantine_empty_confirm", "Permanently delete all {count} videos in quarantine ({size})? They cannot be recovered.").replace("{count}", buone.length).replace("{size}", r.totale);
    if (await conferma(domanda, tr("settings.quarantine_delete", "Delete permanently"))) {
      const esito = await fai("quarantena_svuota", { conferma: true, voci: buone.map(({ cartella, origine, identita }) => ({ cartella, origine, identita })) });
      if (esito.ok) avviso(tr("settings.quarantine_deleted", "Space freed: {size}").replace("{size}", esito.liberati) + (esito.rimasti ? " · " + tr("settings.quarantine_left", "{count} not deleted: in use or changed").replace("{count}", esito.rimasti) : ""));
    }
    await finestraQuarantena();
  };
  $$("#quarantena-voci [data-quarantena]").forEach((b) => b.onclick = async () => {
    const v = r.voci[+b.dataset.i], elimina = b.dataset.quarantena === "elimina";
    const domanda = elimina ? tr("settings.quarantine_delete_confirm", "Permanently delete {file}? It cannot be recovered.") : tr("settings.quarantine_restore_confirm", "Restore {file}?");
    if (await conferma(domanda.replace("{file}", () => v.origine), elimina ? tr("settings.quarantine_delete", "Delete permanently") : tr("settings.quarantine_restore", "Restore"))) {
      const esito = await fai("quarantena_voce", { operazione: b.dataset.quarantena, conferma: true, cartella: v.cartella, origine: v.origine, identita: v.identita });
      if (esito.ok) avviso(elimina ? tr("settings.quarantine_deleted", "Space freed: {size}").replace("{size}", esito.liberati) : tr("settings.quarantine_restored", "Video restored"));
    }
    await finestraQuarantena();
  });
}

// ================================================================== Coda
// Si prepara qui; a film finito, su qualunque dispositivo, MyCinema propone quello dopo.
P.coda = () => apri(async () => {
  if (!ancoraQui("coda")) return;
  const d = await pagina("coda");
  if (!ancoraQui("coda")) return;
  const ids = d.voci.map((v) => v.id);
  sfondoApp((d.voci[0] || {}).poster);
  const freccia = (i, di, nome) => bp(di < 0 ? "↑" : "↓", `data-sposta="${i},${di}" aria-label="${nome}: ${esc(d.voci[i].titolo)}" title="${nome}" ${i + di < 0 || i + di >= ids.length ? "disabled" : ""}`, "piccolo");
  contenuto.innerHTML = `<div class="pagina pagina-std pagina-coda">${testa(tr("menu.coda", "Queue"), tr("queue.desc"), bp(IC.piu + tr("queue.add_movies", "Add movies"), 'id="coda-aggiungi"', "primario") + (ids.length ? bp(ICONE.play + tr("web.watch", "Watch"), 'id="coda-guarda"') + bp(ICONE.m_tv + tr("web.watch_on", "Watch on…"), 'id="coda-su"') + bp(tr("queue.clear", "Empty the queue"), 'id="coda-svuota"') : "") + bOpzioni("coda"), tr("menu.guarda", "Watch"))}
    ${opzioniPagina("coda", interr("coda-suggerimenti", d.suggerimenti === true, tr("queue.suggest"), tr("queue.suggest_desc"), "id"))}
    ${ids.length ? `<div class="righe">${d.voci.map((v, i) => `<div class="riga">
      <span class="conta-coda">${i + 1}</span><a class="mini-poster" style="width:54px" href="#/film/${encodeURIComponent(v.id)}" aria-label="${esc(v.titolo)}">${immagine(v.poster, v.titolo)}</a>
      <div class="corpo"><div class="t"><a class="link-titolo" href="#/film/${encodeURIComponent(v.id)}">${esc(v.titolo)}</a></div><div class="s">${esc(v.anno)}${v.visto ? " · " + tr("web.watched_lower", "watched") : ""}</div></div>
      <div class="fine">${freccia(i, -1, tr("queue.up", "Move up"))}${freccia(i, 1, tr("queue.down", "Move down"))}${bp(IC.x, `data-via="${i}" aria-label="${tr("web.togli", "Remove")}: ${esc(v.titolo)}" title="${tr("web.togli", "Remove")}"`, "piccolo pericolo")}</div></div>`).join("")}</div>`
      : `<div class="vuoto"><h2>${tr("queue.empty", "The queue is empty")}</h2>${tr("queue.empty_desc")}</div>`}
  </div>`;
  const cambia = async (corpo, fuoco) => { const r = await fai("coda", corpo); if (r.ok) { await P.coda(); if (fuoco) $(fuoco)?.focus({ preventScroll: true }); } };
  $$("[data-sposta]").forEach((b) => b.onclick = () => {
    const [i, di] = b.dataset.sposta.split(",").map(Number), nuovo = [...ids];
    [nuovo[i], nuovo[i + di]] = [nuovo[i + di], nuovo[i]];
    cambia({ cosa: "ordina", film: nuovo }, `[data-sposta="${i + di},${di}"]:not(:disabled), [data-sposta="${i + di},${-di}"]`);
  });
  $$("[data-via]").forEach((b) => b.onclick = () => cambia({ cosa: "togli", film: ids[+b.dataset.via] }));
  const suggerimenti = $("#coda-suggerimenti");
  suggerimenti.onchange = async () => {
    const valore = suggerimenti.checked;
    suggerimenti.disabled = true;
    try {
      const r = await fai("coda", { cosa: "suggerimenti", valore });
      if (r.ok) d.suggerimenti = valore;
    } finally {
      suggerimenti.checked = d.suggerimenti === true;
      suggerimenti.disabled = false;
    }
  };
  $("#coda-aggiungi").onclick = () => aggiungiAllaCoda(new Set(ids));
  if (!ids.length) return;
  $("#coda-guarda").onclick = () => apriPlayer({ film: ids[0] }, d.voci[0].titolo, null);
  $("#coda-su").onclick = () => guardaSu({ film: ids[0] }, d.voci[0].titolo);
  $("#coda-svuota").onclick = () => cambia({ cosa: "svuota" });
});
async function aggiungiAllaCoda(dentro) {
  const h = await api("/api/home");
  const film = (h.film || []).slice().sort((a, b) => a.titolo.localeCompare(b.titolo));
  apriModale(tr("queue.add_movies", "Add movies"), `<input type="search" class="campo" id="coda-cerca" autocomplete="off" placeholder="${tr("queue.find", "Find a movie")}" aria-label="${tr("queue.find", "Find a movie")}"><div class="righe coda-scelta" id="coda-scelta"></div>`);
  const disegna = () => {
    const q = $("#coda-cerca").value.trim().toLowerCase();
    const trovati = film.filter((f) => !q || f.titolo.toLowerCase().includes(q)).sort((a, b) => a.visto - b.visto).slice(0, 60);
    $("#coda-scelta").innerHTML = trovati.map((f) => `<button type="button" class="riga" data-metti="${esc(f.id)}" aria-pressed="${dentro.has(f.id)}"><span class="mini-poster">${immagine(f.poster, f.titolo)}</span><span class="corpo"><span class="t">${esc(f.titolo)}</span><span class="s">${esc(f.anno)}${f.visto ? " · " + tr("web.watched_lower", "watched") : ""}</span></span><span class="fine">${dentro.has(f.id) ? TICK : IC.piu}</span></button>`).join("") || `<p class="spiega">${tr("queue.not_found", "No movie with this name on the PC.")}</p>`;
    $$("[data-metti]").forEach((b) => b.onclick = async () => {
      const id = b.dataset.metti, c = dentro.has(id);
      const r = await fai("coda", { cosa: c ? "togli" : "aggiungi", film: id });
      if (!r.ok) return;
      if (c) dentro.delete(id); else dentro.add(id);
      b.setAttribute("aria-pressed", String(!c));
      $(".fine", b).innerHTML = c ? IC.piu : TICK;
      if (rotta().pagina === "coda") P.coda();
    });
  };
  $("#coda-cerca").oninput = disegna;
  disegna();
}

// ================================================================== Da recuperare
P.da_recuperare = () => apri(async () => {
  if (!ancoraQui("da_recuperare")) return;
  const d = await pagina("da_recuperare");
  if (!ancoraQui("da_recuperare")) return;
  sfondoApp((d.voci[0] || {}).poster);
  contenuto.innerHTML = `<div class="pagina pagina-std pagina-recuperare">${testa(tr("menu.da_recuperare", "Da recuperare"), tr("page.da_recuperare_desc", "Quello che vuoi procurarti. Quando arriva lo tolgo da solo."), bOpzioni("da_recuperare"), tr("menu.scopri", "Scopri"))}
    ${opzioniPagina("da_recuperare", interr("recupera_nuovi", d.nuovi, tr("settings.recupera_nuovi"), tr("settings.recupera_desc")))}
    ${d.voci.length ? `<div class="righe">${d.voci.map((v, i) => `<div class="riga${v.tmdb ? " riga-apribile" : ""}" style="padding:14px 16px;align-items:flex-start"${v.tmdb ? ` data-apri-scheda="${linkTitolo(v.tipo_tmdb, v.tmdb)}"` : ""}>
      ${v.tmdb ? `<a class="mini-poster" style="width:70px" href="${linkTitolo(v.tipo_tmdb, v.tmdb)}" aria-label="${tr("web.open_title_for", "Open the title {title}").replace("{title}", esc(v.nome))}">${immagine(v.poster, v.nome)}</a>`
        : `<span class="mini-poster" style="width:70px">${immagine(v.poster, v.nome)}</span>`}
      <div class="corpo"><div class="t" style="font-size:16px">${v.tmdb ? `<a class="link-titolo" href="${linkTitolo(v.tipo_tmdb, v.tmdb)}">${esc(v.nome)}</a>` : esc(v.nome)}</div><div class="s">${esc(v.sotto)}</div>
        ${v.episodi.length ? `<div class="lista-ep">${v.episodi.map((e) => `<span>${esc(e.testo)}${e.esce ? `<small>${tr("web.airs_on", "airs {date}").replace("{date}", esc(e.esce))}</small>` : ""}</span>`).join("")}</div>` : ""}
      ${v.trama && !v.episodi.length ? `<details class="recupero-trama s"><summary><span>${esc(v.trama)}</span></summary></details>` : ""}
        <div class="dove" data-dove="${i}"></div></div>
      <div class="fine">${v.tmdb ? bp(ICONE.trailer + tr("web.trailer", "Trailer"), `data-trailer="${i}" hidden`) : (v.url ? bp(tr("web.scheda", "Scheda"), `data-url="${esc(v.url)}"`) : "")}
        ${bp(IC.x + tr("web.togli", "Remove"), `data-togli="${i}"`, "pericolo")}</div></div>`).join("")}</div>`
      : `<div class="vuoto"><h2>${tr("page.lista_vuota", "La lista è vuota")}</h2>${tr("page.lista_vuota_desc", "Nella scheda di una serie premi «+ Mancanti» sugli episodi che non hai, oppure «+ Da vedere» nei Consigliati.")}</div>`}
  </div>`;
  // tutta la riga apre la scheda; pulsanti, link e «Dove guardarlo» fanno la loro azione
  $$("[data-apri-scheda]").forEach((r) => r.addEventListener("click", (ev) => {
    if (ev.target.closest("a, button, details, .dove")) return;
    location.hash = r.dataset.apriScheda;
  }));
  $$("[data-togli]").forEach((b) => b.onclick = async () => {
    const v = d.voci[+b.dataset.togli];
    await fai("lista_togli", { ids: v.ids });
    avviso(tr("web.removed_from_list", "{title} removed from the list").replace("{title}", v.nome));
    P.da_recuperare();
  });
  d.voci.forEach((v, i) => { if (v.tmdb) extraRiga(v.tipo_tmdb, v.tmdb, $(`[data-dove="${i}"]`), $(`[data-trailer="${i}"]`)); });
});
// «Dove guardarlo» e trailer: al massimo 3 richieste insieme. Con «Altri consigli» arrivano molti titoli in un
// colpo e, tutte insieme, le richieste a TMDB rallentavano anche le copertine (che a volte non arrivavano).
const CODA_EXTRA = { attive: 0, attesa: [] };
function inCodaExtra(fn) {
  return new Promise((ok) => {
    const parti = async () => {
      CODA_EXTRA.attive++;
      try { ok(await fn()); } catch (e) { ok(null); } finally {
        CODA_EXTRA.attive--;
        const prossimo = CODA_EXTRA.attesa.shift();
        if (prossimo) prossimo();
      }
    };
    if (CODA_EXTRA.attive < 3) parti(); else CODA_EXTRA.attesa.push(parti);
  });
}
async function extraRiga(tipo, id, dove, trailer) {
  try {
    // la riga potrebbe non essere più nella pagina quando arriva il suo turno: allora non serve chiedere
    const x = await inCodaExtra(() => ((dove && !dove.isConnected) ? null : api(`/api/extra?tipo=${tipo}&id=${id}`)));
    if (!x) return;
    if (x.trailer && trailer) { trailer.hidden = false; trailer.onclick = () => apriUrl(x.trailer); }
    if (dove && x.dove) {
      const s = [...(x.dove.abbonamento || []), ...(x.dove.gratis || [])].slice(0, 5);
      const servizi = s.map((n) => `<span class="servizio">${esc(n)}</span>`).join("");
      const titolo = tr("web.dove_guardarlo", "Where to watch");
      dove.innerHTML = !s.length ? "" : dove.closest(".pagina-recuperare")
        ? `<details class="recupero-piattaforme"><summary>${titolo} (${s.length})</summary><div class="recupero-servizi">${servizi}</div></details>`
        : `<span>${titolo}</span>${servizi}`;
    }
  } catch (e) { /* facoltativo */ }
}

// ================================================================== Uscite
// finestra di un giorno: le tue serie, poi pochi consigli (i più adatti a te), con «Altri consigli»
async function giornoUscite(data, mie, conConsigli, giaDisponibili = null) {
  const g = new Date(data + "T12:00");
  const titolo = g.toLocaleDateString(LINGUA_WEB === "en" ? "en-US" : "it-IT", { weekday: "long", day: "numeric", month: "long" });
  const consigli = giaDisponibili ? [...giaDisponibili] : [];
  let pagina = giaDisponibili ? 1 : 0, altri = conConsigli;
  const rigaMia = (x) => `<a class="riga" href="#/serie/${encodeURIComponent(x.id)}" data-chiudi>${miniPoster(x.poster, x.serie)}
      <div class="corpo"><div class="t">${esc(x.serie)} <span class="ep-cod">${sxey(x.st, x.ep)}</span></div><div class="s">${esc(x.titolo || "Titolo non ancora annunciato")}</div></div></a>`;
  const codice = (x) => x.tipo === "film" ? tr("page.movie_in_cinemas", "Movie in cinemas") : (x.st && x.ep ? sxey(x.st, x.ep) + (x.nuova ? (x.st === 1 ? " · " + tr("page.new_series", "new show") : " · " + tr("page.new_season", "new season")) : "") : "");
  const rigaConsiglio = (x, i) => `<div class="riga">${miniPoster(x.poster, x.titolo)}
      <div class="corpo"><div class="t"><a href="${esc(x.link)}" data-chiudi>${esc(x.titolo)}</a> <span class="ep-cod">${esc(codice(x))}</span></div>
        <div class="s">${esc(x.motivo === "Consigliata per te" ? tr("page.recommended_for_you", "Recommended for you") : x.motivo === "Popolare" ? tr("page.popular", "Popular") : x.motivo)}${x.voto ? ` · ★ ${esc(x.voto)}` : ""}</div></div>
      <div class="fine">${x.in_lista ? '<span class="etic ok">' + tr("page.in_lista", "In lista") + '</span>' : bp(IC.piu + tr("menu.da_recuperare", "Da recuperare"), `data-g-lista="${i}"`, "piccolo primario")}</div></div>`;
  const disegna = () => {
    apriModale(titolo.charAt(0).toUpperCase() + titolo.slice(1), `
      <div class="gruppo-titolo">${tr("page.my_series", "Your shows")}</div>
      <div class="righe righe-uscite-giorno">${mie.length ? mie.map(rigaMia).join("") : `<div class="mini-vuoto">${tr("page.no_episodes_for_series", "No episodes from your shows.")}</div>`}</div>
      ${conConsigli ? `<div class="gruppo-titolo" style="margin-top:18px">${tr("page.releases_suggestions", "Upcoming recommendations")}</div>
        <div class="righe righe-uscite-giorno">${consigli.length ? consigli.map(rigaConsiglio).join("") : `<div class="mini-vuoto">${pagina ? tr("page.nessun_altro_titolo_uscita", "Nessun altro titolo in uscita questo giorno.") : tr("web.cerco", "Cerco…")}</div>`}</div>
        ${altri && pagina ? `<div class="piede">${bp(IC.aggiorna + tr("page.altri_consigli", "Altri consigli"), 'id="g-altri"')}</div>` : ""}` : ""}`, true);
    $$("[data-g-lista]").forEach((b) => b.onclick = async () => {
      const x = consigli[+b.dataset.gLista];
      await fai("lista_aggiungi", { voci: [x.voce] });
      x.in_lista = true; b.outerHTML = '<span class="etic ok">' + tr("page.in_lista", "In list") + '</span>';
      avviso(tr("web.title_added_to_catchup", "{title} added to “To Catch Up”").replace("{title}", x.titolo));
    });
    const a = $("#g-altri");
    if (a) a.onclick = () => { a.disabled = true; a.textContent = tr("web.searching", "Searching…"); carica(); };
  };
  const carica = async () => {
    pagina += 1;
    try {
      const r = await pagina_api("uscite_giorno", `&data=${data}&pagina=${pagina}&gia=${consigli.map((x) => x.tmdb).join(",")}`);
      consigli.push(...(r.voci || []));
      altri = r.altri && (r.voci || []).length > 0 || (pagina === 1 && r.altri);
    } catch (e) { altri = false; }
    if (!$("#modale").hidden) disegna();
  };
  disegna();
  if (conConsigli && !giaDisponibili) await carica();
}
function pagina_api(nome, extra) { return pagina(nome, extra); }
let firmaUscite = null, HTML_USCITE = "";
let richiestaUscite = 0;
let USCITE_PRIMA = null;   // ultimi dati ricevuti: riaprendo il calendario si vedono subito, poi si aggiornano
P.uscite = (silenziosa = false) => apri(async () => {
  if (!ancoraQui("uscite")) return;
  const richiesta = ++richiestaUscite, valida = () => ancoraQui("uscite") && richiesta === richiestaUscite;
  clearTimeout(window.timerPagina);
  const aggiorna = async (sulPosto) => {
    const locali = pagina("uscite");
    // I consigli non trattengono le tue serie: se tardano arrivano dopo, nelle loro caselle.
    // «inViaggio»: la risposta sta arrivando, un altro controllo periodico la scarterebbe.
    const noti = USCITE_PRIMA && !USCITE_PRIMA[1].inViaggio ? USCITE_PRIMA[1] : null;
    const consigli = pagina("uscite_extra").catch(() => noti || { attivo: false });
    const d = await locali;
    const pronti = await Promise.race([consigli, new Promise((ok) => setTimeout(() => ok(null), 200))]);
    if (!valida()) return;
    disegnaUscite(d, pronti || { ...(noti || { attivo: true, tmdb: true, pronta: false }), inViaggio: true }, sulPosto);
    if (pronti) return;
    const dopo = consigli.then((ex) => { if (valida()) disegnaUscite(d, ex, true); });
    if (silenziosa) await dopo;
  };
  if (silenziosa) return aggiorna(true);
  // La pagina è pronta appena si vede: chi naviga rimette subito focus e posizione, senza rubarli più tardi.
  if (USCITE_PRIMA) { disegnaUscite(...USCITE_PRIMA, false); aggiorna(true).catch(() => {}); return; }
  contenuto.innerHTML = attesaUscite();
  await aggiorna(false);
});
const attesaUscite = () => `<div class="pagina pagina-std">${testa(tr("menu.uscite", "Upcoming"), "", "", tr("menu.scopri", "Discover"))}${attendi(tr("page.controllo_uscite", "Controllo le uscite delle tue serie…"))}</div>`;
// Dal telefono alla finestra larga cambia quante locandine entrano in una casella.
window.matchMedia("(max-width: 640px)").addEventListener?.("change", () => { if (ancoraQui("uscite") && USCITE_PRIMA) disegnaUscite(...USCITE_PRIMA, true); });
function disegnaUscite(d, ex, silenziosa) {
  clearTimeout(window.timerPagina);
  const oggi = new Date(); oggi.setHours(0, 0, 0, 0);
  // PC: una locandina grande per giorno (7 colonne: due affiancate sarebbero minuscole); telefono: due in fila
  const perCasella = window.matchMedia("(max-width: 640px)").matches ? 2 : 1;
  const inAttesa = !d.senza_cartella && (!d.pronta || (ex.attivo && ex.tmdb && !ex.pronta && !ex.inViaggio));
  // A pagina aperta il giorno cambia a mezzanotte, anche se dal PC non arriva niente di nuovo.
  const domani = new Date(oggi); domani.setDate(domani.getDate() + 1);
  window.timerPagina = setTimeout(() => P.uscite(true), inAttesa ? 1000 : domani - new Date() + 2000);
  if (d.pronta) USCITE_PRIMA = [d, ex];
  const firma = JSON.stringify([d, ex, oggi.getTime(), perCasella]);
  if (silenziosa && firma === firmaUscite && $(".pagina-uscite")) return;
  firmaUscite = firma;
  const scrollPrima = contenuto.scrollTop;
  const calendarioPrima = $(".calendario")?.scrollLeft || 0;
  const az = bp(IC.aggiorna + tr("web.aggiorna", "Aggiorna"), 'id="b-agg"') + bOpzioni("uscite");
  const scelte = opzioniPagina("uscite", `<label class="opzione"><span class="interr"><input type="checkbox" data-imposta="uscite_extra" id="sw-extra" ${ex.attivo ? "checked" : ""}><i></i></span>
      <span class="testo-op">${tr("page.extra_toggle", "Recommended upcoming titles")}<small>${tr("page.extra_tooltip", "Also show upcoming shows and movies you don’t have: recommended for you, popular and in cinemas")}</small></span></label>`);
  const extra = ex.attivo && ex.pronta ? ex.voci : [];
  if (d.senza_cartella) return paginaSenzaCartella(tr("menu.uscite", "Upcoming"));
  if (!d.pronta) { contenuto.innerHTML = attesaUscite(); return; }
  // calendario dei prossimi 30 giorni
  const giorni = Array.from({ length: 30 }, (_, k) => { const g = new Date(oggi); g.setDate(g.getDate() + k); return g; });
  const iso = (g) => `${g.getFullYear()}-${String(g.getMonth() + 1).padStart(2, "0")}-${String(g.getDate()).padStart(2, "0")}`;
  const locale = document.documentElement.lang === "en" ? "en-US" : "it-IT";
  const nomiG = giorni.slice(0, 7).map(g => g.toLocaleDateString(locale, { weekday: "short" }));
  // I giorni si contano dal calendario di chi guarda: il PC può avere un altro fuso o essere fermo a ieri.
  for (const x of d.arrivo) x.giorni = x.iso ? Math.round((new Date(x.iso + "T12:00") - oggi) / 864e5 - .5) : null;
  const inArrivo = d.arrivo.filter((x) => x.giorni == null || x.giorni >= 0);
  const perGiorno = {};
  for (const x of [...(d.oggi || []), ...inArrivo]) if (x.iso) (perGiorno[x.iso] = perGiorno[x.iso] || []).push(x);
  for (const x of extra) (perGiorno[x.iso] = perGiorno[x.iso] || []).push(Object.assign({ extra: true }, x));
  for (const k in perGiorno) perGiorno[k].sort((a, b) => (a.extra ? 1 : 0) - (b.extra ? 1 : 0));
  const codice = (x) => x.tipo === "film" ? tr("web.film", "Movie") : (x.st && x.ep ? sxey(x.st, x.ep) : tr("page.nuovo", "New"));
  const vocCal = (x) => {
    const nome = x.extra ? x.titolo : x.serie;
    const meta = x.extra ? codice(x) : sxey(x.st, x.ep);
    const etichetta = x.extra
      ? (x.motivo === "Consigliata per te" ? tr("page.per_te", "For you") : x.tipo === "film" ? tr("page.al_cinema", "In cinemas") : tr("page.popolare", "Popular")) : "";
    const motivo = x.extra ? `, ${etichetta}` : "";
    const link = x.extra ? x.link : `#/serie/${encodeURIComponent(x.id)}`;
    return `<a href="${esc(link)}" class="g-voce${x.extra ? " g-extra" : ""}"
        title="${esc(nome)} · ${esc(meta)}${motivo}" aria-label="${esc(nome)}, ${esc(meta)}${motivo}">
        <span class="g-poster">${immagine(x.poster, nome)}</span>${etichetta ? `<span class="g-etichetta">${esc(etichetta)}</span>` : ""}
        <span class="g-titolo">${esc(nome)}</span><span class="g-meta">${esc(meta)}</span></a>`;
  };
  const calendario = `<div class="calendario">${giorni.map((g, k) => {
    const voci = perGiorno[iso(g)] || [];
    return `<div class="giorno ${k === 0 ? "oggi" : ""} ${voci.some((x) => !x.extra) ? "pieno" : ""}${!voci.length ? " libero" : voci.length === 1 ? " singolo" : ""}">
      <button class="g-testa" type="button" data-apri-giorno="${iso(g)}" aria-label="${tr("web.open_releases_on", "Open releases for {date}, {count} titles").replace("{date}", g.toLocaleDateString(document.documentElement.lang === "en" ? "en-US" : "it-IT", { weekday: "long", day: "numeric", month: "long" })).replace("{count}", voci.length)}">
        <span>${k === 0 ? tr("stats.today", "Today") : k === 1 ? tr("page.tomorrow", "Tomorrow") : g.toLocaleDateString(document.documentElement.lang === "en" ? "en-US" : "it-IT", { weekday: "short" })}</span><b>${g.getDate()}${g.getDate() === 1 ? ` <small>${g.toLocaleDateString(locale, { month: "short" })}</small>` : ""}</b></button>
      <div class="g-voci">${voci.slice(0, perCasella).map(vocCal).join("")}${voci.length > perCasella ? `<button type="button" class="g-altri" data-apri-giorno="${iso(g)}" aria-label="${tr("web.more_titles_on", "More {count} titles on day {day}").replace("{count}", voci.length - perCasella).replace("{day}", g.getDate())}">+${voci.length - perCasella}</button>` : ""}</div></div>`;
  }).join("")}</div>`;
  // in arrivo, per gruppi
  const gruppi = [[tr("page.oggi", "Today"), (x) => x.giorni === 0], [tr("page.domani", "Tomorrow"), (x) => x.giorni === 1], [tr("page.questa_settimana", "This week"), (x) => x.giorni > 1 && x.giorni <= 7],
    [tr("page.piu_avanti", "Later"), (x) => x.giorni > 7], [tr("page.data_da_definire", "Date to be announced"), (x) => x.giorni == null]];
  const riga = (x) => `<a class="riga uscita" href="#/serie/${encodeURIComponent(x.id)}">
      <span class="uscita-data"><b>${x.giorno ?? "?"}</b><small>${esc(x.mese || "")}</small></span>${miniPoster(x.poster, x.serie)}
      <div class="corpo"><div class="t">${esc(x.serie)} <span class="ep-cod">${sxey(x.st, x.ep)}</span></div><div class="s">${esc(x.titolo || "Titolo non ancora annunciato")}</div></div>
      <div class="fine">${x.giorni != null ? `<span class="conto">${x.giorni === 0 ? tr("stats.today", "Today") : x.giorni === 1 ? tr("page.tomorrow", "Tomorrow") : tr("page.in_days", "in {count} days").replace("{count}", x.giorni)}</span>` : ""}</div></a>`;
  const arrivo = gruppi.map(([t, f]) => { const v = inArrivo.filter(f); return v.length ? `<div class="gruppo-titolo">${t}<span class="etic">${v.length}</span></div><div class="righe">${v.map(riga).join("")}</div>` : ""; }).join("");
  // usciti e non li hai: schede grandi
  const usciti = d.recenti.map((x, i) => `<article class="uscito">
      <a href="#/serie/${encodeURIComponent(x.id)}" class="u-img">${immagine(x.sfondo || x.poster, x.serie)}<span class="u-quando">${esc(x.quando)}</span></a>
      <div class="u-corpo"><div class="t">${esc(x.serie)} <span class="ep-cod">${sxey(x.st, x.ep)}</span></div><div class="s">${esc(x.titolo)}</div>
        <div class="u-az">${x.in_lista ? bp(TICK + tr("web.in_list", "In list"), "disabled", "piccolo") : bp(IC.piu + tr("web.to_catch_up", "To catch up"), `data-rec="${i}"`, "piccolo primario")}</div></div></article>`).join("");
  const statiVisione = {non_iniziata: tr("calendar.not_started", "Not started"), in_visione: tr("calendar.in_progress", "In progress"),
    in_pari: tr("calendar.caught_up", "Caught up"), completata: tr("calendar.completed", "Completed")};
  const percento = (x) => x.totale ? Math.min(100, Math.round(100 * x.visti / x.totale)) : 0;
  const mini = (v) => `<div class="mini-fila">${v.map(x => `<a class="mini-serie" href="#/serie/${encodeURIComponent(x.id)}">${miniPoster(x.poster, x.titolo)}
    <span class="mini-serie-info"><b>${esc(x.titolo)}</b><small>${esc([statiVisione[x.visione], x.prossima && x.prossima >= iso(oggi) ? tr("calendar.next_on", "next on {date}").replace("{date}", new Date(x.prossima + "T12:00").toLocaleDateString(locale, { day: "numeric", month: "short" })) : "", x.produzione === "cancellata" ? nomeProduzione(x.produzione) : ""].filter(Boolean).join(" · "))}</small>
    <span class="barra-vista" role="progressbar" aria-label="${esc(statiVisione[x.visione] || "")}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${percento(x)}"><i style="width:${percento(x)}%"></i></span>
    <small>${x.visti || 0}${x.totale ? "/" + x.totale : ""} ${(x.totale || x.visti) === 1 ? tr("web.watched_lower", "watched") : tr("web.watched_lower_many", "watched")}</small></span></a>`).join("")}</div>`;
  // Per stato della serie; dentro, prima quelle che stai guardando. Chi ha una data vicina viene prima.
  const ordineVisione = ["in_visione", "in_pari", "non_iniziata", "completata"];
  const gruppiStato = [["in_corso"], ["attesa"], ["preparazione"], ["conclusa", "cancellata"], [""]].map((codici) => {
    const v = (d.serie_stato || []).filter((x) => codici.includes(x.produzione || "")).sort((a, b) =>
      (a.prossima || "9999").localeCompare(b.prossima || "9999") || ordineVisione.indexOf(a.visione) - ordineVisione.indexOf(b.visione) || a.titolo.localeCompare(b.titolo));
    return v.length ? `<div class="gruppo-stato" data-stato="${codici[0]}"><div class="gruppo-titolo">${nomeProduzione(codici[0]) || tr("web.series_status_unknown", "Status not available")}<span class="etic">${v.length}</span></div>${mini(v)}</div>` : "";
  }).join("");
  const prima = d.mancanti_prima || [];
  const conta = (n) => etic(n === 1 ? tr("page.episode_from_your_shows", "1 episode from your shows") : tr("page.episodes_from_your_shows", "{count} episodes from your shows").replace("{count}", n), n ? "info" : "dim");
  sfondoApp(((inArrivo[0] || d.recenti[0]) || {}).poster);
  const html = `<div class="pagina pagina-std pagina-uscite">${testa(tr("menu.uscite", "Upcoming"), tr("page.uscite_desc", "Upcoming episodes and what you’re missing."), az, tr("menu.scopri", "Discover"))}${scelte}
    <section class="riquadro"><div class="r-testa"><h3>${tr("page.next_30_days", "Next 30 days")}</h3>${conta(giorni.reduce((n, g) => n + (perGiorno[iso(g)] || []).filter((x) => !x.extra).length, 0))}${extra.length ? etic(tr("page.extra_to_discover", "{count} to discover").replace("{count}", extra.length), "") : ""}</div>
      ${ex.attivo && !ex.tmdb ? `<div class="mini-vuoto">${tr("page.tmdb_key_for_extra", "To see upcoming titles you don’t have, add a TMDB key in Settings.")}</div>` : ""}
      ${ex.attivo && ex.tmdb && !ex.pronta ? `<div class="mini-vuoto">${tr("page.searching_extra", "Looking for upcoming shows and movies you might like…")}</div>` : ""}
      ${calendario}${extra.length ? `<div class="leggenda-cal"><span class="g-mia"></span>${tr("page.my_series", "Your shows")} <b class="g-legenda-tag">${tr("page.for_you", "For you")}</b>${tr("menu.consigliati", "Recommended")} <b class="g-legenda-tag">${tr("page.popular", "Popular")}</b>${tr("page.other_series", "Other shows")} <b class="g-legenda-tag">${tr("page.al_cinema", "In cinemas")}</b>${tr("menu.film", "Movies")}</div>` : ""}</section>
    ${extra.length ? `<section class="riquadro"><div class="r-testa"><h3>${tr("page.discover_upcoming", "Discover upcoming titles")}</h3>${etic(tr("page.you_dont_have_them", "You don’t have these"), "")}</div>
      <p class="spiega" style="margin:4px 0 14px">${tr("page.upcoming_explanation", "Shows coming soon (recommended first based on what you watch) and movies arriving in cinemas.")}</p>
      <div class="fila fila-dentro"><div class="scorri">${extra.map((x, i) => `<div class="card card-online">
        <a href="${esc(x.link)}" class="card-link"><div class="imm">${immagine(x.poster, x.titolo)}<span class="badge ${x.motivo === "Consigliata per te" ? "nuovo" : ""}">${esc(x.motivo)}</span>${x.voto ? `<span class="voto-angolo">★ ${esc(x.voto)}</span>` : ""}</div>
        <div class="titolo">${esc(x.titolo)}</div></a>
        <div class="sotto">${esc(new Date(x.iso + "T12:00").toLocaleDateString(document.documentElement.lang === "en" ? "en-US" : "it-IT", { day: "numeric", month: "short" }))} · ${esc(x.tipo === "film" ? tr("page.al_cinema", "In cinemas") : (x.nuova ? (x.st === 1 ? tr("page.new_series", "New show") : `${tr("page.new_season", "New season")} ${x.st}`) : codice(x)))}</div>
        ${x.in_lista ? `<span class="badge visto">${tr("page.in_lista", "In list")}</span>` : `<button type="button" class="b b-vetro b-piccolo" data-extra-lista="${i}">${IC.piu}${tr("page.to_catch_up", "To catch up")}</button>`}</div>`).join("")}</div></div></section>` : ""}
    ${d.recenti.length ? `<section class="riquadro"><div class="r-testa"><h3>${tr("page.released_missing", "Released but not in your library")}</h3>${etic(tr("page.last_30_days", "last 30 days"), "bad")}
        <div class="azioni">${d.recenti.some((x) => !x.in_lista) ? bp(IC.piu + tr("page.add_all_to_catchup", "Add all to To Catch Up"), 'id="b-rec-tutti"', "piccolo") : ""}</div></div>
        <div class="usciti">${usciti}</div></section>`
      : `<section class="riquadro"><div class="r-testa"><h3>${tr("page.released_missing", "Released but not in your library")}</h3>${prima.length ? etic(tr("page.last_30_days", "last 30 days"), "") : etic(tr("page.up_to_date", "up to date"), "ok")}</div><div class="mini-vuoto">${prima.length ? tr("page.recent_released_owned", "You have every episode released in the last 30 days.") : tr("page.all_released_watched", "Nothing here: you have all released episodes of your shows.")}</div></section>`}
    ${prima.length ? `<section class="riquadro" id="mancanti-prima"><div class="r-testa"><h3>${tr("page.older_missing", "Older missing episodes")}</h3>${etic(String(prima.reduce((n, x) => n + x.n, 0)), "dim")}</div>
      <div class="mancanti">${prima.map((x) => `<a class="mancante" href="#/serie/${encodeURIComponent(x.id)}" aria-label="${esc(x.titolo)}, ${tr("calendar.missing_n", "{count} episodes missing").replace("{count}", x.n)}">
        <span class="mancante-foto">${immagine(x.poster, x.titolo)}<b>−${x.n}</b>${x.usciti ? `<span class="mancante-quanti"><small>${x.hai}/${x.usciti}</small><span class="barra-vista"><i style="width:${Math.min(100, Math.round(100 * x.hai / x.usciti))}%"></i></span></span>` : ""}</span>
        <span class="mancante-nome">${esc(x.titolo)}</span>${x.stagioni ? `<small>${tr("calendar.missing_seasons", "Seasons {list}").replace("{list}", esc(x.stagioni))}</small>` : ""}</a>`).join("")}</div></section>` : ""}
    <section class="riquadro"><div class="r-testa"><h3>${tr("page.coming_up", "Coming up")}</h3>${conta(inArrivo.length)}</div>
      ${arrivo || `<div class="mini-vuoto">${tr("page.no_announced_episodes", "No announced episodes for your shows.")}</div>`}</section>
    ${(d.serie_stato || []).length ? `<section class="riquadro"><h3>${tr("page.show_status", "Your shows’ status")}</h3>${gruppiStato}</section>` : ""}
  </div>`;
  const attuale = $(".pagina-uscite");
  if (silenziosa && attuale) {
    // Stesse caselle e stesse copertine: cambia solo ciò che è diverso, senza lampeggi e senza perdere il focus.
    const modello = (testo) => { const t = document.createElement("template"); t.innerHTML = testo; return t.content.firstElementChild; };
    unisciNodo(attuale, modello(HTML_USCITE), modello(html));
    contenuto.scrollTo({top: scrollPrima, behavior: "instant"});
    $(".calendario")?.scrollTo({left: calendarioPrima, behavior: "instant"});
  } else contenuto.innerHTML = html;
  HTML_USCITE = html;
  $("#sw-extra").onchange = () => setTimeout(() => P.uscite(true), 300);
  const apriGiorno = (data) => giornoUscite(data, (perGiorno[data] || []).filter((x) => !x.extra),
    ex.attivo && ex.tmdb, ex.pronta ? (perGiorno[data] || []).filter(x => x.extra) : null);
  $$("[data-apri-giorno]").forEach((b) => {
    b.onclick = () => apriGiorno(b.dataset.apriGiorno);
  });
  $$("[data-extra-lista]").forEach((b) => b.onclick = async () => {
    const x = extra[+b.dataset.extraLista];
    await fai("lista_aggiungi", { voci: [x.voce] });
    x.in_lista = true; b.outerHTML = `<span class="badge visto">${tr("page.in_lista", "In list")}</span>`;
    avviso(tr("web.aggiunto_lista", "{title} added to “To Catch Up”").replace("{title}", x.titolo));
  });
  $("#b-agg").onclick = async () => { await fai("aggiorna_libreria"); avviso(tr("web.refresh_library_releases", "Refreshing the library and releases")); HOME = null; P.uscite(true); };
  $$("[data-rec]").forEach((b) => b.onclick = async () => {
    const x = d.recenti[+b.dataset.rec];
    await fai("lista_aggiungi", { voci: [x.voce] });
    x.in_lista = true; b.outerHTML = bp(TICK + tr("web.in_list", "In list"), "disabled", "piccolo");
    avviso(tr("web.added_episode_to_catchup", "{title} {episode} added to To Catch Up").replace("{title}", x.serie).replace("{episode}", sxey(x.st, x.ep)));
  });
  const tutti = $("#b-rec-tutti");
  if (tutti) tutti.onclick = async () => {
    const r = await fai("lista_aggiungi", { voci: d.recenti.filter((x) => !x.in_lista).map((x) => x.voce) });
    avviso(tr("web.episodes_added_to_catchup", "{count} episodes added to To Catch Up").replace("{count}", r.n || 0)); P.uscite(true);
  };
}
function paginaSenzaCartella(titolo) {
  contenuto.innerHTML = `<div class="pagina pagina-std">${testa(titolo, "")}
    <div class="vuoto"><h2>${tr("web.choose_media_folder_title", "Choose your movies and TV folder")}</h2>${tr("web.choose_media_folder_description", "CineFresh recognises shows, seasons and episodes even when filenames are messy.")}<br><br>
    ${bp(IC.cartella + tr("web.choose_folder", "Choose folder…"), 'id="b-cart"', "primario")}</div></div>`;
  $("#b-cart").onclick = async () => { const r = await fai("cartella_media"); if (r.ok) { HOME = null; avviso(tr("web.folder_selected_reading", "Folder selected: reading the library")); vai(); } };
}

// ================================================================== Consigliati
let SCHEDA_CONS = "serie";
const CONS = { ordine: "per_te", genere: "", inizio: {} };   // inizio: da quale consiglio parte la pagina, per scheda
const PER_PAGINA = 12;
function perche(c) {
  if (c.motivo) return c.motivo === "tendenza" ? tr("cons.trending", "Popular this week") : tr("cons.top_rated", "Among the top rated");
  if (!c.perche.length) {
    const lib = c.perche_libreria || [];
    return lib.length ? tr("cons.simile_a", "Similar to {titles}, which you have in your library").replace("{titles}", lib.join(", ")) : "";
  }
  if (c.perche_generi) return tr("cons.come_le_tue", "Like yours: {genres}").replace("{genres}", c.perche.join(", "));
  const nomi = c.perche.slice(0, 2);
  return tr("cons.perche_visto", "Because you watched {titles}{others}").replace("{titles}", nomi.join(", ")).replace("{others}", c.perche.length > 2 ? " and others" : "");
}
function ordinaConsigli(voci) {
  const v = [...voci];
  if (CONS.ordine === "voto") v.sort((a, b) => (b.voto || 0) - (a.voto || 0));
  else if (CONS.ordine === "recenti") v.sort((a, b) => String(b.anno || "").localeCompare(String(a.anno || "")));
  return v;   // «Per te»: l'ordine del PC, già alternato fra titoli diversi
}
function schedaConsiglio(c, i, gruppo) {
  return `<article class="consiglio" data-chiave="${esc(c.chiave)}">
      <button type="button" class="scarta" data-scarta="${gruppo}-${i}" aria-label="${tr("cons.non_interessa", "Not interested")}: ${esc(c.titolo)}" title="${tr("cons.non_interessa", "Not interested")}">${IC.x}</button>
      ${c.tmdb ? `<a class="imm" href="${linkTitolo(c.tipo_tmdb, c.tmdb)}" aria-label="${tr("web.open_title", "Open {title}").replace("{title}", esc(c.titolo))}">` : '<div class="imm">'}${immagine(c.poster, c.titolo)}${c.tmdb ? "</a>" : "</div>"}
      <div class="corpo"><h3>${c.tmdb ? `<a href="${linkTitolo(c.tipo_tmdb, c.tmdb)}">${esc(c.titolo)}</a>` : esc(c.titolo)}</h3>
        <div class="meta">${c.voto ? `<span class="voto">★ ${esc(c.voto)}</span>` : ""}${c.anno ? `<span>${esc(c.anno)}</span>` : ""}${c.generi.length ? `<span>${esc(c.generi.slice(0, 2).join(" · "))}</span>` : ""}${c.stato ? `<span>${esc(c.stato)}</span>` : ""}</div>
        ${perche(c) ? `<div class="perche">${esc(perche(c))}</div>` : ""}
        <div class="tr">${esc(c.trama)}</div>
        <div class="dove" data-dove="${gruppo}-${i}"></div>
        <div class="az">${c.in_lista ? bp(TICK + tr("cons.in_lista", "In list"), "disabled") : bp(IC.piu + tr("cons.da_recuperare", "To catch up"), `data-lista="${gruppo}-${i}"`, "primario")}
          ${c.tmdb ? bp(ICONE.trailer + tr("cons.trailer", "Trailer"), `data-trailer="${gruppo}-${i}" hidden`) : (c.url ? bp(tr("cons.scheda", "Details"), `data-url="${esc(c.url)}"`) : "")}</div>
      </div></article>`;
}
P.consigliati = () => apri(async () => {
  if (!ancoraQui("consigliati")) return;
  const d = await pagina("consigliati");
  if (!ancoraQui("consigliati")) return;
  const az = bp(IC.aggiorna + tr("cons.altri_consigli", "More suggestions"), 'id="b-altri"') + bOpzioni("consigliati");
  const avvisoTmdb = d.tmdb ? "" : `<div class="avviso-home" style="margin-bottom:18px"><span class="ic-riga">${IC.chiave}</span>
      <div class="corpo"><b>${tr("cons.senza_chiave", "Without a TMDB key, recommendations are limited to TV shows and are in English.")}</b><small>${tr("cons.senza_chiave_desc", "With a free key: movies, TV shows and anime, relevant recommendations, all in Italian.")}</small></div>
      ${bp(tr("cons.metti_italiano", "Switch everything to Italian…"), 'id="b-tmdb"', "primario")}</div>`;
  if (d.senza_cartella) {
    contenuto.innerHTML = `<div class="pagina pagina-std">${testa(tr("menu.consigliati", "Recommendations"), tr("cons.sceltibase", "Chosen based on what you watch."), "", tr("menu.scopri", "Discover"))}<div class="vuoto"><h2>${tr("start.folder", "Movies and shows folder")}</h2>${tr("start.needed_first", "Choose it first: recommendations start from your library.")}<br><br><a class="b b-primario" href="#/inizio">${tr("start.open", "Open")}</a></div></div>`;
    return;
  }
  if (!d.pronta) {
    contenuto.innerHTML = `<div class="pagina pagina-std">${testa(tr("menu.consigliati", "Recommendations"), tr("cons.sceltibase", "Chosen based on what you watch."), "", tr("menu.scopri", "Discover"))}${avvisoTmdb}${attendi(d.calcolo ? tr("cons.cerco", "Finding titles for you…") : tr("cons.leggo", "Reading your library…"))}</div>`;
    if ($("#b-tmdb")) $("#b-tmdb").onclick = finestraTmdb;
    window.timerPagina = setTimeout(P.consigliati, 3000);
    return;
  }
  const nomi = { serie: tr("menu.serie_tv", "TV shows"), anime: tr("menu.anime", "Anime"), film: tr("menu.film", "Movies") };
  const tutte = d.consigli[SCHEDA_CONS] || [];
  // generi più frequenti nella scheda, per i filtri
  const conta = {};
  tutte.forEach((c) => c.generi.forEach((g) => { conta[g] = (conta[g] || 0) + 1; }));
  const generi = Object.keys(conta).sort((a, b) => conta[b] - conta[a]).slice(0, 9);
  if (CONS.genere && !generi.includes(CONS.genere)) CONS.genere = "";
  const filtrate = ordinaConsigli(tutte.filter((c) => !CONS.genere || c.generi.includes(CONS.genere)));
  let inizio = CONS.inizio[SCHEDA_CONS] || 0;
  if (inizio >= filtrate.length) inizio = 0;
  const voci = filtrate.slice(inizio, inizio + PER_PAGINA);
  const righe = (d.righe || []).filter((r) => r.gruppo === SCHEDA_CONS && !CONS.genere);
  sfondoApp((voci[0] || {}).poster);
  contenuto.innerHTML = `<div class="pagina pagina-std">${testa(tr("menu.consigliati", "Recommendations"), tr("cons.sceltibase_desc", "From everything you watched, plus what is popular now."), az, tr("menu.scopri", "Discover"))}${opzioniPagina("consigliati", interr("consigli_altro", d.altro, tr("settings.other_recs"), tr("settings.other_recs_desc")))}${avvisoTmdb}
    <div class="schede" role="group" aria-label="${tr("cons.categories", "Recommendation categories")}">${Object.keys(nomi).map((k) => `<button type="button" data-scheda="${k}" aria-pressed="${k === SCHEDA_CONS}" class="${k === SCHEDA_CONS ? "attivo" : ""}">${nomi[k]}<span class="mini">${(d.consigli[k] || []).length}</span></button>`).join("")}</div>
    <div class="filtri-consigli">
      <select class="campo" id="cons-ordine" aria-label="${tr("cons.ordina", "Sort recommendations")}">
        <option value="per_te"${CONS.ordine === "per_te" ? " selected" : ""}>${tr("cons.per_te", "For you")}</option>
        <option value="voto"${CONS.ordine === "voto" ? " selected" : ""}>${tr("cons.piu_votati", "Top rated")}</option>
        <option value="recenti"${CONS.ordine === "recenti" ? " selected" : ""}>${tr("cons.piu_recenti", "Newest")}</option></select>
      ${generi.length ? `<div class="chip-generi" role="group" aria-label="${tr("cons.filtra_genere", "Filter by genre")}">${["", ...generi].map((g) => `<button type="button" data-genere="${esc(g)}" class="${g === CONS.genere ? "attivo" : ""}" aria-pressed="${g === CONS.genere}">${g ? esc(g)  : tr("cons.tutti", "All")}</button>`).join("")}</div>` : ""}
    </div>
    ${voci.length ? `<div class="griglia-consigli">${voci.map((c, i) => schedaConsiglio(c, i, "p")).join("")}</div>
      <p class="spiega" style="margin-top:12px">${filtrate.length > PER_PAGINA ? tr("cons.pagina", "Suggestions {start}–{end} of {total}: “More suggestions” shows the next ones.").replace("{start}", inizio + 1).replace("{end}", inizio + voci.length).replace("{total}", filtrate.length) : ""}</p>`
      : `<div class="vuoto"><h2>${tr("cons.nessun", "No suggestions in “{category}”{genre}").replace("{category}", nomi[SCHEDA_CONS]).replace("{genre}", CONS.genere ? ` for “${esc(CONS.genere)}”` : "")}</h2>${SCHEDA_CONS === "film" && !d.tmdb ? tr("cons.tmdb_serve", "A TMDB key is required for movies.") : tr("cons.servono", "Your library needs titles recognised online and an internet connection.")}</div>`}
    <div class="righe-consigli">${righe.map((r, ri) => fila(tr("cons.because_watched", "Because you watched {title}").replace("{title}", r.sorgente), r.voci, (c, i) => `<${c.tmdb ? `a href="${linkTitolo(c.tipo_tmdb, c.tmdb)}"` : `button type="button" data-riga="${ri}" data-i="${i}"`} class="card">
        <div class="imm">${immagine(c.poster, c.titolo)}${c.voto ? `<span class="voto-angolo">★ ${esc(c.voto)}</span>` : ""}</div>
        <div class="titolo">${esc(c.titolo)}</div><div class="sotto">${esc([c.anno, c.generi[0]].filter(Boolean).join(" · "))}</div></${c.tmdb ? "a" : "button"}>`)).join("")}</div>
    ${d.scartati ? `<p class="spiega" style="margin-top:26px">${tr("cons.scartati", "You dismissed {count} {titles} with “Not interested”.").replace("{count}", d.scartati).replace("{titles}", d.scartati === 1 ? tr("cons.titolo", "title") : tr("cons.titoli", "titles"))} ${bp(tr("cons.rimetti", "Restore recommendations"), 'id="b-rimetti"', "fantasma piccolo")}</p>` : ""}
  </div>`;
  collegaFile();
  const trova = (rif) => { const [g, i] = rif.split("-"); return g === "p" ? voci[+i] : null; };
  const scarta = async (c, el) => {
    const r = await fai("consigli_scarta", { chiave: c.chiave });
    if (!r.ok) return;
    avviso(tr("cons.non_piu", "“{title}” will no longer be recommended").replace("{title}", c.titolo));
    if (el) { el.style.transition = "opacity .25s"; el.style.opacity = "0"; }
    setTimeout(P.consigliati, 260);
  };
  const metti = async (c, b) => {
    await fai("lista_aggiungi", { voci: [c.voce] });
    c.in_lista = true; if (b) b.outerHTML = bp(TICK + tr("web.in_lista", "In list"), "disabled");
    avviso(tr("web.aggiunto_lista", "{title} added to To Catch Up").replace("{title}", c.titolo));
  };
  $$("[data-scheda]").forEach((b) => b.onclick = () => { SCHEDA_CONS = b.dataset.scheda; P.consigliati(); });
  $$("[data-genere]").forEach((b) => b.onclick = () => { CONS.genere = b.dataset.genere; CONS.inizio[SCHEDA_CONS] = 0; P.consigliati(); });
  $("#cons-ordine").onchange = (e) => { CONS.ordine = e.target.value; CONS.inizio[SCHEDA_CONS] = 0; P.consigliati(); };
  $$("[data-lista]").forEach((b) => b.onclick = () => metti(trova(b.dataset.lista), b));
  $$("[data-scarta]").forEach((b) => b.onclick = () => scarta(trova(b.dataset.scarta), b.closest(".consiglio")));
  $$("[data-riga]").forEach((b) => b.onclick = () => dettaglioConsiglio(righe[+b.dataset.riga].voci[+b.dataset.i], metti, scarta));
  $("#b-altri").onclick = async () => {
    const prossimo = inizio + PER_PAGINA;
    if (prossimo < filtrate.length) { CONS.inizio[SCHEDA_CONS] = prossimo; P.consigliati(); contenuto.scrollTo?.({ top: 0, behavior: "smooth" }); return; }
    // visti tutti: ne cerco di nuovi (e ricomincio dall'inizio)
    CONS.inizio[SCHEDA_CONS] = 0;
    avviso(tr("cons.all_seen", "You’ve seen all the suggestions; I’ll look for more."));
    await fai("consigli"); P.consigliati();
  };
  if ($("#b-tmdb")) $("#b-tmdb").onclick = finestraTmdb;
  if ($("#b-rimetti")) $("#b-rimetti").onclick = async () => { await fai("consigli_ripristina"); avviso(tr("cons.restored", "Dismissed titles restored to recommendations")); P.consigliati(); };
  voci.forEach((c, i) => { if (c.tmdb) extraRiga(c.tipo_tmdb, c.tmdb, $(`[data-dove="p-${i}"]`), $(`[data-trailer="p-${i}"]`)); });
});
function dettaglioConsiglio(c, metti, scarta) {
  apriModale(c.titolo, `<div class="griglia-consigli" style="grid-template-columns:1fr">${schedaConsiglio(c, 0, "m")}</div>`, true);
  const corpo = $("#modale-corpo");
  const lista = $("[data-lista]", corpo), via = $("[data-scarta]", corpo);
  if (lista) lista.onclick = () => metti(c, lista);
  if (via) via.onclick = () => { chiudiModale(); scarta(c, null); };
  if (c.tmdb) extraRiga(c.tipo_tmdb, c.tmdb, $("[data-dove]", corpo), $("[data-trailer]", corpo));
}
async function finestraTmdb() {
  const imp = await pagina("impostazioni");
  apriModale(tr("web.tmdb_setup_title", "Everything in Italian with TMDB"), `<p class="nota">${tr("web.tmdb_setup_instructions", "1. Create a free account at themoviedb.org.<br>2. Settings › API: request a “Developer” key for personal use.<br>3. Copy the “API Key” (32 characters) or the “Read Access Token” and paste it here.")}</p>${comeTmdb(false)}
    ${bp(ICONE.apri + tr("web.open_tmdb", "Open themoviedb.org"), 'data-url="https://www.themoviedb.org/settings/api"', "piccolo")}
    <label class="etichetta-campo" for="tmdb-k">${tr("web.tmdb_key", "TMDB key")}</label><input class="campo" id="tmdb-k" value="${esc(imp.tmdb_chiave)}" placeholder="${tr("web.paste_key_here", "paste your key here")}" autocomplete="off">
    <label class="opzione" style="margin-top:8px"><span class="interr"><input type="checkbox" id="tmdb-it" ${imp.nomi_italiani ? "checked" : ""}><i></i></span>
      <span class="testo-op">${tr("web.use_italian_names", "Use Italian names when renaming files too (shows, episodes and films)")}</span></label>
    <div class="piede">${bp(tr("web.annulla", "Cancel"), "data-chiudi", "fantasma")}${bp(tr("web.save", "Save"), 'id="tmdb-salva"', "primario")}</div>`);
  $("#tmdb-salva").onclick = async () => {
    $("#tmdb-salva").textContent = tr("web.testing_key", "Testing key…");
    const r = await fai("tmdb", { chiave: $("#tmdb-k").value, italiano: $("#tmdb-it").checked });
    if (r.ok) { chiudiModale(); HOME = null; if (PAGINA_ATTUALE) PAGINA_ATTUALE(); } else $("#tmdb-salva").textContent = tr("web.save", "Save");
  };
}

// ================================================================== Statistiche
P.statistiche = () => apri(async () => {
  if (!ancoraQui("statistiche")) return;
  const d = await pagina("statistiche");
  if (!ancoraQui("statistiche")) return;
  const az = bp(IC.aggiorna + tr("stats.refresh", "Refresh"), 'id="b-agg"');
  if (!d.pronta) {
    contenuto.innerHTML = `<div class="pagina pagina-std">${testa(tr("stats.title", "Statistics"), "", "", tr("menu.strumenti", "Tools"))}${attendi(tr("stats.calculating", "Calculating statistics…"))}</div>`;
    window.timerPagina = setTimeout(P.statistiche, 2500);
    return;
  }
  const disco = d.disco ? `<section class="riquadro"><div class="r-testa"><h3>${tr("stats.library_disk", "Library disk")}</h3><span class="etic">${esc(d.disco.libero)} ${tr("stats.free_of", "free of")} ${esc(d.disco.totale)}</span></div>
      <div class="barra-av ${d.disco.usato > .9 ? "bad" : d.disco.usato > .8 ? "warn" : "ok"}" style="height:14px;margin-top:14px"><i style="width:${Math.round(d.disco.usato * 100)}%"></i></div></section>` : "";
  contenuto.innerHTML = `<div class="pagina pagina-std">${testa(tr("stats.title", "Statistics"), tr("stats.description", "How much you watch and how much space your library uses."), az, tr("menu.strumenti", "Tools"))}
    <div class="kpi-fila">${kpi(d.ore, tr("stats.hours_total", "total hours watched"))}
      ${kpi(d.episodi_visti, tr("stats.episodes_watched", "episodes watched"))}${kpi(d.film_visti, tr("stats.movies_watched", "movies watched"))}</div>
    ${d.periodi_disponibili ? `<section class="riquadro"><div class="r-testa"><h3>${tr("stats.attivita", "Your viewing activity")}</h3>${etic(tr("stats.real_time", "real viewing time"), "ok")}</div>
      <div class="kpi-fila" style="margin-top:14px">${kpi(d.ore_oggi, tr("stats.today", "today"))}${kpi(d.ore_7, tr("stats.last_7", "last 7 days"))}${kpi(d.ore_30, tr("stats.last_30", "last 30 days"))}</div>
      <div class="colonne" style="margin-top:12px">
        <div><b>${tr("stats.compare_7", "7-day comparison")}</b><div class="nota">${tr("stats.previous_period", "Previous period: {value}").replace("{value}", esc(d.ore_7_precedenti))}</div></div>
        <div><b>${tr("stats.compare_30", "30-day comparison")}</b><div class="nota">${tr("stats.previous_period", "Previous period: {value}").replace("{value}", esc(d.ore_30_precedenti))}</div></div>
      </div>
      <div style="margin-top:18px"><b>${tr("stats.daily", "Daily activity · last 30 days")}</b><div style="margin-top:12px">${barre(d.per_giorno)}</div></div>
    </section>` : `<section class="riquadro"><div class="r-testa"><h3>${tr("stats.detailed", "Detailed statistics")}</h3>${etic(tr("stats.unavailable", "unavailable"), "warn")}</div>
      <p class="nota">${tr("stats.plugin_needed", "They fill up by themselves while you watch with CineFresh.")}</p></section>`}
    ${d.cronologia && d.cronologia.length ? `<section class="riquadro"><div class="r-testa"><h3>${tr("stats.last_playbacks", "Recent playback")}</h3>${etic(tr("stats.registered", "{count} recorded").replace("{count}", d.cronologia.length), "info")}</div>
      <div class="righe" style="margin-top:12px">${d.cronologia.map((x) => `<div class="riga"><span class="riga-copertina">${immagine(x.poster, (x.titolo || "").split(" - ")[0])}</span>
        <div class="corpo"><div class="t">${esc(x.titolo)}</div><div class="s">${esc(x.tipo)} · ${esc(x.data)} · ${esc(x.dispositivo)}</div></div><div class="fine">${esc(x.durata)}</div></div>`).join("")}</div>
    </section>` : ""}
    ${disco}
    <div class="colonne">
      <section class="riquadro"><h3>${tr("stats.top_serie", "Your most-watched TV shows")}</h3><div style="margin-top:16px">${barre(d.per_serie)}</div></section>
      <section class="riquadro"><h3>${tr("stats.last_6_months", "Last 6 months")}</h3><div style="margin-top:16px">${barre(d.per_mese)}</div></section>
      <section class="riquadro"><h3>${tr("stats.space_used", "Space used")} <span class="etic" style="margin-left:8px">${esc(d.spazio_tot)} ${tr("stats.all", "total")}</span></h3><div style="margin-top:16px">${barre(d.spazio)}</div></section>
      <section class="riquadro"><h3>${tr("stats.episodes_per_show", "Episodes watched by show")}</h3><div style="margin-top:16px">${barre(d.episodi_per_serie)}</div></section>
      ${d.dove ? `<section class="riquadro"><h3>${tr("stats.where_watch", "Where you watch")}</h3><div style="margin-top:16px">${barre(d.dove)}</div></section>` : ""}
      ${d.come ? `<section class="riquadro"><h3>${tr("stats.how_videos_arrive", "How videos arrive")}</h3><div style="margin-top:16px">${barre(d.come)}</div></section>` : ""}
    </div></div>`;
  $("#b-agg").onclick = async () => { await fai("statistiche"); P.statistiche(); };
});

// Tanti episodi della stessa stagione con lo stesso dubbio: una domanda sola, con l'elenco a richiesta.
function rigaPendente([v, i]) {
  return `<div class="riga" style="align-items:flex-start">
        <div class="corpo"><div class="t">${esc(v.rel)}</div>${v.nuovo ? `<div class="s acc">→ ${esc(v.nuovo)}</div>` : ""}<div class="s warn">${esc(v.motivo)}</div>${v.sostituisce ? `<div class="s">${tr("raccolta.copy_new", "New")}: ${esc(v.sostituisce.nuova)}</div><div class="s">${tr("raccolta.copy_current", "In library")}: ${esc(v.sostituisce.attuale)}</div>` : ""}</div>
        <div class="fine">${v.sostituisce && !TELEFONO ? bp(tr("raccolta.replace", "Replace…"), `data-sostituisci="${i}"`, v.sostituisce.esito === "migliore" ? "primario piccolo" : "piccolo") : ""}${v.nuovo && v.confermabile !== false ? bp(TICK + (v.sostituisce ? tr("raccolta.keep_both", "Keep both") : tr("raccolta.accept", "Accept")), `data-ok="${i}"`, "primario piccolo") : ""}${bp(tr("raccolta.what"), `data-checose="${i}"`, v.nuovo && v.confermabile !== false ? "piccolo" : "primario piccolo")}
          ${bp(tr("raccolta.leave", "Leave"), `data-ignora="${i}"`, "fantasma piccolo")}</div></div>`;
}
function gruppiPendenti(dubbi) {
  const gruppi = new Map();
  dubbi.forEach((v, i) => {
    const insieme = v.episodio && v.serie && Number.isInteger(v.stagione) && !v.sostituisce;
    const chiave = insieme ? JSON.stringify([v.serie, v.stagione, v.motivo]) : "solo " + i;
    if (!gruppi.has(chiave)) gruppi.set(chiave, { serie: v.serie, stagione: v.stagione, motivo: v.motivo, voci: [], confermabili: [] });
    const g = gruppi.get(chiave);
    g.voci.push([v, i]);
    if (v.nuovo && v.confermabile !== false) g.confermabili.push(i);
  });
  return [...gruppi.values()];
}
// ---- «Che cos'è?»: il titolo lo dice chi guarda
function cheCose(d, i, gruppo) {
  const v = d.dubbi[i], n = v.indizio, nomeSerie = (x) => (x.indizio.tipo === "serie" && x.indizio.episodio !== null ? x.indizio.cerca.toLowerCase() : null);
  // Gli altri episodi con lo stesso nome: si sistemano in una volta sola.
  const altri = nomeSerie(v) === null ? [] : d.dubbi.filter((x) => x !== v && !x.sostituisce && nomeSerie(x) === nomeSerie(v));
  const tutti = gruppo && gruppo.length > 1;
  apriModale(tr("raccolta.what"), `<p class="nota che-file">${esc(v.rel)}</p>
    <form id="che-ricerca" class="che-ricerca" role="search"><input id="che-testo" class="campo" type="search" maxlength="160" autocomplete="off" aria-label="${esc(tr("raccolta.what_title"))}" placeholder="${esc(tr("raccolta.what_title"))}" value="${esc(n.cerca)}">
      <input id="che-anno" class="campo" inputmode="numeric" pattern="[12][0-9]{3}" maxlength="4" aria-label="${esc(tr("identificazione.anno"))}" placeholder="${esc(tr("raccolta.what_year"))}" value="${esc(n.anno)}">
      <button class="bp primario">${esc(tr("raccolta.what_search"))}</button></form>
    <p id="che-stato" role="status" aria-live="polite"></p><ul class="identificazione-risultati" id="che-risultati"></ul><section id="che-episodio" hidden></section>`, true);
  const form = $("#che-ricerca"), stato = $("#che-stato"), elenco = $("#che-risultati"), passo = $("#che-episodio");
  let giro = 0, mando = false;
  const manda = async (t, voci, comunque = false) => {
    if (mando) return;
    mando = true; stato.textContent = tr("raccolta.what_moving");
    const r = await fai("raccolta_titolo", { voci, tipo: t.tipo, id: t.id, comunque }).catch(() => ({ ok: false }));
    mando = false;
    if (!form.isConnected) return;
    stato.textContent = r.errore || "";
    if (r.manca) {
      stato.innerHTML = `${esc(r.manca)}. ${bp(tr("raccolta.what_anyway"), 'id="che-comunque"', "piccolo")}`;
      $("#che-comunque").onclick = () => manda(t, voci, true);
      return;
    }
    if (!r.ok) return;
    chiudiModale(); HOME = null;
    if (ancoraQui("raccolta")) P.raccolta();
  };
  const chiediEpisodio = (t) => {
    form.hidden = elenco.hidden = true; passo.hidden = false; stato.textContent = "";
    passo.innerHTML = `<div class="che-scelto">${t.poster ? `<img src="${esc(conChiave(t.poster))}" alt="">` : ""}<div><h3 tabindex="-1">${esc([t.titolo, t.anno].filter(Boolean).join(" · "))}</h3>
      <div class="che-numeri"><label>${tr("web.stagione", "Season")}<input id="che-st" class="campo" type="number" min="0" max="999" value="${n.stagione ?? 1}"></label><label>${tr("raccolta.what_episode")}<input id="che-ep" class="campo" type="number" min="0" max="9999" value="${n.episodio ?? ""}"></label></div>
      ${altri.length ? `<label class="opzione"><span class="interr"><input type="checkbox" id="che-altri" ${tutti || altri.length ? "checked" : ""}><i></i></span><span class="testo-op">${esc(tr("raccolta.what_others").replace("{count}", altri.length))}<small>${tr("raccolta.what_others_desc")}</small></span></label>` : ""}</div></div>
      <div class="identificazione-azioni">${bp(tr("identificazione.indietro"), 'id="che-indietro"')}${bp(TICK + tr("raccolta.what_move"), 'id="che-vai"', "primario")}</div>`;
    $("h3", passo).focus();
    $("#che-indietro").onclick = () => { passo.hidden = true; form.hidden = elenco.hidden = false; stato.textContent = ""; $("#che-testo").focus(); };
    $("#che-vai").onclick = () => {
      const st = $("#che-st").valueAsNumber, ep = $("#che-ep").valueAsNumber;
      if (!Number.isInteger(st) || !Number.isInteger(ep)) { stato.textContent = tr("raccolta.what_numbers"); return; }
      const voci = [{ sorgente: v.sorgente, revisione: v.revisione, stagione: st, episodio: ep }];
      // Gli altri tengono il loro numero; la stagione corretta vale per chi aveva la stessa.
      if ($("#che-altri")?.checked) for (const x of altri) voci.push({ sorgente: x.sorgente, revisione: x.revisione, stagione: x.indizio.stagione === n.stagione ? st : x.indizio.stagione, episodio: x.indizio.episodio });
      manda(t, voci);
    };
  };
  const cerca = async () => {
    const testo = $("#che-testo").value.trim(), questo = ++giro;
    elenco.replaceChildren();
    if (!testo) { stato.textContent = tr("raccolta.what_write"); $("#che-testo").focus(); return; }
    stato.textContent = tr("identificazione.caricamento");
    const r = await pagina("raccolta_titoli", "&" + new URLSearchParams({ cerca: testo, anno: $("#che-anno").value.trim() })).catch(() => ({ errore: tr("identificazione.tmdb_non_risponde") }));
    if (questo !== giro || !form.isConnected) return;
    stato.textContent = r.errore || (r.risultati.length ? "" : tr("identificazione.nessun_risultato"));
    for (const t of r.risultati || []) {
      const riga = document.createElement("li"), titolo = [t.titolo, t.anno].filter(Boolean).join(" · ");
      riga.innerHTML = `${t.poster ? `<img src="${esc(conChiave(t.poster))}" alt="" loading="lazy">` : ""}<div class="identificazione-info"><strong>${esc(titolo)}</strong>
        <span>${tr(t.tipo === "film" ? "menu.film" : "raccolta.what_series")}${t.originale && t.originale !== t.titolo ? " · " + esc(t.originale) : ""}</span>${t.trama ? `<p>${esc(t.trama)}</p>` : ""}
        <button type="button" class="bp" aria-label="${esc(tr("identificazione.usa_titolo").replace("{title}", titolo))}">${tr("raccolta.what_this")}</button></div>`;
      $("button", riga).onclick = () => (t.tipo === "film" ? manda(t, [{ sorgente: v.sorgente, revisione: v.revisione }]) : chiediEpisodio(t));
      elenco.appendChild(riga);
    }
  };
  form.onsubmit = (e) => { e.preventDefault(); cerca(); };
  cerca();
}
// ---- cosa sta arrivando
const arrivando = (d) => d.in_arrivo.length + d.in_viaggio.length > 0;
function tempoBreve(s) { return s < 60 ? `${Math.max(1, Math.round(s))} s` : s < 3600 ? `${Math.round(s / 60)} min` : s < 172800 ? `${Math.round(s / 3600)} h` : tr("raccolta.days").replace("{count}", Math.round(s / 86400)); }
function htmlArrivi(d) {
  const peso = (n) => (n >= 1024 ** 3 ? (n / 1024 ** 3).toFixed(1).replace(".", LINGUA_WEB === "it" ? "," : ".") + " GB" : Math.round(n / 1024 ** 2) + " MB");
  const perche = (v) => (v.stato === "scarica" ? (v.velocita > 1000 ? tr("raccolta.in_down").replace("{speed}", peso(v.velocita)) : v.fermo_s > 600 ? tr("raccolta.in_still").replace("{time}", tempoBreve(v.fermo_s)) : tr("raccolta.in_down_plain"))
    : v.stato === "attesa" ? tr("raccolta.in_wait").replace("{time}", tempoBreve(v.manca_s)) : v.stato === "usato" ? tr("raccolta.in_used") : tr(d.auto || d.in_corso ? "raccolta.in_ready" : "raccolta.in_ready_manual"));
  return `<h3>${tr("raccolta.in_title")}</h3><div class="righe" style="margin-top:12px">${d.in_viaggio.map((v) => `<div class="riga"><span class="ic-riga">${IC.giu}</span><div class="corpo"><div class="t">${esc(v.testo)}</div><div class="s">${esc(v.dettaglio)}</div>${v.frazione === null ? "" : `<div class="barra-av" style="margin-top:8px"><i style="width:${Math.round(v.frazione * 100)}%"></i></div>`}</div></div>`).join("")}
    ${d.in_arrivo.map((v) => `<div class="riga"><span class="ic-riga">${v.stato === "scarica" ? IC.giu : IC.orologio}</span><div class="corpo"><div class="t">${esc(v.nome)}</div><div class="s ${v.stato === "usato" ? "warn" : ""}">${v.dimensione > 1048576 ? peso(v.dimensione) + " · " : ""}${esc(perche(v))}</div></div></div>`).join("")}</div>`;
}
/** Finché qualcosa arriva la sezione si aggiorna da sola; il resto della pagina si rifà solo se è cambiato, e mai sotto una finestra aperta. */
function seguiArrivi(d) {
  clearTimeout(window.timerPagina);
  const firma = (x) => JSON.stringify([x.dubbi.map((v) => v.revisione), x.storico.map((o) => o.revisione), x.lasciati.length, x.in_corso]);
  window.timerPagina = setTimeout(async () => {
    if (!ancoraQui("raccolta")) return;
    const nuovo = await pagina("raccolta").catch(() => null), sez = $("#in-arrivo");
    if (!ancoraQui("raccolta") || !sez) return;
    if (!nuovo) return seguiArrivi(d);
    if (firma(nuovo) !== firma(d) && $("#modale").hidden) return P.raccolta();
    const html = htmlArrivi(nuovo);
    if (sez.innerHTML !== html) sez.innerHTML = html;
    sez.hidden = !arrivando(nuovo);
    seguiArrivi(firma(nuovo) === firma(d) ? nuovo : { ...nuovo, dubbi: d.dubbi, storico: d.storico, lasciati: d.lasciati });
  }, arrivando(d) || d.in_corso ? 3000 : 15000);
}
// ---- arrivati: gli episodi della stessa serie, arrivati lo stesso giorno, in una riga sola
function gruppiArrivati(storico) {
  const gruppi = [];
  for (const o of storico) {
    const t = o.titolo, k = t ? [t.tipo, t.nome, t.stagione, String(o.quando).slice(0, 10)].join("|") : "solo " + o.i, u = gruppi[gruppi.length - 1];
    if (u && u.k === k) u.voci.push(o); else gruppi.push({ k, t, voci: [o] });
  }
  return gruppi;
}
function quandoArrivato(q) {
  const d = new Date(String(q).replace(" ", "T"));
  return isNaN(d) ? String(q || "") : d.toLocaleString(LINGUA_WEB === "en" ? "en-GB" : "it-IT", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}
function rigaArrivati(g, n) {
  const file = (o) => String(o.nuovo).split(/[\\/]/).pop().replace(/\.[a-z0-9]{2,4}$/i, ""), annulla = (o) => o.c_e === false ? `<span class="spiega">${tr("raccolta.gone", "No longer on the PC")}</span>` : bp(IC.annulla + tr("raccolta.undo", "Undo"), `data-annulla="${o.i}"`, "fantasma piccolo");
  const o = g.voci[0], t = g.t, ep = t && t.tipo === "serie" ? [...new Set(g.voci.map((x) => x.titolo.episodio))].sort((a, b) => a - b) : [];
  const quanti = ep.length ? `${tr("web.stagione", "Season")} ${t.stagione} · ${ep.length > 1 && ep[ep.length - 1] - ep[0] === ep.length - 1 ? tr("raccolta.episodes_range").replace("{from}", ep[0]).replace("{to}", ep[ep.length - 1]) : tr(ep.length > 1 ? "raccolta.episodes_list" : "raccolta.episode_one").replace("{list}", ep.join(", "))} · ` : "";
  const cosa = t && t.id ? (t.tipo === "film" ? { film: t.id } : { serie: t.id, st: t.stagione, ep: ep[0] }) : null, scheda = cosa ? `#/${t.tipo}/${encodeURIComponent(t.id)}` : "";
  return `<div class="riga arrivati" data-arrivati ${n < ARRIVI_VISTI ? "" : "hidden"}>${t && t.poster ? `<a href="${scheda}" class="loc" tabindex="-1" aria-hidden="true"><img src="${esc(conChiave(t.poster))}" alt="" loading="lazy"></a>` : `<span class="ic-riga">${o.modo === "copia" ? IC.copia : IC.giu}</span>`}
    <div class="corpo"><div class="t" title="${esc(o.nuovo)}">${scheda ? `<a href="${scheda}">${esc(t.nome)}</a>` : esc(file(o))}</div><div class="s">${quanti}${esc(quandoArrivato(o.quando))} · ${o.modo === "copia" ? tr("raccolta.copied", "copied") : tr("raccolta.moved", "moved")}</div>
      ${g.voci.length > 1 ? `<details><summary>${tr("raccolta.group_details", "Show files")}</summary>${g.voci.map((x) => `<div class="arrivato"><span>${esc(file(x))}</span>${annulla(x)}</div>`).join("")}</details>` : ""}</div>
    <div class="fine">${cosa ? bp(ICONE.play + tr("web.guarda", "Watch"), `data-guarda='${esc(JSON.stringify(cosa))}' data-nome="${esc(t.nome)}"`, "piccolo") : ""}${g.voci.length > 1 ? "" : annulla(o)}</div></div>`;
}
// ================================================================== Raccolta
let SCHEDA_RACC = "arrivi", ARRIVI_VISTI = 6;   // aggiornando la pagina restano la scheda aperta e gli arrivi già mostrati
P.raccolta = () => apri(async () => {
  if (!ancoraQui("raccolta")) return;
  const d = await pagina("raccolta");
  if (!ancoraQui("raccolta")) return;
  const mancante = d.cartelle.some((c) => !c.esiste) || (d.destinazione && !d.dest_esiste);
  if (!d.cartelle.length) OPZIONI_APERTE.add("raccolta");   // senza una cartella da cui prendere non c'è altro da fare
  const az = bp(d.controllo_richiesto ? '<span class="rotella" style="width:16px;height:16px;margin:0;border-width:2px"></span>' + tr("raccolta.check_requested") : IC.giu + tr("raccolta.collect_now", "Collect now"), `id="b-racc" ${d.controllo_richiesto ? "disabled" : ""}`, "primario") + (d.in_corso && !d.controllo_richiesto ? `<span class="spiega" role="status">${tr("raccolta.gathering")}</span>` : "") + bOpzioni("raccolta", mancante);
  const schede = [["arrivi", tr("raccolta.tab_arrivals"), d.dubbi.length], ...(TELEFONO ? [] : [["copie", tr("raccolta.tab_copies"), d.doppioni ? d.doppioni.length : 0]])];
  contenuto.innerHTML = `<div class="pagina pagina-std">${testa(tr("raccolta.title", "Collection"), tr("raccolta.description", "Downloads are added to your library automatically, already organised."), `<div class="azioni" style="align-items:center;gap:18px">${az}</div>`, tr("menu.strumenti", "Tools"))}
    ${opzioniPagina("raccolta", `<div class="opz-colonne"><div><h3>${tr("raccolta.source", "Source folders")}</h3>
      <p class="spiega">${tr("raccolta.move_copy", "Move removes them from here; Copy leaves them here too.")}</p>
      <div class="righe">${d.cartelle.map((c) => `<div class="riga"><span class="ic-riga">${IC.cartella}</span>
        <div class="corpo"><div class="t mono">${esc(c.percorso)}</div>${c.esiste ? "" : `<div class="s warn">${tr("raccolta.folder_missing", "Folder not found")}</div>`}</div>
        <div class="fine">${segmenti(c.percorso, [tr("raccolta.move", "Move"), tr("raccolta.copy", "Copy")], c.modo === "copia" ? tr("raccolta.copy", "Copy") : tr("raccolta.move", "Move"), "data-modo")}
          <button type="button" class="tondo" style="width:34px;height:34px" aria-label="${tr("raccolta.remove", "Remove")}" data-togli-cart="${esc(c.percorso)}">${IC.x}</button></div></div>`).join("")
        || `<div class="mini-vuoto">${tr("raccolta.no_sources", "No folders: add one.")}</div>`}</div>
      <div class="azioni" style="margin-top:14px;gap:8px">${bp(IC.piu + tr("raccolta.add_folder", "Add folder…"), 'id="b-agg-cart"')}
        ${d.suggerite.map((p) => bp(IC.piu + esc(p), `data-suggerita="${esc(p)}"`, "fantasma piccolo")).join("")}</div></div>
    <div><h3>${tr("raccolta.where_to", "Destination")}</h3>
      <p class="spiega">${tr("raccolta.destination_desc", "Episodes, anime and movies go here, in TV Shows, Anime and Movies.")}${d.dest_scelta ? "" : " " + tr("raccolta.default_folder", "Using the library folder for now.")}</p>
      <div class="righe"><div class="riga"><span class="ic-riga">${IC.cartella}</span>
        <div class="corpo"><div class="t mono">${d.destinazione ? esc(d.destinazione)  : tr("raccolta.no_folder", "No folder selected")}</div>${d.destinazione && !d.dest_esiste ? `<div class="s warn">${tr("raccolta.folder_missing", "Folder not found")}</div>` : ""}</div>
        <div class="fine">${bp(tr("raccolta.change", "Change…"), 'id="b-dest"', "piccolo")}${d.dest_scelta ? bp(tr("raccolta.use_library", "Use library folder"), 'id="b-dest-pred"', "fantasma piccolo") : ""}</div></div></div></div></div>
    <div class="opz-colonne opz-scelte">${interr("raccolta_auto", d.auto, tr("raccolta.automatic"), tr("raccolta.automatic_desc"))}
${TELEFONO ? "" : `<label class="opzione"><span class="interr"><input type="checkbox" id="c-migliora" ${d.migliora ? "checked" : ""}><i></i></span><span class="testo-op">${tr("raccolta.best_switch", "Keep the best copy automatically")}<small>${tr("raccolta.best_desc", "When a movie you already have arrives, or there are two copies, the clearly better one stays and the other goes to quarantine. Real tracks are checked: if a language or subtitle would be lost, or it looks like another edition, nothing is touched and you decide.")}</small></span></label>`}</div>`)}
    <div class="schede" role="group" aria-label="${tr("raccolta.tabs")}" ${schede.length > 1 ? "" : "hidden"}>${schede.map(([id, nome, conto]) => `<button type="button" data-racc-scheda="${id}">${nome}${conto ? ` <span class="etic warn">${conto}</span>` : ""}</button>`).join("")}</div>
    <div data-racc="arrivi">${d.dubbi.length ? "" : `<p class="raccolta-ok">${TICK}${tr("raccolta.nothing_pending")}</p>`}<section class="riquadro" id="acquisizioni-pendenti" ${d.dubbi.length ? "" : "hidden"}><div class="r-testa"><h3>${tr("raccolta.pending_acquisitions", "Acquisizioni pendenti")}</h3>${etic(String(d.dubbi.length), "warn")}</div>
      <p class="spiega">${tr("raccolta.review_desc", "I’m not sure about these, so I won’t move them until you decide. With phone notifications enabled, you can reply there too (“Accept” or “Leave”).")}</p>
      ${d.da_ricontrollare ? `<p class="spiega" role="status" id="da-ricontrollare">${tr("raccolta.recheck_pending", "These notes come from the last check: they will be checked again shortly, as soon as the current transfer ends.")}</p>` : ""}
      <div class="righe">${gruppiPendenti(d.dubbi).map((g) => g.voci.length < 3 ? g.voci.map(rigaPendente).join("") : `<div class="riga gruppo-pendente" style="align-items:flex-start">
        <div class="corpo"><div class="t">${esc(g.serie)} · ${tr("web.stagione", "Season")} ${g.stagione} <span class="etic dim">${esc(tr("raccolta.group_files", "{count} files").replace("{count}", g.voci.length))}</span></div><div class="s warn">${esc(g.motivo)}</div></div>
        <div class="fine">${g.confermabili.length ? bp(TICK + esc(tr("raccolta.group_accept", "Accept all ({count})").replace("{count}", g.confermabili.length)), `data-ok-gruppo="${g.confermabili.join(",")}"`, "primario piccolo") : ""}${bp(tr("raccolta.what"), `data-checose="${g.voci[0][1]}" data-gruppo="${g.voci.map((x) => x[1]).join(",")}"`, "piccolo")}</div>
          <details><summary>${tr("raccolta.group_details", "Show files")}</summary><div class="righe">${g.voci.map(rigaPendente).join("")}</div></details></div>`).join("") || `<div class="mini-vuoto">${tr("raccolta.no_pending", "Nessuna acquisizione pendente")}</div>`}</div></section>
    <section class="riquadro" id="in-arrivo" ${arrivando(d) ? "" : "hidden"}>${htmlArrivi(d)}</section>
    <section class="riquadro"><h3>${tr("raccolta.recent", "Recent additions")}</h3>
      <div class="righe" style="margin-top:12px">${d.storico.length ? gruppiArrivati(d.storico).map((g, n) => rigaArrivati(g, n)).join("")
         : `<div class="mini-vuoto">${tr("raccolta.empty", "Nothing yet. Add a folder and select “Collect now”.")}</div>`}</div><div class="azioni" style="margin-top:12px" hidden>${bp("", 'id="b-altri-arrivi"', "piccolo")}</div></section>
    ${d.lasciati.length ? `<details class="riquadro" id="lasciati"><summary>${tr("raccolta.left")} <span class="etic dim">${d.lasciati.length}</span></summary><p class="spiega">${tr("raccolta.left_desc")}</p>
      <div class="righe">${d.lasciati.map((v, i) => `<div class="riga"><div class="corpo"><div class="t">${esc(v.nome)}</div></div><div class="fine">${bp(tr("raccolta.again"), `data-riguarda="${i}"`, "piccolo")}</div></div>`).join("")}</div></details>` : ""}</div>
    <div data-racc="copie" hidden>
    ${TELEFONO ? "" : `<section class="riquadro" id="copia-migliore"><h3>${tr("raccolta.best_title", "Movies: best copy and duplicates")}</h3>
      <div class="azioni" style="margin-top:12px">${bp(d.doppioni_in_corso ? tr("raccolta.duplicates_finding", "Searching…") : tr("raccolta.duplicates_find", "Find duplicates"), `id="b-doppioni" ${d.doppioni_in_corso ? "disabled" : ""}`, "piccolo")}</div>
      ${d.doppioni ? `<div class="righe" id="elenco-doppioni" style="margin-top:12px">${d.doppioni.map((g, i) => `<div class="riga riga-gruppo" style="align-items:flex-start"><div class="corpo"><div class="t">${esc(g.titolo)} (${esc(g.anno)})</div>
        ${g.copie.map((c, j) => `<div style="display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-top:10px"><div style="flex:1 1 260px;min-width:0"><div class="s mono" style="overflow-wrap:anywhere">${esc(c.percorso)}</div><div class="s">${esc(c.descrizione)} · ${esc(c.peso)}</div>
          ${c.superata ? `<div class="s acc">${tr("raccolta.duplicate_worse", "outclassed by the other copy")}</div>` : c.motivi.length ? `<div class="s warn">${esc(c.motivi.join("; "))}</div>` : ""}</div>${c.identita.length ? bp(tr("raccolta.duplicate_remove", "Move to quarantine"), `data-doppione="${i}" data-copia="${j}"`, "piccolo") : ""}</div>`).join("")}</div></div>`).join("") || `<div class="mini-vuoto">${tr("raccolta.duplicates_none", "No movie has more than one copy.")}</div>`}</div>` : ""}</section>`}
    </div>
  </div>`;
  const scegliScheda = (id) => {
    SCHEDA_RACC = schede.some(([k]) => k === id) ? id : "arrivi";
    $$("[data-racc]").forEach((x) => { x.hidden = x.dataset.racc !== SCHEDA_RACC; });
    $$("[data-racc-scheda]").forEach((b) => { const si = b.dataset.raccScheda === SCHEDA_RACC; b.classList.toggle("attivo", si); b.setAttribute("aria-pressed", String(si)); });
  };
  $$("[data-racc-scheda]").forEach((b) => b.onclick = () => scegliScheda(b.dataset.raccScheda));
  scegliScheda(SCHEDA_RACC);
  const altri = $("#b-altri-arrivi");
  if (altri) {
    const nascosti = () => $$("[data-arrivati][hidden]"), conta = () => { const n = nascosti().length; altri.textContent = tr("raccolta.show_more").replace("{count}", Math.min(n, 10)); altri.parentElement.hidden = !n; };
    altri.onclick = () => { nascosti().slice(0, 10).forEach((x) => { x.hidden = false; ARRIVI_VISTI++; }); conta(); };
    conta();
  }
  $("#b-racc").onclick = () => fai("raccogli").then(() => P.raccolta());
  $("#b-dest").onclick = async () => {
    const r = await fai("raccolta_destinazione");
    if (!r.ok) { if (r.errore) avviso(r.errore, "errore"); return; }
    avviso(tr("raccolta.destination_changed", "Destination changed"));
    if (r.chiede_libreria && await conferma(tr("raccolta.use_library_confirm", "Should the library also use this folder? CineFresh will read only the new one."), tr("raccolta.use_library_yes", "Yes, use it for the library"))) {
      const x = await fai("raccolta_libreria_segue");
      if (x.ok) { HOME = null; avviso(tr("raccolta.library_updated", "Library updated")); } else if (x.errore) avviso(x.errore, "errore");
    }
    P.raccolta();
  };
  if ($("#b-dest-pred")) $("#b-dest-pred").onclick = async () => { const r = await fai("raccolta_destinazione_predefinita"); if (!r.ok && r.errore) avviso(r.errore, "errore"); P.raccolta(); };
  $("#b-agg-cart").onclick = async () => { const r = await fai("raccolta_aggiungi"); if (r.ok) { avviso(tr("raccolta.folder_added", "Folder added")); P.raccolta(); } };
  $$("[data-suggerita]").forEach((b) => b.onclick = async () => { await fai("raccolta_aggiungi", { percorso: b.dataset.suggerita }); P.raccolta(); });
  $$("[data-togli-cart]").forEach((b) => b.onclick = async () => { await fai("raccolta_togli", { percorso: b.dataset.togliCart }); P.raccolta(); });
  $$("[data-modo]").forEach((b) => b.onclick = async () => {
    $$(`[data-modo="${CSS.escape(b.dataset.modo)}"]`).forEach((x) => x.classList.toggle("attivo", x === b));
    await fai("raccolta_modo", { percorso: b.dataset.modo, modo: b.dataset.valore === tr("raccolta.copy", "Copy") ? "copia" : "sposta" });
    avviso(tr("raccolta.saved", "Saved"));
  });
  $$("[data-ok-gruppo]").forEach((b) => b.onclick = async () => {
    const voci = b.dataset.okGruppo.split(",").map((i) => d.dubbi[+i]);
    if (!await conferma(tr("raccolta.group_confirm", "Move {count} files of {name}, season {season}, with the proposed names?").replace("{count}", voci.length)
      .replace("{name}", voci[0].serie).replace("{season}", voci[0].stagione), tr("raccolta.accept", "Accept"))) return;
    fai("raccolta_conferma_gruppo", { voci: voci.map((v) => ({ sorgente: v.sorgente, revisione: v.revisione })) });
  });
  $$("[data-ok]").forEach((b) => b.onclick = () => fai("raccolta_conferma", { sorgente: d.dubbi[+b.dataset.ok].sorgente, revisione: d.dubbi[+b.dataset.ok].revisione }));
  $$("[data-sostituisci]").forEach((b) => b.onclick = async () => {
    const v = d.dubbi[+b.dataset.sostituisci];
    if (await conferma(tr("raccolta.replace_confirm", "Put the new copy in place of the one in the library? The current one goes to quarantine and can be restored."), tr("raccolta.replace", "Replace…"))) fai("raccolta_sostituisci", { sorgente: v.sorgente, revisione: v.revisione, conferma: true });
  });
  if ($("#c-migliora")) $("#c-migliora").onchange = async (e) => {
    const casella = e.target;
    // accenderla vuol dire spostare file senza chiedere: lo dico prima
    if (casella.checked && !await conferma(tr("raccolta.best_on_confirm", "From now on the worse copy of a movie goes to quarantine by itself, without asking. Turn on?"), tr("raccolta.best_on", "Turn on"))) { casella.checked = false; return; }
    const r = await fai("imposta", { chiave: "raccolta_migliora", valore: casella.checked });
    if (r.ok) avviso(tr("raccolta.saved", "Saved")); else casella.checked = !casella.checked;
  };
  if ($("#b-doppioni")) $("#b-doppioni").onclick = () => fai("doppioni").then(() => P.raccolta());
  $$("[data-doppione]").forEach((b) => b.onclick = async () => {
    const c = d.doppioni[+b.dataset.doppione].copie[+b.dataset.copia];
    if (await conferma(tr("raccolta.duplicate_confirm", "Move {file} to quarantine? You can restore it from Manage quarantine.").replace("{file}", () => c.percorso), tr("raccolta.duplicate_remove", "Move to quarantine"))) fai("doppione_togli", { percorso: c.percorso, identita: c.identita, conferma: true });
  });
  $$("[data-ignora]").forEach((b) => b.onclick = async () => { await fai("raccolta_ignora", { sorgente: d.dubbi[+b.dataset.ignora].sorgente, revisione: d.dubbi[+b.dataset.ignora].revisione }); if (ancoraQui("raccolta")) P.raccolta(); });
  $$("[data-checose]").forEach((b) => b.onclick = () => cheCose(d, +b.dataset.checose, (b.dataset.gruppo || "").split(",").filter(Boolean).map(Number)));
  $$("[data-riguarda]").forEach((b) => b.onclick = async () => { const r = await fai("raccolta_riguarda", { sorgente: d.lasciati[+b.dataset.riguarda].sorgente }); if (r.ok) { avviso(tr("raccolta.again_done")); if (ancoraQui("raccolta")) P.raccolta(); } });
  seguiArrivi(d);
  $$("[data-annulla]").forEach((b) => b.onclick = async () => {
    const o = d.storico.find((x) => x.i === +b.dataset.annulla);
    if (!o || !ancoraQui("raccolta")) return;
    const r = await fai("raccolta_annulla", { i: o.i, nuovo: o.nuovo, revisione: o.revisione });
    if (r.ok) { avviso(r.avviso || tr("raccolta.undone", "Undone: {name}").replace("{name}", o.nuovo), r.avviso ? "errore" : undefined); HOME = null; P.raccolta(); }
  });
});

// ================================================================== Controllo file
P.controllo = () => apri(async () => {
  if (!ancoraQui("controllo")) return;
  const d = await pagina("controllo");
  if (!ancoraQui("controllo")) return;
  if (!d.cartella) return paginaSenzaCartella(tr("files.title", "File check"));
  const az = `${TELEFONO ? "" : `<a class="bp" href="#/anteprima">${tr("preview.title", "File names")}</a>`}${bp(tr("files.sync_subtitles", "Sync subtitles"), 'id="b-sinc"')}${bp(IC.scudo + tr("files.scan_library", "Scan library"), 'id="b-contr"', "primario")}${bOpzioni("controllo")}`;
  const scelte = opzioniPagina("controllo", `<div class="opzione" style="cursor:default;align-items:center"><span class="testo-op">${tr("files.account_title")}<small>${tr(d.account ? "files.account_on" : "files.account_off")}</small></span>${bp(d.account ? tr("settings.cambia", "Change…") : IC.chiave + tr("settings.attiva", "Turn on…"), 'id="b-acc"', "piccolo")}</div>`);
  let corpo;
  if (!d.disponibile) corpo = `<div class="vuoto"><h2>${tr("files.need_ffmpeg_title", "The tools that read the file tracks are missing")}</h2>${tr("files.need_ffmpeg_body", "They come with CineFresh (ffprobe and ffmpeg): install it again.")}</div>`;
  else if (!d.risultati && !d.gruppi) corpo = `<div class="vuoto"><h2>${tr("files.scan_prompt_title", "Select “Scan library”")}</h2>${tr("files.scan_prompt_body", "I’ll read the audio, video and subtitle tracks of every file. The first scan takes a few minutes; afterwards, only new files are checked.")}</div>`;
  else {
    corpo = `<div class="kpi-fila"><div class="kpi"><b>${d.totale}</b><span>${tr("files.checked", "files checked")}</span></div><div class="kpi"><b>${d.perfetti}</b><span>${tr("files.perfect", "perfect")}</span></div>
      <div class="kpi spento"><b>${d.totale - d.perfetti}</b><span>${tr("files.issues", "with issues to review")}</span></div></div>` + d.gruppi.map((g) => {
      const audio = g.voci.filter((v) => v.audio), sub = g.voci.filter((v) => v.sub);
      const az = g.chiave === "tv" && audio.length ? bp(tr("web.fix_all_audio", "Fix audio for all ({count})").replace("{count}", audio.length), `data-audio-tutti="${g.chiave}"`, "primario piccolo")
        : g.chiave === "sub" ? bp(tr("web.download_all_subtitles", "Download for all ({count})").replace("{count}", sub.length), `data-sub-tutti="${g.chiave}"`, "primario piccolo") : "";
      return `<section class="riquadro"><div class="r-testa"><h3>${esc(g.titolo)}</h3>${etic(String(g.n), g.colore)}<div class="azioni">${az}</div></div>
        ${g.spiega ? `<p class="spiega">${esc(g.spiega)}</p>` : ""}
        <div class="righe" style="margin-top:10px">${g.voci.map((v) => `<div class="riga"><div class="corpo"><div class="t">${esc(v.rel)}</div>
          <div class="s ${g.colore === "dim" ? "" : "warn"}">${esc(v.problemi.join("  ·  "))}</div></div>
          <div class="fine">${g.chiave === "tv" && v.audio ? bp(tr("files.fix_audio", "Fix audio"), `aria-label="${tr("files.fix_audio_for", "Fix audio for {file}").replace("{file}", esc(v.rel))}" data-audio="${esc(v.percorso)}"`, "piccolo") : ""}
            ${v.sub ? bp(tr("files.download_subtitles", "Download subtitles"), `aria-label="${tr("files.download_subtitles_for", "Download subtitles for {file}").replace("{file}", esc(v.rel))}" data-sub="${esc(v.percorso)}"`, "piccolo") : ""}</div></div>`).join("")}</div></section>`;
    }).join("");
  }
  contenuto.innerHTML = `<div class="pagina pagina-std">${testa(tr("files.title", "File check"), tr("files.description", "Audio, subtitles and TV compatibility."), `<div class="azioni">${az}</div>`, tr("menu.strumenti", "Tools"))}${scelte}${corpo}</div>`;
  $("#b-contr").onclick = () => fai("controlla");
  $("#b-sinc").onclick = () => fai("sincronizza_sub");
  $("#b-acc").onclick = () => accountSottotitoli(d, P.controllo);
  const tutti = (k, campo) => d.gruppi.find((g) => g.chiave === k).voci.filter((v) => v[campo]).map((v) => v.percorso);
  const audio = async (percorsi) => {
    if (await conferma(tr("page.convert_audio_confirm", "Convert the DTS/TrueHD audio in {count} files to Dolby Digital Plus (supported by your TV). The video stays unchanged; the original goes to the Recycle Bin. About one minute per file.").replace("{count}", percorsi.length), tr("page.convert", "Convert"))) fai("sistema_audio", { percorsi });
  };
  const sub = async (percorsi) => { const r = await fai("sottotitoli", { percorsi }); if (r.account) accountSottotitoli(d, () => fai("sottotitoli", { percorsi })); };
  $$("[data-audio-tutti]").forEach((b) => b.onclick = () => audio(tutti(b.dataset.audioTutti, "audio")));
  $$("[data-sub-tutti]").forEach((b) => b.onclick = () => sub(tutti(b.dataset.subTutti, "sub")));
  $$("[data-audio]").forEach((b) => b.onclick = () => audio([b.dataset.audio]));
  $$("[data-sub]").forEach((b) => b.onclick = () => sub([b.dataset.sub]));
});
async function accountSottotitoli(d, poi) {
  const r = await chiedi(tr("page.subtitle_account_title", "OpenSubtitles account (free)"), tr("page.subtitle_account_instructions", "1. Register at opensubtitles.com.<br>2. Open “API consumers” in your profile, choose “New consumer” and copy the API key.<br>3. Enter your API key, username and password here. The password is encrypted with your Windows account. About 20 subtitles per day."),
    [{ testo: tr("page.api_key", "API key"), valore: d.os_chiave }, { testo: tr("page.username", "Username"), valore: d.os_utente }, { testo: tr("page.password", "Password"), tipo: "password", esempio: d.account ? tr("page.leave_blank_to_keep", "(leave blank to keep the saved one)") : "" }], tr("page.save_and_test", "Save and test"));
  if (!r) return;
  const x = await fai("account_sottotitoli", { chiave: r[0], utente: r[1], password: r[2] });
  if (x.ok) { avviso(tr("web.opensubtitles_connected", "OpenSubtitles account connected")); if (poi) poi(); }
}

// ================================================================== Cosa sta facendo
// ultimo tentativo di backup (riuscito, parziale, fallito, interrotto) con l'errore, se c'è
function testoEsitoBackup(d) {
  // andato bene: basta una riga. L'ultimo riuscito serve solo quando l'ultimo tentativo non lo è.
  if (d.backup_esito === "riuscito" && !isNaN(new Date(d.backup_tentativo))) return `<span style="color:var(--ok, #b5ea4e)">${tr("settings.last_backup", "Last backup")}: ${esc(quandoArrivato(d.backup_tentativo))}</span>`;
  return `${tr("settings.last_successful", "Last successful")}: ${esc(d.backup_ultimo)}${esitoBackup(d)}`;
}
async function aggiornaEsitoBackup() {
  const box = $("#bk-esito");
  if (!box) return;
  try {
    const d = await pagina("impostazioni");
    if (box === $("#bk-esito") && ancoraQui("impostazioni")) box.innerHTML = testoEsitoBackup(d);
  } catch (e) { /* conserva l'ultimo esito visualizzato */ }
}
function esitoBackup(d) {
  if (!d.backup_tentativo || !d.backup_esito) return "";
  const nomi = { riuscito: tr("activity.backup_succeeded", "riuscito"),
    parziale: tr("activity.backup_partial", "PARZIALE, non utilizzabile"),
    fallito: tr("activity.backup_failed", "non riuscito"),
    interrotto: tr("activity.backup_interrupted", "interrotto") };
  const quando = new Date(d.backup_tentativo);
  if (!isNaN(quando)) d = Object.assign({}, d, { backup_tentativo: quando.toLocaleString(LINGUA_WEB === "en" ? "en-US" : "it-IT", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) });
  const colore = d.backup_esito === "riuscito" ? "var(--ok, #b5ea4e)" : "var(--avviso, #f5a524)";
  return `<br><span style="color:${colore}">${tr("activity.last_backup_attempt", "Ultimo tentativo")}: ${esc(d.backup_tentativo)} · ${esc(nomi[d.backup_esito] || d.backup_esito)}</span>`
    + (d.backup_errore && d.backup_esito !== "riuscito" ? `<br><span class="mono" style="font-size:12px">${esc(d.backup_errore)}</span>` : "");
}
// «Raccolta: …», «Raccolta: …» -> un solo riquadro «Raccolta» con le sue voci (nell'ordine in cui arrivano)
const ICONE_SEZIONE = { Raccolta: IC.cartella, Telefono: IC.sinc, Backup: IC.copia };
function gruppiAttese(attese) {
  const gruppi = new Map();
  for (const t of attese || []) {
    const m = /^([^:]{2,30}):\s*(.+)$/.exec(t);
    const sezione = m ? m[1].trim() : "";
    const testo = m ? m[2].charAt(0).toUpperCase() + m[2].slice(1) : t;
    if (!gruppi.has(sezione)) gruppi.set(sezione, []);
    gruppi.get(sezione).push(testo);
  }
  return [...gruppi.entries()];
}
P.attivita = () => apri(async () => {
  if (!ancoraQui("attivita")) return;
  let d;
  try { d = await pagina("attivita"); } catch (e) { return; }
  if (!ancoraQui("attivita")) return;
  const primo = $("#att-pagina")?.dataset.lingua !== LINGUA_WEB;
  const html = `<div>
      <section class="riquadro"><div class="r-testa"><h3>${tr("activity.in_progress", "In progress")}</h3>${d.in_corso.length ? etic(String(d.in_corso.length), "info") : etic(tr("activity.idle", "Idle"), "ok")}</div>
        <div class="righe" style="margin-top:12px">${d.in_corso.length ? d.in_corso.map((v) => `<div class="riga"><span class="rotella" style="width:20px;height:20px;margin:0 6px;border-width:2px"></span>
          <div class="corpo"><div class="t">${esc(v.testo)}</div><div class="s">${esc(v.origine || tr("activity.origin", "Activity")) } · ${tr("activity.since", "since {time}").replace("{time}", esc(v.da))}${v.dettaglio ? " · " + esc(v.dettaglio) : ""}</div>${v.frazione != null ? `<div class="barra-av"><i style="width:${Math.max(0, Math.min(100, Math.round(v.frazione * 100)))}%"></i></div>` : ""}</div></div>`).join("")
          : `<div class="riga"><span class="ic-riga" style="background:rgba(181,234,78,.14);color:var(--ok)">${TICK}</span><div class="corpo"><div class="t">${tr("activity.nothing_idle", "Nothing: CineFresh is idle")}</div></div></div>`}</div></section>
      <section class="riquadro"><h3>${tr("activity.waiting", "Waiting")}</h3>
        <div class="righe" style="margin-top:12px">${d.guardando ? `<div class="riga"><span class="ic-riga">${ICONE.play}</span><div class="corpo"><div class="t">${tr("activity.watching", "You are watching something")}</div><div class="s">${d.basso_regime ? tr("activity.low_power", "Background tasks and phone copying are slowed down so they don’t interrupt playback") : tr("activity.wait_finish", "Collection and phone copying are waiting until playback ends")}</div></div></div>` : ""}
          ${gruppiAttese(d.attese).map(([sezione, voci]) => `<div class="riga riga-gruppo"><span class="ic-riga" style="background:var(--vetro);color:var(--tenue)">${ICONE_SEZIONE[sezione] || IC.orologio}</span>
            <div class="corpo">${sezione ? `<div class="t">${esc(({Raccolta:tr("raccolta.title","Collection"),Telefono:tr("impostazioni.telefono","Phone and TV")})[sezione] || sezione)}</div>` : ""}${voci.map((t) => `<div class="s gruppo-voce">${esc(t)}</div>`).join("")}</div></div>`).join("")}</div></section>
      </div><div class="colonne affiancate">
      <section class="riquadro"><h3>${tr("activity.recently_finished", "Recently finished")}</h3>
        <div class="righe" style="margin-top:12px">${d.finiti.length ? d.finiti.map((v) => `<div class="riga"><span class="etic ${v.ok ? "ok" : "bad"}">${esc(v.ora)}</span>
          <div class="corpo"><div class="t">${esc(v.testo)}</div><div class="s ${v.ok ? "" : "warn"}">${esc(v.durata)} · ${esc(v.origine || tr("activity.origin", "Activity"))}${v.ok ? "" : " · " + esc(v.esito)}</div></div></div>`).join("") : `<div class="mini-vuoto">${tr("activity.no_recent", "Nothing since you opened CineFresh.")}</div>`}</div></section>
      <section class="riquadro"><div class="r-testa"><h3>${tr("activity.disk_users", "Current disk activity")}</h3><div class="azioni">${bp(d.disco_in_corso ? tr("activity.checking", "Checking…") : IC.disco + tr("activity.check", "Check"), `id="b-disco" ${d.disco_in_corso ? "disabled" : ""}`, "piccolo")}</div></div>
        <div style="margin-top:14px">${d.disco ? (d.disco.length ? barre(d.disco.map((x) => ({ nome: x.nome, valore: x.mb, testo: x.mb + " MB/s" }))) : `<div class="mini-vuoto">${tr("activity.disk_read_failed", "Could not read disk activity.")}</div>`)
          : `<div class="mini-vuoto">${tr("activity.disk_prompt", "Select “Check” to see which programs are reading or writing most to disk and over the network.")}</div>`}</div></section>
    </div>`;
  if (primo) contenuto.innerHTML = `<div class="pagina pagina-std" id="att-pagina" data-lingua="${LINGUA_WEB}">${testa(tr("activity.title", "What CineFresh is doing"), tr("activity.description", "What CineFresh is doing right now."), "", tr("menu.strumenti", "Tools"))}<div id="att-corpo">${html}</div></div>`;
  else if ($("#att-corpo").innerHTML !== html) $("#att-corpo").innerHTML = html;
  $("#b-disco").onclick = () => fai("disco").then(() => P.attivita());
  clearTimeout(window.timerPagina);
  window.timerPagina = setTimeout(P.attivita, 2000);
});

// ================================================================== TV e streaming
const IC_PASSO = {
  autonomia: IC.live,
};
function passo(p) {
  const num = p.colore === "ok" && p.compatto ? TICK : (IC_PASSO[p.n] || esc(String(p.n)));
  const puls = (p.pulsanti || []).map((b) => bp(esc(b.testo), `data-st-azione='${esc(JSON.stringify(b))}'`, b.primario ? "primario" : "")).join("");
  return `<section class="riquadro ${p.compatto ? "compatto" : ""}"><div class="passo">
    <span class="num ${p.colore}">${num}</span>
    <div class="p-titolo"><b>${esc(p.titolo)}</b>${etic(p.stato, p.colore)}</div>
    <div class="p-azioni">${p.compatto ? bp(tr("streaming.details", "Details"), "data-apri-passo", "fantasma piccolo") : puls}</div>
    <div class="p-testo">${esc(p.testo)}</div>
    ${p.compatto && puls ? `<div class="p-azioni sotto">${puls}</div>` : ""}
  </div></section>`;
}
P.streaming = () => apri(async () => {
  if (!ancoraQui("streaming")) return;
  const d = await pagina("streaming");
  if (!ancoraQui("streaming")) return;
  const az = bp(d.controllo ? tr("streaming.checking", "Checking…") : IC.aggiorna + tr("streaming.recheck", "Recheck"), `id="b-ricontrolla" ${d.controllo ? "disabled" : ""}`) + (TELEFONO ? "" : bOpzioni("streaming"));
  const riep = d.pronta ? `<div class="riepilogo">${d.riepilogo.map((x) => `<span class="etic ${x.colore}"><span class="punto"></span>${esc(x.testo)}</span>`).join("")}
      ${d.problema && !TELEFONO ? `<a class="bp primario piccolo" href="#/impostazioni/${d.problema}">${tr("streaming.fix", "Fix")}</a>` : ""}</div>` : `<div class="riepilogo" aria-hidden="true" style="visibility:hidden"><span class="etic">&nbsp;</span></div>`;   // stesso spazio: le schede non si spostano sotto il dito
  contenuto.innerHTML = `<div class="pagina pagina-std">${testa(tr("streaming.title", "TV & Streaming"), tr("streaming.description", "Your library on the TV."), az, tr("menu.guarda", "Watch"))}
    ${TELEFONO ? "" : opzioniPagina("streaming", interr("riquadro_visione", d.riquadro, tr("settings.now_card", "Card of what is playing"), tr("settings.now_card_desc")))}
    ${riep}<div id="st-ora">${attendi(tr("streaming.loading_now", "Checking what is playing…"))}</div>${d.pronta ? passo(d.prova) : ""}</div>`;
  $("#b-ricontrolla").onclick = () => fai("streaming_controlla").then(() => setTimeout(P.streaming, 300));
  $$("[data-apri-passo]").forEach((b) => b.onclick = () => { const r = b.closest(".riquadro"); r.classList.toggle("aperto"); b.textContent = r.classList.contains("aperto") ? tr("web.chiudi", "Close") : tr("web.dettagli", "Details"); });
  $$("[data-st-azione]").forEach((b) => b.onclick = () => azioneStreaming(JSON.parse(b.dataset.stAzione)));
  oraStreaming();
  if (!d.pronta || d.controllo) setTimeout(() => { if (ancoraQui("streaming")) P.streaming(); }, 3000);
});
/** Impostazioni › Riposo del PC: chi può accendere il PC dalla rete. La scheda ci mette qualche secondo a rispondere. */
async function risveglioPc(attese = 0) {
  const el = $("#risveglio-pc"), rete = $("#rete-casa");
  if (!el) return;
  let r;
  try { r = await pagina("risveglio"); } catch (e) { el.innerHTML = `<p class="spiega">${tr("wake.unknown")}</p>`; return; }
  if (!el.isConnected) return;
  if (!r.pronta) { setTimeout(risveglioPc, 2500); return; }
  rete.hidden = !r.rete_pubblica;
  const occupato = r.controllo || attese > 0;   // tra la modifica e la rilettura della scheda passa un attimo in cui nessuno lavora
  const aperti = !!$("details[open]", el);
  const riga = (titolo, testo, destra) => `<div class="opzione" style="cursor:default;align-items:center"><span class="testo-op"><b style="font-weight:650">${titolo}</b><small>${testo}</small></span>${destra}</div>`;
  if (!r.cavo) el.innerHTML = riga(tr("wake.sleep"), tr(occupato ? "wake.back" : "wake.no_cable"), "");
  else if (!r.attivo) el.innerHTML = riga(tr("wake.sleep"), tr("wake.off_desc"), `<button type="button" class="bp piccolo primario" id="b-risveglio" ${occupato ? "disabled" : ""}>${occupato ? tr("settings.controllo", "Checking…") : tr("streaming.conf.enable_wake")}</button>${bp(tr("streaming.conf.already_works"), `data-risveglio="risveglio_ok" ${occupato ? "disabled" : ""}`, "fantasma piccolo")}`);
  else el.innerHTML = riga(tr("wake.sleep"), tr("wake.on_desc"), `<span class="etic ok"><span class="punto"></span>${tr("streaming.state.active")}</span>`)
    + (r.da_spento === null ? `<p class="spiega">${tr("wake.no_choice")}</p>`
      : `<label class="opzione"><span class="interr"><input type="checkbox" id="i-da-spento" ${r.da_spento ? "checked" : ""} ${occupato ? "disabled" : ""}><i></i></span><span class="testo-op">${tr("wake.from_off")}<small>${tr(occupato ? "wake.back" : "wake.from_off_desc")}</small></span></label>`);
  const blocco = $("#sospensione-bloccata");
  if (blocco) blocco.innerHTML = riga(tr("streaming.conf.wake_question"), tr("wake.blocked_desc"), bp(tr("wake.blocked"), 'data-risveglio="sblocca_sospensione"', "piccolo"));
  if (r.dettagli) el.innerHTML += `<details class="risveglio-dettagli"${aperti ? " open" : ""}><summary>${tr("wake.help")}</summary><p class="spiega">${esc(r.dettagli)}</p></details>`;
  $$("[data-risveglio]", el).concat($$("[data-risveglio]", rete), blocco ? $$("[data-risveglio]", blocco) : []).forEach((b) => b.onclick = async () => { b.disabled = true; const x = await fai(b.dataset.risveglio); risveglioPc(x.ok ? 2 : 0); });
  // Senza la conferma di Windows non cambia niente: si rilegge la scheda e l'interruttore dice com'è davvero.
  const manda = async (corpo) => { const x = await fai("risveglio", corpo); risveglioPc(x.ok ? 2 : 0); };
  if ($("#b-risveglio")) $("#b-risveglio").onclick = () => manda({});
  if ($("#i-da-spento")) $("#i-da-spento").onchange = (ev) => { ev.target.disabled = true; manda({ da_spento: ev.target.checked }); };
  if (occupato) setTimeout(() => risveglioPc(r.controllo ? 2 : attese - 1), 2000);
}
async function azioneStreaming(b) {
  const r = await fai(b.azione);
  if (r.ok && !r.lavoro) setTimeout(P.streaming, 400);
}
async function oraStreaming() {
  if (!ancoraQui("streaming")) return;
  let o;
  try { o = await pagina("streaming_ora"); } catch (e) { return; }
  const el = $("#st-ora");
  if (!el) return;
  const r = o.risorse;
  const gb = (n) => n >= 1024 ** 3 ? (n / 1024 ** 3).toFixed(1) + " GB" : (n / 1024 ** 2).toFixed(0) + " MB";
  const pannelloRisorse = r ? `<section class="riquadro"><div class="r-testa"><h3>${tr("streaming.pc_resources", "PC resources")}</h3><span class="etic ok">${tr("streaming.refresh_10s", "Refresh every 10 s")}</span></div>
    <div class="kpi-fila" style="margin-top:12px">${kpi(Math.round(r.cpu) + "%", "CPU")}${kpi(Math.round(r.ram_percent) + "%", "RAM · " + gb(r.ram_usata) + " / " + gb(r.ram_totale))}${kpi(Math.round(r.disco_percent) + "%", tr("streaming.disk_free", "Disk · free") + " " + gb(r.disco_libero))}</div>
    <p class="spiega" style="margin-top:12px">${tr("streaming.network", "Network")}: ${r.rete_rx_mbps.toFixed(1)} Mbps ${tr("streaming.receiving", "received")} · ${r.rete_tx_mbps.toFixed(1)} Mbps ${tr("streaming.sent", "sent")}.</p></section>` : "";
  const aSpazio = o.analisi_spazio;
  const pannelloSpazio = `<section class="riquadro"><div class="r-testa"><h3>${tr("streaming.library_space", "Library storage")}</h3>` +
    bp(o.spazio_in_corso ? tr("streaming.analysis_running", "Analysing…") : tr("streaming.analyse_space", "Analyse storage"), 'id="b-spazio-analizza" ' + (o.spazio_in_corso ? "disabled" : ""), "piccolo") +
    `</div>${aSpazio ? (aSpazio.errore ? `<p class="spiega">${esc(aSpazio.errore)}</p>` :
      `<div class="kpi-fila" style="margin-top:12px">${kpi(gb(aSpazio.totale_byte), tr("streaming.library_used", "Library used"))}${kpi(String(aSpazio.file_analizzati), tr("streaming.files_analysed", "Files analysed"))}${kpi(aSpazio.disco ? gb(aSpazio.disco.libero) : "—", tr("streaming.free_disk_space", "Free disk space"))}</div>
      <p class="spiega" style="margin-top:10px">${tr("streaming.read_only_analysis", "Read-only analysis: no files are moved, changed or deleted.")}${aSpazio.errori ? " " + tr("streaming.some_unreadable", "Some items could not be read:") + " " + aSpazio.errori + "." : ""}</p>` +
      (aSpazio.cartelle.length ? `<h4 style="margin-top:14px">${tr("streaming.folder_space", "Space by folder")}</h4><div class="righe">` +
        aSpazio.cartelle.map(x => `<div class="riga"><div class="corpo"><div class="t">${esc(x.nome)}</div></div><div class="fine">${gb(x.byte)}</div></div>`).join("") + '</div>' : '') +
      (aSpazio.file_grandi.length ? `<h4 style="margin-top:14px">${tr("streaming.largest_files", "Largest files")}</h4><div class="righe">` +
        aSpazio.file_grandi.map(x => `<div class="riga"><div class="corpo"><div class="t">${esc(x.nome)}</div><div class="s">${esc(x.percorso)}</div></div><div class="fine">${gb(x.byte)}</div></div>`).join("") + '</div>' : '')) :
      `<p class="spiega" style="margin-top:12px">${tr("streaming.space_scan_prompt", "Run a scan to see how much space your library uses, which folders are largest and the biggest files. The scan does not change your content.")}</p>`}</section>`;
  const n = o.rete || {};
  const pannelloRete = `<section class="riquadro"><div class="r-testa"><h3>${tr("streaming.network_devices", "Network and devices")}</h3>` +
    etic(n.profilo || tr("streaming.not_detected", "Not detected"), n.profilo === "Privata" ? "ok" : "warn") + '</div>' +
    `<div class="kpi-fila" style="margin-top:12px">${kpi(esc(n.ip || "—"), tr("streaming.local_ip", "Local IP"))}${kpi(String(n.conteggio || 0), tr("streaming.connected_devices", "Connected devices"))}</div>
    <p class="spiega" style="margin-top:10px">${tr("streaming.adapter", "Adapter")}: ${esc(n.scheda || tr("streaming.not_detected", "Not detected"))}${n.velocita ? " · " + esc(n.velocita) : ""}
    <br>${tr("streaming.active_sessions_note", "Only the devices with the app open are shown; no network scan is performed.")}
    </p></section>`;
  const pannelloErrori = `<section class="riquadro"><div class="r-testa"><h3>${tr("streaming.error_history", "Error history")}</h3>` +
    etic((o.errori || []).length ? tr("streaming.recent_errors", "{count} recent").replace("{count}", o.errori.length) : tr("streaming.no_errors", "No errors"), (o.errori || []).length ? "warn" : "ok") + '</div>' +
    ((o.errori || []).length ? `<div class="righe" style="margin-top:10px">` + o.errori.map((e) => `<div class="riga"><span class="ic-riga">${IC.ferma}</span><div class="corpo"><div class="t">${esc(e.descrizione)} · ${esc(e.livello)}</div><div class="s">${esc(e.quando)}<br>${esc(e.suggerimento)}</div></div></div>`).join("") + '</div>'
      : `<p class="spiega" style="margin-top:10px">${tr("streaming.no_recent_logs", "No recent warnings or errors in the logs.")}</p>`) + '</section>';
  const html = pannelloRisorse + pannelloSpazio + pannelloRete + pannelloErrori + `<section class="riquadro"><div class="r-testa"><h3>${tr("streaming.now_playing", "Now playing")}</h3>${o.visione.length ? etic(tr("streaming.playing_count", "{count} now").replace("{count}", o.visione.length), "bad") : ""}</div>
        <div class="righe" style="margin-top:12px">${o.visione.length ? o.visione.map((x) => `<div class="riga"><span class="ic-riga" style="background:rgba(255,77,109,.16);color:var(--accento-2)">${IC.live}</span>
          <div class="corpo"><div class="t">${esc(x.titolo)}</div><div class="s">${tr("streaming.on_device", "on")} ${esc(x.dove)} · ${tr("streaming.at_minute", "at minute")} ${x.minuto}</div></div>
          <div class="fine">${x.altri.map((d) => bp(tr("streaming.move_to", "Move to") + " " + esc(d.nome), `data-sposta-da="${esc(x.sessione)}" data-sposta-a="${esc(d.sessione)}"`, "piccolo")).join("")}</div></div>`).join("")
          : `<div class="mini-vuoto">${tr("streaming.nobody_watching", "Nobody is watching anything right now.")}</div>`}</div></section>
      <section class="riquadro"><h3>${tr("streaming.connected_apps", "Connected devices")}</h3>
        <div class="righe" style="margin-top:12px">${o.dispositivi.length ? o.dispositivi.map((d) => `<div class="riga"><span class="ic-riga">${/tv|tizen|samsung|webos/i.test(d.nome + d.app) ? ICONE.tv : (/iphone|android|mobile|swiftfin|findroid/i.test(d.nome + d.app) ? ICONE.tel : ICONE.pc)}</span>
          <div class="corpo"><div class="t">${esc(d.nome)}</div><div class="s">${esc(d.app)}${d.guarda ? " · " + tr("streaming.watching", "watching") : ""}</div></div></div>`).join("")
          : `<div class="mini-vuoto">${tr("streaming.no_active_devices", "No device has the app open (TV, phone or browser).")}</div>`}</div>
        <p class="spiega" style="margin-top:14px">${tr("streaming.start_on_device", "To start a film or episode on a device, select “Watch on…” from its card.")}</p></section>`;
  if (el.innerHTML !== html) {
    el.innerHTML = html;
    $$("[data-sposta-da]", el).forEach((b) => b.onclick = () => fai("sposta", { da: b.dataset.spostaDa, a: b.dataset.spostaA }).then((r) => { if (r.ok) avviso(tr("streaming.moved", "Moved")); }));
    $("#b-spazio-analizza")?.addEventListener("click", async () => {
      const r = await fai("analizza_spazio");
      if (r && r.ok === false) avviso(r.errore || tr("streaming.analysis_start_failed", "Could not start the analysis"), "errore");
    });
  }
  clearTimeout(window.timerPagina);
  window.timerPagina = setTimeout(oraStreaming, 10000);
}
// «Cinema in tasca» non c'è più: chi aveva salvato il collegamento arriva alle impostazioni del telefono.
P.telefono = () => { location.replace("#/impostazioni/telefono"); };
// ------------------------------------------------------------------ anteprima dei nomi
P.anteprima = () => apri(async () => {
  if (!ancoraQui("anteprima")) return;
  let d = await pagina("anteprima");
  if (!ancoraQui("anteprima")) return;
  if (d.ferma) { await fai("anteprima"); d = { pronta: false }; }
  const az = `${bp(ICONE.indietro + tr("files.title", "File check"), 'data-torna', "fantasma")}`;
  if (!d.pronta) {
    contenuto.innerHTML = `<div class="pagina pagina-std">${testa(tr("preview.title", "Name preview"), "", az, tr("raccolta.title", "Collection"))}${attendi(tr("preview.checking_online", "Checking names online…"))}</div>`;
    $("[data-torna]").onclick = () => { location.hash = "#/controllo"; };
    window.timerPagina = setTimeout(P.anteprima, 2000);
    return;
  }
  contenuto.innerHTML = `<div class="pagina pagina-std">${testa(tr("preview.title", "Name preview"), tr("preview.description", "Only checked files are renamed. Files verified online are preselected; check uncertain ones only if they are correct. You can edit a show name in its box. Your choices are remembered."), az, tr("raccolta.title", "Collection"))}
    <div class="riepilogo">${etic(d.sicuri + " " + tr("preview.verified", "verified"), "ok")}${etic(d.dubbi + " " + tr("preview.to_check", "to check"), "warn")}${etic(d.esclusi + " " + tr("preview.left_unchanged", "left unchanged"), "dim")}</div>
    ${d.gruppi.map((g, gi) => `<section class="riquadro"><div class="r-testa">${g.film ? `<h3>${tr("menu.film", "Movies")}</h3>` : `<span style="color:var(--tenue)">${tr("menu.serie_tv", "TV Shows")}</span><input class="campo" style="width:340px" data-nome-serie="${esc(g.nome)}" value="${esc(g.nome)}">`}
        ${etic(g.dubbio ? tr("preview.to_check", "to check") : tr("preview.verified_online", "verified online"), g.dubbio ? "warn" : "ok")}</div>
      <div style="margin-top:8px">${g.voci.map((v) => `<label class="spunta"><input type="checkbox" data-rel="${esc(v.rel)}" ${v.spuntato ? "checked" : ""}>
        <span class="corpo"><b>${esc(v.nuovo)}</b><small class="${v.dubbio ? "warn" : ""}">${tr("preview.was", "was")}: ${esc(v.originale)}${v.motivo ? "  ·  " + esc(v.motivo) : ""}</small></span></label>`).join("")}</div></section>`).join("")
      || `<div class="vuoto"><h2>${tr("preview.none_found", "No recognised TV shows or movies in this folder")}</h2></div>`}
    <div class="azioni" style="position:sticky;bottom:20px;justify-content:flex-end;gap:10px;padding:14px;border-radius:18px;background:rgba(22,22,32,.9);border:1px solid var(--bordo);backdrop-filter:blur(18px)">
      ${d.annulla_pc ? bp(IC.annulla + tr("preview.undo_pc", "Undo PC sorting"), 'id="ant-annulla"', "fantasma") : ""}<span style="flex:1"></span>
      ${bp(tr("preview.save_sort_pc", "Save and sort on PC too"), 'id="ant-pc"')}${bp(tr("preview.save_choices", "Save choices"), 'id="ant-salva"', "primario")}</div>
  </div>`;
  $("[data-torna]").onclick = () => { location.hash = "#/controllo"; };
  const scelte = () => ({
    spunte: Object.fromEntries($$("[data-rel]").map((c) => [c.dataset.rel, c.checked])),
    nomi: Object.fromEntries($$("[data-nome-serie]").map((c) => [c.dataset.nomeSerie, c.value])),
  });
  $("#ant-salva").onclick = async () => { await fai("anteprima_salva", scelte()); avviso(tr("web.choices_saved_rechecking", "Choices saved: checking again")); P.anteprima(); };
  $("#ant-pc").onclick = async () => { const r = await fai("anteprima_riordina", scelte()); if (r.ok) location.hash = "#/controllo"; };
  if ($("#ant-annulla")) $("#ant-annulla").onclick = async () => { const r = await fai("anteprima_annulla_pc"); if (r.ok) { avviso(tr("web.reorder_cancelled", "Reordering cancelled")); location.hash = "#/controllo"; } };
});

const scelteImpianto = () => [["", tr("settings.sound_unset", "Not chosen")], ["casse", tr("settings.sound_speakers", "TV speakers")], ["soundbar", "Soundbar"], ["5.1", tr("settings.sound_system", "{n} system").replace("{n}", "5.1")],
  ["7.1", tr("settings.sound_system", "{n} system").replace("{n}", "7.1")], ["cuffie", tr("settings.sound_headphones", "Headphones")]];
// Le spiegazioni lunghe: si legge la prima frase, il resto a richiesta.
function accorciaSpiegazioni(radice) {
  for (const el of radice.querySelectorAll(".testo-op small")) {
    const testo = el.textContent.trim(), fine = testo.search(/[.!](\s|$)/);
    if (el.children.length || testo.length < 110 || fine < 20 || fine > 130 || testo.length - fine < 20) continue;
    const resto = document.createElement("span"), b = document.createElement("button");
    resto.hidden = true; resto.textContent = testo.slice(fine + 1);
    b.type = "button"; b.className = "di-piu"; b.textContent = tr("impostazioni.di_piu", "More"); b.setAttribute("aria-expanded", "false");
    b.onclick = (ev) => { ev.preventDefault(); resto.hidden = !resto.hidden; b.setAttribute("aria-expanded", String(!resto.hidden)); b.textContent = resto.hidden ? tr("impostazioni.di_piu", "More") : tr("impostazioni.di_meno", "Less"); };
    el.replaceChildren(testo.slice(0, fine + 1), resto, " ", b);
  }
}
// ================================================================== Impostazioni
let richiestaImpostazioni = 0;
const OPZIONI_NELLE_PAGINE = () => [
  { pag: "raccolta", nome: tr("raccolta.title"), titoli: [tr("raccolta.automatic"), tr("raccolta.where_to"), tr("raccolta.source")].concat(TELEFONO ? [] : [tr("raccolta.best_switch")]) },
  { pag: "consigliati", nome: tr("menu.consigliati"), titoli: [tr("settings.other_recs")] },
  { pag: "da_recuperare", nome: tr("menu.da_recuperare"), titoli: [tr("settings.recupera_nuovi")] },
  { pag: "uscite", nome: tr("menu.uscite"), titoli: [tr("page.extra_toggle")] },
  { pag: "coda", nome: tr("menu.coda"), titoli: [tr("queue.suggest")] },
  { pag: "controllo", nome: tr("files.title"), titoli: [tr("files.account_title")] },
].concat(TELEFONO ? [] : [{ pag: "streaming", nome: tr("streaming.title"), titoli: [tr("settings.now_card")] }]);
P.impostazioni = (sezioneIniziale = "generale") => apri(async () => {
  if (!ancoraQui("impostazioni")) return;
  const richiesta = ++richiestaImpostazioni;
  const d = await pagina("impostazioni");
  // Una risposta in ritardo non deve coprire la pagina aperta nel frattempo.
  if (!ancoraQui("impostazioni") || richiesta !== richiestaImpostazioni) return;
  // [vale]: a chi serve la scelta, quando non è per tutti.
  const sez = (titolo, html, id = "", vale = "") => `<section class="riquadro" ${id}><h3>${esc(titolo)}${vale ? ` <span class="etic vale">${esc(vale)}</span>` : ""}</h3><div style="margin-top:8px">${html}</div></section>`;
  // Quello che si tocca una volta e poi mai più: c'è, ma chiuso e in fondo.
  const rare = (html, aperto = false) => html ? `<details class="riquadro rare" ${aperto ? "open" : ""}><summary><h3>${tr("impostazioni.rare", "Rarely used")}</h3><small>${tr("impostazioni.rare_desc")}</small></summary><div>${html}</div></details>` : "";
  const soloQui = tr(TELEFONO ? "impostazioni.solo_telefono" : "impostazioni.solo_pc"), soloTv = tr("impostazioni.solo_tv");
  // Le righe che servono solo se una scelta è accesa: spenta quella, spariscono.
  const seAcceso = (chiavi, html) => `<div class="dipende" data-se="${chiavi}">${html}</div>`;
  const spiegata = (chiave) => tr("settings.hint." + chiave, "");
  const voce = (titolo, testo, destra) => `<div class="opzione" style="cursor:default;align-items:center"><span class="testo-op"><b style="font-weight:650">${esc(titolo)}</b><small>${testo}</small></span>${destra}</div>`;
  const selettore = (titolo, descrizione, chiave, valore, opzioni) => `<div class="opzione" style="cursor:default;align-items:center"><span class="testo-op"><b style="font-weight:650">${titolo}</b><small>${descrizione}</small></span><select class="campo" style="width:auto;min-width:190px" data-sel="${chiave}">${opzioni.map(([v,t])=>`<option value="${v}"${v===valore?" selected":""}>${t}</option>`).join("")}</select></div>`;
  const opzioni = (elenco) => (elenco || []).map((o) => o.tipo === "si_no" ? interr(o.chiave, o.valore, o.testo, spiegata(o.chiave))
    : o.tendina ? selettore(o.testo, "", o.chiave, o.valore, [...new Set([...o.valori, o.valore])].map((v) => [v, v]))
    : `<div class="opzione" style="cursor:default;align-items:center"><span class="testo-op"><b style="font-weight:650">${esc(o.testo)}</b><small>${spiegata(o.chiave)}</small></span>${o.personalizzabile ? sceltaMinuti(o) : segmenti(o.chiave, o.valori, o.valore, "data-segmento", o.nomi)}</div>`);
  const ICONE_GRUPPI = { generale: IC.cursori, visione: IC.guarda, riposo: IC.luna, pulizia: IC.scopa, notifiche: IC.campana, telefono: IC.telefono, profili: IC.persona, backup: IC.scudo, avanzate: IC.chiave };
  const gruppi = [
    ["generale",tr("impostazioni.generale","Generale")],["visione",tr("impostazioni.visione","Visione")],["riposo",tr("impostazioni.riposo","Riposo del PC")],["pulizia",tr("impostazioni.pulizia","Spazio sul disco")],
    ["notifiche",tr("impostazioni.notifiche","Notifiche")],["telefono",tr("impostazioni.telefono","Telefono e TV")],["profili",tr("impostazioni.profili","Profili")],["backup",tr("impostazioni.backup","Backup e aggiornamenti")],["avanzate",tr("impostazioni.avanzate","Avanzate")]
  ].filter(([id]) => id !== "riposo" || (d.riposo.notte || []).length);
  const sezione = (id, contenutoSezione) => `<section class="impostazioni-pannello" id="impostazioni-${id}" data-sezione-pannello="${id}" hidden><h2 class="impostazioni-titolo">${gruppi.find((g) => g[0] === id)[1]}</h2><p class="impostazioni-scopo">${tr(`impostazioni.${id}_desc`)}</p>${contenutoSezione}</section>`;
  const linguaScelta = selettore(tr("lingua.titolo", "Lingua dell'app"), tr("lingua.descrizione", "Applica subito. «Come Windows» segue la lingua del PC."), "lingua", d.lingua || "it",
    [["auto",tr("lingua.windows","Come Windows")],["it",tr("lingua.italiano","Italiano")],["en",tr("lingua.inglese","English")]]);
  const libreria = sez(tr("settings.libreria","Libreria"),
    voce(tr("settings.cartella_film","Cartella dei film e delle serie"), `<span class="mono">${esc(d.cartella_media || tr("settings.non_scelta","non scelta"))}</span>`, bp(IC.cartella + tr("settings.cambia","Cambia…"), `id="b-cart"`, "piccolo"))
    + voce(tr("settings.tutto_italiano"), tr(d.tmdb ? "settings.tmdb_attiva" : "settings.tmdb_serve"), bp(d.tmdb ? TICK + tr("settings.attivo","Attivo") : IC.chiave + tr("settings.attiva","Attiva…"), 'id="b-tmdb"', d.tmdb ? "piccolo" : "primario piccolo")));
  const numeri = (titolo, testo, chiave, valori, nome) => selettore(titolo, testo, chiave, String(d[chiave]), valori.map((n) => [String(n), nome(n)]));
  const secondi = (n) => tr("settings.seconds", "{n} seconds").replace("{n}", n);
  const generaleRare = TELEFONO ? "" : voce(tr("start.settings", "First setup"), tr("start.settings_desc"), `<a class="bp piccolo" href="#/inizio">${tr("start.open", "Open")}</a>`)
    + voce(tr("settings.restart_app", "Restart CineFresh"), tr("settings.restart_app_desc"), bp(IC.aggiorna + tr("settings.restart_app", "Restart CineFresh"), 'id="b-riavvia-mycinema"', "piccolo"));
  const comandi = sez(tr("settings.controls", "Controls and next episode"), `<p class="spiega">${tr("settings.controls_desc")}</p>`
    + numeri(tr("settings.jump", "Back and forward keys"), tr("settings.jump_desc"), "salto_s", [5, 10, 15, 30], secondi)
    + numeri(tr("settings.next_after", "Next episode"), tr("settings.next_after_desc"), "prossimo_dopo", [0, 5, 10, 15, 30], (n) => n ? tr("settings.next_in", "Starts after {n} seconds").replace("{n}", n) : tr("settings.next_manual", "Only when I choose it"))
    + interr("salta_sigle", d.salta_sigle, tr("player.auto_skip", "Skip intros automatically"), tr("settings.skip_desc")), "", soloQui);
  const avvio = sez(tr("settings.avvio_sezione","Avvio e sottofondo"),
    interr("avvio", d.avvio, tr("settings.avvio","Avvia con Windows"), tr("settings.avvio_desc","Parte nascosto all'accensione, con l'icona vicino all'orologio: raccolta dei download, avvisi delle uscite e PC sveglio mentre guardi funzionano anche a finestra chiusa. Consigliato."), "data-avvio")
    + interr("sfondo", d.sfondo, tr("settings.sfondo","Chiudendo la finestra resta in sottofondo"), tr("settings.sfondo_desc","La X nasconde la finestra invece di chiudere il programma. Per uscire: tasto destro sull'icona › Esci.")));
  const audioTv = sez(tr("settings.sound", "Sound"), selettore(tr("settings.sound_tv", "What you hear the TV with"), tr("settings.sound_tv_desc"), "impianto", d.impianto || "", scelteImpianto()), "", soloTv);
  const sottotitoli = sez(tr("player.subtitles", "Sottotitoli"), interr("sottotitoli_forzati", d.sottotitoli_forzati, tr("settings.forced_subs"), tr("settings.forced_subs_desc"))
    + selettore(tr("settings.subs_longer"), tr("settings.subs_longer_desc"), "sottotitoli_extra", String(d.sottotitoli_extra), [["0", tr("settings.subs_normal")], ["1", tr("settings.subs_plus1")], ["2", tr("settings.subs_plus2")]]), "", soloQui);
  const perChiave = Object.fromEntries(["ore", "notte", "giorno", "spegni", "sonno"].flatMap((g) => (d.riposo[g] || []).map((o) => [o.chiave, opzioni([o])[0]])));
  const riga = (...chiavi) => chiavi.map((k) => perChiave[k] || "").join("");
  const addormentato = sez(tr("settings.asleep"), `<p class="spiega">${tr("settings.asleep_desc")}</p>${riga("sonno_attivo", "sonno_film")}${seAcceso("sonno_attivo sonno_film", riga("sonno_quando"))}`);
  const riposo = perChiave.notte ? sez(tr("settings.night"), `<p class="spiega">${tr("settings.night_desc")}</p>${riga("notte")}${seAcceso("notte", riga("notte_min"))}`)
    + sez(tr("settings.day"), `<p class="spiega">${tr("settings.day_desc")}</p>${riga("sospendi_da_solo")}${seAcceso("sospendi_da_solo", riga("riposo_min"))}${riga("sveglio_streaming")}<div id="sospensione-bloccata"></div>`)
    + sez(tr("settings.night_hours"), `<p class="spiega">${tr("settings.night_hours_desc")}</p>${riga("notte_da", "notte_a")}`) + sez(tr("wake.title"), `<div id="risveglio-pc"><p class="spiega">${tr("settings.controllo", "Checking…")}</p></div>`)
    + rare(riga("torna_a_dormire") + riga("spegni_forzato") + (perChiave.spegni_forzato ? `<p class="spiega">${tr("settings.power_off_desc")}</p>` : "")) : "";
  const pulizia = sez(tr("settings.pulizia_auto","Pulizia automatica"), `<p class="spiega attenzione" id="pul-ferma" hidden></p>` +
    interr("auto_cancella", d.auto_cancella, tr("settings.auto_cancella","Cancella da solo quello che hai già visto"), tr("settings.auto_cancella_desc","Episodi: quando hai visto anche il successivo. Serie finita: anche l'ultimo. Mai quelli che hai scelto di tenere, né gli episodi andati avanti mentre dormivi."))
    + seAcceso("auto_cancella", numeri(tr("settings.keep_behind", "Watched episodes to keep"), tr("settings.keep_behind_desc"), "auto_cancella_dopo", [1, 2, 3, 5, 99], (n) => n === 99 ? tr("settings.keep_all") : n === 1 ? tr("settings.keep_one", "The last one") : tr("settings.keep_n", "The last {n}").replace("{n}", n))
    + selettore(tr("settings.film_finiti","Film finiti e finale di una serie"), tr("settings.film_finiti_desc","Quando li cancello dopo che li hai finiti."), "cancella_finiti", ["subito", "mai"].includes(d.cancella_finiti) ? d.cancella_finiti : "giorno", [["subito",tr("settings.subito","Subito")],["giorno",tr("settings.giorno_dopo","Il giorno dopo")],["mai",tr("settings.never")]]))
    + `<div class="opzione" style="cursor:default;align-items:center"><span class="testo-op"><b style="font-weight:650">${tr("settings.gia_visti","Già visti ancora sul disco")}</b><small id="pul-info">${tr("settings.controllo","Controllo…")}</small></span>${bp(IC.scopa + tr("settings.scegli_cancellare","Scegli cosa cancellare…"), 'id="b-pulizia" disabled', "piccolo")}</div>`
    + (TELEFONO ? "" : `<div class="opzione" id="pul-partenza" style="cursor:default;align-items:center" hidden><span class="testo-op"><b style="font-weight:650">${tr("settings.leaving")}</b><small></small></span>${bp(tr("settings.recovered_choose", "Choose…"), 'id="b-partenza"', "primario piccolo")}</div>`)
    + (TELEFONO ? "" : `<div class="opzione" id="pul-da-soli" style="cursor:default;align-items:center" hidden><span class="testo-op"><b style="font-weight:650">${tr("settings.alone")}</b><small>${tr("settings.alone_desc")}</small></span>${bp(tr("settings.recovered_choose", "Choose…"), 'id="b-da-soli"', "primario piccolo")}</div>`)
    + (TELEFONO ? "" : `<div class="opzione" id="pul-recuperati" style="cursor:default;align-items:center" hidden><span class="testo-op"><b style="font-weight:650">${tr("settings.recovered_titles", "Recovered titles")}</b><small>${tr("settings.recovered_titles_desc", "Windows went back in time and these came back as watched. I delete them only if you say yes.")}</small></span>${bp(tr("settings.recovered_choose", "Choose…"), 'id="b-recuperati"', "piccolo")}</div>`)
    ) + sez(tr("settings.da_parte"), interr("pulizia_cestino", d.pulizia_cestino, tr("settings.cestino","Quarantena recuperabile"), tr("settings.cestino_desc"))
    + numeri(tr("settings.quarantine_days", "Empty the quarantine after"), tr("settings.quarantine_days_desc"), "quarantena_giorni", [1, 3, 7, 14, 30], (n) => n === 1 ? tr("settings.one_day", "1 day") : tr("settings.n_days", "{n} days").replace("{n}", n))
    + (TELEFONO ? "" : voce(tr("settings.quarantine_manage","Gestisci quarantena"), tr("settings.quarantine_manage_desc","Restore or permanently delete the videos set aside, one at a time or all together."), bp(tr("start.open", "Open"), 'id="b-quarantena"', "piccolo"))));
  const notificheWindows = sez(tr("settings.notifiche_windows","Notifiche di Windows"),
    interr("notifiche", d.notifiche, tr("settings.avvisi_windows"), tr("settings.notifiche_windows_desc","Nuovi episodi usciti, arrivi dalla raccolta, cose già viste da cancellare, fine della copia sul telefono.")
      + (d.icona ? "" : ` <span style="color:var(--attenzione)">${tr("settings.icona_non_disponibile","L&#39;icona vicino all&#39;orologio non è disponibile in questa installazione.")}</span>`)));
  // MyCinema does the alerts by itself. ntfy is somebody else's app: off, apart, and never contacted until chosen.
  const notificheTelefono = sez(tr("settings.notifiche_telefono","Sul telefono"),
    `<p class="s">${tr("settings.avvisi_app","Li mostra l'app Android di CineFresh, senza altri programmi. Si spengono dalle Impostazioni dell'app.")}</p>`
    + interr("riepilogo_settimana", d.riepilogo_settimana, tr("settings.riepilogo","Riepilogo della domenica sera"), tr("settings.riepilogo_desc","Cosa hai visto, cosa è arrivato, cosa esce nei prossimi giorni.")))
    + rare(interr("ntfy_attivo", d.ntfy_attivo, tr("settings.ntfy_usa","Usa anche ntfy"), tr("settings.ntfy_cose","È un'app gratuita di terzi, non fa parte di CineFresh: gli avvisi passano dai suoi server. Utile fuori casa o su iPhone; finché è spento CineFresh non lo contatta."))
    + (d.ntfy_attivo ? `<p class="s">${tr("settings.ntfy_istruzioni","Installa l'app «ntfy» (Play Store o App Store), premi + e iscriviti a questo nome: ")} ${d.ntfy_nome ? `<b class="mono" style="color:var(--testo)">${esc(d.ntfy_nome)}</b>` : `<b>${tr("settings.ntfy_find_name", "You can find it in CineFresh on your PC")}</b>`}. ${tr("settings.ntfy_privacy_note", "Keep it private: anyone who knows it can read the notifications.")}</p>`
    + `<div class="azioni" style="gap:8px;margin:6px 0 10px">${d.ntfy_nome ? bp(IC.copia + tr("settings.ntfy_copia","Copia il nome"), 'id="b-ntfy-copia"', "piccolo") : ""}${bp(IC.campana + tr("settings.ntfy_test","Invia una prova"), 'id="b-ntfy-prova"', "piccolo")}</div>` : ""), d.ntfy_attivo);
  const reteCasa = TELEFONO ? "" : `<div id="rete-casa" hidden><section class="riquadro"><h3>${tr("streaming.conf.home_network")}</h3>${voce(tr("streaming.sum.public_network"), tr("streaming.body.public_network") + tr("streaming.body.private_network"), bp(tr("streaming.conf.make_private"), 'data-risveglio="rete_privata"', "primario piccolo"))}</section></div>`;
  const telefono = reteCasa + `<div id="sez-telefono-web"><div id="tw-corpo" data-riquadri>${attendi("…")}</div></div>`;
  const profili = sezProfili(d.profili, sez);
  const backup = sez(tr("settings.backup","Backup"),
    interr("backup_auto", d.backup_auto, tr("settings.backup_auto","Backup automatico ogni giorno"), `${tr("settings.backup_desc","Impostazioni, visti, coda e dati di CineFresh. Pochi MB, tiene gli ultimi 7.")}<br>${tr("settings.folder", "Folder")}: <span class="mono">${esc(d.backup_cartella)}</span><br><span id="bk-esito">${testoEsitoBackup(d)}</span>${TELEFONO ? "" : `<br><span id="bk-disco">${tr("settings.backup_disk_checking", "Checking the backup disk…")}</span>`}`)
    + `<div class="azioni" style="gap:8px;margin-top:8px">${bp(tr("settings.fai_ora","Fai ora"), 'id="b-bk-ora"', "primario piccolo")}${bp(IC.cartella + tr("settings.scegli_cartella","Scegli cartella…"), 'id="b-bk-cart"', "piccolo")}${bp(tr("settings.apri","Apri"), `data-apri-cartella="${esc(d.backup_cartella)}"`, "piccolo")}${bp(IC.annulla + tr("settings.ripristina","Ripristina…"), 'id="b-bk-ripr"', "piccolo")}</div>`);
  const testoDisco = (x) => x === true ? tr("settings.backup_disk_distinct", "Separate disk detected") : x === false ? tr("settings.backup_disk_same", "Same disk: not independent") : tr("settings.backup_disk_unknown", "Disk independence not verified");
  const verificaStorico = !TELEFONO && d.verifica_storico ? sez(tr("settings.history_review","Verifica storico"), voce(tr("settings.history_state"), tr(d.verifica_storico.errore ? "settings.history_review_error" : d.verifica_storico.conflitto ? "settings.history_review_conflict" : "settings.history_review_clear"), d.verifica_storico.conflitto ? bp(tr("settings.history_check"), 'id="b-verifica-storico"', "piccolo") : "") + (!d.verifica_storico.errore && !d.verifica_storico.conflitto && d.verifica_storico.revisione > 0 ? voce(tr("settings.history_recovery"), tr("settings.history_recovery_desc"), bp(esc(tr("settings.history_recovery")), 'id="b-recupero-storico"', "piccolo")) : "")) : "";
  const aggiornamenti = sez(tr("settings.aggiornamenti","Aggiornamenti"),
    voce((TELEFONO ? "" : tr("updates.this_pc", "This PC") + " · ") + tr("settings.version", "Version {version}").replace("{version}", esc(d.versione)), tr("settings.update_source", "Updates come from github.com/{repo}.").replace("{repo}", esc(d.repo)) + (d.aggiorna_da_solo ? "" : " " + tr("settings.update_requires_confirmation", "They are installed after your confirmation.")), bp(IC.aggiorna + tr("settings.controlla_ora","Controlla ora"), 'id="b-agg"', "piccolo"))
    + (TELEFONO ? "" : `<div id="agg-dispositivi"></div>`)
    + interr("aggiorna_da_solo", d.aggiorna_da_solo, tr("settings.installa_update","Installa da solo gli aggiornamenti"), tr("settings.installa_update_desc","Quando c'è una versione nuova la installa mentre non usi il PC (da 10 minuti) e non c'è niente in corso, poi si riapre. Se qualcosa va storto non riprova per un giorno."))
    + (d.ritorno && d.ritorno.disponibile ? voce(tr("settings.back_to", "Go back to version {version}").replace("{version}", d.ritorno.precedente), `${tr("settings.ritorno_desc","Se questa versione ti dà problemi.")} ${d.ritorno.backup ? tr("settings.ritorno_backup","Puoi anche rimettere i dati com'erano prima di installarla.") : tr("settings.ritorno_dati","I tuoi visti e le liste restano.")}`, bp(IC.annulla + tr("settings.ritorno","Torna indietro…"), 'id="b-ritorno"', "piccolo")) : ""));
  const dati = sez(tr("settings.dati","Dati"),
    voce(tr("settings.cartella_dati","Cartella dei dati di CineFresh"), `<span class="mono">${esc(d.cartella_dati)}</span><br>${tr("settings.cartella_dati_desc","Impostazioni, visti, lista, registro, ADB e cache delle locandine.")}`, bp(IC.cartella + tr("settings.apri","Apri"), `data-apri-cartella="${esc(d.cartella_dati)}"`, "piccolo"))
    + voce(tr("settings.github","Progetto su GitHub"), tr("settings.github_desc","Guide, novità e segnalazioni."), bp(IC.github + tr("settings.apri_pagina","Apri pagina"), `data-url="https://github.com/${esc(d.repo)}"`, "piccolo")));
  const fonti = sez(tr("settings.sources", "Data sources"), `<img class="logo-tmdb" src="vendor/tmdb.svg" alt="TMDB"><p class="spiega">${tr("settings.sources_tmdb", "This product uses the TMDB API but is not endorsed or certified by TMDB.")}</p>`
    + `<p class="spiega">${tr("settings.sources_tvmaze", "TV schedules and episodes: TVmaze, CC BY-SA license.")}</p>`
    + `<div class="azioni" style="gap:8px;margin-top:8px">${bp("TMDB", 'data-url="https://www.themoviedb.org"', "piccolo")}${bp("TVmaze", 'data-url="https://www.tvmaze.com"', "piccolo")}</div>`);
  const segnala = sez(tr("report.title", "Report a problem"), voce(tr("report.make", "Prepare the file"), tr("report.short"), bp(tr("report.make", "Prepare the file"), 'onclick="segnalaProblema()"', "piccolo")));
  const caffe = sez(tr("coffee.title", "Buy me a coffee"), voce(tr("coffee.free", "CineFresh is free"), tr("coffee.help", "If you like it, you can help."), bp(tr("coffee.title", "Buy me a coffee"), 'data-url="https://ko-fi.com/cinefresh"', "piccolo")));
  const htmlSezioni = [
    sezione("generale", libreria + sez(tr("settings.lingua","Lingua"), linguaScelta, "", soloQui) + avvio + rare(generaleRare)),
    sezione("visione", comandi + sottotitoli + audioTv + addormentato),
    riposo ? sezione("riposo", riposo) : "",
    sezione("pulizia", pulizia),
    sezione("notifiche", notificheWindows + notificheTelefono),
    sezione("telefono", telefono),
    sezione("profili", profili + verificaStorico),
    sezione("backup", backup + aggiornamenti),
    sezione("avanzate", segnala + caffe + dati + fonti)
  ].join("");
  contenuto.innerHTML = `<div class="pagina pagina-std">${testa(tr("impostazioni.titolo","Impostazioni"), `CineFresh ${esc(d.versione)}`, "", tr("settings.sistema","Sistema"))}
    <div class="impostazioni-strumenti">
      <label class="impostazioni-cerca"><span aria-hidden="true">⌕</span><input id="cerca-impostazione" type="search" placeholder="${tr("impostazioni.cerca","Cerca un'impostazione")}" aria-label="${tr("impostazioni.cerca","Cerca un'impostazione")}"></label>
      <nav class="impostazioni-menu" aria-label="${tr("settings.sezioni","Sezioni impostazioni")}">${gruppi.map(([id,nome])=>`<button type="button" class="impostazioni-tab" data-sezione="${id}">${ICONE_GRUPPI[id]}<span>${nome}</span></button>`).join("")}</nav>
    </div>
    <div class="impostazioni-contenuto">${htmlSezioni}<p id="impostazioni-vuoto" hidden>${tr("impostazioni.vuoto","Nessuna impostazione trovata")}</p><section class="riquadro" id="cerca-altrove" hidden><h3>${tr("impostazioni.altrove")}</h3><div class="righe" style="margin-top:8px"></div></section></div></div>`;
  const menu = $(".impostazioni-menu");
  accorciaSpiegazioni($(".impostazioni-contenuto"));
const accesa = (chiave) => { const c = $(`.impostazioni-contenuto [data-imposta="${chiave}"]`); return c ? c.checked : $(`.impostazioni-contenuto [data-segmento="${chiave}"].attivo`)?.dataset.valore !== "Resta acceso"; };
  const aggiornaDipendenti = () => $$(".impostazioni-contenuto [data-se]").forEach((x) => { x.hidden = !x.dataset.se.split(" ").some(accesa); });
  aggiornaDipendenti();
  $(".impostazioni-contenuto").addEventListener("change", aggiornaDipendenti);
  $(".impostazioni-contenuto").addEventListener("click", () => setTimeout(aggiornaDipendenti));   // dopo che il pulsante scelto si è acceso
  const pannelli = Object.fromEntries(gruppi.map(([id])=>[id,$("#impostazioni-"+id)]));
  // Riconoscere i dischi può richiedere secondi: la riga ha già il suo posto e si riempie quando arriva la risposta.
  if ($("#pul-recuperati")) pagina("pulizia_recuperati").then((r) => {
    const riga = $("#pul-recuperati");
    if (!riga) return;
    if (r.in_partenza?.length) {
      const fra = Math.min(...r.in_partenza.map((v) => v.minuti));
      $("#pul-partenza").hidden = false;
      $("#pul-partenza small").textContent = tr(fra < 1 ? "settings.leaving_now" : fra < 90 ? "settings.leaving_min" : "settings.leaving_hours")
        .replace("{count}", r.in_partenza.length).replace("{n}", fra < 90 ? fra : Math.round(fra / 60));
      $("#b-partenza").onclick = () => finestraInPartenza(r.in_partenza);
    }
    if (!r.voci?.length) return;
    const soli = r.voci.filter((v) => v.da_solo), altri = r.voci.filter((v) => !v.da_solo);
    riga.hidden = !altri.length;
    $("#pul-da-soli").hidden = !soli.length;
    $("#b-recuperati").onclick = () => finestraRecuperati(altri);
    $("#b-da-soli").onclick = () => finestraRecuperati(soli, true);
  }).catch(() => {});
  let discoChiesto = false;
  const controllaDiscoBackup = async () => {
    const riga = $("#bk-disco");
    if (!riga || discoChiesto) return;
    discoChiesto = true;
    let r = {};
    try { r = await pagina("disco_backup"); } catch (e) { discoChiesto = false; }
    if (riga.isConnected) riga.textContent = r.un_disco && r.indipendente !== true ? tr("settings.backup_one_disk") : testoDisco(r.indipendente ?? null);
    const ferma = $("#pul-ferma");
    if (ferma && r.pulizia) { ferma.hidden = false; ferma.textContent = tr("settings.cleanup_stopped_" + r.pulizia); }
  };
  const scegliSezione = (id, aggiornaUrl = false) => {
    if (!pannelli[id]) id = "generale";
    sezioneAperta = id;
    if (id === "backup" || id === "pulizia") controllaDiscoBackup();
    for (const [k] of gruppi) {
      pannelli[k].hidden = k !== id;
      const b = menu.querySelector('[data-sezione="'+k+'"]');
      b.classList.toggle("attivo", k === id);
      b.setAttribute("aria-current", k === id ? "page" : "false");
    }
    const vuoto = $("#impostazioni-vuoto");
    if (vuoto) vuoto.hidden = true;
    if (aggiornaUrl && location.hash !== "#/impostazioni/"+id) location.hash = "#/impostazioni/"+id;
    return id;
  };
  window.selezionaSezioneImpostazioni = scegliSezione;
  let sezioneAperta = gruppi.some(([id])=>id===sezioneIniziale) ? sezioneIniziale : "generale";
  scegliSezione(sezioneAperta, false);
  menu.addEventListener("click", ev => {
    const b = ev.target.closest("[data-sezione]");
    if (!b) return;
    sezioneAperta = scegliSezione(b.dataset.sezione, true);
  });
  const ricerca = $("#cerca-impostazione");
  const altrove = (q) => {
    const trovate = q ? OPZIONI_NELLE_PAGINE().filter((v) => (v.nome + " " + v.titoli.join(" ")).toLocaleLowerCase("it").includes(q)) : [];
    $("#cerca-altrove").hidden = !trovate.length;
    $("#cerca-altrove .righe").innerHTML = trovate.map((v) => `<div class="riga"><div class="corpo"><div class="t">${esc(v.nome)}</div><div class="s">${esc(v.titoli.join(" · "))}</div></div><div class="fine"><a class="bp piccolo" href="#/${v.pag}/opzioni">${tr("start.open", "Open")}</a></div></div>`).join("");
  };
  ricerca.addEventListener("input", () => {
    const q = ricerca.value.trim().toLocaleLowerCase("it");
    if (!q) {
      for (const [id] of gruppi) {
        pannelli[id].querySelectorAll(".opzione,.riga").forEach(el => { el.hidden = false; });
        pannelli[id].querySelectorAll(".riquadro").forEach(el => { el.hidden = false; if (el.dataset.dallaRicerca) { el.open = false; delete el.dataset.dallaRicerca; } });
        menu.querySelector('[data-sezione="'+id+'"]').hidden = false;
      }
      altrove("");
      scegliSezione(sezioneAperta, false);
      return;
    }
    let primo = null, totale = 0;
    for (const [id] of gruppi) {
      let trovati = 0;
      const titoloSezione = pannelli[id].querySelector(".impostazioni-titolo");
      const sezioneMatch = !!titoloSezione && titoloSezione.textContent.toLocaleLowerCase("it").includes(q);
      pannelli[id].querySelectorAll(".riquadro").forEach(box => {
        const titoloBox = box.querySelector("h3");
        const boxMatch = sezioneMatch || (!!titoloBox && titoloBox.textContent.toLocaleLowerCase("it").includes(q));
        let voci = [...box.querySelectorAll(".opzione,.riga")];
        if (!voci.length) voci = [box];
        let trovateBox = 0;
        for (const el of voci) {
          const match = boxMatch || el.textContent.toLocaleLowerCase("it").includes(q);
          el.hidden = !match;
          if (match) { trovati++; trovateBox++; }
        }
        box.hidden = trovateBox === 0;
        if (trovateBox && box.matches("details:not([open])")) { box.open = true; box.dataset.dallaRicerca = "1"; }
      });
      if (sezioneMatch && !pannelli[id].querySelector(".riquadro")) trovati = 1;
      if (sezioneMatch && !pannelli[id].querySelector(".riquadro")) trovati = 1;
      pannelli[id].hidden = trovati === 0;
      menu.querySelector('[data-sezione="'+id+'"]').hidden = trovati === 0;
      if (trovati && primo === null) primo = id;
      totale += trovati;
    }
    for (const [id] of gruppi) menu.querySelector('[data-sezione="'+id+'"]').classList.toggle("attivo", id === primo);
    altrove(q);
    $("#impostazioni-vuoto").hidden = totale !== 0 || !$("#cerca-altrove").hidden;
  });
  $("#b-cart").onclick = async () => { const r = await fai("cartella_media"); if (r.ok) { HOME = null; avviso(tr("settings.cartella_scelta","Cartella scelta: leggo la libreria")); P.impostazioni(sezioneAperta); } };
  $("#b-tmdb").onclick = finestraTmdb;
  $$("[data-sel]").forEach(s => s.addEventListener("change", async () => {
    const r = await fai("imposta", { chiave:s.dataset.sel, valore:s.value });
    if (r.ok) {
      avviso(tr("settings.salvato","Salvato"));
      if (/^(salto_s|prossimo_dopo)/.test(s.dataset.sel)) aggiornaStato();
      if (s.dataset.sel === "lingua") {
        await sincronizzaLingua(r.lingua_effettiva);
      }
    }
  }));
  telefonoWeb();
  aggiornaApp();
  risveglioPc();
  pagina("pulizia").then(x => {
    const p=x.pulizia, info=$("#pul-info"), b=$("#b-pulizia");
    if (!info) return;
    if (!p) { info.textContent=tr("settings.cleanup_none", "Nothing to clean up: there are no watched files to delete."); return; }
    info.textContent=p.sicuri ? tr("settings.cleanup_watched", "{count} files ({size}) you have watched. With automatic cleanup enabled, they are removed after you watch the next episode.").replace("{count}", p.n).replace("{size}", p.peso)
      : tr("settings.cleanup_recent", "{count} files ({size}) recently opened in the PC player: you may have finished watching them.").replace("{count}", p.n).replace("{size}", p.peso);
    b.disabled=false; b.onclick=()=>finestraPulizia(p);
  });
  $("[data-avvio]").addEventListener("change", e => fai("avvio",{valore:e.target.checked}).then(r=>{if(r.ok)avviso(e.target.checked?tr("settings.start_with_windows", "CineFresh will start with Windows"):tr("settings.no_start_windows", "CineFresh will no longer start with Windows"));}));
  if ($("#b-ntfy-copia")) $("#b-ntfy-copia").onclick = async () => { try { await navigator.clipboard.writeText(d.ntfy_nome); avviso(tr("settings.ntfy_copiato","Nome copiato: incollalo nell'app ntfy")); } catch (e) { avviso(d.ntfy_nome); } };
  if ($("#b-ntfy-prova")) $("#b-ntfy-prova").onclick = () => fai("prova_ntfy");
  $("#b-bk-ora").onclick = () => fai("backup_ora");
  if ($("#b-recupero-storico")) $("#b-recupero-storico").onclick = finestraRecuperoStorico;
  const verificaStoricoBtn = $("#b-verifica-storico");
  if (verificaStoricoBtn) verificaStoricoBtn.onclick = async () => {
    if (d.verifica_storico.voci?.length) return finestraConflitto(d.verifica_storico);
    if (!(await conferma(tr("settings.history_review_confirm")))) return;
    verificaStoricoBtn.disabled = true;
    try {
      const r = await fai("verifica_storico", {conferma:true, revisione:d.verifica_storico.revisione, contesto:d.verifica_storico.contesto});
      if (r.ok) P.impostazioni("backup");
    } finally { verificaStoricoBtn.disabled = false; }
  };
  if ($("#b-quarantena")) $("#b-quarantena").onclick = finestraQuarantena;
  const riavvia = $("#b-riavvia-mycinema");
  if (riavvia) riavvia.onclick = async () => {
    if (!(await conferma(tr("settings.restart_app_confirm", "Restart CineFresh now?")))) return;
    riavvia.disabled = true;
    const r = await fai("riavvia_mycinema");
    if (!r.ok) riavvia.disabled = false;
  };
  $("#b-bk-cart").onclick = async () => { const r=await fai("backup_cartella"); if(r.ok){avviso(tr("settings.salvato","Salvato"));P.impostazioni("backup");} };
  $("#b-bk-ripr").onclick = async () => {
    try {
      const aggiornato = await pagina("impostazioni");
      if (ancoraQui("impostazioni")) ripristina(aggiornato.backup_elenco, aggiornato.profili);
    } catch (e) { avviso(e.message, "errore"); }
  };
  collegaProfili(d.profili);
  if ($("#b-ritorno")) $("#b-ritorno").onclick=()=>finestraRitorno(d.ritorno);
  $("#b-agg").onclick = async () => {
    $("#b-agg").disabled=true; $("#b-agg").textContent=tr("settings.controllo","Controllo…");
    const r=await fai("aggiornamenti");
    $("#b-agg").disabled=false; $("#b-agg").innerHTML=IC.aggiorna+tr("settings.controlla_ora","Controlla ora");
    if(!r.ok)return;
    if(r.aggiornamento)finestraAggiornamento(r.aggiornamento,r.attuale);
    else apriModale(tr("settings.up_to_date_title", "You’re up to date"), `<p class="nota">${tr("settings.up_to_date_body", "You already have the latest version ({version}). Here are the changes in this version:").replace("{version}", esc(r.attuale))}</p><div class="novita">${testoNovita(r.novita||tr("settings.changes", "Improvements and fixes."))}</div><div class="piede">${bp(tr("web.chiudi","Close"),"data-chiudi","primario")}</div>`,true);
  };
});
// ================================================================== profili
function sezProfili(p, sez) {
  if (!p || !p.elenco) return "";
  if (p.errore) return sez(tr("web.profiles_title", "Profiles"), `<p class="spiega">${esc(p.errore)}</p>`);
  const righe = p.elenco.map((v) => `<div class="riga"><span class="ic-riga">${IC.persona}</span>
    <div class="corpo"><div class="t">${esc(v.nome)}${v.attivo ? ' <span class="etic ok">' + tr("web.profile_in_use", "in use") + '</span>' : ""}</div></div>
    <div class="fine">${v.attivo ? "" : bp(tr("web.use_this", "Use this"), `data-prof-attiva="${esc(v.id)}" data-prof-nome="${esc(v.nome)}"`, "piccolo") + (v.id === "principale" ? "" : bp(tr("web.delete_profile", "Delete…"), `data-prof-elimina="${esc(v.id)}" data-prof-nome="${esc(v.nome)}"`, "piccolo"))}</div></div>`).join("");
  return sez(tr("web.profiles_title", "Profiles"), `<p class="spiega" style="margin:0 0 10px">${tr("web.profiles_description", "Each profile has its own watched items, list and phone notifications. Folders and PC settings are shared.")}</p>
    <div class="righe">${righe}</div>
    <div class="azioni" style="gap:8px;margin-top:10px">${bp(IC.piu + tr("web.add_profile", "Add profile…"), 'id="b-prof-agg"', "piccolo")}
    ${p.da_migrare && p.elenco.length > 1 ? bp(tr("web.separate_main_profile_data", "Separate main profile data…"), 'id="b-prof-migra"', "piccolo") : ""}</div>`);
}
function collegaProfili(p) {
  if (!p || !p.elenco) return;
  const agg = $("#b-prof-agg");
  if (agg) agg.onclick = async () => {
    const v = await chiedi(tr("web.new_profile_title", "New profile"), tr("web.profile_new_instruction", "Watched items, resume points, list and notifications of this person stay separate from yours."),
      [{ testo: tr("web.profile_name", "Profile name"), esempio: "Sara" }], tr("web.add_profile_button", "Add"));
    if (!v) return;
    const r = await fai("profilo_crea", { nome: v[0] });
    if (r.ok) setTimeout(P.impostazioni, 300);
  };
  $$("[data-prof-attiva]").forEach((b) => b.onclick = async () => {
    if (!(await conferma(tr("web.switch_profile_confirm", "Switch to profile “{name}”? CineFresh safely stops background jobs and restarts.").replace("{name}", b.dataset.profNome), tr("web.switch_profile_title", "Switch profile")))) return;
    const r = await fai("profilo_attiva", { id: b.dataset.profAttiva });
    if (r.ok) avviso(tr("web.switching_profile_restart", "Switching profile: CineFresh will restart"));
  });
  $$("[data-prof-elimina]").forEach((b) => b.onclick = async () => {
    if (!(await conferma(tr("web.delete_profile_confirm", "Delete the profile “{name}”? Its watched items, resume points, list and notifications are removed and are not added to any other profile. Movies and series are not touched.").replace("{name}", b.dataset.profNome), tr("web.delete_profile_title", "Delete profile")))) return;
    const r = await fai("profilo_elimina", { id: b.dataset.profElimina });
    if (r.ok) setTimeout(P.impostazioni, 300);
  });
  const mig = $("#b-prof-migra");
  if (mig) mig.onclick = async () => {
    if (!p.backup_pronto) return avviso(tr("web.choose_backup_folder_first", "Choose where to save backups first"), "errore");
    if (!(await conferma(tr("web.separate_profile_confirm", "First I make and verify a full backup, then copy watched items, lists and phone data to the main profile. Originals stay where they are. CineFresh restarts automatically."), tr("web.separate_profile_title", "Separate profile data")))) return;
    const r = await fai("profilo_migra");
    if (r.ok) avviso(tr("web.backup_separate_restart", "Backing up and separating data: CineFresh will restart"));
  };
}
function finestraRitorno(r) {
  const bk = r.backup;
  apriModale(tr("web.back_to_version", "Back to version {version}").replace("{version}", esc(r.precedente)), `<p class="nota">${tr("web.rollback_explanation", "CineFresh closes and reopens with version {previous}. Version {current} stays installed: if you reinstall it, it becomes active again.").replace("{previous}", esc(r.precedente)).replace("{current}", esc(r.versione))}</p>
    <div class="righe">
      <label class="opzione"><input type="radio" name="rit" value="0" checked><span class="testo-op"><b>${tr("web.program_only", "Program only")}</b><small>${tr("web.program_only_desc", "Watched status, lists and phone stay as they are. Recommended.")}</small></span></label>
      ${bk ? `<label class="opzione"><input type="radio" name="rit" value="1"><span class="testo-op"><b>${tr("web.program_and_data", "Program and previous data")}</b><small>${tr("web.previous_data_desc", "Restores the data as it was on {date}, before installing version {version}. Anything done since then is lost, but I first save a safety copy in the backup folder.").replace("{date}", esc(String(bk.creato || bk.nome).slice(0, 16).replace("T", " "))).replace("{version}", esc(r.versione))}</small></span></label>` : ""}
    </div>
    <div class="piede">${bp(tr("web.annulla", "Cancel"), "data-chiudi", "fantasma")}${bp(IC.annulla + tr("backup.go_back", "Roll back"), 'id="b-rit-ok"', "primario")}</div>`, true);
  $("#b-rit-ok").onclick = async () => {
    const conDati = ($("input[name=rit]:checked") || {}).value === "1";
    if (conDati && !(await conferma(tr("backup.rollback_data_confirm", "Restore the data from before the update? A safety copy of the current data will be made first."), tr("backup.restore_data", "Restore data")))) return;
    chiudiModale();
    const r2 = await fai("torna_indietro", { con_dati: conDati });
    if (r2.ok) avviso(tr("backup.rollback_preparing", "Preparing rollback: CineFresh will restart automatically"));
  };
}

function ripristina(elenco, profili) {
  if (!elenco.length) return avviso(tr("backup.none_found", "No backups found in the selected folder"), "errore");
  apriModale(tr("backup.restore_title", "Restore from backup"), `<p class="nota">${tr("backup.restore_description", "Restores CineFresh settings, watched status and data as they were on the selected date. CineFresh then closes; reopen it.")}</p>
    <div class="righe">${elenco.map((n) => `<button type="button" class="riga" style="border:0;cursor:pointer;text-align:left" data-bk="${esc(n)}"><span class="ic-riga">${IC.orologio}</span><span class="corpo"><span class="t">${esc(n)}</span></span></button>`).join("")}</div>`, true);
  $$("[data-bk]").forEach((b) => b.onclick = async () => {
    const n = b.dataset.bk;
    chiudiModale();
    const altri = (profili && profili.elenco) || [];
    if (altri.length > 1) {
      apriModale(tr("backup.what_to_restore", "What should be restored?"), `<p class="nota">${tr("backup.backup_date", "Backup from {date}.").replace("{date}", esc(n))}</p><div class="righe">
        <button type="button" class="riga" style="border:0;cursor:pointer;text-align:left" data-tutto><span class="corpo"><span class="t">${tr("backup.all_myczinema", "All CineFresh")}</span><span class="s">${tr("backup.all_profiles", "Settings and data for all profiles")}</span></span></button>
        ${altri.map((v) => `<button type="button" class="riga" style="border:0;cursor:pointer;text-align:left" data-solo="${esc(v.id)}"><span class="corpo"><span class="t">${tr("backup.only_profile", "Only {profile}").replace("{profile}", esc(v.nome))}</span><span class="s">${tr("backup.other_profiles_unchanged", "Other profiles stay as they are")}</span></span></button>`).join("")}</div>`);
      const scelta = await new Promise((ok) => {
        $("[data-tutto]").onclick = () => ok("");
        $$("[data-solo]").forEach((x) => x.onclick = () => ok(x.dataset.solo));
      });
      chiudiModale();
      if (scelta) {
        if (!(await conferma(tr("backup.restore_profile_confirm", "Restore only this profile? Its current data will be replaced after a safety copy. CineFresh will restart automatically."), tr("backup.restore", "Restore")))) return;
        const r = await fai("backup_ripristina_profilo", { nome: n, profilo: scelta });
        if (r.ok) avviso(tr("backup.restoring_profile", "Restoring profile: CineFresh will restart"));
        return;
      }
    }
    if (!(await conferma(tr("backup.restore_date_confirm", "Restore CineFresh data from {date}? Current data will be replaced. CineFresh will close; reopen it.").replace("{date}", n), tr("backup.restore", "Restore")))) return;
    const r = await fai("backup_ripristina", { nome: n });
    if (r.ok) avviso(tr("backup.restore_done", "Done: CineFresh is closing. Reopen it."));
  });
}

// ================================================================== aggiornamenti (nella nuova grafica)
function testoNovita(t) {
  const righe = String(t || "").split(/\r?\n/);
  let html = "", lista = false;
  const chiudiLista = () => { if (lista) { html += "</ul>"; lista = false; } };
  const linea = (x) => esc(x).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
  for (const r of righe) {
    const x = r.trim();
    if (!x) { chiudiLista(); continue; }
    if (/^\*\*.+\*\*$/.test(x) || /^#+\s/.test(x)) { chiudiLista(); html += `<h4>${esc(x.replace(/^#+\s*/, "").replace(/\*\*/g, ""))}</h4>`; continue; }
    if (/^[-*•]\s/.test(x)) { if (!lista) { html += "<ul>"; lista = true; } html += `<li>${linea(x.replace(/^[-*•]\s/, ""))}</li>`; continue; }
    chiudiLista(); html += `<p>${linea(x)}</p>`;
  }
  chiudiLista();
  return html;
}
let aggMostrato = null;
// Sul telefono: un avviso (una volta per versione) che c'è un aggiornamento da fare sul PC. L'installazione chiede
// la conferma di Windows (amministratore) sul PC, quindi dal telefono non si può avviare.
function avvisoAggiornamentoTelefono(versione) {
  const box = $("#avviso-agg-tel");
  if (!versione) { if (box) box.remove(); return; }
  let visto = "";
  try { visto = localStorage.getItem("mycinema-agg-visto") || ""; } catch (e) { /* niente */ }
  if (box || visto === versione) return;
  const el = document.createElement("div");
  el.id = "avviso-agg-tel";
  el.className = "banner-agg";
  el.setAttribute("role", "status");
  el.innerHTML = `<span class="punto"></span><div><b>CineFresh ${esc(versione)} è disponibile</b>
    <span>Aggiornalo dal PC: in alto c'è «Aggiorna alla ${esc(versione)}». L'app del telefono si aggiorna da sola insieme al PC.</span></div>
    <button type="button" class="b b-vetro" data-agg-ok>Ok</button>`;
  document.body.appendChild(el);
  $("[data-agg-ok]", el).onclick = () => {
    try { localStorage.setItem("mycinema-agg-visto", versione); } catch (e) { /* niente */ }
    el.remove();
  };
}
window.controllaAvvisoAggiornamento = (versione) => {
  if (TELEFONO) { avvisoAggiornamentoTelefono(versione); return; }
  const pill = $("#pill-agg");
  if (!versione) { if (pill) pill.remove(); return; }
  if (!pill) {
    const b = document.createElement("button");
    b.id = "pill-agg"; b.type = "button"; b.className = "pillola agg";
    b.innerHTML = `<span class="punto"></span>${tr("web.update_to_version", "Update to {version}").replace("{version}", esc(versione))}`;
    b.onclick = async () => { const d = await pagina("aggiornamento"); if (d.aggiornamento) finestraAggiornamento(d.aggiornamento, d.attuale); };
    $("#stato").prepend(b);
  }
  if (aggMostrato !== versione && $("#modale").hidden) {
    aggMostrato = versione;
    pagina("aggiornamento").then((d) => { if (d.aggiornamento) finestraAggiornamento(d.aggiornamento, d.attuale); });
  }
};
function finestraAggiornamento(a, attuale) {
  apriModale(tr("settings.update_available_title", "CineFresh {version} is available").replace("{version}", a.versione), `<p class="nota">${tr("settings.update_available_body", "You have version {current}{size}. The update installs automatically and CineFresh restarts; your settings, watched status and library stay as they are.").replace("{current}", esc(attuale || "")).replace("{size}", a.dimensione ? " · download " + esc(a.dimensione) : "")}</p>
    <div class="novita">${testoNovita(a.novita)}</div>
    <div class="piede">${bp(tr("settings.update_later", "Later"), "data-chiudi", "fantasma")}${bp("⬆ " + tr("settings.update_now", "Update now"), 'id="b-agg-ora"', "primario")}</div>`, true);
  $("#b-agg-ora").onclick = async () => {
    const r = await fai("installa_aggiornamento");
    if (r.ok) { chiudiModale(); avviso(tr("settings.downloading_update", "Downloading the update: CineFresh will restart automatically")); }
  };
}

// ================================================================== Persona (attore)
P.persona = (id) => apri(async () => {
  if (!ancoraQui("persona")) return;
  contenuto.innerHTML = attendi(tr("web.searching_person_titles", "Finding this person’s titles…"));
  let d;
  const qui = () => ancoraQui("persona") && rotta().arg === id;
  try { d = await pagina("persona", "&id=" + encodeURIComponent(id)); } catch (e) { if (qui()) errorePagina(e); return; }
  if (!qui()) return;
  if (d.errore) return errorePagina(new Error(d.errore));
  const gruppi = d.gruppi || [];
  sfondoApp(d.foto || ((d.nella[0] || ((gruppi[0] || {}).voci || [])[0]) || {}).poster);
  const nato = d.nascita ? new Date(d.nascita).toLocaleDateString(document.documentElement.lang === "en" ? "en-US" : "it-IT", { day: "numeric", month: "long", year: "numeric" }) : "";
  // ogni titolo apre la sua scheda: quella della libreria se ce l'hai, altrimenti quella del titolo online
  const cardP = (t, rif) => {
    const mio = !!t.link;
    const href = mio ? t.link : (t.voce && t.voce.tmdb_id ? linkTitolo(t.voce.tipo, t.voce.tmdb_id) : "");
    const tag = href ? "a" : "div";
    return `<${tag}${href ? ` href="${href}"` : ""} class="card">
      <div class="imm">${immagine(t.poster, t.titolo)}${t.voto ? `<span class="voto-angolo">★ ${esc(t.voto)}</span>` : ""}
        ${mio ? `<span class="badge visto">${tr("web.owned", "Owned")}</span>` : ""}</div>
      <div class="titolo">${esc(t.titolo)}</div><div class="sotto">${esc([t.anno, t.tipo === "film" ? tr("menu.film", "Movies") : tr("menu.serie_tv", "TV Shows"), t.ruolo].filter(Boolean).join(" · "))}</div>
      ${mio ? "" : `<div class="az-persona">${t.in_lista ? bp(TICK + tr("web.in_list", "In list"), "disabled", "piccolo") : bp(IC.piu + tr("web.to_catch_up", "To catch up"), `data-lista-p="${rif}"`, "piccolo primario")}</div>`}
    </${tag}>`;
  };
  const sezione = (g, gi) => {
    const hai = g.voci.filter((t) => t.link).length;
    return `<h2 class="titolo-sez">${esc(g.titolo)} <span class="mini">${g.voci.length}${hai ? ` · ${hai} ce l'hai` : ""}</span></h2>
      <div class="griglia">${g.voci.map((t, i) => cardP(t, `${gi}-${i}`)).join("")}</div>`;
  };
  contenuto.innerHTML = `<div class="pagina pagina-std">
    <div class="persona-testa">
      <div class="persona-foto">${d.foto ? `<img src="${esc(conChiave(d.foto))}" alt="">` : `<div class="segnaposto" style="background:${tinta(d.nome)}">${esc(d.nome)}</div>`}</div>
      <div><div class="occhiello">${tr("web.person", "Person")}</div><h1 style="margin:0;font-size:52px;letter-spacing:-.03em;font-family:var(--font-titoli)">${esc(d.nome)}</h1>
        <div class="meta" style="margin-top:10px">${nato ? `<span>${tr("web.born_on", "Born on {date}").replace("{date}", esc(nato))}</span>` : ""}${d.luogo ? `<span>${esc(d.luogo)}</span>` : ""}
          <span class="chip">${tr("web.titles_in_library", "{count} in your library").replace("{count}", d.nella.length)}</span></div>
        ${d.bio ? `<p class="persona-bio">${esc(d.bio)}</p>` : ""}
        <button type="button" class="b b-vetro b-piccolo" onclick="history.back()">${ICONE.indietro}${tr("web.back", "Back")}</button></div>
    </div>
    ${gruppi.map(sezione).join("") || `<p class="spiega">${tr("web.no_titles_for_person", "No movies or shows found for this person.")}</p>`}
  </div>`;
  $$("[data-lista-p]").forEach((b) => b.onclick = async (ev) => { ev.preventDefault(); ev.stopPropagation();
    const [gi, i] = b.dataset.listaP.split("-").map(Number);
    const t = gruppi[gi].voci[i];
    await fai("lista_aggiungi", { voci: [t.voce] });
    t.in_lista = true;
    b.outerHTML = bp(TICK + tr("web.in_list", "In list"), "disabled", "piccolo");
    avviso(tr("web.aggiunto_lista", "{title} added to “To Catch Up”").replace("{title}", t.titolo));
  });
});

// ================================================================== scheda di un titolo che non hai (da TMDB)
// Stagioni consultabili anche se la serie non è sul PC: stesso selettore, episodi solo da leggere.
let STAGIONE_ONLINE = null, RICHIESTA_STAGIONE = 0;
function vociStagioniOnline(t, oggiIso, annoOra) {
  return t.stagioni.map((s) => {
    // stagione non ancora uscita: niente barra né «0 episodi», solo quando arriva
    const futura = !s.visti && (s.data ? s.data > oggiIso : +s.anno > annoOra);
    const quando = s.data && s.data.length === 10 ? new Date(s.data + "T12:00:00").toLocaleDateString(LINGUA_WEB === "en" ? "en-GB" : "it-IT", { day: "numeric", month: "long", year: "numeric" }) : (s.anno || "");
    return { n: s.n, visti: s.visti, totale: s.episodi, anno: futura ? "" : s.anno, futura,
      dati: futura ? `${tr("web.next_release", "Next release")}${quando ? ` · ${quando}` : ""}`
        : s.visti ? tr("web.season_progress_count", "{watched} of {total} watched").replace("{watched}", s.visti).replace("{total}", s.episodi)
          : `${s.episodi} ${s.episodi === 1 ? tr("web.episode_one", "episode") : tr("web.episodes", "episodes")}` };
  });
}
function stagioniOnline(t, rif, oggiIso, annoOra) {
  const box = $("#stagioni .per-stagione"), comandi = $("#stagioni .comandi-stagione"), elenco = $("#episodi");
  const voci = vociStagioniOnline(t, oggiIso, annoOra);
  const mostra = async (n) => {
    STAGIONE_ONLINE = { rif, n };
    const richiesta = ++RICHIESTA_STAGIONE;
    const attuale = () => richiesta === RICHIESTA_STAGIONE && elenco.isConnected;
    aggiornaSceltaStagioni(box, voci, n);
    comandi.innerHTML = `<h2 class="titolo-stagione">${nomeStagione(n)}</h2>`;
    elenco.setAttribute("aria-label", `${nomeStagione(n)} · ${tr("web.episodi", "episodes")}`);
    elenco.setAttribute("aria-busy", "true");
    let d;
    try { d = await pagina("titolo_stagione", `&id=${encodeURIComponent(rif)}&st=${n}`); } catch (e) { d = { errore: e.message }; }
    if (!attuale()) return;
    elenco.removeAttribute("aria-busy");
    elenco.dataset.stagione = String(n);
    if (d.errore) {
      elenco.innerHTML = `<div class="vuoto" role="alert"><h2>${tr("web.season_unavailable", "I couldn't load the episodes")}</h2><p>${esc(d.errore)}</p><button type="button" class="b b-vetro b-piccolo">${tr("web.riprova", "Riprova")}</button></div>`;
      $("button", elenco).onclick = () => mostra(n);
      return;
    }
    const st = { n, episodi: d.episodi };
    comandi.innerHTML = titoloStagione(st);
    elenco.innerHTML = st.episodi.map((e) => `<article class="ep${e.visto ? " visto" : ""}" data-n="${e.n}" tabindex="0" role="group" aria-label="${tr("web.episode_open_details", "Episode {number}: {title}. Press Enter to open details.").replace("{number}", e.n).replace("{title}", esc(e.titolo || ""))}">
      <div class="foto">${e.immagine ? `<img src="${esc(conChiave(e.immagine))}" alt="" loading="lazy">` : `<div class="segnaposto" style="background:${tinta(t.titolo + e.n)}"></div>`}<span class="num">${e.n}</span></div>
      ${e.arrivo ? `<span class="stato-ep arrivo">${tr("web.in_arrivo", "Upcoming")}</span>` : e.visto ? `<span class="stato-ep">${tr("web.visto", "Watched")}</span>` : ""}
      <div class="corpo"><div class="t">${esc(e.titolo || tr("web.episode_number", "Episode {number}").replace("{number}", e.n))}</div>
        <div class="d">${esc([e.data, e.durata ? e.durata + " min" : ""].filter(Boolean).join(" · "))}</div>
        ${e.trama ? `<div class="tr">${esc(e.trama)}</div>` : ""}</div></article>`).join("")
      || `<div class="vuoto" role="status"><h2>${tr("web.nessun_episodio", "No episodes available")}</h2>${tr("web.nessun_episodio_stagione", "There are no episodes recorded for this season.")}</div>`;
    const apriEpisodio = (el) => schedaEpisodio(st, st.episodi.find((x) => x.n === +el.dataset.n), { id: "", titolo: t.titolo, ex: true });
    $$(".ep", elenco).forEach((el) => {
      el.onclick = () => apriEpisodio(el);
      el.onkeydown = (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); apriEpisodio(el); } };
    });
  };
  collegaSceltaStagioni(box, mostra);
  const uscite = voci.filter((v) => !v.futura);
  const scelta = (STAGIONE_ONLINE?.rif === rif && voci.find((v) => v.n === STAGIONE_ONLINE.n))
    || uscite.find((v) => v.visti < v.totale) || uscite[0] || voci[0];
  mostra(scelta.n);
}
P.titolo = (rif) => apri(async () => {
  if (!ancoraQui("titolo")) return;
  contenuto.innerHTML = attendi(tr("web.opening_title", "Opening title…"));
  let t;
  try { t = await pagina("titolo", "&id=" + encodeURIComponent(rif)); } catch (e) { return errorePagina(e); }
  if (!ancoraQui("titolo") || rotta().arg !== rif) return;
  if (t.errore) return errorePagina(new Error(t.errore));
  if (t.tipo === "film" && typeof t.link === "string" && /^#\/film\/[^/?#]+$/.test(t.link)) {
    location.replace(t.link);
    return;
  }
  sfondoApp(t.poster || t.sfondo);
  const film = t.tipo === "film";
  const nomeTipo = film ? tr("menu.film", "Movies") : t.tipo === "anime" ? tr("menu.anime", "Anime") : tr("menu.serie_tv", "TV Shows");
  const stato = film ? (t.visto ? tr("web.watched_lower", "watched") : "") : (t.episodi_totali && t.visti >= t.episodi_totali ? tr("web.watched_lower_f", "watched") : (t.visti ? episodiVisti(t.visti) : ""));
  const statoSerie = film ? "" : nomeProduzione(t.produzione);
  const oggiIso = new Date().toISOString().slice(0, 10), annoOra = new Date().getFullYear();
  const bottoneLista = t.link ? `<a class="b b-primario" href="${t.link}">${ICONE.play}${tr("web.open_in_library", "Open in library")}</a>`
    : `<button type="button" class="b b-primario" id="b-titolo-lista" aria-pressed="${!!t.in_lista}">${testoListaTitolo(t)}</button>`;
  const stagioni = !film && t.stagioni.length > 0;
  const saga = t.saga && t.saga.parti && t.saga.parti.length ? `<section class="fila" style="margin-top:28px">
      <div class="fila-testa"><h2>${esc(t.saga.nome)}</h2><span class="conta">${tr("web.saga_library_count", "{owned} of {total} in library").replace("{owned}", t.saga.parti.filter((p) => p.hai).length).replace("{total}", t.saga.parti.length)}${t.saga.parti.some((p) => p.visto) ? ` · ${t.saga.parti.filter((p) => p.visto).length} ${tr("web.watched_lower", "watched")}` : ""}</span></div>
      <div class="scorri">${t.saga.parti.map((p) => `<${p.questo ? "div" : `a href="${esc(p.link)}"`} class="card" style="${p.hai || p.visto || p.questo ? "" : "opacity:.6"}">
        <div class="imm">${immagine(p.poster, p.titolo)}${p.questo ? `<span class="badge nuovo">${tr("web.this_title", "This title")}</span>` : (p.visto ? `<span class="badge visto">${tr("web.watched", "Watched")}</span>` : (p.hai ? `<span class="badge visto">${tr("web.owned", "Owned")}</span>` : `<span class="badge">${tr("web.not_owned", "Not owned")}</span>`))}</div>
        <div class="titolo">${esc(p.titolo)}</div><div class="sotto">${esc(p.anno)}</div></${p.questo ? "div" : "a"}>`).join("")}</div></section>` : "";
  contenuto.innerHTML = `<div class="pagina">
    <div class="scheda-sfondo">
      ${sfondoScheda(t)}
      <div class="scheda-testa">
        <div class="scheda-poster">${immagine(t.poster, t.titolo)}</div>
        <div class="scheda-info">
          <button type="button" class="b b-vetro b-piccolo scheda-indietro" onclick="history.back()">${ICONE.indietro}${tr("web.back", "Back")}</button>
          <div class="tipo">${nomeTipo}${statoSerie ? " · " + esc(statoSerie) : ""}${stato ? " · " + esc(stato) : ""}${t.link ? " · " + tr("web.owned", "Owned") : " · " + tr("web.not_owned", "Not owned")}</div>
          <h1>${esc(t.titolo)}</h1>
          ${metaTitolo(t)}
          <p class="trama">${esc(t.trama || "")}</p>
          <div class="azioni">${bottoneLista}
            <button type="button" class="b b-vetro" id="b-trailer" hidden>${ICONE.trailer}${tr("web.trailer", "Trailer")}</button>
            <button type="button" class="b b-vetro" data-url="${esc(t.url)}">${ICONE.apri}${tr("web.tmdb_sheet", "TMDB page")}</button></div>
          <div class="dove" id="dove"></div>
        </div>
      </div>
    </div>
    ${stagioni ? `<section class="sezione"><div class="stagioni" id="stagioni" role="group" aria-label="${tr("web.selezione_stagione", "Season selection")}"><div class="per-stagione"></div><div class="comandi-stagione"></div></div>
      <div class="episodi" id="episodi" aria-live="polite"></div></section>` : ""}
    ${saga}
    <div id="collegati"></div>
    <div id="cast"></div>
  </div>`;
  collegaFile();
  aggiornaSfondoScheda();
  const b = $("#b-titolo-lista");
  if (b) {
    collegaBottoneLista(t, b);
    b.onclick = () => alternaListaTitolo(t, b);
  }
  if (stagioni) stagioniOnline(t, rif, oggiIso, annoOra);
  extra(film ? "movie" : "tv", t.tmdb);
  mostraCollegati(film ? "movie" : "tv", t.tmdb);
  mostraCast(film ? "movie" : "tv", t.tmdb);
});
// ------------------------------------------------------------------ MyCinema sul telefono (Impostazioni)
const statoCavo = (c) => esc({ pronto: tr("cable.ready", "Connected: {name}. Downloads use the cable.").replace("{name}", c.nome || tr("telefono.dispositivo", "Device")), autorizza: tr("cable.allow", "On the phone, allow USB debugging for this PC."),
  programmi: tr("cable.tools", "Getting Google's Android tools ready…"), nessuno: tr("cable.none", "No phone on the cable. On the phone turn on USB debugging in Developer options.") }[c.stato] || tr("cable.looking", "Looking for the phone…"));
const quandoUsato = (iso) => {
  const oggi = new Date(), g = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate()), giorni = Math.round((g(oggi) - g(new Date(iso + "T12:00"))) / 86400000);
  if (!iso || isNaN(giorni)) return "";
  return giorni <= 0 ? tr("devices.used_today", "used today") : giorni === 1 ? tr("devices.used_yesterday", "used yesterday")
    : tr("devices.used_on", "last used on {date}").replace("{date}", new Date(iso + "T12:00").toLocaleDateString(LINGUA_WEB === "en" ? "en-GB" : "it-IT", { day: "numeric", month: "long" }));
};
/** PC, TV e telefoni nello stesso elenco: chi è a posto, chi no e che cosa fare. */
async function aggiornaApp() {
  const el = $("#agg-dispositivi");
  if (!el) return;
  let d;
  try { d = await pagina("app_collegate"); } catch (e) { return; }
  if (!el.isConnected) return;
  const riga = (nome, versione, vecchia, cosa, tasto = "") => `<div class="opzione" style="cursor:default;align-items:center"><span class="testo-op"><b style="font-weight:650">${esc(nome)}${versione ? " · " + esc(tr("settings.version", "Version {version}").replace("{version}", versione)) : ""}</b>
    <small${vecchia ? ' style="color:var(--attenzione)"' : ""}>${esc(vecchia ? cosa : tr("updates.ok", "Up to date."))}</small></span>${tasto}</div>`;
  const html = (d.tv || []).map((x) => riga(x.nome, x.versione, x.vecchia, tr(d.in_corso ? "updates.tv_running" : !x.aperta ? "updates.tv_off" : x.occupata ? "tv_app.occupata" : "updates.tv_ready"),
      x.vecchia ? bp(IC.aggiorna + tr("tv_app.aggiorna", "Update"), `data-app-tv="${esc(x.id)}" ${x.aperta && !x.occupata && !d.in_corso ? "" : "disabled"}`, "primario piccolo") : "")).join("")
    + (d.telefoni || []).map((x) => riga(x.nome.split(" · ").pop(), x.versione, x.vecchia, tr(x.app === "iOS" ? "updates.iphone" : "updates.android"))).join("");
  if (el.dataset.html !== html) {
    el.innerHTML = el.dataset.html = html;
    $$("[data-app-tv]", el).forEach((b) => b.onclick = async () => { b.disabled = true; await fai("aggiorna_tv", { id: b.dataset.appTv }); aggiornaApp(); });
  }
  clearTimeout(aggiornaApp.giro);   // accendendo la TV il pulsante si attiva da solo
  if ((d.tv || []).some((x) => x.vecchia)) aggiornaApp.giro = setTimeout(aggiornaApp, 5000);
}
async function telefonoWeb() {
  const el = $("#tw-corpo");
  if (!el) return;
  let d;
  try { d = await pagina("telefono_web"); } catch (e) { return; }
  const giro = el.dataset.giro = String(Math.random());
  // Nelle Impostazioni ogni argomento ha il suo riquadro; nella prima configurazione basta l'elenco.
  const riquadro = (titolo, html) => !html ? "" : "riquadri" in el.dataset ? `<section class="riquadro"><h3>${titolo}</h3><div style="margin-top:8px">${html}</div></section>` : html;
  const riga = (titolo, testo, destra) => `<div class="opzione" style="cursor:default;align-items:center"><span class="testo-op"><b style="font-weight:650">${titolo}</b><small>${testo}</small></span>${destra}</div>`;
  const dispositivo = (x) => `<div class="riga"><span class="ic-riga">${x.tv ? ICONE.tv : ICONE.tel}</span>
        <div class="corpo"><div class="t">${esc(x.nome || tr("telefono.dispositivo","Dispositivo"))}</div><div class="s">${esc([x.versione ? tr("settings.version", "Version {version}").replace("{version}", x.versione) : "", quandoUsato(x.usato) || tr("telefono.dal","dal") + " " + x.creato].filter(Boolean).join(" · "))}</div></div>
        <div class="fine">${bp(tr("telefono.scollega","Scollega"), `data-tw-togli="${esc(x.id)}"`, "fantasma piccolo pericolo")}</div></div>`;
  const telefoni = d.dispositivi.filter((x) => !x.tv), tv = d.dispositivi.filter((x) => x.tv);
  const collega = interr("telefono_web", d.attivo, tr("telefono.attiva","Usa CineFresh anche dal telefono"),
      tr("telefono.descrizione","Sul telefono, con il browser: la libreria, le uscite, la lista, «visto» con un tocco e «Guarda su…» la TV. Sulla rete di casa. Entra solo chi conosce il PIN."), "data-tw")
    + (d.attivo ? d.tv.map((x) => riga(esc(tr("telefono.tv_chiede", "{name} wants to connect").replace("{name}", x.nome)), tr("telefono.tv_codice", "Allow it only if you see this code on the TV."),
        `<span style="font-size:26px;font-weight:800;letter-spacing:.2em;font-family:var(--font-titoli)">${esc(x.codice)}</span>${bp(tr("telefono.tv_consenti", "Allow"), `data-tv="${esc(x.codice)}"`, "primario piccolo")}${bp(tr("telefono.tv_rifiuta", "Refuse"), `data-tv-no="${esc(x.codice)}"`, "fantasma piccolo")}`)).join("")
      + riga(tr("telefono.pin","PIN"), tr("telefono.pin_una_volta","Lo chiede una volta sola per ogni telefono."), `<span style="font-size:26px;font-weight:800;letter-spacing:.2em;font-family:var(--font-titoli)">${esc(d.pin)}</span>${bp(tr("telefono.nuovo_pin","Nuovo PIN"), 'id="tw-pin"', "fantasma piccolo")}`)
      + d.indirizzi.map((x) => `<div class="opzione" style="cursor:default;align-items:center"><span class="testo-op"><b style="font-weight:650">${esc(x.dove)}</b><small class="mono">${esc(x.url)}</small></span>
        ${bp(IC.copia + tr("telefono.copia","Copia"), `data-copia="${esc(x.url)}"`, "piccolo")}</div>`).join("")
      + `<div class="azioni" style="gap:8px;margin:10px 0 6px">${bp(IC.campana + tr("telefono.manda_link","Manda il link al telefono"), 'id="tw-link"', "primario piccolo")}</div>
      <p class="spiega" style="margin:10px 0 4px">${tr("telefono.apri_link","Sul telefono apri il link (o tocca la notifica), scrivi il PIN e poi:")} <b>Android</b> › ${tr("telefono.android_home","menu del browser › «Aggiungi a schermata Home»")}; <b>iPhone</b> › ${tr("telefono.iphone_home","Condividi › «Aggiungi alla schermata Home»")}. ${tr("telefono.icona_app","Avrai l'icona di CineFresh come un'app.")}</p>` : "");
  const miei = !d.attivo ? "" : (telefoni.length ? `<div class="righe">${telefoni.map(dispositivo).join("")}</div>` : "")
    + interr("telefono_cavo", d.cavo.attivo, tr("telefono.cavo", "Use the cable when the phone is connected"), tr("telefono.cavo_desc"), "data-tw-cavo")
    + (d.cavo.attivo ? `<p class="spiega" id="tw-cavo" role="status">${statoCavo(d.cavo)}</p>` : "");
  const miaTv = !d.attivo ? "" : (tv.length ? `<div class="righe">${tv.map(dispositivo).join("")}</div>` : "")
    + (d.app_vecchie ? riga(esc(tr("updates.tv_old", "The TV app can be updated")), tr("updates.where", "It is in Backups and updates, with the PC and the phones."), `<a class="bp piccolo primario" href="#/impostazioni/backup">${tr("start.open", "Open")}</a>`) : "")
    + d.accendi_tv.map((x) => riga(esc(tr("tv_accendi.riga", "Turn on {name} from here").replace("{name}", x.nome)), esc(x.consentita ? tr("tv_accendi.riga_si", "Choose it in «Watch on…», even when it is off.") : tr("tv_accendi.riga_no", "With the TV on, press Allow here and then on the TV. Only once.")),
        x.consentita ? bp(tr("tv_accendi.togli", "Turn off"), `data-tv-spegni="${esc(x.id)}"`, "fantasma piccolo") : bp(tr("telefono.tv_consenti", "Allow"), `data-tv-accendi="${esc(x.id)}"`, "primario piccolo"))).join("");
  el.innerHTML = riquadro(tr("devices.connect", "Connect a device"), collega) + riquadro(tr("devices.phones", "Connected phones and computers"), miei) + riquadro("TV", miaTv);
  $("[data-tw]", el).addEventListener("change", async (e) => {
    const r = await fai("telefono_web", { valore: e.target.checked });
    if (r.lavoro || r.ok) setTimeout(telefonoWeb, r.lavoro ? 4000 : 300);
  });
  if ($("[data-tw-cavo]", el)) $("[data-tw-cavo]", el).addEventListener("change", async (e) => { await fai("telefono_cavo", { valore: e.target.checked }); telefonoWeb(); });
  for (const [chiave, consenti] of [["tv", true], ["tvNo", false]])
    $$(consenti ? "[data-tv]" : "[data-tv-no]", el).forEach((b) => b.onclick = async () => { await fai("telefono_tv", { codice: b.dataset[chiave], consenti }); telefonoWeb(); });
  $$("[data-tv-accendi]", el).forEach((b) => b.onclick = async () => { b.disabled = true; await fai("tv_accensione", { id: b.dataset.tvAccendi, valore: true }); setTimeout(telefonoWeb, 4000); });
  $$("[data-tv-spegni]", el).forEach((b) => b.onclick = async () => { b.disabled = true; await fai("tv_accensione", { id: b.dataset.tvSpegni, valore: false }); telefonoWeb(); });
  // Una TV può chiedere di entrare mentre questa pagina è aperta: il codice deve comparire da solo.
  if (d.attivo) setTimeout(async () => {
    while (el.isConnected && el === $("#tw-corpo")) {
      let x;
      try { x = await pagina("telefono_web"); } catch (e) { x = null; }
      if (!el.isConnected || el.dataset.giro !== giro) return;
      if (x && JSON.stringify([x.tv, x.app_vecchie, x.cavo.attivo]) !== JSON.stringify([d.tv, d.app_vecchie, d.cavo.attivo])) return telefonoWeb();
      if (x && $("#tw-cavo")) $("#tw-cavo").innerHTML = statoCavo(x.cavo);
      await new Promise((r) => setTimeout(r, 4000));
    }
  }, 4000);
  if ($("#tw-pin")) $("#tw-pin").onclick = async () => { await fai("telefono_pin"); telefonoWeb(); };
  if ($("#tw-link")) $("#tw-link").onclick = () => fai("telefono_link");
  $$("[data-copia]", el).forEach((b) => b.onclick = async () => { try { await navigator.clipboard.writeText(b.dataset.copia); avviso(tr("telefono.copiato","Copiato")); } catch (e) { avviso(b.dataset.copia); } });
  $$("[data-tw-togli]", el).forEach((b) => b.onclick = async () => { await fai("telefono_togli", { id: b.dataset.twTogli }); telefonoWeb(); });
}

// ================================================================== film in più file
// Una scheda sola: qui si dice quanti file ci sono e, dopo il confronto, se sono identici o in cosa cambiano.
window.copieFilm = async function (id) {
  const box = $("#copie-film");
  if (!box) return;
  const qui = () => box.isConnected && box === $("#copie-film");
  let d;
  try { d = await pagina("copie_film", "&id=" + encodeURIComponent(id)); } catch (e) { return; }
  if (!qui()) return;
  if (d.n < 2) { box.innerHTML = ""; return; }
  const quanti = tr("copies.count", "{count} files of this movie").replace("{count}", d.n);
  if (d.remoto) { box.innerHTML = `<section class="riquadro"><h3>${esc(quanti)}</h3><p class="spiega">${tr("copies.from_pc", "Open CineFresh on the PC to compare them and choose which one to keep.")}</p></section>`; return; }
  const pari = new Set(d.copie.map((c) => c.byte)).size === 1;
  const esito = d.identici ? tr("copies.identical", "These files are identical: you can keep just one.")
    : d.confrontato ? tr("copies.different", "The files are different: choose which one to keep, or keep both.")
      : pari ? tr("copies.same_size", "The files have the same size: compare them to know whether they are identical.")
        : tr("copies.not_compared", "The files are not the same: compare them to see what changes.");
  box.innerHTML = `<section class="riquadro"><div class="r-testa"><h3>${esc(quanti)}</h3>${d.identici ? etic(tr("copies.identical_tag", "identical"), "warn") : ""}</div>
    <p class="spiega" role="status">${esc(esito)}</p>
    <div class="righe">${d.copie.map((c, i) => `<div class="riga"><div class="corpo"><div class="t mono" style="overflow-wrap:anywhere;white-space:normal">${esc(c.nome)}</div>
      <div class="s">${esc([i === 0 ? tr("copies.played", "the one that plays") : "", c.descrizione, c.peso].filter(Boolean).join(" · "))}</div>
      ${c.superata ? `<div class="s acc">${tr("raccolta.duplicate_worse", "outclassed by the other copy")}</div>` : c.motivi.length ? `<div class="s warn">${esc(c.motivi.join("; "))}</div>` : ""}</div>
      <div class="fine">${d.confrontato && c.identita.length ? bp(tr("raccolta.duplicate_remove", "Move to quarantine"), `data-copia-togli="${i}"`, "piccolo") : ""}</div></div>`).join("")}</div>
    ${d.confrontato ? "" : `<div class="azioni" style="margin-top:12px">${bp(d.in_corso ? tr("copies.comparing", "Comparing…") : tr("copies.compare", "Compare"), `id="b-copie" ${d.in_corso ? "disabled" : ""}`, "primario piccolo")}</div>`}</section>`;
  // Il confronto e la quarantena sono lavori in sottofondo: si aspetta che finiscano per rileggere.
  const segui = async () => {
    for (;;) {
      await new Promise((r) => setTimeout(r, 1200));
      if (!qui()) return;
      let x;
      try { x = await pagina("copie_film", "&id=" + encodeURIComponent(id)); } catch (e) { continue; }
      if (!x.in_corso) { HOME = null; return copieFilm(id); }
    }
  };
  if (d.in_corso) segui();
  const b = $("#b-copie");
  if (b) b.onclick = async () => { b.disabled = true; b.textContent = tr("copies.comparing", "Comparing…"); const r = await fai("copie_film", { film: id }); if (r.ok) segui(); else b.disabled = false; };
  $$("[data-copia-togli]", box).forEach((x) => x.onclick = async () => {
    const c = d.copie[+x.dataset.copiaTogli];
    if (!await conferma(tr("raccolta.duplicate_confirm", "Move {file} to quarantine? You can restore it from Manage quarantine.").replace("{file}", () => c.nome), tr("raccolta.duplicate_remove", "Move to quarantine"))) return;
    const r = await fai("doppione_togli", { percorso: c.percorso, identita: c.identita, conferma: true });
    if (r.ok) segui();
  });
};

// ================================================================== segnalare un problema
// Un file solo, da allegare a mano: niente viene spedito.
window.segnalaProblema = () => {
  apriModale(tr("report.title", "Report a problem"), `<p class="spiega">${tr("report.desc")}</p>
    <textarea class="campo" id="segnala-testo" rows="4" maxlength="4000" style="width:100%" aria-label="${tr("report.what", "What happened?")}" placeholder="${tr("report.what", "What happened?")}"></textarea>
    <div class="azioni" style="margin-top:14px">${bp(tr("report.make", "Prepare the file"), 'id="b-segnala-fai"', "primario")}</div>`);
  $("#b-segnala-fai").onclick = async (ev) => {
    ev.target.disabled = true;
    const r = await fai("segnala", { cosa: $("#segnala-testo").value, dispositivo: TELEFONO ? { app: "MyCinema web", sistema: navigator.userAgent, pagina: location.hash.split("/")[1] || "home" } : null });
    ev.target.disabled = false;
    if (!r.ok) return;
    if (r.contenuto) {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([r.contenuto], { type: "text/plain" }));
      a.download = r.nome;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 60000);
    }
    chiudiModale();
    avviso(tr("report.done", "The file {name} is in Downloads. Read it, then attach it where you need it.").replace("{name}", r.nome));
  };
};

// ================================================================== configurazione guidata
// Figures of the hard steps: own simplified drawings, not copies of other sites. A ring marks where to press.
const figura = (dentro) => `<svg class="guida-figura" viewBox="0 0 320 180" aria-hidden="true">${dentro}</svg>`;
const FIG = {
  finestra: `<rect class="f-finestra" x="8" y="8" width="304" height="164" rx="14"/><circle class="f-pallino" cx="26" cy="24" r="4"/><circle class="f-pallino" cx="40" cy="24" r="4"/><circle class="f-pallino" cx="54" cy="24" r="4"/><path class="f-filo" d="M8 40H312"/>`,
  riga: (x, y, w, forte) => `<rect class="${forte ? "f-forte" : "f-riga"}" x="${x}" y="${y}" width="${w}" height="8" rx="4"/>`,
  campo: (x, y, w) => `<rect class="f-campo" x="${x}" y="${y}" width="${w}" height="24" rx="7"/>`,
  tasto: (x, y, w, testo) => `<rect class="f-tasto" x="${x}" y="${y}" width="${w}" height="28" rx="14"/><text class="f-su-tasto" x="${x + w / 2}" y="${y + 18.5}">${testo}</text>`,
  cerchio: (x, y, w, h) => `<rect class="f-cerchio" x="${x}" y="${y}" width="${w}" height="${h}" rx="${h / 2}"/>`,
};
const passiTmdb = () => {
  const { finestra, riga, campo, tasto, cerchio } = FIG, spunta = (x, y) => `<circle class="f-tasto" cx="${x}" cy="${y}" r="11"/><path class="f-segno" d="m${x - 5} ${y} 4 4 7-8"/>`;
  return [
    [tr("guide.tmdb_1"), figura(finestra + riga(32, 56, 74, 1) + campo(32, 74, 130) + campo(32, 104, 130) + tasto(32, 136, 130, "OK") + cerchio(26, 131, 142, 38)
      + `<rect class="f-carta" x="196" y="74" width="92" height="62" rx="9"/><path class="f-linea" d="m199 79 43 33 43-33"/>` + spunta(286, 134)), "https://www.themoviedb.org/signup", tr("guide.tmdb_open_signup")],
    [tr("guide.tmdb_2"), figura(finestra + `<rect class="f-lato" x="20" y="52" width="104" height="108" rx="10"/>` + riga(34, 66, 66) + riga(34, 84, 52) + riga(34, 102, 70) + `<text class="f-testo" x="34" y="137">API</text>` + cerchio(24, 116, 92, 32)
      + riga(146, 62, 92, 1) + riga(146, 82, 140) + riga(146, 98, 118) + riga(146, 114, 130)), "https://www.themoviedb.org/settings/api", tr("guide.tmdb_open_api")],
    [tr("guide.tmdb_3"), figura(finestra + `<rect class="f-lato" x="28" y="60" width="124" height="92" rx="12"/><rect class="f-lato f-spento" x="168" y="60" width="124" height="92" rx="12"/><text class="f-testo f-centro" x="90" y="98">Developer</text>` + riga(56, 116, 68) + `<g opacity=".4">${riga(192, 92, 76)}${riga(200, 116, 60)}</g>` + cerchio(22, 54, 136, 104).replace(/rx="\d+"/, 'rx="18"') + spunta(150, 62))],
    [tr("guide.tmdb_4"), figura(`<rect class="f-finestra" x="8" y="12" width="304" height="62" rx="12"/><text class="f-testo" x="24" y="36">API Key</text><rect class="f-campo" x="24" y="44" width="200" height="20" rx="6"/><text class="f-codice" x="34" y="58">3f9a••••••••••••••••7c21</text><rect class="f-tasto" x="236" y="42" width="60" height="24" rx="12"/><path class="f-segno" d="M261 49h9v11h-9zM265 46h9v11"/>` + cerchio(231, 37, 70, 34)
      + `<path class="f-freccia" d="M160 82v18m-8-8 8 9 8-9"/><rect class="f-finestra" x="8" y="108" width="304" height="62" rx="12"/><text class="f-testo" x="24" y="131">CineFresh</text><rect class="f-campo f-pieno" x="24" y="138" width="272" height="22" rx="6"/><text class="f-codice" x="34" y="153">3f9a••••••••••••••••7c21</text>`)],
  ];
};
const comeFare = (titolo, passi, aperto) => `<details class="guida-come" ${aperto ? "open" : ""}><summary>${esc(titolo)}</summary><ol class="guida-figure">${passi.map(([testo, disegno, url, nome], i) =>
  `<li>${disegno}<p>${passi.length > 1 ? `<b>${i + 1}.</b> ` : ""}${testo}</p>${url ? bp(ICONE.apri + esc(nome), `data-url="${url}"`, "piccolo") : ""}</li>`).join("")}</ol></details>`;
const comeTmdb = (aperto) => comeFare(tr("guide.show_me"), passiTmdb(), aperto);

const GUIDE_APP = "https://github.com/xeenz99/CineFresh/blob/main/guide/";
Object.assign(FIG, {
  testo: (x, y, t, classe = "f-testo") => `<text class="${classe}" x="${x}" y="${y}">${esc(t)}</text>`,
  pc: `<rect class="f-finestra" x="10" y="28" width="156" height="102" rx="10"/><path class="f-linea" d="M88 130v16M58 148h60"/>`,
  tel: `<rect class="f-finestra" x="204" y="12" width="106" height="190" rx="18"/><rect class="f-riga" x="242" y="20" width="30" height="5" rx="2.5"/>`,
  freccia: `<path class="f-freccia" d="M173 80h20m-7-8 8 8-8 8"/>`,
  spunta: (x, y) => `<circle class="f-tasto" cx="${x}" cy="${y}" r="11"/><path class="f-segno" d="m${x - 5} ${y} 4 4 7-8"/>`,
  no: (x, y) => `<circle class="f-no" cx="${x}" cy="${y}" r="11"/><path class="f-segno f-segno-no" d="m${x - 4} ${y - 4} 8 8m0-8-8 8"/>`,
  disco: (x, y, w, lettere) => `<rect class="f-finestra" x="${x}" y="${y}" width="${w}" height="62" rx="10"/><circle class="f-tasto" cx="${x + w - 12}" cy="${y + 50}" r="3.5"/>${lettere.map((l, i) => `<rect class="f-lato" x="${x + 9 + i * (w - 18) / lettere.length}" y="${y + 9}" width="${(w - 18) / lettere.length - 4}" height="30" rx="6"/>${FIG.testo(x + 7 + (i + .5) * (w - 18) / lettere.length, y + 29, l, "f-testo f-centro")}`).join("")}`,
});
const figAccesso = () => figura(`<rect class="f-finestra" x="8" y="14" width="164" height="58" rx="12"/>${FIG.testo(22, 48, "CineFresh")}<rect class="f-tasto" x="118" y="32" width="38" height="22" rx="11"/><circle class="f-pomo" cx="145" cy="43" r="8"/>${FIG.cerchio(112, 26, 50, 34)}
  <path class="f-freccia" d="M66 80v44h46m-7-8 8 8-8 8"/><rect class="f-finestra" x="124" y="82" width="186" height="90" rx="12"/>${FIG.testo(138, 104, "Windows")}${FIG.riga(138, 113, 130)}${FIG.tasto(138, 132, 72, tr("guide.yes"))}<rect class="f-campo" x="222" y="132" width="74" height="28" rx="14"/>${FIG.cerchio(133, 127, 82, 38)}`);
const figIndirizzo = () => figura(FIG.pc + FIG.testo(22, 56, tr("guide.address")) + `<rect class="f-campo f-pieno" x="18" y="68" width="140" height="24" rx="6"/>` + FIG.testo(24, 84, "192.168.1.10:47672", "f-codice f-stretto") + FIG.freccia + FIG.tel
  + FIG.testo(214, 56, "CineFresh") + `<rect class="f-campo f-pieno" x="212" y="68" width="90" height="24" rx="6"/>` + FIG.testo(217, 84, "192.168.1…", "f-codice f-stretto") + FIG.tasto(212, 108, 90, tr("guide.connect")) + FIG.cerchio(207, 103, 100, 38));
const figPin = () => figura(FIG.pc + FIG.testo(22, 56, "PIN") + FIG.testo(88, 100, "482915", "f-testo f-centro f-numero") + FIG.freccia + FIG.tel + FIG.testo(214, 56, "PIN") + `<rect class="f-campo f-pieno" x="212" y="68" width="90" height="24" rx="6"/>` + FIG.testo(222, 85, "••••••", "f-codice f-numero-tel") + FIG.cerchio(207, 62, 100, 36));
const figRete = () => figura(`<rect class="f-finestra" x="96" y="8" width="128" height="200" rx="20"/><rect class="f-lato" x="108" y="42" width="104" height="104" rx="14"/>` + FIG.testo(160, 66, "CineFresh", "f-testo f-centro") + FIG.riga(122, 78, 76) + FIG.riga(130, 91, 60) + FIG.tasto(118, 110, 84, tr("guide.allow")) + FIG.cerchio(113, 105, 94, 38));
const figTv = () => figura(`<rect class="f-finestra" x="8" y="34" width="138" height="92" rx="8"/><path class="f-linea" d="M44 138h66"/>` + FIG.testo(77, 60, "TV", "f-testo f-centro") + FIG.testo(78, 101, "4829", "f-testo f-centro f-numero") + FIG.cerchio(30, 74, 94, 38)
  + `<path class="f-freccia" d="M153 80h18m-7-8 8 8-8 8"/><rect class="f-finestra" x="180" y="34" width="132" height="112" rx="12"/>` + FIG.testo(246, 60, "PC", "f-testo f-centro") + FIG.testo(247, 91, "4829", "f-testo f-centro f-numero") + FIG.tasto(196, 106, 100, tr("telefono.tv_consenti", "Allow")) + FIG.cerchio(191, 101, 110, 38));
const comeDispositivi = (accesso) => {
  const collega = [[tr("guide.phone_address"), figIndirizzo()], [tr("guide.phone_pin"), figPin()]], installa = (chi) => [GUIDE_APP + chi + ".md", tr("guide.install_app")];
  return `${accesso ? "" : comeFare(tr("guide.show_me"), [[tr("guide.access"), figAccesso()]], true)}
    ${comeFare("TV Samsung", [[tr("guide.tv"), figTv(), ...installa("TV_SAMSUNG")]])}
    ${comeFare("Android", [[...collega[0], ...installa("ANDROID")], collega[1]])}
    ${comeFare("iPhone", [[tr("guide.iphone"), figRete(), ...installa("IPHONE")], ...collega])}`;
};
const comeCopia = () => comeFare(tr("guide.show_me"), [
  [tr("guide.backup_yes"), figura(FIG.disco(22, 58, 112, ["C:"]) + `<path class="f-freccia" d="M146 89h26m-8-8 9 8-9 8"/>` + FIG.disco(186, 58, 112, ["E:"]) + FIG.spunta(294, 58))],
  [tr("guide.backup_no"), figura(FIG.disco(62, 58, 196, ["C:", "D:"]) + `<path class="f-crepa" d="m158 52 8 20-12 12 10 14-6 26"/>` + FIG.no(254, 58))]], true).replace(/<b>[12]\.<\/b> /g, "");

// Only the library folder is required; optional steps preserve the current settings.
const PASSI_GUIDA = ["guida", "cartella", "tmdb", "dispositivi", "audio", "raccolta", "copia", "riposo", "fine"];
const guidaIniziale = (arg) => apri(async () => {
  const n = Math.max(0, PASSI_GUIDA.indexOf(arg)), passo = PASSI_GUIDA[n], quiPasso = () => ancoraQui("inizio") && (rotta().arg || "") === (arg || "");
  if (!quiPasso()) return;
  clearTimeout(window.timerPagina);
  const d = await pagina("inizio");
  if (!quiPasso()) return;
  if (d.remoto) { location.replace("#/inizio"); return; }
  const imp = await pagina("impostazioni");
  const rac = passo === "raccolta" || passo === "fine" ? await pagina("raccolta") : null;
  if (!quiPasso()) return;
  const scelta = (chiave, voci, valore, nome) => `<div class="guida-scelte" role="radiogroup" aria-label="${esc(nome)}">${voci.map(([v, t, s]) => `<button type="button" role="radio" aria-checked="${v === valore}" data-g-chiave="${chiave}" data-g-valore="${esc(v)}"><b>${esc(t)}</b>${s ? `<small>${esc(s)}</small>` : ""}</button>`).join("")}</div>`;
  const notte = imp.riposo.notte[0];
  const pronta = d.cartella_ok && d.libreria.pronta;
  const backupScelto = Boolean(imp.backup_cartella && imp.backup_cartella !== "non scelta");
  const fatto = (si, testo) => `<li class="${si ? "si" : ""}">${si ? TICK : IC.x}<span>${testo}</span></li>`;
  const passi = {
    guida: { titolo: tr("start.title", "Welcome to CineFresh"), testo: tr("guide.welcome"),
      corpo: scelta("lingua", [["it", "Italiano"], ["en", "English"]], LINGUA_WEB, tr("lingua.titolo", "Lingua dell'app")) },
    cartella: { titolo: tr("guide.folder"), testo: tr("guide.folder_desc"), avanti: Boolean(d.cartella_ok),
      corpo: `${d.cartella ? `<p class="guida-esito ${d.cartella_ok ? "" : "warn"}" role="status"><span class="mono">${esc(d.cartella)}</span><br>${esc(!d.cartella_ok ? tr("raccolta.folder_missing", "Folder not found") : d.libreria.errore ? d.libreria.errore : pronta ? tr("start.library_ready", "Library read: {series} shows and {movies} movies.").replace("{series}", d.libreria.serie).replace("{movies}", d.libreria.film) : tr("start.library_reading"))}</p>` : ""}
        ${bp(IC.cartella + (d.cartella ? tr("settings.cambia", "Change…") : tr("start.choose", "Choose…")), 'id="g-cartella"', d.cartella_ok ? "" : "primario")}` },
    tmdb: { titolo: tr("guide.tmdb"), testo: tr("guide.tmdb_desc"),
      corpo: d.tmdb ? `<p class="guida-esito" role="status">${tr("guide.tmdb_ok")}</p>` : `${comeTmdb(true)}<form id="g-tmdb" class="guida-chiave"><label class="etichetta-campo" for="g-tmdb-k">${tr("guide.tmdb_paste")}</label><input class="campo" id="g-tmdb-k" placeholder="${tr("web.paste_key_here", "paste your key here")}" autocomplete="off" spellcheck="false"><button class="bp primario" type="submit">${tr("web.save", "Save")}</button></form>` },
    dispositivi: { titolo: tr("guide.devices"), testo: tr("guide.devices_desc"),
      corpo: `<div id="tw-corpo"></div>${comeDispositivi(d.telefono)}` },
    audio: { titolo: tr("settings.sound_tv", "What you hear the TV with"), testo: tr("guide.sound_desc"),
      corpo: scelta("impianto", scelteImpianto().filter(([v]) => v), d.impianto, tr("settings.sound_tv", "What you hear the TV with")) },
    raccolta: { titolo: tr("guide.collection"), testo: tr("guide.collection_desc"),
      corpo: rac ? `${rac.cartelle.map((c) => `<p class="guida-esito" role="status"><span class="mono">${esc(c.percorso)}</span></p>`).join("")}<div class="azioni" style="gap:8px">${rac.suggerite.map((p) => bp(IC.piu + esc(p), `data-g-raccolta="${esc(p)}"`)).join("")}${bp(IC.cartella + tr("raccolta.add_folder", "Add folder…"), 'data-g-raccolta=""')}</div>` : "" },
    copia: { titolo: tr("guide.backup"), testo: tr("guide.backup_desc"),
      corpo: `${imp.backup_cartella && imp.backup_cartella !== "non scelta" ? `<p class="guida-esito" role="status"><span class="mono">${esc(imp.backup_cartella)}</span></p>` : ""}${bp(IC.cartella + tr("settings.scegli_cartella", "Scegli cartella…"), 'id="g-copia"')}${comeCopia()}` },
    riposo: { titolo: tr("guide.rest"), testo: tr("guide.rest_desc"),
      corpo: `${interr("avvio", imp.avvio, tr("settings.avvio", "Avvia con Windows"), tr("guide.autostart_desc"), "data-g-avvio")}<h3 class="guida-sotto">${esc(notte.testo)}</h3>${scelta("notte", notte.valori.map((v, i) => [v, notte.nomi[i]]), notte.valore, notte.testo)}` },
    fine: { titolo: tr(d.cartella_ok ? "guide.done" : "guide.incomplete"), testo: tr(d.cartella_ok ? "guide.done_desc" : "guide.folder_first"),
      corpo: `<ul class="guida-riepilogo">${fatto(d.cartella_ok, tr("start.folder", "Movies and shows folder"))}${fatto(d.tmdb, tr("start.tmdb", "Artwork, plots and recommendations"))}${fatto(d.telefono, tr("guide.devices_enabled"))}${fatto(Boolean(d.impianto), tr("settings.sound_tv", "What you hear the TV with"))}${fatto(d.raccolta > 0, tr("raccolta.title", "Collection"))}${fatto(backupScelto, tr("guide.backup_selected"))}</ul>` },
  };
  const p = passi[passo], ultimo = n === PASSI_GUIDA.length - 1;
  const incompleti = { tmdb: !d.tmdb, dispositivi: !d.telefono, audio: !d.impianto, raccolta: !(d.raccolta > 0), copia: !backupScelto, riposo: false };
  const facoltativo = Object.prototype.hasOwnProperty.call(incompleti, passo);
  const avanti = ultimo ? (d.cartella_ok ? "#/home" : "#/inizio/cartella") : "#/inizio/" + PASSI_GUIDA[n + 1];
  const etichetta = ultimo ? tr(d.cartella_ok ? "start.go" : "guide.choose_required_folder") : tr(facoltativo && incompleti[passo] ? "guide.skip" : "guide.next");
  contenuto.innerHTML = `<div class="pagina pagina-std pagina-guida"><div class="guida-passo"><p class="guida-conta">${tr("guide.step", "Step {n} of {total}").replace("{n}", n + 1).replace("{total}", PASSI_GUIDA.length)}</p>
    <div class="guida-barra" aria-hidden="true"><i style="width:${Math.round(100 * (n + 1) / PASSI_GUIDA.length)}%"></i></div>
    <h1 tabindex="-1">${esc(p.titolo)}</h1><p class="guida-testo">${esc(p.testo)}</p>${p.corpo}${facoltativo ? `<p class="guida-testo">${esc(tr("guide.optional"))}</p>` : ""}
    <div class="guida-tasti">${n ? `<a class="b b-vetro" href="#/inizio/${PASSI_GUIDA[n - 1]}">${tr("web.indietro", "Back")}</a>` : `<a class="b b-vetro" href="#/inizio">${tr("guide.all", "See all the steps")}</a>`}
      <a class="b b-primario${p.avanti === false ? " b-spento" : ""}" id="g-avanti" ${p.avanti === false ? 'aria-disabled="true" tabindex="-1"' : `href="${avanti}"`}>${esc(etichetta)}</a></div></div></div>`;
  if (window.PASSO_GUIDA !== passo) { window.PASSO_GUIDA = passo; contenuto.scrollTop = 0; $(".pagina-guida h1").focus({ preventScroll: true }); }
  let occupato = false;
  const rifai = () => { if (!occupato && quiPasso()) guidaIniziale(arg); };
  // Prevent a second native folder picker or a refresh while the first action is pending.
  const azioneCartella = async (b, lavoro) => {
    if (occupato || !quiPasso()) return;
    occupato = true; b.disabled = true;
    try { await lavoro(); }
    finally { occupato = false; b.disabled = false; rifai(); }
  };
  $("#g-avanti").onclick = (ev) => { if (p.avanti === false) { ev.preventDefault(); avviso(tr("guide.folder_first")); } };
  $$("[data-g-chiave]").forEach((b) => b.onclick = async () => {
    const r = await fai("imposta", { chiave: b.dataset.gChiave, valore: b.dataset.gValore });
    if (r.ok && b.dataset.gChiave === "lingua") await sincronizzaLingua(b.dataset.gValore);
    rifai();
  });
  if ($("#g-cartella")) $("#g-cartella").onclick = (ev) => azioneCartella(ev.currentTarget, async () => { const r = await fai("cartella_media"); if (r.ok) HOME = null; });
  if ($("#g-tmdb")) $("#g-tmdb").onsubmit = async (ev) => {
    ev.preventDefault();
    const chiave = $("#g-tmdb-k").value.trim(), b = $("#g-tmdb button");
    if (!chiave) { $("#g-tmdb-k").focus(); return; }
    b.disabled = true; b.textContent = tr("web.testing_key", "Testing key…");
    const r = await fai("tmdb", { chiave, italiano: Boolean(imp.nomi_italiani) });
    if (r.ok) { HOME = null; rifai(); } else { b.disabled = false; b.textContent = tr("web.save", "Save"); }
  };
  $$("[data-g-raccolta]").forEach((b) => b.onclick = () => azioneCartella(b, () => fai("raccolta_aggiungi", b.dataset.gRaccolta ? { percorso: b.dataset.gRaccolta } : {})));
  if ($("#g-copia")) $("#g-copia").onclick = (ev) => azioneCartella(ev.currentTarget, () => fai("backup_cartella"));
  $$("[data-g-avvio]").forEach((x) => x.onchange = () => fai("avvio", { valore: x.checked }));
  if (passo === "dispositivi") telefonoWeb();
  if (passo === "cartella" && d.cartella_ok && !pronta && !d.libreria.errore) window.timerPagina = setTimeout(rifai, 2500);
});

// ================================================================== primo avvio
P.inizio = (arg) => arg ? guidaIniziale(arg) : apri(async () => {
  if (!ancoraQui("inizio")) return;
  const d = await pagina("inizio");
  if (!ancoraQui("inizio")) return;
  clearTimeout(window.timerPagina);
  if (d.remoto) {
    contenuto.innerHTML = `<div class="pagina pagina-std">${testa(tr("start.title", "Welcome to CineFresh"), "")}<div class="vuoto"><h2>${tr("start.on_pc", "Finish the setup on the PC")}</h2>${tr("start.on_pc_desc", "Open CineFresh on your PC and choose the movies folder: then your library appears here too.")}</div></div>`;
    return;
  }
  const pronta = d.cartella_ok && d.libreria.pronta;
  const lettura = !d.cartella_ok ? "" : d.libreria.errore ? d.libreria.errore : pronta
    ? tr("start.library_ready", "Library read: {series} shows and {movies} movies.").replace("{series}", d.libreria.serie).replace("{movies}", d.libreria.film)
    : tr("start.library_reading", "Reading the library: the first time takes a few minutes. You can go on with the other steps.");
  const passi = [
    { id: "cartella", fatto: d.cartella_ok, obbligo: true, titolo: tr("start.folder", "Movies and shows folder"),
      testo: d.cartella ? `<span class="mono">${esc(d.cartella)}</span>${d.cartella_ok ? `<br>${esc(lettura)}` : `<br>${tr("raccolta.folder_missing", "Folder not found")}`}` : tr("start.folder_desc", "The folder on this PC, or on an external disk, where you keep your videos. Nothing is moved."),
      azione: bp(IC.cartella + (d.cartella ? tr("settings.cambia", "Change…") : tr("start.choose", "Choose…")), 'data-passo="cartella"', d.cartella_ok ? "piccolo" : "primario") },
    { id: "tmdb", fatto: d.tmdb, titolo: tr("start.tmdb", "Artwork, plots and recommendations"),
      testo: tr("start.tmdb_desc", "Needs a free TMDB key. Without it, shows still work with the basic data."),
      azione: d.tmdb ? "" : bp(IC.chiave + tr("settings.attiva", "Turn on…"), 'data-passo="tmdb"', "piccolo") },
    { id: "dispositivi", fatto: d.telefono, titolo: tr("start.devices", "Watch on the TV and other devices"),
      testo: tr("start.devices_desc", "The CineFresh apps for the TV and the phone connect directly to this PC."),
      azione: `<a class="bp piccolo" href="#/impostazioni/telefono">${tr("start.open", "Open")}</a>` },
    { id: "impianto", fatto: Boolean(d.impianto), titolo: tr("settings.sound_tv", "What you hear the TV with"), testo: tr("settings.sound_tv_desc"),
      azione: `<select class="campo" data-sel-inizio="impianto" aria-label="${esc(tr("settings.sound_tv", "What you hear the TV with"))}">${scelteImpianto().map(([v, t]) => `<option value="${v}"${v === d.impianto ? " selected" : ""}>${t}</option>`).join("")}</select>` },
    { id: "raccolta", fatto: d.raccolta > 0, titolo: tr("raccolta.title", "Collection"),
      testo: tr("start.collection_desc", "Optional: choose the download folder and new videos are filed into the library by themselves."),
      azione: `<a class="bp piccolo" href="#/raccolta">${tr("start.open", "Open")}</a>` },
    { id: "telefono", fatto: d.telefono, titolo: tr("start.phone", "CineFresh on the phone"),
      testo: tr("start.phone_desc", "Optional: turn it on, then open the address on the phone and enter the PIN."),
      azione: `<a class="bp piccolo" href="#/impostazioni/telefono">${tr("start.open", "Open")}</a>` }];
  const html = `<div class="pagina pagina-std pagina-inizio">${testa(tr("start.title", "Welcome to CineFresh"), tr("start.desc", "Only the folder is needed to begin. You can do the rest later, from Settings."))}
    <div class="azioni" style="margin-bottom:18px"><a class="b b-primario" href="#/inizio/guida">${tr("guide.start", "Guide me one step at a time")}</a></div>
    <ol class="passi-inizio">${passi.map((p, i) => `<li class="riquadro ${p.fatto ? "fatto" : ""}" data-passo-inizio="${p.id}"><span class="passo-n" aria-hidden="true">${p.fatto ? ICONE.spunta : i + 1}</span>
      <div class="corpo"><h2>${esc(p.titolo)} ${p.fatto ? etic(tr("start.done", "done"), "ok") : p.obbligo ? etic(tr("start.required", "required"), "warn") : ""}</h2><p class="spiega"${p.id === "cartella" ? ' role="status"' : ""}>${p.testo}</p></div><div class="fine">${p.azione}</div></li>`).join("")}</ol>
    <div class="azioni" style="margin-top:20px"><a class="b b-primario${d.cartella_ok ? "" : " b-spento"}" id="b-inizio-home" ${d.cartella_ok ? 'href="#/home"' : 'aria-disabled="true" tabindex="-1"'}>${tr("start.go", "Go to your library")}</a></div></div>`;
  // Durante la lettura si aggiorna da sola: ridisegno solo se cambia qualcosa, così il focus resta dov'è.
  if (window.HTML_INIZIO !== html || !$(".pagina-inizio")) {
    const fuoco = document.activeElement?.dataset?.passo;
    contenuto.innerHTML = html; window.HTML_INIZIO = html;
    if (fuoco) $(`[data-passo="${fuoco}"]`)?.focus({ preventScroll: true });
  }
  $$("[data-sel-inizio]").forEach((x) => x.onchange = async () => { await fai("imposta", { chiave: x.dataset.selInizio, valore: x.value }); if (ancoraQui("inizio")) P.inizio(); });
  $("#b-inizio-home").onclick = (ev) => { if (!d.cartella_ok) ev.preventDefault(); };
  $$("[data-passo]").forEach((b) => b.onclick = async () => {
    if (b.dataset.passo === "tmdb") return finestraTmdb();
    b.disabled = true;
    const r = await fai("cartella_media");
    if (r.ok) HOME = null;
    b.disabled = false;
    if (ancoraQui("inizio")) P.inizio();
  });
  if (d.cartella_ok && !pronta && !d.libreria.errore) window.timerPagina = setTimeout(P.inizio, 2500);
});
