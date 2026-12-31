package it.mycinema.app

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.material3.LocalTextStyle
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathMeasure
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import coil.compose.AsyncImage
import kotlin.math.absoluteValue

/** Gli stessi colori di ui_web/app.css. */
object Colori {
    val fondo = Color(0xFF07070B)
    val pannello = Color(0xFF15151E)
    val vetro = Color(0x1AFFFFFF)
    val bordo = Color(0x24FFFFFF)
    val testo = Color(0xFFF4F1EE)
    val tenue = Color(0xFFCDC8D6)
    val debole = Color(0xFFA7A2B5)
    val accento = Color(0xFF2FE0A6)
    val accento2 = Color(0xFFC9F24B)
    val ok = Color(0xFFB5EA4E)
    val stella = Color(0xFFFFB547)
    val sfumatura = Brush.linearGradient(listOf(accento, accento2))
}

@Composable
fun Tema(contenuto: @Composable () -> Unit) = MaterialTheme(
    colorScheme = darkColorScheme(
        primary = Colori.accento, onPrimary = Color.Black, background = Colori.fondo, onBackground = Colori.testo,
        surface = Colori.pannello, onSurface = Colori.testo, onSurfaceVariant = Colori.tenue, error = Color(0xFFFF8A8A),
    ),
    // Ogni testo dice da sé misura e peso: niente spaziature aggiunte da Material.
    content = { CompositionLocalProvider(LocalTextStyle provides TextStyle.Default, content = contenuto) },
)

/** Le immagini del PC. La sessione va solo al PC scelto, mai a un altro indirizzo. */
fun caricatore(contesto: android.content.Context, p: Pc?): coil.ImageLoader = coil.ImageLoader.Builder(contesto.applicationContext).crossfade(true).okHttpClient {
    ReteCasa.adatta(okhttp3.OkHttpClient.Builder(), p?.let { java.net.URL(it.origine).host }.orEmpty()).followRedirects(false).followSslRedirects(false).addInterceptor { catena ->
        val richiesta = catena.request()
        val cookie = if (p != null && richiesta.url.toString().startsWith(p.origine + "/")) p.cookie() else null
        catena.proceed(if (cookie == null) richiesta else richiesta.newBuilder().header("Cookie", cookie).build())
    }.build()
}.build()

/** Dal percorso dato dal PC all'indirizzo completo; null dove le immagini non servono (prove). */
val LocalImmagine = staticCompositionLocalOf<(String?) -> String?> { { null } }

private val tinte = listOf(0xFF3B2A5E, 0xFF5E2A3B, 0xFF1F4A5E, 0xFF5E4A1F, 0xFF2A5E45, 0xFF46305E).map(::Color)

