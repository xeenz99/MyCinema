"""Controllo automatico del programma vero (solo con MYCINEMA_FOTO=cartella, su GitHub e nell'installer).

Avvia MyCinema, apre la sua finestra, chiede ogni pagina al server e chiude. Controlla anche che il processo principale
non mostri mai una finestra propria: l'unica grafica è quella web. Errori in errori.txt, fasi in fasi.txt."""
import json
import os
import sys
import tempfile
import threading
import time
import traceback
import urllib.parse
import urllib.request

PAGINE = ("statistiche", "raccolta", "controllo", "attivita", "telefono_web", "impostazioni", "da_recuperare", "uscite",
          "consigliati", "notifiche", "lavori", "pulizia", "aggiornamento", "avvisi")
ATTESA_FINESTRA_S = 60


def finestre_visibili(pid):
    """Finestre visibili del processo come (titolo, larghezza, altezza); vuoto fuori da Windows."""
    if os.name != "nt":
        return []
    import ctypes as c
    from ctypes import wintypes as w
    u, trovate = c.WinDLL("user32"), []
    # Senza i tipi gli handle a 64 bit verrebbero troncati.
    u.IsWindowVisible.argtypes = [w.HWND]
    u.GetWindowThreadProcessId.argtypes = [w.HWND, c.POINTER(w.DWORD)]
    u.GetWindowRect.argtypes = [w.HWND, c.POINTER(w.RECT)]
    u.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, c.c_int]
    tipo = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    u.EnumWindows.argtypes = [tipo, w.LPARAM]

    def una(h, _):
        suo, r, titolo = w.DWORD(), w.RECT(), c.create_unicode_buffer(200)
        u.GetWindowThreadProcessId(h, c.byref(suo))
        if suo.value == pid and u.IsWindowVisible(h) and u.GetWindowRect(h, c.byref(r)):
            u.GetWindowTextW(h, titolo, len(titolo))
            if r.right > r.left and r.bottom > r.top:
                trovate.append((titolo.value, r.right - r.left, r.bottom - r.top))
        return True
    u.EnumWindows(tipo(una), 0)
    return trovate


class Sentinella:
    """Dal primo istante guarda se compare, anche per un attimo, una finestra del processo principale."""

    def __init__(self, leggi=finestre_visibili):
        self.viste, self.giri, self.errore, self._leggi, self._stop = set(), 0, None, leggi, threading.Event()
        self._filo = threading.Thread(target=self._guarda, name="sentinella-finestre", daemon=True)

    def avvia(self):
        self._filo.start()
        return self

    def _guarda(self):
        try:
            while not self._stop.is_set():
                self.viste.update(self._leggi(os.getpid()))
                self.giri += 1
                self._stop.wait(0.02)
        except Exception as exc:   # una sentinella cieca non deve sembrare un esito buono
            self.errore = exc

    def ferma(self):
        self._stop.set()
        self._filo.join(5)
        if self.errore:
            raise RuntimeError(f"controllo delle finestre non riuscito: {self.errore!r}")
        if not self.giri:
            raise RuntimeError("controllo delle finestre mai eseguito")
        return sorted(self.viste)


