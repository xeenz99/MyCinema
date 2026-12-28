"""Punti di ripresa di MyCinema: li scrivono tutti i player (telefono, TV, PC, pagina web).

Un registro per profilo, sul PC. Ogni titolo ha una voce sola e vale sempre la visione più recente, da qualunque
dispositivo arrivi: un telefono rimasto senza rete manda più tardi quello che ha visto, con l'ora in cui l'ha visto.
"""
import logging
import secrets
import os
import threading
import time
from datetime import datetime, timezone

from core import catalogo, percorsi_profili, profili, registri, riprese_recupero, visioni

FINITO = 0.9          # prima di questa parte il titolo non è mai visto
CREDITI = 600         # in un film lungo il 90% cade ben prima della fine: senza titoli di coda conosciuti bastano gli ultimi 10 minuti
MINIMO = 10           # secondi: con meno il video è stato solo aperto
SOGLIA_HOME_FILM = 120
SOGLIA_HOME_EPISODIO = 60
ATTESA_FALLBACK_NATIVO = 35  # native progress normally arrives every 10 s; tolerate delayed acknowledgements
MASSIMO = 400         # voci tenute: le più recenti
_blocco = threading.RLock()
_vivi = {}            # dispositivo -> quando si è fatto sentire e quando stava riproducendo
_revisione = 0
_letto = (None, None, {}, {}, {})      # path, signature, points, hidden Home, series reset times
_elenco = (None, None)         # firma del registro, «Continua a guardare» già pronto


def _file():
    return percorsi_profili.percorso_personale("riprese.json")


def _firma(percorso):
    try:
        st = os.stat(percorso)
        return st.st_mtime_ns, st.st_size, _revisione
    except OSError:
        return None


def _config_recupero(dati):
    """Use an existing backup directory; never create a new destination on a player ping."""
    from core import android, backup
    try:
        base = backup.destinazione()
    except RuntimeError as exc:
        # Unreadable profile preferences must not make Home or playback reads fail.
        # Do not mistake the failed lookup for an unconfigured backup on writes.
        raise registri.Illeggibile("Resume backup configuration unavailable") from exc
    if not base or not os.path.isdir(base):
        return None
    base = os.path.realpath(base)
    radice = os.path.realpath(android.cartella_dati())
    if backup._percorsi_sovrapposti(base, radice):
        return None
    scope = _identita_recupero(radice)
    if scope is None:
        return None
    server, profilo = scope
    percorso = os.path.join(base, "storico-persistente", profilo, "riprese-" + server + ".json")
    reale = os.path.realpath(percorso)
    try:
        dentro = os.path.normcase(os.path.commonpath([base, reale])) == os.path.normcase(base)
    except ValueError:
        dentro = False
    if not dentro or backup._percorsi_sovrapposti(reale, radice):
        return None
    return percorso, server, profilo


def _identita_recupero(radice):
    import hashlib
    # MachineGuid survives Windows restore points. Hash locally with the data
    # root; never expose or transmit the raw Windows identifier.
    if os.name != "nt":
        return None
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography",
                            0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as chiave:
            identita = winreg.QueryValueEx(chiave, "MachineGuid")[0]
    except OSError:
        return None
    if not isinstance(identita, str) or not identita:
        return None
    server = hashlib.sha256((identita + "|" + os.path.normcase(radice)).encode("utf-8")).hexdigest()
    return server, profili.id_attivo()


def ambito_recupero(contesto=None):
    """Discover the active opaque scope; never relabel a playback from an earlier profile."""
    from core import android
    with profili.mantieni_attivo(), _blocco:
        if contesto is not None and contesto != profili.contesto_attivo():
            return None
        scope = _identita_recupero(os.path.realpath(android.cartella_dati()))
        return riprese_recupero.ambito(*scope) if scope is not None else None


