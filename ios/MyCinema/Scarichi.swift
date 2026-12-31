import SwiftUI

/// Un video tenuto sul telefono. [posizione] e [visto] sono gli ultimi conosciuti, di qui o di un altro dispositivo.
struct Scaricato: Codable, Identifiable, Equatable {
    enum Fase: String, Codable { case coda, preparo, corso, pronto, fallito, pausa }
    let cosa: Cosa
    let titolo, sotto: String
    let poster: String?
    let file: String
    var fase = Fase.coda
    var byte: Int64 = 0, totale: Int64 = 0
    /// Quanto manca al PC per preparare il file, da 0 a 1.
    var frazione = 0.0
    var durata = 0.0, posizione = 0.0, quando = 0.0
    var visto = false, automatico = false
    var segmenti: [Segmento] = []
    var audio: [Traccia] = [], sottotitoli: [Traccia] = []
    var errore = ""
    /// Copia adattata a uno schermo largo così; nil: il file com'è.
    var largo: Int?
    /// The scope in which it was downloaded (see Ambiti): what is watched offline belongs there. Optional: the lists of earlier versions are still read.
    var ambito: String?
    /// Si voleva la copia leggera, ma per questo video il PC non la fa.
    var comera: Bool?
    var id: Cosa { cosa }
    /// Ancora da finire: si può annullare.
    var aperto: Bool { fase != .pronto && fase != .fallito }
    var pct: Int { fase == .preparo ? Int(frazione * 100) : totale > 0 ? min(100, Int(byte * 100 / totale)) : 0 }
}

enum EliminaVisti: String, CaseIterable { case mai, automatici, tutti
    var testo: String { switch self { case .mai: return tr("Mai", "Never"); case .automatici: return tr("Solo quelli scaricati da soli", "Only automatic ones"); case .tutti: return tr("Tutti", "All") } }
}

/// Le regole degli scaricamenti, le stesse di Android.
enum RegoleScarichi {
    /// «Mancano 4 min»; vuoto finché non si sa.
    static func tempo(_ s: Scaricato, _ velocita: Double) -> String {
        guard s.fase == .corso, velocita > 0, s.totale > s.byte else { return "" }
        let m = Int(Double(s.totale - s.byte) / velocita / 60)
        return m < 1 ? tr("meno di un minuto", "less than a minute left") : m < 60 ? tr("Mancano \(m) min", "\(m) min left") : tr("Mancano \(m / 60) h \(m % 60) min", "\(m / 60) h \(m % 60) min left")
    }
    /// I video pronti: più episodi della stessa serie stanno insieme, il resto da solo. Resta l'ordine in cui sono arrivati.
    static func gruppi(_ elenco: [Scaricato]) -> [[Scaricato]] {
        var ordine: [String] = [], g: [String: [Scaricato]] = [:]
        for s in elenco where s.fase == .pronto {
            let k: String
            switch s.cosa { case .film(let id): k = "film/" + id; case .episodio(let id, _, _): k = "serie/" + id }
            if g[k] == nil { ordine.append(k) }
            g[k, default: []].append(s)
        }
        func posto(_ s: Scaricato) -> (Int, Int) { if case .episodio(_, let st, let ep) = s.cosa { return (st, ep) }; return (0, 0) }
        return ordine.map { k in g[k]!.sorted { posto($0) < posto($1) } }
    }
    /// Quelli scelti a mano aspettano mezza giornata: il finale si può voler rivedere.
    static func visti(_ presenti: [Scaricato], _ scelta: EliminaVisti, _ adesso: Double, inAttesa: Set<Cosa> = []) -> [Scaricato] {
        presenti.filter { s in
            guard s.visto, s.fase == .pronto, !inAttesa.contains(s.cosa) else { return false }
            switch scelta { case .mai: return false; case .automatici: return s.automatico; case .tutti: return s.automatico || adesso - s.quando > 12 * 3600 }
        }
    }
    /// Da dove si è arrivati alla fine della stagione aperta; vuoto se il prossimo da vedere è in un'altra stagione.
    static func daQui(_ s: SchedaSerie, _ stagione: Stagione) -> [Episodio] {
        guard let d = s.daVedere, let da = stagione.episodi.firstIndex(where: { $0.st == d.stFile && $0.ep == d.epFile }) else { return [] }
        return stagione.episodi[da...].filter { $0.hai && !$0.arrivo }
    }
    /// Per una serie seguita: gli episodi da avere pronti e quelli già visti da togliere (solo se li ha scaricati l'app).
    static func prossimi(_ s: SchedaSerie, _ quanti: Int, _ presenti: [Scaricato], inAttesa: Set<Cosa> = [], elimina: EliminaVisti = .automatici, rifiutati: Set<Cosa> = []) -> (nuovi: [Episodio], vecchi: [Scaricato]) {
        func cosa(_ e: Episodio) -> Cosa { .episodio(serie: s.base.id, st: e.st, ep: e.ep) }
        let ordine = s.stagioni.filter { $0.n > 0 }.flatMap(\.episodi), visti = Set(ordine.filter(\.visto).map(cosa))
        let miei = presenti.filter { if case .episodio(let x, _, _) = $0.cosa { return x == s.base.id }; return false }
        let da = s.daVedere.flatMap { d in ordine.firstIndex { $0.st == d.stFile && $0.ep == d.epFile } }
        let voluti = da.map { Array(ordine[$0...].filter { $0.hai && !$0.visto }.prefix(quanti)) } ?? []
        let gia = Set(miei.map(\.cosa))
        return (voluti.filter { !gia.contains(cosa($0)) && !rifiutati.contains(cosa($0)) }, miei.filter { elimina != .mai && $0.automatico && !inAttesa.contains($0.cosa) && (visti.contains($0.cosa) || $0.visto) })
    }
}

