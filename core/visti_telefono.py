"""Visti quando guardi dal telefono con un lettore qualsiasi (VLC, Samsung…): MyCinema non può leggerlo da solo,
quindi quando copia un episodio o un film sull'S24 manda una notifica ntfy con il pulsante «✓ L'ho visto».
Toccandolo, MyCinema lo segna visto (anche in Jellyfin): così lo toglie dal telefono e copia il successivo.
"""
import logging
import secrets

from core import catalogo, impostazioni, notifiche_tel, visti


def chiedi(copiati, app=None, stop=None):
    """copiati: [(rel sul telefono, percorso sul PC)] appena copiati. Una notifica ogni 3 video al massimo,
    con un pulsante «✓» per ognuno."""
    if not notifiche_tel.attive() or not impostazioni.carica().get("tel_chiedi_visto", True):
        return 0
    attesa = impostazioni.carica().get("tel_da_confermare") or {}
    voci = []
    for rel, percorso in copiati:
        if stop is not None and stop.is_set():
            return 0
        a = catalogo.analizza(rel)
        if a.get("sottotitolo") or a.get("tipo") not in ("episodio", "film"):
            continue
        token = secrets.token_hex(4)
        if a["tipo"] == "episodio":
            eps = a.get("episodi") or [a.get("episodio")]
            voce = {"tipo": "episodio", "serie": a.get("serie"), "stagione": a.get("stagione"), "episodio": eps[0],
                    "percorso": percorso}
            nome = f"{a.get('serie')} S{a.get('stagione'):02d}E{eps[0]:02d}"
            breve = f"S{a.get('stagione'):02d}E{eps[0]:02d}"
        else:
            voce = {"tipo": "film", "titolo": a.get("titolo"), "anno": a.get("anno"), "percorso": percorso}
            nome = breve = a.get("titolo") or rel
        attesa[token] = voce
        voci.append((nome, breve, token))
    for i in range(0, len(voci), 3):
        gruppo = voci[i:i + 3]
        if len(gruppo) == 1:
            testo = f"{gruppo[0][0]}\nQuando l'hai finito, tocca «L'ho visto»: lo tolgo dal telefono e ti copio il " \
                    "successivo."
            pulsanti = [("✓ L'ho visto", f"visto:{gruppo[0][2]}")]
        else:
            testo = "\n".join(n for n, _, _ in gruppo) + "\nQuando ne finisci uno, tocca il suo «✓»."
            pulsanti = [(f"✓ {b[:20]}", f"visto:{t}") for _, b, t in gruppo]
        notifiche_tel.invia_con_pulsanti("Pronti sul telefono 📲" if len(gruppo) > 1 else "Pronto sul telefono 📲",
                                         testo, pulsanti, stop=stop, app=app)
    if len(attesa) > 200:   # tengo solo le ultime 200 richieste
        attesa = dict(list(attesa.items())[-200:])
    impostazioni.imposta("tel_da_confermare", attesa)
    return len(voci)


def gestisci_risposte(dopo_raccolta=None, app=None, stop=None):
    """Legge i «✓ L'ho visto» arrivati e li segna (e le risposte sui file della Raccolta da controllare).
    Restituisce i titoli segnati come visti."""
    if stop is not None and stop.is_set():
        return []
    try:
        arrivate = notifiche_tel.risposte()
    except Exception:
        return []
    if not arrivate:
        return []
    try:   # «Va bene» / «Lascia stare» sui file della Raccolta
        from core import raccolta
        raccolta.gestisci_risposte(arrivate, dopo_raccolta, app=app, stop=stop)
    except Exception:
        logging.exception("raccolta dal telefono")
    attesa = impostazioni.carica().get("tel_da_confermare") or {}
    fatti = []
    for testo in arrivate:
        if stop is not None and stop.is_set():
            break
        if not testo.startswith("visto:"):
            continue
        voce = attesa.pop(testo.split(":", 1)[1].strip(), None)
        if not voce:
            continue
        if voce["tipo"] == "episodio":
            visti.segna(voce["serie"], voce["stagione"], voce["episodio"], True, data="telefono")
            fatti.append(f"{voce['serie']} S{voce['stagione']:02d}E{voce['episodio']:02d}")
        else:   # come un film visto sulla TV: dal PC si cancella dal giorno dopo, non subito
            import datetime as dt
            d = visti.carica()
            d["film"][catalogo.chiave(voce["titolo"])] = {"nome": voce["titolo"], "anno": voce.get("anno"),
                                                          "data": dt.date.today().isoformat()}
            visti.salva(d)
            fatti.append(voce["titolo"])
        try:   # anche in Jellyfin, così lo vedi visto sulla TV
            from core import streaming
            item = streaming.id_elemento(voce["percorso"])
            if item:
                streaming.segna_visto(item)
        except Exception:
            logging.exception("visto dal telefono in Jellyfin")
    impostazioni.imposta("tel_da_confermare", attesa)
    return fatti
