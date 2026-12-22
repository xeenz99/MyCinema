"""Sincronizzazione di una cartella del PC verso una cartella del telefono Android (via cavo, ADB).

- Copia solo i file nuovi o di dimensione diversa.
- Ogni file viene copiato in un file temporaneo univoco e rinominato solo a copia finita:
  sul telefono compaiono solo file completi.
- Facoltativo: toglie dal telefono i file che non ci sono più sul PC (solo nella cartella sincronizzata).
"""

import collections
import hashlib
import re
import json
import os
import posixpath
import subprocess
import threading
import time
import uuid

from . import android, catalogo, percorsi_profili

CARTELLE_TELEFONO = ["/sdcard/Movies", "/sdcard/Download", "/sdcard/Music", "/sdcard/Documents", "/sdcard/DCIM"]
IGNORA = {"desktop.ini", "thumbs.db", ".ds_store", ".devicedesk_rinomina.json"}


def q(percorso):
    """Mette un percorso tra apici per la shell del telefono (anche con spazi e apostrofi)."""
    return "'" + percorso.replace("'", "'\\''") + "'"


# --------------------------------------------------------------------------- elenchi
IN_ARRIVO = (".part", ".dd_parziale", ".!qb", ".crdownload", ".tmp", ".partial", ".download")


def elenco_locale(cartella):
    """{percorso_relativo_con_/: (dimensione, percorso_completo)}"""
    out = {}
    for radice, dirs, nomi in os.walk(cartella):
        dirs[:] = [d for d in dirs if not d.casefold().startswith(".mycinema-quarantena-")]
        if any(p.casefold().startswith(".mycinema-quarantena-") for p in os.path.abspath(radice).replace("\\", "/").split("/")):
            dirs[:] = []
            continue
        for n in nomi:
            if n.lower() in IGNORA or n.lower().endswith(IN_ARRIVO):   # file ancora in scaricamento o in copia
                continue
            p = os.path.join(radice, n)
            rel = os.path.relpath(p, cartella).replace(os.sep, "/")
            try:
                out[rel] = (os.path.getsize(p), p)
            except OSError:
                pass
    return out


def elenco_remoto(seriale, cartella, stop=None):
    """{percorso_relativo: dimensione} dei file nella cartella del telefono."""
    android.shell(f"mkdir -p {q(cartella)}", seriale, stop=stop)
    out = android.shell(f"find {q(cartella)} -type f -exec stat -c '%s %n' {{}} +", seriale, timeout=120, stop=stop)
    remoti = {}
    prefisso = cartella.rstrip("/") + "/"
    for riga in out.splitlines():
        dim, _, percorso = riga.strip().partition(" ")
        if not dim.isdigit() or not percorso.startswith(prefisso):
            continue
        remoti[percorso[len(prefisso):]] = int(dim)
    return remoti


def piano(locali, remoti, specchio=False, copiati_prima=()):
    """Cosa copiare e cosa togliere. Restituisce (da_copiare[rel], da_togliere[rel], file_parziali[rel]).

    Si tolgono dal telefono SOLO i file che MyCinema stesso aveva copiato (copiati_prima):
    i file che c'erano già sul telefono non vengono mai toccati.
    """
    da_copiare = sorted(rel for rel, (dim, _) in locali.items() if remoti.get(rel) != dim)
    # Solo per informazione. L’estensione non prova che siano file nostri.
    parziali = sorted(rel for rel in remoti if rel.endswith(".part"))
    nostri = set(copiati_prima)
    da_togliere = sorted(rel for rel in remoti
                         if rel not in locali and rel in nostri and not rel.endswith(".part")) if specchio else []
    return da_copiare, da_togliere, parziali


def _file_registro(seriale, cartella_tel):
    nome = "".join(c if c.isalnum() else "_" for c in f"{seriale}{cartella_tel}")
    return percorsi_profili.percorso_personale(f"sync_{nome}.json")


def copiati_prima(seriale, cartella_tel):
    try:
        with open(_file_registro(seriale, cartella_tel), encoding="utf-8") as f:
            dati = json.load(f)
            return set(dati) if isinstance(dati, (list, dict)) else set()
    except Exception:
        return set()


