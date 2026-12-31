"""I sottotitoli delle sole scene in lingua straniera restano finché resta la scena che traducono.

Un cartello, una lettera o una battuta spariscono dallo schermo prima che si sia finito di leggere, mentre l'inquadratura è
ancora quella. Per ogni riga si cerca il primo cambio di inquadratura dopo la sua fine: solo in quei pochi secondi, una volta
sola per film, con priorità bassa. Il video e i sottotitoli non si toccano."""
import logging
import re
import subprocess

from core import controllo_file, diretto, esterni, peso

VERSIONE = 1
OLTRE = 6.0          # secondi al massimo dopo la fine della riga
RIGHE = 300          # di più non sono scene in lingua straniera: sono sottotitoli completi
ERRORI = 3           # dopo tre letture non riuscite il film si lascia com'è
_parziali = {}       # {(film, firma, traccia, riga): fine}: chi viene interrotto riprende, non ricomincia
_errori = {}         # {(film, firma): letture non riuscite}
CAMBIO = .3          # quanto deve cambiare l'immagine


def tracce(percorso, info):
    """Le tracce di soli dialoghi stranieri: numeri dentro il file, «e0», «e1»… per i file accanto."""
    dentro = []
    for a in info.get("audio") or []:
        s = diretto.sottotitolo_forzato(info, a)
        if s and s["indice"] not in dentro and s["codec"] not in controllo_file.SUB_GRAFICI:
            dentro.append(s["indice"])
    return dentro + [f"e{x['n']}" for x in esterni.elenco(percorso) if x["forzati"]]


class AnalisiFallita(OSError):
    """FFmpeg è partito e ha finito con un errore."""


def _leggi(comando, stop, ritmo=None):
    """The output of a paced child; None on cancellation."""
    from core import coordinatore
    if stop is not None and stop.is_set():
        return None
    if ritmo is not None:
        comando = ritmo.comando(comando)
    p = subprocess.Popen(comando, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", creationflags=peso._BASSA)
    try:
        with coordinatore.sorveglia_analisi(p, stop, ritmo):
            righe = p.stdout.read().split("\n")
            p.wait()
            if stop is not None and stop.is_set():
                return None
            if p.returncode and ritmo is not None:
                raise AnalisiFallita("analisi multimediale non riuscita")
            return righe
    finally:
        p.stdout.close()


def righe(percorso, traccia, stop=None, ritmo=None):
    """[(da, a)] di una traccia; None se fermato."""
    if str(traccia).startswith("e"):
        x = next((x for x in esterni.elenco(percorso) if f"e{x['n']}" == traccia), None)
        return [(da, a) for da, a, _ in esterni.battute(x["percorso"])] if x else []
    out = _leggi([controllo_file._strumento("ffprobe"), "-v", "error", "-select_streams", str(traccia), "-show_entries", "packet=pts_time,duration_time", "-of", "csv=p=0", percorso], stop, ritmo)
    if out is None:
        return None
    tempi = []
    for r in out:
        try:
            da, lungo = (float(x) for x in r.strip().split(",")[:2])
        except ValueError:
            continue
        if lungo > 0:
            tempi.append((da, da + lungo))
    return sorted(tempi)


def cambio(percorso, da, fino, stop=None, ritmo=None):
    """Quando cambia l'inquadratura tra [da] e [fino]; None se non cambia."""
    out = _leggi([controllo_file._strumento("ffmpeg"), "-v", "info", "-nostdin", "-nostats", "-threads", "2", "-filter_threads", "1", "-ss", f"{da:.3f}", "-t", f"{fino - da:.3f}", "-i", percorso, "-map", "0:v:0", "-an", "-sn",
                  "-vf", f"scale=320:-2,select='gt(scene,{CAMBIO})',showinfo", "-frames:v", "1", "-f", "null", "-"], stop, ritmo)
    m = next((m for r in out or [] if (m := re.search(r"pts_time:\s*([\d.]+)", r))), None)
    return da + float(m[1]) if m else None


def cerca(percorso, info, stop=None, ritmo=None):
    """{traccia: [[da, a, nuova fine]]} solo per le righe da allungare; None se fermato a metà."""
    if stop is not None and stop.is_set():
        return None
    fuori, film = {}, (peso._chiave(percorso), str(peso._firma(percorso)))
    for t in tracce(percorso, info):
        tempi = righe(percorso, t, stop, ritmo)
        if tempi is None:
            return None
        if not tempi or len(tempi) > RIGHE:
            continue
        lunghe = []
        for n, (da, a) in enumerate(tempi):
            limite = min(a + OLTRE, tempi[n + 1][0] - .05 if n + 1 < len(tempi) else a + OLTRE)
            if limite - a < .3:
                continue
            segno = (*film, str(t), n)
            if segno not in _parziali:
                quando = cambio(percorso, a, limite, stop, ritmo)
                if stop is not None and stop.is_set():
                    return None
                _parziali[segno] = quando
            quando = _parziali[segno]
            if quando and quando - .04 > a:
                lunghe.append([round(da, 2), round(a, 2), round(quando - .04, 2)])
        if lunghe:
            fuori[str(t)] = lunghe
    return fuori


def noti(percorso, traccia=None):
    """Le righe da allungare di una traccia (o di tutte insieme); vuoto se non si sa ancora."""
    try:
        with peso._blocco:
            v = peso._registro()["cartelli"].get(peso._chiave(percorso))
        if not v or v.get("firma") != peso._firma(percorso):
            return []
    except OSError:
        return []
    return v["tracce"].get(str(traccia), []) if traccia is not None else sorted(x for t in v["tracce"].values() for x in t)


def _fatto(p):
    with peso._blocco:
        v = peso._registro()["cartelli"].get(peso._chiave(p))
    return bool(v) and v.get("versione") == VERSIONE and v.get("firma") == peso._firma(p)


def da_fare(percorsi):
    """C'è almeno un film da guardare."""
    for p in percorsi:
        try:
            if not _fatto(p):
                return True
        except OSError:
            continue
    return False


def lavora(percorsi, stop=None, avanti=None, avanzamento=None, ritmo=None):
    """Un film alla volta, finché avanti() dice di sì."""
    for p in percorsi:
        if stop is not None and stop.is_set() or avanti is not None and not avanti():
            return
        try:
            firma = peso._firma(p)
            if _fatto(p):
                continue
            info = controllo_file.leggi(p)
            if avanzamento and tracce(p, info):
                avanzamento(p)
            try:
                esito = cerca(p, info, stop, ritmo)
            except AnalisiFallita:
                chi = (peso._chiave(p), str(firma))
                _errori[chi] = _errori.get(chi, 0) + 1
                if _errori[chi] < ERRORI:
                    raise
                esito = {}
            if esito is None or peso._firma(p) != firma:
                continue
        except OSError:
            continue
        except Exception as exc:
            if stop is not None and stop.is_set():
                return
            logging.info("cartelli: file non letto (%s)", type(exc).__name__)
            esito = {}
        if stop is not None and stop.is_set():
            return
        with peso._blocco:
            peso._registro()["cartelli"][peso._chiave(p)] = {"firma": firma, "versione": VERSIONE, "tracce": esito}
            peso._salva()
        for segno in [s for s in _parziali if s[0] == peso._chiave(p)]:
            del _parziali[segno]


def allunga(battute, lunghe):
    """[(da, a, testo)] → le stesse; quelle di una scena che continua restano fino al cambio."""
    if not lunghe:
        return battute
    return [(da, max([a, *(fine for x, y, fine in lunghe if abs(x - da) < .15 and y < a + 1.5)]), testo) for da, a, testo in battute]
