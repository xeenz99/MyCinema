"""Lavori che MyCinema fa da solo in sottofondo: lettura della libreria, uscite, pulizia, raccolta, saghe e PC sveglio.

Nessuna grafica: `app` è il programma (timer, notifiche, chiusura), le pagine leggono i dati da `archivio(app)`."""

import datetime as dt
import logging
import os
import threading
import time

from core import ciclo_vita, impostazioni, media, sincronizza


def cartella_media():
    c = impostazioni.carica().get("cartella_media") or sincronizza.carica_impostazioni().get("cartella_pc", "")
    return c


class Archivio:
    """Dati della libreria condivisi dalle pagine (calcolati una volta, aggiornati a richiesta)."""

    def __init__(self, app):
        self.app = app
        self.analisi, self.film, self.quando = None, [], None
        self.in_corso = False
        self.ascoltatori = []
        self.fase = ""         # cosa sta facendo adesso la lettura (per la schermata d'attesa)
        self.errore = ""       # perché l'ultima lettura non è riuscita ("" se va tutto bene)
        self.iniziata = 0       # quando è partita l'ultima lettura
        self.ultimo_tentativo = 0
        self.revisione_visione = max(getattr(self, 'revisione_visione', 0) + 1, time.monotonic_ns())
        self._blocco_aggiorna_visti = threading.Lock()

    def carica(self, forza=False):
        stop = getattr(self.app, "_chiusura", None)
        if stop is not None and stop.is_set():
            return
        cartella = cartella_media()
        if self.in_corso:
            # una lettura è già in corso (es. subito dopo la pulizia automatica): ne faccio un'altra appena
            # finisce, altrimenti un file appena cancellato resterebbe in libreria fino al giro successivo
            self.ancora = True
            return
        if not cartella or not os.path.isdir(cartella):
            self.errore = (f"La cartella della libreria non si apre: {cartella}. Se è su un disco esterno o di rete, "
                           "controlla che sia collegato.") if cartella else ""
            self.ultimo_tentativo = time.time()
            for fn in list(self.ascoltatori):
                fn()
            return
        self.in_corso = True
        self.errore = ""
        self.iniziata = self.ultimo_tentativo = time.time()
        self.fase = "Leggo i file della cartella…"

        def avanz(nome, i, n):
            self.fase = f"Controllo online: {nome} ({i} di {n})"

        def lavora():
            try:
                if stop is not None and stop.is_set():
                    return
                foto = {}
                self.analisi, self.film = media.analizza_libreria(cartella, avanz, forza, foto)
                if stop is not None and stop.is_set():
                    return
                _controlla_file_mancanti(self.app, cartella, foto)
                self.quando = dt.datetime.now()
                self.revisione_visione = max(getattr(self, 'revisione_visione', 0) + 1, time.monotonic_ns())
                from core import da_vedere, raccolta
                try:
                    raccolta.aggiorna_completamenti_notifiche(
                        self.analisi, getattr(self.app, "_notifiche_serie", None))
                except Exception:
                    logging.exception("Raccolta: verifica completamenti notifiche")
                from core import registri
                try:
                    arrivate = da_vedere.arrivati(self.analisi, self.film)
                except registri.Illeggibile:
                    logging.warning("Lista da recuperare occupata o illeggibile, nessuna modifica")
                    arrivate = []
                arrivate = raccolta.filtra_arrivi_lista(
                    arrivate, self.analisi, getattr(self.app, "_notifiche_serie", None))
                if arrivate:
                    nomi = [f"{v['nome']} S{v['stagione']:02d}E{v['episodio']:02d}" if v["tipo"] == "episodio"
                            else v["nome"] for v in arrivate]
                    self.app.after(0, lambda: self.app.notifica(
                        "Arrivati dalla tua lista", ", ".join(nomi[:3]) + (f" e altri {len(nomi) - 3}"
                                                                          if len(nomi) > 3 else "")))
            except Exception as exc:
                logging.exception("libreria")
                self.errore = str(exc) or exc.__class__.__name__
            finally:
                self.in_corso = False
                self.fase = ""
                if stop is None or not stop.is_set():
                    for fn in list(self.ascoltatori):
                        self.app.after(0, fn)
                    if getattr(self, "ancora", False):
                        self.ancora = False
                        self.app.after(0, self.carica)
            if stop is None or not stop.is_set():
                controlla_pulizia(self.app)
        ciclo_vita.avvia_thread(self.app, stop, lavora, nome="caricamento-libreria")


    def aggiorna_visti(self):
        """Rilegge i visti (veloce, senza ricontrollare online), avvisa le pagine e fa partire la pulizia automatica."""
        stop = getattr(self.app, "_chiusura", None)
        if (stop is not None and stop.is_set()) or self.in_corso or self.analisi is None:
            return False
        if not self._blocco_aggiorna_visti.acquire(blocking=False):
            return False

        def lavora():
            try:
                if stop is not None and stop.is_set():
                    return
                cancella_in_automatico(self.app, stop=stop)
                if stop is not None and stop.is_set():
                    return
                media.applica_visti(self.analisi)
                self.revisione_visione = max(getattr(self, 'revisione_visione', 0) + 1, time.monotonic_ns())
                for fn in list(self.ascoltatori):
                    if stop is None or not stop.is_set():
                        self.app.after(0, fn)
                if stop is None or not stop.is_set():
                    controlla_pulizia(self.app)
            finally:
                self._blocco_aggiorna_visti.release()
        try:
            if ciclo_vita.avvia_thread(self.app, stop, lavora, nome="aggiornamento-visti") is None:
                self._blocco_aggiorna_visti.release()
                return False
        except Exception:
            self._blocco_aggiorna_visti.release()
            raise
        return True

    def segna(self, serie, st, ep, visto, tranne=None):
        """Segna a mano un episodio come visto / non visto e aggiorna le pagine (tranne quella che l'ha chiesto,
        che si aggiorna da sola senza ridisegnarsi tutta)."""
        from core import visti
        visti.segna(serie, st, ep, visto)
        self.dopo_segna(tranne)

    def dopo_segna(self, tranne=None):
        if self.analisi is not None:
            media.applica_visti(self.analisi)
            self.revisione_visione = max(getattr(self, 'revisione_visione', 0) + 1, time.monotonic_ns())
        for fn in list(self.ascoltatori):
            if fn != tranne:
                fn()


def archivio(app):
    if not hasattr(app, "archivio_media"):
        app.archivio_media = Archivio(app)
    return app.archivio_media


