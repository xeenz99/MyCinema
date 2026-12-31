/* La ricerca nella libreria. */
"use strict";
/** Lettere e cifre soltanto: «Spider-Man» → «spider man». Le stesse regole di PC, Android e iPhone. */
function paroleDi(x) { return String(x || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[\s!-\/:-@\[-`{-~«»“”‘’–—·…]+/g, " ").trim(); }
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
const Ricerca = {
  indici: new WeakMap(),
  parole: paroleDi,
  indice(t) {
    let x = this.indici.get(t);
    if (!x) { const titolo = paroleDi(t.titolo); x = { titolo, stretto: titolo.replace(/ /g, ""), attori: (t.attori || []).map(paroleDi), generi: (t.generi || []).map(paroleDi) }; this.indici.set(t, x); }
    return x;
  },
  /** Titolo, anno, attori, generi; «film», «serie» e «anime» scelgono il tipo. Gli errori di battitura contano solo se non c'è niente di preciso. */
  trova(tutti, testo) {
    const tipi = { film: "film", films: "film", serie: "serie", anime: "anime", cartoni: "anime" };
    let tipo = null;
    const scritte = paroleDi(testo).split(" ").filter(Boolean), parole = scritte.filter((p) => { if (!Object.prototype.hasOwnProperty.call(tipi, p)) return true; tipo = tipi[p]; return false; }), unita = parole.join("");
    if (!scritte.length) return [];
    const giro = (tolleranti) => tutti.filter((t) => !tipo || t.tipo === tipo).map((t) => {
      const x = this.indice(t);
      let punti = 0;
      const una = (p) => {
        let n = 0;
        if (x.titolo.includes(p)) n = x.titolo.startsWith(p) ? 5 : 3;
        else if (p.length > 3 && x.stretto.includes(p)) n = x.stretto.startsWith(p) ? 5 : 3;
        else if (String(t.anno) === p || x.attori.some((a) => a.includes(p))) n = 2;
        else if (x.generi.some((g) => g.includes(p))) n = 1;
        else if (tolleranti && (x.titolo.split(" ").some((w) => quasi(p, w)) || quasi(p, x.stretto))) n = 2;
        else if (tolleranti && x.attori.some((a) => a.split(" ").some((w) => quasi(p, w)))) n = 1;
        punti += n;
        return n > 0;
      };
      return parole.every(una) || unita.length > 3 && parole.length > 1 && x.stretto.includes(unita) ? { t, punti } : null;
    }).filter(Boolean).sort((a, b) => b.punti - a.punti || String(a.t.titolo).localeCompare(b.t.titolo)).map((x) => x.t);
    const esatti = giro(false);
    return esatti.length || !parole.length ? esatti : giro(true);
  },
};
