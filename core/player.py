"""Le visioni aperte dai player: il video lo prepara MyCinema (core/conversione.py), qui si tiene il conto di chi guarda e dove è arrivato."""
import collections
import logging
import os
import re
import subprocess
import threading
import time
import uuid

from core import impostazioni, pc


class ErrorePlayer(Exception):
    def __init__(self, m="Video non disponibile", codice=404):
        super().__init__(m)
        self.codice = codice


# Cosa può dichiarare un'app: contano solo i nomi conosciuti.
CODEC_VIDEO = ("h264", "hevc", "av1", "vp9", "vp8", "mpeg4", "mpeg2video")
CODEC_AUDIO = ("aac", "ac3", "eac3", "opus", "flac", "mp3", "vorbis", "dts", "truehd", "alac", "pcm_s16le", "pcm_s24le")


def leggi_dispositivo(testo):
    """«h264,hevc,aac,ac3,hdr» → {"video": [...], "audio": [...], "hdr": True}; None se non è l'app nativa."""
    if not isinstance(testo, str) or not testo or len(testo) > 200:
        return None
    voci = set(testo.split(","))
    video, audio = [c for c in CODEC_VIDEO if c in voci], [c for c in CODEC_AUDIO if c in voci]
    # Ogni telefono Android legge H.264 e AAC: senza, la dichiarazione non è credibile.
    # «apple»: il lettore dell'iPhone apre solo contenitori suoi, e HLS a pezzi MPEG-TS soltanto con H.264.
    return {"video": video, "audio": audio, "hdr": "hdr" in voci, **({"apple": True} if "apple" in voci else {})} if "h264" in video and "aac" in audio else None


