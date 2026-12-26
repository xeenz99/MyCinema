"""Conservative, read-only detection of unexpectedly absent library videos.

Reuse the ordinary local inventory; no extra traversal, decoding, or playback work.
The registry is advisory only and never authorizes moving or deleting anything.
"""
from itertools import count
import logging
import os
import stat
import threading
import time
import uuid

from core import android, registri

ATTESA = 60
MASSIMO_CONTROLLI = 32
MASSIMO_AVVISI = 3
_blocco = threading.RLock()
consegna = threading.Lock()
_ultime = {}
_iniziali = {}
# On Windows a coarse monotonic clock can assign the same tick to several inventories.
# Order operations with a process-local counter; persisted marks from an earlier process
# cannot refer to an inventory still in flight.
_ordini = count(1)
_sessione = uuid.uuid4().hex
_ordine_blocco = threading.Lock()


def _ordine():
    with _ordine_blocco:
        return next(_ordini)


def chiave(p):
    return os.path.normcase(os.path.abspath(p))


def _file():
    return os.path.join(android.cartella_dati(crea=False), "file_mancanti.json")


def identita(s):
    return [s.st_dev, s.st_ino] if s.st_ino else None


def firma(s):
    i = identita(s)
    return i + [s.st_size, s.st_mtime_ns] if i and stat.S_ISREG(s.st_mode) else None


def _directory(p):
    s = os.stat(p)
    return identita(s) if stat.S_ISDIR(s.st_mode) and not getattr(s, "st_file_attributes", 0) & 0x400 else None


def inizia(cartella, foto):
    foto.update(radice=chiave(cartella), ordine=_ordine(), sessione=_sessione,
                completa=True, directory={}, video={}, nomi={}, riconosciuti=set())
    try:
        foto["id_radice"] = _directory(cartella)
        if foto["id_radice"] is None:
            foto["completa"] = False
    except OSError:
        foto["completa"] = False


def directory(foto, p):
    try:
        i = _directory(p)
        if i:
            foto["directory"][chiave(p)] = i
        else:
            foto["completa"] = False
    except OSError:
        foto["completa"] = False


def fine(foto):
    try:
        foto["completa"] = bool(foto["completa"] and _directory(foto["radice"]) == foto.get("id_radice"))
    except OSError:
        foto["completa"] = False


def _carica():
    d = registri.leggi(_file(), dict, rigorosa=True)
    if not d:
        return {"voci": {}, "rimossi": {}, "directory": {}}
    if not all(isinstance(d.get(k), dict) for k in ("voci", "rimossi", "directory")):
        raise ValueError("invalid missing-file inventory")
    return d


def _antenati(p, cartella, dirs):
    out = []
    padre = os.path.dirname(p)
    while padre in dirs:
        out.append([padre, dirs[padre]])
        if padre == cartella:
            break
        padre = os.path.dirname(padre)
    return out


def _assente(p, v, radice, id_radice):
    """Only ENOENT on the same accessible directory/volume is evidence of absence."""
    try:
        if _directory(radice) != id_radice:
            return False
    except OSError:
        return False
    try:
        os.stat(p)
        return False
    except FileNotFoundError:
        pass
    except OSError:
        return False
    for padre, ident in v.get("antenati", []):
        try:
            attuale = _directory(padre)
        except FileNotFoundError:
            continue
        except OSError:
            return False
        return attuale == ident and ident[0] == v["firma"][0]
    return False


