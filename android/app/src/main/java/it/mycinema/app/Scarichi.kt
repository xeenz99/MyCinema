package it.mycinema.app

import android.app.DownloadManager
import android.content.Context
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Un video tenuto sul telefono. [posizione] e [visto] sono gli ultimi conosciuti, di qui o di un altro dispositivo;
 * [quando] dice a che momento risalgono.
 */
data class Scaricato(
    val chiave: String, val titolo: String, val sotto: String, val poster: String?, val file: String, val lavoro: Long, val stato: Stato = Stato.IN_CODA,
    val byte: Long = 0, val totale: Long = 0, val durata: Double = 0.0, val posizione: Double = 0.0, val quando: Double = 0.0,
    val visto: Boolean = false, val automatico: Boolean = false, val cavo: Boolean = false, val segmenti: List<Segmento> = emptyList(),
    /** Copia adattata a uno schermo largo così (0: il file com'è), e a che punto è il PC nel prepararla. */ val largo: Int = 0, val frazione: Double = 0.0,
    /** The scope in which it was downloaded (see [Ambiti]): what is watched offline belongs there. */ val ambito: String = "",
    /** Quanti il PC ne prepara prima di questo. */ val prima: Int = 0,
    /** Si voleva la copia leggera, ma per questo video il PC non la fa. */ val comera: Boolean = false,
    /** Quale versione del file sul PC si sta prendendo: il pezzo già preso vale solo per quella. */ val firma: String = "",
    /** Perché è fermo o non è riuscito (vedi [Motivo]). */ val motivo: String = "",
) {
    enum class Stato { PREPARO, IN_CODA, IN_CORSO, IN_ATTESA_WIFI, PRONTO, FALLITO, IN_PAUSA }
    val cosa get() = Cosa.da(chiave)
    /** Ancora da finire: si può annullare. */
    val aperto get() = stato != Stato.PRONTO && stato != Stato.FALLITO
    /** Tocca al telefono: non è in pausa e il PC non lo sta ancora preparando. */
    val daPrendere get() = stato == Stato.IN_CODA || stato == Stato.IN_CORSO || stato == Stato.IN_ATTESA_WIFI
    val percentuale get() = if (stato == Stato.PREPARO) (frazione * 100).toInt().coerceIn(0, 99) else if (totale > 0) (byte * 100 / totale).toInt().coerceIn(0, 100) else 0

    fun json(): JSONObject = JSONObject().put("chiave", chiave).put("titolo", titolo).put("sotto", sotto).put("poster", poster ?: "").put("file", file)
        .put("lavoro", lavoro).put("stato", stato.name).put("byte", byte).put("totale", totale).put("durata", durata).put("posizione", posizione)
        .put("quando", quando).put("visto", visto).put("automatico", automatico).put("cavo", cavo).put("largo", largo).put("ambito", ambito).put("comera", comera)
        .put("firma", firma).put("motivo", motivo)
        .put("segmenti", JSONArray(segmenti.map { JSONObject().put("tipo", it.tipo).put("inizio", it.inizio).put("fine", it.fine) }))

    companion object {
        fun da(o: JSONObject): Scaricato? {
            if (Cosa.da(o.testo("chiave")) == null || o.testo("file").isEmpty()) return null
            return Scaricato(o.testo("chiave"), o.testo("titolo"), o.testo("sotto"), o.testoONull("poster"), o.testo("file"), o.optLong("lavoro", -1),
                runCatching { Stato.valueOf(o.testo("stato")) }.getOrDefault(Stato.FALLITO), o.optLong("byte"), o.optLong("totale"), o.optDouble("durata", 0.0),
                o.optDouble("posizione", 0.0), o.optDouble("quando", 0.0), o.optBoolean("visto"), o.optBoolean("automatico"), o.optBoolean("cavo"),
                o.oggetti("segmenti").map { Segmento(it.testo("tipo"), it.optDouble("inizio"), it.optDouble("fine")) }, o.optInt("largo"),
                ambito = o.testo("ambito").let { if (it.isEmpty() || Ambiti.valido(it)) it else Ambiti.AMBIGUO }, comera = o.optBoolean("comera"),
                firma = o.testo("firma"), motivo = o.testo("motivo"))
        }
    }
}

