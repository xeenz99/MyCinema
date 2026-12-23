"""TV e streaming: Jellyfin sul PC per guardare la libreria sulla TV, risveglio del PC dal riposo
quando la TV lo cerca (Wake on LAN) e PC tenuto sveglio mentre si guarda.

Jellyfin è gratuito e open source (jellyfin.org). Sulla TV Samsung (dal 2021) c'è l'app ufficiale nello store.
"""

import ctypes
from datetime import datetime, timezone
import hashlib
import json
import logging
import ntpath
import os
import re
import secrets
import socket
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from core import credenziali, impostazioni, profili

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PORTA = 8096
INDIRIZZO = f"http://127.0.0.1:{PORTA}"
CLIENTE = 'MediaBrowser Client="MyCinema", Device="PC", DeviceId="devicedesk-pc", Version="1.0"'
RILASCI = "https://api.github.com/repos/jellyfin/jellyfin-server-windows/releases/latest"


# --------------------------------------------------------------------------- utilità
def _ps(script, timeout=60):
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                       creationflags=NO_WINDOW)
    return r.stdout.strip()


def ip_locale():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "127.0.0.1"


def esegui_come_amministratore(script_ps, timeout=900):
    """Esegue uno script PowerShell elevato e legge il risultato scritto in un file temporaneo."""
    cartella = os.path.join(tempfile.gettempdir(), "dd_admin_" + secrets.token_hex(12))
    os.makedirs(cartella)
    file_script = os.path.join(cartella, "script.ps1")
    file_esito = os.path.join(cartella, "esito.txt")
    try:
        with open(file_script, "w", encoding="utf-8-sig") as f:
            f.write(f'$ESITO = "{file_esito}"\n' + script_ps)
        comando = (f"$p = Start-Process powershell -Verb RunAs -PassThru -WindowStyle Hidden -ArgumentList "
                   f"'-NoProfile','-ExecutionPolicy','Bypass','-File','\"{file_script}\"'; "
                   f"$p.WaitForExit({timeout * 1000})")
        _ps(comando, timeout=timeout + 30)
        try:
            os.stat(file_esito)
        except FileNotFoundError:
            raise RuntimeError("Operazione annullata: serve confermare la richiesta di Windows (amministratore).")
        except OSError as exc:
            logging.exception("verifica risultato operazione amministratore non riuscita")
            raise RuntimeError(f"Operazione amministratore: il risultato esiste ma non è accessibile "
                               f"({type(exc).__name__}: {exc}).") from exc
        try:
            with open(file_esito, encoding="utf-8-sig") as f:
                return f.read()
        except OSError as exc:
            logging.exception("lettura risultato operazione amministratore non riuscita")
            raise RuntimeError(f"Operazione amministratore: il risultato esiste ma non riesco a leggerlo "
                               f"({type(exc).__name__}: {exc}).") from exc
    finally:
        try:
            import shutil
            shutil.rmtree(cartella)
        except FileNotFoundError:
            pass
        except OSError:
            logging.exception("pulizia cartella temporanea operazione amministratore non riuscita")


# --------------------------------------------------------------------------- Jellyfin: installazione
def percorso_jellyfin():
    for base in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", ""),
                 os.environ.get("LOCALAPPDATA", "")):
        for rel in (r"Jellyfin\Server\jellyfin.exe", r"Jellyfin\jellyfin.exe"):
            p = os.path.join(base, rel)
            if base and os.path.exists(p):
                return p
    return None


def in_esecuzione():
    if impostazioni.carica().get("senza_jellyfin"):   # MyCinema fa da solo: non lo cerca nemmeno
        return None
    try:
        with urllib.request.urlopen(INDIRIZZO + "/System/Info/Public", timeout=3) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        return None


REPO = "https://repo.jellyfin.org/files/server/windows/latest-stable/amd64/"


