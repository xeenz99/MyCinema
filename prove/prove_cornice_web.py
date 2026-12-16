"""Prove della cornice e dell'API finestra senza creare finestre reali."""
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from core import cornice_web as cw


class ProveCorniceWeb(unittest.TestCase):
    def test_api_finestra_senza_cornice_e_comandi_sicuri(self):
        api = cw.ApiFinestra()
        self.assertFalse(api.integrata())
        self.assertFalse(api.ingrandita())
        self.assertIsNone(api.trascina())
        self.assertIsNone(api.bordo_alto())
        self.assertIsNone(api.riduci())
        self.assertIsNone(api.chiudi())

    def test_esecuzione_nel_thread_usa_callback_e_ripiega_su_eccezione(self):
        api = cw.ApiFinestra()
        self.assertEqual(api._nel_thread(lambda: 12), 12)
        api._ui = lambda fn: ("thread", fn())
        self.assertEqual(api._nel_thread(lambda: 13), ("thread", 13))
        api._ui = Mock(side_effect=RuntimeError("thread non disponibile"))
        self.assertEqual(api._nel_thread(lambda: 14), 14)

    def test_comandi_delegati_alla_cornice_mockata(self):
        api = cw.ApiFinestra()
        cornice = Mock()
        cornice.attiva = True
        cornice._punto.return_value = 123
        cornice.ingrandita.return_value = False
        api._cornice = cornice
        api._ui = lambda fn: fn()
        self.assertTrue(api.integrata())
        api.trascina()
        cornice.trascina.assert_called_once_with(punto=123)
        api.bordo_alto()
        cornice.trascina.assert_called_with(bordo_alto=True, punto=123)
        api.riduci()
        cornice.riduci.assert_called_once()
        api.chiudi()
        cornice.chiudi.assert_called_once()

    def test_ingrandisci_restituisce_stato_osservabile(self):
        api = cw.ApiFinestra()
        cornice = Mock()
        cornice.attiva = True
        cornice.ingrandita.return_value = True
        api._cornice = cornice
        self.assertTrue(api.ingrandisci())
        cornice.ingrandisci.assert_called_once()

    def test_hwnd_finestra_usa_handle_native_senza_enumerazione(self):
        w = SimpleNamespace(native=SimpleNamespace(Handle=SimpleNamespace(ToInt64=lambda: 456)))
        self.assertEqual(cw.hwnd_finestra(w, "MyCinema"), 456)

    def test_hwnd_finestra_ripiega_su_none_se_non_trova_handle(self):
        class Finestra:
            @property
            def native(self):
                raise RuntimeError("non pronta")
        with patch.object(cw, "WINDOWS", False):
            self.assertIsNone(cw.hwnd_finestra(Finestra(), "MyCinema"))

    def test_errore_inizializzazione_cornice_non_esce_dal_costruttore(self):
        # Simula il ramo Windows senza chiamare user32 né creare una finestra.
        with patch.object(cw, "WINDOWS", True), \
             patch.object(cw, "colora"), \
             patch.object(cw, "_GetLong", side_effect=OSError("API non disponibile"), create=True):
            cornice = cw.Cornice(123)
        self.assertFalse(cornice.attiva)


if __name__ == "__main__":
    unittest.main()
