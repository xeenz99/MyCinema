"""MyCinema: film, serie TV e anime.

La tua libreria con gli episodi mancanti e le uscite, i consigli, la raccolta dai download, lo streaming
sulla TV con Jellyfin e la copia sul telefono.
"""

import collections
import json
import logging
import os
import sys
import threading
import time
# Prima degli import dell'app, recupera un aggiornamento sorgente interrotto.
if __name__ == "__main__" and not getattr(sys, "frozen", False):
    from core.recupero_aggiornamento import recupera_sorgenti
    recupera_sorgenti(os.path.dirname(os.path.abspath(__file__)))

from tkinter import filedialog, messagebox

import customtkinter as ctk

from core import (aggiornamenti, android, archivio_db, catalogo, ciclo_vita, coordinatore, diagnostica,
                  impostazioni, migrazione, sfondo, sincronizza)
from core.versione import VERSIONE
from ui import tema
from ui.finestra import BarraTitolo, colora_cornice, integra
from ui.impostazioni import PaginaImpostazioni
from ui.pagine_media import (PaginaConsigliati, PaginaControllo, PaginaDaRecuperare, PaginaLibreria, PaginaRaccolta,
                             PaginaAttivita, PaginaStatistiche, PaginaStreaming, PaginaUscite, avvia_controllo_uscite,
                             avvia_guardiano_streaming, avvia_raccolta_automatica, chiudi_lavori_media)
from ui.sincronizza_ui import FinestraAnteprima, FinestraCartelleTel
from ui.tema import (ACC, BAD, BG, CARD, CARD2, DIM, LINE, LINE2, PRIM, PRIM_H, SIDEBAR, TXT, WARN, bottone, card,
                     font, intestazione, sezione)

APP = "MyCinema"
DATI = android.cartella_dati()
diagnostica.configura_log(os.path.join(DATI, "mycinema.log"))

# Prima di caricare profili e credenziali, annulla eventuali ripristini interrotti
# da arresto forzato o perdita di alimentazione.
try:
    from core import backup
    MYCINEMA_RECUPERATI = backup.recupera_ripristini_mycinema_interrotti(DATI)
    PROFILI_RECUPERATI = backup.recupera_ripristini_profili_interrotti(DATI)
except Exception as errore_recupero:
    logging.exception("recupero ripristino interrotto")
    messagebox.showerror(
        "Recupero dati necessario",
        "MyCinema ha trovato un ripristino interrotto e non è riuscito a completare "
        "il recupero automatico. I file temporanei sono stati conservati. "
        "Non eliminare le cartelle di backup o di recupero.\n\n"
        + str(errore_recupero)
    )
    raise SystemExit(1)


# La migrazione legacy parte solo dopo aver recuperato eventuali transazioni interrotte.
migrazione.da_devicedesk()


def svuota(w):
    for c in w.winfo_children():
        c.destroy()


def gb(byte):
    byte = byte or 0
    return f"{byte / 1024 ** 3:.1f} GB" if byte >= 1024 ** 3 else f"{byte / 1024 ** 2:.0f} MB"


