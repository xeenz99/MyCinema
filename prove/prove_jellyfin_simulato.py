"""MyCinema against a simulated Jellyfin that keeps its own state: first setup, libraries, intro detection, previews,
collections, moving a video between devices, waking up at the right point. Every change is checked on the server side."""
import os
import sys
import threading
import unittest
import urllib.parse
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import credenziali, pc_leggero, streaming  # noqa: E402
from prove.prove_sottotitoli_scaricati import Cartella  # noqa: E402

TICK = 10_000_000


class Jellyfin:
    def __init__(self):
        self.info = {"StartupWizardCompleted": True, "Version": "10.10.0"}
        self.librerie, self.plugin, self.configurazioni = [], {}, {"/System/Configuration": {}}
        self.attivita, self.sessioni, self.elementi, self.segmenti = [], [], {}, {}
        self.repos, self.pacchetti, self.raccolte, self.richieste, self.rifiuta = [], [], {}, [], ()

    def __call__(self, metodo, percorso, corpo=None, token=None, timeout=30, *, server=None):
        u = urllib.parse.urlsplit(percorso)
        q = dict(urllib.parse.parse_qsl(u.query))
        self.richieste.append((metodo, u.path, q, corpo))
        if any(r in percorso for r in self.rifiuta):
            raise RuntimeError("Jellyfin: 400")
        p = [urllib.parse.unquote(x) for x in u.path.strip("/").split("/")]
        if metodo == "GET":
            if p[-1] == "VirtualFolders":
                return self.librerie
            if u.path in self.configurazioni:
                return dict(self.configurazioni[u.path])
            if p[0] == "ScheduledTasks":
                return self.attivita
            if p[0] == "Plugins":
                return [{"Name": n, "Id": n} for n in self.plugin] if len(p) == 1 else dict(self.plugin[p[1]])
            if p[0] == "Repositories":
                return list(self.repos)
            if p[0] == "Packages":
                return self.pacchetti
            if p[0] == "Sessions":
                return self.sessioni
            if p[0] == "MediaSegments":
                return {"Items": self.segmenti.get(p[1], [])}
            if p[0] == "Episode" and p[-1] == "Segments":
                return self.segmenti.get(p[1], [])
            if p[-1] == "Items":
                tipi, ids = q.get("IncludeItemTypes", "").split(","), q.get("Ids", "").split(",")
                return {"Items": [dict(e, Id=i) for i, e in self.elementi.items() if (e["Type"] in tipi or tipi == [""]) and (i in ids or ids == [""])]}
            return {}
        if metodo == "POST":
            if p[:2] == ["Library", "VirtualFolders"]:
                if p[-1] == "LibraryOptions":
                    next(x for x in self.librerie if x["ItemId"] == corpo["Id"])["LibraryOptions"] = corpo["LibraryOptions"]
                elif p[-1] == "Paths":
                    next(x for x in self.librerie if x["Name"] == corpo["Name"])["Locations"].append(corpo["PathInfo"]["Path"])
                else:
                    self.librerie.append({"Name": q["name"], "ItemId": q["name"], "CollectionType": q["collectionType"], "LibraryOptions": corpo.get("LibraryOptions", {}),
                                          "Locations": [x["Path"] for x in corpo.get("LibraryOptions", {}).get("PathInfos", [])] or [q["paths"]]})
            elif u.path in self.configurazioni:
                self.configurazioni[u.path] = corpo
            elif p[0] == "ScheduledTasks" and p[-1] == "Triggers":
                next(t for t in self.attivita if t["Id"] == p[1])["Triggers"] = corpo
            elif p[:2] == ["ScheduledTasks", "Running"]:
                next(t for t in self.attivita if t["Id"] == p[2])["State"] = "Running"
            elif p[0] == "Plugins":
                self.plugin[p[1]] = corpo
            elif p[0] == "Repositories":
                self.repos = corpo
            elif p[:2] == ["Packages", "Installed"]:
                self.plugin[p[2]] = {}
            elif p[0] == "Collections":
                self.raccolte.setdefault(q.get("name") or p[1], set()).update(q["ids"].split(","))
            elif p[0] == "UserItems":
                self.elementi[p[1]].setdefault("UserData", {}).update(corpo)
        if metodo == "DELETE":
            if p[:2] == ["ScheduledTasks", "Running"]:
                next(t for t in self.attivita if t["Id"] == p[2])["State"] = "Idle"
            elif p[0] in ("Users", "UserPlayedItems") and "PlayedItems" in u.path:
                self.elementi[p[-1]]["UserData"] = {"Played": False, "PlaybackPositionTicks": 0}
            elif p[0] == "Episode":
                self.segmenti[p[1]] = [s for s in self.segmenti[p[1]] if s["Id"] != p[3]]
        if metodo == "PUT":
            next(s for s in self.segmenti[p[1]] if s["Id"] == p[3]).update(Type="Introduction", Source="User", Start=corpo["Start"], End=corpo["End"])
        return {}

    def fatte(self, metodo, inizio):
        return [(p, q, c) for m, p, q, c in self.richieste if m == metodo and p.startswith(inizio)]


