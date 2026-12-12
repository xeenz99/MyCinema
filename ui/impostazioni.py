"""Pagina Impostazioni."""

import os
import webbrowser

import customtkinter as ctk

from core import aggiornamenti, android, impostazioni, sfondo
from core.versione import VERSIONE
from ui import tema
from ui.tema import DIM, TXT, bottone, card, etichetta, interruttore, schede, sezione


class PaginaImpostazioni(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        imp = impostazioni.carica()
        self.grid_columnconfigure(0, weight=1)
        tema.intestazione(self, "Impostazioni", f"MyCinema {VERSIONE}", "⚙").grid(row=0, column=0, sticky="ew", pady=(0, 14))
        area = ctk.CTkScrollableFrame(self, fg_color="transparent")
        area.grid(row=1, column=0, sticky="nsew")
        self.grid_rowconfigure(1, weight=1)
        area.grid_columnconfigure(0, weight=1)

        def riquadro(r, titolo, testo):
            f = card(area)
            f.grid(row=r, column=0, sticky="ew", pady=5)
            t = ctk.CTkFrame(f, fg_color="transparent")
            t.pack(side="left", fill="x", expand=True, padx=18, pady=14)
            etichetta(t, titolo, bold=True, anchor="w").pack(anchor="w")
            etichetta(t, testo, DIM, 12, anchor="w", justify="left", wraplength=640).pack(anchor="w")
            dx = ctk.CTkFrame(f, fg_color="transparent")
            dx.pack(side="right", padx=18)
            return dx

        sezione(area, "Aspetto").grid(row=0, column=0, sticky="w", pady=(0, 4))
        dx = riquadro(1, "Tema", "Scuro, chiaro, oppure lo stesso di Windows.")
        self.tema = schede(dx, ["Scuro", "Chiaro", "Sistema"], self._tema, height=32)
        self.tema.set(imp.get("tema", "Scuro"))
        self.tema.pack()
        dx = riquadro(2, "Barra del titolo integrata", "La barra in alto ha i colori dell'app. Se dà problemi con il tuo "
                                                       "schermo, spegnila per usare quella classica di Windows "
                                                       "(serve riaprire MyCinema).")
        self.integrata = ctk.BooleanVar(value=not imp.get("barra_classica"))
        interruttore(dx, "", self.integrata, command=lambda: impostazioni.imposta("barra_classica", not self.integrata.get())
                     ).pack()

        sezione(area, "Avvio e sottofondo").grid(row=3, column=0, sticky="w", pady=(14, 4))
        dx = riquadro(4, "Avvia con Windows", "MyCinema parte nascosto all'accensione, con l'icona vicino all'orologio: "
                                              "raccolta dei download, avvisi delle uscite e PC sveglio mentre guardi "
                                              "sulla TV funzionano anche a finestra chiusa. Consigliato.")
        self.avvio = ctk.BooleanVar(value=sfondo.avvio_attivo())
        interruttore(dx, "", self.avvio, command=self._avvio).pack()
        dx = riquadro(5, "Chiudendo la finestra resta in sottofondo", "La X nasconde la finestra invece di chiudere il "
                                                                      "programma. Per uscire: tasto destro sull'icona › Esci.")
        self.sfondo = ctk.BooleanVar(value=imp.get("sfondo", True))
        interruttore(dx, "", self.sfondo, command=lambda: impostazioni.imposta("sfondo", self.sfondo.get())).pack()
        dx = riquadro(6, "Notifiche di Windows", "Nuovi episodi usciti, arrivi dalla raccolta, cose già viste "
                                                 "da cancellare, fine della copia sul telefono.")
        self.notif = ctk.BooleanVar(value=imp.get("notifiche", True))
        interruttore(dx, "", self.notif, command=lambda: impostazioni.imposta("notifiche", self.notif.get())).pack()
        if not app.icona or not app.icona.attiva:
            etichetta(area, "ℹ  L'icona vicino all'orologio non è disponibile in questa installazione: le notifiche "
                            "compaiono come messaggi nell'app.", tema.WARN, 12, anchor="w").grid(row=7, column=0, sticky="w")

        # notifiche sul telefono (ntfy)
        from core import notifiche_tel
        dx = riquadro(8, "Notifiche anche sul telefono", "Installa l'app gratuita «ntfy» (Play Store o App Store), "
                                                         "premi + e iscriviti a questo nome:  "
                                                         f"{notifiche_tel.argomento()}\nTienilo per te: chi lo "
                                                         "conosce può leggere gli avvisi.")
        self.ntfy = ctk.BooleanVar(value=imp.get("ntfy_attivo", False))
        interruttore(dx, "", self.ntfy, command=lambda: impostazioni.imposta("ntfy_attivo", self.ntfy.get())).pack()
        bottone(dx, "Copia il nome", lambda: (self.clipboard_clear(), self.clipboard_append(notifiche_tel.argomento()),
                                              app.stato("Nome copiato: incollalo nell'app ntfy.")),
                primario=False, width=130, height=28).pack(pady=(6, 0))
        bottone(dx, "Invia una prova", self._prova_ntfy, primario=False, width=130, height=28).pack(pady=(4, 0))

        sezione(area, "Pulizia automatica").grid(row=14, column=0, sticky="w", pady=(14, 4))
        dx = riquadro(15, "Cancella da solo quello che hai già visto", "Episodi: quando hai visto anche i 2 dopo. "
                                                                       "Film: il giorno dopo averli finiti. Mai gli "
                                                                       "episodi andati avanti mentre dormivi.")
        self.auto_canc = ctk.BooleanVar(value=imp.get("auto_cancella", True))
        interruttore(dx, "", self.auto_canc, command=lambda: impostazioni.imposta("auto_cancella",
                                                                               self.auto_canc.get())).pack()
        dx = riquadro(16, "Nel Cestino", "Acceso: si possono recuperare, ma lo spazio torna libero solo quando "
                                         "svuoti il Cestino. Spento: eliminati subito, spazio libero subito.")
        self.cestino = ctk.BooleanVar(value=imp.get("pulizia_cestino", True))
        interruttore(dx, "", self.cestino, command=lambda: impostazioni.imposta("pulizia_cestino",
                                                                             self.cestino.get())).pack()

        sezione(area, "Aggiornamenti").grid(row=9, column=0, sticky="w", pady=(14, 4))
        dx = riquadro(10, f"Versione {VERSIONE}", f"Gli aggiornamenti arrivano da github.com/{aggiornamenti.repo() or '…'} "
                                                 "e si installano da soli dopo la tua conferma.")
        bottone(dx, "⟳  Controlla ora", lambda: app.controlla_aggiornamenti(manuale=True), width=150).pack()

        sezione(area, "Dati").grid(row=11, column=0, sticky="w", pady=(14, 4))
        dx = riquadro(12, "Cartella dei dati di MyCinema", android.cartella_dati() + "\nImpostazioni, visti, lista, registro, "
                                                                                     "ADB e cache delle locandine.")
        bottone(dx, "📂  Apri", lambda: os.startfile(android.cartella_dati()) if os.name == "nt" else None,
                primario=False, width=100).pack()
        dx = riquadro(13, "Progetto su GitHub", "Codice, novità e segnalazioni.")
        bottone(dx, "Apri pagina", lambda: webbrowser.open(f"https://github.com/{aggiornamenti.repo()}"),
                primario=False, width=120).pack()

    def _prova_ntfy(self):
        from core import notifiche_tel
        try:
            ok = notifiche_tel.invia("MyCinema", "Prova: le notifiche arrivano anche qui 🎬", sempre=True, attendi=True)
            self.app.stato("Notifica di prova inviata: controlla il telefono." if ok else "Invio non riuscito.")
        except Exception as exc:
            self.app.stato(f"Invio non riuscito: {exc}")

    def _tema(self, v):
        impostazioni.imposta("tema", v)
        self.app.applica_tema(v)

    def _avvio(self):
        try:
            sfondo.imposta_avvio(self.avvio.get())
            self.app.stato("MyCinema partirà con Windows." if self.avvio.get() else "MyCinema non partirà più con Windows.")
        except Exception as exc:
            self.avvio.set(sfondo.avvio_attivo())
            self.app.stato(f"Non riesco a cambiarlo: {exc}")
