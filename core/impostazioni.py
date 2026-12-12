"""Impostazioni generali di MyCinema (tema, avvio con Windows, sottofondo, notifiche)."""

import copy
import json
import os
import threading
import time

from core import android

PREDEFINITE = {
    "tema": "Scuro",               # Scuro / Chiaro / Sistema
    "sfondo": True,                # chiudendo la finestra resta l'icona vicino all'orologio
    "notifiche": True,
    "barra_classica": False,       # usa la barra del titolo di Windows invece di quella integrata
    "avvisa_disco_pct": 10,        # avviso quando un disco ha meno del 10% libero
}


def _file():
    return os.path.join(android.cartella_dati(), "impostazioni.json")


_cache = {"firma": None, "dati": None}
_blocco = threading.Lock()


def _firma():
    try:
        st = os.stat(_file())
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def carica():
    """Le impostazioni restano in memoria: il file si rilegge solo se è cambiato (controllo leggerissimo)."""
    firma = _firma()
    with _blocco:
        if firma is None or firma != _cache["firma"]:
            dati = dict(PREDEFINITE)
            try:
                with open(_file(), encoding="utf-8") as f:
                    dati.update(json.load(f))
            except (OSError, ValueError):
                pass
            _cache["firma"], _cache["dati"] = firma, dati
        return copy.deepcopy(_cache["dati"])


def salva(dati):
    with _blocco:
        tmp = _file() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(dati, f, indent=2, ensure_ascii=False)
        for _ in range(10):   # se un antivirus lo tiene aperto un attimo, riprovo
            try:
                os.replace(tmp, _file())
                break
            except PermissionError:
                time.sleep(0.2)
        else:
            os.replace(tmp, _file())
        d = dict(PREDEFINITE)
        d.update(copy.deepcopy(dati))
        _cache["firma"], _cache["dati"] = _firma(), d


def imposta(chiave, valore):
    d = carica()
    d[chiave] = valore
    salva(d)
    return d
