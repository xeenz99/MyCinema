"""Il telefono collegato con il cavo USB: gli scaricamenti scelti nell'app passano da lì invece che dal Wi-Fi.

Niente copie di file da qui: ADB apre sul telefono una porta che porta al server di MyCinema, e l'app scarica come sempre."""
import hashlib
import hmac
import logging
import re
import threading

from core import android, ciclo_vita, impostazioni

PORTA = 47673   # sul telefono, visibile solo da lì
APP = "it.mycinema.app"
OGNI_S = 8
_stato = {"stato": "spento", "nome": ""}
_blocco = threading.Lock()


def attivo():
    return impostazioni.carica().get("cavo_telefono") is True


def stato():
    with _blocco:
        return dict(_stato)


def _metti(nuovo, nome=""):
    with _blocco:
        _stato.update(stato=nuovo, nome=nome)


def prova(impronte, n, chi):
    """L'app non manda la sua sessione prima di sapere che dall'altra parte c'è il PC: qui si dimostra di conoscerla già."""
    if not re.fullmatch(r"[0-9a-f]{32}", n or "") or not re.fullmatch(r"[0-9a-f]{32}", chi or ""):
        return ""
    for k in impronte:
        if hmac.compare_digest(hmac.new(k.encode(), f"app:{n}".encode(), hashlib.sha256).hexdigest()[:32], chi):
            return hmac.new(k.encode(), f"pc:{n}".encode(), hashlib.sha256).hexdigest()
    return ""


class Cavo:
    def __init__(self, porta_server):
        self.porta_server = porta_server
        self.pronti = set()

    def giro(self, stop=None):
        """Apre la strada ai telefoni attaccati ora. Con la scelta spenta la richiude."""
        if not attivo():
            for s in self.pronti:
                self._prova_adb("reverse", "--remove", f"tcp:{PORTA}", seriale=s, stop=stop)
            self.pronti = set()
            return _metti("spento")
        if not android.percorso_adb():
            return _metti("programmi")
        lista = [d for d in android.dispositivi(stop=stop) if not android.e_wifi(d["seriale"])]
        buoni = [d for d in lista if d["stato"] == "device"]
        self.pronti &= {d["seriale"] for d in buoni}
        for d in buoni:
            s = d["seriale"]
            if s in self.pronti and f"tcp:{PORTA}" in self._prova_adb("reverse", "--list", seriale=s, stop=stop):
                continue
            self.pronti.discard(s)
            self._prova_adb("reverse", f"tcp:{PORTA}", f"tcp:{self.porta_server}", seriale=s, stop=stop)
            if f"tcp:{PORTA}" not in self._prova_adb("reverse", "--list", seriale=s, stop=stop):
                continue
            self.pronti.add(s)
            # L'app sposta sul cavo ciò che aspetta, anche se è chiusa. Il ricevitore accetta solo chi arriva da qui.
            self._prova_adb("shell", f"am broadcast -n {APP}/.CavoCollegato", seriale=s, stop=stop)
        if self.pronti:
            return _metti("pronto", next(d["modello"] for d in buoni if d["seriale"] in self.pronti))
        return _metti("autorizza" if any(d["stato"] == "unauthorized" for d in lista) else "nessuno")

    @staticmethod
    def _prova_adb(*args, seriale, stop):
        try:
            return android.adb(*args, seriale=seriale, timeout=10, stop=stop) or ""
        except InterruptedError:
            raise
        except Exception:   # noqa: BLE001 - staccato a metà: ci riprova il giro dopo
            logging.debug("cavo", exc_info=True)
            return ""


def avvia(app, porta_server):
    """Un giro ogni pochi secondi, solo con la scelta accesa."""
    stop = app._chiusura
    c = Cavo(porta_server)

    def ciclo():
        while not stop.is_set():
            try:
                if attivo() or c.pronti:
                    c.giro(stop)
                else:
                    _metti("spento")
            except InterruptedError:
                return
            except Exception:
                logging.exception("cavo del telefono")
            stop.wait(OGNI_S)
    return ciclo_vita.avvia_thread(app, stop, ciclo, nome="cavo")
