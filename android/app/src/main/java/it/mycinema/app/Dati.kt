package it.mycinema.app

import org.json.JSONArray
import org.json.JSONObject

/** Dati del PC nella forma che serve alle schermate. I nomi dei campi JSON sono quelli di core/ui_web.py. */
data class Prossimo(val st: Int, val ep: Int, val quando: String)
data class Azione(val st: Int, val ep: Int, val stVisuale: Int, val epVisuale: Int, val nuovo: Boolean)

data class Titolo(
    val id: String, val tipo: String, val titolo: String, val poster: String?, val sfondo: String?, val anno: String,
    val voto: String, val generi: List<String>, val trama: String, val visto: Boolean, val visti: Int, val totale: Int,
    val pct: Int, val motivo: String, val online: Boolean, val tmdb: Long?, val azione: Azione?, val prossimo: Prossimo?,
) {
    val film get() = tipo == "film"
    /** Pagina web per i titoli che non sono sul PC. */
    val percorsoOnline get() = tmdb?.let { "#/titolo/${if (film) "film" else "serie"}-$it" }
}

data class Ripresa(
    val film: String?, val serie: String?, val st: Int, val ep: Int, val stVisuale: Int, val epVisuale: Int,
    val titolo: String, val epTitolo: String, val poster: String?, val sfondo: String?, val pct: Int, val resto: Int?,
    val punto: Int, val puoiGuardare: Boolean,
)

data class Home(
    val evidenza: List<Titolo>, val continua: List<Ripresa>, val uscita: List<Titolo>, val nuovi: List<Titolo>,
    val serie: List<Titolo>, val anime: List<Titolo>, val film: List<Titolo>,
) { val vuota get() = serie.isEmpty() && anime.isEmpty() && film.isEmpty() }

sealed interface EsitoHome {
    data class Pronta(val home: Home) : EsitoHome
    data class InLettura(val messaggio: String) : EsitoHome
    data object DaConfigurare : EsitoHome
    data class Guasta(val messaggio: String) : EsitoHome
}

data class Scopri(val consigliati: List<Titolo>, val online: List<Titolo>, val libreria: List<Titolo>, val attesa: Boolean)

data class ParteSaga(val titolo: String, val anno: String, val poster: String?, val hai: Boolean, val visto: Boolean, val questo: Boolean, val tmdb: Long?)
data class SchedaFilm(val base: Titolo, val durata: Int?, val saga: String?, val parti: List<ParteSaga>)

data class Episodio(
    val n: Int, val st: Int, val ep: Int, val titolo: String, val data: String, val durata: Int?, val immagine: String?,
    val hai: Boolean, val visto: Boolean, val arrivo: Boolean, val trama: String, val pct: Int, val resto: Int?,
)
data class Stagione(val n: Int, val visti: Int, val totale: Int, val episodi: List<Episodio>)
/** st/ep: numeri da mostrare; stFile/epFile: quelli con cui il PC conosce il file. */
data class DaVedere(val st: Int, val ep: Int, val stFile: Int, val epFile: Int, val aMeta: Boolean)
data class SchedaSerie(val base: Titolo, val stagioni: List<Stagione>, val daVedere: DaVedere?, val archiviata: Boolean)

class RispostaInattesa(messaggio: String) : Exception(messaggio)

internal fun JSONObject.testo(k: String): String = if (isNull(k)) "" else opt(k)?.toString().orEmpty()
internal fun JSONObject.testoONull(k: String) = testo(k).ifEmpty { null }
internal fun JSONObject.intero(k: String): Int? = if (isNull(k)) null else (opt(k) as? Number)?.toInt()
internal fun JSONObject.oggetti(k: String): List<JSONObject> = optJSONArray(k).oggetti()
internal fun JSONArray?.oggetti(): List<JSONObject> = this?.let { a -> (0 until a.length()).mapNotNull { a.optJSONObject(it) } }.orEmpty()
private fun JSONObject.testi(k: String): List<String> =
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
    )
}

