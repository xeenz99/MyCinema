"""Prove delle callback UI dopo la chiusura."""
import os
import sys
import threading
import unittest
from unittest import mock

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(QUI))

from core.ciclo_vita import programma, programma_timer, annulla_timer, avvia_thread, attendi_thread
from core import streaming, aggiornamenti, media, notifiche_tel
from core import ui_web, fuori_casa, sfondo, osserva, raccolta, attivita
from ui import pagine_media
from ui.pagine_media import _programma_pagina, avvia_guardiano_streaming


class WidgetFinto:
    def __init__(self, esistente=True, errore=None):
        self.esistente = esistente
        self.errore = errore
        self.callback = None
        self.chiamate = 0

    def winfo_exists(self):
        return self.esistente

    def after(self, millisecondi, callback):
        self.chiamate += 1
        if self.errore:
            raise self.errore
        self.callback = callback
        return "after-id"


class AppFinto:
    def __init__(self):
        self._chiusura = threading.Event()
        self.pagine = {}
        self.callback = None

    def after(self, millisecondi, funzione):
        self.callback = funzione
        return "after-id"

    def winfo_exists(self):
        return True


class ProvePendentiRaccolta(unittest.TestCase):
    def test_phone_ignore_rejected_at_mutation_is_not_counted(self):
        app = AppFinto()
        pagina = WidgetFinto()
        pagina.mostra = mock.Mock()
        app.pagine["raccolta"] = pagina
        voce = {"sorgente": "episode.mkv", "revisione": "rev"}
        with (mock.patch.object(raccolta.impostazioni, "carica", return_value={
                    "racc_da_confermare": {"code": voce}}),
              mock.patch.object(raccolta.impostazioni, "imposta"),
              mock.patch.object(raccolta, "stato", return_value={
                    "da_controllare": {"episode.mkv": voce}}),
              mock.patch.object(raccolta, "ignora", return_value=False) as ignore):
            self.assertEqual(raccolta.gestisci_risposte(["racc:no:code"], app=app), 0)
            ignore.assert_called_once_with(voce, verifica_revisione=True)
        self.assertIsNone(getattr(pagina, "callback", None))

    def test_atomic_rename_rejects_replaced_pending_revision(self):
        old = {"sorgente": "episode.mkv", "rel": "episode.mkv", "revisione": "old"}
        current = dict(old, revisione="new")
        with (mock.patch.object(raccolta, "stato", return_value={
                    "da_controllare": {"episode.mkv": current}}),
              mock.patch.object(raccolta.catalogo, "analizza", return_value={"serie": "old name"}) as analyze,
              mock.patch.object(raccolta.catalogo, "correzioni", return_value={"serie": {}}),
              mock.patch.object(raccolta.catalogo, "salva_correzioni") as save):
            self.assertFalse(raccolta.rinomina_serie(old, "new name", verifica_revisione=True))
            analyze.assert_not_called()
            save.assert_not_called()
            self.assertTrue(raccolta.rinomina_serie(current, "new name", verifica_revisione=True))
            save.assert_called_once()

    def test_atomic_ignore_rejects_replaced_pending_revision(self):
        old = {"sorgente": "episode.mkv", "revisione": "old"}
        current = dict(old, revisione="new")
        state = {"da_controllare": {"episode.mkv": current}, "ignorati": []}
        with mock.patch.object(raccolta, "stato", return_value=state), \
                mock.patch.object(raccolta, "salva_stato") as save:
            self.assertFalse(raccolta.ignora(old, verifica_revisione=True))
            self.assertEqual(state["da_controllare"]["episode.mkv"], current)
            self.assertEqual(state["ignorati"], [])
            save.assert_not_called()
            self.assertTrue(raccolta.ignora(current, verifica_revisione=True))
            self.assertEqual(state["da_controllare"], {})
            save.assert_called_once()

    def test_pending_notification_link_requires_safe_enabled_https(self):
        app = mock.Mock()
        app.ui.httpd_tel = True
        settings = {"web_telefono": True, "web_tailscale_https": True}
        with mock.patch.object(raccolta.impostazioni, "carica", return_value=settings):
            app.ui.tailscale_stato.return_value = {"nome_https": "https://pc.example.ts.net/"}
            self.assertEqual(raccolta._link_pendenti_telefono(app),
                             "https://pc.example.ts.net/#/raccolta")
            for url in ("http://pc.example.ts.net", "https://user:secret@pc.example.ts.net",
                        "https://pc.example.ts.net/?pin=1234", "https://pc.example.ts.net/#token"):
                app.ui.tailscale_stato.return_value = {"nome_https": url}
                self.assertIsNone(raccolta._link_pendenti_telefono(app))
            app.ui.tailscale_stato.return_value = {"nome_https": "https://pc.example.ts.net"}
            settings["web_telefono"] = False
            self.assertIsNone(raccolta._link_pendenti_telefono(app))

    def test_phone_ignore_refreshes_pending_view(self):
        app = AppFinto()
        pagina = WidgetFinto()
        pagina.mostra = mock.Mock()
        app.pagine["raccolta"] = pagina
        voce = {"sorgente": "episode.mkv", "revisione": "rev"}
        with mock.patch.object(raccolta.impostazioni, "carica", return_value={
                "racc_da_confermare": {"code": voce}}), \
                mock.patch.object(raccolta.impostazioni, "imposta"), \
                mock.patch.object(raccolta, "stato", return_value={
                    "da_controllare": {"episode.mkv": voce}}), \
                mock.patch.object(raccolta, "ignora", return_value=True) as ignora:
            self.assertEqual(raccolta.gestisci_risposte(["racc:no:code"], app=app), 1)
        ignora.assert_called_once_with(voce, verifica_revisione=True)
        self.assertIsNotNone(pagina.callback)
        pagina.callback()
        pagina.mostra.assert_called_once()


    def test_stale_phone_decision_does_not_refresh_or_ignore(self):
        app = AppFinto()
        pagina = WidgetFinto()
        pagina.mostra = mock.Mock()
        app.pagine["raccolta"] = pagina
        old = {"sorgente": "episode.mkv", "revisione": "old"}
        current = dict(old, revisione="new")
        with mock.patch.object(raccolta.impostazioni, "carica", return_value={
                "racc_da_confermare": {"code": old}}), \
                mock.patch.object(raccolta.impostazioni, "imposta"), \
                mock.patch.object(raccolta, "stato", return_value={
                    "da_controllare": {"episode.mkv": current}}), \
                mock.patch.object(raccolta, "ignora") as ignora:
            self.assertEqual(raccolta.gestisci_risposte(["racc:no:code"], app=app), 0)
        ignora.assert_not_called()
        self.assertIsNone(pagina.callback)


    def test_pending_records_survive_state_reload(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "raccolta.json")
            with mock.patch.object(raccolta, "_file_stato", return_value=path):
                state = raccolta.stato(strict=True)
                pending = {str(i): {"sorgente": str(i), "revisione": "rev-" + str(i),
                                    "richiede_verifica": True} for i in range(75)}
                state["da_controllare"] = pending
                state["storico"] = [{"nuovo": "completed.mkv"}]
                raccolta.salva_stato(state)
                state["da_controllare"].clear()
                restored = raccolta.stato(strict=True)
                self.assertEqual(len(restored["da_controllare"]), 75)
                self.assertEqual(restored["da_controllare"]["74"]["revisione"], "rev-74")
                self.assertTrue(restored["da_controllare"]["74"]["richiede_verifica"])
                self.assertEqual(restored["storico"], [{"nuovo": "completed.mkv"}])

    def test_web_pending_projection_keeps_all_existing_records(self):
        from core import ui_web_pagine
        pending = {str(i): {"sorgente": str(i), "rel": str(i),
                           "revisione": "rev-" + str(i)} for i in range(101)}
        page = mock.Mock(doppioni=None)
        page.lavori.in_corso.return_value = False
        with (mock.patch.object(raccolta, "stato", return_value={
                    "da_controllare": pending, "storico": [{"nuovo": "completed.mkv"}]}),
              mock.patch.object(raccolta, "destinazione", return_value=""),
              mock.patch.object(raccolta, "destinazione_scelta", return_value=False),
              mock.patch.object(raccolta, "cartelle", return_value=[]),
              mock.patch.object(raccolta, "suggerite", return_value=[]),
              mock.patch.object(raccolta, "confermabile", return_value=False),
              mock.patch.object(raccolta, "in_corso", return_value=False),
              mock.patch.object(ui_web_pagine, "cartella_media", return_value=""),
              mock.patch.object(ui_web_pagine.impostazioni, "carica", return_value={}),
              mock.patch.object(ui_web_pagine.os.path, "exists", side_effect=lambda p: p != "100")):
            result = ui_web_pagine.Pagine.p_raccolta(page, {})
        self.assertEqual(len(result["dubbi"]), 100)
        self.assertEqual({v["revisione"] for v in result["dubbi"]},
                         {"rev-" + str(i) for i in range(100)})
        self.assertTrue(all(not v["confermabile"] for v in result["dubbi"]))
        self.assertEqual(result["storico"][0]["nuovo"], "completed.mkv")

    def test_pending_view_displays_more_than_sixty_entries(self):
        pagina = mock.Mock()
        pagina.winfo_exists.return_value = True
        pending = {str(i): {"sorgente": str(i), "rel": str(i)}
                   for i in range(75)}
        with mock.patch.object(raccolta, "stato", return_value={
                "da_controllare": pending, "storico": []}), \
                mock.patch.object(raccolta, "destinazione", return_value=""), \
                mock.patch.object(raccolta, "destinazione_scelta", return_value=False), \
                mock.patch.object(raccolta, "cartelle", return_value=[]), \
                mock.patch.object(raccolta, "suggerite", return_value=[]), \
                mock.patch.object(pagine_media, "cartella_media", return_value=""), \
                mock.patch.object(pagine_media.os.path, "exists", return_value=True), \
                mock.patch.object(pagine_media, "svuota"), \
                mock.patch.object(pagine_media, "card"), \
                mock.patch.object(pagine_media, "etichetta"), \
                mock.patch.object(pagine_media, "pillola") as pillola, \
                mock.patch.object(pagine_media, "bottone_c"), \
                mock.patch.object(pagine_media.ctk, "CTkFrame"):
            pagine_media.PaginaRaccolta.mostra(pagina)
        self.assertEqual(pagina._riga_dubbio.call_count, 75)
        self.assertEqual(pillola.call_args.args[1], "75")


