"""Opt-in paired visual experiment; never substitutes mandatory checks."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from unisci_foto_web import (verifica_schermate_js, verifica_player_js,
                              GRUPPI_SCHERMATE, verifica_gruppo_schermate)


def main():
    root = Path("risultati/visual-experiment").resolve()
    root.mkdir(parents=True, exist_ok=False)
    reports, times = {}, {}
    for part in ("schermate", "390", "pagine", "player", "native", *GRUPPI_SCHERMATE):
        dest = root / part
        env = dict(os.environ, MYCINEMA_PARTE_WEB=part,
                   MYCINEMA_MISURE_COMPLETE="1", PYTHONIOENCODING="utf-8")
        start = time.monotonic()
        subprocess.run([sys.executable, "prove/foto_web.py", str(dest)],
                       env=env, check=True, timeout=600)
        times[part] = round(time.monotonic() - start, 3)
        reports[part] = json.loads((dest / f"risposte-{part}.json").read_text(encoding="utf-8"))
    legacy, pages, player = (reports[k] for k in ("schermate", "pagine", "player"))
    verifica_schermate_js(legacy)
    verifica_schermate_js(pages, includi_player=False)
    verifica_player_js(player)
    if "player_screenshot" in pages or "errori_js" in player:
        raise ValueError("Unexpected overlap between partitions")
    for key in ("errori_js", "prova_js_generi", "tema_jellyfin_impostazioni",
                "impostazioni_chiavi_nel_blocco"):
        if legacy[key] != pages[key]:
            raise ValueError(f"Different page check: {key}")
    if legacy["player_screenshot"] != player["player_screenshot"]:
        raise ValueError("Different player capture identities or JS results")
    for part, expected in (("schermate", set(legacy["errori_js"]) | set(legacy["player_screenshot"])),
                           ("pagine", set(legacy["errori_js"])),
                           ("player", set(legacy["player_screenshot"]))):
        actual = {p.stem for p in (root / part).glob("*.png")}
        if part != "player":
            expected = expected | {"23_finestra", "24_finestra_ingrandita"}
        if actual != expected:
            raise ValueError(f"Capture inventory differs: {part}: {actual ^ expected}")
    for report in (reports["390"], player):
        measure = report["responsive_player_390"]
        for key in ("overflowOrizzontale", "elementiFuori", "controlliPiccoli", "testiPiccoli"):
            if measure[key]:
                raise ValueError(f"Player responsive check failed: {key}")
    native = reports["native"]["finestra_vera"]
    for key in ("aperta", "barra_integrata", "webview_pronta", "si_trascina",
                "si_ingrandisce", "si_chiude"):
        if not native[key] or not legacy["finestra_vera"][key]:
            raise ValueError(f"Native window assertion failed: {key}")
    if {p.stem for p in (root / "native").glob("*.png")} != {
            "23_finestra", "24_finestra_ingrandita"}:
        raise ValueError("Native capture inventory differs")
    if "errori_js" in reports["native"] or "player_screenshot" in reports["native"]:
        raise ValueError("Unexpected native partition overlap")
    combined = {}
    for group, names in GRUPPI_SCHERMATE.items():
        report = reports[group]
        verifica_gruppo_schermate(report, group)
        if set(combined) & set(names):
            raise ValueError(f"Duplicate capture ownership: {group}")
        combined.update(report["errori_js"])
        actual = {p.stem for p in (root / group).glob("*.png")}
        if actual != set(names):
            raise ValueError(f"Group capture inventory differs: {group}: {actual ^ set(names)}")
    if combined != legacy["errori_js"]:
        raise ValueError("Combined groups differ from legacy capture/JS inventory")
    for group, keys in {
        "home": ("prova_js_generi",),
        "catalogo": ("prova_js_generi",),
        "impostazioni": ("tema_jellyfin_impostazioni", "impostazioni_chiavi_nel_blocco"),
        "tv": ("tema_jellyfin_impostazioni", "impostazioni_chiavi_nel_blocco"),
    }.items():
        for key in keys:
            if reports[group][key] != legacy[key]:
                raise ValueError(f"Different group assertion: {group}/{key}")
    if set(reports["schede"]["schede_desktop"]) != set(legacy["schede_desktop"]):
        raise ValueError("Desktop detail measure inventory differs")
    savings = {group: round(100 * (1 - times[group] / times["schermate"]), 2)
               for group in GRUPPI_SCHERMATE}
    result = {"seconds": times, "group_savings_percent": savings, "page_captures": 41, "player_captures": 2,
              "player_responsive": True, "native_window": True,
              "note": "Single sequential sample; no pixel equivalence or billing claim."}
    (root / "comparison.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
