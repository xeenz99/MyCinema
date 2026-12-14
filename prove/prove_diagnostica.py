"""Prove della rotazione dei registri diagnostici."""

import logging
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import diagnostica


def main():
    cartella = tempfile.mkdtemp(prefix="mycinema_log_")
    percorso = os.path.join(cartella, "mycinema.log")
    logger = logging.getLogger()
    handler = diagnostica.configura_log(percorso, max_bytes=250, backup_count=2)
    try:
        for i in range(40):
            logger.info("Evento diagnostico %03d - %s", i, "x" * 40)
        handler.flush()
        files = [n for n in os.listdir(cartella) if n.startswith("mycinema.log")]
        assert len(files) <= 3, files
        assert "mycinema.log" in files, files
        assert all(os.path.getsize(os.path.join(cartella, n)) <= 250 for n in files), files
        assert handler.maxBytes == 250 and handler.backupCount == 2
        print("OK rotazione log: massimo 250 byte per file, 2 copie precedenti")
    finally:
        logger.removeHandler(handler)
        handler.close()

    # Il riepilogo mostra messaggi comprensibili, ma non il testo grezzo del registro.
    percorso = os.path.join(cartella, "errori.log")
    with open(percorso, "w", encoding="utf-8") as f:
        f.write("2026-12-14 09:30:00,000 ERROR connessione Jellyfin non riuscita\\n")
        f.write("2026-12-14 09:31:00,000 WARNING errore SQLite database locked\\n")
        f.write("2026-12-14 09:32:00,000 INFO avvio completato\\n")
    eventi = diagnostica.errori_recenti(percorso, limite=5)
    assert len(eventi) == 2, eventi
    assert eventi[0]["livello"] == "WARNING" and "archivio" in eventi[0]["descrizione"].lower()
    assert "spazio libero" in eventi[0]["suggerimento"]
    assert eventi[1]["livello"] == "ERROR" and "Jellyfin" in eventi[1]["suggerimento"]
    assert all("connessione Jellyfin non riuscita" not in str(x) for x in eventi)
    assert diagnostica.errori_recenti(percorso, limite=0) == []
    print("OK storico errori: data, spiegazione e suggerimento senza testo grezzo")


if __name__ == "__main__":
    main()
