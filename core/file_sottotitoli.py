"""Atomic subtitle writes and conservative preservation of the first useful copy."""
import os
import shutil
import stat
import tempfile
import threading

_blocco = threading.RLock()


def _firma(s):
    if not stat.S_ISREG(s.st_mode) or getattr(s, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400):
        raise OSError("Il sottotitolo o la copia non è un file regolare")
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def _firma_percorso(percorso):
    return _firma(os.lstat(percorso))


def _firma_handle(file):
    st = os.fstat(file.fileno())
    firma = _firma(st)
    if os.name != "nt":
        return firma
    # Windows path stat and descriptor stat may expose distinct file ID formats.
    # A native handle identity must only be compared with another handle identity.
    import ctypes
    import msvcrt
    from ctypes import wintypes

    class Info(ctypes.Structure):
        _fields_ = [("attributes", wintypes.DWORD),
                    ("creation", wintypes.FILETIME),
                    ("access", wintypes.FILETIME),
                    ("write", wintypes.FILETIME),
                    ("volume", wintypes.DWORD),
                    ("size_high", wintypes.DWORD),
                    ("size_low", wintypes.DWORD),
                    ("links", wintypes.DWORD),
                    ("index_high", wintypes.DWORD),
                    ("index_low", wintypes.DWORD)]

    info = Info()
    get = ctypes.WinDLL("kernel32", use_last_error=True).GetFileInformationByHandle
    get.argtypes = (wintypes.HANDLE, ctypes.POINTER(Info))
    get.restype = wintypes.BOOL
    if not get(msvcrt.get_osfhandle(file.fileno()), ctypes.byref(info)):
        raise ctypes.WinError(ctypes.get_last_error())
    if info.attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise OSError("Il sottotitolo non è un file regolare")
    indice = (info.index_high << 32) | info.index_low
    if not indice:
        raise OSError("Identità del sottotitolo non verificabile")
    return (info.volume, indice, *firma[2:])


def identita(percorso):
    try:
        prima = _firma_percorso(percorso)
    except FileNotFoundError:
        return None
    with open(percorso, "rb") as file:
        handle = _firma_handle(file)
        if _firma_percorso(percorso) != prima or handle[2] != prima[2]:
            raise OSError("Sottotitolo modificato durante il lavoro")
    return prima, handle


def _verifica(percorso, attesa):
    if identita(percorso) != attesa:
        raise OSError("Sottotitolo modificato durante il lavoro: lasciato com'è")


def _elimina_temporaneo(percorso):
    if percorso is not None:
        try:
            os.unlink(percorso)
        except OSError:
            pass


def _copia_precedente(dest, attesa, cartella):
    bak = dest + ".bak"
    if identita(bak) is not None:
        return
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(dir=cartella, prefix=".mycinema-srt-", suffix=".mycinema_tmp", delete=False) as copia:
            tmp = copia.name
            with open(dest, "rb") as originale:
                if _firma_handle(originale) != attesa[1]:
                    raise OSError("Sottotitolo modificato durante il lavoro")
                shutil.copyfileobj(originale, copia)
                if _firma_handle(originale) != attesa[1]:
                    raise OSError("Sottotitolo modificato durante la copia")
            copia.flush()
            os.fsync(copia.fileno())
        _verifica(dest, attesa)
        # Both operations publish exclusively: never replace an existing user's backup.
        if os.name == "nt":
            os.rename(tmp, bak)
        else:
            os.link(tmp, bak)
    finally:
        _elimina_temporaneo(tmp)


def pubblica(percorso, righe, attesa, *, backup=False):
    """Write privately, then publish only if the expected subtitle is still current."""
    dest = os.path.abspath(os.fspath(percorso))
    cartella = os.path.dirname(dest)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=cartella,
                prefix=".mycinema-srt-", suffix=".mycinema_tmp", delete=False) as f:
            tmp = f.name
            for riga in righe:
                f.write(riga)
            f.flush()
            os.fsync(f.fileno())
        # Only the short file publication is serialized; network and audio analysis are not.
        with _blocco:
            _verifica(dest, attesa)
            if backup and attesa is not None:
                _copia_precedente(dest, attesa, cartella)
            _verifica(dest, attesa)
            if attesa is None:
                # A file arriving after the final check must not be overwritten.
                if os.name == "nt":
                    os.rename(tmp, dest)
                else:
                    os.link(tmp, dest)
            else:
                os.replace(tmp, dest)
    finally:
        _elimina_temporaneo(tmp)