# =========================================================================== al telefono
class PaginaSincronizza(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        imp = sincronizza.carica_impostazioni()
        self.pc = ctk.StringVar(value=imp.get("cartella_pc", ""))
        self.tel = ctk.StringVar(value=imp.get("cartella_tel", "/sdcard/Movies/MyCinema"))
        self.specchio = ctk.BooleanVar(value=imp.get("specchio", False))
        self.auto = ctk.BooleanVar(value=imp.get("auto", False))
        self.altrove = ctk.BooleanVar(value=imp.get("altrove", True))
        self.ordina = ctk.BooleanVar(value=imp.get("ordina", False))
        self.titoli = ctk.BooleanVar(value=imp.get("titoli", True))
        self.ordina_pc = ctk.BooleanVar(value=imp.get("ordina_pc", False))
        self.doppia = ctk.BooleanVar(value=imp.get("doppia", True))
        self.prossimi = ctk.BooleanVar(value=imp.get("prossimi", True))
        self.togli_visti = ctk.BooleanVar(value=imp.get("togli_visti", True))
        self.wifi = list(imp.get("wifi", []))
        self.stop = threading.Event()
        self.in_corso = False
        self.ultima_firma, self.ultimo_tel = None, None
        self.ultimo_giro = 0.0                 # quando è finita l'ultima sincronizzazione automatica
        self.firma_vista, self.firma_da = None, 0.0   # per capire se nella cartella stanno ancora arrivando file
        self._id_tel = {}                      # seriale -> id del telefono (cavo e Wi-Fi sono lo stesso telefono)
        self._ultimo_wifi = 0.0
        self.righe = collections.deque(maxlen=300)   # registro e avanzamento letti anche dalla nuova grafica
        self.avanz = None
        self.finito_testo = ""
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(4, weight=1)

        intestazione(self, "Al telefono", "Metti film e serie in una cartella del PC: arrivano sul telefono via "
                     "cavo o Wi-Fi, completi e senza doppioni.", "🔄").grid(row=0, column=0, rowspan=2, sticky="ew", pady=(0, 14))

        box = card(self, corner_radius=16)
        box.grid(row=2, column=0, sticky="ew")
        box.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(box, text="Cartella del PC", font=font(13), text_color=DIM).grid(row=0, column=0, sticky="w", padx=16, pady=8)
        ctk.CTkEntry(box, textvariable=self.pc, height=36, corner_radius=9, border_width=1, border_color=LINE, fg_color=CARD2, text_color=TXT
                     ).grid(row=0, column=1, sticky="ew", pady=8)
        bottone(box, "Scegli…", lambda: self.pc.set(filedialog.askdirectory() or self.pc.get()),
                primario=False, width=90).grid(row=0, column=2, padx=16)
        ctk.CTkLabel(box, text="Cartella del telefono", font=font(13), text_color=DIM).grid(row=1, column=0, sticky="w", padx=16, pady=8)
        ctk.CTkComboBox(box, variable=self.tel, height=36, corner_radius=9, border_width=1, border_color=LINE, fg_color=CARD2, text_color=TXT,
                        button_color=LINE, values=["/sdcard/Movies/MyCinema"] + sincronizza.CARTELLE_TELEFONO
                        ).grid(row=1, column=1, sticky="ew", pady=8)
        bottone(box, "Sfoglia…", self.sfoglia_telefono, primario=False, width=90).grid(row=1, column=2, padx=16)
        opz = ctk.CTkFrame(box, fg_color="transparent")
        opz.grid(row=2, column=0, columnspan=3, sticky="w", padx=16, pady=(4, 14))
        ctk.CTkCheckBox(opz, text="Sincronizza da solo, ma solo quando nella cartella ci sono file nuovi (appena finiscono di arrivare)", variable=self.auto,
                        fg_color=PRIM, hover_color=PRIM_H, checkmark_color="#ffffff", border_color=LINE2, text_color=TXT, font=font(12),
                        command=self.salva).pack(anchor="w", pady=2)
        ctk.CTkCheckBox(opz, text="Non copiare i file già presenti altrove sul telefono (stesso nome e dimensione)",
                        variable=self.altrove, fg_color=PRIM, hover_color=PRIM_H, checkmark_color="#ffffff",
                        border_color=LINE2, text_color=TXT, font=font(12), command=self.salva).pack(anchor="w", pady=2)
        ctk.CTkCheckBox(opz, text="Sul telefono solo i prossimi 3 episodi da vedere di ogni serie e i film non visti "
                                  "(arrivano da soli i successivi man mano che guardi)",
                        variable=self.prossimi, fg_color=PRIM, hover_color=PRIM_H, checkmark_color="#ffffff",
                        border_color=LINE2, text_color=TXT, font=font(12), command=self.salva).pack(anchor="w", pady=2)
        ctk.CTkCheckBox(opz, text="Togli dal telefono quello che hai già visto: un episodio quando hai visto anche "
                                  "quello dopo, un film appena visto (solo i file copiati da MyCinema)",
                        variable=self.togli_visti, fg_color=PRIM, hover_color=PRIM_H, checkmark_color="#ffffff",
                        border_color=LINE2, text_color=TXT, font=font(12), command=self.salva).pack(anchor="w", pady=2)
        self.chiedi_visto = ctk.BooleanVar(value=impostazioni.carica().get("tel_chiedi_visto", True))
        ctk.CTkCheckBox(opz, text="Per ogni video copiato, notifica sul telefono con «✓ L'ho visto» (per quando guardi "
                                  "con VLC o il lettore del telefono; servono le notifiche ntfy in Impostazioni)",
                        variable=self.chiedi_visto, fg_color=PRIM, hover_color=PRIM_H, checkmark_color="#ffffff",
                        border_color=LINE2, text_color=TXT, font=font(12),
                        command=lambda: impostazioni.imposta("tel_chiedi_visto", self.chiedi_visto.get())
                        ).pack(anchor="w", pady=2)
        ctk.CTkCheckBox(opz, text="Togli dal telefono i file che cancelli dal PC (solo quelli copiati da MyCinema)",
                        variable=self.specchio, fg_color=WARN, hover_color=WARN, checkmark_color="#ffffff",
                        border_color=LINE2, text_color=TXT, font=font(12), command=self.salva).pack(anchor="w", pady=2)
        ctk.CTkCheckBox(opz, text="Più veloce: se il telefono è collegato sia col cavo sia in Wi-Fi, usa tutti e due insieme",
                        variable=self.doppia, fg_color=PRIM, hover_color=PRIM_H, checkmark_color="#ffffff",
                        border_color=LINE2, text_color=TXT, font=font(12), command=self.salva).pack(anchor="w", pady=2)
        riga_s = ctk.CTkFrame(opz, fg_color="transparent")
        riga_s.pack(anchor="w", pady=(8, 2))
        ctk.CTkCheckBox(riga_s, text="Serie TV e film: rinomina e ordina per serie e stagione (Serie TV › Nome › Stagione 01)",
                        variable=self.ordina, fg_color=PRIM, hover_color=PRIM_H, checkmark_color="#ffffff",
                        border_color=LINE2, text_color=TXT, font=font(12, True), command=self.salva).pack(side="left")
        bottone(riga_s, "Anteprima nomi", self.anteprima, primario=False, width=130, height=28).pack(side="left", padx=10)
        ctk.CTkCheckBox(opz, text="Metti il titolo dell'episodio nel nome, se c'è (es. «Dark - S01E03 - Passato e presente»)",
                        variable=self.titoli, fg_color=PRIM, hover_color=PRIM_H, checkmark_color="#ffffff",
                        border_color=LINE2, text_color=TXT, font=font(12), command=self.salva).pack(anchor="w", padx=(28, 0),
                                                                                                    pady=2)
        ctk.CTkCheckBox(opz, text="Sistema i nomi anche nella cartella del PC (si può annullare dall'anteprima)",
                        variable=self.ordina_pc, fg_color=PRIM, hover_color=PRIM_H, checkmark_color="#ffffff",
                        border_color=LINE2, text_color=TXT, font=font(12), command=self.salva).pack(anchor="w", padx=(28, 0),
                                                                                                    pady=2)

        wf = ctk.CTkFrame(box, fg_color=CARD2, corner_radius=12)
        wf.grid(row=3, column=0, columnspan=3, sticky="ew", padx=16, pady=(0, 14))
        ctk.CTkLabel(wf, text="📶  COLLEGAMENTO WI-FI", font=font(11, True), text_color=DIM).pack(side="left", padx=12, pady=10)
        self.l_wifi = ctk.CTkLabel(wf, text="non configurato" if not self.wifi else f"ultimo: {self.wifi[-1]}",
                                   font=font(12), text_color=DIM)
        self.l_wifi.pack(side="left", padx=6)
        bottone(wf, "Associa senza cavo (codice)", self.associa_dialogo, primario=False, width=210
                ).pack(side="right", padx=(4, 10), pady=8)
        bottone(wf, "Attiva Wi-Fi (con cavo collegato)", self.attiva_wifi, primario=False, width=240
                ).pack(side="right", padx=4, pady=8)

        az = ctk.CTkFrame(self, fg_color="transparent")
        az.grid(row=3, column=0, sticky="ew", pady=12)
        self.b_vai = bottone(az, "🔄  Sincronizza ora", self.avvia, width=180)
        self.b_vai.pack(side="left")
        bottone(az, "Controlla differenze", self.differenze, primario=False, width=170).pack(side="left", padx=8)
        self.b_stop = bottone(az, "■  Ferma", lambda: self.stop.set(), primario=False, width=100, state="disabled")
        self.b_stop.pack(side="left")

        stato = card(self, corner_radius=16)
        stato.grid(row=4, column=0, sticky="nsew")
        stato.grid_columnconfigure(0, weight=1)
        stato.grid_rowconfigure(3, weight=1)
        self.l_file = ctk.CTkLabel(stato, text="Pronto.", font=font(14, True), text_color=TXT, anchor="w")
        self.l_file.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 4))
        self.barra = ctk.CTkProgressBar(stato, height=12, progress_color=ACC, fg_color=CARD2)
        self.barra.grid(row=1, column=0, sticky="ew", padx=16)
        self.barra.set(0)
        self.l_dett = ctk.CTkLabel(stato, text="", font=font(12), text_color=DIM, anchor="w")
        self.l_dett.grid(row=2, column=0, sticky="ew", padx=16, pady=(4, 6))
        self.log = ctk.CTkTextbox(stato, fg_color=CARD2, corner_radius=10, font=("Consolas", 12), text_color=TXT)
        self.log.grid(row=3, column=0, sticky="nsew", padx=16, pady=(0, 16))

        self._programma_ui(3000, self._ciclo_auto)

    def _programma_ui(self, millisecondi, funzione):
        """Aggiorna la pagina solo se l'app e il widget sono ancora attivi."""
        return ciclo_vita.programma(self.app, self.app._chiusura, millisecondi, funzione,
                                    valido=lambda: self.winfo_exists())

    def chiudi(self):
        """Chiede alla sincronizzazione in corso di fermarsi in modo cooperativo."""
        self.stop.set()

    # ------------------------------------------------------------ utilità
    def salva(self):
        sincronizza.salva_impostazioni({"cartella_pc": self.pc.get(), "cartella_tel": self.tel.get(),
                                        "specchio": self.specchio.get(), "auto": self.auto.get(),
                                        "altrove": self.altrove.get(), "ordina": self.ordina.get(),
                                        "titoli": self.titoli.get(), "ordina_pc": self.ordina_pc.get(),
                                        "doppia": self.doppia.get(), "prossimi": self.prossimi.get(),
                                        "togli_visti": self.togli_visti.get(),
                                        "wifi": self.wifi[-5:]})

    def scrivi(self, msg):
        if self.app._chiusura.is_set():
            return
        self.righe.append(msg)
        self._programma_ui(0, lambda: (self.log.insert("end", msg + "\n"), self.log.see("end")))
        self.app.stato(msg)

    def _avviso(self, testo):
        """Messaggio: nel registro (lo vede anche la nuova grafica) e, se la finestra classica è aperta, a video."""
        self.scrivi(testo)
        self._programma_ui(0, lambda: messagebox.showinfo(APP, testo) if self.winfo_ismapped() else None)

    def _telefono(self, avvisa=True, stop=None):
        try:
            if stop is not None and stop.is_set():
                raise InterruptedError("Ricerca telefono interrotta.")
            if not android.percorso_adb():
                android.scarica_adb(self.scrivi, stop=stop)
            pronti = [x["seriale"] for x in android.dispositivi(stop=stop) if x["stato"] == "device"]
            if not pronti and (self.wifi or avvisa):
                if android.riconnetti(reversed(self.wifi), self.scrivi, stop=stop):
                    pronti = [x["seriale"] for x in android.dispositivi(stop=stop) if x["stato"] == "device"]
        except InterruptedError:
            return None
        except Exception:
            pronti = []
        if pronti:
            pronti.sort(key=android.e_wifi)  # prima il cavo (più veloce), poi il Wi-Fi
            return pronti[0]
        if avvisa:
            self._avviso("Nessun telefono trovato. Collegalo con il cavo (Debug USB attivo) oppure configura il Wi-Fi.")
        return None

    def _controlla(self):
        if not self.pc.get() or not os.path.isdir(self.pc.get()):
            messagebox.showwarning(APP, "Scegli una cartella del PC valida.")
            return False
        if not self.tel.get().startswith("/sdcard/"):
            messagebox.showwarning(APP, "La cartella del telefono deve iniziare con /sdcard/")
            return False
        self.salva()
        return True

    def _avanzamento(self, a):
        self.avanz = dict(a)

        def aggiorna():
            frazione = a["byte"] / a["tot_byte"] if a["tot_byte"] else 1
            self.barra.set(frazione)
            mancano = (a["tot_byte"] - a["byte"]) / a["velocita"] if a["velocita"] > 0 else 0
            self.l_file.configure(text=f"{a['file']}")
            self.l_dett.configure(text=("cavo + Wi-Fi  ·  " if a.get("strade", 1) > 1 else "") +
                                  f"file {a['n']} di {a['tot_file']}  ·  {gb(a['byte'])} di "
                                       f"{gb(a['tot_byte'])} ({frazione:.0%})  ·  "
                                       f"{a['velocita'] / 1024**2:.0f} MB/s  ·  mancano circa {int(mancano // 60)} min")
        self._programma_ui(0, aggiorna)

    # ------------------------------------------------------------ cartella del telefono e serie TV
    def sfoglia_telefono(self):
        def lavora():
            ser = self._telefono(stop=self.app._chiusura)
            if ser:
                self._programma_ui(0, lambda: FinestraCartelleTel(self, ser, self.tel.get(),
                                                          lambda p: (self.tel.set(p), self.salva())))
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="sfoglia-telefono")

    def anteprima(self):
        if not self.pc.get() or not os.path.isdir(self.pc.get()):
            return messagebox.showwarning(APP, "Scegli prima la cartella del PC.")
        self.app.stato("Preparo l'anteprima e controllo i nomi delle serie online…")
        FinestraAnteprima(self, self.pc.get(), self.titoli.get(), self.scrivi)

    # ------------------------------------------------------------ Wi-Fi
    def _ricorda_wifi(self, indirizzo):
        if indirizzo in self.wifi:
            self.wifi.remove(indirizzo)
        self.wifi.append(indirizzo)
        self.salva()
        self._programma_ui(0, lambda: self.l_wifi.configure(text=f"attivo: {indirizzo}", text_color=ACC))

    def attiva_wifi(self):
        def lavora():
            try:
                if not android.percorso_adb():
                    android.scarica_adb(self.scrivi, stop=self.app._chiusura)
                cavo = [x["seriale"] for x in android.dispositivi(stop=self.app._chiusura) if x["stato"] == "device" and not android.e_wifi(x["seriale"])]
                if not cavo:
                    return self._avviso("Collega prima il telefono con il cavo (Debug USB attivo).")
                ind = android.attiva_wifi_da_cavo(cavo[0], self.scrivi, stop=self.app._chiusura)
                self._ricorda_wifi(ind)
                self._avviso("Fatto! Ora puoi staccare il cavo: la sincronizzazione funziona via Wi-Fi finché non "
                             "riavvii il telefono. Per non dipendere dal cavo usa «Associa senza cavo».")
            except Exception as exc:
                logging.exception("wifi")
                self.scrivi(f"Wi-Fi non attivato: {exc}")
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="attiva-wifi")

    def associa_dialogo(self):
        w = ctk.CTkToplevel(self)
        w.title("Associa il telefono via Wi-Fi")
        w.geometry("520x470")
        w.configure(fg_color=CARD2)
        w.transient(self)
        w.after(100, w.grab_set)
        guida = ("Sul telefono (stessa rete Wi-Fi del PC):\n"
                 "1. Impostazioni › Opzioni sviluppatore › Debug wireless › attivalo\n"
                 "2. Tocca «Associa dispositivo con codice di accoppiamento»\n"
                 "3. Scrivi qui sotto l'indirizzo IP e porta e il codice che vedi\n"
                 "4. Poi, nella schermata Debug wireless, copia «Indirizzo IP e porta»")
        ctk.CTkLabel(w, text=guida, font=font(12), text_color=TXT, justify="left").pack(anchor="w", padx=20, pady=(18, 10))
        campi = {}
        for chiave, etichetta, esempio in (("pair", "Indirizzo per l'associazione", "192.168.1.23:41235"),
                                           ("codice", "Codice di 6 cifre", "123456"),
                                           ("connetti", "Indirizzo IP e porta (schermata Debug wireless)", "192.168.1.23:37011")):
            ctk.CTkLabel(w, text=etichetta, font=font(12), text_color=DIM).pack(anchor="w", padx=20, pady=(6, 0))
            e = ctk.CTkEntry(w, placeholder_text=esempio, height=36, fg_color=CARD, border_width=0)
            e.pack(fill="x", padx=20)
            campi[chiave] = e
        esito = ctk.CTkLabel(w, text="", font=font(12), text_color=DIM)
        esito.pack(pady=8)
        chiusura = threading.Event()
        w.bind("<Destroy>", lambda e: chiusura.set() if e.widget is w else None, add="+")
        stop = sincronizza._StopComposto(self.app._chiusura, chiusura)

        def vai():
            p, c, k = (campi[x].get().strip() for x in ("pair", "codice", "connetti"))
            if not (p and c and k):
                return esito.configure(text="Compila tutti e tre i campi.", text_color=WARN)
            esito.configure(text="Associo…", text_color=DIM)

            def lavora():
                try:
                    if not android.percorso_adb():
                        android.scarica_adb(self.scrivi, stop=stop)
                    android.associa(p, c, self.scrivi, stop=stop)
                    if not android.connetti(k, stop=stop):
                        raise android.ErroreAndroid("associato, ma la connessione non riesce: controlla «Indirizzo IP e porta»")
                    self._ricorda_wifi(k)
                    ciclo_vita.programma(w, stop, 0, lambda: (esito.configure(text="✓ Collegato via Wi-Fi!", text_color=ACC),
                                           w.after(1500, w.destroy)))
                except Exception as exc:
                    ciclo_vita.programma(w, stop, 0, lambda exc=exc: esito.configure(text=f"Errore: {exc}", text_color=BAD))
            ciclo_vita.avvia_thread(self.app, stop, lavora, nome="associa-telefono-wifi")
        bottone(w, "Associa e collega", vai, width=200).pack(pady=(0, 16))

    # ------------------------------------------------------------ azioni
    def differenze(self):
        if not self._controlla():
            return

        def lavora():
            ser = self._telefono(stop=self.app._chiusura)
            if not ser:
                return
            try:
                loc = sincronizza.elenco_locale(self.pc.get())
                if self.ordina.get():
                    loc = catalogo.applica_a_locali(loc, self.titoli.get(), self.pc.get())
                rem = sincronizza.elenco_remoto(ser, self.tel.get(), stop=self.app._chiusura)
                cop, tog, _ = sincronizza.piano(loc, rem, self.specchio.get(),
                                                sincronizza.copiati_prima(android.id_stabile(ser, stop=self.app._chiusura), self.tel.get()))
                self.scrivi(f"Sul PC: {len(loc)} file · sul telefono: {len(rem)} file")
                if self.altrove.get() and cop:
                    altrove = sincronizza.cerca_altrove(ser, [os.path.basename(r) for r in cop], self.tel.get(), stop=self.app._chiusura)
                    cop, presenti, diversi = sincronizza.filtra_gia_presenti(cop, loc, altrove)
                    for r, dove in presenti:
                        self.scrivi(f"  = già sul telefono: {r}  →  {dove}")
                    for r, dove in diversi:
                        self.scrivi(f"  ! stesso nome ma dimensione diversa (forse incompleto): {dove}")
                self.scrivi(f"Da copiare: {len(cop)} ({gb(sum(loc[r][0] for r in cop))})")
                for r in cop[:30]:
                    self.scrivi(f"  + {r}")
                if tog:
                    self.scrivi(f"Da togliere dal telefono: {len(tog)}")
                    for r in tog[:30]:
                        self.scrivi(f"  – {r}")
            except Exception as exc:
                logging.exception("differenze")
                self.scrivi(f"Errore: {exc}")
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="differenze-telefono")

    def avvia(self, automatico=False):
        if self.app._chiusura.is_set() or self.in_corso or (not automatico and not self._controlla()):
            return
        self.in_corso = True
        self.avanz = None
        self.finito_testo = ""
        self.stop.clear()
        self.b_vai.configure(state="disabled", text="Sincronizzo…")
        self.b_stop.configure(state="normal")
        self.barra.set(0)

        def lavora():
            try:
                from core import attivita
                with coordinatore.lavoro("Telefono: confronto e copio i file nuovi", self.app, self.stop) as lav:
                    ser = self._telefono(avvisa=not automatico, stop=self.stop)
                    if ser:
                        if automatico:
                            self.scrivi("Sincronizzazione automatica…")
                        def progresso(a):
                            attivita.dettaglio(lav, str(a["n"]), a["byte"] / max(1, a["tot_byte"]))
                            self._avanzamento(a)
                        esito_sync = sincronizza.sincronizza(ser, self.pc.get(), self.tel.get(), self.specchio.get(),
                                                self.scrivi, progresso, self.stop,
                                                controlla_altrove=self.altrove.get(), ordina=self.ordina.get(),
                                                titoli=self.titoli.get(), ordina_pc=self.ordina_pc.get(),
                                                seriali_extra=sincronizza.altre_strade(ser) if self.doppia.get()
                                                else None, prossimi=3 if self.prossimi.get() else None,
                                                togli_visti=self.togli_visti.get())
                        try:   # per ogni video copiato: notifica con «✓ L'ho visto» (per i lettori del telefono)
                            from core import visti_telefono
                            visti_telefono.chiedi((esito_sync or {}).get("copiati_info") or [], app=self.app, stop=self.stop)
                        except Exception:
                            logging.exception("chiedi visto")
                        mancano = (esito_sync or {}).get("non_ci_stanno") or []
                        if mancano:
                            self.app.notifica("Telefono pieno", f"{len(mancano)} file non ci stanno sul telefono: ho "
                                                                "copiato prima i prossimi da vedere.")
                        self.ultima_firma = self._firma_attuale()
                        try:
                            impostazioni.imposta("telefono_firma_copiata", {"cartella": self.pc.get(),
                                                                            "firma": self.ultima_firma})
                        except Exception:
                            pass
                        self.ultimo_tel = self._telefono_id(ser)
                        self.ultimo_giro = time.time()
                        self.finito_testo = "Sincronizzato ✓"
                        self._programma_ui(0, lambda: (self.barra.set(1), self.l_file.configure(text="Sincronizzato ✓")))
                        # niente notifica «Telefono sincronizzato»: appariva a ogni giro automatico ed era fastidiosa
                        # (richiesta dell'utente). Restano solo gli avvisi utili: telefono pieno e «✓ L'ho visto».
            except coordinatore.Occupato as exc:
                if not automatico:
                    self.scrivi(str(exc))
            except InterruptedError:
                if not self.stop.is_set():
                    logging.exception("sincronizzazione interrotta")
            except Exception as exc:
                logging.exception("sincronizza")
                self.scrivi(f"Errore: {exc}")
            finally:
                self.in_corso = False
                self._programma_ui(0, lambda: (self.b_vai.configure(state="normal", text="🔄  Sincronizza ora"),
                                       self.b_stop.configure(state="disabled")))
        # Use the app closure event for scheduling, so a quick Stop click still
        # lets the worker run its cleanup and clear in_corso.
        try:
            partito = ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora,
                                              nome="sincronizzazione-telefono")
        except Exception:
            self.in_corso = False
            self.b_vai.configure(state="normal", text="🔄  Sincronizza ora")
            self.b_stop.configure(state="disabled")
            raise
        if partito is None:
            self.in_corso = False
            self.b_vai.configure(state="normal", text="🔄  Sincronizza ora")
            self.b_stop.configure(state="disabled")

    # sincronizzazione automatica: non troppo spesso
    CONTROLLO_S = 60          # ogni quanto guardo se c'è il telefono e se ci sono novità
    FERMA_S = 10 * 60         # la cartella deve restare ferma 10 minuti (file finiti di arrivare)
    PAUSA_S = 30 * 60         # tra una copia automatica e l'altra almeno mezz'ora (i file arrivati insieme vanno insieme)

    def _firma_attuale(self):
        """Cambia se nella cartella del PC cambiano i file oppure (con «prossimi episodi» / «togli i visti») se hai
        visto qualcosa di nuovo: allora sul telefono vanno i successivi e via quelli visti."""
        firma = sincronizza.firma_cartella(self.pc.get())
        if self.prossimi.get() or self.togli_visti.get():
            import hashlib
            from core import visti
            d = visti.carica()
            chiave = json.dumps([sorted((k, sorted(v.get("episodi", {}))) for k, v in d["serie"].items()),
                                 sorted(d["film"])], ensure_ascii=False)
            firma += "|" + hashlib.md5(chiave.encode("utf-8")).hexdigest()
        return firma

    def _firma_copiata(self):
        """La cartella com'era all'ultima copia riuscita sul telefono (salvata: vale anche dopo un riavvio)."""
        if self.ultima_firma:
            return self.ultima_firma
        v = impostazioni.carica().get("telefono_firma_copiata") or {}
        if v.get("cartella") == self.pc.get():
            self.ultima_firma = v.get("firma")
        return self.ultima_firma

    def _telefono_id(self, ser):
        if ser not in self._id_tel:
            try:
                self._id_tel[ser] = android.id_stabile(ser) or ser
            except Exception:
                return ser
        return self._id_tel[ser]

    def _ciclo_auto(self):
        """Ogni minuto guardo SOLO la cartella del PC (niente comandi al telefono). Sincronizzo soltanto se dall'ultima
        copia sono stati aggiunti, tolti o cambiati dei file, e solo quando hanno finito di arrivare. Il telefono
        sempre collegato in Wi-Fi non viene più disturbato se non c'è niente di nuovo."""
        if self.app._chiusura.is_set():
            return
        def controlla():
            try:
                if self.app._chiusura.is_set():
                    return
                if not (self.auto.get() and self.pc.get() and os.path.isdir(self.pc.get())) or self.in_corso:
                    return
                ora = time.time()
                firma = self._firma_attuale()
                if firma != self.firma_vista:
                    self.firma_vista, self.firma_da = firma, ora
                if firma == self._firma_copiata():
                    return                                    # niente di nuovo dall'ultima copia: non tocco il telefono
                if ora - self.firma_da < self.FERMA_S:
                    return                                    # stanno ancora arrivando file: aspetto
                if ora - self.ultimo_giro < self.PAUSA_S or coordinatore.occupato(self.app, ignora="Telefono"):
                    return                                    # copia fatta da poco, o c'è altro in corso / stai guardando
                if not android.percorso_adb():
                    return
                pronti = [x["seriale"] for x in android.dispositivi(stop=self.app._chiusura)
                          if x["stato"] == "device"]
                if self.app._chiusura.is_set():
                    return
                # in Wi-Fi provo a ricollegarmi al massimo ogni 10 minuti (ogni tentativo aspetta la rete)
                if not pronti and self.wifi and ora - self._ultimo_wifi >= 600:
                    self._ultimo_wifi = ora
                    if android.riconnetti(reversed(self.wifi), stop=self.app._chiusura):
                        if self.app._chiusura.is_set():
                            return
                        pronti = [x["seriale"] for x in android.dispositivi(stop=self.app._chiusura)
                                  if x["stato"] == "device"]
                if pronti and not self.app._chiusura.is_set():
                    self._programma_ui(0, lambda: self.avvia(automatico=True))
            except Exception:
                logging.exception("ciclo auto")
            finally:
                if not self.app._chiusura.is_set():
                    self._programma_ui(self.CONTROLLO_S * 1000, self._ciclo_auto)
        if not self.app._chiusura.is_set():
            ciclo_vita.avvia_thread(self.app, self.app._chiusura, controlla, nome="controllo-auto-telefono")


