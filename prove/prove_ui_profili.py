"""Prove dei flussi UI di cambio profilo senza creare finestre reali."""
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.dirname(__file__)))

from ui.impostazioni import PaginaImpostazioni


class ProveCambioProfiloUI(unittest.TestCase):
    def crea_contesto(self, arresto=True):
        eventi = []
        app = SimpleNamespace(
            _ferma_lavori=lambda: eventi.append("arresto") or arresto,
            esci=lambda: eventi.append("uscita"),
        )
        pagina = SimpleNamespace(
            app=app,
            _profili_mappa={"Profilo B": "profilo-b"},
            profilo_scelta=SimpleNamespace(get=lambda: "Profilo B"),
        )
        return pagina, eventi

    def test_verifica_account_prima_di_conferma_e_cambio(self):
        pagina, eventi = self.crea_contesto()
        def imposta(pid):
            eventi.append("attiva:" + pid)
        with (
            patch("core.profili.id_attivo", return_value="principale"),
            patch("core.profili.elenco", return_value=[{"id": "profilo-b", "nome": "Profilo B"}]),
            patch("core.profili.imposta_attivo", side_effect=imposta),
            patch("core.streaming.verifica_profilo", side_effect=lambda pid: eventi.append("verifica:" + pid)),
            patch("tkinter.messagebox.askyesno", side_effect=lambda *a, **k: eventi.append("conferma") or True),
            patch("ui.impostazioni.subprocess.Popen", side_effect=lambda *a, **k: eventi.append("riavvio")),
        ):
            PaginaImpostazioni._attiva_profilo(pagina)
        self.assertEqual(eventi, [
            "verifica:profilo-b", "conferma", "arresto",
            "attiva:profilo-b", "riavvio", "uscita",
        ])

    def test_non_cambia_profilo_se_i_lavori_non_si_arrestano(self):
        pagina, eventi = self.crea_contesto(arresto=False)
        with (
            patch("core.profili.id_attivo", return_value="principale"),
            patch("core.profili.elenco", return_value=[{"id": "profilo-b", "nome": "Profilo B"}]),
            patch("core.profili.imposta_attivo") as imposta,
            patch("core.streaming.verifica_profilo"),
            patch("tkinter.messagebox.askyesno", return_value=True),
            patch("tkinter.messagebox.showerror"),
            patch("ui.impostazioni.subprocess.Popen") as avvio,
        ):
            PaginaImpostazioni._attiva_profilo(pagina)
        imposta.assert_not_called()
        avvio.assert_not_called()
        self.assertEqual(eventi, ["arresto"])

    def test_ripristina_profilo_precedente_se_il_riavvio_fallisce(self):
        pagina, eventi = self.crea_contesto()
        def imposta(pid):
            eventi.append("attiva:" + pid)
        with (
            patch("core.profili.id_attivo", return_value="principale"),
            patch("core.profili.elenco", return_value=[{"id": "profilo-b", "nome": "Profilo B"}]),
            patch("core.profili.imposta_attivo", side_effect=imposta),
            patch("core.streaming.verifica_profilo"),
            patch("tkinter.messagebox.askyesno", return_value=True),
            patch("tkinter.messagebox.showerror"),
            patch("ui.impostazioni.subprocess.Popen", side_effect=OSError("riavvio non disponibile")),
        ):
            PaginaImpostazioni._attiva_profilo(pagina)
        self.assertEqual(eventi, ["arresto", "attiva:profilo-b", "attiva:principale", "uscita"])


if __name__ == "__main__":
    unittest.main()
