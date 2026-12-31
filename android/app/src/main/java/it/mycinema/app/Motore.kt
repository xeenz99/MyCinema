package it.mycinema.app

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.os.PowerManager
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.Call
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.net.Socket
import java.util.concurrent.TimeUnit
import javax.net.SocketFactory

/**
 * La rete di casa. Con i dati mobili accesi e un Wi-Fi senza Internet, Android manda tutto sui dati: il PC, che è in casa,
 * non si troverebbe. Per gli indirizzi di casa si passa dal Wi-Fi (o dal cavo di rete) anche quando non porta a Internet.
 */
object ReteCasa {
    @Volatile private var gestore: ConnectivityManager? = null
    fun apri(c: Context) { gestore = c.getSystemService(ConnectivityManager::class.java) }

    /** Un indirizzo che esiste solo in casa. Il cavo USB (127.x) e gli indirizzi di fuori seguono la strada di Android. */
    fun diCasa(host: String): Boolean {
        val n = host.split(".").mapNotNull { it.toIntOrNull()?.takeIf { x -> x in 0..255 } }
        if (n.size != 4 || host.count { it == '.' } != 3) return host.endsWith(".local", true)
        return n[0] == 10 || n[0] == 192 && n[1] == 168 || n[0] == 172 && n[1] in 16..31 || n[0] == 169 && n[1] == 254
    }

    /** Il Wi-Fi (o il cavo) quando Android non lo sta già usando; null se non serve o non c'è. */
    @Suppress("DEPRECATION")
    fun wifi(): Network? = runCatching {
        val g = gestore ?: return null
        fun tipo(r: Network?, t: Int) = r != null && g.getNetworkCapabilities(r)?.hasTransport(t) == true
        val ora = g.activeNetwork
        // Con una VPN decide lei: potrebbe essere la strada scelta per arrivare a casa.
        if (tipo(ora, NetworkCapabilities.TRANSPORT_VPN) || tipo(ora, NetworkCapabilities.TRANSPORT_WIFI) || tipo(ora, NetworkCapabilities.TRANSPORT_ETHERNET)) return null
        g.allNetworks.firstOrNull { (tipo(it, NetworkCapabilities.TRANSPORT_WIFI) || tipo(it, NetworkCapabilities.TRANSPORT_ETHERNET)) && !tipo(it, NetworkCapabilities.TRANSPORT_VPN) }
    }.getOrNull()

    /** C'è una rete da cui provare, e se si paga a consumo. */
    fun stato(host: String): Stato = runCatching {
        val g = gestore ?: return Stato.LIBERA
        if (host.startsWith("127.")) return Stato.LIBERA   // questo telefono: il cavo
        val r = (if (diCasa(host)) wifi() else null) ?: g.activeNetwork ?: return Stato.ASSENTE
        if (g.getNetworkCapabilities(r)?.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_METERED) == true) Stato.LIBERA else Stato.A_CONSUMO
    }.getOrDefault(Stato.LIBERA)
    enum class Stato { LIBERA, A_CONSUMO, ASSENTE }

    private val prese = object : SocketFactory() {
        private val solita = SocketFactory.getDefault()
        private fun ora(): SocketFactory = wifi()?.socketFactory ?: solita
        override fun createSocket(): Socket = ora().createSocket()
        override fun createSocket(h: String?, p: Int): Socket = ora().createSocket(h, p)
        override fun createSocket(h: String?, p: Int, l: java.net.InetAddress?, lp: Int): Socket = ora().createSocket(h, p, l, lp)
        override fun createSocket(h: java.net.InetAddress?, p: Int): Socket = ora().createSocket(h, p)
        override fun createSocket(h: java.net.InetAddress?, p: Int, l: java.net.InetAddress?, lp: Int): Socket = ora().createSocket(h, p, l, lp)
    }
    fun adatta(b: OkHttpClient.Builder, host: String): OkHttpClient.Builder = if (diCasa(host)) b.socketFactory(prese) else b
}

/** Com'è andato un tentativo. */
sealed class Esito {
    data class Finito(val totale: Long) : Esito()
    /** Messo in pausa, tolto o superato da un altro: il pezzo già preso resta. */
    object Fermato : Esito()
    /** Il PC non c'è o la rete è caduta: si riprende da qui più tardi. */
    object Riprova : Esito()
    /** Inutile insistere: [motivo] è uno di quelli di [Motivo]. */
    data class No(val motivo: String) : Esito()
}

