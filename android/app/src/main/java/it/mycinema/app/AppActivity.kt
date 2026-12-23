package it.mycinema.app

import android.content.Context
import android.content.Intent
import android.content.res.Configuration
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.SystemBarStyle
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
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
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import coil.ImageLoader
import coil.compose.LocalImageLoader
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import okhttp3.OkHttpClient
import org.json.JSONArray
import org.json.JSONObject
import java.util.Locale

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

/** Schermate native di MyCinema. Le pagine non ancora rifatte e il player si aprono in MainActivity. */
class AppActivity : ComponentActivity() {
    private val prefs by lazy { getSharedPreferences(MainActivity.PREF, MODE_PRIVATE) }
    private val ambito = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)

    private var pc by mutableStateOf<Pc?>(null)
    private var chiediIndirizzo by mutableStateOf(false)
    private var home by mutableStateOf<Lettura<EsitoHome>>(Lettura.InCorso)
    private var scopri by mutableStateOf<Scopri?>(null)
    /** Schede aperte una sopra l'altra: «film/<id>» o «serie/<id>». */
    private val pila = mutableStateListOf<String>()
    private val schede = mutableStateMapOf<String, Lettura<Any>>()
    /** Segni messi qui e non ancora confermati dal PC. */
    private val segni = mutableStateMapOf<String, Boolean>()
    private var menuAltro by mutableStateOf(false)
    private var sveglio by mutableStateOf(false)
    private var ritorni by mutableIntStateOf(0)
    private val avvisi = SnackbarHostState()
    private var inSospeso: (() -> Unit)? = null
    private var fermataDa = 0L

    // La lingua scelta in MyCinema vale anche qui.
    override fun attachBaseContext(base: Context) {
        val lingua = base.getSharedPreferences(MainActivity.PREF, MODE_PRIVATE).getString("lingua_interfaccia", "").orEmpty()
        if (lingua != "it" && lingua != "en") return super.attachBaseContext(base)
        super.attachBaseContext(base.createConfigurationContext(Configuration(base.resources.configuration).apply { setLocale(Locale.forLanguageTag(lingua)) }))
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge(SystemBarStyle.dark(android.graphics.Color.TRANSPARENT), SystemBarStyle.dark(android.graphics.Color.TRANSPARENT))
        savedInstanceState?.getStringArrayList("pila")?.let { pila.addAll(it) }
        if (savedInstanceState == null) sveglia()
        setContent { Tema { App() } }
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        outState.putStringArrayList("pila", ArrayList(pila))
    }

    override fun onStart() {
        super.onStart()
        val indirizzo = prefs.getString(MainActivity.CHIAVE_INDIRIZZO, null)
        if (indirizzo != pc?.indirizzo) collega(indirizzo)
        else if (pc != null) rileggi()
        if (fermataDa > 0 && System.currentTimeMillis() - fermataDa > 5 * 60_000) sveglia()
        fermataDa = 0
        ritorni++
    }

    override fun onStop() {
        inSospeso?.invoke()   // uscendo, ciò che è stato segnato vale
        fermataDa = System.currentTimeMillis()
        super.onStop()
    }

    private fun versione() = runCatching { packageManager.getPackageInfo(packageName, 0).versionName }.getOrNull() ?: "?"
    private fun sveglia() = Sveglia.invia(prefs.getString("mac", null), prefs.getString(MainActivity.CHIAVE_INDIRIZZO, "") ?: "")

    // ------------------------------------------------------------ letture
    private fun collega(indirizzo: String?) {
        pc = indirizzo?.let { runCatching { Pc(it, versione()) }.getOrNull() }
        home = Lettura.InCorso
        scopri = null
        schede.clear()
        segni.clear()
        if (pc != null) rileggi()
    }

    private suspend fun <T> leggi(prima: Lettura<T>, fai: suspend () -> T): Lettura<T> =
        try { Lettura.Pronto(fai()) } catch (e: CancellationException) { throw e } catch (e: Exception) { dopoErrore(prima, e) }

    private fun rileggi() {
        val p = pc ?: return
        ambito.launch { leggiHomeDa(p) }
        pila.lastOrNull()?.let { ambito.launch { leggiScheda(p, it) } }
    }

    private suspend fun leggiHomeDa(p: Pc) {
        while (true) {
            val esito = leggi(home) { p.home() }
            if (p !== pc) return
            home = esito
            if ((esito as? Lettura.Pronto)?.dati !is EsitoHome.InLettura) break
            delay(2000)
        }
        if ((home as? Lettura.Pronto)?.vecchio != false) return
        if (prefs.getString("mac", null) == null) runCatching { p.mac() }.getOrNull()?.let { prefs.edit().putString("mac", it).apply() }
        // Le righe che dipendono da internet arrivano dopo, come nella web app.
        repeat(20) {
            val s = runCatching { p.scopri() }.getOrNull() ?: return
            if (p !== pc) return
            scopri = s
            if (!s.attesa) return
            delay(3000)
        }
    }

    private suspend fun leggiScheda(p: Pc, chiave: String) {
        val id = chiave.substringAfter('/')
        val esito = leggi(schede[chiave] ?: Lettura.InCorso) { if (chiave.startsWith("film/")) p.film(id) else p.serie(id) }
        if (p === pc) schede[chiave] = esito
    }

    private fun apri(chiave: String) {
        if (pila.lastOrNull() == chiave) return
        pila.add(chiave)
        pc?.let { p -> ambito.launch { leggiScheda(p, chiave) } }
    }

    private fun apriWeb(percorso: String) {
        menuAltro = false
        startActivity(Intent(this, MainActivity::class.java).putExtra(MainActivity.EXTRA_PERCORSO, percorso))
    }

    private val gesti = Gesti(
        apri = { t -> if (t.online) t.percorsoOnline?.let(::apriWeb) else apri((if (t.film) "film/" else "serie/") + t.id) },
        web = ::apriWeb,
        guardaFilm = { id, nome -> apriWeb("#/guarda/film/${Uri.encode(id)}/${Uri.encode(nome)}") },
        guardaEpisodio = { serie, st, ep, nome -> apriWeb("#/guarda/serie/${Uri.encode(serie)}/$st/$ep/${Uri.encode(nome + " " + sigla(st, ep))}") },
        indietro = { pila.removeLastOrNull() },
    )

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
                if (!ok) avvisi.showSnackbar(getString(R.string.not_saved))
                if (p === pc) { leggiHomeDa(p); pila.lastOrNull()?.let { leggiScheda(p, it) } }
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

    // ------------------------------------------------------------ schermo
    @OptIn(ExperimentalMaterial3Api::class)
    @Composable
    private fun App() {
        val p = pc
        val caricatore = remember(p) {
            ImageLoader.Builder(applicationContext).crossfade(true).okHttpClient {
                // La sessione va solo al PC scelto, mai a un altro indirizzo.
                OkHttpClient.Builder().followRedirects(false).followSslRedirects(false).addInterceptor { catena ->
                    val richiesta = catena.request()
                    val cookie = if (p != null && richiesta.url.toString().startsWith(p.origine + "/")) p.cookie() else null
                    catena.proceed(if (cookie == null) richiesta else richiesta.newBuilder().header("Cookie", cookie).build())
                }.build()
            }.build()
        }
        @Suppress("DEPRECATION")
        CompositionLocalProvider(LocalImageLoader provides caricatore, LocalImmagine provides { percorso -> p?.immagine(percorso) }) {
            Box(Modifier.fillMaxSize().background(Colori.fondo)) {
                when {
                    p == null || chiediIndirizzo -> Indirizzo(p)
                    home is Lettura.ServePin -> Pin(p)
                    else -> Contenuto(p)
                }
                SnackbarHost(avvisi, Modifier.align(Alignment.BottomCenter).navigationBarsPadding().padding(bottom = if (pila.isEmpty()) 66.dp else 8.dp))
            }
            if (menuAltro) ModalBottomSheet(onDismissRequest = { menuAltro = false }, containerColor = Colori.pannello) {
                ElencoAltro(::apriWeb) { menuAltro = false; chiediIndirizzo = true }
            }
        }
        LaunchedEffect(ritorni) {
            // Tornando dal player il PC aggiorna il punto di ripresa con qualche secondo di ritardo.
            if (ritorni > 1) { delay(3500); rileggi() }
        }
    }

    @Composable
    private fun Indirizzo(p: Pc?) {
        if (p != null) BackHandler { chiediIndirizzo = false }
        SchermataModulo(getString(R.string.address_title), getString(R.string.address_help), "http://192.168.1.10:47672", getString(R.string.connect),
            iniziale = p?.indirizzo.orEmpty(), annulla = if (p == null) null else ({ chiediIndirizzo = false })) { testo ->
            val nuovo = MainActivity.normalizza(testo) ?: return@SchermataModulo
            prefs.edit().putString(MainActivity.CHIAVE_INDIRIZZO, nuovo).apply()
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

    @Composable
    private fun Contenuto(p: Pc) {
        val conservate = rememberSaveableStateHolder()
        val chiave = pila.lastOrNull()
        BackHandler(enabled = chiave != null) { pila.removeLastOrNull() }
        if (chiave == null) conservate.SaveableStateProvider("home") {
            val stato = rememberLazyListState()
            Column(Modifier.fillMaxSize()) {
                Box(Modifier.weight(1f)) {
                    Esito(p, home, { ambito.launch { leggiHomeDa(p) } }) { esito, vecchio ->
                        when (esito) {
                            is EsitoHome.Pronta -> SchermataHome(esito.home, scopri, gesti, vecchio, stato)
                            is EsitoHome.InLettura -> Attesa(esito.messaggio.ifEmpty { getString(R.string.library_reading) })
                            is EsitoHome.DaConfigurare -> Box(Modifier.fillMaxSize(), Alignment.Center) { Messaggio(getString(R.string.library_setup), getString(R.string.library_setup_help)) }
                            is EsitoHome.Guasta -> Box(Modifier.fillMaxSize(), Alignment.Center) { Messaggio(getString(R.string.pc_error), esito.messaggio) }
                        }
                    }
                    BarraAlta(stato, ::apriWeb)
                }
                MenuBasso(::apriWeb) { menuAltro = true }
            }
        } else conservate.SaveableStateProvider(chiave) {
            Esito(p, schede[chiave] ?: Lettura.InCorso, { ambito.launch { leggiScheda(p, chiave) } }) { dati, _ ->
                val continua = ((home as? Lettura.Pronto)?.dati as? EsitoHome.Pronta)?.home?.continua.orEmpty()
                when (dati) {
                    is SchedaFilm -> {
                        val id = dati.base.id
                        SchermataFilm(dati, segni[chiave] ?: dati.base.visto, continua.firstOrNull { it.film == id }?.punto ?: 0, gesti) { visto ->
                            segna(listOf(chiave), listOf(JSONObject().put("film", id).put("visto", visto)), dati.base.titolo, visto)
                        }
                    }
                    is SchedaSerie -> {
                        val id = dati.base.id
                        val segno = { e: Episodio -> "$chiave/${e.st}/${e.ep}" }
                        SchermataSerie(dati, { st, ep -> continua.firstOrNull { it.serie == id && it.st == st && it.ep == ep }?.punto ?: 0 },
                            { segni[segno(it)] ?: it.visto }, gesti) { episodi, visto ->
                            val corpi = episodi.groupBy { it.st }.map { (st, eps) ->
                                JSONObject().put("serie", id).put("st", st).put("episodi", JSONArray(eps.map { it.ep })).put("visto", visto)
                            }
                            segna(episodi.map(segno), corpi, dati.base.titolo + if (episodi.size == 1) " " + sigla(episodi[0].st, episodi[0].ep) else "", visto)
                        }
                    }
                }
            }
        }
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
                SchermataAssente(if (prefs.getString("mac", null) == null) null else ({ sveglia(); sveglio = true }), riprova, { chiediIndirizzo = true }, sveglio)
            }
        }
    }

    private companion object {
        /** Sopravvive alla schermata: un segno messo un attimo prima di uscire deve arrivare al PC. */
        val SCRITTURE = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    }
}
