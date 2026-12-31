"""I video da tenere sul telefono. L'iPhone apre solo MP4, quindi il PC rifà il contenitore; a chi lo chiede (anche Android) il PC
prepara una copia adatta allo schermo: HEVC a 10 bit, colori HDR conservati, grande quanto serve.

Video e audio restano com'erano quando l'iPhone li sa leggere; il resto si converte. Dentro ci sono tutte le lingue e tutti i
sottotitoli di testo, anche quelli in un file accanto al video. Un lavoro alla volta; il file pronto resta finché il telefono
l'ha preso, così uno scaricamento interrotto riprende da dove era."""
import logging
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time

from core import controllo_file, conversione, diretto, esterni, impostazioni

DOPO = 20 * 60        # un file già preso per intero si toglie dopo questi secondi senza richieste
VECCHIO = 24 * 3600   # e uno mai finito dopo questi
RISERVA = 5 * 10 ** 9
NOME = "mycinema-telefono-"
AUDIO = ("aac", "ac3", "eac3", "mp3", "alac")


class ErroreScarico(RuntimeError):
    pass


PER_PUNTO = .1        # bit per punto e fotogramma: con HEVC la differenza su uno schermo da telefono non si vede
CONVIENE = .7         # una copia grande quasi come l'originale non vale il lavoro
HDR = {"smpte2084", "arib-std-b67"}
_hevc = {}


def codificatori(ffmpeg):
    """I codificatori HEVC a 10 bit che funzionano davvero su questo PC, provati una volta."""
    if ffmpeg not in _hevc:
        _hevc[ffmpeg] = [c for c, colori in (("hevc_nvenc", "p010le"), ("hevc_qsv", "p010le"), ("hevc_amf", "p010le"), ("libx265", "yuv420p10le"))
                         if conversione._prova(ffmpeg, "-f", "lavfi", "-i", "color=black:s=640x360:r=24:d=0.2", "-pix_fmt", colori, "-c:v", c, "-f", "null", "-")]
        logging.info("scarico: HEVC %s", _hevc[ffmpeg])
    return _hevc[ffmpeg]


def adatta(percorso, info, largo):
    """La copia per uno schermo largo [largo] punti: {"larghezza", "mbit", "byte"}; None se non conviene o il PC non può farla."""
    v, durata = info.get("video") or {}, float(info.get("durata") or 0) * 60
    if not largo or not durata or not v.get("larghezza") or not v.get("altezza") or v.get("dolby_vision") and v.get("dv_profilo") == 5:
        return None
    fuori = min(v["larghezza"], max(1280, largo)) // 2 * 2
    ffmpeg = controllo_file._strumento("ffmpeg")
    possibili = codificatori(ffmpeg) if ffmpeg else []
    if not possibili or possibili == ["libx265"] and fuori > 1920:   # senza scheda video un film in 4K occuperebbe il PC per un giorno
        return None
    alto = fuori * v["altezza"] / v["larghezza"]
    mbit = max(1.5, fuori * alto * 24 * PER_PUNTO * (1.2 if v.get("trasferimento") in HDR else 1) / 1e6)
    suono = sum(a.get("bitrate") or 448_000 if a["codec"] in AUDIO else 192_000 if (a.get("canali") or 2) <= 2 else 640_000 for a in info.get("audio") or [])
    byte = int((mbit * 1e6 + suono) * durata / 8)
    return {"larghezza": fuori, "mbit": round(mbit, 2), "byte": byte} if byte < os.path.getsize(percorso) * CONVIENE else None


def _video_adatto(info, a, modo):
    """Filtri e codificatore della copia adattata. [modo]: un codificatore, oppure «cuda» quando anche lettura e misura le fa la scheda."""
    v, m = info["video"], a["mbit"]
    if modo == "cuda":
        filtri = f"scale_cuda={a['larghezza']}:-2:format=p010le"
    else:
        filtri = ("yadif," if v.get("interlacciato") else "") + f"scale={a['larghezza']}:-2:flags=lanczos,format=" + ("yuv420p10le" if modo == "libx265" else "p010le")
    if v.get("trasferimento") in HDR:   # nelle versioni nuove di FFmpeg conta quello che dichiara l'immagine, non l'opzione del codificatore
        filtri += f",setparams=color_primaries=bt2020:color_trc={v['trasferimento']}:colorspace=bt2020nc"
    nome = "hevc_nvenc" if modo == "cuda" else modo
    come = {"hevc_nvenc": ["-preset", "p5", "-tune", "hq", "-rc", "vbr", "-spatial-aq", "1"], "hevc_qsv": ["-preset", "medium"], "hevc_amf": ["-quality", "quality"],
            "libx265": ["-preset", "fast", "-x265-params", "log-level=error"]}[nome]
    colori = ["-color_primaries", "bt2020", "-color_trc", v["trasferimento"], "-colorspace", "bt2020nc"] if v.get("trasferimento") in HDR else []
    return ["-vf", filtri, "-c:v", nome, *come, "-profile:v", "main10", "-b:v", f"{m}M", "-maxrate", f"{2 * m:g}M", "-bufsize", f"{4 * m:g}M", "-g", "240", *colori, "-tag:v", "hvc1"]


