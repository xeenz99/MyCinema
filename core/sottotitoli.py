"""Sottotitoli italiani da OpenSubtitles.com.

Serve un account gratuito (opensubtitles.com) e una «chiave API» personale (dal profilo: API consumers › New).
Cerca prima con l'impronta del file (lo stesso identico video, sottotitoli già sincronizzati), poi per serie,
stagione ed episodio (o per film). Salva «Episodio.it.srt» accanto al video: tutti i lettori lo trovano da soli.
"""

import json
import os
import struct
import urllib.error
import urllib.parse
import urllib.request

from core import file_sottotitoli, impostazioni, rete_sicura
from core.versione import VERSIONE

API = "https://api.opensubtitles.com/api/v1"
_HOST_API = frozenset({"api.opensubtitles.com", "vip-api.opensubtitles.com", "vip.opensubtitles.com"})
_token = {"valore": None, "base": API}


def _dpapi(dati, cifra=True):
    """Cifra/decifra con l'account di Windows (DPAPI): la password non resta leggibile nel file delle impostazioni."""
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]
    buf = ctypes.create_string_buffer(dati, len(dati))
    ingresso, uscita = BLOB(len(dati), buf), BLOB()
    fn = ctypes.windll.crypt32.CryptProtectData if cifra else ctypes.windll.crypt32.CryptUnprotectData
    if not fn(ctypes.byref(ingresso), None, None, None, None, 0, ctypes.byref(uscita)):
        raise OSError("DPAPI")
    risultato = ctypes.string_at(uscita.pbData, uscita.cbData)
    ctypes.windll.kernel32.LocalFree(uscita.pbData)
    return risultato


def salva_account(chiave, utente, password):
    import base64
    try:
        pw = "dpapi:" + base64.b64encode(_dpapi(password.encode("utf-8"))).decode() if password else ""
    except Exception:
        # Never replace the saved account with plaintext credentials if OS protection fails.
        raise RuntimeError("Impossibile proteggere la password con Windows. Account precedente conservato.") from None
    impostazioni.imposta_account_sottotitoli(chiave.strip(), utente.strip(), pw)
    _token.update(valore=None, base=API)


def _password():
    import base64
    pw = impostazioni.carica().get("os_password", "")
    if pw.startswith("dpapi:"):
        try:
            return _dpapi(base64.b64decode(pw[6:]), cifra=False).decode("utf-8")
        except Exception:
            return ""
    return pw


def configurato():
    imp = impostazioni.carica()
    return bool(imp.get("os_chiave") and imp.get("os_utente") and imp.get("os_password"))


