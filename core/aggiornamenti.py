"""Controllo e installazione degli aggiornamenti da GitHub Releases.

- Programma installato (.exe): scarica l'installer della nuova versione e lo avvia in modalità silenziosa;
  l'installer sostituisce i file e riapre MyCinema.
- Programma avviato da Python (prova_subito.bat): scarica il codice della nuova versione e sostituisce i file
  del programma (config e dati restano), poi lo riavvia.
"""

import datetime as dt
from email.utils import parsedate_to_datetime
from pathlib import Path
import hashlib
import io
import json
import logging
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

from . import android, lingua, recupero_aggiornamento, rete_sicura
from .versione import REPO, REPO_PRIMA, VERSIONE

UA = {"User-Agent": "MyCinema-updater", "Accept": "application/vnd.github+json"}
NON_TOCCARE = {"config.json", "mycinema.log"}


def _repo_valido(nome):
    return isinstance(nome, str) and bool(re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", nome)) and all(
        p not in (".", "..") for p in nome.split("/"))


def repo():
    try:
        with open(os.path.join(android.cartella_dati(), "aggiornamenti.json"), encoding="utf-8") as f:
            nome = json.load(f).get("repo")
            return nome if _repo_valido(nome) and nome.casefold() != REPO_PRIMA.casefold() else REPO
    except Exception:
        return REPO


BETA, RC, STABILE = range(3)
# Le ultime dieci revisioni Windows sono riservate a rc.1–9 e alla stabile.
ULTIMA_BETA = 65525


def _chiave_versione(valore):
    """Ordina per versione, poi beta < rc < stabile e progressivo numerico."""
    m = re.fullmatch(r"v?([0-9]+)\.([0-9]+)\.([0-9]+)(?:-(beta|rc)\.([0-9]+))?",
                     str(valore or ""), re.I)
    if not m:
        return None
    principale, secondaria, correzione, canale, progressivo = m.groups()
    fase = {"beta": BETA, "rc": RC, "": STABILE}[(canale or "").lower()]
    try:
        base = tuple(map(int, (principale, secondaria, correzione)))
        indice = int(progressivo or 0)
    except ValueError:
        return None
    if max(base) > 65535 or (fase == BETA and not 1 <= indice <= ULTIMA_BETA):
        return None
    if fase == RC and (len(progressivo) != 1 or not 1 <= indice <= 9):
        return None
    return (*base, fase, indice)


def numero(v):
    """Restituisce la chiave ordinabile della versione, oppure None se il formato non è valido."""
    return _chiave_versione(v)


def _piu_nuova(candidata, attuale):
    """Una versione non leggibile, da entrambi i lati, non partecipa al confronto."""
    nuova, installata = _chiave_versione(candidata), _chiave_versione(attuale)
    return nuova is not None and installata is not None and nuova > installata


def installato():
    """True se gira la versione installata (eseguibile), False se gira dal codice sorgente."""
    return getattr(sys, "frozen", False)


def versione_windows(valore):
    """Converte una versione MyCinema in quattro componenti numeriche per VersionInfoVersion."""
    chiave = _chiave_versione(valore)
    if chiave is None:
        raise ValueError("Versione CineFresh non valida per Windows")
    principale, secondaria, correzione, fase, indice = chiave
    revisione = {BETA: indice, RC: ULTIMA_BETA + indice, STABILE: 65535}[fase]
    return f"{principale}.{secondaria}.{correzione}.{revisione}"


def _tag_versione(rel):
    tag = str(rel.get("tag_name") or "")
    versione = tag[1:] if tag[:1].lower() == "v" else tag
    return versione if _chiave_versione(versione) is not None else None


def _info_release(rel, beta=False):
    nuova = (rel.get("tag_name") or "").lstrip("vV")
    setup = next((a for a in rel.get("assets", []) if a.get("name", "").lower().endswith(".exe")), None)
    return {"versione": nuova, "novita": (rel.get("body") or "").strip(),
            "installer": setup and setup["browser_download_url"], "dimensione": setup and setup.get("size"),
            "digest_installer": setup and setup.get("digest"),
            "codice": rel.get("zipball_url"), "beta": bool(beta)}


