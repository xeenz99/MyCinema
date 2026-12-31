"""What MyCinema does by itself: the "are you awake?" watcher, the minute-by-minute guardian (sleep,
work paused while watching or playing), releases, weekly summary."""
import datetime as dt
import sys
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import compiti, impostazioni, notifiche_tel, raccolta, riepilogo, sonno, spegnimento, pc, visti  # noqa: E402
from prove.prove_sottotitoli_scaricati import Cartella  # noqa: E402

TICK = sonno.TICK


def sessione(item="e1", pos=0, durata=2700, pausa=False, serie="Dark", ep=1, **altro):
    it = {"Id": item, "RunTimeTicks": durata * TICK, "Name": "Film", "Type": "Episode" if serie else "Movie"}
    if serie:
        it.update(SeriesName=serie, ParentIndexNumber=1, IndexNumber=ep)
    return dict({"Id": "tv", "Client": "App MyCinema", "DeviceName": "TV salotto", "NowPlayingItem": it,
                 "PlayState": {"PositionTicks": pos * TICK, "IsPaused": pausa}}, **altro)


class ProveSeiSveglio(Cartella):
    def setUp(self):
        super().setUp()
        self.g = sonno.Guardiano()
        impostazioni.imposta("sonno_quando", "sempre")

    def vai(self, t, *sessioni):
        return [(a[0], a[2].get("titolo") or a[2].get("quarto")) for a in self.g.controlla(sessioni, 1000 + t)]

    def test_di_giorno_nessuna_domanda(self):
        """The owner was asked at a quarter of a movie in the afternoon: only at night, unless chosen."""
        impostazioni.imposta("sonno_quando", "notte")
        ora = self.applica(patch.object(sonno.time, "localtime", return_value=SimpleNamespace(tm_hour=16, tm_min=0)))
        film = lambda pos: sessione("f", pos, 7200, serie=None)   # noqa: E731
        self.vai(0, film(1750))
        self.assertEqual(self.vai(60, film(1810)), [])
        ora.return_value.tm_hour = 23
        self.vai(1740, film(3490))
        self.assertEqual(self.vai(1860, film(3610)), [("film", "Film")])   # half way, at night
        self.g = sonno.Guardiano()
        ora.return_value.tm_hour = 16
        self.vai(0, sessione(pos=2600))
        self.assertEqual(self.vai(120, sessione("e2", 5, ep=2)), [])
        self.assertEqual(self.vai(400, sessione("e2", 285, ep=2)), [])     # and it goes on playing

    def test_episodio_partito_da_solo_senza_risposta(self):
        self.vai(0, sessione(pos=2500))
        self.assertEqual(self.vai(60, sessione(pos=2560)), [])
        self.assertEqual(self.vai(120, sessione("e2", 5, ep=2)), [("chiedi", "Dark S01E02")])
        self.assertEqual(self.vai(150, sessione("e2", 35, ep=2)), [])
        self.assertEqual(self.vai(200, sessione("e2", 85, ep=2)), [("pausa", "Dark S01E01")])   # back to the last sure point
        self.assertEqual(self.vai(260, sessione("e2", 85, pausa=True, ep=2)), [])
        s = sonno.segnalibri()[0]
        self.assertEqual((s["posizione"], s["dispositivo"], s["andati_avanti"], s["titoli_avanti"]), (2500, "TV salotto", ["e1", "e2"], ["Dark S01E01", "Dark S01E02"]))
        with patch.object(sonno.time, "time", return_value=2000):
            self.assertEqual(sonno.titoli_recenti(), {"Dark S01E01", "Dark S01E02"})   # never proposed for deletion
        with patch.object(sonno.time, "time", return_value=2000 + 8 * 86400):
            self.assertEqual(sonno.titoli_recenti(), set())
        sonno.aggiorna_segnalibro(dict(s, ripristinato=True))
        self.assertTrue(sonno.segnalibri()[0]["ripristinato"])
        sonno.togli_segnalibro(s["quando"])
        self.assertEqual(sonno.segnalibri(), [])

    def test_conto_di_chi_va_avanti_da_solo(self):
        """Owner, 31 Dec: asleep with Loki on, five episodes went on, were marked watched and deleted. Now the ones nobody touched are known."""
        ora = self.applica(patch.object(sonno.time, "localtime", return_value=SimpleNamespace(tm_hour=16, tm_min=0)))
        impostazioni.imposta("sonno_quando", "notte")
        def serata(*tocchi, primo=1, t=0, fino=5):   # episodes of 45 minutes, one after the other; a touch is an answer in the middle of one
            for n in range(primo, fino):
                for pos in (0, 1200, 2600):
                    s = sessione(f"e{n}", pos, ep=n)
                    s["PlayState"]["Sveglio"] = sum(x < n or x == n and pos > 0 for x in tocchi)
                    self.vai(t + (n - primo) * 2700 + pos, s)
            return sorted(sonno.andati_da_soli())
        self.assertEqual(serata(), ["Dark S01E03", "Dark S01E04"])   # by day the first that starts by itself is normal
        self.g = sonno.Guardiano()
        self.assertEqual(serata(1, 2, 3, 4, t=100000), [])           # watched again another day, somebody was there
        self.g = sonno.Guardiano()
        ora.return_value.tm_hour = 2
        impostazioni.imposta("sonno_attivo", False)                  # no question, but the count goes on
        self.assertEqual(serata(t=200000), ["Dark S01E02", "Dark S01E03", "Dark S01E04"])
        self.g = sonno.Guardiano()
        self.vai(200000 + 4 * 2700, sessione("e4", 2690, ep=4))       # only the PC started again: nobody came
        self.assertIn("Dark S01E04", sonno.andati_da_soli())
        self.vai(200000 + 4 * 2700 + 60, sessione("e4", 2690, pausa=True, ep=4))
        self.assertEqual(sorted(sonno.andati_da_soli()), ["Dark S01E02", "Dark S01E03"])   # paused by hand

    def test_titoli_di_coda_lunghi(self):
        """Owner, 29 Dec: asleep, in the morning the series was further on. The next episode starts with the credits, eight minutes before the end."""
        def ep(n, pos, coda=1680, **stato):
            s = sessione(f"e{n}", pos, 2160, ep=n)
            s["NowPlayingItem"]["CodaS"] = coda
            s["PlayState"].update(stato)
            return s
        self.vai(0, ep(1, 1580))
        self.vai(60, ep(1, 1640))   # the last known position is before the credits
        self.assertEqual(self.vai(120, ep(2, 10)), [("chiedi", "Dark S01E02")])
        self.assertEqual(self.vai(200, ep(2, 90)), [("pausa", "Dark S01E01")])
        self.assertEqual(sonno.segnalibri()[0]["posizione"], 1580)
        for nome, prima, dopo in (("another episode chosen half way", ep(1, 900), ep(5, 3)), ("credits not known yet", ep(1, 1640, 0), ep(2, 10)),
                                  ("paused before the credits", ep(1, 1640, IsPaused=True), ep(2, 10)), ("«next» pressed in the credits", ep(1, 1690), ep(2, 10, Sveglio=7.0))):
            with self.subTest(nome):
                self.g = sonno.Guardiano()
                self.vai(0, prima)
                self.assertEqual(self.vai(60, dopo), [])
                dopo["PlayState"]["PositionTicks"] += 300 * TICK
                self.assertEqual(self.vai(360, dopo), [])

    def test_basta_pausa_salto_o_scelta_per_dire_sveglio(self):
        for nome, dopo in (("pausa", sessione("e2", 30, pausa=True, ep=2)), ("salto", sessione("e2", 900, ep=2)), ("altro episodio", sessione("e7", 3, ep=7))):
            with self.subTest(nome):
                self.g = sonno.Guardiano()
                self.vai(0, sessione(pos=2600))
                self.assertEqual(self.vai(60, sessione("e2", 5, ep=2)), [("chiedi", "Dark S01E02")])
                self.vai(90, dopo)
                pos = dopo["PlayState"]["PositionTicks"] / TICK
                item = dopo["NowPlayingItem"]
                self.assertEqual(self.vai(300, sessione(item["Id"], pos + (0 if item["Id"] == "e2" and nome == "pausa" else 210), pausa=nome == "pausa", ep=item["IndexNumber"])), [])
        self.assertEqual(sonno.segnalibri(), [])

    def test_film_ogni_quarto_solo_se_ci_arrivi_guardando(self):
        film = lambda pos, **k: sessione("f", pos, 7200, serie=None, **k)   # noqa: E731
        self.vai(0, film(1750))
        self.assertEqual(self.vai(60, film(1810)), [("film", "Film")])
        self.assertEqual(self.vai(120, film(1870)), [])
        self.assertEqual(self.vai(180, film(3700)), [])   # jumped past half: not asked
        self.vai(240, film(3760))
        self.vai(1840, film(5360))
        self.assertEqual(self.vai(1900, film(5420)), [("film", "Film")])
        impostazioni.imposta("sonno_attivo", False)
        self.assertEqual(self.g.controlla([film(1)], 9999), [])

    def test_davanti_al_pc_solo_il_conto(self):
        """On the screen of the PC and in a browser no question is asked, but who falls asleep there does not lose episodes either."""
        def pc(n, pos, sveglio=None, app="MyCinema"):
            d = {"id": "web-1", "nome": "PC", "app": app, "sveglio": sveglio, "video": {"serie": "s", "st": 1, "ep": n, "pos": pos, "durata": 2700, "pausa": False}}
            return sonno.sessioni_nostre([d], lambda v: {"tipo": "episodio", "serie": "Dark", "stagione": 1, "episodio": v["ep"]})
        for app in ("MyCinema", "MyCinema web"):
            self.g = sonno.Guardiano()
            sonno.c_era_qualcuno("Dark S01E02")
            for t, s in ((0, pc(1, 2600, app=app)), (120, pc(2, 5, app=app)), (400, pc(2, 285, app=app))):
                self.assertEqual(self.g.controlla(s, 1000 + t), [])
            with patch.object(sonno, "e_notte", return_value=True):
                self.g = sonno.Guardiano()
                self.assertEqual([self.g.controlla(pc(n, p, app=app), 9000 + t) for t, n, p in ((0, 1, 2600), (120, 2, 5), (400, 2, 285))], [[], [], []])
                self.assertEqual(list(sonno.andati_da_soli()), ["Dark S01E02"])
                self.g.controlla(pc(2, 345, 55.0, app), 9460)            # the mouse moved
                self.assertEqual(sonno.andati_da_soli(), {})

    def test_ignora_il_player_di_mycinema_e_dimentica_chi_chiude(self):
        self.vai(0, sessione(Client="MyCinema"), {"Id": "x"})
        self.assertEqual(self.g.stato, {})
        self.vai(0, sessione())
        self.vai(60)
        self.vai(60 + sonno.ASSENTE)
        self.assertEqual(self.g.stato, {})

    def test_salti_da_soli_e_preparazione_non_dicono_sveglio(self):
        """Owner, 31 Dec: asleep with Loki on the TV, he woke up in the next season."""
        def ep(n, pos, salti=((20, 100), (130, 160)), **stato):
            s = sessione(f"e{n}", pos, ep=n)
            s["NowPlayingItem"]["Salti"] = list(salti)
            s["PlayState"].update(stato)
            return s
        chiede, pausa = [("chiedi", "Dark S01E02")], [("pausa", "Dark S01E01")]
        for nome, passi in (("recap skipped by the app", (ep(2, 5), ep(2, 125), ep(2, 150))), ("recap and opening together", (ep(2, 5), ep(2, 160), ep(2, 200))),
                            ("waiting for data", (ep(2, 5), ep(2, 5), ep(2, 7)))):
            with self.subTest(nome):
                self.g = sonno.Guardiano()
                self.vai(0, ep(1, 2600))
                self.assertEqual(self.vai(60, passi[0]), chiede)
                self.assertEqual(self.vai(100, passi[1]), [])
                self.assertEqual(self.vai(140, passi[2]), pausa)
        with self.subTest("the check falls while the next episode is being prepared"):
            self.g = sonno.Guardiano()
            self.vai(0, ep(1, 2600))
            self.vai(60)
            self.assertEqual(self.vai(100, ep(2, 5)), chiede)
        for nome, dopo in (("a real jump", ep(2, 900)), ("back to the beginning", ep(2, 0, salti=())), ("a key on the remote", ep(2, 45, Sveglio=9.0))):
            with self.subTest(nome):
                self.g = sonno.Guardiano()
                self.vai(0, ep(1, 2600))
                self.assertEqual(self.vai(60, ep(2, 5)), chiede)
                self.vai(70, ep(2, 40, salti=()) if nome == "back to the beginning" else ep(2, 15))
                self.vai(100, dopo)
                pos = dopo["PlayState"]["PositionTicks"] / TICK
                self.assertEqual(self.vai(160, ep(2, pos + 60, Sveglio=dopo["PlayState"].get("Sveglio"))), [])
        self.g = sonno.Guardiano()
        self.vai(0, ep(1, 500))
        self.vai(60)
        self.vai(100, ep(1, 495))   # closed and opened again: someone is there
        self.assertEqual(self.g.stato["tv"]["segno_pos"], 495)


