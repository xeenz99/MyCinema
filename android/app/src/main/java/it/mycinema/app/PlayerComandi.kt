package it.mycinema.app

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.detectVerticalDragGestures
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.displayCutout
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.isSpecified
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.onLongClick
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.DpSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** Quale pannello è aperto a destra. */
enum class Pannello { TRACCE, OPZIONI }

/** «Sei sveglio?»: una risposta che continua e, se si è rimasti indietro, una che torna al punto giusto. */
class Domanda(val titolo: String, val testo: String, val si: String, val fai: () -> Unit, val no: String? = null, val torna: () -> Unit = {}, /** Il video sta andando: la domanda non deve coprirlo. */ val inCorso: Boolean = false)

/** Nel riquadro si legge solo una frase grande: si risponde toccandolo, con i pulsanti che mostra Android. */
@Composable
fun DomandaRiquadro(d: Domanda) = if (d.inCorso) Box(Modifier.fillMaxSize(), Alignment.BottomCenter) {
    Column(Modifier.fillMaxWidth().background(Color.Black.copy(alpha = .8f)).padding(horizontal = 8.dp, vertical = 5.dp), Arrangement.spacedBy(1.dp), Alignment.CenterHorizontally) {
        Text(d.titolo, color = Color.White, fontSize = 15.sp, fontWeight = FontWeight.Bold, maxLines = 1)
        Row(horizontalArrangement = Arrangement.spacedBy(4.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(stringResource(R.string.pip_awake), color = Color.White, fontSize = 12.sp, maxLines = 1)
            Icon(painterResource(R.drawable.ic_spunta), null, Modifier.size(15.dp), tint = Colori.accento)
        }
    }
} else Column(Modifier.fillMaxSize().background(Color.Black.copy(alpha = .82f)).padding(8.dp), Arrangement.spacedBy(5.dp, Alignment.CenterVertically), Alignment.CenterHorizontally) {
    Text(d.titolo, color = Color.White, fontSize = 17.sp, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center, maxLines = 2)
    Text(stringResource(R.string.pip_answer), color = Colori.tenue, fontSize = 12.sp, lineHeight = 15.sp, textAlign = TextAlign.Center)
    Row(horizontalArrangement = Arrangement.spacedBy(5.dp), verticalAlignment = Alignment.CenterVertically) {
        Icon(painterResource(R.drawable.ic_spunta), null, Modifier.size(15.dp), tint = Colori.accento)
        Text(d.si, color = Color.White, fontSize = 12.sp, maxLines = 1)
    }
    if (d.no != null) Row(horizontalArrangement = Arrangement.spacedBy(5.dp), verticalAlignment = Alignment.CenterVertically) {
        Icon(painterResource(R.drawable.ic_indietro), null, Modifier.size(15.dp), tint = Colori.accento)
        Text(d.no, color = Color.White, fontSize = 12.sp, maxLines = 1)
    }
}

/** Quanto spazio prende la fotocamera su ogni lato dello schermo, in pixel. */
data class Bordi(val sinistra: Int = 0, val alto: Int = 0, val destra: Int = 0, val basso: Int = 0) {
    /** Lo stesso spazio anche dal lato opposto: il video resta al centro dello schermo. */
    fun pari(): Bordi { val (x, y) = maxOf(sinistra, destra) to maxOf(alto, basso); return Bordi(x, y, x, y) }
}

/** La fotocamera finisce sopra l'immagine? Se sta già nella fascia nera il video resta al centro. */
fun coperta(formato: Int, aspetto: Float, larghezza: Int, altezza: Int, foro: Bordi): Boolean {
    if (foro == Bordi()) return false
    if (formato != 0 || aspetto <= 0f) return true
    val lato = (larghezza - minOf(larghezza.toFloat(), altezza * aspetto)) / 2
    val sopra = (altezza - minOf(altezza.toFloat(), larghezza / aspetto)) / 2
    val (x, y) = maxOf(foro.sinistra, foro.destra) to maxOf(foro.alto, foro.basso)
    return (x == 0 || x > lato) && (y == 0 || y > sopra)
}

/** Luminosità sul quarto sinistro (true), volume sul quarto destro (false): in mezzo strisciare non fa niente. */
fun latoGesto(x: Float, larghezza: Int): Boolean? = when { x < larghezza * .25f -> true; x > larghezza * .75f -> false; else -> null }

data class Scelta(val nome: String, val attiva: Boolean, val premi: () -> Unit)

/** Tutto ciò che si vede sopra il video. */
data class StatoPlayer(
    val titolo: String, val inPausa: Boolean = false, val caricamento: Boolean = false, val posizione: Double = 0.0, val durata: Double = 0.0, val caricato: Double = 0.0,
    val salta: String? = null, val prossimo: String? = null, val haProssimo: Boolean = false, val errore: String? = null, val diretto: Boolean? = null,
    val audio: List<Scelta> = emptyList(), val sottotitoli: List<Scelta> = emptyList(), val velocita: Float = 1f, val formato: Int = 0,
    val saltaDaSolo: Boolean = false, val salto: Int = 10, val orizzontale: Boolean = true, val pip: Boolean = true, /** Vuoto se lo schermo non ha il foro della fotocamera. */ val foroFuori: Boolean? = null, val bloccato: Boolean = false, val comandi: Boolean = true, val pannello: Pannello? = null,
    val indicatore: Pair<Boolean, Float>? = null, /** «Finisce alle 23:45». */ val finisce: String? = null,
    /** La scelta (null per un video sul telefono) e i Mbit/s di adesso, se la rete non regge l'originale. */ val qualita: String? = null, val banda: Double = 0.0, /** «4K»: quanto è grande il file. */ val misuraFile: String = "",
    val anteprime: Anteprime? = null,
    /** 0 piccoli, 1 normali, 2 grandi. */ val misuraSub: Int = 1, val scartoSub: Double = 0.0,
)

class GestiPlayer(
    val pausa: () -> Unit = {}, val vai: (Double) -> Unit = {}, val passo: (Int) -> Unit = {}, val chiudi: () -> Unit = {}, val comandi: () -> Unit = {},
    val pannello: (Pannello?) -> Unit = {}, val blocca: (Boolean) -> Unit = {}, val pip: () -> Unit = {}, val orizzontale: (Boolean) -> Unit = {}, val salta: () -> Unit = {},
    val prossimo: () -> Unit = {}, val annullaProssimo: () -> Unit = {}, val riprova: () -> Unit = {}, val velocita: (Float) -> Unit = {}, val qualita: (String) -> Unit = {}, val formato: (Int) -> Unit = {},
    val foroFuori: (Boolean) -> Unit = {}, val saltaDaSolo: (Boolean) -> Unit = {}, /** Luminosità (true) o volume: variazione da -1 a 1 dell'altezza dello schermo. */
    val regola: (Boolean, Float) -> Unit = { _, _ -> }, val fineRegola: () -> Unit = {},
    val anteprime: () -> Unit = {}, val misuraSub: (Int) -> Unit = {}, /** Secondi in più o in meno. */ val spostaSub: (Double) -> Unit = {},
)

private val sopra = listOf(Color.Black.copy(alpha = .75f), Color.Transparent)

/** Logical dp lanes: the 276 dp transport row is never covered by a landscape preview or offer. */
internal data class DisposizionePlayer(val largo: Float, val alto: Float, val taglioLaterale: Float = 0f) {
    val laterale get() = largo >= 520f && largo > alto
    val lato get() = ((largo - 276f) / 2f - 24f - taglioLaterale).coerceAtLeast(0f)
    val anteprimaLargo get() = minOf(200f, if (laterale) lato else (largo - 44f).coerceAtLeast(0f))
    val anteprimaAlto get() = minOf(104f, (if (laterale) alto - 176f else alto / 2f - 150f).coerceAtLeast(0f))
    val offerteLargo get() = minOf(380f, if (laterale) lato else (largo - 48f).coerceAtLeast(0f))
    fun offerteAlto(comandi: Boolean) = (if (laterale) alto - 216f else alto / 2f - 48f - (if (comandi) 110f else 24f)).coerceAtLeast(48f)
}

@Composable
fun ComandiPlayer(s: StatoPlayer, g: GestiPlayer) {
    val attuale by rememberUpdatedState(s)
    var anteprimaTempo by remember { mutableStateOf<Double?>(null) }
    LaunchedEffect(s.comandi, s.bloccato, s.errore) {
        if (!s.comandi || s.bloccato || s.errore != null) anteprimaTempo = null
    }
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val taglio = WindowInsets.displayCutout
        val densita = LocalDensity.current
        val direzione = LocalLayoutDirection.current
        val margine = with(densita) { maxOf(taglio.getLeft(densita, direzione), taglio.getRight(densita, direzione)).toDp().value }
        val layout = DisposizionePlayer(maxWidth.value, maxHeight.value, margine)
        // Superficie dei gesti: tocco, doppio tocco ai lati, scorrimento verticale.
        Box(Modifier.fillMaxSize().pointerInput(g) {
            detectTapGestures(
                onDoubleTap = { p -> if (!attuale.bloccato) when { p.x < size.width * .38f -> g.passo(-attuale.salto); p.x > size.width * .62f -> g.passo(attuale.salto); else -> g.pausa() } },
                onTap = { if (attuale.pannello != null) g.pannello(null) else g.comandi() },
            )
        }.pointerInput(g) {
            var sinistra = true
            var attivo = false
            detectVerticalDragGestures(
                // I bordi restano ai gesti di sistema.
                onDragStart = { p -> val lato = latoGesto(p.x, size.width); sinistra = lato == true; attivo = lato != null && !attuale.bloccato && attuale.pannello == null && p.y > size.height * .1f && p.y < size.height * .92f },
                onDragEnd = { g.fineRegola() }, onDragCancel = { g.fineRegola() },
            ) { cambio, dy -> if (attivo) { cambio.consume(); g.regola(sinistra, -dy / size.height) } }
        })

        if (s.bloccato) return@BoxWithConstraints Blocco(s.comandi, g)
        val bordi = Modifier.windowInsetsPadding(WindowInsets.displayCutout)

        AnimatedVisibility(s.comandi && s.errore == null, enter = fadeIn(), exit = fadeOut()) {
            // I segni non hanno più un cerchio dietro: un velo leggero li fa leggere anche su una scena chiara.
            Box(Modifier.fillMaxSize().background(Color.Black.copy(alpha = .3f))) {
                Box(Modifier.align(Alignment.TopCenter).fillMaxWidth().height(110.dp).background(Brush.verticalGradient(sopra)))
                Box(Modifier.align(Alignment.BottomCenter).fillMaxWidth().height(190.dp).background(Brush.verticalGradient(sopra.reversed())))
                Row(bordi.align(Alignment.TopCenter).fillMaxWidth().padding(horizontal = 16.dp, vertical = 10.dp), Arrangement.spacedBy(10.dp), Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text(s.titolo, Modifier.semantics { heading() }, color = Color.White, fontSize = 17.sp, fontWeight = FontWeight.Bold, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        if (s.finisce != null) Text(s.finisce, color = Color.White.copy(alpha = .75f), fontSize = 13.sp, maxLines = 1)
                    }
                    if (s.pip) Strumento(R.drawable.ic_pip, stringResource(R.string.pip), premi = g.pip)
                    Strumento(R.drawable.ic_chiudi, stringResource(R.string.close_video), premi = g.chiudi)
                }
                if (!s.caricamento) Row(Modifier.align(Alignment.Center), Arrangement.spacedBy(38.dp), Alignment.CenterVertically) {
                    Grande(R.drawable.ic_meno10, stringResource(R.string.back_n, s.salto), 60) { g.passo(-s.salto) }
                    Grande(if (s.inPausa) R.drawable.ic_play else R.drawable.ic_pausa, stringResource(if (s.inPausa) R.string.play else R.string.pause), 80, g.pausa)
                    // La carta del prossimo episodio arriva fin qui: a fine episodio andare avanti non serve.
                    if (s.prossimo != null) Spacer(Modifier.size(60.dp)) else Grande(R.drawable.ic_piu10, stringResource(R.string.forward_n, s.salto), 60) { g.passo(s.salto) }
                }
                // In basso, a portata di pollice: la barra e sotto ciò che si cambia guardando. In alto resta solo come uscire.
                Column(bordi.align(Alignment.BottomCenter).fillMaxWidth().padding(start = 20.dp, end = 20.dp, bottom = 10.dp)) {
                    BarraTempo(s, g, Modifier.fillMaxWidth()) { anteprimaTempo = it }
                    // Icona e nome in fila; con il telefono in verticale i nomi non ci stanno e restano le icone.
                    BoxWithConstraints(Modifier.fillMaxWidth()) {
                        val nomi = maxWidth >= 560.dp
                        Row(Modifier.fillMaxWidth(), Arrangement.SpaceAround, Alignment.CenterVertically) {
                            Strumento(R.drawable.ic_lucchetto, stringResource(R.string.lock), stringResource(R.string.lock_short).takeIf { nomi }) { g.blocca(true) }
                            Strumento(R.drawable.ic_sottotitoli, stringResource(R.string.audio_subtitles), stringResource(R.string.audio_subtitles).takeIf { nomi }) { g.pannello(if (s.pannello == Pannello.TRACCE) null else Pannello.TRACCE) }
                            Strumento(R.drawable.ic_impostazioni, stringResource(R.string.player_options), stringResource(R.string.settings).takeIf { nomi }) { g.pannello(if (s.pannello == Pannello.OPZIONI) null else Pannello.OPZIONI) }
                            if (s.haProssimo) Strumento(R.drawable.ic_prossimo, stringResource(R.string.next_episode), stringResource(R.string.next_episode).takeIf { nomi }, g.prossimo)
                        }
                    }
                }
            }
        }
        if (s.caricamento && s.errore == null) Column(Modifier.align(Alignment.Center), Arrangement.spacedBy(14.dp), Alignment.CenterHorizontally) {
            CircularProgressIndicator(Modifier.size(52.dp), color = Colori.accento)
            if (s.durata <= 0) Text(stringResource(R.string.loading_video), color = Colori.tenue, fontSize = 15.sp)
        }
        // Preview lives outside the slider column, so the timeline never shifts while dragging.
        val t = anteprimaTempo
        val a = s.anteprime
        if (s.comandi && s.errore == null && s.pannello == null && t != null && a != null &&
            layout.anteprimaAlto >= 24f && layout.anteprimaLargo >= 40f) {
            Column(bordi.align(if (layout.laterale) Alignment.CenterStart else Alignment.TopCenter)
                .padding(start = if (layout.laterale) 20.dp else 0.dp, top = if (layout.laterale) 0.dp else 80.dp),
                horizontalAlignment = Alignment.CenterHorizontally) {
                ImmagineBarra(a, t, layout.anteprimaLargo, layout.anteprimaAlto)
                Text(orologio(t.toInt()), color = Color.White, fontSize = 14.sp, fontWeight = FontWeight.Bold)
            }
        }
        val sollevato = if (s.comandi) 110.dp else 24.dp
        // The right lane is separate from preview and transport in landscape; portrait stays above the timeline.
        if (s.errore == null && (s.salta != null || s.prossimo != null)) Column(
            bordi.align(if (layout.laterale) Alignment.CenterEnd else Alignment.BottomEnd)
                .padding(end = 24.dp, bottom = if (layout.laterale) 0.dp else sollevato)
                .widthIn(max = layout.offerteLargo.dp).heightIn(max = layout.offerteAlto(s.comandi).dp)
                .verticalScroll(rememberScrollState()), Arrangement.spacedBy(12.dp), Alignment.End) {
            if (s.prossimo != null) Column(Modifier.clip(RoundedCornerShape(16.dp))
                .background(Colori.pannello.copy(alpha = .96f)).border(1.dp, Colori.bordo, RoundedCornerShape(16.dp)).padding(14.dp), Arrangement.spacedBy(10.dp)) {
                Text(s.prossimo, color = Colori.testo, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
                if (layout.offerteLargo < 280f) {
                    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Pulsante(stringResource(R.string.cancel), premi = g.annullaProssimo)
                        Pulsante(stringResource(R.string.watch_now), R.drawable.ic_play, principale = true, premi = g.prossimo)
                    }
                } else Riga { Pulsante(stringResource(R.string.watch_now), R.drawable.ic_play, principale = true, premi = g.prossimo); Pulsante(stringResource(R.string.cancel), premi = g.annullaProssimo) }
            }
            if (s.salta != null) Pulsante(s.salta, R.drawable.ic_prossimo, principale = true, premi = g.salta)
        }
        s.indicatore?.let { (luce, valore) -> Indicatore(luce, valore, Modifier.align(if (luce) Alignment.CenterStart else Alignment.CenterEnd).padding(horizontal = 40.dp)) }
        if (s.errore != null) Column(Modifier.fillMaxSize().background(Color.Black.copy(alpha = .85f)).padding(32.dp), Arrangement.spacedBy(16.dp, Alignment.CenterVertically), Alignment.CenterHorizontally) {
            Text(s.errore, color = Colori.testo, fontSize = 17.sp, textAlign = TextAlign.Center)
            Riga { Pulsante(stringResource(R.string.retry), principale = true, premi = g.riprova); Pulsante(stringResource(R.string.close_video), premi = g.chiudi) }
        }
        AnimatedVisibility(s.pannello != null, Modifier.align(Alignment.CenterEnd), enter = fadeIn(), exit = fadeOut()) {
            val aperto = remember { mutableStateOf(Pannello.TRACCE) }
            s.pannello?.let { aperto.value = it }   // mentre sfuma resta quello che era
            PannelloPlayer(aperto.value, s, g)
        }
    }
}

