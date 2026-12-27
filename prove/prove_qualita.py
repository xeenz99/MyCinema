"""24.17: copia migliore e doppioni dei film. Video veri generati con ffmpeg; niente libreria né rete reali."""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import catalogo, controllo_file, identificazioni, impostazioni, media, pulizia_visti, qualita, raccolta, tmdb  # noqa: E402
from core.ui_web_pagine import Pagine  # noqa: E402

FFMPEG, FFPROBE = shutil.which("ffmpeg"), shutil.which("ffprobe")


def traccia(lingua="ita", codec="ac3", canali=6, **k):
    return {"lingua": lingua, "codec": codec, "canali": canali, "titolo": "", "profilo": "", "bitrate": 640_000, **k}


def info(w=1920, h=800, mb=8, codec="h264", audio=None, sub=(), durata=112, edizioni=(), **video):
    return {"video": {"codec": codec, "larghezza": w, "altezza": h, "bitrate": int(mb * 1e6), "trasferimento": "", **video},
            "audio": [traccia(), traccia("eng")] if audio is None else audio,
            "sottotitoli": [{"lingua": s, "codec": "subrip", "forzati": False} for s in sub],
            "durata": durata, "bitrate": None, "edizioni": list(edizioni), "scadente": False, "esterni": 0}


HDR = {"trasferimento": "smpte2084"}


class ProveConfronto(unittest.TestCase):
    def esito(self, nuovo, vecchio, atteso, parola=None):
        esito, motivi = qualita.confronta(nuovo, vecchio)
        self.assertEqual(esito, atteso, motivi)
        self.assertTrue(motivi)
        if parola:
            self.assertIn(parola, " ".join(motivi))

    def test_migliore_solo_se_netto_e_simmetrico(self):
        uhd = info(3840, 1600, 24, "hevc", **HDR)
        self.esito(uhd, info(), qualita.MIGLIORE)
        self.esito(info(), uhd, qualita.PEGGIORE)
        self.esito(info(mb=16), info(mb=8), qualita.MIGLIORE)
        self.esito(info(mb=8), info(mb=16), qualita.PEGGIORE)
        self.esito(info(mb=9), info(mb=8), qualita.UGUALE)
        self.esito(info(), info(), qualita.UGUALE)
        # HEVC a metà peso vale quanto H.264: il peso da solo non decide
        self.esito(info(mb=5, codec="hevc"), info(mb=8), qualita.UGUALE)

    def test_finti_miglioramenti(self):
        self.esito(info(3840, 1600, 3, "hevc"), info(mb=12), qualita.DUBBIO)          # ingrandito e compressissimo
        self.esito(info(3840, 1600, 24, "hevc"), info(**HDR), qualita.DUBBIO)         # più risoluzione, meno HDR
        self.esito(dict(info(3840, 1600, 24), scadente=True), info(), qualita.DUBBIO, "cinema")
        self.esito(info(3840, 1600, 24, "hevc", dolby_vision=True, dv_profilo=5), info(), qualita.DUBBIO, "profilo 5")
        self.esito(info(3840, 1600, 24, "sconosciuto"), info(), qualita.DUBBIO)
        self.esito(info(interlacciato=True, mb=30), info(), qualita.DUBBIO, "interlacciata")

    def test_non_si_perde_niente(self):
        def uhd(**k):
            return info(3840, 1600, 24, "hevc", **k)
        self.esito(uhd(audio=[traccia("eng")]), info(), qualita.DUBBIO, "audio ita")
        self.esito(uhd(audio=[traccia(canali=2), traccia("eng")]), info(), qualita.DUBBIO, "più ricca")
        self.esito(uhd(), info(audio=[traccia(codec="truehd")]), qualita.DUBBIO, "più ricca")
        self.esito(uhd(audio=[traccia(codec="dts"), traccia("eng")]), info(), qualita.DUBBIO, "TV")
        self.esito(uhd(audio=[traccia("und"), traccia("eng")]), info(), qualita.DUBBIO, "lingua")
        self.esito(uhd(), info(audio=[traccia(), traccia("eng", commento=True)]), qualita.DUBBIO, "commento")
        self.esito(uhd(), info(sub=["ita"]), qualita.DUBBIO, "sottotitoli ita")
        self.esito(uhd(sub=["ita", "eng"]), info(sub=["ita"]), qualita.MIGLIORE)
        self.esito(uhd(), dict(info(), esterni=1), qualita.DUBBIO, "separati")

    def test_edizioni_montaggi_e_file_illeggibili(self):
        uhd = info(3840, 1600, 24, "hevc")
        self.esito(dict(uhd, edizioni=["estesa"]), info(), qualita.DUBBIO, "edizioni")
        self.esito(uhd, info(durata=135), qualita.DUBBIO, "montaggio")
        self.esito(info(3840, 2160, 24, "hevc"), info(), qualita.DUBBIO, "inquadratura")
        for rotto in (dict(info(), video=None), dict(info(), audio=[]), dict(info(), durata=None), {}):
            self.esito(rotto, info(), qualita.DUBBIO)
            if rotto.get("audio") != []:
                self.esito(info(), rotto, qualita.DUBBIO)

    def test_edizione_dal_nome_dopo_l_anno(self):
        vuoto = {"video": None, "audio": [], "sottotitoli": [], "durata": None, "titolo": ""}
        with patch.object(controllo_file, "leggi", return_value=vuoto):
            for nome, edizioni, scadente in (("Film (2008) Extended Cut 2160p.mkv", ["estesa"], False),
                                             ("The.Final.Cut.2004.1080p.mkv", [], False), ("Film.2008.HDTS.x264.mkv", [], True),
                                             ("Film.2008.Directors.Cut.IMAX.mkv", ["imax", "regista"], False)):
                s = qualita.scheda(nome)
                self.assertEqual((s["edizioni"], s["scadente"]), (edizioni, scadente), nome)
            self.assertEqual(qualita.scheda("Film (2008).mkv", ["Film.2008.EXTENDED.mkv"])["edizioni"], ["estesa"])


