"use strict";
// Player della TV: il lettore Samsung (AVPlay) legge il file originale dal PC; sopra, comandi e sottotitoli.
const COMANDI_VIA = 3000;   // i comandi spariscono dopo 3 secondi senza tasti
const Player = {
  aperto: false, cosa: null, nome: "", video: null, pronto: false, pos: 0, scarto: 0, inPausa: false, tracce: null,

  async apri(cosa, nome, opzioni) {
    opzioni = opzioni || {};
    const giro = this.giro = (this.giro || 0) + 1;
    this.annullaSalti();
    this.audioNumero = opzioni.audioNumero;
    if (chi(cosa) !== (this.bandeDi || {}).chiave) this.bandeDi = undefined;
    if (!this.aperto || chi(cosa) !== chi(this.cosa)) { this.linguaAudio = ""; this.ridotta = 0; this.origine = undefined; }   // la lingua scelta a mano vale per questo video soltanto
    if (!this.aperto) this.ritorno = Fuoco.attivo();
    Object.assign(this, { aperto: true, cosa, nome, video: null, pronto: false, finito: false, errore: "", pos: 0, scarto: 0, inPausa: false, tracce: null, conto: 0, annullato: false, saltate: [], sub: -1, vtt: null, testoSub: "", pannello: false, chiede: null, dorme: false, offriProssimo: false, salta: null, cerca: null, sequenza: 0, puntoDetto: undefined, disegnato: "" });
    document.body.classList.add("in-video");
    $("#player").hidden = false;
    Fuoco.ambito = $("#player");
    this.disegna();
    try {
      await Pc.apri();
      const da = opzioni.da === undefined ? "" : "&posizione=" + opzioni.da.toFixed(1);
      const disegna = opzioni.disegna === undefined ? null : opzioni.disegna;   // sottotitoli fatti di immagini: li disegna il PC sul video
      const taglio = opzioni.converti || opzioni.intero || disegna !== null ? "" : await this.serveTaglio();
      if (giro !== this.giro) return;
      this.taglio = taglio;
      const voci = opzioni.senzaVoci ? "0" : Memoria.leggi("voci") || "auto";   // auto: decide il PC, che sa con cosa si sente la TV
      this.voci = voci === "1";
      const v = await Pc.chiedi("/api/riproduci?" + chi(cosa) + "&dispositivo=" + Regole.DISPOSITIVO + "&larghezza=3840" + da + (opzioni.audio === undefined ? "" : "&audio=" + opzioni.audio) + (opzioni.converti ? "&converti=1" : "") + (taglio ? "&taglio=" + taglio : "") + (disegna === null ? "" : "&sottotitolo=" + disegna) + "&voci=" + voci + "&qualita=" + (Memoria.leggi("qualita") || "auto") + (this.ridotta ? "&rete=" + this.ridotta : "") + (opzioni.audio === undefined && this.linguaAudio ? "&lingua=" + this.linguaAudio : ""), null, 45000);
      if (giro !== this.giro) { if (v.sessione) this.chiudiSessione(v, null); return; }
      this.video = v;
      // Reopening the same video (format, quality, fault) keeps the scope it was started in.
      if (!this.origine) this.origine = Object.prototype.hasOwnProperty.call(v, "recupero_ambito") ? { ambito: /^[a-f0-9]{64}$/.test(v.recupero_ambito) ? v.recupero_ambito : null } : {};
      this.voci = Boolean(v.voci) || voci === "1";
      v.diretto = !v.sessione;
      this.subVoluto = opzioni.sub;
      this.convertito = Boolean(opzioni.converti) || disegna !== null;
      this.pos = opzioni.da === undefined ? v.posizione_secondi || 0 : opzioni.da;
      if (!(v.segmenti || []).length) Pc.chiedi("/api/segmenti", corpo(cosa)).then((s) => { if (giro === this.giro && s.segmenti) v.segmenti = s.segmenti; }, () => {});
      this.avvia(giro);
    } catch (e) {
      if (giro !== this.giro) return;
      if (!opzioni.senzaVoci && Memoria.leggi("voci") !== "0" && e.tipo === "risposta") return this.apri(cosa, nome, Object.assign({}, opzioni, { senzaVoci: true }));
      if (this.taglio && e.tipo === "risposta") return this.senzaTaglio(opzioni);
      this.fallito(e.tipo === "assente" ? "pc_spento" : Regole.errore(e.message || ""));
    }
  },

  av(nome, ...argomenti) { try { return webapis.avplay[nome](...argomenti); } catch (e) { return undefined; } },

  avvia(giro) {
    const v = this.video, qui = (f) => (...a) => { if (giro === this.giro && this.aperto) f(...a); };
    this.ferma();
    try {
      webapis.avplay.open(Pc.media(v.flusso));
      // Un film pesante parte con più scorta: quanta lo dice il PC. Dopo un vuoto basta poco per ripartire.
      if (v.scorta) {
        this.av2(() => webapis.avplay.setBufferingParam("PLAYER_BUFFER_FOR_PLAY", "PLAYER_BUFFER_SIZE_IN_SECOND", v.scorta));
        this.av2(() => webapis.avplay.setBufferingParam("PLAYER_BUFFER_FOR_RESUME", "PLAYER_BUFFER_SIZE_IN_SECOND", Math.min(10, v.scorta)));
      }
      this.audioVoluto = this.audioNumero; this.audioNumero = undefined;
      this.formato();
      webapis.avplay.setListener({
        onbufferingstart: qui(() => { this.attesa = true; this.scatto(); this.aggiorna(); }), onbufferingcomplete: qui(() => { this.attesa = false; this.aggiorna(); }),
        oncurrentplaytime: qui((ms) => this.tempoFlusso(ms)),
        onstreamcompleted: qui(() => this.fineFlusso()),
        onsubtitlechange: qui((durata, testo) => this.sottotitolo(testo, Number(durata))),
        onerror: qui(() => this.guasto()),
      });
      const partenza = () => {
        const durataFlusso = (this.av("getDuration") || 0) / 1000;
        this.scarto = Regole.scarto(v.diretto, this.pos, durataFlusso, v.durata_secondi || 0);
        if (!v.durata_secondi) v.durata_secondi = durataFlusso;
        const via = qui(() => { this.av("play"); this.pronto = true; this.mosso = Date.now(); this.attesa = false; this.inPausa = false; this.leggiTracce(); this.formato(); this.ritrova(); this.mostra(); this.salva(true); Ascolto.novita(); this.battito(giro); });
        const punto = Math.round((this.pos - this.scarto) * 1000);
        if (punto <= 1000) return via();
        try { webapis.avplay.seekTo(punto, via, via); } catch (e) { via(); }   // meglio dall'inizio che fermi sulla rotellina
      };
      webapis.avplay.prepareAsync(qui(partenza), qui(() => this.guasto()));
      this.veglia();
    } catch (e) { this.guasto(); }
  },
  /** La scorta è finita mentre si guardava (non dopo l'avvio o un salto): il PC se lo ricorda per la prossima volta. */
  scatto() {
    const ora = Date.now();
    if (!this.pronto || this.inPausa || this.cerca !== null || ora - (this.mosso || 0) < 8000 || ora - (this.scattato || 0) < 5000) return;
    this.scattato = ora;
    const giro = this.giro;
    Pc.chiedi("/api/scatto", Object.assign({ pos: this.pos, dispositivo: Pc.nomeTv(), banda: this.video.banda || 0 }, corpo(this.cosa))).then((r) => {
      // La rete non regge: stesso punto, video più leggero. Chi ha scelto a mano resta con la sua scelta.
      if (!r.riduci || giro !== this.giro || !this.aperto || (Memoria.leggi("qualita") || "auto") !== "auto") return;
      this.ridotta = r.riduci;
      App.avviso(tr("q_ridotta"));
      this.cambiaQualita();
    }).catch(() => {});
  },
  /** Il file intero, quando il PC o la TV non riescono con quello ritagliato. */
  senzaTaglio(opzioni) { App.avviso(tr("f_errore")); return this.apri(this.cosa, this.nome, Object.assign({}, opzioni, { intero: true })); },
  async serveTaglio() {
    const formato = Memoria.leggi("formato") || "originale";
    if (formato === "originale") return "";
    const b = await this.leggiBande();
    return Regole.taglio(formato, b.bande, b.larghezza, b.altezza, b.cambia === true);
  },
  /** Le bande nere dentro il file: le cerca il PC, la prima volta ci mette qualche secondo. */
  async leggiBande() {
    const chiave = chi(this.cosa), vuoto = { bande: [0, 0], larghezza: 0, altezza: 0 };
    if (this.bandeDi && this.bandeDi.chiave === chiave) return this.bandeDi;
    if (this.bandeAttesa && this.bandeAttesa.chiave === chiave) return this.bandeAttesa.promessa;
    // Opening the format menu and choosing a mode share one background analysis.
    // A previous title's late response must never replace the active title's geometry.
    const attesa = { chiave };
    this.bandeAttesa = attesa;
    attesa.promessa = (async () => {
      try {
        const b = await Pc.chiedi("/api/bande?" + chiave, null, 40000);
        const [lato, sopra] = Array.isArray(b.bande) ? b.bande : [];
        if (!(Number.isFinite(b.larghezza) && Number.isFinite(b.altezza) && b.larghezza > 0 && b.altezza > 0
            && Number.isFinite(lato) && Number.isFinite(sopra) && lato >= 0 && sopra >= 0
            && lato * 2 < b.larghezza && sopra * 2 < b.altezza)) return vuoto;
        const risultato = Object.assign({}, b, { chiave });
        if (this.bandeAttesa === attesa && this.aperto && chi(this.cosa) === chiave) this.bandeDi = risultato;
        return risultato;
      } catch (e) { return vuoto; }
      finally { if (this.bandeAttesa === attesa) this.bandeAttesa = undefined; }
    })();
    return attesa.promessa;
  },
  misure() {
    const nelTempo = (this.video && this.video.misure_nel_tempo) || [];
    if (nelTempo.length) return Regole.misureA(nelTempo, this.pos);
    if (this.video && this.video.misure) return this.video.misure;
    const v = (this.video && this.video.tracce && this.video.tracce.video) || {};
    if (v.larghezza && v.altezza) return [v.larghezza, v.altezza];
    try { const x = JSON.parse((this.av("getCurrentStreamInfo") || []).find((t) => t.type === "VIDEO").extra_info); return [Number(x.Width), Number(x.Height)]; } catch (e) { return [0, 0]; }
  },
  /** Applica il formato scelto; con [nuovo] lo ricorda per i prossimi video. */
  async formato(nuovo) {
    if (nuovo) {
      const giro = this.giro, scelta = this.sceltaFormato = (this.sceltaFormato || 0) + 1;
      Memoria.scrivi("formato", nuovo);
      this.attesa = true; this.aggiorna();
      const taglio = await this.serveTaglio();
      if (giro !== this.giro || scelta !== this.sceltaFormato || !this.aperto) return;
      this.attesa = false; this.aggiorna();
      // Explicitly choosing a crop may retry after a conversion fallback; burned-in
      // subtitles still require the uncut stream to preserve their layout.
      if (taglio !== this.taglio && this.disegnati().disegna === undefined) {
        // Il video cambia sorgente: stesso punto, stesso audio, stessi sottotitoli.
        return this.riapri(Boolean(taglio) || this.voci);
      }
    }
    this.collocaVideo();
  },
  /** Mette il video al suo posto sullo schermo, per le misure che ha adesso. */
  collocaVideo() {
    const misure = this.misure(), r = Regole.riquadro(Memoria.leggi("formato") || "originale", ...misure);
    this.misureDi = misure.join();
    this.av("setDisplayMethod", r.modo);
    this.av("setDisplayRect", ...r.rect);
  },
  av2(f) { try { f(); } catch (e) { /* funzione assente su questo modello */ } },

  /** Lo stesso film dallo stesso punto, con le stesse tracce, dopo una scelta che cambia il flusso. [dalPc]: lo prepara il PC, che conta le tracce del file. */
  riapri(dalPc) {
    const file = (this.video.tracce || {}).audio || this.video.audio || [], n = this.tracce.audio.findIndex((x) => x.attiva), sub = this.tracce.sub.filter((x) => x.disegna === undefined).findIndex((x) => x.id === this.sub);
    const apri = Object.assign({ da: this.pos, sub: sub < 0 ? undefined : sub }, this.disegnati());
    if (n >= 0 && file[n] && (dalPc || apri.disegna !== undefined)) apri.audio = file[n].indice; else if (n >= 0) apri.audioNumero = n;
    this.termina();
    return this.apri(this.cosa, this.nome, apri);
  },
  /** La nuova qualità, dallo stesso punto e nella stessa lingua: può essere il file com'è o uno preparato dal PC. */
  cambiaQualita(nuova) {
    if (nuova) { Memoria.scrivi("qualita", nuova); this.ridotta = 0; }
    const t = this.tracce || { audio: [], sub: [] }, file = (this.video.tracce || {}).audio || this.video.audio || [], a = file[t.audio.findIndex((x) => x.attiva)], sub = t.sub.filter((x) => x.disegna === undefined).findIndex((x) => x.id === this.sub);
    if (a && /^[a-z]{2,3}$/.test(a.lingua || "")) this.linguaAudio = a.lingua;
    const apri = Object.assign({ da: this.pos, sub: sub < 0 ? undefined : sub }, this.disegnati());
    this.termina();
    return this.apri(this.cosa, this.nome, apri);
  },
  cambiaVoci() {
    const si = !this.voci;
    Memoria.scrivi("voci", si ? "1" : "0");   // scelta a mano: vale più dell'impianto indicato sul PC
    return this.riapri(si || Boolean(this.taglio));
  },

  /** Il flusso si è chiuso lontano dalla fine (PC riavviato, rete caduta): non è finito, si riprende da lì. */
  interrotto() {
    const da = this.pos, dove = chi(this.cosa);
    if (this.rotto && this.rotto.dove === dove && Math.abs(this.rotto.da - da) < 30) { this.rotto = null; return this.fallito("pc_spento"); }
    this.rotto = { dove, da };
    this.termina();
    return this.apri(this.cosa, this.nome, { da });
  },
  /** Un file che la TV dichiarava di leggere e non legge: una volta sola si chiede la conversione. */
  guasto() {
    Registro.scrivi("video: errore del lettore a " + Math.round(this.pos || 0) + " s, " + ((this.video && this.video.modalita) || ""));
    if (this.voci) return this.apri(this.cosa, this.nome, { da: this.pos, senzaVoci: true });
    if (this.taglio) return this.senzaTaglio({ da: this.pos });
    if (this.video && this.video.diretto && !this.convertito) return this.apri(this.cosa, this.nome, { da: this.pos, converti: true });
    this.fallito("err_video");
  },
  /** Il video va avanti davvero: finito, fermo o con un errore il PC può andare a riposo e la TV accendere il salvaschermo. */
  inCorso() { return Boolean(this.aperto && this.pronto && !this.inPausa && !this.finito && !this.errore); },
  veglia() {
    const serve = this.inCorso() || Boolean(this.aperto && !this.pronto && !this.errore);
    if (serve === this.sveglia) return;
    this.sveglia = serve;
    this.av2(() => webapis.appcommon.setScreenSaver(webapis.appcommon.AppCommonScreenSaverState[serve ? "SCREEN_SAVER_OFF" : "SCREEN_SAVER_ON"]));
  },
  fallito(chiave) { clearInterval(this.orologio); this.annullaSalti(); this.salva(false); this.errore = chiave; this.ferma(); this.veglia(); this.disegna(); Fuoco.primo(); },

  durata() { return (this.video && this.video.durata_secondi) || 0; },
  haProssimo() { return this.video && this.video.prossimo; },
  tempoFlusso(ms) {
    if (this.cerca !== null || this.finito || this.errore || ms === null || ms === undefined) return;
    const secondi = Number(ms) / 1000;
    if (!Number.isFinite(secondi) || secondi < 0) return;
    // AVPlay can report a zero clock when it closes the stream. A deliberate seek
    // to zero sets pos in its success callback, so it remains supported.
    if (secondi <= 1 && this.durata() > 0 && !Regole.interrotto(this.pos, this.durata()) && this.pos > this.scarto + 5) return;
    this.tempo(this.scarto + secondi);
  },
  fineFlusso() {
    if (!this.aperto || this.finito || this.errore) return;
    this.annullaSalti();
    if (Regole.interrotto(this.pos, this.durata())) return this.interrotto();
    this.finito = true;
    this.tempo(this.durata());
    if (!this.haProssimo() || this.annullato) return this.chiudi();
    this.veglia(); this.salva(true);
  },
  tempo(s) {
    this.pos = s;
    if (this.finito && !this.pos) this.pos = this.durata();
    if (((this.video && this.video.misure_nel_tempo) || []).length && this.misure().join() !== this.misureDi) this.collocaVideo();
    const segmenti = (this.video && this.video.segmenti) || [], p = this.haProssimo();
    this.salta = Regole.daSaltare(segmenti, s, !p);
    if (this.salta && this.salta.tipo !== "coda" && this.scelte().salta_sigle && !this.saltate.includes(this.salta.inizio)) { const x = this.salta; this.saltate.push(x.inizio); this.salta = null; return this.vai(x.fine); }
    if (this.vtt) { const q = s - this.scartoSub(), r = this.vtt.find((x) => q >= x.da && q < x.a); this.testoSub = r ? r.testo : ""; }
    this.offriProssimo = Boolean(p) && !this.annullato && Regole.mostraProssimo(segmenti, s, this.durata());
    this.aggiorna();
  },
  /** Le immagini preparate dal PC per la barra; niente se per questo video non ci sono ancora. */
  async leggiAnteprime(giro) {
    if (!this.aperto || giro !== this.giro) return;
    const chiave = chi(this.cosa);
    if (!this.richiestaAnteprime || this.richiestaAnteprime.giro !== giro || this.richiestaAnteprime.chi !== chiave) {
      this.richiestaAnteprime = { giro, chi: chiave, attesa: false, riprovaDa: 0 };
      this.anteprime = null;
    }
    const a = this.richiestaAnteprime;
    if (this.anteprime || a.attesa || Date.now() < a.riprovaDa) return;
    a.attesa = true;
    try {
      const d = await Pc.chiedi("/api/anteprima?" + chiave);
      if (this.aperto && giro === this.giro && this.richiestaAnteprime === a && chi(this.cosa) === chiave && d && d.fogli)
        this.anteprime = Object.assign(d, { chi: chiave });
    } catch (e) { /* si salta senza immagini */ }
    finally { a.attesa = false; a.riprovaDa = Date.now() + 15000; }
  },
  immagine(pos) {
    const d = this.anteprime;
    if (!d || d.chi !== chi(this.cosa)) { this.leggiAnteprime(this.giro); return ""; }
    const x = Regole.anteprima(d, pos);
    const scala = Math.min(1, 240 / d.largo, 144 / d.alto);
    return `<i class="anteprima" style="width:${d.largo * scala}px;height:${d.alto * scala}px;background-size:${d.largo * d.colonne * scala}px auto;background-position:-${x.x * scala}px -${x.y * scala}px;background-image:url('${Pc.media("/api/anteprima?" + d.chi + "&n=" + x.foglio)}')"></i>`;
  },
  battito(giro) {
    this.leggiAnteprime(giro);
    clearInterval(this.orologio);
    let giri = 0;
    this.orologio = setInterval(() => {
      if (giro !== this.giro || !this.aperto) return clearInterval(this.orologio);
      giri++;
      this.veglia();
      if (giri % 10 === 0) this.salva(true);
      if (this.scelte().prossimo_dopo && !(this.video.prossimo && this.video.prossimo.saltati) && this.offriProssimo && !this.inPausa && Regole.contoAllaRovescia(this.video.segmenti || [], this.pos, this.finito)) {
        this.conto++;
        if (this.conto > this.scelte().prossimo_dopo) return this.prossimo();
      }
      this.aggiorna();
    }, 1000);
  },

  // ---------------------------------------------------------------- comandi
  pausa(forza) {
    if (!this.pronto) return;
    const ferma = forza === undefined ? !this.inPausa : forza;
    if (ferma && !this.inPausa) this.fermoDa = Date.now();
    const indietro = !ferma && this.inPausa && this.fermoDa && this.scelte().torna_indietro !== false ? Regole.indietro((Date.now() - this.fermoDa) / 1000) : 0;
    this.av(ferma ? "pause" : "play");
    this.inPausa = ferma;
    this.veglia();
    this.mostra();
    this.salva(true);
    Ascolto.novita();
    if (indietro && this.pos > indietro + this.scarto) this.vai(this.pos - indietro);
  },
  /** Le scelte fatte sul PC: arrivano insieme al video. */
  scelte() { return (this.video && this.video.comandi) || { salto: 10, prossimo_dopo: 10, salta_sigle: false }; },
  /** Keep AVPlay away from its exact end, also when the direct stream is shorter than metadata. */
  limiteSalto() {
    const durata = this.durata(), reale = this.video && this.video.diretto ? Number(this.av("getDuration")) / 1000 : 0;
    return Math.max(0, (reale > 0 ? Math.min(durata, this.scarto + reale) : durata) - 5);
  },
  annullaSalti() {
    clearTimeout(this.saltoFra);
    this.saltoFra = null;
    this.saltoInCorso = null;
    this.cerca = null;
  },
  /** Le pressioni ravvicinate si sommano; anche durante un seek il prossimo punto resta in coda. */
  passo(secondi) {
    if (!this.aperto || !this.pronto || this.errore || !Number.isFinite(secondi) || !secondi) return;
    const base = this.cerca === null ? this.pos : this.cerca;
    const s = Math.max(0, Math.min(this.limiteSalto(), base + secondi));
    // At the last seconds a forward press is a no-op, never a backward jump.
    if (secondi > 0 ? s <= base : s >= base) return;
    if (this.cerca === null) this.saltoDa = this.pos;
    this.cerca = s;
    this.mostra();
    clearTimeout(this.saltoFra);
    const giro = this.giro, timer = setTimeout(() => {
      if (giro !== this.giro || this.saltoFra !== timer) return;
      this.saltoFra = null;
      if (this.cerca !== null) this.vai(this.cerca);
    }, 700);
    this.saltoFra = timer;
  },
  sullaBarra() { const a = Fuoco.attivo(); return Boolean(a && a.dataset.p === "barra"); },
  vai(s) {
    if (!this.aperto || !this.pronto || this.errore || !Number.isFinite(s) || (this.finito && s >= this.pos)) return;
    s = Math.max(0, Math.min(this.limiteSalto(), s));
    clearTimeout(this.saltoFra);
    this.saltoFra = null;
    if (this.cerca === null) this.saltoDa = this.pos;
    this.cerca = s;
    if (this.saltoInCorso) return;  // AVPlay accepts just one seek at a time.
    this.conto = 0; this.finito = false; this.annullato = false;
    if (s < this.scarto) {
      const opzioni = Object.assign({ da: s, converti: this.convertito }, this.disegnati());
      this.termina();
      return this.apri(this.cosa, this.nome, opzioni);
    }
    const giro = this.giro, salto = this.saltoInCorso = {};
    const fine = (ok) => {
      if (giro !== this.giro || this.saltoInCorso !== salto || !this.aperto) return;
      this.saltoInCorso = null;
      if (ok) { this.mosso = Date.now(); this.pos = s; }
      // A newer key press is not cleared by the callback of an older seek.
      if (this.cerca !== null && this.cerca !== s) {
        if (this.saltoFra === null) this.vai(this.cerca);
        return;
      }
      this.annullaSalti();
      if (ok) { this.tempo(s); this.salva(true); } else this.aggiorna();
    };
    try { webapis.avplay.seekTo(Math.round((s - this.scarto) * 1000), () => fine(true), () => fine(false)); } catch (e) { fine(false); }
  },
  prossimo() { const p = this.haProssimo(); if (!p) return; const c = { serie: this.cosa.serie, st: p.st, ep: p.ep }, nome = this.nome.replace(/ · S\d+E\d+.*$/, "") + " · " + sigla(p.st, p.ep); if (this.offriProssimo) this.pos = this.durata();   /* lasciato ai titoli di coda è finito */ this.termina(); this.apri(c, nome); },

  /** Dopo un cambio di formato: la stessa traccia audio e gli stessi sottotitoli di prima. */
  ritrova() {
    const file = (this.video.tracce || {}).audio || [], scelte = Scelte.leggi(this.cosa);
    // Il lettore della TV parte dalla prima traccia: quella giusta (la lingua del programma, o quella scelta adesso) la dice il PC.
    if (this.audioVoluto === undefined && file.length === this.tracce.audio.length) { const n = file.findIndex((x) => x.preferita); if (n >= 0) this.audioVoluto = n; }
    if (this.subVoluto === undefined && this.sub === -1 && this.disegnati().disegna === undefined) {
      // Disegnare quelli fatti di immagini toglierebbe l'HDR al film: lì non partono da soli.
      const hdr = ((this.video.tracce || {}).video || {}).hdr;
      const n = Regole.scegliSottotitoli(this.tracce.sub, scelte.sub, hdr);
      if (n >= 0) this.subVoluto = n;
    }
    const a = this.tracce.audio[this.audioVoluto], s = this.tracce.sub[this.subVoluto];
    if (this.video.diretto && a && !a.attiva) this.scegliAudio(a);
    if (s) this.scegliSub(s);
    this.audioVoluto = this.subVoluto = undefined;
  },
  leggiTracce() {
    if (this.video.motore === "mycinema") {
      const v = this.video, nomi = Regole.sottotitoli(v.sottotitoli.map((s) => ({ index: s.indice, extra_info: "{}" })), v.sottotitoli);
      this.tracce = { audio: v.audio.map((a, i) => ({ id: a.indice, nome: Regole.nomeTraccia({ extra_info: JSON.stringify({ language: a.lingua, channels: a.canali }) }, i + 1), attiva: a.attiva })),
        sub: nomi.map((x, i) => ({ id: x.id, nome: x.nome, lingua: x.lingua, forzati: x.forzati, predefinito: x.predefinito, url: v.sottotitoli[i].url })) };
      this.aggiungiDisegnati(v.da_disegnare);
      return this.aggiungiEsterni();
    }
    if (!this.video.diretto) {
      this.tracce = { audio: (this.video.audio || []).map((a) => ({ id: a.indice, nome: a.nome, attiva: a.attiva || a.selezionata })), sub: (this.video.sottotitoli || []).map((s) => ({ id: s.indice, nome: s.nome, lingua: s.lingua, forzati: s.forzati, url: s.url })) };
      return;
    }
    const tutte = this.av("getTotalTrackInfo") || [], ora = this.av("getCurrentStreamInfo") || [];
    const di = (tipo) => tutte.filter((t) => t.type === tipo).map((t, i) => ({ id: t.index, nome: Regole.nomeTraccia(t, i + 1), attiva: ora.some((x) => x.type === tipo && x.index === t.index) }));
    this.tracce = { audio: di("AUDIO"), sub: Regole.sottotitoli(tutte.filter((t) => t.type === "TEXT"), (this.video.tracce || {}).sottotitoli) };
    this.av("setSilentSubtitle", true);
    this.aggiungiDisegnati(((this.video.tracce || {}).sottotitoli || []).filter((x) => x.immagine && x.indice !== undefined));
    this.aggiungiEsterni();
  },
  /** I file di sottotitoli accanto al video: li manda il PC. Sempre in fondo, così le tracce del file restano contate. */
  aggiungiEsterni() {
    (this.video.esterni || []).forEach((x) => this.tracce.sub.push({ id: x.indice, url: x.url, esterno: true, lingua: x.lingua, forzati: !!x.forzati, predefinito: x.predefinito, nome: [Regole.lingua(x.lingua), x.titolo, x.forzati ? tr("forzati") : "", tr("file_a_parte")].filter(Boolean).join(" · ") }));
  },
  /** Quelli dei Blu-ray sono immagini: la TV non li mostra, ma il PC può disegnarli sul video. */
  aggiungiDisegnati(voci) {
    (voci || []).forEach((x, i) => this.tracce.sub.push({ id: "d" + x.indice, disegna: x.indice, lingua: x.lingua, forzati: !!x.forzati, predefinito: x.predefinito, nome: [Regole.lingua(x.lingua) || (x.titolo || "").trim() || tr("traccia", i + 1), x.forzati ? tr("forzati") : "", tr("disegnati")].filter(Boolean).join(" · ") }));
    if (this.video.disegnato !== undefined && this.video.disegnato !== null) this.sub = "d" + this.video.disegnato;
  },
  scegliAudio(t) {
    if (!this.video.diretto) return this.apri(this.cosa, this.nome, Object.assign({ da: this.pos, audio: t.id, converti: this.convertito }, this.disegnati()));
    this.av("setSelectTrack", "AUDIO", t.id);
    this.tracce.audio.forEach((x) => { x.attiva = x === t; });
    this.disegna();
  },
  disegnati() { const d = this.video && this.video.disegnato; return d === undefined || d === null ? {} : { disegna: d, converti: false }; },
  async scegliSub(t) {
    const disegnato = this.disegnati().disegna !== undefined;
    if (disegnato || (t && t.disegna !== undefined)) {
      if (t && t.id === this.sub) return undefined;
      const audio = (this.tracce.audio.findIndex((x) => x.attiva)), file = (this.video.tracce || {}).audio || this.video.audio || [], testi = this.tracce.sub.filter((x) => x.disegna === undefined);
      const apri = { da: this.pos, sub: t && t.disegna === undefined ? testi.indexOf(t) : undefined };
      if (t && t.disegna !== undefined) { apri.disegna = t.disegna; if (audio >= 0 && file[audio]) apri.audio = file[audio].indice; } else if (audio >= 0 && file[audio] && this.voci) apri.audio = file[audio].indice; else if (audio >= 0) apri.audioNumero = audio;
      this.termina();
      return this.apri(this.cosa, this.nome, apri);
    }
    this.sub = t ? t.id : -1; this.vtt = null; this.testoSub = "";
    if (t && t.url) {
      if (this.video.diretto) this.av("setSilentSubtitle", true);
      const giro = this.giro;
      const leggi = async () => { const r = await fetch(Pc.media(t.url), { credentials: "omit" }); if (!r.ok) throw new Errore("risposta"); const testo = await r.text(); if (giro === this.giro && this.sub === t.id) this.vtt = leggiVtt(testo); };
      try { await leggi(); } catch (e) { this.sub = -1; }
      // I sottotitoli arrivano insieme al video che si prepara: si richiedono ogni tanto.
      clearInterval(this.rileggiSub);
      if (this.video.motore === "mycinema" && !t.esterno) this.rileggiSub = setInterval(() => { if (giro !== this.giro || this.sub !== t.id || !this.aperto) clearInterval(this.rileggiSub); else leggi().catch(() => {}); }, 6000);
    } else if (t) { this.av("setSelectTrack", "TEXT", t.id); this.av("setSilentSubtitle", false); this.anticipa(); } else this.av("setSilentSubtitle", true);
    this.disegna();
  },
  scartoSub() { return Number(this.scelte().sottotitoli_scarto) || 0; },
  /** Prima o dopo di mezzo secondo: vale subito e il PC lo ricorda per questo file. */
  spostaSub(di) {
    const c = this.video.comandi = Object.assign({}, this.scelte()), v = Math.max(-30, Math.min(30, this.scartoSub() + di));
    c.sottotitoli_scarto = v;
    if (!this.vtt) this.anticipa();
    clearTimeout(this.salvaScarto);
    const cosa = corpo(this.cosa);
    this.salvaScarto = setTimeout(() => Pc.chiedi("/api/fai", Object.assign({ azione: "sottotitoli_scarto", secondi: v }, cosa)).catch(() => {}), 700);
    this.disegna();
  },
  /** Prima del loro momento può darli solo la TV: il valore è un ritardo in millesimi, negativo per anticipare. */
  anticipa() { if (this.video.diretto) this.av("setSubtitlePosition", Math.round(Math.min(0, this.scartoSub()) * 1000)); },
  sottotitolo(testo, durata, ritardato) {
    if (this.sub < 0 || this.vtt || this.disegnati().disegna !== undefined) return;
    // Dentro al file i sottotitoli li legge la TV, e si ricevono al loro momento: per mostrarli dopo si aspetta qui.
    const dopo = this.scartoSub();
    if (dopo > 0 && !ritardato) { const giro = this.giro; setTimeout(() => { if (giro === this.giro && this.aperto && !this.inPausa) this.sottotitolo(testo, durata, true); }, dopo * 1000); return; }
    const pulito = String(testo || "").replace(/<br\s*\/?>/gi, "\n").replace(/<[^>]+>/g, "").replace(/\{\\[^}]*\}/g, "").trim();
    if (!pulito && this.testoSub && (this.video.sottotitoli_extra || (this.video.cartelli || []).length)) return;   // la TV dice che è finito: lo toglie il suo tempo, un po' dopo
    this.testoSub = pulito;
    clearTimeout(this.viaSub);
    // Il cartello di una scena straniera resta finché resta l'inquadratura.
    const c = pulito && (this.video.cartelli || []).find(([da, a]) => this.pos > da - .6 && this.pos < a);
    if (durata > 0) this.viaSub = setTimeout(() => { this.testoSub = ""; this.aggiorna(); }, Math.max(Regole.durataSottotitolo(durata, pulito, this.video.sottotitoli_extra || 0), c ? (c[2] - this.pos) * 1000 : 0));
    this.aggiorna();
  },

  // ---------------------------------------------------------------- punto di ripresa
  salva(aperto) {
    if (!this.video || !this.pronto || !this.durata()) return Promise.resolve();
    const v = this.video;
    if (v.sessione && aperto) Pc.chiedi("/api/video/ping?sid=" + v.sessione + "&pos=" + this.pos.toFixed(1) + "&pausa=" + (this.inPausa ? 1 : 0) + "&seq=" + (++this.sequenza), {}).catch(() => {});
    if (this.dorme) return Promise.resolve();
    // Fermi sullo stesso punto non è una visione nuova: un film lasciato in pausa qui non copre chi intanto va avanti altrove.
    if (this.puntoDetto === undefined || Math.abs(this.puntoDetto - this.pos) >= .5) { this.puntoDetto = this.pos; this.quandoDetto = Punti.istante(); }
    Punti.tieni(Object.assign(corpo(this.cosa), this.origine, this.quandoDetto, { pos: this.pos, durata: this.durata(), finito: Regole.finito(this.pos, this.durata(), this.video.segmenti) }));
    return Punti.manda({ in_corso: aperto && this.inCorso(), aperto }).catch(() => {});
  },
  chiudiSessione(v, pos) { Pc.chiedi("/api/video/chiudi?sid=" + v.sessione + (pos === null ? "" : "&pos=" + pos.toFixed(1) + "&seq=" + (++this.sequenza)), {}).catch(() => {}); },
  ferma() { this.av("stop"); this.av("close"); },
  termina() {
    clearInterval(this.orologio); this.annullaSalti(); clearTimeout(this.viaComandi); clearTimeout(this.viaSub);
    const fatto = this.salva(false);
    if (this.video && this.video.sessione) this.chiudiSessione(this.video, this.pos);
    this.ferma();
    return fatto;
  },
  async chiudi() {
    if (!this.aperto) return;
    const finito = this.cosa.film && this.pronto && Regole.finito(this.pos, this.durata(), this.video && this.video.segmenti) ? this.cosa.film : "";
    const fatto = this.termina();
    this.giro++; this.aperto = false; this.chiede = null;
    Ascolto.novita();
    document.body.classList.remove("in-video");
    $("#player").hidden = true; $("#player").innerHTML = "";
    this.veglia();
    Fuoco.ambito = null;
    if (this.ritorno && this.ritorno.isConnected) Fuoco.metti(this.ritorno);
    await fatto;
    App.riletti();
    if (finito) App.filmDopo(finito);
  },

  // ---------------------------------------------------------------- «Sei sveglio?»
  domanda(d) {
    this.chiede = d; this.pannello = false;
    clearTimeout(this.viaDomanda);
    if (!this.inPausa) this.viaDomanda = setTimeout(() => { this.chiede = null; this.disegna(); }, 80000);
    this.disegna();
  },
  /** Qualunque tasto vuol dire che c'è qualcuno. */
  risposto() {
    // Era sveglio: gli episodi passati intanto li ha visti davvero.
    ((this.chiede && this.chiede.segno && this.chiede.segno.avanti) || []).forEach((x) => Pc.chiedi("/api/visto", Object.assign({ visto: true }, x)).catch(() => {}));
    this.dorme = false;
    this.chiede = null;
    clearTimeout(this.viaDomanda);
    Ascolto.sveglio = true;
    if (this.inPausa) this.pausa(false); else { Ascolto.novita(); this.mostra(); }
  },

  // ---------------------------------------------------------------- schermo
  mostra() {
    this.comandi = true;
    this.nascondiFra(COMANDI_VIA);
    this.disegna();
  },
  /** Se in quel momento non si può (salto in corso, pannello aperto, pausa) si riprova: una sola occasione persa li lasciava lì per sempre. */
  nascondiFra(ms) {
    clearTimeout(this.viaComandi);
    this.viaComandi = setTimeout(() => {
      if (!this.aperto || !this.comandi) return;
      if (this.inPausa || this.pannello || this.cerca !== null) return this.nascondiFra(this.cerca !== null ? 500 : COMANDI_VIA);
      this.comandi = false;
      this.disegna();
    }, ms);
  },
  disegna() {
    const el = $("#player"), prima = Fuoco.attivo(), chiave = prima && prima.dataset.p;
    if (!this.aperto) return;
    // Uguale a prima: niente da rifare, così il fuoco e le animazioni non ripartono a ogni tasto.
    const com = JSON.stringify([this.errore, this.pronto, this.comandi, this.pannello, this.scartoSub(), Memoria.leggi("sub_misura"), this.altrove, this.inPausa, this.sub, this.haProssimo(), this.tracce, this.nome, this.durata(), Memoria.leggi("formato"), this.chiede]);
    if (com === this.disegnato) return this.aggiorna();
    const entrano = !/^\["",true,true/.test(this.disegnato);
    this.disegnato = com;
    if (this.errore) el.innerHTML = `<div class="messaggio"><h2>${tr(this.errore)}</h2><div class="azioni">${pulsante(tr("riprova"), 'data-p="riprova"')}${pulsante(tr("chiudi"), 'data-p="chiudi"')}</div></div>`;
    else if (!this.pronto) el.innerHTML = `<div class="messaggio"><div class="ruota"></div><p>${tr("preparo")}</p><h2>${esc(this.nome)}</h2></div>`;
    else {
      const t = this.tracce || { audio: [], sub: [] };
      const scelte = (nome, voci, tipo, spento) => voci.length || spento ? `<h3>${nome}</h3>${spento || ""}${voci.map((x, i) => `<button class="f scelta ${(tipo === "sub" ? this.sub === x.id : x.attiva) ? "si" : ""}" aria-pressed="${tipo === "sub" ? this.sub === x.id : Boolean(x.attiva)}" data-p="${tipo}${i}">${esc(x.nome)}</button>`).join("")}` : "";
      const misura = Memoria.leggi("sub_misura") || "1", scarto = this.scartoSub();
      const scelteSub = this.sub === -1 || this.disegnati().disegna !== undefined ? "" : `<h3>${tr("sub_grandezza")}</h3><div class="tre" data-riga>${["0", "1", "2"].map((n) => `<button class="f gettone ${misura === n ? "si" : ""}" aria-pressed="${misura === n}" data-p="m-${n}">${tr("sub_misura_" + n)}</button>`).join("")}</div>
        <h3>${tr("sub_tempo")}${scarto ? ` <b>${scarto > 0 ? "+" : "−"}${String(Math.abs(scarto)).replace(".", LINGUA === "it" ? "," : ".")} s</b>` : ""}</h3><div class="tre" data-riga><button class="f gettone" data-p="sub-prima">${tr("sub_prima")}</button><button class="f gettone" data-p="sub-dopo">${tr("sub_dopo")}</button></div>`;
      el.innerHTML = `<div class="sub misura-${misura}" id="p-sub"></div><div class="ruota piccola" id="p-attesa" hidden></div><div id="p-salto" hidden></div>
        ${this.comandi ? `<div class="p-alto ${entrano ? "entra" : ""}"><div><h2>${esc(this.nome)}</h2><p id="p-fine"></p></div>${icona("chiudi", tr("chiudi"))}</div>
        <div class="p-centro ${entrano ? "entra" : ""}" data-riga>${icona("indietro", tr("indietro_n", this.scelte().salto))}${icona(this.inPausa ? "play" : "pausa", tr(this.inPausa ? "play" : "pausa"))}${icona("avanti", tr("avanti_n", this.scelte().salto))}</div>
        <div class="p-basso ${entrano ? "entra" : ""}"><div class="p-tempo"><span id="p-pos"></span><button class="f barra-punto" data-p="barra" aria-label="${tr("posizione")}"><i id="p-barra"></i><i id="p-resto"></i><b id="p-pallino"></b></button><span>${orologio(this.durata())}</span></div><div class="p-strumenti" data-riga>${voceP("tracce", tr("audio_sottotitoli"))}${voceP("formato", tr("formato"))}${voceP("altrove", tr("continua_su"))}${this.haProssimo() ? voceP("prossimo", tr("prossimo")) : ""}</div></div>` : ""}
        <div id="p-offerta"></div>
        ${this.chiede ? `<div class="p-domanda" role="alertdialog"><div><h2>${esc(this.chiede.titolo)}</h2><p>${esc(this.chiede.testo)}</p><div class="azioni" data-riga>${this.chiede.segno ? pulsante(tr("sonno_torna", (this.chiede.segno.nome.split(" · ")[1] || this.chiede.segno.nome) + " · " + orologio(this.chiede.segno.posizione)), 'data-p="torna"', "pieno") : ""}${pulsante(this.chiede.tasto, 'data-p="sveglio"', this.chiede.segno ? "" : "pieno")}</div></div></div>` : ""}
        ${this.pannello === "altrove" ? `<aside class="p-pannello"><h3>${tr("continua_su")}</h3>${!this.altrove ? `<p class="nota">${tr("attendi")}</p>` : this.altrove.length ? this.altrove.map((x, i) => `<button class="f scelta" data-p="su-${i}">${esc(x.nome)}<small>${esc(x.sta_guardando ? tr("sta_guardando", x.sta_guardando) : x.app || "")}</small></button>`).join("") : `<p class="nota">${tr("nessun_altro")}</p>`}<button class="f scelta" data-p="su-no">${tr("annulla")}</button></aside>` : ""}
        ${this.pannello === "formato" ? `<aside class="p-pannello"><h3>${tr("formato")}</h3>${Regole.FORMATI.map((x) => { const si = x === (Memoria.leggi("formato") || "originale"); return `<button class="f scelta ${si ? "si" : ""}" aria-pressed="${si}" data-p="f-${x}">${{ originale: tr("f_originale"), meta: tr("f_meta"), allunga: tr("f_allunga"), riempi: tr("f_riempi") }[x]}</button>`; }).join("")}${this.bandeDi === undefined || this.taglio || Regole.haBande(...this.misure()) || (this.bandeDi.bande || []).some(Boolean) ? "" : `<p class="nota">${tr("f_niente")}</p>`}<h3>${tr("qualita")}</h3>${["auto", "originale", "12", "5", "2"].map((x) => { const si = x === (Memoria.leggi("qualita") || "auto"); return `<button class="f scelta ${si ? "si" : ""}" aria-pressed="${si}" data-p="q-${x}">${x === "originale" && this.video && this.video.misura_file ? tr("q_originale_x", esc(this.video.misura_file)) : tr(["q", x].join("_"))}${x === "auto" && this.video && this.video.banda ? `<small>${tr("q_ora", this.video.banda)}</small>` : ""}</button>`; }).join("")}</aside>` : this.pannello === "tracce" ? `<aside class="p-pannello">${scelte(tr("audio"), t.audio, "audio")}<button class="f scelta ${this.voci ? "si" : ""}" aria-pressed="${Boolean(this.voci)}" data-p="voci">${tr("voci_chiare")}<small>${tr("voci_spiega")}</small></button>${scelte(tr("sottotitoli"), t.sub, "sub", `<button class="f scelta ${this.sub < 0 ? "si" : ""}" aria-pressed="${this.sub < 0}" data-p="sub-no">${tr("spenti")}</button>`)}${scelteSub}</aside>` : ""}`;
    }
    Fuoco.ambito = (this.chiede && $(".p-domanda", el)) || (this.pannello && $(".p-pannello", el)) || el;
    this.offertaMostrata = "";
    this.aggiorna();
    const stesso = chiave && $(`[data-p="${chiave}"]`, Fuoco.ambito);
    if (stesso) Fuoco.metti(stesso); else Fuoco.primo(this.pannello ? ".si" : '[data-p="pausa"], [data-p="play"], [data-p="riprova"]');
  },
  /** Solo ciò che cambia ogni istante: il resto resta fermo, e con lui il fuoco. */
  aggiorna() {
    if (!this.pronto || this.errore) return;
    const pos = this.cerca === null ? this.pos : this.cerca, tempo = $("#p-pos"), sub = $("#p-sub"), attesa = $("#p-attesa"), offerta = $("#p-offerta");
    if (tempo) { tempo.textContent = orologio(pos); const parte = this.durata() ? pos / this.durata() : 0; $(".barra-punto").style.setProperty("--p", parte); }
    const fine = $("#p-fine"), resta = this.durata() - pos;
    if (fine) { const testo = resta > 0 ? tr("finisce_alle", Regole.ora(new Date(Date.now() + resta * 1000))) : ""; if (fine.textContent !== testo) fine.textContent = testo; }
    const salto = $("#p-salto"), scarto = this.cerca === null ? 0 : Math.round(this.cerca - this.saltoDa);
    if (salto) {
      salto.hidden = this.cerca === null;
      if (this.cerca !== null) {
        const html = `${this.immagine(this.cerca)}<div><b>${scarto < 0 ? "−" : "+"}${Math.abs(scarto) < 60 ? Math.abs(scarto) + " s" : orologio(Math.abs(scarto))}</b><span>${orologio(pos)}</span></div>`;
        if (salto.contenuto !== html) { salto.innerHTML = html; salto.contenuto = html; }
      }
    }
    if (sub) { sub.textContent = this.testoSub; sub.classList.toggle("alto", Boolean(this.comandi)); }
    if (attesa) { attesa.hidden = !this.attesa; attesa.classList.toggle("con-comandi", Boolean(this.comandi)); }
    if (!offerta) return;
    const conta = this.offriProssimo && this.conto > 0;
    const cosa = this.offriProssimo ? "prossimo" : this.salta ? this.salta.tipo : "";
    if (cosa !== this.offertaMostrata) {
      this.offertaMostrata = cosa;
      offerta.innerHTML = cosa === "prossimo" ? `<p id="p-conto"></p><div class="azioni">${pulsante(tr("guarda_ora"), 'data-p="vai-prossimo"')}${pulsante(tr("annulla"), 'data-p="annulla-prossimo"')}</div>` : cosa ? pulsante(({ sigla: tr("salta_sigla"), coda: tr("salta_coda"), riassunto: tr("salta_riassunto") })[cosa], 'data-p="salta"') : "";
      if (cosa && !this.pannello) Fuoco.primo('[data-p="vai-prossimo"], [data-p="salta"]');
      else if (!cosa && !this.pannello && this.comandi && !Fuoco.attivo()) Fuoco.primo('[data-p="pausa"], [data-p="play"]');
    }
    const testo = $("#p-conto");
    if (testo) testo.textContent = conta ? tr("prossimo_fra", this.scelte().prossimo_dopo - this.conto + 1) : tr("prossimo") + " · " + sigla(this.haProssimo().st, this.haProssimo().ep) + (this.haProssimo().saltati ? " · " + tr("ne_mancano", this.haProssimo().saltati) : "");
  },
  /** Dal divano al letto: lo stesso video, dallo stesso punto, su un telefono o sul PC. */
  async cercaAltrove() {
    const giro = this.giro;
    this.altrove = null; this.pannello = "altrove"; this.mostra();
    const r = await Pc.chiedi("/api/dispositivi?io=" + encodeURIComponent(Ascolto.id())).catch(() => null);
    if (giro !== this.giro || !this.aperto || this.pannello !== "altrove") return;
    this.altrove = ((r && r.dispositivi) || []).filter((x) => x.sessione !== "mc:" + Ascolto.id() && !/^tv:/.test(x.sessione));   // le TV spente non servono a chi si alza dal divano
    this.disegna();
    Fuoco.primo(".p-pannello .scelta");
  },
  async continuaSu(d) {
    this.pausa(true);
    await this.salva(false);
    const r = await Pc.chiedi("/api/guarda", Object.assign({ sessione: d.sessione }, corpo(this.cosa))).catch(() => null);
    if (!r || !r.ok) { this.pannello = false; this.mostra(); return App.avviso((r && r.errore) || tr("non_partito")); }
    App.avviso(tr("continua_ok", d.nome));
    return this.chiudi();
  },
  premi(chiave) {
    const t = this.tracce || { audio: [], sub: [] };
    if (chiave === "riprova") return this.apri(this.cosa, this.nome, { da: this.pos || undefined });
    if (chiave === "chiudi") return this.chiudi();
    if (chiave === "pausa" || chiave === "play") return this.pausa();
    if (chiave === "barra") { if (this.cerca === null) return this.pausa(); return this.vai(this.cerca); }
    if (chiave === "indietro") return this.passo(-this.scelte().salto);
    if (chiave === "avanti") return this.passo(this.scelte().salto);
    if (/^m-\d$/.test(chiave || "")) { Memoria.scrivi("sub_misura", chiave.slice(2)); return this.disegna(); }
    if (chiave === "sub-prima" || chiave === "sub-dopo") return this.spostaSub(chiave === "sub-prima" ? -.5 : .5);
    if (chiave === "altrove") return this.cercaAltrove();
    if (chiave === "su-no") { this.pannello = false; this.mostra(); return Fuoco.metti($('[data-p="altrove"]')); }
    if (/^su-\d+$/.test(chiave || "")) return this.continuaSu(this.altrove[Number(chiave.slice(3))]);
    if (chiave === "tracce" || chiave === "formato") { this.pannello = chiave; if (chiave === "formato") this.leggiBande().then(() => { this.disegnato = ""; this.disegna(); }); return this.mostra(); }
    if (/^q-/.test(chiave || "")) { this.pannello = false; return this.cambiaQualita(chiave.slice(2)); }
    if (/^f-/.test(chiave || "")) { this.formato(chiave.slice(2)); return this.disegna(); }
    if (chiave === "prossimo" || chiave === "vai-prossimo") { Ascolto.sveglio = true; return this.prossimo(); }   // pressed by hand: nobody to ask
    if (chiave === "annulla-prossimo") { this.annullato = true; this.offriProssimo = false; this.conto = 0; if (this.finito) return this.chiudi(); return this.aggiorna(); }
    if (chiave === "salta") {
      const s = this.salta;
      this.salta = null;
      if (s && Regole.allaFine(s, this.durata())) { this.finito = true; this.pos = this.durata(); return this.chiudi(); }
      return s ? this.vai(s.fine) : undefined;
    }
    if (chiave === "voci") return this.cambiaVoci();
    if (chiave === "sveglio") return this.risposto();
    if (chiave === "torna") {   // dov'era l'ultima volta che ha fatto qualcosa: il PC l'ha già rimesso da riprendere
      const s = this.chiede.segno;
      this.termina();
      return this.apri(s.film ? { film: s.film } : { serie: s.serie, st: s.st, ep: s.ep }, s.nome, { da: s.posizione });
    }
    if (chiave === "sub-no") { Scelte.scrivi(this.cosa, { sub: "" }); return this.scegliSub(null); }
    const m = /^(audio|sub)(\d+)$/.exec(chiave || "");
    if (!m) return undefined;
    if (m[1] === "sub") { const scelta = t.sub[m[2]]; Scelte.scrivi(this.cosa, { sub: { nome: scelta.nome, lingua: scelta.lingua, forzati: scelta.forzati, disegna: scelta.disegna !== undefined } }); return this.scegliSub(scelta); }
    const file = ((this.video.tracce || {}).audio || this.video.audio || [])[m[2]];
    if (file && /^[a-z]{2,3}$/.test(file.lingua || "")) this.linguaAudio = file.lingua;
    return this.scegliAudio(t.audio[m[2]]);
  },
  /** true se il tasto è stato usato. */
  tasto(nome, ripetizioni) {
    Ascolto.sveglio = true;   // chi tocca il telecomando è sveglio, anche se il video non cambia
    if (this.chiede && this.chiede.segno && nome !== "stop") return nome === "indietro" ? (this.chiudi(), true) : false;   // due scelte: decide il fuoco
    if (this.chiede) { if (nome === "stop") this.chiudi(); else if (!ripetizioni) this.risposto(); return true; }
    if (nome === "indietro") { if (this.pannello) { const era = this.pannello; this.pannello = false; this.mostra(); Fuoco.metti($(`[data-p="${era}"]`)); } else if (this.comandi && this.pronto && !this.inPausa && !this.errore) { this.comandi = false; this.disegna(); } else this.chiudi(); return true; }
    if (nome === "stop") { this.chiudi(); return true; }
    if (!this.pronto || this.errore) return false;
    if (nome === "playpausa") { this.pausa(); return true; }
    if (nome === "play") { this.pausa(false); return true; }
    if (nome === "pausa") { this.pausa(true); return true; }
    if (nome === "avanti" || nome === "indietroveloce") { this.passo((nome === "avanti" ? 1 : -1) * Regole.passo(ripetizioni, this.scelte().salto)); return true; }
    const offerta = this.offertaMostrata && Fuoco.attivo();
    if (!this.comandi && !this.pannello) {
      if (nome === "ok" && offerta) return false;
      if (nome === "sinistra" || nome === "destra") { if (offerta) return false; this.passo((nome === "destra" ? 1 : -1) * Regole.passo(ripetizioni, this.scelte().salto)); Fuoco.metti($('[data-p="barra"]')); return true; }
      this.mostra();
      if (nome === "ok" && !offerta) this.pausa();
      return true;
    }
    if (!this.pannello) this.mostra();
    if (this.comandi && !this.pannello && (nome === "su" || nome === "giu")) {   // dall'alto: chiudi, tasti, proposta se c'è, barra, strumenti
      const ora = Fuoco.attivo(), piani = [".p-alto", ".p-centro", "#p-offerta", ".p-tempo", ".p-strumenti"].filter((x) => $(x + " .f"));
      const qui = piani.findIndex((x) => ora && ora.closest(x)), la = piani[qui + (nome === "su" ? -1 : 1)];
      if (qui >= 0) return la ? Fuoco.metti($({ ".p-strumenti": '[data-p="tracce"]', ".p-centro": '[data-p="pausa"], [data-p="play"]', ".p-tempo": '[data-p="barra"]' }[la] || la + " .f")) : true;
    }
    if (this.sullaBarra() && (nome === "sinistra" || nome === "destra")) { this.passo((nome === "destra" ? 1 : -1) * Regole.passo(ripetizioni, this.scelte().salto)); return true; }
    if (this.sullaBarra() && nome === "giu") { Fuoco.primo('[data-p="pausa"], [data-p="play"]'); return true; }
    return false;
  },
};

function leggiVtt(testo) {
  const s = (t) => t.split(":").reduce((n, x) => n * 60 + parseFloat(x.replace(",", ".")), 0), righe = [];
  for (const blocco of testo.replace(/\r/g, "").split(/\n\n+/)) {
    const m = /((?:\d+:)?\d+:\d+[.,]\d+)\s*-->\s*((?:\d+:)?\d+:\d+[.,]\d+)[^\n]*\n([\s\S]+)/.exec(blocco);
    if (m) righe.push({ da: s(m[1]), a: s(m[2]), testo: m[3].replace(/<[^>]+>/g, "").trim() });
  }
  return righe;
}
