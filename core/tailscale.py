"""Integrazione locale e privata con Tailscale Serve (mai Funnel)."""
import ipaddress
import json
import os
import shutil
import subprocess


URL_ORIGINE = "http://127.0.0.1:47672"
COMANDO_AMMINISTRATORE = 'tailscale serve --bg http://127.0.0.1:47672'


def eseguibile():
    trovato = shutil.which("tailscale.exe") or shutil.which("tailscale")
    if trovato:
        return trovato
    candidato = r"C:\Program Files\Tailscale\tailscale.exe"
    return candidato if os.path.isfile(candidato) else None


def esegui(*argomenti, timeout=15):
    exe = eseguibile()
    if not exe:
        return None, "Tailscale non trovato. Installa Tailscale e riprova."
    try:
        p = subprocess.run([exe, *argomenti], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        return None, "Tailscale non ha risposto in tempo."
    except OSError as exc:
        return None, f"Non riesco ad avviare Tailscale: {exc}"
    if p.returncode:
        testo = (p.stderr or p.stdout or "").strip()
        if any(x in testo.lower() for x in ("permission denied", "access is denied", "requires elevated", "not permitted", "must be run as", "administrator", "admin privileges")):
            return None, ("Servono i privilegi di amministratore. Non apro richieste UAC automaticamente. "
                          f"Esegui da Terminale come amministratore: {COMANDO_AMMINISTRATORE}")
        return None, testo or f"Tailscale ha restituito il codice {p.returncode}."
    return p.stdout.strip(), None


def stato():
    testo, errore = esegui("status", "--json")
    if errore:
        return {"attivo": False, "nome_https": "", "errore": errore}
    try:
        dati = json.loads(testo or "{}")
        nome = str(((dati.get("Self") or {}).get("DNSName")) or "").rstrip(".")
    except (ValueError, TypeError, AttributeError):
        return {"attivo": False, "nome_https": "", "errore": "Risposta di Tailscale non valida."}
    return {"attivo": bool(nome), "nome_https": f"https://{nome}" if nome else "",
            "errore": "" if nome else "MagicDNS/HTTPS non risulta disponibile. Attiva HTTPS Certificates nel pannello Tailscale.",
            "link_dns": "https://login.tailscale.com/admin/dns"}


def imposta(attivo):
    if attivo:
        _, errore = esegui("serve", "--bg", URL_ORIGINE)
    else:
        # Rimuove esclusivamente l'handler HTTPS Serve sulla porta standard; non usa mai Funnel.
        _, errore = esegui("serve", "--https=443", "off")
    if errore:
        if any(x in errore.lower() for x in ("https", "certificate", "certificates", "dns")):
            errore += " Se HTTPS Certificates non è attivo, abilitalo qui: https://login.tailscale.com/admin/dns"
        return {"ok": False, "errore": errore}
    risultato = stato()
    if attivo and not risultato.get("nome_https"):
        # Evita di lasciare una configurazione Serve attiva ma senza un indirizzo HTTPS utilizzabile.
        esegui("serve", "--https=443", "off")
        return {"ok": False, "errore": risultato.get("errore") or
                "Nome HTTPS Tailscale non disponibile. Controlla HTTPS Certificates: https://login.tailscale.com/admin/dns"}
    return {"ok": True, **risultato}


def ip_proxy_valido(valore):
    """Normalizza il primo indirizzo X-Forwarded-For, rifiutando valori non IP."""
    primo = str(valore or "").split(",", 1)[0].strip()
    try:
        return str(ipaddress.ip_address(primo))
    except ValueError:
        return ""