def _controlla_file_mancanti(app, cartella, foto):
    """Advisory warning through the existing common notification pipeline."""
    from core import file_mancanti, lingua
    stop = getattr(app, "_chiusura", None)
    if (stop is not None and stop.is_set()) or file_mancanti.chiave(cartella) != file_mancanti.chiave(cartella_media()):
        return
    try:
        avvisi = file_mancanti.aggiorna(foto)
    except Exception:
        logging.exception("controllo file mancanti")
        return
    if not avvisi:
        return

    def consegna():
        consegnati = []
        for avviso in avvisi:
            if stop is not None and stop.is_set():
                break
            try:
                if not file_mancanti.attuale(avviso, cartella_media()):
                    continue
                app.notifica(lingua.t("files.missing_title"), lingua.t("files.missing_body", nome=avviso[3]))
                consegnati.append(avviso)
            except Exception:
                logging.exception("avviso file mancante")
        try:
            file_mancanti.conferma(consegnati)
        except Exception:
            logging.exception("conferma file mancanti")

    # Both callers run in background workers; avoid registry/stat I/O on the UI thread.
    # Serialize notification delivery to avoid two overlapping inventories announcing one absence.
    with file_mancanti.consegna:
        consegna()


def aggiungi_nuovi_in_lista(analisi, nuove):
    """Episodi appena usciti delle serie che stai seguendo (ne hai visto almeno uno) → «Da recuperare».
    Spariscono da soli dalla lista quando arrivano nella libreria."""
    from core import da_vedere
    per_nome = {s["nome"]: s for s in analisi}
    voci = []
    for data, nome, st, n, titolo in nuove:
        s = per_nome.get(nome)
        if not s or not s.get("n_visti"):
            continue
        i = s.get("info") or {}
        voci.append({"tipo": "episodio", "nome": nome, "stagione": st, "episodio": n, "titolo": titolo or "",
                     "uscita": data, "immagine": i.get("immagine"), "url": i.get("url"),
                     "tmdb_id": i.get("id") if i.get("fonte") == "tmdb" else None})
    return da_vedere.aggiungi(*voci) if voci else 0


def avvia_controllo_uscite(app, primo=120_000, ogni=6 * 3600 * 1000):
    """Ogni 6 ore controlla le uscite; la cancellazione automatica si arresta con MyCinema."""
    stop = getattr(app, "_chiusura", None)

    def chiusa():
        return stop is not None and stop.is_set()

    def controlla():
        if chiusa():
            return
        cartella = cartella_media()
        if cartella and os.path.isdir(cartella):
            def lavora():
                try:
                    if chiusa():
                        return
                    foto = {}
                    analisi, film = media.analizza_libreria(cartella, osservazione=foto)
                    if not chiusa():
                        _controlla_file_mancanti(app, cartella, foto)
                    if chiusa():
                        return
                    a = archivio(app)
                    if not a.in_corso:
                        a.analisi, a.film, a.quando = analisi, film, dt.datetime.now()
                    cancella_in_automatico(app, stop=stop)
                    if chiusa():
                        return
                    nuove = media.nuove_da_avvisare(analisi)
                    if nuove and impostazioni.carica().get("recupera_nuovi", True):
                        aggiungi_nuovi_in_lista(analisi, nuove)
                    if nuove and not chiusa():
                        testo = "; ".join(f"{s} S{st:02d}E{n:02d}" for _, s, st, n, _ in nuove[:3]) + (
                            f" e altri {len(nuove) - 3}" if len(nuove) > 3 else "")
                        app.notifica("Nuovi episodi usciti", testo)
                except Exception:
                    if not chiusa():
                        logging.exception("controllo uscite")
            ciclo_vita.avvia_thread(app, stop, lavora, nome="controllo-uscite-libreria")
        if not chiusa():
            ciclo_vita.programma(app, stop, ogni, controlla)
    if not chiusa():
        ciclo_vita.programma(app, stop, primo, controlla)


def cancella_in_automatico(app, stop=None):
    """L'anteprima confermata e la pulizia scrivono nella libreria a turni distinti."""
    from core import identificazioni, rinomina_identificazione
    if not rinomina_identificazione.BLOCCO.acquire(blocking=False):
        app._pulizia_in_attesa = True   # la riprova il guardiano, senza aspettare un altro titolo finito
        return
    try:
        # Dopo un’interruzione, la libreria deve poter essere ripristinata prima della pulizia.
        if identificazioni.spostamento_in_corso():
            app._pulizia_in_attesa = True
        else:
            cura_quarantena(app, stop)
            _cancella_in_automatico(app, stop)
    except (OSError, ValueError):
        logging.warning("Pulizia automatica sospesa: registro delle identificazioni non leggibile")
    finally:
        rinomina_identificazione.BLOCCO.release()


def cura_quarantena(app, stop=None):
    """Una cartella sola, e via da soli i video rimasti lì per i giorni scelti. Non mentre guardi o giochi."""
    from core import coordinatore, pulizia_visti
    cartella = cartella_media()
    if not cartella or getattr(app, "guardando", False) or coordinatore.in_gioco(app) or (stop is not None and stop.is_set()):
        return
    try:
        pulizia_visti.raccogli_quarantena(cartella)
        quanti, liberati = pulizia_visti.svuota_scadute(cartella, pulizia_visti.giorni_quarantena(), stop=stop)
    except (OSError, ValueError):
        logging.exception("quarantena non controllata")
        return
    if quanti:
        logging.info("quarantena: %s video scaduti eliminati, %s liberati", quanti, nome_libero(liberati))


