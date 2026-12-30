"""MyCinema in sottofondo: avvio con Windows, icona vicino all'orologio e notifiche."""

import logging
import os
import sys
import threading

NOME_RUN = "MyCinema"
CHIAVE_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
ARG_SFONDO = "--sfondo"


# --------------------------------------------------------------------------- avvio con Windows
NOME_LAUNCHER = "MyCinemaLauncher.exe"


def percorso_launcher(eseguibile=None):
    """L'avviatore dell'installazione a cui appartiene questo eseguibile, o None.

    Layout: <installazione>\\MyCinemaLauncher.exe e <installazione>\\versions\\<versione>\\MyCinema.exe
    (oppure l'installazione «piatta» di prima, con l'eseguibile accanto all'avviatore)."""
    exe = os.path.abspath(eseguibile or sys.executable)
    cartella = os.path.dirname(exe)
    candidati = [cartella]
    if os.path.basename(os.path.dirname(cartella)).lower() == "versions":
        candidati.insert(0, os.path.dirname(os.path.dirname(cartella)))
    for radice in candidati:
        launcher = os.path.join(radice, NOME_LAUNCHER)
        if os.path.isfile(launcher):
            return launcher
    return None


def comando_avvio():
    """Comando che Windows esegue all'accesso: parte nascosto, solo con l'icona vicino all'orologio.
    Nel programma installato passa SEMPRE dall'avviatore, così dopo un aggiornamento parte la versione attiva."""
    if getattr(sys, "frozen", False):
        launcher = percorso_launcher()
        return f'"{launcher or sys.executable}" {ARG_SFONDO}'
    pyw = sys.executable.replace("python.exe", "pythonw.exe")
    script = os.path.abspath(sys.argv[0])
    return f'"{pyw}" "{script}" {ARG_SFONDO}'


def avvio_attivo():
    if os.name != "nt":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHIAVE_RUN) as k:
            valore, _ = winreg.QueryValueEx(k, NOME_RUN)
            return bool(valore)
    except OSError:
        return False


def _leggi_run():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHIAVE_RUN) as k:
            return winreg.QueryValueEx(k, NOME_RUN)[0]
    except OSError:
        return None


def ripara_avvio(leggi=None, scrivi=None):
    """Se l'avvio con Windows è attivo ma punta a un altro eseguibile (es. una versione vecchia in versions\\,
    oppure direttamente al programma invece che all'avviatore), lo riallinea. Restituisce True se l'ha cambiato."""
    if leggi is None:
        if os.name != "nt":
            return False
        leggi = _leggi_run
    scrivi = scrivi or (lambda: imposta_avvio(True))
    attuale = leggi()
    if not attuale:
        return False   # avvio con Windows spento: lo decide l'utente
    atteso = comando_avvio()
    if attuale.strip() == atteso:
        return False
    scrivi()
    logging.info("avvio con Windows riallineato: %s -> %s", attuale, atteso)
    return True


def imposta_avvio(attivo):
    if os.name != "nt":
        return
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CHIAVE_RUN) as k:
        if attivo:
            winreg.SetValueEx(k, NOME_RUN, 0, winreg.REG_SZ, comando_avvio())
        else:
            try:
                winreg.DeleteValue(k, NOME_RUN)
            except OSError:
                pass


def avviato_in_sfondo():
    return ARG_SFONDO in sys.argv


