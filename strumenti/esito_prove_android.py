"""Riassume nel registro della CI le prove dell'app Android e, se richiesto, le schermate disegnate (base64)."""
import base64
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "android" / "app" / "build"


def principale():
    sys.stdout.reconfigure(encoding="utf-8")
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
