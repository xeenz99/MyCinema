"""Resume points written by every player, and files served as they are."""
import json
import os
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import diretto, media, riprese, visti  # noqa: E402
from core.player import GestorePlayer, leggi_dispositivo  # noqa: E402
from core.ui_web import intervallo_file  # noqa: E402
from prove.prove_difetti_beta27 import Base  # noqa: E402

TELEFONO = leggi_dispositivo("h264,hevc,aac,ac3,eac3,hdr")



class RecuperoRiprese(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.cartella = tempfile.TemporaryDirectory()
        self.addCleanup(self.cartella.cleanup)
        self.locale = Path(self.cartella.name) / "pc" / "riprese.json"
        self.indipendente = Path(self.cartella.name) / "backup" / "riprese.json"
        self.scope = ("pc-prova", "profilo-a")

    def snapshot(self, pos, precedente=None, **extra):
        from core import riprese_recupero as rr
        voce = dict(tipo="film", titolo="Prova", anno=2020, posizione_s=pos,
                    durata_s=3600, quando=100 if precedente is None else 200, finito=False,
                    dispositivo="TV")
        return rr.avanza(dict(versione=1, voci={"film|prova|2020": voce}, **extra),
                         *self.scope, precedente=precedente)

    def test_rollback_conserva_ultima_revisione_e_reset(self):
        from core import riprese_recupero as rr
        vecchia = self.snapshot(1200)
        nuova = self.snapshot(600, vecchia, reset_serie={"serie (1999)|regolari": 190},
                             nascoste_home={"film|prova|2020": {"id": "azione", "quando": 190}})
        rr.salva(self.locale, vecchia, *self.scope, attesa=None)
        rr.salva(self.indipendente, vecchia, *self.scope, attesa=None)
        rr.salva(self.indipendente, nuova, *self.scope, attesa=vecchia)
        # Simulated Windows rollback: the local file is the old generation.
        candidata = rr.scegli(rr.leggi(self.locale, *self.scope),
                             rr.leggi(self.indipendente, *self.scope), *self.scope)
        self.assertEqual(candidata, nuova)  # intentionally lower position, newer revision
        self.assertEqual(candidata["dati"]["voci"]["film|prova|2020"]["quando"], 200)
        self.assertTrue(rr.salva(self.locale, candidata, *self.scope, attesa=vecchia))
        self.assertFalse(rr.salva(self.locale, candidata, *self.scope, attesa=nuova))
        self.assertEqual(rr.leggi(self.indipendente, *self.scope), nuova)
        self.assertEqual(rr.avanza(nuova["dati"], *self.scope, precedente=nuova), nuova)

    def test_conflitti_scope_e_copia_danneggiata_non_scrivono(self):
        from core import riprese_recupero as rr
        vecchia, divergente = self.snapshot(100), self.snapshot(200)
        nuova = self.snapshot(300, vecchia)
        rr.salva(self.indipendente, nuova, *self.scope, attesa=None)
        originali = self.indipendente.read_bytes()
        with self.assertRaises(rr.ConflittoRiprese):
            rr.scegli(vecchia, divergente, *self.scope)
        with self.assertRaises(rr.ConflittoRiprese):
            rr.scegli(vecchia, nuova, "altro-pc", self.scope[1])
        with self.assertRaises(rr.ConflittoRiprese):
            rr.leggi(self.indipendente, self.scope[0], "altro-profilo")
        with self.assertRaises(rr.ConflittoRiprese):
            rr.salva(self.indipendente, vecchia, *self.scope, attesa=nuova)
        with self.assertRaises(rr.ConflittoRiprese):
            rr.salva(self.indipendente, nuova, *self.scope, attesa=vecchia)
        self.assertEqual(self.indipendente.read_bytes(), originali)
        alterata = json.loads(originali)
        alterata["dati"]["voci"]["film|prova|2020"]["posizione_s"] = 1
        self.indipendente.write_text(json.dumps(alterata), encoding="utf-8")
        guasta = self.indipendente.read_bytes()
        with self.assertRaises(rr.ConflittoRiprese):
            rr.salva(self.indipendente, nuova, *self.scope, attesa=nuova)
        self.assertEqual(self.indipendente.read_bytes(), guasta)
        self.assertIsNone(rr.leggi(self.locale, *self.scope))

    def test_guasto_pubblicazione_preserva_copia(self):
        from core import riprese_recupero as rr
        prima = self.snapshot(100)
        nuova = self.snapshot(200, prima)
        rr.salva(self.indipendente, prima, *self.scope, attesa=None)
        with patch.object(rr.registri.os, "replace", side_effect=OSError("disk failure")):
            with self.assertRaises(OSError):
                rr.salva(self.indipendente, nuova, *self.scope, attesa=prima)
        self.assertEqual(rr.leggi(self.indipendente, *self.scope), prima)
        self.assertTrue(rr.salva(self.indipendente, nuova, *self.scope, attesa=prima))
        self.indipendente.unlink()
        with self.assertRaises(rr.ConflittoRiprese):
            rr.salva(self.indipendente, nuova, *self.scope, attesa=None)
        self.assertFalse(self.indipendente.exists())

    def test_registro_reale_ripristina_copia_e_preserva_reset(self):
        from core import riprese_recupero as rr, registri
        config = (str(self.indipendente), *self.scope)
        with patch.object(riprese, "_file", return_value=str(self.locale)), \
                patch.object(riprese, "_config_recupero", return_value=config), \
                patch.object(riprese, "_letto", (None, None, {}, {}, {})):
            self.assertEqual(riprese._carica(True), {})
            prima = self.snapshot(1200)["dati"]["voci"]
            riprese._salva(prima)
            vecchia = self.locale.read_bytes()
            riprese._carica(True)
            nuova = self.snapshot(600)["dati"]["voci"]
            reset = {"serie (1999)|regolari": 190}
            riprese._salva(nuova, reset=reset)
            aggiornata = self.locale.read_bytes()
            self.locale.write_bytes(vecchia)
            self.assertEqual(riprese._carica(True), nuova)
            self.assertEqual(riprese._reset_correnti(), reset)
            self.assertEqual(self.locale.read_bytes(), aggiornata)
            self.assertEqual(rr.leggi(self.indipendente, *self.scope)["dati"]["voci"], nuova)
            with patch.object(riprese, "_config_recupero", return_value=None):
                with self.assertRaises(registri.Illeggibile):
                    riprese._carica(True)
                self.assertEqual(self.locale.read_bytes(), aggiornata)

    def test_bridge_interruzione_e_conflitto_legacy(self):
        from core import riprese_recupero as rr, registri
        raw = self.snapshot(100)["dati"]
        registri.scrivi(str(self.locale), raw)
        prima = rr.riconcilia_registro(self.locale, raw, self.indipendente, *self.scope, attiva=True)
        nuova = self.snapshot(200)["dati"]
        originale = registri.scrivi
        def scrivi(percorso, dati):
            if percorso == str(self.locale):
                raise OSError("local disk failure")
            return originale(percorso, dati)
        with patch.object(registri, "scrivi", side_effect=scrivi):
            with self.assertRaises(OSError):
                rr.pubblica_registro(self.locale, prima, nuova, self.indipendente, *self.scope)
        self.assertEqual(registri.leggi(str(self.locale), dict), prima)
        recuperata = rr.riconcilia_registro(self.locale, prima, self.indipendente, *self.scope)
        self.assertEqual(rr.dal_registro(recuperata, *self.scope)["dati"], nuova)
        with self.assertRaises(rr.ConflittoRiprese):
            rr.riconcilia_registro(self.locale, raw, self.indipendente, *self.scope)
        self.assertEqual(registri.leggi(str(self.locale), dict), recuperata)

    def test_preferenze_backup_illeggibili_lettura_senza_scritture(self):
        from core import backup, registri, riprese_recupero as rr
        snapshot = self.snapshot(600, reset_serie={"serie (1999)|regolari": 190},
                                 nascoste_home={"film|prova|2020": {"id": "azione", "quando": 190}})
        for raw in (snapshot["dati"], rr.nel_registro(snapshot)):
            with self.subTest(protetto=rr.CHIAVE_RECUPERO in raw):
                registri.scrivi(str(self.locale), raw)
                originale = self.locale.read_bytes()
                with patch.object(riprese, "_file", return_value=str(self.locale)), \
                        patch.object(riprese, "_letto", (None, None, {}, {}, {})), \
                        patch.object(backup, "destinazione", side_effect=RuntimeError("preferences unreadable")):
                    self.assertEqual(riprese._carica(), raw["voci"])
                    self.assertEqual(riprese._letto[3], raw["nascoste_home"])
                    self.assertEqual(riprese._letto[4], raw["reset_serie"])
                    with self.assertRaises(registri.Illeggibile):
                        riprese._carica(True)
                    self.assertEqual(self.locale.read_bytes(), originale)
                    self.assertFalse(self.indipendente.exists())


    def test_ricevuta_ambito_opaco_e_revisione(self):
        from contextlib import nullcontext
        from core import registri, riprese_recupero as rr
        prima = self.snapshot(100)
        nuova = self.snapshot(200, prima)
        with patch.object(riprese, "_file", return_value=str(self.locale)), \
                patch.object(riprese.profili, "mantieni_attivo", side_effect=lambda: nullcontext()), \
                patch.object(riprese.profili, "id_attivo", return_value=self.scope[1]):
            registri.scrivi(str(self.locale), prima["dati"])
            self.assertIsNone(riprese.ricevuta_recupero())
            registri.scrivi(str(self.locale), rr.nel_registro(prima))
            r = riprese.ricevuta_recupero()
            self.assertEqual(set(r), {"versione", "ambito", "revisione", "impronta", "tratto"})
            self.assertEqual(r["revisione"], 1)
            self.assertNotIn(self.scope[0], json.dumps(r))
            self.assertNotIn(self.scope[1], json.dumps(r))
            registri.scrivi(str(self.locale), rr.nel_registro(nuova))
            r2 = riprese.ricevuta_recupero()
            self.assertEqual((r2["ambito"], r2["revisione"]), (r["ambito"], 2))
            with patch.object(riprese.profili, "id_attivo", return_value="profilo-b"):
                with self.assertRaises(registri.Illeggibile):
                    riprese.ricevuta_recupero()


    def test_ripristino_windows_recupera_dalla_copia_del_dispositivo(self):
        """Both copies of the PC go back: the points return from the package of a device, with the true order of the events."""
        import shutil
        from contextlib import nullcontext
        from core import registri, riprese_recupero as rr, sottotitoli
        ora = time.time()

        def ep(n, pos, quando, finito=False, serie="Dark"):
            v = dict(tipo="episodio", titolo=None, anno=None, serie=serie, stagione=1, episodio=n, percorso="C:/x.mkv",
                     posizione_s=pos, durata_s=1400, quando=ora - 10000 + quando, finito=finito, dispositivo="TV")
            return riprese.chiave(v), v
        def dpapi(dati, cifra=True):
            if cifra:
                return b"PC" + dati[::-1]
            if dati[:2] != b"PC":
                raise OSError("DPAPI")
            return dati[2:][::-1]
        scritti = []
        for p in (patch.object(riprese, "_file", return_value=str(self.locale)),
                  patch.object(riprese, "_config_recupero", return_value=(str(self.indipendente), *self.scope)),
                  patch.object(riprese, "_letto", (None, None, {}, {}, {})),
                  patch.object(riprese, "_alias_reset_serie", return_value={}),
                  patch.object(riprese.profili, "mantieni_attivo", side_effect=lambda: nullcontext()),
                  patch.object(riprese.profili, "id_attivo", return_value=self.scope[1]),
                  patch.object(riprese.visioni, "aggiungi", side_effect=lambda *a, **k: scritti.append(a)),
                  patch.object(sottotitoli, "_dpapi", side_effect=dpapi)):
            self.enterContext(p)

        def avvio(segno):
            self.enterContext(patch.object(rr, "_TRATTO", segno * 16))
            riprese._letto = (None, None, {}, {}, {})
        def scrivi(*voci, togli=(), **altro):
            registro = {k: v for k, v in riprese._carica(True).items() if k not in togli}
            registro.update(voci)
            riprese._salva(registro, **altro)
        def foto():
            dove = Path(self.cartella.name) / ("foto" + str(len(list(Path(self.cartella.name).glob("foto*")))))
            shutil.copytree(self.locale.parent, dove / "pc")
            shutil.copytree(self.indipendente.parent, dove / "backup")
            return dove
        def torna(dove):
            for nome in ("pc", "backup"):
                shutil.rmtree(Path(self.cartella.name) / nome)
                shutil.copytree(dove / nome, Path(self.cartella.name) / nome)

        avvio("a")
        scrivi(ep(5, 1200, 100), ep(8, 50, 90))
        vecchia = foto()
        avvio("b")
        scrivi(ep(5, 1400, 200, True), ep(6, 1400, 300, True), togli=[ep(8, 0, 0)[0]])
        scrivi(ep(7, 300, 400))                       # deliberately further back than it will be on the PC
        copia, ricevuta = riprese.pacchetto_recupero(), riprese.ricevuta_recupero()
        atteso = riprese._carica(True)
        self.assertNotIn("Dark", copia)

        # 1. Only gone back: the newer copy whole, with its removals; and once is enough.
        torna(vecchia)
        avvio("c")
        self.assertEqual(riprese.verifica_ricevuta_recupero(ricevuta), "cliente_piu_recente")
        self.assertTrue(riprese.ripristina_pacchetto(copia))
        self.assertEqual(riprese._carica(True), atteso)
        dopo = riprese.ricevuta_recupero()
        self.assertGreater(dopo["revisione"], ricevuta["revisione"])
        self.assertEqual(riprese.verifica_ricevuta_recupero(ricevuta), "pc_piu_recente")
        self.assertTrue(riprese.ripristina_pacchetto(copia))
        self.assertEqual(riprese.ricevuta_recupero(), dopo)
        self.assertEqual(json.loads(Path(str(self.locale) + ".prima-del-recupero").read_text(encoding="utf-8"))["voci"][ep(5, 0, 0)[0]]["posizione_s"], 1200)

        # 2. Gone back and then gone on, past the number the device remembers: the PC notices all the same.
        torna(vecchia)
        avvio("d")
        for i in range(6):
            scrivi(ep(7, 900 + i, 350 + i))           # older than the device, further ahead
        scrivi(ep(9, 60, 500))                        # newer than everything
        self.assertGreater(riprese.ricevuta_recupero()["revisione"], ricevuta["revisione"])
        self.assertEqual(riprese.verifica_ricevuta_recupero(ricevuta), "conflitto")
        self.assertTrue(riprese.ripristina_pacchetto(copia))
        r = {v["episodio"]: (v["posizione_s"], v["finito"]) for v in riprese._carica(True).values()}
        self.assertEqual({k: r[k] for k in (5, 6, 7, 9)}, {5: (1400, True), 6: (1400, True), 7: (300, False), 9: (60, False)})
        stabile = riprese.ricevuta_recupero()
        self.assertTrue(riprese.ripristina_pacchetto(copia))   # another device with the same copy
        self.assertEqual(riprese.ricevuta_recupero(), stabile)

        # 3. A reset chosen after going back wins over what the device remembers.
        torna(vecchia)
        avvio("e")
        scrivi(ep(8, 40, 95), togli=[ep(5, 0, 0)[0]], reset={riprese._chiave_reset_serie("Dark", 1): ora - 10000 + 350})
        self.assertTrue(riprese.ripristina_pacchetto(copia))
        self.assertEqual({v["episodio"] for v in riprese._carica(True).values() if v["quando"] > ora - 10000 + 99}, {7})

        # 4. Nothing from another PC, another profile, altered or cut: and nothing is written.
        prima = self.locale.read_bytes(), self.indipendente.read_bytes()
        altro = rr.pacchetto(rr.avanza({"versione": 1, "voci": dict([ep(1, 5, 1)])}, self.scope[0], "profilo-b"), dpapi)
        import base64
        for cattivo in (altro, copia[:-8], "", "x", None, 7, base64.b64encode(b"finto").decode(), "A" * (rr.MASSIMO_PACCHETTO + 4)):
            with self.assertLogs(level="ERROR"):
                self.assertFalse(riprese.ripristina_pacchetto(cattivo))
        self.assertEqual((self.locale.read_bytes(), self.indipendente.read_bytes()), prima)
        # 5. Independent copy not writable: the local one does not move either.
        torna(vecchia)
        avvio("f")
        riprese._carica(True)
        prima = self.locale.read_bytes()
        with patch.object(rr, "salva", side_effect=OSError("disk")), self.assertLogs(level="ERROR"):
            self.assertFalse(riprese.ripristina_pacchetto(copia))
        self.assertEqual(self.locale.read_bytes(), prima)
        self.assertEqual(scritti, [])                 # recovered is not watched

    @unittest.skipUnless(os.name == "nt", "Windows encryption")
    def test_pacchetto_cifrato_da_windows(self):
        from core import riprese_recupero as rr, sottotitoli
        copia = self.snapshot(600)
        testo = rr.pacchetto(copia, sottotitoli._dpapi)
        self.assertEqual(rr.apri_pacchetto(testo, *self.scope, lambda d: sottotitoli._dpapi(d, cifra=False)), copia)
        with self.assertRaises(rr.ConflittoRiprese):
            rr.apri_pacchetto(testo[:40] + ("A" if testo[40] != "A" else "B") + testo[41:], *self.scope, lambda d: sottotitoli._dpapi(d, cifra=False))

    def test_ambito_disponibile_senza_backup(self):
        from contextlib import nullcontext
        from core import android, riprese_recupero as rr
        with patch.object(riprese.profili, "mantieni_attivo", side_effect=nullcontext), \
                patch.object(android, "cartella_dati", return_value=self.cartella.name), \
                patch.object(riprese, "_identita_recupero", return_value=self.scope), \
                patch.object(riprese, "_config_recupero", side_effect=AssertionError("backup lookup")):
            self.assertEqual(riprese.ambito_recupero(), rr.ambito(*self.scope))
        with patch.object(riprese.profili, "mantieni_attivo", side_effect=nullcontext), \
                patch.object(android, "cartella_dati", return_value=self.cartella.name), \
                patch.object(riprese, "_identita_recupero", return_value=None):
            self.assertIsNone(riprese.ambito_recupero())

    def test_ambito_riproduzione_non_cambia_profilo_durante_preparazione(self):
        from contextlib import nullcontext
        from core import android, riprese_recupero as rr
        origine = ("principale", 0)
        with patch.object(riprese.profili, "mantieni_attivo", side_effect=nullcontext), \
                patch.object(riprese.profili, "contesto_attivo", return_value=origine) as attivo, \
                patch.object(android, "cartella_dati", return_value=self.cartella.name), \
                patch.object(riprese, "_identita_recupero", return_value=self.scope) as identita:
            self.assertEqual(riprese.ambito_recupero(origine), rr.ambito(*self.scope))
            attivo.return_value = ("altro", 1)
            self.assertIsNone(riprese.ambito_recupero(origine))
            attivo.return_value = ("principale", 2)
            self.assertIsNone(riprese.ambito_recupero(origine))
            identita.assert_called_once()

    def test_preflight_rileva_rollback_senza_riprodurre_eventi(self):
        from contextlib import nullcontext
        from core import registri, riprese_recupero as rr
        prima = self.snapshot(1200)
        nuova = self.snapshot(600, prima, reset_serie={"serie (1999)|regolari": 190})
        registri.scrivi(str(self.locale), rr.nel_registro(prima))
        rr.salva(self.indipendente, prima, *self.scope, attesa=None)
        ricevuta = rr.ricevuta(nuova)
        locale = self.locale.read_bytes()
        backup = self.indipendente.read_bytes()
        with patch.object(riprese, "_file", return_value=str(self.locale)), \
                patch.object(riprese, "_config_recupero", return_value=(str(self.indipendente), *self.scope)), \
                patch.object(riprese.profili, "mantieni_attivo", side_effect=lambda: nullcontext()):
            self.assertEqual(riprese.verifica_ricevuta_recupero(ricevuta), "cliente_piu_recente")
            self.assertEqual(riprese.verifica_ricevuta_recupero(rr.ricevuta(prima)), "allineato")
            self.assertEqual(riprese.verifica_ricevuta_recupero(dict(rr.ricevuta(prima), impronta="f"*64)), "conflitto")
            self.assertEqual(riprese.verifica_ricevuta_recupero(dict(ricevuta, ambito="f"*64)), "ambito_diverso")
            self.assertEqual(riprese.verifica_ricevuta_recupero(dict(ricevuta, revisione=True)), "ricevuta_non_valida")
            self.assertEqual(self.locale.read_bytes(), locale)
            self.assertEqual(self.indipendente.read_bytes(), backup)
            rr.salva(self.indipendente, nuova, *self.scope, attesa=prima)
            self.assertEqual(riprese.verifica_ricevuta_recupero(ricevuta), "allineato")
            self.assertEqual(riprese.verifica_ricevuta_recupero(rr.ricevuta(prima)), "pc_piu_recente")
            self.assertEqual(self.locale.read_bytes(), locale)  # preflight itself does not restore
            with patch.object(riprese, "_config_recupero", return_value=None):
                self.assertEqual(riprese.verifica_ricevuta_recupero(ricevuta), "copia_pc_non_disponibile")



class Preparazione(Base):
    def setUp(self):
        super().setUp()
        self.film = self.film_dir / "Prova (2020).mkv"
        self.film.write_bytes(b"0123456789" * 100)
        self.archivio.film = [("Prova", 2020, str(self.film))]
        self.archivio.analisi = [{"nome": "Dark", "locale": {1: {1: "e1.mkv", 2: "e2.mkv"}}, "info": {}, "stagioni": {}}]
        self.archivio.dopo_segna = lambda: None
        self.applica(patch.object(media.analizza_libreria, "film_info", {}, create=True))
        self.id = self.dati._id_film("Prova", 2020)
        self.ora = time.time()


class ArrivatoQui(Preparazione):
    def setUp(self):
        super().setUp()
        self.archivio.analisi = [{"nome": "Dark", "locale": {1: {n: f"a{n}.mkv" for n in range(1, 6)}, 2: {n: f"b{n}.mkv" for n in range(1, 4)}}, "info": {}, "stagioni": {}}]
        self.sid = self.dati._id_serie(self.archivio.analisi[0])

    def stato(self):
        d = visti.carica()
        punti = {(v["stagione"], v["episodio"]): v["posizione_s"] for v in self.dati._attivita().get("continua", []) if v["tipo"] == "episodio"}
        return sorted(visti.episodi_visti(d, "Dark")), punti

    def punto(self, st, ep, pos, prima=50):
        riprese.registra([dict(self.dati._voce_ripresa({"serie": self.sid, "st": st, "ep": ep}), posizione_s=pos, durata_s=2400, quando=self.ora - prima)], "TV")

    def test_avanti_e_indietro_con_annulla(self):
        """The owner fell asleep: episodes went on by themselves and one is half way."""
        visti.segna_episodi("Dark", 1, [1, 2, 4, 5], True)
        visti.segna_episodi("Dark", 2, [1], True)
        self.punto(2, 2, 900)
        self.punto(1, 3, 300, 60)
        prima = self.stato()
        r = self.dati.arrivato_qui({"serie": self.sid, "st": 1, "ep": 4})
        self.assertTrue(r["ok"])
        self.assertEqual(self.stato(), ([(1, 1), (1, 2), (1, 3)], {}))
        self.assertTrue(self.dati.arrivato_qui({"serie": self.sid, "annulla": r["annulla"]})["ok"])
        self.assertEqual(self.stato(), prima)
        self.assertFalse(self.dati.arrivato_qui({"serie": self.sid, "annulla": r["annulla"]})["ok"])   # only once

    def test_annulla_non_confonde_codici_e_preserva_ordine(self):
        self.punto(1, 2, 300, 90)
        self.punto(1, 5, 800, 40)
        r = self.dati.arrivato_qui({"serie": self.sid, "st": 1, "ep": 3})
        self.assertTrue(r["ok"])
        self.assertFalse(self.dati.arrivato_qui({"serie": self.sid, "annulla": "vecchio"})["ok"])
        # Activity outside the series is independent.
        visti.segna_film("Prova", True, 2020)
        self.assertTrue(self.dati.arrivato_qui({"serie": self.sid, "annulla": r["annulla"]})["ok"])
        self.assertEqual(self.stato()[1], {(1, 2): 300.0, (1, 5): 800.0})
        self.assertEqual(self.dati._scelta_ripresa(self.archivio.analisi[0])[0]["episodio"], 5)
        self.assertTrue(visti.film_visto(visti.carica(), "Prova", 2020))

    def test_annulla_non_sovrascrive_nuova_visione_o_storico(self):
        for modo in ("visto", "punto"):
            self.punto(1, 5, 800, 40)
            r = self.dati.arrivato_qui({"serie": self.sid, "st": 1, "ep": 3})
            self.assertTrue(r["ok"])
            if modo == "punto":
                voce = self.dati._voce_ripresa({"serie": self.sid, "st": 1, "ep": 5})
                riprese.registra([dict(voce, posizione_s=1200, durata_s=2400,
                                       quando=time.time() + .01)], "S24")
            else:
                visti.segna_episodi("Dark", 1, [4], True)
            prima = riprese.tutte(), visti.carica()
            self.assertFalse(self.dati.arrivato_qui({"serie": self.sid, "annulla": r["annulla"]})["ok"])
            self.assertEqual((riprese.tutte(), visti.carica()), prima)

    def test_annulla_non_attraversa_cambio_profilo(self):
        from core import profili
        self.punto(1, 5, 800)
        r = self.dati.arrivato_qui({"serie": self.sid, "st": 1, "ep": 3})
        altro = profili.crea("Altro")["id"]
        profili.imposta_attivo(altro)
        prima = riprese.tutte(), visti.carica()
        self.assertFalse(self.dati.arrivato_qui({"serie": self.sid, "annulla": r["annulla"]})["ok"])
        self.assertEqual((riprese.tutte(), visti.carica()), prima)
        profili.imposta_attivo("principale")
        self.assertFalse(self.dati.arrivato_qui({"serie": self.sid, "annulla": r["annulla"]})["ok"])

    def test_reset_serie_blocca_vecchi_punti_anche_senza_registro(self):
        self.archivio.analisi[0]["locale"][0] = {1: "special.mkv"}
        r = self.dati.arrivato_qui({"serie": self.sid, "st": 1, "ep": 3})
        self.assertTrue(r["ok"])
        self.assertEqual(riprese.tutte(), {})  # no synthetic points consume the 400-entry budget

        def invia(*eps, quando=None):
            ora = time.time()
            return self.dati.posizioni({"dispositivo": "S24", "adesso": ora,
                                       "voci": [dict(serie=self.sid, st=st, ep=ep, pos=pos,
                                                     durata=2400, quando=quando if quando is not None else ora)
                                                for st, ep, pos in eps]})

        # Reload from disk, including the persisted manual reset time.
        with patch.object(riprese, "_letto", (None, None, {}, {}, {})):
            esito = invia((1, 1, 2300), (1, 4, 2300), (1, 5, 600), (0, 1, 300),
                          quando=self.ora - 100)
        self.assertEqual(esito["accettate"], 1)  # special episodes are independent
        self.assertEqual(esito["riprova"], [])
        self.assertEqual(self.stato(), ([(1, 1), (1, 2)], {(0, 1): 300.0}))
        self.assertEqual({(v["st"], v["ep"]): (v["pos"], v["finito"]) for v in esito["riprese"]},
                         {(1, 1): (0, True), (1, 4): (0, False), (1, 5): (0, False), (0, 1): (300, False)})
        # A genuine later viewing supersedes the reset; a stale duplicate cannot.
        self.assertEqual(invia((1, 4, 900))["accettate"], 1)
        self.assertEqual(invia((1, 4, 2300), quando=self.ora - 80)["accettate"], 0)
        self.assertEqual(self.stato()[1], {(0, 1): 300.0, (1, 4): 900.0})
        self.assertNotIn((1, 4), self.stato()[0])

    def test_annulla_mantiene_protezione_da_vecchi_punti(self):
        r = self.dati.arrivato_qui({"serie": self.sid, "st": 1, "ep": 3})
        self.assertTrue(self.dati.arrivato_qui({"serie": self.sid, "annulla": r["annulla"]})["ok"])
        esito = self.dati.posizioni({"dispositivo": "S24", "adesso": time.time(),
                                    "voci": [{"serie": self.sid, "st": 1, "ep": 5, "pos": 2300,
                                              "durata": 2400, "quando": self.ora - 30}]})
        self.assertEqual(esito["accettate"], 0)
        self.assertEqual(self.stato(), ([], {}))
        self.assertEqual([(v["ep"], v["pos"], v["finito"]) for v in esito["riprese"]], [(5, 0, False)])

    def test_reset_segue_solo_alias_verificati_non_ambigui(self):
        from core import identificazioni
        self.assertTrue(self.dati.arrivato_qui({"serie": self.sid, "st": 1, "ep": 3})["ok"])
        identificazioni.ricorda_gruppi_serie(
            {"15": {"principale": "Dark nuovo", "nomi": ["Dark", "Dark nuovo"]}}, {})
        self.archivio.analisi[0]["nome"] = "Dark nuovo"
        nuovo = self.dati._id_serie(self.archivio.analisi[0])
        esito = self.dati.posizioni({"dispositivo": "TV", "adesso": time.time(),
                                    "voci": [{"serie": nuovo, "st": 1, "ep": 5, "pos": 2300,
                                              "durata": 2400, "quando": self.ora - 100}]})
        self.assertEqual(esito["accettate"], 0)
        self.assertEqual([(v["serie"], v["pos"], v["finito"]) for v in esito["riprese"]], [(nuovo, 0, False)])
        self.assertEqual(riprese.tutte(), {})
        # A newer reset on the verified rename protects the old canonical ID too.
        self.assertTrue(self.dati.arrivato_qui({"serie": nuovo, "st": 1, "ep": 4})["ok"])
        vecchia = {"tipo": "episodio", "serie": "Dark", "stagione": 1, "episodio": 5, "quando": self.ora - 20}
        self.assertEqual(riprese.separa_reset_serie([vecchia])[0], [])
        # An ambiguous alias must not propagate a reset to a different work.
        identificazioni.ricorda_gruppi_serie(
            {"16": {"principale": "Altra serie", "nomi": ["Dark", "Altra serie"]}}, {})
        altra = dict(vecchia, serie="Altra serie")
        self.assertEqual(riprese.separa_reset_serie([altra]), ([altra], []))

    def test_reset_serie_non_si_propaga_tra_edizioni(self):
        from core import identificazioni
        vecchia = "Hunter × Hunter (1999)"
        nuova = "Hunter × Hunter (2011)"
        generica = "Hunter × Hunter"
        alias = "HxH (1999)"
        # Simulate a legacy mixed group; genuine same-year aliases still work.
        gruppo = {"15": {"principale": vecchia, "nomi": [vecchia, alias, nuova, generica]}}
        riprese.segna_reset_serie(vecchia, 1)
        riprese.segna_reset_serie(nuova, 0)
        def punto(nome, st=1, quando=None):
            return {"tipo": "episodio", "serie": nome, "stagione": st, "episodio": 5,
                    "quando": self.ora - 100 if quando is None else quando}
        validi = [punto(nuova), punto(generica), punto(vecchia, 0), punto(generica, 0),
                  punto(vecchia, quando=time.time() + 1)]
        obsoleti = [punto(vecchia), punto(alias), punto(nuova, 0)]
        with patch.object(identificazioni, "gruppi_serie", return_value=gruppo):
            accettati, scartati = riprese.separa_reset_serie(validi + obsoleti)
        self.assertEqual(accettati, validi)
        self.assertEqual([v for v, _ in scartati], obsoleti)

    def test_rifiuta(self):
        for corpo in ({"serie": "x", "st": 1, "ep": 1}, {"serie": self.sid}, {"serie": self.sid, "st": "a", "ep": 1}, {"serie": self.sid, "st": 9, "ep": 9}):
            self.assertFalse(self.dati.arrivato_qui(corpo)["ok"])
        self.assertEqual(self.stato(), ([], {}))

    def test_togliere_un_visto_azzera_i_punti_dopo(self):
        visti.segna_episodi("Dark", 1, [1, 2, 3], True)
        self.punto(2, 2, 900)
        self.punto(1, 1, 400)
        self.dati._azzera_dopo({"serie": self.sid}, 1, 3)
        self.assertEqual(self.stato()[1], {(1, 1): 400.0})


class ProveRiprese(Preparazione):
    def manda(self, *voci, adesso=None, **altro):
        return self.dati.posizioni(dict({"adesso": self.ora if adesso is None else adesso, "dispositivo": "S24", "voci": list(voci)}, **altro))


    def test_posizioni_scopre_ambito_senza_scrivere_e_blocca_cambio(self):
        scope = "a" * 64
        voce = {"film": self.id, "pos": 600, "durata": 3600, "quando": self.ora}
        with patch.object(riprese, "ambito_recupero", return_value=scope), \
                patch.object(riprese, "separa_reset_serie") as separa, \
                patch.object(riprese, "registra") as registra, \
                patch.object(self.dati, "_dopo_visione") as dopo:
            r = self.manda(voce, recupero_ambito_solo=True)
            self.assertAlmostEqual(r.pop("adesso"), time.time(), delta=30)   # lets a device notice that its clock changed
            self.assertEqual(r, {"ok": True, "recupero_ambito": scope})
            r = self.manda(voce, recupero_ambito="b" * 64)
            self.assertEqual((r["ok"], r["riprova"], r["recupero_stato"]), (False, [0], "ambito_diverso"))
            separa.assert_not_called()
            registra.assert_not_called()
            dopo.assert_not_called()

    def test_posizioni_rollback_sospetto_non_conferma_eventi(self):
        voce = {"film": self.id, "pos": 600, "durata": 3600, "quando": self.ora}
        ricevuta = {"versione": 1, "ambito": "a"*64, "revisione": 20, "impronta": "b"*64}
        with patch.object(riprese, "verifica_ricevuta_recupero", return_value="cliente_piu_recente") as verifica, \
                patch.object(riprese, "registra") as registra, \
                patch.object(self.dati, "_dopo_visione") as dopo:
            r = self.manda(voce, recupero_precedente=ricevuta)
            self.assertFalse(r["ok"])
            self.assertEqual((r["riprova"], r["accettate"], r["recupero_stato"]), ([0], 0, "cliente_piu_recente"))
            verifica.assert_called_once_with(ricevuta)
            registra.assert_not_called()
            dopo.assert_not_called()

    def test_posizioni_pacchetto_solo_su_richiesta_e_senza_eventi(self):
        ricevuta = {"versione": 1, "ambito": "a" * 64, "revisione": 1, "impronta": "b" * 64}
        voce = {"film": self.id, "pos": 600, "durata": 3600, "quando": self.ora}
        with patch.object(riprese, "ricevuta_recupero", return_value=ricevuta), \
                patch.object(riprese, "ambito_recupero", return_value="a" * 64), \
                patch.object(riprese, "pacchetto_recupero", return_value="COPIA") as prepara, \
                patch.object(riprese, "ripristina_pacchetto", return_value=True) as ripristina:
            self.assertNotIn("recupero_pacchetto", self.manda(recupero_confermato=True))
            prepara.assert_not_called()
            self.assertEqual(self.manda(recupero_confermato=True, recupero_copia=True)["recupero_pacchetto"], "COPIA")
            # Without the scope, with another one, or together with events: refused before touching anything.
            for altro, voci in (({}, []), ({"recupero_ambito": "c" * 64}, []), ({"recupero_ambito": "a" * 64}, [voce])):
                r = self.manda(*voci, recupero_pacchetto="COPIA", **altro)
                self.assertFalse(r["ok"])
                self.assertEqual(r["riprova"], list(range(len(voci))))
            ripristina.assert_not_called()
            r = self.manda(recupero_pacchetto="COPIA", recupero_ambito="a" * 64, recupero_confermato=True)
            self.assertEqual((r["ok"], r["recupero"], r["accettate"]), (True, ricevuta, 0))
            ripristina.assert_called_once_with("COPIA")
            ripristina.return_value = False
            self.assertEqual(self.manda(recupero_pacchetto="COPIA", recupero_ambito="a" * 64)["recupero_stato"], "copia_non_valida")

    def test_posizioni_ricevuta_solo_su_richiesta(self):
        ricevuta = {"versione": 1, "ambito": "a" * 64, "revisione": 1, "impronta": "b" * 64}
        with patch.object(riprese, "ricevuta_recupero", return_value=ricevuta) as leggi:
            self.assertNotIn("recupero", self.manda())
            leggi.assert_not_called()
            self.assertEqual(self.manda(recupero_confermato=True)["recupero"], ricevuta)
            leggi.assert_called_once_with()

    def continua(self):
        return {v.get("titolo") or (v["serie"], v["stagione"], v["episodio"]): v["posizione_s"] for v in self.dati._attivita().get("continua", [])}

    def test_vale_la_visione_piu_recente_da_qualunque_dispositivo(self):
        self.manda({"film": self.id, "pos": 600, "durata": 6000, "quando": self.ora - 100})
        r = self.manda({"film": self.id, "pos": 90, "durata": 6000, "quando": self.ora - 5000}, dispositivo="TV")
        self.assertEqual((r["accettate"], self.continua()), (0, {"Prova": 600.0}))
        self.assertEqual([(v["film"], v["pos"]) for v in r["riprese"]], [(self.id, 600.0)])   # la TV scopre di essere indietro

    def test_episodi_offline_si_integrano_dopo_controllo_rollback(self):
        self.archivio.analisi[0]["locale"][1] = {n: f"e{n}.mkv" for n in range(1, 8)}
        def punto(ep, pos, prima):
            return {"serie": "dark", "st": 1, "ep": ep, "pos": pos, "durata": 3000,
                    "quando": self.ora - prima}
        self.manda(punto(5, 2900, 400), dispositivo="TV")
        self.manda(punto(7, 900, 20), dispositivo="Android")
        offline = [punto(6, 2900, 200), punto(7, 1200, 100)]
        ricevuta = {"versione": 1, "ambito": "a"*64, "revisione": 20, "impronta": "b"*64}
        with patch.object(riprese, "verifica_ricevuta_recupero", return_value="cliente_piu_recente"):
            r = self.manda(*offline, dispositivo="iPhone", recupero_precedente=ricevuta)
            self.assertEqual((r["ok"], r["riprova"]), (False, [0, 1]))
            self.assertNotIn((1, 6), visti.episodi_visti(visti.carica(), "Dark"))
        # After the authoritative generation has been reconciled, retry genuine
        # offline events, not the previously confirmed snapshot.
        with patch.object(riprese, "verifica_ricevuta_recupero", return_value="allineato"):
            r = self.manda(*offline, dispositivo="iPhone", recupero_precedente=ricevuta)
            self.assertEqual((r["ok"], r["riprova"]), (True, []))
        self.assertTrue({(1, 5), (1, 6)} <= set(visti.episodi_visti(visti.carica(), "Dark")))
        ep7 = self.dati._voce_ripresa({"serie": "dark", "st": 1, "ep": 7})
        self.assertEqual(riprese.di(ep7)["posizione_s"], 900)
        self.assertNotIn((1, 7), visti.episodi_visti(visti.carica(), "Dark"))

    def test_basta_poco_per_riprendere(self):
        """A minute watched offline, sent later: it is the resume point of every device, even in a long movie."""
        def manda(pos, prima):
            self.dati.posizioni({"dispositivo": "S24", "adesso": self.ora, "voci": [{"film": self.id, "pos": pos, "durata": 10800, "quando": self.ora - prima}]})
        manda(6, 900)
        self.assertEqual(self.dati._attivita().get("continua"), [])   # only opened
        manda(12, 600)
        self.assertEqual(self.dati._attivita()["continua"][0]["percentuale"], 1)
        manda(48, 200)
        self.assertEqual(self.dati.punto_avvio({"film": self.id}), "48.0")

    def test_orologio_del_dispositivo_sbagliato(self):
        self.manda({"film": self.id, "pos": 600, "durata": 6000, "quando": self.ora - 100})
        # Un'ora avanti: ha visto 10 minuti fa, non nel futuro.
        self.manda({"film": self.id, "pos": 50, "durata": 6000, "quando": self.ora + 3000}, adesso=self.ora + 3600)
        self.assertEqual(self.continua(), {"Prova": 600.0})

    def test_finito_diventa_visto_e_lascia_continua(self):
        self.manda({"serie": "dark", "st": 1, "ep": 2, "pos": 2900, "durata": 3000, "quando": self.ora})
        self.assertIn((1, 2), visti.episodi_visti(visti.carica(), "Dark"))
        self.assertEqual(self.continua(), {})

    def test_finito_un_episodio_in_home_c_e_il_prossimo(self):
        self.manda({"serie": "dark", "st": 1, "ep": 1, "pos": 2900, "durata": 3000, "quando": self.ora})
        voci = visti.voci_continua(self.dati._attivita())
        self.assertEqual([(v["serie"], v["stagione"], v["episodio"]) for v in voci], [("Dark", 1, 2)])
        self.manda({"serie": "dark", "st": 1, "ep": 2, "pos": 300, "durata": 3000, "quando": self.ora + 1}, adesso=self.ora + 1)
        self.assertEqual([v["episodio"] for v in self.dati._attivita()["continua"]], [2])
        self.assertEqual(self.dati._scelta_ripresa(self.archivio.analisi[0])[0]["posizione_s"], 300)

    def test_vetrina_tendenze_distingue_prossimo_da_parziale(self):
        self.dati.tendenze = [{"tipo": "serie", "id": 123, "sfondo": "img"}]
        serie = [{"id": "dark", "tmdb": 123, "da_vedere": {"st": 0, "ep": 2}}]
        for posizione in (0, 250):
            punto = {"serie": "dark", "st": 0, "ep": 2, "st_visuale": 1, "ep_visuale": 4, "punto_s": posizione}
            azione = self.dati._titoli_del_momento(serie, [], [punto])[0]["azione"]
            self.assertEqual((azione["st"], azione["ep"], azione["st_visuale"], azione["ep_visuale"],
                              azione.get("nuovo", False)), (0, 2, 1, 4, posizione == 0))
        self.assertTrue(self.dati._titoli_del_momento(serie, [], [])[0]["azione"]["nuovo"])

    def test_episodio_recente_prevale_su_vecchi_parziali(self):
        """One shared target follows playback chronology, not episode number or point presence."""
        serie = self.archivio.analisi[0]
        serie["locale"][1] = {n: f"e{n}.mkv" for n in range(1, 13)}

        def punto(ep, pos, prima, dispositivo):
            voce = self.dati._voce_ripresa({"serie": "dark", "st": 1, "ep": ep})
            riprese.registra([dict(voce, posizione_s=pos, durata_s=3000,
                                   quando=self.ora - prima, secondi_home=60)],
                             dispositivo, ripristino=True)

        def scelta(ep, pos):
            prima = riprese.tutte(), visti.carica()
            voce = self.dati._scelta_ripresa(serie)[0]
            self.assertEqual((voce["episodio"], voce.get("posizione_s", 0)), (ep, pos))
            dati = self.dati.home()
            home = [c for c in dati["continua"] if c.get("serie") == "dark"]
            self.assertEqual([(c["ep"], c["punto_s"]) for c in home], [(ep, pos)])
            azione = next(t["azione"] for t in dati["evidenza"] if t["id"] == "dark")
            self.assertEqual((azione["st"], azione["ep"], azione.get("nuovo", False)), (1, ep, pos == 0))
            self.assertEqual((riprese.tutte(), visti.carica()), prima)

        punto(2, 300, 900, "TV")
        punto(8, 600, 600, "S24")
        scelta(8, 600)
        self.manda({"serie": "dark", "st": 1, "ep": 10, "pos": 2900,
                    "durata": 3000, "quando": self.ora - 300}, dispositivo="TV")
        scelta(11, 0)
        # Also keep a valid older point of the very episode suggested next.
        punto(11, 500, 400, "PC")
        scelta(11, 500)
        punto(11, 900, 200, "S24")
        scelta(11, 900)
        punto(2, 450, 100, "TV")
        scelta(2, 450)  # intentional return to an earlier episode
        self.assertEqual(self.continua(), {("Dark", 1, 2): 450.0, ("Dark", 1, 8): 600.0,
                                          ("Dark", 1, 11): 900.0})
        self.assertIn((1, 10), visti.episodi_visti(visti.carica(), "Dark"))

    def test_gia_visto_e_lasciato_di_nuovo_a_meta(self):
        """Owner, beta.30: a finished film taken back to the middle said «Watch» on the TV and was not in «Continue watching»."""
        ep = {"serie": "dark", "st": 1, "ep": 1}
        for vecchio in (False, True):
            for cosa in ({"film": self.id}, ep):
                self.manda(dict(cosa, pos=5900, durata=6000, quando=self.ora - 300),
                           *(dict(cosa, pos=2880 + t, durata=6000, quando=self.ora - 200 + t)
                             for t in range(0, 121, 30)))
            if vecchio:   # as beta.30 wrote it
                d = visti.carica()
                visti.segna_film("Prova", True, 2020, data="telefono")
                visti.segna("Dark", 1, 1, True, data="telefono")
                self.assertEqual(d["film"].keys(), visti.carica()["film"].keys())
            voci = visti.voci_continua(self.dati._attivita())
            self.assertEqual({(v["tipo"], v["posizione_s"]) for v in voci if "posizione_s" in v}, {("film", 3000), ("episodio", 3000)}, vecchio)
        home = {c.get("film") or c["serie"]: c["punto_s"] for c in self.dati.home()["continua"]}
        self.assertEqual(home, {self.id: 3000, "dark": 3000})

    def test_soglia_home_non_perde_ripresa_e_non_conta_salti(self):
        def punto(cosa, pos, t, dispositivo="TV"):
            self.manda(dict(cosa, pos=pos, durata=6000, quando=self.ora - 1000 + t), dispositivo=dispositivo)

        film, ep = {"film": self.id}, {"serie": "dark", "st": 1, "ep": 1}
        for cosa, limite in ((film, 120), (ep, 60)):
            punto(cosa, 1200, 0)  # primo punto molto avanti, anche se arrivato offline
            punto(cosa, 2400, 10)  # salto
            punto(cosa, 2400, 20)  # pausa
            punto(cosa, 2400, 200)  # lunga disconnessione
            punto(cosa, 2410, 210, "S24")  # cambio dispositivo
            self.assertEqual(riprese.di(self.dati._voce_ripresa(cosa))["posizione_s"], 2410)
            self.assertEqual(self.dati.punto_avvio(cosa), "2405.0")
            for t in range(10, limite, 10):
                punto(cosa, 2410 + t, 210 + t, "S24")
            self.assertFalse(any(c.get("film") == self.id if cosa == film else c.get("serie") == "dark"
                                 for c in self.dati.home()["continua"]))
            punto(cosa, 2410 + limite, 210 + limite, "S24")
            self.assertTrue(any(c.get("film") == self.id if cosa == film else c.get("serie") == "dark"
                                for c in self.dati.home()["continua"]))
            # Tornare indietro non cancella il tempo guardato; un reset volontario sì.
            punto(cosa, 300, 400, "TV")
            self.assertTrue(riprese.ammessa_home(riprese.di(self.dati._voce_ripresa(cosa))))
            riprese.dimentica([self.dati._voce_ripresa(cosa)], False)
            self.assertFalse(riprese.ammessa_home(riprese.di(self.dati._voce_ripresa(cosa))))

    def test_sbirciare_un_altro_episodio_non_nasconde_la_serie(self):
        """An episode opened for a few seconds must not replace, nor hide, the one being watched."""
        primo = self.dati._voce_ripresa({"serie": "dark", "st": 1, "ep": 1})
        riprese._salva({riprese.chiave(primo): dict(primo, posizione_s=900, durata_s=3000, quando=self.ora - 500, dispositivo="TV", finito=False, secondi_home=60)})
        self.assertEqual([(c["ep"], c["punto_s"]) for c in self.dati.home()["continua"]], [(1, 900)])
        altro = dict(primo, episodio=2)
        riprese.registra([dict(altro, posizione_s=5, durata_s=3000, quando=self.ora - 60), ], "S24")
        riprese.registra([dict(altro, posizione_s=26, durata_s=3000, quando=self.ora - 39)], "S24")
        self.assertEqual(riprese.di(altro)["posizione_s"], 26)
        self.assertEqual([(c["ep"], c["punto_s"]) for c in self.dati.home()["continua"]], [(1, 900)])

    def test_soglia_home_legacy_e_annulla(self):
        voce = self.dati._voce_ripresa({"film": self.id})
        nota = dict(voce, posizione_s=500, durata_s=6000, quando=self.ora - 30, dispositivo="TV", finito=False)
        riprese._salva({riprese.chiave(voce): nota})
        self.assertEqual(self.dati.home()["continua"][0]["punto_s"], 500)
        riprese.registra([dict(nota, posizione_s=510, quando=self.ora - 20)], "TV")
        self.assertTrue(riprese.ammessa_home(riprese.di(voce)))
        riprese.dimentica([voce], False)
        riprese.registra([dict(nota, secondi_home=25, quando=time.time() + .01)], "TV", ripristino=True)
        self.assertEqual(riprese.di(voce)["secondi_home"], 25)
        self.assertEqual(self.dati.home()["continua"], [])

    def test_nascondi_home_senza_toccare_ripresa_e_storico(self):
        cosa = {"film": self.id}
        voce = self.dati._voce_ripresa(cosa)
        nota = dict(voce, posizione_s=500, durata_s=6000, quando=self.ora - 300, dispositivo="TV", finito=False)
        riprese._salva({riprese.chiave(voce): nota})
        self.assertEqual(self.dati.home()["continua"][0]["punto_s"], 500)
        prima, storico = riprese.tutte(), visti.carica()
        with patch("core.riprese.time.time", return_value=self.ora - 200):
            r = riprese.nascondi_home(voce)
        h = self.dati.home()
        self.assertEqual(h["continua"], [])
        self.assertEqual(h["riprese"][0]["punto_s"], 500)
        self.assertEqual((riprese.tutte(), visti.carica()), (prima, storico))
        self.assertFalse(riprese.nascondi_home(voce, "errato")["ok"])
        self.assertTrue(riprese.nascondi_home(voce, r["annulla"])["ok"])
        self.assertEqual(self.dati.home()["continua"][0]["punto_s"], 500)
        with patch("core.riprese.time.time", return_value=self.ora - 180):
            nuovo = riprese.nascondi_home(voce)
        self.assertFalse(riprese.nascondi_home(voce, r["annulla"])["ok"])
        # Delayed old point and large jump do not bring back the card.
        for pos, t in ((510, -190), (2500, -170), (2500, -160)):
            riprese.registra([dict(nota, posizione_s=pos, quando=self.ora + t)], "TV")
        self.assertEqual(self.dati.home()["continua"], [])
        for t in range(10, 121, 10):
            riprese.registra([dict(nota, posizione_s=2500+t, quando=self.ora - 160 + t)], "TV")
        self.assertEqual(self.dati.home()["continua"][0]["punto_s"], 2620)
        self.assertFalse(riprese.nascondi_home(voce, nuovo["annulla"])["ok"])

    def test_nascondi_prossimo_episodio_non_perde_sequenza(self):
        self.manda({"serie": "dark", "st": 1, "ep": 1, "pos": 2900, "durata": 3000, "quando": self.ora})
        voce = self.dati._voce_ripresa({"serie": "dark", "st": 1, "ep": 2})
        home = self.dati.home()
        self.assertEqual(home["continua"][0]["ep"], 2)
        self.assertEqual(home["evidenza"][0]["azione"], {"st": 1, "ep": 2, "nuovo": True})
        r = riprese.nascondi_home(voce)
        self.assertEqual(self.dati.home()["continua"], [])
        self.assertEqual(self.dati._scelta_ripresa(self.archivio.analisi[0])[0]["episodio"], 2)
        self.assertTrue(riprese.nascondi_home(voce, r["annulla"])["ok"])
        self.assertEqual(self.dati.home()["continua"][0]["ep"], 2)

    def test_un_file_rinominato_tiene_il_punto(self):
        self.manda({"film": self.id, "pos": 600, "durata": 6000, "quando": self.ora - 100})
        nuovo = str(self.film) + ".nuovo.mkv"
        self.assertEqual((riprese.sposta({str(self.film): nuovo}), riprese.sposta({"altro": "x"})), (1, 0))
        self.assertEqual([v["percorso"] for v in riprese.tutte().values()], [nuovo])

    def test_segnare_a_mano_azzera_il_punto_su_tutti(self):
        self.manda({"film": self.id, "pos": 600, "durata": 6000, "quando": self.ora - 100})
        riprese.dimentica([self.dati._voce_ripresa({"film": self.id})], False)
        self.assertEqual(self.continua(), {})
        self.assertEqual([(v["pos"], v["finito"]) for v in self.dati.riprese()], [(0.0, False)])

    def test_conferma_selettiva_per_film_temporaneamente_assente(self):
        punto = {"pos": 99, "durata": 6000, "quando": self.ora}
        r = self.manda(dict(punto, film="assente"), dict(punto, film=self.id), conferma_singola=True)
        self.assertEqual((r["accettate"], r["riprova"]), (1, [0]))
        self.assertEqual(self.continua(), {"Prova": 99.0})

    def test_voci_strane_non_fermano_le_altre(self):
        r = self.manda("x", {}, {"film": "altro", "pos": 1, "durata": 2, "quando": 3}, {"film": self.id, "pos": -5, "durata": 6000, "quando": self.ora},
                       {"serie": "dark", "st": "1", "ep": None, "pos": 1, "durata": 2, "quando": 3}, {"film": self.id, "pos": 99, "durata": 6000, "quando": self.ora})
        self.assertEqual((r["accettate"], self.continua()), (1, {"Prova": 99.0}))

    def test_registro_rovinato_non_blocca_la_home(self):
        Path(riprese._file()).parent.mkdir(parents=True, exist_ok=True)
        Path(riprese._file()).write_text("{", encoding="utf-8")
        with self.assertLogs(level="ERROR"):
            self.assertEqual(self.dati._attivita(), {"continua": [], "prossimi": []})
        self.manda({"film": self.id, "pos": 99, "durata": 6000, "quando": self.ora})
        self.assertEqual(len(json.loads(Path(riprese._file()).read_text(encoding="utf-8"))["voci"]), 1)

    def test_il_pc_sa_che_si_sta_guardando(self):
        self.addCleanup(riprese._vivi.clear)
        self.manda(in_corso=True, aperto=True)
        self.assertTrue(riprese.in_visione() and riprese.in_uso())
        self.manda(in_corso=False, aperto=True)
        self.assertEqual((riprese.in_visione(), riprese.in_uso()), (False, True))
        self.manda()
        self.assertFalse(riprese.in_uso())

    def test_file_diretto(self):
        info = {"video": {"codec": "hevc", "trasferimento": "smpte2084"}, "audio": [{"codec": "ac3", "lingua": "ita"}], "durata": 100}
        with patch.object(diretto.controllo_file, "leggi", return_value=info):
            r = self.dati.riproduci({"film": self.id}, TELEFONO)
            self.assertEqual((r["modalita"], r["flusso"], r["durata_secondi"]), ("diretta", "/api/scarica?film=" + self.id, 6000))
            self.assertIsNone(self.dati.riproduci({"film": self.id}, leggi_dispositivo("h264,aac")))


class ProvePuntoDalPc(Preparazione):
    """Owner test, 23 Dec 2026: film moved and closed on the PC, opened at once on the TV, old point."""
    def setUp(self):
        super().setUp()
        self.player = GestorePlayer(al_punto=self.dati.annota_punto)
        self.addCleanup(self.player.chiudi_tutte)
        # The TV has already watched it: its point is in the register.
        self.dati.posizioni({"adesso": self.ora, "dispositivo": "TV", "voci": [{"film": self.id, "pos": 1200, "durata": 6000, "quando": self.ora - 60}]})

    def apri(self, sid):
        from core import profili
        self.player._registra_sessione(sid, {"lavoro": MagicMock(), "mode": "copia", "last": time.monotonic(), "in_visione": 0, "titolo": {"film": self.id}, "durata": 6000,
                                             "contesto_profilo": profili.contesto_attivo()})

    def tv(self):
        return self.dati._ripresa_di(self.dati._voce_ripresa({"film": self.id}))

    def test_subito_anche_indietro(self):
        for n, punto in enumerate((3000, 300, 4000)):
            sid = f"{n}" * 32
            self.apri(sid)
            self.player.chiudi(sid, str(punto))
            self.assertEqual(self.tv(), punto)
        self.assertEqual(self.dati.punto_avvio({"film": self.id}), "4000.0")

    def test_mentre_si_guarda(self):
        self.apri("a" * 32)
        self.player.ping("a" * 32, "2000", False, sequenza=1)
        self.assertEqual(self.tv(), 2000)

    def test_fermo_in_pausa_non_copre_chi_va_avanti(self):
        self.apri("a" * 32)
        self.player.ping("a" * 32, "2000", True, sequenza=1)
        self.assertEqual(self.tv(), 2000)
        ora = time.time() + 1
        self.dati.posizioni({"adesso": ora, "dispositivo": "TV", "voci": [{"film": self.id, "pos": 2500, "durata": 6000, "quando": ora}]})
        with patch.object(time, "time", lambda: ora + 30):
            self.player.ping("a" * 32, "2000", True, sequenza=2)
            self.player.chiudi("a" * 32, "2000", sequenza=3)
        self.assertEqual(self.tv(), 2500)

    def test_sessione_senza_profilo_o_con_revisione_obsoleta_non_scrive(self):
        from core import profili
        origine = profili.contesto_attivo()
        self.apri("a" * 32)
        self.player.sessions["a" * 32].pop("contesto_profilo")
        self.player.ping("a" * 32, "2000", False, sequenza=1)
        self.player.chiudi("a" * 32, "3000", sequenza=2)
        self.assertEqual(self.tv(), 1200)
        self.apri("b" * 32)
        with patch.object(profili, "contesto_attivo", return_value=(origine[0], origine[1] + 2)):
            self.player.ping("b" * 32, "2000", False, sequenza=1)
            self.player.chiudi("b" * 32, "3000", sequenza=2)
        self.assertEqual(self.tv(), 1200)
        self.apri("c" * 32)
        self.player.chiudi("c" * 32, "2500", sequenza=1)
        self.assertEqual(self.tv(), 2500)

    def test_senza_un_punto_si_parte_dall_inizio(self):
        self.assertEqual(self.dati.punto_avvio({"serie": "dark", "st": 1, "ep": 1}), "")
        self.assertEqual(self.dati.punto_avvio({"film": "sconosciuto"}), "")


class ProveCompatibilita(unittest.TestCase):
    def prova(self, video, *audio, dispositivo=TELEFONO):
        return diretto.leggibile({"video": dict({"codec": "h264"}, **video), "audio": [{"codec": c, "lingua": lingua} for c, lingua in audio]}, dispositivo)

    def test_cosa_si_legge_com_e(self):
        self.assertTrue(self.prova({}, ("aac", "ita")))
        self.assertTrue(self.prova({"codec": "hevc", "dolby_vision": True, "dv_profilo": 8}, ("eac3", "ita")))
        self.assertTrue(self.prova({}))                                                    # senza audio
        self.assertTrue(self.prova({}, ("dts", "eng"), ("ac3", "ita")))

    def test_cosa_va_convertito(self):
        self.assertFalse(self.prova({}, ("dts", "ita"), ("aac", "eng")))                    # l'italiano non si sentirebbe
        self.assertFalse(self.prova({"codec": "hevc", "dolby_vision": True, "dv_profilo": 5}, ("aac", "ita")))
        self.assertFalse(self.prova({"profilo": "High 10"}, ("aac", "ita")))
        self.assertFalse(self.prova({"trasferimento": "smpte2084", "codec": "hevc"}, ("aac", "ita"), dispositivo=leggi_dispositivo("h264,hevc,aac")))


class NonCancellare(Preparazione):
    def test_dalla_scheda_del_film_e_per_tutte_le_copie(self):
        from core import pulizia_visti
        from core.ui_web_pagine import Pagine
        altra = self.film_dir / "Prova (2020) 1080p.mkv"
        altra.write_bytes(b"0")
        self.archivio.film.append(("Prova", 2020, str(altra)))
        pagine = Pagine.__new__(Pagine)
        pagine.dati = self.dati
        self.assertFalse(self.dati.film(self.id)["protetto"])
        self.assertTrue(pagine.a_titolo_proteggi({"film": self.id, "valore": True})["ok"])
        self.assertTrue(self.dati.film(self.id)["protetto"])
        self.assertEqual({Path(p).name for p in pulizia_visti.stato()["tieni"]}, {p.name for p in (self.film, altra)})
        pagine.a_titolo_proteggi({"film": self.id, "valore": False})
        self.assertFalse(self.dati.film(self.id)["protetto"])


class VociDaSole(Preparazione):
    def test_solo_sulle_casse_della_tv_e_con_piu_canali(self):
        info = {"audio": [{"indice": 1, "lingua": "eng", "canali": 2}, {"indice": 2, "lingua": "ita", "canali": 8}]}
        def voci(scelta, impianto, audio="", lingua=""):
            with patch.object(diretto, "tracce", lambda p: info), patch("core.impostazioni.carica", lambda: {"impianto": impianto}), patch("core.lingua.lingua_attiva", lambda: "it"):
                return self.dati.voci_chiare({"film": self.id}, scelta, audio, lingua)
        self.assertTrue(voci("auto", "casse"))
        self.assertFalse(voci("auto", "casse", lingua="eng"))        # stereo has nothing to mix
        self.assertFalse(voci("auto", "casse", audio="99"))
        for impianto in ("", "soundbar", "5.1", "7.1", "cuffie"):
            self.assertFalse(voci("auto", impianto))
        self.assertTrue(voci("1", "7.1"))                            # the choice made by hand wins
        self.assertFalse(voci("0", "casse"))
        self.assertFalse(voci("", "casse"))                          # the phone


class ComandaDalPC(Preparazione):
    """The card «playing on the TV» commands the device: pause, another point, the episode before or after."""
    def setUp(self):
        super().setUp()
        from core import dispositivi, ui_web
        self.disp, self.breve = dispositivi, ui_web._in_breve
        self.applica(patch.object(dispositivi, "_aperti", {}))
        self.archivio.analisi = [{"nome": "Dark", "locale": {0: {1: "s"}, 1: {1: "a", 2: "b", 4: "d"}, 2: {1: "e"}}, "info": {}, "stagioni": {}}]
        self.sid = self.dati._id_serie(self.archivio.analisi[0])
        self.server = object.__new__(ui_web.Server)
        self.server.dati, self.server.app = self.dati, SimpleNamespace(_chiusura=None)

    def tv(self, **video):
        return self.disp.ascolta("tv-12345", "TV", "MyCinema per TV", dict({"pos": 100, "durata": 3000, "pausa": False}, **video), 0)

    def ordini(self, comando, video, **altro):
        self.tv(**video)
        r = self.server.azione("/api/comanda", dict({"sessione": "mc:tv-12345", "comando": comando}, **altro))
        return r["ok"], self.tv(**video)

    def test_episodi_e_punto(self):
        ep = {"serie": self.sid, "st": 1, "ep": 4}
        guarda = lambda st, n: (True, [{"ordine": "guarda", "serie": self.sid, "st": st, "ep": n, "nome": f"Dark · S0{st}E0{n}", "posizione": 0}])   # noqa: E731
        self.assertEqual(self.ordini("prima", ep), guarda(1, 2))   # what is on the PC, never a special
        self.assertEqual(self.ordini("dopo", ep), guarda(2, 1))
        self.assertEqual(self.ordini("vai", ep, pos=1500.04), (True, [{"ordine": "vai", "pos": 1500.0}]))
        self.assertEqual(self.ordini("pausa", ep), (True, [{"ordine": "pausa"}]))
        for storto in (dict(pos="x"), dict(pos=-1), dict(pos=9999), dict(pos=True), {}):
            self.assertEqual(self.ordini("vai", ep, **storto), (False, []))
        self.assertEqual([(v["prima"], v["dopo"]) for v in map(self.breve, self.server.in_visione())], [(True, True)])
        self.assertEqual(self.ordini("dopo", {"serie": self.sid, "st": 2, "ep": 1}), (False, []))

    def test_un_film_non_ha_prima_e_dopo(self):
        for c in ("prima", "dopo", "spegni", None):
            self.assertEqual(self.ordini(c, {"film": self.id}), (False, []))
        v = self.breve(self.server.in_visione()[0])
        self.assertEqual((v["prima"], v["dopo"], v["durata"]), (False, False, 3000))
        self.assertFalse(self.server.azione("/api/comanda", {"sessione": "mc:altro-1234", "comando": "pausa"})["ok"])


class FilmCollegati(Preparazione):
    """Marvel and similar: every movie by release date, seen, on the PC or missing."""
    def setUp(self):
        super().setUp()
        from core import impostazioni, tmdb
        impostazioni.imposta("coda_suggerimenti", True)
        percorsi = {n: str(self.film_dir / f"{n}.mkv") for n in ("Iron Man", "Thor", "Avengers")}
        self.archivio.film = [("Iron Man", 2008, percorsi["Iron Man"]), ("Thor", 2011, percorsi["Thor"]), ("Avengers", 2012, percorsi["Avengers"])]
        self.applica(patch.object(media.analizza_libreria, "film_info", {percorsi["Iron Man"]: {"id": 1}, percorsi["Thor"]: {"id": 3}, percorsi["Avengers"]: {"id": 4}}, create=True))
        self.parole = [{"id": 7, "name": "parallel universe"}, {"id": 9, "name": "marvel cinematic universe (mcu)"}]
        self.serie = []
        def film(n, titolo, data):
            return {"id": n, "title": titolo, "release_date": data}
        def chiama(percorso, *a, **k):
            if percorso.endswith("/keywords"):
                if percorso.startswith("/tv/"):   # TMDB names them differently for the series
                    return {"results": self.parole if any(s["id"] == int(percorso.split("/")[2]) and s.get("mcu") for s in self.serie) else [{"id": 7, "name": "parallel universe"}]}
                return {"keywords": self.parole}
            if percorso == "/search/keyword":
                return {"results": [{"id": 9, "name": "marvel cinematic universe (mcu)"}]}
            if percorso.startswith("/tv/"):
                return next((dict(s, production_companies=[{"id": int(c)} for c in s.get("case", {"420"})]) for s in self.serie if s["id"] == int(percorso[4:])), {})
            if percorso == "/discover/tv":
                casa = str(k.get("with_companies", ""))
                return {"total_pages": 1, "results": [s for s in self.serie if ("with_keywords" not in k or s.get("mcu")) and (not casa or set(casa.split("|")) & s.get("case", {"420"}))]}
            if percorso == "/search/company":
                return {"results": [{"id": 420, "name": "Marvel Studios"}, {"id": 5, "name": "Marvel Television"}, {"id": 6, "name": "Not Marvel"}]}
            if percorso == "/discover/movie":
                self.assertEqual(k["with_keywords"], 9)
                return {"total_pages": 2, "results": [film(4, "Avengers", "2012-04-25"), film(1, "Iron Man", "2008-04-30")] if k["page"] == 1 else
                        [film(3, "Thor", "2011-04-21"), film(2, "Hulk", "2008-06-13"), film(5, "Secret", "")]}
            return {}
        self.applica(patch.object(tmdb, "chiama", chiama))
        self.applica(patch.object(tmdb, "attivo", lambda: True))

    def test_in_ordine_di_uscita_e_il_prossimo(self):
        visti.segna_film("Iron Man", True, 2008)
        iron = self.dati._id_film("Iron Man", 2008)
        g = self.dati.film(iron)["collegati"]
        self.assertEqual(g["nome"], "Marvel Cinematic Universe")
        from core import da_vedere
        hulk = next(p for p in g["parti"] if p["titolo"] == "Hulk")
        self.assertFalse(hulk["in_lista"])
        da_vedere.aggiungi(hulk["voce"])
        self.assertEqual([p["titolo"] for p in self.dati.film(iron)["collegati"]["parti"] if p["in_lista"]], ["Hulk"])
        self.assertEqual([(p["titolo"], p["hai"], p["visto"], p["questo"], p["prossimo"]) for p in g["parti"]],
                         [("Iron Man", True, True, True, False), ("Hulk", False, False, False, True), ("Thor", True, False, False, False), ("Avengers", True, False, False, False)])
        self.assertEqual(self.dati.film_dopo(iron)["film"], self.dati._id_film("Thor", 2011))   # only what is on the PC
        visti.segna_film("Avengers", True, 2012)
        self.assertEqual(self.dati.film_dopo(self.dati._id_film("Thor", 2011)), {})
        self.assertEqual(self.dati.film_dopo("sconosciuto"), {})

    def test_le_serie_stanno_al_loro_posto(self):
        """WandaVision comes after the movies before it: the owner follows the whole story in order."""
        self.serie = [{"id": 1, "name": "Agents", "first_air_date": "2010-09-24", "mcu": True}, {"id": 71, "name": "Dark", "first_air_date": "2011-12-01", "mcu": True}, {"id": 72, "name": "No date", "mcu": True}]
        iron, thor = self.dati._id_film("Iron Man", 2008), self.dati._id_film("Thor", 2011)
        def parti(quale=iron):
            return {p["titolo"]: p for p in self.dati.film(quale)["collegati"]["parti"]}
        p = parti()
        self.assertEqual(list(p), ["Iron Man", "Hulk", "Agents", "Thor", "Dark", "Avengers"])   # same number as a movie: both stay
        self.assertEqual([(p[n]["serie"], p[n]["hai"], p[n]["visto"], p[n]["tmdb"]) for n in ("Agents", "Dark")],
                         [(None, False, False, 1), (self.dati._id_serie(self.archivio.analisi[0]), True, False, 71)])
        dopo = self.dati.film_dopo(thor)
        self.assertEqual((dopo["film"], dopo["serie"], dopo["titolo"]), (None, p["Dark"]["serie"], "Dark"))
        visti.segna_episodi("Agents", 1, [1], True)   # seen and no longer on the PC
        visti.segna_episodi("Dark", 1, [1, 2], True)
        media.applica_visti(self.archivio.analisi)
        self.assertEqual([parti()[n]["visto"] for n in ("Agents", "Dark")], [True, True])
        self.assertEqual(self.dati.film_dopo(thor)["titolo"], "Avengers")

    def test_le_serie_di_un_altra_storia_a_parte(self):
        """Owner's rule: among the movies only the series tied to them; the other Marvel ones in a row of their own."""
        self.serie = [{"id": 10, "name": "Mutants", "first_air_date": "1992-10-31"}, {"id": 11, "name": "Loki", "first_air_date": "2010-01-01", "mcu": True},
                      {"id": 12, "name": "Inhumans", "first_air_date": "2017-09-01", "mcu": True, "case": {"5"}}, {"id": 13, "name": "Other house", "first_air_date": "2000-01-01", "case": {"6"}}]
        f = self.dati.film(self.dati._id_film("Iron Man", 2008))
        self.assertEqual([p["titolo"] for p in f["collegati"]["parti"] if p["tipo"] == "serie"], ["Loki"])
        self.assertEqual([p["titolo"] for p in f["altre"]["parti"]], ["Mutants", "Inhumans"])
        self.parole = [{"id": 9, "name": "dc extended universe (dceu)"}]
        f = self.dati.film(self.dati._id_film("Iron Man", 2008))
        self.assertEqual(([p["titolo"] for p in f["collegati"]["parti"] if p["tipo"] == "serie"], f["altre"]), (["Loki", "Inhumans"], None))

    def test_le_stesse_righe_da_ogni_titolo(self):
        """Owner, 29 Dec: the rows were only on the movies. The same group is seen from each of its members."""
        self.serie = [{"id": 10, "name": "Mutants", "first_air_date": "1992-10-31", "case": {"5"}}, {"id": 1, "name": "Loki", "first_air_date": "2010-01-01", "mcu": True},
                      {"id": 71, "name": "Dark", "first_air_date": "2011-12-01", "mcu": True}, {"id": 14, "name": "Elsewhere", "first_air_date": "2015-01-01", "case": {"77"}}]
        def nomi(r, k):
            return [(p["titolo"], p["questo"]) for p in (r.get(k) or {}).get("parti", [])]
        film = self.dati.film(self.dati._id_film("Iron Man", 2008))
        serie = self.dati.collegati("tv", "71")
        self.assertEqual([n for n, _ in nomi(serie, "collegati")], [n for n, _ in nomi(film, "collegati")])
        self.assertEqual([n for n, questo in nomi(serie, "collegati") if questo], ["Dark"])
        self.assertEqual([p["titolo"] for p in serie["collegati"]["parti"] if p["prossimo"]], ["Avengers"])
        # Loki and Iron Man have the same number on TMDB: only one of them is «this».
        self.assertEqual([n for n, questo in nomi(self.dati.collegati("tv", "1"), "collegati") if questo], ["Loki"])
        self.assertEqual([n for n, questo in nomi(film, "collegati") if questo], ["Iron Man"])
        self.assertEqual(self.dati.collegati("movie", "1")["collegati"], film["collegati"])   # a movie not on the PC has the same page
        # Another story of the same house: only its own row, and nothing for who has no part in it.
        altra = self.dati.collegati("tv", "10")
        self.assertEqual((altra.get("collegati"), nomi(altra, "altre")), (None, []))
        self.serie.append({"id": 12, "name": "Inhumans", "first_air_date": "2017-09-01", "case": {"6", "5"}})
        self.assertEqual(self.dati.collegati("tv", "10")["altre"]["parti"][0]["questo"], True)
        self.assertEqual(nomi(self.dati.collegati("tv", "12"), "altre"), [("Mutants", False), ("Inhumans", True)])
        self.assertEqual(self.dati.collegati("tv", "14"), {})
        for storto in (("tv", ""), ("tv", "71/../1"), ("person", "1"), ("tv", "٣")):
            self.assertEqual(self.dati.collegati(*storto), {})
        from core import tmdb
        with patch.object(tmdb, "saga", side_effect=RuntimeError), patch.object(tmdb, "dettagli_film", return_value={"saga": {"id": 3, "nome": "S"}}), self.assertLogs(level="ERROR"):
            self.assertTrue(self.dati.film(self.dati._id_film("Iron Man", 2008))["collegati"])   # one row that fails does not take the others
        with patch.object(tmdb, "universo", side_effect=RuntimeError), self.assertLogs(level="ERROR"):
            self.assertEqual(self.dati.collegati("tv", "71"), {})

    def test_un_tema_non_e_un_universo(self):
        self.parole = [{"id": 7, "name": "parallel universe"}, {"id": 8, "name": "shared universe"}]
        self.assertIsNone(self.dati.film(self.dati._id_film("Thor", 2011))["collegati"])


class SceltaTracce(unittest.TestCase):
    """Guardians of the Galaxy started in English, and foreign scenes had no subtitles."""
    def info(self, *audio, sub=()):
        return {"video": {"codec": "h264"}, "audio": [dict({"indice": i + 1, "codec": "ac3", "lingua": ""}, **a) for i, a in enumerate(audio)],
                "sottotitoli": [dict({"indice": 20 + i, "codec": "subrip", "lingua": "ita"}, **s) for i, s in enumerate(sub)]}

    def test_lingua_dell_audio(self):
        inglese, italiano, giapponese = {"lingua": "eng", "predefinito": True}, {"lingua": "ita"}, {"lingua": "jpn"}
        with patch("core.lingua.lingua_attiva", lambda: "it"):
            for info, chiesta, atteso in ((self.info(inglese, italiano), "", 2), (self.info(inglese, italiano), "eng", 1), (self.info(giapponese, inglese), "", 2),
                                          (self.info({"lingua": "eng"}, {"titolo": "Italiano 5.1"}), "", 2), (self.info({"lingua": "ita", "commento": True}, inglese), "", 2),
                                          (self.info(giapponese, giapponese), "ita", 1)):
                self.assertEqual(diretto.scegli_audio(info, chiesta)["indice"], atteso, (info, chiesta))
            self.assertEqual([a["preferita"] for a in diretto.nomi(self.info(inglese, italiano))["audio"]], [False, True])
        with patch("core.lingua.lingua_attiva", lambda: "en"):
            self.assertEqual(diretto.scegli_audio(self.info(italiano, inglese))["indice"], 2)

    def test_sottotitoli_delle_scene_straniere(self):
        ita, eng = {"lingua": "ita"}, {"lingua": "eng"}
        def quale(*sub, audio=ita, acceso=True):
            with patch("core.lingua.lingua_attiva", lambda: "it"), patch("core.impostazioni.carica", lambda: {"sottotitoli_forzati": acceso}):
                n = [s["predefinito"] for s in diretto.nomi(self.info(audio, sub=sub))["sottotitoli"]]
            return n.index(True) if True in n else None
        self.assertEqual(quale({"lingua": "eng", "forzati": True}, {}, {"forzati": True}), 2)
        self.assertEqual(quale({}, {"titolo": "Forced"}), 1)
        self.assertEqual(quale({"righe": 1400}, {"righe": 40}), 1)
        self.assertIsNone(quale({"righe": 1400}, {"righe": 1500}))
        self.assertIsNone(quale({"righe": 40}))                       # alone it could be a short episode
        self.assertIsNone(quale({"forzati": True}, audio=eng))        # English audio: Italian forced ones are not for it
        self.assertIsNone(quale({"forzati": True}, acceso=False))


class ProveIntervalli(unittest.TestCase):
    def test_intervalli(self):
        for testo, atteso in ((None, None), ("bytes=0-", (0, 99)), ("bytes=10-19", (10, 19)), ("bytes=90-500", (90, 99)), ("bytes=-10", (90, 99)),
                              ("bytes=100-", False), ("bytes=9-3", False), ("bytes=-", None), ("righe=1-2", None), ("bytes=1-2,5-6", None)):
            self.assertEqual(intervallo_file(testo, 100), atteso, testo)


class ProveServer(Preparazione):
    """The real HTTP server: resume, changed file, no access without the session."""
    def setUp(self):
        super().setUp()
        import urllib.request
        from core import ui_web
        self.server = ui_web.Server(SimpleNamespace(archivio_media=self.archivio, after=lambda _ms, f, *a: f(*a), _chiusura=None, ui=None))
        self.server.avvia()
        self.addCleanup(self.server.chiudi)
        self.rete = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self.req = urllib.request

    def chiedi(self, percorso, chiave=True, **intestazioni):
        url = f"http://127.0.0.1:{self.server.porta}{percorso}" + (f"&t={self.server.chiave}" if chiave else "")
        try:
            r = self.rete.open(self.req.Request(url, headers={k.replace("_", "-"): v for k, v in intestazioni.items()}), timeout=10)
        except self.req.HTTPError as e:
            r = e
        with r:
            return r.status, dict(r.headers), r.read()

    def test_scarico_riprendibile(self):
        with patch.object(self.server.dati, "percorso", return_value=str(self.film)):
            stato, h, dati = self.chiedi("/api/scarica?film=x")
            self.assertEqual((stato, len(dati), h["Accept-Ranges"]), (200, 1000, "bytes"))
            stato, h2, resto = self.chiedi("/api/scarica?film=x", Range="bytes=400-", If_Match=h["ETag"])
            self.assertEqual((stato, dati[:400] + resto, h2["Content-Range"]), (206, dati, "bytes 400-999/1000"))
            self.film.write_bytes(b"altro" * 300)
            os.utime(self.film, (1, 1))
            self.assertEqual(self.chiedi("/api/scarica?film=x", Range="bytes=400-", If_Match=h["ETag"])[0], 412)
            self.assertEqual(self.chiedi("/api/scarica?film=x", Range="bytes=9999-")[0], 416)

    def test_accesso_e_parametri(self):
        self.assertEqual(self.chiedi("/api/scarica?film=x", chiave=False)[0], 403)
        self.assertEqual(self.chiedi("/api/scarica?film=x&percorso=c:/segreto")[0], 400)
        self.assertEqual(self.chiedi("/api/scarica?film=non_esiste")[0], 404)
        for q in ("dispositivo=hevc&film=x", "dispositivo=h264,aac", "dispositivo=h264,aac&film=x&serie=y", "dispositivo=h264,aac&serie=y&st=1&ep=../2"):
            self.assertEqual(self.chiedi("/api/riproduci?" + q)[0], 400, q)


if __name__ == "__main__":
    unittest.main()
