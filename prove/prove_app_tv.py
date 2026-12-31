"""Samsung TV app: pairing and access rules of the PC, same texts in both languages, package."""
import os
import subprocess
import shutil
import hashlib
import http.client
import io
import json
import re
import sys
import tempfile
import threading
import time
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "strumenti")]
import pacchetto_tv   # noqa: E402
from core import impostazioni, tv   # noqa: E402
from core.ui_web import Server   # noqa: E402


# Same geometric assertion in the isolated Chromium regression and the full remote/AVPlay simulation.
SOVRAPPOSIZIONI_TV = r"""
const p=Player, saved={cerca:p.cerca,saltoDa:p.saltoDa,attesa:p.attesa,anteprime:p.anteprime,testoSub:p.testoSub,leggiAnteprime:p.leggiAnteprime};
const focus=document.activeElement, results=[];
const rect=e=>{const r=e.getBoundingClientRect();return {left:r.left,right:r.right,top:r.top,bottom:r.bottom,width:r.width,height:r.height};};
const overlap=(a,b)=>a.left<b.right&&a.right>b.left&&a.top<b.bottom&&a.bottom>b.top;
try {
  p.cerca=30;p.saltoDa=0;p.attesa=true;p.testoSub='First line\nSecond line\nThird line';
  p.leggiAnteprime=()=>{};
  for(const [w,h,cols] of [[320,180,4],[180,320,4],[480,270,5],[270,480,5],[0,0,4]]) {
    p.anteprime=w?{chi:chi(p.cosa),largo:w,alto:h,colonne:cols,righe:cols,passo:5,fogli:1}:null;
    p.aggiorna();
    const salto=document.querySelector('#p-salto'), attesa=document.querySelector('#p-attesa');
    const buttons=[...document.querySelectorAll('.p-centro button')];
    const targets=[...buttons,document.querySelector('.barra-punto'),document.querySelector('#p-sub')];
    const preview=rect(salto), spinner=rect(attesa), img=salto.querySelector('.anteprima');
    const hit=buttons.every(e=>{const r=rect(e);return e.contains(document.elementFromPoint((r.left+r.right)/2,(r.top+r.bottom)/2));});
    const old=salto.firstElementChild;p.aggiorna();
    results.push({visible:!salto.hidden&&!attesa.hidden,buttons:buttons.length,preview,spinner,
      clear:!overlap(preview,spinner)&&targets.every(e=>!overlap(preview,rect(e))&&!overlap(spinner,rect(e))),
      image:w?Boolean(img&&rect(img).width<=240.01&&rect(img).height<=144.01
        &&Math.abs(parseFloat(img.style.backgroundSize)-rect(img).width*cols)<.05
        &&Math.abs(parseFloat(img.style.backgroundPositionX)+rect(img).width*(6%cols))<.05
        &&Math.abs(parseFloat(img.style.backgroundPositionY)+rect(img).height*Math.floor(6/cols))<.05):!img,
      hit,stable:old===salto.firstElementChild,focus:document.activeElement===focus});
  }
  p.cerca=null;p.attesa=false;p.aggiorna();
  return {results,closed:document.querySelector('#p-salto').hidden&&document.querySelector('#p-attesa').hidden};
} finally {Object.assign(p,saved);p.aggiorna();}
"""


def sovrapposizioni_valide(r):
    return r["closed"] and len(r["results"]) == 5 and all(
        x["visible"] and x["buttons"] == 3 and x["clear"] and x["image"] and x["hit"]
        and x["stable"] and x["focus"] for x in r["results"])


class GraficaPlayerTV(unittest.TestCase):
    def test_sovrapposizioni_player_dom_reale(self):
        import glob
        import html

        browser = next(iter(glob.glob(r"C:\Program Files*\Microsoft\Edge\Application\msedge.exe")), None)
        browser = browser or shutil.which("msedge") or shutil.which("chrome") or shutil.which("google-chrome")
        if not browser:
            self.skipTest("Browser Chromium non disponibile")
        tv_dir = ROOT / "tv"
        css = (tv_dir / "app.css").read_text(encoding="utf-8")
        scripts = "\n".join((tv_dir / "js" / x).read_text(encoding="utf-8") for x in
                            ("testi.js", "fuoco.js", "regole.js", "schermate.js", "player.js"))
        interno = '<!doctype html><meta charset="utf-8"><style>' + css + '</style><div id="player"></div><script>' + scripts + """
const Memoria={leggi:()=>null};
const Pc={media:()=> "data:image/gif;base64,R0lGODdhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"};
window.addEventListener("load",()=>{
  try {
    Object.assign(Player,{aperto:true,pronto:true,comandi:true,errore:"",cosa:{film:"fixture"},
      cerca:null,attesa:false,testoSub:"",nome:"Synthetic film",pannello:false,chiede:null,
      disegnato:"",pos:0,sub:-1,haProssimo:()=>null,durata:()=>120,scelte:()=>({salto:10})});
    Player.disegna();
    const risultato=(()=>{""" + SOVRAPPOSIZIONI_TV + """})();
    parent.document.querySelector("#esito").textContent=JSON.stringify(risultato);
  } catch(e) {parent.document.querySelector("#esito").textContent=JSON.stringify({errore:String(e)});}
});
</script>"""
        pagina = ('<!doctype html><meta charset="utf-8"><style>body{margin:0}</style>'
                  '<pre id="esito">NON ESEGUITO</pre><iframe style="border:0" width="1920" height="1080" srcdoc="'
                  + html.escape(interno, quote=True) + '"></iframe>')
        with tempfile.TemporaryDirectory() as cartella:
            file = Path(cartella) / "prova.html"
            file.write_text(pagina, encoding="utf-8")
            r = subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-first-run",
                                "--window-size=2100,1260", f"--user-data-dir={Path(cartella) / 'profilo'}",
                                "--dump-dom", file.as_uri()], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        esito = re.search(r'<pre id="esito">(.*?)</pre>', r.stdout, re.S)
        self.assertIsNotNone(esito, r.stdout[-2000:])
        risultato = html.unescape(esito.group(1))
        self.assertNotEqual(risultato, "NON ESEGUITO")
        d = json.loads(risultato)
        self.assertNotIn("errore", d, d)
        self.assertTrue(sovrapposizioni_valide(d), d)


class Codici(unittest.TestCase):
    def setUp(self):
        self.c = tv.Collegamenti()

    def test_consenso_e_sessione_una_volta(self):
        codice, segreto = self.c.chiedi("TV Samsung", "10.0.0.2")
        self.assertRegex(codice, r"^\d{4}$")
        self.assertEqual(self.c.esito(segreto), {"stato": "attesa"})
        self.assertEqual(self.c.elenco(), [{"codice": codice, "nome": "TV Samsung"}])
        self.assertTrue(self.c.decidi(codice, True, lambda nome: "sessione di " + nome))
        self.assertFalse(self.c.decidi(codice, True, lambda _n: self.fail("one session only")))
        self.assertEqual(self.c.esito(segreto), {"stato": "ok", "sessione": "sessione di TV Samsung"})
        self.assertEqual(self.c.esito(segreto), {"stato": "scaduta"})

    def test_rifiuto_non_crea_sessioni(self):
        codice, segreto = self.c.chiedi("x", "10.0.0.2")
        self.assertTrue(self.c.decidi(codice, False, lambda _n: self.fail("no session")))
        self.assertEqual(self.c.esito(segreto), {"stato": "rifiutata"})

    def test_codice_non_basta_senza_segreto(self):
        codice, _ = self.c.chiedi("x", "10.0.0.2")
        for prova in (codice, "", None, "x" * 32):
            self.assertEqual(self.c.esito(prova), {"stato": "scaduta"})

    def test_scadenza(self):
        codice, segreto = self.c.chiedi("x", "10.0.0.2")
        with patch.object(tv.time, "monotonic", return_value=time.monotonic() + tv.ATTESA_S + 1):
            self.assertEqual(self.c.elenco(), [])
            self.assertFalse(self.c.decidi(codice, True, lambda _n: self.fail("expired")))
            self.assertEqual(self.c.esito(segreto), {"stato": "scaduta"})

    def test_limite_e_una_richiesta_per_tv(self):
        for _ in range(20):
            self.assertIsNotNone(self.c.chiedi("x", "10.0.0.2"))
        self.assertEqual(len(self.c.elenco()), 1)
        for n in range(tv.MASSIMO - 1):
            self.assertIsNotNone(self.c.chiedi("x", f"10.0.1.{n}"))
        self.assertIsNone(self.c.chiedi("x", "10.0.2.1"))
        self.assertEqual(len({r["codice"] for r in self.c.elenco()}), tv.MASSIMO)

    def test_nome_ripulito(self):
        self.c.chiedi("<img src=x onerror=alert(1)>" + "a" * 90, "10.0.0.2")
        nome = self.c.elenco()[0]["nome"]
        self.assertNotRegex(nome, "[<>=\"']")
        self.assertLessEqual(len(nome), 40)


