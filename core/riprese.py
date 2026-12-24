"""Punti di ripresa di MyCinema: li scrivono tutti i player (telefono, TV, PC, pagina web).

Un registro per profilo, sul PC. Ogni titolo ha una voce sola e vale sempre la visione più recente, da qualunque
dispositivo arrivi: un telefono rimasto senza rete manda più tardi quello che ha visto, con l'ora in cui l'ha visto.
"""
import json
import logging
import os
import shutil
import threading
import time
from datetime import datetime, timezone

from core import catalogo, percorsi_profili, profili, visioni

FINITO = 0.9          # oltre questa parte il titolo è visto
MINIMO = 10           # secondi: con meno il video è stato solo aperto
MASSIMO = 400         # voci tenute: le più recenti
_blocco = threading.RLock()
_vivi = {}            # dispositivo -> quando si è fatto sentire e quando stava riproducendo
_revisione = 0
_letto = (None, None, {})      # percorso, firma del file, voci
_elenco = (None, None)         # firma del registro, «Continua a guardare» già pronto


def _file():
    return percorsi_profili.percorso_personale("riprese.json")


def _firma(percorso):
    try:
        st = os.stat(percorso)
        return st.st_mtime_ns, st.st_size, _revisione
    except OSError:
        return None


def _carica():
    """Copia delle voci. La Home chiede le riprese una volta per serie: il file si rilegge solo se è cambiato."""
    global _letto
    percorso = _file()
    firma = _firma(percorso)
    if _letto[0] != percorso or _letto[1] != firma or firma is None:
        _letto = (percorso, firma, _leggi())
    return dict(_letto[2])


def _leggi():
    try:
        with open(_file(), encoding="utf-8") as f:
            voci = json.load(f).get("voci")
        return {k: v for k, v in voci.items() if isinstance(v, dict) and isinstance(v.get("quando"), (int, float))}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, AttributeError):
        logging.exception("riprese: registro non leggibile")
        try:   # il prossimo salvataggio lo sostituirebbe: una copia resta, per poterlo recuperare
            shutil.copyfile(_file(), _file() + ".rovinato")
        except OSError:
            pass
        return {}


def _salva(voci):
    percorso = _file()
    os.makedirs(os.path.dirname(percorso), exist_ok=True)
    tmp = percorso + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"versione": 1, "voci": voci}, f, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, percorso)


def chiave(voce):
    if voce.get("tipo") == "episodio":
        return f"episodio|{catalogo.chiave(voce['serie'])}|{voce['stagione']}|{voce['episodio']}"
    return f"film|{catalogo.chiave(voce['titolo'])}|{voce.get('anno') or ''}"


def registra(voci, dispositivo=""):
    """voci: identità del titolo più posizione_s, durata_s e quando (secondi, orologio del PC).

    Ritorna quelle accettate: una visione più vecchia di quella già nota non cambia niente."""
    global _revisione
    accettate, guardati, ora = [], [], time.time()
    with profili.mantieni_attivo(), _blocco:
        registro = _carica()
        try:
            visioni.recupera(list(registro.values()))
        except Exception:
            logging.exception("visioni: vecchi punti non recuperati")
        for v in voci:
            k = chiave(v)
            if v["quando"] <= (registro.get(k) or {}).get("quando", 0):
                continue
            prima = registro.get(k)
            durata = float(v.get("durata_s") or 0)
            finito = bool(v.get("finito")) or durata > 0 and v["posizione_s"] >= durata * FINITO
            registro[k] = dict({c: v.get(c) for c in ("tipo", "titolo", "anno", "serie", "stagione", "episodio", "percorso")},
                               posizione_s=round(float(v["posizione_s"]), 1), durata_s=round(durata, 1), quando=v["quando"],
                               dispositivo=str(dispositivo)[:60], finito=finito)
            accettate.append(registro[k])
            if dispositivo not in visioni.SENZA_VISIONE:
                guardati.append((registro[k], visioni.da_avanzamento(prima, registro[k], ora)))
        if accettate:
            if len(registro) > MASSIMO:
                registro = dict(sorted(registro.items(), key=lambda x: -x[1]["quando"])[:MASSIMO])
            _salva(registro)
            _revisione += 1
        for voce, secondi in guardati:
            try:
                visioni.aggiungi(voce, secondi, voce["quando"], voce["dispositivo"], subito=voce["finito"])
            except Exception:   # lo storico non deve mai far perdere un punto di ripresa
                logging.exception("visioni: non annotata")
    return accettate