class ConJellyfin(Cartella):
    def setUp(self):
        super().setUp()
        self.j = Jellyfin()
        self.applica(patch.object(streaming, "_richiesta", side_effect=self.j))
        self.applica(patch.object(streaming, "_token", return_value="T"))
        self.token = self.applica(patch.object(streaming, "token_attivo", return_value="T"))
        self.applica(patch.object(streaming, "_id_utente", return_value="u1"))
        self.applica(patch.object(streaming, "in_esecuzione", side_effect=lambda: self.j.info))
        self.applica(patch.object(streaming.time, "sleep"))
        self.log = []


class ProveConfigurazione(ConJellyfin):
    def setUp(self):
        super().setUp()
        self.media = self.dir / "libreria"
        self.accesso = self.applica(patch.object(streaming, "autentica_profilo", return_value={"token": "T", "utente": "casa"}))

    def test_prima_volta(self):
        self.j.info["StartupWizardCompleted"] = False
        r = streaming.configura(str(self.media), self.log.append)
        utente = self.j.fatte("POST", "/Startup/User")[0][2]
        self.assertEqual((utente["Name"], r["password"]), ("casa", utente["Password"]))
        self.assertGreaterEqual(len(r["password"]), 10)
        self.assertEqual(self.j.fatte("POST", "/Startup/Configuration")[0][2]["UICulture"], "it")
        self.assertEqual([(x["Name"], x["CollectionType"], Path(x["Locations"][0]).name) for x in self.j.librerie],
                         [("Serie TV", "tvshows", "Serie TV"), ("Anime", "tvshows", "Anime"), ("Film", "movies", "Film")])
        self.assertNotIn(r["password"], "\n".join(self.log))
        streaming.librerie(str(self.media), "T")
        self.assertEqual(len(self.j.librerie), 3)

    def test_gia_configurato_senza_credenziali_non_tocca_niente(self):
        with patch.object(credenziali, "carica", return_value=None), self.assertRaisesRegex(RuntimeError, "Accedi"):
            streaming.configura(str(self.media))
        with patch.object(credenziali, "carica", return_value={"token": "T", "utente": "anna"}):
            self.assertEqual(streaming.configura(str(self.media)), {"utente": "anna", "password": "", "token": "T"})
        self.accesso.assert_not_called()

    def test_vecchie_versioni_e_cartella_nuova(self):
        self.j.rifiuta = ("name=Anime",)
        with self.assertRaisesRegex(RuntimeError, "Anime"):
            streaming.librerie(str(self.media), "T")
        self.j.rifiuta = ()
        streaming.librerie(str(self.media), "T")
        nuova = self.dir / "disco2"
        self.assertEqual(streaming.aggiungi_percorso_librerie(str(nuova), "T"), ["Serie TV", "Anime", "Film"])
        self.assertEqual(streaming.aggiungi_percorso_librerie(str(nuova), "T"), [])
        self.assertEqual([len(x["Locations"]) for x in self.j.librerie], [2, 2, 2])

    def test_registro_solo_errori(self):
        cartella = self.dir / ("jellyfin\\log" if os.name != "nt" else "jellyfin/log")
        cartella.mkdir(parents=True)
        (cartella / "a.log").write_text("[INF] niente\n[ERR] disco pieno\n")
        testo = streaming.registro_jellyfin()
        self.assertIn("disco pieno", testo)
        self.assertNotIn("niente", testo)


