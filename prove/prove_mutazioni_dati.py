"""Audit dati sperimentale, eseguito solo su copie temporanee del codice."""
import hashlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASI = (
    ("reset_uguale_accettato", "visione <= x", "visione < x", "prove.prove_reset_visti.ProveResetVisti.test_reset_stesso_giorno_vecchio_e_nuovo"),
    ("alias_ambiguo_accettato", "if len(candidati) == 1:", "if candidati:", "prove.prove_reset_visti.ProveResetVisti.test_grafia_ambigua_non_associa_due_gruppi"),
    ("copia_vista_sottratta", "visti_jellyfin.add((catalogo.chiave(nome),", "visti_jellyfin.add((nome,", "prove.prove_storico_jellyfin.ProveStoricoJellyfin.test_copia_vista_prevale_con_grafie_diverse_della_stessa_chiave"),
)


class ProveMutazioniDati(unittest.TestCase):
    def test_protezione_storico(self):
        originale = (ROOT / "core" / "visti.py").read_bytes()
        sorgente = originale.decode("utf-8").replace("\r\n", "\n")
        with tempfile.TemporaryDirectory(prefix="mycinema-audit-dati-") as tmp:
            copia = Path(tmp)
            for nome in ("core", "prove"):
                shutil.copytree(ROOT / nome, copia / nome,
                                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            app = copia / "core" / "visti.py"

            def esegui(metodo, codice):
                app.write_bytes(codice)
                # Impedisce il riuso di bytecode tra mutazioni di pari lunghezza.
                cache = copia / "core" / "__pycache__"
                if cache.exists():
                    shutil.rmtree(cache)
                p = subprocess.run(
                    [sys.executable, "-B", "-m", "unittest", metodo],
                    cwd=copia, stdin=subprocess.DEVNULL, capture_output=True,
                    text=True, encoding="utf-8", errors="replace", timeout=45,
                )
                return p.returncode, p.stdout + p.stderr

            for nome, prima, dopo, metodo in CASI:
                with self.subTest(mutazione=nome):
                    self.assertEqual(sorgente.count(prima), 1)
                    codice, log = esegui(metodo, originale)
                    self.assertEqual(codice, 0, log)
                    self.assertIn("Ran 1 test", log)
                    self.assertNotIn("skipped", log)
                    try:
                        codice, log = esegui(metodo, sorgente.replace(prima, dopo, 1).encode("utf-8"))
                        self.assertEqual(codice, 1, log)
                        self.assertIn("FAILED (failures=1)", log)
                        self.assertIn("AssertionError", log)
                        self.assertIn("FAIL: " + metodo.rsplit(".", 1)[1], log)
                        print("MUTAZIONE RILEVATA:", nome, flush=True)
                    finally:
                        codice, log = esegui(metodo, originale)
                        self.assertEqual(codice, 0, log)
                        self.assertEqual(app.read_bytes(), originale)
        self.assertEqual(hashlib.sha256((ROOT / "core" / "visti.py").read_bytes()).digest(),
                         hashlib.sha256(originale).digest())


if __name__ == "__main__":
    unittest.main()
