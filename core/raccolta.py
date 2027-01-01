"""Raccolta: prende episodi, film e anime da altre cartelle (download, qBittorrent, chiavette…)
e li mette, già catalogati, nella cartella di destinazione (per esempio E:\\FILM). La destinazione si sceglie
nella pagina Raccolta; se non ne scegli una si usa la cartella della libreria.

Prudente come la rinomina: si sposta da solo solo quello che è verificato online.
Il resto finisce in «da controllare» e aspetta una tua conferma.
"""

import json
import copy
import datetime as dt
import logging
import math
import os
import re
import shutil
import secrets
import stat
import threading
import time

from core import (attivita, analisi_video, catalogo, identificazioni, impostazioni, in_uso, media, percorsi_profili,
                  pulizia_visti, qualita, tmdb)

# file ancora in scaricamento (qBittorrent, browser, uTorrent, Transmission…)
IN_CORSO = (".part", ".!qb", ".crdownload", ".tmp", ".download", ".!ut", ".partial", ".opdownload", ".dd_parziale")
ATTESA_S = 180            # un file deve essere fermo da almeno 3 minuti (finito di scaricare)
ATTESA_CHIUSO_S = 30      # ma ne basta mezzo se nessun programma lo tiene più aperto
ATTESA_FINITO_S = 5       # e niente se ha appena perso il nome provvisorio (.!qB, .crdownload…)
_bloccati = {}            # {percorso: (quando riprovare, attesa)}: finiti da un pezzo, ma un programma non li lascia aprire
_provvisori = set()       # come si chiameranno, da finiti, i file visti in scaricamento
MIN_SCONOSCIUTI = 100 * 1024 * 1024   # i video non riconosciuti li mostro solo se sono grandi (no clip e anteprime)
_blocco = threading.RLock()


# --------------------------------------------------------------------------- impostazioni e stato
def cartelle():
    """[{"percorso": ..., "modo": "sposta" | "copia"}]"""
    return [c for c in impostazioni.carica().get("raccolta_cartelle", []) if c.get("percorso")]


def imposta_cartelle(lista):
    impostazioni.imposta("raccolta_cartelle", lista)


def aggiungi_cartella(percorso, modo="sposta"):
    lista = [c for c in cartelle() if os.path.normcase(c["percorso"]) != os.path.normcase(percorso)]
    lista.append({"percorso": percorso, "modo": modo})
    imposta_cartelle(lista)


def togli_cartella(percorso):
    imposta_cartelle([c for c in cartelle() if os.path.normcase(c["percorso"]) != os.path.normcase(percorso)])


def destinazione_scelta():
    """La cartella di destinazione scelta apposta per la Raccolta ("" se non ne hai scelta una)."""
    return (impostazioni.carica().get("raccolta_destinazione") or "").strip()


def destinazione(predefinita=""):
    """Dove la Raccolta porta i file: quella scelta per lei, altrimenti la cartella della libreria."""
    return destinazione_scelta() or predefinita


def imposta_destinazione(percorso):
    """Cambia la destinazione ("" = torna a usare la cartella della libreria)."""
    nuova = os.path.normpath(percorso) if percorso else ""
    if not _in_corso.acquire(blocking=False):
        raise OSError("La Raccolta sta già lavorando: riprova al termine")
    try:
        if nuova == destinazione_scelta():
            return
        with _blocco:
            s = stato(strict=True)
            # Persist the review queue, but invalidate every old transfer proposal before changing settings.
            for voce in s["da_controllare"].values():
                voce.update(destinazione="", richiede_verifica=True, revisione=secrets.token_hex(16),
                            motivo="Destinazione cambiata: in attesa di una nuova verifica")
            if s["da_controllare"]:
                salva_stato(s)
            impostazioni.imposta("raccolta_destinazione", nuova)
    finally:
        _in_corso.release()


def _destinazione_attuale():
    from core import sincronizza
    impostate = impostazioni.carica()
    return destinazione(impostate.get("cartella_media") or sincronizza.carica_impostazioni().get("cartella_pc", ""))


def _stessa_destinazione(a, b):
    return bool(a and b and os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b)))


def anni_episodi_acquisiti():
    """Positive evidence of edition conflict is enough to prevent destructive cleanup.
    Do not use this bounded journal as proof that an episode was watched.
    """
    out = {}
    for operazione in stato(strict=True)["storico"]:
        if not isinstance(operazione, dict) or not operazione.get("a") or not operazione.get("da"):
            continue
        a = catalogo.analizza(os.path.basename(operazione["da"]))
        if a["tipo"] == "episodio" and (anno := catalogo.anno_serie(a["serie"])):
            out[identificazioni.percorso_canonico(operazione["a"])] = anno
    return out


def _proposta_tipo_obsoleta(voce):
    """Recheck old film proposals for explicit episode filenames and edition qualifiers."""
    a = catalogo.analizza(voce.get("rel") or "")
    if a["tipo"] != "episodio" or voce.get("scelto"):
        return False
    if voce.get("tipo") != "episodio":
        return True
    anno = catalogo.anno_serie(a["serie"])
    return bool(anno and voce.get("nuovo") and catalogo.anno_serie(voce.get("serie")) != anno)


def confermabile(voce, dest):
    """The displayed proposal must still point into the current destination."""
    if (not dest or not os.path.isdir(dest) or not voce.get("nuovo") or voce.get("richiede_verifica")
            or _proposta_tipo_obsoleta(voce)):
        return False
    proposta = os.path.join(dest, *voce["nuovo"].split("/"))
    return _dentro(proposta, dest) and _stessa_destinazione(proposta, voce.get("destinazione"))


def conflitto(sorgente, dest):
    """Motivo per cui sorgente e destinazione non possono stare insieme ("" se vanno bene)."""
    if sorgente and dest and (_dentro(sorgente, dest) or _dentro(dest, sorgente)):
        return "La cartella di partenza e quella di arrivo non possono stare una dentro l'altra."
    return ""


def _file_stato():
    return percorsi_profili.percorso_personale("raccolta.json")


def stato(strict=False, *, percorso=None):
    with _blocco:
        try:
            with open(percorso or _file_stato(), encoding="utf-8") as f:
                s = json.load(f)
                if not isinstance(s, dict):
                    raise ValueError("invalid Collection state")
        except FileNotFoundError:
            s = {}
        except (OSError, ValueError):
            if strict:
                raise
            s = {}
        if strict:
            # Missing fields are valid for legacy/new state; malformed existing
            # fields must not be interpreted as an empty journal or queue.
            for chiave, tipo in (("fatti", dict), ("da_controllare", dict), ("ignorati", list),
                                ("storico", list), ("in_attesa", dict), ("notifiche_serie", dict),
                                ("sostituzioni", dict)):
                if chiave in s and not isinstance(s[chiave], tipo):
                    raise ValueError("invalid Collection state field: " + chiave)
            _valida_coda_notifiche(s.get("notifiche_serie", {}))
        s.setdefault("fatti", {})          # {sorgente: {"dest", "dimensione", "quando", "modo"}}  (copiati: non li rifaccio)
        s.setdefault("da_controllare", {})  # {sorgente: voce}
        s.setdefault("ignorati", [])        # sorgenti che hai detto di lasciare stare
        s.setdefault("storico", [])         # ultime operazioni, per vederle e annullarle
        s.setdefault("in_attesa", {})       # pubblicazioni verificate da riconciliare dopo un arresto
        eventi = s.get("diagnostica_trasferimenti")
        s["diagnostica_trasferimenti"] = ([e for e in eventi[-500:] if isinstance(e, dict)
            and isinstance(e.get("id"), str) and e.get("esito") in
            ("in_corso", "completato", "fallito", "interrotto", "recuperato")]
            if isinstance(eventi, list) else [])
        return s


def salva_stato(s, *, percorso=None):
    s["storico"] = s["storico"][-500:]
    if "diagnostica_trasferimenti" in s:
        s["diagnostica_trasferimenti"] = s["diagnostica_trasferimenti"][-500:]
    with _blocco:
        percorso = percorso or _file_stato()
        os.makedirs(os.path.dirname(percorso), exist_ok=True)
        tmp = percorso + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        if os.name == "nt":
            _sposta_windows(tmp, percorso, sostituisci=True)
        else:
            os.replace(tmp, percorso)


def suggerite():
    """Cartelle dove di solito arrivano i download: Download di Windows e la cartella di qBittorrent."""
    out = []
    casa = os.path.expanduser("~")
    for p in (os.path.join(casa, "Downloads"), os.path.join(casa, "Download")):
        if os.path.isdir(p):
            out.append(p)
            break
    ini = os.path.join(os.environ.get("APPDATA", ""), "qBittorrent", "qBittorrent.ini")
    try:
        with open(ini, encoding="utf-8", errors="replace") as f:
            for riga in f:
                k, _, v = riga.partition("=")
                if k.strip() in ("Session\\DefaultSavePath", "Downloads\\SavePath") and v.strip():
                    p = os.path.normpath(v.strip().replace("/", os.sep))
                    if os.path.isdir(p) and p not in out:
                        out.append(p)
    except OSError:
        pass
    gia = {os.path.normcase(c["percorso"]) for c in cartelle()}
    return [p for p in out if os.path.normcase(p) not in gia]


# --------------------------------------------------------------------------- cosa c'è di nuovo
def _manca(percorso, st, adesso=None):
    """Fra quanti secondi il file si può considerare finito di scaricare; 0 se lo è già."""
    fermo = (adesso or time.time()) - st.st_mtime
    if fermo >= ATTESA_S:
        return 0
    if os.path.normcase(percorso) in _provvisori:
        return max(0, ATTESA_FINITO_S - fermo)
    if in_uso.aperto(percorso) is False:
        return max(0, ATTESA_CHIUSO_S - fermo)
    return ATTESA_S - fermo


def _riprova_bloccato(percorso, ora=None):
    """Fra quanto riguardare un file che non si apre: 15 secondi, poi sempre più di rado, fino a mezz'ora."""
    ora = time.monotonic() if ora is None else ora
    quando, attesa = _bloccati.get(percorso, (0, 7.5))
    if ora >= quando:
        attesa = min(attesa * 2, 1800)
        _bloccati[percorso] = quando, attesa = ora + attesa, attesa
    return quando - ora


def _campione(percorso):
    """Il «sample» di pochi secondi che c'è in molti download."""
    return re.search(r"(?:^|[\W_])sample(?:[\W_]|$)", os.path.basename(percorso.lower())) is not None


def _pronto(percorso, adesso=None):
    """Il file ha finito di scaricarsi? (niente estensioni temporanee, non cambia da qualche minuto)."""
    nome = percorso.lower()
    if nome.endswith(IN_CORSO) or _campione(nome):
        return False
    try:
        st = os.stat(percorso)
    except OSError:
        return False
    if st.st_size == 0 or _manca(percorso, st, adesso) > 0:
        return False
    try:   # su Windows un file ancora in scrittura esclusiva non si apre
        with open(percorso, "rb"):
            pass
    except OSError:
        return False
    return True


def _dentro(percorso, cartella):
    try:
        reale = os.path.normcase(os.path.realpath(percorso))
        radice = os.path.normcase(os.path.realpath(cartella))
        return os.path.commonpath([reale, radice]) == radice
    except ValueError:   # dischi diversi
        return False


def _segno(st):
    """Distingue un file dallo stesso scaricato di nuovo: ha lo stesso nome e la stessa dimensione, ma è nato dopo."""
    return [st.st_mtime_ns, st.st_ctime_ns if os.name == "nt" else 0]   # su Windows è la data di creazione


