"""Episodi e film che hai già visto.

Si riempie da solo con quello che guardi sulle app MyCinema (TV, telefono, PC) e si può correggere a mano dalla Libreria.
Resta valido anche se poi cancelli i file: un episodio visto e cancellato non risulta «mancante».
"""

from datetime import datetime, timezone
import json
import os
import re
import threading
import tempfile

from core import catalogo, profili, percorsi_profili

_blocco = threading.RLock()
RE_CARTELLA = re.compile(r"[\\/](?:Serie TV|Anime)[\\/]([^\\/]+)[\\/]", re.I)


def _file():
    return percorsi_profili.percorso_personale("visti.json")


def _registro_indipendente(profilo_id):
    from core import backup, android
    base = backup.destinazione()
    if not base:
        return None
    base = os.path.realpath(base)
    if backup._percorsi_sovrapposti(base, os.path.realpath(android.cartella_dati())):
        raise ValueError("Backup storico sovrapposto ai dati attivi.")
    identita = profilo_id if profilo_id is not None else profili.id_attivo()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", identita):
        raise ValueError("Identità profilo non valida.")
    return os.path.join(base, "storico-persistente", identita, "visti.json")


def carica(profilo_id=None, *, rigorosa=False):
    with profili.mantieni_attivo(), _blocco:
        percorso = _registro_indipendente(profilo_id)
        if percorso is None:
            locale = _carica_locale(profilo_id, rigorosa=rigorosa)
            if _revisione_storico(locale):
                raise RuntimeError("Registro indipendente non disponibile.")
            return locale
        return attiva_storico_indipendente(profilo_id)


def _carica_locale(profilo_id=None, *, rigorosa=False):
    percorso = _file() if profilo_id is None else percorsi_profili.percorso_personale("visti.json", profilo_id)
    try:
        with open(percorso, encoding="utf-8") as f:
            d = json.load(f)
    except FileNotFoundError:
        d = {}
    except (OSError, ValueError):
        if rigorosa or profilo_id is not None:
            raise
        d = {}
    if rigorosa or profilo_id is not None:
        _valida_struttura_storico(d)
    d.setdefault("serie", {})   # {chiave: {"nome": ..., "episodi": {"1x4": "2026-12-12" | "manuale"}}}
    d.setdefault("film", {})    # {chiave: {"nome": ..., "anno": ..., "data": ...}}
    d.setdefault("tolti", {})   # reset manuali: prevalgono sullo storico precedente
    return d


def _valida_struttura_storico(d):
    if (not isinstance(d, dict) or any(not isinstance(d.get(k, {}), dict)
            for k in ("serie", "film", "tolti", "tolti_quando", "reset_film"))):
        raise ValueError("Registro personale dei visti non valido.")
    if (any(not isinstance(v, dict) or not isinstance(v.get("episodi", {}), dict)
            for v in d.get("serie", {}).values())
            or any(not isinstance(v, dict) for v in d.get("film", {}).values())
            or any(not isinstance(v, list) for v in d.get("tolti", {}).values())
            or any(not isinstance(v, dict) for v in d.get("tolti_quando", {}).values())):
        raise ValueError("Registro personale dei visti non valido.")

    def episodio_valido(e):
        return isinstance(e, str) and re.fullmatch(r"-?\d+x-?\d+", e) is not None

    if (any(not episodio_valido(e) or not isinstance(data, str)
            for v in d.get("serie", {}).values() for e, data in v.get("episodi", {}).items())
            or any(not episodio_valido(e) for v in d.get("tolti", {}).values() for e in v)
            or any(not episodio_valido(e) or not isinstance(data, str)
                   for v in d.get("tolti_quando", {}).values() for e, data in v.items())):
        raise ValueError("Registro episodi non valido.")
    if _revisione_storico(d) and any(not isinstance(v.get("nome"), str) or not isinstance(v.get("data"), str)
           for v in d.get("film", {}).values()):
        raise ValueError("Registro film non valido.")
    if any(not isinstance(v, dict) or not isinstance(v.get("quando"), str)
           for v in d.get("reset_film", {}).values()):
        raise ValueError("Registro reset film non valido.")