def _sincronizza_recupero(percorso, dati, modifica):
    try:
        config = _config_recupero(dati)
        if config is None:
            if riprese_recupero.CHIAVE_RECUPERO in dati:
                raise riprese_recupero.ConflittoRiprese("Independent resume backup unavailable")
            return dati
        return riprese_recupero.riconcilia_registro(percorso, dati, *config, attiva=modifica)
    except (OSError, riprese_recupero.ConflittoRiprese) as exc:
        # Keep playback reads available, but don't acknowledge an unprotected update
        # on an enrolled/conflicting registry. The normal client retry queue remains.
        raise registri.Illeggibile("Resume recovery not available") from exc


def _carica(modifica=False):
    """Copia delle voci. La Home chiede le riprese una volta per serie: il file si rilegge solo se è cambiato.

    [modifica]: poi si salva. Se il file è occupato si alza OSError: il dispositivo tiene il suo punto e lo rimanda."""
    global _letto
    percorso = _file()
    firma = _firma(percorso)
    if modifica or _letto[0] != percorso or _letto[1] != firma or firma is None:
        try:
            dati = registri.per_modificare(percorso, dict)
            dati = _sincronizza_recupero(percorso, dati, modifica)
            firma = _firma(percorso)
            _letto = (percorso, firma, _voci(dati), _nascoste(dati), _reset_serie(dati))
        except registri.Illeggibile:
            if modifica:
                raise
            dati = registri.leggi(percorso, dict)
            try:
                reset = _reset_serie(dati)
            except registri.Illeggibile:
                reset = {}
            _letto = (percorso, None, _voci(dati), _nascoste(dati), reset)
            return dict(_letto[2])
    return dict(_letto[2])


def _voci(d):
    voci = d.get("voci")
    return {k: v for k, v in voci.items() if isinstance(v, dict) and isinstance(v.get("quando"), (int, float))} if isinstance(voci, dict) else {}


def _nascoste(d):
    dati = d.get("nascoste_home")
    return {k: v for k, v in dati.items()
            if isinstance(v, dict) and isinstance(v.get("id"), str)
            and type(v.get("quando")) in (float, int)} if isinstance(dati, dict) else {}


def _nascoste_correnti():
    return dict(_letto[3]) if _letto[0] == _file() and _letto[1] == _firma(_file()) else {}


def _reset_serie(d):
    dati = d.get("reset_serie", {})
    if not isinstance(dati, dict) or any(
            not isinstance(k, str) or not k.rpartition("|")[0] or k.rpartition("|")[2] not in ("speciali", "regolari")
            or type(v) not in (int, float) or not 0 < v <= 253402300799 for k, v in dati.items()):
        raise registri.Illeggibile("Invalid series reset times")
    return dati


def _reset_correnti():
    return dict(_letto[4]) if len(_letto) > 4 and _letto[0] == _file() and _letto[1] == _firma(_file()) else {}


def _chiave_reset_serie(serie, st):
    return f"{catalogo.chiave(serie)}|{'speciali' if st == 0 else 'regolari'}"


def _salva(voci, nascoste=None, reset=None):
    if nascoste is None:
        nascoste = _nascoste_correnti()
    if reset is None:
        reset = _reset_correnti()
    percorso = _file()
    dati = {"versione": 1, "voci": voci, **({"nascoste_home": nascoste} if nascoste else {}),
            **({"reset_serie": reset} if reset else {})}
    prima = registri.per_modificare(percorso, dict)
    if riprese_recupero.CHIAVE_RECUPERO not in prima:
        registri.scrivi(percorso, dati)
        return
    try:
        config = _config_recupero(prima)
        if config is None or _letto[0] != percorso or _letto[1] != _firma(percorso):
            raise riprese_recupero.ConflittoRiprese("Resume baseline changed or unavailable")
        riprese_recupero.pubblica_registro(percorso, prima, dati, *config)
    except (OSError, riprese_recupero.ConflittoRiprese) as exc:
        raise registri.Illeggibile("Resume recovery not available") from exc


