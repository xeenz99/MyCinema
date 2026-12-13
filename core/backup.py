"""Backup di MyCinema e di Jellyfin su un altro disco.

Copia (pochi MB, una volta al giorno, tiene gli ultimi 7):
  - MyCinema: impostazioni, visti, coda, raccolta, lista, sonno… e il suo database;
  - Jellyfin: configurazione, utenti, visti e posizioni (database), impostazioni dei plugin.
Non copia film, locandine, anteprime e file temporanei (si ricreano da soli).
I database si copiano con il metodo di SQLite che dà una copia coerente anche mentre il programma è aperto.
"""
import datetime as dt
import json
import logging
import os
import shutil
import sqlite3

from core import android, impostazioni

TENERE = 7
SALTA_MYCINEMA = {"locandine", "platform-tools", "migliora_lavoro", "migliora_anteprima", "realesrgan"}
SALTA_FILE = (".log", ".importato", ".tmp", "-wal", "-shm")


def cartella_jellyfin():
    for base in (os.environ.get("ProgramData", ""), os.environ.get("LOCALAPPDATA", "")):
        for rel in (r"Jellyfin\Server", "jellyfin"):
            p = os.path.join(base, rel)
            if os.path.isdir(os.path.join(p, "config")):
                return p
    return None


def destinazione_predefinita():
    """Di base sul disco dei film (un disco diverso da quello di Windows), in «Backup MyCinema»."""
    from core.ui_web_pagine import cartella_media
    media = cartella_media()
    if media:
        radice = os.path.splitdrive(os.path.abspath(media))[0] + os.sep
        return os.path.join(radice, "Backup MyCinema")
    return ""


def destinazione():
    return impostazioni.carica().get("backup_cartella") or destinazione_predefinita()


def _copia_db(da, a):
    """Copia coerente di un database SQLite, anche se è aperto da un altro programma."""
    sorgente = sqlite3.connect(f"file:{da}?mode=ro", uri=True, timeout=30)
    try:
        dest = sqlite3.connect(a)
        try:
            sorgente.backup(dest)
        finally:
            dest.close()
    finally:
        sorgente.close()


def _copia_cartella(da, a, salta_cartelle=(), solo=None, errori=None):
    """Copia una cartella. Gli errori vengono raccolti per impedire backup falsamente completi."""
    errori = errori if errori is not None else []
    if not os.path.isdir(da):
        raise FileNotFoundError(f"Cartella sorgente non disponibile: {da}")

    def segnala_errore(exc):
        errori.append(str(exc))
        logging.warning("backup: impossibile leggere una cartella (%s)", exc)

    n = 0
    for radice, dirs, nomi in os.walk(da, onerror=segnala_errore):
        dirs[:] = [d for d in dirs if d not in salta_cartelle and not (radice == da and solo and d not in solo)]
        for nome in nomi:
            if nome.lower().endswith(SALTA_FILE):
                continue
            if radice == da and solo and nome not in solo and not any(nome.endswith(x) for x in (".json", ".db")):
                continue
            src = os.path.join(radice, nome)
            dst = os.path.join(a, os.path.relpath(src, da))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            try:
                if nome.lower().endswith(".db"):
                    _copia_db(src, dst)
                else:
                    shutil.copy2(src, dst)
                n += 1
            except Exception as exc:
                errore = f"{src}: {exc}"
                errori.append(errore)
                logging.warning("backup: non copiato %s (%s)", src, exc)
    return n


