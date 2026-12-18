"""Prove del ritorno alla versione precedente: programma, dati e avviatore insieme."""
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import launcher  # noqa: E402
from core import percorsi_profili, profili, rollback  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.utente = Path(self.tmp.name) / "utente"
        self.dati = self.utente / "MyCinema"
        self.dati.mkdir(parents=True)
        self.inst = Path(self.tmp.name) / "Programmi" / "MyCinema"
        for v in ("1.7.8", "1.8.0-beta.1"):
            (self.inst / "versions" / v).mkdir(parents=True)
            (self.inst / "versions" / v / "MyCinema.exe").write_bytes(b"x")
        (self.inst / "MyCinemaLauncher.exe").write_bytes(b"x")
        (self.inst / "active.txt").write_text("1.8.0-beta.1\n1.7.8\n", encoding="utf-8")
        self.patches = [patch.dict(os.environ, {"LOCALAPPDATA": str(self.utente)}),
                        patch.object(rollback, "VERSIONE", "1.8.0-beta.1"),
                        patch.multiple(sys, frozen=True, create=True,
                                       executable=str(self.inst / "versions" / "1.8.0-beta.1" / "MyCinema.exe"))]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def migra(self, visti=None):
        """Profilo principale già migrato: archivi in profili/principale, vecchie copie nella cartella dati."""
        registro = profili._predefinito()
        registro["profili"][0]["dati_migrati"] = True
        (self.dati / "profili.json").write_text(json.dumps(registro), encoding="utf-8")
        cartella = self.dati / "profili" / "principale"
        cartella.mkdir(parents=True)
        vecchio = time.time() - 3600
        for nome, contenuto in (("visti.json", {"serie": {}, "film": {}}), ("da_vedere.json", [])):
            (self.dati / nome).write_text(json.dumps(contenuto), encoding="utf-8")
            os.utime(self.dati / nome, (vecchio, vecchio))
        (cartella / "visti.json").write_text(json.dumps(visti or {"serie": {"x": {"episodi": {"1x1": "oggi"}}}}),
                                             encoding="utf-8")
        (cartella / "da_vedere.json").write_text(json.dumps(["Dune"]), encoding="utf-8")
        (cartella / "sync_TEL.json").write_text(json.dumps(["a.mkv"]), encoding="utf-8")
        return cartella


class ProveStato(Base):
    def test_senza_avviatore_non_disponibile(self):
        (self.inst / "MyCinemaLauncher.exe").unlink()
        self.assertFalse(rollback.stato()["disponibile"])

    def test_disponibile_con_precedente(self):
        st = rollback.stato()
        self.assertTrue(st["disponibile"])
        self.assertEqual(st["precedente"], "1.7.8")

    def test_precedente_non_installata(self):
        (self.inst / "versions" / "1.7.8" / "MyCinema.exe").unlink()
        self.assertFalse(rollback.stato()["disponibile"])

    def test_trova_il_backup_pre_beta_giusto(self):
        base = Path(self.tmp.name) / "Backup"
        for nome, dest in (("Beta pre-release 1.8.0-beta.1 2026-12-14 10.00.00", "1.8.0-beta.1"),
                           ("Beta pre-release 1.8.0-beta.0 2026-12-01 10.00.00", "1.8.0-beta.0")):
            (base / nome / "MyCinema").mkdir(parents=True)
            (base / nome / "MyCinema" / "visti.json").write_text('{"serie": {}, "film": {}}', encoding="utf-8")
            (base / nome / "manifest-beta.json").write_text(json.dumps(
                {"tipo": "backup-pre-beta", "versione_corrente": "1.7.8", "versione_destinazione": dest}))
        from core import backup
        with patch.object(backup, "destinazione", return_value=str(base)):
            trovato = rollback.backup_pre_beta("1.8.0-beta.1")
        self.assertEqual(trovato["nome"], "Beta pre-release 1.8.0-beta.1 2026-12-14 10.00.00")


