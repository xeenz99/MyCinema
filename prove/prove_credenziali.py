"""Prove dell'archivio credenziali DPAPI."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import credenziali


class ProveCredenziali(unittest.TestCase):
    def test_rifiuta_identificativi_pericolosi(self):
        for valore in ("../altro", "", "a/b", None):
            with self.subTest(valore=valore):
                with self.assertRaises(ValueError):
                    credenziali.esiste(valore)

    @unittest.skipUnless(os.name == "nt", "DPAPI è disponibile solo su Windows")
    def test_salva_e_carica_credenziali_cifrate(self):
        with tempfile.TemporaryDirectory() as cartella:
            with patch("core.android.cartella_dati", return_value=cartella):
                segreti = {"utente": "profilo-test", "password": "password-super-segreta",
                           "token": "token-super-segreto"}
                credenziali.salva("profilo-test", segreti)
                percorso = os.path.join(cartella, "credenziali", "profilo-test.dpapi")
                with open(percorso, "rb") as f:
                    archivio = f.read()
                self.assertNotIn(segreti["password"].encode(), archivio)
                self.assertNotIn(segreti["token"].encode(), archivio)
                self.assertTrue(credenziali.esiste("profilo-test"))
                self.assertEqual(credenziali.carica("profilo-test"), segreti)


if __name__ == "__main__":
    unittest.main()
