package it.mycinema.app

import android.app.DownloadManager
import android.content.Context
import kotlinx.coroutines.runBlocking
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import java.io.File
import java.util.Locale

/** Quello che si guarda qui arriva al PC, anche dopo, e quello visto altrove arriva qui. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class SincroniaTest {
    private val server = MockWebServer()
    private lateinit var contesto: Context
    private lateinit var scarichi: Scarichi
    private lateinit var visioni: Visioni
    private lateinit var pc: Pc
    private val film = Cosa.Film("ilfaro")
    private val sessione = object : Sessione { override fun leggi(indirizzo: String) = "mc=x"; override fun salva(indirizzo: String, cookie: String) = Unit }

    @Before fun apri() {
        contesto = RuntimeEnvironment.getApplication()
        // Which scope the PC is in now is asked before every upload: here an older PC answers, without scopes.
        server.dispatcher = object : okhttp3.mockwebserver.QueueDispatcher() {
            override fun dispatch(request: okhttp3.mockwebserver.RecordedRequest) =
                if (domanda(request.body.clone().readUtf8())) MockResponse().setBody("""{"ok":true}""") else super.dispatch(request)
        }
        server.start(java.net.InetAddress.getByName("127.0.0.1"), 0)
        pc = Pc("http://127.0.0.1:${server.port}/", "1", sessione)
        scarichi = Scarichi.nuovoPerProve(contesto)
        visioni = Visioni.nuovoPerProve(contesto, scarichi)
    }
    @After fun chiudi() = server.shutdown()

    private fun rispondi(riprese: String = "[]", scarto: Double = 0.0) = server.enqueue(MockResponse().setBody("""{"ok":true,"adesso":${Visioni.ora() - scarto},"riprese":$riprese}"""))
    private fun domanda(corpo: String) = "\"recupero_ambito_solo\":true" in corpo
    private fun inviato(): org.json.JSONArray { while (true) { val c = server.takeRequest().body.readUtf8(); if (!domanda(c)) return JSONObject(c).getJSONArray("voci") } }

    /** Beta 30: finito un episodio e passati al dopo, uscendo il primo non risultava ancora visto. */
    /** The picture shown over the bar comes from the right sheet and the right place. */
    @Test fun immaginiDellaBarra() {
        val a = leggiAnteprime(JSONObject("""{"passo":10,"largo":240,"alto":100,"colonne":10,"righe":10,"fogli":2}"""), "/x&n=")!!
        assertEquals(Anteprime.Punto(0, 0, 0), a.punto(0.0))
        assertEquals(Anteprime.Punto(1, 720, 200), a.punto(1235.0))
        assertEquals(Anteprime.Punto(1, 2160, 900), a.punto(99999.0))
        assertEquals(null, leggiAnteprime(JSONObject(), ""))
        assertEquals(listOf(0, 0, 5, 10, 20), listOf(0L, 299L, 300L, 3600L, 86400L).map(Regole::indietro))
    }

    @Test fun quelCheFinisceQuiSiSaSubito() {
        val ep = Cosa.Episodio("dandadan", 1, 6)
        visioni.annota(ep, 1480.0, 1483.0, finito = true)
        visioni.annota(Cosa.Episodio("dandadan", 1, 7), 20.0, 1480.0)
        assertEquals(listOf("serie/dandadan/1/6"), visioni.prendiFinite())
        assertEquals(emptyList<String>(), visioni.prendiFinite())   // una volta sola
        visioni.annota(ep, 1480.0, 1483.0, finito = true)
        visioni.annota(ep, 300.0, 1483.0)   // ripreso da capo prima di uscire
        assertEquals(emptyList<String>(), visioni.prendiFinite())
    }

    @Test fun senzaPcRestaDaMandareAncheDopoUnRiavvio() = runBlocking {
        visioni.annota(film, 600.0, 6000.0)
        server.enqueue(MockResponse().setResponseCode(500))
        assertFalse(visioni.sincronizza(pc))
        assertEquals(1, inviato().length())
        val dopo = Visioni.nuovoPerProve(contesto, scarichi)
        assertEquals(600.0, dopo.di(film)!!.pos, 0.0)
        rispondi()
        assertTrue(dopo.sincronizza(pc))
        inviato().getJSONObject(0).let { assertEquals("ilfaro", it.getString("film")); assertEquals(600.0, it.getDouble("pos"), 0.0) }
        assertNull(dopo.di(film))
        assertEquals(emptyList<Visione>(), Visioni.nuovoPerProve(contesto, scarichi).inAttesa())
    }

    @Test fun unTitoloSoloConUltimoPunto() = runBlocking {
        visioni.annota(film, 600.0, 6000.0); visioni.annota(film, 700.0, 6000.0); visioni.annota(Cosa.Episodio("nebbia", 1, 4), 2800.0, 2900.0)
        rispondi()
        visioni.sincronizza(pc)
        val v = inviato()
        assertEquals(2, v.length()); assertEquals(700.0, v.getJSONObject(0).getDouble("pos"), 0.0)
        assertTrue(v.getJSONObject(1).getBoolean("finito")); assertEquals(4, v.getJSONObject(1).getInt("ep"))
    }

    @Test fun laCopiaQuiSegueLaTv() = runBlocking {
        scarichi.scarica(pc, film, "Il faro", "2021", null)
        visioni.annota(film, 600.0, 6000.0, quando = Visioni.ora() - 100)
        rispondi(); visioni.sincronizza(pc)
        // Orologio del PC indietro di un'ora: conta la differenza, non l'ora scritta.
        val suPc = Visioni.ora() - 3600
        rispondi("""[{"film":"ilfaro","pos":1500,"durata":6000,"finito":false,"quando":${suPc - 10}}]""", 3600.0); visioni.sincronizza(pc)
        assertEquals(1500.0, scarichi.di(film)!!.posizione, 0.0)
        rispondi("""[{"film":"ilfaro","pos":20,"durata":6000,"finito":false,"quando":${Visioni.ora() - 9999}}]"""); visioni.sincronizza(pc)
        assertEquals("un punto vecchio non torna indietro", 1500.0, scarichi.di(film)!!.posizione, 0.0)
    }

    @Test fun sessioneDelPin() {
        val a = "http://192.168.1.10:47672/"; val b = "https://pc.example.ts.net/"
        SessioneApp.apri(contesto)
        assertNull(SessioneApp.leggi(a))
        SessioneApp.salva(a, "mc=abc; Max-Age=2592000; Path=/; HttpOnly; SameSite=Lax")
        SessioneApp.salva(a, "altro=1; Path=/")
        assertEquals("mc=abc", SessioneApp.leggi(a))
        assertNull("mai a un altro indirizzo", SessioneApp.leggi(b))
        SessioneApp.apri(contesto)   // riavvio
        assertEquals("mc=abc", SessioneApp.leggi(a))
        SessioneApp.esci(a)
        assertNull(SessioneApp.leggi(a))
    }

    @Test fun scaricamento() {
        scarichi.soloWifi = true
        scarichi.scarica(pc, film, "Il faro", "2021", null)
        scarichi.scarica(pc, film, "Il faro", "2021", null)   // due tocchi, uno scaricamento solo
        val s = scarichi.elenco.single()
        val gestore = shadowOf(contesto.getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager)
        assertEquals(1, gestore.requestCount)
        val r = shadowOf(gestore.getRequest(s.lavoro))
        assertEquals("http://127.0.0.1:${server.port}/api/scarica?film=ilfaro", r.uri.toString())
        assertTrue(r.requestHeaders.any { it.first == "Cookie" && it.second == "mc=x" })
        assertNull(scarichi.pronto(film))
        // Ritrovato dopo un riavvio, e tolto del tutto quando lo si cancella.
        assertEquals(s, Scarichi.nuovoPerProve(contesto).elenco.single())
        scarichi.file(s).apply { parentFile!!.mkdirs(); writeText("x") }
        scarichi.togli(s.chiave)
        assertFalse(scarichi.file(s).exists())
        assertEquals(emptyList<Scaricato>(), Scarichi.nuovoPerProve(contesto).elenco)
    }

    @Test fun ilCavoSiRiconoscePrimaDiMandareLaSessione() {
        val origine = "http://127.0.0.1:${server.port}"
        val chiave = Cavo.impronta("x")
        var vero = true
        server.dispatcher = object : okhttp3.mockwebserver.Dispatcher() {
            override fun dispatch(r: okhttp3.mockwebserver.RecordedRequest): MockResponse {
                assertNull("la sessione non parte prima della prova", r.getHeader("Cookie"))
                val n = r.requestUrl!!.queryParameter("n")!!
                assertEquals(Cavo.firma(chiave, "app:$n").take(32), r.requestUrl!!.queryParameter("chi"))
                return MockResponse().setBody("""{"prova":"${if (vero) Cavo.firma(chiave, "pc:$n") else "0".repeat(64)}"}""")
            }
        }
        assertEquals(origine, Cavo.cerca(pc, origine))
        vero = false
        assertNull("un'altra app che finge di essere il PC", Cavo.cerca(pc, origine))
        assertNull("cavo staccato", Cavo.cerca(pc, "http://127.0.0.1:1"))
        // Lo stesso conto del PC (prove/prove_cavo.py).
        assertEquals("1adc9367", Cavo.firma(Cavo.impronta("sessione"), "pc:" + "0".repeat(32)).take(8))
    }

    @Test fun conIlCavoSiPassaDaLi() {
        val gestore = shadowOf(contesto.getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager)
        fun indirizzo() = shadowOf(gestore.getRequest(scarichi.di(film)!!.lavoro)).uri.toString()
        scarichi.scarica(pc, film, "Il faro", "2021", null)
        scarichi.ricorda(film) { it.copy(posizione = 600.0, quando = 5.0) }
        scarichi.suCavo(pc, Cavo.ORIGINE)
        assertEquals("http://127.0.0.1:47673/api/scarica?film=ilfaro", indirizzo())
        val s = scarichi.di(film)!!
        assertTrue(s.cavo); assertEquals(600.0, s.posizione, 0.0)
        assertTrue(Scarichi.nuovoPerProve(contesto).di(film)!!.cavo)
        scarichi.senzaCavo(pc)
        assertEquals("http://127.0.0.1:${server.port}/api/scarica?film=ilfaro", indirizzo())
        assertFalse(scarichi.di(film)!!.cavo)
    }

    @Test fun taglieDaScegliere() {
        fun o(largo: Int, gb: Long) = JSONObject().put("larghezza", largo).put("byte", gb * 1_000_000_000)
        fun q(adesso: JSONObject?, massimo: JSONObject?) = RegoleScarichi.taglie(40_000_000_000, 2340 to adesso, 3120 to massimo).map { it.qualita }
        assertEquals(listOf(Qualita.ADATTA, Qualita.MASSIMA, Qualita.ORIGINALE), q(o(2340, 5), o(3120, 9)))
        assertEquals("un film Full HD non diventa più nitido", listOf(Qualita.ADATTA, Qualita.ORIGINALE), q(o(1920, 5), o(1920, 5)))
        assertEquals("va già bene: niente da scegliere", listOf(Qualita.ORIGINALE), q(null, null))
    }

    @Test fun laCopiaAdattataSiPrendeQuandoIlPcLHaPronta() = runBlocking {
        fun pc(testo: String) = server.enqueue(MockResponse().setBody(testo))
        pc("""{"ok":true}"""); scarichi.prepara(pc, film, "Il faro", "2021", null, 2340, 5_000_000_000)
        assertEquals(2340, JSONObject(server.takeRequest().body.readUtf8()).getInt("adatto"))
        assertFalse("non è uno scaricamento di Android", scarichi.aggiorna())
        pc("""{"stato":"preparo","frazione":0.4}"""); assertEquals(120L, scarichi.avanzaPreparati(pc))
        assertTrue(server.takeRequest().path!!.contains("adatto=2340"))
        assertEquals(40, scarichi.di(film)!!.percentuale)
        pc("""{"stato":"coda","frazione":0,"prima":2}"""); scarichi.avanzaPreparati(pc); server.takeRequest()
        assertEquals("aspetta il suo turno", 2, scarichi.di(film)!!.prima)
        val dopo = Scarichi.nuovoPerProve(contesto)   // app chiusa e riaperta
        assertEquals(Scaricato.Stato.PREPARO to 2340, dopo.di(film)!!.let { it.stato to it.largo })
        assertEquals("PC spento: resta in attesa", 300L, dopo.avanzaPreparati(Pc("http://127.0.0.1:9", "1", sessione)))
        pc("""{"stato":"pronto","frazione":1}"""); assertNull(dopo.avanzaPreparati(pc))
        val s = dopo.di(film)!!
        val gestore = shadowOf(contesto.getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager)
        assertEquals(Scaricato.Stato.IN_CODA, s.stato)
        assertTrue(shadowOf(gestore.getRequest(s.lavoro)).uri.toString().endsWith("adatto=2340"))
    }

    @Test fun eliminareQuelliVisti() {
        fun copia(n: String, automatico: Boolean, visto: Boolean = true, quando: Double = 0.0) = Scaricato("film/$n", n, "", null, n, 1, Scaricato.Stato.PRONTO, automatico = automatico, visto = visto, quando = quando)
        val tutti = listOf(copia("a", true), copia("b", false), copia("c", false, quando = 99_000.0), copia("d", true, visto = false), copia("e", true))
        fun nomi(s: EliminaVisti) = RegoleScarichi.visti(tutti, s, 100_000.0, setOf("film/e")).map { it.titolo }
        assertEquals(emptyList<String>(), nomi(EliminaVisti.MAI))
        assertEquals(listOf("a"), nomi(EliminaVisti.AUTOMATICI))
        assertEquals("quello appena visto resta mezza giornata", listOf("a", "b"), nomi(EliminaVisti.TUTTI))
        scarichi.limiteGb = 1
        assertFalse(scarichi.pieno)
    }

    @Test fun titoliDiCodaERiquadro() {
        val coda = listOf(Segmento("coda", 6000.0, 6300.0), Segmento("coda", 6360.0, 6600.0))
        assertNull(Regole.daSaltare(coda, 6100.0))                                  // un episodio dopo c'è: lo offre la sua carta
        assertEquals(6300.0, Regole.daSaltare(coda, 6100.0, true)!!.fine, 0.0)      // la scena in mezzo non si perde
        assertFalse(Regole.allaFine(coda[0], 6600.0)); assertTrue(Regole.allaFine(coda[1], 6600.0))
        assertEquals(listOf("indietro", "pausa", "salta"), Regole.comandiRiquadro(false, true, true))
        assertEquals(listOf("indietro", "play", "prossimo"), Regole.comandiRiquadro(true, false, true))
        assertEquals("avanti", Regole.comandiRiquadro(false, false, false).last())
        assertEquals(listOf("si"), Regole.comandiRiquadro(true, true, true, 1))
        assertEquals(listOf("torna", "si"), Regole.comandiRiquadro(true, false, false, 2))
    }

    @Test fun elencoRovinatoNonFermaLApp() {
        File(contesto.filesDir, "scaricati.json").writeText("{")
        File(contesto.filesDir, "visioni.json").writeText("[{\"film\":\"\"},3]")
        assertEquals(0, Scarichi.nuovoPerProve(contesto).elenco.size)
        assertEquals(0, Visioni.nuovoPerProve(contesto, scarichi).inAttesa().size)
    }

    @Test fun prossimiEpisodiPronti() {
        val s = leggiSerie(Esempi.di("serie"))
        fun copia(ep: Int, automatico: Boolean) = Scaricato("serie/nebbia/1/$ep", "", "", null, "f$ep", ep.toLong(), Scaricato.Stato.PRONTO, automatico = automatico)
        val (nuovi, vecchi) = RegoleScarichi.prossimi(s, 3, listOf(copia(2, true), copia(3, false), copia(5, true)))
        assertEquals(listOf(4, 6), nuovi.map { it.ep })          // da quello che stai guardando; il 5 c'è già
        assertEquals(listOf("serie/nebbia/1/2"), vecchi.map { it.chiave })   // il 3 l'avevi scaricato tu
        assertEquals(listOf(4, 5, 6, 8), RegoleScarichi.prossimi(s, 9, emptyList()).first.map { it.ep })   // il 7 non è sul PC
        assertEquals(listOf(4, 6), RegoleScarichi.prossimi(s, 3, emptyList(), rifiutati = setOf("serie/nebbia/1/5")).first.map { it.ep })   // il 5 cancellato a mano
        assertEquals(0, RegoleScarichi.prossimi(s, 3, listOf(copia(2, true)), setOf("serie/nebbia/1/2")).second.size)
        // Owner, 25 Dec: every episode from where I am to the end of the season.
        assertEquals(listOf(4, 5, 6, 8), RegoleScarichi.daQui(s, s.stagioni[0]).map { it.ep })
        assertEquals(0, RegoleScarichi.daQui(s, s.stagioni[0].copy(episodi = s.stagioni[0].episodi.filter { it.ep != 4 })).size)   // the next one is in another season
        val fallito = copia(4, true).copy(stato = Scaricato.Stato.FALLITO)   // it was never tried again
        assertEquals(listOf(5, 6), RegoleScarichi.prossimi(s, 3, listOf(fallito)).first.map { it.ep })
        assertEquals(listOf(4, 5, 6), RegoleScarichi.prossimi(s, 3, listOf(fallito), riprova = setOf(fallito.chiave)).first.map { it.ep })
    }
}