class ProveRitorno(Base):
    def test_ritorno_solo_programma_e_avviatore(self):
        cartella = self.migra()
        comando = rollback.torna_indietro(con_dati=False, log=lambda *_: None)
        self.assertEqual(comando, [str(self.inst / "MyCinemaLauncher.exe")])
        self.assertEqual(launcher.leggi_manifest(self.inst / "active.txt"), ("1.7.8", "1.8.0-beta.1"))
        # la versione precedente trova i dati più recenti dove li legge lei
        self.assertEqual(json.loads((self.dati / "visti.json").read_text()), json.loads((cartella / "visti.json").read_text()))
        self.assertEqual(json.loads((self.dati / "sync_TEL.json").read_text()), ["a.mkv"])
        copie = [p for p in self.dati.iterdir() if p.name.startswith("prima del ritorno")]
        self.assertEqual(len(copie), 1)
        self.assertEqual(json.loads((copie[0] / "visti.json").read_text()), {"serie": {}, "film": {}})
        self.assertTrue((self.dati / rollback.SEGNO_RITORNO).is_file())
        quando = json.loads((self.dati / rollback.SEGNO_RITORNO).read_text(encoding="utf-8"))["quando"]
        for nome in ("visti.json", "da_vedere.json", "sync_TEL.json"):
            self.assertLessEqual((self.dati / nome).stat().st_mtime, quando + 0.001)

    def test_versione_scelta_esplicitamente_viene_riabilitata(self):
        self.migra()
        launcher.segna_fallita("1.7.8")
        self.assertIn("1.7.8", launcher.leggi_fallite())
        rollback.torna_indietro(con_dati=False, log=lambda *_: None)
        self.assertNotIn("1.7.8", launcher.leggi_fallite())
        self.assertIn("1.8.0-beta.1", launcher.leggi_fallite())

    def test_manifest_in_sola_lettura_vale_la_scelta_per_utente(self):
        """Installazione in Programmi: active.txt non scrivibile, l'avviatore deve comunque partire dalla 1.7.8."""
        self.migra()
        vero_replace = os.replace

        def replace(a, b):
            if str(b).endswith("active.txt"):
                raise PermissionError("accesso negato")
            return vero_replace(a, b)

        with patch.object(rollback.os, "replace", side_effect=replace):
            rollback.torna_indietro(con_dati=False, log=lambda *_: None)
        self.assertEqual(launcher.leggi_manifest(self.inst / "active.txt"), ("1.8.0-beta.1", "1.7.8"))
        avviate = []

        def finto(exe, argomenti, extra=None):
            avviate.append(exe.parent.name)
            return type("P", (), {"wait": lambda self: 0, "returncode": 0})(), launcher.PRONTO

        with patch.object(launcher, "radice_installazione", return_value=self.inst), \
             patch.object(launcher, "_esegui", side_effect=finto), patch.object(launcher.sys, "argv", ["x"]):
            launcher.main()
        self.assertEqual(avviate, ["1.7.8"])
        # reinstallando la beta, l'avviatore la riprova
        exe = self.inst / "versions" / "1.8.0-beta.1" / "MyCinema.exe"
        os.utime(exe, (time.time() + 120,) * 2)
        (self.inst / "active.txt").write_text("1.8.0-beta.1\n1.7.8\n", encoding="utf-8")   # come fa l'installer
        avviate.clear()
        with patch.object(launcher, "radice_installazione", return_value=self.inst), \
             patch.object(launcher, "_esegui", side_effect=finto), patch.object(launcher.sys, "argv", ["x"]):
            launcher.main()
        self.assertEqual(avviate, ["1.8.0-beta.1"])

    def test_ritorno_con_dati_usa_il_backup_verificato(self):
        self.migra()
        from core import backup
        with patch.object(rollback, "backup_pre_beta", return_value={"nome": "Beta pre-release X", "creato": ""}), \
             patch.object(backup, "ripristina_mycinema") as ripristina:
            rollback.torna_indietro(con_dati=True, log=lambda *_: None)
        ripristina.assert_called_once_with("Beta pre-release X")
        self.assertFalse((self.dati / rollback.SEGNO_RITORNO).exists())   # niente esportazione: dati ripristinati

    def test_ritorno_con_dati_senza_backup_si_ferma_prima(self):
        with patch.object(rollback, "backup_pre_beta", return_value=None):
            with self.assertRaises(RuntimeError):
                rollback.torna_indietro(con_dati=True, log=lambda *_: None)
        self.assertEqual(launcher.leggi_manifest(self.inst / "active.txt"), ("1.8.0-beta.1", "1.7.8"))
        self.assertEqual(launcher.leggi_fallite(), {})