def _intestazioni(token=None):
    h = {"Api-Key": impostazioni.carica().get("os_chiave", ""), "User-Agent": f"CineFresh v{VERSIONE}",
         "Accept": "application/json", "Content-Type": "application/json"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _base_login(valore):
    if valore is None or valore == "":
        return API
    if not isinstance(valore, str):
        raise rete_sicura.DestinazioneNonConsentita()
    url = valore if "://" in valore else "https://" + valore
    host = rete_sicura.host_https(url)
    if host not in _HOST_API:
        raise rete_sicura.DestinazioneNonConsentita()
    p = urllib.parse.urlsplit(url)
    if p.path not in ("", "/") or p.query or p.fragment:
        raise rete_sicura.DestinazioneNonConsentita()
    return "https://" + host + "/api/v1"


def _apri_api(req, timeout=20):
    return rete_sicura.apri_api(req, _HOST_API, timeout)


def _chiama(metodo, percorso, corpo=None, token=None, base=None):
    url = (base or API) + percorso
    dati = json.dumps(corpo).encode("utf-8") if corpo is not None else None
    req = urllib.request.Request(url, data=dati, method=metodo, headers=_intestazioni(token))
    try:
        with _apri_api(req, timeout=20) as r:
            return json.loads(r.read().decode("utf-8", "replace") or "{}")
    except urllib.error.HTTPError as exc:
        testo = exc.read(4096).decode("utf-8", "replace")
        if exc.code == 401:
            raise RuntimeError("OpenSubtitles: utente, password o chiave API non validi") from exc
        if exc.code == 406 or "download" in testo.lower() and "limit" in testo.lower():
            raise RuntimeError("OpenSubtitles: hai finito i download gratuiti di oggi (riprova domani)") from exc
        # An upstream error body may echo submitted credentials. Do not display or log it.
        raise RuntimeError(f"OpenSubtitles ha risposto {exc.code}") from None


def accedi(forza=False):
    if _token["valore"] and not forza:
        return _token["valore"]
    imp = impostazioni.carica()
    r = _chiama("POST", "/login", {"username": imp.get("os_utente", ""), "password": _password()})
    base = _base_login(r.get("base_url"))
    _token.update(valore=r.get("token"), base=base)
    return _token["valore"]


def impronta(percorso):
    """L'impronta OpenSubtitles del file (dimensione + somma dei primi e ultimi 64 KB)."""
    blocco = 65536
    dim = os.path.getsize(percorso)
    if dim < blocco * 2:
        return None
    h = dim
    with open(percorso, "rb") as f:
        for pos in (0, dim - blocco):
            f.seek(pos)
            dati = f.read(blocco)
            for (v,) in struct.iter_unpack("<Q", dati):
                h = (h + v) & 0xFFFFFFFFFFFFFFFF
    return f"{h:016x}"


def cerca(percorso, serie=None, stagione=None, episodio=None, titolo=None, anno=None, tmdb_id=None):
    """Sottotitoli italiani trovati, i migliori per primi: [{"file_id", "nome", "uguale", "scaricati"}]."""
    parametri = {"languages": "it"}
    h = impronta(percorso)
    if h:
        parametri["moviehash"] = h
    if serie and stagione is not None and episodio is not None:
        if tmdb_id:
            parametri["parent_tmdb_id"] = tmdb_id
        else:
            parametri["query"] = serie
        parametri.update(season_number=stagione, episode_number=episodio)
    elif titolo:
        if tmdb_id:
            parametri["tmdb_id"] = tmdb_id
        else:
            parametri["query"] = titolo
            if anno:
                parametri["year"] = anno
    q = urllib.parse.urlencode(sorted(parametri.items()))
    r = _chiama("GET", f"/subtitles?{q}")
    out = []
    for d in r.get("data") or []:
        a = d.get("attributes") or {}
        for f in a.get("files") or []:
            out.append({"file_id": f.get("file_id"), "nome": f.get("file_name") or a.get("release") or "",
                        "uguale": bool(a.get("moviehash_match")), "scaricati": a.get("download_count") or 0,
                        "ia": bool(a.get("machine_translated") or a.get("ai_translated"))})
    # prima quelli fatti per questo identico file, poi i più scaricati; le traduzioni automatiche in fondo
    out.sort(key=lambda x: (not x["uguale"], x["ia"], -x["scaricati"]))
    return out


def _host_download(url):
    host = rete_sicura.host_https(url)
    return bool(host and (host == "opensubtitles.com" or host.endswith(".opensubtitles.com")
                          or host == "opensubtitles.org" or host.endswith(".opensubtitles.org")))


class _RedirectDownload(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _host_download(newurl):
            if fp is not None:
                fp.close()
            raise rete_sicura.DestinazioneNonConsentita()
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _apri_download(link):
    if not _host_download(link):
        raise rete_sicura.DestinazioneNonConsentita()
    # The download token is part of the link; never attach API/account headers.
    req = urllib.request.Request(link, headers={"User-Agent": f"CineFresh v{VERSIONE}"})
    return urllib.request.build_opener(_RedirectDownload()).open(req, timeout=30)


def scarica(percorso, file_id):
    """Scarica il sottotitolo scelto accanto al video come «nome.it.srt». Restituisce il percorso."""
    dest = os.path.splitext(percorso)[0] + ".it.srt"
    attesa = file_sottotitoli.identita(dest)
    token = accedi()
    try:
        r = _chiama("POST", "/download", {"file_id": file_id}, token=token, base=_token["base"])
    except RuntimeError as exc:
        if "non validi" in str(exc):   # token scaduto: rientro una volta
            token = accedi(forza=True)
            r = _chiama("POST", "/download", {"file_id": file_id}, token=token, base=_token["base"])
        else:
            raise
    link = r.get("link")
    if not link:
        raise RuntimeError("OpenSubtitles non ha dato il file da scaricare")
    with _apri_download(link) as resp:
        dati = resp.read(5 * 1024 * 1024 + 1)
    if len(dati) > 5 * 1024 * 1024 or b"-->" not in dati.replace(b"\x00", b""):
        raise RuntimeError("OpenSubtitles ha mandato un file che non è un sottotitolo")
    for codifica in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            testo = dati.decode(codifica)
            break
        except UnicodeDecodeError:
            continue
    file_sottotitoli.pubblica(dest, (testo,), attesa, backup=True)
    return dest


def scarica_migliore(percorso, **dove):
    """Cerca e scarica il migliore. Se non era fatto per questo identico file, lo riallinea al parlato.
    Restituisce (percorso del .srt, se era fatto per questo file) o (None, False)."""
    trovati = cerca(percorso, **dove)
    if not trovati:
        return None, False
    srt = scarica(percorso, trovati[0]["file_id"])
    if not trovati[0]["uguale"]:
        try:
            from core import controllo_file, sincronia_sub
            ffmpeg = controllo_file._strumento("ffmpeg")
            if ffmpeg:
                sincronia_sub.sincronizza(percorso, srt, ffmpeg)
        except Exception:
            pass
    return srt, trovati[0]["uguale"]
