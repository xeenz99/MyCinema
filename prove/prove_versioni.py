"""Confronto versioni, selezione canali e compatibilità cartelle beta."""

import io
import json
import tempfile
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import aggiornamenti, rollback  # noqa: E402
import launcher


def risposta_github(dati):
    return io.BytesIO(json.dumps(dati).encode("utf-8"))


def release(tag, prerelease=False, draft=False):
    return {
        "tag_name": tag,
        "prerelease": prerelease,
        "draft": draft,
        "body": "novità",
        "assets": [],
        "zipball_url": "https://example.test/codice.zip",
    }


class ProveConfrontoVersioni(unittest.TestCase):
    def setUp(self):
        # Qui si verifica la selezione delle release, con un catalogo diverso per scenario.
        def risposta_senza_cache(percorso, timeout, tipo):
            richiesta = aggiornamenti.urllib.request.Request("https://api.github.com/repos/" + percorso)
            with aggiornamenti.urllib.request.urlopen(richiesta, timeout=timeout) as risposta:
                return json.loads(risposta.read().decode())

        patcher = patch.object(aggiornamenti, "_risposta_github", side_effect=risposta_senza_cache)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_ordinamento_beta_e_stabili(self):
        versioni = ["1.7.14", "1.8.0-beta.1", "1.8.0-beta.2", "1.8.0", "1.8.1"]
        chiavi = [aggiornamenti.numero(v) for v in versioni]
        self.assertTrue(all(k is not None for k in chiavi))
        self.assertEqual(chiavi, sorted(chiavi))
        self.assertTrue(all(a < b for a, b in zip(chiavi, chiavi[1:])))

    def test_ordine_identico_nell_app_e_su_windows(self):
        versioni = ["1.8.0-beta.9", "1.8.0-beta.10", "1.8.0-beta.11", "1.8.0-beta.12",
                    "1.8.0-rc.1", "1.8.0-rc.2", "1.8.0-rc.9", "1.8.0",
                    "1.9.0-beta.01", "1.9.0-beta.02", "1.9.0-beta.10"]
        for versione, seguente in zip(versioni, versioni[1:]):
            with self.subTest(versione=versione):
                self.assertTrue(aggiornamenti._piu_nuova(seguente, versione))
                a, b = [tuple(map(int, aggiornamenti.versione_windows(v).split(".")))
                        for v in (versione, seguente)]
                self.assertEqual(len(a), 4)
                self.assertLess(a, b)
        self.assertEqual(aggiornamenti.numero("v1.9.0-beta.01"), aggiornamenti.numero("1.9.0-beta.1"))
        self.assertEqual(aggiornamenti.versione_windows("1.8.0-rc.1"), "1.8.0.65526")
        for suffisso in ("rc.0", "rc.01", "rc.10", "beta.00", "beta.65526"):
            self.assertIsNone(aggiornamenti.numero("1.8.0-" + suffisso))

    def test_passaggio_automatico_da_beta_a_rc_e_stabile(self):
        for attuale, nuova, prova in [
            ("1.8.0-beta.11", "1.8.0-beta.12", True),
            ("1.8.0-beta.11", "1.8.0-rc.1", True),
            ("1.8.0-beta.12", "1.8.0-rc.1", True),
            ("1.8.0-rc.1", "1.8.0-rc.2", True),
            ("1.8.0-rc.2", "1.8.0", False),
            ("1.9.0-beta.01", "1.9.0-beta.02", True),
        ]:
            prossima = release("v" + nuova, prerelease=prova)
            prossima["assets"] = [{"name": "setup.exe", "browser_download_url": "https://example.test/a"}]
            with (self.subTest(attuale=attuale), patch.object(aggiornamenti, "VERSIONE", attuale),
                  patch.object(aggiornamenti, "repo", return_value="prova/repo"),
                  patch.object(aggiornamenti, "installato", return_value=True),
                  patch.object(aggiornamenti.urllib.request, "urlopen",
                               return_value=risposta_github([prossima]))):
                info = aggiornamenti.controlla()
                self.assertEqual(info["versione"], nuova)
                self.assertEqual(info["beta"], prova)

    def test_rc_con_flag_errato_esclusa_anche_da_latest(self):
        for attuale, canale in [("1.7.14", "stabile"), ("1.8.0-beta.12", "beta")]:
            errata = release("v1.8.0-rc.1")
            with (patch.object(aggiornamenti, "VERSIONE", attuale),
                  patch.object(aggiornamenti, "repo", return_value="prova/repo"),
                  patch.object(aggiornamenti.urllib.request, "urlopen",
                               return_value=risposta_github(errata if canale == "stabile" else [errata]))):
                self.assertIsNone(aggiornamenti.controlla(canale=canale))

    def test_tag_con_o_senza_v(self):
        self.assertEqual(aggiornamenti.numero("v1.8.0-beta.2"),
                         aggiornamenti.numero("1.8.0-beta.2"))
        self.assertEqual(aggiornamenti._tag_versione({"tag_name": "v1.8.0-beta.2"}),
                         "1.8.0-beta.2")

    def test_versione_illeggibile_non_e_mai_piu_nuova(self):
        for invalida in ("", "1.8", "1.8.0-beta", "1.8.0-beta.x", "release-1.9.0", "1.8.0.1"):
            with self.subTest(versione=invalida):
                self.assertIsNone(aggiornamenti.numero(invalida))
                self.assertFalse(aggiornamenti._piu_nuova(invalida, "1.7.14"))
                self.assertFalse(aggiornamenti._piu_nuova("1.8.0", invalida))

    def test_stabile_interroga_solo_releases_latest(self):
        stabile = release("v1.8.0")
        with patch.object(aggiornamenti, "repo", return_value="prova/repo"), \
             patch.object(aggiornamenti, "VERSIONE", "1.7.14"), \
             patch.object(aggiornamenti.urllib.request, "urlopen",
                          return_value=risposta_github(stabile)) as apertura:
            info = aggiornamenti.controlla(canale="stabile")
        self.assertEqual(info["versione"], "1.8.0")
        self.assertFalse(info["beta"])
        self.assertIn("/releases/latest", apertura.call_args.args[0].full_url)

    def test_stabile_non_propone_prerelease(self):
        prerelease = release("1.8.0-beta.2", prerelease=True)
        with patch.object(aggiornamenti, "repo", return_value="prova/repo"), \
             patch.object(aggiornamenti, "VERSIONE", "1.7.14"), \
             patch.object(aggiornamenti.urllib.request, "urlopen",
                          return_value=risposta_github(prerelease)):
            self.assertIsNone(aggiornamenti.controlla(canale="stabile"))

    def test_beta_sceglie_la_piu_nuova_tra_beta_e_stabile(self):
        releases = [
            release("v1.8.0-beta.2", prerelease=True),
            release("1.8.0", prerelease=False),
            release("1.8.0-beta.10", prerelease=True),
            release("1.9.0-beta.1", prerelease=True, draft=True),
        ]
        with patch.object(aggiornamenti, "repo", return_value="prova/repo"), \
             patch.object(aggiornamenti, "VERSIONE", "1.8.0-beta.1"), \
             patch.object(aggiornamenti.urllib.request, "urlopen",
                          return_value=risposta_github(releases)) as apertura:
            info = aggiornamenti.controlla(canale="beta")
        self.assertEqual(info["versione"], "1.8.0")
        self.assertFalse(info["beta"])
        self.assertIn("/releases?per_page=100", apertura.call_args.args[0].full_url)

    def test_installazione_beta_usa_il_canale_beta_anche_con_controllo_predefinito(self):
        releases = [
            release("1.8.0-beta.2", prerelease=True),
            release("1.8.0", prerelease=False),
        ]
        with patch.object(aggiornamenti, "repo", return_value="prova/repo"), \
             patch.object(aggiornamenti, "VERSIONE", "1.8.0-beta.1"), \
             patch.object(aggiornamenti.urllib.request, "urlopen",
                          return_value=risposta_github(releases)) as apertura:
            info = aggiornamenti.controlla()
        self.assertEqual(info["versione"], "1.8.0")
        self.assertFalse(info["beta"])
        self.assertIn("/releases?per_page=100", apertura.call_args.args[0].full_url)

    def test_utente_stabile_puo_scegliere_esplicitamente_il_canale_beta(self):
        releases = [release("1.8.0-beta.1", prerelease=True)]
        with patch.object(aggiornamenti, "repo", return_value="prova/repo"), \
             patch.object(aggiornamenti, "VERSIONE", "1.7.14"), \
             patch.object(aggiornamenti.urllib.request, "urlopen",
                          return_value=risposta_github(releases)):
            info = aggiornamenti.controlla(canale="beta")
        self.assertEqual(info["versione"], "1.8.0-beta.1")
        self.assertTrue(info["beta"])

    def test_beta_sceglie_beta_successiva_se_stabile_non_disponibile(self):
        releases = [
            release("1.8.0-beta.10", prerelease=True),
            release("1.8.0-beta.2", prerelease=True),
            release("1.8.0", prerelease=False),
            release("1.9.0-beta.1", prerelease=True, draft=True),
        ]
        releases[2]["draft"] = True
        with patch.object(aggiornamenti, "repo", return_value="prova/repo"), \
             patch.object(aggiornamenti, "VERSIONE", "1.8.0-beta.1"), \
             patch.object(aggiornamenti.urllib.request, "urlopen",
                          return_value=risposta_github(releases)):
            info = aggiornamenti.controlla(canale="beta")
        self.assertEqual(info["versione"], "1.8.0-beta.10")
        self.assertTrue(info["beta"])

    def test_beta_non_accetta_tag_e_flag_prerelease_incoerenti(self):
        releases = [
            release("1.8.0-beta.2", prerelease=False),
            release("1.8.0", prerelease=True),
        ]
        with patch.object(aggiornamenti, "repo", return_value="prova/repo"), \
             patch.object(aggiornamenti, "VERSIONE", "1.8.0-beta.1"), \
             patch.object(aggiornamenti.urllib.request, "urlopen",
                          return_value=risposta_github(releases)):
            self.assertIsNone(aggiornamenti.controlla(canale="beta"))

    def test_versione_windows_numerica(self):
        self.assertEqual(aggiornamenti.versione_windows("1.8.0"), "1.8.0.65535")
        self.assertEqual(aggiornamenti.versione_windows("v1.8.0-beta.1"), "1.8.0.1")
        self.assertEqual(aggiornamenti.versione_windows("1.8.0-beta.12"), "1.8.0.12")
        with self.assertRaises(ValueError):
            aggiornamenti.versione_windows("1.8.0-beta.x")
        with self.assertRaises(ValueError):
            aggiornamenti.versione_windows("1.8.0-beta.65536")


