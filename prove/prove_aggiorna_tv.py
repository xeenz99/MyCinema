"""B38.6b: the Samsung TV app updated from the PC. The TV and Samsung's tools are simulated: only the owner's TV can confirm the real installation."""
import os
import sys
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "strumenti"))

import pacchetto_tv  # noqa: E402
from core import aggiorna_app, aggiorna_tv, android, dispositivi, lingua  # noqa: E402

V = "1.8.0-beta.38"
TV, IP = "tv-0123456789abcdef01234567", "192.168.1.50"
FILM = {"film": "x", "pos": 10, "durata": 100, "pausa": True}


def messaggio(chiave, **valori):
    return lingua.t("tv_app." + chiave, **valori)


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        for t in (patch.object(aggiorna_tv, "VERSIONE", V), patch.object(android, "cartella_dati", lambda: str(self.dir)),
                  patch.dict(aggiorna_tv._viste, clear=True), patch.dict(dispositivi._aperti, clear=True)):
            t.start()
            self.addCleanup(t.stop)

    def apri(self, versione=None, video=None, ident=TV, ip=IP):
        dispositivi.ascolta(ident, "TV Samsung", aggiorna_tv.APP, video, attesa=0)
        return aggiorna_tv.ricorda(ident, aggiorna_tv.APP, versione, ip)


class Versioni(Base):
    def test_stesso_numero_del_pacchetto(self):
        for v in ("1.8.0-beta.9", V, "1.8.0-rc.1", "1.8.0", "1.8.1-beta.1", "2.0.0"):
            self.assertEqual(".".join(map(str, aggiorna_tv.numero(v))), pacchetto_tv.numero(v))
        self.assertIsNone(aggiorna_tv.numero("locale"))

    def test_si_propone_solo_alla_tv_rimasta_indietro(self):
        for versione, attesa in ((None, True), ("—", True), ("1.8.37", True), ("1.8.38", False), ("1.8.39", False), ("1.8.999", False)):
            aggiorna_tv._viste.clear()
            self.apri(versione)
            self.assertEqual([x["id"] for x in aggiorna_tv.da_aggiornare()], [TV] if attesa else [], versione)
        self.apri("1.8.37")
        dispositivi.saluta(TV)   # the app was closed
        self.assertEqual(aggiorna_tv.da_aggiornare(), [])

    def test_elenco_anche_a_tv_spenta(self):
        """The Settings list keeps the TV, with its version, when it is off: then it says what to do."""
        for v in ("1.8.0-beta.9", V, "1.8.0-rc.1", "1.8.0", "1.8.1-beta.1", "2.0.0"):
            self.assertEqual(aggiorna_tv.leggibile(aggiorna_tv.numero(v)), v)
        self.assertEqual(aggiorna_tv.leggibile((0, 0, 0)), "")
        aggiorna_tv.ricorda(TV, aggiorna_tv.APP, "1.8.37", IP, "TV salotto")
        dispositivi.ascolta(TV, "TV salotto", aggiorna_tv.APP, None, attesa=0)
        riga = {"id": TV, "nome": "TV salotto", "versione": "1.8.0-beta.37", "vecchia": True, "aperta": True, "occupata": False}
        self.assertEqual(aggiorna_tv.elenco(), [riga])
        dispositivi.saluta(TV)
        aggiorna_tv._viste.clear()   # the PC restarted
        self.assertEqual(aggiorna_tv.elenco(), [dict(riga, aperta=False)])
        self.assertEqual(aggiorna_tv.da_aggiornare(), [])
        aggiorna_tv.ricorda(TV, aggiorna_tv.APP, "1.8.38", IP)
        self.assertEqual([(x["nome"], x["versione"], x["vecchia"]) for x in aggiorna_tv.elenco()], [("TV salotto", V, False)])

    def test_avviso_una_volta_per_versione(self):
        self.assertTrue(self.apri("1.8.37"))
        self.assertFalse(self.apri("1.8.37"))
        aggiorna_tv._viste.clear()   # MyCinema restarted
        self.assertFalse(self.apri("1.8.37"))
        with patch.object(aggiorna_tv, "VERSIONE", "1.8.0-beta.39"):
            aggiorna_tv._viste.clear()
            self.assertTrue(self.apri("1.8.37"))

    def test_solo_tv_nella_rete_di_casa(self):
        for ip in ("127.0.0.1", "8.8.8.8", "100.100.1.2", "fd00::1", "", None, "192.168.1.50 & calc"):
            self.assertFalse(self.apri(None, ip=ip), ip)
        self.assertFalse(aggiorna_tv.ricorda(TV, "MyCinema per Android", None, IP))
        self.assertFalse(aggiorna_tv.ricorda("../x", aggiorna_tv.APP, None, IP))
        self.assertEqual(aggiorna_tv._viste, {})


