"""Prove di regressione per il ripristino protetto di MyCinema."""

import os
import sqlite3
import tempfile
import unittest
from unittest import mock

QUI = os.path.dirname(os.path.abspath(__file__))
import sys
sys.path.insert(0, os.path.dirname(QUI))

from core import archivio_db, backup  # noqa: E402


def setUpModule():
    cartella = tempfile.TemporaryDirectory(prefix="mycinema_ripristino_prova_")
    unittest.addModuleCleanup(cartella.cleanup)
    ambiente = mock.patch.dict(os.environ, {"LOCALAPPDATA": cartella.name})
    ambiente.start()
    unittest.addModuleCleanup(ambiente.stop)


class ProveRipristino(unittest.TestCase):
    def setUp(self):
        base = tempfile.TemporaryDirectory(prefix="mycinema_backup_test_")
        self.addCleanup(base.cleanup)
        self.base = base.name
        attiva = tempfile.TemporaryDirectory(prefix="mycinema_dati_test_")
        self.addCleanup(attiva.cleanup)
        self.attiva = attiva.name
        self.cart_backup = os.path.join(self.base, "2026-12-13 12.00.00", "MyCinema")
        os.makedirs(self.cart_backup)
        self.p_dest = mock.patch.object(backup, "destinazione", return_value=self.base)
        self.p_dati = mock.patch.object(backup.android, "cartella_dati", return_value=self.attiva)
        self.p_chiudi = mock.patch.object(archivio_db, "chiudi")
        self.p_dest.start()
        self.p_dati.start()
        self.p_chiudi.start()
        self.addCleanup(self.p_dest.stop)
        self.addCleanup(self.p_dati.stop)
        self.addCleanup(self._chiudi_archivio_temporaneo)
        self.addCleanup(self.p_chiudi.stop)

    def _chiudi_archivio_temporaneo(self):
        # Il mock di chiudi è già rimosso, ma il percorso temporaneo è
        # ancora attivo. Non aprire un database solo per la pulizia.
        if (archivio_db._conn is not None
                and archivio_db._percorso == os.path.join(self.attiva, "mycinema.db")):
            archivio_db.chiudi()

    def scrivi(self, cartella, nome, testo):
        percorso = os.path.join(cartella, nome)
        os.makedirs(os.path.dirname(percorso), exist_ok=True)
        with open(percorso, "w", encoding="utf-8") as f:
            f.write(testo)
        return percorso

    def test_ripristino_sostituisce_dati_e_rimuove_file_obsoleti(self):
        self.scrivi(self.cart_backup, "impostazioni.json", '{"tema":"Chiaro"}')
        self.scrivi(self.attiva, "impostazioni.json", '{"tema":"Scuro"}')
        self.scrivi(self.attiva, "vecchio.json", '{"da":"eliminare"}')
        self.scrivi(self.attiva, "locandine/cache.txt", "da conservare")
        self.scrivi(self.attiva, "cache/anteprime/indice.json", '{"fogli":1}')

        self.assertTrue(backup.ripristina_mycinema("2026-12-13 12.00.00"))
        with open(os.path.join(self.attiva, "impostazioni.json"), encoding="utf-8") as f:
            self.assertEqual(f.read(), '{"tema":"Chiaro"}')
        self.assertFalse(os.path.exists(os.path.join(self.attiva, "vecchio.json")))
        self.assertTrue(os.path.isfile(os.path.join(self.attiva, "locandine", "cache.txt")))
        with open(os.path.join(self.attiva, "cache", "anteprime", "indice.json"), encoding="utf-8") as f:
            self.assertEqual(f.read(), '{"fogli":1}')
        sicurezza = [n for n in os.listdir(self.base) if n.startswith("Sicurezza ripristino ")]
        self.assertEqual(len(sicurezza), 1)
        self.assertTrue(os.path.isfile(os.path.join(self.base, sicurezza[0], "MyCinema", "vecchio.json")))
        self.assertEqual(backup.elenco(), ["2026-12-13 12.00.00"])

    def test_ripristino_sqlite_svuota_cache_e_riapre_i_dati_del_backup(self):
        import json
        from contextlib import closing

        self.scrivi(self.cart_backup, "impostazioni.json", '{"tema":"Backup"}')
        db_backup = os.path.join(self.cart_backup, "mycinema.db")
        with closing(sqlite3.connect(db_backup)) as conn, conn:
            conn.execute("CREATE TABLE a_test (k TEXT PRIMARY KEY, v TEXT NOT NULL)")
            conn.execute("INSERT INTO a_test VALUES (?, ?)",
                         ("voce", json.dumps({"valore": "backup"})))

        db_attivo = os.path.join(self.attiva, "mycinema.db")
        with closing(sqlite3.connect(db_attivo)) as conn, conn:
            conn.execute("CREATE TABLE a_test (k TEXT PRIMARY KEY, v TEXT NOT NULL)")
            conn.execute("INSERT INTO a_test VALUES (?, ?)",
                         ("voce", json.dumps({"valore": "attuale"})))

        # Rimuove il mock del setUp: qui serve verificare la vera chiusura SQLite.
        self.p_chiudi.stop()
        cache = archivio_db.archivio("test")
        self.assertEqual(cache["voce"], {"valore": "attuale"})
        cache["voce"] = {"valore": "modifica_da_salvare"}

        self.assertTrue(backup.ripristina_mycinema("2026-12-13 12.00.00"))
        # Anche un riferimento già consegnato deve vedere subito il database ripristinato.
        self.assertEqual(cache["voce"], {"valore": "backup"})
        self.assertIs(archivio_db.archivio("test"), cache)
        cache["dopo_ripristino"] = {"valore": "nuovo"}
        self.assertTrue(archivio_db.salva_tutti()["ok"])
        self.assertEqual(cache["dopo_ripristino"], {"valore": "nuovo"})

        # La copia di sicurezza deve invece contenere anche la modifica in cache
        # che era ancora in memoria prima del ripristino.
        sicurezza = next(n for n in os.listdir(self.base) if n.startswith("Sicurezza ripristino "))
        db_sicurezza = os.path.join(self.base, sicurezza, "MyCinema", "mycinema.db")
        with closing(sqlite3.connect(db_sicurezza)) as conn:
            valore = conn.execute("SELECT v FROM a_test WHERE k='voce'").fetchone()[0]
        self.assertEqual(json.loads(valore), {"valore": "modifica_da_salvare"})
        archivio_db.chiudi()

    def test_database_corrotto_blocca_prima_di_modificare_i_dati(self):
        self.scrivi(self.attiva, "impostazioni.json", "stato attuale")
        self.scrivi(self.cart_backup, "impostazioni.json", "stato backup")
        self.scrivi(self.cart_backup, "mycinema.db", "non è sqlite")
        with self.assertRaises(Exception):
            backup.ripristina_mycinema("2026-12-13 12.00.00")
        with open(os.path.join(self.attiva, "impostazioni.json"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "stato attuale")

    def test_backup_senza_file_ripristinabili_viene_rifiutato(self):
        with self.assertRaisesRegex(RuntimeError, "non contiene file"):
            backup.ripristina_mycinema("2026-12-13 12.00.00")

    def test_registro_troncato_non_sostituisce_quello_attivo(self):
        self.scrivi(self.attiva, "riprese.json", '{"voci":{}}')
        for guasto in ('{"voci":', '[]', '{"voci":false}'):
            self.scrivi(self.cart_backup, "riprese.json", guasto)
            with self.assertRaises(RuntimeError):
                backup.ripristina_mycinema("2026-12-13 12.00.00")
            with open(os.path.join(self.attiva, "riprese.json"), encoding="utf-8") as f:
                self.assertEqual(f.read(), '{"voci":{}}')

    def test_cartella_illeggibile_durante_applicazione(self):
        for cartella in (self.cart_backup, self.attiva):
            self.scrivi(cartella, "profili/lista.json", "[]")
        scan = os.scandir
        applica = backup._sincronizza_ripristino
        def applicazione(sorgente, attiva):
            if os.path.basename(sorgente) != "nuovi":
                return applica(sorgente, attiva)
            def errore(p):
                if p == os.path.join(sorgente, "profili"):
                    raise PermissionError("busy")
                return scan(p)
            with mock.patch.object(backup, "_verifica_albero_sicuro"), mock.patch.object(os, "scandir", errore):
                return applica(sorgente, attiva)
        with mock.patch.object(backup, "_sincronizza_ripristino", applicazione), self.assertRaisesRegex(RuntimeError, "ripristinati"):
            backup.ripristina_mycinema("2026-12-13 12.00.00")
        self.assertTrue(os.path.isfile(os.path.join(self.attiva, "profili", "lista.json")))

    def test_errore_durante_applicazione_attiva_rollback(self):
        self.scrivi(self.cart_backup, "impostazioni.json", '{"origine":"backup"}')
        self.scrivi(self.attiva, "impostazioni.json", "attuale")
        self.scrivi(self.attiva, "extra.json", "da mantenere dopo rollback")
        originale = backup._sincronizza_ripristino
        chiamate = {"n": 0}

        def fallisce_una_volta(sorgente, destinazione):
            chiamate["n"] += 1
            if chiamate["n"] == 1:
                raise OSError("errore simulato durante applicazione")
            return originale(sorgente, destinazione)

        with mock.patch.object(backup, "_sincronizza_ripristino", side_effect=fallisce_una_volta):
            with self.assertRaisesRegex(RuntimeError, "dati precedenti sono stati ripristinati"):
                backup.ripristina_mycinema("2026-12-13 12.00.00")
        with open(os.path.join(self.attiva, "impostazioni.json"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "attuale")
        with open(os.path.join(self.attiva, "extra.json"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "da mantenere dopo rollback")

    def test_errore_in_staging_non_modifica_i_dati_attuali(self):
        self.scrivi(self.cart_backup, "impostazioni.json", "backup")
        self.scrivi(self.attiva, "impostazioni.json", "attuale")
        with mock.patch.object(backup, "_copia_per_ripristino", side_effect=OSError("disco pieno")):
            with self.assertRaisesRegex(OSError, "disco pieno"):
                backup.ripristina_mycinema("2026-12-13 12.00.00")
        with open(os.path.join(self.attiva, "impostazioni.json"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "attuale")

    def test_percorsi_su_unita_diverse_non_sono_sovrapposti(self):
        with mock.patch.object(backup.os.path, "commonpath", side_effect=ValueError("drive diversi")):
            self.assertFalse(backup._percorsi_sovrapposti(r"C:\\Backup", r"D:\\MyCinema"))

    def test_manifest_beta_non_puo_essere_declassato(self):
        import json
        self.scrivi(self.cart_backup, "impostazioni.json", "backup")
        attivo = self.scrivi(self.attiva, "impostazioni.json", "attuale")
        cart = os.path.dirname(self.cart_backup)
        for valore in ([], {}, {"tipo": "altro"}, {"tipo": "backup-pre-beta"}):
            with self.subTest(valore=valore):
                self.scrivi(cart, "manifest-beta.json", json.dumps(valore))
                for ripristina in (lambda: backup.ripristina_mycinema(os.path.basename(cart)),
                                   lambda: backup.ripristina_profilo(os.path.basename(cart), "principale")):
                    with mock.patch.object(backup, "_copia_per_ripristino") as copia:
                        with self.assertRaisesRegex(RuntimeError, "[Mm]anifest|SHA-256"):
                            ripristina()
                        copia.assert_not_called()
        with open(attivo, encoding="utf-8") as f:
            self.assertEqual(f.read(), "attuale")

    def test_backup_beta_senza_manifest_rifiutato(self):
        self.scrivi(self.cart_backup, "impostazioni.json", "backup")
        cart = os.path.dirname(self.cart_backup)
        nome = "Beta pre-release 1.8.0-beta.23"
        os.rename(cart, os.path.join(self.base, nome))
        with mock.patch.object(backup, "_copia_per_ripristino") as copia:
            with self.assertRaisesRegex(RuntimeError, "Manifest.*mancante"):
                backup.ripristina_mycinema(nome)
            copia.assert_not_called()

    def test_ripristino_profilo_verifica_hash_prima_di_accedere_ai_dati(self):
        import json
        self.scrivi(self.cart_backup, "impostazioni.json", "backup")
        cart = os.path.dirname(self.cart_backup)
        self.scrivi(cart, "manifest-beta.json", json.dumps({
            "tipo": "backup-pre-beta", "verifica_hash": "sha256", "file": []
        }))
        with mock.patch.object(backup, "_copia_per_ripristino") as copia:
            with self.assertRaisesRegex(RuntimeError, "inventario"):
                backup.ripristina_profilo(os.path.basename(cart), "principale")
            copia.assert_not_called()

    def test_ripristino_profilo_rifiuta_reset_serie_non_valido(self):
        import json
        backup_profilo = os.path.join(self.cart_backup, "profili", "secondario")
        registro = {"versione": 1, "attivo": "secondario",
                    "profili": [{"id": "secondario", "nome": "Secondo"}]}
        self.scrivi(self.cart_backup, "profili.json", json.dumps(registro))
        self.scrivi(self.attiva, "profili.json", json.dumps(registro))
        attivo = self.scrivi(os.path.join(self.attiva, "profili", "secondario"),
                            "riprese.json", '{"voci":{}}')
        self.scrivi(backup_profilo, "riprese.json", '{"voci":{},"reset_serie":{"dark|regolari":false}}')
        with mock.patch.object(backup, "_copia_per_ripristino") as copia:
            with self.assertRaisesRegex(RuntimeError, "Archivio JSON del profilo danneggiato"):
                backup.ripristina_profilo(os.path.basename(os.path.dirname(self.cart_backup)), "secondario")
            copia.assert_not_called()
        with open(attivo, encoding="utf-8") as f:
            self.assertEqual(f.read(), '{"voci":{}}')

    def test_ripristino_rifiuta_reparse_point_prima_di_mutare_dati(self):
        import stat
        from types import SimpleNamespace
        self.scrivi(self.cart_backup, "impostazioni.json", "backup")
        attivo = self.scrivi(self.attiva, "impostazioni.json", "attuale")
        cart = os.path.join(self.attiva, "profili")
        os.makedirs(cart)
        lstat = os.lstat
        def simulato(percorso, *args, **kwargs):
            info = lstat(percorso, *args, **kwargs)
            if os.path.normcase(os.fspath(percorso)) == os.path.normcase(cart):
                return SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0x400)
            return info
        with mock.patch.object(backup.os, "lstat", side_effect=simulato):
            with self.assertRaisesRegex(RuntimeError, "collegamento"):
                backup._sincronizza_ripristino(self.cart_backup, self.attiva)
        with open(attivo, encoding="utf-8") as f:
            self.assertEqual(f.read(), "attuale")

    def test_recupero_generale_usa_volume_originale_non_preferenze_ripristinate(self):
        import json
        with tempfile.TemporaryDirectory() as root:
            attiva = os.path.join(root, "dati")
            base = os.path.join(root, "backup-originale")
            nome = "Sicurezza ripristino prova"
            file_attivo = self.scrivi(attiva, "stato.json", "nuovo")
            self.scrivi(os.path.join(base, nome, "MyCinema"), "stato.json", "precedente")
            staging = tempfile.mkdtemp(prefix=".mycinema-ripristino-", dir=root)
            self.scrivi(staging, "ripristino.json", json.dumps({
                "versione": 1, "stato": "applicazione", "sicurezza": nome,
                "base_sicurezza": base,
            }))
            with mock.patch.object(backup, "destinazione", return_value=os.path.join(root, "backup-diverso")) as dest:
                self.assertEqual(backup.recupera_ripristini_mycinema_interrotti(attiva), [os.path.basename(staging)])
                dest.assert_not_called()
            with open(file_attivo, encoding="utf-8") as f:
                self.assertEqual(f.read(), "precedente")
            self.assertFalse(os.path.exists(staging))

    def test_recupero_profilo_prepara_entrambe_le_copie_prima_di_eliminare(self):
        import json
        with tempfile.TemporaryDirectory() as root:
            attiva = os.path.join(root, "dati")
            profilo = os.path.join(attiva, "profili", "secondario")
            file_attivo = self.scrivi(profilo, "stato.json", "nuovo")
            cred_attiva = self.scrivi(os.path.join(attiva, "credenziali"), "secondario.dpapi", "nuova")
            staging = tempfile.mkdtemp(prefix=".mycinema-profilo-", dir=root)
            self.scrivi(os.path.join(staging, "precedente"), "stato.json", "precedente")
            self.scrivi(staging, "ripristino.json", json.dumps({
                "versione": 1, "profilo_id": "secondario", "aveva_profilo": True,
                "aveva_credenziale": True, "confermato": False,
            }))
            with self.assertRaisesRegex(RuntimeError, "credenziali"):
                backup.recupera_ripristini_profili_interrotti(attiva)
            with open(file_attivo, encoding="utf-8") as f:
                self.assertEqual(f.read(), "nuovo")
            self.scrivi(staging, "credenziale-precedente.dpapi", "precedente")
            with mock.patch.object(backup.shutil, "copytree", side_effect=OSError("disco pieno")):
                with self.assertRaisesRegex(RuntimeError, "disco pieno"):
                    backup.recupera_ripristini_profili_interrotti(attiva)
            with open(file_attivo, encoding="utf-8") as f:
                self.assertEqual(f.read(), "nuovo")
            with open(cred_attiva, encoding="utf-8") as f:
                self.assertEqual(f.read(), "nuova")
            self.assertTrue(os.path.isfile(os.path.join(staging, "ripristino.json")))
            self.assertEqual(backup.recupera_ripristini_profili_interrotti(attiva), ["secondario"])
            with open(file_attivo, encoding="utf-8") as f:
                self.assertEqual(f.read(), "precedente")
            with open(cred_attiva, encoding="utf-8") as f:
                self.assertEqual(f.read(), "precedente")
            self.assertFalse(os.path.exists(staging))

    def test_ripristino_profilo_snapshot_pronto_prima_del_journal(self):
        import json
        from core import profili
        backup_profilo = os.path.join(self.cart_backup, "profili", "secondario")
        self.scrivi(backup_profilo, "stato.json", '{"stato":"nuovo"}')
        registro = {"profili": [{"id": "secondario"}]}
        self.scrivi(self.cart_backup, "profili.json", json.dumps(registro))
        file_attivo = self.scrivi(os.path.join(self.attiva, "profili", "secondario"),
                                   "stato.json", '{"stato":"precedente"}')
        def interrompi(percorso, dati):
            self.assertFalse(dati["confermato"])
            snapshot = os.path.join(os.path.dirname(percorso), "precedente", "stato.json")
            with open(snapshot, encoding="utf-8") as f:
                self.assertEqual(json.load(f)["stato"], "precedente")
            with open(file_attivo, encoding="utf-8") as f:
                self.assertEqual(json.load(f)["stato"], "precedente")
            raise OSError("interruzione simulata")
        with mock.patch.object(profili, "carica", return_value=registro), \
             mock.patch.object(profili, "_valida"), \
             mock.patch.object(backup, "_scrivi_journal_ripristino", side_effect=interrompi):
            with self.assertRaisesRegex(RuntimeError, "interruzione simulata"):
                backup.ripristina_profilo(os.path.basename(os.path.dirname(self.cart_backup)), "secondario")
        with open(file_attivo, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["stato"], "precedente")

    def test_nome_backup_non_puo_uscire_dalla_cartella(self):
        with self.assertRaisesRegex(RuntimeError, "nome del backup non valido"):
            backup.ripristina_mycinema("../altro")


if __name__ == "__main__":
    unittest.main(verbosity=2)
