"""Prove del campionamento delle risorse del PC."""
import os, sys
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import monitor_risorse

def baseline_reale():
    """Bounded synthetic sampling; report measurements without timing gates."""
    import json
    import tempfile
    import hashlib
    import time
    import psutil
    processo = psutil.Process()
    def snapshot():
        cpu = processo.cpu_times()
        io = processo.io_counters()
        return {"rss": processo.memory_info().rss, "cpu_s": cpu.user + cpu.system,
                "read_bytes": io.read_bytes, "write_bytes": io.write_bytes,
                "read_count": io.read_count, "write_count": io.write_count}
    campioni = []
    with tempfile.TemporaryDirectory() as cartella:
        percorso = os.path.join(cartella, "fixture.bin")
        contenuto = b"mycinema-fixture" * 65536
        with open(percorso, "wb") as f:
            f.write(contenuto)
        atteso = hashlib.sha256(contenuto).hexdigest()
        del contenuto
        for fase in ("idle", "active", "active", "idle"):
            prima = snapshot()
            inizio = time.monotonic()
            letti = 0
            if fase == "active":
                for _ in range(3):
                    digest = hashlib.sha256()
                    with open(percorso, "rb") as f:
                        for blocco in iter(lambda: f.read(65536), b""):
                            digest.update(blocco)
                            letti += len(blocco)
                    assert digest.hexdigest() == atteso
            else:
                time.sleep(.25)
            dopo = snapshot()
            campioni.append({"fase": fase, "elapsed_s": time.monotonic()-inizio,
                "logical_read_bytes": letti, "rss_before": prima["rss"],
                "rss_after": dopo["rss"], **{k: dopo[k]-prima[k]
                for k in prima if k != "rss"}})
    print("Q25.06 synthetic SHA256 baseline:", json.dumps(campioni))


def main():
    monitor_risorse._ultima_rete = None
    with patch.object(monitor_risorse.psutil, "cpu_percent", return_value=37.5), patch.object(monitor_risorse.psutil, "virtual_memory", return_value=SimpleNamespace(percent=62.0, used=620, total=1000)), patch.object(monitor_risorse.psutil, "disk_usage", return_value=SimpleNamespace(percent=70.0, free=300, total=1000)), patch.object(monitor_risorse.psutil, "net_io_counters", return_value=SimpleNamespace(bytes_recv=1000, bytes_sent=2000)), patch.object(monitor_risorse.time, "monotonic", return_value=10.0):
        primo = monitor_risorse.campiona(".")
    assert primo["cpu"] == 37.5 and primo["ram_percent"] == 62.0 and primo["disco_libero"] == 300
    assert primo["rete_rx_mbps"] == 0
    with patch.object(monitor_risorse.psutil, "cpu_percent", return_value=10.0), patch.object(monitor_risorse.psutil, "virtual_memory", return_value=SimpleNamespace(percent=40.0, used=400, total=1000)), patch.object(monitor_risorse.psutil, "disk_usage", return_value=SimpleNamespace(percent=50.0, free=500, total=1000)), patch.object(monitor_risorse.psutil, "net_io_counters", return_value=SimpleNamespace(bytes_recv=1_001_000, bytes_sent=502_000)), patch.object(monitor_risorse.time, "monotonic", return_value=11.0):
        secondo = monitor_risorse.campiona(".")
    assert secondo["rete_rx_mbps"] > 0 and secondo["rete_tx_mbps"] > 0 and secondo["cpu"] == 10.0
    print("OK monitoraggio CPU, RAM, disco e velocità rete")
    baseline_reale()

if __name__ == "__main__":
    main()
