"""Ricomponi le prove web parallele senza perdere risultati o nascondere controlli mancanti."""
import json
import sys
from pathlib import Path


# Inventario indipendente dai rapporti ricevuti: i conteggi da soli non rilevano sostituzioni.
PAGINE_RESPONSIVE = (
    "01_home",
    "02_home_scorri",
    "03_serie",
    "04_film",
    "05_elenco_serie",
    "06_elenco_film",
    "07_anime",
    "08_cerca",
    "09_da_recuperare",
    "10_uscite",
    "11_consigliati",
    "12_statistiche",
    "13_raccolta",
    "14_controllo",
    "15_tv_ora",
    "16_tv_configurazione",
    "17_tv_comodita",
    "18_tv_fuori_casa",
    "19_telefono",
    "20_anteprima",
    "21_attivita",
    "22_impostazioni_generale",
    "23_impostazioni_visione",
    "23b_impostazioni_riposo",
    "24_impostazioni_pulizia",
    "25_impostazioni_notifiche",
    "26_impostazioni_telefono",
    "27_impostazioni_profili",
    "28_impostazioni_backup",
    "28b_impostazioni_avanzate",
    "29_genere_dramma",
)

SCHERMATE_EXTRA = (
    "mobile_impostazioni_generale",
    "mobile_impostazioni_visione",
    "mobile_impostazioni_riposo",
    "mobile_impostazioni_pulizia",
    "mobile_impostazioni_notifiche",
    "mobile_impostazioni_telefono",
    "mobile_impostazioni_profili",
    "mobile_impostazioni_backup",
    "mobile_impostazioni_avanzate",
    "mobile_home",
    "mobile_serie",
    "mobile_film",
    "mobile_streaming",
    "mobile_genere_dramma",
)

SCHERMATE_PLAYER = (
    "player_390",
    "player_desktop",
)


# Explicit capture ownership; shared changes must use the full suite.
GRUPPI_SCHERMATE = {
    "home": ("01_home", "02_home_scorri", "mobile_home"),
    "catalogo": ("05_elenco_serie", "06_elenco_film", "07_anime", "29_genere_dramma", "mobile_genere_dramma"),
    "schede": ("03_serie", "04_film", "mobile_serie", "mobile_film"),
    "strumenti": ("09_da_recuperare", "11_consigliati", "12_statistiche", "13_raccolta", "14_controllo", "19_telefono", "20_anteprima", "21_attivita"),
    "impostazioni": tuple(n for n in PAGINE_RESPONSIVE + SCHERMATE_EXTRA if "impostazioni_" in n),
    "calendario_ricerca": ("08_cerca", "10_uscite"),
    "tv": ("15_tv_ora", "16_tv_configurazione", "17_tv_comodita", "18_tv_fuori_casa", "mobile_streaming"),
}


# Mandatory parallel CI parts. Together they must own every group exactly once.
PARTI_SCHERMATE = {
    "impostazioni": ("impostazioni",),
    "pagine-player": ("home", "catalogo", "schede", "player"),
    "strumenti-tv-finestra": ("strumenti", "calendario_ricerca", "tv", "native"),
}
# Checks outside the page inventory: a lost one must stop the merge.
CONTROLLI_PARTI = {
    "impostazioni": ("tema_jellyfin_impostazioni", "impostazioni_chiavi_nel_blocco", "impostazioni_dom"),
    "pagine-player": ("prova_js_generi", "schede_desktop", "player_screenshot"),
    "strumenti-tv-finestra": ("finestra_vera",),
}


GRUPPI_RESPONSIVE = {
    gruppo: tuple(n for n in nomi if n in PAGINE_RESPONSIVE)
    + (("30_serie_lunga",) if gruppo == "schede" else ())
    for gruppo, nomi in GRUPPI_SCHERMATE.items()
}


def verifica_gruppo_responsive(report, gruppo):
    attese = {f"{nome}@{width}" for nome in GRUPPI_RESPONSIVE[gruppo]
              for width in (390, 412)}
    misure = report.get("responsive_mobile", {})
    if set(misure) != attese:
        raise ValueError(f"Responsive inventory differs: {gruppo}")
    for key, data in misure.items():
        if (data.get("errore") or data["viewport"]["larghezza"] != int(key.rsplit("@", 1)[1])
                or any(data[k] for k in ("overflowOrizzontale", "elementiFuori",
                                         "controlliPiccoli", "testiPiccoli"))):
            raise ValueError(f"Invalid responsive measure: {key}")


def verifica_gruppo_schermate(foto, *gruppi):
    attese = {n for gruppo in gruppi for n in GRUPPI_SCHERMATE[gruppo]}
    presenti = foto.get("errori_js", {})
    if set(presenti) != attese or any(not isinstance(v, list) or v for v in presenti.values()):
        raise ValueError(f"Schermate o controlli JS non validi: {', '.join(gruppi)}")


def verifica_schermate_js(foto, includi_player=True):
    """Verifica identità e assenza di errori JS, anche per le due schermate player."""
    controlli_js = foto.get("errori_js", {})
    attese = set(PAGINE_RESPONSIVE + SCHERMATE_EXTRA)
    presenti = set(controlli_js)
    falliti = sorted(nome for nome, errori in controlli_js.items()
                     if not isinstance(errori, list) or errori)
    if len(controlli_js) != 45 or presenti != attese or falliti:
        raise ValueError(
            f"Schermate o controlli JavaScript mancanti/non superati: "
            f"{len(controlli_js)}/45 controlli; pagine fallite: "
            + (", ".join(falliti) or "nessuna tra quelle presenti")
            + "; mancanti: " + (", ".join(sorted(attese - presenti)) or "nessuna")
            + "; inattese: " + (", ".join(sorted(presenti - attese)) or "nessuna")
        )
    if includi_player:
        verifica_player_js(foto)