/// I video sul telefono. Li scarica iOS, anche con l'app chiusa, e riprendono dopo un'interruzione; il PC prima li prepara.
@MainActor final class Scarichi: NSObject, ObservableObject {
    static let qui = Scarichi(FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("video"), rete: "it.mycinema.scarichi")
    /// Adattare un film lungo può richiedere al PC più di un'ora.
    static let attesa: TimeInterval = 8 * 3600
    static let riserva: Int64 = 1_500_000_000
    @Published private(set) var elenco: [Scaricato] = []
    /// Serie di cui tenere pronti i prossimi episodi: id → quanti.
    @Published private(set) var seguite: [String: Int]
    /// Cancellati a mano: «tieni pronti i prossimi» non li riscarica.
    private(set) var rifiutati: Set<Cosa> = [] { didSet { UserDefaults.standard.set(try? JSONEncoder().encode(rifiutati), forKey: "scarica_rifiutati") } }
    let cartella: URL
    private var registro: URL { cartella.appendingPathComponent("elenco.json") }
    private var rete: URLSession!
    /// Riserva: se iOS rifiuta subito lo scaricamento in sottofondo, si scarica con l'app aperta.
    private lazy var vicina: URLSession = {
        let c = URLSessionConfiguration.default
        c.httpMaximumConnectionsPerHost = 1; c.httpShouldSetCookies = false; c.httpCookieAcceptPolicy = .never; c.urlCache = nil
        c.timeoutIntervalForRequest = Scarichi.attesa
        return URLSession(configuration: c, delegate: self, delegateQueue: .main)
    }()
    /// iOS vuole sapere quando si è finito di ascoltare ciò che è successo ad app chiusa.
    var finitoInSottofondo: (() -> Void)?
    private var salvato = Date.distantPast
    /// Byte al secondo di quello che sta arrivando; 0 se non si sa.
    @Published private(set) var velocita = 0.0
    private var misura: (file: String, byte: Int64, quando: Date)?
    /// Fermati da qui (pausa, precedenza): la loro interruzione non è un errore.
    private var fermati: Set<String> = []
    private nonisolated static func segno(_ s: URLSession, _ t: URLSessionTask) -> String { (s.configuration.identifier ?? "vicina") + "/\(t.taskIdentifier)" }
    private var segue: Task<Void, Never>?

    @AppStorage("scarica_solo_wifi") var soloWifi = true
    @AppStorage("elimina_visti") var elimina = EliminaVisti.automatici
    @AppStorage("scarica_limite_gb") var limiteGb = 0

