"""La nuova grafica di MyCinema: una pagina web (cartella ui_web) servita da un piccolo server interno, solo su
questo PC (127.0.0.1) e con una chiave segreta. La finestra è un processo a parte (pywebview, il motore di Edge):
il programma vero (Raccolta, telefono, icona vicino all'orologio…) resta quello di sempre.

Le richieste che cambiano qualcosa nel programma passano dal thread principale (app.after), come prima.
"""
import datetime as dt
import hashlib
import json
import logging
import mimetypes
import os
import re
import secrets
import subprocess
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer as _ServerBase

from core import android, catalogo, impostazioni, lingua
from core import generi as _generi

TV = "MyCinema per TV"
TASTI_TV = ("su", "giu", "sinistra", "destra", "ok", "indietro")

TITOLO_FINESTRA = "CineFresh"


def cartella_web():
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "ui_web")


# --------------------------------------------------------------------------- dati per la pagina
OGNI_CONTROLLO = 5   # secondi: uno scaricamento lungo ricontrolla che il dispositivo sia ancora collegato
CORPO_MASSIMO = 8 * 1024 * 1024


def _in_breve(x):
    """Una visione in corso per il riquadro del PC: titolo, dove, quanto manca e la sua scheda."""
    v = x.get("video") or {}
    durata, pos = v.get("durata") or 0, v.get("pos") or 0
    ident = v.get("film") or v.get("serie")
    return {"titolo": x["titolo"], "dove": x["nome"], "sessione": x.get("sessione") or "", "pausa": bool(v.get("pausa")),
            "mancano": max(1, round((durata - pos) / 60)) if durata > pos > 0 else 0, "pct": round(100 * pos / durata) if durata else 0,
            "pos": round(pos), "durata": round(durata), "prima": bool(x.get("prima")), "dopo": bool(x.get("dopo")),
            "vai": f"#/{'film' if v.get('film') else 'serie'}/{urllib.parse.quote(str(ident), safe='')}" if ident else ""}


def _img(url):
    return f"/img?u={urllib.parse.quote(url, safe='')}" if url else None


def intervallo_file(testo, totale):
    """«bytes=da-a» → (da, a); None senza intervallo; False se non si può soddisfare."""
    if not testo:
        return None
    m = re.fullmatch(r"bytes=(\d{0,18})-(\d{0,18})", testo.strip())
    if not m or not (m[1] or m[2]):
        return None
    da = int(m[1]) if m[1] else max(0, totale - int(m[2]))
    a = min(int(m[2]), totale - 1) if m[1] and m[2] else totale - 1
    return (da, a) if da <= a and da < totale else False


def _data(d):
    if not d:
        return None
    return d.isoformat() if hasattr(d, "isoformat") else str(d)


def _fmt_data(d):
    if not d:
        return ""
    mesi = "gen feb mar apr mag giu lug ago set ott nov dic".split()
    return f"{d.day} {mesi[d.month - 1]} {d.year}"


# Richieste che le app ripetono da sole finché sono aperte: uno schermo dimenticato acceso non deve tenere sveglio il PC.
DA_SOLE = frozenset({"/api/avvisi", "/api/visione", "/api/stato"})


class ThreadingHTTPServer(_ServerBase):
    """The server of the window and of the other devices."""
    # A phone opening the Home asks for tens of pictures together, each on its own connection: with the usual five in the queue the others were refused.
    request_queue_size = 128
    # On Windows «reuse» would let a second program listen on the same port and receive the sessions of the phones.
    allow_reuse_address = os.name != "nt"


ATTESA_RICHIESTA = 30   # seconds to finish asking: a phone gone out of the house must not keep a thread forever
TENTATIVI_PORTA = 20    # after an update the previous program can hold the port for a moment


class NonAncora(RuntimeError):
    """Il PC non è pronto: chi chiede tiene quello che ha e riprova."""


class RichiestaSbagliata(ValueError):
    """Dati di un tipo che nessuna app manda."""


def _controlla_titolo(corpo):
    def numero(v):
        return v is None or type(v) is int or isinstance(v, str) and re.fullmatch(r"\d{1,6}", v)
    if (not isinstance(corpo, dict) or any(not isinstance(corpo.get(k), (str, type(None))) for k in ("film", "serie"))
            or not all(numero(corpo.get(k)) for k in ("st", "ep"))
            or any(not isinstance(corpo.get(k), (list, type(None))) for k in ("voci", "episodi")) or not all(numero(e) for e in corpo.get("episodi") or [])):
        raise RichiestaSbagliata("dati non validi")