def gia_preso(fatto, st):
    """Il file che c'è adesso è quello già portato in libreria? Uno riscaricato, anche se identico, è nuovo."""
    if not fatto or fatto.get("dimensione") != st.st_size:
        return False
    if "segno" in fatto:   # None: dopo averlo spostato non c'era più, quindi questo è arrivato dopo
        return fatto["segno"] is not None and list(fatto["segno"]) == _segno(st)
    try:   # preso da una versione precedente: si sa solo quando
        quando = time.mktime(time.strptime(fatto["quando"], "%Y-%m-%d %H:%M"))
    except (KeyError, TypeError, ValueError, OverflowError):
        return True
    return max(x / 1e9 for x in _segno(st)) <= quando + 120


def nuovi(destinazione, s=None, adesso=None, attese=None):
    """[attese]: riceve fra quanti secondi saranno pronti i file non ancora finiti.
    {cartella sorgente: {rel: (dimensione, percorso)}} dei file pronti, non ancora raccolti né ignorati."""
    s = s or stato()
    out = {}
    for c in cartelle():
        sorg = c["percorso"]
        if not os.path.isdir(sorg) or _dentro(sorg, destinazione) or _dentro(destinazione, sorg):
            continue
        trovati = {}
        for radice, dirs, nomi in os.walk(sorg):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for n in nomi:
                est = os.path.splitext(n)[1].lower()
                if est in IN_CORSO:
                    _provvisori.add(os.path.normcase(os.path.join(radice, n[:-len(est)])))
                if est not in catalogo.VIDEO and est not in catalogo.SOTTOTITOLI:
                    continue
                p = os.path.join(radice, n)
                if p in s["ignorati"]:
                    continue
                fatto = s["fatti"].get(p)
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                dim = st.st_size
                if gia_preso(fatto, st):
                    continue
                if not _pronto(p, adesso):
                    if attese is not None and not _campione(p):
                        try:
                            manca = _manca(p, os.stat(p), adesso)
                        except OSError:
                            continue
                        if manca > 0:
                            attese.append(max(manca, 5))
                        elif dim:   # un file vuoto non si aspetta: se si riempie, Windows avvisa
                            attese.append(_riprova_bloccato(p))
                    continue
                _bloccati.pop(p, None)
                trovati[os.path.relpath(p, sorg).replace(os.sep, "/")] = (dim, p)
        if trovati:
            out[sorg] = trovati
    return out


def da_fare(destinazione):
    """(c'è un file nuovo da portare in libreria, fra quanti secondi guardare di nuovo o None). Legge solo le cartelle dei download."""
    s, attese = stato(), []
    chiesti = {k: v.get("dimensione") for k, v in s["da_controllare"].items() if not _proposta_tipo_obsoleta(v)}   # aspettano una risposta, non noi
    c_e = any(chiesti.get(p) != dim for file in nuovi(destinazione, s, attese=attese).values() for dim, p in file.values())
    return c_e, min(attese) + 1 if attese else None


# --------------------------------------------------------------------------- riconoscimento
def esamina(destinazione, s=None, adesso=None, stop=None, app=None):
    """Riconosce i file nuovi. Restituisce (pronti, da_controllare) come liste di voci:
    {"sorgente", "rel", "cartella", "modo", "nuovo", "destinazione", "stato", "motivo", "tipo", "dimensione"}."""
    s = s or stato()
    modi = {c["percorso"]: c.get("modo", "sposta") for c in cartelle()}
    pronti, dubbi = [], []
    verified = getattr(getattr(app, "archivio_media", None), "analisi", None) or ()
    for sorg, file in nuovi(destinazione, s, adesso).items():
        # Di questi il titolo l'ha già detto chi guarda: resta quello, finché il file è lo stesso.
        file = {rel: (dim, p) for rel, (dim, p) in file.items()
                if not ((v := (s.get("da_controllare") or {}).get(p) or {}).get("scelto") and v.get("dimensione") == dim)}
        if not file:
            continue
        voci = {v["rel"]: v for v in media.verifica_nomi(sorg, list(file), stop=stop,
                                                       serie_verificate=verified)}
        for rel, (dim, p) in file.items():
            v = voci.get(rel)
            base = {"sorgente": p, "rel": rel, "cartella": sorg, "modo": modi.get(sorg, "sposta"), "dimensione": dim}
            if v is None:   # non riconosciuto
                if dim >= MIN_SCONOSCIUTI and os.path.splitext(rel)[1].lower() in catalogo.VIDEO:
                    motivo = "non riconosco né una serie né un film dal nome"
                    try:
                        dentro = analisi_video.descrivi(p)
                    except Exception:
                        dentro = {}
                    if dentro.get("sembra"):
                        motivo += f" · dalle immagini sembra: {dentro['sembra']}"
                    if dentro.get("durata"):
                        motivo += f" ({_durata(dentro['durata'])})"
                    dubbi.append({**base, "nuovo": "", "destinazione": "", "stato": media.CONTROLLARE, "tipo": "altro",
                                  "motivo": motivo})
                continue
            if v["stato"] == media.ESCLUSO:
                continue
            voce = {**base, "nuovo": v["nuovo"], "tipo": v["tipo"], "stato": v["stato"], "motivo": v["motivo"],
                    "serie": v.get("serie"), "stagione": v.get("stagione"), "episodio": v.get("episodio"),
                    "sottotitolo": bool(v.get("sottotitolo")),
                    "destinazione": os.path.join(destinazione, *v["nuovo"].split("/"))}
            trovato = None
            if v["tipo"] == "film" and voce["stato"] == media.SICURO and v["originale"] not in catalogo.correzioni()[
                    "conferma"]:
                # un film si sposta da solo solo se TMDB lo conosce (se no «Video vacanza 2019» diventerebbe un film)
                if tmdb.attivo():
                    a = catalogo.analizza(v["originale"])
                    try:
                        trovato = tmdb.cerca_film(a.get("titolo", ""), a.get("anno"))
                    except RuntimeError:
                        trovato = None
                    trovato = trovato or v.get("vicino")
                if not trovato:
                    voce.update(stato=media.CONTROLLARE, motivo="film non trovato online: controlla il titolo")
            if voce["stato"] == media.SICURO and not v.get("sottotitolo") and \
                    v["originale"] not in catalogo.correzioni()["conferma"]:
                motivo = controlla_contenuto(p, voce, v, trovato if v["tipo"] == "film" else None)
                if motivo:
                    voce.update(stato=media.CONTROLLARE, motivo=motivo)
            if voce["stato"] == media.SICURO and os.path.lexists(voce["destinazione"]):
                ritmo = _ritmo(p, voce["destinazione"], app, stop)
                if _stesso_file(p, voce["destinazione"]):
                    voce.update(stato=media.CONTROLLARE, motivo="sorgente e destinazione indicano lo stesso file")
                elif _file_identici(p, voce["destinazione"], stop, ritmo):
                    voce["gia_presente"] = True
                else:
                    voce.update(stato=media.CONTROLLARE, motivo="c'è già un file con lo stesso nome (ma diverso)")
                    if v["tipo"] == "film" and not v.get("sottotitolo"):
                        _valuta_sostituzione(voce, v, trovato, destinazione, app, stop)
            elif voce["stato"] == media.SICURO and v["tipo"] == "film" and not v.get("sottotitolo") and trovato:
                # anche con un altro nome: due schede dello stesso film non devono nascere senza chiedere
                _valuta_sostituzione(voce, v, trovato, destinazione, app, stop)
            (pronti if voce["stato"] == media.SICURO else dubbi).append(voce)
    return pronti, dubbi


def _valuta_sostituzione(voce, v, trovato, destinazione, app=None, stop=None):
    """Il film c'è già: è la stessa cosa, migliore o peggiore? Senza un sì netto il file resta da controllare."""
    id_tmdb = (trovato or {}).get("id")
    copie = qualita.altre_copie(destinazione, voce["destinazione"], id_tmdb)
    if not copie:
        return
    voce["stato"] = media.CONTROLLARE
    if len(copie) > 1:
        voce["motivo"] = "di questo film ci sono già più copie in libreria: guarda i doppioni"
        return
    vecchio = copie[0]
    try:
        identita = list(pulizia_visti.identita_file(vecchio))
        nuova = qualita.scheda(voce["sorgente"], [v.get("originale"), voce["rel"]])
        attuale = qualita.scheda(vecchio, qualita.nomi_originali(vecchio))
    except Exception:
        logging.warning("Raccolta: confronto tra le copie non riuscito")
        voce["motivo"] = "il film c'è già e non riesco a confrontare le due copie"
        return
    esito, motivi = qualita.confronta(nuova, attuale)
    noti = qualita._identificativi().get(identificazioni.percorso_canonico(vecchio))
    if id_tmdb and noti and noti != id_tmdb:
        esito, motivi = qualita.DUBBIO, ["il nome è lo stesso ma sembrano due film diversi"]
    stesso_nome = os.path.splitext(vecchio)[0].casefold() == os.path.splitext(voce["destinazione"])[0].casefold()
    if not stesso_nome and not noti:
        esito, motivi = qualita.DUBBIO, ["la copia attuale ha un nome diverso e non è ancora identificata"]
    if not os.path.lexists(voce["destinazione"]) and identificazioni.leggi("film", vecchio):
        esito, motivi = qualita.DUBBIO, ["la copia attuale l'hai identificata tu a mano"]
    voce["sostituisce"] = {"percorso": vecchio, "identita": identita, "esito": esito,
                           "nuova": qualita.descrivi(nuova), "attuale": qualita.descrivi(attuale)}
    testo = {qualita.MIGLIORE: "il film c'è già, quella nuova è migliore: ", qualita.PEGGIORE: "il film c'è già: ",
             qualita.UGUALE: "il film c'è già: ", qualita.DUBBIO: "il film c'è già e non so quale tenere: "}[esito]
    voce["motivo"] = testo + "; ".join(motivi)
    from core import peso
    if peso.difetto_grave(vecchio):
        # A lower-resolution replacement may be useful, but the known fault
        # never overrides edition/track/identity checks or grants automatic approval.
        voce["motivo"] += " · la copia in libreria ha un difetto rilevato: verifica la sostituzione"
        return
    if esito != qualita.MIGLIORE or not qualita.automatica() or not id_tmdb:
        return
    ostacolo = qualita.vietato(vecchio, app) or qualita.riproducibile(voce["sorgente"], nuova.get("durata"), stop, app=app)
    if ostacolo:
        voce["motivo"] += f" · per ora la lascio qui: {ostacolo}"
        return
    voce.update(stato=media.SICURO)
    voce["sostituisce"]["autorizzata"] = "automatica"


def _togli_sostituzione(destinazione):
    with _blocco:
        s = stato(strict=True)
        if s.setdefault("sostituzioni", {}).pop(destinazione, None) is not None:
            salva_stato(s)


def _libera_destinazione(v, app=None):
    """Da chiamare quando la copia nuova è pronta e verificata: mette da parte quella attuale e ritorna come
    rimetterla. Il registro si scrive prima, così dopo un arresto improvviso la copia attuale torna al suo posto."""
    vecchio = v["sostituisce"]
    p, dest = vecchio["percorso"], v["destinazione"]
    if vecchio.get("autorizzata") == "automatica" and not qualita.automatica():
        raise OSError("la sostituzione automatica è stata spenta")
    ostacolo = qualita.vietato(p, app)
    if ostacolo:
        raise OSError(ostacolo)
    if list(pulizia_visti.identita_file(p)) != list(vecchio["identita"]):
        raise OSError("la copia in libreria è cambiata: la ricontrollo")
    with _blocco:
        s = stato(strict=True)
        s.setdefault("sostituzioni", {})[dest] = {"origine": p, "sorgente": v["sorgente"], "cartella": None}
        salva_stato(s)
    try:
        cartella = qualita.metti_da_parte(p, vecchio["identita"])
    except BaseException:
        _togli_sostituzione(dest)
        raise

    def rimetti():
        v.pop("sostituito", None)
        qualita.rimetti(cartella)
        _togli_sostituzione(dest)
    v["sostituito"] = {"origine": p, "cartella": cartella}
    try:
        with _blocco:
            s = stato(strict=True)
            s.setdefault("sostituzioni", {}).setdefault(dest, {"origine": p, "sorgente": v["sorgente"]})["cartella"] = cartella
            salva_stato(s)
    except BaseException:
        rimetti()
        raise
    return rimetti