def segna_reset_serie(serie, st):
    """One persistent timestamp per series/specials scope, not hundreds of synthetic points."""
    global _revisione
    with profili.mantieni_attivo(), _blocco:
        registro = _carica(True)
        reset = _reset_correnti()
        reset[_chiave_reset_serie(serie, st)] = time.time()
        _salva(registro, reset=reset)
        _revisione += 1


def _alias_reset_serie():
    """Only unambiguous aliases belonging to a verified TMDB group."""
    from core import identificazioni
    # A legacy verified group can contain more than one premiere year, or an
    # undated alias. Partition before normalization, as the watched registry does.
    gruppi = []
    for v in identificazioni.gruppi_serie().values():
        edizioni = {}
        for nome in v["nomi"]:
            if nome:
                edizioni.setdefault(catalogo.anno_serie(nome), set()).add(catalogo.chiave(nome))
        gruppi.extend(edizioni.values())
    occorrenze = {}
    for gruppo in gruppi:
        for nome in gruppo:
            occorrenze[nome] = occorrenze.get(nome, 0) + 1
    indice = {}
    for gruppo in gruppi:
        univoci = frozenset(n for n in gruppo if n and occorrenze[n] == 1)
        for nome in univoci:
            indice[nome] = univoci
    return indice


def separa_reset_serie(voci):
    """Discard playback preceding a manual series selection, even for an unknown episode."""
    with profili.mantieni_attivo(), _blocco:
        _carica(True)
        reset = _reset_correnti()
        if not reset:
            return voci, []
        valide, obsolete = [], []
        alias = _alias_reset_serie() if any(v.get("tipo") == "episodio" for v in voci) else {}
        soglie = {}
        for v in voci:
            soglia = None
            if v.get("tipo") == "episodio":
                nome = catalogo.chiave(v["serie"])
                scope = v["stagione"] == 0
                k = nome, scope
                if k not in soglie:
                    nomi = alias.get(nome, (nome,))
                    suffisso = "speciali" if scope else "regolari"
                    soglie[k] = max((reset.get(f"{n}|{suffisso}", 0) for n in nomi), default=0)
                soglia = soglie[k]
            if soglia and v["quando"] <= soglia:
                obsolete.append((v, soglia))
            else:
                valide.append(v)
        return valide, obsolete


def nascondi_home(voce, annulla=None):
    """Solo visibilità della Home; l'ID rende innocuo un annullamento ormai superato."""
    global _revisione
    with profili.mantieni_attivo(), _blocco:
        registro = _carica(True)
        nascoste = _nascoste_correnti()
        k = chiave(voce)
        if annulla is not None:
            if nascoste.get(k, {}).get("id") != annulla:
                return {"ok": False}
            nascoste.pop(k)
            risposta = {"ok": True}
        else:
            id_azione = secrets.token_hex(12)
            nascoste[k] = {"id": id_azione, "quando": time.time(), "secondi": 0}
            if len(nascoste) > MASSIMO:
                nascoste = dict(sorted(nascoste.items(), key=lambda x: -x[1]["quando"])[:MASSIMO])
            risposta = {"ok": True, "annulla": id_azione}
        _salva(registro, nascoste)
        _revisione += 1
        return risposta


def chiave(voce):
    if voce.get("tipo") == "episodio":
        return f"episodio|{catalogo.chiave(voce['serie'])}|{voce['stagione']}|{voce['episodio']}"
    return f"film|{catalogo.chiave(voce['titolo'])}|{voce.get('anno') or ''}"


def soglia(durata, coda=0):
    """Da che secondo il titolo è finito: dai titoli di coda, se si conoscono."""
    return max(durata * FINITO, coda if coda < durata else 0) if coda else max(durata * FINITO, durata - CREDITI)


def soglia_home(voce):
    return SOGLIA_HOME_EPISODIO if voce.get("tipo") == "episodio" else SOGLIA_HOME_FILM


