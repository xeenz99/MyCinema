"""Visti quando guardi dal telefono con un lettore qualsiasi (VLC, Samsung…): MyCinema non può leggerlo da solo,
quindi quando copia un episodio o un film sull'S24 manda una notifica ntfy con il pulsante «✓ L'ho visto».
Toccandolo, MyCinema lo segna visto (anche in Jellyfin): così lo toglie dal telefono e copia il successivo.
"""
import logging
import secrets

from core import catalogo, impostazioni, notifiche_tel, visti


def chiedi(copiati):
    """copiati: [(rel sul telefono, percorso sul PC)] appena copiati. Una notifica per ogni video."""
    if not notifiche_tel.attive() or not impostazioni.carica().get("tel_chiedi_visto", True):
        return 0
    attesa = impostazioni.carica().get("tel_da_confermare") or {}
    n = 0
    for rel, percorso in copiati:
        a = catalogo.analizza(rel)
        if a.get("sottotitolo") or a.get("tipo") not in ("episodio", "film"):
            continue
        token = secrets.token_hex(4)
        if a["tipo"] == "episodio":
            eps = a.get("episodi") or [a.get("episodio")]
            voce = {"tipo": "episodio", "serie": a.get("serie"), "stagione": a.get("stagione"), "episodio": eps[0],
                    "percorso": percorso}
            nome = f"{a.get('serie')} S{a.get('stagione'):02d}E{eps[0]:02d}"
        else:
            voce = {"tipo": "film", "titolo": a.get("titolo"), "anno": a.get("anno"), "percorso": percorso}
            nome = a.get("titolo") or rel
        attesa[token] = voce
        notifiche_tel.invia_con_pulsante("Pronto sul telefono 📲", f"{nome}\nQuando l'hai finito, tocca «L'ho "
                                         "visto»: lo tolgo dal telefono e ti copio il successivo.", "✓ L'ho visto",
                                         f"visto:{token}")
        n += 1
    # tengo solo le ultime 200 richieste
    if len(attesa) > 200:
        attesa = dict(list(attesa.items())[-200:])
    impostazioni.imposta("tel_da_confermare", attesa)
    return n


def gestisci_risposte():
    """Legge i «✓ L'ho visto» arrivati e li segna. Restituisce i titoli segnati."""
    try:
        arrivate = notifiche_tel.risposte()
    except Exception:
        return []
    if not arrivate:
        return []
    attesa = impostazioni.carica().get("tel_da_confermare") or {}
    fatti = []
    for testo in arrivate:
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
