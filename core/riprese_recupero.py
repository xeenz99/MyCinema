"""Revisioned recovery snapshots for per-profile resume state.

A recovery copy is an entire registry, not a batch of playback events. Choosing
one never invokes viewing accounting or derives deletion evidence. Callers must
bind the scope to a verified installation and profile before using this layer.
"""
import copy
import hashlib
import json
import os
import re
import threading

from core import registri

MASSIMO_BYTE = 8 * 1024 * 1024
_blocco = threading.RLock()


class ConflittoRiprese(ValueError):
    """Missing, damaged, divergent or incorrectly scoped recovery evidence."""


def _serializza(dati):
    return json.dumps(dati, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _scope(server, profilo):
    if any(not isinstance(x, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", x)
           for x in (server, profilo)):
        raise ConflittoRiprese("Invalid recovery scope")


def _corpo(copia):
    return {k: v for k, v in copia.items() if k != "sha256"}


def _impronta(copia):
    try:
        contenuto = _serializza(_corpo(copia))
        if len(json.dumps(copia, ensure_ascii=False, indent=1, allow_nan=False).encode("utf-8")) > MASSIMO_BYTE - 128:
            raise ConflittoRiprese("Recovery copy too large")
        return hashlib.sha256(contenuto).hexdigest()
    except (TypeError, ValueError, UnicodeError) as exc:
        raise ConflittoRiprese("Invalid recovery copy") from exc


def _dati_validi(dati):
    if (not isinstance(dati, dict) or type(dati.get("versione")) is not int
            or dati["versione"] != 1 or not isinstance(dati.get("voci"), dict)
            or len(dati["voci"]) > 400
            or any(not isinstance(dati.get(k, {}), dict) for k in ("reset_serie", "nascoste_home"))):
        raise ConflittoRiprese("Invalid resume registry")
    # Keep whole maps, including hidden cards and reset markers; no union by position.
    for voce in dati["voci"].values():
        if (not isinstance(voce, dict) or voce.get("tipo") not in ("film", "episodio")
                or type(voce.get("quando")) not in (int, float)
                or not 0 < voce["quando"] <= 253402300799
                or type(voce.get("posizione_s")) not in (int, float)
                or not 0 <= voce["posizione_s"] <= 86400
                or type(voce.get("durata_s")) not in (int, float)
                or not 0 <= voce["durata_s"] <= 86400):
            raise ConflittoRiprese("Invalid resume point")
    for quando in dati.get("reset_serie", {}).values():
        if type(quando) not in (int, float) or not 0 < quando <= 253402300799:
            raise ConflittoRiprese("Invalid resume reset")


def valida(copia, server, profilo):
    _scope(server, profilo)
    if (not isinstance(copia, dict) or set(copia) != {"versione", "server", "profilo", "revisione", "dati", "sha256"}
            or type(copia["versione"]) is not int or copia["versione"] != 1
            or copia["server"] != server or copia["profilo"] != profilo
            or type(copia["revisione"]) is not int or not 0 < copia["revisione"] < 2**53
            or _impronta(copia) != copia["sha256"]):
        raise ConflittoRiprese("Invalid or foreign recovery copy")
    _dati_validi(copia["dati"])
    return copia


def scegli(locale, indipendente, server, profilo):
    """Choose one complete verified generation; conflicting equal revisions stop."""
    for copia in (locale, indipendente):
        if copia is not None:
            valida(copia, server, profilo)
    if locale is None or indipendente is None:
        return copy.deepcopy(locale if indipendente is None else indipendente)
    if locale["revisione"] == indipendente["revisione"] and locale != indipendente:
        raise ConflittoRiprese("Divergent recovery revisions")
    return copy.deepcopy(max((locale, indipendente), key=lambda x: x["revisione"]))


def avanza(dati, server, profilo, precedente=None):
    """Produce the next snapshot from a reconciled baseline, without changing timestamps."""
    _scope(server, profilo)
    _dati_validi(dati)
    if precedente is not None:
        valida(precedente, server, profilo)
        if precedente["dati"] == dati:
            return copy.deepcopy(precedente)
    copia = dict(versione=1, server=server, profilo=profilo,
                 revisione=1 if precedente is None else precedente["revisione"] + 1,
                 dati=copy.deepcopy(dati))
    copia["sha256"] = _impronta(copia)
    return valida(copia, server, profilo)


def leggi(percorso, server, profilo):
    _scope(server, profilo)
    try:
        with open(percorso, "rb") as f:
            contenuto = f.read(MASSIMO_BYTE + 1)
    except FileNotFoundError:
        if os.path.lexists(str(percorso) + ".prima"):
            raise ConflittoRiprese("Primary recovery copy missing")
        return None
    if len(contenuto) > MASSIMO_BYTE:
        raise ConflittoRiprese("Recovery copy too large")
    try:
        copia = json.loads(contenuto)
    except (ValueError, UnicodeError) as exc:
        raise ConflittoRiprese("Unreadable recovery copy") from exc
    return valida(copia, server, profilo)


def salva(percorso, copia, server, profilo, *, attesa):
    """Compare before writing; never overwrite a damaged, newer or divergent copy.

    The caller serializes the whole profile transaction. The lock also protects
    direct in-process calls here; it does not coordinate external writers.
    """
    valida(copia, server, profilo)
    with _blocco:
        corrente = leggi(percorso, server, profilo)
        if corrente != attesa:
            raise ConflittoRiprese("Recovery copy changed")
        if corrente == copia:
            return False
        if corrente is not None and copia["revisione"] <= corrente["revisione"]:
            raise ConflittoRiprese("Stale recovery copy")
        # Existing atomic JSON writer, with a retained previous generation.
        registri.scrivi(str(percorso), copia)
        return True


# Keep the ordinary on-disk registry readable by existing versions. Its recovery
# header commits to all other fields, including resets, hidden cards and removals.
CHIAVE_RECUPERO = "recupero_riprese"


def dal_registro(dati, server, profilo):
    if CHIAVE_RECUPERO not in dati:
        return None
    intestazione = dati[CHIAVE_RECUPERO]
    if not isinstance(intestazione, dict) or "dati" in intestazione:
        raise ConflittoRiprese("Invalid local recovery header")
    copia = dict(intestazione, dati={k: v for k, v in dati.items() if k != CHIAVE_RECUPERO})
    return valida(copia, server, profilo)


def nel_registro(copia):
    dati = copy.deepcopy(copia["dati"])
    dati[CHIAVE_RECUPERO] = {k: v for k, v in copia.items() if k != "dati"}
    return dati


def riconcilia_registro(locale, dati, indipendente, server, profilo, *, attiva=False):
    """Reconcile the ordinary registry under its owner's profile lock.

    Initially enroll only if requested. An unversioned local registry and a
    different independent snapshot are ambiguous: never assume it is a rollback.
    Once enrolled, the independent snapshot must exist before modifying either copy.
    """
    precedente = dal_registro(dati, server, profilo)
    remoto = leggi(indipendente, server, profilo)
    corpo = dati if dati else {"versione": 1, "voci": {}}
    if precedente is None:
        if remoto is None:
            if not attiva:
                return dati
            remoto = avanza(corpo, server, profilo)
            salva(indipendente, remoto, server, profilo, attesa=None)
        elif remoto["dati"] != corpo:
            raise ConflittoRiprese("Unversioned local resume registry differs")
        # An interrupted initial enrollment can finish only with identical data.
        registri.scrivi(str(locale), nel_registro(remoto))
        return nel_registro(remoto)
    if remoto is None or remoto["revisione"] < precedente["revisione"]:
        raise ConflittoRiprese("Independent resume copy missing or older")
    scelta = scegli(precedente, remoto, server, profilo)
    if scelta != precedente:
        registri.scrivi(str(locale), nel_registro(scelta))
    return nel_registro(scelta)


def pubblica_registro(locale, prima, dati, indipendente, server, profilo):
    """Commit independent first. If local publication fails, reconciliation repairs it.

    No progress event is replayed. A stale local baseline cannot overwrite the
    independent copy even when the new position or timestamp is greater.
    """
    precedente = dal_registro(prima, server, profilo)
    remoto = leggi(indipendente, server, profilo)
    if precedente is None or precedente != remoto:
        raise ConflittoRiprese("Resume baseline not reconciled")
    if registri.leggi(str(locale), dict, rigorosa=True) != prima:
        raise ConflittoRiprese("Local resume registry changed")
    nuova = avanza(dati, server, profilo, precedente=precedente)
    if nuova != precedente:
        salva(indipendente, nuova, server, profilo, attesa=precedente)
        registri.scrivi(str(locale), nel_registro(nuova))
    return nel_registro(nuova)


def ambito(server, profilo):
    _scope(server, profilo)
    return hashlib.sha256(("mycinema-resume-v1|" + server + "|" + profilo).encode("utf-8")).hexdigest()


def ricevuta(copia):
    """Opaque comparison metadata only: it is not proof of authenticity."""
    scope = ambito(copia["server"], copia["profilo"])
    return {"versione": 1, "ambito": scope, "revisione": copia["revisione"], "impronta": copia["sha256"]}


def confronta_ricevuta(precedente, autorevole):
    """An untrusted client can stop its own upload, never authorize recovery."""
    if (not isinstance(precedente, dict) or set(precedente) != {"versione", "ambito", "revisione", "impronta"}
            or type(precedente["versione"]) is not int or precedente["versione"] != 1
            or type(precedente["revisione"]) is not int or not 0 < precedente["revisione"] < 2**53
            or any(not isinstance(precedente[k], str) or not re.fullmatch(r"[a-f0-9]{64}", precedente[k])
                   for k in ("ambito", "impronta"))):
        return "ricevuta_non_valida"
    if autorevole is None:
        return "copia_pc_non_disponibile"
    corrente = ricevuta(autorevole)
    if precedente["ambito"] != corrente["ambito"]:
        return "ambito_diverso"
    if precedente["revisione"] > corrente["revisione"]:
        return "cliente_piu_recente"
    if precedente["revisione"] == corrente["revisione"] and precedente["impronta"] != corrente["impronta"]:
        return "conflitto"
    return "allineato" if precedente["revisione"] == corrente["revisione"] else "pc_piu_recente"
