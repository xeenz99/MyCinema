"use strict";
// Telecomando: il riquadro acceso si sposta verso l'elemento più vicino nella direzione premuta.
const Fuoco = {
  rapido: false,  // tasto tenuto premuto: niente scorrimento morbido, la selezione non deve restare indietro
  ambito: null,   // dentro una finestra o nel player il fuoco non esce
  attivo() { const a = document.activeElement; return a && a.classList.contains("f") && this.visibile(a) ? a : null; },
  visibile(e) { return e.isConnected && !e.hidden && e.getClientRects().length > 0; },
  tutti() { return Array.from((this.ambito || document).querySelectorAll(".f")).filter((e) => this.visibile(e)); },
  metti(e) {
    if (!e) return false;
    // La TV apre la sua tastiera appena un campo scrivibile riceve il fuoco: passarci sopra non deve aprirla, ci pensa OK.
    if (e.tagName === "INPUT") e.readOnly = true;
    e.focus({ preventScroll: true });
    const menu = e.closest("#menu");
    if (menu) menu.style.setProperty("--qui", e.offsetTop + "px");   // l'evidenziazione scorre da una voce all'altra
    if (e.closest(".p-pannello")) e.scrollIntoView({ block: "nearest" });   // tante tracce: l'elenco scorre
    // Con le righe che scorrono, l'elemento scelto resta lontano dai bordi dello schermo.
    if (!e.closest("#player, #menu, .finestra")) {
      const fila = e.closest(".scorri, .stagioni");
      if (fila) fila.scrollTo({ left: e.offsetLeft - (fila.clientWidth - e.offsetWidth) / 2, behavior: this.rapido ? "auto" : "smooth" });
      this.scorri(e);
    }
    return true;
  },
  /** La pagina si sposta tutta insieme, già disegnata: scorrendo davvero la TV la ridisegnerebbe a ogni passo. */
  scorri(e) {
    const foglio = document.querySelector("#foglio");
    if (!e) { foglio.style.transition = "none"; foglio.style.transform = "none"; void foglio.offsetWidth; return; }
    const r = e.getBoundingClientRect(), su = r.top - foglio.getBoundingClientRect().top;
    const y = Math.round(Math.max(0, Math.min(foglio.offsetHeight - 1080, su + r.height / 2 - 540)));
    foglio.style.transition = this.rapido ? "transform .12s linear" : "transform .24s cubic-bezier(.25, .7, .3, 1)";
    foglio.style.transform = `translate3d(0, ${-y}px, 0)`;
  },
  primo(selettore) {
    const tutti = this.tutti();
    return this.metti(tutti.find((e) => selettore && e.matches(selettore)) || tutti.find((e) => !e.closest("#menu")) || tutti[0]);
  },
  sposta(verso) {
    const da = this.attivo();
    if (!da) return this.primo();
    const a = da.getBoundingClientRect(), riga = da.closest("[data-riga]");
    let scelto = null, minimo = Infinity;
    for (const e of this.tutti()) {
      if (e === da) continue;
      // Il menu si apre solo andando a sinistra e si lascia solo andando a destra.
      if ((verso === "su" || verso === "giu") && Boolean(e.closest("#menu")) !== Boolean(da.closest("#menu"))) continue;
      const b = e.getBoundingClientRect();
      const orizzontale = verso === "sinistra" || verso === "destra";
      const avanti = { destra: b.left - a.right, sinistra: a.left - b.right, giu: b.top - a.bottom, su: a.top - b.bottom }[verso];
      const centro = { destra: b.left + b.width / 2 - a.left - a.width / 2, sinistra: a.left + a.width / 2 - b.left - b.width / 2, giu: b.top + b.height / 2 - a.top - a.height / 2, su: a.top + a.height / 2 - b.top - b.height / 2 }[verso];
      if (centro <= 1 || avanti < -Math.min(orizzontale ? a.width : a.height, orizzontale ? b.width : b.height) / 2) continue;
      // Fuori asse costa di più, così a destra si resta sulla stessa riga; una riga finita non salta a quella sotto.
      const fuori = orizzontale ? Math.max(0, a.top - b.bottom, b.top - a.bottom) : Math.max(0, a.left - b.right, b.left - a.right);
      if (orizzontale && fuori > 0 && riga && !e.closest("#menu")) continue;
      const peso = Math.max(0, avanti) + fuori * 4 + (orizzontale ? Math.abs(b.top - a.top) : Math.abs(b.left - a.left)) / 10;
      if (peso < minimo) { minimo = peso; scelto = e; }
    }
    // Da qualsiasi altezza, in fondo a sinistra c'è il menu, sulla voce della pagina aperta.
    if (!this.ambito && verso === "sinistra" && !da.closest("#menu") && (!scelto || scelto.closest("#menu"))) scelto = document.querySelector("#menu .si") || document.querySelector("#menu .f");
    return this.metti(scelto);
  },
};