def url_installer():
    """Indirizzo dell'installer ufficiale più recente: dal sito di Jellyfin, oppure dalle release su GitHub."""
    import re
    try:
        req = urllib.request.Request(REPO, headers={"User-Agent": "MyCinema"})
        with urllib.request.urlopen(req, timeout=20) as r:
            pagina = r.read().decode("utf-8", "replace")
        trovati = re.findall(r'href="([^"]*jellyfin_[^"/]*windows-x64\.exe)"', pagina)
        if trovati:
            nome = sorted(set(trovati))[-1]
            return urllib.parse.urljoin(REPO, nome), os.path.basename(nome)
    except Exception:
        pass
    req = urllib.request.Request(RILASCI.replace("/latest", "?per_page=10"),
                                 headers={"User-Agent": "MyCinema", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        rilasci = json.loads(r.read().decode("utf-8"))
    for ril in rilasci:
        for a in ril.get("assets", []):
            n = a.get("name", "").lower()
            if n.endswith(".exe") and ("x64" in n or "amd64" in n):
                return a["browser_download_url"], ril.get("tag_name", "")
    return None, None


def scarica_installer(log=print):
    """Scarica l'installer; se non si trova, None (si userà winget)."""
    url, versione = url_installer()
    if not url:
        return None
    log(f"Scarico Jellyfin {versione}…")
    p = os.path.join(tempfile.mkdtemp(prefix="dd_jf_"), os.path.basename(urllib.parse.urlparse(url).path))
    req = urllib.request.Request(url, headers={"User-Agent": "MyCinema"})
    with urllib.request.urlopen(req, timeout=60) as r, open(p, "wb") as f:
        while True:
            pezzo = r.read(1 << 20)
            if not pezzo:
                break
            f.write(pezzo)
    return p


def script_preparazione(installer=None, scheda=None, cartella_media=None):
    """Script da amministratore: installa Jellyfin, apre il firewall, attiva il risveglio dalla scheda di rete
    e dà a Jellyfin (che gira come servizio, con un account suo) il permesso di LEGGERE la cartella dei film."""
    righe = ["$out = @()"]
    if installer:
        righe += [f'$i = Start-Process "{installer}" -ArgumentList "/S" -PassThru -Wait',
                  '$out += "jellyfin=" + $i.ExitCode']
    elif installer is None and not percorso_jellyfin():   # riserva: winget, l'installatore di Windows
        righe += ['$w = Start-Process winget -ArgumentList "install","--id","Jellyfin.Server","-e","--silent",'
                  '"--accept-package-agreements","--accept-source-agreements" -PassThru -Wait -WindowStyle Hidden',
                  '$out += "winget=" + $w.ExitCode']
    righe += [
        'netsh advfirewall firewall delete rule name="Jellyfin (MyCinema)" | Out-Null',
        f'netsh advfirewall firewall add rule name="Jellyfin (MyCinema)" dir=in action=allow protocol=TCP '
        f'localport={PORTA} profile=private,domain | Out-Null',
        'netsh advfirewall firewall delete rule name="Jellyfin ricerca (MyCinema)" | Out-Null',
        'netsh advfirewall firewall add rule name="Jellyfin ricerca (MyCinema)" dir=in action=allow protocol=UDP '
        'localport=7359 profile=private,domain | Out-Null',
        '$out += "firewall=ok"',
        '# la rete di casa deve essere «privata», se no Windows blocca la TV',
        "Get-NetConnectionProfile | Where-Object { $_.NetworkCategory -eq 'Public' } | ForEach-Object { "
        "try { Set-NetConnectionProfile -InterfaceIndex $_.InterfaceIndex -NetworkCategory Private -ErrorAction Stop; "
        '$out += "rete=privata" } catch {} }',
    ]
    if cartella_media:
        righe += [
            f'$c = "{cartella_media}"',
            'New-Item -ItemType Directory -Force -Path (Join-Path $c "Serie TV"),(Join-Path $c "Anime"),'
            '(Join-Path $c "Film") | Out-Null',
            '$s = Get-CimInstance Win32_Service | Where-Object { $_.Name -like "*jellyfin*" } | Select-Object -First 1',
            '$acc = if ($s -and $s.StartName) { $s.StartName } else { "" }',
            '$out += "servizio=" + $acc',
            '# solo lettura (RX), per la cartella e tutto quello che contiene',
            'foreach ($sid in "*S-1-5-18","*S-1-5-19","*S-1-5-20") { icacls "$c" /grant "${sid}:(OI)(CI)RX" /T /C /Q '
            '| Out-Null }',
            'if ($acc -and $acc -notmatch "LocalSystem|LocalService|NetworkService") { icacls "$c" /grant '
            '"${acc}:(OI)(CI)RX" /T /C /Q | Out-Null }',
            '$out += "permessi=ok"',
        ]
    if scheda:
        righe += [
            f'$n = "{scheda}"',
            '# solo il «pacchetto magico» sveglia il PC: con il risveglio da traffico qualsiasi si riaccende da solo',
            'try { Set-NetAdapterPowerManagement -Name $n -WakeOnMagicPacket Enabled -WakeOnPattern Disabled '
            '-ErrorAction Stop; $out += "pm=ok" } catch { $out += "pm=" + $_.Exception.Message }',
            'try { Set-NetAdapterAdvancedProperty -Name $n -RegistryKeyword "*WakeOnMagicPacket" -RegistryValue 1 '
            '-ErrorAction Stop } catch {}',
            'try { Set-NetAdapterAdvancedProperty -Name $n -RegistryKeyword "*WakeOnPattern" -RegistryValue 0 '
            '-ErrorAction Stop } catch {}',
            '$d = (Get-NetAdapter -Name $n).InterfaceDescription',
            'powercfg /deviceenablewake "$d" | Out-Null',
            '$out += "wake=" + ((powercfg /devicequery wake_armed) -contains $d)',
        ]
    righe.append('$out -join "`n" | Out-File -FilePath $ESITO -Encoding utf8')
    return "\n".join(righe)


def avvia_server():
    """Avvia Jellyfin se è installato ma spento (con l'app vicino all'orologio, se c'è)."""
    if in_esecuzione():
        return True
    exe = percorso_jellyfin()
    if not exe:
        return False
    cartella = os.path.dirname(exe)
    tray = None
    for base, _, files in os.walk(cartella):
        for f in files:
            if f.lower() == "jellyfin.windows.tray.exe":
                tray = os.path.join(base, f)
    subprocess.Popen([tray] if tray else [exe], cwd=cartella, creationflags=NO_WINDOW | 0x00000008)  # DETACHED
    for _ in range(60):
        time.sleep(2)
        if in_esecuzione():
            return True
    return False


# --------------------------------------------------------------------------- Jellyfin: API
_ricordo = {}   # risposte di GET /Sessions per pochi secondi: più controlli nello stesso minuto fanno una sola domanda
RICORDO_S = 4


def dimentica_risposte():
    _ricordo.clear()


def _richiesta(metodo, percorso, corpo=None, token=None, timeout=30, *, server=None):
    if server is not None:
        return _richiesta_vera(metodo, percorso, corpo, token, timeout, server=server)
    if metodo == "GET" and percorso.startswith("/Sessions"):
        chiave = (percorso, token)
        v = _ricordo.get(chiave)
        if v and time.time() - v[0] < RICORDO_S:
            return v[1]
        r = _richiesta_vera(metodo, percorso, corpo, token, timeout)
        _ricordo[chiave] = (time.time(), r)
        if len(_ricordo) > 20:
            _ricordo.clear()
        return r
    return _richiesta_vera(metodo, percorso, corpo, token, timeout)


def _richiesta_vera(metodo, percorso, corpo=None, token=None, timeout=30, *, server=None):
    intest = {"Content-Type": "application/json",
              "Authorization": CLIENTE + (f', Token="{token}"' if token else "")}
    dati = json.dumps(corpo).encode("utf-8") if corpo is not None else None
    req = urllib.request.Request((server or INDIRIZZO) + percorso, data=dati, method=metodo, headers=intest)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            testo = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        dettaglio = exc.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"Jellyfin ha risposto {exc.code} a {percorso.split('?')[0]}: {dettaglio}") from exc
    return json.loads(testo) if testo.strip().startswith(("{", "[")) else None


def diagnostica_porta_rete(ip, timeout=2):
    """Controlla se Jellyfin accetta connessioni TCP dal PC e dal suo IP LAN."""
    def prova(host):
        try:
            with socket.create_connection((host, PORTA), timeout=timeout):
                return True
        except OSError:
            return False

    if not ip or ip == "127.0.0.1":
        return {"stato": "ip_locale_non_disponibile", "locale": None, "rete": None}
    locale = prova("127.0.0.1")
    if not locale:
        return {"stato": "server_non_raggiungibile", "locale": False, "rete": False}
    rete = prova(ip)
    if rete:
        return {"stato": "raggiungibile_in_rete", "locale": True, "rete": True}
    return {"stato": "rete_non_raggiungibile", "locale": True, "rete": False}


def interpreta_regole_firewall(output, profilo_rete=None):
    """Classifica regole TCP 8096 per profilo di rete e ambito indirizzi remoti."""
    try:
        regole = json.loads(output or "[]")
    except (TypeError, ValueError):
        return {"stato": "non_verificabile"}
    if isinstance(regole, dict):
        regole = [regole]
    valide = []
    for r in regole if isinstance(regole, list) else []:
        if not isinstance(r, dict):
            continue
        profili = {x.strip().lower() for x in str(r.get("Profile") or "").replace(";", ",").split(",")}
        remoti = {x.strip().lower() for x in str(r.get("RemoteAddress") or "").replace(";", ",").split(",")}
        profilo_ok = "any" in profili or (profilo_rete or "").lower() in profili
        ambito_ok = bool(remoti & {"any", "localsubnet", "local subnet"})
        valide.append((profilo_ok, ambito_ok, sorted(profili), sorted(remoti)))
    if not valide:
        return {"stato": "regola_non_trovata"}
    if any(p and a for p, a, _, _ in valide):
        return {"stato": "regola_consentita"}
    return {"stato": "regola_limitata",
            "profili": sorted({x for _, _, ps, _ in valide for x in ps}),
            "ambiti": sorted({x for _, _, _, rs in valide for x in rs})}


def diagnostica_firewall(profilo_rete=None, timeout=8):
    """Legge regole Windows Firewall per TCP 8096 senza modificarle."""
    script = (
        "$out = @(); "
        "$rules = Get-NetFirewallRule -Direction Inbound -Enabled True -Action Allow -ErrorAction Stop; "
        "foreach ($rule in $rules) { "
        "$ports = Get-NetFirewallPortFilter -AssociatedNetFirewallRule $rule -ErrorAction SilentlyContinue; "
        "$addresses = Get-NetFirewallAddressFilter -AssociatedNetFirewallRule $rule -ErrorAction SilentlyContinue; "
        "foreach ($port in $ports) { if ($port.Protocol -eq 'TCP' -and $port.LocalPort -eq '8096') { "
        "$out += [pscustomobject]@{ Profile=[string]$rule.Profile; RemoteAddress=([string]$addresses.RemoteAddress -join ',') } } } }; "
        "ConvertTo-Json -InputObject @($out) -Compress"
    )
    try:
        return interpreta_regole_firewall(_ps(script, timeout=timeout), profilo_rete)
    except Exception:
        logging.exception("verifica regole firewall Jellyfin")
        return {"stato": "non_verificabile"}



def interpreta_ascolto_jellyfin(output):
    """Classifica gli indirizzi locali sui quali Jellyfin risulta in ascolto."""
    testo = (output or "").strip()
    if not testo:
        return {"stato": "nessun_ascolto", "indirizzi": []}
    try:
        indirizzi = json.loads(testo)
    except (TypeError, ValueError):
        indirizzi = [r.strip().strip('"') for r in testo.splitlines() if r.strip()]
    if isinstance(indirizzi, str):
        indirizzi = [indirizzi]
    indirizzi = sorted({str(x).strip() for x in indirizzi if str(x).strip()})
    if not indirizzi:
        return {"stato": "nessun_ascolto", "indirizzi": []}
    loopback = {"127.0.0.1", "::1"}
    generici = {"0.0.0.0", "::", "0:0:0:0:0:0:0:0"}
    if any(x in generici for x in indirizzi):
        stato = "tutte_interfacce"
    elif all(x in loopback for x in indirizzi):
        stato = "solo_locale"
    else:
        stato = "indirizzo_specifico"
    return {"stato": stato, "indirizzi": indirizzi}


def diagnostica_ascolto_jellyfin(timeout=8):
    """Legge in sola lettura gli indirizzi TCP in ascolto sulla porta Jellyfin."""
    script = (
        "$a = @(Get-NetTCPConnection -State Listen -LocalPort 8096 -ErrorAction Stop | "
        "Select-Object -ExpandProperty LocalAddress -Unique); "
        "ConvertTo-Json -InputObject $a -Compress"
    )
    try:
        return interpreta_ascolto_jellyfin(_ps(script, timeout=timeout))
    except Exception:
        logging.exception("verifica interfacce di ascolto Jellyfin")
        return {"stato": "non_verificabile", "indirizzi": []}


def diagnostica_accesso(token, timeout=5):
    """Verifica l'autenticazione Jellyfin senza esporre il token."""
    intestazioni = {"Authorization": CLIENTE + (', Token="' + str(token) + '"' if token else "")}
    richiesta = urllib.request.Request(INDIRIZZO + "/Users/Me", headers=intestazioni)
    try:
        with urllib.request.urlopen(richiesta, timeout=timeout) as risposta:
            return {"stato": "ok"} if risposta.status == 200 else {"stato": "api_non_disponibile", "codice": risposta.status}
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            return {"stato": "token_non_valido", "codice": exc.code}
        return {"stato": "api_non_disponibile", "codice": exc.code}
    except (urllib.error.URLError, TimeoutError, socket.timeout, ConnectionError, OSError):
        return {"stato": "rete_non_raggiungibile"}
    except Exception:
        logging.exception("diagnostica accesso Jellyfin")
        return {"stato": "api_non_disponibile"}


def autentica_profilo(utente, password, profilo_id=None):
    """Autentica un account Jellyfin, verifica l'ID server e salva i segreti con DPAPI."""
    if not isinstance(utente, str) or not utente.strip() or not isinstance(password, str) or not password:
        raise ValueError("Inserisci nome utente e password Jellyfin.")
    profilo_id = profilo_id or profili.id_attivo()
    registro_precedente = profili.carica()
    voce = next((v for v in registro_precedente["profili"] if v["id"] == profilo_id), None)
    if voce is None:
        raise KeyError("Profilo MyCinema non trovato.")
    accesso = _richiesta("POST", "/Users/AuthenticateByName",
                         {"Username": utente.strip(), "Pw": password})
    token = accesso.get("AccessToken") if isinstance(accesso, dict) else None
    if not isinstance(token, str) or not token:
        raise RuntimeError("Jellyfin non ha restituito un token di accesso valido.")
    identita = _richiesta("GET", "/Users/Me", token=token, timeout=10)
    uid = identita.get("Id") if isinstance(identita, dict) else None
    nome_verificato = identita.get("Name") if isinstance(identita, dict) else None
    id_accesso = (accesso.get("User") or {}).get("Id") if isinstance(accesso, dict) else None
    if not isinstance(uid, str) or not uid or (id_accesso and id_accesso != uid):
        raise RuntimeError("Jellyfin non ha confermato un'identità utente coerente.")
    nuovo = dict(registro_precedente)
    profilo = next(v for v in nuovo["profili"] if v["id"] == profilo_id)
    if any(v["id"] != profilo_id and v.get("jellyfin_id") == uid for v in nuovo["profili"]):
        raise ValueError("Questo account Jellyfin è già associato a un altro profilo MyCinema.")
    profilo["jellyfin_id"] = uid
    profilo["jellyfin_utente"] = str(nome_verificato or utente).strip()
    try:
        profili.salva(nuovo)
        credenziali.salva(profilo_id, {"utente": utente.strip(), "password": password,
                                       "token": token, "jellyfin_id": uid})
    except Exception:
        # Se la cifratura fallisce, ripristina il registro precedente: niente profilo
        # associato a un account per il quale non è stato salvato il segreto.
        profili.salva(registro_precedente)
        raise
    if profilo_id == "principale":
        imp = impostazioni.carica()
        for chiave in ("jellyfin_password", "jellyfin_token", "jellyfin_id"):
            imp.pop(chiave, None)
        impostazioni.salva(imp)
    return {"utente": str(nome_verificato or utente).strip(), "id": uid, "token": token}


def crea_profilo_autenticato(nome, utente, password):
    """Crea un nuovo profilo solo dopo autenticazione e verifica dell'ID restituito da Jellyfin."""
    if not isinstance(nome, str) or not nome.strip():
        raise ValueError("Inserisci un nome per il profilo.")
    if not isinstance(utente, str) or not utente.strip() or not isinstance(password, str) or not password:
        raise ValueError("Inserisci nome utente e password Jellyfin.")
    accesso = _richiesta("POST", "/Users/AuthenticateByName",
                         {"Username": utente.strip(), "Pw": password})
    token = accesso.get("AccessToken") if isinstance(accesso, dict) else None
    if not isinstance(token, str) or not token:
        raise RuntimeError("Jellyfin non ha restituito un token di accesso valido.")
    identita = _richiesta("GET", "/Users/Me", token=token, timeout=10)
    uid = identita.get("Id") if isinstance(identita, dict) else None
    nome_verificato = identita.get("Name") if isinstance(identita, dict) else None
    id_accesso = (accesso.get("User") or {}).get("Id") if isinstance(accesso, dict) else None
    if not isinstance(uid, str) or not uid or (id_accesso and id_accesso != uid):
        raise RuntimeError("Jellyfin non ha confermato un'identità utente coerente.")
    registro_precedente = profili.carica()
    if any(v.get("jellyfin_id") == uid for v in registro_precedente["profili"]):
        raise ValueError("Questo account Jellyfin è già associato a un profilo MyCinema.")
    try:
        voce = profili.crea(nome.strip(), uid, str(nome_verificato or utente).strip())
        credenziali.salva(voce["id"], {"utente": utente.strip(), "password": password,
                                       "token": token, "jellyfin_id": uid})
    except Exception:
        profili.salva(registro_precedente)
        raise
    return voce


def verifica_profilo(profilo_id):
    """Verifica le credenziali cifrate di un profilo senza cambiarlo in quello attivo."""
    voce = next((v for v in profili.elenco() if v["id"] == profilo_id), None)
    if voce is None:
        raise KeyError("Profilo MyCinema non trovato.")
    archivio = credenziali.carica(profilo_id)
    if archivio is None and profilo_id == "principale":
        # Se il profilo principale conserva ancora le vecchie impostazioni globali,
        # migra il token soltanto dopo averne verificato l'identità sul server.
        imp = impostazioni.carica()
        token_legacy = imp.get("jellyfin_token")
        if token_legacy:
            identita_legacy = _richiesta("GET", "/Users/Me", token=token_legacy, timeout=10)
            uid_legacy = identita_legacy.get("Id") if isinstance(identita_legacy, dict) else None
            if not isinstance(uid_legacy, str) or not uid_legacy:
                raise RuntimeError("Non posso verificare il vecchio account Jellyfin del profilo principale.")
            if voce.get("jellyfin_id") and voce["jellyfin_id"] != uid_legacy:
                raise RuntimeError("Il vecchio token non corrisponde al profilo principale registrato.")
            nome_legacy = str(identita_legacy.get("Name") or imp.get("jellyfin_utente") or "Utente")
            registro_precedente = profili.carica()
            try:
                profili.aggiorna_identita("principale", uid_legacy, nome_legacy)
                credenziali.salva("principale", {"utente": nome_legacy,
                                                 "password": str(imp.get("jellyfin_password") or ""),
                                                 "token": token_legacy, "jellyfin_id": uid_legacy})
            except Exception:
                profili.salva(registro_precedente)
                raise
            for chiave in ("jellyfin_password", "jellyfin_token", "jellyfin_id"):
                imp.pop(chiave, None)
            impostazioni.salva(imp)
            archivio = credenziali.carica("principale")
            voce = next(v for v in profili.elenco() if v["id"] == "principale")
    if not isinstance(archivio, dict) or not isinstance(archivio.get("token"), str):
        raise RuntimeError("Questo profilo non ha credenziali Jellyfin salvate.")
    identita = _richiesta("GET", "/Users/Me", token=archivio["token"], timeout=10)
    uid = identita.get("Id") if isinstance(identita, dict) else None
    if not isinstance(uid, str) or not uid or uid != voce.get("jellyfin_id") or uid != archivio.get("jellyfin_id"):
        raise RuntimeError("L'account autenticato non coincide con l'identità registrata per questo profilo.")
    return True


def token_disponibile():
    """Controlla localmente se il profilo ha un token salvato, senza chiamare Jellyfin."""
    try:
        if impostazioni.carica().get("senza_jellyfin"):
            return False
        profilo = profili.attivo()
        archivio = credenziali.carica(profilo["id"])
        if archivio is not None:
            token = archivio.get("token")
            uid = archivio.get("jellyfin_id")
            return bool(isinstance(token, str) and token and
                        (not uid or not profilo.get("jellyfin_id") or uid == profilo.get("jellyfin_id")))
        return profilo["id"] == "principale" and bool(impostazioni.carica().get("jellyfin_token"))
    except Exception:
        return False


def token_attivo():
    """Legge il token del profilo attivo senza rete e senza modificare dati o credenziali."""
    if impostazioni.carica().get("senza_jellyfin"):
        return None
    profilo = profili.attivo()
    archivio = credenziali.carica(profilo["id"])
    if archivio is not None:
        token = archivio.get("token")
        if not isinstance(token, str) or not token:
            raise RuntimeError("Archivio credenziali del profilo privo di un token valido.")
        uid = archivio.get("jellyfin_id")
        if uid and profilo.get("jellyfin_id") and profilo.get("jellyfin_id") != uid:
            raise RuntimeError("L'identità dell'archivio credenziali non coincide con il profilo attivo.")
        return token
    # Compatibilità in sola lettura: il vecchio token globale appartiene solo al profilo principale.
    if profilo["id"] != "principale":
        return None
    token = impostazioni.carica().get("jellyfin_token")
    if token is not None and (not isinstance(token, str) or not token):
        raise RuntimeError("Il token Jellyfin legacy non è valido.")
    return token


def migra_credenziali_legacy():
    """Migra esplicitamente le credenziali legacy dopo verifica Jellyfin; non è una funzione di lettura."""
    profilo = profili.attivo()
    profilo_id = profilo["id"]
    archivio = credenziali.carica(profilo_id)
    imp = impostazioni.carica()

    if archivio is not None:
        token = archivio.get("token")
        if not isinstance(token, str) or not token:
            raise RuntimeError("Archivio credenziali del profilo privo di un token valido.")
        uid = archivio.get("jellyfin_id")
        if not profilo.get("jellyfin_id"):
            identita = _richiesta("GET", "/Users/Me", token=token, timeout=10)
            verificato = identita.get("Id") if isinstance(identita, dict) else None
            if not isinstance(verificato, str) or not verificato or (uid and verificato != uid):
                raise RuntimeError("Non posso associare il token all'identità del profilo: verifica Jellyfin non riuscita.")
            profili.aggiorna_identita(profilo_id, verificato,
                                      str(identita.get("Name") or archivio.get("utente") or profilo["nome"]))
        if profilo_id == "principale" and any(k in imp for k in ("jellyfin_password", "jellyfin_token", "jellyfin_id")):
            for chiave in ("jellyfin_password", "jellyfin_token", "jellyfin_id"):
                imp.pop(chiave, None)
            impostazioni.salva(imp)
        return token

    if profilo_id != "principale":
        return None
    token = imp.get("jellyfin_token")
    if not token:
        return None
    identita = _richiesta("GET", "/Users/Me", token=token, timeout=10)
    uid = identita.get("Id") if isinstance(identita, dict) else None
    if not isinstance(uid, str) or not uid:
        raise RuntimeError("Non posso migrare il vecchio token: Jellyfin non ha verificato l'identità.")
    registro_precedente = profili.carica()
    nome = str(identita.get("Name") or imp.get("jellyfin_utente") or "Utente")
    try:
        profili.aggiorna_identita("principale", uid, nome)
        credenziali.salva("principale", {"utente": str(identita.get("Name") or imp.get("jellyfin_utente") or ""),
                                         "password": str(imp.get("jellyfin_password") or ""),
                                         "token": token, "jellyfin_id": uid})
    except Exception:
        profili.salva(registro_precedente)
        raise
    for chiave in ("jellyfin_password", "jellyfin_token", "jellyfin_id"):
        imp.pop(chiave, None)
    impostazioni.salva(imp)
    return token


def configurato():
    info = in_esecuzione()
    return bool(info and info.get("StartupWizardCompleted"))


def configura(cartella_media, log=print):
    """Completa la prima configurazione (in italiano), crea l'utente e le librerie Serie TV, Anime e Film.
    Restituisce {utente, password, token}."""
    imp = impostazioni.carica()
    utente = imp.get("jellyfin_utente") or "casa"
    archivio = credenziali.carica("principale")
    password = imp.get("jellyfin_password") or (archivio or {}).get("password") or ""
    info = in_esecuzione() or {}
    if info.get("StartupWizardCompleted") and not password and archivio and archivio.get("token"):
        token = token_attivo()
        librerie(cartella_media, token, log)
        return {"utente": archivio.get("utente") or utente, "password": "", "token": token}
    if info.get("StartupWizardCompleted") and not password:
        raise RuntimeError("Jellyfin è già configurato ma manca una credenziale salvata. Accedi al profilo Jellyfin.")
    if not password:
        password = secrets.token_urlsafe(9)
    if not info.get("StartupWizardCompleted"):
        log("Prima configurazione di Jellyfin (in italiano)…")
        for _ in range(10):   # appena installato il server può non essere ancora pronto
            try:
                _richiesta("GET", "/Startup/User")
                break
            except Exception:
                time.sleep(3)
        try:
            _richiesta("POST", "/Startup/Configuration", {"UICulture": "it", "MetadataCountryCode": "IT",
                                                         "PreferredMetadataLanguage": "it", "ServerName": "PC di casa"})
        except Exception:
            pass
        _richiesta("POST", "/Startup/User", {"Name": utente, "Password": password})
        try:
            _richiesta("POST", "/Startup/RemoteAccess", {"EnableRemoteAccess": True})
        except Exception:
            pass
        _richiesta("POST", "/Startup/Complete")
        impostazioni.imposta("jellyfin_utente", utente)
    accesso = autentica_profilo(utente, password, "principale")
    token = accesso["token"]
    librerie(cartella_media, token, log)
    return {"utente": accesso["utente"], "password": password, "token": token}


def librerie(cartella_media, token, log=print):
    """Crea (se mancano) le librerie per le cartelle Serie TV, Anime e Film ordinate da MyCinema."""
    esistenti = _richiesta("GET", "/Library/VirtualFolders", token=token) or []
    percorsi_usati = {os.path.normcase(p) for v in esistenti for p in v.get("Locations", [])}
    nomi_usati = {v.get("Name") for v in esistenti}
    for nome, sottocartella, tipo in (("Serie TV", "Serie TV", "tvshows"), ("Anime", "Anime", "tvshows"),
                                      ("Film", "Film", "movies")):
        p = os.path.join(cartella_media, sottocartella)
        os.makedirs(p, exist_ok=True)
        if os.path.normcase(p) in percorsi_usati or nome in nomi_usati:
            continue
        log(f"Creo la libreria «{nome}»…")
        opzioni = {"PreferredMetadataLanguage": "it", "MetadataCountryCode": "IT"}
        tentativi = [   # le versioni di Jellyfin vogliono la richiesta in modi un po' diversi
            (urllib.parse.urlencode({"name": nome, "collectionType": tipo, "refreshLibrary": "true"}),
             {"LibraryOptions": {**opzioni, "PathInfos": [{"Path": p}]}}),
            (urllib.parse.urlencode({"name": nome, "collectionType": tipo, "paths": p, "refreshLibrary": "true"}),
             {"LibraryOptions": opzioni}),
            (urllib.parse.urlencode({"name": nome, "collectionType": tipo, "paths": p, "refreshLibrary": "true"}), {}),
        ]
        errori = []
        for q, corpo in tentativi:
            try:
                _richiesta("POST", f"/Library/VirtualFolders?{q}", corpo, token=token)
                break
            except RuntimeError as exc:
                errori.append(str(exc))
        else:
            raise RuntimeError(f"Libreria «{nome}» non creata: {errori[-1]}{registro_jellyfin()}")


def aggiungi_percorso_librerie(cartella, token=None, log=print):
    """Fa leggere a Jellyfin anche le cartelle «Serie TV», «Anime» e «Film» dentro `cartella`, aggiungendole alle
    librerie con quel nome (le cartelle vecchie restano). Crea le librerie che mancano. Restituisce i nomi aggiornati."""
    token = token or _token()
    esistenti = _richiesta("GET", "/Library/VirtualFolders", token=token) or []
    per_nome = {v.get("Name"): v for v in esistenti}
    fatte = []
    for nome in ("Serie TV", "Anime", "Film"):
        p = os.path.join(cartella, nome)
        os.makedirs(p, exist_ok=True)
        lib = per_nome.get(nome)
        if not lib:
            continue   # la crea librerie() qui sotto
        if os.path.normcase(p) in {os.path.normcase(x) for x in lib.get("Locations", [])}:
            continue
        log(f"Aggiungo {p} alla libreria «{nome}»…")
        _richiesta("POST", "/Library/VirtualFolders/Paths?refreshLibrary=true",
                   {"Name": nome, "PathInfo": {"Path": p}}, token=token)
        fatte.append(nome)
    librerie(cartella, token, log)
    return fatte


def registro_jellyfin(righe=25):
    """Le ultime righe del registro di Jellyfin che parlano di errori (per capire cosa non va)."""
    for base in (os.environ.get("LOCALAPPDATA", ""), os.environ.get("ProgramData", "")):
        for rel in (r"jellyfin\log", r"Jellyfin\Server\log"):
            cartella = os.path.join(base, rel)
            if not os.path.isdir(cartella):
                continue
            files = sorted((os.path.join(cartella, f) for f in os.listdir(cartella)), key=os.path.getmtime)
            if not files:
                continue
            try:
                with open(files[-1], encoding="utf-8", errors="replace") as f:
                    testo = f.readlines()
            except OSError:
                continue
            utili = [r.rstrip() for r in testo if "ERR" in r or "Exception" in r or "VirtualFolder" in r]
            return "\n--- registro Jellyfin ---\n" + "\n".join(utili[-righe:])
    return ""


_refresh = {"ultimo": 0.0, "timer": None}
REFRESH_MIN_S = 60   # una lettura completa della libreria al massimo al minuto


ARRIVO_CONTROLLI_S = (90, 300)   # dopo quanto controllo che Jellyfin abbia davvero visto i file nuovi


def _visibili(nuovi):
    ind = _indice_jellyfin(forza=True)
    noti = ind["percorsi"]
    return bool(nuovi) and all(os.path.normcase(os.path.abspath(p)) in noti for p in nuovi)


_arrivo_lock = threading.Lock()
_arrivo_progress = {"generation": 0, "state": None, "count": 0}


def stato_arrivo():
    with _arrivo_lock:
        return {k: _arrivo_progress[k] for k in ("state", "count")}


def _inizia_arrivo(count):
    with _arrivo_lock:
        generation = _arrivo_progress["generation"] + 1
        _arrivo_progress.update(generation=generation, state="waiting", count=count)

    def update(state):
        with _arrivo_lock:
            if _arrivo_progress["generation"] == generation:
                _arrivo_progress["state"] = state
    return update


def controlla_arrivo(nuovi, stop=None, attese=ARRIVO_CONTROLLI_S, log=logging.info, avanzamento=None, solo_verifica=False):
    """Jellyfin a volte aspetta parecchio prima di leggere i file appena arrivati (soprattutto una serie nuova).
    Dopo un minuto e mezzo controllo: se non li vede, rileggo solo la libreria che li contiene; se ancora niente,
    tutta la libreria. Ritorna True se alla fine li vede."""
    def esito(stato):
        if avanzamento:
            try:
                avanzamento(stato)
            except Exception:
                logging.debug("Jellyfin arrival progress callback", exc_info=True)
        return stato == "verified"

    esito("waiting")
    for n, attesa in enumerate(attese):
        if stop is not None and stop.wait(attesa):
            return esito("interrupted")
        if stop is None:
            time.sleep(attesa)
        if stop is not None and stop.is_set():
            return esito("interrupted")
        esito("checking")
        try:
            if _visibili(nuovi):
                return esito("verified")
            if solo_verifica:
                continue
            tok = _token()
            if n == 0:
                libreria = None
                for lib in _richiesta("GET", "/Library/VirtualFolders", token=tok, timeout=10) or []:
                    for luogo in lib.get("Locations") or []:
                        base = os.path.normcase(os.path.abspath(luogo))
                        if os.path.normcase(os.path.abspath(nuovi[0])).startswith(base + os.sep):
                            libreria = lib
                if libreria and libreria.get("ItemId"):
                    log(f"Jellyfin non vede ancora i file nuovi: rileggo la libreria «{libreria.get('Name')}»")
                    _richiesta("POST", f"/Items/{libreria['ItemId']}/Refresh?Recursive=true"
                                       "&MetadataRefreshMode=Default&ImageRefreshMode=Default", token=tok, timeout=15)
                    continue
            log("Jellyfin non vede ancora i file nuovi: rileggo tutta la libreria")
            _aggiorna_ora(tok, stop=stop)
        except Exception:
            logging.exception("controllo arrivo su Jellyfin")
    if stop is not None and stop.is_set():
        return esito("interrupted")
    try:
        return esito("verified" if _visibili(nuovi) else "unverified")
    except Exception:
        return esito("unverified")


def _aggiorna_ora(token, stop=None):
    _refresh["timer"] = None
    if stop is not None and stop.is_set():
        return
    _refresh["ultimo"] = time.time()
    try:
        _richiesta("POST", "/Library/Refresh", token=token)
        with _indice_lock:
            _indice["t"] = 0
    except Exception:
        pass


def aggiorna_librerie(percorsi=None, stop=None):
    """Dice a Jellyfin che i file sono cambiati.
    percorsi: [(percorso, "Created" | "Deleted" | "Modified")] → Jellyfin rilegge solo quei file (leggero).
    Senza percorsi (o se la richiesta mirata non va) rilegge tutta la libreria, ma non più di una volta al
    minuto: più richieste ravvicinate (Raccolta, pulizia, audio…) diventano una sola lettura."""
    if stop is not None and stop.is_set():
        return
    token = token_attivo()
    if not token or not in_esecuzione():
        return
    nuovi = []
    if percorsi:
        if stop is not None and stop.is_set():
            return
        nuovi = [p for p, t in percorsi if t == "Created"]
        # anche le cartelle nuove (serie e stagione): per una serie appena arrivata Jellyfin le cerca lì
        cartelle = set()
        for p in nuovi:
            cartella = ntpath.dirname(p)   # ntpath: va con «\\» e con «/», anche nelle prove su Linux
            if cartella:
                cartelle.add(cartella)
                if re.match(r"(stagione|season|specials|speciali)\b", ntpath.basename(cartella), re.I):
                    cartelle.add(ntpath.dirname(cartella))   # la cartella della serie
        cartelle = sorted(c for c in cartelle if c)
        try:
            _richiesta("POST", "/Library/Media/Updated",
                       {"Updates": [{"Path": c, "UpdateType": "Created"} for c in cartelle] +
                                   [{"Path": p, "UpdateType": t} for p, t in percorsi]}, token=token, timeout=15)
            with _indice_lock:
                _indice["t"] = 0   # i file sono cambiati: la mappa file → id va riletta
            if nuovi:
                threading.Thread(target=controlla_arrivo, args=(nuovi,), kwargs={"stop": stop, "avanzamento": _inizia_arrivo(len(nuovi))},
                                 daemon=True, name="jellyfin-arrivo").start()
            return
        except Exception:
            logging.info("Jellyfin: aggiornamento mirato non riuscito, rileggo tutta la libreria")
    if stop is not None and stop.is_set():
        return
    if nuovi:
        threading.Thread(target=controlla_arrivo, args=(nuovi,),
                         kwargs={"stop": stop, "avanzamento": _inizia_arrivo(len(nuovi)), "solo_verifica": True},
                         daemon=True, name="jellyfin-arrivo").start()
    if _refresh["timer"] is not None:
        return   # ce n\'è già una in attesa: basta quella
    attesa = REFRESH_MIN_S - (time.time() - _refresh["ultimo"])
    if attesa <= 0:
        _aggiorna_ora(token, stop=stop)
    else:
        t = threading.Timer(attesa, _aggiorna_ora, args=(token, stop))
        t.daemon = True
        _refresh["timer"] = t
        t.start()


def fotografia_visione():
    """Riproduzioni per sessione e account registrato, senza cambiare il profilo attivo.

    None indica che non è stato possibile verificare lo stato: è diverso
    dall'assenza confermata di riproduzioni.
    """
    token = token_attivo()
    if not token:
        return set()
    try:
        sessioni = _richiesta("GET", "/Sessions?activeWithinSeconds=600", token=token, timeout=5)
        if not isinstance(sessioni, list):
            return None
        associati = {p["jellyfin_id"]: p["id"] for p in profili.elenco() if p.get("jellyfin_id")}
        return {(s.get("Id"), s["NowPlayingItem"].get("Id"), associati.get(s.get("UserId")))
                for s in sessioni if isinstance(s, dict) and isinstance(s.get("NowPlayingItem"), dict)
                and s["NowPlayingItem"].get("Id")}
    except Exception:
        return None


def in_visione():
    """Gli ID di quello che si sta guardando adesso, anche in pausa."""
    return {item for _, item, _ in fotografia_visione() or set()}


def sta_guardando():
    """True se qualcuno sta guardando qualcosa da Jellyfin (anche in pausa)."""
    return bool(in_visione())


# --------------------------------------------------------------------------- risveglio e riposo
def scheda_di_rete():
    """La scheda di rete via cavo collegata: {nome, descrizione, mac, velocita, bus, wol_magic, wol_pattern}."""
    script = ("$a = Get-NetAdapter -Physical | Where-Object { $_.Status -eq 'Up' -and $_.MediaType -eq '802.3' } | "
              "Sort-Object -Property LinkSpeed -Descending | Select-Object -First 1; if ($a) { "
              "$p = Get-NetAdapterPowerManagement -Name $a.Name -ErrorAction SilentlyContinue; "
              "$h = Get-NetAdapterHardwareInfo -Name $a.Name -ErrorAction SilentlyContinue; "
              "[pscustomobject]@{nome=$a.Name; descrizione=$a.InterfaceDescription; mac=$a.MacAddress; "
              "velocita=$a.LinkSpeed; bus=$(if ($h) { $h.BusNumber } else { $null }); "
              "pnp=$a.PnPDeviceID; wol_magic=\"$($p.WakeOnMagicPacket)\"; wol_pattern=\"$($p.WakeOnPattern)\"} "
              "| ConvertTo-Json }")
    try:
        out = _ps(script)
        d = json.loads(out) if out else None
    except Exception:
        return None
    if d:
        d["usb"] = str(d.get("pnp", "")).upper().startswith("USB")
        try:
            armati = subprocess.run(["powercfg", "/devicequery", "wake_armed"], capture_output=True, text=True,
                                    encoding="utf-8", errors="replace", creationflags=NO_WINDOW, timeout=20).stdout
            desc = (d.get("descrizione") or "").strip().lower()
            righe = [r.strip().lower() for r in armati.splitlines() if r.strip()]
            # stessa scheda anche se Windows aggiunge «#2» o accorcia il nome
            d["sveglia_attiva"] = bool(desc) and any(r == desc or r.startswith(desc[:28]) or desc.startswith(r[:28])
                                                     for r in righe)
        except Exception:
            d["sveglia_attiva"] = None
    return d


def script_blocchi_sospensione():
    """Script da amministratore: trova i programmi che impediscono la sospensione (powercfg /requests, per esempio
    Logitech G HUB con la «modalità assenza») e dice a Windows di ignorarli. Il programma continua a funzionare."""
    return "\n".join([
        "$out = @()",
        "$sezione = ''",
        "foreach ($r in (powercfg /requests)) {",
        "  if ($r -match '^([A-Z]+):\\s*$') { $sezione = $Matches[1]; continue }",
        "  if ($sezione -in 'AWAYMODE','SYSTEM' -and $r -match '^\\[PROCESS\\]\\s+(.+)$') {",
        "    $exe = Split-Path $Matches[1] -Leaf",
        "    if ($exe -match 'devicedesk|mycinema|jellyfin') { continue }",
        "    powercfg /requestsoverride PROCESS $exe AWAYMODE SYSTEM EXECUTION | Out-Null",
        "    $out += \"ignorato=$exe ($sezione)\"",
        "  }",
        "}",
        "if (-not $out) { $out += 'nessuno' }",
        '$out -join "`n" | Out-File -FilePath $ESITO -Encoding utf8',
    ])


def profilo_rete():
    """Tipo della rete a cui è collegato il PC: 'Public', 'Private' o 'DomainAuthenticated' (None se non si sa).
    Con una rete «pubblica» Windows blocca la TV anche se la porta di Jellyfin è aperta."""
    try:
        out = _ps("(Get-NetConnectionProfile | Where-Object { $_.IPv4Connectivity -ne 'Disconnected' } | "
                  "Select-Object -ExpandProperty NetworkCategory) -join ','")
    except Exception:
        return None
    tipi = [t.strip() for t in out.split(",") if t.strip()]
    if not tipi:
        return None
    return "Public" if "Public" in tipi else tipi[0]


def script_rete_privata():
    """Script da amministratore: segna come «privata» la rete di casa (quella usata per uscire su Internet)."""
    return "\n".join([
        "$out = @()",
        "Get-NetConnectionProfile | Where-Object { $_.NetworkCategory -eq 'Public' } | ForEach-Object { "
        "try { Set-NetConnectionProfile -InterfaceIndex $_.InterfaceIndex -NetworkCategory Private -ErrorAction Stop; "
        "$out += \"privata=\" + $_.InterfaceAlias } catch { $out += \"errore=\" + $_.Exception.Message } }",
        '$out -join "`n" | Out-File -FilePath $ESITO -Encoding utf8',
    ])


def stati_riposo():
    """Cosa supporta il PC: 'S3' (riposo classico) e/o 'S0' (Modern Standby)."""
    try:
        out = subprocess.run(["powercfg", "/a"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                             creationflags=NO_WINDOW, timeout=20).stdout
    except Exception:
        return []
    parte = out.split("\n\n")[0] if out else ""
    stati = []
    if "S3" in parte:
        stati.append("S3")
    if "S0" in parte:
        stati.append("S0")
    return stati


def imposta_riposo(minuti):
    """Riposo automatico dopo «minuti» senza uso (0 = mai), con il PC alla corrente."""
    subprocess.run(["powercfg", "/change", "standby-timeout-ac", str(int(minuti))], timeout=20, capture_output=True,
                   creationflags=NO_WINDOW)


ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001


def tieni_sveglio(si):
    """Impedisce il riposo finché si=True (es. mentre si guarda un film dalla TV)."""
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if si else 0))
    except Exception:
        pass


