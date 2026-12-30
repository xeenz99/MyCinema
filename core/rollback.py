"""«Torna alla versione precedente»: programma e, se l'utente lo chiede, dati di prima della beta.

- Il programma: l'avviatore (launcher.py) sceglie la versione da avviare leggendo active.txt e il registro per
  utente %LOCALAPPDATA%\\MyCinema\\launcher\\versioni_fallite.json. Qui la versione attuale viene messa in quel
  registro («scartata dall'utente»): funziona anche quando active.txt non è scrivibile (installazione in Programmi).
  Se la stessa versione viene reinstallata, l'avviatore la riprova (eseguibile più recente della scelta).
- I dati: SOLO su richiesta esplicita, dal backup pre-beta verificato (hash SHA-256) con copia di sicurezza dello
  stato attuale (backup.ripristina_mycinema). Senza ripristino, i dati della beta non si perdono: gli archivi del
  profilo principale vengono riportati dove li legge la versione precedente (vedi esporta_per_versione_precedente),
  e quando si torna alla versione nuova riallinea_dopo_ritorno() riprende quello che è cambiato nel frattempo.
"""

import datetime as dt
import json
import logging
import os
import shutil
import time

from core import android, cache_layout, percorsi_profili, profili, sfondo
from core.versione import VERSIONE

NOME_MANIFEST = "active.txt"
MARGINE_S = 2.0
SEGNO_RITORNO = "ritorno_versione.json"   # stesso nome usato dall'avviatore quando ripiega da solo


# --------------------------------------------------------------------------- installazione e versioni
def radice_installazione():
    launcher = sfondo.percorso_launcher()
    return os.path.dirname(launcher) if launcher else None


def _nome_valido(v):
    return bool(v) and (v == "legacy" or (os.path.basename(v) == v and v not in (".", "..")))


def _leggi_manifest(radice):
    try:
        with open(os.path.join(radice, NOME_MANIFEST), encoding="utf-8") as f:
            righe = [r.strip() for r in f.read().splitlines()[:2]]
    except OSError:
        return "", ""
    righe += [""] * (2 - len(righe))
    return tuple(r if _nome_valido(r) else "" for r in righe)


def _eseguibile(radice, versione):
    if not _nome_valido(versione):
        return None
    if versione == "legacy":
        spostata = os.path.join(radice, "versions", "legacy", "MyCinema.exe")
        exe = spostata if os.path.isfile(spostata) else os.path.join(radice, "MyCinema.exe")
    else:
        exe = os.path.join(radice, "versions", versione, "MyCinema.exe")
    return exe if os.path.isfile(exe) else None


def cartella_launcher_utente():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "MyCinema", "launcher")


def _file_scartate():
    return os.path.join(cartella_launcher_utente(), "versioni_fallite.json")


def _leggi_scartate():
    try:
        with open(_file_scartate(), encoding="utf-8") as f:
            dati = json.load(f)
        return {str(k): float(v) for k, v in dati.items()} if isinstance(dati, dict) else {}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def scarta_versione(versione):
    """Stesso formato del registro dell'avviatore: {versione: istante}. Solleva OSError se non riesce."""
    dati = _leggi_scartate()
    dati[versione] = time.time() + MARGINE_S
    os.makedirs(cartella_launcher_utente(), exist_ok=True)
    tmp = _file_scartate() + ".nuovo"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dati, f)
    os.replace(tmp, _file_scartate())


def riabilita_versione(versione):
    """Rimuove dal registro la versione scelta esplicitamente dall'utente."""
    dati = _leggi_scartate()
    if versione not in dati:
        return False
    dati.pop(versione, None)
    os.makedirs(cartella_launcher_utente(), exist_ok=True)
    tmp = _file_scartate() + ".nuovo"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dati, f)
    os.replace(tmp, _file_scartate())
    return True


def backup_pre_beta(versione=VERSIONE):
    """Il backup pre-beta più recente fatto prima di installare questa versione, o None."""
    from core import backup
    base = backup.destinazione()
    if not base:
        return None
    for nome in sorted(backup.elenco(), reverse=True):
        try:
            with open(os.path.join(base, nome, "manifest-beta.json"), encoding="utf-8-sig") as f:
                m = json.load(f)
        except (OSError, ValueError):
            continue
        if isinstance(m, dict) and m.get("tipo") == "backup-pre-beta" and m.get("versione_destinazione") == versione:
            return {"nome": nome, "da_versione": m.get("versione_corrente"), "creato": m.get("creato")}
    return None


def stato():
    """Cosa si può fare da qui. disponibile=False con un motivo leggibile se il ritorno non è possibile."""
    radice = radice_installazione()
    if not radice:
        return {"disponibile": False, "versione": VERSIONE,
                "motivo": "Questa copia di CineFresh non è stata installata con l'avviatore delle versioni."}
    attiva, precedente = _leggi_manifest(radice)
    # se la versione in uso è la «precedente» del manifest (ripiego), si torna all'altra
    altra = precedente if attiva in ("", VERSIONE) else attiva
    if altra == VERSIONE or not _eseguibile(radice, altra):
        return {"disponibile": False, "versione": VERSIONE,
                "motivo": "Non c'è una versione precedente installata a cui tornare."}
    return {"disponibile": True, "versione": VERSIONE, "precedente": altra,
            "backup": backup_pre_beta(VERSIONE), "radice": radice}


