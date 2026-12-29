"""The iPhone app in Apple's simulator with the real PC server and real files. Runs only on macOS: `prova_iphone.py <pictures>`."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "prove")]
from esplora_app import Applicazione   # noqa: E402
from prova_telefono_android import Prova   # noqa: E402


class Casa(Prova):
    """Only the videos and the PC of the phone test, without its phone."""
    def __init__(self):   # noqa: the parent would look for a phone
        self.casa, self.pc = tempfile.mkdtemp(), None

    def video_veri(self):
        super().video_veri()
        # What most good copies are today: HEVC and surround sound. It must reach the phone without encoding again.
        # Twelve pictures a second: the refused one is then converted for real, and this computer at 24 did it at half the speed of the
        # film (CI 52625423641, a piece of 4 s in more than 7): no player can follow that, and it is not what the test is about.
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=12:d=60", "-f", "lavfi", "-i", "sine=440:d=60", "-c:v", "libx265", "-preset", "ultrafast", "-x265-params", "log-level=error:keyint=125",
                        "-pix_fmt", "yuv420p10le", "-c:a", "ac3", "-ac", "6", str(Path(self.casa, "libreria", "Film", "Blade Runner 2049 (2017).mkv"))], check=True)


def simulatore():
    """The newest iPhone among those installed."""
    tutti = json.loads(subprocess.run(["xcrun", "simctl", "list", "devices", "available", "-j"], capture_output=True, text=True, check=True).stdout)["devices"]
    scelte = [(tuple(int(x) for x in r.rsplit("iOS-", 1)[1].split("-")), d["name"], d["udid"]) for r, l in tutti.items() if "iOS-" in r for d in l if d["name"].startswith("iPhone")]
    return max(scelte, key=lambda s: (s[0], int((re.match(r"iPhone (\d+)", s[1]) or [0, 0])[1])))


def racconta(esito):
    """One line per test, and why the failed ones failed: xcodebuild says neither."""
    d = json.loads(subprocess.run(["xcrun", "xcresulttool", "get", "test-results", "tests", "--path", esito], capture_output=True, text=True).stdout or "{}")

    def scendi(n, dentro=""):
        if n.get("nodeType") == "Test Case":
            print("TEST", n.get("result"), n.get("name"), n.get("duration", ""), flush=True)
        if n.get("nodeType") == "Failure Message":
            print("WHY", dentro, n.get("name"), flush=True)
        for x in n.get("children") or []:
            scendi(x, n.get("name", ""))
    for n in d.get("testNodes") or []:
        scendi(n)


def principale(foto):
    foto = Path(foto).resolve()
    foto.mkdir(parents=True, exist_ok=True)
    casa = Casa()
    casa.video_veri()
    casa.pc = Applicazione("telefono", MYCINEMA_PROVA_CASA=casa.casa, MYCINEMA_PROVA_REGISTRO="1")
    versione, nome, ident = simulatore()
    print("simulator:", nome, versione, flush=True)
    try:
        esito = str(ROOT / "ios/build/esito.xcresult")
        shutil.rmtree(esito, ignore_errors=True)
        r = subprocess.run(["xcodebuild", "test", "-project", str(ROOT / "ios/MyCinema.xcodeproj"), "-scheme", "MyCinema", "-destination", f"id={ident}", "-derivedDataPath", str(ROOT / "ios/build"),
                               "-resultBundlePath", esito, "-quiet", "CODE_SIGNING_ALLOWED=NO"], env=dict(os.environ, TEST_RUNNER_MYCINEMA_PC="http://127.0.0.1:47672", TEST_RUNNER_MYCINEMA_FOTO=str(foto))).returncode
        racconta(esito)
        if r:
            casa.pc.registro.seek(0)
            print("SERVER", *casa.pc.registro.read().splitlines()[-120:], sep="\nSERVER ", flush=True)
        return r
    finally:
        casa.pc.chiudi()


if __name__ == "__main__":
    raise SystemExit(principale(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()))