def di(voce):
    with profili.mantieni_attivo(), _blocco:   # sempre prima il profilo: al contrario due richieste insieme fermano il server
        return _carica().get(chiave(voce))


def tutte():
    with profili.mantieni_attivo(), _blocco:
        return _carica()


def revisione():
    return _revisione


def dimentica(voci, visto):
    """Segnato a mano: il vecchio punto non vale più, e anche i dispositivi con una copia lo vengono a sapere."""
    ora = time.time()
    return registra([dict(v, posizione_s=0, durata_s=0, quando=ora, finito=visto) for v in voci], "a mano")


def segna_vivo(dispositivo, in_corso, aperto=True):
    """Il PC resta sveglio e rimanda i lavori pesanti mentre si guarda da un'app."""
    chi, ora = str(dispositivo)[:60], time.monotonic()
    with _blocco:
        prima = _vivi.pop(chi, None)
        if aperto:
            _vivi[chi] = {"contatto": ora, "in_corso": in_corso, "visione": ora if in_corso or prima is None else prima["visione"]}


def in_visione():
    ora = time.monotonic()
    with _blocco:
        return any(v["in_corso"] and ora - v["contatto"] < 45 for v in _vivi.values())


def in_uso():
    """Come per il player web: contano la visione e le pause fino a 20 minuti."""
    ora = time.monotonic()
    with _blocco:
        return any(ora - v["contatto"] < 120 and ora - v["visione"] < 20 * 60 for v in _vivi.values())


def _istante(valore):
    from core import visti
    return visti._istante(valore) or 0


def _da_mostrare(v):
    """Una voce del registro nella forma che usano Home e schede."""
    durata, posizione = v.get("durata_s") or 0, v.get("posizione_s") or 0
    return {"tipo": v["tipo"], "serie": v.get("serie") or "", "stagione": v.get("stagione"), "episodio": v.get("episodio"),
            "titolo": v.get("titolo") or "", "anno": v.get("anno"), "percorso": v.get("percorso") or "", "visto": False,
            "data": datetime.fromtimestamp(v["quando"], timezone.utc).date().isoformat(),
            "ultima_visione": datetime.fromtimestamp(v["quando"], timezone.utc).isoformat(),
            "percentuale": max(1, round(100 * posizione / durata)) if durata and posizione else 0,   # anche un minuto di un film lungo si vede
            "durata_min": round(durata / 60) if durata else None,
            "volte": 0, "id": None, "posizione_s": posizione, "durata_s": durata,
            "minuti_restanti": round((durata - posizione) / 60) if durata else None}


def attivita():
    """{"continua": i titoli lasciati a metà, "finiti": gli episodi visti fino in fondo}, dalla visione più recente."""
    global _elenco
    nostre = tutte()
    # Finché non cambia niente l'elenco è lo stesso oggetto: chi lo usa più volte può riconoscerlo.
    firma = (_letto[0], _letto[1])
    if _elenco[1] is None or _elenco[0] != firma:
        ordine = sorted(nostre.values(), key=lambda v: -v["quando"])
        _elenco = (firma, {"continua": [_da_mostrare(v) for v in ordine if not v.get("finito") and (v.get("posizione_s") or 0) >= MINIMO],
                           "finiti": [_da_mostrare(v) for v in ordine if v.get("finito") and v["tipo"] == "episodio"]})
    return _elenco[1]


def sposta(mappa):
    """File rinominati da MyCinema: {vecchio: nuovo}. Il punto a cui eri arrivato segue il file."""
    global _revisione
    with profili.mantieni_attivo(), _blocco:
        registro, cambiati = _carica(), 0
        for k, v in registro.items():
            if v.get("percorso") in mappa:
                registro[k] = dict(v, percorso=mappa[v["percorso"]])
                cambiati += 1
        if cambiati:
            _salva(registro)
            _revisione += 1
    return cambiati
