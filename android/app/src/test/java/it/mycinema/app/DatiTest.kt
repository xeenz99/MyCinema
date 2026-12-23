package it.mycinema.app

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

/** Risposte del PC di esempio, con titoli inventati. prove_app_android.py controlla che i campi esistano davvero. */
object Esempi {
    private val tutto = JSONObject(Esempi::class.java.getResource("/pc.json")!!.readText())
    fun di(nome: String): JSONObject = tutto.getJSONObject(nome)
    val home get() = (leggiHome(di("home")) as EsitoHome.Pronta).home
}

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class DatiTest {
    @Test fun homeCompleta() {
        val h = Esempi.home
        assertEquals(listOf("ilfaro", "nebbia", "online-film-99"), h.evidenza.map { it.id })
        assertEquals(2899, h.continua[0].punto)
        assertEquals(listOf(1, 13, 2, 1), h.continua[2].run { listOf(st, ep, stVisuale, epVisuale) })
        assertTrue(h.evidenza[2].online)
        assertEquals("#/titolo/film-99", h.evidenza[2].percorsoOnline)
        assertEquals(2, h.uscita[0].prossimo!!.st)
    }

    @Test fun homeNonPronta() {
        assertEquals(EsitoHome.DaConfigurare, leggiHome(JSONObject("""{"pronta":false,"primo_avvio":true}""")))
        assertEquals(EsitoHome.InLettura("Leggo"), leggiHome(JSONObject("""{"pronta":false,"messaggio":"Leggo","da":3}""")))
        assertEquals(EsitoHome.Guasta("disco"), leggiHome(JSONObject("""{"pronta":false,"errore":"disco"}""")))
    }

    @Test fun consigliatiSenzaIdSiApronoOnline() {
        val c = leggiScopri(Esempi.di("scopri")).consigliati.single()
        assertTrue(c.online); assertTrue(c.film)
        assertEquals("#/titolo/film-7", c.percorsoOnline)
    }

    @Test fun serieDivisaSiMostraInUnModoESiGuardaNellAltro() {
        val s = leggiSerie(Esempi.di("serie_divisa"))
        assertEquals(listOf(1, 2), s.stagioni.map { it.n })
        assertEquals(1 to 2, s.stagioni[1].episodi[0].run { st to ep })
        assertEquals(DaVedere(2, 1, 1, 2, false), s.daVedere)
    }

    @Test fun campiVuotiEStrani() {
        val t = leggiTitolo(JSONObject("""{"id":"x","titolo":"X","poster":null,"voto":null,"anno":null,"percentuale":250,"azione":{}}"""))
        assertNull(t.poster); assertEquals("", t.voto); assertEquals("", t.anno); assertEquals(100, t.pct); assertNull(t.azione)
        assertThrows(RispostaInattesa::class.java) { leggiFilm(JSONObject("""{"errore":"Film non trovato"}""")) }
    }

    @Test fun formati() {
        assertEquals("S01E04", sigla(1, 4)); assertEquals("48:19", orologio(2899)); assertEquals("1:01:01", orologio(3661))
    }

    @Test fun unErrorePasseggeroNonCancellaLoSchermo() {
        assertEquals(Lettura.Pronto(1, true), dopoErrore(Lettura.Pronto(1), PcAssente(java.io.IOException())))
        assertEquals(Lettura.Assente, dopoErrore(Lettura.InCorso, PcAssente(java.io.IOException())))
        assertEquals(Lettura.ServePin, dopoErrore(Lettura.Pronto(1), PinRichiesto()))
    }

    @Test fun risveglio() {
        val p = Sveglia.pacchetto("01:23:45:67:89:AB")
        assertEquals(102, p.size); assertEquals(0xFF.toByte(), p[5]); assertEquals(1.toByte(), p[6]); assertEquals(0xAB.toByte(), p[101])
        assertEquals(listOf("255.255.255.255", "192.168.1.255"), Sveglia.destinazioni("http://192.168.1.10:47672/"))
        assertEquals(1, Sveglia.destinazioni("https://pc.example.ts.net/").size)
    }

    @Test fun indirizzoEPagineWeb() {
        assertEquals("http://192.168.1.10:47672/", MainActivity.normalizza("192.168.1.10"))
        fun p(v: String) = MainActivity.percorso(android.content.Intent().putExtra(MainActivity.EXTRA_PERCORSO, v))
        assertEquals("#/uscite", p("#/uscite"))
        for (v in listOf("https://altro.test/", "javascript:alert(1)", "//altro.test", "")) assertEquals("", p(v))
        assertFalse(MainActivity.percorso(null).isNotEmpty())
    }
}
