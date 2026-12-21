"""Opt-in paired visual experiment; never substitutes mandatory checks."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from unisci_foto_web import (verifica_schermate_js, verifica_player_js,
                              GRUPPI_SCHERMATE, verifica_gruppo_schermate,
                              GRUPPI_RESPONSIVE, verifica_gruppo_responsive)


def main():
    root = Path("risultati/visual-experiment").resolve()
    root.mkdir(parents=True, exist_ok=False)
    reports, times = {}, {}
    for part in ("390", "412", *(f"responsive-{g}" for g in GRUPPI_RESPONSIVE)):
        dest = root / part
        env = dict(os.environ, MYCINEMA_PARTE_WEB=part,
                   MYCINEMA_MISURE_COMPLETE="1", PYTHONIOENCODING="utf-8")
        start = time.monotonic()
        subprocess.run([sys.executable, "prove/foto_web.py", str(dest)],
                       env=env, check=True, timeout=600)
        times[part] = round(time.monotonic() - start, 3)
        reports[part] = json.loads((dest / f"risposte-{part}.json").read_text(encoding="utf-8"))
    baseline = {}
    for width in (390, 412):
        baseline.update(reports[str(width)]["responsive_mobile"])
    combined = {}
    for group in GRUPPI_RESPONSIVE:
        report = reports[f"responsive-{group}"]
        verifica_gruppo_responsive(report, group)
        measures = report["responsive_mobile"]
        if set(combined) & set(measures):
            raise ValueError(f"Duplicate responsive ownership: {group}")
        combined.update(measures)
    if len(baseline) != 60 or set(combined) != set(baseline):
        raise ValueError("Responsive inventory differs from full baseline")
    for key, data in combined.items():
        original = baseline[key]
        for field in ("overflowOrizzontale", "elementiFuori", "controlliPiccoli", "testiPiccoli"):
            if data[field] or original[field]:
                raise ValueError(f"Responsive assertion failed: {key}/{field}")
        if data["viewport"]["larghezza"] != original["viewport"]["larghezza"]:
            raise ValueError(f"Viewport differs: {key}")
    if reports["390"]["responsive_mutazione_raccolta"] != "rilevata":
        raise ValueError("Baseline Collection mutation missed")
    player = reports["390"]["responsive_player_390"]
    if any(player[k] for k in ("overflowOrizzontale", "elementiFuori", "controlliPiccoli", "testiPiccoli")):
        raise ValueError("Baseline player responsive failed")
    full = times["390"] + times["412"]
    result = {"seconds": times, "responsive_identities": len(combined),
              "group_savings_percent": {g: round(100 * (1 - times[f"responsive-{g}"] / full), 2)
                                        for g in GRUPPI_RESPONSIVE},
              "baseline_player_and_mutation": True,
              "note": "Same per-page assertions executed; identity and selected outcomes compared, not pixel or complete coverage equivalence. Baseline includes separate player and mutation obligations; timings not billing."}
    (root / "comparison.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
