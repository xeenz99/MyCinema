"""«Sei sveglio?»: ogni volta che un episodio parte da solo, sulla TV chiedo «Sei sveglio?» (basta mettere in
pausa qualche secondo e poi Play). Se rispondi, si va avanti. Se non rispondi entro poco più di un minuto metto
in pausa subito e torno dov'eri l'ultima volta che hai fatto qualcosa (risposta, pausa, salto, scelta di un
episodio): quel punto torna da riprendere e gli episodi andati avanti mentre dormivi non risultano visti
(così non te li propongo nemmeno da cancellare).
"""

import json
import os
import time

from core import android, impostazioni

TICK = 10_000_000   # tick Jellyfin per secondo
ATTESA = 75         # secondi per rispondere a «Sei sveglio?» prima della pausa


def _file():
    return os.path.join(android.cartella_dati(), "sonno.json")


def segnalibri():
    try:
        with open(_file(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def _salva(voci):
    with open(_file(), "w", encoding="utf-8") as f:
        json.dump(voci[-10:], f, ensure_ascii=False, indent=1)


def aggiorna_segnalibro(seg):
    _salva([seg if x["quando"] == seg["quando"] else x for x in segnalibri()])


def titoli_recenti(giorni=7):
    """Titoli degli episodi andati avanti mentre dormivi negli ultimi giorni (da non proporre da cancellare)."""
    limite = time.time() - giorni * 86400
    return {t for x in segnalibri() if x["quando"] >= limite for t in x.get("titoli_avanti", [])}


def togli_segnalibro(quando):
    _salva([s for s in segnalibri() if s["quando"] != quando])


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
                elif not st["avvisato"]:
                    # partito da solo: chiedo «Sei sveglio?»; se non rispondi entro poco, metto in pausa
                    st["chiesto_t"] = adesso
                    azioni.append(("chiedi", sid, {"titolo": st["titolo"]}))
            else:
                trascorsi = adesso - st["t"]
                atteso = st["pos"] + (0 if st["pausa"] else trascorsi)
                if pausa != st["pausa"] or abs(pos - atteso) > 25:   # pausa/ripresa o salto: sei sveglio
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
                "automatici": [], "avvisato": False,
                "segno_item": it["Id"], "segno_titolo": self._titolo(it), "segno_pos": pos}

    @staticmethod
    def _interazione(st, item, pos):
        st["chiesto_t"] = None
        st["automatici"] = []
        st["avvisato"] = False
        st["segno_item"] = item
        st["segno_titolo"] = st["titolo"]
        st["segno_pos"] = pos
