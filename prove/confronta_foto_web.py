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
    for part in ("390", "mutation-collection"):
        dest = root / part
        env = dict(os.environ, MYCINEMA_PARTE_WEB=part,
                   MYCINEMA_MISURE_COMPLETE="1", PYTHONIOENCODING="utf-8")
        start = time.monotonic()
        subprocess.run([sys.executable, "prove/foto_web.py", str(dest)],
                       env=env, check=True, timeout=600)
        times[part] = round(time.monotonic() - start, 3)
        reports[part] = json.loads((dest / f"risposte-{part}.json").read_text(encoding="utf-8"))
    for part in ("390", "mutation-collection"):
        if reports[part]["responsive_mutazione_raccolta"] != "rilevata":
            raise ValueError(f"Collection mutation missed: {part}")
    isolated = reports["mutation-collection"]
    if any(key in isolated for key in ("responsive_mobile", "responsive_player_390",
                                       "errori_js", "player_screenshot")):
        raise ValueError("Unexpected checks in isolated mutation report")
    result = {"seconds": times, "collection_mutation_detected": True,
              "saving_percent": round(100 * (1 - times["mutation-collection"] / times["390"]), 2),
              "note": "Same mutation assertion, not a replacement for full responsive coverage."}
    (root / "comparison.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
