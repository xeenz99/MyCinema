"""Impostazioni generali di MyCinema.

Il file JSON viene scritto in modo atomico. Prima di sostituire un file valido
ne viene conservata una copia .bak; un JSON danneggiato viene preservato per
diagnosi e, se possibile, recuperato dalla copia precedente.
"""

import contextvars
import copy
import json
import os
import shutil
import threading
import time
from datetime import datetime

from core import android

PREDEFINITE = {
    "tema": "Scuro",               # Scuro / Chiaro / Sistema
    "sfondo": True,                # chiudendo la finestra resta l'icona vicino all'orologio
    "notifiche": True,
    "raccolta_notifiche_attesa_s": 600,
    "raccolta_migliora": False,    # film: tieni da solo la copia nettamente migliore (l'altra va in quarantena)
    "avvisa_disco_pct": 10,        # avviso quando un disco ha meno del 10% libero
    "mentre_guardi": "basso",     # lavori pesanti mentre guardi: "basso" (a basso regime) o "pausa"
    "cancella_finiti": "giorno",
    "consigli_scartati": [],      # titoli segnati «Non mi interessa» nei Consigliati (per profilo)  # film finiti e finale di una serie: "subito" o "giorno" (dal giorno dopo)
    "auto_cancella_dopo": 1,      # episodi successivi già visti prima di eliminare il precedente
    "auto_cancella": True,
    "pulizia_cestino": True,
    "quarantena_giorni": 7,       # dopo quanti giorni un video in quarantena si elimina da solo: 1, 3, 7, 14 o 30
    "sonno_attivo": True,
    "sonno_film": True,
    "spegni_forzato": False,      # lo spegnimento chiude anche i programmi aperti: un documento non salvato si perde
    "notte": "Sospendi",          # che cosa fa il PC di notte quando nessuno lo usa: "Sospendi", "Spegni", "Resta acceso" (o "Come di giorno", fino alla beta 37)
    "notte_min": "20 min",
    "notte_da": "23:00",
    "notte_a": "07:00",
    "impianto": "",               # con cosa si sente la TV: "casse", "soundbar", "5.1", "7.1", "cuffie"; vuoto = non scelto
    "scorta": "auto",             # quanto film avere pronto sulla TV: "auto", "normale" o "grande"
    "sottotitoli_extra": 1,       # secondi in più a schermo per ogni sottotitolo: 0, 1 o 2
    "sottotitoli_forzati": True,  # le scene in lingua straniera di un film in italiano: accesi da soli
    "consigli_altro": True,       # Consigliati: anche titoli di tendenza e più votati, non solo «Perché hai visto…»
    "salto_s": 10,                # secondi dei tasti avanti e indietro: 5, 10, 15 o 30
    "prossimo_dopo": 10,          # secondi prima che parta l'episodio dopo; 0 = parte solo se lo scegli
    "torna_indietro": True,       # riprendendo dopo una pausa lunga si riparte qualche secondo prima
    "anteprime_barra": True,      # le immagini spostandosi sulla barra: le prepara il PC quando è libero
    "salta_sigle": False,         # le sigle saltate da sole (un dispositivo può averlo deciso per sé)
    "riquadro_visione": True,     # sul PC, il riquadro con quello che si guarda altrove
    "barra_1": "da_recuperare",   # le due pagine in più nella barra del PC quando la finestra è larga; vuoto = niente
    "barra_2": "consigliati",
    "sonno_attesa_s": 75,
    "acceso_da_spento": False,    # la rete può accendere il PC anche quando è spento, non solo dalla sospensione
    "sonno_quando": "notte",       # «Sei sveglio?»: "notte" (stesso orario del riposo) o "sempre"
    "cavo_telefono": False,       # telefono collegato con il cavo: gli scaricamenti dell'app passano da lì
    "recupera_nuovi": True,       # episodi nuovi delle serie seguite in «Da recuperare»
    "ntfy_attivo": False,
    "riepilogo_settimana": True,
    "riepilogo_ultimo": "",
    "coda_suggerimenti": False,
    "uscite_extra": True,         # Uscite: anche serie e film che non hai (consigliati e in arrivo)
}

_cache = {"firma": None, "dati": None}
_blocco = threading.RLock()
_ultimo_recupero = None

