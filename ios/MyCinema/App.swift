import AVFoundation
import Network
import SwiftUI
import UserNotifications

enum Pagina: Hashable {
    case film(String), serie(String), impostazioni
    /// Un titolo che non è sul PC: «film-123», «serie-123» (TMDB).
    case online(String), persona(Int)
    case calendario, recuperare, consigliati, statistiche, raccolta, attivita, notifiche, scaricati, cerca, telecomando
    /// La storia di una serie fino a dove si è arrivati.
    case storia(String)

    /// «#/film/id» o «#/serie/id», come li scrive il PC.
    init?(link: String) {
        guard let r = link.range(of: #"^#/(film|serie)/[^/]{1,200}$"#, options: .regularExpression) else { return nil }
        let p = link[r].dropFirst(2).split(separator: "/", maxSplits: 1).map(String.init), id = p[1].removingPercentEncoding ?? p[1]
        self = p[0] == "film" ? .film(id) : .serie(id)
    }
}

/// Un video da aprire. [id] nuovo a ogni apertura, così lo stesso titolo si può riaprire.
struct DaGuardare: Identifiable { let id = UUID(); let cosa: Cosa; let nome: String; var da: Double? }

@MainActor final class Stato: ObservableObject {
    enum Esito { case niente, inLettura(String), pronta(Home), daConfigurare, guasto(String), assente, pin }
    struct Scopri { let consigliati, online, libreria: [Titolo] }
    @Published var pc: Pc?
    @Published var home: Esito = .niente
    /// Le righe che dipendono da internet: arrivano dopo.
    @Published var scopri: Scopri?
    @Published var guarda: DaGuardare?
    @Published var guardaSu: Cosa?
    /// Adattato allo schermo o originale.
    @Published var taglia: Taglia?
    /// Lo scaricamento che si sta per annullare.
    @Published var daFermare: Scaricato?
    @Published var lingua = Lingua.codice { didSet { Lingua.codice = lingua } }
    @Published private(set) var avviso: String?
    private(set) var annulla: (() -> Void)?
    @Published var notificheNuove = 0
    /// Il PC non ha risposto all'ultima richiesta: quello che si vede è di prima.
    @Published private(set) var muto = false
    @Published private(set) var svegliando = false
    /// Il codice di rete del PC, imparato quando rispondeva: serve a svegliarlo.
    var mac: String? { UserDefaults.standard.string(forKey: "mac " + (pc?.origine ?? "")) }
    /// Gli altri telefoni di casa, e quelli su cui scaricare la stessa cosa.
    @Published var altri: [Altri] = []
    @Published var ancheSu: Set<String> = []
    /// Le schermate aperte sopra la Home: un avviso toccato apre la sua.
    @Published var sopraHome: [Pagina] = []
    @Published var scheda = 0
    /// Cambia quando qualcosa è stato visto o segnato: le schede aperte si rileggono.
    @Published var revisione = 0
    private(set) var davanti = false
    private var giro: Task<Void, Never>?
    private var vedetta: Task<Void, Never>?
    private var rete: NWPathMonitor?
    private var inRete = true

    init(_ indirizzo: String? = UserDefaults.standard.string(forKey: "indirizzo")) { pc = indirizzo.map { Pc($0) } }

