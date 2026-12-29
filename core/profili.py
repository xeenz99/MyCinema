"""Registro dei profili locali, senza credenziali in chiaro."""
import copy
from contextlib import contextmanager
import json
import logging
import os
import re
import shutil
import threading
import uuid
from datetime import datetime

from core import android, registri

_BLOCCO = threading.RLock()
_REVISIONE_ATTIVO = 0
_ID_VALIDO = re.compile(r"^[a-zA-Z0-9_-]{1,80}$")
_VERSIONE = 1


def _percorso():
    return os.path.join(android.cartella_dati(), "profili.json")


def _predefinito():
    return {"versione": _VERSIONE, "attivo": "principale",
            "profili": [{"id": "principale", "nome": "Profilo principale", "creato": None, "dati_migrati": False}]}


def _valida(dati):
    if not isinstance(dati, dict) or dati.get("versione") != _VERSIONE:
        raise ValueError("Registro profili non valido o versione non supportata.")
    voci = dati.get("profili")
    if not isinstance(voci, list) or not voci:
        raise ValueError("Il registro deve contenere almeno un profilo.")
    ids = set()
    for voce in voci:
        if not isinstance(voce, dict):
            raise ValueError("Voce profilo non valida.")
        pid = voce.get("id")
        nome = voce.get("nome")
        if not isinstance(pid, str) or not _ID_VALIDO.fullmatch(pid):
            raise ValueError("Identificativo profilo non valido.")
        if pid in ids:
            raise ValueError("Identificativo profilo duplicato.")
        if not isinstance(nome, str) or not nome.strip() or len(nome) > 80:
            raise ValueError("Nome profilo non valido.")
        ids.add(pid)
        if "dati_migrati" in voce and not isinstance(voce["dati_migrati"], bool):
            raise ValueError("Stato di migrazione profilo non valido.")
        for chiave in ("password", "token", "segreto", "credenziali"):
            if chiave in voce:
                raise ValueError("Il registro profili non può contenere credenziali.")
    if dati.get("attivo") not in ids:
        raise ValueError("Il profilo attivo non esiste nel registro.")
    return dati


def carica():
    """Legge il registro; se non esiste, espone il profilo legacy senza scrivere file."""
    percorso = _percorso()
    with _BLOCCO:
        try:
            with open(percorso, encoding="utf-8") as f:
                dati = json.load(f)
        except FileNotFoundError:
            return _predefinito()
        except (OSError, ValueError, UnicodeError) as exc:
            raise RuntimeError("Registro profili danneggiato: nessun profilo è stato cambiato.") from exc
        try:
            return copy.deepcopy(_valida(dati))
        except ValueError as exc:
            raise RuntimeError(f"Registro profili non valido: {exc}") from exc


def salva(dati):
    """Salva il registro in modo atomico, conservando la versione precedente in .bak."""
    global _REVISIONE_ATTIVO
    dati = copy.deepcopy(dati)
    _valida(dati)
    percorso = _percorso()
    temporaneo = percorso + ".tmp"
    contenuto = json.dumps(dati, ensure_ascii=False, indent=2) + "\n"
    with _BLOCCO:
        try:
            precedente = id_attivo()
        except RuntimeError:
            precedente = None
        os.makedirs(os.path.dirname(percorso), exist_ok=True)
        if os.path.isfile(percorso):
            shutil.copy2(percorso, percorso + ".bak")
        try:
            with open(temporaneo, "w", encoding="utf-8", newline="\n") as f:
                f.write(contenuto)
                f.flush()
                os.fsync(f.fileno())
            registri.sostituisci(temporaneo, percorso)
            if precedente != dati["attivo"]:
                _REVISIONE_ATTIVO += 1
        finally:
            try:
                if os.path.exists(temporaneo):
                    os.remove(temporaneo)
            except OSError:
                pass


def cartella_dati(profilo_id=None):
    """Cartella dei dati personali; il profilo principale continua a usare i file legacy."""
    pid = profilo_id or id_attivo()
    if not isinstance(pid, str) or not _ID_VALIDO.fullmatch(pid):
        raise ValueError("Identificativo profilo non valido.")
    if pid == "principale":
        return android.cartella_dati()
    percorso = os.path.join(android.cartella_dati(), "profili", pid)
    os.makedirs(percorso, exist_ok=True)
    return percorso


def elenco():
    return carica()["profili"]


def id_attivo():
    return carica()["attivo"]


def attivo():
    dati = carica()
    return next(copy.deepcopy(v) for v in dati["profili"] if v["id"] == dati["attivo"])


def contesto_attivo():
    """Identità e revisione locale, inclusi cambi A → B → A."""
    with _BLOCCO:
        return id_attivo(), _REVISIONE_ATTIVO


@contextmanager
def mantieni_attivo(profilo_id=None):
    """Serializza una breve operazione locale con il cambio di profilo."""
    with _BLOCCO:
        yield profilo_id is None or id_attivo() == profilo_id


def imposta_attivo(profilo_id):
    with _BLOCCO:
        dati = carica()
        if profilo_id not in {v["id"] for v in dati["profili"]}:
            raise KeyError("Profilo non trovato.")
        dati["attivo"] = profilo_id
        salva(dati)
        return attivo()


def crea(nome):
    """Un profilo di MyCinema: basta il nome."""
    nome = str(nome or "").strip()[:80]
    if not nome:
        raise ValueError("Inserisci un nome per il profilo.")
    dati = carica()
    if any(v["nome"].casefold() == nome.casefold() for v in dati["profili"]):
        raise ValueError("C'è già un profilo con questo nome.")
    voce = {"id": uuid.uuid4().hex, "nome": nome, "creato": datetime.now().astimezone().isoformat(timespec="seconds")}
    dati["profili"].append(voce)
    salva(dati)
    return copy.deepcopy(voce)


def elimina(profilo_id):
    """Toglie un profilo che non è in uso. I suoi dati non passano a nessun altro profilo.

    La cartella viene spostata intera in profili-eliminati, da cui si può recuperare a mano. L'identificativo
    non viene mai riusato: i punti rimasti sui dispositivi per questo profilo non appartengono più a nessuno."""
    if profilo_id == "principale":
        raise ValueError("Il profilo principale non si può eliminare.")
    with _BLOCCO:
        dati = carica()
        voce = next((v for v in dati["profili"] if v["id"] == profilo_id), None)
        if voce is None:
            raise ValueError("Profilo non trovato.")
        if dati["attivo"] == profilo_id:
            raise ValueError("Questo profilo è in uso: passa prima a un altro profilo.")
        radice = android.cartella_dati()
        cartella = os.path.join(radice, "profili", profilo_id)
        copia = None
        if os.path.lexists(cartella):
            if os.path.islink(cartella) or not os.path.isdir(cartella):
                raise RuntimeError("La cartella del profilo non è valida: non è stato eliminato niente.")
            eliminati = os.path.join(radice, "profili-eliminati")
            os.makedirs(eliminati, exist_ok=True)
            copia = os.path.join(eliminati, datetime.now().strftime("%Y%m%d-%H%M%S-") + profilo_id)
            os.rename(cartella, copia)   # stesso disco: o tutta o niente
        dati["profili"] = [v for v in dati["profili"] if v["id"] != profilo_id]
        try:
            salva(dati)
        except BaseException:
            if copia:
                os.rename(copia, cartella)
            raise
        try:   # la password salvata non serve alla copia
            os.remove(os.path.join(radice, "credenziali", profilo_id + ".dpapi"))
        except FileNotFoundError:
            pass
        except OSError:
            logging.exception("credenziale del profilo eliminato")
        return copy.deepcopy(voce)
