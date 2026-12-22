"""Paired CSS mutation experiment, isolated GitHub Windows checkout only."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

CASES = {
    "partial-overlay": ("responsive-impostazioni", ".impostazioni-menu { position:relative !important; } .impostazioni-menu::after { content:'' !important; position:absolute !important; top:0 !important; left:0 !important; width:100% !important; height:40% !important; z-index:2147483647 !important; pointer-events:auto !important; }", "Impostazioni: schede coperte o non raggiungibili"),
    "overlay": ("responsive-impostazioni", ".impostazioni-tab { position:relative !important; } .impostazioni-menu::after { content:'' !important; position:fixed !important; inset:0 !important; z-index:2147483647 !important; pointer-events:auto !important; }", "Impostazioni: schede coperte o non raggiungibili"),
    "impostazioni": ("responsive-impostazioni", ".impostazioni-tab { min-height:1px !important; height:1px !important; padding:0 !important; }", "Impostazioni: schede troppo piccole o non utilizzabili"),
    "shared": ("responsive-home", ".pagina { min-width:900px !important; }", "Layout mobile non superato (01_home@"),
    "home": ("responsive-home", "#nuovi-home .badge-coppia > .badge { display:none !important; }", "Layout mobile non superato (01_home@"),
    "catalogo": ("responsive-catalogo", ".pagina-genere .chip-generi button { display:none !important; }", "Layout mobile non superato (29_genere_dramma@"),
    "schede": ("responsive-schede", ".scheda-indietro { display:none !important; }", "Layout mobile non superato (03_serie@"),
    "calendario": ("responsive-calendario_ricerca", ".mini-serie .mini-poster { width:100px !important; flex-basis:100px !important; }", "Layout mobile non superato (10_uscite@"),
    "player": ("player", ".player-comandi button { min-width:1px !important; width:1px !important; min-height:1px !important; height:1px !important; padding:0 !important; }", "Player non supera l'audit a 390 px:"),
}

def classify(code, output, marker):
    if code == 0:
        return "survived"
    if marker in output:
        return "detected"
    return "invalid"

def main(case):
    if os.name != "nt" or os.environ.get("GITHUB_ACTIONS") != "true":
        raise SystemExit("Isolated Windows Actions only")
    group, css, marker = CASES[case]
    root = Path("risultati/visual-mutations") / case
    root.mkdir(parents=True, exist_ok=False)
    target = Path("ui_web/app.css")
    original = target.read_bytes()
    result = {"case": case, "results": {}}
    def save():
        (root / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    def run(part, phase):
        start = time.monotonic()
        env = dict(os.environ, MYCINEMA_PARTE_WEB=part, MYCINEMA_MISURE_COMPLETE="1", PYTHONIOENCODING="utf-8")
        try:
            p = subprocess.run([sys.executable, "prove/foto_web.py", str((root / (part+"-"+phase)).resolve())],
                               env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
            output = p.stdout + "\n" + p.stderr
            (root / (part+"-"+phase+".log")).write_text(output, encoding="utf-8")
            status = classify(p.returncode, output, marker)
            if phase != "mutant":
                status = "clean" if p.returncode == 0 else "invalid"
        except subprocess.TimeoutExpired:
            status = "invalid"
        result["results"][part+"-"+phase] = {"status": status, "seconds": round(time.monotonic()-start, 3)}
        save()
        print(json.dumps({"case": case, "part": part, "phase": phase, **result["results"][part+"-"+phase]}), flush=True)
        return status
    save()
    try:
        for part in ("390", group):
            if run(part, "baseline") != "clean":
                continue
            try:
                target.write_bytes(original + ("\n"+css+"\n").encode())
                run(part, "mutant")
            finally:
                target.write_bytes(original)
            run(part, "restored")
    finally:
        target.write_bytes(original)
        save()
    if any(result["results"].get(p+"-"+phase, {}).get("status") != "clean"
           for p in ("390", group) for phase in ("baseline", "restored")):
        raise SystemExit("Invalid clean control")
    if any(result["results"].get(p+"-mutant", {}).get("status") not in ("detected", "survived") for p in ("390", group)):
        raise SystemExit("Invalid mutation run")

if __name__ == "__main__":
    main(sys.argv[1])
