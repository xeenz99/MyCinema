/* MyCinema — nuova grafica. Una sola pagina: home, schede di serie e film, elenchi, ricerca. */
"use strict";

const CHIAVE = new URLSearchParams(location.search).get("t") || "";
const TELEFONO = !CHIAVE;   // aperta da un altro dispositivo (telefono): accesso con il PIN, niente chiave
let CATALOGO_WEB = {};
let LINGUA_WEB = "it";
function t(chiave, fallback = chiave) { return CATALOGO_WEB[chiave] || fallback; }
const tr = t;
async function caricaLinguaWeb() {
  try {
    const risposta = await fetch("/traduzioni/attiva.json", { cache: "no-store", signal: AbortSignal.timeout(3000) });
    if (!risposta.ok) throw new Error("Catalogo non disponibile");
    const catalogo = await risposta.json();
    if (!["it", "en"].includes(catalogo?.__lingua__)) return false;
    CATALOGO_WEB = catalogo;
    LINGUA_WEB = catalogo.__lingua__;
    document.documentElement.lang = LINGUA_WEB;
    if (ANDROID) android("linguaInterfaccia", LINGUA_WEB);
    const barra = $("#barra");
    if (barra) barra.setAttribute("aria-label", tr("menu.menu", "Menu"));
    const salta = $("#salta-menu");
    if (salta) salta.textContent = tr("web.skip_to_content", "Skip to content");
    const logo = $("#barra .logo");
    if (logo) logo.setAttribute("aria-label", "CineFresh, " + tr("menu.home", "Home"));
    const chiudiModale = $("#modale .b-chiudi");
    if (chiudiModale) chiudiModale.setAttribute("aria-label", tr("web.chiudi", "Close"));
    const mappa = {"Home":"menu.home","Serie TV":"menu.serie_tv","Anime":"menu.anime","Film":"menu.film",
      "Scopri":"menu.scopri","Calendario":"menu.uscite","Da recuperare":"menu.da_recuperare",
      "Consigliati":"menu.consigliati","Coda":"menu.coda","Guarda":"menu.guarda","TV e streaming":"menu.tv_streaming",
      "Strumenti":"menu.strumenti","Raccolta":"menu.raccolta",
      "Controllo file":"menu.controllo_file","Statistiche":"menu.statistiche",
      "Cosa sta facendo":"menu.cosa_sta_facendo","Impostazioni":"menu.impostazioni"};
    const cerca = $("#cerca-input");
    if (cerca) {
      cerca.placeholder = tr("ricerca.placeholder", cerca.placeholder);
      cerca.setAttribute("aria-label", tr("ricerca.etichetta", "Cerca nella libreria"));
    }
    const comandi = [["#cf-riduci","finestra.riduci"],["#cf-ingrandisci","finestra.ingrandisci"],["#cf-chiudi","finestra.chiudi"]];
    comandi.forEach(([selettore, chiave]) => { const el = $(selettore); if (el) el.setAttribute("aria-label", t(chiave, el.getAttribute("aria-label") || "")); });
    document.querySelectorAll("#barra a[data-pagina], #barra .separatore span").forEach(el => {
      const span = el.querySelector("span");
      const testo = span?.textContent.trim() || el.textContent.trim();
      const chiave = el.dataset.chiaveLingua || mappa[testo];
      if (!chiave) return;
      el.dataset.chiaveLingua = chiave;
      (span || el).textContent = t(chiave, testo);
      el.title = t(chiave, testo);
    });
    // Se il pannello mobile era già stato costruito prima del caricamento del catalogo, rigeneralo
    // così usa i nomi già tradotti delle voci e dei gruppi.
    if ($("#foglio-altro") && typeof menuTelefono === "function") {
      $("#foglio-altro").remove();
      $("#barra-altro")?.remove();
      menuTelefono();
    }
    return true;
  } catch (_) { return false; }
}
if (TELEFONO) document.documentElement.classList.add("telefono");
// gli indirizzi (trailer, siti) si aprono sul dispositivo che stai usando
function apriUrl(url) {
  if (TELEFONO) window.open(url, "_blank", "noopener"); else api("/api/apri", { url });
}
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const contenuto = $("#contenuto");
let HOME = null;              // ultimi dati della home (servono anche a elenchi e ricerca)
let HOME_T = 0;               // quando sono stati letti: elenchi e ricerca li rileggono se hanno più di 30 s
// Tornando alla finestra (es. dopo aver guardato su un altro dispositivo) Home, scheda serie e scheda film si
// rileggono se sono vecchie di più di 30 s, restando allo stesso punto della pagina: così «Continua», le barre
// di avanzamento e l'episodio da riprendere sono gli stessi su PC, telefono e app.
let PAGINA_T = 0;
async function homeAggiornataAlRitorno(forza = false) {
  if (document.hidden || PLAYER || (forza !== true && !$("#home-connessione") && Date.now() - PAGINA_T < 30000)) return;
  if (!/^(home)?$|^(serie|film)\//.test((location.hash || "").replace(/^#\/?/, ""))) return;
  if ($("#modale") && !$("#modale").hidden) return;   // non disturbare una finestra aperta
  const { pagina, arg } = rotta();
  const revisioneRotta = REVISIONE_ROTTA;
  HOME_T = 0;
  if (pagina === "home") return aggiornaHomeSilenziosa();
  if (pagina === "serie") {
    const revisioneVisti = REVISIONE_VISTI, generazione = GENERAZIONE_PLAYER;
    if (SALVATAGGI_VISTI) return;
    PAGINA_T = Date.now();
    return paginaSerie(arg, { silenziosa: true, valida: () =>
      !document.hidden && !PLAYER && !$("#modale:not([hidden])")
      && REVISIONE_ROTTA === revisioneRotta && REVISIONE_VISTI === revisioneVisti
      && GENERAZIONE_PLAYER === generazione && !SALVATAGGI_VISTI });
  }
  PAGINA_T = Date.now();
  return paginaFilm(arg, { silenziosa: true });
}
if (!contenitoreMisuraMobile()) {
  window.addEventListener("focus", homeAggiornataAlRitorno);
  document.addEventListener("visibilitychange", homeAggiornataAlRitorno);
}
// Prima un elenco usava la HOME letta all'apertura: un film cancellato dalla pulizia restava lì finché non
// si tornava alla home. Ora si rilegge se è vecchia (la risposta del server è in cache, costa poco).
async function homeFresca() {
  if (!HOME || Date.now() - HOME_T > 30000) { HOME = await api("/api/home"); HOME_T = Date.now(); }
  return HOME;
}
let timerHero = null;
let ultimaRotta = location.hash || "#/home";
let ritornoDettaglio = "#/home";

// ------------------------------------------------------------------ utilità
function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function conChiave(url) {
  if (!url) return url;
  return url + (url.includes("?") ? "&" : "?") + "t=" + encodeURIComponent(CHIAVE);
}
async function api(percorso, corpo) {
  const opz = corpo === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) };
  // Solo letture di navigazione/monitoraggio: non interrompere né ritentare le scritture.
  const limitata = corpo === undefined && (/^\/api\/(home|stato|visione)(\?|$)/.test(percorso)
    || percorso.startsWith("/api/pagina?nome=genere&"));
  const controllo = limitata ? new AbortController() : null;
  const timer = controllo ? setTimeout(() => controllo.abort(), 30000) : null;
  if (controllo) opz.signal = controllo.signal;
  try {
    const r = await fetch(conChiave(percorso), opz);
    if (!r.ok) {
      const errore = new Error("Errore " + r.status);
      errore.status = r.status;
      throw errore;
    }
    return await r.json();
  } finally { if (timer !== null) clearTimeout(timer); }
}
const ICONE = {
  coda: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16M4 11h9M4 16h9M16.5 12l5 3-5 3z"/></svg>',
  storia: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 6.5C10 5 7 4.5 3.5 4.5v13c3.5 0 6.5.5 8.5 2 2-1.5 5-2 8.5-2v-13C17 4.5 14 5 12 6.5zM12 6.5v13"/></svg>',
  pollice: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 11v9H4.5a1 1 0 0 1-1-1v-7a1 1 0 0 1 1-1zM7 11l4-7.5a2 2 0 0 1 2.5 2.2L13 9.5h5.5a2 2 0 0 1 2 2.3l-1.1 6.5a2 2 0 0 1-2 1.7H7"/></svg>',
  play: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 4.5v15a1 1 0 0 0 1.5.86l12.5-7.5a1 1 0 0 0 0-1.72L8.5 3.64A1 1 0 0 0 7 4.5z"/></svg>',
  info: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/></svg>',
  spunta: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5 12.5 4.5 4.5L19 7.5"/></svg>',
  tv: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="2" y="5" width="20" height="13" rx="2"/><path d="M8 21h8"/></svg>',
  tel: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="7" y="2" width="10" height="20" rx="2"/><path d="M11 18h2"/></svg>',
  pc: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/></svg>',
  trailer: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="2" y="5" width="20" height="14" rx="3"/><path d="m10 9 5 3-5 3z"/></svg>',
  sx: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m15 5-7 7 7 7"/></svg>',
  dx: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m9 5 7 7-7 7"/></svg>',
  ok: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="m8 12.5 3 3 5-6"/></svg>',
  errore: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 8v5M12 16h.01"/></svg>',
  indietro: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19 12H5M11 6l-6 6 6 6"/></svg>',
  altro: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5.5v.01M12 12v.01M12 18.5v.01" stroke-width="3.4" stroke-linecap="round"/></svg>',
  scopri: '<svg viewBox="0 0 24 24" aria-hidden="true"><path class="ico-p" d="m11 3.5 2 5.5 5.5 2-5.5 2-2 5.5L9 13l-5.5-2L9 9z"/><path d="M18.5 15.5v5M16 18h5"/></svg>',
  m_serie: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect class="ico-p" x="3" y="7.5" width="18" height="12.5" rx="2.5"/><path d="m8 3.5 4 4 4-4"/><path d="M10.4 11.3v4.9l4.2-2.45z" fill="currentColor"/></svg>',
  m_anime: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2.8 4.8c3.4 1.5 15 1.5 18.4 0M5 10h14M7.5 6v14.5M16.5 6v14.5M12 6v4"/></svg>',
  m_film: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect class="ico-p" x="3" y="10" width="18" height="10.5" rx="2"/><path d="M3.2 10 2.8 7.2 19.6 3l.8 3.2L5.2 10M8.2 5.9l2.7 2.6M13.3 4.6 16 7.2"/></svg>',
  m_calendario: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect class="ico-p" x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/><path d="M8.3 14.7h.01M12 14.7h.01M15.7 14.7h.01" stroke-width="2.6"/></svg>',
  m_arrivi: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v9M8.3 8.7 12 12.4l3.7-3.7"/><path class="ico-p" d="M4 14.5h4l1.5 2.5h5l1.5-2.5h4v4a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2z"/></svg>',
  m_tv: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 9V7a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2h-5.5M3 12.5A6.5 6.5 0 0 1 9.5 19M3 16a3 3 0 0 1 3 3"/></svg>',
  m_scudo: '<svg viewBox="0 0 24 24" aria-hidden="true"><path class="ico-p" d="m12 3 7.5 2.8v5.6c0 4.6-3.2 8-7.5 9.6-4.3-1.6-7.5-5-7.5-9.6V5.8z"/><path d="m8.8 12 2.3 2.3 4.2-4.6"/></svg>',
  m_riprendi: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle class="ico-p" cx="12" cy="12" r="9"/><path d="M10 8.3v7.4l6-3.7z" fill="currentColor"/></svg>',
  m_fiamma: '<svg viewBox="0 0 24 24" aria-hidden="true"><path class="ico-p" d="M12 21c-3.9 0-6.7-2.7-6.7-6.4 0-3 1.9-4.7 3.2-6.5.6 1.3 1.2 2 2.1 2.5C10.4 7.5 11.5 4.6 14 3c.1 2.6 1.3 3.9 2.6 5.4 1.2 1.5 2.1 3.3 2.1 6.2 0 3.7-2.8 6.4-6.7 6.4z"/><path d="M12 21c-1.7 0-2.9-1.2-2.9-2.9 0-1.5 1.2-2.5 2.9-4.3 1.7 1.8 2.9 2.8 2.9 4.3 0 1.7-1.2 2.9-2.9 2.9z"/></svg>',
  m_cuore: '<svg viewBox="0 0 24 24" aria-hidden="true"><path class="ico-p" d="M12 20.3C7 16.8 3.3 13.5 3.3 9.3c0-2.7 2-4.8 4.5-4.8 1.7 0 3.3.9 4.2 2.5.9-1.6 2.5-2.5 4.2-2.5 2.5 0 4.5 2.1 4.5 4.8 0 4.2-3.7 7.5-8.7 11z"/></svg>',
  m_visto: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle class="ico-p" cx="12" cy="12" r="9"/><path d="m8 12.3 2.8 2.8 5.3-6"/></svg>',
  m_dacapo: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4.5 5v5h5"/><path d="M5 10a8 8 0 1 1-.8 4.5"/></svg>',
  m_prossimo: '<svg viewBox="0 0 24 24" aria-hidden="true"><path class="ico-p" d="M5 5.5v13l9.5-6.5z"/><path d="M18.5 5.5v13"/></svg>',
  m_info: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle class="ico-p" cx="12" cy="12" r="9"/><path d="M12 11.2v5M12 7.9h.01"/></svg>',
  apri: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/></svg>',
};

// colore di ripiego per chi non ha la locandina: sempre lo stesso per lo stesso titolo
function tinta(testo) {
  let h = 0;
  for (const c of String(testo)) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  const a = h % 360, b = (a + 40 + (h >> 8) % 60) % 360;
  return `linear-gradient(150deg, hsl(${a} 55% 32%), hsl(${b} 60% 14%))`;
}
function immagine(url, titolo, cls = "") {
  if (url) return `<img src="${esc(conChiave(url))}" alt="" loading="lazy" decoding="async" class="${cls}" data-titolo="${esc(titolo || "")}">`;
  return `<div class="segnaposto" style="background:${tinta(titolo)}">${esc(titolo)}</div>`;
}
// Copertine: se il PC non riesce a scaricarla al primo colpo (rete lenta, troppe richieste insieme a TMDB),
// riprova due volte con una pausa crescente; se non arriva, mette il riquadro colorato col titolo invece
// dell'icona dell'immagine rotta.
document.addEventListener("error", (e) => {
  const img = e.target;
  if (!img || img.tagName !== "IMG" || !/\/img\?/.test(img.getAttribute("src") || "")) return;
  const tentativi = Number(img.dataset.tentativi || 0);
  if (tentativi < 2) {
    img.dataset.tentativi = String(tentativi + 1);
    setTimeout(() => {
      const src = img.getAttribute("src").replace(/&riprova=\d+/, "");
      img.setAttribute("src", src + "&riprova=" + (tentativi + 1));
    }, 1500 * (tentativi + 1));
    return;
  }
  const titolo = img.dataset.titolo || img.alt || "";
  const box = document.createElement("div");
  box.className = "segnaposto " + (img.className || "");
  box.style.background = tinta(titolo);
  box.textContent = titolo;
  img.replaceWith(box);
}, true);
function avviso(testo, tipo = "ok") {
  const el = document.createElement("div");
  el.className = "avviso " + tipo;
  el.innerHTML = (tipo === "errore" ? ICONE.errore : ICONE.ok) + `<span>${esc(testo)}</span>`;
  $("#avvisi").appendChild(el);
  setTimeout(() => { el.style.transition = "opacity .4s"; el.style.opacity = "0"; setTimeout(() => el.remove(), 450); }, 3800);
}
function sfondoApp(url) {
  $("#sfondo-app").style.backgroundImage = url ? `url("${conChiave(url)}")` : "none";
}
// Upgrade only known TMDB backdrop URLs through the existing authenticated image proxy.
function varianteSfondoScheda(url) {
  if (!url || !url.startsWith("/img?")) return "";
  const origine = new URLSearchParams(url.slice(5)).get("u") || "";
  const match = /^https:\/\/image\.tmdb\.org\/t\/p\/w(?:300|780|1280)\/(\w+\.jpg)$/i.exec(origine);
  return match ? "/img?u=" + encodeURIComponent("https://image.tmdb.org/t/p/original/" + match[1]) : "";
}
function sfondoScheda(t) {
  const url = t.sfondo || t.poster;
  const backdrop = t.sfondo && t.sfondo !== t.poster;
  const hd = backdrop ? varianteSfondoScheda(t.sfondo) : "";
  return `<div class="img${backdrop ? "" : " locandina"}" data-sfondo-hd="${esc(hd)}" style="background-image:${url ? `url('${esc(conChiave(url))}')` : tinta(t.titolo)}"></div>`;
}
function aggiornaSfondoScheda() {
  const el = document.querySelector(".scheda-sfondo .img[data-sfondo-hd]");
  if (!el || !el.dataset.sfondoHd || el.dataset.hdTentato) return;
  const larghezza = el.getBoundingClientRect().width;
  // Avoid original downloads on narrow screens; physical pixels matter on larger displays.
  if (larghezza <= 640 || larghezza * (window.devicePixelRatio || 1) <= 1280) return;
  el.dataset.hdTentato = "1";
  const imm = new Image();
  imm.onload = () => {
    if (el.isConnected && imm.naturalWidth > 1280) el.style.backgroundImage = `url("${imm.src}")`;
  };
  imm.src = conChiave(el.dataset.sfondoHd);
}
window.addEventListener("resize", aggiornaSfondoScheda);
function sxey(st, ep) { return `S${String(st).padStart(2, "0")}E${String(ep).padStart(2, "0")}`; }
// pagina di un titolo da TMDB (anche se non ce l'hai)
function linkTitolo(tipo, id) { return id ? `#/titolo/${tipo === "film" || tipo === "movie" ? "film" : "serie"}-${id}` : null; }
function metaTitolo(t) {
  const parti = [];
  if (t.voto) parti.push(`<span class="voto"><span class="voto-stella">★</span><span>${esc(t.voto)}</span></span>`);
  if (t.anno) parti.push(`<span>${esc(t.anno)}</span>`);
  const nSt = Array.isArray(t.stagioni) ? t.stagioni.length : t.stagioni;
  if (t.tipo !== "film" && nSt) parti.push(`<span>${nSt === 1 ? tr("web.season_count_one", "1 season") : tr("web.season_count", "{count} seasons").replace("{count}", nSt)}</span>`);
  if (t.rete) parti.push(`<span>${esc(t.rete)}</span>`);
  if (t.durata) parti.push(`<span>${Math.floor(t.durata / 60) ? Math.floor(t.durata / 60) + " h " : ""}${t.durata % 60} min</span>`);
  for (const g of (t.generi || []).slice(0, 3)) parti.push(`<a class="chip" href="#/genere/${encodeURIComponent(g)}" aria-label="${tr("web.see_all_titles_for", "See all titles for {genre}").replace("{genre}", esc(g))}">${esc(g)}</a>`);
  return `<div class="meta">${parti.join("")}</div>`;
}

// ------------------------------------------------------------------ schede (card)
// Stato della serie (non quanto ne hai visto): il codice arriva dal PC, il nome segue la lingua.
function nomeProduzione(codice) {
  return { in_corso: tr("web.series_status_ongoing", "Ongoing"), attesa: tr("web.series_status_waiting", "Waiting for new episodes"),
    conclusa: tr("web.series_status_ended", "Ended"), cancellata: tr("web.series_status_canceled", "Canceled"),
    preparazione: tr("web.series_status_preparing", "In preparation") }[codice] || "";
}
function statoVisione(t) {
  const film = t.tipo === "film";
  const finito = film ? t.visto : t.totale > 0 && t.visti >= t.totale;
  const iniziato = t.visti > 0 || t.percentuale > 0 || t.in_riproduzione;
  // Hai visto tutto quello che è uscito, ma la serie continua: sei in pari, non l'hai finita.
  const continua = !film && ["in_corso", "attesa", "preparazione"].includes(t.produzione);
  const [classe, testo] = finito ? ["completo", continua ? tr("calendar.caught_up", "Caught up") : tr("web.completed_state", "Completato")] :
    iniziato ? ["iniziato", tr("web.watching", "In visione")] : ["iniziale", tr("web.not_started", "Non iniziato")];
  return `<div class="stato-visione ${classe}"><span aria-hidden="true">${finito ? "✓" : iniziato ? "▶" : "○"}</span>${testo}</div>`;
}

function disponibilitaTitolo(t) {
  if (t.ex) return `<div class="stato-pc assente">${tr("web.non_piu_pc", "Non più sul PC")}</div>`;
  if (t.tipo === "film" || !(t.episodi < t.totale)) return "";
  return `<div class="stato-pc parziale" title="${tr("web.partial_available", "Parzialmente disponibile")}">${tr("web.partial_count", "{available} di {total} sul PC · Parziale").replace("{available}", t.episodi).replace("{total}", t.totale)}</div>`;
}

function idsCodaHome() {
  return new Set(HOME?.coda_ids || (HOME?.coda || []).map(v => v.id));
}
function pulsanteCoda(id, nome, copertina = false) {
  if (!id) return "";
  const dentro = idsCodaHome().has(id);
  const label = (dentro ? tr("web.togli", "Remove") + " · " + tr("menu.coda", "Queue") : tr("queue.add", "Add to the queue")) + " · " + nome;
  const html = `<button type="button" class="${copertina ? "tondo-lista" : "coda-rapida"}" data-coda-film="${esc(id)}" data-coda-nome="${esc(nome)}" title="${esc(label)}" aria-label="${esc(label)}" aria-pressed="${dentro}">${dentro ? ICONE.spunta : ICONE.coda}</button>`;
  return copertina ? `<span class="sopra-copertina coda-poster">${html}</span>` : html;
}
function sincronizzaCoda(id, dentro) {
  const ids = idsCodaHome();
  if (dentro) ids.add(id); else ids.delete(id);
  if (HOME) HOME.coda_ids = [...ids];
  HOME_T = 0;
  document.querySelectorAll("[data-coda-film]").forEach(b => {
    if (b.dataset.codaFilm !== id) return;
    const label = (dentro ? tr("web.togli", "Remove") + " · " + tr("menu.coda", "Queue") : tr("queue.add", "Add to the queue")) + " · " + b.dataset.codaNome;
    b.setAttribute("aria-pressed", String(dentro));
    b.setAttribute("aria-label", label);
    b.title = label;
    b.innerHTML = dentro ? ICONE.spunta : ICONE.coda;
  });
}
const cambiCoda = new Set();
document.addEventListener("click", async ev => {
  const b = ev.target.closest("[data-coda-film]");
  if (!b) return;
  ev.preventDefault();
  ev.stopPropagation();
  const id = b.dataset.codaFilm;
  if (cambiCoda.has(id)) return;
  cambiCoda.add(id);
  b.disabled = true;
  try {
    const dentro = b.getAttribute("aria-pressed") !== "true";
    const r = await api("/api/fai", { azione: "coda", cosa: dentro ? "aggiungi" : "togli", film: id }).catch(() => ({}));
    if (!r.ok) return avviso(r.errore || tr("web.save_failed", "Could not save"), "errore");
    sincronizzaCoda(id, dentro);
  } finally { b.disabled = false; cambiCoda.delete(id); }
}, true);

function cardTitolo(t, opz = {}) {
  if (t.ex) return cardEx(t);
  const link = t.tipo === "film" ? `#/film/${encodeURIComponent(t.id)}` : `#/serie/${encodeURIComponent(t.id)}`;
  let badge = "";
  if (opz.nuovo) badge = '<span class="badge nuovo">' + tr("web.nuovo", "Nuovo") + '</span>';
  const mancanti = t.mancanti > 0
    ? `<div class="episodi-mancanti" title="${tr("web.missing_explanation", "Episodi usciti, assenti dal PC e non ancora visti")}">${t.mancanti} ${t.mancanti === 1 ? tr("web.missing_one", "mancante") : tr("web.mancanti", "mancanti")}</div>` +
      (t.disponibili_da_vedere ? `<div class="pronti-pc">${tr("web.available_unwatched", "{count} da vedere sul PC").replace("{count}", t.disponibili_da_vedere)}</div>` : "") : "";
  const voto = t.voto ? `<span class="voto-angolo">★ ${esc(t.voto)}</span>` : "";
  let avanz = "";
  const tot = t.totale || t.episodi;
  const ps = t.per_stagione || [];
  if (t.tipo !== "film" && ps.length > 1 && t.visti) {
    // una barretta per stagione, larga quanto i suoi episodi
    avanz = `<span class="avanz stagioni-barra">${ps.map((x) => `<span style="flex:${x.totale || 1}"><i style="width:${x.totale ? Math.min(100, Math.round(100 * x.visti / x.totale)) : 0}%"></i></span>`).join("")}</span>`;
  } else if (t.tipo !== "film" && tot && t.visti) {
    avanz = `<span class="avanz"><i style="width:${Math.min(100, Math.round(100 * t.visti / tot))}%"></i></span>`;
  }
  let sotto = t.anno || "";
  if (opz.perche) sotto = opz.perche;
  if (opz.uscita && t.prossimo) sotto = `${sxey(t.prossimo.st_visuale ?? t.prossimo.st, t.prossimo.ep_visuale ?? t.prossimo.ep)} · ${t.prossimo.quando}`;
  else if (t.tipo !== "film" && !opz.perche) sotto = riassuntoStagioni(t);
  if (t.tipo === "film" && t.percentuale > 0 && !t.visto) {
    avanz = `<span class="avanz"><i style="width:${Math.min(100, Number(t.percentuale))}%"></i></span>`;
  }
  // più di 2 stagioni: le prime due nella riga e «+N»; toccandolo, l'elenco completo sopra la copertina
  let sottoHtml = esc(sotto), elencoSt = "";
  if (t.tipo !== "film" && !opz.perche && !(opz.uscita && t.prossimo) && ps.length > 2) {
    const altre = ps.length - 2;
    sottoHtml = `<span class="sotto-testo">${esc(ps.slice(0, 2).map(statoStagioneBreve).join(" · "))}</span>` +
      `<span class="altre-st" role="button" tabindex="0" data-stagioni aria-expanded="false" aria-label="Mostra tutte le ${ps.length} stagioni">+${altre}</span>`;
    elencoSt = `<span class="elenco-st" hidden><span class="elenco-st-testa">${ps.length} stagioni<span class="elenco-st-chiudi" role="button" tabindex="0" aria-label="Chiudi">×</span></span>${
      ps.map((x) => `<span class="elenco-st-riga"><b>${x.n === 0 ? "Speciali" : `S${x.n}`}</b><span>${x.totale && x.visti >= x.totale ? "vista ✓" : (x.visti ? `${x.visti}/${x.totale} visti` : `${x.totale} ep`)}</span></span>`).join("")}</span>`;
  }
  // al passaggio del mouse: trama breve, cosa viene dopo e ▶ per farlo partire subito
  const guarda = t.tipo === "film" ? { film: t.id } : (t.da_vedere && !t.manca_prima ? { serie: t.id, st: t.da_vedere.st, ep: t.da_vedere.ep } : null);
  const dopo = t.tipo === "film" ? (t.visto ? tr("web.gia_visto", "Già visto") : tr("web.da_vedere", "Da vedere"))
    : t.manca_prima ? tr("web.next_episode", "Next: {episode}").replace("{episode}", sxey(t.manca_prima.st, t.manca_prima.ep)) + " · " + tr("web.non_sul_pc", "Not on your PC")
    : (t.da_vedere ? tr("web.next_episode", "Next: {episode}").replace("{episode}", sxey(t.da_vedere.st_visuale ?? t.da_vedere.st, t.da_vedere.ep_visuale ?? t.da_vedere.ep)) : (t.mancanti ? tr("web.to_download_count", "{count} to download").replace("{count}", t.mancanti) : tr("web.tutto_visto", "Tutto visto")));
  const sopra = `<span class="sopra"><span class="sopra-dopo">${esc(dopo)}</span>
      ${t.trama ? `<span class="sopra-trama">${esc(t.trama)}</span>` : ""}
      ${guarda ? `<button type="button" class="sopra-play" aria-label="${tr("web.watch_title", "Watch {title}").replace("{title}", esc(t.titolo))}" data-guarda='${esc(JSON.stringify(guarda))}' data-nome="${esc(t.titolo)}${guarda.st ? " " + sxey(t.da_vedere.st_visuale ?? guarda.st, t.da_vedere.ep_visuale ?? guarda.ep) : ""}">${ICONE.play}</button>` : ""}</span>`;
  const coda = t.tipo === "film" && !t.online ? pulsanteCoda(t.id, t.titolo, true) : "";
  const sf = esc(t.sfondo || t.poster || "");
  return `${coda ? `<div class="card" data-sfondo="${sf}"><a class="card-link" href="${link}">` : `<a class="card" href="${link}" data-sfondo="${sf}">`}
    <div class="imm">${immagine(t.poster, t.titolo)}${badge && voto ? `<span class="badge-coppia">${badge}${voto}</span>` : badge + voto}${avanz}${sopra}${elencoSt}</div>
    ${statoVisione(t)}<div class="titolo">${esc(t.titolo)}</div><div class="sotto">${sottoHtml}</div>
    ${disponibilitaTitolo(t)}${mancanti}</a>${coda ? coda + "</div>" : ""}`;
}
// I titoli visti restano consultabili anche dopo la rimozione dei file.
function cardEx(t) {
  const voto = t.voto ? `<span class="voto-angolo">★ ${esc(t.voto)}</span>` : "";
  const sotto = t.tipo === "film" ? [t.anno, tr("web.visto", "Visto")].filter(Boolean).join(" · ")
    : (t.totale ? tr("web.watched_episodes_total", "{watched} di {total} episodi visti").replace("{watched}", t.visti).replace("{total}", t.totale) : episodiVisti(t.visti));
  const avanz = t.tipo !== "film" && t.totale ? `<span class="avanz"><i style="width:${Math.min(100, Math.round(100 * t.visti / t.totale))}%"></i></span>` : "";
  const vai = t.tipo === "film" ? linkTitolo(t.tipo, t.tmdb) : `#/serie/${encodeURIComponent(t.id.replace(/^ex-/, ""))}`;
  return `<${vai ? `a href="${vai}"` : "div"} class="card card-ex" title="${tr("web.non_piu_pc", "Non è più sul PC")}">
    <div class="imm">${immagine(t.poster, t.titolo)}${voto}${avanz}
      <span class="sopra"><span class="sopra-dopo">${tr("web.non_piu_pc", "Non più sul PC")}</span>${t.trama ? `<span class="sopra-trama">${esc(t.trama)}</span>` : ""}</span></div>
    ${statoVisione(t)}<div class="titolo">${esc(t.titolo)}</div><div class="sotto">${esc(sotto)}</div>${disponibilitaTitolo(t)}</${vai ? "a" : "div"}>`;
}
function statoStagioneBreve(x) {
  return `S${x.n} ` + (x.totale && x.visti >= x.totale ? "✓" : (x.visti ? `${x.visti}/${x.totale}` : `${x.totale} ep`));
}
// «+N» delle stagioni: apre/chiude l'elenco senza aprire la scheda (è dentro il link della copertina)
function chiudiElenchiStagioni(tranne) {
  $$(".elenco-st:not([hidden])").forEach((el) => { if (el !== tranne) { el.hidden = true; el.closest(".card")?.querySelector("[data-stagioni]")?.setAttribute("aria-expanded", "false"); } });
}
function gestisciElencoStagioni(ev) {
  const piu = ev.target instanceof Element && ev.target.closest("[data-stagioni]");
  const chiudi = ev.target instanceof Element && ev.target.closest(".elenco-st-chiudi");
  const dentro = ev.target instanceof Element && ev.target.closest(".elenco-st");
  if (!piu && !dentro) { if (ev.type === "click") chiudiElenchiStagioni(null); return; }
  if (ev.type === "keydown" && ev.key !== "Enter" && ev.key !== " ") return;
  ev.preventDefault(); ev.stopPropagation();
  const card = (piu || dentro).closest(".card"), el = card && card.querySelector(".elenco-st");
  if (!el) return;
  if (chiudi) { el.hidden = true; card.querySelector("[data-stagioni]")?.setAttribute("aria-expanded", "false"); card.querySelector("[data-stagioni]")?.focus(); return; }
  if (piu) {
    const apri = el.hidden;
    chiudiElenchiStagioni(el);
    el.hidden = !apri;
    piu.setAttribute("aria-expanded", String(apri));
  }
}
document.addEventListener("click", gestisciElencoStagioni, true);
document.addEventListener("keydown", (ev) => {
  if (ev.key === "Escape" && $(".elenco-st:not([hidden])")) { chiudiElenchiStagioni(null); return; }
  gestisciElencoStagioni(ev);
}, true);
// «S1 ✓ · S2 3/7 · S3 8 ep»: ogni stagione con i suoi episodi
function riassuntoStagioni(t) {
  const ps = t.per_stagione || [];
  if (!ps.length) return tr("web.episodes_count", "{count} episodes").replace("{count}", t.totale || t.episodi);
  if (ps.length === 1) { const x = ps[0]; return `S${x.n} · ` + (x.visti >= x.totale && x.totale ? tr("web.season_summary_all_watched", "{count} episodes, all watched").replace("{count}", x.totale) : (x.visti ? tr("web.season_summary_progress", "{watched} of {total} watched").replace("{watched}", x.visti).replace("{total}", x.totale) : tr("web.episodes_count", "{count} episodes").replace("{count}", x.totale))); }
  return ps.map((x) => `S${x.n} ` + (x.totale && x.visti >= x.totale ? "✓" : (x.visti ? `${x.visti}/${x.totale}` : tr("web.episodes_short", "{count} eps").replace("{count}", x.totale)))).join(" · ");
}
function cardContinua(c) {
  const link = c.tipo === "film" ? `#/film/${encodeURIComponent(c.film)}` : `#/serie/${encodeURIComponent(c.serie)}`;
  const s = c.tipo === "film" ? (c.resto ? tr("web.minutes_left", "{minutes} min left").replace("{minutes}", c.resto) : tr("web.film", "Film"))
    : `${sxey(c.st_visuale ?? c.st, c.ep_visuale ?? c.ep)}${c.ep_titolo ? " · " + c.ep_titolo : ""}`;
  const dati = c.tipo === "film" ? { film: c.film } : { serie: c.serie, st: c.st, ep: c.ep };
  const nome = c.tipo === "film" ? c.titolo : `${c.titolo} ${sxey(c.st_visuale ?? c.st, c.ep_visuale ?? c.ep)}`;
  const menu = { dati, nome, titolo: c.titolo, link, dallaHome: true, puoi_guardare: !!c.puoi_guardare, successivo: c.successivo || null, protetto: !!c.protetto };
  const serie = c.serie_totale ? Math.min(100, Math.round(100 * (c.serie_visti || 0) / c.serie_totale)) : null;
  return `<div class="card card-larga card-continua" role="group" aria-label="${esc(c.titolo)}" data-gruppo="${esc(c.gruppo || "")}">
    <div class="cc-corpo"><div class="sovra"><a class="t" href="${link}">${esc(c.titolo)}</a><span class="s">${esc(s)}</span></div>
      ${barraContinua("cc-ep", c.tipo === "film" ? tr("web.film", "Film") : tr("home.episode", "Episode"), Math.round(c.pct || 0))}
      ${serie === null ? "" : barraContinua("cc-serie", tr("home.series", "Series"), serie, true)}
      <div class="cc-azioni">
        ${c.puoi_guardare ? `<button type="button" class="play" aria-label="${esc(nome)}: ${esc(etichettaRipresa(c))}" data-guarda='${esc(JSON.stringify(dati))}' data-nome="${esc(c.titolo)}">${ICONE.play}<span class="cc-etichetta">${esc(etichettaRipresa(c))}</span></button>` : `<span class="cc-assente">${tr("web.non_sul_pc", "Not on your PC")}</span>`}
        ${c.tipo === "film" && c.puoi_guardare ? pulsanteCoda(c.film, c.titolo) : ""}
        <button type="button" class="cc-menu" data-menu-continua='${esc(JSON.stringify(menu))}' aria-haspopup="menu" aria-expanded="false" aria-label="${esc(tr("home.more_actions", "More actions for {title}").replace("{title}", c.titolo))}">${ICONE.altro}</button>
      </div></div>
    <a href="${link}" class="imm" tabindex="-1" aria-hidden="true">${immagine(c.poster || c.sfondo, c.titolo)}</a>
  </div>`;
}
function barraContinua(classe, nome, pct, sempre = false) {
  return pct || sempre ? `<div class="cc-barra ${classe}"><span>${esc(nome)}</span><b>${pct}%</b><span class="avanz"><i style="width:${pct}%"></i></span></div>` : "";
}
// Il minuto a cui ti sei fermato: 14:32, oppure 1:02:03.
function puntoRipresa(secondi) {
  const s = Math.max(0, Math.floor(Number(secondi) || 0)), due = (n) => String(n).padStart(2, "0");
  const ore = Math.floor(s / 3600), minuti = Math.floor(s / 60) % 60;
  return ore ? `${ore}:${due(minuti)}:${due(s % 60)}` : `${minuti}:${due(s % 60)}`;
}
function etichettaRipresa(c) {
  if (c.punto_s > 0) return tr("home.resume_at", "Resume {time}").replace("{time}", puntoRipresa(c.punto_s));
  return c.punto_s == null && c.pct ? tr("web.resume", "Resume") : tr("web.watch", "Watch");
}
function testoSaga(saga) {
  const visti = saga.parti.filter((p) => p.visto).length;
  return tr("web.saga_library_count", "{owned} of {total} in library").replace("{owned}", saga.parti.filter((p) => p.hai).length).replace("{total}", saga.parti.length)
    + (visti ? " · " + visteSaga(visti) : "");
}
function episodiVisti(n) { return n === 1 ? tr("web.episodes_watched_one", "1 episode watched") : tr("web.episodes_watched_count", "{count} episodes watched").replace("{count}", n); }
function visteSaga(n) { return n === 1 ? tr("web.saga_watched_count_one", "1 watched") : tr("web.saga_watched_count", "{count} watched").replace("{count}", n); }
// Titoli presi da internet: il nome è sempre scritto, perché il logo grafico non esiste per tutti.
function cardScopri(t) {
  const film = t.tipo_tmdb === "movie" || t.tipo === "film";
  return `<a class="card card-larga card-scopri" href="${linkTitolo(film ? "film" : "serie", t.tmdb) || "#/consigliati"}" data-gruppo="${esc(t.gruppo || "")}">
    <span class="imm">${immagine(t.sfondo || t.poster, t.titolo)}${t.voto ? `<span class="voto-angolo">★ ${esc(t.voto)}</span>` : ""}
      <span class="sovra"><span class="t">${esc(t.titolo)}</span><span class="s">${esc([t.anno, tr("home.not_on_pc", "Not on your PC")].filter(Boolean).join(" · "))}</span></span></span></a>`;
}
function fila(titolo, elementi, html, opz = {}) {
  if (!elementi || !elementi.length) return "";
  const id = "f" + Math.random().toString(36).slice(2, 8);
  const listaId = id + "-titoli";
  return `<section class="fila" aria-labelledby="${id}">
    <div class="fila-testa"><div class="fila-intestazione"><h2 id="${id}">${opz.icona ? `<span class="fila-icona" aria-hidden="true">${opz.icona}</span>` : ""}${esc(titolo)} <span class="conta" aria-label="${tr("web.item_count_aria", "{count} items").replace("{count}", elementi.length)}">${elementi.length}</span></h2>${opz.descrizione ? `<p class="fila-descrizione">${esc(opz.descrizione)}</p>` : ""}</div>${opz.filtri || ""}
      ${opz.tutti ? `<a href="${opz.tutti}" aria-label="${tr("web.see_all_in_section", "See all titles in {section}").replace("{section}", esc(titolo))}">${esc(opz.testoTutti || tr("web.vedi_tutto", "See all"))}</a>` : ""}</div>
    <button type="button" class="freccia sx" aria-label="${tr("web.scorri_sinistra", "Scroll left in")} ${esc(titolo)}" aria-controls="${listaId}">${ICONE.sx}</button>
    <div class="scorri" id="${listaId}" role="group" aria-label="${tr("web.titoli_sezione", "Titles in section")} ${esc(titolo)}">${elementi.map(html).join("")}</div>
    <button type="button" class="freccia dx" aria-label="${tr("web.scorri_destra", "Scroll right in")} ${esc(titolo)}" aria-controls="${listaId}">${ICONE.dx}</button>
  </section>`;
}

// ------------------------------------------------------------------ home
function scheletroHome() {
  const fila = (n, larga) => `<div class="fila"><div class="fila-testa"><span class="scheletro" style="width:180px;height:22px;border-radius:8px"></span></div>
    <div class="scorri">${Array.from({ length: n }, () => `<div class="card ${larga ? "card-larga" : ""}"><div class="imm scheletro"></div></div>`).join("")}</div></div>`;
  return `<div class="pagina"><div class="hero scheletro-hero"><div class="hero-testi">
      <span class="scheletro" style="display:block;width:160px;height:14px;border-radius:6px;margin-bottom:18px"></span>
      <span class="scheletro" style="display:block;width:min(480px,40vw);height:64px;border-radius:14px;margin-bottom:18px"></span>
      <span class="scheletro" style="display:block;width:min(560px,46vw);height:60px;border-radius:10px"></span></div></div>
    ${fila(4, true)}${fila(8)}</div>`;
}
function filaContinuaHome(elementi) {
  return fila(tr("web.continua_guardare", "Continua a guardare"), elementi, cardContinua,
    { descrizione: tr("web.riprendi_descrizione", "Riprendi film ed episodi dal punto in cui ti eri fermato"), icona: ICONE.m_riprendi,
      filtri: filtriHome("continua", elementi) });
}
// Filtri delle righe della Home: compaiono se c'è qualcosa da dividere, e allora ci sono sempre tutti.
const FILTRI_HOME = { continua: "tutti", consigliati: "tutti" };
function filtriHome(riga, elementi) {
  const presenti = ["serie", "film", "anime"].filter(g => (elementi || []).some(e => e.gruppo === g));
  if (presenti.length < 2) { FILTRI_HOME[riga] = "tutti"; return ""; }
  const nomi = { tutti: tr("web.tutti", "All"), serie: tr("menu.serie_tv", "TV shows"), film: tr("menu.film", "Movies"), anime: tr("menu.anime", "Anime") };
  return `<div class="filtri-home" role="group" aria-label="${esc(tr("home.filter_row", "Filter titles"))}">${["tutti", "serie", "film", "anime"].map(g =>
    `<button type="button" data-filtro-home="${riga}" data-valore="${g}" aria-pressed="${g === FILTRI_HOME[riga]}">${esc(nomi[g])}</button>`).join("")}</div>`;
}
function chiaveVisione(d) { return d.film ? `film:${d.film}` : `serie:${d.serie}:${d.st}:${d.ep}`; }
const VISTI_IN_ATTESA = new Map();   // «Segna come visto» dalla Home: si può annullare prima che parta
function applicaStatoFila(radice, riga) {
  const filtro = FILTRI_HOME[riga];
  $$(".card[data-gruppo]", radice).forEach(card => {
    const menu = $("[data-menu-continua]", card);
    const attesa = menu && VISTI_IN_ATTESA.get(chiaveVisione(JSON.parse(menu.dataset.menuContinua).dati));
    card.classList.toggle("in-attesa", !!attesa);
    card.hidden = (filtro !== "tutti" && card.dataset.gruppo !== filtro) || !!attesa?.confermato;
  });
  const scorri = $(".scorri", radice);
  $(".niente-filtro", radice)?.remove();
  if (scorri && filtro !== "tutti" && !$$(".card", radice).some(card => !card.hidden)) scorri.insertAdjacentHTML("afterbegin", `<p class="vuoto vuoto-piccolo niente-filtro" role="status">${esc(riga === "continua" ? tr("home.nothing_halfway", "Nothing left halfway here") : tr("web.nessun_titolo_filtro", "No titles match this filter"))}</p>`);
  $$("[data-filtro-home]", radice).forEach(b => b.setAttribute("aria-pressed", String(b.dataset.valore === filtro)));
}

const FILE_HOME = {
  continua: filaContinuaHome,
  uscita: elementi => fila(tr("web.in_uscita", "In uscita"), elementi, t => cardTitolo(t, { uscita: true }), { tutti: "#/uscite", icona: ICONE.m_calendario, descrizione: tr("web.prossime_novita", "Le prossime novità in arrivo") }),
  nuovi: elementi => fila(tr("web.appena_arrivati", "Appena arrivati"), elementi, t => cardTitolo(t, { nuovo: true }), { icona: ICONE.m_arrivi, descrizione: tr("web.ultimi_aggiunti", "Gli ultimi titoli aggiunti alla libreria") }),
  serie: elementi => fila(tr("menu.serie_tv", "Serie TV"), elementi, t => cardTitolo(t), { tutti: "#/elenco/serie", icona: ICONE.m_serie, descrizione: tr("web.esplora_serie", "Esplora tutte le serie disponibili") }),
  anime: elementi => fila(tr("menu.anime", "Anime"), elementi, t => cardTitolo(t), { tutti: "#/elenco/anime", icona: ICONE.m_anime, descrizione: tr("web.animazione_storie", "Animazione e storie da scoprire") }),
  film: elementi => fila(tr("menu.film", "Film"), elementi, t => cardTitolo(t), { tutti: "#/elenco/film", icona: ICONE.m_film, descrizione: tr("web.tutti_film_raccolta", "Tutti i film della tua raccolta") })
};
let refreshHomeInCorso = false;
/** Un aggiornamento che arriva mentre guardi più in basso non deve spostarti: la riga che hai davanti resta dov'era, anche se sopra ne compare o sparisce una. */
function tieniFermo(cambia) {
  const y = contenuto.scrollTop, alto = contenuto.getBoundingClientRect().top;
  const riga = y > 0 && $$("[id$='-home'], .scopri-home", contenuto).find((r) => r.offsetHeight > 0 && r.getBoundingClientRect().bottom > alto + 90);
  const prima = riga ? riga.getBoundingClientRect().top : 0;
  cambia();
  contenuto.scrollTo({ top: y, behavior: "instant" });
  if (riga && riga.isConnected && riga.offsetHeight) contenuto.scrollTo({ top: contenuto.scrollTop + riga.getBoundingClientRect().top - prima, behavior: "instant" });
}
const firmeFileHome = new Map();
function aggiornaFilaHome(radice, chiave, elementi) {
  const firma = JSON.stringify(elementi);
  if (firma === firmeFileHome.get(chiave)) return;
  if (chiave === "continua" && aggiornaSoloAvanzamentoContinua(radice, elementi, firmeFileHome.get(chiave))) {
    firmeFileHome.set(chiave, firma);
    return;
  }
  const x = $(".scorri", radice)?.scrollLeft || 0;
  const attivo = document.activeElement;
  const avevaFocus = radice.contains(attivo);
  const ancora = avevaFocus && attivo.getAttribute("href");
  const comando = avevaFocus && attivo.getAttribute("data-guarda");
  const menu = avevaFocus && attivo.dataset?.menuContinua && JSON.parse(attivo.dataset.menuContinua).link;
  const freccia = avevaFocus && (attivo.classList.contains("sx") ? ".freccia.sx"
    : attivo.classList.contains("dx") ? ".freccia.dx" : "");
  $(".fila", radice)?._scollegaFila?.();
  const firmaPrima = firmeFileHome.get(chiave);
  if (!firmaPrima || !elementi?.length || !riconciliaFila(radice, () => FILE_HOME[chiave](JSON.parse(firmaPrima)), () => FILE_HOME[chiave](elementi)))
    radice.innerHTML = FILE_HOME[chiave](elementi);
  collegaFile(radice);
  const scorrimento = $(".scorri", radice);
  if (scorrimento) scorrimento.scrollTo({ left: x, behavior: "instant" });
  if (avevaFocus && !(attivo.isConnected && document.activeElement === attivo)) {
    const nuovo = $$("a[href], button[data-guarda]", radice).find(el =>
      (ancora && el.getAttribute("href") === ancora) || (comando && el.getAttribute("data-guarda") === comando));
    const altro = menu && $$("[data-menu-continua]", radice).find(el => JSON.parse(el.dataset.menuContinua).link === menu);
    (nuovo || altro || (freccia && $(freccia, radice)) || scorrimento || radice).focus({ preventScroll: true });
  }
  firmeFileHome.set(chiave, firma);
}
// ---- aggiornamento di una riga senza ricrearla: restano le stesse schede, cambia solo ciò che è diverso.
// Si confrontano il disegno di prima e quello nuovo, così le modifiche fatte dal vivo (copertina di ripiego,
// filtro, scheda in attesa) non vengono scambiate per dati cambiati.
function unisciNodo(vivo, prima, dopo) {
  if (prima.isEqualNode(dopo)) return;
  if (vivo.nodeType !== 1) { vivo.nodeValue = dopo.nodeValue; return; }
  for (const n of new Set([...prima.getAttributeNames(), ...dopo.getAttributeNames()])) {
    const nuovo = dopo.getAttribute(n);
    if (prima.getAttribute(n) === nuovo) continue;
    if (nuovo === null) vivo.removeAttribute(n); else vivo.setAttribute(n, nuovo);
  }
  const vivi = [...vivo.childNodes], vecchi = [...prima.childNodes], nuovi = [...dopo.childNodes];
  if (vivi.length !== vecchi.length) { vivo.replaceChildren(...nuovi); return; }
  const tipo = x => x.nodeName + "." + (x.classList?.[0] || ""), liberi = new Set(vecchi.keys());
  const finali = nuovi.map(n => {
    const i = [...liberi].find(k => tipo(vecchi[k]) === tipo(n));
    if (i === undefined) return n;
    liberi.delete(i);
    unisciNodo(vivi[i], vecchi[i], n);
    return vivi[i];
  });
  liberi.forEach(i => vivi[i].remove());
  finali.forEach((n, i) => { if (vivo.childNodes[i] !== n) vivo.insertBefore(n, vivo.childNodes[i] || null); });
}
function riconciliaFila(radice, disegnaPrima, disegnaDopo) {
  const riga = $(".fila", radice), scorri = $(".scorri", radice);
  if (!riga || !scorri?.children?.length) return false;
  const modello = html => { const t = document.createElement("template"); t.innerHTML = html; return t.content; };
  const prima = modello(disegnaPrima()), dopo = modello(disegnaDopo());
  const vecchie = [...($(".scorri", prima)?.children || [])], nuove = [...($(".scorri", dopo)?.children || [])], vive = [...scorri.children];
  if (!nuove.length || vecchie.length !== vive.length) return false;
  const chiave = c => { const m = $("[data-menu-continua]", c); return m ? JSON.stringify(JSON.parse(m.dataset.menuContinua).dati) : c.getAttribute("href") || $("a[href]", c)?.getAttribute("href") || ""; };
  // Altra copertina o altro video da far partire: è un'altra scheda, non un aggiornamento.
  const sostanza = c => [...$$("img", c).map(i => i.getAttribute("src")), ...$$("[data-guarda]", c).map(b => b.dataset.guarda)].join("\n");
  const chiavi = vecchie.map(chiave), chiaviNuove = nuove.map(chiave);
  if ([chiavi, chiaviNuove].some(k => k.includes("") || new Set(k).size !== k.length)) return false;
  scorri.classList.add("senza-animazione");
  const finali = nuove.map((n, i) => {
    const k = chiavi.indexOf(chiaviNuove[i]);
    if (k < 0 || sostanza(vecchie[k]) !== sostanza(n)) return n;
    unisciNodo(vive[k], vecchie[k], n);
    return vive[k];
  });
  vive.forEach(v => { if (!finali.includes(v)) v.remove(); });
  finali.forEach((n, i) => { if (scorri.children[i] !== n) scorri.insertBefore(n, scorri.children[i] || null); });
  const conta = $(".conta", riga), contaNuova = $(".conta", dopo);
  if (conta && contaNuova) { conta.textContent = contaNuova.textContent; conta.setAttribute("aria-label", contaNuova.getAttribute("aria-label")); }
  const f = $(".filtri-home", riga), fPrima = $(".filtri-home", prima), fDopo = $(".filtri-home", dopo);
  if (!!fPrima !== !!fDopo || (fPrima && !fPrima.isEqualNode(fDopo))) {
    if (f && fDopo) f.replaceWith(fDopo);
    else if (f) f.remove();
    else if (fDopo) $(".fila-intestazione", riga)?.after(fDopo);
  }
  return true;
}
// Live position updates must not recreate cards or reload decoded thumbnails.
function aggiornaSoloAvanzamentoContinua(radice, elementi, firmaPrima) {
  if (!firmaPrima || !Array.isArray(elementi) || !elementi.length) return false;
  const prima = JSON.parse(firmaPrima);
  if (!Array.isArray(prima) || prima.length !== elementi.length) return false;
  const struttura = ({ pct, resto, punto_s, ...altri }) => JSON.stringify(altri);
  // Changes to episode, order, artwork, available actions or any other field
  // still use the normal renderer rather than leaving stale details on screen.
  if (!elementi.every((c, i) => struttura(c) === struttura(prima[i]))) return false;
  const carte = $$(".scorri > .card-larga", radice);
  if (carte.length !== elementi.length) return false;
  const nodi = carte.map(c => ({ imm: $(".imm", c), sotto: $(".sovra .s", c), testa: $(".sovra", c) }));
  if (nodi.some(n => !n.imm || !n.sotto || !n.testa)) return false;
  elementi.forEach((c, i) => {
    const {sotto, testa} = nodi[i];
    const pct = Math.round(c.pct || 0);
    if (Math.round(prima[i].pct || 0) !== pct) {
      const barra = $(".cc-ep", carte[i]);
      if (!pct) barra?.remove();
      else if (!barra) testa.insertAdjacentHTML("afterend", barraContinua("cc-ep", c.tipo === "film" ? tr("web.film", "Film") : tr("home.episode", "Episode"), pct));
      else {
        $("i", barra).style.width = `${pct}%`;
        $("b", barra).textContent = `${pct}%`;
      }
    }
    const etichetta = $(".cc-etichetta", carte[i]), testo = etichettaRipresa(c);
    if (etichetta && etichetta.textContent !== testo) {
      const play = etichetta.closest("button");
      play.setAttribute("aria-label", (play.getAttribute("aria-label") || "").replace(etichetta.textContent, testo));
      etichetta.textContent = testo;
    }
    if (c.tipo === "film" && c.resto !== prima[i].resto) {
      sotto.textContent = c.resto
        ? tr("web.minutes_left", "{minutes} min left").replace("{minutes}", c.resto)
        : tr("web.film", "Film");
    }
  });
  return true;
}
function aggiornaFileHome(d) {
  const chiavi = Object.keys(FILE_HOME);
  const radici = chiavi.map(chiave => $(`#${chiave}-home`));
  const vuoto = $("#vuoto-home");
  if (!vuoto || radici.some(radice => !radice)) return false;
  tieniFermo(() => chiavi.forEach((chiave, i) => aggiornaFilaHome(radici[i], chiave, d[chiave])));
  vuoto.hidden = !!(d.serie.length || d.anime.length || d.film.length);
  return true;
}
async function aggiornaHomeSilenziosa() {
  if (refreshHomeInCorso || document.hidden || PLAYER || rotta().pagina !== "home"
      || $("#modale:not([hidden])")) return;
  const revisione = REVISIONE_ROTTA, generazione = GENERAZIONE_PLAYER;
  const valida = () => !document.hidden && !PLAYER && !$("#modale:not([hidden])")
    && rotta().pagina === "home" && REVISIONE_ROTTA === revisione && GENERAZIONE_PLAYER === generazione;
  refreshHomeInCorso = true;
  try {
    PAGINA_T = Date.now();
    return await paginaHome({ silenziosa: true, valida });
  } finally { refreshHomeInCorso = false; }
}

let richiestaHome = 0;
function mostraAvvisoHome(rete, mantieni, accesso = false) {
  const tipo = accesso ? "accesso" : rete ? "rete" : "errore";
  const presente = $("#home-connessione");
  if (presente?.dataset.tipo === tipo && presente.dataset.mantieni === String(mantieni)) return;
  if (!mantieni) contenuto.innerHTML = '<div class="pagina"></div>';
  else presente?.remove();
  const pagina = $(".pagina", contenuto);
  const avviso = document.createElement("section");
  avviso.id = "home-connessione";
  avviso.dataset.tipo = tipo;
  avviso.dataset.mantieni = String(mantieni);
  avviso.className = "avvisi-home";
  avviso.setAttribute("role", "status");
  const messaggio = accesso ? tr("web.home_access_required", "Accesso non disponibile. Riprova dopo il collegamento.")
    : rete ? tr("login.pc_unavailable", "Il PC non risponde: è acceso?")
    : tr("web.home_unavailable", "Impossibile aggiornare la Home.");
  avviso.innerHTML = `<div class="vuoto vuoto-piccolo"><p>${esc(messaggio)}</p>
    ${rete && mantieni ? `<p>${esc(tr("web.home_offline_cached", "Sono mostrati gli ultimi dati disponibili, che potrebbero non essere aggiornati."))}</p>` : ""}
    <button type="button" class="b b-vetro b-piccolo">${esc(tr("web.riprova", "Riprova"))}</button></div>`;
  pagina.prepend(avviso);
  const b = $("button", avviso), hash = location.hash, revisione = REVISIONE_ROTTA;
  b.onclick = async () => {
    if (b.disabled || !contenuto.contains(b) || hash !== location.hash || revisione !== REVISIONE_ROTTA) return;
    b.disabled = true;
    try {
      if ($("#vuoto-home")) await aggiornaHomeSilenziosa();
      else await paginaHome();
    } finally { b.disabled = false; }
  };
}

async function paginaHome({ silenziosa = false, valida = () => true } = {}) {
  const richiesta = ++richiestaHome, rottaIniziale = location.hash, revisione = REVISIONE_ROTTA;
  const corrente = () => valida() && richiesta === richiestaHome && location.hash === rottaIniziale && revisione === REVISIONE_ROTTA;
  if (!silenziosa && !HOME && !$("#home-connessione") && !$("#vuoto-home")) contenuto.innerHTML = scheletroHome();
  let d, offline = false;
  try { d = await api("/api/home"); }
  catch (e) {
    if (!corrente()) return;
    const rete = !e?.status && ["TypeError", "AbortError", "TimeoutError"].includes(e?.name);
    const accesso = [401, 403].includes(e?.status);
    if (accesso) { HOME = null; HOME_T = 0; }
    if (rete && rotta().pagina === "home") {
      if ($("#vuoto-home")) { mostraAvvisoHome(true, true); return; }
      // Only the last successful response in this authenticated document, never persisted.
      if (HOME?.pronta) { d = HOME; offline = true; }
      else { mostraAvvisoHome(true, false); return; }
    } else {
      mostraAvvisoHome(false, false, accesso);
      return;
    }
  }
  if (!corrente() || (silenziosa && !d.pronta)) return;
  if (!offline) $("#home-connessione")?.remove();
  if (!offline && silenziosa && aggiornaFileHome(d)) {
    HOME = d; HOME_T = Date.now();
    return true;
  }
  if (!d.pronta) {
    if (d.primo_avvio) { location.replace("#/inizio/guida"); return; }
    if (d.errore) {
      contenuto.innerHTML = `<div class="attesa"><div>${ICONE.errore}<h2>${tr("web.errore_lettura_libreria", "Non riesco a leggere la libreria")}</h2>${esc(d.errore)}<br><br>
        <button type="button" class="b b-primario b-piccolo" id="b-riprova">${tr("web.riprova", "Riprova")}</button>
        <a class="b b-vetro b-piccolo" href="#/impostazioni">${tr("menu.impostazioni", "Impostazioni")}</a></div></div>`;
      $("#b-riprova").onclick = async () => { await fai("libreria_riprova"); if (corrente()) paginaHome(); };
      return;
    }
    const minuti = d.da >= 60 ? tr("web.since_minutes", "· {count} min ago").replace("{count}", Math.floor(d.da / 60)) : "";
    contenuto.innerHTML = `<div class="attesa"><div><div class="rotella"></div>${esc(d.messaggio || tr("web.leggo_libreria", "Leggo la libreria…"))}<br><small>${tr("web.primo_controllo_online", "La prima volta controllo le serie online: qualche minuto")}${minuti}.</small></div></div>`;
    // Anche da Film, Serie TV e Anime: finita la lettura deve comparire l'elenco, non restare l'attesa.
    setTimeout(() => {
      if (!corrente()) return;
      if (rotta().pagina === "home") paginaHome();
      else if (rotta().pagina === "elenco") { HOME = null; paginaElenco(rotta().arg); }
    }, 4000);
    return;
  }
  const y = contenuto.scrollTop;
  if (silenziosa) clearInterval(timerHero);
  if (!offline) { HOME = d; HOME_T = Date.now(); }
  for (const chiave of Object.keys(FILE_HOME)) firmeFileHome.set(chiave, JSON.stringify(d[chiave]));
  const ev = d.evidenza || [];
  $$(".fila", contenuto).forEach(f => f._scollegaFila?.());
  contenuto.innerHTML = `<div class="pagina">
    ${ev.length ? `<section class="hero" aria-roledescription="${tr("web.carousel", "carousel")}" aria-label="${tr("web.featured", "Featured")}">
      ${ev.map((t, i) => `<div class="hero-slide${i === 0 ? " attiva" : ""}" id="hero-slide-${i}" role="group" aria-roledescription="slide" aria-label="${tr("web.slide_number", "Slide {index} of {total}").replace("{index}", i + 1).replace("{total}", ev.length)}" aria-labelledby="hero-tab-${i}" data-i="${i}">
        <div class="hero-img${t.sfondo ? "" : " locandina"}" style="background-image:${t.sfondo || t.poster ? `url('${esc(conChiave(t.sfondo || t.poster))}')` : tinta(t.titolo)}"></div>
      </div>`).join("")}
      <div class="hero-testi" id="hero-testi"></div>
      <div class="hero-poster" id="hero-poster" aria-hidden="true"></div>
      ${ev.length > 1 ? `<button type="button" class="hero-freccia sx" data-hero-passo="-1" aria-label="${tr("web.titolo_precedente", "Titolo precedente")}">${ICONE.sx}</button>
      <button type="button" class="hero-freccia dx" data-hero-passo="1" aria-label="${tr("web.titolo_successivo", "Titolo successivo")}">${ICONE.dx}</button>` : ""}
      <div class="hero-punti" role="tablist">${ev.map((t, i) => `<button type="button" role="tab" id="hero-tab-${i}" aria-controls="hero-slide-${i}" aria-label="${esc(t.titolo)}" aria-selected="${i === 0}" tabindex="${i === 0 ? "0" : "-1"}" class="${i === 0 ? "attivo" : ""}" data-vai="${i}"></button>`).join("")}</div>
    </section>` : `<div style="height:120px"></div>`}
    <div class="avvisi-home" id="avvisi-home"></div>
    ${Object.entries(FILE_HOME).map(([chiave, disegna]) => `<div id="${chiave}-home" tabindex="-1">${disegna(d[chiave])}</div>${chiave === "continua" ? window.htmlScopri?.() || "" : ""}`).join("")}
    <div id="vuoto-home" ${d.serie.length || d.anime.length || d.film.length ? "hidden" : ""}><div class="vuoto"><h2>${tr("web.libreria_vuota", "La libreria è vuota")}</h2>${tr("web.scegli_cartella_impostazioni", "Scegli la cartella dei film in Impostazioni.")}</div></div>
  </div>`;
  if (ev.length) avviaHero(ev, d.riprese || d.continua || []);
  collegaFile();
  if (!offline) window.caricaScopriHome?.();
  if (offline) mostraAvvisoHome(true, true);
  else if (window.avvisiHome) avvisiHome();
  if (silenziosa) contenuto.scrollTo({ top: y, behavior: "instant" });
  return !offline;
}
function azioneHero(t, riprese) {
  const a = t.azione;
  if (t.online) return null;
  if (t.tipo === "film") return { cosa: { film: t.id }, testo: etichettaRipresa(riprese.find(r => r.film === t.id) || { pct: t.percentuale }) };
  if (a?.st == null || a?.ep == null) return null;
  return { cosa: { serie: t.id, st: a.st, ep: a.ep },
    testo: (a.nuovo ? tr("home.watch_episode", "Watch {episode}") : tr("home.resume_episode", "Resume {episode}")).replace("{episode}", sxey(a.st_visuale ?? a.st, a.ep_visuale ?? a.ep)) };
}
function avviaHero(ev, riprese) {
  let i = 0, toccoX = null;
  const hero = $(".hero");
  const punti = $$(".hero-punti button");
  const movimentoRidotto = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const mostra = (n) => {
    if (!document.body.contains(hero)) return;
    i = (n + ev.length) % ev.length;
    $$(".hero-slide").forEach((s, k) => {
      const attiva = k === i;
      s.classList.toggle("attiva", attiva);
      s.setAttribute("aria-hidden", String(!attiva));
    });
    punti.forEach((b, k) => {
      const attivo = k === i;
      b.classList.toggle("attivo", attivo);
      b.setAttribute("aria-selected", String(attivo));
      b.setAttribute("tabindex", attivo ? "0" : "-1");
      b.style.animation = "none"; void b.offsetWidth; b.style.animation = "";
    });
    const t = ev[i];
    const motivi = {"Continua a guardare": "web.continua_guardare", "Appena arrivato": "web.appena_arrivato",
                    "Dalla tua libreria": "web.from_library", "Titoli del momento": "home.trending_now"};
    const guarda = azioneHero(t, riprese);
    $("#hero-testi").innerHTML = `
      <div class="hero-motivo">${esc(tr(motivi[t.motivo], t.motivo || ""))}</div>
      <h1>${esc(t.titolo)}</h1>
      ${metaTitolo(t)}
      ${t.online ? `<div class="hero-assente">${tr("home.not_on_pc", "Not on your PC")}</div>` : ""}
      <p class="trama">${esc(t.trama || "")}</p>
      <div class="azioni">
        ${guarda ? `<button type="button" class="b b-primario b-play" data-guarda='${esc(JSON.stringify(guarda.cosa))}' data-nome="${esc(t.titolo)}">${ICONE.play}${esc(guarda.testo)}</button>` : ""}
        ${t.online ? `<button type="button" class="b b-primario" data-hero-lista ${t.in_lista ? "disabled" : ""}>${t.in_lista ? tr("web.in_lista", "In list") : tr("home.add_to_catch_up", "Add to To Catch Up")}</button>` : ""}
        ${!t.online && t.tipo === "film" ? pulsanteCoda(t.id, t.titolo) : ""}
        <a class="b b-vetro" href="${t.online ? linkTitolo(t.tipo, t.tmdb) : (t.tipo === "film" ? "#/film/" : "#/serie/") + encodeURIComponent(t.id)}">${ICONE.info}${tr("web.dettagli", "Dettagli")}</a>
      </div>`;
    const lista = $("[data-hero-lista]", hero);
    if (lista) lista.onclick = async () => {
      lista.disabled = true;
      const r = await fai("lista_aggiungi", { voci: [t.voce] });
      if (!r.ok) { lista.disabled = false; return; }
      t.in_lista = true;
      lista.textContent = tr("web.in_lista", "In list");
      avviso(tr("web.aggiunto_lista", "{title} added to To Catch Up").replace("{title}", t.titolo));
    };
    const p = $("#hero-poster");
    p.style.backgroundImage = t.poster ? `url('${conChiave(t.poster)}')` : tinta(t.titolo);
    p.style.display = t.poster ? "block" : "none";
    sfondoApp(t.poster || t.sfondo);
  };
  const riparti = () => {
    clearInterval(timerHero);
    hero.classList.remove("in-pausa");
    if (movimentoRidotto || ev.length < 2) return;
    timerHero = setInterval(() => {
      // pagina cambiata: il carosello della Home si ferma (prima cambiava lo sfondo delle altre pagine)
      if (!document.body.contains(hero)) { clearInterval(timerHero); return; }
      if (!hero.classList.contains("in-pausa") && !document.hidden && !hero.contains(document.activeElement)) mostra(i + 1);
    }, 9000);
  };
  mostra(0);
  punti.forEach((b) => b.addEventListener("click", () => { mostra(+b.dataset.vai); riparti(); }));
  $$(".hero-freccia", hero).forEach((b) => b.addEventListener("click", () => { mostra(i + Number(b.dataset.heroPasso)); riparti(); }));
  hero.addEventListener("mouseenter", () => hero.classList.add("in-pausa"));
  hero.addEventListener("mouseleave", () => { if (!hero.contains(document.activeElement)) riparti(); });
  hero.addEventListener("focusin", () => hero.classList.add("in-pausa"));
  hero.addEventListener("focusout", (e) => { if (!hero.contains(e.relatedTarget)) riparti(); });
  hero.addEventListener("keydown", (e) => {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault();
    mostra(i + (e.key === "ArrowRight" ? 1 : -1));
    punti[i]?.focus();
    riparti();
  });
  // Scorrimento col dito: eventi touch, perché il browser annulla i pointer appena il gesto diventa uno scorrimento.
  // Conta solo un gesto soprattutto orizzontale (in verticale la pagina scorre come sempre).
  let toccoY = null;
  hero.addEventListener("touchstart", (e) => {
    if (e.touches.length !== 1) { toccoX = null; return; }
    toccoX = e.touches[0].clientX; toccoY = e.touches[0].clientY;
    hero.classList.add("in-pausa");
  }, { passive: true });
  hero.addEventListener("touchend", (e) => {
    if (toccoX === null) return;
    const t = e.changedTouches[0];
    const dx = t.clientX - toccoX, dy = t.clientY - toccoY;
    toccoX = null;
    if (Math.abs(dx) > 45 && Math.abs(dx) > Math.abs(dy) * 1.3) mostra(i + (dx < 0 ? 1 : -1));
    riparti();
  }, { passive: true });
  hero.addEventListener("touchcancel", () => { toccoX = null; riparti(); }, { passive: true });
  riparti();
}
// ---- righe della Home che dipendono da internet: arrivano dopo, senza spostare quello che stai guardando
let SCOPRI = null, giroScopri = 0;
const FILE_SCOPRI = {
  consigliati: v => fila(tr("home.for_you", "Recommended for you"), v, cardScopri, { icona: ICONE.scopri, filtri: filtriHome("consigliati", v), tutti: "#/consigliati" }),
  online: v => fila(tr("home.trending_online", "Popular online"), v, cardScopri, { icona: ICONE.m_fiamma, descrizione: tr("home.trending_online_desc", "The most followed titles this week that are not on your PC") }),
  libreria: v => fila(tr("home.trending_library", "Popular in your library"), v, t => cardTitolo(t), { icona: ICONE.m_cuore, descrizione: tr("home.trending_library_desc", "This week’s trending titles you already have, then the top rated") }),
};
function htmlScopri() {
  return Object.keys(FILE_SCOPRI).map(k => `<div id="scopri-${k}" class="scopri-home" tabindex="-1">${SCOPRI ? FILE_SCOPRI[k](SCOPRI[k] || []) : ""}</div>`).join("");
}
async function caricaScopriHome(tentativo = 0) {
  const giro = tentativo ? giroScopri : ++giroScopri, revisione = REVISIONE_ROTTA;
  let d;
  try { d = await api("/api/pagina?nome=home_scopri"); } catch (e) { return; }
  if (giro !== giroScopri || revisione !== REVISIONE_ROTTA || rotta().pagina !== "home") return;
  const prima = SCOPRI;
  // While the PC is still preparing the rows an empty one is not an answer: forgetting it made the next return to the Home lose its place.
  if (d.attesa && prima) for (const k of Object.keys(FILE_SCOPRI)) if (!d[k]?.length) d[k] = prima[k];
  SCOPRI = d;
  for (const k of Object.keys(FILE_SCOPRI)) {
    const radice = $("#scopri-" + k);
    if (!radice || radice.contains(document.activeElement)
        || (radice.childElementCount && JSON.stringify(prima?.[k] || []) === JSON.stringify(d[k] || []))) continue;
    const sopra = radice.getBoundingClientRect().bottom <= contenuto.getBoundingClientRect().top;
    const altezza = radice.offsetHeight, y = contenuto.scrollTop;
    $(".fila", radice)?._scollegaFila?.();
    radice.innerHTML = FILE_SCOPRI[k](d[k] || []);
    collegaFile(radice);
    if (sopra) contenuto.scrollTo({ top: y + radice.offsetHeight - altezza, behavior: "instant" });
  }
  riprendiPosizioneSospesa();
  if (d.attesa && tentativo < 20) setTimeout(() => { if (giro === giroScopri && revisione === REVISIONE_ROTTA) caricaScopriHome(tentativo + 1); }, 3000);
}
document.addEventListener("click", ev => {
  const b = ev.target instanceof Element && ev.target.closest("[data-filtro-home]");
  if (!b) return;
  const riga = b.dataset.filtroHome, radice = b.closest("#continua-home, .scopri-home");
  FILTRI_HOME[riga] = b.dataset.valore;
  applicaStatoFila(radice, riga);
  $(".scorri", radice)?.scrollTo({ left: 0, behavior: "instant" });
});

// ---- tre puntini di «Continua a guardare»
let MENU_SCHEDA = null;
function chiudiMenuScheda(fuoco = false) {
  if (!MENU_SCHEDA) return;
  const { el, bottone, scollega } = MENU_SCHEDA;
  MENU_SCHEDA = null;
  scollega(); el.remove();
  bottone.setAttribute("aria-expanded", "false");
  if (fuoco && bottone.isConnected) bottone.focus({ preventScroll: true });
}
function vociMenuScheda(m) {
  const prossimo = m.successivo;
  const nomeProssimo = prossimo && sxey(prossimo.st_visuale ?? prossimo.st, prossimo.ep_visuale ?? prossimo.ep);
  return [
    { icona: ICONE.m_visto, testo: tr("home.mark_watched", "Mark as watched"), fai: () => segnaVistoDaHome(m.dati, m.nome) },
    m.puoi_guardare && { icona: ICONE.m_dacapo, testo: tr("home.restart", "Start from the beginning"), fai: () => apriPlayer(m.dati, m.nome, "inizio") },
    m.puoi_guardare && { icona: ICONE.m_tv, testo: tr("web.watch_on", "Watch on…"), fai: () => guardaSu(m.dati, m.nome) },
    prossimo && { icona: ICONE.m_prossimo, testo: tr("home.next_episode", "Next episode ({episode})").replace("{episode}", nomeProssimo),
      fai: () => apriPlayer({ serie: m.dati.serie, st: prossimo.st, ep: prossimo.ep }, `${m.titolo} ${nomeProssimo}`) },
    m.puoi_guardare && !TELEFONO && { icona: ICONE.m_scudo, testo: tr("home.keep", "Do not delete"), spunta: m.protetto, fai: () => proteggiTitolo(m) },
    m.dallaHome && { icona: ICONE.altro, testo: tr("home.hide_continue", "Remove from Continue watching"), fai: () => nascondiContinua(m.dati) },
    { icona: ICONE.m_info, testo: tr("web.dettagli", "Details"), fai: () => { location.hash = m.link; } },
  ].filter(Boolean);
}
async function nascondiContinua(dati) {
  const chiama = async (corpo) => { try { return await api("/api/continua", corpo); } catch { return { ok: false }; } };
  const rileggi = async () => { REVISIONE_VISTI++; HOME_T = 0; if (rotta().pagina === "home") await aggiornaHomeSilenziosa(); };
  const r = await chiama(dati);
  if (!r.ok || !r.annulla) return avviso(tr("home.hide_failed", "Not saved, try again"), "errore");
  const el = document.createElement("div");
  el.className = "avviso ok avviso-annulla";
  el.innerHTML = `${ICONE.ok}<span>${esc(tr("home.hidden_continue", "Removed from Continue watching"))}</span><button type="button">${esc(tr("home.undo", "Undo"))}</button>`;
  const via = setTimeout(() => el.remove(), 12000);
  $("button", el).onclick = async () => {
    clearTimeout(via); el.remove();
    const x = await chiama({ ...dati, annulla: r.annulla });
    if (!x.ok) avviso(tr("home.hide_failed", "Not saved, try again"), "errore");
    await rileggi();
  };
  $("#avvisi").appendChild(el);
  await rileggi();
}
function apriMenuScheda(bottone) {
  const stesso = MENU_SCHEDA?.bottone === bottone;
  chiudiMenuScheda();
  if (stesso) return;
  const m = JSON.parse(bottone.dataset.menuContinua), voci = vociMenuScheda(m);
  const el = document.createElement("div");
  el.id = "menu-scheda"; el.className = "menu-scheda";
  el.setAttribute("role", "menu"); el.setAttribute("aria-label", m.titolo);
  el.innerHTML = voci.map((v, i) => `<button type="button" tabindex="-1" data-i="${i}" ${v.spunta === undefined ? 'role="menuitem"' : `role="menuitemcheckbox" aria-checked="${v.spunta}"`}>${v.icona}<span>${esc(v.testo)}</span>${v.spunta ? ICONE.spunta : ""}</button>`).join("");
  document.body.appendChild(el);
  const r = bottone.getBoundingClientRect(), q = el.getBoundingClientRect();
  el.style.left = Math.max(8, Math.min(innerWidth - q.width - 8, r.right - q.width)) + "px";
  el.style.top = Math.max(8, r.bottom + 6 + q.height > innerHeight - 8 ? r.top - q.height - 6 : r.bottom + 6) + "px";
  const bottoni = $$("button", el), ascolti = new AbortController(), opz = { signal: ascolti.signal };
  MENU_SCHEDA = { el, bottone, scollega: () => ascolti.abort() };
  bottone.setAttribute("aria-expanded", "true");
  el.addEventListener("click", ev => {
    const b = ev.target.closest("button");
    if (!b) return;
    chiudiMenuScheda(true);
    voci[+b.dataset.i].fai();
  }, opz);
  el.addEventListener("keydown", ev => {
    const i = bottoni.indexOf(document.activeElement);
    const vai = { ArrowDown: i + 1, ArrowUp: i - 1, Home: 0, End: bottoni.length - 1 }[ev.key];
    if (ev.key === "Escape") { ev.preventDefault(); ev.stopPropagation(); chiudiMenuScheda(true); }
    else if (ev.key === "Tab") chiudiMenuScheda(true);
    else if (vai !== undefined) { ev.preventDefault(); bottoni[(vai + bottoni.length) % bottoni.length].focus(); }
  }, opz);
  document.addEventListener("pointerdown", ev => { if (!el.contains(ev.target) && !bottone.contains(ev.target)) chiudiMenuScheda(); }, opz);
  document.addEventListener("scroll", ev => { if (ev.target !== el) chiudiMenuScheda(); }, { ...opz, capture: true });
  window.addEventListener("resize", () => chiudiMenuScheda(), opz);
  window.addEventListener("hashchange", () => chiudiMenuScheda(), opz);
  bottoni[0]?.focus({ preventScroll: true });
}
document.addEventListener("click", ev => {
  const b = ev.target instanceof Element && ev.target.closest("[data-menu-continua]");
  if (b) { ev.preventDefault(); apriMenuScheda(b); }
});
async function rimuoviDallaLibreria(dati, nome) {
  const etichetta = tr("remove.label", "Remove from library");
  const anteprima = await fai("titolo_rimuovi", dati);
  if (!anteprima.ok || !anteprima.file?.length) return;
  async function scegli(voce) {
    const testo = tr("remove.confirm", "Move {file} to quarantine? It will be deleted automatically after {days} days. Your watch history will remain.")
      .replace("{days}", anteprima.giorni).replace("{file}", () => voce.nome + " (" + voce.peso + ")");
    if (!await conferma(testo, tr("remove.move", "Move to quarantine"), nome)) return;
    const esito = await fai("titolo_rimuovi", { ticket: voce.ticket, confermato: true });
    if (esito.ok) {
      HOME_T = 0;
      location.hash = "#/home";
    }
  }
  if (anteprima.file.length === 1) return scegli(anteprima.file[0]);
  apriModale(etichetta, '<p class="nota">' + esc(tr("remove.pick", "Select one copy")) + '</p>' +
    anteprima.file.map((f, i) => '<button class="bp" type="button" data-rimuovi-copia="' + i + '">' +
      esc(f.nome) + ' · ' + esc(f.peso) + '</button>').join(""));
  document.querySelectorAll("[data-rimuovi-copia]").forEach(b => {
    b.onclick = () => { chiudiModale(); scegli(anteprima.file[Number(b.dataset.rimuoviCopia)]); };
  });
}

async function proteggiTitolo(m) {
  const r = await fai("titolo_proteggi", { ...m.dati, valore: !m.protetto });
  if (!r.ok) return false;
  avviso((m.protetto ? tr("home.unkept", "{title}: normal cleanup rules apply again") : tr("home.kept", "{title} will not be deleted by automatic cleanup")).replace("{title}", m.nome));
  aggiornaHomeSilenziosa();
  return true;
}
// Il server riceve «visto» solo dopo qualche secondo: annullando, il punto di ripresa non è mai stato toccato.
const ATTESA_VISTO = 8000;
function ridisegnaAttese() { const radice = $("#continua-home"); if (radice) applicaStatoFila(radice, "continua"); }
function segnaVistoDaHome(dati, nome, ripristina) {
  const chiave = chiaveVisione(dati);
  if (VISTI_IN_ATTESA.has(chiave)) return;
  const el = document.createElement("div");
  el.className = "avviso ok avviso-annulla";
  el.innerHTML = `${ICONE.ok}<span>${esc(tr("home.marked_watched", "{title}: watched").replace("{title}", nome))}</span><button type="button">${esc(tr("home.undo", "Undo"))}</button>`;
  $("button", el).onclick = () => annullaVisto(chiave);
  $("#avvisi").appendChild(el);
  VISTI_IN_ATTESA.set(chiave, { dati, nome, el, ripristina, timer: setTimeout(() => confermaVisto(chiave), ATTESA_VISTO) });
  ridisegnaAttese();
}
function annullaVisto(chiave) {
  const v = VISTI_IN_ATTESA.get(chiave);
  if (!v || v.confermato) return false;
  clearTimeout(v.timer); v.el.remove();
  VISTI_IN_ATTESA.delete(chiave);
  v.ripristina?.();
  ridisegnaAttese();
  return true;
}
async function confermaVisto(chiave) {
  const v = VISTI_IN_ATTESA.get(chiave);
  if (!v || v.confermato) return;
  v.confermato = true;
  clearTimeout(v.timer); v.el.remove();
  let ok = false;
  try {
    const r = await fetch(conChiave("/api/visto"), { method: "POST", keepalive: true, headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...v.dati, visto: true }) });
    ok = r.ok && (await r.json()).ok === true;
  } catch (e) { /* gestito sotto */ }
  if (!ok) {
    VISTI_IN_ATTESA.delete(chiave);
    v.ripristina?.();
    ridisegnaAttese();
    avviso(tr("home.mark_failed", "{title}: not saved, try again").replace("{title}", v.nome), "errore");
    return;
  }
  HOME_T = 0;
  // Il segno resta anche sulla pagina già disegnata finché non arriva quella nuova.
  setTimeout(() => { VISTI_IN_ATTESA.delete(chiave); ridisegnaAttese(); }, 60000);
  ridisegnaAttese();
  await aggiornaHomeSilenziosa();
}
window.addEventListener("pagehide", () => { for (const chiave of [...VISTI_IN_ATTESA.keys()]) confermaVisto(chiave); });
/** Quante carte ci stanno intere in una riga, e quanto larghe per riempirla: nessuna copertina tagliata ai bordi. */
function copertineIntere(largo, base, spazio = 16) {
  const quante = Math.max(1, Math.round((largo + spazio) / (base + spazio)));
  return Math.floor(100 * (largo - spazio * (quante - 1)) / quante) / 100;
}
function collegaFile(radice = document) {
  const movimentoRidotto = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches || false;
  // Filtri e «visto» annullabile valgono anche per le schede appena ridisegnate.
  for (const [riga, id] of [["continua", "#continua-home"], ["consigliati", "#scopri-consigliati"]]) {
    const r = $(id);
    if (r && (radice === document || radice === r)) applicaStatoFila(r, riga);
  }
  $$(".fila", radice).forEach((f) => {
    const s = $(".scorri", f);
    if (!s) return;
    if (!$(".freccia", f)) {   // saghe, universi e altre righe scritte dalle pagine: con il mouse servono le stesse frecce
      const nome = esc($("h2, h3", f)?.textContent || "");
      s.insertAdjacentHTML("beforebegin", `<button type="button" class="freccia sx" aria-label="${tr("web.scorri_sinistra", "Scroll left in")} ${nome}">${ICONE.sx}</button>`);
      s.insertAdjacentHTML("afterend", `<button type="button" class="freccia dx" aria-label="${tr("web.scorri_destra", "Scroll right in")} ${nome}">${ICONE.dx}</button>`);
    }
    const sx = $(".freccia.sx", f), dx = $(".freccia.dx", f);
    s.tabIndex = 0;
    if (!s.hasAttribute("aria-label")) s.setAttribute("aria-label", tr("web.title_scroller", "Title carousel"));
    const ascolti = new AbortController(), opz = { signal: ascolti.signal };   // una riga riusata si ricollega senza doppioni
    const misuraCarte = () => {
      const largo = s.clientWidth - 14;   // i 7 pixel per lato del bordo di chi usa la tastiera
      if (innerWidth <= 640 || largo <= 0) return;
      s.style.setProperty("--carta", copertineIntere(largo, 168) + "px");
      s.style.setProperty("--carta-larga", copertineIntere(largo, 330) + "px");
      s.style.setProperty("--carta-persona", copertineIntere(largo, 132) + "px");
      s.style.setProperty("--carta-continua", copertineIntere(largo, 400) + "px");
    };
    const aggiornaFrecce = () => {
      const attiva = document.activeElement;
      const max = Math.max(0, s.scrollWidth - s.clientWidth);
      const posizione = Math.max(0, Math.min(max, s.scrollLeft));
      if (sx) sx.disabled = posizione <= 2;
      if (dx) dx.disabled = max <= 2 || posizione >= max - 2;
      // Arrivati in fondo la freccia si spegne: la tastiera continua dalla riga.
      if ((attiva === sx || attiva === dx) && attiva?.disabled) s.focus({ preventScroll: true });
    };
    let meta = null, fermata = 0;   // dove sta andando: due clic di fila sono due blocchi, anche se il primo è ancora in movimento
    const scorri = (direzione) => {   // un blocco intero di copertine alla volta
      const max = Math.max(0, s.scrollWidth - s.clientWidth), passo = innerWidth > 640 ? s.clientWidth + 2 : s.clientWidth * .85;
      meta = Math.max(0, Math.min(max, (meta ?? s.scrollLeft) + direzione * passo));
      clearTimeout(fermata);
      fermata = setTimeout(() => { meta = null; }, 700);
      s.scrollTo({ left: meta, behavior: movimentoRidotto ? "auto" : "smooth" });
    };
    sx?.addEventListener("click", () => scorri(-1), opz);
    dx?.addEventListener("click", () => scorri(1), opz);
    let aggiornamentoInCoda = false;
    s.addEventListener("scroll", () => {
      if (aggiornamentoInCoda) return;
      aggiornamentoInCoda = true;
      requestAnimationFrame(() => {
        aggiornamentoInCoda = false;
        aggiornaFrecce();
      });
    }, { passive: true, ...opz });
    s.addEventListener("keydown", (e) => {
      if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) return;
      if (e.altKey || e.ctrlKey || e.metaKey) return;
      e.preventDefault();
      if (e.key === "Home") {
        s.scrollTo({ left: 0, behavior: movimentoRidotto ? "auto" : "smooth" });
      } else if (e.key === "End") {
        s.scrollTo({ left: s.scrollWidth, behavior: movimentoRidotto ? "auto" : "smooth" });
      } else {
        scorri(e.key === "ArrowRight" ? 1 : -1);
      }
    }, opz);
    if ("ResizeObserver" in window) {
      const osservatore = new ResizeObserver(() => { misuraCarte(); aggiornaFrecce(); });
      osservatore.observe(s);
      f._scollegaFila = () => { ascolti.abort(); osservatore.disconnect(); };
    } else {
      window.addEventListener("resize", () => { misuraCarte(); aggiornaFrecce(); }, { passive: true, ...opz });
      f._scollegaFila = () => ascolti.abort();
    }
    misuraCarte();
    aggiornaFrecce();
  });
  $$(".card[data-sfondo]", radice).forEach((c) => {
    if (c._sfondoCollegato) return;
    c._sfondoCollegato = true;
    c.addEventListener("mouseenter", () => { if (c.dataset.sfondo) sfondoApp(c.dataset.sfondo); });
  });
}

// Sotto «Continua»/«Guarda»: barretta col punto in cui ti eri fermato e i minuti che mancano (da «Continua a guardare»).
let richiestaRipresa = 0;
async function puntoDaRiprendere(cerca, cosa = "", fresca = false) {
  const richiesta = ++richiestaRipresa;
  const azioni = $(".scheda-info .azioni");
  if (!azioni) return;
  let h;
  try { h = await (fresca ? api("/api/home") : homeFresca()); } catch (e) { return; }
  if (richiesta !== richiestaRipresa || azioni !== $(".scheda-info .azioni")) return;
  mostraPuntoDaRiprendere(((h && (h.riprese || h.continua)) || []).find(cerca), cosa);
}
function mostraPuntoDaRiprendere(c, cosa = "") {
  const azioni = $(".scheda-info .azioni");
  if (!azioni) return;
  const pct = c ? Math.max(0, Math.min(100, Math.round(c.pct || 0))) : 0;
  if ($("#b-dacapo")) $("#b-dacapo").hidden = !pct;   // solo se c'è un punto da cui ripartire
  const esistente = $(".riprendi-punto");
  if (!c || !pct) { esistente?.remove(); return; }
  const testo = `Sei arrivato qui${cosa ? " in " + cosa : ""} · ${c.resto ? `mancano ${c.resto} min` : `${pct}% visto`}`;
  if (esistente) {
    const barra = $(".barra-vista", esistente);
    barra.setAttribute("aria-valuenow", String(pct));
    $("i", barra).style.width = pct + "%";
    $("span:last-child", esistente).textContent = testo;
  } else azioni.insertAdjacentHTML("afterend", `<div class="riprendi-punto"><span class="barra-vista" role="progressbar" aria-label="Punto in cui ti eri fermato" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}"><i style="width:${pct}%"></i></span>
    <span>${esc(testo)}</span></div>`);
}

// ------------------------------------------------------------------ scheda serie
let SERIE = null, STAGIONE = null, RICHIESTA_SERIE = 0;
let REVISIONE_VISTI = 0, SALVATAGGI_VISTI = 0, REVISIONE_ROTTA = 0;
function pulsanteProssimoSerie(s) {
  const prossimo = s.prossimo_da_vedere;
  return prossimo ? `<button type="button" class="b ${s.manca_prima ? "b-vetro" : "b-primario"} b-play" data-guarda='${esc(JSON.stringify({ serie: s.id, ...coordinateEpisodioSerie(prossimo.st, prossimo) }))}' data-nome="${esc(s.titolo)} ${sxey(prossimo.st, prossimo.ep)}">${ICONE.play}${s.manca_prima ? tr("web.watch_anyway", "Watch {episode} anyway").replace("{episode}", sxey(prossimo.st, prossimo.ep)) : (prossimo.a_meta ? tr("web.resume", "Resume") : s.visti ? tr("web.continua", "Continue") : tr("web.inizia", "Start"))}${s.manca_prima ? "" : " · " + sxey(prossimo.st, prossimo.ep)}</button>` : "";
}
function coordinateEpisodioSerie(st, episodio) {
  return { st: episodio.st_canonica ?? st, ep: episodio.ep_canonico ?? episodio.n ?? episodio.ep };
}
function mostraRipresaSerie(s) {
  const p = s.prossimo_da_vedere;
  const episodio = p?.a_meta && s.stagioni.find(st => st.n === p.st)?.episodi.find(e => e.n === p.ep);
  mostraPuntoDaRiprendere(episodio, p ? sxey(p.st, p.ep) : "");
}
function stagioniNumerose(s) { return s.stagioni.length > 4; }
function nomeStagione(n) { return n === 0 ? tr("web.specials", "Specials") : `${tr("web.season", "Season")} ${n}`; }
// Un solo selettore, uguale per le serie sul PC e per quelle online: ogni stagione è riepilogo e pulsante insieme.
// Voce: {n, visti, totale, anno, dati (testo), futura}.
function sceltaStagioni(voci, n) {
  const tante = stagioniNumerose({ stagioni: voci });
  const tessere = voci.map((st) => {
    const p = st.totale ? Math.round(100 * st.visti / st.totale) : 0;
    return `<div class="ps-riga" data-riepilogo-st="${st.n}"><button type="button" data-st="${st.n}" aria-pressed="${st.n === n}"><b>${nomeStagione(st.n)}${st.anno ? ` · ${esc(st.anno)}` : ""}</b><span class="ps-dati">${esc(st.dati)}</span></button>${st.futura ? "" : `<span class="barra-vista" role="progressbar" aria-label="${st.n === 0 ? tr("web.specials_progress", "Specials progress") : `${tr("web.season_progress", "Season progress")} ${st.n}`}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.min(100, p)}"><i style="width:${Math.min(100, p)}%"></i></span>`}</div>`;
  }).join("");
  return `<div class="stagioni-elenco${tante ? " striscia" : ""}" id="stagioni-elenco">${tessere}</div>${tante ? `<button type="button" class="b b-vetro b-piccolo altre-stagioni" aria-expanded="false" aria-controls="stagioni-elenco">${esc(tr("web.all_seasons", "All seasons ({count})").replace("{count}", voci.length))}</button>` : ""}`;
}
function apriStagioni(box, aperto) {
  const lista = box.querySelector(".stagioni-elenco"), b = box.querySelector(".altre-stagioni");
  if (!lista || !b) return;
  lista.classList.toggle("aperto", aperto);
  b.setAttribute("aria-expanded", String(aperto));
  b.textContent = aperto ? tr("web.fewer_seasons", "Show fewer seasons")
    : tr("web.all_seasons", "All seasons ({count})").replace("{count}", lista.children.length);
}
function mostraStagioneScelta(box) {
  // Solo la lista delle stagioni: la pagina non si muove.
  const lista = box.querySelector(".stagioni-elenco.striscia"), scelta = lista?.querySelector('[aria-pressed="true"]');
  if (!scelta) return;
  const l = lista.getBoundingClientRect(), t = scelta.parentElement.getBoundingClientRect();
  if (t.left < l.left || t.right > l.right) lista.scrollLeft += t.left - l.left - (l.width - t.width) / 2;
  if (t.top < l.top || t.bottom > l.bottom) lista.scrollTop += t.top - l.top - (l.height - t.height) / 2;
}
function aggiornaSceltaStagioni(box, voci, n) {
  const html = sceltaStagioni(voci, n);
  if (box._htmlStagioni === html) return;
  const lista = box.querySelector(".stagioni-elenco"), aperto = !!lista?.classList.contains("aperto");
  const x = lista?.scrollLeft || 0, y = lista?.scrollTop || 0;
  const attivo = lista && box.contains(document.activeElement) ? document.activeElement : null;
  const stFuoco = attivo?.closest("[data-st]")?.dataset.st, fuocoAltre = !!attivo?.closest(".altre-stagioni");
  box.innerHTML = html;
  box._htmlStagioni = html;
  if (aperto) apriStagioni(box, true);
  const nuova = box.querySelector(".stagioni-elenco");
  if (!nuova) return;
  nuova.scrollLeft = x; nuova.scrollTop = y;
  mostraStagioneScelta(box);
  if (stFuoco != null) box.querySelector(`[data-st="${stFuoco}"]`)?.focus({ preventScroll: true });
  else if (fuocoAltre) box.querySelector(".altre-stagioni")?.focus({ preventScroll: true });
}
function collegaSceltaStagioni(box, scegli) {
  box.onclick = (ev) => {
    const st = ev.target.closest("[data-st]");
    if (st) return scegli(Number(st.dataset.st));
    if (ev.target.closest(".altre-stagioni")) {
      apriStagioni(box, !box.querySelector(".stagioni-elenco").classList.contains("aperto"));
      mostraStagioneScelta(box);
    }
  };
}
function titoloStagione(st) {
  const quanti = st.episodi.length;
  return `<h2 class="titolo-stagione">${nomeStagione(st.n)}<span>${quanti} ${quanti === 1 ? tr("web.episode_one", "episode") : tr("web.episodes", "episodes")}</span></h2>`;
}
function vociStagioniSerie(s) {
  return s.stagioni.map((st) => {
    const tot = st.episodi.filter((e) => !e.arrivo).length, arrivo = st.episodi.length - tot;
    return { n: st.n, visti: st.visti, totale: tot, anno: st.episodi.find((e) => e.data_iso)?.data_iso?.slice(0, 4),
      dati: `${st.visti >= tot && tot ? tr("web.season_watched", "Watched ✓") : tr("web.season_progress_count", "{watched} of {total} watched").replace("{watched}", st.visti).replace("{total}", tot)} · ${st.hai} ${tr("web.on_pc", "on PC")}${arrivo ? ` · ${arrivo} ${tr("web.upcoming", "upcoming")}` : ""}` };
  });
}
function aggiornaRiepilogoStagioni(riepilogo, s, n) {
  aggiornaSceltaStagioni(riepilogo, vociStagioniSerie(s), n);
  const uscita = $("#prossima-uscita");
  if (!uscita) return;
  uscita.hidden = !s.prossimo;
  uscita.textContent = s.prossimo ? `${tr("web.prossimo", "Next")}: ${sxey(s.prossimo.st, s.prossimo.ep)} ${tr("web.esce_il", "airs")} ${s.prossimo.quando}` : "";
}
function aggiornaComandiSerie(s, precedente, n) {
  const box = $(".scheda-info .azioni"), riepilogo = $("#stagioni .per-stagione");
  if (!box || !riepilogo) return false;
  const nuovo = pulsanteProssimoSerie(s);
  if (!precedente || nuovo !== pulsanteProssimoSerie(precedente)) {
    const pulsante = box.querySelector(".b-play");
    const avevaFocus = pulsante && pulsante === document.activeElement;
    pulsante?.remove();
    richiestaRipresa++;
    $(".riprendi-punto")?.remove();
    if (nuovo) box.insertAdjacentHTML("afterbegin", nuovo);
    if (avevaFocus) box.querySelector(".b-play")?.focus({ preventScroll: true });
  }
  aggiornaRiepilogoStagioni(riepilogo, s, n);
  return true;
}
function mancaPrima(stagioni, prossimo) {
  const tutti = stagioni.filter((x) => x.n > 0).flatMap((x) => x.episodi.map((e) => ({ st: x.n, ep: e.n, e })));
  const fino = prossimo ? tutti.findIndex((x) => x.st === prossimo.st && x.ep === prossimo.ep) : tutti.length;
  const ultimo = tutti.slice(0, Math.max(0, fino)).map((x) => !!x.e.visto).lastIndexOf(true);
  const buco = ultimo < 0 ? [] : tutti.slice(ultimo + 1, fino).filter((x) => !x.e.hai && !x.e.visto && !x.e.arrivo);
  return buco.length ? { st: buco[0].st, ep: buco[0].ep, quanti: buco.length } : null;
}
function mostraLacuneSerie(s) {
  const manca = $("#manca-prima");
  const m = s.manca_prima, p = s.prossimo_da_vedere;
  if (manca) {   // il vero prossimo non è sul PC: lo si dice, invece di saltare avanti nella storia
    manca.hidden = !m;
    manca.textContent = !m ? "" : tr("web.next_missing", "Next is {episode}, but it is not on the PC.").replace("{episode}", sxey(m.st, m.ep))
      + (p && m.quanti > 1 ? " " + tr("web.next_missing_more", "{count} are missing before {episode}.").replace("{count}", m.quanti).replace("{episode}", sxey(p.st, p.ep)) : "");
  }
  const nota = $("#lacune-episodi");
  if (!nota) return;
  const righe = s.lacune_episodi || [];
  nota.hidden = !righe.length;
  nota.textContent = righe.length ? tr("web.lacune_episodi", "Missing episodes") + ": " +
    righe.map(r => "S" + String(r.stagione).padStart(2, "0") + " E" + String(r.dal).padStart(2, "0") +
      (r.al !== r.dal ? "–E" + String(r.al).padStart(2, "0") : "") + " (" + r.numero + ")").join("; ") : "";
}

// Pollice su e giù: serve ai consigli. Senza la scheda di TMDB non c'è niente a cui collegarlo.
function pollici(t) {
  if (!t.tmdb) return "";
  const b = (voto, nome) => `<button type="button" class="b b-vetro b-pollice" data-pollice="${voto}" aria-pressed="${t.giudizio === voto}" aria-label="${nome}" title="${nome}">${ICONE.pollice}</button>`;
  return `<span class="pollici" role="group" aria-label="${tr("thumb.group", "Your opinion, for the recommendations")}">${b(1, tr("thumb.up", "I like it"))}${b(-1, tr("thumb.down", "Not for me"))}</span>`;
}
function collegaPollici(chi, t) {
  $$("[data-pollice]").forEach((b) => b.onclick = async () => {
    const voto = t.giudizio === +b.dataset.pollice ? 0 : +b.dataset.pollice;
    const r = await api("/api/fai", { azione: "giudica", ...chi, voto }).catch(() => ({}));
    if (!r.ok) return avviso(r.errore || tr("web.save_failed", "Could not save"), "errore");
    t.giudizio = voto;
    $$("[data-pollice]").forEach((x) => x.setAttribute("aria-pressed", String(+x.dataset.pollice === voto)));
    if (voto) avviso(voto > 0 ? tr("thumb.up_done", "The recommendations will take it into account") : tr("thumb.down_done", "You will see fewer titles like this"));
  });
}
async function storiaFinQui(id) {
  let r;
  try { r = await api("/api/pagina?nome=storia&serie=" + encodeURIComponent(id)); } catch (e) { return avviso(tr("web.pc_non_risponde", "The PC does not answer"), "errore"); }
  if (!r.fino || !r.stagioni.length) return avviso(tr("story.none", "No plot is available for the episodes you have watched."));
  const ultima = r.stagioni[r.stagioni.length - 1].n;
  apriModale(tr("story.title", "The story so far"), `<div class="storia"><p class="spiega">${esc(tr("story.until", "{title}, up to {episode}. Nothing about what comes next.").replace("{title}", r.titolo).replace("{episode}", sxey(r.fino.st, r.fino.ep)))}</p>
    ${r.stagioni.map((st) => `<details${st.n === ultima ? " open" : ""}><summary>${esc(nomeStagione(st.n))}</summary>${st.episodi.map((e) => `<p><b>${e.n}. ${esc(e.titolo)}</b> ${esc(e.trama)}</p>`).join("")}</details>`).join("")}</div>`);
}
async function paginaSerie(id, { silenziosa = false, valida = () => true } = {}) {
  // Un refresh in background non deve sostituire la richiesta di apertura della scheda.
  if (silenziosa && (!SERIE || !$("#stagioni") || !$("#episodi"))) return;
  const richiesta = ++RICHIESTA_SERIE;
  const corrente = () => valida() && richiesta === RICHIESTA_SERIE && rotta().pagina === "serie" && rotta().arg === id;
  if (!silenziosa) contenuto.innerHTML = `<div class="attesa"><div><div class="rotella"></div>${tr("web.apro_scheda", "Opening title…")}</div></div>`;
  let s;
  try { s = await api("/api/serie?id=" + encodeURIComponent(id)); }
  catch (e) { if (corrente() && !silenziosa) errorePagina(e); return; }
  if (!corrente()) return;
  if (s.errore) { if (!silenziosa) errorePagina(new Error(s.errore)); return; }
  if (s.visualizzazione_stagioni) s = { ...s, ...s.visualizzazione_stagioni };
  const y = contenuto.scrollTop;
  const precedente = SERIE;
  SERIE = s;
  if (s.tipo === "anime") segnaMenu("anime");
  const prossimo = s.prossimo_da_vedere;
  STAGIONE = STAGIONE && s.stagioni.some((x) => x.n === STAGIONE.n && STAGIONE.id === s.id) ? STAGIONE
    : { id: s.id, n: prossimo ? prossimo.st : (s.stagioni[0] || {}).n };
  if (silenziosa && precedente?.id === s.id && !!precedente.ex === !!s.ex && $("#stagioni") && $("#episodi")
      && aggiornaComandiSerie(s, precedente, STAGIONE.n)) {
    if (JSON.stringify(precedente.stagioni) !== JSON.stringify(s.stagioni)
        || JSON.stringify(precedente.prossimo_da_vedere) !== JSON.stringify(prossimo)) {
      const attivo = document.activeElement;
      const stagione = attivo?.closest("#stagioni [data-st]");
      const episodio = attivo?.closest("#episodi [data-n]");
      const attributo = episodio && ["data-apri-pc", "data-guarda", "data-visto"].find(a => attivo.hasAttribute(a));
      const idComando = attivo?.closest("#stagioni") && attivo.id;
      disegnaStagioni(true);
      let focus = null;
      if (stagione) focus = $(`#stagioni [data-st="${stagione.dataset.st}"]`);
      else if (episodio) {
        const scheda = $(`#episodi [data-n="${episodio.dataset.n}"]`);
        focus = (attributo && scheda?.querySelector(`[${attributo}]`)) || scheda;
      } else if (idComando) focus = document.getElementById(idComando);
      if (focus && !focus.hidden) focus.focus({ preventScroll: true });
    }
    mostraRipresaSerie(s);
    mostraLacuneSerie(s);
    contenuto.scrollTo({ top: y, behavior: "instant" });
    return true;
  }
  sfondoApp(s.poster || s.sfondo);
  contenuto.innerHTML = `<div class="pagina">
    <div class="scheda-sfondo">
      ${sfondoScheda(s)}
      <div class="scheda-testa">
        <div class="scheda-poster">${immagine(s.poster, s.titolo)}</div>
        <div class="scheda-info">
          <a href="${esc(ritornoDettaglio)}" class="b b-vetro b-piccolo scheda-indietro">${ICONE.indietro}${tr("web.indietro", "Back")}</a>
          <div class="tipo">${s.tipo === "anime" ? tr("menu.anime", "Anime") : tr("menu.serie_tv", "TV Shows")}${nomeProduzione(s.produzione) ? " · " + esc(nomeProduzione(s.produzione)) : ""}${s.ex ? " · " + tr("web.non_piu_pc", "Non più sul PC") : ""}</div>
          <h1>${esc(s.titolo)}</h1>
          ${metaTitolo(s)}
          <p class="trama">${esc(s.trama || "")}</p>
          <div class="azioni">
            ${pulsanteProssimoSerie(s)}
            ${!TELEFONO && !s.ex ? `<button type="button" class="b b-vetro" id="b-identificazione">${esc(tr("identificazione.titolo", "Correggi identificazione"))}</button>` : ""}
            ${s.ex && s.tmdb ? `<a class="b b-vetro" href="${linkTitolo(s.tipo, s.tmdb)}">${ICONE.info}${tr("web.tmdb_sheet", "TMDB page")}</a>` : ""}
            ${s.storia ? `<button type="button" class="b b-vetro" id="b-storia">${ICONE.storia}${tr("story.title", "The story so far")}</button>` : ""}
            <button type="button" class="b b-vetro" id="b-trailer" hidden>${ICONE.trailer}${tr("web.trailer", "Trailer")}</button>
            ${pollici(s)}
          </div>
          ${s.riconciliazione_incerta ? `<p class="nota">${esc(tr("identificazione.conflitto_serie", "Verifica l’identificazione: le schede hanno anni di uscita diversi."))}</p>` : ""}
          <p class="nota" id="manca-prima" role="status" hidden></p>
          <p class="nota" id="lacune-episodi" role="status" hidden></p>
          <p class="nota prossima-uscita" id="prossima-uscita" hidden></p>
          <div class="dove" id="dove"></div>
        </div>
      </div>
    </div>
    <section class="sezione">
      <div class="stagioni" id="stagioni" role="group" aria-label="${tr("web.selezione_stagione", "Season selection")}"><div class="per-stagione"></div><div class="comandi-stagione"></div></div>
      <div class="episodi" id="episodi" aria-live="polite"></div>
    </section>
    <div id="collegati"></div>
    <div id="cast"></div>
  </div>`;
  aggiornaSfondoScheda();
  const correggi = $("#b-identificazione");
  if (correggi) correggi.onclick = () => correggiIdentificazione("serie", s.id);
  collegaPollici({ serie: s.id }, s);
  const storia = $("#b-storia");
  if (storia) storia.onclick = () => storiaFinQui(s.id);
  disegnaStagioni();
  mostraRipresaSerie(s);
  mostraLacuneSerie(s);
  extra("tv", s.tmdb);
  mostraCollegati("tv", s.tmdb);
  mostraCast("tv", s.tmdb);
  if (silenziosa) contenuto.scrollTo({ top: y, behavior: "instant" });
  return true;
}
function disegnaStagioni(silenziosa = false) {
  const s = SERIE;
  const comandoAttivo = document.activeElement?.closest("#stagioni button[id]")?.id;
  const box = $("#stagioni .per-stagione");
  aggiornaRiepilogoStagioni(box, s, STAGIONE.n);
  collegaSceltaStagioni(box, (n) => { STAGIONE = { id: s.id, n }; disegnaStagioni(); });
  const stCorr = s.stagioni.find((x) => x.n === STAGIONE.n);
  const usciti = stCorr ? stCorr.episodi.filter((e) => !e.arrivo) : [];
  const tuttaVista = usciti.length > 0 && usciti.every((e) => e.visto);
  $("#stagioni .comandi-stagione").innerHTML = `${stCorr ? titoloStagione(stCorr) : ""}
       <button type="button" class="b b-vetro b-piccolo" id="b-lista" hidden></button>
       <button type="button" class="b b-vetro b-piccolo" id="b-stagione-vista" aria-pressed="${tuttaVista}">${ICONE.spunta}${tuttaVista ? tr("web.mark_season_unwatched", "Mark season as unwatched") : tr("web.mark_season_watched", "Mark season as watched")}</button>`;
  const bv = $("#b-stagione-vista");
  bv.hidden = s.ex || !stCorr;
  bv.addEventListener("click", () => {
    const st = s.stagioni.find((x) => x.n === STAGIONE.n);
    if (!st || s.ex) return;
    const episodi = st.episodi.filter((e) => !e.arrivo);
    const tutti = episodi.map((e) => e.n);
    const giaTutti = episodi.length > 0 && episodi.every((e) => e.visto);
    segnaVisto(STAGIONE.n, tutti, !giaTutti);
  });
  const mancanti = stCorr ? stCorr.episodi.filter((e) => !e.hai && !e.visto && !e.arrivo) : [];
  const bl = $("#b-lista");
  if (!s.ex && mancanti.length) {
    bl.hidden = false;
    const gia = new Set(s.in_lista || []), posto = (e) => (stCorr.st_canonica ?? stCorr.n) + "|" + coordinateEpisodioSerie(stCorr.n, e).ep;
    const tutti = mancanti.every((e) => gia.has(posto(e)));
    bl.disabled = tutti;
    bl.textContent = tutti ? tr("web.in_lista", "In list") : tr("web.missing_count_in_list", "+ {count} missing in “To catch up”").replace("{count}", mancanti.length);
    bl.onclick = async () => {
      const r = await api("/api/fai", { azione: "lista_aggiungi", serie: s.id, st: stCorr.st_canonica ?? stCorr.n,
        episodi: mancanti.map((e) => ({ n: coordinateEpisodioSerie(stCorr.n, e).ep, titolo: e.titolo, data_iso: e.data_iso })) });
      bl.disabled = true;
      bl.textContent = tr("web.in_lista", "In list");
      if (SERIE === s) s.in_lista = [...gia, ...mancanti.map(posto)];
      avviso(r.n ? tr("web.episodi_aggiunti_lista", "{n} episodes added to “To catch up”").replace("{n}", r.n) : tr("web.gia_lista", "They were already in the list"));
    };
  }
  disegnaEpisodi(silenziosa);
  if (comandoAttivo) {
    const comando = document.getElementById(comandoAttivo);
    if (comando && !comando.hidden) comando.focus({ preventScroll: true });
  }
}
function disegnaEpisodi(silenziosa = false) {
  const s = SERIE;
  const st = s.stagioni.find((x) => x.n === STAGIONE.n);
  if (!st) { $("#episodi").innerHTML = ""; return; }
  const pr = s.prossimo_da_vedere;
  $("#episodi").setAttribute("aria-label", `${tr("web.stagione", "Season")} ${st.n} · ${tr("web.episodi", "episodes")}`);
  const html = st.episodi.length ? st.episodi.map((e) => {
    const prossimo = pr && pr.st === st.n && pr.ep === e.n;
    const cls = ["ep", e.visto ? "visto" : "", !e.hai ? "manca" : "", prossimo ? "prossimo" : ""].join(" ");
    const stato = e.arrivo ? `<span class="stato-ep arrivo">${tr("web.in_arrivo", "Upcoming")}</span>` : (!e.hai ? `<span class="stato-ep">${s.ex && e.visto ? tr("web.visto", "Watched") : tr("web.non_sul_pc", "Not on your PC")}</span>`
      : (prossimo ? `<span class="stato-ep" style="background:linear-gradient(135deg,var(--accento),var(--accento-2));color:var(--su-accento)">${pr.a_meta ? tr("web.resume_episode", "Resume") : tr("web.prossimo", "Next")}</span>` : ""));
    const pct = tr("web.progress_percent", "Watched {percent}%").replace("{percent}", e.pct);
    const resto = e.resto ? ", " + tr("web.remaining_minutes", "{count} minutes left").replace("{count}", e.resto) : "";
    const avanz = e.pct > 0 ? `<span class="ep-avanz" role="progressbar" aria-label="${esc(pct + resto)}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${e.pct}"><i style="width:${e.pct}%"></i></span>` : "";
    return `<article class="${cls}" data-n="${e.n}" tabindex="0" role="group" aria-label="${tr("web.episode_open_details", "Episode {number}: {title}. Press Enter to open details.").replace("{number}", e.n).replace("{title}", esc(e.titolo || ""))}">
      <div class="foto">${e.immagine ? `<img src="${esc(conChiave(e.immagine))}" alt="" loading="lazy">` : `<div class="segnaposto" style="background:${tinta(s.titolo + e.n)}"></div>`}<span class="num">${e.n}</span>${avanz}</div>
      ${stato}
      <div class="strumenti">
        ${e.hai ? `<button type="button" class="tondo" aria-label="${tr("web.open_episode_pc_aria", "Open episode {number} on PC").replace("{number}", e.n)}" title="${tr("web.apri_sul_pc", "Open on PC")}" data-apri-pc='${esc(JSON.stringify({ serie: s.id, ...coordinateEpisodioSerie(st.n, e) }))}'>${ICONE.pc}</button>
        <button type="button" class="tondo" aria-label="${tr("web.watch_episode_aria", "Watch episode {number}").replace("{number}", e.n)}" title="${tr("web.guarda", "Watch")}" data-guarda='${esc(JSON.stringify({ serie: s.id, ...coordinateEpisodioSerie(st.n, e) }))}' data-nome="${esc(s.titolo)} ${sxey(st.n, e.n)}">${ICONE.play}</button>` : ""}
        ${!e.arrivo && !s.ex ? `<button type="button" class="tondo ${e.visto ? "si" : ""}" aria-pressed="${e.visto}" aria-label="${e.visto ? tr("web.segna_non_visto", "Mark as unwatched") : tr("web.segna_visto", "Mark as watched")}" data-visto="${e.n}">${ICONE.spunta}</button>` : ""}
      </div>
      <div class="corpo">
        <div class="t">${esc(e.titolo || tr("web.episode_number", "Episode {number}").replace("{number}", e.n))}</div>
        <div class="d">${esc([e.data, e.durata ? e.durata + " min" : ""].filter(Boolean).join(" · "))}</div>
        ${e.trama ? `<div class="tr">${esc(e.trama)}</div>` : ""}
      </div>
    </article>`;
  }).join("") : `<div class="vuoto" role="status"><h2>${tr("web.nessun_episodio", "No episodes available")}</h2>${tr("web.nessun_episodio_stagione", "There are no episodes recorded for this season.")}</div>`;
  const elenco = $("#episodi");
  const stessaSerie = elenco.dataset.serie === String(s.id);
  const stessaStagione = stessaSerie && elenco.dataset.stagione === String(st.n);
  const schedePresenti = stessaStagione ? $$(".ep[data-n]", elenco) : [];
  elenco.classList.toggle("senza-animazione", silenziosa || stessaSerie);
  if (schedePresenti.length && st.episodi.length) {
    // Anche la marcatura manuale riusa le schede e le immagini già visualizzate.
    const attivo = document.activeElement;
    const schedaAttiva = attivo?.closest(".ep[data-n]");
    const numeroAttivo = schedaAttiva && elenco.contains(schedaAttiva) ? schedaAttiva.dataset.n : null;
    const comandoAttivo = numeroAttivo && ["data-apri-pc", "data-guarda", "data-visto"].find(a => attivo.hasAttribute(a));
    const modello = document.createElement("template");
    modello.innerHTML = html;
    const esistenti = new Map(schedePresenti.map(el => [el.dataset.n, el]));
    [...modello.content.children].forEach((nuovo, i) => {
      const vecchio = esistenti.get(nuovo.dataset.n);
      const ep = vecchio?.isEqualNode(nuovo) ? vecchio : nuovo;
      if (vecchio && ep !== vecchio) {
        const immaginePrima = $(".foto img", vecchio), immagineDopo = $(".foto img", ep);
        if (immaginePrima && immagineDopo && immaginePrima.isEqualNode(immagineDopo)) immagineDopo.replaceWith(immaginePrima);
        vecchio.replaceWith(ep);
      }
      if (elenco.children[i] !== ep) elenco.insertBefore(ep, elenco.children[i] || null);
      esistenti.delete(nuovo.dataset.n);
    });
    esistenti.forEach(el => el.remove());
    $(".vuoto", elenco)?.remove();
    if (numeroAttivo && document.activeElement !== attivo) {
      const scheda = $$(".ep[data-n]", elenco).find(el => el.dataset.n === numeroAttivo);
      ((comandoAttivo && scheda?.querySelector(`[${comandoAttivo}]`)) || scheda)?.focus({ preventScroll: true });
    }
  } else elenco.innerHTML = html;
  elenco.dataset.serie = String(s.id);
  elenco.dataset.stagione = String(st.n);
  $$("#episodi .ep").forEach((el) => el.onclick = (ev) => {
    if (ev.target.closest("button")) return;
    schedaEpisodio(st, st.episodi.find((x) => x.n === +el.dataset.n));
  });
  $$("#episodi .ep").forEach((el) => el.onkeydown = (ev) => {
    if ((ev.key === "Enter" || ev.key === " ") && ev.target === el) { ev.preventDefault(); schedaEpisodio(st, st.episodi.find((x) => x.n === +el.dataset.n)); }
  });
  $$("#episodi [data-visto]").forEach((b) => b.onclick = (ev) => {
    ev.stopPropagation();
    const n = +b.dataset.visto;
    const e = st.episodi.find((x) => x.n === n);
    segnaVisto(st.n, [n], !e.visto);
  });
}
function schedaEpisodio(st, e, s = SERIE) {
  if (!e) return;
  const dati = { serie: s.id, ...coordinateEpisodioSerie(st.n, e) };
  const stato = e.arrivo ? tr("web.in_arrivo", "Upcoming") : (e.visto && (s.ex || e.hai) ? tr("web.visto", "Watched") : (!e.hai ? tr("web.non_sul_pc", "Not on your PC") : tr("web.da_vedere", "To watch")));
  apriModale(`${sxey(st.n, e.n)}${e.titolo ? " · " + e.titolo : ""}`, `
    <div class="ep-scheda">${e.immagine ? `<img src="${esc(conChiave(e.immagine))}" alt="">` : `<div class="segnaposto" style="background:${tinta(s.titolo + e.n)}">${esc(s.titolo)}</div>`}</div>
    <div class="meta" style="margin:14px 0 6px"><span>${esc(s.titolo)}</span><span>${st.n === 0 ? tr("web.specials", "Specials") : `${tr("web.season", "Season")} ${st.n}`}, ${tr("web.episode_number", "Episode {number}").replace("{number}", e.n)}</span>
      ${e.data ? `<span>${esc(e.data)}</span>` : ""}${e.durata ? `<span>${e.durata} min</span>` : ""}<span class="chip">${stato}</span></div>
    <p class="nota" style="font-size:14.5px;line-height:1.6;color:#d9d4df;margin:12px 0 4px">${esc(e.trama || tr("web.nessuna_trama", "No plot available."))}</p>
    <div class="piede">
      ${e.hai ? `<button type="button" class="bp" data-apri-pc='${esc(JSON.stringify(dati))}'>${ICONE.pc}${tr("web.apri_sul_pc", "Open on PC")}</button>` : ""}
      ${e.hai && !TELEFONO ? `<button type="button" class="bp" id="ep-rimuovi">${tr("remove.label", "Remove from library")}</button>` : ""}
      ${!e.arrivo && !s.ex ? `<button type="button" class="bp" id="ep-visto">${ICONE.spunta}${e.visto ? tr("web.segna_non_visto", "Mark as unwatched") : tr("web.segna_visto", "Mark as watched")}</button>` : ""}
      ${!e.arrivo && !s.ex && !s.riconciliazione_incerta ? `<button type="button" class="bp" id="ep-qui" title="${esc(tr("web.arrived_here_desc", "The episodes before become watched, this one and the next ones do not"))}">${tr("web.arrived_here", "I am here")}</button>` : ""}
      ${e.hai ? `<button type="button" class="bp primario" id="ep-guarda">${ICONE.play}${tr("web.guarda", "Watch")}</button><button type="button" class="bp" id="ep-guarda-su">${tr("web.guarda_su", "Play on…")}</button>` : ""}
    </div>`, true);
  const rimuovi = $("#ep-rimuovi");
  if (rimuovi) rimuovi.onclick = () => { chiudiModale(); rimuoviDallaLibreria(dati, s.titolo + " " + sxey(st.n, e.n)); };
  const bv = $("#ep-visto");
  if (bv) bv.onclick = () => { chiudiModale(); segnaVisto(st.n, [e.n], !e.visto); };
  const bq = $("#ep-qui");
  if (bq) bq.onclick = () => { chiudiModale(); arrivatoQui(dati, s, sxey(st.n, e.n)); };
  const bg = $("#ep-guarda");
  if (bg) bg.onclick = () => { chiudiModale(); apriPlayer(dati, s.titolo + " " + sxey(st.n, e.n)); };
  const bt = $("#ep-guarda-su");
  if (bt) bt.onclick = () => { chiudiModale(); guardaSu(dati, s.titolo + " " + sxey(st.n, e.n)); };
}
// Tutto in un tocco: prima visti, da qui in poi no, e niente punti a metà più avanti.
async function arrivatoQui(dati, serie, sigla) {
  const rileggi = async () => { HOME = null; if (rotta().pagina === "serie" && rotta().arg === String(serie.id)) await paginaSerie(serie.id, { silenziosa: true }); };
  const chiama = async (corpo) => { try { return await api("/api/arrivato", corpo); } catch (e) { return { ok: false }; } };
  REVISIONE_VISTI++;
  const r = await chiama({ serie: dati.serie, st: dati.st, ep: dati.ep });
  if (!r.ok) return avviso(r.errore || tr("web.episode_save_failed", "Could not save episode status: previous values were restored"), "errore");
  const el = document.createElement("div");
  el.className = "avviso ok avviso-annulla";
  el.innerHTML = `${ICONE.ok}<span>${esc(tr("web.arrived_here_done", "You are at {episode}").replace("{episode}", sigla))}</span><button type="button">${esc(tr("home.undo", "Undo"))}</button>`;
  const via = setTimeout(() => el.remove(), 12000);
  $("button", el).onclick = async () => {
    clearTimeout(via); el.remove();
    const x = await chiama({ serie: dati.serie, annulla: r.annulla });
    if (!x.ok) avviso(x.errore || tr("web.episode_save_failed", "Could not save episode status: previous values were restored"), "errore");
    await rileggi();
  };
  $("#avvisi").appendChild(el);
  await rileggi();
}
async function segnaVisto(stN, eps, visto) {
  const serie = SERIE;
  const st = serie.stagioni.find((x) => x.n === stN);
  if (!st) return;
  const targets = st.episodi.filter((e) => eps.includes(e.n)).map((e) => coordinateEpisodioSerie(stN, e));
  if (targets.length !== eps.length || !targets.length || targets.some((p) => p.st !== targets[0].st)) return;
  REVISIONE_VISTI++;
  const precedenti = new Map(st.episodi.filter((e) => eps.includes(e.n)).map((e) => [e.n, e.visto]));
  for (const e of st.episodi) if (eps.includes(e.n)) e.visto = visto;
  const aggiornaRiepilogo = () => {
    st.visti = st.episodi.filter((e) => e.visto).length;
    serie.visti = serie.stagioni.reduce((a, x) => a + x.episodi.filter((e) => e.visto).length, 0);
    serie.prossimo_da_vedere = null;
    for (const x of serie.stagioni) {
      const e = x.episodi.find((y) => y.hai && !y.visto);
      if (e) {
        serie.prossimo_da_vedere = { st: x.n, ep: e.n };
        if (e.st_canonica != null) Object.assign(serie.prossimo_da_vedere,
          { st_canonica: e.st_canonica, ep_canonico: e.ep_canonico });
        break;
      }
    }
    serie.manca_prima = serie.ex || serie.riconciliazione_incerta ? null : mancaPrima(serie.stagioni, serie.prossimo_da_vedere);
  };
  // Restore the position after each synchronous redraw, not the position from before the network request.
  const ridisegna = () => {
    const top = contenuto.scrollTop;
    aggiornaComandiSerie(serie, undefined, STAGIONE.n);
    mostraLacuneSerie(serie);
    disegnaStagioni(true);
    contenuto.scrollTo({ top, behavior: "instant" });
  };
  aggiornaRiepilogo();
  ridisegna();
  SALVATAGGI_VISTI++;
  try {
    const esito = await api("/api/visto", { serie: serie.id, st: targets[0].st, episodi: targets.map(p => p.ep), visto });
    if (!esito.ok) throw new Error("Salvataggio non riuscito");
    avviso(eps.length > 1 ? (visto ? tr("web.season_marked_watched", "Season {number} marked as watched").replace("{number}", stN) : tr("web.season_marked_unwatched", "Season {number} marked as unwatched").replace("{number}", stN))
      : (visto ? tr("web.episode_marked_watched", "{episode} watched").replace("{episode}", sxey(stN, eps[0])) : tr("web.episode_marked_unwatched", "{episode} to watch").replace("{episode}", sxey(stN, eps[0]))));
    HOME = null;
  } catch (e) {
    for (const episodio of st.episodi) if (precedenti.has(episodio.n)) episodio.visto = precedenti.get(episodio.n);
    aggiornaRiepilogo();
    if (SERIE === serie && rotta().pagina === "serie" && rotta().arg === serie.id) {
      ridisegna();
    }
    avviso(tr("web.episode_save_failed", "Could not save episode status: previous values were restored"), "errore");
  } finally {
    SALVATAGGI_VISTI--;
  }
}
async function extra(tipo, id) {
  if (!id) return;
  const b = $("#b-trailer"), el = $("#dove");
  try {
    const x = await api(`/api/extra?tipo=${tipo}&id=${id}`);
    if (b !== $("#b-trailer") || el !== $("#dove")) return;
    if (x.trailer) {
      if (b) { b.hidden = false; b.onclick = () => apriUrl(x.trailer); }
    }
    if (el && x.dove) {
      const s = [...(x.dove.abbonamento || []), ...(x.dove.gratis || [])].slice(0, 6);
      el.innerHTML = s.length ? `<span>${tr("web.also_on", "Also on")}</span>${s.map((n) => `<span class="servizio">${esc(n)}</span>`).join("")}` : "";
    }
  } catch (e) { /* facoltativo */ }
}

// ------------------------------------------------------------------ cast (persone)
async function mostraCast(tipo, id) {
  if (!id) return;
  const el = $("#cast");
  let r;
  try { r = await api(`/api/pagina?nome=cast&tipo=${tipo}&id=${id}`); } catch (e) { return; }
  if (!el || el !== $("#cast") || !r.cast || !r.cast.length) return;
  el.innerHTML = fila(tr("web.cast", "Cast"), r.cast, (a) => `<a class="persona" href="#/persona/${a.id}">
    <span class="faccia">${a.foto ? `<img src="${esc(conChiave(a.foto))}" alt="" loading="lazy">` : `<span class="iniziali">${esc(a.nome.split(" ").map((x) => x[0]).slice(0, 2).join(""))}</span>`}</span>
    <span class="nome">${esc(a.nome)}</span><span class="ruolo">${esc(a.ruolo)}${a.episodi ? ` · ${a.episodi} ep` : ""}</span></a>`, { descrizione: tr("web.cast_description", "Actors and people involved in this title") });
  collegaFile();
}

// ------------------------------------------------------------------ scheda film
const mancaParte = (p) => !p.hai && !p.visto && !p.questo;
// Il tasto sta accanto al collegamento, non dentro: sono due cose diverse da premere.
const cartaParte = (p) => {
  const vai = p.questo ? "" : p.film ? "#/film/" + encodeURIComponent(p.film) : p.serie ? "#/serie/" + encodeURIComponent(p.serie) : p.tipo === "serie" ? linkTitolo("tv", p.tmdb) : linkTitolo("film", p.voce.tmdb_id);
  const segno = p.questo ? `<span class="badge nuovo">${tr("web.this_title", "This title")}</span>` : p.prossimo ? `<span class="badge nuovo">${tr("web.up_next", "Up next")}</span>`
    : p.visto ? `<span class="badge visto">${tr("web.visto", "Watched")}</span>` : p.hai ? "" : `<span class="badge">${tr("web.non_sul_pc", "Not on your PC")}</span>`;
  const dentro = `<div class="imm">${immagine(p.poster, p.titolo)}${segno}</div>
      <div class="titolo">${esc(p.titolo)}</div><div class="sotto">${esc(p.anno)}${p.tipo === "serie" ? " · " + tr("home.series", "Series") : ""}</div>`;
  return `<div class="card ${mancaParte(p) ? "assente" : ""}" ${p.questo ? "data-questo" : ""}>${vai ? `<a href="${vai}" class="card-link">${dentro}</a>` : dentro}${p.film && !p.questo ? pulsanteCoda(p.film, p.titolo, true) : mancaParte(p) && p.voce
    ? `<span class="sopra-copertina"><button type="button" class="tondo-lista" data-parte-lista="${esc(p.id_lista)}"></button></span>` : ""}</div>`;
};
const filaFilm = (g, extra) => `<section class="fila" style="margin-top:28px">
    <div class="fila-testa"><h2>${esc(g.nome)}</h2><span class="conta ${extra ? "conta-saga" : ""}">${testoSaga(g)}</span>
      ${extra || ""}</div>
    <div class="scorri">${g.parti.map(cartaParte).join("")}</div></section>`;
/** Il «+» sulle copertine di quello che manca: lo mette in «Da recuperare». */
function collegaParti(gruppi, dove) {
  const mancanti = gruppi.flatMap((g) => g ? g.parti : []).filter(mancaParte);
  $$("[data-parte-lista]", dove).forEach((b) => {
    const p = mancanti.find((x) => x.id_lista === b.dataset.parteLista);
    if (!p) return;
    collegaBottoneLista(p, b);
    statoBottoneLista(p, b, !!p.in_lista);
    b.addEventListener("click", () => alternaListaTitolo(p, b));
  });
}
/** Marvel, DC… anche dalle serie e dai titoli che non hai. Arriva dopo la scheda: la prima volta il PC deve chiedere molte cose. */
async function mostraCollegati(tipo, id) {
  const el = $("#collegati");
  if (!id || !el) return;
  let r;
  try { r = await api(`/api/collegati?tipo=${tipo}&id=${id}`); } catch (e) { return; }
  const gruppi = [r.collegati, r.altre].filter(Boolean);
  if (el !== $("#collegati") || !gruppi.length) return;
  el.innerHTML = gruppi.map((g) => filaFilm(g)).join("");
  collegaParti(gruppi, el);
  collegaFile();
}

let richiestaFilm = 0, FILM_MOSTRATO = "";
/** Silenziosa: tornando alla finestra la scheda si ridisegna solo se è cambiato qualcosa, senza passare dalla rotella. */
async function paginaFilm(id, { silenziosa = false } = {}) {
  const richiesta = ++richiestaFilm, hash = location.hash, revisione = REVISIONE_ROTTA;
  const corrente = () => richiesta === richiestaFilm && location.hash === hash && revisione === REVISIONE_ROTTA && !(silenziosa && (PLAYER || $("#modale:not([hidden])")));
  if (!silenziosa) contenuto.innerHTML = `<div class="attesa"><div><div class="rotella"></div>${tr("web.opening_title", "Opening title…")}</div></div>`;
  let f;
  try { f = await api("/api/film?id=" + encodeURIComponent(id)); } catch (e) { if (corrente() && !silenziosa) errorePagina(e); return; }
  if (!corrente()) return;
  if (f.errore) return errorePagina(new Error(f.errore));
  const letto = JSON.stringify(f), y = contenuto.scrollTop;
  if (silenziosa && letto === FILM_MOSTRATO && $(".scheda-poster")) return;
  FILM_MOSTRATO = letto;
  if (silenziosa) requestAnimationFrame(() => { if (corrente()) contenuto.scrollTo({ top: y, behavior: "instant" }); });
  sfondoApp(f.poster || f.sfondo);
  const saga = (f.saga && f.saga.parti.length ? filaFilm(f.saga, f.saga.parti.some((p) => !p.hai && !p.visto && !p.questo) ? `<a href="#" id="b-saga-lista">+ ${tr("web.missing_in_list", "Missing in “To catch up”")}</a>` : " ") : "")
    + [f.collegati, f.altre].map((g) => g ? filaFilm(g) : "").join("");   // Marvel, DC…: in ordine di uscita; poi le serie che raccontano altro
  contenuto.innerHTML = `<div class="pagina">
    <div class="scheda-sfondo">
      ${sfondoScheda(f)}
      <div class="scheda-testa">
        <div class="scheda-poster">${immagine(f.poster, f.titolo)}</div>
        <div class="scheda-info">
          <a href="${esc(ritornoDettaglio)}" class="b b-vetro b-piccolo scheda-indietro">${ICONE.indietro}${tr("web.back", "Back")}</a>
          <div class="tipo">${tr("web.film", "Film")}${f.visto ? " · " + tr("web.watched_lower", "watched") : ""}</div>
          <h1>${esc(f.titolo)}</h1>
          ${metaTitolo(f)}
          ${f.anno_opera ? `<p class="nota">${esc(tr("edition.source", "TMDB details refer to the original film ({year}).").replace("{year}", f.anno_opera))}</p>` : ""}
          <p class="trama">${esc(f.trama || "")}</p>
          <div class="azioni">
            <button type="button" class="b b-primario b-play" data-guarda='${esc(JSON.stringify({ film: f.id }))}' data-nome="${esc(f.titolo)}">${ICONE.play}${tr("web.watch", "Watch")}</button>
            <button type="button" class="b b-vetro" data-apri-pc='${esc(JSON.stringify({ film: f.id }))}'>${ICONE.pc}${tr("web.open_on_pc", "Open on PC")}</button>
            <button type="button" class="b b-vetro" id="b-visto-film" aria-pressed="${f.visto}">${ICONE.spunta}${f.visto ? tr("web.watched", "Watched") : tr("web.mark_watched", "Mark as watched")}</button>
            ${!TELEFONO ? `<button type="button" class="b b-vetro" id="b-rimuovi">${tr("remove.label", "Remove from library")}</button>` : ""}
            ${!TELEFONO ? `<button type="button" class="b b-vetro" id="b-tieni" aria-pressed="${!!f.protetto}">${ICONE.m_scudo}${tr("home.keep", "Do not delete")}</button>` : ""}
            <button type="button" class="b b-vetro" id="b-dacapo" hidden>${ICONE.m_dacapo}${tr("home.restart", "Start from the beginning")}</button>
            <button type="button" class="b b-vetro" id="b-su-tv">${ICONE.m_tv}${tr("web.watch_on", "Watch on…")}</button>
            <button type="button" class="b b-vetro" id="b-coda" aria-pressed="${!!f.in_coda}">${ICONE.coda}${f.in_coda ? tr("queue.in", "In the queue") : tr("queue.add", "Add to the queue")}</button>
            ${pollici(f)}
            ${!TELEFONO ? `<button type="button" class="b b-vetro" id="b-identificazione">${esc(tr("identificazione.titolo", "Correggi identificazione"))}</button>` : ""}
            <button type="button" class="b b-vetro" id="b-trailer" hidden>${ICONE.trailer}Trailer</button>
          </div>
          <div class="dove" id="dove"></div>
        </div>
      </div>
    </div>
    <div id="copie-film" class="sezione-copie"></div>
    ${saga}
    <div id="cast"></div>
  </div>`;
  if (f.copie > 1) window.copieFilm?.(f.id);
  aggiornaSfondoScheda();
  const correggi = $("#b-identificazione");
  if (correggi) correggi.onclick = () => correggiIdentificazione("film", f.id);
  // Le stesse scelte del menu di «Continua a guardare», anche a film finito.
  $("#b-su-tv").onclick = () => guardaSu({ film: f.id }, f.titolo);
  collegaPollici({ film: f.id }, f);
  const inCoda = $("#b-coda");
  inCoda.onclick = async () => {
    const r = await api("/api/fai", { azione: "coda", cosa: f.in_coda ? "togli" : "aggiungi", film: f.id }).catch(() => ({}));
    if (!r.ok) return avviso(r.errore || tr("web.save_failed", "Could not save"), "errore");
    f.in_coda = !f.in_coda;
    sincronizzaCoda(f.id, f.in_coda);
    inCoda.setAttribute("aria-pressed", String(f.in_coda));
    inCoda.innerHTML = ICONE.coda + (f.in_coda ? tr("queue.in", "In the queue") : tr("queue.add", "Add to the queue"));
  };
  $("#b-dacapo").onclick = () => apriPlayer({ film: f.id }, f.titolo, "inizio");
  const rimuovi = $("#b-rimuovi");
  if (rimuovi) rimuovi.onclick = () => rimuoviDallaLibreria({ film: f.id }, f.titolo);
  const tieni = $("#b-tieni");
  if (tieni) tieni.onclick = async () => {
    tieni.disabled = true;
    try { if (await proteggiTitolo({ dati: { film: f.id }, nome: f.titolo, protetto: f.protetto })) { f.protetto = !f.protetto; tieni.setAttribute("aria-pressed", String(f.protetto)); } } finally { tieni.disabled = false; }
  };
  const bottoneVisto = $("#b-visto-film");
  const etichettaTipo = $(".scheda-info .tipo");
  const aggiornaStatoVisto = () => {
    bottoneVisto.setAttribute("aria-pressed", String(f.visto));
    bottoneVisto.innerHTML = ICONE.spunta + (f.visto ? tr("web.watched", "Watched") : tr("web.mark_watched", "Mark as watched"));
    etichettaTipo.textContent = `${tr("web.film", "Film")}${f.visto ? " · " + tr("web.watched_lower", "watched") : ""}`;
  };
  const contaSaga = $(".conta-saga");
  collegaFile();
  $$(".scorri [data-questo]").forEach((e) => { e.parentElement.scrollLeft = e.offsetLeft - e.parentElement.offsetLeft - 40; });   // un elenco lungo si apre su questo film
  const mostraVisto = (v) => {
    f.visto = v;
    aggiornaStatoVisto();
    const parte = f.saga?.parti.find((p) => p.questo);
    if (!parte || !contaSaga) return;
    parte.visto = v;
    contaSaga.textContent = testoSaga(f.saga);
  };
  bottoneVisto.addEventListener("click", async () => {
    // Come dalla Home: il server lo sa dopo qualche secondo, così Annulla non tocca il punto di ripresa.
    if (!f.visto) {
      mostraVisto(true);
      segnaVistoDaHome({ film: f.id }, f.titolo, () => { if (bottoneVisto.isConnected) mostraVisto(false); });
      return;
    }
    if (annullaVisto(chiaveVisione({ film: f.id }))) return;
    bottoneVisto.disabled = true;
    mostraVisto(false);
    try {
      await api("/api/visto", { film: f.id, visto: false });
      avviso(tr("web.film_marked_unwatched", "Film marked as unwatched"));
      HOME = null;
    } catch (e) {
      mostraVisto(true);
      avviso(tr("web.save_failed", "Could not save"), "errore");
    } finally {
      bottoneVisto.disabled = false;
    }
  });
  puntoDaRiprendere((c) => c.tipo === "film" && c.film === f.id);
  extra("movie", f.tmdb);
  mostraCast("movie", f.tmdb);
  collegaParti([f.saga, f.collegati, f.altre], contenuto);
  const bs = $("#b-saga-lista");
  if (bs) bs.addEventListener("click", async (ev) => {
    ev.preventDefault();
    const voci = f.saga.parti.filter((p) => !p.hai && !p.visto && !p.questo).map((p) => p.voce);
    const r = await api("/api/fai", { azione: "lista_aggiungi", voci });
    aggiornaBottoniLista();
    avviso(r.n ? tr("web.film_aggiunti_lista", "{n} movies added to “To catch up”").replace("{n}", r.n) : tr("web.gia_lista", "They were already in the list"));
  });
}

// ------------------------------------------------------------------ elenchi
const NOMI = { serie: "menu.serie_tv", anime: "menu.anime", film: "menu.film" };
function nomeTipo(tipo) { const chiave = NOMI[tipo]; return tr(chiave, tipo === "serie" ? "TV shows" : tipo === "anime" ? "Anime" : "Movies"); }
const FILTRI_ELENCO = { serie: "tutti", anime: "tutti", film: "tutti" };
const GENERI_ELENCO = { serie: [], anime: [], film: [] };   // come i filtri sopra: restano cambiando pagina
const haGeneri = (t, generi) => generi.every((g) => (t.generi || []).some((x) => norm(x) === norm(g)));
// Generi presenti nella sezione; «n» è quanti titoli restano aggiungendo quel genere ai filtri attivi.
function generiElenco(tutti, filtrati, scelti) {
  const nomi = new Map(tutti.flatMap((t) => (t.generi || []).map((g) => [norm(g), g])));
  return [...nomi].sort((a, b) => a[1].localeCompare(b[1])).map(([chiave, nome]) => ({ nome,
    scelto: scelti.some((g) => norm(g) === chiave), n: filtrati.filter((t) => haGeneri(t, [nome])).length }));
}
let richiestaElenco = 0;
async function paginaElenco(tipo) {
  const richiesta = ++richiestaElenco, hash = location.hash, revisione = REVISIONE_ROTTA;
  const valida = () => richiesta === richiestaElenco && location.hash === hash && revisione === REVISIONE_ROTTA;
  try { await homeFresca(); } catch (e) { if (!HOME) { if (valida()) errorePagina(e); return; } }
  if (!valida()) return;
  if (!HOME.pronta) return paginaHome();
  const sulPc = HOME[tipo] || [];
  const ex = (HOME.ex || {})[tipo] || [];
  const tutti = sulPc.concat(ex);
  const filtri = (tipo === "film" ? [["tutti", tr("web.tutti", "All")], ["da_vedere", tr("web.da_vedere", "To watch")], ["visti", tr("web.visti", "Watched")]]
    : [["tutti", tr("web.tutte_serie", "All")], ["in_corso", tr("web.in_corso", "In progress")], ["da_iniziare", tr("web.da_iniziare", "Not started")], ["finite", tr("web.finite", "Completed")], ["mancano", tr("web.with_missing_episodes", "With missing episodes")]])
    .concat(ex.length ? [["sul_pc", tr("web.sul_pc", "On PC")], ["ex", tr("web.non_piu_pc", "No longer on PC")]] : []);
  const filtro = filtri.some(([k]) => k === FILTRI_ELENCO[tipo]) ? FILTRI_ELENCO[tipo] : "tutti";
  FILTRI_ELENCO[tipo] = filtro;
  const passa = (t) => ({
    tutti: true, da_vedere: !t.visto, visti: t.visto, in_corso: (t.visti > 0 || t.in_riproduzione) && (!t.totale || t.visti < t.totale),
    da_iniziare: !t.visti && !t.in_riproduzione, finite: (t.totale || t.episodi) && t.visti >= (t.totale || t.episodi), mancano: t.mancanti > 0,
    sul_pc: !t.ex, ex: !!t.ex,
  }[filtro]);
  // Un genere che non c'è più nella sezione (titolo tolto, lingua cambiata) non può nascondere tutto.
  const scelti = GENERI_ELENCO[tipo] = GENERI_ELENCO[tipo].filter((g) => tutti.some((t) => haGeneri(t, [g])));
  const lista = tutti.filter((t) => passa(t) && haGeneri(t, scelti));
  const generi = generiElenco(tutti, lista, scelti), filtrato = filtro !== "tutti" || scelti.length > 0;
  const rigaGeneri = generi.length ? `<div class="generi-elenco"><b id="generi-elenco-nome">${tr("web.genres", "Genres")}</b><div class="chip-generi" role="group" aria-labelledby="generi-elenco-nome">${generi.map((g) =>
    `<button type="button" class="${g.scelto ? "attivo" : ""}" aria-pressed="${g.scelto}" data-genere-elenco="${esc(g.nome)}"${g.n || g.scelto ? "" : " disabled"}>${esc(g.nome)} <span class="mini">${g.n}</span></button>`).join("")}</div>${
    filtrato ? `<button type="button" class="b b-vetro b-piccolo" data-filtro-reset>${tr("web.genre_reset_filters", "Reset filters")}</button>` : ""}</div>` : "<div class=\"generi-elenco\" hidden></div>";
  const sottotitolo = !filtrato ? `${sulPc.length} ${tr("web.list_on_pc", "on PC")}${ex.length ? ` · ${ex.length} ${ex.length === 1 ? tr("web.list_gone_one", "watched, no longer on PC") : tr("web.list_gone", "watched, no longer on PC")}` : ""}` : `${lista.length} ${tr("web.di", "of")} ${tutti.length}`;
  const bottoni = filtri.map(([k, n]) => `<button type="button" class="${k === filtro ? "attivo" : ""}" aria-pressed="${k === filtro}" data-filtro="${k}">${n}</button>`).join("");
  const risultati = lista.length ? `<div class="griglia">${lista.map((t) => cardTitolo(t)).join("")}</div>` : `<div class="vuoto" role="status"><h2>${tutti.length ? tr("web.nessun_titolo_filtro", "No titles match this filter") : tr("web.libreria_vuota", "Your library is empty")}</h2>${tutti.length ? `${tr("web.prova_altro_filtro", "Try another filter.")}${filtrato ? ` <button type="button" class="b b-vetro b-piccolo" data-filtro-reset>${tr("web.mostra_tutti", "Show all")}</button>` : ""}` : tr("web.quando_aggiungerai", "When you add movies or TV shows, they will appear here.")}</div>`;
  let radice = contenuto.querySelector(".pagina-elenco[data-elenco]");
  if (radice?.dataset.elenco === tipo) {
    // Keep the title, controls, scroll and backdrop stable during filtering.
    $(".sottotitolo", radice).textContent = sottotitolo;
    const gruppo = $(".filtri", radice);
    const attuali = $$("[data-filtro]", gruppo);
    if (attuali.length === filtri.length && attuali.every((b, i) => b.dataset.filtro === filtri[i][0] && b.textContent === filtri[i][1])) {
      attuali.forEach(b => {
        const attivo = b.dataset.filtro === filtro;
        b.classList.toggle("attivo", attivo);
        b.setAttribute("aria-pressed", String(attivo));
      });
    } else gruppo.innerHTML = bottoni;
    if (radice._generi !== rigaGeneri) {
      const riga = $(".generi-elenco", radice), x = $(".chip-generi", riga)?.scrollLeft || 0;
      const fuoco = riga.contains(document.activeElement) ? document.activeElement.dataset.genereElenco : undefined;
      riga.outerHTML = rigaGeneri;
      const nuova = $(".generi-elenco", radice), chip = $(".chip-generi", nuova);
      if (chip) chip.scrollLeft = x;
      if (fuoco !== undefined) $$("[data-genere-elenco]", nuova).find((b) => b.dataset.genereElenco === fuoco)?.focus({ preventScroll: true });
    }
    if (radice._risultati !== risultati) radice.lastElementChild.outerHTML = risultati;
  } else {
    sfondoApp((lista[0] || {}).poster);
    contenuto.innerHTML = `<div class="pagina pagina-elenco" data-elenco="${tipo}">
      <h1>${nomeTipo(tipo)}</h1><div class="sottotitolo" role="status">${sottotitolo}</div>
      <div class="filtri" role="group" aria-label="${tr("web.filtri_per", "Filters for {type}").replace("{type}", nomeTipo(tipo))}">${bottoni}</div>
      ${rigaGeneri}
      ${risultati}
    </div>`;
    radice = contenuto.querySelector(".pagina-elenco[data-elenco]");
  }
  radice._risultati = risultati;
  radice._generi = rigaGeneri;
  radice.onclick = async ev => {
    const genere = ev.target.closest("[data-genere-elenco]");
    const b = genere || ev.target.closest("[data-filtro], [data-filtro-reset]");
    if (!b || !radice.contains(b) || location.hash !== hash || REVISIONE_ROTTA !== revisione) return;
    if (genere) {
      const nome = genere.dataset.genereElenco, altri = GENERI_ELENCO[tipo].filter((g) => norm(g) !== norm(nome));
      GENERI_ELENCO[tipo] = altri.length === GENERI_ELENCO[tipo].length ? [...altri, nome] : altri;
      return paginaElenco(tipo);
    }
    const scelto = b.dataset.filtro || "tutti", azzera = b.hasAttribute("data-filtro-reset");
    if (azzera) GENERI_ELENCO[tipo] = [];
    if (!azzera && scelto === FILTRI_ELENCO[tipo]) return;
    FILTRI_ELENCO[tipo] = scelto;
    if (await paginaElenco(tipo) && radice === contenuto.querySelector(".pagina-elenco[data-elenco]")
        && FILTRI_ELENCO[tipo] === scelto) radice.querySelector(`[data-filtro="${scelto}"]`)?.focus({ preventScroll: true });
  };
  return true;
}

// ------------------------------------------------------------------ pagina genere
// Stessa normalizzazione della ricerca: maiuscole e accenti non cambiano il confronto.
function filtraTitoliGenere(titoli, genere, filtri = {}) {
  const chiave = norm(genere);
  return (titoli || []).filter((t) => (t.generi || []).some((g) => norm(g) === chiave))
    .filter((t) => !filtri.tipo || filtri.tipo === "tutti" || t.tipo === filtri.tipo)
    .filter((t) => {
      const visti = Number(t.visti || 0), totale = Number(t.totale || t.episodi || 0);
      if (filtri.stato === "da_vedere") return t.tipo === "film" ? !t.visto : visti === 0 && !t.in_riproduzione;
      if (filtri.stato === "in_corso") return t.tipo !== "film" && (visti > 0 || t.in_riproduzione) && (!totale || visti < totale);
      if (filtri.stato === "visti") return t.tipo === "film" ? !!t.visto : totale > 0 && visti >= totale;
      return true;
    })
    .filter((t) => (filtri.altri || []).every((g) => (t.generi || []).some((x) => norm(x) === norm(g))));
}
function filtriDaHash() {
  const q = new URLSearchParams((location.hash.split("?")[1] || ""));
  const tipo = ["tutti", "film", "serie", "anime"].includes(q.get("tipo")) ? q.get("tipo") : "tutti";
  let stato = ["tutti", "da_vedere", "in_corso", "visti"].includes(q.get("stato")) ? q.get("stato") : "tutti";
  if (tipo === "film" && stato === "in_corso") stato = "tutti";
  return { tipo, stato, dove: q.get("dove") === "scoperta" ? "scoperta" : "pc",
    ordina: ["voto", "anno", "recenti", "titolo"].includes(q.get("ordina")) ? q.get("ordina") : "titolo",
    altri: q.getAll("altro") };
}
function aggiornaHashGenere(patch) {
  const [percorso, query = ""] = (location.hash || "#/genere").split("?");
  const q = new URLSearchParams(query);
  for (const [k, v] of Object.entries(patch)) {
    q.delete(k);
    if (Array.isArray(v)) v.forEach((x) => q.append(k, x));
    else if (v !== null && v !== undefined && v !== "") q.set(k, v);
  }
  location.hash = percorso + (q.toString() ? "?" + q.toString() : "");
}
let richiestaGenere = 0;
function paginaGenere(genere) {
  return (async () => {
    const richiesta = ++richiestaGenere, hash = location.hash, revisione = REVISIONE_ROTTA;
    const valida = () => richiesta === richiestaGenere && location.hash === hash && revisione === REVISIONE_ROTTA;
    const f = filtriDaHash();
    const precedente = contenuto.querySelector(".pagina-genere");
    const stessoGenere = precedente?.dataset.genere === genere;
    if (stessoGenere) precedente.setAttribute("aria-busy", "true");
    else contenuto.innerHTML = attendi(tr("web.searching_genre", "Finding titles in this genre…"));
    let d;
    try {
      const qs = new URLSearchParams({ nome: "genere", genere, scoperta: f.dove === "scoperta" ? "1" : "0" });
      d = await api("/api/pagina?" + qs.toString());
    } catch (e) { if (valida()) errorePagina(e); return; }
    if (!valida()) return;
    if (d.errore) return errorePagina(new Error(d.errore));
    if (!d.pronta) {
      contenuto.innerHTML = attendi(d.messaggio || tr("web.libreria_non_pronta", "The library is not ready yet…"));
      setTimeout(() => { if (valida()) paginaGenere(genere); }, 2500);
      return;
    }
    const tutti = d.titoli || [];
    const lista = filtraTitoliGenere(tutti, genere, f);
    const ordina = (a, b) => {
      if (f.ordina === "voto") return (Number(b.voto) || 0) - (Number(a.voto) || 0) || a.titolo.localeCompare(b.titolo);
      if (f.ordina === "anno") return String(b.anno || "").localeCompare(String(a.anno || "")) || a.titolo.localeCompare(b.titolo);
      if (f.ordina === "recenti") return (Number(b.aggiunto) || 0) - (Number(a.aggiunto) || 0) || a.titolo.localeCompare(b.titolo);
      return a.titolo.localeCompare(b.titolo);
    };
    lista.sort(ordina);
    const altri = [...new Map(tutti.flatMap((t) => (t.generi || []).filter((g) => norm(g) !== norm(genere))
      .map((g) => [norm(g), g]))).values()].sort((a, b) => a.localeCompare(b, "it"));
    const opzioni = (chiave, etichetta, voci, corrente) => `<div class="genere-filtro-riga"><b>${etichetta}</b><div class="filtri">${voci.map(([k, n]) =>
      `<button type="button" data-genere-filtro="${chiave}:${k}" class="${k === corrente ? "attivo" : ""}" aria-pressed="${k === corrente}">${n}</button>`).join("")}</div></div>`;
    const tipi = [["tutti", tr("web.tutti", "All")], ["film", tr("menu.film", "Movies")], ["serie", tr("menu.serie_tv", "TV Shows")], ["anime", tr("menu.anime", "Anime")]];
    const stati = [["tutti", tr("web.tutti", "All")], ["da_vedere", tr("web.da_vedere", "To watch")], ...(f.tipo === "film" ? [] : [["in_corso", tr("web.in_corso", "In progress")]]), ["visti", tr("web.visti", "Watched")]];
    const dove = d.tmdb ? [["pc", tr("web.sul_pc", "On PC")], ["scoperta", tr("web.genre_discover", "Discover")]] : [["pc", tr("web.sul_pc", "On PC")]];
    const ordinamenti = [["voto", tr("web.genre_sort_rating", "Rating")], ["anno", tr("web.genre_sort_year", "Year")], ["recenti", tr("web.genre_sort_recent", "Recently added")], ["titolo", tr("web.genre_sort_title", "Title")]];
    const selezionati = new Set(f.altri.map(norm));
    const chips = altri.length ? `<div class="genere-filtro-riga"><b>${tr("web.genre_other_genres", "Other genres")}</b><div class="chip-generi">${altri.map((g) =>
      `<button type="button" data-genere-altro="${esc(g)}" class="${selezionati.has(norm(g)) ? "attivo" : ""}" aria-pressed="${selezionati.has(norm(g))}">${esc(g)}</button>`).join("")}</div></div>` : "";
    const scoperta = f.dove === "scoperta" && d.tmdb ? (d.scoperta || []) : [];
    const focus = stessoGenere ? document.activeElement?.closest("[data-genere-filtro], [data-genere-altro]") : null;
    const y = contenuto.scrollTop;
    contenuto.innerHTML = `<div class="pagina pagina-elenco pagina-genere" data-genere="${esc(genere)}">
      <h1>${esc(genere)}</h1>
      <div class="sottotitolo">${lista.length === 1 ? tr("web.genre_one_title_found", "1 title found in your library") : tr("web.genre_titles_found", "{count} titles found in your library").replace("{count}", lista.length)}</div>
      <div class="genere-filtri">
        ${opzioni("tipo", tr("web.genre_filter_type", "Type"), tipi, f.tipo)}
        ${opzioni("stato", tr("web.genre_filter_status", "Status"), stati, f.stato)}
        ${opzioni("dove", tr("web.genre_filter_where", "Where"), dove, f.dove)}
        ${opzioni("ordina", tr("web.genre_filter_sort", "Sort"), ordinamenti, f.ordina)}
        ${chips}
      </div>
      ${lista.length ? `<div class="griglia">${lista.map((t) => cardTitolo(t)).join("")}</div>`
        : `<div class="vuoto vuoto-piccolo" role="status"><h2>${tr("web.genre_no_results", "No titles match these filters")}</h2><button type="button" class="b b-vetro b-piccolo" id="b-genere-reset">${tr("web.genre_reset_filters", "Reset filters")}</button></div>`}
      ${scoperta.length ? `<section class="genere-scoperta" id="genere-scoperta"><h2>${tr("web.genre_discover", "Discover")} <span class="mini">${scoperta.length}</span></h2>
        <div class="griglia">${scoperta.map((t, i) => cardOnline(t, "genere-" + i)).join("")}</div></section>` : ""}
      ${f.dove === "scoperta" && d.tmdb && !scoperta.length ? `<section class="genere-scoperta"><h2>${tr("web.genre_discover", "Discover")}</h2><p class="spiega">${esc(d.errore_scoperta || tr("web.genre_no_other_titles", "No other titles found for this genre."))}</p></section>` : ""}
    </div>`;
    if (stessoGenere) {
      contenuto.scrollTop = y;
      if (focus && precedente.contains(focus)) {
        const nuovo = $$("[data-genere-filtro], [data-genere-altro]", contenuto).find(b =>
          focus.dataset.genereFiltro ? b.dataset.genereFiltro === focus.dataset.genereFiltro
            : b.dataset.genereAltro === focus.dataset.genereAltro);
        nuovo?.focus({ preventScroll: true });
      }
    }
    $$("[data-genere-filtro]").forEach((b) => b.addEventListener("click", () => {
      if (!contenuto.contains(b) || location.hash.split("?")[0] !== hash.split("?")[0]) return;
      const [k, v] = b.dataset.genereFiltro.split(":");
      const chiave = { tipo: "tipo", stato: "stato", dove: "dove", ordina: "ordina" }[k];
      if (!chiave) return;
      const attuali = filtriDaHash();
      const valore = v === "in_corso" && attuali.tipo === "film" ? "tutti" : v;
      const patch = { [chiave]: valore };
      if (chiave === "tipo" && valore === "film" && attuali.stato === "in_corso") patch.stato = "tutti";
      aggiornaHashGenere(patch);
    }));
    $$("[data-genere-altro]").forEach((b) => b.addEventListener("click", () => {
      if (!contenuto.contains(b) || location.hash.split("?")[0] !== hash.split("?")[0]) return;
      const attuali = filtriDaHash().altri;
      const valori = attuali.filter((x) => norm(x) !== norm(b.dataset.genereAltro));
      if (valori.length === attuali.length) valori.push(b.dataset.genereAltro);
      aggiornaHashGenere({ altro: valori });
    }));
    const reset = $("#b-genere-reset");
    if (reset) reset.addEventListener("click", () => { location.hash = "#/genere/" + encodeURIComponent(genere); });
    $$("#genere-scoperta [data-cerca-lista]").forEach((b) => {
      const i = Number((b.dataset.cercaLista || "").replace("genere-", ""));
      const t = scoperta[i];
      if (!t || !t.voce) return;
      collegaBottoneLista(t, b);
      b.addEventListener("click", () => alternaListaTitolo(t, b));
    });
  })();
}

// ------------------------------------------------------------------ ricerca
// ricerca furba: titolo, genere, anno, attore, rete; «film», «serie», «anime» filtrano il tipo
function norm(x) { return String(x || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, ""); }
/** Lettere e cifre soltanto: «Spider-Man» → «spider man». Le stesse regole di TV, Android e iPhone. */
function paroleDi(x) { return norm(x).replace(/[\s!-\/:-@\[-`{-~«»“”‘’–—·…]+/g, " ").trim(); }
/** Quante lettere cambiano tra due parole, contando una sola volta due lettere scambiate. */
function distanza(a, b) {
  let ieri = [], prima = [], ora = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    ieri = prima; prima = ora; ora = [i];
    for (let j = 1; j <= b.length; j++) {
      ora[j] = Math.min(prima[j] + 1, ora[j - 1] + 1, prima[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) ora[j] = Math.min(ora[j], ieri[j - 2] + 1);
    }
  }
  return ora[b.length];
}
/** Un errore di battitura: una lettera nelle parole di almeno quattro, due in quelle lunghe. Vale anche mentre si sta ancora scrivendo. */
function quasi(p, w) {
  if (p.length < 4 || w.length < p.length - 2) return false;
  const max = p.length >= 8 ? 2 : 1;
  return distanza(p, w) <= max || w.length > p.length && distanza(p, w.slice(0, p.length)) <= max;
}
const PER_CERCARE = new WeakMap();
function indiceDi(t) {
  let x = PER_CERCARE.get(t);
  if (!x) {
    const titolo = paroleDi(t.titolo);
    x = { titolo, stretto: titolo.replace(/ /g, ""), attori: (t.attori || []).map(paroleDi),
      altro: [...(t.generi || []), t.rete, t.stato, t.produzione ? nomeProduzione(t.produzione) : ""].map(paroleDi).filter(Boolean) };
    PER_CERCARE.set(t, x);
  }
  return x;
}
function cerca(tutti, q) {
  let parole = paroleDi(String(q || "").replace(/non[- ]visti/gi, "nuovi")).split(" ").filter(Boolean);
  const tipi = { film: "film", films: "film", serie: "serie", anime: "anime", cartoni: "anime" };
  let tipo = null, da_vedere = false;
  parole = parole.filter((p) => {
    if (Object.prototype.hasOwnProperty.call(tipi, p)) { tipo = tipi[p]; return false; }
    if (p === "nuovi" || p === "daveder") { da_vedere = true; return false; }
    return true;
  });
  const unita = parole.join("");
  const giro = (tolleranti) => {
    const risultati = [];
    for (const t of tutti) {
      if (tipo && t.tipo !== tipo) continue;
      if (da_vedere && (t.tipo === "film" ? t.visto : t.visti >= (t.totale || t.episodi))) continue;
      const x = indiceDi(t);
      let punti = 0, perche = "";
      const una = (p) => {
        if (x.titolo.includes(p)) { punti += x.titolo.startsWith(p) ? 5 : 3; return true; }
        if (p.length > 3 && x.stretto.includes(p)) { punti += x.stretto.startsWith(p) ? 5 : 3; return true; }
        if (String(t.anno) === p) { punti += 2; return true; }
        const a = x.attori.findIndex((n) => n.includes(p));
        if (a >= 0) { punti += 2; perche = tr("web.con_attore", "with {name}").replace("{name}", t.attori[a]); return true; }
        if (x.altro.some((g) => g.includes(p))) { punti += 1; return true; }
        if (!tolleranti) return false;
        if (x.titolo.split(" ").some((w) => quasi(p, w)) || quasi(p, x.stretto)) { punti += 2; return true; }
        const n = x.attori.findIndex((nome) => nome.split(" ").some((w) => quasi(p, w)));
        if (n >= 0) { punti += 1; perche = tr("web.con_attore", "with {name}").replace("{name}", t.attori[n]); return true; }
        return false;
      };
      if (parole.every(una) || unita.length > 3 && parole.length > 1 && x.stretto.includes(unita)) risultati.push({ t, punti, perche });
    }
    return risultati.sort((a, b) => b.punti - a.punti || a.t.titolo.localeCompare(b.t.titolo));
  };
  const esatti = giro(false);
  return esatti.length || !parole.length ? esatti : giro(true);   // gli errori di battitura contano solo se non c'è niente di preciso
}
let CERCA_ULTIMA = "", revisioneCerca = 0;
function titoliCercabili(home) {
  return ["serie", "anime", "film"].flatMap(tipo => [
    ...(home[tipo] || []), ...(home.ex?.[tipo] || [])
  ]);
}
async function paginaCerca(q) {
  const revisione = ++revisioneCerca;
  const testo = (q || "").trim();
  CERCA_ULTIMA = testo;
  clearTimeout(window.tCercaOnline);
  try { await homeFresca(); } catch (e) {
    if (!HOME && revisione === revisioneCerca && rotta().pagina === "cerca") return errorePagina(e);
  }
  if (!HOME || revisione !== revisioneCerca || rotta().pagina !== "cerca") return;
  const tutti = titoliCercabili(HOME);
  const ris = testo ? cerca(tutti, testo) : tutti.map((t) => ({ t, perche: "" }));
  contenuto.innerHTML = `<div class="pagina pagina-elenco">
    <h1>${testo ? tr("web.risultati", "Results") : tr("web.tutta_libreria", "All library")}</h1>
    <div class="sottotitolo">${testo ? `«${esc(q)}» · ${tr("web.nella_libreria_online", "in your library and online")}` : tr("web.righe_cerca_online", "{count} titles · search {terms}").replace("{count}", tutti.length).replace("{terms}", tr("web.cerca_titolo_attore_regista", "titles, actors, directors, franchises, genres or years"))}</div>
    ${testo ? `<h2 class="titolo-sezione">${tr("web.nella_tua_libreria", "In your library")} <span class="mini">${ris.length}</span></h2>` : ""}
    ${ris.length ? `<div class="griglia">${ris.map((r) => cardTitolo(r.t, { perche: r.perche })).join("")}</div>`
      : `<div class="vuoto vuoto-piccolo">${testo ? tr("web.niente_risultati_libreria", "Nothing in your library matches these words.") : tr("web.libreria_vuota", "Your library is empty.")}</div>`}
    <div id="cerca-online">${testo.length >= 2 ? `<div class="cerca-attesa">${attendi(tr("web.cerco_online", "Searching for actors, franchises and titles online…"))}</div>` : ""}</div>
  </div>`;
  if (testo.length < 2) return;
  clearTimeout(window.tCercaOnline);
  window.tCercaOnline = setTimeout(() => cercaOnline(testo, revisione), 350);
}
// Film, anime e serie separati; dentro ogni gruppo resta l'ordine di pertinenza, «i» è la posizione nella risposta.
function gruppiOnline(titoli) {
  const voci = titoli.map((t, i) => ({ t, i }));
  return ["film", "anime", "serie"].map((tipo) => ({ tipo, voci: voci.filter(({ t }) => (NOMI[t.tipo] ? t.tipo : "serie") === tipo) }))
    .filter((g) => g.voci.length);
}
async function cercaOnline(testo, revisione = revisioneCerca) {
  let d;
  try { d = await api(`/api/pagina?nome=cerca&q=${encodeURIComponent(testo)}`); } catch (e) { d = { errore: e.message }; }
  const box = $("#cerca-online");
  if (!box || testo !== CERCA_ULTIMA || revisione !== revisioneCerca || rotta().pagina !== "cerca") return;          // nel frattempo hai scritto altro
  if (d.tmdb === false) { box.innerHTML = `<p class="spiega" style="margin-top:28px">${tr("web.tmdb_key_needed", "To search for actors, franchises and titles you do not own, add a TMDB key in Settings.")}</p>`; return; }
  const parti = [];
  if (d.corretto) parti.push(`<p class="spiega" role="status" style="margin-top:28px">${tr("web.search_corrected", "Online I searched for “{title}”.").replace("{title}", esc(d.corretto))}</p>`);
  // attori e registi: chi è e quali dei suoi titoli hai
  for (const p of d.persone || []) {
    parti.push(`<section class="cerca-persona">
      <a class="faccia-grande" href="#/persona/${p.id}">${p.foto ? `<img src="${esc(conChiave(p.foto))}" alt="" loading="lazy">` : esc(p.nome.slice(0, 2))}</a>
      <div class="corpo"><div class="occhiello">${esc(p.mestiere || "Persona")}</div><h2><a href="#/persona/${p.id}">${esc(p.nome)}</a></h2>
        <div class="spiega">${p.nella.length ? `${tr("web.titles_you_have_for_person", "You have {count} titles in your library").replace("{count}", p.nella.length)}` : tr("web.no_titles_for_person_yet", "You don’t have any titles with this person yet.")}${p.totale > p.nella.length ? ` · ${tr("web.more_titles_online", "{count} more online").replace("{count}", p.totale - p.nella.length)}` : ""}</div>
        ${p.nella.length ? `<div class="mini-poster">${p.nella.slice(0, 10).map((t) => `<a href="${t.link}" title="${esc(t.titolo)}${t.ruolo ? " · " + esc(t.ruolo) : ""}"><span class="mp">${immagine(t.poster, t.titolo)}</span><span class="tt">${esc(t.titolo)}</span></a>`).join("")}</div>` : ""}
        <a class="b b-vetro b-piccolo" href="#/persona/${p.id}" style="margin-top:12px">${tr("web.all_person_titles", "All their titles")}</a></div></section>`);
  }
  // saghe: quante ne hai e quali mancano
  for (const s of d.saghe || []) {
    parti.push(`<section class="cerca-saga">${fila(`${s.nome}`, s.parti, (t, i) => cardOnline(t, `s${s.id}-${i}`), { descrizione: `${tr("web.saga_have_count", "You own {owned} of {total}").replace("{owned}", s.hai).replace("{total}", s.parti.length)}${s.parti.some((x) => x.visto) ? ` · ${visteSaga(s.parti.filter((x) => x.visto).length)}` : ""}${s.hai < s.parti.length ? tr("web.saga_missing_hint", ": add the titles you don’t own to “To catch up”") : " · " + tr("web.saga_complete", "complete collection")}` })}</section>`);
  }
  if ((d.titoli || []).length) {
    parti.push(`<h2 class="titolo-sezione">${tr("web.other_online_titles", "Other titles online")} <span class="mini">${d.titoli.length}</span></h2>
      ${gruppiOnline(d.titoli).map((g) => `<section class="gruppo-online" data-gruppo="${g.tipo}" aria-labelledby="online-${g.tipo}"><h3 id="online-${g.tipo}">${nomeTipo(g.tipo)} <span class="mini">${g.voci.length}</span></h3>
        <div class="griglia">${g.voci.map((v) => cardOnline(v.t, `t-${v.i}`)).join("")}</div></section>`).join("")}`);
  }
  box.innerHTML = parti.length ? parti.join("") : `<p class="spiega" style="margin-top:28px">${d.errore ? tr("web.online_search_failed", "Online search failed: ") + esc(d.errore) : tr("web.no_online_matches", "No actors, franchises or other online titles match these words.")}</p>`;
  collegaFile();
  const trova = (rif) => {
    if (rif.startsWith("t-")) return d.titoli[+rif.slice(2)];
    const [sid, i] = rif.slice(1).split("-");
    return (d.saghe.find((s) => String(s.id) === sid) || { parti: [] }).parti[+i];
  };
  $$("[data-cerca-lista]", box).forEach((b) => {
    const t = trova(b.dataset.cercaLista);
    if (!t || !t.voce) return;
    collegaBottoneLista(t, b);
    b.addEventListener("click", (ev) => { ev.preventDefault(); return alternaListaTitolo(t, b); });
  });
}
const bottoniLista = new WeakMap();
let revisioneLista = 0;
function collegaBottoneLista(t, b) {
  bottoniLista.set(b, t);
  b.dataset.idLista = t.id_lista || "";
}
function statoBottoneLista(t, b, inLista) {
  t.in_lista = inLista;
  if (b.classList.contains("tondo-lista")) {   // sulla copertina c'è posto solo per il segno
    b.innerHTML = inLista ? ICONE.spunta : IC.piu;
    b.title = inLista ? tr("web.removed_from_list_action", "Rimuovi dalla lista") : tr("home.add_to_catch_up", "Add to To Catch Up");
    b.setAttribute("aria-label", b.title + ": " + t.titolo);
  } else b.innerHTML = testoListaTitolo(t);
  b.setAttribute("aria-pressed", String(inLista));
}
async function aggiornaBottoniLista() {
  const bottoni = $$("[data-id-lista]").filter(b => b.dataset.idLista);
  if (!bottoni.length || document.hidden || bottoni.some(b => b.disabled)) return;
  const revisione = revisioneLista;
  try {
    const d = await api("/api/pagina?nome=da_recuperare");
    if (revisione !== revisioneLista) return;
    const ids = new Set((d.voci || []).flatMap(v => v.ids));
    for (const b of bottoni) {
      const t = bottoniLista.get(b);
      if (b.isConnected && t && !!t.in_lista !== ids.has(t.id_lista)) statoBottoneLista(t, b, ids.has(t.id_lista));
    }
  } catch (e) { /* conserva l'ultimo stato noto in caso di rete assente */ }
}
if (!contenitoreMisuraMobile()) {
  window.addEventListener("focus", aggiornaBottoniLista);
  document.addEventListener("visibilitychange", aggiornaBottoniLista);
  setInterval(aggiornaBottoniLista, 15000);
}
function testoListaTitolo(t) {
  return t.in_lista ? IC.x + tr("web.removed_from_list_action", "Rimuovi dalla lista")
    : IC.piu + tr("menu.da_recuperare", "To Catch Up");
}
async function alternaListaTitolo(t, b) {
  if (!t.voce || b.disabled) return;
  b.disabled = true;
  revisioneLista++;
  try {
    const r = await api("/api/fai", {
      azione: t.in_lista ? "lista_togli" : "lista_aggiungi", voci: [t.voce]
    });
    if (!r.ok) throw new Error(r.errore || tr("web.action_failed", "Failed"));
    statoBottoneLista(t, b, !t.in_lista);
    if (t.id_lista) for (const altro of $$("[data-id-lista]")) {
      const voce = bottoniLista.get(altro);
      if (altro !== b && voce && voce.id_lista === t.id_lista) statoBottoneLista(voce, altro, t.in_lista);
    }
    avviso((t.in_lista ? tr("web.added_to_catch_up", "{title} added to To Catch Up")
      : tr("web.removed_from_list", "{title} removed from the list")).replace("{title}", t.titolo));
  } catch (e) { avviso(e.message, "errore"); }
  finally { revisioneLista++; b.disabled = false; }
}
// titolo trovato online: se ce l'hai si apre la sua scheda, altrimenti «+ Da vedere»
function cardOnline(t, rif) {
  const voto = t.voto ? `<span class="voto-angolo">★ ${esc(t.voto)}</span>` : "";
  const sotto = [t.anno, t.tipo === "film" ? tr("menu.film", "Movies") : t.tipo === "anime" ? tr("menu.anime", "Anime") : tr("menu.serie_tv", "TV Shows")].filter(Boolean).join(" · ");
  if (t.link) {
    return `<a class="card" href="${t.link}"><div class="imm">${immagine(t.poster, t.titolo)}<span class="badge visto">${t.visto ? tr("web.visto", "Watched") : tr("web.ce_lhai", "You have it")}</span>${voto}</div>
      <div class="titolo">${esc(t.titolo)}</div><div class="sotto">${esc(sotto)}</div></a>`;
  }
  const vai = linkTitolo(t.tipo, t.voce && t.voce.tmdb_id);
  const ap = (x) => vai ? `<a href="${vai}" class="card-link">${x}</a>` : x;
  return `<div class="card card-online">${ap(`<div class="imm">${immagine(t.poster, t.titolo)}${voto}
      ${t.visto ? `<span class="badge visto">${tr("web.visto", "Watched")}</span>` : ""}<span class="sopra"><span class="sopra-dopo">${t.visto ? tr("web.stato_visto_pc", "Watched, no longer on PC") : tr("web.non_ce_lhai", "You don't have it")}</span>${t.trama ? `<span class="sopra-trama">${esc(t.trama)}</span>` : ""}</span></div>
    <div class="titolo">${esc(t.titolo)}</div>`)}<div class="sotto">${esc(sotto)}</div>
    ${!t.voce ? "" : `<button type="button" class="b b-vetro b-piccolo" aria-pressed="${!!t.in_lista}" data-cerca-lista="${rif}">${testoListaTitolo(t)}</button>`}</div>`;
}

// ------------------------------------------------------------------ player web locale
/* Scelte valide in tutti i player (Impostazioni › Riproduzione): arrivano con lo stato. */
let COMANDI = { salto: 10, prossimo_dopo: 10, salta_sigle: false, torna_indietro: true };
// Dopo una pausa lunga si ricomincia qualche secondo prima (la stessa regola di core/riprese.py).
const quantoIndietro = (fermo) => fermo < 300 ? 0 : fermo < 3600 ? 5 : fermo < 86400 ? 10 : 20;
const nomeSalto = (verso) => (verso < 0 ? tr("player.back_n", "Back {n} seconds") : tr("player.forward_n", "Forward {n} seconds")).replace("{n}", COMANDI.salto);
const segnoSalto = (verso) => (verso < 0 ? PIC.indietro : PIC.avanti).replace(/(<\/g>).*(<\/svg>)/, `$1<text x="12" y="15.3" text-anchor="middle" font-size="8.500" font-weight="700" fill="currentColor">${COMANDI.salto}</text>$2`);
let PLAYER = null, HLS_SCRIPT = null, GENERAZIONE_PLAYER = 0, CHIUSURA_PLAYER = null;
// App Android di MyCinema: espone luminosità e volume veri, schermo acceso, schermo intero e PiP del telefono.
const ANDROID = (typeof window !== "undefined" && window.MyCinemaAndroid) || null;
window.mycinemaComando = (cmd) => { if (PLAYER && !PLAYER.chiuso && PLAYER.comando) PLAYER.comando(String(cmd)); };
const android = (nome, ...arg) => { try { return ANDROID && typeof ANDROID[nome] === "function" ? ANDROID[nome](...arg) : undefined; } catch (e) { return undefined; } };
// icone del player (SVG, nitide a ogni dimensione)
const PIC = {
  play: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13a1 1 0 0 0 1.5.86l10.4-6.5a1 1 0 0 0 0-1.72L9.5 4.64A1 1 0 0 0 8 5.5z" fill="currentColor"/></svg>',
  pausa: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="6.5" y="5" width="4" height="14" rx="1.2" fill="currentColor"/><rect x="13.5" y="5" width="4" height="14" rx="1.2" fill="currentColor"/></svg>',
  indietro: '<svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/></g><path d="M8.6 10.1 9.8 9.3v6.1" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/><ellipse cx="14.2" cy="12.35" rx="1.75" ry="3.05" fill="none" stroke="currentColor" stroke-width="1.7"/></svg>',
  avanti: '<svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/></g><path d="M8.6 10.1 9.8 9.3v6.1" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/><ellipse cx="14.2" cy="12.35" rx="1.75" ry="3.05" fill="none" stroke="currentColor" stroke-width="1.7"/></svg>',
  tracce: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3.5 5.5h17v13h-17zM7 11h4M13.5 11h3.5M7 14.8h7M16.5 14.8h.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  ingranaggio: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 15.2a3.2 3.2 0 1 0 0-6.4 3.2 3.2 0 0 0 0 6.4z" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M19.4 13.5a7.6 7.6 0 0 0 0-3l2-1.6-2-3.4-2.4 1a7.5 7.5 0 0 0-2.6-1.5L14 2.5h-4l-.4 2.5A7.5 7.5 0 0 0 7 6.5l-2.4-1-2 3.4 2 1.6a7.6 7.6 0 0 0 0 3l-2 1.6 2 3.4 2.4-1a7.5 7.5 0 0 0 2.6 1.5l.4 2.5h4l.4-2.5a7.5 7.5 0 0 0 2.6-1.5l2.4 1 2-3.4z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/></svg>',
  schermo: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9V5a1 1 0 0 1 1-1h4M15 4h4a1 1 0 0 1 1 1v4M20 15v4a1 1 0 0 1-1 1h-4M9 20H5a1 1 0 0 1-1-1v-4" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
  chiudi: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>',
  successivo: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6.5v11a1 1 0 0 0 1.5.85l8.2-5.5a1 1 0 0 0 0-1.7L7.5 5.65A1 1 0 0 0 6 6.5z" fill="currentColor"/><rect x="16.5" y="5.5" width="2.5" height="13" rx="1" fill="currentColor"/></svg>',
  tv: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5" width="18" height="12" rx="2" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M8 20h8" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>',
  lucchetto: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="5" y="10.5" width="14" height="10" rx="2.2" fill="none" stroke="currentColor" stroke-width="1.9"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/></svg>',
  aperto: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="5" y="10.5" width="14" height="10" rx="2.2" fill="none" stroke="currentColor" stroke-width="1.9"/><path d="M8 10.5V8a4 4 0 0 1 7.6-1.7" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/></svg>',
  riduci: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 9l7 7 7-7" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  rotazione: '<svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="8" y="3" width="8" height="14" rx="1.6"/><path d="M3.5 13.5a8.5 8.5 0 0 0 6 7"/><path d="M7.2 21.2 9.5 20.5 8.8 18.2"/><path d="M20.5 10.5a8.5 8.5 0 0 0-6-7"/><path d="M16.8 2.8 14.5 3.5l.7 2.3"/></g></svg>',
  rotazioneBloccata: '<svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="7" width="14" height="9" rx="1.6"/><rect x="15.5" y="15" width="6" height="5" rx="1"/><path d="M16.8 15v-1.4a1.7 1.7 0 0 1 3.4 0V15"/></g></svg>',
  pip: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="2.5" y="4.5" width="19" height="15" rx="2" fill="none" stroke="currentColor" stroke-width="1.8"/><rect x="12" y="11.5" width="7" height="5.5" rx="1" fill="currentColor"/></svg>',
  sole: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4" fill="none" stroke="currentColor" stroke-width="1.9"/><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M5.3 18.7l1.6-1.6M17.1 6.9l1.6-1.6" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/></svg>',
  volume: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z" fill="currentColor"/><path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/></svg>',
};
// Formato immagine: solo come il video viene disegnato su questo dispositivo, il file non cambia.
// Percentuali da tagliare sopra/sotto e ai lati perché l'immagine cresca di z partendo da quella intera.
function ritaglioZoom(larghezza, altezza, spazioL, spazioA, z) {
  if (!(larghezza > 0 && altezza > 0 && spazioL > 0 && spazioA > 0)) return [0, 0];
  const scala = Math.min(spazioL / larghezza, spazioA / altezza) * z;
  const taglio = (spazio, misura) => Math.max(0, (1 - spazio / (misura * scala)) / 2) * 100;
  return [taglio(spazioA, altezza), taglio(spazioL, larghezza)];
}
// Dove finisce ogni punto dello schermo (da -1 a 1) dentro il video: scala lineare, e curva per l'allungamento graduale.
function vistaFormato(tipo, larghezza, altezza, spazioL, spazioA, zoom = 1, centro = 1) {
  if (!(larghezza > 0 && altezza > 0 && spazioL > 0 && spazioA > 0)) return { scala: [1, 1], curva: [1, 1] };
  const s = Math.min(spazioL / larghezza, spazioA / altezza);
  const parte = [larghezza * s / spazioL, altezza * s / spazioA], minima = Math.min(...parte);   // quanto schermo copre intera
  if (tipo === "graduale") return { scala: [1, 1], curva: parte.map((p) => Math.min(1.7, 1 + (1 / p - 1) * centro)) };
  const scala = tipo === "allunga" ? [1, 1] : parte.map((p) => tipo === "riempi" ? minima / p : 1 / (p * (tipo === "zoom" ? zoom : 1)));
  return { scala, curva: [1, 1] };
}
// Ridisegna il video con la scheda grafica: ingrandimento più pulito, nitidezza che si adatta al contrasto, allungamento
// graduale. Nessun file cambia e il server non lavora di più. Se la scheda non ce la fa si torna al video normale.
const SHADER_VIDEO = `#version 300 es
precision highp float;
in vec2 p; out vec4 colore;
uniform sampler2D video; uniform vec2 misura, scala, curva; uniform float nitidezza;
vec3 ingrandito(vec2 uv) {   // Catmull-Rom con 9 letture
  vec2 q = uv * misura, c = floor(q - .5) + .5, f = q - c;
  vec2 w0 = f * (-.5 + f * (1. - .5 * f)), w1 = 1. + f * f * (-2.5 + 1.5 * f), w2 = f * (.5 + f * (2. - 1.5 * f)), w3 = f * f * (-.5 + .5 * f);
  vec2 w12 = w1 + w2, a = (c - 1.) / misura, b = (c + w2 / w12) / misura, d = (c + 2.) / misura;
  vec3 r = texture(video, vec2(a.x, a.y)).rgb * w0.x * w0.y + texture(video, vec2(b.x, a.y)).rgb * w12.x * w0.y + texture(video, vec2(d.x, a.y)).rgb * w3.x * w0.y
    + texture(video, vec2(a.x, b.y)).rgb * w0.x * w12.y + texture(video, b).rgb * w12.x * w12.y + texture(video, vec2(d.x, b.y)).rgb * w3.x * w12.y
    + texture(video, vec2(a.x, d.y)).rgb * w0.x * w3.y + texture(video, vec2(b.x, d.y)).rgb * w12.x * w3.y + texture(video, d).rgb * w3.x * w3.y;
  return clamp(r, 0., 1.);
}
void main() {
  vec2 s = p * scala; s = curva * s + (1. - curva) * s * abs(s);
  if (max(abs(s.x), abs(s.y)) > 1.) { colore = vec4(0., 0., 0., 1.); return; }
  vec2 uv = vec2(s.x, -s.y) * .5 + .5, t = 1. / misura;
  vec3 c = ingrandito(uv);
  if (nitidezza > 0.) {
    vec3 n = texture(video, uv - vec2(0., t.y)).rgb, g = texture(video, uv + vec2(0., t.y)).rgb;
    vec3 o = texture(video, uv - vec2(t.x, 0.)).rgb, e = texture(video, uv + vec2(t.x, 0.)).rgb;
    vec3 basso = min(c, min(min(n, g), min(o, e))), alto = max(c, max(max(n, g), max(o, e)));
    // dove il contrasto è già forte aggiungo poco: niente aloni attorno ai bordi e ai volti
    vec3 peso = -sqrt(clamp(min(basso, 1. - alto) / max(alto, .001), 0., 1.)) * nitidezza;
    c = clamp((c + (n + g + o + e) * peso) / (1. + 4. * peso), 0., 1.);
  }
  colore = vec4(c, 1.);
}`;
function creaMotoreVideo(video, seFallisce, suMisura) {
  const canvas = document.createElement("canvas"), testo = document.createElement("div");
  canvas.className = "player-tela"; testo.className = "player-sottotitoli-tela"; testo.setAttribute("aria-hidden", "true");
  canvas.hidden = true;
  const gl = canvas.getContext("webgl2", { alpha: false, antialias: false, depth: false, powerPreference: "high-performance" });
  if (!gl) return null;
  const programma = gl.createProgram();
  for (const [tipo, codice] of [[gl.VERTEX_SHADER, `#version 300 es
out vec2 p; void main() { p = vec2(gl_VertexID == 1 ? 3. : -1., gl_VertexID == 2 ? 3. : -1.); gl_Position = vec4(p, 0., 1.); }`], [gl.FRAGMENT_SHADER, SHADER_VIDEO]]) {
    const parte = gl.createShader(tipo);
    gl.shaderSource(parte, codice); gl.compileShader(parte); gl.attachShader(programma, parte);
  }
  gl.linkProgram(programma);
  if (!gl.getProgramParameter(programma, gl.LINK_STATUS)) return null;
  gl.useProgram(programma);
  gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
  for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
  const dove = Object.fromEntries(["misura", "scala", "curva", "nitidezza"].map((n) => [n, gl.getUniformLocation(programma, n)]));
  let opzioni = {}, richiesta = 0, vivo = true, presentati = 0, contati = 0, persi = 0, lente = 0, righe = "";
  const ascolti = new AbortController(), opz = { signal: ascolti.signal };
  const ferma = () => {
    if (!vivo) return;
    vivo = false;
    ascolti.abort();
    video.cancelVideoFrameCallback(richiesta);
    canvas.remove(); testo.remove();
    for (const t of video.textTracks) if (t.mode === "hidden") t.mode = "showing";
    gl.getExtension("WEBGL_lose_context")?.loseContext();
  };
  const rinuncia = () => { ferma(); seFallisce(); };
  // La tela copre i sottotitoli del browser: li riscrivo sopra.
  const scriviSottotitoli = () => {
    if (!vivo) return;
    const attivi = [];
    for (const t of video.textTracks) {
      if (t.mode === "showing") t.mode = "hidden";
      if (t.mode === "hidden") attivi.push(...(t.activeCues || []));
    }
    const nuove = attivi.map((c) => c.text).join("\n");
    if (nuove === righe) return;
    righe = nuove;
    testo.replaceChildren(...attivi.map((c) => { const r = document.createElement("div"), s = document.createElement("span"); s.append(c.getCueAsHTML()); r.append(s); return r; }));
  };
  const disegna = () => {
    if (!vivo || video.readyState < 2 || !video.videoWidth || !video.clientWidth) return;
    const densita = Math.min(window.devicePixelRatio || 1, 3840 / video.clientWidth);
    const l = Math.round(video.clientWidth * densita), a = Math.round(video.clientHeight * densita);
    if (canvas.width !== l || canvas.height !== a) { canvas.width = l; canvas.height = a; }
    for (const el of [canvas, testo]) Object.assign(el.style, { left: video.offsetLeft + "px", top: video.offsetTop + "px", width: video.clientWidth + "px", height: video.clientHeight + "px" });
    testo.style.fontSize = Math.max(12, video.clientHeight * .05) + "px";
    const v = vistaFormato(opzioni.tipo, video.videoWidth, video.videoHeight, video.clientWidth, video.clientHeight, opzioni.zoom, opzioni.centro);
    try { gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, video); } catch (e) { return rinuncia(); }
    gl.viewport(0, 0, l, a);
    gl.uniform2f(dove.misura, video.videoWidth, video.videoHeight);
    gl.uniform2f(dove.scala, ...v.scala); gl.uniform2f(dove.curva, ...v.curva);
    gl.uniform1f(dove.nitidezza, opzioni.nitidezza);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    canvas.hidden = false;
    suMisura();
    scriviSottotitoli();
  };
  const fotogramma = (_ora, dati) => {
    if (!vivo) return;
    richiesta = video.requestVideoFrameCallback(fotogramma);
    // Più di un fotogramma su quattro saltato per due gruppi di fila: la scheda non sta al passo.
    if (presentati && dati.presentedFrames - presentati > 1) persi++;
    presentati = dati.presentedFrames;
    if (++contati === 150) {
      lente = persi > 37 ? lente + 1 : 0;
      contati = persi = 0;
      if (lente >= 2) return rinuncia();
    }
    disegna();
  };
  canvas.addEventListener("webglcontextlost", () => { if (vivo) rinuncia(); }, opz);
  video.addEventListener("emptied", () => { canvas.hidden = true; }, opz);
  for (const ev of ["addtrack", "removetrack", "change"]) video.textTracks.addEventListener(ev, scriviSottotitoli, opz);
  video.after(canvas, testo);
  richiesta = video.requestVideoFrameCallback(fotogramma);
  return { ferma, disegna, imposta: (o) => { opzioni = o; disegna(); } };
}
function collegaFormato(root, video) {
  const scelta = $("[data-player-formato]", root), zoom = $("[data-player-zoom]", root), centro = $("[data-player-centro]", root);
  const nitido = $("[data-player-nitidezza]", root), stato = $("[data-player-immagine]", root);
  const conZoom = window.CSS?.supports?.("object-view-box", "inset(1% 1%)") === true;   // Safari non lo sa fare
  const conMotore = Boolean(window.WebGL2RenderingContext && video.requestVideoFrameCallback);
  if (!conZoom) $('option[value="zoom"]', scelta).remove();
  if (!conMotore) { $('option[value="graduale"]', scelta).remove(); $("[data-player-nitidezza-wrap]", root).remove(); }
  try {
    const salvato = JSON.parse(localStorage.getItem("mycinema-formato") || "{}");
    for (const [campo, v] of [[scelta, salvato.tipo], [nitido, salvato.nitidezza]]) if ([...campo.options].some((o) => o.value === v)) campo.value = v;
    if (salvato.zoom >= 100 && salvato.zoom <= 200) zoom.value = salvato.zoom;
    if (salvato.centro >= 0 && salvato.centro <= 100) centro.value = salvato.centro;
  } catch (e) { /* resta l'originale */ }
  let motore = null;
  const mostraStato = () => {
    const w = video.videoWidth, h = video.videoHeight;
    stato.hidden = !w;
    if (!w) return;
    const densita = window.devicePixelRatio || 1, l = video.clientWidth, a = video.clientHeight;
    const s = Math.min(l / w, a / h), bande = scelta.value === "originale";   // le bande nere non sono immagine
    const testo = `${w}×${h} → ${Math.round((bande ? w * s : l) * densita)}×${Math.round((bande ? h * s : a) * densita)} · `
      + (motore ? tr("player.engine_mycinema", "drawn by CineFresh on the graphics card") : tr("player.engine_browser", "standard drawing"));
    if (stato.textContent !== testo) stato.textContent = testo;
  };
  const nonRegge = () => {
    motore = null;
    nitido.value = "0";
    if (scelta.value === "graduale") scelta.value = "originale";
    applica();
    avviso(tr("player.engine_off", "Picture processing turned off: this device cannot keep up"), "errore");
  };
  const applica = () => {
    if (!video.isConnected) { motore?.ferma(); motore = null; return; }
    $("[data-player-zoom-wrap]", root).hidden = scelta.value !== "zoom";
    $("[data-player-centro-wrap]", root).hidden = scelta.value !== "graduale";
    $("[data-player-zoom-valore]", root).textContent = zoom.value + "%";
    $("[data-player-centro-valore]", root).textContent = centro.value + "%";
    video.style.objectFit = { riempi: "cover", allunga: "fill" }[scelta.value] || "";
    if (conZoom) {
      const [sopra, lato] = scelta.value === "zoom"
        ? ritaglioZoom(video.videoWidth, video.videoHeight, video.clientWidth, video.clientHeight, zoom.value / 100) : [0, 0];
      video.style.setProperty("object-view-box", sopra || lato ? `inset(${sopra.toFixed(3)}% ${lato.toFixed(3)}%)` : "none");
    }
    if (conMotore && (scelta.value === "graduale" || Number(nitido.value) > 0)) {
      if (!motore) {
        motore = creaMotoreVideo(video, nonRegge, mostraStato);
        if (!motore) return nonRegge();
      }
      motore.imposta({ tipo: scelta.value, zoom: zoom.value / 100, centro: centro.value / 100, nitidezza: Number(nitido.value) });
    } else { motore?.ferma(); motore = null; }
    if (!motore) mostraStato();
  };
  const cambia = () => {
    applica();
    try { localStorage.setItem("mycinema-formato", JSON.stringify({ tipo: scelta.value, zoom: Number(zoom.value), centro: Number(centro.value), nitidezza: nitido.value })); } catch (e) { /* vale per ora */ }
  };
  for (const campo of [scelta, nitido]) campo.addEventListener("change", cambia);
  for (const campo of [zoom, centro]) campo.addEventListener("input", cambia);
  for (const ev of ["loadedmetadata", "resize"]) video.addEventListener(ev, applica);
  if (window.ResizeObserver) new ResizeObserver(applica).observe(video);
  applica();
}
// «Italian - AAC - Stereo - Default» diventa «Italiano · AAC · Stereo»: nei file la lingua è scritta in inglese.
function chiavePreferenzaSub(dati) {
  return dati.serie ? "mycinema-tracce-" + dati.serie : dati.film ? "mycinema-film-tracce" : null;
}
function descriviSub(t) {
  return t ? { lingua: t.lingua || "", nome: t.nome || "", forzati: !!t.forzati, disegna: !!(t.disegna || t.immagine) } : null;
}
function trovaPreferenzaSub(elenco, pref) {
  if (!pref || pref === "off") return null;
  const compatibili = elenco.filter(t => (pref.forzati === undefined || !!t.forzati === pref.forzati) && (pref.disegna || !t.disegna));
  return compatibili.find(t => (t.lingua || "") === pref.lingua && (t.nome || "") === pref.nome)
    || compatibili.find(t => pref.lingua && (t.lingua || "") === pref.lingua) || null;
}
function nomeTraccia(t) {
  let lingua = "";
  try { lingua = t.lingua && t.lingua !== "und" ? new Intl.DisplayNames([LINGUA_WEB], { type: "language", fallback: "none" }).of(t.lingua) || "" : ""; } catch (e) { /* codice sconosciuto */ }
  if (!lingua) return t.nome + (t.lingua ? " · " + t.lingua : "");
  let inglese = "";
  try { inglese = new Intl.DisplayNames(["en"], { type: "language" }).of(t.lingua) || ""; } catch (e) { /* basta la lingua */ }
  const uguali = [lingua, inglese, t.lingua].map((x) => x.toLowerCase());
  const parti = String(t.nome || "").split(" - ").map((x) => x.trim())
    .filter((x) => x && !uguali.includes(x.toLowerCase()) && !/^(default|predefinito)$/i.test(x));
  return [lingua[0].toUpperCase() + lingua.slice(1), ...parti].join(" · ");
}
// Le battute di un file WebVTT: [inizio, fine, testo], in secondi.
function battuteVtt(testo) {
  const secondi = (t) => t.split(":").reduce((n, x) => n * 60 + parseFloat(x), 0);
  return testo.replace(/\r/g, "").split(/\n\n+/).map((b) => /((?:\d+:)?\d+:\d+\.\d+)\s*-->\s*((?:\d+:)?\d+:\d+\.\d+)[^\n]*\n([\s\S]+)/.exec(b))
    .filter(Boolean).map((m) => [secondi(m[1]), secondi(m[2]), m[3].trim()]);
}
function caricaHlsLocale() {
  if (window.Hls) return Promise.resolve(window.Hls);
  if (HLS_SCRIPT) return HLS_SCRIPT;
  HLS_SCRIPT = new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = "/vendor/hls.min.js";
    script.async = true;
    script.onload = () => window.Hls ? resolve(window.Hls) : reject(new Error("Lettore HLS non disponibile"));
    script.onerror = () => reject(new Error("Lettore HLS non disponibile"));
    document.head.appendChild(script);
  });
  return HLS_SCRIPT;
}
function messaggioPlayerErrore(testo) {
  const box = PLAYER?.root?.querySelector("#player-errore") || $("#player-errore");
  if (!box) return;
  const root = box.closest(".player-web");
  if (root) {
    root.classList.add("in-errore");
    root.classList.remove("in-caricamento");
    if (PLAYER && PLAYER.root === root && PLAYER.nascondiProssimo) PLAYER.nascondiProssimo();
  }
  box.hidden = false;
  box.querySelector("[data-player-messaggio]").textContent = testo;
}
async function chiudiSessionePlayer(sid, beacon = false, pos = null, conferma = false, attendi = false, sequenza = null) {
  if (!sid) return;
  // la posizione aggiorna «Riprendi» su TV e telefono e segna visto a fine episodio
  const conPos = Number.isFinite(pos) && pos >= 0 ? "&pos=" + pos.toFixed(1) : "";
  const url = conChiave("/api/video/chiudi?sid=" + encodeURIComponent(sid) + conPos
    + (conferma ? "&conferma=1" : attendi ? "&attendi=1" : "")
    + (Number.isSafeInteger(sequenza) ? "&seq=" + sequenza : ""));
  if (beacon && navigator.sendBeacon) {
    try { if (navigator.sendBeacon(url, new Blob([], { type: "application/octet-stream" }))) return; } catch (e) { /* fallback */ }
  }
  try {
    const risposta = await fetch(url, { method: "POST", keepalive: true });
    if (risposta.ok && (conferma || attendi)) {
      const esito = await risposta.json();
      return conferma ? esito.aggiornata === true : esito.terminata === true;
    }
  } catch (e) { /* la sessione scade comunque */ }
  return false;
}
// Acquisisce la posizione prima che pause/load/destroy modifichino il video.
function posizioneFinalePlayer(stato) {
  if (!stato.riproduzioneIniziata) return null;
  const video = stato.video;
  const attuale = Number(stato.offset) + Number(video.currentTime);
  if (!stato.inSeek && !video.seeking && video.currentSrc && video.readyState >= 1 && Number.isFinite(attuale) && attuale >= 0) return attuale;
  const salvata = Number(stato.posizione);
  return Number.isFinite(salvata) && salvata >= 0 ? salvata : null;
}
function posizioneAvvioPlayer(posizione, info) {
  return Number.isFinite(posizione) && posizione >= 0 ? posizione : (Number(info.posizione_secondi) || 0);
}
// Lato lungo dello schermo in punti veri: oltre questa misura il PC non deve convertire.
// «auto», «originale» o i Mbit/s scelti a mano in questo browser: la scelta a mano vince sempre.
function qualitaVideo() { try { const q = localStorage.getItem("mycinema-player-qualita"); return ["originale", "12", "5", "2"].includes(q) ? q : "auto"; } catch (e) { return "auto"; } }
function larghezzaSchermo() {
  return Math.round(Math.max(screen.width, screen.height) * (window.devicePixelRatio || 1)) || 0;
}
// Un flusso convertito può avere la timeline completa del titolo oppure partire già dal punto di ripresa.
function flussoRelativo(da, durataFlusso, durataTitolo) {
  return da > 0 && durataTitolo > 0 && Number.isFinite(durataFlusso) &&
    Math.abs(durataFlusso - (durataTitolo - da)) < Math.abs(durataFlusso - durataTitolo);
}
function prossimaSequenzaPlayer(stato) {
  stato.sequenzaPosizione = (stato.sequenzaPosizione || 0) + 1;
  return stato.sequenzaPosizione;
}
async function chiudiFlussoPlayer(stato, sid = null, posizione = null, conferma = false) {
  const coda = stato.chiusureInAttesa ||= [];
  const esistente = sid && coda.find(p => p.sid === sid);
  if (esistente) {
    esistente.conferma ||= conferma;
  } else if (sid) {
    coda.push({ sid, posizione, conferma, sequenza: prossimaSequenzaPlayer(stato) });
  }
  if (!coda.length) return { terminata: true, aggiornata: false };
  if (!stato.promessaChiusura) {
    const promessa = (async () => {
      let aggiornata = false;
      while (coda.length) {
        const p = coda[0];
        // Il retry ripete lo stesso snapshot: un numero nuovo renderebbe attuale
        // una posizione vecchia. La barriera del server attende anche SID rimossi.
        const richiediConferma = p.conferma;
        p.conferma = false;
        const confermata = richiediConferma && await chiudiSessionePlayer(p.sid, false, p.posizione, true, false, p.sequenza);
        const terminata = confermata || await chiudiSessionePlayer(p.sid, false, p.posizione, false, true, p.sequenza);
        if (!terminata) return { terminata: false, aggiornata };
        aggiornata ||= confermata;
        coda.shift();
      }
      return { terminata: true, aggiornata };
    })().finally(() => {
      if (stato.promessaChiusura === promessa) stato.promessaChiusura = null;
    });
    stato.promessaChiusura = promessa;
  }
  const esito = await stato.promessaChiusura;
  // Un'altra chiusura può essere stata accodata nel microtask di completamento.
  if (esito.terminata && coda.length) return chiudiFlussoPlayer(stato);
  return esito;
}
async function attendiChiusuraPlayer() {
  while (CHIUSURA_PLAYER) {
    const pendente = CHIUSURA_PLAYER;
    await pendente.promessa;
    if (pendente.stato.chiusureInAttesa?.length) {
      const esito = await chiudiFlussoPlayer(pendente.stato);
      if (!esito.terminata) return false;
    }
    if (CHIUSURA_PLAYER === pendente) CHIUSURA_PLAYER = null;
  }
  return true;
}
function destinazioneSeekPlayer(stato, assoluto, verificaBuffer = false) {
  if (!Number.isFinite(assoluto)) return null;
  const video = stato.video, offset = stato.offset || 0;
  const durata = Number(stato.info?.durata_secondi) || (Number.isFinite(video.duration) ? offset + video.duration : Infinity);
  const posizione = Math.max(0, Math.min(durata, assoluto));
  const relativo = posizione - offset;
  let riavvia = stato.info?.modalita === "conversione" && (relativo < 0 || (Number.isFinite(video.duration) && relativo > video.duration));
  if (!riavvia && verificaBuffer && stato.info?.modalita === "conversione" && relativo !== video.duration && video.buffered) {
    // Fuori dai segmenti già caricati chiediamo un nuovo flusso al PC dal punto assoluto.
    // Un vecchio URL HLS può non avere più disponibili i segmenti richiesti dal seek.
    const buffer = video.buffered;
    riavvia = true;
    for (let i = 0; i < buffer.length; i++) {
      if (relativo >= buffer.start(i) && relativo < buffer.end(i)) {
        riavvia = false;
        break;
      }
    }
  }
  return { posizione, relativo: Math.max(0, Math.min(video.duration || Infinity, relativo)), riavvia };
}
async function passaEpisodioPlayer(stato, prossimo, sgancia, avvia) {
  if (stato.chiuso || stato.cambioEpisodio || stato.riprovaInCorso || !stato.sid) return;
  stato.cambioEpisodio = true;
  const sid = stato.sid, posizione = posizioneFinalePlayer(stato);
  stato.sid = null;
  stato.posizioneInAttesa = posizione;
  stato.riproduzioneIniziata = false;
  if (stato.ping) { clearInterval(stato.ping); stato.ping = null; }
  try {
    sgancia();
    const esito = await chiudiFlussoPlayer(stato, sid, posizione);
    if (stato.chiuso || PLAYER !== stato) return;
    if (!esito.terminata) return messaggioPlayerErrore(tr("player.closing_previous", "The previous session is still closing. Retry in a moment."));
    stato.posizione = 0;
    stato.riproduzioneIniziata = false;
    stato.seekRimandato = stato.saltoScelto = null;
    stato.offset = 0;
    stato.info = null;
    stato.prossimo = null;
    stato.dati.st = prossimo.st;
    stato.dati.ep = prossimo.ep;
    stato.audio = null; stato.audioEsplicito = false;
    await avvia(0);
  } finally { stato.cambioEpisodio = false; }
}
// Only user interaction retries an unavailable thumbnail index, with one request in flight per video.
async function richiediIndiceAnteprime(stato, chi, carica, ora = Date.now) {
  if (stato.chiuso) return false;
  if (stato.anteprime?.chi !== chi) stato.anteprime = { chi, d: null, attesa: false, riprovaDa: 0 };
  const a = stato.anteprime;
  if (a.d || a.attesa || ora() < a.riprovaDa) return false;
  a.attesa = true;
  try {
    const d = await carica(chi);
    if (!stato.chiuso && stato.anteprime === a && d?.fogli) { a.d = d; return true; }
  } catch (_) { /* seek remains available without thumbnail images */ }
  finally { a.attesa = false; a.riprovaDa = ora() + 15000; }
  return false;
}
async function apriPlayer(dati, nome, riprendi = 0, anteprima = false) {
  // il titolo ha stagione ed episodio fin dal primo istante (anche col «Prossimo episodio»), non solo a video avviato
  if (dati && dati.serie && dati.st && dati.ep) {
    const base = String(nome || "").replace(/\s*·?\s*S\d+E\d+.*$/i, "").trim();
    if (base) nome = base + " · " + sxey(dati.st, dati.ep);
  }
  Ascolto.avvia();
  const daCapo = riprendi === "inizio";
  if (daCapo) riprendi = 0;
  annullaVisto(chiaveVisione(dati || {}));
  const generazione = ++GENERAZIONE_PLAYER;
  if (PLAYER) await chiudiPlayer(false);
  if (!await attendiChiusuraPlayer()) return avviso(tr("player.closing_previous", "The previous session is still closing. Retry in a moment."), "errore");
  if (generazione !== GENERAZIONE_PLAYER) return;
  const root = document.createElement("section");
  root.id = "player-web";
  root.className = "player-web in-caricamento";
  if (!TELEFONO || matchMedia("(min-width: 641px) and (pointer: fine)").matches) root.classList.add("player-pc");
  root.setAttribute("role", "dialog");
  root.setAttribute("aria-modal", "true");
  root.setAttribute("aria-label", tr("player.title", "Video player"));
  root.innerHTML = `
    <button type="button" class="player-chiudi" aria-label="${tr("player.close", "Close player")}" title="${tr("player.close_short", "Close")}">${PIC.chiudi}</button>
    <button type="button" class="player-riduci" data-azione="mini" aria-label="${tr("player.minimize_detail", "Minimize video and keep using CineFresh")}" title="${tr("player.minimize", "Minimize")}">${PIC.riduci}</button>
    <div class="player-titolo">${esc(nome || tr("player.playback", "Playback"))}</div>
    <div class="player-palco"><video class="player-video" playsinline controlslist="nodownload" poster="data:image/gif;base64,R0lGODdhAQABAIEAAAAAAAAAAAAAAAAAACwAAAAAAQABAAAIBAABBAQAOw=="></video>
      <div class="player-centro">
        <button type="button" data-azione="indietro" aria-label="${nomeSalto(-1)}">${segnoSalto(-1)}</button>
        <button type="button" data-azione="play" class="player-centro-play" aria-label="${tr("player.pause", "Pause")}">${PIC.pausa}</button>
        <button type="button" data-azione="avanti" aria-label="${nomeSalto(1)}">${segnoSalto(1)}</button>
      </div>
      <div class="player-offerte">
        <button type="button" class="player-salta" hidden data-salta></button>
        <div class="player-prossimo" hidden role="status"><span data-prossimo-testo></span><span class="player-prossimo-azioni">
          <button type="button" class="bp primario" data-prossimo-vai>${tr("player.watch_now", "Watch now")}</button>
          <button type="button" class="bp" data-prossimo-annulla>${tr("player.cancel", "Cancel")}</button>
        </span></div>
      </div>
      <div id="player-errore" class="player-errore" hidden><p data-player-messaggio></p><button type="button" class="bp primario" data-player-riprova>${tr("player.retry", "Retry")}</button></div>
    </div>
    <div class="player-comandi">
      <button type="button" data-azione="play" aria-label="${tr("player.pause", "Pause")}">${PIC.pausa}</button>
      <button type="button" data-azione="indietro" aria-label="${nomeSalto(-1)}">${segnoSalto(-1)}</button>
      <input type="range" min="0" max="1000" value="0" step="1" data-azione="barra" aria-label="${tr("player.position", "Video position")}">
      <button type="button" data-azione="avanti" aria-label="${nomeSalto(1)}">${segnoSalto(1)}</button>
      <span data-player-tempo>${tr("player.loading", "Loading…")}</span>
      <div class="player-strumenti">
        <label class="player-volume"><span>${tr("player.volume", "Volume")}</span>${PIC.volume} <input type="range" min="0" max="1" step="0.05" value="1" data-azione="volume" aria-label="${tr("player.volume", "Volume")}"></label>
        <button type="button" data-azione="tracce" data-nome="${tr("player.tracks", "Audio and subtitles")}" aria-label="${tr("player.tracks", "Audio and subtitles")}" aria-haspopup="true" aria-expanded="false">${PIC.tracce}</button>
        <button type="button" data-azione="ingranaggio" data-nome="${tr("menu.impostazioni", "Impostazioni")}" aria-label="${tr("player.settings", "Audio, subtitles and more")}" aria-haspopup="true" aria-expanded="false">${PIC.ingranaggio}</button>
        <button type="button" data-azione="blocca" aria-label="${tr("player.lock_touches", "Lock touch controls")}">${PIC.lucchetto}</button>
        <button type="button" data-azione="pip" data-nome="${tr("player.pip_short", "Mini window")}" aria-label="${tr("player.pip", "Picture in Picture (PiP)")}" hidden>${PIC.pip}</button>
        <button type="button" data-azione="rotazione" aria-label="${tr("player.rotation_locked", "Rotation: locked to landscape")}" aria-pressed="true">${PIC.rotazioneBloccata}</button>
        <button type="button" data-azione="schermo" data-nome="${tr("player.fullscreen", "Full screen")}" aria-label="${tr("player.fullscreen", "Full screen")}">${PIC.schermo}</button>
        <button type="button" data-azione="successivo" hidden>${PIC.successivo}<span>${tr("player.next_episode", "Next episode")}</span></button>
      </div>
    </div>
    <div class="player-pannello" hidden role="dialog" aria-label="${tr("player.settings", "Audio, subtitles and more")}">
      <label class="player-traccia" data-player-audio-wrap hidden>${tr("player.audio", "Audio")} <select data-player-audio aria-label="${tr("player.audio_track", "Audio track")}"></select></label>
      <label class="player-traccia" data-player-sottotitoli-wrap hidden>${tr("player.subtitles", "Subtitles")} <select data-player-sottotitoli aria-label="${tr("player.subtitles", "Subtitles")}"></select></label>
      <div class="player-traccia player-sub-scelte" data-player-sub-scelte hidden>
        <div class="player-sub-riga"><span>${tr("player.sub_size")}</span><span class="segmenti" role="group" aria-label="${tr("player.sub_size")}">${["small", "normal", "large"].map((x, i) => `<button type="button" data-sub-misura="${i}">${tr("player.sub_" + x)}</button>`).join("")}</span></div>
        <div class="player-sub-riga"><span>${tr("player.sub_sync")} <b data-sub-scarto aria-live="polite"></b></span><span class="player-sub-tasti"><button type="button" class="bp piccolo" data-sub-sposta="-0.5">${tr("player.sub_earlier")}</button><button type="button" class="bp piccolo" data-sub-sposta="0.5">${tr("player.sub_later")}</button></span></div>
      </div>
      <p class="player-niente" data-player-niente="audio">${tr("player.one_audio", "This video has only one language.")}</p>
      <p class="player-niente" data-player-niente="sottotitoli">${tr("player.no_subtitles", "This video has no subtitles.")}</p>
      <label class="player-traccia player-interruttore"><input type="checkbox" data-player-salta-auto> ${tr("player.auto_skip", "Skip intros automatically")}</label>
      <label class="player-traccia">${tr("player.quality", "Quality")} <select data-player-qualita><option value="auto">${tr("player.quality_auto", "Automatic (follows the network)")}</option><option value="originale">${tr("player.quality_original", "Maximum (original file)")}</option><option value="12">${tr("player.quality_high", "High (1080p)")}</option><option value="5">${tr("player.quality_medium", "Medium (720p)")}</option><option value="2">${tr("player.quality_low", "Low (480p)")}</option></select></label>
      <label class="player-traccia">${tr("player.speed", "Speed")} <select data-player-velocita aria-label="${tr("player.speed_label", "Playback speed")}"><option value="0.75">0.75×</option><option value="1" selected>${tr("player.speed_normal", "Normal")}</option><option value="1.25">1.25×</option><option value="1.5">1.5×</option></select></label>
      <label class="player-traccia">${tr("player.picture", "Picture format")} <select data-player-formato><option value="originale">${tr("player.picture_original", "Original")}</option><option value="riempi">${tr("player.picture_fill", "Fill, cropping the edges")}</option><option value="allunga">${tr("player.picture_stretch", "Stretch to fill")}</option><option value="graduale">${tr("player.picture_gradual", "Stretch the edges only")}</option><option value="zoom">${tr("player.picture_zoom", "Manual zoom")}</option></select></label>
      <label class="player-traccia" data-player-zoom-wrap hidden><span>${tr("player.picture_zoom", "Manual zoom")} <b data-player-zoom-valore></b></span> <input type="range" min="100" max="200" step="5" value="115" data-player-zoom></label>
      <label class="player-traccia" data-player-centro-wrap hidden><span>${tr("player.picture_center", "Protect the center")} <b data-player-centro-valore></b></span> <input type="range" min="0" max="100" step="10" value="100" data-player-centro></label>
      <label class="player-traccia" data-player-nitidezza-wrap>${tr("player.sharpness", "Sharpness")} <select data-player-nitidezza><option value="0">${tr("player.sharpness_off", "Off")}</option><option value="0.08">${tr("player.sharpness_light", "Light")}</option><option value="0.14">${tr("player.sharpness_medium", "Medium")}</option><option value="0.19">${tr("player.sharpness_strong", "Strong")}</option></select></label>
      <p class="player-immagine" data-player-immagine hidden></p>
      <button type="button" class="player-pannello-voce" data-azione="guarda-tv">${PIC.tv}<span>${tr("player.watch_tv", "Watch on another device…")}</span></button>
    </div>
    <div class="player-pip-barra" aria-hidden="true"><i></i></div>
    <div class="player-carica" aria-hidden="true"></div>
    <div class="player-indicatore" hidden aria-live="polite"><span data-indicatore-icona></span><span class="player-indicatore-barra"><i data-indicatore-livello></i></span><b data-indicatore-testo></b></div>
    <div class="player-blocco" hidden><div class="player-blocco-avviso" hidden><button type="button" class="player-sblocca" aria-label="${tr("player.unlock_controls", "Unlock controls")}">${PIC.aperto}</button><span>${tr("player.tap_lock_to_unlock", "Tap the lock to unlock")}</span></div></div>`;

  document.body.appendChild(root);
  // Telefono: il video parte a schermo intero e in orizzontale (Android/Chrome e Samsung Internet).
  // Va chiesto subito, finché vale il tocco su «Guarda». Su iPhone il blocco dell'orientamento non esiste:
  // basta girare il telefono, e in verticale resta la disposizione per il verticale.
  if (anteprima !== true && matchMedia("(pointer: coarse)").matches) schermoInteroOrizzontale(root, true);
  const video = $(".player-video", root), barra = $('[data-azione="barra"]', root);
  const tempo = $('[data-player-tempo]', root);
  const titoloPlayer = $(".player-titolo", root);
  const audioSelect = $('[data-player-audio]', root);
  const sottotitoliSelect = $('[data-player-sottotitoli]', root);
  const stato = { root: root, video: video, dati: dati, nome: nome, sid: null, info: null, hls: null, ping: null, posizione: riprendi || 0, offset: 0, audio: null, audioEsplicito: false, chiuso: false, pagehide: null };
  PLAYER = stato;
  android("playerAttivo", true);
  const comandi = $(".player-comandi", root);
  const misuraComandi = () => root.style.setProperty("--altezza-comandi", `${comandi.getBoundingClientRect().height}px`);
  misuraComandi();
  if ("ResizeObserver" in window) {
    stato.osservatoreComandi = new ResizeObserver(misuraComandi);
    stato.osservatoreComandi.observe(comandi);
  }
  const fmt = (n) => { if (!Number.isFinite(n)) return "0:00"; const s = Math.max(0, Math.floor(n)); return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0"); };
  const aggiornaTempo = () => {
    const durata = Number(stato.info?.durata_secondi) || (Number.isFinite(video.duration) ? video.duration : 0);
    const posizione = stato.inSeek && stato.seekInAttesa != null ? stato.seekInAttesa : stato.offset + video.currentTime;
    // finché il video non ha durata né il primo fotogramma: «Caricamento…» invece di 0:00 / 0:00
    const pronto = durata > 0 && video.readyState >= 2;
    const fermo = Date.now() < (stato.seekBloccatoFino || 0), due = pronto && !fermo;
    tempo.classList.toggle("due", due);   // sul PC le due ore stanno ai lati della barra
    if (due) tempo.innerHTML = `<span>${fmt(posizione)}</span><i> / </i><span>${fmt(durata)}</span>`;
    else tempo.textContent = stato.seekRimandato ? fmt(stato.seekRimandato.posizione) : fermo ? tr("player.seek_wait", "Wait for the video to load, then seek again.") : tr("player.loading", "Loading…");
    root.classList.toggle("in-caricamento", !pronto && !root.classList.contains("in-errore"));
    if (!stato.inSeek) barra.value = String(durata ? Math.round(posizione / durata * 1000) : 0);
    barra.style.setProperty("--p", Number(barra.value) / 1000);
    const pipBarra = $(".player-pip-barra i", root);
    if (pipBarra) pipBarra.style.width = (durata ? Math.min(100, posizione / durata * 100) : 0).toFixed(2) + "%";
    const pipTempo = $(".player-pip-tempo", root);
    if (pipTempo) pipTempo.textContent = Date.now() < (stato.seekBloccatoFino || 0) ? tempo.textContent : pronto ? fmt(posizione) + " / " + fmt(durata) : "";
    aggiornaSessioneMedia(durata, posizione);
    // A che ora finisce, contando pausa, salti e velocità.
    const resta = pronto ? (durata - posizione) / (stato.velocita || 1) : 0;
    const fine = resta > 0 ? tr("player.ends_at", "Ends at {time}").replace("{time}", new Date(Date.now() + resta * 1000).toLocaleTimeString(LINGUA_WEB === "en" ? "en-US" : "it-IT", { hour: "2-digit", minute: "2-digit" })) : "";
    if (titoloPlayer.dataset.fine !== fine) titoloPlayer.dataset.fine = fine;
  };
  const orologioFine = setInterval(() => { if (stato.chiuso) clearInterval(orologioFine); else if (video.paused) aggiornaTempo(); }, 10000);
  // Comandi da fuori della pagina: riquadro PiP del browser, notifica/schermata di blocco (Media Session)
  // e pulsanti del riquadro dell'app Android. Indietro/avanti di 10 secondi, pausa e spostamento sulla barra.
  const saltaDi = (secondi) => vaiAlSecondo(puntoDiSalto() + secondi);
  // Mentre il video si ricarica i salti si sommano al punto già scelto: due tocchi veloci ne valgono due.
  const puntoDiSalto = () => {
    if (stato.seekRimandato) return stato.seekRimandato.posizione;
    const carica = stato.riprovaInCorso || !stato.sid || video.readyState < 1;
    return carica && stato.posizioneInAttesa != null ? stato.posizioneInAttesa : stato.offset + video.currentTime;
  };
  stato.applicaSeekRimandato = () => {
    const r = stato.seekRimandato;
    if (!r || stato.chiuso || stato.riprovaInCorso || stato.cambioEpisodio || !stato.sid || video.readyState < 1) return;
    stato.seekRimandato = null;
    stato.seekBloccatoFino = 0;
    vaiAlSecondo(r.posizione, r.riproduci);
  };
  const vaiAlSecondo = (assoluto, riproduci = !video.paused, verificaBuffer = true) => {
    if (stato.chiuso) return;
    if (stato.riprovaInCorso || stato.cambioEpisodio || !stato.sid || video.readyState < 1) {
      const durata = Number(stato.info?.durata_secondi) || Infinity;
      if (!stato.cambioEpisodio && Number.isFinite(Number(assoluto)))
        stato.seekRimandato = { posizione: Math.max(0, Math.min(durata, Number(assoluto))), riproduci: stato.riproduciInAttesa ?? true };
      stato.seekBloccatoFino = Date.now() + 2500;
      aggiornaTempo();
      clearTimeout(stato.timerSeekBloccato);
      stato.timerSeekBloccato = setTimeout(() => { if (!stato.chiuso) aggiornaTempo(); }, 2600);
      return;
    }
    const seek = destinazioneSeekPlayer(stato, Number(assoluto), !stato.inSeek && verificaBuffer);
    if (!seek) return;
    if (stato.inSeek) {
      // Durante il trascinamento aggiorna solo l'anteprima, senza aprire richieste di segmenti intermedi.
      stato.seekInAttesa = seek.posizione;
      return;
    }
    if (seek.riavvia) {
      stato.saltoScelto = seek.posizione;   // se si chiude prima del primo fotogramma vale questo
      riavviaFlusso(seek.posizione, riproduci);
      return true;
    }
    // Riprova deve conservare il seek richiesto anche prima del primo fotogramma.
    // La posizione inviata alla vecchia sessione rimane invece quella confermata.
    stato.destinazioneSeekInCorso = video.seeking || video.currentTime !== seek.relativo ? seek.posizione : null;
    if (!stato.riproduzioneIniziata) stato.posizioneInAttesa = seek.posizione;
    stato.riproduciInAttesa = riproduci;
    video.currentTime = seek.relativo;
    return false;
  };
  let ultimoStatoMedia = 0, infoMedia = "", tempoNativo = null;
  // Titolo, episodio, copertina e prossimo episodio per la notifica dell'app e la schermata di blocco del browser.
  function aggiornaInfoMedia() {
    if (stato.chiuso) return;
    const [titolo, episodio = ""] = String(stato.nome || "CineFresh").split(/ · (?=S\d+E\d+$)/);
    const copertina = stato.info?.copertina || "";
    const info = JSON.stringify({ t: titolo.slice(0, 200), s: episodio, i: copertina, n: !!stato.prossimo });
    if (info === infoMedia) return;
    infoMedia = info;
    android("mediaInfo", info);
    if ("mediaSession" in navigator) {
      try { navigator.mediaSession.metadata = new MediaMetadata({ title: titolo, artist: episodio || "CineFresh",
        artwork: copertina ? [{ src: conChiave(copertina), sizes: "342x513", type: "image/jpeg" }] : [] }); } catch (e) { /* niente */ }
    }
  }
  // La barra della notifica avanza da sola: si avvisa solo quando cambia davvero (pausa, salto, velocità, attesa).
  function aggiornaTempoNativo(durata, posizione) {
    if (!ANDROID || stato.chiuso || stato.inSeek || !(durata > 0)) return;
    const ferma = video.paused || video.ended || video.seeking || video.readyState < 3;
    const v = ferma ? 0 : video.playbackRate || 1, ora = Date.now();
    const atteso = tempoNativo && tempoNativo.p + (ora - tempoNativo.ora) / 1000 * tempoNativo.v;
    if (tempoNativo && tempoNativo.v === v && tempoNativo.d === durata && Math.abs(atteso - posizione) < 2) return;
    tempoNativo = { p: posizione, d: durata, v, ora };
    android("mediaTempo", JSON.stringify([Math.max(0, Math.round(posizione * 1000)), Math.round(durata * 1000), v]));
  }
  function aggiornaSessioneMedia(durata, posizione) {
    aggiornaTempoNativo(durata, posizione);
    if (!("mediaSession" in navigator) || !navigator.mediaSession.setPositionState) return;
    const ora = Date.now();
    if (ora - ultimoStatoMedia < 1000) return;
    ultimoStatoMedia = ora;
    try {
      if (durata > 0) navigator.mediaSession.setPositionState({ duration: durata, playbackRate: video.playbackRate || 1,
                                                              position: Math.max(0, Math.min(durata, posizione)) });
    } catch (e) { /* niente */ }
  }
  if ("mediaSession" in navigator) {
    const azione = (a, f) => { try { navigator.mediaSession.setActionHandler(a, f); } catch (e) { /* non supportata */ } };
    azione("play", () => video.play().catch(() => {}));
    azione("pause", () => video.pause());
    azione("seekbackward", (d) => saltaDi(-((d && d.seekOffset) || COMANDI.salto)));
    azione("seekforward", (d) => saltaDi((d && d.seekOffset) || COMANDI.salto));
    azione("nexttrack", () => { if (stato.prossimo) { stato.prossimoAnnullato = false; vaiAlProssimo(); } });
    azione("seekto", (d) => { if (d && Number.isFinite(d.seekTime)) vaiAlSecondo(d.seekTime); });
  }
  aggiornaInfoMedia();
  stato.comando = (cmd) => {
    if (stato.mostraBarraPip && root.classList.contains("in-pip")) stato.mostraBarraPip(3);
    if (cmd === "indietro") saltaDi(-COMANDI.salto);
    else if (cmd === "avanti") saltaDi(COMANDI.salto);
    else if (cmd === "play") { if (video.paused) video.play().catch(() => {}); }
    else if (cmd === "pause") { if (!video.paused) video.pause(); }
    else if (cmd === "pausa") { if (video.paused) video.play().catch(() => {}); else video.pause(); }
    else if (cmd === "sigla") { const b = $("[data-salta]", root); if (b && !b.hidden) b.click(); }
    else if (/^salta:-?\d{1,3}$/.test(cmd)) saltaDi(Number(cmd.slice(6)));   // dal punto vero, non da quello stimato dal PC
    else if (/^vai:\d{1,6}$/.test(cmd)) vaiAlSecondo(Number(cmd.slice(4)));
    else if (cmd === "prossimo") { stato.prossimoAnnullato = false; vaiAlProssimo(); }
  };
  const aggiornaStatoNativo = () => {
    if (PLAYER === stato && !stato.chiuso) android("statoRiproduzione", !video.paused && !video.ended);
  };
  for (const evento of ["play", "pause", "ended"]) video.addEventListener(evento, aggiornaStatoNativo);
  // Dopo lo sgancio (src tolto) il video torna a 0: quella posizione non va salvata, altrimenti Riprova riparte dall'inizio.
  video.addEventListener("timeupdate", () => { if (stato.sid && stato.riproduzioneIniziata && !stato.inSeek && !video.seeking && video.currentSrc && video.readyState >= 1) stato.posizione = stato.offset + video.currentTime; aggiornaTempo(); });
  video.addEventListener("durationchange", aggiornaTempo);
  for (const ev of ["loadeddata", "canplay", "playing", "emptied", "play", "pause", "ended", "seeked", "waiting", "ratechange"]) video.addEventListener(ev, aggiornaTempo);
  video.addEventListener("error", () => {
    if (!stato.chiuso && stato.sid && video.error) messaggioPlayerErrore(tr("web.video_non_disponibile", "The video is no longer available or the session has expired. Press Retry to continue from the same position."));
  });
  let generazioneFlusso = 0, eventiFlusso = null;
  const sganciaFlusso = () => {
    stato.destinazioneSeekInCorso = null;
    generazioneFlusso++;
    eventiFlusso?.abort();
    eventiFlusso = null;
    if (stato.hls) { stato.hls.destroy(); stato.hls = null; }
    video.pause();
    video.querySelectorAll("track").forEach((traccia) => traccia.remove());
    video.removeAttribute("src");
    video.load();
  };
  stato.sganciaFlusso = sganciaFlusso;
  video.draggable = false;
  root.addEventListener("dragstart", (e) => e.preventDefault());

  // Preferenza locale tra film; le serie conservano la propria scelta. L'audio non cambia.
  const chiaveTracce = chiavePreferenzaSub(dati);
  const leggiTracce = () => { try { return chiaveTracce ? JSON.parse(localStorage.getItem(chiaveTracce) || "null") : null; } catch (e) { return null; } };
  const salvaTracce = (parte) => {
    if (!chiaveTracce) return;
    try { localStorage.setItem(chiaveTracce, JSON.stringify(Object.assign(leggiTracce() || {}, parte))); } catch (e) { /* niente */ }
  };
  const impostaTracce = (info) => {
    const audio = info.audio || [];
    stato.audio = null;
    const audioWrap = $('[data-player-audio-wrap]', root);
    audioSelect.replaceChildren();
    for (const traccia of audio) {
      const opzione = document.createElement("option");
      opzione.value = String(traccia.indice);
      opzione.textContent = nomeTraccia(traccia);
      audioSelect.appendChild(opzione);
    }
    audioWrap.hidden = audio.length < 2;
    if (audio.length) {
      const selezionata = info.audio_selezionato ?? audio[0].indice;
      audioSelect.value = String(selezionata);
      stato.audio = Number(selezionata);
    }
    const sottotitoli = [...(info.sottotitoli || []), ...(info.da_disegnare || []).map((t) => Object.assign({}, t, { disegna: true }))];
    const subWrap = $('[data-player-sottotitoli-wrap]', root);
    sottotitoliSelect.replaceChildren();
    const off = document.createElement("option");
    off.value = "";
    off.textContent = tr("player.off", "Off");
    sottotitoliSelect.appendChild(off);
    for (const traccia of sottotitoli) {
      const opzione = document.createElement("option");
      opzione.value = traccia.url || "";
      opzione.dataset.indice = String(traccia.indice);
      opzione.textContent = traccia.immagine || traccia.non_disponibile
        ? traccia.nome + " — " + tr("player.unavailable_browser", "not available in this browser")
        : traccia.nome + (traccia.lingua ? " · " + traccia.lingua : "");
      if (traccia.disegna) {   // fatti di immagini: il PC li disegna sul video, che riparte dallo stesso punto
        opzione.value = ""; opzione.dataset.disegna = "1";
        opzione.textContent = (traccia.nome || traccia.lingua || "") + " · " + tr("player.drawn_on_video", "on the video");
        sottotitoliSelect.appendChild(opzione);
        continue;
      }
      opzione.disabled = !!(traccia.immagine || traccia.non_disponibile || !traccia.url);
      sottotitoliSelect.appendChild(opzione);
    }
    subWrap.hidden = sottotitoli.length === 0;
    const salvata = leggiTracce(), pref = salvata?.sottotitoli?.soloFilm && salvata.sottotitoli.soloFilm !== dati.film ? null : salvata, primaScelta = !stato.tracceRicordate;
    let daDisegnare = null;
    if (pref?.sottotitoli && primaScelta) {
      const t = trovaPreferenzaSub(sottotitoli.filter(x => x.disegna || x.url && !x.immagine && !x.non_disponibile), pref.sottotitoli);
      stato.sottotitolo = t ? String(t.indice) : null;
      if (t?.disegna) daDisegnare = t;
    }
    // Senza una scelta esplicita, i soli dialoghi stranieri conservano il comportamento automatico.
    const forzato = !pref?.sottotitoli && primaScelta && stato.sottotitolo == null && (info.disegnato ?? null) === null && sottotitoli.find(x => x.predefinito);
    if (forzato && !forzato.disegna) stato.sottotitolo = String(forzato.indice);
    else if (forzato) daDisegnare = forzato;
    const revisioneSub = stato.revisioneSub || 0;
    if (daDisegnare && (info.disegnato ?? null) === null) setTimeout(() => {
      const opzione = !stato.chiuso && stato.tracceInfo === info && revisioneSub === (stato.revisioneSub || 0) && Array.from(sottotitoliSelect.options).find(o => o.dataset.disegna && o.dataset.indice === String(daDisegnare.indice));
      if (opzione) { opzione.selected = true; cambiaSottotitolo(false); }
    }, 0);
    const scelta = Array.from(sottotitoliSelect.options).find((o) => o.dataset.indice === stato.sottotitolo && !o.disabled);
    if (scelta) scelta.selected = true;
    if (info.disegnato !== undefined && info.disegnato !== null) {
      const disegnata = Array.from(sottotitoliSelect.options).find((o) => o.dataset.disegna && o.dataset.indice === String(info.disegnato));
      if (disegnata) disegnata.selected = true;
    }
    stato.tracceRicordate = true;
    stato.tracceInfo = info;
    // The file as it is, with its real size: «Massima (4K)».
    const massima = $('[data-player-qualita] option[value="originale"]', root);
    if (massima) massima.textContent = info.misura_file ? tr("player.quality_original_size", "Maximum ({size}, original file)").replace("{size}", info.misura_file) : tr("player.quality_original", "Maximum (original file)");
  };
  // Grandezza (di questo schermo) e scarto dei sottotitoli (di questo file, lo ricorda il PC).
  const scelteSub = $("[data-player-sub-scelte]", root);
  const misuraSub = (n) => {
    if (n !== undefined) try { localStorage.setItem("mycinema-sub-misura", String(n)); } catch (e) { /* solo per questo video */ }
    else { try { n = Number(localStorage.getItem("mycinema-sub-misura") ?? 1); } catch (e) { n = 1; } if (![0, 1, 2].includes(n)) n = 1; }
    root.dataset.sub = String(n);
    $$("[data-sub-misura]", scelteSub).forEach((b) => { const si = Number(b.dataset.subMisura) === n; b.classList.toggle("attivo", si); b.setAttribute("aria-pressed", String(si)); });
  };
  const mostraScarto = () => { const s = stato.scartoSub || 0; $("[data-sub-scarto]", root).textContent = s ? (s > 0 ? "+" : "−") + Math.abs(s).toLocaleString(LINGUA_WEB === "en" ? "en-US" : "it-IT") + " s" : ""; };
  const spostaSub = (di) => {
    const nuovo = Math.max(-30, Math.min(30, (stato.scartoSub || 0) + di)), passo = nuovo - (stato.scartoSub || 0);
    if (!passo) return;
    stato.scartoSub = nuovo;
    mostraScarto();
    for (const t of video.textTracks) for (const cue of Array.from(t.cues || [])) { cue.endTime = Math.max(.01, cue.endTime + passo); cue.startTime = Math.max(0, cue.startTime + passo); }
    clearTimeout(stato.salvaScarto);
    stato.salvaScarto = setTimeout(() => fai("sottotitoli_scarto", Object.assign({ secondi: nuovo }, dati.film ? { film: dati.film } : { serie: dati.serie, st: Number(dati.st), ep: Number(dati.ep) })), 700);
  };
  misuraSub();
  $$("[data-sub-misura]", scelteSub).forEach((b) => b.addEventListener("click", () => misuraSub(Number(b.dataset.subMisura))));
  $$("[data-sub-sposta]", scelteSub).forEach((b) => b.addEventListener("click", () => spostaSub(Number(b.dataset.subSposta))));
  const applicaSottotitoli = () => {
    video.querySelectorAll("track").forEach((traccia) => traccia.remove());
    const url = sottotitoliSelect.value;
    scelteSub.hidden = !url;   // quelli disegnati dentro l'immagine non si possono spostare
    clearInterval(stato.rileggiSottotitoli);
    if (!url) return;
    const opzione = sottotitoliSelect.selectedOptions[0];
    const track = document.createElement("track");
    track.kind = "subtitles";
    track.label = opzione.textContent;
    const metadati = (stato.info?.sottotitoli || []).find((voce) => voce.url === url);
    track.srclang = metadati?.lingua || "und";
    if (stato.info?.motore === "mycinema") {
      // Il motore di MyCinema li legge insieme al video: arrivano un po' alla volta.
      const messe = new Map();
      const leggi = async () => {
        if (stato.chiuso || !track.isConnected) { clearInterval(stato.rileggiSottotitoli); return; }
        try {
          const r = await fetch(url);
          if (r.ok) for (const [da, a, testo] of battuteVtt(await r.text())) {
            const chiave = da + "|" + testo;
            const s = stato.scartoSub || 0, fine = Math.max(.01, a + s);
            if (!messe.has(chiave)) { messe.set(chiave, new VTTCue(Math.max(0, da + s), fine, testo)); track.track.addCue(messe.get(chiave)); }
            else if (messe.get(chiave).endTime !== fine) messe.get(chiave).endTime = fine;   // ora si sa quando arriva la battuta dopo
          }
        } catch (e) { /* al prossimo giro */ }
      };
      video.appendChild(track);
      track.track.mode = "showing";
      stato.rileggiSottotitoli = setInterval(leggi, 5000);
      leggi();
      return;
    }
    track.src = url;
    track.addEventListener("load", () => {
      // I WebVTT arrivano con tempi assoluti: se il flusso parte più avanti, si spostano dello stesso scarto.
      const scarto = stato.offset - (stato.scartoSub || 0);
      if (scarto) for (const cue of Array.from(track.track.cues || [])) {
        if (cue.endTime - scarto <= 0) { track.track.removeCue(cue); continue; }
        cue.startTime = Math.max(0, cue.startTime - scarto); cue.endTime -= scarto;
      }
      track.track.mode = "showing";
    }, { once: true });
    video.appendChild(track);
    try { track.track.mode = "showing"; } catch (e) { /* il browser attiva la traccia al caricamento */ }
  };
  const urlInfo = (posizione) => {
    const q = new URLSearchParams({ id: dati.film || dati.serie, tipo: dati.film ? "film" : "serie" });
    if (dati.serie) { q.set("st", String(dati.st)); q.set("ep", String(dati.ep)); }
    if (stato.audioEsplicito && stato.audio !== null) q.set("audio", String(stato.audio));
    if (Number.isFinite(posizione) && posizione >= 0) q.set("posizione", String(posizione));
    q.set("larghezza", String(larghezzaSchermo()));
    if (stato.disegna) q.set("sottotitolo", stato.disegna);
    q.set("qualita", qualitaVideo());
    if (stato.ridotta) q.set("rete", String(stato.ridotta));
    return "/api/video/info?" + q.toString();
  };
  const avviaFlusso = async (posizione, riproduci = true) => {
    const generazione = ++generazioneFlusso;
    eventiFlusso?.abort();
    eventiFlusso = new AbortController();
    const eventi = eventiFlusso;
    const corrente = () => !stato.chiuso && PLAYER === stato && generazione === generazioneFlusso;
    stato.posizioneInAttesa = posizione;
    stato.riproduciInAttesa = riproduci;
    $("#player-errore", root).hidden = true;
    root.classList.remove("in-errore");
    root.classList.add("in-caricamento");
    try {
      const risposta = await fetch(conChiave(urlInfo(posizione)));
      let info = {};
      try { info = await risposta.json(); } catch (e) { /* risposta non JSON */ }
      if (!risposta.ok) {
        const errore = info.errore || "";
        if (risposta.status === 503 && errore === "Limite di riproduzioni contemporanee raggiunto") throw new Error(tr("player.session_limit", "All playback slots are in use. Try again when one is free."));
        throw new Error(errore || tr("player.open_failed", "Could not open the video. Try again."));
      }
      if (!corrente()) {
        await chiudiSessionePlayer(info.sessione);
        return;
      }
      stato.riproduzioneIniziata = false;
      stato.info = info; stato.sid = info.sessione;
      stato.scartoSub = Number(info.comandi?.sottotitoli_scarto) || 0;
      mostraScarto();
      // titolo sempre con stagione ed episodio per le serie, anche se si arriva da «Riprendi» o «Continua»
      const baseNome = String(stato.nome || "").replace(/\s*·?\s*S\d+E\d+.*$/i, "").trim() || tr("player.playback", "Playback");
      stato.nome = dati.serie ? baseNome + " · " + sxey(dati.st, dati.ep) : baseNome;
      titoloPlayer.textContent = stato.nome;
      aggiornaInfoMedia();
      stato.posizione = posizioneAvvioPlayer(posizione, info);
      stato.offset = 0;   // si decide in loadedmetadata, quando la durata del flusso è nota
      impostaTracce(info);
      if (!info.flusso) throw new Error(tr("web.flusso_non_disponibile", "The video stream is unavailable."));
      if (info.modalita === "conversione") {
        if (video.canPlayType("application/vnd.apple.mpegurl")) video.src = info.flusso;
        else {
          let Hls;
          try { Hls = await caricaHlsLocale(); } catch (e) { throw new Error(tr("web.video_richiede_conversione", "This video requires transcoding, which this browser does not support")); }
          if (!corrente()) return;
          if (!Hls || !Hls.isSupported()) throw new Error(tr("web.video_richiede_conversione", "This video requires transcoding, which this browser does not support"));
          // Carica in anticipo tutto l'episodio che il telefono riesce a tenere in memoria (non solo il minuto
          // successivo): uscendo di casa il video continua con quello già scaricato. Si tiene solo 1,5 minuti
          // dietro la posizione (per tornare indietro) così c'è più spazio per quello che viene dopo; se la memoria
          // del browser si riempie, hls.js si ferma da solo dove può.
          stato.hls = new Hls({
            enableWorker: true,
            maxBufferLength: 3600, maxMaxBufferLength: 3600,
            maxBufferSize: 600 * 1000 * 1000,
            backBufferLength: 90,
            // Si chiede subito il punto di ripresa: partendo dall'inizio il PC convertirebbe due volte.
            startPosition: stato.posizione > 0 ? stato.posizione : -1,
          });
          const hls = stato.hls, ripresa = stato.posizione;
          hls.once(Hls.Events.LEVEL_LOADED, (_evento, livello) => {
            if (corrente() && flussoRelativo(ripresa, livello.details.totalduration, Number(info.durata_secondi) || 0)) { hls.stopLoad(); hls.startLoad(0); }
          });
          stato.hls.loadSource(info.flusso);
          stato.hls.attachMedia(video);
          stato.hls.on(Hls.Events.ERROR, (_evento, datiErrore) => {
            if (corrente() && datiErrore && datiErrore.fatal) messaggioPlayerErrore(tr("player.playback_error", "Playback error. Check the connection to the PC and try again."));
          });
        }
      } else video.src = info.flusso;
      const successivo = $('[data-azione="successivo"]', root);
      if (info.prossimo && dati.serie) {
        successivo.hidden = false;
        successivo.onclick = async () => {
          nascondiProssimo();
          await passaEpisodioPlayer(stato, info.prossimo, sganciaFlusso, avviaFlusso);
        };
      } else successivo.hidden = true;
      nascondiProssimo();
      stato.prossimo = info.prossimo && dati.serie ? info.prossimo : null;
      stato.prossimoAnnullato = false;
      aggiornaInfoMedia();
      video.addEventListener("loadedmetadata", () => {
        if (!corrente()) return;
        const da = posizioneAvvioPlayer(posizione, info);
        const durataAttesa = Number(info.durata_secondi) || 0;
        // Un flusso convertito può avere la timeline completa (tempi assoluti: si va a «da») oppure partire
        // già da «da» (tempi relativi: si somma lo scarto). Lo dice la durata del flusso rispetto a quella del titolo.
        const relativo = info.modalita === "conversione" && flussoRelativo(da, video.duration, durataAttesa);
        stato.offset = relativo ? da : 0;
        if (!relativo && da > 0 && da < video.duration && Math.abs(video.currentTime - da) > .5) video.currentTime = da;
        if (sottotitoliSelect.value) applicaSottotitoli();
        if (riproduci) video.play().catch(() => {});
        aggiornaTempo();
      }, { once: true, signal: eventi.signal });
      if (stato.ping) clearInterval(stato.ping);
      stato.ping = setInterval(pingaPosizione, 10000);   // ogni 10 s: gli altri dispositivi riprendono quasi dallo stesso punto
    } catch (errore) {
      if (!corrente()) return;
      const sid = stato.sid;
      stato.sid = null;
      if (stato.ping) { clearInterval(stato.ping); stato.ping = null; }
      if (sid) await chiudiFlussoPlayer(stato, sid, posizioneFinalePlayer(stato));
      if (!corrente()) return;
      messaggioPlayerErrore(errore.message || tr("player.start_failed", "Could not start the video."));
    }
  };
  // Ricaricando resta l'ultima immagine al posto dello schermo nero.
  const copertinaVuota = video.poster;
  stato.tieniFotogramma = () => {
    try {
      if (video.readyState < 2 || !video.videoWidth) return;
      const c = document.createElement("canvas"), l = Math.min(1280, video.videoWidth);
      c.width = l; c.height = Math.round(l * video.videoHeight / video.videoWidth);
      c.getContext("2d").drawImage(video, 0, 0, c.width, c.height);
      video.poster = c.toDataURL("image/jpeg", .8);
    } catch (e) { /* senza immagine si vede il nero di prima */ }
  };
  video.addEventListener("loadedmetadata", stato.applicaSeekRimandato);
  video.addEventListener("playing", () => { if (video.poster !== copertinaVuota) video.poster = copertinaVuota; });
  const riavviaFlusso = async (da, riproduci = true) => {
    if (stato.chiuso || PLAYER !== stato || stato.riprovaInCorso || stato.cambioEpisodio) return;
    stato.riprovaInCorso = true;
    const sid = stato.sid;
    const finale = posizioneFinalePlayer(stato);
    stato.posizioneInAttesa = da;
    stato.riproduciInAttesa = riproduci;
    // Scollega la vecchia sessione prima degli eventi pause/emptied: nessun ping tardivo.
    stato.sid = null;
    stato.riproduzioneIniziata = false;
    if (stato.ping) { clearInterval(stato.ping); stato.ping = null; }
    stato.tieniFotogramma?.();
    try {
      sganciaFlusso();
      const esito = await chiudiFlussoPlayer(stato, sid, finale);
      if (stato.chiuso || PLAYER !== stato) return;
      if (!esito.terminata) return messaggioPlayerErrore(tr("player.closing_previous", "The previous session is still closing. Retry in a moment."));
      if (stato.seekRimandato) { da = stato.saltoScelto = stato.seekRimandato.posizione; stato.seekRimandato = null; }
      await avviaFlusso(da, riproduci);
    } finally { stato.riprovaInCorso = false; }
    stato.applicaSeekRimandato?.();
  };
  const riprova = async () => {
    const da = stato.destinazioneSeekInCorso ?? (!stato.sid ? stato.posizioneInAttesa : null) ?? posizioneFinalePlayer(stato) ?? stato.posizioneInAttesa ?? null;
    await riavviaFlusso(da, stato.riproduciInAttesa ?? true);
  };
  $('[data-player-riprova]', root).onclick = riprova;
  audioSelect.addEventListener("change", async () => {
    if (stato.cambioEpisodio || stato.riprovaInCorso || stato.audio === Number(audioSelect.value)) return;
    const da = posizioneFinalePlayer(stato) ?? stato.posizioneInAttesa ?? null;
    const riproduci = !video.paused || !stato.riproduzioneIniziata && (stato.riproduciInAttesa ?? true);
    audioSelect.disabled = true;
    try {
      stato.audio = Number(audioSelect.value);
      stato.audioEsplicito = true;
      await riavviaFlusso(da, riproduci);
    } finally { audioSelect.disabled = false; }
  });
  async function cambiaSottotitolo(ricorda = true) {
    const scelta = sottotitoliSelect.selectedOptions[0], disegna = scelta?.dataset.disegna ? scelta.dataset.indice : null;
    stato.sottotitolo = scelta?.dataset.indice || null;
    if (ricorda) {
      stato.revisioneSub = (stato.revisioneSub || 0) + 1;
      const tutte = [...(stato.tracceInfo?.sottotitoli || []), ...(stato.tracceInfo?.da_disegnare || []).map(t => ({...t, disegna:true}))];
      const descritta = descriviSub(tutte.find(t => String(t.indice) === stato.sottotitolo));
      if (descritta && dati.film && /^(|und|notset|unknown)$/i.test(descritta.lingua)) descritta.soloFilm = dati.film;
      salvaTracce({ sottotitoli: stato.sottotitolo === null ? "off" : descritta });
    }
    if (disegna || stato.disegna) {
      stato.disegna = disegna;
      video.querySelectorAll("track").forEach((traccia) => traccia.remove());
      await riavviaFlusso(posizioneFinalePlayer(stato) ?? stato.posizioneInAttesa ?? null, !video.paused || !stato.riproduzioneIniziata);
      return;
    }
    applicaSottotitoli();
  }
  sottotitoliSelect.addEventListener("change", () => cambiaSottotitolo());
  const qualitaSelect = $("[data-player-qualita]", root);
  qualitaSelect.value = qualitaVideo();
  const daQui = () => riavviaFlusso(posizioneFinalePlayer(stato) ?? stato.posizioneInAttesa ?? null, !video.paused || !stato.riproduzioneIniziata && (stato.riproduciInAttesa ?? true));
  qualitaSelect.addEventListener("change", async () => {
    try { localStorage.setItem("mycinema-player-qualita", qualitaSelect.value); } catch (e) { /* vale per questo video */ }
    stato.ridotta = 0;
    if (!stato.cambioEpisodio && !stato.riprovaInCorso) await daQui();
  });
  // La scorta è finita mentre si guardava (non dopo l'avvio o un salto): se la rete non regge si continua più leggeri, dallo stesso punto.
  let mosso = Date.now(), scattato = 0;
  video.addEventListener("seeking", () => { mosso = Date.now(); });
  video.addEventListener("loadedmetadata", () => { mosso = Date.now(); });
  video.addEventListener("waiting", async () => {
    const ora = Date.now(), sid = stato.sid;
    if (!sid || video.paused || video.seeking || stato.chiuso || ora - mosso < 8000 || ora - scattato < 5000) return;
    scattato = ora;
    try {
      const r = await api("/api/scatto", Object.assign({ pos: posizioneFinalePlayer(stato) ?? 0, dispositivo: "web", banda: stato.tracceInfo?.banda || 0 }, dati.film ? { film: dati.film } : { serie: dati.serie, st: dati.st, ep: dati.ep }));
      if (!r.riduci || stato.sid !== sid || stato.chiuso || stato.riprovaInCorso || stato.cambioEpisodio || qualitaVideo() !== "auto") return;
      stato.ridotta = r.riduci;
      avviso(tr("player.quality_reduced", "The network is slow: going on with a lighter quality."));
      await daQui();
    } catch (e) { /* si aspetta e basta */ }
  });
  // velocità: vale per tutto il video (anche dopo un cambio audio, che ricarica il flusso)
  const velocitaSelect = $("[data-player-velocita]", root);
  stato.velocita = 1;
  velocitaSelect.addEventListener("change", () => { stato.velocita = Number(velocitaSelect.value) || 1; video.playbackRate = stato.velocita; });
  video.addEventListener("loadedmetadata", () => { if (stato.velocita !== 1) video.playbackRate = stato.velocita; });
  video.addEventListener("ratechange", () => { if (stato.velocita && video.playbackRate !== stato.velocita && !video.seeking) video.playbackRate = stato.velocita; });
  $(".player-chiudi", root).onclick = () => chiudiPlayer();
  root.addEventListener("click", async (ev) => {
    const b = ev.target.closest("[data-azione]");
    if (!b) return;
    const az = b.dataset.azione;
    if (az === "play") video.paused ? video.play().catch(() => {}) : video.pause();
    else if (az === "indietro") saltaDi(-COMANDI.salto);
    else if (az === "avanti") saltaDi(COMANDI.salto);
    else if (az === "blocca") bloccaTocchi(true);
    else if (az === "pip") attivaPip();
    else if (az === "rotazione") cambiaRotazione();
    else if (az === "mini") riduciPlayer(true);
    else if (az === "schermo") { if (cornicePc()) alternaSchermoIntero(root); else if (document.fullscreenElement) esciSchermoIntero(); else schermoInteroOrizzontale(root); }
    else if (az === "guarda-tv") {
      const datiTv = Object.assign({}, stato.dati);
      const nomeTv = stato.nome;
      await chiudiPlayer();
      await guardaSu(datiTv, nomeTv);
    }
  });
  // Le immagini preparate dal PC: un riquadro sopra la barra, solo se per questo video ci sono già.
  const riquadroAnteprima = document.createElement("div");
  riquadroAnteprima.className = "player-anteprima";
  riquadroAnteprima.hidden = true;
  riquadroAnteprima.setAttribute("aria-hidden", "true");
  riquadroAnteprima.innerHTML = "<i></i><b></b>";
  root.appendChild(riquadroAnteprima);
  const queryVideo = () => new URLSearchParams(Object.entries(stato.dati || {}).filter(([k, v]) => ["film", "serie", "st", "ep"].includes(k) && v !== undefined && v !== null)).toString();
  let quotaAnteprima = null;
  function anteprimaBarra(quota) {
    quotaAnteprima = quota;
    const durata = Number(stato.info?.durata_secondi) || 0, chi = queryVideo();
    if (quota === null || anteprima || !durata || stato.chiuso) { riquadroAnteprima.hidden = true; return; }
    const d = stato.anteprime?.chi === chi ? stato.anteprime.d : null;
    if (!d) {
      riquadroAnteprima.hidden = true;
      const a = stato.anteprime;
      if (a?.chi !== chi || (!a.attesa && Date.now() >= a.riprovaDa)) {
        richiediIndiceAnteprime(stato, chi, q => api("/api/anteprima?" + q)).then(pronta => {
          if (pronta && !stato.chiuso && quotaAnteprima !== null && queryVideo() === chi) anteprimaBarra(quotaAnteprima);
        });
      }
      return;
    }
    const n = Math.min(Math.floor(quota * durata / d.passo), d.fogli * d.colonne * d.righe - 1), foglio = Math.floor(n / (d.colonne * d.righe)), i = n % (d.colonne * d.righe);
    const foto = $("i", riquadroAnteprima);
    const url = `url("${conChiave("/api/anteprima?" + chi + "&n=" + foglio)}")`;
    if (foto.dataset.url !== url) { foto.dataset.url = url; foto.style.backgroundImage = url; }
    foto.style.width = d.largo + "px";
    foto.style.height = d.alto + "px";
    foto.style.backgroundPosition = `-${(i % d.colonne) * d.largo}px -${Math.floor(i / d.colonne) * d.alto}px`;
    $("b", riquadroAnteprima).textContent = fmt(quota * durata);
    riquadroAnteprima.hidden = false;
    const r = barra.getBoundingClientRect(), base = root.getBoundingClientRect(), mezzo = riquadroAnteprima.offsetWidth / 2;
    riquadroAnteprima.style.left = Math.max(mezzo + 8, Math.min(base.width - mezzo - 8, r.left - base.left + quota * r.width)) + "px";
    riquadroAnteprima.style.bottom = (base.bottom - r.top + 8) + "px";
  }
  const eventiSeek = new AbortController();
  const puntatoriSeek = new Set();
  let riprendiDopoSeek = null, sessioneSeek = null;
  const terminaSeek = () => {
    if (puntatoriSeek.size) return;
    const sid = sessioneSeek, riprendi = riprendiDopoSeek === sid && !!sid;
    const destinazione = stato.seekInAttesa;
    sessioneSeek = null;
    riprendiDopoSeek = null;
    stato.inSeek = false;
    stato.seekInAttesa = null;
    if (!sid || stato.sid !== sid || stato.chiuso || stato.riprovaInCorso || stato.cambioEpisodio) return;
    if (destinazione != null && vaiAlSecondo(destinazione, riprendi, true)) return;
    if (!video.seeking) pingaPosizione();
    if (riprendi && !video.ended) {
      if (!video.seeking) video.play().catch(() => {});
      else {
        const ripresa = () => {
          if (video.seeking) return;
          video.removeEventListener("seeked", ripresa);
          if (stato.sid === sid && !stato.chiuso && !stato.inSeek &&
              !stato.riprovaInCorso && !stato.cambioEpisodio &&
              stato.riproduciInAttesa && !video.error && !video.ended)
            video.play().catch(() => {});
        };
        video.addEventListener("seeked", ripresa, {signal: eventiSeek.signal});
      }
    }
  };
  stato.fermaEventiSeek = () => {
    riprendiDopoSeek = null;
    sessioneSeek = null;
    stato.inSeek = false;
    stato.seekInAttesa = null;
    clearTimeout(stato.timerSeekBloccato);
    eventiSeek.abort();
  };
  barra.addEventListener("pointerdown", (ev) => {
    if (ev.button !== 0) return;
    const primo = !puntatoriSeek.size;
    puntatoriSeek.add(ev.pointerId);
    if (primo) { sessioneSeek = stato.sid; stato.inSeek = true; }
    if (primo && (!video.paused || (video.seeking && stato.riproduciInAttesa)) && stato.sid && !video.ended) {
      riprendiDopoSeek = stato.sid;
      video.pause();
    }
  }, { signal: eventiSeek.signal });
  for (const evento of ["pointerup", "pointercancel"]) {
    window.addEventListener(evento, (ev) => {
      if (puntatoriSeek.delete(ev.pointerId)) terminaSeek();
    }, { signal: eventiSeek.signal });
  }
  window.addEventListener("blur", () => { puntatoriSeek.clear(); terminaSeek(); }, { signal: eventiSeek.signal });
  const cercaPosizione = () => puntatoriSeek.size > 0 || video.seeking || stato.riprovaInCorso || stato.cambioEpisodio;
  barra.addEventListener("input", () => {
    barra.style.setProperty("--p", Number(barra.value) / 1000);
    const durata = Number(stato.info?.durata_secondi) || video.duration;
    if (durata) vaiAlSecondo(durata * Number(barra.value) / 1000);
    if (stato.inSeek && stato.seekInAttesa != null) { aggiornaTempo(); anteprimaBarra(Number(barra.value) / 1000); }
  });
  const volume = $('[data-azione="volume"]', root);
  if (!ANDROID) {
    try {
      const salvato = localStorage.getItem("mycinema-volume");
      if (salvato !== null && Number.isFinite(Number(salvato)) && Number(salvato) >= 0 && Number(salvato) <= 1) {
        video.volume = Number(salvato);
        volume.value = String(video.volume);
      }
    } catch (e) { /* preferenza locale non disponibile */ }
  }
  volume.addEventListener("input", (ev) => { video.volume = Number(ev.target.value); });
  video.addEventListener("volumechange", () => {
    volume.value = String(video.volume);
    if (!ANDROID) try { localStorage.setItem("mycinema-volume", String(video.volume)); } catch (e) { /* niente */ }
  });
  // ogni 15 s, in pausa, alla ripresa e dopo uno spostamento: la posizione va al PC (e tiene viva la sessione)
  function pingaPosizione(uscendo = false) {
    if (!stato.sid || stato.chiuso) return;
    const pos = stato.inSeek || video.seeking ? null : posizioneFinalePlayer(stato);
    let extra = "";
    if (Number.isFinite(pos) && pos >= 0) {
      stato.posizione = pos;
      extra = "&pos=" + pos.toFixed(1) + "&pausa=" + (video.paused ? "1" : "0") + "&seq=" + prossimaSequenzaPlayer(stato);
    }
    const sid = stato.sid;
    fetch(conChiave("/api/video/ping?sid=" + encodeURIComponent(sid) + extra), { method: "POST", keepalive: uscendo === true }).then((risposta) => {
      // Una risposta tardiva non deve interrompere un episodio/sessione già sostituito.
      if (risposta.status === 404 && PLAYER === stato && !stato.chiuso && stato.sid === sid &&
          !stato.riprovaInCorso && !document.hidden && (video.paused || video.readyState < 2)) {
        messaggioPlayerErrore(tr("web.video_non_disponibile", "The video is no longer available or the session has expired. Press Retry to continue from the same position."));
      }
    }).catch(() => {});
  }
  video.addEventListener("pause", () => { if (video.currentSrc && !stato.chiuso) pingaPosizione(); });
  // Gli eventi di pausa/play sono asincroni: dopo il rilascio del cursore
  // una pausa ormai superata non deve cambiare l'intento di Riprova.
  video.addEventListener("pause", () => { if (stato.sid && video.paused && !stato.inSeek && !stato.riprovaInCorso && !stato.cambioEpisodio) stato.riproduciInAttesa = false; });
  video.addEventListener("play", () => { if (stato.sid && !stato.chiuso && !video.paused && !stato.inSeek) stato.riproduciInAttesa = true; });
  video.addEventListener("playing", () => {
    if (!stato.sid || stato.chiuso || !video.currentSrc || video.paused) return;
    stato.riproduzioneIniziata = true;
    stato.riproduciInAttesa = true;
    stato.posizioneInAttesa = null;
    stato.saltoScelto = null;
    pingaPosizione();
  });
  video.addEventListener("seeked", () => {
    if (video.seeking) return;
    stato.destinazioneSeekInCorso = null;
    pingaPosizione();
  });
  video.addEventListener("play", () => $$('[data-azione="play"]', root).forEach((b) => { b.innerHTML = PIC.pausa; b.setAttribute("aria-label", tr("player.pause", "Pause")); }));
  video.addEventListener("pause", () => $$('[data-azione="play"]', root).forEach((b) => { b.innerHTML = PIC.play; b.setAttribute("aria-label", tr("player.play", "Play")); }));
  // ⚙: Audio, Sottotitoli e Guarda su TV in un pannello; si chiude toccando fuori
  const pannello = $(".player-pannello", root), ingranaggio = $('[data-azione="ingranaggio"]', root);
  // Sul PC, come nell'app Android, le tracce hanno il loro pulsante; dove c'è solo l'ingranaggio il pannello resta intero.
  const tracce = $('[data-azione="tracce"]', root);
  const apriPannello = (aperto, parte = "") => {
    pannello.dataset.parte = parte;
    pannello.hidden = !aperto;
    ingranaggio.setAttribute("aria-expanded", String(aperto && parte !== "tracce"));
    tracce.setAttribute("aria-expanded", String(aperto && parte === "tracce"));
    if (aperto && root.classList.contains("player-pc")) {   // sopra il suo pulsante, senza uscire dallo schermo
      const b = (parte === "tracce" ? tracce : ingranaggio).getBoundingClientRect(), r = root.getBoundingClientRect(), l = pannello.offsetWidth;
      pannello.style.right = "auto";
      pannello.style.left = Math.max(14, Math.min(r.width - l - 14, b.left - r.left + b.width / 2 - l / 2)) + "px";
    }
  };
  // Esc chiude prima il pannello, poi lo schermo intero, poi il video.
  stato.chiudiPannello = () => {
    if (pannello.hidden) return false;
    const b = pannello.dataset.parte === "tracce" ? tracce : ingranaggio;
    apriPannello(false);
    b.focus({ preventScroll: true });
    return true;
  };
  for (const b of [ingranaggio, tracce]) b.addEventListener("click", (ev) => {
    ev.stopPropagation();
    const parte = !tracce.getClientRects().length ? "" : b === tracce ? "tracce" : "opzioni";
    apriPannello(pannello.hidden || pannello.dataset.parte !== parte, parte);
  });
  root.addEventListener("click", (ev) => { if (!pannello.hidden && !ev.target.closest(".player-pannello, [data-azione='ingranaggio'], [data-azione='tracce']")) apriPannello(false); });
  pannello.addEventListener("change", () => setTimeout(() => apriPannello(false), 150));
  // «Prossimo episodio» come nelle app di streaming: compare negli ultimi 30 secondi e, a fine episodio,
  // parte da solo dopo i secondi scelti (Annulla lo ferma). Resta visibile anche quando i comandi sono nascosti.
  const cartaProssimo = $(".player-prossimo", root), testoProssimo = $("[data-prossimo-testo]", root);
  let contoProssimo = null;
  const etichettaProssimo = () => {
    const p = stato.prossimo; if (!p) return "";
    return tr("player.next_episode_prefix", "Next episode: ") + sxey(p.st, p.ep) + (p.saltati ? " · " + tr("player.missing_before", "{count} missing before it").replace("{count}", p.saltati) : p.titolo ? " · " + p.titolo : "");
  };
  function nascondiProssimo() { clearInterval(contoProssimo); contoProssimo = null; cartaProssimo.hidden = true; aggiornaAzioniPip(); }
  stato.nascondiProssimo = nascondiProssimo;
  const vaiAlProssimo = () => { nascondiProssimo(); const b = $('[data-azione="successivo"]', root); if (!b.hidden) b.click(); };
  $("[data-prossimo-vai]", root).addEventListener("click", vaiAlProssimo);
  $("[data-prossimo-annulla]", root).addEventListener("click", () => { stato.prossimoAnnullato = true; nascondiProssimo(); });
  video.addEventListener("timeupdate", () => {
    if (root.classList.contains("in-errore") || !stato.prossimo || stato.prossimoAnnullato || contoProssimo || !video.currentSrc) return;
    const durata = Number(stato.info?.durata_secondi) || video.duration;
    const resto = durata - (stato.offset + video.currentTime);
    // con i titoli di coda conosciuti la carta compare lì; altrimenti negli ultimi 30 secondi
    const coda = (stato.info?.segmenti || []).find((x) => x.tipo === "coda");
    const pos = stato.offset + video.currentTime;
    const mostra = Number.isFinite(resto) && resto > 0 && (coda ? pos >= coda.inizio : resto <= 30);
    if (mostra && cartaProssimo.hidden) testoProssimo.textContent = etichettaProssimo();
    cartaProssimo.hidden = !mostra;
    aggiornaAzioniPip();
  });
  const posizioneDaProssimo = () => {
    const pos = stato.offset + video.currentTime, tutto = Number(stato.info?.durata_secondi) || 0;
    if (video.ended) return !tutto || pos >= tutto * .9;   // interrotto lontano dalla fine: l'episodio non è finito
    const coda = (stato.info?.segmenti || []).find((x) => x.tipo === "coda");
    if (coda) return pos >= coda.inizio;
    const durata = Number(stato.info?.durata_secondi) || video.duration;
    return Number.isFinite(durata) && durata - pos <= 30;
  };
  const avviaContoProssimo = () => {
    if (cercaPosizione() || root.classList.contains("in-errore") || !stato.prossimo || stato.prossimoAnnullato || stato.chiuso || contoProssimo || !posizioneDaProssimo()) return;
    let secondi = stato.prossimo.saltati ? 0 : COMANDI.prossimo_dopo;   // oltre un buco nella storia si va solo scegliendolo
    cartaProssimo.hidden = false;
    aggiornaAzioniPip();
    if (!secondi) { testoProssimo.textContent = etichettaProssimo(); return; }   // parte solo se lo si sceglie
    testoProssimo.textContent = etichettaProssimo() + " · " + tr("player.starts_in", "starts in {seconds}s").replace("{seconds}", secondi);
    contoProssimo = setInterval(() => {
      if (stato.chiuso) return nascondiProssimo();
      if (cercaPosizione()) return;
      if (!posizioneDaProssimo()) return nascondiProssimo();
      secondi -= 1;
      if (secondi <= 0) return vaiAlProssimo();
      testoProssimo.textContent = etichettaProssimo() + " · " + tr("player.starts_in", "starts in {seconds}s").replace("{seconds}", secondi);
    }, 1000);
  };
  video.addEventListener("ended", avviaContoProssimo);
  video.addEventListener("seeked", () => {
    if (!posizioneDaProssimo()) nascondiProssimo();
  });
  // Nel riquadro PiP: durante sigla/riassunto il pulsante di sinistra diventa «Salta sigla»; quando compare il
  // prossimo episodio quello di destra diventa «Prossimo episodio». App Android: pulsanti del riquadro;
  // browser: Media Session («skipad» e «nexttrack»).
  let azioniPipAttuali = "";
  function aggiornaAzioniPip() {
    const salta = $("[data-salta]", root);
    const modo = salta && !salta.hidden ? "sigla:" + (salta.dataset.tipo || "sigla")
      : (!cartaProssimo.hidden && stato.prossimo && !stato.prossimoAnnullato ? "prossimo" : "normale");
    if (modo === azioniPipAttuali) return;
    azioniPipAttuali = modo;
    android("azioniPip", modo);
    if ("mediaSession" in navigator) {
      try { navigator.mediaSession.setActionHandler("skipad", modo.startsWith("sigla") ? () => salta.click() : null); } catch (e) { /* non supportata */ }
    }
  }
  stato.aggiornaAzioniPip = () => aggiornaAzioniPip();
  // Sigla, riassunto e titoli di coda (core/segmenti.py): «Salta sigla» / «Salta riassunto» mentre
  // scorrono; all'inizio dei titoli di coda parte il conto del prossimo episodio.
  const pulsanteSalta = $("[data-salta]", root);
  const segmenti = (tipo) => (stato.info?.segmenti || []).filter((s) => !tipo || s.tipo === tipo);
  pulsanteSalta.addEventListener("click", () => {
    const s = segmenti().find((x) => x.tipo === pulsanteSalta.dataset.tipo && x.inizio === Number(pulsanteSalta.dataset.inizio));
    pulsanteSalta.hidden = true;
    const tutto = Number(stato.info?.durata_secondi) || 0;
    if (s && s.tipo === "coda" && tutto && tutto - s.fine < 15) { stato.finitoPrima = tutto; chiudiPlayer(); return; }
    if (s) vaiAlSecondo(Math.min(s.fine, (Number(stato.info?.durata_secondi) || Infinity) - 1));
  });
  // «Salta la sigla da sola» (scelta ricordata su questo dispositivo): appena parte la sigla si salta, con «Annulla»
  const saltaAuto = $("[data-player-salta-auto]", root);
  try { saltaAuto.checked = COMANDI.salta_sigle; const mia = localStorage.getItem("mycinema-salta-auto"); if (mia !== null) saltaAuto.checked = mia === "1"; } catch (e) { /* niente */ }
  saltaAuto.addEventListener("change", () => { try { localStorage.setItem("mycinema-salta-auto", saltaAuto.checked ? "1" : "0"); } catch (e) { /* niente */ } });
  collegaFormato(root, $(".player-video", root));
  const sigleSaltate = new Set();
  const avvisoSaltata = document.createElement("div");
  avvisoSaltata.className = "player-saltata"; avvisoSaltata.hidden = true;
  avvisoSaltata.innerHTML = '<span>Sigla saltata</span><button type="button" class="bp">Annulla</button>';
  root.appendChild(avvisoSaltata);
  let timerSaltata = null, ultimaSaltata = null;
  $("button", avvisoSaltata).addEventListener("click", (e) => {
    e.stopPropagation();
    avvisoSaltata.hidden = true;
    if (ultimaSaltata) vaiAlSecondo(ultimaSaltata.inizio);
  });
  video.addEventListener("timeupdate", () => {
    if (root.classList.contains("in-errore") || !saltaAuto.checked || !video.currentSrc || video.paused) return;
    const pos = stato.offset + video.currentTime;
    const s = segmenti("sigla").find((x) => pos >= x.inizio && pos < x.fine - 2);
    if (!s || sigleSaltate.has(s.inizio)) return;
    sigleSaltate.add(s.inizio);   // una volta sola: con «Annulla» la sigla si può guardare
    ultimaSaltata = s;
    vaiAlSecondo(Math.min(s.fine, (Number(stato.info?.durata_secondi) || Infinity) - 1));
    avvisoSaltata.hidden = false;
    clearTimeout(timerSaltata);
    timerSaltata = setTimeout(() => { avvisoSaltata.hidden = true; }, 5000);
  });
  video.addEventListener("timeupdate", () => {
    if (root.classList.contains("in-errore") || !video.currentSrc) return;
    const pos = stato.offset + video.currentTime;
    // Senza un episodio dopo (film, fine della serie) si saltano anche i titoli di coda; una scena che viene dopo resta.
    const s = segmenti().find((x) => (x.tipo === "sigla" || x.tipo === "riassunto" || (x.tipo === "coda" && !stato.prossimo)) && pos >= x.inizio && pos < x.fine - 1);
    if (s) {
      pulsanteSalta.textContent = (s.tipo === "sigla" ? tr("player.skip_intro", "Skip intro") : s.tipo === "coda" ? tr("player.skip_credits", "Skip credits") : tr("player.skip_recap", "Skip recap")) + " ⏭";
      pulsanteSalta.dataset.tipo = s.tipo; pulsanteSalta.dataset.inizio = String(s.inizio);
    }
    pulsanteSalta.hidden = !s;
    aggiornaAzioniPip();
    const coda = segmenti("coda")[0];
    if (coda && pos >= coda.inizio && pos < coda.fine) avviaContoProssimo();
  });
  // Telefono in orizzontale (schermo basso): i comandi stanno sopra il video e si nascondono da soli.
  // La classe ha effetto solo con la regola CSS per schermi bassi; sul PC non cambia niente.
  let timerComandi = null, eraNascosto = false;
  const sovrapposti = () => matchMedia("(max-height: 560px), (min-width: 641px) and (pointer: fine)").matches || PC_PIENO
    || (root.classList.contains("player-pc") && matchMedia("(pointer: fine)").matches);   // comandi sopra il video
  const mostraComandi = () => {
    root.classList.remove("comandi-nascosti");
    clearTimeout(timerComandi);
    timerComandi = setTimeout(() => {
      if (!video.paused && !stato.chiuso && !root.classList.contains("in-errore") && !cercaPosizione()
          && (sovrapposti() || matchMedia("(pointer: fine)").matches)
          && $(".player-pannello", root).hidden &&
          !root.querySelector(".player-comandi :focus-visible")) root.classList.add("comandi-nascosti");
    }, 3000);
  };
  root.addEventListener("pointerdown", () => { eraNascosto = root.classList.contains("comandi-nascosti"); mostraComandi(); });
  root.addEventListener("pointermove", (ev) => { if (ev.pointerType === "mouse") mostraComandi(); });
  video.addEventListener("click", () => {
    if (!pannello.hidden) return;   // con il pannello ⚙ aperto il tocco lo chiude soltanto
    if (sovrapposti()) {
      // comandi sopra il video: il tocco li mostra o li nasconde, la pausa si fa col pulsante al centro
      if (eraNascosto) { eraNascosto = false; return; }
      if (!video.paused) { clearTimeout(timerComandi); root.classList.add("comandi-nascosti"); }
      return;
    }
    if (video.paused) video.play().catch(() => {}); else video.pause();
  });
  video.addEventListener("play", mostraComandi);
  let fermoDa = 0;
  video.addEventListener("pause", () => { fermoDa = Date.now(); });
  video.addEventListener("play", () => {
    const indietro = fermoDa && COMANDI.torna_indietro !== false && !stato.inSeek ? quantoIndietro((Date.now() - fermoDa) / 1000) : 0;
    fermoDa = 0;
    if (indietro) saltaDi(-indietro);
  });
  barra.addEventListener("pointermove", (ev) => {
    const r = barra.getBoundingClientRect();
    if (!stato.inSeek) anteprimaBarra(Math.max(0, Math.min(1, (ev.clientX - r.left) / r.width)));
  });
  for (const ev of ["pointerleave", "pointerup", "pointercancel", "blur"]) barra.addEventListener(ev, () => anteprimaBarra(null));
  video.addEventListener("playing", mostraComandi);   // i 3 secondi partono dall'immagine, non dal caricamento
  video.addEventListener("pause", () => { clearTimeout(timerComandi); root.classList.remove("comandi-nascosti"); });

  // --- Telefono: scorrendo in verticale a sinistra si regola la luminosità, a destra il volume ---
  // Una pagina web non può cambiare la luminosità del telefono: si schiarisce o scurisce l'immagine del video.
  const indicatore = $(".player-indicatore", root);
  let timerIndicatore = null, gesto = null, gestoFatto = false;
  // Nell'app Android si regola la luminosità VERA dello schermo (0,01–1) e il volume di sistema.
  const LUM_MIN = ANDROID ? 0.01 : 0.2, LUM_MAX = ANDROID ? 1 : 1.5;
  let luminosita = 1;
  if (ANDROID) { const l = Number(android("luminositaAttuale")); luminosita = l > 0 ? l : 0.5; }
  else { try { const l = parseFloat(localStorage.getItem("mycinema-luminosita")); if (l >= LUM_MIN && l <= LUM_MAX) luminosita = l; } catch (e) { /* niente */ } }
  const applicaLuminosita = () => {
    if (ANDROID) { android("luminosita", luminosita); return; }
    video.style.filter = luminosita === 1 ? "" : `brightness(${luminosita.toFixed(2)})`;
  };
  if (!ANDROID) applicaLuminosita();
  const mostraIndicatore = (tipo, frazione, testo) => {
    $("[data-indicatore-icona]", indicatore).innerHTML = tipo === "luce" ? PIC.sole : PIC.volume;
    $("[data-indicatore-livello]", indicatore).style.height = Math.round(Math.max(0, Math.min(1, frazione)) * 100) + "%";
    $("[data-indicatore-testo]", indicatore).textContent = testo;
    indicatore.classList.toggle("a-destra", tipo === "volume");
    indicatore.hidden = false;
    clearTimeout(timerIndicatore);
    timerIndicatore = setTimeout(() => { indicatore.hidden = true; }, 900);
  };
  root.addEventListener("touchstart", (e) => {
    gesto = null;
    if (root.classList.contains("bloccato") || root.classList.contains("mini") || e.touches.length !== 1) return;
    if (e.target.closest("button, input, select, label, .player-prossimo, .player-errore, .player-pannello")) return;
    const t = e.touches[0], r = root.getBoundingClientRect();
    // i bordi in alto e in basso sono dei gesti di sistema (tendina, barra di navigazione)
    if (t.clientY < r.top + 36 || t.clientY > r.bottom - 36) return;
    // Only the outer quarters: in the middle a swipe does nothing, so an accidental touch changes nothing.
    const dove = (t.clientX - r.left) / r.width, sinistra = dove < .25;
    if (!sinistra && dove <= .75) return;
    gesto = { x: t.clientX, y: t.clientY, altezza: r.height, tipo: sinistra ? "luce" : "volume", attivo: false,
              inizio: sinistra ? luminosita : (ANDROID ? Number(android("volumeAttuale")) || 0 : video.volume) };
  }, { passive: true });
  root.addEventListener("touchmove", (e) => {
    if (!gesto || e.touches.length !== 1) return;
    const t = e.touches[0], dx = t.clientX - gesto.x, dy = gesto.y - t.clientY;
    if (!gesto.attivo) {
      if (Math.abs(dy) < 14 || Math.abs(dy) < Math.abs(dx) * 1.5) return;
      gesto.attivo = true; gesto.y = t.clientY; gestoFatto = true;
      return;
    }
    e.preventDefault();
    const passo = dy / Math.max(160, gesto.altezza * 0.75);
    if (gesto.tipo === "luce") {
      luminosita = Math.max(LUM_MIN, Math.min(LUM_MAX, gesto.inizio + passo * (LUM_MAX - LUM_MIN)));
      if (!ANDROID && Math.abs(luminosita - 1) < 0.04) luminosita = 1;   // aggancio al valore normale
      applicaLuminosita();
      mostraIndicatore("luce", (luminosita - LUM_MIN) / (LUM_MAX - LUM_MIN), Math.round(luminosita * 100) + "%");
    } else {
      const v = Math.max(0, Math.min(1, gesto.inizio + passo));
      if (ANDROID) {
        android("volume", v);
        mostraIndicatore("volume", v, Math.round(v * 100) + "%");
        return;
      }
      video.volume = v; video.muted = v === 0;
      const vol = $('[data-azione="volume"]', root); if (vol) vol.value = String(v);
      // iPhone: il volume del video lo decidono solo i tasti
      if (Math.abs(video.volume - v) > 0.01) mostraIndicatore("volume", 1, "Usa i tasti del volume");
      else mostraIndicatore("volume", v, Math.round(v * 100) + "%");
    }
  }, { passive: false });
  const fineGesto = () => {
    if (gesto && gesto.attivo && gesto.tipo === "luce" && !ANDROID) { try { localStorage.setItem("mycinema-luminosita", String(luminosita)); } catch (e) { /* niente */ } }
    gesto = null;
    setTimeout(() => { gestoFatto = false; }, 350);
  };
  root.addEventListener("touchend", fineGesto, { passive: true });
  root.addEventListener("touchcancel", fineGesto, { passive: true });
  video.addEventListener("click", (e) => { if (gestoFatto) { e.stopImmediatePropagation(); gestoFatto = false; } }, true);
  // Doppio tocco sul video: a sinistra −10 s, a destra +10 s (come su YouTube/Netflix), con un segnale sul lato
  let ultimoTocco = { t: 0, lato: "" };
  const segnaleDoppio = document.createElement("div");
  segnaleDoppio.className = "player-doppio"; segnaleDoppio.hidden = true;
  root.appendChild(segnaleDoppio);
  let timerDoppio = null;
  video.addEventListener("click", (e) => {
    if (root.classList.contains("mini") || root.classList.contains("bloccato") || !matchMedia("(pointer: coarse)").matches) return;
    const r = video.getBoundingClientRect();
    const x = e.clientX - r.left;
    const lato = x < r.width * 0.4 ? "sx" : x > r.width * 0.6 ? "dx" : "";
    const ora = Date.now();
    if (lato && ultimoTocco.lato === lato && ora - ultimoTocco.t < 320) {
      e.stopImmediatePropagation();
      ultimoTocco = { t: 0, lato: "" };
      const passo = lato === "sx" ? -COMANDI.salto : COMANDI.salto;
      saltaDi(passo);
      segnaleDoppio.className = "player-doppio " + lato;
      segnaleDoppio.innerHTML = segnoSalto(lato === "sx" ? -1 : 1) + "<span>" + (lato === "sx" ? "−" : "+") + COMANDI.salto + " s" + "</span>";
      segnaleDoppio.hidden = false;
      clearTimeout(timerDoppio);
      timerDoppio = setTimeout(() => { segnaleDoppio.hidden = true; }, 650);
      return;
    }
    ultimoTocco = { t: ora, lato };
  }, true);
  video.addEventListener("click", (e) => {
    if (!root.classList.contains("mini")) return;
    e.stopImmediatePropagation();
    if (miniTrascinato) { miniTrascinato = false; return; }   // era un trascinamento, non un tocco
    riduciPlayer(false);
  }, true);
  // Mini-player: si trascina dove si vuole; scorrendolo di lato con decisione si chiude (come su YouTube)
  let miniTocco = null, miniTrascinato = false;
  const miniSposta = { x: 0, y: 0 };
  const applicaSposta = (x, y) => { root.style.transform = (x || y) ? `translate(${x}px, ${y}px)` : ""; };
  root.addEventListener("touchstart", (e) => {
    if (!root.classList.contains("mini") || e.touches.length !== 1 || e.target.closest("button")) { miniTocco = null; return; }
    const t = e.touches[0];
    miniTocco = { x: t.clientX, y: t.clientY, t: Date.now(), dx: 0, dy: 0 };
    root.style.transition = "none";
  }, { passive: true });
  root.addEventListener("touchmove", (e) => {
    if (!miniTocco) return;
    const t = e.touches[0];
    miniTocco.dx = t.clientX - miniTocco.x; miniTocco.dy = t.clientY - miniTocco.y;
    if (Math.abs(miniTocco.dx) + Math.abs(miniTocco.dy) < 8) return;
    miniTrascinato = true;
    e.preventDefault();
    applicaSposta(miniSposta.x + miniTocco.dx, miniSposta.y + miniTocco.dy);
    root.style.opacity = String(Math.max(0.35, 1 - Math.abs(miniTocco.dx) / 400));
  }, { passive: false });
  const fineMini = () => {
    if (!miniTocco) return;
    const { dx, dy, t } = miniTocco;
    miniTocco = null;
    root.style.transition = "transform .2s ease, opacity .2s ease";
    const veloce = Date.now() - t < 300 && Math.abs(dx) > 60;
    if (miniTrascinato && Math.abs(dx) > Math.abs(dy) * 1.5 && (Math.abs(dx) > 150 || veloce)) {
      applicaSposta(miniSposta.x + (dx > 0 ? 500 : -500), miniSposta.y + dy);
      root.style.opacity = "0";
      setTimeout(() => chiudiPlayer(), 200);
      return;
    }
    root.style.opacity = "";
    if (!miniTrascinato) return;
    // resta dove l'hai lasciato, ma sempre dentro lo schermo
    const r = root.getBoundingClientRect();
    const margine = 8;
    let x = miniSposta.x + dx, y = miniSposta.y + dy;
    if (r.left < margine) x += margine - r.left;
    if (r.right > innerWidth - margine) x -= r.right - (innerWidth - margine);
    if (r.top < margine) y += margine - r.top;
    if (r.bottom > innerHeight - margine) y -= r.bottom - (innerHeight - margine);
    miniSposta.x = x; miniSposta.y = y;
    applicaSposta(x, y);
    setTimeout(() => { miniTrascinato = false; }, 350);
  };
  root.addEventListener("touchend", fineMini, { passive: true });
  root.addEventListener("touchcancel", fineMini, { passive: true });

  // --- Riquadro sopra le altre app (Picture-in-Picture): Chrome/Android/PC con l'API standard, iPhone con Safari ---
  const pipStandard = !!(document.pictureInPictureEnabled && video.requestPictureInPicture);
  const pipSafari = typeof video.webkitSupportsPresentationMode === "function" && video.webkitSupportsPresentationMode("picture-in-picture");
  const pipFinestra = root.classList.contains("player-pc") && !!window.documentPictureInPicture?.requestWindow;
  $('[data-azione="pip"]', root).hidden = !(pipStandard || pipSafari || pipFinestra || android("pipDisponibile"));
  let finestraPip = null;
  const inPip = () => !!finestraPip || document.pictureInPictureElement === video || video.webkitPresentationMode === "picture-in-picture";
  stato.inPip = inPip;
  const apriPipFinestra = async () => {
    const finestra = await window.documentPictureInPicture.requestWindow({width: 480, height: 320});
    if (stato.chiuso || PLAYER !== stato) { finestra.close(); return; }
    const palco = video.parentElement, prima = video.nextSibling;
    finestraPip = finestra;
    const doc = finestra.document;
    doc.title = stato.nome;
    const stile = doc.createElement("style");
    stile.textContent = "body{margin:0;background:#050508;color:white;display:flex;flex-direction:column;height:100dvh;font:14px system-ui}video{width:100%;height:100%;min-height:0;object-fit:contain;flex:1;background:#000}.comandi{display:flex;gap:6px;justify-content:center;padding:6px}button{background:#24242b;color:white;border:1px solid #555;border-radius:8px;min-height:34px;cursor:pointer}";
    doc.head.appendChild(stile);
    const comandi = doc.createElement("div");
    comandi.className = "comandi";
    const comando = (titolo, icona, fn) => {
      const b = doc.createElement("button");
      b.textContent = icona;
      b.setAttribute("aria-label", titolo);
      b.addEventListener("click", fn);
      comandi.appendChild(b);
      return b;
    };
    comando(nomeSalto(-1), "−" + COMANDI.salto, () => saltaDi(-COMANDI.salto));
    const pausa = comando(tr("player.pause", "Pause"), "⏯", () => {
      if (video.paused) video.play().catch(() => {}); else video.pause();
    });
    comando(nomeSalto(1), "+" + COMANDI.salto, () => saltaDi(COMANDI.salto));
    comando(tr("player.pip", "Picture in Picture") + " ↩", "↩", () => finestra.close());
    const aggiorna = () => pausa.setAttribute("aria-label", video.paused ? tr("web.guarda", "Play") : tr("player.pause", "Pause"));
    video.addEventListener("play", aggiorna);
    video.addEventListener("pause", aggiorna);
    finestra.addEventListener("pagehide", () => {
      finestraPip = null;
      video.removeEventListener("play", aggiorna);
      video.removeEventListener("pause", aggiorna);
      if (!stato.chiuso && PLAYER === stato) {
        palco.insertBefore(video, prima);
        root.hidden = false;
        root.classList.remove("pip-finestra");
        root.dispatchEvent(new PointerEvent("pointermove", {pointerType: "mouse"}));
      }
    }, {once: true});
    doc.body.append(video, comandi);
    root.hidden = true;
    root.classList.add("pip-finestra");
    aggiorna();
  };
  stato.chiudiPipFinestra = () => finestraPip?.close();
  const attivaPip = async () => {
    if (ANDROID) { android("pip"); return; }
    try {
      if (inPip()) {
        if (finestraPip) finestraPip.close();
        else if (document.exitPictureInPicture && document.pictureInPictureElement) await document.exitPictureInPicture();
        else if (pipSafari) video.webkitSetPresentationMode("inline");
        return;
      }
      if (pipStandard) await video.requestPictureInPicture();
      else if (pipFinestra) await apriPipFinestra();
      else if (pipSafari) video.webkitSetPresentationMode("picture-in-picture");
    } catch (e) { mostraIndicatore("volume", 0, tr("player.pip_unavailable", "Picture-in-Picture unavailable")); }
  };
  // Barra di avanzamento nel riquadro: compare per qualche secondo (entrando nel PiP, dopo ±10/pausa) e resta
  // visibile solo in pausa; mentre il video va scompare, come i comandi del player.
  let timerBarraPip = null;
  const mostraBarraPip = (secondi = 3) => {
    root.classList.add("pip-barra-visibile");
    clearTimeout(timerBarraPip);
    timerBarraPip = setTimeout(() => { if (!video.paused) root.classList.remove("pip-barra-visibile"); }, secondi * 1000);
  };
  stato.mostraBarraPip = mostraBarraPip;
  video.addEventListener("pause", () => { if (root.classList.contains("in-pip")) { clearTimeout(timerBarraPip); root.classList.add("pip-barra-visibile"); } });
  video.addEventListener("play", () => { if (root.classList.contains("in-pip")) mostraBarraPip(2); });
  stato.pipAndroid = (e) => {
    const dentro = !!(e && e.detail);
    root.classList.toggle("in-pip", dentro);
    if (dentro) mostraBarraPip(3); else { clearTimeout(timerBarraPip); root.classList.remove("pip-barra-visibile"); }
  };
  window.addEventListener("mycinema-pip", stato.pipAndroid);
  // Tornando dal riquadro il player torna a schermo intero e in orizzontale sul telefono. Il browser però lo concede
  // solo dopo un tocco: se non riesce da solo compare un grande pulsante «Tocca per tornare a schermo intero».
  const tornaPieno = document.createElement("button");
  tornaPieno.type = "button";
  tornaPieno.className = "player-torna-pieno";
  tornaPieno.hidden = true;
  tornaPieno.innerHTML = PIC.schermo + "<span>" + tr("player.tap_return_fullscreen", "Tap to return to full screen") + "</span>";
  root.appendChild(tornaPieno);
  tornaPieno.addEventListener("click", (e) => {
    e.stopPropagation();
    tornaPieno.hidden = true;
    schermoInteroOrizzontale(root, true);
  });
  const ripristinaPieno = () => {
    if (stato.chiuso || !matchMedia("(pointer: coarse)").matches || ANDROID) return;
    if (!stato.soloSchermoIntero && !appSchermoIntero()) return;
    schermoInteroOrizzontale(root, true);
    setTimeout(() => {
      if (stato.chiuso || inPip()) return;
      const pieno = !!document.fullscreenElement || appSchermoIntero();
      const verticale = matchMedia("(orientation: portrait)").matches;
      tornaPieno.hidden = pieno && !verticale;
    }, 500);
  };
  stato.ripristinaPieno = ripristinaPieno;
  video.addEventListener("leavepictureinpicture", ripristinaPieno);
  document.addEventListener("fullscreenchange", () => { if (document.fullscreenElement) tornaPieno.hidden = true; });
  const quandoRuota = () => { if (!matchMedia("(orientation: portrait)").matches && (document.fullscreenElement || appSchermoIntero())) tornaPieno.hidden = true; };
  window.addEventListener("orientationchange", quandoRuota);
  window.addEventListener("resize", quandoRuota);

  // --- Blocco della rotazione: orizzontale bloccato (predefinito) oppure rotazione libera, ricordata sul telefono ---
  const bRotazione = $('[data-azione="rotazione"]', root);
  const mostraRotazione = () => {
    const libera = rotazioneLibera();
    bRotazione.innerHTML = libera ? PIC.rotazione : PIC.rotazioneBloccata;
    bRotazione.setAttribute("aria-pressed", String(!libera));
    bRotazione.setAttribute("aria-label", libera ? tr("player.rotation_free_aria", "Rotation unlocked: tap to lock to landscape") : tr("player.rotation_locked_aria", "Locked to landscape: tap to unlock rotation"));
    bRotazione.title = libera ? tr("player.rotation_free", "Rotation unlocked") : tr("player.rotation_locked_short", "Locked to landscape");
  };
  const cambiaRotazione = () => {
    const libera = !rotazioneLibera();
    try { localStorage.setItem("mycinema-rotazione-libera", libera ? "1" : "0"); } catch (e) { /* niente */ }
    applicaRotazione();
    mostraRotazione();
    mostraIndicatore("volume", 0, libera ? tr("player.rotation_free", "Rotation unlocked") : tr("player.landscape", "Landscape"));
    $("[data-indicatore-icona]", indicatore).innerHTML = libera ? PIC.rotazione : PIC.rotazioneBloccata;
  };
  mostraRotazione();

  // --- Mini-player: il video continua in un riquadro nell'angolo e si può usare il resto di MyCinema ---
  // (come su YouTube). Un tocco sul riquadro lo riporta a schermo intero; la X lo chiude.
  const riduciPlayer = (si) => {
    if (stato.chiuso || si === root.classList.contains("mini")) return;
    stato.mini = si;
    root.classList.toggle("mini", si);
    root.style.transition = ""; root.style.opacity = "";
    applicaSposta(si ? miniSposta.x : 0, si ? miniSposta.y : 0);
    if (si) {
      if (PC_PIENO) schermoInteroPc(false);
      $(".player-pannello", root).hidden = true;
      if (root.classList.contains("bloccato")) bloccaTocchi(false);
      root.classList.remove("telefono-pieno", "comandi-nascosti");
      stato.voceIndietro = false;   // Indietro torna a navigare tra le pagine, non chiude il video
      if (ANDROID) android("schermoIntero", false);
      else {
        try { screen.orientation?.unlock?.(); } catch (e) { /* niente */ }
        if (document.fullscreenElement && document.exitFullscreen) document.exitFullscreen().catch(() => {});
      }
    } else {
      const telefono = matchMedia("(pointer: coarse)").matches;
      schermoInteroOrizzontale(root, telefono);
      mostraComandi();
    }
  };
  stato.riduciPlayer = riduciPlayer;

  // --- Blocco dei tocchi: niente pausa o salti per sbaglio; un tocco mostra il lucchetto per sbloccare ---
  const blocco = $(".player-blocco", root), avvisoBlocco = $(".player-blocco-avviso", blocco);
  let timerBlocco = null;
  const mostraSblocca = () => {
    avvisoBlocco.hidden = false;
    clearTimeout(timerBlocco);
    timerBlocco = setTimeout(() => { avvisoBlocco.hidden = true; }, 2500);
  };
  const bloccaTocchi = (si) => {
    root.classList.toggle("bloccato", si);
    blocco.hidden = !si;
    $(".player-pannello", root).hidden = true;
    if (si) { if (root.contains(document.activeElement)) document.activeElement.blur(); mostraSblocca(); }
    else { avvisoBlocco.hidden = true; clearTimeout(timerBlocco); mostraComandi(); }
  };
  stato.bloccaTocchi = bloccaTocchi;
  blocco.addEventListener("click", (e) => {
    if (e.target.closest(".player-sblocca")) { bloccaTocchi(false); return; }
    mostraSblocca();
  });
  // Passando a un'altra app il browser può «congelare» la pagina (pagehide con persisted): la sessione resta aperta,
  // si salva solo la posizione. La sessione si chiude solo quando la pagina viene davvero chiusa.
  stato.pagehide = (e) => {
    if (!stato.sid) return;
    if (e && e.persisted) { pingaPosizione(true); return; }
    chiudiSessionePlayer(stato.sid, true, stato.destinazioneSeekInCorso ?? posizioneFinalePlayer(stato), false, false, prossimaSequenzaPlayer(stato));
  };
  // Tornando nell'app: se intanto la sessione è scaduta (timer fermi in sottofondo) o il video si è perso,
  // riparte da solo dal punto in cui eri, invece dello schermo nero a 0:00.
  let ripresaInCorso = false;
  const controllaRitorno = async () => {
    if (document.hidden || stato.chiuso || PLAYER !== stato || ripresaInCorso || !stato.sid) return;
    ripresaInCorso = true;
    const sid = stato.sid;
    try {
      let viva = true;
      try {
        const r = await fetch(conChiave("/api/video/ping?sid=" + encodeURIComponent(sid)), { method: "POST" });
        viva = r.ok;
      } catch (e) { viva = false; }
      await new Promise((ok) => setTimeout(ok, 600));
      if (stato.chiuso || PLAYER !== stato || stato.sid !== sid || stato.riprovaInCorso) return;
      const perso = !!video.error || video.readyState === 0 || !video.currentSrc;
      if (!viva || perso) await riprova();
      if (appSchermoIntero() && matchMedia("(pointer: coarse)").matches) schermoInteroOrizzontale(root, true);
    } finally { ripresaInCorso = false; }
  };
  // Schermo acceso durante la visione (anche nel riquadro PiP sopra MyCinema): Screen Wake Lock, dove esiste.
  // Il browser lo toglie quando la pagina va in sottofondo: si richiede di nuovo al ritorno, se il video è in corso.
  stato.blocchiSchermo = null;
  const tieniAcceso = async () => {
    if (ANDROID) { if (!stato.chiuso && !video.paused) { android("schermoAcceso", true); android("videoInCorso", true); } return; }
    if (stato.chiuso || video.paused || document.hidden || stato.blocchiSchermo || !navigator.wakeLock) return;
    try {
      stato.blocchiSchermo = await navigator.wakeLock.request("screen");
      stato.blocchiSchermo.addEventListener("release", () => { stato.blocchiSchermo = null; });
    } catch (e) { stato.blocchiSchermo = null; }
  };
  const lasciaSpegnere = () => {
    if (ANDROID) { android("schermoAcceso", false); android("videoInCorso", false); }
    const b = stato.blocchiSchermo; stato.blocchiSchermo = null;
    if (b) b.release().catch(() => {});
  };
  stato.lasciaSpegnere = lasciaSpegnere;
  video.addEventListener("playing", tieniAcceso);
  const lasciaSpegnereSeFermo = () => {
    if (PLAYER === stato && !stato.chiuso && (video.paused || video.ended)) lasciaSpegnere();
  };
  video.addEventListener("pause", lasciaSpegnereSeFermo);
  video.addEventListener("ended", lasciaSpegnereSeFermo);
  stato.visibilita = () => {
    if (document.hidden) pingaPosizione(true); else { controllaRitorno(); tieniAcceso(); }
  };
  stato.pageshow = (e) => { if (e.persisted) controllaRitorno(); };
  document.addEventListener("visibilitychange", stato.visibilita);
  window.addEventListener("pageshow", stato.pageshow);
  window.addEventListener("pagehide", stato.pagehide);
  stato.tasti = (ev) => {
    if (PLAYER !== stato || ev.target.matches("input,textarea,select") && !(ev.key === "Escape" && ev.target.closest(".player-pannello"))) return;
    if (root.classList.contains("bloccato") && ev.key !== "Escape") { ev.preventDefault(); return; }
    if (ev.key === "Escape") { ev.preventDefault(); if (stato.chiudiPannello?.()) return; if (PC_PIENO) schermoInteroPc(false); else chiudiPlayer(); }
    else if (ev.key === " " || ev.key === "ArrowLeft" || ev.key === "ArrowRight" || ev.key.toLowerCase() === "f") {
      ev.preventDefault();
      if (ev.key === " ") video.paused ? video.play().catch(() => {}) : video.pause();
      else if (ev.key === "ArrowLeft") saltaDi(-COMANDI.salto);
      else if (ev.key === "ArrowRight") saltaDi(COMANDI.salto);
      else alternaSchermoIntero(root);
    }
  };
  // PC con cornice integrata: la barra alta del player (titolo) sposta la finestra; doppio clic la ingrandisce
  root.addEventListener("mousedown", (ev) => {
    const f = cornicePc();
    if (!f || ev.button !== 0 || PC_PIENO || stato.mini) return;
    if (!(ev.target === root || (ev.target instanceof Element && ev.target.closest(".player-titolo")))) return;
    if (ev.target === root && ev.clientY > 70) return;
    if (ev.detail >= 2) f.ingrandisci(); else f.trascina();
  });
  document.addEventListener("keydown", stato.tasti);
  if (anteprima) {
    impostaTracce({
      audio: [{ indice: 0, nome: "Italiano", lingua: "ita" }, { indice: 1, nome: "English", lingua: "eng" }],
      audio_selezionato: 0,
      sottotitoli: [
        { nome: "Italiano", lingua: "ita", url: "/api/video/risorsa?sid=demo&r=demo" },
        { nome: "Sottotitoli immagine", lingua: "ita", immagine: true, non_disponibile: true }
      ]
    });
    $('[data-azione="successivo"]', root).hidden = false;
    return;
  }
  await avviaFlusso(daCapo ? 0 : riprendi > 0 ? riprendi : null);
}
// App installata e aperta dall'icona: è già a schermo intero, quindi niente richiesta a Chrome (e niente suo avviso
// «trascina dall'alto…»). Basta bloccare l'orizzontale; il tasto Indietro chiude il player grazie a una voce di cronologia.
function rotazioneLibera() {
  try { return localStorage.getItem("mycinema-rotazione-libera") === "1"; } catch (e) { return false; }
}
// Applica la scelta: nell'app Android lo fa l'app; nel browser serve lo schermo intero (o l'app installata).
function applicaRotazione() {
  const libera = rotazioneLibera();
  if (ANDROID) { android("rotazioneLibera", libera); return; }
  try {
    if (libera) screen.orientation?.unlock?.();
    else { const l = screen.orientation?.lock?.("landscape"); if (l && l.catch) l.catch(() => {}); }
  } catch (e) { /* niente */ }
}
function appSchermoIntero() {
  if (ANDROID) return true;   // nell'app Android lo schermo intero lo gestisce l'app, senza chiederlo al browser
  try { return matchMedia("(display-mode: fullscreen)").matches; } catch (e) { return false; }
}
function schermoInteroOrizzontale(el, telefono = false) {
  if (appSchermoIntero()) {
    // il player viene registrato subito dopo questa chiamata: si aspetta la fine del codice in corso
    if (telefono) queueMicrotask(() => {
      if (!PLAYER || PLAYER.root !== el || PLAYER.chiuso) return;
      el.classList.add("telefono-pieno");
      if (!PLAYER.voceIndietro) {
        try { history.pushState({ mycinemaPlayer: true }, "", location.href); PLAYER.voceIndietro = true; } catch (e) { /* niente */ }
      }
    });
    if (ANDROID) { if (telefono) { android("rotazioneLibera", rotazioneLibera()); android("schermoIntero", true); } return; }
    applicaRotazione();
    return;
  }
  try {
    if (!el.requestFullscreen) {
      const video = el.querySelector("video");
      if (video?.readyState && typeof video.webkitEnterFullscreen === "function") video.webkitEnterFullscreen();
      return;
    }
    const p = el.requestFullscreen({ navigationUI: "hide" });
    if (p && p.then) p.then(() => {
      // sul telefono il player vive solo a schermo intero e in orizzontale: uscendo (Indietro) si chiude
      if (telefono && PLAYER && PLAYER.root === el) { PLAYER.soloSchermoIntero = true; el.classList.add("telefono-pieno"); }
      if (rotazioneLibera()) return undefined;
      return screen.orientation?.lock?.("landscape");
    }).catch(() => {});
  } catch (e) { /* schermo intero non disponibile: resta nella pagina */ }
}
window.addEventListener("popstate", () => {
  if (PLAYER && PLAYER.voceIndietro && !PLAYER.chiuso && !PLAYER.mini) { PLAYER.voceIndietro = false; chiudiPlayer(); }
});
document.addEventListener("fullscreenchange", () => {
  if (!document.fullscreenElement && PLAYER && PLAYER.soloSchermoIntero && !PLAYER.chiuso && !PLAYER.mini) {
    // passando al riquadro (PiP) il browser esce dallo schermo intero: il video deve continuare
    if (PLAYER.inPip && PLAYER.inPip()) return;
    setTimeout(() => { if (PLAYER && !PLAYER.chiuso && !(PLAYER.inPip && PLAYER.inPip()) && !document.fullscreenElement) chiudiPlayer(); }, 250);
  }
});
// Finestra di MyCinema sul PC (cornice integrata): lo schermo intero del browser riempirebbe solo la finestra,
// quindi lo chiede alla finestra stessa, che copre tutto il monitor.
let PC_PIENO = false;
function cornicePc() { return document.body.classList.contains("cornice") && window.pywebview && window.pywebview.api; }
async function schermoInteroPc(si) {
  const f = cornicePc();
  if (!f || !f.schermo_intero) return false;
  // lo stato vero lo decide la finestra (Python): dopo ogni cambio si rilegge, così non si disallinea mai
  try { await f.schermo_intero(!!si); } catch (e) { /* niente */ }
  try { PC_PIENO = !!(await f.schermo_intero_stato()); } catch (e) { PC_PIENO = false; }
  document.body.classList.toggle("pc-pieno", PC_PIENO);
  if (PLAYER && PLAYER.root) PLAYER.root.dispatchEvent(new PointerEvent("pointermove", { pointerType: "mouse" }));
  return true;
}
function alternaSchermoIntero(root) {
  if (cornicePc()) return schermoInteroPc(!PC_PIENO);
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {}); else root.requestFullscreen?.().catch(() => {});
}
function esciSchermoIntero() {
  if (PC_PIENO) schermoInteroPc(false);
  if (ANDROID) { android("schermoIntero", false); android("schermoAcceso", false); android("videoInCorso", false); android("luminosita", -1); }
  try { screen.orientation?.unlock?.(); } catch (e) { /* niente */ }
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  else if (PLAYER?.video?.webkitDisplayingFullscreen) {
    try { PLAYER.video.webkitExitFullscreen(); } catch (e) { /* Safari */ }
  }
}
// Finito un film della Marvel (o di una saga): il prossimo da vedere, se è sul PC.
let RICHIESTA_FILM_DOPO = 0;
async function filmDopo(id, generazione = GENERAZIONE_PLAYER) {
  if (generazione !== GENERAZIONE_PLAYER) return;
  const richiesta = ++RICHIESTA_FILM_DOPO;
  let p;
  try { p = await api("/api/film_dopo?id=" + encodeURIComponent(id)); } catch (e) { return; }
  if (!p || !(p.film || p.serie) || PLAYER || generazione !== GENERAZIONE_PLAYER || richiesta !== RICHIESTA_FILM_DOPO || !$("#modale").hidden) return;
  apriModale(tr("web.next_to_watch", "Next to watch"), `<div class="film-dopo">${immagine(p.poster, p.titolo)}<div><b>${esc(p.titolo)}</b><p>${esc(p.anno)} · ${esc(p.gruppo)}</p>
    <button type="button" class="bp primario" id="b-film-dopo">${ICONE.play || ""}${p.serie ? tr("start.open", "Open") : tr("player.watch_now", "Watch now")}</button></div></div>`);
  $("#b-film-dopo").onclick = () => { chiudiModale(); if (p.serie) { location.hash = "#/serie/" + encodeURIComponent(p.serie); return; } apriPlayer({ film: p.film }, p.titolo, null); };
}
async function chiudiPlayer(aggiornaScheda = true) {
  // la Home si rilegge al prossimo passaggio (e subito, se è aperta) per aggiornare «Continua a guardare»
  HOME_T = 0;
  setTimeout(() => { if (!PLAYER && /^#?\/?(home)?$/.test((location.hash || "").replace(/^#\/?/, ""))) { HOME_T = 0; aggiornaHomeSilenziosa(); } }, 3500);
  const stato = PLAYER;
  if (!stato || stato.chiuso) return;
  // Uscendo subito dopo un salto vale il punto scelto, anche se il video non ci è ancora arrivato.
  const posizione = stato.finitoPrima ?? stato.seekRimandato?.posizione ?? stato.destinazioneSeekInCorso ?? posizioneFinalePlayer(stato) ?? stato.saltoScelto ?? null, sid = stato.sid;
  const id = stato.dati?.serie, rottaPrima = REVISIONE_ROTTA;
  const vistiPrima = REVISIONE_VISTI, playerPrima = GENERAZIONE_PLAYER;
  const valida = () => Boolean(id && rotta().pagina === "serie" && rotta().arg === id
    && REVISIONE_ROTTA === rottaPrima && GENERAZIONE_PLAYER === playerPrima
    && REVISIONE_VISTI === vistiPrima && !SALVATAGGI_VISTI);
  const conferma = aggiornaScheda && (valida() || rotta().pagina === "home");
  const filmFinito = aggiornaScheda && stato.dati?.film && Number(stato.info?.durata_secondi) > 0 && posizione >= stato.info.durata_secondi * .9 ? stato.dati.film : null;
  if (filmFinito) setTimeout(() => filmDopo(filmFinito, playerPrima), 1200);
  stato.chiuso = true;
  android("playerAttivo", false);
  stato.sid = null;
  esciSchermoIntero();
  // chiuso con la X: toglie la voce di cronologia aggiunta all'apertura (così Indietro non «salta» una pagina)
  if (stato.voceIndietro) { stato.voceIndietro = false; try { history.back(); } catch (e) { /* niente */ } }
  if (stato.ping) clearInterval(stato.ping);
  stato.fermaEventiSeek?.();
  window.removeEventListener("pagehide", stato.pagehide);
  if (stato.visibilita) document.removeEventListener("visibilitychange", stato.visibilita);
  if (stato.lasciaSpegnere) stato.lasciaSpegnere();
  if (stato.pipAndroid) window.removeEventListener("mycinema-pip", stato.pipAndroid);
  stato.chiudiPipFinestra?.();
  stato.osservatoreComandi?.disconnect();
  if ("mediaSession" in navigator) {
    for (const a of ["play", "pause", "seekbackward", "seekforward", "seekto", "nexttrack", "skipad"]) { try { navigator.mediaSession.setActionHandler(a, null); } catch (e) { /* niente */ } }
    try { navigator.mediaSession.metadata = null; } catch (e) { /* niente */ }
  }
  if (stato.pageshow) window.removeEventListener("pageshow", stato.pageshow);
  document.removeEventListener("keydown", stato.tasti);
  if (stato.sganciaFlusso) stato.sganciaFlusso();
  else {
    if (stato.hls) stato.hls.destroy();
    stato.video.pause(); stato.video.removeAttribute("src"); stato.video.load();
  }
  stato.root.remove();
  PLAYER = null;
  const chiusura = { stato, promessa: chiudiFlussoPlayer(stato, sid, posizione, conferma) };
  CHIUSURA_PLAYER = chiusura;
  const { terminata, aggiornata } = await chiusura.promessa;
  if (terminata && CHIUSURA_PLAYER === chiusura) CHIUSURA_PLAYER = null;
  if (aggiornata && !PLAYER && valida()) {
    await paginaSerie(id, { silenziosa: true, valida: () => !PLAYER && valida() });
  } else if (aggiornata && !PLAYER && rotta().pagina === "home") {
    await aggiornaHomeSilenziosa();
  }
}

// ------------------------------------------------------------------ Guarda su…
async function guardaSu(dati, nome) {
  const m = $("#modale");
  $("#modale-titolo").textContent = tr("web.watch_on", "Watch on…");
  $("#modale-corpo").innerHTML = `<p class="nota">${esc(nome)}</p><div class="rotella" style="width:32px;height:32px"></div>`;
  m.hidden = false;
  const attesa = $("#modale-corpo .rotella"), io = Ascolto.id();
  let r;
  try { r = await api("/api/dispositivi?io=" + encodeURIComponent(io)); } catch (e) { r = { dispositivi: [], errore: e.message }; }
  // Una risposta vecchia non deve cambiare una finestra chiusa o aperta per un altro titolo.
  if (m.hidden || !attesa || $("#modale-corpo .rotella") !== attesa) return;
  const disp = (r.dispositivi || []).filter(d => d.sessione !== "mc:" + io);
  const icona = (n) => /tv|tizen|samsung|android tv|webos/i.test(n) ? ICONE.tv : (/iphone|android|mobile|swiftfin|findroid/i.test(n) ? ICONE.tel : ICONE.pc);
  $("#modale-corpo").innerHTML = `<p class="nota">${esc(nome)}</p>` + (disp.length ? disp.map((d, i) => `
      <button type="button" class="dispositivo" data-i="${i}"><span class="ic">${icona(d.nome + " " + (d.app || ""))}</span>
        <span><b>${esc(d.nome)}</b><small>${esc(d.app || "")}${d.sta_guardando ? " · " + tr("web.watching", "watching") : ""}</small></span></button>`).join("")
    : `<div class="vuoto" style="padding:20px 0">${tr("web.no_device_ready", "No other device is ready.")}<br><small>${tr("web.open_app_tv_phone", "Open CineFresh on your TV or phone and try again.")}</small></div>`);
  $$("#modale-corpo .dispositivo").forEach((b) => b.addEventListener("click", async () => {
    const d = disp[+b.dataset.i];
    chiudiModale();
    try {
      const x = await api("/api/guarda", Object.assign({ sessione: d.sessione }, dati));
      if (x.ok) avviso(`${tr("web.playing_on", "Playing on")} ${d.nome}`); else avviso(x.errore || tr("web.play_failed", "Could not start playback"), "errore");
    } catch (e) { avviso(tr("web.play_failed", "Could not start playback"), "errore"); }
  }));
}
// ------------------------------------------------------------------ ordini dagli altri dispositivi
// Una richiesta resta aperta sul PC e risponde quando c'è un ordine. Se il PC non risponde ci si ferma (insistere lo sveglierebbe):
// si riparte quando la pagina torna davanti o alla prima richiesta riuscita.
const Ascolto = {
  vivo: false, assente: false,
  mosso: false,   // mouse o tasti mentre c'è un video: chi guarda c'è, l'episodio non è andato avanti da solo
  id() {
    if (!this._id) {
      try { this._id = localStorage.getItem("mycinema-dispositivo"); } catch (e) { /* solo per questa apertura */ }
      if (!this._id) { this._id = "web-" + Array.from(crypto.getRandomValues(new Uint8Array(12)), (n) => n.toString(16).padStart(2, "0")).join(""); try { localStorage.setItem("mycinema-dispositivo", this._id); } catch (e) { /* idem */ } }
    }
    return this._id;
  },
  nome() {
    if (!TELEFONO) return "PC";
    const u = navigator.userAgent, d = /iPhone/.test(u) ? "iPhone" : /iPad/.test(u) ? "iPad" : /Android/.test(u) ? "Android" : /Mac/.test(u) ? "Mac" : "PC";
    return d + " (browser)";
  },
  serve() { return !document.hidden || Boolean(PLAYER && !PLAYER.video.paused); },
  video() {
    const p = PLAYER;
    if (!p || !p.riproduzioneIniziata || p.chiuso || !p.dati) return null;
    const pos = posizioneFinalePlayer(p);
    return Object.assign({ pos: pos || 0, durata: Number(p.info?.durata_secondi) || 0, pausa: p.video.paused }, p.dati.film ? { film: p.dati.film } : { serie: p.dati.serie, st: Number(p.dati.st), ep: Number(p.dati.ep) });
  },
  async manda(attesa) {
    const sveglio = this.mosso;
    this.mosso = false;
    const r = await api("/api/comandi", { dispositivo: this.id(), nome: this.nome(), app: TELEFONO ? "MyCinema web" : "MyCinema", attesa, sveglio, video: this.video() });
    if (!r.ok || !Array.isArray(r.ordini)) { this.assente = true; throw new Error("ordini"); }
    for (const o of r.ordini) await this.esegui(o);
  },
  async avvia() {
    if (this.vivo || this.assente || !this.serve()) return;
    this.vivo = true;
    try { while (this.serve()) await this.manda(20); } catch (e) { /* PC spento o accesso scaduto */ }
    this.vivo = false;
  },
  async esegui(o) {
    if (o.ordine === "guarda") {
      if (PLAYER) await chiudiPlayer();
      chiudiModale();
      await apriPlayer(o.film ? { film: o.film } : { serie: o.serie, st: o.st, ep: o.ep }, o.nome || "", o.posizione ?? 0);
    } else if (o.ordine === "pagina") {   // un clic su una notifica di Windows; chi sta guardando non viene interrotto
      if (PLAYER || !/^[a-z_]+(\/[a-z_]+)?$/.test(o.pagina || "")) return;
      chiudiModale();
      location.hash = "#/" + o.pagina;
    } else if (o.ordine === "ferma") { if (PLAYER) await chiudiPlayer(); } else if (PLAYER && o.ordine === "pausa") PLAYER.video.pause();
    else if (PLAYER && o.ordine === "vai") PLAYER.comando(Number.isFinite(o.di) ? "salta:" + Math.round(o.di) : "vai:" + Math.round(Number(o.pos) || 0));
    else if (PLAYER && o.ordine === "volume") { const v = PLAYER.video; v.muted = false; v.volume = Math.round(Math.max(0, Math.min(1, v.volume + .1 * o.di)) * 10) / 10; }
    else if (PLAYER && o.ordine === "riprendi") PLAYER.video.play().catch(() => {});
  },
};
document.addEventListener("visibilitychange", () => Ascolto.avvia());
for (const tipo of ["pointerdown", "pointermove", "keydown", "wheel"])
  document.addEventListener(tipo, (ev) => { if (PLAYER && ev.isTrusted && (tipo !== "pointermove" || Math.abs(ev.movementX) + Math.abs(ev.movementY) > 3)) Ascolto.mosso = true; }, { capture: true, passive: true });
setInterval(() => { if (!document.hidden && document.hasFocus()) Ascolto.avvia(); }, 60000);

// Finestre: il focus entra, resta dentro con Tab e alla chiusura torna dov'era.
let FUOCO_PRIMA_MODALE = null;
const fuocabili = (el) => $$('a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), summary, [tabindex="0"]', el).filter((x) => x.offsetParent);
new MutationObserver(() => {
  const m = $("#modale"), scatola = $(".modale-scatola");
  if (!m.hidden) {
    if (!FUOCO_PRIMA_MODALE) FUOCO_PRIMA_MODALE = document.activeElement || document.body;
    if (!scatola.contains(document.activeElement)) { scatola.tabIndex = -1; scatola.focus({ preventScroll: true }); }
  } else if (FUOCO_PRIMA_MODALE) {
    const prima = FUOCO_PRIMA_MODALE; FUOCO_PRIMA_MODALE = null;
    if (prima.isConnected && (document.activeElement === document.body || m.contains(document.activeElement))) prima.focus({ preventScroll: true });
  }
}).observe($("#modale"), { attributes: true, attributeFilter: ["hidden"] });
document.addEventListener("keydown", (ev) => {
  if (ev.key !== "Tab" || $("#modale").hidden) return;
  const scatola = $(".modale-scatola"), voci = fuocabili(scatola), attivo = document.activeElement;
  if (!voci.length) { ev.preventDefault(); return; }
  if (!scatola.contains(attivo) || ev.shiftKey && (attivo === voci[0] || attivo === scatola)) { ev.preventDefault(); voci[ev.shiftKey ? voci.length - 1 : 0].focus(); }
  else if (!ev.shiftKey && attivo === voci[voci.length - 1]) { ev.preventDefault(); voci[0].focus(); }
});
function chiudiModale() {
  $("#modale").hidden = true;
  $(".modale-scatola").classList.remove("larga");
  if (window.alChiudereModale) { const f = window.alChiudereModale; window.alChiudereModale = null; f(); }
}

let sincronizzazioneLinguaInCorso = false;
async function sincronizzaLingua(codice) {
  // Il player e le finestre modali non vengono ricostruiti mentre sono aperti.
  if (!["it", "en"].includes(codice) || codice === LINGUA_WEB || sincronizzazioneLinguaInCorso ||
      document.hidden || PLAYER || $("#modale:not([hidden])")) return;
  sincronizzazioneLinguaInCorso = true;
  try {
    const prima = LINGUA_WEB;
    if (!await caricaLinguaWeb() || prima === LINGUA_WEB) return;
    registraServiceWorker();
    const hash = location.hash;
    const scorrimento = contenuto.scrollTop;
    HOME = null;
    HOME_T = 0;
    await vai({ ridisegna: true });
    if (location.hash === hash) contenuto.scrollTo({ top: scorrimento, behavior: "instant" });
  } finally {
    sincronizzazioneLinguaInCorso = false;
  }
}

// ------------------------------------------------------------------ stato in alto
let richiestaStato = false;
/* Quello che si sta guardando su un altro dispositivo: un riquadro in basso a destra, solo finché dura. Chiuso, torna col titolo dopo. */
let VISIONI_CHIUSE = [], VISIONI = { voci: [], letto: 0 };
const tempoVisione = (s) => { s = Math.max(0, Math.round(s)); const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60; return (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + String(s % 60).padStart(2, "0"); };
function mostraVisione(voci) {
  const chiave = (v) => v.dove + "|" + v.titolo;
  const el = $("#visione");
  VISIONI = { voci, letto: Date.now() };
  VISIONI_CHIUSE = VISIONI_CHIUSE.filter((k) => voci.some((v) => chiave(v) === k));
  const visibili = voci.filter((v) => v.sessione !== "mc:" + Ascolto.id() && !VISIONI_CHIUSE.includes(chiave(v)));
  const tasto = (cmd, icona, nome) => `<button type="button" data-visione-cmd="${cmd}" aria-label="${esc(nome)}" title="${esc(nome)}">${icona}</button>`;
  const html = visibili.map((v) => {
    const dentro = `<b>${esc(v.titolo)}</b><small>${esc([v.dove, v.pausa ? tr("visione.paused", "Paused") : "", v.mancano ? tr("visione.left", "{n} min left").replace("{n}", v.mancano).replaceAll(" ", "\u00a0") : ""].filter(Boolean).join(" · "))}</small>`;
    const comandi = v.sessione && v.durata ? `<div class="visione-comandi">${v.prima ? tasto("prima", PIC.successivo, tr("visione.previous", "Previous episode")) : ""}${v.pausa ? tasto("riprendi", PIC.play, tr("visione.resume", "Resume")) : tasto("pausa", PIC.pausa, tr("visione.pause", "Pause"))}${v.dopo ? tasto("dopo", PIC.successivo, tr("visione.next", "Next episode")) : ""}
      <input type="range" min="0" max="${v.durata}" step="1" aria-label="${esc(tr("visione.seek", "Move in the video"))}"><span class="visione-tempo"></span></div>` : "";
    return `<div class="visione ${v.pausa ? "ferma" : ""}" data-sessione="${esc(v.sessione || "")}"><div class="visione-testa"><span class="punto"></span>${v.vai ? `<a href="${esc(v.vai)}">${dentro}</a>` : `<span>${dentro}</span>`}<button type="button" data-chiudi-visione="${esc(chiave(v))}" aria-label="${esc(tr("visione.hide", "Hide {title}").replace("{title}", v.titolo))}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button></div>${comandi}</div>`;
  }).join("");
  el.setAttribute("aria-label", tr("web.watching", "Watching"));
  if (el.dataset.html !== html && !el.querySelector("input.in-mano")) {   // chi sta trascinando la barra non la perde
    const attivo = el.contains(document.activeElement) ? document.activeElement : null;
    const dove = attivo && (attivo.dataset.visioneCmd ? "[data-visione-cmd]" : attivo.tagName.toLowerCase());
    el.dataset.html = html;
    el.innerHTML = html;
    if (dove) $(dove, el)?.focus({ preventScroll: true });   // ogni minuto cambia: chi è lì col tasto Tab ci resta
  }
  muoviVisione();
}
/** Tra una lettura e l'altra il video va avanti: la barra lo segue. */
function muoviVisione() {
  const { voci, letto } = VISIONI;
  $$("#visione .visione").forEach((el) => {
    const v = voci.find((x) => x.sessione && x.sessione === el.dataset.sessione), barra = $("input", el);
    if (!v || !barra) return;
    if (!barra.classList.contains("in-mano")) barra.value = Math.min(v.durata, (v.pos || 0) + (v.pausa ? 0 : (Date.now() - letto) / 1000));
    barra.style.setProperty("--fatto", (100 * barra.value / v.durata) + "%");
    const testo = tempoVisione(Number(barra.value));
    barra.setAttribute("aria-valuetext", testo + " / " + tempoVisione(v.durata));
    $(".visione-tempo", el).textContent = testo;
  });
}
async function comandaVisione(el, comando, altro) {
  const v = VISIONI.voci.find((x) => x.sessione === el.dataset.sessione);
  if (!v) return;
  const r = await api("/api/comanda", Object.assign({ sessione: v.sessione, comando }, altro)).catch(() => ({ ok: false }));
  if (!r.ok) { avviso(r.errore || tr("login.pc_unavailable", "The PC does not answer")); return aggiornaStato(); }
  // Si vede subito; quello che ha fatto davvero il dispositivo arriva poco dopo.
  if (comando === "pausa" || comando === "riprendi") v.pausa = comando === "pausa";
  if (altro) v.pos = altro.pos;
  v.pos = v.pos + (v.pausa || altro ? 0 : (Date.now() - VISIONI.letto) / 1000);
  mostraVisione(VISIONI.voci);
  setTimeout(aggiornaStato, 1500);
}
function ascoltaVisione() {
  $("#visione").addEventListener("click", (ev) => {
    const b = ev.target.closest("button"), el = ev.target.closest(".visione");
    if (!b) return;
    if (b.dataset.chiudiVisione) { VISIONI_CHIUSE.push(b.dataset.chiudiVisione); mostraVisione(VISIONI.voci); } else comandaVisione(el, b.dataset.visioneCmd);
  });
  $("#visione").addEventListener("input", (ev) => { ev.target.classList.add("in-mano"); muoviVisione(); });
  $("#visione").addEventListener("change", (ev) => { ev.target.classList.remove("in-mano"); comandaVisione(ev.target.closest(".visione"), "vai", { pos: Number(ev.target.value) }); });
}
async function aggiornaStato() {
  if (richiestaStato) return;
  richiestaStato = true;
  try {
    const s = await api("/api/stato");
    await sincronizzaLingua(s.lingua);
    const parti = [];
    mostraVisione(s.riquadro_visione === false ? [] : s.visione || []);
    window.avvisiSeguono?.(s.visione || []);
    if (s.comandi) COMANDI = s.comandi;
    if (s.barra) scegliBarra(s.barra);
    if (s.caricamento) parti.push(`<span class="pillola"><span class="rotella" style="width:14px;height:14px;margin:0;border-width:2px"></span>${tr("web.updating_library", "Updating library")}</span>`);
    const html = parti.join("");
    if ($("#stato").dataset.html !== html) {   // ridisegno solo se cambia (niente lampeggi)
      $("#stato").dataset.html = html;
      $$("#stato > :not(#pill-agg)").forEach((x) => x.remove());
      $("#stato").insertAdjacentHTML("beforeend", html);
    }
    Ascolto.avvia();
    window.segnaCampana?.(s.notifiche);
    if (window.controllaAvvisoAggiornamento) controllaAvvisoAggiornamento(s.aggiornamento);
  } catch (e) { /* il programma si sta chiudendo o non risponde */ }
  finally { richiestaStato = false; }
}

// ------------------------------------------------------------------ navigazione
function rotta() {
  const h = (location.hash || "#/home").slice(2).split("/");
  return { pagina: h[0] || "home", arg: decodeURIComponent(h.slice(1).join("/")) };
}
function errorePagina(e) {
  contenuto.innerHTML = `<div class="attesa"><div>${ICONE.errore}<h2>${tr("web.something_wrong", "Something went wrong")}</h2>${esc(e.message || e)}<br><br>
    <a class="b b-vetro b-piccolo" href="#/home">${tr("web.back_home", "Back to home")}</a></div></div>`;
}
// «Indietro» da una scheda riporta dov'eri, anche dentro le righe; scegliendo la pagina dal menu si parte dall'alto.
// Il riferimento è la scheda aperta, non i pixel: sopra possono comparire o sparire avvisi e righe.
let POSIZIONE_RITORNO = null, POSIZIONE_CLICK = null, SCELTA_DAL_MENU = false;
const rigaDi = el => el.closest("[id$='-home'], .scopri-home")?.id || "";
const rottaDettaglio = hash => /^#\/(film|serie|titolo|persona)\//.test(hash);
function posizionePagina(hash, scheda, link = null) {
  return { hash, scheda, y: contenuto.scrollTop, riga: link ? rigaDi(link) : "", sopra: link ? link.getBoundingClientRect().top : null,
    righe: $$(".scorri", contenuto).map(s => [rigaDi(s), s.scrollLeft]).filter(([id, x]) => id && x) };
}
function ricordaPosizione(hash, scheda, clic) {
  // A refresh may replace the clicked card, or scroll may change, before hashchange runs.
  POSIZIONE_RITORNO = clic?.hash === hash && clic.scheda === scheda ? clic : posizionePagina(hash, scheda);
}
function ritrovaPosizione(hash) {
  const p = POSIZIONE_RITORNO;
  POSIZIONE_RITORNO = null;
  if (!p || p.hash !== hash) return false;
  // The row of the opened card is still to come (the PC was preparing it): its place is taken again as soon as it is drawn.
  if (!rimettiPosizione(p) && p.sopra !== null) POSIZIONE_SOSPESA = { p, revisione: REVISIONE_ROTTA, fino: Date.now() + 15000 };
  return true;
}
let POSIZIONE_SOSPESA = null;
// Whoever has moved in the meantime is not dragged away.
for (const gesto of ["wheel", "touchstart", "pointerdown", "keydown"]) document.addEventListener(gesto, () => { POSIZIONE_SOSPESA = null; }, { capture: true, passive: true });
function riprendiPosizioneSospesa() {
  const s = POSIZIONE_SOSPESA;
  if (!s) return;
  if (s.revisione !== REVISIONE_ROTTA || Date.now() > s.fino || rimettiPosizione(s.p)) POSIZIONE_SOSPESA = null;
}
function rimettiPosizione(p) {
  // Le animazioni di ingresso sposterebbero le misure, e rivederle tornando indietro è solo un lampeggio.
  $$(".pagina, .scorri, .griglia", contenuto).forEach(el => el.classList.add("senza-animazione"));
  for (const [id, x] of p.righe) $("#" + id + " .scorri")?.scrollTo({ left: x, behavior: "instant" });
  contenuto.scrollTo({ top: p.y, behavior: "instant" });
  const link = p.sopra === null ? null : $$("a[href]", contenuto).find(a => a.getAttribute("href") === p.scheda && a.tabIndex >= 0 && rigaDi(a) === p.riga);
  if (link) {
    link.focus({ preventScroll: true });
    contenuto.scrollTo({ top: contenuto.scrollTop + link.getBoundingClientRect().top - p.sopra, behavior: "instant" });
  }
  return !!link;
}
document.addEventListener("click", ev => {
  const link = ev.target instanceof Element ? ev.target.closest("a[href]") : null;
  SCELTA_DAL_MENU = !!link?.closest("#barra, #foglio-altro");
  POSIZIONE_CLICK = null;
  const href = link?.getAttribute("href") || "";
  const fonte = location.hash || "#/home";
  if (link && contenuto.contains(link) && rottaDettaglio(href) && !rottaDettaglio(fonte)
      && ev.button === 0 && !ev.ctrlKey && !ev.metaKey && !ev.shiftKey && !ev.altKey) {
    const ancora = link.tabIndex >= 0 ? link : $$("a[href]", link.closest(".card") || link)
      .find(a => a.tabIndex >= 0 && a.getAttribute("href") === href) || link;
    POSIZIONE_CLICK = posizionePagina(fonte, href, ancora);
  }
}, true);

// Voce accesa nel menu. Una scheda dice solo dopo la lettura se è un anime: allora la richiama.
function segnaMenu(voceAttiva) {
  $$("#barra a[data-pagina]").forEach((a) => {
    const attiva = a.dataset.pagina === voceAttiva;
    a.classList.toggle("attiva", attiva);
    if (attiva) {
      a.setAttribute("aria-current", "page");
      // Su smartphone porta in vista la voce attiva nella barra orizzontale.
      if (window.matchMedia?.("(max-width: 640px)").matches) {
        const nav = a.closest(".voci");
        if (nav) {
          const voce = a.getBoundingClientRect();
          const area = nav.getBoundingClientRect();
          if (voce.left < area.left) nav.scrollBy({ left: voce.left - area.left, behavior: "auto" });
          else if (voce.right > area.right) nav.scrollBy({ left: voce.right - area.right, behavior: "auto" });
        }
      }
    } else a.removeAttribute("aria-current");
  });
}
async function vai({ ridisegna = false } = {}) {
  PAGINA_T = Date.now();
  clearInterval(timerHero);
  clearInterval(window.timerPagina);
  const precedente = ultimaRotta;
  if ((location.hash || "#/home") !== precedente) REVISIONE_ROTTA++;
  const { pagina, arg } = rotta();
  if (!ridisegna && window.chiudiOpzioni) window.chiudiOpzioni();
  const hash = location.hash, revisione = REVISIONE_ROTTA;
  const stessoGenere = pagina === "genere" && precedente.split("?")[0] === hash.split("?")[0]
    && contenuto.querySelector(".pagina-genere")?.dataset.genere === arg.split("?")[0];
  // Le sottosezioni Impostazioni cambiano hash senza ricostruire la pagina:
  // conserva nodo di ricerca, gestori e posizione di scorrimento.
  if (!ridisegna && pagina === "impostazioni" && precedente.startsWith("#/impostazioni") && typeof window.selezionaSezioneImpostazioni === "function") {
    ultimaRotta = location.hash || "#/impostazioni";
    window.selezionaSezioneImpostazioni(arg || "generale", false);
    return;
  }
  const dettaglio = ["film", "serie", "titolo", "persona"].includes(pagina);
  const daDettaglio = rottaDettaglio(precedente);
  const clic = POSIZIONE_CLICK;
  if (!ridisegna) POSIZIONE_CLICK = null;
  if (dettaglio && !daDettaglio) {
    ritornoDettaglio = precedente;
    if (!ridisegna) ricordaPosizione(precedente, hash, clic);
  }
  const riprendiPosizione = !dettaglio && daDettaglio && !SCELTA_DAL_MENU;
  SCELTA_DAL_MENU = false;
  if (!dettaglio && !riprendiPosizione) POSIZIONE_RITORNO = null;
  if (pagina !== "cerca") {
    clearTimeout(tCerca);
    clearTimeout(window.tCercaOnline);
    revisioneCerca++;
    if (!(dettaglio && (precedente === "#/cerca" || ritornoDettaglio === "#/cerca"))) {
      $("#cerca-input").value = "";
      CERCA_ULTIMA = "";
    }
  }
  ultimaRotta = location.hash || "#/home";
  // Le schede di dettaglio mantengono evidenziata la relativa sezione del menu.
  const voceAttiva = pagina === "elenco" ? arg
    : pagina === "film" ? "film"
    : pagina === "serie" ? "serie"
    : pagina === "anteprima" ? "controllo"
    : pagina;
  setTimeout(() => { if (typeof segnaAltro === "function") segnaAltro(); }, 0);
  segnaMenu(voceAttiva);
  if (!stessoGenere) contenuto.scrollTop = 0;
  // Dopo il cambio pagina porta il focus al titolo principale: tastiera e lettori
  // di schermo ricevono subito il contesto della nuova schermata.
  if (pagina === "cerca") { $("#cerca-input").focus(); return paginaCerca($("#cerca-input").value); }
  if (window.PAGINE_EXTRA && window.PAGINE_EXTRA[pagina]) {
    if (arg === "opzioni") window.apriOpzioni(pagina);   // «#/raccolta/opzioni»: la pagina con le sue opzioni già aperte
    await window.PAGINE_EXTRA[pagina](arg === "opzioni" ? undefined : arg);
  }
  else if (pagina === "serie") await paginaSerie(arg);
  else if (pagina === "film") await paginaFilm(arg);
  else if (pagina === "elenco" && NOMI[arg]) await paginaElenco(arg);
  else if (pagina === "genere") await paginaGenere(arg.split("?")[0]);
  else await paginaHome();
  if (location.hash !== hash || REVISIONE_ROTTA !== revisione || stessoGenere) return;
  if (riprendiPosizione && ritrovaPosizione(hash || "#/home")) return;
  const titolo = contenuto.querySelector("h1");
  if (titolo && $("#barra").contains(document.activeElement)) document.activeElement.blur();
  // Una pagina che finisce di caricarsi non deve chiudere il menu o il pannello che hai appena aperto.
  if (titolo && !ridisegna && !document.activeElement?.closest?.("#foglio-altro, #pannello-notifiche, #modale")) {
    titolo.setAttribute("tabindex", "-1");
    titolo.focus({ preventScroll: true });
  }
}
if (!contenitoreMisuraMobile()) window.addEventListener("hashchange", vai);
$("#salta-menu")?.addEventListener("click", (ev) => { ev.preventDefault(); (contenuto.querySelector("h1") || contenuto).focus({ preventScroll: true }); });
// Alt+Freccia sinistra e il tasto «indietro» del mouse: nella finestra del PC il browser non li gestisce.
function tornaIndietro(ev) {
  if (PLAYER && !PLAYER.mini || $("#modale:not([hidden])")) return;
  ev.preventDefault();
  const indietro = $(".scheda-indietro", contenuto);
  if (indietro) indietro.click(); else history.back();
}
document.addEventListener("keydown", (ev) => { if (ev.altKey && ev.key === "ArrowLeft" && !ev.target.matches?.("input,textarea,select")) tornaIndietro(ev); });
document.addEventListener("mouseup", (ev) => { if (ev.button === 3) tornaIndietro(ev); });
contenuto.addEventListener("scroll", () => $("#testata").classList.toggle("scura", contenuto.scrollTop > 40));
document.addEventListener("click", (ev) => {
  const g = ev.target.closest("[data-guarda]");
  if (g) { ev.preventDefault(); return apriPlayer(JSON.parse(g.dataset.guarda), g.dataset.nome || ""); }
  if (ev.target.closest("[data-chiudi]")) return chiudiModale();
  const pc = ev.target.closest("[data-apri-pc]");
  if (pc) {
    ev.preventDefault();
    api("/api/fai", Object.assign({ azione: "apri_file" }, JSON.parse(pc.dataset.apriPc)))
      .then((r) => avviso(r.ok ? tr("web.opening_on_pc", "Opening on the PC") : (r.errore || tr("web.cannot_open", "Could not open it")), r.ok ? "ok" : "errore"));
    return;
  }
});
document.addEventListener("keydown", (ev) => { if (ev.key === "Escape" && !$("#modale").hidden) chiudiModale(); });

let tCerca = null;
$("#cerca-input").addEventListener("input", (ev) => {
  clearTimeout(tCerca);
  revisioneCerca++;
  clearTimeout(window.tCercaOnline);
  if (rotta().pagina !== "cerca") location.hash = "#/cerca";
  else tCerca = setTimeout(() => paginaCerca(ev.target.value), 160);
});
// ------------------------------------------------------------------ barra del titolo integrata (solo nella finestra)
const ICONA_RIPRISTINA = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="5" y="8" width="11" height="11" rx="1.5"/><path d="M8 8V6.5A1.5 1.5 0 0 1 9.5 5H17.5A1.5 1.5 0 0 1 19 6.5V14.5A1.5 1.5 0 0 1 17.5 16H16"/></svg>';
const ICONA_INGRANDISCI = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="6" width="12" height="12" rx="1.5"/></svg>';
async function avviaCornice(tentativi = 20) {
  const f = window.pywebview && window.pywebview.api;
  if (!f || !f.integrata) return;
  let ok = false;
  try { ok = await f.integrata(); } catch (e) { ok = false; }
  if (!ok) { if (tentativi > 0) setTimeout(() => avviaCornice(tentativi - 1), 500); return; }
  document.body.classList.add("cornice");
  $("#comandi-finestra").hidden = false;
  $("#bordo-alto").hidden = false;
  const icona = async () => {
    const ingr = await f.ingrandita();
    document.body.classList.toggle("ingrandita", ingr);
    $("#cf-ingrandisci").innerHTML = ingr ? ICONA_RIPRISTINA : ICONA_INGRANDISCI;
    $("#cf-ingrandisci").setAttribute("aria-label", ingr ? tr("finestra.ripristina", "Restore") : tr("finestra.ingrandisci", "Maximize"));
  };
  icona();
  window.addEventListener("resize", () => setTimeout(icona, 120));
  $("#cf-riduci").onclick = () => f.riduci();
  $("#cf-ingrandisci").onclick = () => f.ingrandisci().then(icona);
  $("#cf-chiudi").onclick = () => f.chiudi();
  $("#bordo-alto").addEventListener("mousedown", (ev) => { if (ev.button === 0) f.bordo_alto(); });
  // I badge dentro #stato sono trascinabili; la ricerca e gli altri controlli non lo sono (punto catturato subito).
  const testata = $("#testata");
  // Anche lo spazio vuoto del menu in alto sposta la finestra; le voci restano semplici link.
  $("#barra").addEventListener("mousedown", (ev) => {
    if (ev.button !== 0 || !(ev.target instanceof Element) || ev.target.closest("a, button")) return;
    if (ev.detail >= 2) f.ingrandisci().then(icona); else f.trascina();
  });
  testata.addEventListener("mousedown", (ev) => {
    if (ev.button !== 0 || !(ev.target === testata || (ev.target instanceof Element && ev.target.closest("#stato")))) return;
    if (ev.detail >= 2) f.ingrandisci().then(icona); else f.trascina();
  });
}
window.addEventListener("pywebviewready", () => avviaCornice());
// telefono: menu completo da «Altro», e si chiude scegliendo una pagina
function registraServiceWorker() {
  if (TELEFONO && "serviceWorker" in navigator) {
    const lingua = LINGUA_WEB === "en" ? "en" : "it";
    navigator.serviceWorker.register("/sw.js?lang=" + lingua).catch(() => {});
  }
}

// Prova browser dei filtri genere: attiva solo con ?prova_generi=1 (mai nelle sessioni normali).
function verificaGeneriBrowser() {
  if (new URLSearchParams(location.search).get("prova_generi") !== "1") return;
  const finti = [
    { tipo: "film", generi: ["Dramma"], visto: false, voto: 7 },
    { tipo: "serie", generi: ["DRÁMMA", "Crime"], visti: 2, totale: 8, voto: 9 },
    { tipo: "anime", generi: ["Dramma"], visti: 8, totale: 8, voto: 8 }
  ];
  const filtrati = filtraTitoliGenere(finti, "dràmma", { tipo: "serie", stato: "in_corso", altri: ["crime"] });
  const chip = metaTitolo({ generi: ["Dramma"] });
  const etichetta = LINGUA_WEB === "en" ? "See all titles for Dramma" : "Vedi tutti i titoli: Dramma";
  const risultato = { chipLink: chip.includes('href="#/genere/Dramma"') && chip.includes(`aria-label="${etichetta}"`),
    filtroRiduce: filtrati.length === 1 && filtrati[0].tipo === "serie",
    accentiMaiuscole: filtraTitoliGenere(finti, "dràmma", {}).length === 3 };
  const pre = document.createElement("pre"); pre.id = "prova-generi"; pre.textContent = JSON.stringify(risultato);
  document.body.appendChild(pre);
}

// The outer measurement document is only an iframe host; do not load a second app/fixture.
function contenitoreMisuraMobile(parametri = new URLSearchParams(location.search)) {
  return parametri.get("misura") === "1" && Boolean(parseInt(parametri.get("larghezza") || "0", 10)) && window === window.top;
}
window.addEventListener("DOMContentLoaded", async () => {
  if (contenitoreMisuraMobile()) return;
  await caricaLinguaWeb(); verificaGeneriBrowser(); registraServiceWorker(); vai(); aggiornaStato(); if (window.seguiLavori) seguiLavori(); menuTelefono(); preparaSveglia();
});

// App Android: si annota il MAC del PC, così quando il PC dorme può svegliarlo (Wake on LAN) dalla rete di casa.
async function preparaSveglia(tentativo = 0) {
  if (!ANDROID) return;
  try {
    const d = await pagina("telefono_web");
    if (d && /^([0-9A-F]{2}:){5}[0-9A-F]{2}$/.test(d.mac || "")) { android("memorizzaSveglia", d.mac); return; }
  } catch (e) { /* niente */ }
  // il PC legge il MAC in sottofondo (qualche secondo): si riprova
  if (tentativo < 5) setTimeout(() => preparaSveglia(tentativo + 1), 8000);
}

// ------------------------------------------------------------------ campanella
let NOTIFICHE_APERTE = null;
function segnaCampana(nuove) {
  const b = $("#campana"), n = $("#campana-nuove");
  if (!b || !n) return;
  const quante = Math.max(0, Number(nuove) || 0);
  n.hidden = !quante;
  n.textContent = quante > 9 ? "9+" : String(quante);
  b.setAttribute("aria-label", quante ? tr("home.bell_new", "Notifications, {count} new").replace("{count}", quante) : tr("home.bell", "Notifications"));
}
function quandoNotifica(secondi) {
  const minuti = Math.round((Date.now() / 1000 - secondi) / 60);
  if (minuti < 1) return tr("home.just_now", "Just now");
  const f = new Intl.RelativeTimeFormat(LINGUA_WEB === "en" ? "en" : "it", { numeric: "auto" });
  return minuti < 60 ? f.format(-minuti, "minute") : minuti < 1440 ? f.format(-Math.round(minuti / 60), "hour") : f.format(-Math.round(minuti / 1440), "day");
}
const ICONE_NOTIFICHE = { uscite: "m_calendario", home: "m_arrivi", raccolta: "m_arrivi", telefono: "tel", streaming: "m_tv", impostazioni: "m_scudo" };
function chiudiNotifiche(fuoco = false) {
  if (!NOTIFICHE_APERTE) return;
  NOTIFICHE_APERTE.ascolti.abort(); NOTIFICHE_APERTE.el.remove();
  NOTIFICHE_APERTE = null;
  $("#campana").setAttribute("aria-expanded", "false");
  if (fuoco) $("#campana").focus({ preventScroll: true });
}
async function apriNotifiche() {
  if (NOTIFICHE_APERTE) return chiudiNotifiche(true);
  const el = document.createElement("div"), ascolti = new AbortController(), opz = { signal: ascolti.signal };
  el.id = "pannello-notifiche"; el.tabIndex = -1;
  el.setAttribute("role", "dialog"); el.setAttribute("aria-label", tr("home.bell", "Notifications"));
  el.innerHTML = `<h2>${esc(tr("home.bell", "Notifications"))}</h2><div class="notifiche-corpo"><div class="rotella" style="width:26px;height:26px;margin:22px auto"></div></div>`;
  document.body.appendChild(el);
  NOTIFICHE_APERTE = { el, ascolti };
  $("#campana").setAttribute("aria-expanded", "true");
  el.focus({ preventScroll: true });
  document.addEventListener("pointerdown", ev => { if (!el.contains(ev.target) && !$("#campana").contains(ev.target)) chiudiNotifiche(); }, opz);
  document.addEventListener("keydown", ev => { if (ev.key === "Escape") { ev.preventDefault(); chiudiNotifiche(true); } }, opz);
  window.addEventListener("hashchange", () => chiudiNotifiche(), opz);
  const corpo = $(".notifiche-corpo", el);
  let voci;
  try { voci = (await api("/api/pagina?nome=notifiche")).voci || []; }
  catch (e) { corpo.innerHTML = `<p class="notifiche-vuote" role="alert">${esc(tr("home.bell_error", "Notifications unavailable. Try again."))}</p>`; return; }
  if (NOTIFICHE_APERTE?.el !== el) return;
  corpo.innerHTML = voci.length ? voci.map(v => {
    const dentro = `<span class="notifica-icona">${ICONE[ICONE_NOTIFICHE[v.pagina.split("/")[0]]] || ICONE.info}</span><span class="notifica-testi"><b>${esc(v.titolo)}</b><span>${esc(v.testo)}</span><small>${v.letta ? "" : `<em>${esc(tr("home.bell_unread", "New"))}</em> · `}${esc(quandoNotifica(v.quando))}</small></span>`;
    const nome = esc(tr("home.bell_delete", "Delete «{x}»").replace("{x}", v.titolo));
    return `<div class="notifica-riga" data-notifica="${v.id}">${v.pagina ? `<a class="notifica${v.letta ? "" : " nuova"}" href="#/${esc(v.pagina)}">${dentro}</a>` : `<div class="notifica${v.letta ? "" : " nuova"}">${dentro}</div>`}<button type="button" class="notifica-via" data-notifica-via aria-label="${nome}" title="${esc(tr("home.bell_delete_short", "Delete"))}">${IC.x}</button></div>`;
  }).join("") + `<button type="button" class="notifiche-via" data-notifiche-via>${esc(tr("home.bell_delete_all", "Delete all"))}</button>` : `<p class="notifiche-vuote">${esc(tr("home.bell_empty", "No notifications yet. New arrivals, releases and alerts will appear here."))}</p>`;
  // Il collegamento alla pagina già aperta non cambia indirizzo: il pannello va chiuso comunque.
  const vuote = () => { corpo.innerHTML = `<p class="notifiche-vuote">${esc(tr("home.bell_empty", "No notifications yet. New arrivals, releases and alerts will appear here."))}</p>`; el.focus({ preventScroll: true }); };
  corpo.addEventListener("click", async ev => {
    if (ev.target.closest("a")) return chiudiNotifiche();
    const una = ev.target.closest("[data-notifica-via]"), tutte = ev.target.closest("[data-notifiche-via]");
    if (!una && !tutte) return;
    const riga = una && una.closest("[data-notifica]");
    const r = await fai("notifiche_cancella", una ? { id: Number(riga.dataset.notifica) } : { fino: Math.max(...voci.map(v => v.id)) });
    if (!r.ok) return;
    segnaCampana(r.nuove);
    if (tutte) return vuote();
    const dopo = riga.nextElementSibling?.querySelector("[data-notifica-via]") || riga.previousElementSibling?.querySelector("[data-notifica-via]");
    riga.remove();
    if (dopo) dopo.focus(); else vuote();
  }, opz);
  if (!voci.some(v => !v.letta)) return;
  const r = await fai("notifiche_lette", { fino: Math.max(...voci.map(v => v.id)) });
  if (r.ok) segnaCampana(0);
}
$("#campana")?.addEventListener("click", apriNotifiche);

// ------------------------------------------------------------------ telefono: barra in basso
// Cinque voci chiare con il nome sotto l'icona (Home, Serie TV, Anime, Film, Altro); «Altro» apre un pannello
// con tutte le altre pagine divise per gruppo, Impostazioni compresa.
/* Le due pagine in più nella barra larga (Impostazioni › Generale). Ricordate qui, così all'apertura la barra è già giusta. */
let BARRA = ["da_recuperare", "consigliati"];
try { BARRA = JSON.parse(localStorage.getItem("mycinema-barra")) || BARRA; } catch (e) { /* quelle normali */ }
function scegliBarra(voci) {
  if (voci.join() === BARRA.join()) return;
  BARRA = voci;
  try { localStorage.setItem("mycinema-barra", JSON.stringify(voci)); } catch (e) { /* solo per questa apertura */ }
  $("#foglio-altro")?.remove();
  $("#barra-altro")?.remove();
  menuTelefono();
}
const VOCI_PRINCIPALI = new Set(["home", "serie", "anime", "film"]);
// Sul PC il menu è in alto e mostra anche il Calendario; tutto il resto sta in «Altro».
const menuInAlto = () => matchMedia("(min-width: 641px)").matches;
// La ricerca comincia dove finisce il menu, qualunque siano lingua, caratteri e larghezza.
function misuraMenu() {
  const voci = $("#barra .voci");
  if (voci) document.documentElement.style.setProperty("--fine-menu", Math.ceil(voci.getBoundingClientRect().right) + "px");
}
function menuTelefono() {
  const barra = $("#barra");
  if (!barra || $("#barra-altro")) return;
  $$("#barra .voci a[data-pagina]").forEach((a) => { if (VOCI_PRINCIPALI.has(a.dataset.pagina)) a.classList.add("voce-principale"); });
  $('#barra a[data-pagina="uscite"]')?.classList.add("voce-pc");
  // Con la finestra larga c'è posto anche per queste: da lì in su spariscono da «Altro».
  $$("#barra .voci a[data-pagina]").forEach((a) => a.classList.toggle("voce-larga", BARRA.includes(a.dataset.pagina)));
  const altro = document.createElement("button");
  altro.type = "button";
  altro.id = "barra-altro";
  altro.setAttribute("aria-haspopup", "dialog");
  altro.setAttribute("aria-expanded", "false");
  altro.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="5" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="19" cy="12" r="1.6"/></svg><span>' + tr("menu.altro", "Altro") + '</span>';
  $(".voci", barra).appendChild(altro);
  // pannello: gruppi presi dai separatori del menu, più Impostazioni
  const gruppi = [];
  let corrente = { titolo: "", voci: [] };
  $$(".voci > *", barra).forEach((el) => {
    if (el.classList.contains("separatore")) { if (corrente.voci.length) gruppi.push(corrente); corrente = { titolo: el.textContent.trim(), voci: [] }; }
    else if (el.matches("a[data-pagina]") && !VOCI_PRINCIPALI.has(el.dataset.pagina)) corrente.voci.push(el);
  });
  if (corrente.voci.length) gruppi.push(corrente);
  const imp = $(".basso a[data-pagina]", barra);
  if (imp) gruppi.push({ titolo: "", voci: [imp], classe: "gruppo-impostazioni" });
  $("#vai-impostazioni")?.remove();   // al cambio di lingua si rifà
  if (imp && $("#campana")) $("#campana").insertAdjacentHTML("afterend", `<a id="vai-impostazioni" href="${esc(imp.getAttribute("href"))}" title="${esc(imp.title)}" aria-label="${esc(imp.title)}">${$("svg", imp).outerHTML}</a>`);
  const voceIndirizzo = ANDROID ? '<button type="button" class="foglio-voce" data-cambia-indirizzo><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="2" y="4" width="20" height="13" rx="2"/><path d="M8 21h8M12 17v4"/></svg><span>' + tr("menu.indirizzo_pc", "Indirizzo del PC") + '</span></button>' : "";
  const foglio = document.createElement("div");
  foglio.id = "foglio-altro";
  foglio.hidden = true;
  foglio.innerHTML = '<div class="foglio-velo" data-chiudi-foglio></div><div class="foglio-corpo" role="dialog" aria-modal="true" aria-label="' + tr("menu.altre_pagine", "Altre pagine") + '"><div class="foglio-maniglia" aria-hidden="true"></div>' +
    gruppi.map((g) => Object.assign(g, { classe: g.classe || (g.voci.every((a) => a.matches(".voce-pc, .voce-larga")) ? "gruppo-largo" : "") })).map((g) => (g.titolo ? `<div class="foglio-titolo ${g.classe}">${esc(g.titolo)}</div>` : `<div class="foglio-titolo foglio-vuoto ${g.classe}"></div>`) +
      `<div class="foglio-griglia ${g.classe}">` + g.voci.map((a) => `<a href="${esc(a.getAttribute("href"))}" data-pagina-foglio="${esc(a.dataset.pagina)}" class="${a.matches(".voce-larga") ? "largo" : ""}">${a.querySelector("svg").outerHTML}<span>${esc(a.title || a.textContent.trim())}</span></a>`).join("") + "</div>").join("") +
    (voceIndirizzo ? '<div class="foglio-griglia" style="margin-top:8px">' + voceIndirizzo + "</div>" : "") + "</div>";
  document.body.appendChild(foglio);
  const bIndirizzo = $("[data-cambia-indirizzo]", foglio);
  if (bIndirizzo) bIndirizzo.onclick = () => android("cambiaIndirizzo");
  const chiudi = () => { foglio.hidden = true; altro.setAttribute("aria-expanded", "false"); };
  altro.onclick = () => {
    const apri = foglio.hidden;
    foglio.hidden = !apri; altro.setAttribute("aria-expanded", String(apri));
    if (!apri || !menuInAlto()) return;
    const r = altro.getBoundingClientRect(), pannello = $(".foglio-corpo", foglio);
    pannello.style.setProperty("--sinistra-altro", Math.max(8, Math.min(r.left, innerWidth - pannello.offsetWidth - 8)) + "px");
    $$("a", foglio).find(a => a.offsetParent)?.focus({ preventScroll: true });
  };
  foglio.addEventListener("click", (e) => { if (e.target.closest("[data-chiudi-foglio], a")) chiudi(); });
  window.addEventListener("hashchange", chiudi);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !foglio.hidden) { chiudi(); if (menuInAlto()) altro.focus(); } });
  foglio.addEventListener("focusout", (e) => { if (menuInAlto() && e.relatedTarget && !foglio.contains(e.relatedTarget) && e.relatedTarget !== altro) chiudi(); });
  misuraMenu();
  if ("ResizeObserver" in window && !window.osservaMenu) {
    window.osservaMenu = new ResizeObserver(misuraMenu);
    window.osservaMenu.observe($(".voci", barra));
    window.addEventListener("resize", () => { misuraMenu(); segnaAltro(); });
  }
  // Trascinando il pannello verso il basso si chiude (dalla maniglia, o dal contenuto quando è in cima).
  const corpo = $(".foglio-corpo", foglio);
  let trascina = null;
  corpo.addEventListener("touchstart", (e) => {
    if (e.touches.length !== 1) { trascina = null; return; }
    const dallaManiglia = !!e.target.closest(".foglio-maniglia") || e.touches[0].clientY - corpo.getBoundingClientRect().top < 44;
    if (!dallaManiglia && corpo.scrollTop > 0) { trascina = null; return; }
    trascina = { y: e.touches[0].clientY, t: Date.now(), dy: 0, attivo: false };
  }, { passive: true });
  corpo.addEventListener("touchmove", (e) => {
    if (!trascina) return;
    const dy = e.touches[0].clientY - trascina.y;
    if (!trascina.attivo) {
      if (dy < 8) { if (dy < -8) trascina = null; return; }   // verso l'alto: scorre il contenuto
      trascina.attivo = true;
      corpo.style.transition = "none";
    }
    e.preventDefault();
    trascina.dy = Math.max(0, dy);
    corpo.style.transform = `translateY(${trascina.dy}px)`;
  }, { passive: false });
  const fine = () => {
    if (!trascina || !trascina.attivo) { trascina = null; return; }
    const { dy, t } = trascina;
    trascina = null;
    const veloce = dy > 40 && Date.now() - t < 250;
    corpo.style.transition = "transform .2s ease";
    if (dy > Math.min(140, corpo.offsetHeight * 0.25) || veloce) {
      corpo.style.transform = "translateY(100%)";
      setTimeout(() => { chiudi(); corpo.style.transition = ""; corpo.style.transform = ""; }, 200);
    } else {
      corpo.style.transform = "";
      setTimeout(() => { corpo.style.transition = ""; }, 220);
    }
  };
  corpo.addEventListener("touchend", fine, { passive: true });
  corpo.addEventListener("touchcancel", fine, { passive: true });
  segnaAltro();
}
function segnaAltro() {
  const altro = $("#barra-altro");
  if (!altro) return;
  const attiva = $("#barra a[data-pagina].attiva");
  const impostazioni = attiva?.dataset.pagina === "impostazioni", ingranaggio = $("#vai-impostazioni");
  const fuori = !!attiva && !attiva.getClientRects().length && !(impostazioni && ingranaggio?.getClientRects().length);
  if (ingranaggio) { ingranaggio.classList.toggle("attiva", impostazioni); impostazioni ? ingranaggio.setAttribute("aria-current", "page") : ingranaggio.removeAttribute("aria-current"); }
  altro.classList.toggle("attiva", fuori);
  $$("#foglio-altro a[data-pagina-foglio]").forEach((a) => a.classList.toggle("attiva", !!attiva && a.dataset.paginaFoglio === attiva.dataset.pagina));
}
ascoltaVisione();
if (!contenitoreMisuraMobile()) { setInterval(aggiornaStato, 8000); setInterval(() => { if (!document.hidden) muoviVisione(); }, 1000); }
let ultimaRevisioneVisione = null, richiestaVisione = false;
async function controllaVisione() {
  if (document.hidden || PLAYER || richiestaVisione || !["home", "serie"].includes(rotta().pagina)) return;
  if ($("#modale:not([hidden])") || SALVATAGGI_VISTI) return;
  richiestaVisione = true;
  const revisioneRotta = REVISIONE_ROTTA;
  try {
    const d = await api("/api/visione");
    if (revisioneRotta !== REVISIONE_ROTTA || document.hidden || PLAYER) return;
    if (d.revisione !== ultimaRevisioneVisione) {
      if (await homeAggiornataAlRitorno(true)) ultimaRevisioneVisione = d.revisione;
    } else await homeAggiornataAlRitorno();
  } catch (e) { /* mantiene l'ultima interfaccia disponibile */ }
  finally { richiestaVisione = false; }
}
if (!contenitoreMisuraMobile()) setInterval(controllaVisione, 5000);


// Verifica responsive automatica: attiva esclusivamente con ?misura=1.
(function verificaResponsive() {
  const parametri = new URLSearchParams(location.search);
  if (parametri.get("misura") !== "1") return;
  // Chrome/Edge senza finestra non scendono sotto 500 px di larghezza: per misurare a 412 o 390 px la pagina
  // si carica in un riquadro largo esattamente così (viewport e media query veri) e qui si copia il risultato.
  const larghezzaRichiesta = parseInt(parametri.get("larghezza") || "0", 10);
  if (contenitoreMisuraMobile(parametri)) {
    const altezzaRichiesta = parseInt(parametri.get("altezza") || "800", 10);
    window.addEventListener("DOMContentLoaded", () => {
      const interno = new URL(location.href);
      interno.searchParams.delete("larghezza");
      const riquadro = document.createElement("iframe");
      riquadro.style.cssText = `position:fixed;left:0;top:0;border:0;z-index:2147483647;width:${larghezzaRichiesta}px;height:${altezzaRichiesta}px;background:#000`;
      let iframeCaricato = false;
      riquadro.addEventListener("load", () => { iframeCaricato = true; });
      riquadro.src = interno.href;
      document.body.appendChild(riquadro);
      const inizio = Date.now(), scadenza = inizio + 17000;
      const copia = () => {
        let dentro = null;
        try { dentro = riquadro.contentDocument && riquadro.contentDocument.getElementById("misura"); } catch (e) { /* stessa origine */ }
        if (Date.now() >= scadenza || !dentro || !dentro.textContent) {
          if (Date.now() < scadenza) setTimeout(copia, 250);
          else {
            const pre = document.createElement("pre");
            pre.id = "misura";
            pre.hidden = true;
            // Solo stati strutturali: non salvare URL, token o contenuti.
            let diagnostica = { iframeAccessibile: false, iframeCaricato, risultatoPresente: Boolean(dentro) };
            try {
              const doc = riquadro.contentDocument;
              if (doc) {
                diagnostica.iframeAccessibile = true;
                Object.assign(diagnostica, {
                  statoDocumento: doc.readyState,
                  fase: doc.documentElement?.dataset.misuraFase || "non avviata",
                  font: doc.fonts?.status,
                  larghezza: doc.documentElement?.clientWidth,
                  contenuto: Boolean(doc.querySelector("#contenuto > *")),
                  attesa: Boolean(doc.querySelector("#contenuto > .attesa, #contenuto .scheletro-hero")),
                  filtriGenere: doc.querySelectorAll(".pagina-genere .filtri button").length,
                  chipGenere: doc.querySelectorAll(".pagina-genere .chip-generi button").length,
                  appScript: Boolean(doc.querySelector('script[src="/app.js"]'))
                });
                const foglio = doc.querySelector('link[href="/app.css"]')?.sheet;
                diagnostica.css = Boolean(foglio);
                try { diagnostica.cssRegole = foglio?.cssRules?.length || 0; }
                catch (e) { diagnostica.cssRegoleErrore = true; }
              }
            } catch (e) { diagnostica.erroreLetturaIframe = true; }
            pre.textContent = JSON.stringify({ errore: "Misurazione mobile non pronta", diagnostica: { ...diagnostica, trascorsiMs: Date.now() - inizio } });
            document.body.appendChild(pre);
          }
          return;
        }
        const pre = document.createElement("pre"); pre.id = "misura"; pre.hidden = true;
        pre.textContent = dentro.textContent; document.body.appendChild(pre);
      };
      copia();
    }, { once: true });
    return;
  }
  const mutazione = parametri.get("mutazione");
  if (mutazione === "raccolta") {
    const stile = document.createElement("style");
    // flex-basis prevale su width in un contenitore flessibile: va forzato anche flex, altrimenti la rottura non rompe
    stile.textContent = "#contenuto .riga .fine { flex: 0 0 520px !important; width: 520px !important; max-width: none !important; flex-wrap: nowrap !important; justify-content: flex-end !important; }";
    document.head.appendChild(stile);
  }
  const scorrevoli = ".scorri, .calendario, #barra .voci, .mini-poster, .cartelle-tel, .impostazioni-menu, .pagina-genere .genere-filtro-riga .filtri, .pagina-genere .genere-filtro-riga .chip-generi, .generi-elenco .chip-generi, .stagioni-elenco.striscia:not(.aperto)";
  const visibile = (el) => {
    const st = getComputedStyle(el), r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && st.display !== "none" && st.visibility !== "hidden";
  };
  // un elemento tagliato da un contenitore con overflow nascosto (sfondi, locandine decorative) non esce dallo schermo
  // eccezioni dichiarate: lo sfondo sfocato dell'app è più largo dello schermo apposta (non si vede oltre il bordo)
  const DECORATIVI = "#sfondo-app";
  const tagliato = (el, larghezza) => {
    if (el.closest(DECORATIVI)) return true;
    for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) {
      const o = getComputedStyle(a).overflowX;
      if ((o === "hidden" || o === "clip") && a.getBoundingClientRect().right <= larghezza + 1) return true;
    }
    return false;
  };
  const descrivi = (el) => {
    const id = el.id ? "#" + el.id : "";
    const classi = typeof el.className === "string" && el.className.trim() ? "." + el.className.trim().split(" ").filter(Boolean).slice(0, 3).join(".") : "";
    return (el.tagName.toLowerCase() + id + classi).slice(0, 140);
  };
  const statoCss = () => {
    const foglio = document.querySelector('link[href="/app.css"]')?.sheet;
    const regole = foglio?.cssRules?.length || 0;
    // L'oggetto sheet può esistere prima che le regole abbiano effetto nel riquadro di misura.
    const applicato = Boolean(regole && !foglio.disabled &&
      getComputedStyle(document.documentElement).getPropertyValue("--fondo").trim());
    return { css: Boolean(foglio), cssRegole: regole, cssApplicato: applicato };
  };
  const misura = () => {
    const larghezza = document.documentElement.clientWidth, elementiFuori = [], controlliPiccoli = [], testiPiccoli = [];
    const ambito = document.querySelector(".player-web") || document.body;
    for (const el of ambito.querySelectorAll("*")) {
      const st = getComputedStyle(el), r = el.getBoundingClientRect();
      if (st.display === "none" || st.visibility === "hidden" || Number(st.opacity) === 0 || !r.width || !r.height || el.closest(scorrevoli)) continue;
      const controllo = el.matches("button, [role='button'], input[type='checkbox'], input[type='radio']") ||
        (ambito !== document.body && el.matches("select")) ||
        (el.matches("a[href]") && st.display !== "inline");
      const conTesto = Array.from(el.childNodes).some(n => n.nodeType === Node.TEXT_NODE && n.textContent.trim());
      // un contenitore o uno sfondo tagliato dal genitore va bene; un bottone o un testo oltre il bordo no
      // (tagliato vuol dire che l'utente non lo vede o non lo può toccare)
      if (r.right > larghezza + 1 && (controllo || conTesto || !tagliato(el, larghezza)) && !el.closest(DECORATIVI))
        elementiFuori.push({ elemento: descrivi(el), destra: Math.round(r.right), larghezza: Math.round(r.width) });
      // una casella dentro un'etichetta cliccabile si misura sull'etichetta (è quella che si tocca)
      const zona = el.matches("input[type='checkbox'], input[type='radio']") && el.closest("label") ? el.closest("label").getBoundingClientRect() : r;
      const altezzaMinima = ambito !== document.body ? 40 : 32;
      if (controllo && (zona.width + 0.5 < 40 || zona.height + 0.5 < altezzaMinima))
        controlliPiccoli.push({ elemento: descrivi(el), larghezza: Math.round(zona.width), altezza: Math.round(zona.height),
          testo: (el.getAttribute("aria-label") || el.textContent || "").trim().slice(0, 40),
          stile: { display: st.display, minHeight: st.minHeight, height: st.height, fontSize: st.fontSize,
            flexShrink: st.flexShrink, transform: st.transform },
          genitore: el.parentElement?.className });
      if (conTesto && !el.closest(".sr, .g-etichetta, .badge, .g-legenda-tag")) {
        const px = parseFloat(st.fontSize);
        if (Number.isFinite(px) && px < 12) testiPiccoli.push({ elemento: descrivi(el), px, testo: (el.textContent || "").trim().slice(0, 48) });
      }
    }
    const selettoriMisurati = [".riga .fine .bp", ".interr", ".filtri button", ".chip-generi button",
      ".hero-punti button", ".g-titolo", ".g-meta", ".g-etichetta",
      ".mini-serie .mini-poster", ".mini-serie .mini-poster img", ".pagina-recuperare .riga .corpo",
      "#testata", ".scheda-indietro", ".scheda-poster", ".scheda-info", ".scheda-sfondo", "#nuovi-home .badge-coppia > .badge", "#nuovi-home .badge-coppia > .voto-angolo",
      ".consiglio > .imm", ".consiglio > .corpo", ".scheda-info .voto-stella", ".scheda-info .voto > span:last-child",
      ".schede button", ".scheda-info .azioni .b", ".impostazioni-tab"];
    // Measure five points on selected controls; restore scroll after hit-testing.
    const controlliHit = new Set([".impostazioni-tab", ".schede button", ".scheda-info .azioni .b", ".scheda-indietro", ".filtri button", ".chip-generi button"]);
    const raggiungibile = (el) => {
      const posizioni = [];
      for (let n = el.parentElement; n; n = n.parentElement)
        posizioni.push([n, n.scrollLeft, n.scrollTop]);
      try {
        el.scrollIntoView({block: "nearest", inline: "nearest", behavior: "instant"});
        const r = el.getBoundingClientRect();
        return [[.5,.5],[.25,.25],[.75,.25],[.25,.75],[.75,.75]].map(([fx,fy]) => {
          const hit = document.elementFromPoint(r.left + r.width * fx, r.top + r.height * fy);
          return !!hit && (hit === el || el.contains(hit));
        });
      } finally {
        for (const [n, x, y] of posizioni) { n.scrollLeft = x; n.scrollTop = y; }
      }
    };
    const misurePixel = {};
    for (const selettore of selettoriMisurati) {
      misurePixel[selettore] = Array.from(document.querySelectorAll(selettore)).filter(visibile).slice(0, 30).map((el) => {
        const r = el.getBoundingClientRect();
        const puntiHit = controlliHit.has(selettore) ? raggiungibile(el) : null;
        return { larghezza: Math.round(r.width * 10) / 10, altezza: Math.round(r.height * 10) / 10,
          sinistra: Math.round(r.left * 10) / 10, destra: Math.round(r.right * 10) / 10,
          sopra: Math.round(r.top * 10) / 10, sotto: Math.round(r.bottom * 10) / 10,
          font: getComputedStyle(el).fontSize,
          chiaveFiltro: el.getAttribute("data-filtro"),
          puntiHit,
          raggiungibile: puntiHit === null ? null : puntiHit.every(Boolean),
          utilizzabile: !el.disabled && !el.closest("[inert]") && getComputedStyle(el).pointerEvents !== "none" &&
            !Array.from((function*(){ for(let n=el;n;n=n.parentElement) yield n; })()).some(n => Number(getComputedStyle(n).opacity) === 0) };
      });
    }
    const espansioniRecupero = {};
    for (const selettore of [".recupero-trama", ".recupero-piattaforme"]) {
      const dettagli = document.querySelector(selettore);
      if (!dettagli) continue;
      const sommario = dettagli.querySelector("summary"), hash = location.hash;
      const chiusa = dettagli.getBoundingClientRect().height;
      sommario.click();
      const aperta = dettagli.getBoundingClientRect().height, aperto = dettagli.open;
      const servizi = Array.from(dettagli.querySelectorAll(".servizio")).filter(visibile).length;
      sommario.click();
      espansioniRecupero[selettore] = { chiusa, aperta, aperto, servizi,
        richiusa: !dettagli.open, stessaPagina: location.hash === hash,
        altezzaSommario: sommario.getBoundingClientRect().height };
    }
    let riepilogoLungo = null, riepilogoOnline = null;
    const boxStagioni = document.querySelector("#stagioni .per-stagione"), altre = boxStagioni?.querySelector(".altre-stagioni");
    if (altre) {
      const lista = () => boxStagioni.querySelector(".stagioni-elenco"), scelta = () => boxStagioni.querySelector('[aria-pressed="true"]');
      const dentro = () => { const l = lista().getBoundingClientRect(), t = scelta().getBoundingClientRect();
        return t.left >= l.left - 1 && t.right <= l.right + 1 && t.top >= l.top - 1 && t.bottom <= l.bottom + 1; };
      const altezza = () => lista().getBoundingClientRect().height;
      const m = { iniziale: scelta().dataset.st, chiuso: altre.getAttribute("aria-expanded") === "false", sceltaVisibile: dentro(),
        righe: lista().children.length, tendine: document.querySelectorAll("#contenuto select").length, altezzaChiusa: altezza() };
      altre.click();
      Object.assign(m, { aperto: altre.getAttribute("aria-expanded") === "true", altezzaAperta: altezza(), altezzaTotale: lista().scrollHeight,
        overflowAperto: document.documentElement.scrollWidth > larghezza + 1, sceltaVisibileAperta: dentro() });
      if (rotta().pagina === "serie") {
        lista().scrollTop = lista().scrollHeight;
        const scorriPrima = lista().scrollTop, ultima = [...boxStagioni.querySelectorAll("[data-st]")].pop();
        ultima.focus({ preventScroll: true });
        ultima.click();
        Object.assign(m, { ultima: ultima.dataset.st, corrente: scelta().dataset.st, premute: boxStagioni.querySelectorAll('[aria-pressed="true"]').length,
          titolo: document.querySelector(".titolo-stagione").textContent, episodi: document.querySelector("#episodi").dataset.stagione,
          scorriPrima, scorriDopo: lista().scrollTop, ancoraAperto: lista().classList.contains("aperto"),
          fuoco: document.activeElement?.dataset?.st || "" });
        riepilogoLungo = m;
      } else riepilogoOnline = m;
      boxStagioni.querySelector(".altre-stagioni").click();
    }
    let offertePlayer = null;
    if (parametri.get("foto_player") === "1") {
      const salta = ambito.querySelector("[data-salta]"), prossimo = ambito.querySelector(".player-prossimo");
      if (salta && prossimo) {
        const testo = prossimo.querySelector("[data-prossimo-testo]");
        const prima = [salta.hidden, prossimo.hidden, salta.textContent, testo.textContent];
        try {
          salta.textContent = "Salta riassunto"; testo.textContent = "Prossimo episodio: S01E11 · Un titolo lungo";
          salta.hidden = prossimo.hidden = false;
          const a = salta.getBoundingClientRect(), b = prossimo.getBoundingClientRect();
          const bott = [salta, ...prossimo.querySelectorAll("button")];
          offertePlayer = {
            sovrapposte: a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top,
            controlli: bott.map(el => {
              const r = el.getBoundingClientRect(), hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
              return { azione: el.hasAttribute("data-salta") ? "salta" : el.hasAttribute("data-prossimo-vai") ? "guarda" : "annulla",
                dentro: r.width >= 40 && r.height >= 40 && r.left >= 0 && r.right <= larghezza + 1 && r.top >= 0 && r.bottom <= document.documentElement.clientHeight + 1,
                raggiungibile: !!hit && (el === hit || el.contains(hit)) };
            })
          };
        } finally {
          [salta.hidden, prossimo.hidden, salta.textContent, testo.textContent] = prima;
        }
      }
    }
    const report = { riepilogoOnline, offertePlayer, viewport: { larghezza, altezza: document.documentElement.clientHeight },
      overflowOrizzontale: document.documentElement.scrollWidth > larghezza + 1,
      elementiFuori, controlliPiccoli, testiPiccoli, misurePixel, espansioniRecupero, riepilogoLungo,
      diagnostica: { mobile: matchMedia("(max-width: 640px)").matches,
        font: document.fonts?.status, ...statoCss(),
        // What was measured: tells a missing element from a wrong or half-drawn page. Names only, no contents.
        pagina: rotta().pagina, disegnato: contenuto.firstElementChild ? descrivi(contenuto.firstElementChild) : "",
        schedeImpostazioni: document.querySelectorAll(".impostazioni-tab").length,
        statoDocumento: document.readyState } };
    let pre = document.getElementById("misura");
    if (!pre) { pre = document.createElement("pre"); pre.id = "misura"; pre.hidden = true; document.body.appendChild(pre); }
    pre.textContent = JSON.stringify(report);
  };
  window.addEventListener("DOMContentLoaded", () => {
    const player = parametri.get("foto_player") === "1";
    const inizio = Date.now(), scadenza = inizio + 15000;
    const nodoPronto = () => player ? document.querySelector(".player-web") :
      !contenuto.querySelector(".scheletro-hero, :scope > .attesa") && contenuto.firstElementChild;
    const stilePronto = () => statoCss().cssApplicato
      && (!document.fonts || document.fonts.status === "loaded");
    function misuraQuandoPronta() {
      const nodo = nodoPronto();
      document.documentElement.dataset.misuraFase = !nodo ? "attesa DOM" :
        !stilePronto() ? "attesa CSS/font" : "attesa stabilizzazione";
      if (Date.now() >= scadenza) {
        const pre = document.createElement("pre");
        pre.id = "misura"; pre.hidden = true;
        document.documentElement.dataset.misuraFase = "scadenza";
        pre.textContent = JSON.stringify({ errore: "Pagina o stile non pronti per la misurazione",
          dom: Boolean(nodo), ...statoCss(), font: document.fonts?.status,
          diagnostica: { dom: Boolean(nodo), ...statoCss(), font: document.fonts?.status,
            statoDocumento: document.readyState, trascorsiMs: Date.now() - inizio } });
        document.body.appendChild(pre);
      } else if (nodo && stilePronto()) {
        // Mantiene l'attesa dell'animazione e ricontrolla il nodo dopo il layout.
        setTimeout(() => {
          if (Date.now() >= scadenza) return misuraQuandoPronta();
          if (nodo === nodoPronto() && stilePronto()) {
            document.documentElement.dataset.misuraFase = "misurazione";
            misura();
            document.documentElement.dataset.misuraFase = "completata";
          }
          else misuraQuandoPronta();
        }, 650);
      } else setTimeout(misuraQuandoPronta, 100);
    }
    misuraQuandoPronta();
  }, { once: true });
})();

if (!contenitoreMisuraMobile() && new URLSearchParams(location.search).get("foto_player") === "1") {
  const mostraPlayerAnteprima = () => setTimeout(() => {
    if (!PLAYER) apriPlayer({ film: "anteprima" }, "Player di anteprima · Film", 0, true);
  }, 900);
  if (document.readyState === "complete") mostraPlayerAnteprima();
  else window.addEventListener("load", mostraPlayerAnteprima, { once: true });
}

// iPhone/iPad: Safari ignora user-scalable=no, il pizzico si ferma qui
["gesturestart", "gesturechange"].forEach((t) => document.addEventListener(t, (e) => e.preventDefault(), { passive: false }));


// Safari dalla schermata Home può riportare una viewport visuale diversa
// dall'altezza di layout durante rotazione e comparsa della tastiera.
if (navigator.standalone && window.visualViewport) {
  document.documentElement.classList.add("ios-standalone");
  const adattaViewport = () => {
    const v = window.visualViewport;
    if (v.scale === 1) document.documentElement.style.setProperty("--viewport-ios", Math.round(v.height) + "px");
  };
  window.visualViewport.addEventListener("resize", adattaViewport);
  window.addEventListener("orientationchange", adattaViewport);
  adattaViewport();
}
