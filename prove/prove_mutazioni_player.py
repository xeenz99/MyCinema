"""Audit sperimentale: mutazioni del player solo in copie temporanee.

Non importare né modificare il player del checkout. Ogni mutazione deve
produrre un fallimento di asserzione del test originale, non un errore
di sintassi, un timeout o una prova saltata.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEST = "prove_passaggio_episodio.py"
MUTAZIONI = (
    ("perdita_offset", "const attuale = Number(stato.offset) + Number(video.currentTime);",
     "const attuale = Number(video.currentTime);"),
    ("riuso_posizione", "    stato.offset = 0;\n    stato.info = null;",
     "    stato.info = null;"),
    ("episodio_errato", "    stato.dati.ep = prossimo.ep;",
     "    stato.dati.ep = prossimo.ep + 1;"),
)


class ProveMutazioniPlayer(unittest.TestCase):
    def test_passaggio_episodio_rileva_regressioni(self):
        self.assertIsNotNone(shutil.which("node"), "Node obbligatorio per audit")
        originale = (ROOT / "ui_web" / "app.js").read_bytes()
        sorgente = originale.decode("utf-8").replace("\r\n", "\n")
        with tempfile.TemporaryDirectory(prefix="mycinema-mutazioni-") as tmp:
            cartella = Path(tmp)
            (cartella / "ui_web").mkdir()
            (cartella / "prove").mkdir()
            app = cartella / "ui_web" / "app.js"
            prova = cartella / "prove" / TEST
            shutil.copyfile(ROOT / "prove" / TEST, prova)

            def esegui(testo):
                app.write_bytes(testo.encode("utf-8"))
                esito = subprocess.run(
                    [sys.executable, str(prova)], cwd=cartella,
                    stdin=subprocess.DEVNULL, capture_output=True,
                    text=True, encoding="utf-8", errors="replace", timeout=45,
                )
                return esito.returncode, esito.stdout + esito.stderr

            codice, log = esegui(sorgente)
            self.assertEqual(codice, 0, log)
            self.assertIn("Ran 1 test", log)
            self.assertNotIn("skipped", log)
            self.assertIn("OK", log)
            for nome, prima, dopo in MUTAZIONI:
                with self.subTest(mutazione=nome):
                    self.assertEqual(sorgente.count(prima), 1, nome)
                    codice, log = esegui(sorgente.replace(prima, dopo, 1))
                    self.assertEqual(codice, 1, log)
                    self.assertIn("Ran 1 test", log)
                    self.assertIn("FAILED (failures=1)", log)
                    self.assertIn("AssertionError [ERR_ASSERTION]", log)
                    self.assertNotIn("SyntaxError", log)
                    print("MUTAZIONE RILEVATA:", nome, flush=True)
            codice, log = esegui(sorgente)
            self.assertEqual(codice, 0, log)
            self.assertIn("OK", log)
            self.assertNotIn("skipped", log)
            app.write_bytes(originale)
            self.assertEqual(app.read_bytes(), originale)
        self.assertEqual((ROOT / "ui_web" / "app.js").read_bytes(), originale)


if __name__ == "__main__":
    unittest.main()
