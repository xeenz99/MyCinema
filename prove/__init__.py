"""Every test process gets its own data folder: a test must never read or write the data of who runs it."""
import atexit
import os
import shutil
import tempfile


def _isola():
    temp = os.path.realpath(tempfile.gettempdir())
    attuale = os.path.realpath(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"))
    if attuale == temp or attuale.startswith(temp + os.sep):
        return   # already isolated by the script that imported us
    cartella = tempfile.mkdtemp(prefix="mycinema-prove-")
    os.environ["LOCALAPPDATA"] = cartella
    atexit.register(shutil.rmtree, cartella, ignore_errors=True)


_isola()
