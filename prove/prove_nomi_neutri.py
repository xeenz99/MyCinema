"""Nothing in the project names the tools used to write it (owner decision, 25 Dec 2026)."""
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Written in two halves, or this file would be the first one found.
NOMI = ["cla" + "ude", "chat[ -]?" + "gpt", "anth" + "ropic", "open" + "ai", "cod" + "ex", "co" + "pilot", "antigra" + "vity", "gi" + "tar", "oll" + "ama", "gem" + "ini"]
CERCA = re.compile(r"(?<![a-z])(?:" + "|".join(NOMI) + r")(?![a-z])", re.I)
BINARI = {".png", ".jpg", ".ico", ".mp4", ".mkv", ".woff2", ".jar", ".keystore", ".jks", ".pdf", ".zip", ".wasm"}


def git(*a):
    r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    return r.stdout if r.returncode == 0 else ""


class ProveNomiNeutri(unittest.TestCase):
    def test_i_nomi_si_riconoscono(self):
        for testo in ("cla" + "ude/ramo", "AGENTS-CHAT" + "GPT.md", "Co" + "dex MyCinema"):
            self.assertRegex(testo, CERCA)
        self.assertNotRegex("SetWindowLongPtrW GetWindowLongPtrW chitarra", CERCA)

    def test_file(self):
        elenco = [f for f in git("ls-files", "-z").split("\0") if f]
        if not elenco:
            self.skipTest("not a Git copy")
        trovati = [f for f in elenco if CERCA.search(f)]
        for f in elenco:
            p = ROOT / f
            if p.suffix.lower() in BINARI or "vendor" in p.parts or not p.is_file():
                continue
            for n, riga in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if CERCA.search(riga):
                    trovati.append(f"{f}:{n}")
        self.assertEqual(trovati, [])

    def test_ultimo_commit(self):
        """Older commits keep their author: the history is not rewritten."""
        self.assertNotRegex(git("log", "-1", "--format=%an %ae %cn %ce%n%B"), CERCA)


if __name__ == "__main__":
    unittest.main()
