"""Guardare fuori casa con Tailscale (gratuito): il telefono raggiunge il PC come se fosse nel Wi-Fi di casa,
senza aprire porte del router. Sul PC e sul telefono si installa Tailscale e si entra con lo stesso account;
nell'app Jellyfin del telefono si aggiunge il server con l'indirizzo Tailscale del PC.
"""
import json
import os
import shutil
import subprocess

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PAGINA = "https://tailscale.com/download/windows"


def eseguibile():
    for p in (os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Tailscale", "tailscale.exe"),
              os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "Tailscale",
                           "tailscale.exe")):
        if os.path.exists(p):
            return p
    return shutil.which("tailscale")


def _cmd(*args, timeout=15):
    exe = eseguibile()
    if not exe:
        return None
    try:
        r = subprocess.run([exe, *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout, creationflags=NO_WINDOW)
    except Exception:
        return None
    return r


def stato():
    """{"installato", "collegato", "ip", "nome", "altri": [(nome, online)]}"""
    out = {"installato": bool(eseguibile()), "collegato": False, "ip": None, "nome": None, "altri": []}
    if not out["installato"]:
        return out
    r = _cmd("status", "--json")
    if r is None or r.returncode != 0:
        return out
    try:
        d = json.loads(r.stdout or "{}")
    except ValueError:
        return out
    out["collegato"] = d.get("BackendState") == "Running"
    io = d.get("Self") or {}
    ips = [x for x in io.get("TailscaleIPs") or [] if "." in x]
    out["ip"] = ips[0] if ips else None
    out["nome"] = (io.get("DNSName") or "").rstrip(".") or io.get("HostName")
    for p in (d.get("Peer") or {}).values():
        out["altri"].append((p.get("HostName") or p.get("DNSName") or "?", bool(p.get("Online"))))
    return out


def installa():
    """Installa Tailscale con winget (Windows chiede una conferma). Se winget non c'è, apre la pagina."""
    if shutil.which("winget"):
        subprocess.Popen(["winget", "install", "--id", "Tailscale.Tailscale", "-e", "--accept-source-agreements",
                          "--accept-package-agreements"], creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
        return True
    import webbrowser
    webbrowser.open(PAGINA)
    return False


def accedi():
    """Fa partire l'accesso a Tailscale e apre nel browser la pagina dove entri (con Google, Microsoft o Apple).
    True se ho trovato e aperto la pagina."""
    import re
    import threading
    import time
    import webbrowser
    exe = eseguibile()
    if not exe:
        return False
    p = subprocess.Popen([exe, "login"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    trovato = {"url": None}

    def leggi():
        for riga in p.stdout:
            m = re.search(r"https://login\.tailscale\.com/\S+", riga)
            if m:
                trovato["url"] = m.group(0)
                break
    threading.Thread(target=leggi, daemon=True).start()
    limite = time.time() + 20
    while not trovato["url"] and time.time() < limite and p.poll() is None:
        time.sleep(0.3)
    if trovato["url"]:
        webbrowser.open(trovato["url"])
        return True
    gui = os.path.join(os.path.dirname(exe), "tailscale-ipn.exe")
    if os.path.exists(gui):   # riserva: l'app di Tailscale vicino all'orologio ha il suo «Log in»
        subprocess.Popen([gui], creationflags=NO_WINDOW)
    return False


def indirizzo_jellyfin(porta=8096):
    s = stato()
    return f"http://{s['ip']}:{porta}" if s.get("ip") else None