class ProveSigle(ConJellyfin):
    def setUp(self):
        super().setUp()
        self.j.attivita = [{"Id": "s", "Name": "Detect and Analyze Media Segments", "Category": "Intro Skipper", "State": "Idle"}, {"Id": "x", "Name": "Pulizia", "State": "Idle"}]
        self.applica(patch.object(streaming, "accelerazione_attiva", return_value="nvenc"))

    def test_installa_configura_e_analizza_una_volta(self):
        self.j.pacchetti = [{"name": "Intro Skipper", "guid": "g", "versions": [{"version": "1.2"}]}]
        self.assertTrue(streaming.installa_salta_sigla(self.log.append))
        self.assertEqual((len(self.j.repos), self.j.fatte("POST", "/System/Restart") != [], self.j.attivita[0]["State"], self.j.attivita[1]["State"]), (1, True, "Running", "Idle"))
        self.j.plugin["Intro Skipper"] = {"AnalysisPercent": 25, "UseHardwareDecoding": False, "AutoSkipCredits": True, "ScanCredits": True, "Altro": 7}
        self.j.richieste.clear()
        self.assertTrue(streaming.installa_salta_sigla(self.log.append))
        self.assertEqual(self.j.plugin["Intro Skipper"], {"AnalysisPercent": 40, "UseHardwareDecoding": True, "AutoSkipCredits": False, "ScanCredits": True, "Altro": 7})
        self.assertEqual((self.j.fatte("POST", "/Packages"), self.j.fatte("POST", "/Intros/Erase"), len(self.j.repos)), ([], [], 1))   # old analysis erased only once

    def test_plugin_non_disponibile_e_chiusura(self):
        with self.assertRaisesRegex(RuntimeError, "non è disponibile"):
            streaming.installa_salta_sigla(self.log.append)
        self.assertFalse(streaming.titoli_di_coda_con_pulsante())
        self.assertFalse(streaming.migliora_precisione_sigle())
        stop = threading.Event()
        stop.set()
        self.j.richieste.clear()
        for f in (streaming.installa_salta_sigla, streaming.migliora_precisione_sigle, streaming.titoli_di_coda_con_pulsante, streaming.correggi_sigle, streaming.attiva_anteprime):
            self.assertFalse(f(stop=stop))
        self.assertEqual(self.j.richieste, [])

    def test_buchi_per_stagione(self):
        for n, tipi in ((1, ("Intro", "Outro")), (2, ()), (3, ("Intro",))):
            self.j.elementi[f"d{n}"] = {"Type": "Episode", "SeriesName": "Dark", "ParentIndexNumber": 1 if n < 3 else 2, "IndexNumber": n}
            self.j.segmenti[f"d{n}"] = [{"Type": t} for t in tipi]
        self.assertEqual(streaming.precisione_sigle(), [{"serie": "Dark", "stagione": 1, "episodi": 2, "sigla": 1, "coda": 1}, {"serie": "Dark", "stagione": 2, "episodi": 1, "sigla": 1, "coda": 0}])

    def test_sigla_scambiata_per_riassunto(self):
        self.j.plugin["Intro Skipper"] = {}

        def episodio(n, fine, **intro):
            self.j.elementi[f"e{n}"] = {"Type": "Episode", "SeriesId": "tlou", "SeriesName": "TLOU", "ParentIndexNumber": 2, "IndexNumber": n}
            self.j.segmenti[f"e{n}"] = [{"Id": "r", "Type": "Recap", "Start": 0, "End": fine}, dict({"Id": "i", "Type": "Introduction", "Start": 900, "End": 960}, **intro)]
        episodio(1, 91.0), episodio(2, 91.05), episodio(3, 40.0), episodio(4, 91.0, Source="User")
        self.assertEqual(streaming.correggi_sigle(self.log.append), 2)
        for e in ("e1", "e2"):
            self.assertEqual([(s["Id"], s["Type"], s["Start"]) for s in self.j.segmenti[e]], [("r", "Introduction", 0)])
        self.assertEqual([len(self.j.segmenti[e]) for e in ("e3", "e4")], [2, 2])   # a real recap and a manual fix stay
        self.assertEqual(streaming.correggi_sigle(self.log.append), 0)


