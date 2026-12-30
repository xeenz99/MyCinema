"""Backup di MyCinema su un altro disco.

Copia (pochi MB, una volta al giorno, tiene gli ultimi 7) impostazioni, visti, coda, raccolta, lista, sonno… e il suo database.
Non copia film, locandine, anteprime e file temporanei (si ricreano da soli).
I database si copiano con il metodo di SQLite che dà una copia coerente anche mentre il programma è aperto.
"""
import datetime as dt
import hashlib
import json
import logging
import os
import re
import shutil
import time
import sqlite3
import stat
import tempfile

from core import android, impostazioni, registri

TENERE = 7


class BackupParzialeError(RuntimeError):
    """Il backup ha copiato alcuni file, ma ne ha saltati altri: non è pubblicabile."""

SALTA_MYCINEMA = {"finestra", "cache", "locandine", "anteprime", "platform-tools", "migliora_lavoro", "migliora_anteprima", "realesrgan"}
SALTA_FILE = (".log", ".importato", ".tmp", "-wal", "-shm")


def destinazione_predefinita():
    """Di base sul disco dei film (un disco diverso da quello di Windows), in «Backup MyCinema»."""
    from core.ui_web_pagine import cartella_media
    media = cartella_media()
    if media:
        radice = os.path.splitdrive(os.path.abspath(media))[0] + os.sep
        return os.path.join(radice, "Backup MyCinema")
    return ""


def destinazione():
    return impostazioni.carica().get("backup_cartella") or destinazione_predefinita()


def _disco_fisico_windows(percorso):
    """Numero disco Windows, non lettera di unità; None se non dimostrabile."""
    import subprocess
    if os.name != "nt":
        return None
    unita = os.path.splitdrive(os.path.realpath(percorso))[0]
    if not re.fullmatch(r"[A-Za-z]:", unita):
        return None
    # Non assumere che un mount point su una sottocartella appartenga al disco della lettera.
    import ctypes
    volume = ctypes.create_unicode_buffer(32768)
    p = os.path.realpath(percorso)
    while not os.path.exists(p):
        padre = os.path.dirname(p)
        if padre == p:
            return None
        p = padre
    if not ctypes.windll.kernel32.GetVolumePathNameW(p, volume, len(volume)):
        return None
    if os.path.normcase(volume.value) != os.path.normcase(unita + "\\"):
        return None
    try:
        esito = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
             "(Get-Partition -DriveLetter '" + unita[0] + "' -ErrorAction Stop).DiskNumber"],
            capture_output=True, text=True, timeout=10, check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        valore = esito.stdout.strip()
        return int(valore) if re.fullmatch(r"\d+", valore) else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def indipendenza_fisica(origine, copia):
    """True/False per dischi identificati, None se non verificabile."""
    if not origine or not copia:
        return None
    a, b = _disco_fisico_windows(origine), _disco_fisico_windows(copia)
    return None if a is None or b is None else a != b


ATTESA_DB_S = 30   # quanto aspetto un database occupato da un altro programma prima di rinunciare


class _Ritmo:
    """Copia più piano quando limite() dà una velocità (byte/s): si ricontrolla a ogni blocco.

    Regola la nostra velocità invece della priorità di Windows, che lasciava il backup fermo per ore."""
    BLOCCO = 256 * 1024
    LAVORO_DB_S = 0.05

    def __init__(self, limite, stop=None):
        self.limite, self.stop, self._da = limite, stop, None

    def _attendi(self, secondi):
        while secondi > 0 and not (self.stop is not None and self.stop.is_set()):
            passo = min(0.25, secondi)
            time.sleep(passo)
            secondi -= passo

    def copia(self, da, a):
        with open(da, "rb") as sorgente, open(a, "wb") as dest:
            while True:
                inizio = time.monotonic()
                blocco = sorgente.read(self.BLOCCO)
                if not blocco:
                    break
                dest.write(blocco)
                massimo = self.limite()
                if massimo:
                    self._attendi(len(blocco) / massimo - (time.monotonic() - inizio))
                if self.stop is not None and self.stop.is_set():
                    raise InterruptedError("Backup interrotto durante la copia di un file.")
        shutil.copystat(da, a)

    def database(self):
        """Dentro VACUUM INTO non si contano i byte: si lavora metà del tempo."""
        ora = time.monotonic()
        if self._da is None:
            self._da = ora
        elif ora - self._da >= self.LAVORO_DB_S:
            if self.limite():
                self._attendi(min(0.5, ora - self._da))
            self._da = time.monotonic()


def _copia_db(da, a, attesa=ATTESA_DB_S, stop=None, ritmo=None):
    """Copia coerente di un database SQLite, anche se è aperto da un altro programma.

    Non usa Connection.backup(): se il database resta occupato (MyCinema che scrive mentre guardi, o un'altra
    connessione con una transazione aperta) quella riprova all'infinito senza mai restituire il controllo,
    e il backup restava «in corso» per ore (dicembre 2026, due volte). VACUUM INTO legge tutto in una sola
    transazione di lettura, rispetta l'attesa massima e se non ce la fa alza un errore: il backup fallisce
    pulito e riprova più tardi."""
    if os.path.exists(a):
        # Ripristino: la destinazione è il database vivo, magari aperto (su Windows non si può cancellare).
        # La sorgente qui è una copia di backup ferma, che nessuno usa: backup() non resta in attesa.
        sorgente = sqlite3.connect(f"file:{da}?mode=ro", uri=True, timeout=attesa)
        try:
            dest = sqlite3.connect(a, timeout=attesa)
            try:
                # La Backup API può riprovare all'infinito se è la destinazione a essere
                # bloccata da un'altra connessione. Eseguiamo copie a blocchi e interrompiamo
                # al primo SQLITE_BUSY/LOCKED: il timeout della connessione da solo non basta.
                def controlla_avanzamento(stato, restante, totale):
                    if stop is not None and stop.is_set():
                        raise InterruptedError("Ripristino interrotto durante la copia del database.")
                    if stato in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                        raise TimeoutError(
                            f"Database destinazione occupato, ripristino interrotto: {os.path.basename(a)}"
                        )

                sorgente.backup(dest, pages=256, progress=controlla_avanzamento, sleep=0.1)
            finally:
                dest.close()
        finally:
            sorgente.close()
        return
    sorgente = sqlite3.connect(f"file:{da}?mode=ro", uri=True, timeout=attesa)

    # Con il WAL chi legge non blocca chi scrive. Con un altro journal una lettura più lunga
    # terrebbe fermo chi scrive proprio mentre guardi: lì la copia resta veloce.
    if ritmo is not None and sorgente.execute("PRAGMA journal_mode").fetchone()[0].lower() != "wal":
        ritmo = None

    def interrompi_se_richiesto():
        if ritmo is not None:
            ritmo.database()
        return 1 if stop is not None and stop.is_set() else 0

    try:
        # Il timeout SQLite gestisce i lock; il progress handler permette invece
        # di rispettare stop/scadenza anche durante VACUUM INTO su DB molto grandi.
        if stop is not None or ritmo is not None:
            sorgente.set_progress_handler(interrompi_se_richiesto, 1000)
        sorgente.execute("VACUUM INTO ?", (a,))
    except sqlite3.OperationalError as exc:
        if os.path.exists(a):
            try:
                os.remove(a)
            except OSError:
                pass
        if stop is not None and stop.is_set():
            if isinstance(stop, _StopConScadenza) and stop.scaduto():
                raise TimeoutError("Backup interrotto: superata la scadenza prevista.") from exc
            raise InterruptedError("Backup interrotto durante la copia del database.") from exc
        raise RuntimeError(f"Database occupato, non riesco a copiarlo adesso: {os.path.basename(da)} ({exc})") from exc
    finally:
        sorgente.set_progress_handler(None, 0)
        sorgente.close()


