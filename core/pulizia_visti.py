"""Dopo la visione: propone di cancellare episodi e film che hai già visto, per recuperare spazio.

Da dove so che l'hai visto:
- le app MyCinema (TV, telefono, browser): quando un episodio è segnato «visto» (arrivato quasi alla fine);
- i lettori del PC (VLC e MPC-HC): un file aperto di recente e non lasciato a metà. Qui non posso esserne
  sicuro, quindi te li mostro come «forse visti», senza spunta;
- a mano dalla Libreria.

Non cancello mai niente da solo: chiedo sempre. Di base i file vanno nel Cestino (si possono recuperare).
"""

import ctypes
import json
import logging
import math
import os
import re
import threading
import time
import urllib.parse
from contextlib import contextmanager

from core import catalogo, media, percorsi_profili, registri, visti, profili

# segni di un lettore che non ha ancora finito il file
SOGLIA_GIORNI_LETTORI = 14


def _file_stato():
    return percorsi_profili.percorso_personale("pulizia_visti.json")


def stato(rigorosa=False):
    """Le tue scelte. Rigorosa: chi sta per cancellare da solo si ferma se non può sapere che cosa hai deciso di tenere."""
    s = registri.leggi(_file_stato(), dict, rigorosa)
    s.setdefault("tieni", [])        # file che hai deciso di tenere: non te li richiedo
    s.setdefault("liberati", 0)      # byte recuperati in tutto
    s.setdefault("ultimo_avviso", 0)
    return s


def salva(s):
    registri.scrivi(_file_stato(), s)


# --------------------------------------------------------------------------- lettori del PC
def _vlc():
    """[(percorso, finito, quando)] dagli ultimi file di VLC (posizione 0 = finito o mai fermato a metà)."""
    ini = os.path.join(os.environ.get("APPDATA", ""), "vlc", "vlc-qt-interface.ini")
    try:
        quando = os.path.getmtime(ini)
        with open(ini, encoding="utf-8", errors="replace") as f:
            testo = f.read()
    except OSError:
        return []
    m = re.search(r"\[RecentsMRL\](.*?)(?:\n\[|\Z)", testo, re.S)
    if not m:
        return []
    blocco = m.group(1)
    lista = re.search(r"^list=(.*)$", blocco, re.M)
    tempi = re.search(r"^times=(.*)$", blocco, re.M)
    if not lista:
        return []
    voci = [v.strip().strip('"') for v in lista.group(1).split(",")]
    pos = [v.strip() for v in tempi.group(1).split(",")] if tempi else []
    out = []
    for i, url in enumerate(voci):
        if not url.startswith("file:///"):
            continue
        p = urllib.parse.unquote(url[8:]).replace("/", os.sep)
        try:
            finito = int(pos[i]) <= 0 if i < len(pos) else True
        except ValueError:
            finito = True
        out.append((p, finito, quando))
    return out


def _mpc():
    """[(percorso, finito, quando)] dalla cronologia di MPC-HC (posizione assente/0 = finito)."""
    try:
        import winreg
    except ImportError:
        return []
    out = []
    for radice in (r"Software\MPC-HC\MPC-HC\MediaHistory", r"Software\MPC-HC\MPC-HC\Settings"):
        try:
            chiave = winreg.OpenKey(winreg.HKEY_CURRENT_USER, radice)
        except OSError:
            continue
        sottochiavi = []
        i = 0
        while True:
            try:
                sottochiavi.append(winreg.EnumKey(chiave, i))
            except OSError:
                break
            i += 1
        for nome in sottochiavi:
            try:
                k = winreg.OpenKey(chiave, nome)
            except OSError:
                continue
            valori = {}
            j = 0
            while True:
                try:
                    n, v, _ = winreg.EnumValue(k, j)
                except OSError:
                    break
                valori[n.lower()] = v
                j += 1
            p = valori.get("filename") or valori.get("file")
            if not p or not isinstance(p, str):
                continue
            posizione = valori.get("fileposition") or valori.get("position") or 0
            try:
                finito = int(posizione) <= 0
            except (TypeError, ValueError):
                finito = False
            quando = valori.get("lastopened") or valori.get("lastupdated") or time.time()
            try:
                quando = float(quando)
            except (TypeError, ValueError):
                quando = time.time()
            out.append((p, finito, quando))
    return out


def dai_lettori():
    """{percorso normalizzato: quando} dei file finiti di recente nei lettori del PC."""
    limite = time.time() - SOGLIA_GIORNI_LETTORI * 86400
    out = {}
    for p, finito, quando in _vlc() + _mpc():
        if finito and quando >= limite:
            out[os.path.normcase(os.path.abspath(p))] = quando
    return out


# --------------------------------------------------------------------------- cosa si può cancellare
def _file_completi(serie, out):
    # A physical file may contain several episodes. Every one must qualify.
    richiesti, ammessi, unici = {}, {}, {}
    for nome, stagioni in serie.items():
        for st, episodi in stagioni.items():
            for ep, p in episodi.items():
                richiesti.setdefault(_norma(p), set()).add((nome, st, ep))
    for c in out:
        k = _norma(c["percorso"])
        if c.get("sicuro"):
            ammessi.setdefault(k, set()).add((c["serie"], c["stagione"], c["episodio"]))
        unici.setdefault(k, c)
    completi = []
    for k, c in unici.items():
        episodi = richiesti.get(k)
        if episodi:
            # One episode may also exist as a standalone copy and hide a member
            # of the range in the primary library index.
            file = catalogo.analizza(os.path.basename(c["percorso"]))
            if file.get("fine") and len(episodi) < file["fine"] - file["episodio"] + 1:
                continue
            if len(episodi) > 1 and not episodi <= ammessi.get(k, set()):
                continue
        completi.append(c)
    return completi


