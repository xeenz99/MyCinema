@file:OptIn(ExperimentalLayoutApi::class)

package it.mycinema.app

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Icon
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.onClick
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject

private val lato = 16.dp

// ---------------------------------------------------------------- pezzi comuni
@Composable
fun Testata(titolo: String, indietro: (() -> Unit)?, azioni: @Composable () -> Unit = {}) =
    Row(Modifier.fillMaxWidth().statusBarsPadding().padding(horizontal = 8.dp, vertical = 6.dp).heightIn(min = 52.dp), Arrangement.spacedBy(6.dp), Alignment.CenterVertically) {
        if (indietro != null) PulsanteIcona(R.drawable.ic_indietro, stringResource(R.string.back), premi = indietro)
        Text(titolo, Modifier.weight(1f).padding(start = if (indietro == null) 8.dp else 0.dp).semantics { heading() }, color = Colori.testo, fontSize = 24.sp, fontWeight = FontWeight.ExtraBold, maxLines = 1, overflow = TextOverflow.Ellipsis)
        azioni()
    }

/** Con [opzioni] in alto c'è il loro pulsante: come sul PC, chiuse finché non servono. */
@Composable
fun PaginaElenco(titolo: String, indietro: (() -> Unit)?, azioni: @Composable () -> Unit = {}, opzioni: (@Composable () -> Unit)? = null, contenuto: LazyListScope.() -> Unit) = Column(Modifier.fillMaxSize()) {
    var aperte by rememberSaveable { mutableStateOf(false) }
    Testata(titolo, indietro) {
        azioni()
        if (opzioni != null) PulsanteIcona(R.drawable.ic_opzioni, stringResource(if (aperte) R.string.options_close else R.string.options)) { aperte = !aperte }
    }
    if (opzioni != null && aperte) Column(Modifier.fillMaxWidth().padding(horizontal = 8.dp).heightIn(max = 420.dp).clip(RoundedCornerShape(16.dp)).background(Colori.pannello).verticalScroll(rememberScrollState()).padding(vertical = 6.dp)) { opzioni() }
    LazyColumn(Modifier.weight(1f).fillMaxWidth(), contentPadding = PaddingValues(bottom = 28.dp), content = contenuto)
}

fun LazyListScope.sezione(nome: Int) = item { Text(stringResource(nome), Modifier.padding(start = lato, end = lato, top = 22.dp, bottom = 8.dp).semantics { heading() }, color = Colori.testo, fontSize = 18.sp, fontWeight = FontWeight.Bold) }
fun LazyListScope.vuoto(testo: Int) = item { Text(stringResource(testo), Modifier.padding(horizontal = lato, vertical = 18.dp), color = Colori.debole, fontSize = 15.sp, lineHeight = 21.sp) }

@Composable
fun Pastiglia(testo: String, attiva: Boolean, premi: () -> Unit) = Box(Modifier.clip(CircleShape).background(if (attiva) Colori.accento.copy(alpha = .2f) else Colori.vetro)
    .border(1.dp, if (attiva) Colori.accento else Colori.bordo, CircleShape).clickable(role = Role.Tab, onClick = premi).semantics { selected = attiva }.heightIn(min = 40.dp).padding(horizontal = 14.dp), Alignment.Center) {
    Text(testo, color = Colori.testo, fontSize = 14.sp, fontWeight = if (attiva) FontWeight.Bold else FontWeight.Normal)
}

@Composable
private fun Pastiglie(contenuto: @Composable () -> Unit) = Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = lato, vertical = 5.dp), Arrangement.spacedBy(8.dp)) { contenuto() }

/** Copertina piccola, due righe di testo e qualcosa a destra. */
@Composable
fun RigaTitolo(poster: String?, titolo: String, sotto: String, premi: (() -> Unit)? = null, sfondo: Boolean = false, barra: Int = 0, destra: @Composable () -> Unit = {}) =
    Row(Modifier.fillMaxWidth().then(if (premi == null) Modifier else Modifier.clickable(role = Role.Button, onClick = premi)).padding(horizontal = lato, vertical = 8.dp), Arrangement.spacedBy(14.dp), Alignment.CenterVertically) {
        Box(Modifier.then(if (sfondo) Modifier.width(112.dp).aspectRatio(16 / 9f) else Modifier.width(54.dp).aspectRatio(2 / 3f)).clip(RoundedCornerShape(8.dp))) {
            Copertina(poster, titolo, Modifier.fillMaxSize(), conTitolo = false)
            if (barra > 0) Barra(barra, Modifier.align(Alignment.BottomCenter).padding(5.dp), 3.dp)
        }
        Column(Modifier.weight(1f), Arrangement.spacedBy(3.dp)) {
            Text(titolo, color = Colori.testo, fontSize = 16.sp, fontWeight = FontWeight.SemiBold, maxLines = 2, overflow = TextOverflow.Ellipsis)
            if (sotto.isNotEmpty()) Text(sotto, color = Colori.debole, fontSize = 13.sp, lineHeight = 17.sp, maxLines = 4, overflow = TextOverflow.Ellipsis)
        }
        destra()
    }