# =========================================================================== pagina questo PC


# =========================================================================== barra laterale
NAVIGAZIONE = [
    ("Libreria", [("libreria", "📚", "Libreria"), ("da_recuperare", "📝", "Da recuperare"),
                  ("statistiche", "📊", "Statistiche")]),
    ("Scopri", [("uscite", "📅", "Uscite"), ("consigliati", "✨", "Consigliati")]),
    ("File", [("raccolta", "📥", "Raccolta"), ("controllo", "🩺", "Controllo file")]),
    ("Guarda", [("streaming", "📺", "TV e streaming"), ("sincronizza", "📲", "Al telefono")]),
    ("Sistema", [("attivita", "⚙", "Cosa sta facendo")]),
]
PAGINE = {"libreria": PaginaLibreria, "uscite": PaginaUscite, "consigliati": PaginaConsigliati,
          "da_recuperare": PaginaDaRecuperare, "raccolta": PaginaRaccolta, "streaming": PaginaStreaming,
          "sincronizza": PaginaSincronizza, "impostazioni": PaginaImpostazioni, "controllo": PaginaControllo,
          "statistiche": PaginaStatistiche, "attivita": PaginaAttivita}


class Pagine(dict):
    """Le pagine si creano solo la prima volta che servono: l'avvio è più veloce e consuma meno."""

    def __init__(self, app, contenitore):
        super().__init__()
        self.app, self.contenitore = app, contenitore

    def __missing__(self, chiave):
        pagina = PAGINE[chiave](self.contenitore, self.app)
        self[chiave] = pagina
        return pagina