    func collega(_ origine: String?) {
        UserDefaults.standard.set(origine, forKey: "indirizzo")
        pc = origine.map { Pc($0) }
        home = .niente; scopri = nil; sopraHome = []
        rileggi()
    }
    /// Manda il segnale, poi aspetta che il PC risponda e riapre la pagina da sola.
    func svegliaPc() {
        guard let pc, let mac, !svegliando else { return }
        svegliando = true
        Task {
            defer { svegliando = false }
            for _ in 0..<20 {   // circa un minuto
                Sveglia.manda(mac, Sveglia.indirizzi(pc.origine, UserDefaults.standard.string(forKey: "cavo " + pc.origine)))
                try? await Task.sleep(nanoseconds: 2_000_000_000)
                if (try? await pc.chiedi("/api/biglietto", attesa: 2)) != nil { rileggi(); return }
            }
            Registro.scrivi("sveglia: il PC non ha risposto")
            di(tr("Il PC non si è svegliato. Controlla che sia in sospensione (non spento) e collegato alla rete.", "The PC did not wake up. Check that it is asleep (not switched off) and connected to the network."))
        }
    }
    /// Ciò che un altro telefono ha chiesto di scaricare anche qui.
    func chiestiQui() {
        guard let pc else { return }
        Task {
            guard let voci = try? await pc.pagina("altri_telefoni", [URLQueryItem(name: "dispositivo", value: Ascolto.dispositivo)]).lista("per_me"), !voci.isEmpty else { return }
            var presi: [[String: Any]] = []
            for v in voci {
                guard let c = Cosa(v) else { continue }
                if Scarichi.qui.di(c) == nil, let no = await Scarichi.qui.scarica(pc, c, v.testo("titolo"), v.testo("sotto"), v.opz("poster")) { di(no); break }
                presi.append(v.d)
            }
            if !presi.isEmpty { _ = try? await pc.fai("scarichi_presi", ["dispositivo": Ascolto.dispositivo, "voci": presi]) }
        }
    }
    func cercaAltri() async {
        guard let pc, let r = try? await pc.pagina("altri_telefoni", [URLQueryItem(name: "dispositivo", value: Ascolto.dispositivo)]) else { return }
        altri = r.lista("telefoni").map { Altri(id: $0.testo("id"), nome: $0.testo("nome")) }
        ancheSu.formIntersection(altri.map(\.id))
    }
    /// Lo stesso scaricamento sugli altri telefoni scelti: parte da solo quando MyCinema è aperto lì.
    func mandaAgliAltri(_ voci: [(cosa: Cosa, titolo: String, sotto: String, poster: String?)]) {
        guard let pc, !ancheSu.isEmpty, !voci.isEmpty else { return }
        let chi = altri.filter { ancheSu.contains($0.id) }
        Task {
            let r = try? await pc.fai("scarica_su", ["telefoni": chi.map(\.id), "voci": voci.map { v in v.cosa.corpo.merging(["titolo": v.titolo, "sotto": v.sotto, "poster": v.poster ?? ""]) { a, _ in a } }])
            if r?.si("ok") == true { let nomi = chi.map(\.nome).joined(separator: ", "); di(tr("Lo scaricherà anche \(nomi), appena apre CineFresh", "\(nomi) will download it too, as soon as CineFresh is open there")) } else { di(r?.opz("errore") ?? tr("Il PC non risponde.", "The PC does not answer.")) }
        }
    }
    func di(_ testo: String?, annulla f: (() -> Void)? = nil) { annulla = f; avviso = testo }

    func entra() {
        davanti = true
        if guarda == nil { rileggi() }
        ascoltaRete()
        vedetta?.cancel()
        vedetta = Task { [weak self] in
            // Un altro dispositivo ha guardato o segnato qualcosa: la Home si aggiorna da sola.
            var nota: String?
            while !Task.isCancelled {
                try? await Task.sleep(nanoseconds: 30_000_000_000)
                guard !Task.isCancelled, let self else { return }
                if self.guarda == nil, let pc = self.pc, await !Visioni.qui.daMandare().isEmpty, await Visioni.qui.sincronizza(pc) { self.rileggi() }
                guard self.guarda == nil, let pc = self.pc, let r = try? await pc.chiedi("/api/visione").testo("revisione") else { continue }
                if let n = nota, n != r { self.rileggi() }
                nota = r
            }
        }
    }
    /// La rete è tornata con l'app aperta: ciò che si è guardato senza rete va subito al PC, e la pagina si riapre da sola.
    private func ascoltaRete() {
        rete?.cancel()
        let m = NWPathMonitor()
        inRete = true
        m.pathUpdateHandler = { [weak self] p in
            let ora = p.status == .satisfied
            Task { @MainActor in
                guard let self, self.inRete != ora else { return }
                self.inRete = ora
                if !ora { return }
                try? await Task.sleep(nanoseconds: 1_500_000_000)
                guard self.davanti, self.guarda == nil else { return }
                var manca = await !Visioni.qui.inAttesa().isEmpty
                if case .assente = self.home { manca = true }
                if manca { self.rileggi() }
            }
        }
        m.start(queue: .main)
        rete = m
    }
    func esce() { davanti = false; vedetta?.cancel(); rete?.cancel(); rete = nil; Ascolto.qui.ferma(); Avvisi.programma() }

