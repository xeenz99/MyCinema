"""Copia dei video sul telefono: scelte salvate, avvio a mano e giro automatico. La pagina la disegna la grafica web."""

import collections
import json
import logging
import os
import threading
import time

from core import android, catalogo, ciclo_vita, coordinatore, impostazioni, sincronizza


def gb(byte):
    byte = byte or 0
    return f"{byte / 1024 ** 3:.1f} GB" if byte >= 1024 ** 3 else f"{byte / 1024 ** 2:.0f} MB"


class Valore:
    """Una scelta della pagina, letta e cambiata da thread diversi."""

    def __init__(self, value=None):
        self._v = value

    def get(self):
        return self._v

    def set(self, valore):
        self._v = valore


class SincronizzaTelefono:
    def __init__(self, app):
        self.app = app
        imp = sincronizza.carica_impostazioni()
        self.pc = Valore(imp.get("cartella_pc", ""))
        self.tel = Valore(imp.get("cartella_tel", "/sdcard/Movies/MyCinema"))
        self.specchio = Valore(imp.get("specchio", False))
        self.auto = Valore(imp.get("auto", False))
        self.altrove = Valore(imp.get("altrove", True))
        self.ordina = Valore(imp.get("ordina", False))
        self.titoli = Valore(imp.get("titoli", True))
        self.ordina_pc = Valore(imp.get("ordina_pc", False))
        self.doppia = Valore(imp.get("doppia", True))
        self.prossimi = Valore(imp.get("prossimi", True))
        self.togli_visti = Valore(imp.get("togli_visti", True))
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
        self._programma(3000, self._ciclo_auto)

    def _programma(self, millisecondi, funzione):
        return ciclo_vita.programma(self.app, self.app._chiusura, millisecondi, funzione)

    def chiudi(self):
        """Chiede alla sincronizzazione in corso di fermarsi in modo cooperativo."""
        self.stop.set()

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
            self.scrivi("Nessun telefono trovato. Collegalo con il cavo (Debug USB attivo) oppure configura il Wi-Fi.")
        return None

    def _controlla(self):
        if not self.pc.get() or not os.path.isdir(self.pc.get()):
            self.scrivi("Scegli una cartella del PC valida.")
            return False
        if not self.tel.get().startswith("/sdcard/"):
            self.scrivi("La cartella del telefono deve iniziare con /sdcard/")
            return False
        self.salva()
        return True

    def _avanzamento(self, a):
        self.avanz = dict(a)

    def _ricorda_wifi(self, indirizzo):
        if indirizzo in self.wifi:
            self.wifi.remove(indirizzo)
        self.wifi.append(indirizzo)
        self.salva()

    def attiva_wifi(self):
        def lavora():
            try:
                if not android.percorso_adb():
                    android.scarica_adb(self.scrivi, stop=self.app._chiusura)
                cavo = [x["seriale"] for x in android.dispositivi(stop=self.app._chiusura) if x["stato"] == "device" and not android.e_wifi(x["seriale"])]
                if not cavo:
                    return self.scrivi("Collega prima il telefono con il cavo (Debug USB attivo).")
                ind = android.attiva_wifi_da_cavo(cavo[0], self.scrivi, stop=self.app._chiusura)
                self._ricorda_wifi(ind)
                self.scrivi("Fatto! Ora puoi staccare il cavo: la sincronizzazione funziona via Wi-Fi finché non "
                             "riavvii il telefono. Per non dipendere dal cavo usa «Associa senza cavo».")
            except Exception as exc:
                logging.exception("wifi")
                self.scrivi(f"Wi-Fi non attivato: {exc}")
        ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora, nome="attiva-wifi")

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
        # Use the app closure event for scheduling, so a quick Stop click still
        # lets the worker run its cleanup and clear in_corso.
        try:
            partito = ciclo_vita.avvia_thread(self.app, self.app._chiusura, lavora,
                                              nome="sincronizzazione-telefono")
        except Exception:
            self.in_corso = False
            raise
        if partito is None:
            self.in_corso = False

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
                    self._programma(0, lambda: self.avvia(automatico=True))
            except Exception:
                logging.exception("ciclo auto")
            finally:
                if not self.app._chiusura.is_set():
                    self._programma(self.CONTROLLO_S * 1000, self._ciclo_auto)
        if not self.app._chiusura.is_set():
            ciclo_vita.avvia_thread(self.app, self.app._chiusura, controlla, nome="controllo-auto-telefono")
