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

    def test_migrazione_richiede_backup_e_arresto_lavori(self):
        pagina, eventi = self.crea_contesto()
        with (
            patch("core.profili.attivo", return_value={"id": "principale", "dati_migrati": False}),
            patch("core.backup.destinazione", return_value=""),
            patch("tkinter.messagebox.showwarning") as avviso,
            patch("core.percorsi_profili.migra_principale") as migra,
        ):
            PaginaImpostazioni._migra_dati_principale(pagina)
        avviso.assert_called_once()
        migra.assert_not_called()
        self.assertEqual(eventi, [])

    def test_migrazione_completata_ferma_lavori_e_riavvia(self):
        pagina, eventi = self.crea_contesto()
        with (
            patch("core.profili.attivo", return_value={"id": "principale", "dati_migrati": False}),
            patch("core.backup.destinazione", return_value="D:/Backup"),
            patch("tkinter.messagebox.askyesno", return_value=True),
            patch("tkinter.messagebox.showinfo") as info,
            patch("core.percorsi_profili.migra_principale",
                  return_value={"file": ["visti.json", "da_vedere.json"], "backup": "backup-verificato"}) as migra,
            patch("ui.impostazioni.subprocess.Popen", side_effect=lambda *a, **k: eventi.append("riavvio")),
        ):
            PaginaImpostazioni._migra_dati_principale(pagina)
        info.assert_called_once()
        migra.assert_called_once()
        self.assertIn("arresto", eventi)
        self.assertEqual(eventi[-2:], ["riavvio", "uscita"])

    def test_migrazione_non_parte_se_i_lavori_non_si_arrestano(self):
        pagina, eventi = self.crea_contesto(arresto=False)
        with (
            patch("core.profili.attivo", return_value={"id": "principale", "dati_migrati": False}),
            patch("core.backup.destinazione", return_value="D:/Backup"),
            patch("tkinter.messagebox.askyesno", return_value=True),
            patch("tkinter.messagebox.showerror") as errore,
            patch("core.percorsi_profili.migra_principale") as migra,
            patch("ui.impostazioni.subprocess.Popen") as avvio,
        ):
            PaginaImpostazioni._migra_dati_principale(pagina)
        errore.assert_called_once()
        migra.assert_not_called()
        avvio.assert_not_called()
        self.assertEqual(eventi, ["arresto"])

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
