import Foundation

enum Guasto: Error, Equatable {
    /// Il PC non risponde: spento, a riposo o fuori rete.
    case assente
    /// Non collegato, o sessione scaduta.
    case pin
    case risposta(String)
}

/// «192.168.1.10» → «http://192.168.1.10:47672»; nil se non è un indirizzo valido.
func normalizzaIndirizzo(_ testo: String) -> String? {
    var t = testo.trimmingCharacters(in: .whitespacesAndNewlines)
    if !t.contains("://") { t = "http://" + t }
    guard let u = URLComponents(string: t), let schema = u.scheme?.lowercased(), schema == "http" || schema == "https", let host = u.host, !host.isEmpty, u.user == nil, u.password == nil else { return nil }
    if let p = u.port, !(1...65535).contains(p) { return nil }
    let porta = u.port ?? (schema == "http" ? 47672 : nil)
    return schema + "://" + host.lowercased() + (porta.map { ":\($0)" } ?? "")
}

/// La sessione del PIN sta nel portachiavi: resta sul telefono e non entra nei backup.
protocol Sessione { func leggi(_ origine: String) -> String?; func salva(_ origine: String, _ valore: String?) }

struct Portachiavi: Sessione {
    private func base(_ o: String) -> [CFString: Any] { [kSecClass: kSecClassGenericPassword, kSecAttrService: "it.mycinema.sessione", kSecAttrAccount: o] }
    func leggi(_ origine: String) -> String? {
        var q = base(origine); q[kSecReturnData] = true
        var r: CFTypeRef?
        guard SecItemCopyMatching(q as CFDictionary, &r) == errSecSuccess, let d = r as? Data else { return UserDefaults.standard.string(forKey: "sessione " + origine) }
        return String(data: d, encoding: .utf8)
    }
    func salva(_ origine: String, _ valore: String?) {
        SecItemDelete(base(origine) as CFDictionary)
        UserDefaults.standard.removeObject(forKey: "sessione " + origine)
        guard let v = valore else { return }
        var q = base(origine); q[kSecValueData] = Data(v.utf8); q[kSecAttrAccessible] = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        // Senza una firma completa (simulatore, prove) il portachiavi può rifiutare: meglio restare collegati.
        if SecItemAdd(q as CFDictionary, nil) != errSecSuccess { UserDefaults.standard.set(v, forKey: "sessione " + origine) }
    }
}

/// Un rinvio porterebbe la sessione a un altro indirizzo: non si segue mai.
private final class SenzaRinvii: NSObject, URLSessionTaskDelegate {
    func urlSession(_ s: URLSession, task: URLSessionTask, willPerformHTTPRedirection r: HTTPURLResponse, newRequest q: URLRequest, completionHandler f: @escaping (URLRequest?) -> Void) { f(nil) }
}

/// Le stesse interfacce delle altre app. Parla solo con il PC scelto; la sessione viaggia nell'intestazione, come per la TV.
final class Pc {
    let origine: String
    private let sessione: Sessione
    private(set) var biglietto = ""
    static let versione = Bundle.main.object(forInfoDictionaryKey: "MCVersione") as? String ?? ""
    /// Pictures on connections of their own: a Home asks for tens of them, and the few allowed for each address were all taken.
    /// Whoever pressed a title waited in the queue until «Il PC non risponde» (owner, 28 and 29 Dec: thirty seconds, with the PC on).
    static let immagini: URLSession = nuova()
    static let rete: URLSession = nuova()
    private static func nuova() -> URLSession {
        let c = URLSessionConfiguration.ephemeral
        c.httpShouldSetCookies = false; c.httpCookieAcceptPolicy = .never; c.timeoutIntervalForRequest = 30; c.waitsForConnectivity = false
        c.urlCache = URLCache(memoryCapacity: 20 << 20, diskCapacity: 0)
        return URLSession(configuration: c, delegate: SenzaRinvii(), delegateQueue: nil)
    }

    init(_ origine: String, sessione: Sessione = Portachiavi()) { self.origine = origine; self.sessione = sessione }
    var collegato: Bool { sessione.leggi(origine) != nil }
    func esci() { sessione.salva(origine, nil) }

    func chiedi(_ percorso: String, _ q: [URLQueryItem] = [], corpo: [String: Any]? = nil, attesa: Double = 30) async throws -> J { J(try await grezzo(percorso, q, corpo, attesa).0) }
    /// Perché l'ultima richiesta non è riuscita, per chi cerca un difetto.
    private(set) var ultimoGuasto = ""

