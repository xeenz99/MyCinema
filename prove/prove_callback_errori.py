"""Python cancella la variabile di «except … as exc» alla fine del blocco: una funzione che parte dopo (after,
programma) deve averla presa prima, altrimenti l'errore da mostrare diventa un altro errore."""
import ast
import unittest
from pathlib import Path

RADICE = Path(__file__).resolve().parents[1]


def tardive(sorgente):
    out = []
    for h in ast.walk(ast.parse(sorgente)):
        if not isinstance(h, ast.ExceptHandler) or not h.name:
            continue
        for n in ast.walk(h):
            if isinstance(n, (ast.Lambda, ast.FunctionDef)):
                corpo = n.body if isinstance(n.body, list) else [n.body]
                argomenti = {a.arg for a in n.args.args + n.args.kwonlyargs}
                if h.name not in argomenti and any(isinstance(x, ast.Name) and x.id == h.name for b in corpo for x in ast.walk(b)):
                    out.append(n.lineno)
    return out


class ProveCallbackErrori(unittest.TestCase):
    def test_nessun_messaggio_di_errore_si_perde(self):
        self.assertEqual(tardive("try:\n    f()\nexcept E as exc:\n    after(lambda: mostra(exc))\n"), [4])
        self.assertEqual(tardive("try:\n    f()\nexcept E as exc:\n    after(lambda exc=exc: mostra(exc))\n"), [])
        trovate = {}
        for f in [RADICE / "MyCinema.py", RADICE / "launcher.py", *(RADICE / "core").glob("*.py"), *(RADICE / "ui").glob("*.py")]:
            righe = tardive(f.read_text(encoding="utf-8"))
            if righe:
                trovate[f.name] = righe
        self.assertEqual(trovate, {})


if __name__ == "__main__":
    unittest.main()
