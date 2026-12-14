"""Percorsi dei dati personali separati per profilo Jellyfin.

Il profilo principale mantiene la compatibilità con i file legacy finché la
migrazione verificata non crea la copia nella propria cartella. I file personali
ammessi sono cronologia, lista Da vedere e stato della pulizia.
"""
import os

from core import android, profili


def percorso_personale(nome_file):
    if nome_file not in {"visti.json", "da_vedere.json", "pulizia_visti.json"}:
        raise ValueError("File personale non ammesso.")
    radice = android.cartella_dati()
    profilo = profili.attivo()
    profilo_id = profilo["id"]
    cartella = os.path.join(radice, "profili", profilo_id)
    destinazione = os.path.join(cartella, nome_file)

    # Compatibilità temporanea: soltanto il profilo legacy principale può
    # leggere i vecchi file condivisi. Gli altri profili partono isolati.
    profilo = profili.attivo()
    if profilo_id == "principale" and not profilo.get("dati_migrati", False):
        legacy = os.path.join(radice, nome_file)
        if os.path.exists(legacy):
            return legacy
    return destinazione