class ProveArrestoWebRaccolta(unittest.TestCase):
    def test_web_job_is_registered_and_blocks_shutdown_until_finished(self):
        from core.ui_web_pagine import Lavori
        from core.ciclo_vita import arresto_thread_completo
        app = AppFinto()
        lavori = Lavori(app)
        avviato, sblocca = threading.Event(), threading.Event()

        def run(log):
            avviato.set()
            sblocca.wait(3)
            return "Fatto"

        try:
            self.assertTrue(lavori.avvia("raccolta", "Raccolta", run))
            self.assertTrue(avviato.wait(1))
            self.assertTrue(any(t.name == "web-raccolta" for t in app._thread_lavori))
            app._chiusura.set()
            self.assertFalse(arresto_thread_completo(app, timeout=0.01))
            nuovo = mock.Mock()
            self.assertFalse(lavori.avvia("altro", "Altro", nuovo))
            nuovo.assert_not_called()
        finally:
            sblocca.set()
        self.assertTrue(arresto_thread_completo(app, timeout=1))
        self.assertFalse(lavori.in_corso("raccolta"))

    def test_web_job_launch_failure_does_not_leave_busy_entry(self):
        from core import ciclo_vita
        from core.ui_web_pagine import Lavori
        app = AppFinto()
        lavori = Lavori(app)
        run = mock.Mock()
        with mock.patch.object(ciclo_vita, "avvia_thread", return_value=None):
            self.assertFalse(lavori.avvia("raccolta", "Raccolta", run))
        self.assertFalse(lavori.in_corso("raccolta"))
        run.assert_not_called()

    def test_synchronous_http_action_blocks_shutdown_and_rejects_late_request(self):
        from core import ciclo_vita
        app = AppFinto()
        server = object.__new__(ui_web.Server)
        server.app = app
        admitted, release = threading.Event(), threading.Event()
        result = []
        def mutate(*args):
            admitted.set()
            release.wait(3)
            return {"ok": True}
        server._azione = mock.Mock(side_effect=mutate)
        thread = threading.Thread(target=lambda: result.append(server.azione("/api/fai", {})))
        thread.start()
        try:
            self.assertTrue(admitted.wait(1))
            self.assertIn(thread, app._thread_lavori)
            app._chiusura.set()
            self.assertFalse(ciclo_vita.arresto_thread_completo(app, timeout=0.01))
            self.assertFalse(server.azione("/api/fai", {})["ok"])
            server._azione.assert_called_once()
        finally:
            release.set()
            thread.join(1)
        self.assertEqual(result, [{"ok": True}])
        self.assertTrue(ciclo_vita.arresto_thread_completo(app, timeout=0.1))

    def test_undo_rejects_stale_same_name_and_wrong_profile_revision(self):
        from core import profili, ui_web_pagine
        page = object.__new__(ui_web_pagine.Pagine)
        page.app = AppFinto()
        page.dati = mock.Mock()
        first = {"nuovo": "same.mkv", "a": "original-one", "da": "source-one"}
        second = dict(first, a="original-two", da="source-two")
        ctx = ("principale", 1)
        revision = ui_web_pagine._revisione_storico_raccolta(first, ctx)
        body = {"i": 0, "nuovo": "same.mkv", "revisione": revision}
        with (mock.patch.object(profili, "contesto_attivo", return_value=ctx) as profile,
              mock.patch.object(raccolta, "stato", return_value={"storico": [first, second]}) as state,
              mock.patch.object(raccolta, "annulla") as undo):
            self.assertFalse(page.a_raccolta_annulla(body)["ok"])
            state.return_value = {"storico": [first]}
            self.assertFalse(page.a_raccolta_annulla(dict(body, revisione="è"))["ok"])
            self.assertFalse(page.a_raccolta_annulla(dict(body, revisione=None))["ok"])
            profile.return_value = ("other", 2)
            self.assertFalse(page.a_raccolta_annulla(body)["ok"])
            profile.return_value = ("principale", 3)
            self.assertFalse(page.a_raccolta_annulla(body)["ok"])
            undo.assert_not_called()
            profile.return_value = ctx
            self.assertTrue(page.a_raccolta_annulla(body)["ok"])
            undo.assert_called_once_with(first, stop=page.app._chiusura, app=page.app)


class ProveNuovoTentativoChiusura(unittest.TestCase):
    def prova_arresto(self, secondo_esito, salvataggio=True):
        # Esegue il metodo reale senza importare MyCinema e avviare la migrazione.
        import ast
        import logging
        from pathlib import Path
        from types import SimpleNamespace
        from core import ciclo_vita

        sorgente = (Path(QUI).parent / "MyCinema.py").read_text(encoding="utf-8")
        metodo = next(n for n in ast.walk(ast.parse(sorgente))
                      if isinstance(n, ast.FunctionDef) and n.name == "_ferma_lavori")
        salva = mock.Mock(return_value={"ok": salvataggio})
        spazio = dict(ciclo_vita=ciclo_vita, logging=logging, sfondo=mock.Mock(),
                      chiudi_lavori_media=mock.Mock(return_value=True),
                      archivio_db=SimpleNamespace(salva_tutti=salva))
        exec(compile(ast.Module(body=[metodo], type_ignores=[]), "MyCinema.py", "exec"), spazio)
        ferma = spazio["_ferma_lavori"]
        app = AppFinto()
        app._sentinella_stop = threading.Event()
        app.osservatore_raccolta = mock.Mock()
        app.osservatore_raccolta.chiudi.side_effect = [False, secondo_esito]
        with self.assertLogs(level="ERROR"):
            self.assertFalse(ferma(app))
        salva.assert_not_called()
        esito = ferma(app)
        self.assertEqual(salva.call_count, int(secondo_esito))
        return esito

    def test_osservatore_lento_non_blocca_il_secondo_tentativo(self):
        self.assertTrue(self.prova_arresto(True))

    def test_osservatore_attivo_impedisce_ancora_la_chiusura(self):
        self.assertFalse(self.prova_arresto(False))

    def test_salvataggio_fallito_impedisce_ancora_la_chiusura(self):
        with self.assertLogs(level="ERROR"):
            self.assertFalse(self.prova_arresto(True, salvataggio=False))


class ProveDiagnosticaGiro(unittest.TestCase):
    def test_phase_is_persisted_before_navigation_and_after_return(self):
        import ast
        import tempfile
        from pathlib import Path
        sorgente = (Path(QUI).parent / "MyCinema.py").read_text(encoding="utf-8")
        metodo = next(n for n in ast.parse(sorgente).body
                      if isinstance(n, ast.FunctionDef) and n.name == "giro_di_prova")
        spazio = dict(os=os, sys=sys)
        exec(compile(ast.Module(body=[metodo], type_ignores=[]), "MyCinema.py", "exec"), spazio)
        app = mock.Mock()
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"MYCINEMA_FOTO_RAPIDO": "1"}):
            fasi = Path(d) / "fasi.txt"
            def naviga(_):
                self.assertIn("1:pagina:start", fasi.read_text(encoding="utf-8"))
                self.assertNotIn("returned", fasi.read_text(encoding="utf-8"))
            app.vai.side_effect = naviga
            spazio["giro_di_prova"](app, d)
            passo = app.after.call_args.args[1]
            passo()
            self.assertIn("1:pagina:returned", fasi.read_text(encoding="utf-8"))
            # Close the real error stream captured by the callback.
            next(c.cell_contents for c in app.report_callback_exception.__closure__
                 if hasattr(c.cell_contents, "close")).close()


