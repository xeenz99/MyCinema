"""Prove isolate per il tema Jellyfin MyCinema: server simulato, nessuna rete reale."""
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import tema_jellyfin  # noqa: E402


class TemaJellyfin(unittest.TestCase):
    def setUp(self):
        self.branding = {"CustomCss": "", "LoginDisclaimer": "Disclaimer utente",
                         "SplashscreenEnabled": True, "Other": "keep"}
        self.impostazioni = {}

    def fake_branding(self):
        return dict(self.branding), "token-admin"

    def fake_write(self, branding, token):
        self.branding = dict(branding)

    def fake_server(self):
        return {"StartupWizardCompleted": True}

    def run_tema(self, nome):
        with patch.object(tema_jellyfin, "_branding", side_effect=self.fake_branding), \
             patch.object(tema_jellyfin, "_scrivi", side_effect=self.fake_write), \
             patch.object(tema_jellyfin, "_css_tema", wraps=tema_jellyfin._css_tema), \
             patch.object(tema_jellyfin.impostazioni, "carica", side_effect=lambda: dict(self.impostazioni)), \
             patch.object(tema_jellyfin.impostazioni, "salva", side_effect=lambda x: self.impostazioni.update(x)):
            return getattr(tema_jellyfin, nome)()

    def test_applica_su_css_vuoto_e_preserva_campi(self):
        r = self.run_tema("applica")
        self.assertTrue(r["attivo"])
        self.assertIn(tema_jellyfin.INIZIO, self.branding["CustomCss"])
        self.assertIn(tema_jellyfin.FINE, self.branding["CustomCss"])
        self.assertEqual(self.branding["LoginDisclaimer"], "Disclaimer utente")
        self.assertIs(self.branding["SplashscreenEnabled"], True)
        self.assertEqual(self.impostazioni["jellyfin_css_originale"], "")

    def test_css_utente_intatto_e_doppia_applicazione(self):
        self.branding["CustomCss"] = "/* mio css */\nbody { color: red; }"
        self.run_tema("applica")
        una = self.branding["CustomCss"]
        self.run_tema("applica")
        self.assertEqual(self.branding["CustomCss"], una)
        self.assertTrue(una.startswith("/* mio css */\nbody { color: red; }"))

    def test_togli_ripristina_css_utente_esattamente(self):
        originale = "/* utente */\nbody { color: blue; }"
        self.branding["CustomCss"] = originale
        self.run_tema("applica")
        self.run_tema("togli")
        self.assertEqual(self.branding["CustomCss"], originale)

    def test_togli_conserva_spazi_e_righe_vuote(self):
        for originale in ("body{}\n\n   ", "  \n/* x */", "a{b:c}"):
            self.branding["CustomCss"] = originale
            self.run_tema("applica")
            self.run_tema("togli")
            self.assertEqual(self.branding["CustomCss"], originale, repr(originale))

    def test_css_vuoto_torna_vuoto(self):
        self.run_tema("applica")
        self.run_tema("togli")
        self.assertEqual(self.branding["CustomCss"], "")

    def test_server_spento_e_401_messaggi_chiari(self):
        with patch.object(tema_jellyfin.streaming, "in_esecuzione", return_value=None):
            r = tema_jellyfin.applica()
        self.assertIn("Jellyfin", r["errore"])
        with patch.object(tema_jellyfin.streaming, "in_esecuzione", return_value={"StartupWizardCompleted": True}), \
             patch.object(tema_jellyfin.streaming, "token_attivo", return_value="token"), \
             patch.object(tema_jellyfin.streaming, "_richiesta", side_effect=RuntimeError("Jellyfin ha risposto 401")):
            r = tema_jellyfin.applica()
        self.assertIn("amministratore", r["errore"])

    def test_css_senza_risorse_pesanti(self):
        css = tema_jellyfin._css_tema().lower()
        for vietato in ("backdrop-filter", "@import", "url(http", "@font-face"):
            self.assertNotIn(vietato, css)
        self.assertNotRegex(css, r"animation\s*:[^;]*infinite")
        # non deve coprire le immagini di sfondo dei titoli né rendere illeggibile la barra di avanzamento
        self.assertNotIn(".backgroundcontainer", css)
        self.assertNotRegex(css, r"\.itempage[^{]*\{[^}]*background")
        self.assertNotRegex(css, r"\.itemprogressbar\s*\{[^}]*var\(--mycinema-orange\)")

    def test_interruttore_collegato_nella_pagina_impostazioni(self):
        # Prima il collegamento stava in paginaSenzaCartella(): l'interruttore non faceva nulla.
        radice = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(radice, "ui_web", "pagine.js"), encoding="utf-8") as f:
            js = f.read()
        inizio = js.index("P.impostazioni =")
        blocco = js[inizio:js.index("// ================================================================== profili", inizio)]
        self.assertIn('$$("[data-tema-jellyfin]")', blocco)
        self.assertIn('fai("tema_jellyfin"', blocco)
        senza = js[js.index("function paginaSenzaCartella"):js.index("function paginaSenzaCartella") + 1500]
        self.assertNotIn("data-tema-jellyfin", senza)

    def test_azione_non_esposta_dal_telefono(self):
        from core.ui_web_pagine import Pagine
        self.assertNotIn("tema_jellyfin", Pagine.DAL_TELEFONO)


if __name__ == "__main__":
    unittest.main()
