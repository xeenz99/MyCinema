"use strict";
// Le schermate: ognuna legge i suoi dati dal PC e restituisce l'HTML. Ogni elemento con classe «f» si raggiunge col telecomando.
const $ = (s, el) => (el || document).querySelector(s);
const chi = (c) => c.film !== undefined ? "film=" + encodeURIComponent(c.film) : "serie=" + encodeURIComponent(c.serie) + "&st=" + c.st + "&ep=" + c.ep;
const corpo = (c) => c.film !== undefined ? { film: c.film } : { serie: c.serie, st: c.st, ep: c.ep };
const DISEGNI = {
  home: "M4 11l8-7 8 7v9h-5v-6H9v6H4z", cerca: "M11 4a7 7 0 1 1 0 14 7 7 0 0 1 0-14zm5 12l5 5", serie: "M4 7h16v11H4zM9 3l3 4 3-4", anime: "M4 5h16M5 9h14M8 5v15M16 5v15", film: "M4 5h16v14H4zM8 5v14M16 5v14M4 12h4M16 12h4",
  calendario: "M4 6h16v14H4zM4 10h16M8 3v5M16 3v5M8 14h2M14 14h2M8 17h2",
  impostazioni: "M10.34 5.10L10.60 2.70L13.40 2.70L13.66 5.10L15.71 5.95L17.58 4.44L19.56 6.42L18.05 8.29L18.90 10.34L21.30 10.60L21.30 13.40L18.90 13.66L18.05 15.71L19.56 17.58L17.58 19.56L15.71 18.05L13.66 18.90L13.40 21.30L10.60 21.30L10.34 18.90L8.29 18.05L6.42 19.56L4.44 17.58L5.95 15.71L5.10 13.66L2.70 13.40L2.70 10.60L5.10 10.34L5.95 8.29L4.44 6.42L6.42 4.44L8.29 5.95zM12 9.1a2.9 2.9 0 1 1 0 5.8 2.9 2.9 0 0 1 0-5.8z",
  altrove: "M3 5h13v9H3zM7 18h5M18.500 9.500h2.500v9h-5v-4",
  su: "M7 11v9H4v-9zM7 11l4-8a2 2 0 0 1 2.5 2.2L13 9.5h5.5a2 2 0 0 1 2 2.3l-1.1 6.5a2 2 0 0 1-2 1.7H7", play: "M8 5l11 7-11 7z", pausa: "M8 5v14M16 5v14", indietro: "M4.5 12A7.5 7.5 0 1 0 7 6.4M7.5 2.8L6.8 6.8L10.8 7.4", avanti: "M19.5 12A7.5 7.5 0 1 1 17 6.4M16.5 2.8L17.2 6.8L13.2 7.4", tracce: "M3.5 5.5h17v13h-17zM7 11h4M13.500 11h3.500M7 14.800h7M16.500 14.800h.5", chiudi: "M6 6l12 12M18 6L6 18", prossimo: "M6 5l9 7-9 7zM18 5v14", formato: "M3 5h18v14H3zM7 12h10M7 12l2.500-2.500M7 12l2.500 2.500M17 12l-2.500-2.500M17 12l-2.500 2.500", visto: "M5 12l5 5 9-10",
};
const segno = (n) => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${DISEGNI[n]}"/></svg>`;
const icona = (n, nome) => `<button class="f tondo" data-p="${n}" aria-label="${esc(nome)}">${segno(n)}</button>`;
/** Un comando del player: segno e nome, uguale sul telefono e sul PC. */
const voceP = (n, nome) => `<button class="f p-voce" data-p="${n}" aria-label="${esc(nome)}">${segno(n)}<span>${esc(nome)}</span></button>`;
const pulsante = (testo, attributi, classe) => `<button class="f pulsante ${classe || ""}" ${attributi || ""}>${testo}</button>`;
const img = (percorso, classe, titolo) => `<span class="foto ${classe}"><b>${esc(titolo || "")}</b>${percorso ? `<img loading="lazy" decoding="async" alt="" src="${esc(Pc.media(percorso))}" onerror="this.remove()">` : ""}</span>`;
const barra = (pct) => pct > 0 ? `<span class="avanzamento"><i style="width:${Math.min(100, pct)}%"></i></span>` : "";
const rotta = (t) => t.tipo === "film" ? "film/" + t.id : "serie/" + t.id;
const scheda = (t) => `<button class="f scheda" data-vai="${esc(rotta(t))}" aria-label="${esc(t.titolo)}">${img(t.poster, "locandina", t.titolo)}${t.visto || (t.totale && t.visti >= t.totale) ? `<em class="visto">${tr("visto")}</em>` : ""}${t.totale && t.visti && t.visti < t.totale ? barra(100 * t.visti / t.totale) : ""}<span class="t">${esc(t.titolo)}</span><span class="s">${esc(t.anno || "")}</span></button>`;
/** Un film di un universo (Marvel, DC…): sul PC si apre, se manca si vede soltanto. */
const schedaCollegata = (p, mio) => {
  const nota = p.questo ? tr(p.tipo === "serie" ? "questa" : "questo") : p.prossimo ? tr("prossimo_breve") : p.visto ? tr("visto") : p.hai ? "" : tr("manca");
  return `<button class="f scheda ${mio || p.questo || p.visto ? "" : "assente"}" ${mio && !p.questo ? `data-vai="${esc(rotta(mio))}"` : 'data-niente=""'} aria-label="${esc(p.titolo)}">${img(p.poster, "locandina", p.titolo)}${nota ? `<em class="${p.visto && !p.questo ? "visto" : "nota-film"}">${nota}</em>` : ""}<span class="t">${esc(p.titolo)}</span><span class="s">${esc(p.anno)}${p.tipo === "serie" ? " · " + tr("serie") : ""}</span></button>`;
};
/** Un titolo trovato online: se ce l'hai si apre, altrimenti OK mostra di che parla e lo mette in «Da recuperare». */
const schedaOnline = (t) => t.link ? `<button class="f scheda" data-vai="${esc(t.link.replace(/^#\//, ""))}" aria-label="${esc(t.titolo)}">${img(t.poster, "locandina", t.titolo)}<em class="visto">${tr(t.visto ? "visto" : "ce_lhai")}</em><span class="t">${esc(t.titolo)}</span><span class="s">${esc(t.anno)}</span></button>`
  : `<button class="f scheda online" data-online="${esc(JSON.stringify({ voce: t.voce, si: !t.in_lista, trama: t.trama, anno: t.anno, voto: t.voto }))}" aria-label="${esc(t.titolo + " · " + tr(t.in_lista ? "in_lista" : "manca"))}">${img(t.poster, "locandina", t.titolo)}${t.in_lista || t.visto ? `<em class="${t.in_lista ? "nota-film" : "visto"}">${t.in_lista ? "✓ " + tr("in_lista") : tr("visto")}</em>` : ""}<span class="t">${esc(t.titolo)}</span><span class="s">${esc([t.anno, tr(t.tipo === "film" ? "film" : t.tipo === "anime" ? "anime" : "serie")].filter(Boolean).join(" · "))}</span></button>`;
