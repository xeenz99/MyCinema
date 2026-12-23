"""Finds locks taken in opposite orders: two requests at the same moment would wait for each other for ever.

Install it before importing `core`. Every lock created there is recorded with the locks already held by the same thread, so
the risk shows up even when the unlucky moment does not happen. A lock is known by the line that creates it."""
import sys
import threading
import traceback
from pathlib import Path

CORE = Path(__file__).resolve().parents[1] / "core"
_veri = threading.Lock, threading.RLock
_miei = threading.local()
archi = {}      # (held, taken) → where it happened the first time


class Blocco:
    def __init__(self, vero, nome):
        self._vero, self.nome = vero, nome

    def acquire(self, blocking=True, timeout=-1):
        tenuti = _miei.__dict__.setdefault("tenuti", [])
        if blocking and timeout < 0 and self.nome not in tenuti:   # a try that gives up cannot stop anything
            for t in dict.fromkeys(tenuti):
                if (t, self.nome) not in archi:
                    archi[t, self.nome] = "".join(traceback.format_stack(sys._getframe(1), 9))
        preso = self._vero.acquire(blocking, timeout)
        if preso:
            tenuti.append(self.nome)
        return preso

    def release(self):
        self._vero.release()
        tenuti = _miei.__dict__.get("tenuti", [])
        if self.nome in tenuti:
            tenuti.reverse()
            tenuti.remove(self.nome)
            tenuti.reverse()

    def __enter__(self):
        return self.acquire()

    def __exit__(self, *_):
        self.release()

    def __getattr__(self, nome):
        return getattr(self._vero, nome)


def installa():
    def fabbrica(vera):
        def crea():
            chiamante = sys._getframe(1)
            file = Path(chiamante.f_code.co_filename)
            return Blocco(vera(), f"{file.stem}:{chiamante.f_lineno}") if file.parent == CORE else vera()
        return crea
    threading.Lock, threading.RLock = map(fabbrica, _veri)


def togli():
    threading.Lock, threading.RLock = _veri


def incroci(grafo=None):
    """Groups of locks that can wait for each other."""
    grafo = archi if grafo is None else grafo
    vicini = {}
    for a, b in list(grafo):
        vicini.setdefault(a, set()).add(b)

    def raggiunge(da):
        visti, coda = set(), [da]
        while coda:
            for n in vicini.get(coda.pop(), ()):
                if n not in visti:
                    visti.add(n)
                    coda.append(n)
        return visti
    arrivi = {n: raggiunge(n) for n in vicini}
    return sorted({tuple(sorted(m for m in arrivi if m in arrivi[n] and n in arrivi[m])) for n in arrivi if n in arrivi[n]})


def racconto():
    righe = []
    for gruppo in incroci():
        righe.append("LOCKS IN OPPOSITE ORDERS: " + ", ".join(gruppo))
        righe += [f"  {a} held, then {b}\n{dove}" for (a, b), dove in archi.items() if a in gruppo and b in gruppo]
    return "\n".join(righe)
