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


if __name__ == "__main__":
    main()
