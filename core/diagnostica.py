"""Registrazione degli eventi con spazio su disco limitato."""

import datetime as dt
import logging
import os
import re
import sys
from contextlib import ExitStack
from logging.handlers import RotatingFileHandler


# Oscura anche il resto della riga per coprire valori con spazi, virgolette
# e intestazioni composte. La riga successiva del traceback resta leggibile.
_RISERVATO = re.compile(
    r"""(?ix)
    (?:
        \b(?:authorization|cookie|x-emby-authorization|x-emby-token|x-api-key|
             (?:\w+[_-])?(?:api[_-]?key|token|password|passwd|pin|segreto)|
             access[_-]?token|refresh[_-]?token|sessione|session|biglietto|ticket|ntfy_argomento|topic|mc|t)
             ['"]?[ \t]*[:=][ \t]*(?:\r?\n[ \t]*)?
        | [ ?&]b=[ \t]*
        | ['"]b['"][ \t]*:[ \t]*(?:\r?\n[ \t]*)?
        | \bmycinema-[0-9a-f]{16}(?:-r)?\b
        | \bhttps?://ntfy\.sh/
        | \b(?:basic|bearer)[ \t]+
        | \bhttps?://(?=[^/\s?#]*@)
    )[^\r\n]*
    """
)


class _FormatoProtetto(logging.Formatter):
    def format(self, record):
        # Dopo l'interpolazione, così sono inclusi gli argomenti e le eccezioni.
        return _RISERVATO.sub("[dato riservato]", super().format(record))


class _RegistroLimitato(RotatingFileHandler):
    """Bound encoded bytes, including an oversized individual event."""

    def format(self, record):
        testo = super().format(record)
        if self.maxBytes <= 0:
            return testo
        limite = max(0, self.maxBytes - len(self.terminator.encode("utf-8").replace(b"\n", os.linesep.encode())))
        # Text streams also translate embedded newlines on Windows.
        dati = testo.replace("\n", os.linesep).encode("utf-8", errors="backslashreplace")
        if len(dati) <= limite:
            return testo
        marca = b" [troncato]"
        if limite < len(marca):
            return marca[:limite].decode("ascii")
        risultato = dati[:limite - len(marca)].decode("utf-8", errors="ignore")
        if os.linesep != "\n":
            risultato = risultato.replace(os.linesep, "\n").rstrip("\r")
        return risultato + marca.decode("ascii")

    def handleError(self, record):
        # The default logging handler prints the original message and args to stderr,
        # bypassing the protected formatter when a write/rotation fails.
        if logging.raiseExceptions:
            try:
                if sys.stderr is not None:
                    sys.stderr.write("CineFresh: impossibile scrivere il registro diagnostico.\n")
            except Exception:
                pass

    def shouldRollover(self, record):
        if self.stream is None:
            self.stream = self._open()
        if self.maxBytes <= 0 or not os.path.isfile(self.baseFilename):
            return False
        msg = self.format(record) + self.terminator
        dimensione = len(msg.replace("\n", os.linesep).encode("utf-8", errors="backslashreplace"))
        self.stream.seek(0, os.SEEK_END)
        attuale = self.stream.tell()
        return attuale > 0 and attuale + dimensione > self.maxBytes


def configura_log(percorso, max_bytes=2 * 1024 * 1024, backup_count=3):
    """Registra gli eventi su file e ruota i log quando raggiungono il limite.

    Mantiene il file attuale e al massimo *backup_count* copie precedenti.
    """
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    percorso = os.path.abspath(os.fspath(percorso))

    for handler in logger.handlers:
        if isinstance(handler, RotatingFileHandler) and handler.baseFilename == percorso:
            return handler

    handler = _RegistroLimitato(
        percorso, maxBytes=max_bytes, backupCount=backup_count, encoding="utf-8", errors="backslashreplace"
    )
    handler.setFormatter(_FormatoProtetto("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    return handler


def errori_recenti(percorso=None, limite=8):
    """Legge gli ultimi avvisi/errori senza mostrare testo grezzo o credenziali."""
    if limite <= 0:
        return []
    if percorso is None:
        percorso = os.path.join(os.environ.get("LOCALAPPDATA", ""), "MyCinema", "mycinema.log")
    percorso = os.path.abspath(os.fspath(percorso))
    candidati = [percorso] + [percorso + f".{i}" for i in range(1, 4)]
    eventi = []
    schema = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}),\d+ (WARNING|ERROR|CRITICAL) (.*)$")
    # Snapshot while holding the same lock used by emit/rollover.
    # Release it before parsing, with all file handles closed.
    righe = []
    with ExitStack() as stack:
        for handler in tuple(logging.getLogger().handlers):
            if isinstance(handler, RotatingFileHandler) and handler.baseFilename == percorso:
                handler.acquire()
                stack.callback(handler.release)
        for file_log in reversed(candidati):
            try:
                with open(file_log, "r", encoding="utf-8", errors="replace") as f:
                    righe.extend(f)
            except OSError:
                continue
    for riga in righe:
        m = schema.match(riga.rstrip())
        if not m:
            continue
        data, livello, messaggio = m.groups()
        testo = messaggio.lower()
        if any(x in testo for x in ("http", "urlopen", "connection", "timeout")):
            descrizione = "Connessione a un servizio non riuscita."
            suggerimento = "Controlla che il PC sia connesso alla rete."
        elif any(x in testo for x in ("sqlite", "database", "integrity", "locked", "disk i/o")):
            descrizione = "Problema durante la lettura o il salvataggio dell'archivio."
            suggerimento = "Verifica lo spazio libero e l'integrità del backup; evita di chiudere CineFresh durante il salvataggio."
        elif any(x in testo for x in ("permission", "access denied", "winerror 5", "autorizz")):
            descrizione = "Windows ha impedito l'accesso a un file o a una risorsa."
            suggerimento = "Controlla i permessi della cartella e che il file non sia bloccato da un altro programma."
        elif any(x in testo for x in ("adb", "android", "device")):
            descrizione = "Problema nella comunicazione con un dispositivo Android."
            suggerimento = "Ricollega il dispositivo, verifica il debug USB e riprova."
        elif any(x in testo for x in ("locandina", "poster", "tmdb", "immagine")):
            descrizione = "Non è stato possibile recuperare un'immagine o una locandina."
            suggerimento = "Controlla la connessione Internet; puoi riprovare più tardi."
        else:
            descrizione = "CineFresh ha registrato un'operazione non riuscita."
            suggerimento = "Riprova l'operazione. Se il problema continua, conserva il registro per l'assistenza."
        try:
            quando = dt.datetime.strptime(data, "%Y-%m-%d %H:%M:%S")
            ordine = quando.timestamp()
        except (ValueError, OverflowError, OSError):
            continue
        eventi.append({"quando": quando.strftime("%d/%m/%Y %H:%M"), "livello": livello,
                       "descrizione": descrizione, "suggerimento": suggerimento,
                       "_ordine": ordine})
    eventi.sort(key=lambda x: x["_ordine"], reverse=True)
    risultato, visti = [], set()
    for evento in eventi:
        chiave = (evento["quando"], evento["livello"], evento["descrizione"])
        if chiave in visti:
            continue
        visti.add(chiave)
        evento.pop("_ordine", None)
        risultato.append(evento)
        if len(risultato) >= int(limite):
            break
    return risultato
