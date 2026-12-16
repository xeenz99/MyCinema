"""Prove dei sottotitoli con file sintetici e risposte simulate, senza rete."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import sottotitoli


class ProveSottotitoli(unittest.TestCase):
    def test_impronta_blocchi_estremi_e_file_piccoli(self):
        with tempfile.TemporaryDirectory() as cartella:
            file = Path(cartella) / "campione.bin"
            file.write_bytes(bytes(131071))
            self.assertIsNone(sottotitoli.impronta(file))
            # I due blocchi da 64 KiB valgono 1 e 2. Il centro non va contato.
            file.write_bytes(bytes([1]) + bytes(65535) + b"centrale" + bytes([2]) + bytes(65535))
            self.assertEqual(sottotitoli.impronta(file), "000000000002000b")

    @patch.object(sottotitoli, "impronta", return_value="campione")
    @patch.object(sottotitoli, "_chiama")
    def test_serie_italiana_e_ordinamento(self, chiama, impronta):
        def risultato(numero, uguale, automatico, scaricati):
            return {"attributes": {
                "moviehash_match": uguale, "machine_translated": automatico,
                "download_count": scaricati, "files": [{"file_id": numero}],
            }}

        chiama.return_value = {"data": [
            risultato(1, False, False, 500), risultato(2, True, True, 100),
            risultato(3, True, False, 5), risultato(4, True, False, 10),
        ]}
        voci = sottotitoli.cerca("campione", serie="Serie", stagione=0, episodio=2, tmdb_id=42)
        richiesta = parse_qs(urlsplit(chiama.call_args.args[1]).query)
        self.assertEqual(richiesta, {"languages": ["it"], "moviehash": ["campione"],
                                     "parent_tmdb_id": ["42"], "season_number": ["0"],
                                     "episode_number": ["2"]})
        self.assertEqual([voce["file_id"] for voce in voci], [4, 3, 2, 1])

    @patch.object(sottotitoli, "impronta", return_value=None)
    @patch.object(sottotitoli, "_chiama", return_value={"data": []})
    @patch.object(sottotitoli, "scarica")
    def test_film_senza_risultati_non_scarica(self, scarica, chiama, impronta):
        esito = sottotitoli.scarica_migliore("campione", titolo="Caffè & tè", anno=2026)
        self.assertEqual(esito, (None, False))
        scarica.assert_not_called()
        self.assertEqual(parse_qs(urlsplit(chiama.call_args.args[1]).query),
                         {"languages": ["it"], "query": ["Caffè & tè"], "year": ["2026"]})


if __name__ == "__main__":
    unittest.main()
