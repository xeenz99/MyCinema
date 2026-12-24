import AVFoundation
import SwiftUI
import XCTest
@testable import MyCinema

/// The same sample answers as the Android tests.
enum Esempi {
    static func di(_ k: String) -> J {
        let u = Bundle(for: DatiProve.self).url(forResource: "pc", withExtension: "json")!
        let o = try! JSONSerialization.jsonObject(with: Data(contentsOf: u)) as! [String: Any]
        return J(o[k] as! [String: Any])
    }
    static var home: Home { if case .pronta(let h) = EsitoHome(di("home")) { return h }; fatalError() }
}

final class DatiProve: XCTestCase {
    func testHomeEScheda() throws {
        let h = Esempi.home
        XCTAssertEqual(h.evidenza.first?.titolo, "Il faro di mezzanotte")
        XCTAssertFalse(h.continua.isEmpty); XCTAssertFalse(h.vuota)
        let s = try SchedaSerie(Esempi.di("serie"))
        XCTAssertEqual(s.stagioni.first?.episodi.count, 8)
        XCTAssertEqual(try SchedaFilm(Esempi.di("film")).base.id, "ilfaro")
        // Seasons shown one way, files known by the PC in another.
        let d = try SchedaSerie(Esempi.di("serie_divisa"))
        XCTAssertTrue(d.stagioni.flatMap(\.episodi).contains { e in d.stagioni.contains { $0.n != e.st && $0.episodi.contains { $0.id == e.id } } })
        XCTAssertThrowsError(try SchedaFilm(J(["errore": "non c'è"])))
    }
    func testCerca() {
        XCTAssertEqual(cercaTitoli(Esempi.home.tutti, "CITTA nebbia").first?.id, "nebbia")
        XCTAssertTrue(cercaTitoli(Esempi.home.tutti, "  ").isEmpty)
    }
    func testIndirizzo() {
        XCTAssertEqual(normalizzaIndirizzo(" 192.168.1.10 "), "http://192.168.1.10:47672")
        XCTAssertEqual(normalizzaIndirizzo("https://pc.esempio.net/x"), "https://pc.esempio.net")
        for x in ["", "ftp://a", "http://u:p@a", "http://a:99999"] { XCTAssertNil(normalizzaIndirizzo(x), x) }
    }
    func testRegole() {
        let coda = [Segmento(tipo: "coda", inizio: 6000, fine: 6300), Segmento(tipo: "coda", inizio: 6360, fine: 6600)]
        XCTAssertNil(Regole.daSaltare(coda, 6100, ultimo: false))
        XCTAssertEqual(Regole.daSaltare(coda, 6100, ultimo: true)?.fine, 6300)
        XCTAssertFalse(Regole.allaFine(coda[0], 6600)); XCTAssertTrue(Regole.allaFine(coda[1], 6600))
        XCTAssertTrue(Regole.mostraProssimo([], 2880, 2900)); XCTAssertFalse(Regole.mostraProssimo([], 100, 2900))
        XCTAssertFalse(Regole.contoAllaRovescia([], 2890, finito: false))
    }
    func testVideoRifiutaIndirizziEstranei() {
        XCTAssertThrowsError(try Video(J(["flusso": "http://altrove/x"])))
        let pc = Pc("http://127.0.0.1:9")
        for x in ["http://altrove/x", "//altrove/x", "", nil] as [String?] { XCTAssertNil(pc.media(x)) }
        XCTAssertEqual(pc.media("/img?u=a")?.absoluteString, "http://127.0.0.1:9/img?u=a&b=")
    }
    func testVisioniRestano() async throws {
        let f = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        await Visioni(f).annota(.episodio(serie: "x", st: 1, ep: 2), 95, 100)
        let v = await Visioni(f).inAttesa()
        XCTAssertEqual(v.count, 1); XCTAssertTrue(v[0].finito)
        let mandata = await Visioni(f).sincronizza(Pc("http://127.0.0.1:9"))
        XCTAssertFalse(mandata)
        let ancora = await Visioni(f).inAttesa()
        XCTAssertEqual(ancora.count, 1)   // the PC is off: nothing is lost
    }
}

