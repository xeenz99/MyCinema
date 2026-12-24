"""Actions of the pages, from the request to the effect on disk: subtitles, file check, Collection folders, file names."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import (catalogo, controllo_file, impostazioni, media, raccolta, sincronia_sub, sottotitoli, streaming, ui_web_pagine)
from prove.prove_difetti_beta27 import Base  # noqa: E402


class Azioni(Base):
    def setUp(self):
        super().setUp()
        self.lib = self.radice / "libreria"
        self.applica(patch.object(ui_web_pagine, "cartella_media", return_value=str(self.lib)))
        self.scelta = self.applica(patch.object(ui_web_pagine, "scegli_cartella", return_value=""))
        self.log = []
        # Jobs run in place: what the person reads at the end is the returned text.
        self.applica(patch.object(self.pagine, "_job", side_effect=lambda chiave, titolo, fn, poi=None: {"ok": True, "testo": fn(lambda t, p=None: self.log.append(t))}))

    def file(self, rel, contenuto=b"x"):
        p = self.lib / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(contenuto)
        return str(p)


class ProveControllo(Azioni):
    def setUp(self):
        super().setUp()
        self.film = self.file("Film/Dune (2021).mkv")
        self.ep = self.file("Serie TV/Dark/Stagione 01/Dark - S01E01.mkv")
        self.applica(patch.object(controllo_file, "leggi", side_effect=lambda p: {"video": {}, "audio": [{"codec": "dts" if "Dune" in p else "aac", "lingua": "eng"}], "sottotitoli": []}))
        self.applica(patch.object(streaming, "aggiorna_librerie"))
        self.applica(patch.object(media, "scheda_serie", return_value={"stato_it": "x", "id": 7}))

    def problemi(self):
        return {Path(x["percorso"]).name: {p["tipo"] for p in x["problemi"]} for x in self.pagine.controllo}

    def test_dal_controllo_alla_riparazione(self):
        self.assertEqual(self.pagine.a_controlla({})["testo"], "Controllati 2 file: 2 da sistemare.")
        self.assertIn("tv_audio", self.problemi()["Dune (2021).mkv"])
        with patch.object(controllo_file, "sistema_audio", side_effect=[self.film, RuntimeError("disco pieno")]) as sistema:
            r = self.pagine.a_sistema_audio({"percorsi": [self.film, self.ep, "C:/altro.mkv"]})
        self.assertEqual(sistema.call_count, 2)   # a path never checked is refused
        self.assertIn("Audio sistemato in 1 file. Non riusciti: 1", r["testo"])

    def test_sottotitoli_mancanti(self):
        with patch.object(sottotitoli, "configurato", return_value=False):
            self.assertTrue(self.pagine.a_sottotitoli({})["account"])
        self.pagine.a_controlla({})

        def scarica(percorso, **dove):
            chiesti.append(dove)
            if "Dune" in percorso:
                return None, False
            (Path(percorso).with_suffix(".it.srt")).write_text("x")
            return "x", True
        chiesti = []
        with patch.object(sottotitoli, "configurato", return_value=True), patch.object(sottotitoli, "scarica_migliore", side_effect=scarica):
            r = self.pagine.a_sottotitoli({"percorsi": [self.film, self.ep]})
        self.assertEqual(r["testo"], "Sottotitoli italiani scaricati: 1. Non trovati: 1.")
        self.assertEqual(chiesti, [{"titolo": "Dune", "anno": chiesti[0]["anno"]}, {"serie": "Dark", "stagione": 1, "episodio": 1, "tmdb_id": 7}])
        self.assertNotIn("no_sub_ita", self.problemi()["Dark - S01E01.mkv"])
        with patch.object(sottotitoli, "configurato", return_value=True), patch.object(sottotitoli, "scarica_migliore", side_effect=RuntimeError("hai finito i download")) as s:
            self.assertIn("hai finito i download", self.pagine.a_sottotitoli({"percorsi": [self.film, self.ep]})["testo"])
            self.assertEqual(s.call_count, 1)   # the daily limit is over: do not insist

    def test_riallinea_solo_dopo_conferma(self):
        with patch.object(controllo_file, "_strumento", return_value=None):
            self.assertIn("Jellyfin", self.pagine.a_sincronizza_sub({})["errore"])
        with patch.object(controllo_file, "_strumento", return_value="ffmpeg"), patch.object(sincronia_sub, "sincronizza", side_effect=["spostato di +1 s", "già in sincrono", RuntimeError, "non sono sicuro"]) as s:
            self.assertIn("Non ci sono", self.pagine.a_sincronizza_sub({})["errore"])
            for n in range(1, 5):
                self.file(f"Serie TV/Dark/Stagione 01/Dark - S01E{n:02d}.mkv"), self.file(f"Serie TV/Dark/Stagione 01/Dark - S01E{n:02d}.it.srt")
            self.file("Serie TV/Dark/Stagione 01/Dark - S01E01.en.srt")
            self.assertIn("4 sottotitoli", self.pagine.a_sincronizza_sub({})["conferma"])
            s.assert_not_called()
            self.assertEqual(self.pagine.a_sincronizza_sub({"confermato": True})["testo"], "Sottotitoli: 1 riallineati, 1 già giusti, 2 lasciati com'erano.")

    def test_account_sottotitoli_tiene_la_password_salvata(self):
        self.applica(patch.object(sottotitoli, "_dpapi", side_effect=lambda d, cifra=True: d))
        with patch.object(sottotitoli, "accedi") as accedi:
            self.pagine.a_account_sottotitoli({"chiave": "k", "utente": "u", "password": "p"})
            self.assertEqual(self.pagine.a_account_sottotitoli({"chiave": "k2", "utente": "u", "password": ""}), {"ok": True})
            self.assertEqual((sottotitoli._password(), impostazioni.carica()["os_chiave"]), ("p", "k2"))
            accedi.side_effect = RuntimeError("non validi")
            self.assertEqual(self.pagine.a_account_sottotitoli({"chiave": "k", "utente": "u"}), {"ok": False, "errore": "non validi"})


class ProveCartelleRaccolta(Azioni):
    def test_origini_e_destinazione_non_si_accavallano(self):
        arrivi, nuova = self.radice / "arrivi", self.radice / "disco2" / "film"
        arrivi.mkdir()
        self.assertEqual(self.pagine.a_raccolta_aggiungi({}), {"ok": False})   # window closed without a choice
        self.assertFalse(self.pagine.a_raccolta_aggiungi({"percorso": str(self.lib)})["ok"])
        self.scelta.return_value = str(arrivi)
        self.assertTrue(self.pagine.a_raccolta_aggiungi({})["ok"])
        self.assertEqual([c["percorso"] for c in raccolta.cartelle()], [str(arrivi)])
        r = self.pagine.a_raccolta_destinazione({"percorso": str(arrivi)})
        self.assertFalse(r["ok"])
        self.assertIn(str(arrivi), r["errore"])
        self.assertEqual(self.pagine.a_raccolta_destinazione({"percorso": str(nuova)}), {"ok": True, "chiede_libreria": True})
        self.assertTrue(nuova.is_dir())
        self.assertEqual(self.pagine.a_raccolta_destinazione({"percorso": str(self.lib)}), {"ok": True, "chiede_libreria": False})
        self.pagine.a_raccolta_destinazione({"percorso": str(nuova)})
        with patch.object(streaming, "token_attivo", return_value="T"), patch.object(streaming, "in_esecuzione", return_value={}):
            self.assertTrue(self.pagine.a_raccolta_libreria_segue({})["ok"])
        self.assertEqual(impostazioni.carica()["cartella_media"], str(nuova))
        with patch.object(streaming, "token_attivo", return_value="T"), patch.object(streaming, "in_esecuzione", return_value={"x": 1}), \
             patch.object(streaming, "aggiungi_percorso_librerie", side_effect=RuntimeError("negato")):
            self.assertIn("Jellyfin no: negato", self.pagine.a_raccolta_libreria_segue({})["avviso"])
        self.assertTrue(self.pagine.a_raccolta_destinazione_predefinita({})["ok"])
        self.assertFalse(raccolta.destinazione_scelta())
        self.assertFalse(self.pagine.a_raccolta_libreria_segue({})["ok"])
        self.pagine.a_raccolta_modo({"percorso": str(arrivi), "modo": "copia"})
        self.assertEqual(raccolta.cartelle()[0]["modo"], "copia")
        self.pagine.a_raccolta_togli({"percorso": str(arrivi)})
        self.assertEqual(raccolta.cartelle(), [])


class ProveNomiDelPc(Azioni):
    def test_anteprima_scelte_riordino_e_annulla(self):
        a, b = self.file("dark.s01e01.mkv", b"a"), self.file("dark.s01e02.mkv", b"b")
        voci = [{"rel": f"dark.s01e0{n}.mkv", "originale": f"dark.s01e0{n}.mkv", "serie": "dark", "stato": media.CONTROLLARE, "motivo": ""} for n in (1, 2)]
        self.applica(patch.object(self.pagine.lavori, "risultato", return_value=voci))
        self.pagine._salva_scelte({"spunte": {"dark.s01e01.mkv": True}, "nomi": {"dark": "Dark"}})
        cor = catalogo.correzioni()
        self.assertEqual((cor["conferma"], cor["escludi"], cor["serie"]["dark"]), ({"dark.s01e01.mkv"}, {"dark.s01e02.mkv"}, "Dark"))
        mappa = {"dark.s01e01.mkv": "Serie TV/Dark/Stagione 01/Dark - S01E01.mkv", "dark.s01e02.mkv": "dark.s01e02.mkv"}
        with patch.object(media, "mappa_sicura", return_value=mappa):
            self.assertIn("1 file", self.pagine.a_anteprima_riordina({"spunte": {"dark.s01e01.mkv": True}})["conferma"])
            self.assertTrue(os.path.exists(a))
            self.assertTrue(self.pagine.a_anteprima_riordina({"spunte": {"dark.s01e01.mkv": True}, "confermato": True})["ok"])
        nuovo = self.lib / mappa["dark.s01e01.mkv"]
        self.assertEqual((nuovo.read_bytes(), os.path.exists(a), os.path.exists(b)), (b"a", False, True))
        self.assertTrue(self.pagine.a_anteprima_annulla_pc({})["ok"])
        self.assertEqual((Path(a).read_bytes(), nuovo.exists()), (b"a", False))


if __name__ == "__main__":
    unittest.main()
