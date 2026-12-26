"""«Backup ora» mentre guardi: parte, va piano, non blocca chi scrive e la copia resta coerente."""
import os
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import attivita, backup, coordinatore, impostazioni  # noqa: E402
from core.ui_web_pagine import Pagine  # noqa: E402

BACKUP = "Backup di MyCinema"


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.radice = Path(tmp.name)
        ambiente = patch.dict(os.environ, {"LOCALAPPDATA": tmp.name, "PROGRAMDATA": str(self.radice / "pd")})
        ambiente.start()
        self.addCleanup(ambiente.stop)
        impostazioni._cache.update({"firma": None, "dati": None})
        self.addCleanup(impostazioni._cache.update, {"firma": None, "dati": None})

    def _db(self, nome, journal="WAL", righe=3000):
        percorso = str(self.radice / nome)
        with closing(sqlite3.connect(percorso)) as db:
            db.execute(f"PRAGMA journal_mode={journal}")
            db.execute("CREATE TABLE visti(id INTEGER PRIMARY KEY, dati TEXT)")
            db.executemany("INSERT INTO visti(dati) VALUES(?)", (("x" * 900,) for _ in range(righe)))
            db.execute("CREATE TABLE coppia(a INTEGER, b INTEGER)")
            db.execute("INSERT INTO coppia VALUES(0, 0)")
            db.commit()
        return percorso


class ProveAmmissione(Base):
    def setUp(self):
        super().setUp()
        for p in (patch.object(coordinatore, "lavori_pesanti", return_value=[]),
                  patch.object(attivita, "_in_corso", {})):
            p.start()
            self.addCleanup(p.stop)

    def test_automatico_e_manuale_in_visione_ma_non_automatico_in_gioco_o_pausa(self):
        from core import peso
        app = SimpleNamespace(guardando=True, gioco=False, pagine={})
        with patch.object(coordinatore, "basso_regime", return_value=True), patch.object(peso, "in_affanno", return_value=False):
            for manuale in (False, True):
                with coordinatore.lavoro(BACKUP, app, manuale=manuale):
                    self.assertEqual(coordinatore.occupato(app), BACKUP)
                    self.assertEqual(coordinatore.limite_backup(app), coordinatore.VELOCITA_BACKUP)
                    with patch.object(peso, "in_affanno", return_value=True):
                        self.assertEqual(coordinatore.limite_backup(app), 1024*1024)
            app.guardando, app.gioco = False, True
            with self.assertRaises(coordinatore.Occupato), coordinatore.lavoro(BACKUP, app):
                pass
            with coordinatore.lavoro(BACKUP, app, manuale=True):
                self.assertEqual(coordinatore.limite_backup(app), coordinatore.VELOCITA_BACKUP)
        app.guardando, app.gioco = True, False
        with patch.object(coordinatore, "basso_regime", return_value=False):
            with self.assertRaises(coordinatore.Occupato), coordinatore.lavoro(BACKUP, app):
                pass
        self.assertIsNone(coordinatore.limite_backup(SimpleNamespace(guardando=False)))

    def test_manuale_non_si_accavalla_e_dice_quanto_manca(self):
        app = SimpleNamespace(guardando=True, pagine={})
        with coordinatore.lavoro("Telefono: copio Dark", app) as i:
            with self.assertRaises(coordinatore.Occupato) as senza, coordinatore.lavoro(BACKUP, app, manuale=True):
                pass
            self.assertEqual(str(senza.exception), "Riprova più tardi: Telefono: copio Dark")
            attivita.dettaglio(i, "metà", 0.5)
            attivita._in_corso[i]["inizio"] = time.time() - 120
            with self.assertRaises(coordinatore.Occupato) as con, coordinatore.lavoro(BACKUP, app, manuale=True):
                pass
            self.assertRegex(str(con.exception), r"Telefono: copio Dark \(ancora circa 2 min 0\d s\)$")

    def test_backup_ora_dalla_pagina_usa_il_limite_del_momento(self):
        app = SimpleNamespace(guardando=True, gioco=False, pagine={}, archivio_media=None, _chiusura=threading.Event())
        pag = Pagine(app, SimpleNamespace())
        limiti, testi = [], []

        def fai(log, stop, avanzamento, limite):
            limiti.append(limite())
            avanzamento(0.2, "1 MB di 5 MB")
            app.guardando = False
            limiti.append(limite())
            avanzamento(0.8, "4 MB di 5 MB")
            return "cartella"
        with patch.object(pag, "_job", side_effect=lambda _k, _t, fn: fn(lambda t, *_: testi.append(t))), \
                patch.object(backup, "fai", side_effect=fai), patch("core.peso.in_affanno", return_value=False):
            self.assertEqual(pag.a_backup_ora({}), "Backup fatto: cartella")
        self.assertEqual(limiti, [coordinatore.VELOCITA_BACKUP, None])
        self.assertIn("piano", testi[0])
        self.assertNotIn("piano", testi[1])


