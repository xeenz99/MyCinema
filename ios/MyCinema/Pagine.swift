import SwiftUI

// ---------------------------------------------------------------- pezzi comuni
/// Le righe di un elenco con un nome loro. In una pagina con più elenchi il solo numero non basta: la riga 0 di uno e la 0 dell'altro
/// per iOS sarebbero la stessa, e la seconda resterebbe vuota («Appena finiti», 31 dic).
struct Numerata<T>: Identifiable { let id: String; let v: T }
func numerate<T>(_ elenco: String, _ voci: [T]) -> [Numerata<T>] { voci.enumerated().map { Numerata(id: elenco + " \($0.offset)", v: $0.element) } }

/// Copertina piccola, due righe di testo e qualcosa a destra.
struct Riga<D: View>: View {
    let poster: String?
    let titolo, sotto: String
    var pagina: Pagina?
    var barra = 0
    @ViewBuilder var destra: () -> D
    var body: some View {
        HStack(spacing: 14) {
            if let p = pagina { NavigationLink(value: p) { corpo }.buttonStyle(.plain) } else { corpo }
            destra()
        }.padding(.horizontal, 18).padding(.vertical, 5)
    }
    private var corpo: some View {
        HStack(spacing: 14) {
            Foto(percorso: poster).frame(width: 54, height: 81).clipShape(RoundedRectangle(cornerRadius: 8)).overlay(alignment: .bottom) { if barra > 0 { Barretta(pct: barra).padding(5) } }
            VStack(alignment: .leading, spacing: 4) {
                Text(titolo).font(.callout.weight(.semibold)).lineLimit(2)
                if !sotto.isEmpty { Text(sotto).font(.footnote).foregroundColor(Colori.debole).lineLimit(3) }
            }.frame(maxWidth: .infinity, alignment: .leading)
        }.contentShape(Rectangle())
    }
}
extension Riga where D == EmptyView {
    init(poster: String?, titolo: String, sotto: String, pagina: Pagina? = nil, barra: Int = 0) { self.init(poster: poster, titolo: titolo, sotto: sotto, pagina: pagina, barra: barra) { EmptyView() } }
}

struct Croce: View {
    let nome: String
    let premi: () -> Void
    var body: some View { Button(action: premi) { Image(systemName: "xmark").font(.body.weight(.semibold)).foregroundColor(Colori.debole).frame(width: 44, height: 44).contentShape(Rectangle()) }.buttonStyle(.plain).accessibilityLabel(nome) }
}

struct Sezione: View {
    let t: String
    init(_ t: String) { self.t = t }
    var body: some View { Text(t).font(.title3.weight(.bold)).padding(.horizontal, 18).padding(.top, 14).frame(maxWidth: .infinity, alignment: .leading).accessibilityAddTraits(.isHeader) }
}
struct Vuoto: View {
    let t: String
    init(_ t: String) { self.t = t }
    var body: some View { Text(t).font(.subheadline).foregroundColor(Colori.debole).padding(.horizontal, 18).padding(.vertical, 10).frame(maxWidth: .infinity, alignment: .leading) }
}
struct Riquadro<C: View>: View {
    @ViewBuilder let contenuto: () -> C
    var body: some View { VStack(alignment: .leading, spacing: 9, content: contenuto).padding(16).frame(maxWidth: .infinity, alignment: .leading).background(RoundedRectangle(cornerRadius: 16).fill(Colori.pannello)).padding(.horizontal, 16) }
}
/// Una scelta con il suo titolo sopra: fuori da un Form iOS mostra solo il valore, e non si capisce di che cosa parla.
struct VoceConTitolo<V: Hashable, C: View>: View {
    let titolo: String
    @Binding var selezione: V
    @ViewBuilder let voci: () -> C
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text(titolo).accessibilityHidden(true)
            Picker(titolo, selection: $selezione, content: voci).labelsHidden().pickerStyle(.menu).padding(.leading, -12)
        }
    }
}
struct Pagina1<C: View>: View {
    let titolo: String
    @ViewBuilder let contenuto: () -> C
    var body: some View { ScrollView { LazyVStack(alignment: .leading, spacing: 8, content: contenuto).padding(.bottom, 30) }.navigationTitle(titolo) }
}

/// Le opzioni di una pagina, come sul PC: chiuse finché non servono, sempre dietro lo stesso pulsante in alto.
struct ConOpzioni<O: View>: ViewModifier {
    @ViewBuilder let opzioni: () -> O
    @State private var aperte = false
    func body(content: Content) -> some View {
        content.toolbar { Button { aperte = true } label: { Image(systemName: "slider.horizontal.3").accessibilityLabel(tr("Opzioni", "Options")) } }
            .sheet(isPresented: $aperte) { FoglioOpzioni(opzioni: opzioni) }
    }
}
struct FoglioOpzioni<O: View>: View {
    @ViewBuilder let opzioni: () -> O
    @Environment(\.dismiss) private var chiudi
    var body: some View {
        NavigationStack {
            Form { Section { opzioni() }.listRowBackground(Colori.vetro) }.scrollContentBackground(.hidden).background(Colori.pannello.ignoresSafeArea())
                .navigationTitle(tr("Opzioni", "Options")).navigationBarTitleDisplayMode(.inline)
                .toolbar { Button(tr("Fine", "Done")) { chiudi() } }
        }.foregroundColor(Colori.testo).presentationDetents([.medium])
    }
}
extension View {
    func opzioni<O: View>(@ViewBuilder _ o: @escaping () -> O) -> some View { modifier(ConOpzioni(opzioni: o)) }
    /// Un PC più vecchio non dice com'è la scelta: allora non si offre.
    @ViewBuilder func opzionePc(_ chiave: String, _ valore: Bool?, _ nome: String, _ spiega: String) -> some View {
        if let v = valore { opzioni { InterruttorePc(chiave: chiave, nome: nome, spiega: spiega, acceso: v) } } else { self }
    }
}
/// Una scelta che sta sul PC: si muove subito e torna com'era se il PC non la accetta.
struct InterruttorePc: View {
    @EnvironmentObject var stato: Stato
    let chiave, nome, spiega: String
    @State var acceso: Bool
    var body: some View {
        Toggle(isOn: Binding(get: { acceso }, set: { v in acceso = v; stato.fai("imposta", ["chiave": chiave, "valore": v]) { acceso = !v } })) {
            VStack(alignment: .leading, spacing: 3) { Text(nome); Text(spiega).font(.footnote).foregroundColor(Colori.debole) }
        }
    }
}

struct CartaVoce: View {
    let v: Voce
    var body: some View {
        let carta = VStack(alignment: .leading, spacing: 5) {
            Foto(percorso: v.poster, titolo: v.titolo).frame(width: 118, height: 177).clipShape(RoundedRectangle(cornerRadius: 12))
                .overlay(alignment: .topLeading) {
                    if v.visto { Image(systemName: "checkmark.circle.fill").foregroundStyle(.black, Colori.ok).padding(6) }
                    else if !v.sulPc { Text(tr("Non sul PC", "Not on the PC")).font(.caption2.weight(.semibold)).padding(.horizontal, 7).padding(.vertical, 3).background(Capsule().fill(.black.opacity(0.65))).padding(6) }
                }
            Text(v.titolo).font(.footnote.weight(.semibold)).lineLimit(1)
            Text(v.sotto.isEmpty ? v.anno : v.sotto).font(.caption).foregroundColor(Colori.debole).lineLimit(1)
        }.frame(width: 118, alignment: .leading).accessibilityElement(children: .combine)
        if let p = v.pagina { NavigationLink(value: p) { carta }.buttonStyle(.plain) } else { carta }
    }
}
struct FilaPersone: View {
    let persone: [Persona]
    var body: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            LazyHStack(alignment: .top, spacing: 14) {
                ForEach(persone) { p in
                    NavigationLink(value: Pagina.persona(p.id)) {
                        VStack(spacing: 4) {
                            Foto(percorso: p.foto, titolo: p.nome.split(separator: " ").prefix(2).compactMap { $0.first.map(String.init) }.joined()).frame(width: 80, height: 80).clipShape(Circle())
                            Text(p.nome).font(.footnote.weight(.semibold)).lineLimit(2).multilineTextAlignment(.center)
                            Text(p.sotto).font(.caption).foregroundColor(Colori.debole).lineLimit(1)
                        }.frame(width: 92)
                    }.buttonStyle(.plain).accessibilityElement(children: .combine)
                }
            }.padding(.horizontal, 18)
        }
    }
}