CHIAVI_PERSONALI = frozenset({
    "auto_cancella", "auto_cancella_dopo", "pulizia_cestino", "cancella_finiti", "consigli_scartati",
    "sonno_attivo", "sonno_film", "sonno_quando", "sonno_attesa_s",
    "salto_s", "prossimo_dopo", "salta_sigle", "torna_indietro", "riquadro_visione", "consigli_altro", "barra_1", "barra_2",
    "riepilogo_settimana", "riepilogo_ultimo", "uscite_extra", "coda_suggerimenti",
    # ognuno riceve le notifiche sul proprio telefono e decide per la propria lista «Da recuperare»
    "ntfy_attivo", "ntfy_argomento", "ntfy_ultima_risposta", "recupera_nuovi",
})


SCELTE = {"salto_s": (5, 10, 15, 30), "prossimo_dopo": (0, 5, 10, 15, 30), "sonno_attesa_s": (45, 75, 120, 180), "auto_cancella_dopo": (1, 2, 3, 5, 99), "quarantena_giorni": (1, 3, 7, 14, 30)}
PAGINE_BARRA = ("", "da_recuperare", "coda", "consigliati", "streaming", "raccolta", "controllo", "statistiche", "attivita")


# Come si guarda: ogni TV e ogni telefono ha le sue scelte, il PC le proprie. Stanno con la sua sessione e spariscono con lei.
PER_DISPOSITIVO = ("lingua", "salto_s", "prossimo_dopo", "salta_sigle", "torna_indietro", "sottotitoli_extra", "sottotitoli_forzati")
dispositivo = contextvars.ContextVar("dispositivo", default="")   # impronta della sessione che sta chiedendo; vuota sul PC


def del_dispositivo():
    """Le impostazioni come valgono per chi sta chiedendo."""
    imp = carica()
    sue = ((imp.get("web_sessioni") or {}).get(dispositivo.get()) or {}).get("preferenze") or {}
    return dict(imp, **{k: sue[k] for k in PER_DISPOSITIVO if k in sue})


def preferenze_iniziali():
    """Un dispositivo nuovo comincia dalle scelte del PC; da lì in poi non si seguono più."""
    imp = carica()
    return {k: imp.get(k, PREDEFINITE[k]) for k in PER_DISPOSITIVO if k != "lingua"}   # la lingua: quella del PC finché non se ne sceglie una


def imposta_dispositivo(chiave, valore):
    chi = dispositivo.get()

    def cambia(sessioni):
        if chi in sessioni:
            sessioni[chi] = dict(sessioni[chi], preferenze=dict(sessioni[chi].get("preferenze") or {}, **{chiave: valore}))
        return sessioni
    return aggiorna_sessioni_web(cambia)


def comandi_player():
    """Le scelte del player per chi sta chiedendo."""
    imp = del_dispositivo()
    return {"salto": imp.get("salto_s", 10), "prossimo_dopo": imp.get("prossimo_dopo", 10), "salta_sigle": bool(imp.get("salta_sigle")), "torna_indietro": bool(imp.get("torna_indietro", True))}


def _file():
    return os.path.join(android.cartella_dati(), "impostazioni.json")


def _profilo_id():
    from core import profili
    return profili.id_attivo()


def _file_preferenze():
    return os.path.join(android.cartella_dati(), "profili", _profilo_id(), "preferenze.json")


def _file_preferenze_legacy():
    return os.path.join(android.cartella_dati(), "preferenze.json")


def _firma_file(percorso):
    try:
        st = os.stat(percorso)
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def _firma():
    profilo_id = _profilo_id()
    legacy = _firma_file(_file_preferenze_legacy()) if profilo_id == "principale" else None
    return (_firma_file(_file()), profilo_id, _firma_file(_file_preferenze()), legacy)


def _leggi_json(percorso):
    """Legge un oggetto JSON; rifiuta liste, numeri e valori null."""
    with open(percorso, encoding="utf-8") as f:
        dati = json.load(f)
    if not isinstance(dati, dict):
        raise ValueError("Il contenuto delle impostazioni non è un oggetto JSON")
    return dati


def _preserva_corrotto(percorso):
    """Crea una copia diagnostica senza spostare né modificare l'originale."""
    if not os.path.isfile(percorso):
        return None
    timbro = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    destinazione = percorso + ".corrotto-" + timbro
    try:
        shutil.copy2(percorso, destinazione)
        return destinazione
    except OSError:
        return None


def _scrivi_atomico(percorso, contenuto):
    cartella = os.path.dirname(percorso)
    os.makedirs(cartella, exist_ok=True)
    temporaneo = percorso + ".tmp"
    try:
        with open(temporaneo, "w", encoding="utf-8", newline="\n") as f:
            f.write(contenuto)
            f.flush()
            os.fsync(f.fileno())
        # Su Windows antivirus e indicizzatori possono bloccare per un istante
        # il file di destinazione: manteniamo i tentativi già previsti nella
        # versione originale, senza rinunciare alla sostituzione atomica.
        for tentativo in range(10):
            try:
                os.replace(temporaneo, percorso)
                break
            except PermissionError:
                if tentativo == 9:
                    raise
                time.sleep(0.2)
    finally:
        try:
            if os.path.exists(temporaneo):
                os.remove(temporaneo)
        except OSError:
            pass


