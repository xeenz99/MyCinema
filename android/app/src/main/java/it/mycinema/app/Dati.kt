package it.mycinema.app

import org.json.JSONArray
import org.json.JSONObject

/** Dati del PC nella forma che serve alle schermate. I nomi dei campi JSON sono quelli di core/ui_web.py. */
data class Prossimo(val st: Int, val ep: Int, val quando: String)
data class Azione(val st: Int, val ep: Int, val stVisuale: Int, val epVisuale: Int, val nuovo: Boolean)

data class Titolo(
    val id: String, val tipo: String, val titolo: String, val poster: String?, val sfondo: String?, val anno: String,
    val voto: String, val generi: List<String>, val trama: String, val visto: Boolean, val visti: Int, val totale: Int,
    val pct: Int, val motivo: String, val online: Boolean, val tmdb: Long?, val azione: Azione?, val prossimo: Prossimo?, val aggiunto: Double = 0.0, val voce: JSONObject? = null, val attori: List<String> = emptyList(),
) {
    internal val perCercare by lazy(LazyThreadSafetyMode.NONE) { PerCercare(this) }
    val film get() = tipo == "film"
    /** Con cosa si apre: la scheda della libreria o, se non è sul PC, quella online. */
    val chiave: String? get() = if (!online) (if (film) "film/" else "serie/") + id else tmdb?.let { "titolo/${if (film) "film" else "serie"}-$it" }
}

data class Ripresa(
    val film: String?, val serie: String?, val st: Int, val ep: Int, val stVisuale: Int, val epVisuale: Int,
    val titolo: String, val epTitolo: String, val poster: String?, val sfondo: String?, val pct: Int, val resto: Int?,
    val punto: Int, val puoiGuardare: Boolean,
)

data class Home(
    val evidenza: List<Titolo>, val continua: List<Ripresa>, val uscita: List<Titolo>, val nuovi: List<Titolo>,
    val serie: List<Titolo>, val anime: List<Titolo>, val film: List<Titolo>, /** I film in coda, nell'ordine scelto sul PC. */ val coda: List<Titolo> = emptyList(),
    val inCoda: Set<String> = coda.map { it.id }.toSet(),
    val riprese: List<Ripresa>? = null,
) { val punti get() = riprese ?: continua; val vuota get() = serie.isEmpty() && anime.isEmpty() && film.isEmpty() }

/** Presentation only: reconcile the last server snapshot with unacknowledged local playback.
 * Do not add rows (the server owns admission/hiding) or rewrite the stored episode coordinates. */
internal fun Home.conRipreseLocali(inAttesa: List<Visione>): Home {
    val valide = inAttesa.filter { it.quando.isFinite() && it.pos.isFinite() && it.pos >= 0 }
    if (valide.isEmpty()) return this
    val perChiave = valide.groupBy { it.chiave }.mapValues { (_, v) -> v.maxByOrNull { it.quando }!! }
    val perSerie = perChiave.values.filter { it.finito || it.pos >= 10 }.mapNotNull { v ->
        (Cosa.da(v.chiave) as? Cosa.Episodio)?.let { it.serie to v }
    }.groupBy({ it.first }, { it.second }).mapValues { (_, v) -> v.maxByOrNull { it.quando }!! }

    fun superata(cosa: Cosa): Boolean {
        val diretta = perChiave[cosa.chiave]
        val ultima = (cosa as? Cosa.Episodio)?.let { perSerie[it.serie] }
        return (ultima != null && ultima.chiave != cosa.chiave &&
            (diretta == null || ultima.quando > diretta.quando)) ||
            (diretta != null && (diretta.finito || diretta.pos < 10))
    }
    fun aggiorna(r: Ripresa): Ripresa? {
        val cosa = r.film?.let { Cosa.Film(it) } ?: r.serie?.let { Cosa.Episodio(it, r.st, r.ep) } ?: return r
        if (superata(cosa)) return null
        val v = perChiave[cosa.chiave] ?: return r
        val durata = v.durata.takeIf { it.isFinite() && it > 0 }
        val punto = if (durata != null) v.pos.coerceAtMost(durata) else v.pos
        return r.copy(punto = punto.toInt(), pct = durata?.let { ((punto / it) * 100).toInt().coerceIn(0, 100) } ?: 0,
            resto = durata?.let { kotlin.math.ceil((it - punto) / 60).toInt() })
    }

    val nuove = continua.mapNotNull(::aggiorna)
    val tutti = riprese?.mapNotNull(::aggiorna)
    val puntiAggiornati = tutti ?: nuove
    val vetrina = evidenza.map { t ->
        if (t.online) t else if (t.film) {
            if (superata(Cosa.Film(t.id)) && t.motivo == "Continua a guardare") t.copy(motivo = "") else t
        } else {
            val a = t.azione
            // A cached action is not evidence that the newly watched episode is admitted or playable.
            if (a != null && superata(Cosa.Episodio(t.id, a.st, a.ep)))
                t.copy(azione = null, motivo = if (t.motivo == "Continua a guardare") "" else t.motivo)
            else if (a != null && puntiAggiornati.any { it.serie == t.id && it.st == a.st && it.ep == a.ep && it.punto >= 10 } &&
                perChiave[Cosa.Episodio(t.id, a.st, a.ep).chiave] != null)
                t.copy(azione = a.copy(nuovo = false))
            else t
        }
    }
    return copy(evidenza = vetrina, continua = nuove, riprese = tutti)
}

sealed interface EsitoHome {
    data class Pronta(val home: Home) : EsitoHome
    data class InLettura(val messaggio: String) : EsitoHome
    data object DaConfigurare : EsitoHome
    data class Guasta(val messaggio: String) : EsitoHome
}

data class Scopri(val consigliati: List<Titolo>, val online: List<Titolo>, val libreria: List<Titolo>, val attesa: Boolean)

data class ParteSaga(val titolo: String, val anno: String, val poster: String?, val hai: Boolean, val visto: Boolean, val questo: Boolean, val tmdb: Long?, val prossimo: Boolean = false, /** Dove si apre, già pronto: anche le serie hanno la loro pagina. */ val chiave: String? = null, val serie: Boolean = false,
    /** Come si mette in «Da recuperare», e se c'è già. */ val voce: JSONObject? = null, val inLista: Boolean = false)
data class SchedaFilm(val base: Titolo, val durata: Int?, val saga: String?, val parti: List<ParteSaga>, /** Marvel, DC…: film e serie in ordine di uscita. */ val universo: String? = null, val collegati: List<ParteSaga> = emptyList(),
    /** Le serie della stessa casa che raccontano altro. */ val nomeAltre: String? = null, val altre: List<ParteSaga> = emptyList(), /** Pollice su (1), giù (-1) o niente. */ val giudizio: Int = 0, val inCoda: Boolean = false)

data class Episodio(
    val n: Int, val st: Int, val ep: Int, val titolo: String, val data: String, val durata: Int?, val immagine: String?,
    val hai: Boolean, val visto: Boolean, val arrivo: Boolean, val trama: String, val pct: Int, val resto: Int?,
)
data class Stagione(val n: Int, val visti: Int, val totale: Int, val episodi: List<Episodio>)
/** st/ep: numeri da mostrare; stFile/epFile: quelli con cui il PC conosce il file. */
data class DaVedere(val st: Int, val ep: Int, val stFile: Int, val epFile: Int, val aMeta: Boolean)
/** Il vero prossimo, quando non è sul PC, e quanti ne mancano prima di quello proposto. */
data class MancaPrima(val st: Int, val ep: Int, val quanti: Int)
data class SchedaSerie(val base: Titolo, val stagioni: List<Stagione>, val daVedere: DaVedere?, val archiviata: Boolean, val giudizio: Int = 0, /** C'è una storia da ricordare. */ val storia: Boolean = false, val mancaPrima: MancaPrima? = null)

/** A pending local point takes precedence over a cached point for the same canonical episode. */
internal fun puntoEpisodio(cosa: Cosa.Episodio, locale: Visione?, riprese: List<Ripresa>): Int {
    if (locale?.chiave == cosa.chiave) return if (locale.finito) 0 else locale.pos.toInt().coerceAtLeast(0)
    return riprese.firstOrNull { it.serie == cosa.serie && it.st == cosa.st && it.ep == cosa.ep }?.punto ?: 0
}

/** Only an actually playable local partial can override the cached series target.
 * Never choose an older partial after a more recent completion or explicit reset. */
internal fun SchedaSerie.conRipresaLocale(inAttesa: List<Visione>, pronta: (Cosa.Episodio) -> Boolean): SchedaSerie {
    val ultima = inAttesa.filter { (Cosa.da(it.chiave) as? Cosa.Episodio)?.serie == base.id }
        .maxByOrNull { it.quando } ?: return this
    if (archiviata || ultima.finito || ultima.pos < 10 || !ultima.pos.isFinite()) return this
    val cosa = Cosa.da(ultima.chiave) as? Cosa.Episodio ?: return this
    if (!pronta(cosa)) return this
    for (stagione in stagioni) {
        val ep = stagione.episodi.firstOrNull { it.st == cosa.st && it.ep == cosa.ep && !it.arrivo } ?: continue
        return copy(daVedere = DaVedere(stagione.n, ep.n, ep.st, ep.ep, true), mancaPrima = null)
    }
    return this
}

