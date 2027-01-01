import AVKit
import SwiftUI

/// Il video in corso: prepara con il PC, tiene il punto, salta le sigle, passa all'episodio dopo.
@MainActor final class Motore: NSObject, ObservableObject {
    let pc: Pc
    let player = AVPlayer()
    @Published var cosa: Cosa
    @Published var nome: String
    @Published var video: Video?
    @Published var pos = 0.0
    @Published var inPausa = false
    @Published var attesa = true { didSet { if attesa != oldValue { tendina(); if attesa { scatto() } } } }
    @Published var errore: String?
    @Published var salta: Segmento?
    @Published var offreProssimo = false { didSet { if offreProssimo != oldValue { tendina() } } }
    @Published var conto = 0
    @Published var velocita: Float = 1
    @Published var sottotitolo: Int?
    @Published var audio: Int?
    /// Scelta a mano: vale finché guardi questo video. Il prossimo riparte sempre nella lingua dell'app.
    private var linguaAudio: String?
    @Published var fine = false
    /// Una domanda a cui rispondere: «Sei sveglio?», oppure il film dopo.
    struct Domanda { let titolo, testo, si: String; let fai: () -> Void; var no: String?; var altro: () -> Void = {} }
    @Published var domanda: Domanda?
    /// Le parole di un sottotitolo in un file accanto al video: le scrive l'app.
    @Published var scritta = ""
    private var parole: [(da: Double, a: Double, testo: String)] = []
    /// Prima o dopo, per i sottotitoli fuori tempo: lo ricorda il PC per questo file.
    @Published var scartoSub = 0.0
    private var salvaScarto: Task<Void, Never>?
    /// Le parole scritte dall'app si spostano da sé; quelle nel flusso le sposta il PC. Quelle dentro un file aperto com'è, no.
    var puoSpostareSub: Bool {
        guard video?.scartoSub != nil, let n = sottotitolo, let t = video?.sottotitoli.first(where: { $0.indice == n }) else { return false }
        return t.url != nil || video?.sessione.isEmpty == false
    }
    func spostaSub(_ di: Double) {
        let nuovo = min(30, max(-30, scartoSub + di)), c = cosa, nelFlusso = video?.sottotitoli.first { $0.indice == sottotitolo }?.url == nil
        scartoSub = nuovo
        salvaScarto?.cancel()
        salvaScarto = Task {
            try? await Task.sleep(nanoseconds: 900_000_000)   // si preme più volte: si salva quando ha finito
            guard !Task.isCancelled else { return }
            let r = try? await pc.fai("sottotitoli_scarto", c.corpo.merging(["secondi": nuovo]) { _, n in n })
            guard c == cosa, !chiuso, r?.si("ok") == true else { return }
            if nelFlusso { apri(pos, linguaAudio == nil ? nil : audio) }   // il PC riscrive i tempi: si riprende dallo stesso punto
        }
    }
    /// 0 piccoli, 1 normali, 2 grandi: di questo telefono.
    @AppStorage("player_sub_misura") var misuraSub = 1
    static let misureSub: [Double] = [0.78, 1, 1.4]
    func cambiaMisuraSub(_ n: Int) { misuraSub = n; objectWillChange.send(); stileSub(player.currentItem) }
    /// Quelle dentro al video le disegna iOS: gli si dice solo quanto grandi.
    private func stileSub(_ i: AVPlayerItem?) {
        i?.textStyleRules = misuraSub == 1 ? nil : AVTextStyleRule(textMarkupAttributes: [kCMTextMarkupAttribute_RelativeFontSize as String: Motore.misureSub[min(2, max(0, misuraSub))] * 100]).map { [$0] }
    }
    /// Il video è una copia sul telefono.
    private(set) var locale = false
    /// Whose viewing this is. Decided at its start and kept when the same video is opened again for a fault, a track or the quality.
    private var origine: Origine?
    private var visione = 0
    private func origineDellaCopia(_ s: Scaricato) {
        guard origine == nil else { return }
        origine = Origine(ambito: s.ambito)
        if Ambiti.valido(s.ambito) { return }
        // Downloaded before scopes were recorded: only the PC reachable now, at the start, can say whose viewing this is.
        let questa = visione, pc = pc
        Task { [weak self] in
            let a = await Ambiti.scopri(pc, aperto: true)
            if let self, self.visione == questa, Ambiti.valido(a) { self.origine = Origine(ambito: a) }
        }
    }
    /// Nel riquadro una domanda non si può leggere.
    var inRiquadro: () -> Bool = { false }
    private var sequenza = 0
    private var annullato = false
    private var iniziato = false
    private var convertito = false
    private var senzaHdr = false
    private var compatibile = false
    private var puntoApertura: Double?
    var puoProvareCompatibile: Bool { !locale && !compatibile && !iniziato && errore != nil && qualita != "originale" }
    private var saltate: Set<Double> = []
    private var orologioPlayer: Any?
    private var giro: Task<Void, Never>?
    private var apertura: Task<Void, Never>?
    private var lavoroAnteprime: Task<Void, Never>?
    private var richiestaAnteprime = RichiestaAnteprime()
    private var osserva: [NSKeyValueObservation] = []
    private var chiuso = false

    init(_ pc: Pc, _ g: DaGuardare) { self.pc = pc; cosa = g.cosa; nome = g.nome; super.init(); player.allowsExternalPlayback = true; Ascolto.qui.motore = self }

    /// Solo per le prove: come se il video fosse partito.
    func provaIniziato() { iniziato = true }

    var durata: Double {
        if let d = video?.durata, d > 0 { return d }
        let d = player.currentItem?.duration.seconds ?? 0
        return d.isFinite ? d : 0
    }
    var haProssimo: Bool { video?.prossimo != nil }

