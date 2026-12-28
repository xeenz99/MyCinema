"""Shared layout for regenerable visual cache.

Existing installations keep their old directories until explicit safe migration.
New visual cache directories are grouped together. No scans, moves or deletes
are performed while resolving paths for a player or web request.
"""
import os
import stat

RADICE = "cache"
TIPI = frozenset(("locandine", "anteprime"))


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
    # Do not silently abandon existing offline assets or switch mid-session.
    # A mixed old/new layout must be reconciled in a separate migration.
    if os.path.lexists(vecchia):
        return vecchia
    radice = os.path.join(radice_dati, RADICE)
    nuova = os.path.join(radice, tipo)
    if not _directory_sicura(radice) or not _directory_sicura(nuova):
        # Do not follow an unexpected link or overwrite a conflicting object.
        return vecchia
    return nuova
