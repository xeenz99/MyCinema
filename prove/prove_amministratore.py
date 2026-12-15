"""Prove di regressione per l'esecuzione di script PowerShell elevati.

Eseguire dalla cartella principale: python prove/prove_amministratore.py
"""
import builtins
import os
import pathlib
import tempfile
import unittest
from unittest import mock

import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from core import streaming  # noqa: E402


class ProveAmministratore(unittest.TestCase):
    def _patch_temporanei(self, base):
        cartella = os.path.join(base, "dd_admin_prova")
        return cartella, (
            mock.patch.object(streaming.tempfile, "gettempdir", return_value=base),
            mock.patch.object(streaming.secrets, "token_hex", return_value="prova"),
            mock.patch.object(streaming.tempfile, "mkdtemp",
                              side_effect=AssertionError("esegui_come_amministratore non deve usare mkdtemp")),
        )

    def test_legge_esito_scritto_dallo_script_e_pulisce_cartella(self):
        with tempfile.TemporaryDirectory() as base:
            cartella, patches = self._patch_temporanei(base)
            esito = os.path.join(cartella, "esito.txt")

            def ps_finto(*args, **kwargs):
                pathlib.Path(esito).write_text("firewall=ok", encoding="utf-8")

            with patches[0], patches[1], patches[2], mock.patch.object(streaming, "_ps", side_effect=ps_finto):
                risultato = streaming.esegui_come_amministratore("Write-Output prova")

            self.assertEqual(risultato, "firewall=ok")
            self.assertFalse(os.path.exists(cartella))

    def test_esito_assente_significa_richiesta_uac_annullata_e_pulisce_cartella(self):
        with tempfile.TemporaryDirectory() as base:
            cartella, patches = self._patch_temporanei(base)
            with patches[0], patches[1], patches[2], mock.patch.object(streaming, "_ps", return_value=""):
                with self.assertRaisesRegex(RuntimeError, "Operazione annullata"):
                    streaming.esegui_come_amministratore("Write-Output prova")
            self.assertFalse(os.path.exists(cartella))

    def test_esito_illeggibile_non_viene_scambiato_per_annullamento_e_pulisce_cartella(self):
        with tempfile.TemporaryDirectory() as base:
            cartella, patches = self._patch_temporanei(base)
            esito = os.path.join(cartella, "esito.txt")
            apri_originale = builtins.open

            def ps_finto(*args, **kwargs):
                pathlib.Path(esito).write_text("firewall=ok", encoding="utf-8")

            def open_con_permesso_negato(percorso, *args, **kwargs):
                if os.fspath(percorso) == esito:
                    raise PermissionError("accesso negato simulato")
                return apri_originale(percorso, *args, **kwargs)

            with patches[0], patches[1], patches[2], \
                 mock.patch.object(streaming, "_ps", side_effect=ps_finto), \
                 mock.patch("builtins.open", side_effect=open_con_permesso_negato):
                with self.assertLogs(level="ERROR") as registri:
                    with self.assertRaisesRegex(RuntimeError, "risultato esiste ma non riesco a leggerlo"):
                        streaming.esegui_come_amministratore("Write-Output prova")

            self.assertTrue(any("PermissionError" in r for r in registri.output))
            self.assertFalse(os.path.exists(cartella))


if __name__ == "__main__":
    unittest.main()