    func avvia(_ da: Double?) {
        try? AVAudioSession.sharedInstance().setActive(true)
        orologioPlayer = player.addPeriodicTimeObserver(forInterval: CMTime(seconds: 0.25, preferredTimescale: 600), queue: .main) { [weak self] t in MainActor.assumeIsolated { self?.tempo(t.seconds) } }
        osserva = [player.observe(\.timeControlStatus) { [weak self] p, _ in Task { @MainActor in self?.attesa = p.timeControlStatus == .waitingToPlayAtSpecifiedRate; self?.sosta(); if p.timeControlStatus != .waitingToPlayAtSpecifiedRate { self?.mosso(p.timeControlStatus == .paused) } } }]
        NotificationCenter.default.addObserver(self, selector: #selector(finito), name: .AVPlayerItemDidPlayToEndTime, object: nil)
        giro = Task { [weak self] in
            var n = 0
            while !Task.isCancelled { try? await Task.sleep(nanoseconds: 1_000_000_000); n += 1; guard let self else { return }; self.battito(n) }
        }
        apri(da, nil)
    }

    /// Pausa o ripresa, anche dai tasti del riquadro o delle cuffie. Riprendere vale come risposta: chi preme è sveglio.
    private func mosso(_ fermo: Bool) {
        if inPausa == fermo { return }
        inPausa = fermo
        fermoAlle = fermo ? fermoAlle ?? Date() : nil
        if !fermo { luce() }
        veglia()
        tendina()
        salva(aperto: true)   // chi mette in pausa spesso poi chiude l'app
        if !fermo, iniziato, let d = domanda, chiesto { domanda = nil; d.fai() }
        Ascolto.qui.novita()
    }

    private func tendina() { if iniziato, !chiuso { Tendina.qui.mostra(self) } }

    private func apri(_ da: Double?, _ traccia: Int?) {
        apertura?.cancel()
        lasciaSessione()
        scaduta = nil; anteprime = nil
        iniziato = false; attesa = true; errore = nil; salta = nil; offreProssimo = false; conto = 0; parole = []; scritta = ""
        puntoApertura = da
        let c = cosa, prima = audio
        apertura = Task {
            do {
                var v: Video, u: URL
                if let s = Scarichi.qui.pronto(c) {
                    locale = true; origineDellaCopia(s); v = Video(s); u = Scarichi.qui.url(s)
                } else {
                    locale = false
                    try await pc.apri()   // il biglietto vale finché il PC resta acceso: quello di prima di un riavvio farebbe rifiutare il file, e convertirlo per niente
                    let largo = Int(max(UIScreen.main.nativeBounds.width, UIScreen.main.nativeBounds.height))
                    v = try await pc.video(c, posizione: da, audio: traccia, converti: convertito || traccia != nil || compatibile, larghezza: largo, hdr: AVPlayer.eligibleForHDRPlayback && !senzaHdr, lingua: linguaAudio ?? Lingua.codice, qualita: qualita, ridotta: ridotta, compatibile: compatibile)
                    if Task.isCancelled { try? await pc.chiudi(v.sessione, da ?? 0, 1); return }
                    if origine == nil { origine = Origine(ambito: v.ambito) }
                    UserDefaults.standard.set(v.saltaSigle, forKey: "pc_salta_sigle")   // vale anche per i video scaricati
                    guard let x = pc.media(v.flusso) else { throw Guasto.risposta("flusso") }
                    u = x
                }
                let item = AVPlayerItem(asset: AVURLAsset(url: u))
                // A minute of video ahead: a short gap of the network, or a piece that the PC gives late, is not seen.
                if !locale { item.preferredForwardBufferDuration = 60 }
                osserva.append(item.observe(\.status) { [weak self] i, _ in Task { @MainActor in self?.stato(i) } })
                audio = traccia ?? (locale ? linguaAudio.flatMap { l in v.audio.first { $0.lingua == l }?.indice } : nil) ?? v.audioScelto ?? prima
                // I sottotitoli scelti valgono per tutta la serie; senza una scelta, i soli dialoghi stranieri che indica il PC.
                sottotitolo = ricordata("sottotitoli").map { l -> Int? in l.isEmpty ? nil : v.sottotitoli.first { $0.lingua == l && !$0.forzati }?.indice ?? v.sottotitoli.first { $0.lingua == l }?.indice } ?? v.sottotitoloScelto
                pos = da ?? v.posizione; partenza = pos; scartoSub = v.scartoSub ?? 0; stileSub(item)
                if v.segmenti.isEmpty, !locale { video = v; v.segmenti = (try? await pc.segmenti(c)) ?? [] ; if Task.isCancelled { return } }
                video = v
                richiediAnteprime()
                player.replaceCurrentItem(with: item)
                if pos > 1 { await player.seek(to: CMTime(seconds: pos, preferredTimescale: 600), toleranceBefore: .zero, toleranceAfter: CMTime(seconds: 1, preferredTimescale: 600)) }
                if !Task.isCancelled { player.playImmediately(atRate: velocita); Ascolto.qui.novita(); Ascolto.qui.avvia() }
            } catch is CancellationError {} catch {
                guard !Task.isCancelled, !chiuso else { return }
                switch error as? Guasto {
                case .risposta(let m)?: errore = m
                case .pin?: errore = tr("Collegamento scaduto. Accedi di nuovo.", "Connection expired. Sign in again.")
                default: errore = tr("Il PC non risponde.", "The PC does not answer.")
                }
            }
        }
    }

    private func stato(_ i: AVPlayerItem) {
        guard i === player.currentItem else { return }
        if i.status == .readyToPlay { iniziato = true; mossoAlle = Date(); fermoDa = 0; tentativi = 0; tendina(); Task { if locale { await suona(audio) }; await mostraSottotitolo(sottotitolo) } }
        if i.status == .failed {
            Registro.scrivi("video: \((i.error as NSError?).map { "\($0.domain) \($0.code)" } ?? "guasto") a \(Int(pos)) s, " + (locale ? "sul telefono" : video?.sessione.isEmpty == true ? "diretto" : "preparato dal PC"))
            if !unAltroModo() { errore = tr("Questo video non parte.", "This video does not start.") }
        }
    }
    /// L'iPhone non vuole questo video: ogni volta si chiede al PC una versione più facile, dallo stesso punto. false: non ce ne sono più.
    private func unAltroModo() -> Bool {
        guard !locale else { return false }
        // Il file com'è non si apre: una volta sola lo si fa preparare dal PC.
        if !convertito, video?.sessione.isEmpty == true { convertito = true; apri(pos, nil); return true }
        // L'HDR passa com'è agli schermi che lo mostrano; se qui non si apre, il PC lo prepara con i colori normali.
        if !senzaHdr, AVPlayer.eligibleForHDRPlayback { senzaHdr = true }
        else if !compatibile, qualita != "originale" { convertito = true; compatibile = true }   // l'ultima strada: convertirlo davvero
        else if !convertito { convertito = true } else { return false }
        apri(pos, audio)
        return true
    }
    /// «auto», «originale» o i Mbit/s scelti a mano: la scelta a mano vince sempre.
    @AppStorage("player_qualita") var qualita = "auto"
    private var ridotta = 0.0, mossoAlle = Date.distantPast, scattato = Date.distantPast
    @Published var annuncio: String?
    func cambiaQualita(_ q: String) { qualita = q; ridotta = 0; apri(pos, linguaAudio == nil ? nil : audio) }
    /// The owner's iPhone, 29 Dec: on Loki it stops for a moment and shows again the last second. Every stop while watching leaves a line: how long, from where to where, what was ready.
    private var fermato: (quando: Date, pos: Double, scorta: Double)?
    private func sosta() {
        guard iniziato, !chiuso, let i = player.currentItem else { fermato = nil; return }
        if attesa {
            guard fermato == nil, Date().timeIntervalSince(mossoAlle) > 3 else { return }
            let fino = i.loadedTimeRanges.map { $0.timeRangeValue.end.seconds }.filter { $0.isFinite && $0 >= pos }.max() ?? pos
            fermato = (Date(), pos, fino - pos)
        } else if let f = fermato {
            fermato = nil
            let l = i.accessLog()?.events.last
            Registro.scrivi(Regole.rigaSosta(f.pos, player.currentTime().seconds, Date().timeIntervalSince(f.quando), scorta: f.scorta, rete: (l?.observedBitrate ?? 0) / 1e6, come: locale ? "sul telefono" : video?.sessione.isEmpty == true ? "diretto" : "preparato dal PC")
                + (i.errorLog()?.events.suffix(2).map { " \($0.errorDomain) \($0.errorStatusCode)" }.joined() ?? ""))
        }
    }
    /// La scorta è finita mentre si guardava (non dopo l'avvio o un salto): se la rete non regge si continua più leggeri, dallo stesso punto.
    private func scatto() {
        guard iniziato, !locale, !inPausa, !chiuso, Date().timeIntervalSince(mossoAlle) > 8, Date().timeIntervalSince(scattato) > 5 else { return }
        scattato = Date()
        let c = cosa, b = video?.banda ?? 0
        Task {
            guard let meno = await pc.scatto(c, pos, b), c == cosa, qualita == "auto", iniziato, !chiuso else { return }
            ridotta = meno
            Registro.scrivi("video: rete lenta a \(Int(pos)) s, continuo a \(meno) Mbit/s")
            annuncio = tr("La rete è lenta: continuo con una qualità più leggera.", "The network is slow: going on with a lighter quality.")
            apri(pos, linguaAudio == nil ? nil : audio)
            try? await Task.sleep(nanoseconds: 5_000_000_000)
            annuncio = nil
        }
    }
    func riprova() { tentativi = 0; fermoDa = 0; apri(iniziato ? pos : (puntoApertura ?? (pos > 0 ? pos : nil)), audio) }
    func riprovaCompatibile() {
        guard puoProvareCompatibile else { return }
        compatibile = true
        riprova()
    }

    private func tempo(_ s: Double) {
        guard iniziato, s.isFinite else { return }
        pos = s
        if !parole.isEmpty { let t = parole.filter { s - scartoSub >= $0.da && s - scartoSub < $0.a }.map(\.testo).joined(separator: "\n"); if t != scritta { scritta = t } }
        let seg = video?.segmenti ?? []
        salta = Regole.daSaltare(seg, s, ultimo: !haProssimo)
        if let x = salta, x.tipo != "coda", video?.saltaSigle == true, !saltate.contains(x.inizio) { saltate.insert(x.inizio); salta = nil; return vai(x.fine) }
        offreProssimo = haProssimo && !annullato && Regole.mostraProssimo(seg, s, durata)
        if !offreProssimo { conto = 0 }
    }
    private var fermoDa = 0, tentativi = 0
    /// Prima dell'inizio il lettore può arrendersi senza dirlo, se il PC è lento a preparare: si riprova, poi lo si dice.
    private func avvioFermo() {
        guard let i = player.currentItem, errore == nil, !locale, domanda == nil, !chiuso else { fermoDa = 0; return }
        fermoDa += 1
        guard fermoDa >= Regole.attesaAvvio(i.errorLog()?.events.map(\.errorStatusCode) ?? [], tentativi: tentativi) else { return }
        fermoDa = 0; tentativi += 1
        Registro.scrivi("video: non parte dopo \(Regole.attesaAvvio(i.errorLog()?.events.map(\.errorStatusCode) ?? [], tentativi: tentativi - 1)) s, tentativo \(tentativi)")
        if tentativi > 3 { errore = tr("Questo video non parte.", "This video does not start.") } else { apri(pos > 0 ? pos : nil, audio) }
    }
    private func battito(_ n: Int) {
        veglia()
        if !iniziato { return avvioFermo() }
        guard iniziato, let v = video else { return }
        // Il lettore ogni tanto si arrende dopo un salto o un buco di rete: si riparte dallo stesso punto.
        fermoDa = attesa && !inPausa && !locale ? fermoDa + 1 : 0
        if fermoDa >= 25 { fermoDa = 0; Registro.scrivi("video: fermo da 25 s a \(Int(pos)) s, lo riapro"); return apri(pos, audio) }
        let arrivato = durata > 0 && pos >= durata - 0.5
        if offreProssimo, domanda == nil, v.prossimoDopo > 0, v.saltati == 0, !inPausa || arrivato, Regole.contoAllaRovescia(v.segmenti, pos, finito: arrivato) {
            conto += 1
            if conto > v.prossimoDopo { return prossimo() }
        }
        if n % 60 == 0 { diario() }
        guard n % 10 == 0 else { return }
        salva(aperto: true); tendina()
        if !v.sessione.isEmpty {
            sequenza += 1
            let q = sequenza, p = pos, f = inPausa
            Task { if (try? await pc.battito(v.sessione, p, pausa: f, q)) == false, video?.sessione == v.sessione { if inPausa { scaduta = p } else { apri(p, audio) } } }
        }
    }
    /// Una riga al minuto nel registro: se l'audio o l'immagine fanno scatti, dice se è la rete, il video o il telefono.
    private func diario() {
        guard let i = player.currentItem, !inPausa else { return }
        let e = i.accessLog()?.events ?? [], uscita = AVAudioSession.sharedInstance().currentRoute.outputs.first?.portType.rawValue ?? "?"
        let avanti = i.loadedTimeRanges.map(\.timeRangeValue).map { $0.end.seconds }.max().map { Int($0 - pos) } ?? 0
        Registro.scrivi("video: a \(Int(pos)) s, pronti \(avanti) s, soste \(e.map { max(0, $0.numberOfStalls) }.reduce(0, +)), immagini perse \(e.map { max(0, $0.numberOfDroppedVideoFrames) }.reduce(0, +)), errori \(i.errorLog()?.events.count ?? 0), audio su \(uscita)")
    }
    func salvaOra() { salva(aperto: true) }
    private func salva(aperto: Bool, fino: Double? = nil) {
        guard iniziato else { return }
        let c = cosa, p = fino ?? pos, d = durata, f = aperto && !inPausa, finito = Regole.finito(p, d, video?.segmenti ?? []), o = origine?.ambito
        Task { await Visioni.qui.annota(c, p, d, finito: finito, ambito: o); await Visioni.qui.sincronizza(pc, inCorso: f, aperto: aperto) }
    }
    private func lasciaSessione(fino: Double? = nil) {
        richiestaAnteprime.chiudi(); lavoroAnteprime?.cancel(); lavoroAnteprime = nil
        richiestaAnteprime = RichiestaAnteprime(); anteprime = nil
        salva(aperto: false, fino: fino)
        if let v = video, !v.sessione.isEmpty { sequenza += 1; let q = sequenza, p = fino ?? pos; Task { try? await pc.chiudi(v.sessione, p, q) } }
        player.replaceCurrentItem(with: nil)
        video = nil
    }

    /// Da quando è fermo: dopo una pausa lunga si riprende qualche secondo prima.
    private var fermoAlle: Date?
    /// La preparazione sul PC è scaduta mentre era in pausa: si riapre quando si preme play, non da sola.
    private var scaduta: Double?
    @Published var anteprime: Anteprime?
    func richiediAnteprime() {
        guard !chiuso, !locale, video != nil else { return }
        let richiesta = richiestaAnteprime, c = cosa, pc = pc
        guard richiesta.inizia(ProcessInfo.processInfo.systemUptime) else { return }
        lavoroAnteprime = Task { [weak self] in
            let a = await pc.anteprime(c)
            let valida = richiesta.termina(ProcessInfo.processInfo.systemUptime, disponibile: a != nil)
            guard !Task.isCancelled, valida, let self, !self.chiuso, !self.locale, self.video != nil,
                  self.richiestaAnteprime === richiesta, self.cosa == c else { return }
            self.anteprime = a
        }
    }
    /// Fermo da tanto: schermo nero, anche se il blocco automatico dell'iPhone è spento.
    @Published var buio = false
    private var secondiFermo = 0

    /// Lo schermo resta acceso solo mentre il video va davvero. Si decide ogni secondo: un cambio perso non lo lascia acceso tutta la notte.
    private func veglia() {
        let serve = !chiuso && errore == nil && !inPausa
        if UIApplication.shared.isIdleTimerDisabled != serve { UIApplication.shared.isIdleTimerDisabled = serve }
        secondiFermo = serve ? 0 : secondiFermo + 1
        if secondiFermo == (domanda == nil ? 600 : 120) { buio = true }
    }
    func luce() { buio = false; secondiFermo = 0 }
    private func riparte() {
        luce()
        if let da = scaduta { scaduta = nil; return apri(da, audio) }
        let indietro = fermoAlle.map { Regole.indietro(Date().timeIntervalSince($0)) } ?? 0
        fermoAlle = nil
        if indietro > 0, iniziato, video?.tornaIndietro != false, pos > indietro { vai(pos - indietro) }
        player.playImmediately(atRate: velocita)
    }
    func pausa() { if player.timeControlStatus == .paused { riparte() } else { player.pause() } }
    func vai(_ s: Double) {
        let d = min(max(0, s), max(0, durata - 1))
        pos = d; conto = 0; mossoAlle = Date()
        tendina()
        player.seek(to: CMTime(seconds: d, preferredTimescale: 600), toleranceBefore: CMTime(seconds: 0.5, preferredTimescale: 600), toleranceAfter: CMTime(seconds: 0.5, preferredTimescale: 600))
        if !inPausa { player.playImmediately(atRate: velocita) }   // riparte con il primo pezzo, senza aspettarne altri
    }
    func passo(_ s: Int) { vai(pos + Double(s)) }
    func cambiaVelocita(_ v: Float) { velocita = v; if !inPausa { player.rate = v }; tendina() }
    func saltaOra() {
        Ascolto.qui.sveglio = true   // premuto a mano
        guard let s = salta else { return }
        salta = nil
        if Regole.allaFine(s, durata) { esci(fino: durata) } else { vai(s.fine) }
    }
    func annullaProssimo() { annullato = true; offreProssimo = false }
    /// Pressed by hand: whoever is watching is awake, the PC does not ask.
    func scegliProssimo() { Ascolto.qui.sveglio = true; prossimo() }
    func prossimo() {
        guard let p = video?.prossimo, case .episodio(let serie, _, _) = cosa else { return }
        let n = nome.replacingOccurrences(of: #"\s*·?\s*S\d+E\d+.*$"#, with: "", options: .regularExpression) + " · " + sigla(p.st, p.ep)
        let nuovo = Cosa.episodio(serie: serie, st: p.st, ep: p.ep)
        passaA(nuovo, n, Scarichi.qui.pronto(nuovo) == nil ? 0 : nil, fino: durata)   // lasciato ai titoli di coda è finito, anche se mancano minuti
    }
    /// Un altro video nello stesso player. [annota] falso: il punto di adesso non vale, chi guardava dormiva.
    func passaA(_ c: Cosa, _ n: String, _ da: Double?, fino: Double? = nil, annota: Bool = true) {
        if !annota { iniziato = false }
        lasciaSessione(fino: fino)
        iniziato = false; domanda = nil; dorme = nil; chiesto = false
        origine = nil; visione += 1
        nome = n; cosa = c; annullato = false; saltate = []; convertito = false; senzaHdr = false; compatibile = false; pos = 0; audio = nil; linguaAudio = nil; ridotta = 0; tentativi = 0; fermoDa = 0
        apri(da, nil)
    }
    /// Il flusso si è chiuso lontano dalla fine (PC riavviato, rete caduta): non è finito, si riprende da lì.
    private func interrotto() {
        // Captain Marvel and Loki on the owner's iPhone: «finished» half a second after opening, no error, nothing on the screen.
        if Regole.rifiutato(pos, partenza) {
            let i = player.currentItem, passati = i?.accessLog()?.events.last?.numberOfBytesTransferred ?? 0
            Registro.scrivi("video: finito appena aperto a \(Int(pos)) s su \(Int(durata)), " + (locale ? "sul telefono" : video?.sessione.isEmpty == true ? "diretto" : "preparato dal PC") + (senzaHdr ? ", senza HDR" : "") + (convertito ? ", convertito" : "")
                + ", durata letta \(Int(i?.duration.seconds.isFinite == true ? i!.duration.seconds : -1)), byte \(passati), errori \(i?.errorLog()?.events.suffix(3).map { "\($0.errorDomain) \($0.errorStatusCode)" } ?? [])")
            if unAltroModo() { return }
        }
        if locale || abs(pos - interrottoA) < 30 { interrottoA = -100; errore = tr("Il video si è interrotto. Riprova.", "The video stopped. Try again.") } else { interrottoA = pos; Registro.scrivi("video: flusso chiuso a \(Int(pos)) s su \(Int(durata)), lo riapro"); apri(pos, audio) }
    }
    /// Il punto da cui è partita l'ultima apertura.
    private var partenza = 0.0
    private var interrottoA = -100.0
    @objc nonisolated private func finito(_ n: Notification) {
        Task { @MainActor in guard (n.object as? AVPlayerItem) === player.currentItem else { return }; if Regole.interrotto(pos, durata) { return interrotto() }; pos = durata; if !haProssimo || annullato { esci(fino: durata) } else { offreProssimo = true } }
    }
    /// Chiudere. Finito un film, il PC può averne uno collegato da proporre.
    func esci(fino: Double? = nil) {
        guard case .film(let id) = cosa, iniziato, !locale, domanda == nil, Regole.finito(fino ?? pos, durata, video?.segmenti ?? []) else { return chiudi(fino: fino) }
        player.pause()
        lasciaSessione(fino: fino)
        iniziato = false; salta = nil; attesa = true
        Task {
            guard let d = try? await pc.filmDopo(id), !chiuso, !inRiquadro() else { return chiudi() }
            attesa = false
            domanda = Domanda(titolo: tr("Il prossimo da vedere", "Next to watch"), testo: d.titolo, si: tr("Guarda ora", "Watch now"),
                              fai: { [weak self] in self?.passaA(.film(d.id), d.titolo.components(separatedBy: " · ")[0], nil) }, no: tr("Chiudi", "Close"), altro: { [weak self] in self?.chiudi() })
        }
    }

    // ------------------------------------------------------------ ordini da altri dispositivi
    func videoOra() -> [String: Any]? { iniziato && !chiuso ? cosa.corpo.merging(["pos": pos, "durata": durata, "pausa": inPausa]) { a, _ in a } : nil }
    /// Dove si era addormentato, e gli episodi passati intanto.
    private var dorme: (cosa: Cosa, avanti: [J])?
    private var chiesto = false
    func ordine(_ o: J) {
        switch o.testo("ordine") {
        case "ferma": domanda = nil; chiudi()
        case "pausa": player.pause()
        case "riprendi": rispondi(sveglio: true); riparte()
        case "vai": if iniziato { vai(o.d["di"] == nil ? o.num("pos") : pos + o.num("di")) }   // "di" parte dal punto vero, "pos" dalla stima del PC
        case "sonno": sonno(o)
        default: break
        }
    }
    private func sonno(_ o: J) {
        guard iniziato else { return }
        let tipo = o.testo("tipo"), chiedi = tipo == "chiedi", segno = o.ogg("segno"), prima = segno.flatMap { Cosa($0) }
        dorme = prima.map { ($0, segno?.lista("avanti") ?? []) }; chiesto = true
        if !chiedi { player.pause(); inPausa = true; fermoAlle = fermoAlle ?? Date(); veglia() }
        var d = Domanda(titolo: tipo == "pausa" ? tr("Ti sei addormentato?", "Did you fall asleep?") : tr("Sei sveglio?", "Are you awake?"),
                        testo: tipo == "film" ? tr("Sei a \(o.intero("quarto") ?? 2)/4 del film: l'ho messo in pausa.", "You are at \(o.intero("quarto") ?? 2)/4 of the movie: I paused it.")
                            : chiedi ? tr("L'episodio è partito da solo. Se non rispondi, fra poco metto in pausa.", "The episode started by itself. If you do not answer I will pause soon.")
                            : tr("Ho messo in pausa e tengo il punto in cui eri arrivato.", "I paused and kept the point you had reached."),
                        si: chiedi ? tr("Sì, sto guardando", "Yes, I am watching") : prima != nil ? tr("Continua da qui", "Continue from here") : tr("Continua", "Continue"),
                        fai: { [weak self] in self?.rispondi(sveglio: true); if !chiedi { self?.riprendi() } })
        if let prima, let segno {
            let da = segno.num("posizione"), n = segno.testo("nome")
            d.no = tr("Torna a ", "Back to ") + (n.components(separatedBy: " · ").last ?? n) + " · " + orologio(da)
            d.altro = { [weak self] in self?.passaA(prima, n, da, annota: false) }
        }
        domanda = d
    }
    private func riprendi() { riparte() }
    /// Era sveglio: gli episodi passati intanto li ha visti davvero.
    private func rispondi(sveglio: Bool) {
        if let x = dorme {
            let pc = pc
            Task { for v in x.avanti { _ = try? await pc.chiedi("/api/visto", corpo: v.d.merging(["visto": true]) { _, b in b }) } }
        }
        dorme = nil; domanda = nil; chiesto = false
        Ascolto.qui.sveglio = sveglio; Ascolto.qui.novita()
    }

    /// Nel flusso preparato dal PC c'è una sola lingua: per cambiarla il video riparte dallo stesso punto.
    /// Nella copia sul telefono ci sono tutte, e si cambia al volo.
    func scegliAudio(_ t: Traccia) {
        guard t.indice != audio else { return }
        audio = t.indice; linguaAudio = t.lingua
        if locale { Task { await suona(t.indice) } } else { apri(pos, t.indice) }
    }
    private func suona(_ indice: Int?) async {
        guard let i = player.currentItem, let n = video?.audio.firstIndex(where: { $0.indice == indice }), let g = try? await i.asset.loadMediaSelectionGroup(for: .audible), n < g.options.count else { return }
        i.select(g.options[n], in: g)
    }
    /// La scelta fatta a mano: vale anche per gli episodi dopo.
    func scegliSottotitolo(_ indice: Int?) async {
        let lingua = indice.flatMap { n in video?.sottotitoli.first { $0.indice == n }?.lingua }
        if indice == nil { ricorda("sottotitoli", "") }
        else if let lingua, !lingua.isEmpty, lingua.lowercased() != "und" { ricorda("sottotitoli", lingua) }
        await mostraSottotitolo(indice)
    }
    private func mostraSottotitolo(_ indice: Int?) async {
        sottotitolo = indice; parole = []; scritta = ""
        let scelto = indice.flatMap { n in video?.sottotitoli.first { $0.indice == n } }
        if let u = scelto?.url, let t = await pc.sottotitolo(u), sottotitolo == indice { parole = battute(t) }
        guard let i = player.currentItem, let g = try? await i.asset.loadMediaSelectionGroup(for: .legible) else { return }
        let quale = scelto.flatMap { t -> AVMediaSelectionOption? in
            if t.url != nil { return nil }
            // Il PC scrive il numero della traccia davanti al nome; in un MP4 vale l'ordine.
            return g.options.first { $0.displayName.hasPrefix("\(t.indice):") } ?? video?.sottotitoli.filter { $0.url == nil }.firstIndex(of: t).flatMap { n in let l = Motore.scritte(g, video?.sottotitoli.filter { $0.url == nil }.count ?? 0); return n < l.count ? l[n] : nil }
        }
        i.select(quale, in: g)
    }
    /// iOS aggiunge da sé altre voci (i soli dialoghi stranieri di una traccia, i sottotitoli dentro il video): contandole si sceglierebbe la lingua sbagliata.
    static func scritte(_ g: AVMediaSelectionGroup, _ attese: Int) -> [AVMediaSelectionOption] {
        let vere = g.options.filter { $0.mediaType != .closedCaption && !$0.hasMediaCharacteristic(.containsOnlyForcedSubtitles) }
        return vere.count == attese ? vere : g.options
    }
    private func chiaveTracce(_ tipo: String) -> String {
        switch cosa { case .film(let id): return "tracce_\(tipo)_film_" + id; case .episodio(let s, _, _): return "tracce_\(tipo)_" + s }
    }
    private func chiaveFilm(_ tipo: String) -> String? {
        if tipo == "sottotitoli", case .film = cosa { return "preferenza_sottotitoli_film" }
        return nil
    }
    private func ricordata(_ tipo: String) -> String? {
        chiaveFilm(tipo).flatMap { UserDefaults.standard.string(forKey: $0) } ?? UserDefaults.standard.string(forKey: chiaveTracce(tipo))
    }
    private func ricorda(_ tipo: String, _ lingua: String) { UserDefaults.standard.set(lingua, forKey: chiaveFilm(tipo) ?? chiaveTracce(tipo)) }

    func chiudi(fino: Double? = nil) {
        guard !chiuso else { return }
        chiuso = true
        Tendina.qui.togli(self)
        apertura?.cancel(); giro?.cancel()
        lasciaSessione(fino: fino)
        if let o = orologioPlayer { player.removeTimeObserver(o) }
        osserva = []; domanda = nil
        fine = true
        if Ascolto.qui.motore === self { Ascolto.qui.motore = nil }
        Ascolto.qui.novita()
    }
}

/// Lo strato del video, con il riquadro di sistema.
struct Strato: UIViewRepresentable {
    final class Vista: UIView { override class var layerClass: AnyClass { AVPlayerLayer.self }; var strato: AVPlayerLayer { layer as! AVPlayerLayer } }
    let player: AVPlayer
    let riempi: AVLayerVideoGravity
    let pronto: (AVPictureInPictureController?) -> Void
    func makeUIView(context: Context) -> Vista {
        let v = Vista(); v.strato.player = player; v.backgroundColor = .black
        let p = AVPictureInPictureController.isPictureInPictureSupported() ? AVPictureInPictureController(playerLayer: v.strato) : nil
        p?.canStartPictureInPictureAutomaticallyFromInline = true
        DispatchQueue.main.async { pronto(p) }
        return v
    }
    func updateUIView(_ v: Vista, context: Context) { v.strato.videoGravity = riempi }
}

/// La fotocamera dello schermo e l'immagine, con le stesse regole di Android.
enum Fotocamera {
    /// Quanto spazio prende: di lato con il telefono in orizzontale, in alto con il telefono in piedi. Sotto i 40 punti non è una fotocamera.
    static func spazio(_ i: EdgeInsets, _ intero: CGSize) -> CGSize {
        let di = intero.width > intero.height ? CGSize(width: max(i.leading, i.trailing), height: 0) : CGSize(width: 0, height: i.top)
        return max(di.width, di.height) >= 40 ? di : .zero
    }
    /// Finisce sopra l'immagine? Se sta già nella fascia nera il video resta grande com'è.
    static func copre(_ formato: Int, _ video: CGSize, _ intero: CGSize, _ spazio: CGSize) -> Bool {
        if spazio == .zero { return false }
        if formato != 0 || video.width <= 0 || video.height <= 0 { return true }
        let a = video.width / video.height
        let lato = (intero.width - min(intero.width, intero.height * a)) / 2, sopra = (intero.height - min(intero.height, intero.width / a)) / 2
        return (spazio.width == 0 || spazio.width > lato) && (spazio.height == 0 || spazio.height > sopra)
    }
    @MainActor static var presente: Bool {
        guard UIDevice.current.userInterfaceIdiom == .phone else { return false }
        let i = UIApplication.shared.connectedScenes.compactMap { ($0 as? UIWindowScene)?.keyWindow?.safeAreaInsets }.first ?? .zero
        return max(i.left, i.right, i.top) >= 40
    }
}

struct SchermoPlayer: View {
    @EnvironmentObject var stato: Stato
    @StateObject private var m: Motore
    let primo: DaGuardare
    @State private var riquadro: AVPictureInPictureController?
    @AppStorage("player_formato") private var formato = 0
    @AppStorage("player_foro_fuori") private var foroFuori = true
    @State private var misura = CGSize.zero
    init(pc: Pc, primo: DaGuardare) { self.primo = primo; _m = StateObject(wrappedValue: Motore(pc, primo)) }
    var body: some View {
        ZStack {
            Color.black.ignoresSafeArea()
            GeometryReader { g in
                let i = g.safeAreaInsets, intero = CGSize(width: g.size.width + i.leading + i.trailing, height: g.size.height + i.top + i.bottom)
                let spazio = UIDevice.current.userInterfaceIdiom == .phone ? Fotocamera.spazio(i, intero) : .zero
                let via = foroFuori && Fotocamera.copre(formato, misura, intero, spazio) ? spazio : .zero   // lo stesso spazio dai due lati: resta al centro
                Strato(player: m.player, riempi: [.resizeAspect, .resizeAspectFill, .resize][min(2, max(0, formato))]) { p in riquadro = p; m.inRiquadro = { [weak p] in p?.isPictureInPictureActive == true } }
                    .frame(width: max(0, intero.width - 2 * via.width), height: max(0, intero.height - 2 * via.height))
                    .position(x: (g.size.width + i.trailing - i.leading) / 2, y: (g.size.height + i.bottom - i.top) / 2)
            }
            .onReceive(m.player.publisher(for: \.currentItem?.presentationSize)) { misura = $0 ?? .zero }
            if let a = m.annuncio {
                Text(a).font(.subheadline.weight(.semibold)).padding(.horizontal, 18).padding(.vertical, 12).background(Capsule().fill(.black.opacity(0.75))).foregroundColor(.white)
                    .frame(maxHeight: .infinity, alignment: .top).padding(.top, 60).allowsHitTesting(false)
            }
            if !m.scritta.isEmpty {
                Text(m.scritta).font(.system(size: 21 * Motore.misureSub[min(2, max(0, m.misuraSub))], weight: .semibold)).multilineTextAlignment(.center).foregroundColor(.white).shadow(color: .black, radius: 2).shadow(color: .black, radius: 3)
                    .frame(maxHeight: .infinity, alignment: .bottom).padding(.bottom, 26).padding(.horizontal, 60).allowsHitTesting(false)
            }
            Comandi(m: m, formato: $formato, pip: riquadro.map { p in { p.isPictureInPictureActive ? p.stopPictureInPicture() : p.startPictureInPicture() } })
        }
        .overlay { if m.buio { Color.black.ignoresSafeArea().contentShape(Rectangle()).onTapGesture { m.luce() }.accessibilityLabel(tr("Schermo spento: tocca per riaccendere", "Screen off: tap to turn it on")).accessibilityAddTraits(.isButton) } }
        .statusBarHidden().persistentSystemOverlays(.hidden)
        .onAppear {
            Delegato.gira(UserDefaults.standard.object(forKey: "player_orizzontale") as? Bool ?? true ? .landscape : .allButUpsideDown)
            UIApplication.shared.isIdleTimerDisabled = true
            m.avvia(primo.da)
        }
        .onReceive(NotificationCenter.default.publisher(for: UIApplication.didEnterBackgroundNotification)) { _ in m.salvaOra() }
        .onDisappear { UIApplication.shared.isIdleTimerDisabled = false; m.chiudi(); Delegato.gira(UIDevice.current.userInterfaceIdiom == .pad ? .all : .allButUpsideDown); stato.rileggi() }
        .onChange(of: m.fine) { if $0 { stato.guarda = nil } }
    }
}

/// La stessa disposizione delle altre app: tre tasti al centro, la barra sottile e sotto i comandi con il loro nome.
/// Separate overlay lanes in the logical safe-area size. No layout reads enter the playback path.
struct DisposizionePlayer {
    let misura: CGSize
    var laterale: Bool { misura.width >= 520 && misura.width > misura.height }
    var lato: CGFloat { max(0, (misura.width - 278) / 2 - 24) }
    var spazioCentro: CGFloat { laterale ? 22 : min(60, max(10, (misura.width - 250) / 2)) }
    var anteprimaLargo: CGFloat { min(200, laterale ? lato : max(0, misura.width - 44)) }
    var anteprimaAlto: CGFloat { min(104, max(0, laterale ? misura.height - 176 : misura.height / 2 - 190)) }
    func altezzaOfferte(_ visibili: Bool) -> CGFloat {
        max(48, laterale ? misura.height - 192 : misura.height / 2 - 48 - (visibili ? 118 : 28))
    }
    var centroOfferte: CGFloat { laterale ? -12 : 0 } // keep the bottom control reserve, reclaim safe space above
    var larghezzaOfferte: CGFloat { min(330, laterale ? lato : max(0, misura.width - 52)) }
    var inizioProssimo: CGFloat { 64 } // below the title and close/PiP buttons
    var larghezzaProssimo: CGFloat { min(330, laterale ? lato : max(0, misura.width * 0.6 - 10)) }
    var altezzaProssimo: CGFloat {
        max(48, laterale ? misura.height - inizioProssimo - 108 : misura.height / 2 - 84 - inizioProssimo - 8)
    }
    var anteprimaConProssimo: CGFloat {
        laterale ? anteprimaLargo : min(anteprimaLargo, max(0, misura.width - larghezzaProssimo - 26 - 20 - 12))
    }
    var centroCaricamento: CGFloat { -64 }
}

/// A compact card keeps both actions inside the short landscape lane.
struct SchedaProssimo: View {
    let titolo: String, dettaglio: String
    let ridotta: Bool
    let annulla: () -> Void, guarda: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: ridotta ? 6 : 10) {
            VStack(alignment: .leading, spacing: 2) {
                Text(titolo).font(ridotta ? .system(size: 14, weight: .semibold) : .subheadline.weight(.semibold))
                    .lineLimit(1).minimumScaleFactor(0.7)
                Text(dettaglio).font(ridotta ? .system(size: 12, weight: .semibold) : .caption.weight(.semibold))
                    .lineLimit(1).minimumScaleFactor(0.7)
            }.frame(maxWidth: .infinity, alignment: .leading)
            HStack(spacing: ridotta ? 4 : 8) {
                azioneCompatta(tr("Annulla", "Cancel"), principale: false, annulla)
                azioneCompatta(tr("Guarda ora", "Watch now"), principale: true, guarda)
            }
        }.padding(ridotta ? 8 : 14).frame(maxWidth: 330, alignment: .leading)
            .background(RoundedRectangle(cornerRadius: 16).fill(Colori.pannello.opacity(0.96)))
    }