def _recupera_sostituzioni(log):
    """Dopo un arresto a metà: se il film è rimasto senza nessuna delle due copie, quella di prima torna al suo posto."""
    for dest, j in list(stato(strict=True).get("sostituzioni", {}).items()):
        try:
            if os.path.lexists(dest):
                if not os.path.lexists(j["sorgente"]):
                    with _blocco:
                        pendenti = stato(strict=True).get("in_attesa", {})
                        if not any(_stessa_destinazione(p["voce"]["destinazione"], dest) for p in pendenti.values()):
                            _togli_sostituzione(dest)
                continue
            if not os.path.isdir(os.path.dirname(j["origine"])):
                continue   # disco scollegato: non so niente
            if not os.path.lexists(j["origine"]):
                cartella = j.get("cartella") or qualita.cerca_quarantena(j["origine"])
                if not cartella:
                    continue
                qualita.rimetti(cartella)
                log(f"  sostituzione interrotta, rimessa la copia di prima: {os.path.basename(j['origine'])}")
            _togli_sostituzione(dest)
        except (OSError, ValueError, KeyError, TypeError):
            logging.exception("Raccolta: recupero di una sostituzione")


def _durata(minuti):
    m = int(round(minuti))
    return f"{m // 60}h {m % 60:02d}m" if m >= 60 else f"{m} min"


def _dubbio_titolo_vicino(durata, vicino):
    """Il titolo cambia solo per un articolo ed è l'unico simile dell'anno: basta che duri come il film ufficiale."""
    try:
        attesa = tmdb.dettagli_film(vicino["id"]).get("durata")
    except Exception:
        attesa = None
    if durata and attesa and .9 <= durata / attesa <= 1.15:
        return ""
    return f"titolo quasi uguale a «{vicino['titolo']}» ma la durata non lo conferma: controlla"


def controlla_contenuto(percorso, voce, v, film_tmdb=None):
    """Guarda dentro il video: durata giusta? anime davvero animato? Restituisce il motivo del dubbio o ""."""
    try:
        durata = analisi_video.durata_minuti(percorso)
    except Exception:
        durata = None
    if v.get("vicino") and (dubbio := _dubbio_titolo_vicino(durata, v["vicino"])):
        return dubbio
    if durata is not None:
        if v["tipo"] == "episodio":
            attesa = v.get("durata_attesa")
            if attesa and (durata < attesa * 0.6 or durata > attesa * 1.7):
                return f"dura {_durata(durata)}, l'episodio ufficiale ne dura {_durata(attesa)}: forse è sbagliato o incompleto"
            if not attesa and durata < 5:
                return f"dura solo {_durata(durata)}: troppo poco per un episodio"
        else:
            attesa = None
            if film_tmdb and film_tmdb.get("id"):
                try:
                    attesa = tmdb.dettagli_film(film_tmdb["id"]).get("durata")
                except Exception:
                    attesa = None
            if attesa and durata < attesa * 0.7:
                return f"dura {_durata(durata)}, il film ufficiale ne dura {_durata(attesa)}: forse è incompleto"
            if not attesa and durata < 50:
                return f"dura solo {_durata(durata)}: non sembra un film"
    if voce["nuovo"].startswith(catalogo.CARTELLA_ANIME + "/"):
        try:
            anim = analisi_video.stima_animazione(percorso)
        except Exception:
            anim = None
        if anim is not None and anim < 0.15:
            return "va negli Anime ma le immagini sembrano riprese dal vero"
    return ""


# --------------------------------------------------------------------------- spostamento
def _stesso_disco(a, b):
    return os.path.splitdrive(os.path.abspath(a))[0].lower() == os.path.splitdrive(os.path.abspath(b))[0].lower()


def _interrotto(stop):
    return stop is not None and stop.is_set()


def _impronta(percorso):
    st = os.stat(percorso)
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


def _stesso_file(da, a):
    """Treat aliases of the same filesystem object as unsafe duplicates."""
    try:
        return os.path.samefile(da, a)
    except OSError:
        return False


def _immutato(percorso, impronta):
    try:
        return _impronta(percorso) == impronta
    except OSError:
        return False


def _ritmo(da, a, app, stop):
    if app is None:
        return None
    from core import coordinatore
    return coordinatore.RitmoRaccolta(da, a, app, stop)


def _blocco_io(ritmo):
    return ritmo.dimensione_blocco() if ritmo is not None else 8 * 1024 * 1024


def _file_identici(da, a, stop=None, ritmo=None, letti=None):
    """Confronta anche i byte, non solo il peso; fallisce se i file cambiano."""
    try:
        prima, altra = _impronta(da), _impronta(a)
        if prima[2] != altra[2]:
            return False
        with open(da, "rb") as fi, open(a, "rb") as fo:
            while not _interrotto(stop):
                if ritmo is not None and not ritmo.prima():
                    return False
                inizio = time.monotonic()
                taglia = _blocco_io(ritmo)
                blocco = fi.read(taglia)
                altro = fo.read(taglia)
                if blocco != altro:
                    return False
                if ritmo is not None and blocco:
                    ritmo.dopo(len(blocco), len(altro), 0, time.monotonic() - inizio)
                if letti and blocco:
                    letti(fi.tell(), prima[2])
                if not blocco:
                    return not _interrotto(stop) and _immutato(da, prima) and _immutato(a, altra)
    except OSError:
        pass
    return False


def _persisti_file(percorso, attesa):
    """Flush without truncation; compare identities using like-for-like handles."""
    try:
        if not _immutato(percorso, attesa):
            return False
        with open(percorso, "r+b" if os.name == "nt" else "rb") as f:
            def firma(handle):
                st = os.fstat(handle.fileno())
                if os.name == "nt":
                    import ctypes
                    import msvcrt
                    from ctypes import wintypes
                    class Info(ctypes.Structure):
                        _fields_ = [("attributes", wintypes.DWORD),
                                    ("creation", wintypes.FILETIME),
                                    ("access", wintypes.FILETIME),
                                    ("write", wintypes.FILETIME),
                                    ("volume", wintypes.DWORD),
                                    ("size_high", wintypes.DWORD),
                                    ("size_low", wintypes.DWORD),
                                    ("links", wintypes.DWORD),
                                    ("index_high", wintypes.DWORD),
                                    ("index_low", wintypes.DWORD)]
                    info = Info()
                    get = ctypes.WinDLL("kernel32", use_last_error=True).GetFileInformationByHandle
                    get.argtypes = (wintypes.HANDLE, ctypes.POINTER(Info))
                    get.restype = wintypes.BOOL
                    if not get(msvcrt.get_osfhandle(handle.fileno()), ctypes.byref(info)):
                        raise ctypes.WinError(ctypes.get_last_error())
                    return (info.volume, (info.index_high << 32) | info.index_low,
                            st.st_size, st.st_mtime_ns, st.st_ctime_ns)
                return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns
            prima = firma(f)
            if not prima[1] or prima[2] != attesa[2]:
                return False
            # Windows path stat and descriptor stat can encode file IDs differently.
            # Compare two independently opened handles, never unlike ID formats.
            with open(percorso, "rb") as controllo:
                if firma(controllo) != prima or not _immutato(percorso, attesa):
                    return False
                os.fsync(f.fileno())
                if firma(f) != prima or firma(controllo) != prima:
                    return False
            with open(percorso, "rb") as controllo:
                return firma(controllo) == prima and _immutato(percorso, attesa)
    except OSError:
        return False


def _sposta_windows(da, a, sostituisci=False):
    """Request write-through without permitting cross-volume copy fallback."""
    import ctypes
    from ctypes import wintypes
    move = ctypes.WinDLL("kernel32", use_last_error=True).MoveFileExW
    move.argtypes = (wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD)
    move.restype = wintypes.BOOL
    flags = 0x8 | (0x1 if sostituisci else 0)  # WRITE_THROUGH; optional REPLACE_EXISTING
    if not move(os.fsdecode(da), os.fsdecode(a), flags):
        raise ctypes.WinError(ctypes.get_last_error())


def _pubblica_senza_sovrascrivere(da, a):
    """Pubblicazione atomica del nome finale, senza sostituire un file concorrente."""
    if os.name == "nt":
        _sposta_windows(da, a)
    else:
        # POSIX rename può sovrascrivere: link crea invece il nome solo se libero.
        os.link(da, a)
        try:
            os.unlink(da)
        except OSError:
            # Il nome finale è già stato pubblicato. Non riprovare né toccarlo.
            return False
    return True


def _impronta_temporaneo(percorso):
    """Only reuse private regular partial files, never links or reparse points."""
    st = os.lstat(percorso)
    if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1
            or getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise OSError("unsafe partial file")
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


def _temporaneo_immutato(percorso, impronta):
    try:
        return _impronta_temporaneo(percorso) == impronta
    except OSError:
        return False


def _temporaneo_interrotto(percorso):
    """Marca il temporaneo come abbandonato: il prossimo avvio può riprenderlo subito."""
    try:
        _impronta_temporaneo(percorso)
        vecchio = time.time() - 121
        os.utime(percorso, (vecchio, vecchio))
    except OSError:
        pass
    return False


# Long runs of zero bytes are typical of preallocated, unfinished downloads.
# This is a conservative integrity gate, not a proof of successful decoding.
_ZERI_LIMITE = 1024 * 1024
_ZERI = bytes(_ZERI_LIMITE)


def _verifica_preallocazione(percorso, originale, stop=None, ritmo=None, letti=None):
    """Read the whole candidate, including block boundaries, before publication."""
    coda = 0
    try:
        with open(percorso, "rb") as f:
            while not _interrotto(stop):
                if ritmo is not None and not ritmo.prima():
                    return "controllo interrotto"
                inizio = time.monotonic()
                blocco = f.read(_blocco_io(ritmo))
                if not blocco:
                    return "" if f.tell() == originale[2] and _immutato(percorso, originale) else "file cambiato durante il controllo"
                if ritmo is not None:
                    ritmo.dopo(len(blocco), 0, 0, time.monotonic() - inizio)
                testa = len(blocco) - len(blocco.lstrip(b"\0")) if blocco[0] == 0 else 0
                if _ZERI in blocco or coda + testa >= _ZERI_LIMITE:
                    return "video incompleto: zona di dati vuoti, riprovo al prossimo giro"
                # Adaptive I/O can be smaller than the zero-run threshold;
                # consecutive all-zero blocks must accumulate, not reset it.
                coda = coda + testa if testa == len(blocco) else len(blocco) - len(blocco.rstrip(b"\0"))
                if letti:
                    letti(f.tell(), originale[2])
    except OSError:
        return "video non leggibile, riprovo al prossimo giro"
    return "controllo interrotto"


