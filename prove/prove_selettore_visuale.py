"""Safety regressions for the visual shadow plan."""
import unittest
from prove.selettore_visuale import ALL, piano_visuale


class ProveSelettoreVisuale(unittest.TestCase):
    def test_fallback(self):
        for paths in ([], [""], ["ui_web/app.js"], ["ui_web/app.css"],
                      ["core/player.py"], ["unknown"], ["prove/foto_web.py"],
                      ["ui_web/app.js", "core/media.py"]):
            with self.subTest(paths=paths):
                self.assertEqual(piano_visuale(paths)["groups"], list(ALL))


if __name__ == "__main__":
    unittest.main()