def _scrivi_atomico(percorso, d):
    os.makedirs(os.path.dirname(percorso), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".visti-", dir=os.path.dirname(percorso))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, percorso)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _revisione_storico(d):
    revisione = d.get("revisione_storico", 0)
    if type(revisione) is not int or revisione < 0:
        raise ValueError("Revisione storico non valida.")
    return revisione


def _scegli_storico(locale, indipendente):
    """Choose only an unambiguously newer snapshot, preserving explicit resets."""
    a, b = _revisione_storico(locale), _revisione_storico(indipendente)
    if a == b and locale != indipendente:
        raise ValueError("Conflitto tra revisioni dello storico.")
    return indipendente if b > a else locale


def attiva_storico_indipendente(profilo_id=None):
    """Enroll an existing profile without replacing an independent snapshot."""
    with profili.mantieni_attivo(), _blocco:
        percorso = _registro_indipendente(profilo_id)
        if percorso is None:
            raise RuntimeError("Backup storico non configurato.")
        destinazione = _file() if profilo_id is None else percorsi_profili.percorso_personale("visti.json", profilo_id)
        try:
            with open(percorso, encoding="utf-8") as f:
                remoto = json.load(f)
                if remoto is None:
                    raise ValueError("Registro indipendente non valido.")
        except FileNotFoundError:
            remoto = None
        if remoto is not None:
            if not isinstance(remoto, dict) or not _revisione_storico(remoto):
                raise ValueError("Registro indipendente non valido.")
            if any(not isinstance(remoto.get(k), dict) for k in ("serie", "film", "tolti")):
                raise ValueError("Registro indipendente non valido.")
        if remoto is not None:
            _valida_struttura_storico(remoto)
            if any(not isinstance(v.get("nome"), str) or not isinstance(v.get("data"), str)
                   for v in remoto["film"].values()):
                raise ValueError("Registro film indipendente non valido.")
        try:
            locale = _carica_locale(profilo_id, rigorosa=True)
            _revisione_storico(locale)
        except ValueError:
            if remoto is None:
                raise
            locale = None
        if remoto is not None:
            nuovo = remoto if locale is None else _scegli_storico(locale, remoto)
            if nuovo != remoto:
                raise ValueError("Registro indipendente arretrato: verifica necessaria.")
        else:
            if _revisione_storico(locale):
                raise ValueError("Registro indipendente mancante per profilo revisionato.")
            nuovo = dict(locale, revisione_storico=1)
            _valida_struttura_storico(nuovo)
            _scrivi_atomico(percorso, nuovo)
        if locale != nuovo:
            _scrivi_atomico(destinazione, nuovo)
        return nuovo


def copia_storico_indipendente(d, profilo_id=None):
    """Persist a profile snapshot independently; callers must reconcile before replacing it."""
    with profili.mantieni_attivo(), _blocco:
        percorso = _registro_indipendente(profilo_id)
        if percorso is None:
            raise RuntimeError("Backup storico non configurato.")
        corrente = attiva_storico_indipendente(profilo_id)
        if d != corrente:
            raise ValueError("Copia storico non riconciliata.")
        return percorso


def salva(d, profilo_id=None):
    with profili.mantieni_attivo(), _blocco:
        percorso = _file() if profilo_id is None else percorsi_profili.percorso_personale("visti.json", profilo_id)
        revisione = _revisione_storico(d)
        if not revisione:
            locale = _carica_locale(profilo_id, rigorosa=True)
            if _revisione_storico(locale):
                raise ValueError("Modifica storico priva di revisione.")
            indipendente = _registro_indipendente(profilo_id)
            if indipendente is not None:
                raise ValueError("Modifica storico priva di revisione: ricaricare il profilo.")
        if revisione:
            indipendente = _registro_indipendente(profilo_id)
            if indipendente is None:
                raise RuntimeError("Registro indipendente non disponibile.")
            corrente = carica(profilo_id, rigorosa=True)
            if _revisione_storico(corrente) != _revisione_storico(d):
                raise ValueError("Modifica storico basata su revisione obsoleta.")
            nuovo = dict(d, revisione_storico=_revisione_storico(d) + 1)
            _valida_struttura_storico(nuovo)
            _scrivi_atomico(indipendente, nuovo)
            _scrivi_atomico(percorso, nuovo)
            d["revisione_storico"] = nuovo["revisione_storico"]
        else:
            _scrivi_atomico(percorso, d)


