"""Statistiche: quanto guardi, cosa guardi di più, quanto spazio occupa la libreria."""

import collections
import datetime as dt
import os
import re
import shutil

from core import visti


def _dimensioni(cartella):
    """{("Serie TV"|"Anime"|"Film", nome): byte}. Per i film il nome è il file."""
    out = collections.Counter()
    for radice in ("Serie TV", "Anime", "Film"):
        base = os.path.join(cartella, radice)
        if not os.path.isdir(base):
            continue
        for nome in os.listdir(base):
            p = os.path.join(base, nome)
            if os.path.isfile(p):
                try:
                    out[(radice, os.path.splitext(nome)[0])] += os.path.getsize(p)
                except OSError:
                    pass
                continue
            for r, _, files in os.walk(p):
                for f in files:
                    try:
                        out[(radice, nome)] += os.path.getsize(os.path.join(r, f))
                    except OSError:
                        pass
    return out


def nomi_uniti(voci):
    """Lo stesso titolo scritto in due modi (inglese e italiano, maiuscole diverse) conta una volta sola, con il nome della libreria."""
    from core import catalogo, identificazioni
    ufficiale = {}
    try:
        for g in identificazioni.gruppi_serie_non_ambigui(identificazioni.gruppi_serie()).values():
            for n in g["nomi"]:
                ufficiale[catalogo.chiave(n)] = g["principale"]
    except Exception:   # senza identificazioni restano i nomi com'erano
        pass
    somme, nomi = collections.Counter(), {}
    for nome, valore in voci:
        vero = ufficiale.get(catalogo.chiave(nome), nome)
        k = catalogo.chiave(vero)
        nomi.setdefault(k, vero)
        somme[k] += valore
    return [(nomi[k], v) for k, v in somme.most_common()]


def riepilogo_riproduzione(giorni, oggi=None):
    """Aggrega secondi reali di Playback Reporting in periodi giornalieri e comparabili."""
    oggi = oggi or dt.date.today()
    secondi = collections.Counter()
    for data, durata in giorni or []:
        try:
            giorno = dt.date.fromisoformat(str(data)[:10])
            valore = max(0, int(float(durata or 0)))
        except (TypeError, ValueError):
            continue
        if giorno <= oggi and (oggi - giorno).days < 180:
            secondi[giorno] += valore

    def minuti_da(a, b):
        return round(sum(v for g, v in secondi.items() if a <= g <= b) / 60)

    per_giorno = []
    per_mese = collections.Counter()
    for offset in range(179, -1, -1):
        giorno = oggi - dt.timedelta(days=offset)
        valore = secondi.get(giorno, 0)
        if offset < 30:
            per_giorno.append((giorno.strftime("%d/%m"), round(valore / 60)))
        per_mese[giorno.strftime("%Y-%m")] += valore

    mesi = []
    anno, mese = oggi.year, oggi.month
    for _ in range(6):
        chiave = f"{anno:04d}-{mese:02d}"
        mesi.insert(0, (chiave, round(per_mese.get(chiave, 0) / 60)))
        mese -= 1
        if mese == 0:
            anno, mese = anno - 1, 12

    return {
        "minuti_oggi": minuti_da(oggi, oggi),
        "minuti_7": minuti_da(oggi - dt.timedelta(days=6), oggi),
        "minuti_7_precedenti": minuti_da(oggi - dt.timedelta(days=13), oggi - dt.timedelta(days=7)),
        "minuti_30": minuti_da(oggi - dt.timedelta(days=29), oggi),
        "minuti_30_precedenti": minuti_da(oggi - dt.timedelta(days=59), oggi - dt.timedelta(days=30)),
        "per_giorno": per_giorno,
        "per_mese": mesi,
        "disponibile": True,
    }


def normalizza_cronologia(voci):
    """Converte le sessioni recenti del plugin in righe pronte per l'interfaccia."""
    out = []
    for data, titolo, tipo, dispositivo, secondi in voci or []:
        try:
            istante = dt.datetime.fromisoformat(str(data).replace("Z", "+00:00"))
            data_it = istante.astimezone().strftime("%d/%m/%Y %H:%M")
        except (TypeError, ValueError):
            data_it = str(data or "")[:16]
        out.append({
            "data": data_it,
            # il nome dell'episodio può essere quello del file, con serie e numero già scritti prima
            "titolo": re.sub(r"(?i)^(.+? - s\d+e\d+ - )\1", r"\1", str(titolo or "Contenuto senza titolo")),
            "tipo": "Film" if str(tipo).lower() == "movie" else "Episodio" if str(tipo).lower() == "episode" else str(tipo or "Video"),
            "dispositivo": str(dispositivo or "Dispositivo non indicato"),
            "durata": ore(round(max(0, float(secondi or 0)) / 60)),
        })
    return out


def calcola(cartella, oggi=None, riproduzione=None):
    oggi = oggi or dt.date.today()
    d = visti.carica()
    st = {"episodi_visti": sum(len(v.get("episodi", {})) for v in d["serie"].values()),
          "film_visti": len(d["film"]), "minuti": 0, "minuti_30": None, "per_serie": [], "per_mese": [],
          "periodi_disponibili": False, "totale_esatto": False, "minuti_oggi": None, "minuti_7": None,
          "minuti_7_precedenti": None, "minuti_30_precedenti": None, "per_giorno": [],
          "spazio": [], "spazio_tot": 0, "disco": None}
    # Le visioni registrate sono durate effettive; non stimiamo la visione
    # moltiplicando la durata completa del contenuto per il contatore di riproduzione.
    if riproduzione is not None and riproduzione.get("giorni") is not None:
        periodi = riepilogo_riproduzione(riproduzione.get("giorni"), oggi)
        st.update(periodi)
        st["periodi_disponibili"] = True
        if riproduzione.get("secondi_totali") is not None:
            st["minuti"] = round(max(0, float(riproduzione["secondi_totali"])) / 60)
            st["totale_esatto"] = True
    # ultimi 6 mesi, anche quelli a zero
    anno, mese = oggi.year, oggi.month
    for _ in range(6):
        chiave = f"{anno:04d}-{mese:02d}"
        st["per_mese"].insert(0, (chiave, 0))
        mese -= 1
        if mese == 0:
            anno, mese = anno - 1, 12
    if st["periodi_disponibili"]:
        st["per_mese"] = periodi["per_mese"]
    if cartella and os.path.isdir(cartella):
        dim = _dimensioni(cartella)
        st["spazio_tot"] = sum(dim.values())
        st["spazio"] = [(nome, tipo, b) for (tipo, nome), b in dim.most_common(10)]
        try:
            u = shutil.disk_usage(cartella)
            st["disco"] = {"totale": u.total, "libero": u.free}
        except OSError:
            pass
    # episodi visti per serie (anche quelli segnati a mano)
    st["episodi_per_serie"] = nomi_uniti((v.get("nome") or k, len(v.get("episodi", {}))) for k, v in d["serie"].items())[:10]
    return st


def ore(minuti):
    h, m = divmod(int(minuti or 0), 60)
    return f"{h} h {m:02d} min" if h else f"{m} min"


MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]


def nome_mese(chiave):
    a, m = chiave.split("-")
    return f"{MESI[int(m) - 1]} {a[2:]}"
