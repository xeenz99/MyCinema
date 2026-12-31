package it.mycinema.app

import android.net.Uri
import android.os.Build
import android.app.Application
import android.content.Context
import android.content.SharedPreferences
import android.webkit.CookieManager
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONException
import org.json.JSONObject
import java.io.File
import java.io.IOException
import java.net.URL
import java.security.MessageDigest
import java.util.concurrent.TimeUnit

/** Il PC non risponde: spento, a riposo o fuori rete. */
class PcAssente(causa: Throwable) : IOException(causa)
/** Il telefono non è collegato, o la sessione è scaduta: serve il PIN. */
class PinRichiesto : Exception()

/** Sessione del PIN, conservata sul telefono. */
interface Sessione {
    fun leggi(indirizzo: String): String?
    fun salva(indirizzo: String, cookie: String)
}

/** Nella memoria privata dell'app, una per indirizzo. L'accesso fatto con le versioni a pagine web resta valido. */
object SessioneApp : Sessione {
    private lateinit var prefs: SharedPreferences
    fun apri(contesto: Context) { prefs = contesto.getSharedPreferences(Preferenze.FILE, Context.MODE_PRIVATE) }

    override fun leggi(indirizzo: String): String? {
        prefs.getString(chiave(indirizzo), null)?.let { return it.ifEmpty { null } }
        val vecchia = runCatching { CookieManager.getInstance().getCookie(indirizzo) }.getOrNull()?.split(";")?.map { it.trim() }?.firstOrNull { it.startsWith("mc=") && it.length > 3 }
        prefs.edit().putString(chiave(indirizzo), vecchia.orEmpty()).apply()
        return vecchia
    }

    override fun salva(indirizzo: String, cookie: String) {
        val valore = cookie.substringBefore(";").trim()
        if (valore.startsWith("mc=")) prefs.edit().putString(chiave(indirizzo), if (valore.length > 3) valore else "").apply()
    }

    fun esci(indirizzo: String) = prefs.edit().putString(chiave(indirizzo), "").apply()
    private fun chiave(indirizzo: String) = "sessione $indirizzo"
}

class MyCinemaApp : Application() {
    override fun onCreate() {
        super.onCreate()
        Registro.apri(this)
        SessioneApp.apri(this)
        ReteCasa.apri(this)
        Ascolto.apri(this)
    }
}

/** Le ultime cose andate storte: servono solo se si prepara una segnalazione, e restano sul telefono. */
object Registro {
    private val righe = ArrayDeque<String>()
    private var guasto: java.io.File? = null

    fun apri(app: Application) {
        guasto = java.io.File(app.filesDir, "ultimo_guasto.txt")
        val prima = Thread.getDefaultUncaughtExceptionHandler()
        Thread.setDefaultUncaughtExceptionHandler { filo, e -> runCatching { guasto?.writeText(ora() + " chiusa per un guasto: " + e.stackTraceToString().take(6000)) }; prima?.uncaughtException(filo, e) }
    }

    @Synchronized fun scrivi(testo: String) { righe.addLast(ora() + " " + testo.take(400)); while (righe.size > 150) righe.removeFirst() }
    @Synchronized fun tutto(): List<String> = runCatching { guasto?.takeIf { it.isFile }?.readLines() }.getOrNull().orEmpty().take(60) + righe
    private fun ora(): String = java.text.SimpleDateFormat("yyyy-MM-dd HH:mm:ss", java.util.Locale.ROOT).format(java.util.Date())
}

/** Le stesse interfacce della web app del telefono, con gli stessi permessi. Parla solo con l'indirizzo scelto. */
class Pc(val indirizzo: String, private val versione: String, private val sessione: Sessione = SessioneApp) {
    // Senza la porta predefinita, come la scrive il browser: il PC confronta l'origine con l'indirizzo chiamato.
    val origine: String = URL(indirizzo).let { u ->
        "${u.protocol}://${u.host}" + if (u.port == -1 || u.port == u.defaultPort) "" else ":${u.port}"
    }
    private val rete = ReteCasa.adatta(RETE.newBuilder(), URL(indirizzo).host).build()
    val agente = "MyCinemaAndroid/$versione (Linux; Android ${Build.VERSION.RELEASE}; ${Build.MODEL})"