const riga = (nome, voci) => voci.length ? `<section class="riga" data-riga><h2>${esc(nome)}</h2><div class="scorri">${voci.join("")}</div></section>` : "";
const dati = (t, durata) => `<p class="dati">${[t.voto ? "★ " + Number(t.voto).toFixed(1) : "", t.anno, durata ? tr("minuti", durata) : "", (t.generi || []).slice(0, 3).join(" · ")].filter(Boolean).map((x) => `<span>${esc(x)}</span>`).join("")}</p>`;
/** Il tuo giudizio, per i consigli: di nuovo OK sullo stesso pollice lo toglie. */
const pollici = (t, cosa) => t.tmdb ? [[1, "mi_piace"], [-1, "non_piace"]].map(([v, nome]) => `<button class="f tondo pollice ${v < 0 ? "giu" : ""} ${t.giudizio === v ? "si" : ""}" aria-pressed="${t.giudizio === v}" aria-label="${tr(nome)}" data-posto="pollice${v}" data-fatto="manda" data-manda='${esc(JSON.stringify(Object.assign({ azione: "giudica", voto: t.giudizio === v ? 0 : v }, cosa)))}'>${segno("su")}</button>`).join("") : "";
const online = (t) => !t.online && !String(t.id).startsWith("online-");

const Schermate = {
  async home() {
    const h = await App.libreria();
    if (!h.pronta) return { html: `<div class="messaggio"><div class="ruota"></div><p>${tr("lettura")}</p></div>`, fra: 2500 };
    const primo = (h.evidenza || []).filter(online)[0];
    const c = (h.continua || []).filter((x) => x.puoi_guardare !== false);
    const vetrina = primo ? `<header class="vetrina">${img(primo.sfondo || primo.poster, "sfondo")}<div class="dentro"><h1>${esc(primo.titolo)}</h1>${dati(primo)}<p class="trama">${esc(primo.trama)}</p><div class="azioni" data-riga>${pulsante(tr("dettagli"), `data-vai="${esc(rotta(primo))}"`, "pieno")}</div></div></header>` : "";
    const continua = c.map((x) => `<button class="f larga" data-guarda='${esc(JSON.stringify(x.film ? { film: x.film } : { serie: x.serie, st: x.st, ep: x.ep }))}' ${h.riprese ? `data-altro='${esc(JSON.stringify({ continua: true, cosa: x.film ? { film: x.film } : { serie: x.serie, st: x.st, ep: x.ep }, sigla: x.titolo }))}'` : ""} data-nome="${esc(x.titolo + (x.film ? "" : " · " + sigla(x.st, x.ep)))}" aria-label="${esc((x.punto_s > 0 ? tr("riprendi", orologio(x.punto_s)) : tr("guarda")) + " · " + x.titolo)}">${img(x.sfondo || x.poster, "panorama", x.titolo)}${barra(x.pct)}<span class="t">${esc(x.titolo)}</span><span class="s">${esc([x.film ? "" : sigla(x.st_visuale == null ? x.st : x.st_visuale, x.ep_visuale == null ? x.ep : x.ep_visuale), x.resto ? tr("mancano", x.resto) : ""].filter(Boolean).join(" · "))}</span></button>`);
    return { html: vetrina + riga(tr("continua"), continua) + riga(tr("coda"), (h.coda || []).map(scheda)) + riga(tr("nuovi"), (h.nuovi || []).filter(online).map(scheda)) + riga(tr("serie"), h.serie.slice(0, 20).map(scheda)) + riga(tr("anime"), h.anime.slice(0, 20).map(scheda)) + riga(tr("film"), h.film.slice(0, 20).map(scheda)), fuoco: c.length ? ".larga" : ".pulsante" };
  },
  async elenco(tipo) {
    const h = await App.libreria(), voci = (h[tipo] || []).slice().sort((a, b) => a.titolo.localeCompare(b.titolo, LINGUA));
    return { html: `<h1 class="titolo">${tr(tipo)} <small>${voci.length}</small></h1>` + (voci.length ? `<div class="griglia">${voci.map(scheda).join("")}</div>` : `<p class="vuoto">${tr("vuoto")}</p>`) };
  },
  async cerca(testo) {
    const h = await App.libreria(), parole = Ricerca.parole(testo || "").split(" ").filter(Boolean), voci = Ricerca.trova(h.serie.concat(h.anime, h.film), testo || "").slice(0, 60);
    return { html: `<h1 class="titolo">${tr("cerca")}</h1><input class="f campo" id="testo" type="text" autocomplete="off" placeholder="${tr("cerca_dentro")}" value="${esc(testo || "")}">` + (voci.length ? `<h2 class="gruppo">${tr("in_libreria")}</h2><div class="griglia corta">${voci.map(scheda).join("")}</div>` : "")
      + (parole.length ? `<div id="online">${this.trovati && this.trovati.testo === String(testo).trim() ? this.trovati.html : `<p class="vuoto">${tr("cerco_online")}</p>`}</div>` : ""), fuoco: "#testo" };
  },
  /** Come sul PC e sui telefoni: attori e registi, saghe e titoli che non hai. Arriva dopo i risultati della libreria. */
  async cercaOnline() {
    const c = $("#testo"), testo = c ? c.value.trim() : "";
    if (!$("#online") || this.trovati && this.trovati.testo === testo) return;
    let d, html;
    try { d = testo.length < 2 ? {} : await Pc.pagina("cerca", "&q=" + encodeURIComponent(testo)); } catch (e) { d = { errore: "rete" }; }
    const box = $("#online");
    if (!box || !$("#testo") || $("#testo").value.trim() !== testo) return;   // intanto è stato scritto altro
    if (d.tmdb === false) html = `<p class="vuoto">${tr("serve_tmdb")}</p>`;
    else {
      html = (d.persone || []).filter((p) => p.nella.length).map((p) => riga(tr("con", p.nome), p.nella.map(schedaOnline))).join("") + (d.saghe || []).map((s) => riga(s.nome + " · " + tr("ne_hai", s.hai + "/" + s.parti.length), s.parti.map(schedaOnline))).join("")
        + ((d.titoli || []).length ? `<h2 class="gruppo">${tr("online")}</h2><div class="griglia">${d.titoli.map(schedaOnline).join("")}</div>` : "");
      if (!html) html = d.errore ? `<p class="vuoto">${tr("online_no")}</p>` : $(".griglia") ? "" : `<p class="vuoto">${tr("nessuno")}</p>`;
      if (!d.errore) this.trovati = { testo, html };
    }
    const dentro = box.contains(document.activeElement) || box.contains(Fuoco.attivo());
    box.innerHTML = html;
    if (dentro) Fuoco.primo("#testo");
  },
  /** Gli episodi per giorno: quelli in arrivo, oppure quelli già usciti che sul PC non ci sono. */
  async calendario(parametro) {
    const passati = parametro.split("|")[1] === "passati", [c] = await Promise.all([Pc.pagina("uscite", "&extra=1"), App.libreria()]);
    if (c.pronta === false) return { html: `<div class="messaggio"><div class="ruota"></div><p>${tr("lettura")}</p></div>`, fra: 2500 };
    const voci = (passati ? c.recenti : c.arrivo_tutto || c.arrivo) || [], prima = passati ? c.mancanti_prima || [] : [], giorni = new Map();
    voci.forEach((u) => giorni.set(u.iso || "", (giorni.get(u.iso || "") || []).concat(u)));
    const casella = (u, titolo, sotto, poster) => `<button class="f uscita" data-posto="${esc([u.id, u.st, u.ep].join("-"))}" data-vai="${esc("serie/" + u.id)}" aria-label="${esc(titolo + " · " + sotto)}">${poster === undefined ? "" : img(poster, "piccola", "")}<span class="corpo"><span class="t">${esc(titolo)}</span><span class="s">${esc(sotto)}</span></span></button>`;
    const giorno = ([iso, lista]) => {
      const d = iso ? new Date(iso + "T12:00:00") : null, parte = (o) => d.toLocaleDateString(LINGUA, o);
      const data = d ? `<b>${d.getDate()}</b><span>${esc(parte({ month: "long" }))}</span><small>${esc(Regole.quando(lista[0].giorni) || parte({ weekday: "long" }))}</small>` : `<span>${tr("senza_data")}</span>`;
      return `<section class="giorno ${lista[0].giorni === 0 ? "oggi" : ""}"><h2>${data}</h2><div class="uscite" data-riga>${lista.map((u) => u.extra ? consigliata(u) : casella(u, u.serie, sigla(u.st, u.ep) + (u.titolo ? " · " + u.titolo : ""), u.poster)).join("")}</div></section>`;
    };
    // Di quello che non hai: OK lo mette in «Da recuperare», o lo toglie.
    const consigliata = (u) => {
      const nota = tr({ per_te: "per_te", cinema: "al_cinema" }[u.extra] || "popolare"), sotto = (u.film ? tr("film") : u.st && u.ep ? sigla(u.st, u.ep) : tr("nuova")) + (u.titolo ? " · " + u.titolo : "");
      return `<button class="f uscita consigliata" data-posto="${esc(u.rif)}" data-lista="${esc(JSON.stringify({ voce: u.voce, si: !u.in_lista }))}" aria-label="${esc([nota, u.serie, sotto, u.in_lista ? tr("in_lista") : tr("ok_lista")].join(" · "))}">${img(u.poster, "piccola", "")}<span class="corpo"><em class="${u.extra === "per_te" ? "tua" : ""}">${nota}</em><span class="t">${esc(u.serie)}</span><span class="s">${esc(u.in_lista ? "✓ " + tr("in_lista") : sotto)}</span></span></button>`;
    };
    const mancante = (p) => `<button class="f uscita" data-posto="${esc(p.id + "-x-x")}" data-vai="${esc("serie/" + p.id)}" aria-label="${esc(p.titolo + " · " + tr(p.n === 1 ? "un_episodio" : "n_episodi", p.n))}">${img(p.poster, "piccola", "")}<span class="corpo"><span class="t">${esc(p.titolo)}</span><span class="s">${esc(tr(p.n === 1 ? "un_episodio" : "n_episodi", p.n))}${p.stagioni ? " · " + esc(tr("stagioni_m", p.stagioni)) : ""}</span>${p.usciti ? `<span class="quanti">${p.hai}/${p.usciti}</span>` + barra(100 * p.hai / p.usciti) : ""}</span></button>`;
    const mostra = !passati && c.consigli !== undefined ? `<button class="f gettone ${c.consigli ? "si" : ""}" aria-pressed="${c.consigli}" data-imposta="uscite_extra" data-valore="${!c.consigli}">${tr("consigliate")}</button>` : "";
    const scelte = [["arrivo", "in_arrivo"], ["passati", "gia_usciti"]].map(([k, nome]) => `<button class="f gettone ${passati === (k === "passati") ? "si" : ""}" aria-pressed="${passati === (k === "passati")}" data-stagione="${k}">${tr(nome)}</button>`).join("");
    const vecchi = prima.length ? `<section class="giorno"><h2><span>${tr("piu_vecchi")}</span></h2><div class="uscite" data-riga>${prima.map(mancante).join("")}</div></section>` : "";
    return { html: `<h1 class="titolo">${tr("calendario")}</h1><div class="stagioni" data-riga>${scelte}${mostra}</div><div class="agenda">${Array.from(giorni).map(giorno).join("") + vecchi || `<p class="vuoto">${tr(passati ? "niente_manca" : "niente_arrivo")}</p>`}</div>`, fuoco: ".uscita", fra: !passati && c.consigli_in_arrivo ? 5000 : 0 };
  },
  async film(id) {
    const [f, h] = await Promise.all([Pc.chiedi("/api/film?id=" + encodeURIComponent(id)), App.libreria()]);
    const punto = ((h.riprese || h.continua || []).find((x) => x.film === id) || {}).punto_s || 0, c = esc(JSON.stringify({ film: id })), nome = esc(f.titolo);
    const saga = f.saga ? f.saga.parti.filter((p) => p.hai && !p.questo).map((p) => h.film.find((x) => x.titolo === p.titolo && String(x.anno) === String(p.anno))).filter(Boolean) : [];
    // Marvel, DC…: tutti in ordine di uscita, anche quelli che mancano; si parte da questo.
    const c2 = f.collegati ? f.collegati.parti : [], qui = c2.findIndex((p) => p.questo);
    const carta = (p) => schedaCollegata(p, p.serie ? { tipo: "serie", id: p.serie } : h.film.find((x) => x.id === p.film));
    const collegati = c2.slice(Math.max(0, qui - 1)).map(carta);
    return { html: testa(f, f.durata, `${pulsante(segno("play") + (punto ? tr("riprendi", orologio(punto)) : tr("guarda")), `data-guarda='${c}' data-nome="${nome}"`, "pieno")}${punto ? pulsante(tr("da_capo"), `data-guarda='${c}' data-nome="${nome}" data-da="0"`) : ""}${pulsante(tr(f.visto ? "segna_non_visto" : "segna_visto"), `data-visto='${esc(JSON.stringify({ film: id, visto: !f.visto }))}'`)}${pulsante((f.in_coda ? "✓ " : "") + tr(f.in_coda ? "in_coda" : "metti_coda"), `data-posto="coda" data-fatto="manda" data-manda='${esc(JSON.stringify({ azione: "coda", cosa: f.in_coda ? "togli" : "aggiungi", film: id }))}'`)}${pollici(f, { film: id })}`) + (f.saga ? riga(f.saga.nome, saga.map(scheda)) : "") + (collegati.length ? riga(f.collegati.nome, collegati) : "") + (f.altre ? riga(f.altre.nome, f.altre.parti.map(carta)) : ""), fuoco: ".pieno" };
  },
  /** Marvel, DC… anche dalla scheda di una serie. Arriva dopo: la prima volta il PC deve chiedere molte cose. */
  async serieCollegate() {
    const box = $("#collegati"), chi = box.dataset.tmdb;
    let r, h;
    try { [r, h] = await Promise.all([Pc.chiedi("/api/collegati?tipo=tv&id=" + encodeURIComponent(chi)), App.libreria()]); } catch (e) { return; }
    const carta = (p) => schedaCollegata(p, p.serie ? { tipo: "serie", id: p.serie } : (h.film || []).find((x) => x.id === p.film));
    const html = [r.collegati, r.altre].filter(Boolean).map((g) => riga(g.nome, g.parti.slice(Math.max(0, g.parti.findIndex((p) => p.questo) - 1)).map(carta))).join("");
    const uguale = html === (this.unite && this.unite.chi === chi ? this.unite.html : "");   // già sullo schermo: il fuoco non si tocca
    this.unite = { chi, html };
    if (uguale || box !== $("#collegati")) return;
    const a = Fuoco.attivo(), nome = a && box.contains(a) ? App.nomeDi(a) : "";
    box.innerHTML = html;
    if (nome) { const torna = App.trova(nome); if (torna) Fuoco.metti(torna); else Fuoco.primo(".pieno"); }
  },
  async serie(parametro) {
    const [id, scelta] = parametro.split("|");
    const [grezza, h] = await Promise.all([Pc.chiedi("/api/serie?id=" + encodeURIComponent(id)), App.libreria()]);
    const s = Object.assign({}, grezza, grezza.visualizzazione_stagioni || {}), p = s.prossimo_da_vedere;
    const codici = (st, e) => ({ serie: id, st: e.st_canonica === undefined ? st : e.st_canonica, ep: e.ep_canonico === undefined ? e.n : e.ep_canonico });
    const punto = (c) => ((h.riprese || h.continua || []).find((x) => x.serie === id && x.st === c.st && x.ep === c.ep) || {}).punto_s || 0;
    const attuale = s.stagioni.find((x) => String(x.n) === scelta) || s.stagioni.find((x) => p && x.n === p.st) || s.stagioni[0] || { n: 0, episodi: [] };
    const da = p && codici(p.st, { n: p.ep, st_canonica: p.st_canonica, ep_canonico: p.ep_canonico }), quando = da && punto(da);
    const stagioni = s.stagioni.length > 1 ? `<div class="stagioni" data-riga>${s.stagioni.map((x) => `<button class="f gettone ${x === attuale ? "si" : ""}" aria-pressed="${x === attuale}" data-stagione="${x.n}">${x.n ? tr("stagione", x.n) : tr("speciali")}</button>`).join("")}</div>` : "";
    const episodi = attuale.episodi.map((e) => {
      const c = codici(attuale.n, e), q = punto(c), nome = e.titolo || tr("episodio", e.n);
      return `<button class="f episodio ${e.hai ? "" : "manca"}" ${e.hai ? `data-guarda='${esc(JSON.stringify(c))}' data-nome="${esc(s.titolo + " · " + sigla(attuale.n, e.n))}"` : 'data-niente=""'} ${e.arrivo || s.ex ? "" : `data-altro='${esc(JSON.stringify(Object.assign({ sigla: sigla(attuale.n, e.n), hai: e.hai, visto: e.visto }, c)))}'`}>${img(e.immagine, "panorama", String(e.n))}${q && e.durata ? barra(100 * q / (e.durata * 60)) : ""}<span class="corpo"><span class="t">${e.n}. ${esc(nome)} ${e.visto ? `<em class="visto">${tr("visto")}</em>` : ""}</span><span class="s">${esc(e.hai ? (e.durata ? tr("minuti", e.durata) : "") : e.arrivo ? e.data || "" : tr("non_sul_pc"))}</span><span class="d">${esc(e.trama || "")}</span></span></button>`;
    }).join("");
    const aiuto = s.ex || !attuale.episodi.length ? "" : `<p class="nota suggerimento">${tr("tieni_ok")}</p>`;
    const tutti = attuale.episodi.filter((e) => e.hai), visti = tutti.length && tutti.every((e) => e.visto), gruppi = {};
    tutti.forEach((e) => { const c = codici(attuale.n, e); (gruppi[c.st] = gruppi[c.st] || []).push(c.ep); });
    const manca = s.manca_prima ? `<p class="nota manca-prima">${tr("manca_prima", sigla(s.manca_prima.st, s.manca_prima.ep))}${p && s.manca_prima.quanti > 1 ? " " + sigla(p.st, p.ep) + ": " + tr("ne_mancano", s.manca_prima.quanti) + "." : ""}</p>` : "";
    return { html: testa(s, 0, `${da ? pulsante(segno("play") + (quando ? tr("riprendi", sigla(p.st, p.ep) + " · " + orologio(quando)) : s.manca_prima ? tr("guarda_lo_stesso", sigla(p.st, p.ep)) : tr("guarda") + " " + sigla(p.st, p.ep)), `data-guarda='${esc(JSON.stringify(da))}' data-nome="${esc(s.titolo + " · " + sigla(p.st, p.ep))}"`, "pieno") : ""}${tutti.length ? pulsante(tr(visti ? "segna_non_visto" : "segna_visto") + " · " + (attuale.n ? tr("stagione", attuale.n) : tr("speciali")), `data-visto='${esc(JSON.stringify(Object.keys(gruppi).map((st) => ({ serie: id, st: Number(st), episodi: gruppi[st], visto: !visti }))))}'`) : ""}${s.storia ? pulsante(tr("storia"), `data-vai="${esc("storia/" + id)}"`) : ""}${pollici(s, { serie: id })}`, manca) + stagioni + aiuto + `<div class="episodi">${episodi}</div>` + (s.tmdb ? `<div id="collegati" data-tmdb="${esc(s.tmdb)}">${this.unite && this.unite.chi === String(s.tmdb) ? this.unite.html : ""}</div>` : ""), fuoco: scelta === undefined ? ".pieno" : ".gettone.si" };
  },
  /** «La storia fin qui»: le trame degli episodi già visti. Ogni blocco prende il fuoco, così si scorre col telecomando. */
  async storia(id) {
    const r = await Pc.pagina("storia", "&serie=" + encodeURIComponent(id));
    if (!r.fino || !r.stagioni.length) return { html: `<h1 class="titolo">${tr("storia")}</h1><p class="vuoto">${tr("storia_vuota")}</p>` };
    return { html: `<h1 class="titolo">${esc(r.titolo)}</h1><p class="nota">${tr("storia_fino", sigla(r.fino.st, r.fino.ep))}</p>` + r.stagioni.map((st) => `<h2 class="gruppo">${tr("stagione", st.n)}</h2><div class="storia">${st.episodi.map((e) => `<button class="f" data-niente="muto"><b>${e.n}. ${esc(e.titolo)}</b><span>${esc(e.trama)}</span></button>`).join("")}</div>`).join(""), fuoco: ".storia:last-of-type .f:last-child" };
  },
  async impostazioni() {
    const s = await Pc.chiedi("/api/stato").catch(() => ({}));
    const p = await Pc.pagina("impostazioni").catch(() => null);
    // Le scelte sono di questa TV: il PC le ricorda, ma non cambiano sugli altri dispositivi.
    const riga = (nome, chiave, valori) => p && p[chiave] !== undefined ? `<h2 class="gruppo">${tr(nome)}</h2><div class="stagioni" data-riga>${valori.map(([v, testo]) => `<button class="f gettone ${p[chiave] === v ? "si" : ""}" aria-pressed="${p[chiave] === v}" data-posto="${chiave}-${v}" data-imposta="${chiave}" data-valore="${v}">${testo}</button>`).join("")}</div>` : "";
    const siNo = [[true, tr("si")], [false, tr("no")]], secondi = (l) => l.map((n) => [n, n ? n + " s" : tr("solo_scelto")]);
    const player = riga("tasti_salto", "salto_s", secondi([5, 10, 15, 30])) + riga("prossimo_parte", "prossimo_dopo", secondi([0, 5, 10, 15, 30])) + riga("salta_da_solo", "salta_sigle", siNo) + riga("sub_forzati", "sottotitoli_forzati", siNo) + riga("sub_calma", "sottotitoli_extra", [[0, tr("normale")], [1, "+1 s"], [2, "+2 s"]]);
    const lingue = `<h2 class="gruppo">${tr("lingua")}</h2><div class="stagioni" data-riga>${[["it", "Italiano"], ["en", "English"]].map(([v, nome]) => `<button class="f gettone ${LINGUA === v ? "si" : ""}" aria-pressed="${LINGUA === v}" data-posto="lingua-${v}" data-fatto="lingua" data-scelta="${v}">${nome}</button>`).join("")}</div>`;
    return { html: `<h1 class="titolo">${tr("impostazioni")}</h1>${player ? `<p class="nota">${tr("solo_tv")}</p>` : ""}${player}${lingue}<dl><dt>${tr("computer")}</dt><dd>${esc(Pc.indirizzo.replace(/^https?:\/\//, ""))}</dd><dt>${tr("versione")}</dt><dd>${esc(App.versione())}${s.versione ? " · PC " + esc(s.versione) : ""}</dd></dl><div class="azioni" data-riga>${pulsante(tr("spegni_pc"), 'data-fatto="arresto" data-scelta="spegni" data-posto="spegni"')}${pulsante(tr("sospendi_pc"), 'data-fatto="arresto" data-scelta="sospendi" data-posto="sospendi"')}</div><div class="azioni" data-riga>${pulsante(tr("segnala"), 'data-fatto="segnala" data-posto="segnala"')}${pulsante(tr("scollega"), 'data-scollega=""')}</div><p class="fonti"><img src="tmdb.svg" alt="TMDB"><br>This product uses the TMDB API but is not endorsed or certified by TMDB.<br>${tr("fonti")}</p>` };
  },
};
const testa = (t, durata, azioni, nota = "") => `<header class="vetrina scheda-testa">${img(t.sfondo || t.poster, "sfondo")}<div class="dentro">${img(t.poster, "locandina", t.titolo)}<div><h1>${esc(t.titolo)}</h1>${dati(t, durata)}<p class="trama">${esc(t.trama)}</p>${nota}<div class="azioni" data-riga>${azioni}</div></div></div></header>`;