/// Trailer, dove si trova in streaming e attori: da internet, dopo la scheda.
struct Contorno: View {
    @EnvironmentObject var stato: Stato
    let t: Titolo
    /// Le schede dei film hanno già le righe dei titoli collegati; serie e titoli online le chiedono qui.
    var collegati = false
    @State private var gruppi: [GruppoCollegati] = []
    @State private var cast: [Persona] = []
    @State private var trailer: URL?
    @State private var dove: [String] = []
    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            if let u = trailer { Link(destination: u) { Label("Trailer", systemImage: "play.rectangle") }.buttonStyle(Pieno(principale: false)).padding(.horizontal, 18) }
            if !dove.isEmpty { Vuoto(tr("Anche su ", "Also on ") + dove.joined(separator: ", ")) }
            FileCollegate(gruppi: gruppi)
            if !cast.isEmpty { Sezione("Cast"); FilaPersone(persone: cast) }
        }
        .task(id: t.tmdb) {
            guard let id = t.tmdb, let pc = stato.pc else { return }
            let genere = t.film ? "movie" : "tv"
            if cast.isEmpty { await contorno(pc, genere, id) }
            // Per ultimi: la prima volta il PC deve chiedere molte cose. Un PC di prima non li conosce.
            if collegati, let x = try? await pc.collegati(genere, id) { gruppi = gruppiCollegati(x) }
        }
    }
    @MainActor private func contorno(_ pc: Pc, _ genere: String, _ id: Int) async {
        cast = ((try? await pc.pagina("cast", [URLQueryItem(name: "tipo", value: genere), URLQueryItem(name: "id", value: "\(id)")]))?.lista("cast") ?? []).map { Persona($0, "ruolo") }
        guard let x = try? await pc.extra(genere, id) else { return }
        if let u = x.opz("trailer"), u.hasPrefix("https://") { trailer = URL(string: u) }
        var visti: [String] = []
        for n in ["abbonamento", "gratis"].flatMap({ x.ogg("dove")?.testi($0) ?? [] }) where !visti.contains(n) { visti.append(n) }
        dove = Array(visti.prefix(6))
    }
}

// ---------------------------------------------------------------- cerca, titoli online, persone
struct Cerca: View {
    @EnvironmentObject var stato: Stato
    @State private var testo = ""
    @State private var trovati: Ricerca?
    @State private var cerca = false
    var body: some View {
        Attesa { h in
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 8) {
                    let miei = trovaTitoli(h.tutti, testo)
                    if !miei.isEmpty { Sezione(tr("Nella tua libreria", "In your library")); ForEach(miei.prefix(20), id: \.titolo.chiave) { x in let t = x.titolo; Riga(poster: t.poster, titolo: t.titolo, sotto: [t.anno, x.attore.isEmpty ? t.generi.prefix(2).joined(separator: " · ") : tr("con ", "with ") + x.attore].filter { !$0.isEmpty }.joined(separator: "  "), pagina: t.pagina) } }
                    if let r = trovati { RisultatiOnline(r: r) }
                    if cerca { Vuoto(tr("Cerco…", "Searching…")) }
                    else if testo.isEmpty { Vuoto(tr("Titoli, attori e saghe: prima nella tua libreria, poi online.", "Titles, actors and collections: your library first, then online.")) }
                    else if miei.isEmpty, trovati?.vuota == true { Vuoto(tr("Nessun risultato.", "No results.")) }
                }.padding(.bottom, 30)
            }
        }
        .searchable(text: $testo, placement: .navigationBarDrawer(displayMode: .always), prompt: tr("Titoli, attori, saghe", "Titles, actors, collections")).navigationTitle(tr("Cerca", "Search"))
        .task(id: testo) {
            let q = testo.trimmingCharacters(in: .whitespaces)
            guard q.count >= 2, let pc = stato.pc else { trovati = nil; cerca = false; return }
            try? await Task.sleep(nanoseconds: 350_000_000)   // si cerca quando si smette di scrivere
            if Task.isCancelled { return }
            cerca = true
            let r = try? await pc.pagina("cerca", [URLQueryItem(name: "q", value: q)])
            if Task.isCancelled { return }
            trovati = r.map(Ricerca.init); cerca = false
        }
    }
}
struct RisultatiOnline: View {
    let r: Ricerca
    var body: some View {
        if !r.persone.isEmpty { Sezione(tr("Persone", "People")); FilaPersone(persone: r.persone) }
        ForEach(numerate("saga", r.saghe)) { x in let s = x.v; Fila(nome: s.nome) { ForEach(s.parti) { CartaVoce(v: $0) } }.padding(.top, 14) }
        if !r.titoli.isEmpty {
            Sezione("Online")
            ForEach(r.titoli) { v in Riga(poster: v.poster, titolo: v.titolo, sotto: [v.anno, v.inLista ? tr("In lista", "In list") : v.sulPc ? tr("Sul PC", "On the PC") : ""].filter { !$0.isEmpty }.joined(separator: " · "), pagina: v.pagina) }
        }
        if !r.tmdb { Vuoto(tr("Per cercare online serve la chiave TMDB nelle impostazioni del PC.", "Online search needs the TMDB key in the PC settings.")) }
    }
}

struct PaginaOnline: View {
    let riferimento: String
    var body: some View { Lettura(leggi: { try SchedaOnline(try await $0.pagina("titolo", [URLQueryItem(name: "id", value: riferimento)])) }) { ContenutoOnline(s: $0) } }
}
struct ContenutoOnline: View {
    @EnvironmentObject var stato: Stato
    let s: SchedaOnline
    @State private var segno: Bool?
    var body: some View {
        let inLista = segno ?? s.inLista
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                Testata(t: s.base, extra: s.durata.map { "\($0 / 60) h \($0 % 60) min" } ?? "")
                VStack(alignment: .leading, spacing: 18) {
                    if let p = s.pagina { NavigationLink(value: p) { Label(tr("Apri nella libreria", "Open in the library"), systemImage: "play.fill") }.buttonStyle(Pieno()) } else {
                        Text(tr("Non è sul PC.", "It is not on the PC.")).foregroundColor(Colori.debole)
                        if let v = s.voce {
                            Button {
                                segno = !inLista
                                stato.fai(inLista ? "lista_togli" : "lista_aggiungi", ["voci": [v]], riuscita: inLista ? nil : tr("Aggiunto a Da recuperare", "Added to To catch up")) { segno = inLista }
                            } label: { Label(inLista ? tr("In lista · togli", "In list · remove") : tr("Aggiungi a Da recuperare", "Add to To catch up"), systemImage: inLista ? "checkmark" : "plus") }.buttonStyle(Pieno(principale: !inLista))
                        }
                    }
                    if !s.base.trama.isEmpty { Text(s.base.trama).foregroundColor(Colori.tenue).lineSpacing(3) }
                }.padding(.horizontal, 18)
                if !s.stagioni.isEmpty { Sezione(tr("Stagioni", "Seasons")); ForEach(Array(s.stagioni.enumerated()), id: \.offset) { _, x in Text(x).font(.subheadline).foregroundColor(Colori.tenue).padding(.horizontal, 18) } }
                Contorno(t: s.base, collegati: true)
            }.padding(.bottom, 30)
        }.ignoresSafeArea(edges: .top)
    }
}

struct PaginaPersona: View {
    let id: Int
    var body: some View { Lettura(leggi: { try SchedaPersona(try await $0.pagina("persona", [URLQueryItem(name: "id", value: "\(id)")])) }) { ContenutoPersona(p: $0) } }
}
struct ContenutoPersona: View {
    let p: SchedaPersona
    @State private var estesa = false
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 24) {
                HStack(alignment: .top, spacing: 16) {
                    Foto(percorso: p.foto, titolo: p.nome).frame(width: 110, height: 165).clipShape(RoundedRectangle(cornerRadius: 12))
                    VStack(alignment: .leading, spacing: 7) {
                        if !p.nascita.isEmpty { Text(p.nascita).font(.footnote).foregroundColor(Colori.debole) }
                        if !p.bio.isEmpty { Text(p.bio).font(.subheadline).foregroundColor(Colori.tenue).lineLimit(estesa ? nil : 7).onTapGesture { estesa.toggle() } }
                    }
                }.padding(.horizontal, 18)
                ForEach(Array(p.gruppi.enumerated()), id: \.offset) { _, g in Fila(nome: g.nome) { ForEach(g.voci) { CartaVoce(v: $0) } } }
            }.padding(.vertical, 12)
        }.navigationTitle(p.nome)
    }
}

