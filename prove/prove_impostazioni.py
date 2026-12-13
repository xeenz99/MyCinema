"""Prove isolate per il salvataggio e il recupero delle impostazioni."""

import json
import os
import sys
import tempfile

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(QUI))
os.environ.setdefault("LOCALAPPDATA", tempfile.mkdtemp(prefix="mycinema_impostazioni_prova_"))

from core import impostazioni  # noqa: E402


def ambiente():
    cartella = tempfile.mkdtemp()
    percorso = os.path.join(cartella, "impostazioni.json")
    impostazioni._file = lambda: percorso
    impostazioni._cache.update({"firma": None, "dati": None})
    impostazioni._ultimo_recupero = None
    return percorso


def prova_copia_precedente_e_recupero_json_corrotto():
    percorso = ambiente()
    impostazioni.salva({"tema": "Chiaro", "chiave": "valore"})
    impostazioni.salva({"tema": "Scuro", "chiave": "nuovo"})
    with open(percorso + ".bak", encoding="utf-8") as f:
        assert json.load(f) == {"tema": "Chiaro", "chiave": "valore"}

    corrotto = b'{"tema": "rotto",'
    with open(percorso, "wb") as f:
        f.write(corrotto)
    impostazioni._cache.update({"firma": None, "dati": None})

    recuperate = impostazioni.carica()
    assert recuperate["tema"] == "Chiaro", recuperate
    assert recuperate["chiave"] == "valore", recuperate
    with open(percorso, "rb") as f:
        assert f.read() == corrotto, "il file danneggiato originale non deve essere modificato"
    stato = impostazioni.stato_recupero()
    assert stato and stato["esito"] == "backup", stato
    assert stato["copia_corrotta"] and os.path.isfile(stato["copia_corrotta"]), stato
    return stato


def prova_recupero_se_file_assente():
    percorso = ambiente()
    impostazioni.salva({"tema": "Chiaro"})
    os.remove(percorso)
    impostazioni._cache.update({"firma": None, "dati": None})
    recuperate = impostazioni.carica()
    assert recuperate["tema"] == "Chiaro", recuperate
    assert impostazioni.stato_recupero()["esito"] == "backup"
    return recuperate


def prova_json_corrotto_senza_backup_preservato():
    percorso = ambiente()
    originale = b'non-json'
    with open(percorso, "wb") as f:
        f.write(originale)
    impostazioni._cache.update({"firma": None, "dati": None})
    recuperate = impostazioni.carica()
    assert recuperate == impostazioni.PREDEFINITE, recuperate
    with open(percorso, "rb") as f:
        assert f.read() == originale
    stato = impostazioni.stato_recupero()
    assert stato and stato["esito"] == "predefinite", stato
    assert stato["copia_corrotta"] and os.path.isfile(stato["copia_corrotta"])
    return stato


def prova_errore_serializzazione_non_tocca_file():
    percorso = ambiente()
    impostazioni.salva({"tema": "Chiaro"})
    with open(percorso, "rb") as f:
        originale = f.read()
    try:
        impostazioni.salva({"non_serializzabile": object()})
    except TypeError:
        pass
    else:
        raise AssertionError("era atteso TypeError")
    with open(percorso, "rb") as f:
        assert f.read() == originale
    assert not os.path.exists(percorso + ".tmp")
    return "file originale intatto"


def main():
    prove = [
        prova_copia_precedente_e_recupero_json_corrotto,
        prova_recupero_se_file_assente,
        prova_json_corrotto_senza_backup_preservato,
        prova_errore_serializzazione_non_tocca_file,
    ]
    for fn in prove:
        dettaglio = fn()
        print(f"OK {fn.__name__}: {dettaglio}")
    print(f"\n{len(prove)} prove impostazioni superate")


if __name__ == "__main__":
    main()
