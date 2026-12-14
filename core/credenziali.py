"""Archivio locale delle credenziali protetto con Windows DPAPI.

I segreti vengono cifrati per l'utente Windows corrente. Non esiste un ripiego
in chiaro: se DPAPI non è disponibile, il salvataggio fallisce in modo esplicito.
"""
import ctypes
import json
import os
import re
import threading
from ctypes import wintypes

from core import android

_BLOCCO = threading.RLock()
_ENTROPIA = b"MyCinema credential store v1"
_ID_VALIDO = re.compile(r"^[a-zA-Z0-9_-]{1,80}$")


class _DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]


def _blob(dati):
    buffer = ctypes.create_string_buffer(dati or b"")
    return _DATA_BLOB(len(dati), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_byte))), buffer


def _api_dpapi():
    if os.name != "nt":
        raise RuntimeError("La protezione delle credenziali richiede Windows DPAPI.")
    crypt = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    crypt.CryptProtectData.argtypes = [
        ctypes.POINTER(_DATA_BLOB), wintypes.LPCWSTR, ctypes.POINTER(_DATA_BLOB),
        wintypes.LPVOID, wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(_DATA_BLOB)
    ]
    crypt.CryptProtectData.restype = wintypes.BOOL
    crypt.CryptUnprotectData.argtypes = [
        ctypes.POINTER(_DATA_BLOB), ctypes.POINTER(wintypes.LPWSTR),
        ctypes.POINTER(_DATA_BLOB), wintypes.LPVOID, wintypes.LPVOID,
        wintypes.DWORD, ctypes.POINTER(_DATA_BLOB)
    ]
    crypt.CryptUnprotectData.restype = wintypes.BOOL
    kernel.LocalFree.argtypes = [wintypes.HLOCAL]
    kernel.LocalFree.restype = wintypes.HLOCAL
    return crypt, kernel


def _proteggi(dati):
    crypt, kernel = _api_dpapi()
    sorgente, keep_sorgente = _blob(dati)
    entropia, keep_entropia = _blob(_ENTROPIA)
    destinazione = _DATA_BLOB()
    if not crypt.CryptProtectData(ctypes.byref(sorgente), "MyCinema", ctypes.byref(entropia),
                                  None, None, 0x1, ctypes.byref(destinazione)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(destinazione.pbData, destinazione.cbData)
    finally:
        kernel.LocalFree(destinazione.pbData)


def _decifra(dati):
    crypt, kernel = _api_dpapi()
    sorgente, keep_sorgente = _blob(dati)
    entropia, keep_entropia = _blob(_ENTROPIA)
    destinazione = _DATA_BLOB()
    if not crypt.CryptUnprotectData(ctypes.byref(sorgente), None, ctypes.byref(entropia),
                                    None, None, 0x1, ctypes.byref(destinazione)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(destinazione.pbData, destinazione.cbData)
    finally:
        kernel.LocalFree(destinazione.pbData)


def _percorso(profilo_id):
    if not isinstance(profilo_id, str) or not _ID_VALIDO.fullmatch(profilo_id):
        raise ValueError("Identificativo profilo non valido.")
    return os.path.join(android.cartella_dati(), "credenziali", profilo_id + ".dpapi")


def salva(profilo_id, credenziali):
    """Cifra e salva un dizionario di segreti senza scriverli mai in chiaro su disco."""
    if not isinstance(credenziali, dict):
        raise TypeError("Le credenziali devono essere un dizionario.")
    contenuto = json.dumps(credenziali, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    cifrato = _proteggi(contenuto)
    percorso = _percorso(profilo_id)
    temporaneo = percorso + ".tmp"
    with _BLOCCO:
        os.makedirs(os.path.dirname(percorso), exist_ok=True)
        try:
            with open(temporaneo, "wb") as f:
                f.write(cifrato)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temporaneo, percorso)
        finally:
            try:
                if os.path.exists(temporaneo):
                    os.remove(temporaneo)
            except OSError:
                pass


def carica(profilo_id):
    """Restituisce i segreti del profilo; None se il profilo non ha ancora credenziali."""
    percorso = _percorso(profilo_id)
    with _BLOCCO:
        try:
            with open(percorso, "rb") as f:
                cifrato = f.read()
        except FileNotFoundError:
            return None
    try:
        dati = json.loads(_decifra(cifrato).decode("utf-8"))
    except (ValueError, UnicodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("Archivio credenziali danneggiato o non leggibile.") from exc
    if not isinstance(dati, dict):
        raise RuntimeError("Archivio credenziali non valido.")
    return dati


def esiste(profilo_id):
    return os.path.isfile(_percorso(profilo_id))