class RegoleTest {
    private val segmenti = listOf(Segmento("sigla", 60.0, 150.0), Segmento("coda", 2700.0, 2900.0))

    @Test fun quandoEFinito() {
        val film = 8475.0   // left a quarter of an hour before the end: not watched
        assertFalse(RegoleScarichi.finito(film * .905, film)); assertTrue(RegoleScarichi.finito(film - 590, film)); assertTrue(RegoleScarichi.finito(1300.0, 1440.0))
        assertFalse(RegoleScarichi.finito(8000.0, film, listOf(Segmento("coda", 8100.0, 8400.0)))); assertTrue(RegoleScarichi.finito(8100.0, film, listOf(Segmento("coda", 8100.0, 8400.0))))
    }

    @Test fun siglaEProssimo() {
        assertTrue(Regole.interrotto(3100.0, 8475.0)); assertFalse(Regole.interrotto(8000.0, 8475.0)); assertFalse(Regole.interrotto(10.0, 0.0))   // a film cut at 52 minutes was marked as watched
        assertEquals(150.0, Regole.daSaltare(segmenti, 60.0)!!.fine, 0.0)
        assertNull(Regole.daSaltare(segmenti, 149.5)); assertNull(Regole.daSaltare(segmenti, 2750.0))
        assertFalse(Regole.mostraProssimo(segmenti, 2699.0, 2900.0)); assertTrue(Regole.mostraProssimo(segmenti, 2700.0, 2900.0))
        assertTrue(Regole.mostraProssimo(emptyList(), 2875.0, 2900.0)); assertFalse(Regole.mostraProssimo(emptyList(), 5.0, 0.0))
        // Senza titoli di coda conosciuti non si cambia episodio durante una scena.
        assertFalse(Regole.contoAllaRovescia(emptyList(), 2890.0, 2900.0, false)); assertTrue(Regole.contoAllaRovescia(emptyList(), 2900.0, 2900.0, true))
    }

