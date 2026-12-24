"""Synthetic report validation for the opt-in partition comparison."""
import copy
from pathlib import Path
import tempfile
import unittest

from prove import confronta_foto_web as comparison


class CompareReports(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.reports = {p: {"common_probe": True}
                        for p in (*comparison.BASELINE, *comparison.PARTITIONS)}
        r = self.reports
        full = r["schermate"]
        full["errori_js"] = {n: [] for n in comparison.PAGINE_RESPONSIVE + comparison.SCHERMATE_EXTRA}
        full["player_screenshot"] = {
            n: {"file": n + ".png", "errori_js": [], "larghezza": w, "altezza": h}
            for n, w, h in (("player_390", 390, 844), ("player_desktop", 1440, 900))
        }
        r["player"]["player_screenshot"] = copy.deepcopy(full["player_screenshot"])
        for part in ("native", "schermate"):
            r[part]["finestra_vera"] = dict.fromkeys(comparison.NATIVE_FLAGS, True)
            self.images(part, ("23_finestra", "24_finestra_ingrandita"))
        for part in ("player", "schermate"):
            self.images(part, comparison.SCHERMATE_PLAYER)
        self.images("schermate", full["errori_js"])
        def measure(width):
            return {"viewport": {"larghezza": width}, "misurePixel": {
                ".filtri button": [{"altezza": 44}], ".chip-generi button": [{"altezza": 44}]},
                **dict.fromkeys(comparison.LAYOUT_FLAGS, [])}
        for width in (390, 412):
            r[str(width)]["responsive_mobile"] = {
                f"{n}@{width}": measure(width)
                for n in (*comparison.PAGINE_RESPONSIVE, "30_serie_lunga")}
        for group, names in comparison.GRUPPI_SCHERMATE.items():
            r[group]["errori_js"] = dict.fromkeys(names, [])
            self.images(group, names)
            r["responsive-" + group]["responsive_mobile"] = {
                f"{n}@{w}": measure(w) for n in comparison.GRUPPI_RESPONSIVE[group] for w in (390, 412)}
        for part in ("390", "player"):
            r[part]["responsive_player_390"] = measure(390)
        for part in ("390", "mutation-collection"):
            r[part]["responsive_mutazione_raccolta"] = "rilevata"
        for key, owners in comparison.EXTRA_CHECKS.items():
            value = {"ok": True} if key != "schede_desktop" else dict.fromkeys(
                ("serie", "film", "non_posseduto"), {})
            for part in ("schermate", *owners):
                r[part][key] = copy.deepcopy(value)

    def images(self, part, names):
        dest = self.root / part
        dest.mkdir(exist_ok=True)
        for n in names:
            (dest / (n + ".png")).write_bytes(b"x" * 1024)

    def test_exact_identity(self):
        result = comparison.compare(self.root, self.reports)
        self.assertEqual(len(result["page_captures"]), 43)
        self.assertEqual(len(result["player_captures"]), 2)
        self.assertEqual(len(result["responsive_measures"]), 60)

    def test_substituted_responsive(self):
        data = self.reports["responsive-home"]["responsive_mobile"]
        data["unexpected@390"] = data.pop("01_home@390")
        with self.assertRaises(ValueError):
            comparison.compare(self.root, self.reports)

    def test_missing_image(self):
        (self.root / "player" / "player_390.png").unlink()
        with self.assertRaises(ValueError):
            comparison.compare(self.root, self.reports)

    def test_native_failure(self):
        self.reports["native"]["finestra_vera"]["si_trascina"] = False
        with self.assertRaises(ValueError):
            comparison.compare(self.root, self.reports)

    def test_duplicate_identity(self):
        with self.assertRaises(ValueError):
            comparison.merge_unique({"same": []}, {"same": []}, "test")

    def test_missing_common_probe(self):
        del self.reports["player"]["common_probe"]
        with self.assertRaises(ValueError):
            comparison.compare(self.root, self.reports)


if __name__ == "__main__":
    unittest.main()
