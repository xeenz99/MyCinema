"""Prove del campionamento delle risorse del PC."""
import os, sys
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import monitor_risorse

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

if __name__ == "__main__":
    main()