def ammessa_home(voce):
    """I vecchi punti e i prossimi episodi restano visibili; la soglia riguarda le nuove visioni."""
    return _contatore_home(voce, soglia_home(voce)) >= soglia_home(voce)


def _contatore_home(voce, predefinito):
    valore = voce.get("secondi_home", predefinito)
    return min(soglia_home(voce), max(0, valore)) if type(valore) in (int, float) else predefinito


def _secondi_home(prima, dopo):
    """Stima conservativa dai ping esistenti, indipendente dal punto di ripresa e dalle statistiche."""
    limite = soglia_home(dopo)
    if dopo["finito"] or (dopo["dispositivo"] in visioni.SENZA_VISIONE and not dopo["posizione_s"]):
        return 0
    if dopo["dispositivo"] in visioni.SENZA_VISIONE:
        return limite  # punto scelto esplicitamente, ad esempio dopo il timer sonno
    if not prima or prima.get("finito"):
        return 0
    base = _contatore_home(prima, limite if (prima.get("posizione_s") or 0) >= MINIMO else 0)
    if (prima.get("dispositivo") != dopo["dispositivo"]
            or bool(prima.get("fallback_nativo")) != bool(dopo.get("fallback_nativo"))):
        return base
    return min(limite, round(base + _tempo_osservato(prima, dopo), 1))


def _tempo_osservato(prima, dopo):
    if (not prima or prima.get("finito") or prima.get("dispositivo") != dopo["dispositivo"]
            or bool(prima.get("fallback_nativo")) != bool(dopo.get("fallback_nativo"))
            or dopo["dispositivo"] in visioni.SENZA_VISIONE):
        return 0
    passati = dopo["quando"] - prima["quando"]
    fatti = dopo["posizione_s"] - (prima.get("posizione_s") or 0)
    return min(fatti, passati) if 0 < passati <= 60 and 0 < fatti <= passati * 2.1 + 6 else 0


def registra(voci, dispositivo="", *, ripristino=False, fallback_nativo=False):
    """voci: identità del titolo più posizione_s, durata_s e quando (secondi, orologio del PC).

    Ritorna quelle accettate: una visione più vecchia di quella già nota non cambia niente."""
    global _revisione
    accettate, guardati, ora = [], [], time.time()
    with profili.mantieni_attivo(), _blocco:
        registro = _carica(True)
        nascoste = _nascoste_correnti()
        try:
            dati_attuali = registri.per_modificare(_file(), dict)
            if riprese_recupero.CHIAVE_RECUPERO not in dati_attuali:
                visioni.recupera(list(registro.values()))
        except Exception:
            logging.exception("visioni: vecchi punti non recuperati")
        for v in voci:
            k = chiave(v)
            prima = registro.get(k)
            # A native conversion ping must not replace a recent real player report.
            # Check under the same lock as publication to avoid races with /api/posizioni.
            if (fallback_nativo and prima and not prima.get("fallback_nativo")
                    and 0 <= v["quando"] - prima["quando"] <= ATTESA_FALLBACK_NATIVO):
                continue
            # Un'ora nel futuro viene da quando l'orologio del PC era sbagliato: non deve bloccare i punti veri.
            if prima and v["quando"] <= prima["quando"] <= ora + 60:
                continue
            durata = float(v.get("durata_s") or 0)
            # Decide il PC, uguale per tutti: un'app di prima dice «finito» anche a un quarto d'ora dalla fine.
            finito = v["posizione_s"] >= soglia(durata, v.get("coda_s") or 0) if durata > 0 else bool(v.get("finito"))
            registro[k] = dict({c: v.get(c) for c in ("tipo", "titolo", "anno", "serie", "stagione", "episodio", "percorso")},
                               posizione_s=round(float(v["posizione_s"]), 1), durata_s=round(durata, 1), quando=v["quando"],
                               dispositivo=str(dispositivo)[:60], finito=finito)
            if fallback_nativo:
                registro[k]["fallback_nativo"] = True
            registro[k]["secondi_home"] = (_contatore_home(v, soglia_home(v)) if ripristino
                                          else _secondi_home(prima, registro[k]))
            nascosta = nascoste.get(k)
            if nascosta and not ripristino and v["quando"] > nascosta["quando"]:
                if finito or (dispositivo == "a mano" and not v["posizione_s"]):
                    nascoste.pop(k)
                elif prima and prima["quando"] >= nascosta["quando"]:
                    secondi = nascosta.get("secondi", 0)
                    secondi = secondi if type(secondi) in (float, int) else 0
                    secondi += _tempo_osservato(prima, registro[k])
                    if secondi >= soglia_home(v):
                        nascoste.pop(k)
                    else:
                        nascoste[k] = dict(nascosta, secondi=secondi)
            accettate.append(registro[k])
            if (dispositivo not in visioni.SENZA_VISIONE
                    and (not prima or bool(prima.get("fallback_nativo")) == bool(fallback_nativo))):
                guardati.append((registro[k], visioni.da_avanzamento(prima, registro[k], ora)))
        if accettate:
            if len(registro) > MASSIMO:
                registro = dict(sorted(registro.items(), key=lambda x: -x[1]["quando"])[:MASSIMO])
            _salva(registro, nascoste)
            _revisione += 1
        for voce, secondi in guardati:
            try:
                visioni.aggiungi(voce, secondi, voce["quando"], voce["dispositivo"], subito=voce["finito"])
            except Exception:   # lo storico non deve mai far perdere un punto di ripresa
                logging.exception("visioni: non annotata")
    return accettate


