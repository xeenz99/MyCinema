package it.mycinema.app

import androidx.activity.ComponentActivity
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsNode
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onRoot
import com.github.takahirom.roborazzi.captureRoboImage
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** Le stesse schermate su telefoni di ogni misura: niente esce dallo schermo e niente è troppo piccolo da toccare. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class MisureTest {
    @get:Rule val pagina = createAndroidComposeRule<ComponentActivity>()
    private val serie = leggiSerie(Esempi.di("serie"))
    private val scaricato = Scaricato("film/ilfaro", "Il faro di mezzanotte e le altre storie della costa", "", null, "f", 1, Scaricato.Stato.PRONTO, totale = 5_100_000_000)

    private val nomi = listOf("home", "film", "serie", "scelta", "taglia", "scaricati", "altro", "pc spento")
    @Composable private fun Schermata(nome: String) = when (nome) {
        "home" -> { Column { Box(Modifier.weight(1f)) { val s = androidx.compose.foundation.lazy.rememberLazyListState(); SchermataHome(Esempi.home, leggiScopri(Esempi.di("scopri")), Gesti(), stato = s); BarraAlta(s, 2) {} }; MenuBasso(Scheda.HOME) {} } }
        "film" -> SchermataFilm(leggiFilm(Esempi.di("film")), false, 2899, Gesti()) {}
        "serie" -> SchermataSerie(serie, { _, _ -> 0 }, { it.visto }, Gesti()) { _, _ -> }
        "scelta" -> ScegliScarico(SceltaScarico(serie, serie.stagioni[0].episodi[3], serie.stagioni[0]), 5, 3, {}, {}, {}, {})
        "taglia" -> ScegliTaglia(SceltaTaglia(Cosa.Film("x"), "Il faro di mezzanotte", "", null, listOf(Taglia(Qualita.ADATTA, 1, 5_100_000_000), Taglia(Qualita.MASSIMA, 2, 8_800_000_000), Taglia(Qualita.ORIGINALE, 0, 38_000_000_000)))) {}
        "scaricati" -> SchermataScaricati(listOf(scaricato), 50_000_000_000, mapOf("nebbia" to 3), emptyMap(), {}, {}, {}, {})
        "altro" -> SchermataAltro {}
        else -> SchermataAssente({}, {}, {}, false, {})
    }

    private fun controlla(misura: String) {
        var quale by mutableStateOf("home")
        pagina.setContent { Tema { Box(Modifier.fillMaxSize().background(Colori.fondo)) { androidx.compose.runtime.key(quale) { Schermata(quale) } } } }
        val guasti = mutableListOf<String>()
        for (nome in nomi) {
            quale = nome
            pagina.waitForIdle()
            pagina.onRoot().captureRoboImage("build/schermate/misure-$misura-$nome.png")
            val radice = pagina.onRoot(useUnmergedTree = true).fetchSemanticsNode()
            val largo = radice.size.width; val dp = pagina.density.density
            fun guarda(n: SemanticsNode) {
                val testo = (n.config.getOrNull(SemanticsProperties.ContentDescription)?.firstOrNull() ?: n.config.getOrNull(SemanticsProperties.Text)?.firstOrNull()?.text).orEmpty()
                if (n.config.getOrNull(SemanticsProperties.HorizontalScrollAxisRange) == null) {   // nelle file che scorrono di lato è giusto uscire
                    val x = n.positionInRoot.x
                    if (n.size.width > 0 && (x < -1 || x + n.size.width > largo + 1)) guasti += "$nome: «$testo» esce dallo schermo (${(x / dp).toInt()}..${((x + n.size.width) / dp).toInt()} di ${(largo / dp).toInt()})"
                    if (n.config.getOrNull(SemanticsActions.OnClick) != null && n.size.height / dp < 31) guasti += "$nome: «$testo» alto ${(n.size.height / dp).toInt()} dp, troppo poco per un dito"
                    n.children.forEach(::guarda)
                }
            }
            assertTrue(nome, radice.children.isNotEmpty())
            guarda(radice)
        }
        assertEquals("", guasti.distinct().joinToString("\n"))
    }

    @Test @Config(sdk = [34], qualifiers = "it-w320dp-h568dp-night-xhdpi") fun telefonoPiccolo() = controlla("piccolo")
    @Test @Config(sdk = [34], qualifiers = "it-w360dp-h740dp-night-xxhdpi") fun telefonoNormale() = controlla("normale")
    @Test @Config(sdk = [34], qualifiers = "it-w448dp-h998dp-night-xxhdpi") fun telefonoGrande() = controlla("grande")
    @Test @Config(sdk = [34], qualifiers = "it-w673dp-h841dp-night-xhdpi") fun pieghevoleAperto() = controlla("pieghevole")
}
