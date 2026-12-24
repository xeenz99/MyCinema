"""Punti di ripresa di MyCinema: li scrivono le app native (telefono, TV) senza passare da Jellyfin.

Un registro per profilo, sul PC. Ogni titolo ha una voce sola e vale sempre la visione più recente, da qualunque
dispositivo arrivi: un telefono rimasto senza rete manda più tardi quello che ha visto, con l'ora in cui l'ha visto.
Jellyfin, se c'è, resta allineato in sottofondo e le sue riprese più recenti continuano a valere.
"""
import json
import logging
import os
import shutil
import threading
import time
from datetime import datetime, timezone

from core import catalogo, percorsi_profili, profili, visioni

FINITO = 0.9          # come Jellyfin: oltre questa parte il titolo è visto
MASSIMO = 400         # voci tenute: le più recenti
_blocco = threading.RLock()
_vivi = {}            # dispositivo -> quando si è fatto sentire e quando stava riproducendo
_revisione = 0
_letto = (None, None, {})      # percorso, firma del file, voci
_unito = (None, None, None)    # riprese di Jellyfin, firma delle nostre, risultato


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
    """Il PC resta sveglio e rimanda i lavori pesanti anche quando Jellyfin non sa che si sta guardando."""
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


def _come_jellyfin(v):
    """La stessa forma delle voci di streaming._voce, così Home e schede non distinguono da dove arriva."""
    durata, posizione = v.get("durata_s") or 0, v.get("posizione_s") or 0
    return {"tipo": v["tipo"], "serie": v.get("serie") or "", "stagione": v.get("stagione"), "episodio": v.get("episodio"),
            "titolo": v.get("titolo") or "", "anno": v.get("anno"), "percorso": v.get("percorso") or "", "visto": False,
            "data": datetime.fromtimestamp(v["quando"], timezone.utc).date().isoformat(),
            "ultima_visione": datetime.fromtimestamp(v["quando"], timezone.utc).isoformat(),
            "percentuale": round(100 * posizione / durata) if durata else 0, "durata_min": round(durata / 60) if durata else None,
            "volte": 0, "id": None, "posizione_s": posizione, "durata_s": durata,
            "minuti_restanti": round((durata - posizione) / 60) if durata else None}


def unisci(attivita):
    """«Continua a guardare» con le riprese di MyCinema e di Jellyfin: per ogni titolo la più recente, una volta sola."""
    from core import identificazioni, visti
    global _unito
    base = dict(attivita or {})
    nostre = tutte()
    if not nostre:
        return base
    # Finché non cambia niente l'elenco è lo stesso oggetto: chi lo usa più volte può riconoscerlo.
    firma = (_letto[0], _letto[1])
    if _unito[0] is base.get("continua") and _unito[1] == firma and _unito[2] is not None:
        base["continua"] = _unito[2]
        return base
    di_jellyfin = base.get("continua")
    # Lo stesso file può avere un nome diverso in Jellyfin: prima si guarda il percorso.
    per_percorso = {identificazioni.percorso_canonico(v["percorso"]): k for k, v in nostre.items() if v.get("percorso")}
    risultato = {}
    for v in base.get("continua") or []:
        try:
            k = (v.get("percorso") and per_percorso.get(identificazioni.percorso_canonico(v["percorso"]))) or chiave(dict(v, serie=visti.nome_serie(v)))
        except (KeyError, TypeError):
            k = id(v)
        nostra = nostre.get(k)
        if nostra is None or _istante(v.get("ultima_visione")) > nostra["quando"]:
            risultato[k] = v
    for k, v in nostre.items():
        # Mezzo minuto non è una visione iniziata.
        if k not in risultato and not v.get("finito") and (v.get("posizione_s") or 0) >= 30:
            risultato[k] = _come_jellyfin(v)
    base["continua"] = sorted(risultato.values(), key=lambda v: -_istante(v.get("ultima_visione")))
    _unito = (di_jellyfin, firma, base["continua"])
    return base


def rifletti_su_jellyfin(accettate, poi=None):
    """In sottofondo e senza pretese: Jellyfin può essere spento."""
    meta = [v for v in accettate if v.get("percorso") and not v.get("finito")]
    if not meta:
        return
    contesto = profili.contesto_attivo()

    def lavora():
        try:
            from core import streaming
            if not streaming.token_disponibile():
                return
            token = streaming.token_attivo()
            uid = streaming._id_utente(token)
            for v in meta:
                if contesto != profili.contesto_attivo():
                    return
                item = streaming._id_di({"percorso": v["percorso"]})
                if item:
                    streaming._dati_utente(item, {"PlaybackPositionTicks": int(v["posizione_s"] * 10_000_000),
                                                  "LastPlayedDate": datetime.fromtimestamp(v["quando"], timezone.utc).isoformat()}, token, uid)
            if poi:
                poi()
        except Exception as exc:
            logging.info("riprese: Jellyfin non aggiornato (%s)", type(exc).__name__)
    threading.Thread(target=lavora, daemon=True, name="riprese-jellyfin").start()


def importa(continua):
    """I punti di ripresa che sapeva solo Jellyfin. Quelli di MyCinema più recenti restano."""
    from core import visti
    voci = []
    for v in continua or []:
        quando, posizione = _istante(v.get("ultima_visione")), v.get("posizione_s") or 0
        if not quando or posizione < 30 or v.get("tipo") not in ("film", "episodio"):
            continue
        if not v.get("durata_s"):
            v = dict(v, durata_s=(v.get("durata_min") or 0) * 60)
        voci.append(dict(v, serie=visti.nome_serie(v) if v["tipo"] == "episodio" else "", posizione_s=posizione, quando=quando))
    return len(registra(voci, "Jellyfin"))