class RispostaInattesa(messaggio: String) : Exception(messaggio)

internal fun JSONObject.testo(k: String): String = if (isNull(k)) "" else opt(k)?.toString().orEmpty()
internal fun JSONObject.testoONull(k: String) = testo(k).ifEmpty { null }
internal fun JSONObject.intero(k: String): Int? = if (isNull(k)) null else (opt(k) as? Number)?.toInt()
internal fun JSONObject.oggetti(k: String): List<JSONObject> = optJSONArray(k).oggetti()
internal fun JSONArray?.oggetti(): List<JSONObject> = this?.let { a -> (0 until a.length()).mapNotNull { a.optJSONObject(it) } }.orEmpty()
internal fun JSONObject.testi(k: String): List<String> =
    optJSONArray(k)?.let { a -> (0 until a.length()).map { a.optString(it) }.filter { it.isNotEmpty() } }.orEmpty()
private fun JSONObject.percentuale(k: String) = (intero(k) ?: 0).coerceIn(0, 100)

fun leggiTitolo(o: JSONObject): Titolo {
    val azione = o.optJSONObject("azione")?.let { a ->
        val st = a.intero("st"); val ep = a.intero("ep")
        if (st == null || ep == null) null
        else Azione(st, ep, a.intero("st_visuale") ?: st, a.intero("ep_visuale") ?: ep, a.optBoolean("nuovo"))
    }
    val prossimo = o.optJSONObject("prossimo")?.let { p ->
        Prossimo(p.intero("st_visuale") ?: p.intero("st") ?: 0, p.intero("ep_visuale") ?: p.intero("ep") ?: 0, p.testo("quando"))
    }
    // I consigliati non hanno «id» e «tipo»: arrivano da TMDB con «gruppo».
    val tipo = o.testoONull("tipo") ?: o.testoONull("gruppo") ?: "film"
    return Titolo(
        id = o.testo("id"), tipo = tipo, titolo = o.testo("titolo"), poster = o.testoONull("poster"),
        sfondo = o.testoONull("sfondo"), anno = o.testo("anno"), voto = o.testo("voto"), generi = o.testi("generi"),
        trama = o.testo("trama"), visto = o.optBoolean("visto"), visti = o.intero("visti") ?: 0, totale = o.intero("totale") ?: 0,
        pct = o.percentuale("percentuale"), motivo = o.testo("motivo"), online = o.optBoolean("online") || o.testo("id").isEmpty(),
        tmdb = (o.opt("tmdb") as? Number)?.toLong(), azione = azione, prossimo = prossimo,
        aggiunto = o.optDouble("aggiunto", 0.0), voce = o.optJSONObject("voce"), attori = o.testi("attori"),
    )
}

fun leggiHome(o: JSONObject): EsitoHome {
    if (!o.optBoolean("pronta")) return when {
        o.optBoolean("primo_avvio") -> EsitoHome.DaConfigurare
        o.has("errore") -> EsitoHome.Guasta(o.testo("errore"))
        else -> EsitoHome.InLettura(o.testo("messaggio"))
    }
    fun titoli(k: String) = o.oggetti(k).map(::leggiTitolo)
    fun riprese(k: String) = o.oggetti(k).map { c ->
        val st = c.intero("st") ?: 0; val ep = c.intero("ep") ?: 0
        Ripresa(
            film = c.testoONull("film"), serie = c.testoONull("serie"), st = st, ep = ep,
            stVisuale = c.intero("st_visuale") ?: st, epVisuale = c.intero("ep_visuale") ?: ep, titolo = c.testo("titolo"),
            epTitolo = c.testo("ep_titolo"), poster = c.testoONull("poster"), sfondo = c.testoONull("sfondo"),
            pct = c.percentuale("pct"), resto = c.intero("resto"), punto = c.intero("punto_s") ?: 0,
            puoiGuardare = c.optBoolean("puoi_guardare"),
        )
    }.filter { it.film != null || it.serie != null }
    val continua = riprese("continua")
    val coda = titoli("coda")
    return EsitoHome.Pronta(Home(titoli("evidenza"), continua, titoli("uscita"), titoli("nuovi"), titoli("serie"), titoli("anime"), titoli("film"), coda,
        if (o.has("coda_ids")) o.testi("coda_ids").toSet() else coda.map { it.id }.toSet(), if (o.has("riprese")) riprese("riprese") else null))
}

fun leggiScopri(o: JSONObject): Scopri {
    fun titoli(k: String) = o.oggetti(k).map(::leggiTitolo)
    return Scopri(titoli("consigliati"), titoli("online"), titoli("libreria"), o.optBoolean("attesa"))
}