def _finestre_libere():
    """Con la nuova grafica la finestra classica resta nascosta: le finestrelle (aggiornamento, pulizia…) non
    devono dipendere da lei, altrimenti resterebbero nascoste anche loro."""
    originale = ctk.CTkToplevel.transient

    def transient(self, master=None):
        try:
            if master is not None and master.winfo_toplevel().state() == "withdrawn":
                self.after(80, lambda: (self.lift(), self.attributes("-topmost", True),
                                        self.after(400, lambda: self.attributes("-topmost", False)),
                                        self.focus_force()))
                return None
        except Exception:
            pass
        return originale(self, master)
    ctk.CTkToplevel.transient = transient


_finestre_libere()


def _togli_migliora(stop=None):
    """Rimuove i soli residui della vecchia funzione, senza iniziare o proseguire durante la chiusura."""
    import shutil as _sh
    from core import android as _an
    if stop is not None and stop.is_set():
        return
    base = _an.cartella_dati()
    for nome in ("realesrgan", "migliora_lavoro", "migliora_anteprima"):
        if stop is not None and stop.is_set():
            return
        _sh.rmtree(os.path.join(base, nome), ignore_errors=True)
    if stop is not None and stop.is_set():
        return
    try:
        os.remove(os.path.join(base, "migliora.json"))
    except OSError:
        pass
    if stop is not None and stop.is_set():
        return
    try:
        from core import tmdb
        tmdb.elimina_vecchi(stop)
    except Exception:
        logging.exception("pulizia dati TMDB")


