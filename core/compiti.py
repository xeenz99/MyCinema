"""Lavori che MyCinema fa da solo in sottofondo: lettura della libreria, uscite, pulizia, raccolta, saghe e PC sveglio.

Nessuna grafica: `app` è il programma (timer, notifiche, chiusura), le pagine leggono i dati da `archivio(app)`."""

import datetime as dt
import logging
import os
import threading
import time

from core import ciclo_vita, impostazioni, media, sincronizza, tmdb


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
        self.attivita = None   # da Jellyfin: {"visti", "continua", "prossimi"}
        self.fase = ""         # cosa sta facendo adesso la lettura (per la schermata d'attesa)
        self.errore = ""       # perché l'ultima lettura non è riuscita ("" se va tutto bene)
        self.iniziata = 0       # quando è partita l'ultima lettura
        self.ultimo_tentativo = 0
        self.revisione_visione = max(getattr(self, 'revisione_visione', 0) + 1, time.monotonic_ns())
        self._blocco_aggiorna_visti = threading.Lock()
        self._ultimo_aggiorna_visti = -float('inf')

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
        self.fase = "Leggo cosa hai guardato su Jellyfin…"

        def avanz(nome, i, n):
            self.fase = f"Controllo online: {nome} ({i} di {n})"

        def lavora():
            try:
                if stop is not None and stop.is_set():
                    return
                self._leggi_jellyfin()
                if stop is not None and stop.is_set():
                    return
                self.fase = "Leggo i file della cartella…"
                self.analisi, self.film = media.analizza_libreria(cartella, avanz, forza)
                if stop is not None and stop.is_set():
                    return
                self.quando = dt.datetime.now()
                self.revisione_visione = max(getattr(self, 'revisione_visione', 0) + 1, time.monotonic_ns())
                from core import da_vedere, raccolta
                try:
                    raccolta.aggiorna_completamenti_notifiche(
                        self.analisi, getattr(self.app, "_notifiche_serie", None))
                except Exception:
                    logging.exception("Raccolta: verifica completamenti notifiche")
                arrivate = da_vedere.arrivati(self.analisi, self.film)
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
                from core import streaming
                streaming.sincronizza_profili_non_attivi(stop=stop)
        ciclo_vita.avvia_thread(self.app, stop, lavora, nome="caricamento-libreria")


    def _leggi_jellyfin(self, solo_lettura=False):
        """Quello che hai guardato su Jellyfin: lo aggiungo ai visti del profilo originario."""
        from core import streaming, visti, profili
        contesto = profili.contesto_attivo()
        attivita = None
        try:
            attivita = streaming.attivita_jellyfin(solo_lettura=True) if solo_lettura else streaming.attivita_jellyfin()
            if contesto != profili.contesto_attivo():
                streaming.riprova_non_visti(attivita)
                return 0
            # Titoli di coda confermati anche sotto il 90% della durata.
            if not solo_lettura and attivita and streaming.visti_ai_titoli_di_coda(attivita, logging.info):
                streaming.riprova_non_visti(attivita)
                attivita = streaming.attivita_jellyfin()
            with profili.mantieni_attivo():
                if contesto != profili.contesto_attivo():
                    streaming.riprova_non_visti(attivita)
                    return 0
                if attivita is None:
                    return 0
                nuovi = visti.unisci_jellyfin(attivita)
                self.attivita = attivita
                return nuovi
        except Exception:
            streaming.riprova_non_visti(attivita)
            logging.exception("jellyfin visti")
            return 0

    def aggiorna_visti(self, sempre=False, intervallo=0):
        """Solo i visti (veloce, senza ricontrollare online). Avvisa le pagine se è cambiato qualcosa."""
        stop = getattr(self.app, "_chiusura", None)
        if (stop is not None and stop.is_set()) or self.in_corso or self.analisi is None:
            return

        if not self._blocco_aggiorna_visti.acquire(blocking=False):
            return False
        if time.monotonic() - self._ultimo_aggiorna_visti < intervallo:
            self._blocco_aggiorna_visti.release()
            return False
        self._ultimo_aggiorna_visti = time.monotonic()

        def lavora():
            blocco_player = getattr(getattr(self.app, "ui", None), "_rilettura_player_lock", None)
            preso = blocco_player is None or blocco_player.acquire(blocking=False)
            try:
                if not preso or (stop is not None and stop.is_set()):
                    return
                if intervallo:
                    lavora_davvero()
                else:
                    from core import attivita as reg
                    with reg.lavoro("Jellyfin: aggiorno i visti"):
                        lavora_davvero()
            finally:
                if preso and blocco_player is not None:
                    blocco_player.release()
                self._blocco_aggiorna_visti.release()

        def lavora_davvero():
            if stop is not None and stop.is_set():
                return
            from core import profili
            contesto = profili.contesto_attivo()
            prima = self.attivita
            nuovi = self._leggi_jellyfin(solo_lettura=True) if intervallo else self._leggi_jellyfin()
            if contesto != profili.contesto_attivo() or (stop is not None and stop.is_set()):
                return
            if nuovi:
                if intervallo:
                    self.app._pulizia_in_attesa = True
                else:
                    cancella_in_automatico(self.app, stop=stop)
            if stop is not None and stop.is_set():
                return
            if nuovi or sempre or prima != self.attivita:
                media.applica_visti(self.analisi)
                self.revisione_visione = max(getattr(self, 'revisione_visione', 0) + 1, time.monotonic_ns())
                for fn in list(self.ascoltatori):
                    if stop is None or not stop.is_set():
                        self.app.after(0, fn)
            if not intervallo and (stop is None or not stop.is_set()):
                controlla_pulizia(self.app)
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
        visti.rifletti([{"tipo": "episodio", "serie": serie, "stagione": st, "episodio": ep}], visto)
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
                    analisi, film = media.analizza_libreria(cartella)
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
            _cancella_in_automatico(app, stop)
    except (OSError, ValueError):
        logging.warning("Pulizia automatica sospesa: registro delle identificazioni non leggibile")
    finally:
        rinomina_identificazione.BLOCCO.release()