/** I titoli di una saga o di un universo. */
internal fun parti(gruppo: JSONObject?): List<ParteSaga> = gruppo?.oggetti("parti").orEmpty().map { p ->
    val serie = p.testo("tipo") == "serie"
    val tmdb = ((if (serie) p.opt("tmdb") else p.optJSONObject("voce")?.opt("tmdb_id")) as? Number)?.toLong()
    ParteSaga(p.testo("titolo"), p.testo("anno"), p.testoONull("poster"), p.optBoolean("hai"), p.optBoolean("visto"),
        p.optBoolean("questo"), tmdb, p.optBoolean("prossimo"), p.testoONull("film")?.let { "film/$it" } ?: p.testoONull("serie")?.let { "serie/$it" } ?: tmdb?.let { "titolo/${if (serie) "serie" else "film"}-$it" }, serie, p.optJSONObject("voce"), p.optBoolean("in_lista"))
}
/** Le righe della richiesta a parte, per le schede che non le hanno già. */
fun leggiGruppi(o: JSONObject): List<Pair<String, List<ParteSaga>>> =
    listOf("collegati", "altre").mapNotNull { k -> o.optJSONObject(k)?.let { it.testo("nome") to parti(it) } }.filter { it.second.isNotEmpty() }

fun leggiFilm(o: JSONObject): SchedaFilm {
    if (o.has("errore")) throw RispostaInattesa(o.testo("errore"))
    val saga = o.optJSONObject("saga")
    val universo = o.optJSONObject("collegati")
    return SchedaFilm(leggiTitolo(o), o.intero("durata"), saga?.testo("nome"), parti(saga), universo?.testo("nome"), parti(universo),
        o.optJSONObject("altre")?.testo("nome"), parti(o.optJSONObject("altre")), o.intero("giudizio") ?: 0, o.optBoolean("in_coda"))
}

fun leggiSerie(o: JSONObject): SchedaSerie {
    if (o.has("errore")) throw RispostaInattesa(o.testo("errore"))
    // Quando il catalogo divide le stagioni in un altro modo si mostra quello, ma si guarda e si segna con i numeri del file.
    val vista = o.optJSONObject("visualizzazione_stagioni") ?: o
    val stagioni = vista.oggetti("stagioni").map { s ->
        val n = s.intero("n") ?: 0
        Stagione(n, s.intero("visti") ?: 0, s.intero("totale") ?: 0, s.oggetti("episodi").map { e ->
            val numero = e.intero("n") ?: 0
            Episodio(
                n = numero, st = e.intero("st_canonica") ?: n, ep = e.intero("ep_canonico") ?: numero, titolo = e.testo("titolo"),
                data = e.testo("data"), durata = e.intero("durata"), immagine = e.testoONull("immagine"), hai = e.optBoolean("hai"),
                visto = e.optBoolean("visto"), arrivo = e.optBoolean("arrivo"), trama = e.testo("trama"),
                pct = e.percentuale("pct"), resto = e.intero("resto"),
            )
        })
    }
    val p = vista.optJSONObject("prossimo_da_vedere")
    val st = p?.intero("st"); val ep = p?.intero("ep")
    val daVedere = if (p == null || st == null || ep == null) null
    else DaVedere(st, ep, p.intero("st_canonica") ?: st, p.intero("ep_canonico") ?: ep, p.optBoolean("a_meta"))
    val m = vista.optJSONObject("manca_prima")
    val manca = m?.intero("st")?.let { a -> m.intero("ep")?.let { b -> MancaPrima(a, b, m.intero("quanti") ?: 1) } }
    return SchedaSerie(leggiTitolo(o), stagioni, daVedere, o.optBoolean("ex"), o.intero("giudizio") ?: 0, o.optBoolean("storia"), manca)
}

/** S01E04, come nel resto di MyCinema. */
fun sigla(st: Int, ep: Int) = "S%02dE%02d".format(java.util.Locale.ROOT, st, ep)
fun orologio(secondi: Int): String {
    val h = secondi / 3600; val m = secondi / 60 % 60; val s = secondi % 60
    return if (h > 0) "%d:%02d:%02d".format(java.util.Locale.ROOT, h, m, s) else "%d:%02d".format(java.util.Locale.ROOT, m, s)
}

