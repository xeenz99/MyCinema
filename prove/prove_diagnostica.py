"""Prove della rotazione dei registri diagnostici."""

import logging
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import diagnostica


def prova_riservatezza(cartella):
    percorso = Path(cartella) / "protetto.log"
    logger = logging.getLogger()
    handler = diagnostica.configura_log(percorso, max_bytes=300, backup_count=5)
    try:
        for campo in (
            "http://localhost/?t=%s", "/film?id=2&api_key=%s",
            "X-Emby-Token: %s", "Authorization: Bearer %s", "Cookie: mc=%s",
            "https://utente:%s@esempio.invalid/", "mc=%s", "PIN = %s",
            "{'AccessToken': '%s'}", '{"password": "con spazi %s"}',
        ):
            logger.warning("Jellyfin " + campo, "SENTINELLA")
        try:
            raise ValueError("errore remoto: access_token=" + "SENTINELLA")
        except ValueError:
            logger.exception("Connessione Jellyfin fallita")
        logger.info("SQLite pronto in 25 ms")
    finally:
        logger.removeHandler(handler)
        handler.close()
    registri = list(percorso.parent.glob("protetto.log*"))
    assert len(registri) > 1
    testo = "\n".join(p.read_text(encoding="utf-8") for p in registri)
    assert "SENTINELLA" not in testo
    assert "SQLite pronto in 25 ms" in testo and "ValueError: errore remoto" in testo
    assert "Jellyfin" in diagnostica.errori_recenti(percorso)[0]["suggerimento"]
    print("OK dati riservati oscurati anche nelle eccezioni e nelle copie ruotate")


def prova_limite_byte(cartella):
    percorso = Path(cartella) / "limite.log"
    logger = logging.getLogger()
    handler = diagnostica.configura_log(percorso, max_bytes=256, backup_count=3)
    try:
        # Multibyte messages and a single giant traceback-like record.
        for _ in range(10):
            logger.warning("Unicode %s", "è漢" * 25)
        logger.error("Errore %s password=%s", "è漢\n" * 1024, "SENTINELLA")
        logger.info("Evento successivo")
    finally:
        logger.removeHandler(handler)
        handler.close()
    files = list(percorso.parent.glob("limite.log*"))
    assert 1 < len(files) <= 4
    assert all(f.stat().st_size <= 256 for f in files)
    testo = "\n".join(f.read_text(encoding="utf-8") for f in files)
    assert "[troncato]" in testo and "Evento successivo" in testo
    assert "SENTINELLA" not in testo
    print("OK limite byte UTF-8, evento sovradimensionato e oscuramento")


def prova_lettura_danneggiata(cartella):
    percorso = Path(cartella) / "danneggiato.log"
    percorso.write_text(
        "2026-12-14 09:30:00,000 ERROR Jellyfin\n"
        "2026-99-14 09:31:00,000 WARNING malformed\n"
        "2026-12-14 09:32:00,000 WARNING SQLite password=SENTINELLA\n",
        encoding="utf-8")
    eventi = diagnostica.errori_recenti(percorso)
    assert any(e["livello"] == "ERROR" for e in eventi), eventi
    assert "SENTINELLA" not in str(eventi)
    assert any(e["livello"] == "WARNING" and "archivio" in e["descrizione"].lower()
               for e in eventi), eventi
    print("F25.15 valid_after_malformed=True", flush=True)
    assert diagnostica.errori_recenti(Path(cartella) / "missing.log") == []
    logger = logging.getLogger()
    handler = diagnostica.configura_log(percorso, max_bytes=256, backup_count=2)
    try:
        assert diagnostica.configura_log(percorso) is handler
        assert logger.handlers.count(handler) == 1
        import threading
        from concurrent.futures import ThreadPoolExecutor
        errori_rotazione = []
        def errore_emit(record):
            errori_rotazione.append(sys.exc_info()[0])
        handler.handleError = errore_emit
        barriera = threading.Barrier(2)
        def scrivi():
            barriera.wait(timeout=5)
            for i in range(40):
                logger.warning("SQLite %s password=SENTINELLA", i)
        def leggi():
            barriera.wait(timeout=5)
            for _ in range(40):
                assert "SENTINELLA" not in str(diagnostica.errori_recenti(percorso))
        with ThreadPoolExecutor(max_workers=2) as pool:
            lavori = [pool.submit(scrivi), pool.submit(leggi)]
            for lavoro in lavori:
                lavoro.result(timeout=20)
        logger.warning("SQLite ultimo evento")
        handler.flush()
        assert not errori_rotazione, errori_rotazione
        assert "SQLite ultimo evento" in percorso.read_text(encoding="utf-8")
        print("F25.15 concurrent rotation: zero emit errors", flush=True)
        assert diagnostica.errori_recenti(percorso)
        files = list(percorso.parent.glob("danneggiato.log*"))
        assert len(files) <= 3
        assert all(f.stat().st_size <= 256 for f in files)
        # The original synthetic malformed file is replaced by rotation.
        assert all("SENTINELLA" not in f.read_text(encoding="utf-8") for f in files)
    finally:
        logger.removeHandler(handler)
        handler.close()


def main(cartella):
    prova_lettura_danneggiata(cartella)
    prova_limite_byte(cartella)
    prova_riservatezza(cartella)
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
        f.write("2026-12-14 09:30:00,000 ERROR connessione Jellyfin non riuscita\n")
        f.write("2026-12-14 09:31:00,000 WARNING errore SQLite database locked\n")
        f.write("2026-12-14 09:32:00,000 INFO avvio completato\n")
    eventi = diagnostica.errori_recenti(percorso, limite=5)
    assert len(eventi) == 2, eventi
    assert eventi[0]["livello"] == "WARNING" and "archivio" in eventi[0]["descrizione"].lower()
    assert "spazio libero" in eventi[0]["suggerimento"]
    assert eventi[1]["livello"] == "ERROR" and "Jellyfin" in eventi[1]["suggerimento"]
    assert all("connessione Jellyfin non riuscita" not in str(x) for x in eventi)
    assert diagnostica.errori_recenti(percorso, limite=0) == []
    print("OK storico errori: data, spiegazione e suggerimento senza testo grezzo")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="mycinema_log_") as cartella:
        main(cartella)
