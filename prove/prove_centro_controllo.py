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



def prova_registro_lavori():
    import threading
    from core.ui_web_pagine import Lavori

    lavori = Lavori()
    finito = threading.Event()

    def riuscito(log):
        log("Elaborazione dati", 0.5)
        return "Completato"

    assert lavori.avvia("prova", "Prova registro", riuscito, poi=lambda r: finito.set())
    assert not lavori.avvia("prova", "Duplicato", riuscito)
    assert finito.wait(3), "Il lavoro non è terminato"
    attivi = lavori.elenco()
    assert not any(v["attivo"] for v in attivi)
    storico = lavori.storico()
    assert storico and storico[0]["titolo"] == "Prova registro"
    assert storico[0]["esito"] == "ok" and storico[0]["testo"] == "Completato"

    errore_finito = threading.Event()
    def fallito(log):
        raise RuntimeError("errore di prova")
    assert lavori.avvia("errore", "Prova errore", fallito, poi=lambda r: errore_finito.set())
    # L'evento viene impostato dal wrapper solo se l'azione termina normalmente:
    # attendiamo la chiusura del job tramite il registro, senza introdurre pause fisse.
    import time
    limite = time.monotonic() + 3
    while time.monotonic() < limite and lavori.in_corso("errore"):
        errore_finito.wait(0.02)
    assert not lavori.in_corso("errore")
    storico = lavori.storico()
    assert storico[0]["titolo"] == "Prova errore" and storico[0]["esito"] == "errore"


if __name__ == "__main__":
    prova_registro_lavori()
    print("OK registro centralizzato: avvio, duplicati, avanzamento, storico ed errori")
