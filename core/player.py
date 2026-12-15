"""Proxy Jellyfin server-side per il player web: nessun token viene inviato al browser."""
import json, logging, os, re, threading, time, urllib.error, urllib.parse, urllib.request, uuid
from core import streaming

class ErrorePlayer(Exception):
    def __init__(self,m="Video non disponibile",codice=404):
        super().__init__(m); self.codice=codice

def _h(token,device=None):
    cliente=streaming.CLIENTE
    if device:
        cliente=cliente.replace('DeviceId="devicedesk-pc"',f'DeviceId="{device}"')
    a=cliente+f', Token="{token}"'
    return {"Authorization":a,"X-Emby-Authorization":a,"Accept":"*/*"}
def _url(p): return urllib.parse.urljoin(streaming.INDIRIZZO.rstrip("/")+"/",p.lstrip("/"))
def _safe(u):
    p=urllib.parse.urlsplit(u); q=[(k,v) for k,v in urllib.parse.parse_qsl(p.query,keep_blank_values=True)
       if k.lower() not in ("api_key","apikey","token","accesstoken","access_token","x-emby-token","authorization")]
    return urllib.parse.urlunsplit((p.scheme,p.netloc,p.path,urllib.parse.urlencode(q),""))
def _profile():
    return {"Name":"MyCinema Web","MaxStreamingBitrate":100000000,
      "DirectPlayProfiles":[{"Container":"mp4,webm","Type":"Video","VideoCodec":"h264,vp8,vp9","AudioCodec":"aac,mp3,opus"}],
      "TranscodingProfiles":[{"Container":"ts","Type":"Video","VideoCodec":"h264","AudioCodec":"aac","Protocol":"hls","Context":"Streaming","MaxAudioChannels":"2"}],
      "SubtitleProfiles":[{"Format":"vtt","Method":"External"},{"Format":"srt","Method":"External"}]}

