import SwiftUI

// ---------------------------------------------------------------- collegamento
struct Collegamento: View {
    @EnvironmentObject var stato: Stato
    var chiediPin = false
    @State private var indirizzo = ""
    @State private var pin = ""
    @State private var errore: String?
    @State private var attende = false
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                Text("CineFresh").font(.system(size: 34, weight: .heavy)).padding(.top, 40).accessibilityAddTraits(.isHeader)
                if chiediPin {
                    Text(tr("Scrivi il PIN che vedi sul PC, in Impostazioni › Telefono e TV.", "Type the PIN shown on the PC, in Settings › Phone and TV.")).foregroundColor(Colori.tenue)
                    campo(SecureField("PIN", text: $pin).keyboardType(.numberPad).textContentType(.oneTimeCode))
                } else {
                    Text(tr("Sul PC apri CineFresh, Impostazioni › Telefono e TV, e copia qui l'indirizzo.", "On the PC open CineFresh, Settings › Phone and TV, and copy the address here.")).foregroundColor(Colori.tenue)
                    campo(TextField("192.168.1.10", text: $indirizzo).keyboardType(.URL).textInputAutocapitalization(.never).autocorrectionDisabled())
                }
                if let e = errore { Text(e).foregroundColor(Colori.errore) }
                Button(chiediPin ? tr("Entra", "Sign in") : tr("Collega", "Connect"), action: vai).buttonStyle(Pieno()).disabled(attende || (chiediPin ? pin : indirizzo).isEmpty)
                if chiediPin { Button(tr("Cambia indirizzo", "Change address")) { stato.collega(nil) }.frame(minHeight: 44) }
                Text(tr("Versione ", "Version ") + Pc.versione).font(.footnote).foregroundColor(Colori.debole)
            }.padding(24).frame(maxWidth: 520).frame(maxWidth: .infinity)
        }
    }
    private func campo<V: View>(_ v: V) -> some View { v.font(.title3).padding(15).background(RoundedRectangle(cornerRadius: 14).fill(Colori.pannello)).overlay(RoundedRectangle(cornerRadius: 14).stroke(Colori.bordo)).submitLabel(.go).onSubmit(vai) }
    private func vai() {
        errore = nil
        if !chiediPin {
            guard let o = normalizzaIndirizzo(indirizzo) else { errore = tr("Indirizzo non valido.", "Invalid address."); return }
            return stato.collega(o)
        }
        guard let pc = stato.pc else { return }
        attende = true
        Task {
            do { if let e = try await pc.accedi(pin) { errore = e } else { stato.home = .niente; stato.rileggi() } } catch { errore = tr("Il PC non risponde.", "The PC does not answer.") }
            attende = false
        }
    }
}

