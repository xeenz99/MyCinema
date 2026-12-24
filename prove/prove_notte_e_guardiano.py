"""What MyCinema does by itself: the "are you awake?" watcher, the minute-by-minute guardian (sleep, Jellyfin restart,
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
from core import compiti, impostazioni, notifiche_tel, raccolta, riepilogo, sonno, streaming, visti  # noqa: E402
from prove.prove_sottotitoli_scaricati import Cartella  # noqa: E402

TICK = sonno.TICK


def sessione(item="e1", pos=0, durata=2700, pausa=False, serie="Dark", ep=1, **altro):
    it = {"Id": item, "RunTimeTicks": durata * TICK, "Name": "Film", "Type": "Episode" if serie else "Movie"}
    if serie:
        it.update(SeriesName=serie, ParentIndexNumber=1, IndexNumber=ep)
    return dict({"Id": "tv", "Client": "Jellyfin", "DeviceName": "TV salotto", "NowPlayingItem": it,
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

    def test_ignora_il_player_di_mycinema_e_dimentica_chi_chiude(self):
        self.vai(0, sessione(Client="MyCinema"), {"Id": "x"})
        self.assertEqual(self.g.stato, {})
        self.vai(0, sessione())
        self.vai(60)
        self.assertEqual(self.g.stato, {})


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
        self.applica(patch.object(compiti, "_player_protegge_riposo", return_value=False))
        self.s = SimpleNamespace()
        for nome, valore in dict(token_disponibile=True, sessioni_complete=[], in_esecuzione=True, percorso_jellyfin="jellyfin", avvia_server=True, secondi_inattivo=0,
                                 qualcuno_su_jellyfin=False, schermo_intero_attivo=False, fotografia_visione=set(), sospendi=None, tieni_sveglio=None, ferma_lavori_pesanti=[],
                                 rallenta_jellyfin=True, ripristina_jellyfin=False, riprendi_lavori_pesanti=[], sincronizza_profili_non_attivi=None).items():
            setattr(self.s, nome, self.applica(patch.object(streaming, nome, return_value=valore)))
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
        for chi in ("qualcuno_su_jellyfin", "schermo_intero_attivo"):
            getattr(self.s, chi).return_value = True
            self.minuti()
            getattr(self.s, chi).return_value = False
        self.ora += 0
        self.app.guardando = True
        self.s.fotografia_visione.return_value = {("tv", "x", "p")}
        self.minuti(2)
        self.s.sospendi.assert_not_called()
        self.s.fotografia_visione.return_value = set()
        self.app.ui = SimpleNamespace(telefono_attivo=lambda s: True)
        self.minuti(7)
        self.s.sospendi.assert_not_called()   # someone browses from the phone
        self.app.ui = None
        self.minuti()
        self.s.sospendi.assert_called_once_with()

    def test_di_notte_bastano_venti_minuti(self):
        """Asleep in front of the TV: the PC rests, or switches off if chosen; by day it still waits."""
        impostazioni.imposta("riposo_min", "Mai")   # the night has its own rule
        spegni = self.applica(patch.object(streaming, "spegni"))
        ora = self.applica(patch.object(compiti.time, "localtime", return_value=SimpleNamespace(tm_hour=15, tm_min=0)))
        self.s.secondi_inattivo.return_value = 21 * 60
        self.minuti(12)
        self.s.sospendi.assert_not_called()
        ora.return_value.tm_hour = 2
        self.minuti()
        self.s.sospendi.assert_called_once_with()
        impostazioni.imposta("notte", "Spegni")
        self.minuti(25)
        spegni.assert_called_once_with()
        impostazioni.imposta("notte", "Come di giorno")
        self.minuti(25)
        self.assertEqual((self.s.sospendi.call_count, spegni.call_count), (1, 1))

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
        self.s.qualcuno_su_jellyfin.return_value = True   # the TV opened Jellyfin: normal rest applies from here
        self.minuti()
        self.s.qualcuno_su_jellyfin.return_value = False
        self.minuti(9)
        self.s.sospendi.assert_not_called()

    def test_jellyfin_fermo_riparte_al_massimo_tre_volte_l_ora(self):
        self.s.in_esecuzione.return_value = False
        self.minuti(4)
        self.s.avvia_server.assert_not_called()   # just started: give it time
        self.minuti(60)
        self.assertEqual(self.s.avvia_server.call_count, 3)
        self.assertEqual(self.avviso.call_args.args[0], "Jellyfin riavviato")
        self.s.avvia_server.return_value = False
        self.minuti(30)
        self.assertEqual(self.avviso.call_args.args[0], "Jellyfin non riparte")
        self.s.avvia_server.reset_mock()
        impostazioni.imposta("jellyfin_guardiano", False)
        self.minuti(120)
        self.s.avvia_server.assert_not_called()

    def test_un_momento_senza_risposta_non_riavvia_jellyfin(self):
        self.minuti(10)
        for _ in range(5):
            self.s.in_esecuzione.return_value = False
            self.minuti(2)
            self.s.in_esecuzione.return_value = True
            self.minuti()
        self.s.avvia_server.assert_not_called()

    def test_lavori_pesanti_fermi_mentre_guardi_o_giochi(self):
        self.minuti()
        self.s.fotografia_visione.return_value = {("tv", "film", "principale")}
        self.minuti()
        self.assertTrue(self.app.guardando)
        self.assertEqual(self.s.ferma_lavori_pesanti.call_count, 1)
        self.s.tieni_sveglio.assert_called_once_with(True)
        self.s.fotografia_visione.return_value = None   # Jellyfin does not answer: still watching
        self.minuti()
        self.assertTrue(self.app.guardando)
        self.s.riprendi_lavori_pesanti.assert_not_called()
        self.s.fotografia_visione.return_value = set()
        self.app.archivio_media.aggiorna_visti.reset_mock()
        self.minuti()
        self.app.archivio_media.aggiorna_visti.assert_called_once_with()
        self.assertTrue(self.app.guardando)   # five minutes of margin
        self.minuti(5)
        self.assertFalse(self.app.guardando)
        self.s.riprendi_lavori_pesanti.assert_called_once_with()
        self.s.tieni_sveglio.assert_called_with(False)
        self.s.schermo_intero_attivo.return_value = True
        self.s.ferma_lavori_pesanti.reset_mock()
        self.minuti()
        self.assertTrue(self.app.gioco)
        self.s.ferma_lavori_pesanti.assert_called_once_with(solo_non_rallentabili=False)

    def test_addormentato_il_punto_torna_dov_era(self):
        impostazioni.imposta("sonno_quando", "sempre")
        ferma, chiedi, film, torna, togli = (self.applica(patch.object(streaming, n, return_value=v)) for n, v in
                                             (("pausa_sonno", None), ("chiedi_se_sveglio", None), ("pausa_film", None), ("torna_al_segnalibro", [("p", "Dark", 1, 1)]), ("sospendi", None)))
        togli = self.applica(patch.object(visti, "togli_da_jellyfin"))
        self.s.sessioni_complete.return_value = [sessione(pos=2600)]
        self.minuti()
        self.s.sessioni_complete.return_value = [sessione("e2", 5, ep=2)]
        self.minuti()
        chiedi.assert_called_once_with("tv", "Dark S01E02")
        self.assertEqual(len(self.programmati), 2)   # the fast check every five seconds, and the next minute
        self.s.sessioni_complete.return_value = [sessione("e2", 90, ep=2)]
        self.ora += 85
        self.programmati[0]()
        ferma.assert_called_once_with("tv")
        torna.assert_called_once()
        togli.assert_called_once_with("p", "Dark", 1, 1)
        self.assertIn("Dark S01E01", self.app.notifica.call_args.args[1])
        self.assertTrue(sonno.segnalibri()[0]["ripristinato"])
        film.assert_not_called()

    def test_pulizia_rimandata_parte_a_pc_libero(self):
        with patch.object(compiti, "cancella_in_automatico") as pulisci:
            self.app._pulizia_in_attesa = True
            self.s.fotografia_visione.return_value = {("tv", "film", "principale")}
            self.minuti(2)
            pulisci.assert_not_called()
            self.s.fotografia_visione.return_value = set()
            self.minuti(6)
            self.assertTrue(pulisci.called)

    def test_dopo_la_chiusura_non_fa_piu_niente(self):
        self.app._chiusura.set()
        self.s.fotografia_visione.reset_mock()
        self.minuti()
        self.s.fotografia_visione.assert_not_called()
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
