"""Conservative visual shadow plan. Never changes mandatory CI selection."""
import argparse
import json
import subprocess

from prove.unisci_foto_web import GRUPPI_SCHERMATE, GRUPPI_RESPONSIVE
from prove.selettore_sviluppo import confronto_web_git, percorsi_git, seleziona, GRAFICA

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


def modifiche_ordinarie(base, head, paths):
    """Only existing modified files qualify for an experimental reduction."""
    raw = subprocess.check_output(
        ["git", "diff", "--no-renames", "--name-status", "-z", base, head, "--"],
        timeout=30)
    if not raw or not raw.endswith(b"\x00"):
        return False
    fields = raw[:-1].decode("utf-8", errors="strict").split("\x00")
    return (len(fields) == 2 * len(paths)
            and all(status == "M" for status in fields[::2])
            and set(fields[1::2]) == set(paths))


def piano_visuale_git(base, head):
    try:
        paths = percorsi_git(base, head)
        plan = piano_visuale(paths)
        plan["evidence"] = confronto_web_git(base, head, paths)
        ordinary = modifiche_ordinarie(base, head, paths)
        advisory_paths = paths if ordinary else ()
        plan["advisory_targets"] = suggerisci_mirate(advisory_paths)
        plan["advisory_execution"] = piano_mirato(advisory_paths)
        plan["candidate"] = (candidato_visuale(paths) if ordinary
                             else {"groups": list(ALL), "reason": "non-modification or uncertain Git status"})
        return plan
    except Exception:
        return {"groups": list(ALL), "reason": "Git evidence unavailable",
                "evidence": {}, "advisory_targets": list(ALL),
                "advisory_execution": piano_mirato([]),
                "candidate": {"groups": list(ALL), "reason": "Git evidence unavailable"}}


# Advisory targets only: existing functional matrix does not prove exclusivity.
TARGETS = {
    "core/player.py": ("player", "home", "schede"),
    "core/streaming.py": ("player", "home", "schede", "tv"),
    "core/generi.py": ("catalogo", "home", "calendario_ricerca"),
    "core/raccolta.py": ("strumenti", "home", "catalogo", "schede"),
}


def suggerisci_mirate(paths):
    paths = tuple(paths)
    if not paths or any(not isinstance(p, str) or p not in TARGETS for p in paths):
        return list(ALL)
    targets = {g for p in paths for g in TARGETS[p]}
    return [g for g in ALL if g in targets]


def piano_mirato(paths):
    """Shadow execution inventory, not permission to exclude mandatory checks.

    Page groups own both responsive widths. Keep the independently validated Collection mutation and native checks.
    """
    targets = suggerisci_mirate(paths)
    if targets == list(ALL):
        return {"modes": list(ALL), "shared": ["giro"], "exclusive": False}
    modes = list(targets)
    modes.extend(f"responsive-{g}" for g in targets if g in GRUPPI_RESPONSIVE)
    for mode in ("native", "mutation-collection"):
        if mode not in modes:
            modes.append(mode)
    return {"modes": modes, "shared": ["giro"], "exclusive": False}


def candidato_visuale(paths):
    """Experimental plan: reuse existing audited coarse selection only.

    Never infer exclusive ownership from advisory targets. If the existing
    selector requires any graphical check, retain every visual partition.
    A non-visual diff can omit this additional visual run, not existing CI.
    """
    paths = tuple(paths)
    plan = seleziona(paths)
    # Production code may have indirect visual consumers absent from the coarse matrix.
    if any(p.startswith(("core/", "ui/", "ui_web/")) for p in paths if isinstance(p, str)):
        return {"groups": list(ALL), "reason": "production dependency ownership unproven"}
    # Only explicitly reviewed non-runtime inputs may skip the extra experiment.
    if any(p not in {"ROADMAP.md", "prove/prove_sintassi.py"} for p in paths):
        return {"groups": list(ALL), "reason": "input not independently reviewed"}
    if plan["full"] or plan["completa"] or any(plan[g] for g in GRAFICA):
        return {"groups": list(ALL), "reason": "existing CI requires visual checks or full fallback"}
    return {"groups": [], "reason": "existing CI selects no graphical checks"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="*")
    parser.add_argument("--base")
    parser.add_argument("--head")
    args = parser.parse_args()
    print(json.dumps(piano_visuale_git(args.base, args.head)
                     if args.base or args.head else dict(piano_visuale(args.paths), advisory_targets=suggerisci_mirate(args.paths),
                               advisory_execution=piano_mirato(args.paths), candidate=candidato_visuale(args.paths))))


if __name__ == "__main__":
    main()