    func rileggi() {
        giro?.cancel()
        guard let pc else { return }
        giro = Task {
            await Visioni.qui.sincronizza(pc)   // prima i punti visti qui, così la Home torna già giusta
            while !Task.isCancelled {
                do {
                    try await pc.apri()
                    muto = false
                    switch try await pc.home() {
                    case .pronta(let h): home = .pronta(h); revisione += 1; return await dopo(pc)
                    case .inLettura(let m): home = .inLettura(m)
                    case .daConfigurare: home = .daConfigurare; return
                    case .guasta(let m): home = .guasto(m); return
                    }
                } catch is CancellationError { return } catch Guasto.pin { home = .pin; return } catch Guasto.risposta(let m) { home = .guasto(m); return } catch {
                    muto = true
                    Registro.scrivi("il PC non risponde: " + pc.ultimoGuasto)
                    if case .pronta = home { di(tr("Il PC non risponde. Quello che vedi è di prima.", "The PC does not answer. This is what it said before.")) } else { home = .assente }
                    return
                }
                try? await Task.sleep(nanoseconds: 2_000_000_000)
            }
        }
    }
    /// La Home c'è: ascolto degli ordini, avvisi, episodi da tenere pronti e righe da internet.
    private func dopo(_ pc: Pc) async {
        Ascolto.qui.stato = self
        Ascolto.qui.avvia()
        if let v = try? await pc.pagina("notifiche").lista("voci") {
            notificheNuove = v.filter { !$0.si("letta") }.count
            Avvisi.visti(v.compactMap { $0.intero("id") }.max() ?? 0)
        }
        Avvisi.permesso()
        if let r = try? await pc.pagina("telefono_web"), let m = r.opz("mac"), Sveglia.pacchetto(m) != nil {
            UserDefaults.standard.set(m, forKey: "mac " + pc.origine)
            if let ip = r.opz("ip"), !ip.isEmpty { UserDefaults.standard.set(ip, forKey: "cavo " + pc.origine) }
        }
        // La lingua di questo iPhone vale anche per i testi che scrive il PC; quella del PC non cambia.
        if UserDefaults.standard.string(forKey: "lingua_detta") != Lingua.codice, (try? await pc.fai("imposta", ["chiave": "lingua", "valore": Lingua.codice]))?.si("ok") == true { UserDefaults.standard.set(Lingua.codice, forKey: "lingua_detta") }
        chiestiQui()
        await Scarichi.qui.prepara(pc)
        for _ in 0..<20 {
            guard !Task.isCancelled, let s = try? await pc.pagina("home_scopri") else { return }
            func t(_ k: String) -> [Titolo] { s.lista(k).map(Titolo.init) }
            scopri = Scopri(consigliati: t("consigliati"), online: t("online"), libreria: t("libreria"))
            if !s.si("attesa") { return }
            try? await Task.sleep(nanoseconds: 3_000_000_000)
        }
    }