class Dati:
    """Costruisce le risposte JSON a partire dall'archivio della libreria del programma."""

    def __init__(self, app):
        self.app = app
        self._ricordo = {}
        self.attori = {}            # id del titolo -> nomi degli attori (per la ricerca)
        self._attori_quando = 0
        self._archivio_quando = 0      # ultima ricerca TMDB dei titoli non più sul PC
        self._locandine_compattate = False
        self._analisi_aggiunti = None
        self._aggiunti_serie = {}
        self.tendenze = []             # titoli del momento (TMDB), calcolati in sottofondo da Pagine

    # ------------------------------------------------------------------ utilità
    def arc(self):
        a = getattr(self.app, "archivio_media", None)
        if a is None:
            from core.compiti import archivio
            a = archivio(self.app)
        # dopo un errore non riprovo a ogni richiesta della pagina: ci pensa «Riprova» (o un minuto di pausa)
        if a.analisi is None and not a.in_corso and (not a.errore or time.time() - a.ultimo_tentativo > 60):
            self.app.after(0, a.carica)
        return a

    def _cache(self, chiave, secondi, fn):
        v = self._ricordo.get(chiave)
        if v and time.time() - v[0] < secondi:
            return v[1]
        r = fn()
        self._ricordo[chiave] = (time.time(), r)
        return r

    @staticmethod
    def _id_serie(s):
        return catalogo.chiave(s["nome"])

    @staticmethod
    def _id_film(titolo, anno):
        return catalogo.chiave(f"{titolo} {anno or ''}")

    @staticmethod
    def _calcola_aggiunto_serie(serie):
        ultimo = 0
        for episodi in serie.get("locale", {}).values():
            for percorso in episodi.values():
                if isinstance(percorso, str) and os.path.isfile(percorso):
                    try:
                        ultimo = max(ultimo, os.path.getmtime(percorso))
                    except OSError:
                        pass
        return ultimo

    def _prepara_aggiunti_serie(self, analisi):
        """Calcola una volta per ogni lettura della libreria la data più recente degli episodi locali."""
        if analisi is self._analisi_aggiunti:
            return
        self._analisi_aggiunti = analisi
        self._aggiunti_serie = {
            id(serie): self._calcola_aggiunto_serie(serie) for serie in (analisi or [])
        }

    def _serie_iniziata(self, s):
        """La stessa risposta in ogni pagina: c'è un episodio iniziato e non finito, secondo l'ultimo dispositivo usato."""
        a = getattr(self.app, "archivio_media", None)
        attivita = self._attivita()
        analisi = getattr(a, "analisi", None) or []
        continua = attivita.get("continua") or []
        if not continua:
            return False
        nota = getattr(self, "_iniziate", None)
        if nota is None or nota[0] is not continua or nota[1] is not analisi:
            indice = self._indice_serie_per_ripresa(analisi)
            trovate = (self._serie_della_ripresa(indice, v) for v in continua
                       if v.get("tipo") == "episodio" and (v.get("percentuale") or v.get("posizione_s")))
            nota = self._iniziate = (continua, analisi, {id(x) for x in trovate if x})
        return id(s) in nota[2]

    def _serie_breve(self, s):
        i = s.get("info") or {}
        prossimo = i.get("prossimo")
        locali = s["locale"]
        conf = s.get("stagioni") or {}
        eps = totale = mancanti = disponibili = visti = 0
        per_stagione = []
        da_vedere = None
        for st in sorted(set(locali) | set(conf)):
            if not st:   # Gli speciali non alterano i contatori delle stagioni regolari.
                continue
            dati = conf.get(st) or {}
            presenti = set(locali.get(st, {}))
            guardati = set(dati.get("visti") or [])
            futuri = {e[0] for e in dati.get("arrivo") or []}
            assenti = {e[0] for e in dati.get("mancano") or []} - presenti - guardati - futuri
            pronti = presenti - guardati - futuri
            if pronti and da_vedere is None:
                da_vedere = {"st": st, "ep": min(pronti)}
            n = max(dati.get("totale") or 0, len((presenti - futuri) | guardati | assenti))
            if n:
                per_stagione.append({"n": st, "totale": n, "visti": len(guardati), "hai": len(presenti)})
            totale += n
            eps += len(presenti)
            mancanti += len(assenti)
            disponibili += len(pronti)
            visti += len(guardati)
        if conf:
            archiviati = s.get("visti_archiviati", 0)
            visti += archiviati
            totale += archiviati
        else:
            mancanti = s.get("mancanti", 0)
            visti = s.get("n_visti", 0)
            disponibili = max(0, eps - visti)
            totale = max(totale + mancanti, visti)
            if not disponibili:
                da_vedere = None
        from core import media
        if media.numerazione_visuale(s):
            visual = media.stagioni_visuali(s)
            per_stagione = [{"n": st, "totale": v["totale"], "visti": len(v["visti"]), "hai": len(v["hai"])}
                            for st, v in visual.items() if st]
        if da_vedere:
            vs, ve = media.coordinata_visuale(s, da_vedere["st"], da_vedere["ep"])
            if (vs, ve) != (da_vedere["st"], da_vedere["ep"]):
                da_vedere.update(st_visuale=vs, ep_visuale=ve)
        # Il vero prossimo, quando non è sul PC: conta solo dopo un episodio già visto, le stagioni vecchie viste altrove non c'entrano.
        ultimo = max(((st, e) for st, v in conf.items() if st for e in v.get("visti") or [] if not da_vedere or (st, e) < (da_vedere["st"], da_vedere["ep"])), default=None)
        buco = media.saltati(s, ultimo, da_vedere and (da_vedere["st"], da_vedere["ep"])) if ultimo else []
        manca_prima = None
        if buco:
            vs, ve = media.coordinata_visuale(s, *buco[0])
            manca_prima = {"st": vs, "ep": ve, "quanti": len(buco)}
        prossimo_visuale = media.coordinata_visuale(s, *prossimo[:2]) if prossimo else None
        aggiunto = getattr(self, "_aggiunti_serie", {}).get(id(s), 0)
        return {"id": self._id_serie(s), "tipo": "anime" if s.get("anime") else "serie",
                "titolo": i.get("nome") or s["nome"], "poster": _img(i.get("immagine")), "sfondo": _img(i.get("sfondo")),
                "anno": i.get("anno") or "", "voto": i.get("voto"), "generi": _generi.lista_attiva(_generi.per_serie(i.get("generi"))),
                "rete": i.get("rete") or "", "stato": i.get("stato") or "", "produzione": media.produzione_serie(s)[0], "trama": i.get("trama") or "",
                "episodi": eps, "totale": totale, "visti": visti, "disponibili_da_vedere": disponibili, "aggiunto": aggiunto,
                "mancanti": mancanti, "riconciliazione_incerta": bool(s.get("riconciliazione_incerta")), "stagioni": len(per_stagione) or len(s["locale"]),
                "per_stagione": per_stagione, "da_vedere": da_vedere, "manca_prima": manca_prima,
                "tmdb": i.get("id") if i.get("fonte") == "tmdb" else None, "in_riproduzione": self._serie_iniziata(s),
                "prossimo": ({"st": prossimo[0], "ep": prossimo[1], "titolo": prossimo[2],
                              "data": _data(prossimo[3]), "quando": _fmt_data(prossimo[3]),
                              **({"st_visuale": prossimo_visuale[0], "ep_visuale": prossimo_visuale[1]}
                                 if prossimo_visuale != tuple(prossimo[:2]) else {})} if prossimo else None)}

    def _film_breve(self, titolo, anno, percorso, info_film, d, schede=None, copie=()):
        from core import archivio, visti
        fi = info_film.get(percorso) or {}
        if not fi.get("immagine") or not fi.get("generi"):
            # La scansione può non averli: valgono quelli già salvati per lo stesso film (stesso ID, o stesso anno).
            schede = archivio.carica()["film"] if schede is None else schede
            for k in sorted(visti.chiavi_film(titolo), key=lambda k: k != catalogo.chiave(titolo)):
                nota = schede.get(k) or {}
                if not fi.get("id") and str(nota.get("anno")) == str(anno) or fi.get("id") and nota.get("tmdb") == fi["id"]:
                    fi = dict(fi, **{c: nota[c] for c in ("immagine", "generi") if nota.get(c) and not fi.get(c)})
        aggiunto = 0
        for p in {percorso, *(x[2] for x in copie)}:
            try:
                aggiunto = max(aggiunto, os.path.getmtime(p) if os.path.isfile(p) else 0)
            except OSError:
                pass
        manuale = fi.get("identificazione_manuale")
        return {"id": self._id_film(titolo, anno), "tipo": "film",
                "titolo": (fi.get("titolo") or titolo) if manuale else titolo,
                "anno": str((fi.get("anno") or anno or "") if manuale else (anno or "")),
                "poster": _img(fi.get("immagine")), "sfondo": _img(fi.get("sfondo")), "voto": fi.get("voto"),
                "generi": _generi.lista_attiva(fi.get("generi")), "trama": fi.get("trama") or "",
                "visto": any(visti.film_visto(d, t, anno) for t in {titolo, *(x[0] for x in copie)}),
                "tmdb": fi.get("id"), "aggiunto": aggiunto, **({"copie": len(copie)} if len(copie) > 1 else {})}

    def _trova_serie(self, sid):
        analisi = self.arc().analisi or []
        esatta = next((s for s in analisi if self._id_serie(s) == sid), None)
        if esatta:
            return esatta
        alias = [s for s in analisi if not s.get("riconciliazione_incerta")
                 and sid in {catalogo.chiave(n) for n in s.get("alias", [])}]
        return alias[0] if len(alias) == 1 else None

    def _attivita(self):
        """Le riprese del profilo e, per le serie di cui hai finito un episodio, quello che viene dopo."""
        from core import riprese, visti
        note = riprese.attivita()
        analisi, storico = (self.arc().analisi, visti.carica()) if note["finiti"] else (None, None)
        prima = getattr(self, "_seguito", None)
        if prima is None or prima[0] is not note or prima[1] is not analisi or prima[2] != storico:
            prima = self._seguito = (note, analisi, storico, {"continua": note["continua"], "prossimi": self._prossimi(note["finiti"], analisi, storico), **({"nascoste_home": note["nascoste_home"]} if note.get("nascoste_home") else {})})
        return prima[3]

    def _prossimi(self, finiti, analisi, d, giorni=60):
        """Il primo episodio non visto dopo l'ultimo finito, solo se è sul PC. Una serie lasciata lì da mesi non torna da sola."""
        from core import media, visti
        if not finiti or not analisi:
            return []
        limite = (dt.date.today() - dt.timedelta(days=giorni)).isoformat()
        indice, viste, fuori = self._indice_serie_per_ripresa(analisi), set(), []
        for v in finiti:
            s = self._serie_della_ripresa(indice, v)
            if s is None or id(s) in viste or v["data"] < limite:
                continue
            viste.add(id(s))
            gia = visti.episodi_visti(d, s["nome"], () if s.get("riconciliazione_incerta") else s.get("alias", []))
            qui = v["stagione"], v["episodio"]
            dopo = next((x for x in sorted((st, ep) for st, eps in s["locale"].items() for ep in eps if st > 0) if x > qui and x not in gia), None)
            if qui in gia and dopo and not media.saltati(s, qui, dopo):   # meglio niente che un episodio più avanti nella storia
                fuori.append({"tipo": "episodio", "serie": s["nome"], "stagione": dopo[0], "episodio": dopo[1], "titolo": "", "percorso": s["locale"][dopo[0]][dopo[1]],
                              "visto": False, "ultima_visione": v["ultima_visione"]})
        return fuori

    def vicini(self, video):
        """L'episodio prima e quello dopo che sono sul PC: (None, None) per un film."""
        s = self._trova_serie(video["serie"]) if video.get("serie") else None
        if not s:
            return None, None
        qui = video["st"], video["ep"]
        tutti = sorted((st, ep) for st, eps in s["locale"].items() for ep in eps if st > 0 or not qui[0])
        voce = lambda c: c and {"serie": video["serie"], "st": c[0], "ep": c[1]}   # noqa: E731
        return voce(next((c for c in reversed(tutti) if c < qui), None)), voce(next((c for c in tutti if c > qui), None))

    def _voce_ripresa(self, corpo):
        """Dall'ID usato dalle app all'identità con cui MyCinema ricorda i titoli; None se non è in libreria."""
        if corpo.get("film"):
            copie = self.copie_film(corpo["film"])
            if not copie:
                return None
            titolo, anno, percorso = copie[0]
            return {"tipo": "film", "titolo": titolo, "anno": anno, "percorso": percorso}
        s = self._trova_serie(corpo.get("serie"))
        st, ep = corpo.get("st"), corpo.get("ep")
        if not s or type(st) is not int or type(ep) is not int:
            return None
        return {"tipo": "episodio", "serie": s["nome"], "stagione": st, "episodio": ep, "titolo": "",
                "percorso": self.percorso({"serie": corpo["serie"], "st": st, "ep": ep}) or ""}

    def riprese(self):
        """Tutte le riprese note, con gli ID delle app: servono a chi ha una copia sul dispositivo."""
        from core import riprese, visti
        fuori = []
        per_serie = {catalogo.chiave(s["nome"]): self._id_serie(s) for s in self.arc().analisi or []}
        film = {(catalogo.chiave(t), str(an or "")): self._id_film(copie[0][0], copie[0][1])
                for *_, copie in self.film_uniti() for t, an, _ in copie}
        for v in riprese.tutte().values():
            if v["tipo"] == "film":
                quale = {"film": film.get((catalogo.chiave(v.get("titolo") or ""), str(v.get("anno") or "")))}
            else:
                quale = {"serie": per_serie.get(catalogo.chiave(visti.nome_serie(v) or "")), "st": v.get("stagione"), "ep": v.get("episodio")}
            if quale.get("film") or quale.get("serie"):
                fuori.append(dict(quale, pos=v.get("posizione_s") or 0, durata=v.get("durata_s") or 0, finito=bool(v.get("finito")),
                                  quando=v["quando"]))
        return fuori

    def _punto_di_ripresa(self, voce):
        """Come _ripresa_di, ma dopo una pausa lunga si torna qualche secondo indietro per ritrovare il filo."""
        from core import riprese
        pos = self._ripresa_di(voce)
        return max(0.0, pos - riprese.indietro(voce)) if pos and impostazioni.del_dispositivo().get("torna_indietro", True) else pos

    def _ripresa_di(self, voce):
        """Il punto da cui riprendere un titolo, il più recente fra tutti i dispositivi; 0 se si parte dall'inizio."""
        from core import identificazioni, riprese, visti
        mio = identificazioni.percorso_canonico(voce["percorso"]) if voce.get("percorso") else None
        for v in self._attivita().get("continua", []):
            stesso = mio and v.get("percorso") and identificazioni.percorso_canonico(v["percorso"]) == mio
            if stesso or riprese.chiave(dict(v, serie=visti.nome_serie(v))) == riprese.chiave(voce):
                return float(v.get("posizione_s") or 0)
        return 0.0

    def punto_avvio(self, corpo):
        """Da dove far partire il player; vuoto se MyCinema non ne sa niente."""
        from core import riprese
        voce = self._voce_ripresa(corpo)
        if not voce:
            return ""
        pos = self._punto_di_ripresa(voce)
        return str(pos) if pos or riprese.di(voce) else ""

    @staticmethod
    def _coda_di(voce, durata):
        """Quando cominciano i titoli di coda, se si conoscono; 0 altrimenti."""
        from core import segmenti
        try:
            inizi = [segmenti.inizio_sicuro(s) for s in segmenti.noti(voce.get("percorso") or "") or [] if s["tipo"] == "coda"]
            return min((x for x in inizi if x is not None and x > durata / 2), default=0)
        except Exception:
            logging.exception("titoli di coda non letti")
            return 0

    @staticmethod
    def _salti_di(voce):
        """I pezzi [(da, a)] che un'app può saltare da sola: riassunto e sigla."""
        from core import segmenti
        return [(s["inizio"], s["fine"]) for s in segmenti.noti(voce.get("percorso") or "") or [] if s["tipo"] != "coda"]

    def annota_punto(self, corpo, pos, durata, fine=False, fermo=False, fallback_nativo=False):
        """Dal player del PC e della web app, mentre si guarda e alla chiusura."""
        from core import riprese
        voce = self._voce_ripresa({k: int(v) if k in ("st", "ep") else v for k, v in corpo.items()})
        if not voce:
            return
        if fermo:   # già annotato: vale solo se nel frattempo nessun altro è andato avanti
            nota = riprese.di(voce)
            accettate = [nota] if nota and nota.get("dispositivo") == "MyCinema" else []
        else:
            punti = [dict(voce, posizione_s=pos, durata_s=durata, quando=time.time(), coda_s=self._coda_di(voce, durata))]
            accettate = (riprese.registra(punti, "MyCinema", fallback_nativo=True)
                         if fallback_nativo else riprese.registra(punti, "MyCinema"))
        if fine:
            self._dopo_visione(accettate)

    def _azzera_dopo(self, corpo, st, ep):
        """I punti a metà degli episodi dopo questo: tornando indietro non valgono più. Ritorna quelli tolti."""
        from core import riprese
        s = self._trova_serie(corpo.get("serie"))
        if not s:
            return []
        voci = [v for v in self._attivita().get("continua") or [] if v.get("tipo") == "episodio" and v.get("posizione_s")
                and catalogo.chiave(v.get("serie") or "") == catalogo.chiave(s["nome"]) and v.get("stagione") and (v["stagione"], v.get("episodio") or 0) > (st, ep)]
        riprese.dimentica([dict(self._voce_ripresa({"serie": corpo["serie"], "st": v["stagione"], "ep": v["episodio"]}) or v) for v in voci], False)
        return voci

    @staticmethod
    def _stato_arrivo(s):
        """Series-only snapshot for an undo; unrelated playback must not invalidate it."""
        from core import riprese, visti
        storico = visti.carica(rigorosa=True)
        _, nomi = visti._nomi_verificati(s["nome"])
        alias = (*s.get("alias", []), (s.get("info") or {}).get("nome"))
        chiavi = {catalogo.chiave(n) for n in (s["nome"], *nomi, *alias)
                  if catalogo.alias_stessa_edizione(s["nome"], n)}
        punti = {k: v for k, v in riprese.tutte(rigorosa=True).items()
                  if v.get("tipo") == "episodio" and catalogo.chiave(v.get("serie") or "") in chiavi}
        firma = json.dumps([punti, {campo: {k: storico[campo][k] for k in chiavi if k in storico.get(campo, {})}
                                   for campo in ("serie", "tolti", "tolti_quando")}], sort_keys=True)
        return firma, visti.episodi_visti(storico, s["nome"], alias)

    def arrivato_qui(self, corpo):
        """«Sono arrivato qui»: gli episodi prima sono visti, questo e i successivi no, e i punti a metà da qui in poi spariscono.

        Undo is valid only for the same unchanged series and profile."""
        from core import profili, riprese, visti
        sid, s = corpo.get("serie"), self._trova_serie(corpo.get("serie"))
        # A bulk reset must not change history or resume points of a disputed identity.
        if not s or s.get("riconciliazione_incerta"):
            return {"ok": False}
        contesto = profili.contesto_attivo()
        annulla = corpo.get("annulla")
        scaduto = {"ok": False, "errore": lingua.t("server.annulla_scaduto")}
        if not annulla:
            try:
                qui = int(corpo["st"]), int(corpo["ep"])
            except (KeyError, TypeError, ValueError):
                return {"ok": False}
            # Metadata may involve network access: never fetch it under the profile lock.
            stagioni = self.serie(sid).get("stagioni") or []
            tutti = {(st["n"], e["n"]): e for st in stagioni if (st["n"] == 0) == (qui[0] == 0)
                     for e in st["episodi"]}
            if qui not in tutti:
                return {"ok": False}
        with profili.mantieni_attivo():
            if (contesto != profili.contesto_attivo() or self._trova_serie(sid) is not s
                    or s.get("riconciliazione_incerta")):
                return scaduto
            if not hasattr(self, "_arrivi"):
                self._arrivi = {}
            firma, gia = self._stato_arrivo(s)
            if annulla:
                prima = self._arrivi.get(sid)
                if not prima or prima["id"] != annulla or prima["contesto"] != contesto:
                    return scaduto
                if time.time() - prima["quando"] > 600 or prima["firma"] != firma:
                    self._arrivi.pop(sid, None)
                    return scaduto
                self._arrivi.pop(sid)
                cambi = [(st, eps, not visto) for st, eps, visto in prima["cambi"]]
                punti = prima["punti"]
                riprese.segna_reset_serie(s["nome"], prima["st"])
            else:
                gruppi = {}
                for (n, ep), e in tutti.items():
                    visto = (n, ep) < qui
                    if ((n, ep) in gia) != visto and not (visto and e["arrivo"]):
                        gruppi.setdefault((n, visto), []).append(ep)
                cambi = [(n, eps, visto) for (n, visto), eps in gruppi.items()]
                note = [(v, riprese.di(v)) for st, ep in tutti if (v := self._voce_ripresa({"serie": sid, "st": st, "ep": ep}))]
                punti = [dict(nota) for _, nota in note if nota and nota.get("posizione_s")]
                ident = secrets.token_hex(8)
                self._arrivi.pop(sid, None)
                riprese.segna_reset_serie(s["nome"], qui[0])
                riprese.dimentica([v for v in punti if (v["stagione"], v["episodio"]) >= qui], False)
                riprese.dimentica([v for v in punti if (v["stagione"], v["episodio"]) < qui], True)
            for st, eps, visto in cambi:
                visti.segna_episodi(s["nome"], st, eps, visto)
            if annulla:
                # Restore relative chronology rather than giving every old point the same time.
                ora = time.time()
                tempi = {t: ora + i * .000002 for i, t in enumerate(sorted({p["quando"] for p in punti}))}
                for p in sorted(punti, key=lambda p: p["quando"]):
                    riprese.registra([dict(p, quando=tempi[p["quando"]])], p.get("dispositivo") or "", ripristino=True)
            else:
                self._arrivi[sid] = {"id": ident, "quando": time.time(), "contesto": contesto,
                                     "cambi": cambi, "punti": punti, "st": qui[0], "firma": self._stato_arrivo(s)[0]}
        self.app.after(0, lambda: self.arc().dopo_segna())
        return {"ok": True, **({} if annulla else {"annulla": ident})}

    def torna_dove_eri(self, seg):
        """Dopo un sonno su un'app MyCinema: gli episodi andati avanti non sono visti, l'ultimo punto sveglio torna da riprendere."""
        from core import riprese, sonno, visti
        tolti = []
        for item in dict.fromkeys(seg["andati_avanti"]):
            voce = self._voce_ripresa(sonno.titolo_di(item)) if str(item).startswith(sonno.PREFISSO) else None
            if voce is None:
                continue
            if voce["tipo"] == "film":
                visti.segna_film(voce["titolo"], False, voce["anno"])
            else:
                visti.segna(voce["serie"], voce["stagione"], voce["episodio"], False)
                tolti.append((voce["percorso"], voce["serie"], voce["stagione"], voce["episodio"]))
            riprese.dimentica([voce], False)
        voce = self._voce_ripresa(sonno.titolo_di(seg["item"]))
        if voce:
            nota = riprese.di(voce) or {}
            riprese.registra([dict(voce, posizione_s=seg["posizione"], durata_s=nota.get("durata_s") or seg.get("durata") or 0, quando=time.time() + .01)], "a mano")
        return tolti

    def _dopo_visione(self, accettate):
        """Un titolo finito diventa visto."""
        from core import coda, profili, visti
        contesto = profili.contesto_attivo()

        def aggiorna():
            if contesto == profili.contesto_attivo():
                self.app.after(0, lambda: self.arc().dopo_segna())
        finiti = [v for v in accettate if v["finito"]]
        for v in finiti:
            # Con l'ora vera: così un punto preso riguardandolo dopo vale, e la pulizia sa che giorno è stato.
            quando = dt.datetime.fromtimestamp(v["quando"]).astimezone().isoformat(timespec="seconds")
            if v["tipo"] == "film":
                visti.segna_film(v["titolo"], True, v["anno"], data=quando)
                coda.togli(self._id_film(v["titolo"], v["anno"]))
            else:
                visti.segna(v["serie"], v["stagione"], v["episodio"], True, data=quando)
        if finiti:
            aggiorna()

    def posizioni(self, corpo):
        """Avanzamenti da un'app nativa, anche vecchi di giorni se era senza rete. Risponde con lo stato aggiornato."""
        from core import profili, riprese, visti
        contesto = profili.contesto_attivo()
        ora = time.time()
        if corpo.get("recupero_ambito_solo") is True:
            # Scope discovery is read-only and never enrolls a registry or replays events.
            with profili.mantieni_attivo():
                if profili.contesto_attivo() != contesto:
                    raise NonAncora("profilo cambiato")
                return {"ok": True, "adesso": ora, "recupero_ambito": riprese.ambito_recupero()}
        scarto = ora - _numero(corpo.get("adesso"))   # l'orologio del dispositivo può essere sbagliato
        dispositivo = str(corpo.get("dispositivo") or "app")[:60]
        voci = []
        if corpo.get("voci") and self.arc().analisi is None:
            # MyCinema è appena partito e non sa ancora che titoli ha: rispondere «ok» farebbe buttare il punto al dispositivo.
            riprese.segna_vivo(dispositivo, corpo.get("in_corso") is True, corpo.get("aperto") is True)
            raise NonAncora("libreria in lettura")
        inviate = corpo.get("voci") or []
        riprova = list(range(2000, len(inviate)))
        for indice, v in enumerate(inviate[:2000]):
            if not isinstance(v, dict):
                continue
            quale, pos, durata, quando = self._voce_ripresa(v), _numero(v.get("pos")), _numero(v.get("durata")), _numero(v.get("quando"))
            if not quale and (v.get("film") or v.get("serie")):
                riprova.append(indice)
            if quale and 0 <= pos <= 86400 and 0 <= durata <= 86400 and quando > 0:
                voci.append(dict(quale, posizione_s=pos, durata_s=durata, quando=min(ora, quando + scarto), finito=v.get("finito") is True, coda_s=self._coda_di(quale, durata)))
        riprese.segna_vivo(dispositivo, corpo.get("in_corso") is True, corpo.get("aperto") is True)
        with profili.mantieni_attivo():
            if profili.contesto_attivo() != contesto:
                raise NonAncora("profilo cambiato")
            if "recupero_ambito" in corpo:
                ambito = riprese.ambito_recupero()
                if ambito is None or corpo["recupero_ambito"] != ambito:
                    return {"ok": False, "adesso": ora, "accettate": 0, "riprova": list(range(len(inviate))),
                            "recupero_stato": "ambito_diverso"}
            if "recupero_pacchetto" in corpo:
                # Sent by a device only after this PC refused its receipt. Needs the exact scope and carries no events.
                fatto = ("recupero_ambito" in corpo and not inviate
                         and riprese.ripristina_pacchetto(corpo["recupero_pacchetto"]))
                if not fatto:
                    return {"ok": False, "adesso": ora, "accettate": 0, "riprova": list(range(len(inviate))),
                            "recupero_stato": "copia_non_valida"}
            elif "recupero_precedente" in corpo:
                confronto = riprese.verifica_ricevuta_recupero(corpo["recupero_precedente"])
                if confronto not in ("allineato", "pc_piu_recente"):
                    # No replay, no watched mark, no acknowledged upload on a suspected rollback.
                    return {"ok": False, "adesso": ora, "accettate": 0, "riprova": list(range(len(inviate))),
                            "recupero_stato": confronto}
            voci, obsolete = riprese.separa_reset_serie(voci)
            accettate = riprese.registra(voci, dispositivo)
            # Retry a missing watched mark, but never treat a manual reset as fresh playback.
            note = [(v, riprese.di(v)) for v in voci]
            self._dopo_visione(accettate + [n for v, n in note if n and n not in accettate
                                           and n.get("dispositivo") != "a mano" and abs(n["quando"] - v["quando"]) < 5])
            risposta = self.riprese()
            if obsolete:
                # A rejected offline point must also receive the authoritative state, even
                # if the PC has no resume entry for that episode.
                per_ep = {(v.get("serie"), v.get("st"), v.get("ep")): i for i, v in enumerate(risposta) if v.get("serie")}
                storico, viste = visti.carica(rigorosa=True), {}
                for v, soglia in obsolete:
                    sid, st, ep = catalogo.chiave(v["serie"]), v["stagione"], v["episodio"]
                    k = sid, st, ep
                    indice = per_ep.get(k)
                    if indice is not None and risposta[indice]["quando"] >= soglia:
                        continue
                    if sid not in viste:
                        viste[sid] = visti.episodi_visti(storico, v["serie"])
                    reset = dict(serie=sid, st=st, ep=ep, pos=0, durata=0,
                                 finito=(st, ep) in viste[sid], quando=soglia)
                    if indice is None:
                        per_ep[k] = len(risposta)
                        risposta.append(reset)
                    else:
                        risposta[indice] = reset
            ricevuta = riprese.ricevuta_recupero() if corpo.get("recupero_confermato") is True else None
            pacchetto = riprese.pacchetto_recupero() if ricevuta is not None and corpo.get("recupero_copia") is True else None
        esito = {"ok": True, "adesso": ora, "accettate": len(accettate), "riprese": risposta, "riprova": riprova}
        if ricevuta is not None:
            esito["recupero"] = ricevuta
        if pacchetto:
            esito["recupero_pacchetto"] = pacchetto
        return esito

    def riproduci(self, corpo, dispositivo, lingua="", chi=""):
        """Video letto direttamente dal file; None se va convertito (core/conversione.py)."""
        from core import cartelli, diretto, peso
        percorso = self.percorso(corpo)
        if not percorso or not os.path.isfile(percorso):
            return None
        info = diretto.tracce(percorso)
        if info is None or not diretto.leggibile(info, dispositivo, lingua) or dispositivo.get("apple") and not percorso.lower().endswith((".mp4", ".m4v", ".mov")):
            return None
        voce = self._voce_ripresa(corpo)
        tipo, ident = ("film", corpo["film"]) if corpo.get("film") else ("serie", corpo["serie"])
        from core.player import GestorePlayer
        q = {k: corpo[k] for k in ("film", "serie", "st", "ep") if corpo.get(k) not in (None, "")}
        return {"sessione": "", "modalita": "diretta", "misura_file": diretto.misura_file(info), "flusso": "/api/scarica?" + urllib.parse.urlencode(q),
                "durata_secondi": round((info.get("durata") or 0) * 60, 1), "posizione_secondi": self._punto_di_ripresa(voce) if voce else 0,
                "scorta": peso.scorta(percorso, chi, (info.get("durata") or 0) * 60, impostazioni.carica().get("scorta") or "auto"),
                "sottotitoli_extra": impostazioni.del_dispositivo().get("sottotitoli_extra", 1), "audio": [], "sottotitoli": [], "segmenti": [], "cartelli": cartelli.noti(percorso), "tracce": diretto.nomi(info, lingua), "copertina": self.copertina(tipo, ident),
                "prossimo": GestorePlayer._next(self, ident, corpo["st"], corpo["ep"]) if tipo == "serie" else None}

    def voci_chiare(self, corpo, scelta, audio, lingua_audio):
        """«auto»: sulle casse della TV una traccia a più canali si mescola con le voci davanti. La scelta a mano vince."""
        from core import conversione, diretto
        if scelta != "auto":
            return scelta == "1"
        if impostazioni.carica().get("impianto") != "casse":
            return False
        percorso = self.percorso(corpo)
        info = diretto.tracce(percorso) if percorso and os.path.isfile(percorso) else None
        try:
            traccia = info and (conversione.scegli_audio(info, audio) if audio else diretto.scegli_audio(info, lingua_audio))
        except conversione.ErroreConversione:
            return False
        return bool(traccia) and (traccia.get("canali") or 2) > 2

    def film_uniti(self):
        """Un film solo anche se ha più file: [(titolo, anno, percorso, [(titolo, anno, percorso), ...])].

        Si uniscono per ID TMDB; senza ID solo con lo stesso nome e anno. Il primo file è quello che si guarda:
        il più grande, a parità quello col nome ufficiale."""
        from core import media
        info = getattr(media.analizza_libreria, "film_info", {})
        film = self.arc().film or []
        noti = {}
        for t, an, p in film:
            i = (info.get(p) or {}).get("id")
            if i:
                noti.setdefault(self._id_film(t, an), set()).add(i)
        gruppi = {}
        for t, an, p in film:
            nome = self._id_film(t, an)
            ids = noti.get(nome) or ()
            i = (info.get(p) or {}).get("id") or (next(iter(ids)) if len(ids) == 1 else None)
            gruppi.setdefault(("id", i) if i else ("nome", nome), []).append((t, an, p))

        def peso(voce):
            try:
                dimensione = os.path.getsize(voce[2])
            except OSError:
                dimensione = -1
            ufficiale = (info.get(voce[2]) or {}).get("titolo")
            return -dimensione, not ufficiale or catalogo.chiave(ufficiale) != catalogo.chiave(voce[0]), voce[2].casefold()
        return [(*(copie[0] if len(copie) == 1 else min(copie, key=peso)), copie) for copie in gruppi.values()]

    def copie_film(self, fid):
        """Tutti i file dello stesso film, per primo quello che si guarda."""
        for t, an, p, copie in self.film_uniti():
            if any(self._id_film(x[0], x[1]) == fid for x in copie):
                return [(t, an, p)] + [x for x in copie if x[2] != p]
        return []

    def _trova_film(self, fid):
        return next(iter(self.copie_film(fid)), None)

    def copertina(self, tipo, ident):
        """Locandina per notifica e schermata di blocco. Facoltativa: non deve mai impedire la riproduzione."""
        try:
            if tipo == "film":
                from core import media
                f = self._trova_film(ident)
                return _img((getattr(media.analizza_libreria, "film_info", {}).get(f[2]) or {}).get("immagine")) if f else None
            s = self._trova_serie(ident)
            return _img((s.get("info") or {}).get("immagine")) if s else None
        except Exception:
            logging.exception("copertina del player")
            return None

    # ------------------------------------------------------------------ home
    @staticmethod
    def _episodio_successivo(s, st, ep):
        """Il prossimo episodio, solo se è già sul PC e senza saltare numeri mancanti."""
        from core import media
        locali = s["locale"]
        if (locali.get(st) or {}).get(ep + 1):
            trovato = (st, ep + 1)
        else:
            totale = ((s.get("stagioni") or {}).get(st) or {}).get("totale") or 0
            if not totale or ep < totale or not (locali.get(st + 1) or {}).get(1):
                return None
            trovato = (st + 1, 1)
        vs, ve = media.coordinata_visuale(s, *trovato)
        return {"st": trovato[0], "ep": trovato[1],
                **({"st_visuale": vs, "ep_visuale": ve} if (vs, ve) != trovato else {})}

    @staticmethod
    def voce_online(t):
        """Un titolo di TMDB che non è sul PC, nel formato delle schede della Home."""
        from core import da_vedere
        voce = {"tipo": t["tipo"], "nome": t["nome"], "anno": t.get("anno"), "immagine": t.get("immagine"),
                "trama": t.get("trama") or "", "url": t.get("url"), "tmdb_id": t["id"]}
        return {"id": f"online-{t['tipo']}-{t['id']}", "online": True, "tmdb": t["id"],
                "tipo": "film" if t["tipo"] == "film" else "anime" if t.get("anime") else "serie",
                "titolo": t["nome"], "anno": t.get("anno") or "", "voto": t.get("voto"),
                "generi": _generi.lista_attiva(t.get("generi"), 3), "trama": t.get("trama") or "",
                "poster": _img(t.get("immagine")), "sfondo": _img(t.get("sfondo")),
                "voce": voce, "in_lista": da_vedere.contiene(voce)}

    def _titoli_del_momento(self, serie, film, continua, quanti=4):
        """Le tendenze per la vetrina: se il titolo è sul PC si riprende o si guarda, altrimenti si mette in lista."""
        mie = {("serie", s["tmdb"]): s for s in serie if s.get("tmdb")}
        mie.update({("film", f["tmdb"]): f for f in film if f.get("tmdb")})
        riprese = {c.get("serie") or c.get("film"): c for c in continua}
        campi = ("st", "ep", "st_visuale", "ep_visuale")
        out = []
        for t in getattr(self, "tendenze", None) or []:
            if len(out) >= quanti:
                break
            if not t.get("sfondo"):
                continue
            mio = mie.get((t["tipo"], t["id"]))
            if not mio:
                out.append(dict(self.voce_online(t), motivo="Titoli del momento", azione={}))
                continue
            ripresa = riprese.get(mio["id"])
            origine = ripresa or (not mio.get("manca_prima") and mio.get("da_vedere")) or {}
            azione = {k: origine[k] for k in campi if k in origine}
            if azione and (not ripresa or ripresa.get("punto_s") == 0):
                azione["nuovo"] = True
            out.append(dict(mio, motivo="Titoli del momento", azione=azione))
        return out

    def home(self):
        from core import archivio, media, raccolta, riprese, visti
        a = self.arc()
        if a.analisi is None:
            from core.compiti import cartella_media
            if not cartella_media():
                return {"pronta": False, "primo_avvio": True}
            if a.errore and not a.in_corso:
                return {"pronta": False, "errore": a.errore}
            return {"pronta": False, "messaggio": a.fase or "Leggo la libreria…",
                    "da": int(time.time() - a.iniziata) if a.iniziata and a.in_corso else 0}
        d = visti.carica()
        info_film = getattr(media.analizza_libreria, "film_info", {})
        self._prepara_aggiunti_serie(a.analisi)
        serie = [self._serie_breve(s) for s in a.analisi]
        per_id = {x["id"]: x for x in serie}
        schede = archivio.carica()["film"]
        film, film_per_chiave, film_chiavi_ripresa = [], {}, {}
        for t, an, p, copie in self.film_uniti():
            film_breve = self._film_breve(t, an, p, info_film, d, schede, copie)
            film.append(film_breve)
            film_chiavi_ripresa[film_breve["id"]] = riprese.chiave({"tipo": "film", "titolo": copie[0][0], "anno": copie[0][1]})
            for titolo, _, _ in copie:
                film_per_chiave[catalogo.chiave(titolo)] = film_breve
            film_per_chiave.setdefault(catalogo.chiave(film_breve["titolo"]), film_breve)
        # continua a guardare
        continua, gia = [], set()
        att = self._attivita()
        per_nome_serie = self._indice_serie_per_ripresa(a.analisi)
        voci = visti.voci_continua(att, d)
        scelte = self._scelte_ripresa_serie(per_nome_serie, att, voci)
        nascoste_home = att.get("nascoste_home") or ()
        prossimi_home = {(id(self._serie_della_ripresa(per_nome_serie, v)), v["stagione"], v["episodio"])
                         for v in att.get("prossimi") or []}
        for v in voci:
            if v["tipo"] == "episodio":
                s = self._serie_della_ripresa(per_nome_serie, v)
                if not s:
                    continue
                # una sola scheda per serie: se stai guardando E14 non deve comparire anche E15
                k = ("s", self._id_serie(s))
                if k in gia or id(s) not in scelte:
                    continue
                gia.add(k)
                v, _, _ = scelte[id(s)]
                b = per_id[self._id_serie(s)]
                b["in_riproduzione"] = bool(v.get("percentuale"))
                vs, ve = media.coordinata_visuale(s, v["stagione"], v["episodio"])
                continua.append({"tipo": "episodio", "serie": b["id"],
                                 "_ammessa_home": (riprese.ammessa_home(v) or (id(s), v["stagione"], v["episodio"]) in prossimi_home)
                                 and riprese.chiave(dict(v, serie=s["nome"])) not in nascoste_home,
                                 **({"st_visuale": vs, "ep_visuale": ve} if (vs, ve) != (v["stagione"], v["episodio"]) else {}), "titolo": b["titolo"], "st": v["stagione"],
                                 "ep": v["episodio"], "ep_titolo": v.get("titolo") or "", "sfondo": b["sfondo"],
                                 "poster": b["poster"], "pct": v.get("percentuale") or 0,
                                 "resto": v.get("minuti_restanti"), "punto_s": int(v.get("posizione_s") or 0),
                                 "gruppo": b["tipo"], "serie_visti": b["visti"], "serie_totale": b["totale"],
                                 "successivo": self._episodio_successivo(s, v["stagione"], v["episodio"]),
                                 "puoi_guardare": bool((s["locale"].get(v["stagione"]) or {}).get(v["episodio"]))})
            else:
                f = film_per_chiave.get(catalogo.chiave(v.get("titolo") or ""))
                if f and ("f", f["id"]) not in gia:
                    gia.add(("f", f["id"]))
                    f["percentuale"] = v.get("percentuale") or 0
                    continua.append({"tipo": "film", "film": f["id"], "_ammessa_home": riprese.ammessa_home(v) and film_chiavi_ripresa[f["id"]] not in nascoste_home, "titolo": f["titolo"], "poster": f["poster"],
                                     "sfondo": f.get("sfondo") or f["poster"], "pct": v.get("percentuale") or 0,
                                     "resto": v.get("minuti_restanti"), "punto_s": int(v.get("posizione_s") or 0),
                                     "gruppo": "film", "puoi_guardare": True})
        riprese_vetrina = continua[:12]
        continua = [c for c in continua if c.pop("_ammessa_home")][:12]
        riprese_punti = riprese_vetrina + [c for c in continua if c not in riprese_vetrina]
        from core import pulizia_visti
        tenuti = pulizia_visti.tenuti()
        for c in continua:
            percorso = self.percorso(c) if c["puoi_guardare"] and tenuti else None
            c["protetto"] = bool(percorso) and os.path.normcase(os.path.abspath(percorso)) in tenuti
        # nuovi arrivi (Raccolta, ultimi 14 giorni)
        nuovi, visti_nuovi = [], set()
        limite = (dt.datetime.now() - dt.timedelta(days=14)).strftime("%Y-%m-%d")
        stato_raccolta = raccolta.stato()
        pendenti = sum(1 for v in stato_raccolta.get("da_controllare", {}).values()
                       if isinstance(v, dict) and os.path.exists(v.get("sorgente") or ""))
        for x in reversed(stato_raccolta.get("storico") or []):
            if (x.get("quando") or "") < limite:
                continue
            an = catalogo.analizza(x.get("nuovo") or "")
            if an.get("tipo") == "episodio":
                s = next((y for y in serie if catalogo.chiave(y["titolo"]) == catalogo.chiave(an.get("serie") or "")
                          or y["id"] == catalogo.chiave(an.get("serie") or "")), None)
                if s and s["id"] not in visti_nuovi:
                    visti_nuovi.add(s["id"])
                    nuovi.append(s)
            elif an.get("tipo") == "film":
                f = film_per_chiave.get(catalogo.chiave(an.get("titolo") or ""))
                if f and f["id"] not in visti_nuovi:
                    visti_nuovi.add(f["id"])
                    nuovi.append(f)
        # in uscita nei prossimi 14 giorni
        oggi = dt.date.today().isoformat()
        tra = (dt.date.today() + dt.timedelta(days=14)).isoformat()
        uscita = sorted((s for s in serie if s["prossimo"] and s["prossimo"]["data"] and
                         oggi <= s["prossimo"]["data"] <= tra), key=lambda s: s["prossimo"]["data"])
        # in evidenza: quello che stai guardando, i titoli del momento, poi i nuovi e i migliori con uno sfondo
        momento = self._titoli_del_momento(serie, film, riprese_vetrina)
        evidenza, presi = [], set()
        for c in continua[:2] if momento else continua:
            k = c.get("serie") or c.get("film")
            b = per_id.get(k) if c["tipo"] == "episodio" else next((f for f in film if f["id"] == k), None)
            if b and k not in presi:
                presi.add(k)
                azione = {k: c[k] for k in ("st", "ep", "st_visuale", "ep_visuale") if k in c} if c["tipo"] == "episodio" else {}
                if azione and not c.get("punto_s"):
                    azione["nuovo"] = True
                evidenza.append(dict(b, motivo="Continua a guardare", azione=azione))
        for b in momento:
            if b["id"] not in presi:
                presi.add(b["id"])
                evidenza.append(b)
        for b in nuovi + sorted(serie, key=lambda x: -(x["voto"] or 0)):
            if len(evidenza) >= 6:
                break
            if b["id"] not in presi and (b.get("sfondo") or b.get("poster") or len(evidenza) < 3):
                presi.add(b["id"])
                evidenza.append(dict(b, motivo="Appena arrivato" if b in nuovi else "Dalla tua libreria", azione={}))
        ex = self._non_piu_sul_pc(a, serie, info_film, d)
        da_finire = [s for s in serie if 0 < s["visti"] < s["totale"]]
        from core import coordinatore
        app = getattr(self, "app", None)
        libero = not (getattr(app, "guardando", False) or coordinatore.in_gioco(app))
        if not self._locandine_compattate and libero:   # una volta per avvio, in sottofondo, a PC libero
            self._locandine_compattate = True

            def compatta():
                try:
                    prima, dopo = media.compatta_locandine()
                    if prima != dopo:
                        logging.info("copertine: %.1f MB -> %.1f MB", prima / 1e6, dopo / 1e6)
                except Exception:
                    logging.exception("compattazione copertine")
            threading.Thread(target=compatta, daemon=True, name="copertine").start()
        self._indice_attori(serie + film)
        for x in serie + film:
            if self.attori.get(x["id"]):
                x["attori"] = self.attori[x["id"]]
        self._sfondi_film(evidenza + continua)
        in_coda = self.coda()
        return {"pronta": True, "evidenza": evidenza[:6], "continua": continua[:12], "riprese": [{k: c[k] for k in ("tipo", "film", "serie", "st", "ep", "st_visuale", "ep_visuale", "titolo", "pct", "resto", "punto_s", "puoi_guardare") if k in c} for c in riprese_punti], "nuovi": nuovi[:20], "coda": in_coda[:20],
                "coda_ids": [v["id"] for v in in_coda],
                "acquisizioni_pendenti": pendenti,
                "uscita": uscita[:20], "da_finire": da_finire[:20],
                "serie": sorted([s for s in serie if s["tipo"] == "serie"], key=lambda x: x["titolo"].lower()),
                "anime": sorted([s for s in serie if s["tipo"] == "anime"], key=lambda x: x["titolo"].lower()),
                "film": sorted(film, key=lambda x: x["titolo"].lower()),
                "ex": ex,
                "conteggi": {"serie": len(serie), "film": len(film),
                             "episodi": sum(s["episodi"] for s in serie)}}

    def _non_piu_sul_pc(self, a, serie_brevi, info_film, dv):
        """Ricorda le schede di quello che hai e ritorna i titoli visti che non sono più sul PC:
        {"serie": [...], "anime": [...], "film": [...]} nello stesso formato delle card."""
        from core import archivio, media
        try:
            per_id = {x["id"]: x for x in serie_brevi}
            precedente = archivio.carica()
            schede_serie, schede_film = {}, {}
            for s in a.analisi or []:
                chiave = catalogo.chiave(s["nome"])
                breve = per_id[self._id_serie(s)]
                storico = precedente.get("serie", {}).get(chiave) or {}
                if not s.get("trovata"):
                    breve["totale"] = max(breve["totale"], storico.get("totale") or 0)
                scheda = archivio.scheda_serie(s, breve["totale"])
                scheda["generi"] = (s.get("info") or {}).get("generi") or (precedente.get("serie", {}).get(chiave) or {}).get("generi") or []
                for nome in media.chiavi_serie(s):
                    schede_serie.setdefault(nome, scheda)
            for titolo, anno, percorso in a.film or []:
                chiave = catalogo.chiave(titolo)
                info = info_film.get(percorso) or {}
                manuale = info.get("identificazione_manuale")
                scheda = archivio.scheda_film((info.get("titolo") or titolo) if manuale else titolo,
                                              (info.get("anno") or anno) if manuale else anno, info)
                scheda["generi"] = info.get("generi") or (precedente.get("film", {}).get(chiave) or {}).get("generi") or []
                schede_film[chiave] = scheda
                if manuale:
                    schede_film.setdefault(catalogo.chiave(scheda["titolo"]), scheda)
            archivio.ricorda(schede_serie, schede_film, precedente=precedente)
            ks, kf = archivio.presenti(a.analisi, a.film)
            kf.update(schede_film)
            serie, film = archivio.non_piu_sul_pc(dv, ks, kf)
        except Exception:
            logging.exception("titoli non più sul PC")
            return {"serie": [], "anime": [], "film": []}
        da_aggiornare = any(not x["scheda"] for x in serie + film) or any(archivio.senza_generi(x["scheda"]) for x in film) or any(
            x["scheda"] and x["scheda"].get("tmdb") and
            time.time() - x["scheda"].get("pubblicati_controllati", 0) > 86400 for x in serie)
        if da_aggiornare and time.time() - self._archivio_quando > 600:
            self._archivio_quando = time.time()
            threading.Thread(target=archivio.completa_da_tmdb, args=(serie, film), daemon=True).start()
        out = {"serie": [], "anime": [], "film": []}
        for x in serie:
            sc = x["scheda"] or {}
            # Senza totale noto non possiamo dedurre che la serie sia finita.
            totale = sc.get("totale") or 0
            out[sc.get("tipo") or "serie"].append({
                "id": "ex-" + x["chiave"], "ex": True, "tipo": sc.get("tipo") or "serie",
                "titolo": sc.get("titolo") or x["nome"], "poster": _img(sc.get("immagine")), "anno": sc.get("anno") or "",
                "voto": sc.get("voto"), "trama": sc.get("trama") or "", "generi": _generi.lista_attiva(_generi.per_serie(sc.get("generi"))),
                "episodi": 0, "totale": totale, "visti": x["visti"], "mancanti": 0,
                "per_stagione": [], "tmdb": sc.get("tmdb")})
        for x in film:
            sc = x["scheda"] or {}
            out["film"].append({
                "id": "ex-" + x["chiave"], "ex": True, "tipo": "film", "titolo": sc.get("titolo") or x["nome"],
                "poster": _img(sc.get("immagine")), "anno": sc.get("anno") or str(x.get("anno") or ""),
                "voto": sc.get("voto"), "trama": sc.get("trama") or "", "generi": _generi.lista_attiva(sc.get("generi")),
                "visto": True, "tmdb": sc.get("tmdb")})
        for v in out.values():
            v.sort(key=lambda t: t["titolo"].lower())
        return out

    def _indice_attori(self, titoli):
        """In sottofondo, una volta al giorno: gli attori di ogni titolo (TMDB), per cercare anche per attore."""
        from core import tmdb
        if not tmdb.attivo() or time.time() - self._attori_quando < 86400:
            return
        self._attori_quando = time.time()
        lavoro = [(x["id"], "movie" if x["tipo"] == "film" else "tv", x.get("tmdb")) for x in titoli if x.get("tmdb")]

        def lavora():
            for tid, tipo, idt in lavoro:
                try:
                    self.attori[tid] = [a["nome"] for a in tmdb.cast(tipo, idt, quanti=12)]
                except Exception:
                    pass
            try:
                tmdb.salva_cache()
            except Exception:
                pass
        threading.Thread(target=lavora, daemon=True, name="indice-attori").start()

    def _sfondi_film(self, voci):
        """I film in vetrina senza immagine larga (ricerche salvate prima che la chiedessi): la prendo dai dettagli
        di TMDB, che restano in memoria."""
        from core import tmdb
        if not tmdb.attivo():
            return
        for v in voci:
            if v.get("tipo") != "film" or (v.get("sfondo") and v.get("sfondo") != v.get("poster")):
                continue
            fid = v.get("tmdb") or next((f.get("tmdb") for f in [v] if f.get("tmdb")), None)
            if not fid and v.get("film"):
                trovato = self._trova_film(v["film"])
                if trovato:
                    from core import media
                    fid = (getattr(media.analizza_libreria, "film_info", {}).get(trovato[2]) or {}).get("id")
            if not fid:
                continue
            try:
                sf = self._cache(f"sfondo:{fid}", 86400, lambda fid=fid: (tmdb.dettagli_film(fid) or {}).get("sfondo"))
            except Exception:
                sf = None
            if sf:
                v["sfondo"] = _img(sf)

    # ------------------------------------------------------------------ scheda serie
    @staticmethod
    def _indice_serie_per_ripresa(analisi):
        from core import media
        indice = {}
        for serie in analisi:
            for chiave in media.chiavi_serie(serie):
                indice.setdefault(chiave, []).append(serie)
        return indice

    @staticmethod
    def _serie_della_ripresa(indice, voce):
        """Un titolo condiviso richiede una sola corrispondenza di percorso."""
        from core import identificazioni, media, visti
        candidati = indice.get(catalogo.chiave(visti.nome_serie(voce)), [])
        if len(candidati) < 2:
            return candidati[0] if candidati else None
        if not voce.get("percorso"):
            return None
        percorso = identificazioni.percorso_canonico(voce["percorso"])
        compatibili = [
            serie for serie in candidati if any(
                identificazioni.percorso_canonico(copia) == percorso
                for copia in media.percorsi_episodio(serie, voce.get("stagione"), voce.get("episodio"))
            )
        ]
        return compatibili[0] if len(compatibili) == 1 else None

    def _scelte_ripresa_serie(self, indice, attivita, voci):
        """Un'unica scelta per Home e scheda, senza cambiare i progressi."""
        from core import riprese as riprese_punti, visti

        riprese = {id(v) for v in attivita.get("continua") or []}
        scelte, parziali = {}, {}
        for voce in voci:
            if voce.get("tipo") != "episodio":
                continue
            serie = self._serie_della_ripresa(indice, voce)
            if serie is None:
                continue
            st, ep = voce.get("stagione"), voce.get("episodio")
            if type(st) is not int or type(ep) is not int:
                continue
            ripresa = id(voce) in riprese
            disponibile = bool(serie["locale"].get(st, {}).get(ep))
            # A stale partial must not outrank a newer completed episode.
            # Keep the legacy order when timestamps are absent or equal.
            residua = ripresa and bool(voce.get("visto"))
            # An episode only peeked at must not replace the one being watched: Home would then hide the whole series.
            sfiorato = ripresa and not riprese_punti.ammessa_home(voce)
            istante = visti._istante(voce.get("ultima_visione"))
            peso = (not disponibile, residua, sfiorato, istante is None,
                    -istante if istante is not None else 0, not ripresa)
            sid = id(serie)
            if sid not in scelte or peso < scelte[sid][2]:
                scelte[sid] = (voce, ripresa, peso)
            if ripresa and not residua:
                k = sid, st, ep
                if k not in parziali or peso < parziali[k][2]:
                    parziali[k] = (voce, ripresa, peso)
        # When the next episode is already partially watched, keep its point.
        for sid, (voce, ripresa, peso) in scelte.items():
            if not ripresa:
                parziale = parziali.get((sid, voce["stagione"], voce["episodio"]))
                if parziale:
                    scelte[sid] = (parziale[0], True, peso)
        return scelte

    def _scelta_ripresa(self, s):
        from core import visti
        a = self.arc()
        att = self._attivita()
        voci = visti.voci_continua(att)
        indice = self._indice_serie_per_ripresa(a.analisi or [])
        scelta = self._scelte_ripresa_serie(indice, att, voci).get(id(s))
        return scelta if scelta and not scelta[2][0] else None

    def _episodio_a_meta(self, s, scelta=None):
        """(stagione, episodio, percentuale, minuti rimasti) della ripresa selezionata."""
        scelta = scelta if scelta is not None else self._scelta_ripresa(s)
        if scelta and scelta[1]:
            voce = scelta[0]
            return voce["stagione"], voce["episodio"], float(voce.get("percentuale") or 0), voce.get("minuti_restanti")
        return None

    def _avanzamenti_parziali(self, s):
        """{(stagione, episodio): (percentuale, minuti rimasti)} di ogni episodio non visto lasciato a metà.
        Il bersaglio di «Continua» resta uno solo: qui si leggono soltanto le barre."""
        from core import visti
        a = self.arc()
        att = self._attivita()
        riprese = {id(v) for v in att.get("continua") or []}
        indice = self._indice_serie_per_ripresa(a.analisi or [])
        parziali = {}
        for voce in visti.voci_continua(att):   # dalla visione più recente
            st, ep, pct = voce.get("stagione"), voce.get("episodio"), voce.get("percentuale")
            if (id(voce) not in riprese or voce.get("tipo") != "episodio" or voce.get("visto")
                    or type(st) is not int or type(ep) is not int or not pct
                    or self._serie_della_ripresa(indice, voce) is not s):
                continue
            parziali.setdefault((st, ep), (max(0, min(100, round(pct))), voce.get("minuti_restanti")))
        return parziali

    def _serie_archiviata(self, sid, dv):
        """Scheda consultabile anche dopo la rimozione dell'ultimo file."""
        from core import archivio, media, tmdb
        a = self.arc()
        presenti, film = archivio.presenti(a.analisi, a.film)
        serie, _ = archivio.non_piu_sul_pc(dv, presenti, film)
        voce = next((x for x in serie if x["chiave"] == sid), None)
        if not voce:
            return None
        storico = voce["scheda"] or {}
        nome = voce["nome"]
        try:
            sc = (self._cache(f"episodi:{storico['tmdb']}:{tmdb.lingua_tmdb()}", 600,
                              lambda: tmdb.scheda_serie(nome, id_tmdb=storico["tmdb"], completa_episodi=True)) if storico.get("tmdb")
                  else media.scheda_serie(nome, media._carica_cache()))
        except Exception:
            sc = None
        if sc and (not archivio._anno_serie_coerente(nome, (sc.get("premiered") or "")[:4])
                   or (storico.get("tmdb") and sc.get("id") != storico["tmdb"])):
            sc = None  # Do not let a fresh lookup replace the archived edition identity.
        s = media.descrivi_serie(nome, {}, sc, storico.get("tipo") == "anime")
        if not sc:
            s["info"] = {"nome": storico.get("titolo") or nome, "anno": storico.get("anno") or catalogo.anno_serie(nome),
                         "immagine": storico.get("immagine"), "trama": storico.get("trama"),
                         "voto": storico.get("voto"), "generi": storico.get("generi"),
                         "id": storico.get("tmdb"), "fonte": "tmdb" if storico.get("tmdb") else None}
        media.applica_visti([s], dv)
        return s, storico.get("totale") or 0

    @staticmethod
    def _visualizzazione_stagioni(stagioni, ordine, prossimo_da_vedere, prossimo, manca_prima=None):
        """Project only complete verified catalog rows; keep canonical action coordinates."""
        if not ordine:
            return None
        originals = {(st["n"], e["n"]): e for st in stagioni if st["n"] > 0
                     for e in st["episodi"]}
        reverse = {tuple(p): tuple(map(int, key.split("x"))) for key, p in ordine.items()}
        if (len(reverse) != len(ordine) or set(reverse) != set(originals)
                or len({st for st, _ in originals}) != 1):
            # Local or historical coordinates outside this order must remain visible as-is.
            return None

        def visual_pointer(pointer):
            if not pointer:
                return pointer
            original = (pointer["st"], pointer["ep"])
            if original not in reverse:
                return None
            st, ep = reverse[original]
            return dict(pointer, st=st, ep=ep, st_canonica=original[0], ep_canonico=original[1])

        next_watch, next_air = visual_pointer(prossimo_da_vedere), visual_pointer(prossimo)
        if (prossimo_da_vedere and not next_watch) or (prossimo and not next_air):
            return None
        groups = {}
        for original, (st, n) in sorted(reverse.items(), key=lambda item: item[1]):
            groups.setdefault(st, []).append(dict(originals[original], n=n,
                                                 st_canonica=original[0], ep_canonico=original[1]))
        visual = [{"n": st, "st_canonica": eps[0]["st_canonica"], "episodi": eps,
                   "hai": sum(e["hai"] for e in eps), "visti": sum(e["visto"] for e in eps),
                   "totale": sum(not e["arrivo"] or e["visto"] for e in eps)} for st, eps in groups.items()]
        visual.extend(st for st in stagioni if st["n"] == 0)
        return {"stagioni": visual, "prossimo_da_vedere": next_watch, "prossimo": next_air, "manca_prima": visual_pointer(manca_prima),
                "per_stagione": [{k: st[k] for k in ("n", "hai", "visti", "totale")}
                                 for st in visual if st["n"] > 0]}

    @staticmethod
    def _manca_prima(stagioni, prossimo):
        """Il primo episodio non visto e non sul PC fra l'ultimo visto e quello proposto, e quanti sono."""
        if prossimo and prossimo.get("a_meta"):
            return None
        limite = (prossimo["st"], prossimo["ep"]) if prossimo else None
        tutti = [((st["n"], e["n"]), e) for st in stagioni if st["n"] > 0 for e in st["episodi"]]
        ultimo = max((k for k, e in tutti if e["visto"] and (limite is None or k < limite)), default=None)
        buco = sorted(k for k, e in tutti if ultimo and k > ultimo and (limite is None or k < limite) and not (e["hai"] or e["visto"] or e["arrivo"]))
        return {"st": buco[0][0], "ep": buco[0][1], "quanti": len(buco)} if buco else None

    def serie(self, sid):
        from core import da_vedere, giudizi, media, tmdb, visti
        s = self._trova_serie(sid)
        archiviata = s is None
        totale_archiviato = 0
        if not s:
            archivio = self._serie_archiviata(sid, visti.carica())
            if not archivio:
                return {"errore": lingua.t("server.serie_non_trovata")}
            s, totale_archiviato = archivio
        if not hasattr(self, "_aggiunti_serie"):
            self._aggiunti_serie = {}
        if not archiviata and id(s) not in self._aggiunti_serie:
            self._aggiunti_serie[id(s)] = self._calcola_aggiunto_serie(s)
        b = self._serie_breve(s)
        if archiviata:
            b.update(id=sid, ex=True, aggiunto=0, totale=max(b["totale"], totale_archiviato))
        try:
            sc = (s.get("_scheda") or (None if archiviata or s.get("componenti") else
                                      media.scheda_serie(s["nome"], media._carica_cache()))) or {}
        except Exception:
            sc = {}
        completa = None
        info = s.get("info") or {}
        if not archiviata and info.get("fonte") == "tmdb" and info.get("id"):
            try:
                # Mantieni lo snapshot della libreria se la rilettura non riesce.
                completa = self._cache(f"episodi:{info['id']}:{tmdb.lingua_tmdb()}", 600,
                                       lambda: tmdb.scheda_serie(s["nome"], id_tmdb=info["id"],
                                                                 completa_episodi=True))
            except Exception:
                pass
        per_st = {}
        for scheda in (sc, completa or {}):
            for e in ((scheda.get("_embedded") or {}).get("episodes") or []):
                if e.get("number") is not None and e.get("type", "regular") == "regular":
                    stagione = per_st.setdefault(e["season"], {})
                    stagione[e["number"]] = dict(stagione.get(e["number"], {}),
                                                  **{k: v for k, v in e.items() if v is not None and v != ""})
        alias = () if s.get("riconciliazione_incerta") else (*s.get("alias", []), (s.get("info") or {}).get("nome"))
        gia = visti.episodi_visti(visti.carica(), s["nome"], alias)
        # La cronologia resta consultabile anche con il catalogo online indisponibile
        # o incompleto. Mantieni i numeri realmente registrati, senza inventare episodi.
        for st, dati in (s.get("stagioni") or {}).items():
            for n, titolo, data in (*dati.get("mancano", []), *dati.get("visti_senza_file", []),
                                   *dati.get("arrivo", [])):
                per_st.setdefault(st, {}).setdefault(n, {"name": titolo, "airdate": _data(data)})
        for st, n in gia:
            per_st.setdefault(st, {}).setdefault(n, {})
        oggi = dt.date.today()
        stagioni = []
        prossimo_da_vedere = None
        for st in sorted(set(per_st) | set(s["locale"]), key=lambda n: (n == 0, n)):
            eps = []
            for n in sorted(set(per_st.get(st, {})) | set(s["locale"].get(st, {}))):
                e = per_st.get(st, {}).get(n, {})
                data = media._data(e.get("airdate"))
                hai = n in s["locale"].get(st, {})
                visto = (st, n) in gia
                voce = {"n": n, "titolo": e.get("name") or "", "data": _fmt_data(data),
                        "durata": e.get("runtime"), "immagine": _img(e.get("still") or (e.get("image") or {}).get("original")
                                                                    or (e.get("image") or {}).get("medium")), "hai": hai, "visto": visto,
                        "data_iso": _data(data),
                        "arrivo": bool((data and data > oggi) or (data is None and not hai and not visto)),
                        "trama": catalogo.accorcia(e.get("overview") or media._testo(e.get("summary")), 300)}
                eps.append(voce)
                if st != 0 and hai and not visto and not voce["arrivo"] and prossimo_da_vedere is None:
                    prossimo_da_vedere = {"st": st, "ep": n, "titolo": voce["titolo"]}
            stagioni.append({"n": st, "episodi": eps, "hai": sum(1 for x in eps if x["hai"]),
                             "visti": sum(1 for x in eps if x["visto"]), "totale": sum(1 for x in eps if not x["arrivo"] or x["visto"])})
        # Un episodio lasciato a metà (da qualsiasi dispositivo) vale più del «primo non visto»:
        # «Continua» deve riprendere da lì, anche se MyCinema lo ha già segnato come visto.
        scelta = self._scelta_ripresa(s) if not archiviata else None
        a_meta = self._episodio_a_meta(s, scelta) if scelta else None
        if scelta and not scelta[1]:
            voce = scelta[0]
            e = per_st.get(voce["stagione"], {}).get(voce["episodio"], {})
            prossimo_da_vedere = {"st": voce["stagione"], "ep": voce["episodio"], "titolo": e.get("name") or ""}
        parziali = self._avanzamenti_parziali(s) if not archiviata else {}
        for stg in stagioni:   # cambiando episodio, quello lasciato a metà conserva la sua barra
            for voce in stg["episodi"]:
                if voce["hai"] and not voce["visto"] and (stg["n"], voce["n"]) in parziali:
                    voce["pct"], voce["resto"] = parziali[stg["n"], voce["n"]]
        if a_meta:
            e = per_st.get(a_meta[0], {}).get(a_meta[1], {})
            prossimo_da_vedere = {"st": a_meta[0], "ep": a_meta[1], "titolo": e.get("name") or "", "a_meta": True}
            for stg in stagioni:   # barra di avanzamento sulla scheda dell'episodio
                if stg["n"] == a_meta[0]:
                    for voce in stg["episodi"]:
                        if voce["n"] == a_meta[1]:
                            voce["pct"] = max(0, min(100, round(a_meta[2])))
                            voce["resto"] = a_meta[3]
        i = s.get("info") or {}
        manca_prima = self._manca_prima(stagioni, prossimo_da_vedere) if not archiviata and not s.get("riconciliazione_incerta") else None
        result = dict(b, stagioni=stagioni, manca_prima=manca_prima, prossimo_da_vedere=prossimo_da_vedere, tmdb=i.get("id") if
                      i.get("fonte") == "tmdb" else None, url=i.get("url"))
        result["giudizio"] = giudizi.di("serie", result["tmdb"])
        prefisso = da_vedere.chiave_voce({"tipo": "episodio", "nome": s["nome"], "stagione": "", "episodio": ""})[:-1]
        result["in_lista"] = [v["id"][len(prefisso):] for v in da_vedere.elenco() if str(v.get("id")).startswith(prefisso)]   # «2|1»
        result["storia"] = any(st["n"] > 0 and any(e["visto"] and e["trama"] for e in st["episodi"]) for st in stagioni)
        result["lacune_episodi"] = [] if archiviata else media.lacune_da_vedere(s, stagioni)
        if media.numerazione_visuale(s):
            ordine = s["_scheda"]["ordine_visuale"]
            if completa and completa.get("ordine_visuale") and completa["ordine_visuale"] != ordine:
                ordine = None
            visual = self._visualizzazione_stagioni(stagioni, ordine, prossimo_da_vedere, b.get("prossimo"), manca_prima)
            if visual:
                result["visualizzazione_stagioni"] = visual
                result["lacune_episodi"] = [] if archiviata else media.lacune_da_vedere(s, stagioni, media.numerazione_visuale(s))
        return result

    # ------------------------------------------------------------------ scheda film
    def film(self, fid, solo_base=False):
        from core import coda, giudizi, media, tmdb, visti
        copie = self.copie_film(fid)
        if not copie:
            return {"errore": lingua.t("server.film_non_trovato")}
        titolo, anno, percorso = copie[0]
        info_film = getattr(media.analizza_libreria, "film_info", {})
        b = self._film_breve(titolo, anno, percorso, info_film, visti.carica(), copie=copie)
        det, parti, universo, altre = {}, [], None, None
        # Native clients can display local content before optional online requests.
        if not solo_base and b.get("tmdb") and tmdb.attivo():
            try:
                det = tmdb.dettagli_film(b["tmdb"]) or {}
                if det.get("saga"):
                    parti = self._parti(tmdb.saga(det["saga"]["id"]), ("film", b["tmdb"]))
            except Exception:
                logging.exception("dettagli film")
            try:   # a parte: una saga che non risponde non toglie anche l'universo
                universo, altre = self._collegati(b["tmdb"])
            except Exception:
                logging.exception("titoli collegati")
        edizione = info_film.get(percorso) or {}
        if edizione.get("opera_id"):
            b["anno_opera"] = edizione.get("anno_opera")
        return dict(b, sfondo=_img(det.get("sfondo")) or b["sfondo"] or b["poster"], durata=det.get("durata"),
                    generi=_generi.lista_attiva(det["generi"]) if "generi" in det else b["generi"], trama=det.get("trama") or b["trama"],
                    saga={"nome": det["saga"]["nome"], "parti": parti} if det.get("saga") else None, collegati=universo, altre=altre,
                    protetto=self._protetto(p for _, _, p in copie), giudizio=giudizi.di("film", b.get("tmdb")), in_coda=b["id"] in coda.elenco())

    @staticmethod
    def _protetto(percorsi):
        """«Non cancellare»: la pulizia automatica non tocca nessuna di queste copie."""
        from core import pulizia_visti
        tenuti = pulizia_visti.tenuti()
        return all(os.path.normcase(os.path.abspath(p)) in tenuti for p in percorsi)

    def _parti(self, elenco, questo):
        """I film di una saga o di un universo, con quelli visti e quelli sul PC. [questo]: (tipo, id), perché film e serie hanno numeri uguali."""
        from core import da_vedere, media, visti
        info_film, dv = getattr(media.analizza_libreria, "film_info", {}), visti.carica()
        miei, titoli = {}, {}
        for t, anno, p in self.arc().film or []:
            miei.setdefault((info_film.get(p) or {}).get("id"), self._id_film(t, anno))
            titoli.setdefault((catalogo.chiave(t), str(anno or "")), self._id_film(t, anno))
        miei.pop(None, None)
        parti = [self._parte_serie(p, dv, questo) if p.get("tipo") == "serie" else
                {"tipo": "film", "titolo": p["titolo"], "anno": p["anno"], "poster": _img(p.get("immagine")), "film": mio, "hai": mio is not None, "questo": ("film", p["id"]) == questo,
                 "visto": visti.film_visto(dv, p["titolo"], p["anno"]),
                 "voce": {"tipo": "film", "nome": p["titolo"], "anno": p["anno"], "immagine": p.get("immagine"), "trama": p.get("trama"), "url": p.get("url"), "tmdb_id": p["id"]}}
                for p in elenco for mio in ((miei.get(p["id"]) or titoli.get((catalogo.chiave(p["titolo"]), str(p["anno"] or "")))) if p.get("tipo") != "serie" else None,)]
        in_lista = {da_vedere.chiave_voce(v) for v in da_vedere.elenco()}
        for p in parti:   # quelli che mancano si mettono in «Da recuperare» dalla copertina
            p["id_lista"] = da_vedere.chiave_voce(p["voce"])
            p["in_lista"] = p["id_lista"] in in_lista
        return parti

    def _parte_serie(self, p, dv, questo=None):
        """Una serie tra i film collegati. Vista: niente da vedere sul PC e niente che manca, oppure già vista e cancellata."""
        from core import visti
        nome = catalogo.chiave(p["nome"])
        mia = next((s for s in self.arc().analisi or [] if (s.get("info") or {}).get("fonte") == "tmdb" and s["info"].get("id") == p["id"]
                    or nome in {catalogo.chiave(n) for n in (s["nome"], (s.get("info") or {}).get("nome") or "")}), None)
        b = self._serie_breve(mia) if mia else None
        visto = b["visti"] > 0 and not b["disponibili_da_vedere"] and not b["mancanti"] if b else bool(visti.episodi_visti(dv, p["nome"]))
        return {"tipo": "serie", "titolo": p["nome"], "anno": p["anno"], "poster": _img(p.get("immagine")), "serie": b["id"] if b else None,
                "hai": bool(b and b["episodi"]), "questo": ("serie", p["id"]) == questo, "visto": visto, "tmdb": p["id"],
                "voce": {"tipo": "serie", "nome": p["nome"], "anno": p["anno"], "immagine": p.get("immagine"), "trama": p.get("trama") or "", "url": p.get("url"), "tmdb_id": p["id"]}}

    def collegati(self, tipo, id_tmdb):
        """Le righe dei titoli collegati per le schede che non le hanno già: serie, anime e titoli che non sono sul PC. A parte, perché la prima volta è lento."""
        from core import tmdb
        if tipo not in ("movie", "tv") or not re.fullmatch(r"[0-9]{1,9}", str(id_tmdb)) or not tmdb.attivo():
            return {}
        try:
            universo, altre = self._collegati(int(id_tmdb), "film" if tipo == "movie" else "serie")
        except Exception:
            logging.exception("titoli collegati")
            return {}
        return {k: v for k, v in (("collegati", universo), ("altre", altre)) if v}

    def _collegati(self, id_tmdb, tipo="film"):
        """Marvel, DC…: film e serie in ordine di uscita. «prossimo» è il primo da vedere dopo questo, None se sono finiti. A parte, le serie della stessa casa che raccontano altro."""
        from core import tmdb
        u = tmdb.universo(id_tmdb, tipo)
        if not u:
            return None, None
        parti = self._parti(u["parti"], (tipo, id_tmdb))
        for p in parti:
            p["prossimo"] = False
        qui = next((i for i, p in enumerate(parti) if p["questo"]), -1)
        dopo = next((p for p in parti[qui + 1:] if not p["visto"]), None) if qui >= 0 else None
        if dopo:
            dopo["prossimo"] = True
        altre = {"nome": lingua.t("server.altre_marvel"), "parti": self._parti(u["altre"], (tipo, id_tmdb))} if u["altre"] else None
        return {"nome": u["nome"], "parti": parti} if parti else None, altre

    def coda(self):
        """I film in coda che sono sul PC, nell'ordine scelto."""
        from core import coda
        film = coda.elenco()
        if not film:
            return []
        from core import media, visti
        info_film, d = getattr(media.analizza_libreria, "film_info", {}), visti.carica()
        per_id = {}
        for t, an, p, copie in self.film_uniti():
            for x in {self._id_film(t, an), *(self._id_film(y[0], an) for y in copie)} & set(film):
                per_id[x] = dict(self._film_breve(t, an, p, info_film, d, None, copie), id=x)
        return [per_id[x] for x in film if x in per_id]

    def storia(self, sid):
        """«La storia fin qui»: le trame degli episodi fino a dove si è arrivati, mai oltre."""
        s = self.serie(sid)
        if s.get("errore"):
            return s
        s = {**s, **(s.get("visualizzazione_stagioni") or {})}
        prossimo = s.get("prossimo_da_vedere")
        stagioni = [st for st in s["stagioni"] if st["n"] > 0]
        visti = [(st["n"], e["n"]) for st in stagioni for e in st["episodi"] if e["visto"]]
        # Riguardando una serie già finita il punto è l'episodio di adesso; altrimenti l'ultimo visto prima del prossimo.
        limite = (prossimo["st"], prossimo["ep"]) if prossimo else None
        fino = max((v for v in visti if limite is None or v < limite), default=None)
        if fino is None:
            return {"titolo": s["titolo"], "fino": None, "stagioni": []}
        parti = [{"n": st["n"], "episodi": [{"n": e["n"], "titolo": e["titolo"], "trama": e["trama"]} for e in st["episodi"] if (st["n"], e["n"]) <= fino and e["trama"]]} for st in stagioni]
        return {"titolo": s["titolo"], "fino": {"st": fino[0], "ep": fino[1]}, "stagioni": [p for p in parti if p["episodi"]]}

    def film_dopo(self, fid):
        """Finito un film: il prossimo della coda; se abilitato, in alternativa tra quelli collegati (l'universo, se no la saga), solo se è sul PC."""
        dopo = next((x for x in self.coda() if x["id"] != fid), None)
        if dopo:
            return {"film": dopo["id"], "serie": None, "titolo": dopo["titolo"], "anno": dopo["anno"], "poster": dopo["poster"], "gruppo": lingua.t("coda.titolo")}
        if impostazioni.carica().get("coda_suggerimenti") is not True:
            return {}
        f = self.film(fid)
        for gruppo in (f.get("collegati"), f.get("saga")):
            parti = (gruppo or {}).get("parti") or []
            qui = next((i for i, p in enumerate(parti) if p["questo"]), None)
            dopo = None if qui is None else next((p for p in parti[qui + 1:] if p["hai"] and not p["visto"]), None)
            if dopo:
                return {"film": dopo.get("film"), "serie": dopo.get("serie"), "titolo": dopo["titolo"], "anno": dopo["anno"], "poster": dopo["poster"], "gruppo": gruppo["nome"]}
        return {}

    # ------------------------------------------------------------------ extra (lenti: a parte)
    def extra(self, tipo, tmdb_id):
        from core import tmdb
        if not tmdb_id or not tmdb.attivo():
            return {}

        def calcola():
            out = {}
            try:
                out["trailer"] = tmdb.trailer(tipo, tmdb_id)
            except Exception:
                pass
            try:
                dove = tmdb.dove_guardarlo(tipo, tmdb_id)
                out["dove"] = dove
            except Exception:
                pass
            return out
        return self._cache(f"extra:{tipo}:{tmdb_id}", 3600, calcola)

    def stato(self):
        def calcola():
            try:
                ui = getattr(self.app, "ui", None)
                in_corso = ui.in_visione() if ui else []
            except Exception:
                in_corso = []
            a = self.arc()
            agg = getattr(self.app, "ui", None) and getattr(self.app.ui, "pagine", None)
            return {"aggiornamento": (agg.agg_info or {}).get("versione") if agg else None,
                    "visione": [_in_breve(x) for x in in_corso],
                    "caricamento": bool(a.in_corso)}
        from core import notifiche_recenti
        try:
            nuove = notifiche_recenti.non_lette()
        except Exception:
            nuove = 0
        imp = impostazioni.carica()
        return dict(self._cache("stato", 5, calcola), lingua=lingua.lingua_attiva(), notifiche=nuove, comandi=impostazioni.comandi_player(),
                    riquadro_visione=imp.get("riquadro_visione", True), barra=[imp.get("barra_1", ""), imp.get("barra_2", "")])

    def percorso(self, corpo):
        if corpo.get("film"):
            from core import identificazioni
            copie = [x[2] for x in self.copie_film(corpo["film"])]
            if len(copie) > 1:
                # Iniziato in una copia: si riprende da quella. Poi la prima che si apre.
                per_percorso = {identificazioni.percorso_canonico(p): p for p in copie}
                for voce in self._attivita().get("continua", []):
                    p = voce.get("percorso") and per_percorso.get(identificazioni.percorso_canonico(voce["percorso"]))
                    if p and os.path.isfile(p):
                        return p
                return next((p for p in copie if os.path.isfile(p)), copie[0])
            return copie[0] if copie else None
        s = self._trova_serie(corpo.get("serie"))
        if not s:
            return None
        from core import identificazioni, media
        st, ep = int(corpo.get("st") or 0), int(corpo.get("ep") or 0)
        copie = media.percorsi_episodio(s, st, ep)
        if len(copie) > 1:
            per_percorso = {identificazioni.percorso_canonico(p): p for p in copie}
            for voce in self._attivita().get("continua", []):
                if (voce.get("stagione"), voce.get("episodio")) == (st, ep) and voce.get("percorso"):
                    p = per_percorso.get(identificazioni.percorso_canonico(voce["percorso"]))
                    if p and os.path.isfile(p):
                        return p
            return next((p for p in copie if os.path.isfile(p)), copie[0])
        return copie[0] if copie else None


