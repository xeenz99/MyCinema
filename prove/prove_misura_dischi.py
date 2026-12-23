"""Lo strumento che misura i dischi sul PC dell'utente: riepilogo completo, nessun percorso o titolo."""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "strumenti" / "misura_dischi.cmd"


class ProveMisuraDischi(unittest.TestCase):
    def test_legge_soltanto(self):
        testo = FILE.read_bytes().decode("ascii")   # cmd.exe e PowerShell 5.1 leggono male gli accenti senza BOM
        self.assertEqual(testo.count("\n"), testo.count("\r\n"))
        scritture = re.findall(r"\b(?:Set|Remove|New|Stop|Invoke|Move|Copy|Clear|Restart|Add|Disable|Enable)-\w+", testo)
        self.assertEqual(scritture, ["Set-Content"])

    @unittest.skipUnless(os.name == "nt", "contatori di Windows")
    def test_riepilogo_su_windows(self):
        with tempfile.TemporaryDirectory(prefix="mc l'ora ") as cartella:   # spazi e apostrofo nel percorso
            copia, uscita = Path(cartella) / "misura.cmd", Path(cartella) / "esito.txt"
            copia.write_bytes(FILE.read_bytes())
            r = subprocess.run(["cmd.exe", "/c", str(copia)], env=dict(os.environ, MC_DURATA="6", MC_USCITA=str(uscita)),
                               capture_output=True, text=True, errors="replace", timeout=180, stdin=subprocess.DEVNULL)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            testo = uscita.read_text(encoding="utf-8-sig")
        print(testo)
        disco = re.search(r"^- 0.*?: occupato (\d+)%, pieno (\d+) misure su (\d+), ([\d.]+) ms per operazione, coda massima \d+, "
                          r"legge [\d.]+ MB/s, scrive [\d.]+ MB/s$", testo, re.M)
        self.assertTrue(disco, testo)
        self.assertLessEqual(int(disco[1]), 100)
        self.assertGreaterEqual(int(disco[3]), 2)
        self.assertLess(float(disco[4]), 10_000)
        self.assertRegex(testo, r"Processore \d+%, rete in arrivo [\d.]+ MB/s")
        self.assertIn("FFmpeg:\n- ", testo)
        self.assertNotIn("\\", testo)


if __name__ == "__main__":
    unittest.main()
