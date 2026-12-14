"""Avviatore stabile di MyCinema: seleziona la versione attiva e ripiega su quella precedente."""

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

NOME_APP = "MyCinema.exe"
NOME_MANIFEST = "active.txt"
TIMEOUT_AVVIO = 35.0
INTERVALLO = 0.25


def radice_installazione():
    return Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent


def leggi_manifest(percorso):
    """Restituisce (versione_attiva, versione_precedente), senza accettare percorsi arbitrari."""
    try:
        righe = Path(percorso).read_text(encoding="utf-8").splitlines()
    except OSError:
        return "", ""
    valori = [(r.strip()) for r in righe[:2]]
    while len(valori) < 2:
        valori.append("")
    for valore in valori:
        if valore and valore != "legacy" and (Path(valore).name != valore or valore in (".", "..")):
            return "", ""
    return valori[0], valori[1]


def scrivi_manifest(percorso, attiva, precedente):
    """Aggiorna il manifest con sostituzione atomica."""
    for valore in (attiva, precedente):
        if valore and valore != "legacy" and (Path(valore).name != valore or valore in (".", "..")):
            raise ValueError("Nome versione non valido")
    destinazione = Path(percorso)
    temporaneo = destinazione.with_name(destinazione.name + ".nuovo")
    temporaneo.write_text(f"{attiva}\n{precedente}\n", encoding="utf-8")
    os.replace(temporaneo, destinazione)


def eseguibile_versione(radice, versione):
    if not versione:
        return None
    base = radice if versione == "legacy" else radice / "versions" / versione
    candidato = base / NOME_APP
    try:
        candidato.resolve().relative_to(radice.resolve())
    except (OSError, ValueError):
        return None
    return candidato if candidato.is_file() else None


def _avvia_e_attendi(eseguibile, radice, argomenti):
    marker = Path(tempfile.gettempdir()) / f"mycinema-ready-{os.getpid()}-{time.time_ns()}.flag"
    ambiente = os.environ.copy()
    ambiente["MYCINEMA_LAUNCHER_READY"] = str(marker)
    processo = None
    try:
        processo = subprocess.Popen([str(eseguibile), *argomenti], cwd=str(eseguibile.parent),
                                    env=ambiente, close_fds=True)
        limite = time.monotonic() + TIMEOUT_AVVIO
        while time.monotonic() < limite:
            if marker.is_file():
                return processo, True
            if processo.poll() is not None:
                return processo, False
            time.sleep(INTERVALLO)
        if processo.poll() is None:
            processo.terminate()
            try:
                processo.wait(timeout=5)
            except subprocess.TimeoutExpired:
                processo.kill()
                processo.wait(timeout=5)
        return processo, False
    finally:
        try:
            marker.unlink(missing_ok=True)
        except OSError:
            pass


def main():
    radice = radice_installazione()
    manifest = radice / NOME_MANIFEST
    attiva, precedente = leggi_manifest(manifest)
    if not attiva:
        # Compatibilità con l'installazione piatta precedente al launcher.
        if (radice / NOME_APP).is_file():
            attiva, precedente = "legacy", ""
        else:
            return 2

    exe = eseguibile_versione(radice, attiva)
    if exe is None:
        exe = eseguibile_versione(radice, precedente)
        if exe is None:
            return 3
        scrivi_manifest(manifest, precedente, attiva)
        attiva, precedente = precedente, attiva

    processo, pronto = _avvia_e_attendi(exe, radice, sys.argv[1:])
    if pronto:
        return processo.wait()

    fallback = eseguibile_versione(radice, precedente)
    if fallback is None or precedente == attiva:
        return 4

    # Cambia versione attiva solo dopo aver verificato che il fallback esiste.
    scrivi_manifest(manifest, precedente, attiva)
    processo, pronto = _avvia_e_attendi(fallback, radice, sys.argv[1:])
    if not pronto:
        return 5
    return processo.wait()


if __name__ == "__main__":
    raise SystemExit(main())
