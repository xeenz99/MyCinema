"use strict";
// Il PC di casa: indirizzo, sessione e richieste. La sessione va solo all'indirizzo scelto.
class Errore extends Error { constructor(tipo, messaggio) { super(messaggio || tipo); this.tipo = tipo; } }
const Memoria = {
  leggi(k) { try { return localStorage.getItem("mycinema." + k) || ""; } catch (e) { return ""; } },
  scrivi(k, v) { try { v ? localStorage.setItem("mycinema." + k, v) : localStorage.removeItem("mycinema." + k); } catch (e) { /* si ricomincia al prossimo avvio */ } },
};
/** Le ultime cose andate storte su questa TV: servono solo se si prepara una segnalazione. */
const Registro = {
  righe: [],
  scrivi(testo) { this.righe.push(new Date().toISOString() + " " + String(testo).slice(0, 300)); if (this.righe.length > 120) this.righe.shift(); },
};
window.addEventListener("error", (e) => Registro.scrivi("errore: " + e.message + " " + (e.filename || "").split("/").pop() + ":" + e.lineno));
/** I sottotitoli scelti a mano, per film o serie. L'audio riparte sempre nella lingua del programma. */
const Scelte = {
  leggi(cosa) {
    try {
      if (cosa.film && Memoria.leggi("scelte-film")) {
        const film = JSON.parse(Memoria.leggi("scelte-film"));
        if (!film.sub?.soloFilm || film.sub.soloFilm === cosa.film) return film;
      }
      return JSON.parse(Memoria.leggi("scelte") || "{}")[cosa.film || cosa.serie] || {};
    } catch (e) { return {}; }
  },
  scrivi(cosa, parte) {
    if (cosa.film) {
      const sub = parte.sub;
      if (sub && typeof sub === "object" && /^(|und|notset|unknown)$/i.test(sub.lingua || "")) parte = { ...parte, sub: { ...sub, soloFilm: cosa.film } };
      Memoria.scrivi("scelte-film", JSON.stringify(Object.assign(this.leggi(cosa), parte)));
      return;
    }
    let tutte = {};
    try { tutte = JSON.parse(Memoria.leggi("scelte") || "{}"); } catch (e) { /* si ricomincia */ }
    const id = cosa.film || cosa.serie, questa = Object.assign(tutte[id] || {}, parte);
    delete tutte[id];   // in fondo: le più vecchie escono per prime
    tutte[id] = questa;
    Memoria.scrivi("scelte", JSON.stringify(Object.fromEntries(Object.entries(tutte).slice(-150))));
  },
};
/** I punti che il PC non ha ancora ricevuto: spento, riavviato o senza rete. Restano sulla TV finché non li prende. */
const Punti = {
  leggi() { try { return JSON.parse(Memoria.leggi("punti") || "{}"); } catch (e) { return {}; } },
  // `ambito` is the scope the PC declared when the playback started, never the one found at upload:
  // a 64-hex scope, null when the PC could not tell, missing for PCs and points of earlier versions.
  gruppo(voce) { return Object.prototype.hasOwnProperty.call(voce, "ambito") ? String(voce.ambito) : ""; },
  chiave(voce) { const c = [voce.film, voce.serie, voce.st, voce.ep], g = this.gruppo(voce); return JSON.stringify(g ? [g, ...c] : c); },
  /** One point per title and scope. The limits are per scope: a profile never pushes out the points of another one. */
  tieni(voce) {
    const p = this.leggi(), k = this.chiave(voce), g = this.gruppo(voce);
    delete p[k];
    const suoi = Object.keys(p).filter((x) => this.gruppo(p[x]) === g);
    if (!suoi.length && new Set(Object.values(p).map((x) => this.gruppo(x))).size >= 10) { Registro.scrivi("punti: troppi profili in attesa"); return false; }
    suoi.slice(0, Math.max(0, suoi.length - 99)).forEach((x) => delete p[x]);
    p[k] = voce;
    Memoria.scrivi("punti", JSON.stringify(p));
    return true;
  },
  // The time of a point also carries what does not depend on the clock: the seconds since this start of the app
  // and the PC time of the last exchange, before which it cannot have happened.
  avvio: Math.random().toString(36).slice(2) + Date.now().toString(36),
  mono: () => (typeof performance === "undefined" ? 0 : performance.now() / 1000),
  istante() {
    const dopo = Number(Memoria.leggi("contatto-pc"));
    return Object.assign({ quando: Date.now() / 1000, mono: this.mono(), avvio: this.avvio }, dopo > 0 ? { dopo } : {});
  },
  /** When it was really seen, in the clock of now. [scarto]: PC time minus TV time, if the PC says it. */
  quando(v, adesso, scarto) {
    let q = v.quando;
    // Standby may stop this counter: it proves that a point is at least so old, never that it is recent.
    if (v.avvio === this.avvio && typeof v.mono === "number") { const eta = this.mono() - v.mono; if (eta >= 0 && adesso - q < eta - 60) q = adesso - eta; }
    if (Number.isFinite(scarto) && typeof v.dopo === "number") {
      const minimo = v.dopo - scarto;
      if (minimo > adesso + 60) return q;   // the clock of the PC went back: that limit means nothing
      // Impossible time: right after the last exchange. Whatever another device did later still wins.
      if (q < minimo - 5 || q > adesso + 60) q = Math.min(adesso, minimo);
    }
    return q;
  },
  /** Which pending points belong to the scope the PC declares now. The others stay here, untouched. */
  spetta(voce, attuale) {
    const g = this.gruppo(voce);
    if (attuale === undefined) return g === "";             // PC without scopes: only points born without one
    if (attuale === null) return g === "" || g === "null";  // PC that cannot identify itself, as when they were taken
    return g === attuale;
  },
  // A bounded confirmed copy is separate from pending uploads. Never replay it here.
  conferma(esito) {
    if (!Object.prototype.hasOwnProperty.call(esito, "recupero")) return true; // legacy/unversioned PC
    const r = esito.recupero, punti = esito.riprese;
    const hex = x => typeof x === "string" && /^[a-f0-9]{64}$/.test(x);
    const numero = (x, max) => typeof x === "number" && Number.isFinite(x) && x >= 0 && x <= max;
    const id = x => typeof x === "string" && x.length > 0 && x.length <= 512;
    if (!r || r.versione !== 1 || !hex(r.ambito) || !hex(r.impronta) ||
        !Number.isSafeInteger(r.revisione) || r.revisione <= 0 ||
        !Array.isArray(punti) || punti.length > 500) return false;
    const voci = [];
    for (const p of punti) {
      if (!p || !numero(p.pos,86400) || !numero(p.durata,86400) ||
          !numero(p.quando,253402300799) || p.quando <= 0 || typeof p.finito !== "boolean") return false;
      const film = id(p.film), serie = id(p.serie);
      if (film === serie || (serie && (!Number.isSafeInteger(p.st) || !Number.isSafeInteger(p.ep)))) return false;
      voci.push(Object.assign(film ? {film:p.film} : {serie:p.serie,st:p.st,ep:p.ep},
        {pos:p.pos,durata:p.durata,quando:p.quando,finito:p.finito}));
    }
    let archivio;
    try { archivio = JSON.parse(Memoria.leggi("punti-confermati") || "{}"); } catch (e) { return false; }
    if (!archivio || typeof archivio !== "object" || Array.isArray(archivio) ||
        Object.keys(archivio).some(k => !hex(k))) return false;
    const prima = archivio[r.ambito];
    if (prima) {
      if (!Number.isSafeInteger(prima.revisione) || !hex(prima.impronta) || !Array.isArray(prima.voci)) return false;
      if (r.revisione < prima.revisione) return false;
      if (r.revisione === prima.revisione) return r.impronta === prima.impronta;
    } else if (Object.keys(archivio).length >= 8) return false; // never evict a different profile
    archivio[r.ambito] = Object.assign({revisione:r.revisione,impronta:r.impronta,voci}, /^[a-f0-9]{16}$/.test(r.tratto) ? {tratto:r.tratto} : {});
    const testo = JSON.stringify(archivio);
    if (testo.length > 512000) return false;
    Memoria.scrivi("punti-confermati", testo);
    return Memoria.leggi("punti-confermati") === testo; // storage errors must not discard pending uploads
  },
  /** The complete copy the PC gives to keep, closed: it opens only there, and serves only if Windows goes back in time. One per scope. */
  custodisci(esito) {
    const r = esito.recupero, testo = esito.recupero_pacchetto;
    if (!r || typeof testo !== "string" || !testo || testo.length > 400000) return;
    try {
      const copie = JSON.parse(Memoria.leggi("copie-pc") || "{}");
      copie[r.ambito] = testo;
      const nuovo = JSON.stringify(copie);
      if (Object.keys(copie).length <= 8 && nuovo.length <= 1000000) Memoria.scrivi("copie-pc", nuovo);
    } catch (e) { /* senza copia si continua come prima */ }
  },
  /** The PC went back: it gets its own copy again. Points still waiting are sent afterwards, by the next exchange. */
  async restituisci(ambito, sessione, indirizzo) {
    let copia;
    try { copia = JSON.parse(Memoria.leggi("copie-pc") || "{}")[ambito]; } catch (e) { return false; }
    if (typeof copia !== "string" || !copia) return false;
    const esito = await Pc.chiedi("/api/posizioni", {recupero_ambito:ambito, recupero_pacchetto:copia, conferma_singola:true, recupero_confermato:true,
      adesso:Date.now() / 1000, dispositivo:Pc.nomeTv(), aperto:false, in_corso:false, voci:[]});
    if (sessione !== Pc.sessione || indirizzo !== Pc.indirizzo || !esito || esito.ok !== true || !esito.recupero || esito.recupero.ambito !== ambito) return false;
    return this.conferma(esito);
  },
  async manda(stato, ripresa) {
    const sessione = Pc.sessione, indirizzo = Pc.indirizzo, mandati = this.leggi(), attesa = Object.keys(mandati);
    if (!attesa.length && !stato) return;
    const corpo = Object.assign({ conferma_singola: true, recupero_confermato: true, adesso: Date.now() / 1000, dispositivo: Pc.nomeTv(), in_corso: false, aperto: false, voci: [] }, stato);
    let archivio, attuale, scarto;
    try { archivio = JSON.parse(Memoria.leggi("punti-confermati") || "{}"); } catch (e) { return; }
    if (!archivio || typeof archivio !== "object" || Array.isArray(archivio)) return;
    if (attesa.length || Object.keys(archivio).length) {
      // Ask only for the paired PC/profile scope; do not disclose the other scopes.
      const verifica = await Pc.chiedi("/api/posizioni", {recupero_ambito_solo:true, conferma_singola:true, recupero_confermato:true,
        adesso:corpo.adesso, dispositivo:corpo.dispositivo, aperto:corpo.aperto, in_corso:corpo.in_corso, voci:[]});
      if (sessione !== Pc.sessione || indirizzo !== Pc.indirizzo || !verifica || verifica.ok !== true) return;
      if (typeof verifica.adesso === "number") scarto = verifica.adesso - Date.now() / 1000;
      if (Object.prototype.hasOwnProperty.call(verifica,"recupero_ambito")) {
        attuale = verifica.recupero_ambito;
        try { archivio = JSON.parse(Memoria.leggi("punti-confermati") || "{}"); } catch (e) { return; }
        if (attuale === null) { if (Object.keys(archivio).length) return; }
        else {
          if (typeof attuale !== "string" || !/^[a-f0-9]{64}$/.test(attuale)) return;
          corpo.recupero_ambito = attuale;
          const prima = archivio && archivio[attuale];
          if (prima) corpo.recupero_precedente = {versione:1,ambito:attuale,revisione:prima.revisione,impronta:prima.impronta};
          if (prima && prima.tratto) corpo.recupero_precedente.tratto = prima.tratto;
        }
      } // Legacy PC: no scope discovery protocol, retain existing ACK behaviour.
    }
    const chiavi = attesa.filter((k) => this.spetta(mandati[k], attuale));
    if (!chiavi.length && !stato) return;
    if (corpo.recupero_ambito && !corpo.aperto) corpo.recupero_copia = true; // not during playback
    corpo.adesso = Date.now() / 1000; // clock offset is measured at upload, not at discovery
    corpo.voci = chiavi.map((k) => {
      const v = Object.assign({}, mandati[k], { quando: this.quando(mandati[k], corpo.adesso, scarto) });
      for (const x of ["ambito", "mono", "avvio", "dopo"]) delete v[x];
      return v;
    });
    const esito = await Pc.chiedi("/api/posizioni", corpo);
    if (!ripresa && sessione === Pc.sessione && indirizzo === Pc.indirizzo && esito && esito.ok === false && corpo.recupero_ambito &&
        ["cliente_piu_recente", "conflitto", "copia_pc_non_disponibile"].includes(esito.recupero_stato) &&
        await this.restituisci(corpo.recupero_ambito, sessione, indirizzo)) return this.manda(stato, true);
    const ora = this.leggi();   // ciò che è cambiato intanto resta da mandare
    // A successful HTTP exchange alone is not an acknowledgement of persistent progress.
    if (sessione !== Pc.sessione || indirizzo !== Pc.indirizzo || !esito || esito.ok !== true || !Array.isArray(esito.riprova) ||
        esito.riprova.some(i => !Number.isInteger(i) || i < 0 || i >= chiavi.length)) return;
    if (corpo.recupero_precedente && !esito.recupero) return;
    if (corpo.recupero_ambito && esito.recupero && esito.recupero.ambito !== corpo.recupero_ambito) return;
    if (!this.conferma(esito)) return;
    this.custodisci(esito);
    if (typeof esito.adesso === "number" && esito.adesso > 0) Memoria.scrivi("contatto-pc", String(esito.adesso));
    const riprova = new Set(esito.riprova);
    chiavi.forEach((k, i) => { if (!riprova.has(i) && JSON.stringify(ora[k]) === JSON.stringify(mandati[k])) delete ora[k]; });
    Memoria.scrivi("punti", Object.keys(ora).length ? JSON.stringify(ora) : "");
  },
};
const Pc = {
  PORTA: 47672, indirizzo: Memoria.leggi("indirizzo"), sessione: Memoria.leggi("sessione"), biglietto: "",
  normalizza(testo) {
    let t = String(testo || "").trim().replace(/\/+$/, "");
    if (!t) return "";
    if (!/^https?:\/\//i.test(t)) t = "http://" + t;
    let u;
    try { u = new URL(t); } catch (e) { return ""; }
    if (u.username || u.password || !/^[\w.:[\]-]+$/.test(u.host)) return "";
    return u.protocol + "//" + u.hostname + (u.port ? ":" + u.port : u.protocol === "http:" ? ":" + this.PORTA : "");
  },
  async chiedi(percorso, corpo, attesa) {
    const taglio = new AbortController(), orologio_ = setTimeout(() => taglio.abort(), attesa || 15000);
    let r, dati;
    try {
      r = await fetch(this.indirizzo + percorso, { method: corpo ? "POST" : "GET", redirect: "error", credentials: "omit", signal: taglio.signal, body: corpo ? JSON.stringify(corpo) : undefined,
        headers: Object.assign({ Authorization: "Bearer " + this.sessione }, corpo ? { "Content-Type": "application/json" } : {}) });
      dati = await r.json();
    } catch (e) { throw new Errore("assente"); } finally { clearTimeout(orologio_); }
    if (r.status === 403) throw new Errore("scollegata");
    if (!r.ok) throw new Errore("risposta", (dati && dati.errore) || "");
    if (percorso !== "/api/comandi") Ascolto.avvia();
    return dati;
  },
  pagina(nome, parametri) { return this.chiedi("/api/pagina?nome=" + nome + (parametri || "")); },
  async apri() { this.biglietto = (await this.chiedi("/api/biglietto")).b; },
  /** Video e locandine: chi li apre non manda la sessione, basta il biglietto. */
  media(percorso) { return !percorso || percorso[0] !== "/" ? "" : this.indirizzo + percorso + (/[?&]b=/.test(percorso) ? "" : (percorso.includes("?") ? "&" : "?") + "b=" + this.biglietto); },
  salva(indirizzo, sessione) { this.indirizzo = indirizzo; this.sessione = sessione; Memoria.scrivi("indirizzo", indirizzo); Memoria.scrivi("sessione", sessione); },

  // ---------------------------------------------------------------- collegamento
  async risponde(indirizzo, attesa) {
    const taglio = new AbortController(), t = setTimeout(() => taglio.abort(), attesa || 4000);
    try { return (await (await fetch(indirizzo + "/api/tv", { signal: taglio.signal, redirect: "error", credentials: "omit" })).json()).mycinema === true; } catch (e) { return false; } finally { clearTimeout(t); }
  },
  ipTv() { try { return webapis.network.getIp(); } catch (e) { return ""; } },
  /** Prova tutti gli indirizzi della rete di casa, a gruppi: il PC risponde in pochi millesimi di secondo. */
  async cercaInCasa(ip) {
    const m = /^(\d+\.\d+\.\d+)\.(\d+)$/.exec(ip || "");
    if (!m) return "";
    const suoi = Array.from({ length: 254 }, (_, i) => i + 1).filter((n) => n !== Number(m[2]));
    for (let i = 0; i < suoi.length; i += 32) {
      const gruppo = suoi.slice(i, i + 32).map((n) => "http://" + m[1] + "." + n + ":" + this.PORTA);
      const esiti = await Promise.all(gruppo.map((g) => this.risponde(g, 1500)));
      const quale = esiti.indexOf(true);
      if (quale >= 0) return gruppo[quale];
    }
    return "";
  },
  async codice(indirizzo) {
    let r, d;
    // text/plain: al primo contatto il PC risponde senza una domanda preliminare del motore della TV.
    try { r = await fetch(indirizzo + "/api/tv", { method: "POST", redirect: "error", credentials: "omit", headers: { "Content-Type": "text/plain" }, body: JSON.stringify({ nome: this.nomeTv() }) }); d = await r.json(); } catch (e) { throw new Errore("assente"); }
    if (r.status === 429) throw new Errore("troppe");
    if (!r.ok || !d.codice) throw new Errore("risposta");
    return d;
  },
  async esito(indirizzo, segreto) {
    try { return await (await fetch(indirizzo + "/api/tv?segreto=" + encodeURIComponent(segreto), { redirect: "error", credentials: "omit" })).json(); } catch (e) { return { stato: "attesa" }; }
  },
  nomeTv() { try { return "TV Samsung " + webapis.productinfo.getRealModel(); } catch (e) { return "TV Samsung"; } },
};
