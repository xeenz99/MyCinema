package it.mycinema.app

import android.app.DownloadManager
import android.content.Context
import android.net.Uri
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Un video tenuto sul telefono. [posizione] è il punto visto qui; [daInviare] dice che il PC non lo sa ancora;
 * [posizionePc] è l'ultima posizione conosciuta sul PC, per non coprire quello che si è guardato altrove.
 */
data class Scaricato(
    val chiave: String, val titolo: String, val sotto: String, val poster: String?, val file: String, val lavoro: Long, val stato: Stato = Stato.IN_CODA,
    val byte: Long = 0, val totale: Long = 0, val durata: Double = 0.0, val posizione: Double = 0.0, val posizionePc: Double = 0.0, val daInviare: Boolean = false,
    val visto: Boolean = false, val automatico: Boolean = false, val segmenti: List<Segmento> = emptyList(),
) {
    enum class Stato { IN_CODA, IN_CORSO, IN_ATTESA_WIFI, PRONTO, FALLITO }
    val cosa get() = Cosa.da(chiave)
    val percentuale get() = if (totale > 0) (byte * 100 / totale).toInt().coerceIn(0, 100) else 0

    fun json(): JSONObject = JSONObject().put("chiave", chiave).put("titolo", titolo).put("sotto", sotto).put("poster", poster ?: "").put("file", file)
        .put("lavoro", lavoro).put("stato", stato.name).put("byte", byte).put("totale", totale).put("durata", durata).put("posizione", posizione)
        .put("posizionePc", posizionePc).put("daInviare", daInviare).put("visto", visto).put("automatico", automatico)
        .put("segmenti", JSONArray(segmenti.map { JSONObject().put("tipo", it.tipo).put("inizio", it.inizio).put("fine", it.fine) }))

    companion object {
        fun da(o: JSONObject): Scaricato? {
            if (Cosa.da(o.testo("chiave")) == null || o.testo("file").isEmpty()) return null
            return Scaricato(o.testo("chiave"), o.testo("titolo"), o.testo("sotto"), o.testoONull("poster"), o.testo("file"), o.optLong("lavoro", -1),
                runCatching { Stato.valueOf(o.testo("stato")) }.getOrDefault(Stato.FALLITO), o.optLong("byte"), o.optLong("totale"), o.optDouble("durata", 0.0),
                o.optDouble("posizione", 0.0), o.optDouble("posizionePc", 0.0), o.optBoolean("daInviare"), o.optBoolean("visto"), o.optBoolean("automatico"),
                o.oggetti("segmenti").map { Segmento(it.testo("tipo"), it.optDouble("inizio"), it.optDouble("fine")) })
        }
    }
}

/** Le regole degli scaricamenti, senza Android. */
object RegoleScarichi {
    /** Fino a qui un video si considera visto, come fa Jellyfin. */
    fun finito(posizione: Double, durata: Double) = durata > 0 && posizione >= durata * .9

    /** Cosa mandare al PC: null se intanto lì (o su un altro dispositivo) si è andati più avanti. */
    fun daMandare(s: Scaricato, adessoSulPc: Double): Double? = when {
        !s.daInviare -> null
        Math.abs(adessoSulPc - s.posizionePc) < 5 -> s.posizione
        else -> s.posizione.takeIf { it > adessoSulPc }
    }

