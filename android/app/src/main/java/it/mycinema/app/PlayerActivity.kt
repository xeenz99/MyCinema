@file:androidx.annotation.OptIn(UnstableApi::class)

package it.mycinema.app

import android.app.AlertDialog
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.PictureInPictureParams
import android.app.RemoteAction
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.ActivityInfo
import android.content.res.Configuration
import android.graphics.Bitmap
import android.graphics.drawable.Icon
import android.hardware.display.DisplayManager
import android.media.AudioManager
import android.media.MediaCodecList
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.SystemClock
import android.util.Rational
import android.view.Display
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.displayCutout
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.content.ContextCompat
import androidx.core.graphics.drawable.toBitmap
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.common.MediaItem
import androidx.media3.common.MediaMetadata
import androidx.media3.common.MimeTypes
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.common.text.CueGroup
import androidx.media3.common.text.Cue
import androidx.media3.common.TrackSelectionOverride
import androidx.media3.common.util.UnstableApi
import androidx.media3.datasource.DefaultDataSource
import androidx.media3.datasource.okhttp.OkHttpDataSource
import androidx.media3.exoplayer.DefaultLoadControl
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.source.DefaultMediaSourceFactory
import androidx.media3.session.MediaSession
import androidx.media3.ui.AspectRatioFrameLayout
import androidx.media3.ui.PlayerNotificationManager
import androidx.media3.ui.PlayerView
import androidx.media3.ui.SubtitleView
import coil.ImageLoader
import coil.request.ImageRequest
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeout
import okhttp3.OkHttpClient
import org.json.JSONObject
import java.util.Locale
import java.util.concurrent.TimeUnit

/** Il player: legge i file come sono quando il telefono può, dal PC o dalla memoria del telefono. */
class PlayerActivity : ComponentActivity(), PlayerInAscolto {
    private val prefs by lazy { getSharedPreferences(Preferenze.FILE, MODE_PRIVATE) }
    private val scarichi by lazy { Scarichi.di(this) }
    private val visioni by lazy { Visioni.di(this) }
    private val ambito = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private lateinit var player: ExoPlayer
    private lateinit var vista: PlayerView
    private var sessioneMedia: MediaSession? = null
    private var notifica: PlayerNotificationManager? = null
    private val comandiSistema = ComandiSistema({ if (iniziato) vai(posizione() + it) }, { if (iniziato) Ascolto.sveglio = true; if (iniziato) vaiAlProssimo(finito = stato.prossimo != null || RegoleScarichi.finito(posizione(), durata(), segmenti())) })
    private var pc: Pc? = null

    private var cosa: Cosa? = null
    private var nome = ""
    private var video: Video? = null
    private var locale: Scaricato? = null
    private var scarto = 0.0
    private var iniziato = false
    private var sequenza = 0L
    private var apertura: Job? = null
    private var lavoroAnteprime: Job? = null
    private var richiestaAnteprime = RichiestaAnteprime()
    private var orologioComandi: Job? = null
    private var annullatoProssimo = false
    private var conto = 0
    private val sigleSaltate = mutableSetOf<Double>()
    private var riprovato = false
    private var copertina: Bitmap? = null
    private var regolando: Float? = null

    private var stato by mutableStateOf(StatoPlayer(""))
    private var foroFuori by mutableStateOf(true)
    private var aspetto by mutableStateOf(0f)

