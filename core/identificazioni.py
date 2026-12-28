"""Associazioni TMDB della libreria, indipendenti dai visti."""

import hashlib
import json
import os
import threading
import unicodedata
from pathlib import Path

from core import android, catalogo

_BLOCCO = threading.RLock()
_LETTURA = {"chiave": None, "dati": {}}


def _file():
    return Path(android.cartella_dati()) / "identificazioni_tmdb.json"



def percorso_canonico(percorso):
    """Unifica percorsi Windows brevi ed estesi, mantenendo valido un percorso non più presente."""
    try:
        percorso = Path(percorso).resolve()
    except (OSError, RuntimeError):
        percorso = os.path.abspath(percorso)
    return os.path.normcase(str(percorso))

def chiave(tipo, riferimento):
    if tipo == "film":
        # La stessa copia locale conserva l’identità usata per lo storico.
        percorso = percorso_canonico(riferimento)
        digest = hashlib.sha256(percorso.encode("utf-8", "surrogatepass")).hexdigest()
        return "film:" + digest
    if tipo == "serie":
        nome = unicodedata.normalize("NFKC", riferimento).casefold()
        return "serie:" + "".join(c for c in nome if c.isalnum())
    raise ValueError("Tipo di titolo non valido")


def _leggi():
    try:
        dati = json.loads(_file().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    if not isinstance(dati, dict):
        raise ValueError("Archivio delle identificazioni non valido")
    return dati



def _lettura():
    """Snapshot in sola lettura per non rileggere il registro per ogni episodio."""
    file = _file()
    try:
        st = file.stat()
    except FileNotFoundError:
        return {}
    chiave_snapshot = (file, st.st_ino, st.st_size, st.st_mtime_ns)
    if _LETTURA["chiave"] != chiave_snapshot:
        dati = _leggi()
        _LETTURA.update(chiave=chiave_snapshot, dati=dati)
    return _LETTURA["dati"]

def leggi(tipo, riferimento):
    with _BLOCCO:
        try:
            dati = _lettura()
        except (OSError, ValueError):
            return None
        voce = dati.get(chiave(tipo, riferimento)) if dati else None
        return dict(voce) if isinstance(voce, dict) and type(voce.get("id")) is int and voce["id"] > 0 else None




def _gruppi(dati):
    gruppi = dati.get("gruppi_serie", {})
    if not isinstance(gruppi, dict):
        raise ValueError("Registro dei gruppi di serie non valido")
    for id_tmdb, voce in gruppi.items():
        nomi = voce.get("nomi") if isinstance(voce, dict) else None
        if not (id_tmdb.isdecimal() and isinstance(nomi, list) and all(isinstance(n, str) and n for n in nomi)
                and voce.get("principale") in nomi):
            raise ValueError("Gruppo di serie non valido")
    return gruppi

def gruppi_serie(*, rigoroso=False):
    """Alias verificati per ID TMDB; la pulizia richiede una lettura valida."""
    with _BLOCCO:
        try:
            return dict(_gruppi(_lettura()))
        except (OSError, ValueError, TypeError):
            if rigoroso:
                raise
            return {}


def _scollega(gruppi, identita_verificate):
    """Un’identificazione nuova e diversa rende obsoleta la sola associazione interessata."""
    for id_tmdb, voce in list(gruppi.items()):
        rimasti = [n for n in voce["nomi"] if identita_verificate.get(n, id_tmdb) == id_tmdb]
        if not rimasti:
            gruppi.pop(id_tmdb)
        elif rimasti != voce["nomi"]:
            principale = voce["principale"] if voce["principale"] in rimasti else rimasti[0]
            gruppi[id_tmdb] = {"principale": principale, "nomi": rimasti}


def ricorda_gruppi_serie(gruppi, identita_verificate):
    with _BLOCCO:
        dati = _leggi()
        prima = _gruppi(dati)
        dopo = dict(prima)
        _scollega(dopo, identita_verificate)
        dopo.update(gruppi)
        if dopo != prima:
            dati["gruppi_serie"] = dopo
            catalogo._scrivi_json_atomico(str(_file()), dati)



def gruppi_serie_non_ambigui(gruppi):
    """Read-only projection for viewing history; never persist guessed associations."""
    proprietari = {}
    for id_tmdb, voce in gruppi.items():
        for nome in voce["nomi"]:
            k = catalogo.chiave(nome)
            if k:
                proprietari.setdefault(k, set()).add(id_tmdb)
    esito = {}
    for id_tmdb, voce in gruppi.items():
        nomi = [n for n in voce["nomi"] if proprietari.get(catalogo.chiave(n)) == {id_tmdb}]
        if voce["principale"] in nomi:
            esito[id_tmdb] = {"principale": voce["principale"], "nomi": nomi}
        # If the canonical history key itself is ambiguous, do not pick a new
        # canonical key or transfer any viewing records automatically.
    return esito


def indice_gruppi_serie():
    return {nome: voce for voce in gruppi_serie_non_ambigui(gruppi_serie()).values() for nome in voce["nomi"]}


def riferimento_correzione_serie(locale, scheda):
    """Split an established same-title remake instead of rewriting its historic key."""
    from core import tmdb
    nome = locale["nome"]
    prima = locale.get("info") or {}
    # A rescan can temporarily lose local metadata. Only use archived identity
    # when independently corroborated by the still-current manual association.
    if not (prima.get("fonte") == "tmdb" and prima.get("id")
            and str(prima.get("anno") or "").isdecimal() and len(str(prima["anno"])) == 4):
        from core import archivio
        manuale = leggi("serie", nome)
        if manuale:
            arch = archivio.carica()["serie"].get(catalogo.chiave(nome)) or {}
            anno_arch = str(arch.get("anno") or "")
            id_locale = prima.get("id") if prima.get("fonte") == "tmdb" else None
            if (arch.get("identificazione_manuale") and arch.get("tmdb") == manuale["id"]
                    and (not id_locale or id_locale == manuale["id"])
                    and anno_arch.isdecimal() and len(anno_arch) == 4
                    and catalogo.anno_serie(nome) in (None, anno_arch)
                    and arch.get("titolo")):
                prima = {"fonte": "tmdb", "id": manuale["id"], "anno": anno_arch, "nome": arch["titolo"]}
    anno = (scheda.get("premiered") or "")[:4]
    precedente = str(prima.get("anno") or "")
    if (prima.get("fonte") == "tmdb" and prima.get("id") and prima["id"] != scheda.get("id")
            and precedente.isdecimal() and len(precedente) == 4 and anno.isdecimal() and len(anno) == 4
            and precedente != anno
            and tmdb._nome_identificazione(prima.get("nome")) == tmdb._nome_identificazione(scheda.get("name"))
            and scheda.get("name")):
        titolo = catalogo._sicuro(scheda["name"])
        return titolo if catalogo.anno_serie(titolo) == anno else f"{titolo} ({anno})"
    return nome


def salva(tipo, riferimento, id_tmdb, titolo_locale=None, anno_locale=None, percorsi=()):
    if type(id_tmdb) is not int or not 0 < id_tmdb <= 2_147_483_647:
        raise ValueError("ID TMDB non valido")
    with _BLOCCO:
        dati = _leggi()
        k = chiave(tipo, riferimento)
        voce = {"id": id_tmdb}
        if tipo == "film":
            precedente = dati.get(k) or {}
            voce["titolo_locale"] = precedente.get("titolo_locale") or titolo_locale
            voce["anno_locale"] = precedente.get("anno_locale", anno_locale)
        dati[k] = voce
        if tipo == "serie":
            _scollega(_gruppi(dati), {riferimento: str(id_tmdb)})
            if percorsi:
                alias = dati.setdefault("percorsi_serie", {})
                alias.update({chiave("film", p): riferimento for p in percorsi})
        catalogo._scrivi_json_atomico(str(_file()), dati)
        return voce

def storico_percorso(percorso, tipo):
    if not percorso:
        return None
    with _BLOCCO:
        try:
            if tipo != "serie":
                return leggi("film", percorso)
            alias = _lettura().get("percorsi_serie", {})
            return alias.get(chiave("film", percorso)) if alias else None
        except (OSError, ValueError):
            return None


def prepara_spostamento(tipo, locale, sorgenti, destinazioni, impronte):
    """Registra gli alias prima di toccare i file."""
    with _BLOCCO:
        dati = _leggi()
        if dati.get("spostamento_in_corso"):
            raise ValueError("È necessario ripristinare lo spostamento precedente")
        if tipo == "film":
            chiave_prima = chiave("film", locale[2])
            per_origine = {chiave("film", p): a for p, a in zip(sorgenti, destinazioni)}
            destinazione = per_origine.get(chiave_prima)
            destinazioni_identita = {chiave("film", destinazione): dati[chiave_prima]} if destinazione else {}
            registro = dati
        else:
            destinazioni_identita = {chiave("film", p): locale["nome"] for p in destinazioni}
            registro = dati.setdefault("percorsi_serie", {})
        mancanti = [k for k in destinazioni_identita if k not in registro]
        precedenti = {k: registro[k] for k in destinazioni_identita if k in registro}
        registro.update(destinazioni_identita)
        dati["spostamento_in_corso"] = {"sorgenti": sorgenti, "destinazioni": destinazioni, "tipo": tipo,
                                        "mancanti": mancanti, "precedenti": precedenti,
                                        "impronte": impronte}
        catalogo._scrivi_json_atomico(str(_file()), dati)


def spostamento_in_corso():
    with _BLOCCO:
        return _leggi().get("spostamento_in_corso")


def termina_spostamento(conserva):
    with _BLOCCO:
        dati = _leggi()
        lavoro = dati.pop("spostamento_in_corso")
        dati.pop("progresso", None)   # until beta.30: resume points waiting for Jellyfin
        if conserva:
            dati.setdefault("rinomine", []).append({"da": lavoro["sorgenti"], "a": lavoro["destinazioni"]})
        else:
            registro = dati if lavoro["tipo"] == "film" else dati["percorsi_serie"]
            for k in lavoro["mancanti"]:
                registro.pop(k, None)
            registro.update(lavoro["precedenti"])
        catalogo._scrivi_json_atomico(str(_file()), dati)


def percorsi_protetti():
    """I file di uno spostamento lasciato a metà non si toccano finché non è sistemato."""
    lavoro = spostamento_in_corso() or {}
    return {percorso_canonico(p) for p in (*lavoro.get("sorgenti", ()), *lavoro.get("destinazioni", ()))}


def estendi_percorsi_da_tenere(percorsi):
    protetti = set(percorsi)
    if not protetti:
        return protetti
    with _BLOCCO:
        lavori = _leggi().get("rinomine", [])
    for lavoro in lavori:
        for da, a in zip(lavoro["da"], lavoro["a"]):
            if os.path.normcase(os.path.abspath(da)) in protetti:
                protetti.add(os.path.normcase(os.path.abspath(a)))
    return protetti
