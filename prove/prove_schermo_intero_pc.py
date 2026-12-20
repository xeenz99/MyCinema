"""Schermo intero del player sul PC: la finestra esegue i comandi in modo asincrono (BeginInvoke) e non
restituisce valori, quindi lo stato va riletto e deve restare coerente per più cicli entra/esci.
Verifica inoltre che da finestra ingrandita il fullscreen azzeri l'area non-client superiore (BUG-21.10)."""
import ctypes
import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import core.cornice_web as cornice_web
from core.cornice_web import ApiFinestra, Cornice, DWMWA_BORDER_COLOR, DWMWA_COLOR_NONE, DWMWA_WINDOW_CORNER_PREFERENCE, DWMWCP_DONOTROUND, WM_NCCALCSIZE


class CorniceFinta:
    attiva = True
    _pieno = None

    def schermo_intero(self, si):
        if si and self._pieno is None:
            self._pieno = ("stile", "posto")
        elif not si:
            self._pieno = None


class ProveSchermoInteroPc(unittest.TestCase):
    def test_tre_cicli_entra_esci_stato_coerente(self):
        api = ApiFinestra()
        api._cornice = CorniceFinta()
        api._ui = lambda fn: threading.Thread(target=fn).start()   # come BeginInvoke: asincrono, niente valore
        for _ in range(3):
            self.assertTrue(api.schermo_intero(True))
            self.assertTrue(api.schermo_intero_stato())
            self.assertTrue(api.schermo_intero(True))   # due volte di fila: nessun danno
            self.assertFalse(api.schermo_intero(False))
            self.assertFalse(api.schermo_intero_stato())

    def test_senza_cornice_niente(self):
        api = ApiFinestra()
        self.assertFalse(api.schermo_intero(True))
        self.assertFalse(api.schermo_intero_stato())

    @unittest.skipUnless(cornice_web.WINDOWS, "Win32 disponibile solo su Windows")
    def test_nccalcsize_fullscreen_da_ingrandita_senza_bordo_superiore(self):
        c = Cornice.__new__(Cornice)
        c.hwnd = 100
        c._vecchia = 200
        c._pieno = (0x00CF0000, None)
        parametri = cornice_web.NCCALCSIZE_PARAMS()
        parametri.rgrc[0].top = 0
        parametri.rgrc[0].bottom = 1080
        lparam = ctypes.addressof(parametri)
        with patch.object(cornice_web.user32, "IsZoomed", return_value=1), \
             patch.object(cornice_web.user32, "CallWindowProcW", return_value=99) as chiama, \
             patch.object(cornice_web.user32, "GetSystemMetrics", return_value=4):
            self.assertEqual(c._wndproc(100, WM_NCCALCSIZE, 1, lparam), 0)
            self.assertEqual(parametri.rgrc[0].top, 0)
            chiama.assert_not_called()
            # Uscendo dallo schermo intero con finestra ancora ingrandita, resta l'offset anti-sbordo.
            c._pieno = None
            self.assertEqual(c._wndproc(100, WM_NCCALCSIZE, 1, lparam), 99)
            self.assertEqual(parametri.rgrc[0].top, 8)
            chiama.assert_called_once()

    @unittest.skipUnless(cornice_web.WINDOWS, "Win32 disponibile solo su Windows")
    def test_schermo_intero_disattiva_e_ripristina_bordo_dwm(self):
        c = Cornice.__new__(Cornice)
        c.hwnd = 100
        with patch.object(cornice_web, "_GetLong", return_value=0x01CF0000), \
             patch.object(cornice_web, "_SetLong"), \
             patch.object(cornice_web.user32, "GetWindowPlacement"), \
             patch.object(cornice_web.user32, "SetWindowPlacement"), \
             patch.object(cornice_web.user32, "MonitorFromWindow", return_value=1), \
             patch.object(cornice_web.user32, "GetMonitorInfoW"), \
             patch.object(cornice_web.user32, "SetWindowPos"), \
             patch.object(cornice_web, "_imposta_dwm") as dwm, \
             patch.object(cornice_web, "colora") as colora:
            self.assertTrue(c.schermo_intero(True))
            dwm.assert_called_once_with(100, ((DWMWA_WINDOW_CORNER_PREFERENCE, DWMWCP_DONOTROUND),
                                              (DWMWA_BORDER_COLOR, DWMWA_COLOR_NONE)))
            self.assertFalse(c.schermo_intero(False))
            colora.assert_called_once_with(100)


if __name__ == "__main__":
    unittest.main()