def _ep(st, ep):
    return f"{int(st)}x{int(ep)}"



def _nomi_verificati(serie, indice=None):
    from core import identificazioni
    indice = indice if indice is not None else identificazioni.indice_gruppi_serie()
    gruppo = indice.get(serie)
    if gruppo is None and serie:
        chiave = catalogo.chiave(serie)
        # Il registro dei visti usa chiavi normalizzate; accetta la grafia
        # alternativa soltanto se individua un unico gruppo verificato.
        candidati = {tuple(sorted(v["nomi"])): v for n, v in indice.items()
                     if chiave and catalogo.chiave(n) == chiave}
        if len(candidati) == 1:
            gruppo = next(iter(candidati.values()))
    if gruppo:
        nomi = [n for n in gruppo["nomi"] if catalogo.alias_stessa_edizione(serie, n)]
        if nomi:
            principale = gruppo["principale"] if gruppo["principale"] in nomi else serie
            return principale, nomi
    return serie, (serie,)


def episodi_visti(d, serie, alias=()):
    """Visti univoci per profilo. Un «non visto» esplicito prevale su un vecchio alias."""
    _, nomi = _nomi_verificati(serie)
    chiavi = {catalogo.chiave(n) for n in (serie, *nomi, *alias) if catalogo.alias_stessa_edizione(serie, n)}
    episodi, tolti = set(), set()
    for k in chiavi:
        episodi.update((d["serie"].get(k) or {}).get("episodi", {}))
        tolti.update(d.get("tolti", {}).get(k, []))
    return {tuple(int(n) for n in ep.split("x")) for ep in episodi - tolti}

def segna(serie, st, ep, visto=True, data="manuale", d=None):
    with profili.mantieni_attivo(), _blocco:
        salva_dopo = d is None
        d = carica(rigorosa=True) if d is None else d
        serie, nomi = _nomi_verificati(serie)
        k, e = catalogo.chiave(serie), _ep(st, ep)
        voce = d["serie"].setdefault(k, {"nome": serie, "episodi": {}})
        tolti = d["tolti"].setdefault(k, [])
        quando = d.setdefault("tolti_quando", {})
        if visto:
            voce["episodi"][e] = data
            for nome in nomi:   # un «non visto» di prima non vale più
                precedenti = d["tolti"].get(catalogo.chiave(nome), [])
                if e in precedenti:
                    precedenti.remove(e)
                quando.get(catalogo.chiave(nome), {}).pop(e, None)
        else:
            voce["episodi"].pop(e, None)
            if e not in tolti:
                tolti.append(e)
            quando.setdefault(k, {})[e] = datetime.now(timezone.utc).isoformat()
        if salva_dopo:
            salva(d)
        return d


def segna_episodi(serie, st, episodi, visto=True):
    """Una sola transazione per la marcatura di un'intera stagione."""
    with profili.mantieni_attivo(), _blocco:
        d = carica(rigorosa=True)
        for ep in episodi:
            segna(serie, st, ep, visto, d=d)
        salva(d)


# A confirmed historical completion is not evidence that a present file was watched.
RECUPERATO = "recuperato"


