"""Una sola copia di MyCinema, anche aprendolo più volte in pochi secondi; backup contemporanei separati."""
import os
import socket
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent


class ProveIstanzaUnica(unittest.TestCase):
    def _copia(self, porta):
        codice = textwrap.dedent(f"""
            import sys, time
            sys.path.insert(0, r"{RADICE}")
            from core import sfondo
            sfondo.PORTA = {porta}
            sfondo.istanza_unica(lambda: None)
            print("PRIMA", flush=True)
            time.sleep(3)
        """)
        return subprocess.Popen([sys.executable, "-c", codice], stdout=subprocess.PIPE, text=True)

    def test_copia_aperta_mentre_l_altra_sta_partendo(self):
        """La prima copia ha già preso la porta ma non risponde ancora: la seconda deve aspettare e chiudersi,
        non partire anche lei (succedeva aprendo MyCinema più volte di fila: 4 copie e 4 backup insieme)."""
        prima = socket.socket()
        prima.bind(("127.0.0.1", 0))
        porta = prima.getsockname()[1]
        seconda = self._copia(porta)
        time.sleep(1.5)
        prima.listen(2)            # ora la prima copia è pronta
        uscita = seconda.communicate(timeout=30)[0]
        prima.close()
        self.assertNotIn("PRIMA", uscita)

    def test_quattro_copie_insieme_ne_resta_una(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            porta = s.getsockname()[1]
        processi = [self._copia(porta) for _ in range(4)]
        uscite = [p.communicate(timeout=30)[0] for p in processi]
        self.assertEqual(sum("PRIMA" in u for u in uscite), 1, uscite)

    def test_comando_installer_arriva_al_callback_di_chiusura(self):
        """Il comando usato dall'installer raggiunge il callback senza passare dal thread Tk."""
        sys.path.insert(0, str(RADICE))
        from unittest import mock
        from core import sfondo

        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            porta = s.getsockname()[1]
        ricevuto = __import__("threading").Event()
        with mock.patch.object(sfondo, "PORTA", porta):
            try:
                self.assertTrue(sfondo.istanza_unica(lambda: None, chiudi_installer=ricevuto.set))
                with socket.create_connection(("127.0.0.1", porta), timeout=2) as client:
                    client.sendall(b"esci")
                self.assertTrue(ricevuto.wait(3), "il listener non ha inoltrato la richiesta di chiusura")
            finally:
                self.assertTrue(sfondo.chiudi_istanza(), "il listener non si è arrestato")

    def test_listener_timeout_e_errore_socket(self):
        """Exercise both listener exception paths without relying on scheduling."""
        from unittest import mock
        from core import sfondo

        server = mock.Mock()
        server.accept.side_effect = [socket.timeout(), OSError("test shutdown")]
        with mock.patch.object(socket, "create_connection", side_effect=OSError), \
             mock.patch.object(socket, "socket", return_value=server):
            try:
                self.assertTrue(sfondo.istanza_unica(lambda: None))
                thread = sfondo._thread_server
                thread.join(timeout=3)
                self.assertFalse(thread.is_alive())
                self.assertEqual(server.accept.call_count, 2)
            finally:
                self.assertTrue(sfondo.chiudi_istanza())


    def test_listener_arresto_prima_di_accept(self):
        """Cover the listener's early exit with a pre-set stop event."""
        import threading
        from unittest import mock
        from core import sfondo

        stop = threading.Event()
        stop.set()
        server = mock.Mock()
        with mock.patch.object(socket, "create_connection", side_effect=OSError), \
             mock.patch.object(socket, "socket", return_value=server), \
             mock.patch.object(threading, "Event", return_value=stop):
            # Thread itself uses Event internally, so construct a synchronous
            # test double that executes the real listener target.
            with mock.patch.object(threading, "Thread") as thread_type:
                thread_type.side_effect = lambda **kw: mock.Mock(
                    start=kw["target"], is_alive=mock.Mock(return_value=False))
                try:
                    self.assertTrue(sfondo.istanza_unica(lambda: None))
                    server.accept.assert_not_called()
                finally:
                    self.assertTrue(sfondo.chiudi_istanza())


    def test_listener_timeout_durante_ricezione(self):
        """Exercise a timeout inside the connection context, then shut down."""
        from unittest import mock
        from core import sfondo

        conn = mock.MagicMock()
        conn.recv.side_effect = socket.timeout()
        server = mock.Mock()
        server.accept.side_effect = [(conn, None), OSError("test shutdown")]
        with mock.patch.object(socket, "create_connection", side_effect=OSError), \
             mock.patch.object(socket, "socket", return_value=server):
            try:
                self.assertTrue(sfondo.istanza_unica(lambda: None))
                thread = sfondo._thread_server
                thread.join(timeout=3)
                self.assertFalse(thread.is_alive())
                conn.recv.assert_called_once_with(64)
                conn.__exit__.assert_called_once()
                self.assertEqual(server.accept.call_count, 2)
            finally:
                self.assertTrue(sfondo.chiudi_istanza())


class ProveBackupContemporanei(unittest.TestCase):
    def test_nomi_diversi_nello_stesso_secondo(self):
        sys.path.insert(0, str(RADICE))
        from unittest.mock import patch
        from core import backup
        with tempfile.TemporaryDirectory() as tmp:
            dati = Path(tmp) / "dati"
            (dati).mkdir()
            (dati / "visti.json").write_text("{}")
            dest = Path(tmp) / "Backup"
            dest.mkdir()
            esistente = dest / time.strftime("%Y-%m-%d %H.%M.%S")
            (esistente / "MyCinema").mkdir(parents=True)
            with patch.object(backup, "destinazione", return_value=str(dest)), \
                 patch.object(backup.android, "cartella_dati", return_value=str(dati)), \
                 patch.object(backup, "cartella_jellyfin", return_value=None), \
                 patch.object(backup.impostazioni, "imposta"), \
                 patch.object(backup.dt, "datetime") as orologio:
                orologio.now.return_value.strftime.return_value = esistente.name
                cart = backup.fai(log=lambda *_: None)
            self.assertNotEqual(Path(cart).name, esistente.name)
            self.assertTrue((Path(cart) / "MyCinema" / "visti.json").is_file())
            self.assertFalse(any("(in corso" in d for d in os.listdir(dest)))


if __name__ == "__main__":
    unittest.main()
