"""Registrazione degli eventi con spazio su disco limitato."""

import logging
from logging.handlers import RotatingFileHandler


def configura_log(percorso, max_bytes=2 * 1024 * 1024, backup_count=3):
    """Registra gli eventi su file e ruota i log quando raggiungono il limite.

    Mantiene il file attuale e al massimo *backup_count* copie precedenti.
    """
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    percorso = str(percorso)

    for handler in logger.handlers:
        if isinstance(handler, RotatingFileHandler) and handler.baseFilename == RotatingFileHandler(
                percorso, maxBytes=max_bytes, backupCount=backup_count).baseFilename:
            return handler

    handler = RotatingFileHandler(
        percorso, maxBytes=max_bytes, backupCount=backup_count, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    return handler