@Composable
fun SchedaVoce(v: Voce, premi: () -> Unit) = Column(Modifier.width(124.dp).clip(RoundedCornerShape(12.dp)).clickable(role = Role.Button, onClick = premi)) {
    Box(Modifier.fillMaxWidth().aspectRatio(2 / 3f).clip(RoundedCornerShape(12.dp))) {
        Copertina(v.poster, v.titolo, Modifier.fillMaxSize())
        v.chiave?.takeIf { it.startsWith("film/") }?.let { TastoCoda(it.substringAfter('/'), v.titolo, Modifier.align(Alignment.BottomEnd)) }
        val m = Modifier.align(Alignment.TopStart).padding(6.dp)
        if (v.visto) Etichetta(stringResource(R.string.watched), Colori.ok, m, Color.Black) else if (v.link == null) Etichetta(stringResource(R.string.not_on_pc), modifier = m)
    }
    Text(v.titolo, Modifier.padding(top = 7.dp), color = Colori.testo, fontSize = 14.sp, fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis)
    Text(v.sotto.ifEmpty { v.anno }, color = Colori.debole, fontSize = 12.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
}

fun LazyListScope.filaVoci(nome: String, voci: List<Voce>, apri: (String) -> Unit) {
    if (voci.isEmpty()) return
    item {
        Text(nome, Modifier.padding(start = lato, end = lato, top = 22.dp, bottom = 10.dp).semantics { heading() }, color = Colori.testo, fontSize = 18.sp, fontWeight = FontWeight.Bold)
        LazyRow(contentPadding = PaddingValues(horizontal = lato), horizontalArrangement = Arrangement.spacedBy(12.dp)) { items(voci) { v -> SchedaVoce(v) { v.chiave?.let(apri) } } }
    }
}

@Composable
fun FilaPersone(persone: List<Persona>, apri: (String) -> Unit) = LazyRow(contentPadding = PaddingValues(horizontal = lato), horizontalArrangement = Arrangement.spacedBy(14.dp)) {
    items(persone) { p ->
        Column(Modifier.width(92.dp).clip(RoundedCornerShape(12.dp)).clickable(role = Role.Button) { apri("persona/${p.id}") }, Arrangement.spacedBy(3.dp), Alignment.CenterHorizontally) {
            Copertina(p.foto, p.nome.split(' ').mapNotNull { it.firstOrNull()?.toString() }.take(2).joinToString(""), Modifier.size(80.dp).clip(CircleShape))
            Text(p.nome, Modifier.padding(top = 4.dp), color = Colori.testo, fontSize = 13.sp, fontWeight = FontWeight.SemiBold, maxLines = 2, overflow = TextOverflow.Ellipsis, textAlign = androidx.compose.ui.text.style.TextAlign.Center)
            Text(p.sotto, color = Colori.debole, fontSize = 12.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
    }
}

@Composable
fun Interruttore(titolo: String, spiega: String, acceso: Boolean, cambia: (Boolean) -> Unit) =
    Row(Modifier.fillMaxWidth().clickable(role = Role.Switch) { cambia(!acceso) }.heightIn(min = 60.dp).padding(horizontal = lato, vertical = 8.dp), Arrangement.spacedBy(14.dp), Alignment.CenterVertically) {
        Column(Modifier.weight(1f), Arrangement.spacedBy(2.dp)) {
            Text(titolo, color = Colori.testo, fontSize = 16.sp)
            if (spiega.isNotEmpty()) Text(spiega, color = Colori.debole, fontSize = 13.sp, lineHeight = 17.sp)
        }
        Switch(acceso, null, colors = SwitchDefaults.colors(checkedTrackColor = Colori.accento, checkedThumbColor = Color.White))
    }

@Composable
fun RigaAzione(titolo: String, sotto: String = "", icona: Int? = null, premi: () -> Unit) =
    Row(Modifier.fillMaxWidth().clickable(role = Role.Button, onClick = premi).heightIn(min = 56.dp).padding(horizontal = lato, vertical = 9.dp), Arrangement.spacedBy(14.dp), Alignment.CenterVertically) {
        if (icona != null) Icon(painterResource(icona), null, Modifier.size(23.dp), tint = Colori.accento)
        Column(Modifier.weight(1f), Arrangement.spacedBy(2.dp)) {
            Text(titolo, color = Colori.testo, fontSize = 16.sp)
            if (sotto.isNotEmpty()) Text(sotto, color = Colori.debole, fontSize = 13.sp, lineHeight = 17.sp)
        }
    }

// ---------------------------------------------------------------- libreria
@Composable
fun SchermataElenco(titolo: String, titoli: List<Titolo>, genereIniziale: String? = null, indietro: (() -> Unit)? = null, apri: (Titolo) -> Unit) {
    var filtro by rememberSaveable { mutableStateOf(Filtro.TUTTI) }
    var ordine by rememberSaveable { mutableStateOf(Ordine.NOME) }
    var genere by rememberSaveable { mutableStateOf(genereIniziale) }
    val generi = remember(titoli) { titoli.flatMap { it.generi }.groupingBy { it }.eachCount().entries.sortedByDescending { it.value }.map { it.key } }
    val scelti = remember(titoli, filtro, ordine, genere) { filtra(titoli, filtro, ordine, genere) }
    Column(Modifier.fillMaxSize()) {
        Testata(titolo, indietro) { Text(scelti.size.toString(), Modifier.padding(end = 12.dp), color = Colori.debole, fontSize = 16.sp) }
        LazyVerticalGrid(GridCells.Adaptive(108.dp), Modifier.weight(1f), contentPadding = PaddingValues(start = lato, end = lato, bottom = 28.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
            item(span = { GridItemSpan(maxLineSpan) }) {
                Column(Modifier.padding(bottom = 4.dp)) {
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        listOf(Filtro.TUTTI to R.string.all, Filtro.DA_INIZIARE to R.string.not_started, Filtro.IN_VISIONE to R.string.in_progress, Filtro.VISTI to R.string.watched)
                            .forEach { (f, n) -> Pastiglia(stringResource(n), filtro == f) { filtro = f } }
                    }
                    Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(top = 8.dp), Arrangement.spacedBy(8.dp)) {
                        listOf(Ordine.NOME to R.string.sort_name, Ordine.AGGIUNTI to R.string.sort_added, Ordine.VOTO to R.string.sort_rating, Ordine.ANNO to R.string.sort_year)
                            .forEach { (o, n) -> Pastiglia(stringResource(n), ordine == o) { ordine = o } }
                    }
                    if (generi.size > 1) Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(top = 8.dp), Arrangement.spacedBy(8.dp)) {
                        generi.forEach { g -> Pastiglia(g, genere == g) { genere = if (genere == g) null else g } }
                    }
                }
            }
            items(scelti, key = { it.tipo + it.id }) { t -> SchedaTitolo(t, larga = true) { apri(t) } }
            if (scelti.isEmpty()) item(span = { GridItemSpan(maxLineSpan) }) { Text(stringResource(R.string.nothing_here), Modifier.padding(vertical = 24.dp), color = Colori.debole, fontSize = 15.sp) }
        }
    }
}

@Composable
fun SchermataCerca(home: Home?, risultati: Ricerca?, inCorso: Boolean, cerca: (String) -> Unit, indietro: () -> Unit, apri: (String) -> Unit) {
    var testo by rememberSaveable { mutableStateOf("") }
    val fuoco = remember { FocusRequester() }
    LaunchedEffect(Unit) { if (testo.isEmpty()) runCatching { fuoco.requestFocus() } }
    val miei = remember(home, testo) { home?.let { trovaNellaLibreria(it.serie + it.anime + it.film, testo) }.orEmpty() }
    Column(Modifier.fillMaxSize()) {
        Row(Modifier.fillMaxWidth().statusBarsPadding().padding(8.dp), Arrangement.spacedBy(6.dp), Alignment.CenterVertically) {
            PulsanteIcona(R.drawable.ic_indietro, stringResource(R.string.back), premi = indietro)
            OutlinedTextField(testo, { testo = it; cerca(it) }, Modifier.weight(1f).focusRequester(fuoco), placeholder = { Text(stringResource(R.string.search_hint), color = Colori.debole, maxLines = 1, overflow = TextOverflow.Ellipsis) },
                singleLine = true, shape = CircleShape, keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search))
        }
        LazyColumn(Modifier.weight(1f), contentPadding = PaddingValues(bottom = 28.dp)) {
            if (miei.isNotEmpty()) {
                sezione(R.string.in_library)
                items(miei, key = { it.titolo.tipo + it.titolo.id }) { x ->
                    val t = x.titolo
                    RigaTitolo(t.poster, t.titolo, listOf(t.anno, if (x.attore.isNotEmpty()) stringResource(R.string.with_actor, x.attore) else t.generi.take(2).joinToString(" · ")).filter { it.isNotEmpty() }.joinToString("  "), { t.chiave?.let(apri) })
                }
            }
            risultati?.let { r ->
                if (r.persone.isNotEmpty()) { sezione(R.string.people); item { FilaPersone(r.persone, apri) } }
                r.saghe.forEach { s -> filaVoci(s.nome, s.parti, apri) }
                if (r.titoli.isNotEmpty()) {
                    sezione(R.string.online)
                    items(r.titoli) { v -> RigaTitolo(v.poster, v.titolo, v.anno, { v.chiave?.let(apri) }) { if (v.inLista) Etichetta(stringResource(R.string.in_list)) } }
                }
                if (!r.tmdb) vuoto(R.string.online_needs_key)
            }
            if (inCorso) item { Text(stringResource(R.string.searching), Modifier.padding(lato), color = Colori.debole, fontSize = 14.sp) }
            else if (testo.length >= 2 && miei.isEmpty() && risultati != null && risultati.titoli.isEmpty() && risultati.persone.isEmpty() && risultati.saghe.isEmpty()) vuoto(R.string.no_results)
        }
    }
}

