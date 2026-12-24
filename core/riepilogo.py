"""Riepilogo della settimana sul telefono (ntfy): cosa hai visto, cosa è arrivato, cosa esce nei prossimi giorni.
Parte una volta alla settimana (di base la domenica sera, o alla prima occasione dopo)."""
import datetime as dt
import os

from core import impostazioni, notifiche_recenti, notifiche_tel, raccolta, visti

GIORNO = 6   # domenica (lunedì = 0)
ORA = 20


def _data(testo):
    try:
        return dt.date.fromisoformat(str(testo)[:10])
    except ValueError:
        return None


def componi(analisi=None, oggi=None):
    """(titolo, testo) del riepilogo degli ultimi 7 giorni."""
    oggi = oggi or dt.date.today()
    da = oggi - dt.timedelta(days=7)
    d = visti.carica()
    # visti
    per_serie = {}
    for v in d["serie"].values():
        n = sum(1 for data in (v.get("episodi") or {}).values() if (_data(data) or dt.date.min) > da)
        if n:
            per_serie[v.get("nome") or "?"] = n
    film = [v.get("nome") for v in d["film"].values() if (_data(v.get("data")) or dt.date.min) > da]
    righe = []
    tot_ep = sum(per_serie.values())
    if tot_ep or film:
        parti = [f"{nome} ({n})" for nome, n in sorted(per_serie.items(), key=lambda x: -x[1])[:5]]
        righe.append(f"👀 Visti: {tot_ep} episodi" + (f" — {', '.join(parti)}" if parti else "")
                     + (f"; {len(film)} film: {', '.join(film[:3])}" if film else ""))
    else:
        righe.append("👀 Questa settimana non hai visto niente.")
    # arrivati
    try:
        storico = raccolta.stato().get("storico") or []
    except Exception:
        storico = []
    arrivati = [x for x in storico if (_data(x.get("quando")) or dt.date.min) > da]
    if arrivati:
        nomi = [os.path.splitext(os.path.basename(x.get("nuovo") or x.get("a") or ""))[0] for x in arrivati]
        righe.append(f"📥 Arrivati: {len(arrivati)} — " + ", ".join(nomi[:4])
                     + (f" e altri {len(nomi) - 4}" if len(nomi) > 4 else ""))
    # in uscita nei prossimi 7 giorni
    uscite = []
    for s in analisi or []:
        p = (s.get("info") or {}).get("prossimo")
        if p and p[3] and oggi <= p[3] <= oggi + dt.timedelta(days=7):
            uscite.append((p[3], f"{s['info'].get('nome') or s['nome']} S{p[0]:02d}E{p[1]:02d}"
                                  f" ({p[3].strftime('%d/%m')})"))
    if uscite:
        righe.append("📅 In uscita: " + ", ".join(t for _, t in sorted(uscite)[:5]))
    return "La tua settimana 🎬", "\n".join(righe)


def da_mandare(adesso=None):
    """True se è il momento: dalla domenica alle 20 in poi, una volta per settimana."""
    adesso = adesso or dt.datetime.now()
    imp = impostazioni.carica()
    if not imp.get("riepilogo_settimana", True):
        return False
    ultimo = _data(imp.get("riepilogo_ultimo") or "")
    if ultimo and (adesso.date() - ultimo).days < 6:
        return False
    return adesso.weekday() == GIORNO and adesso.hour >= ORA or (ultimo and (adesso.date() - ultimo).days >= 8)


def manda(analisi=None):
    titolo, testo = componi(analisi)
    notifiche_recenti.annota(titolo, testo, pagina="statistiche")   # la campanella e l'app Android
    notifiche_tel.invia(titolo, testo)
    impostazioni.imposta("riepilogo_ultimo", dt.date.today().isoformat())
    return testo
