"""Storico delle visioni: che cosa si è guardato davvero, quando, per quanto e su quale dispositivo.

Un registro per profilo. Si riempie da solo con gli avanzamenti che player e app mandano già per la ripresa; quello che
sapeva Jellyfin (Playback Reporting) si copia, senza doppioni. Le statistiche leggono solo da qui."""
import datetime as dt
import json
import logging
import os
import re
import threading
import time

from core import percorsi_profili, profili

SENZA_VISIONE = {"a mano", "Jellyfin"}      # punti messi senza guardare
STACCO = 30 * 60       # dopo mezz'ora di pausa è un'altra visione
OGNI = 60              # secondi tra due scritture mentre si guarda
_blocco = threading.RLock()
_letto = None          # (percorso, dati)
_scritto = 0.0
_da_scrivere = False


def _file():
    return percorsi_profili.percorso_personale("visioni.json")


def _dati():
    global _letto, _da_scrivere
    percorso = _file()
    if _letto is None or _letto[0] != percorso:
        if _letto is not None and _da_scrivere:   # cambio di profilo: prima si salva quello di prima
            _scrivi(*_letto)
        dati = {"versione": 1, "sessioni": []}
        try:
            with open(percorso, encoding="utf-8") as f:
                letti = json.load(f)
            dati = {"versione": 1, "sessioni": [s for s in letti["sessioni"] if isinstance(s, dict) and isinstance(s.get("inizio"), (int, float)) and isinstance(s.get("secondi"), (int, float))]}
            if letti.get("recuperato"):
                dati["recuperato"] = True
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError):
            logging.exception("visioni: registro non leggibile")
            try:
                os.replace(percorso, percorso + ".rovinato")
            except OSError:
                pass
        _letto, _da_scrivere = (percorso, dati), False
    return _letto[1]


def _scrivi(percorso, dati):
    global _scritto, _da_scrivere
    os.makedirs(os.path.dirname(percorso), exist_ok=True)
    tmp = percorso + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dati, f, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, percorso)
    _scritto, _da_scrivere = time.monotonic(), False


def salva():
    with profili.mantieni_attivo(), _blocco:
        dati = _dati()
        if _da_scrivere:
            _scrivi(_letto[0], dati)


def titolo(voce):
    if voce.get("tipo") == "episodio":
        return f"{voce.get('serie') or ''} - S{int(voce.get('stagione') or 0):02d}E{int(voce.get('episodio') or 0):02d}"
    return voce.get("titolo") or ""


def aggiungi(voce, secondi, quando, dispositivo, subito=False):
    """Altri secondi guardati di un titolo: continuano la visione aperta su quel dispositivo o ne cominciano una."""
    global _da_scrivere
    if secondi < 1:
        return
    nome, dispositivo = titolo(voce), str(dispositivo or "")[:60]
    with profili.mantieni_attivo(), _blocco:
        sessioni = _dati()["sessioni"]
        ultima = next((s for s in reversed(sessioni[-30:]) if s["titolo"] == nome and s.get("dispositivo") == dispositivo and s.get("fonte") != "jellyfin"), None)
        if ultima and -5 <= quando - secondi - (ultima["inizio"] + ultima.get("dura", ultima["secondi"])) <= STACCO:
            ultima["secondi"] = round(ultima["secondi"] + secondi, 1)
            ultima["dura"] = round(quando - ultima["inizio"], 1)
        else:
            sessioni.append({"inizio": round(quando - secondi, 1), "secondi": round(secondi, 1), "dura": round(secondi, 1), "titolo": nome,
                             "tipo": "film" if voce.get("tipo") == "film" else "episodio", "dispositivo": dispositivo})
        _da_scrivere = True
        if subito or time.monotonic() - _scritto > OGNI:
            _scrivi(_letto[0], _letto[1])


def da_avanzamento(prima, dopo, ricevuto=None):
    """Quanti secondi si sono guardati tra due punti dello stesso titolo. Un salto in avanti non è tempo guardato."""
    ricevuto = ricevuto or time.time()
    if not prima or prima.get("dispositivo") != dopo.get("dispositivo"):
        # Un telefono rimasto senza rete manda un punto solo, molto dopo.
        tardi = ricevuto - dopo["quando"] > 300
        fatti = dopo["posizione_s"] - (prima["posizione_s"] if prima else 0)
        return max(0, fatti) if tardi and dopo["posizione_s"] else 0
    fatti, passati = dopo["posizione_s"] - prima["posizione_s"], dopo["quando"] - prima["quando"]
    if fatti <= 0 or passati <= 0 or fatti > passati * 2.1 + 6:   # fino a 2x
        return 0
    return min(fatti, passati)


def _istante(testo):
    try:
        d = dt.datetime.fromisoformat(str(testo).replace("Z", "+00:00")[:26])
        return d.timestamp()   # Playback Reporting scrive l'ora locale del server, cioè di questo PC
    except (TypeError, ValueError):
        return None


