"use strict";
// Decisioni del player, le stesse dell'app Android. Senza TV: si provano da sole.
const Regole = {
  CONTO: 10,
  /** Cosa legge la TV senza conversione: Samsung 2025, niente DTS né TrueHD. */
  DISPOSITIVO: "h264,hevc,av1,vp9,vp8,mpeg4,aac,ac3,eac3,mp3,opus,vorbis,pcm_s16le,pcm_s24le,hdr",
  daSaltare: (segmenti, pos) => segmenti.find((s) => (s.tipo === "sigla" || s.tipo === "riassunto") && pos >= s.inizio && pos < s.fine - 1) || null,
  mostraProssimo(segmenti, pos, durata) {
    if (!(durata > 0) || pos >= durata) return durata > 0;
    const coda = segmenti.find((s) => s.tipo === "coda");
    return coda ? pos >= coda.inizio : durata - pos <= 30;
  },
  contoAllaRovescia: (segmenti, pos, finito) => finito || segmenti.some((s) => s.tipo === "coda" && pos >= s.inizio && pos < s.fine),
  scarto: (diretto, da, flusso, titolo) => !diretto && da > 0 && titolo > 0 && flusso > 0 && Math.abs(flusso - (titolo - da)) < Math.abs(flusso - titolo) ? da : 0,
  finito: (pos, durata) => durata > 0 && pos >= durata * 0.9,
  /** Tenendo premuto si va più veloci: 10, 30, 60 secondi. */
  passo: (ripetizioni) => ripetizioni > 12 ? 60 : ripetizioni > 4 ? 30 : 10,
  nomeTraccia(info, numero) {
    let x = {};
    try { x = JSON.parse(info.extra_info || "{}"); } catch (e) { /* alcune TV non la scrivono */ }
    const nome = this.lingua(String(x.language || x.track_lang || "").trim());
    const canali = { 1: "Mono", 2: "Stereo", 6: "5.1", 8: "7.1" }[Number(x.channels)];
    return [nome || tr("traccia", numero), canali].filter(Boolean).join(" · ");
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
      return { id: t.index, nome, dettaglio: lingua && titolo && !forzati ? titolo : "", immagine: x.immagine };
    }).filter((x) => !x.immagine).map((x, i, tutti) => ({ id: x.id, nome: x.dettaglio && tutti.filter((y) => y.nome === x.nome).length > 1 ? x.nome + " · " + x.dettaglio : x.nome }));
  },
  errore: (m) => /contemporanee/.test(m) ? "err_limite" : /raggiungibile|configurato|Jellyfin/.test(m) ? "err_jellyfin" : "err_video",
};
