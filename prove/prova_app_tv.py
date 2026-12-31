"""The Samsung TV app driven with the remote control: real PC server, real files, headless Chrome as the TV engine.

Only the Samsung functions (AVPlay, network, screen saver) are simulated: the simulated player reads the file from the PC
with the address the app gives it and moves the clock. Picture, sound and HDR can only be tried on a real TV.
Usage: python prove/prova_app_tv.py [folder of the screenshots]"""
import base64
import json
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "prove")]
from esplora_app import Browser, trova_browser   # noqa: E402
from prova_telefono_android import Fallita, Prova   # noqa: E402
from prove_app_tv import SOVRAPPOSIZIONI_TV, sovrapposizioni_valide   # noqa: E402

TASTI = {"sinistra": 37, "su": 38, "destra": 39, "giu": 40, "ok": 13, "indietro": 10009, "playpausa": 10252, "stop": 413, "pausa": 19, "avanti": 417, "indietroveloce": 412}
TV = r"""
if (location.protocol === 'file:') {
  const S = window.SIM = { ip: '127.0.0.9', stato: 'NONE', ms: 0, durata: 120000, velocita: 1, aperti: [], salti: [], tracce: [], uscita: 0, salvaschermo: [], rotto: 0 };
  window.tizen = { application: { getAppInfo: () => ({ version: '1.8.29' }), getCurrentApplication: () => ({ exit: () => { S.uscita++; } }) }, tvinputdevice: { registerKey() {} } };
  let ascolta = {}, orologio;
  const serve = (...stati) => { if (!stati.includes(S.stato)) throw new Error('InvalidStateError in ' + S.stato); };
  window.webapis = {
    network: { getIp: () => S.ip }, productinfo: { getRealModel: () => 'UE50U8090F' },
    appcommon: { AppCommonScreenSaverState: { SCREEN_SAVER_OFF: 0, SCREEN_SAVER_ON: 1 }, setScreenSaver: (v) => S.salvaschermo.push(v) },
    avplay: {
      open(u) { serve('NONE'); S.url = u; S.aperti.push(u); S.stato = 'IDLE'; S.ms = 0; },
      close() { clearInterval(orologio); S.stato = 'NONE'; }, stop() { clearInterval(orologio); if (S.stato !== 'NONE') S.stato = 'IDLE'; },
      setDisplayRect(...r) { serve('IDLE', 'READY', 'PLAYING', 'PAUSED'); if (r.some((x) => x < 0) || r[2] > 1920 || r[3] > 1080) throw new Error('InvalidValuesError'); S.rect = r; }, setDisplayMethod(m) { S.modo = m; }, setListener(l) { ascolta = l; },
      prepareAsync(ok, no) { serve('IDLE'); const x = new XMLHttpRequest(); x.open('GET', S.url); fetch(S.url, { headers: { Range: 'bytes=0-99' }, mode: 'no-cors' }).then(() => { if (S.rotto) { S.rotto--; no('PLAYER_ERROR_NOT_SUPPORTED_FILE'); } else { S.stato = 'READY'; ok(); } }, no); },
      getDuration: () => S.durata,
      play() { serve('READY', 'PAUSED'); S.stato = 'PLAYING'; clearInterval(orologio); orologio = setInterval(() => { S.ms = Math.min(S.durata, S.ms + 200 * S.velocita); ascolta.oncurrentplaytime(S.ms); if (S.ms >= S.durata) { clearInterval(orologio); ascolta.onstreamcompleted(); } }, 200); },
      pause() { serve('PLAYING'); S.stato = 'PAUSED'; clearInterval(orologio); },
      seekTo(ms, ok) { serve('IDLE', 'READY', 'PLAYING', 'PAUSED'); S.salti.push(ms); setTimeout(() => { S.ms = ms; ok(); }, 50); },
      getTotalTrackInfo: () => [{ index: 0, type: 'VIDEO', extra_info: '{}' }, { index: 1, type: 'AUDIO', extra_info: '{"language":"eng","channels":"2"}' }, { index: 2, type: 'AUDIO', extra_info: '{"language":"ita","channels":"6"}' }, { index: 3, type: 'TEXT', extra_info: '{"track_lang":""}' }],
      getCurrentStreamInfo: () => [{ index: 1, type: 'AUDIO' }], setSelectTrack(t, i) { serve('PLAYING', 'PAUSED'); S.tracce.push([t, i]); }, setSilentSubtitle(v) { S.muti = v; }, setSubtitlePosition(ms) { serve('PLAYING', 'PAUSED'); S.anticipo = ms; },
      suspend() { S.sospeso = true; }, restore() { S.sospeso = false; },
    } };
  S.fine = () => { clearInterval(orologio); ascolta.onstreamcompleted(); };
  S.sottotitolo = (t) => ascolta.onsubtitlechange(3000, t);
}
"""


