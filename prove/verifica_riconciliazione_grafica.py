"""Verifica in Edge/Chromium la pagina Anime con i dati prodotti dalla regressione.

Uso: python prove/verifica_riconciliazione_grafica.py CARTELLA_SCREENSHOT [PERCORSO_BROWSER]
"""

import json
import sys
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

RADICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RADICE))

from prove.prove_riconciliazione_serie import ProveRiconciliazione, TITOLO, scheda  # noqa: E402

WEB = RADICE / "ui_web"


def dati_di_prova():
    caso = ProveRiconciliazione()
    try:
        caso.setUp()
        serie = caso.scansiona(lambda *_: scheda())
        attivita = {"tipo": "episodio", "percorso": caso.primo[3], "stagione": 1, "episodio": 3,
                    "percentuale": 42, "posizione_s": 720}
        dati = caso._dati(serie, [attivita])
        return dati.home(), json.loads(json.dumps(dati.serie(dati._id_serie(serie[0])), default=str))
    finally:
        caso.doCleanups()


def verifica(pagina, uscita, lingua, larghezza, home, dettaglio):
    catalogo = json.loads((WEB / "traduzioni" / f"{lingua}.json").read_text(encoding="utf-8"))

    def rispondi(route):
        percorso = urlparse(route.request.url).path
        if percorso == "/traduzioni/attiva.json":
            route.fulfill(json={**catalogo, "__lingua__": lingua})
        elif percorso in ("/", "/app.js", "/pagine.js", "/app.css", "/logo.png"):
            route.fulfill(path=WEB / (percorso[1:] or "index.html"))
        elif percorso == "/api/home":
            route.fulfill(json=home)
        elif percorso == "/api/serie":
            route.fulfill(json=dettaglio)
        else:
            route.fulfill(json={})

    pagina.route("**/*", rispondi)
    pagina.goto("http://mycinema.test/?t=prova#/elenco/anime")
    card = pagina.locator(".pagina-elenco .griglia .card")
    card.first.wait_for()
    assert card.count() == 1
    assert TITOLO in card.inner_text()
    assert card.locator(".episodi-mancanti,.stato-pc.parziale").count() == 0
    assert ("In visione" if lingua == "it" else "In progress") in card.inner_text()
    pagina.screenshot(path=uscita / f"anime-{lingua}-{larghezza}.png", animations="disabled")
    card.locator(".titolo").click()
    pagina.locator(".scheda-info h1").wait_for()
    contatore = pagina.locator(".ps-dati").first.inner_text()
    atteso = "2 di 25 visti · 25 sul PC" if lingua == "it" else "2 of 25 watched · 25 on PC"
    assert contatore == atteso, contatore
    assert "S01E03" in pagina.locator(".scheda-info button[data-guarda]").inner_text()
    progresso = pagina.locator(".riprendi-punto [role=progressbar]")
    progresso.wait_for()
    assert progresso.get_attribute("aria-valuenow") == "42"
    pagina.screenshot(path=uscita / f"serie-{lingua}-{larghezza}.png", animations="disabled")


def main():
    uscita = Path(sys.argv[1])
    uscita.mkdir(parents=True, exist_ok=True)
    eseguibile = sys.argv[2] if len(sys.argv) > 2 else None
    home, dettaglio = dati_di_prova()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=eseguibile)
        for lingua in ("it", "en"):
            for larghezza, altezza in ((1366, 768), (390, 844), (412, 915)):
                pagina = browser.new_page(viewport={"width": larghezza, "height": altezza}, service_workers="block")
                verifica(pagina, uscita, lingua, larghezza, home, dettaglio)
                pagina.close()
                print(f"{lingua} · {larghezza} px · scheda unica e ripresa S01E03")
        browser.close()


if __name__ == "__main__":
    main()
