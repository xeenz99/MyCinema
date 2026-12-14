"""Lettura leggera delle risorse del PC per il pannello statistiche."""
import time
import psutil
_ultima_rete = None

def campiona(percorso_disco=None):
    """Restituisce CPU, RAM, spazio disco e velocità di rete in un singolo campione."""
    global _ultima_rete
    cpu = psutil.cpu_percent(interval=None)
    memoria = psutil.virtual_memory()
    percorso = percorso_disco or "."
    try:
        disco = psutil.disk_usage(percorso)
    except (OSError, ValueError):
        disco = psutil.disk_usage(".")
    rete = psutil.net_io_counters()
    ora = time.monotonic()
    rx = tx = 0.0
    if _ultima_rete is not None:
        prima_ora, prima_rx, prima_tx = _ultima_rete
        trascorso = max(ora - prima_ora, 0.001)
        rx = max(0, rete.bytes_recv - prima_rx) * 8 / trascorso / 1_000_000
        tx = max(0, rete.bytes_sent - prima_tx) * 8 / trascorso / 1_000_000
    _ultima_rete = (ora, rete.bytes_recv, rete.bytes_sent)
    return {"cpu": cpu, "ram_percent": memoria.percent, "ram_usata": memoria.used,
            "ram_totale": memoria.total, "disco_percent": disco.percent, "disco_libero": disco.free,
            "disco_totale": disco.total, "rete_rx_mbps": rx, "rete_tx_mbps": tx}
