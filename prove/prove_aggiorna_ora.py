"""«Aggiorna ora» nella grafica nuova: dopo la chiusura dei lavori l'installer deve partire davvero."""
import sys
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import aggiornamenti, ui_web_pagine  # noqa: E402


class AppFinta:
    """Come App: dopo prima_di_aggiornare() «after» ignora i comandi (stop impostato); il vero after di Tk no."""

    def __init__(self):
        self._chiusura = threading.Event()
        self.coda = []

    def after(self, ms, f=None, *a):
        if self._chiusura.is_set():
            return None
        self.coda.append(f)

    def _after_tk(self, ms, f):
        self.coda.append(f)

    def prima_di_aggiornare(self):
        self._chiusura.set()
        return True

    def _avvia_aggiornamento(self, comando):
        aggiornamenti.programma_avvio(self, comando, self.prima_di_aggiornare, self._after_tk)

    def esegui_tutto(self):
        while self.coda:
            self.coda.pop(0)()


class ProveAggiornaOra(unittest.TestCase):
    def test_l_installer_parte_dopo_la_chiusura(self):
        app = AppFinta()
        pagine = SimpleNamespace(app=app, agg_info={"versione": "9.9.9"},
                                 _job=lambda chiave, titolo, fn: (fn(lambda *a, **k: None), {"ok": True})[1])
        with patch.object(aggiornamenti, "installa", return_value=["setup.exe", "/SILENT"]), \
             patch.object(aggiornamenti, "avvia_e_chiudi") as avvia:
            ui_web_pagine.Pagine.a_installa_aggiornamento(pagine, {})
            app.esegui_tutto()
        avvia.assert_called_once_with(["setup.exe", "/SILENT"])

    def test_lavori_non_fermati_niente_installer(self):
        app = AppFinta()
        app.prima_di_aggiornare = lambda: False
        pagine = SimpleNamespace(app=app, agg_info={"versione": "9.9.9"},
                                 _job=lambda chiave, titolo, fn: (fn(lambda *a, **k: None), {"ok": True})[1])
        with patch.object(aggiornamenti, "installa", return_value=["setup.exe"]), \
             patch.object(aggiornamenti, "avvia_e_chiudi") as avvia:
            ui_web_pagine.Pagine.a_installa_aggiornamento(pagine, {})
            app.esegui_tutto()
        avvia.assert_not_called()


if __name__ == "__main__":
    unittest.main()
