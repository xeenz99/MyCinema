"""Prove delle callback UI dopo la chiusura."""
import os
import sys
import threading
import unittest

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(QUI))

from core.ciclo_vita import programma


class WidgetFinto:
    def __init__(self, esistente=True, errore=None):
        self.esistente = esistente
        self.errore = errore
        self.callback = None
        self.chiamate = 0

    def winfo_exists(self):
        return self.esistente

    def after(self, millisecondi, callback):
        self.chiamate += 1
        if self.errore:
            raise self.errore
        self.callback = callback
        return "after-id"


class ProveCicloVita(unittest.TestCase):
    def test_non_accoda_se_app_gia_chiusa(self):
        stop = threading.Event()
        stop.set()
        widget = WidgetFinto()
        self.assertIsNone(programma(widget, stop, 10, lambda: None))
        self.assertEqual(widget.chiamate, 0)

    def test_callback_ignorata_se_app_chiusa_dopo_accodamento(self):
        stop = threading.Event()
        widget = WidgetFinto()
        chiamate = []
        self.assertEqual(programma(widget, stop, 10, lambda: chiamate.append(True)), "after-id")
        stop.set()
        widget.callback()
        self.assertEqual(chiamate, [])

    def test_callback_ignorata_se_widget_distrutto(self):
        stop = threading.Event()
        widget = WidgetFinto()
        chiamate = []
        programma(widget, stop, 10, lambda: chiamate.append(True))
        widget.esistente = False
        widget.callback()
        self.assertEqual(chiamate, [])

    def test_callback_eseguita_se_tutto_attivo(self):
        stop = threading.Event()
        widget = WidgetFinto()
        chiamate = []
        programma(widget, stop, 10, lambda: chiamate.append(True))
        widget.callback()
        self.assertEqual(chiamate, [True])

    def test_errore_di_accodamento_ignorato_solo_durante_chiusura(self):
        stop = threading.Event()
        widget = WidgetFinto(errore=RuntimeError("widget distrutto"))
        stop.set()
        self.assertIsNone(programma(widget, stop, 10, lambda: None))


if __name__ == "__main__":
    unittest.main()
