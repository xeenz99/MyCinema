"""Prove che le correzioni manuali dei nomi non vengano troncate da un salvataggio interrotto."""

import json
import os
import tempfile

from core import catalogo


def main():
    with tempfile.TemporaryDirectory() as cartella:
        percorso = os.path.join(cartella, "correzioni_nomi.json")
        with open(percorso, "w", encoding="utf-8") as f:
            json.dump({"serie": {"dark": "Dark"}, "escludi": ["file1"], "conferma": []}, f)
        originale = open(percorso, "rb").read()

        catalogo._file_correzioni = lambda: percorso
        catalogo.salva_correzioni({
            "serie": {"dark": "Dark", "office": "The Office"},
            "escludi": {"file1", "file2"},
            "conferma": {"file3"},
        })
        with open(percorso, encoding="utf-8") as f:
            salvate = json.load(f)
        assert salvate == {
            "serie": {"dark": "Dark", "office": "The Office"},
            "escludi": ["file1", "file2"],
            "conferma": ["file3"],
        }
        assert not os.path.exists(percorso + ".tmp")

        # Un valore non serializzabile deve fallire prima di toccare il file valido.
        aggiornato = open(percorso, "rb").read()
        try:
            catalogo.salva_correzioni({
                "serie": {"errore": object()},
                "escludi": set(),
                "conferma": set(),
            })
        except TypeError:
            pass
        else:
            raise AssertionError("Il valore non serializzabile doveva essere rifiutato")
        assert open(percorso, "rb").read() == aggiornato
        assert not os.path.exists(percorso + ".tmp")

    print("OK correzioni salvate in modo atomico")
    print("OK un errore non altera il file precedente")


if __name__ == "__main__":
    main()
