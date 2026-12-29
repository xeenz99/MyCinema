"""Prove che le correzioni manuali dei nomi non vengano troncate da un salvataggio interrotto."""

import json
import os
import sys
import tempfile

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(QUI))

from core import catalogo  # noqa: E402


def main():
    with tempfile.TemporaryDirectory() as cartella:
        percorso = os.path.join(cartella, "correzioni_nomi.json")
        with open(percorso, "w", encoding="utf-8") as f:
            json.dump({"serie": {"dark": "Dark"}, "escludi": ["file1"], "conferma": []}, f)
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


    # Il registro di annullamento viene scritto prima degli spostamenti.
    with tempfile.TemporaryDirectory() as cartella_pc:
        origine = os.path.join(cartella_pc, "film.mkv")
        destinazione = os.path.join(cartella_pc, "Film", "Film (2020).mkv")
        with open(origine, "wb") as f:
            f.write(b"video")
        scrivi_originale = catalogo._scrivi_json_atomico
        def errore_scrittura(percorso, dati):
            raise OSError("disco non disponibile")
        catalogo._scrivi_json_atomico = errore_scrittura
        try:
            try:
                catalogo.riordina_pc(cartella_pc, {"film.mkv": "Film/Film (2020).mkv"})
            except OSError:
                pass
            else:
                raise AssertionError("Il riordino doveva fermarsi se il registro non è salvabile")
            assert os.path.exists(origine) and not os.path.exists(destinazione)
        finally:
            catalogo._scrivi_json_atomico = scrivi_originale

        assert catalogo.riordina_pc(cartella_pc, {"film.mkv": "Film/Film (2020).mkv"}) == 1
        assert os.path.exists(destinazione) and not os.path.exists(origine)
        assert catalogo.annulla_riordino(cartella_pc) == 1
        assert os.path.exists(origine) and not os.path.exists(destinazione)

        # An unreadable register is kept aside, one that is only busy stops the operation.
        registro = os.path.join(cartella_pc, ".devicedesk_rinomina.json")
        with open(registro, "w") as f:
            f.write('[["a.mkv", "b')
        assert catalogo.riordina_pc(cartella_pc, {"film.mkv": "Film/Film (2020).mkv"}) == 1
        assert open(registro + ".rovinato").read() == '[["a.mkv", "b'
        assert catalogo.annulla_riordino(cartella_pc) == 1 and os.path.exists(origine)
        os.mkdir(registro)   # any read error that is not «missing»
        try:
            catalogo.riordina_pc(cartella_pc, {"film.mkv": "Film/Film (2020).mkv"})
        except OSError:
            pass
        else:
            raise AssertionError("Il riordino doveva fermarsi con il registro occupato")
        assert os.path.exists(origine)

    print("OK correzioni salvate in modo atomico")
    print("OK un errore non altera il file precedente")
    print("OK registro di annullamento scritto prima dello spostamento")


if __name__ == "__main__":
    main()
