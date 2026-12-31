package it.mycinema.app

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.job.JobInfo
import android.app.job.JobParameters
import android.app.job.JobScheduler
import android.app.job.JobService
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import org.json.JSONObject

/** Un avviso di MyCinema. [id] cresce sempre: basta ricordare l'ultimo. */
data class Avviso(val id: Long, val titolo: String, val testo: String, val pagina: String)

fun leggiAvvisi(o: JSONObject) = o.oggetti("voci").map { Avviso(it.optLong("id"), it.testo("titolo"), it.testo("testo"), it.testo("pagina")) }

/**
 * Gli avvisi di MyCinema mostrati dall'app, senza altri servizi: ogni quarto d'ora (il minimo di Android) si chiede al PC.
 * Con il PC spento o fuori rete non succede niente: arrivano la volta dopo.
 */
object Avvisi {
    const val PAGINA = "pagina"
    private const val CANALE = "avvisi"
    private const val LAVORO = 47674
    const val INVIO = 47675
    const val PREPARATI = 47676
    const val SCARICO = 47677
    const val SCARICO_CASA = 47679
    private const val ULTIMO = "avvisi_ultimo"
    private const val ACCESI = "avvisi_app"

    private fun prefs(c: Context) = c.getSharedPreferences(Preferenze.FILE, Context.MODE_PRIVATE)
    fun accesi(c: Context) = prefs(c).getBoolean(ACCESI, true)
    fun accendi(c: Context, si: Boolean) { prefs(c).edit().putBoolean(ACCESI, si).apply(); programma(c) }

    /** Il giro resta anche dopo un riavvio del telefono; spenti gli avvisi, si toglie. */
    fun programma(c: Context) {
        val s = c.getSystemService(JobScheduler::class.java)
        if (!accesi(c) || prefs(c).getString(Preferenze.INDIRIZZO, null) == null) return s.cancel(LAVORO)
        if (s.getPendingJob(LAVORO) != null) return
        s.schedule(JobInfo.Builder(LAVORO, ComponentName(c, AvvisiJob::class.java)).setPeriodic(15 * 60_000L)
            .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setPersisted(true).build())
    }

    /** Il PC sta preparando un video: si torna a prenderlo quando dovrebbe essere pronto, anche ad app chiusa. */
    fun guardaPreparati(c: Context, fra: Long) {
        c.getSystemService(JobScheduler::class.java).schedule(JobInfo.Builder(PREPARATI, ComponentName(c, AvvisiJob::class.java)).setMinimumLatency(fra * 1000)
            .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setPersisted(true).build())
    }

    /**
     * Restano video da prendere e il servizio non sta lavorando: si riprende appena torna la rete. Android considera «rete» solo quella
     * che porta a Internet: con il Wi-Fi di casa senza linea ci pensa il secondo giro, ogni quarto d'ora.
     */
    fun riprendiScarichi(c: Context) {
        if (prefs(c).getString(Preferenze.INDIRIZZO, null) == null) return
        val s = c.getSystemService(JobScheduler::class.java)
        val rete = if (prefs(c).getBoolean("scarica_solo_wifi", true)) JobInfo.NETWORK_TYPE_UNMETERED else JobInfo.NETWORK_TYPE_ANY
        s.schedule(JobInfo.Builder(SCARICO, ComponentName(c, AvvisiJob::class.java)).setMinimumLatency(120_000).setRequiredNetworkType(rete).setPersisted(true).build())
        s.schedule(JobInfo.Builder(SCARICO_CASA, ComponentName(c, AvvisiJob::class.java)).setMinimumLatency(15 * 60_000L).setPersisted(true).build())
    }

    fun scarichiProgrammati(c: Context) = c.getSystemService(JobScheduler::class.java).getPendingJob(SCARICO) != null

    /** Qualcosa guardato senza rete aspetta il PC: Android lo manda appena la rete torna, anche ad app chiusa, e riprova sempre più di rado. */
    fun inviaDopo(c: Context) {
        val s = c.getSystemService(JobScheduler::class.java)
        if (prefs(c).getString(Preferenze.INDIRIZZO, null) == null) return
        s.schedule(JobInfo.Builder(INVIO, ComponentName(c, AvvisiJob::class.java)).setBackoffCriteria(30_000, JobInfo.BACKOFF_POLICY_EXPONENTIAL)
            .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setPersisted(true).build())
    }

    /** Ciò che si è già visto nell'app non torna come notifica. */
    fun visti(c: Context, ultimo: Long) { if (ultimo > prefs(c).getLong(ULTIMO, -1)) prefs(c).edit().putLong(ULTIMO, ultimo).apply() }

