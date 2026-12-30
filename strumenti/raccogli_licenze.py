"""Scrive in un solo file le licenze di ciò che finisce nell'installer: Python, pacchetti (anche indiretti) e hls.js.

Uso: python strumenti/raccogli_licenze.py USCITA. Si ferma se di un pacchetto non trova né testo né nome della licenza."""
import re
import sys
from importlib import metadata
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
RE_LICENZA = re.compile(r"(^|[/\\])(licen[cs]e|copying|notice|authors)[^/\\]*$", re.I)
SOLO_CODICE = {".py", ".pyc", ".pyd", ".dll", ".so"}


def _chiave(nome):
    return re.sub(r"[-_.]+", "-", nome).lower()


def _nome(requisito):
    return re.match(r"[A-Za-z0-9._-]+", requisito.strip())[0]


def _serve(requisito):
    """Le dipendenze condizionate valgono solo se la condizione è vera qui (sistema e versione di Python)."""
    if ";" not in requisito:
        return True
    condizione = requisito.split(";", 1)[1].strip()
    if "extra" in condizione:
        return False
    try:
        from packaging.markers import Marker
    except ImportError:
        from pip._vendor.packaging.markers import Marker
    return Marker(condizione).evaluate()


def pacchetti(requisiti):
    """Le distribuzioni installate raggiungibili dai requisiti, in ordine alfabetico."""
    da_vedere, trovati = [_nome(r) for r in requisiti], {}
    while da_vedere:
        nome = da_vedere.pop()
        if _chiave(nome) in trovati:
            continue
        d = metadata.distribution(nome)   # se manca è un errore: l'elenco sarebbe incompleto
        trovati[_chiave(nome)] = d
        da_vedere += [_nome(r) for r in d.requires or [] if _serve(r)]
    return [trovati[k] for k in sorted(trovati)]


def licenza(d):
    """(nome dichiarato, [(file, testo)])"""
    m = d.metadata
    classi = [c.split(" :: ")[-1] for c in m.get_all("Classifier") or [] if c.startswith("License ::")]
    dichiarata = m.get("License-Expression") or ", ".join(classi) or (m.get("License") or "").strip().split("\n")[0]
    testi = []
    for f in d.files or []:
        if RE_LICENZA.search(str(f)) and f.suffix.lower() not in SOLO_CODICE:
            p = Path(d.locate_file(f))
            if p.is_file():
                testi.append((str(f).replace("\\", "/"), p.read_text(encoding="utf-8", errors="replace").strip()))
    return dichiarata, testi


def python():
    for base in (Path(sys.base_prefix), Path(sys.base_prefix) / "lib" / f"python{sys.version_info[0]}.{sys.version_info[1]}"):
        for nome in ("LICENSE.txt", "LICENSE"):
            if (base / nome).is_file():
                return (base / nome).read_text(encoding="utf-8", errors="replace").strip()
    import site   # noqa: F401 - definisce «license»
    return "Python Software Foundation License: https://docs.python.org/3/license.html"


def componi():
    requisiti = [r for r in (RADICE / "requisiti.txt").read_text(encoding="utf-8").splitlines() if r.strip() and r[0] != "#"]
    riga = "=" * 78
    parti = ["CineFresh usa i componenti elencati qui sotto, ognuno con la propria licenza.\n"
             "CineFresh uses the components listed below, each under its own license.\n",
             f"{riga}\nPython {sys.version.split()[0]}\n{riga}\n{python()}\n"]
    mancanti = []
    for d in pacchetti(requisiti):
        dichiarata, testi = licenza(d)
        nome = f"{d.metadata['Name']} {d.version}"
        if not dichiarata and not testi:
            mancanti.append(nome)
        sito = d.metadata.get("Home-page") or next((u.split(",", 1)[1].strip() for u in d.metadata.get_all("Project-URL") or []), "")
        parti.append(f"{riga}\n{nome}\nLicenza / License: {dichiarata or 'vedi testo'}\n{sito}\n{riga}\n"
                     + "\n\n".join(f"[{f}]\n{t}" for f, t in testi) + "\n")
    if mancanti:
        raise SystemExit("Licenza non trovata per: " + ", ".join(mancanti))
    parti.append(f"{riga}\nhls.js (Apache-2.0)\n{riga}\n"
                 + (RADICE / "ui_web" / "vendor" / "LICENSE-hls.js.txt").read_text(encoding="utf-8").strip() + "\n")
    from scarica_ffmpeg import NOTA
    parti.append(f"{riga}\nFFmpeg (GPL-3.0)\n{riga}\n{NOTA}Testo completo / Full text: ffmpeg\\LICENZA_FFMPEG.txt\n")
    return "\n".join(parti)


if __name__ == "__main__":
    uscita = Path(sys.argv[1])
    uscita.parent.mkdir(parents=True, exist_ok=True)
    uscita.write_text(componi(), encoding="utf-8-sig", newline="\r\n")
    print(f"Licenze scritte in {uscita} ({uscita.stat().st_size // 1024} kB)")