def secondi_inattivo():
    """Da quanti secondi nessuno tocca mouse o tastiera di questo PC."""
    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
    try:
        li = LASTINPUTINFO(ctypes.sizeof(LASTINPUTINFO), 0)
        ctypes.windll.user32.GetLastInputInfo(ctypes.byref(li))
        return (ctypes.windll.kernel32.GetTickCount() - li.dwTime) / 1000
    except Exception:
        return 0


def qualcuno_su_jellyfin(secondi=180):
    """True se un'app Jellyfin (TV, telefono, browser) è aperta e collegata, anche senza guardare niente."""
    token = token_attivo()
    if not token:
        return False
    try:
        sessioni = _richiesta("GET", f"/Sessions?activeWithinSeconds={secondi}", token=token, timeout=5) or []
    except Exception:
        return False
    return any(x.get("Client") != "MyCinema" for x in sessioni)


def sospendi():
    """Mette il PC in sospensione (come Start › Arresta › Sospendi)."""
    try:
        ctypes.windll.powrprof.SetSuspendState(0, 0, 0)
        return True
    except Exception:
        return False


def spegni():
    """Spegne il PC come da Start, senza forzare: un documento non salvato ferma lo spegnimento."""
    try:
        subprocess.Popen(["shutdown", "/s", "/t", "60", "/c", "MyCinema: nessuno usa il PC, buonanotte."], creationflags=NO_WINDOW)
        return True
    except Exception:
        return False


def _altro_programma_a_schermo_intero():
    """La finestra in primo piano è di un altro programma e copre tutto il monitor. Non contano MyCinema stesso,
    il desktop e le finestre trasparenti o che non si possono attivare (sovrimpressioni, controllo remoto)."""
    from ctypes import wintypes
    u = ctypes.windll.user32
    u.GetForegroundWindow.restype = wintypes.HWND
    h = u.GetForegroundWindow()
    if not h:
        return False
    pid = wintypes.DWORD()
    u.GetWindowThreadProcessId(wintypes.HWND(h), ctypes.byref(pid))
    classe = ctypes.create_unicode_buffer(64)
    u.GetClassNameW(wintypes.HWND(h), classe, 64)
    u.GetWindowLongW.restype = ctypes.c_long
    stile = u.GetWindowLongW(wintypes.HWND(h), -20) & 0xFFFFFFFF

    class Monitor(ctypes.Structure):
        _fields_ = [("dimensione", wintypes.DWORD), ("tutto", wintypes.RECT), ("lavoro", wintypes.RECT), ("flag", wintypes.DWORD)]
    m, r = Monitor(), wintypes.RECT()
    m.dimensione = ctypes.sizeof(Monitor)
    u.MonitorFromWindow.restype = wintypes.HANDLE
    if not (u.GetMonitorInfoW(wintypes.HANDLE(u.MonitorFromWindow(wintypes.HWND(h), 2)), ctypes.byref(m))
            and u.GetWindowRect(wintypes.HWND(h), ctypes.byref(r))):
        return True   # Windows dice «occupato» e non so altro: nel dubbio non disturbo
    return _finestra_di_gioco(pid.value == os.getpid(), classe.value, stile, (r.left, r.top, r.right, r.bottom),
                              (m.tutto.left, m.tutto.top, m.tutto.right, m.tutto.bottom))