    private func grezzo(_ percorso: String, _ q: [URLQueryItem], _ corpo: [String: Any]?, _ attesa: Double = 30) async throws -> ([String: Any], HTTPURLResponse) {
        guard var c = URLComponents(string: origine + percorso) else { throw Guasto.risposta("indirizzo") }
        if !q.isEmpty {
            c.queryItems = (c.queryItems ?? []) + q
            c.percentEncodedQuery = c.percentEncodedQuery?.replacingOccurrences(of: "+", with: "%2B")   // sul PC il più vale uno spazio
        }
        guard let u = c.url else { throw Guasto.risposta("indirizzo") }
        var r = URLRequest(url: u, timeoutInterval: attesa)
        r.setValue("MyCinemaiOS/\(Pc.versione) (iPhone)", forHTTPHeaderField: "User-Agent")
        r.setValue(origine, forHTTPHeaderField: "Origin")
        if let s = sessione.leggi(origine) { r.setValue("Bearer " + s, forHTTPHeaderField: "Authorization") }
        if let corpo {
            r.httpMethod = "POST"; r.httpBody = try JSONSerialization.data(withJSONObject: corpo)
            r.setValue("application/json", forHTTPHeaderField: "Content-Type")
        }
        let dati: Data, risposta: URLResponse
        do { (dati, risposta) = try await Pc.rete.data(for: r) } catch let e as URLError where e.code == .cancelled { throw CancellationError() } catch is CancellationError { throw CancellationError() } catch {
            let guasto = error as NSError
            // Do not log request URLs, tickets or titles in playback diagnostics.
            ultimoGuasto = percorso + ": \(guasto.domain) \(guasto.code)"
            if percorso == "/api/riproduci" {
                Registro.scrivi("preparazione video: " + ultimoGuasto)
                if (error as? URLError)?.code == .timedOut {
                    throw Guasto.risposta(tr("La preparazione del video sta impiegando troppo tempo.", "Video preparation is taking too long."))
                }
            }
            throw Guasto.assente
        }
        guard let h = risposta as? HTTPURLResponse else { throw Guasto.assente }
        if h.statusCode == 403 { throw Guasto.pin }
        let o = (try? JSONSerialization.jsonObject(with: dati)) as? [String: Any]
        guard h.statusCode == 200, let o else { throw Guasto.risposta(o.map { J($0).testo("errore") }.flatMap { $0.isEmpty ? nil : $0 } ?? "HTTP \(h.statusCode)") }
        return (o, h)
    }

