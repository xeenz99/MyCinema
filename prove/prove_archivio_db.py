"""Prove dedicate al controllo non distruttivo dell'archivio SQLite."""

import os
import sys
import tempfile

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(QUI))
os.environ.setdefault("LOCALAPPDATA", tempfile.mkdtemp(prefix="mycinema_sqlite_prova_"))

from core import archivio_db  # noqa: E402


def main():
    percorso = os.path.join(tempfile.mkdtemp(), "prova.db")
    archivio_db._file = lambda: percorso
    archivio_db._aperti.clear()
    archivio_db._tabelle.clear()

    archivio = archivio_db.archivio("integrita")
    archivio["voce"] = {"titolo": "Prova", "valori": [1, 2, 3]}
    assert archivio.salva() == 1

    esito = archivio_db.verifica_integrita()
    assert esito == {"ok": True, "dettagli": ["ok"]}, esito
    assert archivio["voce"]["valori"] == [1, 2, 3]
    print("OK integrità SQLite:", esito)
    print("OK lettura dei dati dopo il controllo")


if __name__ == "__main__":
    main()
