package it.mycinema.app

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.graphics.Color
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.WindowInsetsSides
import androidx.compose.foundation.layout.only
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.SnackbarDuration
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.SnackbarResult
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import coil.compose.LocalImageLoader
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.drop
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject

/** Stato di una lettura dal PC. Con [Pronto.vecchio] si mostrano i dati di prima perché il PC non risponde. */
sealed interface Lettura<out T> {
    data object InCorso : Lettura<Nothing>
    data object Assente : Lettura<Nothing>
    data object ServePin : Lettura<Nothing>
    data class Errore(val messaggio: String) : Lettura<Nothing>
    data class Pronto<T>(val dati: T, val vecchio: Boolean = false) : Lettura<T>
}

/** Un errore passeggero non deve cancellare quello che si sta guardando. */
fun <T> dopoErrore(prima: Lettura<T>, errore: Throwable): Lettura<T> = when {
    errore is PinRichiesto -> Lettura.ServePin
    prima is Lettura.Pronto -> prima.copy(vecchio = true)
    errore is PcAssente -> Lettura.Assente
    else -> Lettura.Errore(errore.message.orEmpty())
}

/** MyCinema per Android: tutte le schermate, tranne il video che sta in PlayerActivity. */
class AppActivity : ComponentActivity() {
    private val prefs by lazy { getSharedPreferences(Preferenze.FILE, MODE_PRIVATE) }
    private val scarichi by lazy { Scarichi.di(this) }
    private val visioni by lazy { Visioni.di(this) }
    private val ambito = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)

    private var pc by mutableStateOf<Pc?>(null)
    private var chiediIndirizzo by mutableStateOf(false)
    private var home by mutableStateOf<Lettura<EsitoHome>>(Lettura.InCorso)
    private var scopri by mutableStateOf<Scopri?>(null)
    private var tab by mutableStateOf(Scheda.HOME)
    /** Schermate aperte una sopra l'altra: «film/<id>», «serie/<id>», «calendario»… */
    private val pila = mutableStateListOf<String>()
    private val pagine = mutableStateMapOf<String, Lettura<Any>>()
    private val extra = mutableStateMapOf<String, Extra>()
    /** Segni messi qui e non ancora confermati dal PC. */
    private val segni = mutableStateMapOf<String, Boolean>()
    private val daConfermare = LinkedHashSet<String>()   // finiti nel player: visti da subito, finché lo dice anche il PC
    private var notificheNuove by mutableIntStateOf(0)
    private var sveglio by mutableStateOf(false)
    private var ritorni by mutableIntStateOf(0)
    private var risultati by mutableStateOf<Ricerca?>(null)
    private var ricercaInCorso by mutableStateOf(false)
    private var ricerca: Job? = null
    private var guardaSu by mutableStateOf<Cosa?>(null)
    /** Il file di cui si sta dicendo che cos'è, e gli altri episodi con lo stesso nome. */
    private var cheCose by mutableStateOf<Pair<JSONObject, List<JSONObject>>?>(null)
    private var preferenze by mutableIntStateOf(0)
    private var cavo by mutableStateOf<String?>(null)
    /** Che cosa scaricare di una serie: si sceglie dopo aver toccato la freccia. */
    private var sceltaScarico by mutableStateOf<SceltaScarico?>(null)
    /** Adattato allo schermo o originale: si sceglie vedendo quanto pesano. */
    private var daFermare by mutableStateOf<Scaricato?>(null)
    /** La stagione che si sta mettendo in fila: «annulla tutti» ferma anche quella. */
    private var inFila: Job? = null
    /** Cresce a ogni «annulla tutti»: chi stava aggiungendo episodi smette. */
    private var annullati = 0
    private var sceltaTaglia by mutableStateOf<SceltaTaglia?>(null)
    /** Gli altri telefoni di casa (codice e nome) e quelli su cui scaricare la stessa cosa. */
    private var altri by mutableStateOf<List<Pair<String, String>>>(emptyList())
    private var ancheSu by mutableStateOf<Set<String>>(emptySet())
    /** «spegni» o «sospendi»: si chiede prima; con i motivi se il PC è occupato, con [true] se il minuto è già partito. */
    private var arresto by mutableStateOf<Arresto?>(null)
    /** L'app nuova che il PC può dare; null se questa è già a posto. */
    private var appNuova by mutableStateOf<AppNuova?>(null)
    private var aggiornando: Job? = null
    private val avvisi = SnackbarHostState()
    private var inSospeso: (() -> Unit)? = null
    private var fermataDa = 0L
    private var visibile = false

    override fun attachBaseContext(base: Context) = super.attachBaseContext(conLingua(base))

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge(SystemBarStyle.dark(android.graphics.Color.TRANSPARENT), SystemBarStyle.dark(android.graphics.Color.TRANSPARENT))
        savedInstanceState?.getStringArrayList("pila")?.let { pila.addAll(it) }
        savedInstanceState?.getString("tab")?.let { t -> tab = Scheda.entries.firstOrNull { it.name == t } ?: Scheda.HOME }
        if (savedInstanceState == null) { sveglia(); apriAvviso(intent) }
        setContent { Tema { App() } }
    }

    override fun onNewIntent(intent: Intent) { super.onNewIntent(intent); apriAvviso(intent) }

    /** Toccato un avviso: si apre la sua pagina. */
    private fun apriAvviso(i: Intent) { i.getStringExtra(Avvisi.PAGINA)?.let { vai(Avvisi.destinazione(it)) } }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        outState.putStringArrayList("pila", ArrayList(pila))
        outState.putString("tab", tab.name)
    }

    override fun onStart() {
        super.onStart()
        visibile = true
        segnaFinite()
        val indirizzo = prefs.getString(Preferenze.INDIRIZZO, null)
        if (indirizzo != pc?.indirizzo) collega(indirizzo) else if (pc != null) rileggi()
        if (fermataDa > 0 && System.currentTimeMillis() - fermataDa > 5 * 60_000) sveglia()
        fermataDa = 0
        ritorni++
        runCatching { getSystemService(android.net.ConnectivityManager::class.java).registerDefaultNetworkCallback(rete) }
        scarichi.motore.dimentica()   // chi apre l'app non aspetta il prossimo tentativo
        ambito.launch { while (visibile) { scarichi.parti(pc); delay(5000) } }   // riprende ciò che era rimasto; se sta già lavorando non cambia niente
        ambito.launch { while (visibile) { seguiCavo(); delay(5000) } }
        ambito.launch { while (visibile) { pc?.let { scarichi.avanzaPreparati(it) }; delay(5000) } }
    }

    override fun onStop() {
        visibile = false
        runCatching { getSystemService(android.net.ConnectivityManager::class.java).unregisterNetworkCallback(rete) }
        inSospeso?.invoke()   // uscendo, ciò che è stato segnato vale
        fermataDa = System.currentTimeMillis()
        super.onStop()
    }

    override fun onDestroy() {
        ambito.cancel()
        super.onDestroy()
    }

    private fun sveglia() = Sveglia.invia(prefs.getString("mac", null), prefs.getString(Preferenze.INDIRIZZO, "") ?: "")
    private fun avviso(testo: String) { ambito.launch { avvisi.currentSnackbarData?.dismiss(); avvisi.showSnackbar(testo) } }

    // ------------------------------------------------------------ letture
    private fun collega(indirizzo: String?) {
        pc = indirizzo?.let { runCatching { Pc(it, versioneApp()) }.getOrNull() }
        home = Lettura.InCorso
        appNuova = null
        scopri = null
        risultati = null
        pagine.clear(); extra.clear(); segni.clear()
        if (pc != null) rileggi()
    }

    private suspend fun <T> leggi(prima: Lettura<T>, fai: suspend () -> T): Lettura<T> =
        try { Lettura.Pronto(fai()) } catch (e: CancellationException) { throw e } catch (e: Exception) { dopoErrore(prima, e) }

    private fun segnaFinite() = visioni.prendiFinite().forEach { segni[it] = true; daConfermare.add(it) }

    /** La rete è tornata con l'app aperta: ciò che si è guardato senza rete va subito al PC, e la pagina si riapre da sola. */
    private val rete = object : android.net.ConnectivityManager.NetworkCallback() {
        override fun onAvailable(network: android.net.Network) { ambito.launch { delay(1500); if (visibile && daRiprendere()) rileggi() } }
    }
    private fun daRiprendere() = visioni.inAttesa().isNotEmpty() || home is Lettura.Assente || (home as? Lettura.Pronto)?.vecchio == true

    private fun rileggi() {
        val p = pc ?: return
        ambito.launch {
            val finite = daConfermare.toList()
            val detto = visioni.sincronizza(p)   // prima i punti visti qui, così le pagine tornano già giuste
            launch { leggiHome(p) }
            pila.lastOrNull()?.let { leggiPagina(p, it) }
            if (detto && p === pc) {
                val ancoraInAttesa = visioni.inAttesa().map { it.chiave }.toSet()
                finite.filterNot { it in ancoraInAttesa }.forEach { segni.remove(it); daConfermare.remove(it) }
            }
        }
    }

    private suspend fun leggiHome(p: Pc) {
        while (true) {
            val esito = leggi(home) { p.home() }
            if (p !== pc) return
            home = esito
            if ((esito as? Lettura.Pronto)?.dati !is EsitoHome.InLettura) break
            delay(2000)
        }
        if ((home as? Lettura.Pronto)?.vecchio != false) return
        chiestiQui(p)
        preparaEpisodi(p)
        diciLingua(p)
        runCatching { p.pagina("notifiche").oggetti("voci") }.getOrNull()?.let { voci ->
            notificheNuove = voci.count { !it.optBoolean("letta") }
            Avvisi.visti(this, voci.maxOfOrNull { it.optLong("id") } ?: 0)
        }
        permessoAvvisi()
        cercaAppNuova(p)
        if (prefs.getString("mac", null) == null) runCatching { p.mac() }.getOrNull()?.let { prefs.edit().putString("mac", it).apply() }
        // Le righe che dipendono da internet arrivano dopo.
        repeat(20) {
            val s = runCatching { p.scopri() }.getOrNull() ?: return
            if (p !== pc) return
            scopri = s
            if (!s.attesa) return
            delay(3000)
        }
    }

    /** Il PC è già aggiornato e l'app no: lo si dice una volta sola per versione, poi resta la riga nelle Impostazioni. */
    private fun cercaAppNuova(p: Pc) = ambito.launch {
        val n = runCatching { p.appNuova() }.getOrNull()
        if (p !== pc) return@launch
        appNuova = n
        if (n == null) { if (aggiornando?.isActive != true) withContext(Dispatchers.IO) { AggiornaApp.file(this@AppActivity).delete() }; return@launch }
        if (!visibile || prefs.getString("app_proposta", null) == n.versione) return@launch
        prefs.edit().putString("app_proposta", n.versione).apply()
        if (avvisi.showSnackbar(getString(R.string.app_update_ready), getString(R.string.app_update_action), duration = SnackbarDuration.Long) == SnackbarResult.ActionPerformed) aggiornaApp()
    }

    /** Installare chiude l'app: non si comincia con un video aperto o uno scaricamento che sta andando. */
    private fun occupata() = PlayerActivity.aperti > 0 || scarichi.elenco.any { it.stato == Scaricato.Stato.IN_CORSO }

    private fun aggiornaApp() {
        val p = pc ?: return
        val n = appNuova ?: return
        if (aggiornando?.isActive == true) return
        if (occupata()) return avviso(getString(R.string.app_update_busy))
        aggiornando = ambito.launch {
            avviso(getString(R.string.app_update_loading))
            val file = AggiornaApp.file(this@AppActivity)
            val pronta = try {
                p.scaricaApp(n, file) && withContext(Dispatchers.IO) { AggiornaApp.controlla(this@AppActivity, file, n) }.let { no -> if (no != null) { Registro.scrivi("app nuova: $no"); file.delete() }; no == null }
            } catch (e: CancellationException) { throw e } catch (e: Exception) { Registro.scrivi("app nuova: " + e.javaClass.simpleName); false }
            when {
                !pronta -> avviso(getString(R.string.app_update_failed))
                !visibile -> Unit   // nel frattempo è uscito: la riga nelle Impostazioni resta
                occupata() -> avviso(getString(R.string.app_update_busy))
                runCatching { AggiornaApp.installa(this@AppActivity, file) }.isFailure -> avviso(getString(R.string.app_update_failed))
            }
        }
    }

    /** Android 13 chiede il permesso: una volta sola, quando il PC è già collegato e si capisce a che serve. */
    private fun permessoAvvisi() {
        Avvisi.programma(this)
        if (android.os.Build.VERSION.SDK_INT < 33 || !Avvisi.accesi(this) || !visibile || prefs.getBoolean("avvisi_chiesto", false)) return
        prefs.edit().putBoolean("avvisi_chiesto", true).apply()
        val permesso = android.Manifest.permission.POST_NOTIFICATIONS
        if (checkSelfPermission(permesso) != android.content.pm.PackageManager.PERMISSION_GRANTED) requestPermissions(arrayOf(permesso), 1)
    }

    /** Con qualcosa da scaricare si guarda se c'è il cavo; se è stato staccato si torna alla rete. */
    private suspend fun seguiCavo() {
        val p = pc ?: return
        val aperti = scarichi.elenco.filter { it.stato != Scaricato.Stato.PRONTO && it.stato != Scaricato.Stato.PREPARO }
        if (aperti.isEmpty()) { cavo = null; return }
        val ora = withContext(Dispatchers.IO) { Cavo.cerca(p) }
        val staccato = ora == null && cavo == null   // due volte di seguito: un istante di silenzio non conta
        cavo = ora
        if (ora != null) scarichi.suCavo(p, ora) else if (staccato) scarichi.senzaCavo(p)
    }

    /** La lingua di questo telefono vale anche per i testi che scrive il PC; quella del PC non cambia. */
    private suspend fun diciLingua(p: Pc) {
        val l = if (resources.configuration.locales[0].language == "it") "it" else "en"
        if (prefs.getString("lingua_detta", null) == l) return
        if (runCatching { p.fai("imposta", JSONObject().put("chiave", "lingua").put("valore", l)).optBoolean("ok") }.getOrDefault(false)) prefs.edit().putString("lingua_detta", l).apply()
    }

    /** Ciò che un altro telefono ha chiesto di scaricare anche qui. */
    private suspend fun chiestiQui(p: Pc) {
        val io = Ascolto.identificativo(this)
        val voci = runCatching { p.pagina("altri_telefoni", "dispositivo" to io).oggetti("per_me") }.getOrNull().orEmpty()
        val presi = JSONArray()
        for (v in voci) {
            val cosa = if (v.testo("film").isNotEmpty()) Cosa.Film(v.testo("film")) else Cosa.Episodio(v.testo("serie"), v.intero("st") ?: continue, v.intero("ep") ?: continue)
            if (scarichi.di(cosa) == null) {
                if (scarichi.spazioLibero() < RISERVA || scarichi.pieno) { avviso(getString(R.string.no_space)); break }
                try { prendiComeSempre(p, cosa, v.testo("titolo"), v.testo("sotto"), v.testoONull("poster")) } catch (e: CancellationException) { throw e } catch (e: Exception) { break }
            }
            presi.put(v)
        }
        if (presi.length() > 0) runCatching { p.fai("scarichi_presi", JSONObject().put("dispositivo", io).put("voci", presi)) }
    }

    private fun cercaAltri() {
        val p = pc ?: return
        ambito.launch {
            altri = runCatching { p.pagina("altri_telefoni", "dispositivo" to Ascolto.identificativo(this@AppActivity)).oggetti("telefoni").map { it.testo("id") to it.testo("nome") } }.getOrDefault(altri)
            ancheSu = ancheSu.intersect(altri.map { it.first }.toSet())
        }
    }

    /** Lo stesso scaricamento sugli altri telefoni scelti: partono da soli quando MyCinema è aperto lì. */
    private fun mandaAgliAltri(p: Pc, voci: List<JSONObject>) {
        val scelti = ancheSu
        if (scelti.isEmpty() || voci.isEmpty()) return
        ambito.launch {
            val r = runCatching { p.fai("scarica_su", JSONObject().put("telefoni", JSONArray(scelti.toList())).put("voci", JSONArray(voci))) }.getOrNull()
            avviso(if (r?.optBoolean("ok") == true) getString(R.string.also_download_done, altri.filter { it.first in scelti }.joinToString(", ") { it.second }) else r?.testo("errore")?.ifEmpty { null } ?: getString(R.string.not_saved))
        }
    }

    private class Arresto(val scelta: String, val motivi: List<String> = emptyList(), val partito: Boolean = false, val id: String = "", val messaggio: String = "")

    private fun mandaArresto(scelta: String, loStesso: Boolean, id: String = "") {
        val p = pc ?: return
        arresto = null
        ambito.launch {
            val r = try { p.arresto(scelta, loStesso, id) } catch (e: CancellationException) { throw e } catch (e: Exception) { return@launch avviso(getString(R.string.offline_title)) }
            if (p !== pc) return@launch
            if (scelta == "annulla") return@launch avviso(if (r.optBoolean("ok")) getString(R.string.pc_off_undone) else r.testo("errore").ifEmpty { getString(R.string.not_saved) })
            val corrente = r.optJSONObject("arresto")
            if (r.optBoolean("ok")) arresto = Arresto(scelta, partito = true, id = corrente?.testo("id").orEmpty())
            else if (corrente != null && corrente.testo("id").isNotEmpty()) arresto = Arresto(corrente.testo("azione"), partito = true, id = corrente.testo("id"), messaggio = r.testo("errore"))
            else if (r.testi("motivi").isNotEmpty()) arresto = Arresto(scelta, r.testi("motivi"))
            else avviso(r.testo("errore"))
        }
    }

    /** Un file da allegare: quello del PC se risponde, con dentro il registro del telefono; altrimenti solo questo. */
    private fun segnala() {
        ambito.launch {
            val io = JSONObject().put("app", "MyCinema per Android").put("versione", versioneApp()).put("sistema", "Android " + android.os.Build.VERSION.RELEASE).put("modello", android.os.Build.MODEL).put("registro", JSONArray(Registro.tutto()))
            val r = runCatching { pc?.fai("segnala", JSONObject().put("cosa", "").put("dispositivo", io)) }.getOrNull()
            val nome = r?.testo("nome").orEmpty().ifEmpty { "CineFresh-segnalazione.txt" }.replace(Regex("[^A-Za-z0-9._-]"), "_")
            val testo = r?.testo("contenuto").orEmpty().ifEmpty { io.keys().asSequence().filter { it != "registro" }.joinToString("\n") { it + ": " + io.testo(it) } + "\n\n" + Registro.tutto().joinToString("\n") }
            try {
                val file = withContext(Dispatchers.IO) { java.io.File(cacheDir, "segnalazioni").run { deleteRecursively(); mkdirs(); resolve(nome).also { it.writeText(testo) } } }
                val uri = androidx.core.content.FileProvider.getUriForFile(this@AppActivity, "$packageName.condivisi", file)
                startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_STREAM, uri).putExtra(Intent.EXTRA_SUBJECT, nome).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION), getString(R.string.report)))
            } catch (e: Exception) { Registro.scrivi("segnalazione: " + e.javaClass.simpleName); avviso(getString(R.string.not_saved)) }
        }
    }

    /** Le serie da tenere pronte: scarica i prossimi episodi e toglie quelli già visti che aveva scaricato l'app. */
    private suspend fun preparaEpisodi(p: Pc) {
        val prima = scarichi.elenco.size
        val giro = annullati
        val inAttesa = visioni.inAttesa().map { it.chiave }.toSet()
        RegoleScarichi.visti(scarichi.elenco, scarichi.eliminaVisti, Visioni.ora(), inAttesa).forEach { scarichi.togli(it.chiave) }
        for ((id, quanti) in scarichi.seguite) {
            val s = runCatching { p.serie(id) }.getOrNull() ?: continue
            val (nuovi, vecchi) = RegoleScarichi.prossimi(s, quanti, scarichi.elenco, inAttesa, scarichi.eliminaVisti, scarichi.rifiutati, scarichi.daRiprovare())
            vecchi.forEach { scarichi.togli(it.chiave) }
            for (e in nuovi) {
                if (scarichi.spazioLibero() < RISERVA || scarichi.pieno || giro != annullati) return
                scarichi.provato(Cosa.Episodio(id, e.st, e.ep))
                try { prendiComeSempre(p, Cosa.Episodio(id, e.st, e.ep), s.base.titolo, sigla(e.st, e.ep) + if (e.titolo.isEmpty()) "" else " · " + e.titolo, s.base.poster, automatico = true) }
                catch (x: CancellationException) { throw x } catch (x: Exception) { return }
            }
        }
        if (scarichi.elenco.size > prima) visioni.sincronizza(p)
    }

    private suspend fun leggiPagina(p: Pc, chiave: String) {
        val tipo = chiave.substringBefore('/'); val id = chiave.substringAfter('/', "")
        if (tipo in SENZA_LETTURA) return
        val esito = leggi(pagine[chiave] ?: Lettura.InCorso) {
            when (tipo) {
                "film" -> p.film(id)
                "serie" -> p.serie(id)
                "titolo" -> leggiOnline(p.pagina("titolo", "id" to id), id)
                "persona" -> leggiPersona(p.pagina("persona", "id" to id))
                "calendario" -> leggiCalendario(p.pagina("uscite", "extra" to "1"))
                "storia" -> p.pagina("storia", "serie" to id)
                "telecomando" -> p.pagina("telecomando", "dispositivo" to Ascolto.identificativo(this))
                "recuperare" -> p.pagina("da_recuperare").let { Elenco(leggiDaRecuperare(it), if (it.has("nuovi")) it.optBoolean("nuovi") else null) }
                else -> p.pagina(tipo)
            }
        }
        if (p !== pc) return
        pagine[chiave] = esito
        val dati = (esito as? Lettura.Pronto)?.dati
        if (dati is SchedaOnline && pila.lastOrNull() == chiave && esito is Lettura.Pronto && !esito.vecchio) {
            val locale = dati.link?.let(::chiaveDaLink)
            if (locale != null && locale.startsWith("film/")) {
                pila.removeLastOrNull()
                vai(locale)
                return
            }
        }
        if (tipo == "notifiche" && esito is Lettura.Pronto && !esito.vecchio) { notificheNuove = 0; (dati as? JSONObject)?.oggetti("voci")?.maxOfOrNull { it.optLong("id") }?.let { fino -> Avvisi.visti(this, fino); runCatching { p.fai("notifiche_lette", JSONObject().put("fino", fino)) } } }
        // Statistiche e consigli si calcolano in sottofondo: si riguarda finché sono pronti.
        if (dati is JSONObject && (tipo == "statistiche" && !dati.optBoolean("pronta") || tipo == "consigliati" && (dati.optBoolean("calcolo") || dati.optBoolean("ricalcolo")) || tipo in listOf("attivita", "raccolta", "telecomando"))) {
            delay(if (tipo == "telecomando") 1500 else if (tipo == "attivita") 2000 else 3000)
            if (visibile && pila.lastOrNull() == chiave && p === pc) leggiPagina(p, chiave)
            return
        }
        val base = when (dati) { is SchedaFilm -> dati.base; is SchedaSerie -> dati.base; is SchedaOnline -> dati.base; else -> null } ?: return
        val tmdb = base.tmdb ?: return
        val genere = if (base.film) "movie" else "tv"
        if (chiave !in extra) {
            val cast = runCatching { leggiCast(p.pagina("cast", "tipo" to genere, "id" to tmdb.toString())) }.getOrDefault(emptyList())
            val altro = runCatching { p.extra(genere, tmdb) }.getOrNull()
            val dove = altro?.optJSONObject("dove")?.let { d -> listOf("abbonamento", "gratis").flatMap { k -> d.optJSONArray(k)?.let { a -> (0 until a.length()).map(a::optString) }.orEmpty() } }.orEmpty()
            extra[chiave] = Extra(cast, altro?.testoONull("trailer")?.takeIf { it.startsWith("https://") }, dove.distinct().take(6))
        }
        // Per ultimi: la prima volta il PC deve chiedere molte cose. Le schede dei film li hanno già; un PC di prima non li conosce.
        if (dati is SchedaFilm) return
        val gruppi = runCatching { leggiGruppi(p.collegati(genere, tmdb)) }.getOrDefault(emptyList())
        if (p === pc && gruppi.isNotEmpty()) extra[chiave]?.let { extra[chiave] = it.copy(gruppi = gruppi) }
    }

    /** Dopo un ordine si vede subito com'è cambiato, senza un secondo giro continuo. */
    private suspend fun leggiVeloce(p: Pc, chiave: String) {
        val r = runCatching { p.pagina("telecomando", "dispositivo" to Ascolto.identificativo(this)) }.getOrNull() ?: return
        if (p === pc) pagine[chiave] = Lettura.Pronto(r)
    }

    // ------------------------------------------------------------ navigazione
    private fun vai(chiave: String) {
        if (chiave.startsWith("tab/")) { pila.clear(); tab = Scheda.entries.first { it.name.equals(chiave.substringAfter('/'), true) }; return }
        if (pila.lastOrNull() == chiave) return
        if (chiave == "cerca") risultati = null
        pila.add(chiave)
        pc?.let { p -> ambito.launch { leggiPagina(p, chiave) } }
    }
    private fun indietro() { pila.removeLastOrNull() }
    private fun guarda(cosa: Cosa, nome: String) = startActivity(PlayerActivity.intento(this, cosa, nome))
    private fun apriUrl(url: String) { runCatching { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url))) } }

    private val gesti = Gesti(
        apri = { t -> t.chiave?.let(::vai) }, vai = ::vai, indietro = ::indietro, url = ::apriUrl,
        guardaFilm = { id, nome -> guarda(Cosa.Film(id), nome) },
        guardaEpisodio = { serie, st, ep, nome -> guarda(Cosa.Episodio(serie, st, ep), nome + " · " + sigla(st, ep)) },
        scarica = { cosa, titolo, sotto, poster -> scarica(cosa, titolo, sotto, poster) }, scaricati = { vai("scaricati") }, ferma = { daFermare = it }, scaricaSerie = { s, e, st -> sceltaScarico = SceltaScarico(s, e, st); cercaAltri() },
        segui = { serie, quanti -> scarichi.segui(serie, quanti); pc?.let { p -> ambito.launch { preparaEpisodi(p) } } },
        arrivato = ::arrivato,
        nascondiContinua = ::nascondiContinua,
        giudica = { t, voto -> fai("giudica", JSONObject().put(if (t.film) "film" else "serie", t.id).put("voto", voto)) },
        coda = ::cambiaCoda,
        lista = { x, si -> x.voce?.let { lista(it, si, x.chiave ?: x.titolo) } }, inLista = { segni["lista/" + (it.chiave ?: it.titolo)] ?: it.inLista },
        guardaSu = { cosa -> guardaSu = cosa },
    )

    /** Annulla ciò che non è finito, o cancella dal telefono ciò che c'è: se lo stava preparando il PC, smette anche lui. */
    private fun togliScarico(s: Scaricato) {
        if (s.stato == Scaricato.Stato.PREPARO) pc?.let { p -> SCRITTURE.launch { runCatching { s.cosa?.let { p.annullaScarico(it, s.largo) } } } }
        scarichi.cancella(s)
    }

    private fun annullaTutti() {
        annullati++
        inFila?.cancel()
        scarichi.elenco.filter { it.aperto }.forEach(::togliScarico)
        avviso(getString(R.string.downloads_cancelled))
    }

    private fun scarica(cosa: Cosa, titolo: String, sotto: String, poster: String?) {
        val p = pc ?: return
        if (scarichi.spazioLibero() < RISERVA) return avviso(getString(R.string.no_space))
        if (scarichi.pieno) return avviso(getString(R.string.limit_reached, scarichi.limiteGb))
        ambito.launch {
            val taglie = try { taglie(p, cosa) } catch (e: CancellationException) { throw e } catch (e: Exception) { return@launch avviso(getString(R.string.offline_title)) }
            cercaAltri()
            if (taglie.size > 1 || altri.isNotEmpty()) sceltaTaglia = SceltaTaglia(cosa, titolo, sotto, poster, taglie) else prendi(p, cosa, titolo, sotto, poster, taglie.first())
        }
    }

    /** Il lato lungo dello schermo: com'è impostato adesso, e quanto può al massimo il pannello. */
    private fun schermo(): Pair<Int, Int> {
        @Suppress("DEPRECATION") val d = windowManager.defaultDisplay
        return d.mode.let { maxOf(it.physicalWidth, it.physicalHeight) } to d.supportedModes.maxOf { maxOf(it.physicalWidth, it.physicalHeight) }
    }

    private suspend fun taglie(p: Pc, cosa: Cosa): List<Taglia> {
        val (adesso, massimo) = schermo()
        val o = try { p.statoScarico(cosa, largo = adesso) } catch (e: RispostaInattesa) { return listOf(Taglia(Qualita.ORIGINALE, 0, 0)) }   // il PC non sa leggere il file: si prende com'è
        if (!RegoleScarichi.sannoHevc10) return listOf(Taglia(Qualita.ORIGINALE, 0, o.optLong("byte")))
        val m = if (massimo > adesso * 1.1) p.statoScarico(cosa, largo = massimo).optJSONObject("adatto") else null
        return RegoleScarichi.taglie(o.optLong("byte"), adesso to o.optJSONObject("adatto"), massimo to m)
    }

    private suspend fun prendi(p: Pc, cosa: Cosa, titolo: String, sotto: String, poster: String?, t: Taglia, automatico: Boolean = false) {
        val origine = Ambiti.scopri(p)   // asked before downloading: offline there is nobody to ask
        if (t.largo > 0) scarichi.prepara(p, cosa, titolo, sotto, poster, t.largo, t.byte, automatico, origine) else scarichi.scarica(p, cosa, titolo, sotto, poster, automatico, cavo, ambito = origine,
            comera = t.qualita == Qualita.ORIGINALE && scarichi.qualita != Qualita.ORIGINALE)
        if (automatico) return
        visioni.sincronizza(p)   // la copia parte dal punto di adesso, anche se poi il PC si spegne
        avviso(if (t.largo > 0) getString(R.string.download_preparing, "$titolo $sotto".trim()) else if (scarichi.aspettaWifi) getString(R.string.download_waits, titolo) else getString(R.string.download_started, "$titolo $sotto".trim()))
    }

    /** Senza chiedere: la stagione intera e gli episodi tenuti pronti seguono l'ultima scelta. */
    private suspend fun prendiComeSempre(p: Pc, cosa: Cosa, titolo: String, sotto: String, poster: String?, automatico: Boolean = false) {
        val t = if (scarichi.qualita == Qualita.ORIGINALE) null else taglie(p, cosa).let { l -> l.firstOrNull { it.qualita == scarichi.qualita } ?: l.first() }
        prendi(p, cosa, titolo, sotto, poster, t ?: Taglia(Qualita.ORIGINALE, 0, 0), automatico)
    }

    private fun cerca(testo: String) {
        ricerca?.cancel()
        val p = pc ?: return
        if (testo.trim().length < 2) { risultati = null; ricercaInCorso = false; return }
        ricercaInCorso = true
        ricerca = ambito.launch {
            delay(350)   // si cerca quando si smette di scrivere
            val r = try { leggiRicerca(p.pagina("cerca", "q" to testo.trim())) } catch (e: CancellationException) { throw e } catch (e: Exception) { null }
            risultati = r
            ricercaInCorso = false
        }
    }

    /** Un'azione sul PC, poi si rilegge la pagina aperta. */
    private val richiesteCoda = mutableSetOf<Pair<Pc, String>>()

    private fun cambiaCoda(id: String, dentro: Boolean) {
        val p = pc ?: return
        val richiesta = p to id
        if (!richiesteCoda.add(richiesta)) return
        ambito.launch {
            try {
                val r = p.fai("coda", JSONObject().put("cosa", if (dentro) "aggiungi" else "togli").put("film", id))
                if (p !== pc) return@launch
                if (!r.optBoolean("ok")) return@launch avviso(r.testo("errore").ifBlank { getString(R.string.not_saved) })
                leggiHome(p)
                if (p === pc) pila.lastOrNull()?.takeIf { it.startsWith("film/") }?.let { leggiPagina(p, it) }
            } catch (e: CancellationException) { throw e }
            catch (e: Exception) { if (p === pc) avviso(getString(R.string.not_saved)) }
            finally { richiesteCoda.remove(richiesta) }
        }
    }

    private fun fai(azione: String, dati: JSONObject = JSONObject(), riuscita: String? = null, fallita: () -> Unit = {}) {
        val p = pc ?: return
        ambito.launch {
            val r = try { p.fai(azione, dati) } catch (e: CancellationException) { throw e } catch (e: Exception) { null }
            if (r == null || !r.optBoolean("ok", true)) fallita()
            if (r == null) avviso(getString(R.string.not_saved)) else if (!r.optBoolean("ok", true)) avviso(r.testo("errore")) else riuscita?.let(::avviso)
            pila.lastOrNull()?.let { leggiPagina(p, it) }
        }
    }

    /** Un interruttore che si è già mosso sullo schermo; [fai] rilegge la pagina, quindi se il PC non lo accetta torna com'era. */
    private fun scelta(chiave: String, si: Boolean) = fai("imposta", JSONObject().put("chiave", chiave).put("valore", si))

    private fun lista(voce: JSONObject, aggiungi: Boolean, chiave: String) {
        segni["lista/$chiave"] = aggiungi
        fai(if (aggiungi) "lista_aggiungi" else "lista_togli", JSONObject().put("voci", JSONArray().put(voce)), if (aggiungi) getString(R.string.added) else null) { segni.remove("lista/$chiave") }
    }

    // ------------------------------------------------------------ segna come visto
    /** Il PC lo sa dopo qualche secondo: così «Annulla» non tocca il punto di ripresa. */
    private fun segna(chiavi: List<String>, corpi: List<JSONObject>, nome: String, visto: Boolean) {
        val p = pc ?: return
        inSospeso?.invoke()
        chiavi.forEach { segni[it] = visto }
        var deciso = false
        val conferma = conferma@{
            if (deciso) return@conferma
            deciso = true
            inSospeso = null
            SCRITTURE.launch {
                val ok = try { corpi.all { p.segna(it) } } catch (e: Exception) { false }
                if (!ok) avviso(getString(R.string.not_saved))
                if (p === pc) { leggiHome(p); pila.lastOrNull()?.let { leggiPagina(p, it) } }
                chiavi.forEach { segni.remove(it) }
            }
            Unit
        }
        inSospeso = conferma
        ambito.launch {
            avvisi.currentSnackbarData?.dismiss()
            val r = avvisi.showSnackbar(getString(if (visto) R.string.marked else R.string.unmarked, nome), getString(R.string.undo), duration = SnackbarDuration.Long)
            if (r == SnackbarResult.ActionPerformed && !deciso) {
                deciso = true
                inSospeso = null
                chiavi.forEach { segni.remove(it) }
            } else conferma()
        }
    }

    private fun nascondiContinua(cosa: Cosa) {
        val p = pc ?: return
        ambito.launch {
            val r = runCatching { p.nascondiContinua(cosa) }.getOrNull()
            val codice = r?.testo("annulla").orEmpty()
            if (r?.optBoolean("ok") != true || codice.isEmpty()) return@launch avviso(getString(R.string.not_saved))
            if (p !== pc) return@launch
            launch { leggiHome(p) }
            avvisi.currentSnackbarData?.dismiss()
            if (avvisi.showSnackbar(getString(R.string.hidden_continue), getString(R.string.undo), duration = SnackbarDuration.Long) != SnackbarResult.ActionPerformed || p !== pc) return@launch
            if (runCatching { p.nascondiContinua(cosa, codice).optBoolean("ok") }.getOrDefault(false)) leggiHome(p) else avviso(getString(R.string.not_saved))
        }
    }

    private fun arrivato(cosa: Cosa.Episodio, sigla: String) {
        val p = pc ?: return
        inSospeso?.invoke()
        suspend fun rileggi() { if (p === pc) { leggiHome(p); pila.lastOrNull()?.let { leggiPagina(p, it) } } }
        ambito.launch {
            val codice = runCatching { p.arrivato(cosa) }.getOrNull()
            if (codice == null) return@launch avviso(getString(R.string.not_saved))
            segni.keys.filter { it.startsWith("serie/${cosa.serie}/") }.forEach { segni.remove(it) }
            launch { rileggi() }
            avvisi.currentSnackbarData?.dismiss()
            if (avvisi.showSnackbar(getString(R.string.arrived_at, sigla), getString(R.string.undo), duration = SnackbarDuration.Long) != SnackbarResult.ActionPerformed) return@launch
            if (runCatching { p.annullaArrivato(cosa.serie, codice) }.getOrDefault(false)) rileggi() else avviso(getString(R.string.not_saved))
        }
    }

    // ------------------------------------------------------------ schermo
    @OptIn(ExperimentalMaterial3Api::class)
    @Composable
    private fun App() {
        val p = pc
        val caricatore = remember(p) { caricatore(this, p) }
        @Suppress("DEPRECATION")
        val lib = libreria()
        val coda = remember(p, lib, (home as? Lettura.Pronto)?.vecchio) {
            if (p == null || lib == null || (home as? Lettura.Pronto)?.vecchio != false) null
            else CodaCopertine(lib.film.filter { it.film && !it.online }.map { it.id }.toSet(), lib.inCoda, ::cambiaCoda)
        }
        CompositionLocalProvider(LocalCoda provides coda, LocalImageLoader provides caricatore, LocalImmagine provides { percorso -> p?.immagine(percorso) }) {
            // In orizzontale i tasti di Android o la fotocamera stanno di lato: non devono coprire i pulsanti.
            Box(Modifier.fillMaxSize().background(Colori.fondo).windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Horizontal))) {
                when {
                    p == null || chiediIndirizzo -> Indirizzo(p)
                    home is Lettura.ServePin -> Pin(p)
                    else -> Contenuto(p)
                }
                SnackbarHost(avvisi, Modifier.align(Alignment.BottomCenter).navigationBarsPadding().padding(bottom = 66.dp)) {
                    androidx.compose.material3.Snackbar(it, Modifier.border(1.dp, Colori.bordo, RoundedCornerShape(14.dp)), shape = RoundedCornerShape(14.dp), containerColor = Color(0xFF22222E), contentColor = Colori.testo, actionColor = Colori.accento)
                }
            }
            sceltaScarico?.let { x ->
                ModalBottomSheet(onDismissRequest = { sceltaScarico = null }, containerColor = Colori.pannello) {
                    val id = x.serie.base.id
                    val scaricaEpisodio = { e: Episodio -> scarica(Cosa.Episodio(id, e.st, e.ep), x.serie.base.titolo, x.sotto(e), x.serie.base.poster) }
                    val mancano = x.stagione.episodi.filter { it.hai && !it.arrivo && scarichi.di(Cosa.Episodio(id, it.st, it.ep)) == null }
                    val daQui = RegoleScarichi.daQui(x.serie, x.stagione).filter { it in mancano }
                    val inFilaTutti = { quali: List<Episodio> ->
                        sceltaScarico = null
                        p?.let { pc -> mandaAgliAltri(pc, quali.map { pc.voceScarico(Cosa.Episodio(id, it.st, it.ep), x.serie.base.titolo, x.sotto(it), x.serie.base.poster) }) }
                        p?.let { pc -> inFila = ambito.launch {
                            try { for (e in quali) {
                                if (scarichi.spazioLibero() < RISERVA) return@launch avviso(getString(R.string.no_space))
                                if (scarichi.pieno) return@launch avviso(getString(R.string.limit_reached, scarichi.limiteGb))
                                prendiComeSempre(pc, Cosa.Episodio(id, e.st, e.ep), x.serie.base.titolo, x.sotto(e), x.serie.base.poster, automatico = false)
                            } } catch (e: CancellationException) { throw e } catch (e: Exception) { avviso(getString(R.string.offline_title)) }
                        } }
                        Unit
                    }
                    var qualita by remember { mutableStateOf(scarichi.qualita) }
                    val pesi by produceState<List<Taglia>?>(null, x) {   // il primo che manca dice quanto pesano gli altri, più o meno
                        value = mancano.firstOrNull()?.let { e -> p?.let { try { taglie(it, Cosa.Episodio(id, e.st, e.ep)) } catch (e: CancellationException) { throw e } catch (e: Exception) { null } } }
                    }
                    ScegliScarico(x, mancano.size, scarichi.seguite[id] ?: 0, { sceltaScarico = null; scaricaEpisodio(it) }, { inFilaTutti(mancano) },
                        { n -> gesti.segui(id, n); sceltaScarico = null; avviso(if (n > 0) getString(R.string.keep_ready_on, n) else getString(R.string.keep_ready_off)) }, { sceltaScarico = null; vai("scaricati") },
                        daQui, { AncheSu(altri, ancheSu) { ancheSu = it } }, { QualitaStagione(qualita, pesi, mancano.size) { qualita = it; scarichi.qualita = it } }) { inFilaTutti(daQui) }
                }
            }
            daFermare?.let { x ->
                val ora = scarichi.elenco.firstOrNull { it.chiave == x.chiave && it.aperto }
                if (ora == null) LaunchedEffect(x) { daFermare = null }   // finito mentre si sceglieva
                else ModalBottomSheet(onDismissRequest = { daFermare = null }, containerColor = Colori.pannello) {
                    FermaScarico(ora, scarichi.elenco.count { it.aperto }, { daFermare = null; togliScarico(ora); avviso(getString(R.string.download_cancelled, "${ora.titolo} ${ora.sotto}".trim())) }, { daFermare = null; annullaTutti() }) { daFermare = null }
                }
            }
            sceltaTaglia?.let { x ->
                ModalBottomSheet(onDismissRequest = { sceltaTaglia = null }, containerColor = Colori.pannello) {
                    ScegliTaglia(x, { AncheSu(altri, ancheSu) { ancheSu = it } }) { t ->
                        sceltaTaglia = null
                        scarichi.qualita = t.qualita
                        p?.let { pc -> ambito.launch { mandaAgliAltri(pc, listOf(pc.voceScarico(x.cosa, x.titolo, x.sotto, x.poster))); try { prendi(pc, x.cosa, x.titolo, x.sotto, x.poster, t) } catch (e: CancellationException) { throw e } catch (e: Exception) { avviso(getString(R.string.offline_title)) } } }
                    }
                }
            }
            arresto?.let { a ->
                val spegni = a.scelta == "spegni"
                ModalBottomSheet(onDismissRequest = { arresto = null }, containerColor = Colori.pannello) {
                    ChiediArresto(a.messaggio.ifEmpty { getString(if (a.partito) (if (spegni) R.string.pc_off_done else R.string.pc_sleep_done) else if (a.motivi.isNotEmpty()) R.string.pc_busy else if (spegni) R.string.pc_off_ask else R.string.pc_sleep_ask) }, a.motivi,
                        getString(if (a.partito) R.string.cancel else if (a.motivi.isNotEmpty()) R.string.anyway else if (spegni) R.string.pc_off else R.string.pc_sleep),
                        { if (a.partito) mandaArresto("annulla", false, a.id) else mandaArresto(a.scelta, a.motivi.isNotEmpty()) }, getString(if (a.partito) R.string.close else R.string.cancel)) { arresto = null }
                }
            }
            cheCose?.let { (v, altri) ->
                ModalBottomSheet(onDismissRequest = { cheCose = null }, containerColor = Colori.pannello) {
                    CheCose(v, altri, { t, a -> try { p?.pagina("raccolta_titoli", "cerca" to t, "anno" to a) } catch (e: CancellationException) { throw e } catch (e: Exception) { null } }, { corpo ->
                        val r = try { p?.fai("raccolta_titolo", corpo) ?: JSONObject() } catch (e: CancellationException) { throw e } catch (e: Exception) { JSONObject() }
                        if (r.optBoolean("ok")) { if (r.testo("testo").isNotEmpty()) avviso(r.testo("testo")); p?.let { pc -> ambito.launch { leggiPagina(pc, "raccolta") } }; null } else r
                    }) { cheCose = null }
                }
            }
            guardaSu?.let { cosa ->
                var dispositivi by remember(p, cosa) { mutableStateOf<List<Dispositivo>?>(null) }
                LaunchedEffect(p, cosa) {
                    dispositivi = try { p?.dispositivi(Ascolto.identificativo(this@AppActivity)).orEmpty() }
                    catch (e: CancellationException) { throw e }
                    catch (e: Exception) { emptyList() }
                }
                ModalBottomSheet(onDismissRequest = { guardaSu = null }, containerColor = Colori.pannello) {
                    SceltaDispositivo(dispositivi) { d ->
                        guardaSu = null
                        ambito.launch { avviso(try { p?.guardaSu(d.sessione, cosa) } catch (e: CancellationException) { throw e } catch (e: Exception) { getString(R.string.err_pc) } ?: getString(R.string.sent_to, d.nome)) }
                    }
                }
            }
        }
        // Dal riquadro il player si chiude senza passare da qui.
        LaunchedEffect(Unit) { PlayerActivity.chiusure.drop(1).collect { if (visibile) { segnaFinite(); rileggi() } } }
        // Un altro telefono ha chiesto di scaricare qualcosa qui, con l'app già aperta.
        LaunchedEffect(p) { Ascolto.scarichi.drop(1).collect { p?.let { chiestiQui(it) } } }
        LaunchedEffect(ritorni) { if (ritorni > 1) { delay(2500); rileggi() } }   // l'ultimo punto del video arriva un attimo dopo la chiusura
        LaunchedEffect(p) {
            // Un altro dispositivo ha guardato o segnato qualcosa: la Home si aggiorna da sola.
            var nota: String? = null
            while (p != null) {
                delay(30_000)
                if (!visibile) continue
                if (visioni.daMandare().isNotEmpty() && visioni.sincronizza(p)) rileggi()
                val r = runCatching { p.revisione() }.getOrNull() ?: continue
                if (nota != null && nota != r) rileggi()
                nota = r
            }
        }
    }

    @Composable
    private fun Indirizzo(p: Pc?) {
        if (p != null) BackHandler { chiediIndirizzo = false }
        SchermataModulo(getString(R.string.address_title), getString(R.string.address_help), "http://192.168.1.10:47672", getString(R.string.connect),
            iniziale = p?.indirizzo.orEmpty(), annulla = if (p == null) null else ({ chiediIndirizzo = false })) { testo ->
            val nuovo = normalizzaIndirizzo(testo) ?: return@SchermataModulo
            prefs.edit().putString(Preferenze.INDIRIZZO, nuovo).apply()
            chiediIndirizzo = false
            pila.clear()
            collega(nuovo)
        }
    }

    @Composable
    private fun Pin(p: Pc) {
        var errore by remember(p) { mutableStateOf("") }
        var inCorso by remember(p) { mutableStateOf(false) }
        SchermataModulo(getString(R.string.pin_title), getString(R.string.pin_help), getString(R.string.pin), getString(R.string.enter), pin = true, errore = errore,
            inCorso = inCorso, annulla = { chiediIndirizzo = true }) { pin ->
            inCorso = true
            ambito.launch {
                errore = try { p.accedi(pin).orEmpty() } catch (e: PcAssente) { getString(R.string.offline_title) } catch (e: Exception) { getString(R.string.pc_error) }
                inCorso = false
                if (errore.isEmpty()) { home = Lettura.InCorso; rileggi() }
            }
        }
    }

    private fun libreria() = ((home as? Lettura.Pronto)?.dati as? EsitoHome.Pronta)?.home

    @Composable
    private fun Contenuto(p: Pc) {
        val conservate = rememberSaveableStateHolder()
        val chiave = pila.lastOrNull()
        // Una scheda chiusa si riapre dall'inizio; il punto resta solo finché si va avanti e poi si torna indietro.
        val aperte = remember { mutableSetOf<String>() }
        LaunchedEffect(pila.toList()) {
            (aperte - pila.toSet()).forEach { conservate.removeState(it); aperte -= it }
            aperte += pila
        }
        BackHandler(enabled = chiave != null || tab != Scheda.HOME) { if (chiave != null) indietro() else tab = Scheda.HOME }
        Column(Modifier.fillMaxSize()) {
            Box(Modifier.weight(1f).fillMaxWidth()) {
                conservate.SaveableStateProvider(chiave ?: tab.name) { if (chiave != null) Pagina(p, chiave) else Radice(p) }
            }
            MenuBasso(tab) { if (it == tab || pila.isNotEmpty()) pila.clear(); tab = it }
        }
    }

    @Composable
    private fun Radice(p: Pc) {
        if (tab == Scheda.ALTRO) return SchermataAltro(::vai)
        Esito(p, home, { ambito.launch { leggiHome(p) } }) { esito, vecchio ->
            when (esito) {
                is EsitoHome.Pronta -> when (tab) {
                    Scheda.SERIE -> SchermataElenco(getString(R.string.series), esito.home.serie, apri = gesti.apri)
                    Scheda.ANIME -> SchermataElenco(getString(R.string.anime), esito.home.anime, apri = gesti.apri)
                    Scheda.FILM -> SchermataElenco(getString(R.string.movies), esito.home.film, apri = gesti.apri)
                    else -> {
                        val stato = rememberLazyListState()
                        val mostrata = if (vecchio) esito.home.conRipreseLocali(visioni.inAttesa()) else esito.home
                        SchermataHome(mostrata, scopri, gesti, vecchio, stato)
                        BarraAlta(stato, notificheNuove, ::vai)
                    }
                }
                is EsitoHome.InLettura -> Attesa(esito.messaggio.ifEmpty { getString(R.string.library_reading) })
                is EsitoHome.DaConfigurare -> Box(Modifier.fillMaxSize(), Alignment.Center) { Messaggio(getString(R.string.library_setup), getString(R.string.library_setup_help)) }
                is EsitoHome.Guasta -> Box(Modifier.fillMaxSize(), Alignment.Center) { Messaggio(getString(R.string.pc_error), esito.messaggio) }
            }
        }
    }

    @Composable
    private fun Pagina(p: Pc, chiave: String) {
        when (chiave) {
            "scaricati" -> return Scaricati(::indietro)
            "cerca" -> return SchermataCerca(libreria(), risultati, ricercaInCorso, ::cerca, ::indietro, ::vai)
            "impostazioni" -> return Impostazioni(p)
        }
        Esito(p, pagine[chiave] ?: Lettura.InCorso, { ambito.launch { leggiPagina(p, chiave) } }) { dati, vecchio ->
            val continua = libreria()?.punti.orEmpty()
            when (dati) {
                is SchedaFilm -> {
                    val id = dati.base.id
                    SchermataFilm(dati, segni[chiave] ?: dati.base.visto, visioni.di(Cosa.Film(id))?.pos?.toInt() ?: continua.firstOrNull { it.film == id }?.punto ?: 0, gesti,
                        extra[chiave] ?: Extra(), scarichi.elenco.firstOrNull { it.chiave == Cosa.Film(id).chiave }) { visto ->
                        segna(listOf(chiave), listOf(JSONObject().put("film", id).put("visto", visto)), dati.base.titolo, visto)
                    }
                }
                is SchedaSerie -> {
                    val id = dati.base.id
                    val segno = { e: Episodio -> "$chiave/${e.st}/${e.ep}" }
                    val scheda = if (vecchio) dati.conRipresaLocale(visioni.inAttesa()) { scarichi.pronto(it) != null } else dati
                    SchermataSerie(scheda, { st, ep ->
                        puntoEpisodio(Cosa.Episodio(id, st, ep), visioni.di(Cosa.Episodio(id, st, ep)), continua)
                    }, { segni[segno(it)] ?: it.visto }, gesti,
                        extra[chiave] ?: Extra(), { e -> scarichi.elenco.firstOrNull { it.chiave == Cosa.Episodio(id, e.st, e.ep).chiave } }, scarichi.seguite[id] ?: 0,
                        { assenti ->
                            assenti.groupBy { it.st }.forEach { (st, eps) ->
                                fai("lista_aggiungi", JSONObject().put("serie", id).put("st", st).put("episodi", JSONArray(eps.map { JSONObject().put("n", it.ep).put("titolo", it.titolo) })), getString(R.string.added))
                            }
                        }) { episodi, visto ->
                        val corpi = episodi.groupBy { it.st }.map { (st, eps) -> JSONObject().put("serie", id).put("st", st).put("episodi", JSONArray(eps.map { it.ep })).put("visto", visto) }
                        segna(episodi.map(segno), corpi, dati.base.titolo + if (episodi.size == 1) " " + sigla(episodi[0].st, episodi[0].ep) else "", visto)
                    }
                }
                is SchedaOnline -> {
                    val x = extra[chiave] ?: Extra()
                    SchermataOnline(dati, x, segni["lista/$chiave"] ?: dati.inLista, gesti, { dati.voce?.let { v -> lista(v, it, chiave) } }, ::apriUrl)
                }
                is SchedaPersona -> SchermataPersona(dati, ::indietro, ::vai)
                is Calendario -> SchermataCalendario(dati, ::indietro, ::vai) { fai("imposta", JSONObject().put("chiave", "uscite_extra").put("valore", it)) }
                is Elenco -> SchermataDaRecuperare(dati.voci, ::indietro, ::vai, preferenze.let { dati.nuovi }, { si -> dati.nuovi = si; preferenze++; scelta("recupera_nuovi", si) }) { v -> fai("lista_togli", JSONObject().put("ids", JSONArray(v.ids))) }
                is JSONObject -> when (chiave) {
                    "statistiche" -> SchermataStatistiche(dati, ::indietro) { fai("statistiche") }
                    "raccolta" -> SchermataRaccolta(dati, ::indietro, { fai("raccogli") }, cheCose = { v -> cheCose = v to altriUguali(dati.oggetti("dubbi"), v) }, riguarda = { v -> fai("raccolta_riguarda", JSONObject().put("sorgente", v.testo("sorgente"))) }, vai = ::vai,
                        ignora = { v -> fai("raccolta_ignora", JSONObject().put("sorgente", v.testo("sorgente")).put("revisione", v.opt("revisione"))) }, conferma = { gruppo ->
                        val voci = gruppo.map { JSONObject().put("sorgente", it.testo("sorgente")).put("revisione", it.opt("revisione")) }
                        if (voci.size > 1) fai("raccolta_conferma_gruppo", JSONObject().put("voci", JSONArray(voci))) else fai("raccolta_conferma", voci[0])
                    })
                    "telecomando" -> SchermataTelecomando(dati, ::indietro) { sessione, comando, corpo -> ambito.launch {
                        val errore = try { p.comanda(sessione, comando, corpo) } catch (e: CancellationException) { throw e } catch (e: Exception) { getString(R.string.offline_title) }
                        if (errore != null) avviso(errore) else if (comando != "tasto") { delay(350); if (p === pc) leggiVeloce(p, "telecomando") }
                    } }
                    "attivita" -> SchermataAttivita(dati, ::indietro)
                    "notifiche" -> SchermataNotifiche(dati, ::indietro) { id ->
                        val fino = dati.oggetti("voci").maxOfOrNull { it.optLong("id") } ?: 0
                        fai("notifiche_cancella", if (id != null) JSONObject().put("id", id) else JSONObject().put("fino", fino))
                        Avvisi.togli(this, id)
                    }
                    "storia/" + chiave.substringAfter('/') -> SchermataStoria(dati, ::indietro)
                    "consigliati" -> SchermataConsigliati(dati, ::indietro, ::vai, preferenze.let { if (dati.has("altro")) dati.optBoolean("altro") else null }, { si -> dati.put("altro", si); preferenze++; scelta("consigli_altro", si) }) { k -> fai("consigli_scarta", JSONObject().put("chiave", k)) }
                }
            }
        }
    }

    @Composable
    private fun scelteScarichi(): ScelteScarichi { preferenze; return ScelteScarichi(scarichi.eliminaVisti, scarichi.limiteGb, { scarichi.eliminaVisti = it; preferenze++ }, { scarichi.limiteGb = it; preferenze++ }, scarichi.soloWifi, { solo ->
        scarichi.soloWifi = solo
        preferenze++
        // Quelli fermi per la rete ripartono con la nuova regola.
        val p = pc
        if (!solo && p != null) scarichi.parti(p)
        Avvisi.riprendiScarichi(this)
    }) }

    @Composable
    private fun Scaricati(indietro: (() -> Unit)?) = SchermataScaricati(scarichi.elenco, scarichi.spazioLibero(), scarichi.seguite,
        libreria()?.let { h -> (h.serie + h.anime).associate { it.id to it.titolo } }.orEmpty(), indietro,
        { s -> val c = s.cosa; if (c != null) { if (s.stato == Scaricato.Stato.FALLITO) scarichi.riprova(pc, s.chiave) else guarda(c, s.titolo + if (c is Cosa.Episodio) " · " + sigla(c.st, c.ep) else "") } },
        ::togliScarico, { gesti.segui(it, 0) }, scelteScarichi(), scarichi.velocita, gestisciScarichi, ::annullaTutti)

    private val gestisciScarichi = GestisciScarichi({ s -> scarichi.pausa(s.chiave) }, { s -> scarichi.riprendi(pc, s.chiave) }, ::primaQuesto,
        { fermi -> if (fermi) scarichi.pausaTutti() else scarichi.riprendiTutti(pc) }, { tutti -> tutti.forEach(::togliScarico) })

    /** Sul telefono passa avanti subito; se è ancora da preparare, passa avanti anche nella fila del PC. */
    private fun primaQuesto(s: Scaricato) {
        scarichi.primaQuesto(pc, s.chiave)
        val p = pc; val c = s.cosa
        if (p != null && c != null && s.largo > 0 && scarichi.di(c)?.stato == Scaricato.Stato.PREPARO) SCRITTURE.launch { runCatching { p.preparaScarico(c, s.largo, primo = true) }; scarichi.avanzaPreparati(p) }
    }

    @Composable
    private fun Impostazioni(p: Pc) {
        val chiave = "impostazioni"
        val dati = (pagine[chiave] as? Lettura.Pronto)?.dati as? JSONObject
        val lingua = resources.configuration.locales[0].language
        preferenze   // rilegge gli interruttori dopo ogni cambio
        SchermataImpostazioni(versioneApp(), p.indirizzo, Avvisi.accesi(this), prefs.getBoolean("player_salta_sigle", dati?.optBoolean("salta_sigle") ?: false), if (lingua == "it") "it" else "en", dati, ::indietro, GestiImpostazioni(
            lingua = { l ->
                prefs.edit().putString("lingua_interfaccia", l).remove("lingua_detta").apply()   // il PC lo sa alla prossima lettura: vale per questo telefono soltanto
                recreate()
            },
            arresto = { arresto = Arresto(it) }, segnala = ::segnala, caffe = { apriUrl("https://ko-fi.com/cinefresh") }, aggiorna = appNuova?.let { it.versione to ::aggiornaApp },
            avvisi = { si ->
                Avvisi.accendi(this, si); preferenze++
                if (si) { prefs.edit().putBoolean("avvisi_chiesto", false).apply(); permessoAvvisi() }
            },
            saltaSigle = { prefs.edit().putBoolean("player_salta_sigle", it).apply(); preferenze++ },
            indirizzo = { chiediIndirizzo = true }, sveglia = if (prefs.getString("mac", null) == null) null else ({ sveglia(); avviso(getString(R.string.waking)) }),
            esci = {
                SessioneApp.esci(p.indirizzo)
                pila.clear()
                collega(p.indirizzo)
            },
            pc = { k, v -> dati?.put(k, v); preferenze++; fai("imposta", JSONObject().put("chiave", k).put("valore", v)) }))
    }

    @Composable
    private fun <T> Esito(p: Pc, lettura: Lettura<T>, riprova: () -> Unit, pronto: @Composable (T, Boolean) -> Unit) {
        when (lettura) {
            is Lettura.Pronto -> pronto(lettura.dati, lettura.vecchio)
            is Lettura.InCorso -> Attesa()
            is Lettura.Errore -> Box(Modifier.fillMaxSize(), Alignment.Center) {
                Messaggio(getString(R.string.pc_error), lettura.messaggio) { Pulsante(getString(R.string.retry), principale = true, premi = riprova) }
            }
            is Lettura.ServePin -> Pin(p)
            is Lettura.Assente -> {
                LaunchedEffect(sveglio) {
                    // Il PC può riaccendersi da solo: si riprova senza far premere niente.
                    val attesa = if (sveglio) 1500L else 5000L
                    repeat(80) { delay(attesa); riprova() }
                    sveglio = false
                }
                val pronti = scarichi.elenco.count { it.stato == Scaricato.Stato.PRONTO }
                SchermataAssente(if (prefs.getString("mac", null) == null) null else ({ sveglia(); sveglio = true }), riprova, { chiediIndirizzo = true }, sveglio, if (pronti > 0) ({ vai("scaricati") }) else null)
            }
        }
    }

    private class Elenco(val voci: List<DaRecuperare>, var nuovi: Boolean?)

    private companion object {
        val SENZA_LETTURA = setOf("scaricati", "cerca")
        /** Spazio da lasciare sempre libero sul telefono. */
        const val RISERVA = 2_000_000_000L
        /** Sopravvive alla schermata: un segno messo un attimo prima di uscire deve arrivare al PC. */
        val SCRITTURE = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    }
}
