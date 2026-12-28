package it.mycinema.app

import android.content.Context
import android.os.Build
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * The opaque installation/profile scope declared by the PC when a playback or a download started, never the one found at upload.
 * Empty: a PC or a point of an earlier version, without scopes. [AMBIGUO]: the PC could not tell. Otherwise 64 hexadecimal digits.
 */
internal object Ambiti {
    const val AMBIGUO = "null"
    private val FORMA = Regex("[a-f0-9]{64}")
    fun valido(a: String) = FORMA.matches(a)
    fun di(o: JSONObject, k: String = "recupero_ambito"): String = if (!o.has(k)) "" else (o.opt(k) as? String)?.takeIf(::valido) ?: AMBIGUO

    /** Whether a pending point may go to the PC that now declares [attuale]. The others stay on the phone, untouched. */
    fun spetta(origine: String, attuale: String) = when (attuale) {
        "" -> origine.isEmpty()
        AMBIGUO -> origine.isEmpty() || origine == AMBIGUO
        else -> origine == attuale
    }

    fun domanda(inCorso: Boolean = false, aperto: Boolean = false): JSONObject = JSONObject().put("recupero_ambito_solo", true)
        .put("conferma_singola", true).put("recupero_confermato", true).put("adesso", Visioni.ora()).put("dispositivo", Build.MODEL)
        .put("in_corso", inCorso).put("aperto", aperto).put("voci", JSONArray())

    /** Read-only question at the moment of a download or of the start of a copy that has no scope yet. */
    suspend fun scopri(pc: Pc, aperto: Boolean = false): String = try {
        val sessione = pc.cookie()
        val r = pc.posizioni(domanda(aperto = aperto))
        if (r.opt("ok") != true || pc.cookie() != sessione) AMBIGUO else di(r)
    } catch (e: CancellationException) { throw e } catch (e: Exception) { AMBIGUO }
}

/** Un punto raggiunto su questo telefono. [quando] in secondi, orologio del telefono: il PC corregge la differenza. [ambito]: vedi [Ambiti]. */
data class Visione(val chiave: String, val pos: Double, val durata: Double, val quando: Double, val finito: Boolean, val ambito: String = "",
                   /** What does not depend on the clock: seconds since the phone was turned on, which start it was, and the PC time of the last exchange. */
                   val mono: Double? = null, val avvio: String = "", val dopo: Double? = null) {
    /** One pending point per title and scope: the same episode in two profiles is two points. */
    val posto: String get() = if (ambito.isEmpty()) chiave else "$ambito|$chiave"
    fun registro(): JSONObject = json().apply {
        if (ambito.isNotEmpty()) put("ambito", ambito)
        if (mono != null) put("mono", mono).put("avvio", avvio)
        if (dopo != null) put("dopo", dopo)
    }
    /** When it was really seen, in the clock of now. [scarto]: PC time minus phone time, if the PC says it. */
    fun aOrologio(adesso: Double, monoOra: Double, avvioOra: String, scarto: Double?): Visione {
        var q = quando
        // The counter also runs while the phone sleeps: in the same start it is worth more than the clock.
        if (mono != null && avvio.isNotEmpty() && avvio == avvioOra && monoOra >= mono && kotlin.math.abs(adesso - (monoOra - mono) - q) > 60) q = adesso - (monoOra - mono)
        if (scarto != null && dopo != null) {
            val minimo = dopo - scarto
            // Impossible time: right after the last exchange. Whatever another device did later still wins.
            // If the clock of the PC went back that limit means nothing.
            if (minimo <= adesso + 60 && (q < minimo - 5 || q > adesso + 60)) q = minOf(adesso, minimo)
        }
        return if (q == quando) this else copy(quando = q)
    }
    /** For the PC, which only needs the scope once and never those of the other points. */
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
            return Visione(cosa.chiave, o.optDouble("pos", 0.0), o.optDouble("durata", 0.0), o.optDouble("quando", 0.0), o.optBoolean("finito"), Ambiti.di(o, "ambito"),
                (o.opt("mono") as? Number)?.toDouble(), o.testo("avvio"), (o.opt("dopo") as? Number)?.toDouble())
        }
    }
}

