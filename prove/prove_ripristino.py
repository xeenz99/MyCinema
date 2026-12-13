"""Prove di regressione per il ripristino protetto di MyCinema."""

import os
import sqlite3
import tempfile
import unittest
from unittest import mock

QUI = os.path.dirname(os.path.abspath(__file__))
import sys
sys.path.insert(0, os.path.dirname(QUI))
os.environ.setdefault("LOCALAPPDATA", tempfile.mkdtemp(prefix="mycinema_ripristino_test_"))

from core import archivio_db, backup  # noqa: E402


class ProveRipristino(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="mycinema_backup_test_")
        self.attiva = tempfile.mkdtemp(prefix="mycinema_dati_test_")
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
        self.addCleanup(self.p_chiudi.stop)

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

        self.assertTrue(backup.ripristina_mycinema("2026-12-13 12.00.00"))
        with open(os.path.join(self.attiva, "impostazioni.json"), encoding="utf-8") as f:
            self.assertEqual(f.read(), '{"tema":"Chiaro"}')
        self.assertFalse(os.path.exists(os.path.join(self.attiva, "vecchio.json")))
        self.assertTrue(os.path.isfile(os.path.join(self.attiva, "locandine", "cache.txt")))
        sicurezza = [n for n in os.listdir(self.base) if n.startswith("Sicurezza ripristino ")]
        self.assertEqual(len(sicurezza), 1)
        self.assertTrue(os.path.isfile(os.path.join(self.base, sicurezza[0], "MyCinema", "vecchio.json")))
        self.assertEqual(backup.elenco(), ["2026-12-13 12.00.00"])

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

    def test_errore_durante_applicazione_attiva_rollback(self):
        self.scrivi(self.cart_backup, "impostazioni.json", "backup")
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

    def test_nome_backup_non_puo_uscire_dalla_cartella(self):
        with self.assertRaisesRegex(RuntimeError, "nome del backup non valido"):
            backup.ripristina_mycinema("../altro")


if __name__ == "__main__":
    unittest.main(verbosity=2)
