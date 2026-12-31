"use strict";
// Navigazione, telecomando e collegamento al PC.
const App = {
  pila: ["home"], giro: 0, home: null,
  versione() { try { return tizen.application.getAppInfo().version; } catch (e) { return "—"; } },

  // ---------------------------------------------------------------- dati
  async libreria() {
    if (this.home && Date.now() - this.home.quando < 60000) return this.home.dati;
    await Punti.manda().catch(() => {});   // prima i punti rimasti qui, così la Home arriva già giusta
    const [d] = await Promise.all([Pc.chiedi("/api/home?avviso_file=1"), Pc.apri()]);   // il biglietto cambia se il PC si riavvia
    if (d.pronta) this.home = { quando: Date.now(), dati: d };
    if (!Player.aperto) this.avvisoFile(d.avviso_file);
    return d;
  },
  avvisoFile(v) {
    if (!v || typeof v.id !== "number" || typeof v.testo !== "string") return;
    const k = "ultimo_file_" + Pc.indirizzo;
    this.avvisiFile = this.avvisiFile || Object.create(null);
    if (v.id <= Math.max(this.avvisiFile[k] || 0, Number(Memoria.leggi(k) || 0))) return;
    this.avvisiFile[k] = v.id;
    Memoria.scrivi(k, String(v.id));
    this.avviso(v.testo);
  },
  /** Dopo un video o un segno la pagina si rilegge, e il fuoco resta dov'era. */
  riletti() { this.home = null; return this.disegna(true); },

  // ---------------------------------------------------------------- schermate
  vai(rotta) { const a = Fuoco.attivo(); if (a) this.pila[this.pila.length - 1] = this.pila[this.pila.length - 1].split("#")[0] + "#" + this.nomeDi(a); this.pila.push(rotta); this.disegna(); },
  nomeDi(e) { for (const k of ["posto", "vai", "guarda", "visto", "stagione", "menu"]) if (e.dataset[k] !== undefined) return k + "=" + (k === "visto" ? "" : e.dataset[k]); return ""; },
  trova(nome) { const i = nome.indexOf("="), k = nome.slice(0, i), v = nome.slice(i + 1); return i < 0 ? null : Array.from(document.querySelectorAll(`.f[data-${k}]`)).find((e) => k === "visto" || e.dataset[k] === v); },
  async disegna(stessa) {
    const giro = ++this.giro, el = $("#foglio"), [rotta, ricordo] = this.pila[this.pila.length - 1].split("#"), i = rotta.indexOf("/");
    const nome = i < 0 ? rotta : rotta.slice(0, i), parametro = i < 0 ? undefined : rotta.slice(i + 1), a = Fuoco.attivo(), prima = stessa && a ? this.nomeDi(a) : ricordo;
    this.menu(nome === "elenco" ? parametro : nome);
    if (!stessa) el.innerHTML = '<div class="messaggio"><div class="ruota"></div></div>';
    clearTimeout(this.fra);
    let r;
    try { r = await Schermate[nome](parametro); } catch (e) {
      if (giro !== this.giro) return;
      if (e.tipo === "scollegata") return this.collega(tr("scollegata"));
      if (stessa) return this.avviso(tr("pc_spento"));
      el.innerHTML = `<div class="messaggio"><h2>${tr(e.tipo === "assente" ? "pc_spento" : "errore")}</h2><div class="azioni">${pulsante(tr("riprova"), 'data-riprova=""', "pieno")}</div></div>`;
      if (!Player.aperto) Fuoco.primo();
      this.fra = setTimeout(() => { if (!Player.aperto) this.disegna(); }, 15000);
      return;
    }
    if (giro !== this.giro) return;
    el.innerHTML = r.html;
    if (!stessa) { Fuoco.scorri(null); el.classList.remove("entra"); void el.offsetWidth; el.classList.add("entra"); }
    if (!Player.aperto && !$(".finestra")) { const torna = prima && this.trova(prima); if (torna) Fuoco.metti(torna); else if (!(a && a.closest("#menu") && a.isConnected && stessa)) Fuoco.primo(r.fuoco); }
    if (r.fra) this.fra = setTimeout(() => this.disegna(true), r.fra);
    if ($("#online")) Schermate.cercaOnline();
    if ($("#collegati")) Schermate.serieCollegate();
  },
  menu(attivo) {
    const voci = [["home", "home"], ["cerca", "cerca"], ["serie", "elenco/serie"], ["anime", "elenco/anime"], ["film", "elenco/film"], ["calendario", "calendario/arrivo"], ["impostazioni", "impostazioni"]], el = $("#menu");
    if (!el.innerHTML) el.innerHTML = "<i></i>" + voci.map(([n, r]) => `<button class="f" data-menu="${r}" data-n="${n}" aria-label="${tr(n)}">${segno(n)}<span>${tr(n)}</span></button>`).join("");
    el.hidden = false;
    el.querySelectorAll("button").forEach((b) => b.classList.toggle("si", b.dataset.n === attivo && this.pila.length === 1));
  },
  avviso(testo) { const a = $("#avviso"); a.textContent = testo; a.classList.add("su"); clearTimeout(this.viaAvviso); this.viaAvviso = setTimeout(() => a.classList.remove("su"), 4000); },

  // ---------------------------------------------------------------- azioni
  async premi(e) {
    const d = e.dataset;
    if (e.closest("#player")) return Player.premi(d.p);
    if (d.menu) { this.pila = [d.menu]; await this.disegna(); if (d.menu === "cerca" && this.pila[0] === "cerca" && $("#testo")) scrivi($("#testo")); return undefined; }
    if (d.vai) return this.vai(d.vai);
    if (d.guarda) return Player.apri(JSON.parse(d.guarda), d.nome, d.da === undefined ? {} : { da: Number(d.da) });
    if (d.stagione !== undefined) { this.pila[this.pila.length - 1] = this.pila[this.pila.length - 1].split("#")[0].split("|")[0] + "|" + d.stagione; return this.disegna(true); }
    if (d.visto) {
      const segni = [].concat(JSON.parse(d.visto));
      try { for (const s of segni) await Pc.chiedi("/api/visto", s); } catch (x) { this.avviso(tr("non_salvato")); }
      return this.riletti();
    }
    if (d.lista) return this.lista(JSON.parse(d.lista));
    if (d.online) return this.titoloOnline(e);
    if (d.imposta) {
      try { await Pc.chiedi("/api/fai", { azione: "imposta", chiave: d.imposta, valore: JSON.parse(d.valore) }); } catch (x) { this.avviso(tr("non_salvato")); }
      return this.disegna(true);
    }
    if (d.riprova !== undefined) return this.disegna();
    if (d.scollega !== undefined) { Pc.salva(Pc.indirizzo, ""); return this.collega(tr("scollegata")); }
    if (d.fatto) return this[d.fatto](e);
    if (e.id === "testo") return undefined;
    return undefined;
  },
  /** Un titolo che non hai: dentro o fuori da «Da recuperare». */
  async lista(x) {
    try { const r = await Pc.chiedi("/api/fai", { azione: x.si ? "lista_aggiungi" : "lista_togli", voci: [x.voce] }); this.avviso(tr(!r.ok ? "non_salvato" : x.si ? "messo_in_lista" : "tolto_da_lista", x.voce.nome)); } catch (e) { this.avviso(tr("non_salvato")); }
    return this.disegna(true);
  },
  titoloOnline(e) {
    const x = this.online = Object.assign(JSON.parse(e.dataset.online), { scheda: e });
    this.finestra(`<h2>${esc(x.voce.nome)}</h2><p class="nota">${esc([x.anno, x.voto ? "★ " + Number(x.voto).toFixed(1) : "", tr("manca")].filter(Boolean).join(" · "))}</p>${x.trama ? `<p class="trama">${esc(x.trama)}</p>` : ""}<div class="azioni" data-riga>${pulsante(tr(x.si ? "metti_lista" : "togli_lista"), 'data-fatto="cambiaOnline"', "pieno")}${pulsante(tr("chiudi"), 'data-fatto="via"')}</div>`);
  },
  async cambiaOnline() {
    const x = this.online, s = x.scheda;
    this.via();
    let fatto = false;
    try { fatto = (await Pc.chiedi("/api/fai", { azione: x.si ? "lista_aggiungi" : "lista_togli", voci: [x.voce] })).ok; } catch (e) { /* lo dice l'avviso */ }
    this.avviso(tr(!fatto ? "non_salvato" : x.si ? "messo_in_lista" : "tolto_da_lista", x.voce.nome));
    if (!fatto) return;
    // La pagina resta dov'è: cambia solo il segno su questa locandina.
    s.dataset.online = JSON.stringify({ voce: x.voce, si: !x.si, trama: x.trama, anno: x.anno, voto: x.voto });
    const segno = $("em", s);
    if (segno) segno.remove();
    if (x.si) $(".locandina", s).insertAdjacentHTML("afterend", `<em class="nota-film">✓ ${tr("in_lista")}</em>`);
    s.setAttribute("aria-label", x.voce.nome + " · " + tr(x.si ? "in_lista" : "manca"));
    Schermate.trovati = null;
  },
  finestra(html) { const f = document.createElement("div"); f.className = "finestra"; f.innerHTML = `<div>${html}</div>`; this.ritorno = Fuoco.attivo(); document.body.appendChild(f); Fuoco.ambito = f; Fuoco.primo(); },
  via() { const f = $(".finestra"); if (!f) return false; f.remove(); Fuoco.ambito = null; Fuoco.metti(this.ritorno) || Fuoco.primo(); return true; },
  /** Le altre scelte di un episodio, tenendo premuto OK. */
  altro(e) {
    const a = JSON.parse(e.dataset.altro);
    if (a.continua) {
      this.continuaDaNascondere = a.cosa;
      return this.finestra(`<h2>${esc(a.sigla)}</h2><div class="azioni colonna">${pulsante(tr("nascondi_continua"), 'data-fatto="nascondiContinua"', "pieno")}${pulsante(tr("annulla"), 'data-fatto="via"')}</div>`);
    }
    this.episodio = { c: { serie: a.serie, st: a.st, ep: a.ep }, visto: a.visto, sigla: a.sigla };
    this.finestra(`<h2>${esc(a.sigla)}</h2><div class="azioni colonna">${pulsante(tr("sono_qui"), 'data-fatto="sonoQui"', "pieno")}<p class="nota">${tr("sono_qui_spiega")}</p>${pulsante(tr(a.visto ? "segna_non_visto" : "segna_visto"), 'data-fatto="segnaEpisodio"')}${pulsante(tr("annulla"), 'data-fatto="via"')}</div>`);
  },
  async nascondiContinua() {
    if (lungo) return;
    const c = this.continuaDaNascondere;
    this.via(); this.continuaDaNascondere = null;
    try {
      const r = await Pc.chiedi("/api/continua", c);
      if (!r.ok || !r.annulla) return this.avviso(tr("non_salvato"));
      await this.riletti();
      this.annullaContinuaDati = { ...c, annulla: r.annulla };
      this.finestra(`<h2>${tr("nascosto_continua")}</h2><div class="azioni" data-riga>${pulsante(tr("chiudi"), 'data-fatto="via"', "pieno")}${pulsante(tr("annulla"), 'data-fatto="annullaContinua"')}</div>`);
    } catch { this.avviso(tr("non_salvato")); }
  },
  async annullaContinua() {
    const c = this.annullaContinuaDati;
    this.via(); this.annullaContinuaDati = null;
    try { if (!(await Pc.chiedi("/api/continua", c)).ok) this.avviso(tr("non_salvato")); } catch { this.avviso(tr("non_salvato")); }
    return this.riletti();
  },
  async sonoQui() {
    if (lungo) return;   // il dito è ancora sul tasto che ha aperto la finestra
    const x = this.episodio;
    this.via();
    try { const r = await Pc.chiedi("/api/arrivato", x.c); this.avviso(r.ok ? tr("sei_a", x.sigla) : tr("non_salvato")); } catch (e) { this.avviso(tr("non_salvato")); }
    this.riletti();
  },
  async segnaEpisodio() {
    const x = this.episodio;
    this.via();
    try { await Pc.chiedi("/api/visto", Object.assign({ visto: !x.visto }, x.c)); } catch (e) { this.avviso(tr("non_salvato")); }
    this.riletti();
  },
  /** Finito un film della Marvel (o di una saga): il prossimo da vedere, se è sul PC. */
  async filmDopo(film) {
    const giro = Player.giro, richiesta = this.richiestaDopo = (this.richiestaDopo || 0) + 1;
    let p = {};
    try { p = await Pc.chiedi("/api/film_dopo?id=" + encodeURIComponent(film)); } catch (e) { return; }
    if (!p || !p.film || Player.aperto || Player.giro !== giro || this.richiestaDopo !== richiesta || $(".finestra")) return;
    this.dopo = p;
    this.finestra(`<h2>${tr("prossimo_vedere")}</h2><p>${esc(p.titolo)} · ${esc(p.anno)}</p><p class="nota">${esc(p.gruppo)}</p><div class="azioni" data-riga>${pulsante(segno("play") + tr("guarda"), 'data-fatto="guardaDopo"', "pieno")}${pulsante(tr("chiudi"), 'data-fatto="via"')}</div>`);
  },
  /** Un'azione già scritta nel pulsante (coda, pollici): poi la pagina si rilegge. */
  async manda(e) {
    try { const r = await Pc.chiedi("/api/fai", JSON.parse(e.dataset.manda)); if (!r.ok) this.avviso(r.errore || tr("non_salvato")); } catch (x) { return this.avviso(tr("non_salvato")); }
    this.riletti();
  },
  /** La lingua di questa TV soltanto: i testi si rileggono ripartendo. */
  async lingua(e) {
    if (e.dataset.scelta === LINGUA) return;
    Memoria.scrivi("lingua", e.dataset.scelta);
    await Pc.chiedi("/api/fai", { azione: "imposta", chiave: "lingua", valore: e.dataset.scelta }).catch(() => {});
    location.reload();
  },
  /** Da una TV non si allega niente: il file lo salva il PC, nella sua cartella Download. */
  async segnala() {
    let modello = "";
    try { modello = tizen.systeminfo.getCapability("http://tizen.org/feature/platform.version"); } catch (x) { /* resta vuoto */ }
    try {
      const r = await Pc.chiedi("/api/fai", { azione: "segnala", salva: true, cosa: "", dispositivo: { app: "MyCinema per TV", versione: this.versione(), sistema: "Tizen " + modello, modello: Pc.nomeTv(), registro: Registro.righe } });
      if (!r.ok) return this.avviso(r.errore || tr("errore"));
      this.finestra(`<h2>${tr("segnala")}</h2><p>${esc(tr("segnalato", r.nome))}</p><div class="azioni">${pulsante(tr("chiudi"), 'data-fatto="via"', "pieno")}</div>`);
    } catch (x) { this.avviso(tr("pc_spento")); }
  },
  /** Spegnere il PC o mandarlo a riposo: prima si chiede, e se qualcuno guarda o c'è una copia in corso lo si dice. */
  arresto(e) { this.spegne = e.dataset.scelta; this.finestra(`<h2>${tr("chiedi_" + this.spegne)}</h2><div class="azioni" data-riga>${pulsante(tr("si"), 'data-fatto="arrestoSi"', "pieno")}${pulsante(tr("no"), 'data-fatto="via"')}</div>`); },
  arrestoSi() { return this.arrestoManda(false); },
  arrestoForza() { return this.arrestoManda(true); },
  async arrestoManda(loStesso) {
    this.via();
    const scelta = this.spegne;
    let r;
    try { r = await Pc.chiedi("/api/fai", { azione: "arresto", scelta, lo_stesso: loStesso }); } catch (x) { return this.avviso(tr("pc_spento")); }
    if (r.ok || r.arresto && r.arresto.id) {
      const id = r.arresto && r.arresto.id || "";
      return this.finestra(`<h2>${esc(r.ok ? tr("fatto_" + scelta) : r.errore || tr("errore"))}</h2><div class="azioni" data-riga>${pulsante(tr("chiudi"), 'data-fatto="via"', "pieno")}${pulsante(tr("annulla"), 'data-fatto="arrestoNo" data-arresto="' + esc(id) + '"')}</div>`);
    }
    if (!r.motivi) return this.avviso(r.errore || tr("errore"));
    return this.finestra(`<h2>${tr("adesso_no")}</h2><p>${r.motivi.map(esc).join("<br>")}</p><div class="azioni" data-riga>${pulsante(tr("annulla"), 'data-fatto="via"', "pieno")}${pulsante(tr("lo_stesso"), 'data-fatto="arrestoForza"')}</div>`);
  },
  async arrestoNo(e) { const id = e && e.dataset.arresto; this.via(); try { const r = await Pc.chiedi("/api/fai", { azione: "arresto", scelta: "annulla", ...(id ? {id_arresto: id} : {}) }); this.avviso(r.ok ? tr("arresto_annullato") : r.errore || tr("errore")); } catch (x) { this.avviso(tr("pc_spento")); } },
  guardaDopo() { const p = this.dopo; this.via(); Player.apri({ film: p.film }, p.titolo); },
  esci() { try { tizen.application.getCurrentApplication().exit(); } catch (e) { this.via(); } },

  // ---------------------------------------------------------------- collegamento
  pagina(html) { this.giro++; clearTimeout(this.fra); this.pila = ["collega"]; $("#menu").hidden = true; $("#foglio").innerHTML = `<div class="messaggio collega"><img src="icona-cinefresh.png" alt="">${html}</div>`; Fuoco.ambito = null; Fuoco.primo(); return this.giro; },
  async collega(nota) {
    if (nota) this.avviso(nota);
    const giro = this.pagina(`<div class="ruota"></div><p>${tr("cerco_pc")}</p><div class="azioni">${pulsante(tr("scrivi_indirizzo"), 'data-fatto="scriviIndirizzo"')}</div>`);
    let trovato = Pc.indirizzo && await Pc.risponde(Pc.indirizzo) ? Pc.indirizzo : "";
    if (!trovato && giro === this.giro) trovato = await Pc.cercaInCasa(Pc.ipTv());
    if (giro !== this.giro) return undefined;
    if (trovato) return this.chiediCodice(trovato);
    return this.pagina(`<h2>${tr("non_trovato")}</h2><p>${tr("non_trovato_aiuto")}</p><div class="azioni">${pulsante(tr("riprova"), 'data-fatto="ricomincia"', "pieno")}${pulsante(tr("scrivi_indirizzo"), 'data-fatto="scriviIndirizzo"')}</div>`);
  },
  ricomincia() { return this.collega(); },
  scriviIndirizzo() { this.pagina(`<h2>${tr("indirizzo")}</h2><p>${tr("indirizzo_aiuto")}</p><input class="f campo" id="indirizzo" type="text" inputmode="url" autocomplete="off" placeholder="192.168.1.10" value="${esc(Pc.indirizzo.replace(/^http:\/\//, ""))}"><div class="azioni">${pulsante(tr("collega"), 'data-fatto="conIndirizzo"', "pieno")}${pulsante(tr("annulla"), 'data-fatto="ricomincia"')}</div>`); },
  async conIndirizzo() {
    const indirizzo = Pc.normalizza($("#indirizzo").value);
    if (indirizzo && await Pc.risponde(indirizzo, 6000)) return this.chiediCodice(indirizzo);
    return this.avviso(tr("non_trovato"));
  },
  async chiediCodice(indirizzo) {
    let d;
    try { d = await Pc.codice(indirizzo); } catch (e) { return this.pagina(`<h2>${tr(e.tipo === "troppe" ? "troppe" : "pc_spento")}</h2><div class="azioni">${pulsante(tr("riprova"), 'data-fatto="ricomincia"', "pieno")}</div>`); }
    const giro = this.pagina(`<h2>${tr("codice")}</h2><p class="codice" aria-label="${d.codice.split("").join(" ")}">${esc(d.codice)}</p><p>${tr("codice_aiuto")}</p><div class="azioni">${pulsante(tr("annulla"), 'data-fatto="ricomincia"')}</div>`);
    while (giro === this.giro) {
      await new Promise((r) => setTimeout(r, 2000));
      if (giro !== this.giro) return undefined;
      const e = await Pc.esito(indirizzo, d.segreto);
      if (giro !== this.giro) return undefined;
      if (e.stato === "ok") { Pc.salva(indirizzo, e.sessione); return this.entra(); }
      if (e.stato !== "attesa") return this.pagina(`<h2>${tr(e.stato === "rifiutata" ? "rifiutata" : "scaduta")}</h2><div class="azioni">${pulsante(tr("riprova"), 'data-fatto="ricomincia"', "pieno")}</div>`);
    }
    return undefined;
  },
  async entra() {
    this.pila = ["home"]; this.home = null;
    $("#foglio").innerHTML = '<div class="messaggio"><div class="ruota"></div></div>';
    try { await Pc.apri(); } catch (e) { if (e.tipo === "scollegata") return this.collega(tr("scollegata")); }
    return this.disegna();
  },
  async avvia() {
    try { ["MediaPlayPause", "MediaPlay", "MediaPause", "MediaStop", "MediaRewind", "MediaFastForward"].forEach((k) => tizen.tvinputdevice.registerKey(k)); } catch (e) { /* fuori dalla TV */ }
    return Pc.indirizzo && Pc.sessione ? this.entra() : this.collega();
  },
};