def _cancella_in_automatico(app, stop=None):
    """Cancella i file maturi; interrompe prima di iniziare se MyCinema sta chiudendo."""
    from core import identificazioni, pulizia_visti, streaming, visti, profili, backup, android
    from contextlib import contextmanager
    if stop is not None and stop.is_set():
        return
    imp = impostazioni.carica()
    if not imp.get("auto_cancella", True):
        return
    if getattr(getattr(app, "archivio_media", None), "in_corso", False):
        app._pulizia_in_attesa = True
        return
    if getattr(app, "guardando", False) or getattr(app, "gioco", False):
        # Mentre guardi (o giochi) niente cancellazioni: ognuna fa rileggere a Jellyfin tutta la libreria (e interrompe le
        # anteprime), e scrive sul disco da cui arriva il video. Le faccio tutte insieme quando hai finito.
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
        if backup.indipendenza_fisica(android.cartella_dati(), backup.destinazione()) is not True:
            logging.warning("Pulizia automatica sospesa: disco backup non indipendente o non verificato")
            return
        avanti = max(1, min(5, int(imp.get("auto_cancella_dopo", 1))))
        voci = pulizia_visti.da_cancellare_in_automatico(cartella_media(), avanti,
                                                         subito=imp.get("cancella_finiti") == "subito")
        voci += pulizia_visti.residui_serie_finite(cartella_media())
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
    if not impostazioni.carica().get("auto_cancella", True):
        return
    @contextmanager
    def verifica(voce):
        with profili.mantieni_attivo(), visti._blocco:
            try:
                ammessa = (profili.contesto_attivo() == contesto
                           and visti.carica(rigorosa=True) == storico
                           and not storico.get("conflitto_inventario")
                           and identificazioni.percorso_canonico(voce["percorso"]) not in identificazioni.percorsi_protetti()
                           and impostazioni.carica().get("auto_cancella", True)
                           and impostazioni.carica().get("pulizia_cestino", True) is imp.get("pulizia_cestino", True)
                           and not getattr(app, "guardando", False)
                           and not getattr(app, "gioco", False))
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
        streaming.aggiorna_librerie([(v["percorso"], "Deleted") for v in fatti])
        if stop is not None and stop.is_set():
            return
        nomi = ", ".join(v["titolo"] for v in fatti[:3]) + (f" e altri {len(fatti) - 3}" if len(fatti) > 3 else "")
        dove = "in quarantena" if imp.get("pulizia_cestino", True) else "eliminati"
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
        return   # si cancellano già da soli; a mano: Impostazioni › Pulizia automatica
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
    app.after(0, lambda: app.notifica("Già visti", f"{len(voci)} file che hai già visto occupano {peso}: "
                                                   "apri MyCinema per scegliere se cancellarli."))   # la scelta è nell'avviso in cima alla Home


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
    """Dopo aver portato file nuovi: Jellyfin li vede subito, la libreria si aggiorna, arriva un avviso."""
    if app._chiusura.is_set():
        return
    from core import streaming
    nuovi = [(v["destinazione"], "Created") for v in fatti if v.get("destinazione")]
    ciclo_vita.avvia_thread(app, app._chiusura, streaming.aggiorna_librerie,
                            args=(nuovi or None,), kwargs={"stop": app._chiusura},
                            nome="aggiornamento-librerie-raccolta")
    archivio(app).carica()
    if app._chiusura.is_set():
        return
    if any(v.get("tipo") == "film" for v in fatti):   # film nuovi: tra qualche minuto aggiorno le saghe sulla TV
        ciclo_vita.programma(app, app._chiusura, 5 * 60_000, lambda: crea_saghe(app))
    if avvisa:
        from core import raccolta
        if isinstance(getattr(app, "_notifiche_serie", None), raccolta.PianificatoreNotificheSerie):
            fatti = [v for v in fatti if not raccolta.episodio_notificabile(v) and not v.get("sottotitolo")]
        if fatti:
            app.notifica("Nuovi arrivi nella libreria", _riassunto(fatti))