class ProveCicloVita(unittest.TestCase):
    def test_annulla_ui_worker_error_and_shutdown(self):
        for errore, chiudi in ((None, False), (OSError("collision"), False),
                               (None, True)):
            pagina = mock.Mock()
            pagina.app = AppFinto()
            pagina.app.stato = mock.Mock()
            pagina.lavorando = False
            pagina.winfo_exists.return_value = True
            with (mock.patch.object(pagine_media.ciclo_vita, "avvia_thread") as avvia,
                  mock.patch.object(raccolta, "annulla", side_effect=errore) as annulla,
                  mock.patch.object(pagine_media.messagebox, "showerror") as dialogo,
                  mock.patch.object(pagine_media, "archivio")):
                op = {"nuovo": "episode.mkv"}
                pagine_media.PaginaRaccolta._annulla(pagina, op)
                annulla.assert_not_called()
                pagine_media.PaginaRaccolta._annulla(pagina, op)
                avvia.assert_called_once()
                avvia.call_args.args[2]()
                annulla.assert_called_once_with(op, stop=pagina.app._chiusura, app=pagina.app)
                callback = pagina.after.call_args.args[1]
                if chiudi:
                    pagina.app._chiusura.set()
                callback()
                self.assertEqual(dialogo.call_count, int(errore is not None and not chiudi))
                self.assertEqual(pagina.app.stato.call_count, int(errore is None and not chiudi))
                self.assertEqual(pagina.mostra.call_count, int(not chiudi))

    def test_raccolta_occupata_libera_pagina_e_mostra_motivo(self):
        from core import coordinatore
        pagina = mock.Mock()
        pagina.app = AppFinto()
        pagina.lavorando = False
        pagina._finito = lambda fatti, errore: pagine_media.PaginaRaccolta._finito(
            pagina, fatti, errore)
        with (mock.patch.object(pagine_media.ciclo_vita, "avvia_thread") as avvia,
              mock.patch.object(raccolta, "_raccogli") as giro):
            with coordinatore.lavoro("Backup: simulated"):
                pagine_media.PaginaRaccolta._lavora(
                    pagina, lambda: raccolta.raccogli("dest", app=pagina.app,
                                                      stop=pagina.app._chiusura),
                    "Cerco file nuovi")
                avvia.assert_called_once()
                self.assertTrue(pagina.lavorando)
                with self.assertLogs(level="ERROR"):
                    avvia.call_args.args[2]()
                giro.assert_not_called()
            # Run the deferred callback after the worker's exception scope ended.
            pagina.after.call_args.args[1]()
            self.assertFalse(pagina.lavorando)
            pagina.l_stato.configure.assert_called_with(
                text="Errore: Riprova più tardi: Backup: simulated")
            pagina.mostra.assert_called_once()

    def test_notifica_non_invia_se_app_chiusa(self):
        stop = threading.Event()
        stop.set()
        with mock.patch.object(notifiche_tel, "attive", return_value=True), \
             mock.patch.object(notifiche_tel.urllib.request, "urlopen") as urlopen:
            self.assertFalse(notifiche_tel.invia("Titolo", "Testo", stop=stop))
            self.assertFalse(notifiche_tel.invia_con_pulsanti("Titolo", "Testo", [("Ok", "ok")], stop=stop))
        urlopen.assert_not_called()

    def test_controllo_disco_termina_powershell_quando_app_si_chiude(self):
        stop = threading.Event()
        class ProcessoFinto:
            def __init__(self):
                self.terminato = False
                self.stdout = None
                self.stderr = None
            def poll(self):
                if not self.terminato:
                    stop.set()
                    return None
                return 0
            def terminate(self):
                self.terminato = True
            def wait(self, timeout=None):
                self.terminato = True
                return 0
            def kill(self):
                self.terminato = True
        processo = ProcessoFinto()
        with (mock.patch("sys.platform", "win32"),
              mock.patch("subprocess.Popen", return_value=processo)):
            self.assertEqual(attivita.chi_usa_il_disco(stop=stop), [])
        self.assertTrue(processo.terminato)

    def test_notifica_usa_worker_registrato_nell_app(self):
        app = AppFinto()
        iniziato = threading.Event()
        sblocca = threading.Event()
        thread = notifiche_tel._avvia(lambda: (iniziato.set(), sblocca.wait(2)), app, app._chiusura)
        self.assertTrue(iniziato.wait(1))
        self.assertIn(thread, app._thread_lavori)
        sblocca.set()
        thread.join(1)
        self.assertNotIn(thread, app._thread_lavori)

    def test_raccolta_da_telefono_usa_worker_registrato(self):
        app = AppFinto()
        iniziato = threading.Event()
        sblocca = threading.Event()
        voce = {"nuovo": True, "sorgente": "file-origine", "revisione": "rev"}
        stato = {"da_controllare": {"file-origine": voce}}
        with (mock.patch.object(raccolta.impostazioni, "carica", return_value={"racc_da_confermare": {"codice": {"sorgente": "file-origine", "revisione": "rev"}}}),
              mock.patch.object(raccolta.impostazioni, "imposta"),
              mock.patch.object(raccolta, "stato", return_value=stato),
              mock.patch.object(raccolta, "conferma", side_effect=lambda v, stop=None, app=None: (iniziato.set(), sblocca.wait(2), [v])[2]) as conferma):
            self.assertEqual(raccolta.gestisci_risposte(["racc:ok:codice"], app=app, stop=app._chiusura), 1)
            thread = next(t for t in app._thread_lavori if t.name == "raccolta-telefono")
            self.assertTrue(iniziato.wait(1))
            conferma.assert_called_once_with(voce, stop=app._chiusura, app=app)
            self.assertIn(thread, app._thread_lavori)
            sblocca.set()
            thread.join(1)
            self.assertNotIn(thread, app._thread_lavori)

    def test_home_raccolta_accodata_per_file_e_non_dopo_chiusura(self):
        app = AppFinto()
        callback = []
        app.after = lambda ms, fn: callback.append(fn)
        with mock.patch.object(pagine_media, "archivio") as arc:
            pagine_media.accoda_home_raccolta(app, [{"destinazione": "uno.mkv"}])
            pagine_media.accoda_home_raccolta(app, [{"destinazione": "due.mkv"}])
            self.assertEqual(len(callback), 2)
            arc.assert_not_called()  # il worker non chiama direttamente la UI
            callback[0]()
            arc.return_value.carica.assert_called_once_with()
            callback[1]()
            self.assertEqual(arc.return_value.carica.call_count, 2)
            pagine_media.accoda_home_raccolta(app, [{"destinazione": "tre.mkv"}])
            app._chiusura.set()
            callback[2]()
            pagine_media.accoda_home_raccolta(app, [{"destinazione": "quattro.mkv"}])
            self.assertEqual(len(callback), 3)
            self.assertEqual(arc.return_value.carica.call_count, 2)

    def test_raccolta_web_refresh_prima_della_fine_del_job(self):
        from core.ui_web_pagine import Pagine
        pagine = object.__new__(Pagine)
        pagine.app = AppFinto()
        callback = []
        pagine.app.after = lambda ms, fn: callback.append(fn)
        pagine._job = lambda gruppo, titolo, fn: fn(lambda _: None)
        v1, v2 = {"destinazione": "uno.mkv"}, {"destinazione": "due.mkv"}

        def core(log, dopo):
            dopo([v1])
            self.assertEqual(len(callback), 1)
            dopo([v2])
            self.assertEqual(len(callback), 2)
            return [v1, v2]

        with mock.patch.object(pagine_media, "archivio") as arc, \
                mock.patch.object(pagine_media, "dopo_raccolta") as finale:
            self.assertIn("2 file", pagine._raccogli(core, "Raccolta"))
            self.assertEqual(len(callback), 3)
            for fn in callback:
                fn()
            self.assertEqual(arc.return_value.carica.call_count, 2)
            finale.assert_called_once_with(pagine.app, [v1, v2], avvisa=False)

    def test_server_web_chiude_server_e_thread(self):
        server = object.__new__(ui_web.Server)
        httpd = mock.Mock()
        server.httpd = httpd
        thread = mock.Mock()
        thread.is_alive.return_value = False
        server._thread_server = thread
        server.porta = 12345
        server.chiave = "chiave-temporanea"
        self.assertTrue(server.chiudi())
        httpd.shutdown.assert_called_once_with()
        httpd.server_close.assert_called_once_with()
        thread.join.assert_called_once_with(timeout=2)
        self.assertIsNone(server.httpd)
        self.assertIsNone(server.porta)
        self.assertNotEqual(server.chiave, "chiave-temporanea")

    def test_server_web_chiusura_idempotente(self):
        server = object.__new__(ui_web.Server)
        server.httpd = None
        server._thread_server = None
        self.assertTrue(server.chiudi())
        self.assertTrue(server.chiudi())

    def test_server_web_se_thread_non_si_ferma_segnala_errore(self):
        server = object.__new__(ui_web.Server)
        httpd = mock.Mock()
        server.httpd = httpd
        thread = mock.Mock()
        thread.is_alive.return_value = True
        server._thread_server = thread
        self.assertFalse(server.chiudi())
        httpd.shutdown.assert_called_once_with()
        httpd.server_close.assert_called_once_with()

    def test_chiusura_ferma_la_coda_locandine(self):
        class PoolFinto:
            def __init__(self):
                self.chiusure = []

            def shutdown(self, **kwargs):
                self.chiusure.append(kwargs)

        pool = PoolFinto()
        pagine_media._locandine_stop.clear()
        pagine_media._pool_locandine = pool
        try:
            self.assertTrue(pagine_media.chiudi_lavori_media(timeout=0.1))
            self.assertTrue(pagine_media.chiudi_lavori_media(timeout=0.1))
            self.assertTrue(pagine_media._locandine_stop.is_set())
            self.assertEqual(pool.chiusure, [{"wait": False, "cancel_futures": True},
                                             {"wait": False, "cancel_futures": True}])
        finally:
            pagine_media._pool_locandine = None
            pagine_media._locandine_futures.clear()
            pagine_media._locandine_stop.clear()

    def test_chiusura_attende_worker_locandine_e_segnala_timeout(self):
        from concurrent.futures import Future
        futuro = Future()
        pagine_media._locandine_stop.clear()
        pagine_media._locandine_futures = {futuro}
        pagine_media._pool_locandine = None
        try:
            self.assertFalse(pagine_media.chiudi_lavori_media(timeout=0.01))
            futuro.set_result(None)
            self.assertTrue(pagine_media.chiudi_lavori_media(timeout=0.1))
        finally:
            pagine_media._locandine_futures.clear()
            pagine_media._locandine_stop.clear()

    def test_locandina_non_accoda_lavori_dopo_chiusura(self):
        class Widget:
            def __init__(self):
                self.bind_chiamate = 0

            def bind(self, *args, **kwargs):
                self.bind_chiamate += 1

        widget = Widget()
        pagine_media._locandine_stop.set()
        pagine_media._pool_locandine = None
        try:
            pagine_media.mostra_locandina(widget, "https://example.invalid/locandina.jpg")
            self.assertIsNone(pagine_media._pool_locandine)
            self.assertEqual(widget.bind_chiamate, 0)
        finally:
            pagine_media._locandine_stop.clear()

    def test_crea_saghe_non_avvia_lavoro_se_app_chiusa(self):
        app = AppFinto()
        app._chiusura.set()
        with mock.patch.object(pagine_media, "archivio") as archivio_mock, \
             mock.patch.object(pagine_media.threading, "Thread") as thread_mock:
            pagine_media.crea_saghe(app)
        archivio_mock.assert_not_called()
        thread_mock.assert_not_called()

    def test_crea_saghe_non_aggiorna_ui_dopo_chiusura(self):
        app = AppFinto()
        app.stati = []
        app.stato = lambda testo: app.stati.append(testo)
        class ArchivioFinto:
            film = ["film"]

        def accoda_e_chiudi(ms, callback):
            app.callback = callback
            app._chiusura.set()
            return "after-id"

        app.after = accoda_e_chiudi
        with mock.patch.object(pagine_media, "archivio", return_value=ArchivioFinto()), \
             mock.patch.object(pagine_media.tmdb, "attivo", return_value=True), \
             mock.patch.object(pagine_media.impostazioni, "carica", return_value={"jellyfin_token": "token"}), \
             mock.patch("core.streaming.crea_collezioni", return_value=2), \
             mock.patch.object(pagine_media.media, "saghe_libreria", return_value=["saga"]), \
             mock.patch.object(pagine_media.threading, "Thread") as thread_mock:
            thread_mock.return_value.start.side_effect = lambda: thread_mock.call_args.kwargs["target"]()
            pagine_media.crea_saghe(app)
        self.assertIsNotNone(app.callback)
        app.callback()
        self.assertEqual(app.stati, [])


    def test_precisione_sigle_non_avvia_rete_se_chiuso(self):
        stop = threading.Event()
        stop.set()
        with mock.patch.object(streaming, "_token") as token:
            with self.assertRaises(InterruptedError):
                streaming.precisione_sigle(stop=stop)
        token.assert_not_called()

    def test_verifica_nomi_non_avvia_rete_se_chiuso(self):
        stop = threading.Event()
        stop.set()
        with mock.patch.object(media, "_carica_cache") as cache:
            with self.assertRaises(InterruptedError):
                media.verifica_nomi(".", percorsi=[], stop=stop)
        cache.assert_not_called()

    def test_verifica_nomi_si_ferma_dopo_la_richiesta_in_corso(self):
        stop = threading.Event()
        percorsi = ["SerieA.S01E01.mkv", "SerieB.S01E01.mkv"]
        mappa = {
            percorsi[0]: "Serie TV/SerieA/Stagione 01/SerieA - S01E01.mkv",
            percorsi[1]: "Serie TV/SerieB/Stagione 01/SerieB - S01E01.mkv",
        }
        def scheda(nome, cache, forza=False, stop=None):
            stop.set()
            return None
        with mock.patch.object(media.catalogo, "originali", return_value={}), \
             mock.patch.object(media.catalogo, "correzioni", return_value={"serie": {}, "conferma": set(), "escludi": set()}), \
             mock.patch.object(media.catalogo, "nuovi_nomi_cartella", return_value=mappa), \
             mock.patch.object(media, "_carica_cache", return_value={}), \
             mock.patch.object(media.catalogo, "analizza", side_effect=[
                 {"tipo": "episodio", "serie": "SerieA", "sottotitolo": False, "titolo": "", "lingua": "", "est": ".mkv"},
                 {"tipo": "episodio", "serie": "SerieB", "sottotitolo": False, "titolo": "", "lingua": "", "est": ".mkv"},
             ]), \
             mock.patch.object(media.tmdb, "attivo", return_value=False), \
             mock.patch.object(media.catalogo, "nome_ufficiale", side_effect=lambda nome: nome), \
             mock.patch.object(media, "scheda_serie", side_effect=scheda) as richiesta, \
             mock.patch.object(media, "_salva_cache") as salva:
            with self.assertRaises(InterruptedError):
                media.verifica_nomi(".", percorsi=percorsi, stop=stop)
        self.assertEqual(richiesta.call_count, 1)
        salva.assert_not_called()



    def test_thread_registrato_e_rimosso_alla_fine(self):
        app = AppFinto()
        app._chiusura = threading.Event()
        iniziato = threading.Event()
        sblocca = threading.Event()
        finito = threading.Event()

        def lavoro():
            iniziato.set()
            sblocca.wait(1)
            finito.set()

        thread = avvia_thread(app, app._chiusura, lavoro, nome="prova-lavoro")
        self.assertIsNotNone(thread)
        self.assertTrue(iniziato.wait(1))
        self.assertIn(thread, app._thread_lavori)
        sblocca.set()
        thread.join(1)
        self.assertTrue(finito.is_set())
        self.assertNotIn(thread, app._thread_lavori)

    def test_thread_non_parte_dopo_chiusura(self):
        app = AppFinto()
        app._chiusura = threading.Event()
        app._chiusura.set()
        lavoro = mock.Mock()
        self.assertIsNone(avvia_thread(app, app._chiusura, lavoro))
        lavoro.assert_not_called()

    def test_termina_processo_attende_la_chiusura_normale(self):
        processo = mock.Mock()
        processo.poll.side_effect = [None, 0]
        self.assertTrue(pagine_media.ciclo_vita.termina_processo(processo, timeout=2))
        processo.terminate.assert_called_once_with()
        processo.wait.assert_called_once_with(timeout=2)
        processo.kill.assert_not_called()

    def test_termina_processo_forza_kill_se_scade_timeout(self):
        import subprocess
        processo = mock.Mock()
        processo.poll.side_effect = [None, 0]
        processo.wait.side_effect = [subprocess.TimeoutExpired("grafica", 1), None]
        self.assertTrue(pagine_media.ciclo_vita.termina_processo(processo, timeout=1))
        processo.terminate.assert_called_once_with()
        processo.kill.assert_called_once_with()
        self.assertEqual(processo.wait.call_count, 2)

    def test_termina_processo_non_esistente(self):
        self.assertTrue(pagine_media.ciclo_vita.termina_processo(None))

    def test_attendi_thread_rispetta_il_limite_di_tempo(self):
        app = AppFinto()
        app._chiusura = threading.Event()
        sblocca = threading.Event()
        thread = avvia_thread(app, app._chiusura, sblocca.wait)
        self.assertEqual(attendi_thread(app, timeout=0.01), 1)
        sblocca.set()
        thread.join(1)
        self.assertEqual(attendi_thread(app, timeout=0.1), 0)

    def test_locandina_interrotta_non_crea_file_parziale(self):
        import tempfile
        from core import media as modulo_media
        stop = threading.Event()
        stop.set()
        with tempfile.TemporaryDirectory() as cartella, \
             mock.patch.object(modulo_media.android, "cartella_dati", return_value=cartella), \
             mock.patch.object(modulo_media.urllib.request, "urlopen") as apri:
            with self.assertRaises(InterruptedError):
                modulo_media.locandina("https://esempio.test/copertina.jpg", stop=stop)
            apri.assert_not_called()
            self.assertFalse(os.path.exists(os.path.join(cartella, "locandine")))

    def test_locandina_completa_viene_pubblicata_solo_a_fine_download(self):
        import tempfile
        from core import media as modulo_media
        risposta = mock.MagicMock()
        risposta.__enter__.return_value = risposta
        risposta.read.side_effect = [b"immagine", b""]
        with tempfile.TemporaryDirectory() as cartella, \
             mock.patch.object(modulo_media.android, "cartella_dati", return_value=cartella), \
             mock.patch.object(modulo_media.urllib.request, "urlopen", return_value=risposta):
            percorso = modulo_media.locandina("https://esempio.test/copertina.jpg")
            self.assertTrue(os.path.isfile(percorso))
            with open(percorso, "rb") as file:
                self.assertEqual(file.read(), b"immagine")
            self.assertFalse(os.path.exists(percorso + ".part"))

    def test_arresto_thread_completo_rileva_worker_residui(self):
        from core.ciclo_vita import arresto_thread_completo
        app = AppFinto()
        app._chiusura = threading.Event()
        sblocca = threading.Event()
        thread = avvia_thread(app, app._chiusura, sblocca.wait, nome="worker-lento")
        self.assertFalse(arresto_thread_completo(app, timeout=0.01))
        sblocca.set()
        thread.join(1)
        self.assertTrue(arresto_thread_completo(app, timeout=0.1))

    def test_timer_viene_annullato_alla_chiusura(self):
        app = AppFinto()
        chiamate = []

        class TimerFinto:
            def __init__(self, secondi, funzione):
                self.funzione = funzione
                self.avviato = False
                self.annullato = False
                self.finito = threading.Event()
            def start(self):
                self.avviato = True
            def cancel(self):
                self.annullato = True
                self.finito.set()
            def esegui_se_attivo(self):
                # Simula threading.Timer: dopo cancel() la funzione non parte.
                if not self.finito.is_set():
                    self.funzione()

        with mock.patch("core.ciclo_vita.threading.Timer", TimerFinto):
            timer = programma_timer(app, app._chiusura, 5000, lambda: chiamate.append(True))
            self.assertTrue(timer.avviato)
            self.assertIn(timer, app._timer_lavori)
            self.assertEqual(annulla_timer(app), 1)
            self.assertTrue(timer.annullato)
            self.assertEqual(app._timer_lavori, set())
            timer.esegui_se_attivo()
        self.assertEqual(chiamate, [])

    def test_timer_callback_atteso_durante_arresto(self):
        app = AppFinto()
        entrato, sblocca = threading.Event(), threading.Event()

        def callback():
            entrato.set()
            sblocca.wait(2)

        timer = programma_timer(app, app._chiusura, 1, callback)
        try:
            self.assertTrue(entrato.wait(1))
            app._chiusura.set()
            self.assertEqual(annulla_timer(app), 0)
            self.assertEqual(attendi_thread(app, timeout=0.01), 1)
        finally:
            sblocca.set()
            timer.join(1)
        self.assertEqual(attendi_thread(app, timeout=0.1), 0)

    def test_timer_annullato_non_puo_ammettere_callback_tardiva(self):
        from core.ciclo_vita import annulla_timer_singolo
        app = AppFinto()
        chiamate = []

        class TimerFinto:
            def __init__(self, _secondi, funzione):
                self.funzione = funzione
            def start(self):
                pass
            def cancel(self):
                pass

        with mock.patch("core.ciclo_vita.threading.Timer", TimerFinto):
            timer = programma_timer(app, app._chiusura, 5000, lambda: chiamate.append(True))
            annulla_timer_singolo(app, timer)
            # Simulate a callback already dispatched by Timer.cancel's race window.
            timer.funzione()
            self.assertEqual(chiamate, [])
            self.assertEqual(attendi_thread(app, timeout=0), 0)

        with mock.patch("core.ciclo_vita.threading.Timer", TimerFinto):
            timer = programma_timer(app, app._chiusura, 5000, lambda: chiamate.append(True))
            self.assertEqual(annulla_timer(app), 1)
            timer.funzione()
            self.assertEqual(chiamate, [])

    def test_timer_non_viene_creato_se_app_chiusa(self):
        app = AppFinto()
        app._chiusura.set()
        with mock.patch("core.ciclo_vita.threading.Timer") as timer:
            self.assertIsNone(programma_timer(app, app._chiusura, 5000, lambda: None))
        timer.assert_not_called()

    def test_programma_pagina_non_accoda_se_app_chiusa(self):
        app = AppFinto()
        app._chiusura.set()
        widget = WidgetFinto()
        chiamate = []
        self.assertIsNone(_programma_pagina(widget, app, lambda: chiamate.append(True)))
        self.assertEqual(widget.chiamate, 0)
        self.assertEqual(chiamate, [])

    def test_programma_pagina_ignora_callback_dopo_chiusura(self):
        app = AppFinto()
        widget = WidgetFinto()
        chiamate = []
        self.assertEqual(_programma_pagina(widget, app, lambda: chiamate.append(True)), "after-id")
        app._chiusura.set()
        widget.callback()
        self.assertEqual(chiamate, [])

    def test_programma_pagina_ignora_widget_distrutto(self):
        app = AppFinto()
        widget = WidgetFinto()
        chiamate = []
        _programma_pagina(widget, app, lambda: chiamate.append(True))
        widget.esistente = False
        widget.callback()
        self.assertEqual(chiamate, [])

    def test_programma_pagina_esegue_callback_se_attiva(self):
        app = AppFinto()
        widget = WidgetFinto()
        chiamate = []
        self.assertEqual(_programma_pagina(widget, app, lambda: chiamate.append(True)), "after-id")
        widget.callback()
        self.assertEqual(chiamate, [True])

    def test_sleep_rechecks_live_player_when_callback_runs(self):
        app = AppFinto()
        app.ui = mock.Mock()
        app.ui._player.in_uso.return_value = True
        with mock.patch.object(streaming, "sospendi") as suspend:
            pagine_media._programma_sospensione(app, app._chiusura)
            self.assertIsNone(app.callback)
            app.ui._player.in_uso.return_value = False
            pagine_media._programma_sospensione(app, app._chiusura)
            self.assertIsNotNone(app.callback)
            app.ui._player.in_uso.return_value = True
            app.callback()
            suspend.assert_not_called()
            app.ui._player.in_uso.return_value = False
            app.callback()
            suspend.assert_called_once_with()

    def test_sleep_fails_closed_for_player_error_and_shutdown(self):
        app = AppFinto()
        app.ui = mock.Mock()
        app.ui._player.in_uso.side_effect = RuntimeError("player unavailable")
        with mock.patch.object(streaming, "sospendi") as suspend:
            pagine_media._programma_sospensione(app, app._chiusura)
            self.assertIsNone(app.callback)
            app.ui._player.in_uso.side_effect = None
            app.ui._player.in_uso.return_value = False
            pagine_media._programma_sospensione(app, app._chiusura)
            app._chiusura.set()
            app.callback()
            suspend.assert_not_called()

    def test_return_to_sleep_after_wake_respects_pip(self):
        app = AppFinto()
        app.ui = mock.Mock()
        app.ui._player.in_uso.return_value = False
        callbacks = []
        app.after = mock.Mock(side_effect=lambda delay, fn: callbacks.append((delay, fn)))
        # Stop just before the unrelated archive/streaming reconciliation.
        class FineCiclo(Exception):
            pass
        lavori = []
        imp = {"torna_a_dormire": True, "torna_a_dormire_min": "1 min", "sospendi_da_solo": False}
        with (mock.patch("core.sonno.Guardiano", return_value=object()),
              mock.patch.object(pagine_media.time, "time", return_value=1000) as clock,
              mock.patch.object(pagine_media.impostazioni, "carica", return_value=imp),
              mock.patch.object(streaming, "token_disponibile", return_value=False),
              mock.patch.object(streaming, "secondi_inattivo", return_value=9999),
              mock.patch.object(streaming, "qualcuno_su_jellyfin", return_value=False),
              mock.patch.object(streaming, "fotografia_visione", side_effect=FineCiclo),
              mock.patch("core.riepilogo.da_mandare", return_value=False),
              mock.patch("core.visti_telefono.gestisci_risposte", return_value=0),
              mock.patch.object(pagine_media.ciclo_vita, "avvia_thread",
                                side_effect=lambda app, stop, fn, **kw: lavori.append(fn))):
            avvia_guardiano_streaming(app, primo=10)
            def giro(ora):
                clock.return_value = ora
                callbacks[-1][1]()
                with self.assertRaises(FineCiclo):
                    lavori[-1]()
            giro(1200)  # wake gap
            app.ui._player.in_uso.return_value = True
            giro(1260)  # expired wake deadline, live PiP
            self.assertFalse(any(delay == 0 for delay, _ in callbacks))

    def test_guardiano_non_avvia_lavori_se_app_chiusa(self):
        app = AppFinto()
        with mock.patch("core.sonno.Guardiano", return_value=object()):
            avvia_guardiano_streaming(app, primo=10)
        app._chiusura.set()
        with mock.patch("ui.pagine_media.threading.Thread") as thread:
            app.callback()
            thread.assert_not_called()

    def test_guardiano_non_sovrappone_cicli_lenti(self):
        app = AppFinto()
        with mock.patch("core.sonno.Guardiano", return_value=object()):
            avvia_guardiano_streaming(app, primo=10)

        lavori = []
        def avvia_finto(app, stop, funzione, **kwargs):
            lavori.append(funzione)
            return object()

        with mock.patch.object(pagine_media.ciclo_vita, "avvia_thread", side_effect=avvia_finto):
            app.callback()  # primo ciclo: il worker resta in attesa
            app.callback()  # non deve partire un secondo worker
            self.assertEqual(len(lavori), 1)

            app._chiusura.set()
            lavori[0]()  # simula la conclusione del worker e libera il blocco
            app._chiusura.clear()
            app.callback()
            self.assertEqual(len(lavori), 2)

    def test_non_accoda_se_app_gia_chiusa(self):
        stop = threading.Event()
        stop.set()
        widget = WidgetFinto()
        self.assertIsNone(programma(widget, stop, 10, lambda: None))
        self.assertEqual(widget.chiamate, 0)

    def test_callback_ignorata_se_app_chiusa_dopo_accodamento(self):
        stop = threading.Event()
        widget = WidgetFinto()
        chiamate = []
        self.assertEqual(programma(widget, stop, 10, lambda: chiamate.append(True)), "after-id")
        stop.set()
        widget.callback()
        self.assertEqual(chiamate, [])

    def test_callback_ignorata_se_widget_distrutto(self):
        stop = threading.Event()
        widget = WidgetFinto()
        chiamate = []
        programma(widget, stop, 10, lambda: chiamate.append(True))
        widget.esistente = False
        widget.callback()
        self.assertEqual(chiamate, [])

    def test_callback_eseguita_se_tutto_attivo(self):
        stop = threading.Event()
        widget = WidgetFinto()
        chiamate = []
        programma(widget, stop, 10, lambda: chiamate.append(True))
        widget.callback()
        self.assertEqual(chiamate, [True])

    def test_errore_di_accodamento_ignorato_solo_durante_chiusura(self):
        stop = threading.Event()
        widget = WidgetFinto(errore=RuntimeError("widget distrutto"))
        stop.set()
        self.assertIsNone(programma(widget, stop, 10, lambda: None))


    def test_correggi_sigle_si_arresta_prima_di_ogni_modifica(self):
        stop = threading.Event()
        stop.set()
        with mock.patch("core.streaming._token", return_value="token"), \
             mock.patch("core.streaming.plugin_installati", return_value={}), \
             mock.patch("core.streaming._richiesta") as richiesta:
            self.assertEqual(streaming.correggi_sigle(stop=stop), 0)
        richiesta.assert_not_called()


    def test_attiva_anteprime_non_modifica_se_chiuso(self):
        stop = threading.Event()
        stop.set()
        with mock.patch.object(streaming, "_token", return_value="token"), \
             mock.patch.object(streaming, "_richiesta") as richiesta:
            self.assertEqual(streaming.attiva_anteprime(stop=stop), 0)
        richiesta.assert_not_called()

    def test_migliora_precisione_non_modifica_se_chiuso(self):
        stop = threading.Event()
        stop.set()
        with mock.patch.object(streaming, "_token", return_value="token"), \
             mock.patch.object(streaming, "_richiesta") as richiesta:
            self.assertFalse(streaming.migliora_precisione_sigle(stop=stop))
        richiesta.assert_not_called()

    def test_pc_leggero_non_modifica_se_chiuso(self):
        from core import pc_leggero
        stop = threading.Event()
        stop.set()
        with mock.patch("core.streaming._token", return_value="token"), \
             mock.patch("core.streaming._richiesta") as richiesta:
            self.assertFalse(pc_leggero.sistema_jellyfin(stop=stop))
        richiesta.assert_not_called()

    def test_anteprime_si_fermano_tra_librerie(self):
        stop = threading.Event()
        chiamate = []
        librerie = [
            {"ItemId": "uno", "CollectionType": "tvshows", "LibraryOptions": {}},
            {"ItemId": "due", "CollectionType": "movies", "LibraryOptions": {}},
        ]
        def richiesta(metodo, percorso, corpo=None, **kwargs):
            if metodo == "GET":
                return librerie
            chiamate.append(corpo["Id"])
            stop.set()
        with mock.patch.object(streaming, "_token", return_value="token"), \
             mock.patch.object(streaming, "_richiesta", side_effect=richiesta):
            self.assertEqual(streaming.attiva_anteprime(stop=stop), 1)
        self.assertEqual(chiamate, ["uno"])


    def test_titoli_coda_non_modifica_se_chiuso(self):
        stop = threading.Event()
        stop.set()
        with mock.patch.object(streaming, "_token", return_value="token"), \
             mock.patch.object(streaming, "_richiesta") as richiesta:
            self.assertFalse(streaming.titoli_di_coda_con_pulsante(stop=stop))
        richiesta.assert_not_called()

    def test_pc_leggero_si_ferma_tra_librerie(self):
        from core import pc_leggero
        stop = threading.Event()
        chiamate = []
        librerie = [
            {"ItemId": "uno", "LibraryOptions": {}},
            {"ItemId": "due", "LibraryOptions": {}},
        ]
        def richiesta(metodo, percorso, corpo=None, **kwargs):
            if metodo == "GET":
                return librerie
            chiamate.append(corpo["Id"])
            stop.set()
        with mock.patch("core.streaming._token", return_value="token"), \
             mock.patch("core.streaming._richiesta", side_effect=richiesta), \
             mock.patch("core.pc_leggero._attivita_scansione", return_value=None):
            self.assertFalse(pc_leggero.sistema_jellyfin(stop=stop))
        self.assertEqual(chiamate, ["uno"])


    def test_aggiorna_librerie_non_contatta_jellyfin_se_chiuso(self):
        stop = threading.Event()
        stop.set()
        with mock.patch.object(streaming, "_richiesta") as richiesta:
            streaming.aggiorna_librerie([("C:/film.mkv", "Created")], stop=stop)
        richiesta.assert_not_called()

    def test_crea_collezioni_non_avvia_le_operazioni_se_chiuso(self):
        stop = threading.Event()
        stop.set()
        with mock.patch.object(streaming, "_token") as token, \
             mock.patch.object(streaming, "_richiesta") as richiesta:
            self.assertEqual(streaming.crea_collezioni({"Saga": ["film1", "film2"]}, stop=stop), 0)
        token.assert_not_called()
        richiesta.assert_not_called()

    def test_crea_collezioni_si_ferma_tra_due_saghe(self):
        stop = threading.Event()
        richieste = []
        def richiesta(metodo, percorso, corpo=None, **kwargs):
            richieste.append(percorso)
            stop.set()
        film = [{"Path": "C:/a.mkv", "Id": "1"}, {"Path": "C:/b.mkv", "Id": "2"}]
        with mock.patch.object(streaming, "_token", return_value="token"), \
             mock.patch.object(streaming, "_id_utente", return_value="utente"), \
             mock.patch.object(streaming, "_elementi", side_effect=[film, []]), \
             mock.patch.object(streaming, "_richiesta", side_effect=richiesta):
            n = streaming.crea_collezioni({
                "Saga A": ["C:/a.mkv", "C:/b.mkv"],
                "Saga B": ["C:/a.mkv", "C:/b.mkv"],
            }, stop=stop)
        self.assertEqual(n, 1)
        self.assertEqual(len(richieste), 1)


    def test_elementi_non_prova_altri_indirizzi_dopo_chiusura(self):
        stop = threading.Event()
        chiamate = []
        def richiesta(metodo, percorso, **kwargs):
            chiamate.append(percorso)
            stop.set()
            return []
        with mock.patch.object(streaming, "_richiesta", side_effect=richiesta):
            risultato = streaming._elementi(["/primo", "/secondo"], "token", stop=stop)
        self.assertEqual(risultato, [])
        self.assertEqual(chiamate, ["/primo"])

    def test_installa_plugin_non_modifica_se_chiuso(self):
        stop = threading.Event()
        stop.set()
        with mock.patch.object(streaming, "_token", return_value="token"), mock.patch.object(streaming, "plugin_installati", return_value=set()), mock.patch.object(streaming, "_richiesta") as richiesta:
            self.assertEqual(streaming.installa_plugin(["Plugin"], stop=stop), {})
        richiesta.assert_not_called()

    def test_attiva_nvidia_non_modifica_se_chiuso(self):
        stop = threading.Event()
        stop.set()
        with mock.patch.object(streaming, "_richiesta") as richiesta:
            self.assertIsNone(streaming.attiva_nvidia(stop=stop))
        richiesta.assert_not_called()

    def test_anilist_non_contatta_jellyfin_se_chiuso(self):
        stop = threading.Event()
        stop.set()
        with mock.patch.object(streaming, "_token") as token, \
             mock.patch.object(streaming, "_richiesta") as richiesta:
            self.assertFalse(streaming.anime_con_anilist(stop=stop))
        token.assert_not_called()
        richiesta.assert_not_called()

    def test_intro_skipper_non_contatta_jellyfin_se_chiuso(self):
        stop = threading.Event()
        stop.set()
        with mock.patch.object(streaming, "_token") as token, \
             mock.patch.object(streaming, "_richiesta") as richiesta:
            self.assertFalse(streaming.installa_salta_sigla(stop=stop))
        token.assert_not_called()
        richiesta.assert_not_called()

    def test_anilist_non_avvia_refresh_dopo_chiusura(self):
        stop = threading.Event()
        chiamate = []
        libreria = {"Name": "Anime", "ItemId": "anime-id", "LibraryOptions": {"TypeOptions": []}}
        def richiesta(metodo, percorso, corpo=None, **kwargs):
            chiamate.append((metodo, percorso))
            if metodo == "POST":
                stop.set()
            return [libreria] if metodo == "GET" else {}
        with mock.patch.object(streaming, "_token", return_value="token"), \
             mock.patch.object(streaming, "_richiesta", side_effect=richiesta):
            self.assertTrue(streaming.anime_con_anilist(stop=stop))
        self.assertEqual(len([x for x in chiamate if x[0] == "POST"]), 1)
        self.assertFalse(any("/Items/" in x[1] for x in chiamate))

    def test_programma_avvio_non_lancia_installer_se_chiusura_fallisce(self):
        class Radice:
            def __init__(self):
                self.callback = None
            def after(self, ms, callback):
                self.callback = callback
                return "id"

        root = Radice()
        differiti = []
        aggiornamenti.programma_avvio(root, ["setup.exe"], lambda: False,
                                      lambda ms, callback: differiti.append((ms, callback)))
        root.callback()
        # non lancia l'installer: riprova a fermare i lavori (stessa preparazione), mai avvia_e_chiudi
        self.assertEqual(len(differiti), 1)
        self.assertEqual(differiti[0][0], aggiornamenti.ATTESA_ARRESTO[0])
        self.assertEqual(differiti[0][1].__name__, "prepara")

    def test_programma_avvio_prepara_solo_sul_thread_ui_e_schedula_dopo_chiusura(self):
        class Radice:
            def __init__(self):
                self.callback = None
                self.chiamate_after = []
            def after(self, ms, callback):
                self.chiamate_after.append((ms, callback))
                self.callback = callback
                return "id"

        root = Radice()
        eventi = []
        comando = ["MyCinema_Setup.exe", "/SILENT"]
        def prepara():
            eventi.append("chiusura")
        def after_base(ms, callback):
            eventi.append(("after_base", ms, callback))
        with mock.patch.object(aggiornamenti, "avvia_e_chiudi") as avvia:
            aggiornamenti.programma_avvio(root, comando, prepara, after_base)
            self.assertEqual(eventi, [])
            self.assertEqual(root.chiamate_after[0][0], 0)
            root.callback()
            self.assertEqual(eventi[0], "chiusura")
            self.assertEqual(eventi[1][0:2], ("after_base", 800))
            eventi[1][2]()
            avvia.assert_called_once_with(comando)


    def test_osservatore_raccolta_viene_fermato_e_atteso(self):
        osservatore = osserva.Osservatore(lambda: [], lambda: self.fail("callback dopo chiusura"))
        with mock.patch.object(osservatore, "_run_semplice", side_effect=lambda: osservatore.ferma.wait(10)):
            osservatore.start()
            self.assertTrue(osservatore.chiudi(timeout=1))
        self.assertFalse(osservatore.is_alive())

    def test_listener_istanza_unica_viene_chiuso_e_atteso(self):
        server = mock.Mock()
        thread = mock.Mock()
        thread.is_alive.return_value = False
        stop = threading.Event()
        sfondo._server = server
        sfondo._thread_server = thread
        sfondo._stop_server = stop
        self.assertTrue(sfondo.chiudi_istanza())
        self.assertTrue(stop.is_set())
        server.close.assert_called_once_with()
        thread.join.assert_called_once_with(timeout=1)
        self.assertIsNone(sfondo._server)
        self.assertIsNone(sfondo._thread_server)
        self.assertIsNone(sfondo._stop_server)

    def test_tailscale_non_parte_se_app_chiusa(self):
        stop = threading.Event()
        stop.set()
        with (mock.patch.object(fuori_casa, "eseguibile", return_value="tailscale.exe"),
              mock.patch.object(fuori_casa.subprocess, "Popen") as popen):
            self.assertFalse(fuori_casa.accedi(stop=stop))
        popen.assert_not_called()

    def test_tailscale_interrotto_termina_il_processo_cli(self):
        import io

        class ProcessoFinto:
            def __init__(self):
                self.stdout = io.StringIO("")
                self.terminato = False
            def poll(self):
                return 0 if self.terminato else None
            def terminate(self):
                self.terminato = True
            def wait(self, timeout=None):
                self.terminato = True
                return 0
            def kill(self):
                self.terminato = True

        stop = threading.Event()
        processo = ProcessoFinto()

        def avvia(*args, **kwargs):
            stop.set()
            return processo

        with (mock.patch.object(fuori_casa, "eseguibile", return_value="tailscale.exe"),
              mock.patch.object(fuori_casa.subprocess, "Popen", side_effect=avvia)):
            self.assertFalse(fuori_casa.accedi(stop=stop))
        self.assertTrue(processo.terminato)

    def test_tailscale_termina_il_cli_dopo_apertura_browser(self):
        import io

        class ProcessoFinto:
            def __init__(self):
                self.stdout = io.StringIO("Apri https://login.tailscale.com/aBc123\n")
                self.terminato = False
            def poll(self):
                return 0 if self.terminato else None
            def terminate(self):
                self.terminato = True
            def wait(self, timeout=None):
                self.terminato = True
                return 0
            def kill(self):
                self.terminato = True

        processo = ProcessoFinto()
        with (mock.patch.object(fuori_casa, "eseguibile", return_value="tailscale.exe"),
              mock.patch.object(fuori_casa.subprocess, "Popen", return_value=processo),
              mock.patch("webbrowser.open", return_value=True) as browser):
            self.assertTrue(fuori_casa.accedi())
        browser.assert_called_once_with("https://login.tailscale.com/aBc123")
        self.assertTrue(processo.terminato)



