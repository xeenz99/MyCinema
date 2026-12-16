"""Gestione del tema CSS MyCinema nel branding di Jellyfin."""
from __future__ import annotations

import logging
import os
import re
import sys

from core import impostazioni, streaming

INIZIO = "/* MyCinema tema inizio */"
FINE = "/* MyCinema tema fine */"
VERSIONE_RE = re.compile(r"/\*\s*MyCinema tema v([^*]+?)\s*\*/", re.I)
BLOCCO_RE = re.compile(re.escape(INIZIO) + r".*?" + re.escape(FINE), re.S)


def _css_tema():
    radice = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    percorso = os.path.join(radice, "ui_web", "tema_jellyfin.css")
    with open(percorso, encoding="utf-8") as f:
        return f.read().strip()


def _token():
    token = streaming.token_attivo()
    if not token:
        raise RuntimeError("Accedi a Jellyfin dal profilo attivo di MyCinema prima di applicare il tema.")
    return token


def _branding():
    if not streaming.in_esecuzione():
        raise RuntimeError("Jellyfin non è avviato. Avvialo e riprova.")
    token = _token()
    try:
        dati = streaming._richiesta("GET", "/System/Configuration/branding", token=token, timeout=8)
    except Exception as exc:
        testo = str(exc)
        if "401" in testo or "403" in testo:
            raise RuntimeError("Jellyfin ha rifiutato l'accesso (401/403). Accedi con un account amministratore.") from exc
        raise RuntimeError("Non riesco a leggere il branding di Jellyfin: " + testo) from exc
    if not isinstance(dati, dict):
        raise RuntimeError("Jellyfin ha restituito una configurazione del branding non valida.")
    return dati, token


def _scrivi(branding, token):
    try:
        streaming._richiesta("POST", "/System/Configuration/branding", branding, token=token, timeout=8)
    except Exception as exc:
        testo = str(exc)
        if "401" in testo or "403" in testo:
            raise RuntimeError("Jellyfin ha rifiutato la modifica (401/403). Serve un account amministratore.") from exc
        raise RuntimeError("Non riesco a salvare il branding di Jellyfin: " + testo) from exc


def stato():
    try:
        branding, _ = _branding()
        css = str(branding.get("CustomCss") or "")
        m = VERSIONE_RE.search(css)
        return {"attivo": bool(BLOCCO_RE.search(css)), "versione": m.group(1).strip() if m else VERSIONE_RE.search(_css_tema()).group(1).strip(),
                "errore": ""}
    except Exception as exc:
        return {"attivo": False, "versione": VERSIONE_RE.search(_css_tema()).group(1).strip(),
                "errore": str(exc)}


def applica():
    try:
        branding, token = _branding()
        css_attuale = str(branding.get("CustomCss") or "")
        tema = _css_tema()
        blocco = INIZIO + "\n" + tema + "\n" + FINE
        if BLOCCO_RE.search(css_attuale):
            nuovo = BLOCCO_RE.sub(lambda _: blocco, css_attuale, count=1)
        else:
            imp = impostazioni.carica()
            if "jellyfin_css_originale" not in imp:
                imp["jellyfin_css_originale"] = css_attuale
                impostazioni.salva(imp)
            nuovo = css_attuale.rstrip() + ("\n\n" if css_attuale.strip() else "") + blocco
        branding["CustomCss"] = nuovo
        _scrivi(branding, token)
        return {"attivo": True, "versione": VERSIONE_RE.search(tema).group(1).strip(), "errore": ""}
    except Exception as exc:
        logging.warning("tema Jellyfin: applicazione non riuscita: %s", exc)
        return {"attivo": False, "versione": VERSIONE_RE.search(_css_tema()).group(1).strip(), "errore": str(exc)}


def togli():
    try:
        branding, token = _branding()
        css_attuale = str(branding.get("CustomCss") or "")
        nuovo = BLOCCO_RE.sub("", css_attuale, count=1).rstrip()
        branding["CustomCss"] = nuovo
        _scrivi(branding, token)
        return {"attivo": False, "versione": VERSIONE_RE.search(_css_tema()).group(1).strip(), "errore": ""}
    except Exception as exc:
        logging.warning("tema Jellyfin: rimozione non riuscita: %s", exc)
        return {"attivo": True, "versione": VERSIONE_RE.search(_css_tema()).group(1).strip(), "errore": str(exc)}
