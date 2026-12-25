"""I file della libreria sul disco, e la cartella scelta nelle versioni che copiavano i video sul telefono."""
import json
import os

from . import percorsi_profili

IGNORA = {"desktop.ini", "thumbs.db", ".ds_store", ".devicedesk_rinomina.json"}
# estensioni con cui i programmi di download e MyCinema segnano un file ancora incompleto: non è pronto
IN_ARRIVO = (".part", ".dd_parziale", ".!qb", ".crdownload", ".tmp", ".partial", ".download")


def elenco_locale(cartella):
    """{percorso_relativo_con_/: (dimensione, percorso_completo)}"""
    out = {}
    for radice, dirs, nomi in os.walk(cartella):
        dirs[:] = [d for d in dirs if not d.casefold().startswith((".mycinema-quarantena-", ".mycinema-audio-"))]
        if any(p.casefold().startswith(".mycinema-quarantena-") for p in os.path.abspath(radice).replace("\\", "/").split("/")):
            dirs[:] = []
            continue
        for n in nomi:
            if n.lower() in IGNORA or n.lower().endswith(IN_ARRIVO):   # file ancora in scaricamento o in copia
                continue
            p = os.path.join(radice, n)
            rel = os.path.relpath(p, cartella).replace(os.sep, "/")
            try:
                out[rel] = (os.path.getsize(p), p)
            except OSError:
                pass
    return out


def carica_impostazioni():
    """Solo per chi aveva scelto la cartella dei film in «Cinema in tasca» e mai nelle Impostazioni."""
    try:
        with open(percorsi_profili.percorso_personale("sincronizza.json"), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}
