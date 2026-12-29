package it.mycinema.app

import android.content.Context
import android.content.Intent
import android.content.pm.PackageInfo
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import androidx.core.content.FileProvider
import org.json.JSONObject
import java.io.File
import java.security.MessageDigest

/** La versione dell'app che il PC può dare: la stessa di MyCinema sul PC. */
data class AppNuova(val versione: String, val byte: Long, val sha256: String)

/**
 * L'app si aggiorna dal PC. Qui si controlla che il file sia davvero MyCinema, più nuovo e con la stessa firma;
 * poi l'installazione la fa Android, che chiede conferma e tiene accesso, scelte e video scaricati.
 */
object AggiornaApp {
    const val MASSIMO = 100L * 1024 * 1024

    /** Lo stesso numero di build.gradle: 1.8.0-beta.38 → 10800038. null se non è una versione pubblicata. */
    fun numero(versione: String): Long? {
        val m = Regex("(\\d{1,2})\\.(\\d{1,2})\\.(\\d{1,2})(?:-(beta|rc)\\.(\\d{1,3}))?").matchEntire(versione)?.groupValues ?: return null
        val fase = when (m[4]) { "" -> 999L; "rc" -> 500L + m[5].toLong(); else -> m[5].toLong() }
        return m[1].toLong() * 10_000_000 + m[2].toLong() * 100_000 + m[3].toLong() * 1000 + fase
    }

    /** Quello che dice il PC, se è completo e più nuovo di quest'app. */
    fun leggi(risposta: JSONObject?, attuale: String): AppNuova? {
        val o = risposta?.optJSONObject("nuova") ?: return null
        val n = AppNuova(o.testo("versione"), o.optLong("byte"), o.testo("sha256"))
        val nuovo = numero(n.versione) ?: return null
        val mio = numero(attuale) ?: return null
        return n.takeIf { nuovo > mio && n.byte in 1..MASSIMO && Regex("[0-9a-f]{64}").matches(n.sha256) }
    }

    class Pacchetto(val nome: String, val codice: Long, val firme: Set<String>)

    /** Perché non va installato; null se va bene. Una firma che non si riesce a leggere la controlla comunque Android. */
    fun problema(mio: Pacchetto, nuovo: Pacchetto?, attesa: AppNuova): String? = when {
        nuovo == null -> "non è un pacchetto Android"
        nuovo.nome != mio.nome -> "è un'altra app"
        nuovo.codice != numero(attesa.versione) || nuovo.codice <= mio.codice -> "la versione non è quella attesa"
        nuovo.firme.isNotEmpty() && nuovo.firme != mio.firme -> "la firma è diversa"
        else -> null
    }

    fun file(c: Context) = File(c.cacheDir, "aggiornamento/MyCinema.apk")

    @Suppress("DEPRECATION")
    private const val VECCHIE_FIRME = PackageManager.GET_SIGNATURES
    private val FIRME = if (Build.VERSION.SDK_INT >= 28) PackageManager.GET_SIGNING_CERTIFICATES or VECCHIE_FIRME else VECCHIE_FIRME

    @Suppress("DEPRECATION")
    private fun descrivi(i: PackageInfo): Pacchetto {
        val firme = (if (Build.VERSION.SDK_INT >= 28) i.signingInfo?.apkContentsSigners else null) ?: i.signatures ?: emptyArray()
        return Pacchetto(i.packageName, if (Build.VERSION.SDK_INT >= 28) i.longVersionCode else i.versionCode.toLong(),
            firme.map { f -> MessageDigest.getInstance("SHA-256").digest(f.toByteArray()).joinToString("") { "%02x".format(it) } }.toSet())
    }

    /** null se il file si può installare. */
    fun controlla(c: Context, file: File, attesa: AppNuova): String? = problema(
        descrivi(c.packageManager.getPackageInfo(c.packageName, FIRME)), c.packageManager.getPackageArchiveInfo(file.path, FIRME)?.let(::descrivi), attesa)

    /** Apre la conferma di Android. La prima volta chiede anche il permesso di installare app da MyCinema. */
    fun installa(c: Context, file: File) = c.startActivity(conferma(FileProvider.getUriForFile(c, c.packageName + ".condivisi", file)))

    fun conferma(pacchetto: Uri): Intent = Intent(Intent.ACTION_VIEW)
        .setDataAndType(pacchetto, "application/vnd.android.package-archive")
        .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
}
