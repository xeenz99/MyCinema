"""Ricomponi le prove web parallele senza perdere risultati o nascondere controlli mancanti."""
import json
import sys
from pathlib import Path


def unisci(cartella, completa):
    cartella = Path(cartella)
    def leggi(parte):
        return json.loads((cartella / f"risposte-{parte}.json").read_text(encoding="utf-8"))

    foto = leggi("schermate")
    if len(foto["errori_js"]) != 41 or any(foto["errori_js"].values()):
        raise ValueError("Schermate o controlli JavaScript mancanti/non superati")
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
        misure.update(gruppo)
    foto["responsive_mobile"] = misure
    (cartella / "risposte.json").write_text(json.dumps(foto, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Rapporto ricomposto: {len(misure)} misure, 41 schermate e 2 schermate player")


if __name__ == "__main__":
    unisci(sys.argv[1], sys.argv[2] == "true")
