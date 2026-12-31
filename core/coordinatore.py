"""Un lavoro pesante alla volta.

Heavy workers use lavoro() for exclusive admission and ownership until exit.
occupato() is only an advisory preflight for scheduling.
"""
import contextlib
import threading

from core import attivita

# i lavori che pesano su disco e rete (il testo con cui si annunciano in «Cosa sta facendo»)
PESANTI = attivita.PESANTI
VELOCITA_TELEFONO = 3 * 1024 * 1024   # copia sul telefono mentre guardi (byte/s): lascia banda al video


def basso_regime():
    """Mentre guardi i lavori continuano piano (True) oppure si fermano (False)."""
    from core import impostazioni
    return impostazioni.carica().get("mentre_guardi", "basso") != "pausa"


def limite_telefono(app):
    """Velocità massima della copia sul telefono adesso (None = piena)."""
    return VELOCITA_TELEFONO if getattr(app, "guardando", False) else None


OGNI_GIOCO_S = 2          # how often a running job looks at the screen
CODA_GIOCO_S = 2 * 60     # a loading screen or a glance at the desktop is still the same game
_gioco = {"prossimo": 0.0, "fino": 0.0}


def in_gioco(app):
    """A full-screen game (or video of another program) on this PC.

    The guardian of compiti looks once a minute: too late for a job already running when the game starts. Whoever is
    about to work asks here, and the screen is read at most every two seconds; with no work nobody asks."""
    import time
    if app is None:
        return False
    if getattr(app, "gioco", False):
        return True
    ora = time.monotonic()
    if ora >= _gioco["prossimo"]:
        _gioco["prossimo"] = ora + OGNI_GIOCO_S
        try:
            from core import pc
            if pc.schermo_intero_attivo():
                _gioco["fino"] = ora + CODA_GIOCO_S
        except Exception:
            pass
    return ora < _gioco["fino"]


def nome_gioco():
    """The program seen full screen, to say it in «Cosa sta facendo»."""
    from core import pc
    return "" if pc._ultimo == "?" else pc._ultimo


VELOCITA_BACKUP = 8 * 1024 * 1024   # backup chiesto da te mentre guardi o giochi (byte/s)


def limite_backup(app):
    """Velocità massima del backup adesso (None = piena): si adatta se cominci o smetti di guardare."""
    if not (getattr(app, "guardando", False) or in_gioco(app)):
        return None
    from core import peso
    return min(VELOCITA_BACKUP, 1024 * 1024) if peso.in_affanno() else VELOCITA_BACKUP


BLOCCATO_DOPO_S = 90 * 60   # diagnostic threshold, never an ownership timeout
_prenotazione = threading.Lock()
_titolare = None
_segnalati = set()


