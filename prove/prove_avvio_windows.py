"""Prove dell'avvio con Windows e dei segnali verso l'avviatore (P0-1 e P0-2)."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import segnale_launcher, sfondo  # noqa: E402


class ProveAvvioWindows(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.inst = Path(self.tmp.name) / "MyCinema"
        self.exe = self.inst / "versions" / "1.8.0" / "MyCinema.exe"
        self.exe.parent.mkdir(parents=True)
        self.exe.write_bytes(b"x")
        self.launcher = self.inst / "MyCinemaLauncher.exe"

    def tearDown(self):
        self.tmp.cleanup()

    def frozen(self, exe):
        return patch.multiple(sys, frozen=True, executable=str(exe), create=True)

    def test_comando_avvio_usa_il_launcher(self):
        self.launcher.write_bytes(b"x")
        with self.frozen(self.exe):
            self.assertEqual(sfondo.comando_avvio(), f'"{os.path.abspath(self.launcher)}" --sfondo')

    def test_comando_avvio_installazione_piatta_con_launcher(self):
        self.launcher.write_bytes(b"x")
        piatto = self.inst / "MyCinema.exe"
        piatto.write_bytes(b"x")
        with self.frozen(piatto):
            self.assertEqual(sfondo.comando_avvio(), f'"{os.path.abspath(self.launcher)}" --sfondo')

    def test_senza_launcher_resta_l_eseguibile(self):
        with self.frozen(self.exe):
            self.assertEqual(sfondo.comando_avvio(), f'"{self.exe}" --sfondo')

    def test_ripara_avvio_vecchia_versione(self):
        """Dopo un aggiornamento la chiave Run puntava a versions\\1.7.8: va riallineata all'avviatore."""
        self.launcher.write_bytes(b"x")
        scritte = []
        vecchio = f'"{self.inst / "versions" / "1.7.8" / "MyCinema.exe"}" --sfondo'
        with self.frozen(self.exe):
            self.assertTrue(sfondo.ripara_avvio(leggi=lambda: vecchio, scrivi=lambda: scritte.append(1)))
            self.assertEqual(scritte, [1])
            gia_ok = sfondo.comando_avvio()
            self.assertFalse(sfondo.ripara_avvio(leggi=lambda: gia_ok, scrivi=lambda: scritte.append(2)))
        self.assertEqual(scritte, [1])

    def test_ripara_avvio_non_riattiva_se_spento(self):
        scritte = []
        with self.frozen(self.exe):
            self.assertFalse(sfondo.ripara_avvio(leggi=lambda: None, scrivi=lambda: scritte.append(1)))
        self.assertEqual(scritte, [])

    def test_segnale_scrive_atomico_e_toglie_la_variabile(self):
        marker = Path(self.tmp.name) / "pronto.flag"
        with patch.dict(os.environ, {segnale_launcher.ENV_PRONTO: str(marker)}):
            self.assertTrue(segnale_launcher.segnala(segnale_launcher.ISTANZA))
            self.assertNotIn(segnale_launcher.ENV_PRONTO, os.environ)
            self.assertFalse(segnale_launcher.segnala(segnale_launcher.PRONTO))   # una volta sola
        self.assertEqual(marker.read_text(encoding="utf-8"), "istanza")
        self.assertFalse(Path(str(marker) + ".tmp").exists())

    def test_segnale_senza_launcher(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop(segnale_launcher.ENV_PRONTO, None)
            self.assertFalse(segnale_launcher.segnala())

    def test_istanza_unica_segnala_prima_di_uscire(self):
        """Seconda copia: deve segnalare «istanza» all'avviatore prima di os._exit(0)."""
        marker = Path(self.tmp.name) / "istanza.flag"

        class Connessione:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def sendall(self, dati):
                pass

        class Uscita(Exception):
            pass

        def esci(codice):
            raise Uscita(codice)

        with patch.dict(os.environ, {segnale_launcher.ENV_PRONTO: str(marker)}), \
             patch("socket.create_connection", return_value=Connessione()), \
             patch.object(sfondo.os, "_exit", side_effect=esci):
            with self.assertRaises(Uscita):
                sfondo.istanza_unica(lambda: None)
        self.assertEqual(marker.read_text(encoding="utf-8"), "istanza")


if __name__ == "__main__":
    unittest.main()