def _finestra_di_gioco(mia, classe, stile, finestra, monitor):
    sovrimpressione = stile & (0x20 | 0x08000000)   # WS_EX_TRANSPARENT, WS_EX_NOACTIVATE
    copre = (finestra[0] <= monitor[0] and finestra[1] <= monitor[1] and finestra[2] >= monitor[2] and finestra[3] >= monitor[3])
    return bool(copre and not mia and not sovrimpressione and classe not in ("Progman", "WorkerW", "Shell_TrayWnd"))


def schermo_intero_attivo():
    """True se c'è un gioco o un video a schermo intero (o una presentazione): allora non sospendo."""
    try:
        stato = ctypes.c_int(0)
        ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(stato))
        if stato.value == 2:   # «occupato»: vale anche per finestre senza cornice e sovrimpressioni, quindi verifico
            return _altro_programma_a_schermo_intero()
        return stato.value in (3, 4)   # Direct3D a schermo intero, presentazione
    except Exception:
        return False


# --------------------------------------------------------------------------- Jellyfin: cosa hai guardato
def _id_utente(token):
    """Verifica l’account Jellyfin del profilo che ha avviato la richiesta."""
    with profili.mantieni_attivo():
        profilo_id = profili.id_attivo()
        server = INDIRIZZO
        if not token or token_attivo() != token:
            raise RuntimeError("Il token Jellyfin non appartiene al profilo attivo: operazione bloccata.")
    identita = _richiesta_vera("GET", "/Users/Me", token=token, timeout=10, server=server)
    uid = identita.get("Id") if isinstance(identita, dict) else None
    if not isinstance(uid, str) or not uid:
        raise RuntimeError("Jellyfin non ha restituito l'identità dell'utente autenticato.")
    with profili.mantieni_attivo(profilo_id) as attivo:
        if not attivo or server != INDIRIZZO or token_attivo() != token:
            raise RuntimeError("Il profilo o il server Jellyfin è cambiato durante la verifica.")
        profilo = profili.attivo()
        associato = profilo.get("jellyfin_id")
        if associato and associato != uid:
            raise RuntimeError("Il token Jellyfin non appartiene al profilo attivo: operazione bloccata.")
        if not associato:
            profili.aggiorna_identita(profilo_id, uid, str(identita.get("Name") or profilo["nome"]))
    return uid


def _elementi(percorsi, token, stop=None, rigoroso=False, richiedi=None):
    """Prova gli indirizzi nell'ordine (cambiano tra le versioni di Jellyfin) e restituisce gli elementi."""
    errore = None
    for p in percorsi:
        if stop is not None and stop.is_set():
            return []
        try:
            r = richiedi("GET", p) if richiedi else _richiesta("GET", p, token=token, timeout=20)
            if stop is not None and stop.is_set():
                return []
        except RuntimeError as exc:
            errore = exc
            continue
        if isinstance(r, dict):
            if not rigoroso or isinstance(r.get("Items"), list):
                return r.get("Items") or []
        if isinstance(r, list):
            return r
        if rigoroso:
            errore = RuntimeError("Risposta Jellyfin non valida per l'indice.")
    if errore:
        raise errore
    return []



def _numeri_episodio(it):
    """I dati Jellyfin hanno precedenza. Usa il percorso se la scansione è ancora parziale."""
    stagione = it.get("ParentIndexNumber")
    episodio = it.get("IndexNumber")
    if it.get("Type") == "Episode" and (stagione is None or episodio is None):
        from core import catalogo
        percorso = (it.get("Path") or "").replace("\\", "/")
        if re.search(r"(?:^|/)(?:Serie TV|Anime)/", percorso, re.I):
            dati = catalogo.analizza(percorso)
            if dati.get("tipo") == "episodio":
                st, ep = dati["stagione"], dati["episodio"]
                # Se un indice noto contraddice il nome, il percorso non è abbastanza affidabile.
                if stagione in (None, st) and episodio in (None, ep):
                    return st, ep
    return stagione, episodio

def _voce(it):
    """Un elemento di Jellyfin in forma semplice."""
    from core import identificazioni
    ud = it.get("UserData") or {}
    film = identificazioni.storico_percorso(it.get("Path"), "film") if it.get("Type") == "Movie" else None
    durata = it.get("RunTimeTicks") or 0
    posizione = ud.get("PlaybackPositionTicks") or 0
    stagione, episodio = _numeri_episodio(it)
    return {"tipo": "episodio" if it.get("Type") == "Episode" else "film" if it.get("Type") == "Movie" else it.get("Type"),
            "serie": it.get("SeriesName") or "", "stagione": stagione,
            "episodio": episodio, "titolo": (film or {}).get("titolo_locale") or it.get("Name") or "",
            "anno": film.get("anno_locale") if film else it.get("ProductionYear"),
            "percorso": it.get("Path") or "", "visto": bool(ud.get("Played")),
            "data": (ud.get("LastPlayedDate") or "")[:10],
            "ultima_visione": ud.get("LastPlayedDate"),
            "percentuale": round(ud.get("PlayedPercentage") or (100 * posizione / durata if durata else 0)),
            "durata_min": round(durata / 600_000_000) if durata else None, "volte": ud.get("PlayCount") or 0,
            "id": it.get("Id"), "posizione_s": posizione / 10_000_000, "durata_s": durata / 10_000_000,
            "minuti_restanti": round((durata - posizione) / 600_000_000) if durata else None}


def _ultima_riproduzione(item):
    """Ordina le riprese per data completa, mantenendo l’ordine API a parità."""
    valore = (item.get("UserData") or {}).get("LastPlayedDate")
    if not isinstance(valore, str) or not valore:
        return float("-inf")
    try:
        data = datetime.fromisoformat(valore[:-1] + "+00:00" if valore.endswith("Z") else valore)
        if data.tzinfo is None:
            data = data.replace(tzinfo=timezone.utc)
        return data.timestamp()
    except (ValueError, OverflowError, OSError):
        return float("-inf")



_CAMPI_VISIONE = ("PlaybackPositionTicks", "Played", "PlayCount", "LastPlayedDate")


def _elementi_per_rinomina(uid, tok, richiedi=None):
    from core import identificazioni
    q = "IncludeItemTypes=Episode,Movie&Recursive=true&Fields=Path&EnableUserData=true&EnableImages=false"
    opzioni = {"richiedi": richiedi} if richiedi else {}
    voci = _elementi([f"/Users/{uid}/Items?{q}", f"/Items?userId={uid}&{q}"], tok, rigoroso=True, **opzioni)
    return {identificazioni.percorso_canonico(v["Path"]): v for v in voci if v.get("Path") and v.get("Id")}


def _server_rinomina(tok, richiedi=None):
    info = (richiedi("GET", "/System/Info/Public", timeout=10) if richiedi else
            _richiesta("GET", "/System/Info/Public", token=tok, timeout=10))
    if not isinstance(info, dict) or not info.get("Id"):
        raise RuntimeError("Server Jellyfin non identificabile")
    return info["Id"]


def salva_progressi_rinomina(mappa):
    """I dati di visione vengono letti prima dello spostamento, per tutti gli utenti del server."""
    from core import identificazioni
    if not token_disponibile():
        if in_esecuzione() or percorso_jellyfin():
            raise RuntimeError("Non è possibile leggere i progressi di Jellyfin")
        return []
    tok = _token()
    identita = _richiesta("GET", "/Users/Me", token=tok, timeout=10)
    if not (identita or {}).get("Policy", {}).get("IsAdministrator"):
        raise RuntimeError("Serve un amministratore Jellyfin per conservare i progressi di tutti gli utenti")
    server = _server_rinomina(tok)
    utenti = _richiesta("GET", "/Users", token=tok, timeout=10)
    if not isinstance(utenti, list) or not any(u.get("Id") == identita.get("Id") for u in utenti):
        raise RuntimeError("Utenti Jellyfin non verificati")
    sessioni = _richiesta("GET", "/Sessions", token=tok, timeout=10)
    if not isinstance(sessioni, list):
        raise RuntimeError("Impossibile verificare le riproduzioni in corso")
    attivi = {(x.get("NowPlayingItem") or {}).get("Id") for x in sessioni}
    salvati = []
    for utente in utenti:
        uid = utente["Id"]
        indice = _elementi_per_rinomina(uid, tok)
        for origine, nuovo in mappa:
            it = indice.get(identificazioni.percorso_canonico(origine))
            if not it:
                continue
            if it["Id"] in attivi:
                raise RuntimeError("Uno dei video è in riproduzione")
            d = it.get("UserData")
            if not isinstance(d, dict):
                raise RuntimeError("Progressi Jellyfin non leggibili")
            if any(d.get(k) for k in _CAMPI_VISIONE):
                salvati.append({"server": server, "utente": uid, "prima": it["Id"], "destinazione": nuovo,
                                "dati": {k: d[k] for k in _CAMPI_VISIONE if k in d}})
    if tok != token_attivo():
        raise RuntimeError("Profilo Jellyfin cambiato durante la preparazione")
    return salvati


def _ripristina_progressi_rinomina(uid, tok, richiedi=None):
    """Riaggancia i progressi quando Jellyfin indicizza il nuovo percorso."""
    from core import identificazioni
    attesi = [v for v in identificazioni.progressi_da_ripristinare() if v["utente"] == uid]
    if not attesi:
        return set()
    server = _server_rinomina(tok, richiedi) if richiedi else _server_rinomina(tok)
    attesi = [v for v in attesi if v["server"] == server]
    indice = (_elementi_per_rinomina(uid, tok, richiedi) if richiedi else _elementi_per_rinomina(uid, tok)) if attesi else {}
    in_attesa = set()
    for voce in attesi:
        nuovo = identificazioni.percorso_canonico(voce["destinazione"])
        it = indice.get(nuovo)
        if not it or not isinstance(it.get("UserData"), dict):
            in_attesa.add(nuovo)
            continue
        d = voce["dati"]
        corrente = it["UserData"]
        # Se il nuovo elemento ha già lo stato giusto o attività più recente, non scrivere.
        uguale = all(corrente.get(k) == v or not (corrente.get(k) or v) for k, v in d.items())
        recente = _ultima_riproduzione(it) > _ultima_riproduzione({"UserData": d})
        if not (uguale or recente):
            if richiedi:
                _dati_utente(it["Id"], d, tok, uid, richiedi=richiedi)
            else:
                _dati_utente(it["Id"], d, tok, uid)
            # Ritenta al prossimo giro se il server non ha ancora confermato i progressi.
            in_attesa.add(nuovo)
        else:
            identificazioni.progresso_ripristinato(voce)
    return in_attesa


def _stati_visione(uid, token, campi, visto, richiedi=None):
    """Distinguo un inventario completo, anche vuoto, da una risposta incompleta."""
    filtro = "IsPlayed=true" if visto else "Filters=IsUnplayed"
    q = f"IncludeItemTypes=Episode,Movie&Recursive=true&{filtro}&{campi}&EnableTotalRecordCount=true"
    for percorso in (f"/Users/{uid}/Items?{q}", f"/Items?userId={uid}&{q}"):
        try:
            risposta = richiedi(percorso) if richiedi else _richiesta("GET", percorso, token=token, timeout=20)
        except RuntimeError:
            continue
        if not isinstance(risposta, dict):
            continue
        elementi, totale = risposta.get("Items"), risposta.get("TotalRecordCount")
        if not isinstance(elementi, list) or type(totale) is not int or totale != len(elementi):
            continue
        ids = set()
        for it in elementi:
            if not isinstance(it, dict):
                break
            id_item, dati = it.get("Id"), it.get("UserData")
            if (not isinstance(id_item, str) or not id_item or id_item in ids
                    or it.get("Type") not in ("Episode", "Movie")
                    or not isinstance(dati, dict) or dati.get("Played") is not visto):
                break
            ids.add(id_item)
        else:
            try:
                voci = [_voce(it) for it in elementi]
            except (TypeError, ValueError):
                continue
            if all(
                bool(v["titolo"]) if v["tipo"] == "film" else
                type(v["stagione"]) is int and type(v["episodio"]) is int and bool(v["serie"] or v["percorso"])
                for v in voci
            ):
                return voci
    return None


def attivita_jellyfin(solo_lettura=False):
    """Quello che hai guardato con Jellyfin (TV, telefono, browser).
    Restituisce {"visti": [...], "continua": [...], "prossimi": [...]} oppure None se Jellyfin non c'è."""
    from core import identificazioni
    with profili.mantieni_attivo():
        contesto, server = profili.contesto_attivo(), INDIRIZZO
        token = token_attivo()

    def corrente():
        with profili.mantieni_attivo():
            return (contesto == profili.contesto_attivo() and server == INDIRIZZO
                    and token == token_attivo())

    def richiedi(metodo, percorso, corpo=None, timeout=20):
        if not corrente():
            raise RuntimeError("Contesto Jellyfin cambiato")
        risposta = _richiesta(metodo, percorso, corpo, token=token, timeout=timeout, server=server)
        if not corrente():
            raise RuntimeError("Contesto Jellyfin cambiato")
        return risposta

    if not token or not in_esecuzione() or not corrente():
        return None
    profilo = contesto[0]
    uid = _id_utente(token)
    if not uid or not corrente():
        return None
    try:
        if solo_lettura:
            da_riagganciare = {identificazioni.percorso_canonico(v["destinazione"])
                               for v in identificazioni.progressi_da_ripristinare() if v["utente"] == uid}
        else:
            da_riagganciare = _ripristina_progressi_rinomina(uid, token, richiedi=richiedi)
    except (OSError, ValueError, RuntimeError):
        # Non importare un elenco «non visti» incompleto mentre è pendente un trasferimento.
        da_riagganciare = None
    if not corrente():
        return None
    campi = "Fields=Path&EnableUserData=true&EnableImages=false"
    visti = _stati_visione(uid, token, campi, visto=True, richiedi=lambda p: richiedi("GET", p))
    if not corrente():
        return None
    campi_ripresa = campi + "&EnableTotalRecordCount=false"
    try:
        continua = _elementi([f"/Users/{uid}/Items/Resume?MediaTypes=Video&Limit=12&{campi_ripresa}",
                              f"/UserItems/Resume?userId={uid}&MediaTypes=Video&Limit=12&{campi_ripresa}"], token, rigoroso=True, richiedi=richiedi)
    except RuntimeError:
        return None
    if not corrente():
        return None
    try:
        prossimi = _elementi([f"/Shows/NextUp?userId={uid}&Limit=12&{campi_ripresa}"], token, rigoroso=True, richiedi=richiedi)
    except RuntimeError:
        return None
    # Resume può contenere due episodi parziali della stessa serie. Home e scheda
    # scelgono la prima voce, quindi deve essere la visione più recente.
    continua = sorted(continua, key=_ultima_riproduzione, reverse=True)
    continua = [_voce(i) for i in continua]
    prossimi = [_voce(i) for i in prossimi]
    if not corrente():
        return None
    non_visti = None
    if visti is not None and da_riagganciare is not None:
        non_visti = _non_visti(uid, token, campi, (server, profilo, uid),
                              richiedi=lambda p: richiedi("GET", p),
                              positivi={v["id"] for v in visti})
    if non_visti and da_riagganciare:
        non_visti = [v for v in non_visti
                     if identificazioni.percorso_canonico(v.get("percorso") or "") not in da_riagganciare]
    if not corrente():
        return None
    return {"visti": visti or [], "continua": continua,
            "prossimi": prossimi, "non_visti": non_visti,
            "_contesto_profilo": contesto, "_server_attivita": server, "_utente_attivita": uid}


_sync_profili_lock = threading.Lock()
_sync_profili_ultimo = float("-inf")
_sync_profili_precedente = None
SYNC_PROFILI_OGNI_S = 300


