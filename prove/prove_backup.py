"""Prove di regressione per la creazione dei backup.

Eseguire dalla cartella principale: python prove/prove_backup.py
"""
import json
import os
import sys
import tempfile
import unittest
import contextlib
from pathlib import Path
from unittest import mock

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(QUI))

from core import backup, aggiornamenti, archivio_db  # noqa: E402


def _chiudi_archivio_del_modulo(cartella):
    percorso = archivio_db._percorso
    if archivio_db._conn is not None and percorso is not None:
        radice = os.path.normcase(os.path.abspath(cartella))
        file_db = os.path.normcase(os.path.abspath(percorso))
        if file_db.startswith(radice + os.sep):
            archivio_db.chiudi()


def setUpModule():
    cartella = tempfile.TemporaryDirectory(prefix="mycinema_backup_prova_")
    unittest.addModuleCleanup(cartella.cleanup)
    ambiente = mock.patch.dict(os.environ, {"LOCALAPPDATA": cartella.name})
    ambiente.start()
    unittest.addModuleCleanup(ambiente.stop)
    unittest.addModuleCleanup(_chiudi_archivio_del_modulo, cartella.name)


class ProveBackup(unittest.TestCase):
    def test_chiusura_archivio_solo_di_competenza_del_modulo(self):
        with tempfile.TemporaryDirectory() as base:
            radice = os.path.join(base, "backup")
            casi = (
                (object(), os.path.join(radice, "MyCinema", "mycinema.db"), True),
                (object(), os.path.join(base, "backup-altro", "mycinema.db"), False),
                (object(), os.path.join(base, "esterno.db"), False),
                (None, os.path.join(radice, "mycinema.db"), False),
                (object(), None, False),
            )
            for conn, percorso, atteso in casi:
                with self.subTest(percorso=percorso, atteso=atteso):
                    with mock.patch.object(archivio_db, "_conn", conn), \
                         mock.patch.object(archivio_db, "_percorso", percorso), \
                         mock.patch.object(archivio_db, "chiudi") as chiudi:
                        _chiudi_archivio_del_modulo(radice)
                        if atteso:
                            chiudi.assert_called_once_with()
                        else:
                            chiudi.assert_not_called()

    def test_elenco_cronologico_manuale_beta_e_incompleti(self):
        with tempfile.TemporaryDirectory() as base:
            manuale = "2026-12-18 14.34.49"
            beta = "Beta pre-release 1.8.0-beta.18 2026-12-18 10.32.00"
            automatico = "2026-12-18 08.00.00"
            for nome in (manuale, beta, automatico, "2026-12-18 15.00.00 (in corso 1)",
                         "Sicurezza ripristino 2026-12-18 15.00.00"):
                cartella = Path(base, nome, "MyCinema")
                cartella.mkdir(parents=True)
                (cartella / "dati.json").write_text("{}", encoding="utf-8")
            Path(base, "2026-12-18 16.00.00", "MyCinema").mkdir(parents=True)
            with mock.patch.object(backup, "destinazione", return_value=base):
                self.assertEqual(backup.elenco(), [manuale, beta, automatico])

    def test_fine_backup_aggiorna_solo_il_testo(self):
        import shutil
        import subprocess
        node = shutil.which("node")
        if not node:
            self.skipTest("Node non disponibile")
        js = (Path(__file__).resolve().parents[1] / "ui_web" / "pagine.js").read_text(encoding="utf-8")
        a = js.index("function testoEsitoBackup")
        b = js.index("// «Raccolta:", a)
        script = """
const assert = require("node:assert/strict");
const box = {innerHTML:"prima"};
const $ = () => box, ancoraQui = () => true, tr = (k,f) => f, esc = x => String(x), LINGUA_WEB = "it";
const pagina = async () => ({backup_ultimo:"18/12/2026 14:34:49"});
""" + js[a:b] + """
(async () => {
  await aggiornaEsitoBackup();
  assert.match(box.innerHTML,/14:34:49/);
})().catch(e=>{console.error(e);process.exitCode=1;});
"""
        risultato = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=15)
        self.assertEqual(risultato.returncode, 0, risultato.stderr)

    def test_backup_registra_avvio_e_completamento_info(self):
        with mock.patch.object(backup, "_fai", side_effect=lambda **kw: (backup.logging.info("backup: completato (tipo=ordinario, nome=cartella-test, file=1, durata=0.0 s)") or "cartella-test")), \
             mock.patch.object(backup, "_registra_esito"):
            with self.assertLogs(level="INFO") as registri:
                self.assertEqual(backup.fai(log=lambda *_: None), "cartella-test")
        messaggi = "\\n".join(registri.output)
        self.assertIn("backup: avvio", messaggi)
        self.assertIn("backup: completato", messaggi)

    def test_backup_registra_eccezione_con_durata(self):
        with mock.patch.object(backup, "_fai", side_effect=OSError("errore simulato")), \
             mock.patch.object(backup, "_registra_esito"):
            with self.assertLogs(level="ERROR") as registri:
                with self.assertRaises(OSError):
                    backup.fai(log=lambda *_: None)
        self.assertIn("backup: fallito dopo", "\\n".join(registri.output))

    def test_copia_cartella_registra_file_non_copiati(self):
        with tempfile.TemporaryDirectory() as base:
            sorgente = os.path.join(base, "sorgente")
            destinazione = os.path.join(base, "destinazione")
            os.makedirs(sorgente)
            with open(os.path.join(sorgente, "dati.json"), "w", encoding="utf-8") as f:
                f.write("{}")

            errori = []
            with self.assertLogs(level="WARNING") as registri:
                with mock.patch.object(backup.shutil, "copy2", side_effect=OSError("disco non disponibile")):
                    copiati = backup._copia_cartella(sorgente, destinazione, errori=errori)

            self.assertEqual(copiati, 0)
            self.assertEqual(len(errori), 1)
            self.assertIn("dati.json", errori[0])
            self.assertIn("disco non disponibile", errori[0])
            self.assertNotIn(base, errori[0])
            self.assertNotIn(base, registri.output[0])

    def test_sorgente_mancante_non_produce_backup_vuoto(self):
        with tempfile.TemporaryDirectory() as base:
            with self.assertRaises(FileNotFoundError):
                backup._copia_cartella(os.path.join(base, "inesistente"), os.path.join(base, "dest"))

    def test_backup_gia_interrotto_non_inizia(self):
        import threading
        stop = threading.Event()
        stop.set()
        with mock.patch.object(backup, "destinazione", return_value="backup-test"), \
             mock.patch.object(backup.android, "cartella_dati") as dati:
            with self.assertRaises(InterruptedError):
                backup.fai(log=lambda *_: None, stop=stop)
        dati.assert_not_called()

    def test_backup_oltre_la_scadenza_si_ferma_e_non_pubblica(self):
        with tempfile.TemporaryDirectory() as base:
            sorgente = os.path.join(base, "dati")
            destinazione = os.path.join(base, "backup")
            os.makedirs(sorgente)
            for i in range(3):
                with open(os.path.join(sorgente, f"f{i}.json"), "w", encoding="utf-8") as f:
                    f.write("{}")
            orologio = iter([0, 0] + [10_000] * 50)   # dopo il primo controllo la scadenza è passata
            with mock.patch.object(backup.android, "cartella_dati", return_value=sorgente), \
                 mock.patch.object(backup, "destinazione", return_value=destinazione), \
                 mock.patch.object(backup.time, "monotonic", side_effect=lambda: next(orologio)):
                with self.assertRaises(TimeoutError):
                    backup.fai(log=lambda *_: None, scadenza=60)
            self.assertEqual(os.listdir(destinazione), [])   # niente copia a metà, niente «(in corso»

    def test_database_occupato_chiude_connessione_anche_se_verifica_fallisce(self):
        import sqlite3
        connessioni = []
        originale = sqlite3.connect

        def connetti(*args, **kwargs):
            conn = originale(*args, **kwargs)
            connessioni.append(conn)
            return conn

        with mock.patch.object(sqlite3, "connect", side_effect=connetti), \
             mock.patch.object(backup, "_copia_db", side_effect=AssertionError("errore simulato")):
            with self.assertRaisesRegex(AssertionError, "errore simulato"):
                self.test_database_occupato_non_blocca_il_backup_per_sempre()
        self.assertEqual(len(connessioni), 2)
        for conn in connessioni:
            with self.assertRaises(sqlite3.ProgrammingError):
                conn.execute("SELECT 1")

    def test_database_occupato_non_blocca_il_backup_per_sempre(self):
        """Connection.backup() riprova all'infinito su un database occupato: il backup restava «in corso» per ore."""
        import sqlite3
        import time
        with tempfile.TemporaryDirectory() as base:
            src, dst = os.path.join(base, "a.db"), os.path.join(base, "b.db")
            with contextlib.closing(sqlite3.connect(src)) as c:
                c.execute("create table t(x)")
                c.executemany("insert into t values(?)", [(i,) for i in range(100)])
                c.commit()
            with contextlib.closing(sqlite3.connect(src, isolation_level=None)) as occupato:
                occupato.execute("BEGIN EXCLUSIVE")   # un altro programma sta scrivendo
                inizio = time.monotonic()
                with self.assertRaises(RuntimeError):
                    backup._copia_db(src, dst, attesa=0.5)
                self.assertLess(time.monotonic() - inizio, 10)
                self.assertFalse(os.path.exists(dst))
                occupato.execute("ROLLBACK")
            backup._copia_db(src, dst, attesa=0.5)
            with contextlib.closing(sqlite3.connect(dst)) as d:
                self.assertEqual(d.execute("select count(*) from t").fetchone()[0], 100)

    def test_copia_sqlite_rispetta_wal_non_checkpointato(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as base:
            src, dst = os.path.join(base, "wal.db"), os.path.join(base, "copia.db")
            with contextlib.closing(sqlite3.connect(src)) as conn:
                self.assertEqual(conn.execute("PRAGMA journal_mode=WAL").fetchone()[0].lower(), "wal")
                conn.execute("PRAGMA wal_autocheckpoint=0")
                conn.execute("CREATE TABLE dati (valore TEXT)")
                conn.execute("INSERT INTO dati VALUES (?)", ("presente-solo-nel-wal",))
                conn.commit()
                self.assertTrue(os.path.exists(src + "-wal"))
                backup._copia_db(src, dst, attesa=1)
                self.assertEqual(conn.execute("SELECT valore FROM dati").fetchone()[0], "presente-solo-nel-wal")
                with contextlib.closing(sqlite3.connect(dst)) as copia:
                    self.assertEqual(copia.execute("SELECT valore FROM dati").fetchone()[0], "presente-solo-nel-wal")

    def test_copia_sqlite_rispetta_interruzione_durante_vacuum(self):
        import sqlite3
        class StopDopoDueControlli:
            def __init__(self):
                self.chiamate = 0
            def is_set(self):
                self.chiamate += 1
                return self.chiamate >= 2

        with tempfile.TemporaryDirectory() as base:
            src, dst = os.path.join(base, "grande.db"), os.path.join(base, "copia.db")
            with contextlib.closing(sqlite3.connect(src)) as conn:
                conn.execute("CREATE TABLE dati (valore TEXT)")
                conn.executemany("INSERT INTO dati VALUES (?)", [("x" * 1000,) for _ in range(12000)])
                conn.commit()

            stop = StopDopoDueControlli()
            with self.assertRaises(InterruptedError):
                backup._copia_db(src, dst, attesa=1, stop=stop)
            self.assertGreaterEqual(stop.chiamate, 2)
            self.assertFalse(os.path.exists(dst))

    def test_ripristino_database_destinazione_occupata_non_blocca(self):
        """Il ripristino deve interrompersi anche se è bloccato il DB di destinazione."""
        import sqlite3
        import time
        with tempfile.TemporaryDirectory() as base:
            src, dst = os.path.join(base, "backup.db"), os.path.join(base, "attivo.db")
            for percorso, valore in ((src, "backup"), (dst, "attivo")):
                with contextlib.closing(sqlite3.connect(percorso)) as conn:
                    conn.execute("CREATE TABLE dati (valore TEXT)")
                    conn.execute("INSERT INTO dati VALUES (?)", (valore,))
                    conn.commit()

            with contextlib.closing(sqlite3.connect(dst, isolation_level=None, timeout=0.5)) as occupato:
                occupato.execute("BEGIN EXCLUSIVE")
                inizio = time.monotonic()
                try:
                    with self.assertRaises(TimeoutError):
                        backup._copia_db(src, dst, attesa=0.5)
                    self.assertLess(time.monotonic() - inizio, 5)
                finally:
                    occupato.execute("ROLLBACK")

            # Il tentativo fallito non deve aver alterato il DB attivo.
            with contextlib.closing(sqlite3.connect(dst)) as conn:
                self.assertEqual(conn.execute("SELECT valore FROM dati").fetchone()[0], "attivo")

            # Una volta liberato il DB, il ripristino deve completarsi normalmente.
            backup._copia_db(src, dst, attesa=0.5)
            with contextlib.closing(sqlite3.connect(dst)) as conn:
                self.assertEqual(conn.execute("SELECT valore FROM dati").fetchone()[0], "backup")

    def test_avanzamento_del_backup(self):
        with tempfile.TemporaryDirectory() as base:
            sorgente = os.path.join(base, "dati")
            destinazione = os.path.join(base, "backup")
            os.makedirs(sorgente)
            for i in range(5):
                with open(os.path.join(sorgente, f"f{i}.json"), "w", encoding="utf-8") as f:
                    f.write("{}" + " " * 200_000)
            passi = []
            with mock.patch.object(backup.android, "cartella_dati", return_value=sorgente), \
                 mock.patch.object(backup, "destinazione", return_value=destinazione):
                backup.fai(log=lambda *_: None, avanzamento=lambda f, t: passi.append((f, t)))
            frazioni = [f for f, _ in passi]
            self.assertEqual(frazioni[0], 0.0)
            self.assertEqual(frazioni, sorted(frazioni))      # va solo avanti
            self.assertGreaterEqual(frazioni[-1], 0.99)
            self.assertIn("MB di", passi[-1][1])

    def _backup_automatico_simulato(self):
        # Execute the real production method without importing the GUI or
        # performing startup migrations.
        import ast
        import logging
        import threading
        from types import SimpleNamespace
        from core import ciclo_vita, coordinatore

        sorgente = (Path(QUI).parent / "MyCinema.py").read_text(encoding="utf-8")
        metodo = next(n for n in ast.walk(ast.parse(sorgente))
                      if isinstance(n, ast.FunctionDef) and n.name == "_backup_del_giorno")
        spazio = dict(ciclo_vita=ciclo_vita, coordinatore=coordinatore, logging=logging)
        exec(compile(ast.Module(body=[metodo], type_ignores=[]), "MyCinema.py", "exec"), spazio)
        app = SimpleNamespace(_chiusura=threading.Event(), guardando=False, gioco=False,
                              pagine={}, after=mock.Mock())
        app._backup_del_giorno = lambda: spazio["_backup_del_giorno"](app)
        return app, ciclo_vita

    def test_backup_automatico_mai_due_insieme(self):
        from core import coordinatore
        app, ciclo_vita = self._backup_automatico_simulato()
        workers, proprietari = [], []

        def accoda(_app, _stop, fn, **_kw):
            workers.append(fn)

        def copia(*args, **kwargs):
            # Run the second already-scheduled worker while the first owns
            # the slot; this deterministically reproduces the old check/start gap.
            proprietari.append(coordinatore.occupato(app, ignora="Backup"))
            if workers:
                workers.pop(0)()

        with (mock.patch.object(backup, "da_fare", return_value=True),
              mock.patch.object(backup, "fai", side_effect=copia) as fai,
              mock.patch.object(ciclo_vita, "avvia_thread", side_effect=accoda),
              mock.patch.object(ciclo_vita, "programma") as programma):
            app._backup_del_giorno()
            app._backup_del_giorno()
            self.assertEqual(len(workers), 2)
            workers.pop(0)()
            fai.assert_called_once()
            self.assertEqual(proprietari, ["Backup di CineFresh"])
            self.assertEqual([c.args[2] for c in programma.call_args_list],
                             [20 * 60 * 1000, 3 * 3600 * 1000])
            self.assertEqual(coordinatore.occupato(app), "")

    def test_backup_automatico_ricontrolla_streaming_e_necessita(self):
        from core import coordinatore
        app, ciclo_vita = self._backup_automatico_simulato()
        with (mock.patch.object(backup, "da_fare", return_value=True) as dovuto,
              mock.patch.object(backup, "fai") as fai,
              mock.patch.object(ciclo_vita, "avvia_thread") as avvia,
              mock.patch.object(ciclo_vita, "programma") as programma,
              mock.patch.object(coordinatore, "basso_regime", return_value=True) as adattivo,
              mock.patch("core.peso.in_affanno", return_value=False)):
            app._backup_del_giorno()
            app.guardando = True  # playback began after scheduling
            avvia.call_args.args[2]()
            fai.assert_called_once()
            limite = fai.call_args.kwargs["limite"]
            self.assertEqual(limite(), coordinatore.VELOCITA_BACKUP)
            app.guardando = False
            self.assertIsNone(limite())
            programma.assert_called_once_with(app, app._chiusura, 3 * 3600 * 1000, app._backup_del_giorno)

            app.guardando = True
            adattivo.return_value = False
            programma.reset_mock(); fai.reset_mock()
            app._backup_del_giorno()
            avvia.call_args.args[2]()
            fai.assert_not_called()
            programma.assert_called_once_with(app, app._chiusura, 20 * 60 * 1000, app._backup_del_giorno)

            app.guardando = False
            programma.reset_mock()
            app._backup_del_giorno()
            dovuto.return_value = False  # a manual backup just completed
            avvia.call_args.args[2]()
            fai.assert_not_called()
            programma.assert_called_once_with(app, app._chiusura, 3 * 3600 * 1000, app._backup_del_giorno)

    def test_backup_non_gira_in_modalita_sfondo(self):
        from core import attivita
        self.assertFalse("Backup di CineFresh".startswith(attivita.IN_SFONDO))
        self.assertTrue("Backup di CineFresh".startswith(attivita.PESANTI))

    def test_backup_incompleto_viene_interrotto_e_non_pubblicato(self):
        with tempfile.TemporaryDirectory() as base:
            sorgente = os.path.join(base, "dati")
            destinazione = os.path.join(base, "backup")
            os.makedirs(sorgente)
            with open(os.path.join(sorgente, "impostazioni.json"), "w", encoding="utf-8") as f:
                f.write("{}")

            with mock.patch.object(backup.android, "cartella_dati", return_value=sorgente), \
                 mock.patch.object(backup, "destinazione", return_value=destinazione), \
                 mock.patch.object(backup.shutil, "copy2", side_effect=OSError("scrittura negata")), \
                 mock.patch.object(backup.impostazioni, "imposta") as salva_impostazione:
                with self.assertRaisesRegex(RuntimeError, "Backup interrotto"):
                    backup.fai(log=lambda *_: None)

            self.assertEqual(os.listdir(destinazione), [])
            chiamate = [c.args for c in salva_impostazione.call_args_list]
            self.assertIn(("backup_ultimo_esito", "fallito"), chiamate)
            self.assertTrue(any(c[0] == "backup_ultimo_errore" and "scrittura negata" in c[1]
                                for c in chiamate))
            self.assertFalse(any(c[0] == "backup_ultimo" for c in chiamate))

    def test_backup_parziale_registra_esito_e_non_viene_pubblicato(self):
        with tempfile.TemporaryDirectory() as base:
            sorgente = os.path.join(base, "dati")
            destinazione = os.path.join(base, "backup")
            os.makedirs(sorgente)
            for nome in ("a_ok.json", "b_ko.json"):
                with open(os.path.join(sorgente, nome), "w", encoding="utf-8") as f:
                    f.write("{}")
            copia_originale = backup.shutil.copy2
            def copia_selettiva(src, dst, *args, **kwargs):
                if src.endswith("b_ko.json"):
                    raise OSError("permesso negato")
                return copia_originale(src, dst, *args, **kwargs)
            with contextlib.ExitStack() as stack:
                stack.enter_context(mock.patch.object(backup.android, "cartella_dati", return_value=sorgente))
                stack.enter_context(mock.patch.object(backup, "destinazione", return_value=destinazione))
                stack.enter_context(mock.patch.object(backup.shutil, "copy2", side_effect=copia_selettiva))
                salva = stack.enter_context(mock.patch.object(backup.impostazioni, "imposta"))
                with self.assertRaises(backup.BackupParzialeError):
                    backup.fai(log=lambda *_: None)
            self.assertEqual(os.listdir(destinazione), [])
            chiamate = [c.args for c in salva.call_args_list]
            self.assertIn(("backup_ultimo_esito", "parziale"), chiamate)
            self.assertTrue(any(c[0] == "backup_ultimo_errore" and "permesso negato" in c[1]
                                for c in chiamate))
            self.assertFalse(any(c[0] == "backup_ultimo" for c in chiamate))

    def test_rotazione_non_elimina_copie_di_sicurezza_ripristino(self):
        with tempfile.TemporaryDirectory() as base:
            sorgente = os.path.join(base, "dati")
            destinazione = os.path.join(base, "backup")
            os.makedirs(sorgente)
            with open(os.path.join(sorgente, "impostazioni.json"), "w", encoding="utf-8") as f:
                f.write("{}")

            for giorno in range(1, 8):
                cartella = os.path.join(destinazione, f"2026-12-{giorno:02d}", "MyCinema")
                os.makedirs(cartella, exist_ok=True)
                with open(os.path.join(cartella, "impostazioni.json"), "w", encoding="utf-8") as f:
                    f.write("{}")
            sicurezza = os.path.join(destinazione, "Sicurezza ripristino 2026-12-13 12.00.00", "MyCinema")
            os.makedirs(sicurezza)
            with open(os.path.join(sicurezza, "impostazioni.json"), "w", encoding="utf-8") as f:
                f.write("copia da conservare")

            with mock.patch.object(backup.android, "cartella_dati", return_value=sorgente), \
                 mock.patch.object(backup, "destinazione", return_value=destinazione), \
                 mock.patch.object(backup.impostazioni, "imposta"):
                backup.fai(log=lambda *_: None)

            self.assertTrue(os.path.isfile(os.path.join(sicurezza, "impostazioni.json")))
            normali = [
                d for d in os.listdir(destinazione)
                if os.path.isdir(os.path.join(destinazione, d, "MyCinema"))
                and not d.startswith("Sicurezza ripristino ")
            ]
            self.assertEqual(len(normali), backup.TENERE)


    def test_backup_riuscito_registra_esito_persistente(self):
        with tempfile.TemporaryDirectory() as base:
            sorgente = os.path.join(base, "dati")
            destinazione = os.path.join(base, "backup")
            os.makedirs(sorgente)
            with open(os.path.join(sorgente, "impostazioni.json"), "w", encoding="utf-8") as f:
                f.write("{}")
            with mock.patch.object(backup.android, "cartella_dati", return_value=sorgente), \
                 mock.patch.object(backup, "destinazione", return_value=destinazione), \
                 mock.patch.object(backup.impostazioni, "imposta") as salva:
                cartella = backup.fai(log=lambda *_: None)
            self.assertTrue(os.path.isdir(cartella))
            chiamate = [c.args for c in salva.call_args_list]
            self.assertIn(("backup_ultimo_esito", "riuscito"), chiamate)
            self.assertIn(("backup_ultimo_errore", ""), chiamate)
            self.assertTrue(any(c[0] == "backup_ultimo_tentativo" for c in chiamate))
            self.assertTrue(any(c[0] == "backup_ultimo" for c in chiamate))


    def test_errore_pubblicazione_rimuove_la_copia_temporanea(self):
        with tempfile.TemporaryDirectory() as base:
            sorgente = os.path.join(base, "dati")
            destinazione = os.path.join(base, "backup")
            os.makedirs(sorgente)
            with open(os.path.join(sorgente, "impostazioni.json"), "w", encoding="utf-8") as f:
                f.write("{}")

            with mock.patch.object(backup.android, "cartella_dati", return_value=sorgente), \
                 mock.patch.object(backup, "destinazione", return_value=destinazione), \
                 mock.patch.object(backup.os, "replace", side_effect=OSError("pubblicazione negata")), \
                 mock.patch.object(backup.impostazioni, "imposta"):
                with self.assertRaisesRegex(OSError, "pubblicazione negata"):
                    backup.fai(log=lambda *_: None)

            self.assertEqual(os.listdir(destinazione), [])

    def test_backup_completo_viene_pubblicato(self):
        with tempfile.TemporaryDirectory() as base:
            sorgente = os.path.join(base, "dati")
            destinazione = os.path.join(base, "backup")
            os.makedirs(sorgente)
            with open(os.path.join(sorgente, "impostazioni.json"), "w", encoding="utf-8") as f:
                f.write('{"tema": "Scuro"}')

            with mock.patch.object(backup.android, "cartella_dati", return_value=sorgente), \
                 mock.patch.object(backup, "destinazione", return_value=destinazione), \
                 mock.patch.object(backup.impostazioni, "imposta"):
                cartella = backup.fai(log=lambda *_: None)

            self.assertTrue(os.path.isfile(os.path.join(cartella, "MyCinema", "impostazioni.json")))
            self.assertTrue(os.path.isfile(os.path.join(cartella, "LEGGIMI.txt")))
            self.assertFalse(any("(in corso" in nome for nome in os.listdir(destinazione)))



    def test_backup_interrotto_elimina_la_cartella_temporanea(self):
        import threading
        stop = threading.Event()
        with tempfile.TemporaryDirectory() as base:
            sorgente = os.path.join(base, "dati")
            destinazione = os.path.join(base, "backup")
            os.makedirs(sorgente)
            for nome in ("uno.json", "due.json"):
                with open(os.path.join(sorgente, nome), "w", encoding="utf-8") as f:
                    f.write("{}")
            copia_originale = backup.shutil.copy2
            def copia_e_interrompi(src, dst, *args, **kwargs):
                risultato = copia_originale(src, dst, *args, **kwargs)
                stop.set()
                return risultato
            with mock.patch.object(backup.android, "cartella_dati", return_value=sorgente), \
                 mock.patch.object(backup, "destinazione", return_value=destinazione), \
                 mock.patch.object(backup.shutil, "copy2", side_effect=copia_e_interrompi), \
                 mock.patch.object(backup.impostazioni, "imposta") as salva_impostazione:
                with self.assertRaises(InterruptedError):
                    backup.fai(log=lambda *_: None, stop=stop)
            self.assertEqual(os.listdir(destinazione), [])
            chiamate = [c.args for c in salva_impostazione.call_args_list]
            self.assertIn(("backup_ultimo_esito", "interrotto"), chiamate)
            self.assertFalse(any(c[0] == "backup_ultimo" for c in chiamate))



    def test_ordinamento_versioni_beta_e_stabili(self):
        chiave = aggiornamenti._chiave_versione
        self.assertLess(chiave("1.8.0-beta.2"), chiave("1.8.0-beta.10"))
        self.assertLess(chiave("1.8.0-beta.10"), chiave("1.8.0"))
        self.assertLess(chiave("1.7.9"), chiave("1.8.0-beta.1"))

    def test_controllo_beta_preferisce_la_release_con_installer_pronto(self):
        # la 9.0.0 è più nuova ma non ha ancora l'installer (appena pubblicata): l'app installata
        # deve proporre la beta installabile, non una versione che farebbe fallire l'aggiornamento
        releases = [
            {"tag_name": "v8.9.0-beta.1", "prerelease": True, "draft": False,
             "body": "Prova beta", "assets": [{"name": "MyCinema_Setup.exe",
             "browser_download_url": "https://esempio.invalid/setup.exe", "size": 123}]},
            {"tag_name": "v9.0.0", "prerelease": False, "draft": False, "assets": []},
        ]
        risposta = mock.MagicMock()
        risposta.__enter__.return_value.read.return_value = json.dumps(releases).encode("utf-8")
        with mock.patch.object(aggiornamenti, "repo", return_value="demo/installer-pronto"), \
             mock.patch.object(aggiornamenti, "installato", return_value=True), \
             mock.patch.object(aggiornamenti.rete_sicura, "apri_api", return_value=risposta) as apri:
            info = aggiornamenti.controlla(canale="beta")
        self.assertEqual(info["versione"], "8.9.0-beta.1")
        self.assertTrue(info["beta"])
        self.assertEqual(info["installer"], "https://esempio.invalid/setup.exe")
        self.assertIn("/releases?per_page=100", apri.call_args.args[0].full_url)
        self.assertEqual(apri.call_args.args[1], {"api.github.com"})
        self.assertEqual(apri.call_args.args[2], 10)
        # quando anche la 9.0.0 ha l'installer, vince lei (la più nuova)
        releases[1]["assets"] = [{"name": "MyCinema_Setup_9.0.0.exe", "browser_download_url": "https://esempio.invalid/9.exe"}]
        risposta.__enter__.return_value.read.return_value = json.dumps(releases).encode("utf-8")
        dopo_scadenza = aggiornamenti.time.monotonic() + aggiornamenti.INTERVALLO_CONTROLLO + 1
        with mock.patch.object(aggiornamenti, "repo", return_value="demo/installer-pronto"), \
             mock.patch.object(aggiornamenti.time, "monotonic", return_value=dopo_scadenza), \
             mock.patch.object(aggiornamenti, "installato", return_value=True), \
             mock.patch.object(aggiornamenti.rete_sicura, "apri_api", return_value=risposta):
            info = aggiornamenti.controlla(canale="beta")
        self.assertEqual(info["versione"], "9.0.0")
        self.assertFalse(info["beta"])

    def test_aggiornamento_beta_si_blocca_se_backup_fallisce(self):
        info = {"beta": True, "versione": "1.8.0-beta.1", "installer": "https://github.com/xeenz99/CineFresh/releases/download/v1.8.0-beta.1/setup.exe"}
        with mock.patch.object(backup, "fai_pre_beta", side_effect=RuntimeError("disco non disponibile")) as fai, \
             mock.patch.object(aggiornamenti, "_scarica") as scarica:
            with self.assertRaisesRegex(RuntimeError, "disco non disponibile"):
                aggiornamenti.installa(info, log=lambda *_: None)
        fai.assert_called_once()
        scarica.assert_not_called()

    def test_aggiornamento_beta_verifica_backup_prima_del_download(self):
        with tempfile.TemporaryDirectory() as base:
            backup_beta = os.path.join(base, "Beta pre-release 1.8.0-beta.1")
            os.makedirs(backup_beta)
            with open(os.path.join(backup_beta, "manifest-beta.json"), "w", encoding="utf-8") as f:
                f.write("{}")
            info = {"beta": True, "versione": "1.8.0-beta.1", "installer": "https://github.com/xeenz99/CineFresh/releases/download/v1.8.0-beta.1/setup.exe"}
            info["digest_installer"] = "sha256:" + __import__("hashlib").sha256(b"installer").hexdigest()
            with mock.patch.object(backup, "fai_pre_beta", return_value=backup_beta) as fai, \
                 mock.patch.object(aggiornamenti, "installato", return_value=True), \
                 mock.patch.object(aggiornamenti, "_scarica", return_value=b"installer") as scarica, \
                 mock.patch.object(aggiornamenti.tempfile, "gettempdir", return_value=base):
                comando = aggiornamenti.installa(info, log=lambda *_: None)
            fai.assert_called_once()
            scarica.assert_called_once_with(info["installer"], None)
            self.assertEqual(info["backup_pre_beta"], backup_beta)
            self.assertTrue(os.path.isfile(comando[0]))

    def test_verifica_sqlite_backup_controlla_ogni_database(self):
        with tempfile.TemporaryDirectory() as base:
            valido = os.path.join(base, "archivio.db")
            with contextlib.closing(__import__("sqlite3").connect(valido)) as conn:
                conn.execute("CREATE TABLE prova (id INTEGER PRIMARY KEY)")
                conn.commit()
            backup._verifica_sqlite_backup(base)
            corrotto = os.path.join(base, "archivio-corrotto.db")
            with open(corrotto, "wb") as f:
                f.write(b"non e un database SQLite")
            with self.assertRaises(Exception):
                backup._verifica_sqlite_backup(base)

    def test_backup_pre_beta_rifiuta_stesso_volume(self):
        with tempfile.TemporaryDirectory() as base:
            sorgente = os.path.join(base, "dati")
            destinazione = os.path.join(base, "backup")
            os.makedirs(sorgente)
            with mock.patch.object(backup.android, "cartella_dati", return_value=sorgente), \
                 mock.patch.object(backup, "destinazione", return_value=destinazione):
                with self.assertRaisesRegex(RuntimeError, "disco diverso"):
                    backup.fai_pre_beta("1.7.8", "1.8.0-beta.1")

    def test_backup_pre_beta_verifica_manifest_e_non_ruota_le_copie(self):
        with tempfile.TemporaryDirectory() as base:
            sorgente = os.path.join(base, "dati")
            destinazione = os.path.join(base, "backup")
            os.makedirs(sorgente)
            with open(os.path.join(sorgente, "impostazioni.json"), "w", encoding="utf-8") as f:
                f.write('{"tema": "Scuro"}')
            for giorno in range(1, 8):
                cartella = os.path.join(destinazione, f"2026-12-{giorno:02d}", "MyCinema")
                os.makedirs(cartella, exist_ok=True)
                with open(os.path.join(cartella, "impostazioni.json"), "w", encoding="utf-8") as f:
                    f.write("{}")

            with mock.patch.object(backup.android, "cartella_dati", return_value=sorgente), \
                 mock.patch.object(backup, "destinazione", return_value=destinazione), \
                 mock.patch.object(backup, "_valida_volume_backup_beta"), \
                 mock.patch.object(backup.impostazioni, "imposta"):
                cartella = backup.fai_pre_beta("1.7.8", "1.8.0-beta.1", log=lambda *_: None)

            with open(os.path.join(cartella, "manifest-beta.json"), encoding="utf-8") as f:
                manifest = json.load(f)
            self.assertEqual(manifest["tipo"], "backup-pre-beta")
            self.assertEqual(manifest["versione_corrente"], "1.7.8")
            self.assertEqual(manifest["versione_destinazione"], "1.8.0-beta.1")
            self.assertTrue(os.path.isfile(os.path.join(cartella, "MyCinema", "impostazioni.json")))
            self.assertEqual(len([d for d in os.listdir(destinazione)
                                  if d.startswith("2026-12-") and os.path.isdir(os.path.join(destinazione, d, "MyCinema"))]), 7)
            self.assertFalse(any("(in corso" in d for d in os.listdir(destinazione)))

    def test_pubblicazione_non_modifica_impostazioni_o_copie_precedenti(self):
        with tempfile.TemporaryDirectory() as base:
            sorgente = os.path.join(base, "dati")
            destinazione = os.path.join(base, "copie")
            os.makedirs(sorgente)
            with open(os.path.join(sorgente, "visti.json"), "w", encoding="utf-8") as file:
                file.write("{}")
            for n in range(backup.TENERE + 1):
                os.makedirs(os.path.join(destinazione, str(n), "MyCinema"))
            with (mock.patch.object(backup.android, "cartella_dati", return_value=sorgente),
                  mock.patch.object(backup, "destinazione", return_value=destinazione),
                  mock.patch.object(backup, "_valida_volume_backup_beta") as verifica,
                  mock.patch.object(backup.impostazioni, "imposta") as imposta):
                cartella = backup.fai_pre_beta("1.8.0-beta.11", "1.8.0-beta.12",
                                              log=lambda *_: None, per_pubblicazione=True)
            verifica.assert_called_once_with(destinazione, sorgente)
            imposta.assert_not_called()
            self.assertEqual(len(os.listdir(destinazione)), backup.TENERE + 2)
            with open(os.path.join(cartella, "manifest-beta.json"), encoding="utf-8") as file:
                manifest = json.load(file)
            self.assertEqual(manifest["verifica_hash"], "sha256")
            self.assertGreater(manifest["file_verificati"], 0)

    def test_backup_pre_beta_json_non_valido_non_viene_pubblicato(self):
        with tempfile.TemporaryDirectory() as base:
            sorgente = os.path.join(base, "dati")
            destinazione = os.path.join(base, "backup")
            os.makedirs(sorgente)
            with open(os.path.join(sorgente, "impostazioni.json"), "w", encoding="utf-8") as f:
                f.write("{ JSON rotto")

            with mock.patch.object(backup.android, "cartella_dati", return_value=sorgente), \
                 mock.patch.object(backup, "destinazione", return_value=destinazione), \
                 mock.patch.object(backup, "_valida_volume_backup_beta"), \
                 mock.patch.object(backup.impostazioni, "imposta"):
                with self.assertRaisesRegex(RuntimeError, "JSON non verificabile"):
                    backup.fai_pre_beta("1.7.8", "1.8.0-beta.1", log=lambda *_: None)

            self.assertEqual(os.listdir(destinazione), [])

    def test_backup_riprese_reset_serie_compatibile_e_verificato(self):
        from core import archivio_db, riprese
        with tempfile.TemporaryDirectory() as base:
            attiva, copie = Path(base) / "dati", Path(base) / "backup"
            attiva.mkdir()
            registro = attiva / "riprese.json"
            legacy = {"versione": 1, "voci": {}}
            registro.write_text(json.dumps(legacy), encoding="utf-8")
            backup._verifica_json_backup(str(attiva))
            for male in ([], {"dark|regolari": True}, {"dark|regolari": float("inf")}, {"dark": 100}):
                registro.write_text(json.dumps(dict(legacy, reset_serie=male)), encoding="utf-8")
                with self.assertRaisesRegex(RuntimeError, "JSON non verificabile"):
                    backup._verifica_json_backup(str(attiva))
            registro.write_text(json.dumps(legacy), encoding="utf-8")
            with (mock.patch.object(backup.android, "cartella_dati", return_value=str(attiva)),
                  mock.patch.object(backup, "destinazione", return_value=str(copie)),
                  mock.patch.object(backup, "_valida_volume_backup_beta"),
                  mock.patch.object(backup.impostazioni, "imposta")):
                try:
                    riprese.segna_reset_serie("Dark", 1)
                    prima = json.loads(registro.read_text(encoding="utf-8"))
                    cartella = Path(backup.fai_pre_beta("1.8.0-beta.35", "1.8.0-beta.36",
                                                        log=lambda *_: None, per_pubblicazione=True))
                    self.assertEqual(json.loads((cartella / "MyCinema" / "riprese.json").read_text(encoding="utf-8")), prima)
                    registro.write_text(json.dumps(legacy), encoding="utf-8")
                    self.assertTrue(backup.ripristina_mycinema(cartella.name))
                    self.assertEqual(json.loads(registro.read_text(encoding="utf-8")), prima)
                    vecchia = {"tipo": "episodio", "serie": "Dark", "stagione": 1, "episodio": 11, "quando": 1}
                    self.assertEqual(riprese.separa_reset_serie([vecchia])[0], [])
                finally:
                    archivio_db.chiudi()

    def test_backup_pre_beta_manifest_contiene_hash_sha256_verificabili(self):
        with tempfile.TemporaryDirectory() as base:
            sorgente = os.path.join(base, "dati")
            destinazione = os.path.join(base, "backup")
            os.makedirs(sorgente)
            with open(os.path.join(sorgente, "preferenze.json"), "w", encoding="utf-8") as f:
                f.write('{"tema":"Scuro"}')
            with mock.patch.object(backup.android, "cartella_dati", return_value=sorgente), \
                 mock.patch.object(backup, "destinazione", return_value=destinazione), \
                 mock.patch.object(backup, "_valida_volume_backup_beta"), \
                 mock.patch.object(backup.impostazioni, "imposta"):
                cartella = backup.fai_pre_beta("1.7.8", "1.8.0-beta.1", log=lambda *_: None)
            with open(os.path.join(cartella, "manifest-beta.json"), encoding="utf-8") as f:
                manifest = json.load(f)
            self.assertEqual(manifest["verifica_hash"], "sha256")
            self.assertGreaterEqual(manifest["file_verificati"], 2)
            self.assertEqual(backup._verifica_hash_backup(cartella, manifest["file"]), manifest["byte_verificati"])

    def test_backup_e_ripristino_del_registro_tmdb(self):
        from core import archivio_db, identificazioni

        with tempfile.TemporaryDirectory() as base:
            radice = Path(base)
            attiva, copie = radice / "dati", radice / "backup"
            attiva.mkdir()
            origine, nuovo = str(radice / "origine.mkv"), str(radice / "destinazione.mkv")
            with (mock.patch.object(backup.android, "cartella_dati", return_value=str(attiva)),
                  mock.patch.object(backup, "destinazione", return_value=str(copie)),
                  mock.patch.object(backup, "_valida_volume_backup_beta") as dischi,
                  mock.patch.object(backup.impostazioni, "imposta") as imposta):
                try:
                    identificazioni.salva("serie", "Serie A", 15, percorsi=[origine])
                    identificazioni.ricorda_gruppi_serie(
                        {"15": {"principale": "Serie A", "nomi": ["Serie A", "Alias A"]}}, {})
                    identificazioni.prepara_spostamento(
                        "serie", {"nome": "Serie A"}, [origine], [nuovo], [[0, 0, 0, 0]])
                    identificazioni.termina_spostamento(conserva=True)
                    cartella = Path(backup.fai_pre_beta("1.8.0-beta.14", "1.8.0-beta.15",
                                                        log=lambda *_: None, per_pubblicazione=True))
                    manifest = json.loads((cartella / "manifest-beta.json").read_text(encoding="utf-8"))
                    self.assertIn("MyCinema/identificazioni_tmdb.json",
                                  [f["percorso"] for f in manifest["file"]])
                    dischi.assert_called_once_with(str(copie), str(attiva))
                    imposta.assert_not_called()

                    identificazioni.salva("serie", "Serie A", 16)
                    self.assertTrue(backup.ripristina_mycinema(cartella.name))
                    self.assertEqual(identificazioni.leggi("serie", "Serie A")["id"], 15)
                    self.assertEqual(identificazioni.indice_gruppi_serie()["Alias A"]["principale"], "Serie A")
                    self.assertEqual(identificazioni.storico_percorso(nuovo, "serie"), "Serie A")
                    self.assertEqual(identificazioni.percorsi_protetti(), set())
                finally:
                    archivio_db.chiudi()

    def test_backup_pre_beta_rileva_file_alterato_dopo_hash(self):
        with tempfile.TemporaryDirectory() as base:
            sorgente = os.path.join(base, "dati")
            destinazione = os.path.join(base, "backup")
            os.makedirs(sorgente)
            with open(os.path.join(sorgente, "preferenze.json"), "w", encoding="utf-8") as f:
                f.write('{"tema":"Scuro"}')
            with mock.patch.object(backup.android, "cartella_dati", return_value=sorgente), \
                 mock.patch.object(backup, "destinazione", return_value=destinazione), \
                 mock.patch.object(backup, "_valida_volume_backup_beta"), \
                 mock.patch.object(backup.impostazioni, "imposta"):
                cartella = backup.fai_pre_beta("1.7.8", "1.8.0-beta.1", log=lambda *_: None)
            with open(os.path.join(cartella, "manifest-beta.json"), encoding="utf-8") as f:
                manifest = json.load(f)
            file_dati = os.path.join(cartella, "MyCinema", "preferenze.json")
            with open(file_dati, "a", encoding="utf-8") as f:
                f.write(" ")
            with self.assertRaisesRegex(RuntimeError, "hash fallita"):
                backup._verifica_hash_backup(cartella, manifest["file"])

    def test_backup_pre_beta_blocca_spazio_insufficiente_prima_della_copia(self):
        with tempfile.TemporaryDirectory() as base:
            sorgente = os.path.join(base, "dati")
            destinazione = os.path.join(base, "backup")
            os.makedirs(sorgente)
            with open(os.path.join(sorgente, "file.bin"), "wb") as f:
                f.write(b"x" * 1024)
            spazio = type("Spazio", (), {"total": 1000, "used": 900, "free": 100})()
            with mock.patch.object(backup.android, "cartella_dati", return_value=sorgente), \
                 mock.patch.object(backup, "destinazione", return_value=destinazione), \
                 mock.patch.object(backup, "_valida_volume_backup_beta"), \
                 mock.patch.object(backup.shutil, "disk_usage", return_value=spazio), \
                 mock.patch.object(backup, "_copia_cartella") as copia:
                with self.assertRaisesRegex(RuntimeError, "Spazio insufficiente"):
                    backup.fai_pre_beta("1.7.8", "1.8.0-beta.1", log=lambda *_: None)
                copia.assert_not_called()

    def test_f25_08_spazio_esaurito_dopo_preflight(self):
        import errno
        with tempfile.TemporaryDirectory() as base:
            src = Path(base, "dati")
            dst = Path(base, "backup")
            src.mkdir()
            (src / "stato.json").write_text("{}", encoding="utf-8")
            with mock.patch.object(backup.android, "cartella_dati", return_value=str(src)), \
                 mock.patch.object(backup, "destinazione", return_value=str(dst)), \
                 mock.patch.object(backup, "_valida_volume_backup_beta"):
                precedente = backup.fai_pre_beta("1.7.8", "1.8.0-beta.1", log=lambda *_: None)
                prima = {str(p.relative_to(dst)): p.read_bytes()
                         for p in dst.rglob("*") if p.is_file()}
                self.assertTrue(prima)
                spazio = type("Spazio", (), {"total": 10**12, "used": 0, "free": 10**12})()
                with mock.patch.object(backup.shutil, "disk_usage", return_value=spazio), \
                     mock.patch.object(backup, "_copia_cartella",
                                       side_effect=OSError(errno.ENOSPC, "synthetic disk full")) as copia:
                    with self.assertRaises((OSError, RuntimeError)):
                        backup.fai_pre_beta("1.7.8", "1.8.0-beta.2", log=lambda *_: None)
                    copia.assert_called()
                self.assertEqual({str(p.relative_to(dst)): p.read_bytes()
                                  for p in dst.rglob("*") if p.is_file()}, prima)
                self.assertEqual(len(backup.elenco()), 1)
                self.assertEqual((src / "stato.json").read_text(encoding="utf-8"), "{}")

    def test_ripristino_backup_beta_verifica_hash_prima_di_toccare_dati_attivi(self):
        with tempfile.TemporaryDirectory() as base:
            destinazione = os.path.join(base, "backup")
            cartella_beta = os.path.join(destinazione, "beta")
            os.makedirs(os.path.join(cartella_beta, "MyCinema"))
            with open(os.path.join(cartella_beta, "manifest-beta.json"), "w", encoding="utf-8") as f:
                json.dump({"tipo": "backup-pre-beta", "verifica_hash": "sha256", "file": []}, f)
            dati_attivi = os.path.join(base, "dati-attivi")
            os.makedirs(dati_attivi)
            with mock.patch.object(backup, "destinazione", return_value=destinazione), \
                 mock.patch.object(backup.android, "cartella_dati", return_value=dati_attivi), \
                 mock.patch.object(backup, "_verifica_cartella_ripristino"), \
                 mock.patch.object(backup, "_verifica_hash_backup",
                                   side_effect=RuntimeError("hash non valida")) as verifica_hash, \
                 mock.patch.object(backup, "_copia_per_ripristino") as copia:
                with self.assertRaisesRegex(RuntimeError, "hash non valida"):
                    backup.ripristina_mycinema("beta")
                verifica_hash.assert_called_once()
                copia.assert_not_called()

    def test_recupero_ripristino_generale_interrotto_ripristina_copia_sicurezza(self):
        with tempfile.TemporaryDirectory() as base:
            dati = os.path.join(base, "dati")
            backup_root = os.path.join(base, "backup")
            sicurezza = os.path.join(backup_root, "Sicurezza ripristino prova")
            os.makedirs(dati)
            os.makedirs(os.path.join(sicurezza, "MyCinema"))
            with open(os.path.join(dati, "preferenze.json"), "w", encoding="utf-8") as f:
                f.write('{"stato":"nuovo"}')
            with open(os.path.join(sicurezza, "MyCinema", "preferenze.json"), "w", encoding="utf-8") as f:
                f.write('{"stato":"precedente"}')
            staging = tempfile.mkdtemp(prefix=".mycinema-ripristino-", dir=base)
            with open(os.path.join(staging, "ripristino.json"), "w", encoding="utf-8") as f:
                json.dump({"versione": 1, "stato": "applicazione",
                           "sicurezza": "Sicurezza ripristino prova"}, f)
            with mock.patch.object(backup, "destinazione", return_value=backup_root):
                recuperati = backup.recupera_ripristini_mycinema_interrotti(dati)
            with open(os.path.join(dati, "preferenze.json"), encoding="utf-8") as f:
                self.assertEqual(json.load(f)["stato"], "precedente")
            self.assertEqual(recuperati, [os.path.basename(staging)])
            self.assertFalse(os.path.exists(staging))

    def test_recupero_ripristino_generale_in_preparazione_non_modifica_dati(self):
        with tempfile.TemporaryDirectory() as base:
            dati = os.path.join(base, "dati")
            os.makedirs(dati)
            with open(os.path.join(dati, "preferenze.json"), "w", encoding="utf-8") as f:
                f.write('{"stato":"originale"}')
            staging = tempfile.mkdtemp(prefix=".mycinema-ripristino-", dir=base)
            with open(os.path.join(staging, "ripristino.json"), "w", encoding="utf-8") as f:
                json.dump({"versione": 1, "stato": "preparazione",
                           "sicurezza": "Sicurezza ripristino prova"}, f)
            with mock.patch.object(backup, "destinazione", return_value=os.path.join(base, "backup")):
                recuperati = backup.recupera_ripristini_mycinema_interrotti(dati)
            with open(os.path.join(dati, "preferenze.json"), encoding="utf-8") as f:
                self.assertEqual(json.load(f)["stato"], "originale")
            self.assertEqual(recuperati, [])
            self.assertFalse(os.path.exists(staging))

    def test_recupero_ripristino_generale_senza_snapshot_conserva_staging(self):
        with tempfile.TemporaryDirectory() as base:
            dati = os.path.join(base, "dati")
            backup_root = os.path.join(base, "backup")
            os.makedirs(dati)
            staging = tempfile.mkdtemp(prefix=".mycinema-ripristino-", dir=base)
            with open(os.path.join(staging, "ripristino.json"), "w", encoding="utf-8") as f:
                json.dump({"versione": 1, "stato": "applicazione",
                           "sicurezza": "Sicurezza ripristino mancante"}, f)
            with mock.patch.object(backup, "destinazione", return_value=backup_root):
                with self.assertRaises(RuntimeError):
                    backup.recupera_ripristini_mycinema_interrotti(dati)
            self.assertTrue(os.path.isfile(os.path.join(staging, "ripristino.json")))

    def test_backup_pre_beta_rifiuta_versione_non_valida(self):
        with self.assertRaises(ValueError):
            backup.fai_pre_beta("../dati", "1.8.0-beta.1")


    def test_copia_sqlite_database_grande_200_mib(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as base:
            src, dst = os.path.join(base, "grande.db"), os.path.join(base, "copia.db")
            dimensione = 200 * 1024 * 1024
            conn = sqlite3.connect(src)
            try:
                conn.execute("CREATE TABLE dati (contenuto BLOB NOT NULL)")
                conn.execute("INSERT INTO dati VALUES (zeroblob(?))", (dimensione,))
                conn.commit()
            finally:
                conn.close()

            self.assertGreaterEqual(os.path.getsize(src), dimensione)
            backup._copia_db(src, dst, attesa=5)
            copia = sqlite3.connect(dst)
            try:
                self.assertEqual(copia.execute("SELECT length(contenuto) FROM dati").fetchone()[0],
                                 dimensione)
                self.assertEqual(copia.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            finally:
                copia.close()

    def test_copia_sqlite_wal_con_scritture_continue(self):
        import sqlite3
        import threading
        with tempfile.TemporaryDirectory() as base:
            src, dst = os.path.join(base, "scritture.db"), os.path.join(base, "copia.db")
            iniziale = 30_000
            with contextlib.closing(sqlite3.connect(src)) as conn:
                self.assertEqual(conn.execute("PRAGMA journal_mode=WAL").fetchone()[0].lower(), "wal")
                conn.execute("PRAGMA wal_autocheckpoint=0")
                conn.execute("CREATE TABLE dati (id INTEGER PRIMARY KEY, valore TEXT NOT NULL)")
                conn.executemany("INSERT INTO dati(valore) VALUES (?)",
                                 [("x" * 1024,) for _ in range(iniziale)])
                conn.commit()

            avviato, termina = threading.Event(), threading.Event()
            errori = []

            def scrivi():
                writer = sqlite3.connect(src, timeout=5)
                try:
                    avviato.set()
                    indice = 0
                    while not termina.is_set():
                        try:
                            writer.execute("INSERT INTO dati(valore) VALUES (?)",
                                           (f"scrittura-concorrente-{indice}",))
                            writer.commit()
                            indice += 1
                        except sqlite3.Error as exc:
                            errori.append(str(exc))
                            break
                finally:
                    writer.close()

            thread = threading.Thread(target=scrivi, daemon=True)
            thread.start()
            try:
                self.assertTrue(avviato.wait(5))
                backup._copia_db(src, dst, attesa=5)
            finally:
                termina.set()
                thread.join(10)

            self.assertFalse(thread.is_alive(), "Il thread di scrittura non si è fermato")
            self.assertEqual(errori, [])
            with contextlib.closing(sqlite3.connect(src)) as sorgente, \
                 contextlib.closing(sqlite3.connect(dst)) as copia:
                righe_sorgente = sorgente.execute("SELECT count(*) FROM dati").fetchone()[0]
                righe_copia = copia.execute("SELECT count(*) FROM dati").fetchone()[0]
                self.assertGreater(righe_sorgente, iniziale)
                self.assertGreaterEqual(righe_copia, iniziale)
                self.assertLessEqual(righe_copia, righe_sorgente)
                self.assertEqual(copia.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_copia_sqlite_scadenza_durante_vacuum_into(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as base:
            src, dst = os.path.join(base, "scadenza.db"), os.path.join(base, "copia.db")
            conn = sqlite3.connect(src)
            try:
                conn.execute("CREATE TABLE dati (valore TEXT NOT NULL)")
                conn.executemany("INSERT INTO dati VALUES (?)",
                                 [("x" * 2048,) for _ in range(20_000)])
                conn.commit()
            finally:
                conn.close()

            stop = backup._StopConScadenza(None, 60)
            with mock.patch.object(stop, "scaduto", return_value=True):
                with self.assertRaisesRegex(TimeoutError, "scadenza"):
                    backup._copia_db(src, dst, attesa=5, stop=stop)
            self.assertFalse(os.path.exists(dst), "La copia parziale non deve restare pubblicata")


    def test_backup_esclude_database_webview_occupato_nella_cartella_finestra(self):
        """Lo storage WebView2 è cache di processo: non deve rendere parziale il backup."""
        import sqlite3
        with tempfile.TemporaryDirectory() as base:
            sorgente = os.path.join(base, "dati")
            destinazione = os.path.join(base, "backup")
            webview = os.path.join(sorgente, "finestra", "EBWebView", "Default")
            os.makedirs(webview)
            with open(os.path.join(sorgente, "impostazioni.json"), "w", encoding="utf-8") as f:
                f.write("{}")
            db = os.path.join(webview, "declarative_performance_observer.db")
            with contextlib.closing(sqlite3.connect(db, isolation_level=None)) as occupato:
                occupato.execute("CREATE TABLE prova (id INTEGER)")
                occupato.execute("BEGIN EXCLUSIVE")
                copia_originale = backup._copia_db

                def copia_con_attesa_breve(da, a, *_, **opzioni):
                    return copia_originale(da, a, **dict(opzioni, attesa=0.1))

                try:
                    with mock.patch.object(backup.android, "cartella_dati", return_value=sorgente), \
                         mock.patch.object(backup, "destinazione", return_value=destinazione), \
                         mock.patch.object(backup, "_copia_db", side_effect=copia_con_attesa_breve), \
                         mock.patch.object(backup.impostazioni, "imposta"):
                        cartella = backup.fai(log=lambda *_: None)
                    self.assertTrue(os.path.isdir(cartella))
                    self.assertTrue(os.path.isfile(os.path.join(cartella, "MyCinema", "impostazioni.json")))
                    self.assertFalse(os.path.exists(os.path.join(cartella, "MyCinema", "finestra")))
                finally:
                    occupato.execute("ROLLBACK")

    def test_database_occupato_fuori_dalle_esclusioni_rende_backup_parziale(self):
        """Un DB occupato in una cartella normale resta un errore bloccante."""
        import sqlite3
        with tempfile.TemporaryDirectory() as base:
            sorgente = os.path.join(base, "dati")
            destinazione = os.path.join(base, "backup")
            cartella = os.path.join(sorgente, "dati_utente")
            os.makedirs(cartella)
            with open(os.path.join(sorgente, "impostazioni.json"), "w", encoding="utf-8") as f:
                f.write("{}")
            db = os.path.join(cartella, "dati.db")
            with contextlib.closing(sqlite3.connect(db, isolation_level=None)) as occupato:
                occupato.execute("CREATE TABLE prova (id INTEGER)")
                occupato.execute("BEGIN EXCLUSIVE")
                copia_originale = backup._copia_db

                def copia_con_attesa_breve(da, a, *_, **opzioni):
                    return copia_originale(da, a, **dict(opzioni, attesa=0.1))

                try:
                    with mock.patch.object(backup.android, "cartella_dati", return_value=sorgente), \
                         mock.patch.object(backup, "destinazione", return_value=destinazione), \
                         mock.patch.object(backup, "_copia_db", side_effect=copia_con_attesa_breve), \
                         mock.patch.object(backup.impostazioni, "imposta"):
                        with self.assertRaisesRegex(backup.BackupParzialeError, "dati.db"):
                            backup.fai(log=lambda *_: None)
                finally:
                    occupato.execute("ROLLBACK")

    def test_ripristino_non_cancella_ne_modifica_la_cartella_finestra(self):
        """La cartella WebView2 già presente resta intatta anche se assente nel backup."""
        with tempfile.TemporaryDirectory() as base:
            sorgente = os.path.join(base, "backup", "MyCinema")
            attiva = os.path.join(base, "dati")
            os.makedirs(sorgente)
            webview = os.path.join(attiva, "finestra", "EBWebView", "Default")
            os.makedirs(webview)
            profilo = os.path.join(webview, "Preferences")
            with open(profilo, "w", encoding="utf-8") as f:
                f.write('{"profilo":"da conservare"}')
            with open(os.path.join(sorgente, "impostazioni.json"), "w", encoding="utf-8") as f:
                f.write("{}")

            backup._sincronizza_ripristino(sorgente, attiva)

            with open(profilo, encoding="utf-8") as f:
                self.assertEqual(f.read(), '{"profilo":"da conservare"}')
            self.assertTrue(os.path.isdir(webview))
            self.assertTrue(os.path.isfile(os.path.join(attiva, "impostazioni.json")))


    def test_backup_registro_finale_contiene_nome_tipo_file_e_non_percorso(self):
        with tempfile.TemporaryDirectory(prefix="PERCORSO_TRAPPOLA_") as base:
            sorgente = os.path.join(base, "dati")
            destinazione = os.path.join(base, "backup")
            os.makedirs(sorgente)
            with open(os.path.join(sorgente, "preferenze.json"), "w", encoding="utf-8") as f:
                f.write("{}")
            with mock.patch.object(backup.android, "cartella_dati", return_value=sorgente), \
                 mock.patch.object(backup, "destinazione", return_value=destinazione), \
                 mock.patch.object(backup.impostazioni, "imposta"):
                with self.assertLogs(level="INFO") as registri:
                    cart = backup.fai(log=lambda *_: None)
            finale = next(r for r in registri.output if "backup: completato" in r)
            self.assertIn("tipo=ordinario", finale)
            self.assertIn(os.path.basename(cart), finale)
            self.assertIn("file=1", finale)
            self.assertNotIn(base, "\n".join(registri.output))

    def test_backup_parziale_o_fallito_non_registra_completato(self):
        for errore in (backup.BackupParzialeError("copia parziale"), OSError("errore")):
            with mock.patch.object(backup, "_fai", side_effect=errore), \
                 mock.patch.object(backup, "_registra_esito"):
                atteso = "WARNING:root:backup: parziale" if isinstance(errore, backup.BackupParzialeError) \
                    else "ERROR:root:backup: fallito"
                # livello INFO: la riga «completato» è INFO, con WARNING la prova non potrebbe vederla
                with self.assertLogs(level="INFO") as registri:
                    with self.assertRaises(type(errore)):
                        backup.fai(log=lambda *_: None)
                self.assertTrue(any(r.startswith(atteso) for r in registri.output), registri.output)
                self.assertFalse(any("completato" in r for r in registri.output), registri.output)

    def test_ripristino_completo_registra_nome_file_e_nessun_percorso(self):
        with tempfile.TemporaryDirectory(prefix="PERCORSO_TRAPPOLA_") as base:
            backup_root = os.path.join(base, "backup")
            os.makedirs(os.path.join(backup_root, "backup-nominato", "MyCinema"))
            dati = os.path.join(base, "dati")
            os.makedirs(dati)
            with open(os.path.join(dati, "attivo.json"), "w", encoding="utf-8") as f:
                f.write("{}")
            def copia(_src, dst):
                os.makedirs(dst, exist_ok=True)
                with open(os.path.join(dst, "copia.json"), "w", encoding="utf-8") as f:
                    f.write("{}")
            with mock.patch.object(backup, "destinazione", return_value=backup_root), \
                 mock.patch.object(backup.android, "cartella_dati", return_value=dati), \
                 mock.patch.object(backup, "_verifica_cartella_ripristino", return_value=2), \
                 mock.patch.object(backup, "_percorsi_sovrapposti", return_value=False), \
                 mock.patch.object(backup, "_copia_per_ripristino", side_effect=copia), \
                 mock.patch.object(backup, "_sincronizza_ripristino"), \
                 mock.patch.object(backup, "_scrivi_journal_ripristino"):
                with self.assertLogs(level="INFO") as registri:
                    self.assertTrue(backup.ripristina_mycinema("backup-nominato"))
            finale = next(r for r in registri.output if "ripristino CineFresh: completato" in r)
            self.assertIn("nome=backup-nominato", finale)
            self.assertIn("file=2", finale)
            self.assertNotIn(base, "\n".join(registri.output))

    def test_ripristino_fallito_non_registra_completato(self):
        with tempfile.TemporaryDirectory(prefix="PERCORSO_TRAPPOLA_") as base:
            backup_root = os.path.join(base, "backup")
            os.makedirs(os.path.join(backup_root, "backup-nominato", "MyCinema"))
            dati = os.path.join(base, "dati")
            os.makedirs(dati)
            with open(os.path.join(dati, "attivo.json"), "w", encoding="utf-8") as f:
                f.write("{}")
            def copia(_src, dst):
                os.makedirs(dst, exist_ok=True)
                with open(os.path.join(dst, "copia.json"), "w", encoding="utf-8") as f:
                    f.write("{}")
            with mock.patch.object(backup, "destinazione", return_value=backup_root), \
                 mock.patch.object(backup.android, "cartella_dati", return_value=dati), \
                 mock.patch.object(backup, "_verifica_cartella_ripristino", return_value=2), \
                 mock.patch.object(backup, "_percorsi_sovrapposti", return_value=False), \
                 mock.patch.object(backup, "_copia_per_ripristino", side_effect=copia), \
                 mock.patch.object(backup, "_sincronizza_ripristino", side_effect=[RuntimeError("errore prova"), None]), \
                 mock.patch.object(backup, "_scrivi_journal_ripristino"):
                with self.assertLogs(level="INFO") as registri:   # «completato» è INFO
                    with self.assertRaises(RuntimeError):
                        backup.ripristina_mycinema("backup-nominato")
            self.assertTrue(any(r.startswith("ERROR:root:ripristino") for r in registri.output), registri.output)
            self.assertFalse(any("completato" in r for r in registri.output), registri.output)
            self.assertNotIn(base, "\n".join(registri.output))

    def test_ripristino_profilo_registra_nome_file_e_nessun_percorso(self):
        from core import profili
        with tempfile.TemporaryDirectory(prefix="PERCORSO_TRAPPOLA_") as base:
            backup_root = os.path.join(base, "backup")
            cart = os.path.join(backup_root, "backup-nominato", "MyCinema")
            sorgente = os.path.join(cart, "profili", "secondario")
            dati = os.path.join(base, "dati")
            os.makedirs(sorgente)
            os.makedirs(dati)
            with open(os.path.join(cart, "profili.json"), "w", encoding="utf-8") as f:
                json.dump({"profili": [{"id": "secondario"}]}, f)
            with open(os.path.join(sorgente, "stato.json"), "w", encoding="utf-8") as f:
                f.write("{}")
            registro = {"profili": [{"id": "secondario"}]}
            def copia(_src, dst):
                os.makedirs(dst, exist_ok=True)
                with open(os.path.join(dst, "stato.json"), "w", encoding="utf-8") as f:
                    f.write("{}")
            with mock.patch.object(backup, "destinazione", return_value=backup_root), \
                 mock.patch.object(backup.android, "cartella_dati", return_value=dati), \
                 mock.patch.object(backup, "_verifica_cartella_ripristino", return_value=1), \
                 mock.patch.object(backup, "_percorsi_sovrapposti", return_value=False), \
                 mock.patch.object(backup, "_copia_per_ripristino", side_effect=copia), \
                 mock.patch.object(backup, "_scrivi_journal_ripristino"), \
                 mock.patch.object(profili, "carica", return_value=registro), \
                 mock.patch.object(profili, "_valida"):
                with self.assertLogs(level="INFO") as registri:
                    risultato = backup.ripristina_profilo("backup-nominato", "secondario")
            finale = next(r for r in registri.output if "ripristino profilo: completato" in r)
            self.assertEqual(risultato["profilo"], "secondario")
            self.assertIn("nome=backup-nominato", finale)
            self.assertIn("file=1", finale)
            self.assertNotIn(base, "\n".join(registri.output))

    def test_ripristino_profilo_fallito_non_registra_completato(self):
        from core import profili
        with tempfile.TemporaryDirectory(prefix="PERCORSO_TRAPPOLA_") as base:
            backup_root = os.path.join(base, "backup")
            cart = os.path.join(backup_root, "backup-nominato", "MyCinema")
            sorgente = os.path.join(cart, "profili", "secondario")
            dati = os.path.join(base, "dati")
            os.makedirs(sorgente)
            os.makedirs(dati)
            with open(os.path.join(cart, "profili.json"), "w", encoding="utf-8") as f:
                json.dump({"profili": [{"id": "secondario"}]}, f)
            with open(os.path.join(sorgente, "stato.json"), "w", encoding="utf-8") as f:
                f.write("{}")
            registro = {"profili": [{"id": "secondario"}]}
            def copia(_src, dst):
                os.makedirs(dst, exist_ok=True)
                with open(os.path.join(dst, "stato.json"), "w", encoding="utf-8") as f:
                    f.write("{}")
            with mock.patch.object(backup, "destinazione", return_value=backup_root), \
                 mock.patch.object(backup.android, "cartella_dati", return_value=dati), \
                 mock.patch.object(backup, "_verifica_cartella_ripristino", return_value=1), \
                 mock.patch.object(backup, "_percorsi_sovrapposti", return_value=False), \
                 mock.patch.object(backup, "_copia_per_ripristino", side_effect=copia), \
                 mock.patch.object(backup, "_scrivi_journal_ripristino", side_effect=OSError("errore prova")), \
                 mock.patch.object(profili, "carica", return_value=registro), \
                 mock.patch.object(profili, "_valida"):
                with self.assertLogs(level="INFO") as registri:   # «completato» è INFO
                    with self.assertRaises(RuntimeError):
                        backup.ripristina_profilo("backup-nominato", "secondario")
            self.assertTrue(any(r.startswith("ERROR:root:ripristino") for r in registri.output), registri.output)
            self.assertFalse(any("completato" in r for r in registri.output), registri.output)
            self.assertNotIn(base, "\n".join(registri.output))

if __name__ == "__main__":
    unittest.main(verbosity=2)
