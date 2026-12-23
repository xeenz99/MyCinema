package it.mycinema.app

import android.net.Uri
import android.os.Build
import android.webkit.CookieManager
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONException
import org.json.JSONObject
import java.io.IOException
import java.net.URL
import java.util.concurrent.TimeUnit

/** Il PC non risponde: spento, a riposo o fuori rete. */
class PcAssente(causa: Throwable) : IOException(causa)
/** Il telefono non è collegato, o la sessione è scaduta: serve il PIN. */
class PinRichiesto : Exception()

/** Sessione del PIN: la stessa della WebView, così pagine native e web usano un accesso solo. */
interface Sessione {
    fun leggi(indirizzo: String): String?
    fun salva(indirizzo: String, cookie: String)
}

object SessioneWeb : Sessione {
    override fun leggi(indirizzo: String): String? = CookieManager.getInstance().getCookie(indirizzo)
    override fun salva(indirizzo: String, cookie: String) {
        CookieManager.getInstance().apply { setAcceptCookie(true); setCookie(indirizzo, cookie); flush() }
    }
}

/** Le stesse interfacce della web app del telefono, con gli stessi permessi. Parla solo con l'indirizzo scelto. */
class Pc(val indirizzo: String, private val versione: String, private val sessione: Sessione = SessioneWeb) {
    // Senza la porta predefinita, come la scrive il browser: il PC confronta l'origine con l'indirizzo chiamato.
    val origine: String = URL(indirizzo).let { u ->
        "${u.protocol}://${u.host}" + if (u.port == -1 || u.port == u.defaultPort) "" else ":${u.port}"
    }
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

    /** null se il PIN è giusto, altrimenti il messaggio del PC. */
    suspend fun accedi(pin: String): String? {
        val r = chiedi("/api/accedi", JSONObject().put("pin", pin))
        return if (r.optBoolean("ok")) null else r.testo("errore")
    }

    fun cookie(): String? = sessione.leggi(indirizzo)

    /** Indirizzo completo di un'immagine del PC; tutto ciò che non è del PC viene rifiutato. */
    fun immagine(percorso: String?): String? =
        percorso?.takeIf { it.startsWith("/img?") }?.let { origine + it }

    private suspend fun chiedi(percorso: String, corpo: JSONObject? = null): JSONObject = withContext(Dispatchers.IO) {
        val richiesta = Request.Builder().url(origine + percorso).header("User-Agent", agente)
        cookie()?.let { richiesta.header("Cookie", it) }
        // Il PC accetta modifiche solo da pagine sue: l'app dichiara la stessa origine.
        if (corpo != null) richiesta.header("Origin", origine).post(corpo.toString().toRequestBody("application/json".toMediaType()))
        try {
            RETE.newCall(richiesta.build()).execute().use { r ->
                if (r.code == 403) throw PinRichiesto()
                if (r.code != 200) throw RispostaInattesa("HTTP ${r.code}")
                val dati = r.body!!.source()
                if (dati.request(LIMITE)) throw RispostaInattesa("risposta troppo grande")
                val oggetto = JSONObject(dati.buffer.readUtf8())
                r.headers("Set-Cookie").forEach { sessione.salva(indirizzo, it) }
                oggetto
            }
        } catch (e: JSONException) {
            throw RispostaInattesa("JSON")
        } catch (e: IOException) {
            throw PcAssente(e)
        }
    }

    private companion object {
        const val LIMITE = 32L * 1024 * 1024
        /** Un rinvio porterebbe la sessione a un altro indirizzo: non si segue mai. */
        val RETE: OkHttpClient = OkHttpClient.Builder().followRedirects(false).followSslRedirects(false)
            .connectTimeout(5, TimeUnit.SECONDS).readTimeout(30, TimeUnit.SECONDS).build()
    }
}
