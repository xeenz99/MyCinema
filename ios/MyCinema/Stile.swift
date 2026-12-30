import SwiftUI

/// Italiano e inglese. Si sceglie nelle Impostazioni; all'inizio vale la lingua del telefono.
enum Lingua {
    static var codice: String {
        get { UserDefaults.standard.string(forKey: "lingua") ?? (Locale.preferredLanguages.first?.hasPrefix("it") == true ? "it" : "en") }
        set { UserDefaults.standard.set(newValue, forKey: "lingua") }
    }
    static var locale: Locale { Locale(identifier: codice) }
}
func tr(_ it: String, _ en: String) -> String { Lingua.codice == "it" ? it : en }

/// Gli stessi colori di ui_web/app.css.
enum Colori {
    static func c(_ x: UInt32) -> Color { Color(.sRGB, red: Double(x >> 16 & 255) / 255, green: Double(x >> 8 & 255) / 255, blue: Double(x & 255) / 255) }
    static let fondo = c(0x07070B), pannello = c(0x15151E), testo = c(0xF4F1EE), tenue = c(0xCDC8D6), debole = c(0xA7A2B5)
    static let accento = c(0x2FE0A6), accento2 = c(0xC9F24B), ok = c(0xB5EA4E), errore = c(0xFF8AA0), stella = c(0xFFB547)
    static let vetro = Color.white.opacity(0.1), bordo = Color.white.opacity(0.14)
}

/// Le immagini arrivano solo dal PC, con il biglietto. Restano in memoria finché l'app è aperta.
@MainActor final class Immagini {
    static let qui = Immagini()
    private let pronte = NSCache<NSString, UIImage>()
    private func dati(_ p: String, _ pc: Pc) async -> Data? {
        guard let u = pc.media(p), let (d, r) = try? await Pc.immagini.data(from: u), (r as? HTTPURLResponse)?.statusCode == 200 else { return nil }
        return d
    }
    /// La locandina di un video scaricato resta anche senza PC.
    func tieni(_ p: String, _ pc: Pc) async { if let d = await dati(p, pc) { try? d.write(to: Immagini.sulTelefono(p)) } }
    static func nome(_ p: String) -> String { "loc_" + String(p.utf8.reduce(14_695_981_039_346_656_037 as UInt64) { ($0 ^ UInt64($1)) &* 1_099_511_628_211 }, radix: 16) }
    private static func sulTelefono(_ p: String) -> URL { Scarichi.qui.cartella.appendingPathComponent(nome(p)) }
    /// Al posto di tutte le immagini, nelle prove: senza PC resterebbero solo sfondi colorati, che non hanno misure proprie.
    var prova: UIImage?
    func gia(_ p: String) -> UIImage? { prova ?? pronte.object(forKey: p as NSString) }
    func leggi(_ p: String, _ pc: Pc) async -> UIImage? {
        if let i = gia(p) { return i }
        guard let d = await dati(p, pc) ?? (try? Data(contentsOf: Immagini.sulTelefono(p))), let i = UIImage(data: d) else { return nil }
        let pronta = await i.byPreparingForDisplay() ?? i
        pronte.setObject(pronta, forKey: p as NSString)
        return pronta
    }
}

