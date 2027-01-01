@file:OptIn(ExperimentalLayoutApi::class)

package it.mycinema.app

import androidx.compose.animation.animateColorAsState
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.PagerState
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.SubcomposeLayout
import coil.compose.AsyncImage
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** Cosa può chiedere una schermata. Le schermate non conoscono né la rete né la navigazione. */
class Gesti(
    val apri: (Titolo) -> Unit = {},
    /** Un'altra schermata, con la sua chiave: «film/id», «titolo/serie-12», «persona/5», «calendario», «serie_tv»… */
    val vai: (String) -> Unit = {},
    /** Il punto di ripresa lo decide il PC, che conosce anche gli altri dispositivi. */
    val guardaFilm: (id: String, nome: String) -> Unit = { _, _ -> },
    val guardaEpisodio: (serie: String, st: Int, ep: Int, nome: String) -> Unit = { _, _, _, _ -> },
    val indietro: () -> Unit = {},
    val scarica: (Cosa, titolo: String, sotto: String, poster: String?) -> Unit = { _, _, _, _ -> },
    val scaricati: () -> Unit = {},
    /** Uno scaricamento non ancora finito: chiede se fermarlo. */
    val ferma: (Scaricato) -> Unit = {},
    /** La freccia di una serie: l'episodio toccato (null dalla testata) e la stagione aperta. */
    val scaricaSerie: (SchedaSerie, Episodio?, Stagione) -> Unit = { _, _, _ -> },
    /** Quanti episodi di una serie tenere pronti sul telefono; 0 per smettere. */
    val segui: (serie: String, quanti: Int) -> Unit = { _, _ -> },
    val guardaSu: (Cosa) -> Unit = {},
    /** Dalla copertina di un film collegato: in «Da recuperare», o via da lì. */
    val lista: (ParteSaga, Boolean) -> Unit = { _, _ -> },
    val inLista: (ParteSaga) -> Boolean = { it.inLista },
    val arrivato: (Cosa.Episodio, sigla: String) -> Unit = { _, _ -> },
    val url: (String) -> Unit = {},
    /** Pollice su (1), giù (-1) o tolto (0). */ val giudica: (Titolo, Int) -> Unit = { _, _ -> },
    val coda: (id: String, dentro: Boolean) -> Unit = { _, _ -> },
    val nascondiContinua: (Cosa) -> Unit = {},
)

/** Ciò che arriva dopo la scheda, da internet. */
data class Extra(val cast: List<Persona> = emptyList(), val trailer: String? = null, val dove: List<String> = emptyList(),
    /** Marvel, DC… anche dalle serie e dai titoli che non sono sul PC: nome e titoli. */ val gruppi: List<Pair<String, List<ParteSaga>>> = emptyList())

private val bordoPagina = 16.dp

// ---------------------------------------------------------------- Home
@Composable
fun SchermataHome(home: Home, scopri: Scopri?, gesti: Gesti, nonAggiornata: Boolean = false, stato: LazyListState = rememberLazyListState()) {
    LazyColumn(Modifier.fillMaxSize(), state = stato, contentPadding = PaddingValues(bottom = 24.dp)) {
        item(key = "evidenza") {
            if (home.evidenza.isEmpty()) Spacer(Modifier.height(96.dp)) else Vetrina(home.evidenza, home.punti, gesti)
        }
        if (nonAggiornata) item(key = "avviso") {
            Text(stringResource(R.string.stale), Modifier.padding(horizontal = bordoPagina, vertical = 10.dp), color = Colori.stella, fontSize = 14.sp)
        }
        if (home.continua.isNotEmpty()) item(key = "continua") {
            val chiave = { r: Ripresa -> r.film ?: ("s" + r.serie) }
            // Un titolo appena guardato passa davanti: la fila lo deve mostrare, invece di restare ferma su quelli di prima.
            val fila = rememberLazyListState()
            val primo = chiave(home.continua.first())
            var mostrato by rememberSaveable { mutableStateOf(primo) }
            LaunchedEffect(primo) { if (mostrato != primo) { mostrato = primo; fila.scrollToItem(0) } }
            Fila(stringResource(R.string.continue_watching), stato = fila) {
                items(home.continua, key = chiave) { SchedaRipresa(it, gesti, home.riprese != null) }
            }
        }
        filaTitoli("coda", R.string.queue, home.coda, gesti)
        scopri?.let { s ->
            filaTitoli("consigliati", R.string.for_you, s.consigliati, gesti, "consigliati")
            filaTitoli("online", R.string.popular_online, s.online, gesti)
            filaTitoli("libreria", R.string.popular_library, s.libreria, gesti)
        }
        filaTitoli("uscita", R.string.coming_soon, home.uscita, gesti, "calendario")
        filaTitoli("nuovi", R.string.just_added, home.nuovi, gesti)
        filaTitoli("serie", R.string.series, home.serie, gesti, "tab/serie")
        filaTitoli("anime", R.string.anime, home.anime, gesti, "tab/anime")
        filaTitoli("film", R.string.movies, home.film, gesti, "tab/film")
        if (home.vuota) item(key = "vuota") { Messaggio(stringResource(R.string.library_empty), stringResource(R.string.library_setup_help)) }
    }
}

private fun androidx.compose.foundation.lazy.LazyListScope.filaTitoli(chiave: String, nome: Int, titoli: List<Titolo>, gesti: Gesti, tutti: String? = null) {
    if (titoli.isEmpty()) return
    item(key = chiave) {
        Fila(stringResource(nome), tutti?.let { { gesti.vai(it) } }) {
            items(titoli.take(30), contentType = { "titolo" }) { t -> SchedaTitolo(t, inUscita = chiave == "uscita") { gesti.apri(t) } }
        }
    }
}