    @Test fun iCartelliRestanoFinoAlCambio() {
        val c = listOf(Triple(60.0, 62.0, 65.0))
        assertEquals(2900L, Regole.finoAlCambio(c, 62.1)); assertEquals(0L, Regole.finoAlCambio(c, 80.0)); assertEquals(0L, Regole.finoAlCambio(emptyList(), 62.1))
    }

    @Test fun tempiDelFlusso() {
        assertEquals(0.0, Regole.scarto(false, 2281.0, 6723.0, 6723.0), 0.0)
        assertEquals(2281.0, Regole.scarto(false, 2281.0, 4442.0, 6723.0), 0.0)
        assertEquals(0.0, Regole.scarto(true, 2281.0, 4442.0, 6723.0), 0.0)
    }

    @Test fun nomiEDispositivo() {
        val n = { i: Int -> "Traccia $i" }
        assertEquals("Italiano · Dolby Digital · 5.1", Regole.nomeTraccia("Italian - Dolby Digital - 5.1 - Default", "ita", Locale.ITALIAN, 1, n))
        assertEquals("Traccia 2", Regole.nomeTraccia("", "und", Locale.ITALIAN, 2, n))
        val d = Regole.dispositivo(setOf("video/hevc", "audio/eac3", "video/dolby-vision"), true).split(",").toSet()
        assertEquals(setOf("h264", "hevc", "aac", "eac3", "pcm_s16le", "pcm_s24le", "hdr"), d)
        assertNotNull(R.string.err_video)
    }
}
