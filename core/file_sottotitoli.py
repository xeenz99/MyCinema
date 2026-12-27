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


def identita(percorso):
    try:
        return _firma(os.lstat(percorso))
    except FileNotFoundError:
        return None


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
                if _firma(os.fstat(originale.fileno())) != attesa:
                    raise OSError("Sottotitolo modificato durante il lavoro")
                shutil.copyfileobj(originale, copia)
                if _firma(os.fstat(originale.fileno())) != attesa:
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