    suspend fun home() = leggiHome(chiedi("/api/home"))
    suspend fun scopri() = leggiScopri(chiedi("/api/pagina?nome=home_scopri"))
    suspend fun film(id: String) = leggiFilm(chiedi("/api/film?id=" + Uri.encode(id)))
    suspend fun serie(id: String) = leggiSerie(chiedi("/api/serie?id=" + Uri.encode(id)))
    /** Cambia quando su un altro dispositivo si guarda o si segna qualcosa. */
    suspend fun revisione() = chiedi("/api/visione").testo("revisione")
    suspend fun mac() = chiedi("/api/pagina?nome=telefono_web").testo("mac")
        .takeIf { Regex("([0-9A-F]{2}:){5}[0-9A-F]{2}").matches(it) }

    suspend fun segna(corpo: JSONObject): Boolean = chiedi("/api/visto", corpo).optBoolean("ok")

    /** «Sono arrivato qui»: prima visti, da qui in poi no. Ritorna il codice per annullare, null se non è riuscito. */
    suspend fun arrivato(cosa: Cosa.Episodio): String? =
        chiedi("/api/arrivato", JSONObject().put("serie", cosa.serie).put("st", cosa.st).put("ep", cosa.ep)).let { if (it.optBoolean("ok")) it.testo("annulla") else null }
    suspend fun nascondiContinua(cosa: Cosa, annulla: String? = null): JSONObject = chiedi("/api/continua", corpo(cosa).apply { if (annulla != null) put("annulla", annulla) })
    suspend fun annullaArrivato(serie: String, codice: String): Boolean = chiedi("/api/arrivato", JSONObject().put("serie", serie).put("annulla", codice)).optBoolean("ok")

    /** Finito un film: il prossimo da vedere tra quelli collegati, se è sul PC. */
    suspend fun filmDopo(id: String): JSONObject? = chiedi("/api/film_dopo?id=" + Uri.encode(id)).takeIf { it.testo("film").isNotEmpty() }

    /** null se il PIN è giusto, altrimenti il messaggio del PC. */
    suspend fun accedi(pin: String): String? {
        val r = chiedi("/api/accedi", JSONObject().put("pin", pin))
        return if (r.optBoolean("ok")) null else r.testo("errore")
    }

    /** Prepara un video. [dispositivo] dice cosa sa leggere il telefono: il resto lo converte il PC. */
    suspend fun video(cosa: Cosa, dispositivo: String, larghezza: Int, posizione: Double?, audio: Int?, converti: Boolean, lingua: String? = null, qualita: String = "auto", ridotta: Double = 0.0): Video = leggiVideo(chiedi(
        "/api/riproduci?" + chi(cosa) + (if (converti) "&converti=1" else "") + "&dispositivo=$dispositivo&larghezza=$larghezza" + (posizione?.let { "&posizione=" + secondi(it) } ?: "") + (audio?.let { "&audio=$it" } ?: "") + (lingua?.takeIf { audio == null && it.matches(Regex("[a-z]{2,3}")) }?.let { "&lingua=$it" } ?: "") + "&qualita=$qualita" + if (ridotta > 0) "&rete=" + secondi(ridotta) else ""))

    /** Il video si è fermato a caricare. Ritorna a quanti Mbit/s continuare, se la rete non regge; null se basta aspettare. */
    suspend fun scatto(cosa: Cosa, pos: Double, banda: Double): Double? =
        chiedi("/api/scatto", corpo(cosa).put("pos", pos).put("dispositivo", android.os.Build.MODEL).put("banda", banda)).optDouble("riduci", 0.0).takeIf { it > 0 }

    /** false: la sessione non c'è più (telefono rimasto fermo a lungo) e il video va riaperto. */
    suspend fun avanzamento(sessione: String, posizione: Double, pausa: Boolean, sequenza: Long): Boolean = try {
        chiedi("/api/video/ping?sid=$sessione&pos=${secondi(posizione)}&pausa=${if (pausa) 1 else 0}&seq=$sequenza", JSONObject()).optBoolean("ok")
    } catch (e: RispostaInattesa) { false }

    /** Le immagini per la barra, se il PC le ha già preparate. */
    suspend fun anteprime(cosa: Cosa): Anteprime? = leggiAnteprime(chiedi("/api/anteprima?" + chi(cosa)), "/api/anteprima?" + chi(cosa) + "&n=")
    /** Un ordine a un altro dispositivo; null se è andato, altrimenti il motivo. */
    suspend fun comanda(sessione: String, comando: String, altro: JSONObject = JSONObject()): String? = chiedi("/api/comanda", altro.put("sessione", sessione).put("comando", comando)).let { if (it.optBoolean("ok")) null else it.testo("errore") }
    /** Lo stesso titolo, da scaricare anche sugli altri telefoni scelti. */
    fun voceScarico(cosa: Cosa, titolo: String, sotto: String, poster: String?): JSONObject = corpo(cosa).put("titolo", titolo).put("sotto", sotto).put("poster", poster ?: "")

