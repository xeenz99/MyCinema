"""Controlla completezza e segnaposto dei cataloghi it/en."""
import argparse
import collections
import json
import os
import string


def _segnaposto(valore):
    try:
        return collections.Counter(
            campo for _, campo, _, _ in string.Formatter().parse(valore) if campo is not None
        )
    except ValueError as exc:
        raise ValueError("segnaposto malformato: " + str(exc)) from exc


def controlla(cartella=None):
    cartella = cartella or os.path.join(os.path.dirname(os.path.dirname(__file__)), "ui_web", "traduzioni")
    cataloghi = {}
    errori = []
    for codice in ("it", "en"):
        percorso = os.path.join(cartella, codice + ".json")
        try:
            with open(percorso, encoding="utf-8") as f:
                dati = json.load(f)
            if not isinstance(dati, dict):
                raise ValueError("la radice JSON deve essere un oggetto")
            cataloghi[codice] = dati
        except (OSError, UnicodeError, ValueError) as exc:
            errori.append(f"{codice}.json: JSON non valido o non leggibile: {exc}")
    if len(cataloghi) != 2:
        return errori
    it, en = cataloghi["it"], cataloghi["en"]
    for chiave in sorted(set(it) - set(en)):
        errori.append(f"chiave presente solo in it.json: {chiave}")
    for chiave in sorted(set(en) - set(it)):
        errori.append(f"chiave presente solo in en.json: {chiave}")
    for chiave in sorted(set(it) & set(en)):
        if not isinstance(it[chiave], str) or not isinstance(en[chiave], str):
            errori.append(f"valore non testuale: {chiave}")
            continue
        try:
            segnaposto_it = _segnaposto(it[chiave])
            segnaposto_en = _segnaposto(en[chiave])
        except ValueError as exc:
            errori.append(f"{chiave}: {exc}")
            continue
        if segnaposto_it != segnaposto_en:
            errori.append(f"segnaposto diversi per {chiave}: it={dict(segnaposto_it)} en={dict(segnaposto_en)}")
    return errori


def main():
    parser = argparse.ArgumentParser(description="Controlla i cataloghi di traduzione MyCinema.")
    parser.add_argument("--cartella", help="cartella contenente it.json ed en.json")
    args = parser.parse_args()
    errori = controlla(args.cartella)
    if errori:
        for errore in errori:
            print("ERRORE:", errore)
        return 1
    print("Traduzioni OK: chiavi e segnaposto coerenti.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
