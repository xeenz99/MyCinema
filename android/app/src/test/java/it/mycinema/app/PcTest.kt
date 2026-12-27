package it.mycinema.app

import kotlinx.coroutines.runBlocking
import okhttp3.mockwebserver.Dispatcher
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.mockwebserver.RecordedRequest
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

/** Il collegamento al PC contro un server vero, in casa. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class PcTest {
    private val server = MockWebServer()
    private lateinit var pc: Pc
    private var risposta: Triple<Int, String, Map<String, String>> = Triple(200, "{}", emptyMap())
    private val ricevute = mutableListOf<Map<String, String>>()
    private val sessione = object : Sessione {
        var valore: String? = null
        override fun leggi(indirizzo: String) = valore
        override fun salva(indirizzo: String, cookie: String) { valore = cookie.substringBefore(';') }
    }

    @Before fun apri() {
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                fun h(n: String) = request.getHeader(n).orEmpty()
                ricevute += mapOf("percorso" to request.path.orEmpty(), "origin" to h("Origin"), "host" to h("Host"), "cookie" to h("Cookie"),
                    "agente" to h("User-Agent"), "corpo" to request.body.readUtf8())
                return MockResponse().setResponseCode(risposta.first).setBody(risposta.second).apply { risposta.third.forEach { (k, v) -> addHeader(k, v) } }
            }
        }
        server.start(java.net.InetAddress.getByName("127.0.0.1"), 0)
        pc = Pc("http://127.0.0.1:${server.port}/", "1.0", sessione)
    }
    @After fun chiudi() = server.shutdown()

    @Test fun ilPinApreUnaSessioneCheValePoi() = runBlocking {
        risposta = Triple(200, """{"ok":true}""", mapOf("Set-Cookie" to "mc=abc; Path=/; HttpOnly"))
        assertNull(pc.accedi("1234"))
        assertEquals("1234", JSONObject(ricevute[0]["corpo"]!!).getString("pin"))
        assertEquals("http://" + ricevute[0]["host"], ricevute[0]["origin"])
        assertTrue(ricevute[0]["agente"]!!.startsWith("MyCinemaAndroid/"))
        risposta = Triple(200, """{"revisione":"7"}""", emptyMap())
        assertEquals("7", pc.revisione())
        assertEquals("mc=abc", ricevute[1]["cookie"])
    }

    @Test fun pinSbagliatoDaIlMessaggioDelPc() = runBlocking {
        risposta = Triple(200, """{"ok":false,"errore":"PIN sbagliato."}""", emptyMap())
        assertEquals("PIN sbagliato.", pc.accedi("0"))
    }

    @Test fun erroriDistinti() {
        risposta = Triple(403, "{}", emptyMap())
        assertThrows(PinRichiesto::class.java) { runBlocking { pc.home() } }
        risposta = Triple(500, "{}", emptyMap())
        assertThrows(RispostaInattesa::class.java) { runBlocking { pc.home() } }
        risposta = Triple(200, "<html>", emptyMap())
        assertThrows(RispostaInattesa::class.java) { runBlocking { pc.home() } }
        server.shutdown()
        assertThrows(PcAssente::class.java) { runBlocking { pc.home() } }
    }

    @Test fun unRinvioNonPortaLaSessioneAltrove() {
        sessione.valore = "mc=segreto"
        risposta = Triple(302, "", mapOf("Location" to "http://127.0.0.1:${server.port}/altrove"))
        assertThrows(RispostaInattesa::class.java) { runBlocking { pc.home() } }
        assertEquals(1, ricevute.size)
    }

    @Test fun immaginiSoloDalPc() {
        assertEquals("http://127.0.0.1:${server.port}/img?u=x", pc.immagine("/img?u=x"))
        for (v in listOf("https://altro.test/a.jpg", "/api/home", null)) assertNull(pc.immagine(v))
        assertEquals("https://pc.example.ts.net", Pc("https://pc.example.ts.net:443/", "1", sessione).origine)
    }

    @Test fun annullaSoltantoIlPreavvisoMostrato() = runBlocking {
        risposta = Triple(200, """{"ok":true,"arresto":{"id":"vecchio","azione":"spegni","fra":60}}""", emptyMap())
        val avviato = pc.arresto("spegni", false)
        val id = avviato.getJSONObject("arresto").getString("id")
        risposta = Triple(200, """{"ok":false,"errore":"scaduto"}""", emptyMap())
        assertEquals(false, pc.arresto("annulla", false, id).optBoolean("ok"))
        assertEquals("vecchio", JSONObject(ricevute.last()["corpo"]!!).getString("id_arresto"))
        pc.arresto("annulla", false)
        assertTrue(!JSONObject(ricevute.last()["corpo"]!!).has("id_arresto"))
    }

    @Test fun guardaSuEscludeSoloQuestoDispositivo() = runBlocking {
        risposta = Triple(200, """{"dispositivi":[{"sessione":"mc:tel-1","nome":"Telefono"},{"sessione":"mc:tel-2","nome":"Telefono"},{"sessione":"mc:tv-1","nome":"TV"}]}""", emptyMap())
        assertEquals(listOf("mc:tel-2", "mc:tv-1"), pc.dispositivi("tel-1").map { it.sessione })
        assertEquals("/api/dispositivi?io=tel-1", ricevute.last()["percorso"])
        assertEquals(3, pc.dispositivi().size)
        assertEquals("/api/dispositivi", ricevute.last()["percorso"])
    }

    @Test fun confermaRipreseNonCancellaPuntiOfflineNonConfermati() = runBlocking {
        val c = org.robolectric.RuntimeEnvironment.getApplication()
        val scarichi = Scarichi.nuovoPerProve(c)
        val visioni = Visioni.nuovoPerProve(c, scarichi)
        val a = Cosa.Episodio("serie-prova", 1, 2)
        val b = Cosa.Episodio("serie-prova", 1, 11)
        visioni.annota(a, 300.0, 2400.0, false, 100.0)
        visioni.annota(b, 600.0, 2400.0, false, 200.0)
        val prima = visioni.inAttesa()
        for (finta in listOf("{}", """{"ok":false}""", """{"ok":true,"riprova":"x"}""",
                """{"ok":true,"riprova":[5]}""", """{"ok":true,"riprova":["0"]}""")) {
            risposta = Triple(200, finta, emptyMap())
            assertEquals(false, visioni.sincronizza(pc))
            assertEquals(prima, visioni.inAttesa())
            assertEquals(prima, Visioni.nuovoPerProve(c, scarichi).inAttesa())
        }
        risposta = Triple(200, """{"ok":true,"riprova":[1]}""", emptyMap())
        assertTrue(visioni.sincronizza(pc))
        assertEquals(listOf(prima[1]), visioni.inAttesa())
        assertEquals(listOf(prima[1]), Visioni.nuovoPerProve(c, scarichi).inAttesa())
        risposta = Triple(200, """{"ok":true,"riprova":[]}""", emptyMap())
        assertTrue(visioni.sincronizza(pc))
        assertTrue(visioni.inAttesa().isEmpty())
        assertTrue(Visioni.nuovoPerProve(c, scarichi).inAttesa().isEmpty())
    }

    @Test fun idConCaratteriSpeciali() {
        risposta = Triple(200, """{"errore":"x"}""", emptyMap())
        assertThrows(RispostaInattesa::class.java) { runBlocking { pc.film("a&b=c/è") } }
        assertEquals("/api/film?id=a%26b%3Dc%2F%C3%A8", ricevute[0]["percorso"])
    }

    @Test fun videoEOrigine() = runBlocking {
        sessione.valore = "mc=x"
        risposta = Triple(200, """{"sessione":"","modalita":"diretta","flusso":"/api/scarica?film=x","durata_secondi":100,"posizione_secondi":7}""", emptyMap())
        val v = pc.video(Cosa.Episodio("y", 1, 2), "h264,aac", 1920, null, null, false)
        assertTrue(v.diretto); assertEquals(7.0, v.posizione, 0.0)
        assertEquals("/api/riproduci?serie=y&st=1&ep=2&dispositivo=h264,aac&larghezza=1920&qualita=auto", ricevute[0]["percorso"])
        assertEquals("http://" + ricevute[0]["host"], ricevute[0]["origin"])   // il PC rifiuta i video senza origine
        pc.video(Cosa.Film("x"), "h264,aac", 1920, null, null, false, qualita = "5", ridotta = 8.4)   // scelta a mano, e la rete che non regge
        assertTrue(ricevute.last()["percorso"]!!.endsWith("&qualita=5&rete=8.4"))
        risposta = Triple(200, """{"ok":true,"riduci":8.4}""", emptyMap()); assertEquals(8.4, pc.scatto(Cosa.Film("x"), 100.0, 0.0)!!, 0.0)
        risposta = Triple(200, """{"ok":true,"riduci":null}""", emptyMap()); assertNull(pc.scatto(Cosa.Film("x"), 100.0, 0.0))
        risposta = Triple(200, """{"flusso":"https://altro.test/video"}""", emptyMap())
        assertThrows(RispostaInattesa::class.java) { runBlocking { pc.video(Cosa.Film("x"), "h264,aac", 1, null, null, false) } }
        risposta = Triple(503, """{"errore":"Limite di riproduzioni contemporanee raggiunto"}""", emptyMap())
        val e = assertThrows(RispostaInattesa::class.java) { runBlocking { pc.video(Cosa.Film("x"), "h264,aac", 1, null, null, false) } }
        assertEquals(R.string.err_limit, Regole.errore(e.message!!))
    }

    @Test fun gliAvvisiNuoviDiventanoNotifiche() = runBlocking {
        val c = org.robolectric.RuntimeEnvironment.getApplication()
        val n = c.getSystemService(android.app.NotificationManager::class.java)
        fun voci(ntfy: Boolean, vararg id: Int) = Triple(200, """{"ultimo":${id.maxOrNull() ?: 0},"ntfy":$ntfy,"voci":[${id.joinToString { """{"id":$it,"titolo":"T$it","testo":"x","pagina":"uscite"}""" }}]}""", emptyMap<String, String>())
        risposta = voci(false, 5)
        Avvisi.controlla(c, pc)   // the first round only takes the starting point
        assertEquals(0, n.activeNotifications.size)
        assertEquals("/api/avvisi?dopo=-1", ricevute.last()["percorso"])
        risposta = voci(false, 6, 7)
        Avvisi.controlla(c, pc)
        assertEquals("/api/avvisi?dopo=5", ricevute.last()["percorso"])
        assertEquals(setOf("T6", "T7"), n.activeNotifications.map { it.notification.extras.getString("android.title") }.toSet())
        risposta = voci(true, 8)
        Avvisi.controlla(c, pc)   // with ntfy on they arrive from there
        assertEquals(2, n.activeNotifications.size)
    }

    @Test fun unAvvisoApreSoloPagineConosciute() {
        assertEquals(listOf("calendario", "raccolta", "tab/home", "film/thor2011", "notifiche", "notifiche", "notifiche"),
            listOf("uscite", "raccolta", "home", "film/thor2011", "impostazioni/pulizia", "film/../x", null).map(Avvisi::destinazione))
    }
}