def _piano_recupero_edizione(d, nome, id_tmdb, scheda, episodi):
    """Plan additions to one explicit edition; never infer or move records from another."""
    from core import identificazioni
    anno = catalogo.anno_serie(nome)
    if (not anno or type(id_tmdb) is not int or id_tmdb <= 0 or not isinstance(scheda, dict)
            or type(scheda.get("id")) is not int or scheda["id"] != id_tmdb
            or not isinstance(scheda.get("premiered"), str) or scheda["premiered"][:4] != anno
            or scheda.get("stato_it") is None):
        raise ValueError("Identità dell'edizione non verificata.")
    k = catalogo.chiave(nome)
    gruppi = identificazioni.gruppi_serie(rigoroso=True)
    # An old group of this same edition without a single watched episode has nothing to contradict:
    # it is what remains after its card was taken by a remake. With history of its own, that one comes first.
    if (str(id_tmdb) in gruppi and episodi_visti(d, gruppi[str(id_tmdb)]["principale"])) or any(catalogo.chiave(n) == k for g in gruppi.values() for n in g["nomi"]):
        raise ValueError("Risolvere prima il gruppo di identificazioni.")
    manuale = identificazioni.leggi("serie", nome)
    if manuale and manuale["id"] != id_tmdb:
        raise ValueError("Identificazione manuale in conflitto.")
    if not _revisione_storico(d) or d.get("conflitto_inventario"):
        raise ValueError("Occorre uno storico indipendente verificato.")
    voce = d["serie"].get(k, {})
    if voce and catalogo.chiave(voce.get("nome") or "") != k:
        raise ValueError("Identità storica in conflitto.")
    def coordinate(st, ep):
        return type(st) is int and type(ep) is int and st > 0 and ep > 0
    disponibili = set()
    for e in (scheda.get("_embedded") or {}).get("episodes", []):
        st, ep = e.get("season"), e.get("number")
        if e.get("type", "regular") != "regular" or not coordinate(st, ep):
            continue
        if (st, ep) in disponibili:
            raise ValueError("Numerazione del catalogo ambigua.")
        disponibili.add((st, ep))
    richiesti = set()
    for st, ep in episodi:
        if not coordinate(st, ep) or (st, ep) not in disponibili:
            raise ValueError("Episodio non verificato per questa edizione.")
        richiesti.add((st, ep))
    if not richiesti:
        raise ValueError("Confermare almeno un episodio.")
    chiavi = [_ep(st, ep) for st, ep in sorted(richiesti)]
    tolti = set(d.get("tolti", {}).get(k, [])) | set(d.get("tolti_quando", {}).get(k, {}))
    esistenti = voce.get("episodi", {})
    return {"nome": nome, "tmdb": id_tmdb, "contesto": list(profili.contesto_attivo()),
            "revisione": _revisione_storico(d), "richiesti": chiavi,
            "da_aggiungere": [e for e in chiavi if e not in esistenti and e not in tolti],
            "gia_visti": [e for e in chiavi if e in esistenti and e not in tolti],
            "reset_da_rispettare": [e for e in chiavi if e in tolti]}


def anteprima_recupero_edizione(nome, id_tmdb, scheda, episodi):
    """Preview using a freshly verified TMDB episode catalogue and explicit owner choices."""
    with profili.mantieni_attivo(), _blocco:
        return _piano_recupero_edizione(carica(rigorosa=True), nome, id_tmdb, scheda, episodi)


def applica_recupero_edizione(nome, id_tmdb, scheda, episodi, anteprima, *, conferma=False):
    """Add confirmed missing records only; require the unchanged preview and profile."""
    if conferma is not True:
        raise ValueError("Conferma esplicita necessaria.")
    with profili.mantieni_attivo(), _blocco:
        d = carica(rigorosa=True)
        piano = _piano_recupero_edizione(d, nome, id_tmdb, scheda, episodi)
        if piano != anteprima:
            raise ValueError("Storico o identificazione cambiati: ripetere la verifica.")
        aggiunti = piano["da_aggiungere"]
        if aggiunti:
            voce = d["serie"].setdefault(catalogo.chiave(nome), {"nome": nome, "episodi": {}})
            voce.setdefault("episodi", {}).update({e: RECUPERATO for e in aggiunti})
            salva(d)
        return len(aggiunti)


