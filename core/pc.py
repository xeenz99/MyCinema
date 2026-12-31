"""Il PC che fa da casa ai film: rete, riposo e risveglio, schermo intero, scheda video."""
import ctypes
import json
import logging
import os
import secrets
import socket
import subprocess
import tempfile

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001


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


# L'accensione da PC spento è un interruttore del driver, diverso dal risveglio dalla sospensione: ogni marca lo chiama a modo suo.
DA_SPENTO = "$_.RegistryKeyword -in 'S5WakeOnLan','WakeFromS5' -or $_.DisplayName -match 'Shutdown Wake|power off state'"


def scheda_di_rete():
    """La scheda di rete via cavo collegata: {nome, descrizione, mac, ip, velocita, bus, wol_magic, wol_pattern, da_spento}."""
    script = ("$a = Get-NetAdapter -Physical | Where-Object { $_.Status -eq 'Up' -and $_.MediaType -eq '802.3' } | "
              "Sort-Object -Property LinkSpeed -Descending | Select-Object -First 1; if ($a) { "
              "$p = Get-NetAdapterPowerManagement -Name $a.Name -ErrorAction SilentlyContinue; "
              "$h = Get-NetAdapterHardwareInfo -Name $a.Name -ErrorAction SilentlyContinue; "
              "$i = Get-NetIPAddress -InterfaceIndex $a.ifIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue | Select-Object -First 1; "
              "$s = Get-NetAdapterAdvancedProperty -Name $a.Name -ErrorAction SilentlyContinue | Where-Object { " + DA_SPENTO + " } | Select-Object -First 1; "
              "[pscustomobject]@{nome=$a.Name; descrizione=$a.InterfaceDescription; mac=$a.MacAddress; ip=\"$($i.IPAddress)\"; "
              "velocita=$a.LinkSpeed; bus=$(if ($h) { $h.BusNumber } else { $null }); "
              "pnp=$a.PnPDeviceID; wol_magic=\"$($p.WakeOnMagicPacket)\"; wol_pattern=\"$($p.WakeOnPattern)\"; da_spento=\"$($s.RegistryValue)\"} "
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


def script_risveglio(scheda, da_spento=False):
    """Script da amministratore: la scheda di rete sveglia il PC, solo col «pacchetto magico» (col traffico qualsiasi si riaccenderebbe da solo)."""
    scheda = str(scheda).replace("'", "''")
    return "\n".join([
        "$out = @()", f"$n = '{scheda}'",
        "try { Set-NetAdapterPowerManagement -Name $n -WakeOnMagicPacket Enabled -WakeOnPattern Disabled -ErrorAction Stop; $out += 'pm=ok' } catch { $out += 'pm=' + $_.Exception.Message }",
        'try { Set-NetAdapterAdvancedProperty -Name $n -RegistryKeyword "*WakeOnMagicPacket" -RegistryValue 1 -ErrorAction Stop } catch {}',
        'try { Set-NetAdapterAdvancedProperty -Name $n -RegistryKeyword "*WakeOnPattern" -RegistryValue 0 -ErrorAction Stop } catch {}',
        # Un PC spento apposta resta spento quando la TV o un altro apparecchio manda il segnale, se non si è scelto il contrario.
        "Get-NetAdapterAdvancedProperty -Name $n -ErrorAction SilentlyContinue | Where-Object { " + DA_SPENTO + " } | ForEach-Object { "
        f"try {{ Set-NetAdapterAdvancedProperty -Name $n -RegistryKeyword $_.RegistryKeyword -RegistryValue {int(bool(da_spento))} -ErrorAction Stop; " "$out += 'spento=ok' } catch { $out += 'spento=' + $_.Exception.Message } }",
        "$d = (Get-NetAdapter -Name $n).InterfaceDescription",
        'powercfg /deviceenablewake "$d" | Out-Null',
        "$out += 'wake=' + ((powercfg /devicequery wake_armed) -contains $d)",
        '$out -join "`n" | Out-File -FilePath $ESITO -Encoding utf8',
    ])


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
        "    if ($exe -match 'devicedesk|mycinema') { continue }",
        "    powercfg /requestsoverride PROCESS $exe AWAYMODE SYSTEM EXECUTION | Out-Null",
        "    $out += \"ignorato=$exe ($sezione)\"",
        "  }",
        "}",
        "if (-not $out) { $out += 'nessuno' }",
        '$out -join "`n" | Out-File -FilePath $ESITO -Encoding utf8',
    ])


