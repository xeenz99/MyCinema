package it.mycinema.app

import android.content.Context
import android.os.Looper
import androidx.annotation.OptIn
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.DefaultRenderersFactory
import androidx.media3.exoplayer.Renderer
import androidx.media3.exoplayer.text.TextOutput
import java.util.concurrent.atomic.AtomicLong

/** Sottotitoli fuori tempo: solo loro leggono un orologio spostato, video e audio non se ne accorgono. */
@OptIn(UnstableApi::class)
class LettoriConScarto(contesto: Context, private val scartoUs: AtomicLong) : DefaultRenderersFactory(contesto) {
    override fun buildTextRenderers(context: Context, output: TextOutput, outputLooper: Looper, extensionRendererMode: Int, out: ArrayList<Renderer>) {
        val veri = ArrayList<Renderer>()
        super.buildTextRenderers(context, output, outputLooper, extensionRendererMode, veri)
        veri.forEach { out.add(TestoSpostato(it, scartoUs)) }
    }
}

@OptIn(UnstableApi::class)
private class TestoSpostato(private val vero: Renderer, private val scartoUs: AtomicLong) : Renderer by vero {
    override fun render(positionUs: Long, elapsedRealtimeUs: Long) = vero.render(positionUs - scartoUs.get(), elapsedRealtimeUs)
    // Un sottotitolo ancora da mostrare non deve fermare il video né tenerlo aperto alla fine.
    override fun isReady() = scartoUs.get() != 0L || vero.isReady
    override fun isEnded() = scartoUs.get() != 0L || vero.isEnded
    // Kotlin non passa da solo quelli che nell'interfaccia hanno già un corpo.
    override fun release() = vero.release()
    override fun setPlaybackSpeed(currentPlaybackSpeed: Float, targetPlaybackSpeed: Float) = vero.setPlaybackSpeed(currentPlaybackSpeed, targetPlaybackSpeed)
    override fun enableMayRenderStartOfStream() = vero.enableMayRenderStartOfStream()
    override fun getMinDurationToProgressUs(positionUs: Long, elapsedRealtimeUs: Long) = vero.getMinDurationToProgressUs(positionUs, elapsedRealtimeUs)
}