def nome_serie(voce_jf):
    """Il nome della serie come nella Libreria: la cartella del file, se no il nome che ha la voce."""
    from core import identificazioni
    storico = identificazioni.storico_percorso(voce_jf.get("percorso"), "serie")
    if storico:
        return storico
    m = RE_CARTELLA.search(voce_jf.get("percorso") or "")
    return m.group(1) if m else voce_jf.get("serie") or ""


DA_MANO = ("manuale", "telefono")


def nome_voce(voce):
    if voce.get("tipo") == "film":
        return f"{voce.get('titolo') or ''} ({voce['anno']})" if voce.get("anno") else voce.get("titolo") or ""
    return f"{voce.get('serie') or ''} S{int(voce['stagione']):02d}E{int(voce['episodio']):02d}"


def in_corso_di_nuovo(nome, st=None, ep=None, anno=None):
    """True se il titolo ha un punto a metà, cioè lo stai (ri)guardando: resta «visto», ma non è il momento di cancellarlo."""
    from core import riprese
    chiavi = chiavi_film(nome) if st is None else {catalogo.chiave(n) for n in _nomi_verificati(nome)[1]}
    for v in riprese.tutte().values():
        if v.get("finito") or (v.get("posizione_s") or 0) <= 0:   # anche riaperto per pochi secondi
            continue
        if st is None and v["tipo"] == "film" and catalogo.chiave(v.get("titolo") or "") in chiavi and catalogo.stesso_anno(v.get("anno"), anno):
            return True
        if st is not None and v["tipo"] == "episodio" and (v.get("stagione"), v.get("episodio")) == (st, ep) and catalogo.chiave(v.get("serie") or "") in chiavi:
            return True
    return False


def _istante(valore):
    if not isinstance(valore, str) or "T" not in valore:
        return None
    try:
        data = datetime.fromisoformat(valore.replace("Z", "+00:00"))
        return data.timestamp() if data.tzinfo is not None else None
    except (ValueError, OverflowError, OSError):
        return None


def recupera_finiti(voci):
    """After Windows went back: the marks of what the PC knew as finished, taken from its own copy kept by a device.

    [voci]: finished resume points. They get the date RECUPERATO, which never allows an automatic deletion by itself.
    A later «not watched» wins. Returns the points that got the mark back."""
    with profili.mantieni_attivo(), _blocco:
        d, messi = carica(rigorosa=True), []
        for v in voci:
            if v["tipo"] == "film":
                if film_visto(d, v["titolo"], v.get("anno")):
                    continue
                tolti = d.get("reset_film") or {}
                chiavi = chiavi_del_film(tolti, v["titolo"], v.get("anno"))
                soglie = [_istante(tolti[k].get("quando")) for k in chiavi]
                if any(x is None or x >= v["quando"] for x in soglie):
                    continue
                _metti_film(d["film"], v["titolo"], v.get("anno"), {"nome": v["titolo"], "anno": v.get("anno"), "data": RECUPERATO})
                for k in chiavi:
                    del tolti[k]
                if "reset_film" in d and not tolti:
                    del d["reset_film"]
            else:
                serie, st, ep = v["serie"], v["stagione"], v["episodio"]
                if (st, ep) in episodi_visti(d, serie):
                    continue
                _, nomi = _nomi_verificati(serie)
                quando = datetime.fromtimestamp(v["quando"], timezone.utc).isoformat()
                if not _verifica_reset(d, nomi, _ep(st, ep), {"ultima_visione": quando})[0]:
                    continue
                segna(serie, st, ep, True, data=RECUPERATO, d=d)
            messi.append(v)
        if messi:
            salva(d)
        return messi


def _verifica_reset(d, nomi, e, voce):
    """Verifica la data di visione senza modificare il registro dei reset."""
    chiavi = {catalogo.chiave(n) for n in nomi}
    bloccati = [k for k in chiavi if e in d.get("tolti", {}).get(k, [])]
    if not bloccati:
        return True, bloccati
    visione = _istante(voce.get("ultima_visione"))
    quando = d.get("tolti_quando", {})
    soglie = [_istante(quando.get(k, {}).get(e)) for k in bloccati]
    return visione is not None and all(x is not None and visione > x for x in soglie), bloccati


