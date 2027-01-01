"""Raccolta: il titolo lo dice chi guarda («Che cos'è?»), cosa sta arrivando, e i file lasciati stare."""
import os
import re
import secrets
import time

from core import catalogo, identificazioni, media, raccolta, tmdb

_QUALITA = re.compile(r"(?i)\b(?:\d{3,4}[pi]|4k|uhd|web(?:[ -]?dl|rip)?|blu ?ray|b[dr]rip|dvd(?:rip)?|hdtv|x26[45]|h ?26[45]|hevc|avc|10 ?bit|hdr(?:10)?|"
                      r"aac|ac3|e?ac3|ddp?[25] ?1|dts|flac|multi|ita(?:lian)?|eng(?:lish)?|jap|sub(?:s|bed)?|dual|repack|proper)\b.*$")
_EPISODIO = re.compile(r"(?i)^(.*?)\s*(?:-\s*|\b(?:ep|episodio|episode|puntata)\s*)(\d{1,4})(?:v\d)?\s*(?:-.*)?$")


def indizio(rel):
    """Da cosa cominciare a cercare: {"tipo", "cerca", "anno", "stagione", "episodio"}. Un aiuto, mai una decisione."""
    a = catalogo.analizza(rel)
    if a["tipo"] == "episodio":
        return {"tipo": "serie", "cerca": a["serie"], "anno": "", "stagione": a["stagione"], "episodio": a["episodio"], "fine": a.get("fine")}
    if a["tipo"] == "film":
        anno, titolo = a.get("anno"), a["titolo"]
        if anno and anno > time.localtime().tm_year + 1:   # «Blade Runner 2049»: fa parte del titolo
            anno, titolo = None, f"{titolo} {anno}"
        return {"tipo": "film", "cerca": titolo, "anno": str(anno or ""), "stagione": None, "episodio": None, "fine": None}
    parti = rel.replace("\\", "/").split("/")
    for n, nome in enumerate((os.path.splitext(parti[-1])[0], *parti[-2:-1])):
        nome = re.sub(r"\[[^\]]*\]|\([^)]*\)|\{[^}]*\}", " ", nome)
        nome = re.sub(r"\s+", " ", re.sub(r"[._]+", " ", nome)).strip(" -")
        nome = _QUALITA.sub("", nome).strip(" -")
        m = _EPISODIO.match(nome)
        if m and m[1].strip():
            return {"tipo": "serie", "cerca": m[1].strip(" -"), "anno": "", "stagione": 1, "episodio": int(m[2]), "fine": None}
        if len(nome) > 1:
            return {"tipo": "film", "cerca": nome, "anno": "", "stagione": None, "episodio": None, "fine": None}
    return {"tipo": "film", "cerca": "", "anno": "", "stagione": None, "episodio": None, "fine": None}


def cerca(testo, anno=None):
    """Film e serie insieme, prima quelli col nome uguale."""
    trovati = {}
    for tipo, categoria in (("film", "movie"), ("serie", "tv")):
        trovati[tipo] = [{"tipo": tipo, "id": v["id"], "titolo": v["titolo"], "originale": v["originale"], "anno": v["anno"], "poster": v["immagine"],
                          "trama": v["trama"], "uguale": tmdb._nome_identificazione(testo) in v["nomi"]}
                         for v in tmdb.risultati_identificazione(categoria, testo, anno)[:12]]
    fila = [x for coppia in zip(trovati["film"] + [None] * 12, trovati["serie"] + [None] * 12) for x in coppia if x]
    return sorted(fila, key=lambda v: not v["uguale"])[:16]


class Manca(ValueError):
    """TMDB non conosce quell'episodio: si può portare lo stesso, se chi guarda insiste."""


