"""Prove del registro profili e della separazione dalle credenziali."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import profili


class ProveProfili(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.patch = patch("core.android.cartella_dati", return_value=self.temp.name)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.temp.cleanup()

    def test_primo_avvio_espone_un_profilo_legacy_senza_scrivere_file(self):
        dati = profili.carica()
        self.assertEqual(dati["attivo"], "principale")
        self.assertEqual(len(dati["profili"]), 1)
        self.assertFalse(Path(self.temp.name, "profili.json").exists())

    def test_crea_e_seleziona_due_account_jellyfin_distinti(self):
        primo = profili.crea("Profilo A", "jf-id-a", "utente-a")
        secondo = profili.crea("Profilo B", "jf-id-b", "utente-b")
        profili.imposta_attivo(primo["id"])
        self.assertEqual(profili.attivo()["jellyfin_id"], "jf-id-a")
        profili.imposta_attivo(secondo["id"])
        self.assertEqual(profili.attivo()["jellyfin_utente"], "utente-b")
        testo = Path(self.temp.name, "profili.json").read_text(encoding="utf-8")
        self.assertNotIn("password", testo.lower())
        self.assertNotIn("token", testo.lower())

    def test_contesto_cambia_anche_tornando_al_profilo_iniziale(self):
        iniziale = profili.contesto_attivo()
        secondo = profili.crea("Profilo B", "jf-id-b", "utente-b")
        self.assertEqual(profili.contesto_attivo(), iniziale)
        profili.imposta_attivo(secondo["id"])
        profili.imposta_attivo(iniziale[0])
        finale = profili.contesto_attivo()
        self.assertEqual(finale[0], iniziale[0])
        self.assertEqual(finale[1], iniziale[1] + 2)

    def test_file_personali_separati_e_legacy_invariato(self):
        import json
        from core import da_vedere, visti
        # I file legacy esistenti restano collegati al profilo principale.
        legacy_visti = {"serie": {"legacy": {"nome": "Legacy", "episodi": {"1x1": "manuale"}}},
                        "film": {}, "tolti": {}}
        legacy_lista = [{"id": "film|legacy|", "tipo": "film", "nome": "Legacy"}]
        Path(self.temp.name, "visti.json").write_text(json.dumps(legacy_visti), encoding="utf-8")
        Path(self.temp.name, "da_vedere.json").write_text(json.dumps(legacy_lista), encoding="utf-8")
        principale_visti = visti._file()
        principale_lista = da_vedere._file()
        profilo_a = profili.crea("Profilo A", "jf-id-a", "utente-a")
        profilo_b = profili.crea("Profilo B", "jf-id-b", "utente-b")
        profili.imposta_attivo(profilo_a["id"])
        visti.salva({"serie": {"a": {"nome": "A", "episodi": {"1x1": "manuale"}}}, "film": {}, "tolti": {}})
        da_vedere._salva([{"id": "solo-a", "tipo": "film", "nome": "Solo A"}])
        a_visti, a_lista = visti._file(), da_vedere._file()
        profili.imposta_attivo(profilo_b["id"])
        visti.salva({"serie": {"b": {"nome": "B", "episodi": {"1x2": "manuale"}}}, "film": {}, "tolti": {}})
        da_vedere._salva([{"id": "solo-b", "tipo": "film", "nome": "Solo B"}])
        b_visti, b_lista = visti._file(), da_vedere._file()
        self.assertEqual(os.path.normcase(os.path.abspath(principale_visti)), os.path.normcase(os.path.abspath(os.path.join(self.temp.name, "visti.json"))))
        self.assertEqual(os.path.normcase(os.path.abspath(principale_lista)), os.path.normcase(os.path.abspath(os.path.join(self.temp.name, "da_vedere.json"))))
        self.assertNotEqual(a_visti, b_visti)
        self.assertNotEqual(a_lista, b_lista)
        self.assertNotEqual(Path(a_visti).read_text(encoding="utf-8"), Path(b_visti).read_text(encoding="utf-8"))
        self.assertNotEqual(Path(a_lista).read_text(encoding="utf-8"), Path(b_lista).read_text(encoding="utf-8"))
        profili.imposta_attivo("principale")
        self.assertEqual(visti.carica(), legacy_visti)
        self.assertEqual(da_vedere.elenco(), legacy_lista)

    def test_rifiuta_duplicati_e_profili_attivi_inesistenti(self):
        profili.crea("Profilo A", "jf-id-a", "utente-a")
        with self.assertRaises(ValueError):
            profili.crea("Duplicato", "jf-id-a", "utente-a")
        with self.assertRaises(KeyError):
            profili.imposta_attivo("inesistente")

    def test_rifiuta_registro_corrotto_senza_sovrascriverlo(self):
        percorso = Path(self.temp.name, "profili.json")
        percorso.write_text("{non-json", encoding="utf-8")
        with self.assertRaises(RuntimeError):
            profili.carica()
        self.assertEqual(percorso.read_text(encoding="utf-8"), "{non-json")


if __name__ == "__main__":
    unittest.main()