def _carica_da_file(percorso):
    try:
        return _leggi_json(percorso)
    except (OSError, ValueError, UnicodeError):
        return None


def _carica_preferenze(percorso):
    if not os.path.isfile(percorso):
        return None
    try:
        with open(percorso, encoding="utf-8") as f:
            dati = json.load(f)
    except (OSError, ValueError, UnicodeError) as exc:
        raise RuntimeError("Preferenze personali del profilo danneggiate: nessuna modifica applicata.") from exc
    if not isinstance(dati, dict):
        raise RuntimeError("Preferenze personali del profilo non valide.")
    return {k: v for k, v in dati.items() if k in CHIAVI_PERSONALI}


def carica():
    """Carica le impostazioni macchina e sovrappone le preferenze del profilo attivo.

    Il vecchio profilo principale legge temporaneamente le preferenze legacy dal
    JSON globale; gli altri profili partono dai valori predefiniti.
    """
    global _ultimo_recupero
    from core import profili

    with profili.mantieni_attivo(), _blocco:
        firma = _firma()
        if _cache["dati"] is not None and firma == _cache["firma"]:
            return copy.deepcopy(_cache["dati"])

        percorso = _file()
        firma_globale = firma[0]
        dati = _carica_da_file(percorso) if firma_globale is not None else None
        recupero = None
        if dati is None:
            preservato = _preserva_corrotto(percorso) if firma_globale is not None else None
            backup = _carica_da_file(percorso + ".bak")
            if backup is not None:
                dati = backup
                recupero = {"esito": "backup", "copia_corrotta": preservato}
            elif firma_globale is not None:
                recupero = {"esito": "predefinite", "copia_corrotta": preservato}

        if dati is None:
            dati = {}
        risultato = dict(PREDEFINITE)
        risultato.update(dati)

        profilo_id = firma[1]
        percorso_pref = _file_preferenze()
        preferenze = _carica_preferenze(percorso_pref)
        if preferenze is None and profilo_id == "principale":
            preferenze = _carica_preferenze(_file_preferenze_legacy())
        if profilo_id == "principale":
            # chiavi diventate personali in una versione successiva: il principale continua a usare
            # i valori che aveva nel file globale finché non li salva nel proprio profilo
            preferenze = {**{k: dati[k] for k in CHIAVI_PERSONALI if k in dati}, **(preferenze or {})}
        elif preferenze is None:
            preferenze = {}
        for chiave in CHIAVI_PERSONALI:
            risultato.pop(chiave, None)
        risultato.update({k: PREDEFINITE[k] for k in CHIAVI_PERSONALI if k in PREDEFINITE})
        risultato.update(preferenze)

        _ultimo_recupero = recupero
        _cache["firma"], _cache["dati"] = _firma(), risultato
        return copy.deepcopy(risultato)


def stato_recupero():
    """Restituisce l'ultimo esito di recupero, senza esporre valori o segreti."""
    with _blocco:
        return copy.deepcopy(_ultimo_recupero)


def _porta_nel_principale(valori):
    percorso = os.path.join(android.cartella_dati(), "profili", "principale", "preferenze.json")
    esistenti = _carica_preferenze(percorso)
    if esistenti is None:
        esistenti = _carica_preferenze(_file_preferenze_legacy()) or {}
    mancanti = {k: v for k, v in valori.items() if k not in esistenti}
    if not mancanti:
        return
    esistenti.update(copy.deepcopy(mancanti))
    os.makedirs(os.path.dirname(percorso), exist_ok=True)
    if os.path.isfile(percorso):
        with open(percorso, "r", encoding="utf-8", newline="") as f:
            _scrivi_atomico(percorso + ".bak", f.read())
    _scrivi_atomico(percorso, json.dumps(esistenti, indent=2, ensure_ascii=False) + "\n")


