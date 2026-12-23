"""Comandi della finestra del player senza aprire finestre reali."""

import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import cornice_web as nativa
from core.cornice_web import ApiFinestra
from prove.difetti_noti import difetto_noto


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

    def test_finestra_affiancabile_a_meta_schermo(self):
        """24.05: the minimum width must fit half of a Full HD monitor at 150% scaling."""
        from core import ui_web
        webview = Mock()
        with patch.dict(sys.modules, {"webview": webview}):
            ui_web.finestra("http://127.0.0.1/")
        larghezza, altezza = webview.create_window.call_args.kwargs["min_size"]
        self.assertLessEqual(larghezza, 1920 / 2 / 1.5)
        self.assertGreaterEqual(larghezza, 390)   # smallest width covered by the responsive checks
        self.assertGreater(altezza, 560)          # keep the full-height control layout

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

    @difetto_noto("CK27.11")
    def test_comandi_accodati_ignorati_dopo_sostituzione_finestra(self):
        """F25.14: a command queued for a closed window must not reach any window."""
        sbagliati = []
        vecchia = Mock(_pieno=None)
        nuova = Mock(_pieno=None)
        vecchia._punto.return_value = 123
        vecchia.ingrandita.return_value = False
        for nome in ("trascina", "bordo_alto", "schermo_intero"):
            with self.subTest(comando=nome):
                self.api._cornice = vecchia
                vecchia.reset_mock()
                nuova.reset_mock()

                def consegna(lavoro):
                    self.api._cornice = nuova
                    lavoro()

                self.api._ui = consegna
                if nome == "schermo_intero":
                    self.api.schermo_intero(True)
                else:
                    getattr(self.api, nome)()
                metodo = "schermo_intero" if nome == "schermo_intero" else "trascina"
                chiamata_vecchia = getattr(vecchia, metodo).called
                chiamata_nuova = getattr(nuova, metodo).called
                if chiamata_vecchia or chiamata_nuova:
                    sbagliati.append(nome)
                # Regardless of the known stale-target defect, never dispatch twice.
                self.assertLessEqual(getattr(vecchia, metodo).call_count
                                     + getattr(nuova, metodo).call_count, 1)
        self.assertEqual(sbagliati, [])

    @unittest.skipUnless(nativa.WINDOWS, "Windows structures required")
    def test_schermo_intero_monitor_negativo_e_ripristino_posizione(self):
        """Exercise actual Cornice logic with synthetic Win32 monitor/placement data."""
        finestra = nativa.Cornice.__new__(nativa.Cornice)
        finestra.hwnd = 42
        finestra._pieno = None
        stile = nativa.WS_OVERLAPPEDWINDOW | 0x10000000
        win = Mock()
        win.MonitorFromWindow.side_effect = [11, 12]
        monitor = {11: (-1920, -180, 0, 900), 12: (0, 0, 2560, 1440)}
        restauri = []

        def posizione(hwnd, ptr):
            p = ptr._obj
            p.showCmd = nativa.SW_MAXIMIZE
            p.rcNormalPosition.left, p.rcNormalPosition.top = -1800, 50
            p.rcNormalPosition.right, p.rcNormalPosition.bottom = -800, 700
            return 1

        def info(hmon, ptr):
            r = ptr._obj.rcMonitor
            r.left, r.top, r.right, r.bottom = monitor[hmon]
            return 1

        def ripristina(hwnd, ptr):
            p = ptr._obj
            r = p.rcNormalPosition
            restauri.append((p.showCmd, r.left, r.top, r.right, r.bottom))
            return 1

        win.GetWindowPlacement.side_effect = posizione
        win.GetMonitorInfoW.side_effect = info
        win.SetWindowPlacement.side_effect = ripristina
        with patch.object(nativa, "user32", win), \
             patch.object(nativa, "_GetLong", return_value=stile), \
             patch.object(nativa, "_SetLong") as cambia, \
             patch.object(nativa, "_imposta_dwm"):
            for x, y, w, h in ((-1920, -180, 1920, 1080), (0, 0, 2560, 1440)):
                self.assertTrue(finestra.schermo_intero(True))
                win.SetWindowPos.assert_called_with(42, None, x, y, w, h, nativa.SWP_SCHERMO)
                self.assertTrue(finestra.schermo_intero(True))  # idempotent
                self.assertFalse(finestra.schermo_intero(False))
                cambia.assert_called_with(42, nativa.GWL_STYLE, stile)
                win.SetWindowPos.assert_called_with(42, None, 0, 0, 0, 0, nativa.SWP_FLAGS)
                self.assertFalse(finestra.schermo_intero(False))
        self.assertEqual(win.MonitorFromWindow.call_count, 2)
        self.assertEqual(win.SetWindowPlacement.call_count, 2)
        self.assertEqual(restauri, [(nativa.SW_MAXIMIZE, -1800, 50, -800, 700)] * 2)


if __name__ == "__main__":
    unittest.main()