def indietro(voce, adesso=None):
    """Quanti secondi tornare indietro riprendendo: niente dopo una pausa breve, di più se è passato del tempo."""
    v = di(voce)
    fermo = (time.time() if adesso is None else adesso) - v["quando"] if v else 0
    return 0 if fermo < 300 else 5 if fermo < 3600 else 10 if fermo < 86400 else 20


def di(voce):
    with profili.mantieni_attivo(), _blocco:   # sempre prima il profilo: al contrario due richieste insieme fermano il server
        return _carica().get(chiave(voce))


def tutte(*, rigorosa=False):
    with profili.mantieni_attivo(), _blocco:
        return _carica(rigorosa)


def ricevuta_recupero():
    """Opaque scope and revision for a versioned registry, not a recovery authorization.

    Called while the profile transaction is held. Do not expose the machine
    identity, profile ID, paths or private full-registry data to the client.
    """
    with profili.mantieni_attivo(), _blocco:
        dati = registri.leggi(_file(), dict, rigorosa=True)
        if riprese_recupero.CHIAVE_RECUPERO not in dati:
            return None
        intestazione = dati[riprese_recupero.CHIAVE_RECUPERO]
        try:
            if not isinstance(intestazione, dict):
                raise riprese_recupero.ConflittoRiprese("Invalid recovery header")
            copia = riprese_recupero.dal_registro(dati, intestazione.get("server"), profili.id_attivo())
            return riprese_recupero.ricevuta(copia)
        except riprese_recupero.ConflittoRiprese as exc:
            raise registri.Illeggibile("Resume recovery receipt unavailable") from exc


def pacchetto_recupero():
    """The complete registry, encrypted by Windows for this account: a device can only keep it. None if not available."""
    from core.sottotitoli import _dpapi
    with profili.mantieni_attivo(), _blocco:
        try:
            dati = registri.leggi(_file(), dict, rigorosa=True)
            intestazione = dati.get(riprese_recupero.CHIAVE_RECUPERO)
            if not isinstance(intestazione, dict):
                return None
            copia = riprese_recupero.dal_registro(dati, intestazione.get("server"), profili.id_attivo())
            return riprese_recupero.pacchetto(copia, _dpapi)
        except (OSError, AttributeError, riprese_recupero.ConflittoRiprese):
            logging.exception("copia delle riprese per i dispositivi non preparata")
            return None