/** Copertina o sfondo. Sotto c'è sempre il titolo su una tinta: se l'immagine manca il riquadro resta leggibile. */
@Composable
fun Copertina(percorso: String?, titolo: String, modifier: Modifier = Modifier, conTitolo: Boolean = true) {
    val tinta = tinte[(titolo.hashCode() % tinte.size).absoluteValue]
    Box(modifier.background(Brush.linearGradient(listOf(tinta, Colori.fondo))), contentAlignment = Alignment.Center) {
        if (conTitolo) Text(titolo, Modifier.padding(10.dp), color = Color.White.copy(alpha = .8f), fontSize = 13.sp, fontWeight = FontWeight.SemiBold,
            textAlign = TextAlign.Center, maxLines = 4, overflow = TextOverflow.Ellipsis)
        LocalImmagine.current(percorso)?.let {
            AsyncImage(model = it, contentDescription = null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
        }
    }
}

/** Dove sei arrivato in un episodio: il contorno della copertina si riempie dal centro in alto, in senso orario. */
@Composable
fun Contorno(pct: Int, raggio: Dp, modifier: Modifier = Modifier, spessore: Dp = 3.dp) {
    val descrizione = stringResource(R.string.progress, pct)
    Box(modifier.semantics { contentDescription = descrizione }.drawWithCache {
        val s = spessore.toPx()
        val m = s / 2
        val d = 2 * (raggio.toPx() - m).coerceAtLeast(1f)
        val (w, h) = size
        val giro = Path().apply {
            moveTo(w / 2, m)
            arcTo(Rect(w - m - d, m, w - m, m + d), -90f, 90f, false)
            arcTo(Rect(w - m - d, h - m - d, w - m, h - m), 0f, 90f, false)
            arcTo(Rect(m, h - m - d, m + d, h - m), 90f, 90f, false)
            arcTo(Rect(m, m, m + d, m + d), 180f, 90f, false)
            lineTo(w / 2, m)
        }
        val fatto = Path()
        PathMeasure().apply { setPath(giro, false); getSegment(0f, length * pct.coerceIn(3, 100) / 100f, fatto, true) }
        onDrawBehind {
            drawPath(giro, Color.White.copy(alpha = .22f), style = Stroke(s))
            drawPath(fatto, Colori.accento, style = Stroke(s, cap = StrokeCap.Round))
        }
    })
}

@Composable
fun Barra(pct: Int, modifier: Modifier = Modifier, altezza: Dp = 4.dp) {
    val descrizione = stringResource(R.string.progress, pct)
    Box(modifier.fillMaxWidth().height(altezza).clip(CircleShape).background(Color.White.copy(alpha = .22f))
        .semantics { contentDescription = descrizione }) {
        Box(Modifier.fillMaxWidth(pct.coerceIn(0, 100) / 100f).fillMaxHeight().clip(CircleShape).background(Colori.sfumatura))
    }
}

@Composable
fun Etichetta(testo: String, colore: Color = Color.Black.copy(alpha = .72f), modifier: Modifier = Modifier, coloreTesto: Color = Color.White) =
    Text(testo, modifier.clip(RoundedCornerShape(7.dp)).background(colore).padding(horizontal = 7.dp, vertical = 3.dp),
        color = coloreTesto, fontSize = 11.sp, fontWeight = FontWeight.Bold, maxLines = 1)

@Composable
fun Pulsante(testo: String, icona: Int? = null, principale: Boolean = false, modifier: Modifier = Modifier, abilitato: Boolean = true, premi: () -> Unit) {
    val forma = RoundedCornerShape(999.dp)
    val colore = if (principale) Color.Black else Colori.testo
    Row(
        modifier.clip(forma)
            .then(if (principale) Modifier.background(Color.White) else Modifier.background(Colori.vetro).border(1.dp, Colori.bordo, forma))
            .clickable(enabled = abilitato, role = Role.Button, onClick = premi)
            .defaultMinSize(minHeight = 48.dp).padding(horizontal = 18.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterHorizontally), verticalAlignment = Alignment.CenterVertically,
    ) {
        if (icona != null) Icon(painterResource(icona), null, Modifier.size(20.dp), tint = colore)
        Text(testo, color = colore, fontSize = 15.sp, fontWeight = FontWeight.Bold, maxLines = 1, overflow = TextOverflow.Ellipsis)
    }
}

@Composable
fun PulsanteIcona(icona: Int, descrizione: String, modifier: Modifier = Modifier, premi: () -> Unit) =
    Box(modifier.size(48.dp).clip(CircleShape).background(Color.Black.copy(alpha = .45f))
        .clickable(role = Role.Button, onClickLabel = descrizione, onClick = premi).semantics { contentDescription = descrizione },
        contentAlignment = Alignment.Center) { Icon(painterResource(icona), null, Modifier.size(24.dp), tint = Color.White) }

@Composable
fun Riga(modifier: Modifier = Modifier, contenuto: @Composable RowScope.() -> Unit) =
    Row(modifier, Arrangement.spacedBy(8.dp), Alignment.CenterVertically, contenuto)
