"""Regressioni del rapporto cumulativo grafico a 390 e 412 pixel."""

import json
import tempfile
import unittest
from pathlib import Path

from prove.unisci_foto_web import (unisci, verifica_player_js, verifica_schermate_js,
                                  GRUPPI_SCHERMATE, verifica_gruppo_schermate,
                                  GRUPPI_RESPONSIVE, verifica_gruppo_responsive)


class ProveUnioneFotoWeb(unittest.TestCase):
    def setUp(self):
        temporanea = self.enterContext(tempfile.TemporaryDirectory())
        self.cartella = Path(temporanea)
        # Nomi reali delle catture, espliciti per non condividere un eventuale errore di inventario.
        self.nomi_mobile = [
            "01_home",
            "02_home_scorri",
            "03_serie",
            "04_film",
            "05_elenco_serie",
            "06_elenco_film",
            "07_anime",
            "08_cerca",
            "09_da_recuperare",
            "10_uscite",
            "11_consigliati",
            "12_statistiche",
            "13_raccolta",
            "14_controllo",
            "15_tv_ora",
            "16_tv_configurazione",
            "17_tv_comodita",
            "18_tv_fuori_casa",
            "19_telefono",
            "20_anteprima",
            "21_attivita",
            "22_impostazioni_generale",
            "23_impostazioni_visione",
            "23b_impostazioni_riposo",
            "24_impostazioni_pulizia",
            "25_impostazioni_notifiche",
            "26_impostazioni_telefono",
            "27_impostazioni_profili",
            "28_impostazioni_backup",
            "28b_impostazioni_avanzate",
            "29_genere_dramma",
        ]
        self.nomi_extra = [
            "mobile_impostazioni_generale",
            "mobile_impostazioni_visione",
            "mobile_impostazioni_riposo",
            "mobile_impostazioni_pulizia",
            "mobile_impostazioni_notifiche",
            "mobile_impostazioni_telefono",
            "mobile_impostazioni_profili",
            "mobile_impostazioni_backup",
            "mobile_impostazioni_avanzate",
            "mobile_home",
            "mobile_serie",
            "mobile_film",
            "mobile_streaming",
            "mobile_genere_dramma",
        ]
        nomi = self.nomi_mobile + self.nomi_extra
        for nome in nomi + ["player_390", "player_desktop"]:
            (self.cartella / f"{nome}.png").write_bytes(b"fixture")
        self.scrivi("schermate", {
            "errori_js": dict.fromkeys(nomi, []),
            "player_screenshot": {
                nome: {"file": nome + ".png", "errori_js": []}
                for nome in ("player_390", "player_desktop")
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
        misure = {f"{nome}@{larghezza}": {"viewport": {"larghezza": larghezza}}
                  for nome in self.nomi_mobile + ["30_serie_lunga"]}
        misure[f"29_genere_dramma@{larghezza}"]["misurePixel"] = {
            ".filtri button": [{"altezza": 40}], ".chip-generi button": [{"altezza": 40}]}
        return {
            "responsive_player_390": True,
            "responsive_mutazione_raccolta": "rilevata",
            "responsive_mobile": misure,
        }

    def scrivi(self, parte, dati):
        (self.cartella / f"risposte-{parte}.json").write_text(json.dumps(dati), encoding="utf-8")

    def test_q25_required_controls_disabled_or_covered(self):
        from prove.unisci_foto_web import errori_controlli_raggiungibili
        good = {"utilizzabile": True, "raggiungibile": True, "puntiHit": [True] * 5}
        for name in ("03_serie", "04_film", "30_serie_lunga"):
            data = {"misurePixel": {".scheda-indietro": [dict(good)],
                                    ".scheda-info .azioni .b": [dict(good)]}}
            self.assertEqual(errori_controlli_raggiungibili(data, name), [])
            for selector in data["misurePixel"]:
                for mutation in ({"utilizzabile": False},
                                 {"puntiHit": [True, True, False, True, True]}):
                    original = data["misurePixel"][selector]
                    data["misurePixel"][selector] = [dict(good, **mutation)]
                    self.assertTrue(errori_controlli_raggiungibili(data, name))
                    data["misurePixel"][selector] = original

    def test_responsive_groups_preserve_both_widths(self):
        names = [n for group in GRUPPI_RESPONSIVE.values() for n in group]
        self.assertEqual(len(names), 32)
        self.assertEqual(set(names), set(self.nomi_mobile + ["30_serie_lunga"]))
        for group, names in GRUPPI_RESPONSIVE.items():
            measures = {f"{n}@{w}": {"viewport": {"larghezza": w},
                        "overflowOrizzontale": False, "elementiFuori": [],
                        "controlliPiccoli": [], "testiPiccoli": []}
                        for n in names for w in (390, 412)}
            verifica_gruppo_responsive({"responsive_mobile": measures}, group)
            key = next(iter(measures))
            with self.assertRaises(ValueError):
                verifica_gruppo_responsive({"responsive_mobile": {
                    k: v for k, v in measures.items() if k != key}}, group)
            measures[key]["overflowOrizzontale"] = True
            with self.assertRaises(ValueError):
                verifica_gruppo_responsive({"responsive_mobile": measures}, group)

    def test_parti_parallele_equivalgono_al_giro_unico(self):
        from prove.unisci_foto_web import CONTROLLI_PARTI, PARTI_SCHERMATE, componi_schermate
        assegnati = [g for gruppi in PARTI_SCHERMATE.values() for g in gruppi]
        self.assertEqual(sorted(assegnati), sorted([*GRUPPI_SCHERMATE, "player", "native"]))
        workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/prove.yml").read_text(encoding="utf-8")
        self.assertIn(f'parte: [{", ".join(PARTI_SCHERMATE)}, "390", "412"]', workflow)
        intero = self.leggi("schermate")

        def scrivi():
            for parte, gruppi in PARTI_SCHERMATE.items():
                dati = {k: intero.get(k, True) for k in CONTROLLI_PARTI[parte]}
                dati["errori_js"] = {n: [] for g in gruppi for n in GRUPPI_SCHERMATE.get(g, ())}
                self.scrivi(parte, dati)
        scrivi()
        (self.cartella / "risposte-schermate.json").unlink()
        self.assertEqual(componi_schermate(self.leggi)["errori_js"], intero["errori_js"])
        unisci(self.cartella, True)
        for parte in PARTI_SCHERMATE:
            pagina = next(iter(self.leggi(parte)["errori_js"]))
            rotture = [lambda d: d["errori_js"].pop(pagina), lambda d: d["errori_js"].update(estranea=[]),
                       lambda d: d["errori_js"].update({pagina: ["Uncaught"]}),
                       *(lambda d, k=k: d.pop(k) for k in CONTROLLI_PARTI[parte])]
            for rompi in rotture:
                dati = self.leggi(parte)
                rompi(dati)
                self.scrivi(parte, dati)
                with self.assertRaises(ValueError):
                    unisci(self.cartella, True)
                scrivi()
            (self.cartella / f"risposte-{parte}.json").unlink()
            with self.assertRaises(FileNotFoundError):
                unisci(self.cartella, True)
            scrivi()

    def test_gruppi_coprono_inventario_senza_duplicati(self):
        nomi = [n for gruppo in GRUPPI_SCHERMATE.values() for n in gruppo]
        self.assertEqual(len(nomi), 45)
        self.assertEqual(set(nomi), set(self.nomi_mobile + self.nomi_extra))

    def test_gruppi_rifiutano_omissioni_sostituzioni_errori(self):
        for gruppo, nomi in GRUPPI_SCHERMATE.items():
            with self.subTest(gruppo=gruppo):
                dati = dict.fromkeys(nomi, [])
                verifica_gruppo_schermate({"errori_js": dati}, gruppo)
                for errato in ({k: v for k, v in dati.items() if k != nomi[0]},
                               dict(dati, estraneo=[]),
                               dict(dati, **{nomi[0]: ["errore"]})):
                    with self.assertRaises(ValueError):
                        verifica_gruppo_schermate({"errori_js": errato}, gruppo)

    def test_partizioni_indipendenti_preservano_identita(self):
        foto = self.leggi("schermate")
        player = {"player_screenshot": foto.pop("player_screenshot")}
        verifica_schermate_js(foto, includi_player=False)
        verifica_player_js(player)
        with self.assertRaises(ValueError):
            verifica_schermate_js(foto)
        with self.assertRaises(ValueError):
            verifica_player_js(foto)
        player["player_screenshot"]["player_390"]["errori_js"] = ["errore"]
        with self.assertRaises(ValueError):
            verifica_player_js(player)

    def test_rapporto_completo_include_entrambi_i_viewport(self):
        unisci(self.cartella, completa=True)
        rapporto = json.loads((self.cartella / "risposte.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rapporto["responsive_mobile"]), 60)
        self.assertEqual(len(rapporto["errori_js"]), 45)
        self.assertEqual(len(rapporto["player_screenshot"]), 2)

    def test_rapporto_ordinario_valido_senza_412(self):
        (self.cartella / "risposte-412.json").unlink()
        unisci(self.cartella, completa=False)
        rapporto = json.loads((self.cartella / "risposte.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rapporto["responsive_mobile"]), 32)
        self.assertEqual(len(rapporto["errori_js"]), 45)
        self.assertEqual(len(rapporto["player_screenshot"]), 2)

    def test_diagnostica_js_indica_pagine_fallite_e_numero_controlli(self):
        dati = json.loads((self.cartella / "risposte-schermate.json").read_text(encoding="utf-8"))
        dati["errori_js"]["01_home"] = ["errore simulato"]
        dati["errori_js"].pop("mobile_home")
        self.scrivi("schermate", dati)
        with self.assertRaisesRegex(ValueError, r"44/45 controlli; pagine fallite: 01_home"):
            unisci(self.cartella, completa=True)
        self.assertFalse((self.cartella / "risposte.json").exists())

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

    def test_controlli_genere_assenti_o_piccoli_bloccano_rapporto(self):
        for larghezza in (390, 412):
            for selettore in (".filtri button", ".chip-generi button"):
                for misure, errore in (([], "assenti"), ([{"altezza": 39.9}], "sotto 40px")):
                    with self.subTest(larghezza=larghezza, selettore=selettore, misure=misure):
                        dati = self.misure(larghezza)
                        dati["responsive_mobile"][f"29_genere_dramma@{larghezza}"]["misurePixel"][selettore] = misure
                        self.scrivi(str(larghezza), dati)
                        with self.assertRaisesRegex(ValueError, errore):
                            unisci(self.cartella, completa=True)
                        self.scrivi(str(larghezza), self.misure(larghezza))

    def leggi(self, parte):
        return json.loads((self.cartella / f"risposte-{parte}.json").read_text(encoding="utf-8"))

    def test_errori_js_player_bloccano_rapporto(self):
        originale = self.leggi("schermate")
        for nome in ("player_390", "player_desktop"):
            for completa in (False, True):
                with self.subTest(nome=nome, completa=completa):
                    dati = self.leggi("schermate")
                    dati["player_screenshot"][nome]["errori_js"] = ["Uncaught errore simulato"]
                    self.scrivi("schermate", dati)
                    with self.assertRaisesRegex(ValueError, f"Errori JavaScript player: {nome}"):
                        unisci(self.cartella, completa=completa)
                    self.assertFalse((self.cartella / "risposte.json").exists())
                    self.scrivi("schermate", originale)

    def test_controllo_js_player_mancante_non_equivale_a_nessun_errore(self):
        dati = self.leggi("schermate")
        del dati["player_screenshot"]["player_390"]["errori_js"]
        self.scrivi("schermate", dati)
        with self.assertRaisesRegex(ValueError, "Controllo JavaScript player mancante/non valido: player_390"):
            unisci(self.cartella, completa=True)
        self.assertFalse((self.cartella / "risposte.json").exists())

    def test_pagina_sostituita_in_tutti_i_rapporti_blocca_anche_a_conteggi_identici(self):
        attesa, sostituta = "29_genere_dramma", "29_pagina_sostitutiva"
        (self.cartella / f"{attesa}.png").rename(self.cartella / f"{sostituta}.png")
        dati = self.leggi("schermate")
        dati["errori_js"][sostituta] = dati["errori_js"].pop(attesa)
        self.assertEqual(len(dati["errori_js"]), 45)
        self.scrivi("schermate", dati)
        for larghezza in (390, 412):
            dati = self.leggi(str(larghezza))
            misure = dati["responsive_mobile"]
            misure[f"{sostituta}@{larghezza}"] = misure.pop(f"{attesa}@{larghezza}")
            self.assertEqual(len(misure), 32)
            self.scrivi(str(larghezza), dati)
        for completa in (False, True):
            with self.subTest(completa=completa):
                with self.assertRaisesRegex(ValueError, "mancanti: 29_genere_dramma; inattese: 29_pagina_sostitutiva"):
                    unisci(self.cartella, completa=completa)
                self.assertFalse((self.cartella / "risposte.json").exists())

    def test_schermata_extra_sostituita_blocca_anche_a_conteggi_identici(self):
        dati = self.leggi("schermate")
        dati["errori_js"]["mobile_sostituta"] = dati["errori_js"].pop("mobile_home")
        (self.cartella / "mobile_home.png").rename(self.cartella / "mobile_sostituta.png")
        self.assertEqual(len(dati["errori_js"]), 45)
        self.scrivi("schermate", dati)
        with self.assertRaisesRegex(ValueError, "mancanti: mobile_home; inattese: mobile_sostituta"):
            unisci(self.cartella, completa=True)

    def test_schermata_player_sostituita_blocca_anche_a_conteggi_identici(self):
        dati = self.leggi("schermate")
        dati["player_screenshot"]["player_sostituto"] = dati["player_screenshot"].pop("player_desktop")
        self.assertEqual(len(dati["player_screenshot"]), 2)
        self.scrivi("schermate", dati)
        with self.assertRaisesRegex(ValueError, "Identità schermate player non valide"):
            unisci(self.cartella, completa=True)

    def test_file_player_sostituito_blocca_anche_se_esiste(self):
        dati = self.leggi("schermate")
        dati["player_screenshot"]["player_desktop"]["file"] = "player_390.png"
        self.scrivi("schermate", dati)
        with self.assertRaisesRegex(ValueError, "File schermata player non valido: player_desktop"):
            unisci(self.cartella, completa=True)

    def test_manca_la_serie_lunga_blocca_il_rapporto(self):
        for larghezza, completa in ((390, False), (390, True), (412, True)):
            with self.subTest(larghezza=larghezza, completa=completa):
                dati = self.misure(larghezza)
                dati["responsive_mobile"].pop(f"30_serie_lunga@{larghezza}")
                self.scrivi(str(larghezza), dati)
                with self.assertRaisesRegex(ValueError, "Misure responsive incomplete"):
                    unisci(self.cartella, completa=completa)
                self.assertFalse((self.cartella / "risposte.json").exists())
                self.scrivi(str(larghezza), self.misure(larghezza))

    def test_serie_lunga_sostituita_a_conteggio_identico_blocca_rapporto(self):
        for larghezza, completa in ((390, False), (390, True), (412, True)):
            with self.subTest(larghezza=larghezza, completa=completa):
                dati = self.misure(larghezza)
                misure = dati["responsive_mobile"]
                misure[f"30_sostituta@{larghezza}"] = misure.pop(f"30_serie_lunga@{larghezza}")
                self.assertEqual(len(misure), 32)
                self.scrivi(str(larghezza), dati)
                with self.assertRaisesRegex(ValueError, "Misure responsive incomplete"):
                    unisci(self.cartella, completa=completa)
                self.assertFalse((self.cartella / "risposte.json").exists())
                self.scrivi(str(larghezza), self.misure(larghezza))


class ProveControlliImpostazioni(unittest.TestCase):
    def test_schede(self):
        from prove.unisci_foto_web import errori_controlli_impostazioni
        tabs = [{"altezza": 40, "larghezza": 80, "utilizzabile": True, "raggiungibile": True, "puntiHit": [True] * 5} for _ in range(9)]
        def errors(items):
            return errori_controlli_impostazioni({"misurePixel": {".impostazioni-tab": items}})
        self.assertFalse(errors(tabs))
        self.assertTrue(errors(tabs[:-1]))
        for fault in ({"altezza": 1}, {"larghezza": 1}, {"utilizzabile": False}, {"raggiungibile": False}, {"puntiHit": [True, False, True, True, True]}, {"puntiHit": None}):
            with self.subTest(fault=fault):
                self.assertTrue(errors([dict(tabs[0], **fault)] + tabs[1:]))


class ProveRaggiungibilita(unittest.TestCase):
    def test_required_inventory(self):
        from prove.unisci_foto_web import errori_controlli_raggiungibili
        self.assertTrue(errori_controlli_raggiungibili({}, "03_serie"))
        self.assertTrue(errori_controlli_raggiungibili({}, "11_consigliati"))
        self.assertFalse(errori_controlli_raggiungibili({}, "01_home"))

    def test_catalog_filter_inventory_and_enabled_state(self):
        from prove.unisci_foto_web import errori_controlli_raggiungibili
        keys = ["tutti", "da_vedere", "visti"]
        def errors(values):
            return errori_controlli_raggiungibili({"misurePixel": {".filtri button": values}}, "06_elenco_film")
        controls = [dict(chiaveFiltro=k, utilizzabile=True, raggiungibile=True, puntiHit=[True]*5) for k in keys]
        self.assertFalse(errors(controls))
        self.assertFalse(errors(controls + [dict(controls[0], chiaveFiltro=k) for k in ("sul_pc", "ex")]))
        self.assertTrue(errors(controls[:-1]))
        self.assertTrue(errors(controls[:-1] + [dict(controls[0])]))
        self.assertTrue(errors([dict(controls[0], utilizzabile=False)] + controls[1:]))
        self.assertTrue(errors(controls + [dict(controls[0], chiaveFiltro="sul_pc")]))
        self.assertTrue(errors([dict(controls[0], puntiHit=None)] + controls[1:]))

    def test_genre_chip_partial_overlay_and_disabled(self):
        from prove.unisci_foto_web import errori_controlli_raggiungibili
        control = {"utilizzabile": True, "raggiungibile": True, "puntiHit": [True]*5}
        def errors(chips):
            return errori_controlli_raggiungibili({"misurePixel": {".filtri button": [control],
                ".chip-generi button": chips}}, "29_genere_dramma")
        self.assertFalse(errors([control]))
        self.assertTrue(errors([]))
        self.assertTrue(errors([dict(control, utilizzabile=False)]))
        self.assertTrue(errors([dict(control, puntiHit=[True, False, True, True, True])]))

    def test_partial_overlay(self):
        from prove.unisci_foto_web import errori_controlli_raggiungibili
        control = {"utilizzabile": True, "raggiungibile": True, "puntiHit": [True] * 5}
        data = {"misurePixel": {".scheda-indietro": [control]}}
        self.assertFalse(errori_controlli_raggiungibili(data))
        control["puntiHit"][1] = False
        self.assertTrue(errori_controlli_raggiungibili(data))

if __name__ == "__main__":
    unittest.main()
