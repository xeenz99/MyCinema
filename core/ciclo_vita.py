"""Piccoli strumenti per non eseguire callback UI dopo la chiusura dell'app."""

from contextlib import contextmanager
import logging
import os
import subprocess
import threading
import time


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
    """Schedule a cancellable timer; track its callback until it returns."""
    if evento_chiusura.is_set():
        return None
    lavori, blocco = _registro_thread(app)
    timer = None

    def esegui():
        thread = threading.current_thread()
        with blocco:
            timers = getattr(app, "_timer_lavori", set())
            if timer not in timers:
                return
            timers.discard(timer)
            if evento_chiusura.is_set():
                return
            # Transfer admission atomically from the timer set to the worker set.
            aggiunto = thread not in lavori
            if aggiunto:
                lavori.add(thread)
        try:
            funzione()
        finally:
            if aggiunto:
                with blocco:
                    lavori.discard(thread)

    timer = threading.Timer(millisecondi / 1000, esegui)
    timer.daemon = True
    with blocco:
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
        with blocco:
            timers.discard(timer)
        raise
    return timer


def annulla_timer_singolo(app, timer):
    """Cancel one pending timer without racing the callback's admission."""
    _, blocco = _registro_thread(app)
    with blocco:
        getattr(app, "_timer_lavori", set()).discard(timer)
    timer.cancel()


def annulla_timer(app):
    """Cancel pending timers; running callbacks remain tracked as workers."""
    _, blocco = _registro_thread(app)
    with blocco:
        timers = getattr(app, "_timer_lavori", None)
        if not timers:
            return 0
        da_fermare = tuple(timers)
        timers.clear()
    for timer in da_fermare:
        timer.cancel()
    return len(da_fermare)


_registro_lock = threading.Lock()


def _registro_thread(app):
    # First concurrent web requests/workers must share one set and one lock.
    with _registro_lock:
        if getattr(app, "_thread_lavori", None) is None:
            app._thread_lavori = set()
        if getattr(app, "_thread_lavori_lock", None) is None:
            app._thread_lavori_lock = threading.Lock()
        return app._thread_lavori, app._thread_lavori_lock


@contextmanager
def lavoro_corrente(app, evento_chiusura):
    """Admit and track a synchronous request until its mutation returns."""
    lavori, blocco = _registro_thread(app)
    thread = threading.current_thread()
    with blocco:
        ammesso = not evento_chiusura.is_set()
        aggiunto = ammesso and thread not in lavori
        if aggiunto:
            lavori.add(thread)
    try:
        yield ammesso
    finally:
        if aggiunto:
            with blocco:
                lavori.discard(thread)


def avvia_thread(app, evento_chiusura, funzione, args=(), kwargs=None, nome=None):
    """Avvia e registra un lavoro in background, impedendo nuove partenze dopo la chiusura."""
    if evento_chiusura.is_set():
        return None
    lavori, blocco = _registro_thread(app)
    kwargs = kwargs or {}
    thread = None

    def esegui():
        try:
            if not evento_chiusura.is_set():
                funzione(*args, **kwargs)
        finally:
            with blocco:
                lavori.discard(thread)

    thread = threading.Thread(target=esegui, daemon=True, name=nome)
    with blocco:
        if evento_chiusura.is_set():
            return None
        lavori.add(thread)
    # Non tenere il lock durante start(): un worker può terminare subito e
    # deve poter rimuovere sé stesso senza restare bloccato sullo stesso lock.
    try:
        thread.start()
    except Exception:
        with blocco:
            lavori.discard(thread)
        raise
    return thread



def termina_processo(processo, timeout=5):
    """Chiude un processo figlio; se non risponde a terminate(), forza kill()."""
    if processo is None:
        return True
    try:
        if processo.poll() is not None:
            return True
        processo.terminate()
        try:
            processo.wait(timeout=max(0, timeout))
        except subprocess.TimeoutExpired:
            processo.kill()
            processo.wait(timeout=max(0, timeout))
        return processo.poll() is not None
    except Exception:
        return False


def attendi_thread(app, timeout=0.25):
    """Attende brevemente i lavori registrati, senza bloccare a lungo la chiusura."""
    lavori, blocco = _registro_thread(app)
    with blocco:
        pendenti = tuple(lavori)
    scadenza = time.monotonic() + max(0, timeout)
    for thread in pendenti:
        if thread is not threading.current_thread() and thread.ident is not None:
            thread.join(max(0, scadenza - time.monotonic()))
    with blocco:
        # Count also admitted-but-not-yet-started workers; never report safe
        # shutdown while an admission remains outstanding.
        return len(lavori)


def arresto_thread_completo(app, timeout=0.25):
    """True solo se tutti i worker registrati hanno terminato entro il limite."""
    return attendi_thread(app, timeout=timeout) == 0


def esci_entro(secondi):
    """Da chiamare a salvataggi finiti: se qualche lavoro impedisce al processo di finire, lo chiude dopo l'attesa."""
    def chiudi():
        logging.warning("CineFresh era ancora in memoria dopo la chiusura: lo termino.")
        logging.shutdown()
        os._exit(0)
    timer = threading.Timer(secondi, chiudi)
    timer.daemon = True   # se il processo finisce prima, non lo trattiene
    timer.start()
    return timer