def _nome_film(voce, id_tmdb):
    a = catalogo.analizza(voce["rel"])
    f = tmdb.film_per_id(id_tmdb)
    if not f or not f["titolo"]:
        raise RuntimeError("TMDB non risponde: riprova fra poco")
    if a["tipo"] == "film":
        f = tmdb.conserva_edizione(f, a["titolo"], a.get("anno"))
    if not f.get("anno"):
        raise ValueError("Questo film non ha ancora un anno di uscita su TMDB")
    nome = catalogo._sicuro(f"{f['titolo']} ({f['anno']})") + (f".{a['lingua']}" if a.get("lingua") else "")
    return f, {"nuovo": f"{catalogo.CARTELLA_FILM}/{nome}{a['est']}", "tipo": "film", "serie": "Film", "stagione": None, "episodio": None}


def _scheda(id_tmdb, richiesti):
    sc = tmdb.scheda_serie("", id_tmdb=id_tmdb, episodi_richiesti=richiesti, titoli_richiesti=media.italiano())
    if not sc or not sc.get("name"):
        raise RuntimeError("TMDB non risponde: riprova fra poco")
    # Due serie diverse con lo stesso nome: quella nuova porta l'anno, così non finiscono nella stessa cartella.
    nome = catalogo._sicuro(sc["name"])
    nota = identificazioni.leggi("serie", nome)
    if nota and nota["id"] != id_tmdb and (sc.get("premiered") or "")[:4]:
        sc = dict(sc, name=f"{nome} ({sc['premiered'][:4]})")
    return sc


def _nome_episodio(voce, sc, stagione, episodio, fine, comunque):
    primo, ultimo = episodio, max(fine or episodio, episodio)
    noti = media._episodi_online(sc).get(stagione, set())
    manca = next((n for n in range(primo, ultimo + 1) if n not in noti), None)
    if manca is not None and not comunque:
        raise Manca(f"Su TMDB «{sc['name']}» non ha l'episodio S{stagione:02d}E{manca:02d}")
    a = catalogo.analizza(voce["rel"])
    nuovo = media._nome_italiano(catalogo.CARTELLA_SERIE + "/", {"serie": "", "titolo": "", "lingua": a.get("lingua"), "est": a["est"]},
                                 sc, stagione, primo, ultimo, True)
    return {"nuovo": nuovo, "tipo": "episodio", "serie": nuovo.split("/")[1], "stagione": stagione, "episodio": primo}


def _sottotitoli(voce, nuovo, destinazione):
    """I file di sottotitoli che stanno accanto al video, col suo stesso nome: lo seguono."""
    if voce.get("sottotitolo"):
        return []
    cartella, base = os.path.split(os.path.splitext(voce["sorgente"])[0])
    fuori = []
    try:
        nomi = sorted(os.listdir(cartella))
    except OSError:
        return []
    for n in nomi:
        if n.lower().startswith(base.lower()) and n[len(base):len(base) + 1] == "." and os.path.splitext(n)[1].lower() in catalogo.SOTTOTITOLI:
            p = os.path.join(cartella, n)
            rel = os.path.splitext(nuovo)[0] + n[len(base):]
            dest = os.path.join(destinazione, *rel.split("/"))
            if os.path.isfile(p) and not os.path.lexists(dest):
                fuori.append({**{k: voce[k] for k in ("cartella", "modo")}, "sorgente": p, "rel": os.path.relpath(p, voce["cartella"]).replace(os.sep, "/"),
                              "dimensione": os.path.getsize(p), "nuovo": rel, "destinazione": dest, "tipo": voce.get("tipo"), "sottotitolo": True,
                              "stato": media.SICURO, "motivo": ""})
    return fuori


