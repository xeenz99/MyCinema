"""Impostazioni generali di MyCinema.

Il file JSON viene scritto in modo atomico. Prima di sostituire un file valido
ne viene conservata una copia .bak; un JSON danneggiato viene preservato per
diagnosi e, se possibile, recuperato dalla copia precedente.
"""

import copy
import json
import os
import shutil
import threading
import time
from datetime import datetime

from core import android

PREDEFINITE = {
    "tema": "Scuro",               # Scuro / Chiaro / Sistema
    "sfondo": True,                # chiudendo la finestra resta l'icona vicino all'orologio
    "notifiche": True,
    "barra_classica": False,       # usa la barra del titolo di Windows invece di quella integrata
    "avvisa_disco_pct": 10,        # avviso quando un disco ha meno del 10% libero
    "auto_cancella_dopo": 1,      # episodi successivi già visti prima di eliminare il precedente
}

_cache = {"firma": None, "dati": None}
_blocco = threading.RLock()
_ultimo_recupero = None


def _file():
    return os.path.join(android.cartella_dati(), "impostazioni.json")


def _firma():
    try:
        st = os.stat(_file())
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def _leggi_json(percorso):
    """Legge un oggetto JSON; rifiuta liste, numeri e valori null."""
    with open(percorso, encoding="utf-8") as f:
        dati = json.load(f)
    if not isinstance(dati, dict):
        raise ValueError("Il contenuto delle impostazioni non è un oggetto JSON")
    return dati


def _preserva_corrotto(percorso):
    """Crea una copia diagnostica senza spostare né modificare l'originale."""
    if not os.path.isfile(percorso):
        return None
    timbro = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    destinazione = percorso + ".corrotto-" + timbro
    try:
        shutil.copy2(percorso, destinazione)
        return destinazione
    except OSError:
        return None


def _scrivi_atomico(percorso, contenuto):
    cartella = os.path.dirname(percorso)
    os.makedirs(cartella, exist_ok=True)
    temporaneo = percorso + ".tmp"
    try:
        with open(temporaneo, "w", encoding="utf-8", newline="\n") as f:
            f.write(contenuto)
            f.flush()
            os.fsync(f.fileno())
        # Su Windows antivirus e indicizzatori possono bloccare per un istante
        # il file di destinazione: manteniamo i tentativi già previsti nella
        # versione originale, senza rinunciare alla sostituzione atomica.
        for tentativo in range(10):
            try:
                os.replace(temporaneo, percorso)
                break
            except PermissionError:
                if tentativo == 9:
                    raise
                time.sleep(0.2)
    finally:
        try:
            if os.path.exists(temporaneo):
                os.remove(temporaneo)
        except OSError:
            pass


def _carica_da_file(percorso):
    try:
        return _leggi_json(percorso)
    except (OSError, ValueError, UnicodeError):
        return None


def carica():
    """Carica le impostazioni, recuperando dalla copia .bak se il JSON è danneggiato.

    Il file originale danneggiato non viene mai sovrascritto durante la lettura.
    Se non esiste una copia valida, restituisce i valori predefiniti in memoria.
    """
    global _ultimo_recupero
    firma = _firma()
    with _blocco:
        if _cache["dati"] is not None and firma == _cache["firma"]:
            return copy.deepcopy(_cache["dati"])

        percorso = _file()
        dati = _carica_da_file(percorso) if firma is not None else None
        recupero = None
        if dati is None:
            preservato = _preserva_corrotto(percorso) if firma is not None else None
            backup = _carica_da_file(percorso + ".bak")
            if backup is not None:
                dati = backup
                recupero = {"esito": "backup", "copia_corrotta": preservato}
            elif firma is not None:
                recupero = {"esito": "predefinite", "copia_corrotta": preservato}

        if dati is None:
            dati = {}
        risultato = dict(PREDEFINITE)
        risultato.update(dati)
        _ultimo_recupero = recupero
        _cache["firma"], _cache["dati"] = firma, risultato
        return copy.deepcopy(risultato)


def stato_recupero():
    """Restituisce l'ultimo esito di recupero, senza esporre valori o segreti."""
    with _blocco:
        return copy.deepcopy(_ultimo_recupero)


def salva(dati):
    """Salva le impostazioni senza lasciare file JSON parziali."""
    global _ultimo_recupero
    if not isinstance(dati, dict):
        raise TypeError("Le impostazioni devono essere un dizionario")

    # Serializza prima di toccare file esistenti: valori non JSON-validi non
    # devono compromettere né il file corrente né la copia di sicurezza.
    contenuto = json.dumps(dati, indent=2, ensure_ascii=False) + "\n"
    percorso = _file()
    backup = percorso + ".bak"

    with _blocco:
        os.makedirs(os.path.dirname(percorso), exist_ok=True)
        corrente = _carica_da_file(percorso)
        backup_valido = _carica_da_file(backup)
        if corrente is not None:
            # La copia .bak viene aggiornata solo partendo da un JSON valido.
            with open(percorso, "r", encoding="utf-8", newline="") as f:
                precedente = f.read()
            _scrivi_atomico(backup, precedente)
        else:
            if os.path.isfile(percorso):
                # Anche un salvataggio diretto (senza una precedente carica())
                # deve preservare il JSON corrotto prima di sostituirlo.
                if _preserva_corrotto(percorso) is None:
                    raise OSError("Impossibile conservare la copia delle impostazioni danneggiate")
            if backup_valido is None:
                # Al primo avvio (o senza alcuna copia valida) prepara prima il
                # backup: un'interruzione durante il salvataggio non lascia entrambi
                # i file assenti o incompleti.
                _scrivi_atomico(backup, contenuto)

        _scrivi_atomico(percorso, contenuto)
        d = dict(PREDEFINITE)
        d.update(copy.deepcopy(dati))
        _cache["firma"], _cache["dati"] = _firma(), d
        _ultimo_recupero = None


def imposta(chiave, valore):
    d = carica()
    d[chiave] = valore
    salva(d)
    return d