class Accesso(unittest.TestCase):
    """The real phone server, asked by hand: what each credential opens, and nothing more."""
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.vecchio = impostazioni.carica
        cls.stato = {"web_sessioni": {}, "web_pin": "246810"}
        cls.toppe = [patch.object(impostazioni, "carica", lambda: json.loads(json.dumps(cls.stato))),
                     patch.object(impostazioni, "aggiorna_sessioni_web", lambda f: cls.stato.update(web_sessioni=f(cls.stato["web_sessioni"]))),
                     patch("core.profili.id_attivo", lambda: "principale")]
        for t in cls.toppe:
            t.start()
        app = SimpleNamespace(after=lambda *_a: None, notifica=lambda *_a, **_k: None, archivio_media=SimpleNamespace(film=[], analisi=[], in_corso=False, errore="", fase="", quando=None))
        cls.srv = Server(app)
        cls.srv.avvia()
        gestore = cls.srv.httpd.RequestHandlerClass
        from http.server import ThreadingHTTPServer
        cls.http = ThreadingHTTPServer(("127.0.0.1", 0), gestore)
        cls.http.remoto = True
        threading.Thread(target=cls.http.serve_forever, daemon=True).start()
        cls.porta = cls.http.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        cls.srv.httpd.shutdown()
        cls.srv.httpd.server_close()
        for t in cls.toppe:
            t.stop()
        cls.dir.cleanup()

    def setUp(self):
        self.stato["web_sessioni"] = {}
        self.srv.tv = tv.Collegamenti()

    def chiedi(self, metodo, percorso, corpo=None, porta=None, **testa):
        c = http.client.HTTPConnection("127.0.0.1", porta or self.porta, timeout=20)
        c.request(metodo, percorso, json.dumps(corpo) if corpo is not None else None, {k.replace("_", "-"): v for k, v in testa.items()})
        r = c.getresponse()
        dati = r.read()
        c.close()
        try:
            return r.status, json.loads(dati or b"null"), r.headers
        except ValueError:
            return r.status, dati, r.headers

    def entra(self):
        tok = self.srv._nuova_sessione("TV", "tv", giorni=365)
        return tok, {"Authorization": "Bearer " + tok}

    def test_un_video_in_pausa_non_tiene_acceso_il_pc(self):
        """Owner, 29 Dec: asleep with the video paused on the TV. What the app keeps saying by itself is not use."""
        _tok, testa = self.entra()
        video = {"film": "x", "pos": 100, "durata": 5000, "pausa": True}
        self.srv.ultimo_telefono = 0
        try:
            self.chiedi("POST", "/api/posizioni", {"dispositivo": "TV", "aperto": True, "in_corso": False, "voci": []}, **testa)
            self.chiedi("POST", "/api/comandi", {"dispositivo": "tv-in-pausa", "app": "MyCinema per TV", "attesa": 0, "video": video}, **testa)
            self.chiedi("POST", "/api/video/ping?sid=x&pos=100&pausa=1&seq=1", {}, **testa)
            self.assertEqual(self.srv.ultimo_telefono, 0)
            self.assertFalse(self.srv.telefono_attivo(1800))
            self.chiedi("POST", "/api/posizioni", {"dispositivo": "TV", "aperto": True, "in_corso": True, "voci": []}, **testa)
            self.assertTrue(self.srv.telefono_attivo(1800))
        finally:
            self.srv.ultimo_telefono = 0

    def test_senza_sessione(self):
        self.assertEqual(self.chiedi("GET", "/api/tv")[:2], (200, {"mycinema": True}))
        for percorso in ("/api/home", "/api/biglietto", "/api/tv/altro", "/api/pagina?nome=telefono_web", "/img?u=x", "/api/scarica?film=x"):
            self.assertEqual(self.chiedi("GET", percorso)[0], 403, percorso)
            self.assertEqual(self.chiedi("GET", percorso, Authorization="Bearer " + "x" * 40)[0], 403, percorso)

    def test_collegamento_completo(self):
        stato, d, testa = self.chiedi("POST", "/api/tv", {"nome": "TV Samsung"})
        self.assertEqual((stato, testa["Access-Control-Allow-Origin"], testa["Access-Control-Allow-Credentials"]), (200, "*", None))
        self.assertTrue(self.srv.tv.decidi(d["codice"], True, lambda n: self.srv._nuova_sessione(n, "tv")))
        sessione = self.chiedi("GET", "/api/tv?segreto=" + d["segreto"])[1]["sessione"]
        self.assertEqual(self.chiedi("GET", "/api/biglietto", Authorization="Bearer " + sessione)[0], 200)
        self.assertNotIn(sessione, json.dumps(self.stato), "only the fingerprint is stored")
        self.assertIn(hashlib.sha256(sessione.encode()).hexdigest(), self.stato["web_sessioni"])

    def test_bande_di_un_video_che_cambia_proporzioni(self):
        """The TV is told that the proportions change; a video never examined goes first in the background."""
        from core import conversione, diretto, proporzioni
        file = os.path.join(self.dir.name, "Film.mkv")
        with open(file, "wb") as f:
            f.write(b"x")
        self.addCleanup(proporzioni._prima.clear)
        _, testa = self.entra()
        info = {"video": {"larghezza": 1920, "altezza": 1080}}
        with (patch("core.android.cartella_dati", lambda: self.dir.name), patch.object(type(self.srv.dati), "percorso", lambda *_a: file),
              patch.object(diretto, "tracce", return_value=info), patch.object(conversione, "bande", return_value=(0, 0, 0, 0))):
            self.assertEqual(self.chiedi("GET", "/api/bande?film=Film", **testa)[1], {"bande": [0, 0], "cambia": False, "larghezza": 1920, "altezza": 1080})
            self.assertEqual(proporzioni.da_fare([]), [file])
            proporzioni.ricorda(file, [[0.0, 0, 138], [60.0, 0, 20]])
            self.assertEqual(self.chiedi("GET", "/api/bande?film=Film", **testa)[1], {"bande": [0, 20], "cambia": True, "larghezza": 1920, "altezza": 1080})
            self.assertEqual(proporzioni.da_fare([]), [])

    def test_corpo_rovinato(self):
        for corpo in ([1], "x", None):
            self.assertEqual(self.chiedi("POST", "/api/tv", corpo)[0], 200)

    def test_nessuna_tv_si_consente_da_fuori(self):
        """The approval belongs to the PC: not even a signed-in phone or TV can give it."""
        self.chiedi("POST", "/api/tv", {"nome": "TV"})
        codice = self.srv.tv.elenco()[0]["codice"]
        _, testa = self.entra()
        _stato, d, _ = self.chiedi("POST", "/api/fai", {"azione": "telefono_tv", "codice": codice, "consenti": True}, **testa)
        self.assertFalse(isinstance(d, dict) and d.get("ok"), d)
        self.assertEqual(len(self.srv.tv.elenco()), 1)

    def test_biglietto_solo_video_e_locandine(self):
        _, testa = self.entra()
        b = self.chiedi("GET", "/api/biglietto", **testa)[1]["b"]
        self.assertEqual(self.chiedi("GET", "/api/scarica?film=x&b=" + b)[0], 404, "accepted, movie unknown")
        for percorso in ("/api/home", "/api/biglietto", "/api/stato", "/api/pagina?nome=home", "/api/video/altro"):
            unione = "&" if "?" in percorso else "?"
            self.assertEqual(self.chiedi("GET", f"{percorso}{unione}b={b}")[0], 403, percorso)
        self.assertEqual(self.chiedi("POST", "/api/visto?b=" + b, {})[0], 403)
        self.assertEqual(self.chiedi("GET", "/api/scarica?film=x&b=" + b[:-1] + ("0" if b[-1] != "0" else "1"))[0], 403)

    def test_revoca_e_scadenza(self):
        tok, testa = self.entra()
        b = self.srv.biglietto_tv(tok)
        for guasta in (lambda: self.stato["web_sessioni"].clear(), lambda: [v.update(scadenza=time.time() - 1) for v in self.stato["web_sessioni"].values()],
                       lambda: [v.update(profilo="altro") for v in self.stato["web_sessioni"].values()]):
            salvate = json.loads(json.dumps(self.stato["web_sessioni"]))
            guasta()
            self.assertEqual(self.chiedi("GET", "/api/biglietto", **testa)[0], 403)
            self.assertEqual(self.chiedi("GET", "/api/scarica?film=x&b=" + b)[0], 403)
            self.stato["web_sessioni"] = salvate
        self.assertEqual(self.chiedi("GET", "/api/biglietto", **testa)[0], 200)

    def test_scollegato_durante_uno_scaricamento(self):
        """Removing a device on the PC, or switching the phone part off, also ends a download already running."""
        from core import ui_web
        film = Path(self.dir.name) / "grande.mkv"
        with open(film, "wb") as f:
            f.truncate(400 << 20)
        self.addCleanup(film.unlink)
        for caso in ("resta", "scollegato", "spento"):
            with self.subTest(caso), patch.object(self.srv.dati, "percorso", return_value=str(film)), patch.object(ui_web, "OGNI_CONTROLLO", 0):
                self.stato["web_sessioni"] = {}
                _, testa = self.entra()
                self.http.spento = False
                c = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=20)
                c.request("GET", "/api/scarica?film=x", headers=testa)
                r = c.getresponse()
                self.assertEqual((r.status, len(r.read(1 << 20))), (200, 1 << 20))
                if caso == "scollegato":
                    self.stato["web_sessioni"].clear()
                elif caso == "spento":
                    self.http.spento = True
                letti = 1 << 20
                try:
                    while pezzo := r.read(1 << 20):
                        letti += len(pezzo)
                except http.client.IncompleteRead as exc:
                    letti += len(exc.partial)
                except ConnectionError:
                    pass
                c.close()
                self.http.spento = False
                self.assertEqual(letti == 400 << 20, caso == "resta", letti)

    def test_siti_estranei(self):
        """A page in a browser of the house has the cookie at most: no answer readable, no change accepted."""
        tok, _ = self.entra()
        stato, _d, testa = self.chiedi("GET", "/api/stato", Cookie="mc=" + tok, Origin="http://evil.example")
        self.assertIsNone(testa["Access-Control-Allow-Origin"], stato)
        self.assertEqual(self.chiedi("POST", "/api/visto", {}, Cookie="mc=" + tok, Origin="http://evil.example")[0], 403)
        _s, _d, testa = self.chiedi("OPTIONS", "/api/home", Origin="http://evil.example")
        self.assertIsNone(testa["Access-Control-Allow-Credentials"])

    def test_server_della_finestra_invariato(self):
        """The window of the PC keeps its own key: sessions and tickets of a TV open nothing there."""
        tok, testa = self.entra()
        porta = self.srv.porta
        for percorso in ("/api/stato", "/api/scarica?film=x&b=" + self.srv.biglietto_tv(tok), "/api/tv"):
            self.assertEqual(self.chiedi("GET", percorso, porta=porta, **testa)[0], 403, percorso)
        self.assertEqual(self.chiedi("OPTIONS", "/api/home", porta=porta)[0], 404)


