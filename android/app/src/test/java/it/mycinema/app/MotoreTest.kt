package it.mycinema.app

import android.app.DownloadManager
import android.content.Context
import android.net.Uri
import okhttp3.OkHttpClient
import okhttp3.mockwebserver.Dispatcher
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.mockwebserver.RecordedRequest
import okhttp3.mockwebserver.SocketPolicy
import okio.Buffer
import org.json.JSONArray
import org.junit.After
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import java.io.File
import java.util.concurrent.CopyOnWriteArrayList

/** The downloads of the phone against a small server that behaves like the PC: ranges, ETag, files that change, cuts. */
@RunWith(RobolectricTestRunner::class)
@org.robolectric.annotation.Config(sdk = [34], qualifiers = "it")
class MotoreTest {
    private val server = MockWebServer()
    private lateinit var contesto: Context
    private lateinit var scarichi: Scarichi
    private lateinit var pc: Pc
    private var corpo = ByteArray(3_000_000) { (it * 31 % 251).toByte() }
    private var firma = "\"uno\""
    private var codice = 0
    private var taglia = false
    private var lento = false
    private val chieste = CopyOnWriteArrayList<Pair<String, String?>>()
    private val sessione = object : Sessione { override fun leggi(indirizzo: String) = "mc=x"; override fun salva(indirizzo: String, cookie: String) = Unit }

