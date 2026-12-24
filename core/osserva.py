"""Osserva delle cartelle e avvisa quando dentro cambia qualcosa, senza rileggerle di continuo.

Su Windows usa gli avvisi del sistema (FindFirstChangeNotification): finché non succede niente il thread dorme e
non tocca il disco. Altrove (per le prove) guarda ogni tanto l'elenco dei file.

Quando arriva un avviso aspetta un po' di calma, ma controlla anche durante scritture continue per rilevare gli
altri file già completati. Richiama «quando_cambia» anche qualche minuto dopo (un file appena finito deve restare
fermo prima di essere spostato) e comunque una volta ogni «completo_s», per sicurezza.
"""
import logging
import os
import sys
import threading
import time

CALMA_S = 15            # dopo l'ultimo cambiamento aspetto un po' di calma
MAX_ATTESA_S = 60       # anche mentre altri download scrivono, controllo i file già finiti
DI_NUOVO_S = 4 * 60     # e ricontrollo 4 minuti dopo (i file devono essere fermi da 3 minuti per essere spostati)


class Osservatore(threading.Thread):
    def __init__(self, cartelle, quando_cambia, completo_s=2 * 3600, primo_s=90):
        """cartelle: funzione che restituisce l'elenco delle cartelle da osservare (può cambiare nel tempo)."""
        super().__init__(daemon=True, name="osservatore")
        self.cartelle = cartelle
        self.quando_cambia = quando_cambia
        self.completo_s = completo_s
        self.prossimo_completo = time.time() + primo_s
        self.primo_evento = None     # primo cambiamento non ancora gestito
        self.ultimo_evento = None    # ultimo cambiamento
        self.ricontrolla_alle = None
        self.completo = False        # il prossimo giro guarda tutto, non solo i file nuovi
        self.ferma = threading.Event()
        self.avvisi = 0

    def chiudi(self, timeout=2):
        """Ferma l'osservatore e attende che rilasci le risorse del sistema."""
        self.ferma.set()
        if self.is_alive() and self is not threading.current_thread():
            self.join(timeout=max(0, timeout))
        return not self.is_alive()

    # ---------------------------------------------------------------- decisione (uguale su tutti i sistemi)
    def _cambiato(self, ora=None):
        ora = ora or time.time()
        self.avvisi += 1
        self.ultimo_evento = ora
        if self.primo_evento is None:
            self.primo_evento = ora

    def _da_fare(self, ora=None):
        """True se è il momento di chiamare quando_cambia (e aggiorna lo stato)."""
        ora = ora or time.time()
        if self.primo_evento is not None and (ora - self.ultimo_evento >= CALMA_S
                                              or ora - self.primo_evento >= MAX_ATTESA_S):
            self.primo_evento = self.ultimo_evento = None
            # Sempre contato dall'ultimo avviso: un ricontrollo troppo vicino troverebbe il file ancora «fresco» e poi nessuno lo guarderebbe più.
            self.ricontrolla_alle = ora + DI_NUOVO_S
            return True
        if self.ricontrolla_alle and ora >= self.ricontrolla_alle:
            self.ricontrolla_alle = None
            return True
        if ora >= self.prossimo_completo:
            self.prossimo_completo = ora + self.completo_s
            self.completo = True
            return True
        return False

    def _chiama(self):
        try:
            self.quando_cambia()
        except Exception:
            logging.exception("osservatore")

    # ---------------------------------------------------------------- giro
    def run(self):
        if sys.platform == "win32":
            try:
                return self._run_windows()
            except Exception:
                logging.exception("osservatore windows: passo al controllo semplice")
        self._run_semplice()

    def _elenco(self):
        try:
            return sorted({os.path.normpath(c) for c in self.cartelle() if c and os.path.isdir(c)})[:60]
        except Exception:
            return []

    def _run_windows(self):
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.FindFirstChangeNotificationW.restype = wintypes.HANDLE
        k32.FindFirstChangeNotificationW.argtypes = [wintypes.LPCWSTR, wintypes.BOOL, wintypes.DWORD]
        k32.FindNextChangeNotification.argtypes = [wintypes.HANDLE]
        k32.FindCloseChangeNotification.argtypes = [wintypes.HANDLE]
        k32.WaitForMultipleObjects.argtypes = [wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE), wintypes.BOOL,
                                               wintypes.DWORD]
        k32.WaitForMultipleObjects.restype = wintypes.DWORD
        non_valido = wintypes.HANDLE(-1).value
        # nomi di file e cartelle, dimensione, ultima scrittura
        filtro = 0x1 | 0x2 | 0x8 | 0x10
        osservate, maniglie = [], []

        def chiudi():
            for m in maniglie:
                k32.FindCloseChangeNotification(m)
            maniglie.clear()

        try:
            while not self.ferma.is_set():
                elenco = self._elenco()
                if elenco != osservate:
                    chiudi()
                    osservate = []
                    for c in elenco:
                        m = k32.FindFirstChangeNotificationW(c, True, filtro)
                        if m and m != non_valido:
                            maniglie.append(m)
                            osservate.append(c)
                    osservate = elenco   # anche se una non si apre, non ci riprovo a ogni giro
                if maniglie:
                    arr = (wintypes.HANDLE * len(maniglie))(*maniglie)
                    r = k32.WaitForMultipleObjects(len(maniglie), arr, False, 500)
                    if r < len(maniglie) and not self.ferma.is_set():
                        self._cambiato()
                        k32.FindNextChangeNotification(maniglie[r])
                else:
                    self.ferma.wait(0.5)
                if self._da_fare() and not self.ferma.is_set():
                    self._chiama()
        finally:
            chiudi()

    def _firma(self, elenco):
        tot = []
        for c in elenco:
            for radice, dirs, nomi in os.walk(c):
                dirs[:] = [d for d in dirs if not d.startswith(".")]
                for n in nomi:
                    try:
                        st = os.stat(os.path.join(radice, n))
                        tot.append((radice, n, st.st_size, int(st.st_mtime)))
                    except OSError:
                        pass
        return hash(tuple(sorted(tot)))

    def _run_semplice(self):
        firma = None
        while not self.ferma.is_set():
            nuova = self._firma(self._elenco())
            if firma is not None and nuova != firma:
                self._cambiato()
            firma = nuova
            if self._da_fare() and not self.ferma.is_set():
                self._chiama()
            self.ferma.wait(20)