// ---------------------------------------------------------------- titoli che non sono sul PC, persone
@Composable
fun SchermataOnline(s: SchedaOnline, extra: Extra, inLista: Boolean, gesti: Gesti, lista: (Boolean) -> Unit, url: (String) -> Unit) =
    PaginaScheda(gesti.indietro) {
        item {
            TestaScheda(s.base.copy(online = false), stringResource(if (s.base.film) R.string.movies else if (s.base.tipo == "anime") R.string.anime else R.string.series) + " · " + stringResource(if (s.visto) R.string.watched else R.string.not_on_pc), s.durata, gesti) {
                val mio = s.link?.let(::chiaveDaLink)
                if (mio != null) Pulsante(stringResource(R.string.open_library), R.drawable.ic_play, principale = true, modifier = Modifier.fillMaxWidth()) { gesti.vai(mio) }
                else if (s.voce != null) Pulsante(stringResource(if (inLista) R.string.in_list_remove else R.string.add_to_list), if (inLista) R.drawable.ic_spunta else null, principale = !inLista, modifier = Modifier.fillMaxWidth()) { lista(!inLista) }
                extra.trailer?.let { Pulsante(stringResource(R.string.trailer), R.drawable.ic_play, modifier = Modifier.fillMaxWidth()) { url(it) } }
            }
        }
        item { Dove(extra.dove) }
        if (s.stagioni.isNotEmpty()) {
            sezione(R.string.seasons)
            items(s.stagioni) { st -> Text(st.nome + "  ·  " + stringResource(R.string.episodes_n, st.episodi) + if (st.anno.isEmpty()) "" else "  ·  " + st.anno, Modifier.padding(horizontal = lato, vertical = 7.dp), color = Colori.tenue, fontSize = 15.sp) }
        }
        extra.gruppi.forEach { (nome, parti) -> item { FilaFilm(nome, parti, gesti) } }
        if (extra.cast.isNotEmpty()) { sezione(R.string.cast); item { FilaPersone(extra.cast, gesti.vai) } }
    }

@Composable
fun Dove(dove: List<String>) {
    if (dove.isEmpty()) return
    FlowRow(Modifier.padding(horizontal = lato, vertical = 12.dp), Arrangement.spacedBy(8.dp), Arrangement.spacedBy(8.dp)) {
        Text(stringResource(R.string.also_on), Modifier.padding(top = 3.dp), color = Colori.debole, fontSize = 14.sp)
        dove.forEach { Etichetta(it, Colori.vetro) }
    }
}

@Composable
fun SchermataPersona(p: SchedaPersona, indietro: () -> Unit, apri: (String) -> Unit) {
    var estesa by rememberSaveable { mutableStateOf(false) }
    PaginaElenco(p.nome, indietro) {
        item {
            Row(Modifier.padding(horizontal = lato, vertical = 8.dp), Arrangement.spacedBy(16.dp)) {
                Copertina(p.foto, p.nome, Modifier.width(110.dp).aspectRatio(2 / 3f).clip(RoundedCornerShape(12.dp)))
                Column(Modifier.weight(1f), Arrangement.spacedBy(6.dp)) {
                    if (p.nascita.isNotEmpty()) Text(p.nascita, color = Colori.debole, fontSize = 13.sp)
                    if (p.bio.isNotEmpty()) Text(p.bio, Modifier.clickable { estesa = !estesa }, color = Colori.tenue, fontSize = 14.sp, lineHeight = 20.sp, maxLines = if (estesa) Int.MAX_VALUE else 7, overflow = TextOverflow.Ellipsis)
                }
            }
        }
        p.gruppi.forEach { (nome, voci) -> filaVoci(nome, voci, apri) }
    }
}