    /**
     * Per una serie seguita: gli episodi da avere pronti dopo quello che si sta guardando, e quelli già visti da togliere.
     * Si toglie solo ciò che l'app ha scaricato da sola.
     */
    fun prossimi(serie: SchedaSerie, quanti: Int, presenti: List<Scaricato>): Pair<List<Episodio>, List<Scaricato>> {
        val miei = presenti.filter { (it.cosa as? Cosa.Episodio)?.serie == serie.base.id }
        val inOrdine = serie.stagioni.filter { it.n > 0 }.flatMap { it.episodi }
        val visti = inOrdine.filter { it.visto }.map { it.st to it.ep }.toSet()
        val daQui = serie.daVedere?.let { d -> inOrdine.indexOfFirst { it.st == d.stFile && it.ep == d.epFile } } ?: -1
        val voluti = if (daQui < 0) emptyList() else inOrdine.drop(daQui).filter { it.hai && !it.visto }.take(quanti)
        val gia = miei.map { it.chiave }.toSet()
        val togli = miei.filter { m -> val c = m.cosa as Cosa.Episodio; m.automatico && !m.daInviare && ((c.st to c.ep) in visti || m.visto) }
        return voluti.filter { Cosa.Episodio(serie.base.id, it.st, it.ep).chiave !in gia } to togli
    }
}

/** I video sul telefono. Lo scaricamento lo fa Android: continua ad app chiusa e riprende da solo dopo un'interruzione. */
class Scarichi private constructor(private val contesto: Context) {
    private val registro = File(contesto.filesDir, "scaricati.json")
    private val cartella: File get() = File(contesto.getExternalFilesDir(null) ?: contesto.filesDir, "video").apply { mkdirs() }
    private val servizio get() = contesto.getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager
    private val prefs = contesto.getSharedPreferences(MainActivity.PREF, Context.MODE_PRIVATE)

    var elenco by mutableStateOf(leggi()); private set
    /** Serie di cui tenere pronti i prossimi episodi: id → quanti. */
    var seguite by mutableStateOf(leggiSeguite()); private set
    var soloWifi: Boolean
        get() = prefs.getBoolean("scarica_solo_wifi", true)
        set(v) { prefs.edit().putBoolean("scarica_solo_wifi", v).apply() }

    fun di(cosa: Cosa) = elenco.firstOrNull { it.chiave == cosa.chiave }
    fun file(s: Scaricato) = File(cartella, s.file)
    /** Il video pronto e davvero presente. */
    fun pronto(cosa: Cosa) = di(cosa)?.takeIf { it.stato == Scaricato.Stato.PRONTO && file(it).isFile }
    fun spazioLibero(): Long = cartella.usableSpace

