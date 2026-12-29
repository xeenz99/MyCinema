"""I file della libreria sul disco, e la cartella scelta nelle versioni che copiavano i video sul telefono."""
import json
import os

from . import percorsi_profili

IGNORA = {"desktop.ini", "thumbs.db", ".ds_store", ".devicedesk_rinomina.json", ".devicedesk_rinomina.json.rovinato"}
# estensioni con cui i programmi di download e MyCinema segnano un file ancora incompleto: non è pronto
IN_ARRIVO = (".part", ".dd_parziale", ".!qb", ".crdownload", ".tmp", ".partial", ".download")


def elenco_locale(cartella, osservazione=None):
    """{percorso_relativo_con_/: (dimensione, percorso_completo)}"""
    out = {}
    if osservazione is not None:
        from core import catalogo, file_mancanti
        file_mancanti.inizia(cartella, osservazione)

    def errore(_exc):
        if osservazione is not None:
            osservazione["completa"] = False

    for radice, dirs, nomi in os.walk(cartella, onerror=errore):
        dirs[:] = [d for d in dirs if not d.casefold().startswith((".mycinema-quarantena-", ".mycinema-audio-"))]
        if any(p.casefold().startswith(".mycinema-quarantena-") for p in os.path.abspath(radice).replace("\\", "/").split("/")):
            dirs[:] = []
            continue
        if osservazione is not None:
            file_mancanti.directory(osservazione, radice)
        for n in nomi:
            if n.lower() in IGNORA or n.lower().endswith(IN_ARRIVO):   # file ancora in scaricamento o in copia
                continue
            p = os.path.join(radice, n)
            rel = os.path.relpath(p, cartella).replace(os.sep, "/")
            try:
                s = os.stat(p)
                out[rel] = (s.st_size, p)
                if osservazione is not None and os.path.splitext(n)[1].lower() in catalogo.VIDEO:
                    f = file_mancanti.firma(s)
                    if f:
                        k = file_mancanti.chiave(p)
                        osservazione["video"][k] = f
                        osservazione["nomi"][k] = n
                    else:
                        osservazione["completa"] = False
            except OSError:
                errore(None)
    if osservazione is not None:
        file_mancanti.fine(osservazione)
    return out


def carica_impostazioni():
    """Solo per chi aveva scelto la cartella dei film in «Cinema in tasca» e mai nelle Impostazioni."""
    try:
        with open(percorsi_profili.percorso_personale("sincronizza.json"), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}