def crea_saghe(app):
    """Saghe della libreria → Collezioni in Jellyfin (in sottofondo)."""
    stop = getattr(app, "_chiusura", None)
    if stop is not None and stop.is_set():
        return
    from core import streaming
    arc = archivio(app)
    if not arc.film or not tmdb.attivo() or not streaming.token_disponibile():
        return

    def lavora():
        if stop is not None and stop.is_set():
            return
        try:
            n = streaming.crea_collezioni(media.saghe_libreria(arc.film), logging.info, stop=stop)
            logging.info("saghe: %s collezioni pronte in Jellyfin", n)
        except Exception:
            if stop is None or not stop.is_set():
                logging.exception("saghe")
    ciclo_vita.avvia_thread(app, stop, lavora, nome="creazione-saghe")


def avvia_raccolta_automatica(app, primo_s=90):
    """La Raccolta parte quando nelle cartelle arriva o finisce un file (avvisi di Windows, senza rileggere le
    cartelle di continuo), più un controllo completo ogni 2 ore. Mentre guardi qualcosa aspetta."""
    from core import coordinatore, osserva, raccolta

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
        if raccolta.in_corso() or coordinatore.occupato(app, ignora="Raccolta"):
            oss.ricontrolla_alle = time.time() + 5 * 60   # ci riprovo fra 5 minuti
            return
        try:
            prima = len(raccolta.stato()["da_controllare"])
            fatti, dubbi = raccolta.raccogli(dest, logging.info, stop=app._chiusura, app=app,
                                             dopo=lambda fatti: accoda_home_raccolta(app, fatti))
        except coordinatore.Occupato:
            oss.ricontrolla_alle = time.time() + 5 * 60
            return
        except InterruptedError:
            if app._chiusura.is_set():
                return
            raise
        if app._chiusura.is_set():
            return
        if fatti:
            app.after(0, lambda: dopo_raccolta(app, fatti))
        if len(dubbi) > prima:
            app.after(0, lambda: app.notifica("Raccolta: da controllare",
                                              f"{len(dubbi) - prima} file nuovi aspettano una conferma",
                                              click=raccolta._link_pendenti_telefono(app)))
            try:   # sul telefono, con «Va bene» e «Lascia stare»
                raccolta.avvisa_telefono(dubbi, app=app, stop=app._chiusura)
            except Exception:
                logging.exception("raccolta: avviso sul telefono")

    oss = osserva.Osservatore(quali, giro, primo_s=primo_s)
    app.osservatore_raccolta = oss
    if not app._chiusura.is_set():
        oss.start()


