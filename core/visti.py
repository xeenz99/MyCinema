"""Episodi e film che hai già visto.

Si riempie da solo con quello che guardi su Jellyfin (TV, telefono…) e si può correggere a mano dalla Libreria.
Resta valido anche se poi cancelli i file: un episodio visto e cancellato non risulta «mancante».
"""

from datetime import datetime, timedelta, timezone
import json
import logging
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
    return (gruppo["principale"], gruppo["nomi"]) if gruppo else (serie, (serie,))


def episodi_visti(d, serie, alias=()):
    """Visti univoci per profilo. Un «non visto» esplicito prevale su un vecchio alias."""
    _, nomi = _nomi_verificati(serie)
    chiavi = {catalogo.chiave(n) for n in (*nomi, *alias) if n}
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
            if data == "manuale":
                for nome in nomi:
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


def nome_serie(voce_jf):
    """Il nome della serie come nella Libreria: la cartella del file, se no il nome che usa Jellyfin."""
    from core import identificazioni
    storico = identificazioni.storico_percorso(voce_jf.get("percorso"), "serie")
    if storico:
        return storico
    m = RE_CARTELLA.search(voce_jf.get("percorso") or "")
    return m.group(1) if m else voce_jf.get("serie") or ""


DA_MANO = ("manuale", "telefono")   # protetti finché Jellyfin non conferma positivamente


def rifletti(voci, visto=True, poi=None):
    """Dopo un «visto» / «non visto» a mano: lo porta anche su Jellyfin, in sottofondo (non fa aspettare niente).
    voci: [{"tipo": "episodio", "serie", "stagione", "episodio"} | {"tipo": "film", "titolo", "anno"}]"""
    voci = list(voci)
    if not voci:
        return
    contesto = profili.contesto_attivo()

    def lavora():
        try:
            from core import streaming
            aggiornati = streaming.rifletti_visto(voci, visto, contesto=contesto, verifica_locale=True)
            if aggiornati and poi is not None and contesto == profili.contesto_attivo():
                poi()
        except Exception:
            logging.exception("visti → Jellyfin")
    threading.Thread(target=lavora, daemon=True, name="visti-jellyfin").start()


def _iniziato_di_nuovo(voce, data):
    """Jellyfin toglie il «visto» quando ricominci un video, lasciando la data nuova: non è una smentita."""
    visione = _istante(voce.get("ultima_visione"))
    if visione is None:
        return False
    nota = _istante(data)
    if nota is None:   # storico con il solo giorno: conta dalla fine di quel giorno
        try:
            nota = (datetime.fromisoformat(str(data)[:10]) + timedelta(days=1)).timestamp()
        except ValueError:
            return False
    return visione > nota


def _titolo_conflitto(voce, nome=None):
    """Quanto basta per mostrare la voce e ritrovarla in Jellyfin."""
    if voce["tipo"] == "film":
        return {k: voce.get(k) for k in ("tipo", "titolo", "anno", "percorso")}
    return {"tipo": "episodio", "serie": nome, "stagione": voce["stagione"], "episodio": voce["episodio"],
            "percorso": voce.get("percorso")}


def nome_voce(voce):
    if voce.get("tipo") == "film":
        return f"{voce.get('titolo') or ''} ({voce['anno']})" if voce.get("anno") else voce.get("titolo") or ""
    return f"{voce.get('serie') or ''} S{int(voce['stagione']):02d}E{int(voce['episodio']):02d}"


def in_corso_di_nuovo(d, nome, st=None, ep=None):
    """True se stai riguardando il titolo: resta «visto», ma non è il momento di cancellarlo."""
    rivisti, k = d.get("rivisti") or {}, catalogo.chiave(nome)
    if st is None:
        return k in (rivisti.get("film") or [])
    return _ep(st, ep) in (rivisti.get("serie") or {}).get(k, [])


