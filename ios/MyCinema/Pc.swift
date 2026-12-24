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
    static let rete: URLSession = {
        let c = URLSessionConfiguration.ephemeral
        c.httpShouldSetCookies = false; c.httpCookieAcceptPolicy = .never; c.timeoutIntervalForRequest = 30; c.waitsForConnectivity = false
        c.urlCache = URLCache(memoryCapacity: 20 << 20, diskCapacity: 0)
        return URLSession(configuration: c, delegate: SenzaRinvii(), delegateQueue: nil)
    }()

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
        do { (dati, risposta) = try await Pc.rete.data(for: r) } catch let e as URLError where e.code == .cancelled { throw CancellationError() } catch is CancellationError { throw CancellationError() } catch { ultimoGuasto = percorso + ": \(error as NSError)"; throw Guasto.assente }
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
    func apri() async throws { biglietto = try await chiedi("/api/biglietto").testo("b") }
    func media(_ percorso: String?) -> URL? {
        guard let p = percorso, p.hasPrefix("/"), !p.hasPrefix("//") else { return nil }
        let ha = p.range(of: #"[?&]b="#, options: .regularExpression) != nil
        return URL(string: origine + p + (ha ? "" : (p.contains("?") ? "&" : "?") + "b=" + biglietto))
    }

    func home() async throws -> EsitoHome { EsitoHome(try await chiedi("/api/home")) }
    func film(_ id: String) async throws -> SchedaFilm { try SchedaFilm(try await chiedi("/api/film", [URLQueryItem(name: "id", value: id)])) }
    func serie(_ id: String) async throws -> SchedaSerie { try SchedaSerie(try await chiedi("/api/serie", [URLQueryItem(name: "id", value: id)])) }
    func segna(_ cosa: Cosa, _ visto: Bool) async throws -> Bool { try await chiedi("/api/visto", corpo: cosa.corpo.merging(["visto": visto]) { a, _ in a }).si("ok") }

    func video(_ cosa: Cosa, posizione: Double?, audio: Int?, converti: Bool, larghezza: Int) async throws -> Video {
        var q = cosa.domanda + [URLQueryItem(name: "dispositivo", value: Regole.dispositivo), URLQueryItem(name: "larghezza", value: "\(larghezza)")]
        if let p = posizione { q.append(URLQueryItem(name: "posizione", value: String(format: "%.1f", p))) }
        if let a = audio { q.append(URLQueryItem(name: "audio", value: "\(a)")) }
        if converti { q.append(URLQueryItem(name: "converti", value: "1")) }
        return try Video(try await chiedi("/api/riproduci", q, attesa: 90))   // il primo avvio di FFmpeg può essere lento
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

/// Un punto raggiunto su questo iPhone.
struct Visione: Codable, Equatable {
    let cosa: Cosa
    let pos, durata, quando: Double
    let finito: Bool
    var corpo: [String: Any] { cosa.corpo.merging(["pos": pos, "durata": durata, "quando": quando, "finito": finito]) { a, _ in a } }
}

/// Quello che si guarda qui, finché MyCinema sul PC non lo sa. Resta anche se il PC è spento o l'app viene chiusa.
actor Visioni {
    static let qui = Visioni(FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("visioni.json"))
    private let file: URL
    private var coda: [Cosa: Visione] = [:]
    init(_ file: URL) {
        self.file = file
        for v in (try? JSONDecoder().decode([Visione].self, from: Data(contentsOf: file))) ?? [] { coda[v.cosa] = v }
    }
    func inAttesa() -> [Visione] { Array(coda.values) }
    func annota(_ cosa: Cosa, _ pos: Double, _ durata: Double, finito: Bool? = nil) {
        coda[cosa] = Visione(cosa: cosa, pos: pos, durata: durata, quando: Date().timeIntervalSince1970, finito: finito ?? Regole.finito(pos, durata))
        salva()
    }
    @discardableResult func sincronizza(_ pc: Pc, inCorso: Bool = false, aperto: Bool = false) async -> Bool {
        let mandate = inAttesa()
        let corpo: [String: Any] = ["adesso": Date().timeIntervalSince1970, "dispositivo": "iPhone", "in_corso": inCorso, "aperto": aperto, "voci": mandate.map(\.corpo)]
        guard (try? await pc.chiedi("/api/posizioni", corpo: corpo)) != nil else { return false }
        for v in mandate where coda[v.cosa] == v { coda[v.cosa] = nil }   // ciò che è cambiato intanto resta da mandare
        salva()
        return true
    }
    private func salva() {
        try? FileManager.default.createDirectory(at: file.deletingLastPathComponent(), withIntermediateDirectories: true)
        try? JSONEncoder().encode(Array(coda.values)).write(to: file, options: .atomic)
    }
}