def avvia_sigle(app, primo=6 * 60_000, ogni=10 * 60_000):
    """Sigle e titoli di coda degli episodi nuovi, una stagione alla volta e mai mentre si guarda qualcosa.

    Finché si usa Jellyfin quelle delle serie le trova lui; ai film pensa sempre MyCinema (core/segmenti.py)."""
    from core import coordinatore, segmenti, streaming

    def lavora():
        try:
            a = archivio(app)
            if app._chiusura.is_set() or a.in_corso or in_visione_ovunque(app):
                return
            serie = a.analisi if a.analisi and not streaming.token_disponibile() else []
            if not segmenti.da_fare(serie) and not segmenti.film_da_fare(a.film):
                return
            fermo = threading.Event()

            def sorveglia():
                while not fermo.wait(3):
                    if app._chiusura.is_set() or in_visione_ovunque(app):
                        fermo.set()
            threading.Thread(target=sorveglia, daemon=True, name="sigle-sorveglia").start()
            try:
                from core import attivita
                with coordinatore.lavoro("Cerco sigle e titoli di coda", app, app._chiusura) as lav:
                    segmenti.lavora(serie, fermo, lambda nome, st: attivita.dettaglio(lav, f"{nome} S{int(st):02d}"), massimo=3)
                    segmenti.lavora_film(a.film, fermo, lambda nome: attivita.dettaglio(lav, nome), massimo=5)
                    segmenti.togli_persi()
            finally:
                fermo.set()
        except (coordinatore.Occupato, InterruptedError):
            return
        except Exception:
            logging.exception("ricerca delle sigle")

    def giro():
        if app._chiusura.is_set():
            return
        ciclo_vita.avvia_thread(app, app._chiusura, lavora, nome="sigle")
        app.after(ogni, giro)
    app.after(primo, giro)


def sta_per_riposare():
    """Nessuno usa il PC da quanto basta per mandarlo a riposo: non si comincia un altro lavoro lungo che lo terrebbe acceso."""
    from core import streaming
    imp = impostazioni.carica()
    notte = di_notte(imp, time.time())
    scelta = str(imp.get("riposo_min", "30 min")).split()[0]
    if notte is None and (not imp.get("sospendi_da_solo", True) or not scelta.isdigit()):
        return False
    return streaming.secondi_inattivo() >= (notte[1] if notte else int(scelta)) * 60


def file_da_pesare(app):
    """Tutti i video, prima quelli lasciati a metà, poi quelli arrivati da poco; i già visti per ultimi."""
    from core import visti
    a, d = archivio(app), visti.carica()
    ui = getattr(app, "ui", None)
    try:
        a_meta = {os.path.normcase(v["percorso"]) for v in ui.dati._attivita().get("continua") or [] if v.get("percorso")} if ui is not None else set()
    except Exception:
        a_meta = set()
    voci = [(p, visti.film_visto(d, t)) for t, _, p in a.film or []]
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


