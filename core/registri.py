"""Piccoli registri JSON personali che non si devono perdere: lettura che non scambia un guasto per «vuoto», scrittura atomica."""
import json
import logging
import os
import shutil
import threading
import time

_nota = set()


class Illeggibile(OSError):
    """Il registro c'è ma non si legge: chi cancella o sposta file deve fermarsi."""


def sostituisci(da, a):
    """os.replace, with patience: on Windows antivirus and indexers hold a file for an instant, and what was being saved would be lost."""
    for tentativo in range(10):
        try:
            return os.replace(da, a)
        except PermissionError:
            if tentativo == 9:
                raise
            time.sleep(0.2)


def _apri(percorso, tipo):
    for tentativo in range(4):
        try:
            with open(percorso, encoding="utf-8") as f:
                d = json.load(f)
            if not isinstance(d, tipo):
                raise ValueError("struttura inattesa")
            return d
        except FileNotFoundError:
            raise
        except OSError:   # antivirus e indicizzatori bloccano un file per un istante
            if tentativo == 3:
                raise
            time.sleep(0.1)


def apri(percorso):
    """Whatever JSON is in the file, waiting for whoever holds it for an instant; every fault is raised."""
    return _apri(percorso, object)


def leggi(percorso, tipo, rigorosa=False):
    """Il contenuto; vuoto solo se il registro non è mai esistito. Rovinato: vale la copia precedente, o Illeggibile se rigorosa."""
    try:
        return _apri(percorso, tipo)
    except FileNotFoundError:
        if not os.path.exists(percorso + ".prima"):
            return tipo()
        guasto = "sparito"
    except (OSError, ValueError) as exc:
        guasto = exc
    if rigorosa:
        raise Illeggibile(f"registro non leggibile: {os.path.basename(percorso)}")
    if percorso not in _nota:
        _nota.add(percorso)
        logging.error("registro %s non leggibile (%s): uso la copia precedente", os.path.basename(percorso), guasto)
    try:
        return _apri(percorso + ".prima", tipo)
    except (OSError, ValueError):
        return tipo()


def per_modificare(percorso, tipo):
    """Il contenuto di un registro che si sta per riscrivere. Rovinato vale la copia di prima; tenuto occupato da un altro
    programma ci si ferma (Illeggibile), perché salvando si perderebbe quello che c'è dentro."""
    try:
        return _apri(percorso, tipo)
    except (FileNotFoundError, ValueError):
        return leggi(percorso, tipo)
    except OSError as exc:
        raise Illeggibile(f"registro occupato: {os.path.basename(percorso)}") from exc


def scrivi(percorso, dati):
    """Sostituzione atomica; la versione buona di prima resta accanto, quella rovinata si conserva a parte."""
    os.makedirs(os.path.dirname(percorso), exist_ok=True)
    tmp = f"{percorso}.{os.getpid()}-{threading.get_ident()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(dati, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        try:
            _apri(percorso, (dict, list))
            shutil.copyfile(percorso, percorso + ".prima")
        except ValueError:
            shutil.copyfile(percorso, percorso + ".rovinato")
        except FileNotFoundError:
            pass
        sostituisci(tmp, percorso)
        _nota.discard(percorso)
    finally:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass
