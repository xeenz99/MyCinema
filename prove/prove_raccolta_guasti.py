"""The Collection moves the owner's files: a failure at every single disk operation, one at a time, must never lose a video.

A whole real round runs on real files. At operation number n the disk refuses it, or the program dies just before or just after it;
then MyCinema starts again. The video must always exist complete, the library must never show half of it, and the next round ends the work."""
import builtins
import errno
import os
import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import raccolta  # noqa: E402
from prove.prove_raccolta_dal_vivo import Dal  # noqa: E402

CONTENUTO = bytes(range(256)) * 700
NOME = "Dark.S01E03.1080p.mkv"
FUNZIONI = ("link", "unlink", "remove", "fsync", "replace", "rename", "makedirs", "utime")


class Spento(BaseException):
    """The PC goes off: no «except Exception» may handle it."""


class Guasto:
    """Counts the disk operations inside [radice] and breaks number [n]. fine: how many there were."""
    def __init__(self, radice, n, tipo):
        self.radice, self.n, self.tipo, self.fatte, self.dove, self.morto = str(radice), n, tipo, 0, "", False

    def _passa(self, nome, vera, a, k):
        if threading.current_thread() is not threading.main_thread() or not any(isinstance(x, (str, os.PathLike)) and str(x).startswith(self.radice) for x in a) and nome != "fsync":
            return vera(*a, **k)
        if self.morto:
            raise Spento(nome)   # a dead program does nothing else, not even the cleanup
        self.fatte += 1
        if self.fatte != self.n:
            return vera(*a, **k)
        self.dove = f"{nome} {[os.path.basename(str(x)) for x in a]}"
        if self.tipo == "rifiuto":
            raise PermissionError(errno.EACCES, "in uso", str(a[0]))
        self.morto = True
        if self.tipo == "dopo":
            fatto = vera(*a, **k)
            if hasattr(fatto, "close"):
                fatto.close()
        raise Spento(nome)

    def __enter__(self):
        self.patch = []
        for nome in FUNZIONI:
            self.patch.append(patch.object(os, nome, lambda *a, _n=nome, _v=getattr(os, nome), **k: self._passa(_n, _v, a, k)))
        aperta = builtins.open

        def apri(f, modo="r", *a, **k):
            if any(c in modo for c in "wxa+"):
                return self._passa("open", lambda *x, **y: aperta(*x, **y), (f, modo, *a), k)
            return aperta(f, modo, *a, **k)
        self.patch.append(patch.object(builtins, "open", apri))
        for p in self.patch:
            p.start()
        return self

    def __exit__(self, *_):
        for p in reversed(self.patch):
            p.stop()


class Guasti(Dal):
    def prepara(self, modo, stesso_disco):
        raccolta.togli_cartella(str(self.arrivi))
        raccolta.aggiungi_cartella(str(self.arrivi), modo)
        self.applica(patch.object(raccolta, "_stesso_disco", return_value=stesso_disco))

        def pubblica(da, a):   # as on Windows: one single operation, which refuses a name already taken
            if os.path.lexists(a):
                raise FileExistsError(a)
            os.rename(da, a)
            return True
        self.applica(patch.object(raccolta, "_pubblica_senza_sovrascrivere", pubblica))
        self.applica(patch.object(raccolta.time, "sleep"))   # the retries on a file in use do not wait for real

    def giro(self):
        return raccolta.raccogli(str(self.lib), log=lambda *_: None)

    def video(self):
        """{relative path: complete?} of every video, partial copies apart."""
        return {str(p.relative_to(self.radice)): p.read_bytes() == CONTENUTO for c in (self.arrivi, self.lib) for p in c.rglob("*.mkv") if p.is_file()}

    def pulisci(self):
        for c in (self.arrivi, self.lib):
            for p in sorted(c.rglob("*"), reverse=True):
                p.unlink() if p.is_file() else p.rmdir()
        s = raccolta.stato()
        raccolta.salva_stato(dict(s, fatti={}, in_attesa={}, da_controllare={}, ignorati=[], storico=[]))

    def tutti(self, modo, stesso_disco, minimo):
        self.prepara(modo, stesso_disco)
        finale = self.lib / "Serie TV" / "Dark" / "Stagione 01"
        for tipo in ("rifiuto", "prima", "dopo"):
            n = 0
            while True:
                n += 1
                self.pulisci()
                self.arriva(NOME, CONTENUTO)
                with Guasto(self.radice, n, tipo) as g, patch("logging.exception"), patch("logging.warning"):
                    try:
                        self.giro()
                    except (Spento, OSError):
                        pass
                caso = f"{modo}, same disk {stesso_disco}, {tipo} at {n}: {g.dove}"
                dopo = self.video()
                self.assertTrue(dopo and all(dopo.values()), f"a video is lost or half: {caso} {dopo}")
                if modo == "copia":
                    self.assertTrue((self.arrivi / NOME).is_file(), f"copying never touches the original: {caso}")
                if not g.dove:
                    break   # fewer operations than n: all of them were tried
                for p in self.lib.rglob("*.dd_parziale"):
                    os.utime(p, (p.stat().st_mtime - 200,) * 2)   # two minutes later
                self.giro()
                self.giro()
                self.assertEqual([p.name.split(" - ")[0] for p in finale.glob("*.mkv")] if finale.is_dir() else [], ["Dark"], f"not finished afterwards: {caso} {self.video()} {self.dubbi()}")
                self.assertTrue(all(self.video().values()), caso)
                self.assertEqual((self.arrivi / NOME).exists(), modo == "copia", f"the original: {caso}")
                self.assertEqual(list(self.lib.rglob("*.dd_parziale")), [], caso)
            self.assertGreaterEqual(n, minimo, f"{tipo}: too few operations seen, the test no longer covers the work")

    def test_sposta_sullo_stesso_disco(self):
        self.tutti("sposta", True, 5)

    def test_sposta_su_un_altro_disco(self):
        self.tutti("sposta", False, 8)

    def test_copia(self):
        self.tutti("copia", False, 8)


if __name__ == "__main__":
    unittest.main()
