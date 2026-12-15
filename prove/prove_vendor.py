"""Le librerie copiate in ui_web/vendor/ devono restare identiche alla distribuzione ufficiale verificata."""
import hashlib
import os
import sys
import unittest

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENDOR = os.path.join(RADICE, "ui_web", "vendor")

# Copiato dal README di ui_web/vendor: se cambia uno, va cambiato anche l'altro.
ATTESI = {
    "hls.min.js": "7c47cd97d7a6e7b98d9623dd8ed9a6d45af4be4085e0c2001cd7175c2b4cfb07",
}


class ProveVendor(unittest.TestCase):
    def test_file_identici_alla_distribuzione_verificata(self):
        for nome, atteso in ATTESI.items():
            with open(os.path.join(VENDOR, nome), "rb") as f:
                self.assertEqual(hashlib.sha256(f.read()).hexdigest(), atteso, nome)

    def test_licenza_e_readme_presenti(self):
        with open(os.path.join(VENDOR, "LICENSE-hls.js.txt"), encoding="utf-8") as f:
            self.assertIn("Apache License, Version 2.0", f.read())
        with open(os.path.join(VENDOR, "README.md"), encoding="utf-8") as f:
            testo = f.read()
        for nome, atteso in ATTESI.items():
            self.assertIn(atteso, testo, f"lo SHA-256 di {nome} nel README non corrisponde")


if __name__ == "__main__":
    risultato = unittest.main(exit=False, verbosity=1).result
    sys.exit(0 if risultato.wasSuccessful() else 1)
