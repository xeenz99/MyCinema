"""Mentre guardi: lavori a basso regime (o in pausa), Jellyfin rallentato e rimesso, copia sul telefono piano."""
import os
import stat
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import coordinatore, impostazioni, sincronizza, streaming  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._env = patch.dict(os.environ, {"LOCALAPPDATA": self.tmp.name})
        self._env.start()
        impostazioni._cache.update({"firma": None, "dati": None})

    def tearDown(self):
        self._env.stop()
        self.tmp.cleanup()


class ProveCoordinatore(Base):
    def test_basso_regime_non_blocca(self):
        app = SimpleNamespace(guardando=True, pagine={})
        with patch.object(coordinatore, "lavori_pesanti", return_value=[]):
            self.assertEqual(coordinatore.occupato(app, ignora="Raccolta"), "")
            impostazioni.imposta("mentre_guardi", "pausa")
            self.assertEqual(coordinatore.occupato(app, ignora="Raccolta"), "stai guardando qualcosa")

    def test_un_lavoro_pesante_alla_volta_resta(self):
        app = SimpleNamespace(guardando=True, pagine={})
        with patch.object(coordinatore, "lavori_pesanti", return_value=["Backup: copio"]):
            self.assertEqual(coordinatore.occupato(app, ignora="Raccolta"), "Backup: copio")

    def test_lavoro_scaduto_segnalato_una_sola_volta(self):
        limite = coordinatore.BLOCCATO_DOPO_S
        lavori = [{"testo": "Backup: lento", "inizio": 0}, {"testo": "Telefono", "inizio": 1}]
        with patch.object(coordinatore.attivita, "adesso", return_value=(lavori, [])), \
                patch.object(coordinatore, "_segnalati", set()), patch("time.time", return_value=limite + 1), \
                self.assertLogs(level="WARNING") as registro:
            for _ in range(2):
                self.assertEqual(coordinatore.lavori_pesanti(), ["Telefono"])
        self.assertEqual(len(registro.records), 1)

    def test_modalita_sfondo_fallita_non_falsifica_annidamento(self):
        import ctypes
        from unittest.mock import Mock, call
        from core import attivita

        for primo_esito in (False, OSError("simulated priority failure")):
            with self.subTest(primo_esito=primo_esito):
                k = Mock()
                k.GetCurrentThread.return_value = 123
                k.SetThreadPriority.side_effect = [primo_esito, True, True]
                with (patch.object(ctypes, "windll", SimpleNamespace(kernel32=k), create=True),
                      patch.object(os, "name", "nt"),
                      patch.object(attivita, "_locale", threading.local())):
                    with attivita.lavoro("Raccolta: failed begin"):
                        self.assertEqual(getattr(attivita._locale, "livello", 0), 0)
                    with attivita.lavoro("Raccolta: retry"):
                        self.assertEqual(attivita._locale.livello, 1)
                        with attivita.lavoro("Raccolta: nested transfer"):
                            self.assertEqual(attivita._locale.livello, 2)
                        self.assertEqual(attivita._locale.livello, 1)
                    self.assertEqual(attivita._locale.livello, 0)
                    self.assertEqual(k.SetThreadPriority.call_args_list, [
                        call(123, attivita._SFONDO_INIZIO),
                        call(123, attivita._SFONDO_INIZIO),
                        call(123, attivita._SFONDO_FINE),
                    ])

    def test_limite_telefono(self):
        self.assertEqual(coordinatore.limite_telefono(SimpleNamespace(guardando=True)), coordinatore.VELOCITA_TELEFONO)
        self.assertIsNone(coordinatore.limite_telefono(SimpleNamespace(guardando=False)))


