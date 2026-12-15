"""File appena arrivati che Jellyfin non vede: si rilegge solo la loro libreria, poi tutto."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import streaming  # noqa: E402

NUOVO = "/media/Anime/Death Note/Stagione 01/Death Note - S01E01.mp4"


class ProveArrivo(unittest.TestCase):
    def prova(self, visibili):
        chiamate = []
        esiti = iter(visibili)

        def richiesta(metodo, percorso, *a, **k):
            chiamate.append((metodo, percorso))
            if percorso == "/Library/VirtualFolders":
                return [{"Name": "Film", "ItemId": "f", "Locations": ["/media/Film"]},
                        {"Name": "Anime", "ItemId": "a", "Locations": ["/media/Anime"]}]
            return None
        with patch.object(streaming, "_visibili", side_effect=lambda n: next(esiti)), \
             patch.object(streaming, "_token", return_value="t"), \
             patch.object(streaming, "_richiesta", side_effect=richiesta), \
             patch.object(streaming, "_aggiorna_ora") as tutto:
            ok = streaming.controlla_arrivo([NUOVO], attese=(0, 0), log=lambda *_: None)
        return ok, [p for m, p in chiamate if m == "POST"], tutto.call_count

    def test_li_vede_subito(self):
        self.assertEqual(self.prova([True]), (True, [], 0))

    def test_rilegge_solo_la_sua_libreria(self):
        ok, post, tutto = self.prova([False, True])
        self.assertTrue(ok)
        self.assertEqual(len(post), 1)
        self.assertTrue(post[0].startswith("/Items/a/Refresh?Recursive=true"))
        self.assertEqual(tutto, 0)

    def test_poi_tutta_la_libreria(self):
        ok, post, tutto = self.prova([False, False, False])
        self.assertFalse(ok)
        self.assertEqual(tutto, 1)


if __name__ == "__main__":
    unittest.main()
