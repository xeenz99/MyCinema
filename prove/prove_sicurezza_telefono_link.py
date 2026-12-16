"""Il link mandato al telefono con ntfy non deve contenere il PIN (i canali ntfy sono leggibili da chiunque ne
conosca il nome)."""
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.ui_web_pagine import Pagine  # noqa: E402


class ProvaLinkTelefono(unittest.TestCase):
    def test_notifica_senza_pin(self):
        p = object.__new__(Pagine)
        p._indirizzi_telefono = lambda: [{"dove": "A casa", "url": "http://192.168.1.10:47672"}]
        inviati = []
        with patch("core.notifiche_tel.attive", return_value=True), \
             patch("core.notifiche_tel.invia", side_effect=lambda t, m, **k: inviati.append(t + m) or True), \
             patch("core.ui_web_pagine.impostazioni.carica", return_value={"web_pin": "918273"}):
            r = Pagine.a_telefono_link(p, {})
        self.assertTrue(r["ok"])
        self.assertEqual(len(inviati), 1)
        self.assertNotIn("918273", inviati[0])
        self.assertIn("http://192.168.1.10:47672", inviati[0])


if __name__ == "__main__":
    unittest.main()