def _copia_cartella(da, a, salta_cartelle=(), solo=None, errori=None, stop=None, copiato=None, ritmo=None):
    """Copia una cartella. Gli errori vengono raccolti per impedire backup falsamente completi."""
    errori = errori if errori is not None else []
    if not os.path.isdir(da):
        raise FileNotFoundError(f"Cartella sorgente non disponibile: {da}")

    def dettaglio_errore(exc, percorso):
        relativo = os.path.relpath(percorso, da)
        dettaglio = getattr(exc, "strerror", None) or str(exc)
        # I messaggi di sistema possono includere percorsi assoluti del PC.
        for assoluto in (os.path.abspath(da), da, os.path.abspath(a), a):
            if assoluto:
                dettaglio = dettaglio.replace(assoluto, "<percorso>")
        return relativo, dettaglio

    def segnala_errore(exc):
        percorso = getattr(exc, "filename", None) or da
        try:
            relativo, dettaglio = dettaglio_errore(exc, percorso)
        except (ValueError, OSError):
            relativo, dettaglio = os.path.basename(percorso), getattr(exc, "strerror", None) or type(exc).__name__
        errore = f"{relativo}: {dettaglio}"
        errori.append(errore)
        logging.warning("backup: impossibile leggere %s (%s)", relativo, dettaglio)

    n = 0
    for radice, dirs, nomi in os.walk(da, onerror=segnala_errore):
        if stop is not None and stop.is_set():
            return n
        dirs[:] = [d for d in dirs if d not in salta_cartelle and not (radice == da and solo and d not in solo)]
        for nome in nomi:
            if stop is not None and stop.is_set():
                return n
            if nome.lower().endswith(SALTA_FILE):
                continue
            if radice == da and solo and nome not in solo and not any(nome.endswith(x) for x in (".json", ".db")):
                continue
            src = os.path.join(radice, nome)
            dst = os.path.join(a, os.path.relpath(src, da))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            try:
                if nome.lower().endswith(".db"):
                    _copia_db(src, dst, stop=stop, ritmo=ritmo)
                elif ritmo is not None:
                    ritmo.copia(src, dst)
                else:
                    shutil.copy2(src, dst)
                n += 1
                if copiato is not None:
                    copiato(src)
            except Exception as exc:
                relativo, dettaglio = dettaglio_errore(exc, src)
                errore = f"{relativo}: {dettaglio}"
                errori.append(errore)
                logging.warning("backup: non copiato %s (%s)", relativo, dettaglio)
    return n


_un_disco = None   # (esito, quando): riconoscere i dischi può richiedere secondi


def un_solo_disco():
    """True se il PC ha un solo disco interno, False se ne ha altri, None se non si riesce a saperlo."""
    global _un_disco
    if os.name != "nt":
        return None
    if _un_disco is None or time.monotonic() - _un_disco[1] > 3600:
        import ctypes
        k = ctypes.windll.kernel32
        lettere = [chr(65 + i) for i in range(26) if k.GetLogicalDrives() >> i & 1 and k.GetDriveTypeW(f"{chr(65 + i)}:\\") == 3]
        dischi = {_disco_fisico_windows(f"{x}:\\") for x in lettere}
        _un_disco = (None if not dischi or None in dischi else len(dischi) == 1, time.monotonic())
    return _un_disco[0]


def ostacolo_pulizia():
    """Perché la pulizia automatica non può cancellare, "" se può. Con più dischi serve il backup su un altro; con uno solo basta
    un backup recente: chiedere un disco che non c'è vorrebbe dire non pulire mai, senza che nessuno sappia perché."""
    if indipendenza_fisica(android.cartella_dati(), destinazione()) is True:
        return ""
    if un_solo_disco() is not True:
        return "disco"
    try:
        fatto = dt.datetime.strptime(str(impostazioni.carica().get("backup_ultimo") or "")[:10], "%Y-%m-%d")
    except ValueError:
        return "backup"
    return "" if dt.datetime.now() - fatto < dt.timedelta(days=4) else "backup"


def _valida_volume_backup_beta(base, dati):
    """Le copie pre-beta devono stare su un volume diverso dai dati attivi, se il PC ha un altro disco."""
    volume_backup = os.path.splitdrive(os.path.abspath(base))[0].casefold()
    volume_dati = os.path.splitdrive(os.path.abspath(dati))[0].casefold()
    if volume_backup and volume_backup == volume_dati and un_solo_disco() is True:
        logging.warning("backup pre-beta sullo stesso disco: il PC ne ha uno solo")
        return
    if not volume_backup or not volume_dati or volume_backup == volume_dati:
        raise RuntimeError("Per una beta scegli un disco diverso da quello dei dati di CineFresh.")


def _errore_lettura(exc):
    raise exc


def _verifica_json_backup(cartella):
    """Controlla che i file JSON copiati siano leggibili prima di autorizzare la beta."""
    for radice, _, nomi in os.walk(cartella, onerror=_errore_lettura):
        for nome in nomi:
            if nome.lower().endswith(".json"):
                percorso = os.path.join(radice, nome)
                try:
                    with open(percorso, encoding="utf-8-sig") as f:
                        valore = json.load(f)
                    if nome in ("riprese.json", "visti.json", "pulizia_visti.json", "impostazioni.json", "visioni.json") and not isinstance(valore, dict):
                        raise ValueError("Registro personale non valido")
                    if nome == "riprese.json" and (not isinstance(valore.get("voci", {}), dict) or
                            any(not isinstance(v, dict) or not isinstance(v.get("quando"), (int, float))
                                for v in valore.get("voci", {}).values())):
                        raise ValueError("Registro riprese non valido")
                    if nome == "riprese.json":
                        from core import riprese
                        riprese._reset_serie(valore)
                    if nome == "visioni.json" and not isinstance(valore.get("sessioni", []), list):
                        raise ValueError("Registro visioni non valido")
                    if nome == "pulizia_visti.json" and not isinstance(valore.get("tieni", []), list):
                        raise ValueError("Elenco dei file da conservare non valido")
                    if nome == "da_vedere.json" and not isinstance(valore, list):
                        raise ValueError("Lista non valida")
                    if nome == "visti.json":
                        from core import visti
                        visti._valida_struttura_storico(valore)
                except Exception as exc:
                    raise RuntimeError(f"Archivio JSON non verificabile ({percorso}): {exc}") from exc


def _verifica_sqlite_backup(cartella):
    """Controlla ogni database SQLite incluso."""
    for radice, _, nomi in os.walk(cartella, followlinks=False, onerror=_errore_lettura):
        for nome in nomi:
            if nome.lower().endswith(".db"):
                percorso = os.path.join(radice, nome)
                conn = sqlite3.connect(f"file:{percorso}?mode=ro", uri=True, timeout=15)
                try:
                    esito = [r[0] for r in conn.execute("PRAGMA integrity_check").fetchall()]
                    if esito != ["ok"]:
                        raise RuntimeError(f"Database SQLite non integro nel backup ({percorso}): {esito[:3]}")
                finally:
                    conn.close()


def _stima_dimensione_backup(dati):
    """Stima i byte che saranno copiati, rispettando le esclusioni del backup."""
    totale = 0

    def somma(cartella, salta_cartelle=()):
        nonlocal totale
        if not os.path.isdir(cartella):
            return
        for radice, dirs, nomi in os.walk(cartella, followlinks=False, onerror=_errore_lettura):
            dirs[:] = [d for d in dirs if d not in salta_cartelle]
            for nome in nomi:
                if nome.lower().endswith(SALTA_FILE):
                    continue
                percorso = os.path.join(radice, nome)
                try:
                    if not os.path.islink(percorso) and os.path.isfile(percorso):
                        totale += os.path.getsize(percorso)
                except OSError as exc:
                    raise RuntimeError(f"Non riesco a stimare lo spazio necessario per {percorso}: {exc}") from exc

    somma(dati, SALTA_MYCINEMA)
    return totale