class ProveAvanzamentoArrivoJellyfin(unittest.TestCase):
    def test_arrival_progress_requires_visibility(self):
        progress = mock.Mock()
        with mock.patch.object(streaming, "_visibili", return_value=False):
            self.assertFalse(streaming.controlla_arrivo(["episode.mkv"], attese=(), avanzamento=progress))
        self.assertEqual(progress.call_args_list, [mock.call("waiting"), mock.call("unverified")])
        progress.reset_mock()
        with mock.patch.object(streaming, "_visibili", return_value=True):
            self.assertTrue(streaming.controlla_arrivo(["episode.mkv"], attese=(), avanzamento=progress))
        self.assertEqual(progress.call_args_list, [mock.call("waiting"), mock.call("verified")])

    def test_arrival_progress_cancelled_without_query(self):
        stop = threading.Event()
        stop.set()
        progress = mock.Mock()
        with mock.patch.object(streaming, "_visibili") as visible:
            self.assertFalse(streaming.controlla_arrivo(["episode.mkv"], stop=stop, attese=(), avanzamento=progress))
            visible.assert_not_called()
        self.assertEqual(progress.call_args_list, [mock.call("waiting"), mock.call("interrupted")])


class ProveVisibilitaArrivoCompleto(unittest.TestCase):
    def test_partial_arrival_is_not_complete(self):
        files = ["episode1.mkv", "episode2.mkv"]
        paths = [os.path.normcase(os.path.abspath(p)) for p in files]
        with mock.patch.object(streaming, "_indice_jellyfin", return_value={"percorsi": {paths[0]}}):
            self.assertFalse(streaming._visibili(files))
        with mock.patch.object(streaming, "_indice_jellyfin", return_value={"percorsi": set(paths)}):
            self.assertTrue(streaming._visibili(files))
            self.assertFalse(streaming._visibili([]))