def _impronte_registro(seriale, cartella_tel):
    try:
        with open(_file_registro(seriale, cartella_tel), encoding="utf-8") as f:
            dati = json.load(f)
        return {k: v for k, v in dati.items()
                if isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v)} if isinstance(dati, dict) else {}
    except (OSError, ValueError):
        return {}


def _sha_locale(percorso, stop):
    h = hashlib.sha256()
    with open(percorso, "rb") as f:
        while True:
            if stop.is_set():
                raise InterruptedError("Verifica interrotta")
            dati = f.read(1024 * 1024)
            if not dati:
                return h.hexdigest()
            h.update(dati)


def _sha_remota(seriale, percorso, stop):
    out = android.shell(f"sha256sum {q(percorso)}", seriale, timeout=1800, stop=stop)
    parti = out.split()
    return parti[0] if parti and re.fullmatch(r"[0-9a-f]{64}", parti[0]) else None


def _salva_copiati(seriale, cartella_tel, insieme):
    percorso = _file_registro(seriale, cartella_tel)
    os.makedirs(os.path.dirname(percorso), exist_ok=True)
    temporaneo = percorso + ".tmp"
    try:
        with open(temporaneo, "w", encoding="utf-8") as f:
            json.dump(insieme if isinstance(insieme, dict) else sorted(insieme), f, ensure_ascii=False, sort_keys=True)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporaneo, percorso)
    finally:
        try:
            if os.path.exists(temporaneo):
                os.remove(temporaneo)
        except OSError:
            pass


def cerca_altrove(seriale, nomi, escludi_cartella, radice="/sdcard", stop=None):
    """Cerca sul telefono (fuori dalla cartella sincronizzata) file con gli stessi nomi.

    Restituisce {nome_minuscolo: [(dimensione, percorso), ...]}. Il confronto ignora maiuscole/minuscole.
    """
    trovati = {}
    cercati = {n.lower() for n in nomi if n}
    if not cercati:
        return trovati
    escludi = escludi_cartella.rstrip("/") + "/"
    # un solo giro sul telefono (prima ne faceva uno ogni 40 nomi), solo per i tipi di file che ci interessano
    estensioni = sorted({posixpath.splitext(n)[1] for n in cercati if posixpath.splitext(n)[1]})
    if estensioni:
        condizioni = " -o ".join(f"-iname {q('*' + e)}" for e in estensioni)
        filtro = f"\\( {condizioni} \\)"
    else:
        filtro = ""
    cmd = (f"find {q(radice)} -path {q(radice + '/Android')} -prune -o -type f {filtro} "
           f"-exec stat -c '%s %n' {{}} + 2>/dev/null")
    for riga in android.shell(cmd, seriale, timeout=240, stop=stop).splitlines():
        dim, _, percorso = riga.strip().partition(" ")
        if not dim.isdigit() or percorso.startswith(escludi):
            continue
        nome = posixpath.basename(percorso).lower()
        if nome in cercati:
            trovati.setdefault(nome, []).append((int(dim), percorso))
    return trovati


def filtra_gia_presenti(da_copiare, locali, altrove):
    """Divide i file da copiare in: (da_copiare, gia_presenti[(rel, percorso)], diversi[(rel, percorso)])."""
    resta, presenti, diversi = [], [], []
    for rel in da_copiare:
        dim = locali[rel][0]
        copie = altrove.get(posixpath.basename(rel).lower(), [])
        uguale = next((p for d, p in copie if d == dim), None)
        if uguale:
            presenti.append((rel, uguale))
        else:
            resta.append(rel)
            if copie:
                diversi.append((rel, copie[0][1]))
    return resta, presenti, diversi


# --------------------------------------------------------------------------- copia
class _StopComposto:
    """Segnale di stop attivo quando si chiude la sincronizzazione o il monitor."""
    def __init__(self, *eventi):
        self.eventi = eventi

    def is_set(self):
        return any(e.is_set() for e in self.eventi)


