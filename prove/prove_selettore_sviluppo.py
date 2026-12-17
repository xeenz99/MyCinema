"""Casi conservativi del prototipo; non sostituiscono la CI end-to-end."""
import unittest

from prove.selettore_sviluppo import GRUPPI, seleziona


class ProveSelettoreSviluppo(unittest.TestCase):
    def assert_gruppi(self, piano, presenti, assenti=()):
        for gruppo in presenti:
            self.assertTrue(piano[gruppo], gruppo)
        for gruppo in assenti:
            self.assertFalse(piano[gruppo], gruppo)

    def assert_full(self, piano, completa=False):
        self.assertTrue(piano["full"])
        self.assertEqual(piano["completa"], completa)
        self.assert_gruppi(piano, GRUPPI)

    def test_storico_mirato_conserva_dati(self):
        for file in ("core/visti.py", "prove/prove_storico_jellyfin.py",
                     "prove/prove_reset_visti.py", "prove/prove_riconciliazione_serie.py"):
            with self.subTest(file=file):
                p = seleziona([file])
                self.assertFalse(p["full"])
                self.assert_gruppi(p, ("sync", "lifecycle", "cleanup", "backup",
                                       "restore", "settings", "sqlite"),
                                   ("screen", "web", "giro", "adb"))

    def test_player_anche_browser_e_storico(self):
        for file in ("core/player.py", "prove/prove_player_sessione_web.py",
                     "prove/prove_passaggio_episodio.py"):
            with self.subTest(file=file):
                p = seleziona([file])
                self.assertFalse(p["full"])
                self.assert_gruppi(p, ("web", "giro", "sync", "lifecycle", "cleanup",
                                       "backup", "restore", "sqlite"))

    def test_accessi_e_profili_full_per_dipendenze_condivise(self):
        for file in ("core/credenziali.py", "core/profili.py", "core/ui_web.py",
                     "core/percorsi_profili.py", "prove/prove_sicurezza_ui_web.py"):
            with self.subTest(file=file):
                self.assert_full(seleziona([file]))

    def test_database_e_backup_applicativi_full(self):
        for file in ("core/archivio_db.py", "core/backup.py", "core/migrazione.py"):
            with self.subTest(file=file):
                self.assert_full(seleziona([file]))

    def test_modifica_sola_prova_backup_mirata(self):
        for file in ("prove/prove_backup.py", "prove/prove_ripristino.py",
                     "prove/prove_archivio_db.py"):
            with self.subTest(file=file):
                p = seleziona([file])
                self.assertFalse(p["full"])
                self.assert_gruppi(p, ("backup", "restore", "settings", "sqlite", "lifecycle"),
                                   ("screen", "web", "giro"))

    def test_ui_e_lingue_conservano_grafica(self):
        for file in ("ui_web/app.js", "ui_web/pagine.js", "ui_web/app.css",
                     "ui_web/traduzioni/en.json", "core/lingua.py", "ui/finestra.py"):
            with self.subTest(file=file):
                self.assert_full(seleziona([file]))

    def test_android_e_installer(self):
        self.assert_full(seleziona(["core/android.py"]))
        self.assert_full(seleziona(["android/app/build.gradle"]), completa=True)
        self.assert_full(seleziona(["installer/MyCinema.iss"]), completa=True)

    def test_misto_unisce_gruppi(self):
        p = seleziona(["core/visti.py", "prove/prove_raccolta.py"])
        self.assertFalse(p["full"])
        self.assert_gruppi(p, ("sync", "lifecycle", "cleanup", "collection", "sqlite"),
                           ("screen", "web", "giro"))
        self.assertEqual(p, seleziona(["prove/prove_raccolta.py", "core/visti.py"]))

    def test_ignoto_anche_misto(self):
        for file in ("core/nuovo.py", "prove/prove_nuovo.py", "ui/nuova.py",
                     "requisiti.txt", "lingue/nuova.json", "prove/selettore_sviluppo.py"):
            with self.subTest(file=file):
                self.assert_full(seleziona([file]))
                self.assert_full(seleziona(["core/visti.py", file]))

    def test_candidata_e_infrastruttura(self):
        for file in ("core/versione.py", "launcher.py", ".github/workflows/prove.yml"):
            self.assert_full(seleziona(["core/visti.py", file]), completa=True)

    def test_manual_e_base_non_valida(self):
        self.assert_full(seleziona(["core/visti.py"], manuale=True), completa=True)
        self.assert_full(seleziona(["core/visti.py"], base_valida=False), completa=True)
        self.assert_full(seleziona([]), completa=True)

    def test_documentazione_non_allarga_diff(self):
        self.assertEqual(seleziona(["core/visti.py", "docs/AUDIT_PROVE.md"]),
                         seleziona(["core/visti.py"]))
        p = seleziona(["docs/AUDIT_PROVE.md", "ROADMAP.md"])
        self.assertFalse(p["full"])
        self.assert_gruppi(p, (), GRUPPI)

    def test_percorsi_malformati_falliscono_in_sicurezza(self):
        for file in ("", "/core/visti.py", "core/../core/visti.py",
                     "core//visti.py", "core\\visti.py"):
            self.assert_full(seleziona([file]), completa=True)


if __name__ == "__main__":
    unittest.main()