class ProveStatoArrivoJellyfin(unittest.TestCase):
    def test_old_batch_cannot_overwrite_latest_progress(self):
        with mock.patch.object(streaming, "_arrivo_progress", {"generation": 0, "state": None, "count": 0}):
            old = streaming._inizia_arrivo(2)
            current = streaming._inizia_arrivo(3)
            old("verified")
            self.assertEqual(streaming.stato_arrivo(), {"state": "waiting", "count": 3})
            current("checking")
            self.assertEqual(streaming.stato_arrivo(), {"state": "checking", "count": 3})
            current("verified")
            self.assertEqual(streaming.stato_arrivo(), {"state": "verified", "count": 3})

    def test_arrival_state_is_in_existing_activity_projection(self):
        from core.ui_web_pagine import Pagine
        page = mock.Mock()
        page.lavori.elenco.return_value = []
        with mock.patch.object(streaming, "stato_arrivo", return_value={"state": "checking", "count": 2}):
            self.assertEqual(Pagine.p_lavori(page, {}), {"lavori": [], "jellyfin_arrivo": {"state": "checking", "count": 2}})


    def test_fallback_verification_does_not_request_duplicate_refresh(self):
        progress = mock.Mock()
        with (mock.patch.object(streaming, "_visibili", side_effect=[False, True]),
              mock.patch.object(streaming.time, "sleep"),
              mock.patch.object(streaming, "_richiesta") as request,
              mock.patch.object(streaming, "_aggiorna_ora") as refresh):
            self.assertTrue(streaming.controlla_arrivo(["episode.mkv"], attese=(0,), avanzamento=progress, solo_verifica=True))
        request.assert_not_called()
        refresh.assert_not_called()
        self.assertEqual(progress.call_args_list, [mock.call("waiting"), mock.call("checking"), mock.call("verified")])

    def test_targeted_failure_starts_verification_with_existing_refresh(self):
        with (mock.patch.object(streaming, "token_attivo", return_value="test"),
              mock.patch.object(streaming, "in_esecuzione", return_value=True),
              mock.patch.object(streaming, "_richiesta", side_effect=RuntimeError("test")),
              mock.patch.object(streaming, "_refresh", {"ultimo": 0, "timer": object()}),
              mock.patch.object(streaming, "_arrivo_progress", {"generation": 0, "state": None, "count": 0}),
              mock.patch.object(streaming.threading, "Thread") as thread,
              mock.patch.object(streaming, "_aggiorna_ora") as refresh):
            streaming.aggiorna_librerie([("episode.mkv", "Created")])
            self.assertEqual(streaming.stato_arrivo(), {"state": "waiting", "count": 1})
        self.assertTrue(thread.call_args.kwargs["kwargs"]["solo_verifica"])
        thread.return_value.start.assert_called_once()
        refresh.assert_not_called()


