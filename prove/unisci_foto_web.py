"""Ricomponi le prove web parallele senza perdere risultati o nascondere controlli mancanti."""
import json
import sys
from pathlib import Path


def errori_controlli_genere(dati):
    """I filtri e i chip sono presenti nella libreria finta e devono essere misurati."""
    errori = []
    for selettore in (".filtri button", ".chip-generi button"):
        misure = dati.get("misurePixel", {}).get(selettore, [])
        if not misure:
            errori.append(f"controlli genere assenti o non misurabili ({selettore})")
        else:
            piccoli = [x for x in misure if x["altezza"] < 40]
            if piccoli:
                errori.append(f"controlli genere sotto 40px ({selettore}): {piccoli[:5]}")
    return errori


def unisci(cartella, completa):
    cartella = Path(cartella)
    def leggi(parte):
        return json.loads((cartella / f"risposte-{parte}.json").read_text(encoding="utf-8"))

    foto = leggi("schermate")
    controlli_js = foto["errori_js"]
    if len(controlli_js) != 41 or any(controlli_js.values()):
        falliti = sorted(nome for nome, errori in controlli_js.items() if errori)
        raise ValueError(
            f"Schermate o controlli JavaScript mancanti/non superati: "
            f"{len(controlli_js)}/41 controlli; pagine fallite: "
            + (", ".join(falliti) or "nessuna tra quelle presenti")
        )
    if len(foto["player_screenshot"]) != 2:
        raise ValueError("Schermate player mancanti")
    for chiave in ("prova_js_generi", "tema_jellyfin_impostazioni", "impostazioni_chiavi_nel_blocco"):
        if chiave not in foto:
            raise ValueError(f"Controllo mancante: {chiave}")
    if not all(foto["finestra_vera"].get(k) for k in
               ("aperta", "barra_integrata", "si_trascina", "si_ingrandisce", "si_chiude")):
        raise ValueError("Controllo finestra desktop non superato")
    for nome in foto["errori_js"]:
        if not (cartella / (nome + ".png")).is_file():
            raise ValueError(f"Schermata mancante: {nome}")
    for voce in foto["player_screenshot"].values():
        if not (cartella / voce["file"]).is_file():
            raise ValueError("Schermata player mancante")

    mobile = leggi("390")
    for chiave in ("responsive_player_390", "responsive_mutazione_raccolta"):
        foto[chiave] = mobile[chiave]
    if foto["responsive_mutazione_raccolta"] != "rilevata":
        raise ValueError("Mutazione Raccolta non rilevata")
    misure = {}
    for larghezza, dati in [(390, mobile)] + ([(412, leggi("412"))] if completa else []):
        gruppo = dati["responsive_mobile"]
        attese = {f"{nome}@{larghezza}" for nome in foto["errori_js"] if nome[:2].isdigit()}
        if len(attese) != 29 or set(gruppo) != attese:
            raise ValueError(f"Misure responsive incomplete a {larghezza}px")
        for chiave, valore in gruppo.items():
            if valore.get("errore") or valore["viewport"]["larghezza"] != larghezza:
                raise ValueError(f"Misura non valida: {chiave}")
            if chiave == f"29_genere_dramma@{larghezza}":
                errori = errori_controlli_genere(valore)
                if errori:
                    raise ValueError(f"{chiave}: " + "; ".join(errori))
        misure.update(gruppo)
    foto["responsive_mobile"] = misure
    (cartella / "risposte.json").write_text(json.dumps(foto, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Rapporto ricomposto: {len(misure)} misure, 41 schermate e 2 schermate player")


if __name__ == "__main__":
    unisci(sys.argv[1], sys.argv[2] == "true")
