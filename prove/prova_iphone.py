"""Temporary experiment: what AVPlayer does when the pieces of a converted video arrive late."""
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
import shutil  # noqa: E402
from core import android, controllo_file, conversione  # noqa: E402

SWIFT = r'''
import AVFoundation
let url = URL(string: CommandLine.arguments[1])!, limite = Double(CommandLine.arguments[2])!
let item = AVPlayerItem(asset: AVURLAsset(url: url))
let uscita = AVPlayerItemVideoOutput(pixelBufferAttributes: nil)
item.add(uscita)
let p = AVPlayer(playerItem: item)
p.isMuted = true
p.playImmediately(atRate: 1)
let inizio = Date()
var pronto = -1.0, mosso = -1.0
while Date().timeIntervalSince(inizio) < limite {
    RunLoop.main.run(until: Date().addingTimeInterval(0.1))
    let t = Date().timeIntervalSince(inizio)
    if item.status == .readyToPlay && pronto < 0 { pronto = t }
    if CMTimeGetSeconds(p.currentTime()) > 2 && mosso < 0 { mosso = t; break }
    if item.status == .failed { break }
}
let righe = (item.errorLog()?.events ?? []).map { "\($0.errorStatusCode) \($0.errorDomain) \($0.errorComment ?? "") @\(String(format: "%.1f", $0.date?.timeIntervalSince(inizio) ?? -1))" }
let a = item.accessLog()?.events.last
print(String(format: "ready %.1f moves %.1f end %.1f status %d", pronto, mosso, Date().timeIntervalSince(inizio), item.status.rawValue), item.error.map { "\($0 as NSError)" } ?? "", "| LOG", righe, "| bytes \(a?.numberOfBytesTransferred ?? 0) bitrate \(Int(a?.observedBitrate ?? 0)) stalls \(a?.numberOfStalls ?? 0)")
'''


