import MediaPlayer

/// I comandi nella schermata di blocco, nel Centro di Controllo e sulle cuffie: indietro, pausa, avanti e, ai titoli di coda, l'episodio dopo.
@MainActor final class Tendina {
    static let qui = Tendina()
    private weak var motore: Motore?
    private var agganciata = false

    /// Che cosa si vede: separato da iOS, così si può provare.
    static func dati(_ m: Motore) -> [String: Any] {
        [MPMediaItemPropertyTitle: m.nome, MPNowPlayingInfoPropertyMediaType: MPNowPlayingInfoMediaType.video.rawValue,
         MPMediaItemPropertyPlaybackDuration: m.durata, MPNowPlayingInfoPropertyElapsedPlaybackTime: m.pos,
         MPNowPlayingInfoPropertyPlaybackRate: m.inPausa || m.attesa ? 0 : Double(m.velocita), MPNowPlayingInfoPropertyDefaultPlaybackRate: 1.0]
    }

    func mostra(_ m: Motore) {
        motore = m
        aggancia()
        let c = MPRemoteCommandCenter.shared(), passo = NSNumber(value: m.video?.salto ?? 10)
        c.skipBackwardCommand.preferredIntervals = [passo]; c.skipForwardCommand.preferredIntervals = [passo]
        // iOS ha un posto solo per «avanti» e «episodio dopo»: il secondo compare quando l'episodio è finito.
        c.skipForwardCommand.isEnabled = !m.offreProssimo; c.nextTrackCommand.isEnabled = m.offreProssimo
        MPNowPlayingInfoCenter.default().nowPlayingInfo = Tendina.dati(m)
    }
    func togli(_ m: Motore) {
        guard motore === m else { return }   // un altro video è già partito
        motore = nil
        MPNowPlayingInfoCenter.default().nowPlayingInfo = nil
    }

    private func aggancia() {
        if agganciata { return }
        agganciata = true
        let c = MPRemoteCommandCenter.shared()
        func su(_ k: MPRemoteCommand, _ f: @escaping @MainActor (Motore, MPRemoteCommandEvent) -> Void) {
            k.isEnabled = true
            k.addTarget { [weak self] e in
                MainActor.assumeIsolated {
                    guard let m = self?.motore, m.videoOra() != nil else { return .noActionableNowPlayingItem }
                    f(m, e)
                    return .success
                }
            }
        }
        su(c.playCommand) { m, _ in if m.inPausa { m.pausa() } }
        su(c.pauseCommand) { m, _ in m.player.pause() }
        su(c.togglePlayPauseCommand) { m, _ in m.pausa() }
        su(c.skipBackwardCommand) { m, _ in m.passo(-(m.video?.salto ?? 10)) }
        su(c.skipForwardCommand) { m, _ in m.passo(m.video?.salto ?? 10) }
        su(c.nextTrackCommand) { m, _ in m.scegliProssimo() }
        su(c.changePlaybackPositionCommand) { m, e in if let p = (e as? MPChangePlaybackPositionCommandEvent)?.positionTime { m.vai(p) } }
        c.previousTrackCommand.isEnabled = false
    }
}