def _dimensione_remota(seriale, percorso, stop=None):
    out = android.shell(f"stat -c %s {q(percorso)} 2>/dev/null", seriale, stop=stop).strip()
    return int(out) if out.isdigit() else 0


# Velocità massima della copia in questo momento (byte/s) o None = piena. La imposta il programma: mentre guardi
# qualcosa la copia continua piano, così non toglie banda al video.
limite_velocita = None
BLOCCO = 1024 * 1024


def _limite():
    try:
        return limite_velocita() if callable(limite_velocita) else None
    except Exception:
        return None


def _push_lento(seriale, locale, remoto, timeout, stop=None):
    """Come «adb push», ma con il ritmo deciso da _limite() (ricontrollato a ogni MB: se smetti di guardare
    riprende a piena velocità). Scrive con «exec-in cat», poi verifica la dimensione."""
    exe = android.percorso_adb()
    if not exe:
        raise android.ErroreAndroid("ADB non presente.")
    processo = subprocess.Popen([exe, "-s", seriale, "exec-in", f"cat > {q(remoto)}"], stdin=subprocess.PIPE,
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=android.NO_WINDOW)
    scadenza = time.monotonic() + timeout
    try:
        with open(locale, "rb") as f:
            while True:
                if stop is not None and stop.is_set():
                    raise InterruptedError("Copia interrotta.")
                if time.monotonic() > scadenza:
                    raise TimeoutError("copia troppo lenta")
                dati = f.read(BLOCCO)
                if not dati:
                    break
                inizio = time.monotonic()
                processo.stdin.write(dati)
                limite = _limite()
                if limite:
                    attesa = len(dati) / limite - (time.monotonic() - inizio)
                    while attesa > 0 and not (stop is not None and stop.is_set()):
                        time.sleep(min(attesa, 0.25))
                        attesa -= 0.25
        processo.stdin.close()
        errore = processo.stderr.read().decode("utf-8", "replace")
        if processo.wait(timeout=max(60, scadenza - time.monotonic())) != 0:
            raise RuntimeError(errore.strip()[-300:] or "copia non riuscita")
    except BaseException:
        try:
            processo.kill()
        except OSError:
            pass
        raise
    if _dimensione_remota(seriale, remoto, stop=stop) != os.path.getsize(locale):
        raise RuntimeError("copia incompleta")


def _push(seriale, locale, remoto, timeout, stop=None):
    exe = android.percorso_adb()
    if not exe:
        raise android.ErroreAndroid("ADB non presente.")
    cmd = [exe, "-s", seriale, "push", locale, remoto]
    r = android.esegui_comando(cmd, timeout=timeout, stop=stop)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[-300:] or "copia non riuscita")


def _guardia_impronta(percorso, attesa):
    if not isinstance(attesa, str) or not re.fullmatch(r"[0-9a-f]{64}", attesa):
        raise ValueError("Impronta non valida")
    p = q(percorso)
    return (f"[ -f {p} ] && [ ! -L {p} ] && "
            f'h=$(sha256sum {p}) && [ "${{h%% *}}" = {q(attesa)} ]')


def _rimuovi_confermato(seriale, percorso, stop, attesa):
    # ADB may return no remote exit status. Require explicit success and absence.
    p = q(percorso)
    esito = android.shell(f"{_guardia_impronta(percorso, attesa)} && rm -f {p} && [ ! -e {p} ] && [ ! -L {p} ] && echo rimosso",
                          seriale, timeout=1800, stop=stop)
    return esito.strip() == "rimosso"


