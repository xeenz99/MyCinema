"""Formato versione e confronto con la funzione usata dall'aggiornatore."""
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from core import aggiornamenti
from core.versione import REPO, VERSIONE


class ProveVersione(unittest.TestCase):
    def test_versione_corrente_rispetta_formato_semver_supportato(self):
        self.assertIsNotNone(aggiornamenti.numero(VERSIONE))

    def test_repository_ha_formato_owner_nome(self):
        self.assertRegex(REPO, r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")

    def test_beta_precede_stabile_e_progressione_beta(self):
        self.assertLess(aggiornamenti.numero("8.9.0-beta.1"), aggiornamenti.numero("8.9.0-beta.2"))
        self.assertLess(aggiornamenti.numero("8.9.0-beta.2"), aggiornamenti.numero("8.9.0"))
        self.assertLess(aggiornamenti.numero("8.9.0"), aggiornamenti.numero("8.9.1"))

    def test_prefisso_v_e_maiucsole_non_alterano_confronto(self):
        self.assertEqual(aggiornamenti.numero("v8.9.0-beta.3"), aggiornamenti.numero("8.9.0-beta.3"))
        self.assertEqual(aggiornamenti.numero("8.9.0-BETA.3"), aggiornamenti.numero("8.9.0-beta.3"))

    def test_versioni_malformate_non_hanno_chiave(self):
        for valore in ("", "8.9", "8.9.0-rc.1", "8.9.0-beta", "otto.9.0"):
            with self.subTest(valore=valore):
                self.assertIsNone(aggiornamenti.numero(valore))


if __name__ == "__main__":
    unittest.main()