@Composable
private fun Fila(nome: String, tutti: (() -> Unit)? = null, stato: LazyListState = rememberLazyListState(), contenuto: androidx.compose.foundation.lazy.LazyListScope.() -> Unit) {
    Column(Modifier.padding(top = 22.dp)) {
        Row(Modifier.fillMaxWidth().padding(start = bordoPagina, end = 6.dp).heightIn(min = 48.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(nome, Modifier.weight(1f).semantics { heading() }, color = Colori.testo, fontSize = 20.sp, fontWeight = FontWeight.Bold)
            if (tutti != null) Box(Modifier.clip(CircleShape).clickable(role = Role.Button, onClickLabel = nome, onClick = tutti).heightIn(min = 48.dp).padding(horizontal = 12.dp), Alignment.Center) {
                Text(stringResource(R.string.all), color = Colori.accento, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
            }
        }
        LazyRow(state = stato, contentPadding = PaddingValues(horizontal = bordoPagina), horizontalArrangement = Arrangement.spacedBy(12.dp), content = contenuto)
    }
}

internal fun immaginiVetrina(t: Titolo) =
    listOfNotNull(t.sfondo, t.poster).filter { it.isNotBlank() }.distinct()

internal val scalaVetrina = ContentScale.Fit

/** L'immagine intera, che sfuma nello sfondo: in alto appena, in basso sotto il testo, e ai lati quando lo schermo è più largo. */
@Composable
private fun ImmagineVetrina(t: Titolo) {
    val percorsi = immaginiVetrina(t)
    var indice by remember(t.id, percorsi) { mutableIntStateOf(0) }
    val corrente = indice
    val url = percorsi.getOrNull(corrente)?.let { LocalImmagine.current(it) }
    val lati = LocalConfiguration.current.screenWidthDp > LARGA_VETRINA
    Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
        Box(Modifier.widthIn(max = LARGA_VETRINA.dp).fillMaxWidth().aspectRatio(16f / 9f).background(Color(0xFF211F2B))
            .drawWithContent {
                drawContent()
                // The page colour laid over the picture: a transparency mask left a black line at the edge.
                val niente = Colori.fondo.copy(alpha = 0f)
                drawRect(Brush.verticalGradient(0f to Colori.fondo, .1f to niente, .55f to niente, .97f to Colori.fondo, 1f to Colori.fondo))
                if (lati) drawRect(Brush.horizontalGradient(0f to Colori.fondo, .14f to niente, .86f to niente, 1f to Colori.fondo))
            }) {
            if (url != null) AsyncImage(model = url, contentDescription = null, modifier = Modifier.fillMaxSize(),
                contentScale = scalaVetrina, onError = { indice = corrente + 1 })
        }
    }
}

/** A title without a page of its own has no key. */
private val Titolo.identita get() = chiave ?: "$tipo/$id/$titolo"
private const val LARGA_VETRINA = 480
/** Quanto il testo sale sulla parte sfumata dell'immagine. */
private val SOPRA_IMMAGINE = 30.dp

internal class CodaCopertine(val disponibili: Set<String>, val dentro: Set<String>, val cambia: (String, Boolean) -> Unit)
internal val LocalCoda = androidx.compose.runtime.staticCompositionLocalOf<CodaCopertine?> { null }

@Composable
internal fun TastoCoda(id: String?, nome: String, modifier: Modifier = Modifier) {
    val coda = LocalCoda.current ?: return
    if (id.isNullOrBlank() || id !in coda.disponibili) return
    val dentro = id in coda.dentro
    val etichetta = stringResource(if (dentro) R.string.queue_remove_name else R.string.queue_add_name) + ", " + nome
    Box(modifier.size(48.dp).clip(CircleShape).clickable(role = Role.Button) { coda.cambia(id, !dentro) }
        .semantics { contentDescription = etichetta }, Alignment.Center) {
        Box(Modifier.size(34.dp).clip(CircleShape).background(if (dentro) Colori.ok else Color.Black.copy(alpha = .76f))
            .border(1.dp, Color.White.copy(alpha = .35f), CircleShape), Alignment.Center) {
            Icon(painterResource(if (dentro) R.drawable.ic_spunta else R.drawable.ic_coda), null,
                Modifier.size(20.dp), tint = if (dentro) Color.Black else Color.White)
        }
    }
}

/**
 * I titoli grandi della Home. Tutte le pagine sono alte uguale, quanto serve al testo più lungo: scorrendo, immagine, pulsanti,
 * puntini e righe sotto restano fermi, anche con i caratteri grandi.
 */
@Composable
internal fun Vetrina(tutti: List<Titolo>, continua: List<Ripresa>, gesti: Gesti) {
    val titoli = remember(tutti) { tutti.distinctBy { it.identita } }
    val pagine = rememberPagerState { titoli.size }
    SubcomposeLayout(Modifier.fillMaxWidth()) { spazio ->
        val libero = spazio.copy(minWidth = 0, minHeight = 0, maxHeight = Constraints.Infinity)
        val alto = titoli.indices.maxOf { i ->
            subcompose(i) { Box(Modifier.clearAndSetSemantics {}) { TestiVetrina(titoli[i], continua, gesti) } }.maxOf { it.measure(libero).height }
        }.toDp()
        val vista = subcompose("pagine") { PagineVetrina(titoli, pagine, alto, continua, gesti) }.map { it.measure(libero) }
        layout(spazio.maxWidth, vista.maxOf { it.height }) { vista.forEach { it.place(0, 0) } }
    }
}

@Composable
private fun PagineVetrina(titoli: List<Titolo>, pagine: PagerState, alto: Dp, continua: List<Ripresa>, gesti: Gesti) = Box {
    // La chiave tiene lo stesso titolo davanti anche quando la Home si rilegge e l'ordine cambia.
    HorizontalPager(pagine, Modifier.fillMaxWidth(), key = { titoli[it].identita }, verticalAlignment = Alignment.Top) { i ->
        val t = titoli[i]
        Box(Modifier.fillMaxWidth().clickable { gesti.apri(t) }.statusBarsPadding().padding(top = 60.dp)) {
            Column {
                ImmagineVetrina(t)
                Spacer(Modifier.height((alto - SOPRA_IMMAGINE).coerceAtLeast(0.dp)))
            }
            Box(Modifier.align(Alignment.BottomStart)) { TestiVetrina(t, continua, gesti) }
        }
    }
    if (titoli.size > 1) Row(Modifier.align(Alignment.BottomCenter).padding(bottom = 12.dp), Arrangement.spacedBy(6.dp)) {
        repeat(titoli.size) { i ->
            val attivo = i == pagine.currentPage
            Box(Modifier.size(if (attivo) 22.dp else 7.dp, 7.dp).clip(CircleShape).background(if (attivo) Color.White else Color.White.copy(alpha = .35f)))
        }
    }
}

@Composable
private fun TestiVetrina(t: Titolo, continua: List<Ripresa>, gesti: Gesti) =
    Column(Modifier.fillMaxWidth().padding(horizontal = 20.dp).padding(bottom = 34.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        motivo(t.motivo)?.let { Text(stringResource(it).uppercase(), color = Colori.accento, fontSize = 12.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.2.sp) }
        Text(t.titolo, Modifier.semantics { heading() }, color = Color.White, fontSize = 32.sp, lineHeight = 36.sp, fontWeight = FontWeight.ExtraBold, maxLines = 2, overflow = TextOverflow.Ellipsis)
        DatiTitolo(t)
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) { AzioniVetrina(t, continua, gesti) }
    }

@Composable
private fun AzioniVetrina(t: Titolo, continua: List<Ripresa>, gesti: Gesti) {
    val ripresa = continua.firstOrNull { if (t.film) it.film == t.id else it.serie == t.id }
    val a = t.azione
    if (!t.online && t.film) Pulsante(if ((ripresa?.punto ?: 0) > 0) stringResource(R.string.resume_at, orologio(ripresa!!.punto)) else stringResource(R.string.watch),
        R.drawable.ic_play, principale = true) { gesti.guardaFilm(t.id, t.titolo) }
    else if (!t.online && a != null) Pulsante(stringResource(if (a.nuovo) R.string.watch_episode else R.string.resume_episode, sigla(a.stVisuale, a.epVisuale)),
        R.drawable.ic_play, principale = true) { gesti.guardaEpisodio(t.id, a.st, a.ep, t.titolo) }
    Pulsante(stringResource(R.string.details)) { gesti.apri(t) }
    if (t.film && !t.online) TastoCoda(t.id, t.titolo)
}

private fun motivo(m: String): Int? = when (m) {
    "Continua a guardare" -> R.string.continue_watching
    "Appena arrivato" -> R.string.just_added
    "Dalla tua libreria" -> R.string.from_library
    "Titoli del momento" -> R.string.trending
    else -> null
}

@Composable
fun DatiTitolo(t: Titolo, durata: Int? = null) {
    FlowRow(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        if (t.voto.isNotEmpty() && t.voto != "0") {
            val voto = stringResource(R.string.rating, t.voto)
            Text("★ " + t.voto, Modifier.semantics { contentDescription = voto }, color = Colori.stella, fontSize = 14.sp, fontWeight = FontWeight.Bold)
        }
        if (t.anno.isNotEmpty()) Text(t.anno, color = Colori.tenue, fontSize = 14.sp)
        if (durata != null && durata > 0) Text(if (durata >= 60) stringResource(R.string.hours_minutes, durata / 60, durata % 60) else stringResource(R.string.minutes, durata), color = Colori.tenue, fontSize = 14.sp)
        if (t.generi.isNotEmpty()) Text(t.generi.take(3).joinToString(" · "), color = Colori.tenue, fontSize = 14.sp)
        if (t.online) Text(stringResource(R.string.not_on_pc), color = Colori.stella, fontSize = 14.sp)
    }
}

@Composable
private fun SchedaRipresa(r: Ripresa, gesti: Gesti, gestibile: Boolean) {
    var menu by remember(r.film, r.serie, r.st, r.ep) { mutableStateOf(false) }
    val guarda = {
        if (r.film != null) gesti.guardaFilm(r.film, r.titolo) else gesti.guardaEpisodio(r.serie!!, r.st, r.ep, r.titolo)
    }
    val scheda = { gesti.apri(Titolo(r.film ?: r.serie!!, if (r.film != null) "film" else "serie", r.titolo, r.poster, r.sfondo, "", "", emptyList(), "", false, 0, 0, 0, "", false, null, null, null)) }
    val descrizione = when {
        !r.puoiGuardare -> stringResource(R.string.details)
        r.punto > 0 -> stringResource(R.string.resume_at, orologio(r.punto))
        r.film != null -> stringResource(R.string.watch)
        else -> stringResource(R.string.watch_episode, sigla(r.stVisuale, r.epVisuale))
    }
    Column(Modifier.width(250.dp)) {
        Box(Modifier.fillMaxWidth().aspectRatio(16 / 9f).clip(RoundedCornerShape(14.dp))
            .clickable(role = Role.Button, onClickLabel = descrizione, onClick = if (r.puoiGuardare) guarda else scheda)) {
            Copertina(r.sfondo ?: r.poster, r.titolo, Modifier.fillMaxSize(), conTitolo = false)
            Box(Modifier.fillMaxSize().background(Brush.verticalGradient(.45f to Color.Transparent, 1f to Color.Black.copy(alpha = .8f))))
            if (r.puoiGuardare) Box(Modifier.align(Alignment.Center).size(52.dp).clip(CircleShape).background(Color.Black.copy(alpha = .55f)).border(1.dp, Color.White.copy(alpha = .5f), CircleShape), Alignment.Center) {
                Icon(painterResource(R.drawable.ic_play), descrizione, Modifier.size(24.dp), tint = Color.White)
            }
            if (gestibile) Box(Modifier.align(Alignment.TopStart).padding(6.dp)) {
                Box(Modifier.size(48.dp).clip(CircleShape).background(Color.Black.copy(alpha = .65f))
                    .clickable(role = Role.Button, onClickLabel = stringResource(R.string.hide_continue)) { menu = true }, Alignment.Center) {
                    Icon(painterResource(R.drawable.ic_altro), stringResource(R.string.hide_continue), Modifier.size(24.dp), tint = Color.White)
                }
                DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                    DropdownMenuItem(text = { Text(stringResource(R.string.hide_continue)) }, onClick = {
                        menu = false
                        gesti.nascondiContinua(r.film?.let { Cosa.Film(it) } ?: Cosa.Episodio(r.serie!!, r.st, r.ep))
                    })
                }
            }
            if (r.puoiGuardare) TastoCoda(r.film, r.titolo, Modifier.align(Alignment.TopEnd))
            if (r.pct > 0) Barra(r.pct, Modifier.align(Alignment.BottomCenter).padding(10.dp))
        }
        Column(Modifier.clip(RoundedCornerShape(10.dp)).clickable(onClick = scheda).fillMaxWidth().heightIn(min = 48.dp).padding(vertical = 8.dp)) {
            Text(r.titolo, color = Colori.testo, fontSize = 15.sp, fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis)
            val sotto = listOfNotNull(if (r.serie != null) sigla(r.stVisuale, r.epVisuale) else null,
                r.resto?.takeIf { it > 0 }?.let { stringResource(R.string.left_min, it) } ?: r.epTitolo.ifEmpty { null })
            Text(sotto.joinToString(" · "), color = Colori.debole, fontSize = 13.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
    }
}

@Composable
fun SchedaTitolo(t: Titolo, inUscita: Boolean = false, larga: Boolean = false, premi: () -> Unit) {
    Column((if (larga) Modifier.fillMaxWidth() else Modifier.width(124.dp)).clip(RoundedCornerShape(12.dp)).clickable(role = Role.Button, onClick = premi)) {
        Box(Modifier.fillMaxWidth().aspectRatio(2 / 3f).clip(RoundedCornerShape(12.dp))) {
            Copertina(t.poster, t.titolo, Modifier.fillMaxSize())
            if (t.film && !t.online) TastoCoda(t.id, t.titolo, Modifier.align(Alignment.BottomEnd).padding(bottom = 10.dp))
            if (t.visto || t.totale > 0 && t.visti >= t.totale) Etichetta(stringResource(R.string.watched), Colori.ok, Modifier.align(Alignment.TopStart).padding(6.dp), Color.Black)
            val pct = if (t.pct > 0) t.pct else if (t.totale > 0 && t.visti in 1 until t.totale) t.visti * 100 / t.totale else 0
            if (pct > 0) Barra(pct, Modifier.align(Alignment.BottomCenter).padding(8.dp))
        }
        Text(t.titolo, Modifier.padding(top = 7.dp), color = Colori.testo, fontSize = 14.sp, fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis)
        val sotto = if (inUscita && t.prossimo != null) sigla(t.prossimo.st, t.prossimo.ep) + " · " + t.prossimo.quando
            else if (!t.film && t.totale > 0) stringResource(R.string.seen_of, t.visti, t.totale) else t.anno
        Text(sotto, Modifier.padding(bottom = 4.dp), color = Colori.debole, fontSize = 12.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
    }
}

// ---------------------------------------------------------------- schede
/** La pagina di un titolo. «Indietro» resta fermo in alto e, scorrendo, niente passa sotto l'orologio e la batteria. */
@Composable
internal fun PaginaScheda(indietro: () -> Unit, contenuto: androidx.compose.foundation.lazy.LazyListScope.() -> Unit) = Box(Modifier.fillMaxSize()) {
    val stato = rememberLazyListState()
    val sceso by remember { derivedStateOf { stato.firstVisibleItemIndex > 0 || stato.firstVisibleItemScrollOffset > 120 } }
    LazyColumn(Modifier.fillMaxSize(), state = stato, contentPadding = PaddingValues(bottom = 24.dp), content = contenuto)
    Box(Modifier.fillMaxWidth().background(if (sceso) Colori.fondo.copy(alpha = .94f) else Color.Transparent).statusBarsPadding().padding(horizontal = 8.dp, vertical = if (sceso) 2.dp else 8.dp)) {
        PulsanteIcona(R.drawable.ic_indietro, stringResource(R.string.back), premi = indietro)
    }
}

@Composable
fun TestaScheda(t: Titolo, tipo: String, durata: Int?, gesti: Gesti, azioni: @Composable () -> Unit) {
    // Telefono in orizzontale: titolo e pulsanti devono vedersi senza scorrere.
    val bassa = LocalConfiguration.current.screenHeightDp < 480
    var estesa by rememberSaveable(t.id) { mutableStateOf(false) }
    Box {
        Copertina(t.sfondo ?: t.poster, t.titolo, Modifier.fillMaxWidth().height(if (bassa) 190.dp else 320.dp), conTitolo = false)
        Box(Modifier.fillMaxWidth().height(if (bassa) 191.dp else 321.dp).background(Brush.verticalGradient(0f to Colori.fondo.copy(alpha = .78f), .4f to Color.Transparent, 1f to Colori.fondo)))
        Column(Modifier.padding(horizontal = bordoPagina).padding(top = if (bassa) 76.dp else 196.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
            Row(horizontalArrangement = Arrangement.spacedBy(14.dp), verticalAlignment = Alignment.Bottom) {
                Copertina(t.poster, t.titolo, Modifier.width(if (bassa) 72.dp else 112.dp).aspectRatio(2 / 3f).clip(RoundedCornerShape(12.dp)).border(1.dp, Colori.bordo, RoundedCornerShape(12.dp)))
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(7.dp)) {
                    Text(tipo.uppercase(), color = Colori.accento, fontSize = 12.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.2.sp)
                    Text(t.titolo, Modifier.semantics { heading() }, color = Color.White, fontSize = 25.sp, lineHeight = 29.sp, fontWeight = FontWeight.ExtraBold, maxLines = 4, overflow = TextOverflow.Ellipsis)
                    DatiTitolo(t, durata)
                }
            }
            azioni()
            if (t.trama.isNotEmpty()) Text(t.trama, Modifier.clickable { estesa = !estesa }, color = Colori.tenue, fontSize = 15.sp, lineHeight = 22.sp,
                maxLines = if (estesa) Int.MAX_VALUE else 4, overflow = TextOverflow.Ellipsis)
        }
    }
}

@Composable
fun SchermataFilm(f: SchedaFilm, visto: Boolean, punto: Int, gesti: Gesti, extra: Extra = Extra(), scarico: Scaricato? = null, segna: (Boolean) -> Unit) {
    val cosa = Cosa.Film(f.base.id)
    PaginaScheda(gesti.indietro) {
        item {
            TestaScheda(f.base, stringResource(R.string.movies) + if (visto) " · " + stringResource(R.string.watched) else "", f.durata, gesti) {
                Pulsante(if (punto > 0) stringResource(R.string.resume_at, orologio(punto)) else stringResource(R.string.watch), R.drawable.ic_play, principale = true, modifier = Modifier.fillMaxWidth()) { gesti.guardaFilm(f.base.id, f.base.titolo) }
                Row(Modifier.fillMaxWidth()) {
                    AzioneScarica(scarico, gesti) { gesti.scarica(cosa, f.base.titolo, f.base.anno, f.base.poster) }
                    Azione(R.drawable.ic_spunta, stringResource(R.string.watched), stringResource(if (visto) R.string.watched else R.string.mark_watched), if (visto) Colori.ok else Colori.testo) { segna(!visto) }
                    extra.trailer?.let { Azione(R.drawable.ic_play, stringResource(R.string.trailer)) { gesti.url(it) } }
                    Azione(R.drawable.ic_dispositivi, stringResource(R.string.on_other), stringResource(R.string.watch_on)) { gesti.guardaSu(cosa) }
                }
                Row(Modifier.fillMaxWidth()) {
                    Azione(R.drawable.ic_coda, stringResource(R.string.queue_add), stringResource(if (f.inCoda) R.string.queue_remove_name else R.string.queue_add_name), if (f.inCoda) Colori.accento else Colori.testo) { gesti.coda(f.base.id, !f.inCoda) }
                    Pollici(f.base, f.giudizio, gesti)
                }
            }
        }
        item { Dove(extra.dove) }
        if (f.parti.isNotEmpty()) item { FilaFilm(f.saga.orEmpty(), f.parti, gesti) }
        if (f.collegati.isNotEmpty()) item { FilaFilm(f.universo.orEmpty(), f.collegati, gesti) }
        if (f.altre.isNotEmpty()) item { FilaFilm(f.nomeAltre.orEmpty(), f.altre, gesti) }
        if (extra.cast.isNotEmpty()) { sezione(R.string.cast); item { FilaPersone(extra.cast, gesti.vai) } }
    }
}

/** I film di una saga o di un universo, in ordine di uscita. */
@Composable
internal fun FilaFilm(nome: String, parti: List<ParteSaga>, gesti: Gesti) {
    Column {
        Fila(nome) {
            items(parti) { p ->
                Column(Modifier.width(124.dp).clip(RoundedCornerShape(12.dp)).then(
                    if (p.questo || p.chiave == null) Modifier else Modifier.clickable(role = Role.Button) { gesti.vai(p.chiave) })) {
                    Box(Modifier.fillMaxWidth().aspectRatio(2 / 3f).clip(RoundedCornerShape(12.dp))) {
                        Copertina(p.poster, p.titolo, Modifier.fillMaxSize())
                        val spento = !p.hai && !p.visto && !p.questo
                        if (spento) Box(Modifier.fillMaxSize().background(Colori.fondo.copy(alpha = .55f)))
                        val m = Modifier.align(Alignment.TopStart).padding(6.dp)
                        if (p.questo) Etichetta(stringResource(R.string.this_title), Colori.accento, m, Color.Black)
                        else if (p.prossimo) Etichetta(stringResource(R.string.up_next), Colori.accento, m, Color.Black)
                        else if (p.visto) Etichetta(stringResource(R.string.watched), Colori.ok, m, Color.Black)
                        else if (!p.hai) Etichetta(stringResource(R.string.not_on_pc), modifier = m)
                        if (p.hai && !p.serie && !p.questo && p.chiave?.startsWith("film/") == true)
                            TastoCoda(p.chiave.substringAfter('/'), p.titolo, Modifier.align(Alignment.BottomEnd))
                        if (spento && p.voce != null) {
                            val c_e = gesti.inLista(p)
                            val azione = stringResource(if (c_e) R.string.in_list_remove else R.string.add_to_list) + ", " + p.titolo
                            Box(Modifier.align(Alignment.BottomEnd).size(48.dp).clickable(role = Role.Checkbox) { gesti.lista(p, !c_e) }.semantics { contentDescription = azione }, Alignment.Center) {
                                Box(Modifier.size(32.dp).clip(CircleShape).background(if (c_e) Colori.ok else Color.Black.copy(alpha = .65f)).border(1.dp, Color.White.copy(alpha = .28f), CircleShape), Alignment.Center) {
                                    Icon(painterResource(if (c_e) R.drawable.ic_spunta else R.drawable.ic_piu), null, Modifier.size(17.dp), tint = if (c_e) Color.Black else Color.White)
                                }
                            }
                        }
                    }
                    Text(p.titolo, Modifier.padding(top = 7.dp), color = Colori.testo, fontSize = 14.sp, fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    Text(p.anno + if (p.serie) " · " + stringResource(R.string.series) else "", color = Colori.debole, fontSize = 12.sp)
                }
            }
        }
        Text(stringResource(R.string.saga_of, parti.count { it.hai || it.questo }, parti.size), Modifier.padding(horizontal = bordoPagina, vertical = 8.dp), color = Colori.debole, fontSize = 13.sp)
    }
}

/** Un'azione della scheda: icona e nome sotto, tutte su una riga. [nome] è quello che legge TalkBack. */
@Composable
private fun RowScope.Azione(icona: Int, testo: String, nome: String = testo, colore: Color = Colori.testo, premi: () -> Unit) = Azione(testo, nome, premi) { Icon(painterResource(icona), null, Modifier.size(24.dp), tint = colore) }

@Composable
private fun RowScope.Azione(testo: String, nome: String, premi: () -> Unit, figura: @Composable () -> Unit) =
    Column(Modifier.weight(1f).clip(RoundedCornerShape(14.dp)).clickable(role = Role.Button, onClick = premi).semantics { contentDescription = nome }.heightIn(min = 60.dp).padding(horizontal = 2.dp, vertical = 8.dp),
        Arrangement.spacedBy(6.dp, Alignment.CenterVertically), Alignment.CenterHorizontally) {
        figura()
        Text(testo, Modifier.clearAndSetSemantics { }, color = Colori.tenue, fontSize = 12.sp, lineHeight = 15.sp, fontWeight = FontWeight.SemiBold, maxLines = 2, textAlign = TextAlign.Center, overflow = TextOverflow.Ellipsis)
    }

/** Serve ai consigli. Di nuovo sullo stesso pollice: si toglie. */
@Composable
private fun RowScope.Pollici(t: Titolo, giudizio: Int, gesti: Gesti) {
    if (t.tmdb == null) return
    listOf(Triple(1, R.drawable.ic_pollice_su, R.string.like), Triple(-1, R.drawable.ic_pollice_giu, R.string.dislike)).forEach { (v, icona, nome) ->
        Azione(icona, stringResource(nome), colore = if (giudizio == v) Colori.accento else Colori.testo) { gesti.giudica(t, if (giudizio == v) 0 else v) }
    }
}

@Composable
private fun RowScope.AzioneScarica(s: Scaricato?, gesti: Gesti, scarica: () -> Unit) = when (s?.stato) {
    null, Scaricato.Stato.FALLITO -> Azione(R.drawable.ic_scarica, stringResource(R.string.download), premi = scarica)
    Scaricato.Stato.PRONTO -> Azione(R.drawable.ic_scarica, stringResource(R.string.on_phone), colore = Colori.ok, premi = gesti.scaricati)
    else -> Azione("${s.percentuale}%", stringResource(R.string.stop_download, s.titolo), { gesti.ferma(s) }) {
        CircularProgressIndicator({ (s.percentuale / 100f).coerceAtLeast(.03f) }, Modifier.size(24.dp), color = Colori.accento, trackColor = Colori.vetro, strokeWidth = 3.dp)
    }
}

/** Fermare uno scaricamento, o tutti quelli non ancora finiti ([aperti] li conta). */
@Composable
fun FermaScarico(s: Scaricato, aperti: Int, uno: () -> Unit, tutti: () -> Unit, continua: () -> Unit) = Column(Modifier.fillMaxWidth().padding(horizontal = 20.dp).padding(bottom = 28.dp), Arrangement.spacedBy(12.dp)) {
    Text(listOf(s.titolo, s.sotto).filter { it.isNotEmpty() }.joinToString(" "), Modifier.semantics { heading() }, color = Colori.testo, fontSize = 19.sp, fontWeight = FontWeight.Bold)
    Pulsante(stringResource(R.string.cancel_download), R.drawable.ic_chiudi, principale = true, modifier = Modifier.fillMaxWidth(), premi = uno)
    if (aperti > 1) Pulsante(stringResource(R.string.cancel_all_downloads, aperti), modifier = Modifier.fillMaxWidth(), premi = tutti)
    Pulsante(stringResource(R.string.keep_downloading), modifier = Modifier.fillMaxWidth(), premi = continua)
}

/** Una serie, l'episodio toccato (se c'è) e la stagione aperta: da qui si decide che cosa scaricare. */
class SceltaScarico(val serie: SchedaSerie, val episodio: Episodio?, val stagione: Stagione) {
    fun sotto(e: Episodio) = sigla(stagione.n.takeIf { e in stagione.episodi } ?: e.st, e.n) + if (e.titolo.isEmpty()) "" else " · " + e.titolo
}

/** Spegnere il PC o metterlo a riposo: la domanda, i motivi per cui è occupato, o il minuto già partito. */
@Composable
fun ChiediArresto(titolo: String, motivi: List<String>, si: String, fai: () -> Unit, no: String, chiudi: () -> Unit) = Column(Modifier.fillMaxWidth().padding(horizontal = 20.dp).padding(bottom = 28.dp), Arrangement.spacedBy(12.dp)) {
    Text(titolo, Modifier.semantics { heading() }, color = Colori.testo, fontSize = 19.sp, fontWeight = FontWeight.Bold)
    motivi.forEach { Text(it, color = Colori.tenue, fontSize = 15.sp, lineHeight = 21.sp) }
    Pulsante(si, principale = motivi.isEmpty(), modifier = Modifier.fillMaxWidth(), premi = fai)
    Pulsante(no, modifier = Modifier.fillMaxWidth(), premi = chiudi)
}

/** Gli altri telefoni di casa: lo stesso scaricamento parte anche lì. */
@Composable
fun AncheSu(telefoni: List<Pair<String, String>>, scelti: Set<String>, cambia: (Set<String>) -> Unit) {
    if (telefoni.isEmpty()) return
    Text(stringResource(R.string.also_download), Modifier.padding(top = 4.dp), color = Colori.testo, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
    Riga(Modifier.horizontalScroll(rememberScrollState())) { telefoni.forEach { (id, nome) -> Pastiglia(nome, id in scelti) { cambia(if (id in scelti) scelti - id else scelti + id) } } }
}

@Composable
fun ScegliTaglia(x: SceltaTaglia, altri: @Composable () -> Unit = {}, scegli: (Taglia) -> Unit) = Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp).padding(bottom = 28.dp), Arrangement.spacedBy(12.dp)) {
    Text(listOf(x.titolo, x.sotto).filter { it.isNotEmpty() }.joinToString(" "), Modifier.semantics { heading() }, color = Colori.testo, fontSize = 19.sp, fontWeight = FontWeight.Bold)
    x.taglie.forEachIndexed { n, t ->
        val nome = stringResource(when (t.qualita) { Qualita.ADATTA -> R.string.size_fit; Qualita.MASSIMA -> R.string.size_max; Qualita.ORIGINALE -> R.string.size_original })
        Pulsante(nome + " · " + (if (t.largo > 0) stringResource(R.string.about, peso(t.byte)) else peso(t.byte)), if (n == 0) R.drawable.ic_scarica else null, principale = n == 0, modifier = Modifier.fillMaxWidth()) { scegli(t) }
    }
    altri()
    Text(stringResource(R.string.size_help), color = Colori.debole, fontSize = 13.sp, lineHeight = 18.sp)
}

/** Come arrivano gli episodi presi insieme: si vede e si cambia prima di partire. [taglie]: quelle del primo episodio, null se il PC non ha ancora risposto. */
@Composable
fun QualitaStagione(attuale: Qualita, taglie: List<Taglia>?, quanti: Int, cambia: (Qualita) -> Unit) {
    Text(stringResource(R.string.season_quality), Modifier.padding(top = 4.dp), color = Colori.testo, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
    Riga(Modifier.horizontalScroll(rememberScrollState())) {
        listOf(Qualita.ADATTA to R.string.size_fit, Qualita.MASSIMA to R.string.size_max, Qualita.ORIGINALE to R.string.size_original)
            .filter { (q, _) -> q != Qualita.MASSIMA || q == attuale || taglie?.any { it.qualita == q } == true }.forEach { (q, nome) -> Pastiglia(stringResource(nome), q == attuale) { cambia(q) } }
    }
    val t = taglie?.let { l -> l.firstOrNull { it.qualita == attuale } ?: l.first() } ?: return
    Text(listOfNotNull(if (t.qualita != attuale) stringResource(R.string.no_lighter) else null, if (t.byte > 0) stringResource(R.string.season_weight, peso(t.byte), peso(t.byte * quanti)) else null).joinToString(" "),
        color = Colori.debole, fontSize = 13.sp, lineHeight = 18.sp)
}

@Composable
fun ScegliScarico(x: SceltaScarico, mancano: Int, pronti: Int, uno: (Episodio) -> Unit, stagione: () -> Unit, segui: (Int) -> Unit, scaricati: () -> Unit, daQui: List<Episodio> = emptyList(), altri: @Composable () -> Unit = {}, qualita: @Composable () -> Unit = {}, resto: () -> Unit = {}) =
    Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp).padding(bottom = 28.dp), Arrangement.spacedBy(12.dp)) {
        Text(x.serie.base.titolo, Modifier.semantics { heading() }, color = Colori.testo, fontSize = 19.sp, fontWeight = FontWeight.Bold)
        x.episodio?.let { e -> Pulsante(stringResource(R.string.only_this, sigla(x.stagione.n, e.n)), R.drawable.ic_scarica, principale = true, modifier = Modifier.fillMaxWidth()) { uno(e) } }
        if (daQui.isNotEmpty() && daQui.size < mancano) Pulsante(stringResource(R.string.rest_of_season, sigla(x.stagione.n, daQui.first().n), daQui.size), R.drawable.ic_scarica, modifier = Modifier.fillMaxWidth(), premi = resto)
        if (mancano > 0) Pulsante(stringResource(R.string.whole_season, mancano), R.drawable.ic_scarica, modifier = Modifier.fillMaxWidth(), premi = stagione)
        if (mancano > 0) qualita()
        altri()
        if (x.serie.daVedere != null) {
            Text(stringResource(R.string.keep_ready), Modifier.padding(top = 6.dp), color = Colori.testo, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
            Text(stringResource(R.string.keep_ready_help), color = Colori.debole, fontSize = 13.sp, lineHeight = 18.sp)
            Riga(Modifier.horizontalScroll(rememberScrollState())) {
                listOf(0, 1, 3, 5, 10).forEach { n -> Pastiglia(if (n == 0) stringResource(R.string.no) else n.toString(), n == pronti) { segui(n) } }
            }
        }
        Text(stringResource(R.string.go_downloads), Modifier.clip(RoundedCornerShape(8.dp)).clickable(role = Role.Button, onClick = scaricati).padding(vertical = 12.dp), color = Colori.accento, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
    }

@Composable
fun SchermataSerie(s: SchedaSerie, punto: (st: Int, ep: Int) -> Int, visto: (Episodio) -> Boolean, gesti: Gesti, extra: Extra = Extra(), scarico: (Episodio) -> Scaricato? = { null }, pronti: Int = 0,
                   mancanti: ((List<Episodio>) -> Unit)? = null, segna: (List<Episodio>, Boolean) -> Unit) {
    val iniziale = s.daVedere?.st?.takeIf { st -> s.stagioni.any { it.n == st } } ?: s.stagioni.firstOrNull()?.n ?: 0
    var scelta by rememberSaveable(s.base.id) { mutableIntStateOf(iniziale) }
    val stagione = s.stagioni.firstOrNull { it.n == scelta } ?: s.stagioni.firstOrNull()
    val usciti = stagione?.episodi?.filter { !it.arrivo }.orEmpty()
    val tuttaVista = usciti.isNotEmpty() && usciti.all(visto)
    PaginaScheda(gesti.indietro) {
        item(key = "testa") {
            TestaScheda(s.base, stringResource(if (s.base.tipo == "anime") R.string.anime else R.string.series) + if (s.archiviata) " · " + stringResource(R.string.not_on_pc) else "", null, gesti) {
                s.mancaPrima?.let { m ->
                    Text(stringResource(R.string.next_missing, sigla(m.st, m.ep)) + (s.daVedere?.takeIf { m.quanti > 1 }?.let { " " + sigla(it.st, it.ep) + ": " + stringResource(R.string.missing_count_before, m.quanti) + "." } ?: ""),
                        Modifier.padding(bottom = 8.dp), color = Colori.tenue, fontSize = 15.sp)
                }
                s.daVedere?.let { d ->
                    val da = punto(d.stFile, d.epFile)
                    Pulsante(stringResource(if (d.aMeta) R.string.resume_episode else if (s.mancaPrima != null) R.string.watch_episode_anyway else R.string.watch_episode, sigla(d.st, d.ep)) + if (da > 0) " · " + orologio(da) else "",
                        R.drawable.ic_play, principale = s.mancaPrima == null, modifier = Modifier.fillMaxWidth()) { gesti.guardaEpisodio(s.base.id, d.stFile, d.epFile, s.base.titolo) }
                }
                Row(Modifier.fillMaxWidth()) {
                    if (!s.archiviata && stagione != null) Azione(R.drawable.ic_scarica, if (pronti > 0) stringResource(R.string.next_n, pronti) else stringResource(R.string.download), stringResource(R.string.download_choose), if (pronti > 0) Colori.accento else Colori.testo) { gesti.scaricaSerie(s, null, stagione) }
                    if (!s.archiviata && usciti.isNotEmpty()) Azione(R.drawable.ic_spunta, stringResource(R.string.season_watched), stringResource(if (tuttaVista) R.string.unmark_season else R.string.mark_season), if (tuttaVista) Colori.ok else Colori.testo) { segna(usciti, !tuttaVista) }
                    extra.trailer?.let { Azione(R.drawable.ic_play, stringResource(R.string.trailer)) { gesti.url(it) } }
                    s.daVedere?.let { d -> Azione(R.drawable.ic_dispositivi, stringResource(R.string.on_other), stringResource(R.string.watch_on)) { gesti.guardaSu(Cosa.Episodio(s.base.id, d.stFile, d.epFile)) } }
                }
                if (s.storia || s.base.tmdb != null) Row(Modifier.fillMaxWidth()) {
                    if (s.storia) Azione(R.drawable.ic_storia, stringResource(R.string.story_short), stringResource(R.string.story)) { gesti.vai("storia/" + s.base.id) }
                    Pollici(s.base, s.giudizio, gesti)
                }
            }
        }
        item(key = "dove") { Dove(extra.dove) }
        item(key = "stagioni") {
            LazyRow(Modifier.padding(top = 20.dp, bottom = 6.dp), contentPadding = PaddingValues(horizontal = bordoPagina), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                items(s.stagioni, key = { it.n }) { st ->
                    val attiva = st.n == stagione?.n
                    val forma = RoundedCornerShape(14.dp)
                    Column(Modifier.clip(forma).background(if (attiva) Colori.accento.copy(alpha = .18f) else Colori.vetro).border(1.dp, if (attiva) Colori.accento else Colori.bordo, forma)
                        .clickable(role = Role.Tab) { scelta = st.n }.semantics { selected = attiva }.padding(horizontal = 14.dp, vertical = 9.dp)) {
                        Text(nomeStagione(st.n), color = Colori.testo, fontSize = 15.sp, fontWeight = FontWeight.Bold)
                        Text(if (st.totale == 0) stringResource(R.string.coming_soon) else stringResource(R.string.seen_of, st.episodi.count(visto), st.totale), color = Colori.debole, fontSize = 12.sp)
                    }
                }
            }
        }
        if (!s.archiviata && usciti.isNotEmpty()) item(key = "aiuto") { Text(stringResource(R.string.hold_episode), Modifier.padding(horizontal = bordoPagina, vertical = 6.dp), color = Colori.debole, fontSize = 13.sp) }
        items(stagione?.episodi.orEmpty(), key = { "${it.st}x${it.ep}" }) { e -> RigaEpisodio(e, visto(e), s, gesti, scarico(e), segna) }
        val assenti = usciti.filter { !it.hai && !visto(it) }
        if (mancanti != null && assenti.isNotEmpty()) item(key = "mancanti") { Pulsante(stringResource(R.string.add_missing, assenti.size), modifier = Modifier.fillMaxWidth().padding(horizontal = bordoPagina, vertical = 10.dp)) { mancanti(assenti) } }
        extra.gruppi.forEach { (nome, parti) -> item(key = "gruppo $nome") { FilaFilm(nome, parti, gesti) } }
        if (extra.cast.isNotEmpty()) { sezione(R.string.cast); item(key = "cast") { FilaPersone(extra.cast, gesti.vai) } }
    }
}

@Composable
private fun nomeStagione(n: Int) = if (n == 0) stringResource(R.string.specials) else stringResource(R.string.season, n)

@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun RigaEpisodio(e: Episodio, visto: Boolean, s: SchedaSerie, gesti: Gesti, scarico: Scaricato?, segna: (List<Episodio>, Boolean) -> Unit) {
    val nome = e.titolo.ifEmpty { stringResource(R.string.episode, e.n) }
    val giocabile = e.hai && !s.archiviata
    val segnabile = !s.archiviata && !e.arrivo
    var altro by remember { mutableStateOf(false) }
    Box {
    if (segnabile) DropdownMenu(altro, { altro = false }) {
        val numero = sigla(s.stagioni.firstOrNull { x -> e in x.episodi }?.n ?: e.st, e.n)
        DropdownMenuItem({ Column {
            Text(stringResource(R.string.arrived_here), fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
            Text(stringResource(R.string.arrived_here_help), color = Colori.debole, fontSize = 13.sp)
        } }, { altro = false; gesti.arrivato(Cosa.Episodio(s.base.id, e.st, e.ep), numero) })
    }
    Row(Modifier.fillMaxWidth().then(if (giocabile || segnabile) Modifier.combinedClickable(role = Role.Button, onLongClickLabel = stringResource(R.string.more_choices), onLongClick = { altro = segnabile }) {
        if (giocabile) gesti.guardaEpisodio(s.base.id, e.st, e.ep, s.base.titolo) else altro = segnabile
    } else Modifier)
        .padding(start = bordoPagina, end = 8.dp, top = 9.dp, bottom = 9.dp), Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
        Box(Modifier.width(132.dp).aspectRatio(16 / 9f).clip(RoundedCornerShape(10.dp))) {
            Copertina(e.immagine, nome, Modifier.fillMaxSize(), conTitolo = false)
            if (!e.hai) Box(Modifier.fillMaxSize().background(Colori.fondo.copy(alpha = .5f)))
            Etichetta(e.n.toString(), modifier = Modifier.align(Alignment.TopStart).padding(5.dp))
            if (giocabile) Icon(painterResource(R.drawable.ic_play), null, Modifier.align(Alignment.Center).size(26.dp), tint = Color.White.copy(alpha = .9f))
            if (e.pct > 0 && !visto) Contorno(e.pct, 10.dp, Modifier.matchParentSize())
        }
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
            Text(nome, color = if (e.hai) Colori.testo else Colori.debole, fontSize = 15.sp, fontWeight = FontWeight.SemiBold, maxLines = 2, overflow = TextOverflow.Ellipsis)
            val stato = when {
                e.arrivo -> if (e.data.isEmpty()) stringResource(R.string.coming_unknown) else stringResource(R.string.coming, e.data)
                !e.hai -> stringResource(R.string.missing)
                e.pct > 0 && !visto && (e.resto ?: 0) > 0 -> stringResource(R.string.left_min, e.resto!!)
                (e.durata ?: 0) > 0 -> stringResource(R.string.minutes, e.durata!!)
                else -> e.data
            }
            if (stato.isNotEmpty()) Text(stato, color = if (e.arrivo) Colori.stella else Colori.debole, fontSize = 13.sp)
            if (e.trama.isNotEmpty() && e.hai) Text(e.trama, color = Colori.debole, fontSize = 13.sp, lineHeight = 17.sp, maxLines = 2, overflow = TextOverflow.Ellipsis)
        }
        if (giocabile) when (scarico?.stato) {
            null, Scaricato.Stato.FALLITO -> {
                val azione = stringResource(R.string.download) + ", " + nome
                Box(Modifier.size(40.dp).clip(CircleShape).clickable(role = Role.Button) { s.stagioni.firstOrNull { x -> e in x.episodi }?.let { gesti.scaricaSerie(s, e, it) } }.semantics { contentDescription = azione }, Alignment.Center) {
                    Icon(painterResource(R.drawable.ic_scarica), null, Modifier.size(20.dp), tint = Colori.debole)
                }
            }
            Scaricato.Stato.PRONTO -> Icon(painterResource(R.drawable.ic_scarica), stringResource(R.string.on_phone), Modifier.padding(10.dp).size(20.dp), tint = Colori.ok)
            else -> {   // il quadratino dentro il cerchio: toccandolo si ferma
                val azione = stringResource(R.string.stop_download, nome)
                Box(Modifier.size(40.dp).clip(CircleShape).clickable(role = Role.Button) { gesti.ferma(scarico) }.semantics { contentDescription = azione }, Alignment.Center) {
                    CircularProgressIndicator({ (scarico.percentuale / 100f).coerceAtLeast(.03f) }, Modifier.size(24.dp), color = Colori.accento, trackColor = Colori.vetro, strokeWidth = 2.5.dp)
                    Box(Modifier.size(8.dp).clip(RoundedCornerShape(2.dp)).background(Colori.testo))
                }
            }
        }
        if (!s.archiviata && !e.arrivo) {
            val azione = stringResource(if (visto) R.string.mark_unwatched else R.string.mark_watched) + ", " + nome
            Box(Modifier.size(48.dp).clip(CircleShape).clickable(role = Role.Checkbox) { segna(listOf(e), !visto) }.semantics { contentDescription = azione }, Alignment.Center) {
                Box(Modifier.size(28.dp).clip(CircleShape).then(if (visto) Modifier.background(Colori.ok) else Modifier.border(1.5.dp, Colori.debole, CircleShape)), Alignment.Center) {
                    Icon(painterResource(R.drawable.ic_spunta), null, Modifier.size(17.dp), tint = if (visto) Color.Black else Colori.debole)
                }
            }
        }
    }
    }
}

// ---------------------------------------------------------------- collegamento e attese
@Composable
fun Attesa(testo: String = "") = Column(Modifier.fillMaxSize(), Arrangement.spacedBy(18.dp, Alignment.CenterVertically), Alignment.CenterHorizontally) {
    CircularProgressIndicator(color = Colori.accento)
    if (testo.isNotEmpty()) Text(testo, Modifier.padding(horizontal = 32.dp), color = Colori.tenue, fontSize = 15.sp, textAlign = TextAlign.Center)
}

@Composable
fun Messaggio(titolo: String, testo: String, azioni: @Composable () -> Unit = {}) =
    Column(Modifier.fillMaxWidth().padding(28.dp), Arrangement.spacedBy(14.dp), Alignment.CenterHorizontally) {
        Text(titolo, Modifier.semantics { heading() }, color = Colori.testo, fontSize = 24.sp, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center)
        if (testo.isNotEmpty()) Text(testo, color = Colori.tenue, fontSize = 15.sp, lineHeight = 22.sp, textAlign = TextAlign.Center)
        azioni()
    }

@Composable
fun SchermataAssente(sveglia: (() -> Unit)?, riprova: () -> Unit, indirizzo: () -> Unit, attesa: Boolean = false, scaricati: (() -> Unit)? = null) =
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()), Arrangement.Center) {
        Messaggio(stringResource(R.string.offline_title), stringResource(R.string.offline_help)) {
            if (attesa) {
                CircularProgressIndicator(color = Colori.accento)
                Text(stringResource(R.string.waking), color = Colori.tenue, fontSize = 14.sp, textAlign = TextAlign.Center)
            }
            if (sveglia != null && !attesa) Pulsante(stringResource(R.string.wake), principale = true, modifier = Modifier.fillMaxWidth(), premi = sveglia)
            if (scaricati != null) { Text(stringResource(R.string.offline_home), color = Colori.tenue, fontSize = 14.sp, textAlign = TextAlign.Center); Pulsante(stringResource(R.string.downloads), R.drawable.ic_scarica, principale = true, modifier = Modifier.fillMaxWidth(), premi = scaricati) }
            Pulsante(stringResource(R.string.retry), principale = sveglia == null && scaricati == null, modifier = Modifier.fillMaxWidth(), premi = riprova)
            Pulsante(stringResource(R.string.change_address), modifier = Modifier.fillMaxWidth(), premi = indirizzo)
        }
    }

/** Serve sia per l'indirizzo sia per il PIN: logo, spiegazione, un campo, un pulsante. */
@Composable
fun SchermataModulo(titolo: String, testo: String, campo: String, pulsante: String, iniziale: String = "", pin: Boolean = false,
                    errore: String = "", inCorso: Boolean = false, annulla: (() -> Unit)? = null, conferma: (String) -> Unit) {
    var valore by rememberSaveable { mutableStateOf(iniziale) }
    val invia = { if (!inCorso && valore.isNotBlank()) conferma(valore.trim()) }
    LaunchedEffect(inCorso) { if (pin && !inCorso && errore.isNotEmpty()) valore = "" }   // PIN sbagliato: si riscrive senza cancellare
    Column(Modifier.fillMaxSize().background(Brush.verticalGradient(0f to Color(0xFF0B3430), .5f to Colori.fondo)).imePadding().navigationBarsPadding()
        .verticalScroll(rememberScrollState()).padding(28.dp), Arrangement.spacedBy(16.dp, Alignment.CenterVertically), Alignment.CenterHorizontally) {
        androidx.compose.foundation.Image(painterResource(R.drawable.logo), null, Modifier.size(84.dp))
        Text(titolo, Modifier.semantics { heading() }, color = Colori.testo, fontSize = 27.sp, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center)
        Text(testo, color = Colori.tenue, fontSize = 15.sp, lineHeight = 22.sp, textAlign = TextAlign.Center)
        OutlinedTextField(
            value = valore, onValueChange = { valore = it }, label = { Text(campo) }, singleLine = true, modifier = Modifier.widthIn(max = 420.dp).fillMaxWidth(),
            textStyle = if (pin) TextStyle(fontSize = 26.sp, letterSpacing = 8.sp, textAlign = TextAlign.Center) else TextStyle(fontSize = 16.sp),
            visualTransformation = if (pin) PasswordVisualTransformation() else VisualTransformation.None,
            keyboardOptions = KeyboardOptions(keyboardType = if (pin) KeyboardType.NumberPassword else KeyboardType.Uri, imeAction = ImeAction.Go),
            keyboardActions = KeyboardActions(onGo = { invia() }), isError = errore.isNotEmpty(),
            supportingText = if (errore.isEmpty()) null else { { Text(errore, fontSize = 14.sp) } },
        )
        if (inCorso) CircularProgressIndicator(color = Colori.accento)
        else Pulsante(pulsante, principale = true, modifier = Modifier.widthIn(max = 420.dp).fillMaxWidth(), premi = invia)
        if (annulla != null) Pulsante(stringResource(if (pin) R.string.change_address else R.string.cancel), modifier = Modifier.widthIn(max = 420.dp).fillMaxWidth(), premi = annulla)
    }
}

// ---------------------------------------------------------------- menu
@Composable
fun BarraAlta(stato: LazyListState, notifiche: Int, vai: (String) -> Unit) {
    // Sopra la vetrina è trasparente; scorrendo diventa piena, così non si confonde con le copertine.
    val scorsa by remember(stato) { derivedStateOf { stato.firstVisibleItemIndex > 0 || stato.firstVisibleItemScrollOffset > 300 } }
    val fondo by animateColorAsState(Colori.fondo.copy(alpha = if (scorsa) .97f else 0f), label = "barra")
    Row(Modifier.fillMaxWidth().background(fondo).statusBarsPadding().padding(start = bordoPagina, end = 8.dp, top = 4.dp, bottom = 4.dp), Arrangement.spacedBy(8.dp), Alignment.CenterVertically) {
        Text("CineFresh", Modifier.weight(1f), color = Color.White, fontSize = 21.sp, fontWeight = FontWeight.ExtraBold)
        PulsanteIcona(R.drawable.ic_cerca, stringResource(R.string.search)) { vai("cerca") }
        Box {
            PulsanteIcona(R.drawable.ic_campana, stringResource(R.string.notifications) + if (notifiche > 0) ", $notifiche" else "") { vai("notifiche") }
            if (notifiche > 0) Box(Modifier.align(Alignment.TopEnd).padding(8.dp).size(10.dp).clip(CircleShape).background(Colori.accento2))
        }
    }
}

enum class Scheda(val nome: Int, val icona: Int) {
    HOME(R.string.home, R.drawable.ic_home), SERIE(R.string.series, R.drawable.ic_serie), ANIME(R.string.anime, R.drawable.ic_anime),
    FILM(R.string.movies, R.drawable.ic_film), ALTRO(R.string.more, R.drawable.ic_altro)
}

@Composable
fun MenuBasso(attiva: Scheda, scegli: (Scheda) -> Unit) = Row(Modifier.fillMaxWidth().background(Color(0xFF0E0E15)).navigationBarsPadding().padding(horizontal = 4.dp)) {
    Scheda.entries.forEach { s ->
        val colore = if (s == attiva) Colori.accento else Colori.debole
        Column(Modifier.weight(1f).clip(RoundedCornerShape(12.dp)).clickable(role = Role.Tab) { scegli(s) }.semantics { selected = s == attiva }.heightIn(min = 58.dp).padding(top = 9.dp, bottom = 7.dp),
            Arrangement.spacedBy(3.dp), Alignment.CenterHorizontally) {
            Icon(painterResource(s.icona), null, Modifier.size(23.dp), tint = colore)
            // Con il testo molto ingrandito i nomi non starebbero nel menu: qui crescono solo un po'.
            Text(stringResource(s.nome), color = colore, fontSize = (12f * minOf(1f, 1.15f / LocalConfiguration.current.fontScale)).sp, fontWeight = FontWeight.SemiBold, maxLines = 1, softWrap = false, overflow = TextOverflow.Visible)
        }
    }
}

val VOCI_ALTRO = listOf(Triple(R.string.remote, R.drawable.ic_telecomando, "telecomando"), Triple(R.string.downloads, R.drawable.ic_scarica, "scaricati"), Triple(R.string.calendar, R.drawable.ic_calendario, "calendario"), Triple(R.string.catch_up, R.drawable.ic_lista, "recuperare"),
    Triple(R.string.for_you, R.drawable.ic_stella, "consigliati"), Triple(R.string.statistics, R.drawable.ic_grafico, "statistiche"), Triple(R.string.collection, R.drawable.ic_raccolta, "raccolta"),
    Triple(R.string.activity, R.drawable.ic_attivita, "attivita"), Triple(R.string.notifications, R.drawable.ic_campana, "notifiche"), Triple(R.string.settings, R.drawable.ic_impostazioni, "impostazioni"))

@Composable
fun SchermataAltro(vai: (String) -> Unit) = PaginaElenco(stringResource(R.string.more), null) {
    items(VOCI_ALTRO) { (nome, icona, chiave) -> RigaAzione(stringResource(nome), icona = icona) { vai(chiave) } }
}
