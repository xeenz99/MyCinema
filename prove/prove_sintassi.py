"""Ogni file Python del programma deve compilare: un errore di sintassi in MyCinema.py (successo con un «\\n»
scritto alla lettera) non viene scoperto dalle prove che non importano quel file, e MyCinema non partirebbe."""
import py_compile
import sys
import tempfile
import unittest
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))


def file_python():
    for p in sorted(RADICE.rglob("*.py")):
        rel = p.relative_to(RADICE)
        if rel.parts[0] in {".git", "build", "dist", "venv", ".venv", "risultati"}:
            continue
        yield p


class ProveSintassi(unittest.TestCase):
    def test_tutti_i_file_compilano(self):
        errori = []
        with tempfile.TemporaryDirectory() as tmp:
            for i, p in enumerate(file_python()):
                try:
                    py_compile.compile(str(p), cfile=str(Path(tmp) / f"{i}.pyc"), doraise=True)
                except py_compile.PyCompileError as exc:
                    errori.append(f"{p.relative_to(RADICE)}: {exc.msg.strip().splitlines()[-1]}")
        self.assertEqual(errori, [], "\n".join(errori))

    def test_controlla_davvero_i_file_principali(self):
        nomi = {str(p.relative_to(RADICE)).replace("\\", "/") for p in file_python()}
        for atteso in ("MyCinema.py", "launcher.py", "core/backup.py", "core/ui_web_pagine.py", "ui/pagine_media.py"):
            self.assertIn(atteso, nomi)


if __name__ == "__main__":
    unittest.main()
