"""Copy to the phone over the cable: what to keep, when the automatic copy starts, cable and Wi-Fi connection."""
import os
import sys
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import android, sonno, telefono_scelta, telefono_sync, visti  # noqa: E402
from prove.prove_sottotitoli_scaricati import Cartella  # noqa: E402


def ep(n, serie="Dark", fine=".mkv"):
    return f"Serie TV/{serie}/Stagione 01/{serie} - S01E{n:02d}{fine}"


class ProveScelta(Cartella):
    def setUp(self):
        super().setUp()
        for n in (1, 2, 3):
            visti.segna("Dark", 1, n, True)
        visti.segna_film("Thor", True, 2011)

    def test_tiene_i_prossimi_e_i_loro_sottotitoli(self):
        file = [ep(n) for n in range(1, 9)] + [ep(4, fine=".ita.srt"), ep(8, fine=".ita.srt"), "Film/Thor (2011).mkv", "Film/Dune (2021).mkv", "note.txt"]
        tenere, ordine = telefono_scelta.scegli(file, prossimi=2)
        self.assertEqual(tenere, {ep(4), ep(5), ep(4, fine=".ita.srt"), "Film/Dune (2021).mkv", "note.txt"})
        self.assertEqual(ordine, [ep(4), ep(5), "Film/Dune (2021).mkv"])
        self.assertEqual(len(telefono_scelta.scegli(file, prossimi=None)[0] & {ep(n) for n in range(1, 9)}), 5)   # all the unwatched ones

    def test_toglie_solo_il_visto_con_il_successivo_visto(self):
        sul_telefono = [ep(1), ep(1, fine=".ita.srt"), ep(3), ep(4), "Film/Thor (2011).mkv", "Film/Dune (2021).mkv", "Altro/mio video.mp4"]
        self.assertEqual(telefono_scelta.da_togliere(sul_telefono), sorted([ep(1), ep(1, fine=".ita.srt"), "Film/Thor (2011).mkv"]))
        with patch.object(sonno, "titoli_recenti", return_value={"Dark S01E01"}):   # it went on while sleeping
            self.assertEqual(telefono_scelta.da_togliere(sul_telefono), ["Film/Thor (2011).mkv"])