    override fun attachBaseContext(base: Context) = super.attachBaseContext(conLingua(base))

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        aperti++
        WindowCompat.setDecorFitsSystemWindows(window, false)
        volumeControlStream = AudioManager.STREAM_MUSIC
        pc = prefs.getString(Preferenze.INDIRIZZO, null)?.let { runCatching { Pc(it, versioneApp()) }.getOrNull() }
        foroFuori = prefs.getBoolean("player_foro_fuori", true)
        creaPlayer()
        Ascolto.player(this)
        ContextCompat.registerReceiver(this, dalRiquadro, IntentFilter(RIQUADRO), ContextCompat.RECEIVER_NOT_EXPORTED)
        setContent {
            val immagini = remember { caricatore(this, pc) }
            @Suppress("DEPRECATION")
            Tema { CompositionLocalProvider(coil.compose.LocalImageLoader provides immagini, LocalImmagine provides { percorso -> pc?.immagine(percorso) }) {
                LaunchedEffect(stato.comandi) {   // coi comandi davanti le scritte stanno sopra la barra
                    vista.subtitleView?.animate()?.translationY(if (stato.comandi) -92 * resources.displayMetrics.density else 0f)?.setDuration(180)
                }
                BackHandler { if (stato.pannello != null) stato = stato.copy(pannello = null) else if (stato.bloccato) mostraComandi() else esci() }
                val foro = WindowInsets.displayCutout
                val densita = LocalDensity.current
                val verso = LocalLayoutDirection.current
                val bordi = Bordi(foro.getLeft(densita, verso), foro.getTop(densita), foro.getRight(densita, verso), foro.getBottom(densita))
                var schermo by remember { mutableStateOf(IntSize.Zero) }
                Box(Modifier.fillMaxSize().background(Color.Black).onSizeChanged { schermo = it }) {
                    val fuori = foroFuori && !inRiquadro && coperta(stato.formato, aspetto, schermo.width, schermo.height, bordi)
                    AndroidView({ vista }, Modifier.fillMaxSize().then(if (fuori) with(densita) { bordi.pari().let { Modifier.padding(it.sinistra.toDp(), it.alto.toDp(), it.destra.toDp(), it.basso.toDp()) } } else Modifier))
                    if (inRiquadro) chiesta?.let { DomandaRiquadro(it) }
                    if (!inRiquadro) ComandiPlayer(stato.copy(foroFuori = foroFuori.takeIf { bordi != Bordi() }), gesti)
                }
            } }
        }
        val quale = savedInstanceState ?: intent.extras
        apriDa(quale?.getString(COSA), quale?.getString(NOME).orEmpty(), quale?.getDouble(POSIZIONE, -1.0)?.takeIf { it >= 0 })
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        val nuova = intent.getStringExtra(COSA) ?: return   // tocco sulla notifica
        val da = intent.getDoubleExtra(POSIZIONE, -1.0).takeIf { it >= 0 }
        if (Cosa.da(nuova) == cosa && stato.errore == null) { if (da != null && iniziato) vai(da); return }
        setIntent(intent)
        lascia { apriDa(nuova, intent.getStringExtra(NOME).orEmpty(), da) }
    }

    private fun apriDa(chiave: String?, titolo: String, posizione: Double?) {
        val c = Cosa.da(chiave) ?: return finish()
        if (c != cosa) { linguaAudio = null; soloConversione = false; ridotta = 0.0 }   // un errore o la rete lenta valgono per quel video soltanto
        cosa = c
        nome = titolo
        riprovato = false
        sigleSaltate.clear()
        dorme = false
        origine = null
        visione++
        apri(posizione, null)
    }

    /** The scope this viewing belongs to. Decided at its start and kept when the same video is opened again for a fault, a track or the quality. */
    private var origine: String? = null
    private var visione = 0

    private fun origineDellaCopia(s: Scaricato) {
        if (origine != null) return
        origine = s.ambito
        val p = pc ?: return
        if (Ambiti.valido(s.ambito)) return
        // Downloaded before scopes were recorded: only the PC reachable now, at the start, can say whose viewing this is.
        val questa = visione
        ambito.launch { val a = Ambiti.scopri(p, aperto = true); if (questa == visione && Ambiti.valido(a)) origine = a }
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        outState.putString(COSA, cosa?.chiave)
        outState.putString(NOME, nome)
        if (iniziato) outState.putDouble(POSIZIONE, posizione())
    }

    // ------------------------------------------------------------ player
    private fun creaPlayer() {
        val rete = ReteCasa.adatta(OkHttpClient.Builder(), pc?.let { java.net.URL(it.origine).host }.orEmpty()).followRedirects(false).followSslRedirects(false).connectTimeout(8, TimeUnit.SECONDS).readTimeout(60, TimeUnit.SECONDS)
            // La sessione va solo al PC, e segue un accesso rifatto nel frattempo.
            .addInterceptor { catena ->
                val r = catena.request().newBuilder()
                pc?.takeIf { catena.request().url.toString().startsWith(it.origine + "/") }?.intestazioni()?.forEach { (k, v) -> r.header(k, v) }
                catena.proceed(r.build())
            }.build()
        val sorgenti = DefaultDataSource.Factory(this, OkHttpDataSource.Factory(rete))
        player = ExoPlayer.Builder(this, LettoriConScarto(this, scartoSubUs).setEnableDecoderFallback(true), DefaultMediaSourceFactory(sorgenti))
            .setAudioAttributes(AudioAttributes.Builder().setUsage(C.USAGE_MEDIA).setContentType(C.AUDIO_CONTENT_TYPE_MOVIE).build(), true)
            .setHandleAudioBecomingNoisy(true)
            // Un minuto e mezzo avanti: la rete di casa ha buchi, ma un film 4K non deve riempire la memoria.
            .setLoadControl(DefaultLoadControl.Builder().setBufferDurationsMs(30_000, 90_000, 1_500, 3_000).build())
            .setSeekBackIncrementMs(prefs.getInt("pc_salto", 10) * 1000L).setSeekForwardIncrementMs(prefs.getInt("pc_salto", 10) * 1000L).build()
        player.addListener(ascolto)
        vista = PlayerView(this).apply {
            useController = false
            keepScreenOn = false
            setShutterBackgroundColor(android.graphics.Color.BLACK)
            this.player = this@PlayerActivity.player
        }
        player.addListener(calma)   // dopo la vista: lei toglie il sottotitolo, questo lo rimette ancora per un po'
        val torna = PendingIntent.getActivity(this, 21, Intent(this, PlayerActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        sessioneMedia = MediaSession.Builder(this, player).setSessionActivity(torna).setCallback(comandiSistema).build().also { comandiSistema.collega(this, it) }
        getSystemService(NotificationManager::class.java).createNotificationChannel(NotificationChannel(CANALE, getString(R.string.player), NotificationManager.IMPORTANCE_LOW))
        notifica = PlayerNotificationManager.Builder(this, NOTIFICA, CANALE).setSmallIconResourceId(R.drawable.ic_play)
            .setMediaDescriptionAdapter(object : PlayerNotificationManager.MediaDescriptionAdapter {
                override fun getCurrentContentTitle(player: Player): CharSequence = nome
                override fun createCurrentContentIntent(player: Player) = torna
                override fun getCurrentContentText(player: Player): CharSequence? = null
                override fun getCurrentLargeIcon(player: Player, callback: PlayerNotificationManager.BitmapCallback) = copertina
            }).build().apply {
                setMediaSessionToken(sessioneMedia!!.platformToken)
                setUseNextAction(false); setUsePreviousAction(false); setUseStopAction(false)
                setUseRewindActionInCompactView(true); setUseFastForwardActionInCompactView(true)
            }
    }

    private val ascolto = object : Player.Listener {
        override fun onPlaybackStateChanged(s: Int) {
            aggiorna()
            if (s == Player.STATE_BUFFERING) scatto()
            if (s == Player.STATE_READY && !iniziato) {
                val v = video
                scarto = if (v == null) 0.0 else Regole.scarto(v.diretto, v.posizione, player.duration.coerceAtLeast(0) / 1000.0, v.durata)
                // Il flusso parte già dal punto di ripresa: la posizione chiesta era in tempi del titolo intero.
                if (scarto > 0) player.seekTo(0)
                iniziato = true
                mosso = android.os.SystemClock.elapsedRealtime()
                riprovato = false
                manda()
            }
        }
        // Pausa dalla notifica o dalle cuffie: i comandi devono esserci come con la pausa sullo schermo.
        override fun onPlayWhenReadyChanged(avviato: Boolean, motivo: Int) { if (iniziato) mostraComandi() }
        override fun onIsPlayingChanged(inCorso: Boolean) {
            vista.keepScreenOn = inCorso
            if (inCorso) fermoDa = 0L else if (iniziato && fermoDa == 0L) fermoDa = android.os.SystemClock.elapsedRealtime()
            aggiorna()
            if (iniziato) { manda(); Ascolto.novita() }
            if (inCorso) mostraComandi()
            aggiornaRiquadro()
        }
        override fun onPositionDiscontinuity(vecchia: Player.PositionInfo, nuova: Player.PositionInfo, motivo: Int) {
            if (motivo == Player.DISCONTINUITY_REASON_SEEK) mosso = android.os.SystemClock.elapsedRealtime()
            if (motivo == Player.DISCONTINUITY_REASON_SEEK && iniziato) { conto = 0; manda() }
        }
        override fun onVideoSizeChanged(m: androidx.media3.common.VideoSize) {
            aspetto = if (m.height > 0) m.width * m.pixelWidthHeightRatio / m.height else 0f
            aggiornaRiquadro()
        }
        override fun onTracksChanged(t: androidx.media3.common.Tracks) { accendiForzati(); aggiornaTracce() }
        override fun onPlayerError(e: PlaybackException) {
            val qui = if (iniziato) posizione() else video?.posizione
            Registro.scrivi("video: " + e.errorCodeName + " a " + (qui ?: 0.0).toInt() + " s, " + (if (locale != null) "sul telefono" else if (video?.diretto == true) "diretto" else "preparato dal PC"))
            // Un colpo solo in automatico: rete caduta, sessione scaduta o file non leggibile come dichiarato.
            if (!riprovato && locale == null) {
                riprovato = true
                val rete = e.errorCode in 2000..2999
                if (!rete) soloConversione = true
                lascia(tieni = qui) { apri(qui, audioScelto) }
            } else stato = stato.copy(errore = getString(if (locale == null && e.errorCode in 2000..2999) R.string.offline_title else R.string.err_video), caricamento = false)
        }
    }

    /** Dopo un errore di decodifica si chiede al PC un video che ogni telefono legge. */
    private var soloConversione = false
    private var audioScelto: Int? = null
    /** Scelta a mano: vale finché guardi questo video. Il prossimo riparte sempre nella lingua dell'app. */
    private var linguaAudio: String? = null

    /** «auto», «originale» o i Mbit/s scelti a mano: la scelta a mano vince sempre. */
    private fun qualita() = prefs.getString("player_qualita", "auto") ?: "auto"
    private var ridotta = 0.0
    private var mosso = 0L
    private var scattato = 0L
    private fun cambiaQualita(q: String) { prefs.edit().putString("player_qualita", q).apply(); ridotta = 0.0; val qui = posizione(); lascia(tieni = qui) { apri(qui, audioScelto) } }

    /** La scorta è finita mentre si guardava (non dopo l'avvio o un salto): se la rete non regge si continua più leggeri, dallo stesso punto. */
    private fun scatto() {
        val ora = android.os.SystemClock.elapsedRealtime()
        val p = pc ?: return; val c = cosa ?: return
        if (!iniziato || locale != null || !player.playWhenReady || ora - mosso < 8000 || ora - scattato < 5000) return
        scattato = ora
        val banda = video?.banda ?: 0.0
        ambito.launch {
            val meno = try { p.scatto(c, posizione(), banda) } catch (e: CancellationException) { throw e } catch (e: Exception) { null } ?: return@launch
            if (c != cosa || qualita() != "auto" || !iniziato) return@launch
            ridotta = meno
            android.widget.Toast.makeText(this@PlayerActivity, R.string.quality_reduced, android.widget.Toast.LENGTH_LONG).show()
            val qui = posizione()
            lascia(tieni = qui) { apri(qui, audioScelto) }
        }
    }

    private fun annullaAnteprime() {
        richiestaAnteprime.chiudi()
        lavoroAnteprime?.cancel()
        lavoroAnteprime = null
        richiestaAnteprime = RichiestaAnteprime()
    }

    private fun richiediAnteprime() {
        val c = cosa ?: return
        val p = pc ?: return
        if (locale != null || video == null || isFinishing) return
        val richiesta = richiestaAnteprime
        if (!richiesta.inizia(SystemClock.elapsedRealtime())) return
        lavoroAnteprime = ambito.launch {
            var a: Anteprime? = null
            try {
                a = p.anteprime(c)
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) { /* seek does not require previews */ }
            finally {
                val valida = richiesta.termina(SystemClock.elapsedRealtime(), a != null)
                if (valida && richiestaAnteprime === richiesta && cosa == c && video != null && locale == null && !isFinishing)
                    stato = stato.copy(anteprime = a)
            }
        }
    }

    private fun apri(da: Double?, audio: Int?) {
        val c = cosa ?: return
        apertura?.cancel()
        annullaAnteprime()
        player.stop()
        player.clearMediaItems()
        video = null
        iniziato = false
        scarto = 0.0
        conto = 0
        annullatoProssimo = false
        audioScelto = audio
        stato = StatoPlayer(nome, caricamento = true, velocita = stato.velocita, formato = prefs.getInt("player_formato", 0), saltaDaSolo = prefs.getBoolean("player_salta_sigle", prefs.getBoolean("pc_salta_sigle", false)), salto = prefs.getInt("pc_salto", 10), orizzontale = prefs.getBoolean("player_orizzontale", true), pip = pipDisponibile())
        applicaFormato()
        orientamento()
        locale = scarichi.pronto(c)
        locale?.let { s ->
            origineDellaCopia(s)
            player.trackSelectionParameters = preferenzeTracce()
            applicaSottotitoli(null)
            val inizio = da ?: s.posizione.takeIf { !RegoleScarichi.finito(it, s.durata) } ?: 0.0
            avvia(MediaItem.Builder().setUri(Uri.fromFile(scarichi.file(s))).setMediaMetadata(dati()).build(), inizio)
            return
        }
        val p = pc ?: return finish()
        apertura = ambito.launch {
            try {
                val dispositivo = if (soloConversione) "h264,aac" else dispositivo()
                val v = p.video(c, dispositivo, lato(), da, audio, soloConversione, linguaAudio, qualita(), ridotta)
                video = v
                if (origine == null) origine = v.ambito
                // Le scelte del PC valgono anche per i video scaricati. Le sigle: qui può essere stato deciso altro.
                prefs.edit().putInt("pc_salto", v.salto).putInt("pc_prossimo_dopo", v.prossimoDopo).putBoolean("pc_salta_sigle", v.saltaSigle).putBoolean("pc_torna_indietro", v.tornaIndietro).apply()
                stato = stato.copy(salto = v.salto, saltaDaSolo = prefs.getBoolean("player_salta_sigle", v.saltaSigle))
                if (v.diretto) prefs.edit().putInt("sottotitoli_extra", v.extraSottotitoli).apply()   // vale anche per i video scaricati
                if (v.segmenti.isEmpty()) launch { val s = runCatching { p.segmenti(c) }.getOrNull().orEmpty(); if (s.isNotEmpty() && video === v) video = v.copy(segmenti = s) }
                caricaCopertina(p, v.copertina)
                richiediAnteprime()
                val m = MediaItem.Builder().setUri(p.origine + v.flusso).setMediaMetadata(dati())
                if (!v.diretto) {
                    m.setMimeType(MimeTypes.APPLICATION_M3U8)
                }
                m.setSubtitleConfigurations((if (v.diretto) v.esterni else v.sottotitoli + v.esterni).map { t ->
                    MediaItem.SubtitleConfiguration.Builder(Uri.parse(p.origine + t.url)).setMimeType(MimeTypes.TEXT_VTT).setLanguage(t.lingua.ifEmpty { null }).setLabel(t.nome.ifEmpty { null }).setId("sub${t.indice}").build()
                })
                player.trackSelectionParameters = preferenzeTracce()
                applicaSottotitoli(v.scartoSub)
                avvia(m.build(), da ?: v.posizione)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                stato = stato.copy(caricamento = false, errore = getString(when (e) { is PcAssente -> R.string.offline_title; is PinRichiesto -> R.string.pin_help; else -> Regole.errore(e.message.orEmpty()) }))
            }
        }
    }

    /** Fermo in orizzontale, oppure come sta il telefono, anche con la rotazione di Android spenta. */
    private fun orientamento() {
        requestedOrientation = if (stato.orizzontale) ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE else ActivityInfo.SCREEN_ORIENTATION_FULL_SENSOR
    }

    private fun avvia(m: MediaItem, da: Double) {
        player.setMediaItem(m, (da * 1000).toLong())
        player.setPlaybackSpeed(stato.velocita)
        player.playWhenReady = true
        player.prepare()
        notifica?.setPlayer(player)
        sessioneMedia?.let { comandiSistema.aggiorna(this, it, stato.salto, prossimo() != null) }
        battito()
    }

    private fun dati() = MediaMetadata.Builder().setTitle(nome).setArtist("CineFresh").build()
    private fun durata(): Double = (video?.durata ?: 0.0).takeIf { it > 0 } ?: (player.duration.takeIf { it != C.TIME_UNSET && it > 0 } ?: 0L) / 1000.0
    private fun posizione(): Double = scarto + player.currentPosition / 1000.0
    private fun segmenti() = video?.segmenti ?: locale?.segmenti ?: emptyList()

    // ------------------------------------------------------------ avanzamento
    private var battito: Job? = null
    private fun battito() {
        battito?.cancel()
        battito = ambito.launch {
            var giri = 0
            while (true) {
                delay(500)
                aggiorna()
                giri++
                if (iniziato && giri % 20 == 0) manda()   // ogni 10 s: gli altri dispositivi riprendono quasi dallo stesso punto
                if (iniziato && giri % 2 == 0) controllaProssimo()
            }
        }
    }

    private fun aggiorna() {
        val pos = if (iniziato) posizione() else stato.posizione
        val salta = if (iniziato) Regole.daSaltare(segmenti(), pos, prossimo() == null) else null
        if (salta != null && salta.tipo != "coda" && stato.saltaDaSolo && sigleSaltate.add(salta.inizio)) return vai(salta.fine)
        val attesa = player.playbackState == Player.STATE_BUFFERING || (!iniziato && stato.errore == null)
        stato = stato.copy(inPausa = !player.playWhenReady, caricamento = attesa, posizione = pos, durata = durata(),
            salta = salta?.let { getString(when (it.tipo) { "sigla" -> R.string.skip_intro; "coda" -> R.string.skip_credits; else -> R.string.skip_recap }) },
            haProssimo = prossimo() != null, finisce = finisce(pos), diretto = if (locale != null) null else video?.diretto, qualita = if (locale != null) null else qualita(), banda = video?.banda ?: 0.0, misuraFile = video?.misuraFile.orEmpty())
        val comandi = comandiRiquadro().joinToString()
        if (comandi != riquadroCon) { riquadroCon = comandi; aggiornaRiquadro() }
    }

    /** A che ora finisce, contando pausa, salti e velocità. */
    private fun finisce(pos: Double): String? {
        val resta = (durata() - pos) / stato.velocita
        if (!iniziato || resta <= 0) return null
        return getString(R.string.ends_at, android.text.format.DateFormat.getTimeFormat(this).format(java.util.Date(System.currentTimeMillis() + (resta * 1000).toLong())))
    }

    private fun prossimo(): ProssimoVideo? = video?.prossimo ?: (cosa as? Cosa.Episodio)?.let { c ->
        if (locale == null) null else scarichi.elenco.mapNotNull { s -> (s.cosa as? Cosa.Episodio)?.takeIf { it.serie == c.serie && s.stato == Scaricato.Stato.PRONTO && (it.st > c.st || it.st == c.st && it.ep > c.ep) } }
            .minWithOrNull(compareBy({ it.st }, { it.ep }))?.let { ProssimoVideo(it.st, it.ep, if (it.st == c.st && it.ep == c.ep + 1 || it.st == c.st + 1 && it.ep == 1) 0 else -1) }   // dal telefono non si sa quanti siano
    }

    /** Il flusso si è chiuso lontano dalla fine (PC riavviato, rete caduta): non è finito, si riprende da lì. */
    private fun interrotto() {
        val qui = posizione()
        if (locale != null || kotlin.math.abs(qui - interrottoA) < 30) {
            interrottoA = -100.0
            lascia(tieni = qui) { stato = stato.copy(errore = getString(if (locale == null) R.string.offline_title else R.string.err_video), caricamento = false) }
        } else {
            interrottoA = qui
            lascia(tieni = qui) { apri(qui, audioScelto) }
        }
    }
    private var interrottoA = -100.0

    private fun controllaProssimo() {
        val p = prossimo()
        val finito = player.playbackState == Player.STATE_ENDED
        if (finito && Regole.interrotto(posizione(), durata())) return interrotto()
        if (p == null || annullatoProssimo) { if (stato.prossimo != null) stato = stato.copy(prossimo = null); if (finito) esci(); return }
        val etichetta = getString(R.string.next_episode) + " " + sigla(p.st, p.ep) + if (p.saltati > 0) " · " + getString(R.string.missing_count_before, p.saltati) else ""
        val dopo = if (p.saltati != 0) 0 else prefs.getInt("pc_prossimo_dopo", 10)
        when {
            dopo > 0 && Regole.contoAllaRovescia(segmenti(), posizione(), durata(), finito) -> {
                if (!player.isPlaying && !finito) return
                conto++
                if (conto > dopo) return vaiAlProssimo()
                stato = stato.copy(prossimo = getString(R.string.next_in, etichetta, dopo - conto + 1))
            }
            Regole.mostraProssimo(segmenti(), posizione(), durata()) -> stato = stato.copy(prossimo = etichetta)
            else -> { conto = 0; if (stato.prossimo != null) stato = stato.copy(prossimo = null) }
        }
    }

    /** Annota dove siamo sul telefono e lo dice a MyCinema, che lo passa agli altri dispositivi. Senza PC partirà dopo. */
    private fun manda(aperto: Boolean = true, fino: Double? = null) {
        val c = cosa ?: return
        val pos = fino ?: posizione()
        // Fermi sullo stesso punto non è una visione nuova: chi intanto è andato avanti altrove ha ragione lui.
        if (!dorme && annotato?.let { (chi, dove) -> chi == c.chiave && kotlin.math.abs(dove - pos) < .5 } != true) {
            visioni.annota(c, pos, durata(), RegoleScarichi.finito(pos, durata(), segmenti()), ambito = origine.orEmpty())
            annotato = c.chiave to pos
        }
        val p = pc ?: return
        val inCorso = aperto && player.isPlaying
        (if (aperto) ambito else CHIUSURE).launch { if (!visioni.sincronizza(p, inCorso, aperto) && !aperto) Avvisi.inviaDopo(applicationContext) }
        val v = video?.takeIf { it.sessione.isNotEmpty() && aperto } ?: return
        val n = ++sequenza; val pausa = !player.playWhenReady
        ambito.launch {
            val viva = try { p.avanzamento(v.sessione, pos, pausa, n) } catch (e: CancellationException) { throw e } catch (e: Exception) { return@launch }
            // Conversione scaduta (telefono fermo a lungo): alla ripresa serve un video nuovo.
            if (!viva && video?.sessione == v.sessione) { if (player.playWhenReady) apri(pos, audioScelto) else sessioneScaduta = pos }
        }
    }
    private var sessioneScaduta: Double? = null
    /** Il PC ha rimesso il punto di quando era sveglio: finché non risponde, quello di adesso non deve coprirlo. */
    private var dorme = false
    private var annotato: Pair<String, Double>? = null

    /** Chiude il video in corso e poi continua. La posizione parte prima di toccare il player. */
    private fun lascia(tieni: Double? = null, poi: () -> Unit) {
        val v = video; val p = pc; val pos = if (iniziato) tieni ?: posizione() else null
        if (iniziato) manda(aperto = false, fino = tieni)
        battito?.cancel()
        apertura?.cancel()
        annullaAnteprime()
        video = null
        iniziato = false
        player.stop()
        if (v != null && p != null && v.sessione.isNotEmpty()) {
            val n = ++sequenza
            CHIUSURE.launch { runCatching { p.chiudiVideo(v.sessione, pos, n) } }
        }
        poi()
    }

    /** Saltati i titoli di coda e dopo non c'è niente: il video è finito, e così lo si segna. */
    private fun finisci() = esci(durata())

    private fun esci(fino: Double? = null) {
        val film = (cosa as? Cosa.Film)?.id?.takeIf { iniziato && locale == null && RegoleScarichi.finito(fino ?: posizione(), durata(), segmenti()) }
        val p = pc
        lascia(tieni = fino) { if (film == null || p == null) finish() else ambito.launch { proponi(runCatching { withTimeout(6000) { p.filmDopo(film) } }.getOrNull()) } }
    }

    /** Il film dopo di una saga o della Marvel: si guarda subito o si chiude. */
    private fun proponi(dopo: JSONObject?) {
        if (dopo == null || isFinishing || inRiquadro) return finish()   // nel riquadro una domanda non si legge
        AlertDialog.Builder(this).setTitle(R.string.next_to_watch).setMessage(dopo.testo("titolo") + " · " + dopo.testo("anno"))
            .setPositiveButton(R.string.watch_now) { _, _ -> apriDa("film/" + dopo.testo("film"), dopo.testo("titolo"), null) }
            .setNegativeButton(R.string.close_video) { _, _ -> finish() }.setOnCancelListener { finish() }.show()
    }

    // ------------------------------------------------------------ ordini da altri dispositivi
    override fun videoOra(): JSONObject? {
        if (!iniziato || isFinishing) return null
        val o = JSONObject().put("pos", posizione()).put("durata", durata()).put("pausa", !player.playWhenReady)
        when (val c = cosa ?: return null) {
            is Cosa.Film -> o.put("film", c.id)
            is Cosa.Episodio -> o.put("serie", c.serie).put("st", c.st).put("ep", c.ep)
        }
        return o
    }

    // ------------------------------------------------------------ «Sei sveglio?», a schermo intero o nel riquadro
    private var domanda: AlertDialog? = null
    private var chiesta by mutableStateOf<Domanda?>(null)

    private fun poniDomanda(d: Domanda?) {
        domanda?.setOnDismissListener(null)
        domanda?.dismiss()
        domanda = null
        chiesta = d
        // Una finestra nel riquadro è minuscola e non si può toccare: lì si risponde con i pulsanti di Android.
        if (d != null && !inRiquadro && !isFinishing) domanda = AlertDialog.Builder(this).setTitle(d.titolo).setMessage(d.testo)
            .setPositiveButton(d.si) { _, _ -> haRisposto(d.fai) }.apply { if (d.no != null) setNegativeButton(d.no) { _, _ -> haRisposto(d.torna) } }
            .setOnCancelListener { chiesta = null }.show()
        if (inRiquadro) aggiornaRiquadro()
    }

    private fun haRisposto(fai: () -> Unit) { poniDomanda(null); fai() }

    override fun ordine(o: JSONObject) {
        when (o.optString("ordine")) {
            "ferma" -> { poniDomanda(null); esci() }
            "pausa" -> player.playWhenReady = false
            "riprendi" -> { poniDomanda(null); player.playWhenReady = true }
            "vai" -> if (iniziato) vai(if (o.has("di")) posizione() + o.optDouble("di", 0.0) else o.optDouble("pos", 0.0))   // "di" parte dal punto vero, "pos" dalla stima del PC
            "sonno" -> if (iniziato) {
                val chiedi = o.optString("tipo") == "chiedi"
                val segno = o.optJSONObject("segno")
                val sveglio = segno?.let { s -> Cosa.da(if (s.testo("film").isNotEmpty()) "film/" + s.testo("film") else "serie/${s.testo("serie")}/${s.intero("st")}/${s.intero("ep")}") }
                dorme = sveglio != null
                if (!chiedi) player.playWhenReady = false
                val rispondi: () -> Unit = {
                    // Era sveglio: gli episodi passati intanto li ha visti davvero.
                    if (dorme) pc?.let { p -> CHIUSURE.launch { segno?.oggetti("avanti").orEmpty().forEach { v -> runCatching { p.segna(v.put("visto", true)) } } } }
                    dorme = false
                    Ascolto.sveglio = true; if (chiedi) Ascolto.novita() else player.playWhenReady = true }
                val torna = if (segno == null || sveglio == null) null else {
                    val da = segno.optDouble("posizione", 0.0)
                    getString(R.string.sleep_back, segno.testo("nome").substringAfterLast(" · ") + " · " + orologio(da.toInt())) to {
                        // Il punto di adesso non si annota: lascia() lo farebbe prima di ripartire.
                        lascia { apriDa(sveglio.chiave, segno.testo("nome"), da) }
                    }
                }
                poniDomanda(Domanda(getString(if (o.optString("tipo") == "pausa") R.string.sleep_asleep else R.string.sleep_awake),
                    when (o.optString("tipo")) { "film" -> getString(R.string.sleep_movie, o.optInt("quarto")); "chiedi" -> getString(R.string.sleep_ask); else -> getString(R.string.sleep_paused) },
                    getString(if (chiedi) R.string.sleep_yes else if (sveglio != null) R.string.sleep_stay else R.string.sleep_continue), rispondi, torna?.first, torna?.second ?: {}, inCorso = chiedi))
            }
        }
    }

    /** [finito] falso: scelto a metà episodio, che resta da riprendere. */
    private fun vaiAlProssimo(finito: Boolean = true) {
        val p = prossimo() ?: return
        val c = cosa as? Cosa.Episodio ?: return
        val base = nome.replace(Regex("\\s*·?\\s*S\\d+E\\d+.*$"), "")
        // Un episodio lasciato ai titoli di coda è finito, anche se mancano minuti.
        if (finito) {
            visioni.annota(c, durata(), durata(), finito = true, ambito = origine.orEmpty())
            pc?.let { p -> CHIUSURE.launch { if (!visioni.sincronizza(p)) Avvisi.inviaDopo(applicationContext) } }
            iniziato = false
        }
        lascia { apriDa(Cosa.Episodio(c.serie, p.st, p.ep).chiave, "$base · " + sigla(p.st, p.ep), if (locale == null) 0.0 else null) }
    }

    private fun vai(secondi: Double) {
        val meta = secondi.coerceIn(0.0, (durata() - 1).coerceAtLeast(0.0))
        if (scarto > 0 && meta < scarto) return lascia(tieni = meta) { apri(meta, audioScelto) }
        player.seekTo(((meta - scarto) * 1000).toLong())
        annullatoProssimo = false
        aggiorna()
    }

    // ------------------------------------------------------------ tracce
    private val scartoSubUs = java.util.concurrent.atomic.AtomicLong(0)
    private var salvaScarto: kotlinx.coroutines.Job? = null
    /** Grandezza scelta su questo telefono e scarto di questo video: quello del PC, o l'ultimo saputo se si guarda senza rete. */
    private fun applicaSottotitoli(dalPc: Double?) {
        val misura = prefs.getInt("player_sub_misura", 1)
        vista.subtitleView?.setFractionalTextSize(SubtitleView.DEFAULT_TEXT_SIZE_FRACTION * listOf(.78f, 1f, 1.4f)[misura.coerceIn(0, 2)])
        val chiave = "scarto_sub_" + cosa?.chiave
        val scarto = dalPc ?: prefs.getFloat(chiave, 0f).toDouble()
        if (dalPc != null) prefs.edit().apply { if (dalPc == 0.0) remove(chiave) else putFloat(chiave, dalPc.toFloat()) }.apply()
        scartoSubUs.set((scarto * 1_000_000).toLong())
        stato = stato.copy(misuraSub = misura, scartoSub = scarto)
    }
    private fun spostaSottotitoli(di: Double) {
        val nuovo = (stato.scartoSub + di).coerceIn(-30.0, 30.0)
        val c = cosa ?: return
        prefs.edit().putFloat("scarto_sub_" + c.chiave, nuovo.toFloat()).apply()
        scartoSubUs.set((nuovo * 1_000_000).toLong())
        stato = stato.copy(scartoSub = nuovo)
        salvaScarto?.cancel()
        salvaScarto = ambito.launch {
            delay(700)
            player.seekTo(player.currentPosition)   // rilegge le scritte già passate sotto il nuovo orologio
            pc?.let { p -> runCatching { p.scartoSottotitoli(c, nuovo) } }   // senza PC resta su questo telefono
        }
    }
    private fun preferenzeTracce() = player.trackSelectionParameters.buildUpon().clearOverrides()
        .setPreferredAudioLanguages(*(listOfNotNull(linguaAudio) + resources.configuration.locales[0].language).distinct().toTypedArray())
        .setPreferredTextLanguage(preferenzaSottotitoli()?.ifEmpty { null })
        .setTrackTypeDisabled(C.TRACK_TYPE_TEXT, preferenzaSottotitoli().isNullOrEmpty()).build()
    /** Scelta dei film comune, senza cambiare quella delle serie o i vecchi valori finché non si sceglie di nuovo. */
    private fun preferenzaSottotitoli(): String? =
        if (cosa is Cosa.Film) prefs.getString("preferenza_sottotitoli_film", null) ?: prefs.getString(chiaveTracce("sottotitoli"), null)
        else prefs.getString(chiaveTracce("sottotitoli"), null)
    /** Per le serie i sottotitoli scelti valgono per tutti gli episodi. */
    private fun chiaveTracce(tipo: String) = "tracce_${tipo}_" + ((cosa as? Cosa.Episodio)?.serie ?: cosa?.chiave)

    /** Un sottotitolo resta a schermo un po' di più, finché non arriva quello dopo. */
    private val calma = object : Player.Listener {
        var ultimi: List<Cue> = emptyList()
        var da = 0L
        val via = Runnable { ultimi = emptyList(); vista.subtitleView?.setCues(emptyList()) }
        override fun onCues(g: CueGroup) {
            val v = vista.subtitleView ?: return
            if (g.cues.isNotEmpty()) { v.removeCallbacks(via); ultimi = g.cues; da = SystemClock.elapsedRealtime(); return }
            val ancora = Regole.tieniSottotitolo(SystemClock.elapsedRealtime() - da, ultimi.sumOf { it.text?.length ?: 0 }, prefs.getInt("sottotitoli_extra", 1)).let { solito -> maxOf(solito, Regole.finoAlCambio(video?.cartelli.orEmpty(), posizione())) }
            if (ultimi.isEmpty() || ancora <= 0 || video?.diretto == false) return
            v.setCues(ultimi)
            v.removeCallbacks(via)
            v.postDelayed(via, ancora)
        }
        override fun onPositionDiscontinuity(prima: Player.PositionInfo, dopo: Player.PositionInfo, motivo: Int) { vista.subtitleView?.removeCallbacks(via); via.run() }
    }

    /** Le scene in lingua straniera: accesi da soli, finché non si sceglie altro. Il PC dice quali sono, contando le tracce del file. */
    private fun accendiForzati() {
        val (quale, quanti) = video?.forzato ?: return
        if (preferenzaSottotitoli() != null) return
        val testi = player.currentTracks.groups.filter { it.type == C.TRACK_TYPE_TEXT }
        val gruppo = testi.getOrNull(quale)?.takeIf { testi.size == quanti && it.isTrackSupported(0) && !it.isTrackSelected(0) } ?: return
        player.trackSelectionParameters = player.trackSelectionParameters.buildUpon().setTrackTypeDisabled(C.TRACK_TYPE_TEXT, false)
            .setOverrideForType(TrackSelectionOverride(gruppo.mediaTrackGroup, 0)).build()
    }

    private fun aggiornaTracce() {
        val lingua = resources.configuration.locales[0]
        fun nomi(tipo: Int, scegli: (androidx.media3.common.Tracks.Group, Int) -> Unit) = player.currentTracks.groups.filter { it.type == tipo }.flatMapIndexed { g, gruppo ->
            (0 until gruppo.length).filter { gruppo.isTrackSupported(it) }.map { i ->
                val f = gruppo.getTrackFormat(i)
                val canali = when (f.channelCount) { 1 -> "Mono"; 2 -> "Stereo"; 6 -> "5.1"; 8 -> "7.1"; else -> null }
                val dettagli = listOfNotNull(f.label, if (tipo == C.TRACK_TYPE_AUDIO && f.label?.contains(".1") != true) canali else null).joinToString(" - ")
                Scelta(Regole.nomeTraccia(dettagli, f.language.orEmpty(), lingua, g + 1) { getString(R.string.track, it) }, gruppo.isTrackSelected(i)) { scegli(gruppo, i) }
            }
        }
        val v = video
        val audio = if (v != null && !v.diretto) v.audio.map { t ->   // convertito: la traccia la prepara il PC
            Scelta(Regole.nomeTraccia(t.nome, t.lingua, lingua, t.indice) { getString(R.string.track, it) }, t.indice == v.audioScelto) {
                if (t.indice != v.audioScelto) { linguaAudio = t.lingua; val qui = posizione(); stato = stato.copy(pannello = null); lascia { apri(qui, t.indice) } }
            }
        } else nomi(C.TRACK_TYPE_AUDIO) { g, i -> linguaAudio = g.getTrackFormat(i).language; scegli(C.TRACK_TYPE_AUDIO, g, i) }
        val testi = nomi(C.TRACK_TYPE_TEXT) { g, i -> salvaTraccia("sottotitoli", g.getTrackFormat(i).language); scegli(C.TRACK_TYPE_TEXT, g, i) }
        val spenti = player.trackSelectionParameters.disabledTrackTypes.contains(C.TRACK_TYPE_TEXT) || testi.none { it.attiva }
        stato = stato.copy(audio = audio, sottotitoli = if (testi.isEmpty()) testi else listOf(Scelta(getString(R.string.off), spenti) {
            salvaTraccia("sottotitoli", "")   // spenti a mano: non ripartono da soli
            player.trackSelectionParameters = player.trackSelectionParameters.buildUpon().setTrackTypeDisabled(C.TRACK_TYPE_TEXT, true).build()
            aggiornaTracce()
        }) + testi)
    }

    private fun scegli(tipo: Int, gruppo: androidx.media3.common.Tracks.Group, i: Int) {
        player.trackSelectionParameters = player.trackSelectionParameters.buildUpon().setTrackTypeDisabled(tipo, false)
            .setOverrideForType(TrackSelectionOverride(gruppo.mediaTrackGroup, i)).build()
        aggiornaTracce()
    }
    private fun salvaTraccia(tipo: String, lingua: String?) {
        if (tipo == "sottotitoli" && cosa is Cosa.Film && (lingua == null || lingua.equals("und", true))) return
        prefs.edit().putString(if (tipo == "sottotitoli" && cosa is Cosa.Film) "preferenza_sottotitoli_film" else chiaveTracce(tipo), lingua).apply()
    }

    // ------------------------------------------------------------ telefono
    private fun dispositivo(): String {
        val tipi = MediaCodecList(MediaCodecList.REGULAR_CODECS).codecInfos.filter { !it.isEncoder }.flatMap { it.supportedTypes.asIterable() }.map { it.lowercase(Locale.ROOT) }.toSet()
        val schermo = (getSystemService(Context.DISPLAY_SERVICE) as DisplayManager).getDisplay(Display.DEFAULT_DISPLAY)
        @Suppress("DEPRECATION")
        val hdr = schermo?.hdrCapabilities?.supportedHdrTypes?.any { it == Display.HdrCapabilities.HDR_TYPE_HDR10 } == true
        return Regole.dispositivo(tipi, hdr)
    }
    private fun lato(): Int = resources.displayMetrics.let { maxOf(it.widthPixels, it.heightPixels) }

    private fun caricaCopertina(p: Pc, percorso: String?) {
        val url = p.immagine(percorso) ?: return
        ambito.launch {
            val r = ImageRequest.Builder(this@PlayerActivity).data(url).apply { p.intestazioni().forEach { (k, v) -> addHeader(k, v) } }.size(512).allowHardware(false).build()
            copertina = runCatching { ImageLoader(this@PlayerActivity).execute(r).drawable?.toBitmap() }.getOrNull()
            notifica?.invalidate()
        }
    }

    private fun mostraComandi() {
        stato = stato.copy(comandi = true)
        orologioComandi?.cancel()
        orologioComandi = ambito.launch {
            // Un pannello aperto o la rete lenta non consumano l'unica occasione: si riprova. Dalla pausa si riparte con onIsPlayingChanged.
            do {
                delay(4000)
                if (player.isPlaying && stato.pannello == null && stato.errore == null) stato = stato.copy(comandi = false)
            } while (stato.comandi && player.playWhenReady && stato.errore == null)
        }
    }

    private fun applicaFormato() {
        vista.resizeMode = when (stato.formato) { 1 -> AspectRatioFrameLayout.RESIZE_MODE_ZOOM; 2 -> AspectRatioFrameLayout.RESIZE_MODE_FILL; else -> AspectRatioFrameLayout.RESIZE_MODE_FIT }
    }

    /** Da quando è fermo: dopo una pausa lunga si riprende qualche secondo prima. */
    private var fermoDa = 0L
    private fun tornaIndietro() = video?.tornaIndietro ?: prefs.getBoolean("pc_torna_indietro", true)

    private fun pausa() {
        sessioneScaduta?.let { da -> sessioneScaduta = null; return apri(da, audioScelto) }
        if (player.playbackState == Player.STATE_ENDED) player.seekTo(0)
        val indietro = if (player.playWhenReady || fermoDa == 0L || !tornaIndietro()) 0 else Regole.indietro((android.os.SystemClock.elapsedRealtime() - fermoDa) / 1000)
        if (indietro > 0 && iniziato && posizione() - indietro > scarto) vai((posizione() - indietro).coerceAtLeast(0.0))
        player.playWhenReady = !player.playWhenReady
        mostraComandi()
        aggiorna()
    }

    private fun regola(luce: Boolean, variazione: Float) {
        if (luce) {
            val prima = regolando ?: window.attributes.screenBrightness.takeIf { it >= 0 } ?: .5f
            val dopo = (prima + variazione).coerceIn(.01f, 1f)
            regolando = dopo
            window.attributes = window.attributes.apply { screenBrightness = dopo }
            stato = stato.copy(indicatore = true to dopo)
        } else {
            val audio = getSystemService(AUDIO_SERVICE) as AudioManager
            val massimo = audio.getStreamMaxVolume(AudioManager.STREAM_MUSIC).coerceAtLeast(1)
            val prima = regolando ?: (audio.getStreamVolume(AudioManager.STREAM_MUSIC).toFloat() / massimo)
            val dopo = (prima + variazione).coerceIn(0f, 1f)
            regolando = dopo
            runCatching { audio.setStreamVolume(AudioManager.STREAM_MUSIC, Math.round(dopo * massimo), 0) }
            stato = stato.copy(indicatore = false to dopo)
        }
    }

    private val gesti = GestiPlayer(
        pausa = ::pausa, vai = { vai(it); mostraComandi() }, passo = { vai(posizione() + it); mostraComandi() }, chiudi = ::esci,
        comandi = { if (stato.comandi) { orologioComandi?.cancel(); stato = stato.copy(comandi = false) } else mostraComandi() },
        pannello = { stato = stato.copy(pannello = it); if (it != null) aggiornaTracce(); mostraComandi() }, blocca = { stato = stato.copy(bloccato = it, pannello = null); mostraComandi() },
        pip = ::entraRiquadro, orizzontale = { prefs.edit().putBoolean("player_orizzontale", it).apply(); stato = stato.copy(orizzontale = it); orientamento() },
        salta = { Ascolto.sveglio = true; Regole.daSaltare(segmenti(), posizione(), prossimo() == null)?.let { if (Regole.allaFine(it, durata())) finisci() else vai(it.fine) } }, prossimo = { Ascolto.sveglio = true; vaiAlProssimo() }, annullaProssimo = { annullatoProssimo = true; stato = stato.copy(prossimo = null) },
        riprova = { val da = stato.posizione.takeIf { it > 0 }; riprovato = false; lascia(tieni = da) { apri(da, audioScelto) } },
        qualita = ::cambiaQualita,
        anteprime = ::richiediAnteprime,
        misuraSub = { prefs.edit().putInt("player_sub_misura", it).apply(); applicaSottotitoli(null) }, spostaSub = { spostaSottotitoli(it); mostraComandi() },
        velocita = { player.setPlaybackSpeed(it); stato = stato.copy(velocita = it) },
        formato = { prefs.edit().putInt("player_formato", it).apply(); stato = stato.copy(formato = it); applicaFormato() },
        foroFuori = { prefs.edit().putBoolean("player_foro_fuori", it).apply(); foroFuori = it },
        saltaDaSolo = { prefs.edit().putBoolean("player_salta_sigle", it).apply(); stato = stato.copy(saltaDaSolo = it) },
        regola = ::regola, fineRegola = { regolando = null; stato = stato.copy(indicatore = null) },
    )

    // ------------------------------------------------------------ riquadro e ciclo di vita
    private var inRiquadro by mutableStateOf(false)
    private fun pipDisponibile() = packageManager.hasSystemFeature(android.content.pm.PackageManager.FEATURE_PICTURE_IN_PICTURE)
    private fun parametriRiquadro(): PictureInPictureParams {
        val m = player.videoSize
        val forma = if (m.width > 0 && m.height > 0) Rational(m.width, m.height) else Rational(16, 9)
        // Android rifiuta riquadri troppo stretti o troppo larghi.
        val valida = if (forma.toFloat() in .42f..2.39f) forma else if (forma.toFloat() > 1) Rational(239, 100) else Rational(42, 100)
        return PictureInPictureParams.Builder().setAspectRatio(valida).setActions(azioniRiquadro()).apply { if (Build.VERSION.SDK_INT >= 31) setAutoEnterEnabled(player.isPlaying) }.build()
    }

    private fun comandiRiquadro() = Regole.comandiRiquadro(!player.playWhenReady, stato.salta != null, stato.prossimo != null, chiesta?.let { if (it.no == null) 1 else 2 } ?: 0)
    private var riquadroCon = ""

    /** Nel riquadro ci sono solo i pulsanti di Android: gli si danno i nostri, così si salta la sigla anche lì. */
    private fun azioniRiquadro(): List<RemoteAction> = comandiRiquadro().take(maxNumPictureInPictureActions).mapIndexed { n, c ->
        val (icona, nome) = when (c) {
            "indietro" -> R.drawable.ic_meno10 to getString(R.string.back_n, stato.salto)
            "avanti" -> R.drawable.ic_piu10 to getString(R.string.forward_n, stato.salto)
            "play" -> R.drawable.ic_play to getString(R.string.play)
            "pausa" -> R.drawable.ic_pausa to getString(R.string.pause)
            "salta" -> R.drawable.ic_prossimo to stato.salta.orEmpty()
            "si" -> R.drawable.ic_spunta to chiesta?.si.orEmpty()
            "torna" -> R.drawable.ic_indietro to chiesta?.no.orEmpty()
            else -> R.drawable.ic_prossimo to getString(R.string.next_episode)
        }
        val tocco = PendingIntent.getBroadcast(this, n, Intent(RIQUADRO).setPackage(packageName).putExtra(COMANDO, c), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        RemoteAction(Icon.createWithResource(this, icona), nome, nome, tocco)
    }

    private val dalRiquadro = object : BroadcastReceiver() {
        override fun onReceive(c: Context, i: Intent) {
            if (!iniziato) return
            when (i.getStringExtra(COMANDO)) {
                "indietro" -> gesti.passo(-stato.salto)
                "avanti" -> gesti.passo(stato.salto)
                "play", "pausa" -> gesti.pausa()
                "salta" -> gesti.salta()
                "prossimo" -> gesti.prossimo()
                "si" -> chiesta?.let { haRisposto(it.fai) }
                "torna" -> chiesta?.let { haRisposto(it.torna) }
            }
        }
    }
    private fun aggiornaRiquadro() { if (pipDisponibile()) runCatching { setPictureInPictureParams(parametriRiquadro()) } }
    private fun entraRiquadro() { if (pipDisponibile()) runCatching { enterPictureInPictureMode(parametriRiquadro()) } }

    override fun onUserLeaveHint() {
        super.onUserLeaveHint()
        if (Build.VERSION.SDK_INT < 31 && player.isPlaying) entraRiquadro()
    }

    override fun onPictureInPictureModeChanged(dentro: Boolean, configurazione: Configuration) {
        super.onPictureInPictureModeChanged(dentro, configurazione)
        inRiquadro = dentro
        chiesta?.let(::poniDomanda)   // la stessa domanda, nella forma che ci sta
    }

    override fun onWindowFocusChanged(dentro: Boolean) {
        super.onWindowFocusChanged(dentro)
        if (dentro) WindowInsetsControllerCompat(window, vista).apply {
            systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            hide(WindowInsetsCompat.Type.systemBars())
        }
    }

    override fun onStop() {
        super.onStop()
        // Fuori dallo schermo il video si ferma: anche quando il riquadro viene chiuso con la X.
        player.playWhenReady = false
        if (iniziato) manda()
    }

    override fun onDestroy() {
        domanda?.dismiss()
        Ascolto.senzaPlayer(this)
        runCatching { unregisterReceiver(dalRiquadro) }
        if (video != null || locale != null) lascia {}
        notifica?.setPlayer(null)
        comandiSistema.chiudi()
        sessioneMedia?.release()
        player.release()
        ambito.cancel()
        super.onDestroy()
        aperti--
        chiusure.value++
    }

    companion object {
        /** Quanti player ci sono adesso, anche in una finestrella. */
        @Volatile var aperti = 0
            private set
        /** Sale ogni volta che un player si chiude. */
        val chiusure = kotlinx.coroutines.flow.MutableStateFlow(0)
        const val COSA = "cosa"
        const val NOME = "nome"
        private const val POSIZIONE = "posizione"
        private const val CANALE = "mycinema_video"
        private const val NOTIFICA = 47674
        private const val RIQUADRO = "it.mycinema.app.RIQUADRO"
        private const val COMANDO = "comando"
        /** Sopravvive alla schermata: l'ultima posizione deve arrivare al PC. */
        private val CHIUSURE = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)

        fun intento(contesto: Context, cosa: Cosa, nome: String, da: Double? = null): Intent =
            Intent(contesto, PlayerActivity::class.java).putExtra(COSA, cosa.chiave).putExtra(NOME, nome).apply { if (da != null) putExtra(POSIZIONE, da) }
    }
}

internal fun Context.versioneApp(): String = runCatching { packageManager.getPackageInfo(packageName, 0).versionName }.getOrNull() ?: "?"

/** La lingua scelta in MyCinema vale anche nelle schermate native. */
internal fun conLingua(base: Context): Context {
    val lingua = base.getSharedPreferences(Preferenze.FILE, Context.MODE_PRIVATE).getString("lingua_interfaccia", "").orEmpty()
    if (lingua != "it" && lingua != "en") return base
    return base.createConfigurationContext(Configuration(base.resources.configuration).apply { setLocale(Locale.forLanguageTag(lingua)) })
}
