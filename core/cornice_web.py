"""Barra del titolo integrata per la finestra della nuova grafica (pywebview, Windows 10/11).

La finestra resta una normale finestra di Windows (bordi, ombra, Snap, Win+frecce,
ridimensionamento), ma la barra del titolo bianca viene tolta intercettando WM_NCCALCSIZE. La pagina arriva fino
in cima e la parte alta dell'app fa da barra: trascinandola si chiede a Windows di spostare la finestra.
Se qualcosa non va resta la barra di Windows, colorata scura come l'app.
"""
import logging
import threading
import sys

WINDOWS = sys.platform == "win32"
SFONDO = "#07070b"
BORDO = "#1b1b24"

if WINDOWS:
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    dwmapi = ctypes.windll.dwmapi
    LRESULT = ctypes.c_ssize_t
    WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
    user32.CallWindowProcW.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT, wintypes.WPARAM,
                                       wintypes.LPARAM]
    user32.CallWindowProcW.restype = LRESULT
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.SendMessageW.restype = LRESULT
    _SetLong = user32.SetWindowLongPtrW if ctypes.sizeof(ctypes.c_void_p) == 8 else user32.SetWindowLongW
    _GetLong = user32.GetWindowLongPtrW if ctypes.sizeof(ctypes.c_void_p) == 8 else user32.GetWindowLongW
    _SetLong.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
    _SetLong.restype = ctypes.c_void_p
    _GetLong.argtypes = [wintypes.HWND, ctypes.c_int]
    _GetLong.restype = ctypes.c_void_p
    user32.IsZoomed.argtypes = [wintypes.HWND]
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_int, wintypes.UINT]
    user32.GetSystemMetrics.argtypes = [ctypes.c_int]
    user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]

    class WINDOWPLACEMENT(ctypes.Structure):
        _fields_ = [("length", wintypes.UINT), ("flags", wintypes.UINT), ("showCmd", wintypes.UINT),
                    ("ptMinPosition", wintypes.POINT), ("ptMaxPosition", wintypes.POINT),
                    ("rcNormalPosition", wintypes.RECT)]

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                    ("dwFlags", wintypes.DWORD)]

    user32.GetWindowPlacement.argtypes = [wintypes.HWND, ctypes.POINTER(WINDOWPLACEMENT)]
    user32.SetWindowPlacement.argtypes = [wintypes.HWND, ctypes.POINTER(WINDOWPLACEMENT)]
    user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    user32.MonitorFromWindow.restype = wintypes.HMONITOR
    user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MONITORINFO)]

    class NCCALCSIZE_PARAMS(ctypes.Structure):
        _fields_ = [("rgrc", wintypes.RECT * 3), ("lppos", ctypes.c_void_p)]

GWL_WNDPROC, GWL_STYLE = -4, -16
WS_OVERLAPPEDWINDOW = 0x00CF0000
SWP_SCHERMO = 0x0200 | 0x0020   # NOOWNERZORDER | FRAMECHANGED
MONITOR_DEFAULTTONEAREST = 2
WM_NCCALCSIZE, WM_NCLBUTTONDOWN, WM_SYSCOMMAND, WM_CLOSE = 0x0083, 0x00A1, 0x0112, 0x0010
HTCAPTION, HTTOP = 2, 12
SW_MAXIMIZE, SW_MINIMIZE, SW_RESTORE = 3, 6, 9
SWP_FLAGS = 0x0001 | 0x0002 | 0x0004 | 0x0020   # NOSIZE | NOMOVE | NOZORDER | FRAMECHANGED
SM_CYFRAME, SM_CXPADDEDBORDER = 33, 92
DWMWA_USE_IMMERSIVE_DARK_MODE, DWMWA_WINDOW_CORNER_PREFERENCE = 20, 33
DWMWA_BORDER_COLOR, DWMWA_CAPTION_COLOR, DWMWA_TEXT_COLOR = 34, 35, 36
DWMWCP_DONOTROUND, DWMWCP_ROUND = 1, 2
DWMWA_COLOR_NONE = 0xFFFFFFFE


def _colorref(esa):
    e = esa.lstrip("#")
    return int(e[0:2], 16) | (int(e[2:4], 16) << 8) | (int(e[4:6], 16) << 16)


