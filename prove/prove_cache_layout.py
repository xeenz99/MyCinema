"""One folder for the visual cache: moved at the start, never on playback; nothing personal is touched."""
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from core import cache_layout


class ProveCacheLayout(unittest.TestCase):
    def test_nuova_installazione_unica_radice_senza_scritture(self):
        with tempfile.TemporaryDirectory() as p:
            for tipo in ("locandine", "anteprime"):
                self.assertEqual(cache_layout.cartella(p, tipo), os.path.join(p, "cache", tipo))
            self.assertEqual(os.listdir(p), [])
            with self.assertRaises(ValueError):
                cache_layout.cartella(p, "../profili")

    def test_legacy_e_conflitto_non_spostati(self):
        with tempfile.TemporaryDirectory() as p:
            vecchia = Path(p, "locandine")
            nuova = Path(p, "cache", "locandine")
            vecchia.mkdir()
            nuova.mkdir(parents=True)
            (vecchia / "a.jpg").write_bytes(b"legacy")
            (nuova / "a.jpg").write_bytes(b"new")
            self.assertEqual(cache_layout.cartella(p, "locandine"), str(vecchia))
            self.assertEqual((vecchia / "a.jpg").read_bytes(), b"legacy")
            self.assertEqual((nuova / "a.jpg").read_bytes(), b"new")
            self.assertEqual(cache_layout.cartella(p, "anteprime"), os.path.join(p, "cache", "anteprime"))

    def test_ostacolo_e_reparse_non_usati(self):
        with tempfile.TemporaryDirectory() as p:
            radice = Path(p, "cache")
            radice.write_bytes(b"conflict")
            self.assertEqual(cache_layout.cartella(p, "locandine"), os.path.join(p, "locandine"))
            self.assertEqual(radice.read_bytes(), b"conflict")
            radice.unlink()
            radice.mkdir()
            from types import SimpleNamespace
            import stat
            info = SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0x400)
            with patch.object(cache_layout.os, "lstat", return_value=info):
                self.assertFalse(cache_layout._directory_sicura(str(radice)))

    def _vecchia(self, p):
        for nome, testo in (("locandine/a.jpg", b"a"), ("anteprime/x1/indice.json", b"{}"), ("anteprime/x1/0.jpg", b"0"), ("visioni.json", b"[1]"), ("mycinema.db", b"db"), ("profili/due/visti.json", b"[2]")):
            Path(p, nome).parent.mkdir(parents=True, exist_ok=True)
            Path(p, nome).write_bytes(testo)

    def _tutto(self, p):
        return {str(f.relative_to(p)).replace(os.sep, "/"): f.read_bytes() for f in Path(p).rglob("*") if f.is_file()}

    def test_dalla_beta_37_senza_riscaricare(self):
        with tempfile.TemporaryDirectory() as p:
            self._vecchia(p)
            prima = self._tutto(p)
            self.assertEqual(cache_layout.riunisci(p), ["anteprime", "locandine"])
            self.assertEqual(self._tutto(p), {("cache/" + k if k.startswith(("locandine", "anteprime")) else k): v for k, v in prima.items()})
            self.assertEqual(cache_layout.cartella(p, "locandine"), os.path.join(p, "cache", "locandine"))
            self.assertEqual(cache_layout.riunisci(p), [])
            self.assertEqual(cache_layout.riporta(p), ["anteprime", "locandine"])   # going back: beta 37 finds everything
            self.assertEqual(self._tutto(p), prima)

    def test_file_in_uso_si_riprova(self):
        with tempfile.TemporaryDirectory() as p:
            self._vecchia(p)
            prima = self._tutto(p)
            with patch.object(cache_layout.os, "rename", side_effect=PermissionError("in use")):
                self.assertEqual(cache_layout.riunisci(p), [])
                self.assertEqual(cache_layout.riporta(p), [])
            self.assertEqual(self._tutto(p), prima)
            self.assertEqual(cache_layout.cartella(p, "anteprime"), os.path.join(p, "anteprime"))
            self.assertEqual(len(cache_layout.riunisci(p)), 2)

    def test_tornando_alla_nuova_dopo_un_ripiego(self):
        """An older version started without the old folders: it made some again. Nothing good is lost, nothing is overwritten, a stop is no harm."""
        with tempfile.TemporaryDirectory() as p:
            self._vecchia(p)
            cache_layout.riunisci(p)
            Path(p, "cache", "locandine", "rotta.jpg").write_bytes(b"")
            for nome, testo in (("a.jpg", b"altra"), ("b.jpg", b"b"), ("rotta.jpg", b"buona"), ("c.jpg.part", b"meta")):
                Path(p, "locandine").mkdir(exist_ok=True)
                Path(p, "locandine", nome).write_bytes(testo)
            for nome in ("x1", "x2", "x3.lavoro"):
                Path(p, "anteprime", nome).mkdir(parents=True)
                Path(p, "anteprime", nome, "indice.json" if nome != "x3.lavoro" else "0.jpg").write_bytes(b"{2}")
            self.assertEqual(len(cache_layout.riunisci(p)), 2)
            self.assertEqual(cache_layout.cartella(p, "locandine"), os.path.join(p, "cache", "locandine"))   # already usable
            fermo = threading.Event()
            fermo.set()
            self.assertEqual(cache_layout.unisci_arrivi(p, fermo), 0)
            self.assertEqual(cache_layout.unisci_arrivi(p), 3)
            dopo = {k: v for k, v in self._tutto(p).items() if k.startswith("cache/")}
            self.assertEqual(dopo, {"cache/locandine/a.jpg": b"a", "cache/locandine/b.jpg": b"b", "cache/locandine/rotta.jpg": b"buona",
                                    "cache/anteprime/x1/indice.json": b"{}", "cache/anteprime/x1/0.jpg": b"0", "cache/anteprime/x2/indice.json": b"{2}"})
            self.assertEqual(sorted(os.listdir(Path(p, "cache"))), ["anteprime", "locandine"])

    @unittest.skipIf(os.name == "nt", "needs a link without privileges")
    def test_un_collegamento_non_si_segue(self):
        with tempfile.TemporaryDirectory() as p, tempfile.TemporaryDirectory() as altrove:
            Path(altrove, "a.jpg").write_bytes(b"a")
            os.symlink(altrove, os.path.join(p, "locandine"))
            self.assertEqual(cache_layout.riunisci(p), [])
            self.assertEqual(os.listdir(altrove), ["a.jpg"])


if __name__ == "__main__":
    unittest.main()
