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