def _cancella_in_automatico(app, stop=None):
    """Cancella i file maturi; interrompe prima di iniziare se MyCinema sta chiudendo."""
    from core import coordinatore, identificazioni, pulizia_visti, visti, profili, backup
    from contextlib import contextmanager
    if stop is not None and stop.is_set():
        return
    imp = impostazioni.carica()
    if not imp.get("auto_cancella", True):
        return
    if getattr(getattr(app, "archivio_media", None), "in_corso", False):
        app._pulizia_in_attesa = True
        return
    if getattr(app, "guardando", False) or coordinatore.in_gioco(app):
        # Mentre guardi (o giochi) niente cancellazioni: scrivono sul disco da cui arriva il video. Tutte insieme quando hai finito.
        if not getattr(app, "_pulizia_in_attesa", False):
            logging.info("stai guardando: la pulizia automatica aspetta che hai finito")
        app._pulizia_in_attesa = True
        return
    app._pulizia_in_attesa = False
    try:
        contesto = profili.contesto_attivo()
        storico = visti.carica(rigorosa=True)
        if storico.get("conflitto_inventario"):
            return
        if ostacolo := backup.ostacolo_pulizia():
            logging.warning("Pulizia automatica sospesa: %s", "serve un backup recente" if ostacolo == "backup" else "disco backup non indipendente o non verificato")
            return
        avanti = max(1, min(5, int(imp.get("auto_cancella_dopo", 1))))

        def voluti(elenco, scelte):
            """Episodi e titoli finiti si possono escludere ognuno per conto suo («Tutti», «Mai»)."""
            tiene_episodi, tiene_finiti = str(scelte.get("auto_cancella_dopo")) == "99", scelte.get("cancella_finiti") == "mai"
            return [v for v in elenco if not (tiene_finiti and (v.get("serie") == "Film" or v.get("fonte") == "serie finita")
                                              or tiene_episodi and v.get("serie") != "Film")]
        da_chiedere = []
        voci = pulizia_visti.da_cancellare_in_automatico(cartella_media(), avanti,
                                                         subito=imp.get("cancella_finiti") == "subito", da_chiedere=da_chiedere)
        voci, da_chiedere = voluti(voci, imp), voluti(da_chiedere, imp)
        with profili.mantieni_attivo():
            nuovi = pulizia_visti.aggiorna_da_decidere(da_chiedere) if profili.contesto_attivo() == contesto else []
        for da_soli in (False, True):
            elenco = [v for v in nuovi if bool(v.get("da_solo")) == da_soli]
            if not elenco or stop is not None and stop.is_set():
                continue
            nomi = ", ".join(v["titolo"] for v in elenco[:3]) + (f" e altri {len(elenco) - 3}" if len(elenco) > 3 else "")
            titolo, testo = (("Li hai visti davvero?", f"{nomi}: andati avanti da soli, senza che toccassi niente. Non li cancello finché non me lo dici in "
                              "Impostazioni › Spazio sul disco.") if da_soli else
                             ("Titoli recuperati: li cancello?", f"{nomi}. Dopo il ripristino di Windows risultano visti: "
                              "scegli in Impostazioni › Spazio sul disco se cancellarli o tenerli."))
            app.after(0, lambda titolo=titolo, testo=testo: app.notifica(titolo, testo))
        voci += pulizia_visti.residui_serie_finite(cartella_media())
        subito = imp.get("cancella_finiti") == "subito"
        with profili.mantieni_attivo():
            voci, annunciati = pulizia_visti.annuncia(voci, subito) if profili.contesto_attivo() == contesto else ([], [])
        if annunciati and (stop is None or not stop.is_set()):
            nomi = ", ".join(v["titolo"] for v in annunciati[:3]) + (f" e altri {len(annunciati) - 3}" if len(annunciati) > 3 else "")
            fra = "un'ora" if subito else "12 ore"
            app.after(0, lambda: app.notifica("Sto per cancellarli", f"{nomi}: li tolgo fra {fra}. "
                                                                    "Se vuoi tenerli, dillo in Impostazioni › Spazio sul disco."))
        for voce in voci:
            voce['identita_file'] = pulizia_visti.identita_file(voce['percorso'])
    except Exception:
        if stop is None or not stop.is_set():
            logging.exception("cancellazione automatica")
        return
    protetti = identificazioni.percorsi_protetti()
    if protetti:
        voci = [v for v in voci if identificazioni.percorso_canonico(v["percorso"]) not in protetti]
    if not voci or (stop is not None and stop.is_set()):
        return
    # La preferenza potrebbe essere cambiata mentre il disco veniva letto.
    voci = voluti(voci, impostazioni.carica())
    if not voci or not impostazioni.carica().get("auto_cancella", True):
        return
    @contextmanager
    def verifica(voce):
        with profili.mantieni_attivo(), visti._blocco:
            try:
                ammessa = (profili.contesto_attivo() == contesto
                           and visti.carica(rigorosa=True) == storico
                           and not storico.get("conflitto_inventario")
                           and pulizia_visti._norma(voce["percorso"]) not in
                           identificazioni.estendi_percorsi_da_tenere(pulizia_visti.tenuti(rigorosa=True))
                           and identificazioni.percorso_canonico(voce["percorso"]) not in identificazioni.percorsi_protetti()
                           and impostazioni.carica().get("auto_cancella", True) and bool(voluti([voce], impostazioni.carica()))
                           and impostazioni.carica().get("pulizia_cestino", True) is imp.get("pulizia_cestino", True)
                           and not getattr(app, "guardando", False)
                           and not coordinatore.in_gioco(app))
            except (OSError, ValueError, RuntimeError, TypeError):
                ammessa = False
            yield ammessa

    liberati, falliti = pulizia_visti.cancella(
        voci, imp.get("pulizia_cestino", True), cartella_media(), logging.info, stop=stop,
        verifica=verifica)
    if stop is not None and stop.is_set():
        return
    fatti = [v for v in voci if v not in [f[0] for f in falliti]]
    if fatti:
        nomi = ", ".join(v["titolo"] for v in fatti[:3]) + (f" e altri {len(fatti) - 3}" if len(fatti) > 3 else "")
        dove = "messi da parte" if imp.get("pulizia_cestino", True) else "eliminati"
        app.after(0, lambda: (app.notifica("Pulizia automatica", f"{nome_libero(liberati)} liberati ({dove}): {nomi}"),
                              archivio(app).carica()) if stop is None or not stop.is_set() else None)


def nome_libero(byte):
    from core import pulizia_visti
    return pulizia_visti.gb(byte)


def controlla_pulizia(app):
    """Se ci sono file già visti, lo dico (al massimo ogni 6 ore) la scelta è nell'avviso in cima alla Home."""
    if getattr(app, "_chiusura", None) is not None and app._chiusura.is_set():
        return
    from core import pulizia_visti
    imp = impostazioni.carica()
    if not imp.get("pulizia_chiedi", True):
        return
    if imp.get("auto_cancella", True):
        return   # si cancellano già da soli; a mano: Impostazioni › Spazio sul disco
    try:
        voci = pulizia_visti.da_avvisare(cartella_media())
    except Exception:
        logging.exception("pulizia visti")
        return
    attesa = pulizia_visti.avviso_in_attesa()
    if not voci and attesa and not getattr(app, "_pulizia_ricontrollo", False):
        app._pulizia_ricontrollo = True

        def ricontrolla():
            app._pulizia_ricontrollo = False
            from core import ciclo_vita
            ciclo_vita.avvia_thread(app, getattr(app, "_chiusura", None), lambda: controlla_pulizia(app), nome="gia-visti")
        app.after(0, lambda: app.after(int(attesa * 1000) + 5000, ricontrolla))
    if not voci:
        return
    peso = pulizia_visti.gb(sum(v["dimensione"] for v in voci))
    testo = f"{len(voci)} file che hai già visto occupano {peso}: apri CineFresh per scegliere se cancellarli."
    from core import notifiche_recenti
    if not notifiche_recenti.gia_detto("Già visti", testo):
        app.after(0, lambda: app.notifica("Già visti", testo))   # la scelta è nell'avviso in cima alla Home


