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
    let generi, attori: [String]
    let perCercare = PerCercare()
    let visto, online: Bool
    let visti, totale, pct: Int
    let tmdb: Int?
    let aggiunto: Double
    var film: Bool { tipo == "film" }
    var chiave: String { tipo + "/" + (id.isEmpty ? "\(tmdb ?? 0)" : id) }
    var finito: Bool { film ? visto : totale > 0 && visti >= totale }
    var pagina: Pagina? { online ? tmdb.map { Pagina.online((film ? "film-" : "serie-") + "\($0)") } : film ? .film(id) : .serie(id) }

    init(_ o: J) {
        id = o.testo("id"); tipo = o.opz("tipo") ?? o.opz("gruppo") ?? "film"; titolo = o.testo("titolo"); anno = o.testo("anno"); voto = o.testo("voto")
        trama = o.testo("trama"); motivo = o.testo("motivo"); poster = o.opz("poster"); sfondo = o.opz("sfondo"); generi = o.testi("generi"); attori = o.testi("attori")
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
    func corrisponde(_ t: Titolo) -> Bool {
        guard !t.online else { return false }
        switch cosa {
        case .film(let id): return t.film && t.id == id
        case .episodio(let id, _, _): return !t.film && t.id == id
        }
    }
    var etichetta: String {
        if !sotto.isEmpty { return (punto > 0 ? tr("Riprendi ", "Resume ") : tr("Guarda ", "Watch ")) + sotto }
        return punto > 0 ? tr("Riprendi", "Resume") + " " + orologio(Double(punto)) : tr("Guarda", "Watch")
    }
}

struct Home {
    let evidenza, uscita, nuovi, serie, anime, film: [Titolo]
    let continua: [Ripresa]
    /// I film in coda, nell'ordine scelto sul PC.
    var coda: [Titolo] = []
    var riprese: [Ripresa]? = nil
    var punti: [Ripresa] { riprese ?? continua }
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
        self = .pronta(Home(evidenza: t("evidenza"), uscita: t("uscita"), nuovi: t("nuovi"), serie: t("serie"), anime: t("anime"), film: t("film"), continua: o.lista("continua").compactMap(Ripresa.init), coda: t("coda"), riprese: o.d["riprese"] == nil ? nil : o.lista("riprese").compactMap(Ripresa.init)))
    }
}

struct ParteSaga: Identifiable {
    let id = UUID()
    let titolo, anno: String
    let tmdb: Int?
    let poster: String?
    let hai, visto, questo: Bool
    var prossimo = false
    /// Una serie tra i film collegati: [id] se è in libreria.
    var serie = false, idSerie: String?
    /// Come si mette in «Da recuperare», e se c'è già.
    var voce: [String: Any]?, inLista = false
    var pagina: Pagina? { idSerie.map(Pagina.serie) ?? tmdb.map { .online((serie ? "serie-" : "film-") + String($0)) } }
}

struct SchedaFilm {
    let base: Titolo
    let durata: Int?
    let gruppi: [GruppoCollegati]
    /// Pollice su (1), giù (-1) o niente.
    let giudizio: Int, inCoda: Bool
    init(_ o: J) throws {
        if let e = o.opz("errore") { throw Guasto.risposta(e) }
        base = Titolo(o); durata = o.intero("durata"); giudizio = o.intero("giudizio") ?? 0; inCoda = o.si("in_coda")
        gruppi = gruppiCollegati(o, ["saga", "collegati", "altre"])
    }
}