/// Finché la libreria non c'è si dice perché.
struct Attesa<C: View>: View {
    @EnvironmentObject var stato: Stato
    @ViewBuilder let contenuto: (Home) -> C
    var body: some View {
        switch stato.home {
        case .pronta(let h) where !h.vuota: contenuto(h)
        case .pronta: messaggio(tr("Nessun video ancora. Aggiungili dal PC.", "No videos yet. Add them from the PC."))
        case .inLettura(let m): VStack(spacing: 14) { ProgressView(); Text(m).foregroundColor(Colori.tenue) }.frame(maxWidth: .infinity, maxHeight: .infinity)
        case .daConfigurare: messaggio(tr("Finisci la prima configurazione sul PC.", "Finish the first setup on the PC."))
        case .guasto(let m): messaggio(m)
        case .assente: messaggio(tr("Il PC non risponde. Controlla che sia acceso e che CineFresh sia aperto.", "The PC does not answer. Check that it is on and CineFresh is open."))
        case .niente, .pin: ProgressView().frame(maxWidth: .infinity, maxHeight: .infinity)
        }
    }
    private func messaggio(_ t: String) -> some View {
        VStack(spacing: 18) {
            Text(t).multilineTextAlignment(.center).foregroundColor(Colori.tenue)
            if case .assente = stato.home { TastiSveglia() } else { Button(tr("Riprova", "Retry")) { stato.home = .niente; stato.rileggi() }.buttonStyle(Pieno(principale: false)).frame(maxWidth: 220) }
            if Scarichi.qui.elenco.contains(where: { $0.fase == .pronto }) {
                Text(tr("Intanto puoi guardare i video scaricati.", "Meanwhile you can watch the downloaded videos.")).foregroundColor(Colori.tenue)
                NavigationLink(value: Pagina.scaricati) { Label(tr("Scaricati", "Downloads"), systemImage: "arrow.down.circle") }.buttonStyle(Pieno()).frame(maxWidth: 260)
            }
        }.padding(32).frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}

// ---------------------------------------------------------------- home ed elenchi
struct Locandina: View {
    let t: Titolo
    var largo: CGFloat = 118
    var body: some View {
        let carta = VStack(alignment: .leading, spacing: 6) {
            Foto(percorso: t.poster, titolo: t.titolo).frame(width: largo, height: largo * 1.5).clipShape(RoundedRectangle(cornerRadius: 12))
                .overlay(alignment: .topTrailing) { if t.finito { Image(systemName: "checkmark.circle.fill").foregroundStyle(.black, Colori.ok).padding(6) } }
                .overlay(alignment: .bottom) { if !t.finito, t.pct > 0 { Barretta(pct: t.pct).padding(7) } }
            Text(t.titolo).font(.footnote.weight(.semibold)).lineLimit(1).frame(width: largo, alignment: .leading)
        }.accessibilityElement(children: .ignore).accessibilityLabel(t.titolo + (t.finito ? ", " + tr("visto", "watched") : ""))
        if let p = t.pagina { NavigationLink(value: p) { carta }.buttonStyle(.plain) } else { carta }
    }
}

struct Fila<C: View>: View {
    let nome: String
    @ViewBuilder let contenuto: () -> C
    var body: some View {
        VStack(alignment: .leading, spacing: 11) {
            Text(nome).font(.title3.weight(.bold)).padding(.horizontal, 18).accessibilityAddTraits(.isHeader)
            ScrollView(.horizontal, showsIndicators: false) { LazyHStack(alignment: .top, spacing: 12, content: contenuto).padding(.horizontal, 18) }
        }
    }
}

struct PaginaHome: View {
    @EnvironmentObject var stato: Stato
    var body: some View {
        Attesa { h in
            ScrollView {
                VStack(alignment: .leading, spacing: 28) {
                    if stato.muto { VStack(spacing: 12) { Text(tr("Il PC non risponde: quello che vedi è di prima.", "The PC does not answer: this is what it said before.")).foregroundColor(Colori.stella); TastiSveglia() }.frame(maxWidth: .infinity).padding(18) }
                    if !h.evidenza.isEmpty { Vetrina(h.evidenza, h.punti) }
                    if !h.continua.isEmpty {
                        Fila(nome: tr("Continua a guardare", "Continue watching")) {
                            ForEach(h.continua) { r in
                                Button { stato.guarda = DaGuardare(cosa: r.cosa, nome: r.nome, da: nil) } label: {
                                    VStack(alignment: .leading, spacing: 6) {
                                        Foto(percorso: r.sfondo ?? r.poster).frame(width: 220, height: 124).clipShape(RoundedRectangle(cornerRadius: 12))
                                            .overlay { Image(systemName: "play.fill").font(.title2).shadow(radius: 6) }.overlay(alignment: .bottom) { Barretta(pct: r.pct).padding(8) }
                                        Text(r.titolo).font(.subheadline.weight(.semibold)).lineLimit(1)
                                        Text([r.sotto, r.resto > 0 ? tr("mancano \(r.resto) min", "\(r.resto) min left") : ""].filter { !$0.isEmpty }.joined(separator: " · ")).font(.footnote).foregroundColor(Colori.debole)
                                    }.frame(width: 220, alignment: .leading)
                                }.buttonStyle(.plain).disabled(!r.puoiGuardare)
                                .contextMenu {
                                    if h.riprese != nil { Button { stato.nascondiContinua(r.cosa) } label: { Label(tr("Rimuovi da Continua a guardare", "Remove from Continue watching"), systemImage: "eye.slash") } }
                                }
                            }
                        }
                    }
                    if !h.coda.isEmpty { Fila(nome: tr("La tua coda", "Your queue")) { ForEach(h.coda, id: \.chiave) { Locandina(t: $0) } } }
                    if let s = stato.scopri {
                        ForEach([(tr("Consigliati per te", "Recommended for you"), s.consigliati), (tr("Popolari online", "Popular online"), s.online), (tr("Popolari nella tua libreria", "Popular in your library"), s.libreria)], id: \.0) { nome, titoli in
                            if !titoli.isEmpty { Fila(nome: nome) { ForEach(titoli.prefix(30), id: \.chiave) { Locandina(t: $0) } } }
                        }
                    }
                    ForEach([(tr("In uscita", "Coming soon"), h.uscita), (tr("Appena arrivati", "Just arrived"), h.nuovi), (tr("Serie", "TV Shows"), h.serie), ("Anime", h.anime), (tr("Film", "Movies"), h.film)], id: \.0) { nome, titoli in
                        if !titoli.isEmpty { Fila(nome: nome) { ForEach(titoli.prefix(30), id: \.chiave) { Locandina(t: $0) } } }
                    }
                }.padding(.bottom, 30)
            }.refreshable { stato.rileggi() }
        }
        .navigationTitle("CineFresh").navigationBarTitleDisplayMode(.inline)
        .toolbar {
            NavigationLink(value: Pagina.cerca) { Image(systemName: "magnifyingglass").accessibilityLabel(tr("Cerca", "Search")) }
            NavigationLink(value: Pagina.notifiche) { Image(systemName: stato.notificheNuove > 0 ? "bell.badge.fill" : "bell").accessibilityLabel(tr("Notifiche", "Notifications") + (stato.notificheNuove > 0 ? ", \(stato.notificheNuove)" : "")) }
        }
    }
}

/// I titoli grandi della Home, da scorrere. Tutte le pagine sono alte quanto la più alta: righe, pulsanti e puntini non si muovono.
struct Vetrina: View {
    private let titoli: [Titolo]
    private let riprese: [Ripresa]
    @State private var scelta: String
    init(_ tutti: [Titolo], _ riprese: [Ripresa], scelta: String = "") {
        var gia = Set<String>()
        titoli = tutti.filter { gia.insert($0.chiave).inserted }
        self.riprese = riprese
        _scelta = State(initialValue: scelta)
    }
    /// Il titolo davanti resta lo stesso quando la Home si rilegge; se non c'è più si torna al primo.
    static func davanti(_ scelta: String, _ titoli: [Titolo]) -> Int { titoli.firstIndex { $0.chiave == scelta } ?? 0 }
    private func pagina(_ t: Titolo, misura: Bool = false) -> Evidenza { Evidenza(t: t, ripresa: riprese.first { $0.corrisponde(t) }, misura: misura) }

    var body: some View {
        let n = Vetrina.davanti(scelta, titoli)
        VStack(spacing: 8) {
            ZStack(alignment: .top) { ForEach(titoli, id: \.chiave) { pagina($0, misura: true).fixedSize(horizontal: false, vertical: true) } }
                .hidden().accessibilityHidden(true)
                .overlay {
                    if titoli.count > 1 {
                        TabView(selection: Binding(get: { titoli[n].chiave }, set: { scelta = $0 })) { ForEach(titoli, id: \.chiave) { pagina($0).tag($0.chiave) } }
                            .tabViewStyle(.page(indexDisplayMode: .never))
                    } else if let t = titoli.first { pagina(t) }
                }
            if titoli.count > 1 {
                HStack(spacing: 6) { ForEach(titoli.indices, id: \.self) { i in Capsule().fill(Color.white.opacity(i == n ? 1 : 0.35)).frame(width: i == n ? 22 : 7, height: 7) } }
                    .accessibilityElement().accessibilityLabel(tr("Titolo \(n + 1) di \(titoli.count)", "Title \(n + 1) of \(titoli.count)"))
                    .accessibilityAdjustableAction { verso in
                        let nuovo = verso == .increment ? n + 1 : n - 1
                        if titoli.indices.contains(nuovo) { scelta = titoli[nuovo].chiave }
                    }
            }
        }
    }
}

struct Evidenza: View {
    @EnvironmentObject var stato: Stato
    @Environment(\.horizontalSizeClass) private var larghezza
    @Environment(\.verticalSizeClass) private var altezza
    let t: Titolo
    let ripresa: Ripresa?
    /// Solo per sapere quanto è alta: niente immagine.
    var misura = false
    private var lati: Bool { larghezza == .regular || altezza == .compact }
    var body: some View {
        VStack(spacing: -30) {   // il testo sale sulla parte sfumata
            Group { if misura { Color.clear } else { Foto(percorso: t.sfondo ?? t.poster, intera: true) } }
                .aspectRatio(16 / 9, contentMode: .fit).frame(maxWidth: 480).fixedSize(horizontal: false, vertical: true)   // mai più piccola per fare posto al testo
                .mask(LinearGradient(stops: [.init(color: .clear, location: 0), .init(color: .black, location: 0.1), .init(color: .black, location: 0.55), .init(color: .clear, location: 1)], startPoint: .top, endPoint: .bottom))
                .mask(LinearGradient(stops: [.init(color: lati ? .clear : .black, location: 0), .init(color: .black, location: 0.14), .init(color: .black, location: 0.86), .init(color: lati ? .clear : .black, location: 1)], startPoint: .leading, endPoint: .trailing))
            VStack(alignment: .leading, spacing: 9) {
                if !t.motivo.isEmpty { Text(t.motivo.uppercased()).font(.caption.weight(.bold)).foregroundColor(Colori.accento) }
                Text(t.titolo).font(.system(size: 30, weight: .heavy)).lineLimit(2).accessibilityAddTraits(.isHeader)
                HStack(spacing: 10) {
                    if let r = ripresa, r.puoiGuardare { Button { stato.guarda = DaGuardare(cosa: r.cosa, nome: r.nome, da: nil) } label: { Label(r.etichetta, systemImage: "play.fill") }.buttonStyle(Pieno()) }
                    if let p = t.pagina { NavigationLink(value: p) { Text(tr("Apri", "Open")) }.buttonStyle(Pieno(principale: false)) }
                }.frame(maxWidth: 380, minHeight: 50)
            }.padding(.horizontal, 18).padding(.bottom, 6).frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .bottomLeading)
        }
    }
}

enum Ordine: String, CaseIterable { case nome, aggiunti, voto, anno
    var testo: String { switch self { case .nome: return tr("Nome", "Name"); case .aggiunti: return tr("Aggiunti", "Added"); case .voto: return tr("Voto", "Rating"); case .anno: return tr("Anno", "Year") } }
    func applica(_ l: [Titolo]) -> [Titolo] { switch self { case .nome: return l.sorted { semplice($0.titolo) < semplice($1.titolo) }; case .aggiunti: return l.sorted { $0.aggiunto > $1.aggiunto }; case .voto: return l.sorted { (Double($0.voto) ?? 0) > (Double($1.voto) ?? 0) }; case .anno: return l.sorted { $0.anno > $1.anno } } }
}

struct Griglia: View {
    let titoli: [Titolo]
    var body: some View { LazyVGrid(columns: [GridItem(.adaptive(minimum: 104), spacing: 12)], spacing: 18) { ForEach(titoli, id: \.chiave) { Locandina(t: $0, largo: 108) } }.padding(.horizontal, 14) }
}

struct Elenco: View {
    let titolo: String
    let quali: (Home) -> [Titolo]
    @State private var ordine = Ordine.nome
    @State private var daVedere = false
    var body: some View {
        Attesa { h in
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack {
                            Pastiglia(testo: tr("Da vedere", "Unwatched"), attiva: daVedere) { daVedere.toggle() }
                            ForEach(Ordine.allCases, id: \.self) { o in Pastiglia(testo: o.testo, attiva: ordine == o) { ordine = o } }
                        }.padding(.horizontal, 14)
                    }
                    Griglia(titoli: ordine.applica(quali(h).filter { !daVedere || !$0.finito }))
                }.padding(.vertical, 12)
            }
        }.navigationTitle(titolo)
    }
}

// ---------------------------------------------------------------- schede
struct Testata: View {
    let t: Titolo
    var extra = ""
    var body: some View {
        ZStack(alignment: .bottomLeading) {
            Foto(percorso: t.sfondo ?? t.poster).frame(height: 300).frame(maxWidth: .infinity).clipped()
            LinearGradient(colors: [.clear, Colori.fondo], startPoint: .top, endPoint: .bottom)
            HStack(alignment: .bottom, spacing: 14) {
                Foto(percorso: t.poster, titolo: t.titolo).frame(width: 104, height: 156).clipShape(RoundedRectangle(cornerRadius: 12))
                VStack(alignment: .leading, spacing: 6) {
                    Text(t.titolo).font(.title2.weight(.heavy)).lineLimit(3).accessibilityAddTraits(.isHeader)
                    HStack(spacing: 9) { if let v = Double(t.voto), v > 0 { Text("★ " + String(format: "%.1f", v)).foregroundColor(Colori.stella).fontWeight(.bold) }; Text([t.anno, extra].filter { !$0.isEmpty }.joined(separator: " · ")) }.font(.subheadline).foregroundColor(Colori.tenue)
                    Text(t.generi.prefix(3).joined(separator: " · ")).font(.subheadline).foregroundColor(Colori.debole)
                }
            }.padding(18)
        }
    }
}

struct Azione: View {
    let nome, icona: String
    var attiva = false
    let premi: () -> Void
    var body: some View {
        Button(action: premi) { VStack(spacing: 7) { Image(systemName: icona).font(.title3); Text(nome).font(.caption.weight(.semibold)) }.frame(maxWidth: .infinity, minHeight: 56) }
            .buttonStyle(.plain).foregroundColor(attiva ? Colori.ok : Colori.testo)
    }
}

