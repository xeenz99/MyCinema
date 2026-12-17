"""Regressioni dell'esecutore locale e della chiusura dei processi di prova."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from prove import esegui_locali as esecutore, misura_prove_locali as misura


class ProveEsecutoreLocale(unittest.TestCase):
    def setUp(self):
        self.radice = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def avvia(self, nome, codice, scadenza=10):
        cartella = self.radice / nome
        cartella.mkdir()
        script = self.radice / (nome + ".py")
        script.write_text(codice, encoding="utf-8")
        comando = [sys.executable, "-IB", "-c", esecutore.AVVIO_FIGLIO, str(script)]
        return esecutore._esegui_processo(cartella, comando, scadenza)

    def test_isola_dati_e_segnala_errore_del_figlio(self):
        codice = '''
import json, os, tempfile
from pathlib import Path
Path("ambiente.json").write_text(json.dumps({
    "radice": str(Path.cwd()), "temp": tempfile.gettempdir(),
    "appdata": os.environ["APPDATA"], "home": str(Path.home()),
    "segreto": os.environ.get("MYCINEMA_SONDA_SEGRETO"),
}), encoding="utf-8")
raise SystemExit(7)
'''
        with patch.dict("os.environ", {"MYCINEMA_SONDA_SEGRETO": "non-ereditare"}):
            self.assertEqual(self.avvia("uno", codice), (7, False))
            self.assertEqual(self.avvia("due", codice), (7, False))
        for nome in ("uno", "due"):
            con = self.radice / nome
            dati = json.loads((con / "ambiente.json").read_text(encoding="utf-8"))
            self.assertIsNone(dati.pop("segreto"))
            for valore in dati.values():
                self.assertTrue(Path(valore).is_relative_to(con), valore)

    def test_timeout_interrompe_anche_un_discendente(self):
        codice = '''
import subprocess, sys, time
from pathlib import Path
figlio = subprocess.Popen([sys.executable, "-IB", "-c",
    "from pathlib import Path; import time; "
    "[(Path('battito').write_bytes(b'x' * i), time.sleep(0.05)) for i in range(1, 200)]"])
Path("pid").write_text(str(figlio.pid), encoding="utf-8")
time.sleep(20)
'''
        self.assertEqual(self.avvia("tempo", codice, scadenza=2), (None, True))
        battito = self.radice / "tempo" / "battito"
        self.assertTrue(battito.is_file(), "Il discendente deve essere partito")
        pid = int((self.radice / "tempo" / "pid").read_text(encoding="utf-8"))
        if sys.platform == "win32":
            import ctypes as c
            from ctypes import wintypes as w
            api = c.WinDLL("kernel32", use_last_error=True)
            api.OpenProcess.argtypes = (w.DWORD, w.BOOL, w.DWORD)
            api.OpenProcess.restype = w.HANDLE
            api.WaitForSingleObject.argtypes = (w.HANDLE, w.DWORD)
            api.WaitForSingleObject.restype = w.DWORD
            api.CloseHandle.argtypes = (w.HANDLE,)
            processo = api.OpenProcess(0x100000, False, pid)  # SYNCHRONIZE
            if processo:
                try:
                    self.assertEqual(api.WaitForSingleObject(processo, 1000), 0)
                finally:
                    api.CloseHandle(processo)
            else:
                self.assertEqual(c.get_last_error(), 87)  # Processo gia' terminato.
        else:
            import time
            prima = battito.stat().st_mtime_ns
            time.sleep(0.2)
            self.assertEqual(battito.stat().st_mtime_ns, prima)

    def test_rifiuta_la_modalita_mirata_senza_gruppi(self):
        esito = subprocess.run([sys.executable, "-B", str(esecutore.RADICE / "prove/esegui_locali.py"), "mirata"],
                               capture_output=True, timeout=10)
        self.assertEqual(esito.returncode, 2)
        self.assertIn(b"--gruppo", esito.stderr)

    def test_il_catalogo_parallelo_conserva_casi_e_skip(self):
        campioni = []
        for lavoratori in (1, 2):
            cartella = self.radice / str(lavoratori)
            cartella.mkdir()
            campioni.append(misura.campione(cartella, lavoratori))

        self.assertEqual(campioni[0]["copertura"], campioni[1]["copertura"])
        self.assertEqual(campioni[0]["casi"], campioni[1]["casi"])
        print("P3 parita:", json.dumps(campioni, sort_keys=True))

    def test_la_baseline_rifiuta_rapporti_non_comparabili(self):
        primo = self.radice / "a.json"
        secondo = self.radice / "b.json"
        esito = {"fase": "freddo", "riferimento": {"commit": "abc"}, "misure": [
            {"secondi": 1.0, "lavoratori": 1, "copertura": "tutte"},
        ]}
        primo.write_text(json.dumps(esito), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "almeno cinque"):
            misura._confronta([primo])
        with self.assertRaisesRegex(ValueError, "più volte"):
            misura._confronta([primo, primo])
        esito["misure"][0]["copertura"] = "una omessa"
        secondo.write_text(json.dumps(esito), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Casi o skip"):
            misura._confronta([primo, secondo])


if __name__ == "__main__":
    unittest.main()
