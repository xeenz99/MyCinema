"""I dati e le azioni di tutte le pagine oltre a Home e schede (Uscite, Consigliati, Da recuperare,
Statistiche, Raccolta, Controllo file, Centro controllo, Cosa sta facendo, Impostazioni).

La logica è nei moduli core: qui la si prepara per la pagina web. I lavori lunghi girano in sottofondo e la pagina ne legge
l'avanzamento («lavori»).
"""
import datetime as dt
from collections import OrderedDict, deque
import hashlib
import hmac
import itertools
import json
import logging
import os
import re
import secrets
import urllib.parse
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import catalogo, impostazioni
from core import generi as _generi

MESI = "gen feb mar apr mag giu lug ago set ott nov dic".split()


# --------------------------------------------------------------------------- utilità
def _intervalli(numeri):
    """[1, 2, 3, 5] → «1-3, 5»."""
    gruppi = []
    for n in sorted(numeri):
        if gruppi and n == gruppi[-1][1] + 1:
            gruppi[-1][1] = n
        else:
            gruppi.append([n, n])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in gruppi)


def _img(url):
    from core.ui_web import _img as img
    return img(url)


def data_it(d):
    if not d:
        return "data da definire"
    return f"{d.day} {MESI[d.month - 1]} {d.year}"


def fra_giorni(d):
    if not d:
        return ""
    n = (d - dt.date.today()).days
    return "oggi" if n == 0 else "domani" if n == 1 else f"tra {n} giorni" if n > 1 else \
        "ieri" if n == -1 else f"{-n} giorni fa"


def _serie_ammissibile_uscite(d, tmdb):
    """Esclude talk/news/reality/soap e programmi quotidiani con oltre 100 episodi nella stagione."""
    generi = {g.get("id") for g in d.get("genres") or [] if isinstance(g, dict)}
    if (tmdb.GENERI_NON_RUOLI | {10766}) & generi:
        return False
    prossimo = d.get("next_episode_to_air") or {}
    try:
        numero_episodio = int(prossimo.get("episode_number") or 0)
    except (TypeError, ValueError):
        numero_episodio = 0
    return numero_episodio <= 100



def gb(byte):
    byte = byte or 0
    return f"{byte / 1024 ** 3:.1f} GB" if byte >= 1024 ** 3 else f"{byte / 1024 ** 2:.0f} MB"


def cartella_media():
    from core import sincronizza
    return impostazioni.carica().get("cartella_media") or sincronizza.carica_impostazioni().get("cartella_pc", "")


def coordinatore_basso():
    from core import coordinatore
    try:
        return coordinatore.basso_regime()
    except Exception:
        return False


def principale(app, fn, attesa=30):
    """Esegue fn nel thread principale del programma e ne restituisce il risultato."""
    if threading.current_thread() is threading.main_thread():
        return fn()
    fatto, box = threading.Event(), {}

    def esegui():
        try:
            box["r"] = fn()
        except Exception as exc:   # noqa: BLE001 - lo rilancio nel thread che aspetta
            box["e"] = exc
        finally:
            fatto.set()
    app.after(0, esegui)
    if not fatto.wait(attesa):
        raise TimeoutError("il programma è occupato, riprova")
    if "e" in box:
        raise box["e"]
    return box.get("r")


def scegli_cartella(app, titolo):
    """Finestra di Windows per scegliere una cartella, davanti a tutto. Restituisce il percorso o ''."""
    def chiedi():
        import tkinter as tk
        from tkinter import filedialog
        t = tk.Toplevel(app)
        t.overrideredirect(True)
        t.geometry("1x1+300+200")
        t.attributes("-topmost", True)
        t.lift()
        try:
            c = filedialog.askdirectory(parent=t, title=titolo)
        finally:
            t.destroy()
        return (c or "").replace("/", os.sep)
    return principale(app, chiedi, attesa=1800)


def _prove_insieme(compiti, tempo=25):
    """Esegue le verifiche {nome: (funzione, valore se non risponde)} tutte insieme, aspettando al massimo
    `tempo` secondi in tutto. Una verifica che si blocca o fallisce dà il suo valore di ripiego."""
    risultati = {}

    def esegui(nome, fn, ripiego):
        try:
            risultati[nome] = fn()
        except Exception:
            logging.exception("controllo %s", nome)
            risultati[nome] = ripiego

    fili = [threading.Thread(target=esegui, args=(n, f, d), daemon=True, name=f"controllo-{n}")
            for n, (f, d) in compiti.items()]
    for t in fili:
        t.start()
    limite = time.time() + tempo
    for t in fili:
        t.join(max(0.0, limite - time.time()))
    out = {}
    for n, (_, ripiego) in compiti.items():
        if n in risultati:
            out[n] = risultati[n]
        else:
            logging.warning("controllo %s: nessuna risposta in %s secondi, lo salto", n, tempo)
            out[n] = ripiego
    return out



def _riepilogo_rete(st, dispositivi=None):
    """Riepilogo della rete locale e delle app MyCinema collegate."""
    from core.lingua import t as _t
    st = st or {}
    scheda = st.get("scheda") or {}
    dispositivi = dispositivi or []
    ip = st.get("ip")
    return {
        "profilo": {"Private": _t("streaming.diag.private"), "Public": _t("streaming.diag.public"),
                    "DomainAuthenticated": _t("streaming.diag.domain")}.get(st.get("profilo"), _t("streaming.diag.not_detected")),
        "ip": ip if ip and ip != "127.0.0.1" else _t("streaming.diag.ip_not_detected"),
        "scheda": scheda.get("descrizione") or scheda.get("nome") or _t("streaming.diag.not_detected"),
        "velocita": scheda.get("velocita") or "",
        "dispositivi_attivi": [
            {"nome": d.get("nome") or _t("streaming.diag.device"), "app": d.get("app") or "",
             "guarda": bool(d.get("sta_guardando"))}
            for d in dispositivi
        ],
        "conteggio": len(dispositivi),
    }


# --------------------------------------------------------------------------- lavori in sottofondo

def _descrivi_dispositivo(ua, modo=""):
    """Vedi core.ui_web.descrivi_dispositivo (import lento: ui_web importa questo modulo)."""
    try:
        from core.ui_web import descrivi_dispositivo
        return descrivi_dispositivo(ua, modo)
    except Exception:
        logging.exception("nome dispositivo")
        return "Dispositivo"
def _traduci_messaggi_ui(risposta):
    """Traduce messaggi applicativi noti senza modificare titoli o dati della libreria."""
    from core.lingua import t as _t
    traduzioni = {"pagina sconosciuta":"server.page_unknown","Questa si fa dal PC.":"server.action_pc_only","La pagina è vecchia (CineFresh sul PC è stato riavviato): aggiornala e riprova.":"server.page_outdated","azione sconosciuta":"server.action_unknown","Ci sto già lavorando":"server.already_working","impostazione sconosciuta":"server.setting_unknown","Non c'è più":"server.no_longer_available","Non sta più guardando":"server.no_longer_playing","La Raccolta sta già lavorando":"server.collection_busy","La lista è cambiata: riprova":"server.list_changed","Manca ffmpeg: reinstalla CineFresh.":"server.ffmpeg_required","Sul telefono non ci sono video da segnare: risultano già tutti visti.":"server.no_phone_videos","Sto già copiando":"server.copy_busy","La nuova grafica non è attiva.":"server.new_ui_inactive","CineFresh sul telefono è acceso.":"server.phone_running","Nuovo PIN creato (i telefoni già collegati restano collegati).":"server.new_pin_created","Non c'è niente da spostare.":"server.nothing_to_move","Fatto: riprendi da ":"server.resume_from_prefix",", i ":"server.resume_from_middle"," episodi andati avanti non sono più visti.":"server.resume_from_suffix","Torno dov'eri":"server.sleep_job_title","Cancello i file già visti":"server.cleanup_title","Titolo non valido":"server.invalid_title","Titolo non trovato su TMDB":"server.title_not_found_tmdb","Genere non valido":"server.invalid_genre","La libreria non è ancora pronta.":"server.library_not_ready","Serve la chiave TMDB (Impostazioni)":"server.tmdb_key_required","Data non valida":"server.invalid_date","File non trovato":"server.file_not_found","titolo sconosciuto":"server.unknown_title","Scrivi un numero di minuti tra 1 e 720 (12 ore).":"server.minutes_between","Non ci sono sottotitoli italiani esterni (.it.srt) nella libreria.":"server.no_external_italian_subtitles","Rete di casa: privata":"server.home_network_private","Fatto":"server.done"}
    campi = {"errore", "messaggio", "testo", "dettaglio", "suggerimento", "titolo_lavoro"}
    def traduci(testo):
        if not isinstance(testo, str):
            return testo
        chiave = traduzioni.get(testo)
        return _t(chiave, testo) if chiave else testo
    def visita(valore):
        if isinstance(valore, str):
            return traduci(valore)
        if isinstance(valore, dict):
            for chiave, contenuto in list(valore.items()):
                if chiave in campi and isinstance(contenuto, str):
                    valore[chiave] = traduci(contenuto)
                elif isinstance(contenuto, (dict, list)):
                    visita(contenuto)
        elif isinstance(valore, list):
            for elemento in valore:
                visita(elemento)
    visita(risposta)
    return risposta

def _data_leggibile(quando):
    """«2026-12-31 23:28» come lo si direbbe: «31 dic, 23:28»."""
    from core import lingua
    try:
        d = dt.datetime.fromisoformat(str(quando))
    except ValueError:
        return str(quando or "")
    return f"{d.day} {lingua.t('data.mesi').split()[d.month - 1]}, {d:%H:%M}"


class Lavori:
    """Registro centralizzato dei lavori avviati dalla nuova interfaccia."""

    def __init__(self, app=None):
        self.app = app
        self._v = {}
        self._storico = deque(maxlen=30)
        self._blocco = threading.RLock()

    _numeri = itertools.count(1)

    def in_corso(self, chiave):
        with self._blocco:
            v = self._v.get(chiave)
            return bool(v and v["fine"] is None)

    def avvia(self, chiave, titolo, fn, poi=None, silenzioso=False):
        stop = getattr(self.app, "_chiusura", None)
        with self._blocco:
            if stop is not None and stop.is_set():
                return False
            v = self._v.get(chiave)
            if v and v["fine"] is None:
                return False
            voce = {"id": f"op-{next(self._numeri)}", "chiave": chiave, "titolo": titolo, "testo": titolo + "…", "inizio": time.time(),
                    "fine": None, "esito": None, "risultato": None, "frazione": None,
                    "silenzioso": silenzioso}
            self._v[chiave] = voce

        def log(testo, frazione=None):
            with self._blocco:
                voce["testo"] = str(testo)
                voce["frazione"] = frazione

        def lavora():
            from core import attivita
            esito = "ok"
            try:
                with attivita.dentro(voce["id"]):
                    r = fn(log)
                with self._blocco:
                    voce["risultato"] = r
                    voce["esito"] = esito
                    if isinstance(r, str):
                        voce["testo"] = r
                    elif isinstance(r, dict) and r.get("testo"):
                        voce["testo"] = r["testo"]
                    else:
                        voce["testo"] = "Fatto"
                if poi:
                    poi(r)
            except Exception as exc:
                esito = "errore"
                logging.exception("lavoro %s", chiave)
                with self._blocco:
                    voce["esito"] = esito
                    voce["ripetuto"] = attivita.gia_segnalato(exc)
                    voce["testo"] = f"Non riuscito: {exc}"
            finally:
                with self._blocco:
                    voce["fine"] = time.time()
                    self._storico.appendleft({
                        "id": voce["id"], "ripetuto": voce.get("ripetuto", False), "chiave": chiave, "titolo": titolo, "testo": voce["testo"],
                        "inizio": voce["inizio"], "fine": voce["fine"], "esito": esito,
                        "silenzioso": silenzioso,
                    })
        try:
            if stop is not None:
                from core import ciclo_vita
                if ciclo_vita.avvia_thread(self.app, stop, lavora, nome=f"web-{chiave}") is not None:
                    return True
            else:
                threading.Thread(target=lavora, daemon=True, name=f"web-{chiave}").start()
                return True
        except Exception:
            logging.exception("avvio lavoro web %s", chiave)
        with self._blocco:
            if self._v.get(chiave) is voce:
                if v is None:
                    self._v.pop(chiave, None)
                else:
                    self._v[chiave] = v
        return False

    def pausa(self, secondi):
        """Il PC ha dormito: quel tempo non va contato nella durata dei lavori rimasti aperti."""
        with self._blocco:
            for v in self._v.values():
                if v["fine"] is None:
                    v["inizio"] = min(time.time(), v["inizio"] + max(0, secondi))

    def risultato(self, chiave):
        with self._blocco:
            v = self._v.get(chiave)
            return v["risultato"] if v and v["esito"] == "ok" else None

    def elenco(self):
        ora = time.time()
        with self._blocco:
            return [{k: v[k] for k in ("id", "chiave", "titolo", "testo", "esito", "frazione")} | {
                "attivo": v["fine"] is None, "da": int(ora - v["inizio"]),
                "silenzioso": v.get("silenzioso", False)}
                for v in self._v.values() if v["fine"] is None or ora - v["fine"] < 8]

    def storico(self, limite=15):
        """Lavori finiti da mostrare: senza quelli partiti da soli aprendo una pagina e andati bene (erano
        tanti «Fatto» senza nome); al posto di «Fatto» il nome del lavoro."""
        with self._blocco:
            out = []
            for v in self._storico:
                if v.get("silenzioso") and v.get("esito") == "ok":
                    continue
                v = dict(v)
                if v.get("testo") in ("Fatto", "", None):
                    v["testo"] = v.get("titolo") or "Fatto"
                out.append(v)
                if len(out) >= max(0, limite):
                    break
            return out


# --------------------------------------------------------------------------- le pagine
def minuti_riposo(v):
    """«45 min» / «45» / 45 -> 45 (tra 1 e 720), altrimenti None."""
    try:
        n = int(str(v).strip().split()[0])
    except (ValueError, IndexError):
        return None
    return n if 1 <= n <= 720 else None



def _riposo_separato(imp):
    """Fino alla beta 37 la notte poteva dire «come di giorno» e il giorno «Mai»: le stesse scelte, ognuna per conto suo."""
    fuori, mai = {}, str(imp.get("riposo_min", "30 min")) == "Mai"
    acceso = bool(imp.get("sospendi_da_solo", True)) and not mai
    if mai:
        fuori.update(riposo_min="30 min", sospendi_da_solo=False)
    if imp.get("notte") == "Come di giorno":
        fuori.update({"notte": "Sospendi", "notte_min": str(imp.get("riposo_min", "30 min"))} if acceso else {"notte": "Resta acceso"})
    return fuori


# Chiavi che non devono mai arrivare al telefono, in qualsiasi pagina o risposta (anche annidate).
SEGRETI_REMOTI = frozenset({"tmdb_chiave", "os_chiave", "os_password", "pin", "web_pin", "web_sessioni",
                            "ntfy_nome", "ntfy_argomento", "password", "token", "api_key"})
# Un percorso del PC dentro un testo (non dentro un URL: «https://» non è un disco). Prima quelli fra
# apici, che possono contenere spazi (gli errori di Python li scrivono così), poi quelli senza apici.
_PERCORSO_APICI = re.compile(r"(['\"])(?:[A-Za-z]:[\\/]|\\\\)[^'\"\n]*\1")
_PERCORSO = re.compile(r"(?<![A-Za-z0-9])(?:[A-Za-z]:[\\/]|\\\\)[^\s'\"<>|]*")
_SOLO_PERCORSO = re.compile(r"(?:[A-Za-z]:[\\/]|\\\\[^\\/\s]+[\\/])[^\n]*")
_CHIAVE_URL = re.compile(r"(?i)((?:api_key|apikey|token|key)=)[^&\s'\"]+")

# Un campo che è tutto un percorso (per esempio la «sorgente» di una voce della Raccolta) serve al telefono
# per rimandarlo nelle azioni: invece di toglierlo lo sostituisco con un segnaposto «…\nome #codice»
# che non rivela cartelle e che solo questo processo sa ritradurre (i codici cambiano a ogni avvio).
_SEGRETO_SEGNAPOSTI = secrets.token_bytes(16)
_SEGNAPOSTI = OrderedDict()
_SEGNAPOSTI_LOCK = threading.Lock()
_SEGNAPOSTI_MAX = 20000


def _segnaposto(percorso):
    codice = hmac.new(_SEGRETO_SEGNAPOSTI, percorso.encode("utf-8", "surrogatepass"), hashlib.sha256).hexdigest()[:10]
    nome = re.split(r"[\\/]", percorso.rstrip("\\/"))[-1]
    s = f"…\\{nome} #{codice}"
    with _SEGNAPOSTI_LOCK:
        _SEGNAPOSTI[s] = percorso
        _SEGNAPOSTI.move_to_end(s)
        while len(_SEGNAPOSTI) > _SEGNAPOSTI_MAX:
            _SEGNAPOSTI.popitem(last=False)
    return s


def _errore_remoto(testo):
    """Da un testo per il telefono toglie percorsi del PC e chiavi nelle URL."""
    testo = _PERCORSO_APICI.sub(lambda m: m.group(1) + "…" + m.group(1), str(testo))
    return _CHIAVE_URL.sub(r"\1…", _PERCORSO.sub("…", testo))


def ripulisci_remoto(v):
    """Copia della risposta senza segreti e percorsi locali, in tutti i campi e a ogni livello."""
    if isinstance(v, dict):
        return {k: ripulisci_remoto(x) for k, x in v.items() if k not in SEGRETI_REMOTI}
    if isinstance(v, (list, tuple)):
        return [ripulisci_remoto(x) for x in v]
    if isinstance(v, str):
        if re.fullmatch(r"[A-Za-z]:[\\/]?", v):   # «C:\» da solo (il nome di un disco) non rivela niente
            return v
        if _SOLO_PERCORSO.fullmatch(v):
            return _segnaposto(v)
        return _errore_remoto(v)
    return v


_FORMATO_SEGNAPOSTO = re.compile(r"…\\[^\\/\r\n]+ #[0-9a-fA-F]{10}(?![0-9a-fA-F])")


def _segnaposto_non_valido(v):
    """True se un campo contiene un segnaposto riconoscibile ma non più emesso da questo processo."""
    if isinstance(v, dict):
        return any(_segnaposto_non_valido(x) for x in v.values())
    if isinstance(v, (list, tuple)):
        return any(_segnaposto_non_valido(x) for x in v)
    if isinstance(v, str):
        trovato = _FORMATO_SEGNAPOSTO.search(v)
        if trovato:
            segnaposto = trovato.group(0)
            with _SEGNAPOSTI_LOCK:
                # Un segnaposto incorporato in altro testo non è traducibile: bloccalo comunque.
                return v != segnaposto or segnaposto not in _SEGNAPOSTI
    return False