def profilo_rete():
    """Tipo della rete a cui è collegato il PC: 'Public', 'Private' o 'DomainAuthenticated' (None se non si sa).
    Con una rete «pubblica» Windows blocca la TV anche se la porta di MyCinema è aperta."""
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


def tieni_sveglio(si):
    """Impedisce il riposo finché si=True (es. mentre si guarda un film dalla TV)."""
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if si else 0))
    except Exception:
        pass


_sveglia = {"timer": None, "quando": None}


def sveglia_alle(quando):
    """Il PC, se sta dormendo, si sveglia a quell'ora (secondi da epoch); None toglie la sveglia. False se Windows non la accetta."""
    if quando == _sveglia["quando"]:
        return _sveglia["timer"] is not None
    try:
        k = ctypes.windll.kernel32
        k.CreateWaitableTimerW.restype = ctypes.c_void_p
        if _sveglia["timer"] is None:
            _sveglia["timer"] = k.CreateWaitableTimerW(None, True, None)
        timer = ctypes.c_void_p(_sveglia["timer"])
        if quando is None:
            k.CancelWaitableTimer(timer)
            riuscita = False
        else:
            # Un FILETIME: decimi di microsecondo dal 1601, in UTC. L'ultimo argomento è «riprendi dalla sospensione».
            scadenza = ctypes.c_longlong(int((quando + 11644473600) * 10_000_000))
            riuscita = bool(k.SetWaitableTimer(timer, ctypes.byref(scadenza), 0, None, None, True))
        _sveglia["quando"] = quando
        return riuscita
    except Exception:
        return False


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


def sospendi():
    """Mette il PC in sospensione (come Start › Arresta › Sospendi)."""
    try:
        ctypes.windll.powrprof.SetSuspendState(0, 0, 0)
        return True
    except Exception:
        return False


def spegni(forzato=False):
    """Spegne il PC adesso. Senza «forzato» un documento non salvato lo ferma, come da Start: con un ritardo maggiore di zero
    Windows forzerebbe sempre, perciò il preavviso lo conta core.spegnimento."""
    try:
        subprocess.Popen(["shutdown", "/s", *(["/f"] if forzato else []), "/t", "0"], creationflags=NO_WINDOW)
        return True
    except Exception:
        logging.exception("spegnimento")
        return False


# Coprono tutto lo schermo ma non sono giochi: sovrimpressioni della scheda video, sfondi animati, schermata di blocco, Windows.
_NON_GIOCHI = {"nvidia overlay.exe", "nvidia share.exe", "wallpaper32.exe", "wallpaper64.exe", "lively.exe", "lockapp.exe", "logonui.exe",
               "explorer.exe", "searchhost.exe", "startmenuexperiencehost.exe", "shellexperiencehost.exe", "textinputhost.exe", "dwm.exe"}
_ultimo = ""  # resta anche nei due minuti dopo
_visto = ""   # il programma a schermo intero di adesso: si scrive in «Cosa sta facendo» e nel registro


def _nome_programma(pid):
    try:
        import psutil
        return psutil.Process(pid).name()
    except Exception:
        return ""


def _nostro(pid):
    """La finestra è di CineFresh o del componente Edge che disegna la sua pagina."""
    if pid == os.getpid():
        return True
    try:
        import psutil
        return any(p.pid == os.getpid() for p in psutil.Process(pid).parents())
    except Exception:
        return False


