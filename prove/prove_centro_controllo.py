"""Prove del riepilogo diagnostico del Centro controllo server."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.ui_web_pagine import _diagnostica_server, _riepilogo_rete


def main():
    righe = _diagnostica_server({
        "info": {"Id": "server"},
        "installato": True,
        "profilo": "Private",
        "scheda": {"descrizione": "Ethernet", "velocita": "1 Gbps"},
        "tailscale": {"installato": True, "collegato": True},
        "nvidia": "NVIDIA GeForce",
        "accelerazione": "nvenc",
    }, True)
    assert len(righe) == 6
    assert all(r["ok"] for r in righe)
    assert righe[0]["nome"] == "Jellyfin" and righe[0]["stato"] == "Attivo"
    assert righe[2]["stato"] == "Privata"
    assert "1 Gbps" in righe[3]["dettaglio"]
    assert righe[-1]["stato"] == "Attiva"

    non_pronto = _diagnostica_server({
        "info": None, "installato": False, "profilo": "Public",
        "scheda": None, "tailscale": {"installato": True, "collegato": False},
    }, False)
    assert non_pronto[0]["stato"] == "Non configurato" and not non_pronto[0]["ok"]
    assert non_pronto[1]["stato"] == "Non trovato" and not non_pronto[1]["ok"]
    assert non_pronto[2]["stato"] == "Pubblica" and not non_pronto[2]["ok"]
    assert non_pronto[4]["stato"] == "Non collegato" and not non_pronto[4]["ok"]
    rete = _riepilogo_rete({
        "ip": "192.168.1.25", "profilo": "Private",
        "scheda": {"descrizione": "Ethernet Intel", "velocita": "1 Gbps"},
    }, [{"nome": "Samsung TV", "app": "Jellyfin Tizen", "sta_guardando": "Film"}])
    assert rete["profilo"] == "Privata"
    assert rete["ip"] == "192.168.1.25"
    assert rete["scheda"] == "Ethernet Intel" and rete["velocita"] == "1 Gbps"
    assert rete["conteggio"] == 1 and rete["dispositivi_attivi"][0]["guarda"]
    vuota = _riepilogo_rete({"ip": "127.0.0.1"}, [])
    assert vuota["ip"] == "Non rilevato" and vuota["conteggio"] == 0
    print("OK diagnostica server: stati, rete locale e dispositivi Jellyfin")


if __name__ == "__main__":
    main()
