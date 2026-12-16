"""Comandi della finestra del player senza aprire finestre reali."""

import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.cornice_web import ApiFinestra


class ProveCornice(unittest.TestCase):
    def setUp(self):
        self.api = ApiFinestra()

    def test_senza_finestra(self):
        self.assertFalse(self.api.integrata())
        self.assertFalse(self.api.schermo_intero(True))
        self.assertFalse(self.api.ingrandisci())
        self.api.trascina()
        self.api.chiudi()

    def test_schermo_intero_rilegge_lo_stato_dopo_ogni_comando(self):
        cornice = self.api._cornice = Mock(_pieno=None)

        def cambia(attivo):
            cornice._pieno = (0, 0) if attivo else None

        cornice.schermo_intero.side_effect = cambia
        self.api._ui = Mock(side_effect=lambda lavoro: lavoro())
        for attivo in (True, False, True, False):
            self.assertEqual(self.api.schermo_intero(attivo), attivo)
        self.assertEqual(self.api._ui.call_count, 4)
        # Se la finestra ignora il comando, la pagina deve conoscere lo stato reale.
        cornice.schermo_intero.side_effect = None
        self.assertFalse(self.api.schermo_intero(True))

    def test_trascinamento_conserva_il_punto_iniziale(self):
        coda = []
        self.api._ui = coda.append
        cornice = self.api._cornice = Mock()
        cornice._punto.return_value = 123
        self.api.trascina()
        cornice._punto.return_value = 456
        cornice.trascina.assert_not_called()
        coda.pop()()
        cornice.trascina.assert_called_once_with(punto=123)

    def test_bordo_superiore_bloccato_solo_se_ingrandita(self):
        cornice = self.api._cornice = Mock()
        cornice.ingrandita.side_effect = [True, False]
        cornice._punto.return_value = 72
        self.api.bordo_alto()
        cornice.trascina.assert_not_called()
        self.api.bordo_alto()
        cornice.trascina.assert_called_once_with(bordo_alto=True, punto=72)


if __name__ == "__main__":
    unittest.main()
