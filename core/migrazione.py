"""Primo avvio di MyCinema: porta qui quello che c'era nella parte «Cinema» di DeviceDesk.

Copia (non sposta) dalla cartella dati di DeviceDesk: impostazioni (chiave TMDB, cartella dei film, Jellyfin,
raccolta…), visti, lista «da recuperare», correzioni dei nomi, cache e strumenti già scaricati (ADB).
Lo fa una volta sola e non sovrascrive niente che MyCinema abbia già.
"""

import json
import logging
import os
import shutil
import tempfile

from core import impostazioni

FILE = ["correzioni_nomi.json", "da_vedere.json", "media_cache.json", "pulizia_visti.json", "raccolta.json",
        "serie_online.json", "sincronizza.json", "tmdb_cache.json", "uscite_avvisate.json", "visti.json"]
CARTELLE = ["locandine", "platform-tools"]
# impostazioni che riguardano solo DeviceDesk: non le porto
SOLO_DEVICEDESK = {"modo", "cartella_foto", "avvisa_disco_pct", "laboratorio", "ultima_pagina"}


def _base():
    return os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")


def _leggi_impostazioni(percorso):
    """Solo un file assente equivale a impostazioni vuote."""
    try:
        with open(percorso, encoding="utf-8") as f:
            dati = json.load(f)
    except FileNotFoundError:
        return {}
    if not isinstance(dati, dict):
        raise ValueError("Formato delle impostazioni non valido")
    return dati


def da_devicedesk():
    """Copia solo elementi completi. Un errore lascia la migrazione ripetibile."""
    base = _base()
    vecchia = os.path.join(base, "DeviceDesk")
    nuova = os.path.join(base, "MyCinema")
    segno = os.path.join(nuova, "migrato_da_devicedesk.json")
    fatti = []
    if os.path.exists(segno) or not os.path.isdir(vecchia):
        return fatti
    try:
        presenti = set(os.listdir(vecchia))
        vecchie = _leggi_impostazioni(os.path.join(vecchia, "impostazioni.json"))
        percorso = os.path.join(nuova, "impostazioni.json")
        attuali = _leggi_impostazioni(percorso)
        unite = {k: v for k, v in vecchie.items() if k not in SOLO_DEVICEDESK}
        unite.update(attuali)

        os.makedirs(nuova, exist_ok=True)
        sincronizzazioni = sorted(n for n in presenti if n.startswith("sync_") and n.endswith(".json"))
        # Sullo stesso disco il cambio di nome rende visibile il file o l'intera
        # cartella solo dopo l'ultima copia. Al riavvio si saltano i dati già presenti.
        with tempfile.TemporaryDirectory(dir=nuova, prefix=".migrazione-") as lavoro:
            for nome in FILE + sincronizzazioni + CARTELLE:
                destinazione = os.path.join(nuova, nome)
                if nome not in presenti or os.path.lexists(destinazione):
                    continue
                origine = os.path.join(vecchia, nome)
                temporaneo = os.path.join(lavoro, nome)
                if nome in CARTELLE:
                    shutil.copytree(origine, temporaneo)
                else:
                    shutil.copy2(origine, temporaneo)
                os.rename(temporaneo, destinazione)
                fatti.append(nome + "/" if nome in CARTELLE else nome)

        if unite != attuali:
            impostazioni._scrivi_atomico(percorso, json.dumps(unite, indent=2, ensure_ascii=False))
            fatti.append("impostazioni.json")
        impostazioni._scrivi_atomico(segno, json.dumps({"copiati": fatti}, ensure_ascii=False, indent=1))
    except Exception as errore:
        logging.warning("Migrazione da DeviceDesk incompleta (%s). Nuovo tentativo al prossimo avvio.",
                        type(errore).__name__)
    return fatti