def _sincronizza_profilo_non_attivo(profilo_id, stop=None):
    """Riconcilia lo storico di un account registrato, senza cambiare profilo."""
    from core import identificazioni, visti

    def credenziale():
        profilo = next((p for p in profili.elenco() if p["id"] == profilo_id), None)
        if not profilo or not profilo.get("jellyfin_id"):
            return None
        archivio = credenziali.carica(profilo_id)
        if not archivio or archivio.get("jellyfin_id") != profilo["jellyfin_id"]:
            return None
        token = archivio.get("token")
        if not isinstance(token, str) or not token:
            return None
        return profilo["jellyfin_id"], token

    with profili.mantieni_attivo():
        contesto, server = profili.contesto_attivo(), INDIRIZZO
        dati = credenziale()
    if not dati or profilo_id == contesto[0]:
        return 0
    uid, token = dati

    def valida():
        with profili.mantieni_attivo():
            return (not (stop is not None and stop.is_set()) and contesto == profili.contesto_attivo()
                    and server == INDIRIZZO and credenziale() == dati)

    def richiedi(percorso):
        if not valida():
            raise RuntimeError("Contesto del profilo non attivo cambiato")
        risposta = _richiesta("GET", percorso, token=token, timeout=5, server=server)
        if not valida():
            raise RuntimeError("Contesto del profilo non attivo cambiato")
        return risposta

    identita = richiedi("/Users/Me")
    if not isinstance(identita, dict) or identita.get("Id") != uid:
        return 0
    campi = "Fields=Path&EnableUserData=true&EnableImages=false"
    inventario = _stati_visione(uid, token, campi, visto=True, richiedi=richiedi)
    if inventario is None or not valida():
        return 0
    non_visti = None
    try:
        pendenti = {identificazioni.percorso_canonico(v["destinazione"])
                    for v in identificazioni.progressi_da_ripristinare() if v["utente"] == uid}
        non_visti = _non_visti(uid, token, campi, (server, profilo_id, uid),
                               richiedi=richiedi, positivi={v["id"] for v in inventario})
        if non_visti and pendenti:
            non_visti = [v for v in non_visti if identificazioni.percorso_canonico(v.get("percorso") or "") not in pendenti]
    except (OSError, ValueError, RuntimeError):
        pass  # importazione positiva sicura; sottrazioni sospese
    if not valida():
        return 0
    return visti.unisci_jellyfin({"visti": inventario, "non_visti": non_visti},
                                profilo_id=profilo_id, valida=valida)


def sincronizza_profili_non_attivi(stop=None, priorita=None):
    """Un solo profilo a intervalli, senza cambiare utente né avviare transcodifiche."""
    global _sync_profili_ultimo, _sync_profili_precedente
    if not _sync_profili_lock.acquire(blocking=False):
        return 0
    try:
        adesso = time.monotonic()
        if (stop is not None and stop.is_set()) or adesso - _sync_profili_ultimo < (10 if priorita else SYNC_PROFILI_OGNI_S):
            return 0
        _sync_profili_ultimo = adesso
        with profili.mantieni_attivo():
            attivo = profili.id_attivo()
            altri = sorted(p["id"] for p in profili.elenco()
                           if p["id"] != attivo and p.get("jellyfin_id"))
        if not altri or not in_esecuzione():
            return 0
        scelto = priorita if priorita in altri else next(
            (p for p in altri if _sync_profili_precedente is None or p > _sync_profili_precedente), altri[0])
        _sync_profili_precedente = scelto
        return _sincronizza_profilo_non_attivo(scelto, stop)
    except (OSError, ValueError, RuntimeError) as errore:
        logging.debug("Sincronizzazione del profilo non attivo non riuscita (%s)", type(errore).__name__)
        return 0
    finally:
        _sync_profili_lock.release()


def attivita_dopo_player(server, uid, token, scadenza, item=None, valida=None):
    """Rilegge lo stato dallo stesso server e account della sessione entro un tempo condiviso."""
    from core import visti as registro_visti

    def richiedi(percorso, metodo="GET"):
        restante = scadenza - time.monotonic()
        if restante <= 0:
            raise TimeoutError("Rilettura Jellyfin scaduta")
        return _richiesta_vera(metodo, percorso, token=token, timeout=min(3, restante), server=server)

    def lista(percorsi):
        for percorso in percorsi:
            try:
                risposta = richiedi(percorso)
            except RuntimeError:
                continue
            if (isinstance(risposta, dict) and isinstance(risposta.get("Items"), list)
                    and all(isinstance(v, dict) for v in risposta["Items"])):
                return risposta["Items"]
        raise RuntimeError("Risposta Jellyfin incompleta")

    uid = urllib.parse.quote(uid, safe="")
    campi = "Fields=Path&EnableUserData=true&EnableImages=false"
    q = "Limit=12&EnableTotalRecordCount=false&" + campi
    percorsi_ripresa = [f"/Users/{uid}/Items/Resume?MediaTypes=Video&{q}",
                       f"/UserItems/Resume?userId={uid}&MediaTypes=Video&{q}"]
    riprese = lista(percorsi_ripresa)
    voce = next((v for v in riprese if v.get("Id") == item and v.get("Type") == "Episode"), None)
    if voce is not None:
        posizione = (voce.get("UserData") or {}).get("PlaybackPositionTicks") or 0
        if posizione > 60 * 10_000_000:
            coda = inizio_titoli_coda(item, richiedi=richiedi)
            if coda and coda > 60 and posizione >= (coda - 15) * 10_000_000:
                codificato = urllib.parse.quote(item, safe="")
                for percorso in (f"/Users/{uid}/PlayedItems/{codificato}", f"/UserPlayedItems/{codificato}?userId={uid}"):
                    with profili.mantieni_attivo():
                        if valida is not None and not valida():
                            return None
                        if not registro_visti.ripresa_ammessa(_voce(voce)):
                            break
                        try:
                            richiedi(percorso, "POST")
                        except RuntimeError:
                            continue
                    riprese = lista(percorsi_ripresa)
                    break
    visti = _stati_visione(uid, token, campi, visto=True, richiedi=richiedi)
    if visti is None:
        return None
    prossimi = lista([f"/Shows/NextUp?userId={uid}&{q}"])
    riprese.sort(key=_ultima_riproduzione, reverse=True)
    # La chiusura del player importa solo conferme positive, senza propagare sottrazioni.
    return {"visti": visti, "continua": [_voce(it) for it in riprese],
            "prossimi": [_voce(it) for it in prossimi], "non_visti": None}


NON_VISTI_OGNI_S = 1800   # la lista di quello che NON risulta visto si rilegge ogni mezz'ora
_non_visti_ricordo = {}
_positivi_ricordo = {}
_non_visti_lock = threading.Lock()


def _non_visti(uid, token, campi, chiave, richiedi=None, positivi=None):
    """Rilegge gli espliciti non visti subito se una conferma positiva scompare.

    Un ID assente dall'inventario positivo non basta a cancellare lo storico:
    potrebbe appartenere a un file rimosso dal disco. Serve il secondo inventario.
    """
    adesso = time.monotonic()
    with _non_visti_lock:
        prima = _positivi_ricordo.get(chiave)
        sottrazione = positivi is not None and prima is not None and bool(prima - positivi)
        if not sottrazione and _non_visti_ricordo.get(chiave, 0) > adesso:
            if positivi is not None:
                _positivi_ricordo[chiave] = positivi
            return None
    opzioni = {"richiedi": richiedi} if richiedi else {}
    risultato = _stati_visione(uid, token, campi, visto=False, **opzioni)
    if risultato is not None:
        adesso = time.monotonic()
        with _non_visti_lock:
            for k, scadenza in list(_non_visti_ricordo.items()):
                if scadenza <= adesso:
                    _non_visti_ricordo.pop(k)
            _non_visti_ricordo[chiave] = adesso + NON_VISTI_OGNI_S
            if positivi is not None:
                _positivi_ricordo[chiave] = positivi
    return risultato


def riprova_non_visti(attivita):
    """Una lista non applicata al registro deve poter essere riletta subito."""
    if attivita and attivita.get("non_visti") is not None:
        contesto = attivita.get("_contesto_profilo")
        if contesto is not None:
            chiave = (attivita.get("_server_attivita"), contesto[0], attivita.get("_utente_attivita"))
            with _non_visti_lock:
                _non_visti_ricordo.pop(chiave, None)


# --------------------------------------------------------------------------- Jellyfin: scheda video NVIDIA
def scheda_nvidia():
    """Nome della scheda NVIDIA (es. «NVIDIA GeForce RTX 2070») o None."""
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"], capture_output=True,
                             text=True, timeout=10, creationflags=NO_WINDOW).stdout.strip()
        return out.splitlines()[0].strip() if out else None
    except Exception:
        return None


# codec che le schede NVIDIA (da Turing/RTX 20 in poi) decodificano da sole
DECODIFICA_NVIDIA = ["h264", "hevc", "mpeg2video", "vc1", "vp8", "vp9"]


def accelerazione_attiva():
    """Il tipo di accelerazione impostato in Jellyfin («nvenc», «none»…) o None se non si sa."""
    token = token_attivo()
    if not token or not in_esecuzione():
        return None
    try:
        conf = _richiesta("GET", "/System/Configuration/encoding", token=token, timeout=10) or {}
    except RuntimeError:
        return None
    return str(conf.get("HardwareAccelerationType") or "none").lower()


def attiva_nvidia(stop=None):
    """Dice a Jellyfin di usare la scheda NVIDIA per convertire al volo i video che la TV non legge
    (decodifica e codifica, anche HEVC 10 bit e HDR→SDR). Restituisce la configurazione nuova."""
    if stop is not None and stop.is_set():
        return None
    token = token_attivo()
    if not token:
        raise RuntimeError("Jellyfin non è ancora configurato (passo 1).")
    conf = _richiesta("GET", "/System/Configuration/encoding", token=token, timeout=15) or {}
    nome = scheda_nvidia() or ""
    codec = list(DECODIFICA_NVIDIA)
    if any(x in nome.upper() for x in ("RTX 30", "RTX 40", "RTX 50", "RTX A")):
        codec.append("av1")   # le RTX dalla serie 30 decodificano anche AV1
    conf.update({
        "HardwareAccelerationType": "nvenc",
        "EnableHardwareEncoding": True,
        "HardwareDecodingCodecs": codec,
        "EnableDecodingColorDepth10Hevc": True,
        "EnableDecodingColorDepth10Vp9": True,
        "EnableEnhancedNvdecDecoder": True,
        "AllowHevcEncoding": True,
        "EnableTonemapping": True,        # film HDR: colori giusti anche quando va convertito
        "TonemappingAlgorithm": conf.get("TonemappingAlgorithm") or "bt2390",
    })
    if stop is not None and stop.is_set():
        return None
    _richiesta("POST", "/System/Configuration/encoding", conf, token=token, timeout=15)
    return conf


# --------------------------------------------------------------------------- Jellyfin: salta la sigla
MANIFESTO_SIGLA = "https://intro-skipper.org/manifest.json"   # dà la versione giusta per il Jellyfin che lo chiede
NOME_PLUGIN_SIGLA = "Intro Skipper"


def _token():
    t = token_attivo()
    if not t:
        raise RuntimeError("Jellyfin non è ancora configurato (passo 1).")
    return t


def plugin_installati():
    try:
        return {p.get("Name"): p for p in (_richiesta("GET", "/Plugins", token=_token(), timeout=10) or [])}
    except Exception:
        return {}


def salta_sigla_attivo():
    return NOME_PLUGIN_SIGLA in plugin_installati()


# Impostazioni di Intro Skipper per una sigla e un «prossimo episodio» più precisi
PRECISIONE_SIGLE = {
    "AnalysisPercent": 40,                  # cerca la sigla nel primo 40% dell'episodio (prima 25%)...
    "AnalysisLengthLimit": 20,              # ...fino a 20 minuti (prima 10): le scene iniziali lunghe la nascondevano
    "UseEmbeddedChaptersForAnalysis": True,  # capitoli «Opening/Ending» del file: precisi al secondo
    "AnimePreviewFromCreditsEnd": True,     # anime: l'anteprima dopo la sigla finale è un pezzo a parte
    "ScanPreview": True,
}
VERSIONE_PRECISIONE = 1   # cambiandola, le serie vengono rianalizzate una volta con le regole nuove


def migliora_precisione_sigle(log=print, stop=None):
    """Rende più precisi «Salta intro» e il pulsante del prossimo episodio. La prima volta cancella le analisi
    automatiche fatte con le regole vecchie (quelle corrette a mano restano) e fa ripartire l'analisi."""
    if stop is not None and stop.is_set():
        return False
    tok = _token()
    plug = plugin_installati().get(NOME_PLUGIN_SIGLA)
    if not plug or not plug.get("Id"):
        return False
    conf = _richiesta("GET", f"/Plugins/{plug['Id']}/Configuration", token=tok) or {}
    if stop is not None and stop.is_set():
        return False
    voglio = dict(PRECISIONE_SIGLE)
    if accelerazione_attiva() == "nvenc":
        voglio["UseHardwareDecoding"] = True   # analisi con la scheda video: molto più veloce
    cambia = {k: v for k, v in voglio.items() if k in conf and conf[k] != v}
    if cambia:
        if stop is not None and stop.is_set():
            return False
        conf.update(cambia)
        _richiesta("POST", f"/Plugins/{plug['Id']}/Configuration", conf, token=tok)
        log("Intro Skipper: regole più precise per sigla e titoli di coda")
    if (impostazioni.carica().get("precisione_sigle") or 0) < VERSIONE_PRECISIONE:
        for modo in ("Introduction", "Credits", "Preview"):
            if stop is not None and stop.is_set():
                return False
            try:
                _richiesta("POST", f"/Intros/EraseTimestamps?mode={modo}&eraseCache=false", token=tok, timeout=60)
            except Exception:
                logging.exception("cancella analisi %s", modo)
        if stop is not None and stop.is_set():
            return False
        impostazioni.imposta("precisione_sigle", VERSIONE_PRECISIONE)
        log("Intro Skipper: rianalizzo tutte le serie con le regole nuove")
        analizza_sigle_ora(tok, stop=stop)
    return True


def analizza_sigle_ora(tok=None, stop=None):
    """Fa partire subito l'analisi di sigle e titoli di coda (solo per gli episodi che mancano)."""
    if stop is not None and stop.is_set():
        return 0
    tok = tok or _token()
    partite = 0
    for t in _richiesta("GET", "/ScheduledTasks", token=tok) or []:
        if stop is not None and stop.is_set():
            break
        testo = f"{t.get('Category', '')} {t.get('Name', '')} {t.get('Key', '')}".lower()
        if ("intro" in testo or "segment" in testo) and ("detect" in testo or "analy" in testo or "rilev" in testo):
            if (t.get("State") or "") != "Running":
                if stop is not None and stop.is_set():
                    break
                _richiesta("POST", f"/ScheduledTasks/Running/{t['Id']}", token=tok)
                partite += 1
    return partite


def precisione_sigle(avanzamento=None, stop=None):
    """Per ogni stagione: quanti episodi hanno la sigla e i titoli di coda riconosciuti.
    [{"serie", "stagione", "episodi", "sigla", "coda"}], le stagioni con più buchi prima."""
    if stop is not None and stop.is_set():
        raise InterruptedError("Analisi interrotta")
    tok = _token()
    if stop is not None and stop.is_set():
        raise InterruptedError("Analisi interrotta")
    uid = _id_utente(tok)
    q = urllib.parse.urlencode({"IncludeItemTypes": "Episode", "Recursive": "true", "Fields": "ParentId",
                                "LocationTypes": "FileSystem"})
    episodi = (_richiesta("GET", f"/Users/{uid}/Items?{q}", token=tok, timeout=60) or {}).get("Items") or []
    if stop is not None and stop.is_set():
        raise InterruptedError("Analisi interrotta")
    stagioni = {}
    for i, e in enumerate(episodi, 1):
        if stop is not None and stop.is_set():
            raise InterruptedError("Analisi interrotta")
        if avanzamento:
            avanzamento(i, len(episodi))
        chiave = (e.get("SeriesName") or "?", e.get("ParentIndexNumber") or 0)
        v = stagioni.setdefault(chiave, {"serie": chiave[0], "stagione": chiave[1], "episodi": 0, "sigla": 0,
                                         "coda": 0})
        v["episodi"] += 1
        try:
            r = _richiesta("GET", f"/MediaSegments/{e['Id']}?includeSegmentTypes=Intro&includeSegmentTypes=Outro",
                           token=tok, timeout=10) or {}
        except Exception:
            if stop is not None and stop.is_set():
                raise InterruptedError("Analisi interrotta")
            continue
        if stop is not None and stop.is_set():
            raise InterruptedError("Analisi interrotta")
        tipi = {str(x.get("Type", "")).lower() for x in r.get("Items") or []}
        v["sigla"] += "intro" in tipi
        v["coda"] += "outro" in tipi
    out = list(stagioni.values())
    out.sort(key=lambda v: (-(2 * v["episodi"] - v["sigla"] - v["coda"]) / max(v["episodi"], 1),
                            v["serie"].lower(), v["stagione"]))
    return out


