"""Safety regressions for the visual shadow plan."""
import unittest
from unittest.mock import patch
from prove.selettore_visuale import ALL, piano_visuale, piano_visuale_git, suggerisci_mirate, candidato_visuale, modifiche_ordinarie, piano_mirato


class ProveSelettoreVisuale(unittest.TestCase):
    def test_git_status_rejects_non_modifications(self):
        for raw, expected in ((b"M\x00ROADMAP.md\x00", True),
                              (b"D\x00ROADMAP.md\x00", False),
                              (b"A\x00ROADMAP.md\x00", False),
                              (b"R100\x00old\x00ROADMAP.md\x00", False),
                              (b"M\x00other\x00", False),
                              (b"M\x00ROADMAP.md", False)):
            with self.subTest(raw=raw), patch(
                    "prove.selettore_visuale.subprocess.check_output", return_value=raw):
                self.assertEqual(modifiche_ordinarie("a", "b", ["ROADMAP.md"]), expected)

    def test_git_evidence_never_excludes(self):
        with patch("prove.selettore_visuale.percorsi_git", return_value=["ui_web/app.css"]), patch(
            "prove.selettore_visuale.confronto_web_git",
            return_value={"ui_web/app.css": {"anchors": [".player-web"]}}
        ), patch("prove.selettore_visuale.modifiche_ordinarie", return_value=True):
            plan = piano_visuale_git("a" * 40, "b" * 40)
            self.assertEqual(plan["groups"], list(ALL))
            self.assertIn("ui_web/app.css", plan["evidence"])
            self.assertEqual(plan["advisory_targets"], list(ALL))

    def test_git_failure_keeps_full_plan(self):
        with patch("prove.selettore_visuale.percorsi_git", side_effect=ValueError):
            plan = piano_visuale_git("", "")
            self.assertEqual(plan["groups"], list(ALL))
            self.assertEqual(plan["advisory_targets"], list(ALL))

    def test_advisory_union_and_shared_fallback(self):
        self.assertEqual(set(suggerisci_mirate(["core/player.py"])),
                         {"player", "home", "schede"})
        self.assertEqual(set(suggerisci_mirate(["core/player.py", "core/raccolta.py"])),
                         {"player", "home", "schede", "strumenti", "catalogo"})
        self.assertEqual(suggerisci_mirate(["core/player.py", "ui_web/app.js"]), list(ALL))
        self.assertEqual(piano_visuale(["core/player.py"])["groups"], list(ALL))

    def test_candidate_reuses_existing_selection(self):
        for paths in ([], [""], ["unknown"], ["ui_web/app.js"],
                      ["ui_web/app.css"], ["core/ui_web.py", "ui_web/app.css"],
                      ["prove/foto_web.py"], ["android/app/build.gradle"], ["core/player.py"], ["core/generi.py"], ["core/raccolta.py"]):
            with self.subTest(paths=paths):
                self.assertEqual(candidato_visuale(paths)["groups"], list(ALL))
        for paths in (["ROADMAP.md"], ["prove/prove_sintassi.py"]):
            with self.subTest(paths=paths):
                self.assertEqual(candidato_visuale(paths)["groups"], [])
                self.assertEqual(piano_visuale(paths)["groups"], list(ALL))

    def test_advisory_execution_preserves_responsive_and_shared(self):
        plan = piano_mirato(["core/player.py"])
        self.assertEqual(set(plan["modes"]), {
            "player", "home", "schede", "responsive-home", "responsive-schede",
            "native", "mutation-collection"})
        self.assertEqual(plan["shared"], ["giro"])
        self.assertFalse(plan["exclusive"])
        self.assertEqual(piano_mirato(["ui_web/app.css"])["modes"], list(ALL))
        self.assertIn("responsive-strumenti", piano_mirato(["core/raccolta.py"])["modes"])

    def test_unreviewed_test_and_document_paths_keep_full(self):
        for path in ("prove/prove_player.py", "docs/MAPPA_PROVE.md", "prove/prove_generi.py"):
            self.assertEqual(candidato_visuale([path])["groups"], list(ALL))
        self.assertEqual(candidato_visuale(["ROADMAP.md", "prove/prove_player.py"])["groups"], list(ALL))

    def test_fallback(self):
        for paths in ([], [""], ["ui_web/app.js"], ["ui_web/app.css"],
                      ["core/player.py"], ["unknown"], ["prove/foto_web.py"],
                      ["ui_web/app.js", "core/media.py"]):
            with self.subTest(paths=paths):
                self.assertEqual(piano_visuale(paths)["groups"], list(ALL))


if __name__ == "__main__":
    unittest.main()
