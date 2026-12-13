"""Prove mirate per la soglia della cancellazione automatica degli episodi."""
import os
import sys
import tempfile
QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(QUI))
from core import pulizia_visti  # noqa: E402

def prepara():
    cartella = tempfile.mkdtemp(prefix="mycinema_pulizia_")
    percorsi = {}
    for ep in (1, 2, 3):
        p = os.path.join(cartella, f"episodio_{ep}.mkv")
        with open(p, "wb") as f:
            f.write(b"x")
        percorsi[ep] = p
    pulizia_visti.stato = lambda: {"tieni": []}
    pulizia_visti.media.libreria = lambda _: ({"Serie": {1: {1: percorsi[1], 2: percorsi[2], 3: percorsi[3]}}}, [])
    pulizia_visti.visti.carica = lambda: {"film": {}}
    import core.sonno
    core.sonno.titoli_recenti = lambda: set()
    return cartella, percorsi

def prova_soglia_predefinita_un_episodio():
    cartella, percorsi = prepara()
    pulizia_visti.visti.episodi_visti = lambda dati, nome: {(1, 1), (1, 2)}
    trovati = pulizia_visti.da_cancellare_in_automatico(cartella)
    assert [v["episodio"] for v in trovati] == [1], trovati
    assert trovati[0]["fonte"] == "visto, e anche il successivo"
    assert os.path.exists(percorsi[1])
    return "eliminabile solo dopo aver visto l'episodio successivo"

def prova_soglia_personalizzata():
    cartella, _ = prepara()
    pulizia_visti.visti.episodi_visti = lambda dati, nome: {(1, 1), (1, 2), (1, 3)}
    trovati = pulizia_visti.da_cancellare_in_automatico(cartella, avanti=2)
    assert [v["episodio"] for v in trovati] == [1], trovati
    return "la soglia personalizzata a 2 è rispettata"

def prova_rispetta_file_da_tenere():
    cartella, percorsi = prepara()
    pulizia_visti.visti.episodi_visti = lambda dati, nome: {(1, 1), (1, 2)}
    pulizia_visti.stato = lambda: {"tieni": [percorsi[1]]}
    trovati = pulizia_visti.da_cancellare_in_automatico(cartella)
    assert not trovati, trovati
    return "non propone i file contrassegnati da tenere"

def prova_rispetta_episodio_andato_avanti_durante_il_sonno():
    cartella, _ = prepara()
    pulizia_visti.visti.episodi_visti = lambda dati, nome: {(1, 1), (1, 2)}
    import core.sonno
    core.sonno.titoli_recenti = lambda: {"Serie S01E01"}
    trovati = pulizia_visti.da_cancellare_in_automatico(cartella)
    assert not trovati, trovati
    return "non propone episodi andati avanti mentre l'utente dormiva"

if __name__ == "__main__":
    prova_soglia_predefinita_un_episodio()
    prova_soglia_personalizzata()
    prova_rispetta_file_da_tenere()
    prova_rispetta_episodio_andato_avanti_durante_il_sonno()
    print("4 prove pulizia automatica superate")
