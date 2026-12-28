package it.mycinema.app

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.nio.file.Files

@RunWith(RobolectricTestRunner::class)
class VisioniConfermateTest {
    private val a = "a".repeat(64)
    private val b = "b".repeat(64)
    private val h = "c".repeat(64)
    private fun risposta(rev: Long, pos: Int, scope: String = a, hash: String = h): JSONObject =
        JSONObject().put("ok", true).put("riprova", JSONArray())
            .put("recupero", JSONObject().put("versione", 1).put("ambito", scope).put("revisione", rev).put("impronta", hash))
            .put("riprese", JSONArray().put(JSONObject().put("film", "prova").put("pos", pos)
                .put("durata", 3600).put("quando", 100).put("finito", false)))

    @Test fun conservaUnaGenerazionePerAmbito() {
        val dir = Files.createTempDirectory("resume-confirmed").toFile()
        try {
            val f = dir.resolve("confermate.json")
            assertTrue(VisioniConfermate(f).conserva(risposta(1, 1200)))
            assertTrue(VisioniConfermate(f).conserva(risposta(2, 600)))
            val prima = f.readText()
            assertFalse(VisioniConfermate(f).conserva(risposta(1, 1200)))
            assertFalse(VisioniConfermate(f).conserva(risposta(2, 900, hash = b)))
            assertEquals(prima, f.readText())
            assertTrue(VisioniConfermate(f).conserva(risposta(2, 600)))
            assertTrue(VisioniConfermate(f).conserva(risposta(1, 50, scope = b)))
            val d = JSONObject(f.readText())
            assertEquals(2, d.length())
            assertEquals(600, d.getJSONObject(a).getJSONArray("voci").getJSONObject(0).getInt("pos"))
            assertEquals(50, d.getJSONObject(b).getJSONArray("voci").getJSONObject(0).getInt("pos"))
            assertTrue(VisioniConfermate(f).conserva(JSONObject())) // old PC
        } finally { dir.deleteRecursively() }
    }

    @Test fun scambiaSoloLaRicevutaDellAmbitoAttivo() {
        val dir = Files.createTempDirectory("resume-scope").toFile()
        try {
            val f = dir.resolve("confermate.json")
            val store = VisioniConfermate(f)
            assertFalse(store.haCopie())
            assertTrue(store.conserva(risposta(5, 600, scope = a)))
            assertTrue(store.conserva(risposta(7, 1200, scope = b)))
            val prima = f.readText()
            assertTrue(store.haCopie())
            val corpo = JSONObject().put("voci", JSONArray().put(JSONObject().put("film", "offline").put("quando", 123)))
            val voci = corpo.getJSONArray("voci").toString()
            fun scoperta(scope: Any) = JSONObject().put("ok", true).put("recupero_ambito", scope)
            assertTrue(store.preparaAmbito(scoperta(a), corpo))
            val ricevuta = corpo.getJSONObject("recupero_precedente")
            assertEquals(4, ricevuta.length())
            assertEquals(a, ricevuta.getString("ambito"))
            assertEquals(5L, ricevuta.getLong("revisione"))
            assertEquals(voci, corpo.getJSONArray("voci").toString())
            assertFalse(store.confermaAmbito(corpo, JSONObject().put("ok", true)))
            assertFalse(store.confermaAmbito(corpo, risposta(8, 900, scope = b)))
            assertTrue(store.confermaAmbito(corpo, risposta(6, 900, scope = a)))
            val altro = JSONObject()
            assertTrue(store.preparaAmbito(scoperta(b), altro))
            assertEquals(7L, altro.getJSONObject("recupero_precedente").getLong("revisione"))
            val nuovo = JSONObject()
            assertTrue(store.preparaAmbito(scoperta(h), nuovo))
            assertEquals(h, nuovo.getString("recupero_ambito"))
            assertFalse(nuovo.has("recupero_precedente"))
            assertFalse(store.preparaAmbito(scoperta(JSONObject.NULL), JSONObject()))
            assertTrue(store.preparaAmbito(JSONObject().put("ok", true), JSONObject()))
            assertEquals(prima, f.readText())
            f.writeText("rotto")
            assertFalse(store.preparaAmbito(scoperta(a), JSONObject()))
        } finally { dir.deleteRecursively() }
    }

    @Test fun nonSovrascriveRegistroIlleggibileONonValido() {
        val dir = Files.createTempDirectory("resume-confirmed-invalid").toFile()
        try {
            val f = dir.resolve("confermate.json")
            f.writeText("rotto")
            assertFalse(VisioniConfermate(f).conserva(risposta(1, 1200)))
            assertEquals("rotto", f.readText())
            f.delete()
            assertFalse(VisioniConfermate(f).conserva(risposta(1, -1)))
            assertFalse(f.exists())
            val blocked = dir.resolve("file")
            blocked.writeText("blocked")
            assertFalse(VisioniConfermate(blocked.resolve("confermate.json")).conserva(risposta(1, 1)))
        } finally { dir.deleteRecursively() }
    }
}