    @Before fun apri() {
        contesto = RuntimeEnvironment.getApplication()
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                if (!request.path!!.startsWith("/api/scarica?")) return MockResponse().setBody("""{"ok":true}""")
                chieste += request.path!!.substringAfter('?') to request.getHeader("Range")
                assertEquals("mc=x", request.getHeader("Cookie"))
                if (codice != 0) return MockResponse().setResponseCode(codice)
                val vale = request.getHeader("If-Range").let { it == null || it == firma }
                val da = request.getHeader("Range")?.takeIf { vale }?.removePrefix("bytes=")?.removeSuffix("-")?.toInt() ?: 0
                val r = MockResponse().setHeader("ETag", firma).setBody(Buffer().write(corpo, da, corpo.size - da))
                if (da > 0) r.setResponseCode(206).setHeader("Content-Range", "bytes $da-${corpo.size - 1}/${corpo.size}")
                if (lento) r.throttleBody(100_000, 100, java.util.concurrent.TimeUnit.MILLISECONDS)
                if (taglia) { taglia = false; r.setSocketPolicy(SocketPolicy.DISCONNECT_DURING_RESPONSE_BODY) }
                return r
            }
        }
        server.start(java.net.InetAddress.getByName("127.0.0.1"), 0)
        pc = Pc("http://127.0.0.1:${server.port}/", "1", sessione)
        scarichi = Scarichi.nuovoPerProve(contesto)
    }
    @After fun chiudi() { scarichi.motore.ferma(); server.shutdown(); shadowOf(android.os.Looper.getMainLooper()).idle() }

    private fun ep(n: Int) = Cosa.Episodio("nebbia", 1, n)
    private fun metti(n: Int) = scarichi.scarica(pc, ep(n), "Nebbia", "S01E0$n", null)
    private fun stato(n: Int) = scarichi.di(ep(n))?.stato
    private fun finche(che: String, si: () -> Boolean) {
        val fine = System.nanoTime() + 20_000_000_000
        while (!si()) { assertTrue("$che: ${scarichi.elenco}", System.nanoTime() < fine); shadowOf(android.os.Looper.getMainLooper()).idleFor(java.time.Duration.ofMillis(50)); Thread.sleep(5) }
    }

    @Test fun riprendeDaDoveEra() {
        val parte = File(contesto.cacheDir, "x.parte").apply { delete() }
        val presa = Presa(OkHttpClient())
        val dove = "http://127.0.0.1:${server.port}/api/scarica?film=x"
        fun prendi(f: String, atteso: Long = 0, segna: (Long, Long, String) -> Boolean = { _, _, _ -> true }) = presa.prendi(dove, pc.intestazioni(), parte, f, atteso, segna)
        val primo = prendi("") { b, _, _ -> b < 1_000_000 }
        assertEquals("${Registro.tutto().takeLast(3)}", Esito.Fermato, primo)
        val preso = parte.length()
        assertTrue(preso in 1_000_000L..2_999_999L)
        assertEquals(Esito.Finito(3_000_000), prendi(firma))
        assertEquals("bytes=$preso-", chieste.last().second)
        assertArrayEquals(corpo, parte.readBytes())
        assertEquals("already whole: nothing to ask", Esito.Finito(3_000_000), prendi(firma, 3_000_000)); assertEquals(2, chieste.size)

        // The file on the PC changed half way: from the start, never two versions joined.
        parte.writeBytes(corpo.copyOf(500_000)); corpo = ByteArray(2_000_000) { 7 }; val vecchia = firma; firma = "\"due\""
        assertEquals(Esito.Finito(2_000_000), prendi(vecchia))
        assertArrayEquals(corpo, parte.readBytes())

        taglia = true
        assertEquals("cut half way: tried again later", Esito.Riprova, prendi(""))
        for ((c, m) in mapOf(403 to Motivo.ACCESSO, 404 to Motivo.MANCA, 503 to Motivo.PREPARO)) { codice = c; assertEquals(Esito.No(m), prendi("")) }
        codice = 500; assertEquals(Esito.Riprova, prendi(""))
    }

    @Test fun unoAllaVoltaNellOrdine() {
        metti(1); metti(2)
        scarichi.motore.avvia()
        finche("both ready") { scarichi.elenco.all { it.stato == Scaricato.Stato.PRONTO } }
        assertArrayEquals(corpo, scarichi.file(scarichi.di(ep(2))!!).readBytes())
        assertEquals(listOf("serie=nebbia&st=1&ep=1", "serie=nebbia&st=1&ep=2"), chieste.map { it.first })
        assertEquals(scarichi.elenco.map { it.chiave to it.stato }, Scarichi.nuovoPerProve(contesto).elenco.map { it.chiave to it.stato })
        finche("nothing left: it stops") { !scarichi.motore.attivo }
    }

    @Test fun pausaRiprendiEPrimaQuesto() {
        lento = true
        (1..3).forEach(::metti)
        scarichi.motore.avvia()
        finche("the first is going") { stato(1) == Scaricato.Stato.IN_CORSO && scarichi.di(ep(1))!!.byte > 0 }
        scarichi.pausa(ep(1).chiave)
        finche("the second takes its place") { stato(2) == Scaricato.Stato.IN_CORSO && scarichi.di(ep(2))!!.byte > 0 }
        assertEquals(Scaricato.Stato.IN_PAUSA, stato(1))
        assertEquals("paused also after a restart", Scaricato.Stato.IN_PAUSA, Scarichi.nuovoPerProve(contesto).di(ep(1))!!.stato)
        scarichi.primaQuesto(pc, ep(3).chiave)
        finche("the third overtakes") { stato(3) == Scaricato.Stato.IN_CORSO }
        assertEquals(Scaricato.Stato.IN_CODA, stato(2))
        lento = false
        scarichi.riprendi(pc, ep(1).chiave)
        finche("all ready") { scarichi.elenco.all { it.stato == Scaricato.Stato.PRONTO } }
        (1..3).forEach { assertArrayEquals(corpo, scarichi.file(scarichi.di(ep(it))!!).readBytes()) }
        assertTrue("what was taken is kept", chieste.last { it.first.endsWith("ep=1") }.second!!.startsWith("bytes="))
    }

    /** Something else answers on the port of the cable: it never gets the session, and the video comes through the home network. */
    @Test fun ilCavoFintoNonPrendeLaSessione() {
        val finto = MockWebServer()
        val biscotti = CopyOnWriteArrayList<String>()
        finto.dispatcher = object : Dispatcher() { override fun dispatch(request: RecordedRequest): MockResponse { request.getHeader("Cookie")?.let { biscotti += it }; return MockResponse().setBody("""{"prova":"no"}""") } }
        finto.start(java.net.InetAddress.getByName("127.0.0.1"), 47673)
        try {
            scarichi.scarica(pc, ep(1), "Nebbia", "S01E01", null, cavo = Cavo.ORIGINE)
            scarichi.motore.avvia()
            finche("ready anyway") { stato(1) == Scaricato.Stato.PRONTO }
            assertFalse(scarichi.di(ep(1))!!.cavo)
            assertTrue(finto.requestCount > 0); assertEquals(emptyList<String>(), biscotti.toList())
        } finally { finto.shutdown() }
    }

    @Test fun nonRiuscitoDicePerche() {
        codice = 404; metti(1)
        scarichi.motore.avvia()
        finche("failed") { stato(1) == Scaricato.Stato.FALLITO }
        assertEquals("Non riuscito: sul PC il file non c’è più", statoScarico(conLingua(contesto), scarichi.di(ep(1))!!))
        codice = 0
        scarichi.riprova(pc, ep(1).chiave); scarichi.motore.avvia()
        finche("ready") { stato(1) == Scaricato.Stato.PRONTO }
        codice = 500; metti(2); scarichi.motore.avvia()
        finche("the PC is not well: it waits") { scarichi.di(ep(2))!!.motivo == Motivo.PC }
        assertEquals(Scaricato.Stato.IN_CODA, stato(2))
        codice = 0
        finche("and goes on by itself") { stato(2) == Scaricato.Stato.PRONTO }
    }

    @Test fun toltoMentreScarica() {
        lento = true; metti(1); metti(2)
        scarichi.motore.avvia()
        finche("going") { stato(1) == Scaricato.Stato.IN_CORSO && scarichi.di(ep(1))!!.byte > 0 }
        val s = scarichi.di(ep(1))!!
        scarichi.togli(s.chiave)
        lento = false
        finche("the other one") { stato(2) == Scaricato.Stato.PRONTO }
        assertNull(scarichi.di(ep(1))); assertFalse(scarichi.parte(s).exists()); assertFalse(scarichi.file(s).exists())
    }

    /** From 2.0.0-beta.1, when Android downloaded: what is whole stays, the rest starts again here. */
    @Test fun daAndroidAlMotore() {
        val gestore = contesto.getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager
        val lavoro = gestore.enqueue(DownloadManager.Request(Uri.parse("http://127.0.0.1:${server.port}/x")))
        fun voce(n: Int, stato: Scaricato.Stato, l: Long) = Scaricato(ep(n).chiave, "Nebbia", "S01E0$n", null, "v$n.video", l, stato, 500, 1000, posizione = 60.0)
        File(contesto.filesDir, "scaricati.json").writeText(JSONArray(listOf(voce(1, Scaricato.Stato.PRONTO, 99), voce(2, Scaricato.Stato.IN_CORSO, lavoro), voce(3, Scaricato.Stato.IN_ATTESA_WIFI, 98)).map { it.json() }).toString())
        val dopo = Scarichi.nuovoPerProve(contesto)
        assertEquals(listOf(Scaricato.Stato.PRONTO to 99L, Scaricato.Stato.IN_CODA to -1L, Scaricato.Stato.IN_CODA to -1L), dopo.elenco.map { it.stato to it.lavoro })
        assertEquals("the place is not lost", 60.0, dopo.di(ep(2))!!.posizione, 0.0)
        assertEquals("Android does not download it a second time", 0, shadowOf(gestore).requestCount)
    }

    @Test fun reteDiCasa() {
        for (h in listOf("192.168.1.10", "10.0.0.5", "172.16.4.4", "172.31.0.1", "pc.local")) assertTrue(h, ReteCasa.diCasa(h))
        for (h in listOf("127.0.0.1", "172.32.0.1", "100.64.1.2", "8.8.8.8", "pc.example.ts.net", "192.168.1", "192.168.1.300", "192.168.1.10.evil.it")) assertFalse(h, ReteCasa.diCasa(h))
        assertEquals("the cable costs nothing", ReteCasa.Stato.LIBERA, ReteCasa.stato("127.0.0.1"))
        val s = Scaricato("film/x", "X", "", null, "x", -1)
        scarichi.soloWifi = true
        assertFalse(scarichi.strada(s, ReteCasa.Stato.A_CONSUMO)); assertTrue(scarichi.strada(s.copy(cavo = true), ReteCasa.Stato.ASSENTE))
        scarichi.soloWifi = false
        assertTrue(scarichi.strada(s, ReteCasa.Stato.A_CONSUMO)); assertFalse(scarichi.strada(s, ReteCasa.Stato.ASSENTE))
    }

    @Test fun paroleETempo() {
        val c = conLingua(contesto)
        val s = Scaricato("film/x", "X", "", null, "x", -1, Scaricato.Stato.IN_CORSO, 1_000_000_000, 4_000_000_000)
        assertEquals("Mancano 5 min", tempoCheManca(c, s, 10_000_000)); assertEquals("Mancano 1 h 23 min", tempoCheManca(c, s, 600_000)); assertEquals("", tempoCheManca(c, s, 0))
        assertTrue(statoScarico(c, s, 10_000_000).endsWith("Mancano 5 min"))
        assertTrue(statoScarico(c, s.copy(stato = Scaricato.Stato.IN_PAUSA)).startsWith("In pausa al 25%"))
    }
}