    private func azioneCompatta(_ nome: String, principale: Bool, _ azione: @escaping () -> Void) -> some View {
        Button(action: azione) {
            Text(nome).font(.system(size: 14, weight: .semibold)).lineLimit(2).minimumScaleFactor(0.75)
                .multilineTextAlignment(.center).padding(.horizontal, 2)
                .frame(maxWidth: .infinity, minHeight: 44)
                .foregroundColor(principale ? .black : .white)
                .background(Capsule().fill(principale ? Color.white : Color.white.opacity(0.15)))
                .contentShape(Rectangle())
        }.buttonStyle(.plain).accessibilityLabel(nome)
    }
}

struct Comandi: View {
    enum Foglio { case tracce, opzioni }
    @ObservedObject var m: Motore
    @Binding var formato: Int
    @AppStorage("player_foro_fuori") private var foroFuori = true
    let pip: (() -> Void)?
    @State var visibili = true
    @State var bloccato = false
    @State var foglio: Foglio?
    @State private var trascina: Double?
    @State private var ultimo = Date()

    var body: some View {
        GeometryReader { g in
            let nomi = g.size.width >= 560
            let layout = DisposizionePlayer(misura: g.size)
            let prossimo = m.offreProssimo && m.video?.prossimo != nil
            let largoAnteprima = prossimo ? layout.anteprimaConProssimo : layout.anteprimaLargo
            ZStack {
                Color.black.opacity(visibili && !bloccato ? 0.3 : 0.001).ignoresSafeArea()
                    .onTapGesture { if foglio != nil { foglio = nil } else { visibili.toggle(); ultimo = Date() } }
                    .accessibilityLabel(tr("Video", "Video")).accessibilityAddTraits(.isButton)
                if bloccato {
                    if visibili { VStack { Spacer(); Button { bloccato = false; ultimo = Date() } label: { Label(tr("Sblocca", "Unlock"), systemImage: "lock.open").padding(18) }.background(Capsule().fill(.black.opacity(0.6))) }.padding(30) }
                } else {
                    if visibili, m.errore == nil, m.domanda == nil { principali(nomi, layout).transition(.opacity) }
                    if m.attesa, m.errore == nil {
                        ProgressView().controlSize(.large).tint(Colori.accento)
                            .offset(y: visibili && m.domanda == nil ? layout.centroCaricamento : 0)
                            .allowsHitTesting(false)
                    }
                    if visibili, foglio == nil, m.errore == nil, m.domanda == nil, let t = trascina, let a = m.anteprime,
                       layout.anteprimaAlto >= 24, largoAnteprima >= 40 {
                        immagine(a, t, largo: largoAnteprima, alto: layout.anteprimaAlto)
                            .padding(.leading, layout.laterale || prossimo ? 20 : 0)
                            .padding(.top, layout.laterale ? 0 : 80)
                            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: layout.laterale ? .leading : (prossimo ? .topLeading : .top))
                            .allowsHitTesting(false)
                    }
                    if m.errore == nil, m.domanda == nil, m.salta != nil || prossimo {
                        ViewThatFits(in: .vertical) {
                            offerte(ridotta: false).fixedSize(horizontal: false, vertical: true)
                            offerte(ridotta: true).fixedSize(horizontal: false, vertical: true)
                            ScrollView { offerte(ridotta: true) }
                        }.frame(width: prossimo ? layout.larghezzaProssimo : layout.larghezzaOfferte)
                            .frame(maxHeight: prossimo ? layout.altezzaProssimo : layout.altezzaOfferte(visibili))
                            .padding(.trailing, layout.laterale ? 20 : 26)
                            .padding(.top, prossimo ? layout.inizioProssimo : 0)
                            .padding(.bottom, prossimo || layout.laterale ? 0 : (visibili ? 118 : 28))
                            .offset(y: prossimo ? 0 : layout.centroOfferte)
                            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: prossimo ? .topTrailing : (layout.laterale ? .trailing : .bottomTrailing))
                    }
                    if let f = foglio { pannello(f).frame(width: min(400, g.size.width * 0.9)).frame(maxWidth: .infinity, alignment: .trailing).transition(.move(edge: .trailing)) }
                    if let e = m.errore {
                        VStack(spacing: 18) {
                            Text(e).multilineTextAlignment(.center)
                            HStack { Button(tr("Riprova", "Retry")) { m.riprova() }.buttonStyle(Pieno()); Button(tr("Chiudi", "Close")) { m.chiudi() }.buttonStyle(Pieno(principale: false)) }.frame(maxWidth: 360)
                            if m.puoProvareCompatibile {
                                Button(tr("Prova formato compatibile", "Try compatible format")) { m.riprovaCompatibile() }.buttonStyle(Pieno(principale: false)).frame(maxWidth: 360)
                            }
                        }
                            .padding(30).frame(maxWidth: .infinity, maxHeight: .infinity).background(Color.black.opacity(0.85).ignoresSafeArea())
                    }
                }
                if let d = m.domanda, m.errore == nil {
                    VStack(spacing: 14) {
                        Text(d.titolo).font(.title2.weight(.bold)).accessibilityAddTraits(.isHeader)
                        Text(d.testo).multilineTextAlignment(.center).foregroundColor(Colori.tenue).fixedSize(horizontal: false, vertical: true)
                        Button(d.si, action: tocco { m.domanda = nil; d.fai() }).buttonStyle(Pieno())
                        if let n = d.no { Button(n, action: tocco { m.domanda = nil; d.altro() }).buttonStyle(Pieno(principale: false)) }
                    }.padding(24).frame(maxWidth: 400).background(RoundedRectangle(cornerRadius: 22).fill(Colori.pannello)).padding(20)
                        .frame(maxWidth: .infinity, maxHeight: .infinity).background(Color.black.opacity(0.6).ignoresSafeArea())
                }
            }.animation(.easeOut(duration: 0.2), value: visibili)
        }
        .foregroundColor(.white)
        .task(id: ultimo) {   // in pausa, con un foglio aperto o mentre si trascina si riprova: un'occasione sola li lasciava lì per sempre
            while visibili {
                try? await Task.sleep(nanoseconds: 4_000_000_000)
                if Task.isCancelled { return }
                if !m.inPausa, foglio == nil, trascina == nil { visibili = false }
            }
        }
    }

    private func tocco(_ f: @escaping () -> Void) -> () -> Void { { ultimo = Date(); f() } }

    private func principali(_ nomi: Bool, _ layout: DisposizionePlayer) -> some View {
        ZStack {
            VStack {
                LinearGradient(colors: [.black.opacity(0.75), .clear], startPoint: .top, endPoint: .bottom).frame(height: 110)
                Spacer()
                LinearGradient(colors: [.clear, .black.opacity(0.8)], startPoint: .top, endPoint: .bottom).frame(height: 190)
            }.ignoresSafeArea().allowsHitTesting(false)
            HStack(spacing: layout.spazioCentro) {
                grande("gobackward.\(numero)", 34, tr("Indietro di \(salto) secondi", "Back \(salto) seconds")) { m.passo(-salto) }
                grande(m.inPausa ? "play.fill" : "pause.fill", 50, m.inPausa ? tr("Riprendi il video", "Resume") : tr("Pausa", "Pause")) { m.pausa() }
                grande("goforward.\(numero)", 34, tr("Avanti di \(salto) secondi", "Forward \(salto) seconds")) { m.passo(salto) }
            }
            VStack(spacing: 0) {
                HStack(alignment: .top, spacing: 4) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(m.nome).font(.headline).lineLimit(1).accessibilityAddTraits(.isHeader)
                        if m.durata > 0 { Text(tr("Finisce alle ", "Ends at ") + Date(timeIntervalSinceNow: (m.durata - m.pos) / Double(m.velocita)).formatted(date: .omitted, time: .shortened)).font(.footnote).opacity(0.75) }
                    }.padding(.top, 8)
                    Spacer()
                    if let p = pip { comando("pip.enter", tr("Riquadro", "Mini window"), false, p) }
                    comando("xmark", tr("Chiudi il video", "Close the video"), false) { m.esci() }
                }
                Spacer()
                barra
                HStack {
                    Spacer(minLength: 0)
                    comando("lock", tr("Blocca", "Lock"), nomi) { bloccato = true }
                    Spacer(minLength: 0)
                    comando("captions.bubble", tr("Audio e sottotitoli", "Audio and subtitles"), nomi) { foglio = foglio == .tracce ? nil : .tracce }
                    Spacer(minLength: 0)
                    comando("gearshape", tr("Impostazioni", "Settings"), nomi) { foglio = foglio == .opzioni ? nil : .opzioni }
                    if m.haProssimo { Spacer(minLength: 0); comando("forward.end.fill", tr("Prossimo episodio", "Next episode"), nomi) { m.scegliProssimo() } }
                    Spacer(minLength: 0)
                }
            }.padding(.horizontal, 22).padding(.vertical, 8)
        }
    }
    private var salto: Int { m.video?.salto ?? 10 }
    private var numero: Int { [5, 10, 15, 30, 45, 60].contains(salto) ? salto : 10 }

    private func grande(_ icona: String, _ lato: CGFloat, _ nome: String, _ f: @escaping () -> Void) -> some View {
        Button(action: tocco(f)) { Image(systemName: icona).font(.system(size: lato)).frame(width: 78, height: 78).contentShape(Rectangle()).shadow(radius: 4) }.buttonStyle(.plain).accessibilityLabel(nome)
    }
    private func comando(_ icona: String, _ nome: String, _ scritta: Bool, _ f: @escaping () -> Void) -> some View {
        Button(action: tocco(f)) {
            HStack(spacing: 9) { Image(systemName: icona).font(.system(size: 19)); if scritta { Text(nome).font(.system(size: 14, weight: .semibold)).lineLimit(1).fixedSize() } }.frame(minWidth: 48, minHeight: 48).contentShape(Rectangle())
        }.buttonStyle(.plain).accessibilityLabel(nome)
    }
    /// L'immagine del punto in cui si lascerebbe il dito.
    @ViewBuilder private func immagine(_ a: Anteprime, _ secondi: Double, largo: CGFloat, alto: CGFloat) -> some View {
        let p = a.punto(secondi)
        let scala = min(1, largo / CGFloat(max(1, a.largo)), alto / CGFloat(max(1, a.alto)))
        VStack(spacing: 4) {
            RitaglioAnteprima(percorso: a.url + "\(p.foglio)", parte: CGRect(x: p.x, y: p.y, width: a.largo, height: a.alto)).frame(width: CGFloat(a.largo) * scala, height: CGFloat(a.alto) * scala).background(Colori.pannello).clipShape(RoundedRectangle(cornerRadius: 10))
            Text(orologio(secondi)).font(.subheadline.weight(.bold).monospacedDigit())
        }.shadow(radius: 6)
    }
    private var barra: some View {
        HStack(spacing: 12) {
            Text(orologio(trascina ?? m.pos)).font(.footnote.monospacedDigit())
            GeometryReader { g in
                let q = m.durata > 0 ? min(1, max(0, (trascina ?? m.pos) / m.durata)) : 0
                ZStack(alignment: .leading) {
                    Capsule().fill(.white.opacity(0.3)).frame(height: 6)
                    Capsule().fill(Colori.accento).frame(width: g.size.width * q, height: 6)
                    Capsule().fill(Colori.accento).frame(width: 4, height: 18).offset(x: g.size.width * q - 2)
                }.frame(maxHeight: .infinity).contentShape(Rectangle())
                .gesture(DragGesture(minimumDistance: 0).onChanged { x in ultimo = Date(); trascina = min(1, max(0, x.location.x / g.size.width)) * m.durata; if m.anteprime == nil { m.richiediAnteprime() } }.onEnded { _ in if let t = trascina { m.vai(t) }; trascina = nil; ultimo = Date() })
            }.frame(height: 40)
            Text(orologio(m.durata)).font(.footnote.monospacedDigit()).foregroundColor(Colori.tenue)
        }
        .accessibilityElement(children: .ignore).accessibilityLabel(tr("Posizione nel video", "Position in the video")).accessibilityValue(orologio(m.pos))
        .accessibilityAdjustableAction { m.passo($0 == .increment ? salto : -salto) }
    }

    @ViewBuilder private func offerte(ridotta: Bool) -> some View {
        VStack(alignment: .trailing, spacing: ridotta ? 4 : 12) {
            if m.offreProssimo, let p = m.video?.prossimo {
                let dettaglio = sigla(p.st, p.ep) + (m.conto > 0 ? tr(" · parte fra ", " · starts in ") + "\(max(1, (m.video?.prossimoDopo ?? 10) - m.conto + 1)) s" : "") + ((m.video?.saltati ?? 0) > 0 ? tr(" · ne mancano \(m.video!.saltati) prima", " · \(m.video!.saltati) missing before it") : "")
                SchedaProssimo(titolo: tr("Prossimo episodio", "Next episode"), dettaglio: dettaglio,
                               ridotta: ridotta, annulla: m.annullaProssimo, guarda: m.scegliProssimo)
            }
            if let s = m.salta {
                Button(action: tocco(m.saltaOra)) { Label(s.tipo == "sigla" ? tr("Salta sigla", "Skip intro") : s.tipo == "coda" ? tr("Salta titoli di coda", "Skip credits") : tr("Salta riassunto", "Skip recap"), systemImage: "forward.end.fill") }.buttonStyle(Pieno(stretto: true))
            }
        }.frame(maxWidth: .infinity, alignment: .trailing)
    }

    /// The file as it is, with its real size: «Massima (4K, file originale)».
    private var massima: String {
        let misura = m.video?.misuraFile ?? ""
        let m = misura.isEmpty ? "" : misura + ", "
        return tr("Massima (\(m)file originale)", "Maximum (\(m)original file)")
    }
    private func pannello(_ f: Foglio) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 2) {
                if f == .tracce {
                    titolo(tr("Lingua dell'audio", "Audio language"))
                    let a = m.video?.audio ?? []
                    ForEach(a) { t in voce(t.nome, m.audio == t.indice) { m.scegliAudio(t) } }
                    if a.count < 2 { nota(tr("Questo video ha una sola lingua.", "This video has only one language.")) }
                    titolo(tr("Sottotitoli", "Subtitles"))
                    let s = m.video?.sottotitoli ?? []
                    if s.isEmpty { nota(tr("Questo video non ha sottotitoli.", "This video has no subtitles.")) } else {
                        voce(tr("Disattivati", "Off"), m.sottotitolo == nil) { Task { await m.scegliSottotitolo(nil) } }
                        ForEach(s) { t in voce(t.nome + (t.forzati ? tr(" · Forzati", " · Forced") : ""), m.sottotitolo == t.indice) { Task { await m.scegliSottotitolo(t.indice) } } }
                    }
                    if m.sottotitolo != nil {
                        titolo(tr("Grandezza", "Size"))
                        HStack(spacing: 8) { ForEach(Array([tr("Piccoli", "Small"), tr("Normali", "Normal"), tr("Grandi", "Large")].enumerated()), id: \.offset) { n, x in Pastiglia(testo: x, attiva: m.misuraSub == n, premi: tocco { m.cambiaMisuraSub(n) }) } }.padding(.horizontal, 22).padding(.vertical, 6)
                        if m.puoSpostareSub {
                            titolo(tr("Fuori tempo?", "Out of sync?"))
                            HStack(spacing: 8) {
                                Pastiglia(testo: tr("Prima", "Earlier"), attiva: false, premi: tocco { m.spostaSub(-0.5) }); Pastiglia(testo: tr("Dopo", "Later"), attiva: false, premi: tocco { m.spostaSub(0.5) })
                                if m.scartoSub != 0 { Text((m.scartoSub > 0 ? "+" : "−") + abs(m.scartoSub).formatted() + " s").font(.subheadline.weight(.bold)).monospacedDigit() }
                            }.padding(.horizontal, 22).padding(.vertical, 6)
                        }
                    }
                } else {
                    titolo(tr("Immagine", "Picture"))
                    ForEach(Array([tr("Originale", "Original"), tr("Riempi, tagliando i bordi", "Fill, cropping the edges"), tr("Allunga a tutto schermo", "Stretch to full screen")].enumerated()), id: \.offset) { n, x in voce(x, formato == n) { formato = n } }
                    if Fotocamera.presente { voce(tr("Lascia fuori la fotocamera", "Keep the camera out of the picture"), foroFuori) { foroFuori.toggle() } }
                    if !m.locale {
                        titolo(tr("Qualità", "Quality"))
                        ForEach([("auto", tr("Automatica (segue la rete)", "Automatic (follows the network)")), ("originale", massima), ("12", tr("Alta (1080p)", "High (1080p)")), ("5", tr("Media (720p)", "Medium (720p)")), ("2", tr("Bassa (480p)", "Low (480p)"))], id: \.0) { v, n in voce(n, m.qualita == v) { m.cambiaQualita(v) } }
                        if let b = m.video?.banda, b > 0 { nota(tr("Adesso \(b.formatted()) Mbit/s, quelli che regge la rete.", "Now \(b.formatted()) Mbit/s, what the network can take.")) }
                    }
                    titolo(tr("Velocità", "Speed"))
                    ForEach([Float(0.75), 1, 1.25, 1.5, 2], id: \.self) { v in voce(v == 1 ? tr("Normale", "Normal") : "\(v.formatted())×", m.velocita == v) { m.cambiaVelocita(v) } }
                }
            }.padding(.vertical, 18)
        }.background(Colori.pannello.opacity(0.97).ignoresSafeArea())
    }
    private func titolo(_ t: String) -> some View { Text(t.uppercased()).font(.caption.weight(.bold)).foregroundColor(Colori.accento).padding(.horizontal, 22).padding(.top, 14).accessibilityAddTraits(.isHeader) }
    private func nota(_ t: String) -> some View { Text(t).font(.subheadline).foregroundColor(Colori.debole).padding(.horizontal, 22).padding(.vertical, 10) }
    private func voce(_ t: String, _ si: Bool, _ f: @escaping () -> Void) -> some View {
        Button(action: tocco(f)) { HStack { Text(t).fontWeight(si ? .bold : .regular).foregroundColor(si ? .white : Colori.tenue); Spacer(); if si { Image(systemName: "checkmark").foregroundColor(Colori.accento) } }.frame(minHeight: 48).padding(.horizontal, 22).contentShape(Rectangle()) }
            .buttonStyle(.plain).accessibilityAddTraits(si ? .isSelected : [])
    }
}

/// Un pezzo del foglio di immagini preparato dal PC.
struct RitaglioAnteprima: View {
    @EnvironmentObject var stato: Stato
    let percorso: String
    let parte: CGRect
    @State private var foglio: UIImage?
    @State private var quale = ""
    var body: some View {
        Group {
            if quale == percorso, let c = foglio?.cgImage?.cropping(to: parte) { Image(decorative: c, scale: 1).resizable().scaledToFill() } else { Color.clear }
        }.task(id: percorso) { if let pc = stato.pc, let i = await Immagini.qui.leggi(percorso, pc) { foglio = i; quale = percorso } }
    }
}
