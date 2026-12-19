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
METHOD = "prove.prove_selettore_sviluppo.ProveSelettoreSviluppo.test_diff_git_output_corrotto_impone_suite_completa"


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

            def run(data):
                target.write_bytes(data)
                result = subprocess.run(
                    [sys.executable, "-I", "-B", "-c",
                     "import sys, unittest; sys.path.insert(0, '.'); unittest.main(module=None, argv=['unittest', sys.argv[1]])",
                     METHOD], cwd=root, stdin=subprocess.DEVNULL,
                    capture_output=True, text=True, encoding="utf-8",
                    errors="replace", timeout=45)
                return result.returncode, result.stdout + result.stderr

            for name, before, after in CASES:
                with self.subTest(mutation=name):
                    self.assertEqual(normalized.count(before), 1)
                    code, log = run(original)
                    self.assertEqual(code, 0, log)
                    self.assertIn("Ran 1 test", log)
                    self.assertNotIn("skipped", log)
                    try:
                        code, log = run(normalized.replace(before, after, 1).encode("utf-8"))
                        self.assertEqual(code, 1, log)
                        self.assertIn("FAILED (failures=", log)
                        self.assertIn("AssertionError", log)
                        self.assertIn("FAIL: test_diff_git_output_corrotto", log)
                        print("MUTATION DETECTED:", name, flush=True)
                    finally:
                        code, log = run(original)
                        self.assertEqual(code, 0, log)
                        self.assertEqual(target.read_bytes(), original)
        self.assertEqual(source.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
