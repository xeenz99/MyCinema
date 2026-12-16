"""Prove grafiche locali con Playwright e Chromium, senza rete o dati personali.

Uso: python prove/verifica_grafica.py CARTELLA_RISULTATI [PERCORSO_BROWSER]
"""
import sys
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

WEB = Path(__file__).resolve().parents[1] / "ui_web"


def rispondi(route):
    # Nessuna richiesta arriva al PC dell'utente o su Internet.
    percorso = urlparse(route.request.url).path
    if percorso in ("/", "/app.js", "/app.css", "/pagine.js", "/logo.png"):
        route.fulfill(path=WEB / (percorso[1:] or "index.html"))
    else:
        route.fulfill(json={"pronta": False, "messaggio": "Prova grafica"})


def verifica_player(pagina, uscita, nome):
    pagina.evaluate("""async () => {
        await apriPlayer({film:"prova"}, "Sakamoto Days · S01E08 · Un titolo molto lungo", 0, true);
        document.getElementById("player-web").classList.remove("in-caricamento");
    }""")
    pagina.wait_for_timeout(350)
    chiudi = pagina.locator(".player-chiudi")
    riduci = pagina.locator(".player-riduci")
    a, b = riduci.bounding_box(), chiudi.bounding_box()
    pagina.screenshot(path=uscita / f"player-{nome}.png")
    pagina.screenshot(path=uscita / f"barra-{nome}.png",
                      clip={"x": 0, "y": 0, "width": pagina.viewport_size["width"], "height": 80})
    print(nome, a, b)
    assert pagina.locator(".player-titolo").evaluate("""(el) => {
        const stile = getComputedStyle(el);
        const limite = el.getBoundingClientRect().right - parseFloat(stile.paddingRight);
        return limite <= document.querySelector(".player-riduci").getBoundingClientRect().left;
    }""")
    assert a["y"] == b["y"] and a["height"] == b["height"] == a["width"] == b["width"] >= 44
    assert a["x"] + a["width"] + 6 <= b["x"]
    assert b["x"] + b["width"] <= pagina.viewport_size["width"] - 6
    tocca = "tap" if nome != "pc" else "click"
    getattr(riduci, tocca)()
    pagina.locator("#player-web.mini").wait_for(state="visible")
    getattr(pagina.locator(".player-video"), tocca)()
    pagina.locator("#player-web:not(.mini)").wait_for(state="visible")
    getattr(chiudi, tocca)()
    pagina.locator("#player-web").wait_for(state="detached")
    pagina.evaluate("apriPlayer({film:'prova'}, 'Prova', 0, true)")
    getattr(chiudi, tocca)()
    pagina.locator("#player-web").wait_for(state="detached")


def verifica_locandine(pagina, uscita, nome):
    pagina.evaluate("""() => {
        const serie = {tipo:'serie', id:'dexter', titolo:'Dexter', voto:8.6, episodi:12, totale:96,
          per_stagione:Array.from({length:8},(_,i)=>({n:i+1,visti:0,totale:12,hai:i?0:12})),
          mancanti:84, disponibili_da_vedere:12, visti:0};
        const anime = {tipo:'anime', id:'sakamoto', titolo:'Sakamoto Days', voto:8.1,
          episodi:22, totale:22, visti:9, per_stagione:[{n:1, totale:22, hai:22, visti:9}]};
        const libri = [serie, anime,
          {...anime, id:'completa',visti:22,per_stagione:[{n:1,totale:22,hai:22,visti:22}]},
          {...anime, id:'assente',episodi:0, ex:true},
          {...anime, id:'finita',episodi:0, ex:true,visti:22},
          {id:'film',tipo:'film', titolo:'Un film', anno:2025, percentuale:35, voto:7.8}];
        document.body.innerHTML = '<main class="pagina-elenco" style="padding:16px"><div class="griglia">' +
          libri.map(t=>cardTitolo(t)).join('') + '</div></main>';
    }""")
    pagina.mouse.move(1, 1)
    pagina.wait_for_timeout(750)
    prima = pagina.locator(".card").first
    badge = prima.locator(".episodi-mancanti")
    assert badge.inner_text() == "84 mancanti"
    assert prima.locator(".pronti-pc").inner_text() == "12 da vedere sul PC"
    imm = prima.locator(".imm").bounding_box()
    assert badge.bounding_box()["y"] >= imm["y"] + imm["height"]
    stati = pagina.locator(".stato-visione").all_text_contents()
    for testo, atteso in zip(stati, ["Non iniziato", "In visione", "Completato", "In visione",
                                    "Completato", "In visione"], strict=True):
        assert atteso in testo, (testo, atteso)
    assert pagina.locator(".stato-pc.assente").count() == 2
    assert pagina.locator(".stato-pc.parziale").count() == 1
    assert pagina.locator(".card-ex .sopra-play").count() == 0
    assert pagina.locator(".card").evaluate_all("""schede => schede.every(s => {
        const elementi = [...s.querySelectorAll(".voto-angolo, .avanz, .stato-visione, .titolo, .sotto, .stato-pc, .episodi-mancanti, .pronti-pc")];
        const limiti = elementi.map(el => el.getBoundingClientRect());
        const scheda = s.getBoundingClientRect();
        return limiti.every((r,i) => r.left >= scheda.left - 1 && r.right <= scheda.right + 1 &&
          limiti.slice(i+1).every(b => b.top >= r.bottom - 0.1 || b.bottom <= r.top + 0.1 ||
            b.left >= r.right || b.right <= r.left));
    })""")
    pagina.locator(".griglia").screenshot(path=uscita / f"locandine-{nome}.png")


def main():
    uscita = Path(sys.argv[1])
    uscita.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=sys.argv[2] if len(sys.argv) > 2 else None)
        for nome, larghezza, altezza in [("pc", 1366, 768), ("telefono", 390, 844),
                                         ("orizzontale", 844, 390), ("compatto", 320, 640)]:
            pagina = browser.new_page(viewport={"width": larghezza, "height": altezza},
                                      has_touch=nome != "pc", is_mobile=nome != "pc", service_workers="block")
            pagina.set_default_timeout(3500)
            pagina.route("**/*", rispondi)
            pagina.goto("http://mycinema.test/")
            pagina.wait_for_timeout(300)
            verifica_player(pagina, uscita, nome)
            verifica_locandine(pagina, uscita, nome)
            pagina.close()
        browser.close()


if __name__ == "__main__":
    main()
