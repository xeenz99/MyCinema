"""Prove automatiche su Windows (eseguite da GitHub Actions su un PC Windows vero).

Controllano riconoscimento di serie e film, libreria, visti, raccolta, analisi video, Jellyfin e sottofondo.
Uso: python prove/prove_windows.py cartella_risultati
"""

import json
import os
import sys
import tempfile
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
USCITA = sys.argv[1] if len(sys.argv) > 1 else "risultati"
os.makedirs(USCITA, exist_ok=True)
esiti = []
# In the mandatory suite ntfy, TVmaze and the rejected TMDB key are local; the real ones run in servizi-esterni.yml.
SIMULATI = None
if os.environ.get("MYCINEMA_SERVIZI_SIMULATI") == "1":
    from prove.servizi_simulati import Servizi
    SIMULATI = Servizi().__enter__()


def _server_esterno_giu(exc):
    """Errori dovuti a un sito esterno momentaneamente giù (es. 503), non al programma."""
    import socket
    import urllib.error
    while exc is not None:
        if isinstance(exc, urllib.error.HTTPError) and exc.code >= 500:
            return True
        if isinstance(exc, (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError)) and \
                not isinstance(exc, urllib.error.HTTPError):
            return True
        exc = exc.__cause__ or exc.__context__
    return False


def prova(nome):
    usa_simulati = any(x in nome for x in ("TVmaze", "ntfy"))

    def deco(fn):
        inizio = time.time()
        try:
            dettaglio = fn()
            esiti.append({"prova": nome, "esito": "OK", "dettaglio": dettaglio, "secondi": round(time.time() - inizio, 1)})
            print(f"OK      {nome}: {dettaglio}")
        except Exception as exc:
            if _server_esterno_giu(exc) and not (SIMULATI and usa_simulati):   # non è colpa del programma: la prova si salta, non fallisce
                esiti.append({"prova": nome, "esito": "SALTATA", "dettaglio": f"server esterno non raggiungibile: {exc}"})
                print(f"SALTATA {nome}: server esterno non raggiungibile ({exc})")
                return fn
            esiti.append({"prova": nome, "esito": "ERRORE", "dettaglio": f"{type(exc).__name__}: {exc}",
                          "traccia": traceback.format_exc()})
            print(f"ERRORE  {nome}: {exc}\n{traceback.format_exc()}")
        return fn
    return deco


@prova("migrazione: porta impostazioni e visti da DeviceDesk")
def _():
    import json
    base = tempfile.mkdtemp()
    os.environ["LOCALAPPDATA"] = base
    vecchia = os.path.join(base, "DeviceDesk")
    os.makedirs(os.path.join(vecchia, "locandine"))
    with open(os.path.join(vecchia, "impostazioni.json"), "w", encoding="utf-8") as f:
        json.dump({"tmdb_chiave": "abc", "cartella_media": "E:/FILM", "modo": "media", "tema": "Chiaro"}, f)
    with open(os.path.join(vecchia, "visti.json"), "w", encoding="utf-8") as f:
        json.dump({"serie": {"x": {"nome": "X", "episodi": {"1x1": "m"}}}}, f)
    with open(os.path.join(vecchia, "aggiornamenti.json"), "w", encoding="utf-8") as f:
        json.dump({"repo": "xeenz99/DeviceDesk"}, f)
    from core import impostazioni, migrazione, visti, aggiornamenti
    fatti = migrazione.da_devicedesk()
    imp = impostazioni.carica()
    assert imp["tmdb_chiave"] == "abc" and imp["cartella_media"] == "E:/FILM" and "modo" not in imp, imp
    # La configurazione migrata conserva E:/FILM, ma il runner non possiede E:.
    # Usa una destinazione reale isolata per il registro, senza disattivare la protezione.
    imp["backup_cartella"] = os.path.join(base, "backup-prova")
    impostazioni.salva(imp)
    assert visti.episodi_visti(visti.carica(), "X") == {(1, 1)}
    assert aggiornamenti.repo() == "xeenz99/MyCinema", aggiornamenti.repo()   # gli aggiornamenti restano di MyCinema
    assert migrazione.da_devicedesk() == [], "la seconda volta non deve rifare niente"
    return fatti


@prova("sottofondo: avvio con Windows")
def _():
    from core import sfondo
    sfondo.imposta_avvio(True)
    assert sfondo.avvio_attivo()
    sfondo.imposta_avvio(False)
    assert not sfondo.avvio_attivo()
    return sfondo.comando_avvio()


@prova("sottofondo: icona vicino all'orologio")
def _():
    from core import sfondo
    ic = sfondo.Icona(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mycinema.ico"),
                      lambda f: None, None, None, None)
    attiva = ic.attiva
    time.sleep(1)
    notificata = ic.notifica("Prova", "Notifica di prova")
    ic.chiudi()
    assert attiva
    return {"icona": attiva, "notifica": notificata}


