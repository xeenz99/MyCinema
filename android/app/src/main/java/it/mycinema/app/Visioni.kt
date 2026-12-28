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

/** Confirmed projections are not pending playback events or authorization to restore a PC. */
internal class VisioniConfermate(private val file: File) {
    private val atomico = android.util.AtomicFile(file)
    private fun hex(v: Any?) = v is String && v.matches(Regex("[a-f0-9]{64}"))
    private fun numero(v: Any?, max: Double): Double? = (v as? Number)?.toDouble()?.takeIf { it.isFinite() && it >= 0 && it <= max }
    private fun intero(v: Any?) = numero(v, 9007199254740991.0)?.takeIf { it == kotlin.math.floor(it) }
    private fun id(v: Any?) = v is String && v.isNotEmpty() && v.length <= 512

    @Synchronized fun haCopie(): Boolean =
        file.exists() || File(file.path + ".bak").exists() || File(file.path + ".new").exists()

    private fun leggiArchivio(): JSONObject {
        val archivio = try {
            val dati = atomico.readFully()
            require(dati.size <= 512000 * 4)
            JSONObject(dati.toString(Charsets.UTF_8))
        } catch (e: java.io.FileNotFoundException) {
            if (haCopie()) throw e
            JSONObject()
        }
        require(archivio.length() <= 8 && archivio.keys().asSequence().all { hex(it) })
        return archivio
    }

    /** Send only comparison metadata for the scope returned by the paired PC. */
    @Synchronized fun preparaAmbito(scoperta: JSONObject, corpo: JSONObject): Boolean {
        if (scoperta.opt("ok") != true) return false
        if (!scoperta.has("recupero_ambito")) return true // legacy PC
        val ambito = scoperta.opt("recupero_ambito") as? String ?: return false
        if (!hex(ambito)) return false
        return try {
            val archivio = leggiArchivio()
            val precedente = if (archivio.has(ambito)) {
                val prima = archivio.getJSONObject(ambito)
                val revisione = intero(prima.opt("revisione"))?.takeIf { it > 0 } ?: return false
                val impronta = prima.opt("impronta")
                if (!hex(impronta) || prima.optJSONArray("voci") == null) return false
                JSONObject().put("versione", 1).put("ambito", ambito)
                    .put("revisione", revisione.toLong()).put("impronta", impronta)
            } else null
            corpo.put("recupero_ambito", ambito)
            if (precedente != null) corpo.put("recupero_precedente", precedente)
            true
        } catch (e: Exception) { false }
    }

    /** A negotiated prior copy requires a durable receipt in the matching scope. */
    fun confermaAmbito(corpo: JSONObject, esito: JSONObject): Boolean {
        if (corpo.has("recupero_precedente") && !esito.has("recupero")) return false
        if (corpo.has("recupero_ambito") && esito.has("recupero") &&
            esito.optJSONObject("recupero")?.opt("ambito") != corpo.opt("recupero_ambito")) return false
        return true
    }

    @Synchronized fun conserva(esito: JSONObject): Boolean {
        if (!esito.has("recupero")) return true
        return try {
            val r = esito.getJSONObject("recupero")
            val ambito = r.opt("ambito") as? String ?: return false
            val impronta = r.opt("impronta")
            val revisione = intero(r.opt("revisione"))?.takeIf { it > 0 } ?: return false
            if (intero(r.opt("versione")) != 1.0 || !hex(ambito) || !hex(impronta)) return false
            val punti = esito.getJSONArray("riprese")
            if (punti.length() > 500) return false
            val voci = JSONArray()
            for (i in 0 until punti.length()) {
                val p = punti.getJSONObject(i)
                val film = id(p.opt("film")); val serie = id(p.opt("serie"))
                if (film == serie || (serie && (intero(p.opt("st")) == null || intero(p.opt("ep")) == null))) return false
                val pos = numero(p.opt("pos"), 86400.0) ?: return false
                val durata = numero(p.opt("durata"), 86400.0) ?: return false
                val quando = numero(p.opt("quando"), 253402300799.0)?.takeIf { it > 0 } ?: return false
                val finito = p.opt("finito") as? Boolean ?: return false
                val v = JSONObject().put("pos", pos).put("durata", durata).put("quando", quando).put("finito", finito)
                if (film) v.put("film", p.getString("film"))
                else v.put("serie", p.getString("serie")).put("st", p.get("st")).put("ep", p.get("ep"))
                voci.put(v)
            }
            val archivio = leggiArchivio()
            if (archivio.has(ambito)) {
                val prima = archivio.getJSONObject(ambito)
                val precedente = intero(prima.opt("revisione")) ?: return false
                if (!hex(prima.opt("impronta")) || prima.optJSONArray("voci") == null) return false
                if (revisione < precedente) return false
                if (revisione == precedente) return impronta == prima.opt("impronta")
            } else if (archivio.length() >= 8) return false
            archivio.put(ambito, JSONObject().put("revisione", revisione.toLong()).put("impronta", impronta).put("voci", voci))
            val testo = archivio.toString()
            if (testo.length > 512000) return false
            val dati = testo.toByteArray(Charsets.UTF_8)
            val out = atomico.startWrite()
            try { out.write(dati); atomico.finishWrite(out) }
            catch (e: Exception) { atomico.failWrite(out); return false }
            atomico.readFully().contentEquals(dati)
        } catch (e: Exception) { false }
    }
}

/**
 * Quello che si guarda qui, finché MyCinema sul PC non lo sa. Il PC è il punto d'incontro di telefono, TV e computer:
 * tiene per ogni titolo la visione più recente e la rimanda a chi si collega.
 */
class Visioni private constructor(contesto: Context, private val scarichi: Scarichi) {
    private val registro = File(contesto.filesDir, "visioni.json")
    private val confermate = VisioniConfermate(File(contesto.filesDir, "visioni-confermate.json"))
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
        val sessione = pc.cookie()
        val mandate = inAttesa()
        val corpo = JSONObject().put("conferma_singola", true).put("recupero_confermato", true).put("adesso", ora()).put("dispositivo", Build.MODEL).put("in_corso", inCorso).put("aperto", aperto).put("voci", JSONArray(mandate.map { it.json() }))
        val r = try {
            if (confermate.haCopie()) {
                val scoperta = pc.posizioni(JSONObject().put("recupero_ambito_solo", true)
                    .put("conferma_singola", true).put("recupero_confermato", true)
                    .put("adesso", corpo.get("adesso")).put("dispositivo", Build.MODEL)
                    .put("in_corso", inCorso).put("aperto", aperto).put("voci", JSONArray()))
                if (pc.cookie() != sessione || !confermate.preparaAmbito(scoperta, corpo)) return@withLock false
            }
            corpo.put("adesso", ora()) // correct clock offset at upload, not at discovery
            pc.posizioni(corpo)
        } catch (e: CancellationException) { throw e } catch (e: Exception) { return false }
        // Never discard offline points on an ambiguous or negative acknowledgement.
        if (pc.cookie() != sessione || r.opt("ok") != true || (r.has("recupero") && !r.has("riprova"))) return@withLock false
        val riprova = mutableSetOf<Int>()
        if (r.has("riprova")) {
            val indici = r.optJSONArray("riprova") ?: return@withLock false
            for (i in 0 until indici.length()) {
                val indice = indici.opt(i) as? Int ?: return@withLock false
                if (indice !in mandate.indices) return@withLock false
                riprova.add(indice)
            }
        }
        if (!confermate.confermaAmbito(corpo, r) || !confermate.conserva(r)) return@withLock false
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