struct Foto: View {
    @EnvironmentObject var stato: Stato
    let percorso: String?
    var titolo = ""
    /// Tutta l'immagine, senza tagli: ciò che avanza resta del colore della pagina.
    var intera = false
    @State private var immagine: UIImage?
    var body: some View {
        // Le misure le decide lo sfondo, che prende solo lo spazio dato: un'immagine che riempie sarebbe più larga dello schermo e allargherebbe la pagina.
        LinearGradient(colors: intera ? [Colori.fondo, Colori.fondo] : Foto.tinte(percorso ?? titolo), startPoint: .topLeading, endPoint: .bottomTrailing)
        .overlay {
            if let i = immagine ?? percorso.flatMap({ Immagini.qui.gia($0) }) { Image(uiImage: i).resizable().aspectRatio(contentMode: intera ? .fit : .fill) } else if !titolo.isEmpty { Text(titolo).font(.footnote.weight(.semibold)).foregroundColor(Colori.tenue).multilineTextAlignment(.center).padding(8) }
        }
        .clipped()
        .task(id: percorso) {
            guard let p = percorso, let pc = stato.pc else { immagine = nil; return }
            immagine = await Immagini.qui.leggi(p, pc)
        }
        .accessibilityHidden(true)
    }
    static func tinte(_ s: String) -> [Color] {
        let n = s.unicodeScalars.reduce(7) { ($0 &* 31 &+ Int($1.value)) & 0xFFFF }
        let h = Double(n % 360) / 360
        return [Color(hue: h, saturation: 0.45, brightness: 0.34), Color(hue: h, saturation: 0.5, brightness: 0.1)]
    }
}

struct Pieno: ButtonStyle {
    var principale = true
    /// Largo quanto serve al testo, invece che quanto lo spazio.
    var stretto = false
    func makeBody(configuration c: Configuration) -> some View {
        c.label.font(.system(size: 16, weight: .bold)).padding(.horizontal, stretto ? 22 : 8).frame(maxWidth: stretto ? nil : .infinity, minHeight: 50)
            .foregroundColor(principale ? .black : Colori.testo)
            .background(Capsule().fill(principale ? Color.white : Colori.vetro)).overlay(Capsule().stroke(principale ? .clear : Colori.bordo))
            .opacity(c.isPressed ? 0.75 : 1)
    }
}

struct Pastiglia: View {
    let testo: String
    let attiva: Bool
    let premi: () -> Void
    var body: some View {
        Button(action: premi) {
            Text(testo).font(.subheadline.weight(attiva ? .bold : .regular)).padding(.horizontal, 15).frame(minHeight: 44)
                .background(Capsule().fill(attiva ? Colori.accento.opacity(0.2) : Colori.vetro)).overlay(Capsule().stroke(attiva ? Colori.accento : Colori.bordo))
        }.buttonStyle(.plain).foregroundColor(Colori.testo).accessibilityAddTraits(attiva ? .isSelected : [])
    }
}

/// Dove sei arrivato in un episodio: il contorno della copertina si riempie dal centro in alto, in senso orario.
struct GiroCopertina: Shape {
    let raggio: CGFloat
    func path(in r: CGRect) -> Path {
        var p = Path()
        p.move(to: CGPoint(x: r.midX, y: r.minY))
        for (a, b) in [(CGPoint(x: r.maxX, y: r.minY), CGPoint(x: r.maxX, y: r.midY)), (CGPoint(x: r.maxX, y: r.maxY), CGPoint(x: r.midX, y: r.maxY)),
                       (CGPoint(x: r.minX, y: r.maxY), CGPoint(x: r.minX, y: r.midY)), (CGPoint(x: r.minX, y: r.minY), CGPoint(x: r.midX, y: r.minY))] {
            p.addArc(tangent1End: a, tangent2End: b, radius: raggio)
            p.addLine(to: b)
        }
        return p
    }
}
struct Arrivato: View {
    let pct: Int
    var body: some View {
        ZStack {
            GiroCopertina(raggio: 8.5).stroke(Color.white.opacity(0.22), lineWidth: 3)
            GiroCopertina(raggio: 8.5).trim(from: 0, to: CGFloat(min(100, max(3, pct))) / 100).stroke(Colori.accento, style: StrokeStyle(lineWidth: 3, lineCap: .round))
        }.padding(1.5).accessibilityElement(children: .ignore).accessibilityLabel(tr("Visto al \(pct) per cento", "\(pct) percent watched"))
    }
}

struct Barretta: View {
    let pct: Int
    var body: some View {
        GeometryReader { g in ZStack(alignment: .leading) { Color.white.opacity(0.25); Colori.accento.frame(width: g.size.width * CGFloat(pct) / 100) } }.frame(height: 4).clipShape(Capsule()).accessibilityHidden(true)
    }
}
