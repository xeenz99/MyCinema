"""Regressione della selezione dell’episodio senza un server o libreria reali."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from core import streaming
from core.ui_web import Dati


class ProveRipresaEpisodio(unittest.TestCase):
    @staticmethod
    def episodio(n, data, posizione):
        return {"Id": str(n), "Name": f"Episodio {n}", "Type": "Episode",
                "SeriesName": "Serie di prova", "ParentIndexNumber": 1, "IndexNumber": n,
                "RunTimeTicks": 1_800 * 10_000_000,
                "UserData": {"LastPlayedDate": data, "PlaybackPositionTicks": posizione * 10_000_000}}

    def test_scheda_e_voci_riprendono_la_visione_piu_recente_con_posizione_invariata(self):
        vecchio = self.episodio(32, "2026-12-17T17:00:00+02:00", 830)
        recente = self.episodio(33, "2026-12-17T15:40:00.1234567Z", 140)
        prossimo = self.episodio(34, None, 0)
        with (patch.object(streaming, "token_attivo", return_value="prova"),
              patch.object(streaming, "in_esecuzione", return_value=True),
              patch.object(streaming, "_id_utente", return_value="utente"),
              patch.object(streaming.profili, "id_attivo", return_value="principale"),
              patch.object(streaming, "_ripristina_progressi_rinomina", return_value=set()),
              patch.object(streaming, "_stati_visione", return_value=[]),
              patch.object(streaming, "_elementi", side_effect=[[vecchio, recente], [prossimo]]),
              patch.object(streaming, "_non_visti", return_value=[])):
            attivita = streaming.attivita_jellyfin()
        self.assertEqual([(v["episodio"], v["posizione_s"]) for v in attivita["continua"]],
                         [(33, 140), (32, 830)])
        self.assertEqual([v["episodio"] for v in attivita["prossimi"]], [34])
        dati = Dati(None)
        with patch.object(dati, "arc", return_value=SimpleNamespace(attivita=attivita)):
            ripresa = dati._episodio_a_meta({"nome": "Serie di prova"})
        self.assertEqual(ripresa[:2], (1, 33))

    def test_data_assente_o_non_valida_non_toglie_la_ripresa(self):
        eventi = [self.episodio(8, "malformata", 10), self.episodio(9, None, 20)]
        ordinati = sorted(eventi, key=streaming._ultima_riproduzione, reverse=True)
        self.assertEqual(ordinati, eventi)


if __name__ == "__main__":
    unittest.main()
