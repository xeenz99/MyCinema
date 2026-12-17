"""Prove dedicate al controllo non distruttivo dell'archivio SQLite."""

import json
import os
import sqlite3
import sys
import tempfile
import threading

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
    assert archivio.salva() == 2
    assert archivio["valida"] == {"ok": True}
    assert archivio_db.verifica_integrita()["ok"] is True

    # La cache in RAM resta limitata anche con molte letture senza salvataggi.
    archivio_db._connessione().executemany(
        f"INSERT OR REPLACE INTO {archivio.tab} (k, v) VALUES (?, ?)",
        ((f"voce-{i}", '{"n": 1}') for i in range(archivio_db.MAX_VOCI_MEMORIA + 2)),
    )
    archivio._letti.clear()
    for i in range(archivio_db.MAX_VOCI_MEMORIA + 2):
        archivio[f"voce-{i}"]
    assert len(archivio._letti) == archivio_db.MAX_VOCI_MEMORIA
    assert "voce-0" not in archivio._letti
    archivio["voce-1"]  # il recupero aggiorna la priorità LRU
    assert "voce-1" in archivio._letti
    assert "voce-2" not in archivio._letti
    assert archivio_db.verifica_integrita()["ok"] is True

    # Il salvataggio centralizzato deve svuotare tutte le cache aperte.
    altra = archivio_db.archivio("seconda_cache")
    archivio["pendente"] = {"valore": 7}
    altra["pendente"] = {"valore": 9}
    esito_salvataggio = archivio_db.salva_tutti()
    assert esito_salvataggio["ok"], esito_salvataggio
    assert not archivio._sporchi and not archivio._tolti
    assert not altra._sporchi and not altra._tolti
    assert archivio["pendente"] == {"valore": 7}
    assert altra["pendente"] == {"valore": 9}

    # Un errore in una cache deve essere esplicito, senza impedire di salvare le altre.
    archivio["non_serializzabile"] = object()
    altra["salvabile"] = {"ok": True}
    esito_errore = archivio_db.salva_tutti()
    assert not esito_errore["ok"], esito_errore
    assert altra["salvabile"] == {"ok": True}
    del archivio["non_serializzabile"]
    assert archivio_db.salva_tutti()["ok"]

    # Un cambio della cartella dati non deve scartare modifiche ancora in cache.
    percorso_precedente = percorso
    nuovo_percorso = os.path.join(tempfile.mkdtemp(), "nuovo.db")
    archivio["prima_del_cambio"] = {"conservato": True}
    archivio_db._file = lambda: nuovo_percorso
    archivio_db._connessione()
    conn_precedente = sqlite3.connect(percorso_precedente)
    try:
        valore = conn_precedente.execute(
            f"SELECT v FROM {archivio.tab} WHERE k = ?", ("prima_del_cambio",)
        ).fetchone()
        assert valore is not None and json.loads(valore[0]) == {"conservato": True}
    finally:
        conn_precedente.close()

    # Il riferimento già consegnato deve riallinearsi prima di servire letture calde o accettare scritture.
    assert "prima_del_cambio" not in archivio
    assert archivio_db.archivio("integrita") is archivio
    archivio["dopo_il_cambio"] = {"solo_nel_nuovo": True}
    assert archivio_db.salva_tutti()["ok"]
    assert archivio["dopo_il_cambio"] == {"solo_nel_nuovo": True}

    # Simula il ripristino nello stesso percorso, conservando il riferimento all’archivio.
    archivio_db.chiudi()
    conn_nuovo = sqlite3.connect(nuovo_percorso)
    try:
        with conn_nuovo:
            conn_nuovo.execute(f"UPDATE {archivio.tab} SET v=? WHERE k=?",
                               (json.dumps({"ripristinato": True}), "dopo_il_cambio"))
    finally:
        conn_nuovo.close()
    assert archivio["dopo_il_cambio"] == {"ripristinato": True}
    assert archivio_db.archivio("integrita") is archivio
    archivio["dopo_il_ripristino"] = {"salvato": True}
    archivio_db.chiudi()
    assert archivio["dopo_il_ripristino"] == {"salvato": True}

    # Più thread possono scrivere sulla stessa cache senza perdere aggiornamenti.
    concorrente = archivio_db.archivio("concorrenza")

    def scrivi_intervallo(inizio):
        for i in range(inizio, inizio + 100):
            concorrente[f"voce-{i}"] = {"numero": i}

    thread = [threading.Thread(target=scrivi_intervallo, args=(n * 100,))
              for n in range(4)]
    for t in thread:
        t.start()
    for t in thread:
        t.join()
    assert archivio_db.salva_tutti()["ok"]
    assert len(concorrente) == 400
    assert concorrente["voce-399"] == {"numero": 399}

    # La chiusura deve persistere i dati e una riapertura deve rileggerli.
    concorrente["prima_della_chiusura"] = {"ok": True}
    archivio_db.chiudi()
    assert archivio_db._conn is None
    riaperto = archivio_db.archivio("concorrenza")
    assert riaperto["prima_della_chiusura"] == {"ok": True}
    assert riaperto["voce-0"] == {"numero": 0}

    # Se il salvataggio fallisce, chiudi() deve lasciare aperta la connessione
    # e conservare la cache, così l'errore può essere corretto e ritentato.
    riaperto["non_serializzabile"] = object()
    try:
        archivio_db.chiudi()
    except RuntimeError:
        pass
    else:
        raise AssertionError("La chiusura doveva fallire con una cache non serializzabile")
    assert archivio_db._conn is not None
    del riaperto["non_serializzabile"]
    archivio_db.chiudi()
    assert archivio_db._conn is None

    print("OK integrità SQLite:", esito)
    print("OK salvataggio centralizzato di tutte le cache")
    print("OK errori di salvataggio rilevati senza perdere le altre cache")
    print("OK lettura dei dati dopo il controllo")
    print("OK rollback delle scritture parziali")
    print("OK cache LRU limitata a", archivio_db.MAX_VOCI_MEMORIA, "voci")


if __name__ == "__main__":
    main()
