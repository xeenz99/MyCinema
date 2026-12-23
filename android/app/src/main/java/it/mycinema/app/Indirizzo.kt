package it.mycinema.app

import java.net.URI

/** Preferenze dell'app: stessi nomi delle versioni con le pagine web, così aggiornando restano indirizzo e accesso. */
object Preferenze {
    const val FILE = "mycinema"
    const val INDIRIZZO = "indirizzo"
}

private const val PORTA_PREDEFINITA = 47672

/** «192.168.1.10» → «http://192.168.1.10:47672/»; null se non è un indirizzo http valido. */
fun normalizzaIndirizzo(testo: String): String? {
    var t = testo.trim().trimEnd('/')
    if (t.isEmpty()) return null
    if (!t.contains("://")) t = "http://$t"
    val u = runCatching { URI(t) }.getOrNull() ?: return null
    val schema = u.scheme?.lowercase()
    if (schema != "http" && schema != "https" || u.host.isNullOrEmpty() || u.rawUserInfo != null || u.port == 0 || u.port > 65535) return null
    val porta = if (u.port != -1) ":${u.port}" else if (schema == "http") ":$PORTA_PREDEFINITA" else ""
    return "$schema://${u.host}$porta/"
}
