"""What protects the files of the PC: personal lists, cleanup, downloaded files, requests from the network."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import catalogo, controllo_file, media, pulizia_visti, registri, sincronia_sub, sonno, sottotitoli


class Registri(unittest.TestCase):
    def setUp(self):
        c = tempfile.TemporaryDirectory()
        self.addCleanup(c.cleanup)
        self.casa = Path(c.name)
        self.file = str(self.casa / "lista.json")

    def test_giro_completo(self):
        self.assertEqual(registri.leggi(self.file, dict, rigorosa=True), {})   # never existed: really empty
        registri.scrivi(self.file, {"a": 1})
        registri.scrivi(self.file, {"a": 2})
        self.assertEqual(registri.leggi(self.file, dict), {"a": 2})
        self.assertEqual(sorted(p.name for p in self.casa.iterdir()), ["lista.json", "lista.json.prima"])

    def test_rovinato(self):
        registri.scrivi(self.file, {"a": 1})
        registri.scrivi(self.file, {"a": 2})
        for guasto in (b"", b"\0" * 40, b'{"a": ', b"[1]"):
            Path(self.file).write_bytes(guasto)
            self.assertEqual(registri.leggi(self.file, dict), {"a": 1}, guasto)
            with self.assertRaises(registri.Illeggibile):
                registri.leggi(self.file, dict, rigorosa=True)
        Path(self.file).write_bytes(b"rotto")
        registri.scrivi(self.file, {"a": 3})
        self.assertEqual((registri.leggi(self.file, dict, rigorosa=True), Path(self.file + ".rovinato").read_bytes()), ({"a": 3}, b"rotto"))
        self.assertEqual(json.loads(Path(self.file + ".prima").read_text()), {"a": 1})   # the damaged one never becomes the good copy

    def test_sparito(self):
        registri.scrivi(self.file, ["a"])
        registri.scrivi(self.file, ["a", "b"])
        os.remove(self.file)
        self.assertEqual(registri.leggi(self.file, list), ["a"])
        with self.assertRaises(registri.Illeggibile):
            registri.leggi(self.file, list, rigorosa=True)

    def test_bloccato_un_istante_o_a_lungo(self):
        registri.scrivi(self.file, {"a": 1})
        volte, vero = [], open

        def aperto(p, *a, **k):
            if p == self.file and len(volte) < limite:
                volte.append(1)
                raise PermissionError("antivirus")
            return vero(p, *a, **k)
        with patch("builtins.open", aperto), patch.object(registri.time, "sleep"):
            limite = 2
            self.assertEqual(registri.leggi(self.file, dict, rigorosa=True), {"a": 1})
            limite, volte[:] = 999, []
            with self.assertRaises(registri.Illeggibile):
                registri.leggi(self.file, dict, rigorosa=True)
            with self.assertRaises(PermissionError):   # what cannot be read is never replaced with something emptier
                registri.scrivi(self.file, {})
        self.assertEqual(registri.leggi(self.file, dict), {"a": 1})

    def test_disco_pieno(self):
        registri.scrivi(self.file, {"a": 1})
        with patch.object(registri.os, "fsync", side_effect=OSError("disco pieno")), self.assertRaises(OSError):
            registri.scrivi(self.file, {"a": 2})
        self.assertEqual((registri.leggi(self.file, dict), len(list(self.casa.iterdir()))), ({"a": 1}, 1))


class Pulizia(unittest.TestCase):
    def test_senza_elenco_dei_protetti_non_si_cancella(self):
        """The list of what to keep, or of what went on while asleep, is damaged: automatic cleanup must propose nothing."""
        with tempfile.TemporaryDirectory() as casa:
            film = Path(casa, "libreria", "Film", "Dune (2021).mkv")
            film.parent.mkdir(parents=True)
            film.write_bytes(b"x")
            storico = {"serie": {}, "film": {catalogo.chiave("Dune"): {"nome": "Dune", "anno": "2021", "data": "2020-01-01"}}}
            with patch.object(pulizia_visti, "_file_stato", lambda: str(Path(casa, "p.json"))), patch.object(sonno, "_file", lambda: str(Path(casa, "s.json"))), \
                    patch.object(pulizia_visti.visti, "carica", lambda *a, **k: json.loads(json.dumps(storico))), \
                    patch("core.identificazioni.gruppi_serie", lambda **k: {}), patch("core.identificazioni.percorsi_protetti", lambda: set()), \
                    patch("core.identificazioni.estendi_percorsi_da_tenere", lambda p: set(p)), \
                    patch.object(pulizia_visti.media, "libreria", lambda c: ({}, [("Dune", "2021", str(film))])), \
                    patch.object(pulizia_visti.visti, "film_visto", lambda *a, **k: True, create=True):
                trova = lambda: [v["percorso"] for v in pulizia_visti.da_cancellare_in_automatico(str(film.parent.parent))]   # noqa: E731
                prima = trova()
                pulizia_visti.tieni([str(film)])
                self.assertEqual(trova(), [])
                Path(casa, "p.json").write_bytes(b"\0\0\0")
                self.assertEqual(trova(), [])
                with self.assertRaises(registri.Illeggibile):
                    pulizia_visti.tenuti(rigorosa=True)
                Path(casa, "p.json").unlink()
                Path(casa, "s.json").write_bytes(b"{")
                self.assertEqual(trova(), [])
                Path(casa, "s.json").unlink()
                self.assertEqual(trova(), prima)
            self.assertEqual(prima, [str(film)], "without damage the film would really be proposed")


class Immagini(unittest.TestCase):
    def test_solo_copertine(self):
        for buono in ("https://image.tmdb.org/t/p/w500/a.jpg", "https://static.tvmaze.com/uploads/a.jpg", "http://static.tvmaze.com/a.jpg"):
            self.assertTrue(media.immagine_permessa(buono), buono)
        for cattivo in ("", None, "file:///C:/Users/x/segreto.txt", "FILE:///etc/passwd", "ftp://image.tmdb.org/a", "http://192.168.1.1/", "http://127.0.0.1:8096/", "https://image.tmdb.org.male.it/a",
                        "https://image.tmdb.org@male.it/a", "https://male.it/?image.tmdb.org", "https://image.tmdb.org:22/a", "//image.tmdb.org/a", "https://maletvmaze.com/a", "http://[::1"):
            self.assertFalse(media.immagine_permessa(cattivo), cattivo)

    def test_nessun_file_del_pc(self):
        with tempfile.TemporaryDirectory() as casa, patch.object(media.android, "cartella_dati", lambda: casa):
            segreto = Path(casa, "segreto.txt")
            segreto.write_text("segreto")
            self.assertIsNone(media.locandina(segreto.as_uri()))
            self.assertFalse(any(p.read_bytes() == b"segreto" for p in Path(casa).rglob("*.jpg")))

    def test_redirect_verificato_prima_della_rete(self):
        import io
        import urllib.request
        from email.message import Message
        from urllib.response import addinfourl

        origine = "https://image.tmdb.org/t/p/w500/a.jpg"
        consentita = "https://static.tvmaze.com/uploads/a.jpg"
        for destinazione, permesso in ((consentita, True),
                ("https://example.invalid/a.jpg", False), ("http://127.0.0.1/a.jpg", False),
                ("http://image.tmdb.org/a.jpg", False)):
            richieste = []

            class Trasporto(urllib.request.HTTPHandler, urllib.request.HTTPSHandler):
                def https_open(self, req):
                    richieste.append(req.full_url)
                    headers = Message()
                    if req.full_url == origine:
                        headers["Location"] = destinazione
                        risposta = addinfourl(io.BytesIO(b""), headers, req.full_url, 302)
                        risposta.msg = "Found"
                    else:
                        risposta = addinfourl(io.BytesIO(b"poster"), headers, req.full_url, 200)
                        risposta.msg = "OK"
                    return risposta
                http_open = https_open

            vero = urllib.request.build_opener
            with self.subTest(destinazione=destinazione), tempfile.TemporaryDirectory() as casa, \
                    patch.object(media.android, "cartella_dati", lambda: casa), \
                    patch.object(urllib.request, "build_opener", lambda *h: vero(*h, urllib.request.ProxyHandler({}), Trasporto())):
                # The actual urllib redirect stack must not initiate an unapproved request.
                risultato = media.locandina(origine)
                self.assertEqual(richieste, [origine, consentita] if permesso else [origine])
                if permesso:
                    self.assertEqual(Path(risultato).read_bytes(), b"poster")
                else:
                    self.assertIsNone(risultato)
                    self.assertEqual(list(Path(casa).rglob("*.jpg")), [])
                self.assertFalse(list(Path(casa).rglob("*.part")))

    def test_download_concorrenti_stesso_poster(self):
        import io

        url = "https://image.tmdb.org/t/p/w500/concorrenza.jpg"
        secondo = []
        prima_copia = b"a" * (64 * 1024) + b"b"

        class PrimaRisposta(io.BytesIO):
            def read(self, size=-1):
                if self.tell() == 64 * 1024 and not secondo:
                    secondo.append(media.locandina(url))
                    self_outer.assertEqual(Path(secondo[0]).read_bytes(), b"seconda")
                return super().read(size)

        self_outer = self
        with tempfile.TemporaryDirectory() as casa, patch.object(media.android, "cartella_dati", lambda: casa), \
                patch.object(media, "_apri_locandina", side_effect=[PrimaRisposta(prima_copia), io.BytesIO(b"seconda")]), \
                patch.object(media, "comprimi_immagine", return_value=False):
            prima = media.locandina(url)
            self.assertTrue(prima and secondo[0])
            self.assertEqual(prima, secondo[0])
            self.assertEqual(Path(prima).read_bytes(), prima_copia)
            self.assertFalse(list(Path(casa).rglob("*.part")))

    def test_locandina_rifiuta_anche_chiamanti_diretti(self):
        with patch.object(media, "_apri_locandina") as rete:
            for url in ("https://example.invalid/a.jpg", "https://:password@image.tmdb.org/a.jpg", None, 42):
                self.assertIsNone(media.locandina(url))
            rete.assert_not_called()


class CredenzialiSottotitoli(unittest.TestCase):
    def test_cifratura_fallita_non_scrive_e_non_revoca_account(self):
        with patch.object(sottotitoli, "_dpapi", side_effect=OSError("DPAPI")), \
                patch.object(sottotitoli.impostazioni, "imposta_account_sottotitoli") as salva, \
                patch.dict(sottotitoli._token, {"valore": "token precedente", "base": "base precedente"}):
            with self.assertRaisesRegex(RuntimeError, "Account precedente conservato"):
                sottotitoli.salva_account("chiave", "utente", "segreto sintetico")
            salva.assert_not_called()
            self.assertEqual(sottotitoli._token, {"valore": "token precedente", "base": "base precedente"})

    def test_account_salvato_una_volta_e_password_mai_in_chiaro(self):
        old = {"os_chiave": "vecchia", "os_utente": "vecchio", "os_password": "dpapi:vecchia", "altro": 42}
        with patch.object(sottotitoli, "_dpapi", return_value=b"protetta") as cifra, \
                patch.object(sottotitoli.impostazioni, "carica", return_value=dict(old)), \
                patch.object(sottotitoli.impostazioni, "salva") as salva, \
                patch.dict(sottotitoli._token, {"valore": "vecchio", "base": "vecchia"}):
            sottotitoli.salva_account(" chiave ", " utente ", "segreto sintetico")
            cifra.assert_called_once_with(b"segreto sintetico")
            salva.assert_called_once_with({"os_chiave": "chiave", "os_utente": "utente",
                                         "os_password": "dpapi:cHJvdGV0dGE=", "altro": 42})
            self.assertEqual(sottotitoli._token, {"valore": None, "base": sottotitoli.API})
        with patch.object(sottotitoli.impostazioni, "salva") as salva:
            with self.assertRaises(ValueError):
                sottotitoli.impostazioni.imposta_account_sottotitoli("a", "b", "non cifrata")
            salva.assert_not_called()

    def test_salvataggio_fallito_non_invalida_sessione(self):
        with patch.object(sottotitoli, "_dpapi", return_value=b"protetta"), \
                patch.object(sottotitoli.impostazioni, "imposta_account_sottotitoli", side_effect=OSError("disco pieno")), \
                patch.dict(sottotitoli._token, {"valore": "vecchio", "base": "vecchia"}):
            with self.assertRaises(OSError):
                sottotitoli.salva_account("chiave", "utente", "segreto sintetico")
            self.assertEqual(sottotitoli._token, {"valore": "vecchio", "base": "vecchia"})

    def test_password_precedente_illeggibile_non_viene_sostituita(self):
        from core.ui_web_pagine import Pagine

        with patch.object(sottotitoli.impostazioni, "carica", return_value={"os_password": "dpapi:illeggibile"}), \
                patch.object(sottotitoli, "_password", return_value=""), \
                patch.object(sottotitoli, "salva_account") as salva, patch.object(sottotitoli, "accedi") as accesso:
            r = Pagine.a_account_sottotitoli(None, {"chiave": "nuova", "utente": "utente"})
            self.assertFalse(r["ok"])
            self.assertIn("Inseriscila di nuovo", r["errore"])
            salva.assert_not_called()
            accesso.assert_not_called()


class CredenzialiAPI(unittest.TestCase):
    def test_redirect_api_resta_sullo_stesso_host_https(self):
        import io
        import urllib.request
        from email.message import Message
        from urllib.response import addinfourl
        from core import rete_sicura, tmdb

        for apri, origine, altra_api in (
                (tmdb._apri_api, "https://api.themoviedb.org/3/x?api_key=chiave-test", "https://image.tmdb.org/x"),
                (sottotitoli._apri_api, "https://api.opensubtitles.com/api/v1/x", "https://vip-api.opensubtitles.com/api/v1/x")):
            host = urllib.parse.urlsplit(origine).hostname
            consentita = f"https://{host}/ok"
            for destinazione, permessa in ((consentita, True), (altra_api, False),
                    ("https://example.invalid/x", False), (f"http://{host}/x", False),
                    (f"https://{host}:444/x", False), (f"https://utente@{host}/x", False)):
                richieste = []

                class Trasporto(urllib.request.HTTPHandler, urllib.request.HTTPSHandler):
                    def https_open(self, req):
                        richieste.append((req.full_url, req.get_header("Authorization")))
                        headers = Message()
                        if req.full_url == origine:
                            headers["Location"] = destinazione
                            risposta = addinfourl(io.BytesIO(b""), headers, req.full_url, 302)
                            risposta.msg = "Found"
                        else:
                            risposta = addinfourl(io.BytesIO(b"ok"), headers, req.full_url, 200)
                            risposta.msg = "OK"
                        return risposta
                    http_open = https_open

                vero = urllib.request.build_opener
                req = urllib.request.Request(origine, headers={"Authorization": "Bearer token-sintetico", "Api-Key": "chiave-sintetica"})
                with self.subTest(origine=origine, destinazione=destinazione), \
                        patch.object(urllib.request, "build_opener", lambda *h: vero(*h, urllib.request.ProxyHandler({}), Trasporto())):
                    if permessa:
                        with apri(req) as risposta:
                            self.assertEqual(risposta.read(), b"ok")
                    else:
                        with self.assertRaises(rete_sicura.DestinazioneNonConsentita):
                            apri(req)
                    attese = [(origine, "Bearer token-sintetico")]
                    if permessa:
                        attese.append((consentita, "Bearer token-sintetico"))
                    self.assertEqual(richieste, attese)

    def test_download_valida_ogni_redirect_senza_credenziali(self):
        import io
        import urllib.request
        from email.message import Message
        from urllib.response import addinfourl
        from core import rete_sicura

        origine = "https://www.opensubtitles.com/download/test"
        consentita = "https://static.opensubtitles.com/file.srt"
        for destinazione, permessa in ((consentita, True), ("https://example.invalid/x", False),
                ("http://www.opensubtitles.com/x", False), ("https://127.0.0.1/x", False),
                ("https://utente@www.opensubtitles.com/x", False), ("https://www.opensubtitles.com:444/x", False)):
            richieste = []
            class Trasporto(urllib.request.HTTPHandler, urllib.request.HTTPSHandler):
                def https_open(self, req):
                    richieste.append((req.full_url, {k.lower() for k, v in req.header_items()}))
                    headers = Message()
                    if req.full_url == origine:
                        headers["Location"] = destinazione
                        risposta = addinfourl(io.BytesIO(b""), headers, req.full_url, 302)
                        risposta.msg = "Found"
                    else:
                        risposta = addinfourl(io.BytesIO(b"ok"), headers, req.full_url, 200)
                        risposta.msg = "OK"
                    return risposta
                http_open = https_open

            vero = urllib.request.build_opener
            with self.subTest(destinazione=destinazione), \
                    patch.object(urllib.request, "build_opener", lambda *h: vero(*h, urllib.request.ProxyHandler({}), Trasporto())):
                if permessa:
                    with sottotitoli._apri_download(origine) as risposta:
                        self.assertEqual(risposta.read(), b"ok")
                else:
                    with self.assertRaises(rete_sicura.DestinazioneNonConsentita):
                        sottotitoli._apri_download(origine)
                self.assertEqual([url for url, _ in richieste], [origine, consentita] if permessa else [origine])
                for _, intestazioni in richieste:
                    self.assertFalse(intestazioni & {"authorization", "api-key", "cookie"})

    def test_download_rifiuta_host_iniziale_prima_di_aprire(self):
        import urllib.request
        from core import rete_sicura
        with patch.object(urllib.request, "build_opener") as rete:
            for url in ("https://example.invalid/", "https://opensubtitles.com.evil.invalid/",
                        "http://www.opensubtitles.com/", "https://127.0.0.1/"):
                with self.assertRaises(rete_sicura.DestinazioneNonConsentita):
                    sottotitoli._apri_download(url)
            rete.assert_not_called()

    def test_api_rifiuta_destinazione_iniziale_prima_di_aprire(self):
        import urllib.request
        from core import rete_sicura, tmdb

        with patch.object(urllib.request, "build_opener") as rete:
            for apri, url in ((tmdb._apri_api, "https://example.invalid/"),
                    (sottotitoli._apri_api, "https://api.opensubtitles.com.evil.invalid/"),
                    (sottotitoli._apri_api, "http://api.opensubtitles.com/")):
                with self.assertRaises(rete_sicura.DestinazioneNonConsentita):
                    apri(urllib.request.Request(url))
            rete.assert_not_called()

    def test_login_sottotitoli_valida_base_prima_di_cambiare_sessione(self):
        from core import rete_sicura

        for base in ("example.invalid", "api.opensubtitles.com.evil.invalid",
                     "http://api.opensubtitles.com", "api.opensubtitles.com:444",
                     "user@api.opensubtitles.com", "api.opensubtitles.com/percorso",
                     "api.opensubtitles.com?token=segreto", 42, False):
            with self.subTest(base=base), patch.dict(sottotitoli._token, {"valore": "vecchio", "base": sottotitoli.API}), \
                    patch.object(sottotitoli, "_chiama", return_value={"token": "nuovo", "base_url": base}), \
                    patch.object(sottotitoli, "_password", return_value=""), patch.object(sottotitoli.impostazioni, "carica", return_value={}):
                with self.assertRaises(rete_sicura.DestinazioneNonConsentita):
                    sottotitoli.accedi(forza=True)
                self.assertEqual(sottotitoli._token, {"valore": "vecchio", "base": sottotitoli.API})
        with patch.dict(sottotitoli._token, {"valore": None, "base": sottotitoli.API}), \
                patch.object(sottotitoli, "_chiama", return_value={"token": "nuovo", "base_url": "vip-api.opensubtitles.com"}), \
                patch.object(sottotitoli, "_password", return_value=""), patch.object(sottotitoli.impostazioni, "carica", return_value={}):
            self.assertEqual(sottotitoli.accedi(), "nuovo")
            self.assertEqual(sottotitoli._token["base"], "https://vip-api.opensubtitles.com/api/v1")

    def test_errore_api_non_rivela_risposta_del_server(self):
        import io
        import urllib.error

        err = urllib.error.HTTPError(sottotitoli.API, 500, "Errore", {}, io.BytesIO(b"password=segreto-sintetico"))
        with patch.object(sottotitoli, "_apri_api", side_effect=err), \
                patch.object(sottotitoli, "_intestazioni", return_value={}):
            with self.assertRaisesRegex(RuntimeError, "^OpenSubtitles ha risposto 500$"):
                sottotitoli._chiama("GET", "/x")


class FileAccantoAiVideo(unittest.TestCase):
    def setUp(self):
        c = tempfile.TemporaryDirectory()
        self.addCleanup(c.cleanup)
        self.casa = Path(c.name)

    def scarica(self, dati):
        class Risposta:
            def read(self, n=-1): return dati[:n] if n >= 0 else dati
            def __enter__(self): return self
            def __exit__(self, *a): return False
        with patch.object(sottotitoli, "accedi", lambda **k: "t"), patch.dict(sottotitoli._token, {"base": "b"}), \
                patch.object(sottotitoli, "_chiama", lambda *a, **k: {"link": "https://www.opensubtitles.com/download/test"}), patch.object(sottotitoli, "_apri_download", lambda *a, **k: Risposta()):
            return sottotitoli.scarica(str(self.casa / "Film.mkv"), 1)

    def test_sottotitolo(self):
        mio = self.casa / "Film.it.srt"
        mio.write_text("il mio", encoding="utf-8")
        for cattivo in (b"<html>errore</html>", b"1\n00:00:01,000 --> 00:00:02,000\n" + b"x" * (5 * 1024 * 1024)):
            with self.assertRaises(RuntimeError):
                self.scarica(cattivo)
        self.assertEqual(mio.read_text(encoding="utf-8"), "il mio")
        self.scarica(b"1\n00:00:01,000 --> 00:00:02,000\nCiao\n")
        self.assertIn("Ciao", mio.read_text(encoding="utf-8"))
        self.assertEqual((self.casa / "Film.it.srt.bak").read_text(encoding="utf-8"), "il mio")
        sincronia_sub.scrivi_srt(str(mio), [[1, 2, "Dopo"]])
        self.assertEqual((mio.read_text(encoding="utf-8").splitlines()[2], sorted(p.name for p in self.casa.iterdir())), ("Dopo", ["Film.it.srt", "Film.it.srt.bak"]))

    def test_sottotitolo_formati_identita_percorso_e_handle_distinti(self):
        from core import file_sottotitoli
        mio = self.casa / "Film.it.srt"
        mio.write_text("originale", encoding="utf-8")
        firma = file_sottotitoli._firma_percorso
        def diversa(percorso):
            volume, indice, *resto = firma(percorso)
            return volume + 1, indice + (1 << 64), *resto
        with patch.object(file_sottotitoli, "_firma_percorso", side_effect=diversa):
            attesa = file_sottotitoli.identita(mio)
            self.assertNotEqual(attesa[0][:2], attesa[1][:2])
            file_sottotitoli.pubblica(mio, ("nuovo",), attesa, backup=True)
            self.assertEqual(mio.read_text(encoding="utf-8"), "nuovo")
            self.assertEqual((self.casa / "Film.it.srt.bak").read_text(encoding="utf-8"), "originale")
            with self.assertRaises(OSError):
                file_sottotitoli.pubblica(mio, ("obsoleto",), attesa, backup=True)
        self.assertEqual(sorted(p.name for p in self.casa.iterdir()), ["Film.it.srt", "Film.it.srt.bak"])

    def test_sottotitolo_rifiuta_scrittura_obsoleta_e_preserva_backup(self):
        from core import file_sottotitoli
        mio = self.casa / "Film.it.srt"
        mio.write_text("originale", encoding="utf-8")
        attesa = file_sottotitoli.identita(mio)
        file_sottotitoli.pubblica(mio, ("primo aggiornamento",), attesa, backup=True)
        with self.assertRaises(OSError):
            file_sottotitoli.pubblica(mio, ("obsoleto",), attesa, backup=True)
        self.assertEqual(mio.read_text(encoding="utf-8"), "primo aggiornamento")
        self.assertEqual((self.casa / "Film.it.srt.bak").read_text(encoding="utf-8"), "originale")
        file_sottotitoli.pubblica(mio, ("secondo",), file_sottotitoli.identita(mio), backup=True)
        self.assertEqual((self.casa / "Film.it.srt.bak").read_text(encoding="utf-8"), "originale")
        self.assertEqual(sorted(p.name for p in self.casa.iterdir()), ["Film.it.srt", "Film.it.srt.bak"])

    def test_sottotitolo_arrivato_durante_download_non_sovrascritto(self):
        from core import file_sottotitoli
        mio = self.casa / "Film.it.srt"
        self.assertIsNone(file_sottotitoli.identita(mio))
        file_sottotitoli.pubblica(mio, ("arrivato",), None, backup=True)
        with self.assertRaises(OSError):
            file_sottotitoli.pubblica(mio, ("obsoleto",), None, backup=True)
        self.assertEqual(mio.read_text(encoding="utf-8"), "arrivato")
        self.assertEqual(list(self.casa.iterdir()), [mio])

    def test_sottotitolo_errore_disco_non_tocca_originale(self):
        from core import file_sottotitoli
        mio = self.casa / "Film.it.srt"
        mio.write_text("originale", encoding="utf-8")
        for effetti in ([OSError("disco pieno")], [None, OSError("backup fallito")]):
            with patch.object(file_sottotitoli.os, "fsync", side_effect=effetti):
                with self.assertRaises(OSError):
                    file_sottotitoli.pubblica(mio, ("nuovo",), file_sottotitoli.identita(mio), backup=True)
            self.assertEqual(mio.read_text(encoding="utf-8"), "originale")
            self.assertEqual(list(self.casa.iterdir()), [mio])

    def test_riallineamento_non_tocca_sottotitolo_cambiato_durante_analisi(self):
        mio = self.casa / "Film.it.srt"
        mio.write_text("originale", encoding="utf-8")
        nuovo = "1\n00:00:01,000 --> 00:00:02,000\nNuovo\n"
        def calcola(*a, **k):
            mio.write_text(nuovo, encoding="utf-8")
            return {"spostamento": 1.0, "rapporto": 1.0, "sicuro": True}
        with patch.object(sincronia_sub, "calcola", side_effect=calcola):
            with self.assertRaises(OSError):
                sincronia_sub.sincronizza("video", str(mio), "ffmpeg")
        self.assertEqual(mio.read_text(encoding="utf-8"), nuovo)
        self.assertEqual(list(self.casa.iterdir()), [mio])

    def test_audio_convertito(self):
        intero = {"audio": [1, 2], "durata": 100.0}
        for dopo, buona in (({"audio": [1, 2], "durata": 99.95}, True), ({"audio": [1], "durata": 100.0}, False), ({"audio": [1, 2], "durata": 60.0}, False), ({"audio": [1, 2], "durata": None}, False)):
            with patch.object(controllo_file, "leggi", lambda p, dopo=dopo: dopo):
                self.assertEqual(controllo_file._copia_non_buona(intero, "x") == "", buona, dopo)
        with patch.object(controllo_file, "leggi", side_effect=RuntimeError("rotto")):
            self.assertTrue(controllo_file._copia_non_buona(intero, "x"))

    def test_annulla_riordino_resta_nella_libreria(self):
        libreria = self.casa / "libreria"
        libreria.mkdir()
        fuori = self.casa / "fuori.txt"
        fuori.write_text("mio")
        (libreria / "b.mkv").write_text("b")
        (libreria / ".devicedesk_rinomina.json").write_text(json.dumps([["rubato.txt", "../fuori.txt"], ["../uscito.mkv", "b.mkv"]]))
        catalogo.annulla_riordino(str(libreria), log=lambda *a: None)
        self.assertEqual((fuori.exists(), (self.casa / "uscito.mkv").exists(), (libreria / "b.mkv").exists()), (True, False, True))


class Rete(unittest.TestCase):
    def test_richieste_enormi(self):
        import http.client
        from types import SimpleNamespace
        from core import ui_web
        s = ui_web.Server(SimpleNamespace(after=lambda *a: None)).avvia()
        self.addCleanup(lambda: (s.httpd.shutdown(), s.httpd.server_close()))
        for percorso, lunghezza in (("/api/accedi", "2001"), ("/api/fai", str(ui_web.CORPO_MASSIMO + 1)), ("/api/fai", "-1"), ("/api/fai", "x")):
            c = http.client.HTTPConnection("127.0.0.1", s.porta, timeout=5)
            c.putrequest("POST", f"{percorso}?t={s.chiave}")
            c.putheader("Content-Length", lunghezza)
            c.endheaders()
            self.assertEqual(c.getresponse().status, 413, (percorso, lunghezza))   # answered without waiting for the body
            c.close()
        c = http.client.HTTPConnection("127.0.0.1", s.porta, timeout=5)
        c.request("GET", f"/img?u=file:///etc/hostname&t={s.chiave}")
        self.assertEqual(c.getresponse().status, 404)


if __name__ == "__main__":
    unittest.main()
