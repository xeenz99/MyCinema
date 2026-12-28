"""Path layout for visual cache; existing files are not moved on playback."""
import os
import tempfile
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


if __name__ == "__main__":
    unittest.main()