class App(Prova):
    def __init__(self, cartella):
        super().__init__(None, cartella)
        self.cartella = Path(cartella)
        self.cartella.mkdir(parents=True, exist_ok=True)
        self.b = Browser(trova_browser())
        self.b.comando("Page.addScriptToEvaluateOnNewDocument", source=TV)
        self.b.comando("Emulation.setDeviceMetricsOverride", width=1920, height=1080, deviceScaleFactor=1, mobile=False)

    def video_veri(self):
        super().video_veri()
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x268:r=24:d=60,pad=640:360:0:46:black", "-f", "lavfi", "-i", "sine=440:d=60",
                        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-g", "48", "-c:a", "aac",
                        str(Path(self.casa, "libreria", "Film", "L'Incredibile Hulk - The Incredible Hulk (2008).mkv"))], check=True)
        # One episode carries its opening as a chapter, as many real files do.
        episodio = next(Path(self.casa, "libreria", "Serie TV").rglob("*S01E05*.mkv"))
        capitoli, nuovo = Path(self.casa, "capitoli.txt"), episodio.with_suffix(".tmp.mkv")
        capitoli.write_text(";FFMETADATA1\n[CHAPTER]\nTIMEBASE=1/1\nSTART=1\nEND=30\ntitle=Opening\n", encoding="utf-8")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", "3", "-i", str(episodio), "-i", str(capitoli), "-map", "0", "-map_metadata", "1", "-map_chapters", "1", "-c", "copy", str(nuovo)], check=True)
        nuovo.replace(episodio)

    # ---------------------------------------------------------------- the remote and what the screen shows
    def premi(self, *tasti, volte=1, tenuto=False):
        for tasto in tasti * volte:
            codice = TASTI[tasto]
            # Samsung codes such as 10009 have no name in Chrome: the page only looks at keyCode.
            for tipo in ("keydown",) if tenuto else ("keydown", "keyup"):
                self.b.js(f"const e=new KeyboardEvent('{tipo}',{{keyCode:{codice},repeat:{str(tenuto).lower()},bubbles:true,cancelable:true}});(document.activeElement||document.body).dispatchEvent(e)")
            time.sleep(.06)

    def attendi(self, condizione, cosa=None, secondi=15):
        fine = time.monotonic() + secondi
        while time.monotonic() < fine:
            if self.b.js(f"return Boolean({condizione})"):
                return
            time.sleep(.1)
        self.foto("fallita")
        raise Fallita((cosa or condizione) + " | screen: " + self.b.js("return document.body.innerText.slice(0,400)") + " | focus: " + self.fuoco() + " | " + self.b.js("return JSON.stringify([Player.pronto,Player.errore,Player.taglio,Player.video&&Player.video.misure,Player.pannello,Player.comandi,SIM.stato,(SIM.url||\"\").slice(0,90),Memoria.leggi(\"formato\")])"))

    def testo(self, *testi, secondi=15):
        for t in testi:
            self.attendi(f"document.body?.innerText.includes({json.dumps(t)})", f"text {t!r}", secondi)

    def fuoco(self):
        return self.b.js("const a=document.activeElement;return a?(a.getAttribute('aria-label')||a.innerText||a.id||a.tagName):''")

    def verifica(self, vero, cosa):
        if not vero:
            self.foto("fallita")
            raise Fallita(f"{cosa} | focus: {self.fuoco()} | SIM: {self.b.js('return JSON.stringify(SIM)')}")

    def arriva(self, testo, tasto, massimo=30):
        """Moves in one direction until the focus is on the wanted item."""
        for _ in range(massimo):
            if testo in self.fuoco():
                return
            self.premi(tasto)
        raise Fallita(f"{testo!r} not reached with {tasto}: focus on {self.fuoco()!r}")

    def menu(self, voce):
        self.attendi("Fuoco.attivo()")
        for _ in range(30):
            if self.b.js("return Boolean(document.activeElement.closest('#menu'))"):
                break
            self.premi("sinistra")
        self.premi("su", volte=7)
        self.arriva(voce, "giu", 7)

    def foto(self, nome):
        (self.cartella / f"{nome}.png").write_bytes(base64.b64decode(self.b.comando("Page.captureScreenshot", format="png")["data"]))

    def sul_pc(self, percorso, corpo):
        base, chiave = self.pc.base.split("/?")
        r = urllib.request.Request(f"{base}{percorso}?{chiave}", json.dumps(corpo).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(r, timeout=20) as f:
            return json.load(f)

    def richieste(self):
        base, chiave = self.pc.base.split("/?")
        with urllib.request.urlopen(f"{base}/api/pagina?nome=telefono_web&{chiave}", timeout=20) as f:
            return json.load(f)["tv"]

    def avvia(self):
        self.b.comando("Page.navigate", url=(ROOT / "tv" / "index.html").as_uri())
        self.attendi("typeof App==='object'&&document.querySelector('#foglio').innerHTML")
        self.b.js("document.querySelector('#av').style.display='none';document.documentElement.style.background='#345'")   # where the TV shows the video

    # ---------------------------------------------------------------- the steps
    def collegamento(self):
        self.avvia()
        self.attendi("document.querySelector('.codice')", "PC found by itself and code shown", 30)
        self.foto("1-codice")
        codice, richiesta = self.b.js("return document.querySelector('.codice').innerText"), self.richieste()
        self.verifica([r["codice"] for r in richiesta] == [codice] and "UE50U8090F" in richiesta[0]["nome"], f"same code on PC and TV: {codice} {richiesta}")
        self.sul_pc("/api/fai", {"azione": "telefono_tv", "codice": codice, "consenti": False})
        self.testo("refused")
        self.premi("ok")
        self.attendi("document.querySelector('.codice')", secondi=30)
        self.sul_pc("/api/fai", {"azione": "telefono_tv", "codice": self.b.js("return document.querySelector('.codice').innerText"), "consenti": True})
        self.testo("Thor", secondi=30)
        self.verifica(not self.richieste(), "no request left on the PC")
        self.foto("2-home")

    def riavvio(self):
        self.avvia()
        self.testo("Thor", secondi=30)

    def pc_riavviato(self):
        """MyCinema restarted while the app stays open: the old address of the videos is no longer good."""
        vecchio = self.b.js("return Pc.biglietto")
        self.spegni()
        self.b.js("App.home=null;App.disegna()")
        self.testo("not responding", "Retry")
        self.accendi()
        self.premi("ok")
        self.testo("Thor", secondi=30)
        self.verifica(self.b.js("return Pc.biglietto") not in ("", vecchio), "new ticket")

    def film(self):
        self.menu("Movies")
        self.foto("3-menu")
        self.premi("ok")
        self.attendi("document.querySelector('.griglia')")
        self.foto("4-film")
        self.arriva("Thor", "destra")
        self.premi("ok")
        self.testo("Watch")
        self.foto("5-scheda-film")
        self.premi("ok")
        self.attendi("SIM.stato==='PLAYING'", "the movie plays")
        self.verifica("/api/scarica?" in self.b.js("return SIM.url") and "b=" in self.b.js("return SIM.url"), "original file from the PC")
        self.verifica(self.b.js("return SIM.salvaschermo[0]") == 0, "screen saver off")
        self.foto("6-player")
        self.premi("ok")
        self.verifica(self.b.js("return SIM.stato") == "PAUSED", "OK pauses")
        self.premi("playpausa")
        self.verifica(self.b.js("return SIM.stato") == "PLAYING", "the media key resumes")

    def sovrapposizioni_player(self):
        self.b.js("Player.mostra()")
        self.attendi("Player.comandi&&document.querySelector('.p-centro')")
        # Exercise simultaneous preview/buffering/controls without moving the real playback clock.
        r = self.b.js(SOVRAPPOSIZIONI_TV)
        self.verifica(sovrapposizioni_valide(r), f"TV preview and buffering never cover the controls/subtitles: {r}")

    def comandi(self):
        self.sovrapposizioni_player()
        self.premi("avanti", volte=4)
        self.attendi("SIM.salti.length===1", "four presses, one jump")
        self.verifica(39000 < self.b.js("return SIM.salti[0]") < 50000, "forty seconds forward")
        self.premi("indietro")   # commands away: from here the arrows move the point, and add up
        self.attendi("!document.querySelector('.p-basso')")
        prima, salti = self.b.js("return Player.pos"), self.b.js("return SIM.salti.length")
        self.premi("destra", volte=3)
        self.testo("+30 s")
        self.verifica("Position" in self.fuoco(), "the arrows leave the focus on the bar")
        self.foto("6b-salto")
        self.attendi(f"SIM.salti.length==={salti + 1}", "three presses, one jump")
        self.verifica(28 < self.b.js("return SIM.salti.at(-1)") / 1000 - prima < 33, "thirty seconds forward")
        self.attendi("Player.cerca===null&&document.querySelector('#p-salto').hidden", "no more jump on screen")
        self.premi("sinistra", volte=3)
        self.testo("−30 s")
        self.premi("ok")   # goes at once
        self.attendi(f"SIM.salti.length==={salti + 2}")
        self.attendi("Player.cerca===null")
        self.premi("su")
        self.verifica("Pause" in self.fuoco(), "from the bar up to the buttons")
        self.premi("giu")
        self.verifica("Position" in self.fuoco(), "from the buttons down to the bar")
        self.premi("su", "ok")   # pause, so that the commands stay
        self.arriva("Audio and subtitles", "giu")
        self.premi("ok")
        self.testo("Italian · 5.1", "English · Stereo")
        self.foto("7-audio")
        self.arriva("Italian", "giu")
        self.premi("ok")
        self.verifica(self.b.js("return SIM.tracce.at(-1).join()") == "AUDIO,2", "Italian audio")
        self.arriva("Off", "giu")
        self.premi("giu", "ok")
        self.verifica(self.b.js("return SIM.tracce.at(-1).join()") == "TEXT,3", "subtitles on")
        self.b.js("SIM.sottotitolo('<i>First line</i><br>second')")
        self.verifica(self.b.js("return document.querySelector('#p-sub').innerText") == "First line\nsecond", "clean subtitle")
        # Bigger, later, earlier: on the screen at once, and the PC remembers the shift for this file.
        self.b.js("Player.premi('m-2');Player.premi('sub-dopo');Player.premi('sub-dopo')")
        self.testo("Subtitle size", "+1 s")
        self.foto("7b-sottotitoli-scelte")
        self.b.js("Player.inPausa=false;clearTimeout(Player.viaSub);Player.testoSub='';Player.aggiorna();SIM.sottotitolo('Late')")
        self.verifica(self.b.js("return document.querySelector('#p-sub').innerText") == "", "not yet")
        time.sleep(1.3)
        self.verifica(self.b.js("return document.querySelector('#p-sub').innerText+getComputedStyle(document.querySelector('#p-sub')).fontSize") == "Late70px", "a second later, larger")
        self.verifica(self.b.js(f"return (await Pc.chiedi('/api/riproduci?'+chi(Player.cosa)+'&dispositivo='+Regole.DISPOSITIVO)).comandi.sottotitoli_scarto") == 1, "remembered by the PC")
        self.b.js("for(let i=0;i<4;i++)Player.premi('sub-prima')")
        self.verifica(self.b.js("return SIM.anticipo") == -1000, "earlier: asked to the TV")
        self.b.js("Player.premi('sub-dopo');Player.premi('sub-dopo');Player.premi('m-1');Player.inPausa=true;SIM.sottotitolo('<i>First line</i><br>second')")
        self.premi("indietro")
        self.foto("8-sottotitoli")
        self.b.js("Player.video.tracce.video={larghezza:3840,altezza:1608};Player.bandeDi={chiave:chi(Player.cosa),bande:[0,0],larghezza:3840,altezza:1608}")   # a wide movie
        self.arriva("Picture format", "destra")
        self.premi("ok")
        self.testo("Stretch a little")
        self.premi("giu", "ok")
        self.verifica(self.b.js("return SIM.rect.join()+SIM.modo") == "0,90,1920,900PLAYER_DISPLAY_MODE_FULL_SCREEN", "a third of the bars gone")
        self.foto("8b-formato")
        self.premi("giu", "ok")
        self.verifica(self.b.js("return SIM.rect.join()") == "0,0,1920,1080", "no bars")
        self.premi("su", "su", "ok")
        self.verifica("LETTER_BOX" in self.b.js("return SIM.modo"), "original again")
        self.premi("indietro")
        self.premi("playpausa")

    def bande(self):
        """Black bars inside the video: the PC hides them without encoding again, same point, audio and subtitles."""
        self.premi("indietro")
        self.attendi("document.querySelector('.griglia')")
        self.arriva("Hulk", "sinistra")
        self.premi("ok")
        self.testo("Watch")
        self.premi("ok")
        self.attendi("SIM.stato==='PLAYING'")
        self.premi("playpausa")
        self.arriva("Audio and subtitles", "giu")
        self.arriva("Picture format", "destra")
        self.premi("ok")
        self.testo("Fill, cutting the edges")
        self.b.js("SIM.velocita=0")
        for passo, misure, rect in ((2, [640, 268], "0,0,1920,1080"), (1, [480, 268], "0,0,1920,1080")):
            self.premi("giu", volte=passo)
            self.premi("ok")
            self.attendi(f"Player.pronto&&Player.video.misure&&Player.video.misure.join()==='{misure[0]},{misure[1]}'", f"picture without bars {misure}", 40)
            self.verifica(self.b.js("return SIM.rect.join()") == rect and "flusso.m3u8" in self.b.js("return SIM.url"), "drawn on the full screen from the PC stream")
            self.verifica(self.b.js("const u=new URL(SIM.url),l=await(await fetch(u)).text(),p=l.split('\\n').find(x=>x.startsWith('/api')),r=await fetch(u.origin+p);return r.status===200&&(await r.arrayBuffer()).byteLength>1000&&l.includes('ENDLIST')"), "list and first piece")
            self.foto("8c-senza-bande")
            self.premi("playpausa")
            self.arriva("Audio and subtitles", "giu")
            self.arriva("Picture format", "destra")
            self.premi("ok")
        self.premi("su", volte=4)
        self.premi("ok")
        self.attendi("Player.pronto&&!Player.video.misure&&SIM.url.includes('/api/scarica')", "original file again", 30)
        self.b.js("SIM.velocita=1")
        self.premi("stop")
        self.attendi("!Player.aperto")

    def ripresa(self):
        # The film stays paused here for a while and goes on elsewhere: closing it must not cover the newer point.
        self.premi("pausa")
        vecchio = self.punto("Thor", 39)
        ora = time.time()
        self.sul_pc("/api/posizioni", {"adesso": ora, "dispositivo": "PC", "voci": [{"film": self.b.js("return Player.cosa.film"), "pos": 70, "durata": 240, "quando": ora}]})
        time.sleep(11)   # one automatic save of the TV
        self.premi("stop")
        self.attendi("!Player.aperto&&SIM.stato==='NONE'")
        self.verifica(self.punto("Thor", vecchio) == 70, "the newer point of the PC stays")
        self.testo("Resume 1:10")
        self.b.js(f"await Pc.chiedi('/api/posizioni',{{adesso:Date.now()/1000,dispositivo:'PC',voci:[{{film:'thor2011',pos:{vecchio},durata:240,quando:Date.now()/1000}}]}});App.riletti()")
        self.testo("Resume 0:")
        self.verifica("Resume" in self.fuoco(), "focus back on the main button")
        salti = self.b.js("return SIM.salti.length")
        self.premi("ok")
        self.attendi(f"SIM.stato==='PLAYING'&&SIM.salti.length>{salti}&&SIM.salti.at(-1)>39000", "it starts from the point on the PC")
        self.b.js("SIM.durata=240000;SIM.velocita=60")
        self.attendi("!Player.aperto", "a finished movie closes by itself", 30)
        self.b.js("SIM.velocita=1;SIM.durata=120000")
        self.testo("Mark as unwatched")

    def serie(self):
        self.premi("indietro", "indietro")
        self.attendi("App.pila[0]==='home'&&document.querySelector('.riga')")
        self.menu("TV Shows")
        self.premi("ok")
        self.attendi("document.querySelector('.griglia')")
        self.premi("ok")
        self.testo("S01E04", "Watched")
        self.premi("giu", volte=8)   # a long page: every chosen row is on the screen, then back to the top
        time.sleep(.5)
        self.verifica(self.b.js("const r=document.activeElement.getBoundingClientRect();return r.top>=0&&r.bottom<=1080&&document.querySelector('#schermo').scrollTop===0&&document.querySelector('#foglio').getBoundingClientRect().top<-500"), "the page follows the selection")
        self.premi("su", volte=12)
        time.sleep(.5)
        self.verifica(self.b.js("return Math.round(document.querySelector('#foglio').getBoundingClientRect().top)") == 0, "back to the top")
        # Marvel, DC…: the row of the linked titles also from a series, after the page, without moving the selection.
        self.b.js("""window.VERO2_=Pc.chiedi;Pc.chiedi=function(p){if(p.startsWith('/api/collegati')){window.CHIESTO_=p;return Promise.resolve({collegati:{nome:'Universe',parti:[
          {tipo:'film',titolo:'Older',anno:'2008'},{tipo:'film',titolo:'Before',anno:'2010'},{tipo:'serie',titolo:'Here',anno:'2011',questo:true},{tipo:'serie',titolo:'After',anno:'2012',prossimo:true}]}});}
          const r=window.VERO2_.apply(Pc,arguments);return p.startsWith('/api/serie?')?r.then(s=>Object.assign({},s,{tmdb:71})):r;};App.riletti()""")
        self.attendi("document.querySelectorAll('#collegati .scheda').length===3", "linked titles from a series")
        self.verifica(self.b.js("return CHIESTO_") == "/api/collegati?tipo=tv&id=71", "asked for this series")
        self.testo("Universe", "Before", "This series", "After")
        self.b.js("Fuoco.metti(document.querySelectorAll('#collegati .scheda')[2])")
        time.sleep(.6)
        self.foto("9c-collegati")
        self.b.js("App.riletti()")
        time.sleep(1.5)
        self.verifica(self.b.js("return document.querySelectorAll('#collegati .scheda').length===3&&document.querySelectorAll('#collegati').length===1"), "still one row when read again")
        self.b.js("Pc.chiedi=VERO2_;Schermate.unite=null;App.riletti()")
        self.attendi("document.querySelector('.episodio')&&!document.querySelector('#collegati .scheda')")
        self.b.js("Fuoco.metti(document.querySelectorAll('[data-altro]')[1])")   # hold OK on an episode: I am here, and back
        for _ in range(4):
            self.premi("ok", tenuto=_ > 0) if _ else self.b.js("document.activeElement.dispatchEvent(new KeyboardEvent('keydown',{keyCode:13,bubbles:true,cancelable:true}))")
            time.sleep(.3)
        self.testo("I am here", "The ones before become watched")
        self.verifica(not self.b.js("return Player.aperto"), "holding does not play")
        self.foto("9b-sono-qui")
        self.b.js("document.dispatchEvent(new KeyboardEvent('keyup',{keyCode:13,bubbles:true}))")
        self.verifica(self.b.js("return !!document.querySelector('.finestra')"), "letting go chooses nothing")
        self.premi("ok")
        self.testo("You are at S01E02", "Watch S01E02")
        self.b.js("Pc.chiedi('/api/arrivato',{serie:JSON.parse(document.querySelector('[data-altro]').dataset.altro).serie,st:1,ep:4}).then(()=>App.riletti())")
        self.testo("Watch S01E04")
        self.b.js("Fuoco.primo()")
        self.arriva("Watch S01E04", "sinistra", 3)
        self.foto("9-serie")
        self.attendi("!document.querySelector('#avviso').classList.contains('su')", "the message goes away")
        self.b.js("SIM.durata=20000")
        self.premi("ok")
        self.attendi("SIM.stato==='PLAYING'")
        self.verifica(self.b.js("return JSON.stringify(Player.video.comandi)") == '{"salto":10,"prossimo_dopo":10,"salta_sigle":false,"torna_indietro":true,"sottotitoli_scarto":0}', "the PC's choices come with the video")
        self.attendi("document.querySelector('[data-p=\"vai-prossimo\"]')", "next episode offered near the end")
        self.foto("10-prossimo")
        self.b.js("SIM.durata=120000")
        self.premi("ok")
        self.attendi("SIM.aperti.at(-1).includes('ep=5')&&SIM.stato==='PLAYING'", "next episode")
        self.attendi("(document.querySelector('[data-p=\"salta\"]')||{}).innerText==='Skip intro'", "the opening can be skipped")
        self.verifica(self.b.js("return document.querySelector('[data-p=\"salta\"]').getBoundingClientRect().left>960") and self.fuoco() == "Skip intro", "on the right, ready for OK")
        self.foto("10-sigla")
        self.premi("ok")
        self.attendi("Player.pos>=30&&!document.querySelector('[data-p=\"salta\"]')", "opening skipped")
        self.premi("stop")
        self.b.js("SIM.durata=120000")
        self.attendi("!Player.aperto")

    def episodio_finito(self):
        """Nothing goes on by itself, or the video fails: the PC may sleep and the TV may use its screen saver."""
        self.sul_pc("/api/fai", {"azione": "imposta", "chiave": "prossimo_dopo", "valore": 5})   # the PC's own choice does not change this TV
        self.b.js("window.FATTO=0;Pc.chiedi('/api/fai',{azione:'imposta',chiave:'prossimo_dopo',valore:0}).then(()=>{FATTO=1})")
        self.attendi("FATTO")
        serie = next(x for x in self.chiedi("/api/home")["serie"] if x["titolo"] == "Dark")["id"]
        self.b.js("window.DETTO=[];const v=Pc.chiedi;Pc.chiedi=function(p,c){if(p==='/api/posizioni')DETTO.push(c.in_corso);return v.apply(this,arguments)}")
        for fine in ("SIM.velocita=60", "Player.fallito('err_video')"):
            self.b.js(f"SIM.velocita=1;SIM.salvaschermo.length=0;Player.apri({{serie:{json.dumps(serie)},st:1,ep:4}},'Dark · S01E04',{{da:0}})")
            self.attendi("Player.pronto&&DETTO.at(-1)===true", "the PC knows it is playing")
            self.b.js(fine)
            self.attendi("Player.finito||Player.errore", "ended")
            time.sleep(1)
            self.b.js("DETTO.length=0")
            time.sleep(11)
            self.verifica(self.b.js("return !DETTO.includes(true)&&SIM.salvaschermo.at(-1)===1"), "ended or failed is not watching: " + self.b.js("return JSON.stringify([DETTO,SIM.salvaschermo])"))
            self.premi("stop")
            self.attendi("!Player.aperto")
        self.b.js("SIM.velocita=1")
        self.verifica(self.b.js("return Player.video.comandi.prossimo_dopo") == 0, "the choice of this TV")
        self.b.js("FATTO=0;Pc.chiedi('/api/fai',{azione:'imposta',chiave:'prossimo_dopo',valore:10}).then(()=>{FATTO=1})")
        self.attendi("FATTO")

    def flusso_interrotto(self):
        """The stream closes far from the end (PC restarted): it is not «watched», it goes on from the same point; twice there, an error."""
        film = next(x for x in self.chiedi("/api/home")["film"] if x["titolo"] == "Thor")["id"]
        self.b.js(f"SIM.velocita=1;SIM.durata=120000;window.FINI=[];const v=Pc.chiedi;Pc.chiedi=function(p,c){{if(p==='/api/posizioni')c.voci.forEach((x)=>FINI.push(x.finito));return v.apply(this,arguments)}};Player.apri({{film:{json.dumps(film)}}},'Thor',{{da:40}})")
        self.attendi("Player.pronto&&Player.pos>40")
        self.b.js("window.QUANTI=SIM.aperti.length;SIM.fine()")
        self.attendi("SIM.aperti.length>QUANTI&&Player.pronto&&Player.pos>=40", "opened again from there")
        self.attendi("FINI.length", "progress sent")
        self.verifica(self.b.js("return Player.pos<60&&!FINI.includes(true)"), "not watched, same point")
        self.b.js("SIM.fine()")
        self.testo("not responding", "Retry")
        self.verifica(self.b.js("return !FINI.includes(true)"), "never watched")
        self.premi("stop")
        self.attendi("!Player.aperto")

    def punto_senza_pc(self):
        """The PC does not take the point (off, restarting): it stays on the TV and goes with the next request."""
        self.b.js("""window.VERO=Pc.chiedi;window.GIU=true;Pc.chiedi=function(p,c){return GIU&&p==='/api/posizioni'?Promise.reject(new Errore('assente')):VERO.apply(this,arguments)};
          Memoria.scrivi('punti','');Player.apri({film:'thor2011'},'Thor',{da:90})""")
        self.attendi("Player.pronto&&Player.pos>91")
        self.premi("stop")
        self.attendi("!Player.aperto")
        self.verifica(self.b.js("return Object.values(Punti.leggi()).some((v)=>v.film==='thor2011'&&v.pos>90)"), "kept on the TV")
        self.b.js("GIU=false;App.riletti()")
        self.verifica(self.punto("Thor", 90) < 100, "arrived on the PC")
        self.attendi("!Object.keys(Punti.leggi()).length", "nothing left to send")

    def scelte_del_pc(self):
        """Jump length, countdown and intros follow what was chosen on the PC."""
        r = json.loads(self.b.js("""const v=Player.video,c={salto:30,prossimo_dopo:0,salta_sigle:true},p=Object.create(Player),fatto=[];
          Object.assign(p,{pronto:true,pos:100,cerca:null,saltate:[],annullato:false,video:{comandi:c,durata_secondi:1000,segmenti:[{tipo:'sigla',inizio:90,fine:150}]},
            vai:(x)=>fatto.push(x),mostra(){},aggiorna(){},haProssimo:()=>({st:1,ep:2}),passo:(x)=>fatto.push(x)});
          p.premi('avanti');p.premi('indietro');p.tempo(100);p.tempo(101);
          return JSON.stringify([fatto,Regole.passo(1,5),Regole.passo(5,5),Regole.passo(13,5)])"""))
        self.verifica(r == [[30, -30, 150], 5, 15, 30], f"choices respected: {r}")
        self.b.js("window.PRIMA=App.pila.slice()")
        self.menu("Settings")
        self.premi("ok")
        self.testo("Skip intros automatically", "Translate scenes in a foreign language")
        self.b.js("Fuoco.metti(document.querySelector('[data-posto=\"salta_sigle-true\"]'))")
        self.premi("ok")
        self.attendi("document.activeElement.dataset.posto==='salta_sigle-true'&&document.activeElement.classList.contains('si')", "chosen on this TV")
        self.foto("12-impostazioni")
        self.b.js("App.pila=PRIMA;App.disegna()")
        self.attendi("document.querySelector('.episodio')&&(document.activeElement.dataset||{}).guarda", "back on the series, on its play button")
        r = json.loads(self.b.js("""const p=Object.create(Player),chiedi=Pc.chiedi,apri=Pc.apri,ambito=Fuoco.ambito,url=[],ep=(n)=>({serie:'s',st:1,ep:n});
          Object.assign(p,{disegna(){},fallito(){},serveTaglio:async()=>'',aperto:true,cosa:ep(1),linguaAudio:'eng'});
          Pc.apri=async()=>{};Pc.chiedi=async(u)=>{url.push(/lingua=(\\w+)/.exec(u)?.[1]||'');throw {tipo:'assente'}};
          try{await p.apri(ep(1),'',{da:5});await p.apri(ep(2),'');p.linguaAudio='eng';p.aperto=false;await p.apri(ep(2),'')}finally{Pc.chiedi=chiedi;Pc.apri=apri;Fuoco.ambito=ambito;$('#player').hidden=true;document.body.classList.remove('in-video')}
          return JSON.stringify(url)"""))
        self.verifica(r == ["eng", "", ""], f"a language chosen by hand lasts for that video only: {r}")

    def titoli_del_film(self):
        """A film has no next episode: its credits can be skipped, up to a scene in the middle or to the end."""
        r = json.loads(self.b.js("""const fatto=[],p=Object.create(Player),coda=(inizio,fine)=>({tipo:'coda',inizio,fine});
          Object.assign(p,{pronto:true,cerca:null,saltate:[],annullato:false,video:{comandi:{salto:10,prossimo_dopo:10,salta_sigle:true},durata_secondi:1000,segmenti:[coda(800,880),coda(910,1000)]},
            vai:(x)=>fatto.push(x),mostra(){},aggiorna(){},haProssimo:()=>null,chiudi(){fatto.push(['fine',this.pos])}});
          p.tempo(810);fatto.push(p.salta.tipo);p.premi('salta');p.tempo(890);fatto.push(p.salta);p.tempo(920);p.premi('salta');
          p.haProssimo=()=>({st:1,ep:2});p.tempo(810);fatto.push(p.salta);
          return JSON.stringify(fatto)"""))
        self.verifica(r == ["coda", 880, None, ["fine", 1000], None], f"credits of a film: {r}")

    def non_leggibile(self):
        """The TV refuses the file it had declared: MyCinema prepares it; if that fails too, a clear message."""
        self.b.js("SIM.rotto=1")
        self.premi("ok")
        self.attendi("SIM.stato==='PLAYING'&&SIM.url.includes('flusso.m3u8')", "prepared by MyCinema", 40)
        self.premi("stop")
        self.attendi("!Player.aperto")
        self.b.js("SIM.rotto=2")
        self.premi("ok")
        self.testo("does not start", "Retry", secondi=40)
        self.foto("11-non-leggibile")
        self.premi("indietro")
        self.attendi("!Player.aperto")

    def ordini(self):
        """Orders from another device, and the question for who may be asleep."""
        base, chiave = self.pc.base.split("/?")

        def dispositivi():
            with urllib.request.urlopen(f"{base}/api/dispositivi?{chiave}", timeout=20) as f:
                return [d for d in json.load(f)["dispositivi"] if d["sessione"].startswith("mc:tv-")]
        self.attendi("Ascolto.vivo", "the TV listens")
        self.verifica(self.b.js("return Regole.ora(new Date(2026,11,23,0,5))") == "00:05", "end time")
        tv = dispositivi()
        self.verifica(len(tv) == 1 and tv[0]["nome"] == "TV Samsung UE50U8090F" and not tv[0]["sta_guardando"], f"TV in the list: {tv}")
        inizio = time.time()
        self.verifica(self.sul_pc("/api/guarda", {"sessione": tv[0]["sessione"], "film": "thor2011"})["ok"], "order accepted")
        self.attendi("SIM.stato==='PLAYING'&&Player.nome==='Thor'", "the TV starts the film chosen elsewhere")
        self.verifica(time.time() - inizio < 6, "at once")
        fine = time.time() + 5
        while (tv := dispositivi())[0]["sta_guardando"] != "Thor" and time.time() < fine:
            time.sleep(.2)
        self.verifica(tv[0]["sta_guardando"] == "Thor", f"the PC knows what the TV plays: {tv}")
        self.attendi("/^Ends at \\d\\d:\\d\\d$/.test(document.querySelector('#p-fine')?.textContent||'')", "end time on the screen")
        self.foto("14-finisce-alle")
        self.verifica(self.sul_pc("/api/comanda", {"sessione": tv[0]["sessione"], "comando": "vai", "pos": 90})["ok"], "moved from the PC")
        self.attendi("Math.abs(Player.pos-90)<4", "the TV goes to the point chosen on the PC")
        for comando, fermo in (("pausa", "true"), ("riprendi", "false")):
            self.sul_pc("/api/comanda", {"sessione": tv[0]["sessione"], "comando": comando})
            self.attendi(f"Player.inPausa==={fermo}", comando)
        self.b.js("window.A_=Player.tracce.audio.findIndex(x=>x.attiva);Player.premi('tracce')")
        self.testo("Clearer voices")
        self.foto("15-voci")
        alta = self.b.js("const b=document.querySelector('[data-p=\"voci\"]'),si=b.classList.contains('si');b.classList.add('si');const a=b.offsetHeight;b.classList.remove('si');const c=b.offsetHeight;b.classList.toggle('si',si);return a-c")
        self.verifica(alta == 0, f"the tick does not make the row taller: {alta}")
        for si in (True, False):   # the PC mixes the sound, then the original file again; same point
            punto = self.b.js("const p=Player.pos;Player.premi('voci');return p")
            self.attendi(f"SIM.stato==='PLAYING'&&Player.pronto&&Player.voci==={json.dumps(si)}&&SIM.url.includes('flusso.m3u8')==={json.dumps(si)}", f"clearer voices {si}", 40)
            if si:
                self.b.js("Player.premi('tracce')")
                self.foto("15b-voci-accese")
                self.b.js("Player.pannello=false;Player.disegna()")
            self.verifica(abs(self.b.js("return Player.pos") - punto) < 6 and self.b.js("return Player.tracce.audio.findIndex(x=>x.attiva)===A_"), "same point and track")
        self.b.js("Ascolto.esegui({ordine:'sonno',tipo:'chiedi',titolo:'x'})")
        self.testo("Are you awake?")
        self.foto("13-sonno")
        self.premi("destra")
        self.attendi("!document.querySelector('.p-domanda')&&SIM.stato==='PLAYING'", "any key answers")
        self.b.js("Ascolto.esegui({ordine:'sonno',tipo:'pausa'})")
        self.attendi("SIM.stato==='PAUSED'&&document.querySelector('.p-domanda')", "paused with the message")
        self.premi("ok")
        self.attendi("SIM.stato==='PLAYING'", "resumes with OK")
        # Asleep: two answers, and the point of now does not cover the one put back by the PC.
        self.b.js("window.C_=corpo(Player.cosa);Ascolto.esegui({ordine:'sonno',tipo:'pausa',segno:Object.assign({posizione:31,nome:'Thor',avanti:[]},C_)})")
        self.testo("Back to Thor · 0:31", "Continue from here")
        self.foto("16-dove-riprendere")
        self.verifica(self.b.js("return Player.dorme"), "the point is not saved while asleep")
        self.premi("destra", "ok")
        self.attendi("SIM.stato==='PLAYING'&&!Player.dorme", "continues from here")
        self.b.js("Ascolto.esegui({ordine:'sonno',tipo:'pausa',segno:Object.assign({posizione:31,nome:'Thor',avanti:[]},C_)})")
        self.testo("Back to Thor")
        self.premi("ok")
        self.attendi("Player.pronto&&SIM.stato==='PLAYING'&&Player.pos>=30&&Player.pos<45&&!Player.chiede", "back to where he was awake", 40)
        # The buffer runs out while watching: the PC remembers it, but not after a start or a jump.
        self.b.js("window.S_=[];window.VERO_=Pc.chiedi;Pc.chiedi=function(p){if(p==='/api/scatto')S_.push(p);return VERO_.apply(Pc,arguments)};Player.mosso=Date.now();Player.scatto();Player.mosso=0;Player.scatto();Player.scatto()")
        self.verifica(self.b.js("return Player.video.diretto?S_.length:1") == 1, "one stutter told to the PC")
        self.b.js("Pc.chiedi=VERO_")
        # The end of a movie offers the next one of the same universe; then the page with all of them.
        self.b.js("window.VERO_=Pc.chiedi;Pc.chiedi=function(p){return p.startsWith('/api/film_dopo')?Promise.resolve({film:'hulk2008',titolo:'Hulk',anno:'2008',gruppo:'Marvel Cinematic Universe'}):VERO_.apply(Pc,arguments)};Player.pos=Player.durata()-1;Player.chiudi()")
        self.testo("Next to watch", "Hulk · 2008")
        time.sleep(1)
        self.verifica("Watch" in self.fuoco(), "the choice stays selected while the page refreshes")
        self.foto("17-film-dopo")
        self.b.js("App.via();Pc.chiedi=VERO_")
        self.b.js("Ascolto.esegui({ordine:'ferma'})")
        self.attendi("!Player.aperto", "stopped from elsewhere")

    def continua_altrove(self):
        """From the sofa to the bed: the same video goes on where another CineFresh is open."""
        self.b.js("Player.aperto&&await Player.chiudi();Player.apri({film:'thor2011'},'Thor',{da:40})")
        self.attendi("Player.pronto&&Player.pos>40", "playing")
        telefono = {"dispositivo": "tel-" + "a" * 24, "nome": "Telefono di prova", "app": "MyCinema per Android", "attesa": 0, "video": None}
        self.sul_pc("/api/comandi", telefono)
        self.b.js("Player.premi('altrove')")
        self.testo("Telefono di prova")
        time.sleep(1)
        self.verifica(self.b.js("return document.querySelectorAll('.p-pannello').length") == 1, "one panel at a time")
        self.foto("9b-continua-su")
        self.premi("ok")
        self.attendi("!Player.aperto", "the TV stops")
        ordini = self.sul_pc("/api/comandi", telefono)["ordini"]
        self.verifica([(o["ordine"], o["film"]) for o in ordini] == [("guarda", "thor2011")], f"the phone starts it: {ordini}")
        self.verifica(abs(self.punto("Thor", 39) - 42) < 8, "from the same point")

    def telecomando(self):
        """The phone as remote control: keys and text; then the PC switched off from the sofa, after a question."""
        base, chiave = self.pc.base.split("/?")
        with urllib.request.urlopen(f"{base}/api/pagina?nome=telecomando&{chiave}", timeout=20) as f:
            [tv] = [v for v in json.load(f)["voci"] if v["app"] == "CineFresh per TV"]

        def ordina(**corpo):
            self.verifica(self.sul_pc("/api/comanda", dict(corpo, sessione=tv["sessione"]))["ok"], f"order {corpo}")
        self.b.js("Player.aperto&&Player.chiudi();App.via();App.pila=['home'];App.disegna()")
        self.attendi("!Player.aperto&&document.querySelector('.scheda')&&Fuoco.attivo()", "home")
        # Details and the first poster can open the same title. Check the actual row.
        riga = "Array.from(document.querySelectorAll('#foglio [data-riga]')).indexOf(Fuoco.attivo()?.closest('[data-riga]'))"
        prima = self.b.js("return " + riga)
        self.verifica(prima >= 0, "initial focus on a Home row")
        ordina(comando="tasto", tasto="giu")
        self.attendi(f"{riga} === {prima + 1}", "the focus moves down one row from the phone")
        ordina(comando="testo", testo="dark")
        self.attendi("document.querySelector('#testo')?.value==='dark'&&document.querySelector('.griglia .scheda')", "searched with the phone keyboard")
        ordina(comando="tasto", tasto="indietro")
        self.attendi("App.pila[0]==='home'", "back")
        self.b.js("App.pila=['impostazioni'];App.disegna()")
        self.testo("Shut down the PC")
        self.b.js("Fuoco.metti(document.querySelector('[data-posto=\"spegni\"]'))")
        self.foto("16-spegni-pc")
        self.premi("ok")
        self.testo("Shut down the PC?")
        self.premi("ok")
        self.testo("The PC shuts down in one minute")
        self.foto("17-fra-un-minuto")
        self.premi("destra", "ok")
        self.testo("Cancelled: the PC stays on.")
        self.b.js("App.pila=['home','elenco/film','elenco/serie'];App.disegna()")

    def beta33(self):
        def vai(posto):
            self.b.js(f"Fuoco.metti(document.querySelector('[data-posto=\"{posto}\"]'))")
            self.premi("ok")
        self.b.js("App.pila=['home','film/ironman32013'];App.disegna()")
        self.testo("Add to the queue")
        vai("coda")
        self.testo("In the queue")
        self.attendi("document.activeElement.dataset.posto==='coda'", "the focus stays on the button")
        vai("pollice1")
        self.attendi("document.querySelector('[data-posto=\"pollice1\"]').getAttribute('aria-pressed')==='true'", "thumb up")
        self.foto("18-film-coda-pollici")
        self.b.js("App.home=null;App.pila=['home'];App.disegna()")
        self.testo("Your queue")
        # Use the real PC endpoint, not the previously mocked saga suggestion.
        self.verifica(self.sul_pc("/api/fai", {"azione": "coda", "cosa": "suggerimenti", "valore": False})["ok"], "related suggestions off")
        self.b.js("await App.filmDopo('thor2011')")
        self.attendi("document.querySelector('.finestra [data-fatto=guardaDopo]')", "queued film offered")
        self.verifica(self.b.js("return App.dopo.film") == "ironman32013", "the current PC queue wins")
        self.b.js("App.via()")
        self.verifica(self.sul_pc("/api/fai", {"azione": "coda", "cosa": "togli", "film": "ironman32013"})["ok"], "removed from PC queue")
        self.b.js("await App.filmDopo('thor2011')")
        self.verifica(self.b.js("return !(document.querySelector('.finestra'))"), "empty PC queue and suggestions off: no old offer on TV")
        # The plots come from TMDB, which the test does not have.
        self.b.js("window.P_=Pc.pagina;Pc.pagina=function(n){return n==='storia'?Promise.resolve({titolo:'Dark',fino:{st:1,ep:3},stagioni:[{n:1,episodi:[1,2,3].map(n=>({n,titolo:'Episode '+n,trama:'Something happens in Winden. '.repeat(8)}))}]}):P_.apply(Pc,arguments)};App.pila=['home','storia/dark'];App.disegna()")
        self.testo("Up to S01E03")
        self.attendi("/^3/.test(document.activeElement.innerText)", "it opens on the last one watched")
        self.foto("19-storia")
        self.b.js("Pc.pagina=P_;App.pila=['home'];App.disegna()")
        r = json.loads(self.b.js("""const d={passo:10,largo:240,alto:100,colonne:10,righe:10,fogli:2};
          return JSON.stringify([Regole.anteprima(d,0),Regole.anteprima(d,1235),Regole.anteprima(d,99999),[0,299,300,3600,86400].map(Regole.indietro)])"""))
        self.verifica(r == [{"foglio": 0, "x": 0, "y": 0}, {"foglio": 1, "x": 720, "y": 200}, {"foglio": 1, "x": 2160, "y": 900}, [0, 0, 5, 10, 20]], f"pictures and long pauses: {r}")
        self.b.js("App.pila=['impostazioni'];App.disegna()")
        self.testo("Report a problem")
        vai("segnala")
        self.testo("is in the Downloads folder of the PC")
        self.b.js("App.via()")
        vai("lingua-it")
        self.testo("Impostazioni")
        self.b.js("Memoria.scrivi('lingua','');location.reload()")
        self.testo("Settings")
        self.attendi("App.pila[0]==='home'&&document.querySelector('.riga')", "home again")

    def ricerca(self):
        self.premi("indietro", "indietro")
        self.attendi("App.pila[0]==='home'&&document.querySelector('.riga')")
        self.menu("Search")
        self.premi("ok")
        self.attendi("document.querySelector('#testo')")
        # On the TV a field that can be written opens the keyboard whenever it gets the focus: closing it must not open it again (24 December).
        scrive = "document.activeElement.id==='testo'&&!document.activeElement.readOnly"
        self.attendi(scrive, "the keyboard opens on the search page")
        self.b.js("document.dispatchEvent(new KeyboardEvent('keydown',{keyCode:65385,bubbles:true}))")
        self.attendi("document.activeElement.id==='testo'&&document.activeElement.readOnly", "the keyboard of the TV closed: it stays closed")
        self.premi("ok")
        self.attendi(scrive, "OK opens it again")
        self.premi("indietro")
        self.attendi("document.activeElement.id==='testo'&&document.activeElement.readOnly", "back closes only the keyboard")
        self.premi("indietro")
        self.attendi("App.pila[0]==='home'&&document.querySelector('.riga')", "back again leaves the search")
        self.menu("Search")
        self.premi("ok")
        self.attendi(scrive)
        self.b.js("const c=document.querySelector('#testo');c.value='iron';c.dispatchEvent(new Event('input',{bubbles:true}))")
        self.attendi("document.querySelectorAll('.griglia .scheda').length===1", "one result")
        # Then what is online, like on the PC and the phones: people, series of movies, titles to add to the list.
        self.b.js("""window.ESITO_={tmdb:true,persone:[{nome:'Ada Rossi',nella:[{titolo:'Iron Man 3',anno:'2013',link:'#/film/x'}]}],saghe:[{nome:'Iron',hai:1,parti:[{titolo:'Iron Man 3',anno:'2013',link:'#/film/x',tipo:'film'},{titolo:'Iron Uno',anno:'2008',tipo:'film',trama:'Un inizio.',voce:{tipo:'film',nome:'Iron Uno'}}]}],titoli:[{titolo:'Iron Due',anno:'2010',tipo:'film',voto:7,trama:'Un seguito.',voce:{tipo:'film',nome:'Iron Due'}}]};
          window.MANDATI_=[];window.PAGINA_=Pc.pagina;window.CHIEDI_=Pc.chiedi;Pc.pagina=function(n){return n==='cerca'?Promise.resolve(ESITO_):PAGINA_.apply(Pc,arguments)};
          Pc.chiedi=function(p,c){if(p==='/api/fai'){MANDATI_.push(c.azione+':'+c.voci[0].nome);return Promise.resolve({ok:true})}return CHIEDI_.apply(Pc,arguments)};Schermate.trovati=null;Schermate.cercaOnline()""")
        self.attendi("document.querySelectorAll('#online .scheda').length===4", "online results")
        self.foto("12-ricerca-online")
        for atteso in ("lista_aggiungi:Iron Due", "lista_togli:Iron Due"):
            self.b.js("Fuoco.metti([...document.querySelectorAll('#online .scheda.online')].pop())")
            self.premi("ok")
            self.attendi("document.querySelector('.finestra .pieno')", "what the title is about")
            self.premi("ok")
            self.attendi(f"MANDATI_[MANDATI_.length-1]==={atteso!r}", atteso)
            self.attendi("!document.querySelector('.finestra')")
        self.b.js("Pc.pagina=PAGINA_;Pc.chiedi=CHIEDI_;Fuoco.metti(document.querySelector('#testo'))")
        self.premi("giu")
        self.verifica("Iron Man 3" in self.fuoco(), "down from the text reaches the result")
        self.foto("12-ricerca")
        self.premi("ok")
        self.testo("Mark as unwatched")
        self.premi("indietro")
        self.attendi("document.querySelector('#testo')&&document.querySelector('#testo').value==='iron'", "back to the same search")

    def calendario(self):
        self.premi("indietro")
        self.attendi("App.pila[0]==='home'&&document.querySelector('.riga')")
        self.menu("Calendar")
        self.premi("ok")
        self.attendi("document.querySelector('.agenda')", "the PC's own answer is drawn")
        self.b.js("""window.VERO_=Pc.chiedi;const h=App.home.dati,s=h.serie[0],p=h.film.concat(h.serie).map(x=>x.poster);
          const g=(n)=>{const d=new Date();d.setDate(d.getDate()+n);return new Date(d-d.getTimezoneOffset()*60000).toISOString().slice(0,10)};
          const u=(n,serie,ep,i)=>({iso:n===null?null:g(n),giorni:n,serie,id:s.id,st:serie==='First show'?2:3,ep,titolo:'Episode '+ep,poster:p[i%p.length]});
          Pc.chiedi=function(q,...r){if(q==='/api/fai'){window.FATTO_=r[0];if(r[0].azione==='imposta')window.SPENTE_=!r[0].valore;else window.LISTA_=r[0].azione==='lista_aggiungi';return Promise.resolve({ok:true})} const e={...u(0,'New for you',2,2),extra:'per_te',rif:'serie-5',voce:{nome:'New for you'},in_lista:!!window.LISTA_};return q==='/api/pagina?nome=uscite&extra=1'?Promise.resolve({pronta:true,consigli:!window.SPENTE_,arrivo:[],arrivo_tutto:[u(0,'First show',1,0),...(window.SPENTE_?[]:[e]),u(1,'Second show',4,1),u(1,'Third show with a very long name that does not fit',2,2),u(1,'Fourth show',9,3),u(1,'Fifth show',3,1),u(6,'First show',2,0),u(13,'First show',3,0),u(null,'Sixth show',1,2)],
            recenti:[u(-1,'Second show',3,1)],mancanti_prima:[{id:s.id,titolo:'Old show',n:7,hai:3,usciti:10,stagioni:'2-3',poster:p[0]},{id:s.id+'9',titolo:'Older show',n:1}]}):VERO_.call(Pc,q,...r)};App.disegna()""")
        self.testo("Today", "Tomorrow", "Date to be set")
        self.attendi("(document.activeElement.getAttribute('aria-label')||'').startsWith('First show · S02E01')", "the first release is chosen")
        time.sleep(.5)
        self.foto("18-calendario")
        self.premi("destra")
        self.verifica("For you" in self.fuoco() and "New for you" in self.fuoco(), "a recommended release is next to mine")
        self.premi("ok")
        self.attendi("FATTO_.azione==='lista_aggiungi'&&FATTO_.voci[0].nome==='New for you'&&(document.activeElement.getAttribute('aria-label')||'').includes('In To catch up')", "OK puts it in the list and the focus stays")
        self.premi("sinistra")
        self.premi("giu", "destra")
        self.verifica("Third show" in self.fuoco(), "right stays on the same day")
        self.arriva("First show · S02E03", "giu", 8)
        self.premi("ok")
        self.attendi("document.querySelector('.scheda-testa')", "a release opens its series")
        self.premi("indietro")
        self.attendi("(document.activeElement.getAttribute('aria-label')||'').startsWith('First show · S02E03')", "back on the same release, not on the first of that series")
        self.premi("su", volte=9)
        self.arriva("Aired", "destra", 3)
        self.premi("ok")
        self.testo("Yesterday", "7 episodes · seasons 2-3", "3/10", "1 episode")
        self.verifica("Aired" in self.fuoco(), "the chosen tab keeps the focus")
        time.sleep(.5)
        self.foto("19-calendario-usciti")
        self.premi("sinistra", "ok")
        self.attendi("document.querySelector('.consigliata')", "recommended ones again")
        self.arriva("Recommended", "destra", 3)
        self.premi("ok")
        self.attendi("FATTO_.chiave==='uscite_extra'&&FATTO_.valore===false&&!document.querySelector('.consigliata')", "they can be hidden from here")
        self.b.js("Pc.chiedi=VERO_")

    def uscita(self):
        self.premi("indietro")
        self.attendi("App.pila[0]==='home'&&document.querySelector('.riga')")
        self.premi("indietro")
        self.testo("leave CineFresh?")
        self.verifica("Stay" in self.fuoco(), "staying is the default")
        self.premi("ok")
        self.verifica(self.b.js("return !document.querySelector('.finestra')&&SIM.uscita===0"), "still in the app")
        self.premi("indietro", "destra", "ok")
        self.verifica(self.b.js("return SIM.uscita") == 1, "the app closes")

    def revoca(self):
        """Removed on the PC, the TV must ask for a new code."""
        base, chiave = self.pc.base.split("/?")
        with urllib.request.urlopen(f"{base}/api/pagina?nome=telefono_web&{chiave}", timeout=20) as f:
            tv = next(d for d in json.load(f)["dispositivi"] if d["tv"])
        self.sul_pc("/api/fai", {"azione": "telefono_togli", "id": tv["id"]})
        self.b.js("App.via();App.pila=['home'];App.home=null;App.disegna()")
        self.attendi("document.querySelector('.codice')", "new code after the removal", 30)

    def esegui(self):
        self.video_veri()
        self.accendi()
        esito = 0
        try:
            for nome, passo in (("PC found, code refused and then allowed", self.collegamento), ("second start without a code", self.riavvio), ("PC restarted with the app open", self.pc_riavviato), ("a movie from the PC", self.film),
                                ("jumps, audio and subtitles", self.comandi), ("resume point and end of the movie", self.ripresa), ("black bars inside the video", self.bande), ("episodes one after the other", self.serie),
                                ("an ended episode does not keep the PC awake", self.episodio_finito), ("a stream cut half way", self.flusso_interrotto), ("a point the PC could not take", self.punto_senza_pc), ("choices made on the PC", self.scelte_del_pc), ("credits of a film", self.titoli_del_film), ("file the TV cannot read", self.non_leggibile), ("orders from another device", self.ordini), ("going on elsewhere", self.continua_altrove), ("the phone as remote control", self.telecomando), ("queue, thumbs, story, language, report", self.beta33), ("search", self.ricerca), ("calendar", self.calendario), ("leaving the app", self.uscita), ("TV removed on the PC", self.revoca)):
                passo()
                self.verifica(not self.b.errori, f"errors of the page: {self.b.errori[:3]}")
                print("OK", nome, flush=True)
        except Exception as exc:
            print("FALLITA", type(exc).__name__, exc, flush=True)
            esito = 1
        finally:
            self.spegni()
            self.b.chiudi()
        return esito


if __name__ == "__main__":
    raise SystemExit(App(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()).esegui())
