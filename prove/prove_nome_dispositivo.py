"""Elenco «Telefoni collegati»: accessi dallo stesso telefono con app diverse devono distinguersi."""
import unittest

from core.ui_web import descrivi_dispositivo

APP = ("Mozilla/5.0 (Linux; Android 14; SM-S928B Build/UP1A.231005.007; wv) AppleWebKit/537.36 (KHTML, like Gecko) "
       "Version/4.0 Chrome/131.0.6778.39 Mobile Safari/537.36 MyCinemaAndroid/1.8.0-beta.6")
CHROME = ("Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 "
          "Mobile Safari/537.36")
SAMSUNG = ("Mozilla/5.0 (Linux; Android 14; SM-S928B) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/27.0 "
           "Chrome/125.0.0.0 Mobile Safari/537.36")
IPHONE = ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
          "Version/18.1 Mobile/15E148 Safari/604.1")


class ProveNomeDispositivo(unittest.TestCase):
    def test_app_e_browser_dello_stesso_telefono_sono_diversi(self):
        nomi = {descrivi_dispositivo(APP), descrivi_dispositivo(CHROME), descrivi_dispositivo(SAMSUNG),
                descrivi_dispositivo(CHROME, "schermata")}
        self.assertEqual(len(nomi), 4)

    def test_app_mycinema(self):
        self.assertEqual(descrivi_dispositivo(APP), "App CineFresh · Android 14 · Galaxy S24 Ultra")

    def test_vecchie_sessioni_tagliate_a_80_caratteri(self):
        self.assertTrue(descrivi_dispositivo(APP[:80]).startswith("App CineFresh"))
        self.assertTrue(descrivi_dispositivo(CHROME[:80]).startswith("Chrome"))

    def test_chrome_non_mostra_la_versione_finta(self):
        self.assertEqual(descrivi_dispositivo(CHROME), "Chrome · Android")

    def test_samsung_internet_e_iphone(self):
        self.assertEqual(descrivi_dispositivo(SAMSUNG), "Samsung Internet · Android 14 · Galaxy S24 Ultra")
        self.assertEqual(descrivi_dispositivo(IPHONE), "Safari · iPhone")

    def test_icona_sulla_home(self):
        self.assertEqual(descrivi_dispositivo(CHROME, "schermata"), "Icona sulla Home (Chrome) · Android")

    def test_vuoto(self):
        self.assertEqual(descrivi_dispositivo(""), "Dispositivo")
        self.assertEqual(descrivi_dispositivo(None), "Dispositivo")


if __name__ == "__main__":
    unittest.main()