class MinutoPrimaDiSpegnere(Cartella):
    """The minute is counted by MyCinema: «shutdown /t 60» would close the open programs by force (beta.32 did)."""
    def prova(self, guarda=False, telefono=0, fermo_da=9999.0, chiesto=False, annulla=False, azione="spegni"):
        ora = [1000.0]
        app = SimpleNamespace(after=lambda _ms, f: f(), notifica=MagicMock(), ui=SimpleNamespace(ultimo_telefono=telefono))
        with patch.object(spegnimento.time, "monotonic", side_effect=lambda: ora[0]), patch.object(spegnimento.threading, "Thread") as filo, \
                patch.object(compiti, "_player_protegge_riposo", side_effect=lambda _: guarda and ora[0] > 1020), \
                patch.object(pc, "secondi_inattivo", return_value=fermo_da), patch.object(pc.subprocess, "Popen") as comando, patch.object(pc, "sospendi") as riposo:
            self.assertTrue(spegnimento.avvia(app, azione, chiesto))
            self.assertFalse(spegnimento.avvia(app))   # one at a time
            corrente = spegnimento.in_corso()
            self.assertEqual(corrente, {"id": corrente["id"], "azione": azione, "fra": 60})
            self.assertTrue(corrente["id"])
            app.notifica.assert_called_once()
            args = filo.call_args.kwargs["args"]
            args[1].annullato.wait = lambda s: ora.__setitem__(0, ora[0] + s) or annulla and spegnimento.annulla() and args[1].annullato.is_set()
            spegnimento._attendi(*args)
        self.assertIsNone(spegnimento.in_corso())
        return comando.call_args.args[0] if comando.called else "riposo" if riposo.called else None

    def test_chi_arriva_lo_annulla(self):
        self.assertEqual(self.prova(), ["shutdown", "/s", "/t", "0"])   # an unsaved document stops it
        self.assertEqual(self.prova(telefono=900), ["shutdown", "/s", "/t", "0"])   # used before, not now
        for caso in (dict(guarda=True), dict(telefono=1002), dict(fermo_da=1), dict(annulla=True), dict(chiesto=True, annulla=True), dict(chiesto=True, fermo_da=1)):
            with self.subTest(caso):
                self.assertIsNone(self.prova(**caso))
        self.assertFalse(spegnimento.annulla())

    def test_chiesto_dal_telefono_non_si_annulla_da_solo(self):
        """Whoever asked keeps the app open: that alone must not stop the shutdown."""
        self.assertEqual(self.prova(chiesto=True, telefono=1002), ["shutdown", "/s", "/t", "0"])
        self.assertEqual(self.prova(chiesto=True, azione="sospendi"), "riposo")

    def test_annulla_al_confine_del_comando(self):
        a = spegnimento.Arresto("spegni", True)
        def preferenze():
            self.assertTrue(spegnimento.annulla())
            return {}
        with patch.object(spegnimento, "_attuale", a), patch.object(spegnimento, "PREAVVISO_S", 0), \
                patch.object(impostazioni, "carica", preferenze), patch.object(pc, "spegni") as comando:
            self.assertFalse(spegnimento._attendi(None, a))
            comando.assert_not_called()

    def test_annulla_preciso_e_preavviso_distinto(self):
        vecchio = spegnimento.Arresto("spegni", True)
        nuovo = spegnimento.Arresto("sospendi", False)
        self.assertNotEqual(vecchio.ident, nuovo.ident)
        with patch.object(spegnimento, "_attuale", nuovo):
            self.assertFalse(spegnimento.annulla(vecchio.ident))
            self.assertFalse(nuovo.annullato.is_set())
            self.assertEqual(spegnimento.in_corso()["id"], nuovo.ident)
            self.assertTrue(spegnimento.annulla(nuovo.ident))
            self.assertIsNone(spegnimento.in_corso())
            self.assertFalse(spegnimento.annulla(nuovo.ident))
        with patch.object(spegnimento, "_attuale", None), patch.object(spegnimento.threading, "Thread") as filo:
            app = SimpleNamespace(after=lambda *_: None)
            esito = spegnimento.avvia(app, dettagli=True)
            a = filo.call_args.kwargs["args"][1]
            self.assertEqual(esito["id"], a.ident)
            self.assertFalse(spegnimento.avvia(app, "sospendi", dettagli=True))
            self.assertEqual(spegnimento.in_corso()["id"], a.ident)

    def test_si_forza_solo_se_scelto(self):
        impostazioni.imposta("spegni_forzato", True)
        self.assertEqual(self.prova(), ["shutdown", "/s", "/f", "/t", "0"])