const TASTI = { 37: "sinistra", 38: "su", 39: "destra", 40: "giu", 13: "ok", 10009: "indietro", 27: "indietro", 415: "play", 19: "pausa", 10252: "playpausa", 413: "stop", 412: "indietroveloce", 417: "avanti" };
/** Un tasto arrivato dal telefono vale come quello del telecomando. */
function premiTasto(nome) {
  const codice = Number(Object.keys(TASTI).find((k) => TASTI[k] === nome));
  if (!codice) return;
  for (const tipo of ["keydown", "keyup"]) { const ev = new KeyboardEvent(tipo, { bubbles: true, cancelable: true }); Object.defineProperty(ev, "keyCode", { value: codice }); (document.activeElement || document.body).dispatchEvent(ev); }
}
let ripetizioni = 0, premuto = null, lungo = false;
document.addEventListener("keyup", (ev) => {
  if (TASTI[ev.keyCode] !== "ok") return;
  lungo = false;
  if (!premuto) return;
  const { ora, fra } = premuto;
  premuto = null;
  clearTimeout(fra);
  if (ora.isConnected) App.premi(ora);
});
document.addEventListener("keydown", (ev) => {
  const nome = TASTI[ev.keyCode], a = Fuoco.attivo(), campo = a && a.tagName === "INPUT";
  ripetizioni = ev.repeat ? ripetizioni + 1 : 0;
  Fuoco.rapido = ev.repeat;
  // La tastiera della TV: OK e «Fine» confermano, «Annulla» la chiude soltanto.
  if (campo && (ev.keyCode === 65376 || ev.keyCode === 65385)) { smetti(a); if (ev.keyCode === 65376) invia(a); return; }
  const scrive = campo && !a.readOnly;
  if (!nome || (scrive && (nome === "sinistra" || nome === "destra") && a.value)) return;
  if (campo && ev.keyCode === 13) { if (scrive) { smetti(a); invia(a); } else scrivi(a); return; }
  if (scrive && nome === "indietro") { ev.preventDefault(); smetti(a); return; }   // il primo «indietro» chiude la tastiera, il secondo la pagina
  if (scrive) smetti(a);
  ev.preventDefault();
  if (Player.aperto && Player.tasto(nome, ripetizioni)) return;
  if (nome === "ok") {   // i comandi del player sono appena stati ridisegnati
    const ora = Fuoco.attivo();
    if (!ora || ev.repeat || premuto) return;
    if (!ora.dataset.altro) { App.premi(ora); return; }
    // Un episodio: un tocco lo guarda, tenendo premuto ci sono le altre scelte.
    premuto = { ora, fra: setTimeout(() => { premuto = null; App.altro(ora); lungo = true; }, 600) };
    return;
  }
  if (nome === "indietro") {
    if (App.via()) return;
    if (App.pila.length > 1) { App.pila.pop(); App.disegna(); return; }
    if (App.pila[0] !== "home" && App.pila[0] !== "collega") { App.pila = ["home"]; App.disegna(); return; }
    App.finestra(`<h2>${tr("esci")}</h2><div class="azioni" data-riga>${pulsante(tr("resta"), 'data-fatto="via"', "pieno")}${pulsante(tr("si_esci"), 'data-fatto="esci"')}</div>`);
    return;
  }
  if (["su", "giu", "sinistra", "destra"].includes(nome)) Fuoco.sposta(nome);
});
/** Apre la tastiera della TV: solo un campo scrivibile che riceve il fuoco adesso la fa comparire. */
function scrivi(campo) { campo.blur(); campo.readOnly = false; campo.focus({ preventScroll: true }); }
/** La chiude e lascia il riquadro sul campo, senza riaprirla. */
function smetti(campo) { campo.blur(); Fuoco.metti(campo); }
function invia(campo) { if (campo.id === "testo") { App.pila[App.pila.length - 1] = "cerca/" + campo.value.replace(/#/g, " "); App.disegna(true); } else App.conIndirizzo(); }
document.addEventListener("input", (ev) => { if (ev.target.id === "testo") { clearTimeout(App.fraCerca); App.fraCerca = setTimeout(async () => { const c = $("#testo"); if (!c) return; const r = await Schermate.cerca(c.value).catch(() => null), x = document.createElement("div"); if (!r || !$("#testo")) return; x.innerHTML = r.html; App.pila[App.pila.length - 1] = "cerca/" + c.value.replace(/#/g, " "); while (c.nextSibling) c.nextSibling.remove(); Array.from(x.children).slice(2).forEach((e) => $("#foglio").appendChild(e)); App.fraCerca = setTimeout(() => Schermate.cercaOnline(), 500); }, 400); } });
document.addEventListener("click", (ev) => { const e = ev.target.closest(".f"); if (e && e.tagName === "INPUT") { if (e.readOnly) scrivi(e); } else if (e) App.premi(e); });   // il telecomando Samsung può anche puntare
// App messa da parte (tasto Home della TV): il video si ferma e il punto è già salvo.
document.addEventListener("visibilitychange", () => {
  if (document.hidden) { Ascolto.saluta(); if (Player.aperto) { Player.salva(false); Player.av("suspend"); } } else if (Player.aperto) { Player.av("restore"); Player.inPausa = false; Player.mostra(); Ascolto.avvia(); } else if (Pc.sessione && App.pila[0] !== "collega") App.riletti();
});
window.addEventListener("load", () => App.avvia());