def trasferisci(voce, log=print, avanzamento=None, stop=None, app=None, prepara=None, identita_attesa=None, fase=None, libera=None):
    """Sposta o copia un file. In caso di stop preserva l'originale e il temporaneo."""
    da, a = voce["sorgente"], voce["destinazione"]

    def pubblica(sorgente):
        """libera() toglie di mezzo la copia attuale solo adesso, a file nuovo pronto; se non va, la rimette."""
        rimetti = libera() if libera else None
        try:
            fatto = _pubblica_senza_sovrascrivere(sorgente, a)
        except BaseException:
            if rimetti:
                rimetti()
            raise
        if not fatto and rimetti:
            rimetti()
        return fatto
    def conserva_aperto():
        if identita_attesa is None and voce["modo"] == "sposta" and in_uso.aperto(da) is True:
            voce["modo"] = "copia"
            log(f"  originale ancora in uso, lo conservo: {voce['rel']}")

    if _interrotto(stop):
        return False
    try:
        originale = _impronta(da) if identita_attesa is None else _impronta_temporaneo(da)
    except OSError:
        return False
    if identita_attesa is not None and originale != identita_attesa:
        return False
    if originale[2] != voce["dimensione"] or os.path.normcase(os.path.abspath(da)) == os.path.normcase(os.path.abspath(a)):
        return False
    ritmo = _ritmo(da, a, app, stop)
    if ritmo is not None and not ritmo.prima():
        return False
    if identita_attesa is None and os.path.splitext(da)[1].lower() in catalogo.VIDEO:
        motivo = _verifica_preallocazione(da, originale, stop, ritmo,
                                         (lambda f, t: fase("integrita", f, t)) if fase else None)
        if motivo:
            log(f"  {motivo}: {voce['rel']}")
            return False
        if _interrotto(stop) or not _immutato(da, originale):
            return False
        if fase:
            fase("decodifica", 0, 1)
        motivo = qualita.riproducibile(da, stop=stop, prima=ritmo.prima if ritmo is not None else None, app=app)
        if motivo:
            log(f"  {motivo}: {voce['rel']}")
            return False
        if _interrotto(stop):
            return False
        if not _immutato(da, originale):
            log(f"  file cambiato durante il controllo: {voce['rel']}")
            return False
    conserva_aperto()
    if _interrotto(stop) or not _immutato(da, originale):
        return False
    if voce.get("gia_presente"):
        try:
            presente = _impronta(a)
        except OSError:
            return False
        # Distinct path strings may resolve to the same entry (e.g. a junction).
        if originale[:2] == presente[:2]:
            log(f"  sorgente e destinazione sono lo stesso file, conservato: {voce['rel']}")
            return False
        if not _file_identici(da, a, stop, ritmo) or not _immutato(da, originale) or not _immutato(a, presente):
            log(f"  file diverso o cambiato, conservato: {voce['rel']}")
            return False
        if voce["modo"] == "sposta" and not _persisti_file(a, presente):
            log(f"  persistenza non confermata, conservato: {voce['rel']}")
            return False
        conserva_aperto()
        if prepara:
            prepara(presente, originale)
        if _interrotto(stop) or not _immutato(da, originale) or not _immutato(a, presente):
            return False
        if voce["modo"] == "sposta":
            conserva_aperto()
            if _interrotto(stop) or not _immutato(da, originale) or not _immutato(a, presente):
                return False
            if voce["modo"] == "copia":
                if prepara:
                    prepara(presente, originale)
                return True
            try:
                os.remove(da)
            except OSError:
                return False
        return True
    if os.path.lexists(a) and not (libera and _stessa_destinazione(a, voce["sostituisce"]["percorso"])):
        log(f"  destinazione già presente, conservati entrambi: {voce['rel']}")
        return False
    os.makedirs(os.path.dirname(a), exist_ok=True)
    if voce["modo"] == "sposta" and _stesso_disco(da, a):
        if _interrotto(stop) or not _immutato(da, originale):
            return False
        try:
            if not _persisti_file(da, originale):
                log(f"  persistenza originale non confermata: {voce['rel']}")
                return False
            if _interrotto(stop) or not _immutato(da, originale):
                return False
            if prepara:
                prepara(originale, originale)
            if _interrotto(stop) or not _immutato(da, originale):
                return False
            if in_uso.aperto(da) is True:
                log(f"  originale aperto durante il controllo, riprovo: {voce['rel']}")
                return False
            if _interrotto(stop) or not _immutato(da, originale):
                return False
            return pubblica(da)
        except OSError as exc:
            log(f"  saltato ({exc.strerror or exc}): {voce['rel']}")
            return False
    libero = shutil.disk_usage(os.path.dirname(a)).free
    if libero < voce["dimensione"] + 200 * 1024 * 1024:
        log(f"  spazio finito sul disco di destinazione: {voce['rel']}")
        return False
    tmp = a + ".dd_parziale"
    try:
        parziale = _impronta_temporaneo(tmp)
    except FileNotFoundError:
        parziale = None
    except OSError:
        log(f"  temporaneo non sicuro, conservato: {voce['rel']}")
        return False
    if parziale is not None and time.time() - parziale[3] / 1e9 < 120:
        log(f"  copia già in corso, la lascio finire: {voce['rel']}")
        return False
    pronto = (parziale is not None and parziale[2] == voce["dimensione"]
              and _file_identici(da, tmp, stop, ritmo)
              and _temporaneo_immutato(tmp, parziale))
    if _interrotto(stop):
        return False
    if not pronto:   # riutilizza un temporaneo completo solo se i byte corrispondono
        try:
            if parziale is not None:
                if not _temporaneo_immutato(tmp, parziale):
                    return False
                os.unlink(tmp)
            # Exclusive creation: a late collision must not truncate an existing file.
            with open(da, "rb") as fi, open(tmp, "xb") as fo:
                fatti = 0
                interrotto = False
                while True:
                    if _interrotto(stop) or (ritmo is not None and not ritmo.prima()):
                        interrotto = True
                        break
                    inizio = time.monotonic()
                    blocco = fi.read(_blocco_io(ritmo))
                    if not blocco:
                        break
                    fo.write(blocco)
                    if ritmo is not None:
                        ritmo.dopo(len(blocco), 0, len(blocco), time.monotonic() - inizio)
                    fatti += len(blocco)
                    if avanzamento:
                        avanzamento(fatti, voce["dimensione"])
                    if _interrotto(stop):
                        interrotto = True
                        break
                if not interrotto:
                    fo.flush()
                    os.fsync(fo.fileno())
            if interrotto:
                return _temporaneo_interrotto(tmp)
            if os.path.getsize(tmp) != voce["dimensione"]:
                raise OSError("copia incompleta")
        except OSError as exc:
            log(f"  saltato ({getattr(exc, 'strerror', None) or exc}): {voce['rel']}")
            # Keep partials for recovery; never remove a late collision.
            return False
        try:
            _impronta_temporaneo(tmp)
            shutil.copystat(da, tmp)
        except OSError:
            pass
    if _interrotto(stop):
        return _temporaneo_interrotto(tmp)
    try:
        verificata = _impronta_temporaneo(tmp)
    except OSError:
        return False
    if not _file_identici(da, tmp, stop, ritmo, letti=(lambda f, t: fase("verifica", f, t)) if fase else None) \
            or not _immutato(da, originale) or not _temporaneo_immutato(tmp, verificata):
        log(f"  copia non verificata o originale cambiato, conservato: {voce['rel']}")
        return _temporaneo_interrotto(tmp)
    if pronto and not _persisti_file(tmp, verificata):
        log(f"  persistenza del temporaneo non confermata: {voce['rel']}")
        return False
    conserva_aperto()
    if prepara:
        prepara(verificata, originale)
    if fase:
        fase("conclusione", 1, 1)
    # il file appena scritto a volte è tenuto aperto per qualche secondo (antivirus, indicizzazione di Windows):
    # riprovo a rinominarlo per un paio di minuti; se non ci riesco lo lascio pronto per il giro dopo
    for tentativo in range(60):
        if _interrotto(stop) or not _immutato(da, originale) or not _temporaneo_immutato(tmp, verificata):
            return _temporaneo_interrotto(tmp)
        try:
            if not pubblica(tmp):
                return False
            break
        except FileExistsError:
            log(f"  destinazione comparsa durante la copia, conservati entrambi: {voce['rel']}")
            return _temporaneo_interrotto(tmp)
        except OSError as exc:
            if libera:
                log(f"  sostituzione non riuscita, tengo la copia attuale ({exc.strerror or exc}): {voce['rel']}")
                return _temporaneo_interrotto(tmp)
            if os.path.lexists(a):
                log(f"  destinazione comparsa durante la copia, conservati entrambi: {voce['rel']}")
                return False
            if stop is not None:
                stop.wait(2)
            else:
                time.sleep(2)
    else:
        log(f"  copia finita ma il file è ancora in uso: lo rinomino al prossimo giro: {voce['rel']}")
        return False
    if voce["modo"] == "sposta":
        # Dopo la rinomina/link il ctime può cambiare; identità, dimensione e mtime no.
        try:
            finale = _impronta(a)
        except OSError:
            return False
        if _interrotto(stop) or not _immutato(da, originale) or finale[:4] != verificata[:4]:
            return False
        conserva_aperto()
        if _interrotto(stop) or not _immutato(da, originale) or not _immutato(a, finale):
            return False
        if voce["modo"] == "copia":
            if prepara:
                prepara(finale, originale)
            return True
        try:
            os.remove(da)
        except OSError:
            log(f"  copiato ma l'originale è in uso, resta anche lì: {voce['rel']}")
            return False
    return True


def _pulisci_cartelle(sorg):
    """Toglie le cartelle rimaste vuote nella sorgente (non la sorgente stessa)."""
    for radice, _, _ in os.walk(sorg, topdown=False):
        if os.path.normcase(radice) == os.path.normcase(sorg):
            continue
        try:
            if not os.listdir(radice):
                os.rmdir(radice)
        except OSError:
            pass


def _evento_trasferimento(s, v, esito, motivo, identificativo=None):
    """Bounded local diagnostics only; never used to authorize a media operation."""
    eventi = s.setdefault("diagnostica_trasferimenti", [])
    identificativo = identificativo or secrets.token_hex(16)
    # Store only the proposed basename, not complete paths or raw exceptions.
    nome = str(v.get("nuovo") or v.get("rel") or "").replace("\\", "/").rsplit("/", 1)[-1][:255]
    voce = {"id": identificativo, "quando": int(time.time()), "nome": nome,
            "modo": v.get("modo") if v.get("modo") in ("copia", "sposta") else "altro",
            "esito": esito, "motivo": motivo}
    eventi[:] = [e for e in eventi if e.get("id") != identificativo]
    eventi.append(voce)
    del eventi[:-500]
    return identificativo


def _salva_evento_trasferimento(v, esito, motivo, identificativo=None):
    """A diagnostic write failure must not change transfer or journal safety."""
    identificativo = identificativo or secrets.token_hex(16)
    try:
        with _blocco:
            s = stato(strict=True)
            _evento_trasferimento(s, v, esito, motivo, identificativo)
            salva_stato(s)
    except (OSError, ValueError):
        logging.warning("Raccolta: diagnostica trasferimento non salvata")
    return identificativo


def _prepara_acquisizione(v, finale, originale, diagnostica_id=None):
    """Registra la prova del contenuto/identità prima della pubblicazione o cancellazione.
    Non è un permesso di ritrasferire il file: al riavvio si verifica il filesystem."""
    with _blocco:
        s = stato(strict=True)
        s.setdefault("in_attesa", {})[v["sorgente"]] = {
            "voce": dict(v), "finale": list(finale[:4]), "originale": list(originale),
            "diagnostica_id": diagnostica_id}
        salva_stato(s)