    /** Ritorna quando la posizione è arrivata al PC. */
    suspend fun chiudiVideo(sessione: String, posizione: Double?, sequenza: Long): Boolean =
        chiedi("/api/video/chiudi?sid=$sessione&attendi=1" + (posizione?.let { "&pos=${secondi(it)}&seq=$sequenza" } ?: ""), JSONObject()).optBoolean("terminata")

    /** Sigla e titoli di coda: arrivano dopo, a video già partito. */
    suspend fun segmenti(cosa: Cosa): List<Segmento> = leggiSegmenti(chiedi("/api/segmenti", corpo(cosa)))
    /** Resta aperta finché non arriva un ordine da un altro dispositivo. */
    suspend fun comandi(corpo: JSONObject) = chiedi(COMANDI, corpo)
    suspend fun posizioni(corpo: JSONObject) = chiedi("/api/posizioni", corpo)
    /** Le pagine secondarie, con gli stessi dati della web app. */
    suspend fun pagina(nome: String, vararg q: Pair<String, String>) = chiedi("/api/pagina?nome=$nome" + q.joinToString("") { (k, v) -> "&$k=" + Uri.encode(v) })
    /** Gli avvisi arrivati dopo [da]. Chiederli non conta come usare MyCinema: il PC può andare a riposo. */
    suspend fun avvisi(da: Long) = chiedi("/api/avvisi?dopo=$da")
    /** Di quanto spostare i sottotitoli di un file: vale poi su tutti i dispositivi. */
    suspend fun scartoSottotitoli(cosa: Cosa, secondi: Double) = fai("sottotitoli_scarto", corpo(cosa).put("secondi", secondi))
    suspend fun fai(azione: String, dati: JSONObject = JSONObject()) = chiedi("/api/fai", dati.put("azione", azione))
    suspend fun arresto(scelta: String, loStesso: Boolean, id: String = "") = fai("arresto",
        JSONObject().put("scelta", scelta).put("lo_stesso", loStesso).apply { if (id.isNotEmpty()) put("id_arresto", id) })
    suspend fun collegati(tipo: String, tmdb: Long) = chiedi("/api/collegati?tipo=$tipo&id=$tmdb")
    suspend fun extra(tipo: String, tmdb: Long) = chiedi("/api/extra?tipo=$tipo&id=$tmdb")
    /** L'app nuova che il PC può dare a questa versione; null se non c'è o se il PC è di prima. */
    suspend fun appNuova(): AppNuova? = AggiornaApp.leggi(try { chiedi("/api/app?versione=" + Uri.encode(versione)) } catch (e: RispostaInattesa) { null }, versione)

    /** Scarica l'app nuova in [file]. Resta solo se è intera e uguale a quella pubblicata; altrimenti false e non rimane niente. */
    suspend fun scaricaApp(nuova: AppNuova, file: File): Boolean = withContext(Dispatchers.IO) {
        val richiesta = Request.Builder().url("$origine/api/app_pacchetto")
        intestazioni().forEach { (k, v) -> richiesta.header(k, v) }
        val parte = File(file.path + ".parte")
        try {
            file.parentFile!!.mkdirs(); file.delete()
            val conto = MessageDigest.getInstance("SHA-256")
            var letti = 0L
            // Il PC può doverla prima prendere da GitHub: qui si aspetta più del solito.
            rete.newBuilder().readTimeout(3, TimeUnit.MINUTES).build().newCall(richiesta.build()).execute().use { r ->
                if (r.code == 403) throw PinRichiesto()
                if (r.code != 200) return@withContext false
                r.body!!.byteStream().use { da -> parte.outputStream().use { a ->
                    val pezzo = ByteArray(64 * 1024)
                    while (true) {
                        val n = da.read(pezzo)
                        if (n < 0) break
                        letti += n
                        if (letti > nuova.byte) return@withContext false
                        conto.update(pezzo, 0, n); a.write(pezzo, 0, n)
                    }
                } }
            }
            letti == nuova.byte && conto.digest().joinToString("") { "%02x".format(it) } == nuova.sha256 && parte.renameTo(file)
        } catch (e: IOException) {
            Registro.scrivi("app nuova: " + e.javaClass.simpleName)
            false
        } finally { parte.delete() }
    }

    suspend fun dispositivi(io: String = "") = chiedi("/api/dispositivi" + if (io.isEmpty()) "" else "?io=" + Uri.encode(io))
        .oggetti("dispositivi").map { Dispositivo(it.testo("sessione"), it.testo("nome"), it.testo("app"), it.testo("sta_guardando")) }
        .filter { io.isEmpty() || it.sessione != "mc:$io" }
    suspend fun guardaSu(sessione: String, cosa: Cosa) = chiedi("/api/guarda", corpo(cosa).put("sessione", sessione)).let { if (it.optBoolean("ok")) null else it.testo("errore") }