class ProveCopiaAutomatica(Cartella):
    def setUp(self):
        super().setUp()
        self.ora = 1_000_000.0
        self.pc = self.dir / "libreria"
        self.pc.mkdir()
        self.app = SimpleNamespace(_chiusura=threading.Event(), after=lambda ms, f, *a: f(*a), notifica=MagicMock(), guardando=False)
        self.programmati = []
        self.applica(patch.object(telefono_sync.ciclo_vita, "programma", side_effect=lambda a, s, ms, f: self.programmati.append((ms, f))))
        self.applica(patch.object(telefono_sync.ciclo_vita, "avvia_thread", side_effect=lambda a, s, f, **k: f() or True))
        self.applica(patch.object(telefono_sync.time, "time", side_effect=lambda: self.ora))
        self.collegati = self.applica(patch.object(android, "dispositivi", return_value=[{"seriale": "CAVO", "stato": "device"}]))
        self.applica(patch.object(android, "percorso_adb", return_value="adb"))
        self.applica(patch.object(android, "id_stabile", return_value="ID"))
        self.ricollega = self.applica(patch.object(android, "riconnetti", return_value=None))
        self.occupato = self.applica(patch.object(telefono_sync.coordinatore, "occupato", return_value=False))
        self.copia = self.applica(patch.object(telefono_sync.sincronizza, "sincronizza", return_value={}))
        self.t = telefono_sync.SincronizzaTelefono(self.app)
        self.t.pc.set(str(self.pc))
        self.t.auto.set(True)

    def minuti(self, n):
        for _ in range(n):
            self.ora += 60
            in_attesa, self.programmati = self.programmati, []
            for _ms, f in in_attesa:
                f()

    def nuovo(self, nome="a.mkv"):
        (self.pc / nome).write_bytes(nome.encode())

    def test_parte_quando_i_file_hanno_finito_di_arrivare_e_non_si_ripete(self):
        self.nuovo()
        self.minuti(5)
        self.nuovo("b.mkv")   # still arriving: the ten minutes start again
        self.minuti(8)
        self.copia.assert_not_called()
        self.minuti(6)
        self.copia.assert_called_once()
        self.assertEqual(self.copia.call_args.args[:3], ("CAVO", str(self.pc), "/sdcard/Movies/MyCinema"))
        self.assertFalse(self.t.in_corso)
        chiamate = self.collegati.call_count
        self.minuti(60)
        self.assertEqual((self.copia.call_count, self.collegati.call_count), (1, chiamate))   # nothing new: the phone is left alone
        riavviato = telefono_sync.SincronizzaTelefono(self.app)
        riavviato.pc.set(str(self.pc))
        self.assertEqual(riavviato._firma_copiata(), riavviato._firma_attuale())
        self.nuovo("c.mkv")
        self.minuti(15)
        self.assertEqual(self.copia.call_count, 2)

    def test_un_episodio_visto_fa_ripartire_la_copia(self):
        self.nuovo()
        self.minuti(15)
        visti.segna("Dark", 1, 1, True)
        self.minuti(40)
        self.assertEqual(self.copia.call_count, 2)

    def test_aspetta_se_occupato_e_non_insiste_col_wifi(self):
        self.nuovo()
        self.occupato.return_value = True
        self.minuti(20)
        self.copia.assert_not_called()
        self.occupato.return_value = False
        self.collegati.return_value = []
        self.t.wifi = ["192.168.1.5:5555"]
        self.minuti(20)
        self.assertEqual(self.ricollega.call_count, 2)   # every ten minutes at most
        self.t.auto.set(False)
        self.minuti(30)
        self.assertEqual(self.ricollega.call_count, 2)

    def test_errori_e_telefono_pieno(self):
        self.copia.return_value = {"non_ci_stanno": ["a", "b"]}
        self.t.avvia()
        self.assertIn("2 file", self.app.notifica.call_args.args[1])
        self.copia.side_effect = OSError("cavo staccato")
        self.t.avvia()
        self.assertEqual((self.t.righe[-1], self.t.in_corso), ("Errore: cavo staccato", False))
        self.t.pc.set("")
        self.t.avvia()
        self.assertIn("cartella del PC", self.t.righe[-1])
        self.t.pc.set(str(self.pc))
        self.t.tel.set("/data/x")
        self.t.avvia()
        self.assertIn("/sdcard/", self.t.righe[-1])
        self.assertEqual(self.copia.call_count, 2)

    def test_senza_telefono_lo_dice_e_il_cavo_viene_prima(self):
        self.collegati.return_value = [{"seriale": "192.168.1.5:5555", "stato": "device"}, {"seriale": "CAVO", "stato": "device"}, {"seriale": "X", "stato": "unauthorized"}]
        self.assertEqual(self.t._telefono(), "CAVO")
        self.collegati.return_value = []
        self.assertIsNone(self.t._telefono())
        self.assertIn("Nessun telefono", self.t.righe[-1])

    def test_differenze_e_wifi_dal_cavo(self):
        self.nuovo("a.mkv"), self.nuovo("b.mkv")
        with patch.object(telefono_sync.sincronizza, "elenco_remoto", return_value={"b.mkv": 5}), patch.object(telefono_sync.sincronizza, "cerca_altrove", return_value={}):
            self.t.differenze()
        testo = "\n".join(self.t.righe)
        self.assertIn("Sul PC: 2 file · sul telefono: 1 file", testo)
        self.assertIn("Da copiare: 1", testo)
        self.assertIn("  + a.mkv", testo)
        self.copia.assert_not_called()
        with patch.object(android, "attiva_wifi_da_cavo", return_value="10.0.0.7:5555"):
            self.t.attiva_wifi()
            self.t.attiva_wifi()
        self.assertEqual(self.t.wifi, ["10.0.0.7:5555"])
        self.assertEqual(telefono_sync.SincronizzaTelefono(self.app).wifi, ["10.0.0.7:5555"])
        self.collegati.return_value = []
        self.t.attiva_wifi()
        self.assertIn("con il cavo", self.t.righe[-1])


