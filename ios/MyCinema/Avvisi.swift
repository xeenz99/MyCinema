import BackgroundTasks
import UserNotifications

/// Gli avvisi di MyCinema mostrati dall'app, senza altri servizi. iOS decide quando svegliarla (di solito ogni tanto, più spesso se la si usa):
/// con il PC spento o fuori rete non succede niente e arrivano la volta dopo.
enum Avvisi {
    static let lavoro = "it.mycinema.avvisi"
    static var accesi: Bool { UserDefaults.standard.object(forKey: "avvisi_app") as? Bool ?? true }
    private static var ultimo: Int {
        get { UserDefaults.standard.object(forKey: "avvisi_ultimo") as? Int ?? -1 }
        set { UserDefaults.standard.set(newValue, forKey: "avvisi_ultimo") }
    }

    static func registra() {
        BGTaskScheduler.shared.register(forTaskWithIdentifier: lavoro, using: nil) { t in
            programma()
            let giro = Task {
                if let o = UserDefaults.standard.string(forKey: "indirizzo") {
                    let pc = Pc(o)
                    if await !Visioni.qui.inAttesa().isEmpty { await Visioni.qui.sincronizza(pc) }   // guardato senza rete
                    if accesi { await controlla(pc) }
                }
                t.setTaskCompleted(success: true)
            }
            t.expirationHandler = { giro.cancel() }
        }
    }
    static func programma() {
        guard accesi else { return BGTaskScheduler.shared.cancel(taskRequestWithIdentifier: lavoro) }
        let r = BGAppRefreshTaskRequest(identifier: lavoro)
        r.earliestBeginDate = Date(timeIntervalSinceNow: 15 * 60)
        try? BGTaskScheduler.shared.submit(r)
    }
    /// iOS lo chiede una volta sola: quando il PC è già collegato e si capisce a che serve.
    static func permesso() { if accesi { UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .sound]) { _, _ in } } }

    /// Ciò che si è già visto nell'app non torna come notifica.
    static func visti(_ n: Int) { if n > ultimo { ultimo = n } }

    /// Chiede al PC e mostra quelli nuovi. La prima volta si parte da adesso: niente avvisi vecchi tutti insieme.
    @discardableResult static func controlla(_ pc: Pc) async -> Int {
        let da = ultimo
        guard let r = try? await pc.chiedi("/api/avvisi", [URLQueryItem(name: "dopo", value: "\(da)")]) else { return 0 }
        let nuovi = da < 0 || r.si("ntfy") ? [] : r.lista("voci").filter { ($0.intero("id") ?? 0) > da }
        for v in nuovi {
            let c = UNMutableNotificationContent()
            c.title = v.testo("titolo"); c.body = v.testo("testo"); c.sound = .default; c.userInfo = ["pagina": v.testo("pagina")]
            try? await UNUserNotificationCenter.current().add(UNNotificationRequest(identifier: "avviso-\(v.intero("id") ?? 0)", content: c, trigger: nil))
        }
        visti(max(0, r.intero("ultimo") ?? 0))
        return nuovi.count
    }
    /// Cancellato nell'app: sparisce anche dal Centro Notifiche.
    static func togli(_ id: Int?) {
        let c = UNUserNotificationCenter.current()
        if let id { c.removeDeliveredNotifications(withIdentifiers: ["avviso-\(id)"]) } else { c.removeAllDeliveredNotifications() }
    }
    /// Le pagine del PC che esistono anche qui; per le altre si apre l'elenco degli avvisi.
    static func destinazione(_ pagina: String) -> Pagina? {
        switch pagina {
        case "uscite", "calendario": return .calendario
        case "raccolta": return .raccolta
        case "home": return nil
        default: return Pagina(link: "#/" + pagina) ?? .notifiche
        }
    }
}