class GestorePlayer:
    LIMITE_SESSIONI = 3
    TTL_SESSIONE = 120
    PAUSA_SVEGLIO = 20 * 60   # in pausa da più di 20 minuti: il PC può tornare a riposare

    def __init__(self, al_punto=None):
        # al_punto(titolo, posizione, durata): il punto raggiunto, subito
        self.al_punto = al_punto
        self.lock = threading.RLock()
        self.sessions = collections.OrderedDict()
        self._in_chiusura = False
        self.stop = threading.Event()
        self._risveglio_cleanup = threading.Event()
        threading.Thread(target=self._cleanup, daemon=True, name="player-cleanup").start()

    def _registra_sessione(self, sid, sessione):
        with self.lock:
            if self._in_chiusura:
                raise ErrorePlayer("Il player si sta chiudendo", 503)
            if len(self.sessions) >= self.LIMITE_SESSIONI:
                self._scadi(time.monotonic())
            if len(self.sessions) >= self.LIMITE_SESSIONI:
                self._libera_posto(sessione.get("chi"))
            if len(self.sessions) >= self.LIMITE_SESSIONI:
                raise ErrorePlayer("Limite di riproduzioni contemporanee raggiunto", 503)
            self.sessions[sid] = sessione

    def _libera_posto(self, chi):
        """I posti sono finiti: chi apre un video lascia il suo di prima, rimasto aperto se l'app è caduta o la rete è mancata.
        Sul PC possono esserci più finestre: lì si chiude solo un video che non chiede niente da un po'."""
        ora = time.monotonic()
        suoi = [k for k, v in self.sessions.items() if chi is not None and v.get("chi") == chi and (chi or ora - v.get("last", 0) > 20)]
        if suoi:
            vecchia = min(suoi, key=lambda k: self.sessions[k].get("last", 0))
            self._termina(self.sessions.pop(vecchia))

    @staticmethod
    def _next(dati, ident, st, ep):
        try:
            serie = dati._trova_serie(ident)
            if not serie:
                return None
            voci = sorted(
                (int(a), int(b), percorso)
                for a, episodi in serie.get("locale", {}).items()
                for b, percorso in episodi.items()
                if str(a).isdigit() and str(b).isdigit() and isinstance(percorso, str)
            )
            prossimo = next(
                ((a, b, percorso) for a, b, percorso in voci if (a, b) > (int(st), int(ep)) and (a == 0) == (int(st) == 0)),   # dopo l'ultimo speciale non si torna al primo episodio
                None,
            )
            if not prossimo:
                return None
            from core import media
            return {
                "st": prossimo[0],
                "ep": prossimo[1],
                "saltati": len(media.saltati(serie, (int(st), int(ep)), prossimo[:2])) if int(st) else 0,   # se ne mancano in mezzo non parte da solo
                "titolo": prossimo[2].replace("\\", "/").rsplit("/", 1)[-1].rsplit(".", 1)[0],
            }
        except Exception:
            return None

    def _session(self, sid):
        if not isinstance(sid, str) or not re.fullmatch(r"[a-f0-9]{32}", sid):
            raise ErrorePlayer()
        with self.lock:
            sessione = self.sessions.get(sid)
            if not sessione:
                raise ErrorePlayer()
            sessione["last"] = time.monotonic()
            return dict(sessione)

    def info_propria(self, dati, corpo, percorso, info, dispositivo=None, audio=None, posizione=0, larghezza=None, taglio=None, access_suffix="", incidi=None, voci=False, banda=None, contesto_profilo=None):
        """Il video preparato da MyCinema (core/conversione.py)."""
        from core import conversione, diretto, profili
        if contesto_profilo is None:
            contesto_profilo = profili.contesto_attivo()
        inizio = time.monotonic()
        try:
            lavoro = conversione.Conversione(percorso, info, dispositivo, audio, larghezza, taglio, incidi, voci, banda)
        except (conversione.ErroreConversione, OSError) as exc:
            raise ErrorePlayer(str(exc), 503) from exc
        lavoro.partenza = max(0, sum(t <= posizione for t in lavoro.tagli[:-1]) - 1)
        if lavoro.mp4:   # l'inizio comune serve subito, e il lettore non aspetta: nasce con il primo pezzo da guardare
            try:
                lavoro.pezzo_mp4(None)
            except (conversione.ErroreConversione, OSError, subprocess.TimeoutExpired) as exc:
                lavoro.chiudi()
                raise ErrorePlayer(str(exc), 503) from exc
        sid, film = uuid.uuid4().hex, bool(corpo.get("film"))
        try:
            self._registra_sessione(sid, {
                "lavoro": lavoro, "chi": impostazioni.dispositivo.get(), "dal_pc": dispositivo is None, "titolo": dict(corpo), "durata": lavoro.durata, "mode": lavoro.modalita,
                "avviata": False, "pos": None, "richiesta": inizio, "preparata": time.monotonic(), "last": time.monotonic(),
                "in_visione": time.monotonic(), "access_suffix": access_suffix, "contesto_profilo": contesto_profilo})
        except ErrorePlayer:
            lavoro.chiudi()
            raise
        nomi, scelta = diretto.nomi(info, (lavoro.piano["audio"] or {}).get("lingua") or ""), (lavoro.piano["audio"] or {}).get("indice")
        def traccia(voce, nome):
            return {"nome": " · ".join(x for x in (nome["titolo"] or nome["lingua"],) if x) or f"Traccia {voce['indice']}", **nome}
        risorsa = "/api/video/risorsa?sid=" + sid + "&r="
        v = info.get("video") or {}
        suono = lavoro.piano["audio"] or {}
        logging.info("player: CineFresh, %s, %d pezzi, preparazione %.1f s, da %s; audio %s; %s %sx%s %s", lavoro.modalita, lavoro.pezzi, time.monotonic() - inizio, round(posizione),
                     " ".join(str(x) for x in (suono.get("codec"), suono.get("canali"), "com'è" if lavoro.piano["copia_audio"] and lavoro.modalita == "copia" else "in " + str(lavoro.piano["codec_audio"])) if x),
                     v.get("codec"), v.get("larghezza"), v.get("altezza"), " ".join(str(v[k]) for k in ("profilo", "trasferimento") if v.get(k)) + (f" Dolby Vision {v.get('dv_profilo')}" if v.get("dolby_vision") else ""))
        return {"sessione": sid, "modalita": "conversione", "motore": "mycinema", "flusso": "/api/video/flusso.m3u8?sid=" + sid + access_suffix,
                "flusso_completo": risorsa + "m" + access_suffix,
                "titolo": os.path.basename(percorso)[:250], "versione": "", "durata_secondi": round(lavoro.durata, 1), "durata_ticks": int(lavoro.durata * 1e7),
                "misura_file": diretto.misura_file(info), "posizione_secondi": posizione, "posizione_ticks": int(posizione * 1e7), "misure": list(lavoro.misure), "misure_nel_tempo": lavoro.misure_nel_tempo(),
                "audio": [dict(traccia(a, n), attiva=a["indice"] == scelta) for a, n in zip(info["audio"], nomi["audio"])], "audio_selezionato": scelta,
                "sottotitoli": [dict(traccia(s, n), url=risorsa + f"s{s['indice']}" + access_suffix) for s, n in zip(info["sottotitoli"], nomi["sottotitoli"]) if not n["immagine"]],
                "voci": bool(lavoro.piano.get("voci")), "da_disegnare": [traccia(s, n) for s, n in zip(info["sottotitoli"], nomi["sottotitoli"]) if n["immagine"]], "disegnato": lavoro.piano.get("incidi"),
                "segmenti": [], "prossimo": None if film else self._next(dati, corpo["serie"], corpo["st"], corpo["ep"])}

    def apri(self, sid, resource=None):
        sessione = self._session(sid)
        from core import conversione
        lavoro = sessione["lavoro"]
        def testo(tipo, contenuto):
            return {"status": 200, "headers": {"Content-Type": tipo}, "body": contenuto.encode("utf-8"), "response": None}
        try:
            if resource is None:
                return testo("application/vnd.apple.mpegurl", lavoro.elenco(lambda n: f"/api/video/risorsa?sid={sid}&r=p{n}{sessione['access_suffix']}",
                                                                              f"/api/video/risorsa?sid={sid}&r=i{sessione['access_suffix']}" if lavoro.mp4 else ""))
            def altra(r):
                return f"/api/video/risorsa?sid={sid}&r={r}{sessione['access_suffix']}" if r else f"/api/video/flusso.m3u8?sid={sid}{sessione['access_suffix']}"
            if resource == "m":
                return testo("application/vnd.apple.mpegurl", lavoro.elenco_completo(altra))
            m = re.fullmatch(r"[st](\d{1,4})(?:-(\d{1,6}))?", resource)
            if m and int(m[1]) not in lavoro.piano["sottotitoli"]:
                raise ErrorePlayer()
            if m and resource[0] == "t":
                if m[2] is None:
                    return testo("application/vnd.apple.mpegurl", lavoro.elenco(lambda n: altra(f"t{m[1]}-{n}")))
                if int(m[2]) >= lavoro.pezzi:
                    raise ErrorePlayer()
                if lavoro.impaziente:
                    return {"status": 200, "headers": {"Content-Type": "text/vtt; charset=utf-8"}, "body": None, "response": conversione.PezzoInArrivo(lavoro, int(m[2]), m[1])}
                return testo("text/vtt; charset=utf-8", lavoro.testo_del_pezzo(m[1], int(m[2])))
            if m and m[2] is None:
                return testo("text/vtt; charset=utf-8", lavoro.sottotitoli(m[1]))
            if lavoro.mp4 and resource == "i":
                return {"status": 200, "headers": {"Content-Type": "video/mp4"}, "body": lavoro.pezzo_mp4(None), "response": None}
            if lavoro.impaziente and (m := re.fullmatch(r"p(\d{1,6})", resource)):
                if int(m[1]) >= lavoro.pezzi:
                    raise ErrorePlayer()
                return {"status": 200, "headers": {"Content-Type": "video/mp4" if lavoro.mp4 else conversione.TIPO}, "body": None, "response": conversione.PezzoInArrivo(lavoro, int(m[1]))}
            if m := re.fullmatch(r"p(\d{1,6})", resource):
                pezzo = open(lavoro.pezzo(int(m[1])), "rb")
                return {"status": 200, "headers": {"Content-Type": conversione.TIPO, "Content-Length": os.fstat(pezzo.fileno()).st_size}, "body": None, "response": pezzo}
        except (conversione.ErroreConversione, OSError) as exc:
            raise ErrorePlayer(str(exc) if isinstance(exc, conversione.ErroreConversione) else "Risorsa video non disponibile", 404) from exc
        raise ErrorePlayer()

    @staticmethod
    def _posizione(valore):
        """Posizione mandata dal browser, in secondi: None se assente o non valida."""
        if valore in (None, ""):
            return None
        try:
            pos = float(valore)
        except (TypeError, ValueError):
            return None
        return pos if 0 <= pos <= 86400 else None

    @staticmethod
    def _sequenza(valore):
        if valore in (None, ""):
            return None
        if not re.fullmatch(r"[0-9]{1,16}", str(valore)) or not 1 <= int(valore) <= 2**53 - 1:
            raise ErrorePlayer("Sequenza di avanzamento non valida", 400)
        return int(valore)

    @staticmethod
    def _posizione_corrente(sessione, pos, sequenza):
        """I ping HTTP possono raggiungere il server fuori ordine dopo un seek."""
        if pos is None:
            return False
        ultima = sessione.get("sequenza_posizione")
        if ultima is not None and (sequenza is None or sequenza <= ultima):
            return False
        if sequenza is not None:
            sessione["sequenza_posizione"] = sequenza
        sessione["pos"] = pos
        return True

    def ping(self, sid, pos=None, pausa=False, sequenza=None):
        self._session(sid)
        pos = self._posizione(pos)
        sequenza = self._sequenza(sequenza)
        with self.lock:
            sessione = self.sessions.get(sid)
            if sessione is None:
                raise ErrorePlayer()
            if self._posizione_corrente(sessione, pos, sequenza):
                if not pausa:
                    sessione["in_visione"] = time.monotonic()
                if not sessione.get("avviata") or sessione.get("pausa") != bool(pausa):
                    sessione["pausa"] = bool(pausa)
                    self._risveglio_cleanup.set()
                if not sessione.get("avviata"):
                    sessione["avviata"] = True
                    if sessione.get("preparata"):
                        logging.info("player: %s, preparazione %.1f s, prima immagine dopo %.1f s", sessione.get("mode"),
                                     sessione["preparata"] - sessione["richiesta"], time.monotonic() - sessione["richiesta"])
        self._annota(sessione)
        return True

    def _annota(self, sessione, fine=False):
        """Il punto va subito nel registro: un altro dispositivo può aprire il titolo un attimo dopo.

        Fermi sullo stesso punto non si annota di nuovo: chi è rimasto in pausa non deve coprire chi è andato avanti."""
        pos, prima = sessione.get("pos"), sessione.get("pos_annotata")
        if not self.al_punto or pos is None or not sessione.get("titolo"):
            return
        # Dal PC è MyCinema a segnare come visto alla fine; l'app della TV e del telefono lo fanno da sé.
        fine = fine and sessione.get("dal_pc", False)
        if not fine and prima is not None and abs(pos - prima) < .5:
            return
        try:
            from core import profili
            # A conversion may outlive the active profile, including A → B → A.
            # Guard the callback itself, not just the earlier profile lookup.
            with profili.mantieni_attivo():
                if sessione.get("contesto_profilo") != profili.contesto_attivo():
                    return
                sessione["pos_annotata"] = pos
                if sessione.get("dal_pc", False):
                    self.al_punto(sessione["titolo"], pos, sessione.get("durata") or 0,
                                  *((True, prima is not None and abs(pos - prima) < .5) if fine else ()))
                else:
                    # Native apps send their own authoritative resume points. This ping is only a fallback.
                    self.al_punto(sessione["titolo"], pos, sessione.get("durata") or 0, False, False, True)
        except Exception:
            logging.exception("punto di ripresa non annotato")

    def _termina(self, sessione):
        """Il punto finale, poi FFmpeg si ferma e la cartella dei pezzi sparisce, senza far aspettare chi ha chiuso."""
        self._annota(sessione, True)
        threading.Thread(target=sessione["lavoro"].chiudi, daemon=True, name="player-chiusura").start()

    def chiudi(self, sid, pos=None, sequenza=None):
        pos = self._posizione(pos)
        sequenza = self._sequenza(sequenza)
        with self.lock:
            sessione = self.sessions.pop(sid, None)
            if sessione is None:
                return False
            self._risveglio_cleanup.set()
            if self._posizione_corrente(sessione, pos, sequenza):
                sessione["avviata"] = True
        self._termina(sessione)
        return True

    def scorte(self):
        """What the PC has ready for each video being watched: one line for the log when a player runs dry."""
        with self.lock:
            lavori = [s["lavoro"] for s in self.sessions.values() if not s.get("pausa")]
        return "; ".join(x.scorta() for x in lavori)

    def in_uso(self):
        """True se qualcuno sta guardando dal player (telefono, app o browser): il PC non deve andare a riposo.
        Conta la riproduzione e le pause brevi; un player lasciato in pausa per ore non tiene sveglio il PC."""
        ora = time.monotonic()
        with self.lock:
            return any(ora - s.get("last", 0) <= self.TTL_SESSIONE
                       and ora - s.get("in_visione", 0) <= self.PAUSA_SVEGLIO
                       for s in self.sessions.values())

    def in_riproduzione(self):
        """Active playback only, independent of fullscreen/PiP/window visibility."""
        ora = time.monotonic()
        with self.lock:
            return any(s.get("avviata") and not s.get("pausa")
                       and ora - s.get("last", 0) <= self.TTL_SESSIONE
                       and ora - s.get("in_visione", 0) <= self.PAUSA_SVEGLIO
                       for s in self.sessions.values())

    def _scadi(self, ora):
        with self.lock:
            chiuse = [self.sessions.pop(sid) for sid in [k for k, v in self.sessions.items() if ora - v.get("last", 0) > self.TTL_SESSIONE]]
        for sessione in chiuse:
            self._termina(sessione)
        return len(chiuse)

    def _cleanup(self):
        # Windows execution state belongs to the calling thread. Reuse this
        # persistent worker so player start/pause/close need not wait for the
        # slower guardian, and releasing it cannot clear other holds.
        sveglio = False
        try:
            while not self.stop.is_set():
                self._risveglio_cleanup.clear()
                self._scadi(time.monotonic())
                richiesto = self.in_riproduzione()
                if richiesto:
                    try:
                        richiesto = bool(impostazioni.carica().get("sveglio_streaming", True))
                    except Exception:
                        logging.debug("impostazione riposo player", exc_info=True)
                if richiesto != sveglio:
                    pc.tieni_sveglio(richiesto)
                    sveglio = richiesto
                if not self.stop.is_set():
                    self._risveglio_cleanup.wait(30)
        finally:
            if sveglio:
                pc.tieni_sveglio(False)

    def chiudi_tutte(self):
        with self.lock:
            self._in_chiusura = True
            self.stop.set()
            self._risveglio_cleanup.set()
            vecchie = list(self.sessions.values())
            self.sessions.clear()
        for sessione in vecchie:
            self._annota(sessione, True)
            sessione["lavoro"].chiudi()
