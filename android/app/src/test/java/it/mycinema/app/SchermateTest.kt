package it.mycinema.app

import androidx.activity.ComponentActivity
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.test.hasScrollToNodeAction
import androidx.compose.ui.test.onAllNodesWithContentDescription
import androidx.compose.ui.test.performTextInput
import com.github.takahirom.roborazzi.RoborazziOptions
import com.github.takahirom.roborazzi.captureRoboImage
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** Le schermate vere, disegnate senza telefono nella misura di un Galaxy S24 Ultra. Le immagini vanno in build/schermate. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "it-w412dp-h892dp-night-xhdpi")
class SchermateTest {
    @get:Rule val pagina = createAndroidComposeRule<ComponentActivity>()
    private val fatti = mutableListOf<String>()
    private val gesti = Gesti({ fatti += "apri ${it.id}" }, { fatti += "web $it" }, { id, _ -> fatti += "film $id" },
        { s, st, ep, _ -> fatti += "episodio $s $st $ep" }, { fatti += "indietro" })

    private fun mostra(contenuto: @Composable () -> Unit) =
        pagina.setContent { Tema { Box(Modifier.fillMaxSize().background(Colori.fondo)) { contenuto() } } }
    private fun foto(nome: String) = pagina.onRoot().captureRoboImage("build/schermate/$nome.png",
        roborazziOptions = RoborazziOptions(recordOptions = RoborazziOptions.RecordOptions(resizeScale = .75)))

    @Test fun home() {
        mostra { val stato = androidx.compose.foundation.lazy.rememberLazyListState()
            Column { Box(Modifier.weight(1f)) { SchermataHome(Esempi.home, leggiScopri(Esempi.di("scopri")), gesti, stato = stato); BarraAlta(stato, gesti.web) }; MenuBasso(gesti.web) { fatti += "altro" } } }
        foto("1-home")
        pagina.onNodeWithText("Riprendi 48:19").performClick()
        pagina.onNodeWithContentDescription("Cerca").performClick()
        pagina.onNodeWithText("Serie TV").performClick()
        pagina.onNodeWithText("Altro").performClick()
        assertEquals(listOf("film ilfaro", "web #/cerca", "web #/elenco/serie", "altro"), fatti)
        val elenco = pagina.onAllNodes(hasScrollToNodeAction()).onFirst()
        elenco.performScrollToNode(androidx.compose.ui.test.hasText("Popolari online"))
        foto("2-home-righe")
        pagina.onNodeWithText("Vento del nord").performClick()
        assertEquals("apri online-film-99", fatti.last())
    }

    @Test fun film() {
        val segnati = mutableListOf<Boolean>()
        mostra { SchermataFilm(leggiFilm(Esempi.di("film")), false, 2899, gesti) { segnati += it } }
        foto("3-film")
        pagina.onNodeWithText("Riprendi 48:19").performClick()
        pagina.onNodeWithText("Segna come visto").performClick()
        pagina.onNodeWithContentDescription("Indietro").performClick()
        assertEquals(listOf("film ilfaro", "indietro"), fatti)
        assertEquals(listOf(true), segnati)
    }

    @Test fun serie() {
        val segnati = mutableListOf<String>()
        mostra { SchermataSerie(leggiSerie(Esempi.di("serie")), { _, ep -> if (ep == 4) 1017 else 0 }, { it.visto }, gesti) { e, v -> segnati += e.map { it.ep }.toString() + v } }
        foto("4-serie")
        pagina.onNodeWithText("Riprendi S01E04 · 16:57").performClick()
        pagina.onNodeWithText("Segna la stagione come vista").performClick()
        val elenco = pagina.onAllNodes(hasScrollToNodeAction()).onFirst()
        elenco.performScrollToNode(hasContentDescription("Segna come visto, La diga"))
        pagina.onNodeWithContentDescription("Segna come visto, La diga").performClick()
        foto("5-serie-episodi")
        // Un episodio che non è sul PC non si può avviare.
        elenco.performScrollToNode(androidx.compose.ui.test.hasText("Il molo vuoto"))
        pagina.onNodeWithText("Il molo vuoto").performClick()
        assertEquals(listOf("episodio nebbia 1 4"), fatti)
        assertEquals(listOf("[1, 2, 3, 4, 5, 6, 7, 8]true", "[4]true"), segnati)
    }

    @Test fun serieDivisaGuardaConINumeriDelFile() {
        mostra { SchermataSerie(leggiSerie(Esempi.di("serie_divisa")), { _, _ -> 0 }, { it.visto }, gesti) { _, _ -> } }
        pagina.onNodeWithText("Guarda S02E01").performClick()
        assertEquals(listOf("episodio drago 1 2"), fatti)
    }

    @Test fun pin() {
        var pin = ""
        mostra { SchermataModulo("Collega il telefono", "Scrivi il PIN che vedi sul PC.", "PIN", "Entra", pin = true, errore = "PIN sbagliato.") { pin = it } }
        pagina.onNodeWithText("PIN").performTextInput("1234")
        foto("6-pin")
        pagina.onNodeWithText("Entra").performClick()
        assertEquals("1234", pin)
    }

    @Test fun pcSpento() {
        mostra { SchermataAssente({ fatti += "sveglia" }, { fatti += "riprova" }, { fatti += "indirizzo" }) }
        foto("7-pc-spento")
        for (t in listOf("Sveglia il PC", "Riprova", "Cambia indirizzo")) pagina.onNodeWithText(t).assertIsDisplayed().performClick()
        assertEquals(listOf("sveglia", "riprova", "indirizzo"), fatti)
    }
}