INTERVALLO_CONTROLLO = 300
ATTESA_LIMITE = 900
_BLOCCO_GITHUB = threading.Lock()
_RISPOSTE_GITHUB = {}
_TENTATIVI_GITHUB = {}
_PAUSA_GITHUB = 0.0


class ControlloNonDisponibile(RuntimeError):
    """Il controllo non è riuscito. L'ultima risposta valida resta disponibile."""

    def __init__(self, chiave, **valori):
        from . import lingua
        super().__init__(lingua.t(chiave, **valori))


def _ritardo_limite(intestazioni, adesso):
    attese = []
    retry = intestazioni.get("Retry-After")
    if retry:
        try:
            attese.append(int(retry))
        except ValueError:
            try:
                data = parsedate_to_datetime(retry)
                if data.tzinfo is None:
                    data = data.replace(tzinfo=dt.timezone.utc)
                attese.append(data.timestamp() - adesso)
            except (TypeError, ValueError, OverflowError):
                pass
    reset = intestazioni.get("X-RateLimit-Reset")
    if reset:
        try:
            attese.append(int(reset) - adesso)
        except ValueError:
            pass
    return max(INTERVALLO_CONTROLLO, *attese) if attese else ATTESA_LIMITE


def _errore_limite(secondi):
    return ControlloNonDisponibile("updates.rate_limited", minuti=max(1, int((secondi + 59) // 60)))


def _risposta_github(percorso, timeout, tipo):
    """Riusa i risultati recenti e impedisce richieste concorrenti o durante la sospensione."""
    global _PAUSA_GITHUB
    with _BLOCCO_GITHUB:
        ora = time.monotonic()
        precedente = _RISPOSTE_GITHUB.get(percorso)
        if precedente is not None and ora - precedente[0] < INTERVALLO_CONTROLLO:
            return precedente[1]
        if ora < _PAUSA_GITHUB:
            raise _errore_limite(_PAUSA_GITHUB - ora)
        ultimo = _TENTATIVI_GITHUB.get(percorso)
        if ultimo is not None and ora - ultimo < INTERVALLO_CONTROLLO:
            raise ControlloNonDisponibile("updates.retry_later")
        _TENTATIVI_GITHUB[percorso] = ora
        richiesta = urllib.request.Request("https://api.github.com/repos/" + percorso, headers=UA)
        try:
            with rete_sicura.apri_api(richiesta, {"api.github.com"}, timeout) as risposta:
                dati = json.loads(risposta.read().decode())
                intestazioni = getattr(risposta, "headers", {})
                if intestazioni.get("X-RateLimit-Remaining") == "0":
                    _PAUSA_GITHUB = time.monotonic() + _ritardo_limite(intestazioni, time.time())
        except urllib.error.HTTPError as errore:
            intestazioni = errore.headers or {}
            limite = errore.code == 429 or (errore.code == 403 and (
                intestazioni.get("X-RateLimit-Remaining") == "0" or intestazioni.get("Retry-After") or
                b"rate limit" in errore.read(4096).lower()
            ))
            errore.close()
            if limite:
                attesa = _ritardo_limite(intestazioni, time.time())
                _PAUSA_GITHUB = time.monotonic() + attesa
                raise _errore_limite(attesa) from None
            if errore.code == 404 and "/releases/tags/" in percorso:
                return None
            raise ControlloNonDisponibile("updates.check_failed") from None
        except (OSError, ValueError, rete_sicura.DestinazioneNonConsentita):
            raise ControlloNonDisponibile("updates.check_failed") from None
        if not isinstance(dati, tipo) or (tipo is list and not all(isinstance(v, dict) for v in dati)):
            raise ControlloNonDisponibile("updates.check_failed")
        _RISPOSTE_GITHUB[percorso] = (time.monotonic(), dati)
        return dati


def controlla(timeout=10, canale="stabile"):
    """Le stabili usano latest; beta e RC seguono il canale di prova fino alla stabile."""
    r = repo()
    if not r:
        raise RuntimeError("Repository degli aggiornamenti non impostato.")
    attuale = _chiave_versione(VERSIONE)
    if canale == "stabile" and attuale is not None and attuale[3] != STABILE:
        canale = "beta"
    if canale == "stabile":
        rel = _risposta_github(f"{r}/releases/latest", timeout, dict) or {}
        versione = _tag_versione(rel)
        if rel.get("draft") or rel.get("prerelease") or not versione:
            return None
        if _chiave_versione(versione)[3] != STABILE or not _piu_nuova(versione, VERSIONE):
            return None
        return _info_release(rel)
    if canale != "beta":
        raise ValueError("Canale aggiornamenti non riconosciuto.")
    releases = _risposta_github(f"{r}/releases?per_page=100", timeout, list) or []
    candidati = []
    for rel in releases:
        if rel.get("draft"):
            continue
        versione = _tag_versione(rel)
        if not versione or not _piu_nuova(versione, VERSIONE):
            continue
        beta = bool(rel.get("prerelease"))
        # Non fidarsi del solo flag GitHub: tag di prova e flag prerelease devono concordare.
        if beta != (_chiave_versione(versione)[3] != STABILE):
            continue
        info = _info_release(rel, beta=beta)
        # prima quelle con l'installer già allegato: appena pubblicata, una release resta senza per
        # qualche minuto (lo costruisce GitHub) e sceglierla farebbe fallire l'aggiornamento
        pronta = bool(info["installer"]) or not installato()
        candidati.append(((pronta, _chiave_versione(versione)), info))
    if not candidati:
        return None
    return max(candidati, key=lambda x: x[0])[1]


def novita_versione(versione=VERSIONE, timeout=10):
    """Le novità della versione indicata (di base quella installata), prese dalla sua pagina su GitHub."""
    r = repo()
    for tag in (f"v{versione}", versione):
        try:
            release = _risposta_github(f"{r}/releases/tags/{tag}", timeout, dict)
        except ControlloNonDisponibile:
            break
        if release is not None:
            return (release.get("body") or "").strip()
    return ""


def _url_pacchetto_valido(url, versione, installer):
    """Il download deve appartenere al repository configurato e al tag scelto."""
    if not isinstance(url, str) or _chiave_versione(versione) is None:
        return False
    try:
        u = urllib.parse.urlsplit(url)
        if u.scheme != "https" or u.username or u.password or u.port is not None or u.query or u.fragment:
            return False
        parti = urllib.parse.unquote(u.path).strip("/").split("/")
        if any(not p or p in (".", "..") or "\\" in p for p in parti):
            return False
        proprietario, progetto = repo().split("/")
        if installer:
            return (u.hostname == "github.com" and len(parti) == 6 and
                    [p.casefold() for p in parti[:2]] == [proprietario.casefold(), progetto.casefold()] and
                    parti[2:4] == ["releases", "download"] and parti[4] in (versione, "v" + versione) and
                    parti[5].lower().endswith(".exe"))
        return (u.hostname == "api.github.com" and len(parti) == 5 and parti[0] == "repos" and
                [p.casefold() for p in parti[1:3]] == [proprietario.casefold(), progetto.casefold()] and
                parti[3] == "zipball" and parti[4] in (versione, "v" + versione))
    except (ValueError, AttributeError):
        return False


# Download URLs begin on GitHub (already checked against repository and tag).
# Keep installer asset redirects and source archive redirects in separate HTTPS families.
_HOST_DOWNLOAD = {
    "github.com": frozenset({"github.com", "release-assets.githubusercontent.com",
                             "objects.githubusercontent.com", "github-releases.githubusercontent.com"}),
    "api.github.com": frozenset({"api.github.com", "codeload.github.com"}),
}


class _RedirectPacchetto(urllib.request.HTTPRedirectHandler):
    def __init__(self, hosts):
        self.hosts = hosts

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if rete_sicura.host_https(newurl) not in self.hosts:
            if fp is not None:
                fp.close()
            raise rete_sicura.DestinazioneNonConsentita()
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _scarica(url, avanzamento=None):
    hosts = _HOST_DOWNLOAD.get(rete_sicura.host_https(url))
    if hosts is None:
        raise rete_sicura.DestinazioneNonConsentita()
    req = urllib.request.Request(url, headers={"User-Agent": UA["User-Agent"]})
    with urllib.request.build_opener(_RedirectPacchetto(hosts)).open(req, timeout=60) as r:
        tot = int(r.headers.get("Content-Length") or 0)
        buf, letti = io.BytesIO(), 0
        while True:
            blocco = r.read(256 * 1024)
            if not blocco:
                break
            buf.write(blocco)
            letti += len(blocco)
            if avanzamento and tot:
                avanzamento(letti / tot)
    return buf.getvalue()


def _aggiorna_sorgenti(dati, cartella):
    """Prepara tutti i file prima di applicare le sostituzioni."""
    cartella = Path(cartella).resolve()
    esclusi = {nome.casefold() for nome in NON_TOCCARE}
    recupero_aggiornamento.recupera_sorgenti(cartella)
    staging = Path(tempfile.mkdtemp(prefix=recupero_aggiornamento.PREFISSO, dir=cartella))
    conserva = False
    try:
        with zipfile.ZipFile(io.BytesIO(dati)) as archivio:
            preparati = staging / "nuovi"
            precedenti = staging / "precedenti"
            elementi = archivio.infolist()
            if not elementi:
                raise RuntimeError("L'archivio della nuova versione è vuoto.")
            radice = elementi[0].filename.split("/")[0]
            destinazioni = {}
            for elemento in elementi:
                parti = elemento.filename.removesuffix("/").split("/")
                if parti[0] != radice or any(
                    not parte or parte in {".", ".."} or parte[-1] in ". "
                    or any(c in parte for c in '\x00\\:<>|?"*')
                    for parte in parti
                ):
                    raise RuntimeError("L'archivio contiene un percorso non valido.")
                if elemento.is_dir():
                    continue
                relative = parti[1:]
                if not relative:
                    raise RuntimeError("L'archivio non contiene la cartella della nuova versione.")
                if relative[0].casefold() in {".git", "dist", "build"} or relative[-1].casefold() in esclusi:
                    continue
                tipo = stat.S_IFMT(elemento.external_attr >> 16)
                if tipo not in (0, stat.S_IFREG):
                    raise RuntimeError("L'archivio contiene un elemento che non è un file.")
                chiave = tuple(parte.casefold() for parte in relative)
                dest = cartella.joinpath(*relative)
                if chiave in destinazioni or dest.resolve() != dest:
                    raise RuntimeError("L'archivio contiene destinazioni in conflitto.")
                nuovo = preparati.joinpath(*relative)
                nuovo.parent.mkdir(parents=True, exist_ok=True)
                with archivio.open(elemento) as src, nuovo.open("xb") as out:
                    shutil.copyfileobj(src, out)
                copia = None
                if dest.exists():
                    copia = precedenti.joinpath(*relative)
                    copia.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(dest, copia)
                destinazioni[chiave] = (dest, nuovo, copia)

        voci = []
        for dest, nuovo, copia in destinazioni.values():
            if copia is not None:
                with copia.open("rb+") as file:
                    os.fsync(file.fileno())
            voci.append({"percorso": list(dest.relative_to(cartella).parts),
                         "precedente": recupero_aggiornamento.hash_file(copia) if copia is not None else None,
                         "nuovo": recupero_aggiornamento.hash_file(nuovo)})
        recupero_aggiornamento.scrivi_registro(staging, "applicazione", voci)
        conserva = True
        try:
            for dest, nuovo, _ in destinazioni.values():
                dest.parent.mkdir(parents=True, exist_ok=True)
                os.replace(nuovo, dest)
            recupero_aggiornamento.scrivi_registro(staging, "conclusa", voci)
        except OSError:
            try:
                recupero_aggiornamento.ripristina_sorgenti(cartella, staging, voci)
                recupero_aggiornamento.scrivi_registro(staging, "conclusa", voci)
            except OSError:
                logging.error("Ripristino aggiornamento incompleto; copie precedenti conservate.")
                raise RuntimeError("Ripristino incompleto dei file. Le copie precedenti sono nella cartella di aggiornamento.")
            conserva = False
            raise
        conserva = False
    finally:
        if not conserva:
            shutil.rmtree(staging, ignore_errors=True)


def installa(info, avanzamento=None, log=print):
    """Scarica e installa. Le beta richiedono un backup verificato prima di qualsiasi modifica."""
    if info.get("beta"):
        # Import locale: il backup usa moduli dell'app e non serve per aggiornamenti stabili.
        from . import backup
        log("Creo il backup obbligatorio prima della beta…")
        cartella_backup = backup.fai_pre_beta(VERSIONE, info["versione"], log=log)
        if not cartella_backup or not os.path.isfile(os.path.join(cartella_backup, "manifest-beta.json")):
            raise RuntimeError("Backup pre-beta non verificato: aggiornamento annullato.")
        info["backup_pre_beta"] = cartella_backup
        log(f"Backup pre-beta verificato: {cartella_backup}")
    if installato():
        if not info.get("installer"):
            raise RuntimeError("In questa versione manca l'installer: riprova più tardi.")
        digest = info.get("digest_installer")
        if not isinstance(digest, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
            raise RuntimeError(lingua.t("updates.installer_digest_missing"))
        if not _url_pacchetto_valido(info["installer"], info["versione"], True):
            raise RuntimeError(lingua.t("updates.invalid_package_origin"))
        log(f"Scarico CineFresh {info['versione']}…")
        dati = _scarica(info["installer"], avanzamento)
        if "sha256:" + hashlib.sha256(dati).hexdigest() != digest:
            raise RuntimeError(lingua.t("updates.installer_digest_mismatch"))
        with tempfile.NamedTemporaryFile(prefix="MyCinema_Setup_", suffix=".exe", delete=False) as f:
            percorso = f.name
            f.write(dati)
        return [percorso, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"]

    # versione da sorgente: sostituisco i file del programma
    if not _url_pacchetto_valido(info.get("codice"), info["versione"], False):
        raise RuntimeError(lingua.t("updates.invalid_package_origin"))
    log(f"Scarico il codice di CineFresh {info['versione']}…")
    dati = _scarica(info["codice"], avanzamento)
    cartella = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _aggiorna_sorgenti(dati, cartella)
    log("File aggiornati.")
    pyw = sys.executable.replace("python.exe", "pythonw.exe")
    return [pyw, os.path.join(cartella, "MyCinema.py")]


ATTESA_ARRESTO = (5_000, 24)   # se un lavoro non si ferma subito: ricontrollo ogni 5 s, per 2 minuti


def programma_avvio(root, comando, prepara_chiusura, programma_differito, avvisa=None, tentativi=ATTESA_ARRESTO):
    """Prepara la chiusura sul thread UI e pianifica l'installer senza il wrapper che blocca after.

    Se qualche lavoro non si è ancora fermato non avvio l'installer su file in uso, ma non lascio nemmeno
    MyCinema «a metà» (lavori già fermati e programma ancora aperto, come a dicembre 2026): ricontrollo
    ogni 5 secondi e appena è tutto fermo aggiorno. Dopo 2 minuti rinuncio e lo dico."""
    ogni_ms, volte = tentativi
    stato = {"n": 0}

    def prepara():
        risultato = prepara_chiusura()
        if risultato is not False:
            programma_differito(800, lambda: avvia_e_chiudi(comando))
            return
        stato["n"] += 1
        if stato["n"] <= volte:
            logging.info("aggiornamento: aspetto che i lavori in background si fermino (%d/%d)", stato["n"], volte)
            programma_differito(ogni_ms, prepara)
        else:
            logging.error("aggiornamento annullato: alcuni lavori non si sono fermati in 2 minuti")
            if avvisa:
                avvisa()
    root.after(0, prepara)


def avvia_e_chiudi(comando):
    """Avvia l'installer (o il programma aggiornato) e chiude questa copia di MyCinema."""
    subprocess.Popen(comando, close_fds=True)
    os._exit(0)
