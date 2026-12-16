"""Prove lingua con preferenze isolate in un file JSON temporaneo."""
import json
import os
import py_compile
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from core import lingua
from prove import controlla_traduzioni


class ProveLingua(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.preferenze = os.path.join(self.temp.name, "preferenze-temporanee.json")

        def carica():
            try:
                with open(self.preferenze, encoding="utf-8") as f:
                    return json.load(f)
            except (OSError, ValueError):
                return {}

        def imposta(chiave, valore):
            dati = carica()
            dati[chiave] = valore
            with open(self.preferenze, "w", encoding="utf-8") as f:
                json.dump(dati, f)

        self.patch_carica = patch.object(lingua.impostazioni, "carica", side_effect=carica)
        self.patch_imposta = patch.object(lingua.impostazioni, "imposta", side_effect=imposta)
        self.patch_carica.start()
        self.patch_imposta.start()
        self.addCleanup(self.patch_carica.stop)
        self.addCleanup(self.patch_imposta.stop)
        self.patch_windows = patch.object(lingua, "_lingua_windows", return_value=None)
        self.patch_windows.start()
        self.addCleanup(self.patch_windows.stop)
        self.old_dir = lingua._CARTELLA_LINGUE
        lingua._CARTELLA_LINGUE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "lingue")
        lingua._reset_cache()
        self.addCleanup(lingua._reset_cache)
        self.addCleanup(setattr, lingua, "_CARTELLA_LINGUE", self.old_dir)

    def test_come_windows_rimuove_preferenza_e_usa_locale(self):
        with patch.object(lingua, "_lingua_windows", return_value="en"):
            self.assertEqual(lingua.imposta_lingua("auto"), "auto")
            self.assertEqual(lingua.lingua_attiva(), "en")
        with open(self.preferenze, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["lingua"], "")

    def test_preferenza_salvata_prevale_su_windows(self):
        with patch.object(lingua, "_lingua_windows", return_value="it"):
            self.assertEqual(lingua.imposta_lingua("en"), "en")
            self.assertEqual(lingua.lingua_attiva(), "en")
        with open(self.preferenze, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["lingua"], "en")

    def test_windows_simulato_viene_usato_se_non_esiste_preferenza(self):
        # Simula la lingua UI restituita da Windows, senza dipendere dal PC del runner.
        with patch.object(lingua, "_lingua_windows", return_value="en"):
            self.assertEqual(lingua.lingua_attiva(), "en")
        with patch.object(lingua, "_lingua_windows", return_value=None):
            self.assertEqual(lingua.lingua_attiva(), "it")

    def test_caricamento_catalogo_web_imposta_lang_html_senza_variabili_inesistenti(self):
        percorso = os.path.join(os.path.dirname(os.path.dirname(__file__)), "ui_web", "app.js")
        with open(percorso, encoding="utf-8") as f:
            js = f.read()
        self.assertIn("document.documentElement.lang = LINGUA_WEB;", js)
        self.assertNotIn("document.documentElement.lang = codice;", js)
        self.assertIn('DOMContentLoaded", async () => { await caricaLinguaWeb(); registraServiceWorker(); vai();', js)
        self.assertNotIn("\ncaricaLinguaWeb();\n", js)
        self.assertIn('await caricaLinguaWeb(); registraServiceWorker(); vai();', js)
        self.assertIn('register("/sw.js?lang=" + lingua)', js)

    def test_voci_menu_principale_in_inglese(self):
        lingua.imposta_lingua("en")
        self.assertEqual(lingua.t("menu.scopri"), "Discover")
        self.assertEqual(lingua.t("menu.guarda"), "Watch")
        self.assertEqual(lingua.t("menu.strumenti"), "Tools")

    def test_messaggi_server_tradotti_in_italiano_e_inglese(self):
        attesi = {
            "server.serie_non_trovata": ("Serie non trovata", "TV show not found"),
            "server.film_non_trovato": ("Film non trovato", "Movie not found"),
            "server.dispositivi_non_disponibili": ("Dispositivi non disponibili", "Devices unavailable"),
            "server.episodio_non_in_libreria": ("Questo episodio non è nella libreria", "This episode is not in your library"),
            "server.solo_pc": ("Si fa dal PC", "This action must be done on the PC"),
            "server.azione_sconosciuta": ("Azione sconosciuta", "Unknown action"),
        }
        for codice, indice in (("it", 0), ("en", 1)):
            lingua.imposta_lingua(codice)
            for chiave, valori in attesi.items():
                with self.subTest(lingua=codice, chiave=chiave):
                    self.assertEqual(lingua.t(chiave), valori[indice])

    def test_impostazioni_web_localizzate_in_italiano_e_inglese(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        inizio = js.index("P.impostazioni =")
        fine = js.index("// ================================================================== profili", inizio)
        blocco = js[inizio:fine]
        richieste = (
            "settings.libreria", "settings.cartella_film", "settings.avvio", "settings.avvio_desc",
            "settings.sfondo", "settings.recupera_nuovi", "settings.jellyfin_tema",
            "settings.riavvia_jellyfin", "settings.mentre_guardi", "settings.auto_cancella",
            "settings.film_finiti", "settings.cestino", "settings.notifiche_windows",
            "settings.notifiche_telefono", "settings.ntfy_istruzioni", "settings.riepilogo",
            "settings.backup_auto", "settings.aggiornamenti", "settings.installa_update",
            "settings.cartella_dati", "settings.github", "settings.sezioni", "settings.cleanup_none", "settings.cleanup_watched", "settings.cleanup_recent", "settings.start_with_windows", "settings.no_start_windows", "settings.up_to_date_title", "settings.up_to_date_body", "settings.changes"
        )
        for chiave in richieste:
            with self.subTest(chiave=chiave):
                self.assertTrue(f't("{chiave}"' in blocco or f'tr("{chiave}"' in blocco)
        with open(os.path.join(radice, "lingue", "it.json"), encoding="utf-8") as f:
            it = json.load(f)
        with open(os.path.join(radice, "lingue", "en.json"), encoding="utf-8") as f:
            en = json.load(f)
        for chiave, italiano, inglese in (
            ("settings.cartella_film", "Cartella dei film e delle serie", "Movies and TV folders"),
            ("settings.avvio", "Avvia con Windows", "Start with Windows"),
            ("settings.cestino", "Nel Cestino", "Recycle Bin"),
            ("settings.riepilogo", "Riepilogo della domenica sera", "Sunday evening summary"),
            ("settings.telefono", "MyCinema sul telefono", "MyCinema on your phone"),
            ("settings.backup", "Backup", "Backup"),
        ):
            self.assertEqual(it[chiave], italiano)
            self.assertEqual(en[chiave], inglese)

    def test_sezione_telefono_web_localizzata(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        inizio = js.index("async function telefonoWeb()")
        fine = js.index("\n}", inizio)
        blocco = js[inizio:fine]
        for chiave in (
            "telefono.attiva", "telefono.descrizione", "telefono.pin_una_volta",
            "telefono.https", "telefono.https_desc", "telefono.dns",
            "telefono.manda_link", "telefono.android_home", "telefono.iphone_home",
            "telefono.collegati", "telefono.scollega"
        ):
            with self.subTest(chiave=chiave):
                self.assertTrue(f't("{chiave}"' in blocco or f'tr("{chiave}"' in blocco)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in (
                "telefono.attiva", "telefono.descrizione", "telefono.https",
                "telefono.manda_link", "telefono.collegati"
            )))

    def test_ricaduta_lingua_scelta_italiano_e_chiave(self):
        with patch.object(lingua, "lingua_attiva", return_value="en"), \
             patch.object(lingua, "_carica", side_effect=lambda c: {
                 "en": {"menu.home": "Start"},
                 "it": {"impostazioni.generale": "Generale"}
             }.get(c, {})):
            self.assertEqual(lingua.t("menu.home"), "Start")
            self.assertEqual(lingua.t("impostazioni.generale"), "Generale")
            self.assertEqual(lingua.t("chiave.assente"), "chiave.assente")

    def test_segnaposto_mancante_non_lancia_eccezioni(self):
        with patch.object(lingua, "lingua_attiva", return_value="en"), \
             patch.object(lingua, "_carica", return_value={"saluto": "Hello {nome}, {altro}"}):
            self.assertEqual(lingua.t("saluto", nome="Ada"), "Hello Ada, {altro}")

    def test_segnaposto_con_valori_e_brace_malformate(self):
        self.assertEqual(lingua._formatta("Hi {nome}", {"nome": "Ada"}), "Hi Ada")
        self.assertEqual(lingua._formatta("Hi {nome", {"nome": "Ada"}), "Hi {nome")

    def test_imposta_rifiuta_codici_non_supportati(self):
        with self.assertRaises(ValueError):
            lingua.imposta_lingua("fr")

    def test_controllo_traduzioni_correnti(self):
        errori = controlla_traduzioni.controlla()
        self.assertEqual(errori, [])

    def test_controllo_traduzioni_rileva_chiavi_e_placeholder_diversi(self):
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "it.json"), "w", encoding="utf-8") as f:
                json.dump({"testo": "Ciao {nome}", "solo.it": "x"}, f)
            with open(os.path.join(td, "en.json"), "w", encoding="utf-8") as f:
                json.dump({"testo": "Hello {utente}", "solo.en": "y"}, f)
            errori = controlla_traduzioni.controlla(td)
            self.assertTrue(any("solo in it.json" in e for e in errori))
            self.assertTrue(any("solo in en.json" in e for e in errori))
            self.assertTrue(any("segnaposto diversi" in e for e in errori))

    def test_controllo_traduzioni_rileva_json_non_valido(self):
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "it.json"), "w", encoding="utf-8") as f:
                f.write("{ non valido")
            with open(os.path.join(td, "en.json"), "w", encoding="utf-8") as f:
                f.write("{}")
            errori = controlla_traduzioni.controlla(td)
            self.assertTrue(any("JSON non valido" in e for e in errori))

    def test_sintassi_di_tutti_i_file_python_nuovi(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        percorsi = [
            "core/lingua.py",
            "prove/controlla_traduzioni.py",
            "prove/prove_sottotitoli.py",
            "prove/prove_cornice_web.py",
            "prove/prove_versione.py",
            "prove/prove_migrazione.py",
            "prove/prove_coordinatore.py",
            "prove/prove_lingua.py",
        ]
        with tempfile.TemporaryDirectory() as td:
            for percorso in percorsi:
                with self.subTest(percorso=percorso):
                    sorgente = os.path.join(radice, percorso)
                    bytecode = os.path.join(td, percorso.replace("/", "_") + ".pyc")
                    py_compile.compile(sorgente, cfile=bytecode, doraise=True)

    def test_moduli_prova_funzionano_anche_eseguiti_direttamente(self):
        if os.environ.get("MYCINEMA_SKIP_DIRECT_TEST") == "1":
            self.skipTest("invocazione diretta già in corso")
        radice = os.path.dirname(os.path.dirname(__file__))
        env = dict(os.environ, MYCINEMA_SKIP_DIRECT_TEST="1")
        moduli = (
            "prove_sottotitoli.py", "prove_cornice_web.py", "prove_versione.py",
            "prove_migrazione.py", "prove_coordinatore.py", "prove_lingua.py",
            "controlla_traduzioni.py"
        )
        for modulo in moduli:
            with self.subTest(modulo=modulo):
                percorso = os.path.join(radice, "prove", modulo)
                risultato = subprocess.run(
                    [sys.executable, percorso], cwd=radice, env=env,
                    capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90
                )
                self.assertEqual(risultato.returncode, 0,
                                 msg=f"{modulo}:\n{risultato.stdout}\n{risultato.stderr}")

    def test_intestazioni_pagina_cinema_in_tasca_localizzate(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        inizio = js.index("P.telefono =")
        fine = js.index("// ------------------------------------------------------------------ anteprima dei nomi", inizio)
        blocco = js[inizio:fine]
        chiavi = (
            "phonepage.title", "phonepage.description", "phonepage.folders",
            "phonepage.pc_folder", "phonepage.phone_folder", "phonepage.choose",
            "phonepage.browse", "phonepage.copy_what", "phonepage.names",
            "phonepage.preview_names", "phonepage.wifi", "phonepage.enable_wifi",
            "phonepage.pair_wireless", "phonepage.ready", "phonepage.sync_now",
            "phonepage.check_differences", "phonepage.stop", "phonepage.log", "phonepage.skip_existing", "phonepage.same_name_size", "phonepage.mirror", "phonepage.mycinema_only", "phonepage.faster", "phonepage.both_connected", "phonepage.last_wifi", "phonepage.log_empty", "phonepage.searching_phone", "phonepage.phone_storage", "phonepage.up", "phonepage.no_subfolders", "phonepage.new_folder_name", "phonepage.create", "phonepage.use_folder", "phonepage.pairing", "phonepage.connected_wifi", "phonepage.auto", "phonepage.auto_desc", "phonepage.next_episodes", "phonepage.next_desc", "phonepage.remove_watched", "phonepage.remove_watched_desc", "phonepage.notify_watched", "phonepage.notify_watched_desc", "phonepage.ask_watched", "phonepage.rename_sort", "phonepage.folder_format", "phonepage.episode_title", "phonepage.episode_example", "phonepage.rename_pc", "phonepage.undo_preview", "phonepage.stop_after_current", "phonepage.enabling_wifi", "phonepage.old_videos_question", "phonepage.wifi_explanation", "phonepage.pair_title", "phonepage.pair_code", "phonepage.pair_ip_port", "phonepage.pair_action",
        )
        for chiave in chiavi:
            with self.subTest(chiave=chiave):
                self.assertTrue(f't("{chiave}"' in blocco or f'tr("{chiave}"' in blocco)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in chiavi))

    def test_pagina_consigliati_localizzata(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        inizio = js.index("P.consigliati =")
        fine = js.index("function dettaglioConsiglio", inizio)
        blocco = js[inizio:fine]
        chiavi = ("cons.categories", "cons.because_watched", "web.in_lista",
                  "web.aggiunto_lista", "cons.all_seen", "cons.restored")
        for chiave in chiavi:
            with self.subTest(chiave=chiave):
                self.assertTrue(f't("{chiave}"' in blocco or f'tr("{chiave}"' in blocco)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in chiavi))

    def test_pagina_raccolta_localizzata(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        inizio = js.index("P.raccolta =")
        fine = js.index("// ================================================================== Controllo file", inizio)
        blocco = js[inizio:fine]
        chiavi = (
            "raccolta.move", "raccolta.copy", "raccolta.remove", "raccolta.no_sources",
            "raccolta.add_folder", "raccolta.review", "raccolta.review_desc",
            "raccolta.accept", "raccolta.series_name", "raccolta.leave",
            "raccolta.recent", "raccolta.copied", "raccolta.moved", "raccolta.undo",
            "raccolta.empty", "raccolta.destination_changed", "raccolta.use_library_confirm",
            "raccolta.use_library_yes", "raccolta.library_updated", "raccolta.folder_added",
            "raccolta.saved", "raccolta.series_name_question", "raccolta.undone",
        )
        for chiave in chiavi:
            with self.subTest(chiave=chiave):
                self.assertTrue(f't("{chiave}"' in blocco or f'tr("{chiave}"' in blocco)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in chiavi))

    def test_anteprima_nomi_localizzata(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        inizio = js.index("P.anteprima =")
        fine = js.index("// ------------------------------------------------------------------", inizio)
        blocco = js[inizio:fine]
        chiavi = (
            "preview.title", "preview.checking_online", "preview.description",
            "preview.verified", "preview.to_check", "preview.left_unchanged",
            "preview.verified_online", "preview.was", "preview.none_found",
            "preview.undo_pc", "preview.save_sort_pc", "preview.save_choices",
        )
        for chiave in chiavi:
            with self.subTest(chiave=chiave):
                self.assertTrue(f't("{chiave}"' in blocco or f'tr("{chiave}"' in blocco)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in chiavi))
        self.assertIn('|| `<div class="vuoto"><h2>${t("preview.none_found"', blocco)
        self.assertNotIn("|| '<div class=\"vuoto\"><h2>${t(\"preview.none_found\"", blocco)

    def test_pagina_statistiche_localizzata(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        inizio = js.index("P.statistiche =")
        fine = js.index("// ================================================================== Raccolta", inizio)
        blocco = js[inizio:fine]
        chiavi = ("stats.refresh", "stats.title", "stats.calculating", "stats.library_disk", "stats.free_of")
        for chiave in chiavi:
            with self.subTest(chiave=chiave):
                self.assertTrue(f't("{chiave}"' in blocco or f'tr("{chiave}"' in blocco)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in chiavi))

    def test_pagina_tv_streaming_localizzata(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        inizio = js.index("P.streaming =")
        fine = js.index("async function azioneStreaming", inizio)
        blocco = js[inizio:fine]
        chiavi = (
            "streaming.tab_now", "streaming.tab_setup", "streaming.tab_convenience",
            "streaming.tab_away", "streaming.checking", "streaming.recheck",
            "streaming.loading_now", "streaming.checking_system",
            "streaming.away_description", "streaming.title", "streaming.description",
            "streaming.tabs",
        )
        for chiave in chiavi:
            with self.subTest(chiave=chiave):
                self.assertTrue(f't("{chiave}"' in blocco or f'tr("{chiave}"' in blocco)
        self.assertIn('t("streaming.address_copied"', js)
        self.assertIn('t("streaming.largest_files"', js)
        self.assertIn('t("streaming.space_scan_prompt"', js)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in chiavi + ("streaming.address_copied", "streaming.largest_files", "streaming.space_scan_prompt")))

    def test_calendario_uscite_localizzato(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        inizio = js.index("P.uscite =")
        fine = js.index("// ================================================================== Consigliati", inizio)
        blocco = js[inizio:fine]
        chiavi = (
            "page.extra_tooltip", "page.extra_toggle", "page.next_30_days",
            "page.tmdb_key_for_extra", "page.searching_extra", "page.discover_upcoming",
            "page.you_dont_have_them", "page.upcoming_explanation",
            "page.released_missing", "page.last_30_days", "page.add_all_to_catchup",
            "page.up_to_date", "page.all_released_watched", "page.coming_up",
            "page.no_announced_episodes", "page.show_status", "page.airing_unannounced",
            "page.awaiting_renewal", "page.ended",
        )
        for chiave in chiavi:
            with self.subTest(chiave=chiave):
                self.assertTrue(f't("{chiave}"' in blocco or f'tr("{chiave}"' in blocco)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in chiavi))

    def test_pagina_attivita_localizzata(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        inizio = js.index("P.attivita =")
        fine = js.index("// ================================================================== TV e streaming", inizio)
        blocco = js[inizio:fine]
        chiavi = (
            "activity.in_progress", "activity.idle", "activity.nothing_idle",
            "activity.waiting", "activity.watching", "activity.low_power",
            "activity.wait_finish", "activity.recently_finished",
            "activity.disk_users", "activity.checking", "activity.check", "activity.disk_prompt",
        )
        for chiave in chiavi:
            with self.subTest(chiave=chiave):
                self.assertTrue(f't("{chiave}"' in blocco or f'tr("{chiave}"' in blocco)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in chiavi))

    def test_finestra_ripristino_backup_localizzata(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        inizio = js.index("function ripristina(")
        fine = js.index("// ================================================================== aggiornamenti", inizio)
        blocco = js[inizio:fine]
        chiavi = (
            "backup.restore_title", "backup.what_to_restore", "backup.all_myczinema",
            "backup.all_profiles", "backup.other_profiles_unchanged",
            "backup.restoring_profile", "backup.restore_done", "backup.none_found", "backup.restore_description", "backup.backup_date", "backup.only_profile", "backup.restore_profile_confirm", "backup.restore", "backup.restore_date_confirm",
        )
        for chiave in chiavi:
            with self.subTest(chiave=chiave):
                self.assertTrue(f't("{chiave}"' in blocco or f'tr("{chiave}"' in blocco)
        self.assertIn('t("settings.update_available_title"', js)
        self.assertIn('t("settings.update_available_body"', js)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in chiavi + ("settings.update_available_title", "settings.update_available_body")))

    def test_pagina_controllo_file_localizzata(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        inizio = js.index("P.controllo =")
        fine = js.index("// ================================================================== Cosa sta facendo", inizio)
        blocco = js[inizio:fine]
        chiavi = (
            "files.title", "files.subtitle_account", "files.sync_subtitles",
            "files.scan_library", "files.need_jellyfin_title", "files.need_jellyfin_body",
            "files.scan_prompt_title", "files.scan_prompt_body", "files.checked",
            "files.perfect", "files.issues", "files.fix_audio",
            "files.download_subtitles", "files.description",
        )
        for chiave in chiavi:
            with self.subTest(chiave=chiave):
                self.assertTrue(f't("{chiave}"' in blocco or f'tr("{chiave}"' in blocco)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in chiavi))

    def test_schede_online_usano_catalogo_italiano_e_inglese(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "app.js"), encoding="utf-8") as f:
            js = f.read()
        for chiave in (
            "web.aggiunto_lista", "web.in_lista", "web.ce_lhai",
            "web.stato_visto_pc", "web.non_ce_lhai", "menu.film",
            "menu.anime", "menu.serie_tv", "menu.da_recuperare"
        ):
            with self.subTest(chiave=chiave):
                self.assertTrue(f't("{chiave}"' in js or f'tr("{chiave}"' in js)
        for codice, atteso in (
            ("it", "{title} aggiunto a «Da recuperare»"),
            ("en", "{title} added to “To Catch Up”"),
        ):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertEqual(catalogo["web.aggiunto_lista"], atteso)

    def test_stato_jellyfin_e_guarda_su_localizzati(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "app.js"), encoding="utf-8") as f:
            js = f.read()
        chiavi = (
            "web.watch_on", "web.watching", "web.no_jellyfin_app",
            "web.open_jellyfin_tv_phone", "web.playing_on", "web.play_failed",
            "web.updating_library", "web.jellyfin", "web.jellyfin_on", "web.jellyfin_off",
        )
        for chiave in chiavi:
            with self.subTest(chiave=chiave):
                self.assertIn(f'tr("{chiave}"', js)
        self.assertNotIn('Jellyfin ${s.jellyfin ? "acceso" : "spento"}', js)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in chiavi))


    def test_installer_localizza_interfaccia_e_messaggi_in_italiano_e_inglese(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "installer", "MyCinema.iss"), encoding="utf-8") as f:
            iss = f.read()
        self.assertIn('[Languages]', iss)
        self.assertIn('MessagesFile: "compiler:Languages\\Italian.isl"', iss)
        self.assertIn('MessagesFile: "compiler:Languages\\English.isl"', iss)
        messaggi = (
            "PowerShellMissing", "SafeShutdownStartFailed", "CloseMyCinema",
            "ActiveVersionWriteFailed", "ActiveVersionMoveFailed",
        )
        for chiave in messaggi:
            with self.subTest(chiave=chiave):
                self.assertIn(f"italian.{chiave}=", iss)
                self.assertIn(f"english.{chiave}=", iss)
                self.assertIn(f"CustomMessage('{chiave}')", iss)
        voci = ("DesktopIconTask", "IconsGroup", "UninstallShortcut", "LaunchMyCinema")
        for chiave in voci:
            with self.subTest(chiave=chiave):
                self.assertIn(f"italian.{chiave}=", iss)
                self.assertIn(f"english.{chiave}=", iss)
                self.assertIn("{cm:" + chiave + "}", iss)

    def test_elenchi_e_ricerca_web_localizzati(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "app.js"), encoding="utf-8") as f:
            js = f.read()
        chiavi = (
            "web.tutti", "web.tutte_serie", "web.visti", "web.di", "web.in_corso",
            "web.da_iniziare", "web.finite", "web.con_episodi_da_scaricare",
            "web.sul_pc", "web.filtri_per", "web.libreria_non_pronta", "web.nessun_titolo_filtro",
            "web.prova_altro_filtro", "web.mostra_tutti", "web.quando_aggiungerai",
            "web.risultati", "web.tutta_libreria", "web.nella_tua_libreria",
            "web.nella_libreria_online", "web.righe_cerca_online",
            "web.niente_risultati_libreria", "web.cerco_online",
            "web.video_non_disponibile", "web.flusso_non_disponibile",
            "web.video_richiede_conversione", "web.episodi_aggiunti_lista",
            "web.film_aggiunti_lista", "web.gia_lista",
        )
        for chiave in chiavi:
            with self.subTest(chiave=chiave):
                self.assertIn(f'tr("{chiave}"', js)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in chiavi), f"Chiavi mancanti in {codice}.json")


    def test_pagina_genere_e_scheda_episodio_localizzate(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "app.js"), encoding="utf-8") as f:
            js = f.read()
        for frammento in (
            'tr("web.in_arrivo"', 'tr("web.non_sul_pc"', 'tr("web.visto"',
            'tr("web.da_vedere"', 'tr("web.segna_non_visto"', 'tr("web.segna_visto"',
            'tr("web.episode_number"', 't("web.genre_filter_type"', 't("web.genre_filter_status"',
            't("web.genre_filter_where"', 't("web.genre_filter_sort"', 't("web.genre_other_genres"',
            't("web.genre_sort_rating"', 't("web.genre_sort_year"', 't("web.genre_sort_recent"',
            't("web.genre_sort_title"', 't("web.genre_one_title_found"', 't("web.genre_titles_found"',
            't("web.genre_no_results"', 't("web.genre_reset_filters"', 't("web.genre_discover"',
            't("web.genre_no_other_titles"',
            'tr("web.season_count"', 'tr("web.episodes_count"', 'tr("web.season_summary_all_watched"',
            'tr("web.season_summary_progress"', 'tr("web.minutes_left"', 't("web.see_all_in_section"',
            't("web.saga_watched_count"', 't("web.this_title"', 'tr("web.open_episode_pc_aria"',
            'tr("web.watch_episode_aria"',

        ):
            with self.subTest(frammento=frammento):
                self.assertIn(frammento, js)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in (
                "web.episode_number", "web.genre_filter_type", "web.genre_filter_status",
                "web.genre_filter_where", "web.genre_filter_sort", "web.genre_sort_rating",
                "web.genre_sort_year", "web.genre_sort_recent", "web.genre_sort_title",
                "web.genre_other_genres", "web.genre_one_title_found", "web.genre_titles_found",
                "web.genre_no_results", "web.genre_reset_filters", "web.genre_discover",
                "web.genre_no_other_titles",
                "web.season_count", "web.episodes_count", "web.season_summary_all_watched",
                "web.season_summary_progress", "web.minutes_left", "web.see_all_in_section",
                "web.saga_watched_count", "web.this_title", "web.open_episode_pc_aria",
                "web.watch_episode_aria",

            )), f"Traduzioni genere/episodio mancanti in {codice}.json")

    def test_service_worker_offline_usa_etichette_nella_lingua_selezionata(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "sw.js"), encoding="utf-8") as f:
            js = f.read()
        ramo_en, ramo_it = js.split("} : {", 1)
        ramo_en = ramo_en[ramo_en.index("const TESTI_OFFLINE"): ] 
        ramo_it = ramo_it[:ramo_it.index("\n};")]
        for testo in ('sveglia: "Wake up PC"', 'riprova: "Try again"', 'indirizzo: "Change address"'):
            self.assertIn(testo, ramo_en)
        for testo in ('sveglia: "Sveglia il PC"', 'riprova: "Riprova ora"', 'indirizzo: "Cambia indirizzo"'):
            self.assertIn(testo, ramo_it)
        self.assertNotIn('sveglia: "Wake up PC"', ramo_it)
        self.assertNotIn('riprova: "Try again"', ramo_it)
        self.assertNotIn('indirizzo: "Change address"', ramo_it)

    def test_preferenza_letta_una_sola_volta_per_molte_traduzioni(self):
        # t() viene chiamata per ogni testo dell'interfaccia: le impostazioni non vanno rilette ogni volta
        self.patch_carica.stop()
        with patch.object(lingua.impostazioni, "carica", return_value={"lingua": "en"}) as letture:
            lingua._reset_cache()
            for _ in range(50):
                lingua.t("menu.home")
            self.assertEqual(letture.call_count, 1)
        self.patch_carica.start()


    def test_pagina_accesso_telefono_localizzata(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "accedi.html"), encoding="utf-8") as f:
            pagina = f.read()
        for chiave in (
            "login.prompt", "login.enter", "login.once", "login.pin",
            "login.wrong_pin", "login.unavailable", "login.wait_one",
            "login.wait_many", "login.failed", "login.pc_unavailable",
        ):
            with self.subTest(chiave=chiave):
                self.assertTrue(f't("{chiave}"' in pagina or f'tr("{chiave}"' in pagina)
        self.assertIn('fetch("/traduzioni/attiva.json"', pagina)
        self.assertIn('document.documentElement.lang = TESTI.__lingua__', pagina)
        self.assertIn('traduciErrore(r.errore || "")', pagina)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in (
                "login.prompt", "login.enter", "login.once", "login.pin",
                "login.wrong_pin", "login.unavailable", "login.wait_one",
                "login.wait_many", "login.failed", "login.pc_unavailable",
            )))
        with open(os.path.join(radice, "lingue", "it.json"), encoding="utf-8") as f:
            it = json.load(f)
        with open(os.path.join(radice, "lingue", "en.json"), encoding="utf-8") as f:
            en = json.load(f)
        self.assertEqual(it["login.wait_one"].count("{minutes}"), 1)
        self.assertEqual(en["login.wait_one"].count("{minutes}"), 1)
        self.assertEqual(it["login.wait_many"].count("{minutes}"), 1)
        self.assertEqual(en["login.wait_many"].count("{minutes}"), 1)


    def test_pagina_accesso_telefono_localizzata(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "accedi.html"), encoding="utf-8") as f:
            html = f.read()
        for chiave in (
            "login.prompt", "login.enter", "login.once", "login.pin",
            "login.wrong_pin", "login.unavailable", "login.failed", "login.pc_unavailable",
        ):
            with self.subTest(chiave=chiave):
                self.assertIn(f't("{chiave}"', html)
        self.assertIn('"login.wait_one"', html)
        self.assertIn('"login.wait_many"', html)
        self.assertIn('fetch("/traduzioni/attiva.json"', html)
        self.assertIn("function traduciErrore(errore)", html)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(chiave in catalogo for chiave in (
                "login.prompt", "login.enter", "login.once", "login.pin",
                "login.wrong_pin", "login.unavailable", "login.wait_one",
                "login.wait_many", "login.failed", "login.pc_unavailable",
            )), f"Traduzioni accesso mancanti in {codice}.json")

    def test_etichette_accessibili_statiche_della_web_app_localizzate(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "app.js"), encoding="utf-8") as f:
            js = f.read()
        for testo in (
            'barra.setAttribute("aria-label", t("menu.menu"',
            'logo.setAttribute("aria-label", "MyCinema, " + t("menu.home"',
            'chiudiModale.setAttribute("aria-label", t("web.chiudi"',
        ):
            with self.subTest(testo=testo):
                self.assertIn(testo, js)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertIn("menu.menu", catalogo)
            self.assertIn("web.chiudi", catalogo)

    def test_comandi_player_web_localizzati(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "app.js"), encoding="utf-8") as f:
            js = f.read()
        chiavi = ["player.title","player.close","player.playback","player.back_10","player.pause","player.forward_10","player.watch_now","player.cancel","player.retry","player.position","player.volume","player.settings","player.lock_touches","player.pip","player.rotation_locked","player.fullscreen","player.next_episode","player.audio","player.audio_track","player.subtitles","player.watch_tv","player.unlock_controls","player.tap_lock_to_unlock","player.off","player.unavailable_browser","player.jellyfin_unreachable","player.episode_unavailable","player.unexpected_response","player.open_failed","player.playback_error","player.start_failed","player.play","player.next_episode_prefix","player.starts_in","player.skip_intro","player.skip_recap","player.tap_return_fullscreen","player.rotation_free_aria","player.rotation_locked_aria","player.rotation_free","player.rotation_locked_short","player.landscape"]
        for chiave in chiavi:
            with self.subTest(chiave=chiave):
                self.assertIn('"' + chiave + '"', js)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in chiavi), f"Chiavi player mancanti in {codice}.json")

    def test_pagina_attivita_localizzata(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        chiavi = ["activity.origin","activity.no_recent","activity.disk_read_failed","activity.title","activity.description"]
        for chiave in chiavi:
            with self.subTest(chiave=chiave):
                self.assertTrue('t("' + chiave + '"' in js or 'tr("' + chiave + '"' in js)
        self.assertIn('testa(t("activity.title"', js)
        self.assertIn('t("activity.disk_prompt"', js)
        self.assertNotIn("'<div class=\"mini-vuoto\">${t(\"activity.disk_prompt\"", js)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in chiavi))

    def test_pannelli_streaming_interpolano_le_traduzioni(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        self.assertIn('const pannelloRisorse = r ? `', js)
        self.assertIn('const pannelloSpazio = `', js)
        self.assertIn('`<h4 style="margin-top:14px">${t("streaming.largest_files"', js)
        self.assertIn('`<p class="spiega" style="margin-top:12px">${t("streaming.space_scan_prompt"', js)
        self.assertNotIn("'<section class=\"riquadro\"><div class=\"r-testa\"><h3>${t(\"streaming.pc_resources\"", js)
        self.assertNotIn("'<section class=\"riquadro\"><div class=\"r-testa\"><h3>${t(\"streaming.library_space\"", js)

    def test_schermata_streaming_ora_localizzata(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        inizio = js.index("async function oraStreaming() {")
        fine = js.index("async function finestraPrecisione()", inizio)
        schermata = js[inizio:fine]
        chiavi = ["streaming.network","streaming.receiving","streaming.sent","streaming.library_used","streaming.files_analysed","streaming.free_disk_space","streaming.read_only_analysis","streaming.some_unreadable","streaming.folder_space","streaming.server_diagnostics","streaming.status_check","streaming.network_devices","streaming.not_detected","streaming.local_ip","streaming.connected_devices","streaming.adapter","streaming.active_sessions_note","streaming.try_tv","streaming.jellyfin_connection_works","streaming.error_history","streaming.recent_errors","streaming.no_errors","streaming.no_recent_logs","streaming.jellyfin_unresponsive","streaming.check_setup","streaming.now_playing","streaming.playing_count","streaming.on_device","streaming.at_minute","streaming.move_to","streaming.nobody_watching","streaming.connected_jellyfin_devices","streaming.watching","streaming.no_active_devices","streaming.start_on_device","streaming.moved","streaming.analysis_start_failed"]
        for chiave in chiavi:
            with self.subTest(chiave=chiave):
                self.assertTrue('t("' + chiave + '"' in schermata or 'tr("' + chiave + '"' in schermata)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in chiavi), f"Chiavi streaming mancanti in {codice}.json")

    def test_finestra_precisione_streaming_localizzata(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        inizio = js.index("async function finestraPrecisione() {")
        fine = js.index("// ================================================================== Cinema in tasca", inizio)
        finestra = js[inizio:fine]
        chiavi = ["streaming.precision_title","streaming.precision_description","streaming.reading_episodes","streaming.fix_bad_intros","streaming.analyse_missing_episodes","streaming.season","streaming.intros","streaming.credits"]
        for chiave in chiavi:
            with self.subTest(chiave=chiave):
                self.assertTrue('t("' + chiave + '"' in finestra or 'tr("' + chiave + '"' in finestra)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in chiavi), f"Chiavi precisione mancanti in {codice}.json")

    def test_passaggi_streaming_localizzati_sul_server(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "core", "ui_web_pagine.py"), encoding="utf-8") as f:
            js = f.read()
        self.assertIn("from core.lingua import t as _t", js)
        for chiave in ["streaming.body.server_running_prefix","streaming.body.libraries_prefix","streaming.body.library_auto_update","streaming.body.jellyfin_not_configured","streaming.body.install_jellyfin","streaming.body.tv_setup_prefix","streaming.body.tv_setup_fallback","streaming.body.tv_login","streaming.body.public_network","streaming.body.private_network","streaming.body.wol_phone","streaming.body.wol_widget","streaming.body.wol_address","streaming.body.wol_port","streaming.body.wol_smartthings","streaming.body.wol_enable","streaming.body.wol_bios","streaming.body.wol_usb","streaming.body.modern_standby","streaming.body.gpu_active","streaming.body.gpu_enable","streaming.body.phone_backup","streaming.body.sleep_auto","streaming.body.skip_intro","streaming.body.install_intro_plugin","streaming.body.sagas","streaming.body.preview","streaming.body.pc_light","streaming.body.tailscale_installed","streaming.body.tailscale_installing","streaming.body.connected","streaming.body.tailscale_login","streaming.body.devices_connected","streaming.body.tailscale_phone","streaming.body.jellyfin_address_prefix","streaming.body.jellyfin_home_login","streaming.body.address_after_login","streaming.body.away_note"]:
            with self.subTest(chiave=chiave):
                self.assertIn('"' + chiave + '"', js)
        inizio = js.index("def _streaming_passi(self, st):")
        fine = js.index("# ------------------------------------------------------------------ al telefono", inizio)
        funzione = js[inizio:fine]
        for chiave in ["streaming.sum.jellyfin_on","streaming.sum.jellyfin_not_ready","streaming.sum.public_network","streaming.sum.wake","streaming.sum.wake_enable","streaming.sum.gpu","streaming.sum.gpu_off","streaming.sum.skip_intro","streaming.sum.skip_intro_off","streaming.sum.away","streaming.sum.away_off","streaming.state.ready","streaming.state.todo","streaming.state.public_network","streaming.state.on_tv","streaming.state.no_cable","streaming.state.active","streaming.state.enable","streaming.state.recommended","streaming.state.backup","streaming.state.with_tmdb","streaming.state.need_tmdb","streaming.state.all_active","streaming.state.fix","streaming.state.ok","streaming.state.installed","streaming.state.install","streaming.state.done","streaming.state.phone","streaming.state.address_ready","streaming.state.after_login","streaming.state.important","streaming.conf.jellyfin_title","streaming.conf.open_jellyfin","streaming.conf.refresh_libraries","streaming.conf.install_configure","streaming.conf.tv_app","streaming.conf.make_private","streaming.conf.wake_title","streaming.conf.no_wired_card","streaming.conf.wake_question","streaming.conf.enable_wake","streaming.conf.already_works","streaming.conf.gpu_title","streaming.conf.enable_gpu","streaming.conf.if_pc_not_wake","streaming.comfort.sleep_title","streaming.comfort.sleep_after","streaming.comfort.keep_awake","streaming.comfort.sleep_if_idle","streaming.comfort.sleep_again_after","streaming.comfort.awake_prompt","streaming.comfort.movie_prompt","streaming.comfort.auto_sleep","streaming.comfort.skip_title","streaming.comfort.saga_title","streaming.comfort.create_sagas","streaming.comfort.extra_title","streaming.comfort.enable_all","streaming.comfort.preview_line","streaming.comfort.pc_light","streaming.comfort.setup","streaming.away.pc_title","streaming.away.install","streaming.away.sign_in","streaming.away.sign_in_tailscale","streaming.away.phone_title","streaming.away.jellyfin_phone","streaming.away.copy_address","streaming.away.know"]:
            with self.subTest(chiave=chiave):
                self.assertIn('"' + chiave + '"', funzione)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in ["streaming.sum.jellyfin_on","streaming.sum.jellyfin_not_ready","streaming.sum.public_network","streaming.sum.wake","streaming.sum.wake_enable","streaming.sum.gpu","streaming.sum.gpu_off","streaming.sum.skip_intro","streaming.sum.skip_intro_off","streaming.sum.away","streaming.sum.away_off","streaming.state.ready","streaming.state.todo","streaming.state.public_network","streaming.state.on_tv","streaming.state.no_cable","streaming.state.active","streaming.state.enable","streaming.state.recommended","streaming.state.backup","streaming.state.with_tmdb","streaming.state.need_tmdb","streaming.state.all_active","streaming.state.fix","streaming.state.ok","streaming.state.installed","streaming.state.install","streaming.state.done","streaming.state.phone","streaming.state.address_ready","streaming.state.after_login","streaming.state.important","streaming.conf.jellyfin_title","streaming.conf.open_jellyfin","streaming.conf.refresh_libraries","streaming.conf.install_configure","streaming.conf.tv_app","streaming.conf.make_private","streaming.conf.wake_title","streaming.conf.no_wired_card","streaming.conf.wake_question","streaming.conf.enable_wake","streaming.conf.already_works","streaming.conf.gpu_title","streaming.conf.enable_gpu","streaming.conf.if_pc_not_wake","streaming.comfort.sleep_title","streaming.comfort.sleep_after","streaming.comfort.keep_awake","streaming.comfort.sleep_if_idle","streaming.comfort.sleep_again_after","streaming.comfort.awake_prompt","streaming.comfort.movie_prompt","streaming.comfort.auto_sleep","streaming.comfort.skip_title","streaming.comfort.saga_title","streaming.comfort.create_sagas","streaming.comfort.extra_title","streaming.comfort.enable_all","streaming.comfort.preview_line","streaming.comfort.pc_light","streaming.comfort.setup","streaming.away.pc_title","streaming.away.install","streaming.away.sign_in","streaming.away.sign_in_tailscale","streaming.away.phone_title","streaming.away.jellyfin_phone","streaming.away.copy_address","streaming.away.know"]), f"Chiavi streaming backend mancanti in {codice}.json")

    def test_pulsante_riepilogo_streaming_usa_chiave_scheda_invariata(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        self.assertIn('t("streaming.fix_in_setup"', js)
        self.assertIn('data-vai-scheda="${d.problema}"', js)
        with open(os.path.join(radice, "core", "ui_web_pagine.py"), encoding="utf-8") as f:
            backend = f.read()
        self.assertNotIn('_t("streaming.tab_setup", "Setup") if problema else None', backend)

    def test_etichetta_dettagli_streaming_localizzata(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        self.assertIn('t("streaming.details"', js)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertIn("streaming.details", catalogo)

    def test_interfaccia_principale_web_localizzata(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "app.js"), encoding="utf-8") as f:
            js = f.read()
        chiavi = ["web.title_scroller","web.specials","web.specials_progress","web.season_watched","web.on_pc","web.upcoming","web.missing_in_list","web.mark_season_unwatched","web.missing_count_in_list","web.episode_save_failed","web.also_on","web.cast_description","web.opening_title","web.back","web.watch","web.open_on_pc","web.watched","web.film","web.film_marked_watched","web.searching_genre","web.tmdb_key_needed","web.all_person_titles","web.other_online_titles","web.online_search_failed","web.something_wrong","web.back_home"]
        for chiave in chiavi:
            with self.subTest(chiave=chiave):
                self.assertTrue('t("' + chiave + '"' in js or 'tr("' + chiave + '"' in js)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in chiavi), f"Chiavi web mancanti in {codice}.json")

    def test_chiavi_secondarie_interfaccia_web_localizzate(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        chiavi = ["web.season","web.season_progress","web.season_progress_count","web.mark_season_watched","web.mark_watched","web.watched_lower","web.film_marked_unwatched","web.no_online_matches","finestra.ripristina"]
        with open(os.path.join(radice, "ui_web", "app.js"), encoding="utf-8") as f:
            js = f.read()
        for chiave in chiavi:
            with self.subTest(chiave=chiave):
                self.assertIn('"' + chiave + '"', js)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in chiavi), f"Chiavi web mancanti in {codice}.json")

    def test_etichette_accessibili_stagioni_localizzate(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "app.js"), encoding="utf-8") as f:
            js = f.read()
        self.assertIn('t("web.season_button_aria"', js)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertIn("web.season_button_aria", catalogo)

    def test_azioni_e_messaggi_web_localizzati(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        for chiave in ["web.action_failed","web.minutes_range_error","web.minutes_saved","web.refresh_library_releases","web.folder_selected_reading","web.tmdb_setup_title","web.opensubtitles_connected","web.saved","web.choices_saved_rechecking","web.reorder_cancelled","web.use_this","web.separate_main_profile_data","web.checking_account","web.switching_profile_restart","web.choose_backup_folder_first","web.backup_separate_restart","web.searching_person_titles"]:
            with self.subTest(chiave=chiave):
                self.assertTrue('t("' + chiave + '"' in js or 'tr("' + chiave + '"' in js)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in ["web.action_failed","web.minutes_range_error","web.minutes_saved","web.refresh_library_releases","web.folder_selected_reading","web.tmdb_setup_title","web.opensubtitles_connected","web.saved","web.choices_saved_rechecking","web.reorder_cancelled","web.use_this","web.separate_main_profile_data","web.checking_account","web.switching_profile_restart","web.choose_backup_folder_first","web.backup_separate_restart","web.searching_person_titles"]), f"Chiavi azioni web mancanti in {codice}.json")

    def test_testi_tmdb_file_e_rollback_localizzati(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        for chiave in ["web.open_tmdb","web.tmdb_key","web.paste_key_here","web.use_italian_names","web.testing_key","web.fix_all_audio","web.download_all_subtitles","web.program_only","web.program_only_desc","web.program_and_data","web.previous_data_desc"]:
            with self.subTest(chiave=chiave):
                self.assertTrue('t("' + chiave + '"' in js or 'tr("' + chiave + '"' in js)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in ["web.open_tmdb","web.tmdb_key","web.paste_key_here","web.use_italian_names","web.testing_key","web.fix_all_audio","web.download_all_subtitles","web.program_only","web.program_only_desc","web.program_and_data","web.previous_data_desc"]), f"Chiavi TMDB/file/rollback mancanti in {codice}.json")

    def test_testi_tmdb_file_e_rollback_localizzati(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        for chiave in ["web.tmdb_setup_instructions","web.save"]:
            with self.subTest(chiave=chiave):
                self.assertTrue('t("' + chiave + '"' in js or 'tr("' + chiave + '"' in js)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in ["web.tmdb_setup_instructions","web.save"]), f"Chiavi TMDB mancanti in {codice}.json")

    def test_testi_calendario_e_persona_localizzati(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        for chiave in ["web.other","web.searching","web.open_title_for","web.open_releases_on","web.more_titles_on","web.open_title","web.update_to_version","web.watched_lower_f","web.episodes_watched_count","web.in_catch_up","web.open_in_library","web.to_catch_up","web.episodes","web.saga_library_count","web.this_title","web.owned","web.not_owned"]:
            with self.subTest(chiave=chiave):
                self.assertTrue('t("' + chiave + '"' in js or 'tr("' + chiave + '"' in js)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in ["web.other","web.searching","web.open_title_for","web.open_releases_on","web.more_titles_on","web.open_title","web.update_to_version","web.watched_lower_f","web.episodes_watched_count","web.in_catch_up","web.open_in_library","web.to_catch_up","web.episodes","web.saga_library_count","web.this_title","web.owned","web.not_owned"]), f"Chiavi calendario/persona mancanti in {codice}.json")

    def test_testi_rollback_presenti_nei_cataloghi(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        self.assertIn('t("web.back_to_version"', js)
        self.assertIn('t("web.rollback_explanation"', js)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in ["web.back_to_version","web.rollback_explanation"]), f"Chiavi rollback mancanti in {codice}.json")

    def test_diagnostica_streaming_localizzata(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "core", "ui_web_pagine.py"), encoding="utf-8") as f:
            sorgente = f.read()
        inizio = sorgente.index("def _diagnostica_server(st, token_configurato):")
        fine = sorgente.index("# --------------------------------------------------------------------------- lavori", inizio)
        funzione = sorgente[inizio:fine]
        self.assertIn("from core.lingua import t as _t", funzione)
        for chiave in ["streaming.diag.jellyfin","streaming.diag.local_access","streaming.diag.listen_interface","streaming.diag.installation","streaming.diag.local_network","streaming.diag.network_adapter","streaming.diag.away_access","streaming.diag.video_acceleration","streaming.diag.windows_firewall","streaming.diag.not_installed","streaming.diag.unreachable","streaming.diag.missing_token","streaming.diag.invalid_token","streaming.diag.api_unavailable","streaming.diag.api_failed","streaming.diag.active","streaming.diag.to_verify","streaming.diag.reachable","streaming.diag.unreachable_network","streaming.diag.server_unreachable","streaming.diag.not_verifiable","streaming.diag.all_interfaces","streaming.diag.local_only","streaming.diag.specific_address","streaming.diag.no_listening_port","streaming.diag.firewall_compatible","streaming.diag.firewall_restricted","streaming.diag.firewall_missing","streaming.diag.installed","streaming.diag.not_found","streaming.diag.private","streaming.diag.public","streaming.diag.not_detected","streaming.diag.detected","streaming.diag.connected","streaming.diag.not_connected","streaming.diag.enabled","streaming.diag.needs_setup","streaming.diag.jellyfin_missing","streaming.diag.jellyfin_unreachable","streaming.diag.token_missing","streaming.diag.token_invalid","streaming.diag.api_unavailable_detail","streaming.diag.api_failed_detail","streaming.diag.api_verified","streaming.diag.api_not_verified","streaming.diag.port_reachable","streaming.diag.port_not_reachable_prefix","streaming.diag.port_not_reachable_suffix","streaming.diag.port_server_unreachable","streaming.diag.no_local_ip","streaming.diag.all_interfaces_detail","streaming.diag.local_only_detail","streaming.diag.specific_address_prefix","streaming.diag.specific_address_suffix","streaming.diag.no_process_listening","streaming.diag.listen_unavailable","streaming.diag.firewall_allowed_prefix","streaming.diag.firewall_allowed_suffix","streaming.diag.firewall_limited_prefix","streaming.diag.firewall_limited_middle","streaming.diag.firewall_limited_suffix","streaming.diag.unspecified","streaming.diag.firewall_not_found_detail","streaming.diag.firewall_unavailable","streaming.diag.installation_present","streaming.diag.installation_missing","streaming.diag.private_network_detail","streaming.diag.public_network_detail","streaming.diag.profile_unavailable","streaming.diag.adapter_connected","streaming.diag.adapter_check","streaming.diag.tailscale_connected","streaming.diag.tailscale_not_connected","streaming.diag.tailscale_optional","streaming.diag.gpu_manages","streaming.diag.gpu_not_used"]:
            with self.subTest(chiave=chiave):
                self.assertIn('"' + chiave + '"', funzione)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in ["streaming.diag.jellyfin","streaming.diag.local_access","streaming.diag.listen_interface","streaming.diag.installation","streaming.diag.local_network","streaming.diag.network_adapter","streaming.diag.away_access","streaming.diag.video_acceleration","streaming.diag.windows_firewall","streaming.diag.not_installed","streaming.diag.unreachable","streaming.diag.missing_token","streaming.diag.invalid_token","streaming.diag.api_unavailable","streaming.diag.api_failed","streaming.diag.active","streaming.diag.to_verify","streaming.diag.reachable","streaming.diag.unreachable_network","streaming.diag.server_unreachable","streaming.diag.not_verifiable","streaming.diag.all_interfaces","streaming.diag.local_only","streaming.diag.specific_address","streaming.diag.no_listening_port","streaming.diag.firewall_compatible","streaming.diag.firewall_restricted","streaming.diag.firewall_missing","streaming.diag.installed","streaming.diag.not_found","streaming.diag.private","streaming.diag.public","streaming.diag.not_detected","streaming.diag.detected","streaming.diag.connected","streaming.diag.not_connected","streaming.diag.enabled","streaming.diag.needs_setup","streaming.diag.jellyfin_missing","streaming.diag.jellyfin_unreachable","streaming.diag.token_missing","streaming.diag.token_invalid","streaming.diag.api_unavailable_detail","streaming.diag.api_failed_detail","streaming.diag.api_verified","streaming.diag.api_not_verified","streaming.diag.port_reachable","streaming.diag.port_not_reachable_prefix","streaming.diag.port_not_reachable_suffix","streaming.diag.port_server_unreachable","streaming.diag.no_local_ip","streaming.diag.all_interfaces_detail","streaming.diag.local_only_detail","streaming.diag.specific_address_prefix","streaming.diag.specific_address_suffix","streaming.diag.no_process_listening","streaming.diag.listen_unavailable","streaming.diag.firewall_allowed_prefix","streaming.diag.firewall_allowed_suffix","streaming.diag.firewall_limited_prefix","streaming.diag.firewall_limited_middle","streaming.diag.firewall_limited_suffix","streaming.diag.unspecified","streaming.diag.firewall_not_found_detail","streaming.diag.firewall_unavailable","streaming.diag.installation_present","streaming.diag.installation_missing","streaming.diag.private_network_detail","streaming.diag.public_network_detail","streaming.diag.profile_unavailable","streaming.diag.adapter_connected","streaming.diag.adapter_check","streaming.diag.tailscale_connected","streaming.diag.tailscale_not_connected","streaming.diag.tailscale_optional","streaming.diag.gpu_manages","streaming.diag.gpu_not_used"]), f"Chiavi diagnostica mancanti in {codice}.json")

    def test_riepilogo_rete_streaming_localizzato(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "core", "ui_web_pagine.py"), encoding="utf-8") as f:
            sorgente = f.read()
        inizio = sorgente.index("def _riepilogo_rete(st, dispositivi=None):")
        fine = sorgente.index("def _diagnostica_server", inizio)
        funzione = sorgente[inizio:fine]
        for chiave in ("streaming.diag.private", "streaming.diag.public", "streaming.diag.domain", "streaming.diag.not_detected", "streaming.diag.device"):
            with self.subTest(chiave=chiave):
                self.assertIn('"' + chiave + '"', funzione)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in ("streaming.diag.private", "streaming.diag.public", "streaming.diag.domain", "streaming.diag.not_detected", "streaming.diag.device")))

        from core.ui_web_pagine import _riepilogo_rete
        riepilogo = _riepilogo_rete({"profilo": "Private", "ip": "127.0.0.1", "scheda": {}}, [{"nome": "", "sta_guardando": True}])
        self.assertEqual(riepilogo["profilo"], lingua.t("streaming.diag.private"))
        self.assertEqual(riepilogo["ip"], lingua.t("streaming.diag.not_detected"))
        self.assertEqual(riepilogo["dispositivi_attivi"][0]["nome"], lingua.t("streaming.diag.device"))

    def test_messaggi_server_localizzati(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "core", "ui_web_pagine.py"), encoding="utf-8") as f:
            sorgente = f.read()
        inizio = sorgente.index("def _traduci_messaggi_ui(risposta):")
        fine = sorgente.index("class ", inizio)
        helper = sorgente[inizio:fine]
        for chiave in ["server.page_unknown","server.action_pc_only","server.page_outdated","server.action_unknown","server.already_working","server.setting_unknown","server.no_longer_available","server.no_longer_playing","server.collection_busy","server.list_changed","server.jellyfin_required","server.analysis_running","server.no_phone_videos","server.copy_busy","server.new_ui_inactive","server.phone_running","server.new_pin_created","server.nothing_to_move","server.resume_from_prefix","server.resume_from_middle","server.resume_from_suffix","server.sleep_job_title","server.cleanup_title"]:
            with self.subTest(chiave=chiave):
                self.assertIn('"' + chiave + '"', helper)
        self.assertIn('_traduci_messaggi_ui(fn(q))', sorgente)
        self.assertIn('r = _traduci_messaggi_ui(r)', sorgente)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in ["server.page_unknown","server.action_pc_only","server.page_outdated","server.action_unknown","server.already_working","server.setting_unknown","server.no_longer_available","server.no_longer_playing","server.collection_busy","server.list_changed","server.jellyfin_required","server.analysis_running","server.no_phone_videos","server.copy_busy","server.new_ui_inactive","server.phone_running","server.new_pin_created","server.nothing_to_move","server.resume_from_prefix","server.resume_from_middle","server.resume_from_suffix","server.sleep_job_title","server.cleanup_title"]), f"Chiavi messaggi server mancanti in {codice}.json")

    def test_messaggi_azioni_server_localizzati(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "core", "ui_web_pagine.py"), encoding="utf-8") as f:
            sorgente = f.read()
        inizio = sorgente.index("def _traduci_messaggi_ui(risposta):")
        fine = sorgente.index("class ", inizio)
        helper = sorgente[inizio:fine]
        for chiave in ["server.invalid_title","server.title_not_found_tmdb","server.invalid_genre","server.library_not_ready","server.tmdb_key_required","server.invalid_date","server.file_not_found","server.unknown_title","server.minutes_between","server.no_external_italian_subtitles","server.jellyfin_ready_install_tv","server.home_network_private","server.no_intros_to_fix","server.analysis_started","server.jellyfin_scans_fixed","server.tailscale_install","server.tailscale_signin","server.done"]:
            with self.subTest(chiave=chiave):
                self.assertIn('"' + chiave + '"', helper)
        self.assertIn("if isinstance(valore, str):", helper)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in ["server.invalid_title","server.title_not_found_tmdb","server.invalid_genre","server.library_not_ready","server.tmdb_key_required","server.invalid_date","server.file_not_found","server.unknown_title","server.minutes_between","server.no_external_italian_subtitles","server.jellyfin_ready_install_tv","server.home_network_private","server.no_intros_to_fix","server.analysis_started","server.jellyfin_scans_fixed","server.tailscale_install","server.tailscale_signin","server.done"]), f"Chiavi azioni mancanti in {codice}.json")

    def test_etichette_home_episodi_e_pagine_localizzate(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        for nome in ("app.js", "pagine.js"):
            with open(os.path.join(radice, "ui_web", nome), encoding="utf-8") as f:
                js = f.read()
            for chiave in ["web.see_all_titles_for","web.resume_episode","web.airs_on","page.tomorrow","page.in_days","page.episodes_from_your_shows","page.extra_to_discover","page.for_you","page.popular","page.other_series","page.recommended_for_you","web.person","web.born_on","web.titles_in_library","web.no_titles_for_person","web.titles_you_have_for_person", "web.no_titles_for_person_yet", "web.more_titles_online", "web.saga_have_count", "web.saga_missing_hint", "web.saga_complete", "web.tmdb_sheet","web.next_episode", "web.to_download_count", "web.episodes_short", "web.since_minutes", "web.owned_count", "web.added_episode_to_catchup", "web.episodes_added_to_catchup", "page.open_jellyfin_device", "page.delete_permanently_confirm", "page.movie_in_cinemas", "page.new_series", "page.new_season", "page.convert_audio_confirm", "page.convert", "page.subtitle_account_title", "page.subtitle_account_instructions", "page.api_key", "page.username", "page.password", "page.leave_blank_to_keep", "page.save_and_test","web.watch_title","web.featured","web.episode_open_details","web.season_marked_watched","web.episode_marked_watched","web.season_marked_unwatched","web.episode_marked_unwatched","web.cast","web.save_failed","web.in_list","web.added_to_catch_up","web.opening_on_pc","web.cannot_open","web.ok","web.to_catch_up","web.choose_folder","web.add_profile"]:
                if chiave in js:
                    break
        with open(os.path.join(radice, "ui_web", "app.js"), encoding="utf-8") as f:
            app = f.read()
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            pagine = f.read()
        for chiave in ["web.see_all_titles_for","web.watch_title","web.featured","web.episode_open_details","web.season_marked_watched","web.episode_marked_watched","web.season_marked_unwatched","web.episode_marked_unwatched","web.cast","web.save_failed","web.in_list","web.added_to_catch_up","web.opening_on_pc","web.cannot_open","web.ok","web.to_catch_up","web.choose_folder","web.add_profile"]:
            with self.subTest(chiave=chiave):
                self.assertTrue(any((funzione + '("' + chiave + '"') in app or (funzione + '("' + chiave + '"') in pagine for funzione in ("t", "tr")))
        self.assertNotIn("'<div class=\\\"mini-vuoto\\\">${t(", pagine)
        self.assertNotIn("'<span class=\\\"badge", pagine)
        for chiave in ("web.owned", "web.this_title", "web.watched", "web.not_owned", "page.no_announced_episodes"):
            self.assertTrue('t("' + chiave + '"' in pagine or 'tr("' + chiave + '"' in pagine)
        meta = app[app.index("function metaTitolo(t)"):app.index("// ------------------------------------------------------------------ schede (card)")]
        riepilogo = app[app.index("function riassuntoStagioni(t)"):app.index("function cardContinua")]
        self.assertNotIn('t("web.', meta, "metaTitolo(t) deve usare tr() per non chiamare il titolo come funzione")
        self.assertNotIn('t("web.', riepilogo, "riassuntoStagioni(t) deve usare tr() per non chiamare il titolo come funzione")
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in ["web.see_all_titles_for","web.watch_title","web.featured","web.episode_open_details","web.season_marked_watched","web.episode_marked_watched","web.season_marked_unwatched","web.episode_marked_unwatched","web.cast","web.save_failed","web.in_list","web.added_to_catch_up","web.opening_on_pc","web.cannot_open","web.ok","web.to_catch_up","web.choose_folder","web.add_profile"]), f"Chiavi home/pagine mancanti in {codice}.json")

    def test_stati_tmdb_e_gruppi_persona_localizzati(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            ui = f.read()
        with open(os.path.join(radice, "core", "ui_web_pagine.py"), encoding="utf-8") as f:
            core = f.read()
        for chiave in ("web.series_status_ongoing", "web.series_status_ended", "web.series_status_canceled", "web.series_status_in_production", "web.series_status_planned", "web.series_status_pilot"):
            self.assertIn('tr("' + chiave + '"', ui)
        for chiave in ("web.person_lead_roles", "web.person_other_roles", "web.person_directing", "server.tmdb_unavailable"):
            self.assertIn('"' + chiave + '"', core)
        self.assertNotIn('"Da protagonista"', core)
        self.assertNotIn('"Altri ruoli"', core)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in ("web.series_status_ongoing", "web.series_status_ended", "web.series_status_canceled", "web.series_status_in_production", "web.series_status_planned", "web.series_status_pilot", "web.person_lead_roles", "web.person_other_roles", "web.person_directing", "server.tmdb_unavailable")), f"Chiavi mancanti in {codice}.json")

    def test_nota_privacy_ntfy_localizzata(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            pagine = f.read()
        self.assertIn('t("settings.ntfy_privacy_note"', pagine)
        self.assertNotIn("Tienilo per te: chi lo conosce può leggere gli avvisi.", pagine)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertIn("settings.ntfy_privacy_note", catalogo)

    def test_impostazioni_streaming_fallbacks_localizzati(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            pagine = f.read()
        for chiave in ("streaming.away.copy_address", "streaming.select_and_copy", "streaming.diag.specific_address", "server.done", "settings.ntfy_find_name", "settings.version", "settings.update_source", "settings.update_requires_confirmation", "settings.folder", "settings.last_successful"):
            self.assertIn('t("' + chiave + '"', pagine)
        self.assertNotIn("Copia l'indirizzo", pagine)
        self.assertNotIn("Selezionalo e copialo:", pagine)
        self.assertNotIn("lo trovi in MyCinema sul PC", pagine)
        self.assertNotIn("Ultimo riuscito:", pagine)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in ("streaming.select_and_copy", "settings.ntfy_find_name", "settings.version", "settings.update_source", "settings.update_requires_confirmation", "settings.folder", "settings.last_successful")), f"Chiavi mancanti in {codice}.json")

    def test_testi_residui_uscite_e_player_localizzati(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "app.js"), encoding="utf-8") as f:
            app = f.read()
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            pagine = f.read()
        self.assertIn('tr("player.playback"', app)
        self.assertIn('tr("player.pip_unavailable"', app)
        for chiave in ("page.al_cinema", "page.new_series", "page.new_season", "page.released_missing", "page.episodes_from_your_shows"):
            self.assertIn('t("' + chiave + '"', pagine)
        self.assertNotIn('"al cinema"', pagine)
        self.assertNotIn('"nuova serie"', pagine)
        self.assertNotIn('"Usciti e non li hai"', pagine)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in ("player.playback", "player.pip_unavailable", "page.al_cinema", "page.new_series", "page.new_season", "page.released_missing", "page.episodes_from_your_shows")), f"Chiavi mancanti in {codice}.json")

    def test_etichette_accessibili_carosello_localizzate(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "app.js"), encoding="utf-8") as f:
            js = f.read()
        for chiave in ["web.carousel","web.slide_number","web.item_count_aria"]:
            with self.subTest(chiave=chiave):
                self.assertTrue('t("' + chiave + '"' in js or 'tr("' + chiave + '"' in js)
        for codice in ("it", "en"):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            self.assertTrue(all(k in catalogo for k in ["web.carousel","web.slide_number","web.item_count_aria"]), f"Chiavi carosello mancanti in {codice}.json")


    def test_localizzazione_finestra_uscite_cartella_e_associazione(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        for chiave in (
            "page.my_series", "page.no_episodes_for_series", "page.releases_suggestions",
            "web.title_added_to_catchup", "web.choose_media_folder_title",
            "web.choose_media_folder_description", "phonepage.pair_instruction_intro",
            "phonepage.pair_instruction_1", "phonepage.pair_instruction_2",
            "phonepage.pair_instruction_3", "phonepage.pair_instruction_4",
            "phonepage.pair_address_label", "web.profiles_title", "web.profile_in_use",
            "web.jellyfin_account", "web.profile_pc_account", "web.profiles_description",
            "web.new_profile_title", "web.profile_login_instruction", "web.profile_name",
            "web.jellyfin_user", "web.jellyfin_password", "web.verify_and_add_profile",
            "web.switch_profile_confirm", "web.switch_profile_title",
            "web.separate_profile_confirm", "web.separate_profile_title"
        ):
            with self.subTest(chiave=chiave):
                self.assertIn(f't("{chiave}"', js)
        attesi = {
            "it": {
                "web.choose_media_folder_title": "Scegli la cartella dei tuoi film e serie",
                "phonepage.pair_address_label": "Indirizzo per l'associazione",
                "web.profiles_title": "Profili",
                "web.profile_in_use": "in uso",
                "web.new_profile_title": "Nuovo profilo",
                "web.switch_profile_title": "Cambia profilo",
            },
            "en": {
                "web.choose_media_folder_title": "Choose your movies and TV folder",
                "phonepage.pair_address_label": "Pairing address",
                "web.profiles_title": "Profiles",
                "web.profile_in_use": "in use",
                "web.new_profile_title": "New profile",
                "web.switch_profile_title": "Switch profile",
            },
        }
        for codice, valori in attesi.items():
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            for chiave, valore in valori.items():
                self.assertEqual(catalogo[chiave], valore)

    def test_controllo_file_etichette_accessibili_localizzate(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            pagine = f.read()
        inizio = pagine.index("P.controllo =")
        fine = pagine.index("// ================================================================== Cosa sta facendo", inizio)
        controllo = pagine[inizio:fine]
        self.assertIn('t("files.fix_audio_for", "Fix audio for {file}")', controllo)
        self.assertIn('t("files.download_subtitles_for", "Download subtitles for {file}")', controllo)
        self.assertIn('t("menu.strumenti", "Tools")', controllo)
        self.assertNotIn('aria-label="Sistema audio per', controllo)
        self.assertNotIn('aria-label="Scarica sottotitoli per', controllo)
        for codice, expected in (("it", {"files.fix_audio_for": "Sistema l'audio di {file}", "files.download_subtitles_for": "Scarica i sottotitoli per {file}"}), ("en", {"files.fix_audio_for": "Fix audio for {file}", "files.download_subtitles_for": "Download subtitles for {file}"})):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            for chiave, valore in expected.items():
                self.assertEqual(catalogo[chiave], valore)

    def test_attivita_consigliati_e_lista_localizzati(self):
        radice = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            pagine = f.read()
        inizio = pagine.index("P.attivita =")
        fine = pagine.index("// ================================================================== TV e streaming", inizio)
        attivita = pagine[inizio:fine]
        self.assertIn('t("activity.origin", "Activity")', attivita)
        self.assertIn('t("activity.since", "since {time}")', attivita)
        self.assertNotIn('|| "Attività"', attivita)
        self.assertIn('t("menu.scopri", "Discover")', pagine[pagine.index("P.consigliati ="):pagine.index("function dettaglioConsiglio")])
        inizio = pagine.index("P.da_recuperare =")
        fine = pagine.index("async function extraRiga", inizio)
        recupero = pagine[inizio:fine]
        self.assertIn('t("web.removed_from_list", "{title} removed from the list")', recupero)
        self.assertNotIn("tolto dalla lista", recupero)
        for codice, valori in (("it", {"activity.since": "da {time}", "web.removed_from_list": "{title} tolto dalla lista"}), ("en", {"activity.since": "since {time}", "web.removed_from_list": "{title} removed from the list"})):
            with open(os.path.join(radice, "lingue", codice + ".json"), encoding="utf-8") as f:
                catalogo = json.load(f)
            for chiave, valore in valori.items():
                self.assertEqual(catalogo[chiave], valore)


if __name__ == "__main__":
    unittest.main()