    /// [rete] vuoto: niente rete, solo l'elenco (prove).
    init(_ cartella: URL, rete nome: String) {
        self.cartella = cartella
        seguite = (UserDefaults.standard.dictionary(forKey: "serie_pronte") as? [String: Int]) ?? [:]
        rifiutati = UserDefaults.standard.data(forKey: "scarica_rifiutati").flatMap { try? JSONDecoder().decode(Set<Cosa>.self, from: $0) } ?? []
        super.init()
        try? FileManager.default.createDirectory(at: cartella, withIntermediateDirectories: true)
        var u = cartella, v = URLResourceValues(); v.isExcludedFromBackup = true
        try? u.setResourceValues(v)   // sono copie: non riempiono iCloud
        elenco = (try? JSONDecoder().decode([Scaricato].self, from: Data(contentsOf: registro))) ?? []
        guard !nome.isEmpty else { return }
        let c = URLSessionConfiguration.background(withIdentifier: nome)
        c.sessionSendsLaunchEvents = true; c.isDiscretionary = false; c.httpMaximumConnectionsPerHost = 1   // uno alla volta: il PC li prepara in fila
        c.httpShouldSetCookies = false; c.httpCookieAcceptPolicy = .never; c.urlCache = nil
        c.timeoutIntervalForRequest = Scarichi.attesa      // il PC risponde quando il file è pronto
        c.timeoutIntervalForResource = 7 * 24 * 3600
        rete = URLSession(configuration: c, delegate: self, delegateQueue: .main)
        rete.getAllTasks { [weak self] t in
            let vivi = Set(t.compactMap(\.taskDescription))
            Task { @MainActor in self?.perduti(vivi) }
        }
    }

    // ------------------------------------------------------------ che cosa c'è
    func di(_ c: Cosa) -> Scaricato? { elenco.first { $0.cosa == c } }
    func url(_ s: Scaricato) -> URL { cartella.appendingPathComponent(s.file) }
    func pronto(_ c: Cosa) -> Scaricato? { di(c).flatMap { $0.fase == .pronto && FileManager.default.fileExists(atPath: url($0).path) ? $0 : nil } }
    var occupati: Int64 { elenco.reduce(0) { $0 + max($1.byte, $1.totale) } }
    var libero: Int64 { (try? cartella.resourceValues(forKeys: [.volumeAvailableCapacityForImportantUsageKey]))?.volumeAvailableCapacityForImportantUsage ?? 0 }
    var pieno: Bool { limiteGb > 0 && occupati >= Int64(limiteGb) * 1_000_000_000 }
    /// L'episodio dopo, se è sul telefono anche lui.
    func dopo(_ s: Scaricato) -> (st: Int, ep: Int)? {
        guard case .episodio(let serie, let st, let ep) = s.cosa else { return nil }
        return elenco.compactMap { x -> (st: Int, ep: Int)? in
            guard x.fase == .pronto, case .episodio(serie, let a, let b) = x.cosa, a == st && b == ep + 1 || a == st + 1 && b == 1 else { return nil }
            return (a, b)
        }.min { ($0.st, $0.ep) < ($1.st, $1.ep) }
    }

    // ------------------------------------------------------------ scaricare
    /// Il lato lungo dello schermo, in punti veri.
    static var schermo: Int { Int(max(UIScreen.main.nativeBounds.width, UIScreen.main.nativeBounds.height)) }
    /// L'ultima scelta fatta: vale per la stagione intera e per gli episodi che si scaricano da soli.
    @AppStorage("scarica_originale") var originale = false