def candidati(cartella):
    """File ancora sul disco che hai già visto.
    [{"percorso", "dimensione", "serie", "stagione", "episodio", "titolo", "sicuro", "fonte"}]"""
    if not cartella or not os.path.isdir(cartella):
        return []
    s = stato()
    from core import identificazioni
    tieni = identificazioni.estendi_percorsi_da_tenere(os.path.normcase(os.path.abspath(p)) for p in s["tieni"])
    from core import sonno
    dormivi, da_soli = sonno.titoli_recenti(), sonno.andati_da_soli()
    from core import riprese
    d, punti = visti.carica(), riprese.tutte()   # letti una volta: con migliaia di episodi rileggerli ogni volta costava secondi
    lettori = dai_lettori()
    serie, film = media.libreria(cartella)
    out = []
    for nome, stagioni in serie.items():
        gia = visti.episodi_visti(d, nome)
        for st, episodi in stagioni.items():
            for ep, p in episodi.items():
                norm = os.path.normcase(os.path.abspath(p))
                if norm in tieni or not os.path.exists(p):
                    continue
                sicuro, da_solo = (st, ep) in gia, f"{nome} S{st:02d}E{ep:02d}" in da_soli
                if visti.in_corso_di_nuovo(nome, st, ep, voci=punti):
                    continue   # lo stai riguardando
                if f"{nome} S{st:02d}E{ep:02d}" in dormivi:
                    continue   # è andato avanti mentre dormivi: non è davvero visto
                if not sicuro and norm not in lettori:
                    continue
                out.append({"percorso": p, "dimensione": os.path.getsize(p), "serie": nome, "stagione": st,
                            "episodio": ep, "titolo": f"{nome} S{st:02d}E{ep:02d}", "sicuro": sicuro and not da_solo,
                            "fonte": "andato avanti da solo: forse non l'hai visto" if sicuro and da_solo else "visto" if sicuro else "aperto con un lettore del PC: forse finito"})
    for titolo, anno, p in film:
        norm = os.path.normcase(os.path.abspath(p))
        if norm in tieni or not os.path.exists(p):
            continue
        if visti.in_corso_di_nuovo(titolo, anno=anno, voci=punti):
            continue
        sicuro = visti.film_visto(d, titolo, anno)
        if not sicuro and norm not in lettori:
            continue
        out.append({"percorso": p, "dimensione": os.path.getsize(p), "serie": "Film", "stagione": None,
                    "episodio": None, "titolo": f"{titolo} ({anno})", "sicuro": sicuro,
                    "fonte": "visto" if sicuro else "aperto con un lettore del PC: forse finito"})
    # episodi uniti (S01E01-E02) compaiono due volte con lo stesso file
    return sorted(_file_completi(serie, out), key=lambda c: (c["serie"].lower(), c["stagione"] or 0, c["episodio"] or 0))


RIPENSAMENTO_S = 300   # un «visto» appena segnato si può ancora annullare: prima di avvisare aspetto
_visti_da = {}


def avviso_in_attesa():
    """Secondi che mancano perché l'ultimo «visto» sia definitivo; 0 se non c'è niente in attesa."""
    adesso = time.monotonic()
    return max([RIPENSAMENTO_S - (adesso - t) for t in _visti_da.values()] + [0])


def da_avvisare(cartella, ogni_ore=6):
    """Candidati sicuri, se è il momento di chiedere (non più di una volta ogni qualche ora) e se nessuno è
    comparso negli ultimi minuti."""
    s = stato()
    if time.time() - s.get("ultimo_avviso", 0) < ogni_ore * 3600:
        return []
    c = [x for x in candidati(cartella) if x["sicuro"]]
    adesso, percorsi = time.monotonic(), {x["percorso"] for x in c}
    for p in set(_visti_da) - percorsi:
        del _visti_da[p]
    for p in percorsi:
        _visti_da.setdefault(p, adesso)
    if avviso_in_attesa():
        return []
    if c:
        with profili.mantieni_attivo():
            s = stato(rigorosa=True)
            s["ultimo_avviso"] = time.time()
            salva(s)
    return c


def tieni(percorsi):
    with profili.mantieni_attivo():
        s = stato(rigorosa=True)
        for p in percorsi:
            if p not in s["tieni"]:
                s["tieni"].append(p)
        salva(s)


def _norma(percorso):
    return os.path.normcase(os.path.abspath(percorso))


def tenuti(rigorosa=False):
    """Percorsi protetti dalla pulizia, normalizzati per il confronto."""
    return {_norma(p) for p in stato(rigorosa)["tieni"]}


def non_tenere(percorsi):
    """Toglie la protezione scelta a mano: il file torna a seguire le regole normali della pulizia."""
    via = {_norma(p) for p in percorsi}
    with profili.mantieni_attivo():
        s = stato(rigorosa=True)
        s["tieni"] = [p for p in s["tieni"] if _norma(p) not in via]
        salva(s)


# --------------------------------------------------------------------------- titoli recuperati: si chiede
def segna_recuperati(chiavi):
    """Titles whose mark came back after Windows went back: ready to be deleted only with a yes, one by one."""
    with profili.mantieni_attivo():
        s = stato(rigorosa=True)
        noti = s.setdefault("recuperati", [])
        nuovi = [k for k in chiavi if k not in noti]
        if nuovi:
            s["recuperati"] = (noti + nuovi)[-1000:]
            salva(s)


def _confermato(s, percorso):
    """The yes is for that file, not for another one that takes its place."""
    attesa = (s.get("conferme") or {}).get(_norma(percorso))
    try:
        return bool(attesa) and list(identita_file(percorso)) == list(attesa)
    except OSError:
        return False


def aggiorna_da_decidere(voci):
    """What the automatic cleanup would delete if these marks were normal. Returns only those never asked before."""
    with profili.mantieni_attivo():
        s = stato(rigorosa=True)
        prima = s.get("da_decidere") or []
        noti = {_norma(v["percorso"]): list(v["identita"]) for v in prima}
        ora = []
        for v in voci:
            try:
                ora.append({"percorso": v["percorso"], "titolo": v["titolo"], "dimensione": v["dimensione"],
                            "identita": list(identita_file(v["percorso"])),
                            **({"da_solo": [v["serie"], v["stagione"], v["episodio"]]} if v.get("da_solo") else {})})
            except OSError:
                continue
        if ora != prima:
            s["da_decidere"] = ora
            salva(s)
        return [v for v in ora if noti.get(_norma(v["percorso"])) != v["identita"]]


def da_decidere():
    tieni = tenuti()
    return [v for v in stato().get("da_decidere") or [] if os.path.isfile(v["percorso"]) and _norma(v["percorso"]) not in tieni]


PREAVVISO_S = {True: 3600, False: 12 * 3600}   # «Subito»: un'ora; altrimenti mezza giornata


def annuncia(voci, subito=False, adesso=None):
    """Prima di cancellare lo si dice, e c'è il tempo per tenerli. Restituisce (da cancellare adesso, annunciati ora per la prima volta).

    L'annuncio vale per quel file: uno nuovo allo stesso posto ricomincia. Chi ha già detto sì non lo si avvisa due volte."""
    adesso = adesso or time.time()
    with profili.mantieni_attivo():
        s = stato(rigorosa=True)
        prima, ora, pronti, nuovi = s.get("annunciati") or {}, {}, [], []
        for v in voci:
            if _confermato(s, v["percorso"]) or v.get("fonte") == "rimasto nella cartella di una serie finita":
                pronti.append(v)
                continue
            try:
                chi = list(identita_file(v["percorso"]))
            except OSError:
                continue
            k = _norma(v["percorso"])
            nota = prima.get(k)
            if not nota or list(nota["identita"]) != chi or nota["dal"] > adesso + 60:
                nota = {"dal": adesso, "identita": chi, "percorso": v["percorso"], "titolo": v["titolo"], "dimensione": v["dimensione"]}
                nuovi.append(v)
            ora[k] = dict(nota, quando=nota["dal"] + PREAVVISO_S[bool(subito)])
            if adesso >= ora[k]["quando"]:
                pronti.append(v)
        if ora != prima:
            s["annunciati"] = ora
            salva(s)
        return pronti, nuovi