# --------------------------------------------------------------------------- server

# Codici Samsung più comuni → nome commerciale (gli altri restano col codice, es. «SM-A546B»)
MODELLI_NOTI = {"SM-S921": "Galaxy S24", "SM-S926": "Galaxy S24+", "SM-S928": "Galaxy S24 Ultra",
                "SM-S931": "Galaxy S25", "SM-S936": "Galaxy S25+", "SM-S938": "Galaxy S25 Ultra",
                "SM-S911": "Galaxy S23", "SM-S916": "Galaxy S23+", "SM-S918": "Galaxy S23 Ultra"}


def descrivi_dispositivo(ua, modo=""):
    """Nome leggibile di un telefono collegato, dal suo User-Agent: con che cosa è entrato (app MyCinema,
    icona sulla Home, Chrome, Samsung Internet…), sistema e, se il telefono lo dice, il modello.
    Così due accessi dallo stesso telefono con app diverse si distinguono nell'elenco."""
    ua = str(ua or "")
    if modo == "tv":
        return "App CineFresh · " + ua[:40]
    if not ua.strip() or ua.strip() == "Telefono":
        return "Dispositivo"
    if "MyCinemaAndroid" in ua or "MyCinemaiOS" in ua or "; wv)" in ua:
        app = "App CineFresh"
    elif "SamsungBrowser" in ua:
        app = "Samsung Internet"
    elif "EdgA/" in ua or "EdgiOS/" in ua or "Edg/" in ua:
        app = "Edge"
    elif "Firefox/" in ua or "FxiOS/" in ua:
        app = "Firefox"
    elif "OPR/" in ua or "OPT/" in ua:
        app = "Opera"
    elif "CriOS/" in ua or re.search(r"\bChrom", ua):   # «Chrom» anche nelle vecchie sessioni tagliate a 80
        app = "Chrome"
    elif "Safari" in ua or "iPhone" in ua or "iPad" in ua:
        app = "Safari"
    else:
        app = "Browser"
    if modo == "schermata" and app != "App CineFresh":
        app = f"Icona sulla Home ({app})"
    if "iPhone" in ua:
        sistema = "iPhone"
    elif "iPad" in ua:
        sistema = "iPad"
    elif "Android" in ua:
        m = re.search(r"Android (\d+)", ua)
        # Chrome dichiara sempre «Android 10; K»: versione finta, meglio non mostrarla
        sistema = f"Android {m.group(1)}" if m and "; K)" not in ua else "Android"
    elif "Windows" in ua:
        sistema = "Windows"
    elif "Macintosh" in ua:
        sistema = "Mac"
    else:
        sistema = "Dispositivo"
    parti = [app, sistema]
    m = re.search(r"Android [\d.]+; ([^;)]+)", ua)
    if m:
        modello = m.group(1).split(" Build/")[0].strip()
        if modello and modello not in ("K", "Mobile", "wv") and len(modello) <= 30:
            parti.append(MODELLI_NOTI.get(modello[:7], modello))
    return " · ".join(parti)


