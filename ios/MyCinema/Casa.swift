import Network
import SwiftUI

/// Le ultime cose andate storte: servono solo se si prepara una segnalazione, e restano sul telefono.
enum Registro {
    private static let fila = DispatchQueue(label: "registro")
    private static var righe: [String] = []
    static func scrivi(_ t: String) { let r = ISO8601DateFormatter().string(from: Date()) + " " + t.prefix(400); fila.async { righe.append(r); if righe.count > 150 { righe.removeFirst() } } }
    static var tutto: [String] { fila.sync { righe } }
}

/// Sveglia il PC dalla sospensione: un pacchetto con il suo codice di rete, mandato proprio a lui. iOS non lascia chiamare tutta la rete senza un permesso
/// di Apple, e a un PC che dorme basta quello diretto.
enum Sveglia {
    static func pacchetto(_ mac: String) -> Data? {
        let b = mac.split(whereSeparator: { ":-".contains($0) }).compactMap { UInt8($0, radix: 16) }
        guard b.count == 6 else { return nil }
        return Data(repeating: 0xFF, count: 6) + (0..<16).reduce(into: Data()) { d, _ in d.append(contentsOf: b) }
    }
    /// L'indirizzo con cui si apre il PC può essere del Wi-Fi o di Tailscale, che quando dorme non sentono: si chiama anche quello del cavo.
    static func indirizzi(_ origine: String, _ cavo: String?) -> [String] {
        var fuori: [String] = []
        for a in [cavo, URL(string: origine)?.host] { if let a, !a.isEmpty, !fuori.contains(a) { fuori.append(a) } }
        return fuori
    }
    static func manda(_ mac: String, _ indirizzi: [String]) {
        guard let p = pacchetto(mac) else { return }
        for casa in indirizzi { for porta in [9, 7] as [NWEndpoint.Port] {
            let c = NWConnection(host: NWEndpoint.Host(casa), port: porta, using: .udp)
            c.stateUpdateHandler = { s in if case .ready = s { for _ in 0..<3 { c.send(content: p, completion: .idempotent) }; DispatchQueue.main.asyncAfter(deadline: .now() + 1) { c.cancel() } } }
            c.start(queue: .main)
            DispatchQueue.main.asyncAfter(deadline: .now() + 10) { c.cancel() }
        } }
    }
}

/// «Sveglia il PC» e «Riprova», dove il PC non risponde.
struct TastiSveglia: View {
    @EnvironmentObject var stato: Stato
    var body: some View {
        if stato.svegliando {
            HStack(spacing: 12) { ProgressView(); Text(tr("Sveglio il PC… può volerci un minuto.", "Waking the PC… it can take a minute.")).foregroundColor(Colori.tenue) }.frame(minHeight: 50)
        } else {
            VStack(spacing: 10) {
                if stato.mac != nil { Button { stato.svegliaPc() } label: { Label(tr("Sveglia il PC", "Wake the PC"), systemImage: "power") }.buttonStyle(Pieno()) }
                Button(tr("Riprova", "Retry")) { if case .assente = stato.home { stato.home = .niente }; stato.rileggi() }.buttonStyle(Pieno(principale: false))
            }.frame(maxWidth: 280)
        }
    }
}

struct Altri: Identifiable, Equatable { let id, nome: String }

/// Gli altri telefoni di casa: lo stesso scaricamento parte anche lì.
struct AncheSu: View {
    @EnvironmentObject var stato: Stato
    var body: some View {
        if !stato.altri.isEmpty {
            Text(tr("Scarica anche su", "Download on these too")).font(.subheadline.weight(.semibold)).padding(.top, 6)
            ScrollView(.horizontal, showsIndicators: false) {
                HStack { ForEach(stato.altri) { a in Pastiglia(testo: a.nome, attiva: stato.ancheSu.contains(a.id)) { if stato.ancheSu.remove(a.id) == nil { stato.ancheSu.insert(a.id) } } } }
            }
        }
    }
}

