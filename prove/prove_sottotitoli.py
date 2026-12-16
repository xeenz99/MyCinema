"""Prove locali del client sottotitoli: rete sempre simulata."""
import os
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from core import sottotitoli as sub


class ProveSottotitoli(unittest.TestCase):
    def setUp(self):
        sub._token.update(valore=None, base=sub.API)

    def test_account_salvato_senza_dpapi_e_configurazione(self):
        with patch.object(sub, "_dpapi", side_effect=OSError("non Windows")), \
             patch.object(sub.impostazioni, "imposta") as imposta:
            sub.salva_account(" KEY ", " user ", " pass ")
        self.assertEqual([c.args for c in imposta.call_args_list],
                         [("os_chiave", "KEY"), ("os_utente", "user"), ("os_password", " pass ")])
        with patch.object(sub.impostazioni, "carica", return_value={
            "os_chiave": "k", "os_utente": "u", "os_password": "p"}):
            self.assertTrue(sub.configurato())

    def test_account_incompleto_non_configurato(self):
        with patch.object(sub.impostazioni, "carica", return_value={"os_chiave": "k"}):
            self.assertFalse(sub.configurato())

    def test_impronta_file_piccolo_e_file_valido(self):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "video.bin")
            open(p, "wb").close()
            self.assertIsNone(sub.impronta(p))
            with open(p, "wb") as f:
                f.write(bytes(range(256)) * 512)
            impronta = sub.impronta(p)
            self.assertRegex(impronta, r"^[0-9a-f]{16}$")

    def test_cerca_usa_impronta_e_ordina_i_risultati(self):
        risposta = {"data": [
            {"attributes": {"moviehash_match": False, "download_count": 900, "files": [{"file_id": 1}]}},
            {"attributes": {"moviehash_match": True, "download_count": 2, "files": [{"file_id": 2}]}},
            {"attributes": {"moviehash_match": False, "machine_translated": True,
                            "download_count": 9999, "files": [{"file_id": 3}]}}
        ]}
        with patch.object(sub, "impronta", return_value="abc123"), \
             patch.object(sub, "_chiama", return_value=risposta) as chiama:
            risultati = sub.cerca("film.mkv", titolo="Film", anno=2024)
        self.assertEqual([x["file_id"] for x in risultati], [2, 1, 3])
        self.assertIn("moviehash=abc123", chiama.call_args.args[1])
        self.assertIn("languages=it", chiama.call_args.args[1])

    def test_cerca_episodio_senza_file_hash(self):
        with patch.object(sub, "impronta", return_value=None), \
             patch.object(sub, "_chiama", return_value={"data": []}) as chiama:
            self.assertEqual(sub.cerca("mancante.mkv", serie="Serie", stagione=2, episodio=4), [])
        self.assertIn("season_number=2", chiama.call_args.args[1])
        self.assertIn("episode_number=4", chiama.call_args.args[1])

    def test_scarica_scrive_nome_lingua_e_decodifica_cp1252(self):
        risposta = MagicMock()
        risposta.__enter__.return_value.read.return_value = b"caf\xe9"
        with tempfile.TemporaryDirectory() as td:
            video = os.path.join(td, "Film.mkv")
            with open(video, "wb") as f:
                f.write(b"x")
            with patch.object(sub, "accedi", return_value="token"), \
                 patch.object(sub, "_chiama", return_value={"link": "https://example.invalid/sub.srt"}), \
                 patch.object(sub.urllib.request, "urlopen", return_value=risposta):
                destinazione = sub.scarica(video, 42)
            self.assertEqual(destinazione, os.path.join(td, "Film.it.srt"))
            with open(destinazione, encoding="utf-8") as f:
                self.assertEqual(f.read(), "café")

    def test_scarica_gestisce_file_vuoto_e_byte_malformati(self):
        risposta = MagicMock()
        risposta.__enter__.return_value.read.return_value = b""
        with tempfile.TemporaryDirectory() as td:
            video = os.path.join(td, "Vuoto.mkv")
            with open(video, "wb") as f:
                f.write(b"x")
            with patch.object(sub, "accedi", return_value="token"), \
                 patch.object(sub, "_chiama", return_value={"link": "https://example.invalid/vuoto"}), \
                 patch.object(sub.urllib.request, "urlopen", return_value=risposta):
                destinazione = sub.scarica(video, 1)
            self.assertTrue(os.path.isfile(destinazione))
            self.assertEqual(os.path.getsize(destinazione), 0)

        risposta.__enter__.return_value.read.return_value = b"\xff\xfe\xfa"
        with tempfile.TemporaryDirectory() as td:
            video = os.path.join(td, "Rotto.mkv")
            with open(video, "wb") as f:
                f.write(b"x")
            with patch.object(sub, "accedi", return_value="token"), \
                 patch.object(sub, "_chiama", return_value={"link": "https://example.invalid/rotto"}), \
                 patch.object(sub.urllib.request, "urlopen", return_value=risposta):
                destinazione = sub.scarica(video, 2)
            with open(destinazione, encoding="utf-8") as f:
                self.assertEqual(f.read(), "ÿþú")

    def test_scarica_senza_link_segnala_errore(self):
        with patch.object(sub, "accedi", return_value="token"), \
             patch.object(sub, "_chiama", return_value={}):
            with self.assertRaisesRegex(RuntimeError, "non ha dato il file"):
                sub.scarica("film.mkv", 1)

    def test_scarica_migliore_nessun_risultato_e_migliore_uguale(self):
        with patch.object(sub, "cerca", return_value=[]):
            self.assertEqual(sub.scarica_migliore("film.mkv"), (None, False))
        with patch.object(sub, "cerca", return_value=[{"file_id": 7, "uguale": True}]), \
             patch.object(sub, "scarica", return_value="film.it.srt") as scarica:
            self.assertEqual(sub.scarica_migliore("film.mkv"), ("film.it.srt", True))
            scarica.assert_called_once_with("film.mkv", 7)


if __name__ == "__main__":
    unittest.main()