class App(ctk.CTk):
    def __init__(self):
        self._chiusura = threading.Event()
        self._sentinella_stop = threading.Event()
        self.imp = impostazioni.carica()
        tema.imposta_tema(self.imp.get("tema", "Scuro"))
        super().__init__(fg_color=BG)
        self.title(APP)
        self.geometry("1320x840")
        self.minsize(1100, 700)
        self.icona = None
        self._avvisati = set()
        icona = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mycinema.ico")
        self.percorso_icona = icona if os.path.exists(icona) else None
        if self.percorso_icona:
            try:
                self.iconbitmap(icona)
            except Exception:
                pass
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # ---- barra laterale
        self.sb = sb = ctk.CTkFrame(self, width=236, fg_color=SIDEBAR, corner_radius=0)
        sb.grid(row=0, column=0, rowspan=3, sticky="nsw")
        sb.grid_propagate(False)
        ctk.CTkFrame(self, width=1, fg_color=LINE, corner_radius=0).grid(row=0, column=0, rowspan=3, sticky="nse")
        self.logo = logo = ctk.CTkFrame(sb, fg_color="transparent", height=70)
        logo.pack(fill="x", padx=18, pady=(18, 10))
        self.logo_quadrato = ctk.CTkLabel(logo, text="🎬", width=36, height=36, corner_radius=10, fg_color=PRIM,
                                          text_color="#ffffff", font=font(18, True))
        self.logo_quadrato.pack(side="left")
        self.logo_testo = tt = ctk.CTkFrame(logo, fg_color="transparent")
        tt.pack(side="left", padx=10)
        self.logo_nome = ctk.CTkLabel(tt, text=APP, font=tema.font_titolo(17), text_color=TXT, anchor="w")
        self.logo_nome.pack(anchor="w")
        self.logo_motto = ctk.CTkLabel(tt, text="Film, serie e anime", font=font(11), text_color=DIM, anchor="w")
        self.logo_motto.pack(anchor="w")
        self.voci, self.voci_testo, self.sezioni = {}, {}, []
        self.nav = ctk.CTkFrame(sb, fg_color="transparent")
        self.nav.pack(fill="x")
        for sez, voci in NAVIGAZIONE:
            if sez:
                l_sez = ctk.CTkLabel(self.nav, text=sez.upper(), font=font(10, True), text_color=DIM, anchor="w")
                l_sez.pack(fill="x", padx=24, pady=(10 if self.sezioni else 2, 2))
                self.sezioni.append((l_sez, sez.upper()))
            for chiave, icona_voce, testo in voci:
                self._voce(self.nav, chiave, icona_voce, testo)
        self.accento = PRIM
        basso = ctk.CTkFrame(sb, fg_color="transparent")
        basso.pack(side="bottom", fill="x", padx=12, pady=12)
        self.b_agg = ctk.CTkButton(basso, text=f"Versione {VERSIONE}  ·  ⟳ Aggiornamenti", height=28, corner_radius=8,
                                   fg_color="transparent", hover_color=CARD2, text_color=DIM, font=font(11),
                                   command=lambda: self.controlla_aggiornamenti(manuale=True))
        self.b_agg.pack(side="bottom", fill="x")
        riga = ctk.CTkFrame(basso, fg_color="transparent")
        riga.pack(side="bottom", fill="x", pady=(0, 4))
        self._voce(riga, "impostazioni", "⚙", "Impostazioni", side="left")
        # riduce la barra alle sole icone per lasciare più spazio alle pagine
        self.b_barra = ctk.CTkButton(basso, text="", height=30, corner_radius=8, fg_color="transparent",
                                     hover_color=CARD2, text_color=DIM, font=font(12), anchor="w",
                                     command=lambda: self.imposta_barra(not self.barra_compatta))
        self.b_barra.pack(side="bottom", fill="x", pady=(0, 2))
        from ui.finestra import _font_icone
        fi = _font_icone()
        # icone di Windows: E706 = sole, E708 = luna (se il carattere manca uso del testo)
        self._icone_tema = ("\uE706", "\uE708") if fi else ("Chiaro", "Scuro")
        self.b_tema = ctk.CTkButton(riga, text=self._icone_tema[0 if tema.scuro() else 1], width=40, height=38,
                                    corner_radius=9, fg_color="transparent", hover_color=CARD2, text_color=TXT,
                                    font=ctk.CTkFont(family=fi, size=15) if fi else font(11),
                                    command=self.cambia_tema)
        self.b_tema.pack(side="right")
        self.barra_compatta = False
        if self.imp.get("barra_compatta"):
            self.imposta_barra(True, salva=False)
        else:
            self.b_barra.configure(text="«   Riduci la barra")

        # ---- barra del titolo, contenuto, barra di stato
        self.barra_titolo = None
        self.cornice = integra(self, self.chiudi_finestra, classica=self.imp.get("barra_classica"))
        if self.cornice:
            self.barra_titolo = BarraTitolo(self, self, self.cornice, self.chiudi_finestra)
            self.barra_titolo.grid(row=0, column=1, sticky="ew")
            for w in (logo, self.logo_nome, self.logo_motto, tt):
                self.barra_titolo.zona_trascinamento(w)
        else:
            ctk.CTkFrame(self, height=8, fg_color="transparent").grid(row=0, column=1)
        stato = ctk.CTkFrame(self, fg_color="transparent", height=30)
        stato.grid(row=2, column=1, sticky="ew", padx=20, pady=(0, 6))
        ctk.CTkFrame(stato, width=7, height=7, corner_radius=4, fg_color=ACC).pack(side="left", padx=(0, 8))
        self.barra = ctk.CTkLabel(stato, text="Pronto.", anchor="w", font=font(12), text_color=DIM)
        self.barra.pack(side="left", fill="x", expand=True)
        corpo = ctk.CTkFrame(self, fg_color="transparent")
        corpo.grid(row=1, column=1, sticky="nsew", padx=20, pady=(4 if self.cornice else 14, 4))
        corpo.grid_columnconfigure(0, weight=1)
        corpo.grid_rowconfigure(0, weight=1)
        self.pagine = Pagine(self, corpo)
        self.attuale = None
        if os.environ.get("MYCINEMA_FOTO"):   # la grafica classica serve solo alle prove automatiche
            # La prova rapida parte da una schermata neutra: non deve ereditare
            # l'ultima pagina dell'utente né avviare diagnostiche di rete inattese.
            iniziale = "libreria" if os.environ.get("MYCINEMA_FOTO_RAPIDO") else self.imp.get("ultima_pagina")
            self.vai(iniziale if iniziale in PAGINE else "libreria")

        # ---- sottofondo
        self.protocol("WM_DELETE_WINDOW", self.chiudi_finestra)
        self.icona = sfondo.Icona(self.percorso_icona, lambda fn: self.after(0, fn), self.mostra,
                                  self._sincronizza_ora, self.esci)
        sfondo.istanza_unica(lambda: self.after(0, self.mostra),
                             chiudi_installer=lambda: self.after(0, self._chiudi_per_installer))
        # mentre guardi qualcosa la copia sul telefono continua piano (a meno che tu non abbia scelto la pausa)
        sincronizza.limite_velocita = lambda: coordinatore.limite_telefono(self)
        # nuova grafica: un piccolo server interno (solo su questo PC) e la finestra a parte
        try:
            from core import ui_web
            self.ui = ui_web.Server(self).avvia()
        except Exception:
            logging.exception("nuova grafica")
            self.ui = None
        # avvio scaglionato: con Windows (in sottofondo) i lavori partono a distanza di qualche minuto l'uno
        # dall'altro, così non rallentano l'accensione del PC; aprendolo a mano partono prima
        in_sfondo = sfondo.avviato_in_sfondo()
        t = (lambda sec_sfondo, sec_mano: (sec_sfondo if in_sfondo else sec_mano) * 1000)
        if sincronizza.carica_impostazioni().get("auto"):
            self.after(t(180, 2), lambda: self.pagine["sincronizza"])  # la sincronizzazione automatica parte da lì
        if in_sfondo and self.icona.attiva:
            self.withdraw()
        elif self.nuova_grafica():
            self.withdraw()   # la grafica classica resta nascosta: si apre la nuova
            self.after(200, lambda: self.ui.apri_finestra() or self.mostra_vecchia())
        self.after(t(8 * 60, 5), self._controllo_aggiornamenti_periodico)
        self.after(t(2 * 60, 20), self._avviso_aggiornato)
        # anteprime e scansione di Jellyfin impostate come vuole MyCinema (ogni 2 e 6 ore, in pausa mentre guardi)
        def _anteprime():
            try:
                if self._chiusura.is_set():
                    return
                from core import impostazioni as _imp, streaming as _st
                if _st.token_disponibile() and _st.in_esecuzione():
                    _st.sistema_anteprime_vecchie(lambda *_: None, stop=self._chiusura)
            except Exception:
                pass
            try:   # titoli di coda: pulsante «prossimo episodio» invece di saltarli da soli
                if self._chiusura.is_set():
                    return
                from core import streaming as _st2
                if _st2.salta_sigla_attivo():
                    _st2.titoli_di_coda_con_pulsante(logging.info, stop=self._chiusura)
                    _st2.migliora_precisione_sigle(logging.info, stop=self._chiusura)
            except Exception:
                logging.exception("titoli di coda")
            try:   # scansione completa di Jellyfin ogni 6 ore (in pausa mentre guardi)
                if self._chiusura.is_set():
                    return
                from core import impostazioni as _imp, pc_leggero as _pl
                if _imp.carica().get("pc_leggero", True) and _pl.da_sistemare():
                    _pl.sistema(logging.info, stop=self._chiusura)
            except Exception:
                logging.exception("pc leggero")
        self.after(t(10 * 60, 20), lambda: ciclo_vita.avvia_thread(self, self._chiusura, _anteprime, nome="manutenzione-jellyfin"))
        self.after(t(12 * 60, 60), self._correggi_sigle)
        try:   # dopo un aggiornamento l'avvio con Windows deve passare dall'avviatore, non da una versione vecchia
            sfondo.ripara_avvio()
        except Exception:
            logging.exception("riallineamento avvio con Windows")
        if not self.imp.get("avvio_impostato"):
            # MyCinema lavora in sottofondo (raccolta, PC sveglio mentre guardi): di base parte con Windows
            try:
                sfondo.imposta_avvio(True)
            except Exception:
                logging.exception("avvio con Windows")
            impostazioni.imposta("avvio_impostato", True)
        self._avvia_sentinella()
        avvia_controllo_uscite(self, primo=t(6 * 60, 120))
        avvia_guardiano_streaming(self, primo=t(60, 30))
        from core import raccolta, notifiche_tel, profili
        profilo_notifiche = profili.id_attivo()

        def invia_pc(titolo, testo):
            with profili.mantieni_attivo(profilo_notifiche) as attivo:
                if not attivo or self._chiusura.is_set():
                    return False
                from core import notifiche_recenti
                notifiche_recenti.annota(titolo, testo, pagina="home")   # anche con le notifiche di Windows spente
                if not impostazioni.carica().get("notifiche", True):
                    return True  # disabled channel is not a failed delivery
                return bool(self.icona and self.icona.attiva and self.icona.notifica(titolo, testo))

        def invia_telefono(titolo, testo):
            return notifiche_tel.invia_raccolta(titolo, testo, profilo_notifiche, self._chiusura)

        self._notifiche_serie = raccolta.PianificatoreNotificheSerie(
            self, {"pc": invia_pc, "telefono": invia_telefono},
            attesa=lambda: impostazioni.carica().get("raccolta_notifiche_attesa_s", 600),
            percorso=raccolta._file_stato())
        self._notifiche_serie.aggiorna()
        avvia_raccolta_automatica(self, primo_s=t(4 * 60, 90) // 1000)
        self.after(t(60, 10), lambda: ciclo_vita.avvia_thread(self, self._chiusura, _togli_migliora,
                                args=(self._chiusura,), nome="pulizia-residui"))
        self.after(t(15 * 60, 5 * 60), self._backup_del_giorno)
        self.after(t(20 * 60, 8 * 60), self._trame_tv)

    def _correggi_sigle(self, ogni_ms=3 * 3600 * 1000):
        if self._chiusura.is_set():
            return
        """Ogni 3 ore (dopo le analisi di Intro Skipper): sigle riconosciute nel posto sbagliato, anche negli
        episodi appena arrivati. Mai mentre guardi qualcosa."""
        def lavora():
            try:
                if self._chiusura.is_set():
                    return
                from core import attivita, streaming as _st
                if not _st.token_disponibile():
                    return
                with coordinatore.lavoro("Jellyfin: controllo dove sono le sigle", self, self._chiusura) as lav:
                    n = _st.correggi_sigle(logging.info, stop=self._chiusura,
                                          avanzamento=lambda testo: attivita.dettaglio(lav, testo))
                if self._chiusura.is_set():
                    return
                if n:
                    logging.info("sigle corrette: %s episodi", n)
            except (coordinatore.Occupato, InterruptedError):
                return
            except Exception:
                logging.exception("correggi sigle")
        ciclo_vita.avvia_thread(self, self._chiusura, lavora, nome="controllo-sigle")
        if not self._chiusura.is_set():
            self.after(ogni_ms, self._correggi_sigle)

    def _trame_tv(self, ripeti=True):
        """Trame corte in Jellyfin (se scelte nelle Impostazioni), anche per gli episodi appena arrivati."""
        if self._chiusura.is_set():
            return

        def lavora():
            from core import trame_tv
            aspetta = lambda: bool(self.guardando or self.gioco)   # noqa: E731
            prossimo = 3 * 3600 * 1000
            try:
                if aspetta():
                    prossimo = 20 * 60 * 1000
                else:
                    n = trame_tv.sistema(self._chiusura, aspetta)
                    if n:
                        logging.info("trame per la TV: %s episodi aggiornati in Jellyfin", n)
            except Exception:
                logging.exception("trame per la TV")
            if ripeti and not self._chiusura.is_set():
                ciclo_vita.programma(self, self._chiusura, prossimo, self._trame_tv)
        ciclo_vita.avvia_thread(self, self._chiusura, lavora, nome="trame-tv")

    def _backup_del_giorno(self):
        """Una volta al giorno, in sottofondo: backup di MyCinema e Jellyfin (pochi MB)."""
        if self._chiusura.is_set():
            return
        from core import backup
        ritardo = 3 * 3600 * 1000   # ricontrollo ogni 3 ore (se il PC resta acceso)
        try:
            da_fare = backup.da_fare()
        except Exception:
            da_fare = False
        def lavora():
            prossimo = ritardo
            try:
                from core import attivita
                with coordinatore.lavoro("Backup di MyCinema e Jellyfin", self, self._chiusura) as i:
                    # Recheck after admission: a manual backup may have just finished.
                    if backup.da_fare():
                        backup.fai(logging.info, stop=self._chiusura, scadenza=backup.SCADENZA_AUTO,
                                   avanzamento=lambda f, testo: attivita.dettaglio(i, testo, f))
            except coordinatore.Occupato as exc:
                logging.info("backup rimandato di 20 minuti (%s)", exc)
                prossimo = 20 * 60 * 1000
            except InterruptedError:
                return
            except Exception:
                logging.exception("backup automatico")
            finally:
                if not self._chiusura.is_set():
                    ciclo_vita.programma(self, self._chiusura, prossimo, self._backup_del_giorno)
        if da_fare:
            ciclo_vita.avvia_thread(self, self._chiusura, lavora, nome="backup-giornaliero")
        else:
            self.after(ritardo, self._backup_del_giorno)

    # ---------------------------------------------------------------- se la finestra si blocca
    def _avvia_sentinella(self):
        """Se la finestra smette di rispondere per più di 20 secondi, scrivo nel registro cosa stava facendo ogni
        parte del programma (così si capisce dove si è bloccata)."""
        import sys as _sys
        import traceback as _tb
        self._battito = time.time()

        def battito():
            if self._sentinella_stop.is_set():
                return
            self._battito = time.time()
            self.after(2000, battito)
        battito()

        def sorveglia():
            ultimo_giro, scritto = time.time(), False
            while not self._sentinella_stop.wait(5):
                if self._chiusura.is_set():
                    return
                ora = time.time()
                if ora - ultimo_giro > 15:          # il PC dormiva: non è un blocco
                    self._battito = ora
                ultimo_giro = ora
                fermo = ora - self._battito
                if fermo > 20 and not scritto:
                    scritto = True
                    righe = [f"FINESTRA BLOCCATA da {fermo:.0f} s: ecco cosa stava facendo il programma"]
                    nomi = {th.ident: th.name for th in threading.enumerate()}
                    for ident, frame in _sys._current_frames().items():
                        righe.append(f"--- {nomi.get(ident, ident)}")
                        righe.append("".join(_tb.format_stack(frame)[-12:]))
                    logging.error("\n".join(righe))
                    for h in logging.getLogger().handlers:
                        try:
                            h.flush()
                        except Exception:
                            pass
                    causa = self._causa_blocco()
                    self._blocco_da = ora - fermo
                    try:   # avviso sul telefono, con la causa già scritta
                        from core import notifiche_tel
                        notifiche_tel.invia("MyCinema bloccato", f"Non risponde da {fermo:.0f} s. Causa: {causa}", stop=self._chiusura, app=self)
                    except Exception:
                        pass
                elif fermo < 5 and scritto:
                    durata = ora - getattr(self, "_blocco_da", ora)
                    logging.warning("la finestra ha ripreso a rispondere dopo %.0f s", durata)
                    try:
                        from core import notifiche_tel
                        notifiche_tel.invia("MyCinema ha ripreso", f"Bloccato per {durata:.0f} s, ora risponde.", stop=self._chiusura, app=self)
                    except Exception:
                        pass
                    scritto = False
        ciclo_vita.avvia_thread(self, self._chiusura, sorveglia, nome="sentinella")

    @staticmethod
    def _causa_blocco():
        """In parole semplici: dove è fermo il thread principale (l'ultima riga del programma, non di Python)."""
        import sys as _sys
        import traceback as _tb
        frame = _sys._current_frames().get(threading.main_thread().ident)
        if frame is None:
            return "sconosciuta"
        pila = _tb.extract_stack(frame)
        mie = [f for f in pila if ("mycinema" in f.filename.lower() or "core" in f.filename.lower()
                                   or os.sep + "ui" + os.sep in f.filename) and "site-packages" not in f.filename]
        f = (mie or pila)[-1]
        dove = f"{os.path.basename(f.filename)}:{f.lineno} in {f.name}()"
        ultima = pila[-1]
        sotto = "" if ultima is f else f" (aspetta {os.path.basename(ultima.filename)} › {ultima.name})"
        return dove + sotto

    # ---------------------------------------------------------------- barra laterale
    def _voce(self, master, chiave, icona, testo, side=None):
        b = ctk.CTkButton(master, text=f"{icona}   {testo}", anchor="w", height=38, corner_radius=9,
                          fg_color="transparent", hover_color=CARD2, text_color=TXT, font=font(13),
                          command=lambda: self.vai(chiave))
        if side:
            b.pack(side=side, fill="x", expand=True)
        else:
            b.pack(fill="x", padx=12, pady=1)
        self.voci[chiave] = b
        self.voci_testo[chiave] = (icona, testo)
        tema.suggerimento(b, lambda: testo if self.barra_compatta else None)

    def imposta_barra(self, compatta, salva=True):
        """Barra laterale completa (icona + nome) o ridotta alle sole icone."""
        self.barra_compatta = compatta
        self.sb.configure(width=68 if compatta else 236)
        for k, b in self.voci.items():
            icona, testo = self.voci_testo[k]
            b.configure(text=icona if compatta else f"{icona}   {testo}", anchor="center" if compatta else "w")
        for l_sez, testo in self.sezioni:
            l_sez.configure(text="" if compatta else testo, height=6 if compatta else 28)
            l_sez.pack_configure(pady=(6, 2) if compatta else (12, 2))
        if compatta:
            self.logo_testo.pack_forget()
            self.logo.pack_configure(padx=16)
            self.voci["impostazioni"].pack_configure(side="top")
            self.b_tema.pack_configure(side="top", pady=(2, 0))
            self.b_agg.configure(text="⟳")
            self.b_barra.configure(text="»", anchor="center")
        else:
            self.logo.pack_configure(padx=18)
            self.logo_testo.pack(side="left", padx=10)
            self.voci["impostazioni"].pack_configure(side="left")
            self.b_tema.pack_configure(side="right", pady=0)
            self.b_agg.configure(text=f"Versione {VERSIONE}  ·  ⟳ Aggiornamenti")
            self.b_barra.configure(text="«   Riduci la barra", anchor="w")
        if salva:
            impostazioni.imposta("barra_compatta", compatta)

    def vai(self, chiave, scheda=None):
        pagina = self.pagine[chiave]
        if chiave != "impostazioni":
            self.imp["ultima_pagina"] = chiave
        if self.attuale is not pagina:
            for p in self.pagine.values():
                if p is not pagina:
                    p.grid_forget()
            pagina.grid(row=0, column=0, sticky="nsew")
            self.attuale = pagina
        acc = getattr(self, "accento", PRIM)
        for k, b in self.voci.items():
            attiva = k == chiave
            b.configure(fg_color=tema.tinta(acc, .14, SIDEBAR) if attiva else "transparent",
                        text_color=acc if attiva else TXT, font=font(13, attiva))
        if scheda and hasattr(pagina, "mostra_scheda"):
            pagina.mostra_scheda(scheda)

    def stato(self, testo):
        self.after(0, lambda: self.barra.configure(text=testo))

    # ---------------------------------------------------------------- tema
    def cambia_tema(self):
        nuovo = "Chiaro" if tema.scuro() else "Scuro"
        impostazioni.imposta("tema", nuovo)
        self.applica_tema(nuovo)

    def applica_tema(self, modo):
        tema.imposta_tema(modo)
        self.b_tema.configure(text=self._icone_tema[0 if tema.scuro() else 1])
        if "impostazioni" in self.pagine:
            self.pagine["impostazioni"].tema.set(modo)
        colora_cornice(self, barra_classica=self.cornice is None)
        attuale = next((k for k, p in self.pagine.items() if p is self.attuale), "libreria")
        self.vai(attuale)

    # ---------------------------------------------------------------- sottofondo e notifiche
    def notifica(self, titolo, testo, *, click=None):
        self.stato(f"{titolo}: {testo}")
        from core import notifiche_recenti, notifiche_tel
        notifiche_recenti.annota(titolo, testo)
        notifiche_tel.invia(titolo, testo, stop=self._chiusura, app=self, **({"click": click} if click else {}))   # anche sul telefono, se attive
        if impostazioni.carica().get("notifiche", True) and self.icona and self.icona.attiva:
            self.icona.notifica(titolo, testo)

    def nuova_grafica(self):
        """La grafica è solo quella nuova: la classica resta nascosta, come riserva se la nuova non parte."""
        return getattr(self, "ui", None) is not None and not os.environ.get("MYCINEMA_FOTO")

    def mostra(self):
        """Apre MyCinema: la nuova grafica (finestra a parte) oppure quella classica."""
        if self.nuova_grafica() and self.ui.apri_finestra():
            return
        self.mostra_vecchia()

    def mostra_vecchia(self, pagina=None):
        self.deiconify()
        self.lift()
        self.focus_force()
        if self.cornice:
            self.cornice.aggiorna()
        if pagina and pagina in PAGINE:
            self.vai(pagina)
        elif self.attuale is None:   # riserva: la nuova grafica non è partita
            self.vai(self.imp.get("ultima_pagina") if self.imp.get("ultima_pagina") in PAGINE else "libreria")

    def chiudi_finestra(self):
        if impostazioni.carica().get("sfondo", True) and self.icona and self.icona.attiva:
            self.withdraw()
            if not getattr(self, "_detto_sfondo", False):
                self._detto_sfondo = True
                from core import lingua
                self.icona.notifica(lingua.t("desktop.background_title", app=APP),
                                    lingua.t("desktop.background_body"))
        else:
            self.esci()

    def after(self, ms, func=None, *args):
        """Non accoda callback dopo la chiusura e protegge quelli già in coda."""
        if self._chiusura.is_set():
            return None
        if func is None:
            try:
                return super().after(ms)
            except Exception:
                if self._chiusura.is_set():
                    return None
                raise

        def protetta(*valori):
            if self._chiusura.is_set():
                return None
            return func(*valori)

        try:
            return super().after(ms, protetta, *args)
        except Exception:
            if self._chiusura.is_set():
                return None
            raise

    def _ferma_lavori(self):
        """Blocca callback, server locale, processi figli e lavori in background."""
        if self._chiusura.is_set():
            if getattr(self, "_arresto_ok", True):
                return True
            # Un worker può aver terminato dopo il primo controllo: riprovo
            # l'attesa e il salvataggio prima di autorizzare l'uscita.
            thread_ok = ciclo_vita.arresto_thread_completo(self, timeout=5)
            locandine_ok = chiudi_lavori_media(timeout=5)
            osservatore = getattr(self, "osservatore_raccolta", None)
            osservatore_ok = True
            if osservatore is not None:
                try:
                    osservatore_ok = osservatore.chiudi(timeout=2)
                except Exception:
                    logging.exception("secondo tentativo chiusura osservatore raccolta")
                    osservatore_ok = False
            db_ok = False
            if thread_ok and locandine_ok and osservatore_ok:
                esito_db = archivio_db.salva_tutti()
                db_ok = bool(esito_db.get("ok"))
                if not db_ok:
                    logging.error("Salvataggio SQLite non completato: %s", esito_db)
            self._arresto_ok = bool(getattr(self, "_arresto_componenti_ok", False)
                                    and thread_ok and locandine_ok and osservatore_ok and db_ok)
            return self._arresto_ok
        self._chiusura.set()
        pianificatore = getattr(self, "_notifiche_serie", None)
        if pianificatore is not None:
            pianificatore.chiudi()
        self._sentinella_stop.set()
        ciclo_vita.annulla_timer(self)
        locandine_ok = chiudi_lavori_media(timeout=15)
        osservatore = getattr(self, "osservatore_raccolta", None)
        osservatore_ok = True
        if osservatore is not None:
            try:
                osservatore_ok = osservatore.chiudi(timeout=2)
            except Exception:
                logging.exception("chiusura osservatore raccolta")
                osservatore_ok = False
        pagina = getattr(self, "pagine", {}).get("sincronizza")
        if pagina is not None:
            pagina.chiudi()
        ui = getattr(self, "ui", None)
        server_ok = True
        if ui is not None:
            try:
                server_ok = ui.chiudi()
            except Exception:
                logging.exception("chiusura server nuova grafica")
                server_ok = False
        finestra_ok = ciclo_vita.termina_processo(getattr(ui, "finestra", None), timeout=5)
        # I lavori cooperativi ricevono già lo stop: li attendo al massimo 250 ms.
        # Se ne resta qualcuno attivo, non avvio l'installer sopra un worker ancora in esecuzione.
        thread_ok = ciclo_vita.arresto_thread_completo(self, timeout=0.25)
        if not thread_ok:
            with self._thread_lavori_lock:
                residui = [t.name for t in self._thread_lavori]
            logging.error("Arresto incompleto: %d lavori in background non hanno terminato: %s",
                          len(residui), ", ".join(residui) or "nome non disponibile")
        istanza_ok = True
        try:
            istanza_ok = sfondo.chiudi_istanza()
        except Exception:
            logging.exception("chiusura listener istanza unica")
            istanza_ok = False
        if not istanza_ok:
            logging.error("Arresto incompleto: il listener dell'istanza unica è ancora attivo.")
        db_ok = False
        if thread_ok and osservatore_ok and locandine_ok:
            esito_db = archivio_db.salva_tutti()
            db_ok = bool(esito_db.get("ok"))
            if not db_ok:
                logging.error("Salvataggio SQLite non completato: %s", esito_db)
        else:
            logging.error("Salvataggio SQLite rinviato: ci sono ancora lavori in esecuzione.")
        # Conserva solo gli esiti che non vengono ricontrollati. L'osservatore
        # della Raccolta può terminare tra il primo e il secondo tentativo.
        self._arresto_componenti_ok = bool(server_ok and finestra_ok and istanza_ok)
        self._arresto_ok = bool(self._arresto_componenti_ok and osservatore_ok
                                and thread_ok and locandine_ok and db_ok)
        return self._arresto_ok

    def destroy(self):
        if not self._ferma_lavori():
            logging.error("Chiusura finestra annullata: arresto o salvataggio non completato.")
            return False
        return super().destroy()

    def esci(self):
        if not self._ferma_lavori():
            messagebox.showerror(APP, "Non posso chiudere MyCinema in sicurezza: alcuni lavori o salvataggi non sono terminati.\n"
                                      "Attendi qualche secondo e riprova.")
            return False
        try:
            impostazioni.imposta("ultima_pagina", self.imp.get("ultima_pagina", "libreria"))
        except Exception:
            pass
        if self.icona:
            self.icona.chiudi()
        self.destroy()

    def _chiudi_per_installer(self):
        """Arresta MyCinema come prima di un aggiornamento, poi chiude la finestra."""
        if not self.prima_di_aggiornare():
            messagebox.showerror(APP, "Non posso chiudere MyCinema in sicurezza. L'installazione verrà annullata.")
            return
        self.esci()

    def prima_di_aggiornare(self):
        """Prima di avviare l'installer: chiudo l'icona, l'istanza e la finestra della nuova grafica (usa gli stessi
        file del programma: se resta aperta l'installer non riesce a sostituirli)."""
        # Il primo tentativo aspetta i lavori solo 250 ms: un backup o una copia a metà file ci mette di più a
        # fermarsi (dicembre 2026: aggiornamento annullato per un backup che si è fermato 180 ms dopo).
        # Per l'aggiornamento l'hai chiesto tu: riprovo fino a 3 volte (5 s l'una) prima di rinunciare.
        ok = self._ferma_lavori()
        for _ in range(3):
            if ok:
                break
            logging.info("aspetto che i lavori in background finiscano prima di aggiornare")
            ok = self._ferma_lavori()
        if not ok:
            logging.error("Arresto incompleto: aggiornamento annullato per sicurezza.")
            return False
        if self.icona:
            self.icona.chiudi()
        return True

    def _sincronizza_ora(self):
        if self.nuova_grafica():
            self.mostra()
        else:
            self.mostra_vecchia("sincronizza")
        self.pagine["sincronizza"].avvia()

    # ---------------------------------------------------------------- aggiornamenti
    def controlla_aggiornamenti(self, manuale=False, beta=False):
        if self._chiusura.is_set():
            return
        if not aggiornamenti.repo():
            if manuale and not self._chiusura.is_set():
                self._imposta_repo()
            return

        def lavora():
            try:
                if self._chiusura.is_set():
                    return
                info = aggiornamenti.controlla(canale="beta" if beta else "stabile")
                if self._chiusura.is_set():
                    return
            except Exception as exc:
                logging.warning("aggiornamenti: %s", exc)
                if manuale and not self._chiusura.is_set():
                    self.after(0, lambda messaggio=str(exc): messagebox.showwarning(APP, messaggio))
                elif not manuale and getattr(self, "_agg_riprova", 0) < 3 and not self._chiusura.is_set():
                    # spesso è il PC appena risvegliato senza rete: riprovo fra 10 minuti invece che fra 6 ore
                    self._agg_riprova = getattr(self, "_agg_riprova", 0) + 1
                    self.after(0, lambda: self.after(10 * 60 * 1000, lambda: self.controlla_aggiornamenti(beta=beta)))
                return
            self._agg_riprova = 0
            if info:
                def aggiorna_ui():
                    if self._chiusura.is_set():
                        return
                    if self.nuova_grafica():
                        self.ui.pagine.agg_info = info
                        self.b_agg.configure(text=f"⬆ Aggiorna alla {info['versione']}", text_color=PRIM)
                    else:
                        self.b_agg.configure(text=f"⬆ Aggiorna alla {info['versione']}", text_color=PRIM)
                        self._finestra_aggiornamento(info)
                    if getattr(self, "_agg_notificato", None) != info["versione"]:
                        self._agg_notificato = info["versione"]
                        from core import lingua
                        self.notifica(lingua.t("desktop.update_title"),
                                      lingua.t("desktop.update_body", app=APP, versione=info["versione"]))
                    if not info.get("beta") and impostazioni.carica().get("aggiorna_da_solo", False) and aggiornamenti.installato() \
                            and info.get("installer") and not self._chiusura.is_set():
                        self._aggiorna_da_solo(info)
                self.after(0, aggiorna_ui)
            elif manuale:
                if beta:
                    if not self._chiusura.is_set():
                        self.after(0, lambda: messagebox.showinfo(APP, "Non ci sono versioni beta più recenti disponibili."))
                    return
                try:
                    if self._chiusura.is_set():
                        return
                    novita = aggiornamenti.novita_versione()
                except Exception:
                    novita = ""
                if self._chiusura.is_set():
                    return
                if novita:
                    self.after(0, lambda: self._finestra_novita(novita))
                else:
                    self.after(0, lambda: messagebox.showinfo(APP, f"Hai già l'ultima versione ({VERSIONE}) 👍"))
        ciclo_vita.avvia_thread(self, self._chiusura, lavora, nome="controllo-aggiornamenti")

    def _controllo_aggiornamenti_periodico(self):
        """Cerca aggiornamenti all'avvio e poi ogni 6 ore (il programma resta aperto in sottofondo per giorni)."""
        if self._chiusura.is_set():
            return
        self.controlla_aggiornamenti()
        if not self._chiusura.is_set():
            self.after(6 * 3600 * 1000, self._controllo_aggiornamenti_periodico)

    def _avvia_aggiornamento(self, comando):
        """Passa al thread UI prima di chiudere: dopo il segnale di stop usa il vero after di Tk."""
        def avvisa():
            try:
                messagebox.showwarning(APP, "Non sono riuscito a fermare tutti i lavori per aggiornare.\n"
                                            "Chiudi MyCinema dall'icona vicino all'orologio e riaprilo: "
                                            "l'aggiornamento ripartirà da solo.")
            except Exception:
                pass
        aggiornamenti.programma_avvio(
            self, comando, self.prima_di_aggiornare,
            lambda ms, callback: super(App, self).after(ms, callback), avvisa=avvisa)

    def _aggiorna_da_solo(self, info):
        """«Installa da solo gli aggiornamenti»: la versione nuova si installa quando nessuno usa il PC (da 10 minuti)
        e non c'è niente in corso né si sta guardando, senza aspettare la conferma. Se qualcosa va storto non
        riprovo per un giorno."""
        if getattr(self, "_agg_auto_in_corso", False):
            return
        self._agg_auto_in_corso = True

        def prova():
            if self._chiusura.is_set():
                self._agg_auto_in_corso = False
                return
            imp = impostazioni.carica()
            if not imp.get("aggiorna_da_solo", False) or time.time() - (imp.get("agg_auto_fallito") or 0) < 24 * 3600:
                self._agg_auto_in_corso = False
                return
            if coordinatore.occupato(self, ignora="Aggiornamento") or not coordinatore.assente(10):
                self.after(30 * 60 * 1000, prova)   # non è il momento: riprovo fra mezz'ora
                return

            def lavora():
                try:
                    if self._chiusura.is_set():
                        self._agg_auto_in_corso = False
                        return
                    with coordinatore.lavoro("Aggiornamento automatico", self, self._chiusura):
                        if not coordinatore.assente(10):
                            raise coordinatore.Occupato("PC in uso")
                        logging.info("aggiornamento automatico alla %s", info["versione"])
                        cmd = aggiornamenti.installa(info, log=logging.info)
                    if self._chiusura.is_set():
                        self._agg_auto_in_corso = False
                        return
                    impostazioni.imposta("aggiornato_da_solo", info["versione"])
                    self._avvia_aggiornamento(cmd)
                except coordinatore.Occupato:
                    ciclo_vita.programma(self, self._chiusura, 30 * 60 * 1000, prova)
                except InterruptedError:
                    self._agg_auto_in_corso = False
                except Exception:
                    logging.exception("aggiornamento automatico")
                    impostazioni.imposta("agg_auto_fallito", time.time())
                    self._agg_auto_in_corso = False
            ciclo_vita.avvia_thread(self, self._chiusura, lavora, nome="installazione-automatica")
        prova()

    def _avviso_aggiornato(self):
        """Dopo un aggiornamento fatto da solo: ti dico a che versione sei."""
        v = impostazioni.carica().get("aggiornato_da_solo")
        if not v:
            return
        impostazioni.imposta("aggiornato_da_solo", "")
        if v == VERSIONE:
            from core import lingua
            self.notifica(lingua.t("desktop.updated_title"), lingua.t("desktop.updated_body", versione=VERSIONE))
        else:
            logging.warning("aggiornamento automatico a %s non riuscito: hai ancora la %s", v, VERSIONE)

    def _imposta_repo(self):
        d = ctk.CTkInputDialog(title="Aggiornamenti", text="Scrivi il repository GitHub da cui scaricare gli aggiornamenti\n"
                                                           "(es. tuonome/MyCinema):")
        nome = (d.get_input() or "").strip().strip("/")
        if "/" in nome:
            aggiornamenti.imposta_repo(nome.replace("https://github.com/", ""))
            self.controlla_aggiornamenti(manuale=True)

    def _finestra_novita(self, novita):
        """Hai già l'ultima versione: ecco cosa c'è di nuovo in questa."""
        w = ctk.CTkToplevel(self, fg_color=BG)
        w.title("Sei aggiornato")
        w.geometry("540x440")
        w.transient(self)
        w.after(150, lambda: colora_cornice(w, barra_classica=True))
        ctk.CTkLabel(w, text=f"Hai già l'ultima versione ({VERSIONE}) 👍", font=font(18, True), text_color=TXT
                     ).pack(anchor="w", padx=22, pady=(22, 2))
        ctk.CTkLabel(w, text="Ecco le novità di questa versione:", font=font(12), text_color=DIM
                     ).pack(anchor="w", padx=22)
        sezione(w, "Novità").pack(anchor="w", padx=22, pady=(14, 4))
        nov = ctk.CTkTextbox(w, height=220, fg_color=CARD, corner_radius=10, wrap="word", font=font(12), text_color=TXT,
                             border_width=1, border_color=LINE)
        nov.pack(fill="both", expand=True, padx=22)
        nov.insert("1.0", novita.replace("**", ""))
        nov.configure(state="disabled")
        bot = ctk.CTkFrame(w, fg_color="transparent")
        bot.pack(fill="x", padx=22, pady=16)
        ctk.CTkButton(bot, text="Cerca versioni beta…", width=170, height=34, corner_radius=9,
                      fg_color=CARD, text_color=TXT,
                      command=lambda: (w.destroy(), self.controlla_aggiornamenti(manuale=True, beta=True))
                      ).pack(side="left")
        ctk.CTkButton(bot, text="Chiudi", width=120, height=34, corner_radius=9, fg_color=PRIM, command=w.destroy
                      ).pack(side="right")

    def _finestra_aggiornamento(self, info):
        self.mostra()
        w = ctk.CTkToplevel(self, fg_color=BG)
        w.title("Aggiornamento disponibile")
        w.geometry("540x460")
        w.transient(self)
        w.after(100, w.grab_set)
        w.after(150, lambda: colora_cornice(w, barra_classica=True))
        ctk.CTkLabel(w, text=f"{APP} {info['versione']} è disponibile" + (" · BETA" if info.get("beta") else ""),
                     font=font(18, True), text_color=TXT).pack(anchor="w", padx=22, pady=(22, 2))
        ctk.CTkLabel(w, text=f"Tu hai la {VERSIONE}" + (f" · download {gb(info['dimensione'])}"
                                                       if info.get("dimensione") else ""),
                     font=font(12), text_color=DIM).pack(anchor="w", padx=22)
        sezione(w, "Novità").pack(anchor="w", padx=22, pady=(14, 4))
        nov = ctk.CTkTextbox(w, height=200, fg_color=CARD, corner_radius=10, wrap="word", font=font(12), text_color=TXT,
                             border_width=1, border_color=LINE)
        nov.pack(fill="both", expand=True, padx=22)
        nov.insert("1.0", info["novita"] or "Miglioramenti e correzioni.")
        nov.configure(state="disabled")
        barra_p = tema.barra(w, 0)
        stato = ctk.CTkLabel(w, text="", font=font(12), text_color=DIM)
        bot = ctk.CTkFrame(w, fg_color="transparent")
        bot.pack(fill="x", padx=22, pady=16)

        def aggiorna():
            b_si.configure(state="disabled", text="Scarico…")
            barra_p.pack(fill="x", padx=22, before=bot)
            stato.pack(before=bot)

            def lavora():
                try:
                    cmd = aggiornamenti.installa(info, lambda f: self.after(0, lambda: barra_p.set(f)),
                                                 log=lambda m: self.after(0, lambda: stato.configure(text=m)))
                    self.after(0, lambda: stato.configure(text=f"Installo e riavvio {APP}…"))
                    self._avvia_aggiornamento(cmd)
                except Exception as exc:
                    logging.exception("aggiornamento")
                    self.after(0, lambda exc=exc: (stato.configure(text=f"Errore: {exc}", text_color=BAD),
                                           b_si.configure(state="normal", text="Riprova")))
            ciclo_vita.avvia_thread(self, self._chiusura, lavora, nome="installazione-manuale")

        b_si = bottone(bot, "⬆  Aggiorna ora", aggiorna, width=170)
        b_si.pack(side="right")
        bottone(bot, "Cerca beta…", lambda: (w.destroy(), self.controlla_aggiornamenti(manuale=True, beta=True)),
                primario=False, width=110).pack(side="left")
        bottone(bot, "Più tardi", w.destroy, primario=False, width=110).pack(side="right", padx=8)


# =========================================================================== prova automatica (solo per lo sviluppo)
def giro_di_prova(app, cartella):
    """MYCINEMA_FOTO=cartella: apre ogni pagina e scheda, salva uno screenshot della finestra ed esce.

    Serve al controllo automatico su GitHub per vedere l'app vera su Windows senza toccare niente.
    """
    import traceback
    os.makedirs(cartella, exist_ok=True)
    errori = open(os.path.join(cartella, "errori.txt"), "w", encoding="utf-8")

    def fase(nome):
        # Fixed phase names only; never log media paths or credentials.
        with open(os.path.join(cartella, "fasi.txt"), "a", encoding="utf-8") as f:
            f.write(nome + "\n")
            f.flush()

    def segnala(exc, val, tb):
        if not errori.closed:
            errori.write("".join(traceback.format_exception(exc, val, tb)) + "\n")
            errori.flush()
    app.report_callback_exception = segnala
    passi = []
    if os.environ.get("MYCINEMA_FOTO_RAPIDO"):   # controllo veloce dell'installer: apre qualche pagina ed esce
        # La prova rapida dell'installer evita la diagnostica Streaming:
        # avvia controlli di rete/PC che possono restare attivi oltre il test.
        # La pagina Streaming resta coperta dalla suite completa pre-release.
        passi = [("pagina", k) for k in ("libreria", "uscite", "consigliati", "da_recuperare", "raccolta",
                                         "controllo", "statistiche", "attivita", "sincronizza", "impostazioni")]
    for tema_nome in () if passi else ("Scuro", "Chiaro"):
        passi.append(("tema", tema_nome))
        for chiave in ["libreria", "uscite", "consigliati", "da_recuperare", "raccolta", "controllo", "statistiche",
                       "attivita", "streaming", "sincronizza", "impostazioni"]:
            passi.append(("pagina", chiave))
    passi += [] if os.environ.get("MYCINEMA_FOTO_RAPIDO") else [
        ("tema", "Scuro"), ("anteprima_sync", None), ("chiudi_finestre", None), ("libreria_demo", None),
        ("pagina", "uscite"), ("pagina", "consigliati"), ("pagina", "da_recuperare"), ("pagina", "raccolta"),
        ("barra", None), ("pagina", "libreria"), ("barra", None), ("massimizza", None), ("pagina", "libreria"),
        ("massimizza", None)]
    stato = {"i": 0, "n": 0, "tema": "Scuro"}

    def foto(nome):
        try:
            from PIL import ImageGrab
            app.update()
            if app.cornice:
                import ctypes
                from ctypes import wintypes
                r = wintypes.RECT()
                ctypes.windll.user32.GetWindowRect(app.cornice.hwnd, ctypes.byref(r))
                box = (r.left, r.top, r.right, r.bottom)
            else:
                x, y = app.winfo_rootx(), app.winfo_rooty()
                box = (x, max(0, y - 32), x + app.winfo_width(), y + app.winfo_height())
            ImageGrab.grab(box, all_screens=True).save(os.path.join(cartella, f"{stato['n']:02d}_{nome}.png"))
            stato["n"] += 1
        except Exception:
            segnala(*sys.exc_info())

    def chiudi_prova():
        # Il controllo di sicurezza può trovare un worker ancora attivo al primo
        # tentativo. In prova automatica riprovo senza mostrare finestre modali:
        # l'app si chiude soltanto quando il normale arresto protetto riesce.
        fase("shutdown:start")
        if app._ferma_lavori():
            fase("shutdown:ok")
            errori.close()
            if app.icona:
                app.icona.chiudi()
            app.destroy()
            return
        if not errori.closed:
            errori.write("Arresto ancora in corso: nuovo controllo tra un secondo.\\n")
            errori.flush()
        # Dopo il primo tentativo _chiusura è già attivo: uso il metodo
        # Tk originale perché App.after blocca correttamente nuove callback.
        import tkinter as tk
        tk.Misc.after(app, 1000, chiudi_prova)

    def passo():
        if stato["i"] >= len(passi):
            chiudi_prova()
            return
        tipo, val = passi[stato["i"]]
        stato["i"] += 1
        attesa = 1800
        fase(f"{stato['i']}:{tipo}:start")
        try:
            if tipo == "tema":
                app.applica_tema(val)
                stato["tema"] = val
            elif tipo == "pagina":
                app.vai(val)
            elif tipo == "massimizza":
                app.barra_titolo.massimizza() if app.barra_titolo else app.state("zoomed")
            elif tipo == "anteprima_sync":
                import tempfile
                d = tempfile.mkdtemp(prefix="serie_prova_")
                for rel in ("Breaking.Bad.S01E01.720p.HDTV.x264.mkv", "Breaking.Bad.S01E02.720p.HDTV.x264.mkv",
                            "Serie/The Last of Us/S01/Abbandonata S01E07 [720p].mkv", "Strana Serie S01E01.mkv",
                            "Breaking.Bad.S01E99.mkv",
                            "breaking bad 2x01.mkv", "Dark/Stagione 1/01 - Segreti.mp4", "Dark/Stagione 1/02 - Bugie.mp4",
                            "Mare.Fuori.S03E01.ITA.1080p.mkv", "Inception.2010.1080p.BluRay.mkv", "Video vacanza.mp4"):
                    p = os.path.join(d, *rel.split("/"))
                    os.makedirs(os.path.dirname(p), exist_ok=True)
                    open(p, "wb").close()
                app.vai("sincronizza")
                pg = app.pagine["sincronizza"]
                pg.pc.set(d)
                pg.ordina.set(True)
                fin = FinestraAnteprima(pg, d, True, lambda *_: None)
                app._finestra_prova = fin
                fin.geometry(f"1000x680+{app.winfo_rootx() + 240}+{app.winfo_rooty() + 100}")
                attesa = 12000
            elif tipo == "libreria_demo":
                pg = app.pagine["sincronizza"]
                fase("demo:settings")
                impostazioni.imposta("cartella_media", pg.pc.get())
                from core import visti
                for st, ep in ((1, 1), (1, 3), (1, 4)):   # visti (il 3 e il 4 senza file: non devono risultare mancanti)
                    fase("demo:watched")
                    visti.segna("Breaking Bad", st, ep, True)
                fase("demo:navigate")
                app.vai("libreria")
                from ui.pagine_media import archivio
                arc = archivio(app)
                arc._leggi_jellyfin = lambda: 0
                arc.attivita = {"visti": [], "prossimi": [], "continua": [
                    {"tipo": "episodio", "serie": "Breaking Bad", "stagione": 1, "episodio": 2, "titolo": "Il gatto è nel sacco",
                     "percorso": "", "percentuale": 40, "minuti_restanti": 28}]}
                fase("demo:load")
                arc.carica()
                fase("demo:load-returned")
                attesa = 25000
            elif tipo == "chiudi_finestre":
                fin = getattr(app, "_finestra_prova", None)
                if fin is not None and fin.winfo_exists():
                    fin.destroy()
                attesa = 500
            elif tipo == "barra":
                app.imposta_barra(not app.barra_compatta, salva=False)
        except Exception:
            segnala(*sys.exc_info())
        fase(f"{stato['i']}:{tipo}:returned")
        app.after(attesa, lambda: (foto(f"{stato['tema']}_{tipo}_{val}"), app.after(200, passo)))
    app.after(3000, passo)


if __name__ == "__main__":
    if "--finestra" in sys.argv:   # processo della finestra della nuova grafica
        from core import ui_web
        ui_web.finestra(sys.argv[sys.argv.index("--finestra") + 1])
        sys.exit(0)
    try:   # di ritorno da una versione precedente: prima di leggere qualsiasi archivio riprendo nel profilo
        from core import rollback   # quello che la versione precedente ha cambiato nel frattempo
        rollback.riallinea_dopo_ritorno()
    except Exception:
        logging.exception("riallineamento dopo il ritorno a una versione precedente")
    app = App()
    # L'avviatore versionato considera riuscito l'avvio solo dopo che la UI ha
    # completato la fase iniziale; in caso contrario può tornare alla versione precedente.
    def _segnala_avvio_launcher():
        from core import segnale_launcher
        segnale_launcher.segnala(segnale_launcher.PRONTO, VERSIONE)
        scartata = segnale_launcher.versione_scartata()
        if scartata:
            logging.warning("L'avviatore è tornato a questa versione perché la %s non partiva", scartata)
    app.after(5000, _segnala_avvio_launcher)
    if os.environ.get("MYCINEMA_FOTO"):
        import faulthandler
        cartella_foto = os.environ["MYCINEMA_FOTO"]
        giro_di_prova(app, cartella_foto)
        with open(os.path.join(cartella_foto, "stack.txt"), "w", encoding="utf-8") as stack:
            faulthandler.dump_traceback_later(120, repeat=True, file=stack)
            try:
                app.mainloop()
            finally:
                faulthandler.cancel_dump_traceback_later()
    else:
        app.mainloop()
