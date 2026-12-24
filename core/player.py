"""Proxy Jellyfin server-side per il player web: nessun token viene inviato al browser."""
import collections
import json
import logging
import os
import posixpath
import re
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

from core import streaming


class ErrorePlayer(Exception):
    def __init__(self, m="Video non disponibile", codice=404):
        super().__init__(m)
        self.codice = codice


def _h(token, device=None):
    cliente = streaming.CLIENTE
    if device:
        cliente = cliente.replace('DeviceId="devicedesk-pc"', f'DeviceId="{device}"')
    valore = cliente + f', Token="{token}"'
    return {"Authorization": valore, "X-Emby-Authorization": valore, "Accept": "*/*"}


def _url(percorso, server=None):
    return urllib.parse.urljoin((server or streaming.INDIRIZZO).rstrip("/") + "/", percorso.lstrip("/"))


def _safe(url):
    parti = urllib.parse.urlsplit(url)
    query = [
        (k, v) for k, v in urllib.parse.parse_qsl(parti.query, keep_blank_values=True)
        if k.lower() not in (
            "api_key", "apikey", "token", "accesstoken", "access_token",
            "x-emby-token", "authorization",
        )
    ]
    return urllib.parse.urlunsplit((
        parti.scheme, parti.netloc, parti.path, urllib.parse.urlencode(query), ""
    ))


def _limita_larghezza(url, sorgente, larghezza, copiabili=("h264",)):
    """Chiede a Jellyfin di convertire alla misura dello schermo: un film 4K su uno schermo Full HD parte prima.

    Vale solo quando il video va comunque ricodificato: ciò che il lettore sa leggere viene copiato
    e il limite lo farebbe convertire."""
    try:
        schermo = max(1280, int(larghezza))
    except (TypeError, ValueError):
        return url
    video = next((v for v in sorgente.get("MediaStreams") or [] if str(v.get("Type") or "").lower() == "video"), {})
    if str(video.get("Codec") or "h264").lower() in copiabili or int(video.get("Width") or 0) <= schermo:
        return url
    parti = urllib.parse.urlsplit(url)
    query = [(k, v) for k, v in urllib.parse.parse_qsl(parti.query, keep_blank_values=True)
             if k.lower() not in ("maxwidth", "maxheight", "width", "height")]
    return urllib.parse.urlunsplit(parti._replace(query=urllib.parse.urlencode(query + [("MaxWidth", schermo)])))


def _id_normale(valore):
    """ID di Jellyfin confrontabili: senza trattini e in minuscolo (GUID «D» e «N» sono lo stesso ID)."""
    return str(valore or "").replace("-", "").lower()


def _forma(percorso):
    """Il percorso con gli ID sostituiti dalla loro lunghezza: utile nel registro, senza dati di Jellyfin."""
    return re.sub(r"[0-9A-Fa-f-]{16,}", lambda m: f"<id:{len(m.group(0))}>", percorso)[:200]


# Cosa può dichiarare l'app del telefono: solo nomi conosciuti finiscono nella richiesta a Jellyfin.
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


def _profilo_nativo(d):
    """L'app legge i file com'è scritto; se manca solo il codec audio Jellyfin copia il video e converte l'audio."""
    gamma = "SDR|DOVIWithSDR" + ("|HDR10|HDR10Plus|HLG|DOVIWithHDR10|DOVIWithHDR10Plus|DOVIWithHLG" if d["hdr"] else "")
    return {
        "Name": "MyCinema Android",
        "MaxStreamingBitrate": 200000000,
        "DirectPlayProfiles": [{
            "Container": "mkv,mp4,m4v,mov,webm,ts,mpegts,avi", "Type": "Video",
            "VideoCodec": ",".join(d["video"]), "AudioCodec": ",".join(d["audio"]),
        }],
        "TranscodingProfiles": [{
            "Container": "mp4", "Type": "Video", "Protocol": "hls", "Context": "Streaming",
            "VideoCodec": ",".join(c for c in ("hevc", "h264") if c in d["video"]),
            "AudioCodec": ",".join(c for c in ("aac", "ac3", "eac3") if c in d["audio"]), "MaxAudioChannels": "6",
        }],
        "CodecProfiles": [{
            "Type": "Video", "Codec": "hevc,av1,vp9",
            "Conditions": [{"Condition": "EqualsAny", "Property": "VideoRangeType", "Value": gamma, "IsRequired": False}],
        }],
        "SubtitleProfiles": [{"Format": f, "Method": "Embed"} for f in ("srt", "subrip", "ass", "ssa", "pgssub", "dvdsub", "vtt")]
                            + [{"Format": f, "Method": "External"} for f in ("vtt", "srt")],
    }


def _profile(dispositivo=None):
    if dispositivo:
        return _profilo_nativo(dispositivo)
    return {
        "Name": "MyCinema Web",
        "MaxStreamingBitrate": 100000000,
        "DirectPlayProfiles": [{
            "Container": "mp4,webm", "Type": "Video",
            "VideoCodec": "h264,vp8,vp9", "AudioCodec": "aac,mp3,opus",
        }],
        "TranscodingProfiles": [{
            "Container": "ts", "Type": "Video", "VideoCodec": "h264",
            "AudioCodec": "aac", "Protocol": "hls", "Context": "Streaming",
            "MaxAudioChannels": "2",
        }],
        "SubtitleProfiles": [
            {"Format": "vtt", "Method": "External"},
            {"Format": "srt", "Method": "External"},
        ],
    }