def tracce(percorso, info, adattato=False):
    """Le tracce nell'ordine in cui stanno nel file che arriva al telefono."""
    n = diretto.nomi(info)
    testi = [s for s in n["sottotitoli"] if not s["immagine"]]
    if adattato or not va_bene(percorso, info):
        testi += [{"indice": 1000 + x["n"], "lingua": x["lingua"], "titolo": x["titolo"], "forzati": x["forzati"], "immagine": False, "predefinito": False} for x in esterni.elenco(percorso)]
    return {"audio": n["audio"], "sottotitoli": testi}


def va_bene(percorso, info):
    """Il file è già come serve: si manda l'originale."""
    p = conversione.piano(info, _iphone())
    return (percorso.lower().endswith((".mp4", ".m4v", ".mov")) and p["copia_video"] and all(a["codec"] in AUDIO for a in info.get("audio") or [])
            and not esterni.elenco(percorso))


def _iphone():
    return {"video": {"h264", "hevc"}, "audio": set(AUDIO), "hdr": True, "apple": True}


def _argomenti(ffmpeg, percorso, info, modo, p, testi, uscita, adatto=None):
    """[testi]: i sottotitoli accanto al video, già scritti in WebVTT."""
    c = [ffmpeg, "-v", "error", "-nostdin", "-y", *(["-hwaccel", "cuda", "-hwaccel_output_format", "cuda"] if modo == "cuda" else ["-hwaccel", "auto"] if modo != "copia" else []), "-i", percorso]
    for t, _ in testi:
        c += ["-i", t]
    c += ["-map", "0:v:0"]
    c += _video_adatto(info, adatto, modo) if adatto else ["-c:v", "copy", *(["-tag:v", "hvc1"] if info["video"]["codec"] == "hevc" else [])] if modo == "copia" else ["-vf", ",".join(conversione.filtri_video(p, modo)), *conversione.codifica(p, modo)]
    fuori = ["-map_metadata", "-1", "-map_chapters", "-1", "-dn"]
    for n, a in enumerate(info.get("audio") or []):
        c += ["-map", f"0:{a['indice']}"]
        if a["codec"] in AUDIO:
            c += [f"-c:a:{n}", "copy"]
        else:
            canali = a.get("canali") or 2
            c += [f"-c:a:{n}", "aac" if canali <= 2 else "eac3", f"-ac:a:{n}", str(canali if canali <= 2 else 6), f"-b:a:{n}", "192k" if canali <= 2 else "640k"]
        fuori += [f"-metadata:s:a:{n}", "language=" + (_iso(a.get("lingua")))]
    dentro = [s for s in info.get("sottotitoli") or [] if s["codec"] not in controllo_file.SUB_GRAFICI]
    for n, (mappa, lingua) in enumerate([(f"0:{s['indice']}", s.get("lingua")) for s in dentro] + [(str(i + 1), l) for i, (_, l) in enumerate(testi)]):
        c += ["-map", mappa]
        fuori += [f"-metadata:s:s:{n}", "language=" + _iso(lingua), f"-disposition:s:{n}", "0"]
    return c + ["-c:s", "mov_text", *fuori, "-max_muxing_queue_size", "4096", "-progress", "pipe:1", "-f", "mp4", uscita]


def _iso(lingua):
    """MP4 vuole tre lettere."""
    l = str(lingua or "").lower()
    tre = {"it": "ita", "en": "eng", "ja": "jpn", "fr": "fra", "es": "spa", "de": "deu", "pt": "por", "ko": "kor", "zh": "zho"}
    return tre.get(l, l if re.fullmatch("[a-z]{3}", l) else "und")


