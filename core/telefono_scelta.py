"""Cosa tenere sul telefono: i prossimi episodi da vedere (non intere stagioni), i film non visti, niente di già visto.

- scegli(): dai file del PC tiene, per ogni serie, solo i prossimi N episodi non visti (con i loro sottotitoli)
  e i film non visti. Gli altri file (non riconosciuti) restano come sono.
- da_togliere(): tra i file copiati da MyCinema sul telefono, quelli già visti: un episodio quando hai visto anche
  quello dopo, un film appena visto. Mai gli episodi andati avanti mentre dormivi.
- priorita(): l'ordine in cui copiarli se lo spazio non basta (prima i prossimi episodi da vedere).
"""
import posixpath

from core import catalogo, visti

AVANTI = 1   # sul telefono un episodio va via quando hai visto anche quello dopo


def _video_base(rel):
    """«Serie/Stagione 01/Nome - S01E05.ita.srt» -> «serie/stagione 01/nome - s01e05» (per legare i sottotitoli)."""
    base = posixpath.splitext(rel)[0]
    a = catalogo.analizza(rel)
    if a.get("sottotitolo") and a.get("lingua"):
        base = posixpath.splitext(base)[0] if base.lower().endswith("." + a["lingua"]) else base
    return base.lower()


def _descrivi(rels):
    """{rel: analisi} solo per video e sottotitoli riconosciuti."""
    out = {}
    for rel in rels:
        try:
            a = catalogo.analizza(rel)
        except Exception:
            continue
        if a.get("tipo") in ("episodio", "film") or str(a.get("tipo", "")).startswith("sottotitolo"):
            out[rel] = a
    return out


def _serie_ep(a):
    eps = a.get("episodi") or ([a["episodio"]] if a.get("episodio") is not None else [])
    return a.get("serie"), a.get("stagione"), (eps[0] if eps else None)


def scegli(rels, prossimi=3, d=None):
    """(da_tenere, priorita) a partire dai percorsi relativi dei file del PC."""
    d = d or visti.carica()
    info = _descrivi(rels)
    per_serie, film, altri = {}, [], []
    for rel in rels:
        a = info.get(rel)
        if not a:
            altri.append(rel)
            continue
        if a.get("sottotitolo"):
            continue   # i sottotitoli seguono il loro video
        if a.get("tipo") == "episodio":
            serie, st, ep = _serie_ep(a)
            if serie and st is not None and ep is not None:
                per_serie.setdefault(serie, []).append(((st, ep), rel))
                continue
        if a.get("tipo") == "film":
            film.append((a.get("titolo") or rel, rel))
            continue
        altri.append(rel)
    tenere, priorita = set(altri), []
    for serie, voci in per_serie.items():
        gia = visti.episodi_visti(d, serie)
        da_vedere = [rel for (k, rel) in sorted(voci) if k not in gia]
        scelti = da_vedere[:prossimi] if prossimi else da_vedere
        tenere.update(scelti)
        priorita.extend((n, rel) for n, rel in enumerate(scelti))
    for titolo, rel in film:
        if not visti.film_visto(d, titolo):
            tenere.add(rel)
            priorita.append((prossimi or 3, rel))   # i film dopo i prossimi episodi
    # sottotitoli dei video tenuti
    basi = {_video_base(r) for r in tenere}
    for rel, a in info.items():
        if a.get("sottotitolo") and _video_base(rel) in basi:
            tenere.add(rel)
    ordine = [rel for _, rel in sorted(priorita)]
    return tenere, ordine


def da_togliere(rels_telefono, rels_pc=(), d=None):
    """Tra i file sul telefono (copiati da MyCinema), quelli già visti da togliere."""
    from core import sonno
    d = d or visti.carica()
    dormivi = sonno.titoli_recenti()
    info = _descrivi(list(rels_telefono) + list(rels_pc))
    tutti_ep = {}
    for rel, a in info.items():
        if a.get("tipo") == "episodio" and not a.get("sottotitolo"):
            serie, st, ep = _serie_ep(a)
            if serie and st is not None and ep is not None:
                tutti_ep.setdefault(serie, set()).add((st, ep))
    via = set()
    for rel in rels_telefono:
        a = info.get(rel)
        if not a or a.get("sottotitolo"):
            continue
        if a.get("tipo") == "episodio":
            serie, st, ep = _serie_ep(a)
            if not serie or st is None or ep is None:
                continue
            gia = visti.episodi_visti(d, serie)
            if (st, ep) not in gia or f"{serie} S{st:02d}E{ep:02d}" in dormivi:
                continue
            ordine = sorted(tutti_ep.get(serie, set()) | gia)
            i = ordine.index((st, ep))
            dopo = ordine[i + 1:i + 1 + AVANTI]
            if len(dopo) == AVANTI and all(x in gia for x in dopo):
                via.add(rel)
        elif a.get("tipo") == "film" and visti.film_visto(d, a.get("titolo") or ""):
            via.add(rel)
    basi = {_video_base(r) for r in via}
    for rel in rels_telefono:
        a = info.get(rel)
        if a and a.get("sottotitolo") and _video_base(rel) in basi:
            via.add(rel)
    return sorted(via)
