"""Sezione «Film e serie»: libreria con episodi mancanti, uscite, consigli."""

import datetime as dt
import collections
import json
import logging
import os
import threading
import time
import webbrowser
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image

from core import catalogo, ciclo_vita, impostazioni, lingua, media, sincronizza, tmdb
from ui import tema
from ui.tema import (ACC, BAD, CARD, CARD2, CINEMA, CINEMA_H, CINEMA_SEL, DIM, LINE2, TXT, WARN, bottone, campo, card,
                     etichetta, font, intestazione, pillola, sezione, vuoto)

APP = "MyCinema"


def _programma_pagina(widget, app, funzione):
    """Accoda un aggiornamento UI solo finché app e pagina sono ancora attive."""
    stop = getattr(app, "_chiusura", None)
    if stop is None:
        return None
    return ciclo_vita.programma(widget, stop, 0, funzione)


def bottone_c(master, testo, cmd, **kw):
    """Pulsante principale nel colore di Cinema."""
    if kw.get("stile") in (None, "primario") and kw.get("primario", True):
        kw["colori"] = dict(fg_color=CINEMA, hover_color=CINEMA_H)
    return bottone(master, testo, cmd, **kw)


def svuota(w):
    for c in w.winfo_children():
        c.destroy()


def cartella_media():
    c = impostazioni.carica().get("cartella_media") or sincronizza.carica_impostazioni().get("cartella_pc", "")
    return c


def data_it(d):
    return d.strftime("%d/%m/%Y") if d else "data da definire"


def fra_giorni(d):
    if not d:
        return ""
    n = (d - dt.date.today()).days
    return "oggi" if n == 0 else "domani" if n == 1 else f"tra {n} giorni" if n > 1 else \
        "ieri" if n == -1 else f"{-n} giorni fa"


class Archivio:
    """Dati della libreria condivisi dalle pagine (calcolati una volta, aggiornati a richiesta)."""

    def __init__(self, app):
        self.app = app
        self.analisi, self.film, self.quando = None, [], None
        self.in_corso = False
        self.ascoltatori = []
        self.attivita = None   # da Jellyfin: {"visti", "continua", "prossimi"}
        self.fase = ""         # cosa sta facendo adesso la lettura (per la schermata d'attesa)
        self.errore = ""       # perché l'ultima lettura non è riuscita ("" se va tutto bene)
        self.iniziata = 0       # quando è partita l'ultima lettura
        self.ultimo_tentativo = 0
        self.revisione_visione = max(getattr(self, 'revisione_visione', 0) + 1, time.monotonic_ns())
        self._blocco_aggiorna_visti = threading.Lock()
        self._ultimo_aggiorna_visti = -float('inf')

    def carica(self, forza=False):
        stop = getattr(self.app, "_chiusura", None)
        if stop is not None and stop.is_set():
            return
        cartella = cartella_media()
        if self.in_corso:
            # una lettura è già in corso (es. subito dopo la pulizia automatica): ne faccio un'altra appena
            # finisce, altrimenti un file appena cancellato resterebbe in libreria fino al giro successivo
            self.ancora = True
            return
        if not cartella or not os.path.isdir(cartella):
            self.errore = (f"La cartella della libreria non si apre: {cartella}. Se è su un disco esterno o di rete, "
                           "controlla che sia collegato.") if cartella else ""
            self.ultimo_tentativo = time.time()
            for fn in list(self.ascoltatori):
                fn()
            return
        self.in_corso = True
        self.errore = ""
        self.iniziata = self.ultimo_tentativo = time.time()
        self.fase = "Leggo cosa hai guardato su Jellyfin…"
        self.app.stato("Leggo la libreria e controllo le serie online…")

        def avanz(nome, i, n):
            self.fase = f"Controllo online: {nome} ({i} di {n})"
            self.app.stato(f"Controllo online: {nome} ({i} di {n})…")

        def lavora():
            try:
                if stop is not None and stop.is_set():
                    return
                self._leggi_jellyfin()
                if stop is not None and stop.is_set():
                    return
                self.fase = "Leggo i file della cartella…"
                self.analisi, self.film = media.analizza_libreria(cartella, avanz, forza)
                if stop is not None and stop.is_set():
                    return
                self.quando = dt.datetime.now()
                self.revisione_visione = max(getattr(self, 'revisione_visione', 0) + 1, time.monotonic_ns())
                from core import da_vedere, raccolta
                try:
                    raccolta.aggiorna_completamenti_notifiche(
                        self.analisi, getattr(self.app, "_notifiche_serie", None))
                except Exception:
                    logging.exception("Raccolta: verifica completamenti notifiche")
                arrivate = da_vedere.arrivati(self.analisi, self.film)
                arrivate = raccolta.filtra_arrivi_lista(
                    arrivate, self.analisi, getattr(self.app, "_notifiche_serie", None))
                if arrivate:
                    nomi = [f"{v['nome']} S{v['stagione']:02d}E{v['episodio']:02d}" if v["tipo"] == "episodio"
                            else v["nome"] for v in arrivate]
                    self.app.after(0, lambda: self.app.notifica(
                        "Arrivati dalla tua lista", ", ".join(nomi[:3]) + (f" e altri {len(nomi) - 3}"
                                                                          if len(nomi) > 3 else "")))
                mancano = sum(s["mancanti"] for s in self.analisi)
                self.app.stato(f"Libreria: {len(self.analisi)} serie, {len(self.film)} film"
                               + (f", {mancano} episodi mancanti." if mancano else "."))
            except Exception as exc:
                logging.exception("libreria")
                self.errore = str(exc) or exc.__class__.__name__
                self.app.stato(f"Libreria non letta: {exc}")
            finally:
                self.in_corso = False
                self.fase = ""
                if stop is None or not stop.is_set():
                    for fn in list(self.ascoltatori):
                        self.app.after(0, fn)
                    if getattr(self, "ancora", False):
                        self.ancora = False
                        self.app.after(0, self.carica)
            if stop is None or not stop.is_set():
                controlla_pulizia(self.app)
                from core import streaming
                streaming.sincronizza_profili_non_attivi(stop=stop)
        ciclo_vita.avvia_thread(self.app, stop, lavora, nome="caricamento-libreria")


    def _leggi_jellyfin(self, solo_lettura=False):
        """Quello che hai guardato su Jellyfin: lo aggiungo ai visti del profilo originario."""
        from core import streaming, visti, profili
        contesto = profili.contesto_attivo()
        attivita = None
        try:
            attivita = streaming.attivita_jellyfin(solo_lettura=True) if solo_lettura else streaming.attivita_jellyfin()
            if contesto != profili.contesto_attivo():
                streaming.riprova_non_visti(attivita)
                return 0
            # Titoli di coda confermati anche sotto il 90% della durata.
            if not solo_lettura and attivita and streaming.visti_ai_titoli_di_coda(attivita, logging.info):
                streaming.riprova_non_visti(attivita)
                attivita = streaming.attivita_jellyfin()
            with profili.mantieni_attivo():
                if contesto != profili.contesto_attivo():
                    streaming.riprova_non_visti(attivita)
                    return 0
                if attivita is None:
                    return 0
                nuovi = visti.unisci_jellyfin(attivita)
                self.attivita = attivita
                return nuovi
        except Exception:
            streaming.riprova_non_visti(attivita)
            logging.exception("jellyfin visti")
            return 0

    def aggiorna_visti(self, sempre=False, intervallo=0):
        """Solo i visti (veloce, senza ricontrollare online). Avvisa le pagine se è cambiato qualcosa."""
        stop = getattr(self.app, "_chiusura", None)
        if (stop is not None and stop.is_set()) or self.in_corso or self.analisi is None:
            return

        if not self._blocco_aggiorna_visti.acquire(blocking=False):
            return False
        if time.monotonic() - self._ultimo_aggiorna_visti < intervallo:
            self._blocco_aggiorna_visti.release()
            return False
        self._ultimo_aggiorna_visti = time.monotonic()

        def lavora():
            blocco_player = getattr(getattr(self.app, "ui", None), "_rilettura_player_lock", None)
            preso = blocco_player is None or blocco_player.acquire(blocking=False)
            try:
                if not preso or (stop is not None and stop.is_set()):
                    return
                if intervallo:
                    lavora_davvero()
                else:
                    from core import attivita as reg
                    with reg.lavoro("Jellyfin: aggiorno i visti"):
                        lavora_davvero()
            finally:
                if preso and blocco_player is not None:
                    blocco_player.release()
                self._blocco_aggiorna_visti.release()

        def lavora_davvero():
            if stop is not None and stop.is_set():
                return
            from core import profili
            contesto = profili.contesto_attivo()
            prima = self.attivita
            nuovi = self._leggi_jellyfin(solo_lettura=True) if intervallo else self._leggi_jellyfin()
            if contesto != profili.contesto_attivo() or (stop is not None and stop.is_set()):
                return
            if nuovi:
                if intervallo:
                    self.app._pulizia_in_attesa = True
                else:
                    cancella_in_automatico(self.app, stop=stop)
            if stop is not None and stop.is_set():
                return
            if nuovi or sempre or prima != self.attivita:
                media.applica_visti(self.analisi)
                self.revisione_visione = max(getattr(self, 'revisione_visione', 0) + 1, time.monotonic_ns())
                for fn in list(self.ascoltatori):
                    if stop is None or not stop.is_set():
                        self.app.after(0, fn)
            if not intervallo and (stop is None or not stop.is_set()):
                controlla_pulizia(self.app)
        try:
            if ciclo_vita.avvia_thread(self.app, stop, lavora, nome="aggiornamento-visti") is None:
                self._blocco_aggiorna_visti.release()
                return False
        except Exception:
            self._blocco_aggiorna_visti.release()
            raise
        return True

    def segna(self, serie, st, ep, visto, tranne=None):
        """Segna a mano un episodio come visto / non visto e aggiorna le pagine (tranne quella che l'ha chiesto,
        che si aggiorna da sola senza ridisegnarsi tutta)."""
        from core import visti
        visti.segna(serie, st, ep, visto)
        visti.rifletti([{"tipo": "episodio", "serie": serie, "stagione": st, "episodio": ep}], visto)
        self.dopo_segna(tranne)

    def dopo_segna(self, tranne=None):
        if self.analisi is not None:
            media.applica_visti(self.analisi)
            self.revisione_visione = max(getattr(self, 'revisione_visione', 0) + 1, time.monotonic_ns())
        for fn in list(self.ascoltatori):
            if fn != tranne:
                fn()


def archivio(app):
    if not hasattr(app, "archivio_media"):
        app.archivio_media = Archivio(app)
    return app.archivio_media


_pool_locandine = None
_locandine_futures = set()
_locandine_mem = collections.OrderedDict()   # (url, lato) -> immagine già rimpicciolita (le ultime 300)
_blocco_loc = threading.Lock()
_blocco_pool_loc = threading.Lock()
_locandine_stop = threading.Event()


def _rimuovi_futuro_locandina(futuro):
    with _blocco_pool_loc:
        _locandine_futures.discard(futuro)


def chiudi_lavori_media(timeout=15):
    """Ferma la coda locandine e attende i download attivi entro un limite."""
    global _pool_locandine
    _locandine_stop.set()
    with _blocco_pool_loc:
        if _pool_locandine is not None:
            try:
                _pool_locandine.shutdown(wait=False, cancel_futures=True)
            except Exception:
                logging.exception("chiusura worker locandine")
                return False
        futures = tuple(_locandine_futures)
    if not futures:
        return True
    try:
        from concurrent.futures import wait
        _, pendenti = wait(futures, timeout=max(0, timeout))
        if pendenti:
            logging.error("Arresto incompleto: %d download locandine ancora attivi.", len(pendenti))
            return False
        return True
    except Exception:
        logging.exception("attesa worker locandine")
        return False


def _miniatura(url, lato, stop=None):
    """L'immagine rimpicciolita: dalla memoria, dalla miniatura salvata sul disco, o la creo una volta."""
    chiave = (url, tuple(lato))
    with _blocco_loc:
        if chiave in _locandine_mem:
            _locandine_mem.move_to_end(chiave)
            return _locandine_mem[chiave]
    p = media.locandina(url, stop=stop)
    if not p:
        return None
    mini = f"{os.path.splitext(p)[0]}_{lato[0]}x{lato[1]}.jpg"
    try:
        if os.path.exists(mini):
            im = Image.open(mini).convert("RGB")
        else:
            im = Image.open(p).convert("RGB")
            im.thumbnail(lato)
            try:
                im.save(mini, "JPEG", quality=88)
            except OSError:
                pass
    except Exception:
        return None
    with _blocco_loc:
        _locandine_mem[chiave] = im
        while len(_locandine_mem) > 300:
            _locandine_mem.popitem(last=False)
    return im


def mostra_locandina(widget, url, lato=(120, 170)):
    """Mette la locandina nell'etichetta usando una coda interrompibile alla chiusura."""
    if _locandine_stop.is_set():
        return
    with _blocco_loc:
        pronta = _locandine_mem.get((url, tuple(lato)))

    def metti(im):
        if _locandine_stop.is_set():
            return
        try:
            if widget.winfo_exists():
                ci = ctk.CTkImage(light_image=im, dark_image=im, size=im.size)
                widget.configure(image=ci, text="")
                widget._ci = ci
        except Exception:
            pass
    if pronta is not None:
        return metti(pronta)

    vivo = {"si": True}
    widget.bind("<Destroy>", lambda e: vivo.update(si=False), add="+")

    def lavora():
        if _locandine_stop.is_set() or not vivo["si"]:
            return
        im = _miniatura(url, lato, stop=_locandine_stop)
        if im is not None and vivo["si"] and not _locandine_stop.is_set():
            try:
                widget.after(0, lambda: metti(im))
            except Exception:
                pass

    # Serializza submit e shutdown: nessun worker può essere accodato dopo la chiusura.
    futuro = None
    with _blocco_pool_loc:
        if _locandine_stop.is_set():
            return
        global _pool_locandine
        if _pool_locandine is None:
            import concurrent.futures
            _pool_locandine = concurrent.futures.ThreadPoolExecutor(max_workers=3, thread_name_prefix="locandine")
        try:
            futuro = _pool_locandine.submit(lavora)
            _locandine_futures.add(futuro)
        except RuntimeError:
            if not _locandine_stop.is_set():
                logging.exception("avvio worker locandina")
    if futuro is not None:
        futuro.add_done_callback(_rimuovi_futuro_locandina)


def mostra_dove(etichetta_w, tipo, id_tmdb, prefisso="📺  "):
    """Scrive in sottofondo su quali servizi si trova il titolo in Italia (dati JustWatch via TMDB)."""
    if not id_tmdb or not tmdb.attivo():
        return

    try:
        app = etichetta_w.winfo_toplevel()
    except Exception:
        app = None

    def lavora():
        try:
            if app is not None and hasattr(app, "_chiusura") and app._chiusura.is_set():
                return
            d = tmdb.dove_guardarlo(tipo, id_tmdb)
            if app is not None and hasattr(app, "_chiusura") and app._chiusura.is_set():
                return
            tmdb.salva_cache()
        except Exception:
            return
        testo = tmdb.testo_dove(d)
        if testo and app is not None and hasattr(app, "_chiusura"):
            ciclo_vita.programma(etichetta_w, app._chiusura, 0,
                                 lambda: etichetta_w.configure(text=prefisso + testo))
        elif testo and etichetta_w.winfo_exists():
            etichetta_w.after(0, lambda: etichetta_w.configure(text=prefisso + testo)
                              if etichetta_w.winfo_exists() else None)

    if app is not None and hasattr(app, "_chiusura"):
        ciclo_vita.avvia_thread(app, app._chiusura, lavora, nome="disponibilita-streaming")
    else:
        threading.Thread(target=lavora, daemon=True).start()


def guarda_su(app, percorso, widget=None):
    """Chiede su quale app Jellyfin aperta (TV, telefono…) far partire il file e lo avvia lì."""
    from core import streaming
    if not percorso:
        return app.stato("Non hai questo file nella libreria.")
    app.stato("Cerco le app Jellyfin aperte…")

    def lavora():
        try:
            disp = streaming.dispositivi_jellyfin()
        except Exception as exc:
            return app.after(0, lambda exc=exc: messagebox.showinfo(APP, f"Jellyfin non risponde: {exc}"))
        app.after(0, lambda: _menu_dispositivi(app, disp, percorso, widget))
    ciclo_vita.avvia_thread(app, app._chiusura, lavora, nome="riproduzione-su-dispositivo")


def _menu_dispositivi(app, disp, percorso, widget):
    import tkinter as tk
    from core import streaming
    if not disp:
        return messagebox.showinfo(APP, "Nessuna app Jellyfin aperta.\n\nApri Jellyfin sulla TV o sul telefono "
                                        "(con il PC acceso) e riprova: comparirà qui.")

    def avvia(d):
        def lavora():
            try:
                streaming.riproduci_su(d["sessione"], percorso)
                app.stato(f"▶ Parte su {d['nome']}: {os.path.basename(percorso)}")
            except Exception as exc:
                app.after(0, lambda exc=exc: messagebox.showerror(APP, f"Non sono riuscito ad avviarlo: {exc}"))
        ciclo_vita.avvia_thread(app, app._chiusura, lavora, nome="avvio-su-dispositivo")
    menu = tk.Menu(app, tearoff=0)
    for d in disp:
        icona = "📺" if any(k in (d["nome"] + d["app"]).lower() for k in ("tv", "tizen", "samsung tv")) else "📱"
        extra = f"  (sta guardando: {d['sta_guardando'][:30]})" if d.get("sta_guardando") else ""
        menu.add_command(label=f"{icona}  {d['nome']}  ·  {d['app']}{extra}", command=lambda d=d: avvia(d))
    x = widget.winfo_rootx() if widget else app.winfo_pointerx()
    y = (widget.winfo_rooty() + widget.winfo_height()) if widget else app.winfo_pointery()
    menu.tk_popup(x, y)


def apri_trailer(tipo, id_tmdb, app=None):
    """Cerca il trailer (prima in italiano) e lo apre nel browser."""
    def lavora():
        try:
            url = tmdb.trailer(tipo, id_tmdb)
            tmdb.salva_cache()
        except Exception:
            url = None
        if url:
            webbrowser.open(url)
        elif app:
            app.stato("Trailer non trovato per questo titolo.")
    if app is not None and hasattr(app, "_chiusura"):
        ciclo_vita.avvia_thread(app, app._chiusura, lavora, nome="ricerca-trailer")
    else:
        threading.Thread(target=lavora, daemon=True).start()


def cartella_vuota(master, app, poi):
    f = vuoto(master, "🎬", "Scegli la cartella dei tuoi film e serie",
              "La stessa che passi al telefono va benissimo. MyCinema riconosce serie, stagioni ed episodi "
              "anche se i nomi sono disordinati.")
    b = bottone_c(f, "Scegli la cartella…", lambda: scegli_cartella(app, poi), width=200)
    b.pack(pady=12)
    return f


def scegli_cartella(app, poi=None):
    c = filedialog.askdirectory(title="Cartella dei film e delle serie")
    if c:
        impostazioni.imposta("cartella_media", c)
        archivio(app).carica()
        if poi:
            poi()


def finestra_chiave(app, poi=None):
    """Chiede la chiave gratuita di TMDB (per avere tutto in italiano, i film e i consigli veri)."""
    fin = ctk.CTkToplevel(app)
    fin.title("Tutto in italiano con TMDB")
    fin.geometry("620x380")
    fin.configure(fg_color=tema.BG)
    etichetta(fin, "Chiave TMDB (gratuita)", TXT, 16, True).pack(anchor="w", padx=20, pady=(16, 4))
    etichetta(fin, "1. Registrati su themoviedb.org (gratis)\n"
                   "2. Vai su Impostazioni › API e chiedi una chiave «Developer» (uso personale)\n"
                   "3. Copia la «Chiave API» (32 caratteri) oppure il «Token di accesso in lettura» e incollala qui",
              DIM, 12, justify="left").pack(anchor="w", padx=20)
    bottone_c(fin, "Apri themoviedb.org", lambda: webbrowser.open("https://www.themoviedb.org/settings/api"),
              stile="fantasma", width=180, height=28).pack(anchor="w", padx=14, pady=6)
    e = campo(fin, placeholder_text="incolla qui la chiave", height=36)
    e.pack(fill="x", padx=20, pady=(4, 6))
    if tmdb.chiave():
        e.insert(0, tmdb.chiave())
    esito = etichetta(fin, "", DIM, 12)
    esito.pack(anchor="w", padx=20)
    italiano = ctk.BooleanVar(value=impostazioni.carica().get("nomi_italiani", True))
    ctk.CTkCheckBox(fin, text="Usa i nomi italiani anche per rinominare i file (serie, episodi e film)", variable=italiano,
                    fg_color=CINEMA, hover_color=CINEMA_H, border_color=LINE2, text_color=TXT, font=font(12)
                    ).pack(anchor="w", padx=20, pady=8)

    def salva():
        k = e.get().strip()
        esito.configure(text="Provo la chiave…", text_color=DIM)

        def lavora():
            ok = tmdb.prova_chiave(k) if k else True
            def fatto():
                if not ok:
                    return esito.configure(text="La chiave non funziona: controlla di averla copiata tutta.",
                                           text_color=BAD)
                impostazioni.imposta("tmdb_chiave", k)
                impostazioni.imposta("nomi_italiani", italiano.get())
                esito.configure(text="✓ Chiave salvata: ora tutto in italiano." if k else "Chiave tolta.", text_color=ACC)
                a = archivio(app)
                a.analisi = None
                a.carica(forza=True)
                if poi:
                    poi()
                fin.after(900, fin.destroy)
            fin.after(0, fatto)
        ciclo_vita.avvia_thread(app, app._chiusura, lavora, nome="verifica-chiave-tmdb")
    bottone_c(fin, "Salva", salva, width=120).pack(anchor="e", padx=20, pady=10)
    fin.after(200, fin.lift)


def etichetta_lingua(master, app):
    """«Testi in italiano ✓» oppure il pulsante per attivarli."""
    if tmdb.attivo():
        return bottone_c(master, "🇮🇹  Italiano attivo", lambda: finestra_chiave(app), stile="fantasma", width=150)
    return bottone_c(master, "Metti tutto in italiano…", lambda: finestra_chiave(app), primario=False, width=200)


