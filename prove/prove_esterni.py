"""Subtitles in a separate file next to the video: found, read in every common shape, offered to TV, phone and PC."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import controllo_file, esterni, impostazioni

SRT = "1\r\n00:00:01,000 --> 00:00:02,500\r\n<i>Perché</i>\r\nno?\r\n\r\n2\r\n00:01:02,5 --> 00:01:04,000\r\n<font color=\"red\">Va bene</font> {\\an8}\r\n\r\nrotto\r\n"
ASS = """[Script Info]
Title: x
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:01:00.50,0:01:02.00,Default,,0,0,0,,{\\i1}Ciao{\\i0}, tutto\\Nbene?
Dialogue: 0,0:00:10.00,0:00:11.00,Default,,0,0,0,,Prima
Dialogue: 0,0:00:12.00,0:00:13.00,Default,,0,0,0,,{\\p1}m 0 0 l 5 5{\\p0}
Dialogue: 0,sbagliato,0:00:13.00,Default,,0,0,0,,No
"""


class Esterni(unittest.TestCase):
    def setUp(self):
        c = tempfile.TemporaryDirectory()
        self.addCleanup(c.cleanup)
        self.casa = Path(c.name)
        self.video = self.casa / "Film 1.mkv"

    def file(self, nome, testo=SRT, codifica="utf-8"):
        p = self.casa / nome
        p.write_bytes(testo.encode(codifica))
        return str(p)

    def test_trovati_con_lingua(self):
        for n in ("Film 1.ita.srt", "Film 1.forced.it.ass", "Film 1.en.SDH.srt", "Film 1.jpn.vtt", "Film 1.srt", "Film 1.it.idx", "Film 10.it.srt", "Film 1.it.txt"):
            self.file(n)
        self.assertEqual([(x["n"], Path(x["percorso"]).name, x["lingua"], x["forzati"], x["titolo"]) for x in esterni.elenco(str(self.video))], [
            (0, "Film 1.en.SDH.srt", "en", False, "SDH"), (1, "Film 1.forced.it.ass", "it", True, ""), (2, "Film 1.ita.srt", "it", False, ""),
            (3, "Film 1.jpn.vtt", "ja", False, ""), (4, "Film 1.srt", "", False, "")])
        self.assertNotIn(str(self.casa / "Film 10.it.srt"), [x["percorso"] for x in controllo_file.sottotitoli_esterni(str(self.video))])

    def test_letti_in_ogni_forma(self):
        atteso = "WEBVTT\n\n00:00:01.000 --> 00:00:02.500\n<i>Perché</i>\nno?\n\n00:01:02.500 --> 00:01:04.000\nVa bene\n\n"
        for codifica in ("utf-8", "utf-8-sig", "cp1252", "utf-16"):
            self.assertEqual(esterni.vtt(self.file("a.srt", SRT, codifica)), atteso, codifica)
        self.assertEqual(esterni.vtt(self.file("a.ass", ASS)), "WEBVTT\n\n00:00:10.000 --> 00:00:11.000\nPrima\n\n00:01:00.500 --> 00:01:02.000\nCiao, tutto\nbene?\n\n")
        self.assertEqual(esterni.vtt(self.file("a.vtt", "WEBVTT\n\n01:02.000 --> 01:03.000 line:0\nCorto\n")), "WEBVTT\n\n00:01:02.000 --> 00:01:03.000\nCorto\n\n")
        self.assertEqual(esterni.vtt(self.file("vuoto.srt", "")), "WEBVTT\n\n")
        with patch.object(impostazioni, "carica", lambda: {"sottotitoli_extra": 1}):
            self.assertIn("00:00:01.000 --> 00:00:03.500", esterni.vtt(self.file("a.srt"), con_calma=True))
        with patch.object(esterni, "PESO_MASSIMO", 10), self.assertRaises(ValueError):
            esterni.vtt(self.file("a.srt"))

    def test_quelli_offerti_e_quale_parte_da_solo(self):
        self.file("Film 1.it.srt")
        self.file("Film 1.it.forced.srt")
        ita = {"audio": [{"indice": 1, "lingua": "ita", "codec": "aac"}], "sottotitoli": []}
        jpn = {"audio": [{"indice": 1, "lingua": "jpn", "codec": "aac"}], "sottotitoli": []}
        with patch.object(impostazioni, "carica", lambda: {"sottotitoli_forzati": True}):
            voci = esterni.per_player(str(self.video), ita, {"film": "a b"}, "&t=k")
            self.assertEqual([(v["indice"], v["lingua"], v["forzati"], v["predefinito"], v["url"]) for v in voci],
                             [("e0", "it", True, True, "/api/sottotitolo?film=a+b&n=0&t=k"), ("e1", "it", False, False, "/api/sottotitolo?film=a+b&n=1&t=k")])
            self.assertFalse(any(v["predefinito"] for v in esterni.per_player(str(self.video), jpn, {})))
        with patch.object(impostazioni, "carica", lambda: {"sottotitoli_forzati": False}):
            self.assertFalse(any(v["predefinito"] for v in esterni.per_player(str(self.video), ita, {})))


if __name__ == "__main__":
    unittest.main()
