"""Mentre guardi la pulizia automatica aspetta."""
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
        self.pulizia.aggiorna_da_decidere.return_value = []
        self.pulizia.annuncia.side_effect = lambda voci, subito=False: (list(voci), [])   # announced long ago
        import core
        from core import identificazioni, backup
        self.enterContext(patch.object(backup, "indipendenza_fisica", return_value=True))
        import core.pulizia_visti
        self.enterContext(patch.dict(sys.modules, {"core.pulizia_visti": self.pulizia}))
        self.enterContext(patch.object(core, "pulizia_visti", self.pulizia))
        self.enterContext(patch.object(identificazioni, "spostamento_in_corso", return_value=None))
        self.enterContext(patch.object(identificazioni, "percorsi_protetti", return_value=set()))
        self.preferenze = {"auto_cancella": True, "cancella_finiti": "domani"}
        spazio = {"cura_quarantena": lambda *_: None, "impostazioni": SimpleNamespace(carica=lambda: dict(self.preferenze)),
                  "logging": logging, "cartella_media": lambda: "F:/Film"}
        attive = [funzione("cancella_in_automatico"), funzione("_cancella_in_automatico")]
        exec(compile(ast.Module(body=attive, type_ignores=[]), "compiti", "exec"), spazio)
        self.f = spazio["cancella_in_automatico"]

    def test_prima_di_cancellare_si_dice(self):
        """Owner, 31 Dec: a warning before, with the time to keep them."""
        app = SimpleNamespace(guardando=False, after=lambda _ms, fn: fn(), notifica=MagicMock())
        voci = [{"titolo": f"Loki S01E0{n}", "percorso": f"F:/{n}.mkv", "dimensione": 1} for n in (1, 2)]
        self.pulizia.da_cancellare_in_automatico.return_value = voci
        self.pulizia.annuncia.side_effect = lambda v, subito=False: ([], list(v))
        for quando, fra in (("domani", "12 ore"), ("subito", "un'ora")):
            self.preferenze["cancella_finiti"] = quando
            self.f(app)
            titolo, testo = app.notifica.call_args.args
            self.assertEqual(titolo, "Sto per cancellarli")
            self.assertIn(fra, testo)
        self.pulizia.cancella.assert_not_called()

    def test_andati_avanti_da_soli_hanno_il_loro_avviso(self):
        self.pulizia.da_cancellare_in_automatico.return_value = []
        self.pulizia.aggiorna_da_decidere.return_value = [{"titolo": "Loki S01E05", "da_solo": ["Loki", 1, 5]}, {"titolo": "Ultron (2015)"}]
        app = SimpleNamespace(guardando=False, after=lambda _ms, fn: fn(), notifica=MagicMock())
        self.f(app)
        self.assertEqual([c.args[0] for c in app.notifica.call_args_list], ["Titoli recuperati: li cancello?", "Li hai visti davvero?"])
        self.assertIn("Loki S01E05", app.notifica.call_args_list[1].args[1])

    def test_titoli_recuperati_avviso_e_nessuna_cancellazione(self):
        app = SimpleNamespace(guardando=False, after=lambda _ms, fn: fn(), notifica=MagicMock())
        titoli = [{"titolo": f"Dark S01E0{n}"} for n in range(1, 6)]
        self.pulizia.aggiorna_da_decidere.return_value = titoli
        self.f(app)
        (titolo, testo), _ = app.notifica.call_args
        self.assertEqual(titolo, "Titoli recuperati: li cancello?")
        self.assertIn("Dark S01E03 e altri 2", testo)
        self.pulizia.cancella.assert_not_called()
        self.pulizia.aggiorna_da_decidere.return_value = []   # already asked
        self.f(app)
        app.notifica.assert_called_once()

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
        from core import identificazioni
        app = SimpleNamespace(guardando=False, after=MagicMock())
        film = {"percorso": "F:/Film/Film fixture.mkv", "titolo": "Film fixture"}
        protetto = {"percorso": "F:/Film/Film protetto.mkv", "titolo": "Film protetto"}
        self.pulizia.da_cancellare_in_automatico.side_effect = (
            lambda cartella, avanti, subito=False, da_chiedere=None: [film, protetto] if subito else [])
        self.pulizia.cancella.return_value = (1, [])
        with patch.object(identificazioni, "percorsi_protetti",
                          return_value={identificazioni.percorso_canonico(protetto["percorso"])}):
            self.f(app)
            self.pulizia.cancella.assert_not_called()
            self.pulizia.da_cancellare_in_automatico.assert_called_once_with("F:/Film", 1, subito=False, da_chiedere=[])
            app.guardando = True
            self.preferenze["cancella_finiti"] = "subito"
            self.f(app)
            self.assertTrue(app._pulizia_in_attesa)
            self.pulizia.cancella.assert_not_called()
            app.guardando = False
            self.f(app)
            self.assertFalse(app._pulizia_in_attesa)
            self.pulizia.da_cancellare_in_automatico.assert_called_with("F:/Film", 1, subito=True, da_chiedere=[])
            self.pulizia.cancella.assert_called_once()
            self.assertEqual(self.pulizia.cancella.call_args.args[0], [film])

    def test_episodi_e_titoli_finiti_ognuno_per_conto_suo(self):
        app = SimpleNamespace(guardando=False, after=MagicMock(), notifica=MagicMock())
        voci = [{"percorso": f"F:/Film/{n}.mkv", "titolo": n, "serie": s, "fonte": f} for n, s, f in (
            ("episodio", "Dark", "visto, e anche il successivo"), ("ultimo", "Dark", "serie finita"), ("film", "Film", "film visto"))]
        self.pulizia.da_cancellare_in_automatico.side_effect = lambda *_a, **_k: [dict(v) for v in voci]
        self.pulizia.cancella.return_value = (1, [])
        for dopo, finiti, attesi in ((1, "giorno", ["episodio", "ultimo", "film"]), (1, "mai", ["episodio"]), (99, "giorno", ["film"]), (99, "mai", [])):
            with self.subTest(dopo=dopo, finiti=finiti):
                self.pulizia.cancella.reset_mock()
                self.preferenze.update(auto_cancella_dopo=dopo, cancella_finiti=finiti)
                self.f(app)
                chiamate = self.pulizia.cancella.call_args_list
                self.assertEqual([v["titolo"] for c in chiamate for v in c.args[0]], attesi)

    def test_f25_01_spostamento_blocca_pulizia_e_retry(self):
        from core import identificazioni
        app = SimpleNamespace(guardando=False, after=MagicMock())
        film = {"percorso": "F:/Film/Film fixture.mkv", "titolo": "Film fixture"}
        self.preferenze["cancella_finiti"] = "subito"
        self.pulizia.da_cancellare_in_automatico.return_value = [film]
        self.pulizia.cancella.return_value = (1, [])
        with patch.object(identificazioni, "spostamento_in_corso", return_value={"fixture": True}):
            self.f(app)
            self.pulizia.da_cancellare_in_automatico.assert_not_called()
            self.pulizia.cancella.assert_not_called()
        self.f(app)  # explicit retry, not a claim of automatic resumption
        self.pulizia.cancella.assert_called_once()
        self.assertEqual(self.pulizia.cancella.call_args.args[0], [film])

    def test_f25_01_disattivazione_durante_scansione(self):
        app = SimpleNamespace(guardando=False, after=MagicMock())
        def candidati(*args, **kwargs):
            self.preferenze["auto_cancella"] = False
            return [{"percorso": "F:/Film/Film fixture.mkv", "titolo": "Film fixture"}]
        self.pulizia.da_cancellare_in_automatico.side_effect = candidati
        self.f(app)
        self.pulizia.da_cancellare_in_automatico.assert_called_once()
        self.pulizia.cancella.assert_not_called()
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
        exec(ciclo, contesto)
        self.pulizia.cancella.assert_called_once()

    def test_f25_01_preferenza_web_rivalutazione_senza_nuova_visione(self):
        # Exercise the actual settings action in isolation. Detect whether
        # changing the setting alone arms the existing guardian retry.
        sorgente = ast.parse((RADICE / "core" / "ui_web_pagine.py").read_text(encoding="utf-8"))
        classe = next(n for n in sorgente.body if isinstance(n, ast.ClassDef) and n.name == "Pagine")
        metodo = next(n for n in classe.body if isinstance(n, ast.FunctionDef) and n.name == "a_imposta")
        imposta = MagicMock(side_effect=lambda k, v: self.preferenze.update({k: v}))
        spazio = {"impostazioni": SimpleNamespace(SCELTE={}, imposta=imposta, carica=lambda: dict(self.preferenze))}
        exec(compile(ast.Module(body=[metodo], type_ignores=[]), "impostazioni_web", "exec"), spazio)
        app = SimpleNamespace(guardando=False, after=MagicMock(), _pulizia_in_attesa=False)
        pagina = SimpleNamespace(app=app)
        film = {"percorso": "F:/Film/Film fixture.mkv", "titolo": "Film fixture"}
        self.pulizia.da_cancellare_in_automatico.side_effect = (
            lambda cartella, avanti, subito=False, da_chiedere=None: [film] if subito else [])
        self.pulizia.cancella.return_value = (1, [])
        self.f(app)
        self.pulizia.cancella.assert_not_called()
        self.assertEqual(spazio["a_imposta"](pagina, {"chiave": "cancella_finiti", "valore": "subito"}),
                         {"ok": True})
        imposta.assert_called_once_with("cancella_finiti", "subito")
        self.assertEqual(self.preferenze["cancella_finiti"], "subito")
        # Give the real guardian a free-PC cycle, without a new watched title.
        import threading
        ramo, = [n for n in ast.walk(funzione("avvia_guardiano_streaming"))
                 if isinstance(n, ast.If) and "_pulizia_in_attesa" in ast.unparse(n.test)]
        ciclo = compile(ast.Module(body=[ramo], type_ignores=[]), "guardiano", "exec")
        pending = app._pulizia_in_attesa
        exec(ciclo, {"app": app, "modo": None, "stop": threading.Event(),
                     "logging": logging, "cancella_in_automatico": self.f})
        self.assertTrue(self.pulizia.cancella.called, f"not reconsidered: pending={pending}, scheduled={app.after.called}")
        self.pulizia.cancella.assert_called_once()
        self.assertEqual(self.pulizia.cancella.call_args.args[0], [film])

    def test_f25_01_guardiano_dopo_trasferimenti(self):
        # A guardian cycle is driven by transfer completion, not a new title.
        import threading
        from core import coordinatore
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
                self.assertEqual(self.pulizia.cancella.call_args.args[0], [film])
                # Exactly one removal, during the transfer or right after it: never lost and never repeated.
                self.assertEqual((dopo, durante + (0 if durante else int(pending))), (1, 1))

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
        ramo, = [n for n in ast.walk(funzione("avvia_guardiano_streaming"))
                 if isinstance(n, ast.If) and "_pulizia_in_attesa" in ast.unparse(n.test)]
        ciclo = compile(ast.Module(body=[ramo], type_ignores=[]), "guardiano", "exec")
        app = SimpleNamespace(guardando=True, after=MagicMock())
        self.f(app)
        self.assertTrue(app._pulizia_in_attesa)
        self.preferenze["auto_cancella"] = False
        app.guardando = False
        contesto = {"app": app, "modo": None, "stop": threading.Event(),
                    "logging": logging, "cancella_in_automatico": self.f}
        exec(ciclo, contesto)
        exec(ciclo, contesto)
        self.pulizia.da_cancellare_in_automatico.assert_not_called()
        self.pulizia.cancella.assert_not_called()
        app.after.assert_not_called()

    def test_il_guardiano_la_fa_partire(self):
        sorgente = (RADICE / "core" / "compiti.py").read_text(encoding="utf-8")
        self.assertIn('if not modo and getattr(app, "_pulizia_in_attesa", False) and not stop.is_set():', sorgente)


if __name__ == "__main__":
    unittest.main()
