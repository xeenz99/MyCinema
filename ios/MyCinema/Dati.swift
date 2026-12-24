import Foundation

/// JSON dal PC, letto con tolleranza: un campo che manca non ferma una pagina. I nomi sono quelli di core/ui_web.py.
struct J {
    let d: [String: Any]
    init(_ d: [String: Any]) { self.d = d }
    func testo(_ k: String) -> String {
        switch d[k] {
        case let s as String: return s
        case let n as NSNumber: return n.stringValue
        default: return ""
        }
    }
    func opz(_ k: String) -> String? { let t = testo(k); return t.isEmpty ? nil : t }
    func intero(_ k: String) -> Int? { (d[k] as? NSNumber)?.intValue }
    func num(_ k: String) -> Double { (d[k] as? NSNumber)?.doubleValue ?? 0 }
    func si(_ k: String) -> Bool { (d[k] as? NSNumber)?.boolValue ?? false }
    func ogg(_ k: String) -> J? { (d[k] as? [String: Any]).map(J.init) }
    func lista(_ k: String) -> [J] { (d[k] as? [Any] ?? []).compactMap { ($0 as? [String: Any]).map(J.init) } }
    func testi(_ k: String) -> [String] { (d[k] as? [Any] ?? []).compactMap { $0 as? String }.filter { !$0.isEmpty } }
}

/// Che cosa si guarda. La chiave è la stessa dell'app Android.
enum Cosa: Hashable, Codable {
    case film(String)
    case episodio(serie: String, st: Int, ep: Int)

    var domanda: [URLQueryItem] {
        switch self {
        case .film(let id): return [URLQueryItem(name: "film", value: id)]
        case .episodio(let s, let st, let ep): return [URLQueryItem(name: "serie", value: s), URLQueryItem(name: "st", value: "\(st)"), URLQueryItem(name: "ep", value: "\(ep)")]
        }
    }
    var corpo: [String: Any] {
        switch self {
        case .film(let id): return ["film": id]
        case .episodio(let s, let st, let ep): return ["serie": s, "st": st, "ep": ep]
        }
    }
    init?(_ o: J) {
        if let f = o.opz("film") { self = .film(f) } else if let s = o.opz("serie"), let st = o.intero("st"), let ep = o.intero("ep") { self = .episodio(serie: s, st: st, ep: ep) } else { return nil }
    }
}

struct Titolo: Identifiable {
    let id, tipo, titolo, anno, voto, trama, motivo: String
    let poster, sfondo: String?
    let generi: [String]
    let visto, online: Bool
    let visti, totale, pct: Int
    let tmdb: Int?
    let aggiunto: Double
    var film: Bool { tipo == "film" }
    var chiave: String { tipo + "/" + (id.isEmpty ? "\(tmdb ?? 0)" : id) }
    var finito: Bool { film ? visto : totale > 0 && visti >= totale }
    var pagina: Pagina? { online ? nil : film ? .film(id) : .serie(id) }

    init(_ o: J) {
        id = o.testo("id"); tipo = o.opz("tipo") ?? o.opz("gruppo") ?? "film"; titolo = o.testo("titolo"); anno = o.testo("anno"); voto = o.testo("voto")
        trama = o.testo("trama"); motivo = o.testo("motivo"); poster = o.opz("poster"); sfondo = o.opz("sfondo"); generi = o.testi("generi")
        visto = o.si("visto"); online = o.si("online") || o.testo("id").isEmpty; visti = o.intero("visti") ?? 0; totale = o.intero("totale") ?? 0
        pct = min(100, max(0, o.intero("percentuale") ?? 0)); tmdb = o.intero("tmdb"); aggiunto = o.num("aggiunto")
    }
}

struct Ripresa: Identifiable {
    let cosa: Cosa
    let titolo, sotto: String
    let poster, sfondo: String?
    let pct, resto, punto: Int
    let puoiGuardare: Bool
    var id: Cosa { cosa }

    init?(_ o: J) {
        guard let c = Cosa(o) else { return nil }
        cosa = c; titolo = o.testo("titolo"); poster = o.opz("poster"); sfondo = o.opz("sfondo")
        pct = min(100, max(0, o.intero("pct") ?? 0)); resto = o.intero("resto") ?? 0; punto = o.intero("punto_s") ?? 0; puoiGuardare = o.si("puoi_guardare")
        if case .episodio(_, let st, let ep) = c { sotto = sigla(o.intero("st_visuale") ?? st, o.intero("ep_visuale") ?? ep) } else { sotto = "" }
    }
    var nome: String { sotto.isEmpty ? titolo : titolo + " · " + sotto }
}

