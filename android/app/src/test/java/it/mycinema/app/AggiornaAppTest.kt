package it.mycinema.app

import android.content.Context
import android.content.Intent
import androidx.test.core.app.ApplicationProvider
import kotlinx.coroutines.runBlocking
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okio.Buffer
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import java.security.MessageDigest

/** L'app nuova presa dal PC: solo più nuova, intera, della stessa app e con la stessa firma. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class AggiornaAppTest {
    private val c: Context = ApplicationProvider.getApplicationContext()
    private val server = MockWebServer()
    private lateinit var pc: Pc
    private val sessione = object : Sessione { override fun leggi(indirizzo: String) = "mc=x"; override fun salva(indirizzo: String, cookie: String) = Unit }
    private val contenuto = ByteArray(200_000) { (it % 251).toByte() }
    private val impronta = MessageDigest.getInstance("SHA-256").digest(contenuto).joinToString("") { "%02x".format(it) }
    private val nuova = AppNuova("1.8.0-beta.39", contenuto.size.toLong(), impronta)
    private val file get() = AggiornaApp.file(c)

    @Before fun apri() {
        server.start(java.net.InetAddress.getByName("127.0.0.1"), 0)
        pc = Pc("http://127.0.0.1:${server.port}/", "1.8.0-beta.38", sessione)
    }
    @After fun chiudi() { server.shutdown(); file.parentFile!!.deleteRecursively() }

    private fun risposta(versione: String, byte: Long = 10, sha: String = "a".repeat(64)) =
        JSONObject().put("nuova", JSONObject().put("versione", versione).put("byte", byte).put("sha256", sha))
    private fun pacchetto(byte: ByteArray) = MockResponse().setBody(Buffer().write(byte))

    @Test fun numeroComeNelPacchetto() {
        assertEquals(10_800_038L, AggiornaApp.numero("1.8.0-beta.38"))
        assertEquals(10_800_501L, AggiornaApp.numero("1.8.0-rc.1"))
        assertEquals(10_800_999L, AggiornaApp.numero("1.8.0"))
        for (v in listOf("0.0.0-locale", "?", "1.8", "1.8.0-beta")) assertNull(v, AggiornaApp.numero(v))
    }

    @Test fun siProponeSoloUnaVersionePiuNuovaECompleta() {
        assertEquals("1.8.0-beta.39", AggiornaApp.leggi(risposta("1.8.0-beta.39"), "1.8.0-beta.38")?.versione)
        assertNotNull(AggiornaApp.leggi(risposta("1.8.0"), "1.8.0-rc.2"))
        for (v in listOf("1.8.0-beta.38", "1.8.0-beta.37", "1.7.14", "altro")) assertNull(v, AggiornaApp.leggi(risposta(v), "1.8.0-beta.38"))
        assertNull(AggiornaApp.leggi(risposta("1.8.1", byte = 0), "1.8.0"))
        assertNull(AggiornaApp.leggi(risposta("1.8.1", byte = AggiornaApp.MASSIMO + 1), "1.8.0"))
        assertNull(AggiornaApp.leggi(risposta("1.8.1", sha = ""), "1.8.0"))
        assertNull(AggiornaApp.leggi(JSONObject("""{"nuova":null}"""), "1.8.0"))
        assertNull(AggiornaApp.leggi(null, "1.8.0"))
        assertNull(AggiornaApp.leggi(risposta("1.8.1"), "0.0.0-locale"))
    }

    @Test fun altraAppVersioneOFirmaNonSiInstallano() {
        val mio = AggiornaApp.Pacchetto("it.mycinema.app", 10_800_038, setOf("a"))
        fun p(nome: String = mio.nome, codice: Long = 10_800_039, firme: Set<String> = setOf("a")) = AggiornaApp.problema(mio, AggiornaApp.Pacchetto(nome, codice, firme), nuova)
        assertNull(p())
        assertNull(p(firme = emptySet()))   // non leggibile: decide Android, che rifiuta una firma diversa
        assertNotNull(p(nome = "altra.app"))
        assertNotNull(p(codice = 10_800_040))
        assertNotNull(p(firme = setOf("b")))
        assertNotNull(p(firme = setOf("a", "b")))
        assertNotNull(AggiornaApp.problema(mio, null, nuova))
        assertNotNull(AggiornaApp.problema(mio, AggiornaApp.Pacchetto(mio.nome, 10_800_037, setOf("a")), nuova.copy(versione = "1.8.0-beta.37")))
        file.parentFile!!.mkdirs(); file.writeText("non è un pacchetto")
        assertNotNull(AggiornaApp.controlla(c, file, nuova))
    }

    @Test fun ilPcRispondeEConUnPcDiPrimaNonSuccedeNiente() = runBlocking {
        server.enqueue(MockResponse().setBody(risposta("1.8.0-beta.39").toString()))
        assertEquals("1.8.0-beta.39", pc.appNuova()?.versione)
        val r = server.takeRequest()
        assertEquals("/api/app?versione=1.8.0-beta.38", r.path)
        assertEquals("mc=x", r.getHeader("Cookie"))
        server.enqueue(MockResponse().setResponseCode(404).setBody("""{"errore":"non trovato"}"""))
        assertNull(pc.appNuova())
    }

    @Test fun restaSoloIlFileInteroEUguale() = runBlocking {
        server.enqueue(pacchetto(contenuto))
        assertTrue(pc.scaricaApp(nuova, file))
        assertArrayEquals(contenuto, file.readBytes())
        val cambiato = contenuto.clone().also { it[7] = 0 }
        for (r in listOf(pacchetto(cambiato), pacchetto(contenuto + 1), pacchetto(contenuto.copyOf(1000)), MockResponse().setResponseCode(503).setBody("{}"),
            MockResponse().setResponseCode(302).addHeader("Location", "https://altro.test/x.apk"),
            pacchetto(contenuto).setSocketPolicy(okhttp3.mockwebserver.SocketPolicy.DISCONNECT_DURING_RESPONSE_BODY))) {
            server.enqueue(r)
            assertFalse(pc.scaricaApp(nuova, file))
            assertEquals(emptyList<String>(), file.parentFile!!.list()!!.toList())
        }
        server.enqueue(MockResponse().setResponseCode(403).setBody("{}"))
        assertThrows(PinRichiesto::class.java) { runBlocking { pc.scaricaApp(nuova, file) } }
        // Dopo un errore si riprova da capo e funziona.
        server.enqueue(pacchetto(contenuto))
        assertTrue(pc.scaricaApp(nuova, file))
    }

    @Test fun laConfermaEDiAndroid() {
        // Il percorso del file condiviso si controlla in prove_app_android.py: FileProvider non riconosce i percorsi di Windows, dove girano queste prove.
        val pacchetto = android.net.Uri.parse("content://it.mycinema.app.condivisi/aggiornamento/MyCinema.apk")
        val i = AggiornaApp.conferma(pacchetto)
        assertEquals(Intent.ACTION_VIEW, i.action)
        assertEquals("application/vnd.android.package-archive", i.type)
        assertEquals(pacchetto, i.data)
        assertTrue(i.flags and Intent.FLAG_GRANT_READ_URI_PERMISSION != 0)
    }
}
