package it.mycinema.app

import android.content.Context
import android.os.Build
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/** Un punto raggiunto su questo telefono. [quando] in secondi, orologio del telefono: il PC corregge la differenza. */
data class Visione(val chiave: String, val pos: Double, val durata: Double, val quando: Double, val finito: Boolean) {
    fun json(): JSONObject = JSONObject().put("pos", pos).put("durata", durata).put("quando", quando).put("finito", finito).apply {
        when (val c = Cosa.da(chiave)) {
            is Cosa.Film -> put("film", c.id)
            is Cosa.Episodio -> put("serie", c.serie).put("st", c.st).put("ep", c.ep)
            null -> Unit
        }
    }
    companion object {
        fun da(o: JSONObject): Visione? {
            val cosa = o.testoONull("film")?.let { Cosa.Film(it) }
                ?: o.testoONull("serie")?.let { s -> Cosa.Episodio(s, o.intero("st") ?: return null, o.intero("ep") ?: return null) } ?: return null
            return Visione(cosa.chiave, o.optDouble("pos", 0.0), o.optDouble("durata", 0.0), o.optDouble("quando", 0.0), o.optBoolean("finito"))
        }
    }
}

/**
 * Quello che si guarda qui, finché MyCinema sul PC non lo sa. Il PC è il punto d'incontro di telefono, TV e computer:
 * tiene per ogni titolo la visione più recente e la rimanda a chi si collega.
 */
class Visioni private constructor(contesto: Context, private val scarichi: Scarichi) {
    private val registro = File(contesto.filesDir, "visioni.json")
    private val coda = LinkedHashMap<String, Visione>()
    private val invio = Mutex()
    private val finite = LinkedHashSet<String>()

    init { runCatching { JSONArray(registro.readText()).oggetti().mapNotNull(Visione::da).forEach { coda[it.chiave] = it } } }

    @Synchronized fun inAttesa(): List<Visione> = coda.values.toList()
    @Synchronized fun di(cosa: Cosa): Visione? = coda[cosa.chiave]

    /** I titoli finiti qui da quando lo si è chiesto l'ultima volta: le pagine li segnano subito, senza aspettare il PC. */
    @Synchronized fun prendiFinite(): List<String> = finite.toList().also { finite.clear() }

    /** Annota: vale anche se il telefono si spegne subito dopo. */
    @Synchronized fun annota(cosa: Cosa, pos: Double, durata: Double, finito: Boolean = RegoleScarichi.finito(pos, durata), adesso: Double = ora()) {
        val v = Visione(cosa.chiave, pos, durata, adesso, finito)
        coda[v.chiave] = v
        if (finito) finite.add(v.chiave) else finite.remove(v.chiave)
        salva()
        scarichi.ricorda(cosa) { it.copy(posizione = pos, durata = if (durata > 0) durata else it.durata, quando = adesso, visto = finito) }
    }

    /** Manda e riceve. false se il PC non risponde: si riprova alla prossima occasione. */
    suspend fun sincronizza(pc: Pc, inCorso: Boolean = false, aperto: Boolean = false): Boolean = invio.withLock {
        val mandate = inAttesa()
        val corpo = JSONObject().put("conferma_singola", true).put("adesso", ora()).put("dispositivo", Build.MODEL).put("in_corso", inCorso).put("aperto", aperto).put("voci", JSONArray(mandate.map { it.json() }))
        val r = try { pc.posizioni(corpo) } catch (e: CancellationException) { throw e } catch (e: Exception) { return false }
        // Never discard offline points on an ambiguous or negative acknowledgement.
        if (r.opt("ok") != true) return@withLock false
        val riprova = mutableSetOf<Int>()
        if (r.has("riprova")) {
            val indici = r.optJSONArray("riprova") ?: return@withLock false
            for (i in 0 until indici.length()) {
                val indice = indici.opt(i) as? Int ?: return@withLock false
                if (indice !in mandate.indices) return@withLock false
                riprova.add(indice)
            }
        }
        val scarto = ora() - r.optDouble("adesso", ora())
        synchronized(this) {
            // Ciò che è cambiato mentre si mandava resta da mandare.
            mandate.forEachIndexed { i, v -> if (i !in riprova && coda[v.chiave] == v) coda.remove(v.chiave) }
            salva()
        }
        r.oggetti("riprese").mapNotNull(Visione::da).forEach { ricevi(it.copy(quando = it.quando + scarto)) }
        true
    }

    /** Un altro dispositivo è andato più avanti: vale anche per la copia che c'è qui. */
    @Synchronized private fun ricevi(v: Visione) {
        val cosa = Cosa.da(v.chiave) ?: return
        // Keep the check and update serialized with annota; compare the current copy.
        if (coda.containsKey(v.chiave)) return
        val qui = scarichi.di(cosa) ?: return
        if (v.quando <= qui.quando + 1) return
        scarichi.ricorda(cosa) {
            if (v.quando > it.quando + 1) it.copy(posizione = v.pos, quando = v.quando, visto = v.finito) else it
        }
    }

    private fun salva() {
        val temporaneo = File(registro.path + ".nuovo")
        temporaneo.writeText(JSONArray(coda.values.map { it.json() }).toString())
        if (!temporaneo.renameTo(registro)) { registro.writeText(temporaneo.readText()); temporaneo.delete() }
    }

    companion object {
        @Volatile private var unico: Visioni? = null
        fun di(contesto: Context): Visioni = unico ?: synchronized(this) { unico ?: Visioni(contesto.applicationContext, Scarichi.di(contesto)).also { unico = it } }
        internal fun nuovoPerProve(contesto: Context, scarichi: Scarichi) = Visioni(contesto.applicationContext, scarichi)
        fun ora() = System.currentTimeMillis() / 1000.0
    }
}