class ProveInstallazione(unittest.TestCase):
    """Il percorso che scarica e installa deve restare intero: una funzione tolta per sbaglio
    (successe con installato()) bloccherebbe ogni aggiornamento successivo dall'app."""

    def test_installa_arriva_al_controllo_dell_installer(self):
        with patch.object(sys, "frozen", True, create=True):
            self.assertTrue(aggiornamenti.installato())
            with self.assertRaisesRegex(RuntimeError, "manca l'installer"):
                aggiornamenti.installa({"versione": "1.8.0"}, log=lambda *_: None)

    def test_installer_alterato_non_arriva_su_disco(self):
        import hashlib
        digest = "sha256:" + hashlib.sha256(b"installer originale").hexdigest()
        info = aggiornamenti._info_release({
            "tag_name": "v1.8.0",
            "assets": [{"name": "setup.exe", "browser_download_url": "https://github.com/xeenz99/CineFresh/releases/download/v1.8.0/setup.exe",
                        "digest": digest}],
        })
        self.assertEqual(info["digest_installer"], digest)
        with patch.object(aggiornamenti, "installato", return_value=True), \
                patch.object(aggiornamenti, "_scarica", return_value=b"installer differente") as scarica, \
                patch.object(aggiornamenti.tempfile, "NamedTemporaryFile") as temporaneo, \
                patch.object(aggiornamenti.lingua, "lingua_attiva", return_value="it"):
            with self.assertRaisesRegex(RuntimeError, "non corrisponde"):
                aggiornamenti.installa(info, log=lambda *_: None)
            scarica.assert_called_once()
            temporaneo.assert_not_called()
            for valore in (None, "md5:" + "0" * 32):
                scarica.reset_mock()
                info["digest_installer"] = valore
                with self.assertRaisesRegex(RuntimeError, "non disponibile"):
                    aggiornamenti.installa(info, log=lambda *_: None)
                scarica.assert_not_called()
                temporaneo.assert_not_called()

    def test_la_pagina_di_prima_diventa_quella_nuova(self):
        """The address of the old page written by hand would never find CineFresh; any other one stays."""
        with tempfile.TemporaryDirectory() as d, patch.object(aggiornamenti.android, "cartella_dati", return_value=d):
            self.assertEqual(aggiornamenti.repo(), "xeenz99/CineFresh")
            for scritto, atteso in (("xeenz99/MyCinema", "xeenz99/CineFresh"), ("altri/Prova", "altri/Prova"), ("../x", "xeenz99/CineFresh")):
                Path(d, "aggiornamenti.json").write_text(json.dumps({"repo": scritto}), encoding="utf-8")
                self.assertEqual(aggiornamenti.repo(), atteso)
        self.assertTrue(aggiornamenti._piu_nuova(aggiornamenti.VERSIONE, "1.8.0-beta.38"))   # MyCinema finds it by itself

    def test_origine_pacchetto_vincolata_a_repository_e_tag(self):
        with patch.object(aggiornamenti, "repo", return_value="xeenz99/CineFresh"):
            self.assertTrue(aggiornamenti._url_pacchetto_valido(
                "https://github.com/xeenz99/CineFresh/releases/download/v1.8.0/setup.exe", "1.8.0", True))
            self.assertTrue(aggiornamenti._url_pacchetto_valido(
                "https://api.github.com/repos/xeenz99/CineFresh/zipball/v1.8.0", "1.8.0", False))
            for url in ("http://github.com/xeenz99/CineFresh/releases/download/v1.8.0/setup.exe",
                        "https://github.com/altro/MyCinema/releases/download/v1.8.0/setup.exe",
                        "https://github.com/xeenz99/CineFresh/releases/download/v1.7.9/setup.exe",
                        "https://github.com@esempio.invalid/xeenz99/MyCinema/releases/download/v1.8.0/setup.exe"):
                self.assertFalse(aggiornamenti._url_pacchetto_valido(url, "1.8.0", True))

    def test_download_pacchetto_rifiuta_redirect_estranei_prima_della_connessione(self):
        from email.message import Message
        from urllib.request import BaseHandler, ProxyHandler, build_opener
        from urllib.response import addinfourl
        from core import rete_sicura

        # A regression to urlopen must fail without making a real network request.
        self.enterContext(patch.object(aggiornamenti.urllib.request, "urlopen",
                                       side_effect=AssertionError("unexpected unguarded download")))
        installer = "https://github.com/xeenz99/CineFresh/releases/download/v1.8.0/setup.exe"
        asset = "https://release-assets.githubusercontent.com/asset?token=fixture"
        sorgente = "https://api.github.com/repos/xeenz99/CineFresh/zipball/v1.8.0"
        zip_url = "https://codeload.github.com/xeenz99/CineFresh/legacy.zip/refs/tags/v1.8.0"

        class Trasporto(BaseHandler):
            handler_order = 50

            def __init__(self, rotte):
                self.rotte = rotte
                self.contatti = []

            def https_open(self, req):
                url = req.full_url
                self.contatti.append(url)
                destinazione = self.rotte[url]
                intestazioni = Message()
                if destinazione is None:
                    intestazioni["Content-Length"] = "8"
                    risposta = addinfourl(io.BytesIO(b"package!"), intestazioni, url, 200)
                    risposta.msg = "OK"
                else:
                    intestazioni["Location"] = destinazione
                    risposta = addinfourl(io.BytesIO(), intestazioni, url, 302)
                    risposta.msg = "Found"
                return risposta

            http_open = https_open

        for origine, cdn in ((installer, asset), (sorgente, zip_url)):
            trasporto = Trasporto({origine: cdn, cdn: None})
            with patch.object(aggiornamenti.urllib.request, "build_opener",
                              side_effect=lambda handler: build_opener(ProxyHandler({}), handler, trasporto)):
                self.assertEqual(aggiornamenti._scarica(origine), b"package!")
                self.assertEqual(trasporto.contatti, [origine, cdn])

        for origine, cdn, vietato in (
                (installer, asset, "https://example.invalid/evil.exe"),
                (installer, asset, "http://release-assets.githubusercontent.com/asset"),
                (installer, asset, "https://user@release-assets.githubusercontent.com/asset"),
                (installer, asset, "https://release-assets.githubusercontent.com:8443/asset"),
                (installer, asset, "https://release-assets.githubusercontent.com.evil.invalid/asset"),
                (installer, asset, "https://codeload.github.com/other/archive"),
                (sorgente, zip_url, asset)):
            with self.subTest(vietato=vietato):
                trasporto = Trasporto({origine: cdn, cdn: vietato})
                with patch.object(aggiornamenti.urllib.request, "build_opener",
                                  side_effect=lambda handler: build_opener(ProxyHandler({}), handler, trasporto)):
                    with self.assertRaises(rete_sicura.DestinazioneNonConsentita):
                        aggiornamenti._scarica(origine)
                self.assertEqual(trasporto.contatti, [origine, cdn])

        with patch.object(aggiornamenti.urllib.request, "build_opener") as apri:
            for url in (asset, "http://github.com/file", "https://example.invalid/setup.exe"):
                with self.assertRaises(rete_sicura.DestinazioneNonConsentita):
                    aggiornamenti._scarica(url)
            apri.assert_not_called()

    def test_sorgenti_archivio_incoerente_lascia_installazione_intatta(self):
        import io
        import tempfile
        import zipfile
        with tempfile.TemporaryDirectory() as cartella:
            file = Path(cartella) / "app.py"
            file.write_bytes(b"versione precedente")
            dati = io.BytesIO()
            with zipfile.ZipFile(dati, "w") as archivio:
                archivio.writestr("release/app.py", b"aggiornata")
                archivio.writestr("release/APP.py", b"duplicata")
            with self.assertRaisesRegex(RuntimeError, "conflitto"):
                aggiornamenti._aggiorna_sorgenti(dati.getvalue(), cartella)
            self.assertEqual(file.read_bytes(), b"versione precedente")

    def test_sorgenti_errore_di_scrittura_ripristina_file_e_configurazione(self):
        import io
        import tempfile
        import zipfile
        with tempfile.TemporaryDirectory() as cartella:
            base = Path(cartella).resolve()
            app = base / "app.py"
            configurazione = base / "config.json"
            app.write_bytes(b"versione precedente")
            configurazione.write_bytes(b"configurazione locale")
            dati = io.BytesIO()
            with zipfile.ZipFile(dati, "w") as archivio:
                archivio.writestr("release/app.py", b"aggiornata")
                archivio.writestr("release/CONFIG.JSON", b"non deve sostituire i dati")
                archivio.writestr("release/altro.py", b"nuovo file")
            sostituisci = aggiornamenti.os.replace

            def sostituisci_con_errore(src, dst):
                if dst == base / "altro.py":
                    raise PermissionError("blocco simulato")
                sostituisci(src, dst)

            with patch.object(aggiornamenti.os, "replace", side_effect=sostituisci_con_errore):
                with self.assertRaises(PermissionError):
                    aggiornamenti._aggiorna_sorgenti(dati.getvalue(), cartella)
            self.assertEqual(app.read_bytes(), b"versione precedente")
            self.assertEqual(configurazione.read_bytes(), b"configurazione locale")
            self.assertFalse((base / "altro.py").exists())
            aggiornamenti._aggiorna_sorgenti(dati.getvalue(), cartella)
            self.assertEqual(app.read_bytes(), b"aggiornata")
            self.assertEqual(configurazione.read_bytes(), b"configurazione locale")
            self.assertEqual((base / "altro.py").read_bytes(), b"nuovo file")

    def test_sorgenti_recupero_dopo_arresto_improvviso(self):
        import subprocess
        import sys
        import tempfile
        from core import recupero_aggiornamento
        with tempfile.TemporaryDirectory() as cartella:
            base = Path(cartella).resolve()
            (base / "app.py").write_bytes(b"prima")
            (base / "config.json").write_bytes(b"personale")
            script = """
import io, os, sys, zipfile
from pathlib import Path
from core import aggiornamenti
base = Path(sys.argv[1])
dati = io.BytesIO()
with zipfile.ZipFile(dati, "w") as archivio:
    archivio.writestr("release/app.py", b"dopo")
    archivio.writestr("release/altro.py", b"nuovo")
    archivio.writestr("release/config.json", b"non scrivere")
replace = os.replace
def interrompi(src, dst):
    replace(src, dst)
    if Path(dst) == base / "altro.py":
        os._exit(97)
os.replace = interrompi
aggiornamenti._aggiorna_sorgenti(dati.getvalue(), base)
"""
            esito = subprocess.run([sys.executable, "-B", "-c", script, str(base)],
                                   capture_output=True, timeout=30)
            self.assertEqual(esito.returncode, 97, esito.stderr)
            self.assertEqual((base / "app.py").read_bytes(), b"dopo")
            self.assertEqual((base / "altro.py").read_bytes(), b"nuovo")
            recupero_aggiornamento.recupera_sorgenti(base)
            recupero_aggiornamento.recupera_sorgenti(base)
            self.assertEqual((base / "app.py").read_bytes(), b"prima")
            self.assertFalse((base / "altro.py").exists())
            self.assertEqual((base / "config.json").read_bytes(), b"personale")
            self.assertFalse(list(base.glob(".mycinema-aggiornamento-*")))

    def test_aggiornamento_automatico_usa_funzioni_esistenti(self):
        # MyCinema.py chiama aggiornamenti.<nome>: ogni nome usato deve esistere nel modulo
        import ast
        radice = Path(__file__).resolve().parent.parent
        albero = ast.parse((radice / "MyCinema.py").read_text(encoding="utf-8"))
        usati = {n.attr for n in ast.walk(albero) if isinstance(n, ast.Attribute)
                 and isinstance(n.value, ast.Name) and n.value.id == "aggiornamenti"}
        mancanti = sorted(u for u in usati if not hasattr(aggiornamenti, u))
        self.assertEqual(mancanti, [], mancanti)


