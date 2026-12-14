"""Controlla che un .exe sia un'applicazione «a finestra» (nessuna console nera all'avvio)."""
import struct
import sys

GUI, CONSOLE = 2, 3


def sottosistema(percorso):
    with open(percorso, "rb") as f:
        dati = f.read(4096)
    if dati[:2] != b"MZ":
        raise ValueError("non è un eseguibile Windows")
    pe = struct.unpack_from("<I", dati, 0x3C)[0]
    if dati[pe:pe + 4] != b"PE\0\0":
        raise ValueError("intestazione PE non trovata")
    return struct.unpack_from("<H", dati, pe + 24 + 68)[0]


if __name__ == "__main__":
    valore = sottosistema(sys.argv[1])
    print(f"{sys.argv[1]}: sottosistema {valore} ({'finestra' if valore == GUI else 'CONSOLE'})")
    sys.exit(0 if valore == GUI else 1)