// ---------------------------------------------------------------- video
data class Traccia(val indice: Int, val nome: String, val lingua: String, val url: String?)
data class Segmento(val tipo: String, val inizio: Double, val fine: Double)
data class ProssimoVideo(val st: Int, val ep: Int, /** Quanti episodi non visti si salterebbero: se ce ne sono non parte da solo. */ val saltati: Int = 0)
data class Video(
    val sessione: String, val flusso: String, val diretto: Boolean, val durata: Double, val posizione: Double, val audio: List<Traccia>,
    val audioScelto: Int?, val sottotitoli: List<Traccia>, val segmenti: List<Segmento>, val prossimo: ProssimoVideo?, val copertina: String?,
    /** Mbit/s a cui il PC lo prepara perché la rete non regge il file com'è; 0 se non serve. */ val banda: Double = 0.0,
    /** I sottotitoli delle sole scene in lingua straniera: quale, e quanti ce ne sono nel flusso. */
    val forzato: Pair<Int, Int>? = null,
    /** Secondi in più a schermo per ogni sottotitolo. Quelli preparati dal PC li hanno già. */
    val extraSottotitoli: Int = 0,
    /** Scene in lingua straniera: inizio e fine della riga, e quando cambia l'inquadratura. */ val cartelli: List<Triple<Double, Double, Double>> = emptyList(),
    /** Le scelte fatte sul PC: secondi dei tasti, secondi prima dell'episodio dopo (0 = solo se lo si sceglie), sigle saltate da sole. */
    val salto: Int = 10, val prossimoDopo: Int = 10, val saltaSigle: Boolean = false,
    /** I sottotitoli in un file accanto al video, letti dal PC. */
    val esterni: List<Traccia> = emptyList(), /** Dopo una pausa lunga si riprende qualche secondo prima. */ val tornaIndietro: Boolean = true,
    /** The scope of the profile that opened it: see [Ambiti]. */ val ambito: String = "",
    /** «4K», «1080p»: how big the file is. */ val misuraFile: String = "",
    /** Secondi di cui spostare i sottotitoli di questo file; null se il PC è di una versione che non lo sa. */ val scartoSub: Double? = null,
)

fun leggiVideo(o: JSONObject): Video {
    // Il motore di MyCinema mette i sottotitoli dentro al flusso: arrivano insieme al video.
    val completo = o.testo("flusso_completo")
    val flusso = completo.ifEmpty { o.testo("flusso") }
    if (!flusso.startsWith("/api/video/") && !flusso.startsWith("/api/scarica?")) throw RispostaInattesa("flusso")
    fun tracce(k: String) = o.oggetti(k).map { Traccia(it.intero("indice") ?: -1, it.testo("nome"), it.testo("lingua"), it.testoONull("url")) }
    val p = o.optJSONObject("prossimo")
    val testi = o.optJSONObject("tracce")?.oggetti("sottotitoli") ?: o.oggetti("sottotitoli")
    val esterni = o.oggetti("esterni")   // nel lettore vengono dopo quelli del file
    val tutti = testi + esterni
    val forzato = tutti.indexOfFirst { it.optBoolean("predefinito") }.takeIf { it >= 0 }?.let { it to tutti.size }
    return Video(
        scartoSub = o.optJSONObject("comandi")?.takeIf { it.has("sottotitoli_scarto") }?.optDouble("sottotitoli_scarto", 0.0),
        ambito = Ambiti.di(o), misuraFile = o.testo("misura_file"),
        esterni = esterni.mapIndexed { i, x -> Traccia(1000 + i, listOf(x.testo("titolo"), if (x.optBoolean("forzati")) "Forced" else "").filter { it.isNotEmpty() }.joinToString(" "), x.testo("lingua"), x.testoONull("url")) }.filter { it.url?.startsWith("/api/sottotitolo?") == true },
        cartelli = o.optJSONArray("cartelli")?.let { a -> (0 until a.length()).mapNotNull { a.optJSONArray(it)?.takeIf { x -> x.length() == 3 }?.let { x -> Triple(x.optDouble(0), x.optDouble(1), x.optDouble(2)) } } }.orEmpty(),
        banda = o.optDouble("banda", 0.0).takeIf { it > 0 } ?: 0.0, forzato = forzato, extraSottotitoli = o.intero("sottotitoli_extra") ?: 0,
        salto = o.optJSONObject("comandi")?.intero("salto") ?: 10, prossimoDopo = o.optJSONObject("comandi")?.intero("prossimo_dopo") ?: 10, saltaSigle = o.optJSONObject("comandi")?.optBoolean("salta_sigle") ?: false,
        tornaIndietro = o.optJSONObject("comandi")?.optBoolean("torna_indietro", true) ?: true,
        sessione = o.testo("sessione"), flusso = flusso, diretto = o.testo("modalita") == "diretta", durata = o.optDouble("durata_secondi", 0.0),
        posizione = o.optDouble("posizione_secondi", 0.0), audio = tracce("audio"), audioScelto = o.intero("audio_selezionato"),
        sottotitoli = if (completo.isEmpty()) tracce("sottotitoli").filter { it.url != null } else emptyList(),
        segmenti = leggiSegmenti(o),
        prossimo = p?.intero("st")?.let { st -> p.intero("ep")?.let { ProssimoVideo(st, it, p.intero("saltati") ?: 0) } }, copertina = o.testoONull("copertina"),
    )
}