def _registra_acquisizione(s, v):
    quando = time.strftime("%Y-%m-%d %H:%M")
    try:
        segno = _segno(os.stat(v["sorgente"]))
    except FileNotFoundError:
        segno = None
    except OSError:   # disco scollegato: non si può dire che non c'è più
        segno = False
    s["fatti"][v["sorgente"]] = {"dest": v["destinazione"], "dimensione": v["dimensione"], "quando": quando, "modo": v["modo"],
                                  **({} if segno is False else {"segno": segno})}
    s["da_controllare"].pop(v["sorgente"], None)
    prova = s.get("in_attesa", {}).get(v["sorgente"], {}).get("finale")
    identita = None
    try:
        attuale = _impronta_temporaneo(v["destinazione"])
        if prova and attuale[1] and list(attuale[:4]) == prova:
            identita = list(attuale)
    except OSError:
        pass
    s["storico"].append({"quando": quando, "da": v["sorgente"], "a": v["destinazione"],
                         "nuovo": v["nuovo"], "modo": v["modo"],
                         "gia_presente": bool(v.get("gia_presente")), "identita": identita})
    messa_da_parte = v.get("sostituito") or s.get("sostituzioni", {}).get(v["destinazione"]) or {}
    if messa_da_parte.get("cartella"):
        s["storico"][-1]["sostituito"] = {k: messa_da_parte[k] for k in ("origine", "cartella")}
    s.get("sostituzioni", {}).pop(v["destinazione"], None)
    s.setdefault("in_attesa", {}).pop(v["sorgente"], None)
    if not v.get("gia_presente") and accoda_notifica_serie(s, v):
        # Bounded by existing history retention; survives queue acknowledgement.
        s["storico"][-1]["notifica_episodio"] = [v["stagione"], v["episodio"]]
        s["storico"][-1]["notifica_acquisita_ts"] = time.time()


MAX_GRUPPI_NOTIFICHE = 128
MAX_EPISODI_NOTIFICA = 256


def _valida_coda_notifiche(coda):
    """Reject malformed persisted groups before any journal mutation or send."""
    def coordinate(voci):
        return isinstance(voci, list) and all(
            isinstance(e, list) and len(e) == 2 and type(e[0]) is int
            and type(e[1]) is int and e[0] >= 0 and e[1] >= 1 for e in voci)

    def labels(voci):
        return isinstance(voci, list) and all(isinstance(v, str) and v for v in voci)

    for chiave, gruppo in coda.items():
        try:
            valido = (isinstance(chiave, str) and isinstance(gruppo, dict)
                      and isinstance(gruppo["serie"], str) and bool(gruppo["serie"].strip())
                      and type(gruppo["ultimo"]) in (int, float)
                      and math.isfinite(gruppo["ultimo"]) and gruppo["ultimo"] >= 0
                      and coordinate(gruppo["episodi"]))
        except (KeyError, OverflowError):
            valido = False
        if not valido:
            raise ValueError("invalid Collection notification group")
        if chiave == "":
            n = gruppo.get("eccedenza")
            conferme = gruppo.get("eccedenza_consegnata", {})
            if (gruppo["episodi"] or type(n) is not int or n <= 0
                    or not isinstance(conferme, dict)
                    or any(type(v) is not int or not 0 <= v <= n for v in conferme.values())):
                raise ValueError("invalid Collection notification overflow")
        else:
            if not gruppo["episodi"] or gruppo.get("eccedenza"):
                raise ValueError("invalid Collection notification coordinates")
            for campo, validatore in (("consegnati", coordinate),
                                      ("completamenti_consegnati", labels)):
                conferme = gruppo.get(campo, {})
                if not isinstance(conferme, dict) or not all(validatore(v) for v in conferme.values()):
                    raise ValueError("invalid Collection notification acknowledgements")
            if not all(labels(gruppo.get(campo, []))
                       for campo in ("completamenti", "completamenti_conclusi")):
                raise ValueError("invalid Collection notification completion labels")


def episodio_notificabile(v):
    stagione, episodio = v.get("stagione"), v.get("episodio")
    return (v.get("tipo") == "episodio" and bool(str(v.get("serie") or "").strip())
            and type(stagione) is int and type(episodio) is int
            and stagione >= 0 and episodio >= 1 and not v.get("gia_presente")
            and not v.get("sottotitolo"))


def accoda_notifica_serie(s, v, adesso=None):
    """Persist canonical coordinates; return whether detailed notification covers them."""
    if not episodio_notificabile(v):
        return False
    stagione, episodio = v["stagione"], v["episodio"]
    nome = str(v["serie"]).strip()
    chiave = nome.casefold()
    coda = s.setdefault("notifiche_serie", {})
    coordinata = [stagione, episodio]
    gruppo = coda.get(chiave)
    if gruppo is not None and coordinata in gruppo["episodi"]:
        return True
    ora = time.time() if adesso is None else adesso
    if ((gruppo is None and len(coda) - int("" in coda) >= MAX_GRUPPI_NOTIFICHE)
            or (gruppo is not None and len(gruppo["episodi"]) >= MAX_EPISODI_NOTIFICA)):
        # Keep admitted coordinates and acknowledgements intact. Under prolonged
        # transport outage, report excess acquisitions as a compact count.
        extra = coda.setdefault("", {"serie": "Altre acquisizioni", "episodi": [], "ultimo": ora,
                                      "eccedenza": 0})
        extra["eccedenza"] += 1
        return False
    gruppo = coda.setdefault(chiave, {"serie": nome, "episodi": [], "ultimo": 0})
    gruppo["episodi"].append(coordinata)
    gruppo["ultimo"] = ora
    return True


def filtra_arrivi_lista(arrivate, analisi, pianificatore):
    """Suppress only list episode notices covered by a verified Collection acquisition.

    The list is still reconciled by da_vedere.arrivati. History survives successful
    delivery and restart; exact file identity prevents suppressing external arrivals.
    Prefer an extra notice whenever proof is missing (including overflow).
    """
    if (not arrivate or not isinstance(pianificatore, PianificatoreNotificheSerie)
            or pianificatore.stop.is_set() or pianificatore._chiuso):
        return arrivate
    try:
        with _blocco:
            if pianificatore.percorso and pianificatore.percorso != _file_stato():
                return arrivate
            storico = stato(strict=True, percorso=pianificatore.percorso)["storico"]
        per_file = {}
        for op in storico:
            if op.get("notifica_episodio") and op.get("identita") and not op.get("gia_presente"):
                per_file.setdefault(os.path.normcase(os.path.abspath(op["a"])), []).append(op)
        inventario = {}
        for serie in analisi or []:
            for nome in {catalogo.chiave(serie["nome"]),
                         catalogo.chiave(serie.get("info", {}).get("nome") or serie["nome"])}:
                inventario.setdefault(nome, []).append(serie["locale"])

        def coperto(v):
            if v.get("tipo") != "episodio" or not v.get("aggiunto"):
                return False
            st, ep = v["stagione"], v["episodio"]
            candidati = inventario.get(catalogo.chiave(v["nome"]), [])
            if len(candidati) != 1:
                return False
            file = candidati[0].get(st, {}).get(ep)
            if not file:
                return False
            for op in per_file.get(os.path.normcase(os.path.abspath(file)), []):
                if op["notifica_episodio"] != [st, ep]:
                    continue
                if "aggiunto_ts" in v and "notifica_acquisita_ts" in op:
                    if v["aggiunto_ts"] > op["notifica_acquisita_ts"]:
                        continue
                elif v["aggiunto"] >= op["quando"][:10]:
                    continue  # legacy same-day ordering is unknown
                try:
                    if list(_impronta_temporaneo(file)) == op["identita"]:
                        return True
                except OSError:
                    continue
            return False

        return [v for v in arrivate if not coperto(v)]
    except (OSError, ValueError, TypeError, KeyError):
        logging.warning("Raccolta: impossibile deduplicare avvisi lista")
        return arrivate


def completamenti_verificati(serie, oggi=None):
    """Only complete declared TMDB seasons with dated, contiguous regular episodes."""
    oggi = oggi or dt.date.today()
    scheda = serie.get("_scheda") or {}
    conteggi = scheda.get("conteggi_stagioni") or {}
    dichiarate = scheda.get("stagioni_dichiarate") or []
    if not scheda.get("id") or not dichiarate or len(set(dichiarate)) != len(dichiarate):
        return set(), False
    if set(conteggi) != {str(st) for st in dichiarate}:
        return set(), False
    episodi = (scheda.get("_embedded") or {}).get("episodes") or []
    locali = serie.get("locale") or {}
    complete = set()
    for st in dichiarate:
        if type(st) is not int or st <= 0:
            return set(), False
        totale = conteggi[str(st)]
        if type(totale) is not int or totale <= 0:
            continue
        voci = [e for e in episodi if e.get("season") == st]
        numeri = [e.get("number") for e in voci]
        if (len(voci) != totale or any(type(n) is not int for n in numeri)
                or set(numeri) != set(range(1, totale + 1))):
            continue
        try:
            if any(e.get("type", "regular") != "regular"
                   or dt.date.fromisoformat(e.get("airdate") or "") > oggi for e in voci):
                continue
        except (ValueError, TypeError):
            continue
        if set(numeri).issubset(locali.get(st, {})):
            complete.add(st)
    finita = (scheda.get("status") in ("Ended", "Canceled")
              and not (scheda.get("_embedded") or {}).get("nextepisode"))
    # A running series' most recent season may still receive more episodes.
    chiuse = complete if finita else {st for st in complete if any(
        e.get("season") in dichiarate and e["season"] > st
        and e.get("airdate") and e["airdate"] <= oggi.isoformat() for e in episodi)}
    return chiuse, bool(finita and complete == set(dichiarate))


def aggiorna_completamenti_notifiche(analisi, pianificatore):
    """Use the existing fresh archive scan, no additional provider requests."""
    if (not isinstance(pianificatore, PianificatoreNotificheSerie)
            or pianificatore.stop.is_set() or pianificatore._chiuso):
        return
    cambiato = False
    with _blocco:
        # The archive scan may finish after a profile/lifecycle change.
        if (pianificatore._chiuso or pianificatore.stop.is_set()
                or (pianificatore.percorso and pianificatore.percorso != _file_stato())):
            return
        s = stato(strict=True, percorso=pianificatore.percorso)
        coda = s.get("notifiche_serie", {})
        for serie in analisi:
            gruppo = coda.get(str(serie.get("nome") or "").strip().casefold())
            if not gruppo:
                continue
            stagioni, finita = completamenti_verificati(serie)
            # Notify only completions related to an actual queued acquisition.
            presenti = {st for st, _ in gruppo["episodi"]}
            labels = (["Serie completa"] if finita and presenti & stagioni else
                      [f"Stagione {st} completa" for st in sorted(presenti & stagioni)])
            for label in labels:
                conferme = gruppo.setdefault("completamenti", [])
                if label not in conferme and label not in gruppo.get("completamenti_conclusi", []):
                    conferme.append(label)
                    cambiato = True
        if cambiato:
            salva_stato(s, percorso=pianificatore.percorso)
    if cambiato:
        pianificatore.aggiorna()


def _notifica_urgente(gruppo):
    return bool(gruppo.get("eccedenza") or gruppo.get("completamenti")
                or len(gruppo["episodi"]) >= MAX_EPISODI_NOTIFICA)


def notifiche_serie_pronte(s, adesso=None, attesa=600, *, riprova=None):
    """Read-only selection; dispatch and acknowledgement are separate."""
    adesso = time.time() if adesso is None else adesso
    coda = s.get("notifiche_serie", {})
    piena = len(coda) - int("" in coda) >= MAX_GRUPPI_NOTIFICHE
    riprova = riprova or {}
    gruppi = [(k, v) for k, v in coda.items()
              if (v["episodi"] or v.get("eccedenza")) and adesso >= riprova.get(k, 0)
              and (piena or _notifica_urgente(v) or adesso - v["ultimo"] >= attesa)]
    return {k: copy.deepcopy(v) for k, v in sorted(gruppi, key=lambda kv: not _notifica_urgente(kv[1]))}