class ProveCartelleVersioneBeta(unittest.TestCase):
    def test_launcher_manifest_e_cartella_beta(self):
        with tempfile.TemporaryDirectory() as temporanea:
            radice = Path(temporanea)
            beta = radice / "versions" / "1.8.0-beta.1"
            beta.mkdir(parents=True)
            exe = beta / "MyCinema.exe"
            exe.touch()
            manifest = radice / "active.txt"
            launcher.scrivi_manifest(manifest, "1.8.0-beta.1", "1.7.14")
            self.assertEqual(launcher.leggi_manifest(manifest), ("1.8.0-beta.1", "1.7.14"))
            self.assertEqual(launcher.eseguibile_versione(radice, "1.8.0-beta.1"), exe)

    def test_torna_indietro_aggiorna_active_txt_con_versione_beta(self):
        with tempfile.TemporaryDirectory() as temporanea:
            radice = Path(temporanea)
            for versione in ("1.8.0-beta.1", "1.7.14"):
                cartella = radice / "versions" / versione
                cartella.mkdir(parents=True)
                (cartella / "MyCinema.exe").touch()
            manifest = radice / "active.txt"
            manifest.write_text("1.8.0-beta.1\n1.7.14\n", encoding="utf-8")
            with patch.object(rollback, "VERSIONE", "1.8.0-beta.1"), \
                 patch.object(rollback, "radice_installazione", return_value=str(radice)), \
                 patch.object(rollback, "backup_pre_beta", return_value=None), \
                 patch.object(rollback, "esporta_per_versione_precedente"), \
                 patch.object(rollback, "scarta_versione"), \
                 patch.object(rollback.sfondo, "NOME_LAUNCHER", "MyCinemaLauncher.exe"):
                comando = rollback.torna_indietro()
            self.assertEqual(comando, [str(radice / "MyCinemaLauncher.exe")])
            self.assertEqual(manifest.read_text(encoding="utf-8"), "1.7.14\n1.8.0-beta.1\n")

    def test_torna_indietro_risolve_la_cartella_beta(self):
        with tempfile.TemporaryDirectory() as temporanea:
            radice = Path(temporanea)
            for versione in ("1.8.0-beta.1", "1.7.14"):
                cartella = radice / "versions" / versione
                cartella.mkdir(parents=True)
                (cartella / "MyCinema.exe").touch()
            (radice / "active.txt").write_text("1.8.0-beta.1\n1.7.14\n", encoding="utf-8")
            with patch.object(rollback, "VERSIONE", "1.8.0-beta.1"), \
                 patch.object(rollback, "radice_installazione", return_value=str(radice)), \
                 patch.object(rollback, "backup_pre_beta", return_value=None):
                stato = rollback.stato()
            self.assertTrue(stato["disponibile"], stato)
            self.assertEqual(stato["precedente"], "1.7.14")
            self.assertEqual(rollback._eseguibile(str(radice), "1.8.0-beta.1"),
                             str(radice / "versions" / "1.8.0-beta.1" / "MyCinema.exe"))


if __name__ == "__main__":
    unittest.main()