def scorda_annunci():
    """Riaccesa dopo un po', la pulizia ricomincia dall'avviso: quelli vecchi non valgono più."""
    with profili.mantieni_attivo():
        s = stato(rigorosa=True)
        if s.pop("annunciati", None):
            salva(s)


def in_partenza():
    """I video che la pulizia automatica sta per cancellare, con l'ora."""
    s, tieni = stato(), tenuti()
    return [v for k, v in (s.get("annunciati") or {}).items() if k not in tieni and os.path.isfile(v["percorso"])]


def decidi(percorsi, cancella_pure):
    """Yes: the automatic cleanup may take it, with all its other checks. No: kept, and never asked again. Returns how many.

    For an episode that went on by itself the question is whether it was watched: with a no it is simply not watched any more."""
    scelti, risolti = {_norma(p) for p in percorsi}, []
    with profili.mantieni_attivo():
        s = stato(rigorosa=True)
        voci = [v for v in s.get("da_decidere") or [] if _norma(v["percorso"]) in scelti]
        fatte = 0
        for v in voci:
            try:
                uguale = list(identita_file(v["percorso"])) == list(v["identita"])
            except OSError:
                uguale = False
            if cancella_pure and not uguale:
                continue   # no longer the video that was shown
            if cancella_pure:
                s.setdefault("conferme", {})[_norma(v["percorso"])] = v["identita"]
            elif not v.get("da_solo") and v["percorso"] not in s["tieni"]:
                s["tieni"].append(v["percorso"])
            if v.get("da_solo"):
                risolti.append(v["da_solo"])
            fatte += 1
        s["da_decidere"] = [v for v in s.get("da_decidere") or [] if _norma(v["percorso"]) not in scelti]
        conferme = s.get("conferme") or {}
        for p in [p for p in conferme if not os.path.exists(p)]:
            del conferme[p]
        salva(s)
        from core import sonno
        for serie, st, ep in risolti:
            if not cancella_pure:
                visti.segna(serie, st, ep, False)
            sonno.c_era_qualcuno(f"{serie} S{st:02d}E{ep:02d}")
        return fatte


# --------------------------------------------------------------------------- cancellazione
def _nel_cestino(percorsi):
    """Sposta nel Cestino di Windows (si può recuperare). True se è andato tutto bene."""
    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [("hwnd", ctypes.c_void_p), ("wFunc", ctypes.c_uint), ("pFrom", ctypes.c_wchar_p),
                    ("pTo", ctypes.c_wchar_p), ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", ctypes.c_int),
                    ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", ctypes.c_wchar_p)]
    FO_DELETE, FOF_ALLOWUNDO, FOF_NOCONFIRMATION, FOF_SILENT, FOF_NOERRORUI = 3, 0x40, 0x10, 0x4, 0x400
    op = SHFILEOPSTRUCTW(None, FO_DELETE, "\0".join(percorsi) + "\0\0", None,
                         FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI, 0, None, None)
    return ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) == 0 and not op.fAnyOperationsAborted


def _compagni(percorso):
    """Sottotitoli e file collegati con lo stesso nome (Episodio.ita.srt, Episodio.nfo…)."""
    cartella = os.path.dirname(percorso)
    base = os.path.splitext(os.path.basename(percorso))[0].lower()
    out = []
    try:
        nomi = os.listdir(cartella)
    except OSError:
        return out
    for n in nomi:
        p = os.path.join(cartella, n)
        if p == percorso or not os.path.isfile(p):
            continue
        b, est = os.path.splitext(n)
        if b.lower() == base or b.lower().startswith(base + "."):
            if est.lower() in catalogo.SOTTOTITOLI or est.lower() in (".nfo", ".jpg", ".png"):
                out.append(p)
    return out


def identita_file(percorso):
    """Impronta del file locale: non segue collegamenti simbolici."""
    import stat
    if os.name == "nt":
        fd, h = _apri_identita_windows(percorso, 0x80)
        try:
            s = os.fstat(fd)
        finally:
            os.close(fd)
    else:
        s = os.stat(percorso, follow_symlinks=False)
    if (not stat.S_ISREG(s.st_mode) or not s.st_ino
            or getattr(s, "st_file_attributes", 0) & 0x400):
        raise OSError("Identità file non verificabile")
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns


def _apri_identita_windows(percorso, accesso):
    import msvcrt
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    apri = k.CreateFileW
    apri.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                     ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    apri.restype = wintypes.HANDLE
    h = apri(os.path.abspath(percorso), accesso, 1, None, 3, 0x00200000, None)
    if h == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return msvcrt.open_osfhandle(h, os.O_RDONLY), h
    except BaseException:
        k.CloseHandle.argtypes = [wintypes.HANDLE]
        k.CloseHandle(h)
        raise


def _senza_reparse_windows(percorso):
    """Rifiuta junction, symlink e altri reparse point negli antenati esistenti."""
    percorso = os.path.abspath(percorso)
    while True:
        s = os.lstat(percorso)
        if getattr(s, "st_file_attributes", 0) & 0x400:
            raise OSError("Percorso reparse non ammesso")
        padre = os.path.dirname(percorso)
        if padre == percorso:
            return
        percorso = padre


def _apri_directory_windows(percorso):
    """Directory handle that denies rename/delete/replacement until closed.
    FILE_LIST_DIRECTORY is required: attribute-only handles bypass share-mode checks."""
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    apri = k.CreateFileW
    apri.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                     ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    apri.restype = wintypes.HANDLE
    chiudi = k.CloseHandle
    chiudi.argtypes = [wintypes.HANDLE]
    leggi = k.GetFileInformationByHandleEx
    leggi.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    leggi.restype = wintypes.BOOL
    # Share read/write, never delete; BACKUP_SEMANTICS | OPEN_REPARSE_POINT.
    h = apri(percorso, 0x1, 0x1 | 0x2, None, 3, 0x02000000 | 0x00200000, None)
    if h == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        info = (wintypes.DWORD * 2)()   # FileAttributeTagInfo: attributes, reparse tag
        if not leggi(h, 9, info, ctypes.sizeof(info)):
            raise ctypes.WinError(ctypes.get_last_error())
        if info[0] & 0x400 or not info[0] & 0x10:
            raise OSError("Percorso reparse o non directory non ammesso")
    except BaseException:
        chiudi(h)
        raise
    return lambda: chiudi(h)


@contextmanager
def _antenati_bloccati_windows(cartella):
    """Verify and pin every directory from the volume root down to cartella.
    Each level is opened under already pinned parents, so no ancestor can be swapped
    for a junction between the check and the operation. Any failure refuses the operation."""
    catena, attuale = [], os.path.abspath(cartella)
    while True:
        catena.append(attuale)
        padre = os.path.dirname(attuale)
        if padre == attuale:
            break
        attuale = padre
    chiusure = []
    try:
        for directory in reversed(catena):
            chiusure.append(_apri_directory_windows(directory))
        yield
    finally:
        for chiudi in reversed(chiusure):
            chiudi()


