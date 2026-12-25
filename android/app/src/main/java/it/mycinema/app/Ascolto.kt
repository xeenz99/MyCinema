package it.mycinema.app

import android.app.Activity
import android.app.Application
import android.content.Context
import android.os.Build
import android.os.Bundle
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import org.json.JSONObject
import java.lang.ref.WeakReference
import java.util.UUID

/** Il player aperto: che cosa mostra e cosa fare quando arriva un ordine per lui. */
interface PlayerInAscolto {
    fun videoOra(): JSONObject?
    fun ordine(o: JSONObject)
}

/**
 * Gli ordini dagli altri dispositivi: «guarda questo qui», «pausa», «sei sveglio?». Con l'app davanti una richiesta resta aperta sul
 * PC e risponde quando c'è un ordine. Se il PC non risponde ci si ferma: insistere lo sveglierebbe di continuo. Si riparte alla prima
 * richiesta riuscita o riaprendo l'app.
 */
object Ascolto : Application.ActivityLifecycleCallbacks {
    private val ambito = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private var contesto: Context? = null
    private var davanti = WeakReference<Activity>(null)
    private var aperte = 0
    private var giro: Job? = null
    private var senzaOrdini: String? = null      // un MyCinema di prima, che non li conosce
    private var player = WeakReference<PlayerInAscolto>(null)
    @Volatile var sveglio = false
    /** Cresce quando un altro telefono ha chiesto di scaricare qualcosa qui. */
    val scarichi = kotlinx.coroutines.flow.MutableStateFlow(0)

    fun apri(app: Application) {
        contesto = app
        app.registerActivityLifecycleCallbacks(this)
    }

    fun player(p: PlayerInAscolto) { player = WeakReference(p) }
    fun senzaPlayer(p: PlayerInAscolto) { if (player.get() === p) player = WeakReference(null) }

    private fun pc(): Pc? {
        val c = contesto ?: return null
        val indirizzo = c.getSharedPreferences(Preferenze.FILE, Context.MODE_PRIVATE).getString(Preferenze.INDIRIZZO, null) ?: return null
        return if (indirizzo == senzaOrdini) null else runCatching { Pc(indirizzo, c.versioneApp()) }.getOrNull()?.takeIf { it.cookie() != null }
    }

    fun identificativo(c: Context): String {
        val prefs = c.getSharedPreferences(Preferenze.FILE, Context.MODE_PRIVATE)
        return prefs.getString("dispositivo", null) ?: ("tel-" + UUID.randomUUID().toString().replace("-", "")).also { prefs.edit().putString("dispositivo", it).apply() }
    }

    private suspend fun manda(pc: Pc, attesa: Int) {
        val c = contesto ?: return
        val corpo = JSONObject().put("dispositivo", identificativo(c)).put("nome", Build.MODEL).put("app", "MyCinema per Android").put("attesa", attesa).put("sveglio", sveglio)
        sveglio = false
        player.get()?.videoOra()?.let { corpo.put("video", it) }
        val r = pc.comandi(corpo)
        val ordini = r.optJSONArray("ordini")
        if (!r.optBoolean("ok") || ordini == null) { senzaOrdini = pc.indirizzo; throw RispostaInattesa("ordini") }
        for (i in 0 until ordini.length()) ordini.optJSONObject(i)?.let(::esegui)
    }

    /** Da qualunque filo: dopo una richiesta riuscita il PC è di nuovo sveglio. */
    fun avvia() {
        if (contesto == null) return
        ambito.launch(Dispatchers.Main) {
            if (aperte <= 0 || giro?.isActive == true) return@launch
            val pc = pc() ?: return@launch
            giro = ambito.launch {
                try { while (aperte > 0) manda(pc, 20) } catch (e: CancellationException) { throw e } catch (e: Exception) { /* fino alla prossima richiesta riuscita */ }
            }
        }
    }

    /** Pausa, ripresa, un altro video: il PC lo sa subito. */
    fun novita() {
        if (giro?.isActive != true) return
        val pc = pc() ?: return
        ambito.launch { try { manda(pc, 0) } catch (e: CancellationException) { throw e } catch (e: Exception) { /* lo dirà la richiesta aperta */ } }
    }

    private fun saluta() {
        giro?.cancel()
        giro = null
        val c = contesto ?: return
        val pc = pc() ?: return
        ambito.launch { try { pc.comandi(JSONObject().put("dispositivo", identificativo(c)).put("chiuso", true)) } catch (e: CancellationException) { throw e } catch (e: Exception) { /* scade da solo */ } }
    }

    private fun esegui(o: JSONObject) {
        if (o.optString("ordine") == "scarichi") { scarichi.value++; return }
        if (o.optString("ordine") != "guarda") { player.get()?.ordine(o); return }
        val film = o.optString("film")
        val cosa = if (film.isNotEmpty()) Cosa.Film(film) else Cosa.Episodio(o.optString("serie").ifEmpty { return }, o.optInt("st", -1), o.optInt("ep", -1))
        val qui = davanti.get() ?: return
        qui.startActivity(PlayerActivity.intento(qui, cosa, o.optString("nome"), if (o.has("posizione")) o.optDouble("posizione") else null))
    }

    override fun onActivityStarted(activity: Activity) { aperte++; davanti = WeakReference(activity); avvia() }
    override fun onActivityStopped(activity: Activity) {
        aperte--
        if (aperte <= 0 && !activity.isChangingConfigurations) saluta()
    }
    override fun onActivityResumed(activity: Activity) { davanti = WeakReference(activity) }
    override fun onActivityCreated(activity: Activity, savedInstanceState: Bundle?) = Unit
    override fun onActivityPaused(activity: Activity) = Unit
    override fun onActivitySaveInstanceState(activity: Activity, outState: Bundle) = Unit
    override fun onActivityDestroyed(activity: Activity) = Unit
}
