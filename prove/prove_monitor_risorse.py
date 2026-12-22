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
            inizio = time.perf_counter()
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
            campioni.append({"fase": fase, "elapsed_s": time.perf_counter()-inizio,
                "logical_read_bytes": letti, "rss_before": prima["rss"],
                "rss_after": dopo["rss"], **{k: dopo[k]-prima[k]
                for k in prima if k != "rss"}})
    print("Q25.06 synthetic SHA256 baseline:", json.dumps(campioni))



def baseline_concorrente():
    """Q25.07: isolated paced reader and verified copy; no live media or timing gate."""
    import hashlib
    import json
    import tempfile
    import threading
    import time
    from concurrent.futures import ThreadPoolExecutor
    from pathlib import Path
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        source = root / "source.bin"
        media = root / "media.bin"
        target = root / "target.bin"
        block = bytes(range(256)) * 256
        with source.open("wb") as out, media.open("wb") as stream:
            for _ in range(128):
                out.write(block)
                stream.write(block)
        expected = hashlib.sha256(block * 128).hexdigest()
        def run(concurrent):
            ready = threading.Barrier(2) if concurrent else None
            def reader():
                delays = []
                digest = hashlib.sha256()
                start = time.perf_counter()
                with media.open("rb") as stream:
                    if ready:
                        ready.wait(timeout=10)
                    for i in range(128):
                        deadline = start + i * .002
                        time.sleep(max(0, deadline - time.perf_counter()))
                        data = stream.read(len(block))
                        assert len(data) == len(block)
                        digest.update(data)
                        delays.append(max(0, time.perf_counter() - deadline))
                    assert not stream.read(1)
                assert digest.hexdigest() == expected
                return {"chunks": len(delays), "max_lateness_s": max(delays),
                        "late_over_period": sum(x > .002 for x in delays)}
            def copier():
                with source.open("rb") as inp, target.open("wb") as out:
                    ready.wait(timeout=10)
                    start = time.perf_counter()
                    for data in iter(lambda: inp.read(len(block)), b""):
                        out.write(data)
                elapsed = time.perf_counter() - start
                assert hashlib.sha256(target.read_bytes()).hexdigest() == expected
                return {"bytes": target.stat().st_size, "elapsed_s": elapsed,
                        "bytes_per_s": target.stat().st_size / max(elapsed, 1e-9)}
            if not concurrent:
                return {"reader": reader()}
            with ThreadPoolExecutor(max_workers=2) as pool:
                a = pool.submit(reader)
                b = pool.submit(copier)
                return {"reader": a.result(timeout=30), "copy": b.result(timeout=30)}
        print("Q25.07 paced synthetic reader/copy:", json.dumps({
            "alone": run(False), "concurrent": run(True)}))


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
    baseline_concorrente()

if __name__ == "__main__":
    main()