class Guardiano(Cartella):
    """Runs the real minute loop: threads and timers executed in place, clock moved by the test."""
    def setUp(self):
        super().setUp()
        self.ora = 1_000_000.0
        self.app = SimpleNamespace(_chiusura=threading.Event(), after=lambda _ms, f, *a: f(*a), notifica=MagicMock(), ui=None, archivio_media=MagicMock(analisi=[]))
        self.programmati = []
        self.applica(patch.object(compiti.ciclo_vita, "programma", side_effect=lambda app, stop, ms, f: self.programmati.append(f)))
        self.applica(patch.object(compiti.ciclo_vita, "programma_timer", side_effect=lambda app, stop, ms, f: self.programmati.append(f)))
        self.applica(patch.object(compiti.ciclo_vita, "avvia_thread", side_effect=lambda app, stop, f, args=(), kwargs=None, nome=None: f(*args, **(kwargs or {})) or True))
        self.applica(patch.object(compiti.time, "time", side_effect=lambda: self.ora))
        self.applica(patch.object(compiti, "archivio", return_value=self.app.archivio_media))
        self.guarda = self.applica(patch.object(compiti, "_player_protegge_riposo", return_value=False))
        self.s = SimpleNamespace()
        for nome, valore in dict(secondi_inattivo=0, schermo_intero_attivo=False, sospendi=None, tieni_sveglio=None).items():
            setattr(self.s, nome, self.applica(patch.object(pc, nome, return_value=valore)))
        self.applica(patch("core.visti_telefono.gestisci_risposte", return_value=[]))
        self.applica(patch.object(riepilogo, "da_mandare", return_value=False))
        self.avviso = self.applica(patch.object(notifiche_tel, "invia"))
        compiti.avvia_guardiano_streaming(self.app)

    def minuti(self, n=1, passo=60):
        for _ in range(n):
            self.ora += passo
            giro, self.programmati = self.programmati[-1], []
            giro()

    def test_pc_fermo_va_a_riposo_solo_se_nessuno_lo_usa(self):
        impostazioni.imposta("riposo_min", "30 min")
        self.minuti(12)
        self.s.sospendi.assert_not_called()   # in use
        self.s.secondi_inattivo.return_value = 1801
        self.s.schermo_intero_attivo.return_value = True
        self.minuti()
        self.s.schermo_intero_attivo.return_value = False
        self.app.guardando = True
        self.guarda.return_value = True
        self.minuti(2)
        self.s.sospendi.assert_not_called()
        self.guarda.return_value = False
        self.app.ui = SimpleNamespace(telefono_attivo=lambda s: True)
        self.minuti(7)
        self.s.sospendi.assert_not_called()   # someone browses from the phone
        self.app.ui = None
        self.minuti()
        self.s.sospendi.assert_called_once_with()

    def test_di_notte_bastano_venti_minuti(self):
        """Asleep in front of the TV: the PC rests, or switches off if chosen; by day it still waits."""
        impostazioni.imposta("riposo_min", "Mai")   # the night has its own rule
        spegni = self.applica(patch.object(spegnimento, "avvia"))   # it waits a real minute
        ora = self.applica(patch.object(compiti.time, "localtime", return_value=SimpleNamespace(tm_hour=15, tm_min=0, tm_year=2026, tm_mon=12, tm_mday=25)))
        self.s.secondi_inattivo.return_value = 21 * 60
        self.minuti(12)
        self.s.sospendi.assert_not_called()
        ora.return_value.tm_hour = 2
        self.minuti()
        self.s.sospendi.assert_called_once_with()
        impostazioni.imposta("notte", "Spegni")
        self.minuti(25)
        spegni.assert_called_once()
        impostazioni.imposta("notte", "Come di giorno")
        self.minuti(25)
        self.assertEqual((self.s.sospendi.call_count, spegni.call_count), (1, 1))

    def test_di_notte_windows_non_fa_prima(self):
        """Owner, 29 Dec: «Shut down» after 30 minutes, but the 15 minutes of the day are also the timer of Windows: the PC fell asleep and stayed so."""
        for chiave, valore in (("notte", "Spegni"), ("notte_da", "00:00"), ("notte_min", "30 min"), ("riposo_min", "15 min")):
            impostazioni.imposta(chiave, valore)
        spegni = self.applica(patch.object(spegnimento, "avvia"))
        self.applica(patch.object(pc, "sveglia_alle"))
        ora = self.applica(patch.object(compiti.time, "localtime", return_value=SimpleNamespace(tm_hour=23, tm_min=0, tm_year=2026, tm_mon=12, tm_mday=28)))
        self.minuti(12)
        self.s.tieni_sveglio.assert_called_once_with(True)
        ora.return_value.tm_hour = 3
        self.s.secondi_inattivo.return_value = 20 * 60
        self.minuti(2)
        self.s.tieni_sveglio.assert_called_once_with(True)
        spegni.assert_not_called()
        self.s.secondi_inattivo.return_value = 30 * 60
        self.minuti()
        spegni.assert_called_once()
        self.s.sospendi.assert_not_called()

    def test_dalla_tv_al_telefono_il_pc_non_si_addormenta(self):
        """Owner, 29 Dec: closed on the TV, resumed at once on the iPhone: «the PC does not answer». Nobody had touched the PC for 15 minutes."""
        impostazioni.imposta("riposo_min", "15 min")
        self.applica(patch.object(compiti.time, "localtime", return_value=SimpleNamespace(tm_hour=19, tm_min=30, tm_year=2026, tm_mon=12, tm_mday=29)))
        self.s.secondi_inattivo.return_value = 99999
        self.guarda.return_value = True
        self.minuti(12)
        self.guarda.return_value = False   # closed on the TV; the phone uses MyCinema
        self.app.ui = SimpleNamespace(telefono_attivo=lambda s: True, dati=None)
        self.minuti(10)
        self.s.tieni_sveglio.assert_called_once_with(True)   # never let go to Windows
        self.s.sospendi.assert_not_called()
        self.app.ui = None   # nobody any more: MyCinema puts it to sleep
        self.minuti()
        self.s.sospendi.assert_called_once_with()
        impostazioni.imposta("sospendi_da_solo", False)   # no rule of MyCinema: Windows does as it likes
        self.minuti()
        self.s.tieni_sveglio.assert_called_with(False)

    def test_di_notte_resta_acceso_e_di_giorno_no(self):
        """Owner, 29 Dec: the sleep at night had no switch of its own. The timer of Windows is held too, but only in those hours."""
        for chiave, valore in (("notte", "Resta acceso"), ("riposo_min", "30 min"), ("torna_a_dormire", True)):
            impostazioni.imposta(chiave, valore)
        spegni, sveglia = self.applica(patch.object(spegnimento, "avvia")), self.applica(patch.object(pc, "sveglia_alle"))
        ora = self.applica(patch.object(compiti.time, "localtime", return_value=SimpleNamespace(tm_hour=2, tm_min=0, tm_year=2026, tm_mon=12, tm_mday=25)))
        self.s.secondi_inattivo.return_value = 99999
        self.minuti(40)
        self.minuti(passo=4 * 3600)   # someone woke it up at night: it stays on, as asked
        self.minuti(30)
        self.s.sospendi.assert_not_called()
        spegni.assert_not_called()
        self.s.tieni_sveglio.assert_called_once_with(True)
        self.assertFalse(compiti.sta_per_riposare())
        self.assertNotIn(True, [c.args[0] is not None for c in sveglia.call_args_list])
        ora.return_value.tm_hour = 9
        self.minuti(2)
        self.s.tieni_sveglio.assert_called_once_with(True)   # by day MyCinema decides too
        self.s.sospendi.assert_called_once_with()
        impostazioni.imposta("sospendi_da_solo", False)   # and the other way round: only at night
        impostazioni.imposta("notte", "Sospendi")
        self.s.sospendi.reset_mock()
        self.minuti(30)
        self.s.sospendi.assert_not_called()
        ora.return_value.tm_hour = 2
        self.minuti(2)
        self.s.sospendi.assert_called_once_with()

    def test_gia_addormentato_all_inizio_della_notte(self):
        """Owner, 25 Dec: night from 02:00 with «Shut down», the PC asleep at 01:20: in the morning it was still only asleep."""
        for chiave, valore in (("notte", "Spegni"), ("notte_da", "02:00"), ("notte_min", "30 min"), ("riposo_min", "Mai")):
            impostazioni.imposta(chiave, valore)
        spegni, sveglia = self.applica(patch.object(spegnimento, "avvia")), self.applica(patch.object(pc, "sveglia_alle", return_value=True))
        self.s.secondi_inattivo.return_value = 99999
        due = compiti.time.mktime((2026, 12, 25, 2, 0, 0, 0, 0, -1))

        def dorme_dalla_una_e_venti():
            self.ora = due - 41 * 60
            self.minuti()
            sveglia.assert_called_with(due)
            self.ora = due - 50   # the clock of the PC wakes it up
            self.minuti()
        dorme_dalla_una_e_venti()
        spegni.assert_not_called()   # just awake: whoever arrives has the time to
        self.minuti()
        spegni.assert_called_once()
        self.s.sospendi.assert_not_called()
        for arriva in ("mouse", "telefono"):
            with self.subTest(arriva):
                spegni.reset_mock()
                dorme_dalla_una_e_venti()
                self.s.secondi_inattivo.return_value = 3 if arriva == "mouse" else 99999
                self.app.ui = SimpleNamespace(telefono_attivo=lambda s: True, dati=None) if arriva == "telefono" else None
                self.minuti(3)
                spegni.assert_not_called()
                self.s.secondi_inattivo.return_value, self.app.ui = 99999, None
        impostazioni.imposta("notte", "Sospendi")
        self.minuti()
        sveglia.assert_called_with(None)

    def test_orario_della_notte(self):
        def ora(h, m=0, **imp):
            with patch.object(compiti.time, "localtime", return_value=SimpleNamespace(tm_hour=h, tm_min=m)):
                return compiti.di_notte(imp, 0)
        self.assertEqual([ora(h, m) for h, m in ((22, 59), (23, 0), (3, 0), (6, 59), (7, 0))], [None, ("Sospendi", 20), ("Sospendi", 20), ("Sospendi", 20), None])
        self.assertEqual([ora(h, notte="Spegni", notte_da="01:00", notte_a="05:00", notte_min="45 min") for h in (0, 1, 4, 5)], [None, ("Spegni", 45), ("Spegni", 45), None])
        self.assertEqual(ora(3, notte_da="x"), ("Sospendi", 20))
        self.assertIsNone(ora(3, notte="Come di giorno"))

    def test_riposo_spento_o_mai(self):
        impostazioni.imposta("notte", "Come di giorno")
        self.s.secondi_inattivo.return_value = 99999
        for chiave, valore in (("riposo_min", "Mai"), ("sospendi_da_solo", False)):
            impostazioni.imposta(chiave, valore)
            self.minuti(12)
            self.s.sospendi.assert_not_called()
            impostazioni.imposta("riposo_min", "30 min")

    def test_svegliato_e_non_usato_torna_a_dormire(self):
        impostazioni.imposta("sospendi_da_solo", False)
        impostazioni.imposta("torna_a_dormire_min", "5 min")
        self.s.secondi_inattivo.return_value = 99999
        self.minuti(2)
        self.minuti(passo=4 * 3600)   # the PC slept
        self.minuti(4)
        self.s.sospendi.assert_not_called()
        self.minuti(2)
        self.s.sospendi.assert_called_once_with()
        self.s.sospendi.reset_mock()
        self.minuti(passo=4 * 3600)
        self.app.ui = SimpleNamespace(telefono_attivo=lambda s: True, dati=None)   # the TV opened MyCinema: normal rest applies from here
        self.minuti()
        self.app.ui = None
        self.minuti(9)
        self.s.sospendi.assert_not_called()

    def test_lavori_pesanti_fermi_mentre_guardi_o_giochi(self):
        impostazioni.imposta("sospendi_da_solo", False)   # no rest decided by MyCinema: only what is being watched holds the PC
        impostazioni.imposta("notte", "Come di giorno")
        self.minuti()
        self.guarda.return_value = True
        self.minuti()
        self.assertTrue(self.app.guardando)
        self.s.tieni_sveglio.assert_called_once_with(True)
        self.guarda.return_value = False
        self.app.archivio_media.aggiorna_visti.reset_mock()
        self.minuti()
        self.app.archivio_media.aggiorna_visti.assert_called_once_with()
        self.assertTrue(self.app.guardando)   # five minutes of margin
        self.minuti(5)
        self.assertFalse(self.app.guardando)
        self.app.archivio_media.aggiorna_visti.assert_called_once_with()
        self.s.tieni_sveglio.assert_called_with(False)
        self.s.schermo_intero_attivo.return_value = True
        self.minuti()
        self.assertTrue(self.app.gioco)

    def test_addormentato_il_punto_torna_dov_era(self):
        impostazioni.imposta("sonno_quando", "sempre")
        def visione(ep, pos):
            s = sessione(f"e{ep}", pos, ep=ep)
            s["Id"] = "mc:tv"
            s["NowPlayingItem"]["Id"] = 'mc:{"serie": "dark", "st": 1, "ep": %d}' % ep
            return [s]
        dati = MagicMock()
        self.app.ui = SimpleNamespace(dati=dati, telefono_attivo=lambda s: True, nome_video=lambda v: "Dark · S01E%02d" % v["ep"])
        aperte = self.applica(patch.object(sonno, "sessioni_nostre", return_value=visione(1, 2600)))
        ordini = self.applica(patch("core.dispositivi.ordina"))
        self.minuti()
        aperte.return_value = visione(2, 5)
        self.minuti()
        self.assertEqual(ordini.call_args.args, ("tv", {"ordine": "sonno", "tipo": "chiedi", "titolo": "Dark S01E02"}))
        self.assertEqual(len(self.programmati), 2)   # the fast check every five seconds, and the next minute
        aperte.return_value = visione(2, 90)
        self.ora += 85
        self.programmati[0]()
        ordine = ordini.call_args.args[1]
        self.assertEqual((ordine["tipo"], ordine["segno"]["nome"]), ("pausa", "Dark · S01E01"))
        dati.torna_dove_eri.assert_called_once()
        self.assertIn("Dark S01E01", self.app.notifica.call_args.args[1])
        self.assertTrue(sonno.segnalibri()[0]["ripristinato"])

    def test_pulizia_rimandata_parte_a_pc_libero(self):
        with patch.object(compiti, "cancella_in_automatico") as pulisci:
            self.app._pulizia_in_attesa = True
            self.guarda.return_value = True
            self.minuti(2)
            pulisci.assert_not_called()
            self.guarda.return_value = False
            self.minuti(6)
            self.assertTrue(pulisci.called)

    def test_dopo_la_chiusura_non_fa_piu_niente(self):
        self.app._chiusura.set()
        self.guarda.reset_mock()
        self.minuti()
        self.guarda.assert_not_called()
        self.assertEqual(self.programmati, [])