class ProveLavoriPesanti(ConJellyfin):
    def setUp(self):
        super().setUp()
        self.j.librerie = [{"Name": "Film", "ItemId": "f", "CollectionType": "movies", "LibraryOptions": {"Altro": 1}}, {"Name": "Musica", "ItemId": "m", "CollectionType": "music", "LibraryOptions": {}}]
        self.j.attivita = [{"Id": "t", "Key": "RefreshTrickplayImages", "State": "Running"}, {"Id": "l", "Key": "RefreshLibrary", "State": "Idle"},
                           {"Id": "s", "Name": "Detect Segments", "Category": "Intro Skipper", "State": "Running"}, {"Id": "b", "Key": "Backup", "State": "Running"}]
        self.j.configurazioni["/System/Configuration"] = {"LibraryScanFanoutConcurrency": 0, "Nome": "x", "TrickplayOptions": {"ProcessPriority": "BelowNormal", "ProcessThreads": 4}}
        self.applica(patch.object(streaming, "accelerazione_attiva", return_value="none"))

    def test_anteprime_solo_per_i_video(self):
        self.assertFalse(streaming.anteprime_attive())
        self.assertEqual(streaming.attiva_anteprime(self.log.append), 1)
        self.assertTrue(streaming.anteprime_attive())
        self.assertEqual((self.j.librerie[0]["LibraryOptions"]["Altro"], self.j.librerie[1]["LibraryOptions"]), (1, {}))
        self.assertFalse(streaming.sistema_anteprime_vecchie())   # nothing to repair
        self.j.attivita[0]["Triggers"] = []
        self.assertTrue(streaming.sistema_anteprime_vecchie())
        self.assertTrue(streaming.anteprime_attive())

    def test_si_fermano_e_ripartono_quelli_fermati_da_noi(self):
        self.assertEqual(streaming.ferma_lavori_pesanti(solo_non_rallentabili=True), ["s"])
        self.assertEqual(streaming.ferma_lavori_pesanti(), ["t"])
        self.assertEqual([a["State"] for a in self.j.attivita], ["Idle", "Idle", "Idle", "Running"])
        self.assertEqual(streaming.riprendi_lavori_pesanti(), ["s", "t"])
        self.assertEqual([a["State"] for a in self.j.attivita], ["Running", "Idle", "Running", "Running"])
        self.assertEqual(streaming.riprendi_lavori_pesanti(), [])

    def test_basso_regime_torna_come_prima(self):
        prima = {k: dict(v) if isinstance(v, dict) else v for k, v in self.j.configurazioni["/System/Configuration"].items()}
        self.assertTrue(streaming.rallenta_jellyfin())
        self.assertEqual(self.j.configurazioni["/System/Configuration"]["TrickplayOptions"], {"ProcessPriority": "Idle", "ProcessThreads": 1})
        self.assertFalse(streaming.rallenta_jellyfin())   # the original values must not be overwritten
        self.assertTrue(streaming.ripristina_jellyfin())
        self.assertEqual(self.j.configurazioni["/System/Configuration"], prima)
        self.assertFalse(streaming.ripristina_jellyfin())

    def test_scansione_leggera(self):
        self.applica(patch.object(streaming, "token_disponibile", return_value=True))
        self.assertTrue(pc_leggero.da_sistemare())
        self.assertEqual(pc_leggero.sistema(self.log.append), {"jellyfin": True})
        self.assertFalse(pc_leggero.da_sistemare())
        self.assertTrue(all(x["LibraryOptions"]["EnableRealtimeMonitor"] for x in self.j.librerie))
        self.assertNotIn("Triggers", self.j.attivita[3])

    def test_plugin_mancanti(self):
        self.j.plugin = {"AniList": {}}
        self.j.pacchetti = [{"name": "Playback Reporting", "versions": [{"version": "9"}]}, {"name": "Rotto", "versions": [{"version": "1"}]}]
        self.j.rifiuta = ("Installed/Rotto",)
        self.assertEqual(streaming.installa_plugin(["AniList", "Playback Reporting", "Rotto", "Manca"], self.log.append),
                         {"AniList": True, "Playback Reporting": True, "Rotto": False, "Manca": False})
        self.assertEqual(len(self.j.fatte("POST", "/System/Restart")), 1)