def correggi_sigle(log=print, stop=None, avanzamento=None):
    """Sigla riconosciuta nel posto sbagliato (Intro Skipper).

    Caso tipico (The Last of Us S2): l'episodio comincia direttamente con la sigla, Intro Skipper la segna come
    «Riassunto» e come «Intro» prende un altro pezzo con la stessa musica a metà della scena. Un riassunto vero
    cambia da episodio a episodio; una sigla no. Quindi: se in più episodi della stessa serie c'è un «Riassunto»
    all'inizio lungo esattamente uguale (al decimo di secondo), è la sigla: lo trasformo in «Intro» e tolgo
    l'«Intro» sbagliata. Le correzioni diventano segmenti «dell'utente»: una nuova analisi non le cancella.
    Restituisce quanti episodi ho corretto."""
    if stop is not None and stop.is_set():
        return 0
    tok = _token()
    if not tok or NOME_PLUGIN_SIGLA not in plugin_installati():
        return 0
    uid = _id_utente(tok)
    q = urllib.parse.urlencode({"IncludeItemTypes": "Episode", "Recursive": "true", "LocationTypes": "FileSystem"})
    episodi = (_richiesta("GET", f"/Users/{uid}/Items?{q}", token=tok, timeout=60) or {}).get("Items") or []
    per_serie = {}
    for e in episodi:
        per_serie.setdefault(e.get("SeriesId") or e.get("SeriesName"), []).append(e)
    corretti = 0
    controllati = 0
    for eps in per_serie.values():
        if stop is not None and stop.is_set():
            return corretti
        inizio = []   # (episodio, riassunto all'inizio, segmenti)
        for e in eps:
            if stop is not None and stop.is_set():
                return corretti
            try:
                seg = _richiesta("GET", f"/Episode/{e['Id']}/Segments", token=tok, timeout=15) or []
            except Exception:
                continue
            finally:
                controllati += 1
                if avanzamento:
                    avanzamento(f"Controllati {controllati}/{len(episodi)} episodi")
            rias = [x for x in seg if x.get("Type") == "Recap" and not x.get("Suppressed") and x.get("Start", 99) < 3]
            if rias:
                inizio.append((e, rias[0], seg))
        for e, r, seg in inizio:
            if stop is not None and stop.is_set():
                return corretti
            durata = r["End"] - r["Start"]
            uguali = [x for _, x, _ in inizio if x is not r and abs((x["End"] - x["Start"]) - durata) <= 0.1]
            if not uguali or not 20 <= durata <= 150:
                continue
            if any(x.get("Type") == "Introduction" and x.get("Source") == "User" for x in seg):
                continue   # sistemato a mano: non tocco
            try:
                for x in seg:
                    if stop is not None and stop.is_set():
                        return corretti
                    if x.get("Type") == "Introduction" and not x.get("Suppressed"):
                        _richiesta("DELETE", f"/Episode/{e['Id']}/Segments/{x['Id']}", token=tok, timeout=15)
                if stop is not None and stop.is_set():
                    return corretti
                _richiesta("PUT", f"/Episode/{e['Id']}/Segments/{r['Id']}",
                           {"Start": r["Start"], "End": r["End"], "Type": 0}, token=tok, timeout=15)
                corretti += 1
                log(f"Sigla corretta: {e.get('SeriesName')} S{e.get('ParentIndexNumber') or 0:02d}"
                    f"E{e.get('IndexNumber') or 0:02d} (0:00–{int(r['End']) // 60}:{int(r['End']) % 60:02d})")
            except Exception as exc:
                logging.warning("correggi sigla %s: %s", e.get("Name"), exc)
    return corretti


def titoli_di_coda_con_pulsante(log=print, stop=None):
    """Intro Skipper: riconosce anche i titoli di coda e NON li salta da solo. Così nell'app Jellyfin, quando
    arrivano i titoli di coda, compare il pulsante per il prossimo episodio già selezionato (basta premere OK).
    Restituisce True se la configurazione è a posto."""
    if stop is not None and stop.is_set():
        return False
    tok = _token()
    plug = plugin_installati().get(NOME_PLUGIN_SIGLA)
    if not plug or not plug.get("Id"):
        return False
    conf = _richiesta("GET", f"/Plugins/{plug['Id']}/Configuration", token=tok) or {}
    if stop is not None and stop.is_set():
        return False
    voglio = {"ScanCredits": True, "AutoSkipCredits": False, "ScanIntroduction": True, "AutoDetectIntros": True}
    cambia = {k: v for k, v in voglio.items() if k in conf and conf[k] != v}
    if cambia:
        if stop is not None and stop.is_set():
            return False
        conf.update(cambia)
        _richiesta("POST", f"/Plugins/{plug['Id']}/Configuration", conf, token=tok)
        log("Intro Skipper: riconosce i titoli di coda e mostra il pulsante per il prossimo episodio")
    return True


def installa_salta_sigla(log=print, stop=None):
    """Installa Intro Skipper e avvia l'analisi; tutte le fasi rispettano la chiusura."""
    if stop is not None and stop.is_set():
        return False
    tok = _token()
    repos = _richiesta("GET", "/Repositories", token=tok) or []
    if stop is not None and stop.is_set():
        return False
    if not any("intro-skipper" in (r.get("Url") or "") for r in repos):
        repos.append({"Name": NOME_PLUGIN_SIGLA, "Url": MANIFESTO_SIGLA, "Enabled": True})
        if stop is not None and stop.is_set():
            return False
        _richiesta("POST", "/Repositories", repos, token=tok)
        log("Aggiunto il catalogo dei plugin di Intro Skipper")
    if stop is not None and stop.is_set():
        return False
    if not salta_sigla_attivo():
        p = None
        for _ in range(6):
            if stop is not None and stop.is_set():
                return False
            pacchetti = _richiesta("GET", "/Packages", token=tok, timeout=60) or []
            p = next((x for x in pacchetti if (x.get("name") or "").lower() == NOME_PLUGIN_SIGLA.lower()), None)
            if p and p.get("versions"):
                break
            if stop is not None:
                if stop.wait(10):
                    return False
            else:
                time.sleep(10)
        if stop is not None and stop.is_set():
            return False
        if not p or not p.get("versions"):
            raise RuntimeError("il plugin Intro Skipper non è disponibile per questa versione di Jellyfin")
        v = p["versions"][0]
        q = urllib.parse.urlencode({"assemblyGuid": p.get("guid", ""), "version": v.get("version", ""),
                                    "repositoryUrl": v.get("repositoryUrl") or MANIFESTO_SIGLA})
        log(f"Installo {NOME_PLUGIN_SIGLA} {v.get('version', '')}…")
        if stop is not None and stop.is_set():
            return False
        _richiesta("POST", f"/Packages/Installed/{urllib.parse.quote(p['name'])}?{q}", token=tok, timeout=120)
        if stop is not None:
            if stop.wait(20):
                return False
        else:
            time.sleep(20)
        if stop is not None and stop.is_set():
            return False
        log("Riavvio Jellyfin per attivarlo…")
        try:
            _richiesta("POST", "/System/Restart", token=tok)
        except Exception:
            pass
        if stop is not None:
            if stop.wait(8):
                return False
        else:
            time.sleep(8)
        for _ in range(60):
            if stop is not None and stop.is_set():
                return False
            if in_esecuzione():
                break
            if stop is not None:
                if stop.wait(3):
                    return False
            else:
                time.sleep(3)
        if stop is not None:
            if stop.wait(5):
                return False
        else:
            time.sleep(5)
    if stop is not None and stop.is_set():
        return False
    try:
        titoli_di_coda_con_pulsante(log, stop=stop)
        if stop is not None and stop.is_set():
            return False
        migliora_precisione_sigle(log, stop=stop)
    except Exception:
        logging.exception("titoli di coda")
    if stop is not None and stop.is_set():
        return False
    try:
        for t in _richiesta("GET", "/ScheduledTasks", token=tok) or []:
            if stop is not None and stop.is_set():
                return False
            testo = f"{t.get('Category', '')} {t.get('Name', '')}".lower()
            if "intro" in testo and ("detect" in testo or "analy" in testo or "rilev" in testo):
                if stop is not None and stop.is_set():
                    return False
                _richiesta("POST", f"/ScheduledTasks/Running/{t['Id']}", token=tok)
                log(f"Avviata l'analisi: {t.get('Name')}")
    except Exception:
        pass
    if stop is not None and stop.is_set():
        return False
    return salta_sigla_attivo()

def crea_collezioni(saghe, log=print, stop=None):
    """saghe: {nome_saga: [percorsi dei film]} — crea (o completa) in Jellyfin una «Collezione» per ogni saga con
    almeno 2 film, così sulla TV stanno insieme e in ordine. Restituisce quante ne ha create o aggiornate."""
    if stop is not None and stop.is_set():
        return 0
    tok = _token()
    if stop is not None and stop.is_set():
        return 0
    uid = _id_utente(tok)
    film = _elementi([f"/Users/{uid}/Items?IncludeItemTypes=Movie&Recursive=true&Fields=Path",
                      f"/Items?userId={uid}&IncludeItemTypes=Movie&Recursive=true&Fields=Path"], tok, stop=stop)
    if stop is not None and stop.is_set():
        return 0
    per_percorso = {os.path.normcase(f.get("Path") or ""): f["Id"] for f in film}
    esistenti = {c.get("Name"): c["Id"] for c in _elementi(
        [f"/Users/{uid}/Items?IncludeItemTypes=BoxSet&Recursive=true",
         f"/Items?userId={uid}&IncludeItemTypes=BoxSet&Recursive=true"], tok, stop=stop)}
    if stop is not None and stop.is_set():
        return 0
    fatte = 0
    for nome, percorsi in saghe.items():
        if stop is not None and stop.is_set():
            return fatte
        ids = [per_percorso[os.path.normcase(p)] for p in percorsi if os.path.normcase(p) in per_percorso]
        if len(ids) < 2:
            continue
        if stop is not None and stop.is_set():
            return fatte
        if nome in esistenti:
            _richiesta("POST", f"/Collections/{esistenti[nome]}/Items?ids={','.join(ids)}", token=tok)
        else:
            if stop is not None and stop.is_set():
                return fatte
            q = urllib.parse.urlencode({"name": nome, "ids": ",".join(ids)})
            _richiesta("POST", f"/Collections?{q}", token=tok)
            log(f"Collezione creata: {nome}")
        fatte += 1
    return fatte


# --------------------------------------------------------------------------- Jellyfin: guarda su un'altra app
def _sessioni_account(token, uid, secondi):
    """Jellyfin può elencare sessioni controllabili di altri account, soprattutto con un amministratore."""
    if not uid:
        return []
    righe = _richiesta("GET", f"/Sessions?controllableByUserId={uid}&activeWithinSeconds={secondi}",
                       token=token, timeout=10) or []
    return [s for s in righe if isinstance(s, dict) and s.get("Id") and s.get("UserId") == uid]


def dispositivi_jellyfin():
    """Le app Jellyfin aperte adesso che si possono comandare (TV, telefoni, browser).
    [{"sessione", "nome", "app", "sta_guardando"}]"""
    tok = _token()
    uid = _id_utente(tok)
    sessioni = _sessioni_account(tok, uid, 900)
    out = []
    for s in sessioni:
        if not s.get("SupportsRemoteControl") or s.get("Client") == "MyCinema":
            continue
        out.append({"sessione": s["Id"], "nome": s.get("DeviceName") or s.get("Client") or "Dispositivo",
                    "app": s.get("Client") or "", "sta_guardando": (s.get("NowPlayingItem") or {}).get("Name")})
    return out


_indice = {"t": 0.0, "percorsi": {}, "episodi": {}, "film": []}
_indice_lock = threading.RLock()
_rinnovi_404 = {}
INDICE_VALIDO_S = 600   # la mappa dei file di Jellyfin vale 10 minuti
INDICE_MISS_PERCORSO_S = 15   # un file appena arrivato può comparire prima del prossimo rinnovo ordinario


def _identita_indice():
    profilo = profili.attivo()
    tok = _token()
    if profili.attivo()["id"] != profilo["id"]:
        raise RuntimeError("Profilo Jellyfin cambiato durante la ricerca.")
    chiave = (INDIRIZZO, profilo["id"], hashlib.sha256(tok.encode("utf-8")).digest())
    return chiave, tok, profilo.get("jellyfin_id")


def _indice_jellyfin(forza=False, precedente=None):
    """Snapshot dell'indice, isolato per server, profilo e credenziale."""
    global _indice
    with _indice_lock:
        chiave, tok, associato = _identita_indice()
        adesso = time.time()
        valido = (_indice.get("chiave") == chiave
                  and (not associato or _indice.get("uid") == associato)
                  and _indice["t"] > 0
                  and adesso - _indice["t"] < INDICE_VALIDO_S)
        # Una richiesta concorrente può avere già rinnovato lo snapshot.
        if valido and (not forza or (precedente is not None and _indice is not precedente)):
            return _indice
        from core import catalogo, visti
        uid = _id_utente(tok)
        if _identita_indice()[0] != chiave:
            raise RuntimeError("Profilo Jellyfin cambiato durante la ricerca.")
        q = "Recursive=true&IncludeItemTypes=Episode,Movie&Fields=Path&EnableUserData=false&EnableImages=false&EnableTotalRecordCount=false"
        percorsi, episodi, film = {}, {}, []
        elementi = _elementi([f"/Users/{uid}/Items?{q}", f"/Items?userId={uid}&{q}"], tok, rigoroso=True,
                             richiedi=lambda m, p: _richiesta(m, p, token=tok, timeout=20, server=chiave[0]))
        for it in elementi:
            if not isinstance(it, dict) or not isinstance(it.get("Id"), str) or not it["Id"]:
                raise RuntimeError("Elemento Jellyfin non valido nell'indice.")
            if it.get("Path"):
                percorso = os.path.normcase(os.path.abspath(it["Path"]))
                precedente_id = percorsi.setdefault(percorso, it["Id"])
                if precedente_id != it["Id"]:
                    percorsi[percorso] = None  # più ID per lo stesso file non sono una corrispondenza univoca
            if it.get("Type") == "Episode":
                stagione, episodio = _numeri_episodio(it)
                if stagione is not None and episodio is not None:
                    nome = visti.nome_serie({"percorso": it.get("Path") or "", "serie": it.get("SeriesName") or ""})
                    chiave_ep = (catalogo.chiave(nome), int(stagione), int(episodio))
                    precedente_id = episodi.setdefault(chiave_ep, it["Id"])
                    if precedente_id != it["Id"]:
                        episodi[chiave_ep] = None  # solo il percorso distingue le copie
            elif it.get("Type") == "Movie":
                film.append((catalogo.chiave(it.get("Name") or ""), it.get("ProductionYear"), it["Id"]))
        attuale, _, associato = _identita_indice()
        if attuale != chiave or (associato and associato != uid):
            raise RuntimeError("Profilo Jellyfin cambiato durante la ricerca.")
        # Pubblica solo un risultato completo, senza mutare gli snapshot già consegnati.
        _indice = {"t": time.time(), "chiave": chiave, "uid": uid,
                   "percorsi": percorsi, "episodi": episodi, "film": film}
        return _indice


def _id_di(voce):
    """Id in Jellyfin di una voce {"percorso"} o {"serie","stagione","episodio"} o {"titolo","anno"}; None se non c'è."""
    from core import catalogo
    ind = _indice_jellyfin()
    intervallo = INDICE_MISS_PERCORSO_S if voce.get("percorso") else 120
    for tentativo in (0, 1):
        if tentativo:
            if time.time() - ind["t"] <= intervallo:
                break
            ind = _indice_jellyfin(forza=True, precedente=ind)
        if voce.get("percorso"):
            trovato = ind["percorsi"].get(os.path.normcase(os.path.abspath(voce["percorso"])))
            if trovato:
                return trovato
            continue  # un percorso esplicito non autorizza una diversa copia o un titolo omonimo
        if voce.get("tipo") == "episodio" and voce.get("serie") is not None:
            trovato = ind["episodi"].get((catalogo.chiave(voce["serie"]), int(voce["stagione"]), int(voce["episodio"])))
            if trovato:
                return trovato
        if voce.get("tipo") == "film":
            k = catalogo.chiave(voce.get("titolo") or "")
            candidati = [(a, i) for c, a, i in ind["film"] if c == k]
            if voce.get("anno"):
                candidati = [x for x in candidati if x[0] == voce["anno"]]
            if len(candidati) == 1:
                return candidati[0][1]
    return None