def _riassunto(fatti):
    nomi = []
    for v in fatti:
        if v.get("tipo") == "episodio" and v.get("serie"):
            nomi.append(f"{v['serie']} S{v['stagione']:02d}E{v['episodio']:02d}")
        else:
            nomi.append(os.path.splitext(os.path.basename(v["nuovo"]))[0])
    return ", ".join(nomi[:3]) + (f" e altri {len(nomi) - 3}" if len(nomi) > 3 else "")


def accoda_home_raccolta(app, fatti):
    """Una richiesta di refresh per acquisizione, sul thread UI; Archivio accorpa le letture sovrapposte."""
    if fatti and not app._chiusura.is_set():
        app.after(0, lambda: archivio(app).carica() if not app._chiusura.is_set() else None)


def dopo_raccolta(app, fatti, avvisa=True):
    """Dopo aver portato file nuovi: la libreria si aggiorna, arriva un avviso."""
    if app._chiusura.is_set():
        return
    archivio(app).carica()
    if app._chiusura.is_set():
        return
    if avvisa:
        from core import raccolta
        if isinstance(getattr(app, "_notifiche_serie", None), raccolta.PianificatoreNotificheSerie):
            fatti = [v for v in fatti if not raccolta.episodio_notificabile(v) and not v.get("sottotitolo")]
        if fatti:
            app.notifica("Nuovi arrivi nella libreria", _riassunto(fatti))


def avvia_raccolta_automatica(app, primo_s=90):
    """La Raccolta parte quando nelle cartelle arriva o finisce un file (avvisi di Windows, senza rileggere le
    cartelle di continuo), più un controllo completo ogni 2 ore. Mentre guardi va avanti con quello che al video non serve."""
    from core import coordinatore, osserva, raccolta, tmdb

    def quali():
        if app._chiusura.is_set() or not impostazioni.carica().get("raccolta_auto", True):
            return []
        return [c["percorso"] for c in raccolta.cartelle()]

    def giro():
        if app._chiusura.is_set():
            return
        dest = raccolta.destinazione(cartella_media())
        if not (impostazioni.carica().get("raccolta_auto", True) and raccolta.cartelle() and dest
                and os.path.isdir(dest)):
            return
        completo, oss.completo = oss.completo, False
        c_e, fra = raccolta.da_fare(dest)
        if fra is not None:
            oss.ricontrolla_alle = time.time() + fra   # il momento giusto per il primo file che finisce
        if not c_e and not completo:
            return
        if raccolta.in_corso() or coordinatore.occupato(app, ignora="Raccolta"):
            oss.ricontrolla_alle, oss.completo = time.time() + 30, completo   # appena si libera
            return
        try:
            prima = sum(v.get("motivo") != tmdb.NON_RISPONDE for v in raccolta.stato()["da_controllare"].values())
            fatti, dubbi = raccolta.raccogli(dest, logging.info, stop=app._chiusura, app=app,
                                             dopo=lambda fatti: accoda_home_raccolta(app, fatti))
        except coordinatore.Occupato:
            oss.ricontrolla_alle, oss.completo = time.time() + 30, completo
            return
        except InterruptedError:
            if app._chiusura.is_set():
                return
            raise
        if app._chiusura.is_set():
            return
        if fatti:
            app.after(0, lambda: dopo_raccolta(app, fatti))
        in_attesa = [v for v in dubbi if v.get("motivo") == tmdb.NON_RISPONDE]
        if in_attesa:   # nessuno deve fare niente: riprovo fra 5 minuti, poi sempre più di rado
            senza_risposta[0] += 1
            quando = time.time() + min(3600, 300 * 2 ** (senza_risposta[0] - 1))
            oss.ricontrolla_alle, oss.completo = min(filter(None, (oss.ricontrolla_alle, quando))), True
            dubbi = [v for v in dubbi if v not in in_attesa]
        else:
            senza_risposta[0] = 0
        if len(dubbi) > prima:
            app.after(0, lambda: app.notifica("Raccolta: da controllare",
                                              f"{len(dubbi) - prima} file nuovi aspettano una conferma"))
            try:   # sul telefono, con «Va bene» e «Lascia stare»
                raccolta.avvisa_telefono(dubbi, app=app, stop=app._chiusura)
            except Exception:
                logging.exception("raccolta: avviso sul telefono")

    senza_risposta = [0]
    oss = osserva.Osservatore(quali, giro, primo_s=primo_s)
    app.osservatore_raccolta = oss
    if not app._chiusura.is_set():
        oss.start()


def ancora_da_vedere(app):
    """I file di film ed episodi che il profilo attivo non ha ancora visto; vuoto se non si può sapere (allora non si corregge niente)."""
    from core import visti
    try:
        a, d = archivio(app), visti.carica()
        fuori = {p for t, anno, p in a.film or [] if not visti.film_visto(d, t, anno)}
        for s in a.analisi or []:
            gia = visti.episodi_visti(d, s["nome"], s.get("alias", []))
            fuori |= {p for st, eps in s.get("locale", {}).items() for ep, p in eps.items() if isinstance(p, str) and (st, ep) not in gia}
        return fuori
    except Exception:
        logging.exception("sigle: visti non leggibili")
        return set()