class ProveVisione(ConJellyfin):
    def test_punto_dopo_il_sonno(self):
        for n in (1, 2, 3):
            self.j.elementi[f"e{n}"] = {"Type": "Episode", "SeriesName": "Dark", "ParentIndexNumber": 1, "IndexNumber": n, "Path": f"/x/{n}.mkv", "UserData": {"Played": True, "PlaybackPositionTicks": 0}}
        seg = {"item": "e1", "posizione": 1200.5, "andati_avanti": ["e1", "e2", "e3"]}
        self.assertEqual(streaming.torna_al_segnalibro(seg), [(f"/x/{n}.mkv", "Dark", 1, n) for n in (1, 2, 3)])
        self.assertEqual([(e["UserData"]["Played"], e["UserData"]["PlaybackPositionTicks"]) for e in self.j.elementi.values()], [(False, 12005000000), (False, 0), (False, 0)])

    def test_passa_il_video_su_un_altro_dispositivo(self):
        ora = {"Id": "film", "Name": "Thor"}
        self.j.sessioni = [{"Id": "tv", "UserId": "u1", "Client": "Jellyfin", "DeviceName": "TV", "NowPlayingItem": ora, "PlayState": {"PositionTicks": 100 * TICK}, "SupportsRemoteControl": True},
                           {"Id": "tel", "UserId": "u1", "Client": "Jellyfin", "DeviceName": "S24", "SupportsRemoteControl": True}, {"Id": "muto", "UserId": "u1", "Client": "x"}]
        da = streaming.in_riproduzione()
        self.assertEqual([(d["nome"], d["titolo"], d["posizione"]) for d in da], [("TV", "Thor", 100 * TICK)])
        streaming.sposta(da[0], "tel")
        avvio = self.j.fatte("POST", "/Sessions/tel/Playing")[0][1]
        self.assertEqual((avvio["itemIds"], int(avvio["startPositionTicks"])), ("film", 97 * TICK))
        self.assertTrue(self.j.fatte("POST", "/Sessions/tv/Playing/Stop"))
        for a in ("tv", "muto", "sparito"):
            with self.subTest(a), self.assertRaises(RuntimeError):
                streaming.sposta(da[0], a)

    def test_titoli_di_coda(self):
        self.applica(patch.dict(streaming._coda_cache, clear=True))
        self.j.segmenti = {"a": [{"Type": "Outro", "StartTicks": 2500 * TICK}, {"Type": "Outro", "StartTicks": 2600 * TICK}], "b": []}
        self.assertEqual((streaming.inizio_titoli_coda("a"), streaming.inizio_titoli_coda("b")), (2500, None))
        for pos, durata, coda, atteso in ((0, 100, None, False), (6300, 7200, None, False), (6400, 7200, None, True), (6200, 7200, 6400, True), (6000, 7200, 6100, False), (6500, None, 6400, True)):
            with self.subTest(pos=pos, coda=coda):
                self.assertEqual(streaming.film_finito(pos, durata, coda), atteso)

    def test_messaggi_alla_tv_e_presenza(self):
        streaming.chiedi_se_sveglio("tv", "Dark S01E02")
        streaming.pausa_film("tv", 2)
        streaming.pausa_sonno("tv")
        self.assertEqual(len(self.j.fatte("POST", "/Sessions/tv/Playing/Pause")), 2)
        self.assertEqual(len(self.j.fatte("POST", "/Sessions/tv/Message")), 3)
        self.assertFalse(streaming.qualcuno_su_jellyfin())
        self.j.sessioni = [{"Client": "MyCinema"}]
        self.assertFalse(streaming.qualcuno_su_jellyfin())
        self.j.sessioni = [{"Client": "Jellyfin Tizen"}]
        self.assertTrue(streaming.qualcuno_su_jellyfin())
        self.token.return_value = None
        self.assertFalse(streaming.qualcuno_su_jellyfin())

    def test_saghe(self):
        self.j.elementi = {i: {"Type": "Movie", "Path": f"/f/{i}.mkv"} for i in ("a", "b", "c")}
        self.j.elementi["col"] = {"Type": "BoxSet", "Name": "Vecchia"}
        n = streaming.crea_collezioni({"Nuova": ["/f/a.mkv", "/f/b.mkv"], "Vecchia": ["/f/b.mkv", "/f/c.mkv"], "Sola": ["/f/a.mkv", "/f/manca.mkv"]}, self.log.append)
        self.assertEqual((n, self.j.raccolte), (2, {"Nuova": {"a", "b"}, "col": {"b", "c"}}))


if __name__ == "__main__":
    unittest.main()