def rimossi(voci):
    """Successful intentional removal only; tolerate a race with a still-running inventory.

    voci contains (path, four-part stat signature). Advisory registry failure must never
    interfere with a verified deletion, quarantine, rollback or restore.
    """
    try:
        with _blocco:
            d = _carica()
            modificato = False
            for p, f in voci:
                if not f:
                    continue
                k = chiave(p)
                marca = {"firma": f, "ordine": _ordine(), "sessione": _sessione}
                # A first scan may already be reading the old path. Until a baseline
                # exists this needs no disk write, only a short-lived in-memory mark.
                if not d.get("radice"):
                    _iniziali.setdefault(_file(), {})[k] = marca
                    continue
                v = d["voci"].get(k)
                if v and (v.get("firma") == f or not os.path.lexists(p)):
                    del d["voci"][k]
                    modificato = True
                try:
                    dentro = os.path.commonpath([k, d["radice"]]) == d["radice"]
                except ValueError:
                    dentro = False
                if not dentro:
                    # A different library may already be undergoing its first scan.
                    _iniziali.setdefault(_file(), {})[k] = marca
                    continue
                d["rimossi"][k] = marca
                modificato = True
            if modificato:
                registri.scrivi(_file(), d)
    except Exception:
        logging.exception("file mancanti: rimozione non registrata")


def aggiorna(foto, ora=None):
    """Return up to three pending warnings, after two trusted observations at least a minute apart."""
    if not foto.get("completa") or not foto.get("id_radice") or foto.get("sessione") != _sessione:
        return []
    ora = time.time() if ora is None else ora
    with _blocco:
        percorso = _file()
        if foto["ordine"] <= _ultime.get(percorso, -1):
            return []
        d = _carica()
        radice, id_radice = foto["radice"], foto["id_radice"]
        if _directory(radice) != id_radice:
            return []
        stessa = d.get("radice") == radice and d.get("id_radice") == id_radice
        vecchie = d["voci"] if stessa else {}
        present = foto["video"]
        identita_presenti = {tuple(f) for f in present.values()}
        nuove, rimaste = {}, {}
        # A scan begun before a removal may still contain the old path. A later scan
        # can safely forget the tombstone (including when the same file was restored).
        for p, r in {**d["rimossi"], **_iniziali.get(percorso, {})}.items():
            if r.get("sessione") == _sessione and r["ordine"] > foto["ordine"]:
                rimaste[p] = r
        for p in foto["riconosciuti"]:
            f = present.get(p)
            if f and p not in rimaste:
                nuove[p] = {"firma": f, "nome": foto["nomi"].get(p, os.path.basename(p))}
        candidati = []
        for p, v in vecchie.items():
            if p in present or p in rimaste or tuple(v["firma"]) in identita_presenti:
                continue   # still there, deliberately removed, or the same file was renamed/moved
            x = dict(v)
            x.setdefault("antenati", _antenati(p, radice, d["directory"]))
            nuove[p] = x
            candidati.append((p, x))
        # Bounded stat calls; rotate when many paths disappear. Keep unexamined candidates.
        candidati.sort(key=lambda t: t[1].get("controllato", 0))
        avvisi = []
        for p, v in candidati[:MASSIMO_CONTROLLI]:
            v["controllato"] = ora
            if not _assente(p, v, radice, id_radice):
                v.pop("dal", None)
                continue
            dal = v.get("dal")
            if dal is None or ora < dal:
                v["dal"] = ora
            elif ora - dal >= ATTESA and len(avvisi) < MASSIMO_AVVISI:
                avvisi.append((p, v["firma"], dal, v.get("nome") or os.path.basename(p)))
        nuovo = {"radice": radice, "id_radice": id_radice, "voci": nuove,
                 "directory": foto["directory"], "rimossi": rimaste}
        if nuovo != d:
            registri.scrivi(percorso, nuovo)
        _ultime[percorso] = foto["ordine"]
        _iniziali.pop(percorso, None)
        return avvisi


def attuale(avviso, cartella):
    p, f, dal, _nome = avviso
    with _blocco:
        d = _carica()
        v = d["voci"].get(p)
        return bool(v and v.get("firma") == f and v.get("dal") == dal
                    and chiave(cartella) == d.get("radice")
                    and _assente(p, v, d["radice"], d["id_radice"]))


def conferma(avvisi):
    if not avvisi:
        return
    with _blocco:
        d = _carica()
        modificato = False
        for p, f, dal, _nome in avvisi:
            v = d["voci"].get(p)
            if v and v.get("firma") == f and v.get("dal") == dal:
                del d["voci"][p]
                modificato = True
        if modificato:
            registri.scrivi(_file(), d)