/// Legge una scheda, e la rilegge quando qualcosa è stato visto.
struct Lettura<D, C: View>: View {
    @EnvironmentObject var stato: Stato
    let leggi: (Pc) async throws -> D
    /// Ciò che il PC calcola in sottofondo si rilegge dopo questi secondi.
    var ancora: (D) -> Double? = { _ in nil }
    /// Online enrichment is optional; the local content stays visible on failure.
    var arricchisci: ((Pc, D) async throws -> D)? = nil
    @ViewBuilder let contenuto: (D) -> C
    @State private var dati: D?
    @State private var errore: String?
    var body: some View {
        Group {
            if let d = dati { contenuto(d) } else if let e = errore { Text(e).foregroundColor(Colori.tenue).padding(40) } else { ProgressView() }
        }.frame(maxWidth: .infinity, maxHeight: .infinity)
        .task(id: stato.revisione) {
            guard let pc = stato.pc else { return }
            do {
                while true {
                    let d = try await leggi(pc)
                    try Task.checkCancellation()
                    dati = d; errore = nil
                    if let arricchisci {
                        do {
                            let extra = try await arricchisci(pc, d)
                            try Task.checkCancellation()
                            dati = extra
                        } catch is CancellationError { return }
                        catch { Registro.scrivi("scheda: dettagli aggiuntivi non disponibili") }
                    }
                    guard let s = ancora(d) else { break }
                    try await Task.sleep(nanoseconds: UInt64(s * 1e9))
                }
            } catch is CancellationError {} catch Guasto.pin { stato.home = .pin } catch Guasto.risposta(let m) { errore = m } catch { errore = tr("Il PC non risponde.", "The PC does not answer.") }
        }
    }
}

/// La freccia accanto a un episodio: scarica, mostra a che punto è, poi dice che è sul telefono.
struct FrecciaEpisodio: View {
    let s: Scaricato?
    var ferma: () -> Void = {}
    let premi: () -> Void
    var body: some View {
        Group {
            switch s?.fase {
            case .pronto?: Image(systemName: "arrow.down.circle.fill").foregroundColor(Colori.ok).accessibilityLabel(tr("Sul telefono", "On this phone"))
            case .corso?, .preparo?, .coda?:
                Button(action: ferma) {   // il quadratino dentro il cerchio: toccandolo si ferma
                    ZStack { RoundedRectangle(cornerRadius: 2).fill(Colori.testo).frame(width: 8, height: 8); Circle().stroke(Colori.vetro, lineWidth: 3); Circle().trim(from: 0, to: max(0.03, CGFloat(s?.pct ?? 0) / 100)).stroke(Colori.accento, style: StrokeStyle(lineWidth: 3, lineCap: .round)).rotationEffect(.degrees(-90)) }
                        .frame(width: 22, height: 22).frame(width: 40, height: 44).contentShape(Rectangle())
                }.buttonStyle(.plain).accessibilityLabel(tr("Annulla lo scaricamento", "Cancel the download")).accessibilityValue(s.map(PaginaScaricati.stato) ?? "")
            default: Button(action: premi) { Image(systemName: "arrow.down.circle").foregroundColor(Colori.testo).frame(width: 40, height: 44).contentShape(Rectangle()) }.buttonStyle(.plain).accessibilityLabel(tr("Scarica", "Download"))
            }
        }.font(.title2).frame(width: 40, height: 44)
    }
}

/// La freccia di un film o di un episodio: scarica, o porta a ciò che c'è già.
struct BottoneScarico: View {
    @EnvironmentObject var stato: Stato
    @ObservedObject var s = Scarichi.qui
    let cosa: Cosa
    let premi: () -> Void
    var body: some View {
        if let x = s.di(cosa), x.aperto {
            Button { stato.daFermare = x } label: {
                VStack(spacing: 7) { Image(systemName: "stop.circle").font(.title3); Text("\(x.pct)%").font(.caption.weight(.semibold)) }.frame(maxWidth: .infinity, minHeight: 56).contentShape(Rectangle())
            }.buttonStyle(.plain).foregroundColor(Colori.accento).accessibilityLabel(tr("Annulla lo scaricamento", "Cancel the download")).accessibilityValue(PaginaScaricati.stato(x))
        } else if s.di(cosa)?.fase == .pronto {
            NavigationLink(value: Pagina.scaricati) {
                VStack(spacing: 7) { Image(systemName: "iphone").font(.title3); Text(tr("Sul telefono", "On this phone")).font(.caption.weight(.semibold)) }.frame(maxWidth: .infinity, minHeight: 56)
            }.buttonStyle(.plain).foregroundColor(Colori.ok)
        } else { Azione(nome: tr("Scarica", "Download"), icona: "arrow.down", premi: premi) }
    }
}

struct PaginaFilm: View {
    let id: String
    var body: some View {
        Lettura(leggi: { try await $0.film(id, soloBase: true) }, arricchisci: { pc, base in
            guard base.base.tmdb != nil else { return base }
            return try await pc.film(id)
        }) { ContenutoFilm(s: $0) }
    }
}

/// Saga, Marvel, DC…: film e serie in ordine di uscita.
struct FileCollegate: View {
    let gruppi: [GruppoCollegati]
    var body: some View {
        ForEach(gruppi, id: \.nome) { g in
            Fila(nome: g.nome) {
                ForEach(g.parti) { p in
                    let carta = VStack(alignment: .leading, spacing: 5) {
                        Foto(percorso: p.poster, titolo: p.titolo).frame(width: 104, height: 156).clipShape(RoundedRectangle(cornerRadius: 12)).opacity(p.hai || p.visto || p.questo ? 1 : 0.45)
                            .overlay(RoundedRectangle(cornerRadius: 12).stroke(p.questo ? Colori.accento : .clear, lineWidth: 2))
                        Text(p.anno + (p.serie ? tr(" · Serie", " · Series") : "") + (p.visto ? " · ✓" : "")).font(.caption).foregroundColor(Colori.debole)
                        Text(p.prossimo ? tr("Prossimo", "Up next") : p.hai || p.visto || p.questo ? " " : tr("Non sul PC", "Not on the PC")).font(.caption2.weight(.semibold)).foregroundColor(p.prossimo ? Colori.accento : Colori.debole).lineLimit(1)
                    }.accessibilityElement(children: .ignore).accessibilityLabel(p.titolo + " " + p.anno + (p.prossimo ? " · " + tr("Prossimo", "Up next") : ""))
                    ZStack(alignment: .topTrailing) {
                        if let dove = p.pagina, !p.questo { NavigationLink(value: dove) { carta }.buttonStyle(.plain) } else { carta }
                        if !p.hai, !p.visto, !p.questo, p.voce != nil { TastoLista(p: p).padding(.top, 112) }   // nell'angolo in basso della copertina
                    }
                }
            }
        }
    }
}