/** One optional metadata request per playback opening; retry only on demand after a missing response. */
internal class RichiestaAnteprime {
    private var attiva = true
    private var attesa = false
    private var pronta = false
    private var riprovaDa = 0L

    fun inizia(ora: Long): Boolean {
        if (!attiva || attesa || pronta || ora < riprovaDa) return false
        attesa = true
        return true
    }

    fun termina(ora: Long, disponibile: Boolean): Boolean {
        if (!attiva || !attesa) return false
        attesa = false
        pronta = disponibile
        riprovaDa = ora + 15_000L
        return disponibile
    }

    fun chiudi() { attiva = false }
}

/** Le immagini sopra la barra del video: fogli da [colonne]×[righe], una ogni [passo] secondi. */
data class Anteprime(val passo: Int, val largo: Int, val alto: Int, val colonne: Int, val righe: Int, val fogli: Int, val url: String) {
    data class Punto(val foglio: Int, val x: Int, val y: Int)
    fun punto(secondi: Double): Punto {
        val quante = colonne * righe
        val n = (secondi / passo).toInt().coerceIn(0, fogli * quante - 1)
        return Punto(n / quante, n % quante % colonne * largo, n % quante / colonne * alto)
    }
}

fun leggiAnteprime(o: JSONObject, url: String): Anteprime? {
    val v = listOf("passo", "largo", "alto", "colonne", "righe", "fogli").map { o.intero(it) ?: 0 }
    return if (v.any { it <= 0 }) null else Anteprime(v[0], v[1], v[2], v[3], v[4], v[5], url)
}

fun leggiSegmenti(o: JSONObject) = o.oggetti("segmenti").map { Segmento(it.testo("tipo"), it.optDouble("inizio"), it.optDouble("fine")) }.filter { it.fine > it.inizio }

// ---------------------------------------------------------------- resto dell'app
data class Dispositivo(val sessione: String, val nome: String, val app: String, val guarda: String)
/** Un titolo in un elenco: se è sul PC [link] è «#/film/id» o «#/serie/id», altrimenti c'è [voce] per la lista. */
data class Voce(val titolo: String, val anno: String, val tipo: String, val poster: String?, val sotto: String, val link: String?, val tmdb: Long?, val visto: Boolean, val inLista: Boolean, val voce: JSONObject?) {
    val chiave get() = link?.let(::chiaveDaLink) ?: tmdb?.let { "titolo/${if (tipo == "film") "film" else "serie"}-$it" }
}
data class Persona(val id: Long, val nome: String, val sotto: String, val foto: String?)
data class Saga(val nome: String, val hai: Int, val parti: List<Voce>)
data class Ricerca(val persone: List<Persona>, val saghe: List<Saga>, val titoli: List<Voce>, val tmdb: Boolean)
data class StagioneOnline(val n: Int, val nome: String, val episodi: Int, val anno: String)
data class SchedaOnline(val base: Titolo, val riferimento: String, val durata: Int?, val link: String?, val visto: Boolean, val inLista: Boolean, val voce: JSONObject?, val stagioni: List<StagioneOnline>, val rete: String)
data class SchedaPersona(val nome: String, val bio: String, val foto: String?, val nascita: String, val gruppi: List<Pair<String, List<Voce>>>)
data class Uscita(val iso: String, val giorno: String, val quando: String, val serie: String, val id: String, val st: Int, val ep: Int, val titolo: String, val poster: String?,
    /** Di quello che non hai: «per_te», «popolare» o «cinema»; [rif] è la sua scheda, «serie-123». */
    val extra: String? = null, val rif: String? = null, val film: Boolean = false)
/** Una serie con episodi usciti da più di un mese che sul PC non ci sono. */
data class Mancante(val id: String, val titolo: String, val n: Int, val hai: Int, val usciti: Int, val stagioni: String, val poster: String?)
/** [consigli]: le uscite consigliate, come sul PC; null se il PC è di una versione che non le manda. */
data class Calendario(val arrivo: List<Uscita>, val recenti: List<Uscita>, val prima: List<Mancante>, val consigli: Boolean? = null, val cerca: Boolean = false)
data class DaRecuperare(val nome: String, val sotto: String, val poster: String?, val ids: List<String>, val episodi: String, val tipo: String, val tmdb: Long?)

/** «#/film/a%20b» → «film/a b»: la chiave con cui l'app apre una scheda. */
fun chiaveDaLink(link: String): String? = link.removePrefix("#/").let { l ->
    val tipo = l.substringBefore('/'); val id = l.substringAfter('/', "")
    if (tipo in listOf("film", "serie", "titolo") && id.isNotEmpty()) tipo + "/" + java.net.URLDecoder.decode(id.replace("+", "%2B"), "UTF-8") else null
}