class ProveUscite(Cartella):
    def test_episodi_nuovi_solo_delle_serie_seguite(self):
        from core import da_vedere
        analisi = [{"nome": "Dark", "n_visti": 3, "info": {"id": 1, "fonte": "tmdb"}, "locale": {}}, {"nome": "Mai vista", "n_visti": 0, "info": {}, "locale": {}}]
        nuove = [(dt.date(2026, 12, 20), n, 2, 1, "Ritorno") for n in ("Dark", "Mai vista", "Sconosciuta")]
        self.assertEqual(compiti.aggiungi_nuovi_in_lista(analisi, nuove), 1)
        self.assertEqual(compiti.aggiungi_nuovi_in_lista(analisi, nuove), 0)
        v = da_vedere.elenco()[0]
        self.assertEqual((v["nome"], v["stagione"], v["uscita"], v["tmdb_id"]), ("Dark", 2, "2026-12-20", 1))
        self.assertTrue(da_vedere.contiene(v))
        self.assertEqual(da_vedere.arrivati(analisi, []), [])
        analisi[0]["locale"] = {2: {1: "x.mkv"}}
        self.assertEqual(([x["nome"] for x in da_vedere.arrivati(analisi, [])], da_vedere.elenco()), (["Dark"], []))
        da_vedere.aggiungi({"tipo": "film", "nome": "Thor", "anno": 2011}, {"tipo": "serie", "nome": "Lost"})
        self.assertEqual(len(da_vedere.arrivati(analisi, [("Thor", 2011, "t.mkv")])), 1)
        da_vedere.togli(da_vedere.elenco()[0]["id"])
        self.assertEqual(da_vedere.elenco(), [])

    def test_controllo_periodico_avvisa_e_pulisce(self):
        app = SimpleNamespace(_chiusura=threading.Event(), notifica=MagicMock(), after=lambda ms, f: f())
        programmati = []
        arc = SimpleNamespace(in_corso=False, analisi=None, film=None, quando=None)
        with patch.object(compiti.ciclo_vita, "programma", side_effect=lambda a, s, ms, f: programmati.append(f)), \
             patch.object(compiti.ciclo_vita, "avvia_thread", side_effect=lambda a, s, f, **k: f()), \
             patch.object(compiti, "cartella_media", return_value=str(self.dir)), patch.object(compiti, "archivio", return_value=arc), \
             patch.object(compiti.media, "analizza_libreria", return_value=(["a"], ["f"])), patch.object(compiti, "cancella_in_automatico") as pulisci, \
             patch.object(compiti.media, "nuove_da_avvisare", return_value=[(None, "Dark", 1, n, "") for n in range(1, 6)]), \
             patch.object(compiti, "aggiungi_nuovi_in_lista") as lista:
            compiti.avvia_controllo_uscite(app)
            programmati[-1]()
            self.assertEqual((arc.analisi, arc.film), (["a"], ["f"]))
            pulisci.assert_called_once_with(app, stop=app._chiusura)
            lista.assert_called_once()
            self.assertEqual(app.notifica.call_args.args, ("Nuovi episodi usciti", "Dark S01E01; Dark S01E02; Dark S01E03 e altri 2"))
            app._chiusura.set()
            pulisci.reset_mock()
            programmati[-1]()
            pulisci.assert_not_called()