struct Home {
    let evidenza, uscita, nuovi, serie, anime, film: [Titolo]
    let continua: [Ripresa]
    var vuota: Bool { serie.isEmpty && anime.isEmpty && film.isEmpty }
    var tutti: [Titolo] { serie + anime + film }
}

enum EsitoHome {
    case pronta(Home), inLettura(String), daConfigurare, guasta(String)
    init(_ o: J) {
        guard o.si("pronta") else {
            self = o.si("primo_avvio") ? .daConfigurare : o.d["errore"] != nil ? .guasta(o.testo("errore")) : .inLettura(o.testo("messaggio"))
            return
        }
        func t(_ k: String) -> [Titolo] { o.lista(k).map(Titolo.init) }
        self = .pronta(Home(evidenza: t("evidenza"), uscita: t("uscita"), nuovi: t("nuovi"), serie: t("serie"), anime: t("anime"), film: t("film"), continua: o.lista("continua").compactMap(Ripresa.init)))
    }
}

struct ParteSaga: Identifiable {
    let id = UUID()
    let titolo, anno: String
    let poster: String?
    let hai, visto, questo: Bool
}

struct SchedaFilm {
    let base: Titolo
    let durata: Int?
    let gruppi: [(nome: String, parti: [ParteSaga])]
    init(_ o: J) throws {
        if let e = o.opz("errore") { throw Guasto.risposta(e) }
        base = Titolo(o); durata = o.intero("durata")
        gruppi = ["saga", "collegati"].compactMap { k -> (nome: String, parti: [ParteSaga])? in
            guard let g = o.ogg(k) else { return nil }
            let p = g.lista("parti").map { ParteSaga(titolo: $0.testo("titolo"), anno: $0.testo("anno"), poster: $0.opz("poster"), hai: $0.si("hai"), visto: $0.si("visto"), questo: $0.si("questo")) }
            return p.isEmpty ? nil : (g.testo("nome"), p)
        }
    }
}

struct Episodio: Identifiable {
    /// [n] è il numero da mostrare; st ed ep quelli con cui il PC conosce il file.
    let n, st, ep, pct: Int
    let titolo, trama, data: String
    let durata: Int?
    let immagine: String?
    let hai, visto, arrivo: Bool
    var id: String { "\(st)x\(ep)" }
}

struct Stagione: Identifiable {
    let n, visti, totale: Int
    let episodi: [Episodio]
    var id: Int { n }
}

struct SchedaSerie {
    let base: Titolo
    let stagioni: [Stagione]
    let daVedere: (st: Int, ep: Int, stFile: Int, epFile: Int, aMeta: Bool)?
    init(_ o: J) throws {
        if let e = o.opz("errore") { throw Guasto.risposta(e) }
        base = Titolo(o)
        // Quando il catalogo divide le stagioni in un altro modo si mostra quello, ma si guarda e si segna con i numeri del file.
        let vista = o.ogg("visualizzazione_stagioni") ?? o
        stagioni = vista.lista("stagioni").map { s -> Stagione in
            let n = s.intero("n") ?? 0
            return Stagione(n: n, visti: s.intero("visti") ?? 0, totale: s.intero("totale") ?? 0, episodi: s.lista("episodi").map { e -> Episodio in
                let numero = e.intero("n") ?? 0
                return Episodio(n: numero, st: e.intero("st_canonica") ?? n, ep: e.intero("ep_canonico") ?? numero, pct: min(100, max(0, e.intero("pct") ?? 0)), titolo: e.testo("titolo"),
                                trama: e.testo("trama"), data: e.testo("data"), durata: e.intero("durata"), immagine: e.opz("immagine"), hai: e.si("hai"), visto: e.si("visto"), arrivo: e.si("arrivo"))
            })
        }
        if let p = vista.ogg("prossimo_da_vedere"), let st = p.intero("st"), let ep = p.intero("ep") {
            daVedere = (st, ep, p.intero("st_canonica") ?? st, p.intero("ep_canonico") ?? ep, p.si("a_meta"))
        } else { daVedere = nil }
    }
}

struct Traccia: Identifiable, Equatable {
    let indice: Int
    let nome, lingua: String
    let forzati: Bool
    var id: Int { indice }
}
struct Segmento: Equatable { let tipo: String; let inizio, fine: Double }

struct Video {
    let sessione, flusso: String
    let durata, posizione: Double
    let audio, sottotitoli: [Traccia]
    let audioScelto: Int?
    let sottotitoloScelto: Int?
    var segmenti: [Segmento]
    let prossimo: (st: Int, ep: Int)?
    let salto, prossimoDopo: Int
    let saltaSigle: Bool