def prossima_notifica_serie(s, adesso=None, attesa=600, *, riprova=None):
    """Seconds until the earliest pending group; None means no timer needed."""
    adesso = time.time() if adesso is None else adesso
    coda = s.get("notifiche_serie", {})
    piena = len(coda) - int("" in coda) >= MAX_GRUPPI_NOTIFICHE
    riprova = riprova or {}
    scadenze = [max(adesso if piena or _notifica_urgente(v) else v["ultimo"] + attesa,
                    riprova.get(k, 0))
                for k, v in coda.items() if v["episodi"] or v.get("eccedenza")]
    return max(0, min(scadenze) - adesso) if scadenze else None


def conferma_notifica_serie(chiave, gruppo):
    """Acknowledge only the exact persisted snapshot, never newer arrivals."""
    with _blocco:
        s = stato(strict=True)
        coda = s.get("notifiche_serie", {})
        if coda.get(chiave) != gruppo:
            return False
        del coda[chiave]
        salva_stato(s)
        return True


def invia_gruppo_serie(chiave, gruppo, invia, stop=None):
    """Run on a worker; retain pending data if transport rejects or fails."""
    if stop is not None and stop.is_set():
        return False
    episodi = sorted(gruppo["episodi"])
    testo = ", ".join(f"S{s:02d}E{e:02d}" for s, e in episodi[:10])
    if len(episodi) > 10:
        testo += f" e altri {len(episodi) - 10}"
    try:
        if not invia(gruppo["serie"], testo):
            return False
    except Exception:
        logging.warning("Raccolta: invio gruppo notifiche non riuscito")
        return False
    return conferma_notifica_serie(chiave, gruppo)



def _invia_eccedenza(gruppo, canali, stop, percorso):
    limite = gruppo["eccedenza"]
    for canale, invia in canali.items():
        if stop is not None and stop.is_set():
            return False
        with _blocco:
            corrente = stato(strict=True, percorso=percorso)["notifiche_serie"].get("")
            if not corrente:
                return True
            n = limite - corrente.get("eccedenza_consegnata", {}).get(canale, 0)
        if n <= 0:
            continue
        try:
            if not invia(gruppo["serie"], f"{n} acquisizioni oltre il limite della coda; consulta la libreria."):
                continue
        except Exception:
            logging.warning("Raccolta: invio riepilogo eccedenza non riuscito")
            continue
        with _blocco:
            s = stato(strict=True, percorso=percorso)
            corrente = s["notifiche_serie"][""]
            corrente.setdefault("eccedenza_consegnata", {})[canale] = limite
            salva_stato(s, percorso=percorso)
    with _blocco:
        s = stato(strict=True, percorso=percorso)
        corrente = s["notifiche_serie"][""]
        conferme = corrente.get("eccedenza_consegnata", {})
        if not all(conferme.get(c, 0) >= limite for c in canali):
            return False
        corrente["eccedenza"] -= limite
        corrente["eccedenza_consegnata"] = {c: max(0, n - limite) for c, n in conferme.items()}
        if not corrente["eccedenza"]:
            del s["notifiche_serie"][""]
        salva_stato(s, percorso=percorso)
        return True


def invia_gruppo_serie_canali(chiave, gruppo, canali, stop=None, *, percorso=None):
    """Persist channel acceptance independently, preserving concurrent arrivals.

    A retry sends only coordinates not confirmed for that channel. A crash
    between external acceptance and the durable write can still repeat a send.
    """
    if chiave == "":
        return _invia_eccedenza(gruppo, canali, stop, percorso)
    for canale, invia in canali.items():
        if stop is not None and stop.is_set():
            return False
        with _blocco:
            corrente = stato(strict=True, percorso=percorso).get("notifiche_serie", {}).get(chiave)
            if corrente is None:
                return True
            confermati = corrente.get("consegnati", {}).get(canale, [])
            episodi = sorted(e for e in gruppo["episodi"]
                             if e in corrente["episodi"] and e not in confermati)
            labels = [l for l in gruppo.get("completamenti", [])
                      if l not in corrente.get("completamenti_consegnati", {}).get(canale, [])]
        if not episodi and not labels:
            continue
        testo = ", ".join(f"S{s:02d}E{e:02d}" for s, e in episodi[:10])
        if len(episodi) > 10:
            testo += f" e altri {len(episodi) - 10}"
        if labels:
            testo = "; ".join(labels) + (": " + testo if testo else "")
        try:
            if not invia(gruppo["serie"], testo):
                continue
        except Exception:
            logging.warning("Raccolta: invio canale notifiche non riuscito")
            continue
        with _blocco:
            s = stato(strict=True, percorso=percorso)
            corrente = s.get("notifiche_serie", {}).get(chiave)
            if corrente is None:
                continue
            confermati = corrente.setdefault("consegnati", {}).setdefault(canale, [])
            confermati.extend(e for e in episodi
                              if e in corrente["episodi"] and e not in confermati)
            if labels:
                inviati = corrente.setdefault("completamenti_consegnati", {}).setdefault(canale, [])
                inviati.extend(l for l in labels if l not in inviati)
            salva_stato(s, percorso=percorso)
    with _blocco:
        s = stato(strict=True, percorso=percorso)
        coda = s.get("notifiche_serie", {})
        corrente = coda.get(chiave)
        if corrente is None:
            return True
        consegnati = corrente.get("consegnati", {})
        conclusi = [e for e in gruppo["episodi"] if all(
            e in consegnati.get(c, []) for c in canali)]
        labels = gruppo.get("completamenti", [])
        labels_ok = all(all(l in corrente.get("completamenti_consegnati", {}).get(c, [])
                            for l in labels) for c in canali)
        if conclusi and labels_ok and corrente.get("completamenti", []) == labels:
            corrente["episodi"] = [e for e in corrente["episodi"] if e not in conclusi]
            for c, episodi in consegnati.items():
                consegnati[c] = [e for e in episodi if e not in conclusi]
            if labels:
                corrente["completamenti_conclusi"] = (corrente.get("completamenti_conclusi", [])
                                                        + labels)[-MAX_EPISODI_NOTIFICA:]
                corrente.pop("completamenti", None)
                corrente.pop("completamenti_consegnati", None)
            if not corrente["episodi"]:
                del coda[chiave]
            salva_stato(s, percorso=percorso)
        return labels_ok and all(e in conclusi for e in gruppo["episodi"])


class PianificatoreNotificheSerie:
    """One deadline timer and one registered worker; no idle polling.

    The caller supplies the delivery policy. Start only after the channel and
    profile lifecycle are ready; refresh after each persisted acquisition.
    """
    def __init__(self, app, invia, attesa=600, retry=60, *, percorso=None):
        self.app = app
        self.stop = app._chiusura
        self.invia = invia
        self.percorso = percorso
        self.attesa = attesa
        self.retry = max(1, retry)
        self._lock = threading.RLock()
        self._timer = None
        self._generazione = 0
        self._attivo = False
        self._chiuso = False
        self._riprova_alle = 0  # scheduler/state failure only
        self._riprova_gruppi = {}  # independent transport backoff by series/overflow

    def _stato(self):
        if self.percorso is None:
            return stato(strict=True)
        return stato(strict=True, percorso=self.percorso)

    def _annulla(self):
        self._generazione += 1
        if self._timer is not None:
            from core import ciclo_vita
            ciclo_vita.annulla_timer_singolo(self.app, self._timer)
            self._timer = None

    def chiudi(self):
        with self._lock:
            self._chiuso = True
            self._annulla()

    def aggiorna(self):
        """Recalculate from persisted state, including on startup."""
        from core import ciclo_vita
        with self._lock:
            self._annulla()
            if self._chiuso or self.stop.is_set() or self._attivo:
                return
            try:
                attesa = self.attesa() if callable(self.attesa) else self.attesa
                attesa = max(0, min(86400, int(attesa)))
                ora = time.time()
                s = self._stato()
                coda = s.get("notifiche_serie", {})
                self._riprova_gruppi = {k: t for k, t in self._riprova_gruppi.items()
                                        if k in coda and t > ora}
                ritardo = prossima_notifica_serie(s, ora, attesa, riprova=self._riprova_gruppi)
                if ritardo is None:
                    self._riprova_alle = 0
                    return
                ritardo = max(ritardo, self._riprova_alle - ora)
            except (OSError, ValueError, TypeError, KeyError):
                logging.warning("Raccolta: impossibile leggere la coda notifiche")
                ritardo = self.retry
            generazione = self._generazione
            self._timer = ciclo_vita.programma_timer(
                self.app, self.stop, max(1, int(ritardo * 1000 + 0.999)),
                lambda: self._scadenza(generazione))

    def _scadenza(self, generazione):
        from core import ciclo_vita
        with self._lock:
            if (self._chiuso or self.stop.is_set() or self._attivo
                    or generazione != self._generazione):
                return
            self._timer = None
            self._attivo = True
            try:
                thread = ciclo_vita.avvia_thread(
                    self.app, self.stop, self._lavora, nome="notifiche-serie")
                if thread is not None:
                    return
            except Exception:
                logging.warning("Raccolta: avvio worker notifiche non riuscito")
            self._attivo = False
            self._riprova_alle = time.time() + self.retry
            self.aggiorna()

    def _lavora(self):
        fallito = False
        try:
            attesa = self.attesa() if callable(self.attesa) else self.attesa
            attesa = max(0, min(86400, int(attesa)))
            gruppi = notifiche_serie_pronte(self._stato(), attesa=attesa,
                                             riprova=self._riprova_gruppi)
            for chiave, gruppo in gruppi.items():
                if self.stop.is_set() or self._chiuso:
                    break
                # A new acquisition may have postponed this deadline.
                if notifiche_serie_pronte(self._stato(), attesa=attesa,
                                           riprova=self._riprova_gruppi).get(chiave) != gruppo:
                    continue
                if isinstance(self.invia, dict):
                    ok = invia_gruppo_serie_canali(chiave, gruppo, self.invia, self.stop,
                                                  percorso=self.percorso)
                else:
                    ok = invia_gruppo_serie(chiave, gruppo, self.invia, self.stop)
                if not ok:
                    self._riprova_gruppi[chiave] = time.time() + self.retry
                else:
                    self._riprova_gruppi.pop(chiave, None)
        except Exception:
            fallito = True
            logging.warning("Raccolta: elaborazione coda notifiche non riuscita")
        finally:
            with self._lock:
                self._attivo = False
                self._riprova_alle = time.time() + self.retry if fallito else 0
                self.aggiorna()


def _notifica_acquisizione(v, dopo, app=None):
    pianificatore = getattr(app, "_notifiche_serie", None)
    if isinstance(pianificatore, PianificatoreNotificheSerie):
        try:
            pianificatore.aggiorna()
        except Exception:
            logging.exception("Raccolta: risveglio pianificatore non riuscito")
    if dopo is not None:
        try:
            dopo([v])
        except Exception:
            # La UI non deve annullare un trasferimento già registrato.
            logging.exception("aggiornamento dopo acquisizione Raccolta")


def _firma_acquisizione_pubblicata(da, p):
    """Match the journal's publication proof and capture the current full signature."""
    v = p["voce"]
    try:
        # An inaccessible source volume does not prove that the original is gone.
        if not p["finale"][1] or not os.path.isdir(v["cartella"]):
            return None
        finale = _impronta(v["destinazione"])
        if list(finale[:4]) != p["finale"]:
            return None
        try:
            originale = list(_impronta(da))
        except FileNotFoundError:
            originale = None
        if v["modo"] == "sposta":
            if originale is not None:
                return None
        elif originale != p["originale"]:
            return None
        return finale
    except OSError:
        return None


