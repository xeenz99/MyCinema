"""Guardare fuori casa con Tailscale (gratuito): il telefono raggiunge il PC come se fosse nel Wi-Fi di casa,
senza aprire porte del router. Sul PC e sul telefono si installa Tailscale e si entra con lo stesso account;
nell'app Jellyfin del telefono si aggiunge il server con l'indirizzo Tailscale del PC.
"""
import json
import os
import shutil
import subprocess
import threading
import time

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


def accedi(stop=None):
    """Avvia l'accesso Tailscale e apre il browser; il processo CLI è interrompibile."""
    import re
    import webbrowser
    exe = eseguibile()
    if not exe or (stop is not None and stop.is_set()):
        return False
    p = subprocess.Popen([exe, "login"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    trovato = {"url": None}

    def leggi():
        try:
            for riga in p.stdout:
                m = re.search(r"https://login\\.tailscale\\.com/\\S+", riga)
                if m:
                    trovato["url"] = m.group(0)
                    return
        except (OSError, ValueError):
            return

    lettore = threading.Thread(target=leggi, name="tailscale-login-output", daemon=True)
    lettore.start()
    limite = time.monotonic() + 20
    try:
        while not trovato["url"] and time.monotonic() < limite and p.poll() is None:
            if stop is not None and stop.wait(0.2):
                return False
            time.sleep(0.2) if stop is None else None
        if stop is not None and stop.is_set():
            return False
        if trovato["url"]:
            webbrowser.open(trovato["url"])
            return True
        gui = os.path.join(os.path.dirname(exe), "tailscale-ipn.exe")
        if os.path.exists(gui) and (stop is None or not stop.is_set()):
            subprocess.Popen([gui], creationflags=NO_WINDOW)
        return False
    finally:
        if p.poll() is None:
            try:
                p.terminate()
                p.wait(timeout=2)
            except Exception:
                try:
                    p.kill()
                    p.wait(timeout=2)
                except Exception:
                    pass
        if p.stdout:
            try:
                p.stdout.close()
            except OSError:
                pass
        lettore.join(timeout=1)


def indirizzo_jellyfin(porta=8096):
    s = stato()
    return f"http://{s['ip']}:{porta}" if s.get("ip") else None
