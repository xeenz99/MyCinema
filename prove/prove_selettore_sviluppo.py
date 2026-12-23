"""Regressioni di selezione CI, copertura e fallback per le candidate."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from prove.selettore_sviluppo import (
    GRUPPI, GRAFICA, aggiungi_gruppi, piano_git, percorsi_git, prove_selezionate, seleziona,
)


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

    def test_player_funzionale_e_storico_senza_edge(self):
        for file in ("prove/prove_player.py", "prove/prove_player_sessione_web.py",
                     "prove/prove_passaggio_episodio.py"):
            with self.subTest(file=file):
                p = seleziona([file])
                self.assertFalse(p["full"])
                self.assert_gruppi(p, ("web_security", "sync", "lifecycle", "cleanup",
                                       "backup", "restore", "sqlite"), GRAFICA)

    def test_player_applicativo_conserva_integrazione_pertinente(self):
        for file in ("core/player.py", "core/streaming.py"):
            p = seleziona([file])
            self.assertFalse(p["full"])
            self.assert_gruppi(p, ("web_security", "sync", "lifecycle", "cleanup", "sqlite"), GRAFICA)

    def test_accessi_e_profili_conservano_sicurezza_senza_grafica(self):
        for file in ("core/credenziali.py", "core/profili.py", "core/percorsi_profili.py"):
            with self.subTest(file=file):
                p = seleziona([file])
                self.assertFalse(p["full"])
                self.assert_gruppi(p, ("web_security", "web_tailscale", "lifecycle", "backup", "restore"), GRAFICA)
        self.assert_gruppi(seleziona(["prove/prove_sicurezza_ui_web.py"]), ("web_security",),
                           GRUPPI - {"web_security"})
        for file in ("core/ui_web.py", "core/ui_web_pagine.py"):
            self.assert_gruppi(seleziona([file]), ("web_security", "web_generi", "lifecycle"), GRAFICA)

    def test_database_e_backup_conservano_integrita_e_ripristino(self):
        for file in ("core/archivio_db.py", "core/backup.py", "core/migrazione.py"):
            with self.subTest(file=file):
                p = seleziona([file])
                self.assertFalse(p["full"])
                self.assert_gruppi(p, ("backup", "restore", "sqlite", "settings", "lifecycle"), GRAFICA)

    def test_tmdb_e_media_conservano_dati_e_funzioni_web(self):
        for file in ("core/archivio.py", "core/tmdb.py", "core/media.py", "core/identificazioni.py", "core/catalogo.py"):
            p = seleziona([file])
            self.assertFalse(p["full"])
            self.assert_gruppi(p, ("backup", "restore", "sqlite", "sync", "cleanup", "web_generi"), GRAFICA)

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
                     "ui_web/traduzioni/en.json", "core/lingua.py", "core/compiti.py"):
            with self.subTest(file=file):
                p = seleziona([file])
                self.assertFalse(p["full"])
                self.assert_gruppi(p, GRAFICA)
        self.assert_gruppi(seleziona(["ui_web/app.css"]), GRAFICA, ("web_security", "web_tailscale"))

    def test_android_e_installer(self):
        self.assert_gruppi(seleziona(["core/android.py"]), ("adb", "collection", "restore", "web_security"), GRAFICA)
        self.assert_full(seleziona(["android/app/build.gradle"]), completa=True)
        self.assert_full(seleziona(["installer/MyCinema.iss"]), completa=True)

    def test_misto_unisce_gruppi(self):
        p = seleziona(["core/visti.py", "prove/prove_raccolta.py"])
        self.assertFalse(p["full"])
        self.assert_gruppi(p, ("sync", "lifecycle", "cleanup", "collection", "sqlite"),
                           ("screen", "web", "giro"))
        self.assertEqual(p, seleziona(["prove/prove_raccolta.py", "core/visti.py"]))

    def test_ignoto_anche_misto(self):
        for file in ("core/nuovo.py", "prove/prove_nuovo.py", "strumenti/nuovo.py",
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

    def test_gruppi_manuali_solo_aggiuntivi(self):
        iniziale = seleziona(["core/visti.py"])
        p = aggiungi_gruppi(iniziale, "web_security,web_security")
        self.assert_gruppi(p, ("web_security", "sync", "restore"), GRAFICA)
        self.assertEqual(p, aggiungi_gruppi(p, ""))
        self.assert_gruppi(aggiungi_gruppi(p, "web"), ("web", "screen", "web_security"))
        with self.assertRaises(ValueError):
            aggiungi_gruppi(p, "-sync")
        self.assert_full(aggiungi_gruppi(seleziona([], manuale=True), "web_security"), completa=True)

    def test_motivi_selezione_non_modificano_piano(self):
        from prove.selettore_sviluppo import motivi_selezione
        percorsi = ["core/visti.py", "docs/AUDIT_PROVE.md"]
        piano = seleziona(percorsi)
        prima = piano.copy()
        motivi = motivi_selezione(percorsi, piano)
        self.assertEqual(piano, prima)
        self.assertEqual(set(motivi), {g for g in GRUPPI if piano[g]})
        self.assertEqual(motivi["sync"], ["core/visti.py"])
        completo = motivi_selezione(["unknown.py"], seleziona(["unknown.py"]))
        self.assertEqual(set(completo), GRUPPI)
        self.assertTrue(all("full-plan" in cause for cause in completo.values()))
        extra = aggiungi_gruppi(piano, "adb")
        self.assertEqual(motivi_selezione(percorsi, extra)["adb"],
                         ["additional-group-or-dependency"])

    def test_confronto_componenti_solo_diagnostica(self):
        from prove.selettore_sviluppo import confronto_componenti
        percorsi = ["ui_web/app.js", "core/visti.py", "docs/AUDIT_PROVE.md"]
        piano = seleziona(percorsi)
        prima = piano.copy()
        rapporto = confronto_componenti(percorsi, piano)
        self.assertEqual(piano, prima)
        self.assertEqual(rapporto["mode"], "shadow-only")
        self.assertEqual(rapporto["excluded_groups"], [])
        self.assertEqual(rapporto["paths"]["ui_web/app.js"]["category"], "shared")
        self.assertEqual(rapporto["paths"]["core/visti.py"]["category"], "registered")
        self.assertNotIn("docs/AUDIT_PROVE.md", rapporto["paths"])
        self.assertEqual(set(rapporto["active_groups"]), {g for g in GRUPPI if piano[g]})
        for percorso in ("unknown.py", "core/versione.py"):
            rapporto = confronto_componenti([percorso], seleziona([percorso]))
            self.assertEqual(rapporto["paths"][percorso]["category"], "fallback")
            self.assertEqual(set(rapporto["active_groups"]), GRUPPI)

    def test_confronto_ast_funzioni_e_fallback(self):
        from prove.selettore_sviluppo import confronto_ast, confronto_ast_git
        prima = "import os\ndef a(): return 1\ndef b(): return 2\n"
        dopo = prima.replace("return 1", "return 3")
        self.assertEqual(confronto_ast(prima, dopo),
                         {"category": "functions", "changed": ["a"],
                          "added": [], "removed": []})
        self.assertEqual(confronto_ast(prima, prima + "# comment\n")["changed"], [])
        self.assertEqual(confronto_ast(prima, dopo.replace("import os", "import sys"))["category"], "broad")
        self.assertEqual(confronto_ast(prima, "def a(): return 1")["removed"], ["b"])
        self.assertEqual(confronto_ast(prima, prima + "def c(): pass\n")["added"], ["c"])
        self.assertEqual(confronto_ast(prima, "def broken(")["category"], "fallback")
        self.assertEqual(confronto_ast(prima, prima + "def a(): pass\n")["category"], "fallback")
        self.assertEqual(confronto_ast("class A: pass", "class A: x = 1")["category"], "broad")
        self.assertEqual(confronto_ast_git(None, None, ["core/visti.py"])["core/visti.py"]["category"], "fallback")

    def test_dipendenze_funzioni_transitive_e_vecchi_chiamanti(self):
        from prove.selettore_sviluppo import confronto_ast, dipendenze_funzioni
        prima = "def a(): return 1\ndef b(): return a()\ndef c(): return b()\ndef d(): return 0\n"
        dopo = prima.replace("return 1", "return 2")
        rapporto = confronto_ast(prima, dopo)
        self.assertEqual(dipendenze_funzioni(prima, dopo, rapporto)["affected"],
                         ["a", "b", "c"])
        dopo = prima.replace("def a(): return 1\n", "")
        self.assertEqual(dipendenze_funzioni(prima, dopo, confronto_ast(prima, dopo))["affected"],
                         ["a", "b", "c"])
        self.assertEqual(dipendenze_funzioni(prima, "def broken(", confronto_ast(prima, "def broken("))["category"],
                         "fallback")
        self.assertEqual(dipendenze_funzioni(prima, prima, confronto_ast(prima, prima))["affected"], [])

    def test_dipendenze_moduli_shadow_vecchie_e_transitive(self):
        from prove.selettore_sviluppo import dipendenze_moduli_shadow, dipendenze_moduli_git
        prima = {"core.a": "def f(): pass", "core.b": "from .a import f as g",
                 "prove.prove_b": "import core.b", "core.c": "import os"}
        dopo = dict(prima, **{"core.b": "import os"})
        esito = dipendenze_moduli_shadow(prima, dopo, {"core.a"})
        self.assertEqual(esito["affected"], ["core.a", "core.b", "prove.prove_b"])
        self.assertEqual(esito["tests"], ["prove.prove_b"])
        self.assertEqual(dipendenze_moduli_shadow({}, {"core.a": "def broken("}, {"core.a"})["category"], "fallback")
        self.assertEqual(dipendenze_moduli_git(None, None, ["core/a.py"])["category"], "fallback")

    def test_simboli_shadow_import_esplicito_transitivo(self):
        from prove.selettore_sviluppo import riferimenti_simboli_shadow
        prima = {"core.a": "def f(): return 1\ndef g(): return 2",
                 "core.b": "from core.a import f as x, g\ndef b(): return x()\ndef c(): return g()",
                 "core.c": "from core.b import b\ndef d(): return b()"}
        dopo = dict(prima, **{"core.a": prima["core.a"].replace("return 1", "return 3")})
        self.assertEqual(riferimenti_simboli_shadow(prima, dopo, {"core.a"})["affected"],
                         ["core.a.f", "core.b.b", "core.c.d"])
        dopo["core.b"] = "def b(): pass"
        self.assertEqual(riferimenti_simboli_shadow(prima, dopo, {"core.a"})["affected"],
                         ["core.a.f", "core.b.b", "core.c.d"])
        self.assertEqual(riferimenti_simboli_shadow(prima, {"core.a": "def broken("}, {"core.a"})["category"], "fallback")

    def test_simboli_shadow_relativi_e_qualificati(self):
        from prove.selettore_sviluppo import riferimenti_simboli_shadow
        prima = {"core.a": "def f(): return 1\ndef g(): return 2",
                 "core.b": "from .a import f as x\ndef b(): return x()",
                 "core.c": "import core.a as a\ndef c(): return a.f()\ndef other(): return a.g()",
                 "core.d": "import core.a\ndef d(): return core.a.f()",
                 "core.e": "from . import a\ndef e(): return a.f()"}
        dopo = dict(prima, **{"core.a": prima["core.a"].replace("return 1", "return 3")})
        self.assertEqual(riferimenti_simboli_shadow(prima, dopo, {"core.a"})["affected"],
                         ["core.a.f", "core.b.b", "core.c.c", "core.d.d", "core.e.e"])
        dopo = dict(prima)
        del dopo["core.a"]
        esito = riferimenti_simboli_shadow(prima, dopo, {"core.a"})
        self.assertEqual(esito["broad_modules"], ["core.a"])
        self.assertIn("core.c.other", esito["affected"])

    def test_simboli_shadow_ridefinizioni_callback(self):
        from prove.selettore_sviluppo import riferimenti_simboli_shadow
        prima = {"core.a": "def f(): return 1",
                 "core.b": "from core.a import f\ndef usa(f): return f()",
                 "core.c": "def usa(callback): return callback()",
                 "core.d": "from core.a import f\ndef usa():\n f = None\n return f",
                 "core.e": "from core.a import f\ndef usa(): return f()"}
        dopo = dict(prima, **{"core.a": "def f(): return 2"})
        esito = riferimenti_simboli_shadow(prima, dopo, {"core.a"})
        self.assertEqual(esito["ambiguous_modules"], ["core.b", "core.c", "core.d"])

    def test_simboli_shadow_pacchetti_export(self):
        from prove.selettore_sviluppo import riferimenti_simboli_shadow
        prima = {"core": "from .a import f",
                 "core.a": "def f(): return 1",
                 "core.b": "from core.a import f\n__all__ = ['f']",
                 "core.c": "from core.a import f\ndef usa(): return f()",
                 "core.d": "from core.a import f"}
        dopo = dict(prima, **{"core.a": "def f(): return 2"})
        esito = riferimenti_simboli_shadow(prima, dopo, {"core.a"})
        self.assertEqual(esito["ambiguous_modules"], ["core", "core.b", "core.d"])

    def test_simboli_shadow_ambiguita(self):
        from prove.selettore_sviluppo import riferimenti_simboli_shadow
        prima = {"core.a": "def f(): return 1",
                 "core.b": "def outer():\n def inner(): return 1\n return inner()",
                 "core.c": "def usa(obj): return getattr(obj, 'f')",
                 "core.d": "from core.a import *",
                 "core.e": "def semplice(): return 1"}
        dopo = dict(prima, **{"core.a": "def f(): return 2"})
        esito = riferimenti_simboli_shadow(prima, dopo, {"core.a"})
        self.assertEqual(esito["ambiguous_modules"], ["core.b", "core.c", "core.d"])

    def test_simboli_shadow_import_locale_isolato(self):
        from prove.selettore_sviluppo import riferimenti_simboli_shadow
        prima = {"core.a": "def f(): return 1",
                 "core.b": "def usa():\n from core.a import f as x\n return x()\ndef altro(x): return x()"}
        dopo = dict(prima, **{"core.a": "def f(): return 2"})
        esito = riferimenti_simboli_shadow(prima, dopo, {"core.a"})
        self.assertEqual(esito["affected"], ["core.a.f", "core.b.usa"])

    def test_metodi_shadow_omonimi_e_chiamanti(self):
        from prove.selettore_sviluppo import metodi_classi_shadow
        prima = {"core.a": "class A:\n def f(self): return 1\n def g(self): return self.f()\nclass B:\n def f(self): return 2\nclass C(A): pass"}
        dopo = {"core.a": prima["core.a"].replace("return 1", "return 3")}
        esito = metodi_classi_shadow(prima, dopo, {"core.a"})
        self.assertEqual(esito["changed"], ["core.a.A.f"])
        self.assertEqual(esito["affected"], ["core.a.A.f", "core.a.A.g"])
        self.assertIn("core.a.C", esito["ambiguous_classes"])
        self.assertEqual(metodi_classi_shadow(prima, {"core.a": "def broken("}, {"core.a"})["category"], "fallback")

    def test_metodi_shadow_struttura_ereditarieta_chiamante(self):
        from prove.selettore_sviluppo import metodi_classi_shadow
        prima = {"core.a": "class A:\n x = 1\n def f(self): return self.x\nclass B(A):\n def g(self): return 2\ndef caller(): return A.f(None)"}
        dopo = {"core.a": prima["core.a"].replace("x = 1", "x = 3")}
        esito = metodi_classi_shadow(prima, dopo, {"core.a"})
        self.assertEqual(esito["structural_classes"], ["core.a.A"])
        self.assertEqual(esito["affected"], ["core.a.A.f", "core.a.B.g"])
        self.assertIn("core.a.caller", esito["external_callers"])

    def test_metodi_shadow_ereditarieta_importata(self):
        from prove.selettore_sviluppo import metodi_classi_shadow
        prima = {"core.a": "class A:\n def f(self): return 1",
                 "core.b": "from core.a import A as Base\nclass B(Base):\n def g(self): return 2",
                 "core.c": "import core.a as src\nclass C(src.A):\n def h(self): return 3"}
        dopo = dict(prima, **{"core.a": prima["core.a"].replace("return 1", "return 4")})
        esito = metodi_classi_shadow(prima, dopo, {"core.a"})
        self.assertEqual(esito["affected"], ["core.a.A.f", "core.b.B.g", "core.c.C.h"])
        self.assertIn("instance-binding", esito["unresolved"])

    def test_diagnostica_shadow_isola_errori_e_misura(self):
        import io
        from contextlib import redirect_stdout
        from prove.selettore_sviluppo import diagnostica_shadow

        def guasto():
            raise RuntimeError("private diagnostic detail")

        output = io.StringIO()
        with redirect_stdout(output):
            diagnostica_shadow("Broken shadow", guasto)
            diagnostica_shadow("Next shadow", lambda: {"category": "ok"})
        testo = output.getvalue()
        self.assertIn('"category": "fallback"', testo)
        self.assertIn('"error_type": "RuntimeError"', testo)
        self.assertNotIn("private diagnostic detail", testo)
        self.assertIn('Next shadow: {"category": "ok"}', testo)
        self.assertRegex(testo, r"Broken shadow elapsed_ms: \d+\.\d")
        self.assertRegex(testo, r"Next shadow elapsed_ms: \d+\.\d")

    def test_metodi_shadow_riusa_simboli(self):
        from unittest.mock import patch
        from prove.selettore_sviluppo import metodi_classi_shadow, riferimenti_simboli_shadow
        prima = {"core.a": "class A:\n def f(self): return 1"}
        dopo = {"core.a": "class A:\n def f(self): return 2"}
        simboli = riferimenti_simboli_shadow(prima, dopo, {"core.a"})
        atteso = metodi_classi_shadow(prima, dopo, {"core.a"})
        with patch("prove.selettore_sviluppo.riferimenti_simboli_shadow",
                   side_effect=AssertionError("duplicate analysis")):
            self.assertEqual(metodi_classi_shadow(prima, dopo, {"core.a"},
                                                  simboli=simboli), atteso)

    def test_git_batch_shadow_risposta_incompleta(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        from prove.selettore_sviluppo import dipendenze_moduli_git
        for dati in (b"missing\n", b"abc blob 99\nx\n", b"abc blob 1\nx\nextra"):
            with self.subTest(dati=dati), patch(
                    "prove.selettore_sviluppo.subprocess.run",
                    side_effect=[SimpleNamespace(stdout=b"core/a.py\x00"),
                                 SimpleNamespace(stdout=dati)]) as run:
                esito = dipendenze_moduli_git("a" * 40, "b" * 40, ["core/a.py"])
                self.assertEqual(esito["category"], "fallback")
                self.assertEqual(run.call_count, 2)

    def test_shadow_collisioni_import_modulo(self):
        from prove.selettore_sviluppo import riferimenti_simboli_shadow
        for binding in ("f = other", "del f", "from core.b import f"):
            with self.subTest(binding=binding):
                snapshot = {"core.a": "def f(): return 1",
                            "core.c": "from core.a import f\n" + binding + "\ndef g(): return f()"}
                esito = riferimenti_simboli_shadow(snapshot, snapshot, {"core.a"})
                self.assertIn("core.c", esito["ambiguous_modules"])
        snapshot = {"core.a": "def f(): return 1",
                    "core.c": "from core.a import f\ndef g(): return f()"}
        dopo = dict(snapshot, **{"core.a": "def f(): return 2"})
        esito = riferimenti_simboli_shadow(snapshot, dopo, {"core.a"})
        self.assertNotIn("core.c", esito["ambiguous_modules"])
        self.assertIn("core.c.g", esito["affected"])

    def test_shadow_import_condizionali_e_binding_non_name(self):
        from prove.selettore_sviluppo import riferimenti_simboli_shadow
        prima = {
            "core.a": "def f(): return 1",
            "core.b": "if cond:\n from core.a import f\ndef usa(): return f()",
            "core.c": "def usa():\n if cond:\n  from core.a import f\n return f()",
            "core.d": "from core.a import f\ndef f(): return 0\ndef usa(): return f()",
            "core.e": "from core.a import f\nclass f: pass\ndef usa(): return f()",
            "core.f": "from core.a import f\ndef usa():\n try: pass\n except Exception as f: pass\n return f()",
            "core.g": "from core.a import f\ndef usa(v):\n match v:\n  case f: pass\n return f()",
            "core.h": "from core.a import f\ndef usa(v):\n match v:\n  case {'x': _, **f}: pass\n return f()",
            "core.i": "from core.a import f\ndef usa(): return f()",
        }
        dopo = dict(prima, **{"core.a": "def f(): return 2"})
        esito = riferimenti_simboli_shadow(prima, dopo, {"core.a"})
        self.assertEqual(esito["category"], "explicit-symbol-evidence")
        self.assertEqual(esito["ambiguous_modules"],
                         ["core.b", "core.c", "core.d", "core.e", "core.f", "core.g", "core.h"])
        self.assertIn("core.i.usa", esito["affected"])

    def test_shadow_cache_ast_preserva_evidenze(self):
        import ast
        from functools import lru_cache
        from prove.selettore_sviluppo import riferimenti_simboli_shadow, metodi_classi_shadow
        prima = {"core.a": "class A:\n def f(self): return 1",
                 "core.b": "def g(): return 0"}
        dopo = dict(prima, **{"core.a": "class A:\n def f(self): return 2"})
        modificati = {"core.a"}
        parse = lru_cache(maxsize=256)(ast.parse)
        simboli = riferimenti_simboli_shadow(prima, dopo, modificati, parse=parse)
        metodi = metodi_classi_shadow(prima, dopo, modificati, simboli=simboli, parse=parse)
        self.assertEqual(simboli, riferimenti_simboli_shadow(prima, dopo, modificati))
        self.assertEqual(metodi, metodi_classi_shadow(prima, dopo, modificati))
        self.assertEqual(parse.cache_info().misses, 3)
        self.assertEqual(parse.cache_info().hits, 5)
        parse.cache_clear()
        self.assertEqual(parse.cache_info().currsize, 0)

    def test_git_batch_shadow_due_revisioni(self):
        from types import SimpleNamespace
        from prove.selettore_sviluppo import dipendenze_moduli_git, dipendenze_moduli_shadow
        prima = {"core.a": "def f():\n    return 'è'\n", "core.b": ""}
        dopo = dict(prima, **{"core.a": "def f():\n    return 'à'\n"})
        def batch(snapshot):
            blobs = [s.encode("utf-8") for s in snapshot.values()]
            return b"".join(b"a" * 40 + b" blob " + str(len(b)).encode() + b"\n" + b + b"\n"
                            for b in blobs)
        tree = b"core/a.py\x00core/b.py\x00"
        with patch("prove.selettore_sviluppo.subprocess.run", side_effect=[
                SimpleNamespace(stdout=tree), SimpleNamespace(stdout=batch(prima)),
                SimpleNamespace(stdout=tree), SimpleNamespace(stdout=batch(dopo))]) as run:
            esito = dipendenze_moduli_git("a" * 40, "b" * 40, ["core/a.py"])
        atteso = dipendenze_moduli_shadow(prima, dopo, {"core.a"})
        self.assertNotEqual(esito["category"], "fallback")
        self.assertEqual({k: esito[k] for k in atteso}, atteso)
        self.assertEqual(run.call_count, 4)
        self.assertEqual(run.call_args_list[1].args[0], ["git", "cat-file", "--batch"])
        self.assertEqual(run.call_args_list[3].args[0], ["git", "cat-file", "--batch"])
        self.assertIn("symbols", esito)
        self.assertIn("methods", esito)

    def test_git_shadow_budget_condiviso(self):
        from types import SimpleNamespace
        from prove.selettore_sviluppo import dipendenze_moduli_git
        with patch("prove.selettore_sviluppo.time.monotonic",
                   side_effect=[0, 0, 45, 60]), patch(
                       "prove.selettore_sviluppo.subprocess.run",
                       side_effect=[SimpleNamespace(stdout=b""),
                                    SimpleNamespace(stdout=b"")]) as run:
            esito = dipendenze_moduli_git("a" * 40, "b" * 40, ["core/a.py"])
        self.assertEqual(esito["category"], "fallback")
        self.assertEqual(run.call_count, 2)
        self.assertEqual([call.kwargs["timeout"] for call in run.call_args_list],
                         [30, 15])

    def test_git_shadow_timeout_subprocess(self):
        from prove.selettore_sviluppo import dipendenze_moduli_git
        with patch("prove.selettore_sviluppo.subprocess.run",
                   side_effect=subprocess.TimeoutExpired(["git"], 30)) as run:
            esito = dipendenze_moduli_git("a" * 40, "b" * 40, ["core/a.py"])
        self.assertEqual(esito, {"category": "fallback", "affected": [], "tests": []})
        self.assertEqual(run.call_count, 1)

    def test_shadow_git_reale_e_cache_operativa(self):
        from prove.selettore_sviluppo import (
            dipendenze_moduli_git, dipendenze_moduli_shadow,
            riferimenti_simboli_shadow, metodi_classi_shadow,
        )
        prima = {"core.a": "class A:\n def f(self): return 'è'\n",
                 "core.b": "def g(): return 0\n"}
        dopo = dict(prima, **{"core.a": "class A:\n def f(self): return 'à'\n"})
        with tempfile.TemporaryDirectory() as cartella:
            root = Path(cartella)
            def git(*args):
                return subprocess.check_output(
                    ["git", "-c", "user.name=Prova", "-c",
                     "user.email=prova@example.invalid", *args],
                    cwd=root, stderr=subprocess.PIPE, timeout=30,
                ).decode("utf-8").strip()
            def commit(snapshot):
                for modulo, sorgente in snapshot.items():
                    file = root / (modulo.replace(".", "/") + ".py")
                    file.parent.mkdir(parents=True, exist_ok=True)
                    file.write_text(sorgente, encoding="utf-8")
                git("add", "-A")
                git("commit", "-m", "fixture")
                return git("rev-parse", "HEAD")
            git("init", "-q")
            base, head = commit(prima), commit(dopo)
            run_reale = subprocess.run
            def run_locale(*args, **kwargs):
                return run_reale(*args, cwd=root, **kwargs)
            cache = []
            def metodi_misurati(*args, **kwargs):
                parse = kwargs["parse"]
                prima_cache = parse.cache_info()
                risultato = metodi_classi_shadow(*args, **kwargs)
                cache.append((parse, prima_cache, parse.cache_info()))
                return risultato
            with patch("prove.selettore_sviluppo.subprocess.run",
                       side_effect=run_locale) as run, patch(
                           "prove.selettore_sviluppo.metodi_classi_shadow",
                           side_effect=metodi_misurati):
                esito = dipendenze_moduli_git(base, head, ["core/a.py"])
                self.assertEqual(run.call_count, 4)
            self.assertEqual(len(cache), 1)
            parse, prima_cache, dopo_cache = cache[0]
            self.assertEqual(prima_cache.misses, 3)
            self.assertEqual(dopo_cache.misses, prima_cache.misses)
            self.assertGreater(dopo_cache.hits, prima_cache.hits)
            self.assertEqual(parse.cache_info().currsize, 0)
            atteso = dipendenze_moduli_shadow(prima, dopo, {"core.a"})
            self.assertNotEqual(esito["category"], "fallback")
            self.assertEqual({k: esito[k] for k in atteso}, atteso)
            simboli = riferimenti_simboli_shadow(prima, dopo, {"core.a"})
            self.assertEqual(esito["symbols"], simboli)
            self.assertEqual(esito["methods"], metodi_classi_shadow(
                prima, dopo, {"core.a"}, simboli=simboli))

    def test_shadow_scarta_ultima_fase_fuori_budget(self):
        from types import SimpleNamespace
        from prove.selettore_sviluppo import dipendenze_moduli_git
        with patch("prove.selettore_sviluppo.time.monotonic",
                   side_effect=[0, 0, 0, 0, 0, 0, 61]), patch(
                       "prove.selettore_sviluppo.subprocess.run",
                       return_value=SimpleNamespace(stdout=b"")), patch(
                           "prove.selettore_sviluppo.dipendenze_moduli_shadow",
                           return_value={"category": "shadow"}), patch(
                               "prove.selettore_sviluppo.riferimenti_simboli_shadow",
                               return_value={}), patch(
                                   "prove.selettore_sviluppo.metodi_classi_shadow",
                                   return_value={}) as metodi:
            esito = dipendenze_moduli_git("a" * 40, "b" * 40, ["core/a.py"])
        metodi.assert_called_once()
        self.assertEqual(esito, {"category": "fallback", "affected": [], "tests": []})

    def test_shadow_worker_timeout_e_risposta(self):
        import json
        from prove.selettore_sviluppo import modulo_shadow_limitato
        args = ("a" * 40, "b" * 40, ["core/a.py"])
        with patch("prove.selettore_sviluppo.subprocess.Popen") as popen:
            processo = popen.return_value.__enter__.return_value
            processo.returncode = 0
            processo.communicate.return_value = (b'{"category":"shadow"}', b"")
            self.assertEqual(modulo_shadow_limitato(*args), {"category": "shadow"})
            self.assertEqual(processo.communicate.call_args.kwargs["timeout"], 60)
            self.assertEqual(json.loads(processo.communicate.call_args.args[0]), list(args))
            processo.communicate.return_value = (b'[]', b"")
            self.assertEqual(modulo_shadow_limitato(*args)["category"], "fallback")

    def test_shadow_worker_interruzione_reale(self):
        import sys
        from prove.selettore_sviluppo import modulo_shadow_limitato
        popen_reale = subprocess.Popen
        def processo_lento(cmd, **kwargs):
            if "--module-shadow-worker" not in cmd:
                return popen_reale(cmd, **kwargs)
            processo = popen_reale([sys.executable, "-c", "import time; time.sleep(30)"],
                                   **kwargs)
            comunica = processo.communicate
            def comunica_breve(*args, **kw):
                self.assertEqual(kw["timeout"], 60)
                kw["timeout"] = 0.5
                return comunica(*args, **kw)
            processo.communicate = comunica_breve
            return processo
        with patch("prove.selettore_sviluppo.subprocess.Popen",
                   side_effect=processo_lento):
            esito = modulo_shadow_limitato("a" * 40, "b" * 40, ["core/a.py"])
        self.assertEqual(esito, {"category": "fallback", "error_type": "TimeoutExpired"})

    def test_shadow_worker_termina_anche_figlio(self):
        import sys
        import tempfile
        import time
        from pathlib import Path
        from prove.selettore_sviluppo import modulo_shadow_limitato
        popen_reale = subprocess.Popen
        with tempfile.TemporaryDirectory() as cartella:
            pronto = Path(cartella) / "ready"
            sopravvissuto = Path(cartella) / "survived"
            figlio = ("import pathlib,sys,time; "
                      "pathlib.Path(sys.argv[1]).touch(); time.sleep(4); "
                      "pathlib.Path(sys.argv[2]).touch()")
            padre = ("import subprocess,sys,time; "
                     "subprocess.Popen([sys.executable,'-c',sys.argv[1],*sys.argv[2:]]); "
                     "time.sleep(30)")
            def processo_lento(cmd, **kwargs):
                if "--module-shadow-worker" not in cmd:
                    return popen_reale(cmd, **kwargs)
                processo = popen_reale([sys.executable, "-c", padre, figlio,
                                        str(pronto), str(sopravvissuto)], **kwargs)
                comunica = processo.communicate
                def comunica_breve(*args, **kw):
                    self.assertEqual(kw["timeout"], 60)
                    limite = time.monotonic() + 3
                    while not pronto.exists() and time.monotonic() < limite:
                        time.sleep(0.02)
                    kw["timeout"] = 0.2
                    return comunica(*args, **kw)
                processo.communicate = comunica_breve
                return processo
            with patch("prove.selettore_sviluppo.subprocess.Popen",
                       side_effect=processo_lento):
                esito = modulo_shadow_limitato("a" * 40, "b" * 40, ["core/a.py"])
            self.assertEqual(esito, {"category": "fallback", "error_type": "TimeoutExpired"})
            self.assertTrue(pronto.exists(), "child did not start")
            time.sleep(4.2)
            self.assertFalse(sopravvissuto.exists(), "child survived worker timeout")

    def test_shadow_worker_segnala_errore_pulizia(self):
        import os
        from prove.selettore_sviluppo import modulo_shadow_limitato
        with patch("prove.selettore_sviluppo.subprocess.Popen") as popen:
            processo = popen.return_value.__enter__.return_value
            processo.pid = 12345
            processo.communicate.side_effect = subprocess.TimeoutExpired(["worker"], 60)
            target = ("prove.selettore_sviluppo.subprocess.run" if os.name == "nt"
                      else "prove.selettore_sviluppo.os.killpg")
            with patch(target, side_effect=OSError("cleanup failed")):
                esito = modulo_shadow_limitato("a" * 40, "b" * 40, ["core/a.py"])
            processo.kill.assert_called_once()
            processo.wait.assert_called_once_with(timeout=5)
        self.assertEqual(esito, {"category": "fallback", "error_type": "ProcessTreeCleanupFailed"})

    def test_shadow_git_reale_diff_misto_e_piano_invariato(self):
        from prove.selettore_sviluppo import (
            confronto_ast_git, confronto_web_git, dipendenze_moduli_git,
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def git(*args):
                return subprocess.check_output(
                    ["git", "-c", "user.name=Prova", "-c",
                     "user.email=prova@example.invalid", *args],
                    cwd=root, stderr=subprocess.PIPE, timeout=30,
                ).decode("utf-8").strip()
            def write(path, content):
                file = root / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(content, encoding="utf-8")
            git("init", "-q")
            write("core/player.py", "def play():\n return 1\n")
            write("prove/prove_player.py", "from core.player import play\n")
            write("ui_web/app.js", "function api() { return 1; }\n")
            write("ui_web/app.css", ".bp { color: red; }\n")
            git("add", "-A")
            git("commit", "-m", "base")
            base = git("rev-parse", "HEAD")
            write("core/player.py", "def play():\n return 2\n")
            write("ui_web/app.js", "function api() { return 2; }\n")
            write("ui_web/app.css", ".bp { color: blue; }\n")
            git("add", "-A")
            git("commit", "-m", "head")
            head = git("rev-parse", "HEAD")
            write("core/player.py", "def unrelated():\n return 3\n")
            piano, percorsi = piano_git(base, head, cwd=root)
            self.assertEqual(set(percorsi), {"core/player.py", "ui_web/app.js", "ui_web/app.css"})
            self.assertEqual(piano, seleziona(percorsi))
            run_real = subprocess.run
            def run_local(*args, **kwargs):
                return run_real(*args, cwd=root, **kwargs)
            with patch("prove.selettore_sviluppo.subprocess.run", side_effect=run_local):
                ast_report = confronto_ast_git(base, head, percorsi)
                modules = dipendenze_moduli_git(base, head, percorsi)
                web = confronto_web_git(base, head, percorsi)
            self.assertEqual(ast_report["core/player.py"]["changed"], ["play"])
            self.assertIn("prove.prove_player", modules["tests"])
            self.assertIn("api", web["ui_web/app.js"]["shared_candidates"])
            self.assertIn(".bp", web["ui_web/app.css"]["shared_candidates"])
            self.assertTrue(all(not report["excluded_groups"] for report in web.values()))
            self.assertEqual(piano_git(base, head, cwd=root), (piano, percorsi))

    def test_a8_confronto_revisioni_singole_e_miste(self):
        from time import perf_counter
        from statistics import median
        from prove.selettore_sviluppo import (
            confronto_ast_git, confronto_web_git, dipendenze_moduli_git,
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def git(*args):
                return subprocess.check_output(
                    ["git", "-c", "user.name=Prova", "-c",
                     "user.email=prova@example.invalid", *args],
                    cwd=root, stderr=subprocess.PIPE, timeout=30,
                ).decode("utf-8").strip()
            def write(path, content):
                file = root / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(content, encoding="utf-8")
            git("init", "-q")
            write("core/player.py", "def play():\n return 1\n")
            write("prove/prove_player.py", "from core.player import play\n")
            write("ui_web/app.js", "function api() { return 1; }\n")
            write("ui_web/app.css", ".bp { color: red; }\n")
            git("add", "-A")
            git("commit", "-m", "base")
            base = git("rev-parse", "HEAD")
            write("core/player.py", "def play():\n return 2\n")
            write("ui_web/app.js", "function api() { return 2; }\n")
            write("ui_web/app.css", ".bp { color: blue; }\n")
            git("add", "-A")
            git("commit", "-m", "head")
            head = git("rev-parse", "HEAD")
            def measure(label, revision, paths):
                original, combined = [], []
                run_real = subprocess.run
                def sample(shadow):
                    start = perf_counter()
                    plan, changed = piano_git(base, revision, cwd=root)
                    if shadow:
                        with patch("prove.selettore_sviluppo.subprocess.run",
                                   side_effect=lambda *a, **kw: run_real(*a, cwd=root, **kw)):
                            confronto_ast_git(base, revision, changed)
                            dipendenze_moduli_git(base, revision, changed)
                            confronto_web_git(base, revision, changed)
                    return (perf_counter() - start) * 1000, plan, changed
                for repeat in range(3):
                    pair = {}
                    for shadow in (False, True) if repeat % 2 == 0 else (True, False):
                        pair[shadow] = sample(shadow)
                    self.assertEqual(pair[False][1:], pair[True][1:])
                    self.assertEqual(set(pair[False][2]), set(paths))
                    original.append(pair[False][0])
                    combined.append(pair[True][0])
                print(f"A8 {label}: original_ms={median(original):.1f} combined_ms={median(combined):.1f} paired_delta_ms={median([b-a for a,b in zip(original,combined)]):.1f}", flush=True)
            for paths in (["core/player.py"], ["ui_web/app.js"], ["ui_web/app.css"]):
                with self.subTest(paths=paths):
                    git("checkout", "--detach", base)
                    git("checkout", head, "--", *paths)
                    git("commit", "-m", "single")
                    single = git("rev-parse", "HEAD")
                    plan, changed = piano_git(base, single, cwd=root)
                    self.assertEqual(changed, paths)
                    self.assertEqual(plan, seleziona(paths))
                    run_real = subprocess.run
                    with patch("prove.selettore_sviluppo.subprocess.run",
                               side_effect=lambda *a, **kw: run_real(*a, cwd=root, **kw)):
                        if paths[0].endswith(".py"):
                            self.assertEqual(confronto_ast_git(base, single, changed)[paths[0]]["changed"], ["play"])
                            self.assertIn("prove.prove_player", dipendenze_moduli_git(base, single, changed)["tests"])
                        else:
                            report = confronto_web_git(base, single, changed)[paths[0]]
                            self.assertIn("api" if paths[0].endswith(".js") else ".bp", report["shared_candidates"])
                            self.assertEqual(report["excluded_groups"], [])
                    self.assertEqual(piano_git(base, single, cwd=root), (plan, changed))
                    measure(paths[0], single, paths)
            git("checkout", "--detach", head)
            write("core/player.py", "def unrelated():\n return 3\n")
            piano, percorsi = piano_git(base, head, cwd=root)
            self.assertEqual(set(percorsi), {"core/player.py", "ui_web/app.js", "ui_web/app.css"})
            self.assertEqual(piano, seleziona(percorsi))
            run_real = subprocess.run
            def run_local(*args, **kwargs):
                return run_real(*args, cwd=root, **kwargs)
            with patch("prove.selettore_sviluppo.subprocess.run", side_effect=run_local):
                ast_report = confronto_ast_git(base, head, percorsi)
                modules = dipendenze_moduli_git(base, head, percorsi)
                web = confronto_web_git(base, head, percorsi)
            self.assertEqual(ast_report["core/player.py"]["changed"], ["play"])
            self.assertIn("prove.prove_player", modules["tests"])
            self.assertIn("api", web["ui_web/app.js"]["shared_candidates"])
            self.assertIn(".bp", web["ui_web/app.css"]["shared_candidates"])
            self.assertTrue(all(not report["excluded_groups"] for report in web.values()))
            self.assertEqual(piano_git(base, head, cwd=root), (piano, percorsi))
            measure("mixed", head, percorsi)

    def test_web_shadow_git_reale_revisioni_immutabili(self):
        from prove.selettore_sviluppo import confronto_web_git
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def git(*args):
                return subprocess.check_output(["git", "-C", tmp, *args], stderr=subprocess.STDOUT).decode().strip()
            git("init")
            git("config", "user.email", "test@example.invalid")
            git("config", "user.name", "Test")
            (root / "ui_web").mkdir()
            js = root / "ui_web" / "app.js"
            css = root / "ui_web" / "app.css"
            js.write_text("function api() {\n return 1;\n}\n", encoding="utf-8")
            css.write_text(".bp { color: red; }\n", encoding="utf-8")
            git("add", ".")
            git("commit", "-m", "base")
            base = git("rev-parse", "HEAD")
            js.write_text("function api() {\n return 2;\n}\n", encoding="utf-8")
            css.write_text(".bp { color: blue; }\n", encoding="utf-8")
            git("add", ".")
            git("commit", "-m", "head")
            head = git("rev-parse", "HEAD")
            js.write_text("function unrelated() {}\n", encoding="utf-8")
            run_real = subprocess.run
            def run_in_repo(*args, **kwargs):
                return run_real(*args, cwd=tmp, **kwargs)
            with patch("prove.selettore_sviluppo.subprocess.run", side_effect=run_in_repo):
                report = confronto_web_git(base, head, ["ui_web/app.js", "ui_web/app.css", "ui_web/pagine.js"])
            self.assertEqual(report["ui_web/app.js"]["shared_candidates"], ["api"])
            self.assertEqual(report["ui_web/app.css"]["anchors"], [".bp"])
            self.assertEqual(report["ui_web/pagine.js"]["category"], "fallback")
            for evidence in report.values():
                self.assertEqual(evidence["excluded_groups"], [])

    def test_web_shadow_ancore_e_fallback(self):
        from prove.selettore_sviluppo import confronto_web_shadow
        casi = [
            ("ui_web/pagine.js", "P.uscite = async () => 1;", "P.uscite = async () => 2;", ["uscite"]),
            ("ui_web/app.js", "function player() { return 1; }", "function player() { return 2; }", ["player"]),
            ("ui_web/app.css", ".hero { color: red; }", ".hero { color: blue; }", [".hero"]),
            ("ui_web/app.js", "function player() {\n  return 1;\n}", "function player() {\n  return 2;\n}", []),
        ]
        for percorso, prima, dopo, ancore in casi:
            with self.subTest(percorso=percorso, ancore=ancore):
                esito = confronto_web_shadow(percorso, prima, dopo)
                self.assertEqual(esito["category"], "broad")
                self.assertEqual(esito["anchors"], ancore)
                self.assertEqual(esito["excluded_groups"], [])
        self.assertEqual(confronto_web_shadow("ui_web/app.js", None, "")["category"], "fallback")
        self.assertEqual(confronto_web_shadow("ui_web/index.html", "", "")["category"], "fallback")
        self.assertEqual(confronto_web_shadow("ui_web/app.css", "x", "x")["category"], "unchanged")

    def test_ast_shadow_budget_finale(self):
        from prove.selettore_sviluppo import confronto_ast_git
        with patch("prove.selettore_sviluppo.time.monotonic", side_effect=[0, 0, 0, 31, 31]), \
             patch("prove.selettore_sviluppo.subprocess.run") as run:
            run.return_value = subprocess.CompletedProcess([], 0, stdout=b"def f(): pass")
            esito = confronto_ast_git("a" * 40, "b" * 40, ["core/a.py", "core/b.py"])
            self.assertEqual(esito["core/a.py"]["category"], "fallback")
            self.assertEqual(esito["core/b.py"]["category"], "fallback")
            self.assertEqual(run.call_count, 2)

    def test_web_shadow_git_snapshot_e_fallback(self):
        from prove.selettore_sviluppo import confronto_web_git
        base, head = "a" * 40, "b" * 40
        percorso = "ui_web/pagine.js"
        with patch("prove.selettore_sviluppo.subprocess.run") as run:
            run.side_effect = [
                subprocess.CompletedProcess([], 0, stdout=b"P.uscite = () => 1;"),
                subprocess.CompletedProcess([], 0, stdout=b"P.uscite = () => 2;"),
            ]
            esito = confronto_web_git(base, head, [percorso, "core/player.py"])
            self.assertEqual(esito[percorso]["anchors"], ["uscite"])
            self.assertEqual(esito[percorso]["excluded_groups"], [])
            self.assertEqual(set(esito), {percorso})
            self.assertEqual([c.args[0] for c in run.call_args_list],
                             [["git", "show", f"{base}:{percorso}"],
                              ["git", "show", f"{head}:{percorso}"]])
            run.reset_mock()
            self.assertEqual(confronto_web_git("bad", head, [percorso])[percorso]["category"], "fallback")
            run.assert_not_called()
            run.side_effect = subprocess.TimeoutExpired(["git"], 10)
            self.assertEqual(confronto_web_git(base, head, [percorso])[percorso]["category"], "fallback")

    def test_web_shadow_modifiche_interne_e_condivise(self):
        from prove.selettore_sviluppo import confronto_web_shadow
        for percorso, prima, dopo, ancora in [
            ("ui_web/app.js", "function api() {\n  return 1;\n}", "function api() {\n  return 2;\n}", "api"),
            ("ui_web/app.css", ".bp {\n color: red;\n}", ".bp {\n color: blue;\n}", ".bp"),
        ]:
            with self.subTest(percorso=percorso):
                esito = confronto_web_shadow(percorso, prima, dopo)
                self.assertEqual(esito["anchors"], [])
                self.assertIn(ancora, esito["nearby_anchors"])
                self.assertIn(ancora, esito["shared_candidates"])
                self.assertEqual(esito["category"], "broad")
                self.assertEqual(esito["excluded_groups"], [])
        esito = confronto_web_shadow("ui_web/app.js", "function player() {}\nlet x = 1;", "function player() {}\nlet x = 2;")
        self.assertIn("player", esito["nearby_anchors"])
        self.assertEqual(esito["category"], "broad")
        self.assertEqual(esito["excluded_groups"], [])

    def test_shadow_worker_reale_senza_modifiche_python(self):
        from prove.selettore_sviluppo import modulo_shadow_limitato
        self.assertEqual(modulo_shadow_limitato("a" * 40, "b" * 40, ["README.md"]),
                         {"category": "no-python-change", "affected": [], "tests": []})

    def test_shadow_riferimenti_indiretti_catena_e_ciclo(self):
        from prove.selettore_sviluppo import riferimenti_simboli_shadow
        prima = {
            "core.a": "def f():\n    return 1\n",
            "core.b": "from core.a import f as origine\ndef ponte():\n    return origine()\n",
            "core.c": "from core.b import ponte\ndef finale():\n    return ponte()\ndef ciclo():\n    return finale()\n",
            "core.d": "def estranea():\n    return 0\n",
        }
        dopo = dict(prima, **{"core.a": "def f():\n    return 2\n"})
        esito = riferimenti_simboli_shadow(prima, dopo, {"core.a"})
        self.assertEqual(esito["category"], "explicit-symbol-evidence")
        self.assertEqual(set(esito["affected"]),
                         {"core.a.f", "core.b.ponte", "core.c.finale", "core.c.ciclo"})
        # A cycle must terminate without losing reachable callers.
        prima["core.c"] += "\ndef finale():\n    return ponte() + ciclo()\n"
        dopo["core.c"] = prima["core.c"]
        esito = riferimenti_simboli_shadow(prima, dopo, {"core.a"})
        self.assertEqual(set(esito["affected"]),
                         {"core.a.f", "core.b.ponte", "core.c.finale", "core.c.ciclo"})

    def test_shadow_riferimenti_indiretti_ambigui(self):
        from prove.selettore_sviluppo import riferimenti_simboli_shadow
        prima = {
            "core.a": "def f():\n    return 1\n",
            "core.b": "from core.a import f\n__all__ = ['f']\n",
            "core.c": "from core.b import *\ndef ponte():\n    return f()\n",
            "core.d": "import core.a as a\ndef dinamica():\n    return getattr(a, 'f')()\n",
        }
        dopo = dict(prima, **{"core.a": "def f():\n    return 2\n"})
        esito = riferimenti_simboli_shadow(prima, dopo, {"core.a"})
        self.assertEqual(esito["category"], "explicit-symbol-evidence")
        self.assertTrue({"core.b", "core.c", "core.d"} <= set(esito["ambiguous_modules"]))
        self.assertTrue({"dynamic", "star-import", "reexport"} <= set(esito["unresolved"]))

    def test_web_shadow_scarto_risultato_tardivo(self):
        from types import SimpleNamespace
        from prove.selettore_sviluppo import confronto_web_git
        percorso = "ui_web/app.js"
        with patch("prove.selettore_sviluppo.time.monotonic",
                   side_effect=[0, 1, 2, 3, 31]), patch(
                       "prove.selettore_sviluppo.subprocess.run",
                       return_value=SimpleNamespace(stdout=b"function f() {}")), patch(
                       "prove.selettore_sviluppo.confronto_web_shadow",
                       return_value={"category": "anchors", "anchors": ["f"]}) as analisi:
            esito = confronto_web_git("a" * 40, "b" * 40, [percorso])
        analisi.assert_called_once()
        self.assertEqual(esito[percorso],
                         {"category": "fallback", "anchors": [], "excluded_groups": []})

    def test_documentazione_non_allarga_diff(self):
        self.assertEqual(seleziona(["core/visti.py", "docs/AUDIT_PROVE.md"]),
                         seleziona(["core/visti.py"]))
        for file in ("MAPPA_PROGETTO.md", "ROADMAP-DETTAGLI-19-12-2026.md"):
            self.assertEqual(seleziona(["core/visti.py", file]),
                             seleziona(["core/visti.py"]))
            self.assertFalse(seleziona([file])["full"])
        self.assertTrue(seleziona(["unknown.md"])["full"])
        p = seleziona(["docs/AUDIT_PROVE.md", "ROADMAP.md"])
        self.assertFalse(p["full"])
        self.assert_gruppi(p, (), GRUPPI)

    def test_percorsi_malformati_falliscono_in_sicurezza(self):
        for file in ("", "/core/visti.py", "core/../core/visti.py",
                     "core//visti.py", "core\\visti.py"):
            self.assert_full(seleziona([file]), completa=True)

    def test_diff_git_reale_singolo_misto_ignoto_candidata_e_rinomina(self):
        with tempfile.TemporaryDirectory() as cartella:
            root = Path(cartella)

            def git(*args):
                return subprocess.check_output(
                    ["git", "-c", "user.name=Prova", "-c",
                     "user.email=prova@example.invalid", *args],
                    cwd=root, stderr=subprocess.PIPE, timeout=30,
                ).decode("utf-8").strip()

            def scrivi(nome, testo):
                file = root / nome
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(testo, encoding="utf-8")

            def commit():
                git("add", "-A")
                git("commit", "-m", "fixture")
                return git("rev-parse", "HEAD")

            git("init", "-q")
            scrivi("prove/prove_storico_jellyfin.py", "base")
            scrivi("prove/prove_raccolta.py", "base")
            base = commit()
            scrivi("prove/prove_storico_jellyfin.py", "modifica")
            singolo = commit()
            p, file = piano_git(base, singolo, cwd=root)
            self.assertEqual(file, ["prove/prove_storico_jellyfin.py"])
            self.assertEqual(p, seleziona(file))
            self.assertFalse(p["full"])
            scrivi("prove/prove_raccolta.py", "modifica")
            misto = commit()
            p, file = piano_git(base, misto, cwd=root)
            self.assertFalse(p["full"])
            self.assert_gruppi(p, ("sync", "collection", "cleanup"))
            self.assert_full(piano_git(misto, base, cwd=root)[0], completa=True)
            scrivi("prove/prove_nuovo.py", "ignoto")
            ignoto = commit()
            self.assert_full(piano_git(base, ignoto, cwd=root)[0])
            scrivi("core/versione.py", "candidata")
            candidata = commit()
            self.assert_full(piano_git(ignoto, candidata, cwd=root)[0], completa=True)
            self.assert_full(piano_git(base, singolo, completa=True, cwd=root)[0], completa=True)
            git("mv", "prove/prove_nuovo.py", "prove/prove_reset_visti.py")
            rinomina = commit()
            file = percorsi_git(candidata, rinomina, cwd=root)
            self.assertCountEqual(file, ["prove/prove_nuovo.py", "prove/prove_reset_visti.py"])
            self.assert_full(piano_git(candidata, rinomina, cwd=root)[0])

    def test_diff_non_valido_non_seleziona_parziale(self):
        with patch("prove.selettore_sviluppo.subprocess.run",
                   side_effect=subprocess.CalledProcessError(1, ["git"])):
            self.assert_full(piano_git("a" * 40, "b" * 40)[0], completa=True)
        self.assert_full(piano_git("0" * 40, "b" * 40)[0], completa=True)

    def test_diff_git_output_corrotto_impone_suite_completa(self):
        for output in (b"core/player.py", b"core/player.py\x00\xff\x00"):
            with self.subTest(output=output):
                with patch("prove.selettore_sviluppo.subprocess.run", side_effect=[
                    subprocess.CompletedProcess([], 0, stdout=b"", stderr=b""),
                    subprocess.CompletedProcess([], 0, stdout=output, stderr=b""),
                ]):
                    piano, percorsi = piano_git("a" * 40, "b" * 40)
                self.assert_full(piano, completa=True)
                self.assertEqual(percorsi, [])

    def test_a9_script_integrazione_non_duplicati_in_piano_mirato(self):
        from prove.selettore_sviluppo import SCRIPT_GRUPPI
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "prove").mkdir()
            (root / "core").mkdir()
            (root / "core" / "player.py").write_text("pass", encoding="utf-8")
            modules = {m for names in SCRIPT_GRUPPI.values() for m in names}
            for module in modules:
                (root / "prove" / (module + ".py")).write_text(
                    'from core import player\nif __name__ == "__main__": pass\n',
                    encoding="utf-8")
            for group, names in SCRIPT_GRUPPI.items():
                with self.subTest(group=group):
                    plan = {g: g == group for g in GRUPPI}
                    plan["full"] = False
                    plan["web_security"] = group == "web_security"
                    _, scripts = prove_selezionate(["core/player.py"], plan, root)
                    expected = {"prove." + m for m in modules - names}
                    if group == "web_security":
                        expected.add("prove.prove_diagnostica")
                    self.assertCountEqual(scripts, expected)

    def test_unitari_dipendenze_transitive_e_script_senza_duplicati(self):
        with tempfile.TemporaryDirectory() as cartella:
            radice = Path(cartella)
            unitario = '\nimport unittest\nclass Test(unittest.TestCase): pass\nif __name__ == "__main__": pass\n'
            script = '\nif __name__ == "__main__": pass\n'
            file = {
                "core/streaming.py": "from core import player\n",
                "core/player.py": "from . import streaming\n",
                "prove/prove_player.py": "from core.player import gestore" + unitario,
                "prove/prove_ripresa_episodio.py": "def leggi():\n    from core import player" + unitario,
                "prove/prove_backup.py": "from core import streaming" + unitario,
                "prove/prove_sincronia.py": "from core import player" + script,
                "prove/prove_centro_controllo.py": "from core import streaming" + script,
                "prove/prove_diagnostica.py": script,
                "prove/prove_player_sessione_web.py": unitario,
                "prove/prove_sintassi.py": unitario,
                "prove/prove_launcher.py": unitario,
                "prove/prove_accessibilita_web.py": 'CSS = "app.css"' + unitario,
            }
            for nome, testo in file.items():
                percorso = radice / nome
                percorso.parent.mkdir(parents=True, exist_ok=True)
                percorso.write_text(testo, encoding="utf-8")

            percorsi = ["core/streaming.py"]
            piano = seleziona(percorsi)
            unitari, script_extra = prove_selezionate(percorsi, piano, radice)
            self.assertCountEqual(unitari, (
                "prove.prove_player", "prove.prove_ripresa_episodio",
                "prove.prove_player_sessione_web", "prove.prove_sintassi",
            ))
            self.assertCountEqual(script_extra, ("prove.prove_centro_controllo", "prove.prove_diagnostica"))
            self.assert_gruppi(piano, ("backup", "sync"), GRAFICA)

            grafica = ["ui_web/app.css"]
            piano = seleziona(grafica)
            unitari, script_extra = prove_selezionate(grafica, piano, radice)
            self.assertEqual(unitari, ["prove.prove_accessibilita_web"])
            self.assertEqual(script_extra, [])
            self.assert_gruppi(piano, GRAFICA, ("web_security",))

            completo, script_extra = prove_selezionate([], seleziona([], manuale=True), radice)
            self.assertCountEqual(completo, [f.replace("/", ".").removesuffix(".py")
                                            for f, t in file.items() if "unittest.TestCase" in t])
            self.assertEqual(script_extra, [])

    def test_piano_reale_lotto2_senza_grafica_e_con_prove_dati(self):
        radice = Path(__file__).resolve().parents[1]
        percorsi = ["core/archivio.py", "core/tmdb.py", "core/ui_web_pagine.py", "core/streaming.py", "core/player.py"]
        piano = seleziona(percorsi)
        unitari, script = prove_selezionate(percorsi, piano, radice)
        self.assertFalse(piano["full"])
        self.assert_gruppi(piano, ("sync", "backup", "restore", "sqlite", "web_security", "web_generi"), GRAFICA)
        self.assertTrue({"prove.prove_archivio", "prove.prove_identificazione_tmdb", "prove.prove_ripresa_episodio",
                         "prove.prove_storico_jellyfin", "prove.prove_player_sessione_web"} <= set(unitari))
        self.assertIn("prove.prove_catalogo", script)
        self.assertNotIn("prove.prove_sicurezza_ui_web", script)  # eseguita dallo step web_security
        self.assertNotIn("prove.prove_backup", unitari)  # eseguita dallo step backup

    def test_candidata_conserva_tutti_gli_unitari_e_i_gruppi(self):
        radice = Path(__file__).resolve().parents[1]
        piano = seleziona(["core/versione.py"])
        self.assert_full(piano, completa=True)
        unitari, script = prove_selezionate(["core/versione.py"], piano, radice)
        attesi = []
        for file in (radice / "prove").glob("prove_*.py"):
            testo = file.read_text(encoding="utf-8-sig")
            if ("unittest.TestCase" in testo or "unittest.main(" in testo) and '__name__ == "__main__"' in testo:
                attesi.append(f"prove.{file.stem}")
        self.assertCountEqual(unitari, attesi)
        self.assertIn("prove.prove_backup", unitari)
        self.assertIn("prove.prove_unisci_foto_web", unitari)
        self.assertEqual(script, [])


if __name__ == "__main__":
    unittest.main()
