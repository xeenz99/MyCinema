"""Mandatory release-APK verification using the official Android SDK apksigner."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

# Public signer fingerprint independently checked on the published beta.22 APK;
# do not derive trust from the candidate APK or the current signing keystore.
FIRMA_BETA22 = "e135c8efd6d54b0413180539bf1b1a3506c47e47b17300d20a657937ac242255"
MIN_SDK = 26
MIN_BUILD_TOOLS = (34, 0, 0)


class FirmaNonValida(Exception):
    pass


def _sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _apksigner():
    sdk = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    if not sdk:
        raise FirmaNonValida("Android SDK non disponibile")
    candidati = []
    for path in (Path(sdk) / "build-tools").glob("*"):
        if re.fullmatch(r"\d+\.\d+\.\d+", path.name):
            versione = tuple(map(int, path.name.split(".")))
            jar = path / "lib" / "apksigner.jar"
            if versione >= MIN_BUILD_TOOLS and jar.is_file():
                candidati.append((versione, jar))
    if not candidati:
        raise FirmaNonValida("apksigner ufficiale (Build Tools >= 34.0.0) non disponibile")
    java_home = os.environ.get("JAVA_HOME")
    java = str(Path(java_home) / "bin" / ("java.exe" if os.name == "nt" else "java")) if java_home else shutil.which("java")
    if not java or not Path(java).is_file():
        raise FirmaNonValida("Java non disponibile")
    return [java, "-Duser.language=en", "-Duser.country=US", "-jar", str(max(candidati)[1])]


def leggi_firma(apk):
    """Verify cryptographically before trusting any certificate output."""
    apk = Path(apk).resolve(strict=True)
    if not apk.is_file() or apk.suffix.lower() != ".apk" or not apk.stat().st_size:
        raise FirmaNonValida("APK mancante o non valido")
    prima = _sha256(apk)
    result = subprocess.run(
        [*_apksigner(), "verify", "--verbose", "--print-certs",
         "--min-sdk-version", str(MIN_SDK), str(apk)],
        capture_output=True, encoding="utf-8", errors="replace", timeout=120,
        check=False,
    )
    if result.returncode != 0:
        raise FirmaNonValida("apksigner: verifica crittografica fallita")
    signers = re.findall(r"^Number of signers:\s*(\d+)\s*$", result.stdout, re.M)
    impronte = re.findall(r"^Signer #(\d+) certificate SHA-256 digest:\s*([0-9a-fA-F]{64})\s*$",
                          result.stdout, re.M)
    print(repr(result.stdout), file=sys.stderr)
    if signers != ["1"] or len(impronte) != 1 or impronte[0][0] != "1":
        raise FirmaNonValida("apksigner: firmatario assente, multiplo o output non riconosciuto")
    if _sha256(apk) != prima:
        raise FirmaNonValida("APK modificato durante la verifica")
    return impronte[0][1].lower(), prima


def verifica(apk, attesa=FIRMA_BETA22):
    firma, digest = leggi_firma(apk)
    if firma != attesa:
        raise FirmaNonValida("Certificato APK diverso da quello atteso")
    return digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk")
    args = parser.parse_args()
    try:
        digest = verifica(args.apk)
    except (FirmaNonValida, OSError, subprocess.SubprocessError) as exc:
        # Never print apksigner raw stdout/stderr or any signing secrets.
        print(str(exc) if isinstance(exc, FirmaNonValida) else "Verifica APK non completata", file=sys.stderr)
        return 1
    print("APK verificato con apksigner, certificato beta.22 confermato; SHA-256:", digest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
