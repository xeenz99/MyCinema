"""PC leggero: le scansioni dei file (Syncthing, Jellyfin) non devono intasare il disco dei film.

- Syncthing: sulle cartelle dei film ricontrolla tutto una volta al giorno (i file nuovi li vede subito lo stesso),
  ignora i file ancora in scaricamento o in copia, usa un solo processo per le impronte e gira a bassa priorità.
  Mentre qualcuno guarda qualcosa su Jellyfin, le cartelle dei film vanno in pausa e ripartono dopo.
- Jellyfin: la scansione completa della libreria si fa di notte (i file nuovi li vede subito lo stesso).
"""
import json
import logging
import os
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

from core import impostazioni

ESCLUSI = ["*.!qB", "*.!qb", "*.dd_parziale", "*.part", "*.tmp", "*.crdownload", "*.partial"]
SCANSIONE_COMPLETA_S = 24 * 3600     # Syncthing: ricontrollo completo una volta al giorno
ATTESA_MODIFICHE_S = 300             # Syncthing: aspetta 5 minuti di calma prima di guardare i file cambiati
ORA_SCANSIONE_JELLYFIN = 4           # Jellyfin: scansione completa della libreria alle 4 di notte
_ORA = 36_000_000_000                # un'ora in «tick» di Jellyfin


def cartelle_da_proteggere(cartella_media=None):
    """Il disco dei film e le cartelle da cui la Raccolta prende i file nuovi (Download, Desktop\\Video…)."""
    out = [cartella_media] if cartella_media else []
    for c in impostazioni.carica().get("raccolta_cartelle") or []:
        p = c.get("percorso") if isinstance(c, dict) else c
        if p and p not in out:
            out.append(p)
    return out


# --------------------------------------------------------------------------- Syncthing
def _config_syncthing():
    """(indirizzo, chiave) dal config.xml di Syncthing, o (None, None) se non c'è."""
    for base in (os.environ.get("LOCALAPPDATA"), os.environ.get("APPDATA")):
        if not base:
            continue
        p = os.path.join(base, "Syncthing", "config.xml")
        if not os.path.isfile(p):
            continue
        try:
            gui = ET.parse(p).getroot().find("gui")
            chiave = (gui.findtext("apikey") or "").strip()
            ind = (gui.findtext("address") or "127.0.0.1:8384").strip()
            tls = (gui.get("tls") or "").lower() == "true"
            if ind.startswith("0.0.0.0") or ind.startswith("[::]"):
                ind = "127.0.0.1:" + ind.rsplit(":", 1)[-1]
            if chiave:
                return ("https://" if tls else "http://") + ind, chiave
        except Exception:
            logging.exception("config syncthing")
    return None, None


def _st(metodo, percorso, corpo=None, timeout=10):
    ind, chiave = _config_syncthing()
    if not ind:
        raise RuntimeError("Syncthing non trovato")
    dati = json.dumps(corpo).encode("utf-8") if corpo is not None else None
    req = urllib.request.Request(ind + percorso, data=dati, method=metodo,
                                 headers={"X-API-Key": chiave, "Content-Type": "application/json"})
    ctx = None
    if ind.startswith("https"):
        import ssl
        ctx = ssl._create_unverified_context()   # Syncthing usa un certificato suo, solo in locale
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
        testo = r.read().decode("utf-8", "replace")
    return json.loads(testo) if testo.strip().startswith(("{", "[")) else None


def syncthing_presente():
    try:
        return _st("GET", "/rest/system/ping", timeout=3) is not None
    except Exception:
        return False


def _dentro(percorso, cartelle):
    p = os.path.normcase(os.path.abspath(percorso or ""))
    for c in cartelle:
        c = os.path.normcase(os.path.abspath(c))
        if p == c or p.startswith(c.rstrip("\\/") + os.sep) or c.startswith(p.rstrip("\\/") + os.sep):
            return True
    return False


def cartelle_film_syncthing(cartelle_media):
    """Le cartelle di Syncthing che stanno nei dischi dei film (o li contengono)."""
    try:
        return [f for f in (_st("GET", "/rest/config/folders") or []) if _dentro(f.get("path"), cartelle_media)]
    except Exception:
        return []


def _syncthing_a_posto(f):
    return (f.get("rescanIntervalS", 0) >= SCANSIONE_COMPLETA_S and f.get("fsWatcherEnabled")
            and f.get("hashers") == 1)


def syncthing_leggero(cartelle_media):
    """True/False se Syncthing è già sistemato, None se non c'è o non sincronizza i film."""
    film = cartelle_film_syncthing(cartelle_media)
    if not film:
        return None
    return all(_syncthing_a_posto(f) for f in film)