// ---------------------------------------------------------------- calendario, lista, consigliati
struct PaginaCalendario: View {
    var body: some View { Lettura(leggi: { Calendario(try await $0.pagina("uscite", [URLQueryItem(name: "extra", value: "1")])) }, ancora: { $0.cerca ? 4 : nil }) { ContenutoCalendario(c: $0) } }
}
/// La copertina di una serie incompleta: quanti ne mancano, quanto ne hai e quali stagioni.
struct CartaMancante: View {
    let m: Mancante
    var body: some View {
        NavigationLink(value: Pagina.serie(m.id)) {
            VStack(alignment: .leading, spacing: 5) {
                Color.clear.aspectRatio(2 / 3, contentMode: .fit).overlay { Foto(percorso: m.poster, titolo: m.titolo) }
                    .overlay { LinearGradient(colors: [.clear, .black.opacity(0.75)], startPoint: .center, endPoint: .bottom) }
                    .overlay(alignment: .topTrailing) { Text("−\(m.n)").font(.footnote.weight(.heavy)).foregroundColor(.black).padding(.horizontal, 8).padding(.vertical, 4).background(Capsule().fill(Colori.accento)).padding(7) }
                    .overlay(alignment: .bottom) { if m.usciti > 0 { VStack(alignment: .leading, spacing: 5) { Text("\(m.hai)/\(m.usciti)").font(.caption.weight(.bold)); Barretta(pct: m.pct) }.padding(8) } }
                    .clipShape(RoundedRectangle(cornerRadius: 12))
                Text(m.titolo).font(.footnote.weight(.semibold)).lineLimit(1)
                Text(m.stagioni.isEmpty ? (m.n == 1 ? tr("1 episodio", "1 episode") : tr("\(m.n) episodi", "\(m.n) episodes")) : tr("Stagioni ", "Seasons ") + m.stagioni).font(.caption).foregroundColor(Colori.debole).lineLimit(1)
            }.contentShape(Rectangle())
        }.buttonStyle(.plain).accessibilityElement(children: .ignore)
            .accessibilityLabel(m.titolo + ", " + tr("mancano \(m.n) episodi, ne hai \(m.hai) su \(m.usciti)", "\(m.n) episodes missing, you have \(m.hai) of \(m.usciti)")).accessibilityAddTraits(.isButton)
    }
}
struct ContenutoCalendario: View {
    @EnvironmentObject var stato: Stato
    let c: Calendario
    @State var passate = false
    static func nome(_ extra: String) -> String {
        switch extra { case "per_te": return tr("Per te", "For you"); case "cinema": return tr("Al cinema", "In cinemas"); default: return tr("Popolare", "Popular") }
    }
    static func sotto(_ u: Uscita) -> String {
        let codice = u.film ? tr("Film", "Movie") : u.st > 0 && u.ep > 0 ? sigla(u.st, u.ep) : tr("Nuova", "New")
        return codice + (u.titolo.isEmpty ? "" : " · " + u.titolo)
    }
    var body: some View {
        let voci = passate ? c.recenti : c.arrivo
        Pagina1(titolo: tr("Calendario", "Calendar")) {
            ScrollView(.horizontal, showsIndicators: false) {
                HStack { Pastiglia(testo: tr("In arrivo", "Upcoming"), attiva: !passate) { passate = false }; Pastiglia(testo: tr("Usciti e non li hai", "Aired and missing"), attiva: passate) { passate = true }
                    if !passate, let si = c.consigli { Pastiglia(testo: tr("Consigliate", "Recommended"), attiva: si) { stato.fai("imposta", ["chiave": "uscite_extra", "valore": !si]) }.accessibilityHint(tr("Mostra anche le uscite che non hai", "Also show releases you do not have")) } }.padding(.horizontal, 18)
            }.padding(.top, 8)
            if !passate, c.cerca { Vuoto(tr("Cerco le uscite che potrebbero piacerti…", "Looking for releases you might like…")) }
            ForEach(Calendario.giorni(voci), id: \.iso) { g in
                Text(g.iso.isEmpty ? tr("Data da annunciare", "Date to be announced") : [g.voci[0].giorno, g.voci[0].quando].filter { !$0.isEmpty }.joined(separator: "  ·  ")).font(.subheadline.weight(.bold)).foregroundColor(Colori.accento).padding(.horizontal, 18).padding(.top, 14).accessibilityAddTraits(.isHeader)
                ForEach(g.voci) { u in
                    Riga(poster: u.poster, titolo: u.serie, sotto: ContenutoCalendario.sotto(u), pagina: u.pagina) {
                        if let e = u.extra { Text(ContenutoCalendario.nome(e)).font(.caption.weight(.bold)).foregroundColor(e == "per_te" ? .black : Colori.testo).padding(.horizontal, 9).padding(.vertical, 5).background(Capsule().fill(e == "per_te" ? Colori.accento : Colori.vetro)) }
                    }
                }
            }
            if voci.isEmpty { Vuoto(passate ? tr("Negli ultimi 30 giorni non ti manca niente.", "Nothing missing from the last 30 days.") : tr("Nessuna uscita in programma per le tue serie.", "No scheduled releases for your shows.")) }
            if passate, !c.prima.isEmpty {
                Sezione(tr("Mancanti da prima", "Missing from before"))
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 104), spacing: 12)], alignment: .leading, spacing: 18) { ForEach(c.prima) { CartaMancante(m: $0) } }.padding(.horizontal, 18)
            }
        }
    }
}

struct PaginaDaRecuperare: View {
    @EnvironmentObject var stato: Stato
    var body: some View {
        Lettura(leggi: { try await $0.pagina("da_recuperare") }) { o in
            let voci = o.lista("voci").map(DaRecuperare.init)
            Pagina1(titolo: tr("Da recuperare", "To catch up")) {
                if voci.isEmpty { Vuoto(tr("La lista è vuota. Aggiungi titoli dalla ricerca o dalle schede.", "The list is empty. Add titles from search or from their page.")) }
                ForEach(voci) { v in
                    Riga(poster: v.poster, titolo: v.nome, sotto: [v.sotto, v.episodi].filter { !$0.isEmpty }.joined(separator: "\n"), pagina: v.pagina) {
                        Croce(nome: tr("Togli \(v.nome) dalla lista", "Remove \(v.nome) from the list")) { stato.fai("lista_togli", ["ids": v.ids]) }
                    }
                }
            }.opzionePc("recupera_nuovi", o.d["nuovi"] == nil ? nil : o.si("nuovi"), tr("Ricordami gli episodi appena usciti", "Remind me of episodes just released"), tr("Solo per le serie che segui.", "Only for shows you follow."))
        }
    }
}

struct PaginaConsigliati: View { var body: some View { Lettura(leggi: { try await $0.pagina("consigliati") }, ancora: { $0.si("calcolo") || $0.si("ricalcolo") ? 3 : nil }) { ContenutoConsigliati(o: $0) } } }
struct ContenutoConsigliati: View {
    @EnvironmentObject var stato: Stato
    let o: J
    @State private var tolti: Set<String> = []
    var body: some View {
        Pagina1(titolo: tr("Consigliati per te", "Recommended for you")) {
            if let g = o.ogg("consigli") {
                ForEach([("serie", tr("Serie", "TV Shows")), ("anime", "Anime"), ("film", tr("Film", "Movies"))], id: \.0) { k, nome in
                    let voci = g.lista(k).map(Voce.init).filter { !tolti.contains($0.chiave) }.prefix(30)
                    if !voci.isEmpty {
                        Sezione(nome)
                        ForEach(voci, id: \.chiave) { v in
                            Riga(poster: v.poster, titolo: v.titolo, sotto: [v.anno, ContenutoConsigliati.perche(v), v.trama].filter { !$0.isEmpty }.joined(separator: " · "), pagina: v.pagina) {
                                Croce(nome: tr("\(v.titolo) non mi interessa", "Not interested in \(v.titolo)")) { tolti.insert(v.chiave); stato.fai("consigli_scarta", ["chiave": v.chiave]) }
                            }
                        }
                    }
                }
            } else { Vuoto(o.d["tmdb"] == nil || o.si("tmdb") ? tr("CineFresh sta calcolando: fra poco compare qui.", "CineFresh is working on it: it will appear here shortly.") : tr("Per i consigli serve la chiave TMDB nelle impostazioni del PC.", "Suggestions need the TMDB key in the PC settings.")) }
        }.opzionePc("consigli_altro", o.d["altro"] == nil ? nil : o.si("altro"), tr("Consigliami anche i titoli più popolari", "Recommend popular titles too"), tr("Spento: solo titoli simili a quelli che hai visto.", "Off: only titles similar to those you watched."))
    }
    static func perche(_ v: Voce) -> String {
        if v.motivo == "tendenza" { return tr("Molto seguito questa settimana", "Popular this week") }
        if !v.motivo.isEmpty { return tr("Tra i più votati", "Among the top rated") }
        return v.perche.isEmpty ? "" : tr("Perché hai visto ", "Because you watched ") + v.perche.prefix(2).joined(separator: ", ")
    }
}

