"""Trasferimenti sintetici. Nessun telefono, file personale o programma ADB."""

import unittest
import hashlib
import pathlib
import shutil
import subprocess
import tempfile
from unittest.mock import patch

from core import sincronizza


class ProveRipresaAndroid(unittest.TestCase):
    def setUp(self):
        self.remoti = {"esterno.part": 4, "prova.bin.part": 7}
        self.comandi = []
        self.registro = set()
        self.impronte = {}
        self.hash = 'a' * 64
        self.conferma = True

        def sostituisci(modulo, nome, **opzioni):
            modifica = patch.object(modulo, nome, **opzioni)
            self.addCleanup(modifica.stop)
            return modifica.start()

        sostituisci(sincronizza, "elenco_locale", return_value={"prova.bin": (8, "sorgente")})
        sostituisci(sincronizza, "elenco_remoto", return_value=self.remoti)
        sostituisci(sincronizza, "copiati_prima", return_value=self.registro)
        sostituisci(sincronizza, "_impronte_registro", return_value=self.impronte)
        sostituisci(sincronizza, "_sha_locale", return_value=self.hash)
        self.sha_remota = sostituisci(sincronizza, "_sha_remota", return_value=self.hash)
        def salva(seriale, cartella, dati):
            self.registro.clear()
            self.registro.update(dati)
        sostituisci(sincronizza, "_salva_copiati", side_effect=salva)
        sostituisci(sincronizza, "_limite", return_value=None)
        sostituisci(sincronizza.android, "id_stabile", return_value="simulato")
        sostituisci(sincronizza.android, "shell", side_effect=self.comando)
        self.dimensione = sostituisci(sincronizza, "_dimensione_remota", return_value=8)
        self.copia = sostituisci(sincronizza, "_push")

    def comando(self, comando, *args, **kwargs):
        self.comandi.append(comando)
        if "mv " in comando and self.conferma:
            self.remoti["prova.bin"] = 8
            return "completato"
        return ""

    def avvia(self, **opzioni):
        return sincronizza.sincronizza("simulato", "pc", "/prova", log=lambda *_: None,
                                      controlla_altrove=False, controlla_spazio=False, specchio=True, **opzioni)

    def test_interruzione_e_ripresa_senza_duplicati(self):
        self.copia.side_effect = [OSError("Cavo scollegato"), None]
        self.assertEqual(self.avvia()["copiati"], 0)
        self.assertFalse(self.registro)
        primo = self.copia.call_args.args[2]
        self.assertRegex(primo, r"^/prova/\.mycinema-[0-9a-f]{32}\.part$")
        self.assertEqual([c for c in self.comandi if c.startswith("rm ")], [f"rm -f '{primo}'"])
        self.assertEqual(self.avvia()["byte"], 8)
        self.assertNotEqual(primo, self.copia.call_args.args[2])
        self.assertEqual(self.avvia()["copiati"], 0)
        self.assertEqual(self.copia.call_count, 2)
        self.assertEqual(self.registro, {"prova.bin"})
        for comando in self.comandi:
            self.assertNotIn("esterno.part", comando)
            self.assertNotIn("prova.bin.part", comando)

    def test_f25_12_wifi_lost_requeues_on_usb(self):
        import threading
        import shlex
        payloads = {"large": b"abcdefgh", "small": b"xyz"}
        pending, published, attempts = {}, {}, []
        barrier = threading.Barrier(2, timeout=5)
        def push(serial, local, remote, **kwargs):
            attempts.append((serial, local))
            if len(attempts) <= 2:
                barrier.wait()
            if serial == "wifi":
                raise OSError("synthetic link loss")
            pending[remote] = payloads[local]
        def shell(cmd, serial, **kwargs):
            if "mv -n " in cmd:
                words = shlex.split(cmd.split("mv -n ", 1)[1])
                temp, final = words[:2]
                self.assertNotIn(final, published)
                published[final] = pending.pop(temp)
                return "completato"
            return ""
        def digest(serial, remote, stop):
            return hashlib.sha256(pending[remote]).hexdigest()
        self.copia.side_effect = push
        with patch.object(sincronizza, "elenco_locale", return_value={
                "large.bin": (8, "large"), "small.bin": (3, "small")}), \
             patch.object(sincronizza, "elenco_remoto", return_value={}), \
             patch.object(sincronizza.android, "shell", side_effect=shell), \
             patch.object(sincronizza, "_dimensione_remota",
                          side_effect=lambda serial, remote, **kw: len(pending[remote])), \
             patch.object(sincronizza, "_sha_locale",
                          side_effect=lambda local, stop: hashlib.sha256(payloads[local]).hexdigest()), \
             patch.object(sincronizza, "_sha_remota", side_effect=digest):
            result = self.avvia(seriali_extra=["wifi"])
        self.assertEqual(result["copiati"], 2)
        self.assertEqual(result["byte"], 11)
        self.assertEqual(published, {"/prova/large.bin": payloads["large"],
                                     "/prova/small.bin": payloads["small"]})
        self.assertCountEqual(attempts, [("simulato", "large"), ("wifi", "small"),
                                         ("simulato", "small")])
        self.assertEqual(self.registro, {"large.bin", "small.bin"})
        self.assertFalse(pending)

    def test_f25_12_poco_spazio_copia_prima_le_priorita_e_lascia_la_riserva(self):
        gb = 1024 ** 3
        file = {"grande.bin": (6, "g"), "dopo.bin": (5, "d"), "prossimo.bin": (5, "p"), "piccolo.bin": (2, "s")}
        ordine = ["prossimo.bin", "grande.bin", "dopo.bin", "piccolo.bin"]
        righe = []

        def giro(libero):
            self.copia.reset_mock()
            self.registro.clear()
            righe.clear()
            with patch.object(sincronizza, "elenco_locale", return_value=file), \
                 patch.object(sincronizza, "elenco_remoto", return_value={}), \
                 patch.object(sincronizza, "spazio_libero", return_value=libero), \
                 patch("core.telefono_scelta.scegli", return_value=(set(file), ordine)), \
                 patch.object(sincronizza, "_dimensione_remota", side_effect=OSError("fine prova")):
                r = sincronizza.sincronizza("simulato", "pc", "/prova", log=righe.append, controlla_altrove=False,
                                            prossimi=3)
            return r["non_ci_stanno"], {c.args[1] for c in self.copia.call_args_list}
        # 8 byte oltre la riserva di 1 GB: il prossimo da vedere (5) e il piccolo (2); mai i più grandi per primi
        self.assertEqual(giro(gb + 8), (["grande.bin", "dopo.bin"], {"p", "s"}))
        self.assertTrue(any("grande.bin" in r and "spazio" in r for r in righe), righe)
        # sotto la riserva non parte nessuna copia e il registro non cambia
        self.assertEqual(giro(gb), (["prossimo.bin", "grande.bin", "dopo.bin", "piccolo.bin"], set()))
        self.assertFalse(self.registro)
        self.assertEqual(giro(gb + 18)[0], [])

    def test_copia_corta_non_sostituisce_il_file(self):
        self.dimensione.return_value = 7
        self.assertEqual(self.avvia()["copiati"], 0)
        self.assertFalse(any("mv " in c for c in self.comandi))
        self.assertFalse(self.registro)

    def test_senza_conferma_non_registra_il_successo(self):
        self.conferma = False
        self.assertEqual(self.avvia()["copiati_rel"], [])
        self.assertFalse(self.registro)


    def test_equal_size_unrelated_file_is_not_renamed(self):
        dim = 1024 * 1024
        self.remoti["altro.bin"] = dim
        self.registro.add("altro.bin")
        self.impronte["altro.bin"] = self.hash
        self.dimensione.return_value = dim
        with patch.object(sincronizza, "elenco_locale", return_value={"prova.bin": (dim, "sorgente")}):
            self.copia.side_effect = OSError("copy failed")
            result = self.avvia()
        self.copia.assert_called_once()
        self.assertEqual(result["copiati"], 0)
        self.assertIn("altro.bin", self.registro)
        self.assertFalse(any("mv -f '/prova/altro.bin'" in cmd for cmd in self.comandi))
        self.assertFalse(any(cmd.startswith("rm -f '/prova/altro.bin'") for cmd in self.comandi))

    def test_unconfirmed_mirror_deletion_preserves_registry(self):
        self.remoti["vecchio.bin"] = 8
        self.registro.add("vecchio.bin")
        self.impronte["vecchio.bin"] = self.hash
        with patch.object(sincronizza, "elenco_locale", return_value={}):
            result = self.avvia()
        self.assertEqual(result["tolti"], 0)
        self.assertIn("vecchio.bin", self.registro)
        self.assertTrue(any("rm -f '/prova/vecchio.bin'" in cmd for cmd in self.comandi))

    def test_confirmed_mirror_deletion_updates_registry(self):
        self.remoti["vecchio.bin"] = 8
        self.registro.add("vecchio.bin")
        self.impronte["vecchio.bin"] = self.hash
        def shell(cmd, *args, **kwargs):
            if "rm -f '/prova/vecchio.bin'" in cmd:
                self.remoti.pop("vecchio.bin")
                return "rimosso"
            return self.comando(cmd, *args, **kwargs)
        with patch.object(sincronizza, "elenco_locale", return_value={}), \
             patch.object(sincronizza.android, "shell", side_effect=shell):
            result = self.avvia()
        self.assertEqual(result["tolti"], 1)
        self.assertNotIn("vecchio.bin", self.registro)


    def test_unowned_destination_not_overwritten(self):
        self.remoti["prova.bin"] = 4
        self.assertEqual(self.avvia()["copiati"], 0)
        self.copia.assert_not_called()
        self.assertEqual(self.remoti["prova.bin"], 4)
        self.assertNotIn("prova.bin", self.registro)

    def test_watched_deletion_unconfirmed_and_unowned(self):
        from core import telefono_scelta
        self.remoti.update({"prova.bin": 8, "privato.bin": 8})
        self.registro.add("prova.bin")
        self.impronte["prova.bin"] = self.hash
        with patch.object(telefono_scelta, "da_togliere", return_value=["prova.bin", "privato.bin"]):
            result = self.avvia(togli_visti=True)
        self.assertEqual(result["tolti"], 0)
        self.assertIn("prova.bin", self.registro)
        self.assertFalse(any("privato.bin" in cmd for cmd in self.comandi))
        self.copia.assert_not_called()

    def test_watched_confirmed_not_recopied(self):
        from core import telefono_scelta
        self.remoti["prova.bin"] = 4
        self.registro.add("prova.bin")
        self.impronte["prova.bin"] = self.hash
        def shell(cmd, *args, **kwargs):
            if "rm -f '/prova/prova.bin'" in cmd:
                self.remoti.pop("prova.bin")
                return "rimosso"
            return self.comando(cmd, *args, **kwargs)
        with patch.object(telefono_scelta, "da_togliere", return_value=["prova.bin"]):
            with patch.object(sincronizza.android, "shell", side_effect=shell):
                result = self.avvia(togli_visti=True)
        self.assertEqual(result["tolti"], 1)
        self.assertNotIn("prova.bin", self.registro)
        self.copia.assert_not_called()

    def test_manual_replacement_preserved(self):
        self.remoti["vecchio.bin"] = 8
        self.impronte["vecchio.bin"] = self.hash
        self.registro.add("vecchio.bin")
        self.sha_remota.return_value = "b" * 64
        with patch.object(sincronizza, "elenco_locale", return_value={}):
            self.assertEqual(self.avvia()["tolti"], 0)
        self.assertIn("vecchio.bin", self.registro)
        self.assertFalse(any(cmd.startswith("rm ") for cmd in self.comandi))

    def test_legacy_path_not_authorized(self):
        self.remoti["vecchio.bin"] = 8
        self.registro.add("vecchio.bin")
        with patch.object(sincronizza, "elenco_locale", return_value={}):
            self.assertEqual(self.avvia()["tolti"], 0)
        self.assertFalse(any(cmd.startswith("rm ") for cmd in self.comandi))

    def test_wrong_copy_hash_not_published(self):
        self.sha_remota.return_value = "b" * 64
        self.assertEqual(self.avvia()["copiati"], 0)
        self.assertFalse(any("mv " in cmd for cmd in self.comandi))
        self.assertFalse(self.impronte)

    def test_hash_communication_error_preserves_file(self):
        self.remoti["vecchio.bin"] = 8
        self.impronte["vecchio.bin"] = self.hash
        self.registro.add("vecchio.bin")
        self.sha_remota.side_effect = OSError("disconnected")
        with patch.object(sincronizza, "elenco_locale", return_value={}):
            self.assertEqual(self.avvia()["tolti"], 0)
        self.assertIn("vecchio.bin", self.registro)
        self.assertFalse(any(cmd.startswith("rm ") for cmd in self.comandi))

    def test_failed_managed_replacement_not_reported_as_copy(self):
        self.remoti["prova.bin"] = 4
        self.impronte["prova.bin"] = self.hash
        self.registro.add("prova.bin")
        self.conferma = False
        result = self.avvia()
        self.assertEqual(result["copiati"], 0)
        self.assertEqual(result["copiati_rel"], [])
        self.assertEqual(result["copiati_info"], [])
        self.assertIn("prova.bin", self.registro)

    def test_only_owned_present_files_may_be_overwritten(self):
        # Ownership chooses the command: guarded replacement for our file, never-overwrite otherwise.
        def pubblicazione():
            [comando] = [c for c in self.comandi if "mv " in c]
            return ("sha256sum" in comando and "mv -f" in comando, "mv -n" in comando)
        self.assertEqual(self.avvia()["copiati"], 1)
        self.assertEqual(pubblicazione(), (False, True))
        self.comandi.clear()
        self.remoti["prova.bin"] = 4
        self.impronte["prova.bin"] = self.hash
        self.registro.add("prova.bin")
        self.assertEqual(self.avvia()["copiati"], 1)
        self.assertEqual(pubblicazione(), (True, False))

    def test_delete_communication_error_preserves_registry(self):
        self.remoti["vecchio.bin"] = 8
        self.impronte["vecchio.bin"] = self.hash
        self.registro.add("vecchio.bin")
        with patch.object(sincronizza, "elenco_locale", return_value={}):
            with patch.object(sincronizza, "_rimuovi_confermato", side_effect=OSError("disconnected")):
                self.assertEqual(self.avvia()["tolti"], 0)
        self.assertIn("vecchio.bin", self.registro)

    def test_remote_guard_rejects_late_replacement(self):
        self.remoti["vecchio.bin"] = 8
        self.impronte["vecchio.bin"] = self.hash
        self.registro.add("vecchio.bin")
        with patch.object(sincronizza, "elenco_locale", return_value={}):
            self.assertEqual(self.avvia()["tolti"], 0)
        cmd = next(c for c in self.comandi if "rm -f '/prova/vecchio.bin'" in c)
        self.assertIn("sha256sum", cmd)
        self.assertIn(self.hash, cmd)
        self.assertLess(cmd.index("sha256sum"), cmd.index("rm -f"))
        self.assertIn("vecchio.bin", self.registro)

class ProveGuardiaShell(unittest.TestCase):
    def test_real_shell_guard(self):
        shell = shutil.which("bash") or shutil.which("sh")
        self.assertIsNotNone(shell, "Shell required for guard integration test")
        with tempfile.TemporaryDirectory() as folder:
            p = pathlib.Path(folder) / "file.bin"
            p.write_bytes(b"original")
            expected = hashlib.sha256(b"original").hexdigest()
            # Git Bash accepts drive-letter paths with forward slashes.
            path = p.as_posix()
            cmd = sincronizza._guardia_impronta(path, expected) + " && rm -f " + sincronizza.q(path)
            p.write_bytes(b"modified")
            result = subprocess.run([shell, "-c", cmd], capture_output=True, timeout=30)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(p.read_bytes(), b"modified")
            p.write_bytes(b"original")
            result = subprocess.run([shell, "-c", cmd], capture_output=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(p.exists())

if __name__ == "__main__":
    unittest.main()
