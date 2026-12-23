package it.mycinema.app

import com.sun.net.httpserver.HttpServer
import kotlinx.coroutines.runBlocking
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
import java.net.InetSocketAddress

/** Il collegamento al PC contro un server vero, in casa. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class PcTest {
    private lateinit var server: HttpServer
    private lateinit var pc: Pc
    private var risposta: Triple<Int, String, Map<String, String>> = Triple(200, "{}", emptyMap())
    private val ricevute = mutableListOf<Map<String, String>>()
    private val sessione = object : Sessione {
        var valore: String? = null
        override fun leggi(indirizzo: String) = valore
        override fun salva(indirizzo: String, cookie: String) { valore = cookie.substringBefore(';') }
    }

    @Before fun apri() {
        server = HttpServer.create(InetSocketAddress("127.0.0.1", 0), 0)
        server.createContext("/") { x ->
            fun h(n: String) = x.requestHeaders.getFirst(n).orEmpty()
            ricevute += mapOf("percorso" to x.requestURI.toString(), "origin" to h("Origin"), "host" to h("Host"), "cookie" to h("Cookie"),
                "agente" to h("User-Agent"), "corpo" to String(x.requestBody.readBytes()))
            risposta.third.forEach { (k, v) -> x.responseHeaders.add(k, v) }
            val dati = risposta.second.toByteArray()
            x.sendResponseHeaders(risposta.first, dati.size.toLong()); x.responseBody.use { it.write(dati) }
        }
        server.start()
        pc = Pc("http://127.0.0.1:${server.address.port}/", "1.0", sessione)
    }
    @After fun chiudi() = server.stop(0)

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
        server.stop(0)
        assertThrows(PcAssente::class.java) { runBlocking { pc.home() } }
    }

    @Test fun unRinvioNonPortaLaSessioneAltrove() {
        sessione.valore = "mc=segreto"
        risposta = Triple(302, "", mapOf("Location" to "http://127.0.0.1:${server.address.port}/altrove"))
        assertThrows(RispostaInattesa::class.java) { runBlocking { pc.home() } }
        assertEquals(1, ricevute.size)
    }

    @Test fun immaginiSoloDalPc() {
        assertEquals("http://127.0.0.1:${server.address.port}/img?u=x", pc.immagine("/img?u=x"))
        for (v in listOf("https://altro.test/a.jpg", "/api/home", null)) assertNull(pc.immagine(v))
        assertEquals("https://pc.example.ts.net", Pc("https://pc.example.ts.net:443/", "1", sessione).origine)
    }

    @Test fun idConCaratteriSpeciali() {
        risposta = Triple(200, """{"errore":"x"}""", emptyMap())
        assertThrows(RispostaInattesa::class.java) { runBlocking { pc.film("a&b=c/è") } }
        assertEquals("/api/film?id=a%26b%3Dc%2F%C3%A8", ricevute[0]["percorso"])
    }
}