/** Come scaricare: grande quanto lo schermo adesso, quanto il pannello può al massimo, oppure il file com'è. */
enum class Qualita { ADATTA, MASSIMA, ORIGINALE }
/** Una voce della scelta: [largo] 0 è l'originale. */
data class Taglia(val qualita: Qualita, val largo: Int, val byte: Long)
/** Il video da scaricare e le sue taglie: si sceglie vedendo quanto pesano. */
class SceltaTaglia(val cosa: Cosa, val titolo: String, val sotto: String, val poster: String?, val taglie: List<Taglia>)

enum class EliminaVisti { MAI, AUTOMATICI, TUTTI }

/** Le regole degli scaricamenti, senza Android. */
object RegoleScarichi {
    /** Come sul PC: dai titoli di coda se si conoscono, altrimenti il 90% ma non prima degli ultimi 10 minuti. */
    fun finito(posizione: Double, durata: Double, segmenti: List<Segmento> = emptyList()) =
        durata > 0 && posizione >= maxOf(durata * .9, segmenti.filter { it.tipo == "coda" && it.inizio > durata / 2 }.minOfOrNull { it.inizio } ?: (durata - 600))

    /** Le copie adattate sono HEVC a 10 bit: chi non le legge scarica l'originale. */
    val sannoHevc10: Boolean by lazy {
        runCatching { android.media.MediaCodecList(android.media.MediaCodecList.REGULAR_CODECS).codecInfos.any { c -> !c.isEncoder && c.supportedTypes.any { it.equals("video/hevc", true) } &&
            c.getCapabilitiesForType("video/hevc").profileLevels.any { it.profile == android.media.MediaCodecInfo.CodecProfileLevel.HEVCProfileMain10 || it.profile >= android.media.MediaCodecInfo.CodecProfileLevel.HEVCProfileMain10HDR10 } } }.getOrDefault(false)
    }

    /** Le taglie tra cui scegliere; una sola quando il file va già bene. [adesso] e [massimo]: ciò che dice il PC per le due misure dello schermo. */
    fun taglie(byte: Long, adesso: Pair<Int, JSONObject?>, massimo: Pair<Int, JSONObject?>): List<Taglia> = buildList {
        adesso.second?.let { add(Taglia(Qualita.ADATTA, adesso.first, it.optLong("byte"))) }
        massimo.second?.let { if (it.optInt("larghezza") > (adesso.second?.optInt("larghezza") ?: 0) * 1.1) add(Taglia(Qualita.MASSIMA, massimo.first, it.optLong("byte"))) }
        add(Taglia(Qualita.ORIGINALE, 0, byte))
    }

    /** Da dove si è arrivati alla fine della stagione aperta; vuoto se il prossimo da vedere è in un'altra stagione. */
    fun daQui(serie: SchedaSerie, stagione: Stagione): List<Episodio> {
        val d = serie.daVedere ?: return emptyList()
        val da = stagione.episodi.indexOfFirst { it.st == d.stFile && it.ep == d.epFile }
        return if (da < 0) emptyList() else stagione.episodi.drop(da).filter { it.hai && !it.arrivo }
    }

    /** I video già visti da togliere dal telefono. Quelli scelti a mano aspettano mezza giornata: il finale si può voler rivedere. */
    fun visti(presenti: List<Scaricato>, scelta: EliminaVisti, adesso: Double, inAttesa: Set<String> = emptySet()): List<Scaricato> = presenti.filter { s ->
        s.visto && s.stato == Scaricato.Stato.PRONTO && s.chiave !in inAttesa && when (scelta) {
            EliminaVisti.MAI -> false; EliminaVisti.AUTOMATICI -> s.automatico; EliminaVisti.TUTTI -> s.automatico || adesso - s.quando > 12 * 3600 }
    }