/** Un comando del player: il segno e, se c'è posto, il suo nome. */
@Composable
private fun Strumento(icona: Int, nome: String, scritta: String? = null, premi: () -> Unit) =
    Row(Modifier.clip(RoundedCornerShape(24.dp)).clickable(role = Role.Button, onClick = premi).semantics { contentDescription = nome }.heightIn(min = 48.dp).widthIn(min = 48.dp).padding(horizontal = 12.dp),
        Arrangement.spacedBy(9.dp, Alignment.CenterHorizontally), Alignment.CenterVertically) {
        Icon(painterResource(icona), null, Modifier.size(23.dp), tint = Color.White)
        if (scritta != null) Text(scritta, Modifier.clearAndSetSemantics { }, color = Color.White, fontSize = 14.sp, fontWeight = FontWeight.SemiBold, maxLines = 1)
    }

@Composable
private fun Grande(icona: Int, nome: String, lato: Int, premi: () -> Unit) =
    Box(Modifier.size(lato.dp).clip(CircleShape).clickable(role = Role.Button, onClick = premi).semantics { contentDescription = nome }, Alignment.Center) {
        Icon(painterResource(icona), null, Modifier.size((lato * .62f).dp), tint = Color.White)
    }

/** Un pezzo del foglio preparato dal PC. I fogli restano in memoria: spostarsi avanti e indietro non li richiede. */
@Composable
private fun ImmagineBarra(a: Anteprime, secondi: Double, largo: Float, alto: Float) {
    val p = a.punto(secondi)
    val scala = minOf(1f, largo / a.largo.coerceAtLeast(1), alto / a.alto.coerceAtLeast(1))
    val foglio = coil.compose.rememberAsyncImagePainter(coil.request.ImageRequest.Builder(androidx.compose.ui.platform.LocalContext.current).data(LocalImmagine.current(a.url + p.foglio)).size(coil.size.Size.ORIGINAL).build())
    Box(Modifier.size((a.largo * scala).dp, (a.alto * scala).dp).clip(RoundedCornerShape(10.dp)).background(Colori.pannello).drawWithContent {
        val k = size.width / a.largo
        translate(-p.x * k, -p.y * k) { with(foglio) { draw(androidx.compose.ui.geometry.Size(a.largo * a.colonne * k, foglio.intrinsicSize.takeIf { it.isSpecified }?.let { it.height * k } ?: (a.alto * a.righe * k))) } }
    })
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun BarraTempo(s: StatoPlayer, g: GestiPlayer, modifier: Modifier, anteprima: (Double?) -> Unit) {
    var trascina by remember { mutableStateOf(false) }
    var scelta by remember { mutableFloatStateOf(0f) }
    val durata = s.durata.toFloat().coerceAtLeast(1f)
    val valore = if (trascina) scelta else s.posizione.toFloat().coerceIn(0f, durata)
    val nome = stringResource(R.string.position)
    val colori = SliderDefaults.colors(thumbColor = Colori.accento, activeTrackColor = Colori.accento, inactiveTrackColor = Color.White.copy(alpha = .3f))
    val tocchi = remember { MutableInteractionSource() }
    Row(modifier, Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
        Text(orologio(valore.toInt()), color = Color.White, fontSize = 13.sp)
        Slider(value = valore, onValueChange = { trascina = true; scelta = it; anteprima(it.toDouble()); if (s.anteprime == null) g.anteprime() }, onValueChangeFinished = { g.vai(scelta.toDouble()); trascina = false; anteprima(null) }, valueRange = 0f..durata,
            enabled = s.durata > 0, modifier = Modifier.weight(1f).semantics { contentDescription = nome },
            colors = colori, interactionSource = tocchi, thumb = { SliderDefaults.Thumb(tocchi, colors = colori, thumbSize = DpSize(4.dp, 18.dp)) },
            track = { SliderDefaults.Track(it, Modifier.height(6.dp), enabled = s.durata > 0, colors = colori, drawStopIndicator = null, thumbTrackGapSize = 2.dp) })
        Text(orologio(s.durata.toInt()), color = Colori.tenue, fontSize = 13.sp)
    }
}

@Composable
private fun Blocco(visibile: Boolean, g: GestiPlayer) {
    val nome = stringResource(R.string.unlock)
    Box(Modifier.fillMaxSize()) {
        if (visibile) Column(Modifier.align(Alignment.BottomCenter).padding(bottom = 36.dp), Arrangement.spacedBy(8.dp), Alignment.CenterHorizontally) {
            Box(Modifier.size(64.dp).clip(CircleShape).background(Color.Black.copy(alpha = .6f)).border(1.dp, Color.White.copy(alpha = .5f), CircleShape)
                .pointerInput(g) { detectTapGestures(onLongPress = { g.blocca(false) }) }
                .semantics { contentDescription = nome; onLongClick { g.blocca(false); true } }, Alignment.Center) { Icon(painterResource(R.drawable.ic_lucchetto), null, Modifier.size(28.dp), tint = Color.White) }
            Text(nome, color = Color.White, fontSize = 14.sp)
        }
    }
}

@Composable
private fun Indicatore(luce: Boolean, valore: Float, modifier: Modifier) {
    val nome = stringResource(if (luce) R.string.brightness else R.string.volume) + " " + (valore * 100).toInt() + "%"
    Column(modifier.semantics { contentDescription = nome }.clip(RoundedCornerShape(18.dp)).background(Color.Black.copy(alpha = .6f)).padding(12.dp), Arrangement.spacedBy(10.dp), Alignment.CenterHorizontally) {
        Box(Modifier.size(6.dp, 130.dp).clip(CircleShape).background(Color.White.copy(alpha = .25f)), Alignment.BottomCenter) {
            Box(Modifier.fillMaxWidth().fillMaxHeight(valore.coerceIn(0f, 1f)).background(Color.White))
        }
        Icon(painterResource(if (luce) R.drawable.ic_sole else R.drawable.ic_volume), null, Modifier.size(22.dp), tint = Color.White)
    }
}

@Composable
private fun PannelloPlayer(quale: Pannello, s: StatoPlayer, g: GestiPlayer) = Column(Modifier.fillMaxHeight().widthIn(max = 340.dp).fillMaxWidth().background(Colori.pannello.copy(alpha = .98f))
    .windowInsetsPadding(WindowInsets.displayCutout).verticalScroll(rememberScrollState()).padding(vertical = 14.dp)) {
    val titolo: @Composable (Int) -> Unit = { Text(stringResource(it).uppercase(), Modifier.padding(horizontal = 20.dp, vertical = 8.dp).semantics { heading() }, color = Colori.accento, fontSize = 12.sp, fontWeight = FontWeight.Bold) }
    val voce: @Composable (Scelta) -> Unit = { v ->
        Row(Modifier.fillMaxWidth().clickable(role = Role.RadioButton, onClick = v.premi).semantics { selected = v.attiva }.heightIn(min = 48.dp).padding(horizontal = 20.dp, vertical = 8.dp), Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
            Text(v.nome, Modifier.weight(1f), color = if (v.attiva) Color.White else Colori.tenue, fontSize = 15.sp, fontWeight = if (v.attiva) FontWeight.Bold else FontWeight.Normal)
            if (v.attiva) Icon(painterResource(R.drawable.ic_spunta), null, Modifier.size(20.dp), tint = Colori.accento)
        }
    }
    val nota: @Composable (Int) -> Unit = { Text(stringResource(it), Modifier.padding(horizontal = 20.dp, vertical = 8.dp), color = Colori.debole, fontSize = 14.sp, lineHeight = 19.sp) }
    if (quale == Pannello.TRACCE) {
        titolo(R.string.audio_language)
        s.audio.forEach { voce(it) }
        if (s.audio.size == 1) nota(R.string.one_audio)
        titolo(R.string.subtitles)
        if (s.sottotitoli.isEmpty()) nota(R.string.no_subtitles) else s.sottotitoli.forEach { voce(it) }
        if (s.sottotitoli.isNotEmpty() && !s.sottotitoli[0].attiva) {   // il primo è «Disattivati»
            titolo(R.string.sub_size)
            Row(Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 4.dp), Arrangement.spacedBy(8.dp)) {
                listOf(R.string.sub_small, R.string.sub_normal, R.string.sub_large).forEachIndexed { i, n -> Pastiglia(stringResource(n), s.misuraSub == i) { g.misuraSub(i) } }
            }
            titolo(R.string.sub_sync)
            Row(Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 4.dp), Arrangement.spacedBy(8.dp), Alignment.CenterVertically) {
                Pastiglia(stringResource(R.string.sub_earlier), false) { g.spostaSub(-.5) }
                Pastiglia(stringResource(R.string.sub_later), false) { g.spostaSub(.5) }
                if (s.scartoSub != 0.0) Text(String.format(java.util.Locale.getDefault(), "%+.1f s", s.scartoSub), color = Color.White, fontSize = 15.sp, fontWeight = FontWeight.Bold)
            }
        }
        return@Column
    }
    val interruttore: @Composable (Int, Boolean, (Boolean) -> Unit) -> Unit = { nome, acceso, cambia ->
        Row(Modifier.fillMaxWidth().clickable(role = Role.Switch) { cambia(!acceso) }.heightIn(min = 56.dp).padding(horizontal = 20.dp), Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
            Text(stringResource(nome), Modifier.weight(1f), color = Colori.testo, fontSize = 15.sp)
            Switch(acceso, null, colors = SwitchDefaults.colors(checkedTrackColor = Colori.accento))
        }
    }
    titolo(R.string.picture)
    listOf(R.string.picture_original, R.string.picture_fill, R.string.picture_stretch).forEachIndexed { i, n -> voce(Scelta(stringResource(n), s.formato == i) { g.formato(i) }) }
    s.foroFuori?.let { interruttore(R.string.avoid_camera, it, g.foroFuori) }
    s.qualita?.let { q ->
        titolo(R.string.quality)
        listOf("auto" to R.string.quality_auto, "originale" to R.string.quality_original, "12" to R.string.quality_high, "5" to R.string.quality_medium, "2" to R.string.quality_low).forEach { (v, n) -> voce(Scelta(if (v == "originale" && s.misuraFile.isNotEmpty()) stringResource(R.string.quality_original_size, s.misuraFile) else stringResource(n), q == v) { g.qualita(v) }) }
        if (s.banda > 0) Text(stringResource(R.string.quality_now, s.banda.toString().removeSuffix(".0")), Modifier.padding(horizontal = 20.dp, vertical = 8.dp), color = Colori.debole, fontSize = 13.sp)
    }
    titolo(R.string.speed)
    listOf(.75f, 1f, 1.25f, 1.5f, 2f).forEach { v -> voce(Scelta(if (v == 1f) stringResource(R.string.normal_speed) else "$v×", s.velocita == v) { g.velocita(v) }) }
    interruttore(R.string.keep_landscape, s.orizzontale, g.orizzontale)
    if (!s.orizzontale) nota(R.string.follows_phone)
    interruttore(R.string.auto_skip, s.saltaDaSolo, g.saltaDaSolo)
    s.diretto?.let { Text(stringResource(if (it) R.string.direct else R.string.converted), Modifier.padding(horizontal = 20.dp, vertical = 10.dp), color = Colori.debole, fontSize = 13.sp) }
}
