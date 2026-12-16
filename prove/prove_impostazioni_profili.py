"""Impostazioni personali per profilo: notifiche ntfy e «Da recuperare» separate, senza perdere quelle esistenti."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import impostazioni, profili  # noqa: E402


class ProveImpostazioniProfili(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dati = Path(self.tmp.name) / "MyCinema"
        self.dati.mkdir()
        # installazione esistente: argomento ntfy nel file globale, profilo principale già migrato
        (self.dati / "impostazioni.json").write_text(json.dumps(
            {"ntfy_attivo": True, "ntfy_argomento": "mycinema-vecchio", "cartella_media": "E:\\FILM"}), encoding="utf-8")
        (self.dati / "profili" / "principale").mkdir(parents=True)
        (self.dati / "profili" / "principale" / "preferenze.json").write_text(json.dumps({"auto_cancella": False}))
        # Esponi il percorso solo quando i dati di prova sono completi. Un worker
        # ancora attivo potrebbe altrimenti creare la cartella durante la preparazione.
        ambiente = patch.dict(os.environ, {"LOCALAPPDATA": self.tmp.name})
        ambiente.start()
        self.addCleanup(ambiente.stop)
        impostazioni._cache.update({"firma": None, "dati": None})

    def test_principale_non_perde_l_argomento_ntfy(self):
        imp = impostazioni.carica()
        self.assertEqual((imp["ntfy_argomento"], imp["ntfy_attivo"], imp["auto_cancella"]),
                         ("mycinema-vecchio", True, False))

    def test_ogni_profilo_ha_le_sue_notifiche(self):
        voce = profili.crea("Sara", "id-sara", "sara")
        profili.imposta_attivo(voce["id"])
        imp = impostazioni.carica()
        self.assertNotIn("ntfy_argomento", imp)
        self.assertFalse(imp.get("ntfy_attivo", False))
        self.assertEqual(imp["cartella_media"], "E:\\FILM")            # le impostazioni del PC restano comuni
        impostazioni.imposta("ntfy_argomento", "mycinema-sara")
        impostazioni.imposta("recupera_nuovi", False)
        self.assertEqual(impostazioni.carica()["ntfy_argomento"], "mycinema-sara")
        globale = json.loads((self.dati / "impostazioni.json").read_text(encoding="utf-8"))
        self.assertNotIn("ntfy_argomento", globale)                        # tolto dal file globale…
        pref = json.loads((self.dati / "profili" / "principale" / "preferenze.json").read_text(encoding="utf-8"))
        self.assertEqual(pref["ntfy_argomento"], "mycinema-vecchio")       # …ma passato al principale
        self.assertNotIn("recupera_nuovi", globale)
        profili.imposta_attivo("principale")
        imp = impostazioni.carica()
        self.assertEqual((imp["ntfy_argomento"], imp["recupera_nuovi"]), ("mycinema-vecchio", True))

    def test_principale_salva_nel_proprio_profilo(self):
        impostazioni.imposta("ntfy_argomento", "mycinema-nuovo")
        pref = json.loads((self.dati / "profili" / "principale" / "preferenze.json").read_text(encoding="utf-8"))
        globale = json.loads((self.dati / "impostazioni.json").read_text(encoding="utf-8"))
        self.assertEqual((pref["ntfy_argomento"], pref["auto_cancella"]), ("mycinema-nuovo", False))
        self.assertNotIn("ntfy_argomento", globale)
        self.assertEqual(globale["cartella_media"], "E:\\FILM")

if __name__ == "__main__":
    unittest.main()
