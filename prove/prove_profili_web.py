"""Profili dalla grafica nuova: niente cambia prima di aver fermato i lavori; l'esito si vede al riavvio."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import aggiornamenti, impostazioni, profili, streaming, ui_web_pagine  # noqa: E402

P = ui_web_pagine.Pagine


class ProveProfiliWeb(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._env = patch.dict(os.environ, {"LOCALAPPDATA": self.tmp.name})
        self._env.start()
        impostazioni._cache.update({"firma": None, "dati": None})
        self.sara = profili.crea("Sara", "id-sara", "sara")
        profili.imposta_attivo("principale")

    def tearDown(self):
        self._env.stop()
        self.tmp.cleanup()

    def pagine(self, ferma=True):
        passi = []
        app = SimpleNamespace(after=lambda ms, f: passi.append(f),
                              prima_di_aggiornare=lambda: ferma)
        pag = SimpleNamespace(app=app, _job=lambda chiave, titolo, fn: (fn(lambda *a: None), {"ok": True})[1])
        pag._riavvia_dopo = lambda prepara, descr: P._riavvia_dopo(pag, prepara, descr)
        return pag, passi

    def test_riavvio_sicuro_blocca_riproduzione_e_richieste_duplicate(self):
        pag = P.__new__(P)
        passi = []
        pag.app = SimpleNamespace(guardando=True, ui=None, after=lambda ms, f: passi.append(f),
                                  prima_di_aggiornare=lambda: True, notifica=lambda *_: None)
        pag.lavori = ui_web_pagine.Lavori()
        with patch.object(streaming, "sta_guardando", return_value=False), \
                patch.object(aggiornamenti, "avvia_e_chiudi") as riapri:
            self.assertFalse(pag.a_riavvia_mycinema({})["ok"])
            self.assertEqual(passi, [])
            pag.app.guardando = False
            self.assertTrue(pag.a_riavvia_mycinema({})["ok"])
            self.assertFalse(pag.a_riavvia_mycinema({})["ok"])
            self.assertEqual(len(passi), 1)
            pag.app.guardando = True
            passi.pop()()
            riapri.assert_not_called()
            self.assertFalse(pag._riavvio_richiesto)
            pag.app.guardando = False
            self.assertTrue(pag.a_riavvia_mycinema({})["ok"])
            passi.pop()()
            riapri.assert_called_once()

    def test_cambio_profilo_dopo_aver_fermato_i_lavori(self):
        pag, passi = self.pagine()
        with patch.object(streaming, "verifica_profilo"), patch.object(aggiornamenti, "avvia_e_chiudi") as riapri:
            self.assertTrue(P.a_profilo_attiva(pag, {"id": self.sara["id"]})["ok"])
            self.assertEqual(profili.id_attivo(), "principale")        # ancora niente
            passi[0]()
        self.assertEqual(profili.id_attivo(), self.sara["id"])
        riapri.assert_called_once()
        profili.imposta_attivo("principale")
        self.assertTrue(impostazioni.carica()["esito_riavvio"]["ok"] if "esito_riavvio" in impostazioni.carica()
                        else True)

    def test_lavori_non_fermati_niente_cambio(self):
        pag, passi = self.pagine(ferma=False)
        with patch.object(streaming, "verifica_profilo"), patch.object(aggiornamenti, "avvia_e_chiudi") as riapri:
            P.a_profilo_attiva(pag, {"id": self.sara["id"]})
            passi[0]()
        riapri.assert_not_called()
        self.assertEqual(profili.id_attivo(), "principale")

    def test_credenziali_non_valide_rifiutate_subito(self):
        pag, passi = self.pagine()
        with patch.object(streaming, "verifica_profilo", side_effect=RuntimeError("password errata")):
            r = P.a_profilo_attiva(pag, {"id": self.sara["id"]})
        self.assertFalse(r["ok"])
        self.assertEqual(passi, [])

    def test_profilo_sconosciuto(self):
        pag, _ = self.pagine()
        self.assertFalse(P.a_profilo_attiva(pag, {"id": "../x"})["ok"])

    def test_crea_richiede_tutti_i_campi(self):
        pag, _ = self.pagine()
        self.assertFalse(P.a_profilo_crea(pag, {"nome": "A", "utente": "", "password": "x"})["ok"])

    def test_esito_al_riavvio_quando_qualcosa_fallisce(self):
        pag, passi = self.pagine()
        with patch.object(aggiornamenti, "avvia_e_chiudi") as riapri:
            P._riavvia_dopo(pag, lambda: (_ for _ in ()).throw(RuntimeError("disco pieno")), "spostamento dati")
            passi[0]()
        riapri.assert_called_once()                                   # riapre comunque
        esito = impostazioni.carica()["esito_riavvio"]
        self.assertFalse(esito["ok"])
        self.assertIn("disco pieno", esito["testo"])
        P.a_esito_riavvio_letto(pag, {})
        self.assertIsNone(impostazioni.carica().get("esito_riavvio"))

    def test_f25_06_azione_salvataggio_fallito_e_retry(self):
        impostazioni.imposta("sfondo", True)
        percorso = Path(impostazioni._file())
        originale = percorso.read_bytes()
        sostituisci = os.replace

        def fallisce_solo_pubblicazione(src, dst):
            if Path(dst) == percorso:
                raise OSError("synthetic disk failure")
            return sostituisci(src, dst)

        richiesta = {"chiave": "sfondo", "valore": False}
        with patch.object(impostazioni.os, "replace", side_effect=fallisce_solo_pubblicazione):
            # The HTTP boundary converts an exception to failure; no successful
            # action response may be generated when publication fails.
            with self.assertRaisesRegex(OSError, "synthetic disk failure"):
                P.a_imposta(None, richiesta)
        self.assertEqual(percorso.read_bytes(), originale)
        self.assertFalse(Path(str(percorso) + ".tmp").exists())
        impostazioni._cache.update({"firma": None, "dati": None})
        self.assertTrue(impostazioni.carica()["sfondo"])
        self.assertTrue(P.a_imposta(None, richiesta)["ok"])
        impostazioni._cache.update({"firma": None, "dati": None})
        self.assertFalse(impostazioni.carica()["sfondo"])

    def test_f25_06_revoca_concorrente_con_preferenze(self):
        import concurrent.futures
        import threading
        impostazioni.imposta("sfondo", True)
        impostazioni.aggiorna_sessioni_web(lambda _: {"revocata": {"scadenza": 100}})
        vecchio = impostazioni.carica()
        partenza = threading.Barrier(2, timeout=5)

        def cambia_preferenza():
            partenza.wait()
            return P.a_imposta(None, {"chiave": "sfondo", "valore": False})

        def revoca():
            partenza.wait()
            return impostazioni.aggiorna_sessioni_web(lambda _: {"nuova": {"scadenza": 200}})

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            azione = pool.submit(cambia_preferenza)
            sessioni = pool.submit(revoca)
            self.assertTrue(azione.result(timeout=10)["ok"])
            sessioni.result(timeout=10)
        impostazioni._cache.update({"firma": None, "dati": None})
        salvate = impostazioni.carica()
        self.assertFalse(salvate["sfondo"])
        self.assertEqual(salvate["web_sessioni"], {"nuova": {"scadenza": 200}})
        # A retry from the earlier settings snapshot cannot restore a revoked session.
        vecchio["sfondo"] = False
        vecchio["tema"] = "Chiaro"
        impostazioni.salva(vecchio)
        impostazioni._cache.update({"firma": None, "dati": None})
        salvate = impostazioni.carica()
        self.assertEqual(salvate["tema"], "Chiaro")
        self.assertFalse(salvate["sfondo"])
        self.assertEqual(salvate["web_sessioni"], {"nuova": {"scadenza": 200}})

    def test_migrazione_senza_cartella_backup(self):
        pag, passi = self.pagine()
        from core import backup
        with patch.object(backup, "destinazione", return_value=None):
            self.assertFalse(P.a_profilo_migra(pag, {})["ok"])
        self.assertEqual(passi, [])


if __name__ == "__main__":
    unittest.main()