class Aggiornamento(Base):
    def setUp(self):
        super().setUp()
        self.fatti, self.collegata, self.guasto, self.durante = [], False, "", None
        self.zip = self.dir / "tv.zip"
        self.scrivi_zip()
        for t in (patch.object(aggiorna_tv, "programmi", lambda: ("tizen.bat", "sdb.exe", str(self.dir))), patch.object(aggiorna_tv, "profilo", lambda _c: "MyCinema"),
                  patch.object(aggiorna_app, "pacchetto", lambda tipo: str(self.zip) if tipo == aggiorna_app.TV and self.zip else None),
                  patch.object(aggiorna_tv, "_sdb_acceso", lambda: False), patch.object(aggiorna_tv, "_esegui", self.esegui)):
            t.start()
            self.addCleanup(t.stop)
        self.apri("1.8.37")

    def scrivi_zip(self, versione=V, cambia=lambda b: b):
        with zipfile.ZipFile(self.zip, "w") as z:
            z.writestr("MyCinema.wgt", cambia(pacchetto_tv.wgt(versione)))

    def esegui(self, comando, _secondi, _stop=None):
        c = comando[1]
        self.fatti.append(c)
        if c == "connect" and self.guasto != "rifiuta":
            self.collegata = True
        if c == "devices":
            return 0, "List of devices attached\n" + (f"{IP}:26101     \tdevice\tUE50U8090F\n" if self.collegata else "")
        if c == "package":
            self.assertEqual(comando[2:6], ["-t", "wgt", "-s", "MyCinema"])
            if self.guasto != "firma":
                Path(comando[7], "MyCinema.wgt").write_bytes(b"signed")
            if self.durante:
                self.durante()
        if c == "install":
            self.assertEqual(comando[2:6], ["-n", "MyCinema.wgt", "-s", f"{IP}:26101"])
            self.assertTrue(Path(comando[7], "MyCinema.wgt").is_file())
            return 0, {"certificato": "Check certificate error : :Invalid certificate chain", "installa": "Failed to install"}.get(self.guasto, "Tizen application is successfully installed.")
        return 0, ""

    def rifiutata(self, chiave, **valori):
        with self.assertRaises(aggiorna_tv.Impossibile) as e:
            aggiorna_tv.aggiorna(TV)
        self.assertEqual(str(e.exception), messaggio(chiave, **valori))

    def test_firma_installa_riapre_e_si_scollega(self):
        detti = []
        self.assertEqual(aggiorna_tv.aggiorna(TV, detti.append), messaggio("fatto"))
        self.assertEqual(self.fatti, ["start-server", "devices", "connect", "devices", "package", "install", "run", "disconnect", "kill-server"])
        self.assertEqual(detti, [messaggio(k) for k in ("scarico", "collego", "firmo", "installo")])
        self.assertEqual(aggiorna_tv.da_aggiornare(), [])
        self.apri("1.8.38")
        self.assertEqual(aggiorna_tv.da_aggiornare(), [])

    def test_un_collegamento_gia_aperto_resta(self):
        self.collegata = True
        with patch.object(aggiorna_tv, "_sdb_acceso", lambda: True):
            aggiorna_tv.aggiorna(TV)
        self.assertEqual(self.fatti, ["start-server", "devices", "package", "install", "run"])

    def test_mai_mentre_guarda(self):
        self.apri("1.8.37", video=FILM)
        self.rifiutata("occupata")
        self.assertEqual(self.fatti, [])
        self.apri("1.8.37")
        self.durante = lambda: self.apri("1.8.37", video=FILM)   # a film started while the PC was signing
        self.rifiutata("occupata")
        self.assertNotIn("install", self.fatti)
        self.assertEqual(self.fatti[-2:], ["disconnect", "kill-server"])

    def test_tv_spenta_o_sconosciuta(self):
        dispositivi.saluta(TV)
        self.rifiutata("spenta")
        self.assertEqual(self.fatti, [])

    def test_ogni_guasto_ha_il_suo_motivo_e_non_toglie_l_app(self):
        for guasto, chiave, valori in (("rifiuta", "rifiuta", {}), ("firma", "firma", {"profilo": "MyCinema"}), ("certificato", "certificato", {}), ("installa", "non_installata", {})):
            self.guasto, self.collegata, self.fatti = guasto, False, []
            self.rifiutata(chiave, **valori)
            self.assertNotIn("uninstall", self.fatti)
            self.assertEqual(self.fatti[-2:], ["disconnect", "kill-server"])
            self.assertEqual(len(aggiorna_tv.da_aggiornare()), 1)   # it can be tried again

    def test_pacchetto_sbagliato_non_arriva_alla_tv(self):
        self.scrivi_zip("1.8.0-beta.37")
        self.rifiutata("pacchetto")
        self.scrivi_zip(cambia=lambda b: b[:200])
        self.rifiutata("pacchetto")
        self.zip.write_bytes(b"x")
        self.rifiutata("pacchetto")
        self.zip = None
        self.rifiutata("pacchetto")
        self.assertEqual(self.fatti, [])