object Motivo {
    const val PC = "pc"; const val SPAZIO = "spazio"; const val MANCA = "manca"; const val ACCESSO = "accesso"; const val PREPARO = "preparo"; const val ALTRO = "altro"
}

/** Prende un file dal PC, riprendendo da dove era rimasto. Mai due versioni unite: se il file sul PC è cambiato si ricomincia. */
class Presa(private val rete: OkHttpClient) {
    @Volatile private var chiamata: Call? = null
    @Volatile private var fermata = false
    fun ferma() { fermata = true; chiamata?.cancel() }

    /** [parte]: il pezzo già preso. [firma]: di quale versione. [segna] dà byte, totale e firma e risponde false per smettere. */
    fun prendi(indirizzo: String, intestazioni: Map<String, String>, parte: File, firma: String, atteso: Long = 0, segna: (Long, Long, String) -> Boolean): Esito {
        val gia = if (firma.isEmpty()) 0L else parte.length()
        if (gia > 0 && gia == atteso) return Esito.Finito(gia)   // era intero, mancava solo di dirlo
        if (fermata) return Esito.Fermato
        val r = Request.Builder().url(indirizzo)
        intestazioni.forEach { (k, v) -> r.header(k, v) }
        r.header("Accept-Encoding", "identity")
        if (gia > 0) r.header("Range", "bytes=$gia-").header("If-Range", firma)
        val c = rete.newCall(r.build()); chiamata = c
        try {
            c.execute().use { x ->
                val nuova = x.header("ETag").orEmpty()
                val da: Long; val totale: Long
                when (x.code) {
                    200 -> { da = 0; totale = x.body!!.contentLength() }
                    206 -> {
                        val m = Regex("bytes (\\d+)-\\d+/(\\d+)").matchEntire(x.header("Content-Range").orEmpty()) ?: return ricomincia(parte)
                        da = m.groupValues[1].toLong(); totale = m.groupValues[2].toLong()
                        if (da != gia || nuova != firma) return ricomincia(parte)
                    }
                    416 -> {   // già tutto preso, o un pezzo che non torna
                        val tutto = Regex("bytes \\*/(\\d+)").matchEntire(x.header("Content-Range").orEmpty())?.groupValues?.get(1)?.toLong()
                        return if (tutto != null && tutto == gia) Esito.Finito(gia) else ricomincia(parte)
                    }
                    403 -> return Esito.No(Motivo.ACCESSO)
                    404 -> return Esito.No(Motivo.MANCA)
                    409, 503 -> return Esito.No(Motivo.PREPARO)
                    else -> return if (x.code >= 500) Esito.Riprova else Esito.No(Motivo.ALTRO)
                }
                if (totale <= 0) return Esito.Riprova
                if (parte.usableSpaceQui() < totale - da + MARGINE) return Esito.No(Motivo.SPAZIO)
                if (!segna(da, totale, nuova)) return Esito.Fermato
                var fatti = da
                FileOutputStream(parte, da > 0).use { f ->
                    val b = ByteArray(256 * 1024); val s = x.body!!.byteStream()
                    while (true) {
                        val n = s.read(b)
                        if (n < 0) break
                        try { f.write(b, 0, n) } catch (e: IOException) { return if (parte.usableSpaceQui() < MARGINE) Esito.No(Motivo.SPAZIO) else Esito.Riprova }
                        fatti += n
                        if (fermata || !segna(fatti, totale, nuova)) return Esito.Fermato
                    }
                    f.fd.sync()
                }
                return if (fatti == totale && parte.length() == totale) Esito.Finito(totale) else Esito.Riprova
            }
        } catch (e: IOException) {
            if (fermata || c.isCanceled()) return Esito.Fermato
            Registro.scrivi("scaricamento interrotto: ${e.javaClass.simpleName} ${e.message.orEmpty()}")
            return Esito.Riprova
        } finally { chiamata = null }
    }

    private fun ricomincia(parte: File): Esito { parte.delete(); return Esito.Riprova }
    private fun File.usableSpaceQui() = (parentFile ?: this).apply { mkdirs() }.usableSpace

    companion object { const val MARGINE = 64L * 1024 * 1024 }
}

/**
 * Scarica i video uno alla volta, nell'ordine dell'elenco. Lavora finché c'è qualcosa da fare; quando il PC o la rete non ci sono
 * smette, e Android lo richiama ([Avvisi.riprendiScarichi]).
 */