/** Same «.new» file AtomicFile reads after an interruption, but a real atomic replacement: its rename does not overwrite on every system. */
private fun sostituisci(file: File, dati: ByteArray): Boolean {
    val nuovo = File(file.path + ".new")
    return try {
        java.io.FileOutputStream(nuovo).use { it.write(dati); it.fd.sync() }
        java.nio.file.Files.move(nuovo.toPath(), file.toPath(), java.nio.file.StandardCopyOption.ATOMIC_MOVE, java.nio.file.StandardCopyOption.REPLACE_EXISTING)
        true
    } catch (e: Exception) { nuovo.delete(); false }
}

/** The complete copies the PC gives to keep, closed: they open only there, and serve only if Windows goes back in time. One per scope. */
internal class CopiePc(private val file: File) {
    private fun leggi(): JSONObject = if (file.isFile) JSONObject(file.readText()) else JSONObject()
    @Synchronized fun di(ambito: String): String? = try { leggi().testoONull(ambito) } catch (e: Exception) { null }
    /** Without room or with a damaged file one goes on as before: the points do not depend on it. */
    @Synchronized fun custodisci(esito: JSONObject) {
        val ambito = esito.optJSONObject("recupero")?.testo("ambito") ?: return
        val copia = esito.opt("recupero_pacchetto") as? String ?: return
        if (!Ambiti.valido(ambito) || copia.isEmpty() || copia.length > 1_048_576) return
        val tutte = (try { leggi() } catch (e: Exception) { JSONObject() }).put(ambito, copia)
        if (tutte.length() <= 8) sostituisci(file, tutte.toString().toByteArray(Charsets.UTF_8))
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
                    .put("revisione", revisione.toLong()).put("impronta", impronta).apply { prima.testoONull("tratto")?.let { put("tratto", it) } }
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
            archivio.put(ambito, JSONObject().put("revisione", revisione.toLong()).put("impronta", impronta).put("voci", voci)
                .apply { (r.opt("tratto") as? String)?.takeIf { it.matches(Regex("[a-f0-9]{16}")) }?.let { put("tratto", it) } })
            val testo = archivio.toString()
            if (testo.length > 512000) return false
            val dati = testo.toByteArray(Charsets.UTF_8)
            if (!sostituisci(file, dati)) return false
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
    /** This start of the phone: without a number the counter is only good while the app stays open. */
    private val avvio = runCatching { android.provider.Settings.Global.getInt(contesto.contentResolver, android.provider.Settings.Global.BOOT_COUNT).toString() }
        .getOrElse { "app-" + java.util.UUID.randomUUID() }
    private val contatto = File(contesto.filesDir, "contatto-pc.txt")
    private fun File.istante(): Double? = runCatching { readText().trim().toDouble() }.getOrNull()?.takeIf { it.isFinite() && it > 0 }
    private val copie = CopiePc(File(contesto.filesDir, "copie-pc.json"))
    private val coda = LinkedHashMap<String, Visione>()
    private val invio = Mutex()
    private val finite = LinkedHashSet<String>()

    init { runCatching { JSONArray(registro.readText()).oggetti().mapNotNull(Visione::da).forEach { coda[it.posto] = it } } }

    /** Everything the PC has not confirmed, also the points held for another profile or of unknown origin. */
    @Synchronized fun inAttesa(): List<Visione> = coda.values.toList()
    /** Origins that did not belong to the PC and profile of the last exchange. */
    private var trattenuti = emptySet<String>()
    /** Without the points held at the last exchange: asking again at once would change nothing. */
    @Synchronized fun daMandare(): List<Visione> = coda.values.filter { it.ambito !in trattenuti }
    @Synchronized fun di(cosa: Cosa): Visione? = daMandare().filter { it.chiave == cosa.chiave }.maxByOrNull { it.quando }

    /** I titoli finiti qui da quando lo si è chiesto l'ultima volta: le pagine li segnano subito, senza aspettare il PC. */
    @Synchronized fun prendiFinite(): List<String> = finite.toList().also { finite.clear() }

    /** Annota: vale anche se il telefono si spegne subito dopo. */
    @Synchronized fun annota(cosa: Cosa, pos: Double, durata: Double, finito: Boolean = RegoleScarichi.finito(pos, durata), quando: Double? = null, ambito: String = "") {
        val adesso = quando ?: ora()
        val v = if (quando != null) Visione(cosa.chiave, pos, durata, adesso, finito, ambito)
            else Visione(cosa.chiave, pos, durata, adesso, finito, ambito, contatore(), avvio, contatto.istante())
        coda[v.posto] = v
        if (finito) finite.add(v.chiave) else finite.remove(v.chiave)
        salva()
        scarichi.ricorda(cosa) { it.copy(posizione = pos, durata = if (durata > 0) durata else it.durata, quando = adesso, visto = finito) }
    }

    /** Manda e riceve. false se il PC non risponde: si riprova alla prossima occasione. */
    suspend fun sincronizza(pc: Pc, inCorso: Boolean = false, aperto: Boolean = false): Boolean = invio.withLock { scambia(pc, inCorso, aperto) }

    /** The PC went back: it gets its own copy again. Points still waiting are sent afterwards. */
    private suspend fun restituisci(pc: Pc, ambito: String, sessione: String?): Boolean {
        val copia = copie.di(ambito) ?: return false
        val r = pc.posizioni(JSONObject().put("recupero_ambito", ambito).put("recupero_pacchetto", copia).put("conferma_singola", true)
            .put("recupero_confermato", true).put("adesso", ora()).put("dispositivo", Build.MODEL).put("in_corso", false).put("aperto", false).put("voci", JSONArray()))
        return pc.cookie() == sessione && r.opt("ok") == true && r.optJSONObject("recupero")?.opt("ambito") == ambito && confermate.conserva(r)
    }

    private suspend fun scambia(pc: Pc, inCorso: Boolean, aperto: Boolean, ripresa: Boolean = false): Boolean {
        val sessione = pc.cookie()
        val tutte = inAttesa()
        val corpo = JSONObject().put("conferma_singola", true).put("recupero_confermato", true).put("adesso", ora()).put("dispositivo", Build.MODEL).put("in_corso", inCorso).put("aperto", aperto)
        var attuale = ""
        var scartoPc: Double? = null
        var mandate = emptyList<Visione>()
        val r = try {
            if (confermate.haCopie() || tutte.isNotEmpty() || scarichi.elenco.any { it.ambito.isNotEmpty() }) {
                val scoperta = pc.posizioni(Ambiti.domanda(inCorso, aperto))
                if (pc.cookie() != sessione || scoperta.opt("ok") != true) return false
                attuale = Ambiti.di(scoperta)
                scartoPc = (scoperta.opt("adesso") as? Number)?.toDouble()?.let { it - ora() }
                // A PC that cannot identify itself is accepted only while nothing was ever confirmed for a scope.
                if (attuale == Ambiti.AMBIGUO) { if (!scoperta.isNull("recupero_ambito") || confermate.haCopie()) return false }
                else if (!confermate.preparaAmbito(scoperta, corpo)) return false
            }
            mandate = tutte.filter { Ambiti.spetta(it.ambito, attuale) }
            if (corpo.has("recupero_ambito") && !aperto) corpo.put("recupero_copia", true) // not during playback
            val adesso = ora()
            corpo.put("adesso", adesso) // correct clock offset at upload, not at discovery
            corpo.put("voci", JSONArray(mandate.map { it.aOrologio(adesso, contatore(), avvio, scartoPc).json() }))
            pc.posizioni(corpo)
        } catch (e: CancellationException) { throw e } catch (e: Exception) { return false }
        if (!ripresa && pc.cookie() == sessione && r.opt("ok") == false && corpo.has("recupero_ambito") &&
            r.testo("recupero_stato") in setOf("cliente_piu_recente", "conflitto", "copia_pc_non_disponibile")) {
            val reso = try { restituisci(pc, attuale, sessione) } catch (e: CancellationException) { throw e } catch (e: Exception) { false }
            if (reso) return scambia(pc, inCorso, aperto, ripresa = true)
        }
        // Never discard offline points on an ambiguous or negative acknowledgement.
        if (pc.cookie() != sessione || r.opt("ok") != true || (r.has("recupero") && !r.has("riprova"))) return false
        val riprova = mutableSetOf<Int>()
        if (r.has("riprova")) {
            val indici = r.optJSONArray("riprova") ?: return false
            for (i in 0 until indici.length()) {
                val indice = indici.opt(i) as? Int ?: return false
                if (indice !in mandate.indices) return false
                riprova.add(indice)
            }
        }
        if (!confermate.confermaAmbito(corpo, r) || !confermate.conserva(r)) return false
        copie.custodisci(r)
        (r.opt("adesso") as? Number)?.toDouble()?.let { quando -> runCatching { contatto.writeText(quando.toString()) } }
        val scarto = ora() - r.optDouble("adesso", ora())
        synchronized(this) {
            // Ciò che è cambiato mentre si mandava resta da mandare.
            mandate.forEachIndexed { i, v -> if (i !in riprova && coda[v.posto] == v) coda.remove(v.posto) }
            trattenuti = coda.values.map { it.ambito }.filterNot { Ambiti.spetta(it, attuale) }.toSet()
            salva()
        }
        r.oggetti("riprese").mapNotNull(Visione::da).forEach { ricevi(it.copy(quando = it.quando + scarto), attuale) }
        return true
    }

    /** Un altro dispositivo è andato più avanti: vale anche per la copia che c'è qui. */
    @Synchronized private fun ricevi(v: Visione, attuale: String) {
        val cosa = Cosa.da(v.chiave) ?: return
        // Keep the check and update serialized with annota; compare the current copy.
        if (coda.values.any { it.chiave == v.chiave }) return
        val qui = scarichi.di(cosa) ?: return
        // A copy downloaded in one profile does not follow what is watched in another.
        if (Ambiti.valido(qui.ambito) && qui.ambito != attuale) return
        // A date of here in the future comes from a wrong clock: it must not stop for ever what arrives from the PC.
        fun nota(s: Scaricato) = if (s.quando > ora() + 60) 0.0 else s.quando
        if (v.quando <= nota(qui) + 1) return
        scarichi.ricorda(cosa) {
            if (v.quando > nota(it) + 1) it.copy(posizione = v.pos, quando = v.quando, visto = v.finito) else it
        }
    }

    private fun salva() {
        val temporaneo = File(registro.path + ".nuovo")
        temporaneo.writeText(JSONArray(coda.values.map { it.registro() }).toString())
        if (!temporaneo.renameTo(registro)) { registro.writeText(temporaneo.readText()); temporaneo.delete() }
    }

    companion object {
        @Volatile private var unico: Visioni? = null
        fun di(contesto: Context): Visioni = unico ?: synchronized(this) { unico ?: Visioni(contesto.applicationContext, Scarichi.di(contesto)).also { unico = it } }
        internal fun nuovoPerProve(contesto: Context, scarichi: Scarichi) = Visioni(contesto.applicationContext, scarichi)
        /** Seconds since the phone was turned on, sleep included. A variable only for the tests. */
        internal var contatore: () -> Double = { android.os.SystemClock.elapsedRealtime() / 1000.0 }
        fun ora() = System.currentTimeMillis() / 1000.0
    }
}