class ProveJellyfin(Base):
    def setUp(self):
        super().setUp()
        self.conf = {"LibraryScanFanoutConcurrency": 0, "LibraryMetadataRefreshConcurrency": 0,
                     "ParallelImageEncodingLimit": 0, "Altro": "x",
                     "TrickplayOptions": {"ProcessPriority": "BelowNormal", "ProcessThreads": 2, "Interval": 10000}}
        self.inviate = []

        def richiesta(metodo, percorso, corpo=None, token=None, timeout=None):
            if metodo == "GET" and percorso == "/System/Configuration":
                import copy
                return copy.deepcopy(self.conf)
            if metodo == "POST" and percorso == "/System/Configuration":
                self.inviate.append(corpo)
                self.conf = corpo
            return None
        self.p = [patch.object(streaming, "_richiesta", side_effect=richiesta),
                  patch.object(streaming, "_token", return_value="t")]
        for x in self.p:
            x.start()

    def tearDown(self):
        for x in self.p:
            x.stop()
        super().tearDown()

    def test_rallenta_e_rimette_com_era(self):
        self.assertTrue(streaming.rallenta_jellyfin())
        self.assertEqual(self.conf["TrickplayOptions"]["ProcessPriority"], "Idle")
        self.assertEqual((self.conf["LibraryScanFanoutConcurrency"], self.conf["TrickplayOptions"]["ProcessThreads"]), (1, 1))
        self.assertFalse(streaming.rallenta_jellyfin())          # già rallentato: non salva valori sbagliati
        self.assertTrue(streaming.ripristina_jellyfin())
        self.assertEqual(self.conf["TrickplayOptions"], {"ProcessPriority": "BelowNormal", "ProcessThreads": 2, "Interval": 10000})
        self.assertEqual(self.conf["LibraryScanFanoutConcurrency"], 0)
        self.assertEqual(self.conf["Altro"], "x")
        self.assertFalse(streaming.ripristina_jellyfin())         # niente da rimettere
        self.assertIsNone(impostazioni.carica().get("jellyfin_regime"))

    def test_priorita_numerica(self):
        self.conf["TrickplayOptions"]["ProcessPriority"] = 16384
        streaming.rallenta_jellyfin()
        self.assertEqual(self.conf["TrickplayOptions"]["ProcessPriority"], 64)
        streaming.ripristina_jellyfin()
        self.assertEqual(self.conf["TrickplayOptions"]["ProcessPriority"], 16384)

    def test_a_basso_regime_ferma_solo_le_sigle(self):
        compiti = [{"Id": "1", "Key": "RefreshTrickplayImages", "Name": "Anteprime", "State": "Running"},
                   {"Id": "2", "Key": "RefreshLibrary", "Name": "Scansione", "State": "Running"},
                   {"Id": "3", "Key": "IntroSkipperDetect", "Name": "Rileva intro", "State": "Running"}]
        cancellati = []

        def richiesta(metodo, percorso, corpo=None, token=None, timeout=None):
            if metodo == "GET":
                return compiti
            cancellati.append(percorso)
        with patch.object(streaming, "_richiesta", side_effect=richiesta):
            self.assertEqual(streaming.ferma_lavori_pesanti(solo_non_rallentabili=True), ["3"])
            self.assertEqual(sorted(streaming.ferma_lavori_pesanti()), ["1", "2", "3"])


@unittest.skipIf(os.name == "nt", "adb finto scritto per una shell POSIX")
class ProveCopiaLenta(Base):
    def setUp(self):
        super().setUp()
        self.adb = Path(self.tmp.name) / "adb"
        # adb finto: «adb -s X exec-in "cat > 'file'"» → esegue il comando con la shell
        self.adb.write_text('#!/bin/sh\nshift 3\nexec sh -c "$1"\n')
        self.adb.chmod(self.adb.stat().st_mode | stat.S_IEXEC)
        self.sorgente = Path(self.tmp.name) / "film.mkv"
        self.sorgente.write_bytes(os.urandom(2 * 1024 * 1024))
        self.dest = Path(self.tmp.name) / "telefono.part"
        self.p = [patch.object(sincronizza.android, "percorso_adb", return_value=str(self.adb)),
                  patch.object(sincronizza, "_dimensione_remota",
                               side_effect=lambda s, p, stop=None: os.path.getsize(p) if os.path.exists(p) else 0)]
        for x in self.p:
            x.start()

    def tearDown(self):
        for x in self.p:
            x.stop()
        sincronizza.limite_velocita = None
        super().tearDown()

    def test_copia_piano_mentre_guardi(self):
        sincronizza.limite_velocita = lambda: 4 * 1024 * 1024
        inizio = time.monotonic()
        sincronizza._push_lento("X", str(self.sorgente), str(self.dest), timeout=60)
        self.assertGreaterEqual(time.monotonic() - inizio, 0.4)       # 2 MB a 4 MB/s
        self.assertEqual(self.dest.read_bytes(), self.sorgente.read_bytes())

    def test_finito_di_guardare_torna_veloce(self):
        sincronizza.limite_velocita = lambda: None
        inizio = time.monotonic()
        sincronizza._push_lento("X", str(self.sorgente), str(self.dest), timeout=60)
        self.assertLess(time.monotonic() - inizio, 0.4)

    def test_stop_interrompe(self):
        sincronizza.limite_velocita = lambda: 512 * 1024
        stop = threading.Event()
        threading.Timer(0.3, stop.set).start()
        with self.assertRaises(InterruptedError):
            sincronizza._push_lento("X", str(self.sorgente), str(self.dest), timeout=60, stop=stop)