    /// nil se il PIN è giusto, altrimenti il messaggio del PC.
    func accedi(_ pin: String) async throws -> String? {
        let (o, h) = try await grezzo("/api/accedi", [], ["pin": pin])
        guard J(o).si("ok") else { return J(o).testo("errore") }
        let biscotto = h.value(forHTTPHeaderField: "Set-Cookie") ?? ""
        guard let r = biscotto.range(of: #"(?<=\bmc=)[\w-]+"#, options: .regularExpression) else { throw Guasto.risposta("sessione") }
        sessione.salva(origine, String(biscotto[r]))
        return nil
    }

    /// Il lettore e le immagini non mandano la sessione: basta un biglietto, che apre solo video e locandine.
    /// Il PC risponde in un attimo: se la prima richiesta si perde (rete appena risvegliata) si riprova, invece di aspettare mezzo minuto sul nero.
    func apri() async throws {
        do { biglietto = try await chiedi("/api/biglietto", attesa: 6).testo("b") } catch Guasto.assente { biglietto = try await chiedi("/api/biglietto").testo("b") }
    }
    func media(_ percorso: String?) -> URL? {
        guard let p = percorso, p.hasPrefix("/"), !p.hasPrefix("//") else { return nil }
        let ha = p.range(of: #"[?&]b="#, options: .regularExpression) != nil
        return URL(string: origine + p + (ha ? "" : (p.contains("?") ? "&" : "?") + "b=" + biglietto))
    }

    func home() async throws -> EsitoHome { EsitoHome(try await chiedi("/api/home")) }
    func film(_ id: String, soloBase: Bool = false) async throws -> SchedaFilm {
        var q = [URLQueryItem(name: "id", value: id)]
        if soloBase { q.append(URLQueryItem(name: "base", value: "1")) }
        return try SchedaFilm(try await chiedi("/api/film", q))
    }
    func serie(_ id: String) async throws -> SchedaSerie { try SchedaSerie(try await chiedi("/api/serie", [URLQueryItem(name: "id", value: id)])) }
    func nascondiContinua(_ cosa: Cosa, _ annulla: String? = nil) async throws -> J {
        var corpo = cosa.corpo
        if let annulla { corpo["annulla"] = annulla }
        return try await chiedi("/api/continua", corpo: corpo)
    }
    func segna(_ cosa: Cosa, _ visto: Bool) async throws -> Bool { try await chiedi("/api/visto", corpo: cosa.corpo.merging(["visto": visto]) { a, _ in a }).si("ok") }

    func pagina(_ nome: String, _ q: [URLQueryItem] = []) async throws -> J { try await chiedi("/api/pagina", [URLQueryItem(name: "nome", value: nome)] + q) }
    @discardableResult func fai(_ azione: String, _ dati: [String: Any] = [:]) async throws -> J { try await chiedi("/api/fai", corpo: dati.merging(["azione": azione]) { _, b in b }) }
    func collegati(_ tipo: String, _ tmdb: Int) async throws -> J { try await chiedi("/api/collegati", [URLQueryItem(name: "tipo", value: tipo), URLQueryItem(name: "id", value: "\(tmdb)")]) }
    func extra(_ tipo: String, _ tmdb: Int) async throws -> J { try await chiedi("/api/extra", [URLQueryItem(name: "tipo", value: tipo), URLQueryItem(name: "id", value: "\(tmdb)")]) }
    func dispositivi(escluso: String = "") async throws -> [J] {
        let q = escluso.isEmpty ? [] : [URLQueryItem(name: "io", value: escluso)]
        return try await chiedi("/api/dispositivi", q).lista("dispositivi").filter { escluso.isEmpty || $0.testo("sessione") != "mc:" + escluso }
    }
    /// nil se è partito, altrimenti il messaggio del PC.
    func guardaSu(_ sessione: String, _ cosa: Cosa) async throws -> String? {
        let r = try await chiedi("/api/guarda", corpo: cosa.corpo.merging(["sessione": sessione]) { a, _ in a })
        return r.si("ok") ? nil : r.testo("errore")
    }
    /// «Sono arrivato qui»: quelli prima visti, da qui in poi no. Ritorna il codice per annullare.
    func arrivato(_ cosa: Cosa) async throws -> String? { let r = try await chiedi("/api/arrivato", corpo: cosa.corpo); return r.si("ok") ? r.testo("annulla") : nil }
    func annullaArrivato(_ serie: String, _ codice: String) async throws -> Bool { try await chiedi("/api/arrivato", corpo: ["serie": serie, "annulla": codice]).si("ok") }
    func filmDopo(_ id: String) async throws -> (id: String, titolo: String)? {
        let r = try await chiedi("/api/film_dopo", [URLQueryItem(name: "id", value: id)], attesa: 6)
        return r.opz("film").map { ($0, [r.testo("titolo"), r.testo("anno")].filter { !$0.isEmpty }.joined(separator: " · ")) }
    }
    /// Le immagini sopra la barra, se il PC le ha già preparate.
    func anteprime(_ cosa: Cosa) async -> Anteprime? {
        var c = URLComponents(); c.queryItems = cosa.domanda
        guard let r = try? await chiedi("/api/anteprima", cosa.domanda) else { return nil }
        return Anteprime(r, "/api/anteprima?" + (c.percentEncodedQuery ?? "") + "&n=")
    }
    func sottotitolo(_ percorso: String) async -> String? {
        guard let u = media(percorso), let (d, r) = try? await Pc.rete.data(from: u), (r as? HTTPURLResponse)?.statusCode == 200 else { return nil }
        return String(data: d, encoding: .utf8)
    }
    /// L'indirizzo da cui il telefono scarica il file già pronto per lui.
    /// [adatto]: la copia grande quanto lo schermo, invece del file com'è.
    func scarico(_ cosa: Cosa, adatto: Int = 0) -> URL? {
        var c = URLComponents(); c.queryItems = cosa.domanda + [URLQueryItem(name: "apple", value: "1")] + (adatto > 0 ? [URLQueryItem(name: "adatto", value: "\(adatto)")] : [])
        return media("/api/scarica?" + (c.percentEncodedQuery ?? ""))
    }
    /// [largo] chiede quanto peserebbe adattato, [adatto] parla della copia già scelta.
    func statoScarico(_ cosa: Cosa, largo: Int = 0, adatto: Int = 0) async throws -> J {
        try await chiedi("/api/scarica_stato", cosa.domanda + [("largo", largo), ("adatto", adatto)].filter { $0.1 > 0 }.map { URLQueryItem(name: $0.0, value: "\($0.1)") }, attesa: 60)
    }
    var gettone: String? { sessione.leggi(origine) }

    func video(_ cosa: Cosa, posizione: Double?, audio: Int?, converti: Bool, larghezza: Int, hdr: Bool = false, lingua: String? = nil, qualita: String = "auto", ridotta: Double = 0, compatibile: Bool = false) async throws -> Video {
        var q = cosa.domanda + [URLQueryItem(name: "dispositivo", value: Regole.formatoVideo(hdr: hdr, compatibile: compatibile)), URLQueryItem(name: "larghezza", value: "\(larghezza)")]
        if let p = posizione { q.append(URLQueryItem(name: "posizione", value: String(format: "%.1f", p))) }
        if let a = audio { q.append(URLQueryItem(name: "audio", value: "\(a)")) }
        if converti { q.append(URLQueryItem(name: "converti", value: "1")) }
        if audio == nil, let l = lingua { q.append(URLQueryItem(name: "lingua", value: l)) }
        q.append(URLQueryItem(name: "qualita", value: qualita))
        if ridotta > 0 { q.append(URLQueryItem(name: "rete", value: String(format: "%.1f", ridotta))) }
        return try Video(try await chiedi("/api/riproduci", q, attesa: 90))   // il primo avvio di FFmpeg può essere lento
    }
    /// Il video si è fermato a caricare. Ritorna a quanti Mbit/s continuare, se la rete non regge; nil se basta aspettare.
    func scatto(_ cosa: Cosa, _ pos: Double, _ banda: Double) async -> Double? {
        guard let r = try? await chiedi("/api/scatto", corpo: cosa.corpo.merging(["pos": pos, "dispositivo": "iPhone", "banda": banda]) { a, _ in a }) else { return nil }
        let n = r.num("riduci"); return n > 0 ? n : nil
    }
    func segmenti(_ cosa: Cosa) async throws -> [Segmento] { Video.segmenti(try await chiedi("/api/segmenti", corpo: cosa.corpo)) }
    /// Tiene viva la preparazione del video. false: è scaduta e va riaperto.
    func battito(_ sessione: String, _ pos: Double, pausa: Bool, _ n: Int) async throws -> Bool {
        try await chiedi("/api/video/ping", [URLQueryItem(name: "sid", value: sessione), URLQueryItem(name: "pos", value: String(format: "%.1f", pos)), URLQueryItem(name: "pausa", value: pausa ? "1" : "0"), URLQueryItem(name: "seq", value: "\(n)")], corpo: [:]).si("ok")
    }
    func chiudi(_ sessione: String, _ pos: Double, _ n: Int) async throws {
        _ = try await chiedi("/api/video/chiudi", [URLQueryItem(name: "sid", value: sessione), URLQueryItem(name: "pos", value: String(format: "%.1f", pos)), URLQueryItem(name: "seq", value: "\(n)")], corpo: [:])
    }
}

/// The opaque installation/profile scope declared by the PC when a playback or a download started, never the one found at upload.
/// nil: a PC or a point of an earlier version, without scopes. [ambiguo]: the PC could not tell. Otherwise 64 hexadecimal digits.
enum Ambiti {
    static let ambiguo = "null"
    static func valido(_ a: String?) -> Bool { a.map { $0.utf8.count == 64 && $0.utf8.allSatisfy { (48...57).contains($0) || (97...102).contains($0) } } ?? false }
    static func di(_ o: J, _ k: String = "recupero_ambito") -> String? {
        guard let x = o.d[k] else { return nil }
        let a = x as? String
        return valido(a) ? a : ambiguo
    }
    /// Whether a pending point may go to the PC that now declares [attuale]. The others stay on the phone, untouched.
    static func spetta(_ origine: String?, _ attuale: String?) -> Bool {
        if attuale == ambiguo { return origine == nil || origine == ambiguo }
        return origine == attuale
    }
    static func domanda(inCorso: Bool = false, aperto: Bool = false) -> [String: Any] {
        ["recupero_ambito_solo": true, "conferma_singola": true, "recupero_confermato": true, "adesso": Date().timeIntervalSince1970,
         "dispositivo": "iPhone", "in_corso": inCorso, "aperto": aperto, "voci": [[String: Any]]()]
    }
    static func vero(_ v: Any?) -> Bool {
        guard let n = v as? NSNumber, CFGetTypeID(n) == CFBooleanGetTypeID() else { return false }
        return n.boolValue
    }
    /// Read-only question at the moment of a download or of the start of a copy that has no scope yet.
    static func scopri(_ pc: Pc, aperto: Bool = false) async -> String? {
        let sessione = pc.gettone
        guard let r = try? await pc.chiedi("/api/posizioni", corpo: domanda(aperto: aperto), attesa: 10), vero(r.d["ok"]), sessione == pc.gettone else { return ambiguo }
        return di(r)
    }
}
/// Whose viewing or download it is, once decided: a missing scope is an answer too.
struct Origine: Equatable { let ambito: String? }

/// Un punto raggiunto su questo iPhone.
struct Visione: Codable, Equatable {
    let cosa: Cosa
    let pos, durata, quando: Double
    let finito: Bool
    /// See Ambiti. Optional, so that the points saved by earlier versions are still read. Never sent with the point.
    var ambito: String?
    /// What does not depend on the clock: seconds since the phone was turned on, which start it was, and the PC time of the last exchange.
    var mono: Double?
    var avvio: String?
    var dopo: Double?
    /// When it was really seen, in the clock of now. [scarto]: PC time minus phone time, if the PC says it.
    func aOrologio(_ adesso: Double, _ monoOra: Double, _ avvioOra: String, _ scarto: Double?) -> Double {
        var q = quando
        // The counter also runs while the phone sleeps: in the same start it is worth more than the clock.
        if let mono, avvio == avvioOra, monoOra >= mono, abs(adesso - (monoOra - mono) - q) > 60 { q = adesso - (monoOra - mono) }
        if let scarto, let dopo {
            let minimo = dopo - scarto
            // Impossible time: right after the last exchange. Whatever another device did later still wins.
            // If the clock of the PC went back that limit means nothing.
            if minimo <= adesso + 60, q < minimo - 5 || q > adesso + 60 { q = min(adesso, minimo) }
        }
        return q
    }
    var corpo: [String: Any] { cosa.corpo.merging(["pos": pos, "durata": durata, "quando": quando, "finito": finito]) { a, _ in a } }
}

/// Confirmed projections are not pending playback events or authorization to restore a PC.
struct VisioniConfermate {
    let file: URL
    private func hex(_ v: Any?) -> Bool {
        guard let s = v as? String else { return false }
        return s.utf8.count == 64 && s.utf8.allSatisfy { (48...57).contains($0) || (97...102).contains($0) }
    }
    private func numero(_ v: Any?, _ max: Double) -> Double? {
        guard let n = v as? NSNumber, CFGetTypeID(n) != CFBooleanGetTypeID() else { return nil }
        let d = n.doubleValue
        return d.isFinite && d >= 0 && d <= max ? d : nil
    }
    private func intero(_ v: Any?) -> Int? {
        guard let d = numero(v, 9007199254740991), d.rounded(.down) == d else { return nil }
        return Int(d)
    }
    private func id(_ v: Any?) -> String? {
        guard let s = v as? String, !s.isEmpty, s.utf16.count <= 512 else { return nil }
        return s
    }
    var haCopie: Bool { FileManager.default.fileExists(atPath: file.path) }

    private func leggiArchivio() throws -> [String: Any] {
        do {
            let dati = try Data(contentsOf: file)
            guard dati.count <= 512000,
                  let a = try JSONSerialization.jsonObject(with: dati) as? [String: Any],
                  a.count <= 8, a.keys.allSatisfy({ hex($0) }) else { throw CocoaError(.fileReadCorruptFile) }
            return a
        } catch let e as NSError where e.domain == NSCocoaErrorDomain && e.code == NSFileReadNoSuchFileError {
            return [:]
        }
    }

    /// The paired PC identifies the current scope; other scopes never leave the device.
    func preparaAmbito(_ scoperta: J, _ corpo: inout [String: Any]) -> Bool {
        guard let ok = scoperta.d["ok"] as? NSNumber,
              CFGetTypeID(ok) == CFBooleanGetTypeID(), ok.boolValue else { return false }
        if scoperta.d["recupero_ambito"] == nil { return true }  // legacy PC
        guard let ambito = scoperta.d["recupero_ambito"] as? String, hex(ambito) else { return false }
        do {
            let archivio = try leggiArchivio()
            var precedente: [String: Any]? = nil
            if let valore = archivio[ambito] {
                guard let prima = valore as? [String: Any], let rev = intero(prima["revisione"]), rev > 0,
                      let impronta = prima["impronta"] as? String, hex(impronta),
                      prima["voci"] is [[String: Any]] else { return false }
                precedente = ["versione": 1, "ambito": ambito, "revisione": rev, "impronta": impronta]
                if let t = prima["tratto"] as? String { precedente?["tratto"] = t }
            }
            corpo["recupero_ambito"] = ambito
            if let precedente { corpo["recupero_precedente"] = precedente }
            return true
        } catch { return false }
    }

    func confermaAmbito(_ corpo: [String: Any], _ esito: J) -> Bool {
        if corpo["recupero_precedente"] != nil && esito.d["recupero"] == nil { return false }
        if let ambito = corpo["recupero_ambito"] as? String, esito.d["recupero"] != nil,
           (esito.ogg("recupero")?.d["ambito"] as? String) != ambito { return false }
        return true
    }

    func conserva(_ esito: J) -> Bool {
        if esito.d["recupero"] == nil { return true }
        guard let r = esito.ogg("recupero"), intero(r.d["versione"]) == 1,
              let ambito = r.d["ambito"] as? String, hex(ambito), let impronta = r.d["impronta"] as? String, hex(impronta),
              let revisione = intero(r.d["revisione"]), revisione > 0,
              let punti = esito.d["riprese"] as? [[String: Any]], punti.count <= 500 else { return false }
        var voci: [[String: Any]] = []
        for p in punti {
            let film = id(p["film"]), serie = id(p["serie"])
            guard (film != nil) != (serie != nil), let pos = numero(p["pos"], 86400),
                  let durata = numero(p["durata"], 86400), let quando = numero(p["quando"], 253402300799), quando > 0,
                  let finito = p["finito"] as? NSNumber, CFGetTypeID(finito) == CFBooleanGetTypeID() else { return false }
            var v: [String: Any] = ["pos": pos, "durata": durata, "quando": quando, "finito": finito]
            if let film { v["film"] = film }
            else {
                guard let serie, let st = intero(p["st"]), let ep = intero(p["ep"]) else { return false }
                v["serie"] = serie; v["st"] = st; v["ep"] = ep
            }
            voci.append(v)
        }
        do {
            var archivio = try leggiArchivio()
            if let precedente = archivio[ambito] {
                guard let prima = precedente as? [String: Any], let rev = intero(prima["revisione"]),
                      hex(prima["impronta"]), prima["voci"] is [[String: Any]], revisione >= rev else { return false }
                if revisione == rev { return impronta == prima["impronta"] as? String }
            } else if archivio.count >= 8 { return false }
            var voce: [String: Any] = ["revisione": revisione, "impronta": impronta, "voci": voci]
            if let t = r.d["tratto"] as? String, t.range(of: "^[a-f0-9]{16}$", options: .regularExpression) != nil { voce["tratto"] = t }
            archivio[ambito] = voce
            let dati = try JSONSerialization.data(withJSONObject: archivio)
            guard dati.count <= 512000 else { return false }
            try FileManager.default.createDirectory(at: file.deletingLastPathComponent(), withIntermediateDirectories: true)
            try dati.write(to: file, options: .atomic)
            return try Data(contentsOf: file) == dati
        } catch { return false }
    }
}

/// The complete copies the PC gives to keep, closed: they open only there, and serve only if Windows goes back in time. One per scope.
struct CopiePc {
    let file: URL
    private func leggi() -> [String: String] { (try? JSONDecoder().decode([String: String].self, from: Data(contentsOf: file))) ?? [:] }
    func di(_ ambito: String) -> String? { leggi()[ambito] }
    /// Without room or with a damaged file one goes on as before: the points do not depend on it.
    func custodisci(_ esito: J) {
        guard let ambito = esito.ogg("recupero")?.d["ambito"] as? String, Ambiti.valido(ambito),
              let copia = esito.d["recupero_pacchetto"] as? String, !copia.isEmpty, copia.utf8.count <= 1_048_576 else { return }
        var tutte = leggi()
        tutte[ambito] = copia
        if tutte.count <= 8, let dati = try? JSONEncoder().encode(tutte) { try? dati.write(to: file, options: .atomic) }
    }
}

/// A clock nobody can move: it runs also while the phone sleeps and starts again only when it is turned on.
enum Contatore {
    static func ora() -> Double { Double(clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW)) / 1_000_000_000 }
    /// Without the number of this start the counter is only good while the app stays open.
    static let avvio: String = {
        var n = 0
        guard sysctlbyname("kern.bootsessionuuid", nil, &n, nil, 0) == 0, n > 1 else { return "app-" + UUID().uuidString }
        var c = [CChar](repeating: 0, count: n)
        guard sysctlbyname("kern.bootsessionuuid", &c, &n, nil, 0) == 0 else { return "app-" + UUID().uuidString }
        let s = String(cString: c)
        return s.isEmpty ? "app-" + UUID().uuidString : s
    }()
}

/// Quello che si guarda qui, finché MyCinema sul PC non lo sa. Resta anche se il PC è spento o l'app viene chiusa.
actor Visioni {
    static let qui = Visioni(FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("visioni.json"))
    private let file: URL
    /// One pending point per title and scope: the same episode in two profiles is two points.
    private struct Posto: Hashable { let cosa: Cosa, ambito: String? }
    private var coda: [Posto: Visione] = [:]
    /// Origins that did not belong to the PC and profile of the last exchange.
    private var trattenuti: Set<String?> = []
    init(_ file: URL) {
        self.file = file
        for v in (try? JSONDecoder().decode([Visione].self, from: Data(contentsOf: file))) ?? [] {
            var v = v
            if v.ambito != nil, !Ambiti.valido(v.ambito) { v.ambito = Ambiti.ambiguo }
            coda[Posto(cosa: v.cosa, ambito: v.ambito)] = v
        }
    }
    /// Everything the PC has not confirmed, also the points held for another profile or of unknown origin.
    private var contatto: URL { file.deletingPathExtension().appendingPathExtension("contatto-pc.txt") }
    func inAttesa() -> [Visione] { Array(coda.values) }
    /// Without the points held at the last exchange: asking again at once would change nothing.
    func daMandare() -> [Visione] { coda.values.filter { !trattenuti.contains($0.ambito) } }
    func annota(_ cosa: Cosa, _ pos: Double, _ durata: Double, finito: Bool? = nil, ambito: String? = nil) async {
        let v = Visione(cosa: cosa, pos: pos, durata: durata, quando: Date().timeIntervalSince1970, finito: finito ?? Regole.finito(pos, durata), ambito: ambito,
                        mono: Contatore.ora(), avvio: Contatore.avvio, dopo: (try? String(contentsOf: contatto, encoding: .utf8)).flatMap { Double($0) })
        coda[Posto(cosa: cosa, ambito: ambito)] = v
        salva()
        let p = pos, d = durata, f = v.finito, q = v.quando
        await MainActor.run { Scarichi.qui.ricorda(cosa) { $0.posizione = p; if d > 0 { $0.durata = d }; $0.visto = f; $0.quando = q } }
    }
    @discardableResult func sincronizza(_ pc: Pc, inCorso: Bool = false, aperto: Bool = false) async -> Bool {
        await sincronizza({ pc.gettone }, { try await pc.chiedi("/api/posizioni", corpo: $0) }, inCorso: inCorso, aperto: aperto)
    }
    /// [gettone]: the pairing, which must not change on the way. [chiedi]: one exchange with the PC.
    func sincronizza(_ gettone: () -> String?, _ chiedi: ([String: Any]) async throws -> J, inCorso: Bool, aperto: Bool, ripresa: Bool = false) async -> Bool {
        let sessione = gettone()
        let tutte = inAttesa()
        var corpo: [String: Any] = ["dispositivo": "iPhone", "in_corso": inCorso, "aperto": aperto, "conferma_singola": true, "recupero_confermato": true]
        var attuale: String?, scartoPc: Double?
        let confermate = VisioniConfermate(file: file.deletingPathExtension().appendingPathExtension("confermate.json"))
        let copieConAmbito = await MainActor.run { Scarichi.qui.elenco.contains { $0.ambito != nil } }
        if confermate.haCopie || !tutte.isEmpty || copieConAmbito {
            guard let risposta = try? await chiedi(Ambiti.domanda(inCorso: inCorso, aperto: aperto)),
                  sessione == gettone(), Ambiti.vero(risposta.d["ok"]) else { return false }
            attuale = Ambiti.di(risposta)
            if let q = risposta.d["adesso"] as? NSNumber { scartoPc = q.doubleValue - Date().timeIntervalSince1970 }
            if attuale == Ambiti.ambiguo {
                // A PC that cannot identify itself is accepted only while nothing was ever confirmed for a scope.
                guard risposta.d["recupero_ambito"] is NSNull, !confermate.haCopie else { return false }
            } else if !confermate.preparaAmbito(risposta, &corpo) { return false }
        }
        let mandate = tutte.filter { Ambiti.spetta($0.ambito, attuale) }
        if corpo["recupero_ambito"] != nil, !aperto { corpo["recupero_copia"] = true }  // not during playback
        let adesso = Date().timeIntervalSince1970, mono = Contatore.ora(), scartoOra = scartoPc
        corpo["adesso"] = adesso  // correct clock offset at upload, not at discovery
        corpo["voci"] = mandate.map { v in v.corpo.merging(["quando": v.aOrologio(adesso, mono, Contatore.avvio, scartoOra)]) { _, b in b } }
        guard let r = try? await chiedi(corpo) else { return false }
        let copie = CopiePc(file: file.deletingPathExtension().appendingPathExtension("copie-pc.json"))
        if !ripresa, sessione == gettone(), !Ambiti.vero(r.d["ok"]), let ambito = corpo["recupero_ambito"] as? String,
           ["cliente_piu_recente", "conflitto", "copia_pc_non_disponibile"].contains(r.testo("recupero_stato")), let copia = copie.di(ambito) {
            // The PC went back: it gets its own copy again. Points still waiting are sent afterwards.
            let resa: [String: Any] = ["recupero_ambito": ambito, "recupero_pacchetto": copia, "conferma_singola": true, "recupero_confermato": true,
                                       "adesso": Date().timeIntervalSince1970, "dispositivo": "iPhone", "in_corso": false, "aperto": false, "voci": [[String: Any]]()]
            if let x = try? await chiedi(resa), sessione == gettone(), Ambiti.vero(x.d["ok"]),
               x.ogg("recupero")?.d["ambito"] as? String == ambito, confermate.conserva(x) {
                return await sincronizza(gettone, chiedi, inCorso: inCorso, aperto: aperto, ripresa: true)
            }
        }
        guard sessione == gettone(), Ambiti.vero(r.d["ok"]),
              let indici = r.d["riprova"] as? [NSNumber] else { return false }
        var riprova = Set<Int>()
        for n in indici {
            guard CFGetTypeID(n) != CFBooleanGetTypeID(), n.doubleValue.isFinite,
                  n.doubleValue >= 0, n.doubleValue < Double(mandate.count),
                  n.doubleValue.rounded(.down) == n.doubleValue else { return false }
            riprova.insert(n.intValue)
        }
        guard confermate.confermaAmbito(corpo, r), confermate.conserva(r) else { return false }
        copie.custodisci(r)
        if r.num("adesso") > 0 { try? String(r.num("adesso")).write(to: contatto, atomically: true, encoding: .utf8) }
        let scarto = Date().timeIntervalSince1970 - (r.num("adesso") > 0 ? r.num("adesso") : Date().timeIntervalSince1970)
        for (i, v) in mandate.enumerated() where !riprova.contains(i) && coda[Posto(cosa: v.cosa, ambito: v.ambito)] == v { coda[Posto(cosa: v.cosa, ambito: v.ambito)] = nil }   // ciò che è cambiato intanto resta da mandare
        trattenuti = Set(coda.values.map(\.ambito).filter { !Ambiti.spetta($0, attuale) })
        salva()
        let ancora = Set(coda.values.map(\.cosa)), ambitoOra = attuale, domani = Date().timeIntervalSince1970 + 60
        // Un altro dispositivo è andato più avanti: vale anche per la copia che c'è qui.
        let altri = r.lista("riprese").compactMap { o in Cosa(o).map { (cosa: $0, pos: o.num("pos"), quando: o.num("quando") + scarto, finito: o.si("finito")) } }.filter { !ancora.contains($0.cosa) }
        // A date of here in the future comes from a wrong clock: it must not stop for ever what arrives from the PC.
        // A copy downloaded in one profile does not follow what is watched in another.
        await MainActor.run { for a in altri { Scarichi.qui.ricorda(a.cosa) { if a.quando > ($0.quando > domani ? 0 : $0.quando) + 1, !Ambiti.valido($0.ambito) || $0.ambito == ambitoOra { $0.posizione = a.pos; $0.quando = a.quando; $0.visto = a.finito } } } }
        return true
    }
    private func salva() {
        try? FileManager.default.createDirectory(at: file.deletingLastPathComponent(), withIntermediateDirectories: true)
        try? JSONEncoder().encode(Array(coda.values)).write(to: file, options: .atomic)
    }
}
