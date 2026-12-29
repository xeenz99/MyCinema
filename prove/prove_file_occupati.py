"""Antivirus and indexers hold a file for an instant: what is being saved must arrive all the same, and what is there must not look empty."""
import builtins
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import archivio, catalogo, notifiche_recenti, peso, profili, registri, visti  # noqa: E402


class Occupato:
    """The first [volte] attempts on a file whose name contains [nome] are refused, as Windows does."""
    def __init__(self, vera, nome, volte):
        self.vera, self.nome, self.volte = vera, nome, volte

    def __call__(self, *a, **k):
        if any(isinstance(x, (str, os.PathLike)) and self.nome in os.path.basename(x) for x in a[-2:]) and self.volte:
            self.volte -= 1
            raise PermissionError(13, "in use")
        return self.vera(*a, **k)


class FileOccupati(unittest.TestCase):
    def setUp(self):
        self.p = tempfile.TemporaryDirectory()
        self.addCleanup(self.p.cleanup)
        for x in (patch.dict(os.environ, LOCALAPPDATA=self.p.name), patch.object(registri.time, "sleep")):
            x.start()
            self.addCleanup(x.stop)

    def test_un_episodio_segnato_mentre_il_file_e_occupato(self):
        with patch.object(visti, "_registro_indipendente", return_value=None):
            visti.segna("Rotaie", 1, 1)
            with patch("os.replace", Occupato(os.replace, "visti.json", 3)):
                visti.segna("Rotaie", 1, 2)
            with patch("builtins.open", Occupato(builtins.open, "visti.json", 2)):
                self.assertEqual(visti.episodi_visti(visti.carica(), "Rotaie"), {(1, 1), (1, 2)})
            with patch("os.replace", Occupato(os.replace, "visti.json", 99)), self.assertRaises(PermissionError):   # held for good: it is said
                visti.segna("Rotaie", 1, 3)
            self.assertEqual(visti.episodi_visti(visti.carica(), "Rotaie"), {(1, 1), (1, 2)})
            self.assertEqual([x for x in os.listdir(os.path.dirname(visti._file())) if x.startswith(".visti-")], [])

    def test_gli_altri_registri(self):
        dove = os.path.join(self.p.name, "x.json")
        with patch("os.replace", Occupato(os.replace, "x.json", 2)):
            catalogo._scrivi_json_atomico(dove, {"a": 1})
            registri.scrivi(dove, {"a": 2})
        self.assertEqual(json.load(open(dove, encoding="utf-8")), {"a": 2})
        for nome, salva in ((os.path.basename(notifiche_recenti._file()), lambda: notifiche_recenti.registra("t", "x")),
                            (os.path.basename(peso._file()), peso._salva), (os.path.basename(archivio._file()), lambda: archivio.salva({"serie": {}}))):
            occupato = Occupato(os.replace, nome, 2)
            with patch("os.replace", occupato):
                salva()
            self.assertEqual(occupato.volte, 0, nome)


if __name__ == "__main__":
    unittest.main()
