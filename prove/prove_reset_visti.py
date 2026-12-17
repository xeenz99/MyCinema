"""Reset manuali e nuove visioni: registri temporanei, nessun accesso a Jellyfin."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from core import visti, catalogo

class ProveResetVisti(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        for p in (patch.object(visti, "_file", return_value=str(Path(self.temp.name) / "visti.json")),
                  patch("core.identificazioni.indice_gruppi_serie", return_value={}),
                  patch.object(visti, "nome_serie", side_effect=lambda voce: voce["serie"])):
            p.start()
            self.addCleanup(p.stop)
        self.nome = "Serie finta"
        self.k = catalogo.chiave(self.nome)

    def voce(self, ep, data):
        return {"tipo": "episodio", "serie": self.nome, "stagione": 1, "episodio": ep,
                "ultima_visione": data, "data": "2026-12-17"}

    def reset(self, ep):
        visti.segna(self.nome, 1, ep, False)
        d = visti.carica()
        d["tolti_quando"][self.k]["1x"+str(ep)] = "2026-12-17T12:00:00+00:00"
        visti.salva(d)

    def test_reset_stesso_giorno_vecchio_e_nuovo(self):
        self.reset(1)
        self.reset(2)
        self.assertEqual(visti.unisci_jellyfin({"visti":[self.voce(1,"2026-12-17T11:59:59Z"),
                                                        self.voce(2,"2026-12-17T12:00:00Z")]}),0)
        self.assertEqual(visti.episodi_visti(visti.carica(),self.nome),set())
        self.assertEqual(visti.unisci_jellyfin({"visti":[self.voce(1,"2026-12-17T12:01:00Z")]}),1)
        self.assertEqual(visti.episodi_visti(visti.carica(),self.nome),{(1,1)})
        self.assertEqual(visti.carica()["tolti"][self.k],["1x2"])

    def test_legacy_e_date_incerte_conservati(self):
        d = visti.carica()
        d["tolti"][self.k] = ["1x1"]
        visti.salva(d)
        self.reset(2)
        from datetime import datetime, timezone
        with patch.object(visti, "datetime", wraps=datetime) as orologio:
            orologio.now.return_value = datetime(2026, 12, 17, 14, tzinfo=timezone.utc)
            self.assertEqual(visti.unisci_jellyfin({"visti":[self.voce(1,"2026-12-17T13:00:00Z"),
                                                            self.voce(2,"2026-12-17")]}),0)
        self.assertEqual(visti.episodi_visti(visti.carica(),self.nome),set())

    def test_legacy_si_sblocca_solo_dopo_la_migrazione(self):
        d = visti.carica()
        d["tolti"][self.k] = ["1x1", "1x2"]
        visti.salva(d)
        from datetime import datetime, timezone
        with patch.object(visti, "datetime", wraps=datetime) as orologio:
            orologio.now.return_value = datetime(2026, 12, 17, 14, tzinfo=timezone.utc)
            self.assertEqual(visti.unisci_jellyfin({"visti":[self.voce(1,"2026-12-17T13:59:59Z")]}),0)
        d = visti.carica()
        self.assertEqual(d["tolti_quando"][self.k]["1x1"], "2026-12-17T14:00:00+00:00")
        self.assertEqual(visti.unisci_jellyfin({"visti":[self.voce(1,"2026-12-17T14:01:00Z")]}),1)
        self.assertEqual(visti.episodi_visti(visti.carica(),self.nome),{(1,1)})
        self.assertEqual(visti.carica()["tolti"][self.k],["1x2"])

    def test_grafia_alias_riconosce_reset_del_gruppo(self):
        gruppo = {"principale": self.nome, "nomi": [self.nome, "Alias verificato"]}
        indice = {n: gruppo for n in gruppo["nomi"]}
        with patch("core.identificazioni.indice_gruppi_serie", return_value=indice):
            self.reset(1)
            vecchia = dict(self.voce(1, "2026-12-17T11:00:00Z"),
                           serie="ALIAS.VERIFICATO")
            nuova = dict(vecchia, ultima_visione="2026-12-17T13:00:00Z")
            self.assertEqual(visti.unisci_jellyfin({"visti": [vecchia]}), 0)
            self.assertEqual(visti.episodi_visti(visti.carica(), self.nome), set())
            self.assertEqual(visti.unisci_jellyfin({"visti": [nuova]}), 1)
            self.assertEqual(visti.episodi_visti(visti.carica(), self.nome), {(1, 1)})
            self.assertNotIn("1x1", visti.carica()["tolti"][self.k])

    def test_grafia_ambigua_non_associa_due_gruppi(self):
        a = {"principale": "Serie A", "nomi": ["Serie A", "Alias comune"]}
        b = {"principale": "Serie B", "nomi": ["Serie B", "Alias.comune"]}
        indice = {n: g for g in (a, b) for n in g["nomi"]}
        self.assertEqual(visti._nomi_verificati("ALIAS COMUNE", indice),
                         ("ALIAS COMUNE", ("ALIAS COMUNE",)))
        self.assertEqual(visti._nomi_verificati("Alias comune", indice),
                         ("Serie A", a["nomi"]))

    def test_reset_successivo_e_visto_manuale(self):
        self.reset(1)
        visti.unisci_jellyfin({"visti":[self.voce(1,"2026-12-17T13:00:00Z")]})
        self.reset(1)
        visti.segna(self.nome,1,1,True)
        d = visti.carica()
        self.assertEqual(visti.episodi_visti(d,self.nome),{(1,1)})
        self.assertNotIn("1x1",d["tolti_quando"][self.k])

if __name__ == "__main__":
    unittest.main()
