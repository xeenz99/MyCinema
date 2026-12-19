"""Opt-in selector mutation audit, using isolated temporary copies."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = (
    ("missing_terminator", 'if not esito.stdout.endswith(b"\\x00"):', "if False:"),
    ("invalid_utf8", '.decode("utf-8").split("\\x00")', '.decode("utf-8", errors="ignore").split("\\x00")'),
)
PREFIX = "prove.prove_selettore_sviluppo.ProveSelettoreSviluppo."
METHOD = PREFIX + "test_diff_git_output_corrotto_impone_suite_completa"
EXTRA = (
    ("unknown_file_ignored", "            full = True\n    full = full or", "            full = False\n    full = full or", PREFIX + "test_ignoto_anche_misto"),
    ("candidate_not_complete", "if _candidata(percorso):\n            full = completa = True", "if _candidata(percorso):\n            full = True", PREFIX + "test_candidata_e_infrastruttura"),
    ("transitive_dependencies_lost", "        coinvolti.update(nuovi)\n    eseguibili", "        coinvolti.update(nuovi)\n        break\n    eseguibili", PREFIX + "test_unitari_dipendenze_transitive_e_script_senza_duplicati"),
    ("web_asset_reference_ignored", "and any(a in testi[m] for a in asset))", "and False)", PREFIX + "test_unitari_dipendenze_transitive_e_script_senza_duplicati"),
    ("ast_function_body_ignored", "funzioni[nodo.name] = ast.dump(nodo, include_attributes=False)", "funzioni[nodo.name] = nodo.name", PREFIX + "test_confronto_ast_funzioni_e_fallback"),
    ("web_shared_anchor_lost", '"shared_candidates": condivise, "excluded_groups": [],', '"shared_candidates": [], "excluded_groups": [],', PREFIX + "test_web_shadow_modifiche_interne_e_condivise"),
    ("web_shadow_excludes_groups", '"shared_candidates": condivise, "excluded_groups": [],', '"shared_candidates": condivise, "excluded_groups": ["web"],', PREFIX + "test_web_shadow_modifiche_interne_e_condivise"),
)


class SelectorMutationAudit(unittest.TestCase):
    def test_corrupt_diff(self):
        source = ROOT / "prove" / "selettore_sviluppo.py"
        original = source.read_bytes()
        normalized = original.decode("utf-8").replace("\r\n", "\n")
        with tempfile.TemporaryDirectory(prefix="mycinema-selector-audit-") as tmp:
            root = Path(tmp)
            (root / "prove").mkdir()
            shutil.copyfile(ROOT / "prove" / "prove_selettore_sviluppo.py",
                            root / "prove" / "prove_selettore_sviluppo.py")
            target = root / "prove" / source.name

            def run(data, method):
                target.write_bytes(data)
                result = subprocess.run(
                    [sys.executable, "-I", "-B", "-c",
                     "import sys, unittest; sys.path.insert(0, '.'); unittest.main(module=None, argv=['unittest', sys.argv[1]])",
                     method], cwd=root, stdin=subprocess.DEVNULL,
                    capture_output=True, text=True, encoding="utf-8",
                    errors="replace", timeout=45)
                return result.returncode, result.stdout + result.stderr

            for name, before, after, method in (*[(*case, METHOD) for case in CASES], *EXTRA):
                with self.subTest(mutation=name):
                    self.assertEqual(normalized.count(before), 1)
                    code, log = run(original, method)
                    self.assertEqual(code, 0, log)
                    self.assertIn("Ran 1 test", log)
                    self.assertNotIn("skipped", log)
                    try:
                        code, log = run(normalized.replace(before, after, 1).encode("utf-8"), method)
                        self.assertEqual(code, 1, log)
                        self.assertIn("FAILED (failures=", log)
                        self.assertIn("AssertionError", log)
                        self.assertIn("FAIL: " + method.rsplit(".", 1)[1], log)
                        print("MUTATION DETECTED:", name, flush=True)
                    finally:
                        code, log = run(original, method)
                        self.assertEqual(code, 0, log)
                        self.assertEqual(target.read_bytes(), original)
        self.assertEqual(source.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
