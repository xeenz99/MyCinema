package it.mycinema.app

import android.content.Context
import kotlinx.coroutines.runBlocking
import okhttp3.mockwebserver.Dispatcher
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.mockwebserver.RecordedRequest
import org.json.JSONArray
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.*
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import java.io.File

/** What was watched in a profile goes back to that profile only; what has no known origin stays on the phone. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class AmbitiTest {
    private val a = "a".repeat(64)
    private val b = "b".repeat(64)
    private val server = MockWebServer()
    private val inviati = mutableListOf<JSONObject>()
    /** The scope the PC declares: null is a PC of an earlier version, JSONObject.NULL one that cannot identify itself. */
    @Volatile private var attivo: Any? = a
    @Volatile private var rispondi: (JSONObject) -> JSONObject = { ok() }
    private lateinit var contesto: Context
    private lateinit var scarichi: Scarichi
    private lateinit var visioni: Visioni
    private lateinit var pc: Pc
    private val ep5 = Cosa.Episodio("nebbia", 1, 5)
    private val ep6 = Cosa.Episodio("nebbia", 1, 6)
    private val film = Cosa.Film("ilfaro")
    private val sessione = object : Sessione { override fun leggi(indirizzo: String) = "mc=x"; override fun salva(indirizzo: String, cookie: String) = Unit }

    private fun ok(riprese: JSONArray = JSONArray()) = JSONObject().put("ok", true).put("adesso", Visioni.ora()).put("riprova", JSONArray()).put("riprese", riprese)
    private fun punti(corpo: JSONObject) = corpo.getJSONArray("voci").oggetti().map { (it.optString("film") + it.optString("ep")) to it.getDouble("pos") }
    private fun restano() = Visioni.nuovoPerProve(contesto, scarichi).inAttesa().map { it.ambito to it.pos }   // as after a restart

    @Before fun apri() {
        contesto = RuntimeEnvironment.getApplication()
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                val corpo = JSONObject(request.body.readUtf8())
                if (corpo.optBoolean("recupero_ambito_solo")) {
                    assertEquals(0, corpo.getJSONArray("voci").length())
                    return MockResponse().setBody(JSONObject().put("ok", true).apply { attivo?.let { put("recupero_ambito", it) } }.toString())
                }
                inviati.add(corpo)
                return MockResponse().setBody(rispondi(corpo).toString())
            }
        }
        server.start(java.net.InetAddress.getByName("127.0.0.1"), 0)
        pc = Pc("http://127.0.0.1:${server.port}/", "1", sessione)
        scarichi = Scarichi.nuovoPerProve(contesto)
        visioni = Visioni.nuovoPerProve(contesto, scarichi)
    }
    @After fun chiudi() = server.shutdown()

    @Test fun ogniPuntoTornaAlSuoProfilo() = runBlocking {
        visioni.annota(ep5, 10.0, 1400.0, quando = 1.0)                                  // earlier version: unknown origin
        visioni.annota(ep5, 20.0, 1400.0, quando = 2.0, ambito = Ambiti.AMBIGUO)
        visioni.annota(ep5, 900.0, 1400.0, quando = 3.0, ambito = a)
        visioni.annota(ep5, 300.0, 1400.0, quando = 4.0, ambito = b)
        assertEquals(listOf("" to 10.0, "null" to 20.0, a to 900.0, b to 300.0), restano())
        attivo = b
        assertTrue(visioni.sincronizza(pc))
        assertEquals(listOf("5" to 300.0), punti(inviati.last()))
        assertEquals(b, inviati.last().getString("recupero_ambito"))
        assertFalse("the other profile is not even mentioned", a in inviati.last().toString())
        assertEquals(listOf("" to 10.0, "null" to 20.0, a to 900.0), restano())
        assertEquals("nothing to insist on until the profile changes", emptyList<Visione>(), visioni.daMandare())
        assertNull(visioni.di(ep5))
        assertEquals(3, visioni.inAttesa().size)
        // The profile changes between the question and the upload: refused, nothing is lost.
        attivo = a
        rispondi = { c -> JSONObject().put("ok", false).put("riprova", JSONArray(c.getJSONArray("voci").oggetti().indices.toList())).put("recupero_stato", "ambito_diverso") }
        assertFalse(visioni.sincronizza(pc))
        assertEquals(3, restano().size)
        // Back to A, with a newer point further back taken while the old one was travelling.
        rispondi = { visioni.annota(ep5, 100.0, 1400.0, quando = 9.0, ambito = a); ok() }
        assertTrue(visioni.sincronizza(pc))
        assertEquals(listOf("" to 10.0, "null" to 20.0, a to 100.0), restano())
        rispondi = { ok() }
        assertTrue(visioni.sincronizza(pc))
        assertEquals(listOf("5" to 100.0), punti(inviati.last()))
        assertEquals(listOf("" to 10.0, "null" to 20.0), restano())
    }

    @Test fun pcDiPrimaOSenzaIdentita() = runBlocking {
        visioni.annota(film, 10.0, 6000.0, quando = 1.0)
        visioni.annota(ep5, 20.0, 1400.0, quando = 2.0, ambito = Ambiti.AMBIGUO)
        visioni.annota(ep6, 30.0, 1400.0, quando = 3.0, ambito = a)
        attivo = null
        rispondi = { ok().put("ok", false) }
        assertFalse(visioni.sincronizza(pc))
        assertEquals(listOf("ilfaro" to 10.0), punti(inviati.last()))
        assertFalse(inviati.last().has("recupero_ambito"))
        rispondi = { ok() }
        attivo = JSONObject.NULL
        assertTrue(visioni.sincronizza(pc))
        assertEquals(listOf("ilfaro" to 10.0, "5" to 20.0), punti(inviati.last()))
        assertEquals(listOf(a to 30.0), restano())
        for (rotto in listOf<Any>("A".repeat(64), 7, "")) {
            attivo = rotto
            val prima = inviati.size
            assertFalse(visioni.sincronizza(pc))
            assertEquals(prima, inviati.size)
        }
        File(contesto.filesDir, "visioni.json").writeText("""[{"film":"x","pos":1,"durata":2,"quando":3,"finito":false,"ambito":"rotto"}]""")
        assertEquals("damaged origin: unknown, not free", listOf("null" to 1.0), restano())
    }

    @Test fun laCopiaScaricataRicordaDiChiE() = runBlocking {
        assertEquals(a, Ambiti.scopri(pc))
        assertEquals("PC off", Ambiti.AMBIGUO, Ambiti.scopri(Pc("http://127.0.0.1:9", "1", sessione)))
        scarichi.scarica(pc, ep6, "Nebbia", "S1 E6", null, ambito = Ambiti.scopri(pc))
        assertEquals(a, Scarichi.nuovoPerProve(contesto).di(ep6)!!.ambito)
        scarichi.suCavo(pc, Cavo.ORIGINE)      // downloaded again from another road
        assertEquals(a, scarichi.di(ep6)!!.ambito)
        scarichi.senzaCavo(pc)
        assertEquals(a, scarichi.di(ep6)!!.ambito)
        // Finished without network, then the PC comes back in another profile: neither sent nor overwritten.
        visioni.annota(ep6, 1390.0, 1400.0, finito = true, ambito = scarichi.di(ep6)!!.ambito)
        attivo = b
        fun altrove(pos: Int) = JSONArray().put(JSONObject().put("serie", "nebbia").put("st", 1).put("ep", 6).put("pos", pos).put("durata", 1400).put("finito", false).put("quando", Visioni.ora() + 50))
        rispondi = { ok(altrove(70)) }
        assertTrue(visioni.sincronizza(pc))
        assertEquals(0, inviati.last().getJSONArray("voci").length())
        assertTrue(scarichi.di(ep6)!!.visto)
        attivo = a
        rispondi = { ok() }
        assertTrue(visioni.sincronizza(pc))
        inviati.last().getJSONArray("voci").getJSONObject(0).let { assertTrue(it.getBoolean("finito")); assertFalse(it.has("ambito")) }
        assertTrue(restano().isEmpty())
        // Sent: the other profile still does not move this copy, its own one does.
        attivo = b
        rispondi = { ok(altrove(70)) }
        assertTrue(visioni.sincronizza(pc))
        assertTrue(scarichi.di(ep6)!!.visto)
        attivo = a
        assertTrue(visioni.sincronizza(pc))
        assertEquals(70.0, scarichi.di(ep6)!!.posizione, 0.0)
    }

    /** The order of the events survives a clock moved while the PC was away, and a point is never made newer than it can be. */
    @Test fun orologioCambiatoPrimaDiRicollegarsi() {
        fun v(quando: Double, mono: Double?, avvio: String, dopo: Double?) = Visione("film/x", 1.0, 9.0, quando, false, a, mono, avvio, dopo)
        // True time 10000; the point was taken at 9000, the last exchange was at 8000.
        assertEquals("right clock: untouched", 9000.0, v(9000.0, 100.0, "3", 8000.0).aOrologio(10000.0, 1100.0, "3", 0.0).quando, 0.0)
        assertEquals("clock moved, phone never off", 9000.0 - 86400, v(9000.0, 100.0, "3", 8000.0).aOrologio(10000.0 - 86400, 1100.0, "3", 86400.0).quando, 0.0)
        assertEquals("wrong while watching, phone never off", 9000.0, v(5.0, 100.0, "3", 8000.0).aOrologio(10000.0, 1100.0, "3", 0.0).quando, 0.0)
        assertEquals("then restarted: right after the last exchange", 8000.0, v(5.0, 100.0, "3", 8000.0).aOrologio(10000.0, 20.0, "4", 0.0).quando, 0.0)
        assertEquals("in the future after a restart: the same", 8000.0, v(99000.0, 100.0, "3", 8000.0).aOrologio(10000.0, 20.0, "4", 0.0).quando, 0.0)
        assertEquals("clock of the PC gone back: no limit", 9000.0, v(9000.0, 100.0, "3", 50000.0).aOrologio(10000.0, 20.0, "4", 0.0).quando, 0.0)
        assertEquals("PC or point of an earlier version", 5.0, v(5.0, null, "", null).aOrologio(10000.0, 20.0, "4", null).quando, 0.0)
        val intera = v(9000.0, 100.5, "3", 8000.25)
        assertEquals(intera, Visione.da(JSONObject(intera.registro().toString())))
        assertEquals("nothing of this reaches the PC", setOf("film", "pos", "durata", "quando", "finito"), intera.json().keys().asSequence().toSet())
    }

    @Test fun laDataSbagliataNonBloccaLaCopia() = runBlocking {
        scarichi.scarica(pc, film, "Il faro", "2021", null, ambito = a)
        scarichi.ricorda(film) { it.copy(posizione = 900.0, quando = Visioni.ora() + 1e6) }   // seen with the clock ahead, already sent
        rispondi = { ok(JSONArray().put(JSONObject().put("film", "ilfaro").put("pos", 70).put("durata", 6000).put("finito", false).put("quando", Visioni.ora() - 5))) }
        assertTrue(visioni.sincronizza(pc))
        assertEquals(70.0, scarichi.di(film)!!.posizione, 0.0)
        assertTrue(File(contesto.filesDir, "contatto-pc.txt").readText().toDouble() > 1e9)
    }

    /** The phone keeps the closed copy of the PC, gives it back once when the PC has gone back, then sends its own points. */
    @Test fun laCopiaDelPcTornaDopoUnRollback() = runBlocking {
        val h = "c".repeat(64); val t = "d".repeat(16)
        var rev = 7; var indietro = false; var accetta = true
        fun ricevuta() = JSONObject().put("versione", 1).put("ambito", attivo).put("revisione", rev).put("impronta", h).put("tratto", t)
        rispondi = { c ->
            if (c.has("recupero_pacchetto")) {
                if (accetta) { indietro = false; rev = 9; ok().put("recupero", ricevuta()) } else JSONObject().put("ok", false).put("riprova", JSONArray()).put("recupero_stato", "copia_non_valida")
            } else if (indietro) JSONObject().put("ok", false).put("riprova", JSONArray(c.getJSONArray("voci").oggetti().indices.toList())).put("recupero_stato", "cliente_piu_recente")
            else ok().put("recupero", ricevuta()).apply { if (c.optBoolean("recupero_copia")) put("recupero_pacchetto", "COPIA$rev") }
        }
        visioni.annota(ep5, 10.0, 1400.0, ambito = a)
        assertTrue(visioni.sincronizza(pc, inCorso = true, aperto = true))
        assertFalse("never while watching", inviati.last().has("recupero_copia"))
        assertTrue(visioni.sincronizza(pc))
        indietro = true
        visioni.annota(ep5, 900.0, 1400.0, ambito = a)
        inviati.clear()
        assertTrue(visioni.sincronizza(pc))
        assertEquals(listOf("", "COPIA7", ""), inviati.map { it.optString("recupero_pacchetto") })
        assertEquals(listOf(1, 0, 1), inviati.map { it.getJSONArray("voci").length() })
        assertEquals(t, inviati[0].getJSONObject("recupero_precedente").getString("tratto"))
        assertEquals(9L, inviati[2].getJSONObject("recupero_precedente").getLong("revisione"))
        assertTrue(restano().isEmpty())
        // Refused: one attempt per exchange, the point stays. Another profile is never offered this copy.
        indietro = true; accetta = false
        visioni.annota(ep5, 950.0, 1400.0, ambito = a)
        inviati.clear()
        assertFalse(visioni.sincronizza(pc))
        assertEquals(2, inviati.size); assertEquals(1, restano().size)
        attivo = b
        inviati.clear()
        assertFalse(visioni.sincronizza(pc))
        assertEquals(1, inviati.size)
    }

    @Test fun laCopiaInPreparazioneConservaLAmbito() = runBlocking {
        rispondi = { JSONObject().put("ok", true) }
        scarichi.prepara(pc, film, "Il faro", "2021", null, 2340, 5_000_000_000, ambito = a)
        attivo = b   // the PC takes an hour: meanwhile the profile can change
        val dopo = Scarichi.nuovoPerProve(contesto)
        assertEquals(a, dopo.di(film)!!.ambito)
        server.dispatcher = object : Dispatcher() { override fun dispatch(request: RecordedRequest) = MockResponse().setBody("""{"stato":"pronto","frazione":1}""") }
        assertNull(dopo.avanzaPreparati(pc))
        assertEquals(Scaricato.Stato.IN_CODA, dopo.di(film)!!.stato)
        assertEquals(a, dopo.di(film)!!.ambito)
    }

    @Test fun ilVideoPortaIlSuoAmbito() {
        fun v(extra: String) = leggiVideo(JSONObject("""{"flusso":"/api/scarica?film=x","modalita":"diretta"$extra}""")).ambito
        assertEquals(a, v(""","recupero_ambito":"$a""""))
        assertEquals(Ambiti.AMBIGUO, v(""","recupero_ambito":null"""))
        assertEquals(Ambiti.AMBIGUO, v(""","recupero_ambito":"x""""))
        assertEquals("", v(""))
    }
}
