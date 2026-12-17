"""Audit profili sperimentale, eseguito solo su copie temporanee del codice."""
import hashlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASI = (
    ("token_legacy_altro_profilo", "if profilo[\"id\"] != \"principale\":\n        return None", "if False:\n        return None", "prove.prove_autenticazione_profili.ProveAutenticazioneProfili.test_non_riutilizza_il_token_legacy_del_principale_su_un_altro_profilo"),
    ("identita_incoerente", "if not isinstance(uid, str) or not uid or (id_accesso and id_accesso != uid):\n        raise RuntimeError(\"Jellyfin non ha confermato un'identità utente coerente.\")\n    nuovo = dict(registro_precedente)", "if not isinstance(uid, str) or not uid:\n        raise RuntimeError(\"Jellyfin non ha confermato un'identità utente coerente.\")\n    nuovo = dict(registro_precedente)", "prove.prove_autenticazione_profili.ProveAutenticazioneProfili.test_rifiuta_id_diversi_tra_risposta_e_utente_corrente"),
    ("credenziale_cambiata", "if not attivo or server != INDIRIZZO or token_attivo() != token:", "if not attivo or server != INDIRIZZO:", "prove.prove_autenticazione_profili.ProveAutenticazioneProfili.test_rifiuta_la_credenziale_cambiata_durante_la_verifica"),
)


class ProveMutazioniProfili(unittest.TestCase):
    def test_isolamento_identita(self):
        originale = (ROOT / "core" / "streaming.py").read_bytes()
        sorgente = originale.decode("utf-8").replace("\r\n", "\n")
        with tempfile.TemporaryDirectory(prefix="mycinema-audit-profili-") as tmp:
            copia = Path(tmp)
            for nome in ("core", "prove"):
                shutil.copytree(ROOT / nome, copia / nome,
                                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            app = copia / "core" / "streaming.py"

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
        self.assertEqual(hashlib.sha256((ROOT / "core" / "streaming.py").read_bytes()).digest(),
                         hashlib.sha256(originale).digest())


if __name__ == "__main__":
    unittest.main()