def _isola_finta(percorso, identita):
    """Fuori da Windows: stessa cartella, stesso manifesto e stessa verifica, senza le chiamate di sistema."""
    if tuple(identita) != pulizia_visti.identita_file(percorso):
        raise OSError("Identità diversa")
    cartella = tempfile.mkdtemp(prefix=".mycinema-quarantena-", dir=os.path.dirname(percorso))
    dest = os.path.join(cartella, os.path.basename(percorso))
    Path(cartella, ".ignore").touch()
    Path(cartella, "manifesto.json").write_text(json.dumps({"origine": percorso, "destinazione": dest,
                                                             "identita": list(identita)}), encoding="utf-8")
    os.rename(percorso, dest)
    return cartella


def _recupera_finta(cartella, **_):
    m = json.loads(Path(cartella, "manifesto.json").read_text(encoding="utf-8"))
    if os.path.lexists(m["origine"]):
        raise FileExistsError(m["origine"])
    os.rename(m["destinazione"], m["origine"])


@unittest.skipUnless(FFMPEG and FFPROBE, "ffmpeg/ffprobe non disponibili")
class ProveSostituzione(unittest.TestCase):
    TITOLO = "Film Prova (2008)"

    @classmethod
    def setUpClass(cls):
        cls.campioni = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.campioni.cleanup)
        cls.modelli = {}
        for nome, size, lingue in (("grande", "1280x720", ("ita", "eng")), ("piccolo", "640x360", ("ita", "eng")),
                                   ("solo_eng", "1280x720", ("eng",))):
            p = os.path.join(cls.campioni.name, nome + ".mkv")
            cmd = [FFMPEG, "-nostdin", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=s={size}:r=12:d=24"]
            for i in range(len(lingue)):
                cmd += ["-f", "lavfi", "-i", f"sine=frequency={440 + 110 * i}:duration=24"]
            cmd += ["-map", "0:v:0"]
            for i, lingua in enumerate(lingue):
                cmd += ["-map", f"{i + 1}:a:0", f"-metadata:s:a:{i}", f"language={lingua}"]
            subprocess.run([*cmd, "-c:v", "mpeg4", "-q:v", "3", "-c:a", "ac3", "-b:a", "96k", p], check=True, capture_output=True,
                           timeout=120)
            cls.modelli[nome] = p

    def setUp(self):
        self.pile = ExitStack()
        self.addCleanup(self.pile.close)
        # percorso lungo: su Windows la cartella temporanea può avere il nome breve
        base = os.path.realpath(self.pile.enter_context(tempfile.TemporaryDirectory()))
        self.sorg, self.lib = os.path.join(base, "download"), os.path.join(base, "libreria")
        self.film = os.path.join(self.lib, "Film")
        os.makedirs(self.sorg)
        os.makedirs(self.film)
        self.opzioni = {"raccolta_migliora": True}
        self.app = SimpleNamespace(guardando=False)
        for p in (patch.object(impostazioni, "carica", side_effect=lambda: dict(self.opzioni)),
                  patch.object(raccolta, "_file_stato", return_value=os.path.join(base, "raccolta.json")),
                  patch.object(pulizia_visti, "_file_stato", return_value=os.path.join(base, "pulizia.json")),
                  patch.object(raccolta, "cartelle", return_value=[{"percorso": self.sorg, "modo": "sposta"}]),
                  patch.object(raccolta, "_destinazione_attuale", return_value=self.lib),
                  patch.object(raccolta, "_ritmo", return_value=None),
                  patch.object(raccolta, "controlla_contenuto", return_value=""),
                  patch.object(tmdb, "attivo", return_value=True), patch.object(tmdb, "salva_cache"),
                  patch.object(tmdb, "cerca_film", return_value={"id": 1001}),
                  patch.object(tmdb, "film_per_rinomina", return_value={"id": 1001, "titolo": "Film Prova", "anno": "2008"}),
                  patch.object(catalogo, "correzioni", return_value={"conferma": set(), "escludi": set(), "serie": {}, "nomi": {}}),
                  patch.object(catalogo, "salva_correzioni"),
                  patch.object(media, "_carica_cache", return_value={}), patch.object(media, "_salva_cache"),
                  patch.object(media.analizza_libreria, "film_info", {}, create=True),
                  patch.object(identificazioni, "leggi", return_value=None),
                  patch.object(identificazioni, "percorsi_protetti", return_value=set()),
                  patch.object(identificazioni, "estendi_percorsi_da_tenere", side_effect=set),
                  patch.object(controllo_file, "_strumento", side_effect=shutil.which)):
            self.pile.enter_context(p)
        if os.name != "nt":
            self.pile.enter_context(patch.object(qualita, "metti_da_parte", side_effect=_isola_finta))
            self.pile.enter_context(patch.object(pulizia_visti, "recupera_quarantena_windows", side_effect=_recupera_finta))

    def metti(self, modello, percorso):
        shutil.copyfile(self.modelli[modello], percorso)
        passato = time.time() - 3600
        os.utime(percorso, (passato, passato))
        return percorso

    def prepara(self, nuovo="grande", vecchio="piccolo", est=".mkv"):
        a = self.metti(vecchio, os.path.join(self.film, self.TITOLO + est))
        da = self.metti(nuovo, os.path.join(self.sorg, "Film.Prova.2008.1080p.WEB.x264.mkv"))
        return da, a

    def giro(self):
        righe = []
        fatti, dubbi = raccolta.raccogli(self.lib, righe.append, app=self.app)
        return fatti, dubbi, righe

    def peso(self, modello):
        return os.path.getsize(self.modelli[modello])

    def quarantena(self):
        return [os.path.join(r, n) for r, _, nomi in os.walk(self.lib) if ".mycinema-quarantena-" in r
                for n in nomi if n.endswith((".mkv", ".mp4"))]

    def test_sostituisce_conserva_e_annulla(self):
        for stesso_disco in (True, False):
            with self.subTest(stesso_disco=stesso_disco), patch.object(raccolta, "_stesso_disco", return_value=stesso_disco):
                da, a = self.prepara()
                fatti, _, righe = self.giro()
                self.assertEqual(len(fatti), 1, righe)
                self.assertFalse(os.path.exists(da))
                self.assertEqual(os.path.getsize(a), self.peso("grande"))
                self.assertEqual([os.path.getsize(p) for p in self.quarantena()], [self.peso("piccolo")])
                s = raccolta.stato(strict=True)
                self.assertFalse(s["sostituzioni"])
                self.assertEqual(s["diagnostica_trasferimenti"][-1]["motivo"], "sostituita_copia_peggiore")
                self.assertEqual(raccolta.annulla(s["storico"][-1]), "")
                self.assertEqual((os.path.getsize(da), os.path.getsize(a)), (self.peso("grande"), self.peso("piccolo")))
                self.assertEqual(self.quarantena(), [])
                os.remove(raccolta._file_stato())

    def test_guasto_a_ogni_operazione(self):
        """Replacing a film and undoing it, with the disk refusing or the PC dying at every single operation: neither copy may be lost."""
        from prove.prove_raccolta_guasti import Guasto, Spento
        pesi = {self.peso("grande"), self.peso("piccolo")}
        contenuti = {self.peso(m): Path(self.modelli[m]).read_bytes() for m in ("grande", "piccolo")}

        def interi():
            """Sizes of the complete copies, wherever they are; partial copies have another name."""
            return {len(b) for c in (self.sorg, self.lib) for p in Path(c).rglob("*.mkv") if (b := p.read_bytes()) == contenuti.get(len(b))}

        def pubblica(da, a):
            if os.path.lexists(a):
                raise FileExistsError(a)
            os.rename(da, a)
            return True
        self.pile.enter_context(patch.object(raccolta, "_pubblica_senza_sovrascrivere", pubblica))
        self.pile.enter_context(patch.object(raccolta.time, "sleep"))
        self.pile.enter_context(patch.object(qualita, "riproducibile", return_value=""))
        for cosa, minimo in (("replace", 5), ("undo", 4)):
            for tipo in ("rifiuto", "prima", "dopo"):
                n = 0
                while True:
                    n += 1
                    for c in (self.sorg, self.lib):
                        shutil.rmtree(c)
                    os.makedirs(self.sorg)
                    os.makedirs(self.film)
                    for f in (raccolta._file_stato(), pulizia_visti._file_stato()):
                        if os.path.exists(f):
                            os.remove(f)
                    da, a = self.prepara()
                    if cosa == "undo":
                        self.assertEqual(len(self.giro()[0]), 1)
                    with Guasto(os.path.dirname(self.lib), n, tipo) as g, patch("logging.exception"), patch("logging.warning"):
                        try:
                            self.giro() if cosa == "replace" else raccolta.annulla(raccolta.stato()["storico"][-1])
                        except (Spento, OSError):
                            pass
                    caso = f"{cosa}, {tipo} at {n}: {g.dove}"
                    self.assertEqual(interi(), pesi, f"a copy is lost: {caso}")
                    if not g.dove:
                        break
                    self.giro()
                    self.giro()
                    self.assertEqual(interi(), pesi, f"a copy is lost afterwards: {caso}")
                    self.assertTrue(os.path.isfile(a) and os.path.getsize(a) in pesi, f"the library is left without the film: {caso} {[str(p) for c in (self.sorg, self.lib) for p in Path(c).rglob('*')]}")
                self.assertGreaterEqual(n, minimo, f"{cosa} {tipo}: too few operations seen")

    def test_spento_o_dubbio_restano_entrambe(self):
        for perche, nuovo, vecchio, acceso, esito in (
                ("spento", "grande", "piccolo", False, qualita.MIGLIORE), ("peggiore", "piccolo", "grande", True, qualita.PEGGIORE),
                ("lingua persa", "solo_eng", "piccolo", True, qualita.DUBBIO)):
            with self.subTest(perche):
                self.opzioni["raccolta_migliora"] = acceso
                da, a = self.prepara(nuovo, vecchio)
                fatti, dubbi, _ = self.giro()
                self.assertEqual((fatti, len(dubbi)), ([], 1))
                self.assertEqual(dubbi[0]["sostituisce"]["esito"], esito, dubbi[0]["motivo"])
                self.assertEqual((os.path.getsize(da), os.path.getsize(a)), (self.peso(nuovo), self.peso(vecchio)))
                self.assertEqual(self.quarantena(), [])
                # il «va bene» normale (anche dal telefono) non sostituisce mai
                self.assertEqual(raccolta.conferma(dubbi[0], app=self.app, log=lambda _: None), [])
                self.assertEqual(os.path.getsize(a), self.peso(vecchio))

    def test_non_tocca_file_protetti_o_mentre_guardi(self):
        da, a = self.prepara()
        pulizia_visti.tieni([a])
        _, dubbi, _ = self.giro()
        self.assertIn("scelto di tenere", dubbi[0]["motivo"])
        pulizia_visti.non_tenere([a])
        self.app.guardando = True
        _, dubbi, _ = self.giro()
        self.assertIn("stai guardando", dubbi[0]["motivo"])
        self.app.guardando = False
        # comincia a guardare dopo la decisione: la copia attuale non si muove
        with patch.object(qualita, "vietato", side_effect=["", "stai guardando qualcosa: riprovo dopo"]):
            fatti, _, righe = self.giro()
        self.assertEqual(fatti, [])
        self.assertTrue(any("stai guardando" in r for r in righe), righe)
        self.assertEqual((os.path.getsize(da), os.path.getsize(a)), (self.peso("grande"), self.peso("piccolo")))

    def test_acquisizione_video_illeggibile_non_pubblica_ne_cancella(self):
        for stesso_disco, modo in ((True, "sposta"), (False, "sposta"), (False, "copia")):
            with self.subTest(stesso_disco=stesso_disco, modo=modo), patch.object(raccolta, "_stesso_disco", return_value=stesso_disco):
                da = os.path.join(self.sorg, "Film.Prova.2008.mkv")
                a = os.path.join(self.film, self.TITOLO + ".mkv")
                dati = b"not an encoded video" * 2048
                Path(da).write_bytes(dati)
                os.utime(da, (time.time() - 3600,) * 2)
                v = {"sorgente": da, "destinazione": a, "modo": modo, "dimensione": len(dati),
                     "rel": os.path.basename(da), "nuovo": os.path.basename(a), "cartella": self.sorg, "tipo": "film"}
                self.assertEqual(raccolta.esegui([v], log=lambda _: None, app=self.app), [])
                self.assertEqual(Path(da).read_bytes(), dati)
                self.assertFalse(os.path.lexists(a) or os.path.lexists(a + ".dd_parziale"))
                stato = raccolta.stato()
                self.assertFalse(stato["fatti"] or stato["in_attesa"] or stato["storico"])
                self.assertEqual(stato["diagnostica_trasferimenti"][-1]["motivo"], "video_metadati_non_leggibili")
                # A completed, decodable retry of the same name is accepted.
                self.metti("piccolo", da)
                v["dimensione"] = os.path.getsize(da)
                self.assertEqual(len(raccolta.esegui([v], log=lambda _: None, app=self.app)), 1)
                self.assertEqual(Path(a).read_bytes(), Path(self.modelli["piccolo"]).read_bytes())
                if modo == "copia":
                    self.assertTrue(os.path.isfile(da))
                    os.remove(da)
                else:
                    self.assertFalse(os.path.exists(da))
                os.remove(a)
                raccolta.salva_stato(dict(raccolta.stato(), fatti={}, storico=[]))

    def test_video_breve_lento_e_assenza_strumenti(self):
        da = os.path.join(self.sorg, "short.mkv")
        subprocess.run([FFMPEG, "-nostdin", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=160x90:r=1:d=2",
                        "-c:v", "mpeg4", da], check=True, capture_output=True, timeout=30)
        self.assertEqual(qualita.riproducibile(da), "")
        a = os.path.join(self.film, "short.mkv")
        v = {"sorgente": da, "destinazione": a, "modo": "sposta", "dimensione": os.path.getsize(da), "rel": "short.mkv"}
        with patch.object(controllo_file, "_strumento", return_value=None):
            self.assertFalse(raccolta.trasferisci(v, log=lambda _: None))
        self.assertTrue(os.path.isfile(da) and not os.path.lexists(a))
        # A source mutated during decoding must never make it to publication.
        def modifica(*args, **kwargs):
            with open(da, "ab") as f:
                f.write(b"changed")
            return ""
        messaggi = []
        with patch.object(qualita, "riproducibile", side_effect=modifica):
            self.assertFalse(raccolta.trasferisci(v, log=messaggi.append))
        self.assertTrue(any("file cambiato durante il controllo" in m for m in messaggi))
        self.assertTrue(os.path.isfile(da) and not os.path.lexists(a))

    def test_recupero_riprova_decodifica_reale(self):
        da = os.path.join(self.sorg, "ripresa.mkv")
        a = os.path.join(self.film, "ripresa.mkv")
        self.metti("piccolo", da)
        v = {"sorgente": da, "destinazione": a, "modo": "sposta", "dimensione": os.path.getsize(da),
             "rel": "ripresa.mkv", "nuovo": "ripresa.mkv", "cartella": self.sorg, "tipo": "film"}
        firma = raccolta._impronta(da)
        raccolta._prepara_acquisizione(v, firma, firma)
        os.rename(da, a)
        self.assertEqual(raccolta._recupera_acquisizioni(lambda _: None, app=self.app), [v])
        self.assertFalse(raccolta.stato(strict=True)["in_attesa"])
        self.assertEqual(Path(a).read_bytes(), Path(self.modelli["piccolo"]).read_bytes())
        # Simulated interrupted journal with an unreadable publication that
        # matches its recorded identity. No new history or removal is allowed.
        bad = os.path.join(self.sorg, "danneggiato.mkv")
        dest = os.path.join(self.film, "danneggiato.mkv")
        dati = b"unreadable media" * 2048
        Path(bad).write_bytes(dati)
        v = dict(v, sorgente=bad, destinazione=dest, dimensione=len(dati), rel="danneggiato.mkv", nuovo="danneggiato.mkv")
        firma = raccolta._impronta(bad)
        raccolta._prepara_acquisizione(v, firma, firma)
        os.rename(bad, dest)
        self.assertEqual(raccolta._recupera_acquisizioni(lambda _: None, app=self.app), [])
        self.assertIn(bad, raccolta.stato(strict=True)["in_attesa"])
        self.assertEqual(len(raccolta.stato(strict=True)["storico"]), 1)
        self.assertEqual(Path(dest).read_bytes(), dati)

    def test_decodifica_adatta_carico_e_priorita(self):
        from core import coordinatore, peso
        self.app.guardando = True
        comandi, priorita = [], []
        avvia = subprocess.Popen
        def traccia(cmd, *args, **kw):
            comandi.append(cmd)
            return avvia(cmd, *args, **kw)
        with patch.object(qualita.subprocess, "Popen", side_effect=traccia), \
                patch.object(coordinatore, "_pressione_cpu", return_value=.95), \
                patch.object(peso, "in_affanno", return_value=False), \
                patch.object(coordinatore.RitmoAnalisi, "priorita_processo", side_effect=lambda p, bassa: priorita.append(bassa)):
            self.assertEqual(qualita.riproducibile(self.modelli["piccolo"], app=self.app), "")
        decodifiche = [c for c in comandi if "-i" in c]
        self.assertEqual(len(decodifiche), 3)
        for cmd in decodifiche:
            self.assertEqual(cmd[cmd.index("-readrate") + 1], "4")
            self.assertEqual(cmd[cmd.index("-threads") + 1], "1")
        self.assertTrue(priorita and all(priorita))

        # A child already running changes I/O priority on a playback transition
        # without being restarted or suspended.
        priorita.clear()
        class Processo:
            returncode = 0
            pronto = False
            def __enter__(self): return self
            def __exit__(self, *exc): pass
            def poll(self): return 0 if self.pronto else None
            def communicate(p, timeout=None):
                if not p.pronto:
                    self.app.guardando = False
                    p.pronto = True
                    raise subprocess.TimeoutExpired("fixture", timeout)
                return "ok", ""
        processo = Processo()
        ritmo = coordinatore.RitmoAnalisi(None, app=self.app)
        with patch.object(qualita.subprocess, "Popen", return_value=processo) as avvii, \
                patch.object(peso, "in_affanno", return_value=False), \
                patch.object(ritmo, "priorita_processo", side_effect=lambda p, bassa: priorita.append(bassa)):
            self.assertEqual(qualita._prova_processo(["fixture"], None, 2, ritmo), (0, "ok", ""))
        self.assertEqual(priorita, [True, False])
        avvii.assert_called_once()

    def test_stop_interrompe_e_riassorbe_processo_di_verifica(self):
        stop = threading.Event()
        processi = []
        avvia = subprocess.Popen
        def traccia(*args, **kwargs):
            p = avvia(*args, **kwargs)
            processi.append(p)
            stop.set()
            return p
        with patch.object(qualita.subprocess, "Popen", side_effect=traccia):
            with self.assertRaises(InterruptedError):
                qualita._prova_processo([sys.executable, "-c", "import time; time.sleep(20)"], stop, 30)
        self.assertEqual(len(processi), 1)
        self.assertIsNotNone(processi[0].poll())

    def test_file_troncato_non_sostituisce(self):
        da, a = self.prepara()
        with open(da, "r+b") as f:
            f.truncate(self.peso("grande") // 2)
        os.utime(da, (time.time() - 3600,) * 2)
        fatti, dubbi, _ = self.giro()
        self.assertEqual(fatti, [])
        self.assertEqual(os.path.getsize(a), self.peso("piccolo"))
        self.assertTrue(os.path.exists(da) and dubbi and not self.quarantena())
        self.assertTrue(qualita.riproducibile(da))
        self.assertEqual(qualita.riproducibile(a), "")

    def test_pubblicazione_fallita_rimette_la_copia_attuale(self):
        for stesso_disco in (True, False):
            for guasto in ({"side_effect": OSError("disco pieno")}, {"return_value": False}):
                with self.subTest(stesso_disco=stesso_disco, guasto=guasto), \
                        patch.object(raccolta, "_stesso_disco", return_value=stesso_disco), \
                        patch.object(raccolta, "_pubblica_senza_sovrascrivere", **guasto):
                    da, a = self.prepara()
                    fatti, _, _ = self.giro()
                    self.assertEqual(fatti, [])
                    self.assertEqual((os.path.getsize(da), os.path.getsize(a)), (self.peso("grande"), self.peso("piccolo")))
                    self.assertEqual(self.quarantena(), [])
                    self.assertFalse(raccolta.stato(strict=True)["sostituzioni"])
        # nessun residuo impedisce di riprovare
        self.assertEqual(len(self.giro()[0]), 1)
        self.assertEqual(os.path.getsize(a), self.peso("grande"))

    def test_arresto_a_meta_rimette_la_copia_di_prima(self):
        class Spento(BaseException):
            pass
        da, a = self.prepara()

        def spegni(*_):
            raise Spento
        # come se il processo sparisse: né la pubblicazione né il ripristino vengono eseguiti
        with patch.object(raccolta, "_pubblica_senza_sovrascrivere", side_effect=spegni), \
                patch.object(qualita, "rimetti", side_effect=spegni), self.assertRaises(Spento):
            self.giro()
        self.assertFalse(os.path.exists(a))
        self.assertTrue(raccolta.stato(strict=True)["sostituzioni"])
        self.opzioni["raccolta_migliora"] = False
        self.giro()
        self.assertEqual((os.path.getsize(da), os.path.getsize(a)), (self.peso("grande"), self.peso("piccolo")))
        self.assertFalse(raccolta.stato(strict=True)["sostituzioni"])

    def test_scelta_a_mano_e_proposta_cambiata(self):
        self.opzioni["raccolta_migliora"] = False
        da, a = self.prepara("solo_eng")
        _, (voce,), _ = self.giro()
        vecchia = copy.deepcopy(voce)
        vecchia["revisione"] = "altra"
        with self.assertRaises(OSError):
            raccolta.sostituisci(vecchia, app=self.app)
        self.metti("solo_eng", a)   # la copia in libreria è cambiata dopo aver mostrato la proposta
        os.utime(a, None)
        self.assertEqual(raccolta.sostituisci(voce, app=self.app, log=lambda _: None), [])
        self.assertTrue(os.path.exists(da) and os.path.exists(a) and not self.quarantena())
        self.metti("piccolo", a)
        _, (voce,), _ = self.giro()
        self.assertEqual(len(raccolta.sostituisci(voce, app=self.app, log=lambda _: None)), 1)
        self.assertEqual(os.path.getsize(a), self.peso("solo_eng"))
        self.assertEqual([os.path.getsize(p) for p in self.quarantena()], [self.peso("piccolo")])

    def test_altra_estensione_e_doppioni(self):
        da, a = self.prepara(est=".mp4")   # stesso film, contenitore diverso: non deve nascere un doppione
        self.assertEqual(len(self.giro()[0]), 1)
        nuovo = os.path.join(self.film, self.TITOLO + ".mkv")
        self.assertFalse(os.path.exists(a))
        self.assertEqual(os.path.getsize(nuovo), self.peso("grande"))
        self.metti("piccolo", a)
        diverso = self.metti("piccolo", os.path.join(self.film, "Altro Film (2008).mkv"))
        terzo = self.metti("solo_eng", os.path.join(self.film, "Film Prova (2008).avi"))
        self.opzioni["raccolta_migliora"] = False
        (g,) = qualita.doppioni(self.lib)
        self.assertEqual({os.path.basename(c["percorso"]): bool(c["superata_da"]) for c in g["copie"]},
                         {"Film Prova (2008).mkv": False, "Film Prova (2008).mp4": True, "Film Prova (2008).avi": False})
        self.assertEqual(raccolta.sistema_doppioni(self.lib, app=self.app, log=lambda _: None), [])
        self.assertTrue(os.path.exists(a))
        self.opzioni["raccolta_migliora"] = True
        self.assertEqual(raccolta.sistema_doppioni(self.lib, app=self.app, log=lambda _: None), [a])
        self.assertTrue(all(os.path.exists(p) for p in (nuovo, diverso, terzo)) and not os.path.exists(a))

    def test_doppione_a_mano_solo_se_resta_una_copia_buona(self):
        a = self.metti("piccolo", os.path.join(self.film, self.TITOLO + ".mp4"))
        b = self.metti("grande", os.path.join(self.film, self.TITOLO + ".mkv"))
        (g,) = qualita.doppioni(self.lib)
        copia, altra = (next(c for c in g["copie"] if c["percorso"] == p) for p in (a, b))
        with open(b, "r+b") as f:
            f.truncate(5000)
        with self.assertRaises(OSError):
            qualita.togli_copia(copia, [altra], self.app)
        self.assertTrue(os.path.exists(a))

    def test_copia_con_difetto_noto_richiede_conferma_anche_con_automatico(self):
        from core import peso
        da, a = self.prepara()
        with patch.object(peso, "difetto_grave", side_effect=lambda p: "rovinato" if p == a else ""):
            fatti, (voce,), _ = self.giro()
            self.assertEqual(fatti, [])
            self.assertIn("ha un difetto rilevato", voce["motivo"])
            self.assertNotIn("autorizzata", voce["sostituisce"])
            self.assertTrue(os.path.isfile(da) and os.path.isfile(a))
            self.assertEqual(self.quarantena(), [])
            self.assertEqual(len(raccolta.sostituisci(voce, app=self.app, log=lambda _: None)), 1)
        self.assertEqual(os.path.getsize(a), self.peso("grande"))
        self.assertEqual([os.path.getsize(p) for p in self.quarantena()], [self.peso("piccolo")])

    def test_doppione_non_si_toglie_se_superstite_ha_difetto_noto(self):
        from core import peso
        a = self.metti("piccolo", os.path.join(self.film, self.TITOLO + ".mp4"))
        b = self.metti("grande", os.path.join(self.film, self.TITOLO + ".mkv"))
        (g,) = qualita.doppioni(self.lib)
        copia, altra = (next(c for c in g["copie"] if c["percorso"] == p) for p in (a, b))
        with patch.object(peso, "difetto_grave", side_effect=lambda p: "rovinato" if p == b else ""), patch.object(qualita, "riproducibile", return_value="") as decodifica:
            with self.assertRaisesRegex(OSError, "difetto noto"):
                qualita.togli_copia(copia, [altra], self.app)
            decodifica.assert_not_called()
        self.assertTrue(os.path.exists(a) and os.path.exists(b))
        self.assertEqual(self.quarantena(), [])

    def test_doppione_non_si_toglie_se_superstite_cambia_durante_prova(self):
        a = self.metti("piccolo", os.path.join(self.film, self.TITOLO + ".mp4"))
        b = self.metti("grande", os.path.join(self.film, self.TITOLO + ".mkv"))
        (g,) = qualita.doppioni(self.lib)
        copia, altra = (next(c for c in g["copie"] if c["percorso"] == p) for p in (a, b))

        def cambia(percorso, durata, stop, *, app):
            self.assertEqual(percorso, b)
            self.assertIs(app, self.app)
            st = os.stat(b)
            os.utime(b, ns=(st.st_atime_ns, st.st_mtime_ns + 2_000_000_000))
            return ""
        with patch.object(qualita, "riproducibile", side_effect=cambia) as prova:
            with self.assertRaisesRegex(OSError, "l'altra copia non si riproduce, ha un difetto noto o è cambiata"):
                qualita.togli_copia(copia, [altra], self.app)
            prova.assert_called_once()
        self.assertTrue(os.path.exists(a) and os.path.exists(b))
        self.assertEqual(self.quarantena(), [])

    def test_azioni_web_solo_dal_pc_e_confermate(self):
        pag = Pagine(self.app, SimpleNamespace())
        for azione in ("raccolta_sostituisci", "doppioni", "doppione_togli"):
            self.assertFalse(pag.fai({"azione": azione, "conferma": True, "_remoto": True})["ok"])
        self.assertFalse(pag.fai({"azione": "imposta", "chiave": "raccolta_migliora", "valore": True, "_remoto": True})["ok"])
        self.assertFalse(pag.fai({"azione": "imposta", "chiave": "raccolta_migliora", "valore": "si"})["ok"])
        self.assertIs(impostazioni.PREDEFINITE["raccolta_migliora"], False)
        self.opzioni["raccolta_migliora"] = False
        da, a = self.prepara()
        _, (voce,), _ = self.giro()
        self.assertFalse(pag.a_raccolta_sostituisci({"sorgente": da, "revisione": voce["revisione"]})["ok"])
        self.assertFalse(pag.a_raccolta_sostituisci({"sorgente": da, "revisione": "x", "conferma": True})["ok"])
        self.assertEqual(os.path.getsize(a), self.peso("piccolo"))


if __name__ == "__main__":
    unittest.main()