class GestorePlayer:
    def __init__(self):
        self.lock=threading.RLock(); self.sessions={}; self.stop=threading.Event()
        threading.Thread(target=self._cleanup,daemon=True).start()
    @staticmethod
    def _json(method,url,token,body=None,device=None):
        data=json.dumps(body).encode() if body is not None else None
        req=urllib.request.Request(url,data=data,method=method,headers=_h(token,device))
        if body is not None: req.add_header("Content-Type","application/json")
        try:
            with urllib.request.urlopen(req,timeout=30) as r:
                x=r.read().decode("utf-8","replace"); return json.loads(x) if x.strip() else {}
        except urllib.error.HTTPError as e: raise ErrorePlayer("Richiesta Jellyfin rifiutata",404 if e.code in (400,404) else 502) from e
        except (urllib.error.URLError,TimeoutError,OSError) as e: raise ErrorePlayer("Jellyfin non raggiungibile",503) from e
    def _resolve(self,dati,tipo,ident,st,ep):
        if not isinstance(ident,str) or not ident or len(ident)>180: raise ErrorePlayer()
        if tipo=="film":
            path=dati.percorso({"film":ident})
        elif tipo in ("episodio","serie","anime"):
            # I parametri arrivano dalla query string: accetto solo interi decimali,
            # senza segni, spazi, frazioni o conversioni permissive di int().
            if not isinstance(st,str) or len(st)>6 or not re.fullmatch(r"[0-9]+",st):
                raise ErrorePlayer()
            if not isinstance(ep,str) or len(ep)>6 or not re.fullmatch(r"[0-9]+",ep):
                raise ErrorePlayer()
            stagione,episodio=int(st),int(ep)
            if stagione<0 or episodio<1:
                raise ErrorePlayer()
            path=dati.percorso({"serie":ident,"st":stagione,"ep":episodio})
            if not isinstance(path,str) or not path or not os.path.isfile(path):
                raise ErrorePlayer("Questo episodio non è ancora su Jellyfin: riprova tra poco")
        else:
            raise ErrorePlayer()
        if not isinstance(path,str) or not path: raise ErrorePlayer()
        # Risoluzione esclusivamente per percorso locale conosciuto da MyCinema.
        # _id_di(percorso) consulta l'indice del profilo Jellyfin attivo: non esegue SearchTerm.
        try:
            item=streaming._id_di({"percorso":path})
        except Exception:
            item=None
        if not isinstance(item,str) or not item:
            if tipo!="film":
                raise ErrorePlayer("Questo episodio non è ancora su Jellyfin: riprova tra poco")
            raise ErrorePlayer()
        return path,item
    @staticmethod
    def _tracks(src):
        ms=[]
        for m in src.get("MediaSources") or []: ms.extend(m.get("MediaStreams") or [])
        ms.extend(src.get("MediaStreams") or [])
        a=[]; sub=[]
        for i,t in enumerate(ms):
            k=str(t.get("Type") or "").lower()
            try: indice=int(t.get("Index",i))
            except (TypeError,ValueError): indice=i
            v={"indice":indice,"nome":str(t.get("DisplayTitle") or t.get("Title") or t.get("Language") or f"Traccia {i+1}")[:100],
               "lingua":str(t.get("Language") or "")[:20]}
            if k=="audio": a.append(v)
            elif k=="subtitle": sub.append(dict(v,formato=str(t.get("Codec") or "").lower(),immagine=t.get("IsTextSubtitleStream") is False))
        return a,sub
    def info(self,dati,ident,tipo,st="",ep="",bitrate=None):
        token=streaming.token_attivo()
        if not token: raise ErrorePlayer("Jellyfin non configurato",503)
        uid=streaming._id_utente(token); path,item=self._resolve(dati,tipo,ident,st,ep)
        # Evita di associare un ID risolto sotto un profilo diverso se l'utente cambia profilo durante la richiesta.
        if streaming.token_attivo() != token:
            raise ErrorePlayer("Il profilo Jellyfin attivo è cambiato: riprova",403)
        sid=uuid.uuid4().hex; device="MyCinema-"+sid
        endpoint=_url(f"/Items/{item}/PlaybackInfo?userId={urllib.parse.quote(uid)}")
        body={"DeviceProfile":_profile(),"EnableDirectPlay":True,"EnableDirectStream":True,"EnableTranscoding":True}
        if bitrate:
            try: body["MaxStreamingBitrate"]=max(1500000,min(int(bitrate),100000000))
            except (TypeError,ValueError): pass
        result=self._json("POST",endpoint,token,body,device); srcs=result.get("MediaSources") or []
        if not srcs: raise ErrorePlayer("Nessuna sorgente riproducibile")
        # Jellyfin ordina le MediaSources mettendo per prima la versione predefinita.
        # Manteniamo questo ordine: niente scelta arbitraria per nome o ordine del filesystem.
        src=srcs[0]
        # Se esiste una traccia italiana, la seleziona esplicitamente con MediaSourceId:
        # Jellyfin ignora AudioStreamIndex quando manca l'identificativo della sorgente.
        italiana=next((x for x in (src.get("MediaStreams") or [])
                       if str(x.get("Type") or "").lower()=="audio" and
                       str(x.get("Language") or "").lower() in ("ita","it","italian")),None)
        if italiana is not None and src.get("Id") and italiana.get("Index") is not None:
            body.update({"MediaSourceId":src["Id"],"AudioStreamIndex":int(italiana["Index"])})
            result=self._json("POST",endpoint,token,body,device)
            srcs=result.get("MediaSources") or srcs
            src=next((x for x in srcs if x.get("Id")==body["MediaSourceId"]),srcs[0])
        media=str(src.get("Id") or "")
        direct=bool(src.get("SupportsDirectPlay"))
        play=str(result.get("PlaySessionId") or "")
        if not direct and not play:
            raise ErrorePlayer("Jellyfin non ha creato una sessione di conversione",502)
        target=(src.get("DirectStreamUrl") or f"/Videos/{item}/stream?static=true&mediaSourceId={media}") if direct else (src.get("TranscodingUrl") or f"/Videos/{item}/master.m3u8?mediaSourceId={media}&deviceId={device}&playSessionId={play}")
        full=_safe(urllib.parse.urljoin(streaming.INDIRIZZO.rstrip("/")+"/",str(target).lstrip("/")))
        self._validate(full,item)
        dettagli=self._json("GET",_url(f"/Users/{urllib.parse.quote(uid)}/Items/{urllib.parse.quote(item)}?Fields=UserData,MediaSources,MediaStreams"),token)
        tracce=dict(src)
        if not tracce.get("MediaStreams"): tracce["MediaStreams"]=dettagli.get("MediaStreams") or []
        audio,subs=self._tracks(tracce)
        ud=dettagli.get("UserData") or src.get("UserData") or {}
        duration=int(src.get("RunTimeTicks") or dettagli.get("RunTimeTicks") or 0)
        pos=int(ud.get("PlaybackPositionTicks") or 0)
        with self.lock: self.sessions[sid]={"token":token,"item":item,"url":full,"base":full,"device":device,"mode":"diretta" if direct else "conversione","play":play,"last":time.monotonic()}
        return {"sessione":sid,"titolo":str(src.get("Name") or dettagli.get("Name") or path.replace("\\","/").rsplit("/",1)[-1])[:250],
          "durata_ticks":duration,"durata_secondi":duration/1e7 if duration else 0,"posizione_ticks":pos,"posizione_secondi":pos/1e7,
          "audio":audio,"sottotitoli":subs,"modalita":"diretta" if direct else "conversione",
          "versione":str(src.get("Name") or "Versione predefinita")[:150],
          "flusso":"/api/video/flusso?sid="+sid,"prossimo":self._next(dati,ident,st,ep) if tipo!="film" else None}
    @staticmethod
    def _next(dati,ident,st,ep):
        try:
            serie=dati._trova_serie(ident)
            if not serie: return None
            voci=sorted((int(a),int(b),p) for a,es in serie.get("locale",{}).items() for b,p in es.items()
                        if str(a).isdigit() and str(b).isdigit() and isinstance(p,str))
            nxt=next(((a,b,p) for a,b,p in voci if (a,b)>(int(st),int(ep))),None)
            if not nxt: return None
            return {"st":nxt[0],"ep":nxt[1],"titolo":nxt[2].replace("\\","/").rsplit("/",1)[-1].rsplit(".",1)[0]}
        except Exception: return None
    @staticmethod
    def _validate(url,item):
        p=urllib.parse.urlsplit(url); b=urllib.parse.urlsplit(streaming.INDIRIZZO)
        m=re.match(r"^/Videos/([^/]+)(?:/|$)",p.path,re.I)
        if p.scheme!=b.scheme or p.netloc.lower()!=b.netloc.lower() or not m or m.group(1)!=item:
            raise ErrorePlayer("URL Jellyfin non valido",502)
    def _session(self,sid):
        if not isinstance(sid,str) or not re.fullmatch(r"[a-f0-9]{32}",sid): raise ErrorePlayer()
        with self.lock:
            s=self.sessions.get(sid)
            if not s: raise ErrorePlayer()
            s["last"]=time.monotonic(); return dict(s)
    def apri(self,sid,resource=None,range_header=None):
        s=self._session(sid); url=_safe(urllib.parse.urljoin(s["base"],resource) if resource else s["url"])
        self._validate(url,s["item"]); h=_h(s["token"],s["device"])
        if range_header and re.fullmatch(r"bytes=\d*-\d*",range_header.strip()): h["Range"]=range_header.strip()
        try: r=urllib.request.urlopen(urllib.request.Request(url,headers=h),timeout=30)
        except urllib.error.HTTPError as e: raise ErrorePlayer("Risorsa video non disponibile",e.code if e.code in (404,416) else 502) from e
        except (urllib.error.URLError,TimeoutError,OSError) as e: raise ErrorePlayer("Jellyfin non raggiungibile",503) from e
        ct=(r.headers.get("Content-Type") or "").lower()
        if "mpegurl" in ct or url.lower().endswith(".m3u8"):
            try:
                txt=r.read(2097153).decode("utf-8","replace"); r.close()
                if len(txt)>2097152: raise ErrorePlayer("Playlist troppo grande",502)
                return {"status":200,"headers":{"Content-Type":"application/vnd.apple.mpegurl"},"body":self._rewrite(txt,url,sid,s["item"]).encode(),"response":None}
            except Exception: r.close(); raise
        return {"status":getattr(r,"status",200),"headers":{k:r.headers[k] for k in ("Content-Type","Content-Length","Content-Range","Accept-Ranges") if r.headers.get(k) is not None},"body":None,"response":r}
    def _rewrite(self,txt,base,sid,item):
        def proxy(uri):
            u=_safe(urllib.parse.urljoin(base,uri.strip().strip('"'))); self._validate(u,item)
            return "/api/video/risorsa?sid="+sid+"&u="+urllib.parse.quote(u,safe="")
        lines=[]
        for line in txt.splitlines():
            if line.lstrip().startswith("#"): line=re.sub(r'URI="([^"]+)"',lambda m:'URI="'+proxy(m.group(1))+'"',line)
            elif line.strip(): line=proxy(line)
            lines.append(line)
        return "\n".join(lines)+"\n"
    def chiudi(self,sid):
        with self.lock: s=self.sessions.pop(sid,None)
        if s: self._stop_encoding(s)
        return bool(s)
    @staticmethod
    def _stop_encoding(s):
        if s["mode"]!="conversione": return
        try:
            req=urllib.request.Request(_url("/Videos/ActiveEncodings?deviceId="+urllib.parse.quote(s["device"])+"&playSessionId="+urllib.parse.quote(s["play"])),method="DELETE",headers=_h(s["token"],s["device"]))
            with urllib.request.urlopen(req,timeout=8): pass
        except Exception: logging.debug("stop encoding Jellyfin non riuscito",exc_info=True)
    def _cleanup(self):
        while not self.stop.wait(30):
            now=time.monotonic()
            with self.lock:
                old=[v for v in self.sessions.values() if now-v["last"]>120]
                self.sessions={k:v for k,v in self.sessions.items() if now-v["last"]<=120}
            for s in old: self._stop_encoding(s)
    def chiudi_tutte(self):
        self.stop.set()
        with self.lock: old=list(self.sessions.values()); self.sessions.clear()
        for s in old: self._stop_encoding(s)
