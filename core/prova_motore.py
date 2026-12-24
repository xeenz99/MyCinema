"""Prova del motore: alcuni video della libreria preparati davvero, come quando si guarda."""
import logging
import os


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
