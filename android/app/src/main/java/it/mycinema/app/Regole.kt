package it.mycinema.app

import java.util.Locale

/** Un titolo da guardare, come lo identifica il PC. */
sealed interface Cosa {
    data class Film(val id: String) : Cosa
    data class Episodio(val serie: String, val st: Int, val ep: Int) : Cosa

    /** Forma scritta, stabile: «film/id» o «serie/id/1/4». Gli ID del PC non contengono barre. */
    val chiave get() = when (this) { is Film -> "film/$id"; is Episodio -> "serie/$serie/$st/$ep" }

    companion object {
        fun da(chiave: String?): Cosa? {
            val p = chiave?.split('/') ?: return null
            if (p.getOrNull(1).isNullOrEmpty()) return null
            return when {
                p[0] == "film" && p.size == 2 -> Film(p[1])
                p[0] == "serie" && p.size == 4 -> Episodio(p[1], p[2].toIntOrNull() ?: return null, p[3].toIntOrNull() ?: return null)
                else -> null
            }
        }
    }
}

/** Quello che serve decidere mentre un video va avanti. Senza Android: si prova da solo. */
object Regole {
    /** Quanto ancora tenere un sottotitolo che sta per sparire (ms): un po' di più, e i testi lunghi il tempo di leggerli. */
    fun tieniSottotitolo(mostratoMs: Long, lettere: Int, extra: Int): Long =
        if (extra <= 0) 0 else maxOf(extra * 1000L, lettere * 1000L / 15 - mostratoMs).coerceAtMost(4000)

    /** Una riga che sparisce adesso, ma la scena che traduce è ancora quella: quanto manca al cambio di inquadratura (ms). */
    fun finoAlCambio(cartelli: List<Triple<Double, Double, Double>>, pos: Double): Long =
        cartelli.firstOrNull { pos > it.first && kotlin.math.abs(pos - it.second) < 1 }?.let { Math.round((it.third - pos) * 1000).coerceIn(0L, 7000L) } ?: 0L

    /** Sigla o riassunto in corso; nell'ultimo secondo non si offre più di saltare. */
    /** [ultimo]: niente da vedere dopo (un film, l'ultimo episodio), quindi si offre di saltare anche i titoli di coda. */
    fun daSaltare(segmenti: List<Segmento>, pos: Double, ultimo: Boolean = false) =
        segmenti.firstOrNull { (it.tipo == "sigla" || it.tipo == "riassunto" || ultimo && it.tipo == "coda") && pos >= it.inizio && pos < it.fine - 1 }

    /** Dopo i titoli non c'è più niente: saltarli vuol dire aver finito. */
    fun allaFine(s: Segmento, durata: Double) = s.tipo == "coda" && durata > 0 && durata - s.fine < 15

    /** I tre comandi del riquadro: il terzo diventa «Salta» o «Prossimo episodio» quando serve. */
    fun comandiRiquadro(inPausa: Boolean, salta: Boolean, prossimo: Boolean, risposte: Int = 0): List<String> =
        if (risposte > 0) listOf("torna", "si").takeLast(risposte) else listOf("indietro", if (inPausa) "play" else "pausa", if (salta) "salta" else if (prossimo) "prossimo" else "avanti")

    /** La carta del prossimo episodio: ai titoli di coda, se il PC li conosce, altrimenti negli ultimi 30 secondi. */
    fun mostraProssimo(segmenti: List<Segmento>, pos: Double, durata: Double): Boolean {
        if (durata <= 0 || pos >= durata) return durata > 0
        val coda = segmenti.firstOrNull { it.tipo == "coda" }
        return if (coda != null) pos >= coda.inizio else durata - pos <= 30
    }

    /** Il video si è fermato lontano dalla fine: non vale come visto. */
    fun interrotto(pos: Double, durata: Double) = durata > 0 && pos < durata * .9

    /** Il conto alla rovescia parte ai titoli di coda o a video finito, mai durante una scena. */
    fun contoAllaRovescia(segmenti: List<Segmento>, pos: Double, durata: Double, finito: Boolean): Boolean =
        finito || segmenti.any { it.tipo == "coda" && pos >= it.inizio && pos < it.fine }

    /** Un flusso convertito può avere i tempi del titolo intero o partire già dal punto di ripresa. */
    fun scarto(diretto: Boolean, da: Double, flusso: Double, titolo: Double): Double =
        if (!diretto && da > 0 && titolo > 0 && flusso > 0 && Math.abs(flusso - (titolo - da)) < Math.abs(flusso - titolo)) da else 0.0

    /** «Italian - Dolby Digital - 5.1 - Default» → «Italiano · Dolby Digital · 5.1», nella lingua dell'app. */
    /** Dopo una pausa lunga si ricomincia qualche secondo prima: la stessa regola di core/riprese.py. */
    fun indietro(fermo: Long) = when { fermo < 300 -> 0; fermo < 3600 -> 5; fermo < 86400 -> 10; else -> 20 }

    fun nomeTraccia(nome: String, lingua: String, locale: Locale, numero: Int, traccia: (Int) -> String): String {
        val codice = lingua.takeIf { it.isNotEmpty() && it != "und" }
        val esteso = codice?.let { Locale.forLanguageTag(it) }?.takeIf { it.language.isNotEmpty() }?.getDisplayLanguage(locale)
            ?.takeIf { it.isNotEmpty() && !it.equals(codice, true) }
        val inglese = codice?.let { Locale.forLanguageTag(it).getDisplayLanguage(Locale.ENGLISH) }
        val uguali = listOfNotNull(esteso, inglese, codice).map { it.lowercase() }
        val parti = nome.split(" - ").map { it.trim() }.filter { it.isNotEmpty() && it.lowercase() !in uguali && it.lowercase() !in listOf("default", "predefinito") }
        val inizio = esteso?.replaceFirstChar { it.titlecase(locale) }
        return (listOfNotNull(inizio) + parti).joinToString(" · ").ifEmpty { codice ?: traccia(numero) }
    }

    /** Messaggi del PC che hanno un testo chiaro nelle due lingue; gli altri sono tecnici. */
    fun errore(messaggio: String): Int = when {
        "contemporanee" in messaggio -> R.string.err_limit
        "FFmpeg" in messaggio || "in tempo" in messaggio -> R.string.err_pc
        else -> R.string.err_video
    }

    private val VIDEO = mapOf("video/avc" to "h264", "video/hevc" to "hevc", "video/av01" to "av1", "video/x-vnd.on2.vp9" to "vp9", "video/x-vnd.on2.vp8" to "vp8", "video/mp4v-es" to "mpeg4", "video/mpeg2" to "mpeg2video")
    private val AUDIO = mapOf("audio/mp4a-latm" to "aac", "audio/ac3" to "ac3", "audio/eac3" to "eac3", "audio/opus" to "opus", "audio/flac" to "flac", "audio/mpeg" to "mp3", "audio/vorbis" to "vorbis",
        "audio/vnd.dts" to "dts", "audio/true-hd" to "truehd", "audio/alac" to "alac")
    /** Da ciò che Android dice di saper decodificare ai nomi usati dal PC. PCM non passa da un decodificatore. */
    fun dispositivo(tipi: Set<String>, hdr: Boolean): String {
        val voci = (VIDEO + AUDIO).filterKeys { it in tipi }.values.toMutableSet()
        voci += listOf("h264", "aac", "pcm_s16le", "pcm_s24le")
        if (hdr) voci += "hdr"
        return voci.joinToString(",")
    }
}