def risolvi_conflitto_inventario(*, conferma=False, revisione=None, contesto=None):
    """Explicit acknowledgement after checking the restored inventory."""
    if conferma is not True:
        raise ValueError("Conferma esplicita necessaria.")
    with profili.mantieni_attivo(), _blocco:
        d = carica(rigorosa=True)
        if contesto is not None and contesto != profili.contesto_attivo():
            raise ValueError("Profilo cambiato: ripetere la verifica.")
        if revisione is not None and revisione != _revisione_storico(d):
            raise ValueError("Storico cambiato: ripetere la verifica.")
        if d.get("conflitto_inventario"):
            d.pop("conflitto_inventario")
            d.pop("conflitti_inventario", None)
            salva(d)
            return True
        return False


def decidi_conflitto(scelta, *, revisione, contesto):
    """Chiude il conflitto dicendo chi ha ragione; la sola conferma tornerebbe in dubbio alla prossima lettura.
    «storico»: i titoli restano visti.
    «da_vedere»: si tolgono dai visti come un «non visto» fatto a mano, con la data."""
    if scelta not in ("storico", "da_vedere"):
        raise ValueError("Scelta non valida.")
    with profili.mantieni_attivo(), _blocco:
        d = carica(rigorosa=True)
        if contesto != profili.contesto_attivo():
            raise ValueError("Profilo cambiato: ripetere la verifica.")
        voci = list(d.get("conflitti_inventario") or [])
        if revisione != _revisione_storico(d) or not d.get("conflitto_inventario") or not voci:
            raise ValueError("Storico cambiato: ripetere la verifica.")
        if scelta == "da_vedere":
            adesso = datetime.now(timezone.utc).isoformat()
            for v in voci:
                if v["tipo"] == "film":
                    k = catalogo.chiave(v["titolo"])
                    precedente = d["film"].pop(k, None) or {}
                    d.setdefault("reset_film", {})[k] = {"anno": v.get("anno") or precedente.get("anno"), "quando": adesso}
                else:
                    _, nomi = _nomi_verificati(v["serie"])
                    for nome in nomi:
                        if catalogo.chiave(nome) in d["serie"]:
                            segna_senza_gruppo(d, nome, v["stagione"], v["episodio"], adesso)
        d.pop("conflitto_inventario")
        d.pop("conflitti_inventario")
        salva(d)
        return voci


def segna_senza_gruppo(d, nome, st, ep, quando):
    k, e = catalogo.chiave(nome), _ep(st, ep)
    d["serie"][k].get("episodi", {}).pop(e, None)
    tolti = d["tolti"].setdefault(k, [])
    if e not in tolti:
        tolti.append(e)
    d.setdefault("tolti_quando", {}).setdefault(k, {})[e] = quando


DAL_TELEFONO = "telefono"   # until beta.30 a title finished on an app was marked with this word instead of the time


def ripresa_ammessa(voce, d=None):
    """Una ripresa precedente al reset non deve riapparire o diventare un visto.

    Un titolo già visto e lasciato di nuovo a metà si riprende: chi l'ha finito con un'app fino alla beta 30 non ha l'ora,
    ma il punto a metà è per forza venuto dopo, perché finendo il titolo quello di prima viene sostituito."""
    st, ep = voce.get("stagione"), voce.get("episodio")
    if d is None:
        d = carica(rigorosa=True)
    if _revisione_storico(d):
        if voce.get("tipo") == "film":
            k = catalogo.chiave(voce.get("titolo") or "")
            del_titolo = [(v, campo) for voci, campo in ((d.get("reset_film", {}), "quando"), (d["film"], "data")) for x, v in voci.items() if x.partition("|")[0] == k]
            for record, campo in del_titolo:
                if record.get("anno") is None or voce.get("anno") is None:
                    # Identità non dimostrata: non riproporre una ripresa potenzialmente obsoleta.
                    return False
                if str(record["anno"]) != str(voce["anno"]):
                    continue
                if record.get(campo) in DA_MANO:   # senza l'ora; ma segnandolo il punto si azzera, quindi questo è venuto dopo
                    continue
                visione = _istante(voce.get("ultima_visione"))
                precedente = _istante(record.get(campo))
                if visione is None or precedente is None or visione <= precedente:
                    return False
        elif voce.get("tipo") == "episodio" and type(st) is int and type(ep) is int:
            if (st, ep) in episodi_visti(d, nome_serie(voce)):
                _, nomi = _nomi_verificati(nome_serie(voce))
                date = [(d["serie"].get(catalogo.chiave(n)) or {}).get("episodi", {}).get(_ep(st, ep))
                        for n in nomi]
                date = [x for x in date if x is not None and x not in DA_MANO]
                visione = _istante(voce.get("ultima_visione"))
                if date and (visione is None or not all(_istante(x) is not None and visione > _istante(x) for x in date)):
                    return False
    if voce.get("tipo") != "episodio" or type(st) is not int or type(ep) is not int:
        return True
    if not d.get("tolti"):
        return True
    _, nomi = _nomi_verificati(nome_serie(voce))
    return _verifica_reset(d, nomi, _ep(st, ep), voce)[0]


