"""Ultime notifiche del profilo, per la campanella: quelle di Windows e del telefono spariscono, qui restano.

Registrare una notifica non deve mai impedire di mostrarla: chi chiama usa `annota`, che non solleva errori."""
import json
import logging
import os
import threading
import time

from core import percorsi_profili

MASSIMO = 50
RIPETUTA = 600   # secondi: un nuovo tentativo di consegna non crea una seconda voce
_blocco = threading.RLock()

# Dove porta una notifica. I titoli tradotti passano da lingua.t; gli altri sono fissi nel programma.
_PAGINE = {
    "Nuovi episodi usciti": "uscite", "Nuovi arrivi nella libreria": "home", "Arrivati dalla tua lista": "home",
    "Raccolta: da controllare": "raccolta", "Pulizia automatica": "impostazioni/pulizia",
    "Già visti": "impostazioni/pulizia", "Telefono pieno": "telefono", "Visto dal telefono ✓": "telefono",
    "TV e streaming pronto": "streaming", "Ti sei addormentato? 😴": "home",
}


def _file():
    return percorsi_profili.percorso_personale("notifiche.json")


def _pagina(titolo):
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
    os.replace(temporaneo, percorso)


def registra(titolo, testo, *, pagina=None):
    titolo, testo, ora = str(titolo)[:200], str(testo)[:1000], time.time()
    with _blocco:
        voci = elenco()
        if any(v["titolo"] == titolo and v["testo"] == testo and 0 <= ora - v["quando"] < RIPETUTA for v in voci):
            return False
        ident = max([int(ora * 1000)] + [v["id"] + 1 for v in voci])
        _salva([{"id": ident, "quando": ora, "titolo": titolo, "testo": testo,
                 "pagina": _pagina(titolo) if pagina is None else pagina, "letta": False}] + voci)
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


def non_lette():
    return sum(1 for v in elenco() if not v["letta"])
