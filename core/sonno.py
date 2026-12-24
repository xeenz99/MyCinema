"""«Sei sveglio?»: nei film, a ogni quarto (25%, 50%, 75%) metto in pausa e chiedo se sei sveglio: basta Play
per continuare. Ogni volta che un episodio parte da solo, sulla TV chiedo «Sei sveglio?» (basta mettere in
pausa qualche secondo e poi Play). Se rispondi, si va avanti. Se non rispondi entro poco più di un minuto metto
in pausa subito e torno dov'eri l'ultima volta che hai fatto qualcosa (risposta, pausa, salto, scelta di un
episodio): quel punto torna da riprendere e gli episodi andati avanti mentre dormivi non risultano visti
(così non te li propongo nemmeno da cancellare).
"""

import json
import os
import time

from core import impostazioni, percorsi_profili

TICK = 10_000_000   # tick Jellyfin per secondo
ATTESA = 75         # secondi per rispondere a «Sei sveglio?» prima della pausa


def _file():
    return percorsi_profili.percorso_personale("sonno.json")


def segnalibri():
    try:
        with open(_file(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def _salva(voci):
    percorso = _file()
    os.makedirs(os.path.dirname(percorso), exist_ok=True)
    temporaneo = percorso + ".tmp"
    try:
        with open(temporaneo, "w", encoding="utf-8") as f:
            json.dump(voci[-10:], f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporaneo, percorso)
    finally:
        try:
            if os.path.exists(temporaneo):
                os.remove(temporaneo)
        except OSError:
            pass


def aggiorna_segnalibro(seg):
    _salva([seg if x["quando"] == seg["quando"] else x for x in segnalibri()])


def titoli_recenti(giorni=7):
    """Titoli degli episodi andati avanti mentre dormivi negli ultimi giorni (da non proporre da cancellare)."""
    limite = time.time() - giorni * 86400
    return {t for x in segnalibri() if x["quando"] >= limite for t in x.get("titoli_avanti", [])}


def togli_segnalibro(quando):
    _salva([s for s in segnalibri() if s["quando"] != quando])


PREFISSO = "mc:"      # gli item delle app MyCinema: dopo c'è il titolo, scritto come lo chiedono loro


def nostro(seg):
    return str(seg.get("item") or "").startswith(PREFISSO)


def titolo_di(item):
    return json.loads(item[len(PREFISSO):])


def sessioni_nostre(elenco, voce):
    """I dispositivi con MyCinema nella forma delle sessioni di Jellyfin; voce(video) dà l'identità del titolo o None."""
    from core import dispositivi
    fuori = []
    for d in elenco:
        if not str(d.get("app") or "").startswith("MyCinema per "):   # TV e telefono; davanti al PC non serve
            continue
        v = d["video"]
        quale = voce(v) if v else None
        if quale is None:
            continue
        item = {"Id": PREFISSO + json.dumps({k: v[k] for k in dispositivi.CAMPI if k in v}, ensure_ascii=False, sort_keys=True), "RunTimeTicks": int(v["durata"] * TICK)}
        if quale["tipo"] == "episodio":
            item.update(Type="Episode", SeriesName=quale["serie"], ParentIndexNumber=quale["stagione"], IndexNumber=quale["episodio"])
        else:
            item.update(Type="Movie", Name=quale["titolo"])
        fuori.append({"Id": PREFISSO + d["id"], "DeviceName": d["nome"], "Client": "App MyCinema", "NowPlayingItem": item,
                      "PlayState": {"PositionTicks": int(v["pos"] * TICK), "IsPaused": v["pausa"], "Sveglio": d.get("sveglio")}})
    return fuori


def e_notte(imp, adesso):
    """L'orario di notte scelto nelle impostazioni, anche a cavallo della mezzanotte."""
    try:
        da, a = (int(o) * 60 + int(m) for o, m in (str(imp.get(k) or v).split(":") for k, v in (("notte_da", "23:00"), ("notte_a", "07:00"))))
    except ValueError:
        da, a = 23 * 60, 7 * 60
    qui = time.localtime(adesso)
    ora = qui.tm_hour * 60 + qui.tm_min
    return da <= ora < a if da < a else ora >= da or ora < a


class Guardiano:
    """Va chiamato ogni minuto con le sessioni di Jellyfin (GET /Sessions)."""

    def __init__(self):
        self.stato = {}   # sessione -> {...}

    @staticmethod
    def _titolo(it):
        if it.get("SeriesName"):
            return f"{it['SeriesName']} S{it.get('ParentIndexNumber') or 0:02d}E{it.get('IndexNumber') or 0:02d}"
        return it.get("Name") or ""

    def controlla(self, sessioni, adesso=None):
        """Restituisce le azioni da fare: [("pausa", sessione, segnalibro)]."""
        adesso = adesso or time.time()
        imp = impostazioni.carica()
        if not imp.get("sonno_attivo", True):
            return []
        attesa = int(imp.get("sonno_attesa_s", ATTESA))
        chiedo = imp.get("sonno_quando", "notte") == "sempre" or e_notte(imp, adesso)   # di giorno si guarda senza domande
        azioni = []
        viste = set()
        for s in sessioni:
            it = s.get("NowPlayingItem")
            if not it or s.get("Client") == "MyCinema":
                continue
            sid = s["Id"]
            viste.add(sid)
            ps = s.get("PlayState") or {}
            pos = (ps.get("PositionTicks") or 0) / TICK
            durata = (it.get("RunTimeTicks") or 0) / TICK
            pausa = bool(ps.get("IsPaused"))
            prima = self.stato.get(sid)
            if prima is None:
                self.stato[sid] = self._nuovo(s, it, pos, adesso)
                continue
            st = prima
            if it["Id"] != st["item"]:
                finito = st["durata"] and st["pos"] >= st["durata"] - max(240, st["durata"] * 0.1)
                if finito:   # l'episodio prima era alla fine: questo è partito da solo
                    st["automatici"].append({"item": st["item"], "titolo": st["titolo"]})
                st.update(item=it["Id"], titolo=self._titolo(it), durata=durata, pos=pos, t=adesso)
                if not finito:   # hai scelto tu un altro episodio
                    self._interazione(st, it["Id"], pos)
                elif not st["avvisato"] and chiedo:
                    # partito da solo: chiedo «Sei sveglio?»; se non rispondi entro poco, metto in pausa
                    st["chiesto_t"] = adesso
                    azioni.append(("chiedi", sid, {"titolo": st["titolo"]}))
            else:
                # film: a ogni quarto (25%, 50%, 75%) metto in pausa e chiedo se sei sveglio
                if imp.get("sonno_film", True) and it.get("Type") == "Movie" and durata > 1800:
                    fatti = st.setdefault("quarti", set())
                    naturale = 0 <= pos - st["pos"] <= (adesso - st["t"]) + 30   # ci è arrivato guardando, non saltando
                    for n, frazione in ((1, .25), (2, .5), (3, .75)):
                        if n not in fatti and st["pos"] < durata * frazione <= pos and naturale:
                            fatti.add(n)
                            if not pausa and chiedo:
                                azioni.append(("film", sid, {"titolo": self._titolo(it), "quarto": n}))
                        elif n not in fatti and pos >= durata * frazione + 120:
                            fatti.add(n)   # già oltre (ripreso più avanti o saltato): non lo chiedo
                trascorsi = adesso - st["t"]
                atteso = st["pos"] + (0 if st["pausa"] else trascorsi)
                if pausa != st["pausa"] or abs(pos - atteso) > 25:   # pausa/ripresa o salto: sei sveglio
                    self._interazione(st, it["Id"], pos)
                if ps.get("Sveglio") != st.get("sveglio"):   # ha risposto «sì» sulla TV o sul telefono
                    st["sveglio"] = ps.get("Sveglio")
                    self._interazione(st, it["Id"], pos)
                st.update(pos=pos, t=adesso)
            st["pausa"] = pausa
            if st.get("chiesto_t") and adesso - st["chiesto_t"] >= attesa and not st["avvisato"]:
                st["avvisato"] = True
                seg = {"quando": adesso, "dispositivo": s.get("DeviceName") or s.get("Client") or "",
                       "item": st["segno_item"], "titolo": st["segno_titolo"], "posizione": st["segno_pos"],
                       "andati_avanti": [a["item"] for a in st["automatici"]] + [it["Id"]],
                       "titoli_avanti": [a["titolo"] for a in st["automatici"]] + [self._titolo(it)]}
                _salva(segnalibri() + [seg])
                azioni.append(("pausa", sid, seg))
        for sid in list(self.stato):
            if sid not in viste:
                del self.stato[sid]
        return azioni

    def _nuovo(self, s, it, pos, adesso):
        return {"item": it["Id"], "titolo": self._titolo(it), "durata": (it.get("RunTimeTicks") or 0) / TICK,
                "pos": pos, "t": adesso, "pausa": bool((s.get("PlayState") or {}).get("IsPaused")),
                "automatici": [], "avvisato": False, "sveglio": (s.get("PlayState") or {}).get("Sveglio"),
                "segno_item": it["Id"], "segno_titolo": self._titolo(it), "segno_pos": pos}

    @staticmethod
    def _interazione(st, item, pos):
        st["chiesto_t"] = None
        st["automatici"] = []
        st["avvisato"] = False
        st["segno_item"] = item
        st["segno_titolo"] = st["titolo"]
        st["segno_pos"] = pos
