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



def _prima_di_aggiornare_vera():
    """La funzione vera di MyCinema.py (senza importare tutto il programma, che vuole Tk)."""
    import ast
    import logging
    sorgente = (Path(__file__).resolve().parent.parent / "MyCinema.py").read_text(encoding="utf-8")
    for nodo in ast.walk(ast.parse(sorgente)):
        if isinstance(nodo, ast.FunctionDef) and nodo.name == "prima_di_aggiornare":
            modulo = ast.Module(body=[nodo], type_ignores=[])
            spazio = {"logging": logging}
            exec(compile(modulo, "MyCinema.py", "exec"), spazio)
            return spazio["prima_di_aggiornare"]
    raise AssertionError("prima_di_aggiornare non trovata")


class ProveAggiornamentoAnnullato(unittest.TestCase):
    """Un lavoro che non si ferma subito non deve lasciare MyCinema «a metà»: si riprova, poi si avvisa."""

    def esegui(self, esiti, volte=3):
        esiti = iter(esiti)
        coda, lanciati, avvisi = [], [], []
        root = SimpleNamespace(after=lambda ms, cb: coda.append(cb))
        with patch.object(aggiornamenti, "avvia_e_chiudi", side_effect=lanciati.append):
            aggiornamenti.programma_avvio(root, ["setup.exe"], lambda: next(esiti),
                                          lambda ms, cb: coda.append(cb), avvisa=lambda: avvisi.append(1),
                                          tentativi=(1, volte))
            while coda:
                coda.pop(0)()
        return lanciati, avvisi

    def test_si_ferma_al_secondo_controllo_e_aggiorna(self):
        self.assertEqual(self.esegui([False, True]), ([["setup.exe"]], []))

    def test_non_si_ferma_mai_avvisa_e_non_installa(self):
        self.assertEqual(self.esegui([False] * 10), ([], [1]))


class ProveAttesaLavori(unittest.TestCase):
    def app(self, esiti):
        esiti = iter(esiti)
        return SimpleNamespace(_ferma_lavori=lambda: next(esiti), icona=None)

    def test_un_lavoro_lento_a_fermarsi_non_annulla_l_aggiornamento(self):
        f = _prima_di_aggiornare_vera()
        self.assertTrue(f(self.app([False, True])))          # il backup si ferma al secondo tentativo

    def test_lavori_che_non_si_fermano_mai_annullano(self):
        f = _prima_di_aggiornare_vera()
        self.assertFalse(f(self.app([False, False, False, False])))


if __name__ == "__main__":
    unittest.main()
