"""MyCinema: film, serie TV e anime.

La tua libreria con gli episodi mancanti e le uscite, i consigli, la raccolta dai download, lo streaming
sulla TV con Jellyfin e la copia sul telefono.
"""

import logging
import os
import sys
import threading
import time
# Prima degli import dell'app, recupera un aggiornamento sorgente interrotto.
if __name__ == "__main__" and not getattr(sys, "frozen", False):
    from core.recupero_aggiornamento import recupera_sorgenti
    recupera_sorgenti(os.path.dirname(os.path.abspath(__file__)))

import tkinter as tk
from tkinter import messagebox

from core import (aggiornamenti, android, archivio_db, ciclo_vita, coordinatore, diagnostica, impostazioni,
                  migrazione, sfondo, sincronizza)
from core.compiti import avvia_controllo_uscite, avvia_guardiano_streaming, avvia_pesi, avvia_raccolta_automatica, avvia_sigle
from core.versione import VERSIONE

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


class App(tk.Tk):
    """Il programma in sottofondo: timer, icona vicino all'orologio, server della grafica web e lavori periodici.

    Tk dà solo il ciclo degli eventi e le finestre di sistema (errori, scelta di una cartella): la sua finestra resta
    sempre nascosta. L'unica grafica è quella web, in un processo a parte."""

    def __init__(self):
        self._chiusura = threading.Event()
        self._sentinella_stop = threading.Event()
        self.imp = impostazioni.carica()
        try:   # come prima: finestre di sistema nitide e misure vere dello schermo con lo zoom di Windows
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass
        super().__init__()
        self.withdraw()   # prima di qualsiasi altra cosa: Windows non deve mai mostrarla
        self.title(APP)
        self.sincronia = None   # copia sul telefono: nasce quando serve
        icona = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mycinema.ico")
        self.percorso_icona = icona if os.path.exists(icona) else None
        if self.percorso_icona:
            try:
                self.iconbitmap(icona)
            except Exception:
                pass

        self.icona = sfondo.Icona(self.percorso_icona, lambda fn: self.after(0, fn), self.mostra,
                                  self._sincronizza_ora, self.esci)
        sfondo.istanza_unica(lambda: self.after(0, self.mostra),
                             chiudi_installer=lambda: self.after(0, self._chiudi_per_installer))
        # mentre guardi qualcosa la copia sul telefono continua piano (a meno che tu non abbia scelto la pausa)
        sincronizza.limite_velocita = lambda: coordinatore.limite_telefono(self)
        # la grafica: un piccolo server interno (solo su questo PC) e la finestra a parte
        try:
            from core import ui_web
            self.ui = ui_web.Server(self).avvia()
        except Exception:
            logging.exception("server della grafica")
            self.ui = None
        # avvio scaglionato: con Windows (in sottofondo) i lavori partono a distanza di qualche minuto l'uno
        # dall'altro, così non rallentano l'accensione del PC; aprendolo a mano partono prima
        in_sfondo = sfondo.avviato_in_sfondo()
        t = (lambda sec_sfondo, sec_mano: (sec_sfondo if in_sfondo else sec_mano) * 1000)
        if sincronizza.carica_impostazioni().get("auto"):
            self.after(t(180, 2), self.telefono)  # la sincronizzazione automatica parte da lì
        if not (in_sfondo and self.icona.attiva) and not os.environ.get("MYCINEMA_FOTO"):
            self.after(200, self.mostra)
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
        avvia_sigle(self, primo=t(10 * 60, 6 * 60))
        avvia_pesi(self, primo=t(12 * 60, 8 * 60))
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

    def notifica(self, titolo, testo, *, click=None):
        from core import notifiche_recenti, notifiche_tel
        notifiche_recenti.annota(titolo, testo)
        notifiche_tel.invia(titolo, testo, stop=self._chiusura, app=self, **({"click": click} if click else {}))   # anche sul telefono, se attive
        if impostazioni.carica().get("notifiche", True) and self.icona and self.icona.attiva:
            self.icona.notifica(titolo, testo)

    def telefono(self):
        """La copia sul telefono (una sola): crearla fa partire anche il suo giro automatico."""
        if self.sincronia is None:
            from core.telefono_sync import SincronizzaTelefono
            self.sincronia = SincronizzaTelefono(self)
        return self.sincronia

    def mostra(self):
        """Apre la finestra di MyCinema o la porta davanti; se non parte, la stessa grafica nel browser."""
        if self.ui is None:
            messagebox.showerror(APP, "MyCinema non è riuscito ad avviarsi del tutto. Chiudilo dall'icona vicino "
                                      "all'orologio e riaprilo.")
        elif not self.ui.apri_finestra():
            import webbrowser
            webbrowser.open(self.ui.indirizzo)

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
            osservatore = getattr(self, "osservatore_raccolta", None)
            osservatore_ok = True
            if osservatore is not None:
                try:
                    osservatore_ok = osservatore.chiudi(timeout=2)
                except Exception:
                    logging.exception("secondo tentativo chiusura osservatore raccolta")
                    osservatore_ok = False
            db_ok = False
            if thread_ok and osservatore_ok:
                esito_db = archivio_db.salva_tutti()
                db_ok = bool(esito_db.get("ok"))
                if not db_ok:
                    logging.error("Salvataggio SQLite non completato: %s", esito_db)
            self._arresto_ok = bool(getattr(self, "_arresto_componenti_ok", False)
                                    and thread_ok and osservatore_ok and db_ok)
            return self._arresto_ok
        self._chiusura.set()
        pianificatore = getattr(self, "_notifiche_serie", None)
        if pianificatore is not None:
            pianificatore.chiudi()
        self._sentinella_stop.set()
        ciclo_vita.annulla_timer(self)
        osservatore = getattr(self, "osservatore_raccolta", None)
        osservatore_ok = True
        if osservatore is not None:
            try:
                osservatore_ok = osservatore.chiudi(timeout=2)
            except Exception:
                logging.exception("chiusura osservatore raccolta")
                osservatore_ok = False
        sincronia = getattr(self, "sincronia", None)
        if sincronia is not None:
            sincronia.chiudi()
        ui = getattr(self, "ui", None)
        server_ok = True
        if ui is not None:
            try:
                server_ok = ui.chiudi()
            except Exception:
                logging.exception("chiusura server della grafica")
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
        if thread_ok and osservatore_ok:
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
                                and thread_ok and db_ok)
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
        self.mostra()
        self.telefono().avvia()

    # ---------------------------------------------------------------- aggiornamenti
    def controlla_aggiornamenti(self):
        if self._chiusura.is_set():
            return
        if not aggiornamenti.repo():
            return

        def lavora():
            try:
                if self._chiusura.is_set():
                    return
                info = aggiornamenti.controlla(canale="stabile")
                if self._chiusura.is_set():
                    return
            except Exception as exc:
                logging.warning("aggiornamenti: %s", exc)
                if getattr(self, "_agg_riprova", 0) < 3 and not self._chiusura.is_set():
                    # spesso è il PC appena risvegliato senza rete: riprovo fra 10 minuti invece che fra 6 ore
                    self._agg_riprova = getattr(self, "_agg_riprova", 0) + 1
                    self.after(0, lambda: self.after(10 * 60 * 1000, lambda: self.controlla_aggiornamenti()))
                return
            self._agg_riprova = 0
            if info:
                def aggiorna_ui():
                    if self._chiusura.is_set():
                        return
                    if self.ui is not None:   # la pagina mostra «Aggiorna alla …»
                        self.ui.pagine.agg_info = info
                    if getattr(self, "_agg_notificato", None) != info["versione"]:
                        self._agg_notificato = info["versione"]
                        from core import lingua
                        self.notifica(lingua.t("desktop.update_title"),
                                      lingua.t("desktop.update_body", app=APP, versione=info["versione"]))
                    if not info.get("beta") and impostazioni.carica().get("aggiorna_da_solo", False) and aggiornamenti.installato() \
                            and info.get("installer") and not self._chiusura.is_set():
                        self._aggiorna_da_solo(info)
                self.after(0, aggiorna_ui)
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
    if os.environ.get("MYCINEMA_FOTO"):   # controllo automatico: guarda le finestre già prima che il programma nasca
        from core import giro_di_prova
        sentinella = giro_di_prova.Sentinella().avvia()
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
        giro_di_prova.avvia(app, cartella_foto, sentinella)
        with open(os.path.join(cartella_foto, "stack.txt"), "w", encoding="utf-8") as stack:
            faulthandler.dump_traceback_later(120, repeat=True, file=stack)
            try:
                app.mainloop()
            finally:
                faulthandler.cancel_dump_traceback_later()
    else:
        app.mainloop()