def salva(dati, *, salva_sessioni_web=False):
    """Salva separatamente le impostazioni macchina e le preferenze del profilo attivo."""
    global _ultimo_recupero
    if not isinstance(dati, dict):
        raise TypeError("Le impostazioni devono essere un dizionario")

    from core import profili

    with profili.mantieni_attivo(), _blocco:
        percorso = _file()
        backup = percorso + ".bak"
        percorso_pref = _file_preferenze()
        profilo_id = _profilo_id()
        corrente = _carica_da_file(percorso) or {}
        preferenze_correnti = _carica_preferenze(percorso_pref)
        if preferenze_correnti is None and profilo_id == "principale":
            preferenze_correnti = _carica_preferenze(_file_preferenze_legacy())
        if profilo_id == "principale":
            preferenze_correnti = {**{k: corrente[k] for k in CHIAVI_PERSONALI if k in corrente},
                                   **(preferenze_correnti or {})}
        elif preferenze_correnti is None:
            preferenze_correnti = {}
        preferenze_correnti.update({
            k: copy.deepcopy(v) for k, v in dati.items()
            if k in CHIAVI_PERSONALI and
            (k in preferenze_correnti or k not in PREDEFINITE or v != PREDEFINITE[k])
        })
        globali = {k: copy.deepcopy(v) for k, v in dati.items() if k not in CHIAVI_PERSONALI}
        # Uno snapshot del chiamante può precedere una revoca o un nuovo accesso.
        if not salva_sessioni_web:
            registro = corrente.get("web_sessioni")
            if registro is None:
                globali.pop("web_sessioni", None)
            else:
                globali["web_sessioni"] = registro
        legacy_personali = {k: corrente[k] for k in CHIAVI_PERSONALI if k in corrente}
        if legacy_personali and profilo_id != "principale":
            # valori personali rimasti nel file globale da una versione precedente: appartengono al profilo
            # principale. Prima di toglierli dal file globale li porto nelle sue preferenze (senza sovrascrivere).
            _porta_nel_principale(legacy_personali)

        # Serializza entrambi prima di toccare file esistenti.
        contenuto = json.dumps(globali, indent=2, ensure_ascii=False) + "\n"
        contenuto_pref = json.dumps(preferenze_correnti, indent=2, ensure_ascii=False) + "\n"
        salva_pref = bool(preferenze_correnti or os.path.isfile(percorso_pref)
                          or any(k in corrente for k in CHIAVI_PERSONALI))

        if salva_pref:
            os.makedirs(os.path.dirname(percorso_pref), exist_ok=True)
            precedente_pref = _carica_preferenze(percorso_pref)
            if precedente_pref is not None and os.path.isfile(percorso_pref):
                with open(percorso_pref, "r", encoding="utf-8", newline="") as f:
                    _scrivi_atomico(percorso_pref + ".bak", f.read())
            elif os.path.isfile(percorso_pref):
                if _preserva_corrotto(percorso_pref) is None:
                    raise OSError("Impossibile conservare le preferenze personali danneggiate")
            _scrivi_atomico(percorso_pref, contenuto_pref)

        os.makedirs(os.path.dirname(percorso), exist_ok=True)
        backup_valido = _carica_da_file(backup)
        if corrente:
            with open(percorso, "r", encoding="utf-8", newline="") as f:
                precedente = f.read()
            _scrivi_atomico(backup, precedente)
        else:
            if os.path.isfile(percorso):
                if _preserva_corrotto(percorso) is None:
                    raise OSError("Impossibile conservare la copia delle impostazioni danneggiate")
            if backup_valido is None:
                _scrivi_atomico(backup, contenuto)

        _scrivi_atomico(percorso, contenuto)
        d = dict(PREDEFINITE)
        d.update(globali)
        d.update(preferenze_correnti)
        _cache["firma"], _cache["dati"] = _firma(), d
        _ultimo_recupero = None


def imposta(chiave, valore):
    from core import profili

    with profili.mantieni_attivo(), _blocco:
        d = carica()
        d[chiave] = valore
        if chiave == "web_sessioni":
            salva(d, salva_sessioni_web=True)
        else:
            salva(d)
        return d


def imposta_account_sottotitoli(chiave, utente, password_protetta):
    """Update the three global account fields in one locked settings save."""
    from core import profili

    if password_protetta and not password_protetta.startswith("dpapi:"):
        raise ValueError("Password OpenSubtitles non protetta")
    with profili.mantieni_attivo(), _blocco:
        d = carica()
        d.update(os_chiave=chiave, os_utente=utente, os_password=password_protetta)
        salva(d)
        return d


def aggiorna_sessioni_web(aggiorna):
    """Serializza lettura e scrittura del registro tra login e revoche."""
    from core import profili

    with profili.mantieni_attivo(), _blocco:
        sessioni = carica().get("web_sessioni")
        return imposta("web_sessioni", aggiorna(dict(sessioni) if isinstance(sessioni, dict) else {}))
