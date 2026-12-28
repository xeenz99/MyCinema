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
    func apri() async throws { biglietto = try await chiedi("/api/biglietto").testo("b") }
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

/// Un punto raggiunto su questo iPhone.
struct Visione: Codable, Equatable {
    let cosa: Cosa
    let pos, durata, quando: Double
    let finito: Bool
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
            archivio[ambito] = ["revisione": revisione, "impronta": impronta, "voci": voci]
            let dati = try JSONSerialization.data(withJSONObject: archivio)
            guard dati.count <= 512000 else { return false }
            try FileManager.default.createDirectory(at: file.deletingLastPathComponent(), withIntermediateDirectories: true)
            try dati.write(to: file, options: .atomic)
            return try Data(contentsOf: file) == dati
        } catch { return false }
    }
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
    func annota(_ cosa: Cosa, _ pos: Double, _ durata: Double, finito: Bool? = nil) async {
        coda[cosa] = Visione(cosa: cosa, pos: pos, durata: durata, quando: Date().timeIntervalSince1970, finito: finito ?? Regole.finito(pos, durata))
        salva()
        let p = pos, d = durata, f = coda[cosa]?.finito ?? false, q = coda[cosa]?.quando ?? 0
        await MainActor.run { Scarichi.qui.ricorda(cosa) { $0.posizione = p; if d > 0 { $0.durata = d }; $0.visto = f; $0.quando = q } }
    }
    @discardableResult func sincronizza(_ pc: Pc, inCorso: Bool = false, aperto: Bool = false) async -> Bool {
        let sessione = pc.gettone
        let mandate = inAttesa()
        var corpo: [String: Any] = ["adesso": Date().timeIntervalSince1970, "dispositivo": "iPhone", "in_corso": inCorso, "aperto": aperto, "conferma_singola": true, "recupero_confermato": true, "voci": mandate.map(\.corpo)]
        let confermate = VisioniConfermate(file: file.deletingPathExtension().appendingPathExtension("confermate.json"))
        if confermate.haCopie {
            let scoperta: [String: Any] = ["recupero_ambito_solo": true, "conferma_singola": true, "recupero_confermato": true,
                                           "adesso": Date().timeIntervalSince1970, "dispositivo": "iPhone",
                                           "in_corso": inCorso, "aperto": aperto, "voci": [[String: Any]]()]
            guard let risposta = try? await pc.chiedi("/api/posizioni", corpo: scoperta),
                  sessione == pc.gettone, confermate.preparaAmbito(risposta, &corpo) else { return false }
        }
        corpo["adesso"] = Date().timeIntervalSince1970  // correct clock offset at upload, not at discovery
        guard let r = try? await pc.chiedi("/api/posizioni", corpo: corpo) else { return false }
        guard sessione == pc.gettone, let ok = r.d["ok"] as? NSNumber,
              CFGetTypeID(ok) == CFBooleanGetTypeID(), ok.boolValue,
              let indici = r.d["riprova"] as? [NSNumber] else { return false }
        var riprova = Set<Int>()
        for n in indici {
            guard CFGetTypeID(n) != CFBooleanGetTypeID(), n.doubleValue.isFinite,
                  n.doubleValue >= 0, n.doubleValue < Double(mandate.count),
                  n.doubleValue.rounded(.down) == n.doubleValue else { return false }
            riprova.insert(n.intValue)
        }
        guard confermate.confermaAmbito(corpo, r), confermate.conserva(r) else { return false }
        let scarto = Date().timeIntervalSince1970 - (r.num("adesso") > 0 ? r.num("adesso") : Date().timeIntervalSince1970)
        for (i, v) in mandate.enumerated() where !riprova.contains(i) && coda[v.cosa] == v { coda[v.cosa] = nil }   // ciò che è cambiato intanto resta da mandare
        salva()
        // Un altro dispositivo è andato più avanti: vale anche per la copia che c'è qui.
        let altri = r.lista("riprese").compactMap { o in Cosa(o).map { (cosa: $0, pos: o.num("pos"), quando: o.num("quando") + scarto, finito: o.si("finito")) } }.filter { coda[$0.cosa] == nil }
        await MainActor.run { for a in altri { Scarichi.qui.ricorda(a.cosa) { if a.quando > $0.quando + 1 { $0.posizione = a.pos; $0.quando = a.quando; $0.visto = a.finito } } } }
        return true
    }
    private func salva() {
        try? FileManager.default.createDirectory(at: file.deletingLastPathComponent(), withIntermediateDirectories: true)
        try? JSONEncoder().encode(Array(coda.values)).write(to: file, options: .atomic)
    }
}
