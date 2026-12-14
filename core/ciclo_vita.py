"""Piccoli strumenti per non eseguire callback UI dopo la chiusura dell'app."""


def programma(widget, evento_chiusura, millisecondi, funzione, valido=None):
    """Accoda una callback che viene ignorata se l'app o il widget sono stati chiusi."""
    if evento_chiusura.is_set():
        return None

    def esegui():
        if evento_chiusura.is_set():
            return
        try:
            if not widget.winfo_exists():
                return
            if valido is not None and not valido():
                return
        except Exception:
            # Il widget può essere stato distrutto tra la verifica e l'esecuzione.
            return
        funzione()

    try:
        return widget.after(millisecondi, esegui)
    except Exception:
        if evento_chiusura.is_set():
            return None
        raise


def programma_timer(app, evento_chiusura, millisecondi, funzione):
    """Avvia un timer registrato nell'app, così viene cancellato quando MyCinema si chiude."""
    if evento_chiusura.is_set():
        return None
    import threading

    timer = None

    def esegui():
        timers = getattr(app, "_timer_lavori", set())
        timers.discard(timer)
        if not evento_chiusura.is_set():
            funzione()

    timer = threading.Timer(millisecondi / 1000, esegui)
    timer.daemon = True
    timers = getattr(app, "_timer_lavori", None)
    if timers is None:
        timers = set()
        app._timer_lavori = timers
    if evento_chiusura.is_set():
        return None
    timers.add(timer)
    try:
        timer.start()
    except Exception:
        timers.discard(timer)
        raise
    return timer


def annulla_timer(app):
    """Annulla tutti i timer registrati, senza attendere la loro scadenza."""
    timers = getattr(app, "_timer_lavori", None)
    if not timers:
        return 0
    da_fermare = tuple(timers)
    timers.clear()
    for timer in da_fermare:
        timer.cancel()
    return len(da_fermare)
