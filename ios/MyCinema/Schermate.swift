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
                Text("MyCinema").font(.system(size: 34, weight: .heavy)).padding(.top, 40).accessibilityAddTraits(.isHeader)
                if chiediPin {
                    Text(tr("Scrivi il PIN che vedi sul PC, in Impostazioni › Telefono.", "Type the PIN shown on the PC, in Settings › Phone.")).foregroundColor(Colori.tenue)
                    campo(SecureField("PIN", text: $pin).keyboardType(.numberPad).textContentType(.oneTimeCode))
                } else {
                    Text(tr("Sul PC apri MyCinema, Impostazioni › Telefono, e copia qui l'indirizzo.", "On the PC open MyCinema, Settings › Phone, and copy the address here.")).foregroundColor(Colori.tenue)
                    campo(TextField("192.168.1.10", text: $indirizzo).keyboardType(.URL).textInputAutocapitalization(.never).autocorrectionDisabled())
                }
                if let e = errore { Text(e).foregroundColor(Colori.accento2) }
                Button(chiediPin ? tr("Entra", "Sign in") : tr("Collega", "Connect"), action: vai).buttonStyle(Pieno()).disabled(attende || (chiediPin ? pin : indirizzo).isEmpty)
                if chiediPin { Button(tr("Cambia indirizzo", "Change address")) { stato.collega(nil) }.frame(minHeight: 44) }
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
        case .assente: messaggio(tr("Il PC non risponde. Controlla che sia acceso e che MyCinema sia aperto.", "The PC does not answer. Check that it is on and MyCinema is open."))
        case .niente, .pin: ProgressView().frame(maxWidth: .infinity, maxHeight: .infinity)
        }
    }
    private func messaggio(_ t: String) -> some View {
        VStack(spacing: 18) {
            Text(t).multilineTextAlignment(.center).foregroundColor(Colori.tenue)
            Button(tr("Riprova", "Retry")) { stato.home = .niente; stato.rileggi() }.buttonStyle(Pieno(principale: false)).frame(maxWidth: 220)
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
                    if let e = h.evidenza.first { Evidenza(t: e, ripresa: h.continua.first { $0.titolo == e.titolo }) }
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
                            }
                        }
                    }
                    ForEach([(tr("Appena arrivati", "Just arrived"), h.nuovi), (tr("Serie", "TV Shows"), h.serie), ("Anime", h.anime), (tr("Film", "Movies"), h.film)], id: \.0) { nome, titoli in
                        if !titoli.isEmpty { Fila(nome: nome) { ForEach(titoli.prefix(30), id: \.chiave) { Locandina(t: $0) } } }
                    }
                }.padding(.bottom, 30)
            }.refreshable { stato.rileggi() }
        }
        .navigationTitle("MyCinema").navigationBarTitleDisplayMode(.inline)
        .toolbar { NavigationLink(value: Pagina.impostazioni) { Image(systemName: "gearshape").accessibilityLabel(tr("Impostazioni", "Settings")) } }
    }
}

