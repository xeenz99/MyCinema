"""Regressione: cronologia e lista da vedere isolate tra profili."""
import json
import sqlite3
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import archivio_db, da_vedere, profili, visti


class ProvePercorsiProfili(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.patch = patch("core.android.cartella_dati", return_value=self.temp.name)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.addCleanup(self._chiudi_archivio_temporaneo)
        profili.salva({
            "versione": 1,
            "attivo": "principale",
            "profili": [
                {"id": "principale", "nome": "Principale", "jellyfin_id": None,
                 "jellyfin_utente": None, "creato": None},
                {"id": "secondo", "nome": "Secondo", "jellyfin_id": "jf-2",
                 "jellyfin_utente": "utente2", "creato": None},
            ],
        })

    def _chiudi_archivio_temporaneo(self):
        # I cleanup vengono eseguiti in ordine inverso: prima SQLite,
        # poi il ripristino del percorso e infine la rimozione della cartella.
        if (archivio_db._conn is not None
                and archivio_db._percorso == str(self.root / "mycinema.db")):
            archivio_db.chiudi()

    def test_cleanup_chiude_sqlite_prima_di_eliminare_la_cartella(self):
        cache = archivio_db.archivio("audit_pulizia_profili")
        cache["pendente"] = {"ok": True}
        connessione = archivio_db._conn
        self.assertTrue((self.root / "mycinema.db").is_file())

        self.assertTrue(self.doCleanups())

        self.assertIsNone(archivio_db._conn)
        self.assertIsNone(archivio_db._percorso)
        self.assertFalse(cache._sporchi)
        self.assertFalse(cache._letti)
        self.assertFalse(self.root.exists())
        with self.assertRaises(sqlite3.ProgrammingError):
            connessione.execute("SELECT 1")

    def test_cambio_database_salva_modifiche_e_isola_cache(self):
        cache = archivio_db.archivio("audit_cambio_database")
        altra = archivio_db.archivio("audit_seconda_cache")
        cache["calda"] = {"origine": "prima"}
        cache["da_eliminare"] = True
        cache.salva()
        self.assertEqual(cache["calda"], {"origine": "prima"})
        del cache["da_eliminare"]
        cache["pendente"] = {"salvato": True}
        altra["pendente"] = {"altra": True}
        precedente = archivio_db._conn
        nuovo = self.root / "secondo-db"

        with patch("core.android.cartella_dati", return_value=str(nuovo)):
            try:
                # Leggere dalla cache già esistente deve provocare il cambio DB.
                self.assertNotIn("calda", cache)
                self.assertNotIn("pendente", cache)
                self.assertNotIn("pendente", altra)
                with self.assertRaises(sqlite3.ProgrammingError):
                    precedente.execute("SELECT 1")
                self.assertEqual(archivio_db._percorso, str(nuovo / "mycinema.db"))
                cache["calda"] = {"origine": "seconda"}
                cache.salva()
            finally:
                # Chiude la seconda connessione mentre il suo percorso è attivo.
                if archivio_db._percorso == str(nuovo / "mycinema.db"):
                    archivio_db.chiudi()

        self.assertEqual(cache["calda"], {"origine": "prima"})
        self.assertEqual(cache["pendente"], {"salvato": True})
        self.assertEqual(altra["pendente"], {"altra": True})
        self.assertNotIn("da_eliminare", cache)

    def test_principale_usa_file_legacy_finche_non_migrati(self):
        legacy = self.root / "visti.json"
        legacy.write_text(json.dumps({"film": {"film-a": {"nome": "Film A"}}}),
                          encoding="utf-8")
        self.assertEqual(visti._file(), str(legacy))
        self.assertIn("film-a", visti.carica()["film"])

    def test_profili_secondari_non_leggono_i_file_legacy(self):
        (self.root / "visti.json").write_text(
            json.dumps({"film": {"privato-a": {"nome": "Privato A"}}}), encoding="utf-8")
        (self.root / "da_vedere.json").write_text(
            json.dumps([{"id": "privato-a", "tipo": "film", "nome": "Privato A"}]),
            encoding="utf-8")
        profili.imposta_attivo("secondo")
        self.assertEqual(visti.carica()["film"], {})
        self.assertEqual(da_vedere.elenco(), [])
        self.assertEqual(visti._file(), str(self.root / "profili" / "secondo" / "visti.json"))

    def test_scritture_e_letture_restano_separate_dopo_cambio_profilo(self):
        profili.imposta_attivo("principale")
        visti.salva({"serie": {}, "film": {"a": {"nome": "Solo A"}}, "tolti": {}})
        da_vedere._salva([{"id": "lista-a", "tipo": "film", "nome": "Lista A"}])

        profili.imposta_attivo("secondo")
        visti.salva({"serie": {}, "film": {"b": {"nome": "Solo B"}}, "tolti": {}})
        da_vedere._salva([{"id": "lista-b", "tipo": "film", "nome": "Lista B"}])

        profili.imposta_attivo("principale")
        self.assertEqual(set(visti.carica()["film"]), {"a"})
        self.assertEqual([x["id"] for x in da_vedere.elenco()], ["lista-a"])
        profili.imposta_attivo("secondo")
        self.assertEqual(set(visti.carica()["film"]), {"b"})
        self.assertEqual([x["id"] for x in da_vedere.elenco()], ["lista-b"])

    def test_migra_conferme_telefoniche_legacy_solo_al_principale(self):
        from core import impostazioni, visti_telefono
        legacy = {"vecchio-token": {"tipo": "film", "titolo": "Film legacy"}}
        impostazioni.salva({"tel_da_confermare": legacy})
        self.assertEqual(visti_telefono._attesa(), legacy)
        self.assertNotIn("tel_da_confermare", impostazioni.carica())
        self.assertTrue((self.root / "profili" / "principale" / "tel_da_confermare.json").is_file())

    def test_preferenze_personali_non_condivise_tra_profili(self):
        from core import impostazioni
        impostazioni._cache.update({"firma": None, "dati": None})
        impostazioni.salva({"tema": "Scuro", "sonno_attivo": False, "auto_cancella": False})
        self.assertFalse(impostazioni.carica()["sonno_attivo"])
        self.assertFalse(impostazioni.carica()["auto_cancella"])
        globali = json.loads((self.root / "impostazioni.json").read_text(encoding="utf-8"))
        self.assertNotIn("sonno_attivo", globali)
        self.assertNotIn("auto_cancella", globali)
        profili.imposta_attivo("secondo")
        self.assertTrue(impostazioni.carica()["sonno_attivo"])
        self.assertTrue(impostazioni.carica()["auto_cancella"])
        impostazioni.imposta("sonno_attivo", False)
        profili.imposta_attivo("principale")
        self.assertFalse(impostazioni.carica()["sonno_attivo"])
        profili.imposta_attivo("secondo")
        self.assertFalse(impostazioni.carica()["sonno_attivo"])

    def test_preferenze_legacy_principale_migrate_al_primo_salvataggio(self):
        from core import impostazioni
        legacy = {"tema": "Scuro", "sonno_attivo": False, "sonno_attesa_s": 50}
        (self.root / "impostazioni.json").write_text(json.dumps(legacy), encoding="utf-8")
        impostazioni._cache.update({"firma": None, "dati": None})
        self.assertFalse(impostazioni.carica()["sonno_attivo"])
        impostazioni.imposta("tema", "Chiaro")
        globali = json.loads((self.root / "impostazioni.json").read_text(encoding="utf-8"))
        personali = json.loads((self.root / "profili" / "principale" / "preferenze.json").read_text(encoding="utf-8"))
        self.assertNotIn("sonno_attivo", globali)
        self.assertFalse(personali["sonno_attivo"])
        self.assertEqual(personali["sonno_attesa_s"], 50)

    def test_conferme_visto_da_telefono_separate_tra_profili(self):
        from core import visti_telefono
        visti_telefono._salva_attesa({"token-a": {"tipo": "film", "titolo": "Solo A"}})
        self.assertIn("token-a", visti_telefono._attesa())
        profili.imposta_attivo("secondo")
        self.assertEqual(visti_telefono._attesa(), {})
        visti_telefono._salva_attesa({"token-b": {"tipo": "film", "titolo": "Solo B"}})
        profili.imposta_attivo("principale")
        self.assertEqual(visti_telefono._attesa()["token-a"]["titolo"], "Solo A")
        profili.imposta_attivo("secondo")
        self.assertEqual(visti_telefono._attesa()["token-b"]["titolo"], "Solo B")

    def test_segnalibri_sonno_separati_tra_profili(self):
        from core import sonno
        seg = {"quando": 123, "titoli_avanti": ["Serie S01E02"]}
        sonno._salva([seg])
        self.assertEqual(sonno.segnalibri(), [seg])
        profili.imposta_attivo("secondo")
        self.assertEqual(sonno.segnalibri(), [])
        altro = {"quando": 456, "titoli_avanti": ["Serie B S01E01"]}
        sonno._salva([altro])
        profili.imposta_attivo("principale")
        self.assertEqual(sonno.segnalibri(), [seg])
        profili.imposta_attivo("secondo")
        self.assertEqual(sonno.segnalibri(), [altro])

    def test_ripristino_selettivo_sostituisce_solo_il_profilo_scelto(self):
        import shutil
        from core import backup
        destinazione_backup = tempfile.TemporaryDirectory()
        self.addCleanup(destinazione_backup.cleanup)
        base = Path(destinazione_backup.name)
        cart = base / "backup-uno"
        root_backup = cart / "MyCinema"
        profilo_backup = root_backup / "profili" / "secondo"
        cred_backup = root_backup / "credenziali"
        profilo_backup.mkdir(parents=True)
        cred_backup.mkdir(parents=True)
        profili_backup = profili.carica()
        (root_backup / "profili.json").write_text(json.dumps(profili_backup), encoding="utf-8")
        (profilo_backup / "da_vedere.json").write_text(
            json.dumps([{"id": "nuovo", "tipo": "film", "nome": "Nuovo"}]), encoding="utf-8")
        (cred_backup / "secondo.dpapi").write_bytes(b"credenziale-nuova")
        attivo = self.root / "profili" / "secondo"
        attivo.mkdir(parents=True)
        (attivo / "da_vedere.json").write_text(
            json.dumps([{"id": "vecchio", "tipo": "film", "nome": "Vecchio"}]), encoding="utf-8")
        cred_attive = self.root / "credenziali" / "secondo.dpapi"
        cred_attive.parent.mkdir(parents=True)
        cred_attive.write_bytes(b"credenziale-vecchia")
        altro = self.root / "profili" / "principale"
        altro.mkdir(parents=True)
        (altro / "visti.json").write_text(json.dumps({"film": {"non-toccare": {}}}), encoding="utf-8")

        with patch("core.backup.destinazione", return_value=base), \
             patch("core.credenziali._decifra", return_value=json.dumps({"jellyfin_id": "jf-2"}).encode("utf-8")):
            esito = backup.ripristina_profilo("backup-uno", "secondo")

        self.assertEqual(esito["profilo"], "secondo")
        self.assertEqual(json.loads((attivo / "da_vedere.json").read_text(encoding="utf-8"))[0]["id"], "nuovo")
        self.assertEqual(cred_attive.read_bytes(), b"credenziale-nuova")
        self.assertEqual(json.loads((altro / "visti.json").read_text(encoding="utf-8"))["film"].keys(),
                         {"non-toccare"})
        sicurezza = Path(esito["sicurezza"])
        self.assertEqual(json.loads((sicurezza / "MyCinema" / "profili" / "secondo" /
                                     "da_vedere.json").read_text(encoding="utf-8"))[0]["id"], "vecchio")
        self.assertEqual((sicurezza / "MyCinema" / "credenziali" / "secondo.dpapi").read_bytes(),
                         b"credenziale-vecchia")

    def test_ripristino_selettivo_rifiuta_identita_jellyfin_diversa(self):
        from core import backup
        destinazione_backup = tempfile.TemporaryDirectory()
        self.addCleanup(destinazione_backup.cleanup)
        base = Path(destinazione_backup.name)
        cart = base / "backup-uno" / "MyCinema"
        profilo_backup = cart / "profili" / "secondo"
        profilo_backup.mkdir(parents=True)
        (cart / "profili.json").write_text(json.dumps({
            "versione": 1, "attivo": "principale",
            "profili": [
                {"id": "principale", "nome": "Principale", "jellyfin_id": None,
                 "jellyfin_utente": None, "creato": None},
                {"id": "secondo", "nome": "Secondo", "jellyfin_id": "jf-diverso",
                 "jellyfin_utente": "utente", "creato": None},
            ]}), encoding="utf-8")
        (profilo_backup / "da_vedere.json").write_text("[]", encoding="utf-8")
        cred = cart / "credenziali"
        cred.mkdir()
        (cred / "secondo.dpapi").write_bytes(b"credenziale")
        attivo = self.root / "profili" / "secondo"
        attivo.mkdir(parents=True)
        originale = attivo / "da_vedere.json"
        originale.write_text('[{"id":"non-toccare"}]', encoding="utf-8")
        with patch("core.backup.destinazione", return_value=base):
            with self.assertRaisesRegex(RuntimeError, "identità Jellyfin"):
                backup.ripristina_profilo("backup-uno", "secondo")
        self.assertEqual(originale.read_text(encoding="utf-8"), '[{"id":"non-toccare"}]')

    def test_ripristino_selettivo_rifiuta_assenza_credenziali_collegate(self):
        from core import backup
        destinazione_backup = tempfile.TemporaryDirectory()
        self.addCleanup(destinazione_backup.cleanup)
        base = Path(destinazione_backup.name)
        cart = base / "backup-uno" / "MyCinema"
        profilo_backup = cart / "profili" / "secondo"
        profilo_backup.mkdir(parents=True)
        (cart / "profili.json").write_text(json.dumps(profili.carica()), encoding="utf-8")
        (profilo_backup / "da_vedere.json").write_text("[]", encoding="utf-8")
        attivo = self.root / "profili" / "secondo"
        attivo.mkdir(parents=True)
        originale = attivo / "da_vedere.json"
        originale.write_text('[{"id":"non-toccare"}]', encoding="utf-8")
        with patch("core.backup.destinazione", return_value=base):
            with self.assertRaisesRegex(RuntimeError, "non contiene le credenziali"):
                backup.ripristina_profilo("backup-uno", "secondo")
        self.assertEqual(originale.read_text(encoding="utf-8"), '[{"id":"non-toccare"}]')

    def test_ripristino_selettivo_rimuove_credenziali_non_presenti_nel_backup(self):
        from core import backup
        destinazione_backup = tempfile.TemporaryDirectory()
        self.addCleanup(destinazione_backup.cleanup)
        base = Path(destinazione_backup.name)
        cart = base / "backup-uno" / "MyCinema"
        profilo_backup = cart / "profili" / "secondo"
        profilo_backup.mkdir(parents=True)
        registro = profili.carica()
        for voce in registro["profili"]:
            if voce["id"] == "secondo":
                voce["jellyfin_id"] = None
                voce["jellyfin_utente"] = None
        profili.salva(registro)
        (cart / "profili.json").write_text(json.dumps(registro), encoding="utf-8")
        (profilo_backup / "da_vedere.json").write_text("[]", encoding="utf-8")

        attivo = self.root / "profili" / "secondo"
        attivo.mkdir(parents=True)
        (attivo / "da_vedere.json").write_text('[{"id":"precedente"}]', encoding="utf-8")
        cred_attive = self.root / "credenziali" / "secondo.dpapi"
        cred_attive.parent.mkdir(parents=True)
        cred_attive.write_bytes(b"segreto-residuo")

        with patch("core.backup.destinazione", return_value=base):
            esito = backup.ripristina_profilo("backup-uno", "secondo")

        self.assertEqual(json.loads((attivo / "da_vedere.json").read_text(encoding="utf-8")), [])
        self.assertFalse(cred_attive.exists())
        copia_sicurezza = Path(esito["sicurezza"]) / "MyCinema" / "credenziali" / "secondo.dpapi"
        self.assertEqual(copia_sicurezza.read_bytes(), b"segreto-residuo")

    def test_ripristino_selettivo_rollback_se_fallisce_la_credenziale(self):
        from core import backup
        import os
        destinazione_backup = tempfile.TemporaryDirectory()
        self.addCleanup(destinazione_backup.cleanup)
        base = Path(destinazione_backup.name)
        cart = base / "backup-uno" / "MyCinema"
        profilo_backup = cart / "profili" / "secondo"
        profilo_backup.mkdir(parents=True)
        cred_backup = cart / "credenziali"
        cred_backup.mkdir()
        (cart / "profili.json").write_text(json.dumps(profili.carica()), encoding="utf-8")
        (profilo_backup / "da_vedere.json").write_text('[{"id":"nuovo"}]', encoding="utf-8")
        (cred_backup / "secondo.dpapi").write_bytes(b"credenziale-nuova")

        attivo = self.root / "profili" / "secondo"
        attivo.mkdir(parents=True)
        archivio = attivo / "da_vedere.json"
        archivio.write_text('[{"id":"precedente"}]', encoding="utf-8")
        cred_attive = self.root / "credenziali" / "secondo.dpapi"
        cred_attive.parent.mkdir(parents=True)
        cred_attive.write_bytes(b"credenziale-precedente")
        replace_reale = os.replace
        errore_iniettato = False

        def replace_controllato(sorgente, destinazione):
            nonlocal errore_iniettato
            if (not errore_iniettato and
                    str(sorgente).endswith(".dpapi.ripristino-tmp") and
                    os.path.normcase(str(destinazione)) == os.path.normcase(str(cred_attive))):
                errore_iniettato = True
                raise OSError("errore simulato durante la pubblicazione credenziali")
            return replace_reale(sorgente, destinazione)

        with (
            patch("core.backup.destinazione", return_value=base),
            patch("core.credenziali._decifra", return_value=json.dumps(
                {"jellyfin_id": "jf-2"}).encode("utf-8")),
            patch("core.backup.os.replace", side_effect=replace_controllato),
        ):
            with self.assertRaisesRegex(RuntimeError, "dati precedenti sono stati conservati"):
                backup.ripristina_profilo("backup-uno", "secondo")

        self.assertEqual(json.loads(archivio.read_text(encoding="utf-8"))[0]["id"], "precedente")
        self.assertEqual(cred_attive.read_bytes(), b"credenziale-precedente")
        self.assertFalse((cred_attive.parent / "secondo.dpapi.ripristino-tmp").exists())

    def test_ripristino_selettivo_rifiuta_profilo_non_presente_nel_backup(self):
        from core import backup
        destinazione_backup = tempfile.TemporaryDirectory()
        self.addCleanup(destinazione_backup.cleanup)
        base = Path(destinazione_backup.name)
        cart = base / "backup-uno" / "MyCinema"
        cart.mkdir(parents=True)
        (cart / "profili.json").write_text(json.dumps({"versione": 1, "attivo": "principale",
            "profili": [{"id": "principale", "nome": "Principale", "jellyfin_id": None,
                         "jellyfin_utente": None, "creato": None}]}), encoding="utf-8")
        (cart / "impostazioni.json").write_text("{}", encoding="utf-8")
        profilo = self.root / "profili" / "secondo"
        profilo.mkdir(parents=True)
        originale = profilo / "da_vedere.json"
        originale.write_text("[]", encoding="utf-8")
        with patch("core.backup.destinazione", return_value=base):
            with self.assertRaisesRegex(RuntimeError, "non contiene questo profilo"):
                backup.ripristina_profilo("backup-uno", "secondo")
        self.assertEqual(originale.read_text(encoding="utf-8"), "[]")

    def test_raccolta_separata_tra_profili(self):
        from core import raccolta
        stato_a = {"fatti": {"a.mkv": {"dimensione": 10}}, "da_controllare": {},
                   "ignorati": ["a.mkv"], "storico": []}
        raccolta.salva_stato(stato_a)
        profili.imposta_attivo("secondo")
        self.assertEqual(raccolta.stato()["ignorati"], [])
        stato_b = {"fatti": {"b.mkv": {"dimensione": 20}}, "da_controllare": {},
                   "ignorati": ["b.mkv"], "storico": []}
        raccolta.salva_stato(stato_b)
        profili.imposta_attivo("principale")
        self.assertEqual(raccolta.stato()["ignorati"], ["a.mkv"])
        profili.imposta_attivo("secondo")
        self.assertEqual(raccolta.stato()["ignorati"], ["b.mkv"])

    def test_impostazioni_e_registro_sincronizzazione_separati(self):
        from core import sincronizza
        config_a = {"cartella_pc": "C:/A", "cartella_tel": "/sdcard/A", "specchio": False,
                    "auto": True, "wifi": ["rete-a"]}
        sincronizza.salva_impostazioni(config_a)
        sincronizza._salva_copiati("device-a", "/sdcard/A", {"a.mkv"})
        profili.imposta_attivo("secondo")
        self.assertEqual(sincronizza.carica_impostazioni()["cartella_pc"], "")
        self.assertEqual(sincronizza.copiati_prima("device-a", "/sdcard/A"), set())
        config_b = {"cartella_pc": "D:/B", "cartella_tel": "/sdcard/B", "specchio": True,
                    "auto": False, "wifi": ["rete-b"]}
        sincronizza.salva_impostazioni(config_b)
        sincronizza._salva_copiati("device-a", "/sdcard/B", {"b.mkv"})
        profili.imposta_attivo("principale")
        self.assertEqual(sincronizza.carica_impostazioni(), config_a)
        self.assertEqual(sincronizza.copiati_prima("device-a", "/sdcard/A"), {"a.mkv"})
        profili.imposta_attivo("secondo")
        self.assertEqual(sincronizza.carica_impostazioni(), config_b)
        self.assertEqual(sincronizza.copiati_prima("device-a", "/sdcard/B"), {"b.mkv"})

    def test_stato_pulizia_visti_separato_tra_profili(self):
        from core import pulizia_visti
        legacy = self.root / "pulizia_visti.json"
        legacy.write_text(json.dumps({"tieni": ["legacy.mkv"], "liberati": 10, "ultimo_avviso": 1}),
                          encoding="utf-8")
        self.assertEqual(pulizia_visti.stato()["tieni"], ["legacy.mkv"])
        secondo = {"versione": 1, "attivo": "secondo", "profili": [
            {"id": "principale", "nome": "Principale", "jellyfin_id": None,
             "jellyfin_utente": None, "creato": None, "dati_migrati": False},
            {"id": "secondo", "nome": "Secondo", "jellyfin_id": "jf-2",
             "jellyfin_utente": "utente2", "creato": None, "dati_migrati": False},
        ]}
        profili.salva(secondo)
        self.assertEqual(pulizia_visti.stato()["tieni"], [])
        pulizia_visti.salva({"tieni": ["solo-secondo.mkv"], "liberati": 20, "ultimo_avviso": 2})
        self.assertEqual(json.loads(legacy.read_text(encoding="utf-8"))["tieni"], ["legacy.mkv"])
        profili.imposta_attivo("principale")
        self.assertEqual(pulizia_visti.stato()["tieni"], ["legacy.mkv"])
        profili.imposta_attivo("secondo")
        self.assertEqual(pulizia_visti.stato()["tieni"], ["solo-secondo.mkv"])

    def test_principale_passa_al_percorso_nuovo_solo_con_migrazione_confermata(self):
        legacy = self.root / "visti.json"
        legacy.write_text(json.dumps({"film": {"legacy": {"nome": "Legacy"}}}),
                          encoding="utf-8")
        dati = profili.carica()
        dati["profili"][0]["dati_migrati"] = True
        profili.salva(dati)
        percorso = Path(visti._file())
        self.assertEqual(percorso, self.root / "profili" / "principale" / "visti.json")
        self.assertTrue(legacy.is_file())
        self.assertEqual(json.loads(legacy.read_text(encoding="utf-8"))["film"]["legacy"]["nome"],
                         "Legacy")

    def test_scrittura_crea_cartella_e_non_lascia_temporanei(self):
        profili.imposta_attivo("secondo")
        visti.salva({"serie": {}, "film": {}, "tolti": {}})
        da_vedere._salva([])
        cartella = self.root / "profili" / "secondo"
        self.assertTrue((cartella / "visti.json").is_file())
        self.assertTrue((cartella / "da_vedere.json").is_file())
        self.assertFalse(list(cartella.glob("*.tmp")))


    def test_migrazione_principale_con_backup_verificato_conserva_legacy(self):
        import shutil
        from core import percorsi_profili
        backup_temp = tempfile.TemporaryDirectory()
        self.addCleanup(backup_temp.cleanup)
        contenuti = {
            "visti.json": {"serie": {}, "film": {"film-a": {"nome": "Film A"}}, "tolti": {}},
            "da_vedere.json": [{"id": "film-b", "tipo": "film", "nome": "Film B"}],
            "pulizia_visti.json": {"tieni": ["film-c.mkv"], "liberati": 123, "ultimo_avviso": 456},
            "sonno.json": [{"quando": 789, "titoli_avanti": ["Serie S01E03"]}],
            "tel_da_confermare.json": {"token-legacy": {"tipo": "film", "titolo": "Legacy"}},
            "preferenze.json": {"auto_cancella": False, "sonno_attivo": False},
            "raccolta.json": {"fatti": {}, "da_controllare": {}, "ignorati": [], "storico": []},
            "sincronizza.json": {"cartella_pc": "C:/Film", "cartella_tel": "/sdcard/Movies",
                                 "specchio": False, "auto": False, "wifi": []},
            "sync_device_a_sdcard_Movies.json": ["film-a.mkv"],
        }
        for nome, dati in contenuti.items():
            (self.root / nome).write_text(json.dumps(dati, ensure_ascii=False), encoding="utf-8")
        with patch("core.backup.destinazione", return_value=backup_temp.name), \
             patch("core.backup.cartella_jellyfin", return_value=None):
            esito = percorsi_profili.migra_principale()
        self.assertFalse(esito["gia_migrato"])
        self.assertEqual(set(esito["file"]), set(contenuti))
        self.assertTrue(Path(esito["backup"], "MyCinema", "visti.json").is_file())
        self.assertTrue(profili.attivo()["dati_migrati"])
        for nome, dati in contenuti.items():
            legacy = self.root / nome
            nuovo = self.root / "profili" / "principale" / nome
            self.assertTrue(legacy.is_file())
            self.assertTrue(nuovo.is_file())
            self.assertEqual(json.loads(legacy.read_text(encoding="utf-8")), dati)
            self.assertEqual(json.loads(nuovo.read_text(encoding="utf-8")), dati)
            self.assertEqual(Path(percorsi_profili.percorso_personale(nome)), nuovo)

    def test_migrazione_rollback_se_fallisce_la_seconda_pubblicazione(self):
        import os
        from core import percorsi_profili
        backup_temp = tempfile.TemporaryDirectory()
        self.addCleanup(backup_temp.cleanup)
        legacy_visti = {"serie": {}, "film": {"legacy": {"nome": "Legacy"}}, "tolti": {}}
        legacy_lista = [{"id": "nuovo", "tipo": "film", "nome": "Nuovo"}]
        (self.root / "visti.json").write_text(json.dumps(legacy_visti), encoding="utf-8")
        (self.root / "da_vedere.json").write_text(json.dumps(legacy_lista), encoding="utf-8")
        cartella_profilo = self.root / "profili" / "principale"
        cartella_profilo.mkdir(parents=True)
        preesistente = cartella_profilo / "visti.json"
        contenuto_precedente = {"serie": {}, "film": {"precedente": {"nome": "Precedente"}}, "tolti": {}}
        preesistente.write_text(json.dumps(contenuto_precedente), encoding="utf-8")
        replace_reale = os.replace
        pubblicazioni = 0

        def replace_con_errore(sorgente, destinazione):
            nonlocal pubblicazioni
            if (".migrazione-profili-" in str(sorgente)
                    and os.path.normcase(os.path.dirname(str(destinazione))) == os.path.normcase(str(cartella_profilo))):
                pubblicazioni += 1
                if pubblicazioni == 2:
                    raise OSError("errore simulato alla seconda pubblicazione")
            return replace_reale(sorgente, destinazione)

        with (
            patch("core.backup.destinazione", return_value=backup_temp.name),
            patch("core.backup.cartella_jellyfin", return_value=None),
            patch("core.percorsi_profili.os.replace", side_effect=replace_con_errore),
        ):
            with self.assertRaisesRegex(OSError, "seconda pubblicazione"):
                percorsi_profili.migra_principale()

        self.assertEqual(json.loads(preesistente.read_text(encoding="utf-8")), contenuto_precedente)
        self.assertFalse((cartella_profilo / "da_vedere.json").exists())
        self.assertFalse(profili.attivo().get("dati_migrati", False))
        self.assertEqual(json.loads((self.root / "visti.json").read_text(encoding="utf-8")), legacy_visti)
        self.assertEqual(json.loads((self.root / "da_vedere.json").read_text(encoding="utf-8")), legacy_lista)
        self.assertFalse(list((self.root / "profili").glob(".migrazione-profili-*")))

    def test_migrazione_estrare_preferenze_dal_json_globale_senza_modificarlo(self):
        from core import impostazioni, percorsi_profili
        backup_temp = tempfile.TemporaryDirectory()
        self.addCleanup(backup_temp.cleanup)
        originali = {"tema": "Scuro", "sonno_attivo": False, "auto_cancella": False}
        impostazioni_path = self.root / "impostazioni.json"
        impostazioni_path.write_text(json.dumps(originali), encoding="utf-8")
        impostazioni._cache.update({"firma": None, "dati": None})
        with patch("core.backup.destinazione", return_value=backup_temp.name), \
             patch("core.backup.cartella_jellyfin", return_value=None):
            esito = percorsi_profili.migra_principale()
        preferenze = json.loads((self.root / "profili" / "principale" / "preferenze.json").read_text(encoding="utf-8"))
        self.assertFalse(preferenze["sonno_attivo"])
        self.assertFalse(preferenze["auto_cancella"])
        globali = json.loads(impostazioni_path.read_text(encoding="utf-8"))
        self.assertNotIn("sonno_attivo", globali)
        self.assertNotIn("auto_cancella", globali)
        self.assertEqual(globali["tema"], "Scuro")
        backup_settings = Path(esito["backup"], "MyCinema", "impostazioni.json")
        self.assertEqual(json.loads(backup_settings.read_text(encoding="utf-8")), originali)
        self.assertTrue(profili.attivo()["dati_migrati"])

    def test_migrazione_non_sovrascrive_preferenze_gia_attive(self):
        from core import impostazioni, percorsi_profili
        backup_temp = tempfile.TemporaryDirectory()
        self.addCleanup(backup_temp.cleanup)
        principale = self.root / "profili" / "principale"
        principale.mkdir(parents=True)
        (principale / "preferenze.json").write_text(
            json.dumps({"sonno_attivo": True}), encoding="utf-8")
        (self.root / "preferenze.json").write_text(
            json.dumps({"sonno_attivo": False}), encoding="utf-8")
        (self.root / "visti.json").write_text(
            json.dumps({"serie": {}, "film": {}, "tolti": {}}), encoding="utf-8")
        impostazioni._cache.update({"firma": None, "dati": None})
        with patch("core.backup.destinazione", return_value=backup_temp.name), \
             patch("core.backup.cartella_jellyfin", return_value=None):
            percorsi_profili.migra_principale()
        self.assertEqual(json.loads((principale / "preferenze.json").read_text(encoding="utf-8")),
                         {"sonno_attivo": True})
        self.assertEqual(json.loads((self.root / "preferenze.json").read_text(encoding="utf-8")),
                         {"sonno_attivo": False})
        self.assertTrue(profili.attivo()["dati_migrati"])

    def test_migrazione_non_cambia_percorso_se_backup_fallisce(self):
        from core import percorsi_profili
        legacy = self.root / "visti.json"
        legacy.write_text(json.dumps({"serie": {}, "film": {}, "tolti": {}}), encoding="utf-8")
        with patch("core.backup.destinazione", return_value=self.temp.name + "-backup"), \
             patch("core.backup.fai", side_effect=RuntimeError("backup non riuscito")):
            with self.assertRaises(RuntimeError):
                percorsi_profili.migra_principale()
        self.assertFalse(profili.attivo().get("dati_migrati", False))
        self.assertEqual(Path(percorsi_profili.percorso_personale("visti.json")), legacy)
        self.assertFalse((self.root / "profili" / "principale" / "visti.json").exists())

    def test_migrazione_rifiuta_json_corrotto_prima_del_backup(self):
        from core import percorsi_profili
        (self.root / "da_vedere.json").write_text("{rotto", encoding="utf-8")
        with patch("core.backup.fai") as backup_fai:
            with self.assertRaises(RuntimeError):
                percorsi_profili.migra_principale()
        backup_fai.assert_not_called()
        self.assertFalse(profili.attivo().get("dati_migrati", False))
        self.assertEqual((self.root / "da_vedere.json").read_text(encoding="utf-8"), "{rotto")


    def test_ripristino_selettivo_rollback_se_fallisce_pubblicazione_profilo(self):
        import os
        from core import backup

        destinazione_backup = tempfile.TemporaryDirectory()
        self.addCleanup(destinazione_backup.cleanup)
        base = Path(destinazione_backup.name)
        cart = base / "backup-uno" / "MyCinema"
        profilo_backup = cart / "profili" / "secondo"
        cred_backup = cart / "credenziali"
        profilo_backup.mkdir(parents=True)
        cred_backup.mkdir(parents=True)
        registro = profili.carica()
        (cart / "profili.json").write_text(json.dumps(registro), encoding="utf-8")
        (profilo_backup / "da_vedere.json").write_text('[{"id":"nuovo"}]', encoding="utf-8")
        (cred_backup / "secondo.dpapi").write_bytes(b"credenziale-nuova")

        attivo = self.root / "profili" / "secondo"
        attivo.mkdir(parents=True)
        archivio = attivo / "da_vedere.json"
        archivio.write_text('[{"id":"precedente"}]', encoding="utf-8")
        cred_attive = self.root / "credenziali" / "secondo.dpapi"
        cred_attive.parent.mkdir(parents=True)
        cred_attive.write_bytes(b"credenziale-precedente")

        replace_reale = os.replace
        errore_iniettato = False

        def replace_controllato(sorgente, destinazione):
            nonlocal errore_iniettato
            if (not errore_iniettato
                    and os.path.basename(str(sorgente)) == "profilo"
                    and os.path.normcase(str(destinazione)) == os.path.normcase(str(attivo))):
                errore_iniettato = True
                raise OSError("errore simulato pubblicazione profilo")
            return replace_reale(sorgente, destinazione)

        with (
            patch("core.backup.destinazione", return_value=base),
            patch("core.credenziali._decifra", return_value=json.dumps(
                {"jellyfin_id": "jf-2"}).encode("utf-8")),
            patch("core.backup.os.replace", side_effect=replace_controllato),
        ):
            with self.assertRaisesRegex(RuntimeError, "dati precedenti sono stati conservati"):
                backup.ripristina_profilo("backup-uno", "secondo")

        self.assertTrue(errore_iniettato)
        self.assertEqual(json.loads(archivio.read_text(encoding="utf-8"))[0]["id"], "precedente")
        self.assertEqual(cred_attive.read_bytes(), b"credenziale-precedente")
        self.assertFalse(list(attivo.parent.glob(".mycinema-profilo-*")))


    def test_recupera_ripristino_interrotto_da_spegnimento(self):
        from core import backup
        base = self.root / "Ambiente" / "LocalAppData"
        dati = base / "MyCinema"
        staging = base / ".mycinema-profilo-crash"
        attivo = dati / "profili" / "secondo"
        precedente = staging / "precedente"
        cred = dati / "credenziali" / "secondo.dpapi"
        cred_precedente = staging / "credenziale-precedente.dpapi"
        attivo.mkdir(parents=True)
        staging.mkdir(parents=True)
        (attivo / "da_vedere.json").write_text('[{"id":"nuovo"}]', encoding="utf-8")
        precedente.mkdir()
        (precedente / "da_vedere.json").write_text('[{"id":"precedente"}]', encoding="utf-8")
        cred.parent.mkdir(parents=True)
        cred.write_bytes(b"credenziale-nuova")
        cred_precedente.write_bytes(b"credenziale-precedente")
        (staging / "ripristino.json").write_text(json.dumps({
            "versione": 1, "profilo_id": "secondo",
            "aveva_profilo": True, "aveva_credenziale": True,
            "confermato": False,
        }), encoding="utf-8")

        recuperati = backup.recupera_ripristini_profili_interrotti(dati)

        self.assertEqual(recuperati, ["secondo"])
        self.assertEqual(json.loads((attivo / "da_vedere.json").read_text(encoding="utf-8"))[0]["id"],
                         "precedente")
        self.assertEqual(cred.read_bytes(), b"credenziale-precedente")
        self.assertFalse(staging.exists())

    def test_recupero_rimuove_profilo_nuovo_se_prima_non_esisteva(self):
        from core import backup
        base = self.root / "Ambiente" / "LocalAppData"
        dati = base / "MyCinema"
        staging = base / ".mycinema-profilo-nuovo"
        attivo = dati / "profili" / "secondo"
        cred = dati / "credenziali" / "secondo.dpapi"
        attivo.mkdir(parents=True)
        staging.mkdir(parents=True)
        (attivo / "da_vedere.json").write_text("[]", encoding="utf-8")
        cred.parent.mkdir(parents=True)
        cred.write_bytes(b"credenziale-nuova")
        (staging / "ripristino.json").write_text(json.dumps({
            "versione": 1, "profilo_id": "secondo",
            "aveva_profilo": False, "aveva_credenziale": False,
            "confermato": False,
        }), encoding="utf-8")

        backup.recupera_ripristini_profili_interrotti(dati)

        self.assertFalse(attivo.exists())
        self.assertFalse(cred.exists())
        self.assertFalse(staging.exists())

    def test_recupero_pulisce_journal_confermato_senza_rollback(self):
        from core import backup
        base = self.root / "Ambiente" / "LocalAppData"
        dati = base / "MyCinema"
        staging = base / ".mycinema-profilo-confermato"
        attivo = dati / "profili" / "secondo"
        attivo.mkdir(parents=True)
        staging.mkdir(parents=True)
        (attivo / "da_vedere.json").write_text('[{"id":"nuovo"}]', encoding="utf-8")
        (staging / "ripristino.json").write_text(json.dumps({
            "versione": 1, "profilo_id": "secondo",
            "aveva_profilo": True, "aveva_credenziale": False,
            "confermato": True,
        }), encoding="utf-8")

        self.assertEqual(backup.recupera_ripristini_profili_interrotti(dati), [])
        self.assertEqual(json.loads((attivo / "da_vedere.json").read_text(encoding="utf-8"))[0]["id"],
                         "nuovo")
        self.assertFalse(staging.exists())


    def test_recupero_ripetibile_se_si_interrompe_anche_il_recupero(self):
        import os
        from core import backup
        base = self.root / "Ambiente" / "LocalAppData"
        dati = base / "MyCinema"
        staging = base / ".mycinema-profilo-doppio-crash"
        attivo = dati / "profili" / "secondo"
        precedente = staging / "precedente"
        cred = dati / "credenziali" / "secondo.dpapi"
        attivo.mkdir(parents=True)
        precedente.mkdir(parents=True)
        staging.mkdir(exist_ok=True)
        (attivo / "da_vedere.json").write_text('[{"id":"nuovo"}]', encoding="utf-8")
        (precedente / "da_vedere.json").write_text('[{"id":"precedente"}]', encoding="utf-8")
        cred.parent.mkdir(parents=True)
        cred.write_bytes(b"credenziale-nuova")
        (staging / "credenziale-precedente.dpapi").write_bytes(b"credenziale-precedente")
        (staging / "ripristino.json").write_text(json.dumps({
            "versione": 1, "profilo_id": "secondo",
            "aveva_profilo": True, "aveva_credenziale": True,
            "confermato": False,
        }), encoding="utf-8")

        replace_reale = os.replace

        def interrompi_cred(sorgente, destinazione):
            if os.path.normcase(str(destinazione)) == os.path.normcase(str(cred)):
                raise OSError("spegnimento simulato durante il recupero credenziali")
            return replace_reale(sorgente, destinazione)

        with patch("core.backup.os.replace", side_effect=interrompi_cred):
            with self.assertRaisesRegex(RuntimeError, "recupero automatico non è riuscito"):
                backup.recupera_ripristini_profili_interrotti(dati)

        self.assertTrue(precedente.is_dir())
        self.assertTrue((staging / "ripristino.json").is_file())
        self.assertEqual(json.loads((attivo / "da_vedere.json").read_text(encoding="utf-8"))[0]["id"],
                         "precedente")

        self.assertEqual(backup.recupera_ripristini_profili_interrotti(dati), ["secondo"])
        self.assertEqual(cred.read_bytes(), b"credenziale-precedente")
        self.assertFalse(staging.exists())


    def test_recupero_non_cancella_journal_con_versione_sconosciuta(self):
        from core import backup
        base = self.root / "Ambiente" / "LocalAppData"
        dati = base / "MyCinema"
        staging = base / ".mycinema-profilo-versione-futura"
        staging.mkdir(parents=True)
        journal = staging / "ripristino.json"
        for versione in (99, True):
            journal.write_text(json.dumps({
                "versione": versione, "profilo_id": "secondo",
                "aveva_profilo": True, "aveva_credenziale": True,
                "confermato": False,
            }), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "Versione o struttura del journal"):
                backup.recupera_ripristini_profili_interrotti(dati)
            self.assertTrue(journal.is_file())
            self.assertTrue(staging.is_dir())


    def test_recupero_conserva_staging_senza_journal_se_contiene_file(self):
        from core import backup
        base = self.root / "Ambiente" / "LocalAppData"
        dati = base / "MyCinema"
        staging = base / ".mycinema-profilo-sconosciuto"
        staging.mkdir(parents=True)
        importante = staging / "dato-da-verificare.bin"
        importante.write_bytes(b"contenuto da non cancellare")

        with self.assertRaisesRegex(RuntimeError, "senza journal"):
            backup.recupera_ripristini_profili_interrotti(dati)

        self.assertEqual(importante.read_bytes(), b"contenuto da non cancellare")
        self.assertTrue(staging.is_dir())

    def test_recupero_rimuove_staging_vuoto_senza_journal(self):
        from core import backup
        base = self.root / "Ambiente" / "LocalAppData"
        dati = base / "MyCinema"
        staging = base / ".mycinema-profilo-vuoto"
        staging.mkdir(parents=True)

        self.assertEqual(backup.recupera_ripristini_profili_interrotti(dati), [])
        self.assertFalse(staging.exists())


    def test_ripristino_rifiuta_profilo_attivo_che_non_e_cartella(self):
        from core import backup
        destinazione_backup = tempfile.TemporaryDirectory()
        self.addCleanup(destinazione_backup.cleanup)
        base = Path(destinazione_backup.name)
        cart = base / "backup-uno" / "MyCinema"
        profilo_backup = cart / "profili" / "secondo"
        profilo_backup.mkdir(parents=True)
        (cart / "profili.json").write_text(json.dumps(profili.carica()), encoding="utf-8")
        (profilo_backup / "da_vedere.json").write_text("[]", encoding="utf-8")

        attivo = self.root / "profili" / "secondo"
        attivo.parent.mkdir(parents=True, exist_ok=True)
        attivo.write_text("file estraneo da conservare", encoding="utf-8")

        with patch("core.backup.destinazione", return_value=base):
            with self.assertRaisesRegex(RuntimeError, "non è una cartella sicura"):
                backup.ripristina_profilo("backup-uno", "secondo")

        self.assertEqual(attivo.read_text(encoding="utf-8"), "file estraneo da conservare")


if __name__ == "__main__":
    unittest.main()