def ripristina_pacchetto(testo):
    """After Windows went back: take the newer points from the copy a paired device kept.

    True if the PC now holds them, also when it already did. It never counts as viewing: finished titles get
    back their mark, but no history, and deleting them will always need a yes."""
    global _revisione, _letto
    from core.sottotitoli import _dpapi
    with profili.mantieni_attivo(), _blocco:
        try:
            _carica(True)   # both copies of the PC agree before comparing
            percorso = _file()
            prima = registri.leggi(percorso, dict, rigorosa=True)
            config = _config_recupero(prima)
            if config is None:
                return False
            indipendente, server, profilo = config
            pc = riprese_recupero.dal_registro(prima, server, profilo)
            altra = riprese_recupero.apri_pacchetto(testo, server, profilo, lambda d: _dpapi(d, cifra=False))
            if pc is None or pc != riprese_recupero.leggi(indipendente, server, profilo):
                return False
            alias = _alias_reset_serie()

            def superata(v, reset):
                if v["tipo"] != "episodio":
                    return False
                nome, scope = catalogo.chiave(v["serie"]), "speciali" if v["stagione"] == 0 else "regolari"
                return v["quando"] <= max((reset.get(f"{n}|{scope}", 0) for n in alias.get(nome, (nome,))), default=0)
            nuova = riprese_recupero.unisci(pc, altra, server, profilo, time.time(), superata)
            if nuova is not None:
                registri.scrivi(percorso + ".prima-del-recupero", prima)   # one only, the last
                riprese_recupero.salva(indipendente, nuova, server, profilo, attesa=pc)
                registri.scrivi(percorso, riprese_recupero.nel_registro(nuova))
        except (OSError, AttributeError, KeyError, TypeError, riprese_recupero.ConflittoRiprese):
            logging.exception("riprese non recuperate dalla copia del dispositivo")
            return False
        ora = (nuova or pc)["dati"]["voci"]
        _spunte_recuperate([v for k, v in altra["dati"]["voci"].items() if v.get("finito") and ora.get(k) == v])
        if nuova is not None:
            _letto = (None, None, {}, {}, {})
            _revisione += 1
            logging.info("riprese recuperate dalla copia di un dispositivo")
        return True


def _spunte_recuperate(finiti):
    """The watched marks lost with the files of the PC come back; deleting those videos will be asked, never decided alone.

    First the note that they are to be asked, then the marks: an interruption can only ask once too often."""
    from core import pulizia_visti, visti
    try:
        if finiti:
            pulizia_visti.segna_recuperati([chiave(v) for v in finiti])
            visti.recupera_finiti(finiti)
    except Exception:   # the resume points are already safe: the marks are tried again with the next copy
        logging.exception("spunte dei titoli recuperati non rimesse")


def verifica_ricevuta_recupero(precedente):
    """Read-only preflight against the independently persisted PC generation.

    If the client remembers a newer generation, do not accept new events
    against a potentially rolled-back PC. The receipt is deliberately not a
    credential and cannot write, recover or generate watched evidence.
    """
    with profili.mantieni_attivo(), _blocco:
        try:
            dati = registri.leggi(_file(), dict, rigorosa=True)
            config = _config_recupero(dati)
            if config is None:
                return riprese_recupero.confronta_ricevuta(precedente, None)
            indipendente, server, profilo = config
            locale = riprese_recupero.dal_registro(dati, server, profilo)
            copia = riprese_recupero.leggi(indipendente, server, profilo)
            if locale is None:
                if copia is None or copia["dati"] != (dati or {"versione": 1, "voci": {}}):
                    return "copia_pc_non_disponibile"
            elif copia is None or copia["revisione"] < locale["revisione"]:
                return "copia_pc_non_disponibile"
            autorevole = riprese_recupero.scegli(locale, copia, server, profilo)
            return riprese_recupero.confronta_ricevuta(precedente, autorevole)
        except (OSError, riprese_recupero.ConflittoRiprese):
            return "copia_pc_non_disponibile"