def _collegamento_non_sicuro(percorso):
    # Windows junctions and reparse points are not necessarily symlinks.
    try:
        info = os.lstat(percorso)
    except FileNotFoundError:
        return False
    return (stat.S_ISLNK(info.st_mode)
            or bool(getattr(info, "st_file_attributes", 0)
                    & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)))


def _verifica_albero_sicuro(cartella, *, escludi=()):
    if _collegamento_non_sicuro(cartella):
        raise RuntimeError("Cartella di ripristino non sicura: collegamento")
    def errore(exc):
        raise exc
    for radice, dirs, nomi in os.walk(cartella, followlinks=False, onerror=errore):
        if radice == cartella:
            dirs[:] = [d for d in dirs if d not in escludi]
        for nome in dirs + nomi:
            percorso = os.path.join(radice, nome)
            if _collegamento_non_sicuro(percorso):
                raise RuntimeError("Elemento di ripristino non sicuro: collegamento")
            if nome in nomi and not os.path.isfile(percorso):
                raise RuntimeError("Elemento di ripristino non regolare")


def _verifica_manifest_ripristino(cart_backup):
    # Named pre-beta backups must never silently downgrade to ordinary copies.
    manifest = os.path.join(cart_backup, "manifest-beta.json")
    if _collegamento_non_sicuro(manifest):
        raise RuntimeError("Manifest del backup beta non sicuro")
    if not os.path.lexists(manifest):
        if os.path.basename(cart_backup).startswith("Beta pre-release "):
            raise RuntimeError("Manifest del backup beta mancante")
        return
    try:
        with open(manifest, encoding="utf-8-sig") as f:
            metadati = json.load(f)
    except (OSError, ValueError, UnicodeError) as exc:
        raise RuntimeError("Manifest del backup beta non leggibile") from exc
    if not isinstance(metadati, dict) or metadati.get("tipo") != "backup-pre-beta":
        raise RuntimeError("Manifest del backup beta non valido")
    if metadati.get("verifica_hash") != "sha256":
        raise RuntimeError("Backup pre-beta privo di verifica SHA-256: ripristino bloccato.")
    _verifica_hash_backup(cart_backup, metadati.get("file"))


def _inventario_hash_backup(cartella, stop=None):
    """Calcola dimensione e SHA-256 di ogni file del backup prima della pubblicazione."""
    _verifica_albero_sicuro(cartella)
    elementi = []
    for radice, dirs, nomi in os.walk(cartella, followlinks=False, onerror=_errore_lettura):
        dirs.sort()
        nomi.sort()
        for nome in nomi:
            if nome == "manifest-beta.json":
                continue
            if stop is not None and stop.is_set():
                raise InterruptedError("Verifica hash del backup interrotta")
            percorso = os.path.join(radice, nome)
            if os.path.islink(percorso) or not os.path.isfile(percorso):
                raise RuntimeError(f"Elemento non regolare nel backup: {percorso}")
            digest = hashlib.sha256()
            dimensione = 0
            with open(percorso, "rb") as sorgente:
                while True:
                    blocco = sorgente.read(1024 * 1024)
                    if not blocco:
                        break
                    digest.update(blocco)
                    dimensione += len(blocco)
            elementi.append({"percorso": os.path.relpath(percorso, cartella).replace(os.sep, "/"),
                             "dimensione": dimensione, "sha256": digest.hexdigest()})
    return elementi


def _verifica_hash_backup(cartella, elementi, stop=None):
    """Ricalcola gli hash e rifiuta file mancanti, aggiunti o alterati."""
    if not isinstance(elementi, list) or not elementi:
        raise RuntimeError("Manifest backup privo dell'inventario dei file.")
    attesi = {x.get("percorso"): x for x in elementi if isinstance(x, dict)}
    if len(attesi) != len(elementi):
        raise RuntimeError("Inventario hash del backup non valido.")
    trovati = _inventario_hash_backup(cartella, stop=stop)
    reali = {x["percorso"]: x for x in trovati}
    if set(attesi) != set(reali):
        raise RuntimeError("I file presenti nel backup non corrispondono al manifest.")
    for percorso, atteso in attesi.items():
        reale = reali[percorso]
        if atteso.get("dimensione") != reale["dimensione"] or atteso.get("sha256") != reale["sha256"]:
            raise RuntimeError(f"Verifica hash fallita per il file {percorso}.")
    return sum(x["dimensione"] for x in trovati)


SCADENZA_AUTO = 30 * 60   # il backup automatico (pochi MB) non deve mai restare «in corso» per ore


class _StopConScadenza:
    """Come un threading.Event di stop, ma risulta «fermato» anche passata la scadenza."""

    def __init__(self, stop, secondi):
        self.stop, self.fine = stop, time.monotonic() + secondi

    def scaduto(self):
        return time.monotonic() > self.fine

    def is_set(self):
        return (self.stop is not None and self.stop.is_set()) or self.scaduto()


class _Avanzamento:
    """Avanzamento del backup in byte copiati (la stima esclude le stesse cartelle del backup)."""

    def __init__(self, avvisa, totale):
        self.avvisa, self.totale, self.fatti, self.ultimo = avvisa, max(1, totale), 0, -1.0

    def file(self, percorso):
        try:
            self.fatti += os.path.getsize(percorso)
        except OSError:
            pass
        frazione = min(0.99, self.fatti / self.totale)
        if frazione - self.ultimo >= 0.01 or frazione >= 0.99:   # al massimo ~100 aggiornamenti
            self.ultimo = frazione
            self.avvisa(frazione, f"{_mb(self.fatti)} di {_mb(self.totale)}")


def _mb(byte):
    return f"{byte / 1048576:.0f} MB" if byte >= 10 * 1048576 else f"{byte / 1048576:.1f} MB"