def importa(righe):
    """Le righe di Playback Reporting: (data, titolo, tipo, dispositivo, secondi, app). Ritorna quante erano nuove."""
    global _da_scrivere
    nuove = 0
    with profili.mantieni_attivo(), _blocco:
        sessioni = _dati()["sessioni"]
        note = {(round(s["inizio"]), s["titolo"]) for s in sessioni if s.get("fonte") == "jellyfin"}
        nostre = [(s["inizio"] - 120, s["inizio"] + s.get("dura", s["secondi"]) + 120) for s in sessioni if s.get("fonte") != "jellyfin"]
        for data, nome, tipo, dispositivo, secondi, app in righe:
            inizio = _istante(data)
            try:
                secondi = float(secondi or 0)
            except (TypeError, ValueError):
                continue
            nome = re.sub(r"(?i)^(.+? - s\d+e\d+ - )\1", r"\1", str(nome or ""))
            if inizio is None or secondi < 1 or not nome or (round(inizio), nome) in note:
                continue
            # Il player di MyCinema che passava da Jellyfin è già nel nostro registro.
            if str(app or "").startswith("MyCinema") and any(a <= inizio <= b for a, b in nostre):
                continue
            note.add((round(inizio), nome))
            sessioni.append({"inizio": round(inizio, 1), "secondi": round(secondi, 1), "titolo": nome, "tipo": "film" if str(tipo).lower() == "movie" else "episodio",
                             "dispositivo": str(dispositivo or "")[:60], "fonte": "jellyfin"})
            nuove += 1
        if nuove:
            sessioni.sort(key=lambda s: s["inizio"])
            _scrivi(_letto[0], _letto[1])
    return nuove


def recupera(riprese):
    """Quello che si è guardato con le app prima che esistesse questo registro: dai punti di ripresa, una volta sola.

    Di ogni titolo si sa solo dove si è arrivati e quando: ore e giorno sono approssimati."""
    global _da_scrivere
    with profili.mantieni_attivo(), _blocco:
        dati = _dati()
        if dati.get("recuperato"):
            return 0
        sessioni, nuove = dati["sessioni"], 0
        for v in riprese:
            chi, secondi, fine = v.get("dispositivo") or "", float(v.get("posizione_s") or 0), v.get("quando") or 0
            nome = titolo(v)
            if chi in SENZA_VISIONE or secondi < 60 or not nome or any(
                    s["inizio"] < fine + 120 and s["inizio"] + s.get("dura", s["secondi"]) > fine - secondi - 120 for s in sessioni):
                continue
            sessioni.append({"inizio": round(fine - secondi, 1), "secondi": round(secondi, 1), "dura": round(secondi, 1), "titolo": nome,
                             "tipo": "film" if v.get("tipo") == "film" else "episodio", "dispositivo": chi, "fonte": "ripresa"})
            nuove += 1
        sessioni.sort(key=lambda s: s["inizio"])
        dati["recuperato"] = True
        _scrivi(_letto[0], dati)
    return nuove


def riproduzione():
    """La stessa forma che dava streaming.statistiche_riproduzione, così la pagina non cambia; None se non c'è ancora niente."""
    with profili.mantieni_attivo(), _blocco:
        sessioni = [dict(s) for s in _dati()["sessioni"]]
    if not sessioni:
        return None
    dispositivi, giorni, serie = {}, {}, {}
    for s in sessioni:
        chi, giorno = s.get("dispositivo") or "", dt.date.fromtimestamp(s["inizio"]).isoformat()
        dispositivi[chi] = dispositivi.get(chi, 0) + s["secondi"]
        giorni[giorno] = giorni.get(giorno, 0) + s["secondi"]
        gruppo = "Film" if s.get("tipo") == "film" else re.split(r"(?i) - s\d+e\d+", s["titolo"])[0]
        serie[gruppo] = serie.get(gruppo, 0) + s["secondi"]
    # Una lettura di pochi secondi (un file aperto per sbaglio) non è cronologia.
    recenti = [s for s in sorted(sessioni, key=lambda s: -s["inizio"]) if s["secondi"] >= 60][:30]
    return {"dispositivi": [(n, round(v / 60)) for n, v in sorted(dispositivi.items(), key=lambda x: -x[1])[:8]], "metodi": {},
            "secondi_totali": sum(s["secondi"] for s in sessioni), "giorni": sorted(giorni.items()),
            "serie": [(n, round(v / 60)) for n, v in sorted(serie.items(), key=lambda x: -x[1])[:10]],
            "cronologia": [(dt.datetime.fromtimestamp(s["inizio"]).astimezone().isoformat(), s["titolo"], "Movie" if s.get("tipo") == "film" else "Episode", s.get("dispositivo"), s["secondi"]) for s in recenti]}
