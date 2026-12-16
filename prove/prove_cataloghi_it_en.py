"""Prove della selezione lingua con impostazioni simulate."""

import unittest
from unittest.mock import patch

from core import generi, lingua
from prove.controlla_traduzioni import controlla


class ProveCataloghi(unittest.TestCase):
    def setUp(self):
        lingua._reset_cache()
        self.addCleanup(lingua._reset_cache)

    def test_cataloghi_coerenti(self):
        self.assertEqual(controlla(), [])

    def test_preferenza_persistita_e_generi(self):
        dati = {}

        def salva(chiave, valore):
            dati[chiave] = valore

        with (patch.object(lingua.impostazioni, "carica", return_value=dati),
              patch.object(lingua.impostazioni, "imposta", side_effect=salva),
              patch.object(lingua, "_lingua_windows", return_value="it")):
            self.assertEqual(lingua.lingua_attiva(), "it")
            self.assertEqual(generi.lista_attiva(["Drama", "Dramma"]), ["Dramma"])
            lingua.imposta_lingua("en")
            lingua._reset_cache()
            self.assertEqual(lingua.lingua_attiva(), "en")
            self.assertEqual(generi.lista_attiva(["Drama", "Dramma"]), ["Drama"])
            self.assertEqual(lingua.t("server.serie_non_trovata"),
                             lingua._carica("en")["server.serie_non_trovata"])
            lingua.imposta_lingua("auto")
            self.assertEqual(lingua.lingua_attiva(), "it")


if __name__ == "__main__":
    unittest.main()
