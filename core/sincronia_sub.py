"""Sottotitoli fuori sincrono: li riallinea al parlato del video.

Come funziona: dall'audio ricavo quando qualcuno parla (ogni 10 ms), dai sottotitoli quando c'è una battuta a
schermo; poi cerco lo spostamento (fino a ±2 minuti) per cui le due cose combaciano di più. Provo anche i casi
tipici di velocità diversa (25 contro 23,976 fotogrammi al secondo, i DVD europei). Se il risultato non è
abbastanza sicuro non tocco niente. Il file originale resta accanto come «.srt.bak».
"""

import os
import re
import subprocess
import threading
import time

import numpy as np

from core import file_sottotitoli

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PASSO = 0.01            # 10 ms
FREQ = 8000             # l'audio per il confronto: 8 kHz, mono
MAX_SPOSTAMENTO = 120   # secondi
RAPPORTI = [1.0, 25 / 23.976, 23.976 / 25, 25 / 24, 24 / 25]
RE_TEMPO = re.compile(r"(\d+):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->\s*(\d+):(\d{2}):(\d{2})[,.](\d{1,3})")


# --------------------------------------------------------------------------- SRT
def leggi_srt(percorso):
    for codifica in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            with open(percorso, encoding=codifica) as f:
                testo = f.read()
            break
        except UnicodeDecodeError:
            continue
    blocchi = []
    for b in re.split(r"\n\s*\n", testo.replace("\r\n", "\n").strip()):
        righe = b.split("\n")
        for i, r in enumerate(righe):
            m = RE_TEMPO.search(r)
            if m:
                g = [int(x) for x in m.groups()]
                inizio = g[0] * 3600 + g[1] * 60 + g[2] + int(m.group(4).ljust(3, "0")) / 1000
                fine = g[4] * 3600 + g[5] * 60 + g[6] + int(m.group(8).ljust(3, "0")) / 1000
                blocchi.append([inizio, fine, "\n".join(righe[i + 1:])])
                break
    return blocchi


def _tempo(s):
    s = max(s, 0)
    ms = int(round(s * 1000))
    h, ms = divmod(ms, 3600_000)
    m, ms = divmod(ms, 60_000)
    sec, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"


_IDENTITA_CORRENTE = object()


def scrivi_srt(percorso, blocchi, *, attesa=_IDENTITA_CORRENTE, backup=False):
    if attesa is _IDENTITA_CORRENTE:
        attesa = file_sottotitoli.identita(percorso)
    righe = (f"{i}\n{_tempo(a)} --> {_tempo(b)}\n{t}\n\n" for i, (a, b, t) in enumerate(blocchi, 1))
    file_sottotitoli.pubblica(percorso, righe, attesa, backup=backup)