struct ContenutoFilm: View {
    @EnvironmentObject var stato: Stato
    let s: SchedaFilm
    var body: some View {
        let t = s.base, cosa = Cosa.film(t.id), ripresa = punto(cosa)
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                Testata(t: t, extra: s.durata.map { tr("\($0 / 60) h \($0 % 60) min", "\($0 / 60) h \($0 % 60) min") } ?? "")
                VStack(alignment: .leading, spacing: 18) {
                    Button { stato.guarda = DaGuardare(cosa: cosa, nome: t.titolo, da: nil) } label: { Label(ripresa > 0 ? tr("Riprendi", "Resume") + " " + orologio(Double(ripresa)) : tr("Guarda", "Watch"), systemImage: "play.fill") }.buttonStyle(Pieno())
                    HStack(alignment: .top) {
                        if ripresa > 0 { Azione(nome: tr("Dall'inizio", "From the start"), icona: "arrow.counterclockwise") { stato.guarda = DaGuardare(cosa: cosa, nome: t.titolo, da: 0) } }
                        Azione(nome: t.visto ? tr("Visto", "Watched") : tr("Segna visto", "Mark watched"), icona: t.visto ? "checkmark.circle.fill" : "checkmark", attiva: t.visto) { stato.segna([cosa], !t.visto) }
                        BottoneScarico(cosa: cosa) { stato.scarica(cosa, t.titolo, "", t.poster) }
                        Azione(nome: tr("Guarda su…", "Watch on…"), icona: "laptopcomputer.and.iphone") { stato.guardaSu = cosa }
                    }
                    HStack(alignment: .top) {
                        Azione(nome: s.inCoda ? tr("In coda", "In the queue") : tr("Metti in coda", "Add to queue"), icona: "text.badge.plus", attiva: s.inCoda) { stato.fai("coda", ["cosa": s.inCoda ? "togli" : "aggiungi", "film": t.id]) }
                        Pollici(t: t, giudizio: s.giudizio, chi: ["film": t.id])
                    }
                    Text(t.trama).foregroundColor(Colori.tenue).lineSpacing(3)
                }.padding(.horizontal, 18)
                FileCollegate(gruppi: s.gruppi)
                Contorno(t: t)
            }.padding(.bottom, 30)
        }.ignoresSafeArea(edges: .top)
    }
    private func punto(_ c: Cosa) -> Int { if case .pronta(let h) = stato.home { return h.punti.first { $0.cosa == c }?.punto ?? 0 }; return 0 }
}

/// Dalla copertina di un film collegato: in «Da recuperare», o via da lì.
struct TastoLista: View {
    @EnvironmentObject var stato: Stato
    let p: ParteSaga
    @State private var segno: Bool?
    var body: some View {
        let dentro = segno ?? p.inLista
        Button {
            guard let v = p.voce else { return }
            segno = !dentro
            stato.fai(dentro ? "lista_togli" : "lista_aggiungi", ["voci": [v]], riuscita: dentro ? nil : tr("Aggiunto a Da recuperare", "Added to To catch up"))
        } label: {
            Image(systemName: dentro ? "checkmark" : "plus").font(.footnote.weight(.bold)).foregroundColor(dentro ? .black : .white)
                .frame(width: 30, height: 30).background(Circle().fill(dentro ? Colori.ok : Color.black.opacity(0.65))).overlay(Circle().stroke(Color.white.opacity(0.28)))
                .frame(width: 44, height: 44).contentShape(Rectangle())
        }.buttonStyle(.plain)
            .accessibilityLabel((dentro ? tr("Togli da Da recuperare: ", "Remove from To catch up: ") : tr("Aggiungi a Da recuperare: ", "Add to To catch up: ")) + p.titolo)
    }
}

struct PaginaSerie: View {
    let id: String
    var body: some View { Lettura(leggi: { try await $0.serie(id) }) { ContenutoSerie(s: $0) } }
}