def _fotogrammi(ffmpeg, percorso):
    """Fotogrammi al secondo del video, 0 se non si sa."""
    try:
        r = subprocess.run([controllo_file._strumento("ffprobe") or os.path.join(os.path.dirname(ffmpeg), "ffprobe"), "-v", "error", "-select_streams", "v:0",
                            "-show_entries", "stream=avg_frame_rate", "-of", "default=nw=1:nk=1", percorso],
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, creationflags=controllo_file.NO_WINDOW)
        a, b = r.stdout.split()[0].split("/")
        return int(a) / int(b)
    except (OSError, ValueError, IndexError, ZeroDivisionError, subprocess.SubprocessError):
        return 0


def _togli(cartella):
    for _ in range(20):   # Windows tiene occupato per un attimo il file che FFmpeg stava scrivendo
        shutil.rmtree(cartella, ignore_errors=True)
        if not os.path.exists(cartella):
            return
        time.sleep(.1)


def _luoghi(percorso):
    """Il disco di sistema può essere piccolo: per i film grandi si usa quello dove stanno già."""
    out = [tempfile.gettempdir()]
    disco = os.path.splitdrive(os.path.abspath(percorso))[0]
    return out + [disco + os.sep] if disco and not out[0].lower().startswith(disco.lower()) else out


class Lavoro:
    def __init__(self, percorso, info, adatto=None):
        self.percorso, self.info, self.adatto = percorso, info, adatto
        self.stato, self.frazione, self.errore = "coda", 0.0, ""
        self.cartella = self.file = self.processo = None
        self.usato, self.preso, self.annullato = time.monotonic(), False, False
        self.richiedenti = set()
        self.attese = 0
        self.finito, self.in_uso = threading.Event(), 0


