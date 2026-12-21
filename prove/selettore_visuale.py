"""Conservative visual shadow plan. Never changes mandatory CI selection."""
import argparse
import json

from prove.unisci_foto_web import GRUPPI_SCHERMATE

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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="*")
    args = parser.parse_args()
    print(json.dumps(piano_visuale(args.paths)))


if __name__ == "__main__":
    main()
