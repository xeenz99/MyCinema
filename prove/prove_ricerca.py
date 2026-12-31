"""The search in the library gives the same results on the PC page and on the TV; Android and iPhone have the same cases in their own tests."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TITOLI = [dict(id=i, tipo=t, titolo=n, anno=a, generi=g, attori=x) for i, t, n, a, g, x in (
    ("ragno", "film", "Spider-Man: Homecoming", "2017", ["Azione"], ["Tom Holland"]), ("scudo", "serie", "Marvel's Agents of S.H.I.E.L.D.", "2013", ["Azione"], ["Clark Gregg"]),
    ("nebbia", "serie", "Le città della nebbia", "2024", ["Dramma"], []), ("lama", "film", "Lama 2049", "2017", ["Azione"], ["Ryan Gosling"]), ("guerra", "film", "1917", "2019", ["Guerra"], []))]
CASI = [("spiderman", ["ragno"]), ("Spider Man", ["ragno"]), ("spidermna", ["ragno"]), ("SHIELD", ["scudo"]), ("agents of shield", ["scudo"]), ("CITTA nebb", ["nebbia"]), ("cittá della nebia", ["nebbia"]),
        ("2049", ["lama"]), ("lama 2017", ["lama"]), ("1917", ["guerra"]), ("holland", ["ragno"]), ("hollnad", ["ragno"]), ("film azione", ["ragno", "lama"]), ("serie azione", ["scudo"]), ("zzzz", []), ("lam", ["lama"]), ("xam", []), ("  ", [])]


@unittest.skipUnless(shutil.which("node"), "needs node")
class Ricerca(unittest.TestCase):
    def esegui(self, codice, chiama):
        js = codice + f"""
const TITOLI = {json.dumps(TITOLI)};
console.log(JSON.stringify({json.dumps([c for c, _ in CASI])}.map((q) => {chiama})));"""
        r = subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        for (q, attesi), trovati in zip(CASI, json.loads(r.stdout)):
            with self.subTest(q):
                self.assertEqual(sorted(trovati), sorted(attesi))

    def test_pc(self):
        app = (ROOT / "ui_web" / "app.js").read_text(encoding="utf-8")
        i = app.index("function norm(x)")
        self.esegui("const tr = (k, x) => x, nomeProduzione = String;" + app[i:app.index("let CERCA_ULTIMA", i)], "q.trim() ? cerca(TITOLI, q).map((x) => x.t.id) : []")

    def test_tv(self):
        self.esegui((ROOT / "tv" / "js" / "ricerca.js").read_text(encoding="utf-8"), "Ricerca.trova(TITOLI, q).map((t) => t.id)")

    def test_veloce(self):
        """A letter typed on a big library must not be felt, not even with the typing errors."""
        js = (ROOT / "tv" / "js" / "ricerca.js").read_text(encoding="utf-8") + """
const L = Array.from({ length: 3000 }, (_, i) => ({ id: i, tipo: "film", titolo: "Un titolo lungo numero " + i, attori: Array.from({ length: 12 }, (_, k) => "Nome Cognome" + k) }));
Ricerca.trova(L, "titolo"); const t = performance.now(); Ricerca.trova(L, "sbagliatissimo"); console.log(performance.now() - t);"""
        self.assertLess(float(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout), 1500)


if __name__ == "__main__":
    unittest.main()
