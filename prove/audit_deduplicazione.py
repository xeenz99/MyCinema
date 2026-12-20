"""Opt-in A9 comparison; no selector or CI gate changes."""
import argparse
import collections
import io
import json
import subprocess
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULES = ("rollback", "tecnico_beta3", "android", "ciclo_vita",
           "ui_profili", "profili", "percorsi_profili", "backup", "ripristino")
MODULES = tuple("prove.prove_" + name for name in MODULES)


class Result(unittest.TextTestResult):
    def startTest(self, test):
        super().startTest(test)
        self.ids.append(test.id())

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.ids = []


def worker(modules):
    sys.path.insert(0, str(ROOT))
    suite = unittest.defaultTestLoader.loadTestsFromNames(modules)
    stream = io.StringIO()
    start = time.perf_counter()
    result = unittest.TextTestRunner(stream=stream, verbosity=2,
                                     resultclass=Result).run(suite)
    if not result.wasSuccessful():
        print(stream.getvalue(), file=sys.stderr)
    print(json.dumps({"ids": result.ids, "ok": result.wasSuccessful(),
                      "skips": sorted(t.id() for t, _ in result.skipped),
                      "expected_failures": sorted(t.id() for t, _ in result.expectedFailures),
                      "seconds": time.perf_counter() - start}))
    return 0 if result.wasSuccessful() else 1


def run(modules):
    start = time.perf_counter()
    proc = subprocess.run([sys.executable, __file__, "--worker", *modules],
                          cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=600)
    if proc.returncode:
        raise RuntimeError("Comparison worker failed: " + proc.stderr[-2000:])
    data = json.loads(proc.stdout.splitlines()[-1])
    if not data["ok"] or not data["ids"]:
        raise RuntimeError("Empty or unsuccessful worker")
    data["wall_seconds"] = time.perf_counter() - start
    return data


def compare():
    sys.path.insert(0, str(ROOT))
    from prove.selettore_sviluppo import prove_selezionate, seleziona
    full, _ = prove_selezionate([], seleziona([], manuale=True), ROOT)
    if not set(MODULES) <= set(full):
        raise RuntimeError("Expected modules missing from full plan")
    remaining = [m for m in full if m not in MODULES]
    original = run(full)
    dedicated = [run([m]) for m in MODULES]
    candidate = run(remaining)
    def counts(rows, key):
        return collections.Counter(x for row in rows for x in row[key])
    for key in ("ids", "skips", "expected_failures"):
        if counts([original], key) != counts([candidate, *dedicated], key):
            raise RuntimeError("Comparison mismatch: " + key)
    print(json.dumps({"unique_execution_count": len(original["ids"]),
                      "repeated_count": sum(len(d["ids"]) for d in dedicated),
                      "original_combined_seconds": original["wall_seconds"],
                      "candidate_combined_seconds": candidate["wall_seconds"],
                      "dedicated_seconds": sum(d["wall_seconds"] for d in dedicated),
                      "scope": "test IDs and outcomes only; not line coverage or gate equivalence"},
                     indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", nargs="+")
    parser.add_argument("--compare", action="store_true")
    args = parser.parse_args()
    if args.worker:
        sys.exit(worker(args.worker))
    if args.compare:
        compare()
    else:
        parser.error("Explicit --compare required")