class Motore(private val contesto: Context, private val scarichi: Scarichi, private val pc: () -> Pc?) {
    private val ambito = CoroutineScope(SupervisorJob() + Dispatchers.Main + kotlinx.coroutines.CoroutineExceptionHandler { _, e -> Registro.scrivi("scaricamenti: $e") })
    private var giro: Job? = null
    private var presa: Presa? = null
    private var inCorso: String? = null
    /** Tentativi andati male di seguito, e da quando si può riprovare: chiave → (quanti, orologio del telefono acceso). */
    private val attese = HashMap<String, Pair<Int, Long>>()
    val attivo get() = giro?.isActive == true
    /** Il PC non rispondeva mentre preparava: prima di allora non si chiede di nuovo. */
    private var prepareDopo = 0L
    private fun adesso() = android.os.SystemClock.elapsedRealtime()

    /** Sul filo principale. Se sta già lavorando non cambia niente. */
    fun avvia(): Job = giro?.takeIf { it.isActive } ?: ambito.launch { gira() }.also { giro = it }
    /** Chiuso da Android: il pezzo resta, si riprende la volta dopo. */
    fun ferma() { giro?.cancel(); presa?.ferma(); inCorso?.let(scarichi::rimettiInCoda); inCorso = null; scarichi.misura(0) }
    /** Quello che sta scaricando è stato tolto, messo in pausa o superato: si passa subito al prossimo. */
    fun lascia(chiave: String) { if (inCorso == chiave) presa?.ferma() }
    fun dimentica(chiave: String? = null) { if (chiave == null) attese.clear() else attese.remove(chiave) }

    /** C'è qualcosa che può andare avanti adesso, da questa rete? */
    fun puo(rete: ReteCasa.Stato) = scarichi.elenco.any { it.daPrendere && scarichi.strada(it, rete) && (attese[it.chiave]?.second ?: 0) <= adesso() } ||
        rete != ReteCasa.Stato.ASSENTE && prepareDopo <= adesso() && scarichi.elenco.any { it.stato == Scaricato.Stato.PREPARO }

