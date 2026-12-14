"""Un lavoro pesante alla volta.

Raccolta, backup, copia sul telefono, controllo delle sigle e aggiornamento del programma usano tutti disco e
rete: se partono insieme (o mentre guardi un film) si rallentano a vicenda. Prima di partire chiedono qui se è il
momento giusto: la risposta è il motivo per cui NON lo è, oppure "" se è libero.
"""
from core import attivita

# i lavori che pesano su disco e rete (il testo con cui si annunciano in «Cosa sta facendo»)
PESANTI = attivita.PESANTI
VELOCITA_TELEFONO = 3 * 1024 * 1024   # copia sul telefono mentre guardi (byte/s): lascia banda al video


def basso_regime():
    """Mentre guardi i lavori continuano piano (True) oppure si fermano (False)."""
    from core import impostazioni
    return impostazioni.carica().get("mentre_guardi", "basso") != "pausa"


def limite_telefono(app):
    """Velocità massima della copia sul telefono adesso (None = piena)."""
    return VELOCITA_TELEFONO if getattr(app, "guardando", False) else None


def lavori_pesanti():
    return [v["testo"] for v in attivita.adesso()[0] if v["testo"].startswith(PESANTI)]


def occupato(app=None, ignora=""):
    """Perché adesso non conviene far partire un lavoro pesante ("" se è libero).
    ignora: l'inizio del testo del lavoro che sta chiedendo (per non bloccarsi da solo)."""
    if app is not None and getattr(app, "guardando", False) and not basso_regime():
        return "stai guardando qualcosa"
    for testo in lavori_pesanti():
        if not (ignora and testo.startswith(ignora)):
            return testo
    if not ignora.startswith("Raccolta"):
        try:
            from core import raccolta
            if raccolta.in_corso():
                return "Raccolta in corso"
        except Exception:
            pass
    pagine = getattr(app, "pagine", None)
    tel = pagine.get("sincronizza") if hasattr(pagine, "get") else None
    if tel is not None and getattr(tel, "in_corso", False) and not ignora.startswith("Telefono"):
        return "copia sul telefono in corso"
    return ""


def assente(minuti):
    """True se nessuno tocca mouse e tastiera di questo PC da almeno `minuti` minuti."""
    try:
        from core import streaming
        return streaming.secondi_inattivo() >= minuti * 60
    except Exception:
        return False
