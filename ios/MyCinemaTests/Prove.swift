import AVFoundation
import MediaPlayer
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
    func testFormatoCompatibileSoloSuRichiesta() {
        XCTAssertEqual(Regole.formatoVideo(hdr: false, compatibile: false), Regole.dispositivo)
        XCTAssertEqual(Regole.formatoVideo(hdr: true, compatibile: false), Regole.dispositivo + ",hdr")
        XCTAssertEqual(Regole.formatoVideo(hdr: true, compatibile: true), "h264,aac,apple")
        XCTAssertEqual(Regole.formatoVideo(hdr: false, compatibile: true), "h264,aac,apple")
    }

    func testCorsiePlayerSenzaSovrapposizioni() {
        for (w, h) in [(844,390),(740,360),(568,320),(650,299),(390,844),(320,568)] as [(CGFloat,CGFloat)] {
            let l = DisposizionePlayer(misura: CGSize(width: w, height: h))
            let trasporto = CGRect(x: (w - 234 - 2*l.spazioCentro)/2, y: h/2-39, width: 234+2*l.spazioCentro, height: 78)
            let spinner = CGRect(x: w/2-20, y: h/2+l.centroCaricamento-20, width: 40, height: 40)
            let anteprima = CGRect(x: l.laterale ? 20 : (w-l.anteprimaLargo)/2,
                y: l.laterale ? (h-l.anteprimaAlto-24)/2 : 80, width: l.anteprimaLargo, height: l.anteprimaAlto+24)
            let altezza = l.altezzaOfferte(true)
            let offerte = CGRect(x: w-(l.laterale ? 20 : 26)-l.larghezzaOfferte,
                y: l.laterale ? (h-altezza)/2 + l.centroOfferte : h-118-altezza, width: l.larghezzaOfferte, height: altezza)
            for (a,b) in [(trasporto,spinner),(trasporto,anteprima),(trasporto,offerte),(spinner,anteprima),(spinner,offerte),(anteprima,offerte)] {
                XCTAssertFalse(a.intersects(b), "\(w)x\(h): \(a) vs \(b)")
            }
            let prossimo = CGRect(x: w-(l.laterale ? 20 : 26)-l.larghezzaProssimo,
                                  y: l.inizioProssimo, width: l.larghezzaProssimo, height: l.altezzaProssimo)
            let previewConProssimo = l.laterale ? anteprima : CGRect(x: 20, y: 80, width: l.anteprimaConProssimo, height: l.anteprimaAlto+24)
            let intestazione = CGRect(x: 0, y: 0, width: w, height: 56)
            for a in [trasporto, spinner, previewConProssimo, intestazione] {
                XCTAssertFalse(a.intersects(prossimo), "\(w)x\(h): \(a) vs top-right offer \(prossimo)")
            }
        }
    }

    func testAnteprimeRiprovaLimitataEAnnullaRisposteObsolete() {
        let primi = RichiestaAnteprime()
        XCTAssertTrue(primi.inizia(1))
        XCTAssertFalse(primi.inizia(1))
        XCTAssertFalse(primi.termina(2, disponibile: false))
        XCTAssertFalse(primi.inizia(16.99))
        XCTAssertTrue(primi.inizia(17))
        primi.chiudi()
        XCTAssertFalse(primi.termina(18, disponibile: true))
        XCTAssertFalse(primi.inizia(50))
        let nuovi = RichiestaAnteprime()
        XCTAssertTrue(nuovi.inizia(18))
        XCTAssertTrue(nuovi.termina(19, disponibile: true))
        XCTAssertFalse(nuovi.inizia(60))
    }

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
    /// The rows of linked titles arrive apart for series and titles not on the PC.
    func testTitoliCollegatiAParte() {
        let parti: [[String: Any]] = [["tipo": "film", "titolo": "A", "anno": "2008", "hai": true, "voce": ["tmdb_id": 1]], ["tipo": "serie", "titolo": "B", "anno": "2021", "questo": true, "tmdb": 7, "serie": "b"], ["tipo": "serie", "titolo": "C", "anno": "2022", "tmdb": 8]]
        let g = gruppiCollegati(J(["collegati": ["nome": "Universo", "parti": parti] as [String: Any], "altre": ["nome": "Altre", "parti": [[String: Any]]()] as [String: Any]]))
        XCTAssertEqual(g.map(\.nome), ["Universo"])
        XCTAssertEqual(g[0].parti.map(\.questo), [false, true, false])
        XCTAssertEqual(g[0].parti.map(\.pagina), [.online("film-1"), .serie("b"), .online("serie-8")])
        XCTAssertTrue(gruppiCollegati(J([:])).isEmpty)
    }
    func testRipreseSeparataDallaRigaHome() {
        var o = Esempi.di("home").d
        o["riprese"] = o["continua"]
        o["continua"] = []
        guard case .pronta(let h) = EsitoHome(J(o)) else { return XCTFail("Home") }
        XCTAssertTrue(h.continua.isEmpty)
        XCTAssertEqual(h.punti.first?.punto, 2899)
        XCTAssertEqual(Esempi.home.punti.first?.punto, Esempi.home.continua.first?.punto)
    }
    func testVetrinaRipreseIdentitaEtichette() throws {
        let film = Titolo(J(["id": "film-1", "tipo": "film", "titolo": "Stesso titolo"]))
        let altro = Titolo(J(["id": "film-2", "tipo": "film", "titolo": "Stesso titolo"]))
        let serie = Titolo(J(["id": "film-1", "tipo": "serie", "titolo": "Stesso titolo"]))
        let online = Titolo(J(["id": "film-1", "tipo": "film", "online": true]))
        let fermo = try XCTUnwrap(Ripresa(J(["film": "film-1", "punto_s": 0, "pct": 21, "puoi_guardare": true])))
        XCTAssertTrue(fermo.corrisponde(film))
        XCTAssertFalse(fermo.corrisponde(altro))
        XCTAssertFalse(fermo.corrisponde(serie))
        XCTAssertFalse(fermo.corrisponde(online))
        XCTAssertEqual(fermo.etichetta, tr("Guarda", "Watch"))
        let parziale = try XCTUnwrap(Ripresa(J(["film": "film-1", "punto_s": 80])))
        XCTAssertEqual(parziale.etichetta, tr("Riprendi", "Resume") + " " + orologio(80))
        let speciale = try XCTUnwrap(Ripresa(J(["serie": "film-1", "st": 0, "ep": 3, "st_visuale": 2, "ep_visuale": 12, "punto_s": 0])))
        XCTAssertTrue(speciale.corrisponde(serie))
        XCTAssertFalse(speciale.corrisponde(film))
        XCTAssertEqual(speciale.cosa, .episodio(serie: "film-1", st: 0, ep: 3))
        XCTAssertEqual(speciale.etichetta, tr("Guarda ", "Watch ") + sigla(2, 12))
        let ripreso = try XCTUnwrap(Ripresa(J(["serie": "film-1", "st": 0, "ep": 3, "punto_s": 120])))
        XCTAssertEqual(ripreso.etichetta, tr("Riprendi ", "Resume ") + sigla(0, 3))
    }
    func testCerca() {
        XCTAssertEqual(cercaTitoli(Esempi.home.tutti, "CITTA nebbia").first?.id, "nebbia")
        XCTAssertTrue(cercaTitoli(Esempi.home.tutti, "  ").isEmpty)
        // The same cases of prove/prove_ricerca.py.
        func t(_ id: String, _ tipo: String, _ titolo: String, _ anno: String, _ genere: String, _ attori: [String]) -> Titolo { Titolo(J(["id": id, "tipo": tipo, "titolo": titolo, "anno": anno, "generi": [genere], "attori": attori])) }
        let tutti = [t("ragno", "film", "Spider-Man: Homecoming", "2017", "Azione", ["Tom Holland"]), t("scudo", "serie", "Marvel's Agents of S.H.I.E.L.D.", "2013", "Azione", ["Clark Gregg"]),
                     t("nebbia", "serie", "Le città della nebbia", "2024", "Dramma", []), t("lama", "film", "Lama 2049", "2017", "Azione", ["Ryan Gosling"]), t("guerra", "film", "1917", "2019", "Guerra", [])]
        let casi: [(String, Set<String>)] = [("spiderman", ["ragno"]), ("Spider Man", ["ragno"]), ("spidermna", ["ragno"]), ("SHIELD", ["scudo"]), ("agents of shield", ["scudo"]), ("CITTA nebb", ["nebbia"]), ("cittá della nebia", ["nebbia"]), ("2049", ["lama"]), ("lama 2017", ["lama"]), ("1917", ["guerra"]), ("holland", ["ragno"]), ("hollnad", ["ragno"]), ("film azione", ["ragno", "lama"]), ("serie azione", ["scudo"]), ("zzzz", []), ("lam", ["lama"]), ("xam", []), ("  ", [])]
        for (q, attesi) in casi { XCTAssertEqual(Set(trovaTitoli(tutti, q).map(\.titolo.id)), attesi, q) }
        XCTAssertEqual(trovaTitoli(tutti, "hollnad").first?.attore, "Tom Holland")
    }
    func testNovitaBeta33() throws {
        let a = Anteprime(J(["passo": 10, "largo": 240, "alto": 100, "colonne": 10, "righe": 10, "fogli": 2]), "/x&n=")!
        XCTAssertTrue(a.punto(0) == (0, 0, 0)); XCTAssertTrue(a.punto(1235) == (1, 720, 200)); XCTAssertTrue(a.punto(99999) == (1, 2160, 900))
        XCTAssertNil(Anteprime(J([:]), ""))
        XCTAssertEqual([0, 299, 300, 3600, 86400].map(Regole.indietro), [0, 0, 5, 10, 20])
        // The signal that wakes the PC: six FF, then its network code sixteen times.
        let p = Sveglia.pacchetto("AA:BB:CC:00:11:22")!
        XCTAssertEqual(p.count, 102); XCTAssertEqual(Array(p[6..<12]), [0xAA, 0xBB, 0xCC, 0, 0x11, 0x22]); XCTAssertEqual(Array(p.suffix(6)), Array(p[6..<12]))
        XCTAssertNil(Sveglia.pacchetto("AA:BB")); XCTAssertNil(Sveglia.pacchetto(""))
        XCTAssertEqual(Sveglia.indirizzi("https://pc.example.ts.net", "192.168.1.9"), ["192.168.1.9", "pc.example.ts.net"])
        XCTAssertEqual(Sveglia.indirizzi("http://192.168.1.9:47672", "192.168.1.9"), ["192.168.1.9"])
        XCTAssertEqual(Sveglia.indirizzi("http://192.168.1.9:47672", nil), ["192.168.1.9"])
        var f = Esempi.di("film").d; f["giudizio"] = -1; f["in_coda"] = true
        let s = try SchedaFilm(J(f)); XCTAssertEqual(s.giudizio, -1); XCTAssertTrue(s.inCoda)
    }
    func testIndirizzo() {
        XCTAssertEqual(normalizzaIndirizzo(" 192.168.1.10 "), "http://192.168.1.10:47672")
        XCTAssertEqual(normalizzaIndirizzo("https://pc.esempio.net/x"), "https://pc.esempio.net")
        for x in ["", "ftp://a", "http://u:p@a", "http://a:99999"] { XCTAssertNil(normalizzaIndirizzo(x), x) }
    }
    func testQualitaDellaStagione() {
        let p = ScegliScarico.Pesi(adatta: 2_000_000_000, originale: 5_000_000_000), solo = ScegliScarico.Pesi(adatta: 0, originale: 5_000_000_000)
        XCTAssertTrue(ScegliScarico.quanto(p, originale: false, 3).contains(peso(6_000_000_000)))
        XCTAssertTrue(ScegliScarico.quanto(p, originale: true, 3).contains(peso(15_000_000_000)))
        XCTAssertTrue(ScegliScarico.quanto(solo, originale: false, 3).contains(peso(15_000_000_000)))   // no lighter copy: it says so, with the real weight
        XCTAssertNotEqual(ScegliScarico.quanto(solo, originale: false, 3), ScegliScarico.quanto(solo, originale: true, 3))
    }
    func testQuandoEFinito() {
        let film = 8475.0, coda = [Segmento(tipo: "coda", inizio: 8100, fine: 8400)]   // left a quarter of an hour before the end: not watched
        XCTAssertFalse(Regole.finito(film * 0.905, film)); XCTAssertTrue(Regole.finito(film - 590, film)); XCTAssertTrue(Regole.finito(1300, 1440))
        XCTAssertFalse(Regole.finito(8000, film, coda)); XCTAssertTrue(Regole.finito(8100, film, coda))
    }
    func testRegole() {
        XCTAssertTrue(Regole.interrotto(3100, 8475)); XCTAssertFalse(Regole.interrotto(8000, 8475)); XCTAssertFalse(Regole.interrotto(10, 0))   // a film cut at 52 minutes was marked as watched
        let coda = [Segmento(tipo: "coda", inizio: 6000, fine: 6300), Segmento(tipo: "coda", inizio: 6360, fine: 6600)]
        XCTAssertNil(Regole.daSaltare(coda, 6100, ultimo: false))
        XCTAssertEqual(Regole.daSaltare(coda, 6100, ultimo: true)?.fine, 6300)
        XCTAssertFalse(Regole.allaFine(coda[0], 6600)); XCTAssertTrue(Regole.allaFine(coda[1], 6600))
        XCTAssertTrue(Regole.mostraProssimo([], 2880, 2900)); XCTAssertFalse(Regole.mostraProssimo([], 100, 2900))
        XCTAssertFalse(Regole.contoAllaRovescia([], 2890, finito: false))
        XCTAssertEqual([[], [-12889], [-12880, -15628]].map { Regole.attesaAvvio($0) }, [45, 25, 2])
        XCTAssertEqual((0..<4).map { Regole.attesaAvvio([-16830], tentativi: $0) }, [25, 50, 60, 60])
        XCTAssertEqual(Regole.attesaAvvio([-12880], tentativi: 3), 2)
    }
    func testVideoRifiutaIndirizziEstranei() {
        XCTAssertThrowsError(try Video(J(["flusso": "http://altrove/x"])))
        XCTAssertEqual(Regole.rigaSosta(812.4, 811.3, 0.62, scorta: 0.1, rete: 48.2, come: "preparato dal PC"),
                       "video: sosta di 0.6 s a 812.4 s, riparte da -1.1 s, pronti 0.1 s, rete 48 Mbit/s, preparato dal PC")
        XCTAssertEqual(["4K", nil].map { try? Video(J(["flusso": "/api/scarica?film=x", "misura_file": $0 as Any])).misuraFile }, ["4K", ""])
        let pc = Pc("http://127.0.0.1:9")
        for x in ["http://altrove/x", "//altrove/x", "", nil] as [String?] { XCTAssertNil(pc.media(x)) }
        XCTAssertEqual(pc.media("/img?u=a")?.absoluteString, "http://127.0.0.1:9/img?u=a&b=")
    }
    func testVisioniConfermateGenerazioniEAmbiti() throws {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: dir) }
        let f = dir.appendingPathComponent("confermate.json")
        let a = String(repeating: "a", count: 64), b = String(repeating: "b", count: 64), h = String(repeating: "c", count: 64)
        func risposta(_ rev: Int, _ pos: Int, _ ambito: String, _ hash: String) -> J {
            J(["recupero": ["versione": 1, "ambito": ambito, "revisione": rev, "impronta": hash],
               "riprese": [["film": "prova", "pos": pos, "durata": 3600, "quando": 100, "finito": false]]])
        }
        XCTAssertTrue(VisioniConfermate(file: f).conserva(risposta(1, 1200, a, h)))
        XCTAssertTrue(VisioniConfermate(file: f).conserva(risposta(2, 600, a, h)))
        let prima = try Data(contentsOf: f)
        XCTAssertFalse(VisioniConfermate(file: f).conserva(risposta(1, 1200, a, h)))
        XCTAssertFalse(VisioniConfermate(file: f).conserva(risposta(2, 900, a, b)))
        XCTAssertEqual(try Data(contentsOf: f), prima)
        XCTAssertTrue(VisioniConfermate(file: f).conserva(risposta(1, 50, b, h)))
        let d = try XCTUnwrap(try JSONSerialization.jsonObject(with: Data(contentsOf: f)) as? [String: [String: Any]])
        XCTAssertEqual(d.count, 2)
        XCTAssertEqual((d[a]?["voci"] as? [[String: Any]])?.first?["pos"] as? Int, 600)
        XCTAssertTrue(VisioniConfermate(file: f).conserva(J([:])))
        XCTAssertFalse(VisioniConfermate(file: f).conserva(risposta(3, -1, a, h)))
        try Data("rotto".utf8).write(to: f)
        XCTAssertFalse(VisioniConfermate(file: f).conserva(risposta(3, 10, a, h)))
        XCTAssertEqual(try Data(contentsOf: f), Data("rotto".utf8))
        XCTAssertFalse(VisioniConfermate(file: f.appendingPathComponent("blocked")).conserva(risposta(1, 10, a, h)))
    }

    func testVisioniNegozianoSoloAmbitoAttivo() throws {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: dir) }
        let f = dir.appendingPathComponent("confermate.json")
        let store = VisioniConfermate(file: f)
        let a = String(repeating: "a", count: 64), b = String(repeating: "b", count: 64), h = String(repeating: "c", count: 64)
        func risposta(_ rev: Int, _ ambito: String) -> J {
            J(["ok": true, "recupero": ["versione": 1, "ambito": ambito, "revisione": rev, "impronta": h],
               "riprese": [["film": "prova", "pos": 600, "durata": 3600, "quando": 100, "finito": false]]])
        }
        func scoperta(_ ambito: Any) -> J { J(["ok": true, "recupero_ambito": ambito]) }
        XCTAssertFalse(store.haCopie)
        XCTAssertTrue(store.conserva(risposta(5, a)))
        XCTAssertTrue(store.conserva(risposta(7, b)))
        XCTAssertTrue(store.haCopie)
        let prima = try Data(contentsOf: f)
        var corpo: [String: Any] = ["voci": [["serie": "dark", "st": 1, "ep": 6, "quando": 123]]]
        XCTAssertTrue(store.preparaAmbito(scoperta(a), &corpo))
        let ricevuta = try XCTUnwrap(corpo["recupero_precedente"] as? [String: Any])
        XCTAssertEqual(ricevuta.count, 4)
        XCTAssertEqual(ricevuta["ambito"] as? String, a)
        XCTAssertEqual(ricevuta["revisione"] as? Int, 5)
        XCTAssertEqual((corpo["voci"] as? [[String: Any]])?.first?["quando"] as? Int, 123)
        XCTAssertFalse(store.confermaAmbito(corpo, J(["ok": true])))
        XCTAssertFalse(store.confermaAmbito(corpo, risposta(8, b)))
        XCTAssertTrue(store.confermaAmbito(corpo, risposta(6, a)))
        var altro: [String: Any] = [:]
        XCTAssertTrue(store.preparaAmbito(scoperta(b), &altro))
        XCTAssertEqual((altro["recupero_precedente"] as? [String: Any])?["revisione"] as? Int, 7)
        var nuovo: [String: Any] = [:]
        XCTAssertTrue(store.preparaAmbito(scoperta(h), &nuovo))
        XCTAssertEqual(nuovo["recupero_ambito"] as? String, h)
        XCTAssertNil(nuovo["recupero_precedente"])
        XCTAssertFalse(store.preparaAmbito(scoperta(NSNull()), &nuovo))
        XCTAssertFalse(store.preparaAmbito(J(["ok": 1]), &nuovo))
        XCTAssertTrue(store.preparaAmbito(J(["ok": true]), &nuovo))
        XCTAssertEqual(try Data(contentsOf: f), prima)
        try Data("rotto".utf8).write(to: f)
        XCTAssertFalse(store.preparaAmbito(scoperta(a), &corpo))
        XCTAssertEqual(try Data(contentsOf: f), Data("rotto".utf8))
    }

    /// What was watched in a profile goes back to that profile only; what has no known origin stays on the phone.
    func testPuntiTornanoAlLoroProfilo() async throws {
        let f = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: f) }
        let a = String(repeating: "a", count: 64), b = String(repeating: "b", count: 64), ep = Cosa.episodio(serie: "nebbia", st: 1, ep: 5)
        // Saved by an earlier version, without the new field; and one with a damaged origin.
        struct Prima: Encodable { let cosa: Cosa; let pos, durata, quando: Double; let finito: Bool; var ambito: String? }
        try JSONEncoder().encode([Prima(cosa: ep, pos: 10, durata: 1400, quando: 1, finito: false), Prima(cosa: ep, pos: 20, durata: 1400, quando: 2, finito: false, ambito: "rotto")]).write(to: f)
        let v = Visioni(f)
        await v.annota(ep, 900, 1400, ambito: a)
        await v.annota(ep, 300, 1400, ambito: b)
        func restano() async -> [Double] { await Visioni(f).inAttesa().map(\.pos).sorted() }   // as after a restart
        var ora = await restano()
        XCTAssertEqual(ora, [10, 20, 300, 900])

        var attivo: Any? = b, inviati: [[String: Any]] = [], ok = true
        func pc(_ c: [String: Any]) async throws -> J {
            if c["recupero_ambito_solo"] != nil { var r: [String: Any] = ["ok": true]; if let attivo { r["recupero_ambito"] = attivo }; return J(r) }
            inviati.append(c)
            return J(["ok": ok, "adesso": Date().timeIntervalSince1970, "riprova": [NSNumber](), "riprese": [[String: Any]]()])
        }
        func punti() -> [Double] { ((inviati.last?["voci"] as? [[String: Any]]) ?? []).compactMap { $0["pos"] as? Double }.sorted() }
        func manda() async -> Bool { await v.sincronizza({ "s" }, pc, inCorso: false, aperto: false) }

        var esito = await manda()
        XCTAssertTrue(esito); XCTAssertEqual(punti(), [300]); XCTAssertEqual(inviati.last?["recupero_ambito"] as? String, b)
        XCTAssertNil((inviati.last?["voci"] as? [[String: Any]])?.first?["ambito"], "the point does not repeat its scope")
        ora = await restano(); XCTAssertEqual(ora, [10, 20, 900])
        let insiste = await v.daMandare()
        XCTAssertTrue(insiste.isEmpty, "nothing to insist on until the profile changes")
        // Refused by the PC: nothing is lost. Then accepted.
        attivo = a; ok = false
        esito = await manda(); XCTAssertFalse(esito)
        ora = await restano(); XCTAssertEqual(ora, [10, 20, 900])
        ok = true
        esito = await manda(); XCTAssertTrue(esito); XCTAssertEqual(punti(), [900])
        ora = await restano(); XCTAssertEqual(ora, [10, 20])
        // Malformed scope: nothing leaves. PC of an earlier version: only what was born without a scope. PC that cannot identify itself: also the unknown.
        let quanti = inviati.count
        for x in [7, "", String(repeating: "A", count: 64)] as [Any] { attivo = x; esito = await manda(); XCTAssertFalse(esito) }
        XCTAssertEqual(inviati.count, quanti)
        await v.annota(ep, 900, 1400, ambito: a)
        attivo = nil; ok = false
        esito = await manda(); XCTAssertFalse(esito); XCTAssertEqual(punti(), [10])
        attivo = NSNull(); ok = true
        esito = await manda(); XCTAssertTrue(esito); XCTAssertEqual(punti(), [10, 20])
        ora = await restano(); XCTAssertEqual(ora, [900])
    }

    /// The order of the events survives a clock moved while the PC was away, and a point is never made newer than it can be.
    func testOrologioCambiatoPrimaDiRicollegarsi() throws {
        func v(_ quando: Double, _ mono: Double?, _ avvio: String?, _ dopo: Double?) -> Visione {
            Visione(cosa: .film("x"), pos: 1, durata: 9, quando: quando, finito: false, mono: mono, avvio: avvio, dopo: dopo)
        }
        // True time 10000; the point was taken at 9000, the last exchange was at 8000.
        XCTAssertEqual(v(9000, 100, "3", 8000).aOrologio(10000, 1100, "3", 0), 9000)
        XCTAssertEqual(v(9000, 100, "3", 8000).aOrologio(10000 - 86400, 1100, "3", 86400), 9000 - 86400, "clock moved, phone never off")
        XCTAssertEqual(v(5, 100, "3", 8000).aOrologio(10000, 1100, "3", 0), 9000, "wrong while watching, phone never off")
        XCTAssertEqual(v(5, 100, "3", 8000).aOrologio(10000, 20, "4", 0), 8000, "then restarted: right after the last exchange")
        XCTAssertEqual(v(99000, 100, "3", 8000).aOrologio(10000, 20, "4", 0), 8000, "in the future after a restart")
        XCTAssertEqual(v(9000, 100, "3", 50000).aOrologio(10000, 20, "4", 0), 9000, "clock of the PC gone back: no limit")
        XCTAssertEqual(v(5, nil, nil, nil).aOrologio(10000, 20, "4", nil), 5, "PC or point of an earlier version")
        let intera = v(9000, 100.5, "3", 8000.25)
        XCTAssertEqual(try JSONDecoder().decode(Visione.self, from: JSONEncoder().encode(intera)), intera)
        XCTAssertEqual(Set(intera.corpo.keys), ["film", "pos", "durata", "quando", "finito"], "nothing of this reaches the PC")
        XCTAssertGreaterThan(Contatore.ora(), 0); XCTAssertFalse(Contatore.avvio.isEmpty)
    }

    /// The phone keeps the closed copy of the PC, gives it back once when the PC has gone back, then sends its own points.
    func testCopiaDelPcTornaDopoUnRollback() async throws {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: dir) }
        let a = String(repeating: "a", count: 64), h = String(repeating: "c", count: 64), t = String(repeating: "d", count: 16), ep = Cosa.episodio(serie: "nebbia", st: 1, ep: 5)
        let v = Visioni(dir.appendingPathComponent("visioni.json"))
        var rev = 7, indietro = false, accetta = true, inviati: [[String: Any]] = []
        func pc(_ c: [String: Any]) async throws -> J {
            if c["recupero_ambito_solo"] != nil { return J(["ok": true, "recupero_ambito": a]) }
            inviati.append(c)
            let voci = (c["voci"] as? [[String: Any]])?.count ?? 0
            if c["recupero_pacchetto"] != nil {
                if !accetta { return J(["ok": false, "riprova": [NSNumber](), "recupero_stato": "copia_non_valida"]) }
                indietro = false; rev = 9
            } else if indietro { return J(["ok": false, "riprova": (0..<voci).map { NSNumber(value: $0) }, "recupero_stato": "conflitto"]) }
            var r: [String: Any] = ["ok": true, "riprova": [NSNumber](), "riprese": [[String: Any]](), "recupero": ["versione": 1, "ambito": a, "revisione": rev, "impronta": h, "tratto": t] as [String: Any]]
            if c["recupero_copia"] != nil { r["recupero_pacchetto"] = "COPIA\(rev)" }
            return J(r)
        }
        func manda(_ aperto: Bool = false) async -> Bool { await v.sincronizza({ "s" }, pc, inCorso: aperto, aperto: aperto) }
        await v.annota(ep, 10, 1400, ambito: a)
        var esito = await manda(true)
        XCTAssertTrue(esito); XCTAssertNil(inviati.last?["recupero_copia"], "never while watching")
        esito = await manda(); XCTAssertTrue(esito)
        indietro = true; inviati = []
        await v.annota(ep, 900, 1400, ambito: a)
        esito = await manda(); XCTAssertTrue(esito)
        XCTAssertEqual(inviati.map { $0["recupero_pacchetto"] as? String }, [nil, "COPIA7", nil])
        XCTAssertEqual((inviati.first?["recupero_precedente"] as? [String: Any])?["tratto"] as? String, t)
        XCTAssertEqual((inviati.last?["recupero_precedente"] as? [String: Any])?["revisione"] as? Int, 9)
        var restano = await v.inAttesa().count
        XCTAssertEqual(restano, 0)
        indietro = true; accetta = false; inviati = []
        await v.annota(ep, 950, 1400, ambito: a)
        esito = await manda(); XCTAssertFalse(esito)
        restano = await v.inAttesa().count
        XCTAssertEqual(inviati.count, 2); XCTAssertEqual(restano, 1)
    }

    func testCopiaScaricataConservaLAmbito() throws {
        let a = String(repeating: "a", count: 64)
        var s = Scaricato(cosa: .film("x"), titolo: "X", sotto: "", poster: nil, file: "x.mp4")
        var o = try XCTUnwrap(try JSONSerialization.jsonObject(with: JSONEncoder().encode(s)) as? [String: Any])
        XCTAssertNil(o["ambito"], "same list as the earlier versions")
        XCTAssertNil(try JSONDecoder().decode(Scaricato.self, from: JSONSerialization.data(withJSONObject: o)).ambito)
        s.ambito = a
        o = try XCTUnwrap(try JSONSerialization.jsonObject(with: JSONEncoder().encode(s)) as? [String: Any])
        XCTAssertEqual(try JSONDecoder().decode(Scaricato.self, from: JSONSerialization.data(withJSONObject: o)).ambito, a)
        func video(_ x: Any?) throws -> String? { var d: [String: Any] = ["flusso": "/api/scarica?film=x"]; if let x { d["recupero_ambito"] = x }; return try Video(J(d)).ambito }
        XCTAssertEqual(try video(a), a); XCTAssertEqual(try video(NSNull()), Ambiti.ambiguo); XCTAssertEqual(try video("x"), Ambiti.ambiguo); XCTAssertNil(try video(nil))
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

final class RegoleNuoveProve: XCTestCase {
    func testPagineDaLink() {
        XCTAssertEqual(Pagina(link: "#/film/thor2011"), .film("thor2011")); XCTAssertEqual(Pagina(link: "#/serie/dark"), .serie("dark"))
        for x in ["", "#/altro/x", "#/film/", "#/film/a/b", "http://x/#/film/a"] { XCTAssertNil(Pagina(link: x), x) }
        XCTAssertEqual(Avvisi.destinazione("uscite"), .calendario); XCTAssertEqual(Avvisi.destinazione("film/thor2011"), .film("thor2011"))
        XCTAssertEqual(Avvisi.destinazione("impostazioni/pulizia"), .notifiche); XCTAssertNil(Avvisi.destinazione("home"))
        XCTAssertEqual(Voce(J(["titolo": "A", "tipo": "film", "tmdb": 7])).pagina, .online("film-7"))
        XCTAssertEqual(Voce(J(["titolo": "A", "link": "#/serie/a", "voce": ["tipo": "tv", "tmdb_id": 7]])).pagina, .serie("a"))
    }
    func testBattute() {
        let b = battute("WEBVTT\r\n\r\n1\r\n00:00:01.500 --> 00:00:02.000 line:90%\r\n<i>Ciao</i>\r\nmondo\r\n\r\nNOTE x\r\n\r\n01:00.000 --> 01:01.000\r\nDopo")
        XCTAssertEqual(b.map(\.testo), ["Ciao\nmondo", "Dopo"]); XCTAssertEqual(b.map(\.da), [1.5, 60])
    }
    func testSottotitoliAccantoAlVideo() throws {
        let v = try Video(J(["flusso": "/api/video/x", "sottotitoli": [["indice": 3, "lingua": "eng"]], "esterni": [["indice": "e0", "lingua": "it", "forzati": true, "predefinito": true, "url": "/api/sottotitolo?film=x&n=0"], ["indice": "e1", "url": "http://altrove/x"]]]))
        XCTAssertEqual(v.sottotitoli.map(\.indice), [3, 1000]); XCTAssertEqual(v.sottotitoloScelto, 1000)
    }
    private func scaricato(_ ep: Int, visto: Bool = false, automatico: Bool = true, quando: Double = 0) -> Scaricato {
        var s = Scaricato(cosa: .episodio(serie: "nebbia", st: 1, ep: ep), titolo: "Le città di nebbia", sotto: sigla(1, ep), poster: nil, file: "x\(ep).mp4")
        s.fase = .pronto; s.visto = visto; s.automatico = automatico; s.quando = quando; return s
    }
    @MainActor func testComandiDiSistema() {
        let m = Motore(Pc("http://127.0.0.1:9"), DaGuardare(cosa: .episodio(serie: "nebbia", st: 1, ep: 6), nome: "Le città di nebbia · S01E06"))
        let c = MPRemoteCommandCenter.shared(), info = MPNowPlayingInfoCenter.default()
        m.provaIniziato(); m.attesa = false
        XCTAssertEqual(info.nowPlayingInfo?[MPMediaItemPropertyTitle] as? String, m.nome)
        XCTAssertTrue(c.skipBackwardCommand.isEnabled && c.skipForwardCommand.isEnabled); XCTAssertEqual(c.skipForwardCommand.preferredIntervals, [10])
        XCTAssertFalse(c.previousTrackCommand.isEnabled || c.nextTrackCommand.isEnabled)
        m.offreProssimo = true
        XCTAssertTrue(c.nextTrackCommand.isEnabled); XCTAssertFalse(c.skipForwardCommand.isEnabled)
        m.chiudi()
        XCTAssertNil(info.nowPlayingInfo)
    }
    @MainActor func testIconaDelDispositivo() {
        XCTAssertEqual(["Samsung TV Tizen", "S24 Ultra MyCinema Android", "iPhone", "DESKTOP Web"].map(GuardaSu.icona), ["tv", "iphone", "iphone", "desktopcomputer"])
    }
    /// Owner, 25 Dec: on the iPhone the stretched picture went under the camera; Android already avoids it.
    func testFotocameraNonSopraLImmagine() {
        let schermo = CGSize(width: 852, height: 393), foro = Fotocamera.spazio(EdgeInsets(top: 0, leading: 59, bottom: 21, trailing: 59), schermo)
        XCTAssertEqual(foro, CGSize(width: 59, height: 0))
        XCTAssertEqual(Fotocamera.spazio(EdgeInsets(top: 59, leading: 0, bottom: 34, trailing: 0), CGSize(width: 393, height: 852)), CGSize(width: 0, height: 59))
        XCTAssertEqual(Fotocamera.spazio(EdgeInsets(top: 20, leading: 0, bottom: 0, trailing: 0), CGSize(width: 375, height: 667)), .zero)   // no camera in the screen
        let largo = CGSize(width: 2390, height: 1000), normale = CGSize(width: 1920, height: 1080)
        XCTAssertFalse(Fotocamera.copre(0, normale, schermo, foro)); XCTAssertTrue(Fotocamera.copre(0, largo, schermo, foro))
        XCTAssertTrue(Fotocamera.copre(1, normale, schermo, foro)); XCTAssertTrue(Fotocamera.copre(2, normale, schermo, foro)); XCTAssertFalse(Fotocamera.copre(2, normale, schermo, .zero))
        XCTAssertFalse(Fotocamera.copre(0, normale, CGSize(width: 393, height: 852), CGSize(width: 0, height: 59)))
    }
    func testEpisodiPronti() throws {
        let s = try SchedaSerie(Esempi.di("serie")), d = try XCTUnwrap(s.daVedere)
        let (nuovi, vecchi) = RegoleScarichi.prossimi(s, 3, [scaricato(1, visto: true), scaricato(d.epFile), scaricato(2, visto: true, automatico: false)])
        XCTAssertEqual(nuovi.map(\.ep), [d.epFile + 1, d.epFile + 2]); XCTAssertEqual(vecchi.map(\.sotto), ["S01E01"])
        XCTAssertEqual(RegoleScarichi.prossimi(s, 3, [], rifiutati: [scaricato(d.epFile + 1).cosa]).nuovi.map(\.ep), [d.epFile, d.epFile + 2])   // uno cancellato a mano
        XCTAssertTrue(RegoleScarichi.prossimi(s, 3, [scaricato(1, visto: true)], elimina: .mai).vecchi.isEmpty)
        XCTAssertEqual(RegoleScarichi.daQui(s, s.stagioni[0]).map(\.ep), s.stagioni[0].episodi.filter { $0.hai && !$0.arrivo && $0.ep >= d.epFile }.map(\.ep))   // from where I am to the end of the season
        let tutti = [scaricato(1, visto: true), scaricato(2, visto: true, automatico: false, quando: 90_000), scaricato(3, visto: true, automatico: false), scaricato(4)]
        XCTAssertEqual(RegoleScarichi.visti(tutti, .tutti, 100_000).map(\.sotto), ["S01E01", "S01E03"])
        XCTAssertEqual(RegoleScarichi.visti(tutti, .automatici, 100_000).map(\.sotto), ["S01E01"])
        XCTAssertTrue(RegoleScarichi.visti(tutti, .tutti, 100_000, inAttesa: Set(tutti.map(\.cosa))).isEmpty)   // the PC does not know yet
    }
    func testGruppiETempo() {
        var corre = scaricato(9), film = Scaricato(cosa: .film("orbita"), titolo: "Orbita zero", sotto: "", poster: nil, file: "f.mp4")
        corre.fase = .corso; corre.byte = 1_000_000_000; corre.totale = 4_000_000_000; film.fase = .pronto
        XCTAssertEqual(RegoleScarichi.gruppi([scaricato(3), film, scaricato(1), corre]).map { $0.map(\.sotto) }, [["S01E01", "S01E03"], [""]])
        Lingua.codice = "it"
        XCTAssertEqual(RegoleScarichi.tempo(corre, 10_000_000), "Mancano 5 min"); XCTAssertEqual(RegoleScarichi.tempo(corre, 600_000), "Mancano 1 h 23 min"); XCTAssertEqual(RegoleScarichi.tempo(corre, 0), "")
        corre.fase = .pausa
        XCTAssertTrue(corre.aperto); XCTAssertEqual(PaginaScaricati.stato(corre), "In pausa al 25% di 4.0 GB")
    }
    @MainActor func testElencoResta() throws {
        let dove = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        let a = Scarichi(dove, rete: "")
        a.aggiungi(scaricato(1)); a.aggiungi(scaricato(2))
        a.ricorda(.episodio(serie: "nebbia", st: 1, ep: 1)) { $0.posizione = 77 }
        let b = Scarichi(dove, rete: "")
        XCTAssertEqual(b.elenco.map(\.posizione), [77, 0])
        XCTAssertEqual(b.dopo(b.elenco[0])?.ep, 2); XCTAssertNil(b.dopo(b.elenco[1]))
        XCTAssertNil(b.pronto(b.elenco[0].cosa), "listed but the file is not there")
        var no = scaricato(3); no.fase = .fallito
        b.aggiungi(no)   // it was never tried again
        XCTAssertEqual(b.daRiprovare().map(\.sotto), ["S01E03"]); XCTAssertTrue(b.daRiprovare().isEmpty); XCTAssertEqual(b.daRiprovare(Date(timeIntervalSinceNow: 4000)).count, 1)
        b.togli(no.cosa)
        var corre = scaricato(4), aspetta = scaricato(5); corre.fase = .corso; aspetta.fase = .coda
        b.aggiungi(corre); b.aggiungi(aspetta)
        b.annullaTutti(nil)   // what is finished stays
        XCTAssertEqual(b.elenco.map(\.sotto), ["S01E01", "S01E02"]); XCTAssertEqual(b.annullati, 1)
        b.togli(b.elenco[0].cosa)
        XCTAssertEqual(Scarichi(dove, rete: "").elenco.count, 1)
    }
    @MainActor func testSeiSveglio() throws {
        let m = Motore(Pc("http://127.0.0.1:9"), DaGuardare(cosa: .episodio(serie: "nebbia", st: 1, ep: 6), nome: "Le città di nebbia · S01E06"))
        m.provaIniziato()
        m.ordine(J(["ordine": "sonno", "tipo": "chiedi"]))
        XCTAssertEqual(m.domanda?.titolo, tr("Sei sveglio?", "Are you awake?")); XCTAssertNil(m.domanda?.no)
        m.domanda?.fai()
        XCTAssertNil(m.domanda); XCTAssertTrue(Ascolto.qui.sveglio)
        m.ordine(J(["ordine": "sonno", "tipo": "pausa", "segno": ["serie": "nebbia", "st": 1, "ep": 4, "posizione": 600, "nome": "Le città di nebbia · S01E04", "avanti": []]]))
        XCTAssertEqual(m.domanda?.no, tr("Torna a ", "Back to ") + "S01E04 · 10:00")
        m.domanda?.altro()
        XCTAssertEqual(m.cosa, .episodio(serie: "nebbia", st: 1, ep: 4)); XCTAssertNil(m.domanda)
        m.chiudi()
    }
}

/// The screens as the phone draws them, with the sample answers.
@MainActor final class SchermateProve: XCTestCase {
    func testProssimoEpisodioCompattoEntraNellaCorsia() {
        for (w, h) in [(844,390),(740,360),(650,299),(568,320),(390,844),(320,568)] as [(CGFloat,CGFloat)] {
            let l = DisposizionePlayer(misura: CGSize(width: w, height: h))
            for (titolo, dettaglio) in [("Prossimo episodio", "S01E02 · parte fra 5 s"), ("Next episode", "S01E02 · starts in 5 s")] {
                let v = SchedaProssimo(titolo: titolo, dettaglio: dettaglio, ridotta: true, annulla: {}, guarda: {})
                    .fixedSize(horizontal: false, vertical: true).frame(width: l.larghezzaProssimo)
                let reale = UIHostingController(rootView: v).sizeThatFits(in: CGSize(width: l.larghezzaProssimo, height: 1000))
                XCTAssertGreaterThanOrEqual(reale.height, 60, "Title and actions must be present")
                XCTAssertLessThanOrEqual(reale.height, l.altezzaProssimo, "\(w)x\(h): \(reale.height) > \(l.altezzaProssimo)")
                let fondo = l.inizioProssimo + l.altezzaProssimo
                XCTAssertGreaterThanOrEqual(l.inizioProssimo, 56)
                XCTAssertLessThanOrEqual(fondo, l.laterale ? h-108 : h/2-84-8)
            }
        }
    }

    /// Every page on a small, a normal and a large phone; the pictures are the normal one's.
    private func foto<V: View>(_ nome: String, orizzontale: Bool = false, _ v: V) async throws {
        if !orizzontale { for (largo, alto) in [(320, 568), (440, 956)] as [(CGFloat, CGFloat)] { try await disegna(nome, CGSize(width: largo, height: alto), 0.6, v, salva: false) } }
        try await disegna(nome, orizzontale ? CGSize(width: 844, height: 390) : CGSize(width: 390, height: 844), 1.5, v, salva: true)
    }
    /// A page that scrolls down must not also scroll sideways: something in it would be wider than the phone.
    private func troppoLarghe(_ v: UIView) -> [String] {
        var out = v.subviews.flatMap(troppoLarghe)
        if let s = v as? UIScrollView, s.contentSize.height > s.bounds.height + 1, s.contentSize.width > s.bounds.width + 1 { out.append("\(s.contentSize.width) in \(s.bounds.width)") }
        return out
    }
    private func disegna<V: View>(_ nome: String, _ lati: CGSize, _ attesa: Double, _ v: V, salva: Bool) async throws {
        let scena = try XCTUnwrap(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
        let w = UIWindow(windowScene: scena)
        w.frame = CGRect(origin: .zero, size: lati)
        w.rootViewController = UIHostingController(rootView: v.foregroundColor(Colori.testo).background(Colori.fondo.ignoresSafeArea()).preferredColorScheme(.dark).tint(Colori.accento))
        w.overrideUserInterfaceStyle = .dark
        w.makeKeyAndVisible()
        try await Task.sleep(nanoseconds: UInt64(attesa * 1e9))
        XCTAssertEqual(troppoLarghe(w), [], "\(nome) on a phone \(lati.width) wide")
        let i = UIGraphicsImageRenderer(size: lati, format: { let f = UIGraphicsImageRendererFormat(); f.scale = 1.5; return f }()).image { _ in w.drawHierarchy(in: w.bounds, afterScreenUpdates: true) }
        w.isHidden = true
        let d = try XCTUnwrap(i.jpegData(compressionQuality: 0.8))
        XCTAssertGreaterThan(d.count, 4000, nome)
        if salva, let dove = ProcessInfo.processInfo.environment["MYCINEMA_FOTO"] { try d.write(to: URL(fileURLWithPath: dove).appendingPathComponent(nome + ".jpg")) }
    }
    private var stato: Stato { let s = Stato(nil); s.home = .pronta(Esempi.home); return s }
    private func disegno(_ largo: CGFloat, _ alto: CGFloat) -> UIImage {
        UIGraphicsImageRenderer(size: CGSize(width: largo, height: alto)).image { c in
            for n in 0..<8 { UIColor(hue: CGFloat(n) / 8, saturation: 0.6, brightness: 0.7, alpha: 1).setFill(); c.fill(CGRect(x: largo * CGFloat(n) / 8, y: 0, width: largo / 8, height: alto)) }
        }
    }

    /// A real picture has its own shape: it must never make the page wider than the phone (seen on a real iPhone, 24 Dec 2026).
    func testLeImmaginiNonAllarganoLaPagina() throws {
        defer { Immagini.qui.prova = nil }
        let s = stato
        let t = Titolo(J(["id": "x", "tipo": "film", "titolo": "Un titolo abbastanza lungo da andare a capo", "poster": "/p", "sfondo": "/s"]))
        for (forma, i) in [("wide", disegno(1280, 720)), ("tall", disegno(400, 600)), ("very wide", disegno(2000, 300))] {
            Immagini.qui.prova = i
            for largo in [320, 390, 844] as [CGFloat] {
                func misura<V: View>(_ v: V) -> CGFloat { UIHostingController(rootView: v.environmentObject(s)).sizeThatFits(in: CGSize(width: largo, height: 3000)).width }
                XCTAssertLessThanOrEqual(misura(Evidenza(t: t, ripresa: nil)), largo, "home, \(forma)")
                XCTAssertLessThanOrEqual(misura(Testata(t: t)), largo, "title page, \(forma)")
                XCTAssertEqual(misura(Foto(percorso: "/p").frame(width: 108, height: 162)), 108, "poster, \(forma)")
            }
        }
    }

    /// The big titles of the Home: whatever page is in front, the rows below stay where they are.
    func testVetrinaAltaUguale() throws {
        let s = stato
        func t(_ id: String, _ titolo: String, _ altro: [String: Any] = [:]) -> Titolo { Titolo(J(["id": id, "tipo": "film", "titolo": titolo].merging(altro) { $1 })) }
        let titoli = [t("a", "Uno"), t("b", "Un titolo molto lungo che deve per forza andare a capo due volte", ["motivo": "Titoli del momento"]), t("c", "Tre", ["motivo": "Appena arrivato"])]
        let riprese = [try XCTUnwrap(Ripresa(J(["film": "c", "punto_s": 80, "puoi_guardare": true])))]
        for largo in [320, 390, 844] as [CGFloat] {
            func alta(_ l: [Titolo], _ scelta: String = "") -> CGFloat {
                UIHostingController(rootView: Vetrina(l, riprese, scelta: scelta).fixedSize(horizontal: false, vertical: true).environmentObject(s)).sizeThatFits(in: CGSize(width: largo, height: 3000)).height
            }
            let prima = alta(titoli)
            XCTAssertGreaterThan(prima, 200)
            for x in titoli { XCTAssertEqual(alta(titoli, x.chiave), prima, accuracy: 0.5, "\(largo) \(x.id)") }
            XCTAssertEqual(alta(titoli.reversed(), "film/b"), prima, accuracy: 0.5)
            XCTAssertEqual(alta(titoli + titoli), prima, accuracy: 0.5, "a duplicate is shown once")
            XCTAssertLessThanOrEqual(alta([titoli[0]]), prima)
        }
        XCTAssertEqual(Vetrina.davanti("film/c", titoli), 2)
        XCTAssertEqual(Vetrina.davanti("film/c", titoli.reversed()), 0)
        XCTAssertEqual(Vetrina.davanti("film/sparito", titoli), 0)
        XCTAssertEqual(Vetrina.davanti("", []), 0)
    }

    func testSchermate() async throws {
        Lingua.codice = "it"
        Immagini.qui.prova = disegno(1280, 720)
        defer { Immagini.qui.prova = nil }
        let s = stato
        try await foto("1-collegamento", Collegamento().environmentObject(s))
        try await foto("2-home", Schede().environmentObject(s))
        try await foto("2b-home-seconda", NavigationStack { ScrollView { VStack(alignment: .leading, spacing: 28) { Vetrina(Esempi.home.evidenza, Esempi.home.punti, scelta: Esempi.home.evidenza[1].chiave); Fila(nome: "Riga sotto") { ForEach(Esempi.home.film, id: \.chiave) { Locandina(t: $0) } } } } }.environmentObject(s))
        try await foto("3-film", ContenutoFilm(s: try SchedaFilm(Esempi.di("film"))).environmentObject(s))
        try await foto("4-serie", ContenutoSerie(s: try SchedaSerie(Esempi.di("serie"))).environmentObject(s))
        s.scopri = Stato.Scopri(consigliati: Esempi.di("scopri").lista("consigliati").map(Titolo.init), online: Esempi.di("scopri").lista("online").map(Titolo.init), libreria: [])
        XCTAssertEqual(s.scopri?.online.first?.pagina, .online("film-99"))
        func pagina<V: View>(_ v: V) -> some View { NavigationStack { v.navigationBarTitleDisplayMode(.inline) }.environmentObject(s) }
        try await foto("7-altro", pagina(Altro()))
        let u: [[String: Any]] = [["iso": "2026-12-28", "data": "lunedì 28 dicembre", "quando": "fra 4 giorni", "serie": "Rotaie", "id": "rotaie", "st": 1, "ep": 7, "titolo": "Il ponte"], ["iso": "2026-12-28", "data": "lunedì 28 dicembre", "quando": "fra 4 giorni", "serie": "Le città di nebbia", "id": "nebbia", "st": 2, "ep": 1, "titolo": ""]]
        let misto = Calendario(J(["arrivo": u, "arrivo_tutto": u + [["iso": "2026-12-29", "data": "martedì 29 dicembre", "quando": "fra 5 giorni", "serie": "Orbita zero", "rif": "film-7", "film": true, "extra": "cinema"], ["iso": "2026-12-29", "data": "martedì 29 dicembre", "quando": "fra 5 giorni", "serie": "Porto vecchio", "rif": "serie-5", "extra": "per_te", "st": 1, "ep": 2, "titolo": "Due"]], "consigli": true, "mancanti_prima": [["id": "morti", "titolo": "I morti che camminano", "n": 142, "hai": 35, "usciti": 177, "stagioni": "3-11", "poster": "/p"], ["id": "drago", "titolo": "Drago", "n": 44, "hai": 87, "usciti": 131, "stagioni": "4-5", "poster": "/p"], ["id": "giganti", "titolo": "Giganti", "n": 40, "hai": 0, "usciti": 40, "poster": "/p"], ["id": "x", "titolo": "Solo il nome", "n": 1]]]))
        XCTAssertEqual(misto.arrivo.map(\.pagina), [.serie("rotaie"), .serie("nebbia"), .online("film-7"), .online("serie-5")])
        XCTAssertEqual(misto.prima.map(\.pct), [19, 66, 0, 0]); XCTAssertNil(Calendario(J(["arrivo": u])).consigli)
        try await foto("8-calendario", pagina(ContenutoCalendario(c: misto)))
        try await foto("17-mancanti", pagina(ContenutoCalendario(c: misto, passate: true)))
        let consigli: [String: Any] = ["consigli": ["film": Esempi.di("scopri").lista("consigliati").map(\.d), "serie": [["chiave": "s1", "titolo": "Porto vecchio", "tipo": "serie", "tmdb": 5, "anno": "2024", "motivo": "tendenza"]]]]
        try await foto("9-consigliati", pagina(ContenutoConsigliati(o: J(consigli))))
        try await foto("9b-opzioni", FoglioOpzioni { InterruttorePc(chiave: "consigli_altro", nome: "Consigliami anche i titoli più popolari", spiega: "Spento: solo titoli simili a quelli che hai visto.", acceso: true) }.environmentObject(s))
        try await foto("10-raccolta", pagina(ContenutoRaccolta(o: J(["auto": true, "dubbi": [["sorgente": "a", "rel": "Film/x.mkv", "nuovo": "Film\\Orbita zero (2024).mkv", "motivo": "Due titoli possibili", "confermabile": true]]]))))
        let episodi = [5, 6].map { J(["sorgente": "s\($0)", "revisione": "r\($0)", "rel": "Lanterne - 0\($0).mkv", "motivo": "non riconosco il nome", "indizio": ["tipo": "serie", "cerca": "Lanterne", "stagione": 1, "episodio": $0]]) }
        XCTAssertEqual(ContenutoRaccolta.uguali(episodi, episodi[0]).map { $0.testo("sorgente") }, ["s6"])
        let mandate = CheCose.voci(episodi[0], [episodi[1]], 2, 5)
        XCTAssertEqual(mandate.map { $0["stagione"] as? Int }, [2, 2]); XCTAssertEqual(mandate.map { $0["episodio"] as? Int }, [5, 6]); XCTAssertEqual(mandate[1]["revisione"] as? String, "r6")
        try await foto("10b-raccolta-in-arrivo", pagina(ContenutoRaccolta(o: J(["auto": true, "dubbi": episodi.map(\.d), "in_arrivo": [["nome": "Rotaie.S01E07.mkv", "dimensione": 2_147_483_648, "stato": "scarica", "velocita": 5_242_880]], "arrivati": [["tipo": "serie", "id": "rotaie", "nome": "Rotaie", "stagione": 1, "episodi": [1, 2, 3], "quando": "2026-12-31 14:00"]], "lasciati": [["sorgente": "z", "nome": "z.mkv"]]]))))
        try await foto("10c-che-cose", CheCose(v: episodi[0], altri: [episodi[1]], scelta: J(["tipo": "serie", "id": 77, "titolo": "Le lanterne", "anno": "2024"])).environmentObject(s))
        try await foto("11-statistiche", pagina(ContenutoStatistiche(o: J(["pronta": true, "ore": "312 h", "ore_7": "9 h", "film_visti": 84, "per_serie": [["nome": "Rotaie", "valore": 20, "testo": "20 h"], ["nome": "Orbita", "valore": 8, "testo": "8 h"]]]))))
        try await foto("12-notifiche", pagina(ContenutoNotifiche(o: J(["voci": [["id": 7, "titolo": "Nuovi episodi usciti", "testo": "Rotaie S01E07", "quando": Date().timeIntervalSince1970 - 7200, "letta": false]]]))))
        try await foto("13-attivita", pagina(ContenutoAttivita(o: J(["in_corso": [["testo": "Cerco le sigle", "dettaglio": "Rotaie S01", "frazione": 0.4]], "finiti": [["ora": "12:10", "testo": "Backup", "ok": true]]]))))
        try await foto("14-scegli-scarico", ScegliScarico(serie: try SchedaSerie(Esempi.di("serie")), stagione: try SchedaSerie(Esempi.di("serie")).stagioni[0], episodio: try SchedaSerie(Esempi.di("serie")).stagioni[0].episodi[3]).environmentObject(s))
        var voci = (1...5).map { n -> Scaricato in var x = Scaricato(cosa: .episodio(serie: "nebbia", st: 1, ep: n), titolo: "Le città di nebbia", sotto: sigla(1, n), poster: nil, file: "p\(n)"); x.fase = .pronto; x.visto = n < 3; x.totale = 1_400_000_000; return x }
        for (n, f) in [Scaricato.Fase.corso, .pausa, .coda, .fallito].enumerated() { var x = Scaricato(cosa: .film("p\(n)"), titolo: ["Orbita zero", "La serra d'inverno", "Il faro", "Tre laghi"][n], sotto: "", poster: nil, file: "q\(n)"); x.fase = f; x.byte = 1_000_000_000; x.totale = 4_000_000_000; if f == .fallito { x.errore = "Sul PC non c'è abbastanza spazio libero" }; voci.append(x) }
        try await foto("18-scaricati", pagina(ScrollView { VStack(alignment: .leading, spacing: 8) { DaFinire(fila: voci.filter { $0.fase != .pronto }) { _ in }; Sezione("Sul telefono"); GruppoSerie(episodi: RegoleScarichi.gruppi(voci)[0], aperto: true) { _ in } } }))
        try await foto("15-impostazioni", pagina(Impostazioni()))
        try await foto("20-telecomando", pagina(ContenutoTelecomando(o: J(["salto_s": 10, "voci": [["sessione": "mc:tv", "nome": "TV del salotto", "tasti": true, "video": ["titolo": "Le città di nebbia S01E04", "pos": 1017, "durata": 2900, "pausa": false, "prima": true, "dopo": true]]]]))))
        try await foto("21-storia", pagina(ContenutoStoria(o: J(["titolo": "Le città di nebbia", "fino": ["st": 1, "ep": 2], "stagioni": [["n": 1, "episodi": [["n": 1, "titolo": "L'arrivo", "trama": "Ada trova il molo vuoto."], ["n": 2, "titolo": "Alta marea", "trama": "Il faro si riaccende."]]]]]))))
        XCTAssertEqual(ContenutoRaccolta.gruppi([J(["episodio": true, "confermabile": true, "serie": "A", "stagione": 1]), J(["sorgente": "z"]), J(["episodio": true, "confermabile": true, "serie": "A", "stagione": 1])]).map(\.count), [2, 1])
        let m = Motore(Pc("http://127.0.0.1:9"), DaGuardare(cosa: .episodio(serie: "nebbia", st: 1, ep: 4), nome: "Le città di nebbia · S01E04"))
        m.video = try Video(J(["flusso": "/api/scarica?x=1", "durata_secondi": 2900, "prossimo": ["st": 1, "ep": 5], "tracce": ["audio": [["indice": 1, "lingua": "ita", "titolo": "5.1", "preferita": true], ["indice": 2, "lingua": "eng"]], "sottotitoli": []]]))
        m.audio = 1; m.pos = 1017; m.attesa = false; m.salta = Segmento(tipo: "sigla", inizio: 1000, fine: 1100)
        try await foto("5-player", orizzontale: true, Comandi(m: m, formato: .constant(0), pip: {}))
        m.attesa = true; m.offreProssimo = true
        try await foto("5b-player-attesa-offerte", orizzontale: true, Comandi(m: m, formato: .constant(0), pip: {}))
        try await foto("5c-player-attesa-offerte-verticale", Comandi(m: m, formato: .constant(0), pip: {}))
        m.attesa = false; m.salta = nil; m.conto = 6
        try await disegna("5d-player-prossimo-compatto", CGSize(width: 650, height: 299), 0.6,
                         Comandi(m: m, formato: .constant(0), pip: {}), salva: true)
        m.offreProssimo = false
        try await foto("6-player-tracce", orizzontale: true, Comandi(m: m, formato: .constant(0), pip: {}, foglio: .tracce))
        m.domanda = Motore.Domanda(titolo: "Ti sei addormentato?", testo: "Ho messo in pausa e tengo il punto in cui eri arrivato.", si: "Continua da qui", fai: {}, no: "Torna a S01E02 · 12:40")
        try await foto("16-sei-sveglio", orizzontale: true, Comandi(m: m, formato: .constant(0), pip: {}))
        XCTAssertEqual(m.video?.audio.map(\.nome), ["Italiano · 5.1", "Inglese"])
    }
}

/// The subtitles as the system player gives them, with the second of the video they belong to.
private final class Lette: NSObject, AVPlayerItemLegibleOutputPushDelegate {
    var viste: [(Double, String)] = []
    func legibleOutput(_ output: AVPlayerItemLegibleOutput, didOutputAttributedStrings strings: [NSAttributedString], nativeSampleBuffers nativeSamples: [Any], forItemTime itemTime: CMTime) {
        if let t = strings.last?.string, t.contains("LINE") { viste.append((itemTime.seconds, t.components(separatedBy: "LINE").last ?? t)) }
    }
}

/// The real MyCinema server of this repository, with real files: sign-in, playback, track change, resume point.
@MainActor final class ConIlPcProve: XCTestCase {
    struct Fermo: Error {}
    private weak var ora: Motore?
    /// What the player was doing, for whoever reads the log.
    private func stato() -> String {
        guard let m = ora, let i = m.player.currentItem else { return "no item, error: \(ora?.errore ?? "-")" }
        let l = i.errorLog()?.events.suffix(3).map { "\($0.errorStatusCode) \($0.errorDomain)" } ?? []
        let e = (i.error as NSError?).map { "\($0.domain) \($0.code)" } ?? "-"
        let flusso = m.video.map { $0.sessione.isEmpty ? "direct/local" : "prepared" } ?? "-"
        let accessi = i.accessLog()?.events.last
        return "pos \(m.pos) attesa \(m.attesa) status \(i.status.rawValue) control \(m.player.timeControlStatus.rawValue) rate \(m.player.rate) error \(m.errore ?? "-") \(e) log \(l) flow \(flusso) duration \(m.durata) bytes \(accessi?.numberOfBytesTransferred ?? 0) stalls \(accessi?.numberOfStalls ?? 0) bitrate \(accessi?.observedBitrate ?? 0)"
    }
    private func finche(_ cosa: String, _ secondi: Double = 40, _ vero: () -> Bool) async throws {
        let fine = Date().addingTimeInterval(secondi)
        while !vero() { if Date() > fine { XCTFail("not reached: " + cosa + " | " + stato() + " | " + Registro.tutto.suffix(6).joined(separator: " / ")); throw Fermo() }; try await Task.sleep(nanoseconds: 200_000_000) }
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
        // «LINE n» is written at the second n: one second later must be seen at n + 1, and the video starts again from the same point.
        XCTAssertTrue(m.puoSpostareSub)
        let vecchio = m.player.currentItem, dove = m.pos
        m.spostaSub(0.5); m.spostaSub(0.5)
        try await finche("open again with the subtitles moved", 60) { m.player.currentItem !== vecchio && m.pos >= dove - 2 && !m.attesa || m.errore != nil }
        XCTAssertNil(m.errore, stato()); XCTAssertEqual(m.scartoSub, 1); XCTAssertLessThan(m.pos, dove + 30)
        let lette = Lette()
        let uscita = AVPlayerItemLegibleOutput(); uscita.setDelegate(lette, queue: .main)
        m.player.currentItem?.add(uscita)
        try await finche("subtitles seen", 60) { lette.viste.count >= 3 }
        for (quando, testo) in lette.viste { XCTAssertEqual(quando, (Double(testo.filter(\.isNumber)) ?? -99) + 1, accuracy: 0.6, "\(lette.viste)") }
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
        XCTAssertNil(h.errore, stato())
        XCTAssertEqual(h.player.currentItem?.presentationSize.width, 1280, stato())
        h.vai(45)
        try await finche("HEVC after a jump") { h.pos > 47 && !h.attesa }
        h.chiudi()

        // Refused without an error, «finished» as soon as it opens (Captain Marvel, Loki): the PC is asked for an easier one, from the same point.
        let r = Motore(pc, DaGuardare(cosa: .film(nuovo.id), nome: nuovo.titolo))
        ora = r
        r.avvia(20)
        try await finche("opened", 60) { r.player.currentItem != nil }
        let primo = r.player.currentItem
        NotificationCenter.default.post(name: .AVPlayerItemDidPlayToEndTime, object: primo)
        try await finche("another version after the refusal", 60) { r.player.currentItem != nil && r.player.currentItem !== primo || r.errore != nil }
        try await finche("it plays from the same point", 100) { r.pos > 22 && r.pos < 45 && !r.attesa || r.errore != nil }
        XCTAssertNil(r.errore, stato())
        XCTAssertTrue(Registro.tutto.contains { $0.contains("finito appena aperto a 20 s") }, "\(Registro.tutto.suffix(4))")
        r.chiudi()

        // A codec the iPhone cannot read: the PC converts it.
        let altro = try XCTUnwrap(home?.film.first { $0.titolo.hasPrefix("Iron Man") })
        let c = Motore(pc, DaGuardare(cosa: .film(altro.id), nome: altro.titolo))
        ora = c
        c.avvia(0)
        try await finche("converted film plays", 150) { c.pos > 2 || c.errore != nil }
        XCTAssertNil(c.errore, stato())
        XCTAssertGreaterThan(c.pos, 2, stato())
        c.chiudi()
        try await Task.sleep(nanoseconds: 1_000_000_000)

        try await ordini(pc, film)
        try await copiaSulTelefono(pc, film)
    }

    /// Another device starts a movie here and pauses it; the PC sees what this phone is doing.
    private func ordini(_ pc: Pc, _ film: Titolo) async throws {
        let s = Stato(pc.origine)
        Ascolto.qui.stato = s
        s.entra()
        defer { s.esce(); s.pc = nil; Ascolto.qui.ferma() }
        let io = "mc:" + Ascolto.dispositivo
        var ci = false
        for _ in 0..<40 where !ci { ci = try await pc.dispositivi().contains { $0.testo("sessione") == io }; if !ci { try await Task.sleep(nanoseconds: 500_000_000) } }
        XCTAssertTrue(ci, "this phone is among the devices")
        let altri = try await pc.dispositivi(escluso: Ascolto.dispositivo)
        XCTAssertFalse(altri.contains { $0.testo("sessione") == io })
        let no = try await pc.guardaSu(io, .film(film.id))
        XCTAssertNil(no)
        try await finche("the order to watch arrives", 25) { s.guarda?.cosa == .film(film.id) }
        s.guarda = nil
    }

    /// Downloaded, then watched from the file alone: every language and the subtitles are inside.
    private func copiaSulTelefono(_ pc: Pc, _ film: Titolo) async throws {
        let q = Scarichi.qui, cosa = Cosa.film(film.id)
        q.togli(cosa)
        q.soloWifi = false
        let no = await q.scarica(pc, cosa, film.titolo, "", film.poster)
        XCTAssertNil(no)
        // Paused as soon as it starts: it stays there, then goes on to the end by itself.
        await q.pausa(cosa)
        if q.di(cosa)?.fase != .pronto {
            XCTAssertEqual(q.di(cosa)?.fase, .pausa)
            try await Task.sleep(nanoseconds: 2_000_000_000)
            XCTAssertEqual(q.di(cosa)?.fase, .pausa, "a pause is not an error: \(q.di(cosa)?.errore ?? "")")
            let ancora = await q.riprendi(cosa, pc)
            XCTAssertNil(ancora)
        }
        do { try await finche("downloaded", 120) { q.di(cosa)?.fase == .pronto || q.di(cosa)?.fase == .fallito } } catch { XCTFail("download: \(String(describing: q.di(cosa)))"); throw error }
        XCTAssertEqual(q.di(cosa)?.fase, .pronto, q.di(cosa)?.errore ?? "")
        let s = try XCTUnwrap(q.pronto(cosa))
        XCTAssertEqual(s.audio.count, 2); XCTAssertEqual(s.sottotitoli.count, 1); XCTAssertGreaterThan(s.durata, 100)
        // The address of a PC that is off: only the file can play.
        let m = Motore(Pc("http://127.0.0.1:9"), DaGuardare(cosa: cosa, nome: film.titolo))
        ora = m
        m.avvia(30)
        try await finche("plays without the PC") { m.pos > 32 || m.errore != nil }
        XCTAssertNil(m.errore); XCTAssertTrue(m.locale)
        let i = try XCTUnwrap(m.player.currentItem)
        let suoni = try await i.asset.loadMediaSelectionGroup(for: .audible), testi = try await i.asset.loadMediaSelectionGroup(for: .legible)
        XCTAssertEqual(suoni?.options.count, 2); XCTAssertEqual(testi.map { Motore.scritte($0, 1).count }, 1, "\(testi?.options.map { "\($0.mediaType.rawValue) \($0.displayName) \($0.propertyList())" } ?? [])")
        let altra = try XCTUnwrap(m.video?.audio.first { $0.indice != m.audio })
        m.scegliAudio(altra)
        await m.scegliSottotitolo(m.video?.sottotitoli.first?.indice)
        try await Task.sleep(nanoseconds: 1_000_000_000)
        XCTAssertEqual(suoni.flatMap { i.currentMediaSelection.selectedMediaOption(in: $0) }, suoni?.options[m.video!.audio.firstIndex(of: altra)!])
        XCTAssertEqual(testi.flatMap { i.currentMediaSelection.selectedMediaOption(in: $0) }, testi.flatMap { Motore.scritte($0, 1).first })
        m.vai(100)
        try await finche("jump in the file") { m.pos > 101 && m.pos < 120 }
        m.chiudi()
        try await Task.sleep(nanoseconds: 500_000_000)
        XCTAssertEqual(q.di(cosa)?.posizione ?? 0, m.pos, accuracy: 3)
        await Visioni.qui.sincronizza(pc)
        let voce = try await pc.chiedi("/api/riprese").lista("riprese").first { $0.testo("film") == film.id }
        XCTAssertEqual(voce?.num("pos") ?? 0, m.pos, accuracy: 6, "the PC learns it later")
        q.togli(cosa)
        XCTAssertFalse(FileManager.default.fileExists(atPath: q.url(s).path))
    }
}