def verifica_player_js(foto):
    player = foto.get("player_screenshot", {})
    if len(player) != 2 or set(player) != set(SCHERMATE_PLAYER):
        raise ValueError("Identità schermate player non valide: " + ", ".join(sorted(player)))
    for nome in SCHERMATE_PLAYER:
        voce = player[nome]
        if voce.get("file") != nome + ".png":
            raise ValueError(f"File schermata player non valido: {nome}")
        errori = voce.get("errori_js")
        if not isinstance(errori, list):
            raise ValueError(f"Controllo JavaScript player mancante/non valido: {nome}")
        if errori:
            raise ValueError(f"Errori JavaScript player: {nome}")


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


def componi_schermate(leggi):
    """Rebuild the complete report from the parallel parts; refuse missing, extra or repeated checks."""
    foto = {"errori_js": {}}
    for parte, gruppi in PARTI_SCHERMATE.items():
        dati = leggi(parte)
        verifica_gruppo_schermate(dati, *(g for g in gruppi if g in GRUPPI_SCHERMATE))
        ripetute = foto["errori_js"].keys() & dati["errori_js"].keys()
        if ripetute:
            raise ValueError(f"Schermate ripetute: {sorted(ripetute)}")
        foto["errori_js"].update(dati["errori_js"])
        for chiave in CONTROLLI_PARTI[parte]:
            if not dati.get(chiave):
                raise ValueError(f"Controllo mancante: {parte}/{chiave}")
            foto[chiave] = dati[chiave]
    return foto


def unisci(cartella, completa):
    cartella = Path(cartella)
    def leggi(parte):
        return json.loads((cartella / f"risposte-{parte}.json").read_text(encoding="utf-8"))

    # "schermate" remains the opt-in single run; CI uses the parallel parts.
    foto = leggi("schermate") if (cartella / "risposte-schermate.json").is_file() else componi_schermate(leggi)
    verifica_schermate_js(foto)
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
        # La serie sintetica a 38 stagioni viene misurata soltanto nei viewport mobili.
        attese = {f"{nome}@{larghezza}" for nome in PAGINE_RESPONSIVE}
        if len(attese) != 31 or set(gruppo) != attese | {f"30_serie_lunga@{larghezza}"}:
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
    print(f"Rapporto ricomposto: {len(misure)} misure, 45 schermate e 2 schermate player")


if __name__ == "__main__":
    unisci(sys.argv[1], sys.argv[2] == "true")


def errori_controlli_impostazioni(dati):
    tabs = dati.get("misurePixel", {}).get(".impostazioni-tab", [])
    if len(tabs) != 9:
        return ["Impostazioni: nove schede visibili richieste"]
    if any(t.get("altezza", 0) < 40 or t.get("larghezza", 0) < 40 or t.get("utilizzabile") is not True for t in tabs):
        return ["Impostazioni: schede troppo piccole o non utilizzabili"]
    if any(t.get("raggiungibile") is not True or t.get("puntiHit") != [True] * 5 for t in tabs):
        return ["Impostazioni: schede coperte o non raggiungibili"]
    return []


def errori_controlli_raggiungibili(dati, nome=None):
    errori = []
    misure = dati.get('misurePixel', {})
    richiesti = {"03_serie": {".scheda-indietro": 1, ".scheda-info .azioni .b": 1}, "04_film": {".scheda-indietro": 1, ".scheda-info .azioni .b": 1}, "30_serie_lunga": {".scheda-indietro": 1, ".scheda-info .azioni .b": 1}, "11_consigliati": {".schede button": 3}}
    for selettore, minimo in richiesti.get(nome, {}).items():
        if len(misure.get(selettore, [])) < minimo:
            errori.append(f"Controllo richiesto assente: {selettore}")
        elif sum(x.get("utilizzabile") is True for x in misure[selettore]) < minimo:
            errori.append(f"Controllo richiesto non utilizzabile: {selettore}")
    cataloghi = {"05_elenco_serie": {"tutti", "in_corso", "da_iniziare", "finite", "mancano"},
                 "06_elenco_film": {"tutti", "da_vedere", "visti"},
                 "07_anime": {"tutti", "in_corso", "da_iniziare", "finite", "mancano"}}
    if nome in cataloghi:
        filtri = misure.get(".filtri button", [])
        chiavi = [x.get("chiaveFiltro") for x in filtri]
        richieste = cataloghi[nome]
        if (len(chiavi) != len(set(chiavi)) or
                set(chiavi) not in (richieste, richieste | {"sul_pc", "ex"})):
            errori.append("Inventario filtri catalogo incompleto o duplicato")
        if any(x.get("utilizzabile") is not True for x in filtri):
            errori.append("Filtro catalogo non utilizzabile")
    if nome == "29_genere_dramma":
        for selettore in (".filtri button", ".chip-generi button"):
            if not misure.get(selettore) or any(x.get("utilizzabile") is not True for x in misure[selettore]):
                errori.append(f"Filtro genere assente o non utilizzabile: {selettore}")
    for selettore in (".schede button", ".scheda-info .azioni .b", ".scheda-indietro", ".filtri button", ".chip-generi button"):
        for controllo in dati.get("misurePixel", {}).get(selettore, []):
            if controllo.get("utilizzabile") is True and (
                controllo.get("raggiungibile") is not True or controllo.get("puntiHit") != [True] * 5
            ):
                errori.append(f"Controllo coperto o non raggiungibile: {selettore}")
    return errori