/// Adattato allo schermo o originale, vedendo quanto pesano.
struct ScegliTaglia: View {
    @EnvironmentObject var stato: Stato
    @Environment(\.dismiss) private var chiudi
    let t: Stato.Taglia
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                Text([t.titolo, t.sotto].filter { !$0.isEmpty }.joined(separator: " ")).font(.title3.weight(.bold)).accessibilityAddTraits(.isHeader)
                if t.adatta > 0 { Button(tr("Adatto a questo iPhone · circa ", "Fit for this iPhone · about ") + peso(t.adatta)) { chiudi(); stato.scegli(t, originale: false) }.buttonStyle(Pieno()) }
                Button(tr("Originale · ", "Original · ") + peso(t.originale)) { chiudi(); stato.scegli(t, originale: true) }.buttonStyle(Pieno(principale: t.adatta <= 0))
                AncheSu()
                if t.adatta > 0 { Text(tr("Adattato: stessi colori e stessa nitidezza su questo schermo, ma occupa meno. Prima lo prepara il PC. La scelta vale anche per le stagioni e per gli episodi che si scaricano da soli.",
                                          "Fitted: same colours and same sharpness on this screen, in less space. The PC prepares it first. The choice also applies to seasons and to episodes that download by themselves.")).font(.footnote).foregroundColor(Colori.debole) }
            }.padding(24)
        }.foregroundColor(Colori.testo).background(Colori.pannello.ignoresSafeArea()).presentationDetents([.medium, .large])
    }
}

/// Serve ai consigli. Di nuovo sullo stesso pollice: si toglie.
struct Pollici: View {
    @EnvironmentObject var stato: Stato
    let t: Titolo
    let giudizio: Int
    let chi: [String: Any]
    var body: some View {
        if t.tmdb != nil {
            Azione(nome: tr("Mi piace", "I like it"), icona: giudizio == 1 ? "hand.thumbsup.fill" : "hand.thumbsup", attiva: giudizio == 1) { segna(1) }
            Azione(nome: tr("Non fa per me", "Not for me"), icona: giudizio == -1 ? "hand.thumbsdown.fill" : "hand.thumbsdown", attiva: giudizio == -1) { segna(-1) }
        }
    }
    private func segna(_ v: Int) { stato.fai("giudica", chi.merging(["voto": giudizio == v ? 0 : v]) { _, b in b }) }
}

/// «La storia fin qui»: le trame degli episodi già visti, l'ultima stagione per prima.
struct PaginaStoria: View {
    let id: String
    var body: some View { Lettura(leggi: { try await $0.pagina("storia", [URLQueryItem(name: "serie", value: id)]) }) { ContenutoStoria(o: $0) } }
}
struct ContenutoStoria: View {
    let o: J
    var body: some View {
        Pagina1(titolo: tr("La storia fin qui", "The story so far")) {
            if let f = o.ogg("fino"), !o.lista("stagioni").isEmpty {
                let fino = sigla(f.intero("st") ?? 0, f.intero("ep") ?? 0)
                Vuoto(o.testo("titolo") + ". " + tr("Fino a \(fino). Niente su quello che viene dopo.", "Up to \(fino). Nothing about what comes next."))
                ForEach(Array(o.lista("stagioni").reversed().enumerated()), id: \.offset) { _, st in
                    Sezione(tr("Stagione \(st.intero("n") ?? 0)", "Season \(st.intero("n") ?? 0)"))
                    ForEach(Array(st.lista("episodi").enumerated()), id: \.offset) { _, e in
                        VStack(alignment: .leading, spacing: 4) {
                            Text("\(e.intero("n") ?? 0). " + e.testo("titolo")).font(.subheadline.weight(.semibold))
                            Text(e.testo("trama")).font(.subheadline).foregroundColor(Colori.tenue).lineSpacing(3)
                        }.padding(.horizontal, 18).padding(.vertical, 6)
                    }
                }
            } else { Vuoto(tr("Per gli episodi che hai visto non ci sono trame.", "No plot is available for the episodes you have watched.")) }
        }
    }
}

