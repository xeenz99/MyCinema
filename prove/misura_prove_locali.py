"""Confronta l'esecutore seriale e parallelo su una VM di prova."""

import argparse
from hashlib import sha256
from importlib.metadata import distributions
import json
from pathlib import Path
import platform
from statistics import median
import subprocess
import tempfile

from prove import esegui_locali as esecutore


def firma_copertura(rapporto):
    gruppi = rapporto["gruppi"]
    if tuple(g["gruppo"] for g in gruppi) != tuple(esecutore.GRUPPI):
        raise ValueError("Catalogo incompleto nel rapporto")
    firma = []
    for gruppo in gruppi:
        if gruppo["stato"] != "passato" or gruppo["codice"] != 0:
            raise ValueError(f"Prova fallita nel gruppo {gruppo['gruppo']}")
        casi, saltati = gruppo["prove"], gruppo["saltate"]
        if not casi or len(casi) <= len(saltati):
            raise ValueError(f"Nessun caso completato in {gruppo['gruppo']}")
        firma.append([gruppo["gruppo"], sorted(casi), sorted(saltati)])
    return firma


def campione(cartella, lavoratori):
    esiti, percorso = esecutore.esegui_catalogo(cartella, tuple(esecutore.GRUPPI),
                                                 lavoratori, "completa")
    rapporto = json.loads(percorso.read_text(encoding="utf-8"))
    try:
        firma = firma_copertura(rapporto)
    except ValueError as errore:
        raise ValueError(f"{errore}. Vedi {percorso}") from errore
    return {
        "lavoratori": lavoratori,
        "secondi": rapporto["secondi"],
        "casi": sum(len(e.prove) for e in esiti),
        "saltati": sum(len(e.saltate) for e in esiti),
        "copertura": sha256(json.dumps(firma, ensure_ascii=False).encode("utf-8")).hexdigest(),
    }


def _riferimento(ambiente):
    def git(*argomenti):
        return subprocess.check_output(["git", *argomenti], cwd=esecutore.RADICE, text=True).strip()

    if git("status", "--porcelain", "--untracked-files=no"):
        raise ValueError("Salva prima le modifiche tracciate per rendere il confronto ripetibile")
    dipendenze = sorted((d.metadata.get("Name") or "", d.version or "") for d in distributions())
    return {
        "ambiente": ambiente,
        "sistema": platform.platform(),
        "architettura": platform.machine(),
        "python": platform.python_version(),
        "commit": git("rev-parse", "HEAD"),
        "dipendenze": sha256(json.dumps(dipendenze).encode("utf-8")).hexdigest(),
    }


def _raccogli(args):
    riferimento = _riferimento(args.ambiente)
    cartella = Path(tempfile.mkdtemp(prefix="mycinema-misura-p3-"))
    if args.fase == "freddo":
        sequenza = [args.lavoratori]
    else:
        for lavoratori in (1, 2):
            radice = cartella / f"riscaldamento-{lavoratori}"
            radice.mkdir()
            campione(radice, lavoratori)
        # Alterna l'ordine per ridurre il vantaggio della seconda configurazione.
        sequenza = [n for i in range(5) for n in ((1, 2) if i % 2 == 0 else (2, 1))]

    misure = []
    for numero, lavoratori in enumerate(sequenza, start=1):
        radice = cartella / f"campione-{numero}"
        radice.mkdir()
        misure.append(campione(radice, lavoratori))
    rapporto = cartella / "misura.json"
    rapporto.write_text(json.dumps({
        "riferimento": riferimento, "fase": args.fase, "misure": misure,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(rapporto)


def _confronta(percorsi):
    risultati = {"freddo": {1: [], 2: []}, "caldo": {1: [], 2: []}}
    if len({p.resolve() for p in percorsi}) != len(percorsi):
        raise ValueError("Rapporto inserito più volte")
    riferimento = copertura = None
    for percorso in percorsi:
        rapporto = json.loads(percorso.read_text(encoding="utf-8"))
        if riferimento is None:
            riferimento = rapporto["riferimento"]
        if riferimento != rapporto["riferimento"]:
            raise ValueError(f"Commit, ambiente o dipendenze differenti in {percorso}")
        for misura in rapporto["misure"]:
            if copertura is None:
                copertura = misura["copertura"]
            if copertura != misura["copertura"]:
                raise ValueError(f"Casi o skip differenti in {percorso}")
            risultati[rapporto["fase"]][misura["lavoratori"]].append(misura["secondi"])

    if any(len(configurazione) < 5 for fase in risultati.values() for configurazione in fase.values()):
        raise ValueError("Servono almeno cinque campioni per fase e numero di esecutori")
    for fase, tempi in risultati.items():
        seriale, parallelo = (median(tempi[n]) for n in (1, 2))
        progresso = 100 * (seriale - parallelo) / seriale
        print(f"{fase}: seriale {seriale:.3f} s ({len(tempi[1])} campioni), "
              f"parallelo {parallelo:.3f} s ({len(tempi[2])}), riduzione {progresso:.1f}%")


def principale():
    parser = argparse.ArgumentParser(description=__doc__)
    azioni = parser.add_subparsers(dest="azione", required=True)
    raccogli = azioni.add_parser("raccogli")
    raccogli.add_argument("--fase", choices=("freddo", "caldo"), required=True)
    raccogli.add_argument("--ambiente", required=True, help="Nome dello snapshot VM riutilizzato.")
    raccogli.add_argument("--lavoratori", choices=(1, 2), type=int)
    confronta = azioni.add_parser("confronta")
    confronta.add_argument("rapporti", type=Path, nargs="+")
    args = parser.parse_args()
    try:
        if args.azione == "confronta":
            _confronta(args.rapporti)
        else:
            if (args.fase == "freddo") != (args.lavoratori is not None):
                parser.error("--lavoratori è obbligatorio per il campione a freddo e vale solo per esso.")
            _raccogli(args)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as errore:
        parser.exit(1, f"{errore}\n")


if __name__ == "__main__":
    principale()
