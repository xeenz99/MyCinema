"""Prove mirate per l'analisi dello spazio della libreria, senza modifiche ai file."""
import os
import sys
import tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import analisi_spazio


def prova_dimensioni_e_file_piu_grandi():
    with tempfile.TemporaryDirectory() as root:
        os.makedirs(os.path.join(root, "Film"))
        os.makedirs(os.path.join(root, "Serie TV", "Serie"))
        with open(os.path.join(root, "Film", "film.mkv"), "wb") as f:
            f.write(b"x" * 100)
        with open(os.path.join(root, "Serie TV", "Serie", "ep.mkv"), "wb") as f:
            f.write(b"x" * 250)
        with open(os.path.join(root, "extra.nfo"), "wb") as f:
            f.write(b"x" * 10)
        r = analisi_spazio.analizza(root, limite_file=2)
        assert r["file_analizzati"] == 3
        assert r["totale_byte"] == 360
        assert r["cartelle"] == [{"nome": "Serie TV", "byte": 250}, {"nome": "Film", "byte": 100},
                                 {"nome": "File nella cartella principale", "byte": 10}]
        assert [x["nome"] for x in r["file_grandi"]] == ["ep.mkv", "film.mkv"]
        assert all(not os.path.isabs(x["percorso"]) for x in r["file_grandi"])
        assert os.path.isfile(os.path.join(root, "Film", "film.mkv"))
    return "dimensioni, categorie e file più grandi"


def prova_limite_file():
    with tempfile.TemporaryDirectory() as root:
        for i in range(5):
            with open(os.path.join(root, f"{i}.mkv"), "wb") as f:
                f.write(b"x" * (i + 1))
        r = analisi_spazio.analizza(root, limite_file=2)
        assert len(r["file_grandi"]) == 2
        assert [x["nome"] for x in r["file_grandi"]] == ["4.mkv", "3.mkv"]
    return "limite file più grandi rispettato"


def prova_cartella_non_disponibile():
    r = analisi_spazio.analizza("")
    assert r["errore"] and r["file_analizzati"] == 0
    return "cartella mancante gestita"


def prova_interruzione_sicura():
    with tempfile.TemporaryDirectory() as root:
        for i in range(3):
            with open(os.path.join(root, f"{i}.mkv"), "wb") as f:
                f.write(b"x")
        r = analisi_spazio.analizza(root, ferma=lambda: True)
        assert r["interrotta"] and r["file_analizzati"] == 0
        assert len(os.listdir(root)) == 3
    return "interruzione senza modificare file"


def prova_avanzamento():
    with tempfile.TemporaryDirectory() as root:
        for i in range(251):
            with open(os.path.join(root, f"{i}.mkv"), "wb") as f:
                f.write(b"x")
        avvisi = []
        r = analisi_spazio.analizza(root, avanzamento=avvisi.append)
        assert r["file_analizzati"] == 251 and avvisi == [250]
    return "avanzamento ogni 250 file"


if __name__ == "__main__":
    for prova in (prova_dimensioni_e_file_piu_grandi, prova_limite_file, prova_cartella_non_disponibile,
                  prova_interruzione_sicura, prova_avanzamento):
        print("OK", prova())