    /** Chiede al PC e mostra quelli nuovi. La prima volta si parte da adesso: niente avvisi vecchi tutti insieme. */
    suspend fun controlla(c: Context, pc: Pc) {
        val da = prefs(c).getLong(ULTIMO, -1)
        val r = pc.avvisi(da)
        if (da >= 0 && !r.optBoolean("ntfy")) leggiAvvisi(r).filter { it.id > da }.sortedBy { it.id }.forEach { mostra(c, it) }
        visti(c, maxOf(r.optLong("ultimo"), 0))
    }

    /** Cancellato nell'app: sparisce anche dalla tendina. */
    fun togli(c: Context, id: Long?) {
        val n = c.getSystemService(NotificationManager::class.java)
        n.activeNotifications.filter { it.tag == CANALE && (id == null || it.id == numero(id)) }.forEach { n.cancel(it.tag, it.id) }
    }

    private fun numero(id: Long) = (id % Int.MAX_VALUE).toInt()

    private fun mostra(c: Context, a: Avviso) {
        val lingua = conLingua(c)
        val n = c.getSystemService(NotificationManager::class.java)
        n.createNotificationChannel(NotificationChannel(CANALE, lingua.getString(R.string.notifications), NotificationManager.IMPORTANCE_DEFAULT))
        val numero = numero(a.id)
        val apri = Intent(c, AppActivity::class.java).putExtra(PAGINA, a.pagina).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP)
        n.notify(CANALE, numero, android.app.Notification.Builder(c, CANALE).setSmallIcon(R.drawable.ic_play).setContentTitle(a.titolo).setContentText(a.testo)
            .setStyle(android.app.Notification.BigTextStyle().bigText(a.testo)).setAutoCancel(true)
            .setContentIntent(PendingIntent.getActivity(c, numero, apri, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)).build())
    }

    /** Le pagine del PC che esistono anche qui; per le altre si apre l'elenco degli avvisi. */
    fun destinazione(pagina: String?): String = when {
        pagina == "uscite" -> "calendario"
        pagina == "raccolta" || pagina == "calendario" || pagina == "scaricati" -> pagina
        pagina == "home" -> "tab/home"
        pagina != null && Regex("(film|serie)/[a-z0-9-]{1,120}").matches(pagina) -> pagina
        else -> "notifiche"
    }
}

class AvvisiJob : JobService() {
    private var lavoro: Job? = null

    override fun onStartJob(p: JobParameters): Boolean {
        lavoro = CoroutineScope(Dispatchers.IO).launch {
            var riprova = false
            var dopo: Long? = null
            if (p.jobId == Avvisi.SCARICO || p.jobId == Avvisi.SCARICO_CASA) {
                runCatching { SessioneApp.apri(applicationContext); kotlinx.coroutines.withContext(Dispatchers.Main) { Scarichi.di(applicationContext).motore.avvia().join() } }
                return@launch jobFinished(p, false)   // se resta qualcosa, il motore ha già chiesto di essere richiamato
            }
            runCatching {
                SessioneApp.apri(applicationContext)
                val indirizzo = getSharedPreferences(Preferenze.FILE, MODE_PRIVATE).getString(Preferenze.INDIRIZZO, null)
                val visioni = Visioni.di(applicationContext)
                if (indirizzo != null && visioni.inAttesa().isNotEmpty()) riprova = !visioni.sincronizza(Pc(indirizzo, "avvisi"))
                if (p.jobId == Avvisi.PREPARATI && indirizzo != null) dopo = kotlinx.coroutines.withContext(Dispatchers.Main) { Scarichi.di(applicationContext).avanzaPreparati(Pc(indirizzo, "avvisi")) }
                if (p.jobId !in listOf(Avvisi.INVIO, Avvisi.PREPARATI) && indirizzo != null && Avvisi.accesi(this@AvvisiJob)) Avvisi.controlla(applicationContext, Pc(indirizzo, "avvisi"))
            }
            dopo?.let { Avvisi.guardaPreparati(applicationContext, it) }
            jobFinished(p, riprova && p.jobId == Avvisi.INVIO)
        }
        return true
    }

    override fun onStopJob(p: JobParameters): Boolean {
        lavoro?.cancel()
        if (p.jobId == Avvisi.SCARICO || p.jobId == Avvisi.SCARICO_CASA) { if (!ServizioScarichi.vivo) Scarichi.di(applicationContext).motore.ferma(); return false }
        return p.jobId == Avvisi.PREPARATI || p.jobId == Avvisi.INVIO
    }
}