struct ContenutoSerie: View {
    @EnvironmentObject var stato: Stato
    let s: SchedaSerie
    @State private var scelta: Int?
    @State private var scarico: ScaricoDi?
    @ObservedObject private var scarichi = Scarichi.qui
    private struct ScaricoDi: Identifiable { let id = UUID(); let stagione: Stagione; let episodio: Episodio? }
    var body: some View {
        let t = s.base
        let aperta = s.stagioni.first { $0.n == scelta } ?? s.stagioni.first { $0.n == s.daVedere?.st } ?? s.stagioni.first
        ScrollView {
            LazyVStack(alignment: .leading, spacing: 18) {
                Testata(t: t)
                VStack(alignment: .leading, spacing: 18) {
                    if let d = s.daVedere {
                        Button { guarda(d.stFile, d.epFile, sigla(d.st, d.ep)) } label: { Label((d.aMeta ? tr("Riprendi ", "Resume ") : tr("Guarda ", "Watch ")) + sigla(d.st, d.ep), systemImage: "play.fill") }.buttonStyle(Pieno())
                    }
                    if let a = aperta {
                        HStack(alignment: .top) {
                            Azione(nome: tr("Scarica", "Download"), icona: "arrow.down", attiva: scarichi.seguite[t.id] != nil) { scarico = ScaricoDi(stagione: a, episodio: nil) }
                            if let d = s.daVedere { Azione(nome: tr("Guarda su…", "Watch on…"), icona: "laptopcomputer.and.iphone") { stato.guardaSu = .episodio(serie: t.id, st: d.stFile, ep: d.epFile) } }
                        }
                    }
                    if s.storia || t.tmdb != nil {
                        HStack(alignment: .top) {
                            if s.storia { NavigationLink(value: Pagina.storia(t.id)) { VStack(spacing: 7) { Image(systemName: "book").font(.title3); Text(tr("La storia fin qui", "The story so far")).font(.caption.weight(.semibold)) }.frame(maxWidth: .infinity, minHeight: 56) }.buttonStyle(.plain) }
                            Pollici(t: t, giudizio: s.giudizio, chi: ["serie": t.id])
                        }
                    }
                    Text(t.trama).foregroundColor(Colori.tenue).lineSpacing(3).lineLimit(5)
                }.padding(.horizontal, 18)
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack { ForEach(s.stagioni) { x in Pastiglia(testo: tr("Stagione \(x.n)", "Season \(x.n)") + " · \(x.visti)/\(x.totale)", attiva: x.n == aperta?.n) { scelta = x.n } } }.padding(.horizontal, 18)
                }
                if let a = aperta {
                    let sulPc = a.episodi.filter(\.hai), tutti = !sulPc.isEmpty && sulPc.allSatisfy(\.visto)
                    if !sulPc.isEmpty { Button(tutti ? tr("Segna la stagione da vedere", "Mark season unwatched") : tr("Segna la stagione vista", "Mark season watched")) { stato.segna(sulPc.filter { $0.visto == tutti }.map(cosa), !tutti) }.frame(minHeight: 44).padding(.horizontal, 18) }
                    let mancano = a.episodi.filter { !$0.hai && !$0.arrivo }
                    if !mancano.isEmpty {
                        Button(mancano.count == 1 ? tr("Aggiungi quello che manca a Da recuperare", "Add the missing one to To catch up") : tr("Aggiungi i \(mancano.count) che mancano a Da recuperare", "Add the \(mancano.count) missing to To catch up")) {
                            for (st, eps) in Dictionary(grouping: mancano, by: \.st) { stato.fai("lista_aggiungi", ["serie": t.id, "st": st, "episodi": eps.map { ["n": $0.ep, "titolo": $0.titolo] as [String: Any] }], riuscita: tr("Aggiunto a Da recuperare", "Added to To catch up")) }
                        }.frame(minHeight: 44).padding(.horizontal, 18)
                    }
                    ForEach(a.episodi) { e in riga(e, a) }
                }
                Contorno(t: t, collegati: true)
            }.padding(.bottom, 30)
        }.ignoresSafeArea(edges: .top)
        .sheet(item: $scarico) { ScegliScarico(serie: s, stagione: $0.stagione, episodio: $0.episodio).environmentObject(stato) }
    }
    private func cosa(_ e: Episodio) -> Cosa { .episodio(serie: s.base.id, st: e.st, ep: e.ep) }
    private func guarda(_ st: Int, _ ep: Int, _ nome: String) { stato.guarda = DaGuardare(cosa: .episodio(serie: s.base.id, st: st, ep: ep), nome: s.base.titolo + " · " + nome, da: nil) }
    private func immagine(_ e: Episodio) -> some View {
        Foto(percorso: e.immagine).frame(width: 132, height: 74).clipShape(RoundedRectangle(cornerRadius: 10))
            .overlay { if e.hai { Image(systemName: "play.fill").shadow(radius: 5) } }
            .overlay { if e.pct > 0 && !e.visto { Arrivato(pct: e.pct) } }
            .overlay(alignment: .topTrailing) {
                if e.visto { Image(systemName: "checkmark.circle.fill").foregroundStyle(.black, Colori.ok).padding(5).accessibilityLabel(tr("Visto", "Watched")) }
            }
    }
    private func riga(_ e: Episodio, _ stagione: Stagione) -> some View {
        let st = stagione.n, qui = scarichi.di(cosa(e))
        var sotto: String = e.arrivo ? e.data : tr("Non sul PC", "Not on the PC")
        if e.hai { sotto = e.durata.map { "\($0) min" } ?? "" }
        if e.hai, e.pct > 0, !e.visto, let d = e.durata, d > 0 { let m = max(1, d * (100 - e.pct) / 100); sotto = tr("mancano \(m) min", "\(m) min left") }
        if let x = qui { sotto += (sotto.isEmpty ? "" : " · ") + (x.fase == .pronto ? tr("Sul telefono", "On this phone") : PaginaScaricati.stato(x)) }
        return HStack(spacing: 12) {
            Button { guarda(e.st, e.ep, sigla(st, e.n)) } label: {
                HStack(spacing: 12) {
                    immagine(e)
                    VStack(alignment: .leading, spacing: 4) {
                        Text("\(e.n). " + (e.titolo.isEmpty ? tr("Episodio", "Episode") : e.titolo)).font(.subheadline.weight(.semibold)).lineLimit(2)
                        Text(sotto).font(.footnote).foregroundColor(Colori.debole)
                    }.frame(maxWidth: .infinity, alignment: .leading)
                }.contentShape(Rectangle())
            }.buttonStyle(.plain).disabled(!e.hai).opacity(e.hai ? 1 : 0.55)
            if e.hai {
                FrecciaEpisodio(s: qui, ferma: { stato.daFermare = qui }) { scarico = ScaricoDi(stagione: stagione, episodio: e) }
                Menu {
                    Button { stato.segna([cosa(e)], !e.visto) } label: { Label(e.visto ? tr("Segna non visto", "Mark unwatched") : tr("Segna visto", "Mark watched"), systemImage: e.visto ? "arrow.uturn.backward" : "checkmark") }
                    Button { stato.guardaSu = cosa(e) } label: { Label(tr("Guarda su un altro dispositivo", "Watch on another device"), systemImage: "laptopcomputer.and.iphone") }
                    Section(tr("Quelli prima diventano visti, questo e i successivi no.", "The ones before become watched, this one and the next ones do not.")) {
                        Button { stato.arrivato(cosa(e), sigla(st, e.n)) } label: { Label(tr("Sono arrivato qui", "I am here"), systemImage: "bookmark") }
                    }
                } label: { Image(systemName: "ellipsis").foregroundColor(Colori.debole).frame(width: 36, height: 44).contentShape(Rectangle()) }.accessibilityLabel(tr("Altre scelte", "More choices"))
            }
        }.padding(.horizontal, 18)
    }
}

