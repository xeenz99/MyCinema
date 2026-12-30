"""Le app nuove per telefono e TV, prese dal PC: quella pubblicata insieme alla versione di MyCinema installata qui.

L'app segue il PC, mai il contrario: non le si propone una versione che questo PC non conosce ancora. Il pacchetto arriva solo dalla
pagina ufficiale della versione, si consegna dopo aver confrontato l'impronta pubblicata da GitHub, e se ne tiene uno solo.
Il telefono lo ricontrolla (nome, versione e firma) e l'installazione la conferma sempre la persona."""
import hashlib
import logging
import os
import re
import tempfile
import threading
import urllib.request

from core import aggiornamenti, android
from core.versione import VERSIONE

MASSIMO = 100 * 1024 * 1024
_blocco = threading.Lock()


TIPI = {"Android": "apk", "TV_Samsung_Tizen": "zip"}
TV = "TV_Samsung_Tizen"


def _nome(versione, tipo="Android"):
    return f"CineFresh_{tipo}_{versione}.{TIPI[tipo]}"


def _cartella():
    return os.path.join(android.cartella_dati(), "app_dispositivi")


def _pubblicato(tipo="Android"):
    """{"versione", "byte", "sha256", "url"} del pacchetto di questa versione di MyCinema; None se non è pubblicato come deve."""
    base = aggiornamenti.repo()
    rilascio = aggiornamenti._risposta_github(f"{base}/releases/tags/v{VERSIONE}", 10, dict)
    if not rilascio or rilascio.get("draft") or rilascio.get("tag_name") != "v" + VERSIONE:
        return None
    nome = _nome(VERSIONE, tipo)
    for a in rilascio.get("assets") or []:
        if not isinstance(a, dict) or a.get("name") != nome:
            continue
        impronta = re.fullmatch(r"sha256:([0-9a-f]{64})", str(a.get("digest") or ""))
        byte, url = a.get("size"), str(a.get("browser_download_url") or "")
        if (impronta and type(byte) is int and 0 < byte <= MASSIMO
                and url.casefold() == f"https://github.com/{base}/releases/download/v{VERSIONE}/{nome}".casefold()):
            return {"versione": VERSIONE, "byte": byte, "sha256": impronta[1], "url": url}
        logging.warning("app %s: il pacchetto pubblicato non ha i dati per controllarlo", tipo)
    return None


def nuova(versione_app):
    """Che cosa proporre a un'app con quella versione; None se è già a posto, più nuova del PC o se non si può sapere."""
    if not aggiornamenti._piu_nuova(VERSIONE, versione_app):
        return None
    try:
        p = _pubblicato()
    except (aggiornamenti.ControlloNonDisponibile, OSError, ValueError):
        return None
    return {k: p[k] for k in ("versione", "byte", "sha256")} if p else None


def _impronta(percorso):
    conto = hashlib.sha256()
    with open(percorso, "rb") as f:
        while blocco := f.read(1 << 20):
            conto.update(blocco)
    return conto.hexdigest()


def pacchetto(tipo="Android"):
    """Il percorso del pacchetto, già controllato; si scarica la prima volta che serve. None se non c'è."""
    with _blocco:   # due telefoni insieme: un solo download
        p = _pubblicato(tipo)
        if p is None:
            return None
        cartella = _cartella()
        finale = os.path.join(cartella, _nome(p["versione"], tipo))
        if os.path.isfile(finale) and os.path.getsize(finale) == p["byte"] and _impronta(finale) == p["sha256"]:
            return finale
        os.makedirs(cartella, exist_ok=True)
        richiesta = urllib.request.Request(p["url"], headers={"User-Agent": aggiornamenti.UA["User-Agent"]})
        apri = urllib.request.build_opener(aggiornamenti._RedirectPacchetto(aggiornamenti._HOST_DOWNLOAD["github.com"])).open
        fd, parte = tempfile.mkstemp(".parte", "app-", cartella)
        try:
            conto, letti = hashlib.sha256(), 0
            with os.fdopen(fd, "wb") as f, apri(richiesta, timeout=30) as r:
                while blocco := r.read(256 * 1024):
                    letti += len(blocco)
                    if letti > p["byte"]:
                        break
                    conto.update(blocco)
                    f.write(blocco)
            if letti != p["byte"] or conto.hexdigest() != p["sha256"]:
                logging.warning("app %s: il pacchetto scaricato non è quello pubblicato, lo butto", tipo)
                return None
            for vecchio in os.listdir(cartella):   # ne serve uno solo
                if vecchio.startswith((f"CineFresh_{tipo}_", "MyCinema_")):
                    os.remove(os.path.join(cartella, vecchio))
            os.replace(parte, finale)
            return finale
        finally:
            if os.path.exists(parte):
                os.remove(parte)