struct Evidenza: View {
    @EnvironmentObject var stato: Stato
    let t: Titolo
    let ripresa: Ripresa?
    var body: some View {
        ZStack(alignment: .bottomLeading) {
            Foto(percorso: t.sfondo ?? t.poster).frame(height: 330).frame(maxWidth: .infinity).clipped()
            LinearGradient(colors: [.clear, Colori.fondo], startPoint: .center, endPoint: .bottom)
            VStack(alignment: .leading, spacing: 9) {
                if !t.motivo.isEmpty { Text(t.motivo.uppercased()).font(.caption.weight(.bold)).foregroundColor(Colori.accento) }
                Text(t.titolo).font(.system(size: 30, weight: .heavy)).lineLimit(2)
                HStack(spacing: 10) {
                    if let r = ripresa, r.puoiGuardare { Button { stato.guarda = DaGuardare(cosa: r.cosa, nome: r.nome, da: nil) } label: { Label(tr("Riprendi", "Resume"), systemImage: "play.fill") }.buttonStyle(Pieno()) }
                    if let p = t.pagina { NavigationLink(value: p) { Text(tr("Apri", "Open")) }.buttonStyle(Pieno(principale: false)) }
                }.frame(maxWidth: 380)
            }.padding(18)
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

struct Cerca: View {
    @State private var testo = ""
    var body: some View {
        Attesa { h in
            ScrollView {
                let r = cercaTitoli(h.tutti, testo)
                if r.isEmpty { Text(testo.isEmpty ? tr("Cerca nella tua libreria.", "Search your library.") : tr("Niente con questo nome.", "Nothing with this name.")).foregroundColor(Colori.debole).padding(40) } else { Griglia(titoli: r).padding(.top, 10) }
            }
        }.searchable(text: $testo, placement: .navigationBarDrawer(displayMode: .always), prompt: tr("Titolo o anno", "Title or year")).navigationTitle(tr("Cerca", "Search"))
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
    @ViewBuilder let contenuto: (D) -> C
    @State private var dati: D?
    @State private var errore: String?
    var body: some View {
        Group {
            if let d = dati { contenuto(d) } else if let e = errore { Text(e).foregroundColor(Colori.tenue).padding(40) } else { ProgressView() }
        }.frame(maxWidth: .infinity, maxHeight: .infinity)
        .task(id: stato.revisione) {
            guard let pc = stato.pc else { return }
            do { dati = try await leggi(pc); errore = nil } catch is CancellationError {} catch Guasto.pin { stato.home = .pin } catch Guasto.risposta(let m) { errore = m } catch { errore = tr("Il PC non risponde.", "The PC does not answer.") }
        }
    }
}

struct PaginaFilm: View {
    let id: String
    var body: some View { Lettura(leggi: { try await $0.film(id) }) { ContenutoFilm(s: $0) } }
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
                    HStack {
                        if ripresa > 0 { Azione(nome: tr("Dall'inizio", "From the start"), icona: "arrow.counterclockwise") { stato.guarda = DaGuardare(cosa: cosa, nome: t.titolo, da: 0) } }
                        Azione(nome: t.visto ? tr("Visto", "Watched") : tr("Segna visto", "Mark watched"), icona: t.visto ? "checkmark.circle.fill" : "checkmark", attiva: t.visto) { stato.segna([cosa], !t.visto) }
                    }
                    Text(t.trama).foregroundColor(Colori.tenue).lineSpacing(3)
                }.padding(.horizontal, 18)
                ForEach(s.gruppi, id: \.nome) { g in
                    Fila(nome: g.nome) {
                        ForEach(g.parti) { p in
                            VStack(alignment: .leading, spacing: 5) {
                                Foto(percorso: p.poster, titolo: p.titolo).frame(width: 104, height: 156).clipShape(RoundedRectangle(cornerRadius: 12)).opacity(p.hai ? 1 : 0.45)
                                    .overlay(RoundedRectangle(cornerRadius: 12).stroke(p.questo ? Colori.accento : .clear, lineWidth: 2))
                                Text(p.anno + (p.visto ? " · ✓" : p.hai ? "" : tr(" · Non sul PC", " · Not on the PC"))).font(.caption).foregroundColor(Colori.debole)
                            }.accessibilityElement(children: .ignore).accessibilityLabel(p.titolo + " " + p.anno)
                        }
                    }
                }
            }.padding(.bottom, 30)
        }.ignoresSafeArea(edges: .top)
    }
    private func punto(_ c: Cosa) -> Int { if case .pronta(let h) = stato.home { return h.continua.first { $0.cosa == c }?.punto ?? 0 }; return 0 }
}

struct PaginaSerie: View {
    let id: String
    var body: some View { Lettura(leggi: { try await $0.serie(id) }) { ContenutoSerie(s: $0) } }
}