# --------------------------------------------------------------------------- quarantena
# Una sola cartella per libreria, con dentro una cartella per ogni video. Fino alla beta 30 ce n'era una accanto a ogni file.
# Il nome comincia come quelle di prima: anche una versione vecchia continua a ignorarla.
VOCE_VECCHIA = ".mycinema-quarantena-"
CONTENITORE = ".mycinema-quarantena-video"
SERVIZIO = {"manifesto.json", ".ignore"}
_quarantena = threading.RLock()


def _windows():
    return os.name == "nt"


def _base_quarantena(percorso):
    """La cartella della libreria se il file è lì dentro e sullo stesso disco, altrimenti quella del file."""
    from core.compiti import cartella_media
    cartella = os.path.dirname(percorso)
    try:
        radice = cartella_media()
        if radice and _dentro(cartella, radice) and os.stat(radice).st_dev == os.stat(cartella).st_dev:
            return os.path.abspath(radice)
    except (OSError, ValueError):
        pass
    return cartella


def _dentro(percorso, radice):
    radice = os.path.normcase(os.path.abspath(radice))
    return os.path.commonpath([os.path.normcase(os.path.abspath(percorso)), radice]) == radice


def _nel_contenitore(cartella):
    return os.path.basename(os.path.dirname(cartella)).casefold() == CONTENITORE


def _scrivi_sicuro(percorso, testo=""):
    with open(percorso, "x", encoding="utf-8") as f:
        f.write(testo)
        f.flush()
        os.fsync(f.fileno())


def _crea_voce(base, origine, identita, **altro):
    """Prepara la cartella di un video, con il manifesto già scritto: un'interruzione non lascia mai un video senza provenienza."""
    contenitore = os.path.join(base, CONTENITORE)
    os.makedirs(contenitore, exist_ok=True)
    _senza_reparse_windows(contenitore)
    # I programmi che leggono la libreria ignorano le directory contenenti .ignore.
    if not os.path.exists(os.path.join(contenitore, ".ignore")):
        _scrivi_sicuro(os.path.join(contenitore, ".ignore"))
    nome = os.path.splitext(os.path.basename(origine))[0].rstrip(" .") or "video"
    n = 1
    while True:
        cartella = os.path.join(contenitore, nome if n == 1 else f"{nome} ({n})")
        try:
            os.mkdir(cartella)
            break
        except FileExistsError:
            n += 1
    destinazione = os.path.join(cartella, os.path.basename(origine))
    try:
        _scrivi_sicuro(os.path.join(cartella, ".ignore"))
        _scrivi_sicuro(os.path.join(cartella, "manifesto.json"),
                       json.dumps(dict(altro, quando=time.time(), origine=origine, destinazione=destinazione, identita=list(identita)), ensure_ascii=False))
    except BaseException:
        _pulisci_voce(cartella)
        raise
    return cartella, destinazione


def _pulisci_voce(cartella, origine=None):
    """Toglie una voce senza più il video. Se contiene altro resta com'è. Con [origine] sistema anche la sua scheda .nfo."""
    try:
        if origine and not origine.casefold().endswith(".nfo"):
            nome = os.path.splitext(os.path.basename(origine))[0] + ".nfo"
            scheda, posto = os.path.join(cartella, nome), os.path.join(os.path.dirname(origine), nome)
            if set(os.listdir(cartella)) <= SERVIZIO | {nome} and os.path.isfile(scheda):
                if os.path.isfile(origine) and not os.path.lexists(posto):
                    os.rename(scheda, posto)
                else:
                    os.remove(scheda)
        nomi = os.listdir(cartella)
        if not set(nomi) <= SERVIZIO:
            return False
        for n in nomi:
            os.remove(os.path.join(cartella, n))
        os.rmdir(cartella)
        contenitore = os.path.dirname(cartella)
        if _nel_contenitore(cartella) and os.listdir(contenitore) == [".ignore"]:
            os.remove(os.path.join(contenitore, ".ignore"))
            os.rmdir(contenitore)
        return True
    except OSError:
        logging.warning("quarantena: una cartella vuota non è stata tolta")
        return False


def _isola_windows(percorso, identita, *, registra_rimozione=True):
    """Sposta il file verificato in quarantena, con gli antenati bloccati. Ritorna dov'è adesso."""
    percorso = os.path.abspath(percorso)
    with _quarantena, _antenati_bloccati_windows(os.path.dirname(percorso)):
        _senza_reparse_windows(percorso)
        if identita_file(percorso) != tuple(identita):
            raise OSError("Identità handle diversa")
        cartella, destinazione = _crea_voce(_base_quarantena(percorso), percorso, identita)
        try:
            with _antenati_bloccati_windows(cartella):
                esito = _sposta_verificato_windows(percorso, identita, destinazione)
        except BaseException:
            _pulisci_voce(cartella)
            raise
    if registra_rimozione:
        from core import file_mancanti
        file_mancanti.rimossi([(percorso, list(identita[:4]))])
    return esito


def _sposta_verificato_windows(percorso, identita, destinazione):
    """Rinomina il file verificato tramite handle, senza sovrascrivere destinazioni."""
    import stat
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    modifica = k.SetFileInformationByHandle
    modifica.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    modifica.restype = wintypes.BOOL
    _senza_reparse_windows(percorso)
    fd, h = _apri_identita_windows(percorso, 0x10000 | 0x80)
    try:
        s = os.fstat(fd)
        if not stat.S_ISREG(s.st_mode) or (s.st_dev, s.st_ino, s.st_size,
                s.st_mtime_ns, s.st_ctime_ns) != tuple(identita):
            raise OSError("Identità handle diversa")
        if getattr(s, "st_file_attributes", 0) & 0x400:
            raise OSError("Reparse point non ammesso")
        _senza_reparse_windows(os.path.dirname(destinazione))
        if os.path.lexists(destinazione):
            raise FileExistsError(destinazione)
        nome = destinazione.encode("utf-16-le")
        class Rinomina(ctypes.Structure):
            _fields_ = [("ReplaceIfExists", ctypes.c_ubyte), ("RootDirectory", wintypes.HANDLE),
                        ("FileNameLength", wintypes.DWORD), ("FileName", ctypes.c_wchar * 1)]
        offset = Rinomina.FileName.offset
        buf = ctypes.create_string_buffer(max(ctypes.sizeof(Rinomina), offset + len(nome) + 2))
        info = Rinomina.from_buffer(buf)
        info.ReplaceIfExists = False
        info.RootDirectory = None
        info.FileNameLength = len(nome)
        ctypes.memmove(ctypes.addressof(buf) + offset, nome, len(nome))
        if not modifica(h, 3, buf, len(buf)):
            raise ctypes.WinError(ctypes.get_last_error())
        return destinazione
    finally:
        os.close(fd)