# --------------------------------------------------------------------------- segnali
def parlato(video, ffmpeg, stop=None, timeout=4 * 60 * 60):
    """Estrae l'audio, interrompendo FFmpeg alla chiusura o dopo il limite massimo."""
    cmd = [ffmpeg, "-v", "error", "-i", video, "-map", "0:a:0", "-ac", "1", "-ar", str(FREQ), "-af",
           "highpass=f=200,lowpass=f=3500", "-f", "s16le", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
    fine = threading.Event()
    motivo = {"valore": None}
    scadenza = time.monotonic() + timeout

    def sorveglia():
        while not fine.wait(0.1):
            if stop is not None and stop.is_set():
                motivo["valore"] = "interrotto"
            elif time.monotonic() >= scadenza:
                motivo["valore"] = "timeout"
            elif p.poll() is None:
                continue
            else:
                return
            try:
                p.terminate()
                p.wait(timeout=2)
            except Exception:
                try:
                    p.kill()
                    p.wait(timeout=2)
                except Exception:
                    pass
            return

    guardiano = threading.Thread(target=sorveglia, name="ffmpeg-sottotitoli-stop", daemon=True)
    guardiano.start()
    campioni = int(FREQ * PASSO)
    energie = []
    resto = b""
    try:
        while True:
            if stop is not None and stop.is_set():
                motivo["valore"] = "interrotto"
                break
            pezzo = p.stdout.read(campioni * 2 * 6000)  # circa 1 minuto alla volta
            if not pezzo:
                break
            pezzo = resto + pezzo
            n = len(pezzo) // (campioni * 2)
            resto = pezzo[n * campioni * 2:]
            a = np.frombuffer(pezzo[:n * campioni * 2], dtype=np.int16).astype(np.float32).reshape(n, campioni)
            energie.append(np.sqrt((a * a).mean(axis=1)) + 1e-3)
    finally:
        if motivo["valore"] or (stop is not None and stop.is_set()):
            try:
                p.terminate()
            except Exception:
                pass
        fine.set()
        guardiano.join(timeout=2)
        if p.poll() is None:
            try:
                p.kill()
                p.wait(timeout=2)
            except Exception:
                pass
        if p.stdout:
            try:
                p.stdout.close()
            except OSError:
                pass
    if motivo["valore"] == "interrotto" or (stop is not None and stop.is_set()):
        raise InterruptedError("Allineamento sottotitoli interrotto.")
    if motivo["valore"] == "timeout":
        raise TimeoutError("FFmpeg ha superato il tempo massimo per leggere l'audio.")
    if p.returncode not in (0, None):
        raise RuntimeError("FFmpeg non è riuscito a leggere l'audio del video.")
    if not energie:
        raise RuntimeError("non riesco a leggere l'audio del video")
    e = 20 * np.log10(np.concatenate(energie))
    soglia = np.percentile(e, 35) + 6
    v = (e > soglia).astype(np.float32)
    k = np.ones(31, np.float32)
    return (np.convolve(v, k, "same") > 0).astype(np.float32)
def battute(blocchi, lunghezza, rapporto=1.0, spostamento=0.0):
    s = np.zeros(lunghezza, np.float32)
    for a, b, _ in blocchi:
        i, j = int((a * rapporto + spostamento) / PASSO), int((b * rapporto + spostamento) / PASSO)
        i, j = max(i, 0), min(j, lunghezza)
        if j > i:
            s[i:j] = 1
    return s


def _correlazione(x, y, max_lag):
    """Spostamento (in passi) di y che lo fa combaciare meglio con x, e il punteggio normalizzato."""
    n = 1 << int(np.ceil(np.log2(len(x) + len(y))))
    xs, ys = x - x.mean(), y - y.mean()
    c = np.fft.irfft(np.fft.rfft(xs, n) * np.conj(np.fft.rfft(ys, n)), n)
    if max_lag == 0:
        lags, indici = c[:1], np.array([0])
    else:
        lags = np.concatenate([c[:max_lag + 1], c[-max_lag:]])
        indici = np.concatenate([np.arange(0, max_lag + 1), np.arange(-max_lag, 0)])
    k = int(np.argmax(lags))
    norma = np.sqrt((xs * xs).sum() * (ys * ys).sum()) or 1
    return int(indici[k]), float(lags[k] / norma), float(np.median(np.abs(lags)) / norma)


# --------------------------------------------------------------------------- allineamento
def calcola(video, srt, ffmpeg, stop=None, timeout=4 * 60 * 60):
    """{"spostamento": secondi, "rapporto": r, "punteggio", "sicuro": bool}"""
    blocchi = leggi_srt(srt)
    if len(blocchi) < 10:
        raise RuntimeError("sottotitolo troppo corto per allinearlo")
    v = parlato(video, ffmpeg, stop=stop, timeout=timeout)
    migliore = None
    for r in RAPPORTI:
        s = battute(blocchi, len(v), r)
        lag, punti, rumore = _correlazione(v, s, int(MAX_SPOSTAMENTO / PASSO))
        if migliore is None or punti > migliore["punteggio"]:
            migliore = {"spostamento": lag * PASSO, "rapporto": r, "punteggio": punti, "rumore": rumore}
    base = _correlazione(v, battute(blocchi, len(v)), 0)[1]   # com'è adesso, senza toccare niente
    migliore["prima"] = base
    # sicuro se il picco spicca sul resto e migliora davvero rispetto a com'era
    migliore["sicuro"] = migliore["punteggio"] > 3 * max(migliore["rumore"], 1e-6) and \
        migliore["punteggio"] > base * 1.05
    return migliore


def sincronizza(video, srt, ffmpeg, forza=False, stop=None, timeout=4 * 60 * 60):
    """Riallinea il sottotitolo. Restituisce una frase su cosa ha fatto."""
    attesa = file_sottotitoli.identita(srt)
    r = calcola(video, srt, ffmpeg, stop=stop, timeout=timeout)
    if abs(r["spostamento"]) < 0.15 and r["rapporto"] == 1.0:
        return "già in sincrono"
    if not r["sicuro"] and not forza:
        return "non sono sicuro dello spostamento: lasciato com'era"
    blocchi = leggi_srt(srt)
    nuovi = [[a * r["rapporto"] + r["spostamento"], b * r["rapporto"] + r["spostamento"], t] for a, b, t in blocchi]
    nuovi = [b for b in nuovi if b[1] > 0]
    scrivi_srt(srt, nuovi, attesa=attesa, backup=True)
    testo = f"spostato di {r['spostamento']:+.2f} s"
    if r["rapporto"] != 1.0:
        testo += " e corretta la velocità (25/23,976 fps)"
    return testo
