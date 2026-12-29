"use strict";
// Decisioni del player, le stesse dell'app Android. Senza TV: si provano da sole.
const Regole = {
  /** Cosa legge la TV senza conversione: Samsung 2025, niente DTS né TrueHD. */
  DISPOSITIVO: "h264,hevc,av1,vp9,vp8,mpeg4,aac,ac3,eac3,mp3,opus,vorbis,pcm_s16le,pcm_s24le,hdr",
  /** [ultimo]: niente da vedere dopo (un film, l'ultimo episodio), quindi si offre di saltare anche i titoli di coda. */
  daSaltare: (segmenti, pos, ultimo = false) => segmenti.find((s) => (s.tipo === "sigla" || s.tipo === "riassunto" || (ultimo && s.tipo === "coda")) && pos >= s.inizio && pos < s.fine - 1) || null,
  /** Dopo i titoli non c'è più niente: saltarli vuol dire aver finito. */
  allaFine: (s, durata) => s.tipo === "coda" && durata > 0 && durata - s.fine < 15,
  mostraProssimo(segmenti, pos, durata) {
    if (!(durata > 0) || pos >= durata) return durata > 0;
    const coda = segmenti.find((s) => s.tipo === "coda");
    return coda ? pos >= coda.inizio : durata - pos <= 30;
  },
  contoAllaRovescia: (segmenti, pos, finito) => finito || segmenti.some((s) => s.tipo === "coda" && pos >= s.inizio && pos < s.fine),
  scarto: (diretto, da, flusso, titolo) => !diretto && da > 0 && titolo > 0 && flusso > 0 && Math.abs(flusso - (titolo - da)) < Math.abs(flusso - titolo) ? da : 0,
  interrotto: (pos, durata) => durata > 0 && pos < durata * 0.9,
  /** Come sul PC: dai titoli di coda se si conoscono, altrimenti il 90% ma non prima degli ultimi 10 minuti. */
  finito: (pos, durata, segmenti) => { const coda = (segmenti || []).filter((s) => s.tipo === "coda" && s.inizio > durata / 2).map((s) => s.inizio); return durata > 0 && pos >= Math.max(durata * 0.9, coda.length ? Math.min(...coda) : durata - 600); },
  /** Tenendo premuto si va più veloci: tre, poi sei volte tanto. */
  passo: (ripetizioni, salto = 10) => salto * (ripetizioni > 12 ? 6 : ripetizioni > 4 ? 3 : 1),
  nomeTraccia(info, numero) {
    let x = {};
    try { x = JSON.parse(info.extra_info || "{}"); } catch (e) { /* alcune TV non la scrivono */ }
    const nome = this.lingua(String(x.language || x.track_lang || "").trim());
    const canali = { 1: "Mono", 2: "Stereo", 6: "5.1", 8: "7.1" }[Number(x.channels)];
    return [nome || tr("traccia", numero), canali].filter(Boolean).join(" · ");
  },
  /** Dopo una pausa lunga si ricomincia qualche secondo prima: la stessa regola di core/riprese.py. */
  indietro(fermo) { return fermo < 300 ? 0 : fermo < 3600 ? 5 : fermo < 86400 ? 10 : 20; },
  /** Quale foglio, e dove, per un punto del video. */
  anteprima(d, pos) {
    const quante = d.colonne * d.righe, n = Math.max(0, Math.min(Math.floor(pos / d.passo), d.fogli * quante - 1)), i = n % quante;
    return { foglio: Math.floor(n / quante), x: (i % d.colonne) * d.largo, y: Math.floor(i / d.colonne) * d.alto };
  },
  lingua(codice) {
    if (!codice || /^(und|notset|unknown)$/i.test(codice)) return "";
    let nome;
    try { nome = new Intl.DisplayNames([LINGUA], { type: "language" }).of(codice); } catch (e) { nome = codice; }
    return nome.charAt(0).toUpperCase() + nome.slice(1);
  },
  /** I sottotitoli che la TV elenca senza dirne la lingua, con i nomi letti dal PC nello stesso file. Quelli fatti di immagini la TV
      non li passa all'app: non si offrono. Se i conti non tornano restano i nomi della TV, mai uno sbagliato. */
  sottotitoli(dellaTv, delFile) {
    const nomeTv = dellaTv.map((t, i) => ({ id: t.index, nome: this.nomeTraccia(t, i + 1) }));
    if (!delFile || !delFile.length) return nomeTv;
    const testo = delFile.filter((x) => !x.immagine);
    const pari = dellaTv.length === delFile.length ? delFile : dellaTv.length === testo.length ? testo : null;
    if (!pari) return nomeTv;
    return dellaTv.map((t, i) => {
      const x = pari[i], lingua = this.lingua(x.lingua), titolo = x.titolo.trim();
      const forzati = x.forzati || /forced|forzat/i.test(titolo), nome = [lingua || titolo || tr("traccia", i + 1), forzati ? tr("forzati") : ""].filter(Boolean).join(" · ");
      return { id: t.index, nome, lingua: x.lingua || "", forzati: Boolean(forzati), dettaglio: lingua && titolo && !forzati ? titolo : "", immagine: x.immagine, predefinito: Boolean(x.predefinito) };
    }).filter((x) => !x.immagine).map((x, i, tutti) => ({ id: x.id, predefinito: x.predefinito, lingua: x.lingua, forzati: x.forzati, nome: x.dettaglio && tutti.filter((y) => y.nome === x.nome).length > 1 ? x.nome + " · " + x.dettaglio : x.nome }));
  },
  /** Prima il nome esatto, poi la stessa lingua e tipo (forzati o completi); mai un indice del film prima. */
  scegliSottotitoli(elenco, scelta, hdr) {
    if (scelta === undefined) return elenco.findIndex(x => x.predefinito && !(hdr && x.disegna !== undefined));
    if (!scelta) return -1;
    if (typeof scelta === "string") return elenco.findIndex(x => x.nome === scelta);
    const compatibile = x => (scelta.forzati === undefined || x.forzati === scelta.forzati) && (scelta.disegna || x.disegna === undefined);
    const esatta = elenco.findIndex(x => compatibile(x) && x.nome === scelta.nome && (!scelta.lingua || x.lingua === scelta.lingua));
    return esatta >= 0 ? esatta : elenco.findIndex(x => scelta.lingua && x.lingua === scelta.lingua && compatibile(x));
  },
  /** Quanto manca a un'uscita, a parole; per gli altri giorni basta quello della settimana. */
  quando: (n) => n === 0 ? tr("oggi") : n === 1 ? tr("domani") : n === -1 ? tr("ieri") : "",
  ora: (d) => String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0"),
  /** Quanto resta a schermo un sottotitolo (ms): un po' di più, e i testi lunghi il tempo di leggerli. La battuta dopo lo sostituisce comunque. */
  durataSottotitolo: (durata, testo, extra) => extra > 0 ? Math.round(Math.min(Math.max(durata + extra * 1000, testo.length / 15 * 1000), durata + 4000)) : durata,
  FORMATI: ["originale", "meta", "allunga", "riempi"],
  /** Cosa deve togliere il PC prima di mandare il video: niente, le bande nere che ha dentro, o anche i bordi. */
  taglio(formato, bande, larghezza, altezza, cambia) {
    if (formato === "originale" || !(larghezza > 0 && altezza > 0)) return "";
    if (cambia) return formato === "riempi" ? "riempi" : "bande";   // le proporzioni cambiano strada facendo: il PC le segue tratto per tratto
    const [lato, sopra] = bande || [0, 0];
    if (formato === "riempi") return this.haBande(larghezza - 2 * lato, altezza - 2 * sopra) ? "riempi" : lato || sopra ? "bande" : "";
    return lato || sopra ? "bande" : "";
  },
  /** Le misure dell'immagine in quel momento, da [[da, larghezza, altezza]] in ordine. */
  misureA: (tratti, pos) => tratti.reduce((m, t) => t[0] <= pos + .02 ? t : m, tratti[0]).slice(1),
  /** Dove la TV disegna il video (schermo da 1920×1080). Può solo adattare o allungare: tagliare i bordi non è permesso alle app. */
  riquadro(formato, larghezza, altezza) {
    if (!(larghezza > 0 && altezza > 0) || !this.FORMATI.includes(formato)) formato = "originale";
    if (formato === "originale" || formato === "riempi") return { modo: "PLAYER_DISPLAY_MODE_LETTER_BOX", rect: [0, 0, 1920, 1080] };
    const s = Math.min(1920 / larghezza, 1080 / altezza), quanto = formato === "meta" ? .35 : 1;
    const [l, a] = [[larghezza * s, 1920], [altezza * s, 1080]].map(([m, tutto]) => 2 * Math.round((m + (tutto - m) * quanto) / 2));
    return { modo: "PLAYER_DISPLAY_MODE_FULL_SCREEN", rect: [(1920 - l) / 2, (1080 - a) / 2, l, a] };
  },
  /** Resta davvero dello spazio da riempire? Meno dell'1,5% non si vede. */
  haBande: (larghezza, altezza) => !(larghezza > 0 && altezza > 0) || Math.abs(larghezza / altezza / (16 / 9) - 1) > .015,
  errore: (m) => /contemporanee/.test(m) ? "err_limite" : /FFmpeg|in tempo/.test(m) ? "err_pc" : "err_video",
};