def _rinnova_id_percorso(percorso, precedente, token):
    """Dopo un 404 di PlaybackInfo, cerca solo lo stesso file nel profilo corrente."""
    global _indice
    server = INDIRIZZO
    if _token() != token:
        raise RuntimeError("Profilo Jellyfin cambiato durante la ricerca.")
    with _indice_lock:
        ind = _indice_jellyfin()
        contesto = ind.get("chiave")
        chiave = os.path.normcase(os.path.abspath(percorso))
        trovato = ind["percorsi"].get(chiave)
        if trovato == precedente:
            # Un 404 conferma che l'ID non è più utilizzabile anche se l'indice
            # è appena stato letto. Limita solo le riletture successive dello stesso ID.
            adesso = time.monotonic()
            for k, scadenza in list(_rinnovi_404.items()):
                if scadenza <= adesso:
                    _rinnovi_404.pop(k)
            rinnovo = (contesto, chiave, precedente)
            if rinnovo not in _rinnovi_404:
                ind = _indice_jellyfin(forza=True, precedente=ind)
                if ind.get("chiave") != contesto:
                    raise RuntimeError("Profilo Jellyfin cambiato durante la ricerca.")
                _rinnovi_404[rinnovo] = time.monotonic() + INDICE_MISS_PERCORSO_S
                trovato = ind["percorsi"].get(chiave)
    if contesto is not None and _identita_indice()[0] != contesto:
        raise RuntimeError("Profilo Jellyfin cambiato durante la ricerca.")
    if not trovato or trovato == precedente:
        trovato = _cerca_id_percorso(percorso)
    if (_token() != token or INDIRIZZO != server
            or (contesto is not None and _identita_indice()[0] != contesto)):
        raise RuntimeError("Profilo Jellyfin cambiato durante la ricerca.")
    with _indice_lock:
        if trovato and trovato != precedente and _indice is ind and ind["percorsi"].get(chiave) != trovato:
            # Conserva il nuovo ID verificato per percorso senza riusare l'ID
            # obsoleto nei lookup per titolo. Gli altri snapshot restano immutati.
            percorsi = {**ind["percorsi"], chiave: trovato}
            episodi = {k: None if i == precedente else i for k, i in ind["episodi"].items()}
            film = [voce for voce in ind["film"] if voce[2] != precedente]
            _indice = dict(ind, percorsi=percorsi, episodi=episodi, film=film)
        return trovato if trovato and trovato != precedente else None


def segna_non_visto(item):
    tok = _token()
    uid = _id_utente(tok)
    for percorso in (f"/Users/{uid}/PlayedItems/{item}", f"/UserPlayedItems/{item}?userId={uid}"):
        try:
            _richiesta("DELETE", percorso, token=tok, timeout=10)
            return True
        except RuntimeError:
            continue
    return False


def rifletti_visto(voci, visto=True, contesto=None, *, verifica_locale=False):
    """Porta le marcature su Jellyfin esclusivamente nell'account originario."""
    from core import visti as registro_visti
    contesto = contesto if contesto is not None else profili.contesto_attivo()
    fatti = 0
    for v in voci:
        try:
            with profili.mantieni_attivo(contesto[0]) as attivo:
                if not attivo or profili.contesto_attivo() != contesto:
                    break
                if not token_attivo() or not in_esecuzione():
                    break
                if verifica_locale and v.get("tipo") == "episodio":
                    d = registro_visti.carica(rigorosa=True)
                    ep = (int(v["stagione"]), int(v["episodio"]))
                    if (ep in registro_visti.episodi_visti(d, v["serie"])) != visto:
                        continue  # una marcatura successiva ha cambiato l'intento
                item = _id_di(v)
                if not item and v.get("percorso"):
                    item = _cerca_id_percorso(v["percorso"])
                if item and (segna_visto(item) if visto else segna_non_visto(item)):
                    fatti += 1
        except Exception:
            logging.exception("visto in Jellyfin")
    return fatti


def id_elemento(percorso):
    """Id in Jellyfin del file (episodio o film) con questo percorso."""
    try:
        trovato = _id_di({"percorso": percorso})
        if trovato:
            return trovato
    except Exception:
        logging.exception("mappa file Jellyfin")
    return _cerca_id_percorso(percorso)


def _cerca_id_percorso(percorso):
    """Cerca un file appena indicizzato senza attendere la scadenza dell'indice completo."""
    chiave, tok, _ = _identita_indice()
    uid = _id_utente(tok)
    if _identita_indice()[0] != chiave:
        raise RuntimeError("Profilo Jellyfin cambiato durante la ricerca.")
    nome = os.path.splitext(os.path.basename(percorso))[0]
    cerca = urllib.parse.quote(nome[:60])
    candidati = _elementi([f"/Users/{uid}/Items?Recursive=true&IncludeItemTypes=Episode,Movie&Fields=Path"
                           f"&SearchTerm={cerca}",
                           f"/Items?userId={uid}&Recursive=true&IncludeItemTypes=Episode,Movie&Fields=Path"
                           f"&SearchTerm={cerca}"], tok, rigoroso=True,
                          richiedi=lambda m, p: _richiesta(m, p, token=tok, timeout=20, server=chiave[0]))
    attuale, _, _ = _identita_indice()
    if attuale != chiave:
        raise RuntimeError("Profilo Jellyfin cambiato durante la ricerca.")
    giusto = os.path.normcase(os.path.abspath(percorso))
    ids = {c["Id"] for c in candidati if isinstance(c, dict) and isinstance(c.get("Id"), str)
           and c.get("Path") and os.path.normcase(os.path.abspath(c["Path"])) == giusto}
    return next(iter(ids)) if len(ids) == 1 else None


def riproduci_su(sessione, percorso):
    """Fa partire il file sull'app Jellyfin scelta (dal punto in cui eri arrivato, se l'avevi iniziato)."""
    with profili.mantieni_attivo():
        tok = _token()
        uid = _id_utente(tok)
        item = id_elemento(percorso)
        if not item:
            raise RuntimeError("Jellyfin non conosce ancora questo file: premi «Aggiorna librerie» e riprova tra poco")
        if not any(s["Id"] == sessione and s.get("SupportsRemoteControl")
                   for s in _sessioni_account(tok, uid, 900)):
            raise RuntimeError("Il dispositivo non appartiene all'account Jellyfin attivo.")
        _richiesta("POST", f"/Sessions/{sessione}/Playing?playCommand=PlayNow&itemIds={item}", token=tok, timeout=15)
        return item


def in_riproduzione():
    """Cosa si sta guardando adesso e dove: [{"sessione", "nome", "titolo", "item", "posizione"}]."""
    tok = _token()
    uid = _id_utente(tok)
    out = []
    for x in _sessioni_account(tok, uid, 300):
        np_ = x.get("NowPlayingItem")
        if not np_ or x.get("Client") == "MyCinema":
            continue
        titolo = np_.get("Name") or ""
        if np_.get("SeriesName"):
            titolo = f"{np_['SeriesName']} S{np_.get('ParentIndexNumber') or 0:02d}E{np_.get('IndexNumber') or 0:02d}"
        out.append({"sessione": x["Id"], "nome": x.get("DeviceName") or x.get("Client") or "", "titolo": titolo,
                    "item": np_["Id"], "posizione": (x.get("PlayState") or {}).get("PositionTicks") or 0})
    return out


def sposta(da, a):
    """Passa quello che si sta guardando dal dispositivo «da» al dispositivo «a», dallo stesso punto.
    da: voce di in_riproduzione(); a: sessione di destinazione."""
    with profili.mantieni_attivo():
        tok = _token()
        uid = _id_utente(tok)
        sessioni = {s["Id"]: s for s in _sessioni_account(tok, uid, 900)}
        origine, destinazione = sessioni.get(da["sessione"]), sessioni.get(a)
        if (not origine or not destinazione or not destinazione.get("SupportsRemoteControl")
                or (origine.get("NowPlayingItem") or {}).get("Id") != da["item"] or a == da["sessione"]):
            raise RuntimeError("Il dispositivo o la riproduzione non corrispondono più all'account attivo.")
        posizione = (origine.get("PlayState") or {}).get("PositionTicks") or 0
        q = urllib.parse.urlencode({"playCommand": "PlayNow", "itemIds": da["item"],
                                    "startPositionTicks": max(int(posizione) - 30_000_000, 0)})
        _richiesta("POST", f"/Sessions/{a}/Playing?{q}", token=tok, timeout=15)
        try:
            _richiesta("POST", f"/Sessions/{da['sessione']}/Playing/Stop", token=tok, timeout=10)
        except Exception:
            pass


# --------------------------------------------------------------------------- «ti sei addormentato?»
def sessioni_complete():
    tok = _token()
    uid = _id_utente(tok)
    return _sessioni_account(tok, uid, 300)


def chiedi_se_sveglio(sessione, titolo):
    """Messaggio sulla TV per un minuto: basta pausa e play per dire «ci sono»."""
    _richiesta("POST", f"/Sessions/{sessione}/Message",
               {"Header": "Sei sveglio? 👀", "Text": f"È partito da solo {titolo}. Se ci sei, metti in Pausa qualche "
                "secondo e poi Play: così so dove sei arrivato.", "TimeoutMs": 60000}, token=_token(), timeout=10)


def pausa_film(sessione, quarto):
    """Film: pausa a ogni quarto con la domanda sulla TV. Premendo Play si continua da lì."""
    tok = _token()
    _richiesta("POST", f"/Sessions/{sessione}/Playing/Pause", token=tok, timeout=10)
    try:
        _richiesta("POST", f"/Sessions/{sessione}/Message",
                   {"Header": "Sei sveglio? 👀", "Text": f"Sei a {quarto}/4 del film: l'ho messo in pausa. "
                    "Premi Play per continuare.", "TimeoutMs": 60000}, token=tok, timeout=10)
    except Exception:
        pass


def pausa_sonno(sessione):
    """Mette in pausa e scrive sulla TV perché."""
    tok = _token()
    try:
        _richiesta("POST", f"/Sessions/{sessione}/Message",
                   {"Header": "Ti sei addormentato? 😴", "Text": "Ho messo in pausa e segnato dov'eri arrivato. "
                    "Premi Play per continuare.", "TimeoutMs": 60000}, token=tok, timeout=10)
    except Exception:
        pass
    _richiesta("POST", f"/Sessions/{sessione}/Playing/Pause", token=tok, timeout=10)


def _dati_utente(item, dati, tok, uid, richiedi=None):
    for metodo, percorso in (("POST", f"/UserItems/{item}/UserData?userId={uid}"),
                             ("POST", f"/Users/{uid}/Items/{item}/UserData")):
        try:
            return (richiedi(metodo, percorso, dati, timeout=10) if richiedi else
                    _richiesta(metodo, percorso, dati, token=tok, timeout=10))
        except RuntimeError:
            continue
    raise RuntimeError("Jellyfin non accetta la modifica del punto di visione")


def torna_al_segnalibro(seg):
    """Rimette il punto dov'eri e toglie il «visto» agli episodi andati avanti mentre dormivi.
    Restituisce gli episodi tolti come [(serie, stagione, episodio)] per aggiornare anche MyCinema."""
    tok = _token()
    uid = _id_utente(tok)
    tolti = []
    for item in seg["andati_avanti"]:
        for percorso in (f"/Users/{uid}/PlayedItems/{item}", f"/UserPlayedItems/{item}?userId={uid}"):
            try:
                _richiesta("DELETE", percorso, token=tok, timeout=10)
                break
            except RuntimeError:
                continue
        try:
            it = _elementi([f"/Users/{uid}/Items?Ids={item}&Fields=Path", f"/Items?userId={uid}&Ids={item}&Fields=Path"],
                           tok)
            if it and it[0].get("Type") == "Episode":
                v = _voce(it[0])
                tolti.append((v["percorso"], v["serie"], v["stagione"], v["episodio"]))
        except Exception:
            pass
    for item in seg["andati_avanti"]:   # quelli partiti mentre dormivi: da capo
        if item != seg["item"]:
            try:
                _dati_utente(item, {"PlaybackPositionTicks": 0, "Played": False}, tok, uid)
            except RuntimeError:
                pass
    _dati_utente(seg["item"], {"PlaybackPositionTicks": int(seg["posizione"] * 10_000_000), "Played": False},
                 tok, uid)
    return tolti


# --------------------------------------------------------------------------- visto ai titoli di coda
_coda_cache = {}


def inizio_titoli_coda(item, richiedi=None):
    """Secondo in cui iniziano i titoli di coda (riconosciuti dal plugin Intro Skipper), o None."""
    usa_cache = richiedi is None
    if usa_cache:
        if item in _coda_cache:
            return _coda_cache[item]
        tok = _token()

        def richiedi(percorso):
            return _richiesta("GET", percorso, token=tok, timeout=10)

    id_item = urllib.parse.quote(item, safe="")
    inizio = None
    try:   # Jellyfin 10.10+: «segmenti» (il plugin li scrive come Outro)
        r = richiedi(f"/MediaSegments/{id_item}?includeSegmentTypes=Outro") or {}
        segmenti = [x for x in r.get("Items") or [] if str(x.get("Type", "")).lower() == "outro"]
        if segmenti:
            inizio = min(x.get("StartTicks", 0) for x in segmenti) / 10_000_000
    except RuntimeError:
        pass
    if inizio is None:   # versioni del plugin che hanno un indirizzo loro
        for percorso in (f"/Episode/{id_item}/IntroSkipperSegments", f"/Episode/{id_item}/Timestamps"):
            try:
                r = richiedi(percorso) or {}
            except RuntimeError:
                continue
            c = r.get("Credits") or r.get("Outro") or {}
            if c.get("Valid", True) and c.get("Start"):
                inizio = float(c["Start"])
                break
    if usa_cache:
        _coda_cache[item] = inizio
    return inizio


def segna_visto(item, *, uid=None, richiedi=None):
    if richiedi is None:
        tok = _token()
        uid = _id_utente(tok)

        def richiedi(metodo, percorso, timeout=10):
            return _richiesta(metodo, percorso, token=tok, timeout=timeout)

    if not uid:
        return False
    for percorso in (f"/Users/{uid}/PlayedItems/{item}", f"/UserPlayedItems/{item}?userId={uid}"):
        try:
            richiedi("POST", percorso, timeout=10)
            return True
        except RuntimeError:
            continue
    return False


def film_finito(posizione_s, durata_s, coda_s=None):
    """Un film fermato sui titoli di coda va considerato visto anche sotto il 90% di Jellyfin: i titoli dei film
    (per esempio i Marvel) durano anche 13-15 minuti e il plugin riconosce spesso solo la parte che scorre.
    Mai prima dell'85%; poi basta essere a 5 minuti dai titoli riconosciuti, oppure a meno di 15 minuti
    (e meno del 12%) dalla fine."""
    if not posizione_s:
        return False
    if not durata_s:
        return bool(coda_s and coda_s > 60 and posizione_s >= coda_s - 15)
    if posizione_s < 0.85 * durata_s:
        return False
    if coda_s and coda_s > 0.5 * durata_s and posizione_s >= coda_s - 300:
        return True
    return durata_s - posizione_s <= min(15 * 60, 0.12 * durata_s)


def visti_ai_titoli_di_coda(attivita, log=print):
    """Episodi e film lasciati «a metà» ma già arrivati ai titoli di coda: li segno come visti.
    Restituisce quanti ne ha segnati."""
    from core import visti as registro_visti
    attivita = attivita or {}
    contesto = attivita.get("_contesto_profilo")
    richiedi = None
    uid = attivita.get("_utente_attivita")
    if contesto is not None:
        server = attivita.get("_server_attivita")
        with profili.mantieni_attivo():
            if (contesto != profili.contesto_attivo() or server != INDIRIZZO
                    or not uid or profili.attivo().get("jellyfin_id") != uid):
                return 0
            token = token_attivo()
        if not token:
            return 0

        def richiedi(metodo, percorso, timeout=10):
            with profili.mantieni_attivo():
                if contesto != profili.contesto_attivo() or server != INDIRIZZO or token != token_attivo():
                    raise RuntimeError("Contesto Jellyfin cambiato")
            return _richiesta(metodo, percorso, token=token, timeout=timeout, server=server)

    fatti = 0
    for v in attivita.get("continua", []):
        if not v.get("id") or not v.get("posizione_s"):
            continue
        coda = (inizio_titoli_coda(v["id"], richiedi=lambda p: richiedi("GET", p)) if richiedi
                else inizio_titoli_coda(v["id"]))
        if v.get("tipo") == "film":
            finito = film_finito(v["posizione_s"], v.get("durata_s"), coda)
        else:
            finito = bool(coda and coda > 60 and v["posizione_s"] >= coda - 15)
        if not finito:
            continue
        with profili.mantieni_attivo():
            if contesto is not None and contesto != profili.contesto_attivo():
                break
            if not registro_visti.ripresa_ammessa(v):
                continue
            segnato = segna_visto(v["id"], uid=uid, richiedi=richiedi) if richiedi else segna_visto(v["id"])
        if segnato:
            fatti += 1
            log(f"visto ai titoli di coda: {v.get('serie') or ''} {v.get('titolo')}".replace("  ", " "))
    return fatti