def fai(log=print):
    """Fa un backup adesso. Restituisce la cartella creata."""
    base = destinazione()
    if not base:
        raise RuntimeError("scegli prima dove salvare il backup")
    if os.path.splitdrive(os.path.abspath(base))[0].lower() == \
            os.path.splitdrive(os.path.abspath(android.cartella_dati()))[0].lower():
        log("Attenzione: il backup è sullo stesso disco dei dati (se si rompe il disco, si perdono entrambi)")
    # I secondi evitano collisioni se un backup manuale segue quello automatico nello stesso minuto.
    nome = dt.datetime.now().strftime("%Y-%m-%d %H.%M.%S")
    cart = os.path.join(base, nome)
    tmp = cart + " (in corso)"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp, exist_ok=True)
    errori = []
    n = _copia_cartella(android.cartella_dati(), os.path.join(tmp, "MyCinema"),
                        SALTA_MYCINEMA, errori=errori)
    log(f"Backup di MyCinema: {n} file")
    j = cartella_jellyfin()
    if j:
        nj = 0
        for sotto in ("config", os.path.join("plugins", "configurations")):
            if os.path.isdir(os.path.join(j, sotto)):
                nj += _copia_cartella(os.path.join(j, sotto), os.path.join(tmp, "Jellyfin", sotto),
                                       errori=errori)
        dati = os.path.join(j, "data")
        if os.path.isdir(dati):
            for nome_db in os.listdir(dati):
                if nome_db.lower().endswith(".db"):
                    os.makedirs(os.path.join(tmp, "Jellyfin", "data"), exist_ok=True)
                    try:
                        _copia_db(os.path.join(dati, nome_db), os.path.join(tmp, "Jellyfin", "data", nome_db))
                        nj += 1
                    except Exception as exc:
                        errori.append(f"{os.path.join(dati, nome_db)}: {exc}")
                        logging.warning("backup jellyfin %s: %s", nome_db, exc)
        log(f"Backup di Jellyfin: {nj} file")

    # Non pubblicare e non registrare come riuscita una copia che ha saltato anche un solo file.
    # I backup precedenti restano intatti; la cartella temporanea viene eliminata.
    if errori:
        shutil.rmtree(tmp, ignore_errors=True)
        primo = errori[0]
        raise RuntimeError(f"Backup interrotto: {len(errori)} errore/i di copia. Primo problema: {primo}")

    with open(os.path.join(tmp, "LEGGIMI.txt"), "w", encoding="utf-8") as f:
        f.write("Backup di MyCinema e Jellyfin del " + nome + ".\n\n"
                "MyCinema: si ripristina da MyCinema › Impostazioni › Backup › Ripristina.\n"
                "Jellyfin: con Jellyfin chiuso, copia le cartelle config, data e plugins\\configurations in\n"
                + (j or r"C:\ProgramData\Jellyfin\Server") + " (sostituendo i file).\n")
    os.replace(tmp, cart)
    # tengo solo gli ultimi
    vecchi = sorted(d for d in os.listdir(base) if os.path.isdir(os.path.join(base, d)) and "(in corso)" not in d)
    for d in vecchi[:-TENERE]:
        shutil.rmtree(os.path.join(base, d), ignore_errors=True)
    impostazioni.imposta("backup_ultimo", nome)
    return cart


def elenco():
    base = destinazione()
    if not base or not os.path.isdir(base):
        return []
    return sorted((d for d in os.listdir(base) if os.path.isdir(os.path.join(base, d, "MyCinema"))), reverse=True)


def ripristina_mycinema(nome):
    """Rimette i dati di MyCinema da un backup (va riaperto MyCinema subito dopo)."""
    da = os.path.join(destinazione(), nome, "MyCinema")
    if not os.path.isdir(da):
        raise RuntimeError("backup non trovato")
    a = android.cartella_dati()
    try:   # il database va chiuso prima di sostituirlo
        from core import archivio_db
        if archivio_db._conn is not None:
            archivio_db._conn.close()
            archivio_db._conn = None
    except Exception:
        pass
    for radice, _, nomi in os.walk(da):
        for nome_f in nomi:
            src = os.path.join(radice, nome_f)
            dst = os.path.join(a, os.path.relpath(src, da))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
    return True


def da_fare():
    """True se oggi non è ancora stato fatto il backup automatico."""
    imp = impostazioni.carica()
    if not imp.get("backup_auto", True) or not destinazione():
        return False
    ultimo = imp.get("backup_ultimo") or ""
    return not ultimo.startswith(dt.date.today().isoformat())