class ProveCollegamento(unittest.TestCase):
    ELENCO = "List of devices attached\nR5CX device usb:1 model:SM_S928B\n192.168.1.5:5555 device model:SM_S928B\nemulator-5554 offline\n\n"

    def risponde(self, **risposte):
        def adb(*args, **_k):
            chiave = args[1].split()[0] if args[0] == "shell" else args[0]
            r = risposte.get(chiave, "")
            return r(args) if callable(r) else r
        p = patch.object(android, "adb", side_effect=adb)
        self.addCleanup(p.stop)
        return p.start()

    def test_stesso_telefono_una_volta_sola(self):
        self.risponde(devices=self.ELENCO, getprop="R5CX\n")
        self.assertEqual([(d["seriale"], d["stato"], d["modello"]) for d in android.dispositivi(unici=True)], [("R5CX", "device", "SM S928B"), ("emulator-5554", "offline", "")])
        self.assertEqual(len(android.dispositivi()), 3)

    def test_wifi_dal_cavo(self):
        attesa = MagicMock(is_set=lambda: False, wait=lambda s: False)
        adb = self.risponde(ip="3: wlan0 inet 192.168.1.5/24", connect="connected to 192.168.1.5:5555")
        self.assertEqual(android.attiva_wifi_da_cavo("R5CX", lambda _m: None, stop=attesa), "192.168.1.5:5555")
        self.assertIn("tcpip", [c.args[0] for c in adb.call_args_list])
        self.risponde(ip="")
        with self.assertRaisesRegex(android.ErroreAndroid, "Wi-Fi"):
            android.attiva_wifi_da_cavo("R5CX", stop=attesa)
        self.risponde(ip="inet 10.0.0.2", connect="failed")
        with self.assertRaisesRegex(android.ErroreAndroid, "non riuscita"):
            android.attiva_wifi_da_cavo("R5CX", stop=attesa)

    def test_ricollega_prima_i_salvati_poi_quelli_in_rete(self):
        provati = []

        def connect(args):
            provati.append(args[1])
            return "connected to x" if args[1] == "192.168.1.9:37123" else "cannot connect"
        self.risponde(connect=connect, mdns="adb-R5CX _adb-tls-connect._tcp 192.168.1.9:37123\n")
        self.assertEqual(android.riconnetti(["192.168.1.5:5555"]), "192.168.1.9:37123")
        self.assertEqual(provati, ["192.168.1.5:5555", "192.168.1.9:37123"])
        self.risponde(connect="failed")
        self.assertIsNone(android.riconnetti(["192.168.1.5:5555"]))
        self.assertEqual(android.parse_df("Filesystem 1K-blocks Used Available\n/data 1000 400 600"), (1024000, 409600, 614400))

    def test_scarica_gli_strumenti_e_si_interrompe(self):
        import io
        import tempfile
        import zipfile
        z = io.BytesIO()
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("platform-tools/" + ("adb.exe" if os.name == "nt" else "adb"), "x")
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {"LOCALAPPDATA": d}), patch.object(android.shutil, "which", return_value=None), \
             patch("urllib.request.urlopen", side_effect=lambda *a, **k: io.BytesIO(z.getvalue())):
            self.assertIsNone(android.percorso_adb())
            stop = threading.Event()
            stop.set()
            with self.assertRaises(InterruptedError):
                android.scarica_adb(lambda _m: None, stop=stop)
            self.assertTrue(android.scarica_adb(lambda _m: None).startswith(d))


if __name__ == "__main__":
    unittest.main()
