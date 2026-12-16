"""Prove osservabili del coordinatore con dipendenze esterne simulate."""
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from core import coordinatore


class ProveCoordinatore(unittest.TestCase):
    def setUp(self):
        coordinatore._segnalati.clear()

    def test_limite_telefono_dipende_dalla_riproduzione(self):
        self.assertIsNone(coordinatore.limite_telefono(SimpleNamespace(guardando=False)))
        self.assertEqual(coordinatore.limite_telefono(SimpleNamespace(guardando=True)),
                         coordinatore.VELOCITA_TELEFONO)

    def test_basso_regime_legge_preferenza(self):
        with patch("core.impostazioni.carica", return_value={"mentre_guardi": "basso"}):
            self.assertTrue(coordinatore.basso_regime())
        with patch("core.impostazioni.carica", return_value={"mentre_guardi": "pausa"}):
            self.assertFalse(coordinatore.basso_regime())

    def test_lavoro_pesante_in_corso_viene_segnalato(self):
        prefisso = coordinatore.PESANTI[0] if isinstance(coordinatore.PESANTI, tuple) else coordinatore.PESANTI
        testo = prefisso + " prova"
        with patch("core.attivita.adesso", return_value=([{"testo": testo, "inizio": 99}], [])), \
             patch("time.time", return_value=100):
            self.assertEqual(coordinatore.lavori_pesanti(), [testo])

    def test_lavoro_pesante_vecchio_non_blocca_altri(self):
        prefisso = coordinatore.PESANTI[0] if isinstance(coordinatore.PESANTI, tuple) else coordinatore.PESANTI
        testo = prefisso + " bloccato"
        with patch("core.attivita.adesso", return_value=([{"testo": testo, "inizio": 1}], [])), \
             patch("time.time", return_value=coordinatore.BLOCCATO_DOPO_S + 10):
            self.assertEqual(coordinatore.lavori_pesanti(), [])

    def test_occupato_rispetta_pausa_durante_visione(self):
        app = SimpleNamespace(guardando=True, gioco=False, pagine={})
        with patch("core.impostazioni.carica", return_value={"mentre_guardi": "pausa"}):
            self.assertEqual(coordinatore.occupato(app), "stai guardando qualcosa")

    def test_occupato_rispetta_gioco_a_schermo_intero(self):
        app = SimpleNamespace(guardando=False, gioco=True, pagine={})
        self.assertEqual(coordinatore.occupato(app), "c'è un gioco a schermo intero")

    def test_occupato_ignora_il_lavoro_richiesto(self):
        app = SimpleNamespace(guardando=False, gioco=False, pagine={})
        with patch("core.attivita.adesso", return_value=([{"testo": "Raccolta in corso", "inizio": 10}], [])), \
             patch("core.raccolta.in_corso", return_value=False):
            self.assertEqual(coordinatore.occupato(app, ignora="Raccolta"), "")

    def test_occupato_rileva_copia_telefono(self):
        pagina = SimpleNamespace(in_corso=True)
        app = SimpleNamespace(guardando=False, gioco=False, pagine={"sincronizza": pagina})
        with patch("core.attivita.adesso", return_value=([], [])), \
             patch("core.raccolta.in_corso", return_value=False):
            self.assertEqual(coordinatore.occupato(app), "copia sul telefono in corso")

    def test_assente_ripiega_su_false_se_diagnostica_fallisce(self):
        with patch("core.streaming.secondi_inattivo", side_effect=OSError("non disponibile")):
            self.assertFalse(coordinatore.assente(5))

    def test_assente_confronta_minuti_con_secondi(self):
        with patch("core.streaming.secondi_inattivo", return_value=301):
            self.assertTrue(coordinatore.assente(5))
        with patch("core.streaming.secondi_inattivo", return_value=299):
            self.assertFalse(coordinatore.assente(5))


if __name__ == "__main__":
    unittest.main()