    fun scarica(pc: Pc, cosa: Cosa, titolo: String, sotto: String, poster: String?, automatico: Boolean = false) {
        val prima = di(cosa)
        if (prima != null && prima.stato != Scaricato.Stato.FALLITO) return
        if (prima != null) togli(prima.chiave)
        val nome = cosa.chiave.replace(Regex("[^A-Za-z0-9]+"), "_").take(80) + "_" + Integer.toHexString(cosa.chiave.hashCode()) + ".video"
        File(cartella, nome).delete()
        val richiesta = DownloadManager.Request(Uri.parse(pc.scarico(cosa))).setTitle(titolo).setDescription(sotto)
            .setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE).setAllowedOverRoaming(false).setAllowedOverMetered(!soloWifi)
            .setDestinationUri(Uri.fromFile(File(cartella, nome)))
        pc.intestazioni().forEach { (k, v) -> richiesta.addRequestHeader(k, v) }
        val lavoro = servizio.enqueue(richiesta)
        cambia(elenco + Scaricato(cosa.chiave, titolo, sotto, poster, nome, lavoro, automatico = automatico))
    }

    fun togli(chiave: String) {
        val s = elenco.firstOrNull { it.chiave == chiave } ?: return
        if (s.lavoro >= 0) runCatching { servizio.remove(s.lavoro) }   // ferma e cancella anche il pezzo già scaricato
        file(s).delete()
        cambia(elenco - s)
    }

    fun segui(serie: String, quanti: Int) {
        seguite = if (quanti > 0) seguite + (serie to quanti) else seguite - serie
        prefs.edit().putString("serie_pronte", JSONObject(seguite as Map<*, *>).toString()).apply()
    }

    fun ricorda(cosa: Cosa, cambiaVoce: (Scaricato) -> Scaricato) {
        if (di(cosa) != null) cambia(elenco.map { if (it.chiave == cosa.chiave) cambiaVoce(it) else it })
    }

    /** Rilegge l'avanzamento. true se qualcosa è ancora in corso. */
    fun aggiorna(): Boolean {
        val aperti = elenco.filter { it.stato != Scaricato.Stato.PRONTO && it.stato != Scaricato.Stato.FALLITO }
        if (aperti.isEmpty()) return false
        val nuovi = HashMap<Long, Triple<Scaricato.Stato, Long, Long>>()
        servizio.query(DownloadManager.Query().setFilterById(*aperti.map { it.lavoro }.toLongArray()))?.use { c ->
            fun n(k: String) = c.getLong(c.getColumnIndexOrThrow(k))
            while (c.moveToNext()) {
                val stato = when (n(DownloadManager.COLUMN_STATUS).toInt()) {
                    DownloadManager.STATUS_SUCCESSFUL -> Scaricato.Stato.PRONTO
                    DownloadManager.STATUS_FAILED -> Scaricato.Stato.FALLITO
                    DownloadManager.STATUS_RUNNING -> Scaricato.Stato.IN_CORSO
                    DownloadManager.STATUS_PAUSED -> if (n(DownloadManager.COLUMN_REASON).toInt() == DownloadManager.PAUSED_QUEUED_FOR_WIFI) Scaricato.Stato.IN_ATTESA_WIFI else Scaricato.Stato.IN_CODA
                    else -> Scaricato.Stato.IN_CODA
                }
                nuovi[n(DownloadManager.COLUMN_ID)] = Triple(stato, n(DownloadManager.COLUMN_BYTES_DOWNLOADED_SO_FAR), n(DownloadManager.COLUMN_TOTAL_SIZE_BYTES).coerceAtLeast(0))
            }
        }
        val dopo = elenco.map { s ->
            if (s !in aperti) return@map s
            val v = nuovi[s.lavoro] ?: Triple(Scaricato.Stato.FALLITO, s.byte, s.totale)
            // Un file più corto del previsto non è pronto, qualunque cosa dica Android.
            val intero = v.third <= 0 || file(s).length() == v.third
            s.copy(stato = if (v.first == Scaricato.Stato.PRONTO && !intero) Scaricato.Stato.FALLITO else v.first, byte = v.second, totale = v.third)
        }
        if (dopo != elenco) cambia(dopo)
        return dopo.any { it.stato != Scaricato.Stato.PRONTO && it.stato != Scaricato.Stato.FALLITO }
    }

    private fun cambia(nuovo: List<Scaricato>) {
        elenco = nuovo
        // Prima un file nuovo, poi al posto del vecchio: uno spegnimento non deve far perdere l'elenco.
        val temporaneo = File(registro.path + ".nuovo")
        temporaneo.writeText(JSONArray(nuovo.map { it.json() }).toString())
        if (!temporaneo.renameTo(registro)) { registro.writeText(temporaneo.readText()); temporaneo.delete() }
    }

    private fun leggi(): List<Scaricato> = runCatching { JSONArray(registro.readText()).oggetti().mapNotNull(Scaricato::da) }.getOrDefault(emptyList())
    private fun leggiSeguite(): Map<String, Int> = runCatching {
        JSONObject(prefs.getString("serie_pronte", "{}")!!).let { o -> o.keys().asSequence().associateWith { o.optInt(it) }.filterValues { it > 0 } }
    }.getOrDefault(emptyMap())

    companion object {
        @Volatile private var unico: Scarichi? = null
        fun di(contesto: Context): Scarichi = unico ?: synchronized(this) { unico ?: Scarichi(contesto.applicationContext).also { unico = it } }
        internal fun nuovoPerProve(contesto: Context) = Scarichi(contesto.applicationContext)
    }
}