def _manifesto(cartella):
    with open(os.path.join(cartella, "manifesto.json"), encoding="utf-8") as f:
        return json.load(f)


def _trova_voce(cartella):
    """Chi ricordava la cartella di prima (Raccolta, annulla) ritrova la voce dopo che è stata raccolta con le altre."""
    cartella = os.path.abspath(cartella)
    if os.path.isdir(cartella):
        return cartella
    base = os.path.dirname(cartella)
    while True:
        for voce in _voci_del_contenitore(os.path.join(base, CONTENITORE)):
            try:
                if _norma(_manifesto(voce)["prima"]) == _norma(cartella):
                    return voce
            except (OSError, ValueError, KeyError, TypeError):
                continue
        if os.path.dirname(base) == base:
            return cartella
        base = os.path.dirname(base)


def _voci_del_contenitore(contenitore):
    try:
        return [os.path.join(contenitore, n) for n in sorted(os.listdir(contenitore)) if os.path.isdir(os.path.join(contenitore, n))]
    except OSError:
        return []


def _verifica_quarantena_windows(cartella):
    """Controlla che la voce sia davvero nostra e che il video sia quello messo da parte."""
    if not _windows():
        raise OSError("Recupero disponibile solo su Windows")
    cartella = os.path.abspath(cartella)
    _senza_reparse_windows(os.path.join(cartella, "manifesto.json"))
    m = _manifesto(cartella)
    origine, destinazione = m["origine"], m["destinazione"]
    if _nel_contenitore(cartella):
        nostra = os.path.abspath(origine) == origine and _dentro(origine, os.path.dirname(os.path.dirname(cartella)))
    else:
        nostra = os.path.basename(cartella).startswith(VOCE_VECCHIA) and os.path.dirname(cartella) == os.path.dirname(origine)
    if not nostra or destinazione != os.path.join(cartella, os.path.basename(origine)):
        raise OSError("Manifesto non coerente")
    _senza_reparse_windows(destinazione)
    attuale = identita_file(destinazione)
    if attuale[:4] != tuple(m["identita"])[:4]:
        raise OSError("File in quarantena non corrispondente")
    return origine, destinazione, attuale


def inventario_quarantena_windows(libreria):
    """Elenca anche le voci non verificabili, senza modificare alcun file."""
    if not _windows():
        return []
    cartelle = []
    for radice, dirs, _ in os.walk(libreria, followlinks=False):
        for nome in list(dirs):
            if nome.casefold().startswith(VOCE_VECCHIA):
                dirs.remove(nome)
                cartella = os.path.join(radice, nome)
                cartelle += _voci_del_contenitore(cartella) if nome.casefold() == CONTENITORE else [cartella]
    out = []
    for cartella in cartelle:
        voce = {"cartella": cartella, "verificata": False}
        try:
            origine, _, attuale = _verifica_quarantena_windows(cartella)
            voce.update(origine=origine, dimensione=attuale[2], identita=attuale, quando=_manifesto(cartella).get("quando"), verificata=True)
        except (OSError, ValueError, TypeError, KeyError):
            pass
        out.append(voce)
    return sorted(out, key=lambda v: (v["verificata"], v.get("origine", v["cartella"]).casefold()))


GIORNI_QUARANTENA = 7


def giorni_quarantena():
    from core import impostazioni
    giorni = impostazioni.carica().get("quarantena_giorni")
    return giorni if giorni in impostazioni.SCELTE["quarantena_giorni"] else GIORNI_QUARANTENA


def giorni_rimasti(voce, giorni, adesso=None):
    """Fra quanti giorni si elimina da sola; None se non si sa da quando è lì (le cartelle di prima contano da quando sono state raccolte)."""
    quando = voce.get("quando")
    if voce.get("verificata") is not True or type(quando) not in (int, float):
        return None
    passati = ((time.time() if adesso is None else adesso) - quando) / 86400
    return None if passati < 0 else max(0, math.ceil(giorni - passati))


def svuota_scadute(libreria, giorni, *, stop=None, adesso=None):
    """Elimina i video rimasti in quarantena per i giorni scelti nelle Impostazioni. Ritorna (quanti, byte liberati)."""
    quanti = liberati = 0
    for voce in inventario_quarantena_windows(libreria):
        if stop is not None and stop.is_set():
            break
        if giorni_rimasti(voce, giorni, adesso) != 0:
            continue
        try:
            liberati += svuota_voce_quarantena_windows(voce["cartella"], conferma=True, attesa=(voce["origine"], voce["identita"]))
            quanti += 1
        except (OSError, ValueError, KeyError, TypeError):
            logging.exception("quarantena: un video scaduto non è stato eliminato")
    return quanti, liberati


def raccogli_quarantena(libreria):
    """Porta nella cartella unica le voci sparse delle versioni di prima e toglie quelle rimaste senza video. Ritorna quante ne ha spostate."""
    spostate = 0
    with _quarantena:
        for voce in inventario_quarantena_windows(libreria):
            cartella = voce["cartella"]
            try:
                if not voce["verificata"]:
                    try:
                        origine = _manifesto(cartella)["origine"]
                    except (OSError, ValueError, KeyError, TypeError):
                        origine = None
                    _pulisci_voce(cartella, origine)
                elif not _nel_contenitore(cartella):
                    _raccogli_voce(voce)
                    spostate += 1
            except (OSError, ValueError, KeyError, TypeError):
                logging.exception("quarantena: una voce resta dov'era")
    return spostate


def _raccogli_voce(voce):
    vecchia, origine = voce["cartella"], voce["origine"]
    with _antenati_bloccati_windows(vecchia):
        _, video, identita = _verifica_quarantena_windows(vecchia)
        nuova, destinazione = _crea_voce(_base_quarantena(origine), origine, identita, prima=vecchia)
        try:
            with _antenati_bloccati_windows(nuova):
                _sposta_verificato_windows(video, identita, destinazione)
        except BaseException:
            _pulisci_voce(nuova)
            raise
    for nome in os.listdir(vecchia):   # la scheda .nfo segue il suo film
        if nome not in SERVIZIO:
            os.rename(os.path.join(vecchia, nome), os.path.join(nuova, nome))
    _pulisci_voce(vecchia)


def recupera_quarantena_windows(cartella, *, attesa=None):
    """Ripristino esplicito, senza sovrascrivere un file apparso nel frattempo."""
    if not _windows():
        raise OSError("Recupero disponibile solo su Windows")
    with _quarantena:
        cartella = _trova_voce(cartella)
        with _antenati_bloccati_windows(cartella):
            origine, destinazione, attuale = _verifica_quarantena_windows(cartella)
            if attesa is not None and attesa != (origine, attuale):
                raise OSError("Voce cambiata dopo la conferma")
            # La cartella della stagione può essere stata tolta perché vuota.
            os.makedirs(os.path.dirname(origine), exist_ok=True)
            with _antenati_bloccati_windows(os.path.dirname(origine)):
                _sposta_verificato_windows(destinazione, attuale, origine)
        _pulisci_voce(cartella, origine)
    return origine