def sincronizza(seriale, cartella_pc, cartella_tel, specchio=False, log=print, avanzamento=None, stop=None,
                controlla_altrove=True, ordina=False, titoli=True, ordina_pc=False, online=True, seriali_extra=None,
                prossimi=None, togli_visti=False, controlla_spazio=True):
    """Esegue la sincronizzazione. avanzamento(dict) riceve: file, n, tot_file, byte, tot_byte, velocita.
    ordina=True: serie TV e film vengono rinominati e messi in cartelle (Serie TV/Nome/Stagione 01/…) sul telefono."""
    stop = stop or threading.Event()
    cartella_tel = cartella_tel.rstrip("/")
    log("Confronto le cartelle…")
    if ordina and ordina_pc:
        from core import media
        mappa = media.mappa_sicura(cartella_pc, list(elenco_locale(cartella_pc)), titoli)
        if any(a != b for a, b in mappa.items()):
            log("Sistemo i nomi anche nella cartella del PC…")
            catalogo.riordina_pc(cartella_pc, mappa, log)
    if stop.is_set():
        raise InterruptedError("Sincronizzazione interrotta prima della scansione.")
    locali = elenco_locale(cartella_pc)
    if ordina:
        locali = catalogo.applica_a_locali(locali, titoli, cartella_pc, online)
    remoti = elenco_remoto(seriale, cartella_tel, stop=stop)
    if stop.is_set():
        raise InterruptedError("Sincronizzazione interrotta durante la scansione remota.")
    tel_id = android.id_stabile(seriale, stop=stop)  # uguale via cavo e via Wi-Fi
    impronte = _impronte_registro(tel_id, cartella_tel)
    nostri = set(impronte)
    def salva_registro():
        _salva_copiati(tel_id, cartella_tel, impronte)

    def rimuovi(rel):
        if not proprieta(rel):
            return False
        try:
            return _rimuovi_confermato(seriale, cartella_tel + "/" + rel, stop, impronte[rel])
        except (OSError, RuntimeError):
            return False

    def proprieta(rel):
        attesa = impronte.get(rel)
        if not attesa or stop.is_set():
            return False
        try:
            return _sha_remota(seriale, cartella_tel + '/' + rel, stop) == attesa
        except (OSError, RuntimeError):
            return False
    tutti_pc = list(locali)
    ordine = None
    if prossimi:   # sul telefono solo i prossimi episodi da vedere e i film non visti
        from core import telefono_scelta
        tenere, ordine = telefono_scelta.scegli(tutti_pc, prossimi)
        lasciati = len(locali) - len([r for r in locali if r in tenere])
        locali = {r: v for r, v in locali.items() if r in tenere}
        if lasciati:
            log(f"Sul telefono solo i prossimi {prossimi} episodi di ogni serie e i film non visti "
                f"({lasciati} file restano solo sul PC).")
    visti_via = []
    if togli_visti:   # già visti: via dal telefono (solo quelli copiati da MyCinema)
        from core import telefono_scelta
        visti_via = [r for r in telefono_scelta.da_togliere([r for r in remoti if r in nostri], tutti_pc)
                     if r in remoti and r in nostri and not r.endswith(IN_ARRIVO)]
    da_copiare, da_togliere, _ = piano(locali, remoti, specchio, nostri)
    da_togliere = [r for r in da_togliere if r not in visti_via]
    da_copiare = [r for r in da_copiare if r not in visti_via]
    collisioni = [r for r in da_copiare if r in remoti and r not in nostri]
    for rel in collisioni:
        log(f"  ! file non gestito da MyCinema, non sostituito: {rel}")
    da_copiare = [r for r in da_copiare if r not in collisioni]
    visti_tolti = 0
    for rel in visti_via if not stop.is_set() else []:   # prima di copiare: così si libera spazio
        if stop.is_set():
            break
        if not rimuovi(rel):
            log(f"  ! cancellazione non confermata: {rel}")
            continue
        visti_tolti += 1
        nostri.discard(rel)
        impronte.pop(rel, None)
        remoti.pop(rel, None)
        salva_registro()
        log(f"  – già visto, tolto dal telefono: {rel}")
    if visti_via:
        salva_registro()

    # Size alone cannot establish identity. Copy the actual source instead of
    # renaming a potentially unrelated remote file.

    if controlla_altrove and da_copiare:
        log("Controllo se questi file ci sono già da un'altra parte sul telefono…")
        altrove = cerca_altrove(seriale, [posixpath.basename(r) for r in da_copiare], cartella_tel, stop=stop)
        da_copiare, presenti, diversi = filtra_gia_presenti(da_copiare, locali, altrove)
        for rel, dove in presenti:
            log(f"  = già presente, non lo copio: {rel}  →  {dove}")
        for rel, dove in diversi:
            log(f"  ! {rel}: sul telefono c'è un file con lo stesso nome ma dimensione diversa "
                f"(forse incompleto): {dove}. Copio quello del PC.")

    non_ci_stanno = []
    if controlla_spazio and da_copiare:
        libero = spazio_libero(seriale, cartella_tel, stop=stop)
        serve = sum(locali[r][0] for r in da_copiare)
        if libero is not None and serve > libero - 1024**3:   # lascio sempre almeno 1 GB libero sul telefono
            pos = {r: i for i, r in enumerate(ordine or [])}
            per_priorita = sorted(da_copiare, key=lambda r: (pos.get(r, len(pos)), r))
            scelti, usato = [], 0
            for r in per_priorita:
                if usato + locali[r][0] <= libero - 1024**3:
                    scelti.append(r)
                    usato += locali[r][0]
                else:
                    non_ci_stanno.append(r)
            da_copiare = scelti
            log(f"Sul telefono ci sono {libero / 1024**3:.1f} GB liberi: copio prima i prossimi da vedere; "
                f"{len(non_ci_stanno)} file non ci stanno.")
            for r in non_ci_stanno[:10]:
                log(f"  ✗ non c'è spazio per: {r}")
    tot_byte = sum(locali[r][0] for r in da_copiare)
    if not da_copiare and not da_togliere:
        log("Tutto già sincronizzato ✓")
        return {"copiati": 0, "tolti": visti_tolti, "byte": 0, "non_ci_stanno": non_ci_stanno, "copiati_rel": []}

    log(f"Da copiare: {len(da_copiare)} file ({tot_byte / 1024**3:.2f} GB)"
        + (f" · da togliere: {len(da_togliere)}" if da_togliere else ""))
    fatti_byte, copiati, inizio = 0, 0, time.time()
    # stesso telefono collegato sia via cavo sia via Wi-Fi: due copie alla volta, una per strada
    strade = [seriale] + [s for s in (seriali_extra or []) if s and s != seriale]
    if len(strade) > 1:
        log(f"Uso insieme cavo e Wi-Fi: {len(strade)} copie alla volta.")
    coda = collections.deque(sorted(da_copiare, key=lambda r: -locali[r][0]))   # prima i più grandi
    blocco = threading.Lock()
    pubblicati = set()
    in_corso = {}            # rel -> (strada, percorso .part sul telefono)
    per_strada = {s: 0 for s in strade}
    tutti_finiti = threading.Event()
    stop_osservatore = threading.Event()
    stop_monitoraggio = _StopComposto(stop, stop_osservatore)

    def osserva():
        while not tutti_finiti.wait(3.0):   # ogni 3 secondi basta (ogni controllo è un comando al telefono)
            with blocco:
                attivi = list(in_corso.items())
                base = fatti_byte
            try:
                # Ogni trasferimento può usare una strada diversa (cavo o Wi-Fi).
                parz = sum(_dimensione_remota(strada, temp, stop=stop_monitoraggio)
                           for _, (strada, temp) in attivi)
            except InterruptedError:
                return
            if stop_monitoraggio.is_set():
                return
            tempo = max(time.time() - inizio, 0.1)
            if avanzamento and attivi:
                nomi = "  +  ".join(posixpath.basename(r) for r, _ in attivi)
                avanzamento({"file": nomi, "n": copiati + 1, "tot_file": len(da_copiare), "byte": base + parz,
                             "tot_byte": tot_byte, "velocita": (base + parz) / tempo, "strade": len(strade)})

    def lavora(strada, principale):
        nonlocal fatti_byte, copiati
        while not stop.is_set():
            with blocco:
                if not coda:
                    return
                # il cavo (più veloce) prende i file grandi, il Wi-Fi quelli piccoli
                rel = coda.popleft() if principale else coda.pop()
                finale = f"{cartella_tel}/{rel}"
                # Un altro programma potrebbe già usare nome.part. Solo questo
                # tentativo può rimuovere il proprio temporaneo in caso di errore.
                temp = posixpath.join(posixpath.dirname(finale), f".mycinema-{uuid.uuid4().hex}.part")
                in_corso[rel] = (strada, temp)
            dim, locale = locali[rel]
            try:
                android.shell(f"mkdir -p {q(posixpath.dirname(finale))}", strada, stop=stop)
                durata = max(900, dim // (1024 * 1024))
                if _limite():   # stai guardando qualcosa: copia piano
                    try:
                        _push_lento(strada, locale, temp, timeout=max(durata, 3 * dim // max(1, _limite())),
                                    stop=stop)
                    except (OSError, RuntimeError) as exc:
                        if stop.is_set():
                            raise
                        log(f"  copia lenta non riuscita ({exc}): uso la copia normale")
                        _push(strada, locale, temp, timeout=durata, stop=stop)
                else:
                    _push(strada, locale, temp, timeout=durata, stop=stop)
                if _dimensione_remota(strada, temp, stop=stop) != dim:
                    raise RuntimeError("Copia incompleta sul telefono")
                # adb può terminare senza restituire l'errore del comando remoto.
                impronta = _sha_locale(locale, stop)
                if _sha_remota(strada, temp, stop) != impronta:
                    raise RuntimeError("Impronta della copia non verificata")
                # Never overwrite a destination that appeared after the scan.
                # Existing managed paths retain the previous replacement behavior.
                comando = (f"{_guardia_impronta(finale, impronte[rel])} && mv -f {q(temp)} {q(finale)} && echo completato"
                           if rel in nostri and rel in remoti and proprieta(rel) else
                           f"[ ! -d {q(finale)} ] && [ ! -L {q(finale)} ] && mv -n {q(temp)} {q(finale)} && [ ! -e {q(temp)} ] && [ -f {q(finale)} ] && echo completato")
                esito = android.shell(comando, strada, timeout=1800, stop=stop)
                if esito.strip() != "completato":
                    raise RuntimeError("Il telefono non ha confermato il salvataggio")
                with blocco:
                    nostri.add(rel)
                    impronte[rel] = impronta
                    salva_registro()
                    pubblicati.add(rel)
                    copiati += 1
                    fatti_byte += dim
                    per_strada[strada] += dim
                log(f"  ✓ {rel}" + (f"  ({'Wi-Fi' if android.e_wifi(strada) else 'cavo'})" if len(strade) > 1 else ""))
            except Exception as exc:
                try:
                    # La pulizia del .part non deve essere bloccata dal segnale di stop.
                    android.shell(f"rm -f {q(temp)}", strada, timeout=30)
                except Exception:
                    pass
                if stop.is_set():
                    return
                log(f"  ✗ {rel}: {exc}")
                if not principale:   # il Wi-Fi si è perso: lascio fare al cavo
                    with blocco:
                        coda.append(rel)
                        in_corso.pop(rel, None)
                    return
            finally:
                with blocco:
                    in_corso.pop(rel, None)

    t_oss = threading.Thread(target=osserva, daemon=True)
    t_oss.start()
    lavoratori = [threading.Thread(target=lavora, args=(s, k == 0), daemon=True) for k, s in enumerate(strade)]
    for t in lavoratori:
        t.start()
    for t in lavoratori:
        t.join()
    if any(coda) and not stop.is_set():   # restati in coda (es. Wi-Fi caduto mentre il cavo aveva finito)
        lavora(seriale, True)
    # Interrompe anche l'eventuale comando ADB di monitoraggio ancora in corso e attende il thread.
    stop_osservatore.set()
    tutti_finiti.set()
    t_oss.join(timeout=2.5)
    if stop.is_set():
        log("Sincronizzazione interrotta: alla prossima riprende da qui.")
    durata = max(time.time() - inizio, 0.1)
    if fatti_byte:
        dettaglio = ""
        if len(strade) > 1:
            dettaglio = "  ·  " + ", ".join(f"{'Wi-Fi' if android.e_wifi(s) else 'cavo'} {b / 1024**3:.2f} GB"
                                            for s, b in per_strada.items())
        log(f"Velocità media: {fatti_byte / durata / 1024**2:.0f} MB/s{dettaglio}")
    if avanzamento:
        avanzamento({"file": "", "n": copiati, "tot_file": len(da_copiare), "byte": fatti_byte, "tot_byte": tot_byte,
                     "velocita": fatti_byte / durata})

    tolti = 0
    # Preserve old copies if any replacement was not successfully published.
    for rel in da_togliere if not stop.is_set() and copiati == len(da_copiare) and not non_ci_stanno and not collisioni else []:
        if stop.is_set():
            break
        if not rimuovi(rel):
            log(f"  ! cancellazione non confermata: {rel}")
            continue
        nostri.discard(rel)
        impronte.pop(rel, None)
        salva_registro()
        tolti += 1
        log(f"  – tolto dal telefono: {rel}")
    salva_registro()

    # avvisa Android (galleria, VLC…) che ci sono file nuovi
    android.shell(f"am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d {q('file://' + cartella_tel)}",
                  seriale, stop=stop)
    android.shell("content call --method scan_volume --uri content://media --arg external_primary", seriale, stop=stop)
    tolti += visti_tolti
    log(f"Sincronizzazione completata: {copiati} copiati, {tolti} tolti.")
    return {"copiati": copiati, "tolti": tolti, "byte": fatti_byte, "non_ci_stanno": non_ci_stanno,
            "copiati_rel": [r for r in da_copiare if r in pubblicati],
            "copiati_info": [(r, locali[r][1]) for r in da_copiare if r in pubblicati]}


def spazio_libero(seriale, cartella_tel, stop=None):
    """Byte liberi sul telefono dove copio (None se non si riesce a leggerlo)."""
    try:
        r = android.parse_df(android.shell(f"df -k {q(cartella_tel)}", seriale, stop=stop))
        return r[2] if r else None
    except Exception:
        return None


def altre_strade(seriale):
    """Seriali dello stesso telefono collegato anche in un altro modo (cavo e Wi-Fi insieme)."""
    try:
        id_tel = android.id_stabile(seriale)
        return [d["seriale"] for d in android.dispositivi() if d["stato"] == "device" and d["seriale"] != seriale
                and android.id_stabile(d["seriale"]) == id_tel]
    except Exception:
        return []


# --------------------------------------------------------------------------- cartelle del telefono
def sottocartelle(seriale, percorso, stop=None):
    """Nomi delle cartelle dentro «percorso» sul telefono (senza quelle nascoste)."""
    base = percorso.rstrip("/") + "/"   # la barra finale fa seguire il collegamento /sdcard
    out = android.shell(f"find {q(base)} -mindepth 1 -maxdepth 1 -type d 2>/dev/null", seriale, timeout=30, stop=stop)
    nomi = {posixpath.basename(r.strip().rstrip("/")) for r in out.splitlines() if r.strip()}
    return sorted((n for n in nomi if n and not n.startswith(".")), key=str.lower)


def crea_cartella(seriale, percorso, stop=None):
    android.shell(f"mkdir -p {q(percorso)}", seriale, stop=stop)


# --------------------------------------------------------------------------- impostazioni salvate
def _file_impostazioni():
    return percorsi_profili.percorso_personale("sincronizza.json")


def carica_impostazioni():
    try:
        with open(_file_impostazioni(), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"cartella_pc": "", "cartella_tel": "/sdcard/Movies/MyCinema", "specchio": False, "auto": False,
                "wifi": []}


def salva_impostazioni(dati):
    percorso = _file_impostazioni()
    os.makedirs(os.path.dirname(percorso), exist_ok=True)
    temporaneo = percorso + ".tmp"
    try:
        with open(temporaneo, "w", encoding="utf-8") as f:
            json.dump(dati, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporaneo, percorso)
    finally:
        try:
            if os.path.exists(temporaneo):
                os.remove(temporaneo)
        except OSError:
            pass


def firma_cartella(cartella):
    """Cambia quando nella cartella del PC si aggiunge, toglie o modifica un file."""
    import hashlib
    voci = sorted(f"{rel}|{d}" for rel, (d, _) in elenco_locale(cartella).items())
    return hashlib.md5("\n".join(voci).encode("utf-8")).hexdigest()   # uguale anche dopo un riavvio
