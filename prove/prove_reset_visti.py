"""Reset manuali e nuove visioni: registri temporanei."""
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

    def test_rivisto_dopo_un_non_visto(self):
        """Marked as unseen by mistake, then watched again on the TV: it must become watched, whoever says it."""
        for data in ("2026-12-18T21:00:00+01:00", "telefono", "manuale"):
            self.reset(2)
            self.assertEqual(visti.episodi_visti(visti.carica(), self.nome), set())
            visti.segna(self.nome, 1, 2, data=data)
            d = visti.carica()
            self.assertEqual((visti.episodi_visti(d, self.nome), d["tolti"][self.k], d["tolti_quando"][self.k]), ({(1, 2)}, [], {}))

    def test_grafia_ambigua_non_associa_due_gruppi(self):
        a = {"principale": "Serie A", "nomi": ["Serie A", "Alias comune"]}
        b = {"principale": "Serie B", "nomi": ["Serie B", "Alias.comune"]}
        indice = {n: g for g in (a, b) for n in g["nomi"]}
        self.assertEqual(visti._nomi_verificati("ALIAS COMUNE", indice),
                         ("ALIAS COMUNE", ("ALIAS COMUNE",)))
        self.assertEqual(visti._nomi_verificati("Alias comune", indice),
                         ("Serie A", a["nomi"]))

    def test_riprese_obsolete_nascoste_anche_su_alias_senza_mutare_reset(self):
        gruppo = {"principale": self.nome, "nomi": [self.nome, "Alias verificato"]}
        indice = {n: gruppo for n in gruppo["nomi"]}
        with patch("core.identificazioni.indice_gruppi_serie", return_value=indice):
            self.reset(1)
            self.reset(2)
            d = visti.carica()
            d["tolti_quando"][self.k].pop("1x2")  # reset legacy senza orario
            vecchia = dict(self.voce(1, "2026-12-17T11:59:59Z"), serie="Alias verificato", posizione_s=30)
            uguale = dict(vecchia, ultima_visione="2026-12-17T12:00:00Z")
            incerta = dict(vecchia, ultima_visione=None)
            legacy = dict(vecchia, episodio=2, ultima_visione="2026-12-17T13:00:00Z")
            nuova = dict(vecchia, ultima_visione="2026-12-17T13:00:00Z")
            altro = dict(vecchia, episodio=3)
            attivita = {"continua": [vecchia, uguale, incerta, legacy, nuova, altro]}
            self.assertEqual(visti.voci_continua(attivita, d), [nuova, altro])
            self.assertEqual(d["tolti"][self.k], ["1x1", "1x2"])
            self.assertEqual(len(attivita["continua"]), 6)

    def test_marcatura_stagione_conserva_storico_e_reset_altri_episodi(self):
        self.reset(3)
        visti.segna("Altra serie", 1, 9)
        visti.segna_film("Film finto", data="2026-12-17")
        with patch.object(visti, "salva", wraps=visti.salva) as salva:
            visti.segna_episodi(self.nome, 1, [1, 2])
            salva.assert_called_once()
        d = visti.carica()
        self.assertEqual(visti.episodi_visti(d, self.nome), {(1, 1), (1, 2)})
        self.assertEqual(visti.episodi_visti(d, "Altra serie"), {(1, 9)})
        self.assertEqual(d["tolti"][self.k], ["1x3"])
        self.assertEqual(d["film"][catalogo.chiave("Film finto")]["data"], "2026-12-17")

if __name__ == "__main__":
    unittest.main()
