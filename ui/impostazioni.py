"""Pagina Impostazioni."""

import logging
import os
import subprocess
import sys
import webbrowser

import customtkinter as ctk

from core import aggiornamenti, android, ciclo_vita, impostazioni, sfondo, lingua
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
        self.nuova = ctk.BooleanVar(value=imp.get("interfaccia", "nuova") == "nuova")

        def cambia_grafica():
            impostazioni.imposta("interfaccia", "nuova" if self.nuova.get() else "classica")
            if self.nuova.get() and getattr(app, "ui", None):
                app.withdraw()
                app.ui.apri_finestra()
        ctk.CTkCheckBox(dx, text="Nuova grafica", variable=self.nuova, command=cambia_grafica,
                        font=tema.font(12)).pack(pady=(8, 0))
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
        self.riep = ctk.BooleanVar(value=imp.get("riepilogo_settimana", True))
        ctk.CTkCheckBox(dx, text="Riepilogo della domenica", variable=self.riep, font=tema.font(11),
                        command=lambda: impostazioni.imposta("riepilogo_settimana", self.riep.get())).pack(pady=(6, 0))

        sezione(area, "Pulizia automatica").grid(row=14, column=0, sticky="w", pady=(14, 4))
        dx = riquadro(15, "Cancella da solo quello che hai già visto", "Gli episodi vengono eliminati quando hai visto anche il numero di episodi successivi scelto. "
                                                                       "Film: il giorno dopo averli finiti. Mai gli episodi andati avanti mentre dormivi.")
        self.auto_canc = ctk.BooleanVar(value=imp.get("auto_cancella", True))
        interruttore(dx, "", self.auto_canc, command=lambda: impostazioni.imposta("auto_cancella",
                                                                               self.auto_canc.get())).pack()
        valore_auto = str(imp.get("auto_cancella_dopo", 1))
        self.auto_canc_dopo = ctk.StringVar(value=valore_auto if valore_auto in ("1", "2", "3", "4", "5") else "1")
        ctk.CTkOptionMenu(dx, values=["1", "2", "3", "4", "5"], variable=self.auto_canc_dopo,
                          width=72, height=28, command=lambda valore: impostazioni.imposta(
                              "auto_cancella_dopo", int(valore))).pack(pady=(8, 0))
        dx = riquadro(16, "Quarantena recuperabile", "Acceso: i video rimossi automaticamente restano recuperabili. "
                                         "Lo spazio si libera solo eliminandoli dalla quarantena. Spento: eliminazione definitiva.")
        self.cestino = ctk.BooleanVar(value=imp.get("pulizia_cestino", True))
        interruttore(dx, "", self.cestino, command=lambda: impostazioni.imposta("pulizia_cestino",
                                                                             self.cestino.get())).pack()

        bottone(dx, "Gestisci quarantena", self._gestisci_quarantena, primario=False, width=170).pack(pady=(6, 0))

        sezione(area, "Aggiornamenti").grid(row=9, column=0, sticky="w", pady=(14, 4))
        dx = riquadro(10, f"Versione {VERSIONE}", f"Gli aggiornamenti arrivano da github.com/{aggiornamenti.repo() or '…'} "
                                                 "e si installano da soli dopo la tua conferma.")
        bottone(dx, "⟳  Controlla ora", lambda: app.controlla_aggiornamenti(manuale=True), width=150).pack()

        sezione(area, "Dati").grid(row=11, column=0, sticky="w", pady=(14, 4))
        dx = riquadro(12, "Cartella dei dati di MyCinema", android.cartella_dati() + "\nImpostazioni, visti, lista, registro, "
                                                                                     "ADB e cache delle locandine.")
        bottone(dx, "📂  Apri", lambda: os.startfile(android.cartella_dati()) if os.name == "nt" else None,
                primario=False, width=100).pack()
        self._backup_sezione(area, riquadro, imp)

        # Profili personali Jellyfin: i segreti restano nell'archivio DPAPI.
        from core import profili
        sezione(area, "Profili").grid(row=20, column=0, sticky="w", pady=(14, 4))
        voci_profili = profili.elenco()
        self._profili_mappa = {}
        for voce in voci_profili:
            account = voce.get("jellyfin_utente") or "account non collegato"
            etichetta_profilo = f"{voce['nome']} · {account} · {voce['id'][:6]}"
            self._profili_mappa[etichetta_profilo] = voce["id"]
        attivo = profili.attivo()
        attivo_label = next((k for k, v in self._profili_mappa.items() if v == attivo["id"]),
                            attivo["nome"])
        dx = riquadro(21, "Profilo attivo", "Ogni profilo usa il proprio account Jellyfin, la propria cronologia e la propria lista Da vedere. "
                                               "Il cambio profilo riavvia MyCinema in modo controllato.")
        self.profilo_scelta = ctk.StringVar(value=attivo_label)
        self.profilo_menu = ctk.CTkOptionMenu(dx, values=list(self._profili_mappa) or [attivo_label],
                                               variable=self.profilo_scelta, width=220, height=28)
        self.profilo_menu.pack(pady=(0, 5))
        bottone(dx, "Attiva profilo", self._attiva_profilo, width=145, height=28).pack(pady=(3, 0))
        bottone(dx, "Aggiungi account Jellyfin", self._aggiungi_profilo,
                primario=False, width=190, height=28).pack(pady=(5, 0))

        if attivo["id"] == "principale" and not attivo.get("dati_migrati", False):
            sezione(area, "Migrazione dei dati personali").grid(row=22, column=0, sticky="w", pady=(14, 4))
            dx = riquadro(23, "Sposta gli archivi nel profilo principale",
                          "Prima crea e verifica un backup completo. Poi copia cronologia, lista Da vedere e stato pulizia "
                          "nella cartella del profilo. I file originali non vengono cancellati.")
            bottone(dx, "Migra dopo il backup", self._migra_dati_principale, width=175, height=30).pack()
        dx = riquadro(13, "Progetto su GitHub", "Codice, novità e segnalazioni.")
        bottone(dx, "Apri pagina", lambda: webbrowser.open(f"https://github.com/{aggiornamenti.repo()}"),
                primario=False, width=120).pack()


    def _gestisci_quarantena(self):
        from tkinter import messagebox
        from core import pulizia_visti
        from ui.pagine_media import cartella_media
        w = ctk.CTkToplevel(self.app)
        w.title("Quarantena MyCinema")
        w.geometry("700x480")
        w.transient(self.app)
        area = ctk.CTkScrollableFrame(w)
        area.pack(fill="both", expand=True, padx=12, pady=12)

        def mostra():
            for figlio in area.winfo_children():
                figlio.destroy()
            radice = cartella_media()
            voci = pulizia_visti.inventario_quarantena_windows(radice) if radice else []
            totale = sum(v.get("dimensione", 0) for v in voci)
            etichetta(area, "Spazio occupato verificato: " + pulizia_visti.gb(totale), TXT, 14).pack(anchor="w")
            for voce in voci:
                riga = ctk.CTkFrame(area)
                riga.pack(fill="x", pady=4)
                etichetta(riga, voce.get("origine", voce["cartella"]), TXT, 12, wraplength=480).pack(anchor="w")
                if not voce["verificata"]:
                    etichetta(riga, "Voce non verificabile: nessuna operazione consentita", DIM, 12).pack(anchor="w")
                    continue
                bottone(riga, "Ripristina", lambda v=voce: azione(v, False), width=110).pack(side="left", padx=4)
                bottone(riga, "Elimina definitivamente", lambda v=voce: azione(v, True), width=180).pack(side="left", padx=4)

        def azione(voce, elimina):
            if not messagebox.askyesno("Quarantena MyCinema",
                    ("Eliminare definitivamente? " if elimina else "Ripristinare? ") + voce["origine"],
                    parent=w, default="no"):
                return
            try:
                if elimina:
                    liberati = pulizia_visti.svuota_voce_quarantena_windows(voce["cartella"], conferma=True, attesa=(voce["origine"], voce["identita"]))
                    messagebox.showinfo("MyCinema", "Spazio liberato: " + pulizia_visti.gb(liberati), parent=w)
                else:
                    pulizia_visti.ripristina_e_tieni(voce)
            except (OSError, ValueError, TypeError, KeyError) as exc:
                messagebox.showerror("MyCinema", str(exc), parent=w)
            mostra()

        mostra()

    def _aggiorna_menu_profili(self, selezionato=None):
        from core import profili
        voci = profili.elenco()
        self._profili_mappa = {}
        for voce in voci:
            account = voce.get("jellyfin_utente") or "account non collegato"
            etichetta_profilo = f"{voce['nome']} · {account} · {voce['id'][:6]}"
            self._profili_mappa[etichetta_profilo] = voce["id"]
        attivo = selezionato or profili.id_attivo()
        etichetta_attiva = next((k for k, v in self._profili_mappa.items() if v == attivo),
                                next(iter(self._profili_mappa), "Nessun profilo"))
        self.profilo_menu.configure(values=list(self._profili_mappa) or [etichetta_attiva])
        self.profilo_scelta.set(etichetta_attiva)

    def _aggiungi_profilo(self):
        from tkinter import messagebox
        w = ctk.CTkToplevel(self.app)
        w.title("Aggiungi account Jellyfin")
        w.geometry("430x360")
        w.resizable(False, False)
        w.configure(fg_color=tema.BG)
        w.transient(self.app)
        w.grab_set()
        etichetta(w, "Nuovo profilo", TXT, 17, True).pack(anchor="w", padx=20, pady=(18, 4))
        etichetta(w, "Accedi con l'account Jellyfin da associare. La password e il token saranno cifrati con Windows.",
                  DIM, 12, anchor="w", justify="left", wraplength=380).pack(anchor="w", padx=20, pady=(0, 14))

        campi = {}
        for chiave, testo, segreto in (("nome", "Nome del profilo", False),
                                       ("utente", "Nome utente Jellyfin", False),
                                       ("password", "Password Jellyfin", True)):
            etichetta(w, testo, TXT, 12).pack(anchor="w", padx=20, pady=(7, 3))
            campo = ctk.CTkEntry(w, width=380, height=34, show="*" if segreto else "")
            campo.pack(padx=20, fill="x")
            campi[chiave] = campo
        stato = etichetta(w, "", DIM, 11)
        stato.pack(anchor="w", padx=20, pady=(8, 0))
        riga = ctk.CTkFrame(w, fg_color="transparent")
        riga.pack(fill="x", padx=20, pady=14)

        def collega():
            nome = campi["nome"].get().strip()
            utente = campi["utente"].get().strip()
            password = campi["password"].get()
            if not nome or not utente or not password:
                messagebox.showwarning("MyCinema", "Compila tutti e tre i campi.", parent=w)
                return
            conferma.configure(state="disabled")
            stato.configure(text="Verifico l'account con Jellyfin…")
            from core import ciclo_vita, streaming

            def lavora():
                try:
                    voce = streaming.crea_profilo_autenticato(nome, utente, password)
                    errore = None
                except Exception as exc:
                    voce, errore = None, str(exc)

                def concluso():
                    if not w.winfo_exists():
                        return
                    conferma.configure(state="normal")
                    if errore:
                        stato.configure(text="Accesso non riuscito.")
                        messagebox.showerror("MyCinema", errore, parent=w)
                        return
                    self._aggiorna_menu_profili()
                    w.destroy()
                    self.app.stato(f"Profilo «{voce['nome']}» aggiunto. Puoi attivarlo dalle Impostazioni.")
                    messagebox.showinfo("MyCinema", "Account verificato e salvato in modo cifrato. Il profilo è pronto.")
                try:
                    self.app.after(0, concluso)
                except Exception:
                    pass

            ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="autenticazione-profilo-jellyfin")

        bottone(riga, "Annulla", w.destroy, primario=False, width=110).pack(side="right", padx=(8, 0))
        conferma = bottone(riga, "Verifica e aggiungi", collega, width=150)
        conferma.pack(side="right")


    def _migra_dati_principale(self):
        from tkinter import messagebox
        from core import backup, percorsi_profili, profili
        attivo = profili.attivo()
        if attivo["id"] != "principale" or attivo.get("dati_migrati", False):
            return
        destinazione = backup.destinazione()
        if not destinazione:
            messagebox.showwarning("MyCinema", "Prima scegli una cartella nella sezione Backup.")
            return
        if not messagebox.askyesno(
            "Migrazione profilo principale",
            "MyCinema si fermerà, creerà e verificherà un backup completo, poi copierà i tre archivi personali. "
            "I file originali resteranno al loro posto. Al termine l'app si riavvierà.\n\nContinuo?"
        ):
            return
        if not self.app._ferma_lavori():
            messagebox.showerror("MyCinema", "Migrazione annullata: alcuni lavori o salvataggi non sono terminati.")
            return
        try:
            esito = percorsi_profili.migra_principale()
            messaggio = ("Migrazione completata.\n\n"
                         f"Archivi copiati: {len(esito['file'])}\n"
                         f"Backup verificato: {esito['backup']}\n\n"
                         "I file originali sono stati conservati.")
            messagebox.showinfo("MyCinema", messaggio)
        except Exception as exc:
            messagebox.showerror(
                "MyCinema",
                f"Migrazione non completata: {exc}\n\n"
                "Il profilo continuerà a usare i file originali; eventuali copie parziali non sono attive."
            )
        try:
            if getattr(sys, "frozen", False):
                comando = [sys.executable, *sys.argv[1:]]
            else:
                comando = [sys.executable, os.path.abspath(sys.argv[0]), *sys.argv[1:]]
            subprocess.Popen(comando, cwd=os.path.dirname(os.path.abspath(sys.argv[0])) or None,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception as exc:
            messagebox.showerror("MyCinema", f"Non sono riuscito a riavviare MyCinema: {exc}. Riapri l'applicazione.")
            self.app.esci()
            return
        self.app.esci()

    def _attiva_profilo(self):
        from tkinter import messagebox
        from core import profili, streaming
        scelto = self._profili_mappa.get(self.profilo_scelta.get())
        precedente = profili.id_attivo()
        if not scelto or scelto == precedente:
            return
        try:
            streaming.verifica_profilo(scelto)
        except Exception as exc:
            messagebox.showerror("MyCinema", f"Non posso attivare questo profilo: {exc}")
            return
        nome = next((v["nome"] for v in profili.elenco() if v["id"] == scelto), "profilo")
        if not messagebox.askyesno("Cambio profilo", f"Attivo «{nome}»? MyCinema fermerà i lavori in sicurezza e si riavvierà."):
            return
        if not self.app._ferma_lavori():
            messagebox.showerror("MyCinema", "Cambio annullato: alcuni lavori o salvataggi non sono terminati.")
            return
        try:
            profili.imposta_attivo(scelto)
            if getattr(sys, "frozen", False):
                comando = [sys.executable, *sys.argv[1:]]
            else:
                comando = [sys.executable, os.path.abspath(sys.argv[0]), *sys.argv[1:]]
            subprocess.Popen(comando, cwd=os.path.dirname(os.path.abspath(sys.argv[0])) or None,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception as exc:
            try:
                profili.imposta_attivo(precedente)
            except Exception:
                pass
            messagebox.showerror("MyCinema", f"Non sono riuscito a riavviare MyCinema: {exc}. Il profilo precedente è stato ripristinato; riapri l'applicazione.")
            self.app.esci()
            return
        self.app.esci()

    def _backup_sezione(self, area, riquadro, imp):
        from core import backup
        sezione(area, "Backup").grid(row=17, column=0, sticky="w", pady=(14, 4))
        dest = backup.destinazione() or "non scelta"
        ultimo = imp.get("backup_ultimo") or "mai"
        tentativo = imp.get("backup_ultimo_tentativo") or "mai"
        esito = imp.get("backup_ultimo_esito") or ""
        errore = imp.get("backup_ultimo_errore") or ""
        descrizione_esito = {
            "riuscito": "riuscito",
            "parziale": "PARZIALE — non utilizzabile",
            "fallito": "NON riuscito",
            "interrotto": "interrotto",
        }.get(esito, "non disponibile")
        testo_backup = (f"Impostazioni, visti, coda e dati di MyCinema, più "
                        f"configurazione, utenti e visti di Jellyfin. Pochi MB, tiene gli ultimi 7."
                        f"\nCartella: {dest}\nUltimo backup riuscito: {ultimo}"
                        f"\nUltimo tentativo: {tentativo} · {descrizione_esito}")
        if errore:
            testo_backup += f"\nDettaglio: {errore}"
        dx = riquadro(18, "Backup automatico (ogni giorno)", testo_backup)
        self.bk_auto = ctk.BooleanVar(value=imp.get("backup_auto", True))
        interruttore(dx, "", self.bk_auto, command=lambda: impostazioni.imposta("backup_auto", self.bk_auto.get())
                     ).pack()
        bottone(dx, "Fai ora", self._backup_ora, width=130, height=28).pack(pady=(6, 0))
        bottone(dx, "Scegli cartella…", self._backup_cartella, primario=False, width=130, height=28).pack(pady=(4, 0))
        bottone(dx, "📂  Apri", lambda: os.startfile(backup.destinazione()) if os.name == "nt" and
                os.path.isdir(backup.destinazione() or "") else None, primario=False, width=130, height=28).pack(
            pady=(4, 0))
        dx = riquadro(19, "Ripristina MyCinema da un backup", "Rimette impostazioni, visti e dati di MyCinema com'erano "
                                                               "nel giorno scelto (poi MyCinema va riaperto). Per "
                                                               "Jellyfin c'è un file LEGGIMI dentro ogni backup.")
        bottone(dx, "Ripristina…", self._backup_ripristina, primario=False, width=130, height=28).pack()
        bottone(dx, "Ripristina solo un profilo…", self._backup_ripristina_profilo,
                primario=False, width=190, height=28).pack(pady=(5, 0))

        bottone(dx, lingua.t("settings.history_review"), self._verifica_storico, primario=False,
                width=190, height=28).pack(pady=(5, 0))

    def _verifica_storico(self):
        from tkinter import messagebox
        from core import visti, profili
        try:
            contesto = profili.contesto_attivo()
            d = visti.carica(rigorosa=True)
            if not d.get("conflitto_inventario"):
                return messagebox.showinfo("MyCinema", lingua.t("settings.history_review_clear"))
            voci = d.get("conflitti_inventario") or []
            if voci:
                elenco = "\n".join(visti.nome_voce(v) for v in voci[:15]) + ("\n…" if len(voci) > 15 else "")
                scelta = messagebox.askyesnocancel(
                    "MyCinema", lingua.t("settings.history_review_list") + "\n\n" + elenco + "\n\n"
                    + lingua.t("settings.history_review_native"), default="cancel")
                if scelta is None:
                    return
                visti.decidi_conflitto("storico" if scelta else "jellyfin", revisione=d["revisione_storico"], contesto=contesto)
                if scelta:
                    visti.rifletti(voci, True)
                return messagebox.showinfo("MyCinema", lingua.t("settings.history_review_done"))
            if not messagebox.askyesno(
                    "MyCinema", lingua.t("settings.history_review_conflict") + "\n\n" + lingua.t("settings.history_review_confirm"),
                    default="no"):
                return
            visti.risolvi_conflitto_inventario(conferma=True,
                                              revisione=d["revisione_storico"], contesto=contesto)
            messagebox.showinfo("MyCinema", lingua.t("settings.history_review_clear"))
        except Exception:
            logging.exception("verifica dello storico")
            messagebox.showerror("MyCinema", lingua.t("settings.history_review_error"))

    def _backup_ora(self):
        from core import attivita, backup, coordinatore
        self.app.stato("Faccio il backup…")

        def lavora():
            try:
                with coordinatore.lavoro("Backup di MyCinema e Jellyfin", self.app, self.app._chiusura,
                                         manuale=True) as i:
                    cart = backup.fai(self.app.stato, stop=self.app._chiusura,
                                      avanzamento=lambda f, testo: attivita.dettaglio(i, testo, f),
                                      limite=lambda: coordinatore.limite_backup(self.app))
                if not self.app._chiusura.is_set():
                    self.app.stato(f"Backup fatto: {cart}")
            except InterruptedError:
                return
            except Exception as exc:
                if not self.app._chiusura.is_set():
                    self.app.stato(f"Backup non riuscito: {exc}")
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="backup-manuale-ui")

    def _backup_cartella(self):
        from tkinter import filedialog
        c = filedialog.askdirectory(title="Dove salvo il backup? (meglio un disco diverso da C:)")
        if c:
            impostazioni.imposta("backup_cartella", c.replace("/", os.sep))
            self.app.stato(f"Backup in: {c}")

    def _backup_ripristina(self):
        from tkinter import messagebox
        from core import backup
        voci = backup.elenco()
        if not voci:
            return messagebox.showinfo("MyCinema", "Non trovo backup nella cartella scelta.")
        w = ctk.CTkToplevel(self.app)
        w.title("Ripristina da un backup")
        w.geometry("420x420")
        w.configure(fg_color=tema.BG)
        w.transient(self.app)
        etichetta(w, "Scegli il giorno da ripristinare", TXT, 15, True).pack(anchor="w", padx=18, pady=(16, 8))
        area = ctk.CTkScrollableFrame(w, fg_color="transparent")
        area.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        def scegli(nome):
            if not messagebox.askyesno("MyCinema", f"Ripristino i dati di MyCinema del {nome}?\n\nQuelli di adesso "
                                                   "vengono sostituiti. Poi MyCinema si chiude: riaprilo."):
                return
            # Prima del ripristino arresta worker e servizi: nessun processo deve
            # leggere o scrivere il database mentre viene sostituito.
            if not self.app._ferma_lavori():
                return messagebox.showerror(
                    "MyCinema", "Non posso ripristinare in sicurezza: alcuni lavori o salvataggi sono ancora attivi. "
                    "Attendi e riprova."
                )
            try:
                backup.ripristina_mycinema(nome)
            except Exception as exc:
                messagebox.showerror("MyCinema", f"Ripristino non riuscito: {exc}")
                self.app.esci()
                return
            w.destroy()
            # Il ripristino ha sostituito il JSON: aggiorno anche lo stato
            # in memoria prima che esci() salvi l'ultima pagina visitata.
            self.app.imp = impostazioni.carica()
            messagebox.showinfo("MyCinema", "Fatto. Ora MyCinema si chiude: riaprilo.")
            self.app.esci()
        for nome in voci:
            bottone(area, nome, lambda n=nome: scegli(n), primario=False, width=360, height=32).pack(pady=2)


    def _backup_ripristina_profilo(self):
        from tkinter import messagebox
        from core import backup, profili
        voci = backup.elenco()
        profili_disponibili = profili.elenco()
        if not voci:
            return messagebox.showinfo("MyCinema", "Non trovo backup nella cartella scelta.")
        if not profili_disponibili:
            return messagebox.showinfo("MyCinema", "Non trovo profili da ripristinare.")
        w = ctk.CTkToplevel(self.app)
        w.title("Ripristina un profilo")
        w.geometry("470x300")
        w.configure(fg_color=tema.BG)
        w.transient(self.app)
        etichetta(w, "Ripristina i dati di un solo profilo", TXT, 15, True).pack(
            anchor="w", padx=18, pady=(16, 8))
        etichetta(w, "Gli altri profili, il server Jellyfin e le impostazioni del PC non verranno modificati.",
                  DIM, 12, anchor="w", wraplength=420).pack(anchor="w", padx=18, pady=(0, 12))
        etichetta(w, "Backup", DIM, 12, True).pack(anchor="w", padx=18)
        scelta_backup = ctk.StringVar(value=voci[0])
        ctk.CTkOptionMenu(w, values=voci, variable=scelta_backup, width=420).pack(
            padx=18, pady=(4, 12), fill="x")
        etichetta(w, "Profilo", DIM, 12, True).pack(anchor="w", padx=18)
        etichette = {f"{p['nome']} ({p['id']})": p["id"] for p in profili_disponibili}
        attivo = profili.id_attivo()
        iniziale = next((k for k, v in etichette.items() if v == attivo), next(iter(etichette)))
        scelta_profilo = ctk.StringVar(value=iniziale)
        ctk.CTkOptionMenu(w, values=list(etichette), variable=scelta_profilo, width=420).pack(
            padx=18, pady=(4, 16), fill="x")

        def conferma():
            nome = scelta_backup.get()
            profilo_id = etichette.get(scelta_profilo.get())
            if not profilo_id:
                return
            if not messagebox.askyesno(
                "Conferma ripristino profilo",
                f"Ripristino il profilo {scelta_profilo.get()} dal backup {nome}?\n\n"
                "Verranno sostituiti solo i suoi dati personali e, se presente nel backup, il suo archivio "
                "credenziali. Gli altri profili resteranno invariati. MyCinema si chiuderà al termine."
            ):
                return
            if not self.app._ferma_lavori():
                return messagebox.showerror(
                    "MyCinema", "Non posso ripristinare in sicurezza: alcuni lavori o salvataggi sono ancora attivi. "
                    "Attendi e riprova."
                )
            try:
                esito = backup.ripristina_profilo(nome, profilo_id)
            except Exception as exc:
                messagebox.showerror("MyCinema", f"Ripristino non riuscito: {exc}")
                self.app.esci()
                return
            w.destroy()
            messaggio = "Ripristino completato. Gli altri profili non sono stati modificati."
            if esito.get("sicurezza"):
                messaggio += f"\nCopia di sicurezza del profilo precedente: {esito['sicurezza']}"
            messagebox.showinfo("MyCinema", messaggio + "\nMyCinema si chiude: riaprilo.")
            self.app.esci()

        bottone(w, "Ripristina profilo", conferma, width=180, height=34).pack(pady=(0, 14))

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
