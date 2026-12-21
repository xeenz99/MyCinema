"""Opt-in paired visual experiment; never substitutes mandatory checks."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

if __package__:
    from .unisci_foto_web import (
        PAGINE_RESPONSIVE, SCHERMATE_EXTRA, SCHERMATE_PLAYER,
        GRUPPI_SCHERMATE, GRUPPI_RESPONSIVE, verifica_schermate_js,
        verifica_player_js, verifica_gruppo_schermate, verifica_gruppo_responsive,
        errori_controlli_genere,
    )
else:
    from unisci_foto_web import (
        PAGINE_RESPONSIVE, SCHERMATE_EXTRA, SCHERMATE_PLAYER,
        GRUPPI_SCHERMATE, GRUPPI_RESPONSIVE, verifica_schermate_js,
        verifica_player_js, verifica_gruppo_schermate, verifica_gruppo_responsive,
        errori_controlli_genere,
    )

BASELINE = ("schermate", "390", "412")
PARTITIONS = (*GRUPPI_SCHERMATE, "player", "native",
              *("responsive-" + g for g in GRUPPI_RESPONSIVE), "mutation-collection")
LAYOUT_FLAGS = ("overflowOrizzontale", "elementiFuori", "controlliPiccoli", "testiPiccoli")
NATIVE_FLAGS = ("aperta", "barra_integrata", "webview_pronta",
                "si_trascina", "si_ingrandisce", "si_chiude")
EXTRA_CHECKS = {
    "prova_js_generi": ("home", "catalogo"),
    "tema_jellyfin_impostazioni": ("impostazioni", "tv"),
    "impostazioni_chiavi_nel_blocco": ("impostazioni", "tv"),
    "impostazioni_dom": ("impostazioni", "tv"),
    "schede_desktop": ("schede",),
}


def exact(actual, expected, label):
    actual, expected = set(actual), set(expected)
    if actual != expected:
        raise ValueError(f"{label}: missing={sorted(expected - actual)}, extra={sorted(actual - expected)}")


def merge_unique(target, source, label):
    if target.keys() & source.keys():
        raise ValueError(f"Duplicate identities: {label}: {sorted(target.keys() & source.keys())}")
    target.update(source)


def check_measure(data, width, label):
    if data.get("errore") or data["viewport"]["larghezza"] != width or any(data[k] for k in LAYOUT_FLAGS):
        raise ValueError(f"Invalid layout: {label}")


def check_images(root, part, names):
    # The child already verifies PNG readability for captures; also reject missing artifacts.
    for name in names:
        path = root / part / (name + ".png")
        if not path.is_file() or path.stat().st_size < 1024:
            raise ValueError(f"Missing or incomplete image: {part}/{name}")


def compare(root, reports):
    full = reports["schermate"]
    verifica_schermate_js(full)
    verifica_player_js(reports["player"])
    exact(reports["player"]["player_screenshot"], full["player_screenshot"], "player")
    for name in SCHERMATE_PLAYER:
        for report in (full, reports["player"]):
            item = report["player_screenshot"][name]
            if (item["larghezza"], item["altezza"]) != (
                    (390, 844) if name == "player_390" else (1440, 900)):
                raise ValueError(f"Wrong player viewport: {name}")
    check_images(root, "schermate", (*full["errori_js"], *SCHERMATE_PLAYER))
    check_images(root, "player", SCHERMATE_PLAYER)

    pages, measures, full_measures = {}, {}, {}
    for group in GRUPPI_SCHERMATE:
        report = reports[group]
        verifica_gruppo_schermate(report, group)
        check_images(root, group, report["errori_js"])
        merge_unique(pages, report["errori_js"], group)
        responsive = reports["responsive-" + group]
        verifica_gruppo_responsive(responsive, group)
        merge_unique(measures, responsive["responsive_mobile"], group)
    verifica_schermate_js({"errori_js": pages}, includi_player=False)
    exact(pages, full["errori_js"], "page captures")

    for width in (390, 412):
        part = str(width)
        current = reports[part]["responsive_mobile"]
        exact(current, (f"{n}@{width}" for n in (*PAGINE_RESPONSIVE, "30_serie_lunga")), part)
        merge_unique(full_measures, current, part)
    exact(measures, full_measures, "responsive measures")
    for key in full_measures:
        width = int(key.rsplit("@", 1)[1])
        for data in (full_measures[key], measures[key]):
            check_measure(data, width, key)
            if key.startswith("29_genere_dramma@") and errori_controlli_genere(data):
                raise ValueError(f"Genre controls failed: {key}")
        exact(measures[key]["misurePixel"], full_measures[key]["misurePixel"], key + " selectors")

    for part in ("390", "player"):
        check_measure(reports[part]["responsive_player_390"], 390, part + " player layout")
    for part in ("390", "mutation-collection"):
        if reports[part]["responsive_mutazione_raccolta"] != "rilevata":
            raise ValueError(f"Collection mutation missed: {part}")
    isolated = reports["mutation-collection"]
    if any(key in isolated for key in ("responsive_mobile", "responsive_player_390",
                                       "errori_js", "player_screenshot")):
        raise ValueError("Unexpected checks in isolated mutation report")
    for part in ("schermate", "native"):
        if not all(reports[part]["finestra_vera"].get(k) is True for k in NATIVE_FLAGS):
            raise ValueError(f"Native window checks failed: {part}")
        check_images(root, part, ("23_finestra", "24_finestra_ingrandita"))

    for key, owners in EXTRA_CHECKS.items():
        expected = full[key]
        for owner in owners:
            actual = reports[owner][key]
            if isinstance(expected, dict):
                exact(actual, expected, f"{owner}/{key}")
            elif actual != expected:
                raise ValueError(f"Different result: {owner}/{key}")
    exact(full["schede_desktop"], ("serie", "film", "non_posseduto"), "desktop details")
    if not all(full["prova_js_generi"].values()):
        raise ValueError("Genre JS checks failed")
    for owner in EXTRA_CHECKS["prova_js_generi"]:
        if reports[owner]["prova_js_generi"] != full["prova_js_generi"]:
            raise ValueError(f"Genre JS results differ: {owner}")

    # Common fixture/API/security probes remain in every invocation. Check their
    # report identities, not volatile values (timestamps, paths, geometry).
    visual_keys = set(EXTRA_CHECKS) | {"errori_js", "player_screenshot", "responsive_mobile",
                                       "responsive_player_390", "responsive_mutazione_raccolta", "finestra_vera"}
    common = set(full) - visual_keys
    for part, report in reports.items():
        exact(set(report) - visual_keys, common, part + " common report")
    return {"page_captures": sorted(pages), "player_captures": sorted(SCHERMATE_PLAYER),
            "responsive_measures": sorted(measures), "desktop_details": sorted(full["schede_desktop"]),
            "native_checks": list(NATIVE_FLAGS), "extra_checks": {k: list(v) for k, v in EXTRA_CHECKS.items()},
            "common_report_keys": sorted(common), "collection_mutation_detected": True}


def main():
    if os.name != "nt" or os.environ.get("GITHUB_ACTIONS") != "true":
        raise SystemExit("Run only in the isolated Windows GitHub Actions experiment")
    root = Path("risultati/visual-experiment").resolve()
    root.mkdir(parents=True, exist_ok=False)
    reports, times = {}, {}
    result = {"seconds": times, "status": "incomplete"}
    def save():
        (root / "comparison.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    save()
    for part in (*BASELINE, *PARTITIONS):
        dest = root / part
        env = dict(os.environ, MYCINEMA_PARTE_WEB=part,
                   MYCINEMA_MISURE_COMPLETE="1", PYTHONIOENCODING="utf-8")
        start = time.monotonic()
        try:
            subprocess.run([sys.executable, "prove/foto_web.py", str(dest)],
                           env=env, check=True, timeout=600)
            reports[part] = json.loads((dest / f"risposte-{part}.json").read_text(encoding="utf-8"))
        finally:
            times[part] = round(time.monotonic() - start, 3)
            save()
    coverage = compare(root, reports)
    baseline = sum(times[p] for p in BASELINE)
    partitions = sum(times[p] for p in PARTITIONS)
    result.update(status="identities_validated", coverage=coverage,
                  collection_mutation_detected=True,
                  baseline_seconds=round(baseline, 3),
                  partition_seconds=round(partitions, 3),
                  partition_saving_percent=round(100 * (1 - partitions / baseline), 2),
                  saving_percent=round(100 * (1 - times["mutation-collection"] / times["390"]), 2),
                  note="Single sequential same-run sample, including per-process fixture setup. "
                       "Identity and existing assertion success, not pixel or code coverage equivalence; "
                       "not total CI minutes or evidence authorizing automatic exclusions.")
    save()
    print(json.dumps(result))


if __name__ == "__main__":
    main()