    private suspend fun gira() {
        val sveglio = contesto.getSystemService(PowerManager::class.java).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "cinefresh:scarichi").apply { setReferenceCounted(false) }
        var vuoti = 0
        try {
            while (ambito.isActive) {
                val p = pc() ?: return
                val rete = ReteCasa.stato(java.net.URL(p.origine).host)
                scarichi.rete(rete)
                val x = scarichi.elenco.firstOrNull { it.daPrendere && scarichi.strada(it, rete) && (attese[it.chiave]?.second ?: 0) <= adesso() }
                if (x != null) {
                    vuoti = 0
                    sveglio.acquire(30 * 60_000L)
                    prendi(p, x)
                    continue
                }
                if (sveglio.isHeld) sveglio.release()
                val prepara = if (rete != ReteCasa.Stato.ASSENTE) scarichi.avanzaPreparati(p) else null
                if (prepara == 300L) prepareDopo = adesso() + 120_000
                if (scarichi.elenco.any { it.daPrendere && scarichi.strada(it, rete) && (attese[it.chiave]?.second ?: 0) <= adesso() }) continue
                val prossimo = scarichi.elenco.filter { it.daPrendere && scarichi.strada(it, rete) }.minOfOrNull { (attese[it.chiave]?.second ?: 0) - adesso() }
                // Si resta svegli solo se manca poco, o se il PC sta davvero preparando qualcosa.
                val fra = listOfNotNull(prepara?.takeIf { it < 300 }?.let { minOf(it, 30L) * 1000 }, prossimo?.takeIf { it <= 60_000 }).minOrNull()
                if (fra == null) { if (++vuoti > 1) return; delay(1000) } else { vuoti = 0; delay(fra.coerceAtLeast(500)) }
            }
        } finally {
            if (sveglio.isHeld) sveglio.release()
            scarichi.misura(0)
            if (scarichi.elenco.any { it.daPrendere || it.stato == Scaricato.Stato.PREPARO }) Avvisi.riprendiScarichi(contesto)
        }
    }

    private suspend fun prendi(p: Pc, x: Scaricato) {
        val cosa = x.cosa ?: return scarichi.fallito(x.chiave, Motivo.ALTRO)
        // La sessione va solo al PC vero: sulla porta del cavo potrebbe rispondere un'altra app.
        val cavo = if (x.cavo) withContext(Dispatchers.IO) { Cavo.cerca(p) } else null
        if (x.cavo && cavo == null) return scarichi.senzaCavo(x.chiave)
        val origine = cavo ?: p.origine
        val tentativo = Presa(ReteCasa.adatta(RETE.newBuilder(), java.net.URL(origine).host).build())
        presa = tentativo; inCorso = x.chiave
        scarichi.inCorso(x.chiave)
        if (scarichi.elenco.none { it.chiave == x.chiave && it.stato == Scaricato.Stato.IN_CORSO }) { presa = null; inCorso = null; return }   // tolto o in pausa mentre si cercava il cavo
        var ultimo = 0L; var prima = 0L; var media = 0L
        val esito = try {
            withContext(Dispatchers.IO) {
                tentativo.prendi(p.scarico(cosa, origine, x.largo), p.intestazioni(), scarichi.parte(x), x.firma, x.totale) { byte, totale, firma ->
                    val t = adesso()
                    if (ultimo == 0L || t - ultimo > 800 || byte == totale) {
                        val ora = if (ultimo > 0 && t > ultimo) (byte - prima) * 1000 / (t - ultimo) else 0
                        media = if (media == 0L) ora else (media * 9 + ora) / 10   // un singhiozzo della rete non fa ballare il tempo che manca
                        prima = byte; ultimo = t
                        val v = media
                        ambito.launch { scarichi.avanti(x.chiave, byte, totale, firma, v) }
                    }
                    isActive
                }
            }
        } finally { if (presa === tentativo) { presa = null; inCorso = null } }
        when (esito) {
            is Esito.Finito -> { attese.remove(x.chiave); scarichi.finito(x.chiave, esito.totale) }
            Esito.Fermato -> scarichi.rimettiInCoda(x.chiave)
            is Esito.No, Esito.Riprova -> {
                val avanzato = (scarichi.elenco.firstOrNull { it.chiave == x.chiave }?.byte ?: 0) > x.byte
                val volte = if (avanzato) 1 else (attese[x.chiave]?.first ?: 0) + 1
                // Il PC che si sta chiudendo risponde come quello che non riesce a preparare il file: prima di arrendersi si insiste.
                if (esito is Esito.No && (esito.motivo != Motivo.PREPARO || volte > 3)) { attese.remove(x.chiave); return scarichi.fallito(x.chiave, esito.motivo) }
                attese[x.chiave] = volte to adesso() + attesa(volte)
                scarichi.rimettiInCoda(x.chiave, Motivo.PC)
            }
        }
    }

    companion object {
        /** 3, 10, 30 secondi, poi ogni 2 minuti. */
        fun attesa(volte: Int) = longArrayOf(3_000, 10_000, 30_000, 120_000)[(volte - 1).coerceIn(0, 3)]
        private val RETE = OkHttpClient.Builder().followRedirects(false).followSslRedirects(false).connectTimeout(6, TimeUnit.SECONDS).readTimeout(60, TimeUnit.SECONDS).build()
    }
}

/** Tiene vivo lo scaricamento ad app chiusa, con l'avviso che Android vuole: titolo, avanzamento e «Pausa». */
class ServizioScarichi : Service() {
    private val ambito = CoroutineScope(SupervisorJob() + Dispatchers.Main)
    override fun onBind(i: Intent?) = null

    override fun onStartCommand(i: Intent?, flag: Int, id: Int): Int {
        val s = Scarichi.di(this)
        if (runCatching { mostra(s) }.isFailure) { Avvisi.riprendiScarichi(this); stopSelf(); return START_NOT_STICKY }
        if (i?.action == PAUSA) s.pausaTutti()
        if (vivo) return START_NOT_STICKY
        vivo = true
        val lavoro = s.motore.avvia()
        ambito.launch {
            while (lavoro.isActive) { mostra(s); delay(1000) }
            stopForeground(STOP_FOREGROUND_REMOVE); vivo = false; stopSelf()
            // Aggiunto qualcosa proprio mentre si chiudeva.
            if (s.elenco.any { it.daPrendere }) Avvisi.riprendiScarichi(applicationContext)
        }
        return START_NOT_STICKY
    }