# =========================================================================== libreria
class PaginaLibreria(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.arch = archivio(app)
        self.arch.ascoltatori.append(self.mostra)
        self.scelta = None
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)
        testa = intestazione(self, "Libreria", "Serie TV, anime e film: episodi che hai, quelli che mancano e "
                                              "quelli in arrivo.")
        testa.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        self.b_agg = bottone_c(testa.azioni, "⟳  Aggiorna", lambda: self.arch.carica(forza=True), width=130)
        self.b_agg.pack(side="right")
        bottone_c(testa.azioni, "Cartella…", lambda: scegli_cartella(app), primario=False, width=110).pack(side="right",
                                                                                                         padx=8)
        etichetta_lingua(testa.azioni, app).pack(side="right")
        self.l_cart = etichetta(testa.azioni, "", DIM, 12)
        self.l_cart.pack(side="right", padx=8)

        self.continua = ctk.CTkFrame(self, fg_color="transparent")
        self.continua.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.grid_rowconfigure(1, weight=0)
        self.grid_rowconfigure(2, weight=1)
        self.sx = card(self, width=320, corner_radius=14)
        self.sx.grid(row=2, column=0, sticky="nsw", padx=(0, 12))
        self.sx.pack_propagate(False)
        self.e_cerca = campo(self.sx, placeholder_text="Cerca una serie o un film…", height=32)
        self.e_cerca.pack(fill="x", padx=10, pady=(10, 6))
        self.e_cerca.bind("<KeyRelease>", lambda _e: self._elenco())
        self.elenco = ctk.CTkScrollableFrame(self.sx, fg_color="transparent", scrollbar_button_color=LINE2)
        self.elenco.pack(fill="both", expand=True, padx=4, pady=(0, 8))
        self.dx = ctk.CTkScrollableFrame(self, fg_color="transparent", scrollbar_button_color=LINE2)
        self.dx.grid(row=2, column=1, sticky="nsew")
        self.dx.grid_columnconfigure(0, weight=1)
        self.mostra()
        if self.arch.analisi is None:
            self.arch.carica()
        else:
            self.arch.aggiorna_visti()

    def _banner_pulizia(self):
        """«Hai già visto N episodi ancora sul disco»: un clic e scegli cosa cancellare."""
        from core import pulizia_visti

        def lavora():
            c = pulizia_visti.candidati(cartella_media())

            def metti():
                if not self.winfo_exists() or not c:
                    return
                sicuri = [x for x in c if x["sicuro"]]
                n, peso = len(sicuri) or len(c), pulizia_visti.gb(sum(x["dimensione"] for x in (sicuri or c)))
                f = ctk.CTkFrame(self.continua, fg_color=tema.tinta(CINEMA, .12), corner_radius=12)
                f.pack(fill="x", pady=(0, 8))
                testo = (f"🧹  Hai già visto {n} file ancora sul disco ({peso})" if sicuri else
                         f"🧹  {n} file aperti di recente col lettore del PC: forse li hai finiti ({peso})")
                etichetta(f, testo, TXT, 13, True).pack(side="left", padx=14, pady=8)
                bottone_c(f, "Scegli cosa cancellare…", lambda: FinestraPulizia(self.app, c), width=200,
                          height=28).pack(side="right", padx=10)
            self.after(0, metti)
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="pulizia-episodi-visti")

    def _in_onda(self):
        """«Ora in riproduzione su TV: …  [Sposta su…]» — il passaggio al volo tra TV e telefono."""
        from core import streaming
        if not streaming.token_disponibile():
            return

        def lavora():
            try:
                ora = streaming.in_riproduzione()
            except Exception:
                return

            def metti():
                if not self.winfo_exists():
                    return
                for x in ora:
                    f = ctk.CTkFrame(self.continua, fg_color=tema.tinta(CINEMA, .12), corner_radius=12)
                    f.pack(fill="x", pady=(0, 8))
                    etichetta(f, f"▶  In riproduzione su {x['nome']}:  {x['titolo']}", TXT, 13, True).pack(
                        side="left", padx=14, pady=8)
                    b = bottone_c(f, "Sposta su…", None, width=130, height=28)
                    b.configure(command=lambda x=x, b=b: self._sposta(x, b))
                    b.pack(side="right", padx=10)
            self.after(0, metti)
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="controllo-riproduzione")

    def _sposta(self, x, widget):
        import tkinter as tk
        from core import streaming

        def lavora():
            try:
                disp = [d for d in streaming.dispositivi_jellyfin() if d["sessione"] != x["sessione"]]
            except Exception as exc:
                return self.after(0, lambda exc=exc: messagebox.showinfo(APP, f"Jellyfin non risponde: {exc}"))

            def menu():
                if not disp:
                    return messagebox.showinfo(APP, "Apri Jellyfin sull'altro dispositivo (TV o telefono) e riprova: "
                                                    "riparte dallo stesso punto.")
                m = tk.Menu(self, tearoff=0)
                for d in disp:
                    def sposta(d=d):
                        def esegui():
                            if self.app._chiusura.is_set():
                                return
                            streaming.sposta(x, d["sessione"])
                            if not self.app._chiusura.is_set():
                                self.app.stato(f"Passato su {d['nome']}: {x['titolo']}")
                        ciclo_vita.avvia_thread(self.app, self.app._chiusura, esegui, nome="sposta-riproduzione")
                    m.add_command(label=f"{d['nome']}  ·  {d['app']}", command=sposta)
                m.tk_popup(widget.winfo_rootx(), widget.winfo_rooty() + widget.winfo_height())
            _programma_pagina(self, self.app, menu)
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="seleziona-dispositivo-riproduzione")

    def _sonno(self):
        """«Ti sei addormentato?» con «Torna dove eri», per le ultime 18 ore."""
        from core import sonno
        for seg in sonno.segnalibri():
            if time.time() - seg["quando"] > 18 * 3600:
                continue
            f = ctk.CTkFrame(self.continua, fg_color=tema.tinta(WARN, .14), corner_radius=12)
            f.pack(fill="x", pady=(0, 8))
            m, sec = divmod(int(seg["posizione"]), 60)
            h, m = divmod(m, 60)
            punto = f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"
            avanti = [t for t in seg.get("titoli_avanti", []) if t != seg["titolo"]]
            if seg.get("ripristinato"):
                testo = (f"😴  Ti eri addormentato su {seg['dispositivo']}: ho messo in pausa e rimesso {seg['titolo']} "
                         f"a {punto}" + (f"  ·  {', '.join(avanti)} non risulta visto" if avanti else ""))
            else:
                testo = (f"😴  Ti sei addormentato su {seg['dispositivo']}? Eri a {seg['titolo']} ({punto})"
                         + (f"  ·  poi è andato avanti da solo: {', '.join(avanti)}" if avanti else ""))
            etichetta(f, testo, TXT, 12, True, wraplength=820, justify="left").pack(side="left", padx=14, pady=8)
            bottone_c(f, "OK" if seg.get("ripristinato") else "Ignora",
                      lambda q=seg["quando"]: (sonno.togli_segnalibro(q), self.mostra()),
                      stile="fantasma", width=80, height=28).pack(side="right", padx=(0, 10))
            if not seg.get("ripristinato"):
                bottone_c(f, "Torna dove eri", lambda seg=seg: self._torna_segnalibro(seg), width=150,
                          height=28).pack(side="right", padx=4)

    def _torna_segnalibro(self, seg):
        from core import sonno, streaming, visti

        def lavora():
            try:
                tolti = streaming.torna_al_segnalibro(seg)
                for percorso, serie, st, ep in tolti:
                    visti.togli_da_jellyfin(percorso, serie, st, ep)
                sonno.togli_segnalibro(seg["quando"])
                testo = f"Fatto: riprendi da {seg['titolo']}, i {len(tolti)} episodi andati avanti non sono più visti."
            except Exception as exc:
                testo = f"Non sono riuscito: {exc}"
            self.after(0, lambda: (self.app.stato(testo), self.arch.aggiorna_visti(sempre=True)))
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="ripristino-segnalibro")

    def _continua(self):
        """In cima: gli episodi lasciati a metà e i prossimi da guardare (da Jellyfin)."""
        svuota(self.continua)
        self._sonno()
        self._in_onda()
        self._banner_pulizia()
        from core import visti
        att = visti.attivita_profilo(self.arch.attivita) or {}
        voci, visti_k = [], set()
        for v in visti.voci_continua(att):
            k = (v["serie"], v["stagione"], v["episodio"], v["titolo"])
            if k in visti_k:
                continue
            visti_k.add(k)
            voci.append(v)
        if not voci:
            return
        f = card(self.continua, corner_radius=14)
        f.pack(fill="x", pady=(0, 10))
        etichetta(f, "▶  Continua a guardare", TXT, 14, True).pack(anchor="w", padx=14, pady=(10, 4))
        riga = ctk.CTkFrame(f, fg_color="transparent")
        riga.pack(fill="x", padx=10, pady=(0, 10))
        for v in voci[:5]:
            serie = visti.nome_serie(v) if v["tipo"] == "episodio" else v["titolo"]
            b = ctk.CTkFrame(riga, fg_color=CARD2, corner_radius=10, cursor="hand2")
            b.pack(side="left", padx=4)
            etichetta(b, serie, TXT, 12, True, anchor="w").pack(anchor="w", padx=10, pady=(6, 0))
            s = next((x for x in (self.arch.analisi or []) if catalogo.chiave(x["nome"]) == catalogo.chiave(serie)), None)
            if v["tipo"] == "episodio":
                st, ep = media.coordinata_visuale(s, v["stagione"], v["episodio"]) if s else (v["stagione"], v["episodio"])
                sotto = f"S{st:02d}E{ep:02d} · {v['titolo']}"[:40]
            else:
                sotto = "Film"
            etichetta(b, sotto, DIM, 11, anchor="w").pack(anchor="w", padx=10)
            if v.get("percentuale"):
                barra = ctk.CTkProgressBar(b, width=180, height=5, progress_color=CINEMA, fg_color=LINE2)
                barra.set(min(v["percentuale"], 100) / 100)
                barra.pack(anchor="w", padx=10, pady=(4, 0))
                resto = f"mancano {v['minuti_restanti']} min" if v.get("minuti_restanti") else f"{v['percentuale']}%"
                etichetta(b, resto, CINEMA, 10).pack(anchor="w", padx=10, pady=(0, 6))
            else:
                etichetta(b, "da iniziare", CINEMA, 10).pack(anchor="w", padx=10, pady=(2, 6))
            if s:
                for w in [b] + list(b.winfo_children()):
                    w.bind("<Button-1>", lambda e, s=s: self.scegli(s))
            # un clic: parte sulla TV (o sul telefono) dal punto in cui eri arrivato
            percorso = None
            if v["tipo"] == "episodio" and s:
                percorso = (s.get("locale", {}).get(v["stagione"]) or {}).get(v["episodio"])
            elif v["tipo"] != "episodio":
                percorso = next((p for t, _, p in self.arch.film or []
                                 if catalogo.chiave(t) == catalogo.chiave(v["titolo"])), None)
            if percorso:
                b_tv = bottone_c(b, "📺 Guarda su…", None, width=120, height=24)
                b_tv.configure(command=lambda p=percorso, w=b_tv: guarda_su(self.app, p, w))
                b_tv.pack(anchor="w", padx=10, pady=(0, 8))

    def mostra(self):
        if not self.winfo_exists():
            return
        self._continua()
        cart = cartella_media()
        self.l_cart.configure(text=cart)
        if not cart or not os.path.isdir(cart):
            svuota(self.dx)
            cartella_vuota(self.dx, self.app, None).grid(row=0, column=0, pady=60)
            return
        if self.arch.analisi is None:
            svuota(self.dx)
            vuoto(self.dx, "⏳", "Leggo la libreria…", "Riconosco le serie e controllo online gli episodi.").grid(
                row=0, column=0, pady=60)
            return
        self._elenco()
        if self.scelta is None:
            self.griglia()
        elif self.scelta.get("film"):
            f = next((f for f in self.arch.film if f[2] == self.scelta["film"][2]), None)
            self.scegli_film(f) if f else self.griglia()
        else:
            nuova = next((s for s in self.arch.analisi if s["nome"] == self.scelta.get("nome")), None)
            self.scegli(nuova) if nuova else self.griglia()
        if not self.arch.analisi and not self.arch.film:
            svuota(self.dx)
            vuoto(self.dx, "🎬", "Nessuna serie o film riconosciuto", "Controlla la cartella scelta.").grid(
                row=0, column=0, pady=60)

    def _elenco(self):
        svuota(self.elenco)
        testo = self.e_cerca.get().strip().lower()
        analisi = self.arch.analisi or []
        tutte = [s for s in analisi if testo in s["nome"].lower()]
        film = [f for f in self.arch.film if testo in f[0].lower()]
        gruppi = [("Serie TV", [s for s in tutte if not s.get("anime")]), ("Anime", [s for s in tutte if s.get("anime")])]
        for titolo, serie in gruppi:
            if not serie and titolo == "Anime":
                continue
            sezione(self.elenco, f"{titolo} ({len(serie)})").pack(anchor="w", padx=8, pady=(4 if titolo == "Serie TV"
                                                                                        else 12, 2))
            self._voci_serie(serie)
        if film:
            sezione(self.elenco, f"Film ({len(film)})").pack(anchor="w", padx=8, pady=(12, 2))
            from core import visti
            d = visti.carica()
            for f in film:
                titolo, anno, percorso = f
                scelto = self.scelta is not None and (self.scelta.get("film") or (None, None, None))[2] == percorso
                b = ctk.CTkButton(self.elenco, text=("✓ " if visti.film_visto(d, titolo) else "") + f"{titolo}  ({anno})",
                                  anchor="w", height=28, fg_color=CINEMA_SEL if scelto else "transparent",
                                  hover_color=CARD2, text_color=TXT, font=font(12),
                                  command=lambda f=f: self.scegli_film(f))
                b.pack(fill="x", padx=2)

    def _voci_serie(self, serie):
        for s in serie:
            scelta = self.scelta is not None and s["nome"] == self.scelta.get("nome")
            f = ctk.CTkFrame(self.elenco, fg_color=CINEMA_SEL if scelta else "transparent", corner_radius=10,
                             cursor="hand2")
            f.pack(fill="x", pady=1)
            l1 = etichetta(f, s["nome"], TXT, 13, True, anchor="w")
            l1.pack(fill="x", padx=10, pady=(6, 0))
            n_ep = sum(len(v) for v in s["locale"].values())
            ordine = media.numerazione_visuale(s)
            stagioni = sorted({ordine.get((st, n), (st, n))[0] for st, eps in s["locale"].items() for n in eps}) or sorted(s["locale"])
            testo_st = f"S{stagioni[0]}" + (f"–S{stagioni[-1]}" if len(stagioni) > 1 else "")
            if not s["trovata"]:
                stato, col = "non trovata online", WARN
            elif s["mancanti"]:
                stato, col = f"mancano {s['mancanti']}", BAD
            else:
                stato, col = "completa", ACC
            r = ctk.CTkFrame(f, fg_color="transparent")
            r.pack(fill="x", padx=10, pady=(0, 6))
            vis = f"  ·  {s['n_visti']} visti" if s.get("n_visti") else ""
            l2 = etichetta(r, f"{testo_st}  ·  {n_ep} episodi{vis}", DIM, 11)
            l2.pack(side="left")
            l3 = etichetta(r, stato, col, 11, True)
            l3.pack(side="right")
            for w in (f, l1, r, l2, l3):
                w.bind("<Button-1>", lambda e, s=s: self.scegli(s))

    def _torna(self):
        bottone_c(self.dx, "◀  Tutte", self._home, stile="fantasma", width=90, height=26).grid(row=0, column=0,
                                                                                            sticky="w", pady=(0, 4))

    def _home(self):
        self.scelta = None
        self._elenco()
        self.griglia()

    def griglia(self):
        """La libreria a colpo d'occhio: locandine grandi di serie, anime e film."""
        svuota(self.dx)
        from core import visti
        d = visti.carica()
        voci = [("serie", s) for s in self.arch.analisi or [] if not s.get("anime")] + \
               [("anime", s) for s in self.arch.analisi or [] if s.get("anime")] + \
               [("film", f) for f in self.arch.film]
        if not voci:
            return
        info_film = getattr(media.analizza_libreria, "film_info", {})
        cont = ctk.CTkFrame(self.dx, fg_color="transparent")
        cont.grid(row=0, column=0, sticky="nw")
        colonne = 5
        riga_corrente, titolo_prec, r = 0, None, 0
        for k, (tipo, x) in enumerate(voci):
            titolo_gruppo = {"serie": "Serie TV", "anime": "Anime", "film": "Film"}[tipo]
            if titolo_gruppo != titolo_prec:
                if titolo_prec is not None:
                    r += 1
                sezione(cont, titolo_gruppo).grid(row=r, column=0, columnspan=colonne, sticky="w", padx=6,
                                                     pady=(10, 2))
                r += 1
                titolo_prec, riga_corrente = titolo_gruppo, 0
            col = riga_corrente % colonne
            if riga_corrente and col == 0:
                r += 1
            riga_corrente += 1
            f = ctk.CTkFrame(cont, fg_color=CARD, corner_radius=12, cursor="hand2")
            f.grid(row=r, column=col, padx=5, pady=5, sticky="n")
            img = ctk.CTkLabel(f, text="🎬", width=150, height=220, fg_color=CARD2, corner_radius=10, font=font(26))
            img.pack(padx=8, pady=(8, 4))
            if tipo == "film":
                titolo, anno, percorso = x
                fi = info_film.get(percorso) or {}
                if fi.get("immagine"):
                    mostra_locandina(img, fi["immagine"], (150, 220))
                nome, sotto = titolo, str(anno)
                stato, colore = ("✓ visto", DIM) if visti.film_visto(d, titolo) else ("da vedere", CINEMA)
                azione = lambda e, x=x: self.scegli_film(x)
            else:
                i = x["info"]
                if i.get("immagine"):
                    mostra_locandina(img, i["immagine"], (150, 220))
                nome = i.get("nome") or x["nome"]
                ordine = media.numerazione_visuale(x)
                stagioni = sorted({ordine.get((st, n), (st, n))[0] for st, eps in x["locale"].items() for n in eps}) or sorted(x["locale"])
                sotto = f"{len(stagioni)} stagion{'e' if len(stagioni) == 1 else 'i'}"
                if x.get("n_visti"):
                    sotto += f" · {x['n_visti']} visti"
                if not x["trovata"]:
                    stato, colore = "non trovata", WARN
                elif x["mancanti"]:
                    stato, colore = f"mancano {x['mancanti']}", BAD
                else:
                    stato, colore = "completa", ACC
                azione = lambda e, x=x: self.scegli(x)
            l1 = etichetta(f, nome, TXT, 12, True, wraplength=150, justify="center")
            l1.pack(padx=8)
            l2 = etichetta(f, sotto, DIM, 11)
            l2.pack()
            l3 = etichetta(f, stato, colore, 11, True)
            l3.pack(pady=(0, 8))
            for w in (f, img, l1, l2, l3):
                w.bind("<Button-1>", azione)

    def scegli_film(self, film):
        """Scheda di un film: locandina, trama, durata, visto, e la sua saga (cosa hai e cosa ti manca)."""
        from core import da_vedere, visti
        titolo, anno, percorso = film
        self.scelta = {"film": film, "nome": None}
        self._elenco()
        svuota(self.dx)
        self._torna()
        fi = getattr(media.analizza_libreria, "film_info", {}).get(percorso) or {}
        testa = card(self.dx, corner_radius=14)
        testa.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        testa.grid_columnconfigure(1, weight=1)
        img = ctk.CTkLabel(testa, text="🎬", width=150, height=220, fg_color=CARD2, corner_radius=10, font=font(30))
        img.grid(row=0, column=0, rowspan=4, padx=14, pady=14, sticky="n")
        if fi.get("immagine"):
            mostra_locandina(img, fi["immagine"], (150, 220))
        etichetta(testa, titolo, TXT, 20, True, anchor="w").grid(row=0, column=1, sticky="w", pady=(14, 0))
        self.l_film_meta = etichetta(testa, "   ·   ".join(str(x) for x in (anno, f"★ {fi['voto']}" if fi.get("voto")
                                                                           else None) if x), DIM, 12, anchor="w")
        self.l_film_meta.grid(row=1, column=1, sticky="w")
        etichetta(testa, fi.get("trama") or ("Film non trovato online." if tmdb.attivo() else
                                             "Con la chiave TMDB vedi trama, durata e saga in italiano."),
                  TXT, 12, anchor="w", wraplength=760, justify="left").grid(row=2, column=1, sticky="nw", pady=(6, 0))
        basso = ctk.CTkFrame(testa, fg_color="transparent")
        basso.grid(row=3, column=1, sticky="sw", pady=(6, 14))
        bottone_c(basso, "▶  Apri", lambda: os.startfile(percorso) if hasattr(os, "startfile") else None, width=100,
                  height=28).pack(side="left")
        b_su = bottone_c(basso, "📺 Guarda su…", None, primario=False, width=120, height=28)
        b_su.configure(command=lambda: guarda_su(self.app, percorso, b_su))
        b_su.pack(side="left", padx=(8, 0))
        visto = visti.film_visto(visti.carica(), titolo)
        bottone_c(basso, "✓ Visto (togli)" if visto else "Segna come visto",
                  lambda: (visti.segna_film(titolo, not visto, anno),
                           visti.rifletti([{"tipo": "film", "titolo": titolo, "anno": anno, "percorso": percorso}], not visto),
                           self.scegli_film(film)), primario=False,
                  width=150, height=28).pack(side="left", padx=8)
        if fi.get("url"):
            bottone_c(basso, "Scheda TMDB", lambda: webbrowser.open(fi["url"]), stile="fantasma", width=110,
                      height=28).pack(side="left")
        if fi.get("id"):
            bottone_c(basso, "▶ Trailer", lambda: apri_trailer("movie", fi["id"], self.app), stile="fantasma",
                      width=90, height=28).pack(side="left")
            dove = etichetta(basso, "", CINEMA, 11)
            dove.pack(side="left", padx=8)
            mostra_dove(dove, "movie", fi["id"], "📺  ")
        if not fi.get("id"):
            return
        area_saga = ctk.CTkFrame(self.dx, fg_color="transparent")
        area_saga.grid(row=2, column=0, sticky="ew")

        def lavora():
            try:
                det = tmdb.dettagli_film(fi["id"])
                parti = tmdb.saga(det["saga"]["id"]) if det.get("saga") else []
                tmdb.salva_cache()
            except Exception:
                logging.exception("saga")
                return

            def metti():
                if not area_saga.winfo_exists():
                    return
                meta = [str(anno)] + ([f"{det['durata'] // 60}h {det['durata'] % 60:02d}m"] if det.get("durata") else [])
                meta += [f"★ {fi['voto']}"] if fi.get("voto") else []
                meta += [", ".join(det.get("generi", [])[:3])] if det.get("generi") else []
                self.l_film_meta.configure(text="   ·   ".join(m for m in meta if m))
                if not parti:
                    return
                hai = {catalogo.chiave(t) for t, _, _ in self.arch.film}
                f = card(area_saga, corner_radius=12)
                f.pack(fill="x", pady=3)
                riga = ctk.CTkFrame(f, fg_color="transparent")
                riga.pack(fill="x", padx=14, pady=(10, 4))
                etichetta(riga, det["saga"]["nome"], TXT, 14, True).pack(side="left")
                manca = [p for p in parti if catalogo.chiave(p["titolo"]) not in hai and p["id"] != fi["id"]]
                pillola(riga, f"ne hai {len(parti) - len(manca)} di {len(parti)}", ACC if not manca else BAD).pack(
                    side="left", padx=8)
                if manca:
                    bottone_c(riga, "+ Mancanti in lista", lambda: (da_vedere.aggiungi(*[
                        {"tipo": "film", "nome": p["titolo"], "anno": p["anno"], "immagine": p["immagine"],
                         "trama": p["trama"], "url": p["url"], "tmdb_id": p["id"]} for p in manca]), self.app.stato(
                        f"Aggiunti {len(manca)} film alla lista «Da recuperare»")), stile="fantasma", width=150,
                        height=24).pack(side="right")
                g = ctk.CTkFrame(f, fg_color="transparent")
                g.pack(fill="x", padx=10, pady=(0, 10))
                for k, p in enumerate(parti):
                    c = ctk.CTkFrame(g, fg_color=CARD2, corner_radius=10)
                    c.grid(row=0, column=k, padx=4, sticky="n")
                    im = ctk.CTkLabel(c, text="🎬", width=100, height=146, fg_color=CARD, corner_radius=8)
                    im.pack(padx=6, pady=(6, 2))
                    if p.get("immagine"):
                        mostra_locandina(im, p["immagine"], (100, 146))
                    ce = catalogo.chiave(p["titolo"]) in hai or p["id"] == fi["id"]
                    etichetta(c, p["titolo"], TXT, 11, True, wraplength=100, justify="center").pack(padx=4)
                    etichetta(c, f"{p['anno']}  ·  " + ("✓ ce l'hai" if ce else "manca"), ACC if ce else BAD,
                              10).pack(pady=(0, 6))
            _programma_pagina(self, self.app, metti)
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="calcola-saghe")

    def scegli(self, s):
        self.scelta = s
        self._stagioni_ui = {}
        self._elenco()
        svuota(self.dx)
        self._torna()
        i = s["info"]
        testa = card(self.dx, corner_radius=14)
        testa.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        testa.grid_columnconfigure(1, weight=1)
        img = ctk.CTkLabel(testa, text="🎬", width=150, height=220, fg_color=CARD2, corner_radius=10, font=font(30))
        img.grid(row=0, column=0, rowspan=4, padx=14, pady=14, sticky="n")
        if i.get("immagine"):
            mostra_locandina(img, i["immagine"], (150, 220))
        etichetta(testa, i.get("nome") or s["nome"], TXT, 20, True, anchor="w").grid(row=0, column=1, sticky="w",
                                                                                   pady=(14, 0))
        meta = [x for x in (i.get("anno"), i.get("rete"), i.get("stato"),
                            f"★ {i['voto']}" if i.get("voto") else None, ", ".join(i.get("generi", [])[:3])) if x]
        etichetta(testa, "   ·   ".join(meta) if meta else "Serie non trovata su TVmaze: controlla che il nome sia "
                                                         "giusto (la cartella col nome della serie aiuta).",
                  DIM if meta else WARN, 12, anchor="w", wraplength=760, justify="left").grid(row=1, column=1, sticky="w")
        if i.get("trama"):
            etichetta(testa, i["trama"], TXT, 12, anchor="w", wraplength=760, justify="left").grid(
                row=2, column=1, sticky="nw", pady=(6, 0))
        basso = ctk.CTkFrame(testa, fg_color="transparent")
        basso.grid(row=3, column=1, sticky="sw", pady=(6, 14))
        da_vedere_ora = self._prossimo_da_vedere(s)
        if da_vedere_ora:
            st_p, ep_p, perc = da_vedere_ora
            vs, ve = media.coordinata_visuale(s, st_p, ep_p)
            b_su = bottone_c(basso, f"📺 Guarda S{vs:02d}E{ve:02d} su…", None, width=190, height=26)
            b_su.configure(command=lambda: guarda_su(self.app, perc, b_su))
            b_su.pack(side="left", padx=(0, 8))
        p = i.get("prossimo")
        if p:
            vs, ve = media.coordinata_visuale(s, *p[:2])
            pillola(basso, f"Prossimo: S{vs:02d}E{ve:02d} · {data_it(p[3])} ({fra_giorni(p[3])})", CINEMA).pack(
                side="left")
        if i.get("url"):
            bottone_c(basso, "Scheda online", lambda: webbrowser.open(i["url"]), stile="fantasma", width=130,
                    height=26).pack(side="left", padx=8)
        if i.get("fonte") == "tmdb" and i.get("id"):
            bottone_c(basso, "▶ Trailer", lambda: apri_trailer("tv", i["id"], self.app), stile="fantasma", width=90,
                      height=26).pack(side="left")
            dove = etichetta(basso, "", CINEMA, 11)
            dove.pack(side="left", padx=8)
            mostra_dove(dove, "tv", i["id"], "📺  ")

        r = 2
        lacune = media.lacune_visuali(s)
        if lacune:
            testo = "; ".join(f"S{x['stagione']:02d} E{x['dal']:02d}" +
                              (f"–E{x['al']:02d}" if x["al"] != x["dal"] else "") +
                              f" ({x['numero']})" for x in lacune)
            etichetta(self.dx, lingua.t("web.lacune_episodi", "Episodi mancanti") + ": " + testo, WARN, 12,
                      wraplength=760, justify="left").grid(row=r, column=0, sticky="w", pady=4)
            r += 1
        for st, v in media.stagioni_visuali(s).items():
            coordinate = v.get("coordinate", {})
            if not v["hai"] and not v["arrivo"] and not v["totale"]:
                continue
            f = card(self.dx, corner_radius=12)
            f.grid(row=r, column=0, sticky="ew", pady=3)
            r += 1
            riga = ctk.CTkFrame(f, fg_color="transparent")
            riga.pack(fill="x", padx=14, pady=(10, 4))
            etichetta(riga, f"Stagione {st}", TXT, 14, True).pack(side="left")
            if not v["hai"]:
                pillola(riga, "non ce l'hai", DIM).pack(side="left", padx=8)
            elif v["mancano"]:
                pillola(riga, f"{len(v['hai'])} di {v['totale']}  ·  mancano {len(v['mancano'])}", BAD).pack(
                    side="left", padx=8)
            else:
                pillola(riga, f"{len(v['hai'])} di {v['totale']}  ✓", ACC).pack(side="left", padx=8)
            if v["arrivo"]:
                pillola(riga, f"{len(v['arrivo'])} in arrivo", CINEMA).pack(side="left")
            da_prendere = v["mancano"] + v["arrivo"]
            if da_prendere:
                st_orig = coordinate[da_prendere[0][0]][0] if coordinate else st
                dp = [(coordinate[e[0]][1], *e[1:]) for e in da_prendere] if coordinate else da_prendere
                bottone_c(riga, "+ Lista", lambda s=s, st=st_orig, dp=dp: self._in_lista(s, st, dp),
                          stile="fantasma", width=70, height=24).pack(side="right", padx=(4, 0))
            testa_dx = ctk.CTkFrame(riga, fg_color="transparent")
            testa_dx.pack(side="right")
            griglia = ctk.CTkFrame(f, fg_color="transparent")
            griglia.pack(fill="x", padx=12, pady=(0, 6))
            pastiglie = {}
            self._stagioni_ui[st] = (testa_dx, pastiglie, coordinate)
            usciti = set(v["hai"]) | {m[0] for m in v["mancano"]} | {m[0] for m in v.get("visti_senza_file", [])}
            numeri = sorted(usciti | {a[0] for a in v["arrivo"]})
            for j, n in enumerate(numeri):
                pa = ctk.CTkLabel(griglia, text="", width=38, height=26, corner_radius=7, font=font(11, True))
                pa.grid(row=j // 20, column=j % 20, padx=2, pady=2)
                pastiglie[n] = pa
                st_orig, n_orig = coordinate.get(n, (st, n))
                if n not in {a[0] for a in v["arrivo"]}:
                    pa.configure(cursor="hand2")
                    pa.bind("<Button-1>", lambda e, s=s, st=st_orig, n=n_orig: self._clic_episodio(s, st, n))
                    if n_orig in s["locale"].get(st_orig, {}):   # tasto destro: guardalo sulla TV o sul telefono
                        pa.bind("<Button-3>", lambda e, s=s, st=st_orig, n=n_orig, pa=pa: guarda_su(
                            self.app, s["locale"][st][n], pa))
                    tema.suggerimento(pa, lambda s=s, st=st_orig, n=n_orig, vn=n: f"Episodio {vn}: " + (
                        "visto — clic per togliere" if n in s["stagioni"][st].get("visti", [])
                        else "clic per segnarlo come visto") + (
                        " · tasto destro: guardalo sulla TV o sul telefono" if n in s["locale"].get(st, {}) else ""))
            self._aggiorna_stagione(s, st)
            dettagli = [f"✕ E{n:02d}  {t}  ·  {data_it(d)}" for n, t, d in v["mancano"]] + \
                       [f"⏳ E{n:02d}  {t}  ·  {data_it(d)} ({fra_giorni(d)})" for n, t, d in v["arrivo"]]
            if dettagli:
                etichetta(f, "\n".join(dettagli[:30]), DIM, 12, anchor="w", justify="left").pack(anchor="w", padx=14,
                                                                                                  pady=(0, 10))
            else:
                ctk.CTkFrame(f, height=6, fg_color="transparent").pack()


    def _in_lista(self, s, st, episodi):
        from core import da_vedere
        tid = s["info"].get("id") if s["info"].get("fonte") == "tmdb" else None
        n = da_vedere.aggiungi(*[{"tipo": "episodio", "nome": s["nome"], "stagione": st, "episodio": e[0],
                                  "titolo": e[1], "uscita": e[2], "immagine": s["info"].get("immagine"),
                                  "tmdb_id": tid} for e in episodi])
        self.app.stato(f"Aggiunti {n} episodi di {s['nome']} alla lista «Da recuperare»" if n else
                       "Erano già tutti nella lista «Da recuperare»")

    @staticmethod
    def _prossimo_da_vedere(s):
        """(stagione, episodio, percorso) del primo episodio che hai e non hai ancora visto."""
        for st in sorted(s["locale"]):
            visti_st = set(s["stagioni"].get(st, {}).get("visti", []))
            for ep in sorted(s["locale"][st]):
                if ep not in visti_st:
                    return st, ep, s["locale"][st][ep]
        return None

    def _aggiorna_stagione(self, s, st):
        """Ridisegna solo le caselle degli episodi e l'intestazione di una stagione (niente sfarfallio)."""
        if st not in getattr(self, "_stagioni_ui", {}):
            return
        testa_dx, pastiglie, coordinate = self._stagioni_ui[st]
        v = media.stagioni_visuali(s).get(st)
        if v is None or v.get("coordinate", {}) != coordinate:
            # Never reuse callbacks for a different presentation mapping.
            self.scegli(s)
            return
        visti_st = set(v.get("visti", []))
        mancanti = {m[0] for m in v["mancano"]}
        arrivo = {a[0] for a in v["arrivo"]}
        usciti = set(v["hai"]) | mancanti | {m[0] for m in v.get("visti_senza_file", [])}
        for n, pa in pastiglie.items():
            if not pa.winfo_exists():
                continue
            col = BAD if n in mancanti else CINEMA if n in arrivo else ACC
            visto = n in visti_st
            if visto and n not in v["hai"]:
                col = DIM   # visto e poi cancellato: va bene così
            pa.configure(text=f"✓{n}" if visto else f"{n}", text_color=col,
                         fg_color=tema.tinta(col, .08 if visto else .2))
        if not testa_dx.winfo_exists():
            return
        svuota(testa_dx)
        st_orig = coordinate[min(usciti)][0] if coordinate and usciti else st
        eps_orig = sorted(coordinate[n][1] for n in usciti) if coordinate else sorted(usciti)
        if usciti and not usciti <= visti_st:
            bottone_c(testa_dx, "Segna stagione vista", lambda: self._segna_tutti(s, st_orig, eps_orig, True),
                      stile="fantasma", width=150, height=24).pack(side="right")
        elif usciti:
            bottone_c(testa_dx, "Togli «visto»", lambda: self._segna_tutti(s, st_orig, eps_orig, False),
                      stile="fantasma", width=120, height=24).pack(side="right")
        if visti_st:
            pillola(testa_dx, f"{len(visti_st & usciti)} visti", DIM).pack(side="right", padx=8)

    def _clic_episodio(self, s, st, n):
        from core import visti
        visto = n in s["stagioni"][st].get("visti", [])
        visti.segna(s["nome"], st, n, not visto)
        visti.rifletti([{"tipo": "episodio", "serie": s["nome"], "stagione": st, "episodio": n,
                        "percorso": s["locale"].get(st, {}).get(n)}], not visto)
        self.arch.dopo_segna(tranne=self.mostra)
        for vs in list(self._stagioni_ui):
            self._aggiorna_stagione(s, vs)

    def _segna_tutti(self, s, st, episodi, visto):
        from core import visti
        visti.segna_episodi(s["nome"], st, episodi, visto)
        visti.rifletti([{"tipo": "episodio", "serie": s["nome"], "stagione": st, "episodio": n,
                        "percorso": s["locale"].get(st, {}).get(n)} for n in episodi], visto)
        self.arch.dopo_segna(tranne=self.mostra)
        for vs in list(self._stagioni_ui):
            self._aggiorna_stagione(s, vs)


# =========================================================================== da recuperare
class PaginaDaRecuperare(ctk.CTkFrame):
    """La tua lista: episodi, serie e film da procurarti o da guardare. Quando arrivano te lo dico."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.arch = archivio(app)
        self.arch.ascoltatori.append(self.mostra)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        testa = intestazione(self, "Da recuperare", "La tua lista: aggiungi dalla Libreria (episodi mancanti, film di "
                                                    "una saga) o dai Consigliati. Quando arrivano li tolgo e ti avviso. "
                                                    "«Dove guardarlo»: dati JustWatch.")
        testa.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.area = ctk.CTkScrollableFrame(self, fg_color="transparent", scrollbar_button_color=LINE2)
        self.area.grid(row=1, column=0, sticky="nsew")
        self.area.grid_columnconfigure(0, weight=1)
        self.mostra()

    def mostra(self):
        from core import da_vedere
        if not self.winfo_exists():
            return
        svuota(self.area)
        voci = da_vedere.elenco()
        if not voci:
            return vuoto(self.area, "📝", "La lista è vuota", "Nella Libreria premi «+ Lista» accanto agli episodi che "
                                                             "mancano, oppure «+ Da vedere» nei Consigliati.").grid(
                row=0, column=0, pady=60)
        oggi = dt.date.today()
        gruppi = {}
        for v in voci:
            gruppi.setdefault((v["tipo"], v["nome"]), []).append(v)
        ordine = sorted(gruppi.items(), key=lambda kv: ({"episodio": 0, "serie": 1, "film": 2}[kv[0][0]],
                                                        kv[0][1].lower()))
        for r, ((tipo, nome), lista) in enumerate(ordine):
            f = card(self.area, corner_radius=12)
            f.grid(row=r, column=0, sticky="ew", pady=3)
            img = ctk.CTkLabel(f, text="🎬", width=60, height=88, fg_color=CARD2, corner_radius=8)
            img.pack(side="left", padx=10, pady=8)
            if lista[0].get("immagine"):
                mostra_locandina(img, lista[0]["immagine"], (60, 88))
            centro = ctk.CTkFrame(f, fg_color="transparent")
            centro.pack(side="left", fill="x", expand=True, pady=8)
            sotto = {"episodio": f"{len(lista)} episod{'io' if len(lista) == 1 else 'i'}", "serie": "Serie da iniziare",
                     "film": f"Film · {lista[0].get('anno') or ''}"}[tipo]
            etichetta(centro, nome, TXT, 14, True, anchor="w").pack(anchor="w")
            etichetta(centro, sotto, DIM, 11, anchor="w").pack(anchor="w")
            if tipo == "episodio":
                testi = []
                for v in sorted(lista, key=lambda x: (x["stagione"], x["episodio"])):
                    t = f"S{v['stagione']:02d}E{v['episodio']:02d}"
                    try:
                        u = dt.date.fromisoformat(v["uscita"]) if v.get("uscita") else None
                    except ValueError:
                        u = None
                    if u and u > oggi:
                        t += f" (esce {data_it(u)})"
                    testi.append(t)
                etichetta(centro, "  ·  ".join(testi), CINEMA, 12, anchor="w", wraplength=760, justify="left").pack(
                    anchor="w", pady=(2, 0))
            elif lista[0].get("trama"):
                etichetta(centro, lista[0]["trama"][:220], DIM, 11, anchor="w", wraplength=760, justify="left").pack(
                    anchor="w", pady=(2, 0))
            if lista[0].get("tmdb_id"):
                dove = etichetta(centro, "", CINEMA, 11, anchor="w")
                dove.pack(anchor="w", pady=(2, 0))
                mostra_dove(dove, "movie" if tipo == "film" else "tv", lista[0]["tmdb_id"], "📺  Dove guardarlo: ")
            dx = ctk.CTkFrame(f, fg_color="transparent")
            dx.pack(side="right", padx=10)
            if lista[0].get("tmdb_id"):
                bottone_c(dx, "▶ Trailer", lambda v=lista[0], t=tipo: apri_trailer("movie" if t == "film" else "tv",
                                                                                    v["tmdb_id"], self.app),
                          stile="fantasma", width=80, height=26).pack(pady=2)
            elif lista[0].get("url"):
                bottone_c(dx, "Scheda", lambda u=lista[0]["url"]: webbrowser.open(u), stile="fantasma", width=80,
                          height=26).pack(pady=2)
            bottone_c(dx, "Togli", lambda ids=[v["id"] for v in lista]: (da_vedere.togli(*ids), self.mostra()),
                      primario=False, width=80, height=26).pack(pady=2)


# =========================================================================== uscite
class PaginaUscite(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.arch = archivio(app)
        self.arch.ascoltatori.append(self.mostra)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        testa = intestazione(self, "Uscite", "Episodi delle tue serie usciti da poco che non hai, e quelli in arrivo. "
                                             "Ti avviso con una notifica quando esce qualcosa.")
        testa.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        bottone_c(testa.azioni, "⟳  Aggiorna", lambda: self.arch.carica(forza=True), width=130).pack(side="right")
        self.area = ctk.CTkScrollableFrame(self, fg_color="transparent", scrollbar_button_color=LINE2)
        self.area.grid(row=1, column=0, sticky="nsew")
        self.area.grid_columnconfigure((0, 1), weight=1)
        self.mostra()
        if self.arch.analisi is None:
            self.arch.carica()

    def mostra(self):
        if not self.winfo_exists():
            return
        svuota(self.area)
        if not cartella_media() or not os.path.isdir(cartella_media()):
            return cartella_vuota(self.area, self.app, None).grid(row=0, column=0, columnspan=2, pady=60)
        if self.arch.analisi is None:
            return vuoto(self.area, "⏳", "Controllo le uscite…", "").grid(row=0, column=0, columnspan=2, pady=60)
        recenti, arrivo = media.uscite(self.arch.analisi, giorni_passati=30)
        for col, (titolo, voci, colore, vuoto_testo) in enumerate((
                ("Usciti e non li hai (ultimi 30 giorni)", recenti, BAD, "Niente: sei in pari con le tue serie 👍"),
                ("In arrivo", arrivo, CINEMA, "Nessun episodio annunciato per le tue serie."))):
            f = card(self.area, corner_radius=12)
            f.grid(row=0, column=col, sticky="new", padx=(0 if col == 0 else 6, 6 if col == 0 else 0))
            sezione(f, titolo).pack(anchor="w", padx=14, pady=(12, 6))
            if not voci:
                etichetta(f, vuoto_testo, DIM, 12).pack(anchor="w", padx=14, pady=(0, 12))
            for data, serie, st, n, nome in voci[:60]:
                r = ctk.CTkFrame(f, fg_color="transparent")
                r.pack(fill="x", padx=14, pady=3)
                pillola(r, f"{data_it(data)}", colore).pack(side="left")
                etichetta(r, f"{serie}  ·  S{st:02d}E{n:02d}", TXT, 12, True).pack(side="left", padx=8)
                etichetta(r, f"{nome}", DIM, 12).pack(side="left")
                etichetta(r, fra_giorni(data), DIM, 11).pack(side="right")
            ctk.CTkFrame(f, height=8, fg_color="transparent").pack()
        concluse = [s for s in self.arch.analisi if s["info"].get("stato") in ("Conclusa",)]
        attesa = [s for s in self.arch.analisi if s["info"].get("stato") in ("In attesa di rinnovo",)]
        if concluse or attesa:
            f = card(self.area, corner_radius=12)
            f.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
            sezione(f, "Stato delle tue serie").pack(anchor="w", padx=14, pady=(12, 4))
            if attesa:
                etichetta(f, "In attesa di rinnovo: " + ", ".join(s["nome"] for s in attesa), WARN, 12,
                          wraplength=1000, justify="left").pack(anchor="w", padx=14)
            if concluse:
                etichetta(f, "Concluse: " + ", ".join(s["nome"] for s in concluse), DIM, 12, wraplength=1000,
                          justify="left").pack(anchor="w", padx=14, pady=(2, 12))


# =========================================================================== consigliati
class PaginaConsigliati(ctk.CTkFrame):
    SCHEDE = {"Serie TV": "serie", "Anime": "anime", "Film": "film"}

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.arch = archivio(app)
        self.arch.ascoltatori.append(self.mostra)
        self.consigli = None
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)
        testa = intestazione(self, "Consigliati", "Scelti in base a quello che guardi. In arancione dove trovarli in Italia (dati JustWatch).")
        testa.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        bottone_c(testa.azioni, "⟳  Altri consigli", lambda: self.calcola(forza=True), width=150).pack(side="right")
        etichetta_lingua(testa.azioni, app).pack(side="right", padx=8)
        self.avviso = card(self, corner_radius=12)
        self.avviso.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        etichetta(self.avviso, "Senza la chiave TMDB i consigli sono solo serie TV e in inglese (TVmaze). Con la chiave "
                               "gratuita: film, serie e anime, consigli veri e tutto in italiano.", WARN, 12,
                  wraplength=900, justify="left").pack(side="left", padx=14, pady=10)
        bottone_c(self.avviso, "Metti tutto in italiano…", lambda: finestra_chiave(app, self.calcola), width=200
                  ).pack(side="right", padx=10)
        self.tab = ctk.CTkSegmentedButton(self, values=list(self.SCHEDE), command=lambda v: self._disegna(),
                                          height=32, font=font(12, True), selected_color=CINEMA,
                                          selected_hover_color=CINEMA_H, fg_color=CARD2, unselected_color=CARD2,
                                          text_color=TXT)
        self.tab.grid(row=2, column=0, sticky="w", pady=(0, 8))
        self.tab.set("Serie TV")
        self.area = ctk.CTkScrollableFrame(self, fg_color="transparent", scrollbar_button_color=LINE2)
        self.area.grid(row=3, column=0, sticky="nsew")
        for c in range(4):
            self.area.grid_columnconfigure(c, weight=1, uniform="c")
        self.mostra()
        if self.arch.analisi is None:
            self.arch.carica()

    def mostra(self):
        if not self.winfo_exists():
            return
        self.avviso.grid() if not tmdb.attivo() else self.avviso.grid_remove()
        if self.arch.analisi is None:
            svuota(self.area)
            if not cartella_media() or not os.path.isdir(cartella_media()):
                return cartella_vuota(self.area, self.app, None).grid(row=0, column=0, columnspan=4, pady=60)
            return vuoto(self.area, "⏳", "Leggo la libreria…", "").grid(row=0, column=0, columnspan=4, pady=60)
        self.calcola()

    def calcola(self, forza=False):
        if self.app._chiusura.is_set() or self.arch.analisi is None:
            return
        svuota(self.area)
        vuoto(self.area, "✨", "Cerco titoli adatti a te…", "").grid(row=0, column=0, columnspan=4, pady=60)

        def lavora():
            if self.app._chiusura.is_set():
                return
            try:
                c = media.consigliati_divisi(self.arch.analisi, self.arch.film, forza=forza)
            except Exception as exc:
                logging.exception("consigliati")
                c = {"serie": [], "anime": [], "film": []}
                if not self.app._chiusura.is_set():
                    self.app.stato(f"Consigli non disponibili: {exc}")
            if not self.app._chiusura.is_set():
                _programma_pagina(self, self.app, lambda: (setattr(self, "consigli", c), self._disegna()))
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="calcolo-consigli")

    def _disegna(self):
        if not self.winfo_exists() or self.consigli is None:
            return
        self.tab.configure(values=[f"{k} ({len(self.consigli.get(v, []))})" for k, v in self.SCHEDE.items()])
        scelta = self.tab.get().split(" (")[0] or "Serie TV"
        self.tab.set(f"{scelta} ({len(self.consigli.get(self.SCHEDE[scelta], []))})")
        voci = self.consigli.get(self.SCHEDE[scelta], [])
        svuota(self.area)
        if not voci:
            testo = "Per i film serve la chiave TMDB." if scelta == "Film" and not tmdb.attivo() else \
                "Nessun consiglio per ora: servono titoli riconosciuti online nella libreria e la connessione a internet."
            return vuoto(self.area, "✨", f"Nessun consiglio in «{scelta}»", testo).grid(row=0, column=0, columnspan=4,
                                                                                         pady=60)
        for k, i in enumerate(voci):
            f = card(self.area, corner_radius=12)
            f.grid(row=k // 4, column=k % 4, sticky="nsew", padx=4, pady=4)
            img = ctk.CTkLabel(f, text="🎬", width=150, height=220, fg_color=CARD2, corner_radius=10, font=font(26))
            img.pack(pady=(12, 6))
            if i.get("immagine"):
                mostra_locandina(img, i["immagine"], (150, 220))
            etichetta(f, i.get("nome") or i.get("titolo", ""), TXT, 14, True, wraplength=230, justify="center").pack(
                padx=10)
            meta = "  ·  ".join(str(x) for x in (i.get("anno"), f"★ {i['voto']}" if i.get("voto") else "",
                                                 i.get("stato")) if x)
            etichetta(f, meta, DIM, 11).pack()
            if i.get("perche"):
                etichetta(f, "Come le tue: " + ", ".join(i["perche"][:3]), CINEMA, 11, wraplength=230).pack(pady=(2, 0))
            if i.get("trama"):
                etichetta(f, i["trama"][:200] + ("…" if len(i["trama"]) > 200 else ""), DIM, 11, wraplength=230,
                          justify="left").pack(padx=10, pady=(4, 4))
            dove = etichetta(f, "", CINEMA, 11, wraplength=230, justify="center")
            dove.pack(padx=8)
            if i.get("id") and i.get("tipo") in ("serie", "film"):
                mostra_dove(dove, "movie" if i.get("tipo") == "film" else "tv", i["id"])
            az = ctk.CTkFrame(f, fg_color="transparent")
            az.pack(pady=(0, 10))
            voce = {"tipo": "film" if scelta == "Film" else "serie", "nome": i.get("nome") or i.get("titolo", ""),
                    "anno": i.get("anno"), "immagine": i.get("immagine"), "trama": i.get("trama", ""),
                    "url": i.get("url"), "tmdb_id": i.get("id") if i.get("tipo") in ("serie", "film") else None}
            from core import da_vedere
            gia = da_vedere.contiene(voce)
            b = bottone_c(az, "✓ In lista" if gia else "+ Da vedere", None, primario=not gia, width=100, height=26)
            b.configure(command=lambda v=voce, b=b: (da_vedere.aggiungi(v), b.configure(text="✓ In lista")))
            b.pack(side="left", padx=3)
            if i.get("id") and i.get("tipo") in ("serie", "film"):
                bottone_c(az, "▶ Trailer", lambda i=i: apri_trailer("movie" if i["tipo"] == "film" else "tv", i["id"],
                                                                     self.app), stile="fantasma", width=80,
                          height=26).pack(side="left", padx=3)
            elif i.get("url"):
                bottone_c(az, "Scheda", lambda u=i["url"]: webbrowser.open(u), stile="fantasma", width=80, height=26
                          ).pack(side="left", padx=3)


# =========================================================================== avvisi in sottofondo
def aggiungi_nuovi_in_lista(analisi, nuove):
    """Episodi appena usciti delle serie che stai seguendo (ne hai visto almeno uno) → «Da recuperare».
    Spariscono da soli dalla lista quando arrivano nella libreria."""
    from core import da_vedere
    per_nome = {s["nome"]: s for s in analisi}
    voci = []
    for data, nome, st, n, titolo in nuove:
        s = per_nome.get(nome)
        if not s or not s.get("n_visti"):
            continue
        i = s.get("info") or {}
        voci.append({"tipo": "episodio", "nome": nome, "stagione": st, "episodio": n, "titolo": titolo or "",
                     "uscita": data, "immagine": i.get("immagine"), "url": i.get("url"),
                     "tmdb_id": i.get("id") if i.get("fonte") == "tmdb" else None})
    return da_vedere.aggiungi(*voci) if voci else 0


def avvia_controllo_uscite(app, primo=120_000, ogni=6 * 3600 * 1000):
    """Ogni 6 ore controlla le uscite; la cancellazione automatica si arresta con MyCinema."""
    stop = getattr(app, "_chiusura", None)

    def chiusa():
        return stop is not None and stop.is_set()

    def controlla():
        if chiusa():
            return
        cartella = cartella_media()
        if cartella and os.path.isdir(cartella):
            def lavora():
                try:
                    if chiusa():
                        return
                    analisi, film = media.analizza_libreria(cartella)
                    if chiusa():
                        return
                    a = archivio(app)
                    if not a.in_corso:
                        a.analisi, a.film, a.quando = analisi, film, dt.datetime.now()
                    cancella_in_automatico(app, stop=stop)
                    if chiusa():
                        return
                    nuove = media.nuove_da_avvisare(analisi)
                    if nuove and impostazioni.carica().get("recupera_nuovi", True):
                        aggiungi_nuovi_in_lista(analisi, nuove)
                    if nuove and not chiusa():
                        testo = "; ".join(f"{s} S{st:02d}E{n:02d}" for _, s, st, n, _ in nuove[:3]) + (
                            f" e altri {len(nuove) - 3}" if len(nuove) > 3 else "")
                        app.notifica("Nuovi episodi usciti", testo)
                except Exception:
                    if not chiusa():
                        logging.exception("controllo uscite")
            ciclo_vita.avvia_thread(app, stop, lavora, nome="controllo-uscite-libreria")
        if not chiusa():
            ciclo_vita.programma(app, stop, ogni, controlla)
    if not chiusa():
        ciclo_vita.programma(app, stop, primo, controlla)


class FinestraPulizia(ctk.CTkToplevel):
    """Episodi e film già visti: scegli cosa cancellare per recuperare spazio."""

    def __init__(self, app, voci):
        super().__init__(app)
        self.app = app
        self.title("Già visti: li cancello?")
        self.geometry(f"760x600+{app.winfo_rootx() + 200}+{app.winfo_rooty() + 80}")
        self.configure(fg_color=tema.BG)
        self.transient(app)
        self.voci = voci
        etichetta(self, "Hai già visto questi: li cancello per recuperare spazio?", TXT, 16, True).pack(
            anchor="w", padx=20, pady=(16, 2))
        etichetta(self, "Quelli con la spunta li hai finiti (su Jellyfin o segnati a mano). Quelli senza spunta li hai "
                        "aperti con un lettore del PC: controlla tu. Restano segnati come «visti» nella Libreria.",
                  DIM, 12, anchor="w", justify="left", wraplength=710).pack(anchor="w", padx=20)
        self.elenco = ctk.CTkScrollableFrame(self, fg_color=CARD, corner_radius=12, scrollbar_button_color=LINE2)
        self.elenco.pack(fill="both", expand=True, padx=20, pady=10)
        self.scelte = []
        gruppo = None
        for v in voci:
            if v["serie"] != gruppo:
                gruppo = v["serie"]
                sezione(self.elenco, gruppo).pack(anchor="w", padx=8, pady=(8, 2))
            var = ctk.BooleanVar(value=v["sicuro"])
            from core import pulizia_visti
            riga = ctk.CTkFrame(self.elenco, fg_color="transparent")
            riga.pack(fill="x", padx=6)
            ctk.CTkCheckBox(riga, text=v["titolo"], variable=var, fg_color=CINEMA, hover_color=CINEMA_H,
                            border_color=LINE2, text_color=TXT, font=font(12), command=self._totale).pack(side="left")
            etichetta(riga, pulizia_visti.gb(v["dimensione"]), DIM, 11).pack(side="right", padx=6)
            if not v["sicuro"]:
                etichetta(riga, v["fonte"], WARN, 11).pack(side="right", padx=6)
            self.scelte.append((v, var))
        sotto = ctk.CTkFrame(self, fg_color="transparent")
        sotto.pack(fill="x", padx=20, pady=(0, 14))
        self.cestino = ctk.BooleanVar(value=impostazioni.carica().get("pulizia_cestino", True))
        ctk.CTkCheckBox(sotto, text="Nel Cestino (si possono recuperare)", variable=self.cestino, fg_color=CINEMA,
                        hover_color=CINEMA_H, border_color=LINE2, text_color=TXT, font=font(12)).pack(side="left")
        self.b_canc = bottone_c(sotto, "Cancella", self.cancella, width=170)
        self.b_canc.pack(side="right")
        bottone_c(sotto, "Tienili, non chiedere più", self.tieni, primario=False, width=190).pack(side="right", padx=8)
        bottone_c(sotto, "Più tardi", self.destroy, stile="fantasma", width=90).pack(side="right")
        self._totale()
        self.after(200, self.lift)

    def _scelti(self):
        return [v for v, var in self.scelte if var.get()]

    def _totale(self):
        from core import pulizia_visti
        scelti = self._scelti()
        self.b_canc.configure(text=f"Cancella {len(scelti)} ({pulizia_visti.gb(sum(v['dimensione'] for v in scelti))})",
                              state="normal" if scelti else "disabled")

    def tieni(self):
        from core import pulizia_visti
        pulizia_visti.tieni([v["percorso"] for v in self._scelti()] or [v["percorso"] for v, _ in self.scelte])
        self.destroy()
        archivio(self.app).carica()

    def cancella(self):
        from core import pulizia_visti, streaming
        scelti = self._scelti()
        if not scelti:
            return
        if not self.cestino.get() and not messagebox.askyesno(
                APP, f"Cancello definitivamente {len(scelti)} file, senza passare dal Cestino?\nNon si potranno "
                     "recuperare.", parent=self):
            return
        self.b_canc.configure(state="disabled", text="Cancello…")
        cestino = self.cestino.get()

        def lavora():
            stop = self.app._chiusura
            liberati, falliti = pulizia_visti.cancella(scelti, cestino, cartella_media(), logging.info, stop=stop)
            if stop.is_set():
                return
            streaming.aggiorna_librerie()
            if stop.is_set():
                return

            def fine():
                testo = f"Liberati {pulizia_visti.gb(liberati)}"
                if falliti:
                    testo += f" · {len(falliti)} non cancellati (forse aperti in un lettore)"
                if cestino and liberati:
                    testo += " · lo spazio torna libero quando svuoti il Cestino"
                self.app.stato(testo)
                if self.winfo_exists():
                    self.destroy()
                archivio(self.app).carica()
            _programma_pagina(self, self.app, fine)
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="pulizia-manuale-file")


def cancella_in_automatico(app, stop=None):
    """L'anteprima confermata e la pulizia scrivono nella libreria a turni distinti."""
    from core import identificazioni, rinomina_identificazione
    if not rinomina_identificazione.BLOCCO.acquire(blocking=False):
        return
    try:
        # Dopo un’interruzione, la libreria deve poter essere ripristinata prima della pulizia.
        if not identificazioni.spostamento_in_corso():
            _cancella_in_automatico(app, stop)
    except (OSError, ValueError):
        logging.warning("Pulizia automatica sospesa: registro delle identificazioni non leggibile")
    finally:
        rinomina_identificazione.BLOCCO.release()


def _cancella_in_automatico(app, stop=None):
    """Cancella i file maturi; interrompe prima di iniziare se MyCinema sta chiudendo."""
    from core import identificazioni, pulizia_visti, streaming, visti, profili, backup, android
    from contextlib import contextmanager
    if stop is not None and stop.is_set():
        return
    imp = impostazioni.carica()
    if not imp.get("auto_cancella", True):
        return
    if getattr(getattr(app, "archivio_media", None), "in_corso", False):
        return
    if getattr(app, "guardando", False) or getattr(app, "gioco", False):
        # Mentre guardi (o giochi) niente cancellazioni: ognuna fa rileggere a Jellyfin tutta la libreria (e interrompe le
        # anteprime), e scrive sul disco da cui arriva il video. Le faccio tutte insieme quando hai finito.
        if not getattr(app, "_pulizia_in_attesa", False):
            logging.info("stai guardando: la pulizia automatica aspetta che hai finito")
        app._pulizia_in_attesa = True
        return
    app._pulizia_in_attesa = False
    try:
        contesto = profili.contesto_attivo()
        storico = visti.carica(rigorosa=True)
        if storico.get("conflitto_inventario"):
            return
        if backup.indipendenza_fisica(android.cartella_dati(), backup.destinazione()) is not True:
            logging.warning("Pulizia automatica sospesa: disco backup non indipendente o non verificato")
            return
        avanti = max(1, min(5, int(imp.get("auto_cancella_dopo", 1))))
        voci = pulizia_visti.da_cancellare_in_automatico(cartella_media(), avanti,
                                                         subito=imp.get("cancella_finiti") == "subito")
        voci += pulizia_visti.residui_serie_finite(cartella_media())
        for voce in voci:
            voce['identita_file'] = pulizia_visti.identita_file(voce['percorso'])
    except Exception:
        if stop is None or not stop.is_set():
            logging.exception("cancellazione automatica")
        return
    protetti = identificazioni.percorsi_protetti()
    if protetti:
        voci = [v for v in voci if identificazioni.percorso_canonico(v["percorso"]) not in protetti]
    if not voci or (stop is not None and stop.is_set()):
        return
    # La preferenza potrebbe essere cambiata mentre il disco veniva letto.
    if not impostazioni.carica().get("auto_cancella", True):
        return
    @contextmanager
    def verifica(voce):
        with profili.mantieni_attivo(), visti._blocco:
            try:
                ammessa = (profili.contesto_attivo() == contesto
                           and visti.carica(rigorosa=True) == storico
                           and not storico.get("conflitto_inventario")
                           and identificazioni.percorso_canonico(voce["percorso"]) not in identificazioni.percorsi_protetti()
                           and impostazioni.carica().get("auto_cancella", True)
                           and impostazioni.carica().get("pulizia_cestino", True) is imp.get("pulizia_cestino", True)
                           and not getattr(app, "guardando", False)
                           and not getattr(app, "gioco", False))
            except (OSError, ValueError, RuntimeError, TypeError):
                ammessa = False
            yield ammessa

    liberati, falliti = pulizia_visti.cancella(
        voci, imp.get("pulizia_cestino", True), cartella_media(), logging.info, stop=stop,
        verifica=verifica)
    if stop is not None and stop.is_set():
        return
    fatti = [v for v in voci if v not in [f[0] for f in falliti]]
    if fatti:
        streaming.aggiorna_librerie([(v["percorso"], "Deleted") for v in fatti])
        if stop is not None and stop.is_set():
            return
        nomi = ", ".join(v["titolo"] for v in fatti[:3]) + (f" e altri {len(fatti) - 3}" if len(fatti) > 3 else "")
        dove = "in quarantena" if imp.get("pulizia_cestino", True) else "eliminati"
        app.after(0, lambda: (app.notifica("Pulizia automatica", f"{nome_libero(liberati)} liberati ({dove}): {nomi}"),
                              archivio(app).carica()) if stop is None or not stop.is_set() else None)


def nome_libero(byte):
    from core import pulizia_visti
    return pulizia_visti.gb(byte)


def controlla_pulizia(app):
    """Se ci sono file già visti, lo dico (al massimo ogni 6 ore) e apro la finestra per scegliere."""
    if getattr(app, "_chiusura", None) is not None and app._chiusura.is_set():
        return
    from core import pulizia_visti
    imp = impostazioni.carica()
    if not imp.get("pulizia_chiedi", True) or getattr(app, "_pulizia_aperta", False):
        return
    if imp.get("auto_cancella", True) and getattr(app, "nuova_grafica", lambda: False)():
        return   # si cancellano già da soli; a mano: Impostazioni › Pulizia automatica
        return
    try:
        voci = pulizia_visti.da_avvisare(cartella_media())
    except Exception:
        logging.exception("pulizia visti")
        return
    attesa = pulizia_visti.avviso_in_attesa()
    if not voci and attesa and not getattr(app, "_pulizia_ricontrollo", False):
        app._pulizia_ricontrollo = True

        def ricontrolla():
            app._pulizia_ricontrollo = False
            from core import ciclo_vita
            ciclo_vita.avvia_thread(app, getattr(app, "_chiusura", None), lambda: controlla_pulizia(app), nome="gia-visti")
        app.after(0, lambda: app.after(int(attesa * 1000) + 5000, ricontrolla))
    if not voci:
        return
    peso = pulizia_visti.gb(sum(v["dimensione"] for v in voci))
    app.after(0, lambda: app.notifica("Già visti", f"{len(voci)} file che hai già visto occupano {peso}: "
                                                   "apri MyCinema per scegliere se cancellarli."))

    if getattr(app, "nuova_grafica", lambda: False)():
        return   # nella nuova grafica la scelta è nell'avviso in cima alla Home
    tutti = pulizia_visti.candidati(cartella_media()) or voci

    def apri():
        app._pulizia_aperta = True
        fin = FinestraPulizia(app, tutti)
        fin.bind("<Destroy>", lambda e: setattr(app, "_pulizia_aperta", False) if e.widget is fin else None)
    app.after(0, apri)


# =========================================================================== raccolta
class PaginaRaccolta(ctk.CTkFrame):
    """Prende episodi, film e anime da altre cartelle e li mette catalogati nella cartella dei film."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.lavorando = False
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        testa = intestazione(self, "Raccolta", "Episodi, film e anime che arrivano da altre cartelle finiscono da soli "
                                               "nella tua cartella dei film, già catalogati.")
        testa.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.b_ora = bottone_c(testa.azioni, "📥  Raccogli ora", self.raccogli, width=150)
        self.b_ora.pack(side="right")
        self.auto = ctk.BooleanVar(value=impostazioni.carica().get("raccolta_auto", True))
        ctk.CTkCheckBox(testa.azioni, text="In automatico (ogni 10 min)", variable=self.auto, fg_color=CINEMA,
                        hover_color=CINEMA_H, border_color=LINE2, text_color=TXT, font=font(12),
                        command=lambda: impostazioni.imposta("raccolta_auto", self.auto.get())).pack(side="right",
                                                                                                    padx=14)
        self.area = ctk.CTkScrollableFrame(self, fg_color="transparent", scrollbar_button_color=LINE2)
        self.area.grid(row=1, column=0, sticky="nsew")
        self.area.grid_columnconfigure(0, weight=1)
        self.l_stato = etichetta(self, "", DIM, 12, anchor="w")
        self.l_stato.grid(row=2, column=0, sticky="ew", pady=(6, 0))
        self.mostra()

    # ------------------------------------------------------------------ disegno
    def mostra(self):
        from core import raccolta
        if not self.winfo_exists():
            return
        svuota(self.area)
        dest = raccolta.destinazione(cartella_media())
        r = 0
        # Persistent pending review is independent of recent arrivals.
        st = raccolta.stato()
        dubbi = [v for v in st["da_controllare"].values() if os.path.exists(v["sorgente"])]
        f = card(self.area, corner_radius=14)
        f.grid(row=r, column=0, sticky="ew", pady=(0, 10))
        r += 1
        t = ctk.CTkFrame(f, fg_color="transparent")
        t.pack(fill="x", padx=16, pady=(12, 4))
        etichetta(t, "Acquisizioni pendenti", TXT, 15, True).pack(side="left")
        pillola(t, str(len(dubbi)), WARN if dubbi else DIM).pack(side="left", padx=8)
        etichetta(f, "Non sono sicuro di questi: non li sposto finché non me lo dici tu." if dubbi
                  else "Nessuna acquisizione in attesa di conferma.", DIM, 12,
                  anchor="w").pack(anchor="w", padx=16, pady=(0, 6))
        for v in sorted(dubbi, key=lambda x: x["rel"].lower()):
            self._riga_dubbio(f, v)
        ctk.CTkFrame(f, height=8, fg_color="transparent").pack()

        # destinazione
        f = card(self.area, corner_radius=14)
        f.grid(row=r, column=0, sticky="ew", pady=(0, 10))
        r += 1
        etichetta(f, "Dove li porto", TXT, 15, True).pack(anchor="w", padx=16, pady=(12, 0))
        riga_d = ctk.CTkFrame(f, fg_color=CARD2, corner_radius=10)
        riga_d.pack(fill="x", padx=12, pady=(6, 12))
        etichetta(riga_d, "📁  " + (dest or "Nessuna cartella scelta"), TXT, 13, anchor="w").pack(side="left", padx=10, pady=8)
        bottone_c(riga_d, "Cambia…", self.cambia_destinazione, primario=False, width=100).pack(side="right", padx=6)
        if raccolta.destinazione_scelta():
            bottone_c(riga_d, "Usa la libreria", lambda: self._salva_destinazione(""),
                      stile="fantasma", width=120).pack(side="right", padx=6)
        # cartelle sorgente
        f = card(self.area, corner_radius=14)
        f.grid(row=r, column=0, sticky="ew", pady=(0, 10))
        r += 1
        etichetta(f, "Da dove prendo i file", TXT, 15, True).pack(anchor="w", padx=16, pady=(12, 0))
        etichetta(f, "«Sposta» li toglie da qui; «Copia» li lascia anche qui (meglio per i "
                     "torrent che continui a condividere).", DIM, 12, anchor="w", justify="left",
                  wraplength=900).pack(anchor="w", padx=16, pady=(2, 8))
        for c in raccolta.cartelle():
            riga = ctk.CTkFrame(f, fg_color=CARD2, corner_radius=10)
            riga.pack(fill="x", padx=12, pady=2)
            esiste = os.path.isdir(c["percorso"])
            etichetta(riga, ("📁  " if esiste else "⚠  ") + c["percorso"], TXT if esiste else WARN, 13,
                      anchor="w").pack(side="left", padx=10, pady=8)
            ctk.CTkButton(riga, text="✕", width=30, height=26, fg_color="transparent", hover_color=CARD,
                          text_color=DIM, command=lambda p=c["percorso"]: (raccolta.togli_cartella(p),
                                                                          self.mostra())).pack(side="right", padx=6)
            modo = ctk.CTkSegmentedButton(riga, values=["Sposta", "Copia"], height=26, font=font(12, True),
                                          selected_color=CINEMA, selected_hover_color=CINEMA_H, fg_color=CARD,
                                          unselected_color=CARD, text_color=TXT,
                                          command=lambda v, p=c["percorso"]: raccolta.aggiungi_cartella(
                                              p, "copia" if v == "Copia" else "sposta"))
            modo.set("Copia" if c.get("modo") == "copia" else "Sposta")
            modo.pack(side="right", padx=6)
        az = ctk.CTkFrame(f, fg_color="transparent")
        az.pack(fill="x", padx=12, pady=(6, 12))
        bottone_c(az, "+  Aggiungi cartella…", self.aggiungi, primario=False, width=180).pack(side="left")
        for p in raccolta.suggerite():
            bottone_c(az, f"+ {p}", lambda p=p: (raccolta.aggiungi_cartella(p, "sposta"), self.mostra()),
                stile="fantasma", width=60).pack(side="left", padx=6)

        # ultimi arrivi
        storico = list(reversed(st["storico"]))[:40]
        f = card(self.area, corner_radius=14)
        f.grid(row=r, column=0, sticky="ew", pady=(0, 10))
        etichetta(f, "Ultimi arrivi", TXT, 15, True).pack(anchor="w", padx=16, pady=(12, 6))
        if not storico:
            etichetta(f, "Ancora niente. Aggiungi una cartella e premi «Raccogli ora».", DIM, 12).pack(
                anchor="w", padx=16, pady=(0, 12))
        for o in storico:
            riga = ctk.CTkFrame(f, fg_color="transparent")
            riga.pack(fill="x", padx=12, pady=1)
            icona = "📋" if o["modo"] == "copia" else "➜"
            etichetta(riga, f"{icona}  {o['nuovo']}", TXT, 12, anchor="w").pack(side="left", padx=4)
            etichetta(riga, o["quando"], DIM, 11).pack(side="left", padx=8)
            bottone_c(riga, "Annulla", lambda o=o: self._annulla(o), stile="fantasma", width=80,
                      height=24).pack(side="right")
        ctk.CTkFrame(f, height=8, fg_color="transparent").pack()

    def _riga_dubbio(self, master, v):
        from core import raccolta
        riga = ctk.CTkFrame(master, fg_color=CARD2, corner_radius=10)
        riga.pack(fill="x", padx=12, pady=2)
        sx = ctk.CTkFrame(riga, fg_color="transparent")
        sx.pack(side="left", fill="x", expand=True, padx=10, pady=6)
        etichetta(sx, v["rel"], TXT, 12, True, anchor="w", wraplength=620, justify="left").pack(anchor="w")
        if v.get("nuovo"):
            etichetta(sx, f"→ {v['nuovo']}", ACC, 12, anchor="w", wraplength=620, justify="left").pack(anchor="w")
        etichetta(sx, v.get("motivo", ""), WARN, 11, anchor="w").pack(anchor="w")
        dx = ctk.CTkFrame(riga, fg_color="transparent")
        dx.pack(side="right", padx=8)
        if raccolta.confermabile(v, raccolta.destinazione(cartella_media())):
            bottone_c(dx, "Va bene", lambda: self._lavora(lambda: raccolta.conferma(v, stop=self.app._chiusura, app=self.app, dopo=lambda fatti: accoda_home_raccolta(self.app, fatti)), "Sposto…"), width=90,
                      height=26).pack(side="left", padx=2)
        if v.get("tipo") == "episodio":
            bottone_c(dx, "Nome serie…", lambda: self._correggi(v), primario=False, width=110,
                      height=26).pack(side="left", padx=2)
        bottone_c(dx, "Lascia stare", lambda: (raccolta.ignora(v, verifica_revisione=True), self.mostra()), stile="fantasma", width=100,
                  height=26).pack(side="left", padx=2)

    # ------------------------------------------------------------------ azioni
    def aggiungi(self):
        from core import raccolta
        c = filedialog.askdirectory(title="Cartella da cui prendere episodi, film e anime")
        if not c:
            return
        errore = raccolta.conflitto(c, raccolta.destinazione(cartella_media()))
        if errore:
            messagebox.showwarning(APP, errore)
            return
        raccolta.aggiungi_cartella(c, "sposta")
        self.mostra()

    def cambia_destinazione(self):
        from core import raccolta
        c = filedialog.askdirectory(title="Cartella dove portare episodi, film e anime")
        if not c:
            return
        c = os.path.normpath(c)
        for x in raccolta.cartelle():
            errore = raccolta.conflitto(x["percorso"], c)
            if errore:
                messagebox.showwarning(APP, f"{errore}\n({x['percorso']})")
                return
        self._salva_destinazione(c)

    def _salva_destinazione(self, percorso):
        from core import raccolta
        try:
            raccolta.imposta_destinazione(percorso)
        except OSError as exc:
            messagebox.showwarning(APP, str(exc))
            return
        self.mostra()

    def _correggi(self, v):
        from core import raccolta
        d = ctk.CTkInputDialog(text=f"Come si chiama la serie?\n{v['rel']}", title="Nome della serie")
        nome = (d.get_input() or "").strip()
        if nome:
            if raccolta.rinomina_serie(v, nome, verifica_revisione=True):
                self.raccogli()
            else:
                self.mostra()

    def _annulla(self, o):
        from core import raccolta
        if self.lavorando or self.app._chiusura.is_set():
            return
        self.lavorando = True
        self.l_stato.configure(text="Verifica e ripristino del file…")

        def finito(errore):
            if self.app._chiusura.is_set() or not self.winfo_exists():
                return
            self.lavorando = False
            if errore is None:
                self.app.stato("Annullato: " + o["nuovo"])
            else:
                messagebox.showerror(APP, f"Non riesco a rimetterlo a posto: {errore}")
            self.mostra()
            archivio(self.app).carica()

        def lavora():
            errore = None
            try:
                raccolta.annulla(o, stop=self.app._chiusura, app=self.app)
            except Exception as exc:
                logging.exception("annullamento raccolta")
                errore = str(exc)
            if not self.app._chiusura.is_set():
                self.after(0, lambda: finito(errore))

        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="raccolta-annulla")

    def _lavora(self, fn, testo):
        if self.lavorando or self.app._chiusura.is_set():
            return
        self.lavorando = True
        self.l_stato.configure(text=testo)

        def lavora():
            try:
                fatti = fn() or []
                if not self.app._chiusura.is_set():
                    self.after(0, lambda: self._finito(fatti, None) if not self.app._chiusura.is_set() else None)
            except Exception as exc:
                logging.exception("raccolta")
                if not self.app._chiusura.is_set():
                    self.after(0, lambda exc=exc: self._finito([], exc) if not self.app._chiusura.is_set() else None)
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="raccolta-manuale")

    def _finito(self, fatti, errore):
        if self.app._chiusura.is_set():
            return
        self.lavorando = False
        if errore:
            self.l_stato.configure(text=f"Errore: {errore}")
        else:
            self.l_stato.configure(text=f"Fatto: {len(fatti)} file portati nella cartella dei film." if fatti else
                                   "Niente di nuovo da portare.")
        if fatti:
            dopo_raccolta(self.app, fatti, avvisa=False)
        self.mostra()

    def raccogli(self):
        from core import raccolta
        dest = raccolta.destinazione(cartella_media())
        if not dest or not os.path.isdir(dest):
            messagebox.showinfo(APP, "Scegli prima la cartella di destinazione (Raccolta › Cambia…).")
            return

        def log(t):
            if not self.app._chiusura.is_set():
                self.after(0, lambda: self.l_stato.configure(text=t)
                           if self.winfo_exists() and not self.app._chiusura.is_set() else None)

        def fn():
            return raccolta.raccogli(dest, log, stop=self.app._chiusura, app=self.app,
                                     dopo=lambda fatti: accoda_home_raccolta(self.app, fatti))[0]
        self._lavora(fn, "Cerco file nuovi nelle cartelle…")


def _riassunto(fatti):
    nomi = []
    for v in fatti:
        if v.get("tipo") == "episodio" and v.get("serie"):
            nomi.append(f"{v['serie']} S{v['stagione']:02d}E{v['episodio']:02d}")
        else:
            nomi.append(os.path.splitext(os.path.basename(v["nuovo"]))[0])
    return ", ".join(nomi[:3]) + (f" e altri {len(nomi) - 3}" if len(nomi) > 3 else "")


def accoda_home_raccolta(app, fatti):
    """Una richiesta di refresh per acquisizione, sul thread UI; Archivio accorpa le letture sovrapposte."""
    if fatti and not app._chiusura.is_set():
        app.after(0, lambda: archivio(app).carica() if not app._chiusura.is_set() else None)


def dopo_raccolta(app, fatti, avvisa=True):
    """Dopo aver portato file nuovi: Jellyfin li vede subito, la libreria si aggiorna, arriva un avviso."""
    if app._chiusura.is_set():
        return
    from core import streaming
    nuovi = [(v["destinazione"], "Created") for v in fatti if v.get("destinazione")]
    ciclo_vita.avvia_thread(app, app._chiusura, streaming.aggiorna_librerie,
                            args=(nuovi or None,), kwargs={"stop": app._chiusura},
                            nome="aggiornamento-librerie-raccolta")
    archivio(app).carica()
    if app._chiusura.is_set():
        return
    if any(v.get("tipo") == "film" for v in fatti):   # film nuovi: tra qualche minuto aggiorno le saghe sulla TV
        ciclo_vita.programma(app, app._chiusura, 5 * 60_000, lambda: crea_saghe(app))
    if avvisa:
        from core import raccolta
        if isinstance(getattr(app, "_notifiche_serie", None), raccolta.PianificatoreNotificheSerie):
            fatti = [v for v in fatti if not raccolta.episodio_notificabile(v) and not v.get("sottotitolo")]
        if fatti:
            app.notifica("Nuovi arrivi nella libreria", _riassunto(fatti))


def crea_saghe(app, avvisa=False):
    """Saghe della libreria → Collezioni in Jellyfin (in sottofondo)."""
    stop = getattr(app, "_chiusura", None)
    if stop is not None and stop.is_set():
        return
    from core import streaming
    arc = archivio(app)
    if not arc.film or not tmdb.attivo() or not streaming.token_disponibile():
        if avvisa and (stop is None or not stop.is_set()):
            app.after(0, lambda: app.stato("Per le saghe servono la libreria caricata, la chiave TMDB e Jellyfin."))
        return

    def lavora():
        if stop is not None and stop.is_set():
            return
        try:
            n = streaming.crea_collezioni(media.saghe_libreria(arc.film), logging.info, stop=stop)
            testo = f"Saghe sulla TV: {n} collezioni pronte in Jellyfin." if n else \
                "Nessuna saga con almeno due film nella libreria (o Jellyfin non ha ancora letto i film)."
        except Exception as exc:
            logging.exception("saghe")
            testo = f"Saghe non create: {exc}"
        if stop is not None and stop.is_set():
            return

        def aggiorna_ui():
            if stop is not None and stop.is_set():
                return
            if avvisa:
                messagebox.showinfo(APP, testo)
            app.stato(testo)

        app.after(0, aggiorna_ui)
    ciclo_vita.avvia_thread(app, stop, lavora, nome="creazione-saghe")


def avvia_raccolta_automatica(app, primo_s=90):
    """La Raccolta parte quando nelle cartelle arriva o finisce un file (avvisi di Windows, senza rileggere le
    cartelle di continuo), più un controllo completo ogni 2 ore. Mentre guardi qualcosa aspetta."""
    from core import coordinatore, osserva, raccolta

    def quali():
        if app._chiusura.is_set() or not impostazioni.carica().get("raccolta_auto", True):
            return []
        return [c["percorso"] for c in raccolta.cartelle()]

    def giro():
        if app._chiusura.is_set():
            return
        dest = raccolta.destinazione(cartella_media())
        pg = app.pagine.get("raccolta") if hasattr(app.pagine, "get") else None
        if not (impostazioni.carica().get("raccolta_auto", True) and raccolta.cartelle() and dest
                and os.path.isdir(dest)):
            return
        if (pg and pg.lavorando) or raccolta.in_corso() or coordinatore.occupato(app, ignora="Raccolta"):
            oss.ricontrolla_alle = time.time() + 5 * 60   # ci riprovo fra 5 minuti
            return
        try:
            prima = len(raccolta.stato()["da_controllare"])
            fatti, dubbi = raccolta.raccogli(dest, logging.info, stop=app._chiusura, app=app,
                                             dopo=lambda fatti: accoda_home_raccolta(app, fatti))
        except coordinatore.Occupato:
            oss.ricontrolla_alle = time.time() + 5 * 60
            return
        except InterruptedError:
            if app._chiusura.is_set():
                return
            raise
        if app._chiusura.is_set():
            return
        if fatti:
            app.after(0, lambda: dopo_raccolta(app, fatti))
        if len(dubbi) > prima:
            app.after(0, lambda: app.notifica("Raccolta: da controllare",
                                              f"{len(dubbi) - prima} file nuovi aspettano una conferma",
                                              click=raccolta._link_pendenti_telefono(app)))
            try:   # sul telefono, con «Va bene» e «Lascia stare»
                raccolta.avvisa_telefono(dubbi, app=app, stop=app._chiusura)
            except Exception:
                logging.exception("raccolta: avviso sul telefono")
        if pg and (fatti or len(dubbi) != prima):
            app.after(0, pg.mostra)

    oss = osserva.Osservatore(quali, giro, primo_s=primo_s)
    app.osservatore_raccolta = oss
    if not app._chiusura.is_set():
        oss.start()


# =========================================================================== controllo file
class PaginaControllo(ctk.CTkFrame):
    """Per ogni file: la TV lo legge? c'è l'audio italiano? ci sono i sottotitoli italiani? E come sistemarlo."""
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.risultati = None
        self.lavorando = False
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        testa = intestazione(self, "Controllo file", "La TV li legge senza conversioni? C'è l'audio italiano? Ci sono "
                                                     "i sottotitoli italiani? E un clic per sistemarli.")
        testa.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.b_via = bottone_c(testa.azioni, "🔎  Controlla la libreria", self.controlla, width=200)
        self.b_via.pack(side="right")
        bottone_c(testa.azioni, "Account sottotitoli…", self.account, primario=False, width=170).pack(side="right",
                                                                                                    padx=8)
        bottone_c(testa.azioni, "Sincronizza sottotitoli", self.sincronizza, primario=False, width=180).pack(
            side="right")
        self.area = ctk.CTkScrollableFrame(self, fg_color="transparent", scrollbar_button_color=LINE2)
        self.area.grid(row=1, column=0, sticky="nsew")
        self.area.grid_columnconfigure(0, weight=1)
        self.l_stato = etichetta(self, "", DIM, 12, anchor="w")
        self.l_stato.grid(row=2, column=0, sticky="ew", pady=(6, 0))
        self.mostra()

    # ------------------------------------------------------------------ disegno
    def mostra(self):
        from core import controllo_file
        if not self.winfo_exists():
            return
        svuota(self.area)
        if not cartella_media() or not os.path.isdir(cartella_media()):
            return cartella_vuota(self.area, self.app, None).grid(row=0, column=0, pady=60)
        if not controllo_file.disponibile():
            return vuoto(self.area, "🧰", "Serve Jellyfin per leggere le tracce dei file",
                         "Installalo dalla pagina «TV e streaming»: porta con sé gli strumenti (ffprobe/ffmpeg) che "
                         "uso per il controllo.").grid(row=0, column=0, pady=60)
        if self.risultati is None:
            return vuoto(self.area, "🔎", "Premi «Controlla la libreria»",
                         "Leggo le tracce audio, video e sottotitoli di ogni file (la prima volta ci vuole qualche "
                         "minuto, poi solo per i file nuovi).").grid(row=0, column=0, pady=60)
        gruppi = [
            ("La TV non li legge direttamente", BAD, lambda p: p["tipo"] in ("tv_audio", "tv_video") and p["grave"],
             "Jellyfin li converte a ogni visione (con la scheda video è fluido). Per l'audio DTS/TrueHD puoi "
             "sistemarli una volta per tutte: converto solo l'audio, il video resta identico."),
            ("Senza audio italiano", WARN, lambda p: p["tipo"] == "no_ita", ""),
            ("Senza sottotitoli italiani", WARN, lambda p: p["tipo"] == "no_sub_ita",
             "Solo i file senza audio italiano. Li scarico da OpenSubtitles (account gratuito)."),
            ("Da tenere d'occhio", DIM, lambda p: not p["grave"] and p["tipo"] != "no_sub_ita", ""),
        ]
        ok = sum(1 for r in self.risultati if not r["problemi"] and not r["info"].get("errore"))
        f = card(self.area, corner_radius=12)
        f.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        etichetta(f, f"{len(self.risultati)} file controllati  ·  {ok} perfetti", TXT, 14, True).pack(
            side="left", padx=14, pady=10)
        r = 1
        for titolo, colore, filtro, spiega in gruppi:
            voci = [(x, [p for p in x["problemi"] if filtro(p)]) for x in self.risultati]
            voci = [(x, ps) for x, ps in voci if ps]
            if not voci:
                continue
            f = card(self.area, corner_radius=12)
            f.grid(row=r, column=0, sticky="ew", pady=4)
            r += 1
            t = ctk.CTkFrame(f, fg_color="transparent")
            t.pack(fill="x", padx=14, pady=(10, 2))
            etichetta(t, titolo, TXT, 15, True).pack(side="left")
            pillola(t, str(len(voci)), colore).pack(side="left", padx=8)
            if titolo.startswith("La TV"):
                audio = [x for x, ps in voci if any(p["tipo"] == "tv_audio" for p in ps)]
                if audio:
                    bottone_c(t, f"Sistema l'audio di tutti ({len(audio)})", lambda a=audio: self.sistema(a),
                              width=220, height=26).pack(side="right")
            if titolo.startswith("Senza sottotitoli"):
                bottone_c(t, f"Scarica per tutti ({len(voci)})", lambda v=[x for x, _ in voci]: self.sottotitoli(v),
                          width=180, height=26).pack(side="right")
            if spiega:
                etichetta(f, spiega, DIM, 11, anchor="w", justify="left", wraplength=900).pack(anchor="w", padx=14)
            for x, ps in voci[:80]:
                riga = ctk.CTkFrame(f, fg_color=CARD2, corner_radius=8)
                riga.pack(fill="x", padx=10, pady=2)
                sx = ctk.CTkFrame(riga, fg_color="transparent")
                sx.pack(side="left", fill="x", expand=True, padx=10, pady=5)
                etichetta(sx, x["rel"], TXT, 12, True, anchor="w").pack(anchor="w")
                etichetta(sx, "  ·  ".join(p["testo"] for p in ps), colore if colore != DIM else DIM, 11,
                          anchor="w", wraplength=760, justify="left").pack(anchor="w")
                if any(p["tipo"] == "tv_audio" for p in ps) and titolo.startswith("La TV"):
                    bottone_c(riga, "Sistema audio", lambda x=x: self.sistema([x]), primario=False, width=120,
                              height=26).pack(side="right", padx=8)
                if any(p["tipo"] == "no_sub_ita" for p in ps):
                    bottone_c(riga, "Scarica sottotitoli", lambda x=x: self.sottotitoli([x]), primario=False,
                              width=140, height=26).pack(side="right", padx=8)
            if len(voci) > 80:
                etichetta(f, f"… e altri {len(voci) - 80}", DIM, 11).pack(anchor="w", padx=14)
            ctk.CTkFrame(f, height=8, fg_color="transparent").pack()

    # ------------------------------------------------------------------ azioni
    def _stato(self, testo):
        if self.app._chiusura.is_set():
            return
        _programma_pagina(self, self.app,
                          lambda: self.l_stato.configure(text=testo) if self.winfo_exists() else None)

    def _in_sottofondo(self, fn, fine_testo):
        if self.app._chiusura.is_set() or self.lavorando:
            return
        self.lavorando = True
        self.b_via.configure(state="disabled")

        def lavora():
            if self.app._chiusura.is_set():
                return
            try:
                testo = fn() or fine_testo
            except Exception as exc:
                logging.exception("controllo file")
                testo = f"Errore: {exc}"

            if self.app._chiusura.is_set():
                return

            def fine():
                self.lavorando = False
                if self.winfo_exists():
                    self.b_via.configure(state="normal")
                    self.l_stato.configure(text=testo)
                    self.mostra()
            _programma_pagina(self, self.app, fine)
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="controllo-file")

    def controlla(self):
        from core import controllo_file

        def fn():
            self.risultati = controllo_file.controlla_cartella(
                cartella_media(), lambda i, n, nome: self._stato(f"Controllo {i} di {n}: {nome}"))
            gravi = sum(1 for r in self.risultati if any(p["grave"] for p in r["problemi"]))
            return f"Controllati {len(self.risultati)} file: {gravi} da sistemare."
        self._in_sottofondo(fn, "")

    def _ricontrolla(self, voci):
        from core import controllo_file
        for x in voci:
            if self.app._chiusura.is_set():
                break
            try:
                x["info"] = controllo_file.leggi(x["percorso"])
                x["problemi"] = controllo_file.valuta(x["info"], controllo_file.sottotitoli_esterni(x["percorso"]))
            except Exception:
                pass

    def sistema(self, voci):
        from core import controllo_file, streaming
        if not messagebox.askyesno(APP, f"Converto l'audio DTS/TrueHD di {len(voci)} file in Dolby Digital Plus "
                                        "(la TV lo legge). Il video resta identico; l'originale va nel Cestino.\n\n"
                                        "Ci vuole circa un minuto per file. Procedo?"):
            return

        def fn():
            fatti, errori = 0, []
            for i, x in enumerate(voci, 1):
                if self.app._chiusura.is_set():
                    break
                try:
                    nuovo = controllo_file.sistema_audio(
                        x["percorso"], self._stato,
                        lambda f, i=i: self._stato(f"Audio {i} di {len(voci)}: {os.path.basename(x['percorso'])} "
                                                   f"({f:.0%})"))
                    if nuovo:
                        x["percorso"] = nuovo
                        fatti += 1
                except Exception as exc:
                    errori.append(f"{os.path.basename(x['percorso'])}: {exc}")
            self._ricontrolla(voci)
            streaming.aggiorna_librerie()
            return f"Audio sistemato in {fatti} file." + (f" Non riusciti: {len(errori)} ({errori[0]})" if errori else "")
        self._in_sottofondo(fn, "")

    def sincronizza(self):
        """Riallinea al parlato tutti i sottotitoli italiani esterni (.it.srt) della libreria."""
        from core import controllo_file, sincronia_sub
        ffmpeg = controllo_file._strumento("ffmpeg")
        if not ffmpeg:
            return messagebox.showinfo(APP, "Serve Jellyfin (porta con sé ffmpeg): installalo da «TV e streaming».")
        coppie = []
        for radice, _, nomi in os.walk(cartella_media()):
            for n in nomi:
                if os.path.splitext(n)[1].lower() in catalogo.VIDEO:
                    v = os.path.join(radice, n)
                    for e in controllo_file.sottotitoli_esterni(v):
                        if e["lingua"] in controllo_file.LINGUA_ITA and e["percorso"].lower().endswith(".srt"):
                            coppie.append((v, e["percorso"]))
        if not coppie:
            return messagebox.showinfo(APP, "Non ci sono sottotitoli italiani esterni (.it.srt) nella libreria.")
        if not messagebox.askyesno(APP, f"Controllo e riallineo {len(coppie)} sottotitoli italiani al parlato dei "
                                        "video (circa 20 secondi l'uno). Quelli già giusti restano come sono; degli "
                                        "altri tengo una copia .srt.bak. Procedo?"):
            return

        def fn():
            spostati, giusti, dubbi = 0, 0, 0
            for i, (v, srt) in enumerate(coppie, 1):
                if self.app._chiusura.is_set():
                    break
                self._stato(f"Sottotitoli {i} di {len(coppie)}: {os.path.basename(v)}")
                try:
                    esito = sincronia_sub.sincronizza(v, srt, ffmpeg, stop=self.app._chiusura)
                except InterruptedError:
                    break
                except Exception:
                    dubbi += 1
                    continue
                if esito.startswith("spostato"):
                    spostati += 1
                elif esito.startswith("già"):
                    giusti += 1
                else:
                    dubbi += 1
            return f"Sottotitoli: {spostati} riallineati, {giusti} già giusti, {dubbi} lasciati com'erano."
        self._in_sottofondo(fn, "")

    def _dove(self, x):
        """Serie/stagione/episodio (o film) del file, con l'id TMDB se c'è: servono per cercare i sottotitoli."""
        a = catalogo.analizza(x["rel"])
        dove = {}
        if a.get("tipo") == "episodio":
            dove = {"serie": a["serie"], "stagione": a["stagione"], "episodio": a["episodio"]}
            try:
                sc = media.scheda_serie(a["serie"], media._carica_cache())
                if sc and sc.get("stato_it") is not None:
                    dove["tmdb_id"] = sc.get("id")
            except Exception:
                pass
        elif a.get("tipo") == "film":
            dove = {"titolo": a.get("titolo"), "anno": a.get("anno")}
            if tmdb.attivo():
                try:
                    f = tmdb.cerca_film(a.get("titolo", ""), a.get("anno"))
                    if f:
                        dove["tmdb_id"] = f["id"]
                except RuntimeError:
                    pass
        return dove

    def sottotitoli(self, voci):
        from core import sottotitoli
        if not sottotitoli.configurato():
            self.account(poi=lambda: self.sottotitoli(voci))
            return

        def fn():
            fatti, non_trovati, errore = 0, 0, None
            for i, x in enumerate(voci, 1):
                self._stato(f"Sottotitoli {i} di {len(voci)}: {os.path.basename(x['percorso'])}")
                try:
                    srt, _ = sottotitoli.scarica_migliore(x["percorso"], **self._dove(x))
                except RuntimeError as exc:
                    errore = str(exc)
                    if "download" in errore or "non validi" in errore:
                        break
                    continue
                if srt:
                    fatti += 1
                else:
                    non_trovati += 1
            self._ricontrolla(voci)
            testo = f"Sottotitoli italiani scaricati: {fatti}."
            if non_trovati:
                testo += f" Non trovati: {non_trovati}."
            if errore:
                testo += f" {errore}"
            return testo
        self._in_sottofondo(fn, "")

    def account(self, poi=None):
        from core import sottotitoli
        imp = impostazioni.carica()
        fin = ctk.CTkToplevel(self.app)
        fin.title("Sottotitoli da OpenSubtitles")
        fin.geometry("620x430")
        fin.configure(fg_color=tema.BG)
        fin.transient(self.app)
        etichetta(fin, "Account OpenSubtitles (gratuito)", TXT, 16, True).pack(anchor="w", padx=20, pady=(16, 4))
        etichetta(fin, "1. Registrati su opensubtitles.com.\n2. Dal tuo profilo apri «API consumers» › «New consumer» "
                       "e copia la chiave API.\n3. Scrivi qui chiave, nome utente e password. La password resta "
                       "cifrata con il tuo account di Windows.\nCon l'account gratuito puoi scaricare circa 20 "
                       "sottotitoli al giorno.", DIM, 12, anchor="w", justify="left", wraplength=570).pack(
            anchor="w", padx=20)
        bottone_c(fin, "Apri opensubtitles.com", lambda: webbrowser.open("https://www.opensubtitles.com/it/users/sign_up"),
                  stile="fantasma", width=190).pack(anchor="w", padx=14, pady=4)
        campi = {}
        for chiave, testo, nascosto in (("os_chiave", "Chiave API", False), ("os_utente", "Nome utente", False),
                                        ("os_password", "Password", True)):
            etichetta(fin, testo, TXT, 12).pack(anchor="w", padx=20, pady=(6, 0))
            c = campo(fin, show="•" if nascosto else None, height=32)
            c.pack(fill="x", padx=20)
            if not nascosto and imp.get(chiave):
                c.insert(0, imp[chiave])
            campi[chiave] = c

        def salva():
            pw = campi["os_password"].get().strip()
            if not pw and imp.get("os_password"):
                pw = sottotitoli._password()
            sottotitoli.salva_account(campi["os_chiave"].get(), campi["os_utente"].get(), pw)
            try:
                sottotitoli.accedi(forza=True)
            except Exception as exc:
                messagebox.showerror(APP, str(exc), parent=fin)
                return
            fin.destroy()
            self.app.stato("Account OpenSubtitles collegato.")
            if poi:
                poi()
        bottone_c(fin, "Salva e prova", salva, width=160).pack(anchor="e", padx=20, pady=14)


# =========================================================================== statistiche
class PaginaStatistiche(ctk.CTkFrame):
    """Quanto guardi, cosa guardi di più, quanto spazio occupa la libreria."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        testa = intestazione(self, "Statistiche", "Ore guardate (da Jellyfin), le serie più viste e lo spazio occupato.")
        testa.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        bottone_c(testa.azioni, "⟳  Aggiorna", self.calcola, width=130).pack(side="right")
        self.area = ctk.CTkScrollableFrame(self, fg_color="transparent", scrollbar_button_color=LINE2)
        self.area.grid(row=1, column=0, sticky="nsew")
        self.area.grid_columnconfigure((0, 1, 2, 3), weight=1)
        self.calcola()

    def calcola(self):
        if self.app._chiusura.is_set():
            return
        from core import statistiche, streaming, profili
        contesto = profili.contesto_attivo()
        svuota(self.area)
        vuoto(self.area, "📊", "Calcolo…", "").grid(row=0, column=0, columnspan=4, pady=60)

        def lavora():
            if self.app._chiusura.is_set() or contesto != profili.contesto_attivo():
                return
            try:
                att = streaming.attivita_jellyfin()
            except Exception:
                att = None
            if self.app._chiusura.is_set() or contesto != profili.contesto_attivo():
                return
            dati = statistiche.calcola(cartella_media(), att)
            if self.app._chiusura.is_set() or contesto != profili.contesto_attivo():
                return
            try:
                dati["riproduzione"] = streaming.statistiche_riproduzione() \
                    if "Playback Reporting" in streaming.plugin_installati() else None
            except Exception:
                dati["riproduzione"] = None
            if not self.app._chiusura.is_set() and contesto == profili.contesto_attivo():
                _programma_pagina(self, self.app, lambda: self._mostra(dati)
                                  if contesto == profili.contesto_attivo() else None)
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="calcolo-statistiche")

    def _riquadro(self, col, valore, titolo, colore=None):
        f = card(self.area, corner_radius=12)
        f.grid(row=0, column=col, sticky="nsew", padx=4, pady=4)
        etichetta(f, valore, colore or CINEMA, 24, True).pack(anchor="w", padx=16, pady=(14, 0))
        etichetta(f, titolo, DIM, 12).pack(anchor="w", padx=16, pady=(0, 14))

    def _barre(self, riga, col, titolo, voci, massimo, testo_valore, colonne=2):
        f = card(self.area, corner_radius=12)
        f.grid(row=riga, column=col, columnspan=colonne, sticky="nsew", padx=4, pady=4)
        etichetta(f, titolo, TXT, 14, True).pack(anchor="w", padx=16, pady=(12, 6))
        if not voci:
            etichetta(f, "Ancora niente da mostrare.", DIM, 12).pack(anchor="w", padx=16, pady=(0, 12))
        for nome, valore in voci:
            r = ctk.CTkFrame(f, fg_color="transparent")
            r.pack(fill="x", padx=16, pady=2)
            etichetta(r, nome, TXT, 12, width=170, anchor="w").pack(side="left")
            b = ctk.CTkProgressBar(r, height=10, progress_color=CINEMA, fg_color=CARD2)
            b.set(valore / massimo if massimo else 0)
            b.pack(side="left", fill="x", expand=True, padx=8)
            etichetta(r, testo_valore(valore), DIM, 11, width=90, anchor="e").pack(side="right")
        ctk.CTkFrame(f, height=8, fg_color="transparent").pack()

    def _pannello_risorse(self):
        """Mostra l’uso attuale del PC senza bloccare la finestra."""
        f = card(self.area, corner_radius=12)
        f.grid(row=5, column=0, columnspan=4, sticky="ew", padx=4, pady=4)
        etichetta(f, "Risorse del PC", TXT, 14, True).pack(anchor="w", padx=16, pady=(12, 4))
        r = ctk.CTkFrame(f, fg_color="transparent")
        r.pack(fill="x", padx=12, pady=(0, 12))
        self._risorse_testi = {}
        for i, (chiave, titolo) in enumerate((("cpu", "Processore"), ("ram", "Memoria RAM"),
                                              ("disco", "Disco della libreria"), ("rete", "Rete"))):
            r.grid_columnconfigure(i, weight=1)
            cella = ctk.CTkFrame(r, fg_color="transparent")
            cella.grid(row=0, column=i, sticky="ew", padx=4)
            etichetta(cella, titolo, DIM, 11).pack(anchor="w")
            self._risorse_testi[chiave] = etichetta(cella, "Lettura…", TXT, 13, True)
            self._risorse_testi[chiave].pack(anchor="w", pady=(2, 0))

    def _aggiorna_risorse(self):
        if self.app._chiusura.is_set() or not self.winfo_exists():
            return
        if self.winfo_ismapped() and not getattr(self, "_risorse_in_corso", False):
            self._risorse_in_corso = True

            def lavora():
                try:
                    from core import monitor_risorse
                    dati = monitor_risorse.campiona(cartella_media())
                    errore = None
                except Exception as exc:
                    dati, errore = None, exc
                    logging.exception("monitoraggio risorse PC")

                def mostra():
                    self._risorse_in_corso = False
                    if self.app._chiusura.is_set() or not self.winfo_exists():
                        return
                    if errore is not None:
                        for voce in self._risorse_testi.values():
                            voce.configure(text="Non disponibile")
                        return
                    from core import pulizia_visti
                    self._risorse_testi["cpu"].configure(text=f"CPU {dati['cpu']:.0f}%")
                    self._risorse_testi["ram"].configure(
                        text=f"{dati['ram_percent']:.0f}% · {pulizia_visti.gb(dati['ram_usata'])} / {pulizia_visti.gb(dati['ram_totale'])}")
                    self._risorse_testi["disco"].configure(
                        text=f"{dati['disco_percent']:.0f}% usato · {pulizia_visti.gb(dati['disco_libero'])} liberi")
                    self._risorse_testi["rete"].configure(
                        text=f"↓ {dati['rete_rx_mbps']:.1f} · ↑ {dati['rete_tx_mbps']:.1f} Mbps")

                ciclo_vita.programma(self, self.app._chiusura, 0, mostra,
                                     valido=lambda: self.winfo_exists())

            ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="monitor-risorse")
        ciclo_vita.programma(self, self.app._chiusura, 5000, self._aggiorna_risorse)

    def _mostra(self, d):
        from core import pulizia_visti, statistiche
        if not self.winfo_exists():
            return
        svuota(self.area)
        if d["jellyfin"]:
            self._riquadro(0, statistiche.ore(d["minuti"]), "guardate in tutto (Jellyfin)")
            self._riquadro(1, statistiche.ore(d["minuti_30"]), "negli ultimi 30 giorni")
        else:
            self._riquadro(0, "—", "ore guardate: serve Jellyfin acceso", DIM)
            self._riquadro(1, "—", "", DIM)
        self._riquadro(2, str(d["episodi_visti"]), "episodi visti")
        self._riquadro(3, str(d["film_visti"]), "film visti")
        ore_max = max([m for _, m in d["per_serie"]] or [0])
        self._barre(1, 0, "Le serie che guardi di più", d["per_serie"], ore_max, statistiche.ore)
        mesi = [(statistiche.nome_mese(k), m) for k, m in d["per_mese"]]
        self._barre(1, 2, "Ultimi 6 mesi", mesi, max([m for _, m in mesi] or [0]), statistiche.ore)
        spazio = [(f"{nome}" + (" (film)" if tipo == "Film" else ""), b) for nome, tipo, b in d["spazio"]]
        self._barre(2, 0, f"Spazio occupato  ·  {pulizia_visti.gb(d['spazio_tot'])} in tutto", spazio,
                    max([b for _, b in spazio] or [0]), pulizia_visti.gb)
        ep = d.get("episodi_per_serie") or []
        self._barre(2, 2, "Episodi visti per serie", ep, max([n for _, n in ep] or [0]), str)
        rip = d.get("riproduzione")
        if rip:
            disp = rip.get("dispositivi") or []
            self._barre(4, 0, "Dove guardi", disp, max([m for _, m in disp] or [0]), statistiche.ore)
            metodi = rip.get("metodi") or {}
            diretti = metodi.get("DirectPlay", 0) + metodi.get("DirectStream", 0)
            convertiti = metodi.get("Transcode", 0)
            self._barre(4, 2, "Come arrivano i video", [("letti direttamente", diretti), ("convertiti al volo", convertiti)],
                        max(diretti, convertiti, 1), lambda n: f"{n} volte")
        self._pannello_risorse()
        self._aggiorna_risorse()
        if d.get("disco"):
            f = card(self.area, corner_radius=12)
            f.grid(row=3, column=0, columnspan=4, sticky="ew", padx=4, pady=4)
            libero, totale = d["disco"]["libero"], d["disco"]["totale"]
            usato = 1 - libero / totale if totale else 0
            r = ctk.CTkFrame(f, fg_color="transparent")
            r.pack(fill="x", padx=16, pady=12)
            etichetta(r, f"Disco della libreria: {pulizia_visti.gb(libero)} liberi su {pulizia_visti.gb(totale)}",
                      TXT, 13, True).pack(side="left")
            b = ctk.CTkProgressBar(r, height=12, progress_color=BAD if usato > .9 else WARN if usato > .8 else ACC,
                                   fg_color=CARD2)
            b.set(usato)
            b.pack(side="left", fill="x", expand=True, padx=12)


