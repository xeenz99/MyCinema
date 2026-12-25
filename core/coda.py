"""La coda dei film: si prepara sul PC e, finito un film su qualunque dispositivo, MyCinema propone il successivo."""
import threading

from core import percorsi_profili, profili, registri

MASSIMO = 100
_blocco = threading.RLock()


def _file():
    return percorsi_profili.percorso_personale("coda.json")


def elenco():
    return [str(v) for v in registri.leggi(_file(), list) if isinstance(v, str)]


def _cambia(fn):
    with profili.mantieni_attivo(), _blocco:
        prima = [v for v in registri.per_modificare(_file(), list) if isinstance(v, str)]
        dopo = list(dict.fromkeys(fn(list(prima))))[:MASSIMO]
        if dopo != prima:
            registri.scrivi(_file(), dopo)
        return dopo


def aggiungi(film, subito=False):
    """In fondo, oppure per primo."""
    return _cambia(lambda v: [film] + [x for x in v if x != film] if subito else v + [film])


def togli(film):
    return _cambia(lambda v: [x for x in v if x != film])


def ordina(film):
    """L'ordine nuovo. Un film arrivato intanto da un altro dispositivo non si perde: resta in fondo."""
    return _cambia(lambda v: [x for x in film if x in v] + [x for x in v if x not in film])


def svuota():
    return _cambia(lambda v: [])