def ripristina_e_tieni(voce):
    """Ripristina una voce verificata e la protegge: è ancora «vista», quindi il giro successivo la riprenderebbe.
    La protezione viene prima, così un'interruzione non lascia mai il video ripristinato ma esposto."""
    origine = voce["origine"]
    gia_tenuta = _norma(origine) in tenuti()
    if not gia_tenuta:
        tieni([origine])
    try:
        return recupera_quarantena_windows(voce["cartella"], attesa=(origine, voce["identita"]))
    except BaseException:
        if not gia_tenuta:
            non_tenere([origine])
        raise


def svuota_voce_quarantena_windows(cartella, *, conferma=False, attesa=None):
    """Elimina una sola voce verificata, esclusivamente su conferma esplicita."""
    if conferma is not True:
        raise ValueError("Conferma esplicita necessaria")
    if not _windows():
        raise OSError("Eliminazione disponibile solo su Windows")
    with _quarantena:
        cartella = _trova_voce(cartella)
        with _antenati_bloccati_windows(cartella):
            origine, destinazione, attuale = _verifica_quarantena_windows(cartella)
            if attesa is not None and attesa != (origine, attuale):
                raise OSError("Voce cambiata dopo la conferma")
            _elimina_windows_verificato(destinazione, attuale)
        _pulisci_voce(cartella, origine)
    return attuale[2]


def _elimina_windows_verificato(percorso, identita):
    """Eliminazione definitiva del solo oggetto aperto e verificato.
    L'identità è controllata sullo stesso handle: uno scambio di antenati non può cambiare il file eliminato."""
    import stat
    from ctypes import wintypes
    fd, h = _apri_identita_windows(percorso, 0x10000 | 0x80)
    try:
        s = os.fstat(fd)
        if (not stat.S_ISREG(s.st_mode) or getattr(s, "st_file_attributes", 0) & 0x400
                or (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns) != identita):
            raise OSError("Identità handle diversa")
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        modifica = k.SetFileInformationByHandle
        modifica.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        modifica.restype = wintypes.BOOL
        elimina = ctypes.c_ubyte(1)
        if not modifica(h, 4, ctypes.byref(elimina), ctypes.sizeof(elimina)):
            raise ctypes.WinError(ctypes.get_last_error())
    finally:
        os.close(fd)


def cancella(voci, cestino=True, cartella=None, log=print, stop=None, verifica=None):
    """Cancella i file scelti; stop interrompe tra un file e l'altro, senza iniziarne altri."""
    liberati, falliti, rimossi = 0, [], []
    for v in voci:
        if stop is not None and stop.is_set():
            break
        percorso = v["percorso"]
        if not verifica and not os.path.exists(percorso):
            continue   # già andato via insieme a un altro
        try:
            from contextlib import nullcontext
            with verifica(v) if verifica else nullcontext(True) as ammessa:
                if not ammessa:
                    raise OSError("Storico o profilo cambiato: cancellazione sospesa")
                if verifica and os.name == "nt" and not v.get("identita_file"):
                    raise OSError("Identità file non verificata")
                if verifica and v.get("identita_file") is not None:
                    if identita_file(percorso) != v["identita_file"]:
                        raise OSError("File sostituito: cancellazione sospesa")
                if stop is not None and stop.is_set():
                    raise OSError("Arresto richiesto")
                tutti = [percorso] + ([] if verifica else [x for x in _compagni(percorso) if os.path.exists(x)])
                from core import file_mancanti
                s = os.stat(percorso)
                f = file_mancanti.firma(s)
                dim = s.st_size + sum(os.path.getsize(x) for x in tutti[1:])
                if verifica and v.get("identita_file") is not None and identita_file(percorso) != v["identita_file"]:
                    raise OSError("File sostituito: cancellazione sospesa")
                # Una voce (video + sottotitoli) è una singola operazione: se la chiusura
                # arriva durante l'operazione, completiamo questa voce e poi ci fermiamo.
                if verifica and os.name == "nt":
                    if cestino is True:
                        _isola_windows(percorso, v["identita_file"], registra_rimozione=False)
                        rimossi.append((percorso, f))
                        dim = 0  # isolamento sullo stesso disco: nessuno spazio liberato
                    elif cestino is False:
                        _elimina_windows_verificato(percorso, v["identita_file"])
                        rimossi.append((percorso, f))
                    else:
                        raise OSError("Preferenza di cancellazione non valida")
                elif cestino and os.name == "nt":
                    if not _nel_cestino(tutti):
                        raise OSError("il Cestino ha rifiutato il file (forse è aperto)")
                    rimossi.append((percorso, f))
                else:
                    for x in tutti:
                        os.remove(x)
                        if x == percorso:
                            rimossi.append((percorso, f))
            liberati += dim
            log(f"Cancellato: {v['titolo']}")
        except OSError as exc:
            falliti.append((v, str(exc)))
            log(f"Non cancellato ({exc}): {v['titolo']}")
    if rimossi:
        from core import file_mancanti
        file_mancanti.rimossi(rimossi)
    if cartella and verifica is None and not (stop is not None and stop.is_set()):
        for radice, _, _ in os.walk(cartella, topdown=False):
            if stop is not None and stop.is_set():
                break
            if os.path.normcase(radice) == os.path.normcase(cartella):
                continue
            try:
                if not os.listdir(radice):
                    os.rmdir(radice)
            except OSError:
                pass
    if liberati:
        with profili.mantieni_attivo():
            s = stato(rigorosa=True)
            s["liberati"] = s.get("liberati", 0) + liberati
            salva(s)
    return liberati, falliti


# --------------------------------------------------------------------------- avanzi delle serie finite
# Quando di una serie non resta più nessun video, nella sua cartella possono restare sottotitoli, immagini, file
# .nfo, «sample» e simili. Li tolgo SOLO se sono tutti di questi tipi: se c'è qualcos'altro la cartella resta com'è.
RESIDUI = catalogo.SOTTOTITOLI | {".nfo", ".jpg", ".jpeg", ".png", ".webp", ".gif", ".txt", ".url", ".sfv", ".md5",
                                  ".nzb", ".xml", ".bif", ".db", ".ini", ".srr", ".lnk", ".log"}
SAMPLE_MAX = 300 * 1024 ** 2   # un «sample» è un video di pochi secondi


def _e_sample(nome, percorso):
    import re
    if not re.search(r"(?:^|[\W_])sample(?:[\W_]|$)", nome.lower()):
        return False
    try:
        return os.path.getsize(percorso) <= SAMPLE_MAX
    except OSError:
        return False


