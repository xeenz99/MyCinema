"""Prove del riepilogo diagnostico del Centro controllo server."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import streaming
from core.ui_web_pagine import _diagnostica_server, _riepilogo_rete


def main():
    assert streaming.interpreta_regole_firewall('[{"Profile":"Private","RemoteAddress":"LocalSubnet"}]', "Private")["stato"] == "regola_consentita"
    limitata = streaming.interpreta_regole_firewall('[{"Profile":"Domain","RemoteAddress":"10.0.0.0/8"}]', "Private")
    assert limitata["stato"] == "regola_limitata"
    assert streaming.interpreta_regole_firewall("[]", "Private")["stato"] == "regola_non_trovata"
    assert streaming.interpreta_regole_firewall("non json", "Private")["stato"] == "non_verificabile"
    righe = _diagnostica_server({
        "info": {"Id": "server"},
        "accesso": {"stato": "ok"},
        "porta_rete": {"stato": "raggiungibile_in_rete"},
        "firewall": {"stato": "regola_consentita"},
        "ascolto": {"stato": "tutte_interfacce", "indirizzi": ["0.0.0.0"]},
        "installato": True,
        "profilo": "Private",
        "scheda": {"descrizione": "Ethernet", "velocita": "1 Gbps"},
        "tailscale": {"installato": True, "collegato": True},
        "nvidia": "NVIDIA GeForce",
        "accelerazione": "nvenc",
    }, True)
    assert len(righe) == 9
    assert all(r["ok"] for r in righe)
    assert righe[0]["nome"] == "Jellyfin" and righe[0]["stato"] == "Attivo"
    assert righe[1]["stato"] == "Raggiungibile"
    assert righe[2]["stato"] == "Tutte le interfacce"
    assert righe[-1]["stato"] == "Regola TCP 8096 compatibile"
    assert righe[4]["stato"] == "Privata"
    assert "1 Gbps" in righe[5]["dettaglio"]
    assert next(x for x in righe if x["nome"] == "Accelerazione video")["stato"] == "Attiva"

    non_pronto = _diagnostica_server({
        "info": None, "installato": False, "profilo": "Public",
        "scheda": None, "tailscale": {"installato": True, "collegato": False},
    }, False)
    assert non_pronto[0]["stato"] == "Non installato" and not non_pronto[0]["ok"]
    assert non_pronto[3]["stato"] == "Non trovato" and not non_pronto[3]["ok"]
    assert non_pronto[4]["stato"] == "Pubblica" and not non_pronto[4]["ok"]
    assert non_pronto[6]["stato"] == "Non collegato" and not non_pronto[6]["ok"]

    base = {"installato": True, "profilo": "Private", "scheda": None, "firewall": {"stato": "regola_non_trovata"}}
    assert _diagnostica_server({**base, "info": None}, True)[0]["stato"] == "Non raggiungibile"
    assert _diagnostica_server({**base, "info": {"Id": "server"}}, False)[0]["stato"] == "Token mancante"
    errato = _diagnostica_server({**base, "info": {"Id": "server"},
                                  "accesso": {"stato": "token_non_valido", "codice": 401}}, True)
    assert errato[0]["stato"] == "Token non valido"
    api = _diagnostica_server({**base, "info": {"Id": "server"},
                               "accesso": {"stato": "api_non_disponibile", "codice": 503}}, True)
    assert api[0]["stato"] == "API non disponibile"
    rete_api = _diagnostica_server({**base, "info": {"Id": "server"},
                                    "accesso": {"stato": "rete_non_raggiungibile"}}, True)
    assert rete_api[0]["stato"] == "Connessione API fallita"
    ok_api = _diagnostica_server({**base, "info": {"Id": "server"},
                                  "accesso": {"stato": "ok"}}, True)
    assert ok_api[0]["stato"] == "Attivo" and ok_api[0]["ok"]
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
    fw = next(x for x in righe if x["nome"] == "Firewall Windows")
    assert "non garantisce" in fw["dettaglio"] and "limiti di profilo" in fw["dettaglio"]
    print("OK diagnostica server: stati, rete locale e dispositivi Jellyfin")


if __name__ == "__main__":
    main()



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


def prova_interfacce_ascolto():
    from core import streaming
    assert streaming.interpreta_ascolto_jellyfin('["127.0.0.1", "::1"]')["stato"] == "solo_locale"
    assert streaming.interpreta_ascolto_jellyfin('["0.0.0.0"]')["stato"] == "tutte_interfacce"
    specifico = streaming.interpreta_ascolto_jellyfin('["192.168.1.25"]')
    assert specifico["stato"] == "indirizzo_specifico" and specifico["indirizzi"] == ["192.168.1.25"]
    assert streaming.interpreta_ascolto_jellyfin("[]")["stato"] == "nessun_ascolto"
    print("OK interfacce di ascolto Jellyfin")


def prova_diagnostica_accesso():
    import io
    import urllib.error
    from unittest.mock import patch
    from core import streaming

    class Risposta:
        status = 200
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False

    with patch("core.streaming.urllib.request.urlopen", return_value=Risposta()):
        assert streaming.diagnostica_accesso("token-di-prova") == {"stato": "ok"}
    errore_401 = urllib.error.HTTPError("url", 401, "Unauthorized", {}, io.BytesIO(b""))
    with patch("core.streaming.urllib.request.urlopen", side_effect=errore_401):
        risultato = streaming.diagnostica_accesso("token-segreto")
        assert risultato == {"stato": "token_non_valido", "codice": 401}
        assert "token-segreto" not in repr(risultato)
    errore_503 = urllib.error.HTTPError("url", 503, "Unavailable", {}, io.BytesIO(b""))
    with patch("core.streaming.urllib.request.urlopen", side_effect=errore_503):
        assert streaming.diagnostica_accesso("token") == {"stato": "api_non_disponibile", "codice": 503}
    with patch("core.streaming.urllib.request.urlopen",
               side_effect=urllib.error.URLError("rete assente")):
        assert streaming.diagnostica_accesso("token") == {"stato": "rete_non_raggiungibile"}

    print("OK verifica accesso Jellyfin: autenticazione, API e rete")


def prova_diagnostica_porta_rete():
    from unittest.mock import patch
    from core import streaming

    class Connessione:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False

    with patch("core.streaming.socket.create_connection", return_value=Connessione()):
        esito = streaming.diagnostica_porta_rete("192.168.1.20")
        assert esito == {"stato": "raggiungibile_in_rete", "locale": True, "rete": True}

    with patch("core.streaming.socket.create_connection",
               side_effect=[Connessione(), OSError("connessione LAN rifiutata")]):
        esito = streaming.diagnostica_porta_rete("192.168.1.20")
        assert esito == {"stato": "rete_non_raggiungibile", "locale": True, "rete": False}

    with patch("core.streaming.socket.create_connection", side_effect=OSError("server spento")):
        esito = streaming.diagnostica_porta_rete("192.168.1.20")
        assert esito == {"stato": "server_non_raggiungibile", "locale": False, "rete": False}

    esito = streaming.diagnostica_porta_rete("127.0.0.1")
    assert esito == {"stato": "ip_locale_non_disponibile", "locale": None, "rete": None}
    print("OK controllo porta 8096: locale, rete e server spento")



def prova_diagnostica_firewall():
    from unittest.mock import patch
    from core import streaming

    with patch("core.streaming._ps", return_value='[{"Profile":"Private","RemoteAddress":"LocalSubnet"}]') as ps:
        assert streaming.diagnostica_firewall("Private") == {"stato": "regola_consentita"}
        comando = ps.call_args.args[0]
        assert "Get-NetFirewallRule" in comando
        assert "Get-NetFirewallPortFilter" in comando
        assert not any(x in comando for x in ("Set-NetFirewallRule", "New-NetFirewallRule",
                                               "Remove-NetFirewallRule", "netsh advfirewall"))

    with patch("core.streaming._ps", return_value="[]"):
        assert streaming.diagnostica_firewall("Private") == {"stato": "regola_non_trovata"}
    with patch("core.streaming._ps", return_value="non json"):
        assert streaming.diagnostica_firewall("Private") == {"stato": "non_verificabile"}
    with patch("core.streaming._ps", side_effect=OSError("PowerShell non disponibile")), \
            patch("core.streaming.logging.exception"):
        assert streaming.diagnostica_firewall("Private") == {"stato": "non_verificabile"}

    base = {"installato": True, "profilo": "Private", "scheda": None,
            "firewall": {"stato": "regola_non_trovata"},
            "ascolto": {"stato": "solo_locale", "indirizzi": ["127.0.0.1"]},
            "porta_rete": {"stato": "rete_non_raggiungibile"},
            "info": {"Id": "server"}, "accesso": {"stato": "ok"}}
    righe = _diagnostica_server(base, True)
    ascolto = next(x for x in righe if x["nome"] == "Interfaccia di ascolto")
    firewall = next(x for x in righe if x["nome"] == "Firewall Windows")
    rete = next(x for x in righe if x["nome"] == "Accesso dalla rete locale")
    assert ascolto["stato"] == "Solo sul PC" and not ascolto["ok"]
    assert firewall["stato"] == "Regola TCP 8096 non trovata" and not firewall["ok"]
    assert rete["stato"] == "Non raggiungibile dalla rete" and not rete["ok"]

    base["firewall"] = {"stato": "non_verificabile"}
    firewall = next(x for x in _diagnostica_server(base, True) if x["nome"] == "Firewall Windows")
    assert firewall["stato"] == "Non verificabile" and not firewall["ok"]
    print("OK diagnostica firewall: sola lettura, esiti e suggerimenti coerenti")


if __name__ == "__main__":
    prova_registro_lavori()
    print("OK registro centralizzato: avvio, duplicati, avanzamento, storico ed errori")
    prova_interfacce_ascolto()
    prova_diagnostica_accesso()
    prova_diagnostica_porta_rete()
    prova_diagnostica_firewall()
