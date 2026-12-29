"""I video che cambiano proporzioni strada facendo (WandaVision, le scene IMAX): le bande nere tratto per tratto.

`conversione.bande` guarda venti momenti e tiene solo le bande presenti in tutti: una scena a schermo pieno e il formato scelto
non toglie più niente. Qui si guardano tutti i fotogrammi chiave, una volta sola e in sottofondo, e si tiene l'elenco dei tratti.
Nel dubbio vincono sempre le bande più piccole: meglio un bordo nero che un pezzo d'immagine tagliato."""
import logging
import os
import re
import threading

from core import android, controllo_file, registri, segmenti

VERSIONE = 1
BREVE = 8          # secondi: bande più larghe per meno di così sono una scena buia, non un altro formato
TROPPI = 300       # cambi: oltre, non è un film che cambia formato
_blocco = threading.RLock()
_prima = set()     # chiesti da chi sta guardando: passano davanti


def _file():
    return os.path.join(android.cartella_dati(), "proporzioni.json")


def noti(percorso):
    """[[da, ai lati, sopra e sotto]] dei tratti; [] se le bande sono sempre uguali; None se il file non è mai stato guardato."""
    k = segmenti._chiave(percorso)
    with _blocco:
        voce = registri.leggi(_file(), dict).get(k) if k else None
    if not isinstance(voce, dict) or voce.get("v") != VERSIONE or not isinstance(voce.get("tratti"), list):
        return None
    try:
        tratti = [[float(da), int(lato), int(sopra)] for da, lato, sopra in voce["tratti"]]
    except (TypeError, ValueError):
        return None
    return tratti if all(lato >= 0 and sopra >= 0 for _, lato, sopra in tratti) else None


def ricorda(percorso, tratti):
    k = segmenti._chiave(percorso)
    if k is None:
        return
    with _blocco:
        voci = {x: v for x, v in registri.per_modificare(_file(), dict).items()
                if os.path.exists(x.rsplit("|", 1)[0]) or not os.path.isdir(os.path.dirname(os.path.dirname(x)))}
        voci[k] = {"v": VERSIONE, "tratti": tratti}
        registri.scrivi(_file(), voci)
        _prima.discard(percorso)


def chiedi(percorso):
    """Qualcuno ha scelto un formato per questo video: si guarda prima degli altri, ma sempre in sottofondo."""
    with _blocco:
        if noti(percorso) is None:
            _prima.add(percorso)


def _misura(crop, largo, alto):
    """Le bande di un quadro: (ai lati, sopra e sotto); None se è troppo buio per dirlo."""
    w, h, x, y = crop
    if w < largo * .5 or h < alto * .5:
        return None
    return min(x, largo - x - w), min(y, alto - y - h)


def _guarda(percorso, largo, alto, stop=None, ritmo=None, da=None, a=None):
    """[(secondi, bande)] dei fotogrammi chiave, o di tutti quelli tra [da] e [a]; None se non si è riusciti."""
    ffmpeg = controllo_file._strumento("ffmpeg")
    if not ffmpeg:
        return None
    pezzo = ["-ss", f"{da:.3f}", "-to", f"{a:.3f}", "-copyts"] if da is not None else ["-skip_frame", "nokey"]
    dati = segmenti._leggi_binario([ffmpeg, "-v", "error", "-nostdin", "-threads", "2", *pezzo, "-i", percorso, "-map", "0:v:0", "-an", "-sn", "-fps_mode", "passthrough",
                                    "-vf", "cropdetect=limit=0.094:round=2:reset=1:skip=0,metadata=mode=print:file=-", "-f", "null", "-"], 5400, stop, ritmo)
    if dati is None:
        return None
    fuori = []
    for blocco in dati.decode("utf-8", "replace").split("frame:")[1:]:
        tempo = re.search(r"pts_time:(-?[\d.]+)", blocco)
        crop = [re.search(rf"cropdetect\.{c}=(-?\d+)", blocco) for c in "whxy"]
        if tempo:
            fuori.append((float(tempo[1]), _misura([int(c[1]) for c in crop], largo, alto) if all(crop) else None))
    return fuori