def residui_serie_finite(cartella):
    """File rimasti nelle cartelle delle serie (e degli anime) di cui hai già visto qualcosa e che non hanno più
    nessun episodio. Restituisce voci come quelle di da_cancellare_in_automatico."""
    if not cartella or not os.path.isdir(cartella):
        return []
    from core import identificazioni
    try:
        gruppi = identificazioni.gruppi_serie(rigoroso=True)
    except (OSError, ValueError, TypeError):
        logging.warning("Pulizia residui sospesa: registro delle identificazioni non valido")
        return []
    riconciliate = {catalogo.chiave(n) for g in gruppi.values() for n in g["nomi"]}
    try:
        tieni = {os.path.normcase(p) for p in stato(rigorosa=True)["tieni"]}
        d = visti.carica(rigorosa=True)
        if d.get("conflitto_inventario"):
            return []
    except (OSError, ValueError, RuntimeError, TypeError):
        logging.warning("Pulizia residui sospesa: storico non verificabile")
        return []
    # Uno storico di visione non dimostra la proprietà dei residui né che la serie sia completa.
    if d.get("revisione_storico"):
        return []
    viste = {k for k, v in (d.get("serie") or {}).items() if (v or {}).get("episodi")}
    out = []
    for gruppo in (catalogo.CARTELLA_SERIE, catalogo.CARTELLA_ANIME, "Serie"):
        base = os.path.join(cartella, gruppo)
        try:
            nomi = sorted(os.listdir(base))
        except OSError:
            continue
        for nome in nomi:
            dir_serie = os.path.join(base, nome)
            if catalogo.chiave(nome) in riconciliate:
                continue
            if not os.path.isdir(dir_serie) or os.path.islink(dir_serie) or catalogo.chiave(nome) not in viste:
                continue
            file, sicura = [], True
            for radice, _, files in os.walk(dir_serie):
                for f in files:
                    pf = os.path.join(radice, f)
                    est = os.path.splitext(f)[1].lower()
                    if est in catalogo.VIDEO and not _e_sample(f, pf):
                        sicura = False   # c'è ancora un episodio: la serie non è finita sul disco
                    elif est in RESIDUI or (est in catalogo.VIDEO and _e_sample(f, pf)):
                        file.append(pf)
                    else:
                        sicura = False   # un file che non conosco: non tocco niente
                if not sicura:
                    break
            if not sicura:
                continue
            for pf in file:
                if os.path.normcase(os.path.abspath(pf)) in tieni:
                    continue
                try:
                    dim = os.path.getsize(pf)
                except OSError:
                    continue
                out.append({"percorso": pf, "dimensione": dim, "serie": nome, "stagione": None, "episodio": None,
                            "titolo": f"{nome}: {os.path.relpath(pf, dir_serie)}", "sicuro": True,
                            "fonte": "rimasto nella cartella di una serie finita"})
    return out


def gb(byte):
    return f"{byte / 1024 ** 3:.1f} GB" if byte >= 1024 ** 3 else f"{byte / 1024 ** 2:.0f} MB"


# --------------------------------------------------------------------------- cancellazione automatica
def _data_verificabile(data):
    import datetime as dt
    if data in visti.DA_MANO:
        return True
    try:
        dt.date.fromisoformat(str(data or "")[:10])
        return True
    except ValueError:
        return False


def _dal_giorno_dopo(data):
    """Visto in un giorno precedente a oggi (o segnato a mano/senza data: vale subito)."""
    import datetime as dt
    try:
        return dt.date.fromisoformat(str(data or "")[:10]) < dt.date.today()
    except ValueError:
        return True


_gia_detto = set()


def _guardato_davvero(data, voce, percorso, s=None):
    """Per cancellare da soli non basta che un lettore dica «finito»: serve averlo guardato. Segnato a mano, decide la persona."""
    if data == visti.RECUPERATO:
        return s is not None and _confermato(s, percorso)  # A reconstructed history is never automatic deletion evidence: only a yes for that file.
    if "T" not in str(data or ""):
        return True
    from core import analisi_video, riprese, visioni
    durata = float((riprese.di(voce) or {}).get("durata_s") or 0) or (analisi_video.durata_minuti(percorso) or 0) * 60
    if visioni.guardato_davvero(visioni.titolo(voce), durata, voce.get("anno")):
        return True
    if percorso not in _gia_detto:   # ogni ora la stessa riga per ogni file riempiva il registro
        _gia_detto.add(percorso)
        logging.info("pulizia automatica: %s risulta visto ma guardato solo in parte, lo tengo", os.path.basename(percorso))
    return False


