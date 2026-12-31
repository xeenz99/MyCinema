"""«Sei sveglio?»: nei film, a ogni quarto (25%, 50%, 75%) metto in pausa e chiedo se sei sveglio: basta Play
per continuare. Ogni volta che un episodio parte da solo, sulla TV chiedo «Sei sveglio?» (basta mettere in
pausa qualche secondo e poi Play). Se rispondi, si va avanti. Se non rispondi entro poco più di un minuto metto
in pausa subito e torno dov'eri l'ultima volta che hai fatto qualcosa (risposta, pausa, salto, scelta di un
episodio): quel punto torna da riprendere e gli episodi andati avanti mentre dormivi non risultano visti
(così non te li propongo nemmeno da cancellare).
"""

import json
import time

from core import impostazioni, percorsi_profili, registri

TICK = 10_000_000   # tick per secondo
ATTESA = 75         # secondi per rispondere a «Sei sveglio?» prima della pausa


def _file():
    return percorsi_profili.percorso_personale("sonno.json")


def segnalibri(rigorosa=False):
    return registri.leggi(_file(), list, rigorosa)


def _salva(voci):
    registri.scrivi(_file(), voci[-10:])


def aggiorna_segnalibro(seg):
    _salva([seg if x["quando"] == seg["quando"] else x for x in segnalibri()])


def titoli_recenti(giorni=7, rigorosa=False):
    """Titoli degli episodi andati avanti mentre dormivi negli ultimi giorni (da non proporre da cancellare)."""
    limite = time.time() - giorni * 86400
    return {t for x in segnalibri(rigorosa) if x["quando"] >= limite for t in x.get("titoli_avanti", [])}


def togli_segnalibro(quando):
    _salva([s for s in segnalibri() if s["quando"] != quando])


# --------------------------------------------------------------------------- andati avanti senza nessuno
def _file_da_soli():
    return percorsi_profili.percorso_personale("andati_da_soli.json")


def andati_da_soli(rigorosa=False):
    """{titolo: quando} degli episodi partiti da soli e mai toccati: chi c'era davanti può essersi addormentato. Restano visti, ma la
    pulizia non li cancella finché non lo dici tu. (31 dicembre 2026: con Loki la notte è passata così, e cinque episodi sono spariti.)"""
    return {k: v for k, v in registri.leggi(_file_da_soli(), dict, rigorosa).items() if isinstance(v, (int, float))}


def _da_solo(titolo, quando):
    voci = andati_da_soli(rigorosa=True)
    voci[titolo] = quando
    registri.scrivi(_file_da_soli(), dict(sorted(voci.items(), key=lambda x: x[1])[-500:]))


def c_era_qualcuno(titolo):
    """Toccato, scelto o confermato: questo episodio torna come tutti gli altri."""
    voci = andati_da_soli(rigorosa=True)
    if voci.pop(titolo, None) is not None:
        registri.scrivi(_file_da_soli(), voci)


PREFISSO = "mc:"      # gli item delle app MyCinema: dopo c'è il titolo, scritto come lo chiedono loro


def titolo_di(item):
    return json.loads(item[len(PREFISSO):])


ASSENTE = 120        # tra un episodio e l'altro il video si prepara e per un po' il dispositivo non dice niente


def _salto_da_solo(prima, pos, atteso, salti):
    """Il video non è dove lo si aspettava, ma nessuno ha toccato niente: è rimasto indietro perché aspettava i dati, oppure l'app ha
    saltato da sola il riassunto o la sigla. Prima valeva come un tocco: la domanda si annullava e gli episodi andavano avanti."""
    scarto = pos - atteso
    if scarto < 0:
        return pos >= prima - 5
    lunghi = [fine - da for da, fine in salti if da >= prima - 5 and fine <= pos + 5]
    return any(abs(scarto - x) <= 25 for x in [*lunghi, sum(lunghi)] if x)


def sessioni_nostre(elenco, voce, coda=None, salti=None):
    """I dispositivi con MyCinema come li legge il guardiano; voce(video) dà l'identità del titolo o None,
    coda(voce, durata) il secondo in cui cominciano i titoli di coda (0 se non si sa): da lì parte l'episodio dopo;
    salti(voce) i pezzi [(da, a)] che le app possono saltare da sole."""
    from core import dispositivi
    fuori = []
    for d in elenco:
        app = str(d.get("app") or "")
        if app not in ("MyCinema", "MyCinema web") and not app.startswith("MyCinema per "):
            continue
        # Davanti al PC e nel browser non si fanno domande: si tiene solo il conto di chi va avanti da solo.
        conto = {} if app.startswith("MyCinema per ") else {"SoloConto": True}
        v = d["video"]
        quale = voce(v) if v else None
        if quale is None:
            continue
        item = {"Id": PREFISSO + json.dumps({k: v[k] for k in dispositivi.CAMPI if k in v}, ensure_ascii=False, sort_keys=True), "RunTimeTicks": int(v["durata"] * TICK)}
        if quale["tipo"] == "episodio":
            item["CodaS"], item["Salti"] = coda(quale, v["durata"]) if coda else 0, salti(quale) if salti else []
            item.update(Type="Episode", SeriesName=quale["serie"], ParentIndexNumber=quale["stagione"], IndexNumber=quale["episodio"])
        else:
            item.update(Type="Movie", Name=quale["titolo"])
        fuori.append({"Id": PREFISSO + d["id"], "DeviceName": d["nome"], "Client": "App MyCinema", "NowPlayingItem": item,
                      "PlayState": {"PositionTicks": int(v["pos"] * TICK), "IsPaused": v["pausa"], "Sveglio": d.get("sveglio")}, **conto})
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