    func segna(_ cose: [Cosa], _ visto: Bool) {
        guard let pc else { return }
        Task {
            for c in cose where (try? await pc.segna(c, visto)) != true { nonSalvato(); break }
            rileggi()
        }
    }
    func nascondiContinua(_ cosa: Cosa) {
        guard let pc else { return }
        Task {
            guard let r = try? await pc.nascondiContinua(cosa), r.si("ok"), let codice = r.opz("annulla") else { return nonSalvato() }
            guard self.pc === pc else { return }
            rileggi()
            di(tr("Rimosso da Continua a guardare", "Removed from Continue watching")) { [weak self] in
                Task {
                    guard let self, self.pc === pc else { return }
                    if (try? await pc.nascondiContinua(cosa, codice))?.si("ok") == true { self.rileggi() } else { self.nonSalvato() }
                }
            }
        }
    }
    func arrivato(_ cosa: Cosa, _ nome: String) {
        guard let pc, case .episodio(let serie, _, _) = cosa else { return }
        Task {
            guard let codice = try? await pc.arrivato(cosa) else { return nonSalvato() }
            rileggi()
            di(tr("Sei a \(nome)", "You are at \(nome)")) { [weak self] in
                Task { if (try? await pc.annullaArrivato(serie, codice)) == true { self?.rileggi() } else { self?.nonSalvato() } }
            }
        }
    }
    func nonSalvato() { di(tr("Non salvato: il PC non risponde.", "Not saved: the PC does not answer.")) }
    /// Un'azione sul PC, poi si rileggono le pagine aperte.
    func fai(_ azione: String, _ dati: [String: Any] = [:], riuscita: String? = nil, fallita: @escaping () -> Void = {}) {
        guard let pc else { return }
        Task {
            guard let r = try? await pc.fai(azione, dati) else { fallita(); return nonSalvato() }
            if r.d["ok"] != nil, !r.si("ok") { fallita(); di(r.testo("errore")) } else if let t = riuscita { di(t) }
            revisione += 1
        }
    }
    func scarica(_ cosa: Cosa, _ titolo: String, _ sotto: String, _ poster: String?) {
        guard let pc else { return }
        Task {
            // Se il PC può farne una copia più leggera si sceglie vedendo quanto pesano.
            guard let o = try? await pc.statoScarico(cosa, largo: Scarichi.schermo) else { return di(tr("Il PC non risponde.", "The PC does not answer.")) }
            await cercaAltri()
            let a = o.ogg("adatto")
            if a == nil, altri.isEmpty { return prendi(cosa, titolo, sotto, poster, 0) }
            try? await Task.sleep(nanoseconds: 600_000_000)   // il foglio della serie si sta ancora chiudendo
            taglia = Taglia(cosa: cosa, titolo: titolo, sotto: sotto, poster: poster, adatta: Int64(a?.num("byte") ?? 0), originale: Int64(o.num("byte")))
        }
    }
    struct Taglia: Identifiable { let id = UUID(); let cosa: Cosa; let titolo, sotto: String; let poster: String?; let adatta, originale: Int64 }
    func scegli(_ t: Taglia, originale: Bool) {
        if t.adatta > 0 { Scarichi.qui.originale = originale }
        mandaAgliAltri([(t.cosa, t.titolo, t.sotto, t.poster)])
        prendi(t.cosa, t.titolo, t.sotto, t.poster, originale ? 0 : Scarichi.schermo)
    }
    private func prendi(_ cosa: Cosa, _ titolo: String, _ sotto: String, _ poster: String?, _ largo: Int) {
        guard let pc else { return }
        Task {
            let no = await Scarichi.qui.scarica(pc, cosa, titolo, sotto, poster, largo: largo)
            di(no ?? tr("Lo preparo e lo scarico: ", "Preparing and downloading: ") + titolo + (sotto.isEmpty ? "" : " " + sotto))
        }
    }
    func apri(_ p: Pagina?) { guarda = nil; scheda = 0; sopraHome = p.map { [$0] } ?? [] }
}

final class Delegato: NSObject, UIApplicationDelegate, UNUserNotificationCenterDelegate {
    /// Nel player il video sta in orizzontale; fuori decide il telefono.
    static var orientamenti: UIInterfaceOrientationMask = UIDevice.current.userInterfaceIdiom == .pad ? .all : .allButUpsideDown
    /// La pagina di un avviso toccato quando l'app era chiusa.
    @MainActor static var daAprire: Pagina?
    @MainActor static weak var stato: Stato?
    func application(_ a: UIApplication, supportedInterfaceOrientationsFor w: UIWindow?) -> UIInterfaceOrientationMask { Delegato.orientamenti }
    func application(_ a: UIApplication, didFinishLaunchingWithOptions o: [UIApplication.LaunchOptionsKey: Any]?) -> Bool {
        try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .moviePlayback)
        Avvisi.registra()
        UNUserNotificationCenter.current().delegate = self
        _ = Scarichi.qui   // iOS consegna qui ciò che ha scaricato ad app chiusa
        return true
    }
    func application(_ a: UIApplication, handleEventsForBackgroundURLSession i: String, completionHandler f: @escaping () -> Void) { Scarichi.qui.finitoInSottofondo = f }
    func userNotificationCenter(_ c: UNUserNotificationCenter, willPresent n: UNNotification, withCompletionHandler f: @escaping (UNNotificationPresentationOptions) -> Void) { f([.banner, .list]) }
    func userNotificationCenter(_ c: UNUserNotificationCenter, didReceive r: UNNotificationResponse, withCompletionHandler f: @escaping () -> Void) {
        let p = Avvisi.destinazione(r.notification.request.content.userInfo["pagina"] as? String ?? "")
        Task { @MainActor in if let s = Delegato.stato { s.apri(p) } else { Delegato.daAprire = p } }
        f()
    }
    static func gira(_ quali: UIInterfaceOrientationMask) {
        orientamenti = quali
        for s in UIApplication.shared.connectedScenes.compactMap({ $0 as? UIWindowScene }) {
            s.requestGeometryUpdate(.iOS(interfaceOrientations: quali)) { _ in }
            s.windows.forEach { $0.rootViewController?.setNeedsUpdateOfSupportedInterfaceOrientations() }
        }
    }
}

