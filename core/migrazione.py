"""Primo avvio di MyCinema: porta qui quello che c'era nella parte «Cinema» di DeviceDesk.

Copia (non sposta) dalla cartella dati di DeviceDesk: impostazioni (chiave TMDB, cartella dei film, Jellyfin,
raccolta…), visti, lista «da recuperare», correzioni dei nomi, cache e strumenti già scaricati (ADB).
Lo fa una volta sola e non sovrascrive niente che MyCinema abbia già.
"""

import glob
import json
import logging
import os
import shutil

FILE = ["correzioni_nomi.json", "da_vedere.json", "media_cache.json", "pulizia_visti.json", "raccolta.json",
        "serie_online.json", "sincronizza.json", "tmdb_cache.json", "uscite_avvisate.json", "visti.json"]
CARTELLE = ["locandine", "platform-tools"]
# impostazioni che riguardano solo DeviceDesk: non le porto
SOLO_DEVICEDESK = {"modo", "cartella_foto", "avvisa_disco_pct", "laboratorio", "ultima_pagina"}


def _base():
    return os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")


def da_devicedesk():
    """Restituisce l'elenco di quello che ha copiato (vuoto se non c'era niente o l'aveva già fatto)."""
    vecchia = os.path.join(_base(), "DeviceDesk")
    nuova = os.path.join(_base(), "MyCinema")
    segno = os.path.join(nuova, "migrato_da_devicedesk.json")
    if os.path.exists(segno) or not os.path.isdir(vecchia):
        return []
    os.makedirs(nuova, exist_ok=True)
    fatti = []
    completa = False
    try:
        # Ogni file/cartella si copia prima con un nome provvisorio e poi si rinomina: se la copia si interrompe
        # a metà non resta un file incompleto che al prossimo avvio verrebbe scambiato per già copiato.
        for nome in FILE + [os.path.basename(p) for p in glob.glob(os.path.join(vecchia, "sync_*.json"))]:
            da, a = os.path.join(vecchia, nome), os.path.join(nuova, nome)
            if os.path.isfile(da) and not os.path.exists(a):
                provvisorio = a + ".migrazione"
                shutil.copy2(da, provvisorio)
                os.replace(provvisorio, a)
                fatti.append(nome)
        for nome in CARTELLE:
            da, a = os.path.join(vecchia, nome), os.path.join(nuova, nome)
            if os.path.isdir(da) and not os.path.exists(a):
                provvisorio = a + ".migrazione"
                shutil.rmtree(provvisorio, ignore_errors=True)
                shutil.copytree(da, provvisorio)
                os.replace(provvisorio, a)
                fatti.append(nome + "/")
        # impostazioni: unisco (quelle di MyCinema, se ci sono, hanno la precedenza)
        try:
            with open(os.path.join(vecchia, "impostazioni.json"), encoding="utf-8") as f:
                vecchie = json.load(f)
        except (OSError, ValueError):
            vecchie = {}
        p = os.path.join(nuova, "impostazioni.json")
        try:
            with open(p, encoding="utf-8") as f:
                attuali = json.load(f)
        except (OSError, ValueError):
            attuali = {}
        unite = {k: v for k, v in vecchie.items() if k not in SOLO_DEVICEDESK}
        unite.update(attuali)
        if unite != attuali:
            with open(p, "w", encoding="utf-8") as f:
                json.dump(unite, f, indent=2, ensure_ascii=False)
            fatti.append("impostazioni.json")
        completa = True
    except Exception:
        logging.exception("migrazione da DeviceDesk")
    if not completa:
        # niente segno: al prossimo avvio riprende da dove si è fermata (i file già copiati vengono saltati)
        return fatti
    with open(segno, "w", encoding="utf-8") as f:
        json.dump({"copiati": fatti}, f, ensure_ascii=False, indent=1)
    return fatti