    /// nil se è partito, altrimenti perché no. [largo]: 0 il file com'è, nil come l'ultima volta.
    @discardableResult func scarica(_ pc: Pc, _ cosa: Cosa, _ titolo: String, _ sotto: String, _ poster: String?, automatico: Bool = false, largo: Int? = nil, origine: Origine? = nil) async -> String? {
        if let p = di(cosa) { if p.fase != .fallito { return nil } }
        if pieno { return tr("Hai raggiunto il limite di \(limiteGb) GB per i video.", "You reached the \(limiteGb) GB limit for videos.") }
        let voluto = largo ?? (originale ? 0 : Scarichi.schermo), giro = annullati
        guard let o = try? await pc.statoScarico(cosa, largo: voluto) else { return tr("Il PC non risponde.", "The PC does not answer.") }
        // Asked before downloading: offline there is nobody to ask. The same copy downloaded again keeps its own.
        let ambito: String?
        if let origine { ambito = origine.ambito } else { ambito = await Ambiti.scopri(pc) }
        if giro != annullati || di(cosa).map({ $0.fase != .fallito }) == true { return nil }   // annullato mentre il PC rispondeva
        let adatto = o.ogg("adatto"), peso = Int64(adatto?.num("byte") ?? o.num("byte"))   // se adattarlo non conviene si prende com'è
        if libero < peso + Scarichi.riserva { return tr("Sul telefono non c'è abbastanza spazio.", "Not enough space on the phone.") }
        let vecchio = di(cosa)
        if vecchio != nil { togli(cosa) }
        rifiutati.remove(cosa)
        var s = Scaricato(cosa: cosa, titolo: titolo, sotto: sotto, poster: poster, file: Scarichi.nome(cosa))
        s.largo = adatto == nil ? nil : voluto
        s.comera = vecchio != nil ? vecchio?.comera : adatto == nil && !originale ? true : nil
        s.ambito = ambito
        s.automatico = automatico; s.durata = o.num("durata"); s.totale = peso; s.segmenti = Video.segmenti(o)
        s.audio = o.ogg("tracce")?.lista("audio").map(Video.traccia) ?? []; s.sottotitoli = o.ogg("tracce")?.lista("sottotitoli").map(Video.traccia) ?? []
        s.posizione = vecchio?.posizione ?? 0; s.quando = vecchio?.quando ?? 0
        elenco.append(s); salva()
        if pc.biglietto.isEmpty { try? await pc.apri() }
        if di(cosa)?.file != s.file { return nil }   // annullato intanto
        guard di(cosa)?.fase != .pausa else { return nil }
        guard let r = richiesta(pc, s) else { togli(cosa); return tr("Il PC non risponde.", "The PC does not answer.") }
        avvia(rete?.downloadTask(with: r), s.file)
        if let l = poster { Task { await Immagini.qui.tieni(l, pc) } }
        segui(pc)
        return nil
    }
    private func avvia(_ t: URLSessionDownloadTask?, _ file: String) { t?.taskDescription = file; t?.resume() }

    static func nome(_ c: Cosa) -> String {
        let base: String
        switch c { case .film(let id): base = "film_" + id; case .episodio(let s, let st, let ep): base = "\(s)_\(sigla(st, ep))" }
        return String(base.map { $0.isASCII && ($0.isLetter || $0.isNumber) ? $0 : "_" }.suffix(80)) + "_" + String(UInt32.random(in: 0...UInt32.max), radix: 16) + ".mp4"
    }