// ---------------------------------------------------------------- impostazioni
struct Impostazioni: View {
    @EnvironmentObject var stato: Stato
    @ObservedObject private var scarichi = Scarichi.qui
    @AppStorage("player_orizzontale") private var orizzontale = true
    @AppStorage("avvisi_app") private var avvisi = true
    @State private var delPc: J?
    /// «spegni» o «sospendi»: si chiede; [motivi] se il PC è occupato, [partito] quando il minuto è già cominciato.
    @State private var arresto: Arresto?
    @State private var file: FilePronto?
    private struct Arresto { let scelta: String; var motivi: [String] = []; var partito = false; var id: String? = nil; var messaggio: String? = nil }
    private struct FilePronto: Identifiable { let id = UUID(); let url: URL }
    var body: some View {
        Form {
            // Stesso ordine e stessi nomi della pagina del PC; ogni gruppo dice per chi vale.
            if delPc != nil {
                Section(tr("Riproduzione su questo iPhone", "Playback on this iPhone")) {
                    numero("salto_s", 10, tr("Avanti e indietro", "Forward and back"), [5, 10, 15, 30])
                    numero("prossimo_dopo", 10, tr("Episodio successivo, dopo la fine", "Next episode, after the end"), [0, 5, 10, 15, 30])
                    si("salta_sigle", tr("Salta la sigla da sola", "Skip intros automatically"), tr("Spento: compare il pulsante «Salta» e decidi tu.", "Off: the “Skip” button appears and you decide."))
                    si("sottotitoli_forzati", tr("Traduci le scene in lingua straniera", "Translate scenes in a foreign language"), tr("Mostra da solo quei sottotitoli, se il film li ha.", "Shows those subtitles by itself, if the movie has them."))
                    Toggle(tr("Tieni il video in orizzontale", "Keep the video horizontal"), isOn: $orizzontale)
                }.listRowBackground(Colori.pannello)
            }
            Section(tr("Questo iPhone", "This iPhone")) {
                Toggle(isOn: $avvisi) { spiegata(tr("Avvisi su questo iPhone", "Alerts on this iPhone"), delPc?.si("ntfy_attivo") == true ? tr("Ora arrivano con ntfy: spegnilo sul PC per riceverli da quest'app.", "They now arrive with ntfy: turn it off on the PC to get them from this app.") : tr("Episodi usciti, video arrivati e cose da controllare. Decide iOS ogni quanto guardare: possono arrivare in ritardo.", "Episodes released, videos arrived and things to check. iOS decides how often to look: they can be late.")) }.onChange(of: avvisi) { _ in Avvisi.permesso(); Avvisi.programma() }
                Toggle(tr("Scarica solo con il Wi-Fi", "Download on Wi-Fi only"), isOn: $scarichi.soloWifi)
                if delPc == nil { Toggle(tr("Tieni il video in orizzontale", "Keep the video horizontal"), isOn: $orizzontale) }
                Picker(tr("Lingua", "Language"), selection: $stato.lingua) { Text("Italiano").tag("it"); Text("English").tag("en") }
            }.listRowBackground(Colori.pannello)
            if delPc != nil {
                Section(tr("Per tutti i tuoi dispositivi", "For all your devices")) {
                    si("recupera_nuovi", tr("Ricordami gli episodi appena usciti", "Remind me of episodes just released"), tr("In «Da recuperare», solo per le serie che segui.", "In “To catch up”, only for shows you follow."))
                    si("consigli_altro", tr("Consigliami anche i titoli più popolari", "Recommend popular titles too"), tr("Spento: solo titoli simili a quelli che hai visto.", "Off: only titles similar to those you watched."))
                    si("riepilogo_settimana", tr("Riepilogo della domenica sera", "Sunday evening summary"), tr("Cosa hai visto, cosa è arrivato e cosa esce.", "What you watched, what arrived and what is coming."))
                }.listRowBackground(Colori.pannello)
            }
            Section(tr("Il tuo PC", "Your PC")) {
                if delPc != nil {
                    Button(tr("Metti il PC a riposo", "Put the PC to sleep")) { arresto = Arresto(scelta: "sospendi") }
                    Button(tr("Spegni il PC", "Shut down the PC")) { arresto = Arresto(scelta: "spegni") }
                }
                if stato.mac != nil { Button(stato.svegliando ? tr("Sveglio il PC…", "Waking the PC…") : tr("Sveglia il PC", "Wake the PC")) { stato.svegliaPc() }.disabled(stato.svegliando) }
                Button { stato.collega(nil) } label: { spiegata(tr("Cambia indirizzo", "Change address"), stato.pc?.origine ?? "") }
                Button(tr("Scollega questo iPhone", "Disconnect this iPhone"), role: .destructive) { stato.pc?.esci(); stato.home = .pin }
                if delPc != nil { Text(tr("Cartelle, pulizia, backup e aggiornamenti si gestiscono dal PC.", "Folders, cleanup, backup and updates are managed on the PC.")).font(.footnote).foregroundColor(Colori.debole) }
            }.listRowBackground(Colori.pannello)
            Section(tr("Aiuto e informazioni", "Help and information")) {
                Button { segnala() } label: { spiegata(tr("Segnala un problema", "Report a problem"), tr("Un file da mandare a chi ti aiuta. Non parte da solo e non contiene PIN o indirizzi.", "One file to send to whoever helps you. It is not sent by itself and has no PINs or addresses.")) }
                Link(destination: URL(string: "https://ko-fi.com/cinefresh")!) { spiegata(tr("Offrimi un caffè", "Buy me a coffee"), tr("CineFresh è gratis: se ti piace puoi dare una mano.", "CineFresh is free: if you like it, you can help.")) }
                Image("Tmdb").accessibilityLabel("TMDB")
                Text("This product uses the TMDB API but is not endorsed or certified by TMDB.").font(.footnote)
                Text(tr("Trame, locandine e voti vengono da TMDB, che non approva né certifica questa app. Uscite ed episodi delle serie: TVmaze, licenza CC BY-SA.", "TMDB provides plots, posters and ratings. TV schedules and episodes: TVmaze, CC BY-SA license.")).font(.footnote).foregroundColor(Colori.debole)
                Text("App \(Pc.versione) · PC \(delPc?.opz("versione") ?? "—")").font(.footnote).foregroundColor(Colori.debole)
            }.listRowBackground(Colori.pannello)
        }.scrollContentBackground(.hidden).navigationTitle(tr("Impostazioni", "Settings"))
        .confirmationDialog(arresto.map(titolo) ?? "", isPresented: Binding(get: { arresto != nil }, set: { if !$0 { arresto = nil } }), titleVisibility: .visible, presenting: arresto) { a in
            if a.partito { Button(tr("Annulla: lascialo acceso", "Cancel: leave it on")) { manda("annulla", id: a.id) }; Button(tr("Va bene", "OK"), role: .cancel) {} }
            else if !a.motivi.isEmpty { Button(tr("Fallo lo stesso", "Do it anyway"), role: .destructive) { manda(a.scelta, loStesso: true) }; Button(tr("Annulla", "Cancel"), role: .cancel) {} }
            else { Button(a.scelta == "spegni" ? tr("Spegni", "Shut down") : tr("Metti a riposo", "Put to sleep")) { manda(a.scelta) }; Button(tr("Annulla", "Cancel"), role: .cancel) {} }
        }
        .sheet(item: $file) { Condividi(file: $0.url) }
        .task { delPc = try? await stato.pc?.pagina("impostazioni") }
    }
    private func imposta(_ k: String, _ v: Any) {
        var d = delPc?.d ?? [:]; d[k] = v; delPc = J(d)
        guard let pc = stato.pc else { return }
        Task { if (try? await pc.fai("imposta", ["chiave": k, "valore": v])) == nil { stato.nonSalvato(); delPc = try? await pc.pagina("impostazioni") } }
    }
    private func titolo(_ a: Arresto) -> String {
        if let m = a.messaggio, !m.isEmpty { return m }
        let s = a.scelta == "spegni"
        if a.partito { return s ? tr("Il PC si spegne fra un minuto", "The PC shuts down in one minute") : tr("Il PC va a riposo fra un minuto", "The PC goes to sleep in one minute") }
        if !a.motivi.isEmpty { return tr("Adesso il PC è occupato", "The PC is busy now") + "\n" + a.motivi.joined(separator: "\n") }
        return s ? tr("Spegnere il PC?", "Shut down the PC?") : tr("Mettere il PC a riposo?", "Put the PC to sleep?")
    }
    private func manda(_ scelta: String, loStesso: Bool = false, id: String? = nil) {
        guard let pc = stato.pc else { return }
        var dati: [String: Any] = ["scelta": scelta, "lo_stesso": loStesso]
        if let id = id, !id.isEmpty { dati["id_arresto"] = id }
        Task {
            guard let r = try? await pc.fai("arresto", dati) else { return stato.di(tr("Il PC non risponde.", "The PC does not answer.")) }
            guard stato.pc === pc else { return }
            if scelta == "annulla" { stato.di(r.si("ok") ? tr("Annullato: il PC resta acceso", "Cancelled: the PC stays on") : r.testo("errore")) }
            else if r.si("ok") { arresto = Arresto(scelta: scelta, partito: true, id: r.ogg("arresto")?.opz("id")) }
            else if let corrente = r.ogg("arresto"), let id = corrente.opz("id") { arresto = Arresto(scelta: corrente.testo("azione"), partito: true, id: id, messaggio: r.testo("errore")) }
            else if !r.testi("motivi").isEmpty { arresto = Arresto(scelta: scelta, motivi: r.testi("motivi")) }
            else { stato.di(r.testo("errore")) }
        }
    }
    /// Il file del PC con dentro il registro di questo iPhone; se il PC non risponde, solo questo.
    private func segnala() {
        Task {
            let io: [String: Any] = ["app": "MyCinema per iPhone", "versione": Pc.versione, "sistema": "iOS " + UIDevice.current.systemVersion, "modello": UIDevice.current.model, "registro": Registro.tutto]
            let r = try? await stato.pc?.fai("segnala", ["cosa": "", "dispositivo": io])
            let testo = r?.opz("contenuto") ?? "CineFresh per iPhone \(Pc.versione), iOS \(UIDevice.current.systemVersion)\n\n" + Registro.tutto.joined(separator: "\n")
            let nome = (r?.opz("nome") ?? "CineFresh-segnalazione.txt").replacingOccurrences(of: "/", with: "_")
            let u = FileManager.default.temporaryDirectory.appendingPathComponent(nome)
            do { try testo.write(to: u, atomically: true, encoding: .utf8); file = FilePronto(url: u) } catch { stato.di(tr("Non riesco a scrivere il file.", "I cannot write the file.")) }
        }
    }
    private func si(_ k: String, _ nome: String, _ spiega: String) -> some View { Toggle(isOn: Binding(get: { delPc?.si(k) ?? false }, set: { imposta(k, $0) })) { spiegata(nome, spiega) } }
    private func spiegata(_ nome: String, _ spiega: String) -> some View {
        VStack(alignment: .leading, spacing: 3) { Text(nome); if !spiega.isEmpty { Text(spiega).font(.footnote).foregroundColor(Colori.debole) } }
    }
    private func numero(_ k: String, _ base: Int, _ nome: String, _ valori: [Int]) -> some View {
        Picker(nome, selection: Binding(get: { delPc?.intero(k) ?? base }, set: { imposta(k, $0) })) { ForEach(valori, id: \.self) { Text($0 == 0 ? tr("Solo se lo scelgo", "Only when I choose it") : "\($0) s").tag($0) } }
    }
}
