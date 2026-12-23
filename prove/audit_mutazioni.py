"""Opt-in mutation sample (AP26, Q26.02). Never part of the mandatory gate, never touches the checkout.

    python prove/audit_mutazioni.py --seme 26 --per-modulo 10 --rapporto mutazioni.json [modulo ...]

Works on a temporary copy: one small change at a time on a line reached by the tests, then only the test
modules that reach it. The clean copy must pass first. A survivor is a question, not a verdict: some
mutants are equivalent. Same seed, modules and sources give the same sample. Needs coverage.py.
"""
import argparse
import ast
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RADICE = Path(__file__).resolve().parents[1]
MODULI = ("archivio backup catalogo impostazioni media player pulizia_visti qualita raccolta rollback "
          "sincronizza streaming tmdb ui_web ui_web_pagine visti").split()
ESCLUSE = {"prove_windows"}   # installs a real Jellyfin
SCAMBI = {ast.Lt: "<=", ast.LtE: "<", ast.Gt: ">=", ast.GtE: ">", ast.Eq: "!=", ast.NotEq: "==",
          ast.In: "not in", ast.NotIn: "in", ast.Is: "is not", ast.IsNot: "is"}


def mutanti(sorgente, contesti):
    """[(riga, inizio, fine, prima, dopo, prove)] in byte columns, single-line expressions only."""
    righe, trovati = sorgente.encode().split(b"\n"), []
    for n in ast.walk(ast.parse(sorgente)):
        riga = getattr(n, "lineno", None)
        prove = sorted(c for c in contesti.get(riga, ()) if c)
        if not prove or n.end_lineno != riga:
            continue
        testo, a, b, nuovo = righe[riga - 1], n.col_offset, n.end_col_offset, None

        def fetta(x, y):
            return testo[x:y].decode()
        if isinstance(n, ast.Compare) and len(n.ops) == 1:
            x, y = n.left.end_col_offset, n.comparators[0].col_offset
            if not set("()") & set(fetta(x, y)):
                nuovo = f"{fetta(a, x)} {SCAMBI[type(n.ops[0])]} {fetta(y, b)}"
        elif isinstance(n, ast.BoolOp) and len(n.values) == 2:
            x, y = n.values[0].end_col_offset, n.values[1].col_offset
            if fetta(x, y).strip() in ("and", "or"):
                nuovo = f"{fetta(a, x)} {'or' if isinstance(n.op, ast.And) else 'and'} {fetta(y, b)}"
        elif isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            nuovo = f"bool({fetta(n.operand.col_offset, n.operand.end_col_offset)})"
        elif isinstance(n, ast.Constant) and isinstance(n.value, bool):
            nuovo = str(not n.value)
        if nuovo:
            trovati.append((riga, a, b, fetta(a, b), nuovo, prove))
    return trovati


def scegli(trovati, quanti, caso):
    caso.shuffle(trovati)
    scelti, righe = [], set()
    for m in trovati:
        if m[0] not in righe and len(scelti) < quanti:
            righe.add(m[0])
            scelti.append(m)
    return scelti


def comando(copia, prova, prima=()):
    testo = (copia / "prove" / f"{prova}.py").read_text(encoding="utf-8")
    return [sys.executable, "-B", *prima, *(["-m", "unittest", "-f", f"prove.{prova}"] if "unittest.TestCase" in testo
                                            else [f"prove/{prova}.py"])]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("moduli", nargs="*", default=MODULI)
    p.add_argument("--seme", type=int, default=26)
    p.add_argument("--per-modulo", type=int, default=10)
    p.add_argument("--rapporto")
    arg = p.parse_args()
    import coverage
    with tempfile.TemporaryDirectory(prefix="mycinema-mutazioni-") as base:
        base = Path(base)
        copia, dati = base / "copia", base / "copertura"
        shutil.copytree(RADICE, copia, ignore=shutil.ignore_patterns(".git", "__pycache__", "risultati", "build", ".gradle"))
        dati.mkdir()
        (copia / ".coveragerc").write_text(f"[run]\nbranch = True\nsource = core\nparallel = True\n"
                                           f"data_file = {dati / 'c'}\n", encoding="utf-8")
        ambiente = dict(os.environ, PYTHONPATH=".", PYTHONDONTWRITEBYTECODE="1", TMPDIR=str(base), TEMP=str(base),
                        TMP=str(base), LOCALAPPDATA=str(base / "dati"), PYTHONIOENCODING="utf-8")
        ambiente.pop("GITHUB_STEP_SUMMARY", None)
        tempi, prove = {}, sorted(f.stem for f in (copia / "prove").glob("prove_*.py") if f.stem not in ESCLUSE)
        for prova in prove:
            inizio = time.monotonic()
            r = subprocess.run(comando(copia, prova, ("-m", "coverage", "run", f"--context={prova}")), cwd=copia,
                               env=ambiente, capture_output=True, timeout=600)
            if r.returncode:
                raise SystemExit(f"Base non verde: {prova}\n{r.stderr.decode(errors='replace')[-1500:]}")
            tempi[prova] = time.monotonic() - inizio
        subprocess.run([sys.executable, "-m", "coverage", "combine", "-q"], cwd=copia, env=ambiente, check=True)
        misure = coverage.CoverageData(str(dati / "c"))
        misure.read()
        rapporto, caso = [], random.Random(arg.seme)
        for modulo in arg.moduli:
            file = copia / "core" / f"{modulo}.py"
            originale = file.read_bytes()
            sorgente = originale.decode("utf-8")
            if "\r\n" in sorgente:
                sorgente = sorgente.replace("\r\n", "\n")
            contesti = misure.contexts_by_lineno(str(file))
            for riga, a, b, prima, dopo, coinvolte in scegli(mutanti(sorgente, contesti), arg.per_modulo, caso):
                righe = sorgente.encode().split(b"\n")
                righe[riga - 1] = righe[riga - 1][:a] + dopo.encode() + righe[riga - 1][b:]
                file.write_bytes(b"\n".join(righe))
                scoperto = None
                try:
                    for prova in sorted(coinvolte, key=tempi.get):
                        try:
                            r = subprocess.run(comando(copia, prova), cwd=copia, env=ambiente, capture_output=True,
                                               timeout=max(60, 5 * tempi[prova]))
                        except subprocess.TimeoutExpired:
                            r = None
                        if r is None or r.returncode:
                            scoperto = prova
                            break
                finally:
                    file.write_bytes(originale)
                rapporto.append({"modulo": modulo, "riga": riga, "prima": prima, "dopo": dopo, "scoperto_da": scoperto})
                print(f"{'ok ' if scoperto else 'SOPRAVVISSUTO'} {modulo}:{riga} {prima[:60]} => {dopo[:60]}", flush=True)
        vivi = [m for m in rapporto if not m["scoperto_da"]]
        print(f"Scoperti {len(rapporto) - len(vivi)}/{len(rapporto)}, seme {arg.seme}")
        if arg.rapporto:
            Path(arg.rapporto).write_text(json.dumps(rapporto, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