class ProveRiallineamento(Base):
    def test_riprende_solo_quello_cambiato_dopo_il_ritorno(self):
        cartella = self.migra()
        rollback.torna_indietro(con_dati=False, log=lambda *_: None)
        time.sleep(0.05)
        # la 1.7.8 segna un episodio: scrive nella cartella dati
        nuovo = {"serie": {"x": {"episodi": {"1x1": "oggi", "1x2": "domani"}}}}
        (self.dati / "visti.json").write_text(json.dumps(nuovo), encoding="utf-8")
        ripresi = rollback.riallinea_dopo_ritorno(log=lambda *_: None)
        self.assertEqual(ripresi, ["visti.json"])
        self.assertEqual(json.loads((cartella / "visti.json").read_text()), nuovo)
        self.assertEqual(json.loads((cartella / "da_vedere.json").read_text()), ["Dune"])   # non toccato
        copie = [p for p in cartella.iterdir() if p.name.startswith("prima del riallineamento")]
        self.assertEqual(len(copie), 1)
        self.assertFalse((self.dati / rollback.SEGNO_RITORNO).exists())
        self.assertEqual(rollback.riallinea_dopo_ritorno(log=lambda *_: None), [])   # una volta sola

    def test_senza_ritorno_non_tocca_nulla(self):
        cartella = self.migra()
        (self.dati / "visti.json").write_text(json.dumps({"vecchio": True}), encoding="utf-8")   # recente, ma nessun segno
        self.assertEqual(rollback.riallinea_dopo_ritorno(log=lambda *_: None), [])
        self.assertNotIn("vecchio", json.loads((cartella / "visti.json").read_text()))

    def test_file_rovinato_non_viene_ripreso(self):
        cartella = self.migra()
        rollback.torna_indietro(con_dati=False, log=lambda *_: None)
        time.sleep(0.05)
        (self.dati / "visti.json").write_text("{rotto", encoding="utf-8")
        self.assertEqual(rollback.riallinea_dopo_ritorno(log=lambda *_: None), [])
        self.assertIn("x", json.loads((cartella / "visti.json").read_text())["serie"])

    def prefs(self):
        (self.dati / "impostazioni.json").write_text(json.dumps({"cartella_media": "E:\\FILM"}), encoding="utf-8")
        (self.dati / "profili" / "principale" / "preferenze.json").write_text(
            json.dumps({"ntfy_attivo": True, "ntfy_argomento": "mycinema-tel"}), encoding="utf-8")

    def test_la_versione_precedente_ritrova_l_argomento_ntfy(self):
        self.migra()
        self.prefs()
        rollback.torna_indietro(con_dati=False, log=lambda *_: None)
        globale = json.loads((self.dati / "impostazioni.json").read_text())
        self.assertEqual((globale["ntfy_argomento"], globale["cartella_media"]), ("mycinema-tel", "E:\\FILM"))
        # torno sulla versione nuova senza che la precedente abbia cambiato nulla
        rollback.riallinea_dopo_ritorno(log=lambda *_: None)
        globale = json.loads((self.dati / "impostazioni.json").read_text())
        pref = json.loads((self.dati / "profili" / "principale" / "preferenze.json").read_text())
        self.assertNotIn("ntfy_argomento", globale)
        self.assertEqual(pref["ntfy_argomento"], "mycinema-tel")

    def test_impostazioni_cambiate_dalla_precedente_vengono_riprese(self):
        self.migra()
        self.prefs()
        rollback.torna_indietro(con_dati=False, log=lambda *_: None)
        time.sleep(0.05)
        globale = json.loads((self.dati / "impostazioni.json").read_text())
        globale["ntfy_attivo"] = False
        (self.dati / "impostazioni.json").write_text(json.dumps(globale), encoding="utf-8")
        rollback.riallinea_dopo_ritorno(log=lambda *_: None)
        pref = json.loads((self.dati / "profili" / "principale" / "preferenze.json").read_text())
        self.assertFalse(pref["ntfy_attivo"])


