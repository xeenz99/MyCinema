"""Ultime notifiche del profilo, per la campanella: quelle di Windows e del telefono spariscono, qui restano.

Registrare una notifica non deve mai impedire di mostrarla: chi chiama usa `annota`, che non solleva errori."""
import json
import logging
import os
import threading
import time

from core import percorsi_profili, registri

MASSIMO = 50
RIPETUTA = 600   # secondi: un nuovo tentativo di consegna non crea una seconda voce
PRIMA_DI_RIPETERE = 7 * 86400   # un avviso che descrive uno stato («3 file già visti») non torna uguale prima di una settimana
_blocco = threading.RLock()
# Descrivono com'è adesso: quello nuovo prende il posto del vecchio, invece di accumularsi nella campanella.
_DI_STATO = ("Già visti", "Raccolta: da controllare", "Sto per cancellarli")

# Dove porta una notifica. I titoli tradotti passano da lingua.t; gli altri sono fissi nel programma.
_PAGINE = {
    "Nuovi episodi usciti": "uscite", "Nuovi arrivi nella libreria": "home", "Arrivati dalla tua lista": "home",
    "Raccolta: da controllare": "raccolta", "Pulizia automatica": "impostazioni/pulizia",
    "Già visti": "impostazioni/pulizia", "Titoli recuperati: li cancello?": "impostazioni/pulizia", "Li hai visti davvero?": "impostazioni/pulizia", "Sto per cancellarli": "impostazioni/pulizia", "Visto dal telefono ✓": "",
    "TV e streaming pronto": "streaming", "Ti sei addormentato? 😴": "home",
    "Un video non è più nella libreria": "controllo", "A video is no longer in the library": "controllo",
}


def _file():
    return percorsi_profili.percorso_personale("notifiche.json")


def pagina_di(titolo):
    from core import lingua
    if titolo in {lingua.t("desktop.update_title"), lingua.t("desktop.updated_title")}:
        return "impostazioni/backup"
    return _PAGINE.get(titolo, "")


def _valida(v):
    return (isinstance(v, dict) and type(v.get("id")) is int and isinstance(v.get("quando"), (int, float))
            and all(isinstance(v.get(k), str) for k in ("titolo", "testo", "pagina")) and type(v.get("letta")) is bool)


def elenco():
    """Dalla più recente. Un file illeggibile vale come elenco vuoto: sono solo promemoria."""
    try:
        with open(_file(), encoding="utf-8") as f:
            voci = json.load(f)
    except (OSError, ValueError):
        return []
    return [v for v in voci if _valida(v)][:MASSIMO] if isinstance(voci, list) else []


def _salva(voci):
    percorso = _file()
    os.makedirs(os.path.dirname(percorso), exist_ok=True)
    temporaneo = percorso + ".tmp"
    with open(temporaneo, "w", encoding="utf-8") as f:
        json.dump(voci[:MASSIMO], f, ensure_ascii=False, indent=1)
    registri.sostituisci(temporaneo, percorso)


def _di_stato(titolo):
    from core import lingua
    return titolo in _DI_STATO or titolo in (lingua.t("shutdown.soon"), lingua.t("desktop.update_title"))


def gia_detto(titolo, testo):
    """Lo stesso stato, con le stesse parole, è già stato detto da poco: non serve un altro avviso."""
    return any(v["titolo"] == titolo and v["testo"] == testo and time.time() - v["quando"] < PRIMA_DI_RIPETERE for v in elenco())


def registra(titolo, testo, *, pagina=None):
    titolo, testo, ora = str(titolo)[:200], str(testo)[:1000], time.time()
    with _blocco:
        voci = elenco()
        if any(v["titolo"] == titolo and v["testo"] == testo and 0 <= ora - v["quando"] < RIPETUTA for v in voci):
            return False
        ident = max([int(ora * 1000)] + [v["id"] + 1 for v in voci])
        if _di_stato(titolo):
            voci = [v for v in voci if v["titolo"] != titolo]
        _salva([{"id": ident, "quando": ora, "titolo": titolo, "testo": testo,
                 "pagina": pagina_di(titolo) if pagina is None else pagina, "letta": False}] + voci)
        return True


def annota(titolo, testo, **altro):
    try:
        return registra(titolo, testo, **altro)
    except Exception:
        logging.exception("notifica non conservata")
        return False


def segna_lette(fino):
    """Segna lette solo le notifiche già mostrate: una arrivata nel frattempo resta nuova."""
    if type(fino) is not int:
        raise ValueError("Notifica non valida")
    with _blocco:
        voci = elenco()
        nuove = [v for v in voci if not v["letta"] and v["id"] <= fino]
        if nuove:
            for v in nuove:
                v["letta"] = True
            _salva(voci)
        return len(nuove)


def cancella(ident=None, fino=None):
    """Una sola, oppure tutte quelle che si stavano vedendo: una arrivata nel frattempo resta."""
    if type(ident if ident is not None else fino) is not int:
        raise ValueError("Notifica non valida")
    with _blocco:
        voci = elenco()
        restano = [v for v in voci if (v["id"] != ident if ident is not None else v["id"] > fino)]
        if len(restano) < len(voci):
            _salva(restano)
        return len(voci) - len(restano)


def ultimo_file_mancante():
    """For the TV's existing Home request; no additional polling, never send a path."""
    ora = time.time()
    return next(({k: v[k] for k in ("id", "testo")} for v in elenco()
                 if v["titolo"] in ("Un video non è più nella libreria", "A video is no longer in the library") and not v["letta"]
                 and 0 <= ora - v["quando"] <= 3600), None)


def non_lette():
    return sum(1 for v in elenco() if not v["letta"])


def dopo(ultimo, massimo=5):
    """Per l'app del telefono: gli avvisi non ancora letti arrivati dopo [ultimo]. Con ntfy acceso li manda già lui."""
    from core import notifiche_tel
    try:
        ultimo = int(ultimo)
    except (TypeError, ValueError):
        ultimo = -1
    voci = elenco()
    return {"ultimo": max((v["id"] for v in voci), default=0), "ntfy": notifiche_tel.attive(),
            "voci": [{k: v[k] for k in ("id", "titolo", "testo", "pagina")} for v in voci if v["id"] > ultimo and not v["letta"]][:massimo] if ultimo >= 0 else []}
