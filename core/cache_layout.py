"""One place for the cache that can be made again: `cache/locandine` (artwork and backgrounds) and `cache/anteprime` (seek previews).

Up to beta 37 the two folders lay beside the personal data. At the start `riunisci` renames them: same disk, one
operation each, nothing is copied, downloaded or left halfway. Personal records, the shared database and the backups
are not cache and are never touched here. Resolving a path moves and scans nothing.
"""
import logging
import os
import shutil
import stat

RADICE = "cache"
TIPI = frozenset(("locandine", "anteprime"))
ARRIVO = ".arrivo"   # what an older version made again after a rollback, waiting to be put with the rest


def _directory_sicura(percorso):
    """Missing is fine; existing non-directory or reparse point is not."""
    try:
        info = os.lstat(percorso)
    except FileNotFoundError:
        return True
    except OSError:
        return False
    return (stat.S_ISDIR(info.st_mode)
            and not getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def cartella(radice_dati, tipo):
    if tipo not in TIPI:
        raise ValueError("Unknown visual cache kind")
    vecchia = os.path.join(radice_dati, tipo)
    # Still there: the rename has not been possible (a file in use) and is tried again at the next start.
    if os.path.lexists(vecchia):
        return vecchia
    radice = os.path.join(radice_dati, RADICE)
    nuova = os.path.join(radice, tipo)
    if not _directory_sicura(radice) or not _directory_sicura(nuova):
        # Do not follow an unexpected link or overwrite a conflicting object.
        return vecchia
    return nuova


def riunisci(radice_dati):
    """At the start, before anyone reads the cache. Returns the kinds moved; whatever cannot be moved stays where it is and works."""
    radice, fatti = os.path.join(radice_dati, RADICE), []
    for tipo in sorted(TIPI):
        vecchia, nuova = os.path.join(radice_dati, tipo), os.path.join(radice, tipo)
        if not os.path.lexists(vecchia) or not all(map(_directory_sicura, (vecchia, radice, nuova))):
            continue
        try:
            os.makedirs(radice, exist_ok=True)
            if os.path.lexists(nuova):   # an older version worked here in the meantime: its files join later, without waiting
                n = 1
                while os.path.lexists(f"{nuova}{ARRIVO}{n}"):
                    n += 1
                nuova = f"{nuova}{ARRIVO}{n}"
            os.rename(vecchia, nuova)
            fatti.append(tipo)
        except OSError as exc:
            logging.info("cache: %s resta dov'era, riprovo al prossimo avvio (%s)", tipo, exc)
    if fatti:
        logging.info("cache: %s in una cartella sola", ", ".join(fatti))
    return fatti


def _buona(percorso):
    if os.path.isdir(percorso):
        return os.path.isfile(os.path.join(percorso, "indice.json"))
    return os.path.isfile(percorso) and os.path.getsize(percorso) > 0


def unisci_arrivi(radice_dati, stop=None):
    """In the background: every entry of an arrival takes its place unless a good one is already there. Stopped halfway, it goes on at the next start."""
    radice = os.path.join(radice_dati, RADICE)
    if not _directory_sicura(radice) or not os.path.isdir(radice):
        return 0
    messi = 0
    for nome in sorted(os.listdir(radice)):
        tipo, trovato, _ = nome.partition(ARRIVO)
        arrivo, nuova = os.path.join(radice, nome), os.path.join(radice, tipo)
        if not trovato or tipo not in TIPI or not _directory_sicura(arrivo) or not _directory_sicura(nuova):
            continue
        for voce in os.listdir(arrivo):
            if stop is not None and stop.is_set():
                return messi
            da, a = os.path.join(arrivo, voce), os.path.join(nuova, voce)
            try:
                os.makedirs(nuova, exist_ok=True)
                if voce.endswith((".part", ".z", ".lavoro")) or os.path.lexists(a) and _buona(a) or not _buona(da):
                    _togli(da)
                else:
                    if os.path.lexists(a):
                        _togli(a)
                    os.rename(da, a)
                    messi += 1
            except OSError:
                continue   # in use: next start
        try:
            os.rmdir(arrivo)
        except OSError:
            pass
    return messi


def _togli(percorso):
    if os.path.isdir(percorso) and _directory_sicura(percorso):
        shutil.rmtree(percorso)
    else:
        os.remove(percorso)


def riporta(radice_dati):
    """Going back to an older version, which looks only in the old folders: they are given back, so that it downloads nothing again."""
    fatti = []
    for tipo in sorted(TIPI):
        vecchia, nuova = os.path.join(radice_dati, tipo), os.path.join(radice_dati, RADICE, tipo)
        if os.path.lexists(vecchia) or not os.path.isdir(nuova) or not all(map(_directory_sicura, (os.path.dirname(nuova), nuova))):
            continue
        try:
            os.rename(nuova, vecchia)
            fatti.append(tipo)
        except OSError as exc:
            logging.info("cache: %s non riportata, la versione precedente la rifà (%s)", tipo, exc)
    return fatti