@prova("sincronizza: serie TV riconosciute e riordino del PC")
def _():
    from core import catalogo
    d = tempfile.mkdtemp()
    for rel in ("Breaking.Bad.S01E01.720p.mkv", "Dark/Stagione 2/03 - Ritorno.mp4", "Inception.2010.1080p.mkv", "x.txt"):
        p = os.path.join(d, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").close()
    from core import sincronizza
    m = catalogo.nuovi_nomi(list(sincronizza.elenco_locale(d)))
    assert m["Dark/Stagione 2/03 - Ritorno.mp4"] == "Serie TV/Dark/Stagione 02/Dark - S02E03 - Ritorno.mp4", m
    catalogo.riordina_pc(d, m, lambda *a: None)
    assert os.path.exists(os.path.join(d, "Serie TV", "Breaking Bad", "Stagione 01", "Breaking Bad - S01E01.mkv"))
    catalogo.annulla_riordino(d, lambda *a: None)
    assert os.path.exists(os.path.join(d, "Breaking.Bad.S01E01.720p.mkv"))
    return m


@prova("sincronizza: serie dalla cartella e controllo online (TVmaze)")
def _():
    from core import catalogo
    m = catalogo.nuovi_nomi(["Serie/The Last of Us/S01/Abbandonata S01E07 [720p].mkv",
                             "Anime/Sakamoto Days (2025)/S01/Episode 1 S01E01 [1080p].mp4"], online=True)
    assert m["Serie/The Last of Us/S01/Abbandonata S01E07 [720p].mkv"] == \
        "Serie TV/The Last of Us/Stagione 01/The Last of Us - S01E07 - Abbandonata.mkv", m
    assert m["Anime/Sakamoto Days (2025)/S01/Episode 1 S01E01 [1080p].mp4"].startswith("Anime/Sakamoto Days/"), m
    online = catalogo.controlla_online(["The Last of Us", "Sakamoto Days", "Abbandonata xyz"])
    assert online["The Last of Us"] == "The Last of Us", online
    assert online["Abbandonata xyz"] == "", online
    return online


@prova("film e serie: libreria, episodi mancanti, uscite e consigli (TVmaze)")
def _():
    from core import media
    d = tempfile.mkdtemp()
    for rel in ("Breaking.Bad.S01E01.mkv", "Breaking.Bad.S01E02.mkv", "Breaking.Bad.S01E04.mkv",
                "The Last of Us/S02/The.Last.of.Us.S02E01.mkv", "Inception.2010.1080p.mkv"):
        p = os.path.join(d, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").close()
    analisi, film = media.analizza_libreria(d)
    bb = next(s for s in analisi if s["nome"] == "Breaking Bad")
    assert bb["trovata"], bb
    mancano_s1 = [m[0] for m in bb["stagioni"][1]["mancano"]]
    assert mancano_s1 == [3, 5, 6, 7], mancano_s1
    assert film and film[0][0] == "Inception", film
    recenti, arrivo = media.uscite(analisi)
    consigli = media.consigliati(analisi)
    if SIMULATI:
        assert [c["info"]["nome"] for c in consigli] == ["Synthetic Drama"], consigli
    return {"serie": [(s["nome"], s["mancanti"], s["info"].get("stato")) for s in analisi],
            "consigli": [c["info"]["nome"] for c in consigli[:8]], "arrivo": len(arrivo)}


@prova("nomi verificati: si rinomina solo ciò che esiste davvero online")
def _():
    from unittest.mock import patch
    from core import media, tmdb
    d = tempfile.mkdtemp()
    rels = ["Serie/The Last of Us/S01/Abbandonata S01E07 [720p].mkv", "Serie/The Last of Us/S01/Pippo S01E15.mkv",
            "Nome Inventato Xyzq S01E01.mkv"]
    for rel in rels:
        p = os.path.join(d, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").close()
    # Questa prova esercita TVmaze (locale o reale). La chiave fittizia della migrazione non è una configurazione.
    with patch.object(tmdb, "attivo", return_value=False):
        stati = {v["originale"]: (v["stato"], v["motivo"]) for v in media.verifica_nomi(d)}
        m = media.mappa_sicura(d, rels)
    assert stati[rels[0]][0] == media.SICURO, stati
    assert stati[rels[1]][0] == media.CONTROLLARE, stati
    assert stati[rels[2]][0] == media.CONTROLLARE, stati
    assert m[rels[1]] == rels[1] and m[rels[2]] == rels[2], m
    return stati


@prova("visti: un episodio visto e cancellato non risulta mancante")
def _():
    from core import media, visti
    os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
    oggi = media.dt.date(2026, 12, 12)
    scheda = {"_embedded": {"episodes": [{"season": 1, "number": n, "name": f"E{n}", "airdate": "2023-01-0" + str(n)}
                                         for n in range(1, 6)]}}
    conf = media.confronta({1: {3: "a", 5: "b"}}, scheda, oggi)
    analisi = [{"nome": "The Last of Us", "info": {}, "stagioni": conf, "locale": {1: {3: "a", 5: "b"}}}]
    media.applica_visti(analisi)
    assert analisi[0]["mancanti"] == 3, analisi[0]["mancanti"]
    visti.segna("The Last of Us", 1, 4, True)
    visti.segna("the.last.of.us", 1, 1, True)   # stessa serie scritta in un altro modo
    media.applica_visti(analisi)
    v = analisi[0]["stagioni"][1]
    assert analisi[0]["mancanti"] == 1 and [m[0] for m in v["mancano"]] == [2], v
    assert v["visti"] == [1, 4] and analisi[0]["n_visti"] == 2, v
    visti.segna("The Last of Us", 1, 4, False)   # tolto a mano: Jellyfin non lo rimette
    n = visti.unisci_jellyfin({"visti": [{"tipo": "episodio", "serie": "TLOU", "stagione": 1, "episodio": 4,
                                          "percorso": r"E:\FILM\Serie TV\The Last of Us\Stagione 01\x.mkv",
                                          "data": "2026-12-12"},
                                         {"tipo": "episodio", "serie": "TLOU", "stagione": 1, "episodio": 2,
                                          "percorso": r"E:\FILM\Serie TV\The Last of Us\Stagione 01\y.mkv",
                                          "data": "2026-12-12"}]})
    media.applica_visti(analisi)
    assert n == 1 and analisi[0]["mancanti"] == 1 and v["visti"] == [1, 2], (n, v)
    return v


@prova("raccolta: riconosce, controlla la durata, sposta in Serie TV, annulla")
def _():
    import cv2
    import numpy as np
    from core import catalogo, raccolta
    os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
    src, dst = tempfile.mkdtemp(), tempfile.mkdtemp()
    video = os.path.join(src, "The.Last.of.Us.S01E03.1080p.WEB.mp4")
    w = cv2.VideoWriter(video, cv2.VideoWriter_fourcc(*"mp4v"), 10, (320, 240))
    for i in range(40):
        w.write(np.full((240, 320, 3), i * 5, np.uint8))
    w.release()
    for nome in ("Film.In.Scaricamento.2020.mkv.!qB",):
        open(os.path.join(src, nome), "wb").write(b"x" * 10)
    vecchio = time.time() - 3600
    for n in os.listdir(src):
        os.utime(os.path.join(src, n), (vecchio, vecchio))
    raccolta.imposta_destinazione(dst)
    raccolta.aggiungi_cartella(src, "sposta")
    fatti, dubbi = raccolta.raccogli(dst)
    # 4 secondi di video contro un episodio da più di un'ora: deve fermarsi a chiedere
    assert not fatti and len(dubbi) == 1 and "dura" in dubbi[0]["motivo"], (fatti, dubbi)
    assert dubbi[0]["nuovo"].startswith("Serie TV/The Last of Us/Stagione 01/"), dubbi[0]["nuovo"]
    riusciti = raccolta.conferma(dubbi[0])
    arrivo = os.path.join(dst, *dubbi[0]["nuovo"].split("/"))
    assert riusciti and os.path.exists(arrivo) and not os.path.exists(video), (riusciti, arrivo)
    raccolta.annulla(raccolta.stato()["storico"][-1])
    assert os.path.exists(video) and not os.path.exists(arrivo)
    assert raccolta.nuovi(dst) == {}, "annullato: non deve riprenderlo"
    # mentre un giro è in corso (un film grande che si copia) non ne parte un secondo sullo stesso file
    from core import coordinatore
    with raccolta._in_corso:
        try:
            raccolta.raccogli(dst)
        except coordinatore.Occupato:
            pass
        else:
            raise AssertionError("Seconda raccolta non rifiutata")
    assert not raccolta.in_corso()
    assert coordinatore.occupato() == "", "Prenotazione non rilasciata"
    assert raccolta.raccogli(dst)[0] == []
    # una copia completa rimasta da un giro prima (file che era in uso) viene solo rinominata, non rifatta
    d2 = tempfile.mkdtemp()
    sorgente = os.path.join(d2, "film.mkv")
    with open(sorgente, "wb") as f:
        f.write(b"y" * 5000)
    arrivo = os.path.join(d2, "Film", "Film (2020).mkv")
    os.makedirs(os.path.dirname(arrivo))
    with open(arrivo + ".dd_parziale", "wb") as f:
        f.write(b"y" * 5000)
    vecchio = time.time() - 600
    os.utime(arrivo + ".dd_parziale", (vecchio, vecchio))
    voce = {"sorgente": sorgente, "destinazione": arrivo, "modo": "sposta", "dimensione": 5000, "rel": "film.mkv"}
    raccolta._stesso_disco = lambda a, b: False   # come tra due dischi
    assert raccolta.trasferisci(voce, print) and os.path.exists(arrivo) and not os.path.exists(sorgente)
    return {"motivo": dubbi[0]["motivo"], "nuovo": dubbi[0]["nuovo"]}


@prova("analisi video: durata e animazione")
def _():
    import cv2
    import numpy as np
    from core import analisi_video
    d = tempfile.mkdtemp()
    p = os.path.join(d, "cartone.mp4")
    w = cv2.VideoWriter(p, cv2.VideoWriter_fourcc(*"mp4v"), 25, (640, 360))
    for i in range(300):
        f = np.full((360, 640, 3), (200, 150, 90), np.uint8)
        cv2.circle(f, (100 + i, 180), 60, (30, 200, 250), -1)
        w.write(f)
    w.release()
    r = analisi_video.descrivi(p)
    assert r["durata"] and abs(r["durata"] - 0.2) < 0.05 and r["animazione"] > 0.7, r
    return r


@prova("TV e streaming: installa e configura Jellyfin, librerie, scheda di rete")
def _():
    from core import impostazioni, streaming
    os.environ.setdefault("LOCALAPPDATA", tempfile.mkdtemp())
    installer = None if streaming.percorso_jellyfin() else streaming.scarica_installer(print)
    cart = tempfile.mkdtemp()
    esito = streaming.esegui_come_amministratore(streaming.script_preparazione(installer, None, cart))
    assert streaming.percorso_jellyfin(), f"Jellyfin non installato: {esito}"
    assert streaming.avvia_server(), "Jellyfin non parte"
    cred = streaming.configura(cart, print)
    nomi = [v["Name"] for v in streaming._richiesta("GET", "/Library/VirtualFolders", token=cred["token"])]
    assert {"Serie TV", "Anime", "Film"} <= set(nomi), nomi
    assert streaming.sta_guardando() is False
    # visti: un piccolo video di prova, lo segno come visto su Jellyfin e MyCinema deve accorgersene
    from core import visti
    import cv2
    import numpy as np
    cartella_ep = os.path.join(cart, "Serie TV", "Prova Visti", "Stagione 01")
    os.makedirs(cartella_ep, exist_ok=True)
    video = os.path.join(cartella_ep, "Prova Visti - S01E01.mp4")
    w = cv2.VideoWriter(video, cv2.VideoWriter_fourcc(*"mp4v"), 10, (320, 240))
    for i in range(30):
        w.write(np.full((240, 320, 3), i * 8, np.uint8))
    w.release()
    streaming.aggiorna_librerie()
    uid = streaming._id_utente(cred["token"])
    trovato = None
    for _ in range(40):
        time.sleep(3)
        el = streaming._elementi([f"/Users/{uid}/Items?IncludeItemTypes=Episode&Recursive=true&Fields=Path",
                                  f"/Items?userId={uid}&IncludeItemTypes=Episode&Recursive=true&Fields=Path"],
                                 cred["token"])
        trovato = next((e for e in el if "Prova Visti" in (e.get("Path") or "")), None)
        if trovato:
            break
    assert trovato, "Jellyfin non ha trovato l'episodio di prova"
    for p in (f"/Users/{uid}/PlayedItems/{trovato['Id']}", f"/UserPlayedItems/{trovato['Id']}?userId={uid}"):
        try:
            streaming._richiesta("POST", p, token=cred["token"])
            break
        except RuntimeError:
            continue
    att = streaming.attivita_jellyfin()
    assert any(v["stagione"] == 1 and v["episodio"] == 1 and "Prova Visti" in v["percorso"] for v in att["visti"]), att
    visti.unisci_jellyfin(att)
    assert (1, 1) in visti.episodi_visti(visti.carica(), "Prova Visti"), visti.carica()
    return {"esito": esito, "librerie": nomi, "attivita": att, "scheda": streaming.scheda_di_rete(), "riposo": streaming.stati_riposo(),
            "versione": streaming.in_esecuzione().get("Version")}


@prova("controllo file: audio DTS, lingua, sottotitoli e conversione dell'audio (ffmpeg di Jellyfin)")
def _():
    import subprocess
    from core import controllo_file
    ffmpeg = controllo_file._strumento("ffmpeg")
    assert ffmpeg and controllo_file.disponibile(), "ffmpeg/ffprobe di Jellyfin non trovati"
    d = tempfile.mkdtemp()
    p = os.path.join(d, "Serie TV", "Prova", "Stagione 01", "Prova - S01E01.mkv")
    os.makedirs(os.path.dirname(p))
    r = subprocess.run([ffmpeg, "-hide_banner", "-y", "-f", "lavfi", "-i", "testsrc=size=640x360:rate=25",
                        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000", "-t", "4", "-c:v", "libx264",
                        "-c:a", "dca", "-strict", "-2", "-ac", "2", "-metadata:s:a:0", "language=eng", p],
                       capture_output=True, text=True)
    assert os.path.exists(p), r.stderr[-800:]
    ris = controllo_file.controlla_cartella(d)
    tipi = {x["tipo"] for x in ris[0]["problemi"]}
    assert {"tv_audio", "no_ita", "no_sub_ita"} <= tipi, ris[0]["problemi"]
    nuovo = controllo_file.sistema_audio(p, print)
    info = controllo_file.leggi(nuovo)
    assert [a["codec"] for a in info["audio"]] == ["eac3"] and info["video"]["codec"] == "h264", info
    assert info["audio"][0]["lingua"] == "eng", "la lingua della traccia deve restare"
    # un sottotitolo italiano accanto: non deve più risultare «senza sottotitoli»
    open(os.path.splitext(nuovo)[0] + ".it.srt", "w", encoding="utf-8").write("1\n00:00:01,000 --> 00:00:02,000\nCiao\n")
    tipi = {x["tipo"] for x in controllo_file.valuta(info, controllo_file.sottotitoli_esterni(nuovo))}
    assert "no_sub_ita" not in tipi and "tv_audio" not in tipi, tipi
    return {"prima": sorted({x["tipo"] for x in ris[0]["problemi"]}), "dopo": sorted(tipi)}


@prova("Jellyfin: scheda video NVIDIA nelle impostazioni di conversione")
def _():
    from core import impostazioni, streaming
    conf = streaming.attiva_nvidia()
    assert streaming.accelerazione_attiva() == "nvenc", conf.get("HardwareAccelerationType")
    # sul PC delle prove non c'è una NVIDIA: rimetto com'era
    tok = streaming._token()   # il token ora è cifrato con Windows, non più nelle impostazioni
    conf["HardwareAccelerationType"] = "none"
    streaming._richiesta("POST", "/System/Configuration/encoding", conf, token=tok)
    return {"nvidia": streaming.scheda_nvidia(), "codec": conf.get("HardwareDecodingCodecs")}


@prova("statistiche: ore, serie più viste, spazio")
def _():
    from core import statistiche, visti
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, "Serie TV", "Dark", "Stagione 01"))
    with open(os.path.join(d, "Serie TV", "Dark", "Stagione 01", "a.mkv"), "wb") as f:
        f.write(b"x" * 5000)
    visti.segna("Dark", 1, 1, True)
    att = {"visti": [{"tipo": "episodio", "serie": "Dark", "percorso": "E:\\FILM\\Serie TV\\Dark\\Stagione 01\\a.mkv",
                      "durata_min": 50, "volte": 2, "data": time.strftime("%Y-%m-%d")}]}
    st = statistiche.calcola(d, att)
    assert st["minuti"] == 100 and st["per_serie"][0] == ("Dark", 100) and st["spazio"][0][2] == 5000, st
    assert st["disco"] and st["disco"]["libero"] > 0
    return {k: st[k] for k in ("minuti", "minuti_30", "per_serie", "episodi_visti")}


@prova("sottotitoli: riallineati al parlato (sincronia)")
def _():
    import subprocess
    import wave
    import numpy as np
    from core import controllo_file, sincronia_sub
    ffmpeg = controllo_file._strumento("ffmpeg")
    d = tempfile.mkdtemp()
    rng = np.random.default_rng(2)
    blocchi, t = [], 3.0
    while t < 300:
        durata = rng.uniform(1, 4)
        blocchi.append([t, t + durata, "ciao"])
        t += durata + rng.uniform(0.5, 5)
    sr = 16000
    a = rng.normal(0, 300, int(310 * sr)).astype(np.float32)
    for x, y, _ in blocchi:
        i, j = int(x * sr), int(y * sr)
        a[i:j] += 8000 * np.sin(2 * np.pi * 600 * np.arange(j - i) / sr)
    wav = os.path.join(d, "a.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(np.clip(a, -32000, 32000).astype(np.int16).tobytes())
    video = os.path.join(d, "v.mkv")
    subprocess.run([ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", "color=black:s=160x90:r=5", "-i", wav,
                    "-shortest", "-c:v", "libx264", "-c:a", "aac", video], check=True)
    srt = os.path.join(d, "v.it.srt")
    sincronia_sub.scrivi_srt(srt, [[x - 4.3, y - 4.3, z] for x, y, z in blocchi if x > 5])
    esito = sincronia_sub.sincronizza(video, srt, ffmpeg)
    primo = sincronia_sub.leggi_srt(srt)[0][0]
    atteso = [b for b in blocchi if b[0] > 5][0][0]
    assert esito.startswith("spostato") and abs(primo - atteso) < 0.4, (esito, primo, atteso)
    assert os.path.exists(srt + ".bak")
    return {"esito": esito, "errore_s": round(primo - atteso, 2)}


@prova("Jellyfin: app da comandare, salta sigla, collezioni")
def _():
    from core import streaming
    disp = streaming.dispositivi_jellyfin()
    assert isinstance(disp, list) and isinstance(streaming.in_riproduzione(), list)
    assert streaming.crea_collezioni({}) == 0
    ok = streaming.installa_salta_sigla(print)
    assert ok, "plugin Intro Skipper non installato"
    return {"dispositivi": disp, "salta_sigla": ok, "plugin": sorted(streaming.plugin_installati())}


@prova("notifiche sul telefono (ntfy)")
def _():
    from core import notifiche_tel
    t = notifiche_tel.argomento()
    assert t.startswith("mycinema-") and notifiche_tel.argomento() == t
    assert notifiche_tel.invia("Prova MyCinema", "Prova automatica", sempre=True, attendi=True)
    return t


@prova("sei sveglio: domanda a ogni episodio partito da solo, pausa subito se non rispondi")
def _():
    from core import impostazioni, pulizia_visti, sonno

    def sess(item, ep, pos, pausa=False):
        return [{"Id": "tv", "DeviceName": "TV", "Client": "Samsung",
                 "NowPlayingItem": {"Id": item, "SeriesName": "Dark", "ParentIndexNumber": 1, "IndexNumber": ep,
                                    "RunTimeTicks": 3000 * 10_000_000},
                 "PlayState": {"PositionTicks": int(pos * 1e7), "IsPaused": pausa}}]
    # 1) ti addormenti durante l'episodio 1
    impostazioni.imposta("sonno_quando", "sempre")
    g = sonno.Guardiano()
    t = time.time()
    g.controlla(sess("e1", 1, 100), t)
    t += 60
    g.controlla(sess("e1", 1, 160, True), t)          # pausa: sei sveglio
    t += 60
    g.controlla(sess("e1", 1, 160, False), t)
    pos = 160
    while pos < 2950:
        t += 60
        pos += 60
        assert not g.controlla(sess("e1", 1, pos), t)
    t += 60
    azioni = g.controlla(sess("e2", 2, 10), t)        # parte da solo: «Sei sveglio?»
    assert [a[0] for a in azioni] == ["chiedi"], azioni
    t += 40
    assert not g.controlla(sess("e2", 2, 50), t)      # ancora tempo per rispondere
    t += 40
    azioni = g.controlla(sess("e2", 2, 90), t)        # nessuna risposta: pausa subito
    assert [a[0] for a in azioni] == ["pausa"], azioni
    seg = azioni[0][2]
    assert seg["titolo"] == "Dark S01E01" and seg["posizione"] == 160, seg
    assert seg["andati_avanti"] == ["e1", "e2"] and "Dark S01E01" in sonno.titoli_recenti()
    # 2) rispondi (pausa qualche secondo e play): si va avanti
    g2 = sonno.Guardiano()
    t = 0
    inizio = 70
    g2.controlla(sess("a1", 1, 2900), t)
    t += 60
    assert [a[0] for a in g2.controlla(sess("a2", 2, 10), t)] == ["chiedi"]
    t += 5
    g2.controlla(sess("a2", 2, 15, True), t)
    t += 5
    g2.controlla(sess("a2", 2, 15, False), t)
    for _ in range(20):
        t += 5
        assert not g2.controlla(sess("a2", 2, 15 + (t - inizio)), t), "hai risposto: niente pausa"
    assert g2.stato["tv"]["segno_item"] == "a2"
    return seg


def _cancellazione_automatica(pulizia_visti, visti):
    d = tempfile.mkdtemp()
    for st, ep in ((1, 9), (1, 10), (2, 1), (2, 2), (2, 3)):
        p = os.path.join(d, "Serie TV", "Dark", f"Stagione {st:02d}", f"Dark - S{st:02d}E{ep:02d}.mkv")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(b"x" * 1000)
    for st, ep in ((1, 9), (1, 10), (2, 1), (2, 2)):
        visti.segna("Dark", st, ep, True)
    voci = pulizia_visti.da_cancellare_in_automatico(d)
    titoli = sorted(v["titolo"] for v in voci)
    # di base basta aver visto il successivo (anche a cavallo tra le stagioni); S02E02 aspetta S02E03
    assert titoli == ["Dark S01E09", "Dark S01E10", "Dark S02E01"], titoli
    liberati, falliti = pulizia_visti.cancella(voci, cestino=True, cartella=d, log=print)
    assert not falliti and liberati == 3000, (liberati, falliti)
    rimasti = sorted(os.listdir(os.path.join(d, "Serie TV", "Dark")))
    assert rimasti == ["Stagione 02"], rimasti   # la cartella vuota della stagione 1 sparisce
    # film: visto ieri → va via; visto oggi → resta fino a domani
    import datetime as dt
    os.makedirs(os.path.join(d, "Film"))
    for nome in ("Inception (2010).mkv", "Dune (2021).mkv"):
        with open(os.path.join(d, "Film", nome), "wb") as f:
            f.write(b"x" * 100)
    dati = visti.carica()
    dati["film"]["inception"] = {"nome": "Inception", "data": (dt.date.today() - dt.timedelta(days=1)).isoformat()}
    dati["film"]["dune"] = {"nome": "Dune", "data": dt.date.today().isoformat()}
    visti.salva(dati)
    film = [v["titolo"] for v in pulizia_visti.da_cancellare_in_automatico(d) if v["serie"] == "Film"]
    assert film == ["Inception (2010)"], film
    return titoli + film


@prova("cancellazione automatica: un episodio va via quando hai visto anche il successivo")
def _():
    from core import pulizia_visti, visti
    prima = os.environ.get("LOCALAPPDATA")
    os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
    try:
        return _cancellazione_automatica(pulizia_visti, visti)
    finally:
        os.environ["LOCALAPPDATA"] = prima   # le prove dopo usano ancora Jellyfin configurato


@prova("visto ai titoli di coda (con i segmenti del plugin)")
def _():
    from core import streaming
    segnati = []
    vecchi = streaming.inizio_titoli_coda, streaming.segna_visto
    streaming.inizio_titoli_coda = lambda item: {"a": 2700.0, "b": 2700.0, "c": None}[item]
    streaming.segna_visto = lambda item: segnati.append(item) or True
    try:
        att = {"continua": [{"id": "a", "posizione_s": 2705, "titolo": "arrivato ai titoli"},
                            {"id": "b", "posizione_s": 1500, "titolo": "a metà"},
                            {"id": "c", "posizione_s": 2950, "titolo": "titoli non riconosciuti"}]}
        n = streaming.visti_ai_titoli_di_coda(att, print)
    finally:
        streaming.inizio_titoli_coda, streaming.segna_visto = vecchi
    assert n == 1 and segnati == ["a"], segnati
    return segnati


@prova("Jellyfin: extra (Subtitle Extract, AniList, Playback Reporting) e anteprime")
def _():
    from core import streaming
    esito = streaming.installa_plugin(list(streaming.PLUGIN_EXTRA), print)
    assert all(esito.values()), esito
    installati = streaming.plugin_installati()
    assert all(n in installati for n in streaming.PLUGIN_EXTRA), sorted(installati)
    streaming.anime_con_anilist(print)
    assert streaming.titoli_di_coda_con_pulsante(print) == streaming.salta_sigla_attivo()
    if streaming.salta_sigla_attivo():
        assert streaming.migliora_precisione_sigle(print)
        prec = streaming.precisione_sigle()
        assert isinstance(prec, list), prec
    assert streaming.attiva_anteprime(print) >= 2 and streaming.anteprime_attive()
    t = streaming._attivita_anteprime(streaming._token())
    assert t and streaming._a_intervalli(t), (t or {}).get("Triggers")
    rip = streaming.statistiche_riproduzione()
    assert rip is not None and "dispositivi" in rip, rip
    return {"plugin": sorted(installati), "riproduzione": rip}



@prova("PC leggero: scansione di Jellyfin ogni 6 ore, lavori pesanti fermati e ripresi")
def _():
    from core import pc_leggero
    assert pc_leggero.sistema_jellyfin(print) and pc_leggero.jellyfin_leggero() is True
    from core import streaming
    tok = streaming._token()
    t = streaming._attivita_anteprime(tok)
    streaming._richiesta("POST", f"/ScheduledTasks/Running/{t['Id']}", token=tok)   # parte...
    time.sleep(2)
    fermati = streaming.ferma_lavori_pesanti()                                     # ...stai guardando: si ferma
    ripartiti = streaming.riprendi_lavori_pesanti()                                # ...hai finito: riparte
    assert set(ripartiti) == set(fermati), (fermati, ripartiti)
    return pc_leggero.stato()


@prova("Efficienza: avvisi di Windows sulle cartelle, archivio SQLite, impostazioni in memoria, registro lavori")
def _():
    import tempfile
    import threading as th
    from core import archivio_db, attivita, impostazioni, osserva
    # 1. l'osservatore si accorge di un file nuovo (avvisi veri di Windows) e chiama dopo la calma
    cartella = tempfile.mkdtemp()
    chiamate = []
    vecchia_calma = osserva.CALMA_S
    osserva.CALMA_S = 2
    try:
        oss = osserva.Osservatore(lambda: [cartella], lambda: chiamate.append(time.time()), primo_s=3600)
        oss.start()
        time.sleep(2)
        with open(os.path.join(cartella, "nuovo.mkv"), "wb") as f:
            f.write(b"x" * 1000)
        limite = time.time() + 40
        while not chiamate and time.time() < limite:
            time.sleep(0.5)
        oss.ferma.set()
    finally:
        osserva.CALMA_S = vecchia_calma
    assert chiamate and oss.avvisi >= 1, (chiamate, oss.avvisi)
    # 2. archivio SQLite: scrive solo il cambiato, rilegge dopo la riapertura
    a = archivio_db.archivio("prova_eff")
    a["x"] = {"t": 1, "d": [1, 2]}
    assert a.salva() == 1 and a.salva() == 0
    archivio_db._aperti.clear()
    assert archivio_db.archivio("prova_eff")["x"]["d"] == [1, 2]
    # 3. impostazioni in memoria: il secondo carica non rilegge il file, ma vede le modifiche
    impostazioni.imposta("prova_eff", 1)
    assert impostazioni.carica()["prova_eff"] == 1
    d = impostazioni.carica()
    d["prova_eff"] = 99          # cambiare la copia non cambia le impostazioni vere
    assert impostazioni.carica()["prova_eff"] == 1
    impostazioni.imposta("prova_eff", 2)
    assert impostazioni.carica()["prova_eff"] == 2
    # 4. registro dei lavori e «chi usa il disco»
    with attivita.lavoro("prova"):
        assert attivita.adesso()[0][0]["testo"] == "prova"
    assert attivita.adesso()[1][0]["testo"] == "prova"
    disco = attivita.chi_usa_il_disco()
    return {"avvisi": oss.avvisi, "disco": disco[:3]}



@prova("Backup di MyCinema e Jellyfin, ripristino; Fuori casa (Tailscale); film in pausa a ogni quarto")
def _():
    import tempfile
    from core import backup, fuori_casa, impostazioni, sonno, streaming
    dest = tempfile.mkdtemp()
    impostazioni.imposta("backup_cartella", dest)
    cart = backup.fai(print)
    assert os.path.isfile(os.path.join(cart, "MyCinema", "impostazioni.json")), os.listdir(cart)
    j = backup.cartella_jellyfin()
    if j:
        assert os.path.isdir(os.path.join(cart, "Jellyfin", "config")), os.listdir(os.path.join(cart, "Jellyfin"))
    assert backup.elenco() and not backup.da_fare()
    assert backup.ripristina_mycinema(backup.elenco()[0])
    fc = fuori_casa.stato()
    assert isinstance(fc, dict) and "installato" in fc
    assert streaming.schermo_intero_attivo() in (True, False)
    impostazioni.imposta("sonno_quando", "sempre")
    g = sonno.Guardiano()

    def sess(pos):
        return [{"Id": "s", "Client": "TV", "NowPlayingItem": {"Id": "m", "Type": "Movie", "Name": "Film",
                                                              "RunTimeTicks": 7200 * 10**7},
                 "PlayState": {"PositionTicks": pos * 10**7, "IsPaused": False}}]
    g.controlla(sess(1700), 1000)
    azioni = g.controlla(sess(1820), 1120)
    assert azioni and azioni[0][0] == "film" and azioni[0][2]["quarto"] == 1, azioni
    return {"backup": os.listdir(cart), "jellyfin": j, "tailscale": fc}


@prova("Al telefono: solo i prossimi 3 episodi, via i già visti (episodi con quello dopo, film subito)")
def _():
    from core import telefono_scelta, visti
    S = "Serie TV/Prova Tel/Stagione 01/Prova Tel - S01E0%d - T%d.mkv"
    rels = [S % (i, i) for i in range(1, 10)] + ["Film/Visto Prova (2020).mkv", "Film/Nuovo Prova (2021).mkv"]
    for e in (1, 2, 3, 4):
        visti.segna("Prova Tel", 1, e)
    visti.segna_film("Visto Prova")
    tenere, ordine = telefono_scelta.scegli(rels, 3)
    assert {S % (5, 5), S % (6, 6), S % (7, 7), "Film/Nuovo Prova (2021).mkv"} == set(tenere), sorted(tenere)
    via = telefono_scelta.da_togliere([S % (i, i) for i in (1, 2, 3, 4, 5)] + ["Film/Visto Prova (2020).mkv"], rels)
    assert via == sorted(["Film/Visto Prova (2020).mkv", S % (1, 1), S % (2, 2), S % (3, 3)]), via
    return {"tenere": sorted(tenere), "togliere": via}


@prova("Al telefono: notifica «✓ L'ho visto» e risposta tramite ntfy (vero, andata e ritorno)")
def _():
    import secrets
    import urllib.request
    from core import impostazioni, notifiche_tel, visti, visti_telefono
    impostazioni.imposta("ntfy_argomento", "mycinema-prova-" + secrets.token_hex(6))
    impostazioni.imposta("ntfy_attivo", True)
    impostazioni.imposta("ntfy_ultima_risposta", None)
    n = visti_telefono.chiedi([("Serie TV/Prova Ntfy/Stagione 01/Prova Ntfy - S01E03 - T.mkv", r"C:\x\t.mkv")])
    assert n == 1, n
    token = list(visti_telefono._attesa())[-1]   # archivio delle conferme del profilo
    # come se avessi toccato il pulsante sul telefono
    req = urllib.request.Request(f"{notifiche_tel.SERVER}/{notifiche_tel.argomento_risposte()}",
                                 data=f"visto:{token}".encode(), method="POST", headers={"User-Agent": "MyCinema"})
    assert urllib.request.urlopen(req, timeout=20).status == 200
    time.sleep(3)
    fatti = visti_telefono.gestisci_risposte()
    assert fatti == ["Prova Ntfy S01E03"], fatti
    assert (1, 3) in visti.episodi_visti(visti.carica(), "Prova Ntfy")
    assert visti_telefono.gestisci_risposte() == []   # la stessa risposta non si conta due volte
    impostazioni.imposta("ntfy_attivo", False)
    return {"segnati": fatti}


@prova("Notifiche raggruppate (3 pulsanti) e riepilogo della settimana")
def _():
    import datetime as dt
    from core import impostazioni, notifiche_tel, riepilogo, visti, visti_telefono
    impostazioni.imposta("ntfy_attivo", True)
    inviate = []
    vecchia = notifiche_tel.invia_con_pulsanti
    notifiche_tel.invia_con_pulsanti = lambda *a, **k: inviate.append(a) or True
    try:
        S = "Serie TV/Gruppo/Stagione 01/Gruppo - S01E0%d - T.mkv"
        assert visti_telefono.chiedi([(S % i, "x") for i in (1, 2, 3, 4)]) == 4
    finally:
        notifiche_tel.invia_con_pulsanti = vecchia
        impostazioni.imposta("ntfy_attivo", False)
    assert [len(x[2]) for x in inviate] == [3, 1], inviate
    visti.segna("Riepilogo Prova", 1, 1, data=dt.date.today().isoformat())
    titolo, testo = riepilogo.componi([])
    assert "Riepilogo Prova" in testo, testo
    return {"notifiche": [x[1] for x in inviate], "riepilogo": testo}

if SIMULATI:
    SIMULATI.__exit__()
    if SIMULATI.sconosciute:
        esiti.append({"prova": "servizi simulati", "esito": "ERRORE",
                      "dettaglio": f"richieste non previste: {SIMULATI.sconosciute[:5]}"})
        print("ERRORE  servizi simulati:", SIMULATI.sconosciute[:5])
print("piu' lente:", sorted(((e.get("secondi", 0), e["prova"][:60]) for e in esiti), reverse=True)[:6])
with open(os.path.join(USCITA, "prove.json"), "w", encoding="utf-8") as f:
    json.dump(esiti, f, indent=2, ensure_ascii=False, default=str)
errori = [e for e in esiti if e["esito"] == "ERRORE"]
print(f"\n{len(esiti) - len(errori)} prove riuscite, {len(errori)} fallite")
sys.exit(1 if errori else 0)
