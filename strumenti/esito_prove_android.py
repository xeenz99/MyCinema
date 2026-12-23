"""Riassume nel registro della CI le prove dell'app Android e, se richiesto, le schermate disegnate (base64)."""
import base64
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "android" / "app" / "build"


def telefono(cartella):
    """Emulated phone screenshots, halved: the log keeps them readable and light."""
    import io
    from PIL import Image
    for f in sorted(Path(cartella).glob("*.png")):
        try:
            i = Image.open(f).convert("RGB")
        except OSError:
            continue
        b = io.BytesIO()
        i.resize((i.width // 2, i.height // 2)).save(b, "JPEG", quality=70)
        print(f"IMMAGINE tel-{f.stem}.jpg {base64.b64encode(b.getvalue()).decode()}")


def principale():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) > 1:
        return telefono(sys.argv[1])
    fatte = 0
    for f in sorted((APP / "test-results" / "testDebugUnitTest").glob("*.xml")):
        for caso in ET.parse(f).getroot().iter("testcase"):
            fatte += 1
            for g in (*caso.findall("failure"), *caso.findall("error")):
                print("FALLITA", caso.get("classname"), caso.get("name"), "\n", "\n".join((g.text or "").splitlines()[:14]))
    print("Prove eseguite:", fatte)
    if os.environ.get("IMMAGINI") == "true":
        for f in sorted((APP / "schermate").glob("*.png")):
            print(f"IMMAGINE {f.name} {base64.b64encode(f.read_bytes()).decode()}")


if __name__ == "__main__":
    principale()
