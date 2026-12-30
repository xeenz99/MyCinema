"""Builds the Samsung TV package: CineFresh_TV_Samsung_Tizen_<version>.zip with the unsigned .wgt, the installer script and the guide.

The signature is tied to one TV and to its owner's Samsung account, so it is added on the owner's PC by INSTALLA.cmd.
Usage: python strumenti/pacchetto_tv.py [output folder]"""
import io
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = (2026, 1, 1, 0, 0, 0)   # same input, same file


def numero(versione):
    """Three increasing numbers, as Tizen wants: betas come before the final version with the same name."""
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)(?:-(beta|rc)\.(\d+))?", versione)
    a, b, c, tipo, n = m.groups()
    ultimo = 999 if tipo is None else int(n) + (900 if tipo == "rc" else 0)
    return f"{a}.{b}.{int(c) * 1000 + ultimo}"


def archivio(voci):
    dati = io.BytesIO()
    with zipfile.ZipFile(dati, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, contenuto in voci:
            info = zipfile.ZipInfo(nome, DATA)
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            z.writestr(info, contenuto)
    return dati.getvalue()


def wgt(versione):
    config = (ROOT / "tv" / "config.xml").read_text(encoding="utf-8")
    config, volte = re.subn(r'(<widget [^>]*?\sversion=")[^"]+', rf"\g<1>{numero(versione)}", config)
    if volte != 1:
        raise SystemExit("version not found in tv/config.xml")
    file = sorted(p for p in (ROOT / "tv").rglob("*") if p.is_file() and "pacchetto" not in p.relative_to(ROOT / "tv").parts)
    return archivio((p.relative_to(ROOT / "tv").as_posix(), config.encode() if p.name == "config.xml" else p.read_bytes()) for p in file)


def principale(uscita):
    versione = re.search(r'VERSIONE = "([^"]+)"', (ROOT / "core" / "versione.py").read_text(encoding="utf-8")).group(1)
    cartella = Path(uscita)
    cartella.mkdir(parents=True, exist_ok=True)
    extra = ((p.name, p.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\n", "\r\n").encode()) for p in sorted((ROOT / "tv" / "pacchetto").iterdir()))
    file = cartella / f"CineFresh_TV_Samsung_Tizen_{versione}.zip"
    file.write_bytes(archivio([("MyCinema.wgt", wgt(versione)), *extra]))
    print(file)


if __name__ == "__main__":
    principale(sys.argv[1] if len(sys.argv) > 1 else "uscita")
