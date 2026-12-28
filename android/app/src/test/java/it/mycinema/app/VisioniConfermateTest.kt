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