    /**
     * Per una serie seguita: gli episodi da avere pronti dopo quello che si sta guardando, e quelli già visti da togliere.
     * Si toglie solo ciò che l'app ha scaricato da sola e che il PC sa già visto.
     */
    fun prossimi(serie: SchedaSerie, quanti: Int, presenti: List<Scaricato>,
                 inAttesa: Set<String> = emptySet(), elimina: EliminaVisti = EliminaVisti.AUTOMATICI, rifiutati: Set<String> = emptySet(), riprova: Set<String> = emptySet()): Pair<List<Episodio>, List<Scaricato>> {
        val miei = presenti.filter { (it.cosa as? Cosa.Episodio)?.serie == serie.base.id }
        val inOrdine = serie.stagioni.filter { it.n > 0 }.flatMap { it.episodi }
        val visti = inOrdine.filter { it.visto }.map { it.st to it.ep }.toSet()
        val daQui = serie.daVedere?.let { d -> inOrdine.indexOfFirst { it.st == d.stFile && it.ep == d.epFile } } ?: -1
        val voluti = if (daQui < 0) emptyList() else inOrdine.drop(daQui).filter { it.hai && !it.visto }.take(quanti)
        val gia = miei.map { it.chiave }.toSet() - riprova
        val togli = miei.filter { m -> val c = m.cosa as Cosa.Episodio; elimina != EliminaVisti.MAI && m.automatico && m.chiave !in inAttesa && ((c.st to c.ep) in visti || m.visto) }
        return voluti.filter { Cosa.Episodio(serie.base.id, it.st, it.ep).chiave.let { c -> c !in gia && c !in rifiutati } } to togli
    }
}

/** I video sul telefono. Li scarica [Motore], anche ad app chiusa, e riprende da solo dopo un'interruzione. */
class Scarichi private constructor(private val contesto: Context) {
    private val registro = File(contesto.filesDir, "scaricati.json")
    private val cartella: File get() = File(contesto.getExternalFilesDir(null) ?: contesto.filesDir, "video").apply { mkdirs() }
    private val servizio get() = contesto.getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager
    private val prefs = contesto.getSharedPreferences(Preferenze.FILE, Context.MODE_PRIVATE)

    var elenco by mutableStateOf(raccogli(leggi())); private set
    /** Byte al secondo di quello che sta scaricando; 0 se non si sa. */
    var velocita by mutableStateOf(0L); private set
    internal var pcOra: Pc? = null
    val motore = Motore(contesto, this) { pcOra ?: prefs.getString(Preferenze.INDIRIZZO, null)?.let { a -> runCatching { Pc(a, "scarichi") }.getOrNull() } }
    /** Serie di cui tenere pronti i prossimi episodi: id → quanti. */
    var seguite by mutableStateOf(leggiSeguite()); private set
    /** Cancellati a mano: «tieni pronti i prossimi» non li riscarica. */
    var rifiutati: Set<String>
        get() = prefs.getStringSet("scarica_rifiutati", null)?.toSet().orEmpty()
        private set(v) { prefs.edit().putStringSet("scarica_rifiutati", v).apply() }
    var soloWifi: Boolean
        get() = prefs.getBoolean("scarica_solo_wifi", true)
        set(v) { prefs.edit().putBoolean("scarica_solo_wifi", v).apply() }

    /** L'ultima scelta fatta: vale per la stagione intera e per gli episodi che si scaricano da soli. */
    var qualita: Qualita
        get() = runCatching { Qualita.valueOf(prefs.getString("scarica_qualita", "")!!) }.getOrDefault(Qualita.ADATTA)
        set(v) { prefs.edit().putString("scarica_qualita", v.name).apply() }
    var eliminaVisti: EliminaVisti
        get() = runCatching { EliminaVisti.valueOf(prefs.getString("elimina_visti", "")!!) }.getOrDefault(EliminaVisti.AUTOMATICI)
        set(v) { prefs.edit().putString("elimina_visti", v.name).apply() }
    /** Quanto spazio possono prendere i video, in GB; 0 = nessun limite. */
    var limiteGb: Int
        get() = prefs.getInt("scarica_limite_gb", 0)
        set(v) { prefs.edit().putInt("scarica_limite_gb", v).apply() }
    val occupati: Long get() = elenco.sumOf { if (it.stato == Scaricato.Stato.PRONTO) it.totale else maxOf(it.byte, it.totale) }
    val pieno: Boolean get() = limiteGb > 0 && occupati >= limiteGb * 1_000_000_000L