    private fun mostra(s: Scarichi) {
        val l = conLingua(this)
        val n = getSystemService(NotificationManager::class.java)
        n.createNotificationChannel(NotificationChannel(CANALE, l.getString(R.string.downloads), NotificationManager.IMPORTANCE_LOW).apply { setShowBadge(false) })
        val x = s.elenco.firstOrNull { it.stato == Scaricato.Stato.IN_CORSO } ?: s.elenco.firstOrNull { it.stato == Scaricato.Stato.PREPARO } ?: s.elenco.firstOrNull { it.daPrendere }
        val altri = s.elenco.count { it.aperto && it.stato != Scaricato.Stato.IN_PAUSA } - 1
        val apri = PendingIntent.getActivity(this, 1, Intent(this, AppActivity::class.java).putExtra(Avvisi.PAGINA, "scaricati").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val pausa = PendingIntent.getService(this, 2, Intent(this, ServizioScarichi::class.java).setAction(PAUSA), PendingIntent.FLAG_IMMUTABLE)
        val a = Notification.Builder(this, CANALE).setSmallIcon(R.drawable.ic_scarica).setOngoing(true).setOnlyAlertOnce(true).setContentIntent(apri)
            .setContentTitle(x?.let { listOf(it.titolo, it.sotto).filter { t -> t.isNotEmpty() }.joinToString(" ") } ?: l.getString(R.string.downloads))
            .setContentText(listOfNotNull(x?.let { statoScarico(l, it, s.velocita) }, if (altri > 0) l.getString(R.string.other_downloads, altri) else null).joinToString(" · "))
            .addAction(Notification.Action.Builder(null as android.graphics.drawable.Icon?, l.getString(R.string.pause_downloads), pausa).build())
        if (x != null) a.setProgress(100, x.percentuale, x.stato != Scaricato.Stato.IN_CORSO && x.stato != Scaricato.Stato.PREPARO)
        if (android.os.Build.VERSION.SDK_INT >= 29) startForeground(NUMERO, a.build(), ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC) else startForeground(NUMERO, a.build())
    }

    override fun onDestroy() { vivo = false; ambito.coroutineContext[Job]?.cancel(); super.onDestroy() }

    companion object {
        private const val CANALE = "scaricamenti"
        private const val NUMERO = 47678
        private const val PAUSA = "pausa"
        @Volatile var vivo = false; private set
        /** Con l'app aperta Android permette il servizio; altrimenti ci pensa il lavoro programmato. */
        fun avvia(c: Context) {
            if (vivo) return
            if (runCatching { c.startForegroundService(Intent(c, ServizioScarichi::class.java)) }.isFailure) Avvisi.riprendiScarichi(c)
        }
    }
}

/** «Mancano 4 min»; vuoto finché non si sa. */
fun tempoCheManca(c: Context, s: Scaricato, velocita: Long): String {
    if (velocita <= 0 || s.totale <= s.byte) return ""
    val minuti = (s.totale - s.byte) / velocita / 60
    return when { minuti < 1 -> c.getString(R.string.left_soon); minuti < 60 -> c.getString(R.string.left_min, minuti.toInt()); else -> c.getString(R.string.left_hours, (minuti / 60).toInt(), (minuti % 60).toInt()) }
}

/** A che punto è, in parole: le stesse nell'elenco e nell'avviso di Android. */
fun statoScarico(c: Context, s: Scaricato, velocita: Long = 0): String = when (s.stato) {
    Scaricato.Stato.PRONTO -> if (s.visto) c.getString(R.string.watched) else if (s.posizione >= 10) c.getString(R.string.resume_at, orologio(s.posizione.toInt())) else peso(s.totale)
    Scaricato.Stato.IN_CORSO -> listOf(c.getString(R.string.downloading, s.percentuale, peso(s.totale)), tempoCheManca(c, s, velocita), if (s.cavo) c.getString(R.string.by_cable) else "").filter { it.isNotEmpty() }.joinToString(" · ")
    Scaricato.Stato.IN_ATTESA_WIFI -> c.getString(R.string.waiting_wifi)
    Scaricato.Stato.PREPARO -> if (s.prima > 1) c.getString(R.string.in_queue, s.prima) else if (s.prima == 1) c.getString(R.string.next_in_queue) else c.getString(R.string.preparing, s.percentuale)
    Scaricato.Stato.IN_CODA -> c.getString(if (s.motivo == Motivo.PC) R.string.waiting_pc else R.string.queued)
    Scaricato.Stato.IN_PAUSA -> if (s.byte > 0 && s.totale > 0) c.getString(R.string.paused_at, (s.byte * 100 / s.totale).toInt(), peso(s.totale)) else c.getString(R.string.paused)
    Scaricato.Stato.FALLITO -> c.getString(when (s.motivo) { Motivo.SPAZIO -> R.string.failed_space; Motivo.MANCA -> R.string.failed_missing; Motivo.ACCESSO -> R.string.failed_access; Motivo.PREPARO -> R.string.failed_prepare; else -> R.string.failed_other })
}
