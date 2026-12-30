"""Downloads the FFmpeg of the installer: one pinned build, checked before use. Usage: python strumenti/scarica_ffmpeg.py FOLDER

The build is the one made by the Jellyfin project because it converts HDR on NVIDIA cards; it is a separate program (GPL v3),
Jellyfin itself is not needed. To change it: version, SHA-256, then the video tests and a check on a real graphics card."""
import hashlib
import io
import sys
import urllib.request
import zipfile
from pathlib import Path

VERSIONE = "8.1.4-1"
SHA256 = "df860b3624794a7b96ceed0010d5929a5a9074172a0ba1d81ba32ee172ba7439"
NOME = f"jellyfin-ffmpeg_{VERSIONE}_portable_win64-clang-gpl.zip"
SORGENTI = f"https://github.com/jellyfin/jellyfin-ffmpeg/tree/v{VERSIONE}"
INDIRIZZO = f"https://github.com/jellyfin/jellyfin-ffmpeg/releases/download/v{VERSIONE}/{NOME}"
NOTA = f"""FFmpeg {VERSIONE}, https://ffmpeg.org
CineFresh lo usa come programma separato per leggere e preparare i video. Licenza GNU GPL versione 3.
CineFresh uses it as a separate program to read and prepare videos. GNU GPL version 3 license.
Codice sorgente / Source code: {SORGENTI}
"""


def principale(cartella):
    with urllib.request.urlopen(INDIRIZZO, timeout=120) as r:
        dati = r.read()
    impronta = hashlib.sha256(dati).hexdigest()
    if impronta != SHA256:
        raise SystemExit(f"FFmpeg diverso da quello atteso: {impronta}")
    cartella = Path(cartella)
    cartella.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(dati)) as z:
        voci = {Path(n).name.lower(): n for n in z.namelist() if not n.endswith("/")}
        print("\n".join(sorted(voci.values())))
        for nome in ("ffmpeg.exe", "ffprobe.exe"):
            (cartella / nome).write_bytes(z.read(voci[nome]))
        testo = next((z.read(n).decode("utf-8", "replace") for k, n in voci.items() if k.startswith(("license", "copying"))), "")
    (cartella / "LICENZA_FFMPEG.txt").write_text(NOTA + "\n" + (testo or "https://www.gnu.org/licenses/gpl-3.0.txt") + "\n", encoding="utf-8")
    print(f"FFmpeg {VERSIONE}: {len(dati) >> 20} MB, verificato")


if __name__ == "__main__":
    principale(sys.argv[1])
