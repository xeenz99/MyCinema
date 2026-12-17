"""Prova il flusso di identificazione TMDB nel browser con dati isolati.

Uso: python prove/verifica_identificazione_grafica.py CARTELLA_SCREENSHOT [PERCORSO_BROWSER]
"""

import json
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import sync_playwright

WEB = Path(__file__).resolve().parents[1] / "ui_web"
PRIMA = "Attack on Titan: Junior High"
DOPO = "Attack on Titan"
PERCORSI = ["Anime/Junior High/Stagione 01/Junior High - S01E01.mkv",
            "Anime/Attack on Titan/Stagione 01/Attack on Titan - S01E01.mkv"]


def verifica_scheda(pagina, uscita, lingua, larghezza, tipo):
    cercati, conferme = [], []
    catalogo = json.loads((WEB / "traduzioni" / f"{lingua}.json").read_text(encoding="utf-8"))
    categoria = "film" if tipo == "film" else "serie"

    def rispondi(route):
        url = urlparse(route.request.url)
        q = parse_qs(url.query)
        if url.path == "/traduzioni/attiva.json":
            route.fulfill(json={**catalogo, "__lingua__": lingua})
        elif url.path in ("/", "/app.js", "/pagine.js", "/app.css", "/logo.png"):
            route.fulfill(path=WEB / (url.path[1:] or "index.html"))
        elif url.path in ("/api/film", "/api/serie"):
            route.fulfill(json={"id": "prova", "titolo": DOPO if conferme else PRIMA,
                                "tipo": tipo, "stagioni": [], "saga": None})
        elif q.get("nome") == ["identificazione_anteprima"]:
            route.fulfill(json={"dettaglio": {"titolo": DOPO, "originale": "Shingeki no Kyojin",
                                             "anno": "2013", "trama": "Metadati di prova",
                                             "stagioni": [{"n": 1, "episodi": 25}]},
                                "firma": "firma-prova", "spostamenti": [PERCORSI]})
        elif q.get("nome") == ["identificazione"]:
            cercati.append(q)
            route.fulfill(json={"ricerca": DOPO, "risultati": [{"id": 10, "titolo": PRIMA, "anno": "2015"},
                                                              {"id": 11, "titolo": DOPO, "anno": "2013"}]})
        elif url.path == "/api/fai":
            conferme.append(route.request.post_data_json)
            route.fulfill(json={"ok": True})
        else:
            route.fulfill(json={})

    pagina.route("**/*", rispondi)
    pagina.goto(f"http://mycinema.test/?t=prova#/{categoria}/prova")
    pagina.locator("#b-identificazione").click()
    dialogo = pagina.locator(".modale-scatola")
    risultati = pagina.locator("#identificazione-risultati button")
    risultati.nth(1).wait_for()
    assert pagina.locator("#identificazione-testo").input_value() == DOPO
    pagina.locator("#identificazione-anno").fill("2013")
    pagina.locator("#identificazione-ricerca button").click()
    risultati.nth(1).wait_for()
    assert cercati[-1]["anno"] == ["2013"]
    assert dialogo.evaluate("(e) => e.getBoundingClientRect().right <= innerWidth")
    dialogo.screenshot(path=uscita / f"identificazione-{lingua}-{larghezza}-{tipo}.png")
    risultati.nth(1).click()
    pagina.locator(".identificazione-spostamenti").wait_for()
    assert not conferme
    assert pagina.locator("#identificazione-ricerca").is_hidden()
    assert pagina.locator("#identificazione-risultati").is_hidden()
    assert pagina.locator("del").inner_text() == PERCORSI[0]
    assert pagina.locator("ins").inner_text() == PERCORSI[1]
    assert dialogo.evaluate("(e) => e.scrollWidth <= e.clientWidth")
    dialogo.screenshot(path=uscita / f"anteprima-{lingua}-{larghezza}-{tipo}.png")
    pagina.locator("#identificazione-rinomina").click()
    pagina.locator("#modale").wait_for(state="hidden")
    assert conferme == [{"azione": "correggi_identificazione", "tipo": categoria, "id": "prova", "tmdb": 11,
                         "firma": "firma-prova", "conferma_rinomina": True}]
    pagina.locator("h1").get_by_text(DOPO, exact=True).wait_for()


def verifica(uscita, eseguibile):
    uscita.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=eseguibile)
        for lingua in ("it", "en"):
            for larghezza, altezza in ((1366, 768), (390, 844), (412, 915)):
                for tipo in ("film", "serie", "anime"):
                    pagina = browser.new_page(viewport={"width": larghezza, "height": altezza}, service_workers="block")
                    verifica_scheda(pagina, uscita, lingua, larghezza, tipo)
                    pagina.close()
                print(f"{lingua} · {larghezza} px · film, serie TV e anime OK")
        browser.close()


if __name__ == "__main__":
    verifica(Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else None)