def scegli(richieste, tipo, id_tmdb, destinazione, comunque=False, app=None, stop=None):
    """«È questo»: [(voce, stagione, episodio)] diventano proposte col nome giusto, da portare subito.

    Restituisce [(voce, sottotitoli)]. Se un file non può andare (c'è già), resta fra quelli da controllare con il motivo."""
    if not tmdb.attivo():
        raise ValueError("Per cercare i titoli serve la chiave TMDB (Impostazioni)")
    proposte, trovato = [], None
    if tipo == "film":
        trovato, dati = _nome_film(richieste[0][0], id_tmdb)
        proposte.append((richieste[0][0], dati))
    else:
        richiesti = {}
        for v, st, ep in richieste:
            fine = indizio(v["rel"])["fine"]
            richiesti.setdefault(st, set()).update(range(ep, max(fine or ep, ep) + 1))
        sc = _scheda(id_tmdb, richiesti)
        for v, st, ep in richieste:
            a = indizio(v["rel"])
            fine = a["fine"] if (a["stagione"], a["episodio"]) == (st, ep) else None
            proposte.append((v, _nome_episodio(v, sc, st, ep, fine, comunque)))
    if len({d["nuovo"].casefold() for _, d in proposte}) != len(proposte):
        raise ValueError("Due file diventerebbero lo stesso episodio: controlla i numeri")
    fuori = []
    for v, dati in proposte:
        nuova = {k: v[k] for k in ("sorgente", "rel", "cartella", "modo", "dimensione")}
        nuova.update(dati, stato=media.CONTROLLARE, motivo="scelto da te", sottotitolo=bool(v.get("sottotitolo")),
                     scelto={"tipo": tipo, "id": id_tmdb}, revisione=secrets.token_hex(16),
                     destinazione=os.path.join(destinazione, *dati["nuovo"].split("/")))
        ferma = False
        if tipo == "film":
            prima = nuova["motivo"]
            raccolta._valuta_sostituzione(nuova, {"originale": v["rel"], "tipo": "film"}, trovato, destinazione, app, stop)
            nuova["stato"] = media.CONTROLLARE
            (nuova.get("sostituisce") or {}).pop("autorizzata", None)
            ferma = bool(nuova.get("sostituisce")) or nuova["motivo"] != prima
        if not ferma and os.path.lexists(nuova["destinazione"]):
            nuova["motivo"], ferma = "c'è già un file con lo stesso nome (ma diverso)", True
        fuori.append((nuova, [] if ferma else _sottotitoli(nuova, dati["nuovo"], destinazione), ferma))
    with raccolta._blocco:
        s = raccolta.stato(strict=True)
        for v, _, _ in richieste:
            attuale = s["da_controllare"].get(v["sorgente"])
            if not attuale or attuale.get("revisione") != v.get("revisione"):
                raise ValueError("Proposta cambiata: aggiorna la lista e ricontrolla il file")
        for nuova, _, _ in fuori:
            s["da_controllare"][nuova["sorgente"]] = nuova
        raccolta.salva_stato(s)
    if tipo == "serie":
        # Vale anche per i prossimi episodi, e la libreria sa di quale serie si tratta anche se il nome non è unico.
        nome = fuori[0][0]["serie"]
        c = catalogo.correzioni()
        for v, _, _ in richieste:
            a = catalogo.analizza(v["rel"])
            if a.get("serie"):
                c["serie"][catalogo.chiave(a["serie"])] = nome
        catalogo.salva_correzioni(c)
        if not identificazioni.leggi("serie", nome):
            identificazioni.salva("serie", nome, id_tmdb)
    elif not fuori[0][2]:
        identificazioni.salva("film", fuori[0][0]["destinazione"], id_tmdb, trovato["titolo"], trovato.get("anno"))
    return [(v, sub) for v, sub, ferma in fuori if not ferma]


# --------------------------------------------------------------------------- cosa sta arrivando
_crescita = {}   # {percorso: (quando, dimensione, byte al secondo)}: solo per dire se scende davvero


def _nome(percorso):
    for _ in range(2):
        base, est = os.path.splitext(percorso)
        if est.lower() not in raccolta.IN_CORSO:
            break
        percorso = base
    return os.path.basename(percorso)


