"""Mentre guardi la pulizia automatica aspetta: niente riletture di Jellyfin a ogni episodio."""
import ast
import contextlib
import logging
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))
from prove.difetti_noti import difetto_noto  # noqa: E402


def funzione(nome):
    """La funzione vera da core/compiti.py, senza importare la grafica (vuole Tk)."""
    albero = ast.parse((RADICE / "core" / "compiti.py").read_text(encoding="utf-8"))
    nodo = next(n for n in albero.body if isinstance(n, ast.FunctionDef) and n.name == nome)
    return nodo


class ProvePuliziaRimandata(unittest.TestCase):
    def setUp(self):
        self.pulizia = MagicMock()
        self.pulizia.da_cancellare_in_automatico.return_value = []
        self.pulizia.residui_serie_finite.return_value = []
        import core
        from core import identificazioni, backup
        self.enterContext(patch.object(backup, "indipendenza_fisica", return_value=True))
        import core.pulizia_visti
        self.enterContext(patch.dict(sys.modules, {"core.pulizia_visti": self.pulizia}))
        self.enterContext(patch.object(core, "pulizia_visti", self.pulizia))
        self.enterContext(patch.object(identificazioni, "spostamento_in_corso", return_value=None))
        self.enterContext(patch.object(identificazioni, "percorsi_protetti", return_value=set()))
        self.preferenze = {"auto_cancella": True, "cancella_finiti": "domani"}
        spazio = {"impostazioni": SimpleNamespace(carica=lambda: dict(self.preferenze)),
                  "logging": logging, "cartella_media": lambda: "F:/Film"}
        attive = [funzione("cancella_in_automatico"), funzione("_cancella_in_automatico")]
        exec(compile(ast.Module(body=attive, type_ignores=[]), "compiti", "exec"), spazio)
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
        self.f(app)
        self.pulizia.da_cancellare_in_automatico.assert_called_once()


    def test_f25_01_guardiano_riprende_senza_nuovo_titolo(self):
        # Execute the real nested guardian branch, not merely a source string.
        import threading
        from core import streaming
        ramo, = [n for n in ast.walk(funzione("avvia_guardiano_streaming"))
                 if isinstance(n, ast.If) and "_pulizia_in_attesa" in ast.unparse(n.test)]
        stop = threading.Event()
        app = SimpleNamespace(guardando=True, after=MagicMock())
        film = {"percorso": "F:/Film/Film fixture.mkv", "titolo": "Film fixture"}
        self.preferenze["cancella_finiti"] = "subito"
        self.pulizia.da_cancellare_in_automatico.return_value = [film]
        self.pulizia.cancella.return_value = (1, [])
        self.f(app)
        self.assertTrue(app._pulizia_in_attesa)
        ciclo = compile(ast.Module(body=[ramo], type_ignores=[]), "guardiano", "exec")
        contesto = {"app": app, "modo": "guarda", "stop": stop, "logging": logging,
                    "cancella_in_automatico": self.f}
        with patch.object(streaming, "aggiorna_librerie") as aggiorna:
            exec(ciclo, contesto)
            self.pulizia.cancella.assert_not_called()
            app.guardando = False
            contesto["modo"] = None
            stop.set()
            exec(ciclo, contesto)
            self.pulizia.cancella.assert_not_called()
            stop.clear()
            exec(ciclo, contesto)
            self.assertFalse(app._pulizia_in_attesa)
            self.pulizia.cancella.assert_called_once()
            self.assertEqual(self.pulizia.cancella.call_args.args[0], [film])
            aggiorna.assert_called_once_with([(film["percorso"], "Deleted")])
            exec(ciclo, contesto)
            self.pulizia.cancella.assert_called_once()

    @difetto_noto("CK27.09")
    def test_f25_01_preferenza_web_rivalutazione_senza_nuova_visione(self):
        # Exercise the actual settings action in isolation. Detect whether
        # changing the setting alone arms the existing guardian retry.
        sorgente = ast.parse((RADICE / "core" / "ui_web_pagine.py").read_text(encoding="utf-8"))
        classe = next(n for n in sorgente.body if isinstance(n, ast.ClassDef) and n.name == "Pagine")
        metodo = next(n for n in classe.body if isinstance(n, ast.FunctionDef) and n.name == "a_imposta")
        imposta = MagicMock(side_effect=lambda k, v: self.preferenze.update({k: v}))
        spazio = {"impostazioni": SimpleNamespace(imposta=imposta, carica=lambda: dict(self.preferenze))}
        exec(compile(ast.Module(body=[metodo], type_ignores=[]), "impostazioni_web", "exec"), spazio)
        app = SimpleNamespace(guardando=False, after=MagicMock(), _pulizia_in_attesa=False)
        pagina = SimpleNamespace(app=app)
        film = {"percorso": "F:/Film/Film fixture.mkv", "titolo": "Film fixture"}
        self.pulizia.da_cancellare_in_automatico.side_effect = (
            lambda cartella, avanti, subito=False: [film] if subito else [])
        self.pulizia.cancella.return_value = (1, [])
        self.f(app)
        self.pulizia.cancella.assert_not_called()
        self.assertEqual(spazio["a_imposta"](pagina, {"chiave": "cancella_finiti", "valore": "subito"}),
                         {"ok": True})
        imposta.assert_called_once_with("cancella_finiti", "subito")
        self.assertEqual(self.preferenze["cancella_finiti"], "subito")
        # Give the real guardian a free-PC cycle, without a new watched title.
        from core import streaming
        import threading
        ramo, = [n for n in ast.walk(funzione("avvia_guardiano_streaming"))
                 if isinstance(n, ast.If) and "_pulizia_in_attesa" in ast.unparse(n.test)]
        ciclo = compile(ast.Module(body=[ramo], type_ignores=[]), "guardiano", "exec")
        pending = app._pulizia_in_attesa
        with patch.object(streaming, "aggiorna_librerie"):
            exec(ciclo, {"app": app, "modo": None, "stop": threading.Event(),
                         "logging": logging, "cancella_in_automatico": self.f})
        self.assertTrue(self.pulizia.cancella.called, f"not reconsidered: pending={pending}, scheduled={app.after.called}")
        self.pulizia.cancella.assert_called_once()
        self.assertEqual(self.pulizia.cancella.call_args.args[0], [film])

    def test_f25_01_guardiano_dopo_trasferimenti(self):
        # A guardian cycle is driven by transfer completion, not a new title.
        import threading
        from core import coordinatore, streaming
        ramo, = [n for n in ast.walk(funzione("avvia_guardiano_streaming"))
                 if isinstance(n, ast.If) and "_pulizia_in_attesa" in ast.unparse(n.test)]
        ciclo = compile(ast.Module(body=[ramo], type_ignores=[]), "guardiano", "exec")
        film = {"percorso": "F:/Film/Film fixture.mkv", "titolo": "Film fixture"}
        self.preferenze["cancella_finiti"] = "subito"
        for lavoro in ("Raccolta: fixture", "Telefono: fixture"):
            with self.subTest(lavoro=lavoro):
                self.pulizia.reset_mock()
                self.pulizia.da_cancellare_in_automatico.return_value = [film]
                self.pulizia.cancella.return_value = (1, [])
                tel = SimpleNamespace(in_corso=False)
                app = SimpleNamespace(guardando=True, after=MagicMock(),
                                      sincronia=tel)
                self.f(app)
                self.assertTrue(app._pulizia_in_attesa)
                app.guardando = False
                contesto = {"app": app, "modo": None, "stop": threading.Event(),
                            "logging": logging, "cancella_in_automatico": self.f}
                with patch.object(streaming, "aggiorna_librerie") as aggiorna:
                    with coordinatore.lavoro(lavoro, app=app):
                        tel.in_corso = lavoro.startswith("Telefono")
                        exec(ciclo, contesto)
                        durante = self.pulizia.cancella.call_count
                        pending = getattr(app, "_pulizia_in_attesa", False)
                    tel.in_corso = False
                    exec(ciclo, contesto)
                    dopo = self.pulizia.cancella.call_count
                    exec(ciclo, contesto)
                    self.assertLessEqual(self.pulizia.cancella.call_count, 1)
                    self.assertEqual(aggiorna.call_count, self.pulizia.cancella.call_count)
                    self.assertEqual(self.pulizia.cancella.call_args.args[0], [film])
                    # Exactly one removal, during the transfer or right after it: never lost and never repeated.
                    self.assertEqual((dopo, durante + (0 if durante else int(pending))), (1, 1))

    @difetto_noto("CK27.10")
    def test_pulizia_saltata_perche_occupata_si_riprova_da_sola(self):
        from core import identificazioni, rinomina_identificazione
        occupato = MagicMock()
        occupato.acquire.return_value = False
        casi = {"archive": (SimpleNamespace(guardando=False, archivio_media=SimpleNamespace(in_corso=True)), None),
                "identification": (SimpleNamespace(guardando=False), patch.object(rinomina_identificazione, "BLOCCO", occupato)),
                "move": (SimpleNamespace(guardando=False, after=MagicMock()),
                         patch.object(identificazioni, "spostamento_in_corso", return_value={"fixture": True}))}
        for app, condizione in casi.values():
            with condizione or contextlib.nullcontext():
                self.f(app)
        self.pulizia.cancella.assert_not_called()
        self.assertEqual([n for n, (app, _) in casi.items() if not getattr(app, "_pulizia_in_attesa", False)], [])

    def test_f25_01_disabilitazione_prima_del_giro_guardiano(self):
        import threading
        from core import streaming
        ramo, = [n for n in ast.walk(funzione("avvia_guardiano_streaming"))
                 if isinstance(n, ast.If) and "_pulizia_in_attesa" in ast.unparse(n.test)]
        ciclo = compile(ast.Module(body=[ramo], type_ignores=[]), "guardiano", "exec")
        app = SimpleNamespace(guardando=True, after=MagicMock())
        self.f(app)
        self.assertTrue(app._pulizia_in_attesa)
        self.preferenze["auto_cancella"] = False
        app.guardando = False
        with patch.object(streaming, "aggiorna_librerie") as aggiorna:
            contesto = {"app": app, "modo": None, "stop": threading.Event(),
                        "logging": logging, "cancella_in_automatico": self.f}
            exec(ciclo, contesto)
            exec(ciclo, contesto)
            self.pulizia.da_cancellare_in_automatico.assert_not_called()
            self.pulizia.cancella.assert_not_called()
            aggiorna.assert_not_called()
            app.after.assert_not_called()

    def test_il_guardiano_la_fa_partire(self):
        sorgente = (RADICE / "core" / "compiti.py").read_text(encoding="utf-8")
        self.assertIn('if not modo and getattr(app, "_pulizia_in_attesa", False) and not stop.is_set():', sorgente)


if __name__ == "__main__":
    unittest.main()