    /** La rete di adesso non va bene per scaricare: si aspetta il Wi-Fi. */
    val aspettaWifi: Boolean
        get() = soloWifi && pcOra?.let { ReteCasa.stato(java.net.URL(it.origine).host) } == ReteCasa.Stato.A_CONSUMO

    fun di(cosa: Cosa) = elenco.firstOrNull { it.chiave == cosa.chiave }
    fun file(s: Scaricato) = File(cartella, s.file)
    /** Il pezzo già preso: diventa il video solo quando è intero. */
    fun parte(s: Scaricato) = File(cartella, s.file + ".parte")
    /** Il video pronto e davvero presente. */
    fun pronto(cosa: Cosa) = di(cosa)?.takeIf { it.stato == Scaricato.Stato.PRONTO && file(it).isFile }
    fun spazioLibero(): Long = cartella.usableSpace

    fun scarica(pc: Pc, cosa: Cosa, titolo: String, sotto: String, poster: String?, automatico: Boolean = false, cavo: String? = null, largo: Int = 0, ambito: String = "", comera: Boolean = false) {
        val prima = di(cosa)
        if (prima != null && prima.stato != Scaricato.Stato.FALLITO) return
        if (prima != null && prima.largo == largo && prima.file != IN_PREPARAZIONE) return riprova(pc, prima.chiave)   // stessa copia: vale il pezzo già preso
        if (prima != null) togli(prima.chiave)
        if (cosa.chiave in rifiutati) rifiutati = rifiutati - cosa.chiave
        val nome = nomeFile(cosa)
        val s = Scaricato(cosa.chiave, titolo, sotto, poster, nome, -1, automatico = automatico, cavo = cavo != null, largo = largo, ambito = ambito, comera = comera)
        file(s).delete(); parte(s).delete()
        cambia(elenco + s)
        parti(pc)
    }

    /** C'è qualcosa da prendere: si comincia, se non si sta già lavorando. */
    fun parti(pc: Pc? = null) {
        if (pc != null) pcOra = pc
        if (elenco.none { it.daPrendere || it.stato == Scaricato.Stato.PREPARO }) return
        val ora = pcOra?.let { ReteCasa.stato(java.net.URL(it.origine).host) } ?: ReteCasa.Stato.LIBERA
        rete(ora)
        if (motore.puo(ora)) ServizioScarichi.avvia(contesto) else if (!motore.attivo && !Avvisi.scarichiProgrammati(contesto)) Avvisi.riprendiScarichi(contesto)
    }

    /** La copia adattata: la prepara il PC, che può metterci anche un'ora; poi si scarica da sola, anche ad app chiusa. */
    suspend fun prepara(pc: Pc, cosa: Cosa, titolo: String, sotto: String, poster: String?, largo: Int, byte: Long, automatico: Boolean = false, ambito: String = "") {
        val prima = di(cosa)
        if (prima != null && prima.stato != Scaricato.Stato.FALLITO) return
        pc.preparaScarico(cosa, largo)   // se il PC non risponde si ferma qui, con il suo errore
        if (prima != null) togli(prima.chiave)
        if (cosa.chiave in rifiutati) rifiutati = rifiutati - cosa.chiave
        cambia(elenco + Scaricato(cosa.chiave, titolo, sotto, poster, IN_PREPARAZIONE, -1, Scaricato.Stato.PREPARO, totale = byte, automatico = automatico, largo = largo, ambito = ambito))
        Avvisi.guardaPreparati(contesto, 60)
        parti(pc)
    }

