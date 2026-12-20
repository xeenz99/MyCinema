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


def worker(modules, coverage_enabled=False):
    sys.path.insert(0, str(ROOT))
    cov = None
    if coverage_enabled:
        import coverage
        cov = coverage.Coverage(branch=True, config_file=False, source=[str(ROOT / 'core')])
        cov.start()
    suite = unittest.defaultTestLoader.loadTestsFromNames(modules)
    stream = io.StringIO()
    start = time.perf_counter()
    result = unittest.TextTestRunner(stream=stream, verbosity=2,
                                     resultclass=Result).run(suite)
    if not result.wasSuccessful():
        print(stream.getvalue(), file=sys.stderr)
    measured = {}
    if cov is not None:
        cov.stop()
        data = cov.get_data()
        for filename in sorted(data.measured_files()):
            measured[str(Path(filename).relative_to(ROOT))] = sorted(data.arcs(filename) or [])
    print(json.dumps({"coverage": measured, "ids": result.ids, "ok": result.wasSuccessful(),
                      "skips": sorted(t.id() for t, _ in result.skipped),
                      "expected_failures": sorted(t.id() for t, _ in result.expectedFailures),
                      "seconds": time.perf_counter() - start}))
    return 0 if result.wasSuccessful() else 1


def run(modules, coverage_enabled=False):
    start = time.perf_counter()
    command = [sys.executable, __file__, "--worker", *modules]
    if coverage_enabled:
        command.append("--coverage")
    proc = subprocess.run(command,
                          cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=600)
    if proc.returncode:
        raise RuntimeError("Comparison worker failed: " + proc.stderr[-2000:])
    data = json.loads(proc.stdout.splitlines()[-1])
    if not data["ok"] or not data["ids"]:
        raise RuntimeError("Empty or unsuccessful worker")
    data["wall_seconds"] = time.perf_counter() - start
    return data


def compare(coverage_enabled=False, repeat_baseline=False):
    sys.path.insert(0, str(ROOT))
    from prove.selettore_sviluppo import prove_selezionate, seleziona
    full, _ = prove_selezionate([], seleziona([], manuale=True), ROOT)
    if not set(MODULES) <= set(full):
        raise RuntimeError("Expected modules missing from full plan")
    remaining = [m for m in full if m not in MODULES]
    original = run(full, coverage_enabled)
    if repeat_baseline:
        repeated = run(full, coverage_enabled)
        for key in ('ids', 'skips', 'expected_failures'):
            if collections.Counter(original[key]) != collections.Counter(repeated[key]):
                raise RuntimeError('Baseline outcome mismatch: ' + key)
        first = {(p, tuple(a)) for p, values in original['coverage'].items() for a in values}
        second = {(p, tuple(a)) for p, values in repeated['coverage'].items() for a in values}
        print(json.dumps({'baseline_missing': sorted(first-second), 'baseline_extra': sorted(second-first)}, indent=2))
        if not first or first != second:
            raise RuntimeError('Baseline coverage is not stable')
        print('Baseline coverage matched:', len(first))
        return
    dedicated = [run([m], coverage_enabled) for m in MODULES]
    candidate = run(remaining, coverage_enabled)
    def counts(rows, key):
        return collections.Counter(x for row in rows for x in row[key])
    for key in ("ids", "skips", "expected_failures"):
        if counts([original], key) != counts([candidate, *dedicated], key):
            raise RuntimeError("Comparison mismatch: " + key)
    if coverage_enabled:
        def arcs(rows):
            return {(path, tuple(arc)) for row in rows
                    for path, values in row["coverage"].items() for arc in values}
        before = arcs([original])
        after = arcs([candidate, *dedicated])
        if not before or before != after:
            differences = {}
            for label, delta in (("missing", before - after), ("extra", after - before)):
                grouped = {}
                for path, arc in sorted(delta):
                    grouped.setdefault(path, []).append(arc)
                differences[label] = grouped
            print(json.dumps({"coverage_differences": differences}, indent=2), flush=True)
            raise RuntimeError(f"Core coverage mismatch: missing={len(before-after)}, extra={len(after-before)}")
        print(f"Core branch arcs matched: {len(before)}")
    print(json.dumps({"unique_execution_count": len(original["ids"]),
                      "repeated_count": sum(len(d["ids"]) for d in dedicated),
                      "original_combined_seconds": original["wall_seconds"],
                      "candidate_combined_seconds": candidate["wall_seconds"],
                      "dedicated_seconds": sum(d["wall_seconds"] for d in dedicated),
                      "scope": ("test IDs, outcomes and core Python branch arcs; not gate equivalence"
                                if coverage_enabled else "test IDs and outcomes only; not line coverage or gate equivalence")},
                     indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", nargs="+")
    parser.add_argument("--compare", action="store_true")
    parser.add_argument("--coverage", action="store_true", help="Compare core Python branch arcs (requires coverage.py)")
    parser.add_argument("--repeat-baseline", action="store_true", help="Compare two unchanged full executions")
    args = parser.parse_args()
    if args.repeat_baseline and not (args.compare and args.coverage):
        parser.error("--repeat-baseline requires --compare --coverage")
    if args.worker:
        sys.exit(worker(args.worker, args.coverage))
    if args.compare:
        compare(args.coverage, args.repeat_baseline)
    else:
        parser.error("Explicit --compare required")