def avvia_pesi(app, primo=8 * 60_000, ogni=5 * 60_000):
    """Quanto pesa ogni video e se è integro, appena arriva in libreria. Mai mentre si guarda o si gioca; il PC può andare a dormire."""
    from core import coordinatore, peso

    def lavora():
        fermo = threading.Event()
        try:
            a = archivio(app)

            def libero():
                return not (app._chiusura.is_set() or in_visione_ovunque(app) or getattr(app, "gioco", False))
            if a.in_corso or not (a.film or a.analisi) or not libero() or sta_per_riposare():
                return
            da_fare = peso.da_fare(file_da_pesare(app))
            if not da_fare:
                return

            def sorveglia():
                while not fermo.wait(3):
                    if not libero():
                        fermo.set()
            threading.Thread(target=sorveglia, daemon=True, name="pesi-sorveglia").start()
            from core import attivita
            with coordinatore.lavoro("Controllo i video", app, app._chiusura) as lav:
                fine = time.monotonic() + 5 * 60   # poi lascia il posto agli altri lavori e riprende al prossimo giro
                guasti = peso.lavora(da_fare, fermo, lambda: time.monotonic() < fine and not sta_per_riposare(),
                                     lambda p: attivita.dettaglio(lav, os.path.basename(p)))
                peso.togli_persi()
            for p, difetto in guasti[:3]:
                testo = f"{os.path.splitext(os.path.basename(p))[0]}: {DIFETTI[difetto]}. Meglio scaricarlo di nuovo prima di guardarlo."
                app.after(0, lambda testo=testo: app.notifica("Un video ha un problema", testo))
        except (coordinatore.Occupato, InterruptedError):
            return
        except Exception:
            logging.exception("controllo dei video")
        finally:
            fermo.set()

    def giro():
        if app._chiusura.is_set():
            return
        ciclo_vita.avvia_thread(app, app._chiusura, lavora, nome="pesi")
        app.after(ogni, giro)
    app.after(primo, giro)


def in_visione_ovunque(app):
    """Si sta guardando qualcosa, su qualunque dispositivo: i lavori pesanti aspettano."""
    return bool(getattr(app, "guardando", False)) or _player_protegge_riposo(app)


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
    from core import streaming
    if stop.is_set() or _player_protegge_riposo(app):
        return

    def sospendi():
        # Playback may have started since the worker queued this UI callback.
        if not stop.is_set() and not _player_protegge_riposo(app):
            (streaming.spegni if spegni else streaming.sospendi)()

    app.after(0, sospendi)