    /** Chiede al PC a che punto sono le copie in preparazione e scarica quelle pronte. Ritorna fra quanti secondi richiedere; null se non ne restano. */
    suspend fun avanzaPreparati(pc: Pc): Long? {
        var attesa: Long? = null
        for (s in elenco.filter { it.stato == Scaricato.Stato.PREPARO }) {
            val cosa = s.cosa ?: continue
            val o = try { pc.statoScarico(cosa, adatto = s.largo) } catch (e: kotlinx.coroutines.CancellationException) { throw e } catch (e: RispostaInattesa) { null } catch (e: Exception) { return 300L }   // PC spento: più tardi
            if (elenco.none { it.chiave == s.chiave && it.stato == Scaricato.Stato.PREPARO }) continue   // tolto intanto
            when (o?.testo("stato")) {
                "pronto" -> { val nome = nomeFile(cosa); File(cartella, nome).delete(); File(cartella, "$nome.parte").delete()
                    muta(s.chiave) { it.copy(stato = Scaricato.Stato.IN_CODA, file = nome, frazione = 0.0, prima = 0) }
                    parti(pc) }
                "nuovo" -> { try { pc.preparaScarico(cosa, s.largo) } catch (e: kotlinx.coroutines.CancellationException) { throw e } catch (e: Exception) { return 300L }; attesa = minOf(attesa ?: 60L, 60L) }   // il PC è stato riavviato: da capo
                "coda", "preparo" -> { val f = o.optDouble("frazione", 0.0)
                    val passati = Visioni.ora() - (inizi.getOrPut(s.chiave) { Visioni.ora() to f }.first); val fatti = f - inizi.getValue(s.chiave).second
                    val manca = if (fatti > .01) (passati * (1 - f) / fatti).toLong() else 120L
                    attesa = minOf(attesa ?: Long.MAX_VALUE, manca.coerceIn(30L, 240L))
                    val prima = o.optInt("prima")
                    if (f != s.frazione || prima != s.prima) cambia(elenco.map { if (it.chiave == s.chiave) it.copy(frazione = f, prima = prima) else it }) }
                else -> cambia(elenco.map { if (it.chiave == s.chiave) it.copy(stato = Scaricato.Stato.FALLITO, motivo = Motivo.PREPARO) else it })
            }
        }
        return attesa
    }
    private val inizi = HashMap<String, Pair<Double, Double>>()

    private fun nomeFile(cosa: Cosa) = cosa.chiave.replace(Regex("[^A-Za-z0-9]+"), "_").take(80) + "_" + Integer.toHexString(cosa.chiave.hashCode()) + ".video"

    /** Cavo appena collegato: tutto ciò che manca passa da lì, riprendendo da dov'era. */
    fun suCavo(pc: Pc, cavo: String) {
        val quali = elenco.filter { !it.cavo && it.stato != Scaricato.Stato.PRONTO && it.stato != Scaricato.Stato.PREPARO }.map { it.chiave }.toSet()
        if (quali.isEmpty()) return
        cambia(elenco.map { if (it.chiave !in quali) it else it.copy(cavo = true, motivo = "", stato = if (it.stato == Scaricato.Stato.IN_PAUSA) it.stato else Scaricato.Stato.IN_CODA) })
        quali.forEach { motore.dimentica(it); motore.lascia(it) }
        parti(pc)
    }

    /** Cavo staccato a metà: si continua dalla rete di casa. */
    fun senzaCavo(pc: Pc) { elenco.filter { it.cavo && it.stato != Scaricato.Stato.PRONTO }.forEach { senzaCavo(it.chiave) }; parti(pc) }
    internal fun senzaCavo(chiave: String) {
        muta(chiave) { it.copy(cavo = false, stato = if (it.stato == Scaricato.Stato.IN_CORSO) Scaricato.Stato.IN_CODA else it.stato) }
        motore.dimentica(chiave); motore.lascia(chiave)
    }

    // ---------------------------------------------------------------- pausa e precedenza
    fun pausa(chiave: String) {
        muta(chiave) { if (it.aperto) it.copy(stato = Scaricato.Stato.IN_PAUSA, motivo = "") else it }
        motore.lascia(chiave)
    }
    fun pausaTutti() = elenco.filter { it.aperto }.forEach { pausa(it.chiave) }
    fun riprendi(pc: Pc?, chiave: String) {
        // Messo in pausa mentre il PC lo preparava: si torna a chiedergli a che punto è.
        muta(chiave) { if (it.stato == Scaricato.Stato.IN_PAUSA) it.copy(stato = if (it.file == IN_PREPARAZIONE) Scaricato.Stato.PREPARO else Scaricato.Stato.IN_CODA) else it }
        motore.dimentica(chiave)
        parti(pc)
    }
    fun riprendiTutti(pc: Pc?) = elenco.filter { it.stato == Scaricato.Stato.IN_PAUSA }.forEach { riprendi(pc, it.chiave) }

