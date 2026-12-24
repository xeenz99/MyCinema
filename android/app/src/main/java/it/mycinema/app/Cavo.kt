package it.mycinema.app

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import java.security.SecureRandom
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec

/**
 * Il cavo USB: quando il PC lo prepara, una porta di questo telefono porta al server di MyCinema.
 * Prima di mandarci la sessione si controlla che dall'altra parte ci sia davvero quel PC: la porta la può aprire anche un'altra app.
 */
object Cavo {
    const val ORIGINE = "http://127.0.0.1:47673"

    fun esadecimale(b: ByteArray) = b.joinToString("") { "%02x".format(it) }
    fun impronta(sessione: String) = esadecimale(MessageDigest.getInstance("SHA-256").digest(sessione.toByteArray()))
    fun firma(impronta: String, testo: String) = esadecimale(Mac.getInstance("HmacSHA256").apply { init(SecretKeySpec(impronta.toByteArray(), "HmacSHA256")) }.doFinal(testo.toByteArray()))

    /** L'indirizzo del cavo se è collegato a questo PC, altrimenti null. Non sul filo principale. */
    fun cerca(pc: Pc, origine: String = ORIGINE): String? = runCatching {
        val chiave = impronta(pc.cookie()?.removePrefix("mc=") ?: return null)
        val n = esadecimale(ByteArray(16).also { SecureRandom().nextBytes(it) })
        val c = URL("$origine/api/cavo?n=$n&chi=${firma(chiave, "app:$n").take(32)}").openConnection() as HttpURLConnection
        try {
            c.connectTimeout = 500; c.readTimeout = 3000; c.instanceFollowRedirects = false
            if (c.responseCode != 200) return null
            val prova = JSONObject(c.inputStream.bufferedReader().use { it.readText().take(2000) }).testo("prova")
            origine.takeIf { MessageDigest.isEqual(prova.toByteArray(), firma(chiave, "pc:$n").toByteArray()) }
        } finally { c.disconnect() }
    }.getOrNull()
}

/** Il PC avvisa che il cavo è pronto, anche ad app chiusa. Nel manifesto: lo può chiamare solo chi ha il permesso di ADB. */
class CavoCollegato : BroadcastReceiver() {
    override fun onReceive(contesto: Context, intento: Intent) {
        val attesa = goAsync()
        Thread {
            try {
                SessioneApp.apri(contesto)
                val indirizzo = contesto.getSharedPreferences(Preferenze.FILE, Context.MODE_PRIVATE).getString(Preferenze.INDIRIZZO, null)
                val pc = indirizzo?.let { runCatching { Pc(it, "cavo") }.getOrNull() }
                val cavo = pc?.let { Cavo.cerca(it) }
                if (cavo != null) android.os.Handler(android.os.Looper.getMainLooper()).post { try { Scarichi.di(contesto).suCavo(pc, cavo) } finally { attesa.finish() } } else attesa.finish()
            } catch (e: Exception) { attesa.finish() }
        }.start()
    }
}