def _imposta_dwm(hwnd, attributi):
    if not WINDOWS:
        return
    for attr, valore in attributi:
        try:
            v = ctypes.c_uint32(valore & 0xFFFFFFFF)
            dwmapi.DwmSetWindowAttribute(wintypes.HWND(hwnd), attr, ctypes.byref(v), ctypes.sizeof(v))
        except Exception:
            pass


def colora(hwnd):
    """Modalità scura, angoli arrotondati, bordo e barra di Windows con i colori dell'app."""
    _imposta_dwm(hwnd, ((DWMWA_USE_IMMERSIVE_DARK_MODE, 1), (DWMWA_WINDOW_CORNER_PREFERENCE, DWMWCP_ROUND),
                        (DWMWA_BORDER_COLOR, _colorref(BORDO)), (DWMWA_CAPTION_COLOR, _colorref(SFONDO)),
                        (DWMWA_TEXT_COLOR, _colorref("#f4f1ee"))))


class Cornice:
    """Toglie la barra del titolo di Windows; i comandi (sposta, riduci, ingrandisci, chiudi) arrivano dalla pagina."""

    def __init__(self, hwnd):
        self.hwnd = hwnd
        self.attiva = False
        colora(hwnd)
        try:
            self._vecchia = _GetLong(hwnd, GWL_WNDPROC)
            self._proc = WNDPROC(self._wndproc)   # va tenuta in vita: Windows la richiama
            _SetLong(hwnd, GWL_WNDPROC, ctypes.cast(self._proc, ctypes.c_void_p))
            user32.SetWindowPos(hwnd, None, 0, 0, 0, 0, SWP_FLAGS)
            self.attiva = True
        except Exception:
            logging.exception("barra integrata: resta quella di Windows")

    def _wndproc(self, hwnd, msg, wparam, lparam):
        try:
            if msg == WM_NCCALCSIZE and wparam:
                # A schermo intero l'intera finestra coincide con l'area client: nessuno spazio superiore
                # nemmeno se la finestra era ingrandita (IsZoomed resta vero togliendo WS_OVERLAPPEDWINDOW).
                if getattr(self, "_pieno", None) is not None:
                    return 0
                p = ctypes.cast(lparam, ctypes.POINTER(NCCALCSIZE_PARAMS)).contents
                sopra = p.rgrc[0].top
                ris = user32.CallWindowProcW(self._vecchia, hwnd, msg, wparam, lparam)
                p.rgrc[0].top = sopra   # tengo i bordi, tolgo solo la barra del titolo
                if user32.IsZoomed(hwnd):   # da ingrandita la finestra sborda di qualche pixel in alto
                    p.rgrc[0].top += user32.GetSystemMetrics(SM_CYFRAME) + user32.GetSystemMetrics(SM_CXPADDEDBORDER)
                return ris
        except Exception:
            pass
        return user32.CallWindowProcW(self._vecchia, hwnd, msg, wparam, lparam)

    # ------------------------------------------------------------------ comandi
    def _punto(self):
        pt = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        return (pt.y << 16) | (pt.x & 0xFFFF)

    def trascina(self, bordo_alto=False, punto=None):
        """Avvia il trascinamento usando il punto catturato all'inizio del gesto."""
        user32.ReleaseCapture()
        user32.PostMessageW(self.hwnd, WM_NCLBUTTONDOWN, HTTOP if bordo_alto else HTCAPTION,
                            self._punto() if punto is None else punto)

    def ingrandita(self):
        return bool(user32.IsZoomed(self.hwnd))

    def riduci(self):
        user32.ShowWindow(self.hwnd, SW_MINIMIZE)

    def ingrandisci(self):
        user32.ShowWindow(self.hwnd, SW_RESTORE if self.ingrandita() else SW_MAXIMIZE)
        return not self.ingrandita()

    def chiudi(self):
        user32.PostMessageW(self.hwnd, WM_CLOSE, 0, 0)

    def schermo_intero(self, si):
        """Schermo intero vero (il video copre tutto il monitor, barra di Windows compresa): tolgo bordi e
        barra e porto la finestra alle misure del monitor; all'uscita torna com'era (anche se era ingrandita)."""
        pieno = getattr(self, "_pieno", None)
        if si and pieno is None:
            stile = int(_GetLong(self.hwnd, GWL_STYLE) or 0)
            posto = WINDOWPLACEMENT()
            posto.length = ctypes.sizeof(WINDOWPLACEMENT)
            user32.GetWindowPlacement(self.hwnd, ctypes.byref(posto))
            info = MONITORINFO()
            info.cbSize = ctypes.sizeof(MONITORINFO)
            user32.GetMonitorInfoW(user32.MonitorFromWindow(self.hwnd, MONITOR_DEFAULTTONEAREST), ctypes.byref(info))
            self._pieno = (stile, posto)
            _SetLong(self.hwnd, GWL_STYLE, stile & ~WS_OVERLAPPEDWINDOW)
            _imposta_dwm(self.hwnd, ((DWMWA_WINDOW_CORNER_PREFERENCE, DWMWCP_DONOTROUND),
                                     (DWMWA_BORDER_COLOR, DWMWA_COLOR_NONE)))
            r = info.rcMonitor
            user32.SetWindowPos(self.hwnd, None, r.left, r.top, r.right - r.left, r.bottom - r.top, SWP_SCHERMO)
        elif not si and pieno is not None:
            stile, posto = pieno
            self._pieno = None
            _SetLong(self.hwnd, GWL_STYLE, stile)
            colora(self.hwnd)
            user32.SetWindowPlacement(self.hwnd, ctypes.byref(posto))
            user32.SetWindowPos(self.hwnd, None, 0, 0, 0, 0, SWP_FLAGS)
        return getattr(self, "_pieno", None) is not None


