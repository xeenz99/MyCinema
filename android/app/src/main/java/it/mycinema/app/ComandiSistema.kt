@file:androidx.annotation.OptIn(UnstableApi::class)

package it.mycinema.app

import android.content.Context
import android.os.Bundle
import androidx.media3.common.Player
import androidx.media3.common.util.UnstableApi
import androidx.media3.session.CommandButton
import androidx.media3.session.MediaController
import androidx.media3.session.MediaSession
import androidx.media3.session.SessionCommand
import androidx.media3.session.SessionResult
import com.google.common.util.concurrent.Futures
import com.google.common.util.concurrent.ListenableFuture

/** I comandi nella tendina e sulla schermata di blocco: da Android 13 li disegna il sistema leggendoli dalla sessione, non dalla notifica. */
class ComandiSistema(private val passo: (Int) -> Unit, private val prossimo: () -> Unit) : MediaSession.Callback {
    private var salto = 10
    private var ponte: ListenableFuture<MediaController>? = null

    override fun onConnect(session: MediaSession, controller: MediaSession.ControllerInfo): MediaSession.ConnectionResult =
        MediaSession.ConnectionResult.AcceptedResultBuilder(session)
            .setAvailableSessionCommands(MediaSession.ConnectionResult.DEFAULT_SESSION_COMMANDS.buildUpon().add(INDIETRO).add(AVANTI).add(PROSSIMO).build())
            // «Precedente» qui ricomincerebbe il video da capo: il suo posto è dei salti.
            .setAvailablePlayerCommands(MediaSession.ConnectionResult.DEFAULT_PLAYER_COMMANDS.buildUpon()
                .removeAll(Player.COMMAND_SEEK_TO_PREVIOUS, Player.COMMAND_SEEK_TO_PREVIOUS_MEDIA_ITEM, Player.COMMAND_SEEK_TO_NEXT, Player.COMMAND_SEEK_TO_NEXT_MEDIA_ITEM).build())
            .build()

    override fun onCustomCommand(session: MediaSession, controller: MediaSession.ControllerInfo, customCommand: SessionCommand, args: Bundle): ListenableFuture<SessionResult> {
        when (customCommand) { INDIETRO -> passo(-salto); AVANTI -> passo(salto); PROSSIMO -> prossimo() }
        return Futures.immediateFuture(SessionResult(SessionResult.RESULT_SUCCESS))
    }

    /** Media3 dà al sistema questi comandi solo se c'è un controllore che si presenta come quello della notifica. */
    fun collega(contesto: Context, sessione: MediaSession) {
        ponte = MediaController.Builder(contesto, sessione.token)
            .setConnectionHints(Bundle().apply { putBoolean(MediaController.KEY_MEDIA_NOTIFICATION_CONTROLLER_FLAG, true) }).buildAsync()
    }

    fun aggiorna(contesto: Context, sessione: MediaSession, secondi: Int, haProssimo: Boolean) {
        salto = secondi
        sessione.setCustomLayout(pulsanti(contesto, secondi, haProssimo))
    }

    fun chiudi() { ponte?.let(MediaController::releaseFuture); ponte = null }

    companion object {
        private val INDIETRO = SessionCommand("it.mycinema.INDIETRO", Bundle.EMPTY)
        private val AVANTI = SessionCommand("it.mycinema.AVANTI", Bundle.EMPTY)
        private val PROSSIMO = SessionCommand("it.mycinema.PROSSIMO", Bundle.EMPTY)

        fun pulsanti(contesto: Context, secondi: Int, haProssimo: Boolean): List<CommandButton> {
            val (meno, piu) = when (secondi) {
                5 -> CommandButton.ICON_SKIP_BACK_5 to CommandButton.ICON_SKIP_FORWARD_5
                15 -> CommandButton.ICON_SKIP_BACK_15 to CommandButton.ICON_SKIP_FORWARD_15
                30 -> CommandButton.ICON_SKIP_BACK_30 to CommandButton.ICON_SKIP_FORWARD_30
                else -> CommandButton.ICON_SKIP_BACK_10 to CommandButton.ICON_SKIP_FORWARD_10
            }
            fun pulsante(icona: Int, comando: SessionCommand, nome: String) = CommandButton.Builder(icona).setSessionCommand(comando).setDisplayName(nome).build()
            return listOfNotNull(pulsante(meno, INDIETRO, contesto.getString(R.string.back_n, secondi)), pulsante(piu, AVANTI, contesto.getString(R.string.forward_n, secondi)),
                if (haProssimo) pulsante(CommandButton.ICON_NEXT, PROSSIMO, contesto.getString(R.string.next_episode)) else null)
        }
    }
}
