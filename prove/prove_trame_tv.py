"""Trame corte per la TV: solo quelle lunghe, con l'originale al sicuro e senza coprire modifiche più recenti."""
import copy
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import impostazioni, streaming, trame_tv  # noqa: E402

LUNGA = "Prima frase abbastanza lunga da riempire un po' di spazio sulla scheda. " * 8


class Jellyfin:
    """Risponde come l'API: l'elenco è ridotto, la scheda è completa e il POST la sostituisce tutta."""

    def __init__(self, trame):
        self.schede = {f"e{i}": {"Id": f"e{i}", "Type": "Episode", "Name": f"Episodio {i}", "Overview": t, "IndexNumber": i,
                                 "ProviderIds": {"Tvdb": str(i)}, "LockedFields": [], "UserData": {"Played": True}}
                       for i, t in enumerate(trame)}
        self.scritture, self.prima_di_leggere, self.errore = [], None, None

    def __call__(self, metodo, percorso, corpo=None, token=None, timeout=30):
        url = urlsplit(percorso)
        if metodo == "POST":
            if self.errore:
                raise RuntimeError(self.errore)
            ident = url.path.rsplit("/", 1)[1]
            self.scritture.append(ident)
            self.schede[ident] = copy.deepcopy(corpo)
            return None
        if url.path == "/Users/u/Items":
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            assert q["IncludeItemTypes"] == "Episode"
            da, quanti = int(q["StartIndex"]), int(q["Limit"])
            tutte = [{"Id": s["Id"], "Overview": s.get("Overview")} for s in self.schede.values()]
            return {"Items": tutte[da:da + quanti], "TotalRecordCount": len(tutte)}
        ident = url.path.rsplit("/", 1)[1]
        if self.prima_di_leggere:
            self.prima_di_leggere(self.schede[ident])
        return copy.deepcopy(self.schede[ident])


class ProveTrameTv(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for p in (patch.dict(os.environ, {"LOCALAPPDATA": tmp.name}), patch.object(trame_tv, "PAGINA", 2),
                  patch.object(streaming, "token_disponibile", return_value="t"),
                  patch.object(streaming, "_id_utente", return_value="u")):
            p.start()
            self.addCleanup(p.stop)
        impostazioni._cache.update({"firma": None, "dati": None})
        self.addCleanup(impostazioni._cache.update, {"firma": None, "dati": None})

    def _server(self, *trame):
        server = Jellyfin(trame)
        p = patch.object(streaming, "_richiesta", side_effect=server)
        p.start()
        self.addCleanup(p.stop)
        return server

    def test_taglio_a_fine_frase_o_a_fine_parola(self):
        self.assertEqual(trame_tv.accorcia("Breve.", 200), "Breve.")
        self.assertEqual(trame_tv.accorcia("A" * 90 + ". " + "B" * 90 + "! " + "C" * 90, 200), "A" * 90 + ". " + "B" * 90 + "!")
        for testo in ("Il Dr. " + "parola " * 60, "parola " * 60, "x" * 500):
            corta = trame_tv.accorcia(testo, 200)
            self.assertTrue(100 < len(corta) <= 201 and corta.endswith("…"), corta)

    def test_spento_non_contatta_jellyfin(self):
        server = self._server(LUNGA)
        for valore in (0, "300", True, 250):
            impostazioni.imposta("trame_tv", valore)
            self.assertEqual(trame_tv.sistema(), 0)
        streaming._richiesta.assert_not_called()
        self.assertEqual(server.scritture, [])

    def test_solo_le_lunghe_una_volta_e_il_resto_della_scheda_intatto(self):
        server = self._server("Breve.", LUNGA, None, LUNGA + "Altro.", "")
        prima = copy.deepcopy(server.schede)
        impostazioni.imposta("trame_tv", 300)
        self.assertEqual(trame_tv.sistema(), 2)
        self.assertEqual(server.scritture, ["e1", "e3"])
        for k, s in server.schede.items():
            self.assertEqual({**s, "Overview": 0}, {**prima[k], "Overview": 0})
        self.assertLessEqual(len(server.schede["e1"]["Overview"]), 300)
        self.assertEqual(trame_tv.sistema(), 0)   # secondo giro: niente da fare

        impostazioni.imposta("trame_tv", 400)     # più lunga: riparte dall'originale, non da quella corta
        self.assertEqual(trame_tv.sistema(), 2)
        self.assertGreater(len(server.schede["e1"]["Overview"]), 300)

        impostazioni.imposta("trame_tv", 0)       # spento: tornano intere
        self.assertEqual(trame_tv.sistema(), 2)
        self.assertEqual({k: s["Overview"] for k, s in server.schede.items()}, {k: s["Overview"] for k, s in prima.items()})
        self.assertEqual(trame_tv._leggi(), {})

    def test_una_trama_cambiata_da_altri_non_torna_vecchia(self):
        server = self._server(LUNGA, LUNGA)
        impostazioni.imposta("trame_tv", 200)
        trame_tv.sistema()
        server.schede["e0"]["Overview"] = "Scritta da te."
        impostazioni.imposta("trame_tv", 0)
        self.assertEqual(trame_tv.sistema(), 1)
        self.assertEqual(server.schede["e0"]["Overview"], "Scritta da te.")

    def test_modifica_arrivata_mentre_lavoro_e_campo_bloccato(self):
        server = self._server(LUNGA)
        impostazioni.imposta("trame_tv", 200)
        server.prima_di_leggere = lambda s: s.update(Overview="Appena cambiata.")
        self.assertEqual(trame_tv.sistema(), 0)
        server.prima_di_leggere = lambda s: s.update(Overview=LUNGA, LockedFields=["Overview"])
        server.schede["e0"]["Overview"] = LUNGA
        self.assertEqual(trame_tv.sistema(), 0)
        self.assertEqual(server.scritture, [])

    def test_errori_e_interruzioni_non_perdono_gli_originali(self):
        server = self._server(*[LUNGA] * 5)
        impostazioni.imposta("trame_tv", 200)
        server.errore = "403"
        self.assertEqual(trame_tv.sistema(), 0)
        self.assertTrue(all(s["Overview"] == LUNGA for s in server.schede.values()))
        server.errore = None
        self.assertEqual(trame_tv.sistema(fermati=lambda: len(server.scritture) >= 2), 2)   # hai iniziato a guardare
        self.assertEqual(trame_tv.sistema(), 3)
        impostazioni.imposta("trame_tv", 0)
        server.errore = "500"
        trame_tv.sistema()
        self.assertTrue(trame_tv._leggi())
        server.errore = None
        trame_tv.sistema()
        self.assertTrue(all(s["Overview"] == LUNGA for s in server.schede.values()))
        fermo = threading.Event()
        fermo.set()
        impostazioni.imposta("trame_tv", 200)
        self.assertEqual(trame_tv.sistema(fermo), 0)

    def test_copia_degli_originali_illeggibile_ferma_tutto(self):
        server = self._server(LUNGA)
        impostazioni.imposta("trame_tv", 200)
        Path(trame_tv._file()).write_text("{rotto", encoding="utf-8")
        with self.assertRaises(ValueError):
            trame_tv.sistema()
        self.assertEqual(server.scritture, [])


if __name__ == "__main__":
    unittest.main()
