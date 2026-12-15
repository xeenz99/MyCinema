"""Ultime riproduzioni: ogni riga ha la copertina della serie o del film."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import archivio, impostazioni, ui_web_pagine  # noqa: E402


class ProveCopertine(unittest.TestCase):
    def test_copertine(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"LOCALAPPDATA": tmp}), \
             patch("core.android.cartella_dati", return_value=tmp):
            impostazioni._cache.update({"firma": None, "dati": None})
            archivio.salva({"serie": {"lost": {"titolo": "Lost", "immagine": "http://x/lost.jpg"}}, "film": {}, "non_trovati": []})
            serie = [{"nome": "The Office", "info": {"nome": "The Office", "immagine": "http://x/o.jpg"}},
                     {"nome": "The Office (US)", "info": {"nome": "The Office (US)", "immagine": "http://x/us.jpg"}}]
            arc = SimpleNamespace(analisi=serie, film=[("Arrival", 2016, "F:/a.mkv")])
            pag = SimpleNamespace(dati=SimpleNamespace(arc=lambda: arc))
            with patch("core.media.analizza_libreria", SimpleNamespace(film_info={"F:/a.mkv": {"immagine": "http://x/a.jpg"}})):
                righe = ui_web_pagine.Pagine._copertine_cronologia(pag, [
                    {"titolo": "The Office (US) - s02e01 - The Dundies", "tipo": "Episodio"},
                    {"titolo": "Lost - s01e01 - Pilot", "tipo": "Episodio"},
                    {"titolo": "Arrival", "tipo": "Film"},
                    {"titolo": "Sconosciuto", "tipo": "Film"}])
        p = [r["poster"] or "" for r in righe]
        self.assertIn("us.jpg", p[0])
        self.assertIn("lost.jpg", p[1])
        self.assertIn("a.jpg", p[2])
        self.assertEqual(p[3], "")


if __name__ == "__main__":
    unittest.main()