def _recupera_acquisizioni(log, dopo=None, app=None, stop=None):
    """Revalidate interrupted publications during the normal Collection round.
    No media is moved or deleted, and the journal lock is not held during decoding."""
    recuperate = []
    with _blocco:
        pendenti = list(stato(strict=True).get("in_attesa", {}).items())
    for da, p in pendenti:
        if _interrotto(stop):
            break
        v = p["voce"]
        firma = _firma_acquisizione_pubblicata(da, p)
        if firma is None:
            continue
        destinazione = v["destinazione"]
        if os.path.splitext(destinazione)[1].lower() in catalogo.VIDEO:
            ritmo = _ritmo(destinazione, destinazione, app, stop)
            motivo = qualita.riproducibile(destinazione, stop=stop,
                                          prima=ritmo.prima if ritmo is not None else None, app=app)
            if motivo:
                # The only copy may already be in the library. Keep its journal,
                # do not announce success or attempt a destructive repair.
                log(f"  recupero da verificare: {v['nuovo']} ({motivo})")
                continue
        with _blocco:
            s = stato(strict=True)
            if (_interrotto(stop) or s.get("in_attesa", {}).get(da) != p
                    or _firma_acquisizione_pubblicata(da, p) != firma):
                continue
            _registra_acquisizione(s, v)
            _evento_trasferimento(s, v, "recuperato", "pubblicazione_verificata", p.get("diagnostica_id"))
            salva_stato(s)
            recuperate.append(v)
        log(f"  acquisizione già completata, recupero lo storico: {v['nuovo']}")
        _notifica_acquisizione(v, dopo, app)
    with _blocco:
        s = stato(strict=True)
        # Admission guarantees no active Collection transfer during reconciliation.
        # An unfinished attempt remains diagnostic evidence, not proof of file loss.
        abbandonate = False
        for evento in s.get("diagnostica_trasferimenti", []):
            if evento["esito"] == "in_corso":
                evento.update(esito="interrotto", motivo="arresto_non_confermato")
                abbandonate = True
        if abbandonate:
            try:
                salva_stato(s)
            except OSError:
                logging.warning("Raccolta: diagnostica recupero non salvata")
    return recuperate

PASSI = {"copia": (0.0, 0.6, "copia"), "verifica": (0.6, 0.98, "controllo della copia"), "conclusione": (0.98, 0.98, "concludo")}


def _passo(nome, frazione):
    """(testo, avanzamento complessivo): i byte copiati non sono la fine, dopo c'è la rilettura di tutto il file.
    Il 100% non si mostra mai mentre il lavoro è aperto."""
    if nome == "integrita":
        return f"controllo del file: {max(0.0, min(1.0, frazione)):.0%}", 0.0
    if nome == "decodifica":
        return "prova di riproduzione", 0.0
    da, a, testo = PASSI[nome]
    frazione = max(0.0, min(1.0, frazione))
    return (testo if da == a else f"{testo}: {frazione:.0%}"), da + (a - da) * frazione


def esegui(voci, log=print, avanzamento=None, stop=None, adesso=None, app=None, dopo=None):
    """Trasferisce le voci sicure, registrando ogni successo prima di passare al successivo."""
    riuscite = []
    if not _interrotto(stop):
        stato(strict=True)  # Do not start a transfer with an unreadable journal.
    for i, v in enumerate(voci, 1):
        if _interrotto(stop):
            break
        # Il riconoscimento o un trasferimento precedente possono essere durati a lungo:
        # prima di ogni trasferimento ricontrolla il singolo file, anche se già classificato.
        try:
            pronto = _pronto(v["sorgente"], adesso) and os.path.getsize(v["sorgente"]) == v["dimensione"]
        except OSError:
            pronto = False
        if not pronto:
            log("  file non più stabile, lo ricontrollo al prossimo giro")
            continue
        if v["modo"] == "sposta" and in_uso.aperto(v["sorgente"]) is True:
            v = dict(v, modo="copia")
        log(f"{'Sposto' if v['modo'] == 'sposta' else 'Copio'} {i} di {len(voci)}: {v['nuovo']}")
        diagnostica_id = _salva_evento_trasferimento(v, "in_corso", "avviato")
        with attivita.lavoro(f"Raccolta: {'sposto' if v['modo'] == 'sposta' else 'copio'} "
                             f"{os.path.basename(v['nuovo'])} ({v['dimensione'] / 1024**3:.1f} GB)") as lav:
            motivo = []

            def scrivi(testo, v=v, motivo=motivo):
                motivo[:] = [str(testo).strip().removesuffix(f": {v['rel']}")]
                log(testo)

            def fase(nome, f, t, lav=lav):
                attivita.dettaglio(lav, *_passo(nome, f / max(t, 1)))

            def av(f, t, i=i):
                fase("copia", f, t)
                if avanzamento:
                    avanzamento(i, len(voci), f, t)
            try:
                ok = trasferisci(v, scrivi, av, stop=stop, app=app,
                                 prepara=lambda finale, originale: _prepara_acquisizione(
                                     v, finale, originale, diagnostica_id), fase=fase,
                                 **({"libera": lambda: _libera_destinazione(v, app)}
                                    if (v.get("sostituisce") or {}).get("autorizzata") else {}))
                if not ok:
                    attivita.non_riuscito(lav, "interrotto" if _interrotto(stop) else
                                          "non completato" + (f": {motivo[0]}" if motivo else ""))
            except Exception as exc:
                interrotto = isinstance(exc, InterruptedError) or _interrotto(stop)
                _salva_evento_trasferimento(v, "interrotto" if interrotto else "fallito",
                                           "stop" if interrotto else "eccezione", diagnostica_id)
                raise
        if ok:
            with _blocco:
                s = stato(strict=True)
                _registra_acquisizione(s, v)
                _evento_trasferimento(s, v, "completato", "sostituita_copia_peggiore" if v.get("sostituito")
                                      else "acquisizione_registrata", diagnostica_id)
                salva_stato(s)
            riuscite.append(v)
            _notifica_acquisizione(v, dopo, app)
        else:
            interrotto = _interrotto(stop)
            codice = {
                "video incompleto: zona di dati vuoti, riprovo al prossimo giro": "video_dati_vuoti",
                "video non leggibile, riprovo al prossimo giro": "video_non_leggibile",
                "file cambiato durante il controllo": "video_cambiato_durante_controllo",
                qualita.DECODE_STRUMENTI: "strumenti_video_mancanti",
                qualita.DECODE_DURATA: "video_metadati_non_leggibili",
                qualita.DECODE_ERRORE: "video_non_riproducibile",
                qualita.DECODE_TEMPO: "verifica_video_non_completata",
                qualita.DECODE_STOP: "verifica_video_interrotta",
            }.get(motivo[0] if motivo else "", "trasferimento_non_completato")
            _salva_evento_trasferimento(v, "interrotto" if interrotto else "fallito",
                                       "stop" if interrotto else codice, diagnostica_id)
    if not _interrotto(stop):
        for sorg in {v["cartella"] for v in riuscite if v["modo"] == "sposta"}:
            _pulisci_cartelle(sorg)
    return riuscite


_in_corso = threading.Lock()   # un giro alla volta: un trasferimento può durare più dell'intervallo tra due controlli


def in_corso():
    return _in_corso.locked()


_esaminata = False   # da quando il programma è aperto: prima, i motivi mostrati sono quelli dell'ultima volta


def esaminata():
    return _esaminata


def raccogli(destinazione, log=print, avanzamento=None, adesso=None, stop=None, app=None, dopo=None):
    """Un giro completo; stop interrompe i trasferimenti senza eliminare gli originali."""
    if _interrotto(stop):
        return [], list(stato()["da_controllare"].values())
    from core import coordinatore
    with coordinatore.lavoro("Raccolta: controllo i file nuovi", app, stop):
        if not _in_corso.acquire(blocking=False):
            raise coordinatore.Occupato("Raccolta già in corso")
        try:
            attuale = _destinazione_attuale()
            if attuale and not _stessa_destinazione(destinazione, attuale):
                raise OSError("Destinazione cambiata: avvia una nuova Raccolta")
            return _raccogli(destinazione, log, avanzamento, adesso, stop, app, dopo)
        finally:
            _in_corso.release()


def _raccogli(destinazione, log, avanzamento, adesso, stop=None, app=None, dopo=None):
    global _esaminata
    if _interrotto(stop):
        return [], list(stato()["da_controllare"].values())
    riusciti = _recupera_acquisizioni(log, dopo, app, stop)
    if _interrotto(stop):
        return riusciti, list(stato(strict=True)["da_controllare"].values())
    _recupera_sostituzioni(log)
    _recupera_annullamenti(log)
    s = stato(strict=True)
    try:
        pronti, dubbi = esamina(destinazione, s, adesso, stop=stop, app=app)
    except InterruptedError:
        if _interrotto(stop):
            return riusciti, list(s["da_controllare"].values())
        raise
    if _interrotto(stop):
        return riusciti, list(s["da_controllare"].values())
    with _blocco:
        s = stato(strict=True)
        for d in dubbi:
            if d["sorgente"] not in s["ignorati"]:
                precedente = s["da_controllare"].get(d["sorgente"], {})
                precedente_senza_revisione = {k: v for k, v in precedente.items() if k != "revisione"}
                revisione = precedente.get("revisione") if precedente_senza_revisione == d else None
                s["da_controllare"][d["sorgente"]] = dict(d, revisione=revisione or secrets.token_hex(16))
        # tolgo dai «da controllare» quelli che non esistono più
        s["da_controllare"] = {k: v for k, v in s["da_controllare"].items() if os.path.exists(k)}
        salva_stato(s)
    _esaminata = True
    riusciti.extend(esegui(pronti, log, avanzamento, stop=stop, adesso=adesso, app=app, dopo=dopo))
    if qualita.automatica() and not _interrotto(stop):
        try:
            sistema_doppioni(destinazione, log, stop, app)
        except Exception:
            logging.exception("Raccolta: doppioni dei film")
    if riusciti:
        log(f"Raccolti {len(riusciti)} file in {destinazione}.")
    return riusciti, list(stato()["da_controllare"].values())


# --------------------------------------------------------------------------- scelte sui file da controllare
def conferma(voce, stop=None, app=None, dopo=None, log=print, seguito=()):
    """Va bene il nome proposto: lo sposto, rispettando l'eventuale chiusura. [seguito]: i suoi sottotitoli, solo se il video è andato."""
    if _interrotto(stop):
        return []
    from core import coordinatore
    with coordinatore.lavoro("Raccolta: conferma file", app, stop), _in_corso:
        with _blocco:
            corrente = stato(strict=True)["da_controllare"].get(voce.get("sorgente"))
            if corrente != voce or not confermabile(voce, _destinazione_attuale()):
                raise OSError("La proposta è cambiata: ricontrolla il file prima di confermare")
            if not any(_stessa_destinazione(voce.get("cartella"), c["percorso"])
                       and _dentro(voce["sorgente"], c["percorso"])
                       and c.get("modo", "sposta") == voce.get("modo")
                       and not conflitto(c["percorso"], _destinazione_attuale())
                       for c in cartelle()):
                raise OSError("Cartella di origine o destinazione cambiata")
        c = catalogo.correzioni()
        c["conferma"].add(voce["rel"])
        catalogo.salva_correzioni(c)
        fatti = esegui([voce], log, stop=stop, app=app, dopo=dopo)
        if fatti and seguito:
            fatti += esegui(seguito, log, stop=stop, app=app)
        return fatti