fun leggiVoce(o: JSONObject): Voce {
    val voce = o.optJSONObject("voce")
    return Voce(o.testo("titolo"), o.testo("anno"), o.testo("tipo").ifEmpty { voce?.testo("tipo").orEmpty() }, o.testoONull("poster"), o.testo("ruolo"), o.testoONull("link"),
        ((o.opt("tmdb") ?: voce?.opt("tmdb_id")) as? Number)?.toLong(), o.optBoolean("visto"), o.optBoolean("in_lista"), voce)
}

fun leggiRicerca(o: JSONObject) = Ricerca(
    o.oggetti("persone").map { p -> Persona(p.optLong("id"), p.testo("nome"), p.testo("mestiere"), p.testoONull("foto")) },
    o.oggetti("saghe").map { s -> Saga(s.testo("nome"), s.intero("hai") ?: 0, s.oggetti("parti").map(::leggiVoce)) }, o.oggetti("titoli").map(::leggiVoce), o.optBoolean("tmdb", true))

fun leggiOnline(o: JSONObject, riferimento: String): SchedaOnline {
    if (o.has("errore")) throw RispostaInattesa(o.testo("errore"))
    return SchedaOnline(leggiTitolo(o), riferimento, o.intero("durata"), o.testoONull("link"), o.optBoolean("visto"), o.optBoolean("in_lista"), o.optJSONObject("voce"),
        o.oggetti("stagioni").map { StagioneOnline(it.intero("n") ?: 0, it.testo("nome"), it.intero("episodi") ?: 0, it.testo("anno")) }, o.testo("rete"))
}

fun leggiPersona(o: JSONObject): SchedaPersona {
    if (o.has("errore")) throw RispostaInattesa(o.testo("errore"))
    return SchedaPersona(o.testo("nome"), o.testo("bio"), o.testoONull("foto"), listOf(o.testo("nascita"), o.testo("luogo")).filter { it.isNotEmpty() }.joinToString(" · "),
        o.oggetti("gruppi").map { g -> g.testo("titolo") to g.oggetti("voci").map(::leggiVoce) })
}

fun leggiCast(o: JSONObject) = o.oggetti("cast").map { Persona(it.optLong("id"), it.testo("nome"), it.testo("ruolo"), it.testoONull("foto")) }

fun leggiCalendario(o: JSONObject): Calendario {
    fun uscite(k: String) = o.oggetti(k).map { Uscita(it.testo("iso"), it.testo("data"), it.testo("quando"), it.testo("serie"), it.testo("id"), it.intero("st") ?: 0, it.intero("ep") ?: 0, it.testo("titolo"), it.testoONull("poster"), it.testoONull("extra"), it.testoONull("rif"), it.optBoolean("film")) }
    return Calendario(uscite(if (o.has("arrivo_tutto")) "arrivo_tutto" else "arrivo"), uscite("recenti"),
        o.oggetti("mancanti_prima").map { Mancante(it.testo("id"), it.testo("titolo"), it.intero("n") ?: 0, it.intero("hai") ?: 0, it.intero("usciti") ?: 0, it.testo("stagioni"), it.testoONull("poster")) },
        if (o.has("consigli")) o.optBoolean("consigli") else null, o.optBoolean("consigli_in_arrivo"))
}

fun leggiDaRecuperare(o: JSONObject) = o.oggetti("voci").map { v ->
    val ids = v.optJSONArray("ids"); val episodi = v.oggetti("episodi")
    DaRecuperare(v.testo("nome"), v.testo("sotto"), v.testoONull("poster"), if (ids == null) emptyList() else (0 until ids.length()).map { ids.optString(it) },
        episodi.joinToString(", ") { it.testo("testo") }, v.testo("tipo"), (v.opt("tmdb") as? Number)?.toLong())
}

/** Scelte di un elenco della libreria. */
enum class Filtro { TUTTI, DA_INIZIARE, IN_VISIONE, VISTI }
enum class Ordine { NOME, AGGIUNTI, VOTO, ANNO }

fun filtra(titoli: List<Titolo>, filtro: Filtro, ordine: Ordine, genere: String?): List<Titolo> = titoli.filter { t ->
    val finito = if (t.film) t.visto else t.totale > 0 && t.visti >= t.totale
    val iniziato = !finito && (t.pct > 0 || t.visti > 0)
    (genere == null || genere in t.generi) && when (filtro) { Filtro.TUTTI -> true; Filtro.VISTI -> finito; Filtro.IN_VISIONE -> iniziato; Filtro.DA_INIZIARE -> !finito && !iniziato }
}.let { l -> when (ordine) {
    Ordine.NOME -> l.sortedBy { semplice(it.titolo) }
    Ordine.AGGIUNTI -> l.sortedByDescending { it.aggiunto }
    Ordine.VOTO -> l.sortedByDescending { it.voto.toDoubleOrNull() ?: 0.0 }
    Ordine.ANNO -> l.sortedByDescending { it.anno }
} }