class ProveRitmo(Base):
    def test_file_copiato_alla_velocita_massima_e_piena_quando_smetti(self):
        origine, copia = self.radice / "a", self.radice / "b"
        origine.write_bytes(os.urandom(1024 * 1024))
        attese = []
        for limite, minimo in ((2 * 1024 * 1024, 0.4), (None, 0)):
            ritmo = backup._Ritmo(lambda limite=limite: limite)
            attese.clear()
            with patch.object(backup.time, "sleep", side_effect=attese.append), \
                    patch.object(backup.time, "monotonic", return_value=1.0):
                ritmo.copia(origine, copia)
            self.assertEqual(copia.read_bytes(), origine.read_bytes())
            self.assertAlmostEqual(sum(attese), 0.5 if minimo else 0)

    def test_chiusura_interrompe_subito_una_copia_lenta(self):
        origine, stop = self.radice / "a", threading.Event()
        origine.write_bytes(b"x" * 1024 * 1024)
        threading.Timer(0.2, stop.set).start()
        inizio = time.monotonic()
        with self.assertRaises(InterruptedError):
            backup._Ritmo(lambda: 1024, stop).copia(origine, self.radice / "b")
        self.assertLess(time.monotonic() - inizio, 5)

    def test_database_in_uso_copiato_piano_senza_bloccare_chi_scrive(self):
        percorso, copia = self._db("archivio.db"), str(self.radice / "copia.db")
        fermo, attese, errori = threading.Event(), [], []

        def chi_scrive():
            try:
                with closing(sqlite3.connect(percorso, timeout=0.5)) as db:
                    n = 0
                    while not fermo.is_set():
                        n += 1
                        inizio = time.monotonic()
                        with db:   # le due colonne cambiano in due scritture della stessa transazione
                            db.execute("UPDATE coppia SET a=?", (n,))
                            db.execute("UPDATE coppia SET b=?", (n,))
                        attese.append(time.monotonic() - inizio)
                        time.sleep(0.005)
            except Exception as exc:
                errori.append(exc)
        filo = threading.Thread(target=chi_scrive)
        filo.start()
        pause = []
        ritmo = backup._Ritmo(lambda: 1)
        ritmo.LAVORO_DB_S = 0   # a ogni controllo, anche su una macchina velocissima
        vera = ritmo._attendi
        ritmo._attendi = lambda s: (pause.append(s), vera(0.05))
        try:
            backup._copia_db(percorso, copia, ritmo=ritmo)
        finally:
            fermo.set()
            filo.join(10)
        self.assertEqual(errori, [])
        self.assertTrue(pause, "la copia non ha rallentato")
        self.assertTrue(attese)
        with closing(sqlite3.connect(copia)) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            a, b = db.execute("SELECT a, b FROM coppia").fetchone()
            self.assertEqual(a, b)
            self.assertEqual(db.execute("SELECT count(*) FROM visti").fetchone()[0], 3000)

    def test_senza_wal_la_copia_non_tiene_il_blocco_piu_a_lungo(self):
        percorso = self._db("vecchio.db", journal="DELETE", righe=300)
        ritmo = backup._Ritmo(lambda: 1)
        with patch.object(ritmo, "database") as rallenta:
            backup._copia_db(percorso, str(self.radice / "copia.db"), ritmo=ritmo)
        rallenta.assert_not_called()

    def test_backup_completo_con_limite_uguale_a_quello_normale(self):
        from core import android
        dati = Path(android.cartella_dati())
        dati.mkdir(parents=True, exist_ok=True)
        (dati / "visti.json").write_text('{"film": {}}', encoding="utf-8")
        os.replace(self._db("j.db", righe=50), dati / "archivio.db")
        impostazioni.imposta("backup_cartella", str(self.radice / "bk"))
        contenuti = []
        for limite in (None, lambda: 50 * 1024 * 1024):
            cart = Path(backup.fai(lambda *_: None, limite=limite))
            contenuti.append(sorted(str(p.relative_to(cart)) for p in cart.rglob("*") if p.is_file()))
            self.assertEqual((cart / "MyCinema" / "visti.json").read_text(encoding="utf-8"), '{"film": {}}')
            time.sleep(1.1)
        self.assertEqual(contenuti[0], contenuti[1])
        self.assertIn(os.path.join("MyCinema", "archivio.db"), contenuti[1])


if __name__ == "__main__":
    unittest.main()