class ApiFinestra:
    """Quello che la pagina può chiedere alla finestra (window.pywebview.api.*)."""

    def __init__(self):
        self._cornice = None
        self._ui = None   # esegue una funzione nel thread della finestra (lì il trascinamento è affidabile)

    def _nel_thread(self, fn, saltato=lambda: None):
        """fn(cornice): se nel frattempo la finestra è stata sostituita, il comando non vale più per nessuna."""
        cornice = self._cornice

        def lavoro():
            if self._cornice is cornice:
                return fn(cornice)
            return saltato()
        if self._ui:
            try:
                return self._ui(lavoro)
            except Exception:
                pass
        return lavoro()
    def integrata(self):
        return bool(self._cornice and self._cornice.attiva)

    def trascina(self):
        if self._cornice:
            # Catturo il punto prima di accodare il comando al thread WinForms:
            # altrimenti il cursore può essersi già mosso quando il comando parte.
            punto = self._cornice._punto()
            self._nel_thread(lambda c: c.trascina(punto=punto))

    def bordo_alto(self):
        if self._cornice and not self._cornice.ingrandita():
            punto = self._cornice._punto()
            self._nel_thread(lambda c: c.trascina(bordo_alto=True, punto=punto))

    def riduci(self):
        if self._cornice:
            self._cornice.riduci()

    def ingrandisci(self):
        if self._cornice:
            self._cornice.ingrandisci()
        return self.ingrandita()

    def ingrandita(self):
        return bool(self._cornice and self._cornice.ingrandita())

    def chiudi(self):
        if self._cornice:
            self._cornice.chiudi()

    def schermo_intero(self, si):
        """Entra o esce dallo schermo intero nel thread della finestra e aspetta che sia fatto (al massimo 3 s):
        il thread della finestra esegue in modo asincrono e non restituisce valori."""
        if not self._cornice:
            return False
        fatto = threading.Event()

        def lavoro(cornice):
            try:
                cornice.schermo_intero(bool(si))
            except Exception:
                logging.exception("schermo intero della finestra")
            finally:
                fatto.set()
        self._nel_thread(lavoro, fatto.set)
        fatto.wait(3)
        return self.schermo_intero_stato()

    def schermo_intero_stato(self):
        return bool(self._cornice and getattr(self._cornice, "_pieno", None) is not None)


def hwnd_finestra(w, titolo):
    """La finestra di Windows dietro la finestra di pywebview."""
    try:
        return int(w.native.Handle.ToInt64())
    except Exception:
        pass
    if not WINDOWS:
        return None
    import os
    trovata = []
    pid = os.getpid()

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def ogni(h, _):
        p = wintypes.DWORD()
        user32.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(h):
            buf = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(h, buf, 256)
            if buf.value == titolo:
                trovata.append(h)
                return False
        return True
    user32.EnumWindows(ogni, 0)
    return trovata[0] if trovata else None
