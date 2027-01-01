"""Campanella: archivio delle notifiche per profilo, con file temporanei e senza finestre reali."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import notifiche_recenti as nr


class ProveNotificheRecenti(unittest.TestCase):
    def setUp(self):
        cartella = tempfile.TemporaryDirectory()
        self.addCleanup(cartella.cleanup)
        self.file = os.path.join(cartella.name, "profilo", "notifiche.json")
        self.ora = 1_000_000.0
        for p in (patch.object(nr, "_file", side_effect=lambda: self.file),
                  patch.object(nr.time, "time", side_effect=lambda: self.ora)):
            p.start()
            self.addCleanup(p.stop)

    def test_ordine_limite_destinazione_e_ripetizioni(self):
        self.assertEqual((nr.elenco(), nr.non_lette()), ([], 0))
        self.assertTrue(nr.registra("Nuovi episodi usciti", "A"))
        self.assertFalse(nr.registra("Nuovi episodi usciti", "A"))   # delivery retry
        self.ora += nr.RIPETUTA
        self.assertTrue(nr.registra("Nuovi episodi usciti", "A"))
        self.assertTrue(nr.registra("Titolo libero", "B"))
        self.assertEqual([(v["testo"], v["pagina"]) for v in nr.elenco()], [("B", ""), ("A", "uscite"), ("A", "uscite")])
        for n in range(nr.MASSIMO + 5):
            nr.registra("x", str(n))
        voci = nr.elenco()
        self.assertEqual((len(voci), voci[0]["testo"]), (nr.MASSIMO, str(nr.MASSIMO + 4)))
        self.assertEqual(len({v["id"] for v in voci}), nr.MASSIMO)
        self.assertEqual([v["id"] for v in voci], sorted((v["id"] for v in voci), reverse=True))

    def test_un_avviso_di_stato_prende_il_posto_del_vecchio(self):
        for n in (3, 4):
            nr.registra("Già visti", f"{n} file")
        nr.registra("Loki", "S01E04")
        self.assertEqual([(v["titolo"], v["testo"]) for v in nr.elenco()], [("Loki", "S01E04"), ("Già visti", "4 file")])
        self.assertTrue(nr.gia_detto("Già visti", "4 file"))
        self.assertFalse(nr.gia_detto("Già visti", "5 file"))

    def test_lettura_non_copre_una_notifica_arrivata_dopo(self):
        nr.registra("a", "1")
        vista = nr.elenco()[0]["id"]
        nr.registra("a", "2")
        self.assertEqual(nr.segna_lette(vista), 1)
        self.assertEqual([(v["testo"], v["letta"]) for v in nr.elenco()], [("2", False), ("1", True)])
        for errata in (None, "1", 1.5, True):
            with self.assertRaises(ValueError):
                nr.segna_lette(errata)
        self.assertEqual(nr.non_lette(), 1)

    def test_file_danneggiato_e_errore_non_bloccano_la_notifica(self):
        os.makedirs(os.path.dirname(self.file))
        for contenuto in ("{rotto", "null", json.dumps([{"id": 1}, "x"])):
            Path(self.file).write_text(contenuto, encoding="utf-8")
            self.assertEqual(nr.elenco(), [])
        self.assertTrue(nr.annota("a", "1"))
        with patch.object(nr, "_salva", side_effect=OSError("disco pieno")), self.assertLogs(level="ERROR"):
            self.assertFalse(nr.annota("a", "2"))
        self.assertEqual(len(nr.elenco()), 1)

    def test_profili_separati(self):
        nr.registra("a", "primo profilo")
        self.file = self.file.replace("profilo", "altro")
        self.assertEqual(nr.elenco(), [])

    def test_pagina_remota_senza_percorsi(self):
        from core.ui_web_pagine import Pagine
        nr.registra("Raccolta: da controllare", r"Non riuscito: C:\Users\nome\film.mkv")
        pagine = Pagine(None, SimpleNamespace())
        self.assertIn("C:", pagine.pagina("notifiche", {})["voci"][0]["testo"])
        remota = pagine.pagina("notifiche", {"_remoto": ["1"]})
        self.assertNotIn("Users", repr(remota))
        self.assertTrue(pagine.fai({"azione": "notifiche_lette", "fino": remota["voci"][0]["id"], "_remoto": True})["ok"])
        self.assertFalse(pagine.fai({"azione": "notifiche_lette", "fino": "tutte"})["ok"])
        self.assertEqual(nr.non_lette(), 0)

    def test_cancellare_una_o_tutte(self):
        from core.ui_web_pagine import Pagine
        for n in "abc":
            nr.registra(n, n)
            self.ora += 1
        c, b, a = [v["id"] for v in nr.elenco()]
        pagine = Pagine(None, SimpleNamespace())
        self.assertEqual(pagine.fai({"azione": "notifiche_cancella", "id": b, "_remoto": True}), {"ok": True, "n": 1, "nuove": 2})
        self.assertEqual([v["titolo"] for v in nr.elenco()], ["c", "a"])
        self.assertEqual(nr.cancella(fino=a), 1)   # "c" arrived after the list was opened: it stays
        self.assertEqual([v["titolo"] for v in nr.elenco()], ["c"])
        self.assertFalse(pagine.fai({"azione": "notifiche_cancella"})["ok"])
        self.assertEqual(len(nr.elenco()), 1)

    def test_avvisi_per_l_app_del_telefono(self):
        """Only new and unread ones, without paths; asking for them is not using MyCinema, so the PC may still sleep."""
        import http.client
        import threading
        from http.server import ThreadingHTTPServer
        from core import impostazioni, notifiche_tel, ui_web
        nr.registra("a", "vecchio")
        prima = nr.elenco()[0]["id"]
        self.ora += 1
        nr.registra("b", r"C:\Users\nome\film.mkv")
        with patch.object(notifiche_tel, "attive", return_value=False), patch.object(impostazioni, "carica", return_value={}):
            self.assertEqual([v["titolo"] for v in nr.dopo(prima)["voci"]], ["b"])
            self.assertEqual((nr.dopo(-1)["voci"], nr.dopo("x")["voci"], nr.dopo(prima)["ultimo"]), ([], [], prima + 1000))
            s = ui_web.Server(SimpleNamespace(after=lambda *a: None)).avvia()
            s.httpd_tel = ThreadingHTTPServer(("127.0.0.1", 0), s._gestore)
            s.httpd_tel.remoto = True
            threading.Thread(target=s.httpd_tel.serve_forever, daemon=True).start()
            self.addCleanup(lambda: [x() for h in (s.httpd, s.httpd_tel) for x in (h.shutdown, h.server_close)])

            def chiedi(cosa=f"/api/avvisi?dopo={prima}"):
                c = http.client.HTTPConnection("127.0.0.1", s.httpd_tel.server_address[1], timeout=5)
                c.request("GET", cosa)
                r = c.getresponse()
                return r.status, r.read().decode()
            self.assertIn(chiedi()[0], (401, 403))   # no PIN, no alerts
            with patch.object(s, "_sessione_ok", return_value=True):
                stato, testo = chiedi()
                self.assertEqual(chiedi("/api/visione")[0], 200)   # asked by every open app, by itself: a screen left on is not somebody
            self.assertEqual(stato, 200)
            self.assertIn('"b"', testo)
            self.assertNotIn("Users", testo)
            self.assertEqual(s.ultimo_telefono, 0.0)
            with patch.object(s, "_sessione_ok", return_value=True):
                chiedi("/api/riprese")
            self.assertGreater(s.ultimo_telefono, 0)
        nr.segna_lette(prima + 1000)
        self.assertEqual(nr.dopo(prima)["voci"], [])


class ClicSuNotifica(unittest.TestCase):
    """A click on a Windows notification opens its page, in the window already open or in a new one."""
    def test_il_clic_porta_alla_pagina_dell_ultima(self):
        from core import sfondo
        aperte, icona = [], []

        class Finta:
            def __init__(self, *a):
                self._message_handlers = {5: self._on_notify, 6: print}
                icona.append(self)

            def _on_notify(self, w, comando):
                aperte.append(("icon", comando))

            def run_detached(self):
                pass

            def notify(self, testo, titolo):
                pass
        pystray = SimpleNamespace(Icon=Finta, MenuItem=lambda *a, **k: None, Menu=type("Menu", (), {"SEPARATOR": None, "__init__": lambda self, *a: None}))
        with patch.dict(sys.modules, pystray=pystray):
            i = sfondo.Icona(None, lambda f: f(), aperte.append, None)
        i.notifica("Nuovi episodi usciti", "x", nr.pagina_di("Nuovi episodi usciti"))
        icona[0]._message_handlers[5](0, 0x0405)
        icona[0]._message_handlers[5](0, 0x0202)   # a click on the icon keeps working
        i.notifica("Altro", "x")
        icona[0]._message_handlers[5](0, 0x0405)
        self.assertEqual(aperte, ["uscite", ("icon", 0x0202), ""])

    def test_finestra_aperta_o_nuova(self):
        from core import dispositivi, ui_web
        dispositivi._aperti.clear()
        self.addCleanup(dispositivi._aperti.clear)
        for ident, app, nome in (("finestra1", "MyCinema", "PC"), ("telefono1", "MyCinema web", "Android (browser)")):
            dispositivi.ascolta(ident, nome, app, None, 0)
        s = object.__new__(ui_web.Server)
        s.porta, s.chiave = 1, "k"
        s.finestra = type("P", (), {"poll": lambda self: None, "pid": 1})()
        with patch.object(ui_web, "porta_davanti") as davanti:
            self.assertTrue(s.apri_finestra("raccolta"))
        davanti.assert_called_once()
        self.assertEqual(dispositivi.ascolta("finestra1", "PC", "MyCinema", None, 0), [{"ordine": "pagina", "pagina": "raccolta"}])
        self.assertEqual(dispositivi.ascolta("telefono1", "x", "MyCinema web", None, 0), [])
        s.finestra = None
        with patch.object(ui_web.subprocess, "Popen") as avvia:
            s.apri_finestra("uscite")
            s.apri_finestra()
        self.assertTrue(avvia.call_args_list[0].args[0][-1].endswith("/?t=k#/uscite"))


if __name__ == "__main__":
    unittest.main()