@main struct MyCinemaApp: App {
    @UIApplicationDelegateAdaptor(Delegato.self) var delegato
    @StateObject private var stato = Stato()
    @Environment(\.scenePhase) private var fase
    var body: some Scene {
        WindowGroup {
            Radice().environmentObject(stato).preferredColorScheme(.dark).tint(Colori.accento)
                .onAppear { Delegato.stato = stato; Ascolto.qui.stato = stato; if let p = Delegato.daAprire { Delegato.daAprire = nil; stato.apri(p) } }
                .onChange(of: fase) { f in if f == .active { stato.entra() } else if f == .background { stato.esce() } }
        }
    }
}

struct Radice: View {
    @EnvironmentObject var stato: Stato
    var body: some View {
        Group {
            if stato.pc == nil { Collegamento() } else if case .pin = stato.home { Collegamento(chiediPin: true) } else { Schede() }
        }
        .id(stato.lingua)
        .background(Colori.fondo.ignoresSafeArea()).foregroundColor(Colori.testo)
        .fullScreenCover(item: $stato.guarda) { g in if let pc = stato.pc { SchermoPlayer(pc: pc, primo: g).environmentObject(stato) } }
        .sheet(item: Binding(get: { stato.guardaSu.map(Scelta.init) }, set: { stato.guardaSu = $0?.id })) { s in GuardaSu(cosa: s.id).environmentObject(stato) }
        .confirmationDialog(stato.daFermare.map { [$0.titolo, $0.sotto].filter { !$0.isEmpty }.joined(separator: " ") } ?? "", isPresented: Binding(get: { stato.daFermare != nil }, set: { if !$0 { stato.daFermare = nil } }), titleVisibility: .visible, presenting: stato.daFermare) { x in
            let aperti = Scarichi.qui.elenco.filter(\.aperto).count
            Button(tr("Annulla lo scaricamento", "Cancel the download"), role: .destructive) { if Scarichi.qui.di(x.cosa)?.aperto == true { Scarichi.qui.cancella(x.cosa, stato.pc) } }
            if aperti > 1 { Button(tr("Annulla tutti (\(aperti))", "Cancel all (\(aperti))"), role: .destructive) { Scarichi.qui.annullaTutti(stato.pc) } }
            Button(tr("Continua a scaricare", "Keep downloading"), role: .cancel) {}
        }
        .sheet(item: $stato.taglia) { ScegliTaglia(t: $0).environmentObject(stato) }
        .overlay(alignment: .bottom) {
            if let a = stato.avviso {
                HStack(spacing: 14) {
                    Text(a).font(.subheadline)
                    if let f = stato.annulla { Button(tr("Annulla", "Undo")) { stato.di(nil); f() }.font(.subheadline.weight(.bold)).foregroundColor(Colori.accento) }
                }
                .padding(.horizontal, 18).padding(.vertical, 13).background(RoundedRectangle(cornerRadius: 22).fill(Colori.c(0x2A2A38))).padding(.bottom, 70).padding(.horizontal, 16)
                .task(id: a) { try? await Task.sleep(nanoseconds: stato.annulla == nil ? 4_000_000_000 : 9_000_000_000); if !Task.isCancelled { stato.di(nil) } }
            }
        }
    }
    private struct Scelta: Identifiable { let id: Cosa }
}