class ProveNotificheSerie(unittest.TestCase):
    def test_independent_series_deadlines_and_duplicate_episode(self):
        state = {}
        def add(name, episode, now):
            raccolta.accoda_notifica_serie(state, {"tipo": "episodio", "serie": name,
                                                  "stagione": 1, "episodio": episode}, now)
        add("Alpha", 1, 100)
        add("Beta", 1, 200)
        add("Alpha", 2, 300)
        add("alpha", 2, 500)
        self.assertEqual(set(raccolta.notifiche_serie_pronte(state, 800)), {"beta"})
        ready = raccolta.notifiche_serie_pronte(state, 900)
        self.assertEqual(ready["alpha"]["episodi"], [[1, 1], [1, 2]])
        ready["alpha"]["episodi"].clear()
        self.assertEqual(len(state["notifiche_serie"]["alpha"]["episodi"]), 2)

    def test_registered_episode_queue_survives_reload(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            with mock.patch.object(raccolta, "_file_stato", return_value=os.path.join(directory, "raccolta.json")):
                state = raccolta.stato(strict=True)
                entry = {"tipo": "episodio", "serie": "Alpha", "stagione": 1, "episodio": 2,
                         "sorgente": "source.mkv", "destinazione": "target.mkv",
                         "dimensione": 10, "modo": "copia", "nuovo": "target.mkv"}
                with mock.patch.object(raccolta, "_impronta_temporaneo", side_effect=OSError):
                    raccolta._registra_acquisizione(state, entry)
                    raccolta._registra_acquisizione(state, dict(entry, episodio=3, gia_presente=True))
                raccolta.salva_stato(state)
                loaded = raccolta.stato(strict=True)
                self.assertEqual(loaded["notifiche_serie"]["alpha"]["episodi"], [[1, 2]])
                self.assertEqual(len(loaded["storico"]), 2)


    def test_acknowledgement_preserves_newer_group(self):
        state = {}
        entry = {"tipo": "episodio", "serie": "Alpha", "stagione": 1, "episodio": 1}
        raccolta.accoda_notifica_serie(state, entry, 100)
        old = raccolta.notifiche_serie_pronte(state, 700)["alpha"]
        raccolta.accoda_notifica_serie(state, dict(entry, episodio=2), 800)
        with (mock.patch.object(raccolta, "stato", return_value=state),
              mock.patch.object(raccolta, "salva_stato") as save):
            self.assertFalse(raccolta.conferma_notifica_serie("alpha", old))
            save.assert_not_called()
            current = raccolta.notifiche_serie_pronte(state, 1400)["alpha"]
            self.assertTrue(raccolta.conferma_notifica_serie("alpha", current))
            save.assert_called_once_with(state)
        self.assertEqual(state["notifiche_serie"], {})


    def test_delivery_failure_keeps_pending_group(self):
        group = {"serie": "Alpha", "episodi": [[1, 2]], "ultimo": 100}
        with mock.patch.object(raccolta, "conferma_notifica_serie", return_value=True) as ack:
            self.assertFalse(raccolta.invia_gruppo_serie("alpha", group, mock.Mock(return_value=False)))
            self.assertFalse(raccolta.invia_gruppo_serie("alpha", group, mock.Mock(side_effect=OSError)))
            stop = threading.Event()
            stop.set()
            send = mock.Mock(return_value=True)
            self.assertFalse(raccolta.invia_gruppo_serie("alpha", group, send, stop))
            send.assert_not_called()
            ack.assert_not_called()
            self.assertTrue(raccolta.invia_gruppo_serie("alpha", group, send))
            send.assert_called_once_with("Alpha", "S01E02")
            ack.assert_called_once_with("alpha", group)


    def test_next_notification_deadline_requires_no_idle_timer(self):
        state = {}
        self.assertIsNone(raccolta.prossima_notifica_serie(state, 100))
        entry = {"tipo": "episodio", "serie": "Alpha", "stagione": 1, "episodio": 1}
        raccolta.accoda_notifica_serie(state, entry, 100)
        self.assertEqual(raccolta.prossima_notifica_serie(state, 200), 500)
        raccolta.accoda_notifica_serie(state, dict(entry, episodio=2), 300)
        self.assertEqual(raccolta.prossima_notifica_serie(state, 400), 500)
        raccolta.accoda_notifica_serie(state, dict(entry, serie="Beta"), 400)
        self.assertEqual(raccolta.prossima_notifica_serie(state, 900), 0)
        self.assertEqual(raccolta.prossima_notifica_serie(state, 400, attesa=1200), 1100)


class ProvePianificatoreNotificheSerie(unittest.TestCase):
    def test_restore_empty_reset_deadline_and_shutdown(self):
        app = AppFinto()
        send = mock.Mock(return_value=True)
        state = {}
        scheduler = raccolta.PianificatoreNotificheSerie(app, send)
        entry = {"tipo": "episodio", "serie": "Alpha", "stagione": 1, "episodio": 1}
        with (mock.patch.object(raccolta, "stato", return_value=state),
              mock.patch.object(raccolta.time, "time", return_value=200),
              mock.patch.object(pagine_media.ciclo_vita, "programma_timer") as timer,
              mock.patch.object(pagine_media.ciclo_vita, "avvia_thread") as worker):
            scheduler.aggiorna()
            timer.assert_not_called()
            raccolta.accoda_notifica_serie(state, entry, 100)
            scheduler.aggiorna()
            self.assertEqual(timer.call_args.args[2], 500000)
            stale = timer.call_args.args[3]
            raccolta.accoda_notifica_serie(state, dict(entry, episodio=2), 200)
            scheduler.aggiorna()
            self.assertEqual(timer.call_args.args[2], 600000)
            timer.return_value.cancel.assert_called_once()
            stale()
            worker.assert_not_called()
            current = timer.call_args.args[3]
            scheduler.chiudi()
            current()
            scheduler.aggiorna()
            worker.assert_not_called()
            self.assertEqual(timer.call_count, 2)

    def test_single_worker_retries_then_stops_when_queue_empty(self):
        app = AppFinto()
        state = {"notifiche_serie": {"alpha": {
            "serie": "Alpha", "episodi": [[1, 1]], "ultimo": 100}}}
        scheduler = raccolta.PianificatoreNotificheSerie(app, mock.Mock(), retry=60)
        with (mock.patch.object(raccolta, "stato", return_value=state),
              mock.patch.object(raccolta.time, "time", return_value=900) as clock,
              mock.patch.object(pagine_media.ciclo_vita, "programma_timer") as timer,
              mock.patch.object(pagine_media.ciclo_vita, "avvia_thread") as worker,
              mock.patch.object(raccolta, "invia_gruppo_serie", return_value=False) as deliver):
            scheduler.aggiorna()
            self.assertEqual(timer.call_args.args[2], 1)
            due = timer.call_args.args[3]
            due()
            due()
            scheduler.aggiorna()
            worker.assert_called_once()
            run = worker.call_args.args[2]
            run()
            deliver.assert_called_once()
            self.assertEqual(timer.call_args.args[2], 60000)
            clock.return_value = 960
            timer.call_args.args[3]()
            def accepted(*args):
                state["notifiche_serie"].clear()
                return True
            deliver.side_effect = accepted
            worker.call_args.args[2]()
            self.assertIsNone(scheduler._timer)
            self.assertEqual(timer.call_count, 2)


    def test_failed_series_does_not_delay_other_urgent_completion(self):
        app = AppFinto()
        state = {"notifiche_serie": {"alpha": {
            "serie": "Alpha", "episodi": [[1, 1]], "ultimo": 100}}}
        scheduler = raccolta.PianificatoreNotificheSerie(app, mock.Mock(), retry=60)
        with (mock.patch.object(raccolta, "stato", return_value=state),
              mock.patch.object(raccolta.time, "time", return_value=900) as clock,
              mock.patch.object(pagine_media.ciclo_vita, "programma_timer") as timer,
              mock.patch.object(pagine_media.ciclo_vita, "avvia_thread") as worker,
              mock.patch.object(raccolta, "invia_gruppo_serie") as deliver):
            def send(key, *args):
                if key == "alpha":
                    return False
                del state["notifiche_serie"][key]
                return True
            deliver.side_effect = send
            scheduler.aggiorna()
            timer.call_args.args[3]()
            worker.call_args.args[2]()
            self.assertEqual(timer.call_args.args[2], 60000)
            clock.return_value = 901
            state["notifiche_serie"]["beta"] = {
                "serie": "Beta", "episodi": [[2, 1]], "ultimo": 901,
                "completamenti": ["Serie completa"]}
            scheduler.aggiorna()
            self.assertEqual(timer.call_args.args[2], 1)
            timer.call_args.args[3]()
            worker.call_args.args[2]()
            self.assertEqual([c.args[0] for c in deliver.call_args_list], ["alpha", "beta"])
            self.assertEqual(timer.call_args.args[2], 59000)
            clock.return_value = 960
            timer.call_args.args[3]()
            worker.call_args.args[2]()
            self.assertEqual([c.args[0] for c in deliver.call_args_list], ["alpha", "beta", "alpha"])


class ProveConsegnaNotificheSerie(unittest.TestCase):
    def test_malformed_persisted_groups_block_acquisition_without_overwriting(self):
        import json
        import os
        import tempfile
        good = {"serie": "Alpha", "episodi": [[1, 1]], "ultimo": 100}
        cases = [
            {"alpha": None},
            {"alpha": dict(good, episodi=[[1, "1"]])},
            {"alpha": dict(good, ultimo=float("nan"))},
            {"alpha": dict(good, consegnati={"pc": "invalid"})},
            {"": {"serie": "Altre acquisizioni", "episodi": [], "ultimo": 100,
                  "eccedenza": 1, "eccedenza_consegnata": {"pc": 2}}},
        ]
        for coda in cases:
            with self.subTest(coda=coda), tempfile.TemporaryDirectory() as tmp:
                percorso = os.path.join(tmp, "raccolta.json")
                raw = json.dumps({"storico": [], "notifiche_serie": coda}).encode()
                with open(percorso, "wb") as f:
                    f.write(raw)
                with (mock.patch.object(raccolta, "_file_stato", return_value=percorso),
                      mock.patch.object(raccolta, "trasferisci") as transfer):
                    with self.assertRaises(ValueError):
                        raccolta.esegui([{}])
                    transfer.assert_not_called()
                    with open(percorso, "rb") as f:
                        self.assertEqual(f.read(), raw)


    def test_partial_delivery_retry_after_reload_preserves_new_arrival(self):
        import tempfile
        import os
        with tempfile.TemporaryDirectory() as tmp:
            percorso = os.path.join(tmp, "raccolta.json")
            state = {"storico": []}
            entry = {"tipo": "episodio", "serie": "Alpha", "stagione": 1, "episodio": 1}
            raccolta.accoda_notifica_serie(state, entry, 100)
            raccolta.salva_stato(state, percorso=percorso)
            group = raccolta.notifiche_serie_pronte(state, 700)["alpha"]

            def pc_send(*args):
                current = raccolta.stato(strict=True, percorso=percorso)
                raccolta.accoda_notifica_serie(current, dict(entry, episodio=2), 800)
                raccolta.salva_stato(current, percorso=percorso)
                return True

            pc = mock.Mock(side_effect=pc_send)
            phone = mock.Mock(return_value=False)
            channels = {"pc": pc, "telefono": phone}
            self.assertFalse(raccolta.invia_gruppo_serie_canali(
                "alpha", group, channels, percorso=percorso))
            current = raccolta.stato(strict=True, percorso=percorso)
            self.assertEqual(current["notifiche_serie"]["alpha"]["consegnati"]["pc"], [[1, 1]])
            phone.return_value = True
            group = raccolta.notifiche_serie_pronte(current, 1400)["alpha"]
            self.assertTrue(raccolta.invia_gruppo_serie_canali(
                "alpha", group, channels, percorso=percorso))
            self.assertEqual(pc.call_args_list, [mock.call("Alpha", "S01E01"),
                                                mock.call("Alpha", "S01E02")])
            self.assertEqual(phone.call_args_list, [mock.call("Alpha", "S01E01"),
                    mock.call("Alpha", "S01E01, S01E02")])
            self.assertEqual(raccolta.stato(strict=True, percorso=percorso)["notifiche_serie"], {})

    def test_shutdown_keeps_unconfirmed_channel(self):
        import tempfile
        import os
        with tempfile.TemporaryDirectory() as tmp:
            percorso = os.path.join(tmp, "raccolta.json")
            state = {"storico": []}
            raccolta.accoda_notifica_serie(state, {"tipo": "episodio", "serie": "Alpha",
                "stagione": 1, "episodio": 1}, 100)
            raccolta.salva_stato(state, percorso=percorso)
            group = raccolta.notifiche_serie_pronte(state, 700)["alpha"]
            stop = threading.Event()
            def accepted(*args):
                stop.set()
                return True
            phone = mock.Mock(return_value=True)
            self.assertFalse(raccolta.invia_gruppo_serie_canali(
                "alpha", group, {"pc": accepted, "telefono": phone}, stop, percorso=percorso))
            phone.assert_not_called()
            self.assertEqual(raccolta.stato(strict=True, percorso=percorso)
                ["notifiche_serie"]["alpha"]["consegnati"], {"pc": [[1, 1]]})


class ProveLimitiCompletamentiNotifiche(unittest.TestCase):
    def test_queue_limit_preserves_admitted_coordinates_and_reports_overflow(self):
        import tempfile
        import os
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(
                raccolta, "MAX_GRUPPI_NOTIFICHE", 1), mock.patch.object(
                raccolta, "MAX_EPISODI_NOTIFICA", 2):
            path = os.path.join(tmp, "raccolta.json")
            state = {"storico": []}
            entry = {"tipo": "episodio", "serie": "Alpha", "stagione": 1, "episodio": 1}
            for episode in (1, 1, 2, 3):
                raccolta.accoda_notifica_serie(state, dict(entry, episodio=episode), 100)
            raccolta.accoda_notifica_serie(state, dict(entry, serie="Beta"), 100)
            raccolta.accoda_notifica_serie(state, dict(entry, sottotitolo=True), 100)
            self.assertEqual(state["notifiche_serie"]["alpha"]["episodi"], [[1, 1], [1, 2]])
            self.assertEqual(state["notifiche_serie"][""]["eccedenza"], 2)
            self.assertEqual(raccolta.prossima_notifica_serie(state, 100), 0)
            raccolta.salva_stato(state, percorso=path)
            group = raccolta.notifiche_serie_pronte(state, 100)[""]
            pc, phone = mock.Mock(return_value=True), mock.Mock(return_value=False)
            channels = {"pc": pc, "telefono": phone}
            self.assertFalse(raccolta.invia_gruppo_serie_canali("", group, channels, percorso=path))
            phone.return_value = True
            self.assertTrue(raccolta.invia_gruppo_serie_canali("", group, channels, percorso=path))
            pc.assert_called_once()
            self.assertIn("alpha", raccolta.stato(strict=True, percorso=path)["notifiche_serie"])

    def test_completion_requires_declared_count_dates_and_local_files(self):
        import datetime as dt
        today = dt.date(2026, 12, 21)
        e = lambda st, n: {"season": st, "number": n, "airdate": "2026-01-01"}
        serie = {"locale": {1: {1: "a", 2: "b"}, 2: {1: "c"}},
                 "_scheda": {"id": 42, "status": "Ended", "stagioni_dichiarate": [1, 2],
                             "conteggi_stagioni": {"1": 2, "2": 1},
                             "_embedded": {"episodes": [e(1, 1), e(1, 2), e(2, 1)]}}}
        check = lambda: raccolta.completamenti_verificati(serie, today)
        self.assertEqual(check(), ({1, 2}, True))
        serie["_scheda"]["status"] = "Running"
        self.assertEqual(check(), ({1}, False))
        serie["_scheda"]["status"] = "Ended"
        serie["_scheda"]["_embedded"]["episodes"][1]["airdate"] = None
        self.assertEqual(check(), ({2}, False))
        serie["_scheda"]["_embedded"]["episodes"][1]["airdate"] = "2026-01-01"
        del serie["locale"][1][2]
        self.assertEqual(check(), ({2}, False))
        serie["_scheda"]["conteggi_stagioni"] = {}
        self.assertEqual(check(), (set(), False))

    def test_completion_flushes_immediately_and_only_retries_failed_channel(self):
        import tempfile
        import os
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "raccolta.json")
            state = {"storico": []}
            raccolta.accoda_notifica_serie(state, {"tipo": "episodio", "serie": "Alpha",
                "stagione": 1, "episodio": 1}, 100)
            raccolta.salva_stato(state, percorso=path)
            pc, phone = mock.Mock(return_value=True), mock.Mock(return_value=False)
            channels = {"pc": pc, "telefono": phone}
            scheduler = raccolta.PianificatoreNotificheSerie(AppFinto(), channels, percorso=path)
            with (mock.patch.object(scheduler, "aggiorna") as wake,
                  mock.patch.object(raccolta, "_file_stato", return_value=path)):
                serie = {"nome": "Alpha", "locale": {1: {1: "a"}},
                         "_scheda": {"id": 42, "status": "Ended", "stagioni_dichiarate": [1],
                                     "conteggi_stagioni": {"1": 1},
                                     "_embedded": {"episodes": [{"season": 1, "number": 1,
                                                                  "airdate": "2020-01-01"}]}}}
                with mock.patch.object(raccolta, "_file_stato", return_value=path + ".other"):
                    raccolta.aggiorna_completamenti_notifiche([serie], scheduler)
                    wake.assert_not_called()
                    self.assertNotIn("completamenti", raccolta.stato(strict=True, percorso=path)
                                     ["notifiche_serie"]["alpha"])
                raccolta.aggiorna_completamenti_notifiche([serie], scheduler)
                raccolta.aggiorna_completamenti_notifiche([serie], scheduler)
                wake.assert_called_once()
            state = raccolta.stato(strict=True, percorso=path)
            group = raccolta.notifiche_serie_pronte(state, 101)["alpha"]
            self.assertEqual(raccolta.prossima_notifica_serie(state, 101), 0)
            self.assertFalse(raccolta.invia_gruppo_serie_canali("alpha", group, channels, percorso=path))
            phone.return_value = True
            self.assertTrue(raccolta.invia_gruppo_serie_canali("alpha", group, channels, percorso=path))
            pc.assert_called_once_with("Alpha", "Serie completa: S01E01")
            self.assertEqual(raccolta.stato(strict=True, percorso=path)["notifiche_serie"], {})