    /** Di nuovo, tenendo il pezzo già preso: sul PC non si riparte da capo. */
    fun riprova(pc: Pc?, chiave: String) {
        muta(chiave) { if (it.stato == Scaricato.Stato.FALLITO) it.copy(stato = if (it.file == IN_PREPARAZIONE) Scaricato.Stato.PREPARO else Scaricato.Stato.IN_CODA, motivo = "") else it }
        motore.dimentica(chiave)
        parti(pc)
    }

    /** Questo prima degli altri: quello che stava scaricando si ferma dov'è e riprende dopo. */
    fun primaQuesto(pc: Pc?, chiave: String) {
        val s = elenco.firstOrNull { it.chiave == chiave && it.aperto } ?: return
        val senza = elenco - s
        val dove = senza.indexOfFirst { it.aperto }.let { if (it < 0) senza.size else it }
        cambia(senza.toMutableList().apply { add(dove, s) })
        riprendi(pc, chiave)
        if (elenco.any { it.chiave == chiave && it.daPrendere }) elenco.filter { it.chiave != chiave && it.stato == Scaricato.Stato.IN_CORSO }.forEach { rimettiInCoda(it.chiave); motore.lascia(it.chiave) }
        parti(pc)
    }

    // ---------------------------------------------------------------- ciò che racconta il motore
    internal fun inCorso(chiave: String) = muta(chiave) { if (it.daPrendere) it.copy(stato = Scaricato.Stato.IN_CORSO, motivo = "") else it }
    internal fun misura(v: Long) { if (v != velocita) velocita = v }
    internal fun avanti(chiave: String, byte: Long, totale: Long, firma: String, v: Long) {
        val s = elenco.firstOrNull { it.chiave == chiave && it.stato == Scaricato.Stato.IN_CORSO } ?: return
        val nuovo = s.copy(byte = byte, totale = totale, firma = firma)
        misura(v)
        // I byte li sa il file: nel registro si scrive solo quando cambia qualcos'altro.
        if (s.firma != firma || s.totale != totale) muta(chiave) { nuovo } else elenco = elenco.map { if (it === s) nuovo else it }
    }
    internal fun rimettiInCoda(chiave: String, motivo: String = "") { misura(0); muta(chiave) { if (it.stato == Scaricato.Stato.IN_CORSO) it.copy(stato = Scaricato.Stato.IN_CODA, motivo = motivo, byte = parte(it).length()) else it } }
    internal fun fallito(chiave: String, motivo: String) { misura(0); muta(chiave) { if (it.daPrendere) it.copy(stato = Scaricato.Stato.FALLITO, motivo = motivo, byte = parte(it).length()) else it } }
    internal fun finito(chiave: String, totale: Long) {
        val s = elenco.firstOrNull { it.chiave == chiave } ?: return
        file(s).delete()
        // Un file più corto del previsto non è pronto.
        val intero = parte(s).length() == totale && parte(s).renameTo(file(s))
        muta(chiave) { it.copy(stato = if (intero) Scaricato.Stato.PRONTO else Scaricato.Stato.FALLITO, byte = if (intero) totale else 0, totale = totale, motivo = if (intero) "" else Motivo.ALTRO) }
    }
    /** Può partire da questa rete? */
    internal fun strada(s: Scaricato, rete: ReteCasa.Stato) = s.cavo || rete == ReteCasa.Stato.LIBERA || rete == ReteCasa.Stato.A_CONSUMO && !soloWifi
    internal fun rete(rete: ReteCasa.Stato) {
        val wifi = soloWifi && rete == ReteCasa.Stato.A_CONSUMO
        val dopo = elenco.map { s -> when {
            s.stato == Scaricato.Stato.IN_CODA && wifi && !s.cavo -> s.copy(stato = Scaricato.Stato.IN_ATTESA_WIFI)
            s.stato == Scaricato.Stato.IN_ATTESA_WIFI && (!wifi || s.cavo) -> s.copy(stato = Scaricato.Stato.IN_CODA)
            else -> s } }
        if (dopo != elenco) cambia(dopo)
    }