def _finestra_davanti():
    """(pid, classe, stile esteso, stile, finestra, monitor) della finestra in primo piano; None se non c'è o non si legge."""
    from ctypes import wintypes
    u = ctypes.windll.user32
    u.GetForegroundWindow.restype = wintypes.HWND
    h = u.GetForegroundWindow()
    if not h:
        return None
    pid = wintypes.DWORD()
    u.GetWindowThreadProcessId(wintypes.HWND(h), ctypes.byref(pid))
    classe = ctypes.create_unicode_buffer(64)
    u.GetClassNameW(wintypes.HWND(h), classe, 64)
    u.GetWindowLongW.restype = ctypes.c_long
    esteso, stile = (u.GetWindowLongW(wintypes.HWND(h), n) & 0xFFFFFFFF for n in (-20, -16))

    class Monitor(ctypes.Structure):
        _fields_ = [("dimensione", wintypes.DWORD), ("tutto", wintypes.RECT), ("lavoro", wintypes.RECT), ("flag", wintypes.DWORD)]
    m, r = Monitor(), wintypes.RECT()
    m.dimensione = ctypes.sizeof(Monitor)
    u.MonitorFromWindow.restype = wintypes.HANDLE
    if not (u.GetMonitorInfoW(wintypes.HANDLE(u.MonitorFromWindow(wintypes.HWND(h), 2)), ctypes.byref(m))
            and u.GetWindowRect(wintypes.HWND(h), ctypes.byref(r))):
        zero = (0, 0, 0, 0)
        return pid.value, classe.value, esteso, stile, zero, zero   # nel dubbio copre lo schermo: non disturbo
    return (pid.value, classe.value, esteso, stile, (r.left, r.top, r.right, r.bottom),
            (m.tutto.left, m.tutto.top, m.tutto.right, m.tutto.bottom))


def _finestra_di_gioco(mia, classe, esteso, finestra, monitor, stile=0, programma=""):
    """La finestra in primo piano è di un altro programma e copre tutto il monitor. Non contano CineFresh (anche mentre fa vedere un
    video), il desktop, le finestre trasparenti o che non si possono attivare e quelle solo ingrandite, con la loro barra del titolo."""
    sovrimpressione = esteso & (0x20 | 0x08000000)   # WS_EX_TRANSPARENT, WS_EX_NOACTIVATE
    ingrandita = stile & 0x01000000 and stile & 0x00C00000 == 0x00C00000   # WS_MAXIMIZE con WS_CAPTION
    copre = (finestra[0] <= monitor[0] and finestra[1] <= monitor[1] and finestra[2] >= monitor[2] and finestra[3] >= monitor[3])
    return bool(copre and not mia and not sovrimpressione and not ingrandita and classe not in ("Progman", "WorkerW", "Shell_TrayWnd")
                and programma.lower() not in _NON_GIOCHI)


def programma_a_schermo_intero():
    """Il nome del gioco o del video a schermo intero di un altro programma («?» se non si sa); vuoto se non c'è."""
    global _visto, _ultimo
    nome = ""
    try:
        stato = ctypes.c_int(0)
        ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(stato))
        # 2 occupato, 3 Direct3D a schermo intero, 4 presentazione. Windows lo dice anche per il video di CineFresh: si guarda chi è davanti.
        if stato.value in (2, 3, 4):
            davanti = _finestra_davanti()
            if davanti:
                pid, classe, esteso, stile, finestra, monitor = davanti
                mia, programma = _nostro(pid), _nome_programma(pid)
                if _finestra_di_gioco(mia, classe, esteso, finestra, monitor, stile, programma) or stato.value == 4 and not mia:
                    nome = programma or "?"
    except Exception:
        logging.debug("programma a schermo intero", exc_info=True)
    if nome != _visto:
        _visto, _ultimo = nome, nome or _ultimo
        logging.info("schermo intero: %s", nome or "nessuno")
    return nome


def schermo_intero_attivo():
    """True se c'è un gioco o un video a schermo intero di un altro programma (o una presentazione): allora non sospendo."""
    return bool(programma_a_schermo_intero())