class ProveDeduplicazioneListaRaccolta(unittest.TestCase):
    def test_list_notice_uses_durable_identity_after_queue_delivery(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            percorso = os.path.join(tmp, "raccolta.json")
            file = os.path.join(tmp, "Alpha.S01E01.mkv")
            with open(file, "wb") as f:
                f.write(b"episode")
            state = {"storico": [], "fatti": {}, "da_controllare": {},
                     "in_attesa": {"source": {"finale": list(raccolta._impronta(file)[:4])}}}
            voce = {"tipo": "episodio", "serie": "Alpha", "stagione": 1, "episodio": 1,
                    "sorgente": "source", "destinazione": file, "dimensione": 7,
                    "modo": "sposta", "nuovo": "Alpha.S01E01.mkv"}
            raccolta._registra_acquisizione(state, voce)
            self.assertEqual(state["storico"][-1]["notifica_episodio"], [1, 1])
            raccolta.salva_stato(state, percorso=percorso)
            group = state["notifiche_serie"]["alpha"]
            self.assertTrue(raccolta.invia_gruppo_serie_canali("alpha", group,
                {"pc": mock.Mock(return_value=True), "telefono": mock.Mock(return_value=True)},
                percorso=percorso))
            scheduler = raccolta.PianificatoreNotificheSerie(AppFinto(), {}, percorso=percorso)
            lista = [{"tipo": "episodio", "nome": "Alias", "stagione": 1, "episodio": 1,
                      "aggiunto": "2020-01-01"},
                     {"tipo": "film", "nome": "Film"},
                     {"tipo": "serie", "nome": "Alpha"}]
            analisi = [{"nome": "Alpha", "info": {"nome": "Alias"}, "locale": {1: {1: file}}}]
            with mock.patch.object(raccolta, "_file_stato", return_value=percorso):
                self.assertEqual(raccolta.filtra_arrivi_lista(lista, analisi, scheduler), lista[1:])
                nuova = dict(lista[0], aggiunto_ts=state["storico"][-1]["notifica_acquisita_ts"] + 1)
                self.assertEqual(raccolta.filtra_arrivi_lista([nuova], analisi, scheduler), [nuova])
                # An external replacement must never inherit the old notification.
                with open(file, "ab") as f:
                    f.write(b"external")
                self.assertEqual(raccolta.filtra_arrivi_lista(lista, analisi, scheduler), lista)
                scheduler.chiudi()
                self.assertEqual(raccolta.filtra_arrivi_lista(lista, analisi, scheduler), lista)

    def test_overflow_does_not_claim_detailed_list_notification(self):
        state = {}
        voce = {"tipo": "episodio", "serie": "Alpha", "stagione": 1, "episodio": 1}
        with mock.patch.object(raccolta, "MAX_GRUPPI_NOTIFICHE", 1):
            self.assertTrue(raccolta.accoda_notifica_serie(state, voce))
            self.assertTrue(raccolta.accoda_notifica_serie(state, voce))
            self.assertFalse(raccolta.accoda_notifica_serie(state, dict(voce, serie="Beta")))
            self.assertFalse(raccolta.accoda_notifica_serie(state, dict(voce, sottotitolo=True)))


if __name__ == "__main__":
    unittest.main()
