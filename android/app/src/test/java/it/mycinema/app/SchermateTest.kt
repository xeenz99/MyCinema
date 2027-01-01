package it.mycinema.app

import androidx.activity.ComponentActivity
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.ui.unit.dp
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.test.hasScrollToNodeAction
import androidx.compose.ui.test.onAllNodesWithContentDescription
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.swipe
import androidx.compose.foundation.verticalScroll
import com.github.takahirom.roborazzi.RoborazziOptions
import com.github.takahirom.roborazzi.captureRoboImage
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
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
    private val gesti = Gesti(apri = { fatti += "apri ${it.id}" }, vai = { fatti += "vai $it" }, guardaFilm = { id, _ -> fatti += "film $id" },
        guardaEpisodio = { s, st, ep, _ -> fatti += "episodio $s $st $ep" }, indietro = { fatti += "indietro" }, scarica = { c, _, _, _ -> fatti += "scarica ${c.chiave}" },
        scaricaSerie = { s, e, st -> fatti += "scegli ${s.base.id} ${st.n} ${e?.ep}" }, segui = { s, n -> fatti += "segui $s $n" }, ferma = { fatti += "ferma ${it.chiave}" }, guardaSu = { fatti += "tv ${it.chiave}" }, lista = { p, si -> fatti += "lista ${p.titolo} $si" })
    private val cast = listOf(Persona(5, "Lena Marini", "Ada", null), Persona(6, "Ugo Testa", "Il guardiano", null))

    private fun mostra(contenuto: @Composable () -> Unit) =
        pagina.setContent { Tema { Box(Modifier.fillMaxSize().background(Colori.fondo)) { contenuto() } } }
    private fun foto(nome: String) = pagina.onRoot().captureRoboImage("build/schermate/$nome.png",
        roborazziOptions = RoborazziOptions(recordOptions = RoborazziOptions.RecordOptions(resizeScale = .75)))

    @Test fun sagaApreDirettamenteIlFilmLocale() {
        val dati = Esempi.di("film")
        val parte = JSONObject().put("tipo", "film").put("hai", true).put("film", "locale")
            .put("voce", JSONObject().put("tmdb_id", 9))
        dati.put("saga", JSONObject().put("nome", "Saga").put("parti", org.json.JSONArray().put(parte)))
        assertEquals("film/locale", leggiFilm(dati).parti.single().chiave)
    }

    /** The rows of linked titles arrive apart for a series, and open its own pages. */
    @Test fun titoliCollegatiDallaSerie() {
        fun parte(tipo: String, titolo: String) = JSONObject().put("tipo", tipo).put("titolo", titolo).put("anno", "2021").put("voce", JSONObject().put("tmdb_id", 9))
        val parti = org.json.JSONArray().put(parte("film", "Primo").put("hai", true).put("film", "primo")).put(parte("serie", "Questa").put("questo", true).put("tmdb", 7)).put(parte("serie", "Terza").put("tmdb", 8))
        val gruppi = leggiGruppi(JSONObject().put("collegati", JSONObject().put("nome", "Universo").put("parti", parti)).put("altre", JSONObject().put("nome", "Vuoto").put("parti", org.json.JSONArray())))
        assertEquals(listOf("Universo"), gruppi.map { it.first })
        assertEquals(listOf("film/primo", "titolo/serie-7", "titolo/serie-8"), gruppi.single().second.map { it.chiave })
        assertTrue(leggiGruppi(JSONObject()).isEmpty())
        mostra { SchermataSerie(leggiSerie(Esempi.di("serie")), { _, _ -> 0 }, { it.visto }, gesti, Extra(gruppi = gruppi)) { _, _ -> } }
        pagina.onAllNodes(hasScrollToNodeAction()).onFirst().performScrollToNode(hasText("Primo"))
        pagina.onNodeWithText("Primo").performClick()
        assertEquals("vai film/primo", fatti.last())
    }

    /** A title just watched comes first, and the row shows it instead of staying on the ones from before. */
    @Test fun continuaMostraSubitoLUltimoGuardato() {
        fun voce(n: Int) = Esempi.home.continua.first().copy(film = "f$n", serie = null, titolo = "Continua $n")
        val home = androidx.compose.runtime.mutableStateOf(Esempi.home.copy(evidenza = emptyList(), continua = (1..6).map(::voce)))
        mostra { SchermataHome(home.value, null, gesti) }
        pagina.onNodeWithText("Continua 1").assertIsDisplayed()
        pagina.runOnIdle { home.value = home.value.copy(continua = listOf(voce(6)) + (1..5).map(::voce)) }
        pagina.waitForIdle()
        pagina.onNodeWithText("Continua 6").assertIsDisplayed()
    }

    /** Scrolling a title's page, the back button stays in its place. */
    @Test fun indietroRestaFermo() {
        mostra { SchermataSerie(leggiSerie(Esempi.di("serie")), { _, _ -> 0 }, { it.visto }, gesti, Extra(cast = cast)) { _, _ -> } }
        pagina.onAllNodes(hasScrollToNodeAction()).onFirst().performScrollToNode(hasText("Lena Marini"))
        foto("3b-serie-scorsa")
        pagina.onNodeWithContentDescription("Indietro").assertIsDisplayed().performClick()
        assertEquals("indietro", fatti.last())
    }

    @Test fun codaDaCopertina() {
        val film = Esempi.home.evidenza.first().copy(tipo = "film", online = false, id = "locale", titolo = "Prova")
        val selezione = androidx.compose.runtime.mutableStateOf(emptySet<String>())
        mostra {
            val coda = CodaCopertine(setOf(film.id), selezione.value) { id, aggiungi ->
                fatti += "$id $aggiungi"
                selezione.value = if (aggiungi) setOf(id) else emptySet()
            }
            androidx.compose.runtime.CompositionLocalProvider(LocalCoda provides coda) {
                Column {
                    SchedaTitolo(film) { fatti += "apri" }
                    SchedaTitolo(film.copy(online = true)) { fatti += "online" }
                    SchedaTitolo(film.copy(tipo = "serie")) { fatti += "serie" }
                }
            }
        }
        pagina.onNodeWithContentDescription("Aggiungi alla coda, Prova").performClick()
        pagina.onNodeWithContentDescription("Togli dalla coda, Prova").performClick()
        assertEquals(listOf("locale true", "locale false"), fatti)
    }

    @Test fun codaOltreLaVentesimaPosizione() {
        val ids = org.json.JSONArray((1..25).map { "id$it" })
        val home = leggiHome(JSONObject().put("pronta", true).put("coda_ids", ids)) as EsitoHome.Pronta
        assertTrue("id25" in home.home.inCoda)
    }

    @Test fun vetrinaMostraImmagineIntera() {
        val titolo = Esempi.home.evidenza.first().copy(sfondo = "wide", poster = "portrait")
        assertEquals(listOf("wide", "portrait"), immaginiVetrina(titolo))
        assertEquals(listOf("portrait"), immaginiVetrina(titolo.copy(sfondo = null)))
        assertEquals(listOf("portrait"), immaginiVetrina(titolo.copy(sfondo = "portrait")))
        assertTrue(immaginiVetrina(titolo.copy(sfondo = " ", poster = null)).isEmpty())
        for (width in listOf(320f, 360f, 412f, 448f, 480f)) {
            val area = androidx.compose.ui.geometry.Size(width, width * 9f / 16f)
            for (image in listOf(androidx.compose.ui.geometry.Size(342f, 513f), androidx.compose.ui.geometry.Size(1280f, 720f))) {
                val scale = scalaVetrina.computeScaleFactor(image, area)
                assertEquals(scale.scaleX, scale.scaleY, 0.001f)
                assertTrue(scale.scaleX > 0f && image.width * scale.scaleX <= area.width + 0.01f)
                assertTrue(image.height * scale.scaleY <= area.height + 0.01f)
            }
        }
    }

    /** Video del proprietario, 28 dicembre: scorrendo i titoli grandi, immagine, pulsanti e righe sotto saltavano in su e in giù. */
    @Test fun vetrinaFermaMentreSiScorre() {
        val base = Esempi.home.evidenza.first()
        val mischia = listOf(
            base.copy(id = "a", titolo = "Uno", generi = emptyList(), motivo = "", online = false, tipo = "film"),
            base.copy(id = "b", titolo = "Un titolo molto lungo che deve per forza andare a capo due volte", online = true, tipo = "film", motivo = "Titoli del momento"),
            base.copy(id = "c", titolo = "Tre", generi = listOf("Fantascienza", "Avventura", "Animazione"), online = false, tipo = "serie", azione = null))
        val elenco = androidx.compose.runtime.mutableStateOf(mischia)
        val carattere = androidx.compose.runtime.mutableStateOf(1f)
        mostra {
            val d = androidx.compose.ui.platform.LocalDensity.current
            androidx.compose.runtime.CompositionLocalProvider(androidx.compose.ui.platform.LocalDensity provides androidx.compose.ui.unit.Density(d.density, carattere.value)) {
                Column(Modifier.verticalScroll(androidx.compose.foundation.rememberScrollState())) { Vetrina(elenco.value, emptyList(), gesti); androidx.compose.material3.Text("RIGA SOTTO") }
            }
        }
        fun sotto() = pagina.onNodeWithText("RIGA SOTTO").fetchSemanticsNode().positionInRoot.y
        fun pulsanti() = pagina.onAllNodesWithText("Dettagli").fetchSemanticsNodes().filter { it.boundsInRoot.width > 0 }.map { it.positionInRoot.y + it.size.height }.distinct()
        for (grande in listOf(1f, 2f)) {
            carattere.value = grande
            pagina.waitForIdle()
            val riga = sotto()
            val tasti = pulsanti()
            assertEquals(1, tasti.size)
            for (n in 1..2) {
                pagina.onRoot().performTouchInput { swipe(androidx.compose.ui.geometry.Offset(width * .8f, 300f), androidx.compose.ui.geometry.Offset(width * .1f, 300f), 200) }
                pagina.waitForIdle()
                pagina.onNodeWithText(mischia[n].titolo).assertIsDisplayed()
                assertEquals(riga, sotto(), .5f)
                assertEquals(tasti, pulsanti())
            }
            if (grande == 1f) foto("1b-home-terza")
            repeat(2) {
                pagina.onRoot().performTouchInput { swipe(androidx.compose.ui.geometry.Offset(width * .1f, 300f), androidx.compose.ui.geometry.Offset(width * .9f, 300f), 200) }
                pagina.waitForIdle()
            }
            pagina.onNodeWithText("Uno").assertIsDisplayed()
            assertEquals(riga, sotto(), .5f)
        }
        // La Home riletta: il titolo davanti resta quello, anche se l'ordine è cambiato. Un doppione non la fa cadere.
        elenco.value = listOf(mischia[2], mischia[1], mischia[0], mischia[1])
        pagina.waitForIdle()
        pagina.onNodeWithText("Uno").assertIsDisplayed()
        // Uno solo.
        elenco.value = mischia.take(1)
        pagina.waitForIdle()
        pagina.onNodeWithText("Uno").assertIsDisplayed()
    }

    /** No line where the picture of the big title ends: its last rows are the colour of the page. */
    @Test fun vetrinaSfumaSenzaRiga() {
        mostra { Vetrina(Esempi.home.evidenza.take(1).map { it.copy(titolo = "Uno", motivo = "") }, emptyList(), gesti) }
        val i = java.io.File("build/schermate/1c-sfumatura.png").also { pagina.onRoot().captureRoboImage(it.path) }.let { android.graphics.BitmapFactory.decodeFile(it.path) }
        val fondo = android.graphics.Color.rgb(7, 7, 11)
        fun lontano(y: Int) = i.getPixel(i.width - 5, y).let { p -> maxOf(kotlin.math.abs(android.graphics.Color.red(p) - android.graphics.Color.red(fondo)), kotlin.math.abs(android.graphics.Color.green(p) - android.graphics.Color.green(fondo)), kotlin.math.abs(android.graphics.Color.blue(p) - android.graphics.Color.blue(fondo))) }
        val fine = 120 + i.width * 9 / 16   // 60 dp above the picture, two pixels each
        assertTrue("the picture area is drawn", lontano(fine / 2) > 8)
        for (y in fine - 8..fine + 8) assertTrue("row $y: ${lontano(y)}", lontano(y) <= 4)
        for (y in 1 until fine) assertTrue("step at $y", kotlin.math.abs(lontano(y) - lontano(y - 1)) <= 4)
    }

    @Test fun home() {
        mostra { val stato = androidx.compose.foundation.lazy.rememberLazyListState()
            Column { Box(Modifier.weight(1f)) { SchermataHome(Esempi.home, leggiScopri(Esempi.di("scopri")), gesti, stato = stato); BarraAlta(stato, 2, gesti.vai) }; MenuBasso(Scheda.HOME) { fatti += "tab ${it.name}" } } }
        foto("1-home")
        pagina.onNodeWithText("Riprendi 48:19").performClick()
        pagina.onNodeWithContentDescription("Cerca").performClick()
        pagina.onNodeWithText("Serie TV").performClick()
        pagina.onNodeWithText("Altro").performClick()
        assertEquals(listOf("film ilfaro", "vai cerca", "tab SERIE", "tab ALTRO"), fatti)
        val elenco = pagina.onAllNodes(hasScrollToNodeAction()).onFirst()
        elenco.performScrollToNode(androidx.compose.ui.test.hasText("Popolari online"))
        foto("2-home-righe")
        pagina.onNodeWithText("Vento del nord").performClick()
        assertEquals("apri online-film-99", fatti.last())
    }

    @Test fun film() {
        val segnati = mutableListOf<Boolean>()
        mostra { SchermataFilm(leggiFilm(Esempi.di("film")), false, 2899, gesti, Extra(cast, null, listOf("Servizio A"))) { segnati += it } }
        foto("3-film")
        pagina.onNodeWithText("Riprendi 48:19").performClick()
        pagina.onNodeWithContentDescription("Segna come visto").performClick()
        pagina.onNodeWithContentDescription("Scarica").performClick()
        pagina.onNodeWithContentDescription("Guarda su un altro dispositivo").performClick()
        pagina.onNodeWithContentDescription("Indietro").performClick()
        pagina.onAllNodes(hasScrollToNodeAction()).onFirst().performScrollToNode(hasContentDescription("Aggiungi a Da recuperare, Il faro spento"))
        pagina.onNodeWithContentDescription("Aggiungi a Da recuperare, Il faro spento").performClick()
        assertEquals("lista Il faro spento true", fatti.removeLast())
        assertEquals(listOf("film ilfaro", "scarica film/ilfaro", "tv film/ilfaro", "indietro"), fatti)
        assertEquals(listOf(true), segnati)
    }

    @Test fun taglia() {
        val scelte = mutableListOf<Qualita>()
        mostra { ScegliTaglia(SceltaTaglia(Cosa.Film("ilfaro"), "Il faro di mezzanotte", "", null, listOf(Taglia(Qualita.ADATTA, 2340, 5_100_000_000), Taglia(Qualita.MASSIMA, 3120, 8_800_000_000), Taglia(Qualita.ORIGINALE, 0, 38_000_000_000)))) { scelte += it.qualita } }
        foto("5-taglia")
        listOf("Adatto a questo telefono", "Massima dello schermo", "Originale").forEach { pagina.onNodeWithText(it, substring = true).performClick() }
        assertEquals(Qualita.entries.toList(), scelte)
    }

    @Test fun serie() {
        val segnati = mutableListOf<String>()
        mostra { SchermataSerie(leggiSerie(Esempi.di("serie")), { _, ep -> if (ep == 4) 1017 else 0 }, { it.visto }, gesti, Extra(cast), { e -> if (e.ep == 5) scaricato(Scaricato.Stato.PRONTO) else if (e.ep == 6) scaricato(Scaricato.Stato.IN_CORSO) else null }) { e, v -> segnati += e.map { it.ep }.toString() + v } }
        foto("4-serie")
        pagina.onNodeWithText("Riprendi S01E04 · 16:57").performClick()
        pagina.onNodeWithContentDescription("Segna la stagione come vista").performClick()
        pagina.onNodeWithContentDescription("Scegli che cosa scaricare").performClick()
        val elenco = pagina.onAllNodes(hasScrollToNodeAction()).onFirst()
        elenco.performScrollToNode(hasContentDescription("Segna come visto, La diga"))
        pagina.onNodeWithContentDescription("Segna come visto, La diga").performClick()
        foto("5-serie-episodi")
        elenco.performScrollToNode(hasContentDescription("Ferma lo scaricamento di Senza nord"))
        pagina.onNodeWithContentDescription("Ferma lo scaricamento di Senza nord").performClick()
        // Un episodio che non è sul PC non si può avviare.
        elenco.performScrollToNode(androidx.compose.ui.test.hasText("Il molo vuoto"))
        pagina.onNodeWithText("Il molo vuoto").performClick()
        elenco.performScrollToNode(hasContentDescription("Scarica, Alta marea"))
        pagina.onNodeWithContentDescription("Scarica, Alta marea").performClick()
        assertEquals(listOf("episodio nebbia 1 4", "scegli nebbia 1 null", "ferma serie/nebbia/1/5", "scegli nebbia 1 8"), fatti)
        assertEquals(listOf("[1, 2, 3, 4, 5, 6, 7, 8]true", "[4]true"), segnati)
    }

    @Test fun cosaScaricareDiUnaSerie() {
        val s = leggiSerie(Esempi.di("serie"))
        val e = s.stagioni[0].episodi.first { it.ep == 8 }
        mostra { ScegliScarico(SceltaScarico(s, e, s.stagioni[0]), 4, 3, { fatti += "uno ${it.ep}" }, { fatti += "stagione" }, { fatti += "segui $it" }, { fatti += "vai" }, s.stagioni[0].episodi.filter { it.ep in 5..6 }) { fatti += "resto" } }
        foto("16-cosa-scaricare")
        pagina.onNodeWithText("Da S01E05 a fine stagione (2 episodi)").performClick()
        pagina.onNodeWithText("Solo questo, S01E08").performClick()
        pagina.onNodeWithText("Tutta la stagione (4 episodi)").performClick()
        pagina.onNodeWithText("5").performClick()
        pagina.onNodeWithText("Vedi quelli già sul telefono").performClick()
        assertEquals(listOf("resto", "uno 8", "stagione", "segui 5", "vai"), fatti)
    }

    /** Owner, 25 Dec: a download could not be cancelled once started, except from a small cross on another page. */
    @Test fun annullaUnoScaricamento() {
        mostra { FermaScarico(scaricato(Scaricato.Stato.IN_CORSO), 3, { fatti += "uno" }, { fatti += "tutti" }) { fatti += "continua" } }
        foto("16b-annulla-scaricamento")
        listOf("Annulla lo scaricamento", "Annulla tutti (3)", "Continua a scaricare").forEach { pagina.onNodeWithText(it).performClick() }
        assertEquals(listOf("uno", "tutti", "continua"), fatti)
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

    private fun scaricato(stato: Scaricato.Stato, chiave: String = "serie/nebbia/1/5", titolo: String = "Le città di nebbia", sotto: String = "S01E05 · Sirene") =
        Scaricato(chiave, titolo, sotto, null, "x", 1, stato, 1_400_000_000, 3_200_000_000, 2900.0, if (stato == Scaricato.Stato.PRONTO) 1017.0 else 0.0)

    @Test fun elenco() {
        mostra { SchermataElenco("Film", Esempi.home.film, apri = gesti.apri) }
        pagina.onNodeWithText("Visto", substring = false).let { }
        foto("8-elenco")
        pagina.onNodeWithText("Da iniziare").performClick()
        pagina.onNodeWithText("Orbita zero").performClick()
        assertEquals(listOf("apri orbita"), fatti)
    }

    @Test fun comandiNellaTendina() {
        val contesto = androidx.test.core.app.ApplicationProvider.getApplicationContext<android.content.Context>()
        fun nomi(secondi: Int, prossimo: Boolean) = ComandiSistema.pulsanti(contesto, secondi, prossimo).map { it.displayName.toString() }
        assertEquals(listOf("Indietro di 10 secondi", "Avanti di 10 secondi"), nomi(10, false))
        assertEquals(listOf("Indietro di 30 secondi", "Avanti di 30 secondi", "Prossimo episodio"), nomi(30, true))
    }

    @Test fun cerca() {
        val r = Ricerca(cast, listOf(Saga("Il faro - Collezione", 1, listOf(Voce("Il faro", "2018", "film", null, "", null, 1, true, false, null)))), listOf(Voce("Vento del nord", "2026", "film", null, "", null, 99, false, true, null)), true)
        mostra { SchermataCerca(Esempi.home, r, false, { fatti += "cerca $it" }, gesti.indietro, gesti.vai) }
        pagina.onNodeWithText("Titoli, attori, saghe").performTextInput("faro")
        foto("9-cerca")
        pagina.onNodeWithText("Il faro di mezzanotte").performClick()
        pagina.onNodeWithText("Lena Marini").performClick()
        assertEquals(listOf("cerca faro", "vai film/ilfaro", "vai persona/5"), fatti)
    }

    @Test fun calendario() {
        val u = Uscita("2027-01-08", "8 gennaio", "fra 16 giorni", "Le città di nebbia", "nebbia", 2, 1, "Ritorno", null)
        mostra { SchermataCalendario(Calendario(listOf(u, u.copy(ep = 2), u.copy(iso = "2027-01-10", giorno = "10 gennaio", quando = "fra 18 giorni", serie = "Rotaie")), listOf(u.copy(iso = "2026-12-20", ep = 7)), listOf(Mancante("drago", "Il drago di carta", 12, 30, 42, "2-4", null)), true), gesti.indietro, gesti.vai) {} }
        foto("10-calendario")
        pagina.onNodeWithText("Usciti e non li hai").performClick()
        pagina.onNodeWithContentDescription("Il drago di carta", substring = true).performClick()
        assertEquals(listOf("vai serie/drago"), fatti)
    }

    @Test fun scaricati() {
        val voci = listOf(scaricato(Scaricato.Stato.PRONTO), scaricato(Scaricato.Stato.IN_CORSO, "film/orbita", "Orbita zero", "2024"), scaricato(Scaricato.Stato.IN_ATTESA_WIFI, "film/laserra", "La serra d'inverno", "2019"))
        mostra { SchermataScaricati(voci, 120_000_000_000, mapOf("nebbia" to 3), mapOf("nebbia" to "Le città di nebbia"), gesti.indietro, { fatti += "guarda ${it.chiave}" }, { fatti += "togli ${it.chiave}" }, { fatti += "smetti $it" },
            ScelteScarichi(EliminaVisti.AUTOMATICI, 0, { fatti += "elimina $it" }, { fatti += "limite $it" }, true, { fatti += "wifi $it" }), gestisci = gestione()) { fatti += "tutti" } }
        foto("11-scaricati")
        pagina.onNodeWithText("Annulla tutti (2)").performClick()
        pagina.onNodeWithText("S01E05 · Sirene\nRiprendi 16:57").performClick()
        pagina.onNodeWithContentDescription("Ferma lo scaricamento di Orbita zero 2024").performClick()
        pagina.onNodeWithText("Nessun limite").assertDoesNotExist()   // the options stay closed until asked for
        pagina.onNodeWithContentDescription("Opzioni").performClick()
        foto("11c-scaricati-opzioni")
        pagina.onNodeWithText("Scarica solo con il Wi-Fi").performClick()
        pagina.onNodeWithText("Tutti").performClick()
        pagina.onNodeWithText("20 GB").performClick()
        assertEquals(listOf("tutti", "guarda serie/nebbia/1/5", "togli film/orbita", "wifi false", "elimina TUTTI", "limite 20"), fatti)
    }

    private fun gestione() = GestisciScarichi({ fatti += "pausa ${it.chiave}" }, { fatti += "riprendi ${it.chiave}" }, { fatti += "prima ${it.chiave}" }, { fatti += "tutti fermi $it" }, { v -> fatti += "togli ${v.size}" })

    @Test fun pausaPrecedenzaESerie() {
        val voci = (1..5).map { scaricato(Scaricato.Stato.PRONTO, "serie/nebbia/1/$it", sotto = "S01E0$it").copy(visto = it < 3, posizione = 0.0) } + listOf(
            scaricato(Scaricato.Stato.IN_CORSO, "film/orbita", "Orbita zero", "2024"), scaricato(Scaricato.Stato.IN_PAUSA, "film/laserra", "La serra d'inverno", "2019"),
            scaricato(Scaricato.Stato.IN_CODA, "film/ilfaro", "Il faro", "2021"), scaricato(Scaricato.Stato.FALLITO, "film/laghi", "Tre laghi", "2020").copy(motivo = Motivo.SPAZIO), scaricato(Scaricato.Stato.PRONTO, "film/molo", "Il molo", "2018"))
        mostra { SchermataScaricati(voci, 120_000_000_000, emptyMap(), emptyMap(), gesti.indietro, { fatti += "guarda ${it.chiave}" }, {}, {}, null, 10_000_000, gestione()) }
        foto("11d-scaricati-pausa-e-serie")
        pagina.onNodeWithText("Mancano 3 min", substring = true).assertExists()
        pagina.onNodeWithText("Pausa a tutti").performClick()
        pagina.onNodeWithContentDescription("Pausa, Orbita zero 2024").performClick()
        pagina.onNodeWithContentDescription("Scarica prima questo, Orbita zero 2024").assertDoesNotExist()   // it is already the first
        val elenco = pagina.onAllNodes(hasScrollToNodeAction()).onFirst()
        fun tocca(nome: String) { elenco.performScrollToNode(hasContentDescription(nome)); pagina.onNodeWithContentDescription(nome).performClick() }
        tocca("Riprendi, La serra d'inverno 2019")
        tocca("Scarica prima questo, Il faro 2021")
        tocca("Riprova, Tre laghi 2020")
        elenco.performScrollToNode(androidx.compose.ui.test.hasText("5 episodi", substring = true))
        pagina.onNodeWithText("S01E03").assertDoesNotExist()   // a long series stays closed
        pagina.onNodeWithText("5 episodi", substring = true).performClick()
        tocca("Togli tutta la serie (${peso(5 * 3_200_000_000)}), Le città di nebbia")
        foto("11e-togli-la-serie")
        assertTrue("asked before removing", fatti.none { it.startsWith("togli") })
        pagina.onNodeWithText("Sì, togli 5 episodi").performClick()
        assertEquals(listOf("tutti fermi true", "pausa film/orbita", "riprendi film/laserra", "prima film/ilfaro", "guarda film/laghi", "togli 5"), fatti)
    }

    @Test fun scaricatiInCoda() {
        val c = Scaricato.Stato.PREPARO
        val voci = listOf(scaricato(c, "serie/nebbia/1/4", sotto = "S01E04").copy(frazione = .05), scaricato(c, sotto = "S01E05").copy(prima = 1), scaricato(c, "serie/nebbia/1/6", sotto = "S01E06").copy(prima = 2),
            scaricato(Scaricato.Stato.PRONTO, "film/orbita", "Orbita zero", "2024").copy(posizione = 0.0, comera = true))
        mostra { SchermataScaricati(voci, 120_000_000_000, emptyMap(), emptyMap(), gesti.indietro, {}, {}, {}) }
        foto("11b-scaricati-in-coda")
        for (t in listOf("S01E04\nIl PC lo prepara: 5%", "S01E05\nIn coda, è il prossimo", "S01E06\nIn coda, 2 prima di questo", "2024\n${peso(3_200_000_000)}\nOriginale: di questo non c’è una copia più leggera")) pagina.onNodeWithText(t).assertExists()
    }

    @Test fun qualitaDellaStagione() {
        val scelta = androidx.compose.runtime.mutableStateOf(Qualita.ADATTA)
        val taglie = androidx.compose.runtime.mutableStateOf<List<Taglia>?>(null)
        mostra { Column { QualitaStagione(scelta.value, taglie.value, 3) { fatti += "qualita $it"; scelta.value = it } } }
        pagina.onNodeWithText("Massima dello schermo").assertDoesNotExist()
        taglie.value = listOf(Taglia(Qualita.ADATTA, 2340, 2_000_000_000), Taglia(Qualita.ORIGINALE, 0, 5_000_000_000))
        pagina.onNodeWithText("Circa ${peso(2_000_000_000)} a episodio, ${peso(6_000_000_000)} per tutta la stagione.").assertIsDisplayed()
        pagina.onNodeWithText("Originale").performClick()
        pagina.onNodeWithText("Circa ${peso(5_000_000_000)} a episodio, ${peso(15_000_000_000)} per tutta la stagione.").assertIsDisplayed()
        foto("16b-qualita-stagione")
        pagina.onNodeWithText("Adatto a questo telefono").performClick()
        taglie.value = listOf(Taglia(Qualita.ORIGINALE, 0, 5_000_000_000))   // the PC has no lighter copy
        pagina.onNodeWithText("Per questi episodi non c’è una copia più leggera. Circa ${peso(5_000_000_000)} a episodio, ${peso(15_000_000_000)} per tutta la stagione.").assertIsDisplayed()
        assertEquals(listOf("qualita ORIGINALE", "qualita ADATTA"), fatti)
    }

    @Test fun strumenti() {
        val o = JSONObject("""{"in_corso":false,"auto":true,"storico":[{"nuovo":"Film\\\\Orbita zero (2024).mkv","quando":"23/12 12:00"}],"dubbi":[
            {"sorgente":"a","revisione":"1","rel":"a.mkv","nuovo":"Rotaie/S01E01.mkv","serie":"Rotaie","stagione":1,"episodio":true,"confermabile":true,"sostituisce":null},
            {"sorgente":"b","revisione":"2","rel":"b.mkv","nuovo":"Rotaie/S01E02.mkv","serie":"Rotaie","stagione":1,"episodio":true,"confermabile":true,"sostituisce":null},
            {"sorgente":"c","revisione":"3","rel":"c.mkv","nuovo":"C.mkv","motivo":"copia migliore","episodio":false,"confermabile":true,"sostituisce":{"esito":"migliore"}}]}""")
        mostra { SchermataRaccolta(o, gesti.indietro, {}, { g -> fatti += "conferma " + g.joinToString { it.getString("sorgente") } }, { fatti += "ignora " + it.getString("sorgente") }) }
        foto("12-raccolta")
        pagina.onNodeWithText("Vanno bene tutti").performClick()
        pagina.onNodeWithText("Ignora").performClick()
        assertEquals(0, pagina.onAllNodesWithText("Va bene").fetchSemanticsNodes().size)   // sostituire un file si decide sul PC
        assertEquals(listOf("conferma a, b", "ignora c"), fatti)
    }

    @Test fun cheCosE() {
        val n = """"tipo":"serie","cerca":"Lanterne","stagione":1"""
        val o = JSONObject("""{"auto":true,"dubbi":[{"sorgente":"a","revisione":"1","rel":"Lanterne - 05.mkv","motivo":"non riconosco il nome","indizio":{$n,"episodio":5}},
            {"sorgente":"b","revisione":"2","rel":"Lanterne - 06.mkv","motivo":"non riconosco il nome","indizio":{$n,"episodio":6}},{"sorgente":"c","revisione":"3","rel":"boh.mkv","indizio":{"tipo":"film","cerca":"boh"}}],
            "in_arrivo":[{"nome":"Rotaie.S01E07.mkv","dimensione":2147483648,"stato":"scarica","velocita":5242880}],"arrivati":[{"tipo":"serie","id":"rotaie","nome":"Rotaie","stagione":1,"episodi":[1,2,3],"quando":"2026-12-31 14:00"}],
            "lasciati":[{"sorgente":"z","nome":"z.mkv"}]}""")
        val dubbi = o.oggetti("dubbi")
        assertEquals(listOf("b"), altriUguali(dubbi, dubbi[0]).map { it.testo("sorgente") }); assertEquals(0, altriUguali(dubbi, dubbi[2]).size)
        mostra { SchermataRaccolta(o, gesti.indietro, {}, {}, {}, { fatti += "che " + it.testo("sorgente") }, { fatti += "riguarda " + it.testo("sorgente") }, { fatti += it }) }
        foto("12b-raccolta-in-arrivo")
        pagina.onAllNodesWithText("Che cos'è?")[0].performClick()
        assertEquals(listOf("che a"), fatti)
    }
    @Test fun cheCosEFoglio() {
        val d = { s: String, e: Int -> JSONObject("""{"sorgente":"$s","revisione":"r$s","rel":"Lanterne - 0$e.mkv","indizio":{"tipo":"serie","cerca":"Lanterne","stagione":1,"episodio":$e}}""") }
        var chiuso = false
        mostra { CheCose(d("a", 5), listOf(d("b", 6)), { t, _ -> fatti += t; JSONObject("""{"risultati":[{"tipo":"serie","id":77,"titolo":"Le lanterne","anno":"2024"}]}""") },
            { c -> fatti += c.toString(); if (c.optBoolean("comunque")) null else JSONObject("""{"ok":false,"manca":"TMDB non ha S01E06"}""") }) { chiuso = true } }
        pagina.waitForIdle()
        pagina.onNodeWithText("Le lanterne").performClick()
        foto("12c-che-cose")
        pagina.onNodeWithText("Portalo in libreria").performClick(); pagina.waitForIdle()
        pagina.onNodeWithText("Portalo lo stesso").performClick(); pagina.waitForIdle()
        assertEquals("Lanterne", fatti[0])
        val voci = JSONObject(fatti[2]).getJSONArray("voci")
        assertEquals(listOf(5, 6), (0 until 2).map { voci.getJSONObject(it).getInt("episodio") })
        assertTrue(chiuso)
    }

    @Test fun notifiche() {
        mostra { SchermataNotifiche(JSONObject("""{"voci":[{"id":7,"titolo":"Nuovi episodi usciti","testo":"Rotaie S01E07","quando":1,"letta":false},{"id":5,"titolo":"Nuovi arrivi","testo":"Il faro","quando":1,"letta":true}]}"""), gesti.indietro) { fatti += "cancella $it" } }
        foto("18-notifiche")
        pagina.onNodeWithContentDescription("Cancella «Nuovi arrivi»").performClick()
        pagina.onNodeWithText("Cancella tutte").performClick()
        assertEquals(listOf("cancella 5", "cancella null"), fatti)
    }

    @Test fun telecomando() {
        val ordini = mutableListOf<String>()
        val o = JSONObject("""{"salto_s":10,"voci":[{"sessione":"mc:pc","nome":"PC","app":"MyCinema","tasti":false,"volume":false},
            {"sessione":"mc:tv","nome":"TV del salotto","app":"MyCinema per TV","tasti":true,"volume":false,"video":{"titolo":"Le città di nebbia S01E04","pos":1017,"durata":2900,"pausa":false,"prima":true,"dopo":true}}]}""")
        mostra { SchermataTelecomando(o, gesti.indietro) { s, c, x -> ordini += "$s $c $x" } }
        foto("17-telecomando")
        for (n in listOf("Pausa", "Avanti di 10 secondi", "Prossimo episodio", "Su")) pagina.onNodeWithContentDescription(n).performScrollTo().performClick()
        pagina.onNodeWithText("OK").performScrollTo().performClick()
        assertEquals(listOf("mc:tv pausa {}", "mc:tv salta {\"di\":10}", "mc:tv dopo {}", "mc:tv tasto {\"tasto\":\"su\"}", "mc:tv tasto {\"tasto\":\"ok\"}"), ordini)
    }

    @Test fun storiaFinQui() {
        val o = JSONObject("""{"titolo":"Le città di nebbia","fino":{"st":2,"ep":1},"stagioni":[{"n":1,"episodi":[{"n":1,"titolo":"L'arrivo","trama":"Ada trova il molo vuoto."}]},{"n":2,"episodi":[{"n":1,"titolo":"Alta marea","trama":"Il faro si riaccende."}]}]}""")
        mostra { SchermataStoria(o, gesti.indietro) }
        foto("18-storia")
        pagina.onNodeWithText("Fino a S02E01", substring = true).assertExists()
        val alto = { t: String -> pagina.onNodeWithText(t).fetchSemanticsNode().boundsInRoot.top }
        assertTrue(alto("Il faro si riaccende.") < alto("Ada trova il molo vuoto."))
    }

    @Test fun pollici() {
        val f = leggiFilm(Esempi.di("film").put("tmdb", 5).put("giudizio", 1).put("in_coda", true))
        val g = Gesti(giudica = { _, v -> fatti += "voto $v" }, coda = { id, si -> fatti += "coda $id $si" })
        mostra { SchermataFilm(f, false, 0, g) {} }
        pagina.onNodeWithContentDescription("Mi piace").performClick()   // again on the same thumb: taken away
        pagina.onNodeWithContentDescription("Non fa per me").performClick()
        pagina.onNodeWithContentDescription("Togli dalla coda").performClick()
        assertEquals(listOf("voto 0", "voto -1", "coda ilfaro false"), fatti)
    }

    @Test fun ancheSugliAltriTelefoni() {
        var scelti = setOf<String>()
        mostra { ScegliTaglia(SceltaTaglia(Cosa.Film("ilfaro"), "Il faro di mezzanotte", "", null, listOf(Taglia(Qualita.ORIGINALE, 0, 38_000_000_000))), { AncheSu(listOf("iph-1" to "iPhone", "tel-2" to "Tablet"), scelti) { scelti = it } }) { fatti += "scarica" } }
        foto("19-anche-su")
        pagina.onNodeWithText("iPhone").performClick()
        assertEquals(setOf("iph-1"), scelti)
    }

    /** What concerns one page is in that page, as on the PC: closed, behind the same button. */
    @Test fun opzioniDelleSingolePagine() {
        val schermata = androidx.compose.runtime.mutableStateOf(0)
        mostra {
            when (schermata.value) {
                0 -> SchermataDaRecuperare(emptyList(), gesti.indietro, gesti.vai, true, { fatti += "nuovi $it" }) {}
                1 -> SchermataConsigliati(JSONObject("""{"consigli":{}}"""), gesti.indietro, gesti.vai, false, { fatti += "altro $it" }) {}
                else -> SchermataConsigliati(JSONObject("""{"consigli":{}}"""), gesti.indietro, gesti.vai) {}   // an older PC does not say it
            }
        }
        pagina.onNodeWithText("Ricordami gli episodi appena usciti").assertDoesNotExist()
        pagina.onNodeWithContentDescription("Opzioni").performClick()
        foto("22-opzioni")
        pagina.onNodeWithText("Ricordami gli episodi appena usciti").performClick()
        pagina.onNodeWithContentDescription("Chiudi le opzioni").performClick()
        pagina.onNodeWithText("Ricordami gli episodi appena usciti").assertDoesNotExist()
        schermata.value = 1
        pagina.onNodeWithContentDescription("Opzioni").performClick()
        pagina.onNodeWithText("Consigliami anche i titoli più popolari").performClick()
        schermata.value = 2
        pagina.onNodeWithContentDescription("Opzioni").assertDoesNotExist()
        assertEquals(listOf("nuovi false", "altro true"), fatti)
    }

    @Test fun spegnereIlPc() {
        mostra { ChiediArresto("Adesso il PC è occupato", listOf("Si sta guardando su TV: Dark S01E04"), "Fallo lo stesso", { fatti += "si" }, "Annulla") { fatti += "no" } }
        pagina.onNodeWithText("Si sta guardando su TV: Dark S01E04").assertExists()
        pagina.onNodeWithText("Annulla").performClick()
        pagina.onNodeWithText("Fallo lo stesso").performClick()
        assertEquals(listOf("no", "si"), fatti)
    }

    @Test fun impostazioni() {
        mostra { SchermataImpostazioni("1.8.0", "http://192.168.1.10:47672/", true, false, "it", JSONObject("""{"versione":"1.8.0","recupera_nuovi":true}"""), gesti.indietro,
            GestiImpostazioni(avvisi = { fatti += "avvisi $it" }, pc = { k, v -> fatti += "$k $v" }, sveglia = {}, aggiorna = "1.8.1" to { fatti += "aggiorna" })) }
        foto("13-impostazioni")
        pagina.onNodeWithText("Aggiorna l'app").performClick()
        pagina.onNodeWithText("C'è la versione 1.8.1", substring = true).assertExists()
        for (n in listOf("Solo se lo scelgo", "Traduci le scene in lingua straniera", "Riepilogo della domenica sera")) {
            pagina.onNode(hasScrollToNodeAction()).performScrollToNode(hasText(n))
            pagina.onNodeWithText(n).performClick()
        }
        assertEquals(listOf("aggiorna", "prossimo_dopo 0", "sottotitoli_forzati false", "riepilogo_settimana true"), fatti)
    }
}