    /// Lo cancella chi guarda, non una regola: resta cancellato.
    func cancella(_ cosa: Cosa, _ pc: Pc?) {
        if case .episodio(let s, _, _) = cosa, seguite[s] != nil { rifiutati.insert(cosa) }
        togli(cosa, pc)
    }
    /// Cresce a ogni «annulla tutti»: chi stava aggiungendo episodi smette.
    private(set) var annullati = 0
    func annullaTutti(_ pc: Pc?) {
        annullati += 1
        for s in elenco where s.aperto { cancella(s.cosa, pc) }
    }
    func togli(_ cosa: Cosa, _ pc: Pc? = nil) {
        guard let s = di(cosa) else { return }
        elenco.removeAll { $0.cosa == cosa }
        salva()
        let f = s.file
        for r in rete == nil ? [] : [rete!, vicina] { r.getAllTasks { $0.filter { $0.taskDescription == f }.forEach { $0.cancel() } } }
        try? FileManager.default.removeItem(at: url(s)); try? FileManager.default.removeItem(at: ripresa(f))
        if let pc, s.fase == .coda || s.fase == .preparo { Task { _ = try? await pc.chiedi("/api/scarica_annulla", corpo: cosa.corpo.merging(["adatto": s.largo ?? 0]) { _, nuovo in nuovo }) } }
    }
    // ------------------------------------------------------------ pausa e precedenza
    /// Ferma lo scaricamento tenendo il pezzo già preso. Il PC intanto finisce di preparare: riprendendo non si riparte da capo.
    private func ferma(_ s: Scaricato) async {
        for r in rete == nil ? [] : [rete!, vicina] {
            for t in await r.allTasks where t.taskDescription == s.file {
                fermati.insert(Scarichi.segno(r, t))
                guard let t = t as? URLSessionDownloadTask else { t.cancel(); continue }
                if let d = await t.cancelByProducingResumeData() { try? d.write(to: ripresa(s.file)) }
            }
        }
    }
    func pausa(_ cosa: Cosa) async {
        guard let s = di(cosa), s.aperto, s.fase != .pausa else { return }
        cambia(s.file) { $0.fase = .pausa; $0.errore = "" }
        velocita = 0
        await ferma(s)
    }
    func pausaTutti() async { for s in elenco.reversed() where s.aperto && s.fase != .pausa { await pausa(s.cosa) } }   // dall'ultimo: il prossimo della fila non fa in tempo a partire
    /// nil se è ripartito, altrimenti perché no.
    @discardableResult func riprendi(_ cosa: Cosa, _ pc: Pc) async -> String? {
        guard let s = di(cosa), s.fase == .pausa else { return nil }
        return await riparti(s, pc)
    }
    func riprendiTutti(_ pc: Pc) async -> String? { for s in elenco where s.fase == .pausa { if let no = await riparti(s, pc) { return no } }; return nil }
    /// Di nuovo in fila: dal pezzo già preso, o da capo con la stessa copia, senza chiedere altro.
    private func riparti(_ s: Scaricato, _ pc: Pc) async -> String? {
        if let d = try? Data(contentsOf: ripresa(s.file)), let rete {
            try? FileManager.default.removeItem(at: ripresa(s.file))
            cambia(s.file) { $0.fase = .corso; $0.errore = "" }
            avvia(rete.downloadTask(withResumeData: d), s.file)
            return nil
        }
        if pc.biglietto.isEmpty { try? await pc.apri() }
        guard let ora = di(s.cosa), ora.file == s.file, ora.fase == s.fase else { return nil }   // tolto o cambiato intanto
        guard let r = richiesta(pc, s) else { return tr("Il PC non risponde.", "The PC does not answer.") }
        cambia(s.file) { $0.fase = .coda; $0.byte = 0; $0.errore = "" }
        avvia(rete?.downloadTask(with: r), s.file)
        segui(pc)
        return nil
    }
    /// Questo prima degli altri. iOS li prende nell'ordine in cui li riceve: gli altri si fermano dove sono e tornano in fila dopo di lui.
    func primaQuesto(_ cosa: Cosa, _ pc: Pc) async -> String? {
        guard let s = di(cosa), s.aperto else { return nil }
        let altri = elenco.filter { $0.cosa != cosa && $0.aperto && $0.fase != .pausa }
        var nuovo = elenco.filter { $0.cosa != cosa }
        nuovo.insert(s, at: nuovo.firstIndex { $0.aperto } ?? nuovo.count)
        elenco = nuovo; salva()
        for x in altri.reversed() { await pausa(x.cosa) }
        await pausa(cosa)
        let no = await riprendi(cosa, pc)
        for x in altri { await riprendi(x.cosa, pc) }
        return no
    }
    private func richiesta(_ pc: Pc, _ s: Scaricato) -> URLRequest? {
        guard let u = pc.scarico(s.cosa, adatto: s.largo ?? 0) else { return nil }
        var r = URLRequest(url: u, timeoutInterval: Scarichi.attesa)
        // Il biglietto nell'indirizzo vale finché MyCinema resta aperto: se intanto il PC è ripartito, fa entrare la sessione.
        if let g = pc.gettone { r.setValue("Bearer " + g, forHTTPHeaderField: "Authorization") }
        r.allowsCellularAccess = !soloWifi; r.allowsExpensiveNetworkAccess = !soloWifi
        r.setValue("MyCinemaiOS/\(Pc.versione) (iPhone)", forHTTPHeaderField: "User-Agent")
        return r
    }

    func riprova(_ s: Scaricato, _ pc: Pc) async -> String? {
        if let d = try? Data(contentsOf: ripresa(s.file)), let rete {   // da dove si era fermato
            try? FileManager.default.removeItem(at: ripresa(s.file))
            cambia(s.file) { $0.fase = .corso; $0.errore = "" }
            avvia(rete.downloadTask(withResumeData: d), s.file)
            return nil
        }
        return await scarica(pc, s.cosa, s.titolo, s.sotto, s.poster, automatico: s.automatico, largo: s.largo ?? 0, origine: Origine(ambito: s.ambito))
    }
    private func ripresa(_ f: String) -> URL { cartella.appendingPathComponent(f + ".ripresa") }

    /// Finché l'app è aperta si dice a che punto è il PC con il prossimo della fila.
    func segui(_ pc: Pc) {
        guard segue == nil else { return }
        segue = Task { [weak self] in
            while let s = self?.elenco.first(where: { $0.fase == .coda || $0.fase == .preparo }), !Task.isCancelled {
                if let o = try? await pc.statoScarico(s.cosa, adatto: s.largo ?? 0) {
                    let fase = o.testo("stato"), q = o.num("frazione")
                    self?.cambia(s.file) { if $0.byte == 0, $0.fase == .coda || $0.fase == .preparo { $0.fase = fase == "preparo" ? .preparo : .coda; $0.frazione = q } }
                }
                try? await Task.sleep(nanoseconds: 3_000_000_000)
            }
            self?.segue = nil
        }
    }