class Programmi(Base):
    def test_profilo(self):
        dati = self.dir / "dati"
        (dati / "profile").mkdir(parents=True)
        (self.dir / "sdk.info").write_text(f"TIZEN_SDK_INSTALLED_PATH=x\nTIZEN_SDK_DATA_PATH={dati}\n", encoding="utf-8")
        for testo, atteso in (('<profiles active="Altro"><profile name="Altro"/><profile name="MyCinema"/></profiles>', "MyCinema"),
                              ('<profiles active="Casa mia"><profile name="Casa mia"/></profiles>', "Casa mia"),
                              ('<profiles active="a&amp;b"><profile name="a&amp;b"/></profiles>', "CineFresh"), ("rotto", "CineFresh"),
                              ('<profiles active="Altro"><profile name="CineFresh"/><profile name="Altro"/></profiles>', "CineFresh")):
            (dati / "profile" / "profiles.xml").write_text(testo, encoding="utf-8")
            with patch("os.path.expanduser", lambda _p: str(self.dir / "nessuno")):
                self.assertEqual(aggiorna_tv.profilo(str(self.dir)), atteso)

    def test_dove_li_cerca(self):
        c = self.dir / "studio"
        with patch.dict(os.environ, {"TIZEN_STUDIO": str(c)}), patch("os.path.expanduser", lambda _p: str(self.dir / "nessuno")):
            with self.assertRaises(aggiorna_tv.Impossibile):
                aggiorna_tv.programmi()
            for p in ("tools/ide/bin/tizen.bat", "tools/sdb.exe"):
                (c / p).parent.mkdir(parents=True, exist_ok=True)
                (c / p).write_text("")
            self.assertEqual(aggiorna_tv.programmi()[2], str(c))

    def test_riga_di_un_bat(self):
        with patch.dict(os.environ, {"COMSPEC": "cmd"}):
            self.assertEqual(aggiorna_tv._riga(["C:\\a b\\tizen.bat", "package", "C:\\x & y"]), '"cmd" /d /s /c ""C:\\a b\\tizen.bat" "package" "C:\\x & y""')
        for no in ("%PATH%", 'a" & calc'):
            with self.assertRaises(aggiorna_tv.Impossibile):
                aggiorna_tv._riga(["tizen.bat", no])
        self.assertEqual(aggiorna_tv._riga(["sdb.exe", "devices"]), ["sdb.exe", "devices"])

    def test_tempo_scaduto_e_chiusura(self):
        lento = [sys.executable, "-c", "import time; print('x', flush=True); time.sleep(60)"]
        with self.assertRaises(aggiorna_tv.Impossibile):
            aggiorna_tv._esegui(lento, 1)
        stop = threading.Event()
        stop.set()
        with self.assertRaises(aggiorna_tv.Impossibile):
            aggiorna_tv._esegui(lento, 60, stop)
        self.assertEqual(aggiorna_tv._esegui([sys.executable, "-c", "print('ciao')"], 30)[1].strip(), "ciao")

    @unittest.skipUnless(os.name == "nt", "real .bat")
    def test_un_bat_vero_riceve_i_nomi_interi(self):
        c = self.dir / "Tizen & C"
        c.mkdir()
        (c / "tizen.bat").write_text("@echo off\r\necho %1 %2\r\n", encoding="ascii")
        codice, testo = aggiorna_tv._esegui([str(c / "tizen.bat"), "package", str(c)], 30)
        self.assertEqual((codice, testo.strip()), (0, f'"package" "{c}"'))


class SoloDalPC(Base):
    def test_azione(self):
        from core.ui_web_pagine import Pagine
        self.assertNotIn("aggiorna_tv", Pagine.DAL_TELEFONO)
        finto = SimpleNamespace(app=SimpleNamespace(), _job=lambda *_a: self.fail("started from a phone"))
        self.assertFalse(Pagine.a_aggiorna_tv(finto, {"_remoto": True, "id": TV})["ok"])

    def test_la_tv_dice_la_sua_versione(self):
        self.assertIn("versione: App.versione()", (ROOT / "tv/js/ascolto.js").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