class Scarichi:
    """[occupato]: qualcuno sta guardando; FFmpeg lavora un secondo ogni quattro, il disco è di chi guarda."""
    def __init__(self, occupato=lambda: False, vivo=lambda: None):
        """[vivo]: chiamato mentre si prepara, anche se nessuno sta aspettando: il PC non deve addormentarsi a metà."""
        self.occupato, self.vivo = occupato, vivo
        self.blocco = threading.RLock()
        self.cambio, self.fila = threading.Condition(self.blocco), []   # chi è primo in fila lavora, gli altri aspettano in ordine
        self.lavori, self.chiuso = {}, False

    @staticmethod
    def _chiave(percorso, largo=0):
        st = os.stat(percorso)
        return percorso, st.st_mtime_ns, st.st_size, largo or 0

    def stato(self, percorso, largo=0):
        with self.blocco:
            self._pulisci()
            l = self.lavori.get(self._chiave(percorso, largo))
            prima = self.fila.index(l) if l in self.fila else 0   # quanti ne vengono prima
            return {"stato": l.stato, "frazione": round(l.frazione, 3), "errore": l.errore, "prima": prima} if l else {"stato": "nuovo", "frazione": 0, "errore": "", "prima": 0}

    def file(self, percorso, info, vivo=lambda: None, largo=0):
        """Il file pronto; aspetta quanto serve. [vivo] viene chiamato mentre si aspetta. [largo]: copia adatta a uno schermo di tanti punti."""
        with self.blocco:
            l = self.avvia(percorso, info, largo)
            l.attese += 1
        try:
            while not l.finito.wait(1):
                l.usato = time.monotonic()
                vivo()
            if l.stato != "pronto":
                raise ErroreScarico(l.errore or "Non preparato")
            l.usato = time.monotonic()
            return l.file
        finally:
            with self.blocco:
                l.attese -= 1

    def avvia(self, percorso, info, largo=0, primo=False):
        """Mette in fila la preparazione, se non c'è già, e ritorna subito: Android viene a prendere il file quando è pronto."""
        k, adatto = self._chiave(percorso, largo), adatta(percorso, info, largo) if largo else None
        if largo and not adatto:
            raise ErroreScarico("Questo video si scarica già com'è")
        with self.blocco:
            if self.chiuso:
                raise ErroreScarico("CineFresh si sta chiudendo")
            self._pulisci()
            l = self.lavori.get(k)
            if l is None or l.stato == "errore" or l.stato == "pronto" and not os.path.isfile(l.file):
                l = self.lavori[k] = Lavoro(percorso, info, adatto)
                self.fila.append(l)
                threading.Thread(target=self._prepara, args=(l,), daemon=True, name="scarico-iphone").start()
            l.richiedenti.add(impostazioni.dispositivo.get())
            if primo:
                self._avanti(l)
            return l

    def _avanti(self, l):
        """Davanti agli altri chiesti dallo stesso telefono. Quello che si sta già preparando finisce, e chi ha chiesto da un altro telefono non perde il posto."""
        chi = impostazioni.dispositivo.get()
        if l not in self.fila or l.stato != "coda":
            return
        miei = [i for i, x in enumerate(self.fila) if x.stato == "coda" and x is not l and x.richiedenti <= {chi}]
        if miei and miei[0] < self.fila.index(l):
            self.fila.remove(l)
            self.fila.insert(max(miei[0], 1), l)   # il primo sta lavorando, o sta per cominciare
            self.cambio.notify_all()

    def usa(self, file):
        """Un telefono lo sta prendendo: fino a [quando finisce] nessuno lo toglie, nemmeno se un altro l'ha già tutto."""
        with self.blocco:
            l = next((l for l in self.lavori.values() if l.file == file), None)
            if l:
                l.in_uso += 1

        def finito():
            with self.blocco:
                if l:
                    l.in_uso, l.usato = l.in_uso - 1, time.monotonic()
        return finito

    def consegnato(self, file, tutto):
        with self.blocco:
            for l in self.lavori.values():
                if l.file == file:
                    l.usato, l.preso = time.monotonic(), l.preso or tutto
                    if tutto:   # nessuna richiesta futura è sicura: ci pensa un timer
                        t = threading.Timer(DOPO + 5, self._giro)
                        t.daemon = True
                        t.start()

    def _giro(self):
        with self.blocco:
            self._pulisci()

    def annulla(self, percorso, largo=None):
        """Tolto dal telefono prima che fosse pronto."""
        with self.blocco:
            chiave = self._chiave(percorso)[:3]
            candidati = [k for k in self.lavori if k[:3] == chiave and (largo is None or k[3] == largo)]
            if largo is None and len(candidati) > 1:
                candidati = [k for k in candidati if k[3] == 0]
            if len(candidati) != 1:
                return False
            k = candidati[0]
            l = self.lavori[k]
            chi = impostazioni.dispositivo.get()
            if l.richiedenti and chi not in l.richiedenti:
                return False
            if len(l.richiedenti) > 1:
                l.richiedenti.discard(chi)
                return True
            if l.in_uso or l.attese > 1:
                return False
            miei = [self.lavori.pop(k)]
            for l in miei:
                l.annullato = True
                self._uccidi(l)
            self.cambio.notify_all()
        for l in miei:
            if l.finito.is_set() and l.cartella:
                _togli(l.cartella)
        return bool(miei)

    @staticmethod
    def _uccidi(l):
        p = l.processo
        if p and p.poll() is None:
            p.kill()

    def _pulisci(self):
        ora = time.monotonic()
        for k, l in list(self.lavori.items()):
            if l.finito.is_set() and not l.in_uso and not l.attese and ora - l.usato > (DOPO if l.preso or l.stato == "errore" else VECCHIO):
                del self.lavori[k]
                if l.cartella:
                    threading.Thread(target=_togli, args=(l.cartella,), daemon=True).start()

    def _prepara(self, l):
        with self.cambio:
            while self.fila[0] is not l and not (l.annullato or self.chiuso):
                self.cambio.wait()
        try:
            if not (l.annullato or self.chiuso):
                l.stato = "preparo"
                self._crea(l)
                l.stato = "pronto"
        except Exception as exc:
            l.stato, l.errore = "errore", str(exc) if isinstance(exc, ErroreScarico) else "Il PC non riesce a preparare questo video"
            if not (l.annullato or self.chiuso):
                logging.warning("scarico iPhone: %s", exc, exc_info=not isinstance(exc, ErroreScarico))
        finally:
            if l.annullato or self.chiuso:
                l.stato, l.errore = "errore", l.errore or "Annullato"
            if l.stato == "errore" and l.cartella:
                _togli(l.cartella)
            with self.cambio:
                self.fila.remove(l)
                self.cambio.notify_all()
            l.finito.set()

    def _cartella(self, percorso, byte=None):
        serve = (byte or os.path.getsize(percorso)) * 1.05 + RISERVA
        for luogo in _luoghi(percorso):
            for voce in os.scandir(luogo):   # avanzi di una chiusura improvvisa
                if voce.name.startswith(NOME) and not any(l.cartella == voce.path for l in self.lavori.values()):
                    shutil.rmtree(voce.path, ignore_errors=True)
            try:
                if shutil.disk_usage(luogo).free > serve:
                    return tempfile.mkdtemp(prefix=NOME, dir=luogo)
            except OSError:
                logging.debug("scarico iPhone: %s non utilizzabile", luogo, exc_info=True)
        raise ErroreScarico("Sul PC non c'è abbastanza spazio libero per preparare questo video")

    def _crea(self, l):
        ffmpeg = controllo_file._strumento("ffmpeg")
        if not ffmpeg:
            raise ErroreScarico("FFmpeg non trovato")
        l.cartella = self._cartella(l.percorso, l.adatto and l.adatto["byte"])
        l.file = os.path.join(l.cartella, "video.mp4")
        testi = []
        for x in esterni.elenco(l.percorso):
            t = os.path.join(l.cartella, f"{x['n']}.vtt")
            with open(t, "w", encoding="utf-8") as f:
                f.write(esterni.vtt(x["percorso"]))
            testi.append((t, x["lingua"]))
        p, cap = conversione.piano(l.info, _iphone()), conversione.capacita(ffmpeg)
        p["colori"] = {"zscale", "tonemap"} <= cap["filtri"]
        modi = conversione.modi(p, cap)
        if l.adatto:
            capaci = codificatori(ffmpeg)
            modi = (["cuda"] if "hevc_nvenc" in capaci and "scale_cuda" in cap["filtri"] and not p["interlacciato"] else []) + capaci
        elif modi[:1] == ["copia"]:
            modi = ["copia"] + conversione.modi(dict(p, copia_video=False), cap)
        for modo in modi:
            if self._ffmpeg(l, _argomenti(ffmpeg, l.percorso, l.info, modo, dict(p, copia_video=modo == "copia"), testi, l.file, l.adatto)):
                return
            if l.annullato or self.chiuso:
                return
        raise ErroreScarico("Il PC non riesce a preparare questo video")

    def _ffmpeg(self, l, comando):
        durata = float(l.info.get("durata") or 0) * 60
        al_secondo = _fotogrammi(comando[0], l.percorso) if durata else 0
        with tempfile.TemporaryFile() as registro:
            l.processo = subprocess.Popen(comando, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=registro, text=True,
                                          creationflags=controllo_file.NO_WINDOW | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))

            def leggi():
                for riga in l.processo.stdout:
                    # Il tempo dichiarato è quello della traccia più indietro: con pochi sottotitoli resta fermo all'ultima
                    # scritta mentre il video va avanti. Contano i fotogrammi, e non si torna mai indietro.
                    m = re.match(r"(out_time_us|frame)=\s*(\d+)", riga) if durata else None
                    if m and (m[1] != "frame" or al_secondo):
                        fatti = int(m[2]) / 1e6 if m[1] != "frame" else int(m[2]) / al_secondo
                        l.frazione = max(l.frazione, min(.999, fatti / durata))
            lettore = threading.Thread(target=leggi, daemon=True)
            lettore.start()
            while l.processo.poll() is None:
                self.vivo()
                if self.chiuso or l.annullato:
                    self._uccidi(l)
                elif self.occupato():
                    conversione._sospendi(l.processo, True)
                    try:
                        for _ in range(6):
                            if self.chiuso or l.annullato:
                                break
                            time.sleep(.5)
                    finally:
                        if l.processo.poll() is None:
                            conversione._sospendi(l.processo, False)
                try:
                    l.processo.wait(1)
                except subprocess.TimeoutExpired:
                    pass
            lettore.join(5)
            l.processo.stdout.close()
            if l.processo.returncode:
                registro.seek(0)
                logging.info("scarico iPhone: un modo non è riuscito: %s", registro.read()[-500:].decode("utf-8", "replace").strip())
            return l.processo.returncode == 0

    def chiudi(self):
        with self.blocco:
            self.chiuso = True
            self.cambio.notify_all()
            tutti = list(self.lavori.values())
            for l in tutti:
                self._uccidi(l)
        for l in tutti:
            l.finito.wait(5)
            if l.cartella:
                _togli(l.cartella)