def lavori_pesanti():
    """I lavori pesanti in corso. Uno fermo da più di 90 minuti (per esempio un backup bloccato sul disco)
    is omitted from this progress view only; admission never assumes it has terminated."""
    import logging
    import time
    ora = time.time()
    monotono = time.monotonic()
    out = []
    for v in attivita.adesso()[0]:
        if not v["testo"].startswith(PESANTI):
            continue
        inattivo = (monotono - v["ultimo_progresso"] if "ultimo_progresso" in v
                    else ora - v.get("inizio", ora))
        if inattivo > BLOCCATO_DOPO_S:
            if (v["testo"], v["inizio"]) not in _segnalati:
                _segnalati.add((v["testo"], v["inizio"]))
                logging.warning("«%s» non segnala progressi da %d min: probabilmente bloccato; verificare la conclusione del lavoro",
                                v["testo"], inattivo // 60)
            continue
        out.append(v["testo"])
    return out


def occupato(app=None, ignora=""):
    """Perché adesso non conviene far partire un lavoro pesante ("" se è libero).
    ignora: l'inizio del testo del lavoro che sta chiedendo (per non bloccarsi da solo)."""
    with _prenotazione:
        if _titolare is not None:
            return _titolare
        return _motivo(app, ignora)


def _motivo(app, ignora, manuale=False):
    if not manuale and app is not None and getattr(app, "guardando", False) and (
            ignora.startswith(("Aggiornamento", "Raccolta: annullamento")) or not basso_regime()):
        return "stai guardando qualcosa"
    # gioco a schermo intero: Raccolta e telefono continuano piano (modalità sfondo di Windows), il resto
    # (backup, sigle, aggiornamenti) aspetta che hai finito
    if not manuale and app is not None and in_gioco(app) and not ignora.startswith(("Raccolta", "Telefono")):
        return "c'è un gioco a schermo intero"
    for testo in lavori_pesanti():
        if not (ignora and testo.startswith(ignora)):
            return testo
    if not ignora.startswith("Raccolta"):
        try:
            from core import raccolta
            if raccolta.in_corso():
                return "Raccolta in corso"
        except Exception:
            pass
    return ""


def _quanto_manca(motivo):
    """« (ancora circa 3 min)» se il lavoro in corso dice a che punto è, altrimenti niente: mai una stima inventata."""
    import time
    if motivo == "stai guardando qualcosa":
        return " (si sblocca 5 minuti dopo la fine)"
    for v in attivita.adesso()[0]:
        f = v.get("frazione")
        if v["testo"] == motivo and f and 0.05 <= f < 1:
            return f" (ancora circa {attivita.durata(max(1, (time.time() - v['inizio']) * (1 - f) / f))})"
    return ""


class Occupato(OSError):
    """Admission refused; the operation did not start."""


@contextlib.contextmanager
def lavoro(testo, app=None, stop=None, manuale=False):
    """Atomically admit one heavy operation; release only on worker exit.

    Call in the executing worker, not before scheduling it. No waiting with
    a UI lock held and no same-label or inactivity-based ownership bypass.
    manuale: the user asked for it now, so playback or a game is not a reason
    to refuse; the caller must limit its own speed. Exclusivity still applies.
    """
    global _titolare
    with _prenotazione:
        if stop is not None and stop.is_set():
            raise InterruptedError("Lavoro interrotto")
        motivo = _titolare or _motivo(app, testo, manuale)
        if not motivo:
            # Also respect any legacy activity registration, including stale
            # entries; lack of progress does not prove that I/O has stopped.
            motivo = next((v["testo"] for v in attivita.adesso()[0]
                           if v["testo"].startswith(PESANTI)), "")
        if motivo:
            raise Occupato("Riprova più tardi: " + motivo + _quanto_manca(motivo))
        _titolare = testo
    try:
        if stop is not None and stop.is_set():
            raise InterruptedError("Lavoro interrotto")
        with attivita.lavoro(testo) as i:
            yield i
    finally:
        with _prenotazione:
            _titolare = None


def assente(minuti):
    """True se nessuno tocca mouse e tastiera di questo PC da almeno `minuti` minuti."""
    try:
        from core import pc
        return pc.secondi_inattivo() >= minuti * 60
    except Exception:
        return False


def _disco_windows(percorso):
    """Nome psutil del disco fisico del volume locale; None se non identificabile."""
    import os
    if os.name != "nt":
        return None
    try:
        import ctypes as c
        from ctypes import wintypes as w
        k = c.WinDLL("kernel32", use_last_error=True)
        p = os.path.abspath(percorso)
        while not os.path.exists(p):
            padre = os.path.dirname(p)
            if padre == p:
                return None
            p = padre
        radice, volume = c.create_unicode_buffer(32768), c.create_unicode_buffer(128)
        k.GetVolumePathNameW.argtypes = [w.LPCWSTR, w.LPWSTR, w.DWORD]
        k.GetVolumeNameForVolumeMountPointW.argtypes = [w.LPCWSTR, w.LPWSTR, w.DWORD]
        if not k.GetVolumePathNameW(p, radice, len(radice)):
            return None
        if not k.GetVolumeNameForVolumeMountPointW(radice.value, volume, len(volume)):
            return None
        k.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
        k.CreateFileW.restype = w.HANDLE
        k.CloseHandle.argtypes = [w.HANDLE]
        k.DeviceIoControl.argtypes = [w.HANDLE, w.DWORD, w.LPVOID, w.DWORD,
                                      w.LPVOID, w.DWORD, c.POINTER(w.DWORD), w.LPVOID]

        class Estensione(c.Structure):
            _fields_ = [("disco", w.DWORD), ("inizio", c.c_longlong), ("lunghezza", c.c_longlong)]

        class Estensioni(c.Structure):
            _fields_ = [("numero", w.DWORD), ("estensione", Estensione)]

        # IOCTL_VOLUME_GET_VOLUME_DISK_EXTENTS; nessun accesso in scrittura né elevazione.
        h = k.CreateFileW(volume.value.rstrip("\\"), 0, 7, None, 3, 0, None)
        if h is None or h == c.c_void_p(-1).value:
            return None
        try:
            dati, ricevuti = Estensioni(), w.DWORD()
            if (k.DeviceIoControl(h, 0x00560000, None, 0, c.byref(dati), c.sizeof(dati),
                                  c.byref(ricevuti), None)
                    and ricevuti.value >= c.sizeof(dati) and dati.numero == 1):
                return f"physicaldrive{dati.estensione.disco}"
        finally:
            k.CloseHandle(h)
    except (OSError, ValueError, AttributeError):
        pass
    return None


def _contatori_dischi():
    try:
        import psutil
    except ImportError:
        return {}
    try:
        return {k.lower(): v for k, v in (psutil.disk_io_counters(perdisk=True, nowrap=False) or {}).items()}
    except (psutil.Error, OSError, RuntimeError, NotImplementedError, ValueError):
        return {}


def _pressione_cpu():
    """Non-blocking system CPU sample; unknown sensors never count as idle."""
    try:
        import psutil
    except ImportError:
        return None
    try:
        valore = psutil.cpu_percent(interval=None)
        return valore / 100 if 0 <= valore <= 100 else None
    except (psutil.Error, OSError, RuntimeError, ValueError, NotImplementedError):
        return None


def _visione_diretta(app):
    """Reuse the active player/session registry, not a network or disk probe."""
    if app is None:
        return False
    if getattr(app, "guardando", False):
        return True
    if getattr(app, "ui", None) is None:
        return False
    from core import compiti
    return compiti.in_visione_ovunque(app)


class _SegnaleVisione:
    """Sample live sessions only while a worker is doing work, at most twice/s."""
    def __init__(self, app):
        self.app = app
        self.prossimo = None
        self.attiva = False

    def leggi(self, ora):
        # The existing guardian grace remains authoritative and immediate.
        if getattr(self.app, "guardando", False):
            return True
        if self.prossimo is None or ora >= self.prossimo:
            self.attiva = _visione_diretta(self.app)
            self.prossimo = ora + .5
        return self.attiva


class RitmoRaccolta:
    """Regolazione per blocco senza limite fisso di byte/s.

    Il tempo I/O misurato è un indicatore di pressione, non una misura esatta
    della saturazione (cache, I/O sovrapposti). Stima la parte non spiegata
    dai byte del nostro lavoro; in riproduzione lascia più margine.
    """
    BLOCCO_MAX = 8 * 1024 * 1024
    BLOCCO_MIN = 256 * 1024
    ATTESA_AFFANNO = 0.125

    def __init__(self, da, a, app, stop=None):
        import time
        self.app, self.stop = app, stop
        self.da, self.a = _disco_windows(da), _disco_windows(a)
        self.dischi = {d for d in (self.da, self.a) if d is not None}
        self.propri = {d: [0, 0] for d in self.dischi}
        self.ora = time.monotonic
        self.dormi = time.sleep
        self.ultimo = self.ora()
        self.campione = _contatori_dischi() if self.dischi else {}
        self.pressione, self.altri, self.completo = None, False, False
        self._pausa = False
        self._prossima_preferenza = 0
        self.cpu = None
        self._prossimo_cpu = 0
        self.affanno = False
        self._visione = _SegnaleVisione(app)

    def _attendi(self, secondi):
        if self.stop is not None:
            return not self.stop.wait(secondi)
        self.dormi(secondi)
        return True

    def _priorita(self):
        return self.affanno or self._visione.leggi(self.ora()) or in_gioco(self.app)

    def prima(self):
        from core import peso
        attivita.sfondo(bool(in_gioco(self.app)))
        # An explicitly selected pause remains a user preference. Adaptive mode
        # does not wait in a loop for the player to become idle.
        while self.stop is None or not self.stop.is_set():
            if not self._visione.leggi(self.ora()):
                self._prossima_preferenza = 0
                self._pausa = False
                break
            if self.ora() >= self._prossima_preferenza:
                self._pausa = not basso_regime()
                self._prossima_preferenza = self.ora() + 0.5
            if not self._pausa:
                break
            if not self._attendi(0.25):
                return False
        if self.stop is not None and self.stop.is_set():
            return False
        self.affanno = peso.in_affanno()
        ora = self.ora()
        if self._priorita() and ora >= self._prossimo_cpu:
            self.cpu = _pressione_cpu()
            self._prossimo_cpu = ora + 1
        elif not self._priorita():
            self.cpu = None
            self._prossimo_cpu = 0
        # Give the reader a bounded head start, then permit a small I/O block
        # even when pressure persists. Never defer the entire transfer on this signal.
        return not self.affanno or self._attendi(self.ATTESA_AFFANNO)

    def dimensione_blocco(self):
        """Limit uninterrupted I/O length; keep a positive block under pressure."""
        if self.affanno:
            return self.BLOCCO_MIN
        if self._priorita():
            if (self.pressione is not None and self.pressione >= .8) or (self.cpu is not None and self.cpu >= .85):
                return 512 * 1024
            if not self.completo or self.pressione is None or self.cpu is None or self.pressione >= .55 or self.cpu >= .7:
                return 2 * 1024 * 1024
            return 4 * 1024 * 1024
        return self.BLOCCO_MAX

    def _misura(self, ora):
        trascorso = ora - self.ultimo
        if trascorso < 0.5 or not self.dischi:
            return
        nuovo = _contatori_dischi()
        pressioni = []
        altri = False
        for d in self.dischi:
            x, y = self.campione.get(d), nuovo.get(d)
            if x is None or y is None:
                continue
            try:
                letti = y.read_bytes - x.read_bytes
                scritti = y.write_bytes - x.write_bytes
                tempo = (y.read_time - x.read_time) + (y.write_time - x.write_time)
                if min(letti, scritti, tempo) < 0 or (tempo == 0 and letti + scritti > 0):
                    continue
                esterno = max(0, letti - self.propri[d][0]) + max(0, scritti - self.propri[d][1])
                pressione = min(1.0, tempo / (1000 * trascorso))
                pressioni.append(pressione)
                # Cache e scritture differite possono spostare i contatori: è una stima prudente.
                if pressione >= 0.75 and esterno > (letti + scritti) * 0.1:
                    altri = True
            except (AttributeError, TypeError):
                continue
        self.pressione = max(pressioni) if pressioni else None
        self.completo = bool(len(pressioni) == len(self.dischi) and self.da and self.a)
        self.altri = altri
        self.campione, self.ultimo = nuovo, ora
        self.propri = {d: [0, 0] for d in self.dischi}

    def dopo(self, letti_da, letti_a, scritti_a, durata):
        if self.da in self.propri:
            self.propri[self.da][0] += letti_da
        if self.a in self.propri:
            self.propri[self.a][0] += letti_a
            self.propri[self.a][1] += scritti_a
        self._misura(self.ora())
        priorita = self._priorita()
        if self.pressione is None or (priorita and not self.completo):
            # Telemetria non disponibile: priorità OS e cessione proporzionale solo durante la visione/gioco.
            quota = 1 if priorita else 0
        elif priorita:
            quota = max(0, (self.pressione - 0.5) / 0.5)
        elif self.altri:
            quota = max(0, (self.pressione - 0.75) / 0.25)
        else:
            quota = 0
        if priorita and self.cpu is not None:
            quota = max(quota, max(0, (self.cpu - .70) / .30))
        if quota:
            self._attendi(min(0.25, max(0, durata) * quota))


class RitmoAnalisi:
    """Shared, positive background budget for media inspection and thumbnails.

    Long packet reads reuse block-level disk/CPU feedback. Decoder invocations
    get a finite input rate while watching; an already running child changes
    Windows I/O priority without being suspended or restarted.
    """
    def __init__(self, stop, guardando=False, *, app=None):
        self.stop, self.guardando, self.gioco = stop, guardando, False
        self.app = app
        self._visione = _SegnaleVisione(app)

    def blocchi(self, percorso):
        return RitmoRaccolta(percorso, percorso, self, self.stop)

    def pressione(self):
        import time
        from core import peso
        return (self.guardando or self._visione.leggi(time.monotonic())
                or in_gioco(self.app) or peso.in_affanno())

    def comando(self, comando):
        # Only FFmpeg inputs (not ffprobe). Never alter the playback command.
        from core import peso
        cmd = list(comando)
        if "-i" in cmd and self.pressione():
            carico = _pressione_cpu()
            alto = peso.in_affanno() or carico is None or carico >= .8
            if "-threads" in cmd:
                i = cmd.index("-threads") + 1
                cmd[i] = str(min(int(cmd[i]), 1 if alto else 2))
            cmd[cmd.index("-i"):cmd.index("-i")] = ["-readrate", "4" if alto else "12"]
        return cmd

    @staticmethod
    def priorita_processo(p, bassa):
        import os
        if os.name != "nt":
            return
        try:
            import psutil
        except ImportError:
            return
        try:
            processo = psutil.Process(p.pid)
            # LOW (not VERYLOW) during contention: the worker keeps progressing.
            processo.ionice(psutil.IOPRIO_LOW if bassa else psutil.IOPRIO_NORMAL)
        except (psutil.Error, OSError, AttributeError, NotImplementedError, ValueError):
            pass  # Below-normal CPU priority remains the portable Windows fallback.


@contextlib.contextmanager
def sorveglia_analisi(p, stop=None, ritmo=None):
    """Cancel/reap on explicit stop; change I/O priority on playback transitions."""
    fine = threading.Event()

    def sorveglia():
        precedente = None
        while not fine.is_set():
            if p.poll() is not None:
                return
            if stop is not None and stop.is_set():
                try:
                    p.kill()
                except ProcessLookupError:
                    pass
                return
            if ritmo is not None:
                bassa = ritmo.pressione()
                if bassa != precedente:
                    ritmo.priorita_processo(p, bassa)
                    precedente = bassa
            if fine.wait(.5):
                return

    t = threading.Thread(target=sorveglia, daemon=True, name="analisi-sorveglia")
    t.start()
    try:
        yield
    finally:
        fine.set()
        t.join(1)
        if p.poll() is None:
            try:
                p.kill()
            except ProcessLookupError:
                pass
        p.wait()
