"""Notifiche sul telefono con ntfy (app gratuita per Android e iPhone, niente account).

MyCinema pubblica su un «argomento» con un nome lungo e casuale, che conosci solo tu: nell'app ntfy ti iscrivi
a quel nome e ricevi gli avvisi (nuovi episodi usciti, arrivi dalla Raccolta, cose già viste da cancellare…).
"""

import json
import re
import secrets
import threading
import urllib.request

from core import impostazioni, rete_sicura
from core.versione import REPO

SERVER = "https://ntfy.sh"


def argomento(crea=True):
    imp = impostazioni.carica()
    t = imp.get("ntfy_argomento")
    if not t and crea:
        t = "mycinema-" + secrets.token_hex(8)
        impostazioni.imposta("ntfy_argomento", t)
    return t


def attive():
    imp = impostazioni.carica()
    return bool(imp.get("ntfy_attivo") and imp.get("ntfy_argomento"))


def invia(titolo, testo, sempre=False, attendi=False, stop=None, app=None, click=None, *, priorita=3):
    """Manda la notifica (in sottofondo). sempre=True la manda anche se spente (per la prova)."""
    if (stop is not None and stop.is_set()) or not (attive() or sempre):
        return False

    def lavora():
        if stop is not None and stop.is_set():
            return 0
        canale = argomento(crea=sempre)
        if not canale:
            return 0
        return _pubblica(titolo, testo, canale, stop, click, priorita)
    if attendi:
        return lavora() == 200
    _avvia(lambda: _prova(lavora), app, stop, "notifica-telefono")
    return True


def invia_raccolta(titolo, testo, profilo_id, stop):
    """Synchronous acceptance of the original profile's configured topic."""
    from core import profili
    with profili.mantieni_attivo(profilo_id) as attivo:
        if not attivo or stop.is_set():
            return False
        imp = impostazioni.carica()
        if not imp.get("ntfy_attivo") or not imp.get("ntfy_argomento"):
            return True
        canale = imp["ntfy_argomento"]
    return _pubblica(titolo, testo, canale, stop) == 200


def _pubblica(titolo, testo, canale, stop, click=None, priorita=3):
    msg = {"topic": canale, "title": titolo, "message": testo, "tags": ["clapper"], "priority": priorita}
    if click:
        msg["click"] = click
    dati = json.dumps(msg).encode("utf-8")
    req = urllib.request.Request(SERVER, data=dati, method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": "MyCinema"})
    if stop is not None and stop.is_set():
        return 0
    with rete_sicura.apri_api(req, {"ntfy.sh"}, 15, consenti_redirect=False) as r:
        return r.status


def avvisa_beta(versione, novita, *, da_provare):
    """Solo per chi pubblica, dopo la verifica della release. Usa una sintesi pubblica."""
    if not da_provare:
        return "Beta interna, nessuna notifica."
    if not re.fullmatch(r"\d+\.\d+\.\d+-(?:beta\.\d+|rc\.[1-9])", versione):
        return "Notifica non inviata, versione beta non valida."
    sintesi = " ".join(novita.split())
    if not sintesi or len(sintesi) > 250 or re.search(
            r"(?i)\bpin\b|chiav[ei]|password|segreto|token|credenzial|api[_-]?key|://|ntfy\.sh", sintesi):
        return "Notifica non inviata, controlla il testo pubblico."
    link = f"https://github.com/{REPO}/releases/tag/v{versione}"
    try:
        if not argomento(crea=False):
            return "Notifica non inviata, argomento ntfy non configurato."
        if not attive():
            return "Notifica non inviata, notifiche ntfy disattivate."
        tipo = "RC" if "-rc." in versione else "beta"
        if invia(f"Nuova {tipo} CineFresh {versione}", f"{sintesi}\n{link}",
                 click=link, attendi=True, priorita=4):
            return "Notifica accettata da ntfy."
    except Exception:
        # Un errore di rete può includere dati privati. Non riportarne il testo.
        pass
    return "Invio ntfy non riuscito."


def _avvia(funzione, app=None, stop=None, nome="notifica-telefono"):
    """Registra il lavoro nell'app quando disponibile; mantiene il fallback autonomo."""
    if stop is not None and stop.is_set():
        return None
    if app is not None:
        from core import ciclo_vita
        return ciclo_vita.avvia_thread(app, stop or getattr(app, "_chiusura", None), funzione, nome=nome)
    thread = threading.Thread(target=funzione, daemon=True, name=nome)
    thread.start()
    return thread


def _prova(fn):
    try:
        fn()
    except Exception:
        pass


# --------------------------------------------------------------------------- risposte dal telefono («✓ L'ho visto»)
def argomento_risposte():
    """Secondo argomento, solo per le risposte dei pulsanti (le pubblica il telefono, le legge MyCinema)."""
    return argomento() + "-r"


def invia_con_pulsanti(titolo, testo, pulsanti, stop=None, app=None, *, click=None):
    """Notifica con fino a 3 pulsanti [(etichetta, risposta)]: toccandone uno il telefono manda la risposta a
    MyCinema (anche fuori casa). Con un solo pulsante, toccarlo toglie anche la notifica."""
    if (stop is not None and stop.is_set()) or not attive():
        return False
    pulsanti = list(pulsanti)[:3]

    def lavora():
        if stop is not None and stop.is_set():
            return
        msg = {"topic": argomento(), "title": titolo, "message": testo, "tags": ["tv"], "priority": 3,
                           "actions": [{"action": "http", "label": etichetta,
                                        "url": f"{SERVER}/{argomento_risposte()}", "method": "POST",
                                        "body": risposta, "clear": len(pulsanti) == 1}
                                       for etichetta, risposta in pulsanti]}
        if click:
            msg["click"] = click
        dati = json.dumps(msg).encode("utf-8")
        req = urllib.request.Request(SERVER, data=dati, method="POST",
                                     headers={"Content-Type": "application/json", "User-Agent": "MyCinema"})
        if stop is not None and stop.is_set():
            return
        with rete_sicura.apri_api(req, {"ntfy.sh"}, 15, consenti_redirect=False) as r:
            return r.status
    _avvia(lambda: _prova(lavora), app, stop, "notifica-pulsanti-telefono")
    return True


def risposte():
    """Le risposte arrivate dall'ultima volta: [testo]. Legge solo quelle nuove (ricorda l'ultima)."""
    if not attive():   # spento: MyCinema non contatta ntfy per nessun motivo
        return []
    da = impostazioni.carica().get("ntfy_ultima_risposta") or "12h"
    url = f"{SERVER}/{argomento_risposte()}/json?poll=1&since={da}"
    req = urllib.request.Request(url, headers={"User-Agent": "MyCinema"})
    with rete_sicura.apri_api(req, {"ntfy.sh"}, 15, consenti_redirect=False) as r:
        righe = r.read().decode("utf-8", "replace").splitlines()
    out, ultima = [], None
    for riga in righe:
        try:
            m = json.loads(riga)
        except ValueError:
            continue
        if m.get("event") == "message":
            out.append(m.get("message") or "")
            ultima = m.get("id")
    if ultima:
        impostazioni.imposta("ntfy_ultima_risposta", ultima)
    return out
