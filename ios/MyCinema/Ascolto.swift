import UIKit

/// Gli ordini dagli altri dispositivi: «guarda questo qui», «pausa», «sei sveglio?». Con l'app davanti una richiesta resta aperta sul PC e
/// risponde quando c'è un ordine. Se il PC non risponde ci si ferma: insistere lo sveglierebbe di continuo.
@MainActor final class Ascolto {
    static let qui = Ascolto()
    weak var stato: Stato?
    weak var motore: Motore?
    var sveglio = false
    private var giro: Task<Void, Never>?
    private var senzaOrdini: String?   // un MyCinema di prima, che non li conosce

    static var dispositivo: String {
        if let d = UserDefaults.standard.string(forKey: "dispositivo") { return d }
        let d = "iph-" + UUID().uuidString.replacingOccurrences(of: "-", with: "").lowercased()
        UserDefaults.standard.set(d, forKey: "dispositivo")
        return d
    }

    private func manda(_ pc: Pc, _ attesa: Int) async throws {
        var corpo: [String: Any] = ["dispositivo": Ascolto.dispositivo, "nome": UIDevice.current.name, "app": "MyCinema per iPhone", "attesa": attesa, "sveglio": sveglio]
        sveglio = false
        if let v = motore?.videoOra() { corpo["video"] = v }
        let r = try await pc.chiedi("/api/comandi", corpo: corpo, attesa: 45)
        guard r.si("ok"), r.d["ordini"] != nil else { senzaOrdini = pc.origine; throw Guasto.risposta("ordini") }
        if Task.isCancelled { return }
        r.lista("ordini").forEach(esegui)
    }

    /// Dopo una richiesta riuscita il PC è sveglio: si può restare in ascolto.
    func avvia() {
        guard giro == nil, let pc = stato?.pc, pc.collegato, pc.origine != senzaOrdini, stato?.davanti == true || motore != nil else { return }
        giro = Task { [weak self] in
            do { while !Task.isCancelled { try await self?.manda(pc, 20) } } catch {}
            if !Task.isCancelled { self?.giro = nil }
        }
    }
    /// Pausa, ripresa, un altro video: il PC lo sa subito.
    func novita() {
        guard giro != nil, let pc = stato?.pc else { return }
        Task { try? await manda(pc, 0) }
    }
    /// L'app va in secondo piano. Con un video nel riquadro si resta in ascolto.
    func ferma() {
        guard motore == nil, let g = giro else { return }
        g.cancel(); giro = nil
        guard let pc = stato?.pc else { return }
        Task { _ = try? await pc.chiedi("/api/comandi", corpo: ["dispositivo": Ascolto.dispositivo, "chiuso": true]) }
    }

    func esegui(_ o: J) {
        if o.testo("ordine") == "scarichi" { stato?.chiestiQui(); return }
        guard o.testo("ordine") == "guarda" else { motore?.ordine(o); return }
        guard let c = Cosa(o) else { return }
        let da = o.d["posizione"] == nil || o.d["posizione"] is NSNull ? nil : o.num("posizione")
        if let m = motore { m.passaA(c, o.testo("nome"), da) } else { stato?.guarda = DaGuardare(cosa: c, nome: o.testo("nome"), da: da) }
    }
}
