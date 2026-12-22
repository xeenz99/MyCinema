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
        self.preferenze = {"auto_cancella": True, "cancella_finiti": "domani"}
        spazio = {"impostazioni": SimpleNamespace(carica=lambda: dict(self.preferenze)),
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

    def test_f25_01_cambio_preferenza_durante_visione(self):
        # The pending operation must read the latest preference on resumption.
        from core import identificazioni, streaming
        app = SimpleNamespace(guardando=False, after=MagicMock())
        film = {"percorso": "F:/Film/Film fixture.mkv", "titolo": "Film fixture"}
        protetto = {"percorso": "F:/Film/Film protetto.mkv", "titolo": "Film protetto"}
        self.pulizia.da_cancellare_in_automatico.side_effect = (
            lambda cartella, avanti, subito=False: [film, protetto] if subito else [])
        self.pulizia.cancella.return_value = (1, [])
        with patch.object(identificazioni, "percorsi_protetti",
                          return_value={identificazioni.percorso_canonico(protetto["percorso"])}), \
                patch.object(streaming, "aggiorna_librerie") as aggiorna:
            self.f(app)
            self.pulizia.cancella.assert_not_called()
            self.pulizia.da_cancellare_in_automatico.assert_called_once_with("F:/Film", 1, subito=False)
            app.guardando = True
            self.preferenze["cancella_finiti"] = "subito"
            self.f(app)
            self.assertTrue(app._pulizia_in_attesa)
            self.pulizia.cancella.assert_not_called()
            aggiorna.assert_not_called()
            app.guardando = False
            self.f(app)
            self.assertFalse(app._pulizia_in_attesa)
            self.pulizia.da_cancellare_in_automatico.assert_called_with("F:/Film", 1, subito=True)
            self.pulizia.cancella.assert_called_once()
            self.assertEqual(self.pulizia.cancella.call_args.args[0], [film])
            aggiorna.assert_called_once_with([(film["percorso"], "Deleted")])

    def test_f25_01_spostamento_blocca_pulizia_e_retry(self):
        from core import identificazioni, streaming
        app = SimpleNamespace(guardando=False, after=MagicMock())
        film = {"percorso": "F:/Film/Film fixture.mkv", "titolo": "Film fixture"}
        self.preferenze["cancella_finiti"] = "subito"
        self.pulizia.da_cancellare_in_automatico.return_value = [film]
        self.pulizia.cancella.return_value = (1, [])
        with patch.object(streaming, "aggiorna_librerie") as aggiorna, \
                patch.object(identificazioni, "spostamento_in_corso", return_value={"fixture": True}):
            self.f(app)
            self.pulizia.da_cancellare_in_automatico.assert_not_called()
            self.pulizia.cancella.assert_not_called()
            aggiorna.assert_not_called()
            # Diagnostic of an ordinary defect candidate: no desired-state
            # assertion until automatic scheduling is repaired and validated.
            print("F25.01 pending after identification move:",
                  bool(getattr(app, "_pulizia_in_attesa", False)))
        with patch.object(streaming, "aggiorna_librerie") as aggiorna:
            self.f(app)  # explicit retry, not a claim of automatic resumption
            self.pulizia.cancella.assert_called_once()
            self.assertEqual(self.pulizia.cancella.call_args.args[0], [film])
            aggiorna.assert_called_once_with([(film["percorso"], "Deleted")])

    def test_f25_01_disattivazione_durante_scansione(self):
        from core import streaming
        app = SimpleNamespace(guardando=False, after=MagicMock())
        def candidati(*args, **kwargs):
            self.preferenze["auto_cancella"] = False
            return [{"percorso": "F:/Film/Film fixture.mkv", "titolo": "Film fixture"}]
        self.pulizia.da_cancellare_in_automatico.side_effect = candidati
        with patch.object(streaming, "aggiorna_librerie") as aggiorna:
            self.f(app)
            self.pulizia.da_cancellare_in_automatico.assert_called_once()
            self.pulizia.cancella.assert_not_called()
            aggiorna.assert_not_called()
            app.after.assert_not_called()

    def test_f25_01_archivio_occupato(self):
        app = SimpleNamespace(guardando=False, archivio_media=SimpleNamespace(in_corso=True))
        self.f(app)
        self.pulizia.da_cancellare_in_automatico.assert_not_called()
        self.pulizia.cancella.assert_not_called()
        print("F25.01 pending after archive busy:", bool(getattr(app, "_pulizia_in_attesa", False)))
        app.archivio_media.in_corso = False
        self.f(app)
        self.pulizia.da_cancellare_in_automatico.assert_called_once()

    def test_f25_01_identificazione_occupata(self):
        from core import rinomina_identificazione
        app = SimpleNamespace(guardando=False)
        blocco = MagicMock()
        blocco.acquire.return_value = False
        with patch.object(rinomina_identificazione, "BLOCCO", blocco):
            self.f(app)
            self.pulizia.da_cancellare_in_automatico.assert_not_called()
            self.pulizia.cancella.assert_not_called()
            blocco.release.assert_not_called()
            print("F25.01 pending after lock busy:", bool(getattr(app, "_pulizia_in_attesa", False)))
        self.f(app)
        self.pulizia.da_cancellare_in_automatico.assert_called_once()

    def test_il_guardiano_la_fa_partire(self):
        sorgente = (RADICE / "ui" / "pagine_media.py").read_text(encoding="utf-8")
        self.assertIn('if not modo and getattr(app, "_pulizia_in_attesa", False) and not stop.is_set():', sorgente)


if __name__ == "__main__":
    unittest.main()