def sistema_syncthing(cartelle_media, log=print):
    film = cartelle_film_syncthing(cartelle_media)
    if not film:
        return 0
    try:
        _st("PATCH", "/rest/config/options", {"setLowPriority": True, "maxFolderConcurrency": 1})
    except Exception:
        logging.exception("opzioni syncthing")
    for f in film:
        _st("PATCH", f"/rest/config/folders/{f['id']}",
            {"rescanIntervalS": max(f.get("rescanIntervalS", 0), SCANSIONE_COMPLETA_S), "fsWatcherEnabled": True,
             "fsWatcherDelayS": max(f.get("fsWatcherDelayS", 0), ATTESA_MODIFICHE_S), "hashers": 1})
        try:
            ign = (_st("GET", f"/rest/db/ignores?folder={f['id']}") or {}).get("ignore") or []
            mancano = [x for x in ESCLUSI if x not in ign]
            if mancano:
                _st("POST", f"/rest/db/ignores?folder={f['id']}", {"ignore": list(ign) + mancano})
        except Exception:
            logging.exception("esclusi syncthing")
        log(f"Syncthing: «{f.get('label') or f['id']}» ricontrolla tutto una volta al giorno")
    return len(film)


def pausa_syncthing(cartelle_media, pausa):
    """Mette in pausa (o fa ripartire) le cartelle dei film. Fa ripartire solo quelle messe in pausa da MyCinema."""
    imp = impostazioni.carica()
    mie = set(imp.get("syncthing_in_pausa") or [])
    cambiate = 0
    for f in cartelle_film_syncthing(cartelle_media):
        if pausa and not f.get("paused"):
            _st("PATCH", f"/rest/config/folders/{f['id']}", {"paused": True})
            mie.add(f["id"])
            cambiate += 1
        elif not pausa and f.get("paused") and f["id"] in mie:
            _st("PATCH", f"/rest/config/folders/{f['id']}", {"paused": False})
            mie.discard(f["id"])
            cambiate += 1
    if not pausa:
        mie = {x for x in mie if x in {f["id"] for f in cartelle_film_syncthing(cartelle_media) if f.get("paused")}}
    impostazioni.imposta("syncthing_in_pausa", sorted(mie))
    return cambiate


# --------------------------------------------------------------------------- Jellyfin
def _attivita_scansione(tok):
    from core import streaming
    for t in streaming._richiesta("GET", "/ScheduledTasks", token=tok) or []:
        if (t.get("Key") or "") == "RefreshLibrary":
            return t
    return None


def jellyfin_leggero():
    from core import streaming
    try:
        t = _attivita_scansione(streaming._token())
    except Exception:
        return None
    if not t:
        return None
    trig = t.get("Triggers") or []
    return len(trig) == 1 and trig[0].get("Type") == "DailyTrigger" \
        and trig[0].get("TimeOfDayTicks") == ORA_SCANSIONE_JELLYFIN * _ORA


def sistema_jellyfin(log=print):
    """Scansione completa della libreria solo di notte; i file nuovi li vede subito col controllo in tempo reale."""
    from core import streaming
    tok = streaming._token()
    for lib in streaming._richiesta("GET", "/Library/VirtualFolders", token=tok) or []:
        opz = dict(lib.get("LibraryOptions") or {})
        if not opz.get("EnableRealtimeMonitor"):
            opz["EnableRealtimeMonitor"] = True
            streaming._richiesta("POST", "/Library/VirtualFolders/LibraryOptions",
                                 {"Id": lib.get("ItemId"), "LibraryOptions": opz}, token=tok)
    t = _attivita_scansione(tok)
    if t:
        streaming._richiesta("POST", f"/ScheduledTasks/{t['Id']}/Triggers",
                             [{"Type": "DailyTrigger", "TimeOfDayTicks": ORA_SCANSIONE_JELLYFIN * _ORA}], token=tok)
        log("Jellyfin: scansione completa della libreria di notte (i file nuovi li vede subito)")
        return True
    return False


# --------------------------------------------------------------------------- tutto insieme
def stato(cartelle_media):
    return {"syncthing": syncthing_leggero(cartelle_media), "jellyfin": jellyfin_leggero()}


def sistema(cartelle_media, log=print):
    fatto = {}
    try:
        fatto["syncthing"] = sistema_syncthing(cartelle_media, log)
    except Exception as exc:
        logging.exception("syncthing")
        fatto["syncthing"] = f"errore: {exc}"
    if impostazioni.carica().get("jellyfin_token"):
        try:
            fatto["jellyfin"] = sistema_jellyfin(log)
        except Exception as exc:
            logging.exception("jellyfin leggero")
            fatto["jellyfin"] = f"errore: {exc}"
    return fatto


def da_sistemare(cartelle_media):
    s = stato(cartelle_media)
    return s["syncthing"] is False or s["jellyfin"] is False