// ---------------------------------------------------------------- strumenti di MyCinema
struct PaginaStatistiche: View { var body: some View { Lettura(leggi: { try await $0.pagina("statistiche") }, ancora: { $0.si("pronta") ? nil : 3 }) { ContenutoStatistiche(o: $0) } } }
struct ContenutoStatistiche: View {
    @EnvironmentObject var stato: Stato
    let o: J
    var body: some View {
        Pagina1(titolo: tr("Statistiche", "Statistics")) {
            if !o.si("pronta") { Vuoto(tr("CineFresh sta calcolando: fra poco compare qui.", "CineFresh is working on it: it will appear here shortly.")) } else {
                let numeri = [("ore", tr("in tutto", "in total")), ("ore_oggi", tr("oggi", "today")), ("ore_7", tr("ultimi 7 giorni", "last 7 days")), ("ore_30", tr("ultimi 30 giorni", "last 30 days")), ("episodi_visti", tr("episodi visti", "episodes watched")), ("film_visti", tr("film visti", "movies watched")), ("spazio_tot", tr("sul disco", "on disk"))].filter { !o.testo($0.0).isEmpty }
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 140), spacing: 10)], spacing: 10) {
                    ForEach(numeri, id: \.0) { k, nome in
                        VStack(alignment: .leading, spacing: 2) { Text(o.testo(k)).font(.title3.weight(.heavy)); Text(nome).font(.footnote).foregroundColor(Colori.debole) }
                            .padding(14).frame(maxWidth: .infinity, alignment: .leading).background(RoundedRectangle(cornerRadius: 14).fill(Colori.pannello)).accessibilityElement(children: .combine)
                    }
                }.padding(.horizontal, 16).padding(.top, 8)
                ForEach([("per_serie", tr("Per serie", "By show")), ("per_mese", tr("Per mese", "By month")), ("spazio", tr("Spazio per titolo", "Space by title"))], id: \.0) { k, nome in
                    let voci = Array(o.lista(k).prefix(10)), massimo = max(1, voci.map { $0.num("valore") }.max() ?? 1)
                    if !voci.isEmpty {
                        Sezione(nome)
                        Riquadro { ForEach(numerate("voci", voci)) { r in let v = r.v; HStack { Text(v.testo("nome")).font(.subheadline).lineLimit(1); Spacer(); Text(v.testo("testo")).font(.footnote).foregroundColor(Colori.debole) }; Barretta(pct: Int(v.num("valore") / massimo * 100)) } }
                    }
                }
            }
        }.toolbar { Button { stato.fai("statistiche") } label: { Image(systemName: "arrow.clockwise").accessibilityLabel(tr("Aggiorna", "Refresh")) } }
    }
}

struct PaginaRaccolta: View { var body: some View { Lettura(leggi: { try await $0.pagina("raccolta") }, ancora: { _ in 4 }) { ContenutoRaccolta(o: $0) } } }
struct ContenutoRaccolta: View {
    @EnvironmentObject var stato: Stato
    let o: J
    struct DaDire: Identifiable { let id: String; let voce: J; let altri: [J] }
    @State private var daDire: DaDire?
    /// Gli altri file in sospeso con lo stesso nome di serie: si sistemano insieme a questo.
    static func uguali(_ dubbi: [J], _ v: J) -> [J] {
        func nome(_ x: J) -> String? { guard let i = x.ogg("indizio"), i.testo("tipo") == "serie", i.d["episodio"] is NSNumber else { return nil }; return i.testo("cerca").lowercased() }
        guard let mio = nome(v) else { return [] }
        return dubbi.filter { $0.testo("sorgente") != v.testo("sorgente") && ($0.d["sostituisce"] == nil || $0.d["sostituisce"] is NSNull) && nome($0) == mio }
    }
    private func tempo(_ s: Double) -> String { s < 60 ? "\(max(1, Int(s))) s" : s < 3600 ? "\(Int(s / 60 + 0.5)) min" : "\(Int(s / 3600 + 0.5)) h" }
    private func perche(_ v: J) -> String {
        switch v.testo("stato") {
        case "scarica":
            if v.num("velocita") > 1000 { return tr("si sta scaricando, ", "downloading, ") + peso(Int64(v.num("velocita"))) + tr(" al secondo", " per second") }
            return v.num("fermo_s") > 600 ? tr("download fermo da ", "download stopped for ") + tempo(v.num("fermo_s")) : tr("si sta scaricando", "downloading")
        case "attesa": return tr("finito, aspetto \(tempo(v.num("manca_s"))) per essere sicuro che sia completo", "finished, waiting \(tempo(v.num("manca_s"))) to be sure it is complete")
        case "usato": return tr("un altro programma lo sta usando", "another program is using it")
        default: return o.si("auto") || o.si("in_corso") ? tr("pronto, sta per arrivare", "ready, about to be moved") : tr("pronto: tocca «Controlla ora»", "ready: tap “Check now”")
        }
    }
    private func episodi(_ v: J) -> String {
        let e = (v.d["episodi"] as? [Any] ?? []).compactMap { ($0 as? NSNumber)?.intValue }
        guard let a = e.first, let z = e.last else { return "" }
        let quali = e.count == 1 ? tr("Episodio ", "Episode ") + "\(a)" : tr("episodi ", "episodes ") + (z - a == e.count - 1 ? "\(a)-\(z)" : e.map(String.init).joined(separator: ", "))
        return tr("Stagione ", "Season ") + v.testo("stagione") + " · " + quali
    }
    /// Gli episodi pronti della stessa stagione si confermano insieme.
    static func gruppi(_ dubbi: [J]) -> [[J]] {
        var chiavi: [String] = [], out: [String: [J]] = [:]
        for d in dubbi {
            let k = d.si("episodio") && d.si("confermabile") ? d.testo("serie") + "|" + d.testo("stagione") : d.testo("sorgente")
            if out[k] == nil { chiavi.append(k) }
            out[k, default: []].append(d)
        }
        return chiavi.compactMap { out[$0] }
    }
    private func nome(_ p: String) -> String { p.components(separatedBy: CharacterSet(charactersIn: "\\/")).last ?? p }
    private func dati(_ v: J) -> [String: Any] { ["sorgente": v.testo("sorgente"), "revisione": v.d["revisione"] ?? NSNull()] }
    var body: some View {
        let dubbi = ContenutoRaccolta.gruppi(o.lista("dubbi")), arrivati = o.lista("arrivati"), viaggio = o.lista("in_viaggio"), arrivo = o.lista("in_arrivo"), lasciati = o.lista("lasciati")
        Pagina1(titolo: tr("Raccolta", "Collection")) {
            Riquadro {
                Text(o.si("in_corso") ? tr("CineFresh sta controllando i file.", "CineFresh is checking the files.") : o.si("auto") ? tr("I file nuovi vengono sistemati da soli.", "New files are filed automatically.") : tr("I file nuovi si sistemano solo quando lo chiedi.", "New files are filed only when you ask.")).font(.subheadline)
                if !o.si("in_corso") { Button(tr("Controlla ora", "Check now")) { stato.fai("raccogli") }.buttonStyle(Pieno(principale: false)) }
            }.padding(.top, 8)
            Sezione(tr("Da controllare", "To check"))
            if dubbi.isEmpty { Vuoto(tr("Niente da controllare.", "Nothing to check.")) }
            ForEach(numerate("dubbi", dubbi)) { r in let g = r.v;
                Riquadro {
                    Text(g.count > 1 ? g[0].testo("serie") + tr(" · Stagione ", " · Season ") + g[0].testo("stagione") + tr(" · \(g.count) episodi", " · \(g.count) episodes") : g[0].testo("rel")).font(.subheadline.weight(.semibold))
                    Text(g.count > 1 ? g.map { nome($0.testo("nuovo")) }.joined(separator: "\n") : [g[0].testo("nuovo"), g[0].testo("motivo")].filter { !$0.isEmpty }.joined(separator: "\n")).font(.footnote).foregroundColor(Colori.debole).lineLimit(12)
                    HStack {
                        // Sostituire un file è una scelta da fare davanti al confronto, sul PC.
                        if g.allSatisfy({ $0.si("confermabile") && ($0.d["sostituisce"] == nil || $0.d["sostituisce"] is NSNull) }) {
                            Button(g.count > 1 ? tr("Vanno bene tutti", "All correct") : tr("Va bene", "Correct")) { if g.count > 1 { stato.fai("raccolta_conferma_gruppo", ["voci": g.map(dati)]) } else { stato.fai("raccolta_conferma", dati(g[0])) } }.buttonStyle(Pieno())
                        }
                        if g[0].ogg("indizio") != nil { Button(tr("Che cos'è?", "What is it?")) { daDire = DaDire(id: g[0].testo("sorgente"), voce: g[0], altri: Self.uguali(o.lista("dubbi"), g[0])) }.buttonStyle(Pieno(principale: g.contains { !$0.si("confermabile") })) }
                        if g.count == 1 { Button(tr("Ignora", "Ignore")) { stato.fai("raccolta_ignora", dati(g[0])) }.buttonStyle(Pieno(principale: false)) }
                    }
                }
            }
            if !viaggio.isEmpty || !arrivo.isEmpty { Sezione(tr("In arrivo", "On the way")) }
            ForEach(numerate("viaggio", viaggio)) { r in let v = r.v;
                Riquadro {
                    Text(v.testo("testo")).font(.subheadline.weight(.semibold))
                    if !v.testo("dettaglio").isEmpty { Text(v.testo("dettaglio")).font(.footnote).foregroundColor(Colori.debole) }
                    if v.d["frazione"] is NSNumber { Barretta(pct: Int(v.num("frazione") * 100)) }
                }
            }
            ForEach(numerate("arrivo", arrivo)) { r in let v = r.v;
                Riquadro {
                    Text(v.testo("nome")).font(.subheadline.weight(.semibold))
                    Text((v.num("dimensione") > 1_000_000 ? peso(Int64(v.num("dimensione"))) + " · " : "") + perche(v)).font(.footnote).foregroundColor(Colori.debole)
                }
            }
            if !arrivati.isEmpty { Sezione(tr("Ultimi arrivi", "Recent additions")) }
            ForEach(numerate("arrivati", arrivati)) { r in let v = r.v;
                let id = v.testo("id")
                Riga(poster: v.testo("poster").isEmpty ? nil : v.testo("poster"), titolo: v.testo("nome"), sotto: [episodi(v), v.testo("quando")].filter { !$0.isEmpty }.joined(separator: "\n"), pagina: id.isEmpty ? nil : v.testo("tipo") == "film" ? .film(id) : .serie(id))
            }
            if !lasciati.isEmpty { Sezione(tr("Lasciati stare", "Left alone")) }
            ForEach(numerate("lasciati", lasciati)) { r in let v = r.v;
                Riquadro {
                    Text(v.testo("nome")).font(.subheadline)
                    Button(tr("Guardalo di nuovo", "Check it again")) { stato.fai("raccolta_riguarda", ["sorgente": v.testo("sorgente")]) }.buttonStyle(Pieno(principale: false))
                }
            }
        }
        .sheet(item: $daDire) { CheCose(v: $0.voce, altri: $0.altri).environmentObject(stato) }
    }
}

/// «Che cos'è?»: si cerca il titolo e si dice quale; per una serie anche stagione ed episodio.
struct CheCose: View {
    @EnvironmentObject var stato: Stato
    @Environment(\.dismiss) private var chiudi
    let v: J
    let altri: [J]
    @State private var testo: String
    @State private var anno: String
    @State private var stagione: String
    @State private var episodio: String
    @State private var risultati: [J] = []
    @State private var detto = ""
    @State private var cerco = false
    @State private var mando = false
    @State private var scelta: J?
    @State private var insieme = true
    @State private var insisti: [String: Any]?
    init(v: J, altri: [J], scelta: J? = nil) {
        self.v = v; self.altri = altri
        let n = v.ogg("indizio") ?? J([:])
        _testo = State(initialValue: n.testo("cerca")); _anno = State(initialValue: n.testo("anno"))
        _stagione = State(initialValue: n.d["stagione"] is NSNumber ? "\(Int(n.num("stagione")))" : "1"); _episodio = State(initialValue: n.d["episodio"] is NSNumber ? "\(Int(n.num("episodio")))" : "")
        _scelta = State(initialValue: scelta)
    }
    /// Quello che si manda al PC: gli altri file tengono il loro numero, la stagione corretta vale per chi aveva la stessa.
    static func voci(_ v: J, _ altri: [J], _ st: Int, _ ep: Int) -> [[String: Any]] {
        func voce(_ x: J, _ s: Int, _ e: Int) -> [String: Any] { ["sorgente": x.testo("sorgente"), "revisione": x.d["revisione"] ?? NSNull(), "stagione": s, "episodio": e] }
        let mia = v.ogg("indizio")?.num("stagione")
        return [voce(v, st, ep)] + altri.compactMap { x in x.ogg("indizio").map { voce(x, $0.num("stagione") == mia ? st : Int($0.num("stagione")), Int($0.num("episodio"))) } }
    }
    private func cerca() {
        guard let pc = stato.pc, !testo.trimmingCharacters(in: .whitespaces).isEmpty else { return }
        cerco = true; detto = ""; risultati = []
        Task {
            let r = try? await pc.pagina("raccolta_titoli", [URLQueryItem(name: "cerca", value: testo.trimmingCharacters(in: .whitespaces)), URLQueryItem(name: "anno", value: anno)])
            cerco = false
            risultati = r?.lista("risultati") ?? []
            detto = r == nil ? tr("Il PC non risponde.", "The PC does not answer.") : r!.testo("errore").isEmpty && risultati.isEmpty ? tr("Nessun risultato.", "No results.") : r!.testo("errore")
        }
    }
    private func porta(_ corpo: [String: Any]) {
        guard let pc = stato.pc, !mando else { return }
        mando = true; detto = ""; insisti = nil
        Task {
            let r = try? await pc.fai("raccolta_titolo", corpo)
            mando = false
            guard let r else { detto = tr("Il PC non risponde.", "The PC does not answer."); return }
            if r.si("ok") { if !r.testo("testo").isEmpty { stato.di(r.testo("testo")) }; stato.revisione += 1; chiudi(); return }
            if !r.testo("manca").isEmpty { detto = r.testo("manca"); insisti = corpo.merging(["comunque": true]) { _, n in n } } else { detto = r.testo("errore") }
        }
    }
    private func casella(_ nome: String, _ t: Binding<String>, cifre: Bool = false) -> some View {
        VStack(alignment: .leading, spacing: 5) {
            Text(nome).font(.footnote).foregroundColor(Colori.debole)
            TextField(nome, text: t).keyboardType(cifre ? .numberPad : .default).submitLabel(.search).onSubmit(cerca).autocorrectionDisabled().padding(13)
                .background(RoundedRectangle(cornerRadius: 12).fill(Colori.pannello)).overlay(RoundedRectangle(cornerRadius: 12).stroke(Colori.bordo))
        }
    }
    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    Text(v.testo("rel")).font(.footnote).foregroundColor(Colori.debole).padding(.horizontal, 18)
                    if let t = scelta {
                        Riga(poster: t.testo("poster").isEmpty ? nil : t.testo("poster"), titolo: t.testo("titolo"), sotto: t.testo("anno"))
                        HStack(spacing: 12) { casella(tr("Stagione", "Season"), $stagione, cifre: true); casella(tr("Episodio", "Episode"), $episodio, cifre: true) }.padding(.horizontal, 18)
                        if !altri.isEmpty {
                            Toggle(isOn: $insieme) { VStack(alignment: .leading, spacing: 3) { Text(tr("Sistema anche gli altri file di questa serie (\(altri.count))", "Also sort the other files of this series (\(altri.count))")); Text(tr("Ognuno tiene il numero di episodio che ha nel nome.", "Each one keeps the episode number in its name.")).font(.footnote).foregroundColor(Colori.debole) } }.tint(Colori.accento).padding(.horizontal, 18)
                        }
                        HStack {
                            Button(tr("Indietro", "Back")) { scelta = nil; detto = ""; insisti = nil; if risultati.isEmpty { cerca() } }.buttonStyle(Pieno(principale: false))
                            Button(tr("Portalo in libreria", "Move it to the library")) {
                                guard let st = Int(stagione), let ep = Int(episodio) else { detto = tr("Scrivi il numero della stagione e dell'episodio.", "Enter the season and episode numbers."); return }
                                porta(["tipo": "serie", "id": Int(t.num("id")), "voci": Self.voci(v, insieme ? altri : [], st, ep)])
                            }.buttonStyle(Pieno()).disabled(mando)
                        }.padding(.horizontal, 18)
                    } else {
                        casella(tr("Titolo del film o della serie", "Movie or series title"), $testo).padding(.horizontal, 18)
                        HStack(alignment: .bottom, spacing: 12) { casella(tr("Anno", "Year"), $anno, cifre: true).frame(width: 110); Button(tr("Cerca", "Search"), action: cerca).buttonStyle(Pieno()) }.padding(.horizontal, 18)
                        if cerco { ProgressView().frame(maxWidth: .infinity) }
                        ForEach(numerate("risultati", risultati)) { r in let x = r.v;
                            Button {
                                if x.testo("tipo") == "film" { porta(["tipo": "film", "id": Int(x.num("id")), "voci": [["sorgente": v.testo("sorgente"), "revisione": v.d["revisione"] ?? NSNull()]]]) } else { scelta = x; detto = "" }
                            } label: { Riga(poster: x.testo("poster").isEmpty ? nil : x.testo("poster"), titolo: x.testo("titolo"), sotto: [x.testo("anno"), x.testo("tipo") == "film" ? tr("Film", "Movie") : tr("Serie", "Series")].filter { !$0.isEmpty }.joined(separator: " · ")) }.buttonStyle(.plain).disabled(mando)
                        }
                    }
                    if mando { Text(tr("Lo porto in libreria…", "Moving it to the library…")).font(.subheadline).foregroundColor(Colori.tenue).padding(.horizontal, 18) }
                    if !detto.isEmpty { Text(detto).font(.subheadline).foregroundColor(Colori.stella).padding(.horizontal, 18) }
                    if let x = insisti { Button(tr("Portalo lo stesso", "Move it anyway")) { porta(x) }.buttonStyle(Pieno(principale: false)).padding(.horizontal, 18) }
                }.padding(.vertical, 12)
            }.background(Colori.fondo).navigationTitle(tr("Che cos'è?", "What is it?")).navigationBarTitleDisplayMode(.inline)
                .toolbar { ToolbarItem(placement: .cancellationAction) { Button(tr("Chiudi", "Close")) { chiudi() } } }
        }.onAppear { if scelta == nil { cerca() } }
    }
}

struct PaginaAttivita: View { var body: some View { Lettura(leggi: { try await $0.pagina("attivita") }, ancora: { _ in 2 }) { ContenutoAttivita(o: $0) } } }
struct ContenutoAttivita: View {
    let o: J
    var body: some View {
        let ora = o.lista("in_corso"), finiti = o.lista("finiti"), attese = o.testi("attese")
        Pagina1(titolo: tr("Cosa sta facendo", "What it is doing")) {
            Sezione(tr("Adesso", "Now"))
            if ora.isEmpty { Vuoto(tr("Nessun lavoro in corso.", "No work in progress.")) }
            ForEach(numerate("ora", ora)) { r in let v = r.v;
                Riquadro {
                    Text(v.testo("testo")).font(.subheadline.weight(.semibold))
                    if !v.testo("dettaglio").isEmpty { Text(v.testo("dettaglio")).font(.footnote).foregroundColor(Colori.debole) }
                    if v.d["frazione"] is NSNumber { Barretta(pct: min(100, Int(v.num("frazione") * 100))) }
                }
            }
            if !attese.isEmpty { Sezione(tr("In attesa di partire", "Waiting to start")); ForEach(numerate("attesa", attese)) { Vuoto($0.v) } }
            if !finiti.isEmpty { Sezione(tr("Appena finiti", "Just finished")); ForEach(numerate("finiti", finiti)) { r in let v = r.v; Vuoto(v.testo("ora") + "  " + v.testo("testo") + (v.si("ok") ? "" : "  ⚠")) } }
        }
    }
}

struct PaginaNotifiche: View {
    @EnvironmentObject var stato: Stato
    var body: some View {
        Lettura(leggi: { pc in
            let o = try await pc.pagina("notifiche")
            if let fino = o.lista("voci").compactMap({ $0.intero("id") }).max() { Avvisi.visti(fino); _ = try? await pc.fai("notifiche_lette", ["fino": fino]); await MainActor.run { stato.notificheNuove = 0 } }
            return o
        }) { ContenutoNotifiche(o: $0) }
    }
}
struct ContenutoNotifiche: View {
    @EnvironmentObject var stato: Stato
    let o: J
    var body: some View {
        let voci = o.lista("voci")
        Pagina1(titolo: tr("Notifiche", "Notifications")) {
            if voci.isEmpty { Vuoto(tr("Nessuna notifica.", "No notifications.")) }
            ForEach(numerate("voci", voci)) { r in let v = r.v;
                Riquadro {
                    HStack(alignment: .top) {
                        VStack(alignment: .leading, spacing: 5) {
                            Text(v.testo("titolo")).font(.subheadline.weight(.semibold)).foregroundColor(v.si("letta") ? Colori.tenue : Colori.testo)
                            Text(v.testo("testo")).font(.subheadline).foregroundColor(Colori.tenue)
                            Text(Date(timeIntervalSince1970: v.num("quando")).formatted(.relative(presentation: .named).locale(Lingua.locale))).font(.caption).foregroundColor(Colori.debole)
                        }.frame(maxWidth: .infinity, alignment: .leading)
                        Croce(nome: tr("Cancella «\(v.testo("titolo"))»", "Delete “\(v.testo("titolo"))”")) { Avvisi.togli(v.intero("id")); stato.fai("notifiche_cancella", ["id": v.intero("id") ?? 0]) }
                    }
                }
            }
        }.toolbar { if !voci.isEmpty { Button(tr("Cancella tutte", "Delete all")) { Avvisi.togli(nil); stato.fai("notifiche_cancella", ["fino": voci.compactMap { $0.intero("id") }.max() ?? 0]) } } }
    }
}

// ---------------------------------------------------------------- altro, scaricati, guarda su
struct Altro: View {
    @EnvironmentObject var stato: Stato
    var body: some View {
        List {
            Section { voce(.telecomando, tr("Telecomando", "Remote control"), "av.remote"); voce(.cerca, tr("Cerca", "Search"), "magnifyingglass"); voce(.scaricati, tr("Scaricati", "Downloads"), "arrow.down.circle"); voce(.calendario, tr("Calendario", "Calendar"), "calendar"); voce(.recuperare, tr("Da recuperare", "To catch up"), "list.bullet"); voce(.consigliati, tr("Consigliati per te", "Recommended for you"), "star") }
            Section { voce(.statistiche, tr("Statistiche", "Statistics"), "chart.bar"); voce(.raccolta, tr("Raccolta", "Collection"), "tray.and.arrow.down"); voce(.attivita, tr("Cosa sta facendo", "What it is doing"), "waveform.path.ecg"); voce(.notifiche, tr("Notifiche", "Notifications"), "bell") }
            Section { voce(.impostazioni, tr("Impostazioni", "Settings"), "gearshape") }
        }.scrollContentBackground(.hidden).navigationTitle(tr("Altro", "More"))
    }
    private func voce(_ p: Pagina, _ nome: String, _ icona: String) -> some View { NavigationLink(value: p) { Label(nome, systemImage: icona).frame(minHeight: 36) }.listRowBackground(Colori.pannello) }
}

func peso(_ b: Int64) -> String { b >= 1_000_000_000 ? String(format: "%.1f GB", Double(b) / 1e9) : "\(b / 1_000_000) MB" }