# =========================================================================== TV e streaming
class PaginaStreaming(ctk.CTkFrame):
    """Jellyfin sul PC, app sulla TV, risveglio dal riposo e PC sveglio mentre si guarda."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        testa = intestazione(self, "TV e streaming", "Guarda la tua libreria sulla TV. Il PC può stare a riposo: "
                                                    "quando apri Jellyfin sulla TV si sveglia da solo.")
        testa.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        bottone_c(testa.azioni, "⟳  Ricontrolla", self.controlla, primario=False, width=130).pack(side="right")
        # riepilogo sempre visibile
        self.riep = ctk.CTkFrame(self, fg_color=CARD, corner_radius=12)
        self.riep.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        self.l_riep = etichetta(self.riep, "Controllo…", DIM, 13, anchor="w", justify="left", wraplength=1000)
        self.l_riep.pack(side="left", padx=14, pady=10)
        self.b_riep = None
        # quattro schede
        self.SCHEDE = ["Ora", "Configurazione", "Comodità", "Fuori casa"]
        self.tab = ctk.CTkSegmentedButton(self, values=self.SCHEDE, command=lambda v: self._scheda(v), height=32,
                                          font=font(13, True), selected_color=CINEMA, selected_hover_color=CINEMA_H,
                                          fg_color=CARD, unselected_color=CARD, text_color=TXT)
        self.tab.grid(row=2, column=0, sticky="w", pady=(0, 8))
        self.contenitore = ctk.CTkFrame(self, fg_color="transparent")
        self.contenitore.grid(row=3, column=0, sticky="nsew")
        self.contenitore.grid_columnconfigure(0, weight=1)
        self.contenitore.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=0)
        self.grid_rowconfigure(3, weight=1)
        self.aree = {}
        for nome in self.SCHEDE:
            a = ctk.CTkScrollableFrame(self.contenitore, fg_color="transparent", scrollbar_button_color=LINE2)
            a.grid_columnconfigure(0, weight=1)
            self.aree[nome] = a
        self.area = self.aree["Configurazione"]
        self._dove = self.area
        scelta = impostazioni.carica().get("streaming_scheda", "Ora")
        self.tab.set(scelta if scelta in self.SCHEDE else "Ora")
        self._scheda(self.tab.get(), salva=False)
        self._firma_ora = None
        self.controlla()
        self.after(10_000, self._aggiorna_ora)

    def _scheda(self, nome, salva=True):
        for n, a in self.aree.items():
            if n == nome:
                a.grid(row=0, column=0, sticky="nsew")
            else:
                a.grid_forget()
        if salva:
            impostazioni.imposta("streaming_scheda", nome)
        if nome == "Ora":
            self._firma_ora = None
            if not self.aree["Ora"].winfo_children():
                vuoto(self.aree["Ora"], "📺", "Guardo cosa si sta guardando…", "").grid(row=0, column=0, pady=40)
            self._aggiorna_ora(una_volta=True)

    def _passo(self, r, numero, titolo, stato, colore, testo, pulsanti=(), compatto=False):
        f = card(self._dove, corner_radius=12)
        f.grid(row=r, column=0, sticky="ew", pady=4)
        f.grid_columnconfigure(1, weight=1)
        if compatto:   # passo già fatto: una riga sola, i dettagli si aprono solo se servono
            ctk.CTkLabel(f, text="✓" if colore == ACC else str(numero), width=28, height=28, corner_radius=14,
                         fg_color=tema.tinta(colore, .2),
                         text_color=colore, font=font(13, True)).grid(row=0, column=0, padx=14, pady=8)
            riga = ctk.CTkFrame(f, fg_color="transparent")
            riga.grid(row=0, column=1, sticky="ew", pady=8)
            etichetta(riga, titolo, TXT, 14, True).pack(side="left")
            pillola(riga, stato, colore).pack(side="left", padx=10)
            dettagli = ctk.CTkFrame(f, fg_color="transparent")
            etichetta(dettagli, testo, DIM, 12, anchor="w", justify="left", wraplength=880).pack(anchor="w")
            if pulsanti:
                az = ctk.CTkFrame(dettagli, fg_color="transparent")
                az.pack(anchor="w", pady=(6, 0))
                for testo_b, cmd, primario in pulsanti:
                    bottone_c(az, testo_b, cmd, primario=primario, width=200).pack(side="left", padx=(0, 6))
            aperto = {"si": False}

            def apri(b=None):
                aperto["si"] = not aperto["si"]
                if aperto["si"]:
                    dettagli.grid(row=1, column=1, columnspan=2, sticky="w", pady=(0, 10))
                else:
                    dettagli.grid_forget()
                b_det.configure(text="Chiudi ▴" if aperto["si"] else "Dettagli ▾")
            b_det = ctk.CTkButton(f, text="Dettagli ▾", width=100, height=26, fg_color="transparent",
                                  hover_color=CARD2, text_color=DIM, font=font(12), command=apri)
            b_det.grid(row=0, column=2, padx=12)
            return f
        ctk.CTkLabel(f, text=str(numero), width=34, height=34, corner_radius=17, fg_color=tema.tinta(colore, .2),
                     text_color=colore, font=font(15, True)).grid(row=0, column=0, rowspan=2, padx=14, pady=12, sticky="n")
        riga = ctk.CTkFrame(f, fg_color="transparent")
        riga.grid(row=0, column=1, sticky="ew", pady=(12, 0))
        etichetta(riga, titolo, TXT, 15, True).pack(side="left")
        pillola(riga, stato, colore).pack(side="left", padx=10)
        etichetta(f, testo, DIM, 12, anchor="w", justify="left", wraplength=880).grid(row=1, column=1, sticky="w",
                                                                                       pady=(2, 12))
        if pulsanti:
            az = ctk.CTkFrame(f, fg_color="transparent")
            az.grid(row=0, column=2, rowspan=2, padx=12)
            for testo_b, cmd, primario in pulsanti:
                bottone_c(az, testo_b, cmd, primario=primario, width=200).pack(pady=2)
        return f

    def pc_leggero(self):
        if self.app._chiusura.is_set():
            return
        from core import pc_leggero
        self.app.stato("Sistemo la scansione di Jellyfin…")

        def lavora():
            if self.app._chiusura.is_set():
                return
            pc_leggero.sistema(self.app.stato, stop=self.app._chiusura)
            if self.app._chiusura.is_set():
                return
            impostazioni.imposta("pc_leggero", True)
            _programma_pagina(self, self.app, self.controlla)
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="configura-pc-leggero")

    def rete_privata(self):
        if self.app._chiusura.is_set():
            return
        from core import streaming
        self.app.stato("Segno la rete di casa come privata… conferma la richiesta di Windows")

        def lavora():
            if self.app._chiusura.is_set():
                return
            esito = streaming.esegui_come_amministratore(streaming.script_rete_privata(), timeout=120)
            if self.app._chiusura.is_set():
                return
            _programma_pagina(self, self.app, lambda: (self.app.stato("Rete di casa: privata" if "privata=" in (esito or "")
                                                  else "Non sono riuscito a cambiare il tipo di rete"),
                                   self.controlla()))
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="configura-rete-privata")

    def controlla(self):
        if self.app._chiusura.is_set():
            return
        for nome in ("Configurazione", "Comodità", "Fuori casa"):
            svuota(self.aree[nome])
            vuoto(self.aree[nome], "📺", "Controllo PC, Jellyfin e scheda di rete…", "").grid(row=0, column=0, pady=60)
        from core import fuori_casa, streaming

        def lavora():
            if self.app._chiusura.is_set():
                return
            try:
                fc = fuori_casa.stato()
            except Exception:
                fc = {"installato": False}
            if self.app._chiusura.is_set():
                return
            stato = {"tailscale": fc, "installato": bool(streaming.percorso_jellyfin()), "info": streaming.in_esecuzione(),
                     "scheda": streaming.scheda_di_rete(), "riposo": streaming.stati_riposo(),
                     "ip": streaming.ip_locale(), "profilo": streaming.profilo_rete(),
                     "nvidia": streaming.scheda_nvidia(), "accelerazione": streaming.accelerazione_attiva(),
                     "sigla": streaming.salta_sigla_attivo() if streaming.token_disponibile() else False,
                     "plugin": set(streaming.plugin_installati()) if streaming.token_disponibile()
                     else set(),
                     "leggero": _stato_leggero(),
                     "anteprime": (streaming.sistema_anteprime_vecchie(self.app.stato) or
                                   streaming.anteprime_attive()) if streaming.token_disponibile()
                     else False}
            if not self.app._chiusura.is_set():
                _programma_pagina(self, self.app, lambda: self._mostra(stato))
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="controllo-configurazione-pc")

    def _mostra(self, st):
        from core import credenziali, profili, streaming
        if not self.winfo_exists():
            return
        for nome in ("Configurazione", "Comodità", "Fuori casa"):
            svuota(self.aree[nome])
        self._st = st
        imp = impostazioni.carica()
        info = st["info"]
        profilo_attivo = profili.attivo()
        try:
            archivio_cred = credenziali.carica(profilo_attivo["id"]) or {}
            password_tv = archivio_cred.get("password") or "non disponibile"
        except Exception:
            password_tv = "non leggibile"
        indirizzo = f"http://{st['ip']}:{streaming.PORTA}"
        self._riepilogo(st)
        self._mostra_fuori(st)
        # ----- Configurazione: i passi da fare una volta (quelli fatti restano su una riga)
        self._dove = self.aree["Configurazione"]
        # 1. server
        if info and info.get("StartupWizardCompleted") and streaming.token_disponibile():
            self._passo(0, 1, "Jellyfin sul PC", "pronto", ACC, compatto=True, testo=
                        f"Server attivo all'indirizzo {indirizzo}  ·  utente «{profilo_attivo.get('jellyfin_utente') or profilo_attivo['nome']}»  ·  password "
                        f"«{password_tv}»\nLibrerie: Serie TV, Anime e Film dalla cartella "
                        f"{cartella_media()}. Le aggiorno da solo quando aggiungi file.",
                        pulsanti=[("Apri Jellyfin", lambda: webbrowser.open(indirizzo), False),
                                  ("Aggiorna librerie", streaming.aggiorna_librerie, False)])
        else:
            testo = ("Jellyfin è installato ma non configurato." if st["installato"] else
                     "Installo Jellyfin (gratuito) e lo configuro in italiano con le tue cartelle Serie TV, Anime e Film. "
                     "Windows chiederà una conferma come amministratore.")
            self._passo(0, 1, "Jellyfin sul PC", "da fare", WARN, testo,
                        [("Installa e configura", self.prepara, True)])
        # 2. TV
        testo_tv = ("Sulla TV: Home › App › cerca «Jellyfin» › Installa. Aprila: il server «PC di casa» compare da solo "
                    f"(se no scrivi {indirizzo}). Entra con l'utente e la password del passo 1.")
        if st.get("profilo") == "Public":
            self._passo(1, 2, "App sulla TV Samsung", "rete pubblica", BAD,
                        "Windows considera «pubblica» la rete di casa e blocca la TV (errore di connessione). "
                        "Va segnata come rete privata: Windows chiederà una conferma come amministratore.\n" + testo_tv,
                        [("Rendi privata la rete", self.rete_privata, True)])
        else:
            self._passo(1, 2, "App sulla TV Samsung", "sulla TV", CINEMA, testo_tv, compatto=True)
        # 3. risveglio
        sc = st["scheda"]
        if not sc:
            self._passo(2, 3, "Risveglio dal riposo", "nessun cavo", BAD,
                        "Non trovo una scheda di rete collegata col cavo: il risveglio dalla TV funziona solo via cavo.")
        else:
            # basta un segno: la scheda risulta «armata» per il risveglio, il pacchetto magico è attivo,
            # oppure mi hai detto tu che funziona (alcune letture di Windows servono i permessi di amministratore)
            attivo = bool(sc.get("sveglia_attiva") or sc.get("wol_magic") == "Enabled"
                          or imp.get("risveglio_confermato"))
            mac = (sc.get("mac") or "").replace("-", ":")
            testo = (f"Scheda: {sc.get('descrizione')} ({sc.get('velocita')})  ·  MAC {mac}\n"
                     + ("La TV da sola non sveglia il PC: lo svegli tu dal telefono con un'app «Wake On LAN» (meglio il "
                        f"widget sulla schermata home): MAC {mac}, indirizzo {st['ip'].rsplit('.', 1)[0]}.255, porta 9. "
                        "Poi apri Jellyfin "
                        "sulla TV. In automatico: SmartThings con il driver «Virtual WOL Switch» e la routine «quando la "
                        "TV si accende → sveglia il PC»." if attivo else "Va attivato il risveglio dalla rete su questa scheda. ")
                     + "\nSe non si sveglia: nel BIOS «Resume By PCI-E Device» su Enabled ed «ErP Ready» su Disabled "
                       "(nomi MSI; su altre schede «Power On by PCI-E» / «Wake on PCIe»)."
                     + ("\nAttenzione: è una scheda USB, il risveglio dipende dalla porta USB." if sc.get("usb") else ""))
            if "S0" in st["riposo"] and "S3" not in st["riposo"]:
                testo += "\nQuesto PC usa il «Modern Standby»: a riposo resta collegato alla rete e risponde da solo."
            self._passo(2, 3, "Risveglio dal riposo", "attivo" if attivo else "da attivare", ACC if attivo else WARN, testo,
                        [("Il PC non si sospende?", self.sblocca_sospensione, False)] if attivo else
                        [("Attiva il risveglio", self.prepara, True),
                         ("Funziona già ✓", lambda: (impostazioni.imposta("risveglio_confermato", True),
                                                     self.controlla()), False)], compatto=attivo)
        # ----- Comodità
        self._dove = self.aree["Comodità"]
        # extra sulla TV: salta la sigla, saghe come collezioni
        if info and streaming.token_disponibile():
            sigla = st.get("sigla")
            self._passo(1, "⏭", "Salta la sigla", "attivo" if sigla else "consigliato", ACC if sigla else CINEMA,
                        "Jellyfin riconosce sigla e titoli di coda ascoltando l'audio degli episodi: sulla TV compare "
                        "«Salta intro», e quando arrivano i titoli di coda il pulsante del prossimo episodio, già "
                        "selezionato: basta premere OK. (Se non li vedi, una volta per ogni app: Impostazioni › "
                        "Riproduzione › «Azioni dei segmenti» › Intro e Outro su «Chiedi di saltare», e accendi "
                        "«Mostra le informazioni del prossimo video».)" + ("" if sigla else
                                                                   " Lo installo io in Jellyfin (plugin Intro Skipper)."),
                        ([("Controlla la precisione", self.precisione, True), ("Rianalizza gli episodi", self.salta_sigla,
                                                                                    False)]
                         if sigla else [("Attiva «Salta intro»", self.salta_sigla, True)]))
            self._passo(2, "🎬", "Saghe sulla TV", "con TMDB" if tmdb.attivo() else "serve TMDB", CINEMA,
                        "I film di una stessa saga (es. Il Signore degli Anelli) diventano una «Collezione» in "
                        "Jellyfin: sulla TV stanno insieme e in ordine. Lo rifaccio da solo quando arrivano film nuovi.",
                        [("Crea le saghe ora", self.saghe, True)] if tmdb.attivo() else [])
        if info and streaming.token_disponibile():
            righe, mancano = [], 0
            for nome, (cosa, _) in streaming.PLUGIN_EXTRA.items():
                ok = nome in st.get("plugin", set())
                mancano += not ok
                righe.append(("✓ " if ok else "• ") + f"{nome}: {cosa}")
            ok = st.get("anteprime")
            mancano += not ok
            righe.append(("✓ " if ok else "• ") + "Anteprime mentre scorri: le miniature delle scene quando vai "
                                                  "avanti o indietro (si creano ogni 2 ore; mentre guardi si fermano)")
            self._passo(3, "+", "Extra di Jellyfin", "tutti attivi" if not mancano else f"{mancano} da attivare",
                        ACC if not mancano else CINEMA, "\n".join(righe),
                        [] if not mancano else [("Attiva tutto", self.extra, True)])
        # scansioni che non intasano il disco dei film
        leg = st.get("leggero") or {}
        if any(v is not None for v in leg.values()):
            righe, mancano = [], 0
            for chiave, nome, cosa in (("jellyfin", "Jellyfin", "rilegge tutta la libreria ogni 6 ore (i file nuovi li "
                                        "vede subito)"),):
                v = leg.get(chiave)
                if v is None:
                    continue
                mancano += not v
                righe.append(("✓ " if v else "• ") + f"{nome}: {cosa}")
            righe.append("Mentre guardi qualcosa si ferma tutto: anteprime, scansione, Raccolta, copia sul telefono e "
                         "le analisi. Riparte da solo 5 minuti dopo che hai finito.")
            self._passo(4, "⚡", "PC leggero", "a posto" if not mancano else "da sistemare",
                        ACC if not mancano else WARN, "\n".join(righe),
                        [] if not mancano else [("Sistema", self.pc_leggero, True)])
        # scheda video: conversioni al volo veloci (Configurazione)
        if st.get("nvidia") and info:
            attiva = st.get("accelerazione") == "nvenc"
            self._dove = self.aree["Configurazione"]
            self._passo(3, 4, "Scheda video per lo streaming", "attiva" if attiva else "consigliato",
                        ACC if attiva else WARN,
                        (f"{st['nvidia']}: " + ("Jellyfin la usa per convertire al volo i file che un dispositivo non "
                                                "legge (TV, iPhone, browser: audio DTS, MKV su iPhone, Dolby Vision, "
                                                "sottotitoli grafici…). Lo streaming resta fluido e il PC fatica poco."
                                                if attiva else
                         "attivala in Jellyfin: quando la TV, l'iPhone o il browser non leggono un file, la conversione "
                         "al volo la fa la scheda video invece del processore, senza scatti.")),
                        [] if attiva else [("Attiva la scheda video", self.attiva_nvidia, True)], compatto=attiva)
        # riposo e sveglio durante la visione (Comodità, in cima)
        self._dove = self.aree["Comodità"]
        f = self._passo(0, "💤", "Riposo automatico", "consigliato", CINEMA,
                        "Il PC va a riposo da solo dopo un po' che non lo usi, e MyCinema lo tiene sveglio finché stai "
                        "guardando qualcosa sulla TV.")
        riga = ctk.CTkFrame(f, fg_color="transparent")
        riga.grid(row=2, column=1, sticky="w", pady=(0, 12))
        etichetta(riga, "Riposo dopo", DIM, 12).pack(side="left")
        scelta = ctk.CTkSegmentedButton(riga, values=["15 min", "30 min", "60 min", "Mai"], height=28, font=font(12, True),
                                        selected_color=CINEMA, selected_hover_color=CINEMA_H, fg_color=CARD2,
                                        unselected_color=CARD2, text_color=TXT,
                                        command=lambda v: (streaming.imposta_riposo(0 if v == "Mai" else int(v.split()[0])),
                                                           impostazioni.imposta("riposo_min", v),
                                                           self.app.stato(f"Riposo automatico: {v}")))
        scelta.pack(side="left", padx=8)
        scelta.set(imp.get("riposo_min", "30 min"))
        sveglio = ctk.BooleanVar(value=imp.get("sveglio_streaming", True))
        ctk.CTkCheckBox(riga, text="Tienilo sveglio mentre guardo", variable=sveglio, fg_color=CINEMA,
                        hover_color=CINEMA_H, border_color=LINE2, text_color=TXT, font=font(12),
                        command=lambda: impostazioni.imposta("sveglio_streaming", sveglio.get())).pack(side="left", padx=16)
        riga2 = ctk.CTkFrame(f, fg_color="transparent")
        riga2.grid(row=3, column=1, sticky="w", pady=(0, 12))
        dormi = ctk.BooleanVar(value=imp.get("torna_a_dormire", True))
        ctk.CTkCheckBox(riga2, text="Se si sveglia e nessuno lo usa, torna a dormire dopo", variable=dormi,
                        fg_color=CINEMA, hover_color=CINEMA_H, border_color=LINE2, text_color=TXT, font=font(12),
                        command=lambda: impostazioni.imposta("torna_a_dormire", dormi.get())).pack(side="left")
        attesa = ctk.CTkSegmentedButton(riga2, values=["3 min", "5 min", "10 min"], height=28, font=font(12, True),
                                        selected_color=CINEMA, selected_hover_color=CINEMA_H, fg_color=CARD2,
                                        unselected_color=CARD2, text_color=TXT,
                                        command=lambda v: impostazioni.imposta("torna_a_dormire_min", v))
        attesa.pack(side="left", padx=8)
        attesa.set(imp.get("torna_a_dormire_min", "5 min"))
        riga3 = ctk.CTkFrame(f, fg_color="transparent")
        riga3.grid(row=4, column=1, sticky="w", pady=(0, 12))
        sonno_v = ctk.BooleanVar(value=imp.get("sonno_attivo", True))
        ctk.CTkCheckBox(riga3, text="«Sei sveglio?» a ogni episodio partito da solo: se non rispondi entro un minuto "
                                    "metto in pausa e torno dov'eri", variable=sonno_v, fg_color=CINEMA,
                        hover_color=CINEMA_H, border_color=LINE2, text_color=TXT, font=font(12),
                        command=lambda: impostazioni.imposta("sonno_attivo", sonno_v.get())).pack(side="left")
        riga4 = ctk.CTkFrame(f, fg_color="transparent")
        riga4.grid(row=5, column=1, sticky="w", pady=(0, 12))
        film_v = ctk.BooleanVar(value=imp.get("sonno_film", True))
        ctk.CTkCheckBox(riga4, text="«Sei sveglio?» nei film: a ogni quarto metto in pausa, premi Play per continuare",
                        variable=film_v, fg_color=CINEMA, hover_color=CINEMA_H, border_color=LINE2, text_color=TXT,
                        font=font(12), command=lambda: impostazioni.imposta("sonno_film", film_v.get())).pack(side="left")
        riga5 = ctk.CTkFrame(f, fg_color="transparent")
        riga5.grid(row=6, column=1, sticky="w", pady=(0, 12))
        da_solo = ctk.BooleanVar(value=imp.get("sospendi_da_solo", True))
        ctk.CTkCheckBox(riga5, text="Sospendi da solo quando il PC non lavora (anche se un programma tiene sveglio "
                                    "Windows): nessuno lo usa, nessuno guarda, nessun lavoro in corso, nessun gioco "
                                    "a schermo intero", variable=da_solo, fg_color=CINEMA, hover_color=CINEMA_H,
                        border_color=LINE2, text_color=TXT, font=font(12),
                        command=lambda: impostazioni.imposta("sospendi_da_solo", da_solo.get())).pack(side="left")
        # riserva (Configurazione)
        self._dove = self.aree["Configurazione"]
        self._passo(4, 5, "Se il PC non si sveglia", "riserva", DIM,
                    "Le serie sono anche sul S24 Ultra (sezione «Al telefono»): le guardi lì e, se vuoi, le mandi "
                    "sulla TV con Smart View.", compatto=True)

    # ------------------------------------------------------------------ riepilogo in alto
    def _riepilogo(self, st):
        from core import streaming
        imp = impostazioni.carica()
        pezzi, problema = [], None
        if st.get("info") and streaming.token_disponibile():
            pezzi.append("✓ Jellyfin acceso")
        else:
            pezzi.append("✗ Jellyfin non pronto")
            problema = ("Configurazione", "Sistema Jellyfin")
        if st.get("profilo") == "Public":
            pezzi.append("✗ rete pubblica: la TV non vede il PC")
            problema = problema or ("Configurazione", "Rendi privata la rete")
        sc = st.get("scheda")
        if sc and (sc.get("sveglia_attiva") or sc.get("wol_magic") == "Enabled" or imp.get("risveglio_confermato")):
            pezzi.append("✓ risveglio")
        elif sc:
            pezzi.append("• risveglio da attivare")
            problema = problema or ("Configurazione", "Attiva il risveglio")
        if st.get("nvidia"):
            pezzi.append("✓ scheda video" if st.get("accelerazione") == "nvenc" else "• scheda video spenta")
        pezzi.append("✓ Salta intro" if st.get("sigla") else "• Salta intro spento")
        fc = st.get("tailscale") or {}
        pezzi.append("✓ fuori casa" if fc.get("collegato") else "• fuori casa non attivo")
        self.l_riep.configure(text="   ".join(pezzi), text_color=WARN if problema else TXT)
        self.riep.configure(fg_color=tema.tinta(WARN, .12) if problema else CARD)
        if self.b_riep is not None:
            self.b_riep.destroy()
            self.b_riep = None
        if problema:
            self.b_riep = bottone_c(self.riep, problema[1] + " ›", lambda: (self.tab.set(problema[0]),
                                                                           self._scheda(problema[0])), width=180,
                                    height=28)
            self.b_riep.pack(side="right", padx=10)

    # ------------------------------------------------------------------ Fuori casa (Tailscale)
    def _mostra_fuori(self, st):
        from core import streaming
        self._dove = self.aree["Fuori casa"]
        fc = st.get("tailscale") or {}
        etichetta(self._dove, "Guarda i tuoi film dal telefono anche fuori casa, come se fossi nel Wi-Fi di casa. Si usa "
                              "Tailscale (gratuito): niente porte da aprire sul router, solo i tuoi dispositivi "
                              "possono entrare.", DIM, 12, anchor="w", justify="left", wraplength=900).grid(
            row=0, column=0, sticky="w", pady=(0, 6))
        self._passo(1, 1, "Tailscale sul PC", "installato" if fc.get("installato") else "da installare",
                    ACC if fc.get("installato") else WARN,
                    "Lo installo io (Windows chiede una conferma)." if not fc.get("installato") else
                    "Installato.", [] if fc.get("installato") else [("Installa Tailscale", self._installa_ts, True)],
                    compatto=bool(fc.get("installato")))
        if fc.get("installato"):
            self._passo(2, 2, "Accedi", "fatto" if fc.get("collegato") else "da fare",
                        ACC if fc.get("collegato") else WARN,
                        ("Collegato" + (f" come «{fc.get('nome')}»" if fc.get("nome") else "") + "."
                         if fc.get("collegato") else
                         "Si apre il browser: entra con un account Google, Microsoft o Apple. Usa lo STESSO account "
                         "anche sul telefono."),
                        [] if fc.get("collegato") else [("Accedi a Tailscale", self._accedi_ts, True)],
                        compatto=bool(fc.get("collegato")))
        tel = [n for n, _ in fc.get("altri") or []]
        self._passo(3, 3, "Tailscale sul telefono", "collegato" if tel else "sul telefono", ACC if tel else CINEMA,
                    ("Dispositivi collegati: " + ", ".join(tel) + "." if tel else
                     "Installa l'app «Tailscale» (Play Store / App Store) ed entra con lo stesso account del PC. "
                     "Quando sei fuori casa lascia Tailscale acceso sul telefono."), compatto=bool(tel))
        ind = f"http://{fc['ip']}:{streaming.PORTA}" if fc.get("ip") else None
        self._passo(4, 4, "Nell'app Jellyfin del telefono", "indirizzo pronto" if ind else "dopo l'accesso",
                    CINEMA if ind else DIM,
                    (f"Aggiungi un server con questo indirizzo: {ind}\nEntra con lo stesso utente di casa. A casa "
                     "funziona anche questo indirizzo, quindi puoi usare sempre lui." if ind else
                     "Quando il PC è collegato a Tailscale qui compare l'indirizzo da scrivere nell'app."),
                    [("Copia l'indirizzo", lambda: (self.clipboard_clear(), self.clipboard_append(ind),
                                                    self.app.stato("Indirizzo copiato")), True)] if ind else [])
        self._passo(5, "!", "Da sapere", "importante", WARN,
                    "Fuori casa il PC deve essere acceso: il risveglio dalla TV funziona solo in casa. Se esci a lungo, "
                    "in «Comodità» metti il riposo su «Mai» oppure lascialo acceso.\nSe l'app non si collega, apri "
                    "Tailscale sul PC e controlla che risulti «Connected».")

    def _installa_ts(self):
        from core import fuori_casa
        winget = fuori_casa.installa()
        self.app.stato("Installo Tailscale: conferma la richiesta di Windows, poi premi «Ricontrolla»." if winget else
                       "Ho aperto la pagina di Tailscale: scarica e installa, poi premi «Ricontrolla».")

    def _accedi_ts(self):
        from core import fuori_casa
        self.app.stato("Apro l'accesso a Tailscale nel browser…")

        def lavora():
            ok = fuori_casa.accedi(stop=self.app._chiusura)
            self.after(0, lambda: self.app.stato("Entra nel browser, poi premi «Ricontrolla»." if ok else
                                                 "Usa l'icona di Tailscale vicino all'orologio › Log in, poi "
                                                 "«Ricontrolla»."))
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="accesso-tailscale")

    # ------------------------------------------------------------------ Ora: cosa si guarda e dove
    def _aggiorna_ora(self, una_volta=False):
        if not self.winfo_exists():
            return
        if self.tab.get() == "Ora" and (una_volta or self.winfo_ismapped()):
            from core import streaming

            def lavora():
                try:
                    visione = streaming.in_riproduzione()
                    disp = streaming.dispositivi_jellyfin()
                except Exception as exc:
                    visione, disp = None, str(exc)
                if self.app._chiusura.is_set():
                    return
                _programma_pagina(self, self.app, lambda: self._mostra_ora(visione, disp))
            ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="aggiorna-riproduzione")
        if not una_volta:
            self.after(10_000, self._aggiorna_ora)

    def _mostra_ora(self, visione, disp):
        from core import streaming
        if not self.winfo_exists():
            return
        firma = json.dumps([visione, disp], sort_keys=True, default=str)
        if firma == self._firma_ora:
            return   # niente di cambiato: non ridisegno
        self._firma_ora = firma
        a = self.aree["Ora"]
        svuota(a)
        if visione is None:
            return vuoto(a, "📺", "Jellyfin non risponde", "Controlla la scheda «Configurazione».").grid(
                row=0, column=0, pady=40)
        f = card(a, corner_radius=12)
        f.grid(row=0, column=0, sticky="ew", pady=4)
        etichetta(f, "In riproduzione", TXT, 15, True).pack(anchor="w", padx=14, pady=(10, 4))
        if not visione:
            etichetta(f, "Nessuno sta guardando niente adesso.", DIM, 12, anchor="w").pack(anchor="w", padx=14)
        for x in visione:
            riga = ctk.CTkFrame(f, fg_color=CARD2, corner_radius=8)
            riga.pack(fill="x", padx=10, pady=2)
            minuti = int((x.get("posizione") or 0) / 10_000_000 // 60)
            etichetta(riga, f"▶ {x['titolo']}  ·  su {x['nome']}  ·  al minuto {minuti}", TXT, 12, True,
                      anchor="w").pack(side="left", padx=10, pady=6)
            for d in disp if isinstance(disp, list) else []:
                if d["sessione"] == x["sessione"]:
                    continue
                def sposta(x=x, d=d):
                    def lavora():
                        if self.app._chiusura.is_set():
                            return
                        streaming.sposta(x, d["sessione"])
                        if not self.app._chiusura.is_set():
                            self.app.stato(f"Spostato su {d['nome']}")
                    ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="sposta-riproduzione")
                bottone_c(riga, f"Sposta su {d['nome']}", sposta,
                          primario=False, width=170, height=26).pack(side="right", padx=4)
        ctk.CTkFrame(f, height=8, fg_color="transparent").pack()
        f = card(a, corner_radius=12)
        f.grid(row=1, column=0, sticky="ew", pady=4)
        etichetta(f, "App Jellyfin aperte", TXT, 15, True).pack(anchor="w", padx=14, pady=(10, 4))
        if not isinstance(disp, list) or not disp:
            etichetta(f, "Nessuna app Jellyfin aperta (TV, telefono o browser).", DIM, 12, anchor="w").pack(
                anchor="w", padx=14)
        for d in disp if isinstance(disp, list) else []:
            etichetta(f, f"• {d['nome']}  ({d.get('app') or ''})" + ("  ·  sta guardando" if d.get("sta_guardando")
                                                                     else ""), DIM, 12, anchor="w").pack(
                anchor="w", padx=14)
        etichetta(f, "Per far partire un film o un episodio su un dispositivo: in Libreria, «Guarda su…».", DIM, 11,
                  anchor="w").pack(anchor="w", padx=14, pady=(6, 0))
        ctk.CTkFrame(f, height=8, fg_color="transparent").pack()

    def salta_sigla(self):
        if self.app._chiusura.is_set():
            return
        from core import streaming
        self.app.stato("Installo «Salta intro» in Jellyfin (Jellyfin si riavvia, un minuto)…")

        def lavora():
            try:
                ok = streaming.installa_salta_sigla(self.app.stato, stop=self.app._chiusura)
                if self.app._chiusura.is_set():
                    return
                testo = ("Fatto: Jellyfin sta analizzando gli episodi. Quando ha finito (anche qualche ora per una "
                         "libreria grande) sulla TV compare «Salta intro»." if ok else
                         "Il plugin non risulta installato: riprova tra poco.")
            except Exception as exc:
                testo = f"Non sono riuscito a installarlo: {exc}"
            if not self.app._chiusura.is_set():
                self.after(0, lambda: (messagebox.showinfo(APP, testo), self.controlla()))
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="installa-salta-sigla")

    def precisione(self):
        """Finestra: per ogni serie e stagione, quanti episodi hanno sigla e titoli di coda riconosciuti."""
        from core import streaming
        fin = ctk.CTkToplevel(self.app)
        stop = threading.Event()
        fin.bind("<Destroy>", lambda e: stop.set() if e.widget is fin else None)
        fin.title("Salta intro e prossimo episodio: precisione")
        fin.geometry("760x560")
        fin.configure(fg_color=tema.BG)
        fin.transient(self.app)
        etichetta(fin, "Sigla e titoli di coda riconosciuti", TXT, 16, True).pack(anchor="w", padx=20, pady=(16, 2))
        etichetta(fin, "Per ogni stagione: su quanti episodi Jellyfin sa dove sono la sigla («Salta intro») e i titoli "
                       "di coda (pulsante del prossimo episodio). Le stagioni con dei buchi sono in cima.", DIM, 12,
                  anchor="w", justify="left", wraplength=700).pack(anchor="w", padx=20)
        stato = etichetta(fin, "Leggo gli episodi…", DIM, 12, anchor="w")
        stato.pack(anchor="w", padx=20, pady=(8, 2))
        area = ctk.CTkScrollableFrame(fin, fg_color="transparent", scrollbar_button_color=LINE2)
        area.pack(fill="both", expand=True, padx=14, pady=6)
        sotto = ctk.CTkFrame(fin, fg_color="transparent")
        sotto.pack(fill="x", padx=14, pady=(0, 12))

        def rianalizza():
            def lavora():
                try:
                    if stop.is_set() or self.app._chiusura.is_set():
                        return
                    n = streaming.analizza_sigle_ora(stop=stop)
                    testo = "Analisi partita: per gli episodi che mancano ci vuole qualche minuto per stagione." \
                        if n else "L'analisi è già in corso."
                except Exception as exc:
                    testo = f"Non sono riuscito a farla partire: {exc}"
                ciclo_vita.programma(fin, stop, 0, lambda: stato.configure(text=testo))
            ciclo_vita.avvia_thread(self.app, stop, lavora, nome="riavvia-analisi-sigle")
        bottone_c(sotto, "Analizza adesso gli episodi che mancano", rianalizza, width=300).pack(side="left")

        def mostra(righe):
            if not fin.winfo_exists():
                return
            tot = sum(r["episodi"] for r in righe)
            con_sigla = sum(r["sigla"] for r in righe)
            con_coda = sum(r["coda"] for r in righe)
            stato.configure(text=f"{tot} episodi: sigla riconosciuta in {con_sigla}, titoli di coda in {con_coda}. "
                                 "(Alcune serie non hanno una sigla vera: lì è normale che manchi.)")
            for r in righe:
                riga = ctk.CTkFrame(area, fg_color=CARD2, corner_radius=8)
                riga.pack(fill="x", pady=2)
                etichetta(riga, f"{r['serie']}  ·  stagione {r['stagione']}", TXT, 12, True, anchor="w").pack(
                    side="left", padx=10, pady=6)
                for testo, n in (("titoli", r["coda"]), ("sigla", r["sigla"])):
                    colore = ACC if n == r["episodi"] else (WARN if n else BAD)
                    pillola(riga, f"{testo} {n}/{r['episodi']}", colore).pack(side="right", padx=4)

        def lavora():
            try:
                righe = streaming.precisione_sigle(
                    lambda i, n: ciclo_vita.programma(
                        fin, stop, 0, lambda: stato.configure(text=f"Leggo gli episodi… {i} di {n}"))
                    if i % 20 == 0 else None, stop=stop)
                ciclo_vita.programma(fin, stop, 0, lambda: mostra(righe))
            except InterruptedError:
                return
            except Exception as exc:
                ciclo_vita.programma(fin, stop, 0, lambda exc=exc: stato.configure(text=f"Non riesco a leggerlo: {exc}"))
        ciclo_vita.avvia_thread(self.app, stop, lavora, nome="leggi-precisione-sigle")

    def extra(self):
        if self.app._chiusura.is_set():
            return
        from core import streaming
        self.app.stato("Installo gli extra in Jellyfin (si riavvia, un paio di minuti)…")

        def lavora():
            note = []
            try:
                esito = streaming.installa_plugin(list(streaming.PLUGIN_EXTRA), self.app.stato, stop=self.app._chiusura)
                note += [f"{n}: {'ok' if v else 'non disponibile'}" for n, v in esito.items()]
                if self.app._chiusura.is_set():
                    return
                if esito.get("AniList"):
                    streaming.anime_con_anilist(self.app.stato, stop=self.app._chiusura)
                if self.app._chiusura.is_set():
                    return
                streaming.attiva_anteprime(self.app.stato, stop=self.app._chiusura)
                if self.app._chiusura.is_set():
                    return
                note.append("Anteprime: attivate (si creano ogni 2 ore, in pausa mentre guardi)")
                testo = "Fatto.\n\n" + "\n".join(note)
            except Exception as exc:
                testo = f"Non sono riuscito a finire: {exc}\n\n" + "\n".join(note)
            if not self.app._chiusura.is_set():
                self.after(0, lambda: (messagebox.showinfo(APP, testo), self.controlla()))
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="installa-extra-jellyfin")

    def saghe(self):
        crea_saghe(self.app, avvisa=True)

    def attiva_nvidia(self):
        if self.app._chiusura.is_set():
            return
        from core import streaming

        def lavora():
            try:
                streaming.attiva_nvidia(stop=self.app._chiusura)
                if self.app._chiusura.is_set():
                    return
                testo = "Fatto: Jellyfin ora usa la scheda video NVIDIA per le conversioni al volo."
            except Exception as exc:
                testo = f"Non sono riuscito ad attivarla: {exc}"
            if not self.app._chiusura.is_set():
                self.after(0, lambda: (messagebox.showinfo(APP, testo), self.controlla()))
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="attiva-nvidia-jellyfin")

    def sblocca_sospensione(self):
        """Se «Sospendi» spegne solo lo schermo: trovo il programma che la blocca e dico a Windows di ignorarlo."""
        from core import streaming
        self.app.stato("Cerco chi blocca la sospensione… conferma la richiesta di Windows")

        def lavora():
            try:
                esito = streaming.esegui_come_amministratore(streaming.script_blocchi_sospensione(), timeout=120)
            except Exception as exc:
                esito = f"errore={exc}"
            ignorati = [r.split("=", 1)[1] for r in (esito or "").splitlines() if r.startswith("ignorato=")]
            testo = ("Sistemato: Windows ora ignora " + ", ".join(ignorati) + ". Prova a sospendere il PC." if ignorati
                     else "Nessun programma blocca la sospensione adesso. Se le ventole restano accese, riprova "
                          "mentre succede.")
            self.after(0, lambda: messagebox.showinfo(APP, testo))
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="controlla-sospensione-pc")

    def prepara(self):
        from core import streaming
        cart = cartella_media()
        if not cart or not os.path.isdir(cart):
            return messagebox.showinfo(APP, "Scegli prima la cartella dei film e delle serie (pagina Libreria).")
        self.app.stato("Preparo Jellyfin e il risveglio dalla rete…")

        def lavora():
            try:
                if self.app._chiusura.is_set():
                    return
                installer = None
                if not streaming.percorso_jellyfin():
                    installer = streaming.scarica_installer(self.app.stato)
                if self.app._chiusura.is_set():
                    return
                sc = streaming.scheda_di_rete()
                if self.app._chiusura.is_set():
                    return
                self.app.stato("Windows ti chiede la conferma come amministratore…")
                esito = streaming.esegui_come_amministratore(
                    streaming.script_preparazione(installer, sc.get("nome") if sc else None, cart))
                if self.app._chiusura.is_set():
                    return
                logging.info("preparazione streaming: %s", esito)
                self.app.stato("Avvio Jellyfin…")
                if not streaming.avvia_server():
                    raise RuntimeError("Jellyfin non parte: riavvia il PC e premi «Ricontrolla».")
                if self.app._chiusura.is_set():
                    return
                streaming.configura(cart, self.app.stato)
                if not self.app._chiusura.is_set():
                    self.app.notifica("TV e streaming pronto", "Ora installa l'app Jellyfin sulla TV.")
            except Exception as exc:
                if not self.app._chiusura.is_set():
                    logging.exception("prepara streaming")
                    self.app.stato(f"Non completato: {exc}")
            finally:
                _programma_pagina(self, self.app, self.controlla)
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="prepara-server-streaming")


# =========================================================================== cosa sta facendo
class PaginaAttivita(ctk.CTkFrame):
    """Cosa sta facendo MyCinema adesso, cosa aspetta, e chi sta usando il disco."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        testa = intestazione(self, "Cosa sta facendo", "I lavori in corso, quelli in attesa e i programmi che stanno "
                                                        "usando di più il disco in questo momento.")
        testa.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        bottone_c(testa.azioni, "💽  Chi usa il disco", self.disco, width=170).pack(side="right")
        self.area = ctk.CTkScrollableFrame(self, fg_color="transparent", scrollbar_button_color=LINE2)
        self.area.grid(row=1, column=0, sticky="nsew")
        self.area.grid_columnconfigure(0, weight=1)
        self.dati_disco = None
        self.mostra()

    def _riquadro(self, r, titolo, righe):
        """Crea il riquadro la prima volta; dopo cambia solo le scritte (niente lampeggi)."""
        righe = righe or [("—", DIM)]
        if not hasattr(self, "_riquadri"):
            self._riquadri = {}
        esistente = self._riquadri.get(r)
        if esistente and esistente["f"].winfo_exists() and len(esistente["etichette"]) == len(righe):
            for et, (testo, colore) in zip(esistente["etichette"], righe):
                if et.cget("text") != testo or et.cget("text_color") != colore:
                    et.configure(text=testo, text_color=colore)
            return
        if esistente and esistente["f"].winfo_exists():
            for et in esistente["etichette"]:
                et.destroy()
            f, vuota = esistente["f"], esistente["fine"]
            vuota.destroy()
        else:
            f = card(self.area, corner_radius=12)
            f.grid(row=r, column=0, sticky="ew", pady=4)
            etichetta(f, titolo, TXT, 15, True).pack(anchor="w", padx=16, pady=(12, 4))
        etichette = []
        for testo, colore in righe:
            et = etichetta(f, testo, colore, 12, anchor="w", justify="left", wraplength=880)
            et.pack(anchor="w", padx=16, pady=1)
            etichette.append(et)
        fine = ctk.CTkFrame(f, height=8, fg_color="transparent")
        fine.pack()
        self._riquadri[r] = {"f": f, "etichette": etichette, "fine": fine}

    def mostra(self):
        from core import attivita
        if not self.winfo_exists():
            return
        ora = time.time()
        in_corso, finiti = (attivita.raggruppa(v) for v in attivita.adesso())
        self._riquadro(0, "In corso", [(f"⏳ {v['testo']} — da {attivita.durata(ora - v['inizio'])}"
                                        + (f"  ·  {v['dettaglio']}" if v["dettaglio"] else ""), CINEMA)
                                       for v in in_corso] or [("Niente: MyCinema è a riposo ✓", ACC)])
        attese = []
        oss = getattr(self.app, "osservatore_raccolta", None)
        if oss:
            if oss.primo_evento is not None:
                attese.append(("📥 Raccolta: sono arrivati file, aspetto che finiscano di scriversi", DIM))
            elif oss.ricontrolla_alle:
                attese.append((f"📥 Raccolta: ricontrollo fra {attivita.durata(max(0, oss.ricontrolla_alle - ora))}",
                               DIM))
            attese.append((f"📥 Raccolta: parte da sola quando arriva un file; controllo completo fra "
                           f"{attivita.durata(max(0, oss.prossimo_completo - ora))}", DIM))
        tel = self.app.pagine.get("sincronizza") if hasattr(self.app.pagine, "get") else None
        if tel is not None and getattr(tel, "auto", None) is not None and tel.auto.get():
            if tel.ultimo_giro:
                attese.append((f"📲 Telefono: ultima copia {attivita.durata(ora - tel.ultimo_giro)} fa", DIM))
            attese.append(("📲 Telefono: copio solo quando nella cartella arrivano file nuovi (e hanno finito di "
                           "arrivare); se non c'è niente di nuovo non lo disturbo", DIM))
        if getattr(self.app, "guardando", False):
            attese.append(("🎬 Stai guardando qualcosa: Raccolta e copia sul telefono aspettano che finisci", WARN))
        attese.append(("🖼 Jellyfin: anteprime delle scene ogni 2 ore e scansione completa ogni 6 ore; mentre guardi si "
                       "fermano e ripartono quando hai finito", DIM))
        self._riquadro(1, "In attesa", attese)
        self._riquadro(2, "Finiti di recente", [
            (f"{'✓' if v['esito'] == 'ok' else '✗'} {dt.datetime.fromtimestamp(v['fine']).strftime('%H:%M')}  "
             f"{v['testo']} ({attivita.durata(v['fine'] - v['inizio'])})"
             + ("" if v["esito"] == "ok" else f" — {v['esito']}"), DIM if v["esito"] == "ok" else BAD)
            for v in finiti[:15]])
        if self.dati_disco is not None:
            righe = [(f"{nome}: {val / 1024**2:.1f} MB/s", WARN if val > 20 * 1024**2 else DIM)
                     for nome, val in self.dati_disco] or [("Non sono riuscito a leggerlo", DIM)]
            self._riquadro(3, "Chi usa il disco (e la rete) adesso", righe)
        # mentre la pagina è aperta si aggiorna da sola ogni 2 secondi
        self.after(2000, lambda: self.mostra() if self.winfo_ismapped() else self.after(2000, self._attendi))

    def _attendi(self):
        if self.winfo_exists():
            if self.winfo_ismapped():
                self.mostra()
            else:
                self.after(2000, self._attendi)

    def disco(self):
        if self.app._chiusura.is_set():
            return
        from core import attivita
        self.app.stato("Guardo chi sta usando il disco…")

        def lavora():
            if self.app._chiusura.is_set():
                return
            dati = attivita.chi_usa_il_disco(stop=self.app._chiusura)
            if self.app._chiusura.is_set():
                return
            self.dati_disco = dati
            _programma_pagina(self, self.app, lambda: self.app.stato("Fatto: vedi in fondo alla pagina"))
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="analisi-uso-disco")


