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

    # Un errore di serializzazione non deve lasciare una transazione parziale
    # aperta, che potrebbe essere confermata da un salvataggio successivo.
    archivio["valida"] = {"ok": True}
    archivio["non_serializzabile"] = object()
    try:
        archivio.salva()
    except TypeError:
        pass
    else:
        raise AssertionError("Il valore non serializzabile doveva essere rifiutato")

    connessione = archivio_db._connessione()
    assert not connessione.in_transaction, "La transazione SQLite è rimasta aperta"
    assert connessione.execute(
        f"SELECT 1 FROM {archivio.tab} WHERE k = ?", ("valida",)
    ).fetchone() is None, "È rimasta una scrittura parziale dopo il rollback"

    del archivio["non_serializzabile"]
    assert archivio.salva() == 1
    assert archivio["valida"] == {"ok": True}
    assert archivio_db.verifica_integrita()["ok"] is True

    print("OK integrità SQLite:", esito)
    print("OK lettura dei dati dopo il controllo")
    print("OK rollback delle scritture parziali")


if __name__ == "__main__":
    main()
