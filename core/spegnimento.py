"""Spegnere o sospendere il PC: di notte da solo, o chiesto da un telefono e dalla TV.

Il minuto di preavviso lo conta MyCinema: «shutdown /t 60» di Windows chiude a forza i programmi aperti anche se non lo si
chiede, e un documento non salvato andrebbe perso. Si forza solo se chi usa il PC l'ha scelto («spegni_forzato»).
"""
import logging
import threading
import time
import uuid

from core import impostazioni

PREAVVISO_S = 60
_blocco = threading.Lock()
_attuale = None   # l'arresto in preavviso: uno alla volta


class Arresto:
    def __init__(self, azione, chiesto):
        self.ident = uuid.uuid4().hex
        self.esecuzione = False
        self.azione, self.chiesto = azione, chiesto   # chiesto: qualcuno l'ha chiesto da un dispositivo
        self.inizio, self.annullato = time.monotonic(), threading.Event()


def _descrivi(a):
    return {"id": a.ident, "azione": a.azione, "fra": max(0, round(PREAVVISO_S - (time.monotonic() - a.inizio)))}


def in_corso():
    """Current warning, including its identity, or None."""
    with _blocco:
        a = _attuale
        return _descrivi(a) if a and not a.annullato.is_set() and not a.esecuzione else None


def annulla(ident=None):
    """Cancel only the requested warning; no identity retains legacy local/client behaviour."""
    with _blocco:
        a = _attuale
        if a is None or a.esecuzione or a.annullato.is_set() or (ident is not None and ident != a.ident):
            return False
        a.annullato.set()
        return True


def ostacoli(app):
    """Perché adesso non conviene: chi guarda e che cosa sta facendo MyCinema."""
    from core import attivita, dispositivi, raccolta
    from core.lingua import t
    motivi = [t("shutdown.watching", dove=v["nome"], titolo=v["video"].get("titolo") or "") for v in dispositivi.elenco()
              if v["video"] and not v["video"].get("pausa")]
    lavori = [v["testo"] for v in attivita.adesso()[0] if v.get("padre") is None]
    motivi += lavori[:3]
    if not lavori and raccolta.in_corso():
        motivi.append(t("shutdown.collecting"))
    return motivi


def _qualcuno(app, a):
    """Nel minuto è arrivato qualcuno: un video, un'app o la tastiera del PC."""
    from core import compiti, pc
    passati = time.monotonic() - a.inizio
    if pc.secondi_inattivo() < passati - 1:
        return True
    if a.chiesto:   # chi l'ha chiesto sa che cosa succede e ha l'app in mano: per lui c'è «Annulla»
        return False
    telefono = time.monotonic() - getattr(getattr(app, "ui", None), "ultimo_telefono", -1e9) < passati
    return telefono or compiti._player_protegge_riposo(app)


def avvia(app, azione="spegni", chiesto=False, stop=None, ogni=3, dettagli=False):
    """Start the warning; False if already pending. With details return this exact warning, not a later one."""
    global _attuale
    with _blocco:
        if _attuale is not None:
            return False
        a = _attuale = Arresto(azione, chiesto)
        esito = _descrivi(a) if dettagli else True
    try:
        from core.lingua import t
        app.after(0, lambda: app.notifica(t("shutdown.soon" if azione == "spegni" else "shutdown.sleep_soon"), t("shutdown.how_to_stop")))
    except Exception:
        logging.debug("avviso di spegnimento", exc_info=True)
    threading.Thread(target=_attendi, args=(app, a, stop, ogni), daemon=True, name="spegnimento").start()
    return esito


def _attendi(app, a, stop=None, ogni=3):
    global _attuale
    from core import pc
    try:
        while time.monotonic() - a.inizio < PREAVVISO_S:
            if a.annullato.wait(ogni) or stop is not None and stop.is_set():
                logging.info("%s annullato", a.azione)
                return False
            if _qualcuno(app, a):
                logging.info("%s annullato: qualcuno sta usando CineFresh o il PC", a.azione)
                return False
        forza = a.azione == "spegni" and bool(impostazioni.carica().get("spegni_forzato"))
        with _blocco:
            if a.annullato.is_set() or stop is not None and stop.is_set():
                return False
            a.esecuzione = True
        return pc.spegni(forza) if a.azione == "spegni" else pc.sospendi()
    finally:
        with _blocco:
            if _attuale is a:
                _attuale = None