def _stato_leggero():
    from core import pc_leggero
    try:
        return pc_leggero.stato()
    except Exception:
        return {}


def _player_protegge_riposo(app):
    """Check live player sessions, including PiP and the existing short-pause grace."""
    try:
        ui = getattr(app, "ui", None)
        player = getattr(ui, "_player", None)
        return player is not None and player.in_uso()
    except Exception:
        logging.debug("stato player per il riposo", exc_info=True)
        return True  # Unknown player state must not authorize automatic sleep.


def _programma_sospensione(app, stop):
    from core import streaming
    if stop.is_set() or _player_protegge_riposo(app):
        return

    def sospendi():
        # Playback may have started since the worker queued this UI callback.
        if not stop.is_set() and not _player_protegge_riposo(app):
            streaming.sospendi()

    app.after(0, sospendi)


def avvia_guardiano_streaming(app, primo=30_000, stop=None):
    """Ogni minuto: se si sta guardando qualcosa da Jellyfin, il PC non va a riposo.

    I lavori e i timer si fermano quando viene chiusa l'app.
    """
    from core import streaming
    stop = stop or getattr(app, "_chiusura", None) or threading.Event()
    stato = {"sveglio": False}

    stato["ultimo"] = time.time()
    stato["risveglio"] = None

    def torna_a_dormire():
        """Se il PC si è svegliato (per esempio accendendo la TV) e per qualche minuto nessuno lo usa né apre Jellyfin,
        lo rimetto in sospensione senza aspettare il riposo normale."""
        if stop.is_set():
            return
        adesso = time.time()
        if adesso - stato["ultimo"] > 150:   # il controllo ogni minuto è saltato: il PC dormiva
            stato["risveglio"] = adesso
            stato["usato"] = False
        stato["ultimo"] = adesso
        r = stato.get("risveglio")
        if not r or stato.get("usato"):
            return
        da_quando = adesso - r
        if (_player_protegge_riposo(app) or streaming.secondi_inattivo() < da_quando - 5
                or streaming.qualcuno_su_jellyfin()):
            stato["usato"] = True   # qualcuno l'ha usato: da qui vale il riposo normale
            return
        pg = app.pagine.get("raccolta") if hasattr(app.pagine, "get") else None
        minuti = int(str(impostazioni.carica().get("torna_a_dormire_min", "5")).split()[0])
        if da_quando >= minuti * 60 and not (pg and pg.lavorando) and not stop.is_set():
            stato["risveglio"] = None
            logging.info("risvegliato e non usato: torno in sospensione")
            _programma_sospensione(app, stop)

    from core import sonno
    sorvegliante = sonno.Guardiano()
    blocco_sonno = threading.Lock()

    def controlla_sonno(svelto=False):
        if stop.is_set() or not streaming.token_disponibile():
            return
        try:
            with blocco_sonno:
                azioni = sorvegliante.controlla(streaming.sessioni_complete())
        except Exception:
            return
        if stop.is_set():
            return
        veloce = False
        for tipo, sid, seg in azioni:
            if stop.is_set():
                return
            if tipo == "film":
                try:
                    streaming.pausa_film(sid, seg["quarto"])
                    logging.info("film a %d/4: messo in pausa per «Sei sveglio?»", seg["quarto"])
                except Exception:
                    logging.exception("pausa film")
                continue
            if tipo == "chiedi":
                try:
                    streaming.chiedi_se_sveglio(sid, seg["titolo"])
                except Exception:
                    logging.exception("sei sveglio")
                veloce = True
                continue
            try:
                streaming.pausa_sonno(sid)
            except Exception:
                logging.exception("pausa sonno")
            # subito: il punto dov'eri torna da riprendere e niente risulta visto (né da cancellare)
            try:
                from core import visti
                for percorso, serie, st_, ep in streaming.torna_al_segnalibro(seg):
                    visti.togli_da_jellyfin(percorso, serie, st_, ep)
                seg["ripristinato"] = True
                sonno.aggiorna_segnalibro(seg)
            except Exception:
                logging.exception("torna al segnalibro")
            app.after(0, lambda seg=seg: (app.notifica(
                "Ti sei addormentato? 😴", f"Ho messo in pausa su {seg['dispositivo']} e rimesso {seg['titolo']} "
                                          "dove eri arrivato."), archivio(app).aggiorna_visti(sempre=True)))
        if veloce and not svelto and not stop.is_set():   # per un minuto e mezzo guardo ogni 5 secondi se premi pausa/play
            def giro(n):
                if n > 0 and not stop.is_set():
                    controlla_sonno(svelto=True)
                    if n > 1 and not stop.is_set():
                        ciclo_vita.programma_timer(app, stop, 5000, lambda: giro(n - 1))
            ciclo_vita.programma_timer(app, stop, 5000, lambda: giro(18))

    def sospendi_se_fermo():
        """Il PC non lavora (nessuno lo usa, nessuno guarda, nessun lavoro, niente a schermo intero) da quanto
        scelto in «Riposo dopo»: lo sospendo io, anche se un programma tiene sveglio Windows."""
        if stop.is_set():
            return
        adesso = time.time()
        if adesso - stato.get("giro_sosp", adesso) > 150:   # il controllo è saltato: il PC dormiva
            stato["svegliato"] = adesso
        stato["giro_sosp"] = adesso
        imp = impostazioni.carica()
        scelta = str(imp.get("riposo_min", "30 min"))
        if not imp.get("sospendi_da_solo", True) or not scelta.split()[0].isdigit():
            return
        minuti = int(scelta.split()[0])
        # appena acceso o appena svegliato (dalla TV): do il tempo di aprire Jellyfin; dopo il risveglio decide
        # «torna a dormire»
        if adesso - stato.setdefault("avvio", adesso) < 10 * 60:
            return
        r = max(stato.get("risveglio") or 0, stato.get("svegliato") or 0)
        if r and adesso - r < max(minuti * 60, 10 * 60):
            return
        if stop.is_set() or streaming.secondi_inattivo() < minuti * 60:
            return
        from core import attivita as reg, raccolta as rac
        if (reg.adesso()[0] or rac.in_corso() or getattr(app, "guardando", False)
                or _player_protegge_riposo(app)):
            return
        # chi usa MyCinema dal telefono (anche solo per sfogliare) o guarda col player non deve trovarsi il PC a riposo
        try:
            ui = getattr(app, "ui", None)
            if ui is not None and ui.telefono_attivo(max(minuti, 10) * 60):
                return
        except Exception:
            logging.debug("telefono/player per il riposo", exc_info=True)
        if streaming.qualcuno_su_jellyfin(600) or streaming.schermo_intero_attivo():
            return
        tel = app.pagine.get("sincronizza") if hasattr(app.pagine, "get") else None
        if tel is not None and getattr(tel, "in_corso", False):
            return
        logging.info("PC fermo da %d minuti: lo sospendo", minuti)
        stato["ultimo"] = time.time()
        _programma_sospensione(app, stop)

    def controlla_jellyfin():
        """Jellyfin è installato e configurato ma non risponde da qualche minuto: lo faccio ripartire da solo
        (al massimo 3 volte all'ora) e te lo dico sul telefono. Si spegne in Impostazioni."""
        if stop.is_set():
            return
        imp = impostazioni.carica()
        if not streaming.token_disponibile() or not imp.get("jellyfin_guardiano", True):
            return
        adesso = time.time()
        if adesso - stato.get("jf_ultimo", adesso) > 150:   # il controllo è saltato: il PC dormiva
            stato["jf_dopo_sveglia"] = adesso
            stato["jf_giu"] = 0
        stato["jf_ultimo"] = adesso
        if streaming.in_esecuzione():
            stato["jf_giu"] = 0
            return
        if stato.get("jf_lavoro") or not streaming.percorso_jellyfin():
            return
        if stop.is_set() or adesso - max(stato.get("jf_dopo_sveglia", 0), stato.setdefault("jf_avvio", adesso)) < 300:
            return   # appena acceso o appena svegliato: gli do il tempo di partire
        stato["jf_giu"] = stato.get("jf_giu", 0) + 1
        if stato["jf_giu"] < 3:   # tre controlli di fila (tre minuti) senza risposta
            return
        recenti = [t for t in stato.get("jf_riavvii", []) if adesso - t < 3600]
        stato["jf_riavvii"] = recenti
        if len(recenti) >= 3:
            return
        recenti.append(adesso)
        stato["jf_lavoro"] = True
        stato["jf_giu"] = 0

        def riavvia():
            try:
                if stop.is_set():
                    return
                logging.warning("Jellyfin non risponde: lo faccio ripartire")
                ok = streaming.avvia_server()
                if stop.is_set():
                    return
                logging.info("Jellyfin %s", "ripartito" if ok else "non riparte")
                from core import notifiche_tel
                notifiche_tel.invia("Jellyfin riavviato" if ok else "Jellyfin non riparte",
                                    "Non rispondeva da qualche minuto: l'ho fatto ripartire." if ok else
                                    "Non rispondeva e non sono riuscito a farlo ripartire. Controlla il PC.", stop=stop, app=app)
            except Exception:
                logging.exception("riavvio Jellyfin")
            finally:
                stato["jf_lavoro"] = False
        if not stop.is_set():
            ciclo_vita.avvia_thread(app, stop, riavvia, nome="jellyfin-guardiano")

    blocco_ciclo = threading.Lock()

    def controlla():
        if stop.is_set():
            return
        if not blocco_ciclo.acquire(blocking=False):
            if not stop.is_set():
                ciclo_vita.programma(app, stop, 60_000, controlla)
            return

        def lavora_davvero():
            if stop.is_set():
                return
            try:
                controlla_jellyfin()
            except Exception:
                logging.exception("guardiano Jellyfin")
            if stop.is_set():
                return
            controlla_sonno()
            if stop.is_set():
                return
            if impostazioni.carica().get("torna_a_dormire", True):
                try:
                    torna_a_dormire()
                except Exception:
                    logging.exception("torna a dormire")
            if stop.is_set():
                return
            try:
                sospendi_se_fermo()
            except Exception:
                logging.exception("sospendi da solo")
            if stop.is_set():
                return
            if stato.get("giri", 0) % 15 == 0:   # riepilogo della settimana sul telefono (domenica sera)
                try:
                    from core import riepilogo
                    if riepilogo.da_mandare():
                        riepilogo.manda(archivio(app).analisi)
                except Exception:
                    logging.exception("riepilogo settimana")
            if stop.is_set():
                return
            if stato.get("giri", 0) % 2 == 0:   # ogni 2 minuti: «✓ L'ho visto» toccati sul telefono
                try:
                    from core import visti_telefono
                    fatti = visti_telefono.gestisci_risposte(
                        lambda portati: app.after(0, lambda: dopo_raccolta(app, portati, avvisa=False)),
                        app=app, stop=stop)
                    if fatti:
                        logging.info("visti dal telefono: %s", ", ".join(fatti))
                        app.after(0, lambda: app.notifica("Visto dal telefono ✓", ", ".join(fatti)))
                        archivio(app).aggiorna_visti(sempre=True)
                except Exception:
                    logging.exception("visti dal telefono")
            if stop.is_set():
                return
            fotografia = streaming.fotografia_visione()
            sessioni_precedenti = stato.get("guardava_sessioni", set())
            # Una risposta assente non dimostra che le riproduzioni siano finite.
            sessioni = sessioni_precedenti if fotografia is None else fotografia
            elementi = {item for _, item, _ in sessioni}
            ora_guarda = fotografia is None or bool(elementi)
            ora_guarda = ora_guarda or _player_protegge_riposo(app)
            if ora_guarda:
                stato["ultima_visione"] = time.time()
            # mentre guardi, le copie e le scansioni pesanti aspettano (finché non smetti da 5 minuti)
            app.guardando = ora_guarda or time.time() - stato.get("ultima_visione", 0) < 300
            # gioco (o video) a schermo intero su questo PC: come mentre guardi, ma le anteprime di Jellyfin si
            # fermano del tutto (usano la scheda video). Resta «in gioco» 2 minuti dopo, per i caricamenti.
            try:
                schermo = streaming.schermo_intero_attivo()
            except Exception:
                schermo = False
            if schermo:
                stato["ultimo_gioco"] = time.time()
            app.gioco = schermo or time.time() - stato.get("ultimo_gioco", 0) < 120
            # i lavori pesanti di Jellyfin (anteprime, scansione, sigle) si fermano mentre guardi o giochi e
            # ripartono dopo; mentre guardi, a basso regime continuano piano
            modo = "gioco" if app.gioco else ("guarda" if app.guardando else None)
            if modo != stato.get("jellyfin_modo"):
                try:
                    from core import coordinatore
                    basso = coordinatore.basso_regime() and modo == "guarda"
                    if modo:
                        if basso and streaming.rallenta_jellyfin():
                            logging.info("stai guardando: anteprime e scansione di Jellyfin a basso regime")
                        fermati = streaming.ferma_lavori_pesanti(solo_non_rallentabili=basso)
                        if fermati:
                            logging.info("%s: fermati %d lavori di Jellyfin",
                                         "gioco a schermo intero" if modo == "gioco" else "stai guardando", len(fermati))
                    else:
                        if streaming.ripristina_jellyfin():
                            logging.info("hai finito: Jellyfin torna a piena velocità")
                        ripartiti = streaming.riprendi_lavori_pesanti()
                        if ripartiti:
                            logging.info("hai finito: ripartiti %d lavori di Jellyfin", len(ripartiti))
                    stato["jellyfin_modo"] = modo
                except Exception:
                    logging.exception("lavori pesanti jellyfin")
            elif modo and stato.get("giri", 0) % 5 == 0:
                try:   # se nel frattempo ne è partito uno da solo (a orario), lo fermo
                    from core import coordinatore
                    streaming.ferma_lavori_pesanti(
                        solo_non_rallentabili=coordinatore.basso_regime() and modo == "guarda")
                except Exception:
                    pass
            if not modo and getattr(app, "_pulizia_in_attesa", False) and not stop.is_set():
                logging.info("hai finito: faccio adesso la pulizia automatica rimandata")
                try:   # una sola volta per tutta la serata: una sola rilettura di Jellyfin
                    cancella_in_automatico(app, stop=stop)
                except Exception:
                    logging.exception("pulizia automatica rimandata")
            guardando = impostazioni.carica().get("sveglio_streaming", True) and ora_guarda
            stato["giri"] = stato.get("giri", 0) + 1
            if stato["giri"] == 1 and not app.guardando:
                try:   # MyCinema chiuso mentre guardavi: Jellyfin torna ai valori di prima
                    if streaming.ripristina_jellyfin():
                        logging.info("Jellyfin riportato a piena velocità (era rimasto a basso regime)")
                except Exception:
                    logging.exception("ripristino regime Jellyfin")
            terminate = sessioni_precedenti - sessioni
            stato["guardava_sessioni"] = sessioni
            from core import profili
            altri = sorted({pid for _, _, pid in terminate if pid and pid != profili.id_attivo()})
            if (altri or stato["giri"] % 5 == 0) and modo != "gioco" and not stop.is_set():
                streaming.sincronizza_profili_non_attivi(stop=stop, priorita=altri[0] if altri else None)
            if terminate or stato["giri"] % 60 == 0:
                archivio(app).aggiorna_visti()   # hai appena finito di guardare (o, per sicurezza, ogni ora)
            if guardando != stato["sveglio"]:
                stato["sveglio"] = guardando
                def aggiorna_riposo():
                    if not stop.is_set():
                        streaming.tieni_sveglio(guardando)
                app.after(0, aggiorna_riposo)   # va chiamato dal thread principale

        def lavora():
            try:
                lavora_davvero()
            finally:
                blocco_ciclo.release()

        if stop.is_set():
            blocco_ciclo.release()
            return
        try:
            ciclo_vita.avvia_thread(app, stop, lavora, nome="guardiano-streaming")
        except Exception:
            blocco_ciclo.release()
            raise
        if not stop.is_set():
            ciclo_vita.programma(app, stop, 60_000, controlla)
    if not stop.is_set():
        ciclo_vita.programma(app, stop, primo, controlla)
