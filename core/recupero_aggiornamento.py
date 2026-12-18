"""Recupero delle sostituzioni di sorgenti interrotte, prima degli import dell'app."""
import hashlib
import json
import os
from pathlib import Path
import shutil

PREFISSO = ".mycinema-aggiornamento-"
REGISTRO = "transazione.json"
PROTETTI = {"config.json", "mycinema.log"}


def hash_file(percorso):
    with percorso.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def scrivi_registro(staging, fase, voci):
    temporaneo = staging / (REGISTRO + ".tmp")
    with temporaneo.open("w", encoding="utf-8") as file:
        json.dump({"schema": 1, "fase": fase, "voci": voci}, file)
        file.flush()
        os.fsync(file.fileno())
    os.replace(temporaneo, staging / REGISTRO)


def ripristina_sorgenti(base, staging, voci):
    """Verifica tutte le copie prima del ripristino; le conserva fino al termine."""
    base, staging = Path(base).resolve(), Path(staging)
    if staging.parent != base or staging.resolve() != staging or not staging.name.startswith(PREFISSO):
        raise RuntimeError("Cartella di aggiornamento non valida.")
    if not isinstance(voci, list):
        raise RuntimeError("Registro aggiornamento non valido.")
    operazioni, gia = [], set()
    for voce in voci:
        relative = voce.get("percorso") if isinstance(voce, dict) else None
        if not isinstance(relative, list) or not relative or any(
                not isinstance(p, str) or not p or p in (".", "..") or p[-1] in ". "
                or any(c in p for c in '/\\:<>|?"*\x00') for p in relative):
            raise RuntimeError("Percorso di recupero non valido.")
        chiave = tuple(p.casefold() for p in relative)
        if chiave in gia or chiave[0] in (".git", "dist", "build") or chiave[-1] in PROTETTI:
            raise RuntimeError("Destinazione di recupero non consentita.")
        gia.add(chiave)
        dest = base.joinpath(*relative)
        copia = staging.joinpath("precedenti", *relative)
        digest = voce.get("precedente")
        nuovo = voce.get("nuovo")
        if not isinstance(nuovo, str) or len(nuovo) != 64:
            raise RuntimeError("Hash nuova versione non valido.")
        if dest.resolve() != dest or copia.resolve() != copia or (dest.exists() and not dest.is_file()):
            raise RuntimeError("Destinazione di recupero non sicura.")
        if digest is not None and (not isinstance(digest, str) or not copia.is_file() or hash_file(copia) != digest):
            raise RuntimeError("Copia precedente mancante o danneggiata.")
        if dest.exists() and hash_file(dest) not in (digest, nuovo):
            raise RuntimeError("Un file è stato modificato dopo l'avvio dell'aggiornamento: recupero sospeso.")
        operazioni.append((dest, copia, digest))
    for dest, copia, digest in reversed(operazioni):
        if digest is None:
            dest.unlink(missing_ok=True)
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            temporaneo = staging / "ripristino.tmp"
            shutil.copy2(copia, temporaneo)
            with temporaneo.open("rb+") as file:
                os.fsync(file.fileno())
            os.replace(temporaneo, dest)


def recupera_sorgenti(base):
    """Recupero idempotente: una transazione conclusa si limita alla pulizia."""
    base = Path(base).resolve()
    for staging in sorted(base.glob(PREFISSO + "*")):
        registro = staging / REGISTRO
        if not registro.is_file():
            continue  # staging legacy o preparazione interrotta prima delle scritture
        if staging.is_symlink() or staging.resolve() != staging or registro.is_symlink():
            raise RuntimeError("Registro aggiornamento non sicuro.")
        dati = json.loads(registro.read_text(encoding="utf-8"))
        if dati.get("schema") != 1 or dati.get("fase") not in ("applicazione", "conclusa"):
            raise RuntimeError("Registro aggiornamento non riconosciuto.")
        if dati["fase"] == "applicazione":
            ripristina_sorgenti(base, staging, dati.get("voci"))
            scrivi_registro(staging, "conclusa", dati["voci"])
        shutil.rmtree(staging)
