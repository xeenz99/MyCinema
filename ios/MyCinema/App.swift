import AVFoundation
import SwiftUI

enum Pagina: Hashable { case film(String), serie(String), impostazioni }

/// Un video da aprire. [id] nuovo a ogni apertura, così lo stesso titolo si può riaprire.
struct DaGuardare: Identifiable { let id = UUID(); let cosa: Cosa; let nome: String; var da: Double? }

@MainActor final class Stato: ObservableObject {
    enum Esito { case niente, inLettura(String), pronta(Home), daConfigurare, guasto(String), assente, pin }
    @Published var pc: Pc?
    @Published var home: Esito = .niente
    @Published var guarda: DaGuardare?
    @Published var lingua = Lingua.codice { didSet { Lingua.codice = lingua } }
    @Published var avviso: String?
    /// Cambia quando qualcosa è stato visto o segnato: le schede aperte si rileggono.
    @Published var revisione = 0
    private var giro: Task<Void, Never>?

    init(_ indirizzo: String? = UserDefaults.standard.string(forKey: "indirizzo")) { pc = indirizzo.map { Pc($0) } }

    func collega(_ origine: String?) {
        UserDefaults.standard.set(origine, forKey: "indirizzo")
        pc = origine.map { Pc($0) }
        home = .niente
        rileggi()
    }
    func rileggi() {
        giro?.cancel()
        guard let pc else { return }
        giro = Task {
            await Visioni.qui.sincronizza(pc)   // prima i punti visti qui, così la Home torna già giusta
            while !Task.isCancelled {
                do {
                    try await pc.apri()
                    switch try await pc.home() {
                    case .pronta(let h): home = .pronta(h); revisione += 1; return
                    case .inLettura(let m): home = .inLettura(m)
                    case .daConfigurare: home = .daConfigurare; return
                    case .guasta(let m): home = .guasto(m); return
                    }
                } catch is CancellationError { return } catch Guasto.pin { home = .pin; return } catch Guasto.risposta(let m) { home = .guasto(m); return } catch {
                    if case .pronta = home { avviso = tr("Il PC non risponde. Quello che vedi è di prima.", "The PC does not answer. This is what it said before.") } else { home = .assente }
                    return
                }
                try? await Task.sleep(nanoseconds: 2_000_000_000)
            }
        }
    }
    func segna(_ cose: [Cosa], _ visto: Bool) {
        guard let pc else { return }
        Task {
            for c in cose where (try? await pc.segna(c, visto)) != true { avviso = tr("Non salvato: il PC non risponde.", "Not saved: the PC does not answer."); break }
            rileggi()
        }
    }
}

final class Delegato: NSObject, UIApplicationDelegate {
    /// Nel player il video sta in orizzontale; fuori decide il telefono.
    static var orientamenti: UIInterfaceOrientationMask = UIDevice.current.userInterfaceIdiom == .pad ? .all : .allButUpsideDown
    func application(_ a: UIApplication, supportedInterfaceOrientationsFor w: UIWindow?) -> UIInterfaceOrientationMask { Delegato.orientamenti }
    func application(_ a: UIApplication, didFinishLaunchingWithOptions o: [UIApplication.LaunchOptionsKey: Any]?) -> Bool {
        try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .moviePlayback)
        return true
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
                .onChange(of: fase) { f in if f == .active, stato.guarda == nil { stato.rileggi() } }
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
        .overlay(alignment: .bottom) {
            if let a = stato.avviso {
                Text(a).font(.subheadline).padding(.horizontal, 18).padding(.vertical, 13).background(Capsule().fill(Colori.c(0x2A2A38))).padding(.bottom, 70).padding(.horizontal, 16)
                    .task(id: a) { try? await Task.sleep(nanoseconds: 4_000_000_000); stato.avviso = nil }
            }
        }
    }
}

struct Schede: View {
    @EnvironmentObject var stato: Stato
    var body: some View {
        TabView {
            Navigatore { PaginaHome() }.tabItem { Label("Home", systemImage: "house.fill") }
            Navigatore { Elenco(titolo: tr("Serie", "TV Shows")) { $0.serie } }.tabItem { Label(tr("Serie", "TV Shows"), systemImage: "tv") }
            Navigatore { Elenco(titolo: "Anime") { $0.anime } }.tabItem { Label("Anime", systemImage: "sparkles") }
            Navigatore { Elenco(titolo: tr("Film", "Movies")) { $0.film } }.tabItem { Label(tr("Film", "Movies"), systemImage: "film") }
            Navigatore { Cerca() }.tabItem { Label(tr("Cerca", "Search"), systemImage: "magnifyingglass") }
        }
    }
}

struct Navigatore<C: View>: View {
    @ViewBuilder let contenuto: () -> C
    var body: some View {
        NavigationStack {
            contenuto().background(Colori.fondo.ignoresSafeArea()).navigationDestination(for: Pagina.self) { p in
                Group {
                    switch p {
                    case .film(let id): PaginaFilm(id: id)
                    case .serie(let id): PaginaSerie(id: id)
                    case .impostazioni: Impostazioni()
                    }
                }.background(Colori.fondo.ignoresSafeArea())
            }
        }
    }
}