    init(_ o: J) throws {
        let f = o.opz("flusso_completo") ?? o.testo("flusso")   // con i sottotitoli dentro al flusso
        guard f.hasPrefix("/api/video/") || f.hasPrefix("/api/scarica?") else { throw Guasto.risposta(o.opz("errore") ?? "flusso") }
        flusso = f; sessione = o.testo("sessione"); durata = o.num("durata_secondi"); posizione = o.num("posizione_secondi")
        let dentro = o.ogg("tracce") ?? o
        func t(_ k: String) -> [J] { dentro.lista(k).filter { !$0.si("immagine") } }
        func traccia(_ x: J) -> Traccia {
            Traccia(indice: x.intero("indice") ?? -1, nome: Regole.nomeTraccia(x.opz("titolo") ?? "", x.testo("lingua")), lingua: x.testo("lingua"), forzati: x.si("forzati"))
        }
        audio = t("audio").map(traccia); sottotitoli = t("sottotitoli").map(traccia)
        audioScelto = o.intero("audio_selezionato") ?? t("audio").first { $0.si("preferita") }?.intero("indice")
        sottotitoloScelto = t("sottotitoli").first { $0.si("predefinito") }?.intero("indice")
        segmenti = Video.segmenti(o)
        prossimo = o.ogg("prossimo").flatMap { p in p.intero("st").flatMap { st in p.intero("ep").map { (st, $0) } } }
        let c = o.ogg("comandi")
        salto = c?.intero("salto") ?? 10; prossimoDopo = c?.intero("prossimo_dopo") ?? 10; saltaSigle = c?.si("salta_sigle") ?? false
    }
    static func segmenti(_ o: J) -> [Segmento] { o.lista("segmenti").map { Segmento(tipo: $0.testo("tipo"), inizio: $0.num("inizio"), fine: $0.num("fine")) }.filter { $0.fine > $0.inizio } }
}

func sigla(_ st: Int, _ ep: Int) -> String { String(format: "S%02dE%02d", st, ep) }
func orologio(_ s: Double) -> String {
    let n = Int(max(0, s.isFinite ? s : 0))
    return n >= 3600 ? String(format: "%d:%02d:%02d", n / 3600, n / 60 % 60, n % 60) : String(format: "%d:%02d", n / 60, n % 60)
}
func semplice(_ t: String) -> String { t.folding(options: [.diacriticInsensitive, .caseInsensitive], locale: nil).trimmingCharacters(in: .whitespaces) }
func cercaTitoli(_ titoli: [Titolo], _ testo: String) -> [Titolo] {
    let parole = semplice(testo).split(separator: " ")
    guard let prima = parole.first else { return [] }
    return titoli.filter { t in let x = semplice(t.titolo + " " + t.anno); return parole.allSatisfy { x.contains($0) } }
        .sorted { a, b in semplice(a.titolo).hasPrefix(prima) && !semplice(b.titolo).hasPrefix(prima) }
}

/// Decisioni del player, le stesse dell'app Android e della TV.
enum Regole {
    /// Cosa legge un iPhone. «apple»: contenitori MP4 e MOV, il resto lo prepara il PC.
    static let dispositivo = "h264,hevc,aac,ac3,eac3,mp3,alac,apple"
    static func daSaltare(_ s: [Segmento], _ pos: Double, ultimo: Bool) -> Segmento? {
        s.first { ($0.tipo == "sigla" || $0.tipo == "riassunto" || ultimo && $0.tipo == "coda") && pos >= $0.inizio && pos < $0.fine - 1 }
    }
    static func allaFine(_ s: Segmento, _ durata: Double) -> Bool { s.tipo == "coda" && durata > 0 && durata - s.fine < 15 }
    static func mostraProssimo(_ s: [Segmento], _ pos: Double, _ durata: Double) -> Bool {
        guard durata > 0, pos < durata else { return durata > 0 }
        if let coda = s.first(where: { $0.tipo == "coda" }) { return pos >= coda.inizio }
        return durata - pos <= 30
    }
    static func contoAllaRovescia(_ s: [Segmento], _ pos: Double, finito: Bool) -> Bool { finito || s.contains { $0.tipo == "coda" && pos >= $0.inizio && pos < $0.fine } }
    static func finito(_ pos: Double, _ durata: Double) -> Bool { durata > 0 && pos >= durata * 0.9 }
    static func nomeTraccia(_ nome: String, _ lingua: String) -> String {
        let esteso = lingua.isEmpty || lingua == "und" ? nil : Lingua.locale.localizedString(forLanguageCode: lingua)?.capitalized
        guard let e = esteso else { return nome.isEmpty ? tr("Traccia", "Track") : nome }
        return nome.isEmpty || nome.lowercased() == e.lowercased() ? e : e + " · " + nome
    }
}