def _film_sostituiti():
    """Percorsi dei film che la Raccolta ha cambiato con una copia migliore. Jellyfin può vederli come film nuovi,
    mai guardati: non è una smentita. Letto senza il blocco della Raccolta, che si scrive in modo atomico."""
    from core import raccolta
    try:
        with open(raccolta._file_stato(), encoding="utf-8") as f:
            storico = json.load(f).get("storico") or []
        return {os.path.normcase(os.path.abspath(o["a"])) for o in storico if o.get("sostituito") and o.get("a")}
    except (OSError, ValueError, AttributeError, TypeError):
        return set()


def _chiave_ripresa(v):
    if v.get("tipo") == "episodio":
        return "episodio", catalogo.chiave(nome_serie(v)), v.get("stagione"), v.get("episodio")
    return "film", catalogo.chiave(v.get("titolo") or "")


def _tolti_da_jellyfin(d, attivita, indice=None):
    """Toglie i visti che Jellyfin ora segna «da vedere» (li hai tolti dalla TV o dal telefono).
    Solo quelli arrivati da Jellyfin: quelli segnati a mano restano. Restituisce quanti ne ha tolti."""
    from core import identificazioni
    if indice is None:
        indice = identificazioni.indice_gruppi_serie()
    tolti = 0
    # A revisioned completion survives an undated negative inventory. Jellyfin
    # does not supply an authoritative unwatch event with this snapshot.
    protetto = bool(_revisione_storico(d))
    visti_jellyfin, film_visti = set(), set()
    for voce in attivita.get("visti", []):
        if voce["tipo"] == "episodio" and voce.get("stagione") is not None and voce.get("episodio") is not None:
            nome, _ = _nomi_verificati(nome_serie(voce), indice)
            visti_jellyfin.add((catalogo.chiave(nome), voce["stagione"], voce["episodio"]))
        elif voce["tipo"] == "film":
            film_visti.add(catalogo.chiave(voce["titolo"]))
    # Solo un inventario completo dei non visti descrive la situazione attuale; senza, si tiene quella nota.
    completo = attivita.get("non_visti") is not None
    conflitti, rivisti_film, rivisti_serie = [], set(), {}
    if not completo:
        prima = d.get("rivisti") or {}
        rivisti_film = {k for k in prima.get("film") or [] if k not in film_visti}
        confermati = {(k, _ep(st, ep)) for k, st, ep in visti_jellyfin}
        rivisti_serie = {k: {e for e in eps if (k, e) not in confermati} for k, eps in (prima.get("serie") or {}).items()}
        conflitti = d.get("conflitti_inventario") or []
    # «Segna da vedere» in Jellyfin azzera anche il punto di ripresa: un titolo non visto ma a metà è un archivio
    # tornato indietro o una nuova visione, mai la prova che il visto confermato fosse sbagliato.
    a_meta = {_chiave_ripresa(v) for v in [*(attivita.get("continua") or []), *(attivita.get("non_visti") or [])]
              if v.get("posizione_s") or v.get("percentuale")}
    for v in attivita.get("non_visti") or []:
        if v["tipo"] == "episodio" and v.get("stagione") is not None and v.get("episodio") is not None:
            nome = nome_serie(v)
            principale, nomi = _nomi_verificati(nome, indice)
            if (catalogo.chiave(principale), v["stagione"], v["episodio"]) in visti_jellyfin:
                continue
            e = _ep(v["stagione"], v["episodio"])
            for chiave in {catalogo.chiave(n) for n in nomi}:
                voce = d["serie"].get(chiave)
                if voce and e in voce["episodi"] and voce["episodi"][e] not in DA_MANO:
                    if _iniziato_di_nuovo(v, voce["episodi"][e]):
                        rivisti_serie.setdefault(chiave, set()).add(e)
                    elif protetto:
                        d["conflitto_inventario"] = True
                        riga = _titolo_conflitto(v, principale)
                        if riga not in conflitti:
                            conflitti.append(riga)
                    elif _chiave_ripresa(v) in a_meta:
                        continue
                    elif _istante(v.get("ultima_visione")) is None:   # con una data vecchia è un ripristino, non un «da vedere»
                        del voce["episodi"][e]
                        tolti += 1
        elif v["tipo"] == "film":
            k = catalogo.chiave(v["titolo"])
            if k not in film_visti and k in d["film"] and d["film"][k].get("data") not in DA_MANO:
                if (_istante(v.get("ultima_visione")) is None and v.get("percorso")
                        and os.path.normcase(os.path.abspath(v["percorso"])) in _film_sostituiti()):
                    continue
                anno_storico = d["film"][k].get("anno")
                anno_inventario = v.get("anno")
                if anno_storico is not None and (
                        anno_inventario is None or str(anno_storico) != str(anno_inventario)):
                    continue
                if _iniziato_di_nuovo(v, d["film"][k].get("data")):
                    rivisti_film.add(k)
                elif protetto:
                    d["conflitto_inventario"] = True
                    riga = _titolo_conflitto(v)
                    if riga not in conflitti:
                        conflitti.append(riga)
                elif _chiave_ripresa(v) in a_meta:
                    continue
                elif _istante(v.get("ultima_visione")) is None:
                    del d["film"][k]
                    tolti += 1
    rivisti = {"film": sorted(rivisti_film), "serie": {k: sorted(v) for k, v in sorted(rivisti_serie.items()) if v}}
    for campo, valore in (("rivisti", rivisti if rivisti["film"] or rivisti["serie"] else None),
                          ("conflitti_inventario", conflitti)):
        if valore:
            d[campo] = valore
        else:
            d.pop(campo, None)
    return tolti


