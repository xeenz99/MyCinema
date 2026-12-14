"""Analisi in sola lettura dello spazio occupato dalla libreria multimediale."""
import heapq
import os
import shutil
import stat


def analizza(cartella, avanzamento=None, ferma=None, limite_file=10):
    """Misura cartelle e file più grandi senza modificare i contenuti.

    I percorsi restituiti sono relativi alla libreria. Le cartelle simboliche non vengono seguite.
    """
    if not cartella or not os.path.isdir(cartella):
        return {"errore": "Cartella della libreria non disponibile.", "file_analizzati": 0,
                "totale_byte": 0, "cartelle": [], "file_grandi": [], "disco": None, "errori": 0}
    limite_file = max(1, min(int(limite_file), 50))
    dimensioni = {}
    grandi = []
    totale = file_analizzati = errori = 0
    interrotta = False

    def errore(_):
        nonlocal errori
        errori += 1

    for radice, dirs, nomi in os.walk(cartella, topdown=True, followlinks=False, onerror=errore):
        dirs[:] = sorted(d for d in dirs if not os.path.islink(os.path.join(radice, d)))
        for nome in sorted(nomi):
            if ferma and ferma():
                interrotta = True
                break
            percorso = os.path.join(radice, nome)
            try:
                info = os.stat(percorso, follow_symlinks=False)
                if not stat.S_ISREG(info.st_mode):
                    continue
                byte = info.st_size
            except OSError:
                errori += 1
                continue
            relativo = os.path.relpath(percorso, cartella)
            parti = relativo.split(os.sep)
            categoria = parti[0] if len(parti) > 1 else "File nella cartella principale"
            dimensioni[categoria] = dimensioni.get(categoria, 0) + byte
            totale += byte
            file_analizzati += 1
            elemento = (byte, relativo)
            if len(grandi) < limite_file:
                heapq.heappush(grandi, elemento)
            elif elemento > grandi[0]:
                heapq.heapreplace(grandi, elemento)
            if avanzamento and file_analizzati % 250 == 0:
                avanzamento(file_analizzati)
        if interrotta:
            break

    try:
        uso = shutil.disk_usage(cartella)
        disco = {"totale": uso.total, "libero": uso.free, "usato": uso.used}
    except OSError:
        disco = None
        errori += 1
    return {"file_analizzati": file_analizzati, "totale_byte": totale,
            "cartelle": [{"nome": n, "byte": b} for n, b in
                         sorted(dimensioni.items(), key=lambda x: (-x[1], x[0].lower()))],
            "file_grandi": [{"nome": os.path.basename(p), "percorso": p, "byte": b}
                            for b, p in sorted(grandi, reverse=True)],
            "disco": disco, "errori": errori, "interrotta": interrotta}