# --------------------------------------------------------------------------- Jellyfin: plugin utili e anteprime
PLUGIN_EXTRA = {   # nome nel catalogo: (a cosa serve, catalogo; None = quello ufficiale di Jellyfin)
    "Subtitle Extract": ("estrae i sottotitoli interni: niente ritardi quando la TV deve convertire", None),
    "AniList": ("trame, locandine e titoli degli anime da AniList", None),
    "Playback Reporting": ("statistiche dettagliate: cosa guardi, quanto, su quale dispositivo", None),
}


def installa_plugin(nomi, log=print, riavvia=True, stop=None):
    """Installa dal catalogo i plugin mancanti e riavvia Jellyfin una sola volta."""
    if stop is not None and stop.is_set():
        return {}
    tok = _token()
    gia = plugin_installati()
    pacchetti = None
    esito, nuovi = {}, False
    for nome in nomi:
        if stop is not None and stop.is_set():
            return esito
        if nome in gia:
            esito[nome] = True
            continue
        if pacchetti is None:
            pacchetti = _richiesta("GET", "/Packages", token=tok, timeout=60) or []
        if stop is not None and stop.is_set():
            return esito
        p = next((x for x in pacchetti if (x.get("name") or "").lower() == nome.lower()), None)
        if not p or not p.get("versions"):
            log(f"{nome}: non disponibile per questa versione di Jellyfin")
            esito[nome] = False
            continue
        v = p["versions"][0]
        q = urllib.parse.urlencode({"assemblyGuid": p.get("guid", ""), "version": v.get("version", ""),
                                    "repositoryUrl": v.get("repositoryUrl") or ""})
        log(f"Installo {nome} {v.get('version', '')}…")
        if stop is not None and stop.is_set():
            return esito
        try:
            _richiesta("POST", f"/Packages/Installed/{urllib.parse.quote(p['name'])}?{q}", token=tok, timeout=120)
            esito[nome], nuovi = True, True
        except RuntimeError as exc:
            log(f"{nome}: {exc}")
            esito[nome] = False
    if nuovi and riavvia:
        if stop is not None:
            if stop.wait(20):
                return esito
        else:
            time.sleep(20)
        if stop is not None and stop.is_set():
            return esito
        log("Riavvio Jellyfin per attivare i plugin…")
        try:
            _richiesta("POST", "/System/Restart", token=tok)
        except Exception:
            pass
        if stop is not None:
            if stop.wait(8):
                return esito
        else:
            time.sleep(8)
        for _ in range(60):
            if stop is not None and stop.is_set():
                return esito
            if in_esecuzione():
                break
            if stop is not None:
                if stop.wait(3):
                    return esito
            else:
                time.sleep(3)
        if stop is not None:
            if stop.wait(5):
                return esito
        else:
            time.sleep(5)
    return esito


OGNI_ORE_ANTEPRIME = 2     # le anteprime si creano anche di giorno, ogni 2 ore (solo per i video che non le hanno):
                           # mentre guardi qualcosa MyCinema le ferma, e le fa ripartire quando hai finito
_ORA = 36_000_000_000      # un'ora in «tick» di Jellyfin

def _attivita_anteprime(tok):
    for t in _richiesta("GET", "/ScheduledTasks", token=tok) or []:
        if "trickplay" in (t.get("Key") or t.get("Name") or "").lower():
            return t
    return None


def _a_intervalli(t, ore=None):
    ore = ore or OGNI_ORE_ANTEPRIME
    trig = (t or {}).get("Triggers") or []
    return len(trig) == 1 and trig[0].get("Type") == "IntervalTrigger" and trig[0].get("IntervalTicks") == ore * _ORA


def attiva_anteprime(log=print, stop=None):
    """Anteprime mentre scorri (Trickplay): le miniature delle scene quando vai avanti o indietro.
    Le crea per le librerie Serie TV, Anime e Film, ogni 2 ore (solo per i video che non le hanno ancora).
    Crearle occupa la scheda video e il disco: mentre guardi qualcosa MyCinema le ferma e poi le fa ripartire."""
    if stop is not None and stop.is_set():
        return 0
    tok = _token()
    fatte = 0
    for lib in _richiesta("GET", "/Library/VirtualFolders", token=tok) or []:
        if stop is not None and stop.is_set():
            return fatte
        if lib.get("CollectionType") not in ("tvshows", "movies"):
            continue
        opz = dict(lib.get("LibraryOptions") or {})
        opz.update({"EnableTrickplayImageExtraction": True, "ExtractTrickplayImagesDuringLibraryScan": False})
        if stop is not None and stop.is_set():
            return fatte
        _richiesta("POST", "/Library/VirtualFolders/LibraryOptions", {"Id": lib.get("ItemId"), "LibraryOptions": opz},
                   token=tok)
        fatte += 1
    if stop is not None and stop.is_set():
        return fatte
    try:
        conf = _richiesta("GET", "/System/Configuration", token=tok) or {}
        t = dict(conf.get("TrickplayOptions") or {})
        hw = accelerazione_attiva() == "nvenc"
        t.update({"EnableHwAcceleration": hw, "EnableHwEncoding": hw, "ProcessThreads": 1})
        conf["TrickplayOptions"] = t
        if stop is not None and stop.is_set():
            return fatte
        _richiesta("POST", "/System/Configuration", conf, token=tok)
    except Exception:
        pass
    if stop is not None and stop.is_set():
        return fatte
    try:
        t = _attivita_anteprime(tok)
        if t and (stop is None or not stop.is_set()):
            _richiesta("POST", f"/ScheduledTasks/{t['Id']}/Triggers",
                       [{"Type": "IntervalTrigger", "IntervalTicks": OGNI_ORE_ANTEPRIME * _ORA}], token=tok)
    except Exception:
        pass
    log(f"Anteprime attivate in {fatte} librerie (si creano ogni 2 ore, in pausa mentre guardi)")
    return fatte


def anteprime_attive():
    """Vere solo se sono attive e impostate come vuole MyCinema (ogni 2 ore, non durante la scansione)."""
    try:
        tok = _token()
        libs = _richiesta("GET", "/Library/VirtualFolders", token=tok, timeout=10) or []
        video = [x for x in libs if x.get("CollectionType") in ("tvshows", "movies")]
        if not video:
            return False
        for x in video:
            o = x.get("LibraryOptions") or {}
            if not o.get("EnableTrickplayImageExtraction") or o.get("ExtractTrickplayImagesDuringLibraryScan"):
                return False
        return bool(_a_intervalli(_attivita_anteprime(tok)))
    except Exception:
        return False


def sistema_anteprime_vecchie(log=print, stop=None):
    """Chi aveva attivato le anteprime con una versione precedente: le sistemo senza chiedere."""
    try:
        if stop is not None and stop.is_set():
            return False
        tok = _token()
        libs = _richiesta("GET", "/Library/VirtualFolders", token=tok, timeout=10) or []
        if stop is not None and stop.is_set():
            return False
        if any((x.get("LibraryOptions") or {}).get("EnableTrickplayImageExtraction") for x in libs) \
                and not anteprime_attive():
            attiva_anteprime(log, stop=stop)
            return stop is None or not stop.is_set()
    except Exception:
        pass
    return False


def anime_con_anilist(log=print, stop=None):
    """Imposta AniList come prima fonte per la libreria Anime; interrompibile in chiusura."""
    if stop is not None and stop.is_set():
        return False
    tok = _token()
    librerie = _richiesta("GET", "/Library/VirtualFolders", token=tok) or []
    for lib in librerie:
        if stop is not None and stop.is_set():
            return False
        if (lib.get("Name") or "").lower() != "anime":
            continue
        opz = dict(lib.get("LibraryOptions") or {})
        tipi = [t for t in opz.get("TypeOptions") or [] if t.get("Type") not in ("Series", "Season", "Episode")]
        for tipo in ("Series", "Season", "Episode"):
            tipi.append({"Type": tipo, "MetadataFetchers": ["AniList", "TheMovieDb"],
                         "MetadataFetcherOrder": ["AniList", "TheMovieDb"],
                         "ImageFetchers": ["AniList", "TheMovieDb"], "ImageFetcherOrder": ["AniList", "TheMovieDb"]})
        opz["TypeOptions"] = tipi
        if stop is not None and stop.is_set():
            return False
        _richiesta("POST", "/Library/VirtualFolders/LibraryOptions", {"Id": lib.get("ItemId"), "LibraryOptions": opz},
                   token=tok)
        if stop is not None and stop.is_set():
            return True
        log("AniList impostato per la libreria Anime")
        try:
            if stop is not None and stop.is_set():
                return True
            _richiesta("POST", f"/Items/{lib.get('ItemId')}/Refresh?metadataRefreshMode=FullRefresh"
                               "&imageRefreshMode=FullRefresh&replaceAllMetadata=false", token=tok)
        except Exception:
            pass
        return True
    return False

def statistiche_riproduzione():
    """Statistiche Playback Reporting del solo account Jellyfin verificato."""
    from uuid import UUID

    with profili.mantieni_attivo():
        contesto, server = profili.contesto_attivo(), INDIRIZZO
        tok = token_attivo()
    if not tok:
        return None

    def valida():
        with profili.mantieni_attivo():
            return (contesto == profili.contesto_attivo() and server == INDIRIZZO
                    and tok == token_attivo())

    def query(sql):
        if not valida():
            raise RuntimeError("Contesto statistiche cambiato")
        r = _richiesta("POST", "/user_usage_stats/submit_custom_query",
                       {"CustomQueryString": sql, "ReplaceUserId": False}, token=tok, timeout=20,
                       server=server) or {}
        if not valida():
            raise RuntimeError("Contesto statistiche cambiato")
        return r.get("results") or []

    try:
        # Playback Reporting usa il GUID senza trattini. Il filtro è costruito
        # soltanto da un ID autenticato e convalidato, mai da una stringa libera.
        uid = UUID(_id_utente(tok)).hex
        filtro = f" WHERE UserId = '{uid}' COLLATE NOCASE "
        disp = query("SELECT DeviceName, SUM(PlayDuration) FROM PlaybackActivity" + filtro +
                     "GROUP BY DeviceName ORDER BY 2 DESC LIMIT 8")
        metodi = query("SELECT PlaybackMethod, COUNT(*) FROM PlaybackActivity" + filtro + "GROUP BY PlaybackMethod")
        totale = query("SELECT SUM(PlayDuration) FROM PlaybackActivity" + filtro)
        giorni = query("SELECT date(DateCreated), SUM(PlayDuration) FROM PlaybackActivity" + filtro +
                       "AND DateCreated >= datetime('now', '-179 days') GROUP BY date(DateCreated) ORDER BY date(DateCreated)")
        cronologia = query("SELECT DateCreated, ItemName, ItemType, DeviceName, PlayDuration FROM PlaybackActivity" +
                           filtro + "ORDER BY DateCreated DESC LIMIT 30")
    except (RuntimeError, ValueError, TypeError):
        return None
    return {"dispositivi": [(r[0], round(float(r[1] or 0) / 60)) for r in disp],
            "metodi": {str(r[0]).split(" ")[0]: int(r[1]) for r in metodi},
            "secondi_totali": float(totale[0][0] or 0) if totale and totale[0] else 0,
            "giorni": [(str(r[0]), float(r[1] or 0)) for r in giorni if r and r[0]],
            "cronologia": [tuple(r) for r in cronologia if r and len(r) >= 5]}


# --------------------------------------------------------------------------- lavori pesanti: pausa mentre guardi
def _pesante(t):
    """Anteprime, scansione della libreria, analisi delle sigle: usano disco e scheda video."""
    testo = f"{t.get('Key') or ''} {t.get('Name') or ''}".lower()
    return ("trickplay" in testo or (t.get("Key") or "") == "RefreshLibrary" or "intro" in testo
            or "segment" in testo or "chapter" in testo)


def _rallentabile(t):
    """Anteprime e scansione: Jellyfin le fa con processi di cui si può abbassare la priorità."""
    testo = f"{t.get('Key') or ''} {t.get('Name') or ''}".lower()
    return "trickplay" in testo or (t.get("Key") or "") == "RefreshLibrary"


# A basso regime: priorità minima e un lavoro alla volta (i valori di prima si rimettono quando smetti di guardare)
REGIME_BASSO = {"LibraryScanFanoutConcurrency": 1, "LibraryMetadataRefreshConcurrency": 1,
                "ParallelImageEncodingLimit": 1}
REGIME_BASSO_TRICKPLAY = {"ProcessPriority": "Idle", "ProcessThreads": 1}


def rallenta_jellyfin():
    """Mentre guardi: anteprime e scansione continuano a priorità minima. True se ha cambiato qualcosa."""
    if impostazioni.carica().get("jellyfin_regime"):
        return False   # già rallentato (e i valori originali sono già salvati)
    tok = _token()
    conf = _richiesta("GET", "/System/Configuration", token=tok, timeout=15) or {}
    if not isinstance(conf, dict) or not conf:
        return False
    trick = conf.get("TrickplayOptions") or {}
    originali = {"conf": {k: conf.get(k) for k in REGIME_BASSO if k in conf},
                 "trickplay": {k: trick.get(k) for k in REGIME_BASSO_TRICKPLAY if k in trick}}
    impostazioni.imposta("jellyfin_regime", originali)   # prima salvo, poi cambio
    for k, v in REGIME_BASSO.items():
        if k in conf:
            conf[k] = v
    for k, v in REGIME_BASSO_TRICKPLAY.items():
        if k in trick:
            trick[k] = 64 if (k == "ProcessPriority" and isinstance(trick[k], int)) else v   # 64 = Idle
    _richiesta("POST", "/System/Configuration", conf, token=tok, timeout=15)
    return True


def ripristina_jellyfin():
    """Rimette i valori di prima (anche dopo un riavvio di MyCinema). True se ha rimesso qualcosa."""
    originali = impostazioni.carica().get("jellyfin_regime")
    if not originali:
        return False
    tok = _token()
    conf = _richiesta("GET", "/System/Configuration", token=tok, timeout=15) or {}
    if not isinstance(conf, dict) or not conf:
        return False
    conf.update(originali.get("conf") or {})
    if isinstance(conf.get("TrickplayOptions"), dict):
        conf["TrickplayOptions"].update(originali.get("trickplay") or {})
    _richiesta("POST", "/System/Configuration", conf, token=tok, timeout=15)
    impostazioni.imposta("jellyfin_regime", None)
    return True


def ferma_lavori_pesanti(solo_non_rallentabili=False):
    """Ferma i lavori pesanti di Jellyfin in corso e ricorda quali erano (per farli ripartire dopo).
    solo_non_rallentabili: a basso regime fermo solo quelli di cui non si può abbassare la priorità (sigle)."""
    tok = _token()
    fermati = []
    for t in _richiesta("GET", "/ScheduledTasks", token=tok, timeout=10) or []:
        if solo_non_rallentabili and _rallentabile(t):
            continue
        if _pesante(t) and (t.get("State") or "") in ("Running", "Cancelling"):
            try:
                _richiesta("DELETE", f"/ScheduledTasks/Running/{t['Id']}", token=tok, timeout=10)
                fermati.append(t["Id"])
            except Exception:
                pass
    if fermati:
        imp = impostazioni.carica()
        impostazioni.imposta("jellyfin_fermati", sorted(set(imp.get("jellyfin_fermati") or []) | set(fermati)))
    return fermati


def riprendi_lavori_pesanti():
    """Fa ripartire i lavori fermati mentre guardavi (riprendono da dove erano: rifanno solo quello che manca)."""
    ids = impostazioni.carica().get("jellyfin_fermati") or []
    if not ids:
        return []
    tok = _token()
    ripartiti = []
    for i in ids:
        try:
            _richiesta("POST", f"/ScheduledTasks/Running/{i}", token=tok, timeout=10)
            ripartiti.append(i)
        except Exception:
            pass
    impostazioni.imposta("jellyfin_fermati", [])
    return ripartiti