fun leggiHome(o: JSONObject): EsitoHome {
    if (!o.optBoolean("pronta")) return when {
        o.optBoolean("primo_avvio") -> EsitoHome.DaConfigurare
        o.has("errore") -> EsitoHome.Guasta(o.testo("errore"))
        else -> EsitoHome.InLettura(o.testo("messaggio"))
    }
    fun titoli(k: String) = o.oggetti(k).map(::leggiTitolo)
    val continua = o.oggetti("continua").map { c ->
        val st = c.intero("st") ?: 0; val ep = c.intero("ep") ?: 0
        Ripresa(
            film = c.testoONull("film"), serie = c.testoONull("serie"), st = st, ep = ep,
            stVisuale = c.intero("st_visuale") ?: st, epVisuale = c.intero("ep_visuale") ?: ep, titolo = c.testo("titolo"),
            epTitolo = c.testo("ep_titolo"), poster = c.testoONull("poster"), sfondo = c.testoONull("sfondo"),
            pct = c.percentuale("pct"), resto = c.intero("resto"), punto = c.intero("punto_s") ?: 0,
            puoiGuardare = c.optBoolean("puoi_guardare"),
        )
    }.filter { it.film != null || it.serie != null }
    return EsitoHome.Pronta(Home(titoli("evidenza"), continua, titoli("uscita"), titoli("nuovi"), titoli("serie"), titoli("anime"), titoli("film")))
}

fun leggiScopri(o: JSONObject): Scopri {
    fun titoli(k: String) = o.oggetti(k).map(::leggiTitolo)
    return Scopri(titoli("consigliati"), titoli("online"), titoli("libreria"), o.optBoolean("attesa"))
}

fun leggiFilm(o: JSONObject): SchedaFilm {
    if (o.has("errore")) throw RispostaInattesa(o.testo("errore"))
    val saga = o.optJSONObject("saga")
    val parti = saga?.oggetti("parti").orEmpty().map { p ->
        ParteSaga(p.testo("titolo"), p.testo("anno"), p.testoONull("poster"), p.optBoolean("hai"), p.optBoolean("visto"),
            p.optBoolean("questo"), (p.optJSONObject("voce")?.opt("tmdb_id") as? Number)?.toLong())
    }
    return SchedaFilm(leggiTitolo(o), o.intero("durata"), saga?.testo("nome"), parti)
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
    return SchedaSerie(leggiTitolo(o), stagioni, daVedere, o.optBoolean("ex"))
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
data class ProssimoVideo(val st: Int, val ep: Int)
data class Video(
    val sessione: String, val flusso: String, val diretto: Boolean, val durata: Double, val posizione: Double, val audio: List<Traccia>,
    val audioScelto: Int?, val sottotitoli: List<Traccia>, val segmenti: List<Segmento>, val prossimo: ProssimoVideo?, val copertina: String?,
)

fun leggiVideo(o: JSONObject): Video {
    val flusso = o.testo("flusso")
    if (!flusso.startsWith("/api/video/")) throw RispostaInattesa("flusso")
    fun tracce(k: String) = o.oggetti(k).map { Traccia(it.intero("indice") ?: -1, it.testo("nome"), it.testo("lingua"), it.testoONull("url")) }
    val p = o.optJSONObject("prossimo")
    return Video(
        sessione = o.testo("sessione"), flusso = flusso, diretto = o.testo("modalita") == "diretta", durata = o.optDouble("durata_secondi", 0.0),
        posizione = o.optDouble("posizione_secondi", 0.0), audio = tracce("audio"), audioScelto = o.intero("audio_selezionato"),
        sottotitoli = tracce("sottotitoli").filter { it.url != null },
        segmenti = o.oggetti("segmenti").map { Segmento(it.testo("tipo"), it.optDouble("inizio"), it.optDouble("fine")) }.filter { it.fine > it.inizio },
        prossimo = p?.intero("st")?.let { st -> p.intero("ep")?.let { ProssimoVideo(st, it) } }, copertina = o.testoONull("copertina"),
    )
}
