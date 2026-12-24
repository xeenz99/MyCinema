"""The iPhone app in Apple's simulator with the real PC server and real files. Runs only on macOS: `prova_iphone.py <pictures>`."""
import os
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


def simulatore():
    """The newest iPhone among those installed."""
    import json
    tutti = json.loads(subprocess.run(["xcrun", "simctl", "list", "devices", "available", "-j"], capture_output=True, text=True, check=True).stdout)["devices"]
    scelte = [(tuple(int(x) for x in r.rsplit("iOS-", 1)[1].split("-")), d["name"], d["udid"]) for r, l in tutti.items() if "iOS-" in r for d in l if d["name"].startswith("iPhone")]
    return max(scelte)


def principale(foto):
    foto = Path(foto).resolve()
    foto.mkdir(parents=True, exist_ok=True)
    casa = Casa()
    casa.video_veri()
    casa.pc = Applicazione("telefono", MYCINEMA_PROVA_CASA=casa.casa)
    versione, nome, ident = simulatore()
    print("simulator:", nome, versione, flush=True)
    try:
        return subprocess.run(["xcodebuild", "test", "-project", str(ROOT / "ios/MyCinema.xcodeproj"), "-scheme", "MyCinema", "-destination", f"id={ident}", "-derivedDataPath", str(ROOT / "ios/build"),
                               "-quiet", "CODE_SIGNING_ALLOWED=NO"], env=dict(os.environ, TEST_RUNNER_MYCINEMA_PC="http://127.0.0.1:47672", TEST_RUNNER_MYCINEMA_FOTO=str(foto))).returncode
    finally:
        casa.pc.chiudi()


if __name__ == "__main__":
    raise SystemExit(principale(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()))