def sostituisci(voce, stop=None, app=None, dopo=None, log=print):
    """Scelta della persona su un film che c'è già: la copia nuova prende il posto di quella attuale, che va in
    quarantena. La prova di riproduzione serve sempre: un file rovinato non sostituisce niente."""
    if _interrotto(stop):
        return []
    from core import coordinatore
    with coordinatore.lavoro("Raccolta: sostituisco un film", app, stop), _in_corso:
        with _blocco:
            corrente = stato(strict=True)["da_controllare"].get(voce.get("sorgente"))
            if corrente != voce or not voce.get("sostituisce") or not confermabile(voce, _destinazione_attuale()):
                raise OSError("La proposta è cambiata: ricontrolla il file prima di confermare")
        ostacolo = qualita.vietato(voce["sostituisce"]["percorso"], app) or qualita.riproducibile(voce["sorgente"], stop=stop, app=app)
        if ostacolo:
            raise OSError(ostacolo)
        v = dict(voce, sostituisce=dict(voce["sostituisce"], autorizzata="a mano"))
        return esegui([v], log, stop=stop, app=app, dopo=dopo)


def sistema_doppioni(destinazione, log=print, stop=None, app=None):
    """Film presenti in più copie: mette in quarantena solo quelle nettamente superate da un'altra."""
    tolte = []
    for g in qualita.doppioni(destinazione, stop):
        for c in g["copie"]:
            if _interrotto(stop) or not qualita.automatica():
                return tolte
            if not c["superata_da"]:
                continue
            with attivita.lavoro(f"Raccolta: doppione di {g['titolo']} ({g['anno']})") as lav:
                try:
                    qualita.togli_copia(c, [x for x in g["copie"] if x["percorso"] == c["superata_da"]], app, stop)
                    tolte.append(c["percorso"])
                    log(f"Doppione in quarantena: {os.path.basename(c['percorso'])}")
                except OSError as exc:
                    attivita.non_riuscito(lav, f"non completato: {exc}")
    archivio = getattr(app, "archivio_media", None)
    if tolte and archivio is not None:
        app.after(0, archivio.carica)
    return tolte


def rinomina_serie(voce, nome, *, verifica_revisione=False):
    """Il nome della serie era sbagliato: lo correggo (vale anche per le prossime volte) e ricontrollo."""
    with _blocco:
        if verifica_revisione:
            corrente = stato(strict=True)["da_controllare"].get(voce["sorgente"])
            if not corrente or not voce.get("revisione") or corrente.get("revisione") != voce["revisione"]:
                return False
        a = catalogo.analizza(voce["rel"])
        if a.get("serie"):
            c = catalogo.correzioni()
            c["serie"][catalogo.chiave(a["serie"])] = nome
            catalogo.salva_correzioni(c)
            return True
        return False


def ignora(voce, *, verifica_revisione=False):
    with _blocco:
        s = stato(strict=True)
        if verifica_revisione:
            corrente = s["da_controllare"].get(voce["sorgente"])
            if not corrente or not voce.get("revisione") or corrente.get("revisione") != voce["revisione"]:
                return False
        if voce["sorgente"] not in s["ignorati"]:
            s["ignorati"].append(voce["sorgente"])
        s["da_controllare"].pop(voce["sorgente"], None)
        salva_stato(s)
        return True


def annulla(operazione, stop=None, app=None):
    """Undo only a recorded operation; retain files and history on uncertainty."""
    from core import coordinatore
    with coordinatore.lavoro("Raccolta: annullamento", app, stop), _in_corso, _blocco:
        if _interrotto(stop):
            raise InterruptedError("Annullamento interrotto")
        s = stato(strict=True)
        if operazione not in s["storico"]:
            raise OSError("Operazione non presente nello storico")
        da, a = operazione["a"], operazione["da"]
        if operazione.get("sostituito") and not qualita.in_quarantena(operazione["sostituito"].get("cartella")):
            raise OSError("La copia di prima non è più in quarantena: annullando resteresti senza il film")
        if operazione.get("sostituito") and operazione.get("identita") and _annullato_a_meta(operazione):
            return _chiudi_annullamento(s, operazione)
        if operazione.get("gia_presente"):
            # Never delete a destination that existed before acquisition.
            if operazione["modo"] == "sposta":
                raise OSError("Ripristino duplicato da verificare manualmente")
        elif operazione["modo"] == "copia":
            prima, altra = _impronta_temporaneo(da), _impronta_temporaneo(a)
            if not prima[1] or list(prima) != operazione.get("identita"):
                raise OSError("Identità del file acquisito non verificabile: revisione manuale")
            if (prima[:2] == altra[:2] or not _file_identici(da, a, stop)
                    or not _temporaneo_immutato(da, prima)
                    or not _temporaneo_immutato(a, altra)):
                raise OSError("File diversi o modificati: annullamento non eseguito")
            if _interrotto(stop):
                raise InterruptedError("Annullamento interrotto")
            if not _temporaneo_immutato(da, prima) or not _temporaneo_immutato(a, altra):
                raise OSError("File cambiati prima della cancellazione")
            os.remove(da)
        elif operazione["modo"] == "sposta":
            prima = _impronta_temporaneo(da)
            if not prima[1] or list(prima) != operazione.get("identita"):
                raise OSError("Identità del file acquisito non verificabile: revisione manuale")
            if os.path.lexists(a):
                raise OSError("Destinazione del ripristino già presente")
            voce = {"sorgente": da, "destinazione": a, "modo": "sposta",
                    "dimensione": prima[2], "rel": os.path.basename(da)}
            if not _temporaneo_immutato(da, prima) or not trasferisci(voce, stop=stop, identita_attesa=prima):
                raise OSError("Ripristino non completato")
        else:
            raise OSError("Modalità di annullamento sconosciuta")
        return _chiudi_annullamento(s, operazione)


def _chiudi_annullamento(s, operazione):
    """Il file nuovo è già tornato nei download. L'operazione resta nello storico finché la copia di prima non è al suo posto:
    se il PC si spegne qui, il giro dopo la ritrova e finisce."""
    prima_copia = operazione.get("sostituito")
    s["fatti"].pop(operazione["da"], None)
    if operazione["da"] not in s["ignorati"]:
        s["ignorati"].append(operazione["da"])
    if prima_copia:
        salva_stato(s)
        try:
            qualita.rimetti(prima_copia["cartella"])
        except (OSError, ValueError, KeyError, TypeError):
            logging.exception("Raccolta: copia precedente non ripristinata")
            return "La copia di prima è ancora da parte: rimettila da Impostazioni › Spazio sul disco."   # resta nello storico: ci riprova il giro dopo
    s["storico"] = [o for o in s["storico"] if o != operazione]
    salva_stato(s)
    return ""


def _annullato_a_meta(o):
    return bool(o.get("sostituito") and not os.path.lexists(o["a"]) and os.path.isfile(o["da"]) and os.path.getsize(o["da"]) == o["identita"][2]
                and qualita.in_quarantena(o["sostituito"].get("cartella")))


def _recupera_annullamenti(log=print):
    """Annullamenti rimasti a metà: il film nuovo è nei download, quello di prima in quarantena e nella libreria non c'è niente."""
    with _blocco:
        s = stato(strict=True)
        for o in [o for o in s.get("storico") or [] if o.get("sostituito")]:
            try:
                if _annullato_a_meta(o) and not _chiudi_annullamento(s, o):
                    log(f"Annullamento completato: {os.path.basename(o['a'])}")
            except (OSError, KeyError, TypeError, IndexError):
                logging.exception("Raccolta: annullamento da completare")


# --------------------------------------------------------------------------- «da controllare» sul telefono
def avvisa_telefono(dubbi, massimo=3, app=None, stop=None):
    """Per i file «da controllare» manda sul telefono (ntfy) una notifica con «Va bene» e «Lascia stare», una sola
    volta per file e al massimo `massimo` per giro. Restituisce quante ne ha mandate."""
    from core import notifiche_tel, lingua
    if not notifiche_tel.attive():
        return 0
    attesa = dict(impostazioni.carica().get("racc_da_confermare") or {})
    ancora = stato()["da_controllare"]
    # Old notifications cannot approve newly reassigned destinations.
    attesa = {t: v for t, v in attesa.items() if isinstance(v, dict)
              and v.get("sorgente") in ancora
              and ancora[v["sorgente"]].get("revisione") == v.get("revisione")
              and not ancora[v["sorgente"]].get("richiede_verifica")}
    gia = {v["sorgente"] for v in attesa.values()}
    mandate = 0
    for v in dubbi:
        if _interrotto(stop):
            break
        if mandate >= massimo:
            break
        corrente = ancora.get(v["sorgente"])
        if (v["sorgente"] in gia or not corrente or corrente.get("richiede_verifica")
                or any(corrente.get(k) != v.get(k) for k in ("nuovo", "destinazione", "dimensione", "modo"))):
            continue
        codice = secrets.token_hex(4)
        attesa[codice] = {"sorgente": v["sorgente"], "revisione": corrente.get("revisione")}
        testo = os.path.basename(v["rel"]) + (f"\n→ {v['nuovo']}" if v.get("nuovo") else "") + \
            f"\n{v.get('motivo', '')}"
        pulsanti = ([(lingua.t("notifica.raccolta.ok"), f"racc:ok:{codice}")] if v.get("nuovo") else []) + \
            [(lingua.t("notifica.raccolta.no"), f"racc:no:{codice}")]
        notifiche_tel.invia_con_pulsanti(lingua.t("notifica.raccolta.titolo"), testo, pulsanti, stop=stop, app=app)
        mandate += 1
    impostazioni.imposta("racc_da_confermare", dict(list(attesa.items())[-100:]))
    return mandate


def gestisci_risposte(risposte, dopo=None, app=None, stop=None):
    """Le risposte toccate sul telefono: «racc:ok:<codice>» porta il file, «racc:no:<codice>» lo lascia stare.
    `dopo(file portati)` serve per aggiornare la libreria. Restituisce quante risposte ha gestito."""
    if stop is None and app is not None:
        stop = getattr(app, "_chiusura", None)
    attesa = dict(impostazioni.carica().get("racc_da_confermare") or {})
    st = stato()
    da_portare, gestite = [], 0
    for testo in risposte:
        parti = str(testo).strip().split(":")
        if len(parti) != 3 or parti[0] != "racc":
            continue
        conferma_attesa = attesa.pop(parti[2], None)
        if not isinstance(conferma_attesa, dict):
            continue
        v = st["da_controllare"].get(conferma_attesa.get("sorgente"))
        if (not v or v.get("richiede_verifica")
                or v.get("revisione") != conferma_attesa.get("revisione")):
            continue   # già sistemato oppure proposta non più valida
        gestite += 1
        if parti[1] == "ok" and v.get("nuovo"):
            da_portare.append(v)
        elif parti[1] == "no":
            if not ignora(v, verifica_revisione=True):
                gestite -= 1
    impostazioni.imposta("racc_da_confermare", attesa)
    if da_portare:
        from core import coordinatore

        def lavora():
            for v in da_portare:
                if _interrotto(stop):
                    return
                try:
                    # Keep an accepted phone confirmation pending until a slot
                    # opens; cancellation still stops the worker cooperatively.
                    while not _interrotto(stop):
                        try:
                            riusciti = conferma(v, stop=stop, app=app)
                            break
                        except coordinatore.Occupato:
                            if stop is not None:
                                stop.wait(1)
                            else:
                                time.sleep(1)
                    else:
                        return
                    if riusciti and dopo and not _interrotto(stop):
                        dopo(riusciti)
                except InterruptedError:
                    return
                except Exception:
                    logging.exception("raccolta dal telefono")
        if app is not None:
            from core import ciclo_vita
            ciclo_vita.avvia_thread(app, stop or app._chiusura, lavora, nome="raccolta-telefono")
        elif not _interrotto(stop):
            threading.Thread(target=lavora, daemon=True, name="raccolta-telefono").start()
    return gestite