def avvia_guardiano_streaming(app, primo=30_000, stop=None):
    """Ogni minuto: se si sta guardando qualcosa da Jellyfin, il PC non va a riposo.

    I lavori e i timer si fermano quando viene chiusa l'app.
    """
    from core import streaming
    stop = stop or getattr(app, "_chiusura", None) or threading.Event()
    stato = {"sveglio": False}

    stato["ultimo"] = time.time()
    stato["risveglio"] = None

    def torna_a_dormire():
        """Se il PC si è svegliato (per esempio accendendo la TV) e per qualche minuto nessuno lo usa né apre Jellyfin,
        lo rimetto in sospensione senza aspettare il riposo normale."""
        if stop.is_set():
            return
        adesso = time.time()
        if adesso - stato["ultimo"] > 150:   # il controllo ogni minuto è saltato: il PC dormiva
            stato["risveglio"] = adesso
            stato["usato"] = False
        stato["ultimo"] = adesso
        r = stato.get("risveglio")
        if not r or stato.get("usato"):
            return
        da_quando = adesso - r
        if (_player_protegge_riposo(app) or streaming.secondi_inattivo() < da_quando - 5
                or streaming.qualcuno_su_jellyfin()):
            stato["usato"] = True   # qualcuno l'ha usato: da qui vale il riposo normale
            return
        minuti = int(str(impostazioni.carica().get("torna_a_dormire_min", "5")).split()[0])
        if da_quando >= minuti * 60 and not stop.is_set():
            stato["risveglio"] = None
            logging.info("risvegliato e non usato: torno in sospensione")
            _programma_sospensione(app, stop)

    from core import sonno
    sorvegliante = sonno.Guardiano()
    blocco_sonno = threading.Lock()

    def controlla_sonno(svelto=False):
        from core import dispositivi
        dati = getattr(getattr(app, "ui", None), "dati", None)
        if stop.is_set() or dati is None and not streaming.token_disponibile():
            return
        try:
            with blocco_sonno:
                sessioni = sonno.sessioni_nostre(dispositivi.elenco(), dati._voce_ripresa) if dati is not None else []
                if streaming.token_disponibile():
                    sessioni = streaming.sessioni_complete() + sessioni
                azioni = sorvegliante.controlla(sessioni)
        except Exception:
            return
        if stop.is_set():
            return
        veloce = False
        for tipo, sid, seg in azioni:
            if stop.is_set():
                return
            if tipo == "film":
                try:
                    if sid.startswith(sonno.PREFISSO):
                        dispositivi.ordina(sid[3:], {"ordine": "sonno", "tipo": "film", "quarto": seg["quarto"]})
                    else:
                        streaming.pausa_film(sid, seg["quarto"])
                    logging.info("film a %d/4: messo in pausa per «Sei sveglio?»", seg["quarto"])
                except Exception:
                    logging.exception("pausa film")
                continue
            if tipo == "chiedi":
                try:
                    if sid.startswith(sonno.PREFISSO):
                        dispositivi.ordina(sid[3:], {"ordine": "sonno", "tipo": "chiedi", "titolo": seg["titolo"]})
                    else:
                        streaming.chiedi_se_sveglio(sid, seg["titolo"])
                except Exception:
                    logging.exception("sei sveglio")
                veloce = True
                continue
            try:
                if sid.startswith(sonno.PREFISSO):
                    qui = sonno.titolo_di(seg["item"])
                    dispositivi.ordina(sid[3:], {"ordine": "sonno", "tipo": "pausa", "segno": dict(
                        qui, posizione=round(seg["posizione"], 1), nome=app.ui.nome_video(qui),
                        avanti=[sonno.titolo_di(i) for i in dict.fromkeys(seg["andati_avanti"][:-1])])})
                else:
                    streaming.pausa_sonno(sid)
            except Exception:
                logging.exception("pausa sonno")
            # subito: il punto dov'eri torna da riprendere e niente risulta visto (né da cancellare)
            try:
                from core import visti
                if sonno.nostro(seg):
                    dati.torna_dove_eri(seg)
                else:
                    for percorso, serie, st_, ep in streaming.torna_al_segnalibro(seg):
                        visti.togli_da_jellyfin(percorso, serie, st_, ep)
                seg["ripristinato"] = True
                sonno.aggiorna_segnalibro(seg)
            except Exception:
                logging.exception("torna al segnalibro")
            app.after(0, lambda seg=seg: (app.notifica(
                "Ti sei addormentato? 😴", f"Ho messo in pausa su {seg['dispositivo']} e rimesso {seg['titolo']} "
                                          "dove eri arrivato."), archivio(app).aggiorna_visti(sempre=True)))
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
        scelta = str(imp.get("riposo_min", "30 min"))
        stato.setdefault("avvio", adesso)
        notte = di_notte(imp, adesso)   # vale anche se di giorno il PC non va mai a riposo
        if notte is None and (not imp.get("sospendi_da_solo", True) or not scelta.split()[0].isdigit()):
            return
        fine, minuti = notte or ("Sospendi", int(scelta.split()[0]))
        # appena acceso o appena svegliato (dalla TV): do il tempo di aprire Jellyfin; dopo il risveglio decide
        # «torna a dormire»
        if adesso - stato.setdefault("avvio", adesso) < 10 * 60:
            return
        r = max(stato.get("risveglio") or 0, stato.get("svegliato") or 0)
        if r and adesso - r < max(minuti * 60, 10 * 60):
            return
        if stop.is_set() or streaming.secondi_inattivo() < minuti * 60:
            return
        from core import attivita as reg, raccolta as rac
        if (reg.adesso()[0] or rac.in_corso() or getattr(app, "guardando", False)
                or _player_protegge_riposo(app)):
            return
        # chi usa MyCinema dal telefono (anche solo per sfogliare) o guarda col player non deve trovarsi il PC a riposo
        try:
            ui = getattr(app, "ui", None)
            if ui is not None and ui.telefono_attivo(max(minuti, 10) * 60):
                return
        except Exception:
            logging.debug("telefono/player per il riposo", exc_info=True)
        if streaming.qualcuno_su_jellyfin(600) or streaming.schermo_intero_attivo():
            return
        logging.info("PC fermo da %d minuti: %s", minuti, "lo spengo" if fine == "Spegni" else "lo sospendo")
        stato["ultimo"] = stato["svegliato"] = time.time()   # se lo spegnimento viene annullato non riparte al minuto dopo
        _programma_sospensione(app, stop, spegni=fine == "Spegni")

    def controlla_jellyfin():
        """Jellyfin è installato e configurato ma non risponde da qualche minuto: lo faccio ripartire da solo
        (al massimo 3 volte all'ora) e te lo dico sul telefono. Si spegne in Impostazioni."""
        if stop.is_set():
            return
        imp = impostazioni.carica()
        if not streaming.token_disponibile() or not imp.get("jellyfin_guardiano", True):
            return
        adesso = time.time()
        if adesso - stato.get("jf_ultimo", adesso) > 150:   # il controllo è saltato: il PC dormiva
            stato["jf_dopo_sveglia"] = adesso
            stato["jf_giu"] = 0
        stato["jf_ultimo"] = adesso
        if streaming.in_esecuzione():
            stato["jf_giu"] = 0
            return
        if stato.get("jf_lavoro") or not streaming.percorso_jellyfin():
            return
        if stop.is_set() or adesso - max(stato.get("jf_dopo_sveglia", 0), stato.setdefault("jf_avvio", adesso)) < 300:
            return   # appena acceso o appena svegliato: gli do il tempo di partire
        stato["jf_giu"] = stato.get("jf_giu", 0) + 1
        if stato["jf_giu"] < 3:   # tre controlli di fila (tre minuti) senza risposta
            return
        recenti = [t for t in stato.get("jf_riavvii", []) if adesso - t < 3600]
        stato["jf_riavvii"] = recenti
        if len(recenti) >= 3:
            return
        recenti.append(adesso)
        stato["jf_lavoro"] = True
        stato["jf_giu"] = 0

        def riavvia():
            try:
                if stop.is_set():
                    return
                logging.warning("Jellyfin non risponde: lo faccio ripartire")
                ok = streaming.avvia_server()
                if stop.is_set():
                    return
                logging.info("Jellyfin %s", "ripartito" if ok else "non riparte")
                from core import notifiche_tel
                notifiche_tel.invia("Jellyfin riavviato" if ok else "Jellyfin non riparte",
                                    "Non rispondeva da qualche minuto: l'ho fatto ripartire." if ok else
                                    "Non rispondeva e non sono riuscito a farlo ripartire. Controlla il PC.", stop=stop, app=app)
            except Exception:
                logging.exception("riavvio Jellyfin")
            finally:
                stato["jf_lavoro"] = False
        if not stop.is_set():
            ciclo_vita.avvia_thread(app, stop, riavvia, nome="jellyfin-guardiano")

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
            try:
                controlla_jellyfin()
            except Exception:
                logging.exception("guardiano Jellyfin")
            if stop.is_set():
                return
            controlla_sonno()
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
                        archivio(app).aggiorna_visti(sempre=True)
                except Exception:
                    logging.exception("visti dal telefono")
            if stop.is_set():
                return
            fotografia = streaming.fotografia_visione()
            sessioni_precedenti = stato.get("guardava_sessioni", set())
            # Una risposta assente non dimostra che le riproduzioni siano finite.
            sessioni = sessioni_precedenti if fotografia is None else fotografia
            elementi = {item for _, item, _ in sessioni}
            ora_guarda = fotografia is None or bool(elementi)
            ora_guarda = ora_guarda or _player_protegge_riposo(app)
            if ora_guarda:
                stato["ultima_visione"] = time.time()
            # mentre guardi, le copie e le scansioni pesanti aspettano (finché non smetti da 5 minuti)
            app.guardando = ora_guarda or time.time() - stato.get("ultima_visione", 0) < 300
            # gioco (o video) a schermo intero su questo PC: come mentre guardi, ma le anteprime di Jellyfin si
            # fermano del tutto (usano la scheda video). Resta «in gioco» 2 minuti dopo, per i caricamenti.
            try:
                schermo = streaming.schermo_intero_attivo()
            except Exception:
                schermo = False
            if schermo:
                stato["ultimo_gioco"] = time.time()
            app.gioco = schermo or time.time() - stato.get("ultimo_gioco", 0) < 120
            # i lavori pesanti di Jellyfin (anteprime, scansione, sigle) si fermano mentre guardi o giochi e
            # ripartono dopo; mentre guardi, a basso regime continuano piano
            modo = "gioco" if app.gioco else ("guarda" if app.guardando else None)
            if modo != stato.get("jellyfin_modo"):
                try:
                    from core import coordinatore
                    basso = coordinatore.basso_regime() and modo == "guarda"
                    if modo:
                        if basso and streaming.rallenta_jellyfin():
                            logging.info("stai guardando: anteprime e scansione di Jellyfin a basso regime")
                        fermati = streaming.ferma_lavori_pesanti(solo_non_rallentabili=basso)
                        if fermati:
                            logging.info("%s: fermati %d lavori di Jellyfin",
                                         "gioco a schermo intero" if modo == "gioco" else "stai guardando", len(fermati))
                    else:
                        if streaming.ripristina_jellyfin():
                            logging.info("hai finito: Jellyfin torna a piena velocità")
                        ripartiti = streaming.riprendi_lavori_pesanti()
                        if ripartiti:
                            logging.info("hai finito: ripartiti %d lavori di Jellyfin", len(ripartiti))
                    stato["jellyfin_modo"] = modo
                except Exception:
                    logging.exception("lavori pesanti jellyfin")
            elif modo and stato.get("giri", 0) % 5 == 0:
                try:   # se nel frattempo ne è partito uno da solo (a orario), lo fermo
                    from core import coordinatore
                    streaming.ferma_lavori_pesanti(
                        solo_non_rallentabili=coordinatore.basso_regime() and modo == "guarda")
                except Exception:
                    pass
            if not modo and getattr(app, "_pulizia_in_attesa", False) and not stop.is_set():
                logging.debug("PC libero: riprovo la pulizia automatica rimandata")
                try:   # una sola volta per tutta la serata: una sola rilettura di Jellyfin
                    cancella_in_automatico(app, stop=stop)
                except Exception:
                    logging.exception("pulizia automatica rimandata")
            guardando = impostazioni.carica().get("sveglio_streaming", True) and ora_guarda
            stato["giri"] = stato.get("giri", 0) + 1
            if stato["giri"] == 1 and not app.guardando:
                try:   # MyCinema chiuso mentre guardavi: Jellyfin torna ai valori di prima
                    if streaming.ripristina_jellyfin():
                        logging.info("Jellyfin riportato a piena velocità (era rimasto a basso regime)")
                except Exception:
                    logging.exception("ripristino regime Jellyfin")
            terminate = sessioni_precedenti - sessioni
            stato["guardava_sessioni"] = sessioni
            from core import profili
            altri = sorted({pid for _, _, pid in terminate if pid and pid != profili.id_attivo()})
            if (altri or stato["giri"] % 5 == 0) and modo != "gioco" and not stop.is_set():
                streaming.sincronizza_profili_non_attivi(stop=stop, priorita=altri[0] if altri else None)
            if terminate or stato["giri"] % 60 == 0:
                archivio(app).aggiorna_visti()   # hai appena finito di guardare (o, per sicurezza, ogni ora)
            if guardando != stato["sveglio"]:
                stato["sveglio"] = guardando
                def aggiorna_riposo():
                    if not stop.is_set():
                        streaming.tieni_sveglio(guardando)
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