typealias GruppoCollegati = (nome: String, parti: [ParteSaga])
/// Le righe dei titoli collegati: dentro la scheda di un film, o dalla richiesta a parte per serie e titoli online.
func gruppiCollegati(_ o: J, _ chiavi: [String] = ["collegati", "altre"]) -> [GruppoCollegati] {
    chiavi.compactMap { k -> GruppoCollegati? in
        guard let g = o.ogg(k) else { return nil }
        let p = g.lista("parti").map { x -> ParteSaga in
            let serie = x.testo("tipo") == "serie"
            return ParteSaga(titolo: x.testo("titolo"), anno: x.testo("anno"), tmdb: serie ? x.intero("tmdb") : x.ogg("voce")?.intero("tmdb_id"), poster: x.opz("poster"), hai: x.si("hai"), visto: x.si("visto"), questo: x.si("questo"), prossimo: x.si("prossimo"), serie: serie, idSerie: x.opz("serie"), voce: x.ogg("voce")?.d, inLista: x.si("in_lista"))
        }
        return p.isEmpty ? nil : (g.testo("nome"), p)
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
    let giudizio: Int, storia: Bool
    /// Il vero prossimo, quando non è sul PC, e quanti ne mancano prima di quello proposto.
    let mancaPrima: (st: Int, ep: Int, quanti: Int)?
    init(_ o: J) throws {
        if let e = o.opz("errore") { throw Guasto.risposta(e) }
        base = Titolo(o); giudizio = o.intero("giudizio") ?? 0; storia = o.si("storia")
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
        if let m = vista.ogg("manca_prima"), let st = m.intero("st"), let ep = m.intero("ep") { mancaPrima = (st, ep, m.intero("quanti") ?? 1) } else { mancaPrima = nil }
    }
}

struct Traccia: Identifiable, Equatable, Codable {
    /// Da 1000 in su: un file accanto al video, da leggere a [url].
    let indice: Int
    let nome, lingua: String
    let forzati: Bool
    var url: String?
    var id: Int { indice }
}
/// Fogli da [colonne]×[righe] immagini, una ogni [passo] secondi.
/// One optional metadata request per playback opening; retry only on demand after a missing response.
final class RichiestaAnteprime {
    private var attiva = true
    private var attesa = false
    private var pronta = false
    private var riprovaDa: TimeInterval = 0

    func inizia(_ ora: TimeInterval) -> Bool {
        guard attiva, !attesa, !pronta, ora >= riprovaDa else { return false }
        attesa = true
        return true
    }

    func termina(_ ora: TimeInterval, disponibile: Bool) -> Bool {
        guard attiva, attesa else { return false }
        attesa = false
        pronta = disponibile
        riprovaDa = ora + 15
        return disponibile
    }

    func chiudi() { attiva = false }
}

struct Anteprime {
    let passo, largo, alto, colonne, righe, fogli: Int
    let url: String
    init?(_ o: J, _ url: String) {
        let v = ["passo", "largo", "alto", "colonne", "righe", "fogli"].map { o.intero($0) ?? 0 }
        guard v.allSatisfy({ $0 > 0 }) else { return nil }
        passo = v[0]; largo = v[1]; alto = v[2]; colonne = v[3]; righe = v[4]; fogli = v[5]; self.url = url
    }
    func punto(_ secondi: Double) -> (foglio: Int, x: Int, y: Int) {
        let quante = colonne * righe, n = min(max(0, Int(secondi) / passo), fogli * quante - 1), i = n % quante
        return (n / quante, i % colonne * largo, i / colonne * alto)
    }
}
struct Segmento: Equatable, Codable { let tipo: String; let inizio, fine: Double }

struct Video {
    let sessione, flusso: String
    let durata, posizione: Double
    let audio, sottotitoli: [Traccia]
    let audioScelto: Int?
    let sottotitoloScelto: Int?
    var segmenti: [Segmento]
    let prossimo: (st: Int, ep: Int)?
    /// Quanti episodi non visti si salterebbero andando al prossimo: se ce ne sono non parte da solo.
    let saltati: Int
    let salto, prossimoDopo: Int
    let saltaSigle: Bool
    /// Dopo una pausa lunga si riprende qualche secondo prima.
    var tornaIndietro = true
    /// Mbit/s a cui il PC lo prepara perché la rete non regge il file com'è; 0 se non serve.
    let banda: Double
    /// «4K», «1080p»: how big the file is.
    let misuraFile: String
    /// Secondi di cui spostare i sottotitoli di questo file, ricordati dal PC. nil: un PC che non lo sa fare, o la copia sul telefono.
    var scartoSub: Double?
    /// The scope of the profile that opened it (see Ambiti).
    var ambito: String?

    init(_ o: J) throws {
        ambito = Ambiti.di(o)
        let f = o.opz("flusso_completo") ?? o.testo("flusso")   // con i sottotitoli dentro al flusso
        guard f.hasPrefix("/api/video/") || f.hasPrefix("/api/scarica?") else { throw Guasto.risposta(o.opz("errore") ?? "flusso") }
        flusso = f; sessione = o.testo("sessione"); durata = o.num("durata_secondi"); posizione = o.num("posizione_secondi")
        let dentro = o.ogg("tracce") ?? o
        func t(_ k: String) -> [J] { dentro.lista(k).filter { !$0.si("immagine") } }
        let accanto = o.lista("esterni").enumerated().compactMap { n, x -> (Traccia, Bool)? in
            guard let u = x.opz("url"), u.hasPrefix("/api/sottotitolo?") else { return nil }
            return (Traccia(indice: 1000 + n, nome: Regole.nomeTraccia(x.testo("titolo"), x.testo("lingua")), lingua: x.testo("lingua"), forzati: x.si("forzati"), url: u), x.si("predefinito"))
        }
        audio = t("audio").map(Video.traccia); sottotitoli = t("sottotitoli").map(Video.traccia) + accanto.map(\.0)
        audioScelto = o.intero("audio_selezionato") ?? t("audio").first { $0.si("preferita") }?.intero("indice")
        sottotitoloScelto = t("sottotitoli").first { $0.si("predefinito") }?.intero("indice") ?? accanto.first(where: \.1)?.0.indice
        segmenti = Video.segmenti(o)
        saltati = o.ogg("prossimo")?.intero("saltati") ?? 0
        prossimo = o.ogg("prossimo").flatMap { p in p.intero("st").flatMap { st in p.intero("ep").map { (st, $0) } } }
        let c = o.ogg("comandi")
        salto = c?.intero("salto") ?? 10; prossimoDopo = c?.intero("prossimo_dopo") ?? 10; saltaSigle = c?.si("salta_sigle") ?? false; tornaIndietro = c?.d["torna_indietro"] == nil || c?.si("torna_indietro") == true; banda = o.num("banda"); misuraFile = o.testo("misura_file")
        scartoSub = c?.d["sottotitoli_scarto"] == nil ? nil : c?.num("sottotitoli_scarto")
    }
    /// Un video che sta sul telefono: nessuna sessione con il PC.
    @MainActor init(_ s: Scaricato) {
        ambito = s.ambito; flusso = ""; sessione = ""; durata = s.durata; posizione = s.visto ? 0 : s.posizione; audio = s.audio; sottotitoli = s.sottotitoli
        audioScelto = (s.audio.first { $0.lingua.hasPrefix(Lingua.codice) } ?? s.audio.first)?.indice; sottotitoloScelto = nil
        segmenti = s.segmenti; saltati = 0; prossimo = Scarichi.qui.dopo(s).map { ($0.st, $0.ep) }; salto = 10; prossimoDopo = 10; saltaSigle = UserDefaults.standard.bool(forKey: "pc_salta_sigle"); banda = 0; misuraFile = ""
    }
    static func traccia(_ x: J) -> Traccia {
        Traccia(indice: x.intero("indice") ?? -1, nome: Regole.nomeTraccia(x.testo("titolo"), x.testo("lingua")), lingua: x.testo("lingua"), forzati: x.si("forzati"))
    }
    static func segmenti(_ o: J) -> [Segmento] { o.lista("segmenti").map { Segmento(tipo: $0.testo("tipo"), inizio: $0.num("inizio"), fine: $0.num("fine")) }.filter { $0.fine > $0.inizio } }
}

/// Un titolo in un elenco: sul PC se ha un link («#/film/id»), altrimenti trovato online.
struct Voce: Identifiable {
    let id = UUID()
    let titolo, anno, tipo, sotto, motivo, trama, chiave: String
    let poster: String?
    let visto, inLista, sulPc: Bool
    let perche: [String]
    let pagina: Pagina?
    init(_ o: J) {
        let v = o.ogg("voce"), t = o.opz("tipo") ?? v?.testo("tipo") ?? "", link = Pagina(link: o.testo("link"))
        titolo = o.testo("titolo"); anno = o.testo("anno"); tipo = t; sotto = o.testo("ruolo"); motivo = o.testo("motivo"); trama = o.testo("trama"); chiave = o.testo("chiave")
        poster = o.opz("poster"); visto = o.si("visto"); inLista = o.si("in_lista"); perche = o.testi("perche"); sulPc = link != nil
        pagina = link ?? (o.intero("tmdb") ?? v?.intero("tmdb_id")).map { .online((t == "film" ? "film-" : "serie-") + "\($0)") }
    }
}
struct Persona: Identifiable {
    let id: Int
    let nome, sotto: String
    let foto: String?
    init(_ o: J, _ sotto: String) { id = o.intero("id") ?? 0; nome = o.testo("nome"); self.sotto = o.testo(sotto); foto = o.opz("foto") }
}
struct Ricerca {
    let persone: [Persona]
    let saghe: [(nome: String, parti: [Voce])]
    let titoli: [Voce]
    let tmdb: Bool
    var vuota: Bool { persone.isEmpty && saghe.isEmpty && titoli.isEmpty }
    init(_ o: J) {
        persone = o.lista("persone").map { Persona($0, "mestiere") }; saghe = o.lista("saghe").map { ($0.testo("nome"), $0.lista("parti").map(Voce.init)) }
        titoli = o.lista("titoli").map(Voce.init); tmdb = o.d["tmdb"] == nil || o.si("tmdb")
    }
}
struct SchedaOnline {
    let base: Titolo
    let durata: Int?
    let pagina: Pagina?
    let inLista: Bool
    let voce: [String: Any]?
    let stagioni: [String]
    init(_ o: J) throws {
        if let e = o.opz("errore") { throw Guasto.risposta(e) }
        base = Titolo(o); durata = o.intero("durata"); pagina = Pagina(link: o.testo("link")); inLista = o.si("in_lista"); voce = o.ogg("voce")?.d
        stagioni = o.lista("stagioni").map { s in [s.testo("nome"), tr("\(s.intero("episodi") ?? 0) episodi", "\(s.intero("episodi") ?? 0) episodes"), s.testo("anno")].filter { !$0.isEmpty }.joined(separator: "  ·  ") }
    }
}
struct SchedaPersona {
    let nome, bio, nascita: String
    let foto: String?
    let gruppi: [(nome: String, voci: [Voce])]
    init(_ o: J) throws {
        if let e = o.opz("errore") { throw Guasto.risposta(e) }
        nome = o.testo("nome"); bio = o.testo("bio"); foto = o.opz("foto"); nascita = [o.testo("nascita"), o.testo("luogo")].filter { !$0.isEmpty }.joined(separator: " · ")
        gruppi = o.lista("gruppi").map { ($0.testo("titolo"), $0.lista("voci").map(Voce.init)) }.filter { !$0.1.isEmpty }
    }
}
struct Uscita: Identifiable {
    let id = UUID()
    let iso, giorno, quando, serie, chi, titolo: String
    let st, ep: Int
    let poster: String?
    /// Di quello che non hai: «per_te», «popolare» o «cinema»; [rif] è la sua scheda, «serie-123».
    let extra, rif: String?
    let film: Bool
    var pagina: Pagina { rif.map { .online($0) } ?? .serie(chi) }
    init(_ o: J) {
        extra = o.opz("extra"); rif = o.opz("rif"); film = o.si("film")
        iso = o.testo("iso"); giorno = o.testo("data"); quando = o.testo("quando"); serie = o.testo("serie"); chi = o.testo("id"); titolo = o.testo("titolo")
        st = o.intero("st") ?? 0; ep = o.intero("ep") ?? 0; poster = o.opz("poster")
    }
}
/// Una serie con episodi usciti da più di un mese che sul PC non ci sono.
struct Mancante: Identifiable {
    let id, titolo, stagioni: String
    let n, hai, usciti: Int
    let poster: String?
    var pct: Int { usciti > 0 ? min(100, hai * 100 / usciti) : 0 }
    init(_ o: J) {
        id = o.testo("id"); titolo = o.testo("titolo"); stagioni = o.testo("stagioni"); poster = o.opz("poster")
        n = o.intero("n") ?? 0; hai = o.intero("hai") ?? 0; usciti = o.intero("usciti") ?? 0
    }
}
struct Calendario {
    let arrivo, recenti: [Uscita]
    let prima: [Mancante]
    /// Le uscite consigliate, come sul PC; nil se il PC è di una versione che non le manda.
    let consigli: Bool?
    let cerca: Bool
    init(_ o: J) {
        consigli = o.d["consigli"] == nil ? nil : o.si("consigli"); cerca = o.si("consigli_in_arrivo")
        arrivo = o.lista(o.d["arrivo_tutto"] == nil ? "arrivo" : "arrivo_tutto").map(Uscita.init); recenti = o.lista("recenti").map(Uscita.init)
        prima = o.lista("mancanti_prima").map(Mancante.init)
    }
    /// Una riga di titolo per ogni giorno, nell'ordine del PC.
    static func giorni(_ l: [Uscita]) -> [(iso: String, voci: [Uscita])] {
        var out: [(iso: String, voci: [Uscita])] = []
        for u in l { if let n = out.firstIndex(where: { $0.iso == u.iso }) { out[n].voci.append(u) } else { out.append((u.iso, [u])) } }
        return out
    }
}
struct DaRecuperare: Identifiable {
    let nome, sotto, episodi: String
    let poster: String?
    let ids: [String]
    let pagina: Pagina?
    var id: String { nome + ids.joined() }
    init(_ o: J) {
        nome = o.testo("nome"); sotto = o.testo("sotto"); poster = o.opz("poster"); ids = o.testi("ids"); episodi = o.lista("episodi").map { $0.testo("testo") }.joined(separator: ", ")
        pagina = o.intero("tmdb").map { .online((o.testo("tipo") == "film" ? "film-" : "serie-") + "\($0)") }
    }
}

/// Un file WebVTT letto per intero: (da, a, testo) in secondi, in ordine.
func battute(_ vtt: String) -> [(da: Double, a: Double, testo: String)] {
    func secondi(_ t: Substring) -> Double? {
        let p = t.split(separator: ":").map { Double($0) }
        return p.contains { $0 == nil } || p.isEmpty ? nil : p.reduce(0) { $0 * 60 + $1! }
    }
    return vtt.replacingOccurrences(of: "\r", with: "").components(separatedBy: "\n\n").compactMap { b in
        let righe = b.split(separator: "\n", omittingEmptySubsequences: true)
        guard let n = righe.firstIndex(where: { $0.contains("-->") }) else { return nil }
        let t = righe[n].components(separatedBy: "-->").map { $0.trimmingCharacters(in: .whitespaces) }
        guard t.count == 2, let da = secondi(Substring(t[0])), let a = secondi(t[1].split(separator: " ").first ?? "") else { return nil }
        let testo = righe[(n + 1)...].joined(separator: "\n").replacingOccurrences(of: "<[^>]+>", with: "", options: .regularExpression)
        return testo.isEmpty ? nil : (da, a, testo)
    }.sorted { $0.0 < $1.0 }
}

func sigla(_ st: Int, _ ep: Int) -> String { String(format: "S%02dE%02d", st, ep) }
func orologio(_ s: Double) -> String {
    let n = Int(max(0, s.isFinite ? s : 0))
    return n >= 3600 ? String(format: "%d:%02d:%02d", n / 3600, n / 60 % 60, n % 60) : String(format: "%d:%02d", n / 60, n % 60)
}
func semplice(_ t: String) -> String { t.folding(options: [.diacriticInsensitive, .caseInsensitive], locale: nil).trimmingCharacters(in: .whitespaces) }
/// Lettere e cifre soltanto: «Spider-Man» → «spider man». Le stesse regole di PC, TV e Android.
func paroleDi(_ t: String) -> String { semplice(t).split { !$0.isLetter && !$0.isNumber }.joined(separator: " ") }

/// Le parole di un titolo già pronte: si preparano alla prima ricerca e restano finché resta il titolo.
final class PerCercare {
    struct Parole { let titolo, stretto: String; let attori, generi: [String] }
    private var fatte: Parole?
    func di(_ t: Titolo) -> Parole {
        if let fatte { return fatte }
        let titolo = paroleDi(t.titolo), p = Parole(titolo: titolo, stretto: titolo.replacingOccurrences(of: " ", with: ""), attori: t.attori.map(paroleDi), generi: t.generi.map(paroleDi))
        fatte = p
        return p
    }
}

/// Quante lettere cambiano tra due parole, contando una sola volta due lettere scambiate.
func distanza(_ x: some StringProtocol, _ y: some StringProtocol) -> Int {
    let a = Array(x), b = Array(y)
    if a.isEmpty || b.isEmpty { return max(a.count, b.count) }
    var ieri: [Int] = [], prima: [Int] = [], ora = Array(0...b.count)
    for i in 1...a.count {
        ieri = prima; prima = ora; ora = [i] + Array(repeating: 0, count: b.count)
        for j in 1...b.count {
            ora[j] = min(prima[j] + 1, ora[j - 1] + 1, prima[j - 1] + (a[i - 1] == b[j - 1] ? 0 : 1))
            if i > 1, j > 1, a[i - 1] == b[j - 2], a[i - 2] == b[j - 1] { ora[j] = min(ora[j], ieri[j - 2] + 1) }
        }
    }
    return ora[b.count]
}
/// Un errore di battitura: una lettera nelle parole di almeno quattro, due in quelle lunghe. Vale anche mentre si sta ancora scrivendo.
func quasi(_ p: String, _ w: some StringProtocol) -> Bool {
    let n = p.count, m = w.count
    if n < 4 || m < n - 2 { return false }
    let limite = n >= 8 ? 2 : 1
    return distanza(p, w) <= limite || m > n && distanza(p, w.prefix(n)) <= limite
}

/// Un titolo trovato; [attore] quando è per lui.
struct Trovato { let titolo: Titolo; let punti: Int; let attore: String }

/// Titolo, anno, attori, generi; «film», «serie» e «anime» scelgono il tipo. Gli errori di battitura contano solo se non c'è niente di preciso.
func trovaTitoli(_ tutti: [Titolo], _ testo: String) -> [Trovato] {
    let tipi = ["film": "film", "films": "film", "serie": "serie", "anime": "anime", "cartoni": "anime"]
    let scritte = paroleDi(testo).split(separator: " ").map(String.init)
    if scritte.isEmpty { return [] }
    let tipo = scritte.last { tipi[$0] != nil }.flatMap { tipi[$0] }
    let parole = scritte.filter { tipi[$0] == nil }, unita = parole.joined()
    func prova(_ t: Titolo, _ tolleranti: Bool) -> Trovato? {
        let x = t.perCercare.di(t)
        var punti = 0, attore = "", tutte = true
        for p in parole {
            if x.titolo.contains(p) { punti += x.titolo.hasPrefix(p) ? 5 : 3 }
            else if p.count > 3, x.stretto.contains(p) { punti += x.stretto.hasPrefix(p) ? 5 : 3 }
            else if t.anno == p { punti += 2 }
            else if let i = x.attori.firstIndex(where: { $0.contains(p) }) { attore = t.attori[i]; punti += 2 }
            else if x.generi.contains(where: { $0.contains(p) }) { punti += 1 }
            else if tolleranti, quasi(p, x.stretto) || x.titolo.split(separator: " ").contains(where: { quasi(p, $0) }) { punti += 2 }
            else if tolleranti, let i = x.attori.firstIndex(where: { $0.split(separator: " ").contains { quasi(p, $0) } }) { attore = t.attori[i]; punti += 1 }
            else { tutte = false; break }
        }
        return tutte || unita.count > 3 && parole.count > 1 && x.stretto.contains(unita) ? Trovato(titolo: t, punti: punti, attore: attore) : nil
    }
    func giro(_ tolleranti: Bool) -> [Trovato] {
        tutti.filter { tipo == nil || $0.tipo == tipo }.compactMap { prova($0, tolleranti) }
            .sorted { $0.punti != $1.punti ? $0.punti > $1.punti : $0.titolo.titolo.localizedCaseInsensitiveCompare($1.titolo.titolo) == .orderedAscending }
    }
    let esatti = giro(false)
    return esatti.isEmpty && !parole.isEmpty ? giro(true) : esatti
}
func cercaTitoli(_ titoli: [Titolo], _ testo: String) -> [Titolo] { trovaTitoli(titoli, testo).map(\.titolo) }

/// Decisioni del player, le stesse dell'app Android e della TV.
enum Regole {
    /// Cosa legge un iPhone. «apple»: contenitori MP4 e MOV, il resto lo prepara il PC.
    static let dispositivo = "h264,hevc,aac,ac3,eac3,mp3,alac,apple"
    /// Explicit player recovery: negotiate H.264/AAC without changing global preferences.
    static func formatoVideo(hdr: Bool, compatibile: Bool) -> String {
        if compatibile { return "h264,aac,apple" }
        return dispositivo + (hdr ? ",hdr" : "")
    }
    /// Dopo quanti secondi senza inizio si riapre il video. Con questi errori il lettore l'ha già scartato e non riprova più da solo.
    /// Reopening throws away what the PC was preparing: a slow PC (42 s in the simulator) was asked again every 25 s and never arrived. Each attempt waits longer.
    static func attesaAvvio(_ errori: [Int], tentativi: Int = 0) -> Int { errori.contains { $0 == -12880 || $0 == -15628 } ? 2 : min(60, (errori.isEmpty ? 45 : 25) * (tentativi + 1)) }
    /// La stessa regola di core/riprese.py: niente dopo una pausa breve, poi 5, 10 e 20 secondi.
    static func indietro(_ fermo: Double) -> Double { fermo < 300 ? 0 : fermo < 3600 ? 5 : fermo < 86400 ? 10 : 20 }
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
    /// Il video si è fermato lontano dalla fine: non vale come visto.
    /// Closed where it had just been opened: this iPhone does not want the video, it is not the network.
    /// One line for a stop while watching. A negative step means that some of it was shown twice.
    static func rigaSosta(_ da: Double, _ a: Double, _ durata: Double, scorta: Double, rete: Double, come: String) -> String {
        String(format: "video: sosta di %.1f s a %.1f s, riparte da %+.1f s, pronti %.1f s, rete %.0f Mbit/s, ", locale: Locale(identifier: "en_US_POSIX"), durata, da, a - da, scorta, rete) + come
    }
    static func rifiutato(_ pos: Double, _ partenza: Double) -> Bool { abs(pos - partenza) < 2 }
    static func interrotto(_ pos: Double, _ durata: Double) -> Bool { durata > 0 && pos < durata * 0.9 }
    /// Come sul PC: dai titoli di coda se si conoscono, altrimenti il 90% ma non prima degli ultimi 10 minuti.
    static func finito(_ pos: Double, _ durata: Double, _ segmenti: [Segmento] = []) -> Bool {
        let coda = segmenti.filter { $0.tipo == "coda" && $0.inizio > durata / 2 }.map(\.inizio).min()
        return durata > 0 && pos >= max(durata * 0.9, coda ?? durata - 600)
    }
    static func nomeTraccia(_ nome: String, _ lingua: String) -> String {
        let esteso = lingua.isEmpty || lingua == "und" ? nil : Lingua.locale.localizedString(forLanguageCode: lingua)?.capitalized
        guard let e = esteso else { return nome.isEmpty ? tr("Traccia", "Track") : nome }
        return nome.isEmpty || nome.lowercased() == e.lowercased() ? e : e + " · " + nome
    }
}