def prossima_notte(imp, adesso):
    """Quando comincia la prossima notte (secondi da epoch)."""
    try:
        ora, minuto = (int(x) for x in str(imp.get("notte_da") or "23:00").split(":"))
    except ValueError:
        ora, minuto = 23, 0
    g = time.localtime(adesso)
    oggi = time.mktime((g.tm_year, g.tm_mon, g.tm_mday, ora, minuto, 0, 0, 0, -1))
    return oggi if oggi > adesso else time.mktime((g.tm_year, g.tm_mon, g.tm_mday + 1, ora, minuto, 0, 0, 0, -1))


class Guardiano:
    """Va chiamato ogni minuto con sessioni_nostre(...)."""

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
        attesa = int(imp.get("sonno_attesa_s", ATTESA))
        notte = e_notte(imp, adesso)
        # Anche senza domande si tiene il conto di chi va avanti da solo: serve alla pulizia automatica.
        domande = imp.get("sonno_attivo", True) and (imp.get("sonno_quando", "notte") == "sempre" or notte)   # di giorno si guarda senza domande
        azioni = []
        viste = set()
        for s in sessioni:
            it = s.get("NowPlayingItem")
            if not it or s.get("Client") == "MyCinema":
                continue
            sid, chiedo = s["Id"], domande and not s.get("SoloConto")
            viste.add(sid)
            ps = s.get("PlayState") or {}
            pos = (ps.get("PositionTicks") or 0) / TICK
            durata = (it.get("RunTimeTicks") or 0) / TICK
            pausa = bool(ps.get("IsPaused"))
            prima = self.stato.get(sid)
            if prima is None:
                self.stato[sid] = self._nuovo(s, it, pos, adesso)
                da_solo = andati_da_soli().get(self._titolo(it))
                if da_solo and adesso - da_solo > durata + 1800:   # riaperto un'altra volta; prima può essere solo il PC ripartito
                    c_era_qualcuno(self._titolo(it))
                continue
            st = prima
            assente = st.pop("assente", None)
            if it["Id"] != st["item"]:
                # The last position is up to a minute old, and the apps start the next episode with the credits, which can last ten minutes.
                arrivato = st["pos"] + (0 if st["pausa"] else max(0, adesso - st["t"]))
                finito = st["durata"] and arrivato >= min(st["durata"] - max(240, st["durata"] * 0.1), st.get("coda") or st["durata"])
                if ps.get("Sveglio") != st.get("sveglio"):   # ha premuto lui «prossimo»
                    st["sveglio"], finito = ps.get("Sveglio"), False
                    c_era_qualcuno(st["titolo"])   # era lì alla fine
                if finito:   # l'episodio prima era alla fine: questo è partito da solo
                    st["automatici"].append({"item": st["item"], "titolo": st["titolo"]})
                st.update(item=it["Id"], titolo=self._titolo(it), durata=durata, pos=pos, t=adesso, coda=it.get("CodaS") or 0)
                if not finito:   # hai scelto tu un altro episodio
                    self._interazione(st, it["Id"], pos)
                elif len(st["automatici"]) >= (1 if notte else 2):   # di giorno uno che parte da solo è normale, il secondo di fila no
                    _da_solo(st["titolo"], adesso)
                if finito and not st["avvisato"] and chiedo:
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
                spostato = abs(pos - atteso) > 25 and not _salto_da_solo(st["pos"], pos, atteso, it.get("Salti") or [])
                if assente or pausa != st["pausa"] or spostato:   # riaperto, pausa/ripresa o salto: sei sveglio
                    self._interazione(st, it["Id"], pos)
                if ps.get("Sveglio") != st.get("sveglio"):   # ha risposto «sì» sulla TV o sul telefono
                    st["sveglio"] = ps.get("Sveglio")
                    self._interazione(st, it["Id"], pos)
                st.update(pos=pos, t=adesso, coda=it.get("CodaS") or st.get("coda") or 0)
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
            if sid not in viste and adesso - self.stato[sid].setdefault("assente", adesso) >= ASSENTE:
                del self.stato[sid]
        return azioni

    def _nuovo(self, s, it, pos, adesso):
        return {"item": it["Id"], "titolo": self._titolo(it), "durata": (it.get("RunTimeTicks") or 0) / TICK,
                "coda": it.get("CodaS") or 0, "pos": pos, "t": adesso, "pausa": bool((s.get("PlayState") or {}).get("IsPaused")),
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
        c_era_qualcuno(st["titolo"])
