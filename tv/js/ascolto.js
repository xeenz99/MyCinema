"use strict";
// Gli ordini dagli altri dispositivi: «guarda questo qui», «pausa», «sei sveglio?». Una richiesta resta aperta sul PC e risponde
// quando c'è un ordine. Se il PC non risponde ci si ferma: insistere lo sveglierebbe di continuo. Si riparte alla prima richiesta riuscita.
const Ascolto = {
  vivo: false, sveglio: false,
  id() { let i = Memoria.leggi("dispositivo"); if (!i) { i = "tv-" + Array.from(crypto.getRandomValues(new Uint8Array(12)), (n) => n.toString(16).padStart(2, "0")).join(""); Memoria.scrivi("dispositivo", i); } return i; },
  stato(attesa) {
    const p = Player.aperto && Player.pronto && Player.cosa, sveglio = this.sveglio;
    this.sveglio = false;
    return { dispositivo: this.id(), nome: Pc.nomeTv(), app: "MyCinema per TV", versione: App.versione(), attesa, sveglio, video: p ? Object.assign(corpo(Player.cosa), { pos: Player.cerca === null ? Player.pos : Player.cerca, durata: Player.durata(), pausa: Player.inPausa }) : null };
  },
  async manda(attesa) {
    const r = await Pc.chiedi("/api/comandi", this.stato(attesa), attesa * 1000 + 10000);
    if (!r.ok || !Array.isArray(r.ordini)) throw new Errore("vecchio");   // un MyCinema di prima, che non conosce gli ordini
    r.ordini.forEach((o) => this.esegui(o));
  },
  async avvia() {
    if (this.vivo || this.assente || !Pc.sessione || document.hidden) return;
    this.vivo = true;
    try { while (this.vivo && Pc.sessione && !document.hidden) await this.manda(20); } catch (e) { if (e.tipo === "vecchio") this.assente = true; }
    this.vivo = false;
  },
  /** Pausa, ripresa, un altro video: il PC lo sa subito, non alla prossima richiesta. */
  novita() { if (this.vivo) this.manda(0).catch(() => {}); },
  saluta() { if (this.vivo) { this.vivo = false; Pc.chiedi("/api/comandi", { dispositivo: this.id(), chiuso: true }).catch(() => {}); } },
  esegui(o) {
    if (o.ordine === "guarda") {
      const cosa = o.film ? { film: o.film } : { serie: o.serie, st: o.st, ep: o.ep };
      App.via();
      if (Player.aperto) Player.termina();
      Player.apri(cosa, o.nome || "", o.posizione === undefined ? {} : { da: o.posizione });
    } else if (o.ordine === "tasto") premiTasto(o.tasto);   // dal telefono che fa da telecomando
    else if (o.ordine === "testo") { App.via(); if (Player.aperto) return; App.pila = ["cerca/" + String(o.testo || "").replace(/#/g, " ")]; App.disegna(); }
    else if (o.ordine === "ferma") { App.via(); Player.chiudi(); } else if (o.ordine === "pausa" || o.ordine === "riprendi") Player.pausa(o.ordine === "pausa");
    else if (o.ordine === "vai" && Player.aperto && Player.pronto) {
      // «+10» si somma al punto vero di questo player, come dal telecomando della TV: quello del PC è una stima.
      if (Number.isFinite(o.di)) Player.passo(o.di); else Player.vai(Number(o.pos) || 0);
      setTimeout(() => this.novita(), 700);
    }
    else if (o.ordine === "sonno" && Player.aperto && Player.pronto) {
      Player.dorme = Boolean(o.segno);   // il PC ha rimesso il punto di quando era sveglio: questo non deve coprirlo
      if (o.tipo !== "chiedi") Player.pausa(true);
      const testo = o.tipo === "film" ? tr("sonno_film", o.quarto + "/4") : tr(o.tipo === "chiedi" ? "sonno_chiedi" : "sonno_pausa");
      Player.domanda({ titolo: tr(o.tipo === "pausa" ? "sonno_dormivi" : "sonno_sveglio"), testo, tasto: tr(o.tipo === "chiedi" ? "sonno_si" : o.segno ? "sonno_resta" : "play"), segno: o.segno || null });
    }
  },
};
