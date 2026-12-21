"""Conservative visual shadow plan. Never changes mandatory CI selection."""
import argparse
import json

from prove.unisci_foto_web import GRUPPI_SCHERMATE
from prove.selettore_sviluppo import confronto_web_git, percorsi_git

ALL = tuple(GRUPPI_SCHERMATE) + ("player", "native", "390", "412")


def piano_visuale(paths):
    """Unknown, shared, deleted or renamed inputs require the complete plan.

    Paths alone cannot prove ownership of shared application code. Until
    dependency evidence is audited, no production path is excluded.
    """
    paths = tuple(paths)
    if not paths or any(not isinstance(p, str) or not p for p in paths):
        return {"groups": list(ALL), "reason": "missing or invalid change inventory"}
    return {"groups": list(ALL), "reason": "shared or unproven dependency; full fallback"}


def piano_visuale_git(base, head):
    try:
        paths = percorsi_git(base, head)
        plan = piano_visuale(paths)
        plan["evidence"] = confronto_web_git(base, head, paths)
        return plan
    except Exception:
        return {"groups": list(ALL), "reason": "Git evidence unavailable",
                "evidence": {}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="*")
    parser.add_argument("--base")
    parser.add_argument("--head")
    args = parser.parse_args()
    print(json.dumps(piano_visuale_git(args.base, args.head)
                     if args.base or args.head else piano_visuale(args.paths)))


if __name__ == "__main__":
    main()