// ---------------------------------------------------------------- telecomando
struct PaginaTelecomando: View {
    var body: some View { Lettura(leggi: { try await $0.pagina("telecomando", [URLQueryItem(name: "dispositivo", value: Ascolto.dispositivo)]) }, ancora: { _ in 1.5 }) { ContenutoTelecomando(o: $0) } }
}

/// Il telefono come telecomando di ciò che è acceso in casa.
struct ContenutoTelecomando: View {
    @EnvironmentObject var stato: Stato
    let o: J
    @State private var scelto = ""
    @State private var testo = ""
    /// Nelle prove, al posto del PC.
    var manda: ((String, [String: Any]) -> Void)?
    var body: some View {
        let voci = o.lista("voci")
        // Senza una scelta: chi sta guardando, poi la TV.
        let d = voci.first { $0.testo("sessione") == scelto } ?? voci.first { $0.ogg("video") != nil } ?? voci.first { $0.si("tasti") } ?? voci.first
        ScrollView {
            VStack(spacing: 24) {
                if let d {
                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack { ForEach(Array(voci.enumerated()), id: \.offset) { _, v in Pastiglia(testo: v.testo("nome"), attiva: v.testo("sessione") == d.testo("sessione")) { scelto = v.testo("sessione") } } }
                    }
                    if let v = d.ogg("video") { video(v, d) } else { Text(tr("Non sta riproducendo niente.", "Nothing is playing.")).foregroundColor(Colori.debole) }
                    if d.si("volume") {
                        HStack(spacing: 22) {
                            tasto("minus", tr("Abbassa il volume", "Volume down"), 52) { ordina(d, "volume", ["di": -1]) }
                            Image(systemName: "speaker.wave.2").foregroundColor(Colori.tenue)
                            tasto("plus", tr("Alza il volume", "Volume up"), 52) { ordina(d, "volume", ["di": 1]) }
                        }
                    }
                    if d.si("tasti") { tasti(d) }
                } else { Vuoto(tr("Apri CineFresh sulla TV, sul PC o su un altro telefono: compare qui.", "Open CineFresh on the TV, on the PC or on another phone: it appears here.")) }
            }.padding(18)
        }.navigationTitle(tr("Telecomando", "Remote control"))
    }
    private func video(_ v: J, _ d: J) -> some View {
        let salto = o.intero("salto_s") ?? 10, pos = v.num("pos"), durata = v.num("durata"), segno = [5, 10, 15, 30].contains(salto) ? salto : 10
        return VStack(spacing: 20) {
            HStack(spacing: 14) {
                Foto(percorso: v.opz("poster"), titolo: v.testo("titolo")).frame(width: 64, height: 96).clipShape(RoundedRectangle(cornerRadius: 8))
                VStack(alignment: .leading, spacing: 8) {
                    Text(v.testo("titolo")).font(.headline).lineLimit(2).accessibilityAddTraits(.isHeader)
                    if durata > 0 { Barretta(pct: Int(pos * 100 / durata)); Text(orologio(pos) + " / " + orologio(durata)).font(.footnote.monospacedDigit()).foregroundColor(Colori.debole) }
                }.frame(maxWidth: .infinity, alignment: .leading)
            }
            HStack(spacing: 20) {
                tasto("gobackward.\(segno)", tr("Indietro di \(salto) secondi", "Back \(salto) seconds")) { ordina(d, "salta", ["di": -salto]) }
                tasto(v.si("pausa") ? "play.fill" : "pause.fill", v.si("pausa") ? tr("Riprendi il video", "Resume") : tr("Pausa", "Pause"), 84, pieno: true) { ordina(d, v.si("pausa") ? "riprendi" : "pausa") }
                tasto("goforward.\(segno)", tr("Avanti di \(salto) secondi", "Forward \(salto) seconds")) { ordina(d, "salta", ["di": salto]) }
            }
            HStack(spacing: 14) {
                if v.si("prima") { tasto("backward.end.fill", tr("Episodio precedente", "Previous episode"), 52) { ordina(d, "prima") } }
                tasto("stop.fill", tr("Ferma il video", "Stop the video"), 52) { ordina(d, "ferma") }
                if v.si("dopo") { tasto("forward.end.fill", tr("Prossimo episodio", "Next episode"), 52) { ordina(d, "dopo") } }
            }
        }
    }
    private func tasti(_ d: J) -> some View {
        func t(_ k: String) -> () -> Void { { ordina(d, "tasto", ["tasto": k]) } }
        return VStack(spacing: 20) {
            VStack(spacing: 8) {
                tasto("chevron.up", tr("Su", "Up"), 68, fai: t("su"))
                HStack(spacing: 8) {
                    tasto("chevron.left", tr("Sinistra", "Left"), 68, fai: t("sinistra"))
                    Button(action: t("ok")) { Text("OK").font(.headline).foregroundColor(.black).frame(width: 80, height: 80).background(Circle().fill(.white)) }.buttonStyle(.plain)
                    tasto("chevron.right", tr("Destra", "Right"), 68, fai: t("destra"))
                }
                HStack(spacing: 8) {
                    tasto("arrow.uturn.backward", tr("Indietro", "Back"), 56, fai: t("indietro"))
                    tasto("chevron.down", tr("Giù", "Down"), 68, fai: t("giu"))
                    Color.clear.frame(width: 56, height: 56)
                }
            }.padding(18).background(RoundedRectangle(cornerRadius: 32).fill(Colori.pannello))
            HStack {
                TextField(tr("Cerca un titolo sulla TV", "Search a title on the TV"), text: $testo).submitLabel(.search).onSubmit { scrivi(d) }.padding(13).background(RoundedRectangle(cornerRadius: 14).fill(Colori.pannello))
                Button(tr("Manda", "Send")) { scrivi(d) }.buttonStyle(Pieno(principale: false, stretto: true))
            }
        }
    }
    private func scrivi(_ d: J) { let t = testo.trimmingCharacters(in: .whitespaces); if !t.isEmpty { ordina(d, "testo", ["testo": t]); testo = "" } }
    private func tasto(_ icona: String, _ nome: String, _ lato: CGFloat = 60, pieno: Bool = false, fai: @escaping () -> Void) -> some View {
        Button(action: fai) { Image(systemName: icona).font(.system(size: lato * 0.38, weight: .semibold)).foregroundColor(pieno ? .black : .white).frame(width: lato, height: lato).background(Circle().fill(pieno ? Color.white : Colori.vetro)) }
            .buttonStyle(.plain).accessibilityLabel(nome)
    }
    private func ordina(_ d: J, _ comando: String, _ altro: [String: Any] = [:]) {
        if let manda { return manda(comando, altro) }
        guard let pc = stato.pc else { return }
        let corpo = altro.merging(["sessione": d.testo("sessione"), "comando": comando]) { _, b in b }
        Task { do { let r = try await pc.chiedi("/api/comanda", corpo: corpo); if !r.si("ok") { stato.di(r.testo("errore")) } } catch { stato.di(tr("Il PC non risponde.", "The PC does not answer.")) } }
    }
}

/// Il foglio di iOS per mandare o salvare un file.
struct Condividi: UIViewControllerRepresentable {
    let file: URL
    func makeUIViewController(context: Context) -> UIActivityViewController { UIActivityViewController(activityItems: [file], applicationActivities: nil) }
    func updateUIViewController(_ v: UIActivityViewController, context: Context) {}
}
