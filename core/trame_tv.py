"""Trame corte per la TV: nell'app Jellyfin una trama lunga copre titolo, numero dell'episodio e pulsanti.

Facoltativo e spento all'inizio. Accorcia in Jellyfin solo le trame degli episodi più lunghe del limite, alla fine di
una frase quando si può. L'originale resta salvato: serve a cambiare limite e a rimettere tutto quando si spegne.
Una trama cambiata da qualcun altro (tu in Jellyfin, un aggiornamento dei metadati) non viene mai sovrascritta con
quella vecchia. File video, visti e altri dati di Jellyfin non si toccano."""
import json
import logging
import os
import re
import threading

from core import android, catalogo, impostazioni

LIMITI = (200, 300, 400)
PAGINA = 300
_blocco = threading.Lock()
RE_FINE_FRASE = re.compile(r"[.!?…][\"'»”’)]*(?=\s)")


def limite():
    """Caratteri scelti, 0 = spento."""
    valore = impostazioni.carica().get("trame_tv", 0)
    return valore if type(valore) is int and valore in LIMITI else 0


def accorcia(testo, massimo):
    """Le prime frasi intere che ci stanno; se la prima è già troppo lunga, taglio a fine parola."""
    testo = (testo or "").strip()
    if len(testo) <= massimo:
        return testo
    fini = [m.end() for m in RE_FINE_FRASE.finditer(testo) if m.end() <= massimo]
    # «Dr.» o «S.H.I.E.L.D.» non sono una frase: sotto un terzo del limite è meglio tagliare a parola
    if fini and fini[-1] >= massimo // 3:
        return testo[:fini[-1]]
    return catalogo.accorcia(testo, massimo)


def _file():
    return os.path.join(android.cartella_dati(), "trame_tv.json")


def _leggi():
    try:
        with open(_file(), encoding="utf-8") as f:
            dati = json.load(f)
    except FileNotFoundError:
        return {}
    if not isinstance(dati, dict):
        raise ValueError("copia delle trame non valida")
    return {k: v for k, v in dati.items() if isinstance(v, dict) and isinstance(v.get("originale"), str)
            and isinstance(v.get("corta"), str)}


def _salva(dati):
    percorso, tmp = _file(), _file() + ".tmp"
    os.makedirs(os.path.dirname(percorso), exist_ok=True)
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dati, f, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, percorso)


def _da_fare(attuale, nota, massimo):
    """(originale, testo da scrivere) oppure None se questa trama va già bene."""
    attuale = attuale or ""
    # nostra solo se in Jellyfin c'è ancora esattamente quello che abbiamo scritto noi
    originale = nota["originale"] if nota and attuale == nota["corta"] else attuale
    nuovo = accorcia(originale, massimo) if massimo else originale
    return None if nuovo == attuale.strip() or nuovo == attuale else (originale, nuovo)


def sistema(stop=None, fermati=lambda: False):
    """Un giro su tutti gli episodi. Restituisce quante trame ha scritto; si ferma se cominci a guardare."""
    from core import streaming
    if not _blocco.acquire(blocking=False):
        return 0
    try:
        massimo = limite()
        note = _leggi()
        if not massimo and not note:
            return 0
        token = streaming.token_disponibile()
        if not token:
            return 0
        chiuso = lambda: (stop is not None and stop.is_set()) or fermati()   # noqa: E731
        uid = streaming._id_utente(token)
        scritte, inizio, visti, falliti = 0, 0, set(), 0
        while not chiuso():
            r = streaming._richiesta("GET", f"/Users/{uid}/Items?IncludeItemTypes=Episode&Recursive=true&Fields=Overview"
                                            f"&SortBy=SortName&StartIndex={inizio}&Limit={PAGINA}", token=token)
            voci = r.get("Items") if isinstance(r, dict) else None
            if not isinstance(voci, list):
                raise RuntimeError("Jellyfin non ha restituito l'elenco degli episodi")
            for it in voci:
                if chiuso() or limite() != massimo:
                    return scritte
                ident = str(it.get("Id") or "")
                visti.add(ident)
                if not ident or not _da_fare(it.get("Overview"), note.get(ident), massimo):
                    continue
                # Rileggo l'episodio intero subito prima di scrivere: l'API sostituisce tutta la scheda.
                scheda = streaming._richiesta("GET", f"/Users/{uid}/Items/{ident}", token=token)
                if not isinstance(scheda, dict) or scheda.get("Id") != ident or scheda.get("Type") != "Episode":
                    continue
                if "Overview" in (scheda.get("LockedFields") or []):   # l'hai bloccata tu in Jellyfin
                    continue
                fare = _da_fare(scheda.get("Overview"), note.get(ident), massimo)
                if not fare:
                    continue
                originale, nuovo = fare
                if massimo:   # l'originale è al sicuro prima di toccare Jellyfin
                    note[ident] = {"originale": originale, "corta": nuovo}
                    _salva(note)
                try:
                    streaming._richiesta("POST", f"/Items/{ident}", dict(scheda, Overview=nuovo), token=token)
                except RuntimeError as exc:
                    falliti += 1
                    logging.warning("trame tv: %s", exc)
                    if falliti >= 3:   # account senza permessi o Jellyfin in difficoltà: riprovo al prossimo giro
                        return scritte
                    continue
                scritte += 1
            inizio += len(voci)
            totale = r.get("TotalRecordCount")
            if not voci or (type(totale) is int and inizio >= totale):
                # tutto rimesso com'era: le copie servono ancora solo se qualcosa non è riuscito
                if not massimo and not falliti and totale == len(visti):
                    _salva({})
                break
        return scritte
    finally:
        _blocco.release()