class ProveCopiaLentaPortabile(Base):
    """Verifica il ritmo e la cancellazione anche quando manca la shell POSIX."""

    def esegui(self, limiti, *, arresta=False):
        from io import BytesIO

        sorgente = Path(self.tmp.name) / "film.mkv"
        sorgente.write_bytes(b"a" * sincronizza.BLOCCO + b"b")
        stop = threading.Event()
        pause = []
        stdin = BytesIO()
        file_scritti = []

        def chiudi():
            file_scritti.append(stdin.getvalue())

        def dormi(secondi):
            pause.append(secondi)
            if arresta:
                stop.set()

        with patch.object(stdin, "close", side_effect=chiudi), \
                patch.object(sincronizza, "time", SimpleNamespace(monotonic=lambda: 0, sleep=dormi)), \
                patch.object(sincronizza, "limite_velocita", side_effect=limiti), \
                patch.object(sincronizza.android, "percorso_adb", return_value="adb-di-prova"), \
                patch.object(sincronizza.subprocess, "Popen") as adb, \
                patch.object(sincronizza, "_dimensione_remota", return_value=sorgente.stat().st_size) as dimensione:
            processo = adb.return_value
            processo.stdin = stdin
            processo.stderr.read.return_value = b""
            processo.wait.return_value = 0
            if arresta:
                with self.assertRaises(InterruptedError):
                    sincronizza._push_lento("X", str(sorgente), "/prova.part", 10, stop=stop)
                processo.kill.assert_called_once_with()
                dimensione.assert_not_called()
            else:
                sincronizza._push_lento("X", str(sorgente), "/prova.part", 10, stop=stop)
                processo.kill.assert_not_called()
                dimensione.assert_called_once_with("X", "/prova.part", stop=stop)
                self.assertEqual(file_scritti, [sorgente.read_bytes()])
            self.assertEqual(adb.call_args.args[0][:4], ["adb-di-prova", "-s", "X", "exec-in"])
        return pause

    def test_rallenta_un_blocco_e_torna_veloce_al_successivo(self):
        self.assertEqual(self.esegui([2 * sincronizza.BLOCCO, None]), [0.25, 0.25])

    def test_senza_limite_non_attende(self):
        self.assertEqual(self.esegui([None, None]), [])

    def test_stop_interrompe_prima_del_blocco_successivo(self):
        self.assertEqual(self.esegui([sincronizza.BLOCCO], arresta=True), [0.25])


class ProveGioco(unittest.TestCase):
    def test_gioco_a_schermo_intero(self):
        from types import SimpleNamespace
        from core import coordinatore
        app = SimpleNamespace(guardando=False, gioco=True, pagine={})
        with patch.object(coordinatore, "lavori_pesanti", return_value=[]):
            self.assertEqual(coordinatore.occupato(app, ignora="Backup"), "c'è un gioco a schermo intero")
            self.assertEqual(coordinatore.occupato(app, ignora="Jellyfin: controllo"), "c'è un gioco a schermo intero")
            with patch("core.raccolta.in_corso", return_value=False):
                self.assertEqual(coordinatore.occupato(app, ignora="Raccolta"), "")   # continua piano
            app.gioco = False
            self.assertEqual(coordinatore.occupato(app, ignora="Backup"), "")

    def test_guardiano_ferma_le_anteprime_mentre_giochi(self):
        from pathlib import Path
        sorgente = (Path(__file__).resolve().parent.parent / "ui" / "pagine_media.py").read_text(encoding="utf-8")
        self.assertIn('modo = "gioco" if app.gioco else ("guarda" if app.guardando else None)', sorgente)
        # mentre giochi niente «basso regime»: le anteprime (scheda video) si fermano del tutto
        self.assertIn('basso = coordinatore.basso_regime() and modo == "guarda"', sorgente)


class ProveLavoroBloccato(unittest.TestCase):
    def test_lavoro_fermo_da_ore_non_blocca_gli_altri(self):
        import time
        from core import attivita, coordinatore
        adesso = time.time()
        voci = [{"testo": "Backup di MyCinema e Jellyfin", "inizio": adesso - 3 * 3600},
                {"testo": "Telefono: copio", "inizio": adesso - 60}]
        with patch.object(attivita, "adesso", return_value=(voci, [])):
            self.assertEqual(coordinatore.lavori_pesanti(), ["Telefono: copio"])


if __name__ == "__main__":
    unittest.main()
