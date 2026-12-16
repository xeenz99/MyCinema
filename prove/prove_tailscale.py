"""Prove unitarie Tailscale Serve e requisiti PWA; nessun eseguibile Tailscale reale."""
import json
import os
import sys
import struct
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import tailscale


def prova_eseguibile_trovato_senza_esecuzione():
    with patch.object(tailscale.shutil, "which", return_value=r"C:\Tools\tailscale.exe"):
        assert tailscale.eseguibile() == r"C:\Tools\tailscale.exe"
    with patch.object(tailscale.shutil, "which", return_value=None), \
            patch.object(tailscale.os.path, "isfile", return_value=True):
        assert tailscale.eseguibile() == r"C:\Program Files\Tailscale\tailscale.exe"
    return "tailscale.exe cercato in PATH e Program Files"


def prova_subprocess_tailscale_completamente_simulato():
    from types import SimpleNamespace
    exe = r"C:\Program Files\Tailscale\tailscale.exe"
    with patch.object(tailscale, "eseguibile", return_value=exe), \
            patch.object(tailscale.subprocess, "run", return_value=SimpleNamespace(returncode=0, stdout='{"Self":{}}', stderr='')) as run:
        stdout, errore = tailscale.esegui("status", "--json")
    assert errore is None and stdout == '{"Self":{}}'
    args, kwargs = run.call_args
    assert args[0] == [exe, "status", "--json"]
    assert kwargs["capture_output"] and kwargs["text"] and kwargs["timeout"] == 15
    return "subprocess simulato: nessun processo Tailscale reale viene avviato"


def prova_serve_simulato_senza_funnel():
    chiamate = []
    def finto(*args, **kwargs):
        chiamate.append(args)
        if args == ("status", "--json"):
            return ('{"Self":{"DNSName":"my-pc.example.ts.net."}}', None)
        return ("", None)
    with patch.object(tailscale, "esegui", side_effect=finto):
        assert tailscale.imposta(True)["ok"]
        assert tailscale.imposta(False)["ok"]
    serve = [x for x in chiamate if x and x[0] == "serve"]
    assert serve[0] == ("serve", "--bg", "http://127.0.0.1:47672")
    assert serve[1] == ("serve", "--https=443", "off")
    assert all("funnel" not in " ".join(x).lower() for x in serve)
    return "Serve attiva/disattiva simulata, nessun Funnel e nessun processo reale"


def prova_rollback_serve_se_nome_https_assente():
    chiamate = []
    def finto(*args, **kwargs):
        chiamate.append(args)
        if args == ("status", "--json"):
            return ('{"Self":{}}', None)
        return ("", None)
    with patch.object(tailscale, "esegui", side_effect=finto):
        risultato = tailscale.imposta(True)
    assert not risultato["ok"]
    assert chiamate[-1] == ("serve", "--https=443", "off")
    return "Serve disattivata se non si ottiene un nome HTTPS utilizzabile"


def prova_stato_nome_https_e_istruzioni_dns():
    with patch.object(tailscale, "esegui", return_value=('{"Self":{"DNSName":"my-pc.example.ts.net."}}', None)):
        st = tailscale.stato()
    assert st["attivo"] and st["nome_https"] == "https://my-pc.example.ts.net"
    with patch.object(tailscale, "esegui", return_value=('{"Self":{}}', None)):
        st = tailscale.stato()
    assert not st["attivo"] and st["link_dns"] == "https://login.tailscale.com/admin/dns"
    return "DNSName letto dal JSON e link DNS presente se manca"


def prova_errore_privilegi_senza_elevazione():
    # Il messaggio per l'amministratore nasce dentro esegui(): si simula il processo che risponde
    # «Access is denied» (prima la prova sostituiva esegui() e il caso non veniva mai provato).
    from types import SimpleNamespace
    finto = SimpleNamespace(returncode=1, stdout="", stderr="Access is denied.")
    with patch.object(tailscale, "eseguibile", return_value=r"C:\Program Files\Tailscale\tailscale.exe"), \
         patch.object(tailscale.subprocess, "run", return_value=finto) as run:
        st = tailscale.imposta(True)
    comando = run.call_args[0][0]
    assert comando[1:] == ["serve", "--bg", "http://127.0.0.1:47672"] and "funnel" not in comando
    assert "runas" not in " ".join(comando).lower()
    assert not st["ok"] and "Terminale come amministratore" in st["errore"]
    assert "UAC" in st["errore"] or "Non apro richieste UAC" in st["errore"]
    return "errore privilegi espone comando manuale senza elevazione automatica"


