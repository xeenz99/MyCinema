"""Percorsi dei dati personali separati per profilo.

Il profilo principale mantiene la compatibilità con i file legacy finché la
migrazione verificata non crea la copia nella propria cartella. I file personali
ammessi sono cronologia, lista Da vedere, stato della pulizia e segnalibri della modalità sonno.
"""
import json
import os
import re
import shutil
import tempfile

from core import android, profili


def percorso_personale(nome_file, profilo_id=None):
    ammesso = nome_file in {"visti.json", "da_vedere.json", "pulizia_visti.json", "sonno.json",
                            "tel_da_confermare.json", "preferenze.json", "raccolta.json", "sincronizza.json",
                            "notifiche.json", "riprese.json", "visioni.json", "coda.json", "giudizi.json", "andati_da_soli.json"}
    ammesso = ammesso or bool(re.fullmatch(r"sync_[A-Za-z0-9_-]{1,240}\.json", nome_file))
    if not ammesso:
        raise ValueError("File personale non ammesso.")
    radice = android.cartella_dati()
    if profilo_id is None:
        profilo = profili.attivo()
        profilo_id = profilo["id"]
    else:
        profilo = next((p for p in profili.elenco() if p["id"] == profilo_id), None)
        if profilo is None:
            raise ValueError("Profilo personale non registrato.")
    cartella = os.path.join(radice, "profili", profilo_id)
    destinazione = os.path.join(cartella, nome_file)

    # Compatibilità temporanea: soltanto il profilo legacy principale può
    # leggere i vecchi file condivisi. Gli altri profili partono isolati.
    if profilo_id == "principale" and not profilo.get("dati_migrati", False):
        legacy = os.path.join(radice, nome_file)
        if os.path.exists(legacy):
            return legacy
    return destinazione


FILE_PERSONALI = {
    "visti.json": dict,
    "da_vedere.json": list,
    "pulizia_visti.json": dict,
    "sonno.json": list,
    "tel_da_confermare.json": dict,
    "preferenze.json": dict,
    "raccolta.json": dict,
    "sincronizza.json": dict,
    "riprese.json": dict,
    "visioni.json": dict,
    "coda.json": list,
    "giudizi.json": dict,
    "andati_da_soli.json": dict,
}