// ---------------------------------------------------------------- calendario e lista
/** La copertina di una serie incompleta: quanti ne mancano, quanto ne hai e quali stagioni. */
@Composable
private fun CartaMancante(m: Mancante, modifier: Modifier, premi: () -> Unit) {
    val detto = m.titolo + ", " + stringResource(R.string.missing_spoken, m.n, m.hai, m.usciti)
    Column(modifier.clip(RoundedCornerShape(12.dp)).clickable(role = Role.Button, onClick = premi).clearAndSetSemantics { contentDescription = detto; role = Role.Button; onClick(action = { premi(); true }) }) {
        Box(Modifier.fillMaxWidth().aspectRatio(2 / 3f).clip(RoundedCornerShape(12.dp))) {
            Copertina(m.poster, m.titolo, Modifier.fillMaxSize())
            Box(Modifier.fillMaxSize().background(Brush.verticalGradient(.5f to Color.Transparent, 1f to Color.Black.copy(alpha = .78f))))
            Etichetta("−${m.n}", Colori.accento, Modifier.align(Alignment.TopEnd).padding(7.dp), Color.Black)
            if (m.usciti > 0) Column(Modifier.align(Alignment.BottomStart).padding(8.dp), Arrangement.spacedBy(5.dp)) {
                Text("${m.hai}/${m.usciti}", color = Color.White, fontSize = 12.sp, fontWeight = FontWeight.Bold)
                Barra(m.hai * 100 / m.usciti)
            }
        }
        Text(m.titolo, Modifier.padding(top = 7.dp), color = Colori.testo, fontSize = 14.sp, fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis)
        Text(if (m.stagioni.isEmpty()) stringResource(R.string.episodes_n, m.n) else stringResource(R.string.seasons_missing, m.stagioni), color = Colori.debole, fontSize = 12.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
    }
}

@Composable
fun SchermataCalendario(c: Calendario, indietro: () -> Unit, apri: (String) -> Unit, passateSubito: Boolean = false, consiglia: (Boolean) -> Unit) {
    var passate by rememberSaveable { mutableStateOf(passateSubito) }
    PaginaElenco(stringResource(R.string.calendar), indietro) {
        item { Pastiglie { Pastiglia(stringResource(R.string.upcoming), !passate) { passate = false }; Pastiglia(stringResource(R.string.aired_missing), passate) { passate = true }
            if (!passate && c.consigli != null) Pastiglia(stringResource(R.string.recommended_releases), c.consigli) { consiglia(!c.consigli) } } }
        if (!passate && c.cerca) vuoto(R.string.looking_releases)
        val voci = if (passate) c.recenti else c.arrivo
        voci.groupBy { it.iso }.forEach { (iso, giorno) ->
            item(key = "g$iso") { Text(if (iso.isEmpty()) stringResource(R.string.coming_unknown) else giorno[0].giorno + "  ·  " + giorno[0].quando, Modifier.padding(start = lato, top = 18.dp, bottom = 4.dp).semantics { heading() }, color = Colori.accento, fontSize = 14.sp, fontWeight = FontWeight.Bold) }
            items(giorno) { u ->
                val codice = if (u.film) stringResource(R.string.kind_movie) else if (u.st > 0 && u.ep > 0) sigla(u.st, u.ep) else stringResource(R.string.new_release)
                RigaTitolo(u.poster, u.serie, codice + if (u.titolo.isEmpty()) "" else " · " + u.titolo, { apri(u.rif?.let { "titolo/$it" } ?: ("serie/" + u.id)) }) {
                    if (u.extra != null) Etichetta(stringResource(when (u.extra) { "per_te" -> R.string.rel_for_you; "cinema" -> R.string.rel_cinema; else -> R.string.rel_popular }),
                        if (u.extra == "per_te") Colori.accento else Colori.vetro, coloreTesto = if (u.extra == "per_te") Color.Black else Color.White)
                }
            }
        }
        if (voci.isEmpty()) vuoto(if (passate) R.string.nothing_missing_month else R.string.nothing_upcoming)
        if (passate && c.prima.isNotEmpty()) {
            sezione(R.string.missing_before)
            items(c.prima.chunked(3)) { fila ->
                Row(Modifier.fillMaxWidth().padding(horizontal = lato, vertical = 9.dp), Arrangement.spacedBy(12.dp)) {
                    fila.forEach { m -> CartaMancante(m, Modifier.weight(1f)) { apri("serie/${m.id}") } }
                    repeat(3 - fila.size) { Spacer(Modifier.weight(1f)) }
                }
            }
        }
    }
}

@Composable
fun SchermataDaRecuperare(voci: List<DaRecuperare>, indietro: () -> Unit, apri: (String) -> Unit, nuovi: Boolean? = null, ricorda: (Boolean) -> Unit = {}, togli: (DaRecuperare) -> Unit) = PaginaElenco(stringResource(R.string.catch_up), indietro,
    opzioni = nuovi?.let { si -> { Interruttore(stringResource(R.string.set_new_episodes), stringResource(R.string.set_new_episodes_help), si, ricorda) } }) {
    if (voci.isEmpty()) vuoto(R.string.list_empty)
    items(voci, key = { it.tipo + it.nome }) { v ->
        RigaTitolo(v.poster, v.nome, listOf(v.sotto, v.episodi).filter { it.isNotEmpty() }.joinToString("\n"), v.tmdb?.let { id -> { apri("titolo/${if (v.tipo == "film") "film" else "serie"}-$id") } }) {
            PulsanteIcona(R.drawable.ic_chiudi, stringResource(R.string.remove_from_list, v.nome)) { togli(v) }
        }
    }
}

@Composable
fun SchermataConsigliati(o: JSONObject, indietro: () -> Unit, apri: (String) -> Unit, altro: Boolean? = null, cambiaAltro: (Boolean) -> Unit = {}, scarta: (String) -> Unit) = PaginaElenco(stringResource(R.string.for_you), indietro,
    opzioni = altro?.let { si -> { Interruttore(stringResource(R.string.set_other_recs), stringResource(R.string.set_other_recs_help), si, cambiaAltro) } }) {
    val gruppi = o.optJSONObject("consigli")
    if (gruppi == null) { vuoto(if (o.optBoolean("tmdb", true)) R.string.computing else R.string.online_needs_key); return@PaginaElenco }
    listOf("serie" to R.string.series, "anime" to R.string.anime, "film" to R.string.movies).forEach { (g, nome) ->
        val voci = gruppi.oggetti(g).take(30)
        if (voci.isEmpty()) return@forEach
        sezione(nome)
        items(voci) { v ->
            val x = leggiVoce(v)
            val visti = v.testi("perche")
            val motivo = when { v.testo("motivo") == "tendenza" -> stringResource(R.string.rec_trending); v.testo("motivo").isNotEmpty() -> stringResource(R.string.rec_top)
                visti.isNotEmpty() -> stringResource(R.string.rec_because, visti.take(2).joinToString(", ")); else -> "" }
            RigaTitolo(x.poster, x.titolo, listOf(x.anno, motivo, v.testo("trama")).filter { it.isNotEmpty() }.joinToString(" · "), { x.chiave?.let(apri) }) {
                PulsanteIcona(R.drawable.ic_chiudi, stringResource(R.string.not_interested, x.titolo)) { scarta(v.testo("chiave")) }
            }
        }
    }
}

// ---------------------------------------------------------------- scaricati
fun peso(byte: Long): String = if (byte >= 1_000_000_000) String.format(java.util.Locale.getDefault(), "%.1f GB", byte / 1e9) else "${byte / 1_000_000} MB"

class ScelteScarichi(val elimina: EliminaVisti, val limite: Int, val cambiaElimina: (EliminaVisti) -> Unit, val cambiaLimite: (Int) -> Unit, val soloWifi: Boolean = true, val cambiaWifi: (Boolean) -> Unit = {})

/** Che cosa si può fare con gli scaricamenti: [tuttiFermi] true mette in pausa tutto, false riprende. */
class GestisciScarichi(val pausa: (Scaricato) -> Unit = {}, val riprendi: (Scaricato) -> Unit = {}, val prima: (Scaricato) -> Unit = {}, val tuttiFermi: (Boolean) -> Unit = {}, val togliTutti: (List<Scaricato>) -> Unit = {})

/** I video pronti: più episodi della stessa serie stanno insieme, il resto da solo. Resta l'ordine in cui sono arrivati. */
fun gruppiPronti(voci: List<Scaricato>): List<List<Scaricato>> = voci.filter { it.stato == Scaricato.Stato.PRONTO }.groupBy { (it.cosa as? Cosa.Episodio)?.serie?.let { s -> "serie/$s" } ?: it.chiave }.values
    .map { g -> g.sortedWith(compareBy<Scaricato>({ (it.cosa as? Cosa.Episodio)?.st }, { (it.cosa as? Cosa.Episodio)?.ep })) }

@Composable
fun SchermataScaricati(voci: List<Scaricato>, libero: Long, seguite: Map<String, Int>, nomi: Map<String, String>, indietro: (() -> Unit)?, guarda: (Scaricato) -> Unit, togli: (Scaricato) -> Unit, smetti: (String) -> Unit, scelte: ScelteScarichi? = null,
                       velocita: Long = 0, gestisci: GestisciScarichi = GestisciScarichi(), tutti: () -> Unit = {}) {
    val aperte = remember { androidx.compose.runtime.mutableStateMapOf<String, Boolean>() }
    var daTogliere by remember { mutableStateOf<String?>(null) }
    val contesto = androidx.compose.ui.platform.LocalContext.current
    PaginaElenco(stringResource(R.string.downloads), indietro, opzioni = scelte?.let { x -> {
        Interruttore(stringResource(R.string.wifi_only), stringResource(R.string.wifi_only_help), x.soloWifi, x.cambiaWifi)
        Text(stringResource(R.string.delete_watched), Modifier.padding(start = lato, end = lato, top = 10.dp), color = Colori.testo, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
        Pastiglie { listOf(EliminaVisti.MAI to R.string.never, EliminaVisti.AUTOMATICI to R.string.only_automatic, EliminaVisti.TUTTI to R.string.all).forEach { (v, nome) -> Pastiglia(stringResource(nome), v == x.elimina) { x.cambiaElimina(v) } } }
        Scelta(stringResource(R.string.space_limit), listOf(0, 10, 20, 50, 100, 200), x.limite, { if (it == 0) stringResource(R.string.no_limit) else "$it GB" }, x.cambiaLimite)
    } }) {
        item { Text(stringResource(R.string.space, peso(voci.sumOf { if (it.stato == Scaricato.Stato.PRONTO) it.totale else it.byte }), peso(libero)), Modifier.padding(horizontal = lato, vertical = 4.dp), color = Colori.debole, fontSize = 13.sp) }
        if (voci.isEmpty()) vuoto(R.string.downloads_empty)
        val fila = voci.filter { it.stato != Scaricato.Stato.PRONTO }
        val aperti = fila.count { it.aperto }
        if (fila.isNotEmpty()) {
            sezione(R.string.downloads_open)
            if (aperti > 1) item {
                val fermi = fila.none { it.aperto && it.stato != Scaricato.Stato.IN_PAUSA }
                FlowRow(Modifier.padding(horizontal = lato, vertical = 6.dp), Arrangement.spacedBy(8.dp), Arrangement.spacedBy(8.dp)) {
                    Pulsante(stringResource(if (fermi) R.string.resume_all else R.string.pause_all), if (fermi) R.drawable.ic_play else R.drawable.ic_pausa) { gestisci.tuttiFermi(!fermi) }
                    Pulsante(stringResource(R.string.cancel_all_downloads, aperti), premi = tutti)
                }
            }
            val primo = fila.firstOrNull { it.aperto && it.stato != Scaricato.Stato.IN_PAUSA }?.chiave
            items(fila, key = { it.chiave }) { s ->
                Column {
                    RigaScaricato(s, statoScarico(contesto, s, velocita), if (s.stato == Scaricato.Stato.FALLITO) ({ guarda(s) }) else null, togli)
                    val nome = (s.titolo + " " + s.sotto).trim()
                    Row(Modifier.padding(start = lato + 58.dp, end = lato), Arrangement.spacedBy(4.dp)) {
                        if (s.stato == Scaricato.Stato.FALLITO) TastoRiga(stringResource(R.string.retry_download), nome) { guarda(s) }
                        else if (s.stato == Scaricato.Stato.IN_PAUSA) TastoRiga(stringResource(R.string.resume_download), nome) { gestisci.riprendi(s) }
                        else TastoRiga(stringResource(R.string.pause_download), nome) { gestisci.pausa(s) }
                        if (s.aperto && aperti > 1 && s.chiave != primo) TastoRiga(stringResource(R.string.download_first), nome) { gestisci.prima(s) }
                    }
                }
            }
        }
        val gruppi = gruppiPronti(voci)
        if (gruppi.isNotEmpty() && fila.isNotEmpty()) sezione(R.string.on_phone)
        gruppi.forEach { g ->
            if (g.size == 1) return@forEach item(key = g[0].chiave) { RigaScaricato(g[0], statoScarico(contesto, g[0]), { guarda(g[0]) }, togli) }
            val id = "gruppo/" + (g[0].cosa as Cosa.Episodio).serie
            val aperto = aperte[id] ?: (g.size <= 4 || gruppi.size == 1)
            item(key = id) {
                val quanti = stringResource(R.string.episodes_weight, g.size, peso(g.sumOf { it.totale })) + g.count { it.visto }.let { if (it > 0) " · " + stringResource(R.string.watched_count, it) else "" }
                RigaTitolo(g[0].poster, g[0].titolo, quanti, { aperte[id] = !aperto; daTogliere = null }) { Icon(painterResource(if (aperto) R.drawable.ic_su else R.drawable.ic_giu), stringResource(if (aperto) R.string.close_group else R.string.open_group), Modifier.size(22.dp), tint = Colori.debole) }
            }
            if (aperto) {
                items(g, key = { it.chiave }) { s -> Box(Modifier.padding(start = 14.dp)) { RigaScaricato(s, statoScarico(contesto, s), { guarda(s) }, togli, inGruppo = true) } }
                item(key = "$id/togli") {
                    FlowRow(Modifier.padding(start = lato + 14.dp, end = lato, bottom = 10.dp), Arrangement.spacedBy(8.dp), Arrangement.spacedBy(8.dp)) {
                        if (daTogliere != id) TastoRiga(stringResource(R.string.remove_series, peso(g.sumOf { it.totale })), g[0].titolo) { daTogliere = id }
                        else { Pulsante(stringResource(R.string.remove_series_yes, g.size)) { daTogliere = null; gestisci.togliTutti(g) }; Pulsante(stringResource(R.string.keep_them)) { daTogliere = null } }
                    }
                }
            }
        }
        if (seguite.isNotEmpty()) {
            sezione(R.string.kept_ready)
            items(seguite.toList()) { (id, n) -> RigaAzione(nomi[id] ?: id, stringResource(R.string.kept_ready_stop, n)) { smetti(id) } }
        }
    }
}

@Composable
private fun TastoRiga(testo: String, nome: String, premi: () -> Unit) = Text(testo, Modifier.clip(CircleShape).clickable(role = Role.Button, onClick = premi).semantics { contentDescription = "$testo, $nome" }.heightIn(min = 44.dp).padding(horizontal = 10.dp, vertical = 12.dp),
    color = Colori.accento, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)

@Composable
private fun RigaScaricato(s: Scaricato, stato: String, guarda: (() -> Unit)?, togli: (Scaricato) -> Unit, inGruppo: Boolean = false) {
    val pronto = s.stato == Scaricato.Stato.PRONTO
    val barra = if (!pronto) (if (s.stato == Scaricato.Stato.IN_PAUSA && s.totale > 0) (s.byte * 100 / s.totale).toInt() else s.percentuale) else if (!s.visto && s.durata > 0) (s.posizione * 100 / s.durata).toInt() else 0
    val tutto = stato + if (s.comera && !s.visto && s.stato != Scaricato.Stato.FALLITO) "\n" + stringResource(R.string.as_it_is) else ""
    RigaTitolo(s.poster, if (inGruppo) s.sotto else s.titolo, listOf(if (inGruppo) "" else s.sotto, tutto).filter { it.isNotEmpty() }.joinToString("\n"), guarda, barra = barra) {
        val nome = stringResource(if (pronto) R.string.delete_download else R.string.stop_download, s.titolo + " " + s.sotto)
        if (s.aperto) Text(stringResource(R.string.cancel), Modifier.clip(CircleShape).clickable(role = Role.Button) { togli(s) }.semantics { contentDescription = nome }.padding(horizontal = 14.dp, vertical = 14.dp), color = Colori.accento, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
        else PulsanteIcona(R.drawable.ic_chiudi, nome) { togli(s) }
    }
}

// ---------------------------------------------------------------- strumenti di MyCinema
@Composable
private fun Riquadro(contenuto: @Composable ColumnScope.() -> Unit) = Column(Modifier.fillMaxWidth().padding(horizontal = lato, vertical = 6.dp).clip(RoundedCornerShape(16.dp)).background(Colori.pannello).padding(16.dp), Arrangement.spacedBy(8.dp), content = contenuto)

@Composable
fun SchermataStatistiche(o: JSONObject, indietro: () -> Unit, ricalcola: () -> Unit) = PaginaElenco(stringResource(R.string.statistics), indietro, { Pulsante(stringResource(R.string.refresh), premi = ricalcola) }) {
    if (!o.optBoolean("pronta")) { vuoto(R.string.computing); return@PaginaElenco }
    item {
        FlowRow(Modifier.padding(horizontal = lato, vertical = 6.dp), Arrangement.spacedBy(10.dp), Arrangement.spacedBy(10.dp)) {
            listOf(R.string.stat_total to "ore", R.string.stat_today to "ore_oggi", R.string.stat_week to "ore_7", R.string.stat_month to "ore_30", R.string.stat_episodes to "episodi_visti", R.string.stat_movies to "film_visti", R.string.stat_space to "spazio_tot")
                .filter { o.testo(it.second).isNotEmpty() }.forEach { (nome, k) ->
                    Column(Modifier.clip(RoundedCornerShape(14.dp)).background(Colori.pannello).padding(horizontal = 16.dp, vertical = 12.dp)) {
                        Text(o.testo(k), color = Colori.testo, fontSize = 20.sp, fontWeight = FontWeight.ExtraBold)
                        Text(stringResource(nome), color = Colori.debole, fontSize = 13.sp)
                    }
                }
        }
    }
    listOf(R.string.stat_per_series to "per_serie", R.string.stat_per_month to "per_mese", R.string.stat_space_titles to "spazio").forEach { (nome, k) ->
        val voci = o.oggetti(k).take(10)
        if (voci.isEmpty()) return@forEach
        sezione(nome)
        item {
            Riquadro {
                val massimo = voci.maxOf { it.optDouble("valore", 0.0) }.coerceAtLeast(1.0)
                voci.forEach { v ->
                    Row { Text(v.testo("nome"), Modifier.weight(1f), color = Colori.testo, fontSize = 14.sp, maxLines = 1, overflow = TextOverflow.Ellipsis); Text(v.testo("testo"), color = Colori.debole, fontSize = 13.sp) }
                    Box(Modifier.fillMaxWidth().height(6.dp).clip(CircleShape).background(Colori.vetro)) { Box(Modifier.fillMaxWidth((v.optDouble("valore", 0.0) / massimo).toFloat().coerceIn(0f, 1f)).fillMaxHeight().background(Colori.sfumatura)) }
                }
            }
        }
    }
}

@Composable
fun SchermataRaccolta(o: JSONObject, indietro: () -> Unit, controlla: () -> Unit, conferma: (List<JSONObject>) -> Unit, ignora: (JSONObject) -> Unit, cheCose: (JSONObject) -> Unit = {}, riguarda: (JSONObject) -> Unit = {}, vai: (String) -> Unit = {}) = PaginaElenco(stringResource(R.string.collection), indietro) {
    item {
        Riquadro {
            Text(stringResource(if (o.optBoolean("controllo_richiesto")) R.string.collection_check_requested else if (o.optBoolean("in_corso")) R.string.collection_running else if (o.optBoolean("auto")) R.string.collection_auto else R.string.collection_manual), color = Colori.tenue, fontSize = 15.sp)
            if (!o.optBoolean("controllo_richiesto")) Pulsante(stringResource(R.string.check_now), premi = controlla)
        }
    }
    sezione(R.string.to_check)
    val dubbi = o.oggetti("dubbi")
    if (dubbi.isEmpty()) vuoto(R.string.nothing_to_check)
    // Gli episodi pronti della stessa stagione si confermano insieme.
    dubbi.groupBy { if (it.optBoolean("episodio") && it.optBoolean("confermabile")) it.testo("serie") + "|" + it.testo("stagione") else it.testo("sorgente") }.forEach { (_, gruppo) ->
        item {
            Riquadro {
                val primo = gruppo[0]
                Text(if (gruppo.size > 1) primo.testo("serie") + " · " + stringResource(R.string.season, primo.intero("stagione") ?: 0) + " · " + stringResource(R.string.episodes_n, gruppo.size) else primo.testo("rel"), color = Colori.testo, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
                Text(if (gruppo.size > 1) gruppo.joinToString("\n") { it.testo("nuovo").substringAfterLast('\\').substringAfterLast('/') } else listOf(primo.testo("nuovo"), primo.testo("motivo")).filter { it.isNotEmpty() }.joinToString("\n"), color = Colori.debole, fontSize = 13.sp, lineHeight = 18.sp, maxLines = 12, overflow = TextOverflow.Ellipsis)
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    // Sostituire un file è una scelta da fare davanti al confronto, sul PC.
                    if (gruppo.all { it.optBoolean("confermabile") && it.isNull("sostituisce") }) Pulsante(stringResource(if (gruppo.size > 1) R.string.accept_all else R.string.accept), R.drawable.ic_spunta, principale = true) { conferma(gruppo) }
                    if (!primo.isNull("indizio")) Pulsante(stringResource(R.string.what_is_it), principale = gruppo.any { !it.optBoolean("confermabile") }) { cheCose(primo) }
                    if (gruppo.size == 1) Pulsante(stringResource(R.string.ignore)) { ignora(primo) }
                }
            }
        }
    }
    val viaggio = o.oggetti("in_viaggio"); val arrivo = o.oggetti("in_arrivo")
    if (viaggio.isNotEmpty() || arrivo.isNotEmpty()) sezione(R.string.on_the_way)
    items(viaggio) { v ->
        Riquadro {
            Text(v.testo("testo"), color = Colori.testo, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
            if (v.testo("dettaglio").isNotEmpty()) Text(v.testo("dettaglio"), color = Colori.debole, fontSize = 13.sp)
            if (!v.isNull("frazione")) Barra((v.optDouble("frazione", 0.0) * 100).toInt())
        }
    }
    items(arrivo) { v ->
        Riquadro {
            Text(v.testo("nome"), color = Colori.testo, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
            Text(listOf(if (v.optLong("dimensione") > 1_048_576) pesoFile(v.optLong("dimensione")) else "", percheArriva(v, o.optBoolean("auto") || o.optBoolean("in_corso"))).filter { it.isNotEmpty() }.joinToString(" · "), color = Colori.debole, fontSize = 13.sp, lineHeight = 18.sp)
        }
    }
    val arrivati = o.oggetti("arrivati")
    if (arrivati.isNotEmpty()) {
        sezione(R.string.recent_moves)
        items(arrivati) { v ->
            val chiave = if (v.isNull("id")) null else v.testo("tipo") + "/" + v.testo("id")
            val ep = v.optJSONArray("episodi")?.let { a -> (0 until a.length()).map { a.optInt(it) } }.orEmpty()
            val episodi = if (ep.isEmpty()) "" else stringResource(R.string.season, v.intero("stagione") ?: 0) + " · " + (if (ep.size == 1) stringResource(R.string.episode, ep[0]) else stringResource(R.string.episodes_list, if (ep.last() - ep.first() == ep.size - 1) "${ep.first()}-${ep.last()}" else ep.joinToString(", ")))
            RigaTitolo(v.testo("poster").ifEmpty { null }, v.testo("nome"), listOf(episodi, v.testo("quando")).filter { it.isNotEmpty() }.joinToString("\n"), { chiave?.let(vai) })
        }
    }
    val lasciati = o.oggetti("lasciati")
    if (lasciati.isNotEmpty()) {
        sezione(R.string.left_alone)
        items(lasciati) { v ->
            Riquadro {
                Text(v.testo("nome"), color = Colori.testo, fontSize = 15.sp)
                Pulsante(stringResource(R.string.check_again)) { riguarda(v) }
            }
        }
    }
}

private fun pesoFile(b: Long) = if (b >= 1L shl 30) String.format(java.util.Locale.getDefault(), "%.1f GB", b / 1073741824.0) else "${b shr 20} MB"

@Composable
private fun percheArriva(v: JSONObject, daSolo: Boolean): String {
    fun tempo(s: Int) = if (s < 60) "${s.coerceAtLeast(1)} s" else if (s < 3600) "${(s + 30) / 60} min" else "${(s + 1800) / 3600} h"
    return when (v.testo("stato")) {
        "scarica" -> if (v.optLong("velocita") > 1000) stringResource(R.string.way_down, pesoFile(v.optLong("velocita"))) else if (v.optInt("fermo_s") > 600) stringResource(R.string.way_still, tempo(v.optInt("fermo_s"))) else stringResource(R.string.way_down_plain)
        "attesa" -> stringResource(R.string.way_wait, tempo(v.optInt("manca_s")))
        "usato" -> stringResource(R.string.way_used)
        else -> stringResource(if (daSolo) R.string.way_ready else R.string.way_ready_manual)
    }
}

/** Gli altri file in sospeso con lo stesso nome di serie: si sistemano insieme a questo. */
fun altriUguali(dubbi: List<JSONObject>, v: JSONObject): List<JSONObject> {
    fun nome(x: JSONObject) = x.optJSONObject("indizio")?.takeIf { it.testo("tipo") == "serie" && !it.isNull("episodio") }?.testo("cerca")?.lowercase()
    val mio = nome(v) ?: return emptyList()
    return dubbi.filter { it.testo("sorgente") != v.testo("sorgente") && it.isNull("sostituisce") && nome(it) == mio }
}

/** «Che cos'è?»: si cerca il titolo e si dice quale; per una serie anche stagione ed episodio. [manda] torna null se è andata, o cosa non va. */
@Composable
fun CheCose(v: JSONObject, altri: List<JSONObject>, cerca: suspend (String, String) -> JSONObject?, manda: suspend (JSONObject) -> JSONObject?, chiudi: () -> Unit) {
    val n = v.optJSONObject("indizio") ?: JSONObject()
    var testo by rememberSaveable { mutableStateOf(n.testo("cerca")) }
    var anno by rememberSaveable { mutableStateOf(n.testo("anno")) }
    var giro by remember { mutableStateOf(0) }
    var risultati by remember { mutableStateOf<List<JSONObject>?>(null) }
    var stato by remember { mutableStateOf("") }
    var scelta by remember { mutableStateOf<JSONObject?>(null) }
    var stagione by rememberSaveable { mutableStateOf((n.intero("stagione") ?: 1).toString()) }
    var episodio by rememberSaveable { mutableStateOf(n.intero("episodio")?.toString().orEmpty()) }
    var insieme by rememberSaveable { mutableStateOf(true) }
    var insisti by remember { mutableStateOf<JSONObject?>(null) }
    var mando by remember { mutableStateOf(false) }
    val lavori = rememberCoroutineScope()
    val nonRisponde = stringResource(R.string.offline_title); val niente = stringResource(R.string.no_results); val numeri = stringResource(R.string.what_numbers)
    LaunchedEffect(giro) {
        if (testo.isBlank()) { risultati = emptyList(); return@LaunchedEffect }
        risultati = null; stato = ""
        val r = cerca(testo.trim(), anno.trim())
        risultati = r?.oggetti("risultati").orEmpty()
        stato = if (r == null) nonRisponde else r.testo("errore").ifEmpty { if (risultati!!.isEmpty()) niente else "" }
    }
    fun porta(corpo: JSONObject) {
        if (mando) return
        mando = true; stato = ""; insisti = null
        lavori.launch {
            val r = manda(corpo)
            mando = false
            if (r == null) return@launch chiudi()
            if (r.testo("manca").isNotEmpty()) { stato = r.testo("manca"); insisti = JSONObject(corpo.toString()).put("comunque", true) }
            else stato = r.testo("errore").ifEmpty { nonRisponde }
        }
    }
    fun voce(x: JSONObject, st: Int? = null, ep: Int? = null) = JSONObject().put("sorgente", x.testo("sorgente")).put("revisione", x.opt("revisione")).apply { if (st != null) put("stagione", st).put("episodio", ep) }
    LazyColumn(Modifier.fillMaxWidth().navigationBarsPadding().imePadding(), contentPadding = PaddingValues(bottom = 24.dp)) {
        item {
            Column(Modifier.padding(horizontal = lato), Arrangement.spacedBy(8.dp)) {
                Text(stringResource(R.string.what_is_it), color = Colori.testo, fontSize = 21.sp, fontWeight = FontWeight.Bold)
                Text(v.testo("rel"), color = Colori.debole, fontSize = 13.sp, lineHeight = 18.sp)
            }
        }
        val t = scelta
        if (t == null) {
            item {
                Column(Modifier.padding(horizontal = lato, vertical = 12.dp), Arrangement.spacedBy(10.dp)) {
                    OutlinedTextField(testo, { testo = it }, Modifier.fillMaxWidth(), label = { Text(stringResource(R.string.what_title)) }, singleLine = true, keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search), keyboardActions = androidx.compose.foundation.text.KeyboardActions(onSearch = { giro++ }))
                    Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(10.dp), Alignment.CenterVertically) {
                        OutlinedTextField(anno, { anno = it.filter(Char::isDigit).take(4) }, Modifier.width(110.dp), label = { Text(stringResource(R.string.what_year)) }, singleLine = true, keyboardOptions = KeyboardOptions(keyboardType = androidx.compose.ui.text.input.KeyboardType.Number))
                        Pulsante(stringResource(R.string.search), principale = true) { giro++ }
                    }
                }
            }
            if (risultati == null) item { Text(stringResource(R.string.searching), Modifier.padding(lato), color = Colori.debole, fontSize = 14.sp) }
            items(risultati.orEmpty()) { x ->
                RigaTitolo(x.testo("poster").ifEmpty { null }, x.testo("titolo"), listOf(x.testo("anno"), stringResource(if (x.testo("tipo") == "film") R.string.what_movie else R.string.what_series)).filter { it.isNotEmpty() }.joinToString(" · "), {
                    if (x.testo("tipo") == "film") porta(JSONObject().put("tipo", "film").put("id", x.optInt("id")).put("voci", JSONArray().put(voce(v)))) else { scelta = x; stato = ""; insisti = null }
                })
            }
        } else item {
            Column(Modifier.padding(horizontal = lato, vertical = 12.dp), Arrangement.spacedBy(12.dp)) {
                Text(listOf(t.testo("titolo"), t.testo("anno")).filter { it.isNotEmpty() }.joinToString(" · "), color = Colori.testo, fontSize = 17.sp, fontWeight = FontWeight.SemiBold)
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    val cifre = KeyboardOptions(keyboardType = androidx.compose.ui.text.input.KeyboardType.Number)
                    OutlinedTextField(stagione, { stagione = it.filter(Char::isDigit).take(3) }, Modifier.weight(1f), label = { Text(stringResource(R.string.what_season)) }, singleLine = true, keyboardOptions = cifre)
                    OutlinedTextField(episodio, { episodio = it.filter(Char::isDigit).take(4) }, Modifier.weight(1f), label = { Text(stringResource(R.string.what_episode)) }, singleLine = true, keyboardOptions = cifre)
                }
            }
            if (altri.isNotEmpty()) Interruttore(stringResource(R.string.what_others, altri.size), stringResource(R.string.what_others_desc), insieme) { insieme = it }
            Row(Modifier.padding(horizontal = lato, vertical = 8.dp), Arrangement.spacedBy(8.dp)) {
                Pulsante(stringResource(R.string.back)) { scelta = null; stato = ""; insisti = null }
                Pulsante(stringResource(R.string.what_move), R.drawable.ic_spunta, principale = true, abilitato = !mando) {
                    val st = stagione.toIntOrNull(); val ep = episodio.toIntOrNull()
                    if (st == null || ep == null) { stato = numeri; return@Pulsante }
                    val voci = JSONArray().put(voce(v, st, ep))
                    // Gli altri tengono il loro numero; la stagione corretta vale per chi aveva la stessa.
                    if (insieme) altri.forEach { x -> val i = x.optJSONObject("indizio")!!; voci.put(voce(x, if (i.intero("stagione") == n.intero("stagione")) st else i.intero("stagione") ?: st, i.intero("episodio") ?: 0)) }
                    porta(JSONObject().put("tipo", "serie").put("id", t.optInt("id")).put("voci", voci))
                }
            }
        }
        if (mando || stato.isNotEmpty()) item {
            Column(Modifier.padding(horizontal = lato, vertical = 8.dp), Arrangement.spacedBy(8.dp)) {
                Text(if (mando) stringResource(R.string.what_moving) else stato, color = if (mando) Colori.tenue else Colori.stella, fontSize = 14.sp, lineHeight = 19.sp)
                insisti?.let { x -> Pulsante(stringResource(R.string.what_anyway)) { porta(x) } }
            }
        }
    }
}

@Composable
fun SchermataAttivita(o: JSONObject, indietro: () -> Unit) = PaginaElenco(stringResource(R.string.activity), indietro) {
    val adesso = o.oggetti("in_corso")
    sezione(R.string.now)
    if (adesso.isEmpty()) vuoto(R.string.idle)
    items(adesso) { v ->
        Riquadro {
            Text(v.testo("testo"), color = Colori.testo, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
            if (v.testo("dettaglio").isNotEmpty()) Text(v.testo("dettaglio"), color = Colori.debole, fontSize = 13.sp)
            if (!v.isNull("frazione")) Barra((v.optDouble("frazione", 0.0) * 100).toInt())
        }
    }
    val attese = o.optJSONArray("attese")
    if (attese != null && attese.length() > 0) { sezione(R.string.waiting); items((0 until attese.length()).map { attese.optString(it) }) { Text(it, Modifier.padding(horizontal = lato, vertical = 5.dp), color = Colori.tenue, fontSize = 14.sp, lineHeight = 19.sp) } }
    val finiti = o.oggetti("finiti")
    if (finiti.isNotEmpty()) { sezione(R.string.done); items(finiti) { v -> Text(v.testo("ora") + "  " + v.testo("testo") + if (v.optBoolean("ok")) "" else "  ⚠", Modifier.padding(horizontal = lato, vertical = 5.dp), color = if (v.optBoolean("ok")) Colori.tenue else Colori.stella, fontSize = 14.sp) } }
}

@Composable
fun SchermataNotifiche(o: JSONObject, indietro: () -> Unit, cancella: (Long?) -> Unit) = PaginaElenco(stringResource(R.string.notifications), indietro,
    { if (o.oggetti("voci").isNotEmpty()) Pulsante(stringResource(R.string.delete_all)) { cancella(null) } }) {
    val voci = o.oggetti("voci")
    if (voci.isEmpty()) vuoto(R.string.no_notifications)
    items(voci) { v ->
        val quando = android.text.format.DateUtils.getRelativeTimeSpanString((v.optDouble("quando", 0.0) * 1000).toLong()).toString()
        Riquadro {
            Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(8.dp), Alignment.CenterVertically) {
                Column(Modifier.weight(1f), Arrangement.spacedBy(5.dp)) {
                    Text(v.testo("titolo"), color = if (v.optBoolean("letta")) Colori.tenue else Colori.testo, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
                    Text(v.testo("testo"), color = Colori.tenue, fontSize = 14.sp, lineHeight = 19.sp)
                    Text(quando, color = Colori.debole, fontSize = 12.sp)
                }
                PulsanteIcona(R.drawable.ic_chiudi, stringResource(R.string.delete_notification, v.testo("titolo"))) { cancella(v.optLong("id")) }
            }
        }
    }
}

class GestiImpostazioni(val caffe: () -> Unit = {}, val avvisi: (Boolean) -> Unit = {}, val lingua: (String) -> Unit = {}, val saltaSigle: (Boolean) -> Unit = {}, val indirizzo: () -> Unit = {}, val sveglia: (() -> Unit)? = null, val esci: () -> Unit = {}, /** «spegni» o «sospendi» il PC. */ val arresto: (String) -> Unit = {}, val segnala: () -> Unit = {}, /** La versione nuova dell'app e come prenderla; null se è già a posto. */ val aggiorna: Pair<String, () -> Unit>? = null, val pc: (String, Any) -> Unit = { _, _ -> })

/** Un gruppo di impostazioni in un riquadro, come sul PC. */
private fun LazyListScope.gruppo(nome: Int, righe: @Composable ColumnScope.() -> Unit) = item(key = nome) {
    Column {
        Text(stringResource(nome), Modifier.padding(start = lato, end = lato, top = 20.dp, bottom = 8.dp).semantics { heading() }, color = Colori.testo, fontSize = 18.sp, fontWeight = FontWeight.Bold)
        Column(Modifier.fillMaxWidth().padding(horizontal = 10.dp).clip(RoundedCornerShape(16.dp)).background(Colori.pannello).padding(vertical = 8.dp), content = righe)
    }
}

@Composable
fun SchermataImpostazioni(app: String, indirizzo: String, avvisi: Boolean, saltaSigle: Boolean, lingua: String, pc: JSONObject?, indietro: () -> Unit, g: GestiImpostazioni) = PaginaElenco(stringResource(R.string.settings), indietro) {
    // Stesso ordine e stessi nomi della pagina del PC; ogni gruppo dice per chi vale.
    g.aggiorna?.let { (nuova, fai) -> gruppo(R.string.updates) { RigaAzione(stringResource(R.string.app_update), stringResource(R.string.app_update_help, nuova), R.drawable.ic_scarica, fai) } }
    gruppo(R.string.set_controls) {
        if (pc != null) {
            Scelta(stringResource(R.string.set_jump), listOf(5, 10, 15, 30), pc.intero("salto_s") ?: 10, { stringResource(R.string.set_seconds, it) }) { g.pc("salto_s", it) }
            Scelta(stringResource(R.string.set_next), listOf(0, 5, 10, 15, 30), pc.intero("prossimo_dopo") ?: 10, { if (it == 0) stringResource(R.string.set_next_manual) else stringResource(R.string.set_seconds, it) }) { g.pc("prossimo_dopo", it) }
        }
        Interruttore(stringResource(R.string.auto_skip), stringResource(R.string.skip_help), saltaSigle, g.saltaSigle)
        if (pc != null) {
            Interruttore(stringResource(R.string.set_forced_subs), stringResource(R.string.forced_help), pc.optBoolean("sottotitoli_forzati", true)) { g.pc("sottotitoli_forzati", it) }
            Scelta(stringResource(R.string.set_longer_subs), listOf(0, 1, 2), pc.intero("sottotitoli_extra") ?: 1, { if (it == 0) stringResource(R.string.normal_speed) else "+" + stringResource(R.string.set_seconds, it) }) { g.pc("sottotitoli_extra", it) }
        }
    }
    gruppo(R.string.notifications) {
        Interruttore(stringResource(R.string.app_alerts), stringResource(if (pc?.optBoolean("ntfy_attivo") == true) R.string.app_alerts_ntfy else R.string.app_alerts_help), avvisi, g.avvisi)
        if (pc != null) {
            Interruttore(stringResource(R.string.set_weekly), stringResource(R.string.set_weekly_help) + " " + stringResource(R.string.for_all_devices), pc.optBoolean("riepilogo_settimana")) { g.pc("riepilogo_settimana", it) }
            // ntfy è di terzi: qui compare solo per spegnerlo, se è stato acceso sul PC.
            if (pc.optBoolean("ntfy_attivo")) Interruttore(stringResource(R.string.set_phone_notifications), stringResource(R.string.set_phone_notifications_help), pc.optBoolean("ntfy_attivo")) { g.pc("ntfy_attivo", it) }
        }
    }
    gruppo(R.string.language) { Pastiglie { Pastiglia("Italiano", lingua == "it") { g.lingua("it") }; Pastiglia("English", lingua == "en") { g.lingua("en") } } }
    gruppo(R.string.your_pc) {
        if (pc != null) {
            RigaAzione(stringResource(R.string.pc_sleep), stringResource(R.string.pc_off_help), R.drawable.ic_pausa) { g.arresto("sospendi") }
            RigaAzione(stringResource(R.string.pc_off), stringResource(R.string.pc_off_help), R.drawable.ic_spegni) { g.arresto("spegni") }
        }
        g.sveglia?.let { RigaAzione(stringResource(R.string.wake), stringResource(R.string.wake_help), R.drawable.ic_sole, it) }
        RigaAzione(stringResource(R.string.change_address), indirizzo, R.drawable.ic_dispositivi, g.indirizzo)
        RigaAzione(stringResource(R.string.sign_out), stringResource(R.string.sign_out_help), R.drawable.ic_chiudi, g.esci)
        if (pc != null) Text(stringResource(R.string.on_pc_only), Modifier.padding(horizontal = lato, vertical = 10.dp), color = Colori.debole, fontSize = 13.sp, lineHeight = 18.sp)
    }
    gruppo(R.string.help_info) {
        RigaAzione(stringResource(R.string.report), stringResource(R.string.report_help), R.drawable.ic_attivita, g.segnala)
        RigaAzione(stringResource(R.string.coffee), stringResource(R.string.coffee_help), R.drawable.ic_pollice_su, g.caffe)
        Text(stringResource(R.string.versions, app, pc?.testo("versione")?.ifEmpty { null } ?: "—"), Modifier.padding(horizontal = lato, vertical = 8.dp), color = Colori.tenue, fontSize = 14.sp)
        androidx.compose.foundation.Image(painterResource(R.drawable.ic_tmdb), "TMDB", Modifier.padding(horizontal = lato, vertical = 8.dp))
        Text(stringResource(R.string.sources_text), Modifier.padding(horizontal = lato, vertical = 4.dp), color = Colori.debole, fontSize = 13.sp, lineHeight = 18.sp)
    }
}

/** Un numero fra pochi. */
@Composable
private fun Scelta(nome: String, valori: List<Int>, valore: Int, testo: @Composable (Int) -> String, scegli: (Int) -> Unit) = Column(Modifier.padding(top = 10.dp)) {
    Text(nome, Modifier.padding(horizontal = lato), color = Colori.testo, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
    Pastiglie { valori.forEach { v -> Pastiglia(testo(v), v == valore) { scegli(v) } } }
}

private fun iconaDispositivo(d: Dispositivo) = (d.nome + " " + d.app).let { n -> when {
    Regex("\\btv\\b|tizen", RegexOption.IGNORE_CASE).containsMatchIn(n) -> R.drawable.ic_serie
    Regex("iphone|android|telefono|phone", RegexOption.IGNORE_CASE).containsMatchIn(n) -> R.drawable.ic_telefono
    else -> R.drawable.ic_dispositivi
} }

@Composable
fun SceltaDispositivo(dispositivi: List<Dispositivo>?, premi: (Dispositivo) -> Unit) = Column(Modifier.padding(bottom = 24.dp)) {
    Text(stringResource(R.string.watch_on), Modifier.padding(horizontal = 20.dp, vertical = 10.dp).semantics { heading() }, color = Colori.testo, fontSize = 19.sp, fontWeight = FontWeight.Bold)
    if (dispositivi == null) Text(stringResource(R.string.searching), Modifier.padding(20.dp), color = Colori.debole, fontSize = 15.sp)
    else if (dispositivi.isEmpty()) Text(stringResource(R.string.no_devices), Modifier.padding(20.dp), color = Colori.debole, fontSize = 15.sp, lineHeight = 21.sp)
    else dispositivi.forEach { d -> RigaAzione(d.nome, listOf(d.app, d.guarda).filter { it.isNotEmpty() }.joinToString(" · "), iconaDispositivo(d)) { premi(d) } }
}
