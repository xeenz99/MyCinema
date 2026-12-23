"""Il file delle licenze nell'installer: completo, o la costruzione si ferma."""
import re
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE / "strumenti"))
import raccogli_licenze as rl  # noqa: E402


class Dist:
    def __init__(self, nome, requires=(), **campi):
        self.version, self.requires, self.files = "1.0", list(requires), []
        self.metadata = type("M", (), {"get": lambda s, k, d=None: campi.get(k, d), "get_all": lambda s, k: campi.get(k),
                                       "__getitem__": lambda s, k: nome})()


class ProveLicenze(unittest.TestCase):
    def _componi(self, dists):
        with patch.object(rl.metadata, "distribution", side_effect=lambda n: dists[rl._chiave(n)]), \
                patch.object(rl.Path, "read_text", return_value="a>=1\n"):
            return rl.componi()

    def test_comprende_le_dipendenze_indirette_ed_esclude_quelle_facoltative(self):
        testo = self._componi({"a": Dist("a", ["B_b>=2", "c; extra == 'x'", "d; python_version < '3'"], License="MIT"),
                               "b-b": Dist("B_b", ["a"], Classifier=["License :: OSI Approved :: BSD License"])})
        self.assertIn("a 1.0\nLicenza / License: MIT", testo)
        self.assertIn("B_b 1.0\nLicenza / License: BSD License", testo)

    def test_si_ferma_se_una_licenza_manca(self):
        with self.assertRaisesRegex(SystemExit, "b 1.0"):
            self._componi({"a": Dist("a", ["b"], License="MIT"), "b": Dist("b")})

    def test_l_installer_lo_costruisce_e_lo_include(self):
        costruiscono = 0
        for f in (RADICE / ".github" / "workflows").glob("*.yml"):   # ogni flusso che costruisce l'installer
            testo = f.read_text(encoding="utf-8")
            if re.search(r"ISCC\.exe.*|MyCinema\.iss", testo) and "ISCC" in testo:
                costruiscono += 1
                self.assertIn("raccogli_licenze.py dist", testo, f.name)
                self.assertLess(testo.index("raccogli_licenze.py dist"), testo.index("ISCC"), f.name)
        self.assertGreaterEqual(costruiscono, 2)
        self.assertIn("raccogli_licenze.py dist", (RADICE / "crea_installer.bat").read_text(encoding="utf-8"))
        self.assertIn(r'Source: "..\dist\LICENZE_TERZE_PARTI.txt"', (RADICE / "installer" / "MyCinema.iss").read_text(encoding="utf-8-sig"))


if __name__ == "__main__":
    unittest.main()