def voci_continua(attivita, d=None):
    """Le riprese ancora valide, dalla più recente, poi i prossimi episodi delle serie già iniziate."""
    if d is None:
        d = carica()
    return [voce for voce in (attivita or {}).get("continua") or []
            if ("posizione_s" not in voce or (voce.get("posizione_s") or 0) > 0) and ripresa_ammessa(voce, d)] + list((attivita or {}).get("prossimi") or [])


_nomi_doppi = {}   # chiave del titolo ufficiale -> chiavi dei nomi «italiano - inglese» dello stesso file


def imposta_nomi_doppi(coppie):
    """Film riconosciuti da un nome in due lingue: lo storico scritto col nome del file continua a valere.
    Non riscrive niente: lo storico di ogni profilo resta com'è."""
    global _nomi_doppi
    nuovi = {}
    for titolo, nome_file in coppie:
        k, altro = catalogo.chiave(titolo), catalogo.chiave(nome_file)
        if k != altro:
            nuovi.setdefault(k, set()).add(altro)
    _nomi_doppi = nuovi


def chiavi_film(titolo):
    k = catalogo.chiave(titolo)
    return {k} | _nomi_doppi.get(k, set())


def chiavi_del_film(voci, titolo, anno=None):
    """Le voci che parlano di questo film. Un secondo film con lo stesso titolo (Dune 1984 e 2021) ha la chiave «titolo|anno»."""
    nomi = chiavi_film(titolo)
    return [k for k, v in voci.items() if k.partition("|")[0] in nomi and catalogo.stesso_anno(v.get("anno"), anno)]


def film_visto(d, titolo, anno=None):
    return bool(chiavi_del_film(d["film"], titolo, anno))


def _metti_film(voci, titolo, anno, voce):
    """Al posto della voce dello stesso film; accanto, se il titolo è già di un altro."""
    k = catalogo.chiave(titolo)
    for x in chiavi_del_film(voci, titolo, anno):
        if x.partition("|")[0] == k:
            del voci[x]
    voci[f"{k}|{anno}" if k in voci else k] = voce


def segna_film(titolo, visto=True, anno=None, *, data="manuale"):
    with profili.mantieni_attivo(), _blocco:
        d = carica(rigorosa=True)
        tolti = d.setdefault("reset_film", {})
        precedenti = chiavi_del_film(d["film"], titolo, anno)
        if visto:
            _metti_film(d["film"], titolo, anno, {"nome": titolo, "anno": anno, "data": data})
            for k in chiavi_del_film(tolti, titolo, anno):
                del tolti[k]
        else:
            _metti_film(tolti, titolo, anno, {"anno": anno if anno is not None else next((d["film"][k].get("anno") for k in precedenti), None),
                                              "quando": datetime.now(timezone.utc).isoformat()})
            for k in precedenti:
                del d["film"][k]
        if not tolti:
            del d["reset_film"]
        salva(d)