/// The screens as the phone draws them, with the sample answers.
@MainActor final class SchermateProve: XCTestCase {
    private func foto<V: View>(_ nome: String, orizzontale: Bool = false, _ v: V) async throws {
        let scena = try XCTUnwrap(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
        let lati = orizzontale ? CGSize(width: 844, height: 390) : CGSize(width: 390, height: 844)
        let w = UIWindow(windowScene: scena)
        w.frame = CGRect(origin: .zero, size: lati)
        w.rootViewController = UIHostingController(rootView: v.foregroundColor(Colori.testo).background(Colori.fondo.ignoresSafeArea()).preferredColorScheme(.dark).tint(Colori.accento))
        w.overrideUserInterfaceStyle = .dark
        w.makeKeyAndVisible()
        try await Task.sleep(nanoseconds: 1_500_000_000)
        let i = UIGraphicsImageRenderer(size: lati, format: { let f = UIGraphicsImageRendererFormat(); f.scale = 1.5; return f }()).image { _ in w.drawHierarchy(in: w.bounds, afterScreenUpdates: true) }
        w.isHidden = true
        let d = try XCTUnwrap(i.jpegData(compressionQuality: 0.8))
        XCTAssertGreaterThan(d.count, 4000, nome)
        if let dove = ProcessInfo.processInfo.environment["MYCINEMA_FOTO"] { try d.write(to: URL(fileURLWithPath: dove).appendingPathComponent(nome + ".jpg")) }
    }
    private var stato: Stato { let s = Stato(nil); s.home = .pronta(Esempi.home); return s }

    func testSchermate() async throws {
        Lingua.codice = "it"
        let s = stato
        try await foto("1-collegamento", Collegamento().environmentObject(s))
        try await foto("2-home", Schede().environmentObject(s))
        try await foto("3-film", ContenutoFilm(s: try SchedaFilm(Esempi.di("film"))).environmentObject(s))
        try await foto("4-serie", ContenutoSerie(s: try SchedaSerie(Esempi.di("serie"))).environmentObject(s))
        let m = Motore(Pc("http://127.0.0.1:9"), DaGuardare(cosa: .episodio(serie: "nebbia", st: 1, ep: 4), nome: "Le città di nebbia · S01E04"))
        m.video = try Video(J(["flusso": "/api/scarica?x=1", "durata_secondi": 2900, "prossimo": ["st": 1, "ep": 5], "tracce": ["audio": [["indice": 1, "lingua": "ita", "titolo": "5.1", "preferita": true], ["indice": 2, "lingua": "eng"]], "sottotitoli": []]]))
        m.audio = 1; m.pos = 1017; m.attesa = false; m.salta = Segmento(tipo: "sigla", inizio: 1000, fine: 1100)
        try await foto("5-player", orizzontale: true, Comandi(m: m, formato: .constant(0), pip: {}))
        try await foto("6-player-tracce", orizzontale: true, Comandi(m: m, formato: .constant(0), pip: {}, foglio: .tracce))
        XCTAssertEqual(m.video?.audio.map(\.nome), ["Italiano · 5.1", "Inglese"])
    }
}

/// The real MyCinema server of this repository, with real files: sign-in, playback, track change, resume point.
@MainActor final class ConIlPcProve: XCTestCase {
    struct Fermo: Error {}
    private weak var ora: Motore?
    /// What the player was doing, for whoever reads the log.
    private func stato() -> String {
        guard let m = ora, let i = m.player.currentItem else { return "no item, error: \(ora?.errore ?? "-") \(ora?.pc.ultimoGuasto.prefix(500) ?? "")" }
        let l = i.errorLog()?.events.suffix(3).map { "\($0.errorStatusCode) \($0.errorDomain) \($0.errorComment ?? "") \($0.uri ?? "")" } ?? []
        return "pos \(m.pos) attesa \(m.attesa) status \(i.status.rawValue) rate \(m.player.rate) error \(m.errore ?? "-") \(i.error.map { "\($0 as NSError)" } ?? "") log \(l) flow \(m.video?.flusso.prefix(40) ?? "")"
    }
    private func finche(_ cosa: String, _ secondi: Double = 40, _ vero: () -> Bool) async throws {
        let fine = Date().addingTimeInterval(secondi)
        while !vero() { if Date() > fine { XCTFail("not reached: " + cosa + " | " + stato()); throw Fermo() }; try await Task.sleep(nanoseconds: 200_000_000) }
    }
    func testDalPinAlPuntoDiRipresa() async throws {
        guard let origine = ProcessInfo.processInfo.environment["MYCINEMA_PC"] else { throw XCTSkip("no PC here") }
        let pc = Pc(origine)
        pc.esci()
        do { _ = try await pc.home(); XCTFail("home without sign-in") } catch Guasto.pin {}
        let sbagliato = try await pc.accedi("000000")
        XCTAssertNotNil(sbagliato)
        let giusto = try await pc.accedi("246810")
        XCTAssertNil(giusto)
        try await pc.apri()
        var home: Home?
        for _ in 0..<60 where home == nil { if case .pronta(let h) = try await pc.home() { home = h } else { try await Task.sleep(nanoseconds: 1_000_000_000) } }
        let film = try XCTUnwrap(home?.film.first { $0.titolo == "Thor" })

        let m = Motore(pc, DaGuardare(cosa: .film(film.id), nome: "Thor"))
        ora = m
        m.avvia(nil)
        try await finche("Thor plays", 100) { m.pos > 2 && !m.attesa || m.errore != nil }
        XCTAssertNil(m.errore, stato())
        if m.errore != nil { return }
        XCTAssertEqual(m.video?.audio.count, 2); XCTAssertEqual(m.video?.sottotitoli.count, 1)
        XCTAssertGreaterThan(m.player.currentItem?.presentationSize.width ?? 0, 600)
        m.vai(120)
        try await finche("after a jump") { m.pos > 122 && m.pos < 140 && !m.attesa }
        let altra = try XCTUnwrap(m.video?.audio.first { $0.indice != m.audio })
        m.scegliAudio(altra)
        try await finche("the other language, same point") { m.audio == altra.indice && m.video != nil && m.pos > 120 && !m.attesa && m.player.timeControlStatus == .playing }
        await m.scegliSottotitolo(m.video?.sottotitoli.first?.indice)
        let gruppo = try await m.player.currentItem?.asset.loadMediaSelectionGroup(for: .legible)
        XCTAssertNotNil(gruppo.flatMap { m.player.currentItem?.currentMediaSelection.selectedMediaOption(in: $0) }, "subtitles on")
        let punto = m.pos
        m.chiudi()
        try await Task.sleep(nanoseconds: 3_000_000_000)
        let voce = try await pc.chiedi("/api/riprese").lista("riprese").first { $0.testo("film") == film.id }
        XCTAssertEqual(voce?.num("pos") ?? 0, punto, accuracy: 6)

        // HEVC in an MKV: only the container changes, so the size of the picture is the one of the file.
        let nuovo = try XCTUnwrap(home?.film.first { $0.titolo.hasPrefix("Blade Runner") })
        let h = Motore(pc, DaGuardare(cosa: .film(nuovo.id), nome: nuovo.titolo))
        ora = h
        h.avvia(20)
        try await finche("HEVC plays from the middle") { h.pos > 23 || h.errore != nil }
        XCTAssertNil(h.errore)
        XCTAssertEqual(h.player.currentItem?.presentationSize.width, 1280)
        h.vai(45)
        try await finche("HEVC after a jump") { h.pos > 47 && !h.attesa }
        h.chiudi()

        // A codec the iPhone cannot read: the PC converts it.
        let altro = try XCTUnwrap(home?.film.first { $0.titolo.hasPrefix("Iron Man") })
        let c = Motore(pc, DaGuardare(cosa: .film(altro.id), nome: altro.titolo))
        ora = c
        c.avvia(0)
        try await finche("converted film plays", 60) { c.pos > 2 || c.errore != nil }
        XCTAssertNil(c.errore)
        c.chiudi()
        try await Task.sleep(nanoseconds: 1_000_000_000)
    }
}