def _fai(log=print, stop=None, *, prefisso=None, metadati=None, richiedi_volume_diverso=False, scadenza=None,
         avanzamento=None, per_pubblicazione=False, limite=None):
    """Fa un backup adesso. Le copie pre-beta sono verificate e fuori rotazione.
    scadenza: secondi oltre i quali il backup si interrompe da solo (i backup precedenti restano intatti).
    avanzamento: funzione (frazione 0–1, testo) chiamata mentre copia, per la barra in «Cosa sta facendo».
    limite: funzione che dà la velocità massima in byte/s adesso (None = piena)."""
    iniziato = time.perf_counter()
    if scadenza:
        stop = _StopConScadenza(stop, scadenza)
    ritmo = _Ritmo(limite, stop) if limite is not None else None
    base = destinazione()
    if not base:
        raise RuntimeError("scegli prima dove salvare il backup")
    if richiedi_volume_diverso:
        _valida_volume_backup_beta(base, android.cartella_dati())
    if not base:
        raise RuntimeError("scegli prima dove salvare il backup")
    if stop is not None and stop.is_set():
        raise InterruptedError("Backup interrotto perché CineFresh si sta chiudendo")
    dati_myc = android.cartella_dati()
    stima_byte = None
    if metadati:
        os.makedirs(base, exist_ok=True)
        stima_byte = _stima_dimensione_backup(dati_myc)
        spazio_richiesto = int(stima_byte * 1.15) + 64 * 1024 * 1024
        try:
            spazio_libero = shutil.disk_usage(base).free
        except OSError as exc:
            raise RuntimeError(f"Non riesco a verificare lo spazio libero sul disco di backup: {exc}") from exc
        if spazio_libero < spazio_richiesto:
            raise RuntimeError(
                f"Spazio insufficiente per il backup pre-beta: disponibili {spazio_libero} byte, "
                f"necessari circa {spazio_richiesto} byte."
            )
        log(f"Spazio verificato: {spazio_libero} byte liberi; stima backup {stima_byte} byte.")
    if os.path.splitdrive(os.path.abspath(base))[0].lower() == \
            os.path.splitdrive(os.path.abspath(dati_myc))[0].lower():
        log("Attenzione: il backup è sullo stesso disco dei dati (se si rompe il disco, si perdono entrambi)")
    # I secondi evitano collisioni se un backup manuale segue quello automatico nello stesso minuto.
    timestamp = dt.datetime.now().strftime("%Y-%m-%d %H.%M.%S")
    nome = f"{prefisso} {timestamp}" if prefisso else timestamp
    cart = os.path.join(base, nome)
    if os.path.exists(cart):   # un altro backup nello stesso secondo
        cart = f"{cart} ({os.getpid()})"
    tmp = f"{cart} (in corso {os.getpid()})"   # mai condivisa con un altro backup in corso
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp, exist_ok=True)
    errori = []
    try:

        def verifica_stop():
            if stop is not None and stop.is_set():
                shutil.rmtree(tmp, ignore_errors=True)
                if isinstance(stop, _StopConScadenza) and stop.scaduto():
                    raise TimeoutError(f"Backup interrotto: dopo {int(scadenza // 60)} minuti non era ancora finito "
                                       "(riprovo più tardi; i backup precedenti sono intatti)")
                raise InterruptedError("Backup interrotto perché CineFresh si sta chiudendo")

        av = None
        if avanzamento is not None:
            try:
                av = _Avanzamento(avanzamento, stima_byte or _stima_dimensione_backup(dati_myc))
                avanzamento(0.0, "Preparo la copia")
            except Exception:
                av = None   # senza stima niente barra, il backup va avanti lo stesso
        copiato = av.file if av else None
        n = _copia_cartella(dati_myc, os.path.join(tmp, "MyCinema"),
                            SALTA_MYCINEMA, errori=errori, stop=stop, copiato=copiato, ritmo=ritmo)
        verifica_stop()
        log(f"Backup di CineFresh: {n} file")

        # Non pubblicare e non registrare come riuscita una copia che ha saltato anche un solo file.
        # I backup precedenti restano intatti; la cartella temporanea viene eliminata.
        if errori:
            shutil.rmtree(tmp, ignore_errors=True)
            primo = errori[0]
            messaggio = f"Backup interrotto: {len(errori)} errore/i di copia. Primo problema: {primo}"
            if n > 0:
                raise BackupParzialeError(messaggio)
            raise RuntimeError(messaggio)

        verifica_stop()
        with open(os.path.join(tmp, "LEGGIMI.txt"), "w", encoding="utf-8") as f:
            f.write("Backup di CineFresh del " + nome + ".\n\n"
                    "CineFresh: si ripristina da CineFresh › Impostazioni › Backup › Ripristina.\n")
        if metadati:
            try:
                with open(os.path.join(tmp, "manifest-beta.json"), "w", encoding="utf-8") as f:
                    json.dump(metadati, f, ensure_ascii=False, indent=2)
                _verifica_cartella_ripristino(os.path.join(tmp, "MyCinema"))
                _verifica_json_backup(tmp)
                _verifica_sqlite_backup(tmp)
                inventario = _inventario_hash_backup(tmp, stop=stop)
                byte_copiati = sum(x["dimensione"] for x in inventario)
                metadati.update({"verifica_hash": "sha256", "file_verificati": len(inventario),
                                 "byte_verificati": byte_copiati, "stima_byte_iniziale": stima_byte,
                                 "file": inventario})
                with open(os.path.join(tmp, "manifest-beta.json"), "w", encoding="utf-8") as f:
                    json.dump(metadati, f, ensure_ascii=False, indent=2)
                _verifica_hash_backup(tmp, inventario, stop=stop)
            except Exception:
                shutil.rmtree(tmp, ignore_errors=True)
                raise
        verifica_stop()
        os.replace(tmp, cart)
        if per_pubblicazione:
            # La copia esterna al programma non deve modificare le preferenze
            # dell'utente né avviare la rotazione dei backup ordinari.
            return cart
        # tengo solo gli ultimi
        # La rotazione riguarda solo i backup ordinari: le copie di sicurezza
        # create prima di un ripristino non devono mai essere eliminate qui.
        vecchi = sorted(
            d for d in os.listdir(base)
            if not d.startswith(("Sicurezza ripristino ", "Beta pre-release "))
            and os.path.isdir(os.path.join(base, d, "MyCinema"))
            and "(in corso" not in d
        )
        for d in vecchi[:-TENERE]:
            shutil.rmtree(os.path.join(base, d), ignore_errors=True)
        impostazioni.imposta("backup_ultimo", nome)
        logging.info("backup: completato (tipo=%s, nome=%s, file=%d, durata=%.1f s)",
                     "pre-beta" if metadati else "ordinario", os.path.basename(cart), n,
                     time.perf_counter() - iniziato)
        return cart
    except BaseException:
        # Pulizia idempotente: se os.replace è già riuscito, tmp non esiste più.
        # Un errore in qualunque fase non deve lasciare una cartella parziale.
        shutil.rmtree(tmp, ignore_errors=True)
        raise



def _registra_esito(esito, errore=""):
    """Conserva l'esito dell'ultimo tentativo senza alterare l'esito del backup."""
    valori = {
        "backup_ultimo_tentativo": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "backup_ultimo_esito": esito,
        "backup_ultimo_errore": str(errore)[:1200],
    }
    for chiave, valore in valori.items():
        try:
            impostazioni.imposta(chiave, valore)
        except Exception as exc:
            logging.error("backup: impossibile salvare lo stato %s (%s)", chiave, type(exc).__name__)


def fai(log=print, stop=None, *, prefisso=None, metadati=None, richiedi_volume_diverso=False, scadenza=None,
        avanzamento=None, limite=None):
    """Esegue il backup e conserva l'esito dell'ultimo tentativo."""
    iniziato = time.perf_counter()
    logging.info("backup: avvio (tipo=%s)", "pre-beta" if metadati else "ordinario")
    # Un arresto già richiesto prima dell'avvio non è un tentativo di backup:
    # non scrivere impostazioni né inizializzare le cartelle dati.
    is_set = getattr(stop, "is_set", None)
    if callable(is_set) and is_set():
        return _fai(log=log, stop=stop, prefisso=prefisso, metadati=metadati,
                    richiedi_volume_diverso=richiedi_volume_diverso, scadenza=scadenza,
                    avanzamento=avanzamento, limite=limite)
    try:
        cart = _fai(log=log, stop=stop, prefisso=prefisso, metadati=metadati,
                    richiedi_volume_diverso=richiedi_volume_diverso, scadenza=scadenza,
                    avanzamento=avanzamento, limite=limite)
    except InterruptedError as exc:
        logging.info("backup: interrotto dopo %.1f s", time.perf_counter() - iniziato)
        _registra_esito("interrotto", str(exc))
        raise
    except BackupParzialeError as exc:
        logging.warning("backup: parziale dopo %.1f s (%s)", time.perf_counter() - iniziato, type(exc).__name__)
        _registra_esito("parziale", f"{type(exc).__name__}: {exc}")
        raise
    except Exception as exc:
        logging.error("backup: fallito dopo %.1f s (%s)", time.perf_counter() - iniziato, type(exc).__name__)
        _registra_esito("fallito", f"{type(exc).__name__}: {exc}")
        raise
    _registra_esito("riuscito")
    return cart


