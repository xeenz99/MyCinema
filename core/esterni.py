"""I sottotitoli in un file a parte, accanto al video: «Film.it.srt», «Film.forced.ita.ass»… Li leggono TV, telefono e PC come WebVTT."""
import os
import re

from core import controllo_file, diretto, impostazioni

LETTI = (".srt", ".vtt", ".ass", ".ssa")   # .sub e .idx sono immagini
PESO_MASSIMO = 10 * 1024 * 1024
_TEMPO = re.compile(r"(?:(\d+):)?(\d{1,2}):(\d{2})[,.](\d{1,3})\s*-->\s*(?:(\d+):)?(\d{1,2}):(\d{2})[,.](\d{1,3})")
_LINGUE = {**diretto.CODICI, "ja": ("ja", "jpn", "jp", "japanese"), "fr": ("fr", "fra", "fre", "french"), "es": ("es", "spa", "spanish"), "de": ("de", "deu", "ger", "german"),
           "pt": ("pt", "por", "portuguese"), "ko": ("ko", "kor", "korean"), "zh": ("zh", "zho", "chi", "chinese")}
_FORZATI = {"forced", "forzati", "forzato", "foreign"}


def elenco(percorso):
    """[{"n", "percorso", "lingua", "forzati", "titolo"}] in ordine di nome: «n» vale finché i file non cambiano."""
    base, out = len(os.path.splitext(os.path.basename(percorso))[0]), []
    for x in sorted(controllo_file.sottotitoli_esterni(percorso), key=lambda x: x["percorso"].casefold()):
        nome, est = os.path.splitext(os.path.basename(x["percorso"]))
        if est.lower() not in LETTI:
            continue
        pezzi = [p for p in re.split(r"[.\-_ ()\[\]]+", nome[base:]) if p]
        lingua = next((l for p in pezzi for l, codici in _LINGUE.items() if p.lower() in codici), "")
        forzati = any(p.lower() in _FORZATI for p in pezzi)
        altri = [p for p in pezzi if p.lower() not in _FORZATI and not (lingua and p.lower() in _LINGUE[lingua])]
        out.append({"n": len(out), "percorso": x["percorso"], "lingua": lingua, "forzati": forzati, "titolo": " ".join(altri)[:60]})
    return out


def per_player(percorso, info, q, suffisso="", lingua=""):
    """Quelli da offrire in un player, con l'indirizzo da cui leggerli. I soli dialoghi stranieri partono come quelli dentro al file."""
    import urllib.parse
    audio = diretto.scegli_audio(info, lingua)
    gia = diretto.sottotitolo_forzato(info, audio) is not None or not impostazioni.del_dispositivo().get("sottotitoli_forzati", True)
    out = []
    for x in elenco(percorso):
        parte = not gia and x["forzati"] and bool(audio) and bool(x["lingua"]) and diretto._della_lingua(audio, x["lingua"])
        gia = gia or parte
        out.append({"indice": f"e{x['n']}", "nome": x["titolo"] or x["lingua"] or f"File {x['n'] + 1}", "titolo": x["titolo"], "lingua": x["lingua"], "forzati": x["forzati"],
                    "predefinito": parte, "immagine": False, "esterno": True, "url": "/api/sottotitolo?" + urllib.parse.urlencode(dict(q, n=x["n"])) + suffisso})
    return out


def _testo(percorso):
    if os.path.getsize(percorso) > PESO_MASSIMO:
        raise ValueError("file troppo grande per essere un sottotitolo")
    with open(percorso, "rb") as f:
        dati = f.read()
    if dati[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return dati.decode("utf-16", errors="replace")
    for codifica in ("utf-8-sig", "cp1252"):
        try:
            return dati.decode(codifica)
        except UnicodeDecodeError:
            pass
    return dati.decode("latin-1")


def battute(percorso):
    """[(da, a, testo)] in secondi, in ordine."""
    testo, out = _testo(percorso).replace("\r\n", "\n").replace("\r", "\n"), []
    if percorso.lower().endswith((".ass", ".ssa")):
        def secondi(t):
            h, m, s = t.strip().split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
        campi = ["layer", "start", "end", "style", "name", "marginl", "marginr", "marginv", "effect", "text"]
        eventi = False
        for riga in testo.split("\n"):
            if riga.strip().startswith("["):
                eventi = riga.strip().lower() == "[events]"
            elif eventi and riga.lower().startswith("format:"):
                campi = [c.strip().lower() for c in riga[7:].split(",")]
            elif eventi and riga.lower().startswith("dialogue:"):
                v = dict(zip(campi, riga[9:].split(",", len(campi) - 1)))
                if re.search(r"\\p[1-9]", v.get("text", "")):   # disegni, non parole
                    continue
                pulito = re.sub(r"\{[^}]*\}", "", v.get("text", "")).replace("\\N", "\n").replace("\\n", "\n").replace("\\h", " ").strip()
                try:
                    da, a = secondi(v["start"]), secondi(v["end"])
                except (KeyError, ValueError):
                    continue
                if pulito:
                    out.append((da, a, pulito))
    else:
        for blocco in re.split(r"\n\s*\n", testo):
            righe = blocco.strip().split("\n")
            for i, r in enumerate(righe):
                if m := _TEMPO.search(r):
                    g = m.groups()
                    da, a = (int(g[k] or 0) * 3600 + int(g[k + 1]) * 60 + int(g[k + 2]) + int(g[k + 3].ljust(3, "0")) / 1000 for k in (0, 4))
                    pulito = re.sub(r"</?font[^>]*>|\{\\[^}]*\}", "", "\n".join(x for x in righe[i + 1:] if x.strip()), flags=re.I).strip()
                    if pulito:
                        out.append((da, a, pulito))
                    break
    return sorted((x for x in out if x[1] > x[0]), key=lambda x: x[0])


def vtt(percorso, con_calma=False, lunghe=()):
    from core import conversione
    voci = battute(percorso)
    if con_calma:
        voci = conversione.Conversione._con_calma(voci)
    if lunghe:
        from core import cartelli
        voci = cartelli.allunga(voci, lunghe)

    def scritto(s):
        ms = round(s * 1000)
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}.{ms % 1000:03d}"
    return "WEBVTT\n\n" + "".join(f"{scritto(da)} --> {scritto(a)}\n{t.replace('-->', '→')}\n\n" for da, a, t in voci)