struct ContenutoSerie: View {
    @EnvironmentObject var stato: Stato
    let s: SchedaSerie
    @State private var scelta: Int?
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
                    Text(t.trama).foregroundColor(Colori.tenue).lineSpacing(3).lineLimit(5)
                }.padding(.horizontal, 18)
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack { ForEach(s.stagioni) { x in Pastiglia(testo: tr("Stagione \(x.n)", "Season \(x.n)") + " · \(x.visti)/\(x.totale)", attiva: x.n == aperta?.n) { scelta = x.n } } }.padding(.horizontal, 18)
                }
                if let a = aperta {
                    let sulPc = a.episodi.filter(\.hai), tutti = !sulPc.isEmpty && sulPc.allSatisfy(\.visto)
                    if !sulPc.isEmpty { Button(tutti ? tr("Segna la stagione da vedere", "Mark season unwatched") : tr("Segna la stagione vista", "Mark season watched")) { stato.segna(sulPc.filter { $0.visto == tutti }.map(cosa), !tutti) }.frame(minHeight: 44).padding(.horizontal, 18) }
                    ForEach(a.episodi) { e in riga(e, a.n) }
                }
            }.padding(.bottom, 30)
        }.ignoresSafeArea(edges: .top)
    }
    private func cosa(_ e: Episodio) -> Cosa { .episodio(serie: s.base.id, st: e.st, ep: e.ep) }
    private func guarda(_ st: Int, _ ep: Int, _ nome: String) { stato.guarda = DaGuardare(cosa: .episodio(serie: s.base.id, st: st, ep: ep), nome: s.base.titolo + " · " + nome, da: nil) }
    private func riga(_ e: Episodio, _ st: Int) -> some View {
        HStack(spacing: 12) {
            Button { guarda(e.st, e.ep, sigla(st, e.n)) } label: {
                HStack(spacing: 12) {
                    Foto(percorso: e.immagine).frame(width: 132, height: 74).clipShape(RoundedRectangle(cornerRadius: 10)).overlay { if e.hai { Image(systemName: "play.fill").shadow(radius: 5) } }.overlay(alignment: .bottom) { if e.pct > 0, !e.visto { Barretta(pct: e.pct).padding(6) } }
                    VStack(alignment: .leading, spacing: 4) {
                        Text("\(e.n). " + (e.titolo.isEmpty ? tr("Episodio", "Episode") : e.titolo)).font(.subheadline.weight(.semibold)).lineLimit(2)
                        Text(e.hai ? e.durata.map { "\($0) min" } ?? "" : e.arrivo ? e.data : tr("Non sul PC", "Not on the PC")).font(.footnote).foregroundColor(Colori.debole)
                    }.frame(maxWidth: .infinity, alignment: .leading)
                }.contentShape(Rectangle())
            }.buttonStyle(.plain).disabled(!e.hai).opacity(e.hai ? 1 : 0.55)
            if e.hai {
                Button { stato.segna([cosa(e)], !e.visto) } label: { Image(systemName: e.visto ? "checkmark.circle.fill" : "circle").font(.title2).foregroundColor(e.visto ? Colori.ok : Colori.debole).frame(width: 44, height: 44) }
                    .buttonStyle(.plain).accessibilityLabel(e.visto ? tr("Visto", "Watched") : tr("Segna visto", "Mark watched"))
            }
        }.padding(.horizontal, 18)
    }
}

// ---------------------------------------------------------------- impostazioni
struct Impostazioni: View {
    @EnvironmentObject var stato: Stato
    @AppStorage("player_orizzontale") private var orizzontale = true
    var body: some View {
        Form {
            Section(tr("Questo iPhone", "This iPhone")) {
                Toggle(tr("Tieni il video in orizzontale", "Keep the video horizontal"), isOn: $orizzontale)
                Picker(tr("Lingua", "Language"), selection: $stato.lingua) { Text("Italiano").tag("it"); Text("English").tag("en") }
            }
            Section(tr("Il tuo PC", "Your PC")) {
                Text(stato.pc?.origine ?? "").foregroundColor(Colori.debole)
                Button(tr("Cambia indirizzo", "Change address")) { stato.collega(nil) }
                Button(tr("Esci da questo PC", "Sign out of this PC"), role: .destructive) { stato.pc?.esci(); stato.home = .pin }
            }
            Section { Text("MyCinema " + Pc.versione).foregroundColor(Colori.debole) }
        }.scrollContentBackground(.hidden).navigationTitle(tr("Impostazioni", "Settings"))
    }
}