    // ------------------------------------------------------------ episodi sempre pronti
    func segui(_ serie: String, _ quanti: Int) {
        rifiutati = rifiutati.filter { if case .episodio(serie, _, _) = $0 { return false }; return true }   // scelto di nuovo: si riparte da capo
        seguite[serie] = quanti > 0 ? quanti : nil
        UserDefaults.standard.set(seguite, forKey: "serie_pronte")
    }
    func prepara(_ pc: Pc) async {
        let attesa = Set(await Visioni.qui.inAttesa().map(\.cosa))
        for s in RegoleScarichi.visti(elenco, elimina, Date().timeIntervalSince1970, inAttesa: attesa) { togli(s.cosa) }
        // Quelli fermati a metà dalla rete o dalla chiusura dell'app ripartono da dove erano.
        for s in daRiprovare() { _ = await riprova(s, pc) }
        let giro = annullati
        for (id, quanti) in seguite {
            guard let s = try? await pc.serie(id) else { continue }
            let (nuovi, vecchi) = RegoleScarichi.prossimi(s, quanti, elenco, inAttesa: attesa, elimina: elimina, rifiutati: rifiutati)
            for v in vecchi { togli(v.cosa) }
            for e in nuovi {
                let no = await scarica(pc, .episodio(serie: id, st: e.st, ep: e.ep), s.base.titolo, Scarichi.sotto(e), s.base.poster, automatico: true)
                if no != nil || giro != annullati { return }   // spazio finito o PC andato via
            }
        }
        if elenco.contains(where: { $0.fase == .coda || $0.fase == .preparo }) { segui(pc) }
    }
    /// Ciò che non è riuscito: subito se c'è un pezzo da cui ripartire, altrimenti al massimo una volta all'ora.
    func daRiprovare(_ adesso: Date = Date()) -> [Scaricato] {
        let quali = elenco.filter { $0.fase == .fallito && (FileManager.default.fileExists(atPath: ripresa($0.file).path) || adesso.timeIntervalSince(provati[$0.cosa] ?? .distantPast) > 3600) }
        for s in quali { provati[s.cosa] = adesso }
        return quali
    }
    private var provati: [Cosa: Date] = [:]
    static func sotto(_ e: Episodio) -> String { sigla(e.st, e.ep) + (e.titolo.isEmpty ? "" : " · " + e.titolo) }

    // ------------------------------------------------------------ elenco
    func ricorda(_ c: Cosa, _ f: (inout Scaricato) -> Void) { if let s = di(c) { cambia(s.file, f) } }
    func aggiungi(_ s: Scaricato) { elenco.append(s); salva() }
    private func cambia(_ file: String, _ f: (inout Scaricato) -> Void) {
        guard let n = elenco.firstIndex(where: { $0.file == file }) else { return }
        var s = elenco[n]; f(&s)
        if s == elenco[n] { return }
        let soloByte = s.fase == elenco[n].fase && s.byte != elenco[n].byte
        elenco[n] = s
        if !soloByte || Date().timeIntervalSince(salvato) > 5 { salva() }
    }
    private func salva() { salvato = Date(); try? JSONEncoder().encode(elenco).write(to: registro, options: .atomic) }
    private func perduti(_ vivi: Set<String>) {
        for s in elenco where s.fase != .pronto && s.fase != .fallito && s.fase != .pausa && !vivi.contains(s.file) { cambia(s.file) { $0.fase = .fallito } }
        // I file che nessuno conosce più occuperebbero spazio per sempre.
        let noti = Set(elenco.flatMap { [$0.file, $0.file + ".ripresa"] } + elenco.compactMap { $0.poster.map(Immagini.nome) } + ["elenco.json"])
        for f in (try? FileManager.default.contentsOfDirectory(atPath: cartella.path)) ?? [] where !noti.contains(f) { try? FileManager.default.removeItem(at: cartella.appendingPathComponent(f)) }
    }