struct Schede: View {
    @EnvironmentObject var stato: Stato
    var body: some View {
        TabView(selection: $stato.scheda) {
            Navigatore(percorso: $stato.sopraHome) { PaginaHome() }.tabItem { Label("Home", systemImage: "house.fill") }.tag(0)
            Navigatore { Elenco(titolo: tr("Serie", "TV Shows")) { $0.serie } }.tabItem { Label(tr("Serie", "TV Shows"), systemImage: "tv") }.tag(1)
            Navigatore { Elenco(titolo: "Anime") { $0.anime } }.tabItem { Label("Anime", systemImage: "sparkles") }.tag(2)
            Navigatore { Elenco(titolo: tr("Film", "Movies")) { $0.film } }.tabItem { Label(tr("Film", "Movies"), systemImage: "film") }.tag(3)
            Navigatore { Altro() }.tabItem { Label(tr("Altro", "More"), systemImage: "ellipsis") }.tag(4)
        }
    }
}

struct Navigatore<C: View>: View {
    var percorso: Binding<[Pagina]>?
    @ViewBuilder let contenuto: () -> C
    @State private var mio: [Pagina] = []
    init(percorso: Binding<[Pagina]>? = nil, @ViewBuilder contenuto: @escaping () -> C) { self.percorso = percorso; self.contenuto = contenuto }
    var body: some View {
        NavigationStack(path: percorso ?? $mio) {
            contenuto().background(Colori.fondo.ignoresSafeArea()).navigationDestination(for: Pagina.self) { Contenuto(p: $0).background(Colori.fondo.ignoresSafeArea()) }
        }
    }
}

struct Contenuto: View {
    let p: Pagina
    var body: some View {
        switch p {
        case .film(let id): PaginaFilm(id: id)
        case .serie(let id): PaginaSerie(id: id)
        case .online(let r): PaginaOnline(riferimento: r)
        case .persona(let id): PaginaPersona(id: id)
        case .cerca: Cerca()
        case .calendario: PaginaCalendario()
        case .recuperare: PaginaDaRecuperare()
        case .consigliati: PaginaConsigliati()
        case .statistiche: PaginaStatistiche()
        case .raccolta: PaginaRaccolta()
        case .attivita: PaginaAttivita()
        case .notifiche: PaginaNotifiche()
        case .scaricati: PaginaScaricati()
        case .telecomando: PaginaTelecomando()
        case .storia(let id): PaginaStoria(id: id)
        case .impostazioni: Impostazioni()
        }
    }
}