def revisione():
    return _revisione


def dimentica(voci, visto):
    """Segnato a mano: il vecchio punto non vale più, e anche i dispositivi con una copia lo vengono a sapere."""
    ora = time.time()
    return registra([dict(v, posizione_s=0, durata_s=0, quando=ora, finito=visto) for v in voci], "a mano")


def segna_vivo(dispositivo, in_corso, aperto=True):
    """Il PC resta sveglio e rimanda i lavori pesanti mentre si guarda da un'app."""
    chi, ora = str(dispositivo)[:60], time.monotonic()
    with _blocco:
        prima = _vivi.pop(chi, None)
        if aperto:
            _vivi[chi] = {"contatto": ora, "in_corso": in_corso, "visione": ora if in_corso or prima is None else prima["visione"]}


def in_visione():
    ora = time.monotonic()
    with _blocco:
        return any(v["in_corso"] and ora - v["contatto"] < 45 for v in _vivi.values())


def in_uso():
    """Come per il player web: contano la visione e le pause fino a 20 minuti."""
    ora = time.monotonic()
    with _blocco:
        return any(ora - v["contatto"] < 120 and ora - v["visione"] < 20 * 60 for v in _vivi.values())


def _istante(valore):
    from core import visti
    return visti._istante(valore) or 0


def _da_mostrare(v):
    """Una voce del registro nella forma che usano Home e schede."""
    durata, posizione = v.get("durata_s") or 0, v.get("posizione_s") or 0
    return {"tipo": v["tipo"], "serie": v.get("serie") or "", "stagione": v.get("stagione"), "episodio": v.get("episodio"),
            "titolo": v.get("titolo") or "", "anno": v.get("anno"), "percorso": v.get("percorso") or "", "visto": False,
            "data": datetime.fromtimestamp(v["quando"], timezone.utc).date().isoformat(),
            "ultima_visione": datetime.fromtimestamp(v["quando"], timezone.utc).isoformat(),
            "percentuale": max(1, round(100 * posizione / durata)) if durata and posizione else 0,   # anche un minuto di un film lungo si vede
            "durata_min": round(durata / 60) if durata else None,
            "volte": 0, "id": None, "posizione_s": posizione, "durata_s": durata,
            "minuti_restanti": round((durata - posizione) / 60) if durata else None,
            **({"secondi_home": v["secondi_home"]} if "secondi_home" in v else {})}


def attivita():
    """{"continua": i titoli lasciati a metà, "finiti": gli episodi visti fino in fondo}, dalla visione più recente."""
    global _elenco
    with profili.mantieni_attivo(), _blocco:
        nostre = _carica()
        # Finché non cambia niente l'elenco è lo stesso oggetto: chi lo usa più volte può riconoscerlo.
        firma = (_letto[0], _letto[1])
        if _elenco[1] is None or _elenco[0] != firma:
            ordine = sorted(nostre.values(), key=lambda v: -v["quando"])
            _elenco = (firma, {"continua": [_da_mostrare(v) for v in ordine if not v.get("finito") and (v.get("posizione_s") or 0) >= MINIMO],
                               "finiti": [_da_mostrare(v) for v in ordine if v.get("finito") and v["tipo"] == "episodio"],
                               "nascoste_home": frozenset(_letto[3] if _letto[0] == _file() else ())})
        return _elenco[1]


def sposta(mappa):
    """File rinominati da MyCinema: {vecchio: nuovo}. Il punto a cui eri arrivato segue il file."""
    global _revisione
    with profili.mantieni_attivo(), _blocco:
        registro, cambiati = _carica(True), 0
        for k, v in registro.items():
            if v.get("percorso") in mappa:
                registro[k] = dict(v, percorso=mappa[v["percorso"]])
                cambiati += 1
        if cambiati:
            _salva(registro)
            _revisione += 1
    return cambiati