def migra_principale(log=print, stop=None):
    """Copia i dati legacy del profilo principale dopo backup verificato; conserva sempre gli originali."""
    from core import backup

    registro = profili.carica()
    voce = next((v for v in registro["profili"] if v["id"] == "principale"), None)
    if voce is None:
        raise RuntimeError("Il profilo principale non esiste nel registro.")
    if voce.get("dati_migrati", False):
        return {"gia_migrato": True, "file": [], "backup": None}
    if stop is not None and stop.is_set():
        raise InterruptedError("Migrazione interrotta prima del backup.")

    radice = os.path.abspath(android.cartella_dati())
    cartella_profili = os.path.join(radice, "profili")
    destinazione = os.path.join(cartella_profili, "principale")
    preferenze_profilo_esistenti = os.path.isfile(os.path.join(destinazione, "preferenze.json"))
    os.makedirs(cartella_profili, exist_ok=True)

    # Prima valida le sorgenti: un JSON corrotto non deve essere copiato né attivato.
    sorgenti = {}
    tipi = dict(FILE_PERSONALI)
    try:
        for nome in os.listdir(radice):
            if re.fullmatch(r"sync_[A-Za-z0-9_-]{1,240}\.json", nome):
                tipi[nome] = list
    except OSError as exc:
        raise RuntimeError("Non riesco a leggere la cartella dati per la migrazione.") from exc
    for nome, tipo in tipi.items():
        sorgente = os.path.join(radice, nome)
        if not os.path.exists(sorgente):
            continue
        if os.path.islink(sorgente) or not os.path.isfile(sorgente):
            raise RuntimeError(f"File personale non valido: {nome}")
        try:
            with open(sorgente, encoding="utf-8") as f:
                dati = json.load(f)
        except (OSError, ValueError, UnicodeError) as exc:
            raise RuntimeError(f"Non posso migrare {nome}: il JSON non è leggibile.") from exc
        if not isinstance(dati, tipo):
            raise RuntimeError(f"Non posso migrare {nome}: struttura JSON non valida.")
        sorgenti[nome] = (sorgente, dati)

    # Le vecchie preferenze personali potevano essere conservate dentro
    # impostazioni.json. Le estraiamo senza riscrivere il file originale.
    preferenze_legacy = {}
    if "preferenze.json" not in sorgenti and not preferenze_profilo_esistenti:
        from core import impostazioni
        for nome_impostazioni in ("impostazioni.json", "impostazioni.json.bak"):
            percorso_impostazioni = os.path.join(radice, nome_impostazioni)
            if not os.path.isfile(percorso_impostazioni):
                continue
            try:
                with open(percorso_impostazioni, encoding="utf-8") as f:
                    archivio = json.load(f)
            except (OSError, ValueError, UnicodeError):
                continue
            if isinstance(archivio, dict):
                preferenze_legacy = {k: v for k, v in archivio.items()
                                     if k in impostazioni.CHIAVI_PERSONALI}
                if preferenze_legacy:
                    break

    if stop is not None and stop.is_set():
        raise InterruptedError("Migrazione interrotta prima del backup.")

    # Il backup completo è obbligatorio. La destinazione non può trovarsi
    # dentro la cartella dati, altrimenti il backup finirebbe nella propria copia.
    base_backup = backup.destinazione()
    if not base_backup:
        raise RuntimeError("Prima della migrazione scegli una cartella di backup.")
    if backup._percorsi_sovrapposti(os.path.abspath(base_backup), radice):
        raise RuntimeError("La cartella di backup deve essere esterna alla cartella dati di CineFresh.")
    cart_backup = backup.fai(log=log, stop=stop)
    backup_mycinema = os.path.join(cart_backup, "MyCinema")
    backup._verifica_cartella_ripristino(backup_mycinema)
    for nome, (sorgente, dati) in sorgenti.items():
        copia = os.path.join(backup_mycinema, nome)
        if not os.path.isfile(copia):
            raise RuntimeError(f"Il backup verificato non contiene {nome}.")
        with open(copia, encoding="utf-8") as f:
            if json.load(f) != dati:
                raise RuntimeError(f"La copia di backup di {nome} non coincide con l'originale.")

    if preferenze_profilo_esistenti:
        # Il profilo ha già un archivio preferenze più recente: il file legacy
        # viene comunque conservato nel backup e nella cartella originale.
        sorgenti.pop("preferenze.json", None)

    # Verifica che le preferenze estratte siano effettivamente presenti nel
    # backup del vecchio archivio globale, se non esisteva un file dedicato.
    if preferenze_legacy:
        backup_impostazioni = None
        for nome_impostazioni in ("impostazioni.json", "impostazioni.json.bak"):
            copia = os.path.join(backup_mycinema, nome_impostazioni)
            if not os.path.isfile(copia):
                continue
            try:
                with open(copia, encoding="utf-8") as f:
                    archivio = json.load(f)
            except (OSError, ValueError, UnicodeError):
                continue
            if isinstance(archivio, dict):
                backup_impostazioni = archivio
                break
        if backup_impostazioni is None or any(backup_impostazioni.get(k) != v
                                               for k, v in preferenze_legacy.items()):
            raise RuntimeError("Il backup non conserva tutte le preferenze personali legacy.")
        sorgenti["preferenze.json"] = (None, preferenze_legacy)

    if preferenze_profilo_esistenti:
        # Il file già presente nel profilo è più recente del vecchio archivio globale.
        sorgenti.pop("preferenze.json", None)

    if stop is not None and stop.is_set():
        raise InterruptedError("Migrazione interrotta dopo il backup; i dati originali sono intatti.")

    os.makedirs(destinazione, exist_ok=True)
    staging = tempfile.mkdtemp(prefix=".migrazione-profili-", dir=cartella_profili)
    pubblicati = []
    precedenti = {}
    cartella_precedenti = os.path.join(staging, "precedenti")
    try:
        # Salva in staging gli eventuali file già presenti: un errore a metà
        # pubblicazione deve poter ripristinare esattamente lo stato iniziale.
        for nome in sorgenti:
            target = os.path.join(destinazione, nome)
            if os.path.lexists(target):
                if os.path.islink(target) or not os.path.isfile(target):
                    raise RuntimeError(f"La destinazione contiene un elemento non valido: {nome}")
                os.makedirs(cartella_precedenti, exist_ok=True)
                copia_precedente = os.path.join(cartella_precedenti, nome)
                shutil.copy2(target, copia_precedente)
                precedenti[nome] = copia_precedente

        # Prepara e valida tutte le copie prima di pubblicarne anche solo una.
        for nome, (sorgente, dati) in sorgenti.items():
            if stop is not None and stop.is_set():
                raise InterruptedError("Migrazione interrotta durante la preparazione.")
            if os.path.islink(os.path.join(destinazione, nome)):
                raise RuntimeError(f"La destinazione contiene un collegamento non consentito: {nome}")
            copia = os.path.join(staging, nome)
            if sorgente is None:
                with open(copia, "w", encoding="utf-8", newline="\n") as f:
                    json.dump(dati, f, ensure_ascii=False, indent=2)
                    f.flush()
                    os.fsync(f.fileno())
            else:
                shutil.copy2(sorgente, copia)
            with open(copia, encoding="utf-8") as f:
                if json.load(f) != dati:
                    raise RuntimeError(f"Verifica della copia fallita per {nome}.")

        for nome in sorgenti:
            if stop is not None and stop.is_set():
                raise InterruptedError("Migrazione interrotta durante la pubblicazione.")
            os.replace(os.path.join(staging, nome), os.path.join(destinazione, nome))
            pubblicati.append(nome)

        # Verifica di nuovo i file pubblicati prima di cambiare il selettore del resolver.
        for nome, (_, dati) in sorgenti.items():
            with open(os.path.join(destinazione, nome), encoding="utf-8") as f:
                if json.load(f) != dati:
                    raise RuntimeError(f"Verifica finale fallita per {nome}.")

        if stop is not None and stop.is_set():
            raise InterruptedError("Migrazione interrotta prima dell'attivazione; i file legacy restano validi.")

        aggiornato = profili.carica()
        principale = next(v for v in aggiornato["profili"] if v["id"] == "principale")
        principale["dati_migrati"] = True
        profili.salva(aggiornato)
        try:
            log(f"Migrazione completata: {len(pubblicati)} archivi personali copiati. Gli originali sono conservati.")
        except Exception:
            pass
        return {"gia_migrato": False, "file": pubblicati, "backup": cart_backup}
    except Exception as errore:
        problemi_rollback = []
        for nome in reversed(pubblicati):
            target = os.path.join(destinazione, nome)
            try:
                precedente = precedenti.get(nome)
                if precedente:
                    os.replace(precedente, target)
                elif os.path.lexists(target):
                    os.unlink(target)
            except OSError as exc:
                problemi_rollback.append(f"{nome}: {exc}")
        if problemi_rollback:
            raise RuntimeError(
                "Migrazione fallita e ripristino delle copie parziali incompleto: "
                + "; ".join(problemi_rollback)
                + ". I file originali e il backup verificato sono conservati."
            ) from errore
        raise
    finally:
        shutil.rmtree(staging, ignore_errors=True)