# --------------------------------------------------------------------------- dati coerenti tra versioni
def _file_personali_principale():
    radice = android.cartella_dati()
    cartella = os.path.join(radice, "profili", "principale")
    nomi = set(percorsi_profili.FILE_PERSONALI)
    try:
        nomi |= {n for n in os.listdir(cartella) if n.startswith("sync_") and n.endswith(".json")}
    except OSError:
        pass
    return radice, cartella, sorted(nomi)


def _migrato():
    voce = next((v for v in profili.elenco() if v["id"] == "principale"), None)
    return bool(voce and voce.get("dati_migrati"))


def _json_valido(percorso):
    try:
        with open(percorso, encoding="utf-8") as f:
            json.load(f)
        return True
    except (OSError, ValueError, UnicodeError):
        return False


def _scrivi_segno(radice, a=None, quando=None):
    tmp = os.path.join(radice, SEGNO_RITORNO + ".nuovo")
    quando = time.time() if quando is None else quando
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"quando": quando, "da": VERSIONE, "a": a}, f)
    os.replace(tmp, os.path.join(radice, SEGNO_RITORNO))


def _leggi_segno(radice):
    try:
        with open(os.path.join(radice, SEGNO_RITORNO), encoding="utf-8") as f:
            return float(json.load(f)["quando"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def esporta_per_versione_precedente(log=print):
    """Le versioni senza profili leggono gli archivi nella cartella dati. Ci copio quelli del profilo principale
    (più recenti), conservando prima gli originali in «prima del ritorno <data>». Restituisce i file copiati."""
    if not _migrato():
        return []
    radice, cartella, nomi = _file_personali_principale()
    copia = os.path.join(radice, "prima del ritorno " + dt.datetime.now().strftime("%Y-%m-%d %H.%M.%S"))
    copiati = []
    _scrivi_segno(radice)   # provvisorio (interruzione a metà = riallineamento comunque); definitivo più sotto
    for nome in nomi:
        sorgente = os.path.join(cartella, nome)
        if not os.path.isfile(sorgente) or not _json_valido(sorgente):
            continue
        dest = os.path.join(radice, nome)
        if os.path.isfile(dest):
            os.makedirs(copia, exist_ok=True)
            shutil.copy2(dest, os.path.join(copia, nome))
        tmp = dest + ".nuovo"
        shutil.copy2(sorgente, tmp)
        os.replace(tmp, dest)
        copiati.append(nome)
    if _impostazioni_nel_globale(radice, cartella, copia):
        copiati.append("impostazioni.json")
    # Il segno viene creato dopo l'esportazione e non può precedere i file copiati,
    # neppure sui filesystem Windows con timestamp a granularità ridotta.
    quando = max([time.time()] + [
        os.path.getmtime(os.path.join(radice, nome)) for nome in copiati
        if os.path.isfile(os.path.join(radice, nome))
    ])
    globale_p = os.path.join(radice, "impostazioni.json")
    if "impostazioni.json" in copiati and os.path.isfile(globale_p):
        os.utime(globale_p, (quando, quando))
        quando = max(quando, os.path.getmtime(globale_p))
    _scrivi_segno(radice, quando=quando)
    if copiati:
        log(f"Archivi del profilo principale pronti per la versione precedente: {len(copiati)}")
    return copiati


def _impostazioni_nel_globale(radice, cartella, copia):
    """Le preferenze personali del principale (es. l'argomento ntfy del telefono) nel file globale, dove le cerca
    una versione senza profili. Le versioni con i profili le ignorano lì e le riprendono al riallineamento."""
    try:
        with open(os.path.join(cartella, "preferenze.json"), encoding="utf-8") as f:
            pref = json.load(f)
        globale_p = os.path.join(radice, "impostazioni.json")
        with open(globale_p, encoding="utf-8") as f:
            globale = json.load(f)
    except (OSError, ValueError):
        return False
    if not isinstance(pref, dict) or not isinstance(globale, dict) or not pref:
        return False
    os.makedirs(copia, exist_ok=True)
    shutil.copy2(globale_p, os.path.join(copia, "impostazioni.json"))
    globale.update(pref)
    tmp = globale_p + ".nuovo"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(globale, f, ensure_ascii=False, indent=2)
    os.replace(tmp, globale_p)
    return True


def _riprendi_impostazioni(radice, cartella, segno, log):
    """Al ritorno sulla versione con i profili: le preferenze personali cambiate dalla versione precedente nel file
    globale tornano nel profilo principale e spariscono dal file globale."""
    from core import impostazioni
    globale_p = os.path.join(radice, "impostazioni.json")
    try:
        with open(globale_p, encoding="utf-8") as f:
            globale = json.load(f)
    except (OSError, ValueError):
        return False
    if not isinstance(globale, dict):
        return False
    trovate = {k: globale.pop(k) for k in list(globale) if k in impostazioni.CHIAVI_PERSONALI}
    if not trovate:
        return False
    pref_p = os.path.join(cartella, "preferenze.json")
    try:
        with open(pref_p, encoding="utf-8") as f:
            pref = json.load(f)
        if not isinstance(pref, dict):
            pref = {}
    except (OSError, ValueError):
        pref = {}
    if os.path.getmtime(globale_p) > segno:
        pref.update(trovate)          # cambiate dalla versione precedente: valgono quelle
    else:
        for k, v in trovate.items():  # solo la copia fatta al ritorno: tengo quelle del profilo
            pref.setdefault(k, v)
    os.makedirs(cartella, exist_ok=True)
    for percorso, dati in ((pref_p, pref), (globale_p, globale)):
        tmp = percorso + ".nuovo"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(dati, f, ensure_ascii=False, indent=2)
        os.replace(tmp, percorso)
    impostazioni._cache.update({"firma": None, "dati": None})
    log("Impostazioni personali riprese nel profilo principale")
    return True


def riallinea_dopo_ritorno(log=logging.info):
    """All'avvio di una versione con i profili, dopo un ritorno a una versione precedente (c'è il segno lasciato
    da esporta_per_versione_precedente o dall'avviatore): riprende nel profilo principale gli archivi che la
    versione precedente ha modificato dopo il ritorno. La copia del profilo che viene sostituita è conservata in
    «profili/principale/prima del riallineamento <data>». Restituisce i file ripresi."""
    radice = android.cartella_dati()
    segno = _leggi_segno(radice)
    if segno is None or not _migrato():
        return []
    _, cartella, nomi = _file_personali_principale()
    try:
        nomi = sorted(set(nomi) | {n for n in os.listdir(radice) if n.startswith("sync_") and n.endswith(".json")})
    except OSError:
        pass
    ripresi, copia = [], None
    for nome in nomi:
        legacy, mio = os.path.join(radice, nome), os.path.join(cartella, nome)
        try:
            if not os.path.isfile(legacy) or os.path.islink(legacy) or os.path.getmtime(legacy) <= segno:
                continue   # non toccato dalla versione precedente dopo il ritorno
        except OSError:
            continue
        if not _json_valido(legacy):
            log(f"riallineamento: {nome} non leggibile, lo lascio stare")
            continue
        if os.path.isfile(mio):
            if copia is None:
                copia = os.path.join(cartella, "prima del riallineamento " +
                                     dt.datetime.now().strftime("%Y-%m-%d %H.%M.%S"))
                os.makedirs(copia, exist_ok=True)
            shutil.copy2(mio, os.path.join(copia, nome))
        os.makedirs(cartella, exist_ok=True)
        tmp = mio + ".nuovo"
        shutil.copy2(legacy, tmp)
        os.replace(tmp, mio)
        ripresi.append(nome)
    try:
        if _riprendi_impostazioni(radice, cartella, segno, log):
            ripresi.append("impostazioni.json")
    except OSError as exc:
        log(f"riallineamento impostazioni non riuscito: {exc}")
    try:
        os.remove(os.path.join(radice, SEGNO_RITORNO))
    except OSError:
        pass
    if ripresi:
        log(f"Ripresi dalla versione precedente: {', '.join(ripresi)}")
    return ripresi


# --------------------------------------------------------------------------- il ritorno
def torna_indietro(con_dati=False, log=print):
    """Prepara il ritorno. Non chiude il programma: restituisce il comando da avviare dopo la chiusura."""
    st = stato()
    if not st["disponibile"]:
        raise RuntimeError(st["motivo"])
    if con_dati:
        if not st.get("backup"):
            raise RuntimeError("Non trovo il backup fatto prima di installare questa versione.")
        from core import backup
        log(f"Ripristino i dati dal backup «{st['backup']['nome']}» (prima salvo quelli attuali)…")
        backup.ripristina_mycinema(st["backup"]["nome"])
    else:
        esporta_per_versione_precedente(log)
    # La destinazione è stata scelta esplicitamente: non deve restare esclusa
    # da un precedente guasto o da un ritorno effettuato in passato.
    riabilita_versione(st["precedente"])
    scarta_versione(VERSIONE)
    try:   # se l'installazione è scrivibile aggiorno anche active.txt (non indispensabile)
        tmp = os.path.join(st["radice"], NOME_MANIFEST + ".nuovo")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(f"{st['precedente']}\n{VERSIONE}\n")
        os.replace(tmp, os.path.join(st["radice"], NOME_MANIFEST))
    except OSError as exc:
        logging.info("active.txt non scrivibile (%s): vale la scelta per utente", exc)
    cache_layout.riporta(android.cartella_dati())
    log(f"Al prossimo avvio parte la versione {st['precedente']}.")
    return [os.path.join(st["radice"], sfondo.NOME_LAUNCHER)]
