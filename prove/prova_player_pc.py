"""The PC player on the engine of MyCinema: real server, real files, a real browser with H.264.

Usage: python prove/prova_player_pc.py [folder of the screenshots]"""
import base64
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "prove")]
from esplora_app import Browser, trova_browser   # noqa: E402
from prova_telefono_android import Fallita, Prova   # noqa: E402


class Pc(Prova):
    def __init__(self, cartella):
        super().__init__(None, cartella)
        self.cartella = Path(cartella)
        self.cartella.mkdir(parents=True, exist_ok=True)
        self.b = Browser(trova_browser())

    def attendi(self, condizione, cosa, secondi=30):
        fine = time.monotonic() + secondi
        while time.monotonic() < fine:
            if self.b.js(f"return Boolean({condizione})"):
                return
            time.sleep(.1)
        self.foto("fallita")
        raise Fallita(cosa + " | " + self.b.js("const v=document.querySelector('.player-video');return JSON.stringify([location.hash,v&&[v.currentTime,v.readyState,v.paused,v.error&&v.error.message],document.querySelector('#player-errore')?.innerText])"))

    def foto(self, nome):
        (self.cartella / f"pc-{nome}.png").write_bytes(base64.b64decode(self.b.comando("Page.captureScreenshot", format="png")["data"]))

    def tempo(self):
        return self.b.js("const v=document.querySelector('.player-video');return v?v.currentTime+(PLAYER?.offset||0):-1")

    def guarda(self):
        self.b.js("const b=[...document.querySelectorAll('#contenuto button,#contenuto a')].find(x=>/^(Watch|Guarda|Resume|Riprendi)/.test(x.innerText.trim())&&x.offsetParent);b.click()")
        self.attendi("(()=>{const v=document.querySelector('.player-video');return v&&v.readyState>=3&&!v.paused&&v.currentTime>0})()", "the video plays", 40)

    def da_solo(self):
        """The check of the videos, the history filled while watching, and an order from another device."""
        self.b.js("location.hash='#/streaming'")
        self.attendi("document.querySelector('[data-st-azione*=prova_motore]')", "the card that tries the videos", 60)
        self.b.js("document.querySelector('[data-st-azione*=prova_motore]').click()")
        self.attendi("/times faster|volte più veloce/.test(document.querySelector('#contenuto').innerText)||(clearTimeout(window.T_),window.T_=setTimeout(P.streaming,500),false)", "the videos are tried", 60)
        self.foto("prova-motore")
        print("OK  the videos are tried")
        # Two minutes on the TV, told as the TV does.
        self.b.js("""const i=Date.now()/1000,film=(await api('/api/home')).film.find(x=>x.titolo==='Iron Man 3').id;for(const [t,p] of [[120,20],[60,80],[0,140]])await api('/api/posizioni',{adesso:i,dispositivo:'TV di prova',voci:[{film,pos:p,durata:240,quando:i-t}]})""")
        self.b.js("location.hash='#/statistiche'")
        self.attendi("[...document.querySelectorAll('#contenuto .riga-copertina')].some(x=>/Iron Man 3/.test(x.closest('.riga').innerText))", "history filled while watching", 40)
        self.foto("statistiche")
        print("OK  history and statistics")
        self.attendi("Ascolto.vivo", "this window listens")
        io = self.b.js("return Ascolto.id()")
        if not self.b.js(f"return (await api('/api/guarda',{{sessione:'mc:{io}',film:'thor2011'}})).ok"):
            raise Fallita("order refused")
        self.attendi("PLAYER&&PLAYER.info&&PLAYER.video.currentTime>0", "the film chosen elsewhere starts here", 30)
        self.b.js("await chiudiPlayer()")
        print("OK  watch on another device")

    def esegui(self):
        self.video_veri()
        self.accendi()
        try:
            self.b.apri(self.pc.base)
            if not self.b.js("return MediaSource.isTypeSupported('video/mp4; codecs=\"avc1.640028\"')"):
                print("SALTATA: this browser has no H.264")
                return 0
            self.b.js("location.hash='#/film/thor2011'")
            self.attendi("/Thor/.test(document.querySelector('#contenuto h1')?.innerText||'')", "title page")
            self.b.js("document.querySelector('[data-pollice=\"1\"]').click()")
            self.attendi("document.querySelector('[data-pollice=\"1\"]').getAttribute('aria-pressed')==='true'", "thumb up")
            self.b.js("document.querySelector('#b-coda').click()")
            self.attendi("document.querySelector('#b-coda').getAttribute('aria-pressed')==='true'", "added to the queue")
            self.foto("scheda")
            self.b.js("location.hash='#/coda'")
            self.attendi("document.querySelector('#coda-aggiungi')&&/Thor/.test(document.querySelector('#contenuto').innerText)", "the movie is in the queue")
            self.b.js("document.querySelector('#coda-aggiungi').click()")
            self.attendi("document.querySelectorAll('[data-metti]').length>1", "movies to add")
            self.foto("coda-aggiungi")
            self.b.js("[...document.querySelectorAll('[data-metti]')].find(b=>/Iron/.test(b.innerText)).click()")
            self.attendi("document.querySelectorAll('.pagina-coda .riga').length===2", "two movies in the queue")
            self.b.js("chiudiModale();document.querySelector('[data-sposta=\"1,-1\"]').click()")
            self.attendi("/Iron/.test(document.querySelector('.pagina-coda .riga').innerText)", "moved up")
            self.b.js("location.hash='#/film/thor2011'")
            self.attendi("/Thor/.test(document.querySelector('#contenuto h1')?.innerText||'')", "title page")
            print("OK  thumbs and queue")
            self.guarda()
            info = self.b.js("return {motore:PLAYER.info.motore,audio:PLAYER.info.audio.map(nomeTraccia),scelta:PLAYER.info.audio_selezionato}")
            if info["motore"] != "mycinema" or len(info["audio"]) != 2:
                raise Fallita(f"wrong engine or tracks: {info}")
            self.attendi("/\\d\\d:\\d\\d/.test(document.querySelector('.player-titolo').dataset.fine||'')", "end time under the title")
            self.b.js("PLAYER.root.classList.remove('comandi-nascosti')")
            self.foto("finisce-alle")
            print("OK  a movie", info["audio"])
            sposta = "(()=>{const b=document.querySelector('[data-azione=barra]'),r=b.getBoundingClientRect();delete PLAYER.anteprime;b.dispatchEvent(new PointerEvent('pointermove',{clientX:r.left+r.width/2}))})()"
            self.attendi("(()=>{if(!window.T2||Date.now()-T2>1500){window.T2=Date.now();%s}else{const b=document.querySelector('[data-azione=barra]'),r=b.getBoundingClientRect();b.dispatchEvent(new PointerEvent('pointermove',{clientX:r.left+r.width/2}))}return !document.querySelector('.player-anteprima').hidden})()" % sposta, "pictures over the bar", 60)
            time.sleep(.5)
            self.foto("anteprima-barra")
            self.b.js("document.querySelector('[data-azione=barra]').dispatchEvent(new PointerEvent('pointerleave'))")
            print("OK  pictures over the bar")
            # Six minutes stopped: it starts five seconds before.
            self.b.js("document.querySelector('.player-video').currentTime=60")
            self.attendi("document.querySelector('.player-video').currentTime>61", "playing at one minute")
            self.b.js("window.ORA=Date.now;document.querySelector('.player-video').pause()")
            time.sleep(.5)
            fermo = self.tempo()
            self.b.js("Date.now=()=>ORA()+360000;document.querySelector('.player-video').play()")
            time.sleep(.4)
            dopo = self.tempo()
            self.b.js("Date.now=ORA")
            if not fermo - 5.5 <= dopo <= fermo - 2.5:
                raise Fallita(f"after a long pause: {fermo} -> {dopo}")
            print("OK  a few seconds back after a long pause")
            self.b.js("document.querySelector('.player-video').currentTime=150")
            self.attendi("document.querySelector('.player-video').currentTime>151&&document.querySelector('.player-video').readyState>=3", "a far jump goes on")
            print("OK  a far jump")
            self.b.js("const s=document.querySelector('[data-player-sottotitoli]');s.selectedIndex=1;s.dispatchEvent(new Event('change',{bubbles:true}))")
            self.attendi("(()=>{const t=[...document.querySelector('.player-video').textTracks].find(x=>x.mode!=='disabled');return t&&t.activeCues&&t.activeCues.length&&/^LINE 1[5-9]/.test(t.activeCues[0].text)})()", "subtitle of this moment")
            self.foto("sottotitoli")
            # Bigger and moved while watching: kept for this file by the PC, for this screen by the browser.
            prima = self.b.js("return [...PLAYER.video.textTracks].at(-1).cues[0].startTime")
            self.b.js("document.querySelector('[data-azione=tracce]').click();document.querySelector('[data-sub-misura=\"2\"]').click();for(let i=0;i<3;i++)document.querySelector('[data-sub-sposta=\"0.5\"]').click()")
            dopo, scritto, misura = self.b.js("return [[...PLAYER.video.textTracks].at(-1).cues[0].startTime,document.querySelector('[data-sub-scarto]').textContent,PLAYER.root.dataset.sub]")
            if abs(dopo - prima - 1.5) > .01 or not scritto.startswith("+1") or misura != "2":
                raise Fallita(f"subtitles not moved: {prima} {dopo} {scritto} {misura}")
            self.foto("sottotitoli-scelte")
            time.sleep(1.2)
            ricordato = self.b.js("const d=PLAYER.dati;return (await (await fetch(conChiave('/api/video/info?'+new URLSearchParams(d.film?{id:d.film,tipo:'film'}:{id:d.serie,tipo:'serie',st:d.st,ep:d.ep})))).json()).comandi.sottotitoli_scarto")
            if ricordato != 1.5:
                raise Fallita(f"not remembered: {ricordato}")
            self.b.js("for(let i=0;i<3;i++)document.querySelector('[data-sub-sposta=\"-0.5\"]').click();document.querySelector('[data-sub-misura=\"1\"]').click();document.querySelector('[data-azione=tracce]').click()")
            print("OK  subtitles bigger and moved")
            print("OK  subtitles in time")
            prima = self.tempo()
            self.b.js("await chiudiPlayer()")
            punto = self.punto("Thor", prima - 1)
            print(f"OK  resume point on the PC: {punto:.0f} s")
            # The phone uses the complete list, with the subtitles inside the stream.
            self.b.js("""await caricaHlsLocale();window.INFO=await(await fetch(conChiave("/api/video/info?id=thor2011&tipo=film&posizione=20"))).json();const v=window.PROVA=document.createElement('video');v.muted=true;const h=window.PROVAHLS=new Hls({startPosition:20});h.loadSource(INFO.flusso_completo);h.attachMedia(v);
              h.on(Hls.Events.SUBTITLE_TRACKS_UPDATED,()=>{h.subtitleDisplay=true;h.subtitleTrack=0});document.body.append(v);v.play().catch(()=>{})""")
            self.attendi("PROVA.currentTime>21&&[...PROVA.textTracks].some(t=>[...(t.cues||[])].some(c=>c.text==='LINE '+Math.round(c.startTime)&&c.startTime>=19&&c.startTime<40))", "subtitles inside the stream, on time")
            self.b.js("PROVAHLS.destroy();PROVA.remove();await chiudiSessionePlayer(INFO.sessione)")
            print("OK  subtitles inside the stream")
            self.b.js("location.hash='#/home'")
            time.sleep(.5)
            self.b.js("location.hash='#/film/thor2011'")
            self.attendi("/Thor/.test(document.querySelector('#contenuto h1')?.innerText||'')", "title page")
            self.guarda()
            if abs(self.tempo() - punto) > 6:
                raise Fallita(f"resumed at {self.tempo()} instead of {punto}")
            print("OK  resumed there")
            self.b.js("document.querySelector('.player-video').currentTime=PLAYER.info.durata_secondi-6")
            time.sleep(2)
            self.b.js("await chiudiPlayer()")
            fine = time.monotonic() + 15
            while not next(f for f in self.chiedi("/api/home")["film"] if f["titolo"] == "Thor")["visto"]:
                if time.monotonic() > fine:
                    raise Fallita("the finished movie is not watched")
                time.sleep(.5)
            print("OK  finished means watched")
            self.da_solo()
            if self.b.errori:
                raise Fallita(f"errors of the page: {self.b.errori[:3]}")
            return 0
        except Exception as e:
            print("FALLITA", type(e).__name__, e)
            return 1
        finally:
            self.spegni()
            self.b.chiudi()


if __name__ == "__main__":
    raise SystemExit(Pc(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()).esegui())
