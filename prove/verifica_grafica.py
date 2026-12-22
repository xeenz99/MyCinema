"""Prove grafiche locali con Playwright e Chromium, senza rete o dati personali.

Uso: python prove/verifica_grafica.py CARTELLA_RISULTATI [PERCORSO_BROWSER]
"""
import io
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
        const vista = {...anime, visti:22, per_stagione:[{n:1,totale:22,hai:22,visti:22}]};
        const libri = [serie, anime,
          {...anime, id:'completa',visti:22,per_stagione:[{n:1,totale:22,hai:22,visti:22}]},
          {...anime, id:'assente',episodi:0, ex:true},
          {...anime, id:'finita',episodi:0, ex:true,visti:22},
          {id:'film',tipo:'film', titolo:'Un film', anno:2025, percentuale:35, voto:7.8},
          {...vista, id:'pari', produzione:'in_corso'}, {...vista, id:'ferma', produzione:'attesa'},
          {...vista, id:'conclusa', produzione:'conclusa'}];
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
    # catalogue not loaded here: the last labels are the built-in fallbacks
    stati = pagina.locator(".stato-visione").all_text_contents()
    for testo, atteso in zip(stati, ["Non iniziato", "In visione", "Completato", "In visione",
                                    "Completato", "In visione", "Caught up", "Caught up", "Completato"], strict=True):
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


def verifica_sfondo_schede(pagina, uscita, nome):
    import json
    from PIL import Image

    # Metadati su più righe e sfondo contrastante per evidenziare qualsiasi taglio.
    for lingua in ("it", "en"):
        catalogo = json.loads((WEB / "traduzioni" / f"{lingua}.json").read_text(encoding="utf-8"))
        for tipo in ("film", "serie", "anime"):
            pagina.evaluate("""([lingua, tipo, catalogo]) => {
                CATALOGO_WEB = catalogo;
                LINGUA_WEB = lingua;
                document.documentElement.lang = lingua;
                const generi = lingua === "it"
                    ? ["Fantascienza e fantasy", "Azione e avventura", "Dramma"]
                    : ["Science Fiction & Fantasy", "Action & Adventure", "Drama"];
                const t = {tipo, titolo: "Titolo di prova con un nome molto lungo",
                           voto: 8.6, anno: "2026", stagioni: 2, rete: "MyCinema",
                           generi: generi};
                const trama = lingua === "it"
                    ? "Una descrizione lunga della storia, da usare come prova della testata su diversi schermi. "
                    : "A long description of the story, used to test the detail header on a range of screen widths. ";
                // Season tiles live below the header: any tall content must not stretch the backdrop fade.
                const riempitivo = tipo === "film" ? "" : '<div style="height:420px"></div>';
                const contenuto = document.querySelector("#contenuto");
                contenuto.innerHTML = `<div class="pagina"><div class="scheda-sfondo">
                    <div class="img ${tipo === "anime" ? "locandina" : ""}"
                         style="background-image:linear-gradient(125deg,#d87641,#551f79)"></div>
                    <div class="scheda-testa">
                      <div class="scheda-poster"></div>
                      <div class="scheda-info">
                        <a class="b b-vetro b-piccolo" style="margin-bottom:18px">${tr("web.back", "Indietro")}</a>
                        <div class="tipo">${tipo}</div>
                        <h1>${t.titolo}</h1>${metaTitolo(t)}
                        <p class="trama">${trama.repeat(14)}</p>${riempitivo}
                      </div>
                    </div></div><div style="height:300px"></div></div>`;
                contenuto.scrollTo({top: 0, behavior: 'instant'});
            }""", [lingua, tipo, catalogo])
            sfondo = pagina.locator(".scheda-sfondo")
            geometria = sfondo.evaluate("""el => {
                const b = el.getBoundingClientRect();
                const sfondo = el.querySelector(".img");
                return {
                  h: b.height, img: sfondo.getBoundingClientRect().height,
                  mascheraCopertina: getComputedStyle(sfondo).maskImage,
                  sovrapposto: getComputedStyle(el, "::after").maskImage,
                  righe: new Set([...el.querySelectorAll(".meta .chip")].map(c => Math.round(c.getBoundingClientRect().top))).size,
                  generiInTestata: [...el.querySelectorAll(".meta .chip")].every(c => c.getBoundingClientRect().bottom < b.bottom),
                  trasparenza: getComputedStyle(el.querySelector(".meta .chip")).backgroundColor
                };
            }""")
            assert geometria["generiInTestata"], (nome, tipo, geometria)
            if nome == "pc":
                assert geometria["h"] >= 640, geometria
                if tipo != "film":
                    assert geometria["h"] > 640, geometria
            else:
                assert geometria["righe"] >= 2, geometria
            assert abs(geometria["h"] - geometria["img"]) < 1, geometria
            assert "linear-gradient" in geometria["sovrapposto"], geometria
            assert geometria["mascheraCopertina"] == geometria["sovrapposto"], geometria
            assert geometria["trasparenza"].startswith("rgba("), geometria
            immagine = uscita / f"sfondo-{nome}-{lingua}-{tipo}.png"
            sfondo.screenshot(path=immagine, animations="disabled")
            # Porta in vista il bordo inferiore per misurare anche le testate
            # più lunghe del viewport. Campiona una striscia priva di controlli.
            bordo = sfondo.evaluate("""el => {
                const c = document.querySelector("#contenuto");
                c.scrollTo({ top: c.scrollTop + el.getBoundingClientRect().bottom - innerHeight / 2,
                             behavior: "instant" });
                const r = el.getBoundingClientRect();
                return [Math.floor(r.right) - 6, Math.floor(r.bottom)];
            }""")
            x, y = bordo
            assert 25 < y < pagina.viewport_size["height"] - 25, bordo
            with Image.open(io.BytesIO(pagina.screenshot(animations="disabled"))) as aperta:
                rgb = aperta.convert("RGB")
                colori = [rgb.getpixel((x, riga)) for riga in range(y - 20, y + 20)]
                assert max(abs(a - b) for c, d in zip(colori, colori[1:]) for a, b in zip(c, d)) <= 5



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
        for nome, larghezza, altezza in [("pc", 1366, 768), ("390", 390, 844), ("412", 412, 915)]:
            pagina = browser.new_page(viewport={"width": larghezza, "height": altezza},
                                      has_touch=nome != "pc", is_mobile=nome != "pc", service_workers="block")
            pagina.route("**/*", rispondi)
            pagina.goto("http://mycinema.test/")
            pagina.wait_for_timeout(300)
            verifica_sfondo_schede(pagina, uscita, nome)
            pagina.close()
        browser.close()


if __name__ == "__main__":
    main()
