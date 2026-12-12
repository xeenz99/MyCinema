"""PC leggero: la scansione completa della libreria di Jellyfin si fa ogni 6 ore (i file nuovi li vede subito lo
stesso); mentre guardi qualcosa MyCinema la ferma e la fa ripartire dopo."""
import logging

from core import impostazioni

OGNI_ORE_SCANSIONE = 6               # Jellyfin: scansione completa della libreria ogni 6 ore
_ORA = 36_000_000_000                # un'ora in «tick» di Jellyfin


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
    return len(trig) == 1 and trig[0].get("Type") == "IntervalTrigger" \
        and trig[0].get("IntervalTicks") == OGNI_ORE_SCANSIONE * _ORA


def sistema_jellyfin(log=print):
    """Scansione completa della libreria ogni 6 ore; i file nuovi li vede subito col controllo in tempo reale."""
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
                             [{"Type": "IntervalTrigger", "IntervalTicks": OGNI_ORE_SCANSIONE * _ORA}], token=tok)
        log("Jellyfin: scansione completa della libreria ogni 6 ore (i file nuovi li vede subito)")
        return True
    return False


# --------------------------------------------------------------------------- tutto insieme
def stato():
    return {"jellyfin": jellyfin_leggero()}


def sistema(log=print):
    if not impostazioni.carica().get("jellyfin_token"):
        return {}
    try:
        return {"jellyfin": sistema_jellyfin(log)}
    except Exception as exc:
        logging.exception("jellyfin leggero")
        return {"jellyfin": f"errore: {exc}"}


def da_sistemare():
    return stato()["jellyfin"] is False