    private fun corpo(cosa: Cosa) = when (cosa) {
        is Cosa.Film -> JSONObject().put("film", cosa.id)
        is Cosa.Episodio -> JSONObject().put("serie", cosa.serie).put("st", cosa.st).put("ep", cosa.ep)
    }

    private fun secondi(v: Double) = String.format(java.util.Locale.ROOT, "%.1f", v.coerceAtLeast(0.0))

    /** Il PC accetta video e modifiche solo da pagine sue: l'app dichiara la stessa origine. */
    fun intestazioni(): Map<String, String> = buildMap {
        put("User-Agent", agente)
        put("Origin", origine)
        cookie()?.let { put("Cookie", it) }
    }

    /** Il file originale, riprendibile; con [adatto] la copia già preparata per uno schermo largo così. */
    fun scarico(cosa: Cosa, da: String = origine, adatto: Int = 0): String = "$da/api/scarica?" + chi(cosa) + if (adatto > 0) "&adatto=$adatto" else ""
    /** Quanto pesa e a che punto è: [largo] chiede quanto peserebbe adattato, [adatto] parla della copia già scelta. */
    suspend fun statoScarico(cosa: Cosa, largo: Int = 0, adatto: Int = 0) = chiedi("/api/scarica_stato?" + chi(cosa) + "&apple=0" + (if (largo > 0) "&largo=$largo" else "") + if (adatto > 0) "&adatto=$adatto" else "")
    suspend fun preparaScarico(cosa: Cosa, adatto: Int, primo: Boolean = false) = chiedi("/api/scarica_prepara", corpo(cosa).put("adatto", adatto).put("primo", primo)).optBoolean("ok")
    suspend fun annullaScarico(cosa: Cosa, largo: Int = 0) = chiedi("/api/scarica_annulla", corpo(cosa).put("adatto", largo)).optBoolean("ok")

    private fun chi(cosa: Cosa) = when (cosa) {
        is Cosa.Film -> "film=" + Uri.encode(cosa.id)
        is Cosa.Episodio -> "serie=" + Uri.encode(cosa.serie) + "&st=${cosa.st}&ep=${cosa.ep}"
    }

    fun cookie(): String? = sessione.leggi(indirizzo)

    /** Indirizzo completo di un'immagine del PC; tutto ciò che non è del PC viene rifiutato. */
    fun immagine(percorso: String?): String? =
        percorso?.takeIf { it.startsWith("/img?") }?.let { origine + it }

    private suspend fun chiedi(percorso: String, corpo: JSONObject? = null): JSONObject = withContext(Dispatchers.IO) {
        val richiesta = Request.Builder().url(origine + percorso)
        intestazioni().forEach { (k, v) -> richiesta.header(k, v) }
        if (corpo != null) richiesta.post(corpo.toString().toRequestBody("application/json".toMediaType()))
        try {
            rete.newCall(richiesta.build()).execute().use { r ->
                if (r.code == 403) throw PinRichiesto()
                if (r.code != 200) throw RispostaInattesa(runCatching { JSONObject(r.peekBody(4096).string()).testo("errore") }.getOrNull()?.ifEmpty { null } ?: "HTTP ${r.code}")
                val dati = r.body!!.source()
                if (dati.request(LIMITE)) throw RispostaInattesa("risposta troppo grande")
                val oggetto = JSONObject(dati.buffer.readUtf8())
                r.headers("Set-Cookie").forEach { sessione.salva(indirizzo, it) }
                if (percorso != COMANDI) Ascolto.avvia()
                oggetto
            }
        } catch (e: JSONException) {
            throw RispostaInattesa("JSON")
        } catch (e: IOException) {
            if (percorso != COMANDI) Registro.scrivi("il PC non risponde a " + percorso.substringBefore('?') + ": " + e.javaClass.simpleName)
            throw PcAssente(e)
        }
    }

    private companion object {
        const val COMANDI = "/api/comandi"
        const val LIMITE = 32L * 1024 * 1024
        /** Un rinvio porterebbe la sessione a un altro indirizzo: non si segue mai. */
        val RETE: OkHttpClient = OkHttpClient.Builder().followRedirects(false).followSslRedirects(false)
            .connectTimeout(5, TimeUnit.SECONDS).readTimeout(30, TimeUnit.SECONDS).build()
    }
}