def fai_pre_beta(versione_corrente, versione_nuova, log=print, stop=None, *, per_pubblicazione=False):
    """Crea e verifica un backup completo su un altro volume, conservato fuori rotazione."""
    for versione in (versione_corrente, versione_nuova):
        if not versione or not re.fullmatch(r"[A-Za-z0-9._-]+", str(versione)):
            raise ValueError("Versione beta non valida")
    metadati = {
        "tipo": "backup-pre-beta",
        "schema": 1,
        "versione_corrente": str(versione_corrente),
        "versione_destinazione": str(versione_nuova),
        "creato": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    opzioni = dict(prefisso=f"Beta pre-release {versione_nuova}", metadati=metadati,
                   richiedi_volume_diverso=True)
    if per_pubblicazione:
        return _fai(log, stop, **opzioni, per_pubblicazione=True, scadenza=900)
    return fai(log, stop, **opzioni)


def elenco():
    base = destinazione()
    if not base or not os.path.isdir(base):
        return []
    def data(nome):
        stampa = re.search(r"\d{4}-\d{2}-\d{2} \d{2}\.\d{2}\.\d{2}", nome)
        if stampa:
            return stampa.group()
        return dt.datetime.fromtimestamp(os.path.getmtime(os.path.join(base, nome))).strftime("%Y-%m-%d %H.%M.%S")

    completi = []
    for nome in os.listdir(base):
        if nome.startswith("Sicurezza ripristino ") or "(in corso" in nome:
            continue
        cartella = os.path.join(base, nome, "MyCinema")
        if not os.path.isdir(cartella):
            continue
        if not any(not f.lower().endswith(SALTA_FILE)
                   for _, _, files in os.walk(cartella, followlinks=False) for f in files):
            continue
        completi.append(nome)
    return sorted(completi, key=lambda nome: (data(nome), nome), reverse=True)


def _verifica_cartella_ripristino(cartella):
    """Rifiuta backup vuoti, collegamenti simbolici e database SQLite non integri."""
    if not os.path.isdir(cartella):
        raise RuntimeError("cartella CineFresh del backup mancante")
    _verifica_albero_sicuro(cartella)
    file_trovati = 0
    for radice, dirs, nomi in os.walk(cartella, followlinks=False, onerror=_errore_lettura):
        for nome in list(dirs):
            percorso = os.path.join(radice, nome)
            if os.path.islink(percorso):
                raise RuntimeError(f"Il backup contiene un collegamento non consentito: {percorso}")
        for nome in nomi:
            percorso = os.path.join(radice, nome)
            if os.path.islink(percorso):
                raise RuntimeError(f"Il backup contiene un collegamento non consentito: {percorso}")
            if nome.lower().endswith(SALTA_FILE):
                continue
            file_trovati += 1
            if nome.lower().endswith(".db"):
                conn = sqlite3.connect(f"file:{percorso}?mode=ro", uri=True, timeout=15)
                try:
                    esito = [r[0] for r in conn.execute("PRAGMA integrity_check").fetchall()]
                    if esito != ["ok"]:
                        raise RuntimeError(f"Database non integro nel backup ({percorso}): {esito[:3]}")
                finally:
                    conn.close()
    if not file_trovati:
        raise RuntimeError("Il backup non contiene file ripristinabili")
    return file_trovati


def _copia_per_ripristino(sorgente, destinazione_cartella):
    """Copia in modo verificabile, usando la Backup API per ogni database SQLite."""
    errori = []
    _copia_cartella(sorgente, destinazione_cartella, errori=errori)
    if errori:
        raise RuntimeError(f"Copia non riuscita: {errori[0]}")


def _sincronizza_ripristino(sorgente, attiva):
    """Applica una cartella preparata e rimuove i file obsoleti, preservando cache escluse e log."""
    _verifica_albero_sicuro(sorgente, escludi=SALTA_MYCINEMA)
    if os.path.lexists(attiva):
        _verifica_albero_sicuro(attiva, escludi=SALTA_MYCINEMA)
    presenti = set()
    for radice, dirs, nomi in os.walk(sorgente, followlinks=False, onerror=_errore_lettura):
        for nome in list(dirs):
            percorso = os.path.join(radice, nome)
            if os.path.islink(percorso):
                raise RuntimeError(f"Collegamento non consentito: {percorso}")
            if radice == sorgente and nome in SALTA_MYCINEMA:
                dirs.remove(nome)
        for nome in nomi:
            src = os.path.join(radice, nome)
            if os.path.islink(src):
                raise RuntimeError(f"Collegamento non consentito: {src}")
            if nome.lower().endswith(SALTA_FILE):
                continue
            relativo = os.path.relpath(src, sorgente)
            presenti.add(os.path.normcase(relativo))
            dst = os.path.join(attiva, relativo)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if nome.lower().endswith(".db"):
                # I sidecar appartengono alla vecchia versione del DB: non devono
                # essere riutilizzati quando SQLite apre il database ripristinato.
                for suffisso in ("-wal", "-shm"):
                    sidecar = dst + suffisso
                    if os.path.exists(sidecar):
                        os.remove(sidecar)
                _copia_db(src, dst)
            else:
                shutil.copy2(src, dst)

    # Elimina solo file ordinari non più presenti nel backup; non tocca log, WAL,
    # file temporanei o cartelle volutamente escluse dai backup.
    for radice, dirs, nomi in os.walk(attiva, topdown=True, followlinks=False, onerror=_errore_lettura):
        if radice == attiva:
            dirs[:] = [d for d in dirs if d not in SALTA_MYCINEMA]
        for nome in nomi:
            if nome.lower().endswith(SALTA_FILE):
                continue
            percorso = os.path.join(radice, nome)
            relativo = os.path.normcase(os.path.relpath(percorso, attiva))
            if relativo not in presenti:
                os.remove(percorso)



def _percorsi_sovrapposti(primo, secondo):
    """Verifica se due cartelle si contengono; dischi Windows diversi non si sovrappongono."""
    try:
        comune = os.path.commonpath([primo, secondo])
    except ValueError:
        # Su Windows commonpath solleva ValueError quando i percorsi sono su unità diverse.
        return False
    if comune is None:
        return False
    comune = os.path.normcase(comune)
    return comune in (os.path.normcase(primo), os.path.normcase(secondo))


def ripristina_mycinema(nome):
    """Ripristino verificato e reversibile; crea una copia di sicurezza prima di toccare i dati."""
    iniziato = time.perf_counter()
    logging.info("ripristino CineFresh: avvio")
    base_configurata = destinazione()
    if not base_configurata:
        raise RuntimeError("cartella dei backup non configurata")
    base = os.path.abspath(base_configurata)
    if not nome or nome in (".", "..") or os.path.basename(nome) != nome:
        raise RuntimeError("nome del backup non valido")
    cart_backup = os.path.abspath(os.path.join(base, nome))
    if os.path.commonpath([base, cart_backup]) != base:
        raise RuntimeError("percorso del backup non valido")
    if _collegamento_non_sicuro(cart_backup):
        raise RuntimeError("Cartella del backup non sicura")
    da = os.path.join(cart_backup, "MyCinema")
    file_ripristinati = _verifica_cartella_ripristino(da)
    _verifica_manifest_ripristino(cart_backup)

    attiva = os.path.abspath(android.cartella_dati())
    # La destinazione dei backup non deve sovrapporsi ai dati attivi: altrimenti
    # la pulizia dei file obsoleti potrebbe coinvolgere anche il backup scelto.
    if _percorsi_sovrapposti(base, attiva):
        raise RuntimeError("La cartella dei backup non può coincidere con o trovarsi dentro la cartella dati di CineFresh")
    parent = os.path.dirname(attiva)
    os.makedirs(parent, exist_ok=True)
    # Staging sullo stesso disco della cartella attiva; la copia di sicurezza è
    # invece persistente nella destinazione dei backup, prima di ogni modifica.
    staging_root = tempfile.mkdtemp(prefix=".mycinema-ripristino-", dir=parent)
    staging = os.path.join(staging_root, "nuovi")
    sicurezza_nome = "Sicurezza ripristino " + dt.datetime.now().strftime("%Y-%m-%d %H.%M.%S.%f")
    sicurezza = os.path.join(base, sicurezza_nome)
    archivio_db = None
    mantieni_staging = False
    journal = os.path.join(staging_root, "ripristino.json")
    try:
        _scrivi_journal_ripristino(journal, {
            "versione": 1, "stato": "preparazione", "sicurezza": sicurezza_nome, "base_sicurezza": base,
        })
        _copia_per_ripristino(da, staging)
        _verifica_cartella_ripristino(staging)
        _verifica_json_backup(staging)

        os.makedirs(base, exist_ok=True)
        _verifica_cartella_ripristino(attiva)
        from core import archivio_db as modulo_archivio
        archivio_db = modulo_archivio
        archivio_db.chiudi()
        _copia_per_ripristino(attiva, os.path.join(sicurezza, "MyCinema"))
        _verifica_cartella_ripristino(os.path.join(sicurezza, "MyCinema"))

        _scrivi_journal_ripristino(journal, {
            "versione": 1, "stato": "applicazione", "sicurezza": sicurezza_nome, "base_sicurezza": base,
        })
        try:
            _sincronizza_ripristino(staging, attiva)
            _scrivi_journal_ripristino(journal, {
                "versione": 1, "stato": "confermato", "sicurezza": sicurezza_nome, "base_sicurezza": base,
            })
        except Exception as errore_applicazione:
            try:
                _sincronizza_ripristino(os.path.join(sicurezza, "MyCinema"), attiva)
                _scrivi_journal_ripristino(journal, {
                    "versione": 1, "stato": "annullato", "sicurezza": sicurezza_nome, "base_sicurezza": base,
                })
            except Exception as errore_rollback:
                mantieni_staging = True
                raise RuntimeError(
                    f"Ripristino fallito ({errore_applicazione}); rollback non completato "
                    f"({errore_rollback}). Il recupero verrà ritentato all'avvio. "
                    f"Copia di sicurezza: {sicurezza}"
                ) from errore_applicazione
            raise RuntimeError(
                f"Ripristino non applicato: {errore_applicazione}. I dati precedenti sono stati ripristinati."
            ) from errore_applicazione
        logging.info("ripristino CineFresh: completato (nome=%s, file=%d, durata=%.1f s)",
                     os.path.basename(cart_backup), file_ripristinati, time.perf_counter() - iniziato)
        return True
    except Exception as exc:
        logging.error("ripristino CineFresh: errore dopo %.1f s (%s)", time.perf_counter() - iniziato, type(exc).__name__)
        raise
    finally:
        if not mantieni_staging:
            shutil.rmtree(staging_root, ignore_errors=True)
        if archivio_db is not None:
            # Il file impostazioni può essere stato sostituito: forza una rilettura
            # prima che l'applicazione esegua la normale chiusura.
            with impostazioni._blocco:
                impostazioni._cache.update({"firma": None, "dati": None})
                impostazioni._ultimo_recupero = None




def _scrivi_journal_ripristino(percorso, dati):
    """Scrive il journal in modo atomico prima di modificare un profilo."""
    temporaneo = percorso + ".tmp"
    with open(temporaneo, "w", encoding="utf-8") as f:
        json.dump(dati, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    registri.sostituisci(temporaneo, percorso)


def recupera_ripristini_mycinema_interrotti(radice_dati=None):
    """Completa il rollback dei ripristini generali interrotti prima dell'avvio."""
    radice_dati = os.path.abspath(radice_dati or android.cartella_dati())
    parent = os.path.dirname(radice_dati)
    if not os.path.isdir(parent):
        return []
    recuperati = []
    for nome in os.listdir(parent):
        if not nome.startswith(".mycinema-ripristino-"):
            continue
        staging_root = os.path.abspath(os.path.join(parent, nome))
        if os.path.dirname(staging_root) != parent or _collegamento_non_sicuro(staging_root):
            continue
        journal = os.path.join(staging_root, "ripristino.json")
        if _collegamento_non_sicuro(journal):
            raise RuntimeError(f"Journal di recupero non sicuro: {journal}")
        if not os.path.isfile(journal):
            try:
                contenuto = os.listdir(staging_root)
            except OSError as exc:
                raise RuntimeError(f"Staging di ripristino non leggibile: {staging_root}") from exc
            if contenuto:
                raise RuntimeError(
                    f"Ripristino incompleto senza journal: {staging_root}. "
                    "I file sono stati conservati per controllo manuale."
                )
            os.rmdir(staging_root)
            continue
        try:
            with open(journal, encoding="utf-8") as f:
                dati = json.load(f)
            if (not isinstance(dati, dict) or type(dati.get("versione")) is not int
                    or dati.get("versione") != 1):
                raise ValueError("Versione o struttura del journal non supportata")
            stato = dati.get("stato")
            if stato not in ("preparazione", "applicazione", "confermato", "annullato"):
                raise ValueError("Stato del ripristino non valido")
            sicurezza_nome = dati.get("sicurezza")
            if (not isinstance(sicurezza_nome, str)
                    or not sicurezza_nome.startswith("Sicurezza ripristino ")
                    or os.path.basename(sicurezza_nome) != sicurezza_nome):
                raise ValueError("Nome della copia di sicurezza non valido")
            if stato == "applicazione":
                # Restored preferences may already point at a different backup disk.
                base_configurata = dati["base_sicurezza"] if "base_sicurezza" in dati else destinazione()
                if (not isinstance(base_configurata, str) or not base_configurata
                        or ("base_sicurezza" in dati and not os.path.isabs(base_configurata))):
                    raise RuntimeError("Cartella originale dei backup non valida")
                base = os.path.abspath(base_configurata)
                if _percorsi_sovrapposti(os.path.realpath(base), os.path.realpath(radice_dati)):
                    raise RuntimeError("Copia di sicurezza sovrapposta ai dati attivi")
                sicurezza = os.path.abspath(os.path.join(base, sicurezza_nome))
                if os.path.commonpath([base, sicurezza]) != base or _collegamento_non_sicuro(sicurezza):
                    raise RuntimeError("Percorso della copia di sicurezza non sicuro")
                precedente = os.path.join(sicurezza, "MyCinema")
                _verifica_cartella_ripristino(precedente)
                _sincronizza_ripristino(precedente, radice_dati)
                recuperati.append(nome)
            shutil.rmtree(staging_root)
        except Exception as exc:
            raise RuntimeError(
                f"È stato trovato un ripristino CineFresh interrotto in {staging_root}, "
                f"ma il recupero automatico non è riuscito: {exc}. "
                "La copia di sicurezza e i file temporanei sono stati conservati."
            ) from exc
    return recuperati


def recupera_ripristini_profili_interrotti(radice_dati=None):
    """Annulla al prossimo avvio i ripristini profilo interrotti da crash o spegnimento."""
    radice_dati = os.path.abspath(radice_dati or android.cartella_dati())
    parent = os.path.dirname(radice_dati)
    if not os.path.isdir(parent):
        return []
    recuperati = []
    for nome in os.listdir(parent):
        if not nome.startswith(".mycinema-profilo-"):
            continue
        staging_root = os.path.abspath(os.path.join(parent, nome))
        if os.path.dirname(staging_root) != parent or _collegamento_non_sicuro(staging_root):
            continue
        journal = os.path.join(staging_root, "ripristino.json")
        if _collegamento_non_sicuro(journal):
            raise RuntimeError(f"Journal di recupero non sicuro: {journal}")
        if not os.path.isfile(journal):
            # Senza journal non possiamo dimostrare che la cartella contenga
            # soltanto staging sacrificabile: non cancellare dati alla cieca.
            try:
                contenuto = os.listdir(staging_root)
            except OSError as exc:
                raise RuntimeError(
                    f"Cartella temporanea di ripristino non leggibile: {staging_root}. "
                    "Il contenuto è stato conservato."
                ) from exc
            if contenuto:
                raise RuntimeError(
                    f"Cartella temporanea senza journal: {staging_root}. "
                    "Il contenuto è stato conservato per controllo manuale."
                )
            os.rmdir(staging_root)
            continue
        try:
            with open(journal, encoding="utf-8") as f:
                dati = json.load(f)
            if not isinstance(dati, dict) or type(dati.get("versione")) is not int or dati.get("versione") != 1:
                raise ValueError("Versione o struttura del journal non supportata")
            profilo_id = dati.get("profilo_id")
            if not isinstance(profilo_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", profilo_id):
                raise ValueError("ID profilo non valido nel journal")
            if type(dati.get("aveva_profilo")) is not bool or type(dati.get("aveva_credenziale")) is not bool:
                raise ValueError("Flag di recupero non validi nel journal")
            if type(dati.get("confermato")) is not bool:
                raise ValueError("Stato del ripristino non valido nel journal")
            destinazione = os.path.abspath(os.path.join(radice_dati, "profili", profilo_id))
            if os.path.commonpath([radice_dati, destinazione]) != radice_dati:
                raise ValueError("Destinazione fuori dalla cartella dati")
            precedente = os.path.abspath(os.path.join(staging_root, "precedente"))
            credenziali_attive = os.path.abspath(os.path.join(radice_dati, "credenziali", profilo_id + ".dpapi"))
            cred_precedenti = os.path.abspath(os.path.join(staging_root, "credenziale-precedente.dpapi"))
            for percorso in (radice_dati, os.path.dirname(destinazione),
                             os.path.dirname(credenziali_attive), destinazione,
                             credenziali_attive, destinazione + ".recupero-tmp",
                             credenziali_attive + ".recupero-tmp"):
                if _collegamento_non_sicuro(percorso):
                    raise RuntimeError("Percorso di recupero non sicuro: collegamento")
            if dati.get("confermato") is True:
                shutil.rmtree(staging_root, ignore_errors=True)
                continue
            # Validate and stage both previous objects before deleting either active object.
            ripristino_tmp = destinazione + ".recupero-tmp"
            cred_tmp = credenziali_attive + ".recupero-tmp"
            if dati["aveva_credenziale"]:
                if (_collegamento_non_sicuro(cred_precedenti) or not os.path.isfile(cred_precedenti)
                        or os.path.getsize(cred_precedenti) == 0):
                    raise RuntimeError("Copia precedente delle credenziali mancante o non sicura")
                os.makedirs(os.path.dirname(credenziali_attive), exist_ok=True)
                shutil.copy2(cred_precedenti, cred_tmp)
                with open(cred_tmp, "rb") as f, open(cred_precedenti, "rb") as originale:
                    if f.read() != originale.read():
                        raise RuntimeError("Verifica credenziali recuperate non riuscita")

            conserva_attivo = False
            if dati["aveva_profilo"]:
                originale_spostato = os.path.join(staging_root, "originale-spostato")
                if os.path.lexists(originale_spostato):
                    precedente = originale_spostato
                if not os.path.lexists(precedente):
                    # Legacy journal written before its first rename: both original
                    # destination and still-unapplied new directory must exist.
                    nuovo = os.path.join(staging_root, "profilo")
                    if os.path.isdir(destinazione) and os.path.isdir(nuovo) and not _collegamento_non_sicuro(nuovo):
                        _verifica_cartella_ripristino(destinazione)
                        conserva_attivo = True
                    else:
                        raise RuntimeError("Copia precedente del profilo mancante")
                if not conserva_attivo:
                    _verifica_cartella_ripristino(precedente)
                    shutil.rmtree(ripristino_tmp, ignore_errors=True)
                    shutil.copytree(precedente, ripristino_tmp)
                    _verifica_cartella_ripristino(ripristino_tmp)
            if not conserva_attivo:
                if os.path.lexists(destinazione):
                    shutil.rmtree(destinazione)
                if dati["aveva_profilo"]:
                    os.replace(ripristino_tmp, destinazione)
            if dati["aveva_credenziale"]:
                os.replace(cred_tmp, credenziali_attive)
            elif os.path.lexists(credenziali_attive):
                os.remove(credenziali_attive)
            shutil.rmtree(staging_root)
            recuperati.append(profilo_id)
        except Exception as exc:
            raise RuntimeError(
                f"È stato trovato un ripristino interrotto per il profilo nella cartella {staging_root}, "
                f"ma il recupero automatico non è riuscito: {exc}. I file temporanei sono stati conservati."
            ) from exc
    return recuperati

def ripristina_profilo(nome, profilo_id):
    """Ripristina un solo profilo senza toccare gli altri o le impostazioni macchina."""
    iniziato = time.perf_counter()
    logging.info("ripristino profilo: avvio")
    import re
    from core import profili

    if not isinstance(profilo_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", profilo_id):
        raise RuntimeError("Identificativo profilo non valido.")
    base_configurata = destinazione()
    if not base_configurata:
        raise RuntimeError("cartella dei backup non configurata")
    base = os.path.abspath(base_configurata)
    if not nome or nome in (".", "..") or os.path.basename(nome) != nome:
        raise RuntimeError("nome del backup non valido")
    cart_backup = os.path.abspath(os.path.join(base, nome))
    if os.path.commonpath([base, cart_backup]) != base:
        raise RuntimeError("percorso del backup non valido")
    if _collegamento_non_sicuro(cart_backup):
        raise RuntimeError("Cartella del backup non sicura")
    backup_root = os.path.join(cart_backup, "MyCinema")
    _verifica_cartella_ripristino(backup_root)
    _verifica_manifest_ripristino(cart_backup)

    registro_attivo = profili.carica()
    voce_attiva = next((v for v in registro_attivo["profili"] if v["id"] == profilo_id), None)
    if voce_attiva is None:
        raise RuntimeError("Il profilo da ripristinare non esiste in CineFresh.")
    if profilo_id == "principale" and not voce_attiva.get("dati_migrati", False):
        raise RuntimeError("Prima completa la migrazione protetta del profilo principale.")

    registro_backup_path = os.path.join(backup_root, "profili.json")
    try:
        with open(registro_backup_path, encoding="utf-8") as f:
            registro_backup = json.load(f)
    except (OSError, ValueError, UnicodeError) as exc:
        raise RuntimeError("Il backup non contiene un registro profili valido.") from exc
    try:
        profili._valida(registro_backup)
    except (AttributeError, ValueError) as exc:
        raise RuntimeError("Registro profili nel backup non valido.") from exc
    voce_backup = next((v for v in registro_backup["profili"]
                        if isinstance(v, dict) and v.get("id") == profilo_id), None)
    if voce_backup is None:
        raise RuntimeError("Il backup selezionato non contiene questo profilo.")
    if profilo_id == "principale" and not voce_backup.get("dati_migrati", False):
        raise RuntimeError("Il backup contiene il profilo principale in formato legacy: ripristino selettivo non sicuro.")

    attiva = os.path.abspath(android.cartella_dati())
    if _percorsi_sovrapposti(base, attiva):
        raise RuntimeError("La cartella dei backup non può sovrapporsi ai dati attivi.")
    sorgente_profilo = os.path.join(backup_root, "profili", profilo_id)
    file_ripristinati = _verifica_cartella_ripristino(sorgente_profilo)

    destinazione_profilo = os.path.join(attiva, "profili", profilo_id)
    credenziali_backup = os.path.join(backup_root, "credenziali", profilo_id + ".dpapi")
    credenziali_attive = os.path.join(attiva, "credenziali", profilo_id + ".dpapi")
    for percorso in (attiva, os.path.dirname(destinazione_profilo),
                     os.path.dirname(credenziali_attive), destinazione_profilo,
                     credenziali_attive, credenziali_attive + ".ripristino-tmp"):
        if _collegamento_non_sicuro(percorso):
            raise RuntimeError("Percorso attivo non sicuro: collegamento")
    if os.path.isdir(destinazione_profilo):
        _verifica_albero_sicuro(destinazione_profilo)
    # Non iniziare se i percorsi attivi hanno un tipo inatteso: il journal
    # deve poter descrivere con precisione ciò che esisteva prima del ripristino.
    if os.path.lexists(destinazione_profilo) and (
            os.path.islink(destinazione_profilo) or not os.path.isdir(destinazione_profilo)):
        raise RuntimeError("Il percorso del profilo attivo non è una cartella sicura.")
    if os.path.lexists(credenziali_attive) and (
            os.path.islink(credenziali_attive) or not os.path.isfile(credenziali_attive)):
        raise RuntimeError("Il percorso delle credenziali attive non è un file sicuro.")
    if os.path.exists(credenziali_backup) and (os.path.islink(credenziali_backup)
                                                or not os.path.isfile(credenziali_backup)
                                                or os.path.getsize(credenziali_backup) == 0):
        raise RuntimeError("Archivio credenziali del backup non valido.")
    # I file JSON del profilo devono essere leggibili prima di iniziare la sostituzione.
    for radice, _, nomi in os.walk(sorgente_profilo, followlinks=False, onerror=_errore_lettura):
        for nome in nomi:
            if not nome.lower().endswith(".json"):
                continue
            percorso = os.path.join(radice, nome)
            try:
                with open(percorso, encoding="utf-8") as f:
                    valore = json.load(f)
            except (OSError, ValueError, UnicodeError) as exc:
                raise RuntimeError(f"Archivio JSON del profilo danneggiato: {nome}") from exc
            if not isinstance(valore, (dict, list)):
                raise RuntimeError(f"Struttura JSON del profilo non valida: {nome}")
            if nome == "riprese.json":
                from core import riprese
                try:
                    if not isinstance(valore, dict):
                        raise ValueError("Registro riprese non valido")
                    riprese._reset_serie(valore)
                except (OSError, ValueError) as exc:
                    raise RuntimeError(f"Archivio JSON del profilo danneggiato: {nome}") from exc

    parent = os.path.dirname(attiva)
    os.makedirs(parent, exist_ok=True)
    staging_root = tempfile.mkdtemp(prefix=".mycinema-profilo-", dir=parent)
    staging_profilo = os.path.join(staging_root, "profilo")
    vecchio_profilo = os.path.join(staging_root, "originale-spostato")
    snapshot_profilo = os.path.join(staging_root, "precedente")
    sicurezza_nome = "Sicurezza ripristino profilo " + profilo_id + " " + dt.datetime.now().strftime("%Y-%m-%d %H.%M.%S.%f")
    sicurezza = os.path.join(base, sicurezza_nome)
    cred_tmp = credenziali_attive + ".ripristino-tmp"
    journal = os.path.join(staging_root, "ripristino.json")
    mantieni_staging = False
    spostato_vecchio = False
    applicato_nuovo = False
    credenziale_preparata = False
    try:
        _copia_per_ripristino(sorgente_profilo, staging_profilo)
        _verifica_cartella_ripristino(staging_profilo)

        # Conserva il solo profilo interessato e la sua credenziale prima di sostituirli.
        if os.path.isdir(destinazione_profilo):
            _copia_per_ripristino(destinazione_profilo,
                                  os.path.join(sicurezza, "MyCinema", "profili", profilo_id))
        if os.path.isfile(credenziali_attive):
            os.makedirs(os.path.join(sicurezza, "MyCinema", "credenziali"), exist_ok=True)
            shutil.copy2(credenziali_attive,
                         os.path.join(sicurezza, "MyCinema", "credenziali", profilo_id + ".dpapi"))
        if os.path.isdir(os.path.join(sicurezza, "MyCinema")):
            _verifica_cartella_ripristino(os.path.join(sicurezza, "MyCinema"))

        # Il journal e la copia della credenziale precedono ogni modifica: un riavvio
        # potrà annullare il ripristino anche dopo uno spegnimento improvviso.
        aveva_profilo = os.path.isdir(destinazione_profilo)
        aveva_credenziale = os.path.isfile(credenziali_attive)
        if aveva_profilo:
            # A recoverable snapshot must exist before publishing the pending journal.
            _copia_per_ripristino(destinazione_profilo, snapshot_profilo)
            _verifica_cartella_ripristino(snapshot_profilo)
        if aveva_credenziale:
            copia_precedente = os.path.join(staging_root, "credenziale-precedente.dpapi")
            shutil.copy2(credenziali_attive, copia_precedente)
            with open(copia_precedente, "rb") as f, open(credenziali_attive, "rb") as originale:
                dati_precedenti = f.read()
                if not dati_precedenti or dati_precedenti != originale.read():
                    raise RuntimeError("Copia precedente delle credenziali non valida")
        _scrivi_journal_ripristino(journal, {
            "versione": 1, "profilo_id": profilo_id,
            "aveva_profilo": aveva_profilo,
            "aveva_credenziale": aveva_credenziale,
            "confermato": False,
        })

        os.makedirs(os.path.dirname(destinazione_profilo), exist_ok=True)
        if os.path.exists(destinazione_profilo):
            os.replace(destinazione_profilo, vecchio_profilo)
            spostato_vecchio = True
        os.replace(staging_profilo, destinazione_profilo)
        applicato_nuovo = True

        if os.path.isfile(credenziali_backup):
            os.makedirs(os.path.dirname(credenziali_attive), exist_ok=True)
            shutil.copy2(credenziali_backup, cred_tmp)
            with open(cred_tmp, "rb") as f:
                copia_cred = f.read()
            with open(credenziali_backup, "rb") as f:
                originale_cred = f.read()
            if copia_cred != originale_cred:
                raise RuntimeError("Verifica della copia delle credenziali non riuscita.")
            os.replace(cred_tmp, credenziali_attive)
            credenziale_preparata = True
        elif os.path.isfile(credenziali_attive):
            # Il backup non prevede credenziali: elimina eventuali segreti residui.
            os.remove(credenziali_attive)
            credenziale_preparata = True

        _scrivi_journal_ripristino(journal, {
            "versione": 1, "profilo_id": profilo_id,
            "aveva_profilo": aveva_profilo,
            "aveva_credenziale": aveva_credenziale,
            "confermato": True,
        })
        logging.info("ripristino profilo: completato (nome=%s, profilo=%s, file=%d, durata=%.1f s)",
                     os.path.basename(cart_backup), profilo_id, file_ripristinati,
                     time.perf_counter() - iniziato)
        return {"profilo": profilo_id, "sicurezza": sicurezza if os.path.isdir(sicurezza) else None}
    except Exception as errore:
        logging.error("ripristino profilo: errore dopo %.1f s (%s)",
                      time.perf_counter() - iniziato, type(errore).__name__)
        try:
            if applicato_nuovo and os.path.isdir(destinazione_profilo):
                shutil.rmtree(destinazione_profilo)
            if spostato_vecchio and os.path.isdir(vecchio_profilo):
                os.replace(vecchio_profilo, destinazione_profilo)
            # Do not overwrite an untouched credential from a partial safety copy.
            if credenziale_preparata:
                copia_credenziale = os.path.join(staging_root, "credenziale-precedente.dpapi")
                if aveva_credenziale:
                    os.makedirs(os.path.dirname(credenziali_attive), exist_ok=True)
                    shutil.copy2(copia_credenziale, cred_tmp)
                    os.replace(cred_tmp, credenziali_attive)
                elif os.path.exists(credenziali_attive):
                    os.remove(credenziali_attive)
        except Exception as rollback:
            mantieni_staging = True
            raise RuntimeError(
                f"Ripristino del profilo non riuscito ({errore}); rollback non completato ({rollback}). "
                f"Copia di sicurezza: {sicurezza}"
            ) from errore
        raise RuntimeError(f"Ripristino del profilo non applicato: {errore}. I dati precedenti sono stati conservati.") from errore
    finally:
        try:
            if os.path.exists(cred_tmp):
                os.remove(cred_tmp)
        except OSError:
            pass
        if not mantieni_staging:
            shutil.rmtree(staging_root, ignore_errors=True)


def da_fare():
    """True se oggi non è ancora stato fatto il backup automatico."""
    imp = impostazioni.carica()
    if not imp.get("backup_auto", True) or not destinazione():
        return False
    ultimo = imp.get("backup_ultimo") or ""
    return not ultimo.startswith(dt.date.today().isoformat())