def livelli(misure, largo, alto):
    """I formati veri del video: bande identiche in tanti quadri e in più punti. Quelle di una scena buia cambiano ogni volta."""
    conti, giri, prima = {}, {}, None
    for m in misure:
        if m is not None:
            conti[m] = conti.get(m, 0) + 1
            giri[m] = giri.get(m, 0) + (m != prima)
        prima = m
    buoni = sum(conti.values())
    fuori = [(0, 0)]
    for m in sorted(conti, key=conti.get, reverse=True):
        lato, sopra = (x // 2 * 2 if x > lungo * .01 else 0 for x, lungo in zip(m, (largo, alto)))
        if conti[m] >= 6 and (giri[m] >= 3 or conti[m] >= buoni * .05) and all(
                abs(lato - v[0]) > largo * .01 or abs(sopra - v[1]) > alto * .01 for v in fuori):
            fuori.append((lato, sopra))
    return fuori


def _livello(m, tutti, largo, alto):
    """Il formato più stretto che non taglia niente di questo quadro."""
    adatti = [v for v in tutti if v[0] <= m[0] + 2 and v[1] <= m[1] + 2]
    return max(adatti, key=lambda v: 1 - (1 - 2 * v[0] / largo) * (1 - 2 * v[1] / alto))


def _minimo(*voci):
    return min(v[0] for v in voci), min(v[1] for v in voci)


def tratti(quadri, largo, alto, durata, uguale=None):
    """[(secondi, bande)] dei fotogrammi chiave → [[da, lato, sopra]]. [uguale](da, a, formato): tra due fotogrammi chiave resta quel formato?
    Si può cambiare solo in un fotogramma chiave: se il cambio cade in mezzo, fino al prossimo valgono le bande più piccole."""
    if not quadri:
        return []
    tutti = livelli([m for _, m in quadri], largo, alto)
    tempi = [t for t, _ in quadri] + [durata]
    voci = [None if m is None else _livello(m, tutti, largo, alto) for _, m in quadri]
    for i in [n for n, v in enumerate(voci) if v is None]:   # troppo buio: come quelli accanto, il più prudente dei due
        vicini = [next((v for v in lista if v is not None), None) for lista in (reversed(voci[:i]), voci[i + 1:])]
        vicini = [v for v in vicini if v is not None]
        voci[i] = _minimo(*vicini) if vicini else (0, 0)

    def giri():
        i = 0
        while i < len(voci):
            j = i
            while j < len(voci) and voci[j] == voci[i]:
                j += 1
            yield i, j
            i = j
    for i, j in list(giri()):
        accanto = [voci[n] for n in (i - 1, j) if 0 <= n < len(voci)]
        if accanto and tempi[j] - tempi[i] < BREVE:
            voci[i:j] = [_minimo(voci[i], *accanto)] * (j - i)
    finali = list(voci)
    for n in range(len(voci) - 1):
        if voci[n + 1] != voci[n] and not (uguale is not None and uguale(tempi[n], tempi[n + 1], voci[n], tutti)):
            finali[n] = _minimo(voci[n], voci[n + 1])
    fuori = []
    for t, v in zip(tempi, finali):
        if not fuori or fuori[-1][1:] != list(v):
            fuori.append([round(t, 3) if fuori else 0.0, *v])
    return fuori if len(fuori) <= TROPPI else [[0.0, *_minimo(*finali)]]


def guarda(percorso, info, stop=None, ritmo=None, avanti=None):
    """I tratti di un video; [] se bastano le bande di sempre; None se non si è potuto finire."""
    from core import conversione
    v = info.get("video") or {}
    largo, alto, durata = v.get("larghezza") or 0, v.get("altezza") or 0, float(info.get("durata") or 0) * 60
    # Il PC può togliere le bande solo a questi, senza rifare il video.
    if not (largo and alto and durata) or v.get("codec") not in ("h264", "hevc") or not conversione.fotogrammi_chiave(percorso):
        return []
    viste, riuscito = conversione.momenti(percorso, info, ritmo)
    if not riuscito:
        return None
    misure = [_misura((x2 - x1, y2 - y1, x1, y1), largo, alto) for x1, y1, x2, y2 in viste]
    if not misure or all(max(m[n] for m in misure) - min(m[n] for m in misure) <= lungo * .01 for n, lungo in ((0, largo), (1, alto))):
        return []

    def fermo():
        return (stop is not None and stop.is_set()) or (avanti is not None and not avanti())
    if fermo():
        return None
    quadri = _guarda(percorso, largo, alto, stop, ritmo)
    if quadri is None:
        return None

    def uguale(da, a, formato, tutti):
        vicini = None if stop is not None and stop.is_set() else _guarda(percorso, largo, alto, stop, ritmo, da + .05, a - .02)
        return bool(vicini) and all(m is None or _livello(m, tutti, largo, alto) == formato for _, m in vicini)
    esito = tratti(quadri, largo, alto, durata, uguale)
    return None if stop is not None and stop.is_set() else esito


def da_fare(percorsi):
    """I video mai guardati, nell'ordine dato; davanti quelli chiesti."""
    with _blocco:
        prima = [p for p in _prima if os.path.isfile(p)]
        fatti = registri.leggi(_file(), dict)
    return [p for p in dict.fromkeys([*prima, *percorsi])
            if (k := segmenti._chiave(p)) and not (isinstance(fatti.get(k), dict) and fatti[k].get("v") == VERSIONE)]


def lavora(percorsi, stop=None, avanzamento=None, massimo=None, ritmo=None, avanti=None):
    from core import diretto
    fatti = 0
    for p in da_fare(percorsi)[:massimo]:
        if (stop is not None and stop.is_set()) or (avanti is not None and not avanti()):
            break
        if avanzamento:
            avanzamento(os.path.splitext(os.path.basename(p))[0])
        firma, info = segmenti._firma_lavoro(p), diretto.tracce(p)
        if info is None:
            continue
        esito = guarda(p, info, stop, ritmo, avanti)
        if esito is None or firma is None or segmenti._firma_lavoro(p) != firma:
            continue
        if len(esito) > 1:
            logging.info("proporzioni: %d tratti in %s", len(esito), os.path.basename(p))
        ricorda(p, esito)
        fatti += 1
    return fatti