def _istante(valore):
    if not isinstance(valore, str) or "T" not in valore:
        return None
    try:
        data = datetime.fromisoformat(valore.replace("Z", "+00:00"))
        return data.timestamp() if data.tzinfo is not None else None
    except (ValueError, OverflowError, OSError):
        return None


def _data_reset_legacy(d):
    """Stabilisce un limite conservativo per i reset senza orario.
    Non presume che una visione antecedente a questo limite sia nuova."""
    mancanti = [(k, e) for k, episodi in d.get("tolti", {}).items()
                for e in episodi if e not in d.get("tolti_quando", {}).get(k, {})]
    if not mancanti:
        return False
    adesso = datetime.now(timezone.utc).isoformat()
    quando = d.setdefault("tolti_quando", {})
    for k, e in mancanti:
        quando.setdefault(k, {})[e] = adesso
    return True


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


def _sblocca_rivisto(d, nomi, e, voce):
    """Un reset datato si supera solo con una visione successiva confermata da Jellyfin."""
    ammesso, bloccati = _verifica_reset(d, nomi, e, voce)
    if not ammesso:
        return False, False
    quando = d.get("tolti_quando", {})
    for k in bloccati:
        d["tolti"][k].remove(e)
        quando.get(k, {}).pop(e, None)
    return True, bool(bloccati)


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
    «storico»: i titoli restano visti e la funzione li restituisce, da segnare anche in Jellyfin.
    «jellyfin»: si tolgono dai visti come un «non visto» fatto a mano, con la data."""
    if scelta not in ("storico", "jellyfin"):
        raise ValueError("Scelta non valida.")
    with profili.mantieni_attivo(), _blocco:
        d = carica(rigorosa=True)
        if contesto != profili.contesto_attivo():
            raise ValueError("Profilo cambiato: ripetere la verifica.")
        voci = list(d.get("conflitti_inventario") or [])
        if revisione != _revisione_storico(d) or not d.get("conflitto_inventario") or not voci:
            raise ValueError("Storico cambiato: ripetere la verifica.")
        if scelta == "jellyfin":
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


def ripresa_ammessa(voce, d=None):
    """Una ripresa precedente al reset non deve riapparire o diventare un visto."""
    st, ep = voce.get("stagione"), voce.get("episodio")
    if d is None:
        d = carica(rigorosa=True)
    if _revisione_storico(d):
        if voce.get("tipo") == "film":
            k = catalogo.chiave(voce.get("titolo") or "")
            reset = d.get("reset_film", {}).get(k)
            film = d["film"].get(k)
            for record, campo in ((reset, "quando"), (film, "data")):
                if record is None:
                    continue
                if record.get("anno") is None or voce.get("anno") is None:
                    # Identità non dimostrata: non riproporre una ripresa potenzialmente obsoleta.
                    return False
                if str(record["anno"]) != str(voce["anno"]):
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
                date = [x for x in date if x is not None]
                visione = _istante(voce.get("ultima_visione"))
                if not date or visione is None or not all(_istante(x) is not None and visione > _istante(x) for x in date):
                    return False
    if voce.get("tipo") != "episodio" or type(st) is not int or type(ep) is not int:
        return True
    if not d.get("tolti"):
        return True
    _, nomi = _nomi_verificati(nome_serie(voce))
    return _verifica_reset(d, nomi, _ep(st, ep), voce)[0]


def attivita_profilo(attivita):
    """Esclude le risposte memorizzate di un precedente contesto del profilo."""
    if attivita is None:
        return None
    contesto = attivita.get("_contesto_profilo")
    return attivita if contesto is None or contesto == profili.contesto_attivo() else None


def voci_continua(attivita, d=None):
    """Le riprese reali precedono i prossimi episodi di serie già iniziate."""
    if d is None:
        d = carica()
    attivita = attivita_profilo(attivita) or {}
    # Una voce Resume senza posizione né percentuale non è una riproduzione
    # interrotta. Jellyfin può restituirla dopo una marcatura o una scansione.
    riprese = [voce for voce in attivita.get("continua") or []
               if ("posizione_s" not in voce or (voce.get("posizione_s") or 0) > 0)
               and ripresa_ammessa(voce, d)]
    for voce in attivita.get("prossimi") or []:
        if voce.get("tipo") != "episodio":
            continue
        st, ep = voce.get("stagione"), voce.get("episodio")
        if type(st) is not int or type(ep) is not int:
            continue
        # NextUp può proporre S01E01 anche senza una riproduzione effettiva.
        # Una visione precedente confermata distingue una serie già iniziata.
        gia = episodi_visti(d, nome_serie(voce))
        if (st, ep) not in gia and any(st_visto > 0 and (st_visto, ep_visto) < (st, ep)
                                       for st_visto, ep_visto in gia):
            riprese.append(voce)
    return riprese


def unisci_jellyfin(attivita, *, profilo_id=None, valida=None):
    """Allinea visti.json a Jellyfin: aggiunge quello che Jellyfin segna come visto e toglie quello che non lo è
    più. Restituisce quanti episodi/film sono nuovi."""
    with profili.mantieni_attivo(), _blocco:
        if not attivita:
            return 0
        if profilo_id is not None and (valida is None or not valida()):
            return 0
        contesto = attivita.get("_contesto_profilo")
        if contesto is not None and contesto != profili.contesto_attivo():
            return 0
        from core import identificazioni
        _ricorda_nomi_jellyfin([*(attivita.get("visti") or []), *(attivita.get("non_visti") or [])])
        indice = identificazioni.indice_gruppi_serie()
        d = carica(rigorosa=True) if profilo_id is None else carica(profilo_id)
        migrati = _data_reset_legacy(d)
        nuovi = 0
        sbloccati = False
        confermati = False
        for v in attivita.get("visti", []):
            data_visione = (v.get("ultima_visione") if _revisione_storico(d) and _istante(v.get("ultima_visione")) is not None else v.get("data")) or "jellyfin"
            if v["tipo"] == "episodio" and v.get("stagione") is not None and v.get("episodio") is not None:
                serie = nome_serie(v)
                k, e = catalogo.chiave(serie), _ep(v["stagione"], v["episodio"])
                _, nomi = _nomi_verificati(serie, indice)
                ammesso, sbloccato = _sblocca_rivisto(d, nomi, e, v)
                if not ammesso:
                    continue
                sbloccati = sbloccati or sbloccato
                voce = d["serie"].setdefault(k, {"nome": serie, "episodi": {}})
                if e not in voce["episodi"]:
                    voce["episodi"][e] = data_visione
                    nuovi += 1
                elif sbloccato:
                    nuovi += 1
                for chiave in {catalogo.chiave(n) for n in nomi}:
                    nota = (d["serie"].get(chiave) or {}).get("episodi", {})
                    if nota.get(e) in DA_MANO:
                        nota[e] = data_visione
                        confermati = True
            elif v["tipo"] == "film":
                k = catalogo.chiave(v["titolo"])
                reset = d.get("reset_film", {}).get(k)
                if reset is not None:
                    visione = _istante(v.get("ultima_visione"))
                    soglia = _istante(reset.get("quando"))
                    if (visione is None or soglia is None or visione <= soglia
                            or reset.get("anno") is None or v.get("anno") is None
                            or str(reset["anno"]) != str(v["anno"])):
                        continue
                    del d["reset_film"][k]
                    sbloccati = True
                if k not in d["film"]:
                    d["film"][k] = {"nome": v["titolo"], "anno": v.get("anno"), "data": data_visione}
                    nuovi += 1
                elif d["film"][k].get("data") in DA_MANO:
                    d["film"][k]["data"] = data_visione
                    confermati = True
        situazione = lambda: json.dumps([d.get(k) for k in ("conflitto_inventario", "conflitti_inventario", "rivisti")])
        situazione_prima = situazione()
        tolti = _tolti_da_jellyfin(d, attivita, indice)
        if nuovi or tolti or sbloccati or migrati or confermati or situazione() != situazione_prima:   # niente scritture sul disco se non è cambiato niente
            if profilo_id is None:
                salva(d)
            elif valida():
                salva(d, profilo_id)
            else:
                return 0
        return nuovi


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


_nomi_jellyfin = {}   # chiave del nome del file in due lingue -> titolo che Jellyfin dà proprio a quel file


def _ricorda_nomi_jellyfin(voci):
    """TMDB può non rispondere, ma Jellyfin ha già riconosciuto lo stesso file: vale solo con percorso, anno e una
    delle due metà del nome uguali."""
    from core import tmdb
    for v in voci:
        if v.get("tipo") != "film" or not v.get("percorso") or not v.get("titolo"):
            continue
        a = catalogo.analizza(os.path.basename(str(v["percorso"]).replace("\\", "/")))
        file, ufficiale = catalogo.chiave(a.get("titolo") or ""), catalogo.chiave(v["titolo"])
        if (a.get("tipo") == "film" and file != ufficiale and a.get("anno") and str(a["anno"]) == str(v.get("anno"))
                and ufficiale in {catalogo.chiave(x) for x in tmdb.RE_DUE_TITOLI.split(a["titolo"])}):
            _nomi_jellyfin[file] = ufficiale


def chiavi_film(titolo):
    k = catalogo.chiave(titolo)
    return {k} | _nomi_doppi.get(k, set()) | ({_nomi_jellyfin[k]} if k in _nomi_jellyfin else set())


def film_visto(d, titolo):
    return any(k in d["film"] for k in chiavi_film(titolo))


def segna_film(titolo, visto=True, anno=None, *, data="manuale"):
    with profili.mantieni_attivo(), _blocco:
        d = carica(rigorosa=True)
        k = catalogo.chiave(titolo)
        precedente = d["film"].get(k)
        if precedente and anno is not None and precedente.get("anno") is not None and str(anno) != str(precedente["anno"]):
            raise ValueError("Identità film ambigua.")
        if visto:
            d["film"][k] = {"nome": titolo, "anno": anno, "data": data}
            d.get("reset_film", {}).pop(k, None)
        else:
            d.setdefault("reset_film", {})[k] = {"anno": anno if anno is not None else (precedente or {}).get("anno"),
                                  "quando": datetime.now(timezone.utc).isoformat()}
            for nome in chiavi_film(titolo):
                d["film"].pop(nome, None)
        salva(d)


def togli_da_jellyfin(percorso, serie, st, ep):
    """Toglie un episodio dai visti (era stato segnato da Jellyfin per sbaglio, per esempio mentre dormivi).
    A differenza del «togli» a mano, non impedisce di risegnarlo quando lo guarderai davvero."""
    with profili.mantieni_attivo(), _blocco:
        d = carica(rigorosa=True)
        for nome in {nome_serie({"percorso": percorso, "serie": serie}), serie}:
            voce = d["serie"].get(catalogo.chiave(nome))
            if voce:
                voce.get("episodi", {}).pop(_ep(st, ep), None)
        salva(d)
