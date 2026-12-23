"""MyCinema senza Jellyfin: prima si copia quello che sa solo lui, poi si smette di chiamarlo.

Un interruttore solo («senza_jellyfin»). Jellyfin non viene toccato: né i suoi dati, né il programma. Spegnendo
l'interruttore si torna come prima; quando si è convinti lo si disinstalla da Windows."""
import logging
import os

from core import impostazioni, profili


def attiva():
    return bool(impostazioni.carica().get("senza_jellyfin"))


def righe_visioni():
    """Tutte le visioni di Playback Reporting del profilo attivo; None se il plugin non c'è o non risponde."""
    from uuid import UUID
    from core import streaming
    if "Playback Reporting" not in streaming.plugin_installati():
        return None
    uid = UUID(streaming._id_utente(streaming.token_attivo())).hex
    r = streaming._richiesta("POST", "/user_usage_stats/submit_custom_query",
                             {"CustomQueryString": "SELECT DateCreated, ItemName, ItemType, DeviceName, PlayDuration, ClientName FROM PlaybackActivity "
                              f"WHERE UserId = '{uid}' COLLATE NOCASE ORDER BY DateCreated", "ReplaceUserId": False}, token=streaming.token_attivo(), timeout=60) or {}
    return [x for x in r.get("results") or [] if isinstance(x, (list, tuple)) and len(x) >= 6]


def _segmenti(file, log, stop, leggi):
    """Sigle e titoli di coda già trovati da Jellyfin, anche quelli corretti a mano."""
    from core import segmenti, streaming
    copiati = 0
    for n, p in enumerate(file):
        if stop is not None and stop.is_set():
            break
        if n % 25 == 0:
            log(f"Sigle: {n} file su {len(file)}")
        if segmenti.noti(p):
            continue
        item = streaming._id_di({"percorso": p})
        trovati = leggi(item, streaming.token_attivo()) if item else []
        if trovati and segmenti.ricorda(p, trovati, "jellyfin"):
            copiati += 1
    return copiati


def copia(analisi, film, leggi_segmenti, log=logging.info, stop=None):
    """Copia nel profilo attivo visti, riprese, storico e sigle. Si può ripetere: non crea doppioni.

    Ritorna {"visti", "riprese", "visioni", "sigle"}; «visioni» è None se Jellyfin non teneva lo storico."""
    from core import riprese, streaming, visioni, visti
    if not streaming.token_disponibile():
        raise RuntimeError("Questo profilo non è collegato a Jellyfin: non c'è niente da copiare.")
    log("Copio visti e punti di ripresa")
    attivita = streaming.attivita_jellyfin(solo_lettura=True)
    if attivita is None:
        raise RuntimeError("Jellyfin non risponde: aprilo e riprova. Non ho cambiato niente.")
    esito = {"visti": len(attivita.get("visti") or [])}
    with profili.mantieni_attivo():
        visti.unisci_jellyfin(attivita)
    esito["riprese"] = riprese.importa(attivita.get("continua"))
    log("Copio lo storico delle visioni")
    righe = righe_visioni()
    esito["visioni"] = None if righe is None else visioni.importa(righe)
    file = [p for s in analisi or [] for eps in (s.get("locale") or {}).values() for p in eps.values() if isinstance(p, str) and os.path.isfile(p)]
    file += [f[2] for f in film or [] if os.path.isfile(f[2])]
    esito["sigle"] = _segmenti(file, log, stop, leggi_segmenti)
    return esito


def altri_profili():
    """I profili collegati a Jellyfin diversi da quello attivo: ognuno va copiato da aperto."""
    attivo, copiati = profili.id_attivo(), impostazioni.carica().get("jellyfin_copiato") or {}
    return [p["nome"] for p in profili.elenco() if p["id"] != attivo and p.get("jellyfin_id") and p["id"] not in copiati]


def segna_copiato(esito):
    import time
    copiati = dict(impostazioni.carica().get("jellyfin_copiato") or {})
    copiati[profili.id_attivo()] = dict(esito, quando=time.time())
    impostazioni.imposta("jellyfin_copiato", copiati)


# --------------------------------------------------------------------------- la prova del motore
def _campioni(analisi, film):
    """Pochi file che coprono i casi diversi della libreria, i più pesanti da preparare per primi: [(caso, percorso)]."""
    from core import conversione, diretto
    casi = {}
    percorsi = [f[2] for f in film or []] + [next(iter(eps.values())) for s in analisi or [] for eps in (s.get("locale") or {}).values() if eps]
    for p in percorsi:
        if not isinstance(p, str) or not os.path.isfile(p):
            continue
        info = diretto.tracce(p)
        if not info or not info.get("video"):
            continue
        v, audio = info["video"], (info.get("audio") or [{}])[0].get("codec") or ""
        grande = (v.get("larghezza") or 0) > 2000
        caso = ("4K HDR" if v.get("trasferimento") in conversione.LENTI else "4K") if grande else str(v.get("codec") or "video").upper()
        casi.setdefault(caso, p)
        if str(audio).lower() in ("dts", "truehd"):
            casi.setdefault("audio " + str(audio).upper(), p)
        if len(casi) >= 8:
            break
    ordine = sorted(casi.items(), key=lambda x: (not x[0].startswith("4K"), x[0]))
    return ordine[:6]


def prova(analisi, film, log=logging.info, stop=None, secondi=24):
    """Prepara davvero un tratto di alcuni file, come quando si guarda. [{"caso", "titolo", "ok", "velocita", "errore"}]

    «velocita» 2 vuol dire due volte più svelto della visione. I file si leggono soltanto."""
    import time
    from core import conversione, diretto
    fuori = []
    for caso, p in _campioni(analisi, film):
        if stop is not None and stop.is_set():
            break
        titolo = os.path.splitext(os.path.basename(p))[0][:120]
        log(f"Provo {caso}: {titolo}")
        voce, lavoro = {"caso": caso, "titolo": titolo, "ok": False, "velocita": None, "errore": ""}, None
        try:
            lavoro = conversione.Conversione(p, diretto.tracce(p))
            primo = min(lavoro.pezzi - 1, max(0, lavoro.pezzi // 3))
            inizio, fatti, n = time.monotonic(), 0.0, primo
            lavoro.pezzo(primo)
            pronto = time.monotonic()
            while fatti < secondi and n + 1 < lavoro.pezzi and time.monotonic() - inizio < 60:
                n += 1
                lavoro.pezzo(n)
                fatti += lavoro.tagli[n + 1] - lavoro.tagli[n]
            voce.update(ok=True, attesa=round(pronto - inizio, 1), velocita=round(fatti / max(.05, time.monotonic() - pronto), 1) if fatti else None)
            if voce["velocita"] is not None and voce["velocita"] < 1.1:
                voce.update(ok=False, errore="troppo lento per guardarlo senza interruzioni")
        except Exception as exc:
            logging.exception("prova del motore: %s", caso)
            voce["errore"] = str(exc)[:200]
        finally:
            if lavoro is not None:
                lavoro.chiudi()
        fuori.append(voce)
    return fuori