def avvia_sigle(app, primo=6 * 60_000, ogni=10 * 60_000):
    """Sigle e code con priorità al player e budget tra estrazioni."""
    from core import coordinatore, proporzioni, segmenti
    cache = segmenti.Impronte()
    prima_film = False

    def lavora():
        nonlocal prima_film
        fermo = threading.Event()
        osservatore = None
        try:
            a = archivio(app)
            ritmo = coordinatore.RitmoAnalisi(fermo)

            def aggiorna():
                ritmo.guardando = in_visione_ovunque(app)
                if app._chiusura.is_set() or coordinatore.in_gioco(app) or (ritmo.guardando and not coordinatore.basso_regime()):
                    fermo.set()
                return not fermo.is_set()

            if a.in_corso or not aggiorna() or (not ritmo.guardando and sta_per_riposare()):
                return
            serie = a.analisi or []
            da_vedere = ancora_da_vedere(app)
            formati = proporzioni.da_fare(sorted(da_vedere))
            if not segmenti.da_fare(serie) and not segmenti.film_da_fare(a.film) and not segmenti.da_migliorare(serie) and not formati:
                return

            def sorveglia():
                while not fermo.wait(1):
                    aggiorna()

            from core import attivita
            with coordinatore.lavoro("Cerco sigle e titoli di coda", app, app._chiusura) as lav:
                if not aggiorna():
                    return
                osservatore = threading.Thread(target=sorveglia, daemon=True, name="sigle-sorveglia")
                osservatore.start()
                fine = time.monotonic() + 5 * 60

                def avanti():
                    return aggiorna() and time.monotonic() < fine and (ritmo.guardando or not sta_per_riposare())

                def episodi():
                    segmenti.lavora(serie, fermo, lambda nome, st: attivita.dettaglio(lav, f"{nome} S{int(st):02d}"),
                                    massimo=3, ritmo=ritmo, cache=cache, avanti=avanti)
                    if avanti():   # dopo i nuovi: quelli già segnati si completano, non si rifanno
                        segmenti.migliora(serie, fermo, lambda nome, st: attivita.dettaglio(lav, f"{nome} S{int(st):02d}"),
                                          massimo=20, ritmo=ritmo, cache=cache, avanti=avanti, da_vedere=da_vedere)

                def film():
                    segmenti.lavora_film(a.film, fermo, lambda nome: attivita.dettaglio(lav, nome),
                                         massimo=5, ritmo=ritmo, avanti=avanti, da_vedere=da_vedere)

                # Alternate who receives the first budget; never cancel a decoder merely for playback.
                lavori = (film, episodi) if prima_film else (episodi, film)
                prima_film = not prima_film
                for lavoro in lavori:
                    if avanti():
                        lavoro()
                if avanti():   # per ultimo: serve solo a chi sceglie un formato immagine
                    proporzioni.lavora(formati, fermo, lambda nome: attivita.dettaglio(lav, nome), massimo=20, ritmo=ritmo, avanti=avanti)
                if not fermo.is_set():
                    segmenti.togli_persi()
        except (coordinatore.Occupato, InterruptedError):
            return
        except Exception:
            logging.exception("ricerca delle sigle")
        finally:
            fermo.set()
            if osservatore is not None:
                osservatore.join(2)

    def giro():
        if app._chiusura.is_set():
            return
        ciclo_vita.avvia_thread(app, app._chiusura, lavora, nome="sigle")
        app.after(ogni, giro)
    app.after(primo, giro)


def sta_per_riposare():
    """Nessuno usa il PC da quanto basta per mandarlo a riposo: non si comincia un altro lavoro lungo che lo terrebbe acceso."""
    from core import pc
    imp = impostazioni.carica()
    if notte_acceso(imp, time.time()):
        return False
    notte = di_notte(imp, time.time())
    scelta = str(imp.get("riposo_min", "30 min")).split()[0]
    if notte is None and (not imp.get("sospendi_da_solo", True) or not scelta.isdigit()):
        return False
    return pc.secondi_inattivo() >= (notte[1] if notte else int(scelta)) * 60


def file_da_pesare(app):
    """Tutti i video, prima quelli lasciati a metà, poi quelli arrivati da poco; i già visti per ultimi."""
    from core import visti
    a, d = archivio(app), visti.carica()
    ui = getattr(app, "ui", None)
    try:
        a_meta = {os.path.normcase(v["percorso"]) for v in ui.dati._attivita().get("continua") or [] if v.get("percorso")} if ui is not None else set()
    except Exception:
        a_meta = set()
    voci = [(p, visti.film_visto(d, t, anno)) for t, anno, p in a.film or []]
    for s in a.analisi or []:
        gia = visti.episodi_visti(d, s["nome"], s.get("alias", []))
        voci += [(p, (st, ep) in gia) for st, eps in s.get("locale", {}).items() for ep, p in eps.items() if isinstance(p, str)]

    def ordine(v):
        try:
            nuovo = os.path.getmtime(v[0])
        except OSError:
            nuovo = 0
        return os.path.normcase(v[0]) not in a_meta, v[1], -nuovo
    return [p for p, _ in sorted(voci, key=ordine)]


DIFETTI = {"vuoto": "non contiene video", "incompleto": "finisce prima della fine", "rovinato": "ha parti rovinate", "muto": "non ha l'audio", "illeggibile": "non si riesce a leggere"}


def _avvisa_difetti(app, percorsi):
    """Deliver up to three outstanding faults even when no new analyses remain."""
    from core import peso
    avvisi = peso.avvisi_pendenti(percorsi)
    if not avvisi or app._chiusura.is_set():
        return

    def consegna():
        consegnati = []
        for p, firma, difetto in avvisi:
            if app._chiusura.is_set():
                break
            if not peso.avviso_attuale(p, firma, difetto):
                continue
            testo = f"{os.path.splitext(os.path.basename(p))[0]}: {DIFETTI.get(difetto, 'ha un problema')}. Meglio controllarlo prima di guardarlo."
            try:
                app.notifica("Un video ha un problema", testo)
            except Exception:
                logging.exception("avviso di un video con un problema")
            else:
                consegnati.append((p, firma, difetto))
        try:
            peso.conferma_avvisi(consegnati)
        except OSError:
            logging.exception("conferma degli avvisi dei video")

    app.after(0, consegna)