struct PaginaScaricati: View {
    @EnvironmentObject var stato: Stato
    @ObservedObject var s = Scarichi.qui
    var body: some View {
        Pagina1(titolo: tr("Scaricati", "Downloads")) {
            if stato.muto { TastiSveglia().frame(maxWidth: .infinity).padding(.top, 12) }
            Vuoto(tr("Occupati \(peso(s.occupati)) · liberi \(peso(s.libero))", "Used \(peso(s.occupati)) · free \(peso(s.libero))"))
            if s.elenco.isEmpty { Vuoto(tr("Qui trovi i video tenuti sul telefono: si guardano anche senza PC e senza rete. Usa «Scarica» nella scheda di un film o di un episodio.", "Videos kept on this phone: watch them without the PC and without a network. Use “Download” on a movie or episode.")) }
            let fila = s.elenco.filter { $0.fase != .pronto }, gruppi = RegoleScarichi.gruppi(s.elenco)
            if !fila.isEmpty { DaFinire(fila: fila) { tocca($0) } }
            if !fila.isEmpty && !gruppi.isEmpty { Sezione(tr("Sul telefono", "On this phone")) }
            ForEach(gruppi, id: \.[0].cosa) { g in
                if g.count == 1 { RigaScaricato(x: g[0]) { tocca(g[0]) } } else { GruppoSerie(episodi: g, aperto: g.count <= 4 || gruppi.count == 1) { tocca($0) } }
            }
            if !s.seguite.isEmpty {
                Sezione(tr("Sempre pronti", "Always ready"))
                ForEach(s.seguite.sorted { $0.key < $1.key }, id: \.key) { id, n in
                    HStack { VStack(alignment: .leading) { Text(titolo(id)); Text(tr("Prossimi \(n) episodi", "Next \(n) episodes")).font(.footnote).foregroundColor(Colori.debole) }; Spacer(); Croce(nome: tr("Smetti con ", "Stop ") + titolo(id)) { s.segui(id, 0) } }.padding(.horizontal, 18)
                }
            }
        }.opzioni {
            Toggle(tr("Scarica solo con il Wi-Fi", "Download on Wi-Fi only"), isOn: $s.soloWifi)
            VoceConTitolo(titolo: tr("Elimina dal telefono i video già visti", "Delete watched videos from the phone"), selezione: $s.elimina) { ForEach(EliminaVisti.allCases, id: \.self) { Text($0.testo).tag($0) } }
            VoceConTitolo(titolo: tr("Spazio massimo per i video", "Maximum space for videos"), selezione: $s.limiteGb) { ForEach([0, 10, 20, 50, 100, 200], id: \.self) { Text($0 == 0 ? tr("Nessun limite", "No limit") : "\($0) GB").tag($0) } }
        }
    }
    static func stato(_ x: Scaricato, _ velocita: Double = 0) -> String {
        [fase(x), RegoleScarichi.tempo(x, velocita)].filter { !$0.isEmpty }.joined(separator: " · ") + (x.comera == true && !x.visto && x.fase != .fallito ? "\n" + tr("Originale: di questo non c'è una copia più leggera", "Original: there is no lighter copy of this one") : "")
    }
    private static func fase(_ x: Scaricato) -> String {
        switch x.fase {
        case .pronto: return x.visto ? tr("Visto", "Watched") : x.posizione >= 10 ? tr("Riprendi ", "Resume ") + orologio(x.posizione) : peso(x.totale)
        case .corso: return tr("Scarico: \(x.pct)% di \(peso(x.totale))", "Downloading: \(x.pct)% of \(peso(x.totale))")
        case .preparo: return tr("Il PC lo prepara: \(x.pct)%", "The PC is preparing it: \(x.pct)%")
        case .coda: return tr("In coda", "In the queue")
        case .pausa: return x.byte > 0 && x.totale > 0 ? tr("In pausa al \(x.pct)% di \(peso(x.totale))", "Paused at \(x.pct)% of \(peso(x.totale))") : tr("In pausa", "Paused")
        case .fallito: return x.errore.isEmpty ? tr("Interrotto: tocca per riprendere", "Stopped: tap to resume") : x.errore + tr(" · Tocca per riprovare", " · Tap to retry")
        }
    }
    private func titolo(_ id: String) -> String { if case .pronta(let h) = stato.home { return h.tutti.first { $0.id == id }?.titolo ?? id }; return id }
    private func tocca(_ x: Scaricato) {
        if x.fase == .pronto { stato.guarda = DaGuardare(cosa: x.cosa, nome: x.titolo + (x.sotto.isEmpty ? "" : " · " + (x.sotto.components(separatedBy: " · ").first ?? "")), da: nil) }
        else if x.fase == .fallito, let pc = stato.pc { Task { if let no = await s.riprova(x, pc) { stato.di(no) } } }
    }
}

/// Ciò che manca ancora: pausa, precedenza, di nuovo.
struct DaFinire: View {
    @EnvironmentObject var stato: Stato
    @ObservedObject var s = Scarichi.qui
    let fila: [Scaricato]
    let tocca: (Scaricato) -> Void
    var body: some View {
        let aperti = fila.filter(\.aperto), vivi = aperti.filter { $0.fase != .pausa }
        VStack(alignment: .leading, spacing: 0) {
            Sezione(tr("Da finire", "Not finished"))
            if aperti.count > 1 {
                HStack(spacing: 8) {
                    if vivi.isEmpty { Button(tr("Riprendi tutti", "Resume all")) { fai { await s.riprendiTutti($0) } } } else { Button(tr("Pausa a tutti", "Pause all")) { Task { await s.pausaTutti() } } }
                    Button(tr("Annulla tutti (\(aperti.count))", "Cancel all (\(aperti.count))")) { s.annullaTutti(stato.pc) }
                }.buttonStyle(Pieno(principale: false)).padding(.horizontal, 18).padding(.vertical, 6)
            }
            ForEach(fila) { x in
                RigaScaricato(x: x, velocita: s.velocita) { tocca(x) }
                HStack(spacing: 4) {
                    if x.fase == .fallito { tasto(tr("Riprova", "Try again"), x) { tocca(x) } }
                    else if x.fase == .pausa { tasto(tr("Riprendi", "Resume"), x) { fai { await s.riprendi(x.cosa, $0) } } }
                    else { tasto(tr("Pausa", "Pause"), x) { Task { await s.pausa(x.cosa) } } }
                    if x.aperto, aperti.count > 1, x.cosa != vivi.first?.cosa { tasto(tr("Scarica prima questo", "Download this first"), x) { fai { await s.primaQuesto(x.cosa, $0) } } }
                }.padding(.leading, 78).padding(.top, -14)
            }
        }
    }
    private func fai(_ cosa: @escaping (Pc) async -> String?) {
        guard let pc = stato.pc else { return stato.di(tr("Il PC non risponde.", "The PC does not answer.")) }
        Task { if let no = await cosa(pc) { stato.di(no) } }
    }
    private func tasto(_ nome: String, _ x: Scaricato, _ premi: @escaping () -> Void) -> some View {
        Button(nome, action: premi).font(.subheadline.weight(.semibold)).foregroundColor(Colori.accento).padding(.horizontal, 8).frame(minHeight: 44).accessibilityLabel(nome + ", " + x.titolo + " " + x.sotto)
    }
}

struct RigaScaricato: View {
    @EnvironmentObject var stato: Stato
    let x: Scaricato
    var velocita = 0.0, inGruppo = false
    let tocca: () -> Void
    var body: some View {
        let barra = x.fase == .pronto ? (x.visto || x.durata <= 0 ? 0 : Int(x.posizione * 100 / x.durata)) : x.pct
        HStack(spacing: 0) {
            Button(action: tocca) { Riga(poster: x.poster, titolo: inGruppo ? x.sotto : x.titolo, sotto: [inGruppo ? "" : x.sotto, PaginaScaricati.stato(x, velocita)].filter { !$0.isEmpty }.joined(separator: "\n"), barra: barra) }.buttonStyle(.plain)
            if x.aperto {
                Button(tr("Annulla", "Cancel")) { Scarichi.qui.cancella(x.cosa, stato.pc) }.font(.subheadline.weight(.bold)).foregroundColor(Colori.accento).frame(minWidth: 44, minHeight: 44).padding(.trailing, 14)
                    .accessibilityLabel(tr("Annulla lo scaricamento di ", "Cancel the download of ") + x.titolo + " " + x.sotto)
            } else { Croce(nome: tr("Togli dal telefono ", "Remove from the phone ") + x.titolo + " " + x.sotto) { Scarichi.qui.cancella(x.cosa, stato.pc) }.padding(.trailing, 12) }
        }
    }
}

