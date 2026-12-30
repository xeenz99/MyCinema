"""The control centre: network summary, the steps of the setup, the background jobs, and waking the PC from the network."""
import os
import sys
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import impostazioni, pc  # noqa: E402
from core.ui_web_pagine import Pagine, _riepilogo_rete  # noqa: E402


def prova_rete():
    rete = _riepilogo_rete({
        "ip": "192.168.1.25", "profilo": "Private",
        "scheda": {"descrizione": "Ethernet Intel", "velocita": "1 Gbps"},
    }, [{"nome": "Samsung TV", "app": "MyCinema per TV", "sta_guardando": "Film"}])
    assert rete["profilo"] == "Privata"
    assert rete["ip"] == "192.168.1.25"
    assert rete["scheda"] == "Ethernet Intel" and rete["velocita"] == "1 Gbps"
    assert rete["conteggio"] == 1 and rete["dispositivi_attivi"][0]["guarda"]
    vuota = _riepilogo_rete({"ip": "127.0.0.1"}, [])
    assert vuota["ip"] == "Non rilevato" and vuota["conteggio"] == 0


def prova_passi():
    """What each step says and which button it offers, in the states a PC can really be in."""
    pagine = object.__new__(Pagine)
    scheda = {"descrizione": "Realtek", "velocita": "1 Gbps", "mac": "AA-BB-CC-DD-EE-FF", "nome": "Ethernet"}

    def passi(imp=None, **stato):
        with patch.object(impostazioni, "carica", return_value=imp or {}):
            return pagine._streaming_passi(dict({"ip": "192.168.1.25", "profilo": "Private", "scheda": dict(scheda, sveglia_attiva=True), "riposo": ["S3"]}, **stato))

    def azioni(r, parte):
        return [b["azione"] for x in r["schede"][parte] for b in x["pulsanti"]]
    bene = passi()
    assert bene["problema"] is None and [x["colore"] for x in bene["riepilogo"]] == ["ok", "ok"], bene["riepilogo"]
    assert azioni(bene, "Configurazione") == ["sblocca_sospensione"] and list(bene["schede"]) == ["Configurazione", "Comodità"]
    risveglio = bene["schede"]["Configurazione"][-1]["testo"]
    assert "AA:BB:CC:DD:EE:FF" in risveglio and "192.168.1.255" in risveglio and "{" not in risveglio, risveglio
    male = passi(profilo="Public", scheda=scheda)
    assert male["problema"] == "Configurazione"
    assert azioni(male, "Configurazione") == ["rete_privata", "risveglio", "risveglio_ok"]
    assert passi(imp={"risveglio_confermato": True}, scheda=scheda)["problema"] is None
    # Windows says the card cannot wake the PC: an old «it already works» does not hide it.
    assert azioni(passi(imp={"risveglio_confermato": True}, scheda=dict(scheda, sveglia_attiva=False, wol_magic="Enabled")), "Configurazione") == ["risveglio", "risveglio_ok"]
    # It also turns on from fully off: one button leaves only the wake from sleep.
    spento = passi(scheda=dict(scheda, sveglia_attiva=True, da_spento="1"))
    assert azioni(spento, "Configurazione") == ["risveglio", "sblocca_sospensione"] and spento["problema"] is None
    assert azioni(passi(scheda=None), "Configurazione") == []   # no cable: nothing to press
    prova = passi(imp={"prova_motore": [{"caso": "4K HDR", "titolo": "Dune", "ok": True, "velocita": 5.5}, {"caso": "HEVC", "titolo": "Thor", "ok": False, "errore": "troppo lento"}]})
    testo = prova["schede"]["Comodità"][0]["testo"]
    assert "4K HDR: 5,5 volte" in testo and "✗ HEVC: troppo lento · Thor" in testo, testo
    tutto = str([bene, male, prova])
    assert "streaming." not in tutto and "senza." not in tutto, "a text without translation"
    for gruppo in (bene, male, prova):
        for parte in gruppo["schede"]:
            for azione in azioni(gruppo, parte):
                assert callable(getattr(pagine, "a_" + azione, None)), azione


def prova_script_risveglio():
    s = pc.script_risveglio("Ethernet d'ufficio")
    assert "$n = 'Ethernet d''ufficio'" in s and "-WakeOnMagicPacket Enabled -WakeOnPattern Disabled" in s and s.endswith("-FilePath $ESITO -Encoding utf8")
    assert "S5WakeOnLan" in s and "-RegistryKeyword $_.RegistryKeyword -RegistryValue 0" in s


def prova_registro_lavori():
    import threading
    import time
    from core.ui_web_pagine import Lavori

    lavori = Lavori()
    avvio, finito = threading.Event(), threading.Event()

    def riuscito(log):
        avvio.set()
        finito.wait(3)
        log("Elaborazione dati", 0.5)
        return "Completato"

    assert lavori.avvia("prova", "Prova registro", riuscito, poi=lambda r: None)
    assert avvio.wait(2), "Il lavoro non è partito"
    assert not lavori.avvia("prova", "Duplicato", riuscito)
    finito.set()
    limite = time.monotonic() + 3
    while time.monotonic() < limite and lavori.in_corso("prova"):
        threading.Event().wait(0.02)
    assert not lavori.in_corso("prova"), "Il lavoro non si è chiuso"
    storico = lavori.storico()
    assert storico and storico[0]["titolo"] == "Prova registro"
    assert storico[0]["esito"] == "ok" and storico[0]["testo"] == "Completato"

    blocco_errore = threading.Event()
    avvio_errore = threading.Event()
    def fallito(log):
        avvio_errore.set()
        blocco_errore.wait(3)
        raise RuntimeError("errore di prova")
    assert lavori.avvia("errore", "Prova errore", fallito)
    assert avvio_errore.wait(2), "Il lavoro di errore non è partito"
    assert lavori.in_corso("errore")
    blocco_errore.set()
    limite = time.monotonic() + 3
    while time.monotonic() < limite and lavori.in_corso("errore"):
        threading.Event().wait(0.02)
    assert not lavori.in_corso("errore")
    storico = lavori.storico()
    assert storico[0]["titolo"] == "Prova errore" and storico[0]["esito"] == "errore"


if __name__ == "__main__":
    prova_rete()
    prova_passi()
    prova_script_risveglio()
    prova_registro_lavori()
    print("OK centro controllo: rete, passi, risveglio e registro dei lavori")
