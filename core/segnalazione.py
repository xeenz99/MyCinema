"""Un solo file di testo con quello che serve per capire un problema. Lo crea chi usa MyCinema, quando vuole: niente parte da solo.

Dentro non ci sono PIN, sessioni, chiavi, indirizzi di casa, nomi utente o cartelle; i titoli dei video sì, e chi lo crea lo legge prima."""
import datetime as dt
import logging
import os
import platform
import re
from logging.handlers import RotatingFileHandler

from core import impostazioni

RIGHE = 400
BYTE = 300_000
_PULIZIE = (
    (re.compile(r"(?i)\b[a-z]:[\\/](?:[^\\/\"'<>|\r\n:*?]+[\\/])*"), "[cartella]\\\\"),
    (re.compile(r"\\\\[^\s\\\"']+\\(?:[^\\/\"'<>|\r\n:*?]+\\)*"), "[cartella]\\\\"),
    (re.compile(r"/(?:home|Users|root|data|storage|var|private|mnt|media)/(?:[^/\"'<>|\r\n:*?]+/)*"), "[cartella]/"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[posta]"),
    (re.compile(r"\b(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}\b", re.I), "[scheda di rete]"),
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "[indirizzo]"),
    (re.compile(r"\b[A-Za-z0-9_-]{24,}\b"), "[codice]"),
)
# Le sole impostazioni che servono a capire come si comporta MyCinema.
UTILI = ("lingua", "salto_s", "prossimo_dopo", "salta_sigle", "torna_indietro", "anteprime_barra", "sottotitoli_extra", "sottotitoli_forzati", "impianto", "scorta", "mentre_guardi",
         "sospendi_da_solo", "riposo_min", "notte", "notte_min", "notte_da", "notte_a", "spegni_forzato", "sonno_attivo", "auto_cancella", "cancella_finiti", "pulizia_cestino",
         "raccolta_auto", "backup_auto", "aggiorna_da_solo", "web_telefono", "cavo_telefono")


def pulisci(testo, segreti=()):
    """Toglie da un testo quello che non deve uscire di casa."""
    from core.diagnostica import _RISERVATO
    testo = _RISERVATO.sub("[dato riservato]", str(testo))
    for s in segreti:
        testo = testo.replace(s, "[dato riservato]")
    for schema, al_posto in _PULIZIE:
        testo = schema.sub(al_posto, testo)
    return testo


def _segreti(imp):
    voci = [imp.get(k) for k in ("web_pin", "ntfy_argomento", "tmdb_chiave", "os_chiave", "os_password", "os_utente")]
    voci += [os.environ.get("USERNAME"), os.path.basename(os.path.expanduser("~")), platform.node()]
    return sorted({str(v) for v in voci if v and len(str(v)) >= 4 and str(v) != "root"}, key=len, reverse=True)


def _registro():
    for h in logging.getLogger().handlers:
        if isinstance(h, RotatingFileHandler):
            righe = []
            for p in (h.baseFilename + ".1", h.baseFilename):
                try:
                    with open(p, encoding="utf-8", errors="replace") as f:
                        righe += f.read()[-BYTE:].splitlines()
                except OSError:
                    continue
            return righe[-RIGHE:]
    return []


def _parte(titolo, righe):
    return [f"== {titolo} ==", *righe, ""]


def crea(cosa="", dispositivo=None, app=None):
    """(nome del file, testo)."""
    from core import dispositivi
    from core.versione import VERSIONE
    imp, d = impostazioni.carica(), dispositivo if isinstance(dispositivo, dict) else {}
    out = _parte("CineFresh", [f"Versione: {VERSIONE}", f"Quando: {dt.datetime.now():%Y-%m-%d %H:%M}", f"PC: {platform.system()} {platform.release()} ({platform.version()})"])
    out += _parte("Che cosa succede", [str(cosa or "").strip()[:4000] or "(non scritto)"])
    if d:
        out += _parte("Da quale dispositivo", [f"{nome}: {(dispositivi.nome_app(d.get(k)) if k == 'app' else str(d.get(k)))[:200]}" for k, nome in (("app", "App"), ("versione", "Versione"), ("sistema", "Sistema"), ("modello", "Modello"), ("pagina", "Pagina")) if d.get(k)])
        registro = [str(r)[:600] for r in (d.get("registro") if isinstance(d.get("registro"), list) else [])[-200:]]
        if registro:
            out += _parte("Registro del dispositivo", registro)
    archivio = getattr(app, "archivio_media", None)
    out += _parte("Stato", [f"Serie: {len(getattr(archivio, 'analisi', None) or [])}, film: {len(getattr(archivio, 'film', None) or [])}",
                            "App collegate: " + (", ".join(sorted(dispositivi.nome_app(v["app"]) for v in dispositivi.elenco())) or "nessuna")])
    out += _parte("Impostazioni", [f"{k}: {imp[k]}" for k in UTILI if k in imp])
    out += _parte("Registro del PC", _registro())
    return f"CineFresh-segnalazione-{dt.datetime.now():%Y-%m-%d-%H%M%S}.txt", pulisci("\n".join(out), _segreti(imp))


def salva(nome, testo):
    """Nella cartella Download del PC; restituisce il percorso."""
    casa = os.path.expanduser("~")
    cartella = next((p for p in (os.path.join(casa, "Downloads"), os.path.join(casa, "Desktop")) if os.path.isdir(p)), casa)
    p = os.path.join(cartella, nome)
    with open(p, "w", encoding="utf-8") as f:
        f.write(testo)
    return p
