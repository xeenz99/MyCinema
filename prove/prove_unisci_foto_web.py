"""Regressioni del rapporto cumulativo grafico a 390 e 412 pixel."""

import json
import tempfile
import unittest
from pathlib import Path

from prove.unisci_foto_web import unisci


class ProveUnioneFotoWeb(unittest.TestCase):
    def setUp(self):
        temporanea = self.enterContext(tempfile.TemporaryDirectory())
        self.cartella = Path(temporanea)
        self.nomi_mobile = [f"{n:02d}_pagina" for n in range(1, 30)]
        nomi = self.nomi_mobile + [f"extra_{n}" for n in range(12)]
        for nome in nomi + ["player_a", "player_b"]:
            (self.cartella / f"{nome}.png").write_bytes(b"fixture")
        self.scrivi("schermate", {
            "errori_js": dict.fromkeys(nomi, []),
            "player_screenshot": {
                "a": {"file": "player_a.png"}, "b": {"file": "player_b.png"},
            },
            "prova_js_generi": True,
            "tema_jellyfin_impostazioni": True,
            "impostazioni_chiavi_nel_blocco": True,
            "finestra_vera": dict.fromkeys(
                ("aperta", "barra_integrata", "si_trascina", "si_ingrandisce", "si_chiude"), True),
        })
        self.scrivi("390", self.misure(390))
        self.scrivi("412", self.misure(412))

    def misure(self, larghezza):
        return {
            "responsive_player_390": True,
            "responsive_mutazione_raccolta": "rilevata",
            "responsive_mobile": {f"{nome}@{larghezza}": {"viewport": {"larghezza": larghezza}}
                                  for nome in self.nomi_mobile},
        }

    def scrivi(self, parte, dati):
        (self.cartella / f"risposte-{parte}.json").write_text(json.dumps(dati), encoding="utf-8")

    def test_rapporto_completo_include_entrambi_i_viewport(self):
        unisci(self.cartella, completa=True)
        rapporto = json.loads((self.cartella / "risposte.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rapporto["responsive_mobile"]), 58)
        self.assertEqual(len(rapporto["errori_js"]), 41)
        self.assertEqual(len(rapporto["player_screenshot"]), 2)

    def test_manca_la_parte_412_blocca_il_rapporto_completo(self):
        (self.cartella / "risposte-412.json").unlink()
        with self.assertRaises(FileNotFoundError):
            unisci(self.cartella, completa=True)

    def test_misurazione_incompleta_blocca_il_rapporto(self):
        dati = self.misure(412)
        dati["responsive_mobile"].pop(f"{self.nomi_mobile[-1]}@412")
        self.scrivi("412", dati)
        with self.assertRaisesRegex(ValueError, "Misure responsive incomplete"):
            unisci(self.cartella, completa=True)


if __name__ == "__main__":
    unittest.main()