class ProveRiepilogo(Cartella):
    OGGI = dt.date(2026, 12, 20)   # Sunday

    def test_contenuto(self):
        d = {"serie": {"dark": {"nome": "Dark", "episodi": {"1x1": "2026-12-19", "1x2": "2026-12-20", "1x3": "2026-12-01", "1x4": ""}}}, "film": {"thor": {"nome": "Thor", "data": "2026-12-15"}}}
        analisi = [{"nome": "Dark", "info": {"prossimo": (2, 1, "x", dt.date(2026, 12, 24))}}, {"nome": "Lost", "info": {"prossimo": (1, 1, "x", dt.date(2027, 3, 1))}}, {"nome": "Vuota", "info": None}]
        storico = [{"quando": "2026-12-18", "nuovo": "Film/Film nuovo (2026).mkv"}, {"quando": "2026-11-01", "nuovo": "vecchio.mkv"}]
        with patch.object(visti, "carica", return_value=d), patch.object(raccolta, "stato", return_value={"storico": storico}):
            testo = riepilogo.componi(analisi, self.OGGI)[1]
        for atteso in ("2 episodi — Dark (2); 1 film: Thor", "Arrivati: 1 — Film nuovo (2026)", "In uscita: Dark S02E01 (24/12)"):
            self.assertIn(atteso, testo)
        self.assertNotIn("Lost", testo)
        with patch.object(visti, "carica", return_value={"serie": {}, "film": {}}), patch.object(raccolta, "stato", side_effect=OSError):
            self.assertEqual(riepilogo.componi([], self.OGGI)[1], "👀 Questa settimana non hai visto niente.")

    def test_una_volta_a_settimana(self):
        sera = dt.datetime(2026, 12, 20, 21)
        with patch.object(notifiche_tel, "attive", return_value=True):
            self.assertTrue(riepilogo.da_mandare(sera))
            self.assertFalse(riepilogo.da_mandare(sera.replace(hour=19)))
            self.assertFalse(riepilogo.da_mandare(sera - dt.timedelta(days=1)))
            impostazioni.imposta("riepilogo_ultimo", "2026-12-20")
            self.assertFalse(riepilogo.da_mandare(sera))
            self.assertTrue(riepilogo.da_mandare(sera + dt.timedelta(days=8)))   # PC off last Sunday evening
            impostazioni.imposta("riepilogo_settimana", False)
            self.assertFalse(riepilogo.da_mandare(sera + dt.timedelta(days=7)))
        with patch.object(notifiche_tel, "invia") as invia, patch.object(riepilogo.notifiche_recenti, "annota") as annota:
            riepilogo.manda([])
            annota.assert_called_once()   # the bell and the Android app get it without ntfy
            invia.assert_called_once()
            self.assertEqual(impostazioni.carica()["riepilogo_ultimo"], dt.date.today().isoformat())


if __name__ == "__main__":
    unittest.main()