def avvia_pesi(app, primo=8 * 60_000, ogni=5 * 60_000):
    """Analisi e anteprime a turno, anche durante una visione a basso regime."""
    from core import anteprime, cartelli, coordinatore, impostazioni, peso
    prossimo = 0

    def lavora():
        nonlocal prossimo
        fermo = threading.Event()
        osservatore = None
        try:
            a = archivio(app)
            ritmo = coordinatore.RitmoAnalisi(fermo)

            def aggiorna():
                ritmo.guardando = in_visione_ovunque(app)
                if app._chiusura.is_set() or coordinatore.in_gioco(app) or (ritmo.guardando and not coordinatore.basso_regime()):
                    fermo.set()
                return not fermo.is_set()

            if a.in_corso or not (a.film or a.analisi) or not aggiorna() or (not ritmo.guardando and sta_per_riposare()):
                return
            tutti = file_da_pesare(app)
            immagini = tutti if impostazioni.carica().get("anteprime_barra", True) else []
            da_fare = peso.da_fare(tutti)
            if not da_fare and not cartelli.da_fare(tutti) and not anteprime.da_fare(immagini):
                _avvisa_difetti(app, tutti)
                return

            def sorveglia():
                while not fermo.wait(1):
                    aggiorna()

            from core import attivita
            with coordinatore.lavoro("Controllo i video", app, app._chiusura) as lav:
                if not aggiorna():
                    return
                osservatore = threading.Thread(target=sorveglia, daemon=True, name="pesi-sorveglia")
                osservatore.start()
                fine = time.monotonic() + 5 * 60  # budget tra file, non interrompe un file in lavorazione

                def avanti():
                    return aggiorna() and time.monotonic() < fine and (ritmo.guardando or not sta_per_riposare())

                def dettaglio(p):
                    attivita.dettaglio(lav, os.path.basename(p))

                anteprime.fai_posto(immagini)
                code = [(anteprime, iter(p for p in immagini if anteprime.da_fare([p]))),
                        (peso, iter(da_fare)),
                        (cartelli, iter(p for p in tutti if cartelli.da_fare([p])))]
                attive = [True] * len(code)
                while any(attive) and avanti():
                    i = prossimo
                    prossimo = (prossimo + 1) % len(code)
                    if not attive[i]:
                        continue
                    modulo, coda = code[i]
                    p = next(coda, None)
                    if p is None:
                        attive[i] = False
                        continue
                    esito = modulo.lavora([p], fermo, avanti, dettaglio, ritmo=ritmo)
                    if modulo is anteprime and esito is False:
                        attive[i] = False
                if not fermo.is_set():
                    peso.togli_persi()
            _avvisa_difetti(app, tutti)
        except (coordinatore.Occupato, InterruptedError):
            return
        except Exception:
            logging.exception("controllo dei video")
        finally:
            fermo.set()
            if osservatore is not None:
                osservatore.join(2)

    def giro():
        if app._chiusura.is_set():
            return
        ciclo_vita.avvia_thread(app, app._chiusura, lavora, nome="pesi")
        app.after(ogni, giro)
    app.after(primo, giro)


def in_visione_ovunque(app):
    """Si sta guardando qualcosa su qualunque dispositivo: segnale di priorità al player."""
    return bool(getattr(app, "guardando", False)) or _player_protegge_riposo(app)


def qualcuno_collegato(app, secondi=180):
    """Un telefono o una TV ha MyCinema aperto, anche senza guardare niente."""
    ui = getattr(app, "ui", None)
    try:
        return ui is not None and bool(ui.telefono_attivo(max(60, secondi)))
    except Exception:
        logging.debug("telefono collegato", exc_info=True)
        return True


def di_notte(imp, adesso):
    """Che cosa fare adesso se il PC resta fermo: ("Sospendi" o "Spegni", minuti), None se vale la regola del giorno."""
    from core import sonno
    notte = str(imp.get("notte", "Sospendi"))
    if notte not in ("Sospendi", "Spegni") or not sonno.e_notte(imp, adesso):
        return None
    try:
        return notte, max(1, int(str(imp.get("notte_min", "20 min")).split()[0]))
    except (ValueError, IndexError):
        return notte, 20


def regola_riposo(imp, adesso):
    """Che cosa fa MyCinema se il PC resta fermo adesso: ("Sospendi" o "Spegni", minuti), None se non lo ferma lui."""
    notte = di_notte(imp, adesso)   # vale anche se di giorno il PC non va mai a riposo
    if notte or notte_acceso(imp, adesso):
        return notte
    scelta = str(imp.get("riposo_min", "30 min")).split()[0]
    return ("Sospendi", int(scelta)) if imp.get("sospendi_da_solo", True) and scelta.isdigit() else None


def notte_acceso(imp, adesso):
    """È notte e il PC deve restare acceso: MyCinema non lo ferma, e non lo lascia fermare a Windows. Di giorno vale la regola del giorno."""
    from core import sonno
    return str(imp.get("notte", "Sospendi")) == "Resta acceso" and sonno.e_notte(imp, adesso)


def _player_protegge_riposo(app):
    """Check live player sessions, including PiP and the existing short-pause grace."""
    try:
        from core import riprese
        ui = getattr(app, "ui", None)
        player = getattr(ui, "_player", None)
        return player is not None and player.in_uso() or riprese.in_uso()
    except Exception:
        logging.debug("stato player per il riposo", exc_info=True)
        return True  # Unknown player state must not authorize automatic sleep.


def _programma_sospensione(app, stop, spegni=False):
    from core import pc, spegnimento
    if stop.is_set() or _player_protegge_riposo(app):
        return
    if spegni:
        spegnimento.avvia(app, stop=stop)
        return

    def sospendi():
        # Playback may have started since the worker queued this UI callback.
        if not stop.is_set() and not _player_protegge_riposo(app):
            pc.sospendi()

    app.after(0, sospendi)


def prepara_player(app):
    """La scheda video si prova adesso: dopo l'accensione il primo video aspettava quella prova, dai 4 ai 15 secondi."""
    from core import ciclo_vita, controllo_file, conversione

    def lavora():
        ffmpeg = controllo_file._strumento("ffmpeg")
        if ffmpeg:
            conversione.capacita(ffmpeg)
    ciclo_vita.avvia_thread(app, getattr(app, "_chiusura", None), lavora, nome="prova-scheda-video")


