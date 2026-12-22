"""Campanella: archivio delle notifiche per profilo, con file temporanei e senza finestre reali."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import notifiche_recenti as nr


class ProveNotificheRecenti(unittest.TestCase):
    def setUp(self):
        cartella = tempfile.TemporaryDirectory()
        self.addCleanup(cartella.cleanup)
        self.file = os.path.join(cartella.name, "profilo", "notifiche.json")
        self.ora = 1_000_000.0
        for p in (patch.object(nr, "_file", side_effect=lambda: self.file),
                  patch.object(nr.time, "time", side_effect=lambda: self.ora)):
            p.start()
            self.addCleanup(p.stop)

    def test_ordine_limite_destinazione_e_ripetizioni(self):
        self.assertEqual((nr.elenco(), nr.non_lette()), ([], 0))
        self.assertTrue(nr.registra("Nuovi episodi usciti", "A"))
        self.assertFalse(nr.registra("Nuovi episodi usciti", "A"))   # delivery retry
        self.ora += nr.RIPETUTA
        self.assertTrue(nr.registra("Nuovi episodi usciti", "A"))
        self.assertTrue(nr.registra("Titolo libero", "B"))
        self.assertEqual([(v["testo"], v["pagina"]) for v in nr.elenco()], [("B", ""), ("A", "uscite"), ("A", "uscite")])
        for n in range(nr.MASSIMO + 5):
            nr.registra("x", str(n))
        voci = nr.elenco()
        self.assertEqual((len(voci), voci[0]["testo"]), (nr.MASSIMO, str(nr.MASSIMO + 4)))
        self.assertEqual(len({v["id"] for v in voci}), nr.MASSIMO)
        self.assertEqual([v["id"] for v in voci], sorted((v["id"] for v in voci), reverse=True))

    def test_lettura_non_copre_una_notifica_arrivata_dopo(self):
        nr.registra("a", "1")
        vista = nr.elenco()[0]["id"]
        nr.registra("a", "2")
        self.assertEqual(nr.segna_lette(vista), 1)
        self.assertEqual([(v["testo"], v["letta"]) for v in nr.elenco()], [("2", False), ("1", True)])
        for errata in (None, "1", 1.5, True):
            with self.assertRaises(ValueError):
                nr.segna_lette(errata)
        self.assertEqual(nr.non_lette(), 1)

    def test_file_danneggiato_e_errore_non_bloccano_la_notifica(self):
        os.makedirs(os.path.dirname(self.file))
        for contenuto in ("{rotto", "null", json.dumps([{"id": 1}, "x"])):
            Path(self.file).write_text(contenuto, encoding="utf-8")
            self.assertEqual(nr.elenco(), [])
        self.assertTrue(nr.annota("a", "1"))
        with patch.object(nr, "_salva", side_effect=OSError("disco pieno")), self.assertLogs(level="ERROR"):
            self.assertFalse(nr.annota("a", "2"))
        self.assertEqual(len(nr.elenco()), 1)

    def test_profili_separati(self):
        nr.registra("a", "primo profilo")
        self.file = self.file.replace("profilo", "altro")
        self.assertEqual(nr.elenco(), [])

    def test_pagina_remota_senza_percorsi(self):
        from core.ui_web_pagine import Pagine
        nr.registra("Raccolta: da controllare", r"Non riuscito: C:\Users\nome\film.mkv")
        pagine = Pagine(None, SimpleNamespace())
        self.assertIn("C:", pagine.pagina("notifiche", {})["voci"][0]["testo"])
        remota = pagine.pagina("notifiche", {"_remoto": ["1"]})
        self.assertNotIn("Users", repr(remota))
        self.assertTrue(pagine.fai({"azione": "notifiche_lette", "fino": remota["voci"][0]["id"], "_remoto": True})["ok"])
        self.assertFalse(pagine.fai({"azione": "notifiche_lette", "fino": "tutte"})["ok"])
        self.assertEqual(nr.non_lette(), 0)


if __name__ == "__main__":
    unittest.main()
