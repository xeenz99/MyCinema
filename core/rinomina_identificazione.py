"""Anteprima e spostamento recuperabile della sola voce scelta nel catalogo."""

import hashlib
import json
import os
import re
import threading
from pathlib import Path

from core import catalogo, identificazioni

BLOCCO = threading.RLock()


def _dentro(radice, percorso):
    relativo = percorso.relative_to(radice)
    if not percorso.resolve().is_relative_to(radice.resolve()):
        raise ValueError("Percorso esterno alla libreria")
    corrente = radice
    for parte in relativo.parts:
        corrente /= parte
        if corrente.is_symlink() or corrente.is_junction():
            raise ValueError("Collegamento nella libreria")
    # Windows può risolvere la radice abbreviata 8.3 con il nome esteso.
    # Conserva la radice usata dalla scansione e confronta i percorsi risolti per il confinamento.
    return percorso


def _video(tipo, locale):
    if tipo == "film":
        return {locale[2]: None}
    return {p: (st, ep) for st, episodi in locale["locale"].items() for ep, p in sorted(episodi.items(), reverse=True)}


def anteprima(cartella, tipo, locale, dati):
    if not cartella:
        raise ValueError("Libreria non configurata")
    radice = Path(os.path.abspath(cartella))
    if not radice.is_dir():
        raise ValueError("Libreria non accessibile")
    file = _video(tipo, locale)
    spostamenti, impronta, destinazioni = [], [], set()
    for percorso, episodio in sorted(file.items()):
        origine = _dentro(radice, Path(os.path.abspath(percorso)))
        est = origine.suffix
        if est.lower() not in catalogo.VIDEO or not origine.is_file():
            raise ValueError("Video assente")
        rel = origine.relative_to(radice)
        if episodio is None:
            from core import tmdb
            dati = tmdb.conserva_edizione(dati, locale[0], locale[1])
            anno = dati.get("anno") or locale[1]
            titolo = catalogo._sicuro(f"{dati['titolo']} ({anno})")
            cartella_film = radice / catalogo.CARTELLA_FILM
            if len(rel.parts) > 2 and catalogo.chiave(rel.parts[-2]) == catalogo.chiave(origine.stem):
                cartella_film /= titolo
            finale = cartella_film / titolo
        else:
            st, ep = episodio
            analisi = catalogo.analizza(rel.as_posix())
            if (analisi.get("stagione"), analisi.get("episodio")) != episodio:
                raise ValueError("Numerazione del file non verificabile")
            fine = analisi.get("fine")
            titolo = catalogo._sicuro(dati["name"])
            riferimento = identificazioni.riferimento_correzione_serie(locale, dati)
            anno = catalogo.anno_serie(riferimento)
            if anno and not catalogo.anno_serie(titolo):
                titolo = f"{titolo} ({anno})"
            categoria = catalogo.CARTELLA_ANIME if dati.get("anime") or locale.get("anime") else catalogo.CARTELLA_SERIE
            codice = f"S{st:02d}E{ep:02d}" + (f"-E{fine:02d}" if fine else "")
            dettagli = next((e.get("name") for e in dati["_embedded"]["episodes"]
                             if e.get("season") == st and e.get("number") == ep), "")
            nome = catalogo._sicuro(f"{titolo} - {codice}" + (f" - {dettagli}" if dettagli else ""))
            finale = radice / categoria / titolo / f"Stagione {st:02d}" / nome
        candidati = [(origine, finale.with_name(finale.name + est))]
        for extra in sorted(origine.parent.iterdir()):
            if extra.suffix.lower() not in catalogo.SOTTOTITOLI:
                continue
            suffisso = extra.name[len(origine.stem):]
            if extra.name.casefold().startswith(origine.stem.casefold() + ".") and re.fullmatch(
                r"(?:\.[a-zA-Z0-9_-]+)+", suffisso
            ):
                candidati.append((extra, finale.with_name(finale.name + suffisso)))
        for da, a in candidati:
            _dentro(radice, da)
            _dentro(radice, a)
            if str(da) == str(a):
                continue
            identita = os.path.normcase(str(a))
            if identita in destinazioni or a.exists() or any(
                p.exists() and not p.is_dir() for p in a.parents if p != radice
            ):
                raise FileExistsError("Percorsi di destinazione in conflitto")
            destinazioni.add(identita)
            st = da.stat()
            spostamenti.append((str(da), str(a)))
            impronta.append((str(da), str(a), st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns))
    firma = hashlib.sha256(json.dumps(impronta).encode()).hexdigest()
    righe = [[Path(da).relative_to(radice).as_posix(), Path(a).relative_to(radice).as_posix()] for da, a in spostamenti]
    return spostamenti, firma, righe


def _sposta(da, a):
    """Il collegamento fallisce atomicamente se la destinazione è già occupata."""
    a.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        # Su Windows rename fallisce atomicamente se la destinazione esiste, anche su volumi senza hard link.
        os.rename(da, a)
    else:
        os.link(da, a)
        da.unlink()


def _rimuovi_cartelle_vuote(radice, percorsi):
    for percorso in percorsi:
        for cartella in Path(percorso).parents:
            if cartella == radice or cartella.parent == radice:
                break
            try:
                cartella.rmdir()
            except OSError:
                break



def _impronta(percorso):
    st = percorso.stat()
    return [st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns]

def ripristina(cartella):
    """Riprende il giornale dopo un arresto. Mantiene entrambi i file in caso di conflitto."""
    radice = Path(os.path.abspath(cartella))
    if not radice.is_dir():
        raise ValueError("Libreria non accessibile")
    with BLOCCO:
        lavoro = identificazioni.spostamento_in_corso()
        if not lavoro:
            return False
        operazioni = zip(lavoro["sorgenti"], lavoro["destinazioni"], lavoro["impronte"])
        for da, a, identita in reversed(list(operazioni)):
            prima, dopo = _dentro(radice, Path(da)), _dentro(radice, Path(a))
            if prima.exists():
                if _impronta(prima) != identita:
                    raise FileExistsError("Conflitto durante il ripristino")
                if dopo.exists() and prima.samefile(dopo):
                    dopo.unlink()  # link alla stessa copia rimasto dopo un’interruzione
            elif dopo.exists() and _impronta(dopo) == identita:
                _sposta(dopo, prima)
            else:
                raise FileNotFoundError("File originale assente durante il ripristino")
        identificazioni.termina_spostamento(conserva=False)
        _rimuovi_cartelle_vuote(radice, lavoro["destinazioni"])
        return True


def applica(cartella, tipo, locale, spostamenti):
    radice = Path(os.path.abspath(cartella))
    if not radice.is_dir():
        raise ValueError("Libreria non accessibile")
    sorgenti, destinazioni = map(list, zip(*spostamenti))
    impronte = [_impronta(Path(p)) for p in sorgenti]
    identificazioni.prepara_spostamento(tipo, locale, sorgenti, destinazioni, impronte)
    try:
        for da, a in spostamenti:
            _sposta(_dentro(radice, Path(da)), _dentro(radice, Path(a)))
        identificazioni.termina_spostamento(conserva=True)
    except OSError:
        ripristina(cartella)
        raise
    _rimuovi_cartelle_vuote(radice, sorgenti)