def dal_remoto(v):
    """Il contrario per quello che arriva dal telefono: i segnaposto tornano percorsi veri.
    Solo quelli che questo processo ha dato: il telefono non può inventarsi un percorso."""
    if isinstance(v, dict):
        return {k: dal_remoto(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [dal_remoto(x) for x in v]
    if isinstance(v, str) and v.startswith("…"):
        with _SEGNAPOSTI_LOCK:
            return _SEGNAPOSTI.get(v, v)
    return v


def _revisione_storico_raccolta(operazione, contesto):
    """Opaque exact snapshot, bound to this process and active profile revision."""
    dati = json.dumps([contesto, operazione], sort_keys=True, ensure_ascii=False,
                      separators=(",", ":")).encode("utf-8", "surrogatepass")
    return hmac.new(_SEGRETO_SEGNAPOSTI, dati, hashlib.sha256).hexdigest()


class Pagine:
    def __init__(self, app, dati):
        self.app = app
        self.dati = dati
        self.lavori = Lavori(app)
        self._rimozioni = OrderedDict()
        self.doppioni = None   # ultimo elenco dei film in più copie, chiesto dalla pagina Raccolta
        self.controllo = None          # risultati di «Controllo file»
        self.disco = None              # chi usa il disco
        self.analisi_spazio = None     # ultima analisi dello spazio multimediale
        self.streaming_stato = None    # ultimo controllo di «TV e streaming»
        self.anteprima = None          # anteprima dei nomi dei file
        self.agg_info = None           # aggiornamento trovato (controllo automatico o a mano)

    # ================================================================== GET
    def pagina(self, nome, q):
        fn = getattr(self, "p_" + nome, None)
        if not fn:
            return _traduci_messaggi_ui({"errore": "pagina sconosciuta"})
        if q.get("_remoto"):
            return ripulisci_remoto(_traduci_messaggi_ui(fn(dal_remoto(q))))
        return _traduci_messaggi_ui(fn(q))

    def p_avvisi(self, q):
        """Segnalibri del sonno, cosa si sta guardando adesso, file già visti da cancellare."""
        from core import sonno
        out = {"sonno": [], "in_onda": [], "pulizia": None, "esito_riavvio": impostazioni.carica().get("esito_riavvio")}
        for seg in sonno.segnalibri():
            if time.time() - seg["quando"] > 18 * 3600:
                continue
            m, sec = divmod(int(seg.get("posizione") or 0), 60)
            h, m = divmod(m, 60)
            out["sonno"].append({"quando": seg["quando"], "dispositivo": seg.get("dispositivo"),
                                 "titolo": seg.get("titolo"), "punto": f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}",
                                 "avanti": [t for t in seg.get("titoli_avanti", []) if t != seg.get("titolo")],
                                 "ripristinato": bool(seg.get("ripristinato"))})
        ui = getattr(self.app, "ui", None)
        if ui is not None:
            try:
                out["in_onda"] = [{"titolo": x["titolo"], "dove": x["nome"], "sessione": x["sessione"],
                                   "minuto": int((x.get("posizione") or 0) / 10_000_000 // 60)}
                                  for x in ui.in_visione()]
            except Exception:
                pass
        # i file già visti non stanno più nella Home: si scelgono da Impostazioni › Spazio sul disco
        return out

    def _pulizia(self):
        from core import pulizia_visti
        try:
            c = pulizia_visti.candidati(cartella_media())
        except Exception:
            logging.exception("pulizia")
            return None
        if not c:
            return None
        sicuri = [x for x in c if x["sicuro"]]
        return {"n": len(sicuri) or len(c), "peso": gb(sum(x["dimensione"] for x in (sicuri or c))),
                "sicuri": bool(sicuri),
                "voci": [{"percorso": x["percorso"], "gruppo": x["serie"], "titolo": x["titolo"],
                          "peso": gb(x["dimensione"]), "byte": x["dimensione"], "sicuro": x["sicuro"],
                          "fonte": x["fonte"]} for x in c],
                "cestino": impostazioni.carica().get("pulizia_cestino", True)}

    # ------------------------------------------------------------------ persone
    def p_cast(self, q):
        from core import tmdb
        tipo, tid = (q.get("tipo") or [""])[0], (q.get("id") or [""])[0]
        if not tmdb.attivo() or not tid:
            return {"cast": []}
        try:
            c = self.dati._cache(f"cast:{tipo}:{tid}", 86400, lambda: tmdb.cast("tv" if tipo == "tv" else "movie", tid))
        except Exception:
            c = []
        return {"cast": [dict(a, foto=_img(a.get("foto"))) for a in c]}

    def _miei(self):
        """Funzione (tipo, id_tmdb, titolo) -> link alla scheda nella libreria, o None se non ce l'hai."""
        from core import media
        a = self.dati.arc()
        mie_serie, info_film = {}, {}
        for s in a.analisi or []:
            i = s.get("info") or {}
            sid = self.dati._id_serie(s)
            for k in {catalogo.chiave(s["nome"]), catalogo.chiave(i.get("nome") or "")} - {""}:
                mie_serie[k] = sid
            if i.get("fonte") == "tmdb" and i.get("id"):
                mie_serie[f"id:{i['id']}"] = sid
        for t, an, _, copie in self.dati.film_uniti():
            fid = self.dati._id_film(t, an)
            for nome, _, perc in copie:
                fi = getattr(media.analizza_libreria, "film_info", {}).get(perc) or {}
                # Riconosciuto: conta il film, non il titolo. Dune del 1984 non è quello del 2021.
                info_film[f"id:{fi['id']}" if fi.get("id") else catalogo.chiave(nome)] = fid

        def link(tipo, id_tmdb, titolo):
            if tipo == "film":
                mio = info_film.get(f"id:{id_tmdb}") or info_film.get(catalogo.chiave(titolo or ""))
                return f"#/film/{urllib.parse.quote(str(mio), safe='')}" if mio else None
            mio = mie_serie.get(f"id:{id_tmdb}") or mie_serie.get(catalogo.chiave(titolo or ""))
            return f"#/serie/{urllib.parse.quote(str(mio), safe='')}" if mio else None
        return link

    def p_titolo(self, q):
        """Scheda di un titolo da TMDB, anche se non ce l'hai: id «film-123» o «serie-123»."""
        from core import da_vedere, tmdb, visti
        from core.lingua import t as _t
        rif = (q.get("id") or [""])[0]
        tipo, _, tid = rif.partition("-")
        if tipo not in ("film", "serie") or not tid.isdigit():
            return {"errore": "Titolo non valido"}
        if not tmdb.attivo():
            return {"errore": "Per aprire i titoli che non hai serve la chiave TMDB (Impostazioni)."}
        tid = int(tid)

        def scarica():
            r = tmdb.chiama(f"/{'movie' if tipo == 'film' else 'tv'}/{tid}") or {}
            if not r.get("id"):
                return None
            img = lambda k, base=tmdb.IMG: base + r[k] if r.get(k) else None   # noqa: E731
            d = {"tmdb": tid, "voto": round(r.get("vote_average") or 0, 1) or None,
                 "generi": _generi.lista_attiva([g["name"] for g in r.get("genres") or []], 4), "trama": r.get("overview") or "",
                 "immagine": img("poster_path"), "sfondo": img("backdrop_path", tmdb.SFONDO_GRANDE),
                 "url": f"https://www.themoviedb.org/{'movie' if tipo == 'film' else 'tv'}/{tid}?language=it-IT"}
            if tipo == "film":
                saga = r.get("belongs_to_collection") or None
                d.update(tipo="film", titolo=r.get("title") or r.get("original_title") or "",
                         originale=r.get("original_title") or "", anno=(r.get("release_date") or "")[:4],
                         durata=r.get("runtime"), saga={"id": saga["id"], "nome": saga.get("name", "")} if saga else None)
            else:
                reti = r.get("networks") or []
                pubblicati = tmdb.episodi_pubblicati_per_stagione(r)
                d.update(tipo="anime" if tmdb._anime(r) else "serie", titolo=r.get("name") or r.get("original_name") or "",
                         originale=r.get("original_name") or "", anno=(r.get("first_air_date") or "")[:4],
                         rete=reti[0]["name"] if reti else "", stato=tmdb.STATI.get(r.get("status"), r.get("status") or ""),
                         date_uscita=[(r.get(k) or {}).get("air_date") or "" for k in ("next_episode_to_air", "last_episode_to_air")],
                         episodi_totali=sum(pubblicati.values()) if pubblicati is not None else 0,
                         stagioni=[{"n": x["season_number"], "nome": x.get("name") or f"Stagione {x['season_number']}",
                                    "episodi": pubblicati.get(x["season_number"], 0) if pubblicati is not None else 0,
                                    "annunciati": max(0, (x.get("episode_count") or 0) - pubblicati.get(x["season_number"], 0)) if pubblicati is not None else None,
                                    "anno": (x.get("air_date") or "")[:4],
                                    "data": (x.get("air_date") or "")[:10]}
                                   for x in r.get("seasons") or [] if x.get("season_number")])
            return d

        try:
            d = self.dati._cache(f"titolo:{rif}", 6 * 3600, scarica)
        except Exception:
            return {"errore": _t("server.tmdb_unavailable", "TMDB is not responding. Try again later.")}
        if not d:
            return {"errore": "Titolo non trovato su TMDB"}
        d = dict(d)
        mio = self._miei()
        dv = visti.carica()
        voce = {"tipo": "film" if tipo == "film" else "serie", "nome": d["titolo"], "anno": d["anno"],
                "immagine": d["immagine"], "trama": d["trama"], "url": d["url"], "tmdb_id": tid}
        d["link"] = mio(voce["tipo"], tid, d["titolo"])
        d["voce"] = voce
        d["id_lista"] = da_vedere.chiave_voce(voce)
        d["in_lista"] = False if d["link"] else da_vedere.contiene(voce)
        d["poster"], d["sfondo"] = _img(d.pop("immagine")), _img(d["sfondo"])
        if tipo == "film":
            d["visto"] = visti.film_visto(dv, d["titolo"], d["anno"]) or visti.film_visto(dv, d["originale"], d["anno"])
            if d.get("saga"):
                try:
                    parti = self.dati._cache(f"saga:{d['saga']['id']}", 86400, lambda: tmdb.saga(d["saga"]["id"]))
                except Exception:
                    parti = []
                d["saga"] = dict(d["saga"], parti=[
                    {"titolo": x["titolo"], "anno": x["anno"], "poster": _img(x.get("immagine")), "questo": x["id"] == tid,
                     "link": mio("film", x["id"], x["titolo"]) or f"#/titolo/film-{x['id']}",
                     "hai": bool(mio("film", x["id"], x["titolo"])), "visto": visti.film_visto(dv, x["titolo"], x["anno"])}
                    for x in parti])
        else:
            ep = self._episodi_visti_online(dv, d)
            per_st = {}
            for k in ep:
                st = k.split("x")[0]
                per_st[st] = per_st.get(st, 0) + 1
            d["stagioni"] = [dict(x, visti=per_st.get(str(x["n"]), 0)) for x in d["stagioni"]]
            for x in d["stagioni"]:
                x["episodi"] = max(x["episodi"], x["visti"])
            d["visti"] = sum(x["visti"] for x in d["stagioni"])
            from core import media
            d["produzione"] = media.codice_produzione(d["stato"], *map(media._data, d.pop("date_uscita")))
            d["episodi_totali"] = max(d["episodi_totali"], d["visti"])
        return d

    @staticmethod
    def _episodi_visti_online(dv, d):
        ep = {}
        for nome in (d["titolo"], d["originale"]):
            ep = (dv["serie"].get(catalogo.chiave(nome)) or {}).get("episodi") or ep
        return ep

    def p_titolo_stagione(self, q):
        """Episodi di una stagione di un titolo online: solo consultazione, nessuna scrittura."""
        from core import media, tmdb, visti
        from core.lingua import t as _t
        from core.ui_web import _fmt_data
        rif, n = (q.get("id") or [""])[0], (q.get("st") or [""])[0]
        if not rif.startswith("serie-") or not (n.isascii() and n.isdigit()):
            return {"errore": "Titolo non valido"}
        d = self.p_titolo({"id": [rif]})
        if d.get("errore"):
            return d
        n = int(n)
        if not any(x["n"] == n for x in d["stagioni"]):
            return {"errore": "Stagione non trovata"}
        try:
            voci = self.dati._cache(f"titolo:{rif}:st:{n}:{tmdb.lingua_tmdb()}", 3600,
                                    lambda: tmdb.episodi_stagione(d["tmdb"], n))
        except Exception:
            return {"errore": _t("server.tmdb_unavailable", "TMDB is not responding. Try again later.")}
        visti_ep = self._episodi_visti_online(visti.carica(), d)
        oggi, episodi = dt.date.today(), []
        for e in voci:
            data, visto = media._data(e["data"]), f"{n}x{e['n']}" in visti_ep
            episodi.append(dict(e, data=_fmt_data(data), data_iso=e["data"] or None, immagine=_img(e["immagine"]),
                                hai=False, visto=visto, arrivo=not visto and (data is None or data > oggi)))
        return {"n": n, "episodi": episodi}

    def p_genere(self, q):
        """Titoli della libreria per genere e, su richiesta, suggerimenti TMDB non posseduti."""
        from core import da_vedere, tmdb, visti
        import unicodedata

        genere = str((q.get("genere") or [""])[0]).strip()[:80]
        if not genere:
            return {"errore": "Genere non valido"}
        genere_base = _generi.it(genere)

        def normalizza(testo):
            testo = unicodedata.normalize("NFD", str(testo or "").casefold())
            return "".join(c for c in testo if unicodedata.category(c) != "Mn")

        dati = self.dati.home()
        if not dati.get("pronta"):
            return {"pronta": False, "messaggio": dati.get("messaggio") or "La libreria non è ancora pronta.",
                    "errore": dati.get("errore")}

        titoli = []
        for tipo in ("serie", "anime", "film"):
            titoli.extend(dict(x) for x in dati.get(tipo) or [])
            titoli.extend(dict(x) for x in (dati.get("ex") or {}).get(tipo) or [])

        # I film della Home possono non avere ancora i generi nella scheda breve;
        # i titoli ex più vecchi possono precedere il salvataggio dei generi nell'archivio.
        # Recuperiamo i dettagli solo dal PC e li conserviamo nella cache locale.
        if tmdb.attivo():
            aggiornamenti_generi = {"serie": {}, "film": {}}
            for titolo in titoli:
                if titolo.get("generi") or not titolo.get("tmdb"):
                    continue
                tipo_tmdb = "movie" if titolo.get("tipo") == "film" else "tv"
                try:
                    dettaglio = tmdb.chiama(f"/{tipo_tmdb}/{titolo['tmdb']}", durata=30 * 24 * 3600) or {}
                    titolo["generi"] = [g.get("name") for g in dettaglio.get("genres") or [] if g.get("name")]
                    if titolo["generi"] and titolo.get("titolo"):
                        sezione = "film" if titolo.get("tipo") == "film" else "serie"
                        aggiornamenti_generi[sezione][catalogo.chiave(titolo["titolo"])] = (titolo["tmdb"], titolo["generi"])
                except Exception:
                    titolo["generi"] = []
            # Conserva i generi appena recuperati anche quando un titolo diventerà «ex».
            if any(aggiornamenti_generi.values()):
                from core import archivio
                archivio.aggiorna_generi(aggiornamenti_generi)

        # i generi si confrontano e si mostrano in italiano (TMDB/TVmaze ne lasciano alcuni in inglese)
        for titolo in titoli:
            titolo["generi"] = _generi.lista_attiva(titolo.get("generi"))
        trovati = [t for t in titoli if any(normalizza(_generi.it(g)) == normalizza(genere_base)
                                             for g in t.get("generi") or [])]
        altri = {}
        for titolo in trovati:
            for g in titolo.get("generi") or []:
                if normalizza(g) != normalizza(genere):
                    altri.setdefault(normalizza(g), g)

        tmdb_attivo = tmdb.attivo()
        scoperta = []
        errore_scoperta = ""
        if tmdb_attivo and (q.get("scoperta") or ["0"])[0] == "1":
            def cerca_tmdb():
                risultati = []
                for tipo_tmdb in ("movie", "tv"):
                    nomi = tmdb.generi(tipo_tmdb)
                    ids = [gid for gid, nome in nomi.items() if normalizza(_generi.it(nome)) == normalizza(genere_base)]
                    for gid in ids:
                        parametri = {"sort_by": "popularity.desc", "page": 1, "with_genres": gid}
                        if tipo_tmdb == "movie":
                            parametri["region"] = "IT"
                        risposta = tmdb.chiama(f"/discover/{tipo_tmdb}", durata=6 * 3600, **parametri) or {}
                        for r in risposta.get("results") or []:
                            if not r.get("id"):
                                continue
                            voce = tmdb._film(r) if tipo_tmdb == "movie" else tmdb._serie_breve(r)
                            voce["generi"] = _generi.lista_attiva([nomi[x] for x in r.get("genre_ids") or [] if x in nomi])
                            risultati.append({"tipo_tmdb": tipo_tmdb, "tipo": "film" if tipo_tmdb == "movie" else
                                              ("anime" if tmdb._anime(r) else "serie"), **voce})
                return risultati

            try:
                candidati = self.dati._cache(f"genere_discover:{normalizza(genere)}", 6 * 3600, cerca_tmdb)
                mio = self._miei()
                dv = visti.carica()
                for x in candidati:
                    tipo_libreria = "film" if x["tipo_tmdb"] == "movie" else "serie"
                    titolo_tmdb = x.get("titolo") or x.get("nome") or ""
                    if mio(tipo_libreria, x["id"], titolo_tmdb):
                        continue
                    chiave = catalogo.chiave(titolo_tmdb)
                    if (tipo_libreria == "film" and visti.film_visto(dv, titolo_tmdb, x.get("anno"))) or (
                            tipo_libreria == "serie" and bool((dv["serie"].get(chiave) or {}).get("episodi"))):
                        continue
                    voce = {"tipo": tipo_libreria, "nome": titolo_tmdb,
                            "anno": x.get("anno") or "", "immagine": x.get("immagine"),
                            "trama": x.get("trama") or "", "url": x.get("url"), "tmdb_id": x["id"]}
                    scoperta.append({"tipo": x["tipo"], "titolo": voce["nome"], "anno": voce["anno"],
                        "voto": x.get("voto"), "trama": voce["trama"], "generi": x.get("generi") or [],
                        "poster": _img(x.get("immagine")), "link": None, "voce": voce,
                        "in_lista": da_vedere.contiene(voce), "id_lista": da_vedere.chiave_voce(voce), "visto": False})
                # TMDB può restituire duplicati tra pagine/lingue: conserva una sola scheda per tipo e ID.
                unici = {}
                for x in scoperta:
                    unici[(x["tipo"], x["voce"]["tmdb_id"])] = x
                scoperta = list(unici.values())[:30]
            except Exception as exc:
                errore_scoperta = f"Ricerca TMDB non riuscita: {exc}"

        return {"pronta": True, "genere": _generi.nome_attivo(genere_base), "titoli": trovati,
                "altri_generi": sorted(altri.values(), key=lambda x: x.casefold()),
                "tmdb": tmdb_attivo, "scoperta": scoperta, "errore_scoperta": errore_scoperta}

    def p_cerca(self, q):
        """Ricerca globale: attori e registi (con quelli che hai), saghe (quante ne hai), titoli online."""
        from core import da_vedere, tmdb, visti
        testo = (q.get("q") or [""])[0].strip()[:80]
        if not tmdb.attivo():
            return {"tmdb": False}
        if len(testo) < 2:
            return {"tmdb": True, "persone": [], "saghe": [], "titoli": []}
        try:
            r = self.dati._cache(f"cerca:{testo.lower()}", 3600, lambda: tmdb.cerca_globale(testo))
        except Exception as exc:
            return {"tmdb": True, "errore": str(exc), "persone": [], "saghe": [], "titoli": []}
        mio = self._miei()
        dv = visti.carica()

        def visto(tipo, titolo, anno):
            if tipo == "film":
                return visti.film_visto(dv, titolo, anno)
            return bool((dv["serie"].get(catalogo.chiave(titolo)) or {}).get("episodi"))

        def scheda(t):
            tipo = t.get("tipo") or "serie"
            titolo = t.get("titolo") or t.get("nome") or ""
            voce = {"tipo": tipo, "nome": titolo, "anno": t.get("anno"), "immagine": t.get("immagine"),
                    "trama": t.get("trama") or "", "url": t.get("url"), "tmdb_id": t.get("id")}
            link = mio(tipo, t.get("id"), titolo)
            return {"titolo": titolo, "anno": t.get("anno") or "", "voto": t.get("voto"), "poster": _img(t.get("immagine")),
                    "tipo": "anime" if t.get("anime") and tipo != "film" else tipo, "trama": t.get("trama") or "",
                    "link": link, "voce": None if link else voce, "visto": visto(tipo, titolo, t.get("anno")),
                    "id_lista": da_vedere.chiave_voce(voce),
                    "in_lista": False if link else da_vedere.contiene(voce)}

        persone = []
        for p in r.get("persone") or []:
            try:
                # versione veloce (senza schede delle miniserie): qui servono solo i titoli che hai e il totale
                dett = self.dati._cache(f"persona_breve:{p['id']}", 86400,
                                        lambda pid=p["id"]: tmdb.persona(pid, precisa=False))
            except Exception:
                dett = {}
            titoli = dett.get("titoli") or []
            nella = []
            for t in titoli:
                link = mio(t["tipo"], t["id"], t["titolo"])
                if link:
                    nella.append({"titolo": t["titolo"], "anno": t["anno"], "ruolo": t.get("ruolo") or "",
                                  "poster": _img(t["immagine"]), "link": link})
            persone.append({"id": p["id"], "nome": p["nome"], "foto": _img(p["foto"]),
                            "mestiere": {"Acting": "Attore", "Directing": "Regia", "Writing": "Sceneggiatura"}.get(
                                p.get("mestiere"), p.get("mestiere") or ""),
                            "nella": nella, "totale": len(titoli)})
        saghe = []
        for s in r.get("saghe") or []:
            parti = [scheda(x) for x in s["parti"]]
            saghe.append({"id": s["id"], "nome": s["nome"], "sfondo": _img(s.get("sfondo")), "parti": parti,
                          "hai": sum(1 for x in parti if x["link"])})
        gia = {(x["titolo"], x["anno"]) for s in saghe for x in s["parti"]}
        titoli = [x for x in (scheda(t) for t in r.get("titoli") or []) if (x["titolo"], x["anno"]) not in gia]
        return {"tmdb": True, "corretto": r.get("corretto") or "", "persone": persone, "saghe": saghe,
                "titoli": [x for x in titoli if not x["link"]][:18]}

    def p_persona(self, q):
        from core import da_vedere, tmdb
        from core.lingua import t as _t
        pid = (q.get("id") or [""])[0]
        if not tmdb.attivo():
            return {"errore": "Serve la chiave TMDB (Impostazioni)"}
        try:
            p = self.dati._cache(f"persona:{pid}", 86400, lambda: tmdb.persona(pid))
        except Exception:
            return {"errore": _t("server.tmdb_unavailable", "TMDB is not responding. Try again later.")}
        mio_link = self._miei()
        nella = []
        gruppi = {"protagonista": [], "altro": [], "regia": []}
        for t in p.get("titoli") or []:
            mio = mio_link(t["tipo"], t["id"], t["titolo"])
            voce = {"tipo": t["tipo"], "nome": t["titolo"], "anno": t["anno"], "immagine": t["immagine"],
                    "trama": t["trama"], "url": t["url"], "tmdb_id": t["id"]}
            x = {"titolo": t["titolo"], "anno": t["anno"], "ruolo": t["ruolo"], "voto": t["voto"],
                 "poster": _img(t["immagine"]), "tipo": t["tipo"], "trama": t["trama"], "tmdb": t["id"],
                 "tipo_tmdb": "movie" if t["tipo"] == "film" else "tv", "url": t["url"]}
            if mio:
                x = dict(x, link=mio)
                nella.append(x)
            else:
                x = dict(x, voce=voce, in_lista=da_vedere.contiene(voce))
            gruppi.get(t.get("parte") or "altro", gruppi["altro"]).append(x)
        nomi = {"protagonista": _t("web.person_lead_roles", "Lead roles"), "altro": _t("web.person_other_roles", "Other roles"), "regia": _t("web.person_directing", "Directing")}
        # quelli che hai prima, poi gli altri (già in ordine di notorietà); regia prima se è un regista
        ordine = ["regia", "protagonista", "altro"] if p.get("mestiere") == "Directing" else ["protagonista", "altro", "regia"]
        sezioni = [{"chiave": k, "titolo": nomi[k], "voci": sorted(gruppi[k], key=lambda v: not v.get("link"))[:60]}
                   for k in ordine if gruppi[k]]
        return {"nome": p.get("nome"), "bio": p.get("bio"), "nascita": p.get("nascita"), "luogo": p.get("luogo"),
                "foto": _img(p.get("foto")), "nella": nella, "gruppi": sezioni}

    # ------------------------------------------------------------------ da recuperare
    def p_da_recuperare(self, q):
        from core import da_vedere
        oggi = dt.date.today()
        gruppi = {}
        for v in da_vedere.elenco():
            gruppi.setdefault((v["tipo"], v["nome"]), []).append(v)
        out = []
        for (tipo, nome), lista in sorted(gruppi.items(), key=lambda kv: (
                {"episodio": 0, "serie": 1, "film": 2}.get(kv[0][0], 3), kv[0][1].lower())):
            primo = lista[0]
            episodi = []
            if tipo == "episodio":
                for v in sorted(lista, key=lambda x: (x["stagione"], x["episodio"])):
                    try:
                        u = dt.date.fromisoformat(v["uscita"]) if v.get("uscita") else None
                    except ValueError:
                        u = None
                    episodi.append({"testo": f"S{v['stagione']:02d}E{v['episodio']:02d}",
                                    "esce": data_it(u) if u and u > oggi else None})
            out.append({"tipo": tipo, "nome": nome, "ids": [v["id"] for v in lista], "poster": _img(primo.get("immagine")),
                        "sotto": {"episodio": f"{len(lista)} episod{'io' if len(lista) == 1 else 'i'}",
                                  "serie": "Serie da iniziare", "film": f"Film · {primo.get('anno') or ''}"}.get(tipo, ""),
                        "episodi": episodi, "trama": catalogo.accorcia(primo.get("trama") or "", 400),
                        "tmdb": primo.get("tmdb_id"), "tipo_tmdb": "movie" if tipo == "film" else "tv",
                        "url": primo.get("url")})
        return {"voci": out, "nuovi": impostazioni.carica().get("recupera_nuovi", True)}

    # ------------------------------------------------------------------ uscite
    def p_uscite(self, q):
        from core import media
        a = self.dati.arc()
        if not cartella_media() or not os.path.isdir(cartella_media()):
            return {"senza_cartella": True}
        if a.analisi is None:
            return {"pronta": False}
        recenti, arrivo = media.uscite(a.analisi, giorni_passati=30)
        per_nome = {s["nome"]: s for s in a.analisi}
        oggi = dt.date.today()
        # Il calendario copre 30 giorni per intero: una serie quotidiana non deve far sparire le altre.
        vicini = sum(1 for x in arrivo if x[0] and (x[0] - oggi).days <= 30)
        arrivo = arrivo[:max(60, min(vicini, 300))]

        def voce(data, serie, st, n, nome):
            s = per_nome.get(serie) or {}
            i = s.get("info") or {}
            from core import da_vedere
            voce = {"tipo": "episodio", "nome": serie, "stagione": st, "episodio": n, "titolo": nome or "",
                    "uscita": data.isoformat() if data else None, "immagine": i.get("immagine"), "url": i.get("url"),
                    "tmdb_id": i.get("id") if i.get("fonte") == "tmdb" else None}
            return {"data": data_it(data), "quando": fra_giorni(data), "serie": i.get("nome") or serie,
                    "id": catalogo.chiave(serie), "st": st, "ep": n, "titolo": nome or "",
                    "poster": _img(i.get("immagine")), "sfondo": _img(i.get("sfondo")),
                    "iso": data.isoformat() if data else None,
                    "giorni": (data - dt.date.today()).days if data else None,
                    "giorno": data.day if data else None, "mese": MESI[data.month - 1] if data else "",
                    "settimana": "lun mar mer gio ven sab dom".split()[data.weekday()] if data else "",
                    "seguita": bool((per_nome.get(serie) or {}).get("n_visti")),
                    "voce": voce, "in_lista": da_vedere.contiene(voce)}
        # Più vecchi di 30 giorni: solo quanti per serie, per non dire «hai tutto» quando non è vero.
        limite = oggi - dt.timedelta(days=30)
        prima = []
        for s in a.analisi:
            vere = {st: v for st, v in s["stagioni"].items() if st}
            per_stagione = {st: sum(1 for _, _, data in v["mancano"] if not data or data < limite) for st, v in vere.items()}
            n = sum(per_stagione.values())
            if n:
                i = s.get("info") or {}
                usciti = sum(v.get("totale") or 0 for v in vere.values())
                prima.append({"id": self.dati._id_serie(s), "titolo": i.get("nome") or s["nome"], "n": n,
                              "poster": _img(i.get("immagine")), "usciti": usciti,
                              "hai": max(0, usciti - sum(len(v["mancano"]) for v in vere.values())),
                              "stagioni": _intervalli(st for st, quanti in per_stagione.items() if quanti)})
        extra = {}
        if q.get("extra"):   # le app chiedono tutto insieme: le loro uscite e quelle consigliate, giorno per giorno
            extra = self._uscite_con_consigli([voce(*x) for x in arrivo], [voce(*x) for x in recenti if x[0] == oggi])
        return {"pronta": True, "mancanti_prima": sorted(prima, key=lambda x: (-x["n"], x["titolo"].lower())), **extra,
                "recenti": [voce(*x) for x in recenti[:60]], "arrivo": [voce(*x) for x in arrivo],
                # già tra gli usciti che non hai, ma nel calendario la casella «Oggi» deve mostrarli
                "oggi": [voce(*x) for x in recenti if x[0] == oggi],
                "serie_stato": [self._serie_mini(s) for s in a.analisi]}

    def _uscite_con_consigli(self, mie, di_oggi):
        """Le uscite come nel calendario del PC: nello stesso giorno prima le tue, poi quelle da scoprire."""
        ex = self.p_uscite_extra({})
        voci, oggi = list(di_oggi) + list(mie), dt.date.today()
        for x in ex.get("voci") or []:
            g = dt.date.fromisoformat(x["iso"])
            voci.append({"extra": "per_te" if x.get("motivo") == "Consigliata per te" else "cinema" if x["tipo"] == "film" else "popolare",
                         "rif": f"{x['tipo']}-{x['tmdb']}", "film": x["tipo"] == "film", "serie": x["titolo"], "titolo": x.get("ep_titolo") or "",
                         "st": x.get("st") or 0, "ep": x.get("ep") or 0, "poster": x["poster"], "iso": x["iso"], "data": data_it(g),
                         "quando": fra_giorni(g), "giorni": (g - oggi).days, "voce": x["voce"], "in_lista": x["in_lista"]})
        voci.sort(key=lambda v: (v["iso"] or "9999", bool(v.get("extra"))))   # stabile: dentro resta l'ordine di prima
        return {"arrivo_tutto": voci, "consigli": bool(ex.get("attivo")), "consigli_in_arrivo": bool(ex.get("attivo") and ex.get("tmdb") and not ex.get("pronta"))}

    # ------------------------------------------------------------------ uscite: anche quello che non hai
    def p_uscite_extra(self, q):
        """Serie e film che non hai in uscita nei prossimi 30 giorni: prima i consigliati per te, poi i più attesi."""
        from core import da_vedere, tmdb, visti
        attivo = bool(impostazioni.carica().get("uscite_extra", True))
        if not attivo:
            return {"attivo": False}
        if not tmdb.attivo():
            return {"attivo": True, "tmdb": False}
        # Quelle dell'ultima volta si vedono subito, anche appena acceso: intanto si cercano le nuove.
        r = self.lavori.risultato("uscite_extra") or self._uscite_salvate()
        vecchio = r is None or time.time() - r.get("quando", 0) > 12 * 3600
        if vecchio and not self.lavori.in_corso("uscite_extra"):
            self.lavori.avvia("uscite_extra", "Cerco le prossime uscite", self._calcola_uscite_extra, poi=self._salva_uscite, silenzioso=True)
        if r is None:
            return {"attivo": True, "tmdb": True, "pronta": False}
        mio = self._miei()
        dv = visti.carica()
        voci = []
        oggi = dt.date.today().isoformat()
        for x in r["voci"]:
            if x["iso"] < oggi:
                continue
            k = catalogo.chiave(x["titolo"])
            gia_visto = visti.film_visto(dv, x["titolo"], x["iso"][:4]) if x["tipo"] == "film" else bool((dv["serie"].get(k) or {}).get("episodi"))
            if mio(x["tipo"], x["tmdb"], x["titolo"]) or gia_visto:
                continue   # nel frattempo l'hai preso o l'hai visto: non è più un consiglio
            v = dict(x, poster=_img(x.get("immagine")), link=f"#/titolo/{x['tipo']}-{x['tmdb']}")
            v["voce"] = {"tipo": x["tipo"], "nome": x["titolo"], "anno": x.get("anno"), "immagine": x.get("immagine"),
                         "trama": x.get("trama") or "", "url": None, "tmdb_id": x["tmdb"]}
            v["in_lista"] = da_vedere.contiene(v["voce"])
            voci.append(v)
        return {"attivo": True, "tmdb": True, "pronta": True, "voci": voci}

    def p_uscite_giorno(self, q):
        """Uscite di un giorno che non hai: prima quelle già trovate (consigliate prima), poi, pagina dopo pagina
        («Altri consigli»), le più seguite di quel giorno da TMDB. Mai quelle che hai o che hai già visto."""
        from core import da_vedere, tmdb, visti
        data = (q.get("data") or [""])[0]
        try:
            giorno = dt.date.fromisoformat(data)
            pagina = max(1, min(10, int((q.get("pagina") or ["1"])[0])))
        except ValueError:
            return {"errore": "Data non valida"}
        if not tmdb.attivo():
            return {"voci": [], "altri": False}
        mio = self._miei()
        dv = visti.carica()
        nessun_visto = not bool(dv.get("film")) and not any(
            (voce.get("episodi") or {}) for voce in (dv.get("serie") or {}).values()
            if isinstance(voce, dict)
        )
        gia = {int(x) for x in (q.get("gia") or [""])[0].split(",") if x.isdigit()}

        def visto(tipo, titolo):
            k = catalogo.chiave(titolo)
            return visti.film_visto(dv, titolo, data[:4]) if tipo == "film" else bool((dv["serie"].get(k) or {}).get("episodi"))

        voci = []
        if pagina == 1:
            r = self.lavori.risultato("uscite_extra") or {}
            voci = [dict(x) for x in r.get("voci") or [] if x["iso"] == data]
        else:
            def cerca():
                out = []
                d = tmdb.chiama("/discover/tv", durata=6 * 3600, sort_by="popularity.desc", page=pagina - 1,
                                **{"air_date.gte": data, "air_date.lte": data}) or {}
                for i in (d.get("results") or [])[:10]:
                    det = tmdb.chiama(f"/tv/{i['id']}", durata=12 * 3600) or {}
                    pr = det.get("next_episode_to_air") or {}
                    anime = tmdb._anime(det)
                    if (pr.get("air_date") != data or not _serie_ammissibile_uscite(det, tmdb)
                            or (not anime and det.get("original_language") not in ("it", "en"))):
                        continue
                    out.append({"tipo": "serie", "tmdb": i["id"], "titolo": det.get("name") or i.get("name") or "",
                                "iso": data, "st": pr.get("season_number"), "ep": pr.get("episode_number"),
                                "motivo": "Anime in onda" if anime else "Popolare",
                                "voto": round(det.get("vote_average") or 0, 1) or None,
                                "immagine": tmdb.IMG + det["poster_path"] if det.get("poster_path") else None,
                                "trama": catalogo.accorcia(det.get("overview") or "", 300), "nuova": pr.get("episode_number") == 1,
                                "_priorita_lingua": int(nessun_visto and det.get("original_language") not in ("it", "en")),
                                "_popolarita": i.get("popularity") or 0})
                f = tmdb.chiama("/discover/movie", durata=6 * 3600, sort_by="popularity.desc", page=pagina - 1,
                                region="IT", **{"primary_release_date.gte": data, "primary_release_date.lte": data}) or {}
                for i in (f.get("results") or [])[:6]:
                    out.append({"tipo": "film", "tmdb": i["id"], "titolo": i.get("title") or "", "iso": data,
                                "motivo": "Al cinema", "voto": round(i.get("vote_average") or 0, 1) or None,
                                "immagine": tmdb.IMG + i["poster_path"] if i.get("poster_path") else None,
                                "trama": catalogo.accorcia(i.get("overview") or "", 300),
                                "_priorita_lingua": int(nessun_visto and i.get("original_language") not in ("it", "en")),
                                "_popolarita": i.get("popularity") or 0})
                if nessun_visto:
                    out.sort(key=lambda x: (x.get("_priorita_lingua", 0), -(x.get("_popolarita") or 0)))
                for voce in out:
                    voce.pop("_priorita_lingua", None)
                    voce.pop("_popolarita", None)
                return {"voci": out, "altri": bool((d.get("total_pages") or 0) >= pagina or
                                                   (f.get("total_pages") or 0) >= pagina)}
            try:
                trovato = self.dati._cache(f"uscite_giorno:{data}:{pagina}", 6 * 3600, cerca)
            except Exception as exc:
                return {"voci": [], "altri": False, "errore": str(exc)}
            voci = [dict(x) for x in trovato["voci"]]
        out = []
        for x in voci:
            if x["tmdb"] in gia or not x["titolo"] or mio(x["tipo"], x["tmdb"], x["titolo"]) or visto(x["tipo"], x["titolo"]):
                continue
            x["poster"], x["link"] = _img(x.get("immagine")), f"#/titolo/{x['tipo']}-{x['tmdb']}"
            x["voce"] = {"tipo": x["tipo"], "nome": x["titolo"], "anno": giorno.year, "immagine": x.get("immagine"),
                         "trama": x.get("trama") or "", "url": None, "tmdb_id": x["tmdb"]}
            x["in_lista"] = da_vedere.contiene(x["voce"])
            out.append(x)
        return {"voci": out[:8], "altri": pagina < 10 and (pagina == 1 or trovato.get("altri", False)),
                "pagina": pagina}

    @staticmethod
    def _file_uscite():
        from core import android, profili, tmdb
        return os.path.join(android.cartella_dati(), "uscite_consigliate.json"), f"{profili.id_attivo()}|{tmdb.lingua_tmdb()}"

    def _uscite_salvate(self):
        percorso, di_chi = self._file_uscite()
        try:
            with open(percorso, encoding="utf-8") as f:
                r = json.load(f)[di_chi]
            return r if isinstance(r["voci"], list) and isinstance(r["quando"], (int, float)) else None
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def _salva_uscite(self, r):
        if not r["voci"]:   # senza internet: meglio quelle di prima
            return
        percorso, di_chi = self._file_uscite()
        try:
            with open(percorso, encoding="utf-8") as f:
                tutte = json.load(f)
        except (OSError, ValueError):
            tutte = {}
        try:
            with open(percorso + ".tmp", "w", encoding="utf-8") as f:
                json.dump(dict(tutte if isinstance(tutte, dict) else {}, **{di_chi: r}), f, ensure_ascii=False)
            from core import registri
            registri.sostituisci(percorso + ".tmp", percorso)
        except OSError:
            logging.debug("uscite consigliate non salvate", exc_info=True)

    def _calcola_uscite_extra(self, log):
        from core import tmdb, visti
        oggi = dt.date.today()
        fine = oggi + dt.timedelta(days=30)
        mio = self._miei()
        dati_visti = visti.carica()
        nessun_visto = not bool(dati_visti.get("film")) and not any(
            (voce.get("episodi") or {}) for voce in (dati_visti.get("serie") or {}).values()
            if isinstance(voce, dict)
        )

        def nel_mese(data):
            try:
                g = dt.date.fromisoformat(str(data)[:10])
            except ValueError:
                return None
            return g if oggi <= g <= fine else None

        # serie: prima quelle consigliate a te, poi quelle in onda più seguite
        candidate = []
        c = self.lavori.risultato("consigli") or {}
        for gruppo in ("serie", "anime"):
            for i in (c.get(gruppo) or [])[:25]:
                if i.get("id"):
                    candidate.append((i["id"], "Consigliata per te"))
        popolari = []
        for pagina in (1, 2):
            popolari.extend((tmdb.chiama("/tv/on_the_air", durata=12 * 3600, page=pagina) or {}).get("results") or [])
        if nessun_visto:
            popolari.sort(key=lambda i: (i.get("original_language") not in ("it", "en"),
                                         -(i.get("popularity") or 0)))
        for i in popolari:
            if (i.get("popularity") or 0) >= 20 and i.get("original_language") in ("it", "en"):
                candidate.append((i["id"], "Popolare"))
        # anime in onda (animazione giapponese con episodi nel mese)
        anime = tmdb.chiama("/discover/tv", durata=12 * 3600, with_genres="16", with_origin_country="JP",
                            sort_by="popularity.desc", **{"air_date.gte": oggi.isoformat(),
                                                          "air_date.lte": fine.isoformat()}) or {}
        for i in (anime.get("results") or [])[:12]:
            candidate.append((i["id"], "Anime in onda"))
        voci, viste = [], set()
        log("Cerco i prossimi episodi")
        unici, schede = list(dict.fromkeys(sid for sid, _ in candidate)), {}
        for sid, motivo in candidate:
            if sid in viste or len(voci) >= 40:
                continue
            viste.add(sid)
            if sid not in schede:   # a gruppi, insieme: una alla volta erano decine di attese in fila
                n = unici.index(sid)
                schede.update(zip(unici[n:n + 24], tmdb.in_parallelo([f"/tv/{x}" for x in unici[n:n + 24]], 12 * 3600).values()))
            d = schede.get(sid) or {}
            prossimo = d.get("next_episode_to_air") or {}
            g = nel_mese(prossimo.get("air_date"))
            nome = d.get("name") or d.get("original_name") or ""
            if not g or not nome or mio("serie", sid, nome) or not _serie_ammissibile_uscite(d, tmdb):
                continue
            voci.append({"tipo": "serie", "tmdb": sid, "titolo": nome, "anno": (d.get("first_air_date") or "")[:4],
                         "iso": g.isoformat(), "st": prossimo.get("season_number"), "ep": prossimo.get("episode_number"),
                         "ep_titolo": prossimo.get("name") or "", "motivo": motivo,
                         "anime": tmdb._anime(d), "voto": round(d.get("vote_average") or 0, 1) or None,
                         "immagine": tmdb.IMG + d["poster_path"] if d.get("poster_path") else None,
                         "trama": catalogo.accorcia(d.get("overview") or "", 300), "nuova": prossimo.get("episode_number") == 1,
                         "_priorita_lingua": int(nessun_visto and motivo == "Popolare" and
                                                 d.get("original_language") not in ("it", "en"))})
        # film in uscita in Italia
        log("Cerco i film in uscita")
        film = []
        for pagina in (1, 2):
            film += (tmdb.chiama("/movie/upcoming", durata=12 * 3600, region="IT", page=pagina) or {}).get("results") or []
        ordinamento_film = (lambda x: (x.get("original_language") not in ("it", "en"),
                                             -(x.get("popularity") or 0))) if nessun_visto else \
                          (lambda x: (-(x.get("popularity") or 0),))
        for f in sorted(film, key=ordinamento_film):
            g = nel_mese(f.get("release_date"))
            titolo = f.get("title") or f.get("original_title") or ""
            if not g or not titolo or f["id"] in viste or mio("film", f["id"], titolo):
                continue
            viste.add(f["id"])
            voci.append({"tipo": "film", "tmdb": f["id"], "titolo": titolo, "anno": str(g.year), "iso": g.isoformat(),
                         "motivo": "Al cinema", "voto": round(f.get("vote_average") or 0, 1) or None,
                         "immagine": tmdb.IMG + f["poster_path"] if f.get("poster_path") else None,
                         "trama": catalogo.accorcia(f.get("overview") or "", 300),
                         "_priorita_lingua": int(nessun_visto and f.get("original_language") not in ("it", "en"))})
            if sum(1 for v in voci if v["tipo"] == "film") >= 20:
                break
        ordine = {"Consigliata per te": 0, "Popolare": 1, "Anime in onda": 1, "Al cinema": 2}
        voci.sort(key=lambda v: (v["iso"], ordine.get(v["motivo"], 3), v.get("_priorita_lingua", 0)))
        for voce in voci:
            voce.pop("_priorita_lingua", None)
        return {"quando": time.time(), "voci": voci, "testo": f"Uscite: {len(voci)} titoli che non hai"}

    def _serie_mini(self, s):
        """Stato della serie e stato della tua visione: due cose diverse, mai dedotte l'una dall'altra."""
        from core import media
        breve = self.dati._serie_breve(s)
        visti, totale = breve["visti"], breve["totale"]
        produzione, prossima = media.produzione_serie(s)
        if not visti:
            visione = "in_visione" if breve.get("in_riproduzione") else "non_iniziata"
        elif s.get("trovata") and totale and visti >= totale:
            visione = "completata" if produzione in ("conclusa", "cancellata") else "in_pari"
        else:
            visione = "in_visione"
        return {"titolo": breve["titolo"], "id": breve["id"], "poster": breve["poster"], "produzione": produzione,
                "prossima": prossima.isoformat() if prossima else None, "visione": visione, "visti": visti, "totale": totale}

    # ------------------------------------------------------------------ consigliati
    def p_consigliati(self, q):
        from core import da_vedere, tmdb
        a = self.dati.arc()
        if a.analisi is None:
            return {"pronta": False, "tmdb": tmdb.attivo(), "senza_cartella": not cartella_media()}
        c = self.lavori.risultato("consigli")
        if c is None and not self.lavori.in_corso("consigli"):
            self._calcola_consigli(False, silenzioso=True)
        if c is None:
            return {"pronta": False, "calcolo": True, "tmdb": tmdb.attivo()}
        scartati = set(impostazioni.carica().get("consigli_scartati") or [])

        def scheda(i, gruppo):
            voce = {"tipo": "film" if gruppo == "film" else "serie", "nome": i.get("nome") or i.get("titolo", ""),
                    "anno": i.get("anno"), "immagine": i.get("immagine"), "trama": i.get("trama", ""),
                    "url": i.get("url"), "tmdb_id": i.get("id") if i.get("tipo") in ("serie", "film") else None}
            return {"voce": voce, "titolo": voce["nome"], "anno": i.get("anno") or "", "voto": i.get("voto"),
                    "stato": i.get("stato") or "", "perche": (i.get("perche") or [])[:3], "perche_libreria": i.get("perche_libreria") or [], "motivo": i.get("motivo") or "",
                    "perche_generi": bool(i.get("perche_generi")), "generi": _generi.lista_attiva(i.get("generi"), 4),
                    "punteggio": i.get("punteggio") or 0, "popolarita": i.get("popolarita") or 0,
                    "chiave": i.get("chiave") or f"n:{voce['nome']}",
                    "trama": i.get("trama") or "", "poster": _img(i.get("immagine")), "sfondo": _img(i.get("sfondo")),
                    "tmdb": voce["tmdb_id"], "tipo_tmdb": "movie" if gruppo == "film" else "tv",
                    "url": i.get("url"), "in_lista": da_vedere.contiene(voce)}

        out = {}
        for gruppo in ("serie", "anime", "film"):
            out[gruppo] = [scheda(i, gruppo) for i in c.get(gruppo) or [] if i.get("chiave") not in scartati]
        righe = []
        for r in c.get("righe") or []:
            voci = [scheda(i, r["gruppo"]) for i in r["voci"] if i.get("chiave") not in scartati]
            if len(voci) >= 4:
                righe.append({"sorgente": r["sorgente"], "gruppo": r["gruppo"], "voci": voci})
        return {"pronta": True, "tmdb": tmdb.attivo(), "consigli": out, "righe": righe, "scartati": len(scartati), "altro": impostazioni.carica().get("consigli_altro", True), "ricalcolo": self.lavori.in_corso("consigli")}

    def p_coda(self, q):
        """I film in coda e, per aggiungerne, quelli sul PC."""
        voci = self.dati.coda()
        return {"suggerimenti": impostazioni.carica().get("coda_suggerimenti") is True,
                "voci": [{k: v[k] for k in ("id", "titolo", "anno", "poster", "visto")} for v in voci]}

    def p_storia(self, q):
        return self.dati.storia((q.get("serie") or [""])[0])

    def p_anteprime(self, q):
        from core import anteprime
        return {"byte": anteprime.spazio(), "limite": anteprime.LIMITE}

    def a_coda(self, c):
        """{"cosa": "aggiungi"|"subito"|"togli"|"ordina"|"svuota"|"suggerimenti", "film": id oppure [id], "valore": bool}"""
        from core import coda
        cosa, film = c.get("cosa"), c.get("film")
        if cosa == "suggerimenti" and isinstance(c.get("valore"), bool):
            impostazioni.imposta("coda_suggerimenti", c["valore"])
            return {"ok": True}
        if cosa in ("aggiungi", "subito", "togli"):
            if not isinstance(film, str) or cosa != "togli" and not self.dati.copie_film(film):
                return {"ok": False, "errore": "Il film non è più sul PC."}
            aggiornati = coda.togli(film) if cosa == "togli" else coda.aggiungi(film, cosa == "subito")
            if cosa == "aggiungi" and film not in aggiornati:
                return {"ok": False, "errore": "La coda è piena."}
        elif cosa == "ordina" and isinstance(film, list) and all(isinstance(x, str) for x in film):
            coda.ordina(film)
        elif cosa == "svuota":
            coda.svuota()
        else:
            return {"ok": False, "errore": "Dati non validi"}
        return {"ok": True, "n": len(self.dati.coda())}

    def a_segnala(self, c):
        """Prepara il file per segnalare un problema. Dal PC e dalle TV finisce in Download; i telefoni lo ricevono e lo condividono."""
        from core import segnalazione
        nome, testo = segnalazione.crea(c.get("cosa"), c.get("dispositivo"), self.app)
        if c.get("_remoto") and c.get("salva") is not True:
            return {"ok": True, "nome": nome, "contenuto": testo}
        try:
            p = segnalazione.salva(nome, testo)
        except OSError:
            logging.exception("segnalazione")
            return {"ok": False, "errore": "Non sono riuscito a salvare il file in Download."}
        if not c.get("_remoto") and hasattr(os, "startfile"):
            os.startfile(os.path.dirname(p))   # noqa: S606 - la cartella Download di chi l'ha chiesto
        return {"ok": True, "nome": nome}

    def a_giudica(self, c):
        """Pollice su (1), giù (-1) o tolto (0)."""
        from core import giudizi
        tipo = "film" if c.get("film") else "serie"
        s = self.dati.film(c["film"]) if c.get("film") else self.dati.serie(c.get("serie") or "")
        if s.get("errore") or not s.get("tmdb") or c.get("voto") not in (1, 0, -1):
            return {"ok": False, "errore": "Questo titolo non si può valutare: manca la sua scheda."}
        giudizi.segna(tipo, s["tmdb"], c["voto"], s["titolo"])
        self._calcola_consigli(False, silenzioso=True)
        return {"ok": True, "giudizio": c["voto"]}

    def p_notifiche(self, q):
        from core import notifiche_recenti
        return {"voci": notifiche_recenti.elenco()}

    def a_notifiche_lette(self, c):
        from core import notifiche_recenti
        try:
            return {"ok": True, "n": notifiche_recenti.segna_lette(c.get("fino"))}
        except (OSError, ValueError):
            return {"ok": False, "errore": "Dati non validi"}

    def a_notifiche_cancella(self, c):
        from core import notifiche_recenti
        try:
            return {"ok": True, "n": notifiche_recenti.cancella(c.get("id"), c.get("fino")), "nuove": notifiche_recenti.non_lette()}
        except (OSError, ValueError):
            return {"ok": False, "errore": "Dati non validi"}

    def _aggiorna_tendenze(self):
        """Rilegge le tendenze al massimo ogni 6 ore (10 minuti dopo un errore). True mentre lavora."""
        from core import lingua, tmdb
        if self.lavori.in_corso("tendenze"):
            return True
        if not tmdb.attivo():
            return False
        ora, codice = time.time(), lingua.lingua_pc()
        quando, lingua_usata, riuscito = getattr(self, "_tendenze_stato", (0, None, False))
        if lingua_usata == codice and ora - quando < (6 * 3600 if riuscito else 600):
            return False
        self._tendenze_stato = (ora, codice, False)

        def fn(log):
            voci = tmdb.tendenze()
            if voci:
                self.dati.tendenze = voci
                self._tendenze_stato = (time.time(), codice, True)
            return {"testo": f"Titoli del momento: {len(voci)}"}
        return self.lavori.avvia("tendenze", "Cerco i titoli del momento", fn, silenzioso=True)

    def p_home_scopri(self, q):
        """Righe della Home che dipendono da internet: non rallentano /api/home."""
        from core import media
        a = self.dati.arc()
        if a.analisi is None:
            return {"attesa": True, "consigliati": [], "online": [], "libreria": []}
        attesa = self._aggiorna_tendenze()
        c = self.p_consigliati(q)
        gruppi = [(g, (c.get("consigli") or {}).get(g) or []) for g in ("serie", "film", "anime")]
        consigliati = [dict(v[i], gruppo=g) for i in range(12) for g, v in gruppi if i < len(v)]
        mio, tendenze = self._miei(), self.dati.tendenze
        online = [self.dati.voce_online(t) for t in tendenze if not mio(t["tipo"], t["id"], t["nome"])][:20]
        # Nella libreria: prima chi è nelle tendenze, poi i più votati su TMDB.
        posizione = {(t["tipo"], t["id"]): n for n, t in enumerate(tendenze)}
        info_film = getattr(media.analizza_libreria, "film_info", {})

        def ordine(tipo, info):
            n = posizione.get((tipo, info.get("id")))
            return (0, n) if n is not None else (1, -(info.get("voto") or 0))
        miei = [(ordine("serie", s.get("info") or {}), "serie", s) for s in a.analisi]
        miei += [(ordine("film", info_film.get(f[2]) or {}), "film", f) for f in self.dati.film_uniti()]
        miei.sort(key=lambda x: x[0])
        libreria = []
        if tendenze and len(miei) >= 4:
            from core import visti
            d = visti.carica()
            libreria = [self.dati._serie_breve(x) if tipo == "serie" else self.dati._film_breve(*x[:3], info_film, d, copie=x[3])
                        for _, tipo, x in miei[:20]]
        return {"attesa": bool(attesa or c.get("calcolo")), "consigliati": consigliati,
                "online": online, "libreria": libreria}

    def _file_rimovibili(self, dati):
        from core import media
        if dati.get("film"):
            return [p for _, _, p in self.dati.copie_film(dati["film"])]
        serie = self.dati._trova_serie(dati.get("serie"))
        if serie and type(dati.get("st")) is int and type(dati.get("ep")) is int:
            return list(media.percorsi_episodio(serie, dati["st"], dati["ep"]))
        return []

    def a_titolo_rimuovi(self, c):
        """PC only. Resolve the file twice. Never accept a path from the browser."""
        from pathlib import Path
        from core import in_uso, profili, pulizia_visti, qualita, raccolta, rinomina_identificazione, riprese
        from core.lingua import t
        if c.get("_remoto"):
            return {"ok": False, "errore": "Questa si fa dal PC."}
        rifiuto = {"ok": False, "errore": t("remove.changed")}
        occupato = {"ok": False, "errore": t("remove.busy")}
        with rinomina_identificazione.BLOCCO:
            if not raccolta._in_corso.acquire(blocking=False):
                return occupato
            try:
                with profili.mantieni_attivo():
                    radice = cartella_media()
                    if not radice or not os.path.isdir(radice) or not pulizia_visti._windows():
                        return rifiuto
                    radice = Path(os.path.abspath(radice))
                    contesto = profili.contesto_attivo()
                    if self.dati.arc().in_corso or riprese.in_uso():
                        return occupato
                    giorni = pulizia_visti.giorni_quarantena()
                    if "ticket" in c:
                        richiesta = self._rimozioni.pop(str(c["ticket"]), None)
                        if not richiesta:
                            return rifiuto
                        scade, profilo, root, dati, p, impronta, durata = richiesta
                        if (c.get("confermato") is not True or time.monotonic() > scade or profilo != contesto
                                or root != radice or giorni != durata or p not in self._file_rimovibili(dati)):
                            return rifiuto
                        rinomina_identificazione._dentro(radice, Path(p))
                        if qualita.vietato(p, self.app) or in_uso.aperto(p) is not False:
                            return occupato
                        if pulizia_visti.identita_file(p) != impronta:
                            return rifiuto
                        qualita.metti_da_parte(p, impronta)
                    else:
                        dati = {k: c[k] for k in ("film", "serie", "st", "ep") if k in c}
                        voci = []
                        for p in dict.fromkeys(self._file_rimovibili(dati)):
                            rel = rinomina_identificazione._dentro(radice, Path(p)).relative_to(radice)
                            if Path(p).suffix.lower() not in catalogo.VIDEO or not os.path.isfile(p):
                                return rifiuto
                            if catalogo.analizza(rel.as_posix()).get("fine"):
                                return {"ok": False, "errore": t("remove.shared")}
                            impronta = pulizia_visti.identita_file(p)
                            if not impronta:
                                return rifiuto
                            ticket = secrets.token_urlsafe(24)
                            self._rimozioni[ticket] = (time.monotonic() + 180, contesto, radice, dati, p, impronta, giorni)
                            while len(self._rimozioni) > 128:
                                self._rimozioni.popitem(last=False)
                            voci.append({"ticket": ticket, "nome": str(rel), "peso": gb(os.path.getsize(p))})
                        return {"ok": True, "file": voci, "giorni": giorni} if voci else rifiuto
            except (OSError, RuntimeError, TypeError, KeyError, ValueError):
                return rifiuto
            finally:
                raccolta._in_corso.release()
        self.dati._ricordo.clear()
        self.doppioni = None
        self.app.after(0, lambda: self.dati.arc().carica(forza=True))
        return {"ok": True, "testo": t("remove.done")}

    def a_titolo_proteggi(self, c):
        """«Non cancellare»: solo dal PC, perché togliere la protezione riapre la pulizia automatica."""
        from core import pulizia_visti
        if c.get("_remoto"):
            return {"ok": False, "errore": "Questa si fa dal PC."}
        percorso, valore = self.dati.percorso(c), c.get("valore")
        if not percorso or type(valore) is not bool:
            return {"ok": False, "errore": "File non trovato"}
        # Un film può avere più file: la scelta vale per tutti.
        percorsi = [p for _, _, p in self.dati.copie_film(c["film"])] if c.get("film") else []
        (pulizia_visti.tieni if valore else pulizia_visti.non_tenere)(percorsi or [percorso])
        self.dati._ricordo.pop("pulizia", None)
        return {"ok": True}

    def _calcola_consigli(self, forza, silenzioso=False):
        from core import media

        def fn(log):
            a = self.dati.arc()
            log("Cerco titoli adatti a te")
            return media.consigliati_divisi(a.analisi, a.film, forza=forza)
        return self.lavori.avvia("consigli", "Cerco i consigli", fn, silenzioso=silenzioso)

    # ------------------------------------------------------------------ statistiche
    def p_statistiche(self, q):
        from core import profili
        contesto = profili.contesto_attivo()
        r = self.lavori.risultato("statistiche")
        if r is not None and r.get("_contesto_profilo") != contesto:
            r = None
        if r is None and not self.lavori.in_corso("statistiche"):
            self._calcola_statistiche(silenzioso=True)
        if r is None:
            return {"pronta": False}
        cronologia = self._copertine_cronologia(r.get("cronologia") or [])
        if profili.contesto_attivo() != contesto:
            return {"pronta": False}
        risultato = {k: v for k, v in r.items() if k != "_contesto_profilo"}
        return dict(risultato, pronta=True, cronologia=cronologia)

    def _copertine_cronologia(self, righe):
        """Aggiunge la copertina a ogni riproduzione: serie o film della libreria (o visti e poi cancellati).
        I titoli del plugin sono del tipo «Serie - s01e02 - Episodio» oppure il nome del film."""
        from core import archivio, media
        try:
            a = self.dati.arc()
            serie, film = {}, {}
            for x in (archivio.carica().get("serie") or {}).values():
                serie[catalogo.chiave(x.get("titolo") or "")] = x.get("immagine")
            for x in (archivio.carica().get("film") or {}).values():
                film[catalogo.chiave(x.get("titolo") or "")] = x.get("immagine")
            for s in a.analisi or []:
                i = s.get("info") or {}
                for nome in (s["nome"], i.get("nome")):
                    if nome and i.get("immagine"):
                        serie[catalogo.chiave(nome)] = i["immagine"]
            info_film = getattr(media.analizza_libreria, "film_info", {})
            for t, _, perc in a.film or []:
                fi = info_film.get(perc) or {}
                if fi.get("immagine"):
                    film[catalogo.chiave(t)] = fi["immagine"]
            serie.pop("", None)
            film.pop("", None)
            ordine = sorted(serie, key=len, reverse=True)   # «The Office (US)» prima di «The Office»
        except Exception:
            logging.exception("copertine cronologia")
            return righe
        out, mancano = [], []
        for r in righe:
            k = catalogo.chiave(r.get("titolo") or "")
            img = None
            if r.get("tipo") == "Film":
                img = film.get(k) or next((v for c, v in film.items() if k.startswith(c) and len(c) > 3), None)
            if not img:
                img = next((serie[c] for c in ordine if len(c) > 2 and k.startswith(c) and serie[c]), None)
            if not img:   # non c'è da nessuna parte: la cerco su TMDB in sottofondo (la vedrai alla prossima apertura)
                nome = (r.get("titolo") or "").split(" - ")[0].strip()
                if nome:
                    mancano.append(("film" if r.get("tipo") == "Film" else "serie", nome))
            out.append(dict(r, poster=_img(img)))
        if mancano:
            threading.Thread(target=archivio.cerca_copertine, args=(list(dict.fromkeys(mancano)),),
                             daemon=True, name="copertine-cronologia").start()
        return out

    def _calcola_statistiche(self, silenzioso=False):
        from core import riprese, statistiche, profili, visioni
        contesto = profili.contesto_attivo()

        def fn(log):
            log("Calcolo le statistiche")
            if contesto != profili.contesto_attivo():
                return None
            try:
                riprese.registra([])   # i titoli guardati con le app prima di questo registro
                rip = visioni.riproduzione()
            except Exception:
                logging.exception("storico delle visioni")
                rip = None
            if contesto != profili.contesto_attivo():
                return None
            d = statistiche.calcola(cartella_media(), riproduzione=rip)
            if rip and rip.get("serie"):
                d["per_serie"] = rip["serie"]
            barre = lambda voci, testo: [{"nome": n, "valore": v, "testo": testo(v)} for n, v in voci]   # noqa: E731
            out = {"ore": statistiche.ore(d["minuti"]),
                   "totale_esatto": d["totale_esatto"], "periodi_disponibili": d["periodi_disponibili"],
                   "ore_oggi": statistiche.ore(d["minuti_oggi"]) if d["periodi_disponibili"] else None,
                   "ore_7": statistiche.ore(d["minuti_7"]) if d["periodi_disponibili"] else None,
                   "ore_7_precedenti": statistiche.ore(d["minuti_7_precedenti"]) if d["periodi_disponibili"] else None,
                   "ore_30": statistiche.ore(d["minuti_30"]) if d["periodi_disponibili"] else None,
                   "ore_30_precedenti": statistiche.ore(d["minuti_30_precedenti"]) if d["periodi_disponibili"] else None,
                   "per_giorno": barre(d["per_giorno"], statistiche.ore),
                   "cronologia": statistiche.normalizza_cronologia(rip.get("cronologia") or []) if rip else [],
                   "episodi_visti": d["episodi_visti"], "film_visti": d["film_visti"],
                   "per_serie": barre(d["per_serie"], statistiche.ore),
                   "per_mese": barre([(statistiche.nome_mese(k), m) for k, m in d["per_mese"]], statistiche.ore),
                   "spazio": barre([(n + (" (film)" if t == "Film" else ""), b) for n, t, b in d["spazio"]], gb),
                   "spazio_tot": gb(d["spazio_tot"]),
                   "episodi_per_serie": barre(d.get("episodi_per_serie") or [], str),
                   "disco": ({"libero": gb(d["disco"]["libero"]), "totale": gb(d["disco"]["totale"]),
                              "usato": 1 - d["disco"]["libero"] / d["disco"]["totale"] if d["disco"]["totale"] else 0}
                             if d.get("disco") else None),
                   "dove": None, "come": None}
            if rip:
                out["dove"] = barre(rip.get("dispositivi") or [], statistiche.ore)
                m = rip.get("metodi") or {}
                out["come"] = m and barre([("letti direttamente", m.get("DirectPlay", 0) + m.get("DirectStream", 0)),
                                     ("convertiti al volo", m.get("Transcode", 0))], lambda n: f"{n} volte")
            if contesto != profili.contesto_attivo():
                return None
            out["_contesto_profilo"] = contesto
            return out
        return self.lavori.avvia("statistiche", "Calcolo le statistiche", fn, silenzioso=silenzioso)

    # ------------------------------------------------------------------ raccolta
    def p_raccolta(self, q):
        from core import attivita, raccolta, raccolta_scelte, profili
        contesto = profili.contesto_attivo()
        dest = raccolta.destinazione(cartella_media())
        st = raccolta.stato()
        dubbi = sorted((v for v in st["da_controllare"].values() if os.path.exists(v["sorgente"])),
                       key=lambda x: x["rel"].lower())
        storico, noti = list(reversed(st["storico"]))[:40], {}
        doppioni = None
        if not q.get("_remoto") and self.doppioni is not None:
            doppioni = [{"titolo": g["titolo"], "anno": g["anno"], "copie": [
                {"percorso": x["percorso"], "peso": gb(x["dimensione"]), "descrizione": x["descrizione"], "motivi": x["motivi"],
                 "superata": bool(x["superata_da"]), "identita": [str(n) for n in x["identita"] or []]} for x in g["copie"]]}
                for g in self.doppioni]
        arrivati = []   # per le app: gli episodi della stessa serie arrivati lo stesso giorno, insieme
        for o in storico:
            t = self._titolo_arrivo(o, noti) or {"tipo": "", "id": None, "poster": None, "nome": os.path.splitext(str(o.get("nuovo") or "").replace("\\", "/").split("/")[-1])[0]}
            chi = (t["tipo"], t["nome"], t.get("stagione"), str(o.get("quando") or "")[:10])
            if not arrivati or arrivati[-1][0] != chi:
                arrivati.append((chi, {k: t.get(k) for k in ("tipo", "id", "poster", "nome", "stagione")} | {"episodi": [], "quando": o.get("quando")}))
            if t.get("episodio") is not None and t["episodio"] not in arrivati[-1][1]["episodi"]:
                arrivati[-1][1]["episodi"].append(t["episodio"])
        for _, g in arrivati:
            g["episodi"].sort()
            g["quando"] = _data_leggibile(g["quando"])
        return {"migliora": impostazioni.carica().get("raccolta_migliora") is True, "doppioni": doppioni, "arrivati": [g for _, g in arrivati[:20]],
                "doppioni_in_corso": self.lavori.in_corso("doppioni"),
                "destinazione": dest, "dest_esiste": bool(dest) and os.path.isdir(dest),
                "dest_scelta": bool(raccolta.destinazione_scelta()),
                "auto": impostazioni.carica().get("raccolta_auto", True),
                "cartelle": [{"percorso": c["percorso"], "esiste": os.path.isdir(c["percorso"]),
                              "modo": c.get("modo") or "sposta"} for c in raccolta.cartelle()],
                "suggerite": raccolta.suggerite(),
                "dubbi": [{"sorgente": v["sorgente"], "rel": v["rel"], "nuovo": v.get("nuovo"),
                           "motivo": v.get("motivo", ""), "episodio": v.get("tipo") == "episodio",
                           "serie": v.get("serie"), "stagione": v.get("stagione"),
                           "confermabile": raccolta.confermabile(v, dest)
                           and not os.path.lexists(v["destinazione"]),   # il posto è occupato: «Va bene» non potrebbe funzionare
                           "indizio": raccolta_scelte.indizio(v["rel"]), "scelto": bool(v.get("scelto")),
                           "sostituisce": {k: v["sostituisce"][k] for k in ("esito", "nuova", "attuale")}
                           if v.get("sostituisce") and raccolta.confermabile(v, dest) else None,
                           "revisione": v.get("revisione")} for v in dubbi],
                "storico": [{"i": i, "nuovo": o.get("nuovo"), "quando": o.get("quando"), "modo": o.get("modo"),
                             "titolo": self._titolo_arrivo(o, noti), "revisione": _revisione_storico_raccolta(o, contesto),
                             # via la copia in libreria non c'è più niente da rimettere a posto
                             "c_e": not o.get("a") or os.path.exists(o["a"])}
                            for i, o in enumerate(storico)],
                "in_arrivo": raccolta_scelte.in_arrivo(dest, st) if dest else [],
                "in_viaggio": [{"testo": v["testo"].removeprefix("Raccolta: "), "dettaglio": v.get("dettaglio") or "", "frazione": v.get("frazione")}
                               for v in attivita.adesso()[0] if v["testo"].startswith(("Raccolta: sposto", "Raccolta: copio"))],
                "lasciati": [{"sorgente": p, "nome": os.path.basename(p)} for p in raccolta_scelte.lasciati(st)[:60]],
                "in_corso": self.lavori.in_corso("raccolta") or self.lavori.in_corso("raccolta_controllo") or raccolta.in_corso(),
                "controllo_richiesto": self.lavori.in_corso("raccolta_controllo"),
                "da_ricontrollare": bool(dubbi) and not raccolta.esaminata()}

    def _titolo_arrivo(self, o, noti):
        """Di quale titolo della libreria è un file arrivato: scheda, locandina e, per una serie, l'episodio."""
        a = catalogo.analizza(str(o.get("nuovo") or ""))
        if a["tipo"] == "episodio":
            tipo, k = "serie", catalogo.chiave(a["serie"])
        elif a["tipo"] == "film":
            tipo, k = "film", self.dati._id_film(a["titolo"], a.get("anno"))
        else:
            return None
        if (tipo, k) not in noti:
            c_e = self.dati._trova_serie(k) if tipo == "serie" else self.dati._trova_film(k)
            noti[tipo, k] = {"tipo": tipo, "id": k if c_e else None, "poster": self.dati.copertina(tipo, k) if c_e else None}
        return dict(noti[tipo, k], nome=a["serie"] if tipo == "serie" else a["titolo"], sottotitolo=bool(a.get("sottotitolo")),
                    stagione=a.get("stagione"), episodio=a.get("episodio"))

    def p_raccolta_titoli(self, q):
        """«Che cos'è?»: film e serie che si chiamano così."""
        from core import lingua, raccolta_scelte, tmdb
        testo, anno = ((q.get(k) or [""])[0].strip() for k in ("cerca", "anno"))
        if not tmdb.attivo():
            return {"errore": lingua.t("identificazione.tmdb_non_configurato")}
        if not testo or len(testo) > 160 or (anno and not re.fullmatch(r"[12][0-9]{3}", anno)):
            return {"errore": lingua.t("identificazione.ricerca_non_valida")}
        try:
            risultati = raccolta_scelte.cerca(testo, anno or None) or (raccolta_scelte.cerca(testo) if anno else [])
        except (OSError, RuntimeError, ValueError):
            return {"errore": lingua.t("identificazione.tmdb_non_risponde")}
        return {"risultati": [dict(v, poster=_img(v["poster"])) for v in risultati]}

    # ------------------------------------------------------------------ controllo file
    def p_controllo(self, q):
        from core import controllo_file, sottotitoli
        out = {"cartella": bool(cartella_media() and os.path.isdir(cartella_media())),
               "disponibile": controllo_file.disponibile(), "account": sottotitoli.configurato(),
               "os_utente": impostazioni.carica().get("os_utente") or "",
               "os_chiave": impostazioni.carica().get("os_chiave") or ""}
        if self.controllo is None:
            out["risultati"] = None
            return out
        gruppi = [
            ("tv", "La TV non li legge direttamente", "bad", lambda p: p["tipo"] in ("tv_audio", "tv_video") and p["grave"],
             "CineFresh li converte a ogni visione (con la scheda video è fluido). Per l'audio DTS/TrueHD puoi "
             "sistemarli una volta per tutte: converto solo l'audio, il video resta identico."),
            ("ita", "Senza audio italiano", "warn", lambda p: p["tipo"] == "no_ita", ""),
            ("sub", "Senza sottotitoli italiani", "warn", lambda p: p["tipo"] == "no_sub_ita",
             "Solo i file senza audio italiano. Li scarico da OpenSubtitles (account gratuito)."),
            ("occhio", "Da tenere d'occhio", "dim", lambda p: not p["grave"] and p["tipo"] != "no_sub_ita", ""),
        ]
        out["totale"] = len(self.controllo)
        out["perfetti"] = sum(1 for r in self.controllo if not r["problemi"] and not r["info"].get("errore"))
        out["gruppi"] = []
        for chiave, titolo, colore, filtro, spiega in gruppi:
            voci = [(x, [p for p in x["problemi"] if filtro(p)]) for x in self.controllo]
            voci = [(x, ps) for x, ps in voci if ps]
            if not voci:
                continue
            out["gruppi"].append({"chiave": chiave, "titolo": titolo, "colore": colore, "spiega": spiega,
                                  "n": len(voci), "voci": [{"percorso": x["percorso"], "rel": x["rel"],
                                                           "problemi": [p["testo"] for p in ps],
                                                           "audio": any(p["tipo"] == "tv_audio" for p in ps),
                                                           "sub": any(p["tipo"] == "no_sub_ita" for p in ps)}
                                                          for x, ps in voci[:120]]})
        return out

    # ------------------------------------------------------------------ cosa sta facendo
    def p_attivita(self, q):
        from core import attivita
        ora = time.time()
        in_corso, finiti = attivita.adesso()
        lavori_attivi = [v for v in self.lavori.elenco() if v["attivo"]]
        lavori_finiti = self.lavori.storico(15)
        attese = []
        oss = getattr(self.app, "osservatore_raccolta", None)
        if oss:
            if oss.primo_evento is not None:
                attese.append("Raccolta: sono arrivati file, aspetto che finiscano di scriversi")
            elif oss.ricontrolla_alle:
                attese.append(f"Raccolta: ricontrollo fra {attivita.durata(max(0, oss.ricontrolla_alle - ora))}")
            attese.append(f"Raccolta: parte da sola quando arriva un file; controllo completo fra "
                          f"{attivita.durata(max(0, oss.prossimo_completo - ora))}")
        guardando = bool(getattr(self.app, "guardando", False))
        from core import coordinatore
        if coordinatore.in_gioco(self.app):
            chi = coordinatore.nome_gioco()
            attese.insert(0, "Gioco a schermo intero: " + (f"{chi} · " if chi else "") + "backup automatico, sigle e aggiornamenti aspettano, "
                             "Raccolta e telefono vanno piano")
        attivi_uniti = [
            {"testo": v["testo"], "da": attivita.durata(ora - v["inizio"]),
             "dettaglio": v.get("dettaglio") or "", "origine": "Attività di sistema", "frazione": v.get("frazione"),
             "id": v["id"], "padre": v["padre"]}
            for v in in_corso
        ] + [
            {"testo": v["titolo"], "da": attivita.durata(v["da"]),
             "dettaglio": v["testo"] if v["testo"] != v["titolo"] else "",
             "origine": "Operazione CineFresh",
             "frazione": v.get("frazione"), "id": v["id"]}
            for v in lavori_attivi
        ]
        finiti_uniti = [
            {"fine": v["fine"], "inizio": v["inizio"], "testo": v["testo"],
             "esito": v["esito"], "origine": "Attività di sistema", "id": v["id"], "padre": v["padre"], "ripetuto": v["ripetuto"]}
            for v in finiti
        ] + lavori_finiti
        # Spostare un file era tre righe (il pulsante, il turno, il trasferimento): è una cosa sola.
        attivi_uniti, finiti_uniti = attivita.raggruppa(attivi_uniti), attivita.raggruppa(finiti_uniti)
        finiti_uniti.sort(key=lambda v: v["fine"], reverse=True)
        return {"in_corso": attivi_uniti,
                "attese": attese, "guardando": guardando, "basso_regime": coordinatore_basso(),
                "finiti": [{"ora": dt.datetime.fromtimestamp(v["fine"]).strftime("%H:%M"), "testo": v["testo"],
                            "durata": attivita.durata(v["fine"] - v["inizio"]), "ok": v["esito"] == "ok",
                            "esito": v["esito"], "origine": v.get("origine", "Operazione CineFresh")} 
                           for v in finiti_uniti[:15]],
                "disco": [{"nome": n, "mb": round(val / 1024 ** 2, 1), "alto": val > 20 * 1024 ** 2}
                          for n, val in self.disco] if self.disco is not None else None,
                "disco_in_corso": self.lavori.in_corso("disco")}

    # ------------------------------------------------------------------ TV e streaming
    def p_streaming(self, q):
        st = self.streaming_stato
        if st is None and not self.lavori.in_corso("streaming"):
            self._controlla_streaming(silenzioso=True)
        out = {"riquadro": impostazioni.carica().get("riquadro_visione", True),
               "controllo": self.lavori.in_corso("streaming")}
        if st is None:
            out["pronta"] = False
            return out
        out.update(self._streaming_passi(st), pronta=True)
        return out

    def p_streaming_ora(self, q):
        from core import diagnostica, monitor_risorse
        errori = diagnostica.errori_recenti()
        spazio = {"analisi_spazio": self.analisi_spazio,
                  "spazio_in_corso": self.lavori.in_corso("analisi_spazio")}
        try:
            risorse = monitor_risorse.campiona(cartella_media())
        except Exception:
            logging.exception("lettura risorse Centro controllo server")
            risorse = None
        ui = getattr(self.app, "ui", None)
        aperti, visione = (ui.dispositivi()["dispositivi"], ui.in_visione()) if ui else ([], [])
        return dict(self._ora_dispositivi(visione, aperti), risorse=risorse, errori=errori, rete=_riepilogo_rete(self.streaming_stato, aperti), **spazio)

    @staticmethod
    def _ora_dispositivi(visione, disp):
        return {"visione": [{"titolo": x["titolo"], "dove": x["nome"], "sessione": x["sessione"],
                             "minuto": int((x.get("posizione") or 0) / 10_000_000 // 60),
                             "altri": [{"nome": d["nome"], "sessione": d["sessione"]} for d in disp
                                       if d["sessione"] != x["sessione"]]} for x in visione],
                "dispositivi": [{"nome": d["nome"], "app": d.get("app") or "", "guarda": bool(d.get("sta_guardando"))}
                                for d in disp]}

    def _controlla_streaming(self, silenzioso=False):
        from core import pc

        def fn(log):
            log("Controllo PC e scheda di rete")
            # le verifiche partono insieme e hanno un tempo massimo: se Windows non risponde, quella voce resta «non so»
            def scheda():
                sc = pc.scheda_di_rete()   # appena cambiata, la scheda si stacca e torna: un attimo dopo non vuol dire «nessun cavo»
                while not sc and time.monotonic() < getattr(self, "_scheda_torna", 0):
                    time.sleep(2)
                    sc = pc.scheda_di_rete()
                return sc
            self.streaming_stato = _prove_insieme({
                "scheda": (scheda, None),
                "riposo": (pc.stati_riposo, []),
                "ip": (pc.ip_locale, "127.0.0.1"),
                "profilo": (pc.profilo_rete, None),
            }, tempo=45 if time.monotonic() < getattr(self, "_scheda_torna", 0) else 25)
            return self.streaming_stato
        return self.lavori.avvia("streaming", "Controllo del PC", fn, silenzioso=silenzioso)

    @staticmethod
    def _risveglio_attivo(sc):
        """Windows può togliere il risveglio dopo un aggiornamento: se dice chiaramente di no, vale più di un «funziona già» detto mesi fa."""
        attiva = sc.get("sveglia_attiva") if sc else None
        return bool(sc and (attiva if attiva is not None else sc.get("wol_magic") == "Enabled" or impostazioni.carica().get("risveglio_confermato")))

    def p_risveglio(self, q):
        """Per Impostazioni › Riposo del PC e Telefono e TV. «da_spento» è None se la scheda non lo fa scegliere."""
        if q.get("_remoto"):
            return {}
        occupato = any(self.lavori.in_corso(k) for k in ("streaming", "st_risveglio", "st_rete"))
        st = self.streaming_stato
        if st is None:
            if not occupato:
                self._controlla_streaming(silenzioso=True)
            return {"pronta": False, "controllo": True}
        sc = st.get("scheda") or {}
        return {"pronta": True, "controllo": occupato, "cavo": bool(sc), "attivo": self._risveglio_attivo(sc),
                "da_spento": {"1": True, "0": False}.get(str(sc.get("da_spento"))), "rete_pubblica": st.get("profilo") == "Public",
                "dettagli": self._dettagli_risveglio(st)}

    def _dettagli_risveglio(self, st):
        """Quello che serve a chi prepara una routine o ha un PC che non si sveglia: scheda, MAC, indirizzo, BIOS."""
        from core.lingua import t
        sc = st.get("scheda")
        if not sc:
            return ""
        mac = (sc.get("mac") or "").replace("-", ":")
        testo = [f"{t('streaming.body.adapter')} {sc.get('descrizione')} ({sc.get('velocita')})  ·  MAC {mac}",
                 t("streaming.body.wol").replace("{mac}", mac).replace("{ip}", st["ip"].rsplit(".", 1)[0] + ".255") if self._risveglio_attivo(sc) else t("streaming.body.wol_enable"),
                 t("streaming.body.wol_bios").strip()]
        if sc.get("usb"):
            testo.append(t("streaming.body.wol_usb").strip())
        if "S0" in (st.get("riposo") or []) and "S3" not in (st.get("riposo") or []):
            testo.append(t("streaming.body.modern_standby").strip())
        return "\n".join(testo)

    def _streaming_passi(self, st):
        """Il riepilogo di «TV e streaming» e la prova dei video. «problema» è la sezione delle Impostazioni dove si sistema."""
        from core.lingua import t
        pezzi, problema = [(t("senza.riepilogo"), "ok")], None
        if st.get("profilo") == "Public":
            pezzi.append((t("streaming.sum.public_network"), "bad"))
            problema = "telefono"
        if st.get("scheda"):
            risveglio = self._risveglio_attivo(st["scheda"])
            pezzi.append((t("streaming.sum.wake"), "ok") if risveglio else (t("streaming.sum.wake_enable"), "warn"))
            problema = problema or (None if risveglio else "riposo")
        esiti = impostazioni.carica().get("prova_motore") or []
        righe = [t("senza.prova_spiega")]
        for v in esiti:
            veloce = v.get("velocita")
            buono = t("senza.velocita").replace("{n}", str(veloce).replace(".", ",") if veloce < 10 else str(round(veloce))) if veloce else t("senza.funziona")
            righe.append(("✓ " if v.get("ok") else "✗ ") + f"{v.get('caso')}: {buono if v.get('ok') else v.get('errore') or ''} · {v.get('titolo')}")
        male = any(not v.get("ok") for v in esiti)
        return {"riepilogo": [{"testo": x, "colore": c} for x, c in pezzi], "problema": problema,
                "prova": {"n": "autonomia", "titolo": t("senza.prova_titolo"), "colore": "warn" if male else "ok" if esiti else "info", "testo": "\n".join(righe), "compatto": False,
                          "stato": t("streaming.state.fix" if male else "streaming.state.ok" if esiti else "streaming.state.recommended"),
                          "pulsanti": [{"testo": t("senza.prova"), "azione": "prova_motore", "primario": False}]}}

    def a_prova_motore(self, c):
        from core import prova_motore
        a = self.dati.arc()

        def fn(log):
            esiti = prova_motore.prova(a.analisi, a.film, log, getattr(self.app, "_chiusura", None))
            if not esiti:
                raise RuntimeError("Non ho trovato video da provare.")
            impostazioni.imposta("prova_motore", esiti)
            male = sum(not v["ok"] for v in esiti)
            return f"Prova finita: {male} casi su {len(esiti)} non vanno" if male else f"Prova finita: vanno tutti e {len(esiti)} i casi"
        return self._job("prova_motore", "Provo i video", fn)

    def p_anteprima(self, q):
        from core import media
        r = self.lavori.risultato("anteprima")
        if self.lavori.in_corso("anteprima"):
            return {"pronta": False}
        if r is None:
            return {"pronta": False, "ferma": True}
        voci = r
        gruppi = {}
        for v in voci:
            gruppi.setdefault(v.get("serie") or "Film", []).append(v)
        ordine = sorted(gruppi, key=lambda g: (g == "Film", not any(x["stato"] == media.CONTROLLARE for x in gruppi[g]),
                                               g.lower()))
        return {"pronta": True, "annulla_pc": os.path.exists(os.path.join(cartella_media() or "", ".devicedesk_rinomina.json")),
                "sicuri": sum(1 for v in voci if v["stato"] == media.SICURO),
                "dubbi": sum(1 for v in voci if v["stato"] == media.CONTROLLARE),
                "esclusi": sum(1 for v in voci if v["stato"] == media.ESCLUSO),
                "gruppi": [{"nome": g, "film": g == "Film",
                            "dubbio": any(x["stato"] == media.CONTROLLARE for x in gruppi[g]),
                            "voci": [{"rel": v["rel"], "nuovo": v["nuovo"].split("/")[-1], "originale": v["originale"],
                                      "motivo": v["motivo"], "spuntato": v["stato"] == media.SICURO,
                                      "dubbio": v["stato"] == media.CONTROLLARE}
                                     for v in sorted(gruppi[g], key=lambda x: x["nuovo"].lower())]}
                           for g in ordine]}

    # ------------------------------------------------------------------ impostazioni
    def p_impostazioni(self, q):
        d = self._impostazioni(q)
        if q.get("_remoto"):
            # Il telefono non deve ricevere percorsi locali, credenziali o dettagli interni del backup.
            for k in ("tmdb_chiave", "cartella_dati", "cartella_media", "backup_cartella",
                      "backup_elenco", "backup_errore", "ntfy_nome", "ritorno"):
                d.pop(k, None)
            d["riposo"] = {"sonno": d["riposo"]["sonno"]}   # quando dorme il PC si decide dal PC
        else:
            from core import visti, profili
            try:
                contesto = profili.contesto_attivo()
                storico = visti.carica(rigorosa=True)
                d["verifica_storico"] = {"conflitto": bool(storico.get("conflitto_inventario")),
                                         "revisione": storico.get("revisione_storico", 0),
                                         "contesto": list(contesto),
                                         "voci": [visti.nome_voce(v) for v in storico.get("conflitti_inventario") or []]}
            except (OSError, ValueError, RuntimeError, TypeError):
                d["verifica_storico"] = {"errore": True}
        return d

    def p_disco_backup(self, q):
        """Il backup è su un altro disco? A parte, perché riconoscere i dischi può richiedere secondi."""
        from core import android, backup
        if q.get("_remoto"):
            return {}
        return {"indipendente": backup.indipendenza_fisica(android.cartella_dati(), backup.destinazione()),
                "un_disco": backup.un_solo_disco(), "pulizia": backup.ostacolo_pulizia()}

    def _impostazioni(self, q):
        from core import aggiornamenti, android, backup, notifiche_tel, sfondo, tmdb
        from core.versione import VERSIONE
        imp = impostazioni.del_dispositivo()
        try:
            avvio = sfondo.avvio_attivo()
        except Exception:
            avvio = False
        return {"versione": VERSIONE, "repo": aggiornamenti.repo() or "", "cartella_media": cartella_media(),
                "lingua": imp.get("lingua") or "it", "tmdb": tmdb.attivo(), "tmdb_chiave": tmdb.chiave() or "", "nomi_italiani": imp.get("nomi_italiani", True),
                "avvio": avvio, "sfondo": imp.get("sfondo", True), "notifiche": imp.get("notifiche", True),
                "icona": bool(getattr(self.app, "icona", None) and self.app.icona.attiva),
                "ntfy_attivo": imp.get("ntfy_attivo", False), "ntfy_nome": notifiche_tel.argomento(),
                "riepilogo_settimana": imp.get("riepilogo_settimana", True),
                "auto_cancella": imp.get("auto_cancella", True), "pulizia_cestino": imp.get("pulizia_cestino", True),
                "cancella_finiti": imp.get("cancella_finiti", "giorno"),
                "mentre_guardi": imp.get("mentre_guardi", "basso"), "sottotitoli_forzati": imp.get("sottotitoli_forzati", True), "impianto": imp.get("impianto") or "", "sottotitoli_extra": imp.get("sottotitoli_extra", 1), "scorta": imp.get("scorta") or "auto", "riposo": self._riposo(imp),
                **{k: imp.get(k, v) for k, v in impostazioni.PREDEFINITE.items() if k in impostazioni.SCELTE or k in ("salta_sigle", "torna_indietro", "anteprime_barra", "riquadro_visione", "consigli_altro", "barra_1", "barra_2")},
                "recupera_nuovi": imp.get("recupera_nuovi", True),
                "aggiorna_da_solo": imp.get("aggiorna_da_solo", False),
                "cartella_dati": android.cartella_dati(),
                "backup_auto": imp.get("backup_auto", True), "backup_cartella": backup.destinazione() or "non scelta",
                "backup_ultimo": imp.get("backup_ultimo") or "mai", "backup_elenco": backup.elenco(),
                "backup_tentativo": imp.get("backup_ultimo_tentativo") or "", "backup_esito": imp.get("backup_ultimo_esito") or "",
                "backup_errore": imp.get("backup_ultimo_errore") or "",
                "ritorno": self._ritorno(), "profili": self._profili()}

    @staticmethod
    def _riposo(imp):
        """Quando il PC va a riposo, di giorno e di notte, e che cosa succede se ci si addormenta."""
        from core.lingua import t
        def scelta(chiave, voce, valori, predefinito, nomi=None, **altro):
            return dict({"tipo": "scelta", "chiave": chiave, "testo": t("streaming.comfort." + voce), "valori": valori, "nomi": nomi or valori,
                         "valore": imp.get(chiave, predefinito)}, **altro)
        def si_no(chiave, voce):
            return {"tipo": "si_no", "chiave": chiave, "testo": t("streaming.comfort." + voce), "valore": imp.get(chiave, True)}
        minuti = {"personalizzabile": {"min": 1, "max": 720}}
        imp = dict(imp, **_riposo_separato(imp))
        ore = lambda da, a: [f"{h % 24:02d}:00" for h in range(da, a)]   # noqa: E731
        return {"ore": [scelta("notte_da", "night_from", ore(20, 27), "23:00", tendina=True), scelta("notte_a", "night_to", ore(4, 12), "07:00", tendina=True)],
                "notte": [scelta("notte", "night", ["Resta acceso", "Sospendi", "Spegni"], "Sospendi", [t("streaming.comfort.night_" + v) for v in ("on", "sleep", "off")]),
                          scelta("notte_min", "night_wait", ["10 min", "20 min", "30 min", "60 min"], "20 min", **minuti)],
                "giorno": [si_no("sospendi_da_solo", "auto_sleep"), scelta("riposo_min", "sleep_after", ["15 min", "30 min", "60 min"], "30 min", **minuti),
                           si_no("sveglio_streaming", "keep_awake"), si_no("torna_a_dormire", "sleep_if_idle"),
                           scelta("torna_a_dormire_min", "sleep_again_after", ["3 min", "5 min", "10 min"], "5 min")],
                "spegni": [dict(si_no("spegni_forzato", "force_off"), valore=bool(imp.get("spegni_forzato")))],
                "sonno": [scelta("sonno_quando", "awake_when", ["notte", "sempre"], "notte", [t("streaming.comfort.awake_night"), t("streaming.comfort.awake_always")]),
                          si_no("sonno_attivo", "awake_prompt"), si_no("sonno_film", "movie_prompt")]}

    @staticmethod
    def _profili():
        from core import backup, profili
        try:
            attivo = profili.attivo()
            return {"attivo": attivo["id"],
                    "elenco": [{"id": v["id"], "nome": v["nome"],
                                "attivo": v["id"] == attivo["id"]} for v in profili.elenco()],
                    "da_migrare": attivo["id"] == "principale" and not attivo.get("dati_migrati", False),
                    "backup_pronto": bool(backup.destinazione())}
        except Exception:   # noqa: BLE001 - un registro profili illeggibile non deve bloccare le impostazioni
            logging.exception("registro profili")
            return {"attivo": None, "elenco": [], "errore": "Registro dei profili non leggibile."}

    @staticmethod
    def _ritorno():
        from core import rollback
        try:
            st = rollback.stato()
        except Exception:   # noqa: BLE001 - la pagina delle impostazioni deve aprirsi comunque
            logging.exception("stato del ritorno alla versione precedente")
            return {"disponibile": False}
        st.pop("radice", None)
        return st

    def _titolo_identificabile(self, tipo, sid):
        if tipo == "film":
            return self.dati._trova_film(sid)
        if tipo == "serie":
            s = self.dati._trova_serie(sid)
            if s and s.get("componenti"):
                membri = s["componenti"]
                return next((v for v in membri if self.dati._id_serie(v) == sid), membri[0])
            return s
        return None

    def p_identificazione(self, q):
        from core import identificazioni, lingua, tmdb
        if q.get("_remoto"):
            return {"errore": lingua.t("identificazione.solo_pc")}
        tipo = (q.get("tipo") or [""])[0]
        sid = (q.get("id") or [""])[0]
        locale = self._titolo_identificabile(tipo, sid)
        if not locale:
            return {"errore": lingua.t("identificazione.non_trovato")}
        if not tmdb.attivo():
            return {"errore": lingua.t("identificazione.tmdb_non_configurato")}
        nome = locale[0] if tipo == "film" else locale["nome"]
        testo = (q.get("cerca") or [nome])[0].strip()
        anno = (q.get("anno") or [""])[0].strip()
        if not testo or len(testo) > 160 or (anno and not re.fullmatch(r"[12][0-9]{3}", anno)):
            return {"errore": lingua.t("identificazione.ricerca_non_valida")}
        categoria = "movie" if tipo == "film" else "tv"
        try:
            recupero = bool(identificazioni.spostamento_in_corso())
            if re.fullmatch(r"(?:id: *)?[0-9]{1,10}", testo, re.I):
                id_tmdb = int(testo.split(":")[-1])
                voce = tmdb.dettaglio_identificazione(categoria, id_tmdb) if 0 < id_tmdb <= 2_147_483_647 else None
                risultati = [voce] if voce and (not anno or voce["anno"] == anno) else []
            else:
                risultati = [
                    {"id": v["id"], "titolo": v["titolo"], "originale": v["originale"],
                     "anno": v["anno"], "poster": v["immagine"], "trama": v["trama"], "anime": v["anime"]}
                    for v in tmdb.risultati_identificazione(categoria, testo, anno or None)[:15]
                    if not anno or v["anno"] == anno]
                if not risultati and categoria == "movie" and catalogo.edizione(testo):
                    base, _ = catalogo.edizione(testo)
                    risultati = [{"id": v["id"], "titolo": v["titolo"], "originale": v["originale"],
                                  "anno": v["anno"], "poster": v["immagine"], "trama": v["trama"], "anime": v["anime"]}
                                 for v in tmdb.risultati_identificazione("movie", base, esatto=True)[:15]
                                 if tmdb._nome_identificazione(base) in v["nomi"]]
        except (OSError, RuntimeError, ValueError):
            return {"errore": lingua.t("identificazione.tmdb_non_risponde")}
        for voce in risultati:
            voce["poster"] = _img(voce["poster"])
        return {"ricerca": testo, "risultati": risultati, "recupero": recupero}

    def p_identificazione_anteprima(self, q):
        from core import lingua, rinomina_identificazione, tmdb
        if q.get("_remoto"):
            return {"errore": lingua.t("identificazione.solo_pc")}
        tipo, sid = (q.get("tipo") or [""])[0], (q.get("id") or [""])[0]
        locale = self._titolo_identificabile(tipo, sid)
        valore = (q.get("tmdb") or [""])[0]
        if not locale or not re.fullmatch(r"[1-9][0-9]{0,9}", valore) or int(valore) > 2_147_483_647:
            return {"errore": lingua.t("identificazione.id_non_valido")}
        id_tmdb = int(valore)
        try:
            dettaglio = tmdb.dettaglio_identificazione("movie" if tipo == "film" else "tv", id_tmdb)
            if dettaglio:
                dettaglio["poster"] = _img(dettaglio["poster"])
                dati = tmdb.film_per_id(id_tmdb) if tipo == "film" else tmdb.scheda_serie(locale["nome"], id_tmdb=id_tmdb)
                if dati:
                    try:
                        _, firma, righe = rinomina_identificazione.anteprima(cartella_media(), tipo, locale, dati)
                    except (OSError, ValueError):
                        return {"dettaglio": dettaglio, "avviso": lingua.t("identificazione.rinomina_bloccata")}
                    return {"dettaglio": dettaglio, "firma": firma, "spostamenti": righe}
        except (OSError, RuntimeError, ValueError):
            pass
        return {"errore": lingua.t("identificazione.tmdb_non_risponde")}

    def a_identificazione_ripristina(self, corpo):
        from core import lingua, rinomina_identificazione
        try:
            if not self.dati.arc().in_corso and rinomina_identificazione.ripristina(cartella_media()):
                return {"ok": True}
        except (OSError, ValueError):
            pass
        return {"ok": False, "errore": lingua.t("identificazione.ripristino_fallito")}

    def a_correggi_identificazione(self, corpo):
        from core import rinomina_identificazione
        with rinomina_identificazione.BLOCCO:
            return self._correggi_identificazione(corpo)

    def _correggi_identificazione(self, corpo):
        from core import identificazioni, lingua, media, rinomina_identificazione, riprese, tmdb
        tipo, sid = corpo.get("tipo"), corpo.get("id")
        id_tmdb = corpo.get("tmdb")
        if type(id_tmdb) is not int or not 0 < id_tmdb <= 2_147_483_647:
            return {"ok": False, "errore": lingua.t("identificazione.id_non_valido")}
        if not tmdb.attivo():
            return {"ok": False, "errore": lingua.t("identificazione.tmdb_non_configurato")}
        archivio = self.dati.arc()
        locale = self._titolo_identificabile(tipo, sid)
        if not locale:
            return {"ok": False, "errore": lingua.t("identificazione.non_trovato")}
        if archivio.in_corso:
            return {"ok": False, "errore": lingua.t("identificazione.libreria_in_corso")}
        try:
            dati = tmdb.film_per_id(id_tmdb) if tipo == "film" else tmdb.scheda_serie(locale["nome"], id_tmdb=id_tmdb)
            if not dati:
                return {"ok": False, "errore": lingua.t("identificazione.tmdb_non_risponde")}
            # Verifica di nuovo la libreria dopo le richieste di rete.
            attuale = self._titolo_identificabile(tipo, sid)
            if archivio.in_corso or attuale != locale:
                return {"ok": False, "errore": lingua.t("identificazione.libreria_in_corso")}
            spostamenti = []
            if corpo.get("firma") is not None:
                if corpo.get("conferma_rinomina") is not True:
                    return {"ok": False, "errore": lingua.t("identificazione.conferma_richiesta")}
                cartella = cartella_media()
                try:
                    if identificazioni.spostamento_in_corso() or getattr(self.app, "guardando", False):
                        raise RuntimeError("Attività in corso")
                    spostamenti, firma, _ = rinomina_identificazione.anteprima(cartella, tipo, locale, dati)
                    if not spostamenti or corpo["firma"] != firma:
                        raise ValueError("Anteprima cambiata")
                    _, verifica, _ = rinomina_identificazione.anteprima(cartella, tipo, locale, dati)
                    if verifica != firma:
                        raise ValueError("File cambiati durante la verifica")
                except (OSError, RuntimeError, ValueError):
                    return {"ok": False, "errore": lingua.t("identificazione.rinomina_bloccata")}
                if archivio.in_corso or self._titolo_identificabile(tipo, sid) != locale:
                    return {"ok": False, "errore": lingua.t("identificazione.libreria_in_corso")}
            if tipo == "film":
                titolo, anno, percorso = locale
                identificazioni.salva("film", percorso, id_tmdb, titolo, anno)
            else:
                riferimento = identificazioni.riferimento_correzione_serie(locale, dati)
                identificazioni.salva("serie", riferimento, id_tmdb,
                                       percorsi=[p for episodi in locale["locale"].values() for p in episodi.values()])
            mappa = dict(spostamenti)
            if spostamenti:
                try:
                    rinomina_identificazione.applica(cartella, tipo, (dict(locale, nome=riferimento)
                                                      if tipo == "serie" else locale), spostamenti)
                except (OSError, ValueError):
                    return {"ok": False, "errore": lingua.t("identificazione.rinomina_fallita")}
            if tipo == "film":
                nuovi = dict(getattr(media.analizza_libreria, "film_info", {}))
                if percorso in mappa:
                    nuovi.pop(percorso, None)
                    archivio.film = [(t, a, mappa.get(p, p)) for t, a, p in archivio.film]
                nuovi[mappa.get(percorso, percorso)] = dict(tmdb.conserva_edizione(dati, titolo, anno), identificazione_manuale=True)
                media.analizza_libreria.film_info = nuovi
            else:
                copie = {k: [mappa.get(p, p) for p in percorsi] for k, percorsi in locale.get("copie", {}).items()}
                episodi = ({st: {ep: mappa.get(p, p) for ep, p in voci.items()}
                            for st, voci in locale["locale"].items()} if mappa else locale["locale"])
                scheda = media.descrivi_serie(riferimento, episodi,
                                             dict(dati, identificazione_manuale=True), locale.get("anime", False), copie)
                parti = [p for s in archivio.analisi for p in (s.get("componenti") or [s])]
                archivio.analisi = media.riconcilia_serie([scheda if p is attuale else p for p in parti])
                media.applica_visti(archivio.analisi)
        except (OSError, RuntimeError, ValueError):
            return {"ok": False, "errore": lingua.t("identificazione.salvataggio_fallito")}
        tmdb.salva_cache()
        self.dati.attori.pop(sid, None)
        self.dati._attori_quando = 0
        self.dati._ricordo.clear()
        if spostamenti:
            riprese.sposta(mappa)
            return {"ok": True, "rinominati": len(mappa)}
        return {"ok": True}

    def p_lavori(self, q):
        return {"lavori": self.lavori.elenco()}

    # ================================================================== POST
    # Dal telefono si può fare SOLO quello che è in questo elenco (tutto il resto: «Questa si fa dal PC»).
    # Un'azione nuova è quindi bloccata finché qualcuno non decide che è sicura anche da un altro dispositivo.
    DAL_TELEFONO = {
        "aggiorna_libreria", "libreria_riprova", "lista_aggiungi", "lista_togli", "sonno_ignora", "sonno_torna",
        "sposta", "consigli", "statistiche", "raccogli", "raccolta_conferma", "raccolta_conferma_gruppo",
        "raccolta_ignora", "raccolta_titolo", "raccolta_riguarda", "controlla",
        "streaming_controlla", "risveglio_ok",
        "prova_ntfy", "aggiornamenti", "disco",
        "esito_riavvio_letto", "notifiche_lette", "notifiche_cancella", "imposta", "consigli_scarta", "consigli_ripristina",
        "arresto", "scarica_su", "scarichi_presi", "coda", "giudica", "segnala", "sottotitoli_scarto",
    }
    # dal telefono solo le preferenze personali, non quelle del PC
    IMPOSTA_DAL_TELEFONO = {"sonno_attivo", "sonno_film", "sonno_quando", "sottotitoli_forzati", "sottotitoli_extra", "impianto", "recupera_nuovi", "ntfy_attivo",
                            "riepilogo_settimana", "uscite_extra", "lingua", "salto_s", "prossimo_dopo", "salta_sigle", "torna_indietro", "sonno_attesa_s", "consigli_altro"}

    def fai(self, corpo):
        nome = str(corpo.get("azione") or "")
        if corpo.get("_remoto") and (nome not in self.DAL_TELEFONO or
                                     (nome == "imposta" and corpo.get("chiave") not in self.IMPOSTA_DAL_TELEFONO)):
            return _traduci_messaggi_ui({"ok": False, "errore": "Questa si fa dal PC."})
        remoto = corpo.get("_remoto")
        if remoto and _segnaposto_non_valido(corpo):
            return _traduci_messaggi_ui({"ok": False, "errore": "La pagina è vecchia (CineFresh sul PC è stato riavviato): aggiornala e riprova."})
        fn = getattr(self, "a_" + nome, None)
        if not fn:
            return _traduci_messaggi_ui({"ok": False, "errore": "azione sconosciuta"})
        r = fn(dal_remoto(corpo) if remoto else corpo)
        r = r if isinstance(r, dict) else {"ok": True}
        r = _traduci_messaggi_ui(r)
        return ripulisci_remoto(r) if remoto else r

    def _job(self, chiave, titolo, fn, poi=None):
        ok = self.lavori.avvia(chiave, titolo, fn, poi)
        return {"ok": True, "lavoro": chiave} if ok else {"ok": False, "errore": "Ci sto già lavorando"}

    # ------------------------------------------------------------------ generali
    def a_imposta(self, c):
        """Una casella o una scelta delle impostazioni (solo chiavi conosciute)."""
        permesse = {"raccolta_auto", "raccolta_migliora", "sveglio_streaming", "torna_a_dormire", "torna_a_dormire_min", "sonno_attivo",
                    "sonno_film", "sottotitoli_forzati", "sospendi_da_solo", "sfondo", "notifiche", "ntfy_attivo", "riepilogo_settimana",
                    "auto_cancella", "pulizia_cestino", "backup_auto", "recupera_nuovi",
                    "aggiorna_da_solo", "cancella_finiti", "mentre_guardi",
                    "uscite_extra", "lingua",
                    "riposo_min", "impianto", "scorta", "sottotitoli_extra", "sonno_quando", "notte", "notte_min", "spegni_forzato", "notte_da", "notte_a",
                    "salta_sigle", "torna_indietro", "anteprime_barra", "riquadro_visione", "consigli_altro", "barra_1", "barra_2", *impostazioni.SCELTE}
        k, v = c.get("chiave"), c.get("valore")
        if k not in permesse:
            return {"ok": False, "errore": "impostazione sconosciuta"}
        if k == "lingua":
            from core import lingua
            if c.get("_remoto"):
                if v not in (*lingua.LINGUE_SUPPORTATE, "auto"):
                    return {"ok": False, "errore": "impostazione sconosciuta"}
                impostazioni.imposta_dispositivo("lingua", v)
                return {"ok": True, "lingua": v, "lingua_effettiva": lingua.lingua_attiva()}
            try:
                scelta = lingua.imposta_lingua(v)
            except ValueError as exc:
                return {"ok": False, "errore": str(exc)}
            return {"ok": True, "lingua": scelta, "lingua_effettiva": lingua.lingua_attiva()}
        if k == "riposo_min":
            minuti = 0 if v == "Mai" else minuti_riposo(v)
            if minuti is None:
                return {"ok": False, "errore": "Scrivi un numero di minuti tra 1 e 720 (12 ore)."}
            v = "Mai" if not minuti else f"{minuti} min"
        if k == "notte_min":
            if minuti_riposo(v) is None:
                return {"ok": False, "errore": "Scrivi un numero di minuti tra 1 e 720 (12 ore)."}
            v = f"{minuti_riposo(v)} min"
        if k == "impianto" and v not in ("", "casse", "soundbar", "5.1", "7.1", "cuffie"):
            return {"ok": False, "errore": "impostazione sconosciuta"}
        if k == "scorta" and v not in ("auto", "normale", "grande"):
            return {"ok": False, "errore": "impostazione sconosciuta"}
        if k == "sottotitoli_extra":
            if str(v) not in ("0", "1", "2"):
                return {"ok": False, "errore": "impostazione sconosciuta"}
            v = int(v)
        if k in impostazioni.SCELTE:
            if str(v) not in map(str, impostazioni.SCELTE[k]):
                return {"ok": False, "errore": "impostazione sconosciuta"}
            v = int(v)
        if k in ("barra_1", "barra_2") and v not in impostazioni.PAGINE_BARRA:
            return {"ok": False, "errore": "impostazione sconosciuta"}
        if k == "sonno_quando" and v not in ("notte", "sempre"):
            return {"ok": False, "errore": "impostazione sconosciuta"}
        if k == "cancella_finiti" and v not in ("subito", "giorno", "mai"):
            return {"ok": False, "errore": "impostazione sconosciuta"}
        if k == "notte" and v not in ("Sospendi", "Spegni", "Resta acceso", "Come di giorno") or k in ("notte_da", "notte_a") and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(v)):
            return {"ok": False, "errore": "impostazione sconosciuta"}
        if k == "raccolta_migliora" and type(v) is not bool:
            return {"ok": False, "errore": "impostazione sconosciuta"}
        if c.get("_remoto") and k in impostazioni.PER_DISPOSITIVO:
            impostazioni.imposta_dispositivo(k, v)
            return {"ok": True}
        if k in ("notte", "notte_min", "sospendi_da_solo", "riposo_min"):   # prima di cambiarne una, le altre smettono di dipendere da lei
            for altra, valore in _riposo_separato(impostazioni.carica()).items():
                impostazioni.imposta(altra, valore)
        impostazioni.imposta(k, v)
        if k == "consigli_altro":
            self._calcola_consigli(False, silenzioso=True)
        if k == "auto_cancella":
            from core import pulizia_visti
            pulizia_visti.scorda_annunci()
        if k in ("cancella_finiti", "auto_cancella_dopo"):
            self.app._pulizia_in_attesa = True   # vale anche per i film già visti: il guardiano li riconsidera
        if k == "sospendi_da_solo":   # anche il riposo di Windows: spento qui, non deve fermarsi lo stesso
            minuti = (minuti_riposo(impostazioni.carica().get("riposo_min", "30 min")) or 30) if v else 0
        elif k == "riposo_min" and not impostazioni.carica().get("sospendi_da_solo", True):
            minuti = 0
        if k in ("riposo_min", "sospendi_da_solo"):
            from core import pc
            threading.Thread(target=lambda: pc.imposta_riposo(minuti), daemon=True).start()
        return {"ok": True}

    def a_sottotitoli_scarto(self, c):
        """{"film": id} o {"serie", "st", "ep"}, più "secondi": di quanto spostare i sottotitoli di quel file."""
        from core import scarto_sottotitoli
        v = c.get("secondi")
        percorso = self.dati.percorso({k: c.get(k) for k in ("film", "serie", "st", "ep")}) if isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) <= 60 else None
        if not percorso or not os.path.isfile(percorso):
            return {"ok": False, "errore": "Scelta non valida."}
        try:
            return {"ok": True, "secondi": scarto_sottotitoli.imposta(percorso, v)}
        except (OSError, ValueError):
            logging.exception("scarto dei sottotitoli")
            return {"ok": False, "errore": "Scelta non salvata. Riprova tra poco."}

    def a_apri_cartella(self, c):
        p = str(c.get("percorso") or "")
        if p and os.path.isdir(p) and hasattr(os, "startfile"):
            os.startfile(p)   # noqa: S606 - cartella scelta dall'utente
        return {"ok": True}

    def a_apri_file(self, c):
        """Apre un film o un episodio della libreria con il lettore del PC."""
        p = self.dati.percorso(c)
        if not p or not os.path.exists(p):
            return {"ok": False, "errore": "File non trovato"}
        if hasattr(os, "startfile"):
            os.startfile(p)   # noqa: S606 - file della libreria
        return {"ok": True}

    def a_aggiorna_libreria(self, c):
        a = self.dati.arc()
        self.app.after(0, lambda: a.carica(forza=True))
        return {"ok": True}

    def a_lista_aggiungi(self, c):
        from core import da_vedere
        voci = c.get("voci") or []
        if c.get("serie"):   # episodi mancanti di una stagione, dalla scheda della serie
            s = self.dati._trova_serie(c["serie"])
            if not s:
                return {"ok": False}
            i = s.get("info") or {}
            voci = [{"tipo": "episodio", "nome": s["nome"], "stagione": int(c["st"]), "episodio": int(e["n"]),
                     "titolo": e.get("titolo") or "", "uscita": e.get("data_iso"), "immagine": i.get("immagine"),
                     "tmdb_id": i.get("id") if i.get("fonte") == "tmdb" else None, "url": i.get("url")}
                    for e in c.get("episodi") or []]
        n = da_vedere.aggiungi(*voci)
        return {"ok": True, "n": n}

    def a_lista_togli(self, c):
        from core import da_vedere
        ids = list(c.get("ids") or [])
        ids.extend(da_vedere.chiave_voce(v) for v in c.get("voci") or [])
        da_vedere.togli(*ids)
        return {"ok": True}

    # ------------------------------------------------------------------ home: sonno, sposta, pulizia
    def a_sonno_ignora(self, c):
        from core import sonno
        sonno.togli_segnalibro(c.get("quando"))
        return {"ok": True}

    def a_sonno_torna(self, c):
        from core import sonno
        seg = next((s for s in sonno.segnalibri() if s["quando"] == c.get("quando")), None)
        if not seg:
            return {"ok": False, "errore": "Non c'è più"}

        def fn(log):
            tolti = self.dati.torna_dove_eri(seg)
            sonno.togli_segnalibro(seg["quando"])
            self.app.after(0, lambda: self.dati.arc().aggiorna_visti())
            return f"Fatto: riprendi da {seg['titolo']}, i {len(tolti)} episodi andati avanti non sono più visti."
        return self._job("sonno", "Torno dov'eri", fn)

    def a_sposta(self, c):
        from core import dispositivi
        try:
            dispositivi.sposta(str(c.get("da") or "").removeprefix("mc:"), str(c.get("a") or "").removeprefix("mc:"), self.app.ui.nome_video)
        except RuntimeError as exc:
            return {"ok": False, "errore": str(exc)}
        return {"ok": True}

    def a_pulizia_cancella(self, c):
        from core import pulizia_visti
        scelti = set(c.get("percorsi") or [])
        voci = [v for v in pulizia_visti.candidati(cartella_media()) if v["percorso"] in scelti]
        # Scelta valida solo per questa richiesta: «pulizia_cestino» governa la quarantena automatica.
        cestino = c.get("cestino", True) is not False

        def fn(log):
            log(f"Cancello {len(voci)} file")
            liberati, falliti = pulizia_visti.cancella(voci, cestino, cartella_media(), logging.info)
            self.dati._ricordo.pop("pulizia", None)
            self.app.after(0, lambda: self.dati.arc().carica())
            testo = f"Liberati {gb(liberati)}"
            if falliti:
                testo += f" · {len(falliti)} non cancellati (forse aperti in un lettore)"
            if cestino and liberati:
                testo += " · lo spazio torna libero quando svuoti il Cestino"
            return testo
        return self._job("pulizia", "Cancello i file già visti", fn)

    def p_pulizia(self, q):
        """File già visti ancora sul disco (Impostazioni › Spazio sul disco)."""
        self.dati._ricordo.pop("pulizia", None)
        return {"pulizia": self.dati._cache("pulizia", 600, self._pulizia)}

    def p_pulizia_recuperati(self, q):
        """I titoli tornati visti dopo un ripristino di Windows: si cancellano solo con un sì."""
        from core import pulizia_visti
        return {"voci": [{"percorso": v["percorso"], "titolo": v["titolo"], "peso": gb(v["dimensione"]), "da_solo": bool(v.get("da_solo"))} for v in pulizia_visti.da_decidere()],
                "in_partenza": [{"percorso": v["percorso"], "titolo": v["titolo"], "peso": gb(v["dimensione"]), "minuti": max(0, round((v["quando"] - time.time()) / 60))}
                                for v in pulizia_visti.in_partenza()] if impostazioni.carica().get("auto_cancella", True) else []}

    def a_pulizia_decidi(self, c):
        from core import pulizia_visti
        percorsi = c.get("percorsi")
        if type(c.get("cancella")) is not bool or not isinstance(percorsi, list) or not all(isinstance(p, str) for p in percorsi):
            return {"ok": False, "errore": "Scelta non valida."}
        try:
            quanti = pulizia_visti.decidi(percorsi, c["cancella"])
        except OSError:
            logging.exception("scelta sui titoli recuperati")
            return {"ok": False, "errore": "Scelta non salvata. Riprova tra poco."}
        self.dati._ricordo.pop("pulizia", None)
        if not quanti:
            return {"ok": False, "errore": "Questi video sono cambiati: controlla di nuovo l'elenco."}
        if not c["cancella"]:   # chi non li ha visti li ritrova da vedere
            self.app.after(0, lambda: self.dati.arc().dopo_segna())
        return {"ok": True, "testo": "Li tolgo alla prossima pulizia automatica" if c["cancella"] else "Li tengo"}

    def a_pulizia_tieni(self, c):
        from core import pulizia_visti
        pulizia_visti.tieni(c.get("percorsi") or [])
        self.dati._ricordo.pop("pulizia", None)
        return {"ok": True}

    # ------------------------------------------------------------------ consigliati, statistiche
    def a_consigli_scarta(self, c):
        """«Non mi interessa»: il titolo non viene più consigliato (per questo profilo)."""
        k = str(c.get("chiave") or "")[:80]
        if not k:
            return {"ok": False, "errore": "titolo sconosciuto"}
        scartati = list(impostazioni.carica().get("consigli_scartati") or [])
        if k not in scartati:
            scartati.append(k)
            impostazioni.imposta("consigli_scartati", scartati[-2000:])
        return {"ok": True}

    def a_consigli_ripristina(self, c):
        impostazioni.imposta("consigli_scartati", [])
        return {"ok": True}

    def a_consigli(self, c):
        self.lavori._v.pop("consigli", None)
        return {"ok": bool(self._calcola_consigli(True))}

    def a_statistiche(self, c):
        self.lavori._v.pop("statistiche", None)
        return {"ok": bool(self._calcola_statistiche())}

    # ------------------------------------------------------------------ raccolta
    def _voce_dubbia(self, sorgente):
        from core import raccolta
        return raccolta.stato()["da_controllare"].get(sorgente) if isinstance(sorgente, str) else None

    def _raccogli(self, fn_core, titolo, chiave="raccolta"):
        def fn(log):
            from core.compiti import accoda_home_raccolta
            fatti = fn_core(log, lambda voci: accoda_home_raccolta(self.app, voci)) or []
            if fatti:
                from core.compiti import dopo_raccolta
                self.app.after(0, lambda: dopo_raccolta(self.app, fatti, avvisa=False))
            return (f"Fatto: {len(fatti)} file portati nella cartella dei film." if fatti else
                    "Niente di nuovo da portare.")
        return self._job(chiave, titolo, fn)

    def a_raccogli(self, c):
        from core import coordinatore, raccolta
        from core.lingua import t
        dest = raccolta.destinazione(cartella_media())
        if not dest or not os.path.isdir(dest):
            return {"ok": False, "errore": "Scegli prima la cartella di destinazione (Raccolta › Cambia)."}
        stop = getattr(self.app, "_chiusura", None)

        def controlla(log, dopo):
            # Admission is still in the core. Wait outside its locks and never
            # retry an actual transfer failure as though it were contention.
            attesa = False
            while stop is None or not stop.is_set():
                if not raccolta._stessa_destinazione(dest, raccolta.destinazione(cartella_media())) or not os.path.isdir(dest):
                    raise OSError("Destinazione cambiata: avvia una nuova Raccolta")
                try:
                    return raccolta.raccogli(dest, log, stop=stop, app=self.app, dopo=dopo)[0]
                except coordinatore.Occupato:
                    if not attesa:
                        log(t("raccolta.check_waiting"))
                        attesa = True
                    if stop is not None:
                        stop.wait(1)
                    else:
                        time.sleep(1)
            raise InterruptedError("Lavoro interrotto")

        # One shared manual request, including repeated taps from another device.
        chiave = "raccolta_controllo"
        if self.lavori.in_corso(chiave):
            return {"ok": True, "lavoro": chiave}
        r = self._raccogli(controlla, "Raccolta: cerco file nuovi", chiave)
        if not r.get("ok") and self.lavori.in_corso(chiave):
            return {"ok": True, "lavoro": chiave}
        return r

    def a_raccolta_aggiungi(self, c):
        from core import raccolta
        p = c.get("percorso") or scegli_cartella(self.app, "Cartella da cui prendere episodi, film e anime")
        if not p:
            return {"ok": False}
        errore = raccolta.conflitto(p, raccolta.destinazione(cartella_media()))
        if errore:
            return {"ok": False, "errore": errore}
        raccolta.aggiungi_cartella(p, "sposta")
        return {"ok": True}

    def a_raccolta_destinazione(self, c):
        """Sceglie dove la Raccolta porta i file (finestra di Windows se non arriva un percorso)."""
        from core import raccolta
        p = c.get("percorso") or scegli_cartella(self.app, "Cartella dove portare episodi, film e anime")
        if not p:
            return {"ok": False}
        p = os.path.normpath(p)
        for x in raccolta.cartelle():
            errore = raccolta.conflitto(x["percorso"], p)
            if errore:
                return {"ok": False, "errore": f"{errore} (Controlla: {x['percorso']})"}
        try:
            os.makedirs(p, exist_ok=True)
        except OSError as exc:
            return {"ok": False, "errore": f"Non riesco a usare questa cartella: {exc.strerror or exc}"}
        try:
            raccolta.imposta_destinazione(p)
        except OSError as exc:
            return {"ok": False, "errore": str(exc)}
        libreria = cartella_media() or ""
        diversa = os.path.normcase(os.path.abspath(p)) != os.path.normcase(os.path.abspath(libreria)) if libreria else True
        return {"ok": True, "chiede_libreria": diversa}

    def a_raccolta_libreria_segue(self, c):
        """La libreria usa la cartella di destinazione della Raccolta."""
        from core import raccolta
        dest = raccolta.destinazione_scelta()
        if not dest or not os.path.isdir(dest):
            return {"ok": False, "errore": "Scegli prima la cartella di destinazione."}
        impostazioni.imposta("cartella_media", dest)
        self.app.after(0, lambda: self.dati.arc().carica(forza=True))
        return {"ok": True}

    def a_raccolta_destinazione_predefinita(self, c):
        """Torna a usare la cartella della libreria come destinazione."""
        from core import raccolta
        try:
            raccolta.imposta_destinazione("")
        except OSError as exc:
            return {"ok": False, "errore": str(exc)}
        return {"ok": True}

    def a_raccolta_togli(self, c):
        from core import raccolta
        raccolta.togli_cartella(c.get("percorso"))
        return {"ok": True}

    def a_raccolta_modo(self, c):
        from core import raccolta
        raccolta.aggiungi_cartella(c.get("percorso"), "copia" if c.get("modo") == "copia" else "sposta")
        return {"ok": True}

    def a_raccolta_conferma_gruppo(self, c):
        """Una conferma per gli episodi mostrati insieme: ognuno resta legato alla proposta che hai visto."""
        from core import raccolta
        richieste = c.get("voci")
        if not isinstance(richieste, list) or not 1 <= len(richieste) <= 200 or not all(isinstance(r, dict) for r in richieste):
            return {"ok": False, "errore": "Proposta cambiata: aggiorna la lista e ricontrolla il file"}
        dest, voci = raccolta.destinazione(cartella_media()), []
        for r in richieste:
            v = self._voce_dubbia(r.get("sorgente"))
            if (not v or not r.get("revisione") or v.get("revisione") != r["revisione"] or v.get("sostituisce")
                    or v.get("tipo") != "episodio" or not raccolta.confermabile(v, dest)):
                return {"ok": False, "errore": "Proposta cambiata: aggiorna la lista e ricontrolla il file"}
            voci.append(v)
        if len({(v.get("serie"), v.get("stagione")) for v in voci}) != 1 or len({v["sorgente"] for v in voci}) != len(voci):
            return {"ok": False, "errore": "Proposta cambiata: aggiorna la lista e ricontrolla il file"}

        def sposta(log, dopo):
            fatti, errori, stop = [], [], getattr(self.app, "_chiusura", None)
            for v in voci:
                if stop is not None and stop.is_set():
                    break
                try:   # un file in uso non ferma gli altri: resta tra quelli da controllare
                    riusciti = raccolta.conferma(v, stop=stop, app=self.app, dopo=dopo, log=log)
                    fatti += riusciti
                    if not riusciti:
                        errori.append("il file non è stato spostato")
                except Exception as exc:
                    errori.append(str(exc))
            if errori and not fatti and not (stop is not None and stop.is_set()):
                raise RuntimeError(errori[0])
            if errori:
                log(f"{len(errori)} file restano da controllare: {errori[0]}")
            return fatti
        return self._raccogli(sposta, f"Sposto {len(voci)} file")

    def a_raccolta_conferma(self, c):
        from core import raccolta
        v = self._voce_dubbia(c.get("sorgente"))
        if not v:
            return {"ok": False, "errore": "Non c'è più"}
        if v.get("revisione") != c.get("revisione") or not raccolta.confermabile(v, raccolta.destinazione(cartella_media())):
            return {"ok": False, "errore": "Proposta cambiata: aggiorna la lista e ricontrolla il file"}

        def sposta(log, dopo):
            from core import attivita
            righe, stop = [], getattr(self.app, "_chiusura", None)

            def scrivi(testo):
                righe.append(str(testo).strip())
                log(testo)
            fatti = raccolta.conferma(v, stop=stop, app=self.app, dopo=dopo, log=scrivi)
            if not fatti and not (stop is not None and stop.is_set()):
                # «Niente di nuovo da portare» qui sembrerebbe un successo
                partito = bool(righe) and righe[0].startswith(("Sposto ", "Copio "))
                motivo = righe[-1] if len(righe) > partito else "il file non è stato spostato"
                errore = RuntimeError(motivo)
                if partito:
                    attivita.gia_segnalato(errore)   # la riga del trasferimento dice già perché
                raise errore
            return fatti
        return self._raccogli(sposta, "Sposto il file")

    def a_raccolta_sostituisci(self, c):
        """Solo dal PC e su conferma: la copia nuova prende il posto di quella in libreria, che va in quarantena."""
        from core import raccolta
        v = self._voce_dubbia(c.get("sorgente"))
        if (c.get("_remoto") or c.get("conferma") is not True or not v or not v.get("sostituisce")
                or not c.get("revisione") or v.get("revisione") != c["revisione"]):
            return {"ok": False, "errore": "Proposta cambiata: aggiorna la lista e ricontrolla il file"}

        def sostituisci(log, dopo):
            righe = []

            def scrivi(testo):
                righe.append(str(testo).strip())
                log(testo)
            stop = getattr(self.app, "_chiusura", None)
            fatti = raccolta.sostituisci(v, stop=stop, app=self.app, dopo=dopo, log=scrivi)
            if not fatti and not (stop is not None and stop.is_set()):
                raise RuntimeError(righe[-1] if righe else "la copia attuale è rimasta al suo posto")
            return fatti
        return self._raccogli(sostituisci, "Sostituisco il film")

    def a_doppioni(self, c):
        from core import qualita, raccolta
        dest = raccolta.destinazione(cartella_media())
        if c.get("_remoto") or not dest or not os.path.isdir(dest):
            return {"ok": False, "errore": "Scegli prima la cartella di destinazione (Raccolta › Cambia)."}

        def fn(log):
            self.doppioni = qualita.doppioni(dest, getattr(self.app, "_chiusura", None), log)
            return f"Film in più copie: {len(self.doppioni)}"
        return self._job("doppioni", "Cerco i film doppi", fn)

    def _gruppo_doppione(self, percorsi):
        return next((g for g in self.doppioni or [] if {x["percorso"] for x in g["copie"]} == set(percorsi)), None)

    def p_copie_film(self, q):
        """I file dello stesso film: quanti sono e, sul PC, in cosa cambiano dopo il confronto."""
        copie = [p for _, _, p in self.dati.copie_film((q.get("id") or [""])[0])]
        if len(copie) < 2:
            return {"n": len(copie)}
        if q.get("_remoto"):
            return {"n": len(copie), "remoto": True}
        gruppo = self._gruppo_doppione(copie)
        voci = []
        for p in copie:
            x = next((x for x in gruppo["copie"] if x["percorso"] == p), None) if gruppo else None
            try:
                dimensione = os.path.getsize(p)
            except OSError:
                dimensione = 0
            voci.append({"percorso": p, "nome": os.path.basename(p), "peso": gb(dimensione), "byte": dimensione,
                         "descrizione": x["descrizione"] if x else "", "motivi": x["motivi"] if x else [],
                         "superata": bool(x and x["superata_da"]), "identita": [str(n) for n in x["identita"] or []] if x else []})
        return {"n": len(copie), "copie": voci, "confrontato": bool(gruppo and "identici" in gruppo),
                "identici": bool(gruppo and gruppo.get("identici")), "in_corso": self.lavori.in_corso("doppioni")}

    def a_copie_film(self, c):
        """Confronta i file di un film: contenuto se pesano uguale, tracce se sono diversi. Legge soltanto."""
        from core import identificazioni, qualita
        if c.get("_remoto"):
            return {"ok": False, "errore": "Questa si fa dal PC."}
        copie = [p for _, _, p in self.dati.copie_film(c.get("film"))]
        if len(copie) < 2:
            return {"ok": False, "errore": "Di questo film c'è un file solo."}
        solo = {identificazioni.percorso_canonico(p) for p in copie}

        def fn(log):
            trovati = qualita.doppioni(cartella_media(), getattr(self.app, "_chiusura", None), log, solo=solo, contenuto=True)
            if not trovati:
                raise RuntimeError("Non riesco a leggere le due copie: riprova.")
            nuovi = {x["percorso"] for x in trovati[0]["copie"]}
            self.doppioni = [g for g in self.doppioni or [] if not nuovi & {x["percorso"] for x in g["copie"]}] + trovati[:1]
            return "I file sono identici" if trovati[0]["identici"] else "I file sono diversi"
        return self._job("doppioni", "Confronto le copie del film", fn)

    def a_doppione_togli(self, c):
        """Solo dal PC: una copia alla volta, esattamente quella mostrata, e solo se ne resta un'altra che funziona."""
        from core import coordinatore, qualita
        if c.get("_remoto") or c.get("conferma") is not True:
            return {"ok": False, "errore": "Questa si fa dal PC."}
        gruppo = next((g for g in self.doppioni or [] if any(x["percorso"] == c.get("percorso") for x in g["copie"])), None)
        copia = next((x for x in gruppo["copie"] if x["percorso"] == c["percorso"]), None) if gruppo else None
        if not copia or not copia["identita"] or [str(n) for n in copia["identita"]] != c.get("identita"):
            return {"ok": False, "errore": "La lista è cambiata: riprova"}

        def fn(log):
            stop = getattr(self.app, "_chiusura", None)
            with coordinatore.lavoro("Raccolta: doppione messo da parte", self.app, stop):
                qualita.togli_copia(copia, [x for x in gruppo["copie"] if x is not copia], self.app, stop)
            gruppo["copie"].remove(copia)
            self.doppioni = [g for g in self.doppioni if len(g["copie"]) > 1]
            self.app.after(0, lambda: self.dati.arc().carica())
            return f"Messo da parte: {os.path.basename(copia['percorso'])}"
        return self._job("doppioni", "Metto da parte un doppione", fn)

    def a_raccolta_ignora(self, c):
        from core import raccolta
        v = self._voce_dubbia(c.get("sorgente"))
        if not v or not c.get("revisione") or v.get("revisione") != c["revisione"] or not raccolta.ignora(v, verifica_revisione=True):
            return {"ok": False, "errore": "Proposta cambiata: aggiorna la lista e ricontrolla il file"}
        return {"ok": True}

    def a_raccolta_nome(self, c):
        from core import raccolta
        v = self._voce_dubbia(c.get("sorgente"))
        nome = str(c.get("nome") or "").strip()
        if not v or not nome or not c.get("revisione") or v.get("revisione") != c["revisione"]:
            return {"ok": False, "errore": "Proposta cambiata: aggiorna la lista e ricontrolla il file"}
        if not raccolta.rinomina_serie(v, nome, verifica_revisione=True):
            return {"ok": False, "errore": "Proposta cambiata: aggiorna la lista e ricontrolla il file"}
        return self.a_raccogli({})

    def a_raccolta_titolo(self, c):
        """«È questo»: il titolo scelto a mano, per un file o per gli episodi della stessa serie. Parte subito; si può annullare."""
        from core import lingua, raccolta, raccolta_scelte
        cambiata = {"ok": False, "errore": "Proposta cambiata: aggiorna la lista e ricontrolla il file"}
        richieste, tipo, ident = c.get("voci"), c.get("tipo"), c.get("id")
        if (not isinstance(richieste, list) or not 1 <= len(richieste) <= 200 or not all(isinstance(r, dict) for r in richieste)
                or tipo not in ("film", "serie") or type(ident) is not int or not 0 < ident <= 2_147_483_647 or tipo == "film" and len(richieste) != 1):
            return cambiata
        dest, voci = raccolta.destinazione(cartella_media()), []
        if not dest or not os.path.isdir(dest):
            return {"ok": False, "errore": "Scegli prima la cartella di destinazione (Raccolta › Cambia)."}
        for r in richieste:
            v, st, ep = self._voce_dubbia(r.get("sorgente")), r.get("stagione"), r.get("episodio")
            if not v or not r.get("revisione") or v.get("revisione") != r["revisione"]:
                return cambiata
            if tipo == "serie" and not (type(st) is int and type(ep) is int and 0 <= st <= 999 and 0 <= ep <= 9999):
                return {"ok": False, "errore": lingua.t("raccolta.what_numbers")}
            voci.append((v, st, ep))
        if len({v["sorgente"] for v, _, _ in voci}) != len(voci):
            return cambiata
        stop = getattr(self.app, "_chiusura", None)
        try:
            pronte = raccolta_scelte.scegli(voci, tipo, ident, dest, comunque=c.get("comunque") is True, app=self.app, stop=stop)
        except raccolta_scelte.Manca as exc:
            return {"ok": False, "manca": str(exc)}
        except (OSError, RuntimeError, ValueError) as exc:
            return {"ok": False, "errore": str(exc)}
        if not pronte:
            return {"ok": True, "ferma": True, "testo": lingua.t("raccolta.what_exists")}

        def sposta(log, dopo):
            fatti, errori = [], []
            for v, seguito in pronte:
                if stop is not None and stop.is_set():
                    break
                righe = []
                try:
                    riusciti = raccolta.conferma(v, stop=stop, app=self.app, dopo=dopo, log=lambda x, righe=righe: (righe.append(str(x).strip()), log(x)), seguito=seguito)
                    fatti += riusciti
                    if not riusciti:
                        errori.append(righe[-1] if righe else "il file non è stato spostato")
                except Exception as exc:
                    errori.append(str(exc))
            if errori and not fatti and not (stop is not None and stop.is_set()):
                raise RuntimeError(errori[0])
            if errori:
                log(f"{len(errori)} file restano da controllare: {errori[0]}")
            return fatti
        return self._raccogli(sposta, f"Sposto {len(pronte)} file" if len(pronte) > 1 else "Sposto il file")

    def a_raccolta_riguarda(self, c):
        """Un file lasciato stare torna fra quelli da guardare."""
        from core import raccolta_scelte
        if not raccolta_scelte.riguarda([c.get("sorgente")]):
            return {"ok": False, "errore": "La lista è cambiata: riprova"}
        self.a_raccogli({})
        return {"ok": True}

    def a_raccolta_annulla(self, c):
        from core import raccolta, profili
        contesto = profili.contesto_attivo()
        storico = list(reversed(raccolta.stato(strict=True)["storico"]))[:40]
        i = c.get("i")
        revisione = c.get("revisione")
        if (type(i) is not int or not 0 <= i < len(storico)
                or storico[i].get("nuovo") != c.get("nuovo")
                or not isinstance(revisione, str) or not re.fullmatch(r"[0-9a-f]{64}", revisione)
                or not hmac.compare_digest(_revisione_storico_raccolta(storico[i], contesto), revisione)
                or contesto != profili.contesto_attivo()):
            return {"ok": False, "errore": "La lista è cambiata: riprova"}
        try:
            nota = raccolta.annulla(storico[i], stop=getattr(self.app, "_chiusura", None), app=self.app)
        except OSError as exc:
            return {"ok": False, "errore": f"Non riesco a rimetterlo a posto: {exc}"}
        self.app.after(0, lambda: self.dati.arc().carica())
        return {"ok": True, **({"avviso": nota} if nota else {})}

    # ------------------------------------------------------------------ controllo file
    def _voci_controllo(self, percorsi):
        p = set(percorsi or [])
        return [x for x in self.controllo or [] if x["percorso"] in p]

    def _ricontrolla(self, voci):
        from core import controllo_file
        for x in voci:
            try:
                x["info"] = controllo_file.leggi(x["percorso"])
                x["problemi"] = controllo_file.valuta(x["info"], controllo_file.sottotitoli_esterni(x["percorso"]))
            except Exception:
                pass

    def a_controlla(self, c):
        from core import controllo_file
        if not cartella_media():
            return {"ok": False, "errore": "Scegli prima la cartella dei film"}

        def fn(log):
            r = controllo_file.controlla_cartella(cartella_media(), lambda i, n, nome: log(
                f"Controllo {i} di {n}: {nome}", i / n if n else None))
            self.controllo = r
            gravi = sum(1 for x in r if any(p["grave"] for p in x["problemi"]))
            return f"Controllati {len(r)} file: {gravi} da sistemare."
        return self._job("controllo", "Controllo i file", fn)

    def a_sistema_audio(self, c):
        from core import controllo_file
        voci = self._voci_controllo(c.get("percorsi"))

        def fn(log):
            fatti, errori = 0, []
            for i, x in enumerate(voci, 1):
                try:
                    nuovo = controllo_file.sistema_audio(
                        x["percorso"], log, lambda f, i=i, x=x: log(
                            f"Audio {i} di {len(voci)}: {os.path.basename(x['percorso'])} ({f:.0%})", f))
                    if nuovo:
                        x["percorso"] = nuovo
                        fatti += 1
                except Exception as exc:
                    errori.append(f"{os.path.basename(x['percorso'])}: {exc}")
            self._ricontrolla(voci)
            return f"Audio sistemato in {fatti} file." + (f" Non riusciti: {len(errori)} ({errori[0]})" if errori else "")
        return self._job("controllo", "Sistemo l'audio", fn)

    def _dove(self, x):
        from core import media, tmdb
        a = catalogo.analizza(x["rel"])
        dove = {}
        if a.get("tipo") == "episodio":
            dove = {"serie": a["serie"], "stagione": a["stagione"], "episodio": a["episodio"]}
            try:
                sc = media.scheda_serie(a["serie"], media._carica_cache())
                if sc and sc.get("stato_it") is not None:
                    dove["tmdb_id"] = sc.get("id")
            except Exception:
                pass
        elif a.get("tipo") == "film":
            dove = {"titolo": a.get("titolo"), "anno": a.get("anno")}
            if tmdb.attivo():
                try:
                    f = tmdb.cerca_film(a.get("titolo", ""), a.get("anno"))
                    if f:
                        dove["tmdb_id"] = f["id"]
                except RuntimeError:
                    pass
        return dove

    def a_sottotitoli(self, c):
        from core import sottotitoli
        if not sottotitoli.configurato():
            return {"ok": False, "errore": "account", "account": True}
        voci = self._voci_controllo(c.get("percorsi"))

        def fn(log):
            fatti, non_trovati, errore = 0, 0, None
            for i, x in enumerate(voci, 1):
                log(f"Sottotitoli {i} di {len(voci)}: {os.path.basename(x['percorso'])}", i / len(voci))
                try:
                    srt, _ = sottotitoli.scarica_migliore(x["percorso"], **self._dove(x))
                except RuntimeError as exc:
                    errore = str(exc)
                    if "download" in errore or "non validi" in errore:
                        break
                    continue
                if srt:
                    fatti += 1
                else:
                    non_trovati += 1
            self._ricontrolla(voci)
            testo = f"Sottotitoli italiani scaricati: {fatti}."
            if non_trovati:
                testo += f" Non trovati: {non_trovati}."
            if errore:
                testo += f" {errore}"
            return testo
        return self._job("controllo", "Scarico i sottotitoli", fn)

    def a_sincronizza_sub(self, c):
        from core import controllo_file, sincronia_sub
        ffmpeg = controllo_file._strumento("ffmpeg")
        if not ffmpeg:
            return {"ok": False, "errore": "Manca ffmpeg: reinstalla CineFresh."}
        coppie = []
        for radice, _, nomi in os.walk(cartella_media()):
            for n in nomi:
                if os.path.splitext(n)[1].lower() in catalogo.VIDEO:
                    v = os.path.join(radice, n)
                    for e in controllo_file.sottotitoli_esterni(v):
                        if e["lingua"] in controllo_file.LINGUA_ITA and e["percorso"].lower().endswith(".srt"):
                            coppie.append((v, e["percorso"]))
        if not coppie:
            return {"ok": False, "errore": "Non ci sono sottotitoli italiani esterni (.it.srt) nella libreria."}
        if not c.get("confermato"):
            return {"ok": False, "conferma": f"Controllo e riallineo {len(coppie)} sottotitoli italiani al parlato dei "
                                             "video (circa 20 secondi l'uno). Quelli già giusti restano come sono; degli "
                                             "altri tengo una copia .srt.bak."}

        def fn(log):
            spostati, giusti, dubbi = 0, 0, 0
            for i, (v, srt) in enumerate(coppie, 1):
                log(f"Sottotitoli {i} di {len(coppie)}: {os.path.basename(v)}", i / len(coppie))
                try:
                    esito = sincronia_sub.sincronizza(v, srt, ffmpeg)
                except Exception:
                    dubbi += 1
                    continue
                if esito.startswith("spostato"):
                    spostati += 1
                elif esito.startswith("già"):
                    giusti += 1
                else:
                    dubbi += 1
            return f"Sottotitoli: {spostati} riallineati, {giusti} già giusti, {dubbi} lasciati com'erano."
        return self._job("controllo", "Riallineo i sottotitoli", fn)

    def a_account_sottotitoli(self, c):
        from core import sottotitoli
        imp = impostazioni.carica()
        pw = str(c.get("password") or "").strip()
        try:
            if not pw and imp.get("os_password"):
                pw = sottotitoli._password()
                if not pw:
                    return {"ok": False, "errore": "Password salvata non leggibile. Inseriscila di nuovo."}
            sottotitoli.salva_account(str(c.get("chiave") or ""), str(c.get("utente") or ""), pw)
            sottotitoli.accedi(forza=True)
        except Exception as exc:
            return {"ok": False, "errore": str(exc)}
        return {"ok": True}

    # ------------------------------------------------------------------ cosa sta facendo
    def a_analizza_spazio(self, c):
        from core import analisi_spazio

        cartella = cartella_media()
        if not cartella or not os.path.isdir(cartella):
            return {"ok": False, "errore": "Scegli prima una cartella della libreria valida."}

        def fn(log):
            log("Analizzo lo spazio della libreria; non modifico né elimino file")
            risultato = analisi_spazio.analizza(
                cartella, avanzamento=lambda n: log(f"Analizzati {n} file"))
            self.analisi_spazio = risultato
            return f"Analizzati {risultato['file_analizzati']} file; spazio occupato {risultato['totale_byte']} byte."

        return self._job("analisi_spazio", "Analizzo lo spazio della libreria", fn)

    def a_disco(self, c):
        from core import attivita

        def fn(log):
            log("Guardo chi sta usando il disco")
            self.disco = attivita.chi_usa_il_disco()
            return "Fatto"
        return self._job("disco", "Guardo chi usa il disco", fn)

    # ------------------------------------------------------------------ TV e streaming
    def a_streaming_controlla(self, c):
        return {"ok": bool(self._controlla_streaming())}

    def _streaming_job(self, chiave, titolo, fn):
        def poi(_):
            self._controlla_streaming(silenzioso=True)
        return self._job("st_" + chiave, titolo, fn, poi)

    def a_risveglio_ok(self, c):
        impostazioni.imposta("risveglio_confermato", True)
        self._controlla_streaming()
        return {"ok": True}

    def a_risveglio(self, c):
        from core import pc
        scelta = c.get("da_spento")
        if scelta is not None and type(scelta) is not bool:
            raise ValueError("scelta non valida")

        def fn(log):
            sc = pc.scheda_di_rete()
            if not sc:
                raise RuntimeError("Non trovo una scheda di rete collegata col cavo.")
            log("Windows ti chiede la conferma come amministratore…")
            esito = pc.esegui_come_amministratore(pc.script_risveglio(sc.get("nome"), bool(impostazioni.carica().get("acceso_da_spento")) if scelta is None else scelta), timeout=120)
            self._scheda_torna = time.monotonic() + 40
            logging.info("risveglio dalla rete: %s", esito)
            if not re.search("wake=True|pm=ok", esito or ""):
                raise RuntimeError("Windows non ha attivato il risveglio su questa scheda.")
            if scelta is not None:
                if "spento=ok" not in esito:
                    raise RuntimeError("Questa scheda di rete non fa scegliere l'accensione da spento.")
                impostazioni.imposta("acceso_da_spento", scelta)
                return "Il PC si accende anche da spento." if scelta else "Il PC spento resta spento."
            return "Risveglio dalla rete attivo."
        return self._streaming_job("risveglio", "Attivo il risveglio", fn)

    def a_rete_privata(self, c):
        from core import pc

        def fn(log):
            log("Segno la rete di casa come privata… conferma la richiesta di Windows")
            esito = pc.esegui_come_amministratore(pc.script_rete_privata(), timeout=120)
            return "Rete di casa: privata" if "privata=" in (esito or "") else \
                "Non sono riuscito a cambiare il tipo di rete"
        return self._streaming_job("rete", "Rendo privata la rete", fn)

    def a_sblocca_sospensione(self, c):
        from core import pc

        def fn(log):
            log("Cerco chi blocca la sospensione… conferma la richiesta di Windows")
            esito = pc.esegui_come_amministratore(pc.script_blocchi_sospensione(), timeout=120)
            ignorati = [r.split("=", 1)[1] for r in (esito or "").splitlines() if r.startswith("ignorato=")]
            return ("Sistemato: Windows ora ignora " + ", ".join(ignorati) + ". Prova a sospendere il PC." if ignorati
                    else "Nessun programma blocca la sospensione adesso. Se le ventole restano accese, riprova "
                         "mentre succede.")
        return self._job("st_sospensione", "Cerco chi blocca la sospensione", fn)

    def a_anteprima(self, c):
        from core import media
        pc, titoli = cartella_media(), True
        if not pc or not os.path.isdir(pc):
            return {"ok": False, "errore": "Scegli prima la cartella del PC."}
        self.lavori._v.pop("anteprima", None)
        return self._job("anteprima", "Controllo i nomi online", lambda log: media.verifica_nomi(pc, titoli=titoli))

    def _salva_scelte(self, c):
        from core import media
        voci = self.lavori.risultato("anteprima") or []
        spunte = c.get("spunte") or {}
        nomi = c.get("nomi") or {}
        cor = catalogo.correzioni()
        for v in voci:
            spuntato = bool(spunte.get(v["rel"], v["stato"] == media.SICURO))
            o = v["originale"]
            cor["escludi"].discard(o)
            cor["conferma"].discard(o)
            if not spuntato:
                cor["escludi"].add(o)
            elif v["stato"] != media.SICURO or v["motivo"] == "confermato da te":
                cor["conferma"].add(o)
        for vecchio, nuovo in nomi.items():
            nuovo = str(nuovo).strip()
            if nuovo and nuovo != vecchio:
                cor["serie"][catalogo.chiave(vecchio)] = nuovo
                for v in voci:
                    if v.get("serie") == vecchio and spunte.get(v["rel"], v["stato"] == media.SICURO):
                        cor["conferma"].add(v["originale"])
                    sorgente = catalogo.analizza(v["originale"])
                    if v.get("serie") == vecchio and sorgente.get("serie"):
                        cor["serie"][catalogo.chiave(sorgente["serie"])] = nuovo
        catalogo.salva_correzioni(cor)

    def a_anteprima_salva(self, c):
        self._salva_scelte(c)
        return self.a_anteprima({})

    def a_anteprima_riordina(self, c):
        from core import media, sincronizza
        pc, titoli = cartella_media(), True
        self._salva_scelte(c)
        mappa = media.mappa_sicura(pc, list(sincronizza.elenco_locale(pc)), titoli)
        n = sum(1 for a, b in mappa.items() if a != b)
        if not n:
            return {"ok": False, "errore": "Niente da rinominare con le scelte attuali."}
        if not c.get("confermato"):
            return {"ok": False, "conferma": f"Rinomino e sposto {n} file (solo quelli spuntati) dentro {pc}. Potrai "
                                             "annullare con «Annulla il riordino del PC»."}
        try:
            catalogo.riordina_pc(pc, mappa, logging.info)
        except OSError as exc:
            return {"ok": False, "errore": f"Riordino non completato: {exc}"}
        return {"ok": True, "testo": f"Riordinati {n} file sul PC."}

    def a_anteprima_annulla_pc(self, c):
        try:
            catalogo.annulla_riordino(cartella_media(), logging.info)
        except (OSError, ValueError) as exc:
            return {"ok": False, "errore": f"Non riesco ad annullare: {exc}"}
        return {"ok": True}

    # ------------------------------------------------------------------ MyCinema sul telefono
    def _indirizzi_telefono(self):
        from core import pc
        porta = self.app.ui.PORTA_TELEFONO if getattr(self.app, "ui", None) else 47672
        out = []
        try:
            out.append({"dove": "A casa (Wi-Fi)", "url": f"http://{pc.ip_locale()}:{porta}"})
        except Exception:
            pass
        return out

    def p_telefono_web(self, q):
        from core import accendi_tv, aggiorna_tv, cavo
        imp = impostazioni.carica()
        attivo = bool(imp.get("web_telefono")) and bool(getattr(self.app, "ui", None) and self.app.ui.httpd_tel)
        if q.get("_remoto"):
            return {"attivo": attivo, "mac": self._mac_pc(), "ip": getattr(self, "_ip_cavo", "")}
        ui = getattr(self.app, "ui", None)
        return {"attivo": attivo, "pin": imp.get("web_pin") or "", "indirizzi": self._indirizzi_telefono() if attivo else [],
                "cavo": dict(cavo.stato(), attivo=cavo.attivo()),
                "tv": ui.tv.elenco() if ui else [], "accendi_tv": accendi_tv.elenco(), "app_vecchie": any(x["vecchia"] for x in aggiorna_tv.elenco()),
                "dispositivi": [{k: v for k, v in x.items() if k != "quando"} for x in self._dispositivi_collegati(imp)]}

    @staticmethod
    def _dispositivi_collegati(imp):
        """Chi può entrare, da quello usato più di recente: così un accesso vecchio o doppio si riconosce."""
        from core import aggiornamenti
        from core.versione import VERSIONE
        fuori = []
        for k, v in (imp.get("web_sessioni") or {}).items():
            if not isinstance(v, dict):
                continue
            try:   # la scadenza si sposta a ogni uso, una volta al giorno
                quando = float(v.get("scadenza") or 0) - (float(v.get("giorni") or 0) or 30) * 86400
            except (TypeError, ValueError):
                quando = 0
            app = re.match(r"MyCinema(Android|iOS)/(\S+)", str(v.get("nome") or ""))
            fuori.append({"id": k[:10], "tv": v.get("modo") == "tv", "nome": _descrivi_dispositivo(v.get("nome", ""), v.get("modo", "")),
                          "creato": v.get("creato", ""), "quando": quando, "usato": dt.date.fromtimestamp(quando).isoformat() if quando > 0 else "",
                          "app": app[1] if app else "", "versione": app[2] if app else "",
                          "vecchia": bool(app and aggiornamenti._piu_nuova(VERSIONE, app[2]))})
        return sorted(fuori, key=lambda x: -x["quando"])

    def p_app_collegate(self, q):
        """Le app su TV e telefoni, con la versione: si aggiornano tutte da un posto solo. Solo dal PC."""
        if q.get("_remoto"):
            return {"errore": "Questa si fa dal PC."}
        from core import aggiorna_tv
        telefoni, gia = [], set()
        for x in self._dispositivi_collegati(impostazioni.carica()):
            if x["app"] and x["nome"] not in gia:   # due accessi dallo stesso telefono: conta l'ultimo
                gia.add(x["nome"])
                telefoni.append({k: x[k] for k in ("nome", "app", "versione", "vecchia", "usato")})
        return {"tv": aggiorna_tv.elenco(), "in_corso": self.lavori.in_corso("aggiorna_tv"), "telefoni": telefoni}

    def p_telecomando(self, q):
        ui = getattr(self.app, "ui", None)
        return ui.telecomando((q.get("dispositivo") or [""])[0]) if ui else {"voci": []}

    def p_altri_telefoni(self, q):
        """Gli altri telefoni di casa, e quello che questo deve ancora scaricare perché l'ha chiesto un altro."""
        from core import altri_telefoni
        ident = (q.get("dispositivo") or [""])[0]
        return {"telefoni": altri_telefoni.elenco(ident), "per_me": altri_telefoni.per(ident)}

    def a_scarica_su(self, c):
        from core import altri_telefoni
        nomi = altri_telefoni.chiedi(c.get("telefoni"), c.get("voci"))
        return {"ok": bool(nomi), "nomi": nomi, **({} if nomi else {"errore": "Telefono non trovato: apri CineFresh su quel telefono e riprova."})}

    def a_scarichi_presi(self, c):
        from core import altri_telefoni
        return {"ok": altri_telefoni.presi(str(c.get("dispositivo") or ""), c.get("voci") or [])}

    def a_arresto(self, c):
        """Spegnere il PC o mandarlo a riposo da un telefono o dalla TV. Con qualcuno che guarda o una copia in corso prima lo dice."""
        from core import spegnimento, lingua
        scelta = c.get("scelta")
        if scelta == "annulla":
            ident = c.get("id_arresto")
            valido = "id_arresto" not in c or isinstance(ident, str) and bool(ident)
            ok = valido and spegnimento.annulla(ident)
            return {"ok": ok, **({} if ok else {"errore": lingua.t("shutdown.expired")})}
        if scelta not in ("spegni", "sospendi"):
            return {"ok": False, "errore": "azione sconosciuta"}
        # An existing warning can be cancelled without first confirming a different power action.
        corrente = spegnimento.in_corso()
        if corrente:
            return {"ok": False, "errore": lingua.t("shutdown.already_pending"), "arresto": corrente}
        motivi = [] if c.get("lo_stesso") is True else spegnimento.ostacoli(self.app)
        if motivi:
            return {"ok": False, "motivi": motivi}
        arresto = spegnimento.avvia(self.app, scelta, chiesto=True, stop=getattr(self.app, "_chiusura", None), dettagli=True)
        if not arresto:
            # There may already be an automatic warning. Let the caller explicitly cancel that exact warning.
            corrente = spegnimento.in_corso()
            return {"ok": False, "errore": lingua.t("shutdown.already_pending"), **({"arresto": corrente} if corrente else {})}
        return {"ok": True, "arresto": arresto}

    def a_telefono_tv(self, c):
        """Consente o rifiuta una TV che ha chiesto di collegarsi. Solo dal PC, davanti al codice."""
        ui = getattr(self.app, "ui", None)
        if c.get("_remoto") or not ui:
            return {"ok": False, "errore": "Questa si fa dal PC."}
        consenti = c.get("consenti") is True
        if not ui.tv.decidi(c.get("codice"), consenti, lambda nome: ui._nuova_sessione(nome, "tv", giorni=365)):
            return {"ok": False, "errore": "Il codice è scaduto: chiedine uno nuovo dalla TV."}
        return {"ok": True, "testo": "TV collegata." if consenti else "Richiesta rifiutata."}

    def a_aggiorna_tv(self, c):
        """L'app della TV Samsung alla versione di questo PC. Solo dal PC, con un clic."""
        from core import aggiorna_tv, lingua
        if c.get("_remoto"):
            return {"ok": False, "errore": "Questa si fa dal PC."}
        ident = str(c.get("id") or "")
        return self._job("aggiorna_tv", lingua.t("tv_app.titolo"), lambda log: aggiorna_tv.aggiorna(ident, log, getattr(self.app, "_chiusura", None)))

    def a_tv_accensione(self, c):
        """Il permesso di accendere la TV da qui, chiesto sullo schermo della TV. Solo dal PC, con un clic."""
        from core import accendi_tv, lingua
        if c.get("_remoto"):
            return {"ok": False, "errore": "Questa si fa dal PC."}
        ident = str(c.get("id") or "")
        if c.get("valore") is not True:
            accendi_tv.dimentica(ident)
            return {"ok": True}
        return self._job("tv_accensione", lingua.t("tv_accendi.titolo"), lambda log: accendi_tv.consenti(ident, log))

    def a_telefono_cavo(self, c):
        """Gli scaricamenti dell'app passano dal cavo quando il telefono è collegato. La prima volta servono i programmi di Google."""
        from core import android
        if c.get("_remoto"):
            return {"ok": False, "errore": "Questa si fa dal PC."}
        impostazioni.imposta("cavo_telefono", c.get("valore") is True)
        if c.get("valore") is not True or android.percorso_adb():
            return {"ok": True}
        return self._job("cavo", "Preparo il cavo del telefono", lambda log: android.scarica_adb(log, getattr(self.app, "_chiusura", None)) and "Cavo pronto.")

    def a_telefono_web(self, c):
        """Accende o spegne MyCinema sul telefono. La prima volta apre la porta nel firewall di Windows."""
        import random
        ui = getattr(self.app, "ui", None)
        if not ui:
            return {"ok": False, "errore": "La nuova grafica non è attiva"}
        if not c.get("valore"):
            impostazioni.imposta("web_telefono", False)
            ui.ferma_telefono()
            return {"ok": True, "testo": "CineFresh sul telefono spento."}
        if not impostazioni.carica().get("web_pin"):
            impostazioni.imposta("web_pin", f"{random.SystemRandom().randint(0, 999999):06d}")

        def fn(log):
            from core import pc
            if not impostazioni.carica().get("web_firewall"):
                log("Apro la porta per il telefono: conferma la richiesta di Windows")
                script = (f'$n = "MyCinema sul telefono"\n'
                          f'Remove-NetFirewallRule -DisplayName $n -ErrorAction SilentlyContinue\n'
                          f'New-NetFirewallRule -DisplayName $n -Direction Inbound -Action Allow -Protocol TCP '
                          f'-LocalPort {ui.PORTA_TELEFONO} -RemoteAddress LocalSubnet,100.64.0.0/10 -Profile Any | Out-Null\n'
                          f'Set-Content -Path $ESITO -Value "firewall=ok"\n')
                esito = pc.esegui_come_amministratore(script, timeout=120)
                if "firewall=ok" not in (esito or ""):
                    raise RuntimeError("Windows non ha aperto la porta")
                impostazioni.imposta("web_firewall", True)
            if not ui.avvia_telefono():
                raise RuntimeError("la porta 47672 è occupata da un altro programma")
            impostazioni.imposta("web_telefono", True)
            return "CineFresh sul telefono è acceso."
        return self._job("telefono_web", "Accendo CineFresh sul telefono", fn)

    def a_telefono_pin(self, c):
        import random
        impostazioni.imposta("web_pin", f"{random.SystemRandom().randint(0, 999999):06d}")
        return {"ok": True, "testo": "Nuovo PIN creato (i telefoni già collegati restano collegati)."}

    def a_telefono_togli(self, c):
        prefisso = str(c.get("id") or "-")
        impostazioni.aggiorna_sessioni_web(
            lambda sessioni: {k: v for k, v in sessioni.items() if not k.startswith(prefisso)}
        )
        return {"ok": True, "testo": "Dispositivo scollegato."}

    def _mac_pc(self):
        """MAC della scheda via cavo del PC, per far svegliare il PC dall'app Android (Wake on LAN).
        Letto in sottofondo (PowerShell è lento) e tenuto per un'ora; finché non c'è restituisce ""."""
        ora = time.time()
        cache = getattr(self, "_mac_cache", None)
        if cache and ora - cache[1] < 3600:
            return cache[0]
        if not getattr(self, "_mac_in_lettura", False):
            self._mac_in_lettura = True

            def leggi():
                mac = ""
                try:
                    from core import pc
                    sc = pc.scheda_di_rete() or {}
                    logging.info("risveglio dalla rete: dalla sospensione %s, da spento %s", {True: "attivo", False: "NON attivo"}.get(sc.get("sveglia_attiva"), "non so"), {"1": "attivo", "0": "no"}.get(str(sc.get("da_spento")), "non so"))
                    m = re.sub(r"[^0-9A-Fa-f]", "", str(sc.get("mac") or ""))
                    mac = ":".join(m[i:i + 2] for i in range(0, 12, 2)).upper() if len(m) == 12 else ""
                    self._ip_cavo = str(sc.get("ip") or "")   # l'iPhone può chiamare solo un indirizzo preciso: quello del cavo, non del Wi-Fi o di Tailscale
                except Exception:
                    logging.debug("MAC per il risveglio", exc_info=True)
                self._mac_cache = (mac, time.time())
                self._mac_in_lettura = False
            threading.Thread(target=leggi, daemon=True, name="mac-risveglio").start()
        return cache[0] if cache else ""

    def a_telefono_link(self, c):
        from core import notifiche_tel
        ind = self._indirizzi_telefono()
        if not ind:
            return {"ok": False, "errore": "Accendi prima CineFresh sul telefono."}
        if not notifiche_tel.attive():
            return {"ok": False, "errore": "Servono le notifiche sul telefono (ntfy) accese."}
        # niente PIN nella notifica: i canali ntfy li può leggere chiunque ne conosca il nome
        ok = notifiche_tel.invia("Apri CineFresh sul telefono", "Tocca qui per aprirlo. Il PIN lo trovi sul PC "
                                 "in Impostazioni › Telefono e TV.\n" +
                                 "\n".join(f"{x['dove']}: {x['url']}" for x in ind), click=ind[0]["url"], attendi=True)
        return {"ok": bool(ok), "testo": "Link mandato: tocca la notifica sul telefono." if ok else "Invio non riuscito."}

    # ------------------------------------------------------------------ impostazioni
    def a_libreria_riprova(self, c):
        """Riprova a leggere la libreria dopo un errore."""
        a = self.dati.arc()
        a.errore = ""
        a.ultimo_tentativo = 0
        self.app.after(0, a.carica)
        return {"ok": True}

    def p_inizio(self, q):
        """I passi della configurazione iniziale. Dal telefono si legge soltanto."""
        from core import raccolta, tmdb
        if q.get("_remoto"):
            return {"remoto": True}
        cartella = cartella_media()
        a = self.dati.arc()
        return {"cartella": cartella, "cartella_ok": bool(cartella) and os.path.isdir(cartella),
                "libreria": {"pronta": a.analisi is not None, "errore": a.errore or "",
                             "serie": len(a.analisi or []), "film": len(self.dati.film_uniti())},
                "tmdb": tmdb.attivo(),
                "raccolta": len(raccolta.cartelle()), "impianto": impostazioni.carica().get("impianto") or "",
                "telefono": bool(impostazioni.carica().get("web_telefono"))}

    def a_cartella_media(self, c):
        p = scegli_cartella(self.app, "Cartella dei film e delle serie")
        if not p:
            return {"ok": False}
        impostazioni.imposta("cartella_media", p)
        self.app.after(0, lambda: self.dati.arc().carica(forza=True))
        return {"ok": True, "percorso": p}

    def a_tmdb(self, c):
        from core import tmdb
        k = str(c.get("chiave") or "").strip()
        if k and not tmdb.prova_chiave(k):
            return {"ok": False, "errore": "La chiave non funziona: controlla di averla copiata tutta."}
        impostazioni.imposta("tmdb_chiave", k)
        impostazioni.imposta("nomi_italiani", bool(c.get("italiano", True)))
        a = self.dati.arc()

        def ricarica():
            a.analisi = None
            a.carica(forza=True)
        self.app.after(0, ricarica)
        self.lavori._v.pop("consigli", None)
        return {"ok": True, "testo": "Chiave salvata: ora tutto in italiano." if k else "Chiave tolta."}

    def a_avvio(self, c):
        from core import sfondo
        try:
            sfondo.imposta_avvio(bool(c.get("valore")))
        except Exception as exc:
            return {"ok": False, "errore": f"Non riesco a cambiarlo: {exc}"}
        return {"ok": True}

    def a_prova_ntfy(self, c):
        from core import notifiche_tel
        try:
            ok = notifiche_tel.invia("CineFresh", "Prova: le notifiche arrivano anche qui 🎬", sempre=True, attendi=True)
        except Exception as exc:
            return {"ok": False, "errore": f"Invio non riuscito: {exc}"}
        return {"ok": bool(ok), "testo": "Notifica di prova inviata: controlla il telefono." if ok else
                "Invio non riuscito."}

    @staticmethod
    def _agg_breve(info):
        return {"versione": info["versione"], "dimensione": gb(info["dimensione"]) if info.get("dimensione") else "",
                "novita": (info.get("novita") or "Miglioramenti e correzioni.")}

    def p_aggiornamento(self, q):
        from core.versione import VERSIONE
        return {"attuale": VERSIONE, "aggiornamento": self._agg_breve(self.agg_info) if self.agg_info else None,
                "in_corso": self.lavori.in_corso("aggiornamento")}

    def a_aggiornamenti(self, c):
        """Controllo a mano: c'è una versione nuova? Se no, le novità di quella che hai."""
        from core import aggiornamenti
        from core.versione import VERSIONE
        if not aggiornamenti.repo():
            return {"ok": False, "errore": "Manca il repository degli aggiornamenti."}
        try:
            info = aggiornamenti.controlla()
        except aggiornamenti.ControlloNonDisponibile as exc:
            return {"ok": False, "errore": str(exc)}
        except Exception:
            logging.exception("controllo aggiornamenti")
            from core import lingua
            return {"ok": False, "errore": lingua.t("updates.check_failed")}
        if info:
            self.agg_info = info
            return {"ok": True, "aggiornamento": self._agg_breve(info), "attuale": VERSIONE}
        try:
            novita = aggiornamenti.novita_versione()
        except Exception:
            novita = ""
        return {"ok": True, "aggiornamento": None, "attuale": VERSIONE, "novita": novita}

    def a_installa_aggiornamento(self, c):
        from core import aggiornamenti
        info = self.agg_info
        if not info:
            return {"ok": False, "errore": "Nessun aggiornamento da installare"}

        def fn(log):
            cmd = aggiornamenti.installa(info, lambda f: log(f"Scarico la versione {info['versione']}… {f:.0%}", f),
                                         log=log)
            log("Installo e riavvio CineFresh…")
            # Dopo prima_di_aggiornare() il programma è «in chiusura» e app.after ignora i nuovi comandi:
            # _avvia_aggiornamento usa il vero after di Tk (altrimenti MyCinema si chiudeva senza installare).
            avvia = getattr(self.app, "_avvia_aggiornamento", None)
            if avvia is not None:
                self.app.after(0, lambda: avvia(cmd))
            else:
                self.app.after(0, lambda: aggiornamenti.programma_avvio(
                    self.app, cmd, self.app.prima_di_aggiornare, lambda ms, f: self.app.after(ms, f)))
            return "Installo e riavvio CineFresh…"
        return self._job("aggiornamento", f"Aggiorno alla {info['versione']}", fn)

    # ------------------------------------------------------------------ profili
    def _riavvio_compatibile(self):
        ui = getattr(self.app, "ui", None)
        player = getattr(ui, "_player", None)
        return (not getattr(self.app, "guardando", False) and
                not (player and player.in_uso()) and
                not any(l["attivo"] for l in self.lavori.elenco()))

    def a_riavvia_mycinema(self, c):
        from core import lingua
        errore = lingua.t("settings.restart_busy")
        with self.lavori._blocco:
            if getattr(self, "_riavvio_richiesto", False) or not self._riavvio_compatibile():
                return {"ok": False, "errore": errore}
            self._riavvio_richiesto = True
        def annullato():
            self._riavvio_richiesto = False
            self.app.notifica("CineFresh", errore)
        self._riavvia_dopo(lambda: None, "riavvio CineFresh",
                           consenti=self._riavvio_compatibile, annullato=annullato)
        return {"ok": True, "testo": lingua.t("settings.restart_requested")}

    def _riavvia_dopo(self, prepara, descrizione, consenti=None, annullato=None):
        """Ferma i lavori, esegue prepara() e riapre MyCinema (dall'avviatore se c'è). Se prepara() fallisce,
        riapre comunque: nessun dato è stato cambiato a metà (le funzioni dei profili sono reversibili)."""
        from core import aggiornamenti, sfondo

        def esegui():
            if consenti is not None and not consenti():
                if annullato:
                    annullato()
                return
            if self.app.prima_di_aggiornare() is False:
                logging.error("%s annullato: i lavori non si sono fermati in sicurezza.", descrizione)
                if annullato:
                    annullato()
                return
            try:
                prepara()
                esito = {"ok": True, "testo": f"{descrizione[:1].upper()}{descrizione[1:]}: fatto."}
            except Exception as exc:
                logging.exception("%s non riuscito", descrizione)
                esito = {"ok": False, "testo": f"{descrizione[:1].upper()}{descrizione[1:]} non riuscito: {exc}"}
            try:   # lo mostro al prossimo avvio, nella Home
                impostazioni.imposta("esito_riavvio", esito)
            except Exception:
                logging.exception("esito da mostrare al riavvio")
            launcher = sfondo.percorso_launcher() if getattr(sys, "frozen", False) else None
            if launcher:
                cmd = [launcher]
            elif getattr(sys, "frozen", False):
                cmd = [sys.executable]
            else:
                cmd = [sys.executable, os.path.abspath(sys.argv[0])]
            aggiornamenti.avvia_e_chiudi(cmd)
        self.app.after(500, esegui)

    def a_esito_riavvio_letto(self, c):
        impostazioni.imposta("esito_riavvio", None)
        return {"ok": True}

    def a_profilo_crea(self, c):
        from core import profili
        try:
            voce = profili.crea(str(c.get("nome") or ""))
        except ValueError as exc:
            return {"ok": False, "errore": str(exc)}
        return {"ok": True, "testo": f"Profilo «{voce['nome']}» pronto"}

    def a_profilo_elimina(self, c):
        from core import profili
        try:
            voce = profili.elimina(str(c.get("id") or ""))
        except ValueError as exc:
            return {"ok": False, "errore": str(exc)}
        except (OSError, RuntimeError):
            logging.exception("eliminazione di un profilo")
            return {"ok": False, "errore": "Il profilo non è stato eliminato. Riprova tra poco."}
        return {"ok": True, "testo": f"Profilo «{voce['nome']}» eliminato"}

    def a_profilo_attiva(self, c):
        from core import profili
        scelto = str(c.get("id") or "")
        if scelto not in {v["id"] for v in profili.elenco()}:
            return {"ok": False, "errore": "Profilo non trovato."}
        if scelto == profili.id_attivo():
            return {"ok": True}
        self._riavvia_dopo(lambda: profili.imposta_attivo(scelto), "cambio profilo")
        return {"ok": True}

    def a_profilo_migra(self, c):
        from core import backup, percorsi_profili, profili
        attivo = profili.attivo()
        if attivo["id"] != "principale" or attivo.get("dati_migrati", False):
            return {"ok": False, "errore": "Non c'è niente da spostare."}
        if not backup.destinazione():
            return {"ok": False, "errore": "Prima scegli dove salvare i backup (Impostazioni › Backup)."}
        self._riavvia_dopo(percorsi_profili.migra_principale, "spostamento degli archivi nel profilo")
        return {"ok": True}

    def a_backup_ripristina_profilo(self, c):
        from core import backup, profili
        nome, pid = str(c.get("nome") or ""), str(c.get("profilo") or "")
        if nome not in backup.elenco() or pid not in {v["id"] for v in profili.elenco()}:
            return {"ok": False, "errore": "Backup o profilo non trovato"}
        self._riavvia_dopo(lambda: backup.ripristina_profilo(nome, pid), "ripristino di un profilo")
        return {"ok": True}

    def a_torna_indietro(self, c):
        """Torna alla versione precedente (e, se chiesto, ai dati di prima della beta), poi riapre MyCinema.
        Come per gli aggiornamenti: prima si fermano tutti i lavori, poi si tocca qualcosa, poi si esce senza
        salvare altro (os._exit), così i dati ripristinati non vengono sovrascritti."""
        from core import aggiornamenti, rollback
        con_dati = bool(c.get("con_dati"))
        st = rollback.stato()
        if not st["disponibile"]:
            return {"ok": False, "errore": st["motivo"]}
        if con_dati and not st.get("backup"):
            return {"ok": False, "errore": "Non trovo il backup fatto prima di installare questa versione."}

        def esegui():
            if self.app.prima_di_aggiornare() is False:
                logging.error("Ritorno annullato: i lavori non si sono fermati in sicurezza.")
                return
            try:
                cmd = rollback.torna_indietro(con_dati, logging.info)
            except Exception:
                # niente è stato cambiato in modo irreversibile (il ripristino dei dati è reversibile):
                # riapro la versione attuale tramite l'avviatore
                logging.exception("Ritorno alla versione precedente non riuscito")
                cmd = [os.path.join(st["radice"], "MyCinemaLauncher.exe")]
            aggiornamenti.avvia_e_chiudi(cmd)

        def fn(log):
            log("Fermo i lavori in corso e torno alla versione precedente…")
            self.app.after(500, esegui)
            return f"Torno alla versione {st['precedente']}: CineFresh si riapre da solo"
        return self._job("ritorno", f"Torno alla versione {st['precedente']}", fn)

    def a_verifica_storico(self, c):
        from core import visti, lingua
        if c.get("_remoto") or c.get("conferma") is not True:
            return {"ok": False, "errore": lingua.t("settings.history_review_error")}
        revisione, contesto = c.get("revisione"), c.get("contesto")
        if type(revisione) is not int or not isinstance(contesto, list) or len(contesto) != 2:
            return {"ok": False, "errore": lingua.t("settings.history_review_error")}
        try:
            if "scelta" in c:
                visti.decidi_conflitto(c["scelta"], revisione=revisione, contesto=tuple(contesto))
            else:
                visti.risolvi_conflitto_inventario(conferma=True, revisione=revisione, contesto=tuple(contesto))
        except (OSError, ValueError, RuntimeError, TypeError):
            return {"ok": False, "errore": lingua.t("settings.history_review_error")}
        archivio = getattr(self.app, "archivio_media", None)
        if archivio is not None:
            archivio.aggiorna_visti()
        return {"ok": True}

    def a_recupero_storico_anteprima(self, c):
        """Local owner only; never use catalogue coordinates or metadata supplied by the browser."""
        from core import lingua, profili, tmdb, visti
        errore = {"ok": False, "errore": lingua.t("settings.history_recovery_error")}
        if c.get("_remoto"):
            return errore
        self._recupero_storico = None
        titolo, anno = c.get("titolo"), c.get("anno")
        st, dal, al = c.get("stagione"), c.get("dal"), c.get("al")
        if (not isinstance(titolo, str) or not 1 <= len(titolo.strip()) <= 160
                or catalogo.anno_serie(titolo.strip()) or not isinstance(anno, str)
                or not re.fullmatch(r"(?:19[3-9]|20[0-4])\d", anno)
                or any(type(n) is not int for n in (st, dal, al))
                or not 1 <= st <= 500 or not 1 <= dal <= al <= 10000 or al - dal >= 500):
            return errore
        nome = f"{titolo.strip()} ({anno})"
        eps = [(st, n) for n in range(dal, al + 1)]
        contesto = profili.contesto_attivo()
        try:
            if not tmdb.attivo():
                return errore
            sid = tmdb.cerca_serie(nome)
            if not sid:
                return errore
            scheda = tmdb.scheda_serie(nome, id_tmdb=sid, episodi_richiesti={st: set(range(dal, al + 1))})
            if contesto != profili.contesto_attivo():
                return errore
            piano = visti.anteprima_recupero_edizione(nome, sid, scheda, eps)
            if piano["contesto"] != list(contesto):
                return errore
        except (OSError, ValueError, RuntimeError, TypeError, KeyError):
            return errore
        token = secrets.token_hex(24)
        self._recupero_storico = (token, time.monotonic() + 600, nome, sid, eps, piano)
        return {"ok": True, "token": token, "nome": nome, "tmdb": sid,
                "titolo_catalogo": scheda.get("name") or nome,
                **{k: piano[k] for k in ("da_aggiungere", "gia_visti", "reset_da_rispettare")}}

    def a_recupero_storico_conferma(self, c):
        from core import lingua, profili, tmdb, visti
        errore = {"ok": False, "errore": lingua.t("settings.history_recovery_error")}
        attesa = getattr(self, "_recupero_storico", None)
        if c.get("_remoto") or c.get("conferma") is not True or not attesa:
            return errore
        token, scadenza, nome, sid, eps, piano = attesa
        if c.get("token") != token or time.monotonic() > scadenza:
            return errore
        self._recupero_storico = None  # Single-use token; on any failure require a new preview.
        try:
            if list(profili.contesto_attivo()) != piano["contesto"] or not tmdb.attivo():
                return errore
            # Revalidate the actual catalogue, never the client's copy of the preview.
            if tmdb.cerca_serie(nome) != sid:
                return errore
            richiesti = {}
            for st, ep in eps:
                richiesti.setdefault(st, set()).add(ep)
            scheda = tmdb.scheda_serie(nome, id_tmdb=sid, episodi_richiesti=richiesti)
            if time.monotonic() > scadenza:
                return errore
            aggiunti = visti.applica_recupero_edizione(nome, sid, scheda, eps, piano, conferma=True)
        except (OSError, ValueError, RuntimeError, TypeError, KeyError):
            return errore
        archivio = getattr(self.app, "archivio_media", None)
        if archivio is not None:
            try:
                archivio.aggiorna_visti()
            except Exception:
                logging.exception("Aggiornamento dopo recupero storico")
        return {"ok": True, "aggiunti": aggiunti}

    @staticmethod
    def _giorni_rimasti(voce):
        from core import pulizia_visti
        return pulizia_visti.giorni_rimasti(voce, pulizia_visti.giorni_quarantena())

    def _quarantena_web(self, voce):
        """Voce mostrata: identità come testo, perché JavaScript arrotonda gli interi oltre 2^53."""
        verificata = voce.get("verificata") is True
        return {"cartella": voce["cartella"], "verificata": verificata,
                "origine": voce["origine"] if verificata else "",
                "peso": gb(voce["dimensione"]) if verificata else "",
                "identita": [str(x) for x in voce["identita"]] if verificata else [],
                "giorni": self._giorni_rimasti(voce)}

    def a_quarantena_elenco(self, c):
        """Solo dal PC: contiene percorsi locali e precede operazioni distruttive."""
        from core import pulizia_visti
        if c.get("_remoto"):
            return {"ok": False, "errore": "Questa si fa dal PC."}
        radice = cartella_media()
        if radice:
            pulizia_visti.raccogli_quarantena(radice)
        voci = pulizia_visti.inventario_quarantena_windows(radice) if radice else []
        return {"ok": True, "voci": [self._quarantena_web(v) for v in voci],
                "totale": gb(sum(v.get("dimensione", 0) for v in voci if v.get("verificata") is True))}

    def a_quarantena_voce(self, c):
        """Ripristina o elimina una sola voce, esattamente quella mostrata e confermata."""
        from core import lingua, pulizia_visti
        if c.get("_remoto"):
            return {"ok": False, "errore": "Questa si fa dal PC."}
        rifiuto = {"ok": False, "errore": lingua.t("settings.quarantine_error")}
        operazione, radice = c.get("operazione"), cartella_media()
        if c.get("conferma") is not True or operazione not in ("ripristina", "elimina") or not radice:
            return rifiuto
        try:
            # La cartella ricevuta serve solo a scegliere una voce dell'inventario appena riletto.
            voce = next((v for v in pulizia_visti.inventario_quarantena_windows(radice)
                         if v.get("verificata") is True and v["cartella"] == c.get("cartella")), None)
            if voce is None:
                return rifiuto
            mostrata = self._quarantena_web(voce)
            if mostrata["origine"] != c.get("origine") or mostrata["identita"] != c.get("identita"):
                return rifiuto
            attesa = (voce["origine"], voce["identita"])
            if operazione == "elimina":
                liberati = pulizia_visti.svuota_voce_quarantena_windows(voce["cartella"], conferma=True, attesa=attesa)
                return {"ok": True, "liberati": gb(liberati)}
            pulizia_visti.ripristina_e_tieni(voce)
            return {"ok": True}
        except (OSError, ValueError, TypeError, KeyError):
            logging.exception("Quarantena: operazione rifiutata")
            return rifiuto

    def a_quarantena_svuota(self, c):
        """Elimina insieme le voci mostrate e confermate: quello che è arrivato o cambiato dopo resta."""
        from core import lingua, pulizia_visti
        if c.get("_remoto"):
            return {"ok": False, "errore": "Questa si fa dal PC."}
        radice, chieste = cartella_media(), c.get("voci")
        if c.get("conferma") is not True or not isinstance(chieste, list) or not chieste or not radice:
            return {"ok": False, "errore": lingua.t("settings.quarantine_error")}
        chieste = {v.get("cartella"): (v.get("origine"), v.get("identita")) for v in chieste if isinstance(v, dict)}
        liberati = eliminati = 0
        for voce in pulizia_visti.inventario_quarantena_windows(radice):
            mostrata = self._quarantena_web(voce)
            if not mostrata["verificata"] or chieste.get(voce["cartella"]) != (mostrata["origine"], mostrata["identita"]):
                continue
            try:
                liberati += pulizia_visti.svuota_voce_quarantena_windows(voce["cartella"], conferma=True, attesa=(voce["origine"], voce["identita"]))
                eliminati += 1
            except (OSError, ValueError, TypeError, KeyError):
                logging.exception("Quarantena: una voce non è stata eliminata")
        return {"ok": True, "liberati": gb(liberati), "eliminati": eliminati, "rimasti": len(chieste) - eliminati}

    def a_backup_ora(self, c):
        from core import attivita, backup, coordinatore

        def fn(log):
            stop = getattr(self.app, "_chiusura", None)
            with coordinatore.lavoro("Backup di CineFresh", self.app, stop, manuale=True) as i:
                def progresso(f, testo):
                    if coordinatore.limite_backup(self.app):
                        testo += " · piano, per non disturbare la visione"
                    attivita.dettaglio(i, testo, f)
                    log(f"Copio: {testo}", f)
                cart = backup.fai(log, stop=stop, avanzamento=progresso,
                                  limite=lambda: coordinatore.limite_backup(self.app))
            return f"Backup fatto: {cart}"
        return self._job("backup", "Faccio il backup", fn)

    def a_backup_cartella(self, c):
        p = scegli_cartella(self.app, "Dove salvo il backup? (meglio un disco diverso da C:)")
        if p:
            impostazioni.imposta("backup_cartella", p)
        return {"ok": bool(p)}

    def a_backup_ripristina(self, c):
        from core import backup
        nome = str(c.get("nome") or "")
        if nome not in backup.elenco():
            return {"ok": False, "errore": "Backup non trovato"}
        try:
            backup.ripristina_mycinema(nome)
        except Exception as exc:
            return {"ok": False, "errore": f"Ripristino non riuscito: {exc}"}
        self.app.after(1500, self.app.esci)
        return {"ok": True}