def da_cancellare_in_automatico(cartella, avanti=1, subito=False, da_chiedere=None):
    """Da cancellare da soli: gli episodi visti quando hai visto anche i `avanti` episodi che vengono dopo
    (nella stessa serie, anche a cavallo tra stagioni), dal giorno dopo averli visti — così l'ultimo episodio
    visto resta sempre e quelli di oggi si possono rivedere — e i film visti fino alla fine, dal giorno dopo.
    Mai quelli che hai scelto di tenere, mai gli episodi andati avanti mentre dormivi. Quelli partiti da soli senza che nessuno toccasse
    niente aspettano un sì, e intanto non bastano a far cancellare quello prima: è lì che ci si addormenta.
    [da_chiedere]: lista che riceve i titoli recuperati che passerebbero tutti gli altri controlli."""
    from core import identificazioni, riprese, sonno
    if not cartella or not os.path.isdir(cartella):
        return []
    try:
        gruppi = identificazioni.gruppi_serie(rigoroso=True)
    except (OSError, ValueError, TypeError):
        logging.warning("Pulizia automatica sospesa: registro delle identificazioni non valido")
        return []
    try:
        s, dormivi, da_soli = stato(rigorosa=True), sonno.titoli_recenti(rigorosa=True), sonno.andati_da_soli(rigorosa=True)
    except registri.Illeggibile:
        logging.warning("Pulizia automatica sospesa: non si legge che cosa hai scelto di tenere")
        return []
    tieni = identificazioni.estendi_percorsi_da_tenere(os.path.normcase(os.path.abspath(p)) for p in s["tieni"])
    pendenti = identificazioni.percorsi_protetti()

    def protetto(percorso):
        return os.path.normcase(os.path.abspath(percorso)) in tieni or (
            bool(pendenti) and identificazioni.percorso_canonico(percorso) in pendenti)

    try:
        d = visti.carica(rigorosa=True)
        if d.get("conflitto_inventario"):
            return []
    except (OSError, ValueError, RuntimeError, TypeError):
        logging.warning("Pulizia automatica sospesa: storico non verificabile")
        return []
    riconciliate = {catalogo.chiave(n) for g in gruppi.values() for n in g["nomi"]}
    from core import raccolta
    try:
        anni_acquisiti = raccolta.anni_episodi_acquisiti()
    except (OSError, ValueError, TypeError, KeyError):
        logging.warning("Pulizia serie sospesa: registro Raccolta non verificabile")
        anni_acquisiti = None

    def edizione_incerta(nome, percorso):
        if anni_acquisiti is None:
            return True
        if not anni_acquisiti:
            return False
        anno = anni_acquisiti.get(identificazioni.percorso_canonico(percorso))
        return bool(anno and catalogo.anno_serie(nome) != anno)

    serie, film = media.libreria(cartella)
    out, sospesi = [], []
    recuperati = set(s.get("recuperati") or [])

    def ammesso(data, voce, percorso, scheda):
        if scheda["titolo"] in da_soli and "T" in str(data or "") and not _confermato(s, percorso):   # segnato a mano, decide la persona
            sospesi.append(dict(scheda, percorso=percorso, dimensione=os.path.getsize(percorso), sicuro=True, da_solo=True))
            return False
        if _guardato_davvero(data, voce, percorso, s):
            return True
        if data == visti.RECUPERATO and riprese.chiave(voce) in recuperati:
            sospesi.append(dict(scheda, percorso=percorso, dimensione=os.path.getsize(percorso), sicuro=True))
        return False

    for nome, stagioni in serie.items():
        # Una singola cartella non rappresenta più tutta la serie. Non decidere la cancellazione su di essa.
        if catalogo.chiave(nome) in riconciliate:
            continue
        gia = visti.episodi_visti(d, nome)
        if not gia:
            continue
        locali = {(st, ep) for st, eps in stagioni.items() for ep in eps}
        ordine = sorted(locali | gia)
        date_ep = (d.get("serie", {}).get(catalogo.chiave(nome)) or {}).get("episodi", {})
        soli = {(st, ep) for st, ep in gia if f"{nome} S{st:02d}E{ep:02d}" in da_soli and "T" in str(date_ep.get(f"{st}x{ep}") or "")}
        for i, (st, ep) in enumerate(ordine):
            if (st, ep) not in locali or (st, ep) not in gia:
                continue
            dopo = ordine[i + 1:i + 1 + avanti]
            if len(dopo) < avanti or not all(x in gia and (x not in soli or (st, ep) in soli) for x in dopo):
                continue
            if (d.get("revisione_storico") and not _data_verificabile(date_ep.get(f"{st}x{ep}"))) or (not subito and not _dal_giorno_dopo(date_ep.get(f"{st}x{ep}"))):
                continue   # visto oggi: resta fino a domani, se vuoi rivederne un pezzo
            p = stagioni[st][ep]
            titolo = f"{nome} S{st:02d}E{ep:02d}"
            if (protetto(p) or titolo in dormivi or visti.in_corso_di_nuovo(nome, st, ep)
                    or not os.path.exists(p) or edizione_incerta(nome, p)):
                continue
            if not ammesso(date_ep.get(f"{st}x{ep}"), {"tipo": "episodio", "serie": nome, "stagione": st, "episodio": ep}, p,
                           {"serie": nome, "stagione": st, "episodio": ep, "titolo": titolo}):
                continue
            out.append({"percorso": p, "dimensione": os.path.getsize(p), "serie": nome, "stagione": st,
                        "episodio": ep, "titolo": titolo, "sicuro": True, "fonte": "visto, e anche il successivo"})
        # serie finita: hai visto TUTTI gli episodi che hai sul disco. Va via anche l'ultimo (che non ha un
        # successivo), come per i film dal giorno dopo, così se vuoi rivedere il finale hai tempo.
        if locali <= gia:
            date = (d.get("serie", {}).get(catalogo.chiave(nome)) or {}).get("episodi", {})
            gia_in_lista = {(x["stagione"], x["episodio"]) for x in out + sospesi if x["serie"] == nome}
            for st, ep in sorted(locali - gia_in_lista if not soli else soli & locali - gia_in_lista):
                p = stagioni[st][ep]
                titolo = f"{nome} S{st:02d}E{ep:02d}"
                if (protetto(p) or titolo in dormivi or visti.in_corso_di_nuovo(nome, st, ep)
                        or not os.path.exists(p) or edizione_incerta(nome, p)):
                    continue
                if (d.get("revisione_storico") and not _data_verificabile(date.get(f"{st}x{ep}"))) or (not subito and not _dal_giorno_dopo(date.get(f"{st}x{ep}"))):
                    continue
                if not ammesso(date.get(f"{st}x{ep}"), {"tipo": "episodio", "serie": nome, "stagione": st, "episodio": ep}, p,
                               {"serie": nome, "stagione": st, "episodio": ep, "titolo": titolo}):
                    continue
                out.append({"percorso": p, "dimensione": os.path.getsize(p), "serie": nome, "stagione": st,
                            "episodio": ep, "titolo": titolo, "sicuro": True, "fonte": "serie finita"})
    # film: quando l'hai visto fino alla fine, dal giorno dopo (se vuoi rivedere una scena hai tempo)
    import datetime as dt
    oggi = dt.date.today()
    # A title-only watch record cannot authorize deletion of ambiguous copies.
    # Preserve all candidates until identity is resolved, including missing years.
    per_titolo = {}
    for titolo, anno, p in film:
        per_titolo.setdefault(catalogo.chiave(titolo), set()).add(
            identificazioni.percorso_canonico(p))
    for titolo, anno, p in film:
        chiave = catalogo.chiave(titolo)
        voci = [d["film"][k] for k in visti.chiavi_del_film(d["film"], titolo, anno)]
        v = next((x for x in voci if str(x.get("anno")) == str(anno)), voci[0] if voci else None)
        if not v or protetto(p) or visti.in_corso_di_nuovo(titolo, anno=anno) or not os.path.exists(p):
            continue
        if d.get("revisione_storico") and not _data_verificabile(v.get("data")):
            continue
        anno_visto = v.get("anno")
        if len(per_titolo[chiave]) != 1 or (
                not anno_visto or not anno or str(anno_visto) != str(anno)):
            logging.warning("Pulizia automatica sospesa: identità film ambigua")
            continue
        try:
            giorno = dt.date.fromisoformat(str(v.get("data") or "")[:10])
        except ValueError:
            giorno = None   # segnato a mano: vale subito
        if giorno and giorno >= oggi and not subito:
            continue
        if not ammesso(v.get("data"), {"tipo": "film", "titolo": titolo, "anno": anno}, p,
                       {"serie": "Film", "stagione": None, "episodio": None, "titolo": f"{titolo} ({anno})"}):
            continue
        out.append({"percorso": p, "dimensione": os.path.getsize(p), "serie": "Film", "stagione": None,
                    "episodio": None, "titolo": f"{titolo} ({anno})", "sicuro": True, "fonte": "film visto"})
    if da_chiedere is not None and sospesi:
        # A file with several episodes is asked only when all of them qualify.
        chiesti = {_norma(v["percorso"]) for v in sospesi}
        da_chiedere += [v for v in _file_completi(serie, sospesi + out) if _norma(v["percorso"]) in chiesti]
    return _file_completi(serie, out)