def in_arrivo(destinazione, s=None, massimo=30):
    """I file che la Raccolta vede ma non prende ancora, con il perché: «scarica», «attesa» (quasi pronto), «usato», «pronto»."""
    s = s or raccolta.stato()
    ora, voci, viste = time.time(), [], set()
    for c in raccolta.cartelle():
        sorg = c["percorso"]
        if not os.path.isdir(sorg) or raccolta._dentro(sorg, destinazione) or raccolta._dentro(destinazione, sorg):
            continue
        for radice, dirs, nomi in os.walk(sorg):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for n in nomi:
                est = os.path.splitext(n)[1].lower()
                provvisorio = est in raccolta.IN_CORSO
                vero = os.path.splitext(_nome(n))[1].lower()
                if not provvisorio and est not in catalogo.VIDEO or provvisorio and vero and vero not in catalogo.VIDEO:
                    continue
                p = os.path.join(radice, n)
                if p in s["ignorati"] or p in s["da_controllare"]:
                    continue
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                if raccolta.gia_preso(s["fatti"].get(p), st):
                    continue
                if raccolta._campione(p):
                    continue
                viste.add(p)
                prima = _crescita.get(p)
                if not prima or st.st_size < prima[1]:
                    prima = _crescita[p] = (ora, st.st_size, 0)
                elif ora - prima[0] >= 2:
                    prima = _crescita[p] = (ora, st.st_size, (st.st_size - prima[1]) / (ora - prima[0]))
                voce = {"nome": _nome(n), "dimensione": st.st_size, "velocita": int(prima[2]), "fermo_s": int(max(0, ora - st.st_mtime)), "manca_s": 0}
                if provvisorio:
                    voce["stato"] = "scarica"
                elif raccolta._pronto(p):
                    if st.st_size < raccolta.MIN_SCONOSCIUTI and catalogo.analizza(os.path.relpath(p, sorg).replace(os.sep, "/"))["tipo"] == "altro":
                        continue   # clip e anteprime: non le prenderà
                    voce["stato"] = "pronto"
                else:
                    manca = raccolta._manca(p, st)
                    voce.update(stato="attesa" if manca > 0 else "usato", manca_s=int(manca))
                voci.append(voce)
    for p in [p for p in _crescita if p not in viste]:
        _crescita.pop(p, None)
    ordine = {"pronto": 0, "attesa": 1, "scarica": 2, "usato": 3}
    return sorted(voci, key=lambda v: (ordine[v["stato"]], v["fermo_s"], v["nome"].lower()))[:massimo]


# --------------------------------------------------------------------------- lasciati stare
def lasciati(s=None):
    """I file che la Raccolta non guarda e che ci sono ancora, dall'ultimo: quelli che hai detto di lasciare stare e quelli già copiati
    in libreria che lì non ci sono più (cancellati, magari dalla pulizia). Nessuno dei due torna da solo."""
    s = s or raccolta.stato()
    ignorati = [p for p in reversed(s.get("ignorati") or []) if isinstance(p, str) and os.path.isfile(p)]
    return ignorati + [p for p in _tolti(s) if p not in ignorati]


def _tolti(s):
    """I file ancora nei download la cui copia in libreria non c'è più."""
    sorgenti = [c["percorso"] for c in raccolta.cartelle()]
    for p, fatto in reversed(list((s.get("fatti") or {}).items())):
        dest = fatto.get("dest") if isinstance(fatto, dict) else None
        if not dest or not isinstance(p, str) or os.path.splitext(p)[1].lower() not in catalogo.VIDEO or not any(raccolta._dentro(p, c) for c in sorgenti):
            continue
        try:
            if raccolta.gia_preso(fatto, os.stat(p)) and not os.path.lexists(dest) and os.path.isdir(raccolta._destinazione_attuale()):
                yield p
        except OSError:
            continue


def riguarda(percorsi):
    """Ci ho ripensato: la Raccolta li guarda di nuovo. Restituisce quanti."""
    with raccolta._blocco:
        s = raccolta.stato(strict=True)
        tolti = set(_tolti(s))
        togli = {p for p in percorsi if p in s["ignorati"] or p in tolti}
        s["ignorati"] = [p for p in s["ignorati"] if p not in togli]
        for p in togli & tolti:
            s["fatti"].pop(p, None)
        if togli:
            raccolta.salva_stato(s)
    return len(togli)
