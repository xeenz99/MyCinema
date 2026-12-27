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
    // Ogni prova può cambiare anche gli oggetti annidati senza contaminare le successive.
    private val risposte = Esempi::class.java.getResource("/pc.json")!!.readText()
    fun di(nome: String): JSONObject = JSONObject(risposte).getJSONObject(nome)
    val home get() = (leggiHome(di("home")) as EsitoHome.Pronta).home
}

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class DatiTest {
    @Test fun modificheAllaSagaRestanoIsolate() {
        val film = Esempi.di("film")
        val titolo = film.getJSONObject("saga").getJSONArray("parti").getJSONObject(0)
        val originale = titolo.getString("titolo")
        titolo.put("titolo", "Modificato")
        film.remove("saga")
        val nuovo = Esempi.di("film").getJSONObject("saga").getJSONArray("parti").getJSONObject(0)
        assertEquals(originale, nuovo.getString("titolo"))
    }

    @Test fun homeCompleta() {
        val h = Esempi.home
        assertEquals(listOf("ilfaro", "nebbia", "online-film-99"), h.evidenza.map { it.id })
        assertEquals(2899, h.continua[0].punto)
        assertEquals(listOf(1, 13, 2, 1), h.continua[2].run { listOf(st, ep, stVisuale, epVisuale) })
        assertTrue(h.evidenza[2].online)
        assertEquals("titolo/film-99", h.evidenza[2].chiave)
        assertEquals(2, h.uscita[0].prossimo!!.st)
    }

    @Test fun ripreseSeparataDallaRigaHome() {
        val vecchia = Esempi.di("home")
        val o = JSONObject(vecchia.toString()).put("riprese", vecchia.getJSONArray("continua")).put("continua", org.json.JSONArray())
        val h = (leggiHome(o) as EsitoHome.Pronta).home
        assertTrue(h.continua.isEmpty())
        assertEquals(2899, h.punti.first().punto)
        assertEquals(Esempi.home.continua, Esempi.home.punti)
    }

    @Test fun ripresaLocaleDiSerieMantieneCoordinateEOrdine() {
        val s = leggiSerie(Esempi.di("serie_divisa"))
        val prima = s.stagioni[0].episodi[0]
        val dopo = s.stagioni[1].episodi[0]
        val a = Cosa.Episodio(s.base.id, prima.st, prima.ep)
        val b = Cosa.Episodio(s.base.id, dopo.st, dopo.ep)
        val vecchia = Visione(a.chiave, 300.0, 2400.0, 100.0, false)
        val nuova = Visione(b.chiave, 900.0, 2400.0, 200.0, false)
        val c = s.conRipresaLocale(listOf(nuova, vecchia)) { true }
        assertEquals(DaVedere(2, dopo.n, dopo.st, dopo.ep, true), c.daVedere)
        assertEquals(s, s.conRipresaLocale(listOf(vecchia, nuova.copy(finito = true))) { true })
        assertEquals(s, s.conRipresaLocale(listOf(vecchia, nuova.copy(pos = 0.0))) { true })
        assertEquals(s, s.conRipresaLocale(listOf(vecchia, nuova)) { it == a })
        assertEquals(DaVedere(1, prima.n, prima.st, prima.ep, true),
            s.conRipresaLocale(listOf(nuova, vecchia.copy(quando = 300.0))) { true }.daVedere)
        assertEquals(900, puntoEpisodio(b, nuova, emptyList()))
        assertEquals(0, puntoEpisodio(b, nuova.copy(finito = true), emptyList()))
        assertEquals(0, puntoEpisodio(a, nuova, emptyList()))
    }

    @Test fun homeNonPronta() {
        assertEquals(EsitoHome.DaConfigurare, leggiHome(JSONObject("""{"pronta":false,"primo_avvio":true}""")))
        assertEquals(EsitoHome.InLettura("Leggo"), leggiHome(JSONObject("""{"pronta":false,"messaggio":"Leggo","da":3}""")))
        assertEquals(EsitoHome.Guasta("disco"), leggiHome(JSONObject("""{"pronta":false,"errore":"disco"}""")))
    }

    @Test fun consigliatiSenzaIdSiApronoOnline() {
        val c = leggiScopri(Esempi.di("scopri")).consigliati.single()
        assertTrue(c.online); assertTrue(c.film)
        assertEquals("titolo/film-7", c.chiave)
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

    @Test fun indirizzi() {
        assertEquals("http://192.168.1.10:47672/", normalizzaIndirizzo(" 192.168.1.10 "))
        assertEquals("http://192.168.1.10:9000/", normalizzaIndirizzo("http://192.168.1.10:9000///"))
        assertEquals("https://pc.example.ts.net/", normalizzaIndirizzo("https://pc.example.ts.net"))
        for (v in listOf("", "ftp://x", "http://", "http://a@b.test", "file:///x", "a b")) assertNull(v, normalizzaIndirizzo(v))
    }

    @Test fun chiavi() {
        assertEquals("film/a b", chiaveDaLink("#/film/a%20b"))
        assertEquals("titolo/serie-9", chiaveDaLink("#/titolo/serie-9"))
        assertNull(chiaveDaLink("https://altro.test/"))
        for (c in listOf(Cosa.Film("x"), Cosa.Episodio("y", 1, 13))) assertEquals(c, Cosa.da(c.chiave))
        for (v in listOf(null, "", "film/", "serie/x/1", "serie/x/uno/2", "altro/x")) assertNull(v, Cosa.da(v))
    }

    @Test fun elenchiERicerca() {
        val h = Esempi.home
        val tutti = h.serie + h.anime + h.film
        assertEquals(listOf("rotaie", "laserra"), filtra(tutti, Filtro.VISTI, Ordine.NOME, null).map { it.id }.sortedDescending())
        assertEquals(listOf("drago", "nebbia"), filtra(tutti, Filtro.IN_VISIONE, Ordine.VOTO, null).map { it.id })
        assertEquals(listOf("nebbia", "laserra"), filtra(tutti, Filtro.TUTTI, Ordine.ANNO, "Dramma").map { it.id })
        assertEquals(listOf("nebbia"), cercaNellaLibreria(h, "CITTA neb").map { it.id })
        assertEquals(emptyList<Titolo>(), cercaNellaLibreria(h, "  "))
    }
}