def _libreria_demo(app):
    """Una libreria finta con episodi visti: la Home deve leggerla e mostrarla."""
    from core import impostazioni, visti
    from core.compiti import archivio
    d = tempfile.mkdtemp(prefix="serie_prova_")
    for rel in ("Breaking Bad/Stagione 01/Breaking Bad - S01E01.mkv", "Breaking Bad/Stagione 01/Breaking Bad - S01E02.mkv",
                "Dark/Stagione 01/Dark - S01E01.mp4", "Inception (2010).mkv"):
        p = os.path.join(d, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(b"0" * 1024)
    impostazioni.imposta("cartella_media", d)
    visti.segna("Breaking Bad", 1, 1, True)
    arc = archivio(app)
    arc._leggi_jellyfin = lambda: 0
    app.after(0, arc.carica)
    fine = time.monotonic() + 120
    while time.monotonic() < fine and (arc.in_corso or not arc.analisi):
        time.sleep(0.5)
    nomi = {s["nome"] for s in arc.analisi or []}
    if not {"Breaking Bad", "Dark"} <= nomi or len(arc.film) != 1:
        raise RuntimeError(f"libreria di prova non letta: serie {sorted(nomi)}, film {len(arc.film)} {arc.errore}")


def avvia(app, cartella, sentinella):
    """Chiamata dal programma appena partito; il lavoro è in un thread, la chiusura passa dal percorso normale."""
    os.makedirs(cartella, exist_ok=True)
    errori = []

    def scrivi(nome, testo, modo="a"):
        with open(os.path.join(cartella, nome), modo, encoding="utf-8") as f:
            f.write(testo)

    def fase(nome):   # nomi fissi: mai percorsi, titoli o chiavi
        scrivi("fasi.txt", f"{time.strftime('%H:%M:%S')} {nome}\n")

    def segnala(*exc):
        errori.append(exc)
        scrivi("errori.txt", "".join(traceback.format_exception(*(exc or sys.exc_info()))) + "\n")
    app.report_callback_exception = segnala

    def chiedi(percorso, **q):
        base = urllib.parse.urlsplit(app.ui.indirizzo.split("#")[0])
        chiave = urllib.parse.parse_qs(base.query)["t"][0]
        url = f"{base.scheme}://{base.netloc}{percorso}?" + urllib.parse.urlencode(dict(q, t=chiave))
        with urllib.request.urlopen(url, timeout=90) as r:
            return r.read()

    def prova(nome, fn):
        fase(f"{nome}:start")
        try:
            fn()
            fase(f"{nome}:ok")
        except Exception:
            segnala(*sys.exc_info())
            fase(f"{nome}:errore")

    def pagina(nome):
        dati = json.loads(chiedi("/api/pagina", nome=nome))
        if not isinstance(dati, dict) or dati.get("errore"):
            raise RuntimeError(f"pagina {nome}: {dati.get('errore') if isinstance(dati, dict) else 'risposta non valida'}")
        scrivi(f"pagina_{nome}.json", json.dumps(sorted(dati)), "w")

    def file_web():
        for percorso, segno in (("/", b"app.js"), ("/app.js", b"function "), ("/pagine.js", b"P."), ("/app.css", b".player-")):
            if segno not in chiedi(percorso):
                raise RuntimeError(f"file della grafica mancante: {percorso}")

    def finestra():
        app.after(0, app.mostra)
        fine = time.monotonic() + ATTESA_FINESTRA_S
        while time.monotonic() < fine:
            processo = app.ui.finestra
            if processo is not None and processo.poll() is not None:
                raise RuntimeError(f"la finestra si è chiusa da sola ({processo.returncode})")
            if processo is not None and any(t == "MyCinema" and la > 300 for t, la, _ in finestre_visibili(processo.pid)):
                break
            time.sleep(0.5)
        else:
            raise RuntimeError("la finestra di MyCinema non è comparsa")
        time.sleep(8)
        from PIL import ImageGrab
        ImageGrab.grab(all_screens=True).save(os.path.join(cartella, "finestra.png"))

    def lavora():
        prova("file_web", file_web)
        if os.name == "nt":
            prova("finestra", finestra)
        if not os.environ.get("MYCINEMA_FOTO_RAPIDO"):
            prova("libreria_demo", lambda: _libreria_demo(app))
        prova("home", lambda: json.loads(chiedi("/api/home")))
        for nome in PAGINE:
            prova(nome, lambda nome=nome: pagina(nome))

        def una_sola_grafica():
            viste = sentinella.ferma()
            if viste:
                raise RuntimeError(f"il programma ha mostrato finestre proprie: {viste}")
        prova("una_sola_grafica", una_sola_grafica)
        app.after(0, chiudi)

    def chiudi():
        # Un lavoro può essere ancora attivo al primo tentativo: riprovo finché l'arresto protetto riesce.
        fase("shutdown:start")
        if app._ferma_lavori():
            fase("shutdown:ok")
            if app.icona:
                app.icona.chiudi()
            app.destroy()
            return
        import tkinter as tk
        tk.Misc.after(app, 1000, chiudi)   # App.after rifiuta giustamente i comandi dopo lo stop
    app.after(3000, lambda: threading.Thread(target=lavora, name="giro-di-prova", daemon=True).start())