/** Il player, in orizzontale. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "it-w892dp-h412dp-land-night-xhdpi")
class ComandiPlayerTest {
    @get:Rule val pagina = createAndroidComposeRule<ComponentActivity>()
    private val fatti = mutableListOf<String>()
    private val gesti = GestiPlayer(pausa = { fatti += "pausa" }, passo = { fatti += "passo $it" }, salta = { fatti += "salta" }, prossimo = { fatti += "prossimo" }, blocca = { fatti += "blocca $it" }, orizzontale = { fatti += "orizzontale $it" }, foroFuori = { fatti += "foro $it" }, pannello = { fatti += "pannello $it" }, chiudi = { fatti += "chiudi" }, misuraSub = { fatti += "misura $it" }, spostaSub = { fatti += "sposta $it" })
    private val stato = StatoPlayer("Le città di nebbia · S01E04", posizione = 1017.0, durata = 2900.0, haProssimo = true, diretto = true, finisce = "Finisce alle 23:45")
    private fun mostra(s: StatoPlayer) = pagina.setContent { Tema { Box(Modifier.fillMaxSize().background(androidx.compose.ui.graphics.Color(0xFF24303A))) { ComandiPlayer(s, gesti) } } }
    private fun foto(nome: String) = pagina.onRoot().captureRoboImage("build/schermate/$nome.png", roborazziOptions = RoborazziOptions(recordOptions = RoborazziOptions.RecordOptions(resizeScale = .6)))

    @Test fun comandi() {
        mostra(stato.copy(salta = "Salta sigla"))
        foto("14-player")
        for (n in listOf("Pausa", "Indietro di 10 secondi", "Avanti di 10 secondi", "Audio e sottotitoli", "Impostazioni del video", "Chiudi il video")) pagina.onNodeWithContentDescription(n).performClick()
        pagina.onNodeWithText("Salta sigla").performClick()
        assertEquals(listOf("pausa", "passo -10", "passo 10", "pannello TRACCE", "pannello OPZIONI", "chiudi", "salta"), fatti)
        val schermo = pagina.onRoot().fetchSemanticsNode().boundsInRoot
        for (n in listOf("Audio e sottotitoli", "Impostazioni del video", "Blocca i tocchi", "Posizione nel video")) assertTrue(n, pagina.onNodeWithContentDescription(n).fetchSemanticsNode().boundsInRoot.top > schermo.height * .6f)
        assertTrue(pagina.onNodeWithText("Salta sigla").fetchSemanticsNode().boundsInRoot.left > pagina.onRoot().fetchSemanticsNode().boundsInRoot.width / 2)
    }

    @Test fun offerteRestanoFuoriDaiComandiCentrali() {
        mostra(stato.copy(salta = "Salta sigla", prossimo = "Prossimo episodio S01E05 · parte fra 8 s"))
        val pausa = pagina.onNodeWithContentDescription("Pausa")
        val centrale = pausa.fetchSemanticsNode().boundsInRoot
        val salta = pagina.onNodeWithText("Salta sigla").performScrollTo()
        assertTrue(salta.fetchSemanticsNode().boundsInRoot.left >= centrale.right)
        salta.performClick()
        val prossimo = pagina.onNodeWithText("Guarda ora").performScrollTo()
        assertTrue(prossimo.fetchSemanticsNode().boundsInRoot.left >= centrale.right)
        prossimo.performClick()
        pausa.performClick()
        assertEquals(listOf("salta", "prossimo", "pausa"), fatti)
    }

    @Test
    @Config(qualifiers = "it-w412dp-h892dp-port-night-xhdpi")
    fun offerteVerticaliSopraLaBarraESottoLaPausa() {
        mostra(stato.copy(salta = "Salta sigla", prossimo = "Prossimo episodio S01E05 · parte fra 8 s"))
        val pausa = pagina.onNodeWithContentDescription("Pausa").fetchSemanticsNode().boundsInRoot
        val barra = pagina.onNodeWithContentDescription("Posizione nel video").fetchSemanticsNode().boundsInRoot
        val salta = pagina.onNodeWithText("Salta sigla").performScrollTo()
        assertTrue(salta.fetchSemanticsNode().boundsInRoot.top >= pausa.bottom)
        salta.performClick()
        val prossimo = pagina.onNodeWithText("Guarda ora").performScrollTo()
        assertTrue(prossimo.fetchSemanticsNode().boundsInRoot.bottom <= barra.top)
        prossimo.performClick()
        assertEquals(listOf("salta", "prossimo"), fatti)
    }

    @Test fun corsiePlayerSeparanoAnteprimaOfferteECaricamento() {
        for ((w, h) in listOf(892f to 412f, 740f to 360f, 568f to 320f)) {
            val l = DisposizionePlayer(w, h, 24f)
            assertTrue(l.laterale)
            assertTrue(20f + 24f + l.anteprimaLargo < (w - 276f) / 2f)
            assertTrue(w - 24f - 24f - l.offerteLargo >= (w + 276f) / 2f)
            assertTrue(l.offerteAlto(true) <= h - 216f)
        }
        for ((w, h) in listOf(412f to 892f, 320f to 568f)) {
            val l = DisposizionePlayer(w, h)
            assertTrue(!l.laterale)
            assertTrue(80f + l.anteprimaAlto + 24f <= h / 2f - 40f)
            assertTrue(h - 110f - l.offerteAlto(true) > h / 2f + 40f)
        }
    }

    @Test fun prossimoEpisodio() {
        mostra(stato.copy(prossimo = "Prossimo episodio S01E05 · parte fra 8 s"))
        foto("20-player-prossimo")
        pagina.onNodeWithText("Guarda ora").performScrollTo().performClick()
        assertEquals(listOf("prossimo"), fatti)
    }

    @Test fun pannello() {
        mostra(stato.copy(pannello = Pannello.TRACCE, audio = listOf(Scelta("Italiano · 5.1", true) {}, Scelta("Inglese · 5.1", false) { fatti += "inglese" }), sottotitoli = listOf(Scelta("Disattivati", true) {}, Scelta("Italiano", false) {})))
        foto("15-player-pannello")
        pagina.onNodeWithText("Inglese · 5.1").performClick()
        assertEquals(listOf("inglese"), fatti)
    }

    @Test fun sottotitoliGrandezzaETempo() {
        mostra(stato.copy(pannello = Pannello.TRACCE, audio = listOf(Scelta("Italiano · 5.1", true) {}), sottotitoli = listOf(Scelta("Disattivati", false) {}, Scelta("Italiano", true) {}), misuraSub = 1, scartoSub = 1.5))
        for (t in listOf("Grandi", "Prima", "Dopo")) pagina.onNodeWithText(t).performScrollTo().performClick()
        foto("15b-player-sottotitoli")
        assertEquals(listOf("misura 2", "sposta -0.5", "sposta 0.5"), fatti)
    }

    @Test fun unaSolaLinguaSiDiceELeOpzioniStannoAParte() {
        mostra(stato.copy(pannello = Pannello.TRACCE, audio = listOf(Scelta("Giapponese · Stereo", true) {})))
        for (t in listOf("Giapponese · Stereo", "Questo video ha una sola lingua.", "Questo video non ha sottotitoli.")) pagina.onNodeWithText(t).assertIsDisplayed()
    }

    @Test fun opzioni() {
        mostra(stato.copy(pannello = Pannello.OPZIONI, foroFuori = true))
        foto("17-player-opzioni")
        assertEquals(0, pagina.onAllNodesWithText("Questo video non ha sottotitoli.").fetchSemanticsNodes().size)
        pagina.onNodeWithText("Tieni il video in orizzontale").performScrollTo().performClick()
        pagina.onNodeWithText("Lascia fuori la fotocamera").performScrollTo().performClick()
        assertEquals(listOf("orizzontale false", "foro false"), fatti)
    }

    @Test fun fotocameraNonSopraLImmagine() {
        val foro = Bordi(sinistra = 100)
        assertEquals(listOf(Bordi(100, 0, 100, 0), Bordi(100, 0, 100, 0), Bordi(0, 80, 0, 80)), listOf(foro.pari(), Bordi(destra = 100).pari(), Bordi(alto = 80).pari()))
        // S24 Ultra: 16:9 leaves 210 px of black on each side, a 2.39 film and the filled formats do not.
        assertEquals(listOf(false, true, true, true, true), listOf(coperta(0, 16 / 9f, 2340, 1080, foro), coperta(0, 2.39f, 2340, 1080, foro), coperta(1, 16 / 9f, 2340, 1080, foro), coperta(2, 16 / 9f, 2340, 1080, foro), coperta(0, 0f, 2340, 1080, foro)))
        assertEquals(false, coperta(2, 16 / 9f, 2340, 1080, Bordi()))
        assertEquals(false, coperta(0, 16 / 9f, 1080, 2340, Bordi(alto = 100)))
    }

    @Test fun gestiSoloAiLati() = assertEquals(listOf(true, true, null, null, null, false, false), listOf(10f, 240f, 260f, 500f, 740f, 760f, 990f).map { latoGesto(it, 1000) })

    @Test fun domandaNelRiquadro() {
        pagina.setContent { Tema { Box(Modifier.size(230.dp, 130.dp)) { DomandaRiquadro(Domanda("Ti sei addormentato?", "", "Continua da qui", {}, "Torna a S01E04 · 12:12")) } } }
        foto("19-riquadro")
        for (x in listOf("Ti sei addormentato?", "Tocca il riquadro e scegli:", "Continua da qui", "Torna a S01E04 · 12:12")) pagina.onNodeWithText(x).assertIsDisplayed()
    }

    @Test fun seiSveglioNelRiquadro() {
        pagina.setContent { Tema { Box(Modifier.size(230.dp, 130.dp).background(androidx.compose.ui.graphics.Color(0xFF24506A))) { DomandaRiquadro(Domanda("Sei sveglio?", "", "Sì, sto guardando", {}, inCorso = true)) } } }
        foto("21-riquadro-sveglio")
        assertTrue(pagina.onNodeWithText("Sei sveglio?").fetchSemanticsNode().boundsInRoot.top > pagina.onRoot().fetchSemanticsNode().boundsInRoot.height * .5f)
        pagina.onNodeWithText("Tocca il riquadro e premi").assertIsDisplayed()
    }

    @Test fun senzaForoNienteScelta() {
        mostra(stato.copy(pannello = Pannello.OPZIONI))
        assertEquals(0, pagina.onAllNodesWithText("Lascia fuori la fotocamera").fetchSemanticsNodes().size)
    }

    @Test fun nascostiEBloccato() {
        mostra(stato.copy(comandi = false))
        assertEquals(0, pagina.onAllNodesWithContentDescription("Pausa").fetchSemanticsNodes().size)
    }
}