    /** Gli episodi «sempre pronti» non riusciti: si ritenta da soli, al massimo una volta all'ora. */
    fun daRiprovare(adesso: Double = Visioni.ora()): Set<String> = elenco.filter { it.automatico && it.stato == Scaricato.Stato.FALLITO && adesso - (provati[it.chiave] ?: 0.0) > 3600 }.map { it.chiave }.toSet()
    fun provato(cosa: Cosa) { provati[cosa.chiave] = Visioni.ora() }
    private val provati = HashMap<String, Double>()

    fun togli(chiave: String) {
        val s = elenco.firstOrNull { it.chiave == chiave } ?: return
        if (s.lavoro >= 0) runCatching { servizio.remove(s.lavoro) }   // ferma e cancella anche il pezzo già scaricato
        cambia(elenco - s)
        motore.lascia(chiave); motore.dimentica(chiave)
        file(s).delete(); parte(s).delete()
    }

    /** Lo cancella chi guarda, non una regola: resta cancellato. */
    fun cancella(s: Scaricato) {
        if ((s.cosa as? Cosa.Episodio)?.serie in seguite) rifiutati = rifiutati + s.chiave
        togli(s.chiave)
    }

    fun segui(serie: String, quanti: Int) {
        rifiutati = rifiutati.filterTo(HashSet()) { !it.startsWith("serie/$serie/") }   // scelto di nuovo: si riparte da capo
        seguite = if (quanti > 0) seguite + (serie to quanti) else seguite - serie
        prefs.edit().putString("serie_pronte", JSONObject(seguite as Map<*, *>).toString()).apply()
    }

    fun ricorda(cosa: Cosa, cambiaVoce: (Scaricato) -> Scaricato) {
        if (di(cosa) != null) cambia(elenco.map { if (it.chiave == cosa.chiave) cambiaVoce(it) else it })
    }

    /** Fino alla versione 2.0.0-beta.1 scaricava Android: ciò che ha finito resta, ciò che era a metà passa al motore e riparte. */
    private fun raccogli(voci: List<Scaricato>): List<Scaricato> = voci.map { s ->
        if (s.stato == Scaricato.Stato.PRONTO || s.stato == Scaricato.Stato.PREPARO) return@map s
        if (s.lavoro < 0) return@map s.copy(byte = parte(s).length(), stato = if (s.stato == Scaricato.Stato.IN_CORSO) Scaricato.Stato.IN_CODA else s.stato)
        if (s.stato == Scaricato.Stato.FALLITO) { runCatching { servizio.remove(s.lavoro) }; return@map s.copy(lavoro = -1, byte = 0) }
        val finito = runCatching { servizio.query(DownloadManager.Query().setFilterById(s.lavoro))?.use { c ->
            if (!c.moveToFirst() || c.getInt(c.getColumnIndexOrThrow(DownloadManager.COLUMN_STATUS)) != DownloadManager.STATUS_SUCCESSFUL) null
            else c.getLong(c.getColumnIndexOrThrow(DownloadManager.COLUMN_TOTAL_SIZE_BYTES)) } }.getOrNull()
        if (finito != null && finito > 0 && file(s).length() == finito) return@map s.copy(stato = Scaricato.Stato.PRONTO, byte = finito, totale = finito)
        runCatching { servizio.remove(s.lavoro) }
        s.copy(lavoro = -1, stato = Scaricato.Stato.IN_CODA, byte = 0)
    }

    private fun muta(chiave: String, come: (Scaricato) -> Scaricato) {
        val dopo = elenco.map { if (it.chiave == chiave) come(it) else it }
        if (dopo != elenco) cambia(dopo)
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
        private const val IN_PREPARAZIONE = "in-preparazione"
        @Volatile private var unico: Scarichi? = null
        fun di(contesto: Context): Scarichi = unico ?: synchronized(this) { unico ?: Scarichi(contesto.applicationContext).also { unico = it } }
        internal fun nuovoPerProve(contesto: Context) = Scarichi(contesto.applicationContext)
    }
}