class ProveRipiegoAvviatore(Base):
    def test_stesso_elenco_di_archivi_personali(self):
        self.assertEqual(set(launcher.FILE_PERSONALI), set(percorsi_profili.FILE_PERSONALI))

    def test_ripiego_automatico_esporta_e_poi_si_riallinea(self):
        for giro in range(10):
            with self.subTest(esecuzione=giro + 1):
                self.utente = Path(self.tmp.name) / f"utente-ripiego-{giro}"
                self.dati = self.utente / "MyCinema"
                self.dati.mkdir(parents=True)
                with patch.dict(os.environ, {"LOCALAPPDATA": str(self.utente)}):
                    cartella = self.migra()
                    (self.dati / "impostazioni.json").write_text(json.dumps({"tema": "Scuro"}), encoding="utf-8")
                    (cartella / "preferenze.json").write_text(json.dumps({"ntfy_argomento": "mycinema-tel"}), encoding="utf-8")
                    copiati = launcher.esporta_dati_per_ripiego("1.8.0-beta.1", "1.7.8")
                    self.assertEqual(set(copiati), {"visti.json", "da_vedere.json", "sync_TEL.json", "preferenze.json",
                                                    "impostazioni.json"})
                    self.assertEqual(json.loads((self.dati / "impostazioni.json").read_text())["ntfy_argomento"], "mycinema-tel")
                    self.assertEqual(json.loads((self.dati / "da_vedere.json").read_text()), ["Dune"])
                    segno = json.loads((self.dati / launcher.SEGNO_RITORNO).read_text())["quando"]
                    for nome in copiati:
                        self.assertLessEqual((self.dati / nome).stat().st_mtime, segno + 0.001)
                    # Simula una modifica successiva della versione precedente in modo deterministico.
                    legacy = self.dati / "da_vedere.json"
                    legacy.write_text(json.dumps(["Dune", "Alien"]), encoding="utf-8")
                    os.utime(legacy, (segno + 10, segno + 10))
                    self.assertEqual(rollback.riallinea_dopo_ritorno(log=lambda *_: None),
                                     ["da_vedere.json", "impostazioni.json"])
                    self.assertEqual(json.loads((cartella / "da_vedere.json").read_text()), ["Dune", "Alien"])

    def test_ripiego_senza_profili_migrati_non_fa_nulla(self):
        (self.dati / "visti.json").write_text("{}", encoding="utf-8")
        self.assertEqual(launcher.esporta_dati_per_ripiego("2.0", "1.0"), [])
        self.assertFalse((self.dati / launcher.SEGNO_RITORNO).exists())

    def test_main_esporta_prima_di_ripiegare(self):
        self.migra()
        esiti = [(type("P", (), {"returncode": 1, "wait": lambda s: 1})(), launcher.GUASTO),
                 (type("P", (), {"returncode": 0, "wait": lambda s: 0})(), launcher.PRONTO)]
        with patch.object(launcher, "radice_installazione", return_value=self.inst), \
             patch.object(launcher, "_esegui", side_effect=lambda *a, **k: esiti.pop(0)), \
             patch.object(launcher.sys, "argv", ["x"]):
            self.assertEqual(launcher.main(), 0)
        self.assertTrue((self.dati / launcher.SEGNO_RITORNO).is_file())
        self.assertEqual(json.loads((self.dati / "da_vedere.json").read_text()), ["Dune"])


class ProveComandoGrafica(Base):
    """L'azione della grafica: niente si tocca prima di aver fermato i lavori; se non si fermano, niente ritorno."""

    def finto(self, ferma=True):
        from types import SimpleNamespace
        chiamate = []
        app = SimpleNamespace(after=lambda ms, f: chiamate.append(("after", f)),
                              prima_di_aggiornare=lambda: (chiamate.append(("ferma",)), ferma)[1])
        pagine = SimpleNamespace(app=app, _job=lambda chiave, titolo, fn: (fn(lambda *a: None), {"ok": True})[1])
        return pagine, chiamate

    def test_ordine_ferma_poi_torna_poi_riapre(self):
        from core import aggiornamenti, ui_web_pagine
        self.migra()
        pagine, chiamate = self.finto()
        with patch.object(aggiornamenti, "avvia_e_chiudi") as riapri:
            self.assertTrue(ui_web_pagine.Pagine.a_torna_indietro(pagine, {"con_dati": False})["ok"])
            self.assertEqual(launcher.leggi_fallite(), {})          # niente toccato prima di fermare i lavori
            chiamate[0][1]()                                          # esegue il passo programmato
        self.assertEqual(chiamate[1], ("ferma",))
        riapri.assert_called_once_with([os.path.join(str(self.inst), "MyCinemaLauncher.exe")])
        self.assertIn("1.8.0-beta.1", launcher.leggi_fallite())

    def test_lavori_non_fermati_niente_ritorno(self):
        from core import aggiornamenti, ui_web_pagine
        pagine, chiamate = self.finto(ferma=False)
        with patch.object(aggiornamenti, "avvia_e_chiudi") as riapri:
            ui_web_pagine.Pagine.a_torna_indietro(pagine, {"con_dati": False})
            chiamate[0][1]()
        riapri.assert_not_called()
        self.assertEqual(launcher.leggi_fallite(), {})

    def test_con_dati_senza_backup_rifiutato_subito(self):
        from core import ui_web_pagine
        pagine, chiamate = self.finto()
        with patch.object(rollback, "backup_pre_beta", return_value=None):
            r = ui_web_pagine.Pagine.a_torna_indietro(pagine, {"con_dati": True})
        self.assertFalse(r["ok"])
        self.assertEqual(chiamate, [])


if __name__ == "__main__":
    unittest.main()