    /// [t]: il file appena arrivato, che iOS cancella subito dopo.
    private func arrivato(_ file: String, _ t: URL, _ r: URLResponse?) {
        guard let s = elenco.first(where: { $0.file == file }) else { return }
        let codice = (r as? HTTPURLResponse)?.statusCode ?? 0
        let peso = ((try? FileManager.default.attributesOfItem(atPath: t.path))?[.size] as? NSNumber)?.int64Value ?? 0
        guard codice == 200 || codice == 206 else {
            let o = peso < 4096 ? (try? Data(contentsOf: t)).flatMap { try? JSONSerialization.jsonObject(with: $0) } as? [String: Any] : nil
            return cambia(file) { $0.fase = .fallito; $0.errore = o.map { J($0).testo("errore") } ?? "HTTP \(codice)" }
        }
        try? FileManager.default.removeItem(at: url(s))
        do { try FileManager.default.moveItem(at: t, to: url(s)) } catch { return cambia(file) { $0.fase = .fallito; $0.errore = error.localizedDescription } }
        cambia(file) { $0.fase = .pronto; $0.byte = peso; $0.totale = peso; $0.errore = "" }
    }
    /// true se riparte con l'app aperta: succede solo a chi non ha ancora ricevuto niente.
    private func ripiega(_ file: String, _ e: NSError, _ richiesta: URLRequest?) -> Bool {
        guard e.domain == NSURLErrorDomain, e.code == NSURLErrorUnknown, let richiesta, di(file: file)?.byte == 0 else { return false }
        avvia(vicina.downloadTask(with: richiesta), file)
        return true
    }
    /// Una media che si aggiorna ogni secondo: un singhiozzo della rete non fa ballare il tempo che manca.
    private func misurato(_ file: String, _ byte: Int64) {
        guard let m = misura, m.file == file, byte >= m.byte else { misura = (file, byte, Date()); velocita = 0; return }
        let passati = Date().timeIntervalSince(m.quando)
        guard passati >= 1 else { return }
        let ora = Double(byte - m.byte) / passati
        velocita = velocita == 0 ? ora : velocita * 0.85 + ora * 0.15
        misura = (file, byte, Date())
    }
    private func di(file: String) -> Scaricato? { elenco.first { $0.file == file } }
    private func interrotto(_ file: String, _ e: NSError) {
        guard let s = di(file: file), s.fase != .pausa else { return }   // tolto o messo in pausa da qui
        velocita = 0
        if let d = e.userInfo[NSURLSessionDownloadTaskResumeData] as? Data { try? d.write(to: ripresa(file)) }
        cambia(file) { if $0.fase != .pronto { $0.fase = .fallito; $0.errore = e.code == NSURLErrorCancelled ? "" : e.localizedDescription } }
    }
}

/// iOS chiama sulla coda principale, quella scelta sopra.
extension Scarichi: URLSessionDownloadDelegate {
    nonisolated func urlSession(_ s: URLSession, downloadTask t: URLSessionDownloadTask, didFinishDownloadingTo l: URL) {
        MainActor.assumeIsolated { arrivato(t.taskDescription ?? "", l, t.response) }
    }
    nonisolated func urlSession(_ s: URLSession, downloadTask t: URLSessionDownloadTask, didWriteData n: Int64, totalBytesWritten b: Int64, totalBytesExpectedToWrite tot: Int64) {
        guard (t.response as? HTTPURLResponse)?.statusCode ?? 200 < 300 else { return }
        MainActor.assumeIsolated {
            let file = t.taskDescription ?? ""
            guard di(file: file)?.fase != .pausa, !fermati.contains(Scarichi.segno(s, t)) else { return }
            misurato(file, b)
            cambia(file) { $0.fase = .corso; $0.byte = b; if tot > 0 { $0.totale = tot } }
        }
    }
    nonisolated func urlSession(_ s: URLSession, task t: URLSessionTask, didCompleteWithError e: Error?) {
        guard let e = e as NSError? else { return }
        let sottofondo = s.configuration.identifier != nil
        MainActor.assumeIsolated {
            if fermati.remove(Scarichi.segno(s, t)) != nil { return }
            let file = t.taskDescription ?? ""
            if !sottofondo || !ripiega(file, e, t.originalRequest) { interrotto(file, e) }
        }
    }
    nonisolated func urlSessionDidFinishEvents(forBackgroundURLSession s: URLSession) {
        MainActor.assumeIsolated { finitoInSottofondo?(); finitoInSottofondo = nil }
    }
}