# --------------------------------------------------------------------------- icona vicino all'orologio
class Icona:
    """Icona nell'area di notifica. Le voci di menu richiamano funzioni nel thread della finestra (via esegui)."""

    CLIC_NOTIFICA = 0x0405   # NIN_BALLOONUSERCLICK

    def __init__(self, percorso_icona, esegui, apri, esci):
        self.icona, self.pagina = None, ""
        self._clic = lambda: esegui(lambda pagina=self.pagina: apri(pagina))
        try:
            import pystray
            from PIL import Image
        except Exception:
            logging.info("pystray non disponibile: niente icona vicino all'orologio")
            return
        try:
            img = Image.open(percorso_icona) if percorso_icona and os.path.exists(percorso_icona) else \
                Image.new("RGB", (64, 64), "#2fe0a6")
            menu = pystray.Menu(
                pystray.MenuItem("Apri CineFresh", lambda: esegui(apri), default=True),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Esci", lambda: esegui(esci)))
            self.icona = pystray.Icon("MyCinema", img, "CineFresh", menu)
            self._ascolta_clic()
            self.icona.run_detached()
        except Exception:
            logging.exception("icona area di notifica")
            self.icona = None

    @property
    def attiva(self):
        return self.icona is not None

    def _ascolta_clic(self):
        """pystray conosce solo i clic sull'icona: quello sulla notifica arriva con lo stesso messaggio e un altro codice."""
        gestori = getattr(self.icona, "_message_handlers", None)
        codice = next((k for k, g in (gestori or {}).items() if getattr(g, "__name__", "") == "_on_notify"), None)
        if codice is None:
            return
        prima = gestori[codice]

        def ricevi(wparam, lparam):
            if lparam & 0xFFFF == self.CLIC_NOTIFICA:
                self._clic()
                return 0
            return prima(wparam, lparam)
        gestori[codice] = ricevi

    def notifica(self, titolo, testo, pagina=""):
        """Un clic porta alla pagina dell'ultima notifica: è l'unica che si vede."""
        if not self.icona:
            return False
        self.pagina = pagina
        try:
            self.icona.notify(testo, titolo)
            return True
        except Exception:
            logging.debug("notifica", exc_info=True)
            return False

    def chiudi(self):
        if self.icona:
            try:
                self.icona.stop()
            except Exception:
                pass
            self.icona = None


# --------------------------------------------------------------------------- una sola copia aperta
PORTA = 47671   # diversa da DeviceDesk: i due programmi possono stare aperti insieme
_server = None
_thread_server = None
_stop_server = None


def istanza_unica(mostra, chiudi_installer=None):
    """Gestisce la seconda apertura e il comando locale di chiusura richiesto dall'installer.

    Il comando di chiusura viene inoltrato al thread UI dal chiamante: non esegue Tk dal listener.
    Restituisce False se un'altra copia era già aperta.
    """
    import socket
    import time
    global _server, _thread_server, _stop_server

    def gia_aperto():
        try:
            with socket.create_connection(("127.0.0.1", PORTA), timeout=0.5) as c:
                c.sendall(b"mostra")
            return True
        except OSError:
            return False

    def prenota():
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):   # Windows: nessun altro può prendere la stessa porta
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            s.settimeout(0.5)
            s.bind(("127.0.0.1", PORTA))
            s.listen(2)
            return s
        except OSError:
            s.close()
            return None

    # Più copie aperte insieme (doppio clic ripetuto): una sola prenota la porta, le altre la trovano occupata.
    # Prima si chiudevano solo se la prima era già pronta: ora riprovano per qualche secondo e poi si chiudono.
    _server = None
    for _ in range(20):
        if gia_aperto():
            # Non è un guasto: l'avviatore non deve tornare alla versione precedente.
            from core import segnale_launcher
            segnale_launcher.segnala(segnale_launcher.ISTANZA)
            os._exit(0)
        _server = prenota()
        if _server is not None:
            break
        time.sleep(0.3)
    if _server is None:
        logging.warning("istanza unica: porta %s occupata da un altro programma, continuo comunque", PORTA)
        return True

    server = _server
    _stop_server = threading.Event()

    def ascolta():
        while not _stop_server.is_set():
            try:
                conn, _ = server.accept()
                with conn:
                    comando = conn.recv(64).strip()
                    if _stop_server.is_set():
                        continue
                    if comando == b"mostra":
                        mostra()
                    elif comando == b"esci" and chiudi_installer is not None:
                        chiudi_installer()
            except socket.timeout:
                continue
            except OSError:
                return

    _thread_server = threading.Thread(target=ascolta, daemon=True, name="istanza-unica")
    _thread_server.start()
    return True


def chiudi_istanza():
    global _server, _thread_server, _stop_server
    if _stop_server:
        _stop_server.set()
    if _server:
        try:
            _server.close()
        except OSError:
            pass
        _server = None
    if _thread_server and _thread_server is not threading.current_thread():
        _thread_server.join(timeout=1)
        if _thread_server.is_alive():
            logging.error("Il listener dell'istanza unica non si è arrestato entro 1 secondo.")
            return False
    _thread_server = None
    _stop_server = None
    return True