class GestorePlayer:
    LIMITE_SESSIONI = 3
    LIMITE_RISORSE = 5000
    TTL_SESSIONE = 120
    ATTESA_FINE = 20

    def __init__(self, alla_fine=None, al_punto=None):
        # al_punto(titolo, posizione, durata): il punto raggiunto, subito e senza passare da Jellyfin
        self.al_punto = al_punto
        # chiamata dopo che la posizione finale è arrivata a Jellyfin (chiusura, app lasciata, sessione scaduta):
        # serve ad aggiornare «Continua a guardare» anche sugli altri dispositivi
        self.alla_fine = alla_fine
        self.lock = threading.RLock()
        self.sessions = collections.OrderedDict()
        self._invii = {}
        self._chiusure = {}
        self._in_chiusura = False
        self.stop = threading.Event()
        self._risveglio_cleanup = threading.Event()
        threading.Thread(target=self._cleanup, daemon=True, name="player-cleanup").start()

    @staticmethod
    def _json(metodo, url, token, body=None, device=None):
        dati = json.dumps(body).encode("utf-8") if body is not None else None
        richiesta = urllib.request.Request(
            url, data=dati, method=metodo, headers=_h(token, device)
        )
        if body is not None:
            richiesta.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(richiesta, timeout=30) as risposta:
                testo = risposta.read().decode("utf-8", "replace")
                return json.loads(testo) if testo.strip() else {}
        except urllib.error.HTTPError as exc:
            logging.warning("player: Jellyfin ha risposto %s a %s %s", exc.code, metodo,
                            _forma(urllib.parse.urlsplit(url).path))
            codice = 404 if exc.code in (400, 404) else 502
            raise ErrorePlayer("Richiesta Jellyfin rifiutata", codice) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ErrorePlayer("Jellyfin non raggiungibile", 503) from exc

    def _resolve(self, dati, tipo, ident, st, ep):
        if not isinstance(ident, str) or not ident or len(ident) > 180:
            raise ErrorePlayer()
        if tipo == "film":
            percorso = dati.percorso({"film": ident})
        elif tipo in ("episodio", "serie", "anime"):
            if not isinstance(st, str) or len(st) > 6 or not re.fullmatch(r"[0-9]+", st):
                raise ErrorePlayer()
            if not isinstance(ep, str) or len(ep) > 6 or not re.fullmatch(r"[0-9]+", ep):
                raise ErrorePlayer()
            stagione, episodio = int(st), int(ep)
            if stagione < 0 or episodio < 1:
                raise ErrorePlayer()
            percorso = dati.percorso({"serie": ident, "st": stagione, "ep": episodio})
            if not isinstance(percorso, str) or not percorso or not os.path.isfile(percorso):
                aggiorna = getattr(dati, "richiedi_libreria_episodio", None)
                if aggiorna is not None:
                    aggiorna(ident)
                raise ErrorePlayer("Questo episodio non è ancora su Jellyfin: riprova tra poco")
        else:
            raise ErrorePlayer()
        if not isinstance(percorso, str) or not percorso:
            raise ErrorePlayer()
        try:
            # La ricerca parte esclusivamente dal percorso locale già noto a MyCinema.
            item = streaming._id_di({"percorso": percorso})
            if not item and tipo != "film":
                item = streaming._cerca_id_percorso(percorso)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            # Una ricerca fallita non dimostra che il file manchi dalla libreria.
            logging.warning("player: ricerca Jellyfin non raggiungibile (%s)", type(exc).__name__)
            raise ErrorePlayer("Jellyfin non raggiungibile", 503) from exc
        except Exception as exc:
            # Non riportare dettagli, percorsi o credenziali dell'eccezione al client.
            logging.warning("player: ricerca Jellyfin non riuscita (%s)", type(exc).__name__)
            raise ErrorePlayer("Richiesta Jellyfin rifiutata", 502) from exc
        if not isinstance(item, str) or not item:
            if tipo != "film":
                raise ErrorePlayer("Questo episodio non è ancora su Jellyfin: riprova tra poco")
            raise ErrorePlayer()
        return percorso, item

    @staticmethod
    def _tracks(sorgente):
        flussi = []
        for media in sorgente.get("MediaSources") or []:
            flussi.extend(media.get("MediaStreams") or [])
        flussi.extend(sorgente.get("MediaStreams") or [])
        audio, sottotitoli = [], []
        for indice, traccia in enumerate(flussi):
            tipo = str(traccia.get("Type") or "").lower()
            try:
                numero = int(traccia.get("Index", indice))
            except (TypeError, ValueError):
                numero = indice
            voce = {
                "indice": numero,
                "nome": str(
                    traccia.get("DisplayTitle") or traccia.get("Title")
                    or traccia.get("Language") or f"Traccia {indice + 1}"
                )[:100],
                "lingua": str(traccia.get("Language") or "")[:20],
            }
            if tipo == "audio":
                audio.append(voce)
            elif tipo == "subtitle":
                sottotitoli.append(dict(
                    voce,
                    formato=str(traccia.get("Codec") or "").lower(),
                    immagine=traccia.get("IsTextSubtitleStream") is False,
                ))
        return audio, sottotitoli

    def _segmenti(self, item, token):
        """Sigla, riassunto e titoli di coda da Jellyfin (Intro Skipper), in secondi; [] se non ci sono."""
        try:
            r = self._json("GET", _url(
                f"/MediaSegments/{urllib.parse.quote(item)}"
                "?includeSegmentTypes=Intro&includeSegmentTypes=Recap&includeSegmentTypes=Outro"), token) or {}
        except Exception as exc:   # plugin assente, Jellyfin vecchio o errore: il player funziona lo stesso
            logging.info("player: segmenti Jellyfin non disponibili (%s)", type(exc).__name__)
            return []
        voci = r.get("Items", []) if isinstance(r, dict) else None
        if not isinstance(voci, list):
            logging.warning("player: risposta segmenti Jellyfin non valida")
            return []
        out = []
        for voce in voci:
            if not isinstance(voce, dict):
                continue
            tipo = {"intro": "sigla", "recap": "riassunto", "outro": "coda"}.get(str(voce.get("Type") or "").lower())
            try:
                inizio, fine = int(voce.get("StartTicks")) / 1e7, int(voce.get("EndTicks")) / 1e7
            except (TypeError, ValueError, OverflowError):
                continue
            if tipo and 0 <= inizio < fine and fine - inizio >= 2:
                out.append({"tipo": tipo, "inizio": round(inizio, 2), "fine": round(fine, 2)})
        logging.info("player: segmenti Jellyfin utilizzabili: %d su %d", len(out), len(voci))
        return sorted(out, key=lambda x: x["inizio"])[:10]

    def _registra_sessione(self, sid, sessione):
        with self.lock:
            if self._in_chiusura:
                motivo = "Il player si sta chiudendo"
            else:
                if len(self.sessions) >= self.LIMITE_SESSIONI:
                    self._scadi(time.monotonic())
                if len(self.sessions) < self.LIMITE_SESSIONI:
                    self.sessions[sid] = sessione
                    return
                motivo = "Limite di riproduzioni contemporanee raggiunto"
        # Una richiesta rifiutata può avere già ottenuto una transcodifica:
        # arresta solo quella, senza toccare le sessioni attive degli altri.
        self._stop_encoding(sessione)
        raise ErrorePlayer(motivo, 503)


    def info(self, dati, ident, tipo, st="", ep="", bitrate=None, audio=None, posizione=None, access_suffix="",
             larghezza=None, dispositivo=None):
        inizio = time.monotonic()
        try:
            profilo = streaming.profili.id_attivo()
            server = streaming.INDIRIZZO
            token = streaming.token_attivo()
            if not token:
                raise ErrorePlayer("Jellyfin non configurato", 503)
            try:
                uid = streaming._id_utente(token)
            except (urllib.error.URLError, ConnectionError) as exc:
                # A server that is starting may briefly refuse/reset the first read.
                # Retry only a connection failure, never HTTP/authentication errors,
                # timeouts or the subsequent POST that creates a playback session.
                causa = exc.reason if isinstance(exc, urllib.error.URLError) else exc
                if isinstance(exc, urllib.error.HTTPError) or not isinstance(causa, ConnectionError):
                    raise
                if self.stop.wait(0.5):
                    raise
                if (profilo != streaming.profili.id_attivo() or server != streaming.INDIRIZZO
                        or streaming.token_attivo() != token):
                    raise ErrorePlayer("Il profilo Jellyfin attivo è cambiato: riprova", 403) from exc
                logging.info("player: nuovo tentativo di verifica identità Jellyfin")
                uid = streaming._id_utente(token)
            if streaming.token_attivo() != token:
                raise ErrorePlayer("Il profilo Jellyfin attivo è cambiato: riprova", 403)
        except ErrorePlayer:
            raise
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            logging.warning("player: verifica identità Jellyfin non raggiungibile (%s)", type(exc).__name__)
            raise ErrorePlayer("Jellyfin non raggiungibile", 503) from exc
        except Exception as exc:
            logging.warning("player: verifica identità Jellyfin non riuscita (%s)", type(exc).__name__)
            raise ErrorePlayer("Richiesta Jellyfin rifiutata", 502) from exc
        percorso, item = self._resolve(dati, tipo, ident, st, ep)
        if streaming.token_attivo() != token:
            raise ErrorePlayer("Il profilo Jellyfin attivo è cambiato: riprova", 403)

        sid = uuid.uuid4().hex
        device = "MyCinema-" + sid
        endpoint = _url(f"/Items/{item}/PlaybackInfo?userId={urllib.parse.quote(uid)}")
        corpo = {
            "DeviceProfile": _profile(dispositivo), "EnableDirectPlay": True,
            "EnableDirectStream": True, "EnableTranscoding": True,
        }
        if bitrate:
            try:
                corpo["MaxStreamingBitrate"] = max(1500000, min(int(bitrate), 100000000))
            except (TypeError, ValueError):
                pass
        posizione_secondi = None
        if posizione not in (None, ""):
            try:
                posizione_secondi = float(posizione)
                if not 0 <= posizione_secondi <= 86400:
                    raise ValueError
                corpo["StartTimeTicks"] = int(posizione_secondi * 10_000_000)
            except (TypeError, ValueError, OverflowError):
                raise ErrorePlayer("Posizione di riproduzione non valida", 400)
        try:
            risultato = self._json("POST", endpoint, token, corpo, device)
        except ErrorePlayer as exc:
            # Solo un 404 effettivo di Jellyfin può indicare un ID scaduto.
            # Non riprovare errori 400, di rete, di autorizzazione o di conversione.
            if not isinstance(exc.__cause__, urllib.error.HTTPError) or exc.__cause__.code != 404:
                raise
            try:
                nuovo = streaming._rinnova_id_percorso(percorso, item, token)
            except (urllib.error.URLError, TimeoutError, OSError) as causa:
                raise ErrorePlayer("Jellyfin non raggiungibile", 503) from causa
            except Exception as causa:
                logging.warning("player: rinnovo ID Jellyfin non riuscito (%s)", type(causa).__name__)
                raise ErrorePlayer("Richiesta Jellyfin rifiutata", 502) from causa
            if streaming.token_attivo() != token:
                raise ErrorePlayer("Il profilo Jellyfin attivo è cambiato: riprova", 403)
            if not isinstance(nuovo, str) or not nuovo or nuovo == item:
                raise
            item = nuovo
            endpoint = _url(f"/Items/{item}/PlaybackInfo?userId={urllib.parse.quote(uid)}")
            logging.info("player: ID Jellyfin rinnovato, nuovo tentativo")
            risultato = self._json("POST", endpoint, token, corpo, device)
        sorgenti = risultato.get("MediaSources") or []
        if not sorgenti:
            raise ErrorePlayer("Nessuna sorgente riproducibile")
        sorgente = sorgenti[0]
        flussi_audio = [
            voce for voce in (sorgente.get("MediaStreams") or [])
            if str(voce.get("Type") or "").lower() == "audio"
        ]
        scelta_audio = None
        if audio not in (None, ""):
            try:
                indice_richiesto = int(audio)
            except (TypeError, ValueError):
                raise ErrorePlayer("Traccia audio non valida", 400)
            scelta_audio = next(
                (voce for voce in flussi_audio
                 if str(voce.get("Index", "")) == str(indice_richiesto)),
                None,
            )
            if scelta_audio is None:
                raise ErrorePlayer("Traccia audio non disponibile", 400)
        else:
            from core import diretto, lingua
            lingua_audio = diretto.CODICI[lingua.lingua_attiva()]
            scelta_audio = next((
                voce for voce in flussi_audio
                if str(voce.get("Language") or "").lower() in lingua_audio
            ), None)
            if scelta_audio is None and flussi_audio:
                scelta_audio = next((voce for voce in flussi_audio if voce.get("IsDefault")), flussi_audio[0])
        if scelta_audio is not None and sorgente.get("Id") and scelta_audio.get("Index") is not None:
            audio_predefinito = next(
                (voce for voce in flussi_audio if voce.get("IsDefault")), flussi_audio[0]
            )
            # L'app nativa sceglie la traccia dentro al file: non serve preparare un flusso apposta.
            if not dispositivo and (audio not in (None, "") or (
                len(flussi_audio) > 1
                and str(scelta_audio.get("Index")) != str(audio_predefinito.get("Index"))
            )):
                # Selezionare una traccia diversa richiede almeno il remux: DirectPlay non può
                # garantire che il browser riceva proprio lo stream audio richiesto.
                corpo["EnableDirectPlay"] = False
            corpo.update({
                "MediaSourceId": sorgente["Id"],
                "AudioStreamIndex": int(scelta_audio["Index"]),
            })
            risultato = self._json("POST", endpoint, token, corpo, device)
            sorgenti = risultato.get("MediaSources") or sorgenti
            sorgente = next(
                (voce for voce in sorgenti if voce.get("Id") == corpo["MediaSourceId"]),
                sorgenti[0],
            )

        media_id = str(sorgente.get("Id") or "")
        diretta = bool(sorgente.get("SupportsDirectPlay"))
        play = str(risultato.get("PlaySessionId") or "")
        if not diretta and not play:
            raise ErrorePlayer("Jellyfin non ha creato una sessione di conversione", 502)
        target = (
            sorgente.get("DirectStreamUrl")
            or f"/Videos/{item}/stream?static=true&mediaSourceId={media_id}"
        ) if diretta else (
            sorgente.get("TranscodingUrl")
            or f"/Videos/{item}/master.m3u8?mediaSourceId={media_id}&deviceId={device}&playSessionId={play}"
        )
        flusso = _safe(urllib.parse.urljoin(
            streaming.INDIRIZZO.rstrip("/") + "/", str(target).lstrip("/")
        ))
        if not diretta:
            flusso = _limita_larghezza(flusso, sorgente, larghezza, dispositivo["video"] if dispositivo else ("h264",))
        self._validate(flusso, item)
        dettagli = self._json(
            "GET",
            _url(
                f"/Users/{urllib.parse.quote(uid)}/Items/{urllib.parse.quote(item)}"
                "?Fields=UserData,MediaSources,MediaStreams"
            ),
            token,
        )
        segmenti = self._segmenti(item, token)
        tracce = dict(sorgente)
        if not tracce.get("MediaStreams"):
            tracce["MediaStreams"] = dettagli.get("MediaStreams") or []
        audio, sottotitoli = self._tracks(tracce)
        user_data = dettagli.get("UserData") or sorgente.get("UserData") or {}
        durata = int(sorgente.get("RunTimeTicks") or dettagli.get("RunTimeTicks") or 0)
        posizione = int(user_data.get("PlaybackPositionTicks") or 0)
        posizione_iniziale_ticks = (
            int(posizione_secondi * 10_000_000) if posizione_secondi is not None else posizione
        )
        avvio_flusso_ticks = int(posizione_secondi * 10_000_000) if posizione_secondi is not None else 0
        if profilo != streaming.profili.id_attivo() or server != streaming.INDIRIZZO or streaming.token_attivo() != token:
            raise ErrorePlayer("Il profilo Jellyfin attivo è cambiato: riprova", 403)
        self._registra_sessione(sid, {
            "profilo": profilo,
            "server": server,
            "utente": uid,
            "token": token,
            "item": item,
            "titolo": {"film": ident} if tipo == "film" else {"serie": ident, "st": st, "ep": ep},
            "durata": durata / 1e7,
            "url": flusso,
            "base": flusso,
            "device": device,
            "mode": "diretta" if diretta else "conversione",
            "play": play,
            "media_source_id": media_id,
            "audio": int(scelta_audio["Index"]) if scelta_audio is not None and scelta_audio.get("Index") is not None else None,
            "avviata": False,
            "pos": None,
            "start_ticks": avvio_flusso_ticks,
            "richiesta": inizio,
            "preparata": time.monotonic(),
            "last": time.monotonic(),
            "in_visione": time.monotonic(),
            "resources": collections.OrderedDict(),
            "access_suffix": access_suffix,
        })
        for sottotitolo in sottotitoli:
            if sottotitolo.get("immagine"):
                sottotitolo["non_disponibile"] = True
                continue
            indice = sottotitolo.get("indice")
            if indice is None or not media_id:
                sottotitolo["non_disponibile"] = True
                continue
            url_sottotitolo = _url(
                # Tempi sempre assoluti (inizio 0): è il browser ad allinearli se il flusso convertito parte più avanti.
                f"/Videos/{item}/{urllib.parse.quote(media_id)}/Subtitles/{int(indice)}/0/Stream.vtt"
            )
            self._validate(url_sottotitolo, item)
            sottotitolo["url"] = self._registra_risorsa(sid, url_sottotitolo, item)
        return {
            "sessione": sid,
            "titolo": str(
                sorgente.get("Name") or dettagli.get("Name")
                or percorso.replace("\\", "/").rsplit("/", 1)[-1]
            )[:250],
            "durata_ticks": durata,
            "durata_secondi": durata / 1e7 if durata else 0,
            "posizione_ticks": posizione_iniziale_ticks,
            "posizione_secondi": posizione_secondi if posizione_secondi is not None else posizione / 1e7,
            "audio": audio,
            "audio_selezionato": int(scelta_audio["Index"]) if scelta_audio is not None else None,
            "segmenti": segmenti,
            "sottotitoli": sottotitoli,
            "modalita": "diretta" if diretta else "conversione",
            "versione": str(sorgente.get("Name") or "Versione predefinita")[:150],
            "flusso": "/api/video/flusso?sid=" + sid + access_suffix,
            "prossimo": self._next(dati, ident, st, ep) if tipo != "film" else None,
        }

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
                ((a, b, percorso) for a, b, percorso in voci if (a, b) > (int(st), int(ep))),
                None,
            )
            if not prossimo:
                return None
            return {
                "st": prossimo[0],
                "ep": prossimo[1],
                "titolo": prossimo[2].replace("\\", "/").rsplit("/", 1)[-1].rsplit(".", 1)[0],
            }
        except Exception:
            return None

    @staticmethod
    def _validate(url, item):
        if not isinstance(url, str) or any(ord(carattere) < 32 or ord(carattere) == 127 for carattere in url):
            raise ErrorePlayer("URL Jellyfin non valido", 404)
        parti = urllib.parse.urlsplit(url)
        server = urllib.parse.urlsplit(streaming.INDIRIZZO)
        if (
            parti.scheme != server.scheme
            or parti.netloc.lower() != server.netloc.lower()
            or not isinstance(item, str)
            or not re.fullmatch(r"[A-Za-z0-9_-]+", item)
        ):
            raise ErrorePlayer("URL Jellyfin non valido", 404)

        percorso = parti.path
        for _ in range(10):
            if re.search(r"%(?:2f|5c)", percorso, re.IGNORECASE):
                raise ErrorePlayer("URL Jellyfin non valido", 404)
            decodificato = urllib.parse.unquote(percorso)
            if decodificato == percorso:
                break
            percorso = decodificato
        else:
            raise ErrorePlayer("URL Jellyfin non valido", 404)

        if "\\" in percorso or any(ord(carattere) < 32 or ord(carattere) == 127 for carattere in percorso):
            raise ErrorePlayer("URL Jellyfin non valido", 404)
        segmenti = percorso.split("/")
        # Il controllo esplicito dei segmenti dot è intenzionale: non basta affidarsi
        # alla normalizzazione, perché un traversal interno all'item può restare sotto /Videos/{item}.
        if any(segmento in (".", "..") for segmento in segmenti):
            raise ErrorePlayer("URL Jellyfin non valido", 404)
        if any(not segmento for segmento in segmenti[1:-1]):
            raise ErrorePlayer("URL Jellyfin non valido", 404)
        normalizzato = posixpath.normpath(percorso)
        # Jellyfin scrive i suoi URL con «/videos/» minuscolo e l'ID può arrivare in un altro formato
        # (GUID con i trattini o in maiuscolo) rispetto a quello dell'elenco della libreria: si confronta
        # l'ID normalizzato, restando legati a questo item.
        parti_percorso = normalizzato.split("/")
        if (
            len(parti_percorso) < 4
            or parti_percorso[0] != ""
            or parti_percorso[1].lower() != "videos"
            or _id_normale(parti_percorso[2]) != _id_normale(item)
        ):
            logging.warning("player: URL Jellyfin rifiutato, forma %s (item atteso: %d caratteri)",
                            _forma(normalizzato), len(item))
            raise ErrorePlayer("URL Jellyfin non valido", 404)

    def _session(self, sid):
        if not isinstance(sid, str) or not re.fullmatch(r"[a-f0-9]{32}", sid):
            raise ErrorePlayer()
        with self.lock:
            sessione = self.sessions.get(sid)
            if not sessione:
                raise ErrorePlayer()
            sessione["last"] = time.monotonic()
            sessione.setdefault("resources", collections.OrderedDict())
            sessione.setdefault("access_suffix", "")
            return dict(sessione)

    def _registra_risorsa(self, sid, url, item):
        self._validate(url, item)
        with self.lock:
            sessione = self.sessions.get(sid)
            if not sessione:
                raise ErrorePlayer()
            risorse = sessione.setdefault("resources", collections.OrderedDict())
            per_url = sessione.setdefault(
                "resources_by_url", {valore: chiave for chiave, valore in risorse.items()}
            )
            rid = per_url.get(url)
            if rid and rid in risorse:
                risorse.move_to_end(rid)
            else:
                rid = uuid.uuid4().hex
                risorse[rid] = url
                per_url[url] = rid
                while len(risorse) > self.LIMITE_RISORSE:
                    rimosso, url_rimossa = risorse.popitem(last=False)
                    if per_url.get(url_rimossa) == rimosso:
                        per_url.pop(url_rimossa, None)
            return "/api/video/risorsa?sid=" + sid + "&r=" + rid + sessione.get("access_suffix", "")

    def info_propria(self, dati, corpo, percorso, info, dispositivo=None, audio=None, posizione=0, larghezza=None, taglio=None, access_suffix="", incidi=None, voci=False):
        """Il video preparato da MyCinema (core/conversione.py): stesse sessioni, stessi limiti, nessun Jellyfin."""
        from core import conversione, diretto
        inizio = time.monotonic()
        try:
            lavoro = conversione.Conversione(percorso, info, dispositivo, audio, larghezza, taglio, incidi, voci)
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
                "lavoro": lavoro, "dal_pc": dispositivo is None, "token": "", "item": "", "url": "", "titolo": dict(corpo), "durata": lavoro.durata, "mode": lavoro.modalita,
                "avviata": False, "pos": None, "richiesta": inizio, "preparata": time.monotonic(), "last": time.monotonic(),
                "in_visione": time.monotonic(), "resources": collections.OrderedDict(), "access_suffix": access_suffix})
        except ErrorePlayer:
            lavoro.chiudi()
            raise
        nomi, scelta = diretto.nomi(info, (lavoro.piano["audio"] or {}).get("lingua") or ""), (lavoro.piano["audio"] or {}).get("indice")
        def traccia(voce, nome):
            return {"nome": " · ".join(x for x in (nome["titolo"] or nome["lingua"],) if x) or f"Traccia {voce['indice']}", **nome}
        risorsa = "/api/video/risorsa?sid=" + sid + "&r="
        logging.info("player: MyCinema, %s, %d pezzi, preparazione %.1f s", lavoro.modalita, lavoro.pezzi, time.monotonic() - inizio)
        return {"sessione": sid, "modalita": "conversione", "motore": "mycinema", "flusso": "/api/video/flusso.m3u8?sid=" + sid + access_suffix,
                "flusso_completo": risorsa + "m" + access_suffix,
                "titolo": os.path.basename(percorso)[:250], "versione": "", "durata_secondi": round(lavoro.durata, 1), "durata_ticks": int(lavoro.durata * 1e7),
                "posizione_secondi": posizione, "posizione_ticks": int(posizione * 1e7), "misure": list(lavoro.misure),
                "audio": [dict(traccia(a, n), attiva=a["indice"] == scelta) for a, n in zip(info["audio"], nomi["audio"])], "audio_selezionato": scelta,
                "sottotitoli": [dict(traccia(s, n), url=risorsa + f"s{s['indice']}" + access_suffix) for s, n in zip(info["sottotitoli"], nomi["sottotitoli"]) if not n["immagine"]],
                "voci": bool(lavoro.piano.get("voci")), "da_disegnare": [traccia(s, n) for s, n in zip(info["sottotitoli"], nomi["sottotitoli"]) if n["immagine"]], "disegnato": lavoro.piano.get("incidi"),
                "segmenti": [], "prossimo": None if film else self._next(dati, corpo["serie"], corpo["st"], corpo["ep"])}

    def _apri_propria(self, sid, sessione, resource):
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

    def apri(self, sid, resource=None, range_header=None):
        sessione = self._session(sid)
        if sessione.get("lavoro"):
            return self._apri_propria(sid, sessione, resource)
        if resource is None:
            url = sessione["url"]
        else:
            with self.lock:
                url = sessione.get("resources", {}).get(resource)
            if not url:
                raise ErrorePlayer()
        self._validate(url, sessione["item"])
        intestazioni = _h(sessione["token"], sessione.get("device"))
        if range_header and re.fullmatch(r"bytes=\d*-\d*", range_header.strip()):
            intestazioni["Range"] = range_header.strip()
        try:
            risposta = urllib.request.urlopen(
                urllib.request.Request(url, headers=intestazioni), timeout=30
            )
        except urllib.error.HTTPError as exc:
            codice = exc.code if exc.code in (404, 416) else 502
            raise ErrorePlayer("Risorsa video non disponibile", codice) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ErrorePlayer("Jellyfin non raggiungibile", 503) from exc

        tipo = (risposta.headers.get("Content-Type") or "").lower()
        if "mpegurl" in tipo or urllib.parse.urlsplit(url).path.lower().endswith(".m3u8"):
            try:
                testo = risposta.read(2097153).decode("utf-8", "replace")
                risposta.close()
                if len(testo) > 2097152:
                    raise ErrorePlayer("Playlist troppo grande", 502)
                return {
                    "status": 200,
                    "headers": {"Content-Type": "application/vnd.apple.mpegurl"},
                    "body": self._rewrite(testo, url, sid, sessione["item"]).encode("utf-8"),
                    "response": None,
                }
            except Exception:
                risposta.close()
                raise
        return {
            "status": getattr(risposta, "status", 200),
            "headers": {
                nome: risposta.headers[nome]
                for nome in ("Content-Type", "Content-Length", "Content-Range", "Accept-Ranges")
                if risposta.headers.get(nome) is not None
            },
            "body": None,
            "response": risposta,
        }

    def _rewrite(self, testo, base, sid, item):
        def proxy(uri):
            destinazione = _safe(urllib.parse.urljoin(base, uri.strip().strip('"')))
            self._validate(destinazione, item)
            return self._registra_risorsa(sid, destinazione, item)

        righe = []
        for riga in testo.splitlines():
            if riga.lstrip().startswith("#"):
                riga = re.sub(
                    r'URI="([^"]+)"',
                    lambda match: 'URI="' + proxy(match.group(1)) + '"',
                    riga,
                )
            elif riga.strip():
                riga = proxy(riga)
            righe.append(riga)
        return chr(10).join(righe) + chr(10)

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

    @staticmethod
    def _riporta(sessione, evento, pausa=False):
        """Avvisa Jellyfin di inizio, avanzamento e fine della visione (come fanno le sue app):
        così «Riprendi» sulla TV, «Continua a guardare» e il «visto» restano allineati."""
        if sessione.get("lavoro"):
            return True   # il punto è già nel registro di MyCinema
        percorso = {"inizio": "/Sessions/Playing", "progresso": "/Sessions/Playing/Progress",
                    "fine": "/Sessions/Playing/Stopped"}[evento]
        corpo = {"ItemId": sessione["item"], "CanSeek": True, "IsPaused": bool(pausa),
                 "PlayMethod": "DirectPlay" if sessione.get("mode") == "diretta" else "Transcode"}
        if sessione.get("media_source_id"):
            corpo["MediaSourceId"] = sessione["media_source_id"]
        if sessione.get("play"):
            corpo["PlaySessionId"] = sessione["play"]
        if sessione.get("audio") is not None:
            corpo["AudioStreamIndex"] = sessione["audio"]
        if sessione.get("pos") is not None:
            corpo["PositionTicks"] = int(sessione["pos"] * 10_000_000)
        if evento == "progresso":
            corpo["EventName"] = "Pause" if pausa else "TimeUpdate"
        try:
            richiesta = urllib.request.Request(
                _url(percorso, sessione.get("server")), data=json.dumps(corpo).encode("utf-8"), method="POST",
                headers=dict(_h(sessione["token"], sessione.get("device")), **{"Content-Type": "application/json"}))
            with urllib.request.urlopen(richiesta, timeout=6):
                pass
            return True
        except Exception:
            logging.debug("avanzamento Jellyfin non inviato (%s)", evento, exc_info=True)
            return False

    def _in_sottofondo(self, fn, *argomenti):
        threading.Thread(target=fn, args=argomenti, daemon=True).start()

    def _accoda(self, sessione, eventi):
        """Chiamato con lock: un solo lettore FIFO per sessione e un progresso pendente."""
        chiave = id(sessione)
        invio = self._invii.get(chiave)
        nuovo = invio is None
        if nuovo:
            invio = (collections.deque(), threading.Event())
            self._invii[chiave] = invio
        coda, fine = invio
        copia = dict(sessione)
        for evento, pausa in eventi:
            dato = (evento, copia, pausa)
            if evento == "progresso" and coda and coda[-1][0] == "progresso":
                coda[-1] = dato
            else:
                coda.append(dato)
        return nuovo, fine

    def _invia_eventi(self, sessione):
        chiave = id(sessione)
        with self.lock:
            coda, fine = self._invii[chiave]
        try:
            while True:
                with self.lock:
                    if not coda:
                        self._invii.pop(chiave)
                        self._chiusure.pop(sessione.get("sid_chiusura"), None)
                        fine.set()
                        return
                    evento, copia, pausa = coda.popleft()
                riuscito = True
                if evento != "fine" or copia.get("avviata"):
                    riuscito = self._riporta(copia, evento, pausa)
                    if riuscito is False and evento in ("inizio", "fine"):
                        riuscito = self._riporta(copia, evento, pausa)
                if evento == "fine":
                    inviata = bool(copia.get("avviata")) and riuscito is True
                    conferma = copia.get("conferma_chiusura")
                    if conferma is None:
                        self._stop_encoding(copia)
                        if copia.get("avviata") and self.alla_fine and not self.stop.is_set():
                            self.alla_fine()
                        sessione["fine_inviata"] = inviata
                    else:
                        try:
                            sessione["fine_inviata"] = inviata and not self.stop.is_set() and conferma(copia)
                        finally:
                            copia["chiusura_confermata"].set()
                            self._stop_encoding(copia)
        except Exception:
            logging.debug("Invio progressi del player interrotto", exc_info=True)
            if "chiusura_confermata" in sessione:
                sessione["chiusura_confermata"].set()
            with self.lock:
                self._invii.pop(chiave, None)
                self._chiusure.pop(sessione.get("sid_chiusura"), None)
                fine.set()

    def _termina(self, sessione, in_sottofondo=True, inizio=False, sid=None):
        eventi = [("inizio", False), ("fine", False)] if inizio else [("fine", False)]
        with self.lock:
            if sid is not None:
                sessione["sid_chiusura"] = sid
            avvia, fine = self._accoda(sessione, eventi)
            if sid is not None:
                self._chiusure[sid] = fine
        if avvia:
            if in_sottofondo:
                self._in_sottofondo(self._invia_eventi, sessione)
            else:
                self._invia_eventi(sessione)
        if not in_sottofondo:
            fine.wait(self.ATTESA_FINE)
        return fine

    def ping(self, sid, pos=None, pausa=False, sequenza=None):
        self._session(sid)
        pos = self._posizione(pos)
        sequenza = self._sequenza(sequenza)
        avvia = False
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
                eventi = []
                if not sessione.get("avviata"):
                    sessione["avviata"] = True
                    if sessione.get("preparata"):
                        logging.info("player: %s, preparazione %.1f s, prima immagine dopo %.1f s", sessione.get("mode"),
                                     sessione["preparata"] - sessione["richiesta"], time.monotonic() - sessione["richiesta"])
                    eventi.append(("inizio", pausa))
                eventi.append(("progresso", pausa))
                avvia, _ = self._accoda(sessione, eventi)
        if avvia:
            self._in_sottofondo(self._invia_eventi, sessione)
        self._annota(sessione)
        return True

    def _annota(self, sessione, fine=False):
        """Il punto va nel registro di MyCinema prima ancora che a Jellyfin: un altro dispositivo può aprire il titolo subito.

        Fermi sullo stesso punto non si annota di nuovo: chi è rimasto in pausa non deve coprire chi è andato avanti."""
        pos, prima = sessione.get("pos"), sessione.get("pos_annotata")
        if not self.al_punto or pos is None or not sessione.get("titolo"):
            return
        # Senza Jellyfin è MyCinema a segnare come visto alla fine; l'app della TV e del telefono lo fanno da sé.
        fine = fine and bool(sessione.get("lavoro")) and sessione.get("dal_pc", False)
        if not fine and prima is not None and abs(pos - prima) < .5:
            return
        sessione["pos_annotata"] = pos
        try:
            self.al_punto(sessione["titolo"], pos, sessione.get("durata") or 0, *((True, prima is not None and abs(pos - prima) < .5) if fine else ()))
        except Exception:
            logging.exception("punto di ripresa non annotato")

    def chiudi(self, sid, pos=None, attendi=False, conferma=None, sequenza=None):
        pos = self._posizione(pos)
        sequenza = self._sequenza(sequenza)
        with self.lock:
            sessione = self.sessions.pop(sid, None)
            if sessione is None:
                return False
            self._risveglio_cleanup.set()
            primo = False
            if self._posizione_corrente(sessione, pos, sequenza):
                primo = not sessione.get("avviata")
                sessione["avviata"] = True
            if conferma is not None and not sessione.get("lavoro"):
                sessione["conferma_chiusura"] = conferma
                sessione["chiusura_confermata"] = threading.Event()
            fine = self._termina(sessione, inizio=primo, sid=sid)
            fine = sessione.get("chiusura_confermata", fine)
        self._annota(sessione, True)
        # Mai attendere sotto il lock: il worker deve poter svuotare la coda.
        if attendi:
            return fine.wait(self.ATTESA_FINE) and sessione.get("fine_inviata", False)
        return True

    def chiudi_coda(self, sid, pos=None, sequenza=None):
        """Attende che la vecchia sessione non possa più inviare progressi a Jellyfin.

        Una seconda richiesta può attendere anche una sessione già rimossa dal player.
        Un sid assente dalle sessioni e dalle chiusure non ha invii pendenti:
        la barriera è soddisfatta anche per un sid sconosciuto o già terminato.
        Il risultato indica la fine degli invii, non l'esito della conferma su Jellyfin.
        """
        sequenza = self._sequenza(sequenza)
        with self.lock:
            if sid in self.sessions:
                self.chiudi(sid, pos, sequenza=sequenza)
            fine = self._chiusure.get(sid)
        return fine is None or fine.wait(self.ATTESA_FINE)

    @staticmethod
    def _stop_encoding(sessione):
        if sessione.get("lavoro"):
            return sessione["lavoro"].chiudi()
        if (
            sessione.get("mode") != "conversione"
            or not sessione.get("device")
            or not sessione.get("play")
            or not sessione.get("token")
        ):
            return
        try:
            url = _url(
                "/Videos/ActiveEncodings?deviceId="
                + urllib.parse.quote(sessione["device"])
                + "&playSessionId=" + urllib.parse.quote(sessione["play"]), sessione.get("server")
            )
            richiesta = urllib.request.Request(
                url, method="DELETE",
                headers=_h(sessione["token"], sessione.get("device")),
            )
            with urllib.request.urlopen(richiesta, timeout=8):
                pass
        except Exception:
            logging.debug("stop encoding Jellyfin non riuscito", exc_info=True)

    PAUSA_SVEGLIO = 20 * 60   # in pausa da più di 20 minuti: il PC può tornare a riposare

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
            scadute = [
                sid for sid, sessione in self.sessions.items()
                if ora - sessione.get("last", 0) > self.TTL_SESSIONE
            ]
            chiuse = [self.sessions.pop(sid) for sid in scadute]
            for sid, sessione in zip(scadute, chiuse):
                self._termina(sessione, sid=sid)
        for sessione in chiuse:
            self._annota(sessione, True)
        return len(scadute)

    def _cleanup(self):
        # Windows execution state belongs to the calling thread. Reuse this
        # persistent worker so player start/pause/close need not wait for the
        # slower Jellyfin guardian, and releasing it cannot clear other holds.
        sveglio = False
        try:
            while not self.stop.is_set():
                self._risveglio_cleanup.clear()
                self._scadi(time.monotonic())
                richiesto = self.in_riproduzione()
                if richiesto:
                    try:
                        richiesto = bool(streaming.impostazioni.carica().get("sveglio_streaming", True))
                    except Exception:
                        logging.debug("impostazione riposo player", exc_info=True)
                if richiesto != sveglio:
                    streaming.tieni_sveglio(richiesto)
                    sveglio = richiesto
                if not self.stop.is_set():
                    self._risveglio_cleanup.wait(30)
        finally:
            if sveglio:
                streaming.tieni_sveglio(False)

    def chiudi_tutte(self):
        with self.lock:
            self._in_chiusura = True
            self.stop.set()
            self._risveglio_cleanup.set()
            vecchie = list(self.sessions.items())
            self.sessions.clear()
            for sid, sessione in vecchie:
                self._termina(sessione, sid=sid)
            pendenti = [fine for _, fine in self._invii.values()]
        scadenza = time.monotonic() + self.ATTESA_FINE
        for fine in pendenti:
            if not fine.wait(max(0, scadenza - time.monotonic())):
                logging.warning("Invii player ancora pendenti alla chiusura")
                break