def principale():
    casa = tempfile.mkdtemp()
    android.cartella_dati = lambda: casa
    controllo_file._strumento = shutil.which
    testi = Path(casa, "t.srt")
    testi.write_text("".join(f"{n}\n00:00:{n:02d},000 --> 00:00:{n:02d},900\nLINE {n}\n\n" for n in range(1, 59)))
    base = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=24:d=60", "-f", "lavfi", "-i", "sine=440:d=60", "-i", str(testi)]
    subprocess.run([*base, "-map", "0:v", "-map", "1:a", "-map", "2:s", "-c:v", "ffv1", "-c:a", "flac", "-c:s", "srt", f"{casa}/ts.mkv"], check=True)
    subprocess.run([*base, "-map", "0:v", "-map", "1:a", "-c:v", "libx265", "-preset", "ultrafast", "-x265-params", "log-level=error", "-pix_fmt", "yuv420p10le", "-c:a", "ac3", "-ac", "6", f"{casa}/mp4.mkv"], check=True)
    pezzi, elenchi, teste, sub = {}, {}, {}, {}
    for nome in ("ts", "mp4"):
        f = f"{casa}/{nome}.mkv"
        v = conversione.Conversione(f, controllo_file.leggi(f), {"video": ["h264", "hevc"], "audio": ["aac", "ac3", "eac3"], "hdr": False, "apple": True})
        print(nome, v.modalita, "mp4" if v.mp4 else "ts", v.pezzi, flush=True)
        if v.mp4:
            teste[nome] = v.pezzo_mp4(None)
        pezzi[nome] = [v.pezzo_mp4(n) if v.mp4 else Path(v.pezzo(n)).read_bytes() for n in range(v.pezzi)]
        s = v.piano["sottotitoli"]
        sub[nome] = [v.testo_del_pezzo(s[0], n) for n in range(v.pezzi)] if s else []
        elenchi[nome] = (v.elenco(lambda n: f"p{n}", "i" if v.mp4 else ""), v.elenco_completo(lambda r: r or "video"), v.elenco(lambda n: f"s{n}"))
        v.chiudi()
    scenari, registro, blocco = {}, [], threading.Lock()

    class G(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.0"

        def log_message(self, *_a):
            pass

        def do_GET(self):
            _, sid, r = urlsplit(self.path).path.split("/")
            c = scenari[sid]
            c.setdefault("via", time.monotonic())
            t0 = time.monotonic() - c["via"]
            corpo, tipo, attesa = None, "application/vnd.apple.mpegurl", 0
            if r == "m": corpo = elenchi[c["v"]][1 if c.get("completo", True) else 0].encode()
            elif r == "video": corpo = elenchi[c["v"]][0].encode()
            elif r.startswith("t"): corpo = elenchi[c["v"]][2].encode()
            elif r == "i": corpo, tipo = teste[c["v"]], "video/mp4"
            elif r[0] == "s": corpo, tipo = sub[c["v"]][int(r[1:])].encode(), "text/vtt"
            else:
                n = int(r[1:])
                corpo, tipo = pezzi[c["v"]][n], "video/mp4" if c["v"] == "mp4" else "video/mp2t"
                if c.get("motore"):
                    f = conversione.PezzoInArrivo(c["motore"], n)
                    self.send_response(200); self.send_header("Content-Type", tipo); self.end_headers()
                    esito, tot = "ok", 0
                    try:
                        while b := f.read(65536):
                            self.wfile.write(b); tot += len(b)
                    except OSError as exc:
                        esito = type(exc).__name__
                    f.close()
                    with blocco:
                        c.setdefault("richieste", []).append(f"{r}:{t0:.1f}-{time.monotonic() - c['via']:.1f} {tot} {esito}")
                    return
                attesa = max(0, c.get("parte", 0) + (n + 1) * c.get("ogni", 0) - t0)
                if c.get("buco") and n == (2 if c["v"] == "mp4" else 3): attesa = c["buco"]
            if c.get("dichiara") and r in ("video", "m") or r[0] == "t": corpo = re.sub(rb"TARGETDURATION:\d+", b"TARGETDURATION:%d" % c.get("dichiara", 4), corpo)
            esito = "ok"
            try:
                self.send_response(200); self.send_header("Content-Type", tipo); self.end_headers()
                fine = time.monotonic() + attesa
                while time.monotonic() < fine:
                    time.sleep(min(c.get("passo", 1), max(0, fine - time.monotonic())))
                    if time.monotonic() < fine and c.get("riempi", True):
                        self.wfile.write(b"\0\0\0\x08free" if tipo == "video/mp4" else (b"\x47\x1f\xff\x10" + b"\xff" * 184) * c.get("quanti", 1))
                self.wfile.write(corpo)
            except OSError as exc:
                esito = type(exc).__name__
            with blocco:
                c.setdefault("richieste", []).append(f"{r}:{t0:.1f}-{time.monotonic() - c['via']:.1f}{'' if esito == 'ok' else ' ' + esito}")
    http = ThreadingHTTPServer(("127.0.0.1", 0), G)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    Path(casa, "p.swift").write_text(SWIFT)
    subprocess.run(["swiftc", "-O", f"{casa}/p.swift", "-o", f"{casa}/p"], check=True)
    sdk = subprocess.run(["xcrun", "--sdk", "iphonesimulator", "--show-sdk-path"], capture_output=True, text=True).stdout.strip()
    subprocess.run(["xcrun", "--sdk", "iphonesimulator", "swiftc", "-O", "-target", "x86_64-apple-ios17.0-simulator", "-sdk", sdk, f"{casa}/p.swift", "-o", f"{casa}/ps"], check=True)
    d = json.loads(subprocess.run(["xcrun", "simctl", "list", "devices", "available", "-j"], capture_output=True, text=True).stdout)["devices"]
    udid = [x["udid"] for k, l in sorted(d.items()) if "iOS" in k for x in l if x["name"] == "iPhone 17 Pro"][-1]
    subprocess.run(["xcrun", "simctl", "bootstatus", udid, "-b"], stdout=subprocess.DEVNULL)
    n = 0

    def prova(nome, dove="sim", **c):
        nonlocal n
        n += 1
        sid = str(n)
        scenari[sid] = c
        if c.get("vivo"):
            f = f"{casa}/{c['v']}.mkv"
            c["motore"] = conversione.Conversione(f, controllo_file.leggi(f), {"video": ["h264", "hevc"], "audio": ["aac", "ac3", "eac3"], "hdr": False, "apple": True})
        url = f"http://127.0.0.1:{http.server_address[1]}/{sid}/m"
        comando = [f"{casa}/p", url, "45"] if dove == "mac" else ["xcrun", "simctl", "spawn", udid, f"{casa}/ps", url, "45"]
        carico = [subprocess.Popen(["yes"], stdout=subprocess.DEVNULL) for _ in range(c.get("carico", 0))]
        try:
            testo = subprocess.run(comando, capture_output=True, text=True, timeout=120)
            testo = (testo.stdout + testo.stderr).strip()
        except subprocess.TimeoutExpired:
            testo = "TIMEOUT"
        for x in carico:
            x.kill()
        if c.get("motore"):
            c["motore"].chiudi()
        print("ESITO", dove, nome, "=>", testo[:900], "\n      ", c.get("richieste", [])[:20], flush=True)
    prova("riscaldamento", v="ts")
    prova("riscaldamento", v="ts")
    for t in (4, 8, 12, 20):
        for q in (0, 3, 5, 7):
            prova(f"durata dichiarata {t}, uno ogni {q}", v="ts", ogni=q, dichiara=t)
    for t in (4, 12):
        for q in (5, 9, 14):
            prova(f"durata dichiarata {t}, buco di {q} al quarto pezzo", v="ts", buco=q, dichiara=t)
            prova(f"mp4 durata dichiarata {t}, buco di {q} al terzo pezzo", v="mp4", buco=q, dichiara=max(t, 11))


principale()