/** Senza accenti e maiuscole: «Perché» si trova scrivendo «perche». */
fun semplice(t: String): String = java.text.Normalizer.normalize(t, java.text.Normalizer.Form.NFD).replace(Regex("\\p{M}+"), "").lowercase(java.util.Locale.ROOT).trim()

/** Lettere e cifre soltanto: «Spider-Man» → «spider man». Le stesse regole di PC, TV e iPhone. */
fun paroleDi(t: String): String = semplice(t).replace(Regex("[^\\p{L}\\p{N}]+"), " ").trim()

internal class PerCercare(t: Titolo) {
    val titolo = paroleDi(t.titolo); val stretto = titolo.replace(" ", ""); val attori = t.attori.map(::paroleDi); val generi = t.generi.map(::paroleDi)
}

/** Quante lettere cambiano tra due parole, contando una sola volta due lettere scambiate. */
fun distanza(a: String, b: String): Int {
    var ieri = IntArray(0); var prima = IntArray(0); var ora = IntArray(b.length + 1) { it }
    for (i in 1..a.length) {
        ieri = prima; prima = ora; ora = IntArray(b.length + 1); ora[0] = i
        for (j in 1..b.length) {
            ora[j] = minOf(prima[j] + 1, ora[j - 1] + 1, prima[j - 1] + if (a[i - 1] == b[j - 1]) 0 else 1)
            if (i > 1 && j > 1 && a[i - 1] == b[j - 2] && a[i - 2] == b[j - 1]) ora[j] = minOf(ora[j], ieri[j - 2] + 1)
        }
    }
    return ora[b.length]
}

/** Un errore di battitura: una lettera nelle parole di almeno quattro, due in quelle lunghe. Vale anche mentre si sta ancora scrivendo. */
fun quasi(p: String, w: String): Boolean {
    if (p.length < 4 || w.length < p.length - 2) return false
    val max = if (p.length >= 8) 2 else 1
    return distanza(p, w) <= max || w.length > p.length && distanza(p, w.take(p.length)) <= max
}

/** Un titolo trovato; [attore] quando è per lui. */
data class Trovato(val titolo: Titolo, val punti: Int, val attore: String = "")

/** Titolo, anno, attori, generi; «film», «serie» e «anime» scelgono il tipo. Gli errori di battitura contano solo se non c'è niente di preciso. */
fun trovaNellaLibreria(tutti: List<Titolo>, testo: String): List<Trovato> {
    val tipi = mapOf("film" to "film", "films" to "film", "serie" to "serie", "anime" to "anime", "cartoni" to "anime")
    val scritte = paroleDi(testo).split(" ").filter { it.isNotEmpty() }
    if (scritte.isEmpty()) return emptyList()
    val tipo = scritte.lastOrNull { it in tipi }?.let(tipi::get)
    val parole = scritte.filter { it !in tipi }; val unita = parole.joinToString("")
    fun giro(tolleranti: Boolean) = tutti.filter { tipo == null || it.tipo == tipo }.mapNotNull { t ->
        val x = t.perCercare; var punti = 0; var attore = ""
        fun una(p: String): Boolean {
            val di = x.attori.indexOfFirst { p in it }
            val n = when {
                p in x.titolo -> if (x.titolo.startsWith(p)) 5 else 3
                p.length > 3 && p in x.stretto -> if (x.stretto.startsWith(p)) 5 else 3
                t.anno == p -> 2
                di >= 0 -> { attore = t.attori[di]; 2 }
                x.generi.any { p in it } -> 1
                tolleranti && (x.titolo.split(" ").any { quasi(p, it) } || quasi(p, x.stretto)) -> 2
                tolleranti -> x.attori.indexOfFirst { a -> a.split(" ").any { quasi(p, it) } }.let { if (it >= 0) { attore = t.attori[it]; 1 } else 0 }
                else -> 0
            }
            punti += n
            return n > 0
        }
        if (parole.all(::una) || unita.length > 3 && parole.size > 1 && unita in x.stretto) Trovato(t, punti, attore) else null
    }.sortedWith(compareByDescending<Trovato> { it.punti }.thenBy { it.titolo.titolo.lowercase() })
    return giro(false).ifEmpty { if (parole.isEmpty()) emptyList() else giro(true) }
}
fun cercaNellaLibreria(home: Home, testo: String): List<Titolo> = trovaNellaLibreria(home.serie + home.anime + home.film, testo).map { it.titolo }
