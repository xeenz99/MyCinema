"""Trasferimenti sintetici. Nessun telefono, file personale o programma ADB."""

import unittest
from unittest.mock import patch

from core import sincronizza


class ProveRipresaAndroid(unittest.TestCase):
    def setUp(self):
        self.remoti = {"esterno.part": 4, "prova.bin.part": 7}
        self.comandi = []
        self.registro = set()
        self.conferma = True

        def sostituisci(modulo, nome, **opzioni):
            modifica = patch.object(modulo, nome, **opzioni)
            self.addCleanup(modifica.stop)
            return modifica.start()

        sostituisci(sincronizza, "elenco_locale", return_value={"prova.bin": (8, "sorgente")})
        sostituisci(sincronizza, "elenco_remoto", return_value=self.remoti)
        sostituisci(sincronizza, "copiati_prima", return_value=self.registro)
        sostituisci(sincronizza, "_salva_copiati")
        sostituisci(sincronizza, "_limite", return_value=None)
        sostituisci(sincronizza.android, "id_stabile", return_value="simulato")
        sostituisci(sincronizza.android, "shell", side_effect=self.comando)
        self.dimensione = sostituisci(sincronizza, "_dimensione_remota", return_value=8)
        self.copia = sostituisci(sincronizza, "_push")

    def comando(self, comando, *args, **kwargs):
        self.comandi.append(comando)
        if comando.startswith("mv ") and self.conferma:
            self.remoti["prova.bin"] = 8
            return "completato"
        return ""

    def avvia(self):
        return sincronizza.sincronizza("simulato", "pc", "/prova", log=lambda *_: None,
                                      controlla_altrove=False, controlla_spazio=False, specchio=True)

    def test_interruzione_e_ripresa_senza_duplicati(self):
        self.copia.side_effect = [OSError("Cavo scollegato"), None]
        self.assertEqual(self.avvia()["copiati"], 0)
        self.assertFalse(self.registro)
        primo = self.copia.call_args.args[2]
        self.assertRegex(primo, r"^/prova/\.mycinema-[0-9a-f]{32}\.part$")
        self.assertEqual([c for c in self.comandi if c.startswith("rm ")], [f"rm -f '{primo}'"])
        self.assertEqual(self.avvia()["byte"], 8)
        self.assertNotEqual(primo, self.copia.call_args.args[2])
        self.assertEqual(self.avvia()["copiati"], 0)
        self.assertEqual(self.copia.call_count, 2)
        self.assertEqual(self.registro, {"prova.bin"})
        for comando in self.comandi:
            self.assertNotIn("esterno.part", comando)
            self.assertNotIn("prova.bin.part", comando)

    def test_copia_corta_non_sostituisce_il_file(self):
        self.dimensione.return_value = 7
        self.assertEqual(self.avvia()["copiati"], 0)
        self.assertFalse(any(c.startswith("mv ") for c in self.comandi))
        self.assertFalse(self.registro)

    def test_senza_conferma_non_registra_il_successo(self):
        self.conferma = False
        self.assertEqual(self.avvia()["copiati_rel"], [])
        self.assertFalse(self.registro)


if __name__ == "__main__":
    unittest.main()