def _larghezza(testo):
    """I punti del lato lungo dello schermo di un telefono; 0 se non è un numero sensato."""
    return int(testo) if str(testo or "").isdigit() and 640 <= int(testo) <= 8192 else 0


def _numero(v):
    """Un numero dal file delle impostazioni; qualsiasi valore strano vale 0 (= scaduto)."""
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0

class Server:
    def __init__(self, app):
        self.app = app
        self.dati = Dati(app)
        from core.ui_web_pagine import Pagine
        self.pagine = Pagine(app, self.dati)
        self.chiave = secrets.token_urlsafe(18)
        self.httpd = None
        self._thread_server = None
        self.porta = None
        self.finestra = None   # il processo della finestra
        self.httpd_tel = None   # MyCinema sul telefono (rete di casa)
        self._pin_lock = threading.RLock()
        self._player_lock = threading.RLock()
        self._player = None
        self._player_in_chiusura = False
        from core.tv import Collegamenti
        self.tv = Collegamenti()

    # ------------------------------------------------------------------ MyCinema sul telefono
    PORTA_TELEFONO = 47672

    ultimo_telefono = 0.0
    _scarichi_iphone = None

    def scarichi_iphone(self):
        from core import compiti, coordinatore, scarico_iphone
        with self._player_lock:
            if self._scarichi_iphone is None:
                self._scarichi_iphone = scarico_iphone.Scarichi(lambda: compiti.in_visione_ovunque(self.app) or coordinatore.in_gioco(self.app),
                                                               lambda: setattr(self, "ultimo_telefono", time.monotonic()))
            return self._scarichi_iphone

    def telefono_attivo(self, secondi=10 * 60):
        """True se il telefono (web app o app Android) ha usato MyCinema negli ultimi «secondi»."""
        return bool(self.ultimo_telefono) and time.monotonic() - self.ultimo_telefono < secondi

    def _sessione_ok(self, cookie, agente=""):
        tok = ""
        for parte in (cookie or "").split(";"):
            k, _, v = parte.strip().partition("=")
            if k == "mc":
                tok = v
        if not self._gettone_ok(tok):
            return False
        self._annota_app(impostazioni.dispositivo.get(), agente)
        return True

    @staticmethod
    def _annota_app(impronta, agente):
        """L'app del telefono si è aggiornata: l'elenco dei dispositivi deve dire la versione di adesso, non quella del primo accesso."""
        agente = str(agente or "")[:300]
        if not agente.startswith(("MyCinemaAndroid/", "MyCinemaiOS/")):
            return
        if ((impostazioni.carica().get("web_sessioni") or {}).get(impronta) or {}).get("nome") in (None, agente):
            return

        def aggiorna(sessioni):
            if impronta in sessioni:
                sessioni[impronta] = dict(sessioni[impronta], nome=agente)
            return sessioni
        try:
            impostazioni.aggiorna_sessioni_web(aggiorna)
        except OSError:
            logging.exception("versione dell'app non annotata")

    @staticmethod
    def _impronte_valide():
        """Le sessioni ancora buone per il profilo attivo (nel file ci sono solo le impronte)."""
        ora = time.time()
        from core import profili
        identificativo = profili.id_attivo()
        return [k for k, v in (impostazioni.carica().get("web_sessioni") or {}).items()
                if isinstance(v, dict) and _numero(v.get("scadenza")) > ora
                and v.get("profilo", "principale") == identificativo]

    def _gettone_ok(self, tok):
        if not tok:
            return False
        impronta = hashlib.sha256(tok.encode()).hexdigest()
        if not any(secrets.compare_digest(impronta, k) for k in self._impronte_valide()):
            return False
        self._rinnova(impronta)
        impostazioni.dispositivo.set(impronta)
        return True

    @staticmethod
    def _rinnova(impronta):
        """Chi usa l'app non rimette il PIN: la sessione scade solo dopo un periodo intero senza usarla. Si scrive una volta al giorno."""
        def scadenza(v):
            return time.time() + (_numero(v.get("giorni")) or 30) * 24 * 3600
        v = (impostazioni.carica().get("web_sessioni") or {}).get(impronta) or {}
        if "preferenze" in v and scadenza(v) - _numero(v.get("scadenza")) < 24 * 3600:
            return
        iniziali = impostazioni.preferenze_iniziali()

        def rinnova(sessioni):   # revocata un attimo prima: non rinasce
            if impronta in sessioni:
                sessioni[impronta] = dict({"preferenze": iniziali}, **dict(sessioni[impronta], scadenza=max(scadenza(sessioni[impronta]), _numero(sessioni[impronta].get("scadenza")))))
            return sessioni
        try:
            impostazioni.aggiorna_sessioni_web(rinnova)
        except OSError:
            logging.exception("sessione non rinnovata")

    @staticmethod
    def _ancora_collegato(server, impronta):
        """Per le risposte lunghe: scollegato dal PC, o spenta la parte per i telefoni, uno scaricamento non va avanti fino alla fine."""
        return not getattr(server, "spento", False) and impronta in (impostazioni.carica().get("web_sessioni") or {})

    def biglietto_tv(self, tok):
        return self.tv.biglietto(hashlib.sha256(tok.encode()).hexdigest())

    @staticmethod
    def _file_tentativi_pin():
        # Il file contiene solo impronte SHA-256 degli IP e tempi/contatori: mai IP o altri dati personali.
        return os.path.join(android.cartella_dati(), "web_pin_tentativi.json")

    def _carica_tentativi_pin(self):
        percorso = self._file_tentativi_pin()
        try:
            with open(percorso, encoding="utf-8") as f:
                dati = json.load(f)
            if not isinstance(dati, dict):
                raise ValueError("formato non valido")
            return dati
        except FileNotFoundError:
            return {}
        except (ValueError, UnicodeError):
            # Un file rovinato non deve chiudere fuori il telefono per sempre: lo metto da parte e riparto.
            # Chi prova a indovinare il PIN non può scriverlo (sta nella cartella dati del PC).
            logging.exception("blocco tentativi PIN illeggibile: messo da parte")
            try:
                os.replace(percorso, percorso + ".corrotto")
            except OSError:
                logging.exception("blocco tentativi PIN: impossibile metterlo da parte")
                raise
            return {}

    # Errori concessi prima del blocco (un errore di battitura non deve chiudere fuori), poi attese crescenti.
    PIN_ERRORI_LIBERI = 2
    PIN_ATTESE = (60, 120, 300, 900)
    PIN_DIMENTICA_DOPO = 24 * 3600   # dopo un giorno senza errori il contatore riparte da zero

    def _salva_tentativi_pin(self, dati):
        # Scrittura atomica come per le impostazioni, per non perdere lo stato in caso di arresto.
        impostazioni._scrivi_atomico(self._file_tentativi_pin(),
                                     json.dumps(dati, ensure_ascii=False, separators=(",", ":")))

    def accedi(self, pin, nome, indirizzo_ip="127.0.0.1", modo=""):
        ora = time.time()
        impronta_ip = hashlib.sha256(str(indirizzo_ip or "sconosciuto").encode("utf-8")).hexdigest()
        if not hasattr(self, "_pin_lock"):
            self._pin_lock = threading.RLock()
        with self._pin_lock:
            try:
                tentativi = self._carica_tentativi_pin()
            except (OSError, ValueError, UnicodeError):
                logging.exception("lettura blocco tentativi PIN")
                return None, lingua.t("pin.non_disponibile")
            # via le voci vecchie e non più bloccate: il file non cresce e chi sbaglia di rado riparte da zero
            tentativi = {k: v for k, v in tentativi.items() if isinstance(v, dict) and (
                _numero(v.get("bloccato_fino")) > ora or ora - _numero(v.get("ultimo")) < self.PIN_DIMENTICA_DOPO)}
            stato = tentativi.get(impronta_ip) or {}
            bloccato_fino = _numero(stato.get("bloccato_fino"))
            if bloccato_fino > ora:
                minuti = max(1, int((bloccato_fino - ora + 59) // 60))
                return None, lingua.t("pin.un_minuto" if minuti == 1 else "pin.minuti", n=minuti)
            giusto = str(impostazioni.carica().get("web_pin") or "")
            if not giusto or not secrets.compare_digest(str(pin or "").strip().encode("utf-8", "replace"), giusto.encode()):
                conteggio = max(0, int(_numero(stato.get("conteggio")))) + 1
                oltre = conteggio - self.PIN_ERRORI_LIBERI
                attesa = self.PIN_ATTESE[min(oltre, len(self.PIN_ATTESE)) - 1] if oltre > 0 else 0
                tentativi[impronta_ip] = {"conteggio": conteggio, "ultimo": ora,
                                           "bloccato_fino": ora + attesa if attesa else 0}
                try:
                    self._salva_tentativi_pin(tentativi)
                except OSError:
                    logging.exception("salvataggio blocco tentativi PIN")
                    return None, lingua.t("pin.non_disponibile")
                return None, lingua.t("pin.sbagliato")
            tentativi.pop(impronta_ip, None)
            try:
                self._salva_tentativi_pin(tentativi)
            except OSError:
                logging.exception("salvataggio stato PIN")
                return None, lingua.t("pin.non_disponibile")
        return self._nuova_sessione(nome, modo), None

    @staticmethod
    def _nuova_sessione(nome, modo="", giorni=30):
        from core import profili
        ora = time.time()
        identificativo = profili.id_attivo()
        tok = secrets.token_urlsafe(32)
        def aggiungi_sessione(sessioni):
            sessioni = {k: v for k, v in sessioni.items()
                        if isinstance(v, dict) and _numero(v.get("scadenza")) > ora}
            # Nel file resta solo l'impronta, senza il token di accesso.
            sessioni[hashlib.sha256(tok.encode()).hexdigest()] = {
                "nome": str(nome or "Telefono")[:300], "modo": modo, "profilo": identificativo,
                "creato": dt.datetime.now().strftime("%d/%m/%Y %H:%M"),
                "scadenza": ora + giorni * 24 * 3600, "giorni": giorni,
            }
            return sessioni

        impostazioni.aggiorna_sessioni_web(aggiungi_sessione)
        return tok

    def avvia_telefono(self):
        """Apre MyCinema anche agli altri dispositivi (rete di casa), con il PIN."""
        if getattr(self, "httpd_tel", None):
            return True
        try:
            self.httpd_tel = ThreadingHTTPServer(("0.0.0.0", self.PORTA_TELEFONO), self._gestore)
        except OSError:
            logging.warning("CineFresh sul telefono: porta %d occupata", self.PORTA_TELEFONO, exc_info=True)
            self.httpd_tel = None
            return False
        self.httpd_tel.daemon_threads = True
        self.httpd_tel.remoto = True
        try:   # il MAC per «Sveglia il PC» si legge subito in sottofondo, così è pronto alla prima richiesta del telefono
            self.pagine._mac_pc()
        except Exception:
            logging.debug("MAC per il risveglio", exc_info=True)
        threading.Thread(target=self.httpd_tel.serve_forever, daemon=True, name="ui-web-telefono").start()
        return True

    def ferma_telefono(self):
        # chiudere deve funzionare sempre, anche se la parte telefono non è mai partita
        if getattr(self, "httpd_tel", None):
            self.httpd_tel.spento = True
            try:
                self.httpd_tel.shutdown()
                self.httpd_tel.server_close()
            except Exception:
                pass
            self.httpd_tel = None

    @property
    def indirizzo(self):
        return f"http://127.0.0.1:{self.porta}/?t={self.chiave}"

    def avvisa_tv(self, codice):
        """Una TV vuole entrare: si decide sul PC, confrontando il codice."""
        from core import lingua
        ora = time.monotonic()
        if ora - getattr(self, "_avviso_tv", -60) < 20:   # chi insiste non riempie il PC di avvisi
            return
        self._avviso_tv = ora
        try:
            self.app.after(0, lambda: self.app.notifica(lingua.t("notifica.tv.titolo"), lingua.t("notifica.tv.testo").replace("{codice}", codice)))
        except Exception:
            logging.debug("avviso per la TV", exc_info=True)

    def _gestore_player(self):
        # La creazione è serializzata: due richieste simultanee non avviano due thread cleanup.
        with self._player_lock:
            if getattr(self, "_player_in_chiusura", False):
                from core.player import ErrorePlayer
                raise ErrorePlayer("Il player si sta chiudendo", 503)
            if self._player is None:
                from core.player import GestorePlayer
                self._player = GestorePlayer(al_punto=lambda *punto: self.dati.annota_punto(*punto))
            return self._player

    def avvia(self):
        if not hasattr(self, "_player_lock"):
            self._player_lock = threading.RLock()
        with self._player_lock:
            if not hasattr(self, "_player"):
                self._player = None
            self._player_in_chiusura = False
        server = self

        class Gestore(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def setup(self):
                super().setup()
                self.connection.settimeout(ATTESA_RICHIESTA)

            def parse_request(self):
                bene = super().parse_request()
                if bene and self.command != "POST":   # a film in pause does not read for minutes: the limit is only for asking
                    self.connection.settimeout(None)
                return bene

            def _manda(self, codice, corpo, tipo="application/json; charset=utf-8", cache=None):
                if isinstance(corpo, (dict, list)):
                    corpo = json.dumps(corpo, ensure_ascii=False, default=str).encode("utf-8")
                elif isinstance(corpo, str):
                    corpo = corpo.encode("utf-8")
                self.send_response(codice)
                self.send_header("Content-Type", tipo)
                self.send_header("Content-Length", str(len(corpo)))
                self.send_header("Cache-Control", cache or "no-store")
                if getattr(self, "_per_tv", False) or getattr(self, "_biglietto", ""):
                    # Senza credenziali del browser: chi legge la risposta ha già dimostrato di essere l'app.
                    self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                try:
                    self.wfile.write(corpo)
                except OSError:
                    pass

            def _riproduci(self, q, arg):
                """App native: il file com'è se il dispositivo lo legge, altrimenti preparato da MyCinema."""
                from core import peso, profili, riprese
                from core.player import leggi_dispositivo
                if set(q) - {"film", "serie", "st", "ep", "dispositivo", "larghezza", "posizione", "audio", "converti", "taglio", "sottotitolo", "voci", "lingua", "qualita", "rete", "t", "_remoto"} or arg("qualita") not in ("", *peso.QUALITA) or not re.fullmatch(r"(\d{1,3}(\.\d)?)?", arg("rete")) or arg("taglio") not in ("", "bande", "riempi") or not re.fullmatch(r"[a-z]{0,3}", arg("lingua")):
                    return self._manda(400, {"errore": "parametri non validi"})
                dispositivo = leggi_dispositivo(arg("dispositivo"))
                numeri = [arg(k) for k in ("st", "ep")]
                if dispositivo is None or bool(arg("film")) == bool(arg("serie")) or (
                        arg("serie") and not all(re.fullmatch(r"\d{1,6}", n) for n in numeri)):
                    return self._manda(400, {"errore": "parametri non validi"})
                corpo = {"film": arg("film")} if arg("film") else {"serie": arg("serie"), "st": int(numeri[0]), "ep": int(numeri[1])}
                contesto = profili.contesto_attivo()
                voci = server.dati.voci_chiare(corpo, arg("voci"), arg("audio"), arg("lingua"))
                banda = None if arg("taglio") else self._banda(corpo, arg)
                if arg("taglio") or arg("sottotitolo") or voci or banda:
                    return self._con_mycinema(corpo, dispositivo, arg, voci, banda, contesto)
                pronto = None if arg("converti") else server.dati.riproduci(corpo, dispositivo, arg("lingua"), self.client_address[0])
                if pronto:
                    pronto["esterni"] = self._esterni(corpo, arg("lingua"))
                    pronto["recupero_ambito"] = riprese.ambito_recupero(contesto)
                    return self._manda(200, dict(pronto, comandi=self._comandi(server.dati.percorso(corpo))))
                return self._con_mycinema(corpo, dispositivo, arg, contesto=contesto)

            @staticmethod
            def _comandi(percorso):
                """Le scelte del player, più lo scarto dei sottotitoli deciso per questo file."""
                from core import scarto_sottotitoli
                return dict(impostazioni.comandi_player(), sottotitoli_scarto=scarto_sottotitoli.di(percorso))

            def _banda(self, corpo, arg):
                """Quanto può pesare questo video per chi lo guarda; None: il file com'è."""
                from core import diretto, peso
                p = server.dati.percorso(corpo)
                info = diretto.tracce(p) if p and os.path.isfile(p) else None
                return peso.limite(p, self.client_address[0], float(info.get("durata") or 0) * 60, arg("qualita") or "auto", float(arg("rete") or 0)) if info else None

            def _esterni(self, corpo, lingua=""):
                from core import diretto, esterni
                p = server.dati.percorso(corpo)
                try:
                    return esterni.per_player(p, diretto.tracce(p) or {}, dict(corpo, **({"calma": 1} if self._gettone() or not self.remoto else {})), "" if self.remoto else self._suffisso(), lingua)
                except (OSError, ValueError, TypeError):
                    logging.exception("sottotitoli accanto al video")
                    return []

            def _con_mycinema(self, corpo, dispositivo, arg, voci=False, banda=None, contesto=None):
                """Il video preparato da MyCinema (core/conversione.py)."""
                from core import diretto, profili, riprese
                from core.player import ErrorePlayer
                if contesto is None:
                    contesto = profili.contesto_attivo()
                percorso = server.dati.percorso(corpo)
                info = diretto.tracce(percorso) if percorso and os.path.isfile(percorso) else None
                if info is None:
                    return self._manda(404, {"errore": "Video non disponibile"})
                audio = arg("audio") or (diretto.scegli_audio(info, arg("lingua")) or {}).get("indice") if arg("lingua") else arg("audio")
                try:
                    posizione = float(arg("posizione") or server.dati.punto_avvio(corpo) or 0)
                    pronto = server._gestore_player().info_propria(server.dati, corpo, percorso, info, dispositivo, audio, max(0, posizione),
                                                                   arg("larghezza"), arg("taglio"), self._suffisso(), arg("sottotitolo"), voci, banda, contesto_profilo=contesto)
                    pronto["banda"] = banda
                except ValueError:
                    return self._manda(400, {"errore": "parametri non validi"})
                except ErrorePlayer as exc:
                    return self._manda(exc.codice, {"errore": str(exc)})
                tipo = "film" if corpo.get("film") else "serie"
                if dispositivo is None:   # le app chiedono sigle e titoli di coda a parte
                    pronto["segmenti"] = server._segmenti(corpo)
                    pronto["sottotitoli"] = pronto["sottotitoli"] + self._esterni(corpo, arg("lingua"))
                else:
                    pronto["esterni"] = self._esterni(corpo, arg("lingua"))
                    pronto["recupero_ambito"] = riprese.ambito_recupero(contesto)
                return self._manda(200, dict(pronto, copertina=server.dati.copertina(tipo, corpo[tipo]), comandi=self._comandi(percorso)))

            def _bande(self, q, arg):
                """Le bande nere dentro il video: [ai lati, sopra e sotto], in punti."""
                from core import conversione, diretto, proporzioni
                if set(q) - {"film", "serie", "st", "ep", "t", "_remoto"}:
                    return self._manda(400, {"errore": "parametri non validi"})
                p = server.dati.percorso({k: arg(k) for k in ("film", "serie", "st", "ep")})
                info = diretto.tracce(p) if p and os.path.isfile(p) else None
                if info is None:
                    return self._manda(404, {"errore": "non trovato"})
                proporzioni.chiedi(p)
                tratti = proporzioni.noti(p) or []
                nere = [min(t[n] for t in tratti) for n in (1, 2)] if tratti else list(conversione.bande(p, info)[:2])
                return self._manda(200, {"bande": nere, "cambia": len(tratti) > 1, "larghezza": info["video"]["larghezza"], "altezza": info["video"]["altezza"]})

            def _scarica_stato(self, arg):
                """A che punto è il PC con un video per il telefono, e ciò che servirà per guardarlo senza rete.
                [largo]: quanto peserebbe adattato a quello schermo; [adatto]: si parla della copia già scelta."""
                from core import diretto, scarico_iphone
                corpo = {k: arg(k) for k in ("film", "serie", "st", "ep")}
                p = server.dati.percorso(corpo)
                info = diretto.tracce(p) if p and os.path.isfile(p) else None
                if info is None:
                    return self._manda(404, {"errore": "non trovato"})
                adatto = _larghezza(arg("adatto"))
                misura = scarico_iphone.adatta(p, info, adatto or _larghezza(arg("largo")))
                if adatto and not misura:
                    return self._manda(409, {"errore": "Questo video si scarica già com'è"})
                fatto = not adatto and (arg("apple") == "0" or scarico_iphone.va_bene(p, info))   # Android legge anche l'originale
                return self._manda(200, dict({"stato": "pronto", "frazione": 1, "errore": ""} if fatto else server.scarichi_iphone().stato(p, adatto),
                                             byte=misura["byte"] if adatto else os.path.getsize(p), adatto=misura, durata=float(info.get("durata") or 0) * 60, tracce=scarico_iphone.tracce(p, info, bool(adatto)), segmenti=server._segmenti(corpo)))

            def _app_pacchetto(self):
                """L'app Android nuova, per un telefono già collegato."""
                from core import aggiorna_app, aggiornamenti
                try:
                    p = aggiorna_app.pacchetto()
                    fh = open(p, "rb") if p else None
                except (OSError, ValueError, aggiornamenti.ControlloNonDisponibile):
                    logging.warning("app Android: pacchetto non disponibile", exc_info=True)
                    fh = None
                if fh is None:
                    return self._manda(503, {"errore": "Il pacchetto dell'app non è disponibile adesso. Riprova più tardi."})
                with fh:
                    self.send_response(200)
                    self.send_header("Content-Type", "application/vnd.android.package-archive")
                    self.send_header("Content-Length", str(os.fstat(fh.fileno()).st_size))
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.end_headers()
                    try:
                        while blocco := fh.read(64 * 1024):
                            self.wfile.write(blocco)
                    except OSError:
                        self.close_connection = True

            def _scarica(self, q, arg):
                """Il file originale per l'app del telefono, riprendibile. Solo titoli della libreria, scelti per ID."""
                if set(q) - {"film", "serie", "st", "ep", "t", "apple", "adatto", "_remoto"}:
                    return self._manda(400, {"errore": "parametri non validi"})
                preparato = None
                try:
                    p = server.dati.percorso({k: arg(k) for k in ("film", "serie", "st", "ep")})
                    largo = _larghezza(arg("adatto"))
                    if p and (largo or arg("apple") == "1"):
                        from core import diretto, scarico_iphone
                        info = diretto.tracce(p)
                        if info and (largo or not scarico_iphone.va_bene(p, info)):
                            def vivo():
                                server.ultimo_telefono = time.monotonic()   # mentre prepara il PC non va a riposo
                            p = preparato = server.scarichi_iphone().file(p, info, vivo, largo)
                    fh = open(p, "rb") if p else None
                except RuntimeError as exc:
                    return self._manda(503, {"errore": str(exc)})
                except (OSError, ValueError):
                    fh = None
                if fh is None:
                    return self._manda(404, {"errore": "non trovato"})
                with fh:
                    st = os.fstat(fh.fileno())
                    totale, firma = st.st_size, f'"{st.st_mtime_ns:x}-{st.st_size:x}"'
                    intervallo = intervallo_file(self.headers.get("Range"), totale)
                    # Il file è cambiato a metà scaricamento: si ricomincia, mai due versioni unite.
                    if (self.headers.get("If-Match") or firma) != firma:
                        return self._manda(412, {"errore": "file cambiato"})
                    if (self.headers.get("If-Range") or firma) != firma:
                        intervallo = None
                    if intervallo is False:
                        return self._manda(416, {"errore": "intervallo non valido"})
                    da, a = intervallo or (0, totale - 1)
                    self.send_response(206 if intervallo else 200)
                    self.send_header("Content-Type", "application/octet-stream")
                    self.send_header("Content-Length", str(max(0, a - da + 1)))
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("ETag", firma)
                    if intervallo:
                        self.send_header("Content-Range", f"bytes {da}-{a}/{totale}")
                    self.end_headers()
                    fh.seek(da)
                    from core import coordinatore, peso
                    da_cavo = self.client_address[0] == "127.0.0.1" and self.remoto
                    velocita = peso.Misura(self.client_address[0])
                    scarico = server.scarichi_iphone().usa(preparato) if preparato else None
                    pezzi = peso.in_anticipo(fh, a - da + 1, peso.disco(p) != "ssd")
                    chi, controllo = impostazioni.dispositivo.get(), time.monotonic()
                    try:
                        for blocco in pezzi:
                            if self.remoto and time.monotonic() - controllo >= OGNI_CONTROLLO:
                                controllo = time.monotonic()
                                if not server._ancora_collegato(self.server, chi):
                                    raise ConnectionAbortedError("dispositivo scollegato")
                            if da_cavo and (limite := coordinatore.limite_telefono(server.app)):
                                time.sleep(len(blocco) / limite)   # il cavo è più veloce del disco: chi guarda ha la precedenza
                            self.wfile.write(blocco)
                            server.ultimo_telefono = time.monotonic()   # uno scaricamento lungo tiene sveglio il PC
                            velocita.mandati(len(blocco))
                        if preparato:
                            server.scarichi_iphone().consegnato(preparato, a + 1 >= totale)
                    except OSError:
                        self.close_connection = True   # telefono uscito dalla rete: riprenderà da qui
                    finally:
                        pezzi.close()
                        if scarico:
                            scarico()
                        try:
                            velocita.fine()
                        except OSError:
                            logging.debug("velocità non salvata", exc_info=True)

            def _manda_video(self, risultato):
                risposta, corpo = risultato.get("response"), risultato.get("body")
                intestazioni = risultato.get("headers") or {}
                self.send_response(int(risultato.get("status") or 200))
                for nome in ("Content-Type", "Content-Length", "Content-Range", "Accept-Ranges"):
                    if intestazioni.get(nome) is not None: self.send_header(nome, str(intestazioni[nome]))
                if corpo is not None: self.send_header("Content-Length", str(len(corpo)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                if getattr(self, "_biglietto", ""): self.send_header("Access-Control-Allow-Origin", "*")   # i sottotitoli li legge l'app
                self.end_headers()
                try:
                    if corpo is not None: self.wfile.write(corpo)
                    elif risposta is not None:
                        from core import peso
                        pronto = intestazioni.get("Content-Length") is not None
                        inizio, byte = time.monotonic(), 0
                        while True:
                            prima = time.monotonic() if pronto else 0
                            blocco = risposta.read(64 * 1024)
                            if pronto:
                                peso.segnala_lettura(time.monotonic() - prima)
                            if not blocco: break
                            self.wfile.write(blocco)
                            byte += len(blocco)
                        if pronto:   # era già tutto pronto: il tempo è solo della rete
                            peso.pezzo(self.client_address[0], byte, time.monotonic() - inizio)
                except OSError: pass
                finally:
                    if risposta is not None:
                        if hasattr(risposta, "velocita"):   # senza misura l'iPhone riceveva sempre l'originale, anche su una rete che non lo regge
                            from core import peso
                            peso.pezzo(self.client_address[0], *risposta.velocita())
                        risposta.close()

            def _gettone(self):
                """La sessione dell'app della TV, solo sul server per gli altri dispositivi."""
                from core.tv import gettone
                tok = gettone((getattr(self, "headers", None) or {}).get("Authorization")) if self.remoto else ""
                return tok if tok and server._gettone_ok(tok) else ""

            def _suffisso(self):
                """Cosa aggiungere agli indirizzi dei video perché il lettore possa aprirli."""
                if not self.remoto:
                    return "&t=" + urllib.parse.quote(server.chiave, safe="")
                tok = self._gettone()
                biglietto = server.biglietto_tv(tok) if tok else getattr(self, "_biglietto", "")
                return "&b=" + biglietto if biglietto else ""

            def _biglietto_ok(self, percorso, q):
                """Un biglietto valido apre soltanto video e locandine, in sola lettura."""
                from core.tv import CON_BIGLIETTO
                b = (q.pop("b", None) or [""])[0]
                if not (b and self.remoto and percorso in CON_BIGLIETTO and (chi := server.tv.di_chi(b, server._impronte_valide()))):
                    return False
                impostazioni.dispositivo.set(chi)
                self._biglietto = b
                return True

            def _origine_video_ok(self):
                # Gettone e biglietto non li aggiunge il browser da solo: una pagina estranea non può sfruttarli.
                if getattr(self, "_biglietto", "") or self._gettone():
                    return True
                intestazioni = getattr(self, "headers", None) or {}
                origine = intestazioni.get("Origin") or intestazioni.get("Referer") or ""
                try:
                    p = urllib.parse.urlsplit(origine); host = intestazioni.get("Host") or ""
                    return bool(p.scheme in ("http", "https") and p.netloc and
                                p.netloc.lower() == host.lower() and not p.username and not p.password)
                except Exception: return False

            @property
            def remoto(self):
                # Il PIN dipende dal server che ha ricevuto la richiesta, non dall'IP del peer.
                return bool(getattr(getattr(self, "server", None), "remoto", False))

            def _ip_pin(self):
                """Gli errori di PIN si contano per indirizzo: quello del collegamento, mai uno dichiarato da chi chiede."""
                return str(getattr(self, "client_address", ("sconosciuto",))[0])

            def _origine_ok(self):
                """Blocca POST cross-origin: Origin deve coincidere con Host."""
                if self._gettone():
                    return True
                try:
                    origine = urllib.parse.urlsplit((getattr(self, "headers", None) or {}).get("Origin") or "")
                    host = (getattr(self, "headers", None) or {}).get("Host") or ""
                    return bool(origine.scheme in ("http", "https") and origine.netloc and
                                origine.netloc.lower() == host.lower() and not origine.username and not origine.password)
                except Exception:
                    return False

            def _ok(self, q):
                """Accesso alle API: dal telefono solo con la sessione del PIN (la chiave locale non basta),
                in locale solo con la chiave. Qualsiasi errore durante il controllo vale come «no»."""
                impostazioni.dispositivo.set("")   # lo stesso filo può servire richieste diverse
                try:
                    if self.remoto:
                        testate = getattr(self, "headers", None) or {}
                        return bool(self._gettone()) or server._sessione_ok(testate.get("Cookie"), testate.get("User-Agent"))
                    return secrets.compare_digest((q.get("t") or [""])[0], server.chiave)
                except Exception:
                    logging.exception("controllo accesso ui web")
                    return False

            def do_OPTIONS(self):
                """Il motore della TV chiede il permesso prima di mandare l'intestazione della sessione."""
                if not self.remoto or not self.path.startswith("/api/"):
                    return self._manda(404, {"errore": "non trovato"})
                self.send_response(204)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Methods", "GET, POST")
                self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
                self.send_header("Access-Control-Max-Age", "600")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return None

            def _collega_tv(self, corpo=None, segreto=""):
                """Prima del collegamento la TV può solo farsi riconoscere e chiedere un codice."""
                self._per_tv = True
                if corpo is None:
                    return self._manda(200, server.tv.esito(segreto) if segreto else {"mycinema": True})
                richiesta = server.tv.chiedi(corpo.get("nome"), self._ip_pin())
                if richiesta is None:
                    return self._manda(429, {"errore": "Troppe richieste: riprova fra qualche minuto."})
                server.avvisa_tv(richiesta[0])
                return self._manda(200, {"codice": richiesta[0], "segreto": richiesta[1]})

            def do_GET(self):
                u = urllib.parse.urlparse(self.path)
                q = urllib.parse.parse_qs(u.query)
                self._per_tv = self.remoto and bool((getattr(self, "headers", None) or {}).get("Authorization"))
                try:
                    if self.remoto and u.path == "/api/tv":
                        return self._collega_tv(segreto=(q.get("segreto") or [""])[0])
                    if self.remoto and u.path == "/api/cavo":   # prima dell'accesso: l'app controlla che sul cavo ci sia davvero il PC
                        from core import cavo
                        p = cavo.prova(server._impronte_valide(), (q.get("n") or [""])[0], (q.get("chi") or [""])[0]) if self.client_address[0] == "127.0.0.1" else ""
                        return self._manda(200, {"prova": p}) if p else self._manda(404, {"errore": "non trovato"})
                    if self._biglietto_ok(u.path, q):
                        return self._api_get(u.path, q)
                    # Cataloghi pubblici e di sola lettura: servono anche alla PWA sul telefono.
                    if u.path in ("/traduzioni/it.json", "/traduzioni/en.json", "/traduzioni/attiva.json"):
                        codice = lingua.lingua_attiva() if u.path.endswith("attiva.json") else u.path.rsplit("/", 1)[-1][:-5]
                        traduzioni = dict(lingua._carica(codice))
                        traduzioni["__lingua__"] = codice
                        return self._manda(200, traduzioni)
                    if u.path.startswith("/api/") or u.path == "/img":
                        if not self._ok(q):
                            return self._manda(403, {"errore": "chiave"})
                        return self._api_get(u.path, q)
                    if self.remoto and u.path in ("", "/", "/index.html") and not self._ok(q):
                        return self._statico("/accedi.html")
                    return self._statico(u.path)
                except ConnectionError:   # il dispositivo ha chiuso l'app o cambiato pagina: non è un guasto
                    logging.debug("chiusa da chi chiedeva: %s", u.path)
                    return None
                except Exception as exc:
                    logging.exception("ui web GET %s", u.path)
                    return self._manda(500, {"errore": "Operazione non riuscita" if self.remoto else str(exc)})

            def _corpo_accettato(self):
                """La lunghezza dichiarata si controlla prima di leggere: una richiesta enorme non deve riempire la memoria."""
                try:
                    n = int((getattr(self, "headers", None) or {}).get("Content-Length") or 0)
                except ValueError:
                    return False
                return 0 <= n <= (CORPO_MASSIMO if self.path.split("?")[0] != "/api/accedi" else 2000)

            def do_POST(self):
                if not self._corpo_accettato():
                    self.close_connection = True
                    return self._manda(413, {"errore": "richiesta troppo grande"})
                u = urllib.parse.urlparse(self.path)
                q = urllib.parse.parse_qs(u.query)
                self._per_tv = self.remoto and bool((getattr(self, "headers", None) or {}).get("Authorization"))
                if self.remoto and u.path == "/api/tv":
                    try:
                        corpo = json.loads(self.rfile.read(min(2000, int(self.headers.get("Content-Length") or 0))).decode("utf-8") or "{}")
                    except (ValueError, UnicodeDecodeError):
                        corpo = {}
                    return self._collega_tv(corpo if isinstance(corpo, dict) else {})
                if self.remoto and not self._origine_ok():
                    return self._manda(403, {"errore": "origine"})
                if self.remoto and u.path == "/api/accedi":
                    try:
                        n = int(self.headers.get("Content-Length") or 0)
                        corpo = json.loads(self.rfile.read(n).decode("utf-8") or "{}") if n else {}
                    except Exception:
                        corpo = {}
                    ip = self._ip_pin()
                    tok, errore = server.accedi(corpo.get("pin"), self.headers.get("User-Agent", "")[:300], ip,
                                                modo="schermata" if corpo.get("modo") == "schermata" else "")
                    if not tok:
                        return self._manda(200, {"ok": False, "errore": errore})
                    corpo = json.dumps({"ok": True}).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(corpo)))
                    self.send_header("Set-Cookie", f"mc={tok}; Max-Age=2592000; Path=/; HttpOnly; SameSite=Lax")
                    self.end_headers()
                    self.wfile.write(corpo)
                    return None
                if not self._ok(q):
                    return self._manda(403, {"errore": "chiave"})
                if u.path.startswith("/api/video/"):
                    if u.path not in ("/api/video/ping", "/api/video/chiudi"):
                        return self._manda(404, {"errore": "non trovato"})
                    from core.player import ErrorePlayer
                    parametri = {"sid", "t", "pos", "pausa", "seq"}
                    if u.path == "/api/video/chiudi":
                        parametri.update({"conferma", "attendi"})
                    if set(q) - parametri:
                        return self._manda(400, {"errore": "parametri non validi"})
                    try:
                        n = int(self.headers.get("Content-Length") or 0)
                        if n:
                            self.rfile.read(n)
                        player = server._gestore_player()
                        sid = (q.get("sid") or [""])[0]
                        pos = (q.get("pos") or [""])[0]
                        sequenza = (q.get("seq") or [""])[0]
                        if u.path == "/api/video/ping":
                            return self._manda(200, {"ok": player.ping(sid, pos, (q.get("pausa") or [""])[0] == "1", sequenza=sequenza)})
                        chiusa = player.chiudi(sid, pos, sequenza=sequenza)
                        # Il punto è già nel registro quando si risponde: chi chiede conferma la ha subito.
                        return self._manda(200, {"ok": chiusa, "aggiornata": chiusa, "terminata": True})
                    except ErrorePlayer as exc:
                        return self._manda(exc.codice, {"errore": str(exc)})
                try:
                    n = int(self.headers.get("Content-Length") or 0)
                    corpo = json.loads(self.rfile.read(n).decode("utf-8") or "{}") if n else {}
                    if u.path == "/api/comandi":   # resta aperta a lungo: non passa dalle azioni, che la chiusura aspetta
                        if isinstance(corpo, dict) and self._gettone():
                            server.vista_tv(corpo, self.client_address[0])
                        return self._manda(200, server.comandi(corpo if isinstance(corpo, dict) else {}, self.remoto))
                    if self.remoto:
                        corpo["_remoto"] = True
                        # Un film fermo in pausa sulla TV non è uso: chi si addormenta non deve trovare il PC acceso al mattino.
                        if not (u.path == "/api/posizioni" and corpo.get("aperto") is True and corpo.get("in_corso") is False):
                            server.ultimo_telefono = time.monotonic()
                    if u.path == "/api/scatto":   # la velocità si misura per indirizzo, e quello lo sappiamo noi
                        corpo = dict(corpo, chi=self.client_address[0])
                    return self._manda(200, server.azione(u.path, corpo))
                except NonAncora as exc:
                    return self._manda(503, {"errore": str(exc)})
                except RichiestaSbagliata:
                    return self._manda(400, {"errore": "Richiesta non valida"})
                except ConnectionError:
                    logging.debug("chiusa da chi chiedeva: %s", u.path)
                    return None
                except Exception as exc:
                    logging.exception("ui web POST %s", u.path)
                    return self._manda(500, {"errore": "Operazione non riuscita" if self.remoto else str(exc)})

            def _statico(self, percorso):
                base = os.path.realpath(cartella_web())
                rel = "index.html" if percorso in ("", "/") else percorso.lstrip("/")
                p = os.path.realpath(os.path.join(base, rel))
                if not p.startswith(base + os.sep) or not os.path.isfile(p):
                    return self._manda(404, "non trovato", "text/plain")
                with open(p, "rb") as fh:
                    corpo = fh.read()
                tipo = mimetypes.guess_type(p)[0] or "application/octet-stream"
                if p.lower().endswith(".js"):
                    tipo = "application/javascript"
                if tipo.startswith("text/") or tipo.endswith("javascript"):
                    tipo += "; charset=utf-8"
                return self._manda(200, corpo, tipo)

            def _api_get(self, percorso, q):
                from core import media
                if self.remoto:
                    q["_remoto"] = ["1"]
                    if percorso not in DA_SOLE:   # le app lo chiedono da sole anche di notte: non è uso
                        server.ultimo_telefono = time.monotonic()   # qualcuno usa MyCinema dal telefono: il PC non va a riposo
                arg = (lambda k: (q.get(k) or [""])[0])
                if percorso == "/api/video/flusso.m3u8":   # qualche lettore riconosce la lista solo dal nome
                    percorso = "/api/video/flusso"
                if percorso.startswith("/api/video/"):
                    if self.remoto and not self._origine_video_ok():
                        return self._manda(403, {"errore": "origine"})
                    from core.player import ErrorePlayer, leggi_dispositivo
                    parametri = {
                        "/api/video/info": {"id", "tipo", "st", "ep", "bitrate", "audio", "posizione", "larghezza", "dispositivo", "sottotitolo", "qualita", "rete", "t", "_remoto"},
                        "/api/video/flusso": {"sid", "t", "_remoto"},
                        "/api/video/risorsa": {"sid", "r", "t", "_remoto"},
                    }
                    ammessi = parametri.get(percorso)
                    if ammessi is None:
                        return self._manda(404, {"errore": "non trovato"})
                    if set(q) - ammessi:
                        return self._manda(400, {"errore": "parametri non validi"})
                    try:
                        player = server._gestore_player()
                        if percorso == "/api/video/info":
                            from core import peso
                            corpo = {"film": arg("id")} if arg("tipo") == "film" else {
                                "serie": arg("id"), **{k: int(arg(k)) for k in ("st", "ep") if arg(k).isdigit()}}
                            if not arg("id") or arg("tipo") != "film" and len(corpo) != 3:
                                return self._manda(400, {"errore": "parametri non validi"})
                            if arg("qualita") not in ("", *peso.QUALITA) or not re.fullmatch(r"(\d{1,3}(\.\d)?)?", arg("rete")):
                                return self._manda(400, {"errore": "parametri non validi"})
                            return self._con_mycinema(corpo, leggi_dispositivo(arg("dispositivo")), arg, False, self._banda(corpo, arg))
                        if percorso == "/api/video/flusso":
                            return self._manda_video(
                                player.apri(arg("sid"))
                            )
                        if percorso == "/api/video/risorsa":
                            return self._manda_video(
                                player.apri(arg("sid"), arg("r"))
                            )
                    except ErrorePlayer as exc:
                        return self._manda(exc.codice, {"errore": str(exc)})
                    return self._manda(404, {"errore": "non trovato"})
                if percorso == "/api/bande":
                    return self._bande(q, arg)
                if percorso == "/api/riproduci":
                    return self._riproduci(q, arg)
                if percorso == "/api/biglietto":
                    tok = self._gettone()
                    return self._manda(200, {"b": server.biglietto_tv(tok)}) if tok else self._manda(403, {"errore": "solo per l'app"})
                if percorso == "/api/riprese":
                    return self._manda(200, {"adesso": time.time(), "riprese": server.dati.riprese()})
                if percorso == "/api/sottotitolo":
                    from core import cartelli, esterni
                    p = server.dati.percorso({k: arg(k) for k in ("film", "serie", "st", "ep") if arg(k)})
                    x = next((x for x in esterni.elenco(p) if str(x["n"]) == arg("n")), None) if p else None
                    if x is None:
                        return self._manda(404, {"errore": "non trovato"})
                    return self._manda(200, esterni.vtt(x["percorso"], arg("calma") == "1", cartelli.noti(p, f"e{x['n']}")), "text/vtt; charset=utf-8")
                if percorso == "/api/anteprima":
                    from core import anteprime
                    p = server.dati.percorso({k: arg(k) for k in ("film", "serie", "st", "ep") if arg(k)})
                    if not arg("n"):
                        return self._manda(200, (p and impostazioni.carica().get("anteprime_barra", True) and anteprime.di(p)) or {})
                    foglio = anteprime.foglio(p, int(arg("n"))) if p and re.fullmatch(r"\d{1,3}", arg("n")) else None
                    if not foglio:
                        return self._manda(404, b"", "image/jpeg", "no-store")
                    with open(foglio, "rb") as fh:
                        return self._manda(200, fh.read(), "image/jpeg", "max-age=86400")
                if percorso == "/api/scarica":
                    return self._scarica(q, arg)
                if percorso == "/api/app":
                    from core import aggiorna_app
                    return self._manda(200, {"nuova": aggiorna_app.nuova(arg("versione"))})
                if percorso == "/api/app_pacchetto":
                    return self._app_pacchetto()
                if percorso == "/api/scarica_stato":
                    return self._scarica_stato(arg)
                if percorso == "/img":
                    if not media.immagine_permessa(arg("u")):
                        return self._manda(404, b"", "image/jpeg", "no-store")
                    p = media.locandina(arg("u"))
                    if not p:   # un secondo tentativo: TMDB a volte non risponde se arrivano molte richieste insieme
                        time.sleep(0.4)
                        p = media.locandina(arg("u"))
                    if not p:
                        return self._manda(404, b"", "image/jpeg", "no-store")
                    with open(p, "rb") as fh:
                        return self._manda(200, fh.read(), "image/jpeg", "max-age=604800")
                if percorso == "/api/avvisi":
                    from core import notifiche_recenti
                    from core.ui_web_pagine import ripulisci_remoto
                    return self._manda(200, ripulisci_remoto(notifiche_recenti.dopo(arg("dopo"))))   # niente percorsi del PC
                if percorso == "/api/visione":
                    archivio = getattr(server.app, "archivio_media", None)
                    from core import riprese
                    return self._manda(200, {"revisione": f'{getattr(archivio, "revisione_visione", 0)}-{riprese.revisione()}'})
                if percorso == "/api/home":
                    dati_home = server.dati.home()
                    if arg("avviso_file") == "1":
                        from core import notifiche_recenti
                        dati_home = dict(dati_home, avviso_file=notifiche_recenti.ultimo_file_mancante())
                    return self._manda(200, dati_home)
                if percorso == "/api/serie":
                    return self._manda(200, server.dati.serie(arg("id")))
                if percorso == "/api/film":
                    return self._manda(200, server.dati.film(arg("id"), solo_base=True) if arg("base") == "1" else server.dati.film(arg("id")))
                if percorso == "/api/film_dopo":
                    return self._manda(200, server.dati.film_dopo(arg("id")))
                if percorso == "/api/extra":
                    return self._manda(200, server.dati.extra(arg("tipo"), arg("id")))
                if percorso == "/api/collegati":
                    return self._manda(200, server.dati.collegati(arg("tipo"), arg("id")))
                if percorso == "/api/stato":
                    return self._manda(200, server.dati.stato())
                if percorso == "/api/pagina":
                    return self._manda(200, server.pagine.pagina(arg("nome"), q))
                if percorso == "/api/dispositivi":
                    return self._manda(200, server.dispositivi(arg("io"), chiuse=True))
                return self._manda(404, {"errore": "non trovato"})

        self._gestore = Gestore
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Gestore)
        self.httpd.daemon_threads = True
        self.porta = self.httpd.server_address[1]
        self._thread_server = threading.Thread(target=self.httpd.serve_forever, daemon=True, name="ui-web")
        self._thread_server.start()
        if impostazioni.carica().get("web_telefono") and not self.avvia_telefono():
            threading.Thread(target=self._riprova_telefono, args=(self.httpd,), daemon=True, name="ui-web-porta").start()
        return self

    def _riprova_telefono(self, httpd, pausa=3):
        """The port was taken at the start: the devices must not stay out until the next one."""
        for _ in range(TENTATIVI_PORTA):
            time.sleep(pausa)
            if self.httpd is not httpd or getattr(self, "httpd_tel", None) or not impostazioni.carica().get("web_telefono"):
                return False
            if self.avvia_telefono():
                logging.info("CineFresh sul telefono: porta di nuovo libera")
                return True
        return False

    def chiudi(self):
        """Arresta il server locale e libera la porta usata dalla nuova grafica."""
        if not hasattr(self, "_player_lock"):
            self._player_lock = threading.RLock()
        with self._player_lock:
            self._player_in_chiusura = True
            player = getattr(self, "_player", None)
            self._player = None
        if player:
            player.chiudi_tutte()
        if self._scarichi_iphone:
            self._scarichi_iphone.chiudi()
        try:
            from core import visioni
            visioni.salva()   # l'ultimo minuto guardato
        except Exception:
            logging.exception("storico delle visioni non salvato")
        self.ferma_telefono()
        httpd, self.httpd = self.httpd, None
        if httpd is None:
            return True
        try:
            httpd.shutdown()
            httpd.server_close()
            if self._thread_server is not None and self._thread_server is not threading.current_thread():
                self._thread_server.join(timeout=2)
                if self._thread_server.is_alive():
                    logging.error("Il server della nuova grafica non si è arrestato entro 2 secondi.")
                    return False
            self._thread_server = None
            self.porta = None
            self.chiave = secrets.token_urlsafe(18)
            return True
        except Exception:
            logging.exception("chiusura server nuova grafica")
            return False

    # ------------------------------------------------------------------ azioni (cambiano qualcosa)
    def azione(self, percorso, corpo):
        from core import ciclo_vita
        if percorso != "/api/fai":
            _controlla_titolo(corpo)
        stop = getattr(self.app, "_chiusura", None)
        if stop is None:
            return self._azione(percorso, corpo)
        with ciclo_vita.lavoro_corrente(self.app, stop) as ammesso:
            if not ammesso:
                return {"ok": False, "errore": "CineFresh si sta chiudendo."}
            return self._azione(percorso, corpo)

    def _segmenti(self, corpo):
        """Sigla e titoli di coda: quelli già trovati da MyCinema, altrimenti i capitoli del file."""
        from core import segmenti
        p = self.dati.percorso(corpo)
        return (segmenti.noti(p) or segmenti.di(p)) if p else []

    # ------------------------------------------------------------------ altri dispositivi
    def dispositivi(self, escluso="", chiuse=False):
        """Dove si può guardare: le app MyCinema aperte e, se [chiuse], le TV che il PC sa accendere."""
        from core import accendi_tv, dispositivi
        spente = accendi_tv.chiuse() if chiuse else []
        return {"dispositivi": [{"sessione": "mc:" + d["id"], "nome": d["nome"], "app": dispositivi.nome_app(d["app"]), "sta_guardando": self.titolo_video(d["video"])}
                                for d in dispositivi.elenco() if d["id"] != escluso] + spente}

    def titolo_video(self, video):
        voce = self.dati._voce_ripresa(video) if video else None
        if voce is None:
            return "Video" if video else None
        return f"{voce['serie']} S{voce['stagione']:02d}E{voce['episodio']:02d}" if voce["tipo"] == "episodio" else voce["titolo"]

    def nome_video(self, video):
        """Il titolo come lo scrivono i player: «Serie · S01E02»."""
        voce = self.dati._voce_ripresa(video)
        return "" if voce is None else f"{voce['serie']} · S{voce['stagione']:02d}E{voce['episodio']:02d}" if voce["tipo"] == "episodio" else voce["titolo"]

    def in_visione(self):
        """Che cosa si guarda adesso e dove."""
        from core import dispositivi
        return [{"sessione": "mc:" + d["id"], "nome": d["nome"], "titolo": self.titolo_video(d["video"]), "item": "", "posizione": int(d["video"]["pos"] * 1e7), "video": d["video"],
                 **dict(zip(("prima", "dopo"), self.dati.vicini(d["video"])))}
                for d in dispositivi.elenco() if d["video"]]

    def comanda(self, corpo):
        """Dal riquadro del PC o dal telecomando sul telefono: pausa, un altro punto, l'episodio prima o dopo, i tasti della TV."""
        from core import dispositivi
        ident, comando = str(corpo.get("sessione") or "").removeprefix("mc:"), corpo.get("comando")
        d = next((x for x in dispositivi.elenco() if x["id"] == ident), None)
        su_tv = d is not None and d["app"] == TV
        if d is None or not d["video"] and not (su_tv and comando in ("tasto", "testo")):
            return {"ok": False, "errore": lingua.t("server.non_guarda_piu")}
        video = d["video"]
        try:
            if comando in ("pausa", "riprendi", "ferma"):
                dispositivi.ordina(ident, {"ordine": comando})
            elif comando == "vai" and type(corpo.get("pos")) in (int, float) and 0 <= corpo["pos"] <= max(0, video["durata"] - 1):
                dispositivi.ordina(ident, {"ordine": "vai", "pos": round(corpo["pos"], 1)})
            elif comando == "salta" and type(corpo.get("di")) in (int, float) and abs(corpo["di"]) <= 600:
                # Only the player knows its exact point: "di" is the jump asked for, "pos" is the estimate for apps up to beta 37.
                dispositivi.ordina(ident, {"ordine": "vai", "di": corpo["di"], "pos": round(min(max(0, video["pos"] + corpo["di"]), max(0, video["durata"] - 1)), 1)})
            elif comando in ("prima", "dopo") and (altro := self.dati.vicini(video)[comando == "dopo"]):
                dispositivi.guarda(ident, altro, 0, self.nome_video(altro))
            elif comando == "volume" and d["app"] == "MyCinema" and corpo.get("di") in (-1, 1):
                dispositivi.ordina(ident, {"ordine": "volume", "di": corpo["di"]})
            elif comando == "tasto" and su_tv and corpo.get("tasto") in TASTI_TV:
                dispositivi.ordina(ident, {"ordine": "tasto", "tasto": corpo["tasto"]})
            elif comando == "testo" and su_tv and isinstance(corpo.get("testo"), str) and corpo["testo"].strip():
                dispositivi.ordina(ident, {"ordine": "testo", "testo": corpo["testo"].strip()[:120]})
            else:
                return {"ok": False, "errore": lingua.t("server.azione_sconosciuta")}
        except RuntimeError as exc:
            return {"ok": False, "errore": str(exc)}
        self.dati._ricordo.pop("stato", None)
        return {"ok": True}

    def telecomando(self, escluso=""):
        """Per il telefono che fa da telecomando: chi è acceso, che cosa mostra e che cosa gli si può chiedere."""
        from core import dispositivi, spegnimento
        voci = []
        for d in dispositivi.elenco():
            if d["id"] == escluso:
                continue
            v = d["video"]
            voce = {"sessione": "mc:" + d["id"], "nome": d["nome"], "app": dispositivi.nome_app(d["app"]), "tasti": d["app"] == TV, "volume": bool(v) and d["app"] == "MyCinema"}
            if v:
                prima, dopo = self.dati.vicini(v)
                voce["video"] = {"titolo": self.titolo_video(v), "pos": round(v["pos"], 1), "durata": v["durata"], "pausa": v["pausa"], "prima": bool(prima), "dopo": bool(dopo),
                                 "poster": self.dati.copertina(*(("film", v["film"]) if v.get("film") else ("serie", v["serie"])))}
            voci.append(voce)
        return {"voci": voci, "salto_s": impostazioni.comandi_player()["salto"], "arresto": spegnimento.in_corso()}

    def vista_tv(self, corpo, ip):
        """La versione dell'app sulla TV: se è rimasta indietro lo si dice una volta sul PC."""
        from core import accendi_tv, aggiorna_tv, lingua
        try:
            if corpo.get("chiuso") is not True:
                accendi_tv.annota(corpo.get("dispositivo"), corpo.get("app"), corpo.get("nome"), ip)
            if corpo.get("chiuso") is not True and aggiorna_tv.ricorda(corpo.get("dispositivo"), corpo.get("app"), corpo.get("versione"), ip, corpo.get("nome")):
                self.app.notifica("CineFresh", lingua.t("tv_app.avviso"))
        except Exception:   # noqa: BLE001 - un avviso mancato non deve togliere gli ordini alla TV
            logging.debug("versione della TV non annotata", exc_info=True)

    def comandi(self, corpo, remoto):
        """La richiesta che ogni app tiene aperta per ricevere ordini. Non conta come uso: il PC può andare a riposo."""
        from core import dispositivi
        ident = corpo.get("dispositivo")
        if corpo.get("chiuso") is True:
            dispositivi.saluta(ident)
            return {"ok": True, "ordini": []}
        try:
            from core import altri_telefoni
            if remoto and isinstance(ident, str) and dispositivi._ID.fullmatch(ident):
                altri_telefoni.ricorda(ident, corpo.get("nome"), corpo.get("app"))
        except (OSError, ValueError, RuntimeError):
            logging.debug("telefono non annotato", exc_info=True)
        try:
            return {"ok": True, "ordini": dispositivi.ascolta(ident, corpo.get("nome"), corpo.get("app"), corpo.get("video"), corpo.get("attesa", dispositivi.ATTESA),
                                                              getattr(self.app, "_chiusura", None), corpo.get("sveglio") is True)}
        except ValueError as exc:
            return {"ok": False, "errore": str(exc), "ordini": []}

    def _azione(self, percorso, corpo):
        from core import visti
        app, d = self.app, self.dati
        if percorso == "/api/visto":
            from core import riprese
            if corpo.get("film"):
                copie = d.copie_film(corpo["film"])
                visto = bool(corpo.get("visto"))
                # Il segno è del film. Togliendolo, va tolto da ogni nome con cui era stato salvato.
                for titolo, anno, _ in copie[:1] if visto else copie:
                    visti.segna_film(titolo, visto, anno)
                if copie:
                    riprese.dimentica([d._voce_ripresa({"film": corpo["film"]})], visto)
                    app.after(0, lambda: d.arc().dopo_segna())
                return {"ok": bool(copie)}
            s = d._trova_serie(corpo.get("serie"))
            if not s:
                return {"ok": False}
            eps = corpo.get("episodi") or [corpo.get("ep")]
            visti.segna_episodi(s["nome"], int(corpo["st"]), (int(ep) for ep in eps), bool(corpo.get("visto")))
            riprese.dimentica([v for ep in eps if (v := d._voce_ripresa({"serie": corpo["serie"], "st": int(corpo["st"]), "ep": int(ep)}))], bool(corpo.get("visto")))
            if not corpo.get("visto"):
                numeri = [int(ep) for ep in eps]
                d._azzera_dopo(corpo, int(corpo["st"]), max(numeri))
            app.after(0, lambda: d.arc().dopo_segna())
            return {"ok": True}
        if percorso == "/api/scarica_prepara":   # Android non aspetta a lungo una risposta: chiede, poi torna a prendere il file
            from core import diretto, scarico_iphone
            p, largo = d.percorso(corpo), _larghezza(corpo.get("adatto"))
            info = diretto.tracce(p) if p and largo and os.path.isfile(p) else None
            if not info:
                return {"ok": False, "errore": "non trovato"}
            try:
                self.scarichi_iphone().avvia(p, info, largo, primo=corpo.get("primo") is True)
            except scarico_iphone.ErroreScarico as exc:
                return {"ok": False, "errore": str(exc)}
            return {"ok": True}
        if percorso == "/api/scarica_annulla":
            p = d.percorso(corpo)
            return {"ok": bool(p and self.scarichi_iphone().annulla(p, _larghezza(corpo.get("adatto")) if "adatto" in corpo else None))}
        if percorso == "/api/continua":
            from core import riprese
            voce = d._voce_ripresa(corpo)
            annulla = corpo.get("annulla")
            if not voce or (annulla is not None and type(annulla) is not str):
                return {"ok": False}
            if not voce.get("percorso") and not riprese.di(voce):
                return {"ok": False}
            return riprese.nascondi_home(voce, annulla)
        if percorso == "/api/arrivato":
            return d.arrivato_qui(corpo)
        if percorso == "/api/posizioni":
            risposta = d.posizioni(corpo)
            if risposta.get("riprova") and not corpo.get("conferma_singola"):
                raise NonAncora("Titoli non ancora in libreria")
            return risposta
        if percorso == "/api/scatto":
            from core import peso
            p, pos = d.percorso(corpo), _numero(corpo.get("pos"))
            if not p:
                return {"ok": False}
            peso.scatto(p, corpo.get("dispositivo") or "", pos)
            from core import diretto
            attuale = _numero(corpo.get("banda")) if corpo.get("banda") else 0
            meno = peso.riduci(p, corpo.get("chi") or "", float((diretto.tracce(p) or {}).get("durata") or 0) * 60, max(0, attuale))
            v = peso.velocita(corpo.get("chi") or "", 20)
            logging.info("scatto: scorta finita a %d s%s; rete %s; PC: %s", pos, f", meglio {meno} Mbit/s" if meno else "", f"{v:.0f} Mbit/s" if v else "non misurata",
                         self._gestore_player().scorte() or "file diretto")
            return {"ok": True, "riduci": meno}
        if percorso == "/api/segmenti":
            return {"segmenti": self._segmenti(corpo)}
        if percorso == "/api/guarda":
            p = d.percorso(corpo)
            if not p:
                return {"ok": False, "errore": lingua.t("server.episodio_non_in_libreria")}
            from core import accendi_tv, dispositivi
            dove = str(corpo.get("sessione") or "")
            try:
                if dove.startswith("tv:") or accendi_tv.addormentata(dove[3:]):
                    accendi_tv.guarda(dove[3:], corpo, self.nome_video(corpo), getattr(self.app, "_chiusura", None), lambda testo: self.app.notifica("CineFresh", testo))
                else:
                    dispositivi.guarda(dove.removeprefix("mc:"), corpo, nome=self.nome_video(corpo))
            except (RuntimeError, ValueError) as exc:
                return {"ok": False, "errore": str(exc)}
            return {"ok": True}
        if percorso == "/api/comanda":
            return self.comanda(corpo)
        if percorso == "/api/fai":
            return self.pagine.fai(corpo)
        if corpo.get("_remoto") and percorso in ("/api/apri", "/api/ricarica"):
            return {"ok": False, "errore": lingua.t("server.solo_pc")}
        if percorso == "/api/apri":
            import webbrowser
            url = str(corpo.get("url") or "")
            if url.startswith(("https://", "http://")):
                webbrowser.open(url)
            return {"ok": True}
        if percorso == "/api/ricarica":
            app.after(0, lambda: d.arc().carica(forza=bool(corpo.get("forza"))))
            return {"ok": True}
        return {"ok": False, "errore": lingua.t("server.azione_sconosciuta")}

    # ------------------------------------------------------------------ la finestra
    def apri_finestra(self, pagina=""):
        """Apre la finestra della nuova grafica (o la porta davanti se è già aperta), su una pagina se indicata."""
        if self.finestra and self.finestra.poll() is None:
            if pagina:
                from core import dispositivi
                dispositivi.apri_pagina(pagina)
            porta_davanti(TITOLO_FINESTRA, self.finestra.pid)
            return True
        indirizzo = self.indirizzo + ("#/" + pagina if pagina else "")
        if getattr(sys, "frozen", False):
            cmd = [sys.executable, "--finestra", indirizzo]
        else:
            cmd = [sys.executable, os.path.abspath(sys.argv[0]), "--finestra", indirizzo]
        try:
            self.finestra = subprocess.Popen(cmd)
            return True
        except Exception:
            logging.exception("finestra nuova grafica")
            return False


def scegli_finestra(finestre, titolo, pid, mio):
    """La finestra da portare davanti tra (maniglia, processo, visibile, titolo): mai una nascosta né una di questo
    processo, che ha solo quella di servizio."""
    buone = [f for f in finestre if f[2] and f[3] == titolo and f[1] != mio]
    return next((f[0] for f in buone if f[1] == pid), buone[0][0] if buone else None)


def porta_davanti(titolo, pid=None):
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.WinDLL("user32")
        for nome in ("IsWindowVisible", "IsIconic", "SetForegroundWindow"):
            getattr(u, nome).argtypes = [wintypes.HWND]
        u.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        u.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        trovate = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def ogni(h, _):
            p = wintypes.DWORD()
            u.GetWindowThreadProcessId(h, ctypes.byref(p))
            if p.value != os.getpid() and u.IsWindowVisible(h):
                testo = ctypes.create_unicode_buffer(256)
                u.GetWindowTextW(h, testo, 256)
                trovate.append((h, p.value, True, testo.value))
            return True
        u.EnumWindows.argtypes = [type(ogni), wintypes.LPARAM]
        u.EnumWindows(ogni, 0)
        h = scegli_finestra(trovate, titolo, pid, os.getpid())
        if h:
            if u.IsIconic(h):   # solo se è ridotta a icona: altrimenti SW_RESTORE toglierebbe l'ingrandimento
                u.ShowWindow(h, 9)
            u.SetForegroundWindow(h)
        return bool(h)
    except Exception:
        logging.debug("finestra davanti", exc_info=True)
        return False


def finestra(indirizzo):
    """Processo della finestra: pywebview con il motore di Edge e la barra del titolo integrata.
    Se pywebview non c'è, il browser predefinito."""
    try:
        import webview
    except Exception:
        import webbrowser
        webbrowser.open(indirizzo)
        return
    from core import cornice_web
    api = cornice_web.ApiFinestra()
    try:
        # 640 = metà di un monitor Full HD al 150%: con un minimo più largo la finestra affiancata
        # sborda dal monitor e porta fuori vista i comandi di destra del player.
        w = webview.create_window(TITOLO_FINESTRA, indirizzo, width=1440, height=900, min_size=(640, 640),
                                  background_color="#07070b", text_select=False, js_api=api)

        def integra():
            try:
                w.events.shown.wait(30)
                h = cornice_web.hwnd_finestra(w, TITOLO_FINESTRA)
                if h:
                    api._cornice = cornice_web.Cornice(h)
                try:   # i comandi di trascinamento vanno eseguiti nel thread della finestra (WinForms)
                    from System import Action
                    api._ui = lambda fn: w.native.BeginInvoke(Action(fn))
                except Exception:
                    api._ui = None
            except Exception:
                logging.exception("barra integrata")
        webview.start(integra, private_mode=False,
                      storage_path=os.path.join(os.environ.get("LOCALAPPDATA", ""), "MyCinema", "finestra"))
        return w
    except Exception:
        logging.exception("finestra pywebview: apro il browser")
        import webbrowser
        webbrowser.open(indirizzo)
