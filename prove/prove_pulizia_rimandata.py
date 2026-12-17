"""Mentre guardi la pulizia automatica aspetta: niente riletture di Jellyfin a ogni episodio."""
import ast
import logging
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))


def funzione(nome):
    """La funzione vera da ui/pagine_media.py, senza importare la grafica (vuole Tk)."""
    albero = ast.parse((RADICE / "ui" / "pagine_media.py").read_text(encoding="utf-8"))
    nodo = next(n for n in albero.body if isinstance(n, ast.FunctionDef) and n.name == nome)
    return nodo


class ProvePuliziaRimandata(unittest.TestCase):
    def setUp(self):
        self.pulizia = MagicMock()
        self.pulizia.da_cancellare_in_automatico.return_value = []
        self.pulizia.residui_serie_finite.return_value = []
        import core
        from core import identificazioni
        import core.pulizia_visti
        self.enterContext(patch.dict(sys.modules, {"core.pulizia_visti": self.pulizia}))
        self.enterContext(patch.object(core, "pulizia_visti", self.pulizia))
        self.enterContext(patch.object(identificazioni, "spostamento_in_corso", return_value=None))
        self.enterContext(patch.object(identificazioni, "percorsi_protetti", return_value=set()))
        spazio = {"impostazioni": SimpleNamespace(carica=lambda: {"auto_cancella": True}),
                  "logging": logging, "cartella_media": lambda: "F:/Film"}
        attive = [funzione("cancella_in_automatico"), funzione("_cancella_in_automatico")]
        exec(compile(ast.Module(body=attive, type_ignores=[]), "pagine_media", "exec"), spazio)
        self.f = spazio["cancella_in_automatico"]

    def test_mentre_guardi_aspetta(self):
        app = SimpleNamespace(guardando=True)
        self.f(app)
        self.assertTrue(app._pulizia_in_attesa)
        self.pulizia.da_cancellare_in_automatico.assert_not_called()

    def test_quando_hai_finito_cancella(self):
        app = SimpleNamespace(guardando=False, _pulizia_in_attesa=True)
        self.f(app)
        self.assertFalse(app._pulizia_in_attesa)
        self.pulizia.da_cancellare_in_automatico.assert_called_once()

    def test_anche_mentre_giochi_aspetta(self):
        app = SimpleNamespace(guardando=False, gioco=True)
        self.f(app)
        self.assertTrue(app._pulizia_in_attesa)
        self.pulizia.da_cancellare_in_automatico.assert_not_called()

    def test_il_guardiano_la_fa_partire(self):
        sorgente = (RADICE / "ui" / "pagine_media.py").read_text(encoding="utf-8")
        self.assertIn('if not modo and getattr(app, "_pulizia_in_attesa", False) and not stop.is_set():', sorgente)


if __name__ == "__main__":
    unittest.main()