@unittest.skipUnless(shutil.which("node"), "node missing")
class Sottotitoli(unittest.TestCase):
    def nomi(self, della_tv, del_file):
        testo = ('const navigator={language:"it"};' + "".join((ROOT / "tv/js" / f).read_text(encoding="utf-8").replace('"use strict";', "") for f in ("testi.js", "regole.js"))
                 + f"console.log(JSON.stringify(Regole.sottotitoli({json.dumps(della_tv)},{json.dumps(del_file)})))")
        r = subprocess.run(["node", "-e", testo], capture_output=True, text=True, encoding="utf-8", check=True)
        return [(x["id"], x["nome"]) for x in json.loads(r.stdout)]

    def test_nomi_dal_file(self):
        def file(lingua, titolo="", forzati=False, immagine=False):
            return {"lingua": lingua, "titolo": titolo, "forzati": forzati, "immagine": immagine}
        tv = [{"index": n, "extra_info": '{"track_lang":""}'} for n in (4, 5, 6)]
        self.assertEqual(self.nomi(tv, [file("ita", forzati=True), file("eng"), file("ita")]), [(4, "Italiano · Forzati"), (5, "Inglese"), (6, "Italiano")])
        self.assertEqual(self.nomi(tv, [file("ita", "Forced"), file("eng", "SDH"), file("eng", "Full")]), [(4, "Italiano · Forzati"), (5, "Inglese · SDH"), (6, "Inglese · Full")])
        # Pictures (Blu-ray, DVD) never reach the app as text: not offered, whether the TV lists them or not.
        self.assertEqual(self.nomi(tv, [file("ita"), file("eng", immagine=True), file("fra")]), [(4, "Italiano"), (6, "Francese")])
        self.assertEqual(self.nomi(tv, [file("ita"), file("eng"), file("fra"), file("ita", immagine=True)]), [(4, "Italiano"), (5, "Inglese"), (6, "Francese")])

    def test_preferenza_film_comune_e_serie_separate(self):
        pc = (ROOT / "tv/js/pc.js").read_text(encoding="utf-8")
        scelte = pc[pc.index("const Scelte = {"):pc.index("/** I punti che il PC")]
        regole = (ROOT / "tv/js/regole.js").read_text(encoding="utf-8")
        js = r"""
const assert = require("node:assert/strict"), dati = new Map();
const Memoria = {leggi:k=>dati.get(k)||"",scrivi:(k,v)=>dati.set(k,v)};
""" + scelte + regole + r"""
dati.set("scelte", JSON.stringify({a:{sub:"legacy"},s:{sub:"serie"}}));
assert.equal(Scelte.leggi({film:"a"}).sub,"legacy");
Scelte.scrivi({film:"a"},{sub:""});
assert.equal(Scelte.leggi({film:"b"}).sub,"");
assert.equal(Scelte.leggi({serie:"s"}).sub,"serie");
const brani=[{nome:"Italiano · Forzati",lingua:"ita",forzati:true,predefinito:true},{nome:"Italiano · Full",lingua:"ita",forzati:false}];
Scelte.scrivi({film:"b"},{sub:{nome:"Italiano",lingua:"ita",forzati:false}});
assert.equal(Regole.scegliSottotitoli(brani,Scelte.leggi({film:"c"}).sub),1);
assert.equal(Regole.scegliSottotitoli(brani,""),-1);
assert.equal(Regole.scegliSottotitoli(brani,undefined),0);
Scelte.scrivi({film:"b"},{sub:{nome:"Traccia 1",lingua:""}});
assert.equal(Scelte.leggi({film:"b"}).sub.soloFilm,"b");
assert.equal(Scelte.leggi({film:"c"}).sub,undefined);
assert.equal(Regole.scegliSottotitoli(brani,{nome:"Francese",lingua:"fra",forzati:false}),-1);
assert.equal(Regole.scegliSottotitoli([{...brani[1],disegna:4}],{nome:"Italiano · Full",lingua:"ita",forzati:false}),-1);
"""
        r = subprocess.run([shutil.which("node"), "-"], input=js, capture_output=True, text=True, timeout=15, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)

    @unittest.skipUnless(shutil.which("node"), "node missing")
    def test_punti_conferma_esplicita_e_riprova(self):
        pc = (ROOT / "tv/js/pc.js").read_text(encoding="utf-8")
        punti = pc[pc.index("const Punti = {"):pc.index("const Pc = {")]
        js = r"""
const assert = require("node:assert/strict"), dati = new Map();
const Memoria = {leggi:k=>dati.get(k)||"",scrivi:(k,v)=>dati.set(k,v)};
let risposta, durante;
const Pc = {nomeTv:()=>"TV",chiedi:async (_url,body)=>{
  assert.equal(body.conferma_singola,true);
  if(durante) durante();
  return risposta;
}};
""" + punti + r"""
(async()=>{
  const a={film:"a",pos:100,quando:1}, b={film:"b",pos:200,quando:2};
  Punti.tieni(a);Punti.tieni(b);
  for(const invalido of [null,{}, {ok:false,riprova:[]},{ok:true},{ok:true,riprova:""},
      {ok:true,riprova:[-1]}, {ok:true,riprova:[2]}, {ok:true,riprova:[0.5]}]){
    risposta=invalido;await Punti.manda();
    assert.deepEqual(Object.values(Punti.leggi()),[a,b]);
  }
  risposta={ok:true,riprova:[0]};await Punti.manda();
  assert.deepEqual(Object.values(Punti.leggi()),[a]);
  const nuovo={...a,pos:300,quando:3};
  durante=()=>Punti.tieni(nuovo);risposta={ok:true,riprova:[]};await Punti.manda();
  assert.deepEqual(Object.values(Punti.leggi()),[nuovo]);
  durante=null;await Punti.manda();
  assert.deepEqual(Punti.leggi(),{});
})().catch(e=>{console.error(e);process.exitCode=1;});
"""
        r = subprocess.run([shutil.which("node"), "-"], input=js, capture_output=True,
                           text=True, timeout=15, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)


    def test_punti_confermati_restano_e_non_vengono_riprodotti(self):
        pc = (ROOT / "tv/js/pc.js").read_text(encoding="utf-8")
        punti = pc[pc.index("const Punti = {"):pc.index("const Pc = {")]
        js = r"""
const assert = require("node:assert/strict"), dati = new Map(), invii=[];
let guasto=false, risposta, durante;
const Memoria={leggi:k=>dati.get(k)||"",scrivi:(k,v)=>{if(!guasto||k!=="punti-confermati")dati.set(k,v)}};
const Pc={sessione:"sessione-a",nomeTv:()=>"TV",chiedi:async (_url,body)=>{
  assert.equal(body.recupero_confermato,true);invii.push(body.voci);if(durante)durante();return risposta;
}};
""" + punti + r"""
const ambito="a".repeat(64), altro="b".repeat(64);
const punto=(pos,quando)=>({film:"a",pos,durata:3600,quando,finito:false});
const ack=(rev,v,scope=ambito,impronta=String(rev).repeat(64))=>({ok:true,riprova:[],riprese:[v],recupero:{versione:1,ambito:scope,revisione:rev,impronta}});
const registro=()=>JSON.parse(Memoria.leggi("punti-confermati")||"{}");
(async()=>{
  const a=punto(600,1), b=punto(300,2);
  Punti.tieni(a);risposta=ack(1,a);await Punti.manda();
  assert.deepEqual(Punti.leggi(),{});assert.deepEqual(registro()[ambito].voci,[a]);
  const prima=Memoria.leggi("punti-confermati");
  await Punti.manda({aperto:true});assert.deepEqual(invii.at(-1),[]);assert.equal(Memoria.leggi("punti-confermati"),prima);
  Punti.tieni(b);risposta=ack(2,b);guasto=true;await Punti.manda();
  assert.equal(Memoria.leggi("punti-confermati"),prima);assert.deepEqual(Object.values(Punti.leggi()),[b]);
  guasto=false;await Punti.manda();assert.deepEqual(registro()[ambito].voci,[b]);assert.deepEqual(Punti.leggi(),{});
  risposta=ack(1,a);await Punti.manda({aperto:true});assert.equal(registro()[ambito].revisione,2);
  risposta=ack(2,a,ambito,"f".repeat(64));await Punti.manda({aperto:true});assert.deepEqual(registro()[ambito].voci,[b]);
  risposta=ack(1,a,altro);await Punti.manda({aperto:true});assert.equal(Object.keys(registro()).length,2);
  risposta=ack(3,a);durante=()=>{Pc.sessione="sessione-b"};await Punti.manda({aperto:true});
  assert.equal(registro()[ambito].revisione,2);
  durante=null;risposta=ack(3,{...a,pos:"invalid"});await Punti.manda({aperto:true});assert.equal(registro()[ambito].revisione,2);
})().catch(e=>{console.error(e);process.exitCode=1;});
"""
        r = subprocess.run([shutil.which("node"), "-"], input=js, capture_output=True,
                           text=True, timeout=15, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)


    @unittest.skipUnless(shutil.which("node"), "node missing")
    def test_punti_preflight_rollback_e_ambiti(self):
        pc = (ROOT / "tv/js/pc.js").read_text(encoding="utf-8")
        punti = pc[pc.index("const Punti = {"):pc.index("const Pc = {")]
        js = r"""
const assert=require("node:assert/strict"), dati=new Map(), invii=[];
const Memoria={leggi:k=>dati.get(k)||"",scrivi:(k,v)=>dati.set(k,v)};
const a="a".repeat(64), b="b".repeat(64), h="c".repeat(64);
let attivo=a, rifiuta=true, cambio=false, ricevuta=false, adesso=1000;
Date.now=()=>adesso;
const Pc={sessione:"s1",indirizzo:"pc1",nomeTv:()=>"TV",chiedi:async (_url,body)=>{
  invii.push(body);
  if(body.recupero_ambito_solo) {
    adesso+=2000;
    if(cambio) Pc.sessione="s2";
    return {ok:true,recupero_ambito:attivo};
  }
  return rifiuta ? {ok:false,riprova:[0],recupero_stato:"cliente_piu_recente"} : Object.assign({ok:true,riprova:[]},
    ricevuta ? {recupero:{versione:1,ambito:attivo,revisione:8,impronta:h},riprese:body.voci} : {});
}};
""" + punti + r"""
(async()=>{
  const vecchio={film:"film",pos:600,durata:3600,quando:1,finito:false};
  const nuovo={...vecchio,pos:700,quando:2};
  Memoria.scrivi("punti-confermati",JSON.stringify({
    [a]:{revisione:5,impronta:h,voci:[vecchio]},[b]:{revisione:7,impronta:h,voci:[vecchio]}
  }));
  const prima=Memoria.leggi("punti-confermati");
  const inA={...nuovo,ambito:a}, inB={...nuovo,ambito:b};
  Punti.tieni(inA);
  await Punti.manda();
  assert.equal(invii.length,2);
  assert.deepEqual(invii[0].voci,[]);
  assert.equal(invii[1].recupero_ambito,a);
  assert.equal(invii[1].adesso,invii[0].adesso+2); // discovery time does not shift offline timestamps
  assert.deepEqual(invii[1].recupero_precedente,{versione:1,ambito:a,revisione:5,impronta:h});
  assert.deepEqual(invii[1].voci,[nuovo]);
  assert.deepEqual(Object.values(Punti.leggi()),[inA]);
  assert.equal(Memoria.leggi("punti-confermati"),prima);
  attivo=b;
  await Punti.manda(); // a point born in A is never offered to B
  assert.equal(invii.length,3);
  assert.deepEqual(invii[2].voci,[]);
  Punti.tieni(inB);
  await Punti.manda();
  assert.equal(invii.at(-1).recupero_precedente.ambito,b);
  assert.equal(invii.at(-1).recupero_precedente.revisione,7);
  assert.deepEqual(invii.at(-1).voci,[nuovo]);
  rifiuta=false;
  await Punti.manda(); // A missing receipt is not a durable acknowledgement.
  assert.deepEqual(Object.values(Punti.leggi()),[inA,inB]);
  cambio=true;
  const n=invii.length;
  await Punti.manda();
  assert.equal(invii.length,n+1);
  assert.deepEqual(Object.values(Punti.leggi()),[inA,inB]);
  cambio=false;ricevuta=true;
  await Punti.manda();
  assert.deepEqual(Object.values(Punti.leggi()),[inA]);
  assert.equal(JSON.parse(Memoria.leggi("punti-confermati"))[b].revisione,8);
  assert.equal(JSON.parse(Memoria.leggi("punti-confermati"))[a].revisione,5);
  attivo=a;
  await Punti.manda();
  assert.deepEqual(Punti.leggi(),{});
  assert.equal(JSON.parse(Memoria.leggi("punti-confermati"))[a].revisione,8);
})().catch(e=>{console.error(e);process.exitCode=1;});
"""
        r = subprocess.run([shutil.which("node"), "-"], input=js, capture_output=True,
                           text=True, timeout=15, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)


    @unittest.skipUnless(shutil.which("node"), "node missing")
    def test_copia_del_pc_custodita_e_restituita(self):
        """The TV keeps the closed copy of the PC, gives it back once when the PC has gone back, then sends its own points."""
        pc = (ROOT / "tv/js/pc.js").read_text(encoding="utf-8")
        punti = pc[pc.index("const Punti = {"):pc.index("const Pc = {")]
        js = r"""
const assert=require("node:assert/strict"), dati=new Map(), invii=[], Registro={scrivi(){}};
let pieno=false;
const Memoria={leggi:k=>dati.get(k)||"",scrivi:(k,v)=>{if(!pieno||k!=="copie-pc")dati.set(k,v);}};
const a="a".repeat(64), b="b".repeat(64), h="c".repeat(64), t="d".repeat(16);
let attivo=a, rev=5, indietro=false, accetta=true, dopo;
const ric=()=>({versione:1,ambito:attivo,revisione:rev,impronta:h,tratto:t});
const Pc={sessione:"s1",indirizzo:"pc1",nomeTv:()=>"TV",chiedi:async (_url,x)=>{
  if(x.recupero_ambito_solo) return {ok:true,recupero_ambito:attivo};
  invii.push(x);
  if(x.recupero_pacchetto!==undefined){
    if(dopo) dopo();
    if(!accetta) return {ok:false,riprova:[],recupero_stato:"copia_non_valida"};
    indietro=false;rev=9;return {ok:true,riprova:[],riprese:[],recupero:ric()};
  }
  if(indietro) return {ok:false,riprova:x.voci.map((_,i)=>i),recupero_stato:"conflitto"};
  return Object.assign({ok:true,riprova:[],riprese:[],recupero:ric()},x.recupero_copia?{recupero_pacchetto:"COPIA-"+attivo[0]+rev}:{});
}};
""" + punti + r"""
const p=(pos,quando,ambito=a)=>({film:"x",pos,durata:3600,quando,finito:false,ambito});
const copie=()=>JSON.parse(Memoria.leggi("copie-pc")||"{}");
(async()=>{
  Punti.tieni(p(1,1));await Punti.manda({aperto:true,in_corso:true});
  assert.equal("recupero_copia" in invii.at(-1),false);assert.deepEqual(copie(),{});   // never while watching
  rev=6;await Punti.manda({aperto:false});
  assert.deepEqual(copie(),{[a]:"COPIA-a6"});
  rev=7;await Punti.manda({aperto:false});
  assert.deepEqual(copie(),{[a]:"COPIA-a7"});                                          // one only
  // The PC goes back: its copy first, then the point that was waiting.
  indietro=true;Punti.tieni(p(900,2));
  let n=invii.length;await Punti.manda();
  const giro=invii.slice(n);
  assert.deepEqual(giro.map(x=>x.recupero_pacchetto||x.voci.length),[1,"COPIA-a7",1]);
  assert.equal(giro[0].recupero_precedente.tratto,t);
  assert.deepEqual(giro[1].voci,[]);assert.equal(giro[1].recupero_ambito,a);
  assert.equal(giro[2].recupero_precedente.revisione,9);
  assert.deepEqual(Punti.leggi(),{});assert.deepEqual(copie(),{[a]:"COPIA-a9"});
  // Refused: one attempt per exchange, the point stays.
  indietro=true;accetta=false;Punti.tieni(p(950,3));
  n=invii.length;await Punti.manda();
  assert.equal(invii.length,n+2);assert.equal(Object.keys(Punti.leggi()).length,1);
  // Another profile has no copy of its own: that of A is never offered to it.
  attivo=b;Punti.tieni(p(10,4,b));
  n=invii.length;await Punti.manda();
  assert.equal(invii.length,n+1);
  // Paired elsewhere in the meantime: nothing goes on.
  attivo=a;accetta=true;dopo=()=>{Pc.sessione="s2";};
  n=invii.length;await Punti.manda();
  assert.equal(invii.length,n+2);assert.equal(Object.values(Punti.leggi()).filter(x=>x.ambito===a).length,1);
  // No room for the copy: the points are confirmed all the same.
  dopo=undefined;pieno=true;rev=10;await Punti.manda();
  assert.equal(Object.values(Punti.leggi()).filter(x=>x.ambito===a).length,0);
})().catch(e=>{console.error(e);process.exitCode=1;});
"""
        r = subprocess.run([shutil.which("node"), "-"], input=js, capture_output=True,
                           text=True, timeout=15, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)

    @unittest.skipUnless(shutil.which("node"), "node missing")
    def test_orologio_cambiato_prima_di_ricollegarsi(self):
        """The order of the events survives a clock moved while the PC was away, and a point is never made newer than it can be."""
        pc = (ROOT / "tv/js/pc.js").read_text(encoding="utf-8")
        punti = pc[pc.index("const Punti = {"):pc.index("const Pc = {")]
        js = r"""
const assert=require("node:assert/strict"), dati=new Map(), Registro={scrivi(){}};
const Memoria={leggi:k=>dati.get(k)||"",scrivi:(k,v)=>dati.set(k,v)};
const a="a".repeat(64);
let vero=1e9, errore=0, acceso=0, inviate, conOra=true;            // true time, error of the TV clock, start of the app
Date.now=()=>(vero+errore)*1000;
const Pc={sessione:"s",indirizzo:"p",nomeTv:()=>"TV",chiedi:async(_u,x)=>{
  if(x.recupero_ambito_solo) return Object.assign({ok:true,recupero_ambito:a},conOra?{adesso:vero}:{});
  inviate=x.voci.map(v=>({...v,sulPc:Math.min(vero,v.quando+vero-x.adesso)}));   // what the PC computes
  return {ok:true,adesso:vero,riprova:[]};
}};
""" + punti + r"""
Punti.mono=()=>vero-acceso;
const riavvia=()=>{Punti.avvio="a"+vero;acceso=vero;};
const guarda=(id)=>Punti.tieni(Object.assign({film:id,ambito:a},Punti.istante(),{pos:1,durata:9,finito:false}));
const vicino=(x,y)=>assert.ok(Math.abs(x-y)<2,x+" "+y);
const manda=async()=>{inviate=undefined;await Punti.manda({aperto:false});return Object.fromEntries(inviate.map(v=>[v.film,v.sulPc-1e9]));};
(async()=>{
  riavvia();await manda();                                   // last exchange: 0
  vero+=1000;guarda("x");vero+=1000;
  vicino((await manda()).x,1000);                            // right clock
  assert.deepEqual(Object.keys(inviate[0]).filter(k=>["ambito","mono","avvio","dopo"].includes(k)),[]);
  // Clock put back while the app is open: the point would have looked like now.
  vero+=1000;guarda("x");vero+=5000;errore=-86400;
  vicino((await manda()).x,3000);
  // The app is restarted: a point apparently in the future stays right after the last exchange (8000).
  errore=0;vero+=100;guarda("x");vero+=5000;errore=-86400;riavvia();
  vicino((await manda()).x,8000);
  // Clock wrong while watching (year 2000), then corrected, with a restart in between.
  errore=-5e8;vero+=300;guarda("x");errore=0;vero+=4000;riavvia();
  vicino((await manda()).x,13100);
  // Always wrong by the same amount: the PC already corrects it.
  errore=7200;await manda();vero+=600;guarda("x");vero+=600;riavvia();
  vicino((await manda()).x,18000);
  // Standby: the counter stops, the clock goes on. The point does not become recent.
  errore=0;await manda();vero+=100;guarda("x");const p=vero;vero+=30000;acceso+=30000;
  vicino((await manda()).x,p-1e9);
  // The clock of the PC goes back: the limit is ignored, the point keeps its age.
  await manda();vero-=50000;acceso-=50000;Punti.tieni({film:"x",ambito:a,pos:1,durata:9,finito:false,quando:vero-40,dopo:vero+49000});
  vicino((await manda()).x,vero-40-1e9);
  // PC of an earlier version, or a point without these data: exactly as before.
  conOra=false;Punti.tieni({film:"v",ambito:a,pos:1,durata:9,finito:false,quando:vero-50});
  vicino((await manda()).v,vero-50-1e9);
})().catch(e=>{console.error(e);process.exitCode=1;});
"""
        r = subprocess.run([shutil.which("node"), "-"], input=js, capture_output=True,
                           text=True, timeout=15, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)

    @unittest.skipUnless(shutil.which("node"), "node missing")
    def test_punti_in_attesa_isolati_per_ambito(self):
        """Same title in two profiles, points of older versions and of an unidentified PC: nothing is relabelled, replayed or lost."""
        pc = (ROOT / "tv/js/pc.js").read_text(encoding="utf-8")
        punti = pc[pc.index("const Punti = {"):pc.index("const Pc = {")]
        js = r"""
const assert=require("node:assert/strict"), dati=new Map(), invii=[], Registro={scrivi(){}};
const Memoria={leggi:k=>dati.get(k)||"",scrivi:(k,v)=>dati.set(k,v)};
const a="a".repeat(64), b="b".repeat(64), VECCHIO=Symbol();
let attivo=a, dopoAmbito, risposta=()=>({ok:true,riprova:[]});
const Pc={sessione:"s1",indirizzo:"pc1",nomeTv:()=>"TV",chiedi:async (_url,body)=>{
  if(body.recupero_ambito_solo) {
    const r=attivo===VECCHIO?{ok:true,riprova:[]}:{ok:true,recupero_ambito:attivo};
    if(dopoAmbito) dopoAmbito();
    return r;
  }
  invii.push(body);return risposta(body);
}};
""" + punti + r"""
const p=(pos,quando,altro)=>({serie:"s",st:1,ep:5,pos,durata:1400,quando,finito:false,...altro});
const restano=()=>Object.values(Punti.leggi());
(async()=>{
  // The key of the previous versions is kept: their queue is read as it is.
  const antico=p(10,1);
  Memoria.scrivi("punti",JSON.stringify({[JSON.stringify([undefined,"s",1,5])]:antico}));
  const nullo=p(20,2,{ambito:null}), inA=p(900,3,{ambito:a}), inB=p(300,4,{ambito:b});
  for(const v of [nullo,inA,inB]) assert.equal(Punti.tieni(v),true);
  assert.deepEqual(restano(),[antico,nullo,inA,inB]);
  // PC of an earlier version: only what was born without a scope.
  attivo=VECCHIO;risposta=()=>({ok:false,riprova:[]});
  await Punti.manda();
  assert.deepEqual(invii.at(-1).voci,[antico]);
  assert.equal("recupero_ambito" in invii.at(-1),false);
  assert.deepEqual(restano(),[antico,nullo,inA,inB]);
  // Profile B: only its point, without saying that others are waiting.
  attivo=b;risposta=()=>({ok:true,riprova:[]});
  await Punti.manda({aperto:true});
  assert.deepEqual(invii.at(-1).voci,[p(300,4)]);
  assert.equal(invii.at(-1).recupero_ambito,b);
  assert.equal(JSON.stringify(invii.at(-1)).includes(a),false);
  assert.deepEqual(restano(),[antico,nullo,inA]);
  // Nothing of B is left: the state of the player still goes, the points do not.
  await Punti.manda({aperto:true});
  assert.deepEqual(invii.at(-1).voci,[]);assert.equal(invii.at(-1).aperto,true);
  const n=invii.length;await Punti.manda();assert.equal(invii.length,n);
  // The profile changes between the question and the upload: the PC refuses, everything stays.
  attivo=a;risposta=(x)=>({ok:false,riprova:x.voci.map((_,i)=>i),recupero_stato:"ambito_diverso"});
  await Punti.manda();
  assert.deepEqual(restano(),[antico,nullo,inA]);
  // Back to A: a newer point taken meanwhile is not dropped by the answer to the old one.
  const nuovo=p(100,9,{ambito:a});
  risposta=()=>{Punti.tieni(nuovo);return {ok:true,riprova:[]};};
  await Punti.manda();
  assert.deepEqual(invii.at(-1).voci,[p(900,3)]);
  assert.deepEqual(restano(),[antico,nullo,nuovo]);
  // Another pairing during the discovery: nothing is sent.
  const m=invii.length;dopoAmbito=()=>{Pc.sessione="s2";};
  await Punti.manda();assert.equal(invii.length,m);
  dopoAmbito=undefined;risposta=()=>({ok:true,riprova:[]});
  await Punti.manda();
  assert.deepEqual(invii.at(-1).voci,[p(100,9)]);   // deliberately further back: the event is what counts
  assert.deepEqual(restano(),[antico,nullo]);
  // Malformed scope: closed.
  for(const x of ["A".repeat(64),7,"",{}]){attivo=x;const q=invii.length;await Punti.manda({aperto:true});assert.equal(invii.length,q);}
  // A PC that cannot identify itself, and no confirmed copy: as before, but never the points of a known scope.
  Punti.tieni(inA);attivo=null;
  await Punti.manda();
  assert.deepEqual(invii.at(-1).voci,[antico,p(20,2)]);
  assert.deepEqual(restano(),[inA]);
  // The limit is per scope: a long offline season in B does not push out A.
  for(let i=0;i<130;i++) Punti.tieni({film:"f"+i,pos:1,durata:2,quando:i,finito:false,ambito:b});
  assert.equal(restano().filter(x=>x.ambito===b).length,100);
  assert.equal(restano().filter(x=>x.ambito===b)[0].film,"f30");
  assert.deepEqual(restano().filter(x=>x.ambito===a),[inA]);
  // Too many scopes: the new one is refused, none of the others is lost.
  for(let i=0;i<8;i++) assert.equal(Punti.tieni(p(1,1,{ambito:String(i).repeat(64)})),true);
  const prima=Memoria.leggi("punti");
  assert.equal(Punti.tieni(p(1,1,{ambito:"c".repeat(64)})),false);
  assert.equal(Memoria.leggi("punti"),prima);
})().catch(e=>{console.error(e);process.exitCode=1;});
"""
        r = subprocess.run([shutil.which("node"), "-"], input=js, capture_output=True,
                           text=True, timeout=15, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_durata_dei_sottotitoli(self):
        def d(*a):
            testo = (ROOT / "tv/js/regole.js").read_text(encoding="utf-8") + f"console.log(Regole.durataSottotitolo({','.join(map(json.dumps, a))}))"
            return int(subprocess.run(["node", "-e", testo], capture_output=True, text=True, check=True).stdout)
        self.assertEqual([d(1200, "Fermo!", 1), d(1200, "Fermo!", 2), d(1200, "Fermo!", 0)], [2200, 3200, 1200])
        self.assertEqual([d(1200, "a" * 45, 1), d(1000, "a" * 300, 1)], [3000, 5000])   # time to read, never for ever

    def test_formato_immagine(self):
        def r(*a):
            testo = (ROOT / "tv/js/regole.js").read_text(encoding="utf-8") + f"console.log(JSON.stringify([Regole.riquadro({','.join(map(json.dumps, a))}).rect,Regole.haBande({a[1]},{a[2]})]))"
            return json.loads(subprocess.run(["node", "-e", testo], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(r("originale", 3840, 1608), [[0, 0, 1920, 1080], True])
        self.assertEqual(r("meta", 1440, 1080), [[156, 0, 1608, 1080], True])
        self.assertEqual(r("allunga", 3840, 2160), [[0, 0, 1920, 1080], False])
        self.assertEqual(r("allunga", 0, 0), [[0, 0, 1920, 1080], True])
        self.assertEqual(r("inventato", 3840, 1608), [[0, 0, 1920, 1080], True])

    def test_mai_un_nome_sbagliato(self):
        tv = [{"index": 3, "extra_info": '{"track_lang":""}'}, {"index": 4, "extra_info": '{"track_lang":"eng"}'}]
        una = [{"lingua": "ita", "titolo": "", "forzati": False, "immagine": False}]
        self.assertEqual(self.nomi(tv, una), [(3, "Traccia 1"), (4, "Inglese")])
        self.assertEqual(self.nomi(tv, None), [(3, "Traccia 1"), (4, "Inglese")])


@unittest.skipUnless(shutil.which("node"), "needs Node")
class SaltiTV(unittest.TestCase):
    """Run the actual TV player with deterministic timers and delayed AVPlay callbacks."""
    def prova(self, codice):
        ambiente = r"""
const assert = require("node:assert/strict");
let prossimoTimer = 0, timers = new Map(), chiamate = [], attivi = [];
globalThis.setTimeout = (f) => { timers.set(++prossimoTimer, f); return prossimoTimer; };
globalThis.clearTimeout = (id) => timers.delete(id);
globalThis.webapis = {avplay:{
  getDuration:()=>1000000,
  seekTo(ms, ok, no) {
    assert.equal(attivi.length, 0, "overlapping AVPlay seek");
    assert.ok(Number.isFinite(ms) && ms >= 0);
    chiamate.push(ms); attivi.push({ok,no});
  }
}};
function timer(p) {const id=p.saltoFra,f=timers.get(id); assert.ok(f,"missing timer");timers.delete(id);f();}
function risposta(ok=true) {const a=attivi.shift();assert.ok(a,"missing seek");(ok?a.ok:a.no)();return a;}
function player(pos=950) {
  const p=Object.create(Player);
  Object.assign(p,{aperto:true,pronto:true,finito:false,errore:"",giro:1,pos,scarto:0,cerca:null,saltoFra:null,saltoInCorso:null,
    video:{diretto:true,durata_secondi:1000,segmenti:[],comandi:{salto:10}},
    salvati:[],chiusure:0,riaperture:0,mostra(){},aggiorna(){},veglia(){},
    salva(){this.salvati.push(this.pos);},chiudi(){this.chiusure++;this.aperto=false;},
    interrotto(){this.riaperture++;}});
  return p;
}
"""
        js = ambiente + "\n" + "\n".join((ROOT / "tv/js" / f).read_text(encoding="utf-8") for f in ("regole.js", "player.js")) + "\n" + codice
        # stdin avoids the Windows CreateProcess command-line length limit.
        r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, encoding="utf-8", timeout=15)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_ambito_di_origine_nel_player(self):
        """The point carries the scope of the playback that started it, also after a technical reopening."""
        self.prova(r"""
const a="a".repeat(64), b="b".repeat(64), tenuti=[];
let video;
globalThis.document={body:{classList:{add(){}}}};
globalThis.$=()=>({hidden:true});
globalThis.Fuoco={attivo(){}};
globalThis.Memoria={leggi:()=>"",scrivi(){}};
globalThis.chi=c=>"film="+c.film; globalThis.corpo=c=>({film:c.film});
globalThis.Punti={tieni(v){tenuti.push(v);},manda:async()=>{},istante:()=>({quando:7,mono:1,avvio:"x"})};
globalThis.Pc={apri:async()=>{},chiedi:async(u)=>u.startsWith("/api/riproduci")?video:{}};
const p=player();
Object.assign(p,{aperto:false,disegna(){},inCorso:()=>true,avvia(){this.pronto=true;},salva:Player.salva});
const v=(altro)=>({sessione:"",durata_secondi:1000,segmenti:[{}],posizione_secondi:50,...altro});
const segna=async(cosa,altro)=>{video=v(altro);await p.apri(cosa,"x",{});p.salva(true);return tenuti.at(-1);};
(async()=>{
  assert.equal((await segna({film:"x"},{recupero_ambito:a})).ambito,a);
  // Another format or quality of the same video, while on the PC the profile changed: still A, never B.
  assert.equal((await segna({film:"x"},{recupero_ambito:b})).ambito,a);
  assert.equal((await segna({film:"x"},{recupero_ambito:null})).ambito,a);
  // Another title is another playback.
  assert.equal((await segna({film:"y"},{recupero_ambito:b})).ambito,b);
  p.aperto=false;
  assert.equal((await segna({film:"y"},{recupero_ambito:a})).ambito,a);
  // Unknown or malformed: said to be unknown, and not completed by a later answer.
  assert.equal((await segna({film:"z"},{recupero_ambito:null})).ambito,null);
  assert.equal((await segna({film:"z"},{recupero_ambito:b})).ambito,null);
  assert.equal((await segna({film:"w"},{recupero_ambito:"B"})).ambito,null);
  assert.equal("ambito" in (await segna({film:"k"},{})),false);   // PC of an earlier version
})().catch(e=>{console.error(e);process.exitCode=1;});
""")

    def test_formato_tv_analisi_condivisa_e_risposte_obsolete(self):
        self.prova(r"""
const richieste = [], risposte = [];
globalThis.chi = c => "film=" + c.film;
globalThis.Pc = {chiedi(url) { richieste.push(url); return new Promise((ok,no) => risposte.push({ok,no})); }};
const dati = {bande:[0,140],larghezza:1920,altezza:1080};
(async () => {
  const p = player(); p.cosa={film:"a"};
  const a=p.leggiBande(), b=p.leggiBande();
  assert.equal(richieste.length,1);
  p.cosa={film:"b"};
  const c=p.leggiBande();
  assert.equal(richieste.length,2);
  risposte[1].ok({bande:[0,0],larghezza:1920,altezza:1080}); await c;
  risposte[0].ok(dati); await Promise.all([a,b]);
  assert.equal(p.bandeDi.chiave,"film=b");
  assert.deepEqual(p.bandeDi.bande,[0,0]);
  p.cosa={film:"c"};
  const d=p.leggiBande(); risposte[2].no(new Error("timeout"));
  assert.equal((await d).larghezza,0);
  const e=p.leggiBande(); risposte[3].ok(dati);
  assert.deepEqual((await e).bande,[0,140]);
  assert.equal(p.bandeDi.chiave,"film=c");
})().catch(e=>{console.error(e);process.exitCode=1;});
""")

    def test_formato_tv_segue_le_proporzioni(self):
        """Same choice, different picture: the TV moves the video only when the proportions change."""
        self.prova(r"""
let formato="meta";
globalThis.Memoria={leggi:()=>formato,scrivi:(k,v)=>{formato=v;}};
const p=player(0), posti=[];
webapis.avplay.setDisplayMethod=()=>{}; webapis.avplay.setDisplayRect=(...r)=>posti.push(r.join());
p.scelte=()=>({}); p.saltate=[];
p.video.misure=[1440,1080];
p.video.misure_nel_tempo=[[0,1440,1080],[100,1920,804],[200,1920,1080]];
(async()=>{
  await p.formato();
  for (const s of [1,50,99,100,150,199,200,300,120]) p.tempo(s);
  assert.deepEqual(posti,["156,0,1608,1080","0,90,1920,900","0,0,1920,1080","0,90,1920,900"]);
  delete p.video.misure_nel_tempo; posti.length=0;
  p.tempo(10); assert.deepEqual(posti,[]);
})().catch(e=>{console.error(e);process.exitCode=1;});
""")

    def test_formato_tv_scelta_recente_e_conversione_ripiego(self):
        self.prova(r"""
let formato="originale";
globalThis.Memoria={leggi:()=>formato,scrivi:(k,v)=>{formato=v;}};
const p=player(); p.convertito=true; p.taglio=""; p.av=()=>{};
let richieste=[], riaperture=[];
p.serveTaglio=()=>new Promise(ok=>richieste.push(ok));
p.riapri=dalPc=>riaperture.push(dalPc);
(async()=>{
  const a=p.formato("allunga"), b=p.formato("originale");
  richieste[1](""); await b; richieste[0]("bande"); await a;
  assert.deepEqual(riaperture,[]);
  const c=p.formato("allunga"); richieste[2]("bande"); await c;
  assert.deepEqual(riaperture,[true]);
  // Explicit crop is not allowed to discard graphical subtitles.
  p.video.disegnato=3;
  const d=p.formato("riempi"); richieste[3]("riempi"); await d;
  assert.deepEqual(riaperture,[true]);
})().catch(e=>{console.error(e);process.exitCode=1;});
""")

    def test_pressioni_durante_seek_callback_prima_del_timer(self):
        self.prova(r"""
const p=player();
p.passo(10);timer(p);assert.deepEqual(chiamate,[960000]);
p.passo(10);assert.equal(p.cerca,970);
risposta();assert.equal(p.cerca,970);assert.equal(p.pos,960);
timer(p);risposta();
assert.deepEqual(chiamate,[960000,970000]);assert.equal(p.pos,970);
assert.equal(p.cerca,null);assert.deepEqual(p.salvati,[970]);
""")

    def test_timer_prima_del_callback_e_callback_duplicato(self):
        self.prova(r"""
const p=player();
p.passo(10);timer(p);
p.passo(10);timer(p);assert.deepEqual(chiamate,[960000]);
const vecchio=risposta();assert.deepEqual(chiamate,[960000,970000]);
vecchio.ok();assert.equal(p.cerca,970);assert.equal(p.pos,960);
risposta();assert.equal(p.pos,970);
assert.equal(p.cerca,null);assert.deepEqual(p.salvati,[970]);
""")

    def test_fine_film_piu_pressioni_non_riavviano(self):
        self.prova(r"""
const p=player(980);
p.passo(10);timer(p);
p.passo(10);risposta();timer(p);
p.passo(10);p.passo(10);risposta();
assert.deepEqual(chiamate,[990000,995000]);
p.tempoFlusso(998000);p.passo(10);p.passo(10);
assert.equal(p.cerca,null);assert.equal(timers.size,0);
p.tempoFlusso(0);assert.equal(p.pos,998);
p.fineFlusso();assert.equal(p.pos,1000);assert.equal(p.chiusure,1);assert.equal(p.riaperture,0);
assert.deepEqual(chiamate,[990000,995000]);
""")

    def test_dieci_secondi_dal_telefono(self):
        """Owner, 29 Dec: +10 from the phone moved the TV by 7, 8 or 11 seconds. The estimate of the PC no longer counts."""
        ascolto = (ROOT / "tv/js/ascolto.js").read_text(encoding="utf-8").replace('"use strict";', "")
        self.prova(ascolto + r"""
Object.assign(globalThis,{Memoria:{leggi:()=>"tv-1"},Pc:{nomeTv:()=>"TV"},App:{versione:()=>"1.8.38"},corpo:()=>({film:"a"})});
const invii=[]; Ascolto.manda=()=>{invii.push(Ascolto.stato(0).video.pos);return Promise.resolve();}; Ascolto.vivo=true;
const p=player(100); p.cosa={film:"a"}; for (const k of ["passo","vai","annullaSalti","tempo","limiteSalto","durata"]) p[k]=Player[k];
Object.assign(Player,p);
// Slow presses, each finished before the next, with an estimate that is late or ahead.
for (const [stima,atteso] of [[107,110],[121,120],[128,130]]) {
  Ascolto.esegui({ordine:"vai",di:10,pos:stima});
  assert.equal(Ascolto.stato(0).video.pos,atteso,"the PC knows at once where the TV is going");
  timer(Player); risposta(); assert.equal(Player.pos,atteso);
}
// Quick presses, also while the TV is still moving.
Ascolto.esegui({ordine:"vai",di:10,pos:131}); Ascolto.esegui({ordine:"vai",di:10,pos:131}); timer(Player);
Ascolto.esegui({ordine:"vai",di:-30,pos:101}); risposta(); timer(Player); risposta();
assert.equal(Player.pos,120);
// A chosen point, and a PC of an earlier version, which sends only the point.
Ascolto.esegui({ordine:"vai",pos:400}); risposta(); assert.equal(Player.pos,400);
assert.deepEqual(chiamate,[110000,120000,130000,150000,120000,400000]);
""")

    def test_comandi_spariscono_anche_dopo_un_salto_lento(self):
        """Owner, 29 Dec: now and then the commands stayed on the screen. Their only chance fell during a slow seek."""
        self.prova(r"""
const attese=new Map(), base=globalThis.setTimeout;
globalThis.setTimeout=(f,ms)=>{const id=base(f);attese.set(id,ms);return id;};
function comandi(p,ms) {const id=p.viaComandi,f=timers.get(id);assert.ok(f,"nobody will hide them any more");assert.equal(attese.get(id),ms);timers.delete(id);f();}
const nuovo=()=>{const p=player(100);Object.assign(p,{mostra:Player.mostra,comandi:false,pannello:false,inPausa:false,disegna(){}});return p;};
let p=nuovo(); p.mostra(); comandi(p,3000); assert.equal(p.comandi,false);
assert.ok(!timers.has(p.viaComandi),"hidden: nothing keeps running");
// The TV is still moving when the time is up.
p=nuovo(); p.passo(10); timer(p); comandi(p,3000); assert.equal(p.comandi,true);
comandi(p,500); assert.equal(p.comandi,true);
risposta(); comandi(p,500); assert.equal(p.comandi,false);
// In pause and with an open panel they stay, then they go away by themselves.
for (const k of ["inPausa","pannello"]) {
  p=nuovo(); p.mostra(); p[k]=true; comandi(p,3000); assert.equal(p.comandi,true);
  p[k]=false; comandi(p,3000); assert.equal(p.comandi,false);
}
// A closed player does not start again.
p=nuovo(); p.mostra(); p.inPausa=true; p.aperto=false; comandi(p,3000); assert.ok(!timers.has(p.viaComandi));
""")

    def test_comandi_degli_altri_player_riprovano(self):
        """A panel open when the time is up must not keep the commands on the phone for ever."""
        android = (ROOT / "android/app/src/main/java/it/mycinema/app/PlayerActivity.kt").read_text(encoding="utf-8").split("private fun mostraComandi()", 1)[1].split("private fun ", 1)[0]
        self.assertRegex(android, r"(?s)do \{\s+delay\(4000\).*comandi = false\)\s+\} while \(stato\.comandi && player\.playWhenReady")
        iphone = (ROOT / "ios/MyCinema/Player.swift").read_text(encoding="utf-8").split(".task(id: ultimo)", 1)[1][:500]
        self.assertRegex(iphone, r"(?s)while visibili \{.*Task\.sleep.*if Task\.isCancelled \{ return \}.*visibili = false")

    def test_gli_altri_player_sommano_al_punto_vero(self):
        for percorso, atteso in (("android/app/src/main/java/it/mycinema/app/PlayerActivity.kt", 'posizione() + o.optDouble("di", 0.0)'),
                                 ("ios/MyCinema/Player.swift", 'pos + o.num("di")'), ("ui_web/app.js", '"salta:" + Math.round(o.di)')):
            with self.subTest(percorso):
                self.assertIn(atteso, (ROOT / percorso).read_text(encoding="utf-8"))

    def test_fine_con_salto_pendente_e_nuovo_video(self):
        self.prova(r"""
const p=player(980);
p.passo(10);timer(p);p.passo(10);
const t=timers.get(p.saltoFra);
p.fineFlusso();risposta();t();
assert.equal(p.pos,1000);assert.equal(p.chiusure,1);assert.equal(p.riaperture,0);
assert.deepEqual(chiamate,[990000]);
const q=player(500);
q.passo(10);timer(q);q.passo(10);const u=timers.get(q.saltoFra);
q.annullaSalti();q.giro++;q.pos=30;
risposta();u();
assert.equal(q.pos,30);assert.equal(q.cerca,null);
assert.deepEqual(chiamate,[990000,510000]);
""")

    def test_zero_voluto_valori_non_validi_ed_errore_seek(self):
        self.prova(r"""
const p=player(990);
for(const s of [null,undefined,NaN,Infinity,"0"]) p.vai(s);
assert.deepEqual(chiamate,[]);
p.vai(0);risposta();p.tempoFlusso(0);
assert.deepEqual(chiamate,[0]);assert.equal(p.pos,0);
p.passo(10);timer(p);p.passo(10);timer(p);risposta(false);
assert.deepEqual(chiamate,[0,10000,20000]);risposta();
assert.equal(p.pos,20);assert.equal(p.cerca,null);
""")

    def test_durata_avplay_e_fine_episodio(self):
        self.prova(r"""
const p=player(970);webapis.avplay.getDuration=()=>980000;
p.passo(10);timer(p);risposta();assert.deepEqual(chiamate,[975000]);
p.tempoFlusso(978000);p.passo(10);assert.equal(timers.size,0);
p.video.prossimo={st:1,ep:2};p.fineFlusso();p.fineFlusso();
assert.equal(p.finito,true);assert.equal(p.chiusure,0);assert.equal(p.offriProssimo,true);
assert.equal(p.pos,1000);assert.deepEqual(p.salvati,[975,1000]);
const q=player(500);q.fineFlusso();assert.equal(q.riaperture,1);assert.equal(q.chiusure,0);
""")


@unittest.skipUnless(shutil.which("node"), "needs Node")
class ArrestoTV(unittest.TestCase):
    def test_invia_identita_del_preavviso_visibile(self):
        app = (ROOT / "tv" / "js" / "app.js").read_text(encoding="utf-8")
        a = app.index("  async arrestoManda(")
        b = app.index("  guardaDopo()", a)
        js = r"""
const assert = require("node:assert/strict");
const tr = x => x, esc = x => x, pulsante = (nome, dati) => dati;
const inviati = [];
let risposta = {ok:true,arresto:{id:"primo",azione:"spegni",fra:60}};
const Pc = {chiedi:async (_url, dati)=>{inviati.push(dati);return risposta;}};
const App = {spegne:"spegni",via(){},finestra(html){this.html=html;},avviso(t){this.messaggio=t;},
""" + app[a:b] + r"""
};
(async()=>{
  await App.arrestoManda(false);
  assert.match(App.html,/data-arresto="primo"/);
  risposta = {ok:false,errore:"Scaduto"};
  await App.arrestoNo({dataset:{arresto:"primo"}});
  assert.equal(inviati.at(-1).id_arresto,"primo");
  assert.equal(App.messaggio,"Scaduto");
  risposta = {ok:false,errore:"Gia in corso",arresto:{id:"secondo",azione:"sospendi",fra:15}};
  App.spegne="spegni"; await App.arrestoManda(false);
  assert.match(App.html,/data-arresto="secondo"/);
  assert.match(App.html,/Gia in corso/);
  assert.ok(!App.html.includes("fatto_spegni"));
  risposta = {ok:true}; await App.arrestoNo({dataset:{arresto:"secondo"}});
  assert.equal(inviati.at(-1).id_arresto,"secondo");
  await App.arrestoNo({dataset:{}});
  assert.ok(!("id_arresto" in inviati.at(-1)));
})().catch(e=>{console.error(e);process.exitCode=1;});
"""
        r = subprocess.run([shutil.which("node"), "-"], input=js, capture_output=True, text=True, timeout=15, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)


@unittest.skipUnless(shutil.which("node"), "needs Node")
class AvvisiFileTV(unittest.TestCase):
    def test_solo_avviso_nuovo_per_pc(self):
        app = (ROOT / "tv" / "js" / "app.js").read_text(encoding="utf-8")
        a = app.index("  avvisoFile(")
        b = app.index("  /** Dopo un video", a)
        js = r"""
const assert = require("node:assert/strict");
const dati = new Map(), Pc = {indirizzo:"pc1"};
const Memoria = {leggi:k=>dati.get(k),scrivi:(k,v)=>dati.set(k,v)};
const App = {mostrati:[],avviso(t){this.mostrati.push(t);},
""" + app[a:b] + r"""
};
App.avvisoFile(null);
App.avvisoFile({id:12,testo:"Manca A"});
App.avvisoFile({id:12,testo:"Manca A"});
App.avvisoFile({id:11,testo:"Vecchio"});
assert.deepEqual(App.mostrati,["Manca A"]);
Pc.indirizzo="pc2"; App.avvisoFile({id:12,testo:"Altro PC"});
assert.deepEqual(App.mostrati,["Manca A","Altro PC"]);
"""
        r = subprocess.run([shutil.which("node"), "-"], input=js, capture_output=True, text=True, timeout=15, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)


@unittest.skipUnless(shutil.which("node"), "needs Node")
class ContinuaTV(unittest.TestCase):
    def test_proposta_film_risposta_vecchia_e_coda_svuotata(self):
        app = (ROOT / "tv" / "js" / "app.js").read_text(encoding="utf-8")
        funzione = app[app.index("  async filmDopo("):app.index("  /** Un'azione già scritta", app.index("  async filmDopo("))]
        js = r"""
const assert=require("node:assert/strict");
const Player={giro:1,aperto:false};
let richieste=[],risposte=[],modali=[];
const Pc={chiedi:p=>{richieste.push(p);return new Promise(r=>risposte.push(r));}};
const $=()=>null,tr=x=>x,esc=x=>x,pulsante=x=>x,segno=x=>x;
const App={finestra(html){modali.push(html)}, """ + funzione + r"""};
(async()=>{
  const prima=App.filmDopo("fine1");
  Player.giro=3;
  risposte.shift()({film:"vecchio",titolo:"Vecchio"});await prima;
  assert.equal(modali.length,0);
  const a=App.filmDopo("fine2"), b=App.filmDopo("fine2");
  risposte.pop()({});await b;
  risposte.shift()({film:"vecchio",titolo:"Vecchio"});await a;
  assert.equal(modali.length,0);
  const c=App.filmDopo("fine2");risposte.shift()({film:"nuovo",titolo:"Nuovo"});await c;
  assert.equal(modali.length,1);assert.equal(App.dopo.film,"nuovo");
  Player.aperto=true;const d=App.filmDopo("fine2");risposte.shift()({film:"altro"});await d;assert.equal(modali.length,1);assert.equal(richieste.length,5);
})().catch(e=>{console.error(e);process.exitCode=1;});
"""
        r = subprocess.run([shutil.which("node"), "-"], input=js, capture_output=True, text=True, timeout=15, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_anteprime_non_pronte_riprova_limitata_durante_seek(self):
        app = (ROOT / "tv" / "js" / "player.js").read_text(encoding="utf-8")
        funzione = app[app.index("  async leggiAnteprime("):app.index("  battito(giro)")]
        js = r"""
const assert = require("node:assert/strict");
let ora=100, richieste=[], risposte=[];
Date.now=()=>ora;
const chi=x=>x.film, Pc={chiedi:x=>{richieste.push(x);return new Promise(r=>risposte.push(r));}, media:x=>x};
const Regole={anteprima:()=>({x:0,y:0,foglio:0})};
const Player={aperto:true,giro:1,cosa:{film:"f1"},
""" + funzione + r"""
};
(async()=>{
const a=Player.leggiAnteprime(1);
assert.equal(Player.immagine(20),""); assert.equal(richieste.length,1);
risposte.shift()({}); await a;
ora+=14999; Player.immagine(20); assert.equal(richieste.length,1);
ora++; const b=Player.leggiAnteprime(1);
Player.giro=2; Player.cosa={film:"f2"};
const c=Player.leggiAnteprime(2);
risposte.shift()({fogli:1}); await b; assert.equal(Player.anteprime,null);
risposte.shift()({fogli:2,largo:20,alto:10,colonne:10}); await c;
assert.match(Player.immagine(20),/f2&n=0/);
ora+=30000; Player.immagine(20); assert.equal(richieste.length,3);
Player.aperto=false; Player.giro=3; await Player.leggiAnteprime(3);
assert.equal(richieste.length,3);
})().catch(e=>{console.error(e);process.exitCode=1;});
"""
        r = subprocess.run([shutil.which("node"), "-"], input=js, capture_output=True, text=True, timeout=15, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_menu_nascondi_annulla_senza_scritture_storico(self):
        app = (ROOT / "tv" / "js" / "app.js").read_text(encoding="utf-8")
        a = app.index("  altro(e) {")
        b = app.index("  async sonoQui()", a)
        js = r"""
const assert = require("node:assert/strict");
let lungo = false;
const richieste = [], Pc = {chiedi:async (url, corpo)=>{richieste.push([url,corpo]);return {ok:true,annulla:"token"};}};
const tr = x=>x, esc=x=>x, pulsante=(x,y)=>x+y;
const App = {finestra(x){this.menu=x;}, via(){}, async riletti(){this.aggiornata=true;}, avviso(x){throw Error(x);},
""" + app[a:b] + r"""
};
(async()=>{
const cosa = {film:"f"};
App.altro({dataset:{altro:JSON.stringify({continua:true,cosa,sigla:"Film"})}});
assert.match(App.menu,/nascondi_continua/);
lungo=true; await App.nascondiContinua(); assert.equal(richieste.length,0);
lungo=false; await App.nascondiContinua();
assert.match(App.menu,/annullaContinua/); assert.equal(App.aggiornata,true);
await App.annullaContinua();
assert.deepEqual(richieste,[["/api/continua",{film:"f"}],["/api/continua",{film:"f",annulla:"token"}]]);
})().catch(e=>{console.error(e);process.exitCode=1;});
"""
        r = subprocess.run([shutil.which("node"), "-"], input=js, capture_output=True, text=True, timeout=15, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)


class Pacchetto(unittest.TestCase):
    def test_stesse_chiavi_nelle_due_lingue(self):
        testo = (ROOT / "tv" / "js" / "testi.js").read_text(encoding="utf-8")
        it, en = re.search(r"  it: \{(.*?)\n?  en: \{", testo, re.S).group(1), re.search(r"  en: \{(.*?)\};", testo, re.S).group(1)
        chiavi = lambda t: re.findall(r"(?:^|[,{]\s)\s*(\w+): \"", "{ " + t.strip())   # noqa: E731
        self.assertEqual(chiavi(it), chiavi(en))
        usate = set()
        for f in (ROOT / "tv" / "js").glob("*.js"):
            usate |= set(re.findall(r'\btr\("(\w+)"[,)]', f.read_text(encoding="utf-8")))
        self.assertGreater(len(usate), 40)
        self.assertEqual(usate - set(chiavi(it)), set())

    def test_numero_sempre_crescente(self):
        versioni = ["1.8.0-beta.9", "1.8.0-beta.29", "1.8.0-rc.1", "1.8.0", "1.8.1-beta.1", "1.8.1", "1.9.0-beta.1", "2.0.0"]
        numeri = [tuple(map(int, pacchetto_tv.numero(v).split("."))) for v in versioni]
        self.assertEqual(numeri, sorted(set(numeri)))
        self.assertTrue(all(n[2] < 65536 for n in numeri))

    def test_icona_nuova_nome_nuovo(self):
        """The TV keeps the picture it knows for a file name: a new icon needs a new name, here and in config.xml."""
        import hashlib
        self.assertIn('<icon src="icona-cinefresh.png"/>', (ROOT / "tv" / "config.xml").read_text(encoding="utf-8"))
        self.assertEqual(hashlib.sha256((ROOT / "tv" / "icona-cinefresh.png").read_bytes()).hexdigest(), "c0f66fb97bb2684827b4448b1f277acd105287b7f5c919f7fddf45360c9489e4")

    def test_zip(self):
        with tempfile.TemporaryDirectory() as d:
            pacchetto_tv.principale(d)
            file, = Path(d).iterdir()
            with zipfile.ZipFile(file) as z:
                self.assertEqual(sorted(z.namelist()), ["INSTALLA.cmd", "ISTRUZIONI.txt", "MyCinema.wgt"])
                self.assertNotIn(b"\n", z.read("INSTALLA.cmd").replace(b"\r\n", b""))
                z.read("INSTALLA.cmd").decode("ascii")
                app = zipfile.ZipFile(io.BytesIO(z.read("MyCinema.wgt")))
        nomi = set(app.namelist())
        self.assertFalse([n for n in nomi if n.startswith("pacchetto")])
        pagina = app.read("index.html").decode()
        citati = {x for x in re.findall(r'(?:src|href)="([^"$]+)"', pagina)}
        self.assertEqual(citati - nomi, set())
        self.assertNotRegex(pagina, r"https?://")
        w = ET.fromstring(app.read("config.xml"))
        ns = {"w": "http://www.w3.org/ns/widgets", "t": "http://tizen.org/ns/widgets"}
        versione = re.search(r'VERSIONE = "([^"]+)"', (ROOT / "core" / "versione.py").read_text(encoding="utf-8")).group(1)
        self.assertEqual(w.get("version"), pacchetto_tv.numero(versione))
        a = w.find("t:application", ns)
        self.assertRegex(a.get("id"), r"^[A-Za-z0-9]{10}\.\w+$")
        self.assertEqual(a.get("package"), a.get("id").split(".")[0])
        self.assertIn(w.find("w:content", ns).get("src"), nomi)


class Richieste(unittest.TestCase):
    def test_il_pc_accetta_ogni_parametro_del_player(self):
        """A parameter the PC does not know is refused, and the TV would silently go back to the plain video."""
        import re
        riga = next(r for r in (ROOT / "tv/js/player.js").read_text(encoding="utf-8").split("\n") if "/api/riproduci?" in r)
        ammessi = next(r for r in (ROOT / "core/ui_web.py").read_text(encoding="utf-8").split("\n") if '"converti", "taglio"' in r)
        chiesti = set(re.findall(r'"&(\w+)=', riga))
        self.assertLessEqual({"sottotitolo", "voci", "taglio"}, chiesti)
        self.assertLessEqual(chiesti, set(re.findall(r'"(\w+)"', ammessi)))


if __name__ == "__main__":
    unittest.main()
