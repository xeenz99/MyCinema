"""Schermo intero del player sul PC: la finestra esegue i comandi in modo asincrono (BeginInvoke) e non
restituisce valori, quindi lo stato va riletto e deve restare coerente per più cicli entra/esci."""
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.cornice_web import ApiFinestra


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


if __name__ == "__main__":
    unittest.main()