def prova_azione_interruttore_https_salva_solo_se_serve_ok():
    from types import SimpleNamespace
    from core.ui_web_pagine import Pagine

    class UIFinta:
        httpd_tel = object()
        def __init__(self, esito):
            self.esito = esito
            self.richieste = []
        def tailscale_imposta(self, valore):
            self.richieste.append(valore)
            return self.esito

    p = object.__new__(Pagine)
    ui = UIFinta({"ok": True, "nome_https": "https://my-pc.example.ts.net"})
    p.app = SimpleNamespace(ui=ui)
    with patch("core.ui_web_pagine.impostazioni.imposta") as salva:
        risultato = Pagine.a_telefono_https(p, {"valore": True})
        assert risultato["ok"] and ui.richieste == [True]
        salva.assert_called_once_with("web_tailscale_https", True)

    ui = UIFinta({"ok": False, "errore": "HTTPS Certificates non attivo"})
    p.app = SimpleNamespace(ui=ui)
    with patch("core.ui_web_pagine.impostazioni.imposta") as salva:
        risultato = Pagine.a_telefono_https(p, {"valore": True})
        assert not risultato["ok"] and "Certificates" in risultato["errore"]
        salva.assert_not_called()
    return "interruttore UI: persiste solo dopo Serve riuscito; errore non salva"


def prova_dati_pagina_telefono_esponono_https_solo_localmente():
    from types import SimpleNamespace
    from core.ui_web_pagine import Pagine
    p = object.__new__(Pagine)
    p.app = SimpleNamespace(ui=SimpleNamespace(httpd_tel=object(),
                             tailscale_stato=lambda: {"attivo": True, "nome_https": "https://my-pc.example.ts.net", "errore": ""}))
    p._mac_pc = lambda: "AA:BB:CC:DD:EE:FF"
    p._indirizzi_telefono = lambda: [{"dove": "Indirizzo sicuro (HTTPS)", "url": "https://my-pc.example.ts.net"}]
    dati = {"web_telefono": True, "web_pin": "123456", "web_tailscale_https": True, "web_sessioni": {}}
    with patch("core.ui_web_pagine.impostazioni.carica", return_value=dati):
        locale = Pagine.p_telefono_web(p, {})
        remoto = Pagine.p_telefono_web(p, {"_remoto": True})
    assert locale["tailscale_https"] and locale["tailscale"]["nome_https"] == "https://my-pc.example.ts.net"
    assert locale["indirizzi"][0]["url"].startswith("https://")
    # al telefono (già entrato col PIN) arriva solo l'indirizzo sicuro, per proporgli di passarci:
    # mai PIN, elenco indirizzi, dispositivi o stato di Tailscale
    # (più il MAC della scheda via cavo, per il risveglio del PC dall'app Android)
    assert remoto == {"attivo": True, "https": "https://my-pc.example.ts.net", "mac": "AA:BB:CC:DD:EE:FF"}
    dati_off = dict(dati, web_tailscale_https=False)
    with patch("core.ui_web_pagine.impostazioni.carica", return_value=dati_off):
        assert Pagine.p_telefono_web(p, {"_remoto": True}) == {"attivo": True, "https": "", "mac": "AA:BB:CC:DD:EE:FF"}
    return "pagina Telefono: link HTTPS e stato disponibili localmente; al telefono solo l'indirizzo sicuro, niente altro"


def prova_manifest_e_service_worker_senza_cache_api_video():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "ui_web", "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    assert "orientation" not in manifest
    assert manifest["start_url"] == "/" and manifest["scope"] == "/"
    for icona in manifest["icons"]:
        percorso = os.path.join(root, "ui_web", icona["src"].lstrip("/"))
        assert os.path.isfile(percorso)
        with open(percorso, "rb") as immagine:
            intestazione = immagine.read(24)
        assert intestazione[:8] == b"\x89PNG\r\n\x1a\n"
        assert struct.unpack(">II", intestazione[16:24]) == tuple(int(x) for x in icona["sizes"].split("x"))
    with open(os.path.join(root, "ui_web", "sw.js"), encoding="utf-8") as f:
        sw = f.read()
    # solo le aperture di pagina passano dal service worker (avviso «Il PC non risponde» generato al volo)
    assert 'e.request.mode !== "navigate"' in sw
    assert "caches.open" not in sw and "cache.put" not in sw and "cache.add" not in sw
    assert 'new URL(self.location.href).searchParams.get("lang")' in sw
    assert 'TESTI_OFFLINE.titolo' in sw and 'TESTI_OFFLINE.descrizione' in sw
    assert 'TESTI_OFFLINE.sveglia' in sw and 'TESTI_OFFLINE.nota' in sw
    assert "/api/" not in sw and "/api/video/" not in sw
    with open(os.path.join(root, "ui_web", "pagine.js"), encoding="utf-8") as f:
        js = f.read()
    assert "data-ts-https" in js and 'fai("telefono_https", { valore })' in js
    assert "login.tailscale.com/admin/dns" in js
    return "manifest PWA e icone valide; toggle HTTPS collegato; service worker non mette in cache API o video"


if __name__ == "__main__":
    for prova in (prova_eseguibile_trovato_senza_esecuzione, prova_subprocess_tailscale_completamente_simulato,
                  prova_serve_simulato_senza_funnel,
                  prova_stato_nome_https_e_istruzioni_dns, prova_rollback_serve_se_nome_https_assente,
                  prova_errore_privilegi_senza_elevazione,
                  prova_azione_interruttore_https_salva_solo_se_serve_ok,
                  prova_dati_pagina_telefono_esponono_https_solo_localmente,
                  prova_manifest_e_service_worker_senza_cache_api_video):
        print("OK", prova())
