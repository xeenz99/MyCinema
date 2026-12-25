"""Selezione della lingua e traduzioni per MyCinema.

Le traduzioni sono caricate da ui_web/traduzioni/<codice>.json. La preferenza utente è
memorizzata nelle impostazioni già esistenti; in assenza si usa l’italiano.
La scelta automatica segue la lingua UI di Windows.
"""
import ctypes
import json
import locale
import os
import string
import sys

from core import impostazioni

LINGUE_SUPPORTATE = ("it", "en")
_CARTELLA_LINGUE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "ui_web", "traduzioni")
_CACHE = {}
_PREFERITA = {}   # «valore»: lingua scelta letta una volta dalle impostazioni; aggiornata da imposta_lingua()


def _lingua_windows():
    """Restituisce it/en in base alla lingua UI di Windows, oppure None."""
    if sys.platform != "win32":
        return None
    try:
        langid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        nome = locale.windows_locale.get(int(langid), "")
        codice = nome.split("_", 1)[0].split("-", 1)[0].lower()
        return codice if codice in LINGUE_SUPPORTATE else None
    except Exception:
        return None


def _carica(codice):
    if codice in _CACHE:
        return _CACHE[codice]
    percorso = os.path.join(_CARTELLA_LINGUE, codice + ".json")
    try:
        with open(percorso, encoding="utf-8") as f:
            dati = json.load(f)
        if not isinstance(dati, dict):
            dati = {}
    except (OSError, ValueError, TypeError):
        dati = {}
    _CACHE[codice] = dati
    return dati


def lingua_attiva():
    """La lingua di chi sta chiedendo: ogni telefono e ogni TV può avere la sua; altrimenti quella del PC."""
    if impostazioni.dispositivo.get():
        sua = impostazioni.del_dispositivo().get("lingua")
        if sua in LINGUE_SUPPORTATE and sua != "auto":
            return sua
    return lingua_pc()


def lingua_pc():
    """Quella scelta sul PC: vale per la libreria, le trame e le copertine. Preferenza salvata, lingua di Windows, infine italiano."""
    if "valore" not in _PREFERITA:
        try:
            _PREFERITA["valore"] = str(impostazioni.carica().get("lingua", "it")).strip().lower()
        except Exception:
            _PREFERITA["valore"] = ""
    preferita = _PREFERITA["valore"]
    if preferita in LINGUE_SUPPORTATE:
        return preferita
    return (_lingua_windows() or "it") if preferita == "auto" else "it"


def imposta_lingua(codice):
    """Salva it/en o ripristina «Come Windows» con auto."""
    codice = str(codice or "").strip().lower()
    if codice not in (*LINGUE_SUPPORTATE, "auto"):
        raise ValueError("Lingua non supportata: " + codice)
    impostazioni.imposta("lingua", codice)
    _PREFERITA["valore"] = codice
    return codice


class _SegnapostoMancante(dict):
    def __missing__(self, nome):
        return "{" + nome + "}"


def _formatta(testo, valori):
    try:
        return string.Formatter().vformat(testo, (), _SegnapostoMancante(valori))
    except (ValueError, KeyError, IndexError, AttributeError):
        # Una traduzione con parentesi graffe malformate non deve interrompere l'interfaccia.
        return testo


def t(chiave, ripiego=None, **valori):
    """Traduzione con ricaduta lingua attiva -> italiano -> chiave."""
    chiave = str(chiave)
    attiva = lingua_attiva()
    testo = _carica(attiva).get(chiave)
    if not isinstance(testo, str) and attiva != "it":
        testo = _carica("it").get(chiave)
    if not isinstance(testo, str):
        testo = chiave if ripiego is None else ripiego
    return _formatta(testo, valori)


def _reset_cache():
    """Utilità interna per prove e ricaricamento esplicito dei cataloghi."""
    _CACHE.clear()
    _PREFERITA.clear()
