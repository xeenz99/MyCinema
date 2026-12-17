"""Audit backup sperimentale, eseguito solo su copie temporanee del codice."""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASI = (
    ("volume_identico", "if not volume_backup or not volume_dati or volume_backup == volume_dati:", "if False:", "prove.prove_backup.ProveBackup.test_backup_pre_beta_rifiuta_stesso_volume"),
    ("alterazione_file", "if atteso.get(\"dimensione\") != reale[\"dimensione\"] or atteso.get(\"sha256\") != reale[\"sha256\"]:", "if False:", "prove.prove_backup.ProveBackup.test_backup_pre_beta_rileva_file_alterato_dopo_hash"),
    ("ripristino_senza_hash", "            _verifica_hash_backup(cart_backup, metadati_beta.get(\"file\"))", "            pass", "prove.prove_backup.ProveBackup.test_ripristino_backup_beta_verifica_hash_prima_di_toccare_dati_attivi"),
)


class ProveMutazioniBackup(unittest.TestCase):
    def test_integrita_backup(self):
        originale = (ROOT / "core" / "backup.py").read_bytes()
        sorgente = originale.decode("utf-8").replace("\r\n", "\n")
        with tempfile.TemporaryDirectory(prefix="mycinema-audit-backup-") as tmp:
            copia = Path(tmp)
            for nome in ("core", "prove"):
                shutil.copytree(ROOT / nome, copia / nome,
                                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            app = copia / "core" / "backup.py"

            def esegui(metodo, codice):
                app.write_bytes(codice)
                # Impedisce il riuso di bytecode tra mutazioni di pari lunghezza.
                cache = copia / "core" / "__pycache__"
                if cache.exists():
                    shutil.rmtree(cache)
                dati = copia / "dati-isolati"
                if dati.exists():
                    shutil.rmtree(dati)
                dati.mkdir()
                ambiente = dict(os.environ, LOCALAPPDATA=str(dati), APPDATA=str(dati), USERPROFILE=str(dati))
                p = subprocess.run(
                    [sys.executable, "-B", "-m", "unittest", metodo],
                    cwd=copia, env=ambiente, stdin=subprocess.DEVNULL, capture_output=True,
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
        self.assertEqual(hashlib.sha256((ROOT / "core" / "backup.py").read_bytes()).digest(),
                         hashlib.sha256(originale).digest())


if __name__ == "__main__":
    unittest.main()