def avvia_guardiano_streaming(app, primo=30_000, stop=None):
    """Ogni minuto: se si sta guardando qualcosa, il PC non va a riposo.

    I lavori e i timer si fermano quando viene chiusa l'app.
    """
    from core import pc
    stop = stop or getattr(app, "_chiusura", None) or threading.Event()
    stato = {"sveglio": False}

    stato["ultimo"] = time.time()
    stato["risveglio"] = None

    def torna_a_dormire():
        """Se il PC si è svegliato (per esempio accendendo la TV) e per qualche minuto nessuno lo usa,
        lo rimetto in sospensione senza aspettare il riposo normale."""
        if stop.is_set():
            return
        adesso = time.time()
        if adesso - stato["ultimo"] > 150:   # il controllo ogni minuto è saltato: il PC dormiva
            logging.info("il PC ha dormito per %d minuti", (adesso - stato["ultimo"]) // 60)
            lavori = getattr(getattr(getattr(app, "ui", None), "pagine", None), "lavori", None)
            if lavori is not None:
                lavori.pausa(adesso - stato["ultimo"])   # il sonno del PC non è tempo di lavoro
            stato["risveglio"] = adesso
            stato["usato"] = False
        stato["ultimo"] = adesso
        r = stato.get("risveglio")
        if not r or stato.get("usato"):
            return
        if notte_acceso(impostazioni.carica(), adesso):
            stato["usato"] = True   # deve restare acceso: finita la notte vale il riposo normale
            return
        da_quando = adesso - r
        if _player_protegge_riposo(app) or pc.secondi_inattivo() < da_quando - 5 or qualcuno_collegato(app, da_quando):
            stato["usato"] = True   # qualcuno l'ha usato: da qui vale il riposo normale
            return
        minuti = int(str(impostazioni.carica().get("torna_a_dormire_min", "5")).split()[0])
        if da_quando >= minuti * 60 and not stop.is_set():
            stato["risveglio"] = None
            logging.info("risvegliato e non usato: torno in sospensione")
            _programma_sospensione(app, stop, spegni=(di_notte(impostazioni.carica(), adesso) or ("",))[0] == "Spegni")

    def spegni_se_dormiva():
        """Di notte «Spegni», ma il PC è andato a dormire prima che la notte cominciasse: un PC che dorme non può spegnersi.
        All'inizio della notte si sveglia un momento e, se non c'è nessuno e non sta lavorando, si spegne."""
        from core import attivita as reg, raccolta as rac, sonno
        adesso, imp = time.time(), impostazioni.carica()
        dormiva = adesso - stato.get("giro_notte", adesso) > 150
        stato["giro_notte"] = adesso
        spegne = str(imp.get("notte", "Sospendi")) == "Spegni"
        prossima = sonno.prossima_notte(imp, adesso) if spegne else None
        pc.sveglia_alle(prossima)
        if dormiva:
            sveglia, stato["sveglia_per_spegnere"] = stato.get("sveglia_notte"), None
            if spegne and sveglia and -5 <= adesso - sveglia < 300:
                stato["sveglia_per_spegnere"] = adesso
        stato["sveglia_notte"] = prossima
        svegliato = stato.get("sveglia_per_spegnere")
        if not svegliato or adesso - svegliato < 45:
            return
        if (pc.secondi_inattivo() < adesso - svegliato - 5 or _player_protegge_riposo(app) or qualcuno_collegato(app, adesso - svegliato)
                or adesso - svegliato > 30 * 60):
            stato["sveglia_per_spegnere"] = None   # c'è qualcuno: vale la regola di ogni notte
            return
        if reg.adesso()[0] or rac.in_corso():
            return   # finisce il lavoro, poi si spegne
        stato["sveglia_per_spegnere"] = None
        logging.info("il PC dormiva già all'inizio della notte: si è svegliato per spegnersi")
        _programma_sospensione(app, stop, spegni=True)

    from core import sonno
    sorvegliante = sonno.Guardiano()
    blocco_sonno = threading.Lock()

    def controlla_sonno(svelto=False):
        from core import dispositivi
        dati = getattr(getattr(app, "ui", None), "dati", None)
        if stop.is_set() or dati is None:
            return
        try:
            with blocco_sonno:
                azioni = sorvegliante.controlla(sonno.sessioni_nostre(dispositivi.elenco(), dati._voce_ripresa, dati._coda_di, dati._salti_di))
        except Exception:
            logging.exception("controllo di «Sei sveglio?»")
            return
        if stop.is_set():
            return
        veloce = False
        for tipo, sid, seg in azioni:
            if stop.is_set():
                return
            if tipo == "film":
                try:
                    dispositivi.ordina(sid[3:], {"ordine": "sonno", "tipo": "film", "quarto": seg["quarto"]})
                    logging.info("film a %d/4: messo in pausa per «Sei sveglio?»", seg["quarto"])
                except Exception:
                    logging.exception("pausa film")
                continue
            if tipo == "chiedi":
                try:
                    dispositivi.ordina(sid[3:], {"ordine": "sonno", "tipo": "chiedi", "titolo": seg["titolo"]})
                    logging.info("%s è partito da solo: chiedo «Sei sveglio?»", seg["titolo"])
                except Exception:
                    logging.exception("sei sveglio")
                veloce = True
                continue
            try:
                qui = sonno.titolo_di(seg["item"])
                dispositivi.ordina(sid[3:], {"ordine": "sonno", "tipo": "pausa", "segno": dict(
                    qui, posizione=round(seg["posizione"], 1), nome=app.ui.nome_video(qui),
                    avanti=[sonno.titolo_di(i) for i in dict.fromkeys(seg["andati_avanti"][:-1])])})
            except Exception:
                logging.exception("pausa sonno")
            logging.info("nessuna risposta a «Sei sveglio?»: in pausa, si torna a %s", seg["titolo"])
            # subito: il punto dov'eri torna da riprendere e niente risulta visto (né da cancellare)
            try:
                dati.torna_dove_eri(seg)
                seg["ripristinato"] = True
                sonno.aggiorna_segnalibro(seg)
            except Exception:
                logging.exception("torna al segnalibro")
            app.after(0, lambda seg=seg: (app.notifica(
                "Ti sei addormentato? 😴", f"Ho messo in pausa su {seg['dispositivo']} e rimesso {seg['titolo']} "
                                          "dove eri arrivato."), archivio(app).aggiorna_visti()))
        if veloce and not svelto and not stop.is_set():   # per un minuto e mezzo guardo ogni 5 secondi se premi pausa/play
            def giro(n):
                if n > 0 and not stop.is_set():
                    controlla_sonno(svelto=True)
                    if n > 1 and not stop.is_set():
                        ciclo_vita.programma_timer(app, stop, 5000, lambda: giro(n - 1))
            ciclo_vita.programma_timer(app, stop, 5000, lambda: giro(18))

    def sospendi_se_fermo():
        """Il PC non lavora (nessuno lo usa, nessuno guarda, nessun lavoro, niente a schermo intero) da quanto
        scelto in «Riposo dopo»: lo sospendo io, anche se un programma tiene sveglio Windows."""
        if stop.is_set():
            return
        adesso = time.time()
        if adesso - stato.get("giro_sosp", adesso) > 150:   # il controllo è saltato: il PC dormiva
            stato["svegliato"] = adesso
        stato["giro_sosp"] = adesso
        imp = impostazioni.carica()
        stato.setdefault("avvio", adesso)
        regola = regola_riposo(imp, adesso)
        if regola is None:
            return
        fine, minuti = regola
        # appena acceso o appena svegliato (dalla TV): do il tempo di aprire MyCinema; dopo il risveglio decide
        # «torna a dormire»
        if adesso - stato.setdefault("avvio", adesso) < 10 * 60:
            return
        r = max(stato.get("risveglio") or 0, stato.get("svegliato") or 0)
        if r and adesso - r < max(minuti * 60, 10 * 60):
            return
        if stop.is_set() or pc.secondi_inattivo() < minuti * 60:
            stato["sveglio_per"] = ""
            return

        def resta(motivo):
            """Nel registro, una volta per motivo: così si sa perché il PC non è andato a riposo."""
            if stato.get("sveglio_per") != motivo:
                stato["sveglio_per"] = motivo
                logging.info("PC fermo da %d minuti, resta acceso: %s", minuti, motivo)
        from core import attivita as reg, raccolta as rac
        lavori = reg.adesso()[0]
        if lavori or rac.in_corso():
            return resta("sta lavorando" + (f" ({lavori[0]['testo']})" if lavori else ""))
        if getattr(app, "guardando", False) or _player_protegge_riposo(app):
            return resta("si sta guardando qualcosa")
        # chi usa MyCinema dal telefono (anche solo per sfogliare) o guarda col player non deve trovarsi il PC a riposo
        try:
            ui = getattr(app, "ui", None)
            if ui is not None and ui.telefono_attivo(max(minuti, 10) * 60):
                return resta("un telefono o una TV sta usando CineFresh")
        except Exception:
            logging.debug("telefono/player per il riposo", exc_info=True)
        if pc.schermo_intero_attivo():
            return resta("c'è un programma a schermo intero")
        logging.info("PC fermo da %d minuti: %s", minuti, "lo spengo" if fine == "Spegni" else "lo sospendo")
        stato["ultimo"] = stato["svegliato"] = time.time()   # se lo spegnimento viene annullato non riparte al minuto dopo
        _programma_sospensione(app, stop, spegni=fine == "Spegni")

    blocco_ciclo = threading.Lock()

    def controlla():
        if stop.is_set():
            return
        if not blocco_ciclo.acquire(blocking=False):
            if not stop.is_set():
                ciclo_vita.programma(app, stop, 60_000, controlla)
            return

        def lavora_davvero():
            if stop.is_set():
                return
            controlla_sonno()
            if stop.is_set():
                return
            try:
                spegni_se_dormiva()
            except Exception:
                logging.exception("spegnimento all'inizio della notte")
            if stop.is_set():
                return
            if impostazioni.carica().get("torna_a_dormire", True):
                try:
                    torna_a_dormire()
                except Exception:
                    logging.exception("torna a dormire")
            if stop.is_set():
                return
            try:
                sospendi_se_fermo()
            except Exception:
                logging.exception("sospendi da solo")
            if stop.is_set():
                return
            if stato.get("giri", 0) % 15 == 0:   # riepilogo della settimana sul telefono (domenica sera)
                try:
                    from core import riepilogo
                    if riepilogo.da_mandare():
                        riepilogo.manda(archivio(app).analisi)
                except Exception:
                    logging.exception("riepilogo settimana")
            if stop.is_set():
                return
            if stato.get("giri", 0) % 2 == 0:   # ogni 2 minuti: «✓ L'ho visto» toccati sul telefono
                try:
                    from core import visti_telefono
                    fatti = visti_telefono.gestisci_risposte(
                        lambda portati: app.after(0, lambda: dopo_raccolta(app, portati, avvisa=False)),
                        app=app, stop=stop)
                    if fatti:
                        logging.info("visti dal telefono: %s", ", ".join(fatti))
                        app.after(0, lambda: app.notifica("Visto dal telefono ✓", ", ".join(fatti)))
                        archivio(app).aggiorna_visti()
                except Exception:
                    logging.exception("visti dal telefono")
            if stop.is_set():
                return
            guardava, ora_guarda = stato.get("guardava", False), _player_protegge_riposo(app)
            stato["guardava"] = ora_guarda
            if ora_guarda:
                stato["ultima_visione"] = time.time()
            # mentre guardi, le copie e le scansioni pesanti aspettano (finché non smetti da 5 minuti)
            app.guardando = ora_guarda or time.time() - stato.get("ultima_visione", 0) < 300
            # gioco (o video) a schermo intero su questo PC: come mentre guardi. Resta «in gioco» 2 minuti dopo, per i caricamenti.
            try:
                schermo = pc.schermo_intero_attivo()
            except Exception:
                schermo = False
            if schermo:
                stato["ultimo_gioco"] = time.time()
            app.gioco = schermo or time.time() - stato.get("ultimo_gioco", 0) < 120
            modo = "gioco" if app.gioco else ("guarda" if app.guardando else None)
            if not modo and getattr(app, "_pulizia_in_attesa", False) and not stop.is_set():
                logging.debug("PC libero: riprovo la pulizia automatica rimandata")
                try:   # una sola volta per tutta la serata
                    cancella_in_automatico(app, stop=stop)
                except Exception:
                    logging.exception("pulizia automatica rimandata")
            imp = impostazioni.carica()
            # Quando c'è una regola di MyCinema decide lui, non Windows, che ha gli stessi minuti del giorno ma non sa di telefoni, TV e
            # lavori: chiuso il video sulla TV addormentava il PC mentre lo si riprendeva dal telefono, e di notte con «Spegni» arrivava prima.
            adesso, segue = time.time(), bool(imp.get("sveglio_streaming", True))
            guardando = bool(segue and ora_guarda) or notte_acceso(imp, adesso) or bool(regola_riposo(imp, adesso) and (segue or not ora_guarda))
            stato["giri"] = stato.get("giri", 0) + 1
            if guardava and not ora_guarda or stato["giri"] % 60 == 0:
                archivio(app).aggiorna_visti()   # hai appena finito di guardare (o, per sicurezza, ogni ora)
            if guardando != stato["sveglio"]:
                stato["sveglio"] = guardando
                def aggiorna_riposo():
                    if not stop.is_set():
                        pc.tieni_sveglio(guardando)
                app.after(0, aggiorna_riposo)   # va chiamato dal thread principale

        def lavora():
            try:
                lavora_davvero()
            finally:
                blocco_ciclo.release()

        if stop.is_set():
            blocco_ciclo.release()
            return
        try:
            ciclo_vita.avvia_thread(app, stop, lavora, nome="guardiano-streaming")
        except Exception:
            blocco_ciclo.release()
            raise
        if not stop.is_set():
            ciclo_vita.programma(app, stop, 60_000, controlla)
    if not stop.is_set():
        ciclo_vita.programma(app, stop, primo, controlla)
