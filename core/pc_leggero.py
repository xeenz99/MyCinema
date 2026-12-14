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


OGNI_ORE_SIGLE = 3   # analisi di sigle e titoli di coda (Intro Skipper) ogni 3 ore: di notte il PC dorme


def _attivita_sigle(tok):
    """Le attività di Intro Skipper che analizzano gli episodi (sigla e titoli di coda)."""
    from core import streaming
    out = []
    for t in streaming._richiesta("GET", "/ScheduledTasks", token=tok) or []:
        testo = f"{t.get('Category') or ''} {t.get('Name') or ''} {t.get('Key') or ''}".lower()
        if ("intro" in testo or "segment" in testo) and ("detect" in testo or "analy" in testo or "rilev" in testo):
            out.append(t)
    return out


def _intervallo(t, ore):
    trig = (t or {}).get("Triggers") or []
    return len(trig) == 1 and trig[0].get("Type") == "IntervalTrigger" and trig[0].get("IntervalTicks") == ore * _ORA


def jellyfin_leggero():
    from core import streaming
    try:
        tok = streaming._token()
        t = _attivita_scansione(tok)
        sigle = _attivita_sigle(tok)
    except Exception:
        return None
    if not t:
        return None
    return _intervallo(t, OGNI_ORE_SCANSIONE) and all(_intervallo(x, OGNI_ORE_SIGLE) for x in sigle)


def sistema_jellyfin(log=print, stop=None):
    """Scansione completa della libreria ogni 6 ore; i file nuovi li vede subito col controllo in tempo reale."""
    from core import streaming
    if stop is not None and stop.is_set():
        return False
    tok = streaming._token()
    for lib in streaming._richiesta("GET", "/Library/VirtualFolders", token=tok) or []:
        if stop is not None and stop.is_set():
            return False
        opz = dict(lib.get("LibraryOptions") or {})
        if not opz.get("EnableRealtimeMonitor"):
            if stop is not None and stop.is_set():
                return False
            opz["EnableRealtimeMonitor"] = True
            streaming._richiesta("POST", "/Library/VirtualFolders/LibraryOptions",
                                 {"Id": lib.get("ItemId"), "LibraryOptions": opz}, token=tok)
    if stop is not None and stop.is_set():
        return False
    t = _attivita_scansione(tok)
    if t:
        if stop is not None and stop.is_set():
            return False
        streaming._richiesta("POST", f"/ScheduledTasks/{t['Id']}/Triggers",
                             [{"Type": "IntervalTrigger", "IntervalTicks": OGNI_ORE_SCANSIONE * _ORA}], token=tok)
        log("Jellyfin: scansione completa della libreria ogni 6 ore (i file nuovi li vede subito)")
    for x in _attivita_sigle(tok):
        if stop is not None and stop.is_set():
            return False
        # di base Intro Skipper analizza a mezzanotte, quando il PC di solito dorme: ogni 3 ore invece
        # (rifà solo gli episodi non ancora analizzati; mentre guardi MyCinema la ferma)
        if stop is not None and stop.is_set():
            return False
        streaming._richiesta("POST", f"/ScheduledTasks/{x['Id']}/Triggers",
                             [{"Type": "IntervalTrigger", "IntervalTicks": OGNI_ORE_SIGLE * _ORA}], token=tok)
        if (x.get("State") or "") != "Running":
            if stop is not None and stop.is_set():
                return False
            try:
                streaming._richiesta("POST", f"/ScheduledTasks/Running/{x['Id']}", token=tok)
            except Exception:
                pass
        log(f"Jellyfin: «{x.get('Name')}» ogni 3 ore")
    return bool(t)


# --------------------------------------------------------------------------- tutto insieme
def stato():
    return {"jellyfin": jellyfin_leggero()}


def sistema(log=print, stop=None):
    from core import streaming
    if (stop is not None and stop.is_set()) or not streaming.token_disponibile():
        return {}
    try:
        esito = sistema_jellyfin(log, stop=stop)
        return {} if stop is not None and stop.is_set() else {"jellyfin": esito}
    except Exception as exc:
        logging.exception("jellyfin leggero")
        return {"jellyfin": f"errore: {exc}"}


def da_sistemare():
    return stato()["jellyfin"] is False