struct GruppoSerie: View {
    @EnvironmentObject var stato: Stato
    let episodi: [Scaricato]
    @State var aperto: Bool
    let tocca: (Scaricato) -> Void
    @State private var chiedo = false
    var body: some View {
        let tutto = peso(episodi.reduce(0) { $0 + $1.totale }), visti = episodi.filter(\.visto).count, n = episodi.count
        VStack(alignment: .leading, spacing: 0) {
            Button { aperto.toggle(); chiedo = false } label: {
                HStack(spacing: 0) {
                    Riga(poster: episodi[0].poster, titolo: episodi[0].titolo, sotto: tr("\(n) episodi · \(tutto)", "\(n) episodes · \(tutto)") + (visti > 0 ? tr(" · \(visti) visti", " · \(visti) watched") : ""))
                    Image(systemName: aperto ? "chevron.up" : "chevron.down").foregroundColor(Colori.debole).padding(.trailing, 26)
                }.contentShape(Rectangle())
            }.buttonStyle(.plain).accessibilityHint(aperto ? tr("Nascondi gli episodi", "Hide the episodes") : tr("Mostra gli episodi", "Show the episodes"))
            if aperto {
                ForEach(episodi) { x in RigaScaricato(x: x, inGruppo: true) { tocca(x) }.padding(.leading, 14) }
                HStack(spacing: 8) {
                    if chiedo {
                        Button(tr("Sì, togli \(n) episodi", "Yes, remove \(n) episodes")) { for x in episodi { Scarichi.qui.cancella(x.cosa, stato.pc) } }
                        Button(tr("No, tienili", "No, keep them")) { chiedo = false }
                    } else { Button(tr("Togli tutta la serie (\(tutto))", "Remove the whole series (\(tutto))")) { chiedo = true } }
                }.buttonStyle(Pieno(principale: false)).padding(.horizontal, 18).padding(.vertical, 6)
            }
        }
    }
}

struct GuardaSu: View {
    @EnvironmentObject var stato: Stato
    @Environment(\.dismiss) private var chiudi
    let cosa: Cosa
    @State private var trovati: [J]?
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 6) {
                Text(tr("Guarda su un altro dispositivo", "Watch on another device")).font(.title3.weight(.bold)).padding(.horizontal, 20).padding(.top, 24).accessibilityAddTraits(.isHeader)
                if let t = trovati {
                    if t.isEmpty { Vuoto(tr("Nessun dispositivo pronto. Apri CineFresh sull'altro dispositivo e riprova.", "No device ready. Open CineFresh on the other device and try again.")) }
                    ForEach(Array(t.enumerated()), id: \.offset) { _, d in
                        Button { manda(d) } label: {
                            HStack(spacing: 14) { Image(systemName: GuardaSu.icona(d.testo("nome") + " " + d.testo("app"))).frame(width: 28).foregroundColor(Colori.accento); VStack(alignment: .leading) { Text(d.testo("nome")); Text([d.testo("app"), d.testo("sta_guardando")].filter { !$0.isEmpty }.joined(separator: " · ")).font(.footnote).foregroundColor(Colori.debole) } }
                                .frame(maxWidth: .infinity, minHeight: 56, alignment: .leading).padding(.horizontal, 20).contentShape(Rectangle())
                        }.buttonStyle(.plain)
                    }
                } else { ProgressView().frame(maxWidth: .infinity).padding(30) }
            }
        }
        .foregroundColor(Colori.testo).background(Colori.pannello.ignoresSafeArea()).presentationDetents([.medium])
        .task { trovati = (try? await stato.pc?.dispositivi(escluso: Ascolto.dispositivo)) ?? [] }
    }
    static func icona(_ nome: String) -> String {
        let n = nome.lowercased()
        return n.range(of: #"\btv\b|tizen"#, options: .regularExpression) != nil ? "tv" : ["iphone", "android", "telefono", "phone"].contains { n.contains($0) } ? "iphone" : "desktopcomputer"
    }
    private func manda(_ d: J) {
        guard let pc = stato.pc else { return }
        chiudi()
        Task {
            do { stato.di(try await pc.guardaSu(d.testo("sessione"), cosa) ?? tr("Avviato su ", "Started on ") + d.testo("nome")) } catch { stato.di(tr("Il PC non risponde.", "The PC does not answer.")) }
        }
    }
}

/// Che cosa scaricare di una serie.
struct ScegliScarico: View {
    @EnvironmentObject var stato: Stato
    @Environment(\.dismiss) private var chiudi
    @ObservedObject var s = Scarichi.qui
    let serie: SchedaSerie
    let stagione: Stagione
    var episodio: Episodio?
    @State private var pesi: Pesi?
    private func cosa(_ e: Episodio) -> Cosa { .episodio(serie: serie.base.id, st: e.st, ep: e.ep) }
    private func inFila(_ quali: [Episodio]) {
        chiudi()
        guard let pc = stato.pc else { return }
        stato.mandaAgliAltri(quali.map { (cosa($0), serie.base.titolo, Scarichi.sotto($0), serie.base.poster) })
        let giro = s.annullati
        Task { for e in quali where giro == s.annullati { if let no = await s.scarica(pc, cosa(e), serie.base.titolo, Scarichi.sotto(e), serie.base.poster) { stato.di(no); return } } }
    }
    private func prendi(_ e: Episodio) { stato.scarica(cosa(e), serie.base.titolo, Scarichi.sotto(e), serie.base.poster) }
    var body: some View {
        let mancano = stagione.episodi.filter { $0.hai && !$0.arrivo && s.di(cosa($0)) == nil }
        let daQui = RegoleScarichi.daQui(serie, stagione).filter { s.di(cosa($0)) == nil }
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                Text(serie.base.titolo).font(.title3.weight(.bold)).accessibilityAddTraits(.isHeader)
                if let e = episodio { Button(tr("Solo questo, ", "Only this one, ") + sigla(stagione.n, e.n)) { chiudi(); prendi(e) }.buttonStyle(Pieno()) }
                if let primo = daQui.first, daQui.count < mancano.count {
                    Button(tr("Da \(sigla(stagione.n, primo.n)) a fine stagione (\(daQui.count) episodi)", "From \(sigla(stagione.n, primo.n)) to the end of the season (\(daQui.count) episodes)")) { inFila(daQui) }.buttonStyle(Pieno(principale: false))
                }
                if !mancano.isEmpty {
                    Button(tr("Tutta la stagione (\(mancano.count) episodi)", "The whole season (\(mancano.count) episodes)")) { inFila(mancano) }.buttonStyle(Pieno(principale: false))
                }
                if !mancano.isEmpty {
                    Text(tr("Qualità per più episodi", "Quality for several episodes")).font(.subheadline.weight(.semibold)).padding(.top, 6)
                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack {
                            Pastiglia(testo: tr("Adatto a questo iPhone", "Fit for this iPhone"), attiva: !s.originale) { s.originale = false }
                            Pastiglia(testo: tr("Originale", "Original"), attiva: s.originale) { s.originale = true }
                        }
                    }
                    if let p = pesi { Text(ScegliScarico.quanto(p, originale: s.originale, mancano.count)).font(.footnote).foregroundColor(Colori.debole) }
                }
                AncheSu()
                if serie.daVedere != nil {
                    Text(tr("Tieni pronti i prossimi episodi", "Keep the next episodes ready")).font(.subheadline.weight(.semibold)).padding(.top, 6)
                    Text(tr("Si scaricano da soli man mano che vai avanti, e quelli visti lasciano il posto.", "They download by themselves as you go on, and watched ones make room.")).font(.footnote).foregroundColor(Colori.debole)
                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack { ForEach([0, 1, 3, 5, 10], id: \.self) { n in Pastiglia(testo: n == 0 ? "No" : "\(n)", attiva: n == s.seguite[serie.base.id] ?? 0) { s.segui(serie.base.id, n); chiudi(); if let pc = stato.pc { Task { await s.prepara(pc) } } } } }
                    }
                }
            }.padding(24)
        }.foregroundColor(Colori.testo).background(Colori.pannello.ignoresSafeArea()).presentationDetents([.medium, .large]).task { await stato.cercaAltri() }
            .task {   // il primo che manca dice quanto pesano gli altri, più o meno
                guard let primo = mancano.first, let o = try? await stato.pc?.statoScarico(cosa(primo), largo: Scarichi.schermo) else { return }
                pesi = Pesi(adatta: Int64(o.ogg("adatto")?.num("byte") ?? 0), originale: Int64(o.num("byte")))
            }
    }
    struct Pesi { let adatta, originale: Int64 }
    static func quanto(_ p: Pesi, originale: Bool, _ quanti: Int) -> String {
        let manca = !originale && p.adatta <= 0, uno = originale || manca ? p.originale : p.adatta
        return (manca ? tr("Per questi episodi non c'è una copia più leggera. ", "There is no lighter copy of these episodes. ") : "")
            + tr("Circa \(peso(uno)) a episodio, \(peso(uno * Int64(quanti))) per tutta la stagione.", "About \(peso(uno)) per episode, \(peso(uno * Int64(quanti))) for the whole season.")
    }
}
