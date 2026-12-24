"""Un programma tiene aperto un file? Lo si chiede a Windows (Restart Manager) senza aprirlo né disturbare chi lo usa."""
import os


def aperto(percorso):
    """True, False, oppure None se non si può sapere."""
    if os.name != "nt":
        return None
    try:
        import ctypes as c
        from ctypes import wintypes as w
        rm = c.WinDLL("rstrtmgr")
        rm.RmStartSession.argtypes = [c.POINTER(w.DWORD), w.DWORD, w.LPWSTR]
        rm.RmRegisterResources.argtypes = [w.DWORD, w.UINT, c.POINTER(w.LPCWSTR), w.UINT, w.LPVOID, w.UINT, w.LPVOID]
        rm.RmGetList.argtypes = [w.DWORD, c.POINTER(w.UINT), c.POINTER(w.UINT), w.LPVOID, c.POINTER(w.DWORD)]
        rm.RmEndSession.argtypes = [w.DWORD]
        sessione, chiave = w.DWORD(), c.create_unicode_buffer(33)
        if rm.RmStartSession(c.byref(sessione), 0, chiave):
            return None
        try:
            if rm.RmRegisterResources(sessione, 1, (w.LPCWSTR * 1)(os.path.abspath(percorso)), 0, None, 0, None):
                return None
            servono, quanti, motivo = w.UINT(), w.UINT(0), w.DWORD()
            esito = rm.RmGetList(sessione, c.byref(servono), c.byref(quanti), None, c.byref(motivo))
            return True if esito == 234 else servono.value > 0 if esito == 0 else None   # 234: ce ne sono
        finally:
            rm.RmEndSession(sessione)
    except (OSError, AttributeError, ValueError):
        return None
