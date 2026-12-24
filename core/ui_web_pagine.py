"""I dati e le azioni di tutte le pagine oltre a Home e schede (Uscite, Consigliati, Da recuperare,
Statistiche, Raccolta, Controllo file, TV e streaming, Cinema in tasca, Cosa sta facendo, Impostazioni).

La logica è nei moduli core (per «Cinema in tasca» core/telefono_sync.py, che tiene il ciclo automatico): qui la si prepara per la pagina web. I lavori lunghi girano in sottofondo e la pagina ne legge
l'avanzamento («lavori»).
"""
import datetime as dt
from collections import OrderedDict, deque
import hashlib
import hmac
import itertools
import json
import logging
import os
import re
import secrets
import urllib.parse
import sys
import threading
import time
import webbrowser

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import catalogo, impostazioni
from core import generi as _generi

MESI = "gen feb mar apr mag giu lug ago set ott nov dic".split()


# --------------------------------------------------------------------------- utilità
def _img(url):
    from core.ui_web import _img as img
    return img(url)


def data_it(d):
    if not d:
        return "data da definire"
    return f"{d.day} {MESI[d.month - 1]} {d.year}"


def fra_giorni(d):
    if not d:
        return ""
    n = (d - dt.date.today()).days
    return "oggi" if n == 0 else "domani" if n == 1 else f"tra {n} giorni" if n > 1 else \
        "ieri" if n == -1 else f"{-n} giorni fa"


def riepilogo_credenziali_jellyfin(utente):
    """Mostra l'identità Jellyfin senza esporre password o token nella UI."""
    return f"utente «{utente or 'non configurato'}» · password configurata (non mostrata)"


def _serie_ammissibile_uscite(d, tmdb):
    """Esclude talk/news/reality/soap e programmi quotidiani con oltre 100 episodi nella stagione."""
    generi = {g.get("id") for g in d.get("genres") or [] if isinstance(g, dict)}
    if (tmdb.GENERI_NON_RUOLI | {10766}) & generi:
        return False
    prossimo = d.get("next_episode_to_air") or {}
    try:
        numero_episodio = int(prossimo.get("episode_number") or 0)
    except (TypeError, ValueError):
        numero_episodio = 0
    return numero_episodio <= 100



def gb(byte):
    byte = byte or 0
    return f"{byte / 1024 ** 3:.1f} GB" if byte >= 1024 ** 3 else f"{byte / 1024 ** 2:.0f} MB"


def cartella_media():
    from core import sincronizza
    return impostazioni.carica().get("cartella_media") or sincronizza.carica_impostazioni().get("cartella_pc", "")


def coordinatore_basso():
    from core import coordinatore
    try:
        return coordinatore.basso_regime()
    except Exception:
        return False


def principale(app, fn, attesa=30):
    """Esegue fn nel thread principale del programma e ne restituisce il risultato."""
    if threading.current_thread() is threading.main_thread():
        return fn()
    fatto, box = threading.Event(), {}

    def esegui():
        try:
            box["r"] = fn()
        except Exception as exc:   # noqa: BLE001 - lo rilancio nel thread che aspetta
            box["e"] = exc
        finally:
            fatto.set()
    app.after(0, esegui)
    if not fatto.wait(attesa):
        raise TimeoutError("il programma è occupato, riprova")
    if "e" in box:
        raise box["e"]
    return box.get("r")


def scegli_cartella(app, titolo):
    """Finestra di Windows per scegliere una cartella, davanti a tutto. Restituisce il percorso o ''."""
    def chiedi():
        import tkinter as tk
        from tkinter import filedialog
        t = tk.Toplevel(app)
        t.overrideredirect(True)
        t.geometry("1x1+300+200")
        t.attributes("-topmost", True)
        t.lift()
        try:
            c = filedialog.askdirectory(parent=t, title=titolo)
        finally:
            t.destroy()
        return (c or "").replace("/", os.sep)
    return principale(app, chiedi, attesa=1800)


def _prove_insieme(compiti, tempo=25):
    """Esegue le verifiche {nome: (funzione, valore se non risponde)} tutte insieme, aspettando al massimo
    `tempo` secondi in tutto. Una verifica che si blocca o fallisce dà il suo valore di ripiego."""
    risultati = {}

    def esegui(nome, fn, ripiego):
        try:
            risultati[nome] = fn()
        except Exception:
            logging.exception("controllo %s", nome)
            risultati[nome] = ripiego

    fili = [threading.Thread(target=esegui, args=(n, f, d), daemon=True, name=f"controllo-{n}")
            for n, (f, d) in compiti.items()]
    for t in fili:
        t.start()
    limite = time.time() + tempo
    for t in fili:
        t.join(max(0.0, limite - time.time()))
    out = {}
    for n, (_, ripiego) in compiti.items():
        if n in risultati:
            out[n] = risultati[n]
        else:
            logging.warning("controllo %s: nessuna risposta in %s secondi, lo salto", n, tempo)
            out[n] = ripiego
    return out



def _riepilogo_rete(st, dispositivi=None):
    """Riepilogo rete locale e client Jellyfin attualmente collegati."""
    from core.lingua import t as _t
    st = st or {}
    scheda = st.get("scheda") or {}
    dispositivi = dispositivi or []
    ip = st.get("ip")
    return {
        "profilo": {"Private": _t("streaming.diag.private"), "Public": _t("streaming.diag.public"),
                    "DomainAuthenticated": _t("streaming.diag.domain")}.get(st.get("profilo"), _t("streaming.diag.not_detected")),
        "ip": ip if ip and ip != "127.0.0.1" else _t("streaming.diag.ip_not_detected"),
        "scheda": scheda.get("descrizione") or scheda.get("nome") or _t("streaming.diag.not_detected"),
        "velocita": scheda.get("velocita") or "",
        "dispositivi_attivi": [
            {"nome": d.get("nome") or _t("streaming.diag.device"), "app": d.get("app") or "",
             "guarda": bool(d.get("sta_guardando"))}
            for d in dispositivi
        ],
        "conteggio": len(dispositivi),
    }


def _diagnostica_server(st, token_configurato):
    """Prepara controlli leggibili sul server senza esporre credenziali."""
    from core.lingua import t as _t
    st = st or {}
    info = st.get("info")
    fc = st.get("tailscale") or {}
    scheda = st.get("scheda")
    accesso = st.get("accesso") or {}
    if not st.get("installato"):
        jf_stato, jf_ok = "Non installato", False
        jf_dettaglio = "MyCinema non trova Jellyfin sul PC. Verifica l'installazione."
    elif not info:
        jf_stato, jf_ok = "Non raggiungibile", False
        jf_dettaglio = "Il server non risponde su questo PC. Controlla che Jellyfin sia avviato e che la porta locale 8096 sia corretta e libera."
    elif not token_configurato:
        jf_stato, jf_ok = "Token mancante", False
        jf_dettaglio = "Il server risponde, ma manca il token di accesso. Riconfigura l'accesso a Jellyfin da MyCinema."
    elif accesso.get("stato") == "token_non_valido":
        jf_stato, jf_ok = "Token non valido", False
        jf_dettaglio = "Jellyfin rifiuta le credenziali salvate. Riconfigura l'accesso; il token non viene mostrato."
    elif accesso.get("stato") == "api_non_disponibile":
        jf_stato, jf_ok = "API non disponibile", False
        jf_dettaglio = "Il server risponde, ma l'API di Jellyfin non è disponibile. Controlla i registri del server e riprova."
    elif accesso.get("stato") == "rete_non_raggiungibile":
        jf_stato, jf_ok = "Connessione API fallita", False
        jf_dettaglio = "Il server risponde al controllo iniziale, ma la verifica dell'accesso non riesce. Controlla rete locale e porta 8096."
    elif accesso.get("stato") == "ok":
        jf_stato, jf_ok = "Attivo", True
        jf_dettaglio = "Server raggiungibile e accesso API verificato."
    else:
        jf_stato, jf_ok = "Da verificare", False
        jf_dettaglio = "Il server risponde, ma non è ancora stato verificato l'accesso API."
    porta = st.get("porta_rete") or {}
    if porta.get("stato") == "raggiungibile_in_rete":
        rete_stato, rete_ok = "Raggiungibile", True
        rete_dettaglio = "La porta 8096 risponde sia sul PC sia tramite l'indirizzo IP locale."
    elif porta.get("stato") == "rete_non_raggiungibile":
        rete_stato, rete_ok = "Non raggiungibile dalla rete", False
        rete_dettaglio = ("Jellyfin risponde sul PC ma non sul suo IP locale. Controlla che ascolti anche sulla scheda di rete "
                          "e verifica la regola firewall TCP 8096 per reti private.")
    elif porta.get("stato") == "server_non_raggiungibile":
        rete_stato, rete_ok = "Server non raggiungibile", False
        rete_dettaglio = "La porta TCP 8096 non risponde nemmeno sul PC. Verifica che il servizio Jellyfin sia avviato."
    else:
        rete_stato, rete_ok = "Non verificabile", False
        rete_dettaglio = "MyCinema non ha un indirizzo IP locale valido per verificare la porta 8096."
    ascolto = st.get("ascolto") or {}
    if ascolto.get("stato") == "tutte_interfacce":
        ascolto_stato, ascolto_ok = "Tutte le interfacce", True
        ascolto_dettaglio = "Jellyfin ascolta su tutte le interfacce di rete. La connessione da altri dispositivi dipende comunque da rete e firewall."
    elif ascolto.get("stato") == "solo_locale":
        ascolto_stato, ascolto_ok = "Solo sul PC", False
        ascolto_dettaglio = "Jellyfin ascolta solo su localhost: gli altri dispositivi non possono collegarsi direttamente. Verifica l'indirizzo di ascolto configurato in Jellyfin."
    elif ascolto.get("stato") == "indirizzo_specifico":
        ascolto_stato, ascolto_ok = "Indirizzo specifico", True
        ascolto_dettaglio = "Jellyfin ascolta su: " + ", ".join(ascolto.get("indirizzi") or []) + ". Verifica che sia l'indirizzo della scheda di rete usata dalla TV."
    elif ascolto.get("stato") == "nessun_ascolto":
        ascolto_stato, ascolto_ok = "Nessuna porta in ascolto", False
        ascolto_dettaglio = "Non risulta un processo in ascolto sulla porta TCP 8096."
    else:
        ascolto_stato, ascolto_ok = "Non verificabile", False
        ascolto_dettaglio = "Windows non ha restituito le interfacce di ascolto di Jellyfin."
    firewall = st.get("firewall") or {}
    if firewall.get("stato") == "regola_consentita":
        fw_stato, fw_ok = "Regola TCP 8096 compatibile", True
        fw_dettaglio = ("La regola consente TCP 8096 per il profilo di rete attuale e include gli indirizzi della rete locale. "
                          "La sua presenza non garantisce da sola l'accesso dalla TV: possono esserci altri limiti di profilo, rete o indirizzi.")
    elif firewall.get("stato") == "regola_limitata":
        fw_stato, fw_ok = "Regola TCP 8096 con restrizioni", False
        profili = ", ".join(firewall.get("profili") or []) or "non specificati"
        ambiti = ", ".join(firewall.get("ambiti") or []) or "non specificati"
        fw_dettaglio = f"La regola trovata è limitata. Profili: {profili}; indirizzi remoti: {ambiti}. Verifica che includa la rete privata e la rete locale."
    elif firewall.get("stato") == "regola_non_trovata":
        fw_stato, fw_ok = "Regola TCP 8096 non trovata", False
        fw_dettaglio = "Non risulta una regola di ingresso che consenta TCP 8096. Se la TV non raggiunge il PC, verifica o crea una regola per reti private."
    else:
        fw_stato, fw_ok = "Non verificabile", False
        fw_dettaglio = "Windows non ha permesso di leggere le regole firewall. La connessione TCP viene comunque controllata separatamente."
    righe = [
        {"nome": "Jellyfin", "stato": jf_stato, "ok": jf_ok, "dettaglio": jf_dettaglio},
        {"nome": "Accesso dalla rete locale", "stato": rete_stato, "ok": rete_ok,
         "dettaglio": rete_dettaglio},
        {"nome": "Interfaccia di ascolto", "stato": ascolto_stato, "ok": ascolto_ok,
         "dettaglio": ascolto_dettaglio},
        {"nome": "Installazione", "stato": "Installato" if st.get("installato") else "Non trovato",
         "ok": bool(st.get("installato")),
         "dettaglio": "Programma presente sul PC." if st.get("installato") else
         "MyCinema non trova l'installazione di Jellyfin."},
        {"nome": "Rete locale", "stato": "Privata" if st.get("profilo") == "Private" else
         "Pubblica" if st.get("profilo") == "Public" else "Non rilevata",
         "ok": st.get("profilo") == "Private",
         "dettaglio": "La rete privata permette ai dispositivi di casa di raggiungere il PC."
         if st.get("profilo") == "Private" else
         "Una rete pubblica può bloccare la connessione dalla TV." if st.get("profilo") == "Public" else
         "Non è stato possibile leggere il profilo di rete."},
        {"nome": "Scheda di rete", "stato": "Rilevata" if scheda else "Non rilevata",
         "ok": bool(scheda),
         "dettaglio": ((scheda.get("descrizione") or "Scheda collegata") +
                       ((" · " + str(scheda.get("velocita"))) if scheda.get("velocita") else ""))
         if scheda else "Controlla il collegamento di rete del PC."},
        {"nome": "Accesso fuori casa", "stato": "Collegato" if fc.get("collegato") else
         "Non collegato" if fc.get("installato") else "Non installato",
         "ok": bool(fc.get("collegato")),
         "dettaglio": "Tailscale è collegato." if fc.get("collegato") else
         "Tailscale è installato ma non collegato." if fc.get("installato") else
         "Facoltativo: installa Tailscale per accedere da fuori casa."},
    ]
    if st.get("nvidia"):
        attiva = st.get("accelerazione") == "nvenc"
        righe.append({"nome": "Accelerazione video", "stato": "Attiva" if attiva else "Da configurare",
                      "ok": attiva, "dettaglio": str(st.get("nvidia")) +
                      (" gestisce la conversione video." if attiva else
                       " disponibile, ma Jellyfin non la sta usando per la conversione.")})
    righe.append({"nome": "Firewall Windows", "stato": fw_stato, "ok": fw_ok, "dettaglio": fw_dettaglio})
    traduzioni = {"Jellyfin":"streaming.diag.jellyfin","Accesso dalla rete locale":"streaming.diag.local_access","Interfaccia di ascolto":"streaming.diag.listen_interface","Installazione":"streaming.diag.installation","Rete locale":"streaming.diag.local_network","Scheda di rete":"streaming.diag.network_adapter","Accesso fuori casa":"streaming.diag.away_access","Accelerazione video":"streaming.diag.video_acceleration","Firewall Windows":"streaming.diag.windows_firewall","Non installato":"streaming.diag.not_installed","Non raggiungibile":"streaming.diag.unreachable","Token mancante":"streaming.diag.missing_token","Token non valido":"streaming.diag.invalid_token","API non disponibile":"streaming.diag.api_unavailable","Connessione API fallita":"streaming.diag.api_failed","Attivo":"streaming.diag.active","Da verificare":"streaming.diag.to_verify","Raggiungibile":"streaming.diag.reachable","Non raggiungibile dalla rete":"streaming.diag.unreachable_network","Server non raggiungibile":"streaming.diag.server_unreachable","Non verificabile":"streaming.diag.not_verifiable","Tutte le interfacce":"streaming.diag.all_interfaces","Solo sul PC":"streaming.diag.local_only","Indirizzo specifico":"streaming.diag.specific_address","Nessuna porta in ascolto":"streaming.diag.no_listening_port","Regola TCP 8096 compatibile":"streaming.diag.firewall_compatible","Regola TCP 8096 con restrizioni":"streaming.diag.firewall_restricted","Regola TCP 8096 non trovata":"streaming.diag.firewall_missing","Installato":"streaming.diag.installed","Non trovato":"streaming.diag.not_found","Privata":"streaming.diag.private","Pubblica":"streaming.diag.public","Non rilevata":"streaming.diag.not_detected","Rilevata":"streaming.diag.detected","Collegato":"streaming.diag.connected","Non collegato":"streaming.diag.not_connected","Attiva":"streaming.diag.enabled","Da configurare":"streaming.diag.needs_setup","MyCinema non trova Jellyfin sul PC. Verifica l'installazione.":"streaming.diag.jellyfin_missing","Il server non risponde su questo PC. Controlla che Jellyfin sia avviato e che la porta locale 8096 sia corretta e libera.":"streaming.diag.jellyfin_unreachable","Il server risponde, ma manca il token di accesso. Riconfigura l'accesso a Jellyfin da MyCinema.":"streaming.diag.token_missing","Jellyfin rifiuta le credenziali salvate. Riconfigura l'accesso; il token non viene mostrato.":"streaming.diag.token_invalid","Il server risponde, ma l'API di Jellyfin non è disponibile. Controlla i registri del server e riprova.":"streaming.diag.api_unavailable_detail","Il server risponde al controllo iniziale, ma la verifica dell'accesso non riesce. Controlla rete locale e porta 8096.":"streaming.diag.api_failed_detail","Server raggiungibile e accesso API verificato.":"streaming.diag.api_verified","Il server risponde, ma non è ancora stato verificato l'accesso API.":"streaming.diag.api_not_verified","La porta 8096 risponde sia sul PC sia tramite l'indirizzo IP locale.":"streaming.diag.port_reachable","Jellyfin risponde sul PC ma non sul suo IP locale. Controlla che ascolti anche sulla scheda di rete ":"streaming.diag.port_not_reachable_prefix","e verifica la regola firewall TCP 8096 per reti private.":"streaming.diag.port_not_reachable_suffix","La porta TCP 8096 non risponde nemmeno sul PC. Verifica che il servizio Jellyfin sia avviato.":"streaming.diag.port_server_unreachable","MyCinema non ha un indirizzo IP locale valido per verificare la porta 8096.":"streaming.diag.no_local_ip","Jellyfin ascolta su tutte le interfacce di rete. La connessione da altri dispositivi dipende comunque da rete e firewall.":"streaming.diag.all_interfaces_detail","Jellyfin ascolta solo su localhost: gli altri dispositivi non possono collegarsi direttamente. Verifica l'indirizzo di ascolto configurato in Jellyfin.":"streaming.diag.local_only_detail","Jellyfin ascolta su: ":"streaming.diag.specific_address_prefix",". Verifica che sia l'indirizzo della scheda di rete usata dalla TV.":"streaming.diag.specific_address_suffix","Non risulta un processo in ascolto sulla porta TCP 8096.":"streaming.diag.no_process_listening","Windows non ha restituito le interfacce di ascolto di Jellyfin.":"streaming.diag.listen_unavailable","La regola consente TCP 8096 per il profilo di rete attuale e include gli indirizzi della rete locale. ":"streaming.diag.firewall_allowed_prefix","La sua presenza non garantisce da sola l'accesso dalla TV: possono esserci altri limiti di profilo, rete o indirizzi.":"streaming.diag.firewall_allowed_suffix","La regola trovata è limitata. Profili: ":"streaming.diag.firewall_limited_prefix","; indirizzi remoti: ":"streaming.diag.firewall_limited_middle",". Verifica che includa la rete privata e la rete locale.":"streaming.diag.firewall_limited_suffix","non specificati":"streaming.diag.unspecified","Non risulta una regola di ingresso che consenta TCP 8096. Se la TV non raggiunge il PC, verifica o crea una regola per reti private.":"streaming.diag.firewall_not_found_detail","Windows non ha permesso di leggere le regole firewall. La connessione TCP viene comunque controllata separatamente.":"streaming.diag.firewall_unavailable","Programma presente sul PC.":"streaming.diag.installation_present","MyCinema non trova l'installazione di Jellyfin.":"streaming.diag.installation_missing","La rete privata permette ai dispositivi di casa di raggiungere il PC.":"streaming.diag.private_network_detail","Una rete pubblica può bloccare la connessione dalla TV.":"streaming.diag.public_network_detail","Non è stato possibile leggere il profilo di rete.":"streaming.diag.profile_unavailable","Scheda collegata":"streaming.diag.adapter_connected","Controlla il collegamento di rete del PC.":"streaming.diag.adapter_check","Tailscale è collegato.":"streaming.diag.tailscale_connected","Tailscale è installato ma non collegato.":"streaming.diag.tailscale_not_connected","Facoltativo: installa Tailscale per accedere da fuori casa.":"streaming.diag.tailscale_optional"," gestisce la conversione video.":"streaming.diag.gpu_manages"," disponibile, ma Jellyfin non la sta usando per la conversione.":"streaming.diag.gpu_not_used","Titolo non valido":"server.invalid_title","Titolo non trovato su TMDB":"server.title_not_found_tmdb","Genere non valido":"server.invalid_genre","La libreria non è ancora pronta.":"server.library_not_ready","Serve la chiave TMDB (Impostazioni)":"server.tmdb_key_required","Data non valida":"server.invalid_date","File non trovato":"server.file_not_found","titolo sconosciuto":"server.unknown_title","Scrivi un numero di minuti tra 1 e 720 (12 ore).":"server.minutes_between","Non ci sono sottotitoli italiani esterni (.it.srt) nella libreria.":"server.no_external_italian_subtitles","Jellyfin pronto: ora installa l'app Jellyfin sulla TV.":"server.jellyfin_ready_install_tv","Rete di casa: privata":"server.home_network_private","Nessuna sigla da correggere.":"server.no_intros_to_fix","Analisi partita: per gli episodi che mancano ci vuole qualche minuto per stagione.":"server.analysis_started","Scansioni di Jellyfin sistemate.":"server.jellyfin_scans_fixed","Installo Tailscale: conferma la richiesta di Windows, poi premi «Ricontrolla».":"server.tailscale_install","Entra nel browser, poi premi «Ricontrolla».":"server.tailscale_signin","Fatto":"server.done"}
    def traduci(testo):
        if not isinstance(testo, str):
            return testo
        for originale, chiave in sorted(traduzioni.items(), key=lambda voce: len(voce[0]), reverse=True):
            testo = testo.replace(originale, _t(chiave))
        return testo
    for riga in righe:
        for campo in ("nome", "stato", "dettaglio"):
            riga[campo] = traduci(riga[campo])
    return righe

# --------------------------------------------------------------------------- lavori in sottofondo

def _descrivi_dispositivo(ua, modo=""):
    """Vedi core.ui_web.descrivi_dispositivo (import lento: ui_web importa questo modulo)."""
    try:
        from core.ui_web import descrivi_dispositivo
        return descrivi_dispositivo(ua, modo)
    except Exception:
        logging.exception("nome dispositivo")
        return "Dispositivo"
def _traduci_messaggi_ui(risposta):
    """Traduce messaggi applicativi noti senza modificare titoli o dati della libreria."""
    from core.lingua import t as _t
    traduzioni = {"pagina sconosciuta":"server.page_unknown","Questa si fa dal PC.":"server.action_pc_only","La pagina è vecchia (MyCinema sul PC è stato riavviato): aggiornala e riprova.":"server.page_outdated","azione sconosciuta":"server.action_unknown","Ci sto già lavorando":"server.already_working","impostazione sconosciuta":"server.setting_unknown","Non c'è più":"server.no_longer_available","Non sta più guardando":"server.no_longer_playing","La Raccolta sta già lavorando":"server.collection_busy","La lista è cambiata: riprova":"server.list_changed","Serve Jellyfin (porta con sé ffmpeg): installalo da «TV e streaming».":"server.jellyfin_required","L'analisi è già in corso.":"server.analysis_running","Sul telefono non ci sono video da segnare: risultano già tutti visti.":"server.no_phone_videos","Sto già copiando":"server.copy_busy","La nuova grafica non è attiva.":"server.new_ui_inactive","MyCinema sul telefono è acceso.":"server.phone_running","Nuovo PIN creato (i telefoni già collegati restano collegati).":"server.new_pin_created","Non c'è niente da spostare.":"server.nothing_to_move","Fatto: riprendi da ":"server.resume_from_prefix",", i ":"server.resume_from_middle"," episodi andati avanti non sono più visti.":"server.resume_from_suffix","Torno dov'eri":"server.sleep_job_title","Cancello i file già visti":"server.cleanup_title","Titolo non valido":"server.invalid_title","Titolo non trovato su TMDB":"server.title_not_found_tmdb","Genere non valido":"server.invalid_genre","La libreria non è ancora pronta.":"server.library_not_ready","Serve la chiave TMDB (Impostazioni)":"server.tmdb_key_required","Data non valida":"server.invalid_date","File non trovato":"server.file_not_found","titolo sconosciuto":"server.unknown_title","Scrivi un numero di minuti tra 1 e 720 (12 ore).":"server.minutes_between","Non ci sono sottotitoli italiani esterni (.it.srt) nella libreria.":"server.no_external_italian_subtitles","Jellyfin pronto: ora installa l'app Jellyfin sulla TV.":"server.jellyfin_ready_install_tv","Rete di casa: privata":"server.home_network_private","Nessuna sigla da correggere.":"server.no_intros_to_fix","Analisi partita: per gli episodi che mancano ci vuole qualche minuto per stagione.":"server.analysis_started","Scansioni di Jellyfin sistemate.":"server.jellyfin_scans_fixed","Installo Tailscale: conferma la richiesta di Windows, poi premi «Ricontrolla».":"server.tailscale_install","Entra nel browser, poi premi «Ricontrolla».":"server.tailscale_signin","Fatto":"server.done"}
    campi = {"errore", "messaggio", "testo", "dettaglio", "suggerimento", "titolo_lavoro"}
    def traduci(testo):
        if not isinstance(testo, str):
            return testo
        chiave = traduzioni.get(testo)
        return _t(chiave, testo) if chiave else testo
    def visita(valore):
        if isinstance(valore, str):
            return traduci(valore)
        if isinstance(valore, dict):
            for chiave, contenuto in list(valore.items()):
                if chiave in campi and isinstance(contenuto, str):
                    valore[chiave] = traduci(contenuto)
                elif isinstance(contenuto, (dict, list)):
                    visita(contenuto)
        elif isinstance(valore, list):
            for elemento in valore:
                visita(elemento)
    visita(risposta)
    return risposta

class Lavori:
    """Registro centralizzato dei lavori avviati dalla nuova interfaccia."""

    def __init__(self, app=None):
        self.app = app
        self._v = {}
        self._storico = deque(maxlen=30)
        self._blocco = threading.RLock()

    _numeri = itertools.count(1)

    def in_corso(self, chiave):
        with self._blocco:
            v = self._v.get(chiave)
            return bool(v and v["fine"] is None)

    def avvia(self, chiave, titolo, fn, poi=None, silenzioso=False):
        stop = getattr(self.app, "_chiusura", None)
        with self._blocco:
            if stop is not None and stop.is_set():
                return False
            v = self._v.get(chiave)
            if v and v["fine"] is None:
                return False
            voce = {"id": f"op-{next(self._numeri)}", "chiave": chiave, "titolo": titolo, "testo": titolo + "…", "inizio": time.time(),
                    "fine": None, "esito": None, "risultato": None, "frazione": None,
                    "silenzioso": silenzioso}
            self._v[chiave] = voce

        def log(testo, frazione=None):
            with self._blocco:
                voce["testo"] = str(testo)
                voce["frazione"] = frazione

        def lavora():
            from core import attivita
            esito = "ok"
            try:
                with attivita.dentro(voce["id"]):
                    r = fn(log)
                with self._blocco:
                    voce["risultato"] = r
                    voce["esito"] = esito
                    if isinstance(r, str):
                        voce["testo"] = r
                    elif isinstance(r, dict) and r.get("testo"):
                        voce["testo"] = r["testo"]
                    else:
                        voce["testo"] = "Fatto"
                if poi:
                    poi(r)
            except Exception as exc:
                esito = "errore"
                logging.exception("lavoro %s", chiave)
                with self._blocco:
                    voce["esito"] = esito
                    voce["ripetuto"] = attivita.gia_segnalato(exc)
                    voce["testo"] = f"Non riuscito: {exc}"
            finally:
                with self._blocco:
                    voce["fine"] = time.time()
                    self._storico.appendleft({
                        "id": voce["id"], "ripetuto": voce.get("ripetuto", False), "chiave": chiave, "titolo": titolo, "testo": voce["testo"],
                        "inizio": voce["inizio"], "fine": voce["fine"], "esito": esito,
                        "silenzioso": silenzioso,
                    })
        try:
            if stop is not None:
                from core import ciclo_vita
                if ciclo_vita.avvia_thread(self.app, stop, lavora, nome=f"web-{chiave}") is not None:
                    return True
            else:
                threading.Thread(target=lavora, daemon=True, name=f"web-{chiave}").start()
                return True
        except Exception:
            logging.exception("avvio lavoro web %s", chiave)
        with self._blocco:
            if self._v.get(chiave) is voce:
                if v is None:
                    self._v.pop(chiave, None)
                else:
                    self._v[chiave] = v
        return False

    def risultato(self, chiave):
        with self._blocco:
            v = self._v.get(chiave)
            return v["risultato"] if v and v["esito"] == "ok" else None

    def elenco(self):
        ora = time.time()
        with self._blocco:
            return [{k: v[k] for k in ("id", "chiave", "titolo", "testo", "esito", "frazione")} | {
                "attivo": v["fine"] is None, "da": int(ora - v["inizio"]),
                "silenzioso": v.get("silenzioso", False)}
                for v in self._v.values() if v["fine"] is None or ora - v["fine"] < 8]

    def storico(self, limite=15):
        """Lavori finiti da mostrare: senza quelli partiti da soli aprendo una pagina e andati bene (erano
        tanti «Fatto» senza nome); al posto di «Fatto» il nome del lavoro."""
        with self._blocco:
            out = []
            for v in self._storico:
                if v.get("silenzioso") and v.get("esito") == "ok":
                    continue
                v = dict(v)
                if v.get("testo") in ("Fatto", "", None):
                    v["testo"] = v.get("titolo") or "Fatto"
                out.append(v)
                if len(out) >= max(0, limite):
                    break
            return out


# --------------------------------------------------------------------------- le pagine
def minuti_riposo(v):
    """«45 min» / «45» / 45 -> 45 (tra 1 e 720), altrimenti None."""
    try:
        n = int(str(v).strip().split()[0])
    except (ValueError, IndexError):
        return None
    return n if 1 <= n <= 720 else None



# Chiavi che non devono mai arrivare al telefono, in qualsiasi pagina o risposta (anche annidate).
SEGRETI_REMOTI = frozenset({"tmdb_chiave", "os_chiave", "os_password", "pin", "web_pin", "web_sessioni",
                            "ntfy_nome", "ntfy_argomento", "password", "token", "api_key"})
# Un percorso del PC dentro un testo (non dentro un URL: «https://» non è un disco). Prima quelli fra
# apici, che possono contenere spazi (gli errori di Python li scrivono così), poi quelli senza apici.
_PERCORSO_APICI = re.compile(r"(['\"])(?:[A-Za-z]:[\\/]|\\\\)[^'\"\n]*\1")
_PERCORSO = re.compile(r"(?<![A-Za-z0-9])(?:[A-Za-z]:[\\/]|\\\\)[^\s'\"<>|]*")
_SOLO_PERCORSO = re.compile(r"(?:[A-Za-z]:[\\/]|\\\\[^\\/\s]+[\\/])[^\n]*")
_CHIAVE_URL = re.compile(r"(?i)((?:api_key|apikey|token|key)=)[^&\s'\"]+")

# Un campo che è tutto un percorso (per esempio la «sorgente» di una voce della Raccolta) serve al telefono
# per rimandarlo nelle azioni: invece di toglierlo lo sostituisco con un segnaposto «…\nome #codice»
# che non rivela cartelle e che solo questo processo sa ritradurre (i codici cambiano a ogni avvio).
_SEGRETO_SEGNAPOSTI = secrets.token_bytes(16)
_SEGNAPOSTI = OrderedDict()
_SEGNAPOSTI_LOCK = threading.Lock()
_SEGNAPOSTI_MAX = 20000


def _segnaposto(percorso):
    codice = hmac.new(_SEGRETO_SEGNAPOSTI, percorso.encode("utf-8", "surrogatepass"), hashlib.sha256).hexdigest()[:10]
    nome = re.split(r"[\\/]", percorso.rstrip("\\/"))[-1]
    s = f"…\\{nome} #{codice}"
    with _SEGNAPOSTI_LOCK:
        _SEGNAPOSTI[s] = percorso
        _SEGNAPOSTI.move_to_end(s)
        while len(_SEGNAPOSTI) > _SEGNAPOSTI_MAX:
            _SEGNAPOSTI.popitem(last=False)
    return s


def _errore_remoto(testo):
    """Da un testo per il telefono toglie percorsi del PC e chiavi nelle URL."""
    testo = _PERCORSO_APICI.sub(lambda m: m.group(1) + "…" + m.group(1), str(testo))
    return _CHIAVE_URL.sub(r"\1…", _PERCORSO.sub("…", testo))


def ripulisci_remoto(v):
    """Copia della risposta senza segreti e percorsi locali, in tutti i campi e a ogni livello."""
    if isinstance(v, dict):
        return {k: ripulisci_remoto(x) for k, x in v.items() if k not in SEGRETI_REMOTI}
    if isinstance(v, (list, tuple)):
        return [ripulisci_remoto(x) for x in v]
    if isinstance(v, str):
        if re.fullmatch(r"[A-Za-z]:[\\/]?", v):   # «C:\» da solo (il nome di un disco) non rivela niente
            return v
        if _SOLO_PERCORSO.fullmatch(v):
            return _segnaposto(v)
        return _errore_remoto(v)
    return v


_FORMATO_SEGNAPOSTO = re.compile(r"…\\[^\\/\r\n]+ #[0-9a-fA-F]{10}(?![0-9a-fA-F])")


def _segnaposto_non_valido(v):
    """True se un campo contiene un segnaposto riconoscibile ma non più emesso da questo processo."""
    if isinstance(v, dict):
        return any(_segnaposto_non_valido(x) for x in v.values())
    if isinstance(v, (list, tuple)):
        return any(_segnaposto_non_valido(x) for x in v)
    if isinstance(v, str):
        trovato = _FORMATO_SEGNAPOSTO.search(v)
        if trovato:
            segnaposto = trovato.group(0)
            with _SEGNAPOSTI_LOCK:
                # Un segnaposto incorporato in altro testo non è traducibile: bloccalo comunque.
                return v != segnaposto or segnaposto not in _SEGNAPOSTI
    return False


def dal_remoto(v):
    """Il contrario per quello che arriva dal telefono: i segnaposto tornano percorsi veri.
    Solo quelli che questo processo ha dato: il telefono non può inventarsi un percorso."""
    if isinstance(v, dict):
        return {k: dal_remoto(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [dal_remoto(x) for x in v]
    if isinstance(v, str) and v.startswith("…"):
        with _SEGNAPOSTI_LOCK:
            return _SEGNAPOSTI.get(v, v)
    return v


def _revisione_storico_raccolta(operazione, contesto):
    """Opaque exact snapshot, bound to this process and active profile revision."""
    dati = json.dumps([contesto, operazione], sort_keys=True, ensure_ascii=False,
                      separators=(",", ":")).encode("utf-8", "surrogatepass")
    return hmac.new(_SEGRETO_SEGNAPOSTI, dati, hashlib.sha256).hexdigest()


class Pagine:
    def __init__(self, app, dati):
        self.app = app
        self.dati = dati
        self.lavori = Lavori(app)
        self.doppioni = None   # ultimo elenco dei film in più copie, chiesto dalla pagina Raccolta
        self.controllo = None          # risultati di «Controllo file»
        self.disco = None              # chi usa il disco
        self.analisi_spazio = None     # ultima analisi dello spazio multimediale
        self.streaming_stato = None    # ultimo controllo di «TV e streaming»
        self.anteprima = None          # anteprima dei nomi («Cinema in tasca»)
        self.agg_info = None           # aggiornamento trovato (controllo automatico o a mano)

    # ================================================================== GET
    def pagina(self, nome, q):
        fn = getattr(self, "p_" + nome, None)
        if not fn:
            return _traduci_messaggi_ui({"errore": "pagina sconosciuta"})
        if q.get("_remoto"):
            return ripulisci_remoto(_traduci_messaggi_ui(fn(dal_remoto(q))))
        return _traduci_messaggi_ui(fn(q))

    def p_avvisi(self, q):
        """Segnalibri del sonno, cosa si sta guardando adesso, file già visti da cancellare."""
        from core import sonno, streaming
        out = {"sonno": [], "in_onda": [], "pulizia": None, "esito_riavvio": impostazioni.carica().get("esito_riavvio")}
        for seg in sonno.segnalibri():
            if time.time() - seg["quando"] > 18 * 3600:
                continue
            m, sec = divmod(int(seg.get("posizione") or 0), 60)
            h, m = divmod(m, 60)
            out["sonno"].append({"quando": seg["quando"], "dispositivo": seg.get("dispositivo"),
                                 "titolo": seg.get("titolo"), "punto": f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}",
                                 "avanti": [t for t in seg.get("titoli_avanti", []) if t != seg.get("titolo")],
                                 "ripristinato": bool(seg.get("ripristinato"))})
        ui = getattr(self.app, "ui", None)
        if ui is not None:
            try:
                out["in_onda"] = [{"titolo": x["titolo"], "dove": x["nome"], "sessione": x["sessione"],
                                   "minuto": int((x.get("posizione") or 0) / 10_000_000 // 60)}
                                  for x in ui.in_visione()]
            except Exception:
                pass
        # i file già visti non stanno più nella Home: si scelgono da Impostazioni › Pulizia automatica
        return out

    def _pulizia(self):
        from core import pulizia_visti
        try:
            c = pulizia_visti.candidati(cartella_media())
        except Exception:
            logging.exception("pulizia")
            return None
        if not c:
            return None
        sicuri = [x for x in c if x["sicuro"]]
        return {"n": len(sicuri) or len(c), "peso": gb(sum(x["dimensione"] for x in (sicuri or c))),
                "sicuri": bool(sicuri),
                "voci": [{"percorso": x["percorso"], "gruppo": x["serie"], "titolo": x["titolo"],
                          "peso": gb(x["dimensione"]), "byte": x["dimensione"], "sicuro": x["sicuro"],
                          "fonte": x["fonte"]} for x in c],
                "cestino": impostazioni.carica().get("pulizia_cestino", True)}

    # ------------------------------------------------------------------ persone
    def p_cast(self, q):
        from core import tmdb
        tipo, tid = (q.get("tipo") or [""])[0], (q.get("id") or [""])[0]
        if not tmdb.attivo() or not tid:
            return {"cast": []}
        try:
            c = self.dati._cache(f"cast:{tipo}:{tid}", 86400, lambda: tmdb.cast("tv" if tipo == "tv" else "movie", tid))
        except Exception:
            c = []
        return {"cast": [dict(a, foto=_img(a.get("foto"))) for a in c]}

    def _miei(self):
        """Funzione (tipo, id_tmdb, titolo) -> link alla scheda nella libreria, o None se non ce l'hai."""
        from core import media
        a = self.dati.arc()
        mie_serie, info_film = {}, {}
        for s in a.analisi or []:
            i = s.get("info") or {}
            sid = self.dati._id_serie(s)
            for k in {catalogo.chiave(s["nome"]), catalogo.chiave(i.get("nome") or "")} - {""}:
                mie_serie[k] = sid
            if i.get("fonte") == "tmdb" and i.get("id"):
                mie_serie[f"id:{i['id']}"] = sid
        for t, an, _, copie in self.dati.film_uniti():
            fid = self.dati._id_film(t, an)
            for nome, _, perc in copie:
                fi = getattr(media.analizza_libreria, "film_info", {}).get(perc) or {}
                info_film[catalogo.chiave(nome)] = fid
                if fi.get("id"):
                    info_film[f"id:{fi['id']}"] = fid

        def link(tipo, id_tmdb, titolo):
            if tipo == "film":
                mio = info_film.get(f"id:{id_tmdb}") or info_film.get(catalogo.chiave(titolo or ""))
                return f"#/film/{urllib.parse.quote(str(mio), safe='')}" if mio else None
            mio = mie_serie.get(f"id:{id_tmdb}") or mie_serie.get(catalogo.chiave(titolo or ""))
            return f"#/serie/{urllib.parse.quote(str(mio), safe='')}" if mio else None
        return link

    def p_titolo(self, q):
        """Scheda di un titolo da TMDB, anche se non ce l'hai: id «film-123» o «serie-123»."""
        from core import da_vedere, tmdb, visti
        from core.lingua import t as _t
        rif = (q.get("id") or [""])[0]
        tipo, _, tid = rif.partition("-")
        if tipo not in ("film", "serie") or not tid.isdigit():
            return {"errore": "Titolo non valido"}
        if not tmdb.attivo():
            return {"errore": "Per aprire i titoli che non hai serve la chiave TMDB (Impostazioni)."}
        tid = int(tid)

        def scarica():
            r = tmdb.chiama(f"/{'movie' if tipo == 'film' else 'tv'}/{tid}") or {}
            if not r.get("id"):
                return None
            img = lambda k, base=tmdb.IMG: base + r[k] if r.get(k) else None   # noqa: E731
            d = {"tmdb": tid, "voto": round(r.get("vote_average") or 0, 1) or None,
                 "generi": _generi.lista_attiva([g["name"] for g in r.get("genres") or []], 4), "trama": r.get("overview") or "",
                 "immagine": img("poster_path"), "sfondo": img("backdrop_path", tmdb.SFONDO_GRANDE),
                 "url": f"https://www.themoviedb.org/{'movie' if tipo == 'film' else 'tv'}/{tid}?language=it-IT"}
            if tipo == "film":
                saga = r.get("belongs_to_collection") or None
                d.update(tipo="film", titolo=r.get("title") or r.get("original_title") or "",
                         originale=r.get("original_title") or "", anno=(r.get("release_date") or "")[:4],
                         durata=r.get("runtime"), saga={"id": saga["id"], "nome": saga.get("name", "")} if saga else None)
            else:
                reti = r.get("networks") or []
                pubblicati = tmdb.episodi_pubblicati_per_stagione(r)
                d.update(tipo="anime" if tmdb._anime(r) else "serie", titolo=r.get("name") or r.get("original_name") or "",
                         originale=r.get("original_name") or "", anno=(r.get("first_air_date") or "")[:4],
                         rete=reti[0]["name"] if reti else "", stato=tmdb.STATI.get(r.get("status"), r.get("status") or ""),
                         date_uscita=[(r.get(k) or {}).get("air_date") or "" for k in ("next_episode_to_air", "last_episode_to_air")],
                         episodi_totali=sum(pubblicati.values()) if pubblicati is not None else 0,
                         stagioni=[{"n": x["season_number"], "nome": x.get("name") or f"Stagione {x['season_number']}",
                                    "episodi": pubblicati.get(x["season_number"], 0) if pubblicati is not None else 0,
                                    "annunciati": max(0, (x.get("episode_count") or 0) - pubblicati.get(x["season_number"], 0)) if pubblicati is not None else None,
                                    "anno": (x.get("air_date") or "")[:4],
                                    "data": (x.get("air_date") or "")[:10]}
                                   for x in r.get("seasons") or [] if x.get("season_number")])
            return d

        try:
            d = self.dati._cache(f"titolo:{rif}", 6 * 3600, scarica)
        except Exception:
            return {"errore": _t("server.tmdb_unavailable", "TMDB is not responding. Try again later.")}
        if not d:
            return {"errore": "Titolo non trovato su TMDB"}
        d = dict(d)
        mio = self._miei()
        dv = visti.carica()
        voce = {"tipo": "film" if tipo == "film" else "serie", "nome": d["titolo"], "anno": d["anno"],
                "immagine": d["immagine"], "trama": d["trama"], "url": d["url"], "tmdb_id": tid}
        d["link"] = mio(voce["tipo"], tid, d["titolo"])
        d["voce"] = voce
        d["id_lista"] = da_vedere.chiave_voce(voce)
        d["in_lista"] = False if d["link"] else da_vedere.contiene(voce)
        d["poster"], d["sfondo"] = _img(d.pop("immagine")), _img(d["sfondo"])
        if tipo == "film":
            d["visto"] = visti.film_visto(dv, d["titolo"]) or visti.film_visto(dv, d["originale"])
            if d.get("saga"):
                try:
                    parti = self.dati._cache(f"saga:{d['saga']['id']}", 86400, lambda: tmdb.saga(d["saga"]["id"]))
                except Exception:
                    parti = []
                d["saga"] = dict(d["saga"], parti=[
                    {"titolo": x["titolo"], "anno": x["anno"], "poster": _img(x.get("immagine")), "questo": x["id"] == tid,
                     "link": mio("film", x["id"], x["titolo"]) or f"#/titolo/film-{x['id']}",
                     "hai": bool(mio("film", x["id"], x["titolo"])), "visto": visti.film_visto(dv, x["titolo"])}
                    for x in parti])
        else:
            ep = self._episodi_visti_online(dv, d)
            per_st = {}
            for k in ep:
                st = k.split("x")[0]
                per_st[st] = per_st.get(st, 0) + 1
            d["stagioni"] = [dict(x, visti=per_st.get(str(x["n"]), 0)) for x in d["stagioni"]]
            for x in d["stagioni"]:
                x["episodi"] = max(x["episodi"], x["visti"])
            d["visti"] = sum(x["visti"] for x in d["stagioni"])
            from core import media
            d["produzione"] = media.codice_produzione(d["stato"], *map(media._data, d.pop("date_uscita")))
            d["episodi_totali"] = max(d["episodi_totali"], d["visti"])
        return d

    @staticmethod
    def _episodi_visti_online(dv, d):
        ep = {}
        for nome in (d["titolo"], d["originale"]):
            ep = (dv["serie"].get(catalogo.chiave(nome)) or {}).get("episodi") or ep
        return ep

    def p_titolo_stagione(self, q):
        """Episodi di una stagione di un titolo online: solo consultazione, nessuna scrittura."""
        from core import media, tmdb, visti
        from core.lingua import t as _t
        from core.ui_web import _fmt_data
        rif, n = (q.get("id") or [""])[0], (q.get("st") or [""])[0]
        if not rif.startswith("serie-") or not (n.isascii() and n.isdigit()):
            return {"errore": "Titolo non valido"}
        d = self.p_titolo({"id": [rif]})
        if d.get("errore"):
            return d
        n = int(n)
        if not any(x["n"] == n for x in d["stagioni"]):
            return {"errore": "Stagione non trovata"}
        try:
            voci = self.dati._cache(f"titolo:{rif}:st:{n}:{tmdb.lingua_tmdb()}", 3600,
                                    lambda: tmdb.episodi_stagione(d["tmdb"], n))
        except Exception:
            return {"errore": _t("server.tmdb_unavailable", "TMDB is not responding. Try again later.")}
        visti_ep = self._episodi_visti_online(visti.carica(), d)
        oggi, episodi = dt.date.today(), []
        for e in voci:
            data, visto = media._data(e["data"]), f"{n}x{e['n']}" in visti_ep
            episodi.append(dict(e, data=_fmt_data(data), data_iso=e["data"] or None, immagine=_img(e["immagine"]),
                                hai=False, visto=visto, arrivo=not visto and (data is None or data > oggi)))
        return {"n": n, "episodi": episodi}

    def p_genere(self, q):
        """Titoli della libreria per genere e, su richiesta, suggerimenti TMDB non posseduti."""
        from core import da_vedere, tmdb, visti
        import unicodedata

        genere = str((q.get("genere") or [""])[0]).strip()[:80]
        if not genere:
            return {"errore": "Genere non valido"}
        genere_base = _generi.it(genere)

        def normalizza(testo):
            testo = unicodedata.normalize("NFD", str(testo or "").casefold())
            return "".join(c for c in testo if unicodedata.category(c) != "Mn")

        dati = self.dati.home()
        if not dati.get("pronta"):
            return {"pronta": False, "messaggio": dati.get("messaggio") or "La libreria non è ancora pronta.",
                    "errore": dati.get("errore")}

        titoli = []
        for tipo in ("serie", "anime", "film"):
            titoli.extend(dict(x) for x in dati.get(tipo) or [])
            titoli.extend(dict(x) for x in (dati.get("ex") or {}).get(tipo) or [])

        # I film della Home possono non avere ancora i generi nella scheda breve;
        # i titoli ex più vecchi possono precedere il salvataggio dei generi nell'archivio.
        # Recuperiamo i dettagli solo dal PC e li conserviamo nella cache locale.
        if tmdb.attivo():
            aggiornamenti_generi = {"serie": {}, "film": {}}
            for titolo in titoli:
                if titolo.get("generi") or not titolo.get("tmdb"):
                    continue
                tipo_tmdb = "movie" if titolo.get("tipo") == "film" else "tv"
                try:
                    dettaglio = tmdb.chiama(f"/{tipo_tmdb}/{titolo['tmdb']}", durata=30 * 24 * 3600) or {}
                    titolo["generi"] = [g.get("name") for g in dettaglio.get("genres") or [] if g.get("name")]
                    if titolo["generi"] and titolo.get("titolo"):
                        sezione = "film" if titolo.get("tipo") == "film" else "serie"
                        aggiornamenti_generi[sezione][catalogo.chiave(titolo["titolo"])] = (titolo["tmdb"], titolo["generi"])
                except Exception:
                    titolo["generi"] = []
            # Conserva i generi appena recuperati anche quando un titolo diventerà «ex».
            if any(aggiornamenti_generi.values()):
                from core import archivio
                archivio.aggiorna_generi(aggiornamenti_generi)

        # i generi si confrontano e si mostrano in italiano (TMDB/TVmaze ne lasciano alcuni in inglese)
        for titolo in titoli:
            titolo["generi"] = _generi.lista_attiva(titolo.get("generi"))
        trovati = [t for t in titoli if any(normalizza(_generi.it(g)) == normalizza(genere_base)
                                             for g in t.get("generi") or [])]
        altri = {}
        for titolo in trovati:
            for g in titolo.get("generi") or []:
                if normalizza(g) != normalizza(genere):
                    altri.setdefault(normalizza(g), g)

        tmdb_attivo = tmdb.attivo()
        scoperta = []
        errore_scoperta = ""
        if tmdb_attivo and (q.get("scoperta") or ["0"])[0] == "1":
            def cerca_tmdb():
                risultati = []
                for tipo_tmdb in ("movie", "tv"):
                    nomi = tmdb.generi(tipo_tmdb)
                    ids = [gid for gid, nome in nomi.items() if normalizza(_generi.it(nome)) == normalizza(genere_base)]
                    for gid in ids:
                        parametri = {"sort_by": "popularity.desc", "page": 1, "with_genres": gid}
                        if tipo_tmdb == "movie":
                            parametri["region"] = "IT"
                        risposta = tmdb.chiama(f"/discover/{tipo_tmdb}", durata=6 * 3600, **parametri) or {}
                        for r in risposta.get("results") or []:
                            if not r.get("id"):
                                continue
                            voce = tmdb._film(r) if tipo_tmdb == "movie" else tmdb._serie_breve(r)
                            voce["generi"] = _generi.lista_attiva([nomi[x] for x in r.get("genre_ids") or [] if x in nomi])
                            risultati.append({"tipo_tmdb": tipo_tmdb, "tipo": "film" if tipo_tmdb == "movie" else
                                              ("anime" if tmdb._anime(r) else "serie"), **voce})
                return risultati

            try:
                candidati = self.dati._cache(f"genere_discover:{normalizza(genere)}", 6 * 3600, cerca_tmdb)
                mio = self._miei()
                dv = visti.carica()
                for x in candidati:
                    tipo_libreria = "film" if x["tipo_tmdb"] == "movie" else "serie"
                    titolo_tmdb = x.get("titolo") or x.get("nome") or ""
                    if mio(tipo_libreria, x["id"], titolo_tmdb):
                        continue
                    chiave = catalogo.chiave(titolo_tmdb)
                    if (tipo_libreria == "film" and visti.film_visto(dv, titolo_tmdb)) or (
                            tipo_libreria == "serie" and bool((dv["serie"].get(chiave) or {}).get("episodi"))):
                        continue
                    voce = {"tipo": tipo_libreria, "nome": titolo_tmdb,
                            "anno": x.get("anno") or "", "immagine": x.get("immagine"),
                            "trama": x.get("trama") or "", "url": x.get("url"), "tmdb_id": x["id"]}
                    scoperta.append({"tipo": x["tipo"], "titolo": voce["nome"], "anno": voce["anno"],
                        "voto": x.get("voto"), "trama": voce["trama"], "generi": x.get("generi") or [],
                        "poster": _img(x.get("immagine")), "link": None, "voce": voce,
                        "in_lista": da_vedere.contiene(voce), "id_lista": da_vedere.chiave_voce(voce), "visto": False})
                # TMDB può restituire duplicati tra pagine/lingue: conserva una sola scheda per tipo e ID.
                unici = {}
                for x in scoperta:
                    unici[(x["tipo"], x["voce"]["tmdb_id"])] = x
                scoperta = list(unici.values())[:30]
            except Exception as exc:
                errore_scoperta = f"Ricerca TMDB non riuscita: {exc}"

        return {"pronta": True, "genere": _generi.nome_attivo(genere_base), "titoli": trovati,
                "altri_generi": sorted(altri.values(), key=lambda x: x.casefold()),
                "tmdb": tmdb_attivo, "scoperta": scoperta, "errore_scoperta": errore_scoperta}

    def p_cerca(self, q):
        """Ricerca globale: attori e registi (con quelli che hai), saghe (quante ne hai), titoli online."""
        from core import da_vedere, tmdb, visti
        testo = (q.get("q") or [""])[0].strip()[:80]
        if not tmdb.attivo():
            return {"tmdb": False}
        if len(testo) < 2:
            return {"tmdb": True, "persone": [], "saghe": [], "titoli": []}
        try:
            r = self.dati._cache(f"cerca:{testo.lower()}", 3600, lambda: tmdb.cerca_globale(testo))
        except Exception as exc:
            return {"tmdb": True, "errore": str(exc), "persone": [], "saghe": [], "titoli": []}
        mio = self._miei()
        dv = visti.carica()

        def visto(tipo, titolo):
            if tipo == "film":
                return visti.film_visto(dv, titolo)
            return bool((dv["serie"].get(catalogo.chiave(titolo)) or {}).get("episodi"))

        def scheda(t):
            tipo = t.get("tipo") or "serie"
            titolo = t.get("titolo") or t.get("nome") or ""
            voce = {"tipo": tipo, "nome": titolo, "anno": t.get("anno"), "immagine": t.get("immagine"),
                    "trama": t.get("trama") or "", "url": t.get("url"), "tmdb_id": t.get("id")}
            link = mio(tipo, t.get("id"), titolo)
            return {"titolo": titolo, "anno": t.get("anno") or "", "voto": t.get("voto"), "poster": _img(t.get("immagine")),
                    "tipo": "anime" if t.get("anime") and tipo != "film" else tipo, "trama": t.get("trama") or "",
                    "link": link, "voce": None if link else voce, "visto": visto(tipo, titolo),
                    "id_lista": da_vedere.chiave_voce(voce),
                    "in_lista": False if link else da_vedere.contiene(voce)}

        persone = []
        for p in r.get("persone") or []:
            try:
                # versione veloce (senza schede delle miniserie): qui servono solo i titoli che hai e il totale
                dett = self.dati._cache(f"persona_breve:{p['id']}", 86400,
                                        lambda pid=p["id"]: tmdb.persona(pid, precisa=False))
            except Exception:
                dett = {}
            titoli = dett.get("titoli") or []
            nella = []
            for t in titoli:
                link = mio(t["tipo"], t["id"], t["titolo"])
                if link:
                    nella.append({"titolo": t["titolo"], "anno": t["anno"], "ruolo": t.get("ruolo") or "",
                                  "poster": _img(t["immagine"]), "link": link})
            persone.append({"id": p["id"], "nome": p["nome"], "foto": _img(p["foto"]),
                            "mestiere": {"Acting": "Attore", "Directing": "Regia", "Writing": "Sceneggiatura"}.get(
                                p.get("mestiere"), p.get("mestiere") or ""),
                            "nella": nella, "totale": len(titoli)})
        saghe = []
        for s in r.get("saghe") or []:
            parti = [scheda(x) for x in s["parti"]]
            saghe.append({"id": s["id"], "nome": s["nome"], "sfondo": _img(s.get("sfondo")), "parti": parti,
                          "hai": sum(1 for x in parti if x["link"])})
        gia = {(x["titolo"], x["anno"]) for s in saghe for x in s["parti"]}
        titoli = [x for x in (scheda(t) for t in r.get("titoli") or []) if (x["titolo"], x["anno"]) not in gia]
        return {"tmdb": True, "persone": persone, "saghe": saghe,
                "titoli": [x for x in titoli if not x["link"]][:18]}

    def p_persona(self, q):
        from core import da_vedere, tmdb
        from core.lingua import t as _t
        pid = (q.get("id") or [""])[0]
        if not tmdb.attivo():
            return {"errore": "Serve la chiave TMDB (Impostazioni)"}
        try:
            p = self.dati._cache(f"persona:{pid}", 86400, lambda: tmdb.persona(pid))
        except Exception:
            return {"errore": _t("server.tmdb_unavailable", "TMDB is not responding. Try again later.")}
        mio_link = self._miei()
        nella = []
        gruppi = {"protagonista": [], "altro": [], "regia": []}
        for t in p.get("titoli") or []:
            mio = mio_link(t["tipo"], t["id"], t["titolo"])
            voce = {"tipo": t["tipo"], "nome": t["titolo"], "anno": t["anno"], "immagine": t["immagine"],
                    "trama": t["trama"], "url": t["url"], "tmdb_id": t["id"]}
            x = {"titolo": t["titolo"], "anno": t["anno"], "ruolo": t["ruolo"], "voto": t["voto"],
                 "poster": _img(t["immagine"]), "tipo": t["tipo"], "trama": t["trama"], "tmdb": t["id"],
                 "tipo_tmdb": "movie" if t["tipo"] == "film" else "tv", "url": t["url"]}
            if mio:
                x = dict(x, link=mio)
                nella.append(x)
            else:
                x = dict(x, voce=voce, in_lista=da_vedere.contiene(voce))
            gruppi.get(t.get("parte") or "altro", gruppi["altro"]).append(x)
        nomi = {"protagonista": _t("web.person_lead_roles", "Lead roles"), "altro": _t("web.person_other_roles", "Other roles"), "regia": _t("web.person_directing", "Directing")}
        # quelli che hai prima, poi gli altri (già in ordine di notorietà); regia prima se è un regista
        ordine = ["regia", "protagonista", "altro"] if p.get("mestiere") == "Directing" else ["protagonista", "altro", "regia"]
        sezioni = [{"chiave": k, "titolo": nomi[k], "voci": sorted(gruppi[k], key=lambda v: not v.get("link"))[:60]}
                   for k in ordine if gruppi[k]]
        return {"nome": p.get("nome"), "bio": p.get("bio"), "nascita": p.get("nascita"), "luogo": p.get("luogo"),
                "foto": _img(p.get("foto")), "nella": nella, "gruppi": sezioni}

    # ------------------------------------------------------------------ da recuperare
    def p_da_recuperare(self, q):
        from core import da_vedere
        oggi = dt.date.today()
        gruppi = {}
        for v in da_vedere.elenco():
            gruppi.setdefault((v["tipo"], v["nome"]), []).append(v)
        out = []
        for (tipo, nome), lista in sorted(gruppi.items(), key=lambda kv: (
                {"episodio": 0, "serie": 1, "film": 2}.get(kv[0][0], 3), kv[0][1].lower())):
            primo = lista[0]
            episodi = []
            if tipo == "episodio":
                for v in sorted(lista, key=lambda x: (x["stagione"], x["episodio"])):
                    try:
                        u = dt.date.fromisoformat(v["uscita"]) if v.get("uscita") else None
                    except ValueError:
                        u = None
                    episodi.append({"testo": f"S{v['stagione']:02d}E{v['episodio']:02d}",
                                    "esce": data_it(u) if u and u > oggi else None})
            out.append({"tipo": tipo, "nome": nome, "ids": [v["id"] for v in lista], "poster": _img(primo.get("immagine")),
                        "sotto": {"episodio": f"{len(lista)} episod{'io' if len(lista) == 1 else 'i'}",
                                  "serie": "Serie da iniziare", "film": f"Film · {primo.get('anno') or ''}"}.get(tipo, ""),
                        "episodi": episodi, "trama": catalogo.accorcia(primo.get("trama") or "", 400),
                        "tmdb": primo.get("tmdb_id"), "tipo_tmdb": "movie" if tipo == "film" else "tv",
                        "url": primo.get("url")})
        return {"voci": out}

    # ------------------------------------------------------------------ uscite
    def p_uscite(self, q):
        from core import media
        a = self.dati.arc()
        if not cartella_media() or not os.path.isdir(cartella_media()):
            return {"senza_cartella": True}
        if a.analisi is None:
            return {"pronta": False}
        recenti, arrivo = media.uscite(a.analisi, giorni_passati=30)
        per_nome = {s["nome"]: s for s in a.analisi}
        oggi = dt.date.today()
        # Il calendario copre 30 giorni per intero: una serie quotidiana non deve far sparire le altre.
        vicini = sum(1 for x in arrivo if x[0] and (x[0] - oggi).days <= 30)
        arrivo = arrivo[:max(60, min(vicini, 300))]

        def voce(data, serie, st, n, nome):
            s = per_nome.get(serie) or {}
            i = s.get("info") or {}
            from core import da_vedere
            voce = {"tipo": "episodio", "nome": serie, "stagione": st, "episodio": n, "titolo": nome or "",
                    "uscita": data.isoformat() if data else None, "immagine": i.get("immagine"), "url": i.get("url"),
                    "tmdb_id": i.get("id") if i.get("fonte") == "tmdb" else None}
            return {"data": data_it(data), "quando": fra_giorni(data), "serie": i.get("nome") or serie,
                    "id": catalogo.chiave(serie), "st": st, "ep": n, "titolo": nome or "",
                    "poster": _img(i.get("immagine")), "sfondo": _img(i.get("sfondo")),
                    "iso": data.isoformat() if data else None,
                    "giorni": (data - dt.date.today()).days if data else None,
                    "giorno": data.day if data else None, "mese": MESI[data.month - 1] if data else "",
                    "settimana": "lun mar mer gio ven sab dom".split()[data.weekday()] if data else "",
                    "seguita": bool((per_nome.get(serie) or {}).get("n_visti")),
                    "voce": voce, "in_lista": da_vedere.contiene(voce)}
        # Più vecchi di 30 giorni: solo quanti per serie, per non dire «hai tutto» quando non è vero.
        limite = oggi - dt.timedelta(days=30)
        prima = []
        for s in a.analisi:
            n = sum(1 for st, v in s["stagioni"].items() if st for _, _, data in v["mancano"] if not data or data < limite)
            if n:
                prima.append({"id": self.dati._id_serie(s), "titolo": (s.get("info") or {}).get("nome") or s["nome"], "n": n})
        return {"pronta": True, "mancanti_prima": sorted(prima, key=lambda x: (-x["n"], x["titolo"].lower())),
                "recenti": [voce(*x) for x in recenti[:60]], "arrivo": [voce(*x) for x in arrivo],
                # già tra gli usciti che non hai, ma nel calendario la casella «Oggi» deve mostrarli
                "oggi": [voce(*x) for x in recenti if x[0] == oggi],
                "serie_stato": [self._serie_mini(s) for s in a.analisi]}

    # ------------------------------------------------------------------ uscite: anche quello che non hai
    def p_uscite_extra(self, q):
        """Serie e film che non hai in uscita nei prossimi 30 giorni: prima i consigliati per te, poi i più attesi."""
        from core import da_vedere, tmdb, visti
        attivo = bool(impostazioni.carica().get("uscite_extra", True))
        if not attivo:
            return {"attivo": False}
        if not tmdb.attivo():
            return {"attivo": True, "tmdb": False}
        # Quelle dell'ultima volta si vedono subito, anche appena acceso: intanto si cercano le nuove.
        r = self.lavori.risultato("uscite_extra") or self._uscite_salvate()
        vecchio = r is None or time.time() - r.get("quando", 0) > 12 * 3600
        if vecchio and not self.lavori.in_corso("uscite_extra"):
            self.lavori.avvia("uscite_extra", "Cerco le prossime uscite", self._calcola_uscite_extra, poi=self._salva_uscite, silenzioso=True)
        if r is None:
            return {"attivo": True, "tmdb": True, "pronta": False}
        mio = self._miei()
        dv = visti.carica()
        voci = []
        oggi = dt.date.today().isoformat()
        for x in r["voci"]:
            if x["iso"] < oggi:
                continue
            k = catalogo.chiave(x["titolo"])
            gia_visto = k in dv["film"] if x["tipo"] == "film" else bool((dv["serie"].get(k) or {}).get("episodi"))
            if mio(x["tipo"], x["tmdb"], x["titolo"]) or gia_visto:
                continue   # nel frattempo l'hai preso o l'hai visto: non è più un consiglio
            v = dict(x, poster=_img(x.get("immagine")), link=f"#/titolo/{x['tipo']}-{x['tmdb']}")
            v["voce"] = {"tipo": x["tipo"], "nome": x["titolo"], "anno": x.get("anno"), "immagine": x.get("immagine"),
                         "trama": x.get("trama") or "", "url": None, "tmdb_id": x["tmdb"]}
            v["in_lista"] = da_vedere.contiene(v["voce"])
            voci.append(v)
        return {"attivo": True, "tmdb": True, "pronta": True, "voci": voci}

    def p_uscite_giorno(self, q):
        """Uscite di un giorno che non hai: prima quelle già trovate (consigliate prima), poi, pagina dopo pagina
        («Altri consigli»), le più seguite di quel giorno da TMDB. Mai quelle che hai o che hai già visto."""
        from core import da_vedere, tmdb, visti
        data = (q.get("data") or [""])[0]
        try:
            giorno = dt.date.fromisoformat(data)
            pagina = max(1, min(10, int((q.get("pagina") or ["1"])[0])))
        except ValueError:
            return {"errore": "Data non valida"}
        if not tmdb.attivo():
            return {"voci": [], "altri": False}
        mio = self._miei()
        dv = visti.carica()
        nessun_visto = not bool(dv.get("film")) and not any(
            (voce.get("episodi") or {}) for voce in (dv.get("serie") or {}).values()
            if isinstance(voce, dict)
        )
        gia = {int(x) for x in (q.get("gia") or [""])[0].split(",") if x.isdigit()}

        def visto(tipo, titolo):
            k = catalogo.chiave(titolo)
            return k in dv["film"] if tipo == "film" else bool((dv["serie"].get(k) or {}).get("episodi"))

        voci = []
        if pagina == 1:
            r = self.lavori.risultato("uscite_extra") or {}
            voci = [dict(x) for x in r.get("voci") or [] if x["iso"] == data]
        else:
            def cerca():
                out = []
                d = tmdb.chiama("/discover/tv", durata=6 * 3600, sort_by="popularity.desc", page=pagina - 1,
                                **{"air_date.gte": data, "air_date.lte": data}) or {}
                for i in (d.get("results") or [])[:10]:
                    det = tmdb.chiama(f"/tv/{i['id']}", durata=12 * 3600) or {}
                    pr = det.get("next_episode_to_air") or {}
                    anime = tmdb._anime(det)
                    if (pr.get("air_date") != data or not _serie_ammissibile_uscite(det, tmdb)
                            or (not anime and det.get("original_language") not in ("it", "en"))):
                        continue
                    out.append({"tipo": "serie", "tmdb": i["id"], "titolo": det.get("name") or i.get("name") or "",
                                "iso": data, "st": pr.get("season_number"), "ep": pr.get("episode_number"),
                                "motivo": "Anime in onda" if anime else "Popolare",
                                "voto": round(det.get("vote_average") or 0, 1) or None,
                                "immagine": tmdb.IMG + det["poster_path"] if det.get("poster_path") else None,
                                "trama": catalogo.accorcia(det.get("overview") or "", 300), "nuova": pr.get("episode_number") == 1,
                                "_priorita_lingua": int(nessun_visto and det.get("original_language") not in ("it", "en")),
                                "_popolarita": i.get("popularity") or 0})
                f = tmdb.chiama("/discover/movie", durata=6 * 3600, sort_by="popularity.desc", page=pagina - 1,
                                region="IT", **{"primary_release_date.gte": data, "primary_release_date.lte": data}) or {}
                for i in (f.get("results") or [])[:6]:
                    out.append({"tipo": "film", "tmdb": i["id"], "titolo": i.get("title") or "", "iso": data,
                                "motivo": "Al cinema", "voto": round(i.get("vote_average") or 0, 1) or None,
                                "immagine": tmdb.IMG + i["poster_path"] if i.get("poster_path") else None,
                                "trama": catalogo.accorcia(i.get("overview") or "", 300),
                                "_priorita_lingua": int(nessun_visto and i.get("original_language") not in ("it", "en")),
                                "_popolarita": i.get("popularity") or 0})
                if nessun_visto:
                    out.sort(key=lambda x: (x.get("_priorita_lingua", 0), -(x.get("_popolarita") or 0)))
                for voce in out:
                    voce.pop("_priorita_lingua", None)
                    voce.pop("_popolarita", None)
                return {"voci": out, "altri": bool((d.get("total_pages") or 0) >= pagina or
                                                   (f.get("total_pages") or 0) >= pagina)}
            try:
                trovato = self.dati._cache(f"uscite_giorno:{data}:{pagina}", 6 * 3600, cerca)
            except Exception as exc:
                return {"voci": [], "altri": False, "errore": str(exc)}
            voci = [dict(x) for x in trovato["voci"]]
        out = []
        for x in voci:
            if x["tmdb"] in gia or not x["titolo"] or mio(x["tipo"], x["tmdb"], x["titolo"]) or visto(x["tipo"], x["titolo"]):
                continue
            x["poster"], x["link"] = _img(x.get("immagine")), f"#/titolo/{x['tipo']}-{x['tmdb']}"
            x["voce"] = {"tipo": x["tipo"], "nome": x["titolo"], "anno": giorno.year, "immagine": x.get("immagine"),
                         "trama": x.get("trama") or "", "url": None, "tmdb_id": x["tmdb"]}
            x["in_lista"] = da_vedere.contiene(x["voce"])
            out.append(x)
        return {"voci": out[:8], "altri": pagina < 10 and (pagina == 1 or trovato.get("altri", False)),
                "pagina": pagina}

    @staticmethod
    def _file_uscite():
        from core import android, profili, tmdb
        return os.path.join(android.cartella_dati(), "uscite_consigliate.json"), f"{profili.id_attivo()}|{tmdb.lingua_tmdb()}"

    def _uscite_salvate(self):
        percorso, di_chi = self._file_uscite()
        try:
            with open(percorso, encoding="utf-8") as f:
                r = json.load(f)[di_chi]
            return r if isinstance(r["voci"], list) and isinstance(r["quando"], (int, float)) else None
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def _salva_uscite(self, r):
        if not r["voci"]:   # senza internet: meglio quelle di prima
            return
        percorso, di_chi = self._file_uscite()
        try:
            with open(percorso, encoding="utf-8") as f:
                tutte = json.load(f)
        except (OSError, ValueError):
            tutte = {}
        try:
            with open(percorso + ".tmp", "w", encoding="utf-8") as f:
                json.dump(dict(tutte if isinstance(tutte, dict) else {}, **{di_chi: r}), f, ensure_ascii=False)
            os.replace(percorso + ".tmp", percorso)
        except OSError:
            logging.debug("uscite consigliate non salvate", exc_info=True)

    def _calcola_uscite_extra(self, log):
        from core import tmdb, visti
        oggi = dt.date.today()
        fine = oggi + dt.timedelta(days=30)
        mio = self._miei()
        dati_visti = visti.carica()
        nessun_visto = not bool(dati_visti.get("film")) and not any(
            (voce.get("episodi") or {}) for voce in (dati_visti.get("serie") or {}).values()
            if isinstance(voce, dict)
        )

        def nel_mese(data):
            try:
                g = dt.date.fromisoformat(str(data)[:10])
            except ValueError:
                return None
            return g if oggi <= g <= fine else None

        # serie: prima quelle consigliate a te, poi quelle in onda più seguite
        candidate = []
        c = self.lavori.risultato("consigli") or {}
        for gruppo in ("serie", "anime"):
            for i in (c.get(gruppo) or [])[:25]:
                if i.get("id"):
                    candidate.append((i["id"], "Consigliata per te"))
        popolari = []
        for pagina in (1, 2):
            popolari.extend((tmdb.chiama("/tv/on_the_air", durata=12 * 3600, page=pagina) or {}).get("results") or [])
        if nessun_visto:
            popolari.sort(key=lambda i: (i.get("original_language") not in ("it", "en"),
                                         -(i.get("popularity") or 0)))
        for i in popolari:
            if (i.get("popularity") or 0) >= 20 and i.get("original_language") in ("it", "en"):
                candidate.append((i["id"], "Popolare"))
        # anime in onda (animazione giapponese con episodi nel mese)
        anime = tmdb.chiama("/discover/tv", durata=12 * 3600, with_genres="16", with_origin_country="JP",
                            sort_by="popularity.desc", **{"air_date.gte": oggi.isoformat(),
                                                          "air_date.lte": fine.isoformat()}) or {}
        for i in (anime.get("results") or [])[:12]:
            candidate.append((i["id"], "Anime in onda"))
        voci, viste = [], set()
        log("Cerco i prossimi episodi")
        unici, schede = list(dict.fromkeys(sid for sid, _ in candidate)), {}
        for sid, motivo in candidate:
            if sid in viste or len(voci) >= 40:
                continue
            viste.add(sid)
            if sid not in schede:   # a gruppi, insieme: una alla volta erano decine di attese in fila
                n = unici.index(sid)
                schede.update(zip(unici[n:n + 24], tmdb.in_parallelo([f"/tv/{x}" for x in unici[n:n + 24]], 12 * 3600).values()))
            d = schede.get(sid) or {}
            prossimo = d.get("next_episode_to_air") or {}
            g = nel_mese(prossimo.get("air_date"))
            nome = d.get("name") or d.get("original_name") or ""
            if not g or not nome or mio("serie", sid, nome) or not _serie_ammissibile_uscite(d, tmdb):
                continue
            voci.append({"tipo": "serie", "tmdb": sid, "titolo": nome, "anno": (d.get("first_air_date") or "")[:4],
                         "iso": g.isoformat(), "st": prossimo.get("season_number"), "ep": prossimo.get("episode_number"),
                         "ep_titolo": prossimo.get("name") or "", "motivo": motivo,
                         "anime": tmdb._anime(d), "voto": round(d.get("vote_average") or 0, 1) or None,
                         "immagine": tmdb.IMG + d["poster_path"] if d.get("poster_path") else None,
                         "trama": catalogo.accorcia(d.get("overview") or "", 300), "nuova": prossimo.get("episode_number") == 1,
                         "_priorita_lingua": int(nessun_visto and motivo == "Popolare" and
                                                 d.get("original_language") not in ("it", "en"))})
        # film in uscita in Italia
        log("Cerco i film in uscita")
        film = []
        for pagina in (1, 2):
            film += (tmdb.chiama("/movie/upcoming", durata=12 * 3600, region="IT", page=pagina) or {}).get("results") or []
        ordinamento_film = (lambda x: (x.get("original_language") not in ("it", "en"),
                                             -(x.get("popularity") or 0))) if nessun_visto else \
                          (lambda x: (-(x.get("popularity") or 0),))
        for f in sorted(film, key=ordinamento_film):
            g = nel_mese(f.get("release_date"))
            titolo = f.get("title") or f.get("original_title") or ""
            if not g or not titolo or f["id"] in viste or mio("film", f["id"], titolo):
                continue
            viste.add(f["id"])
            voci.append({"tipo": "film", "tmdb": f["id"], "titolo": titolo, "anno": str(g.year), "iso": g.isoformat(),
                         "motivo": "Al cinema", "voto": round(f.get("vote_average") or 0, 1) or None,
                         "immagine": tmdb.IMG + f["poster_path"] if f.get("poster_path") else None,
                         "trama": catalogo.accorcia(f.get("overview") or "", 300),
                         "_priorita_lingua": int(nessun_visto and f.get("original_language") not in ("it", "en"))})
            if sum(1 for v in voci if v["tipo"] == "film") >= 20:
                break
        ordine = {"Consigliata per te": 0, "Popolare": 1, "Anime in onda": 1, "Al cinema": 2}
        voci.sort(key=lambda v: (v["iso"], ordine.get(v["motivo"], 3), v.get("_priorita_lingua", 0)))
        for voce in voci:
            voce.pop("_priorita_lingua", None)
        return {"quando": time.time(), "voci": voci, "testo": f"Uscite: {len(voci)} titoli che non hai"}

    def _serie_mini(self, s):
        """Stato della serie e stato della tua visione: due cose diverse, mai dedotte l'una dall'altra."""
        from core import media
        breve = self.dati._serie_breve(s)
        visti, totale = breve["visti"], breve["totale"]
        produzione, prossima = media.produzione_serie(s)
        if not visti:
            visione = "in_visione" if breve.get("in_riproduzione") else "non_iniziata"
        elif s.get("trovata") and totale and visti >= totale:
            visione = "completata" if produzione in ("conclusa", "cancellata") else "in_pari"
        else:
            visione = "in_visione"
        return {"titolo": breve["titolo"], "id": breve["id"], "poster": breve["poster"], "produzione": produzione,
                "prossima": prossima.isoformat() if prossima else None, "visione": visione, "visti": visti, "totale": totale}

    # ------------------------------------------------------------------ consigliati
    def p_consigliati(self, q):
        from core import da_vedere, tmdb
        a = self.dati.arc()
        if a.analisi is None:
            return {"pronta": False, "tmdb": tmdb.attivo(), "senza_cartella": not cartella_media()}
        c = self.lavori.risultato("consigli")
        if c is None and not self.lavori.in_corso("consigli"):
            self._calcola_consigli(False, silenzioso=True)
        if c is None:
            return {"pronta": False, "calcolo": True, "tmdb": tmdb.attivo()}
        scartati = set(impostazioni.carica().get("consigli_scartati") or [])

        def scheda(i, gruppo):
            voce = {"tipo": "film" if gruppo == "film" else "serie", "nome": i.get("nome") or i.get("titolo", ""),
                    "anno": i.get("anno"), "immagine": i.get("immagine"), "trama": i.get("trama", ""),
                    "url": i.get("url"), "tmdb_id": i.get("id") if i.get("tipo") in ("serie", "film") else None}
            return {"voce": voce, "titolo": voce["nome"], "anno": i.get("anno") or "", "voto": i.get("voto"),
                    "stato": i.get("stato") or "", "perche": (i.get("perche") or [])[:3], "perche_libreria": i.get("perche_libreria") or [], "motivo": i.get("motivo") or "",
                    "perche_generi": bool(i.get("perche_generi")), "generi": _generi.lista_attiva(i.get("generi"), 4),
                    "punteggio": i.get("punteggio") or 0, "popolarita": i.get("popolarita") or 0,
                    "chiave": i.get("chiave") or f"n:{voce['nome']}",
                    "trama": i.get("trama") or "", "poster": _img(i.get("immagine")), "sfondo": _img(i.get("sfondo")),
                    "tmdb": voce["tmdb_id"], "tipo_tmdb": "movie" if gruppo == "film" else "tv",
                    "url": i.get("url"), "in_lista": da_vedere.contiene(voce)}

        out = {}
        for gruppo in ("serie", "anime", "film"):
            out[gruppo] = [scheda(i, gruppo) for i in c.get(gruppo) or [] if i.get("chiave") not in scartati]
        righe = []
        for r in c.get("righe") or []:
            voci = [scheda(i, r["gruppo"]) for i in r["voci"] if i.get("chiave") not in scartati]
            if len(voci) >= 4:
                righe.append({"sorgente": r["sorgente"], "gruppo": r["gruppo"], "voci": voci})
        return {"pronta": True, "tmdb": tmdb.attivo(), "consigli": out, "righe": righe, "scartati": len(scartati)}

    def p_notifiche(self, q):
        from core import notifiche_recenti
        return {"voci": notifiche_recenti.elenco()}

    def a_notifiche_lette(self, c):
        from core import notifiche_recenti
        try:
            return {"ok": True, "n": notifiche_recenti.segna_lette(c.get("fino"))}
        except (OSError, ValueError):
            return {"ok": False, "errore": "Dati non validi"}

    def _aggiorna_tendenze(self):
        """Rilegge le tendenze al massimo ogni 6 ore (10 minuti dopo un errore). True mentre lavora."""
        from core import lingua, tmdb
        if self.lavori.in_corso("tendenze"):
            return True
        if not tmdb.attivo():
            return False
        ora, codice = time.time(), lingua.lingua_attiva()
        quando, lingua_usata, riuscito = getattr(self, "_tendenze_stato", (0, None, False))
        if lingua_usata == codice and ora - quando < (6 * 3600 if riuscito else 600):
            return False
        self._tendenze_stato = (ora, codice, False)

        def fn(log):
            voci = tmdb.tendenze()
            if voci:
                self.dati.tendenze = voci
                self._tendenze_stato = (time.time(), codice, True)
            return {"testo": f"Titoli del momento: {len(voci)}"}
        return self.lavori.avvia("tendenze", "Cerco i titoli del momento", fn, silenzioso=True)

    def p_home_scopri(self, q):
        """Righe della Home che dipendono da internet: non rallentano /api/home."""
        from core import media
        a = self.dati.arc()
        if a.analisi is None:
            return {"attesa": True, "consigliati": [], "online": [], "libreria": []}
        attesa = self._aggiorna_tendenze()
        c = self.p_consigliati(q)
        gruppi = [(g, (c.get("consigli") or {}).get(g) or []) for g in ("serie", "film", "anime")]
        consigliati = [dict(v[i], gruppo=g) for i in range(12) for g, v in gruppi if i < len(v)]
        mio, tendenze = self._miei(), self.dati.tendenze
        online = [self.dati.voce_online(t) for t in tendenze if not mio(t["tipo"], t["id"], t["nome"])][:20]
        # Nella libreria: prima chi è nelle tendenze, poi i più votati su TMDB.
        posizione = {(t["tipo"], t["id"]): n for n, t in enumerate(tendenze)}
        info_film = getattr(media.analizza_libreria, "film_info", {})

        def ordine(tipo, info):
            n = posizione.get((tipo, info.get("id")))
            return (0, n) if n is not None else (1, -(info.get("voto") or 0))
        miei = [(ordine("serie", s.get("info") or {}), "serie", s) for s in a.analisi]
        miei += [(ordine("film", info_film.get(f[2]) or {}), "film", f) for f in self.dati.film_uniti()]
        miei.sort(key=lambda x: x[0])
        libreria = []
        if tendenze and len(miei) >= 4:
            from core import visti
            d = visti.carica()
            libreria = [self.dati._serie_breve(x) if tipo == "serie" else self.dati._film_breve(*x[:3], info_film, d, copie=x[3])
                        for _, tipo, x in miei[:20]]
        return {"attesa": bool(attesa or c.get("calcolo")), "consigliati": consigliati,
                "online": online, "libreria": libreria}

    def a_titolo_proteggi(self, c):
        """«Non cancellare»: solo dal PC, perché togliere la protezione riapre la pulizia automatica."""
        from core import pulizia_visti
        if c.get("_remoto"):
            return {"ok": False, "errore": "Questa si fa dal PC."}
        percorso, valore = self.dati.percorso(c), c.get("valore")
        if not percorso or type(valore) is not bool:
            return {"ok": False, "errore": "File non trovato"}
        # Un film può avere più file: la scelta vale per tutti.
        percorsi = [p for _, _, p in self.dati.copie_film(c["film"])] if c.get("film") else []
        (pulizia_visti.tieni if valore else pulizia_visti.non_tenere)(percorsi or [percorso])
        self.dati._ricordo.pop("pulizia", None)
        return {"ok": True}

    def _calcola_consigli(self, forza, silenzioso=False):
        from core import media

        def fn(log):
            a = self.dati.arc()
            log("Cerco titoli adatti a te")
            return media.consigliati_divisi(a.analisi, a.film, forza=forza)
        return self.lavori.avvia("consigli", "Cerco i consigli", fn, silenzioso=silenzioso)

    # ------------------------------------------------------------------ statistiche
    def p_statistiche(self, q):
        from core import profili
        contesto = profili.contesto_attivo()
        r = self.lavori.risultato("statistiche")
        if r is not None and r.get("_contesto_profilo") != contesto:
            r = None
        if r is None and not self.lavori.in_corso("statistiche"):
            self._calcola_statistiche(silenzioso=True)
        if r is None:
            return {"pronta": False}
        cronologia = self._copertine_cronologia(r.get("cronologia") or [])
        if profili.contesto_attivo() != contesto:
            return {"pronta": False}
        risultato = {k: v for k, v in r.items() if k != "_contesto_profilo"}
        return dict(risultato, pronta=True, cronologia=cronologia)

    def _copertine_cronologia(self, righe):
        """Aggiunge la copertina a ogni riproduzione: serie o film della libreria (o visti e poi cancellati).
        I titoli del plugin sono del tipo «Serie - s01e02 - Episodio» oppure il nome del film."""
        from core import archivio, media
        try:
            a = self.dati.arc()
            serie, film = {}, {}
            for x in (archivio.carica().get("serie") or {}).values():
                serie[catalogo.chiave(x.get("titolo") or "")] = x.get("immagine")
            for x in (archivio.carica().get("film") or {}).values():
                film[catalogo.chiave(x.get("titolo") or "")] = x.get("immagine")
            for s in a.analisi or []:
                i = s.get("info") or {}
                for nome in (s["nome"], i.get("nome")):
                    if nome and i.get("immagine"):
                        serie[catalogo.chiave(nome)] = i["immagine"]
            info_film = getattr(media.analizza_libreria, "film_info", {})
            for t, _, perc in a.film or []:
                fi = info_film.get(perc) or {}
                if fi.get("immagine"):
                    film[catalogo.chiave(t)] = fi["immagine"]
            serie.pop("", None)
            film.pop("", None)
            ordine = sorted(serie, key=len, reverse=True)   # «The Office (US)» prima di «The Office»
        except Exception:
            logging.exception("copertine cronologia")
            return righe
        out, mancano = [], []
        for r in righe:
            k = catalogo.chiave(r.get("titolo") or "")
            img = None
            if r.get("tipo") == "Film":
                img = film.get(k) or next((v for c, v in film.items() if k.startswith(c) and len(c) > 3), None)
            if not img:
                img = next((serie[c] for c in ordine if len(c) > 2 and k.startswith(c) and serie[c]), None)
            if not img:   # non c'è da nessuna parte: la cerco su TMDB in sottofondo (la vedrai alla prossima apertura)
                nome = (r.get("titolo") or "").split(" - ")[0].strip()
                if nome:
                    mancano.append(("film" if r.get("tipo") == "Film" else "serie", nome))
            out.append(dict(r, poster=_img(img)))
        if mancano:
            threading.Thread(target=archivio.cerca_copertine, args=(list(dict.fromkeys(mancano)),),
                             daemon=True, name="copertine-cronologia").start()
        return out

    def _calcola_statistiche(self, silenzioso=False):
        from core import autonomia, riprese, statistiche, streaming, profili, visioni
        contesto = profili.contesto_attivo()

        def fn(log):
            log("Calcolo le statistiche")
            if contesto != profili.contesto_attivo():
                return None
            try:
                att = streaming.attivita_jellyfin()
            except Exception:
                att = None
            try:
                # Lo storico è di MyCinema; finché c'è Jellyfin si aggiunge quello che sa lui.
                righe = autonomia.righe_visioni() if streaming.token_disponibile() else []
                if righe:
                    visioni.importa(righe)
                riprese.registra([])   # i titoli guardati con le app prima di questo registro
                rip = visioni.riproduzione() if righe is not None else None
            except Exception:
                rip = None
            if contesto != profili.contesto_attivo():
                return None
            d = statistiche.calcola(cartella_media(), att if att is not None or rip is None else {}, riproduzione=rip)
            if rip and rip.get("serie"):
                d["per_serie"] = rip["serie"]
            barre = lambda voci, testo: [{"nome": n, "valore": v, "testo": testo(v)} for n, v in voci]   # noqa: E731
            out = {"jellyfin": d["jellyfin"], "ore": statistiche.ore(d["minuti"]) if d["jellyfin"] else None,
                   "totale_esatto": d["totale_esatto"], "periodi_disponibili": d["periodi_disponibili"],
                   "ore_oggi": statistiche.ore(d["minuti_oggi"]) if d["periodi_disponibili"] else None,
                   "ore_7": statistiche.ore(d["minuti_7"]) if d["periodi_disponibili"] else None,
                   "ore_7_precedenti": statistiche.ore(d["minuti_7_precedenti"]) if d["periodi_disponibili"] else None,
                   "ore_30": statistiche.ore(d["minuti_30"]) if d["periodi_disponibili"] else None,
                   "ore_30_precedenti": statistiche.ore(d["minuti_30_precedenti"]) if d["periodi_disponibili"] else None,
                   "per_giorno": barre(d["per_giorno"], statistiche.ore),
                   "cronologia": statistiche.normalizza_cronologia(rip.get("cronologia") or []) if rip else [],
                   "episodi_visti": d["episodi_visti"], "film_visti": d["film_visti"],
                   "per_serie": barre(d["per_serie"], statistiche.ore),
                   "per_mese": barre([(statistiche.nome_mese(k), m) for k, m in d["per_mese"]], statistiche.ore),
                   "spazio": barre([(n + (" (film)" if t == "Film" else ""), b) for n, t, b in d["spazio"]], gb),
                   "spazio_tot": gb(d["spazio_tot"]),
                   "episodi_per_serie": barre(d.get("episodi_per_serie") or [], str),
                   "disco": ({"libero": gb(d["disco"]["libero"]), "totale": gb(d["disco"]["totale"]),
                              "usato": 1 - d["disco"]["libero"] / d["disco"]["totale"] if d["disco"]["totale"] else 0}
                             if d.get("disco") else None),
                   "dove": None, "come": None}
            if rip:
                out["dove"] = barre(rip.get("dispositivi") or [], statistiche.ore)
                m = rip.get("metodi") or {}
                out["come"] = m and barre([("letti direttamente", m.get("DirectPlay", 0) + m.get("DirectStream", 0)),
                                     ("convertiti al volo", m.get("Transcode", 0))], lambda n: f"{n} volte")
            if contesto != profili.contesto_attivo():
                return None
            out["_contesto_profilo"] = contesto
            return out
        return self.lavori.avvia("statistiche", "Calcolo le statistiche", fn, silenzioso=silenzioso)

    # ------------------------------------------------------------------ raccolta
    def p_raccolta(self, q):
        from core import raccolta, streaming, profili
        contesto = profili.contesto_attivo()
        dest = raccolta.destinazione(cartella_media())
        st = raccolta.stato()
        dubbi = sorted((v for v in st["da_controllare"].values() if os.path.exists(v["sorgente"])),
                       key=lambda x: x["rel"].lower())
        storico = list(reversed(st["storico"]))[:40]
        doppioni = None
        if not q.get("_remoto") and self.doppioni is not None:
            doppioni = [{"titolo": g["titolo"], "anno": g["anno"], "copie": [
                {"percorso": x["percorso"], "peso": gb(x["dimensione"]), "descrizione": x["descrizione"], "motivi": x["motivi"],
                 "superata": bool(x["superata_da"]), "identita": [str(n) for n in x["identita"] or []]} for x in g["copie"]]}
                for g in self.doppioni]
        return {"migliora": impostazioni.carica().get("raccolta_migliora") is True, "doppioni": doppioni,
                "doppioni_in_corso": self.lavori.in_corso("doppioni"),
                "destinazione": dest, "dest_esiste": bool(dest) and os.path.isdir(dest),
                "dest_scelta": bool(raccolta.destinazione_scelta()),
                "auto": impostazioni.carica().get("raccolta_auto", True),
                "cartelle": [{"percorso": c["percorso"], "esiste": os.path.isdir(c["percorso"]),
                              "modo": c.get("modo") or "sposta"} for c in raccolta.cartelle()],
                "suggerite": raccolta.suggerite(),
                "dubbi": [{"sorgente": v["sorgente"], "rel": v["rel"], "nuovo": v.get("nuovo"),
                           "motivo": v.get("motivo", ""), "episodio": v.get("tipo") == "episodio",
                           "serie": v.get("serie"), "stagione": v.get("stagione"),
                           "confermabile": raccolta.confermabile(v, dest)
                           and not (v.get("sostituisce") and os.path.lexists(v["destinazione"])),
                           "sostituisce": {k: v["sostituisce"][k] for k in ("esito", "nuova", "attuale")}
                           if v.get("sostituisce") and raccolta.confermabile(v, dest) else None,
                           "revisione": v.get("revisione")} for v in dubbi],
                "storico": [{"i": i, "nuovo": o.get("nuovo"), "quando": o.get("quando"), "modo": o.get("modo"),
                             "revisione": _revisione_storico_raccolta(o, contesto)}
                            for i, o in enumerate(storico)],
                "in_corso": self.lavori.in_corso("raccolta") or raccolta.in_corso(),
                "da_ricontrollare": bool(dubbi) and not raccolta.esaminata(),
                "jellyfin_arrivo": streaming.stato_arrivo()}

    # ------------------------------------------------------------------ controllo file
    def p_controllo(self, q):
        from core import controllo_file, sottotitoli
        out = {"cartella": bool(cartella_media() and os.path.isdir(cartella_media())),
               "disponibile": controllo_file.disponibile(), "account": sottotitoli.configurato(),
               "os_utente": impostazioni.carica().get("os_utente") or "",
               "os_chiave": impostazioni.carica().get("os_chiave") or ""}
        if self.controllo is None:
            out["risultati"] = None
            return out
        gruppi = [
            ("tv", "La TV non li legge direttamente", "bad", lambda p: p["tipo"] in ("tv_audio", "tv_video") and p["grave"],
             "Jellyfin li converte a ogni visione (con la scheda video è fluido). Per l'audio DTS/TrueHD puoi "
             "sistemarli una volta per tutte: converto solo l'audio, il video resta identico."),
            ("ita", "Senza audio italiano", "warn", lambda p: p["tipo"] == "no_ita", ""),
            ("sub", "Senza sottotitoli italiani", "warn", lambda p: p["tipo"] == "no_sub_ita",
             "Solo i file senza audio italiano. Li scarico da OpenSubtitles (account gratuito)."),
            ("occhio", "Da tenere d'occhio", "dim", lambda p: not p["grave"] and p["tipo"] != "no_sub_ita", ""),
        ]
        out["totale"] = len(self.controllo)
        out["perfetti"] = sum(1 for r in self.controllo if not r["problemi"] and not r["info"].get("errore"))
        out["gruppi"] = []
        for chiave, titolo, colore, filtro, spiega in gruppi:
            voci = [(x, [p for p in x["problemi"] if filtro(p)]) for x in self.controllo]
            voci = [(x, ps) for x, ps in voci if ps]
            if not voci:
                continue
            out["gruppi"].append({"chiave": chiave, "titolo": titolo, "colore": colore, "spiega": spiega,
                                  "n": len(voci), "voci": [{"percorso": x["percorso"], "rel": x["rel"],
                                                           "problemi": [p["testo"] for p in ps],
                                                           "audio": any(p["tipo"] == "tv_audio" for p in ps),
                                                           "sub": any(p["tipo"] == "no_sub_ita" for p in ps)}
                                                          for x, ps in voci[:120]]})
        return out

    # ------------------------------------------------------------------ cosa sta facendo
    def p_attivita(self, q):
        from core import attivita
        ora = time.time()
        in_corso, finiti = attivita.adesso()
        lavori_attivi = [v for v in self.lavori.elenco() if v["attivo"]]
        lavori_finiti = self.lavori.storico(15)
        attese = []
        oss = getattr(self.app, "osservatore_raccolta", None)
        if oss:
            if oss.primo_evento is not None:
                attese.append("Raccolta: sono arrivati file, aspetto che finiscano di scriversi")
            elif oss.ricontrolla_alle:
                attese.append(f"Raccolta: ricontrollo fra {attivita.durata(max(0, oss.ricontrolla_alle - ora))}")
            attese.append(f"Raccolta: parte da sola quando arriva un file; controllo completo fra "
                          f"{attivita.durata(max(0, oss.prossimo_completo - ora))}")
        tel = getattr(self.app, "sincronia", None)
        if tel is not None and getattr(tel, "auto", None) is not None and self._var(tel.auto):
            if getattr(tel, "ultimo_giro", 0):
                attese.append(f"Telefono: ultima copia {attivita.durata(ora - tel.ultimo_giro)} fa")
            attese.append("Telefono: copio solo quando nella cartella arrivano file nuovi (e hanno finito di arrivare); "
                          "se non c'è niente di nuovo non lo disturbo")
        guardando = bool(getattr(self.app, "guardando", False))
        if getattr(self.app, "gioco", False):
            attese.insert(0, "Gioco a schermo intero: backup automatico, sigle e aggiornamenti aspettano, le anteprime di "
                             "Jellyfin sono ferme, Raccolta e telefono vanno piano")
        attese.append("Jellyfin: anteprime delle scene ogni 2 ore e scansione completa ogni 6 ore; mentre guardi si "
                      "fermano e ripartono quando hai finito")
        attivi_uniti = [
            {"testo": v["testo"], "da": attivita.durata(ora - v["inizio"]),
             "dettaglio": v.get("dettaglio") or "", "origine": "Attività di sistema", "frazione": v.get("frazione"),
             "id": v["id"], "padre": v["padre"]}
            for v in in_corso
        ] + [
            {"testo": v["titolo"], "da": attivita.durata(v["da"]),
             "dettaglio": v["testo"] if v["testo"] != v["titolo"] else "",
             "origine": "Operazione MyCinema",
             "frazione": v.get("frazione"), "id": v["id"]}
            for v in lavori_attivi
        ]
        finiti_uniti = [
            {"fine": v["fine"], "inizio": v["inizio"], "testo": v["testo"],
             "esito": v["esito"], "origine": "Attività di sistema", "id": v["id"], "padre": v["padre"], "ripetuto": v["ripetuto"]}
            for v in finiti
        ] + lavori_finiti
        # Spostare un file era tre righe (il pulsante, il turno, il trasferimento): è una cosa sola.
        attivi_uniti, finiti_uniti = attivita.raggruppa(attivi_uniti), attivita.raggruppa(finiti_uniti)
        finiti_uniti.sort(key=lambda v: v["fine"], reverse=True)
        return {"in_corso": attivi_uniti,
                "attese": attese, "guardando": guardando, "basso_regime": coordinatore_basso(),
                "finiti": [{"ora": dt.datetime.fromtimestamp(v["fine"]).strftime("%H:%M"), "testo": v["testo"],
                            "durata": attivita.durata(v["fine"] - v["inizio"]), "ok": v["esito"] == "ok",
                            "esito": v["esito"], "origine": v.get("origine", "Operazione MyCinema")} 
                           for v in finiti_uniti[:15]],
                "disco": [{"nome": n, "mb": round(val / 1024 ** 2, 1), "alto": val > 20 * 1024 ** 2}
                          for n, val in self.disco] if self.disco is not None else None,
                "disco_in_corso": self.lavori.in_corso("disco")}

    # ------------------------------------------------------------------ TV e streaming
    def p_streaming(self, q):
        st = self.streaming_stato
        if st is None and not self.lavori.in_corso("streaming"):
            self._controlla_streaming(silenzioso=True)
        out = {"scheda": impostazioni.carica().get("streaming_scheda", "Ora"),
               "controllo": self.lavori.in_corso("streaming")}
        if st is None:
            out["pronta"] = False
            return out
        out.update(self._streaming_passi(st), pronta=True)
        return out

    def p_streaming_ora(self, q):
        from core import autonomia, diagnostica, monitor_risorse, streaming
        errori = diagnostica.errori_recenti()
        spazio = {"analisi_spazio": self.analisi_spazio,
                  "spazio_in_corso": self.lavori.in_corso("analisi_spazio")}
        # Le risorse del PC sono utili anche se Jellyfin è momentaneamente spento.
        try:
            risorse = monitor_risorse.campiona(cartella_media())
        except Exception:
            logging.exception("lettura risorse Centro controllo server")
            risorse = None
        if autonomia.attiva():
            ui = getattr(self.app, "ui", None)
            aperti, visione = (ui.dispositivi()["dispositivi"], ui.in_visione()) if ui else ([], [])
            return dict(self._ora_dispositivi(visione, aperti), jellyfin=True, senza_jellyfin=True, risorse=risorse, diagnosi=[], errori=errori,
                        rete=_riepilogo_rete(self.streaming_stato, aperti), **spazio)
        token_configurato = bool(streaming.token_disponibile())
        diagnosi = _diagnostica_server(self.streaming_stato, token_configurato)
        rete = _riepilogo_rete(self.streaming_stato)
        if not token_configurato:
            return {"jellyfin": False, "risorse": risorse, "diagnosi": diagnosi, "errori": errori, "rete": rete, **spazio}
        try:
            ui = getattr(self.app, "ui", None)
            visione = ui.in_visione() if ui else streaming.in_riproduzione()
            disp = streaming.dispositivi_jellyfin()
            disp += [d for d in (ui.dispositivi()["dispositivi"] if ui else []) if d["sessione"].startswith("mc:")]
        except Exception as exc:
            return {"jellyfin": False, "errore": str(exc), "risorse": risorse, "diagnosi": diagnosi, "errori": errori, "rete": rete, **spazio}
        return {"jellyfin": True, "risorse": risorse, "diagnosi": diagnosi, "errori": errori, "rete": _riepilogo_rete(self.streaming_stato, disp), **spazio,
                **self._ora_dispositivi(visione, disp)}

    @staticmethod
    def _ora_dispositivi(visione, disp):
        return {"visione": [{"titolo": x["titolo"], "dove": x["nome"], "sessione": x["sessione"],
                             "minuto": int((x.get("posizione") or 0) / 10_000_000 // 60),
                             "altri": [{"nome": d["nome"], "sessione": d["sessione"]} for d in disp
                                       if d["sessione"] != x["sessione"] and d["sessione"].startswith("mc:") == x["sessione"].startswith("mc:")]} for x in visione],
                "dispositivi": [{"nome": d["nome"], "app": d.get("app") or "", "guarda": bool(d.get("sta_guardando"))}
                                for d in disp]}

    def _controlla_streaming(self, silenzioso=False):
        from core import fuori_casa, streaming

        def fn(log):
            log("Controllo PC, Jellyfin e scheda di rete")
            tok = streaming.token_attivo()

            def leggero():
                from core import pc_leggero
                return pc_leggero.stato()

            def anteprime():
                return streaming.sistema_anteprime_vecchie(logging.info) or streaming.anteprime_attive()

            # le verifiche partono insieme e hanno un tempo massimo: se Windows o Jellyfin non rispondono,
            # quella voce resta «non so» invece di lasciare il controllo appeso per sempre
            r = _prove_insieme({
                "tailscale": (fuori_casa.stato, {"installato": False}),
                "installato": (lambda: bool(streaming.percorso_jellyfin()), False),
                "info": (streaming.in_esecuzione, None),
                "porta_rete": (lambda: streaming.diagnostica_porta_rete(streaming.ip_locale()), {"stato": "ip_locale_non_disponibile"}),
                "firewall": ((lambda: streaming.diagnostica_firewall(streaming.profilo_rete())), {"stato": "non_verificabile"}),
                "ascolto": (streaming.diagnostica_ascolto_jellyfin, {"stato": "non_verificabile", "indirizzi": []}),
                "accesso": ((lambda: streaming.diagnostica_accesso(tok)) if tok else
                            (lambda: {"stato": "token_mancante"}), {"stato": "token_mancante"}),
                "scheda": (streaming.scheda_di_rete, None),
                "riposo": (streaming.stati_riposo, []),
                "ip": (streaming.ip_locale, "127.0.0.1"),
                "profilo": (streaming.profilo_rete, None),
                "nvidia": (streaming.scheda_nvidia, None),
                "accelerazione": (streaming.accelerazione_attiva, None),
                "sigla": ((streaming.salta_sigla_attivo if tok else (lambda: False)), False),
                "plugin": ((lambda: sorted(streaming.plugin_installati())) if tok else (lambda: []), []),
                "leggero": (leggero, {}),
                "anteprime": ((anteprime if tok else (lambda: False)), False),
            })
            st = {"tailscale": r["tailscale"], "installato": r["installato"], "info": r["info"],
                  "accesso": r["accesso"], "porta_rete": r["porta_rete"], "firewall": r["firewall"], "ascolto": r["ascolto"], "scheda": r["scheda"], "riposo": r["riposo"], "ip": r["ip"], "profilo": r["profilo"],
                  "nvidia": r["nvidia"], "accelerazione": r["accelerazione"], "sigla": r["sigla"],
                  "plugin": r["plugin"], "leggero": r["leggero"], "anteprime": r["anteprime"]}
            self.streaming_stato = st
            return st
        return self.lavori.avvia("streaming", "Controllo TV e streaming", fn, silenzioso=silenzioso)

    def _streaming_passi(self, st):
        """I passi per TV e streaming, come dati da disegnare."""
        from core import autonomia, streaming, tmdb
        from core.lingua import t as _t
        imp = impostazioni.carica()
        info = st["info"]
        ind = f"http://{st['ip']}:{streaming.PORTA}"
        b = (lambda testo, azione, primario=False, **kw: dict({"testo": testo, "azione": azione,   # noqa: E731
                                                                "primario": primario}, **kw))
        conf, com, fuori = [], [], []
        # ---- riepilogo
        pezzi, problema = [], None
        da_solo = autonomia.attiva()
        pronto = bool(info and streaming.token_disponibile())
        pezzi.append((_t("senza.riepilogo"), "ok") if da_solo else ("Jellyfin acceso", "ok") if pronto else ("Jellyfin non pronto", "bad"))
        if not pronto and not da_solo:
            problema = "Configurazione"
        if st.get("profilo") == "Public":
            pezzi.append(("Rete pubblica: la TV non vede il PC", "bad"))
            problema = problema or "Configurazione"
        sc = st.get("scheda")
        risveglio = bool(sc and (sc.get("sveglia_attiva") or sc.get("wol_magic") == "Enabled"
                                 or imp.get("risveglio_confermato")))
        if sc:
            pezzi.append(("Risveglio", "ok") if risveglio else ("Risveglio da attivare", "warn"))
            if not risveglio:
                problema = problema or "Configurazione"
        if st.get("nvidia") and not da_solo:
            pezzi.append(("Scheda video", "ok") if st.get("accelerazione") == "nvenc" else ("Scheda video spenta", "warn"))
        if not da_solo:
            pezzi.append(("Salta intro", "ok") if st.get("sigla") else ("Salta intro spento", "warn"))
        fc = st.get("tailscale") or {}
        pezzi.append(("Fuori casa", "ok") if fc.get("collegato") else ("Fuori casa non attivo", "dim"))
        # ---- Configurazione
        if da_solo:
            conf.append({"n": 1, "titolo": _t("senza.app_titolo"), "stato": "pronto", "colore": "ok", "testo": _t("senza.app_testo"), "compatto": True})
        elif pronto and info.get("StartupWizardCompleted", True):
            conf.append({"n": 1, "titolo": "Jellyfin sul PC", "stato": "pronto", "colore": "ok", "compatto": True,
                         "testo": f"Server attivo all'indirizzo {ind}  ·  {riepilogo_credenziali_jellyfin(imp.get('jellyfin_utente'))}\nLibrerie: Serie TV, Anime e Film dalla cartella {cartella_media()}. Le aggiorno da solo quando aggiungi file.",
                         "pulsanti": [b("Apri Jellyfin", "apri_url", url=ind), b("Aggiorna librerie", "aggiorna_librerie")]})
        else:
            conf.append({"n": 1, "titolo": "Jellyfin sul PC", "stato": "da fare", "colore": "warn",
                         "testo": "Jellyfin è installato ma non configurato." if st["installato"] else
                         "Installo Jellyfin (gratuito) e lo configuro in italiano con le tue cartelle Serie TV, Anime "
                         "e Film. Windows chiederà una conferma come amministratore.",
                         "pulsanti": [b("Installa e configura", "prepara", True)]})
        testo_tv = ("Sulla TV: Home › App › cerca «Jellyfin» › Installa. Aprila: il server «PC di casa» compare da solo "
                    f"(se no scrivi {ind}). Entra con l'utente e la password del passo 1.")
        if st.get("profilo") == "Public":
            conf.append({"n": 2, "titolo": "App sulla TV Samsung", "stato": "rete pubblica", "colore": "bad",
                         "testo": "Windows considera «pubblica» la rete di casa e blocca la TV (errore di connessione). "
                                  "Va segnata come rete privata: Windows chiederà una conferma come amministratore.\n"
                                  + ("" if da_solo else testo_tv), "pulsanti": [b("Rendi privata la rete", "rete_privata", True)]})
        elif not da_solo:
            conf.append({"n": 2, "titolo": "App sulla TV Samsung", "stato": "sulla TV", "colore": "info",
                         "testo": testo_tv, "compatto": True})
        if not sc:
            conf.append({"n": 3, "titolo": "Risveglio dal riposo", "stato": "nessun cavo", "colore": "bad",
                         "testo": "Non trovo una scheda di rete collegata col cavo: il risveglio dalla TV funziona solo "
                                  "via cavo."})
        else:
            mac = (sc.get("mac") or "").replace("-", ":")
            testo = (f"Scheda: {sc.get('descrizione')} ({sc.get('velocita')})  ·  MAC {mac}\n"
                     + ("La TV da sola non sveglia il PC: lo svegli tu dal telefono con un'app «Wake On LAN» (meglio il "
                        f"widget sulla schermata home): MAC {mac}, indirizzo {st['ip'].rsplit('.', 1)[0]}.255, porta 9. "
                        "Poi apri Jellyfin sulla TV. In automatico: SmartThings con il driver «Virtual WOL Switch» e la "
                        "routine «quando la TV si accende → sveglia il PC»." if risveglio else
                        "Va attivato il risveglio dalla rete su questa scheda.")
                     + "\nSe non si sveglia: nel BIOS «Resume By PCI-E Device» su Enabled ed «ErP Ready» su Disabled "
                       "(nomi MSI; su altre schede «Power On by PCI-E» / «Wake on PCIe»)."
                     + ("\nAttenzione: è una scheda USB, il risveglio dipende dalla porta USB." if sc.get("usb") else ""))
            if "S0" in (st.get("riposo") or []) and "S3" not in (st.get("riposo") or []):
                testo += "\nQuesto PC usa il «Modern Standby»: a riposo resta collegato alla rete e risponde da solo."
            conf.append({"n": 3, "titolo": "Risveglio dal riposo", "stato": "attivo" if risveglio else "da attivare",
                         "colore": "ok" if risveglio else "warn", "testo": testo, "compatto": risveglio,
                         "pulsanti": [b("Il PC non si sospende?", "sblocca_sospensione")] if risveglio else
                         [b("Attiva il risveglio", "prepara", True), b("Funziona già", "risveglio_ok")]})
        if st.get("nvidia") and info:
            attiva = st.get("accelerazione") == "nvenc"
            conf.append({"n": 4, "titolo": "Scheda video per lo streaming", "stato": "attiva" if attiva else "consigliato",
                         "colore": "ok" if attiva else "warn", "compatto": attiva,
                         "testo": f"{st['nvidia']}: " + (
                             "Jellyfin la usa per convertire al volo i file che un dispositivo non legge (TV, iPhone, "
                             "browser: audio DTS, MKV su iPhone, Dolby Vision, sottotitoli grafici…). Lo streaming resta "
                             "fluido e il PC fatica poco." if attiva else
                             "attivala in Jellyfin: quando la TV, l'iPhone o il browser non leggono un file, la "
                             "conversione al volo la fa la scheda video invece del processore, senza scatti."),
                         "pulsanti": [] if attiva else [b("Attiva la scheda video", "nvidia", True)]})
        conf.append({"n": 5, "titolo": "Se il PC non si sveglia", "stato": "riserva", "colore": "dim", "compatto": True,
                     "testo": "Le serie sono anche sul telefono (sezione «Cinema in tasca»): le guardi lì e, se vuoi, le "
                              "mandi sulla TV con Smart View."})
        # ---- Comodità
        com.append(self._passo_autonomia(imp, da_solo, pronto, b))
        if info and streaming.token_disponibile():
            sigla = st.get("sigla")
            com.append({"n": "sigla", "titolo": "Salta la sigla", "stato": "attivo" if sigla else "consigliato",
                        "colore": "ok" if sigla else "info",
                        "testo": "Jellyfin riconosce sigla e titoli di coda ascoltando l'audio degli episodi: sulla TV "
                                 "compare «Salta intro», e quando arrivano i titoli di coda il pulsante del prossimo "
                                 "episodio, già selezionato: basta premere OK. (Se non li vedi, una volta per ogni app: "
                                 "Impostazioni › Riproduzione › «Azioni dei segmenti» › Intro e Outro su «Chiedi di "
                                 "saltare», e accendi «Mostra le informazioni del prossimo video».)"
                                 + ("" if sigla else " Lo installo io in Jellyfin (plugin Intro Skipper)."),
                        "pulsanti": [b("Controlla la precisione", "precisione", True),
                                     b("Rianalizza gli episodi", "salta_sigla")] if sigla else
                        [b("Attiva «Salta intro»", "salta_sigla", True)]})
            com.append({"n": "saghe", "titolo": "Saghe sulla TV", "stato": "con TMDB" if tmdb.attivo() else "serve TMDB",
                        "colore": "info",
                        "testo": "I film di una stessa saga (es. Il Signore degli Anelli) diventano una «Collezione» in "
                                 "Jellyfin: sulla TV stanno insieme e in ordine. Lo rifaccio da solo quando arrivano "
                                 "film nuovi.", "pulsanti": [b("Crea le saghe ora", "saghe", True)] if tmdb.attivo() else []})
            righe, mancano = [], 0
            for nome, (cosa, _) in streaming.PLUGIN_EXTRA.items():
                ok = nome in (st.get("plugin") or [])
                mancano += not ok
                righe.append(("✓ " if ok else "• ") + f"{nome}: {cosa}")
            ok = st.get("anteprime")
            mancano += not ok
            righe.append(("✓ " if ok else "• ") + "Anteprime mentre scorri: le miniature delle scene quando vai avanti "
                                                  "o indietro (si creano ogni 2 ore; mentre guardi si fermano)")
            com.append({"n": "extra", "titolo": "Extra di Jellyfin", "stato": "tutti attivi" if not mancano else
                        f"{mancano} da attivare", "colore": "ok" if not mancano else "info", "testo": "\n".join(righe),
                        "pulsanti": [] if not mancano else [b("Attiva tutto", "extra", True)]})
        leg = st.get("leggero") or {}
        if leg.get("jellyfin") is not None:
            ok = bool(leg.get("jellyfin"))
            com.append({"n": "leggero", "titolo": "PC leggero", "stato": "a posto" if ok else "da sistemare",
                        "colore": "ok" if ok else "warn",
                        "testo": ("✓ " if ok else "• ") + "Jellyfin: rilegge tutta la libreria ogni 6 ore (i file nuovi "
                                 "li vede subito)\nMentre guardi qualcosa si ferma tutto: anteprime, scansione, "
                                 "Raccolta, copia sul telefono e le analisi. Riparte da solo 5 minuti dopo che hai finito.",
                        "pulsanti": [] if ok else [b("Sistema", "pc_leggero", True)]})
        # ---- Fuori casa
        fuori.append({"n": 1, "titolo": "Tailscale sul PC", "stato": "installato" if fc.get("installato") else
                      "da installare", "colore": "ok" if fc.get("installato") else "warn",
                      "compatto": bool(fc.get("installato")),
                      "testo": "Installato." if fc.get("installato") else "Lo installo io (Windows chiede una conferma).",
                      "pulsanti": [] if fc.get("installato") else [b("Installa Tailscale", "installa_ts", True)]})
        if fc.get("installato"):
            fuori.append({"n": 2, "titolo": "Accedi", "stato": "fatto" if fc.get("collegato") else "da fare",
                          "colore": "ok" if fc.get("collegato") else "warn", "compatto": bool(fc.get("collegato")),
                          "testo": ("Collegato" + (f" come «{fc.get('nome')}»" if fc.get("nome") else "") + "."
                                    if fc.get("collegato") else
                                    "Si apre il browser: entra con un account Google, Microsoft o Apple. Usa lo STESSO "
                                    "account anche sul telefono."),
                          "pulsanti": [] if fc.get("collegato") else [b("Accedi a Tailscale", "accedi_ts", True)]})
        tel = [n for n, _ in fc.get("altri") or []]
        fuori.append({"n": 3, "titolo": "Tailscale sul telefono", "stato": "collegato" if tel else "sul telefono",
                      "colore": "ok" if tel else "info", "compatto": bool(tel),
                      "testo": "Dispositivi collegati: " + ", ".join(tel) + "." if tel else
                      "Installa l'app «Tailscale» (Play Store / App Store) ed entra con lo stesso account del PC. Quando "
                      "sei fuori casa lascia Tailscale acceso sul telefono."})
        if da_solo:
            return self._streaming_tradotti(pezzi, problema, conf, com, fuori)
        ind_ts = f"http://{fc['ip']}:{streaming.PORTA}" if fc.get("ip") else None
        fuori.append({"n": 4, "titolo": "Nell'app Jellyfin del telefono", "stato": "indirizzo pronto" if ind_ts else
                      "dopo l'accesso", "colore": "info" if ind_ts else "dim",
                      "testo": (f"Aggiungi un server con questo indirizzo: {ind_ts}\nEntra con lo stesso utente di casa. "
                                "A casa funziona anche questo indirizzo, quindi puoi usare sempre lui." if ind_ts else
                                "Quando il PC è collegato a Tailscale qui compare l'indirizzo da scrivere nell'app."),
                      "pulsanti": [b("Copia l'indirizzo", "copia", True, valore=ind_ts)] if ind_ts else []})
        fuori.append({"n": "!", "titolo": "Da sapere", "stato": "importante", "colore": "warn",
                      "testo": "Fuori casa il PC deve essere acceso: il risveglio dalla TV funziona solo in casa. Se esci "
                               "a lungo, in «Comodità» metti il riposo su «Mai» oppure lascialo acceso.\nSe l'app non si "
                               "collega, apri Tailscale sul PC e controlla che risulti «Connected»."})
        return self._streaming_tradotti(pezzi, problema, conf, com, fuori)

    @staticmethod
    def _passo_autonomia(imp, da_solo, pronto, b):
        """La scheda che porta MyCinema a fare tutto da solo: prova, copia e passaggio, sempre reversibile."""
        from core import autonomia
        from core.lingua import t as _t
        righe = [_t("senza.attivo" if da_solo else "senza.spiega")]
        for v in imp.get("prova_motore") or []:
            righe.append(("✓ " if v.get("ok") else "✗ ") + f"{v.get('caso')}: " + (
                (_t("senza.velocita").replace("{n}", (str(v["velocita"]).replace(".", ",") if v["velocita"] < 10 else str(round(v["velocita"])))) if v.get("velocita") else _t("senza.funziona")) if v.get("ok") else str(v.get("errore") or "")) + f" · {v.get('titolo')}")
        altri = autonomia.altri_profili()
        if altri:
            righe.append(_t("senza.altri_profili").replace("{nomi}", ", ".join(altri)))
        pulsanti = [b(_t("senza.prova"), "prova_motore", not da_solo and not imp.get("prova_motore"))]
        if da_solo:
            pulsanti.append(b(_t("senza.torna"), "torna_jellyfin"))
        elif pronto:
            pulsanti.append(b(_t("senza.passa"), "senza_jellyfin", bool(imp.get("prova_motore"))))
        else:
            pulsanti.append(b(_t("senza.passa_senza_copia"), "senza_jellyfin", False, senza_copia=True))
        passo = {"n": "autonomia", "titolo": _t("senza.titolo"), "stato": _t("senza.stato_si" if da_solo else "senza.stato_no"), "colore": "ok" if da_solo else "info",
                 "testo": "\n".join(righe), "pulsanti": pulsanti}
        if not da_solo:
            passo["opzioni"] = [{"tipo": "si_no", "chiave": "motore_mycinema", "testo": _t("senza.solo_motore"), "valore": bool(imp.get("motore_mycinema"))}]
        return passo

    def a_prova_motore(self, c):
        from core import autonomia
        a = self.dati.arc()

        def fn(log):
            esiti = autonomia.prova(a.analisi, a.film, log, getattr(self.app, "_chiusura", None))
            if not esiti:
                raise RuntimeError("Non ho trovato video da provare.")
            impostazioni.imposta("prova_motore", esiti)
            male = sum(not v["ok"] for v in esiti)
            return f"Prova finita: {male} casi su {len(esiti)} non vanno" if male else f"Prova finita: vanno tutti e {len(esiti)} i casi"
        return self._job("prova_motore", "Provo i video senza Jellyfin", fn)

    def a_senza_jellyfin(self, c):
        """Copia quello che sa solo Jellyfin e smette di usarlo. Se la copia non riesce non cambia niente."""
        from core import autonomia, controllo_file, segmenti, streaming
        a, ui = self.dati.arc(), getattr(self.app, "ui", None)
        if a.analisi is None:
            return {"ok": False, "errore": "La libreria si sta ancora leggendo: riprova tra poco."}
        if not controllo_file.proprio("ffmpeg"):
            return {"ok": False, "errore": "Qui FFmpeg è ancora quello di Jellyfin: serve MyCinema installato con il suo installer."}

        def fn(log):
            esito = None
            if not c.get("senza_copia"):
                esito = autonomia.copia(a.analisi, a.film, ui._gestore_player()._segmenti, log, getattr(self.app, "_chiusura", None))
                autonomia.segna_copiato(esito)
            impostazioni.imposta("senza_jellyfin", True)
            self.streaming_stato = None
            streaming.dimentica_risposte()
            self.dati._ricordo.clear()
            self.app.after(0, lambda: self.dati.arc().carica())
            if esito is None:
                return "Fatto: MyCinema non usa più Jellyfin"
            storico = "storico assente" if esito["visioni"] is None else f"{esito['visioni']} visioni"
            return f"Fatto: copiati {esito['visti']} visti, {esito['riprese']} punti di ripresa, {storico} e le sigle di {esito['sigle']} file"
        return self._job("senza_jellyfin", "Passo a MyCinema senza Jellyfin", fn)

    def a_torna_jellyfin(self, c):
        impostazioni.imposta("senza_jellyfin", False)
        self.streaming_stato = None
        self.dati._ricordo.clear()
        self.app.after(0, lambda: self.dati.arc().carica())
        return {"ok": True, "testo": "MyCinema usa di nuovo Jellyfin."}

    @staticmethod
    def _streaming_tradotti(pezzi, problema, conf, com, fuori):
        # I testi della procedura TV/Streaming vengono tradotti sul server, mantenendo invariati i dati dinamici.
        from core.lingua import t as _t
        traduzioni = {"Jellyfin acceso":"streaming.sum.jellyfin_on","Jellyfin non pronto":"streaming.sum.jellyfin_not_ready","Rete pubblica: la TV non vede il PC":"streaming.sum.public_network","Risveglio":"streaming.sum.wake","Risveglio da attivare":"streaming.sum.wake_enable","Scheda video":"streaming.sum.gpu","Scheda video spenta":"streaming.sum.gpu_off","Salta intro":"streaming.sum.skip_intro","Salta intro spento":"streaming.sum.skip_intro_off","Fuori casa":"streaming.sum.away","Fuori casa non attivo":"streaming.sum.away_off","pronto":"streaming.state.ready","da fare":"streaming.state.todo","rete pubblica":"streaming.state.public_network","sulla TV":"streaming.state.on_tv","nessun cavo":"streaming.state.no_cable","attivo":"streaming.state.active","da attivare":"streaming.state.enable","consigliato":"streaming.state.recommended","riserva":"streaming.state.backup","con TMDB":"streaming.state.with_tmdb","serve TMDB":"streaming.state.need_tmdb","tutti attivi":"streaming.state.all_active","da sistemare":"streaming.state.fix","a posto":"streaming.state.ok","installato":"streaming.state.installed","da installare":"streaming.state.install","fatto":"streaming.state.done","sul telefono":"streaming.state.phone","indirizzo pronto":"streaming.state.address_ready","dopo l'accesso":"streaming.state.after_login","importante":"streaming.state.important","Jellyfin sul PC":"streaming.conf.jellyfin_title","Apri Jellyfin":"streaming.conf.open_jellyfin","Aggiorna librerie":"streaming.conf.refresh_libraries","Installa e configura":"streaming.conf.install_configure","App sulla TV Samsung":"streaming.conf.tv_app","Rendi privata la rete":"streaming.conf.make_private","Risveglio dal riposo":"streaming.conf.wake_title","Non trovo una scheda di rete collegata col cavo: il risveglio dalla TV funziona solo via cavo.":"streaming.conf.no_wired_card","Il PC non si sospende?":"streaming.conf.wake_question","Attiva il risveglio":"streaming.conf.enable_wake","Funziona già":"streaming.conf.already_works","Scheda video per lo streaming":"streaming.conf.gpu_title","Attiva la scheda video":"streaming.conf.enable_gpu","Se il PC non si sveglia":"streaming.conf.if_pc_not_wake","Riposo automatico":"streaming.comfort.sleep_title","Riposo dopo":"streaming.comfort.sleep_after","Tienilo sveglio mentre guardo":"streaming.comfort.keep_awake","Se si sveglia e nessuno lo usa, torna a dormire":"streaming.comfort.sleep_if_idle","Torna a dormire dopo":"streaming.comfort.sleep_again_after","«Sei sveglio?» a ogni episodio partito da solo: se non rispondi entro un minuto metto in pausa e torno dov'eri":"streaming.comfort.awake_prompt","«Sei sveglio?» nei film: a ogni quarto metto in pausa, premi Play per continuare":"streaming.comfort.movie_prompt","Sospendi da solo quando il PC non lavora (nessuno lo usa, nessuno guarda, nessun lavoro in corso, nessun gioco a schermo intero)":"streaming.comfort.auto_sleep","Salta la sigla":"streaming.comfort.skip_title","Saghe sulla TV":"streaming.comfort.saga_title","Crea le saghe ora":"streaming.comfort.create_sagas","Extra di Jellyfin":"streaming.comfort.extra_title","Attiva tutto":"streaming.comfort.enable_all","Anteprime mentre scorri: le miniature delle scene quando vai avanti o indietro (si creano ogni 2 ore; mentre guardi si fermano)":"streaming.comfort.preview_line","Chi prepara i video":"streaming.comfort.engine","in prova":"streaming.comfort.engine_trial","MyCinema può preparare i video da solo, senza Jellyfin. Se Jellyfin è spento lo fa comunque.":"streaming.comfort.engine_text","Usa il motore di MyCinema":"streaming.comfort.engine_use","PC leggero":"streaming.comfort.pc_light","Sistema":"streaming.comfort.setup","Tailscale sul PC":"streaming.away.pc_title","Installa Tailscale":"streaming.away.install","Accedi":"streaming.away.sign_in","Accedi a Tailscale":"streaming.away.sign_in_tailscale","Tailscale sul telefono":"streaming.away.phone_title","Nell'app Jellyfin del telefono":"streaming.away.jellyfin_phone","Copia l'indirizzo":"streaming.away.copy_address","Da sapere":"streaming.away.know"}
        traduzioni.update({"Server attivo all'indirizzo ":"streaming.body.server_running_prefix","Librerie: Serie TV, Anime e Film dalla cartella ":"streaming.body.libraries_prefix",". Le aggiorno da solo quando aggiungi file.":"streaming.body.library_auto_update","Jellyfin è installato ma non configurato.":"streaming.body.jellyfin_not_configured","Installo Jellyfin (gratuito) e lo configuro in italiano con le tue cartelle Serie TV, Anime e Film. Windows chiederà una conferma come amministratore.":"streaming.body.install_jellyfin","Sulla TV: Home › App › cerca «Jellyfin» › Installa. Aprila: il server «PC di casa» compare da solo ":"streaming.body.tv_setup_prefix","(se no scrivi ":"streaming.body.tv_setup_fallback","). Entra con l'utente e la password del passo 1.":"streaming.body.tv_login","Windows considera «pubblica» la rete di casa e blocca la TV (errore di connessione). ":"streaming.body.public_network","Va segnata come rete privata: Windows chiederà una conferma come amministratore.\n":"streaming.body.private_network","La TV da sola non sveglia il PC: lo svegli tu dal telefono con un'app «Wake On LAN» (meglio il ":"streaming.body.wol_phone","widget sulla schermata home): MAC ":"streaming.body.wol_widget",", indirizzo ":"streaming.body.wol_address",", porta 9. ":"streaming.body.wol_port","Poi apri Jellyfin sulla TV. In automatico: SmartThings con il driver «Virtual WOL Switch» e la routine «quando la TV si accende → sveglia il PC».":"streaming.body.wol_smartthings","Va attivato il risveglio dalla rete su questa scheda.":"streaming.body.wol_enable","\nSe non si sveglia: nel BIOS «Resume By PCI-E Device» su Enabled ed «ErP Ready» su Disabled (nomi MSI; su altre schede «Power On by PCI-E» / «Wake on PCIe»).":"streaming.body.wol_bios","\nAttenzione: è una scheda USB, il risveglio dipende dalla porta USB.":"streaming.body.wol_usb","\nQuesto PC usa il «Modern Standby»: a riposo resta collegato alla rete e risponde da solo.":"streaming.body.modern_standby","Jellyfin la usa per convertire al volo i file che un dispositivo non legge (TV, iPhone, browser: audio DTS, MKV su iPhone, Dolby Vision, sottotitoli grafici…). Lo streaming resta fluido e il PC fatica poco.":"streaming.body.gpu_active","attivala in Jellyfin: quando la TV, l'iPhone o il browser non leggono un file, la conversione al volo la fa la scheda video invece del processore, senza scatti.":"streaming.body.gpu_enable","Le serie sono anche sul telefono (sezione «Cinema in tasca»): le guardi lì e, se vuoi, le mandi sulla TV con Smart View.":"streaming.body.phone_backup","Il PC va a riposo da solo dopo un po' che non lo usi, e MyCinema lo tiene sveglio finché stai guardando qualcosa sulla TV.":"streaming.body.sleep_auto","Jellyfin riconosce sigla e titoli di coda ascoltando l'audio degli episodi: sulla TV compare «Salta intro», e quando arrivano i titoli di coda il pulsante del prossimo episodio, già selezionato: basta premere OK. (Se non li vedi, una volta per ogni app: Impostazioni › Riproduzione › «Azioni dei segmenti» › Intro e Outro su «Chiedi di saltare», e accendi «Mostra le informazioni del prossimo video».)":"streaming.body.skip_intro"," Lo installo io in Jellyfin (plugin Intro Skipper).":"streaming.body.install_intro_plugin","I film di una stessa saga (es. Il Signore degli Anelli) diventano una «Collezione» in Jellyfin: sulla TV stanno insieme e in ordine. Lo rifaccio da solo quando arrivano film nuovi.":"streaming.body.sagas","Anteprime mentre scorri: le miniature delle scene quando vai avanti o indietro (si creano ogni 2 ore; mentre guardi si fermano)":"streaming.body.preview","Jellyfin: rilegge tutta la libreria ogni 6 ore (i file nuovi li vede subito)\nMentre guardi qualcosa si ferma tutto: anteprime, scansione, Raccolta, copia sul telefono e le analisi. Riparte da solo 5 minuti dopo che hai finito.":"streaming.body.pc_light","Installato.":"streaming.body.tailscale_installed","Lo installo io (Windows chiede una conferma).":"streaming.body.tailscale_installing","Collegato":"streaming.body.connected","Si apre il browser: entra con un account Google, Microsoft o Apple. Usa lo STESSO account anche sul telefono.":"streaming.body.tailscale_login","Dispositivi collegati: ":"streaming.body.devices_connected","Installa l'app «Tailscale» (Play Store / App Store) ed entra con lo stesso account del PC. Quando sei fuori casa lascia Tailscale acceso sul telefono.":"streaming.body.tailscale_phone","Aggiungi un server con questo indirizzo: ":"streaming.body.jellyfin_address_prefix","\nEntra con lo stesso utente di casa. A casa funziona anche questo indirizzo, quindi puoi usare sempre lui.":"streaming.body.jellyfin_home_login","Quando il PC è collegato a Tailscale qui compare l'indirizzo da scrivere nell'app.":"streaming.body.address_after_login","Fuori casa il PC deve essere acceso: il risveglio dalla TV funziona solo in casa. Se esci a lungo, in «Comodità» metti il riposo su «Mai» oppure lascialo acceso.\nSe l'app non si collega, apri Tailscale sul PC e controlla che risulti «Connected».":"streaming.body.away_note"})
        traduzioni.update({"attiva":"streaming.state.active_f","spenta":"streaming.state.inactive"})
        def traduci(valore):
            if not isinstance(valore, str):
                return valore
            for originale, chiave in sorted(traduzioni.items(), key=lambda voce: len(voce[0]), reverse=True):
                valore = valore.replace(originale, _t(chiave))
            return valore
        pezzi = [(traduci(testo), colore) for testo, colore in pezzi]
        for gruppo in (conf, com, fuori):
            for passo in gruppo:
                for campo in ("titolo", "stato", "testo"):
                    if campo in passo:
                        passo[campo] = traduci(passo[campo])
                for pulsante in passo.get("pulsanti", []):
                    pulsante["testo"] = traduci(pulsante.get("testo", ""))
                for opzione in passo.get("opzioni", []):
                    opzione["testo"] = traduci(opzione.get("testo", ""))

        return {"riepilogo": [{"testo": t, "colore": c} for t, c in pezzi], "problema": problema,
                "schede": {"Configurazione": conf, "Comodità": com, "Fuori casa": fuori}}

    # ------------------------------------------------------------------ al telefono
    def _tel(self):
        return principale(self.app, self.app.telefono)

    @staticmethod
    def _var(v):
        try:
            return v.get()
        except Exception:
            return None

    def p_telefono(self, q):
        from core import sincronizza
        pg = self._tel()

        def leggi():
            return {"pc": pg.pc.get(), "tel": pg.tel.get(), "auto": pg.auto.get(), "altrove": pg.altrove.get(),
                    "prossimi": pg.prossimi.get(), "togli_visti": pg.togli_visti.get(), "specchio": pg.specchio.get(),
                    "doppia": pg.doppia.get(), "ordina": pg.ordina.get(), "titoli": pg.titoli.get(),
                    "ordina_pc": pg.ordina_pc.get(), "wifi": list(pg.wifi), "in_corso": pg.in_corso,
                    "log": list(getattr(pg, "righe", []))[-200:], "avanz": dict(getattr(pg, "avanz", None) or {}) or None,
                    "finito": getattr(pg, "finito_testo", "")}
        d = principale(self.app, leggi)
        d["chiedi_visto"] = impostazioni.carica().get("tel_chiedi_visto", True)
        d["cartelle_tel"] = ["/sdcard/Movies/MyCinema"] + list(sincronizza.CARTELLE_TELEFONO)
        d["annulla_pc"] = bool(d["pc"] and os.path.exists(os.path.join(d["pc"], ".devicedesk_rinomina.json")))
        a = d.get("avanz")
        if a:
            fr = a["byte"] / a["tot_byte"] if a.get("tot_byte") else 1
            manca = (a["tot_byte"] - a["byte"]) / a["velocita"] if a.get("velocita", 0) > 0 else 0
            d["avanz"] = {"file": a.get("file"), "frazione": fr,
                          "testo": ("cavo + Wi-Fi  ·  " if a.get("strade", 1) > 1 else "") +
                          f"file {a['n']} di {a['tot_file']}  ·  {gb(a['byte'])} di {gb(a['tot_byte'])}  ·  "
                          f"{a['velocita'] / 1024 ** 2:.0f} MB/s  ·  mancano circa {int(manca // 60)} min"}
        return d

    def p_anteprima(self, q):
        from core import media
        r = self.lavori.risultato("anteprima")
        if self.lavori.in_corso("anteprima"):
            return {"pronta": False}
        if r is None:
            return {"pronta": False, "ferma": True}
        voci = r
        gruppi = {}
        for v in voci:
            gruppi.setdefault(v.get("serie") or "Film", []).append(v)
        ordine = sorted(gruppi, key=lambda g: (g == "Film", not any(x["stato"] == media.CONTROLLARE for x in gruppi[g]),
                                               g.lower()))
        return {"pronta": True,
                "sicuri": sum(1 for v in voci if v["stato"] == media.SICURO),
                "dubbi": sum(1 for v in voci if v["stato"] == media.CONTROLLARE),
                "esclusi": sum(1 for v in voci if v["stato"] == media.ESCLUSO),
                "gruppi": [{"nome": g, "film": g == "Film",
                            "dubbio": any(x["stato"] == media.CONTROLLARE for x in gruppi[g]),
                            "voci": [{"rel": v["rel"], "nuovo": v["nuovo"].split("/")[-1], "originale": v["originale"],
                                      "motivo": v["motivo"], "spuntato": v["stato"] == media.SICURO,
                                      "dubbio": v["stato"] == media.CONTROLLARE}
                                     for v in sorted(gruppi[g], key=lambda x: x["nuovo"].lower())]}
                           for g in ordine]}

    # ------------------------------------------------------------------ impostazioni
    def p_impostazioni(self, q):
        d = self._impostazioni(q)
        if q.get("_remoto"):
            # Il telefono non deve ricevere percorsi locali, credenziali o dettagli interni del backup.
            for k in ("tmdb_chiave", "cartella_dati", "cartella_media", "backup_cartella",
                      "backup_elenco", "backup_errore", "ntfy_nome", "ritorno", "jellyfin_tema"):
                d.pop(k, None)
            d["riposo"] = {"sonno": d["riposo"]["sonno"]}   # quando dorme il PC si decide dal PC
        else:
            from core import visti, profili
            try:
                contesto = profili.contesto_attivo()
                storico = visti.carica(rigorosa=True)
                d["verifica_storico"] = {"conflitto": bool(storico.get("conflitto_inventario")),
                                         "revisione": storico.get("revisione_storico", 0),
                                         "contesto": list(contesto),
                                         "voci": [visti.nome_voce(v) for v in storico.get("conflitti_inventario") or []]}
            except (OSError, ValueError, RuntimeError, TypeError):
                d["verifica_storico"] = {"errore": True}
        return d

    def p_disco_backup(self, q):
        """Il backup è su un altro disco? A parte, perché riconoscere i dischi può richiedere secondi."""
        from core import android, backup
        if q.get("_remoto"):
            return {}
        return {"indipendente": backup.indipendenza_fisica(android.cartella_dati(), backup.destinazione())}

    def _impostazioni(self, q):
        from core import aggiornamenti, android, backup, notifiche_tel, sfondo, tmdb
        from core.versione import VERSIONE
        imp = impostazioni.carica()
        try:
            avvio = sfondo.avvio_attivo()
        except Exception:
            avvio = False
        from core import tema_jellyfin
        tema = tema_jellyfin.stato()
        return {"jellyfin_tema": tema, "versione": VERSIONE, "repo": aggiornamenti.repo() or "", "cartella_media": cartella_media(),
                "lingua": imp.get("lingua") or "it", "tmdb": tmdb.attivo(), "tmdb_chiave": tmdb.chiave() or "", "nomi_italiani": imp.get("nomi_italiani", True),
                "avvio": avvio, "sfondo": imp.get("sfondo", True), "notifiche": imp.get("notifiche", True),
                "icona": bool(getattr(self.app, "icona", None) and self.app.icona.attiva),
                "ntfy_attivo": imp.get("ntfy_attivo", False), "ntfy_nome": notifiche_tel.argomento(),
                "riepilogo_settimana": imp.get("riepilogo_settimana", True),
                "auto_cancella": imp.get("auto_cancella", True), "pulizia_cestino": imp.get("pulizia_cestino", True),
                "cancella_finiti": imp.get("cancella_finiti", "giorno"),
                "mentre_guardi": imp.get("mentre_guardi", "basso"), "sottotitoli_forzati": imp.get("sottotitoli_forzati", True), "impianto": imp.get("impianto") or "", "sottotitoli_extra": imp.get("sottotitoli_extra", 1), "scorta": imp.get("scorta") or "auto", "riposo": self._riposo(imp),
                **{k: imp.get(k, v) for k, v in impostazioni.PREDEFINITE.items() if k in impostazioni.SCELTE or k in ("salta_sigle", "riquadro_visione", "consigli_altro", "barra_1", "barra_2")},
                "recupera_nuovi": imp.get("recupera_nuovi", True),
                "aggiorna_da_solo": imp.get("aggiorna_da_solo", False),
                "senza_jellyfin": bool(imp.get("senza_jellyfin")), "jellyfin_guardiano": imp.get("jellyfin_guardiano", True), "trame_tv": imp.get("trame_tv", 0),
                "cartella_dati": android.cartella_dati(),
                "backup_auto": imp.get("backup_auto", True), "backup_cartella": backup.destinazione() or "non scelta",
                "backup_ultimo": imp.get("backup_ultimo") or "mai", "backup_elenco": backup.elenco(),
                "backup_tentativo": imp.get("backup_ultimo_tentativo") or "", "backup_esito": imp.get("backup_ultimo_esito") or "",
                "backup_errore": imp.get("backup_ultimo_errore") or "",
                "ritorno": self._ritorno(), "profili": self._profili()}

    @staticmethod
    def _riposo(imp):
        """Quando il PC va a riposo, di giorno e di notte, e che cosa succede se ci si addormenta."""
        from core.lingua import t
        def scelta(chiave, voce, valori, predefinito, nomi=None, **altro):
            return dict({"tipo": "scelta", "chiave": chiave, "testo": t("streaming.comfort." + voce), "valori": valori, "nomi": nomi or valori,
                         "valore": imp.get(chiave, predefinito)}, **altro)
        def si_no(chiave, voce):
            return {"tipo": "si_no", "chiave": chiave, "testo": t("streaming.comfort." + voce), "valore": imp.get(chiave, True)}
        minuti = {"personalizzabile": {"min": 1, "max": 720}}
        ore = lambda da, a: [f"{h % 24:02d}:00" for h in range(da, a)]   # noqa: E731
        return {"ore": [scelta("notte_da", "night_from", ore(20, 27), "23:00", tendina=True), scelta("notte_a", "night_to", ore(4, 12), "07:00", tendina=True)],
                "notte": [scelta("notte", "night", ["Sospendi", "Spegni", "Come di giorno"], "Sospendi", [t("streaming.comfort.night_" + v) for v in ("sleep", "off", "as_day")]),
                          scelta("notte_min", "night_wait", ["10 min", "20 min", "30 min", "60 min"], "20 min", **minuti)],
                "giorno": [si_no("sospendi_da_solo", "auto_sleep"), scelta("riposo_min", "sleep_after", ["15 min", "30 min", "60 min", "Mai"], "30 min", **minuti),
                           si_no("sveglio_streaming", "keep_awake"), si_no("torna_a_dormire", "sleep_if_idle"),
                           scelta("torna_a_dormire_min", "sleep_again_after", ["3 min", "5 min", "10 min"], "5 min")],
                "sonno": [scelta("sonno_quando", "awake_when", ["notte", "sempre"], "notte", [t("streaming.comfort.awake_night"), t("streaming.comfort.awake_always")]),
                          si_no("sonno_attivo", "awake_prompt"), si_no("sonno_film", "movie_prompt")]}

    @staticmethod
    def _profili():
        from core import backup, profili
        try:
            attivo = profili.attivo()
            return {"attivo": attivo["id"],
                    "elenco": [{"id": v["id"], "nome": v["nome"], "account": v.get("jellyfin_utente") or "",
                                "attivo": v["id"] == attivo["id"]} for v in profili.elenco()],
                    "da_migrare": attivo["id"] == "principale" and not attivo.get("dati_migrati", False),
                    "backup_pronto": bool(backup.destinazione())}
        except Exception:   # noqa: BLE001 - un registro profili illeggibile non deve bloccare le impostazioni
            logging.exception("registro profili")
            return {"attivo": None, "elenco": [], "errore": "Registro dei profili non leggibile."}

    @staticmethod
    def _ritorno():
        from core import rollback
        try:
            st = rollback.stato()
        except Exception:   # noqa: BLE001 - la pagina delle impostazioni deve aprirsi comunque
            logging.exception("stato del ritorno alla versione precedente")
            return {"disponibile": False}
        st.pop("radice", None)
        return st

    def _titolo_identificabile(self, tipo, sid):
        if tipo == "film":
            return self.dati._trova_film(sid)
        if tipo == "serie":
            s = self.dati._trova_serie(sid)
            if s and s.get("componenti"):
                membri = s["componenti"]
                return next((v for v in membri if self.dati._id_serie(v) == sid), membri[0])
            return s
        return None

    def p_identificazione(self, q):
        from core import identificazioni, lingua, tmdb
        if q.get("_remoto"):
            return {"errore": lingua.t("identificazione.solo_pc")}
        tipo = (q.get("tipo") or [""])[0]
        sid = (q.get("id") or [""])[0]
        locale = self._titolo_identificabile(tipo, sid)
        if not locale:
            return {"errore": lingua.t("identificazione.non_trovato")}
        if not tmdb.attivo():
            return {"errore": lingua.t("identificazione.tmdb_non_configurato")}
        nome = locale[0] if tipo == "film" else locale["nome"]
        testo = (q.get("cerca") or [nome])[0].strip()
        anno = (q.get("anno") or [""])[0].strip()
        if not testo or len(testo) > 160 or (anno and not re.fullmatch(r"[12][0-9]{3}", anno)):
            return {"errore": lingua.t("identificazione.ricerca_non_valida")}
        categoria = "movie" if tipo == "film" else "tv"
        try:
            recupero = bool(identificazioni.spostamento_in_corso())
            if re.fullmatch(r"(?:id: *)?[0-9]{1,10}", testo, re.I):
                id_tmdb = int(testo.split(":")[-1])
                voce = tmdb.dettaglio_identificazione(categoria, id_tmdb) if 0 < id_tmdb <= 2_147_483_647 else None
                risultati = [voce] if voce and (not anno or voce["anno"] == anno) else []
            else:
                risultati = [
                    {"id": v["id"], "titolo": v["titolo"], "originale": v["originale"],
                     "anno": v["anno"], "poster": v["immagine"], "trama": v["trama"], "anime": v["anime"]}
                    for v in tmdb.risultati_identificazione(categoria, testo, anno or None)[:15]
                    if not anno or v["anno"] == anno]
        except (OSError, RuntimeError, ValueError):
            return {"errore": lingua.t("identificazione.tmdb_non_risponde")}
        for voce in risultati:
            voce["poster"] = _img(voce["poster"])
        return {"ricerca": testo, "risultati": risultati, "recupero": recupero}

    def p_identificazione_anteprima(self, q):
        from core import lingua, rinomina_identificazione, tmdb
        if q.get("_remoto"):
            return {"errore": lingua.t("identificazione.solo_pc")}
        tipo, sid = (q.get("tipo") or [""])[0], (q.get("id") or [""])[0]
        locale = self._titolo_identificabile(tipo, sid)
        valore = (q.get("tmdb") or [""])[0]
        if not locale or not re.fullmatch(r"[1-9][0-9]{0,9}", valore) or int(valore) > 2_147_483_647:
            return {"errore": lingua.t("identificazione.id_non_valido")}
        id_tmdb = int(valore)
        try:
            dettaglio = tmdb.dettaglio_identificazione("movie" if tipo == "film" else "tv", id_tmdb)
            if dettaglio:
                dettaglio["poster"] = _img(dettaglio["poster"])
                dati = tmdb.film_per_id(id_tmdb) if tipo == "film" else tmdb.scheda_serie(locale["nome"], id_tmdb=id_tmdb)
                if dati:
                    try:
                        _, firma, righe = rinomina_identificazione.anteprima(cartella_media(), tipo, locale, dati)
                    except (OSError, ValueError):
                        return {"dettaglio": dettaglio, "avviso": lingua.t("identificazione.rinomina_bloccata")}
                    return {"dettaglio": dettaglio, "firma": firma, "spostamenti": righe}
        except (OSError, RuntimeError, ValueError):
            pass
        return {"errore": lingua.t("identificazione.tmdb_non_risponde")}

    def a_identificazione_ripristina(self, corpo):
        from core import lingua, rinomina_identificazione
        try:
            if not self.dati.arc().in_corso and rinomina_identificazione.ripristina(cartella_media()):
                return {"ok": True}
        except (OSError, ValueError):
            pass
        return {"ok": False, "errore": lingua.t("identificazione.ripristino_fallito")}

    def a_correggi_identificazione(self, corpo):
        from core import rinomina_identificazione
        with rinomina_identificazione.BLOCCO:
            return self._correggi_identificazione(corpo)

    def _correggi_identificazione(self, corpo):
        from core import identificazioni, lingua, media, rinomina_identificazione, streaming, tmdb
        tipo, sid = corpo.get("tipo"), corpo.get("id")
        id_tmdb = corpo.get("tmdb")
        if type(id_tmdb) is not int or not 0 < id_tmdb <= 2_147_483_647:
            return {"ok": False, "errore": lingua.t("identificazione.id_non_valido")}
        if not tmdb.attivo():
            return {"ok": False, "errore": lingua.t("identificazione.tmdb_non_configurato")}
        archivio = self.dati.arc()
        locale = self._titolo_identificabile(tipo, sid)
        if not locale:
            return {"ok": False, "errore": lingua.t("identificazione.non_trovato")}
        if archivio.in_corso:
            return {"ok": False, "errore": lingua.t("identificazione.libreria_in_corso")}
        try:
            dati = tmdb.film_per_id(id_tmdb) if tipo == "film" else tmdb.scheda_serie(locale["nome"], id_tmdb=id_tmdb)
            if not dati:
                return {"ok": False, "errore": lingua.t("identificazione.tmdb_non_risponde")}
            # Verifica di nuovo la libreria dopo le richieste di rete.
            attuale = self._titolo_identificabile(tipo, sid)
            if archivio.in_corso or attuale != locale:
                return {"ok": False, "errore": lingua.t("identificazione.libreria_in_corso")}
            spostamenti, progresso = [], []
            if corpo.get("firma") is not None:
                if corpo.get("conferma_rinomina") is not True:
                    return {"ok": False, "errore": lingua.t("identificazione.conferma_richiesta")}
                cartella = cartella_media()
                try:
                    if identificazioni.spostamento_in_corso() or getattr(self.app, "guardando", False):
                        raise RuntimeError("Attività in corso")
                    spostamenti, firma, _ = rinomina_identificazione.anteprima(cartella, tipo, locale, dati)
                    if not spostamenti or corpo["firma"] != firma:
                        raise ValueError("Anteprima cambiata")
                    progresso = streaming.salva_progressi_rinomina(spostamenti)
                    _, verifica, _ = rinomina_identificazione.anteprima(cartella, tipo, locale, dati)
                    if verifica != firma:
                        raise ValueError("File cambiati durante la lettura dei progressi")
                except (OSError, RuntimeError, ValueError):
                    return {"ok": False, "errore": lingua.t("identificazione.rinomina_bloccata")}
                if archivio.in_corso or self._titolo_identificabile(tipo, sid) != locale:
                    return {"ok": False, "errore": lingua.t("identificazione.libreria_in_corso")}
            if tipo == "film":
                titolo, anno, percorso = locale
                identificazioni.salva("film", percorso, id_tmdb, titolo, anno)
            else:
                identificazioni.salva("serie", locale["nome"], id_tmdb,
                                       percorsi=[p for episodi in locale["locale"].values() for p in episodi.values()])
            mappa = dict(spostamenti)
            if spostamenti:
                try:
                    rinomina_identificazione.applica(cartella, tipo, locale, spostamenti, progresso)
                except (OSError, ValueError):
                    return {"ok": False, "errore": lingua.t("identificazione.rinomina_fallita")}
            if tipo == "film":
                nuovi = dict(getattr(media.analizza_libreria, "film_info", {}))
                if percorso in mappa:
                    nuovi.pop(percorso, None)
                    archivio.film = [(t, a, mappa.get(p, p)) for t, a, p in archivio.film]
                nuovi[mappa.get(percorso, percorso)] = dict(dati, identificazione_manuale=True)
                media.analizza_libreria.film_info = nuovi
            else:
                copie = {k: [mappa.get(p, p) for p in percorsi] for k, percorsi in locale.get("copie", {}).items()}
                episodi = ({st: {ep: mappa.get(p, p) for ep, p in voci.items()}
                            for st, voci in locale["locale"].items()} if mappa else locale["locale"])
                scheda = media.descrivi_serie(locale["nome"], episodi,
                                             dict(dati, identificazione_manuale=True), locale.get("anime", False), copie)
                parti = [p for s in archivio.analisi for p in (s.get("componenti") or [s])]
                archivio.analisi = media.riconcilia_serie([scheda if p is attuale else p for p in parti])
                media.applica_visti(archivio.analisi)
        except (OSError, RuntimeError, ValueError):
            return {"ok": False, "errore": lingua.t("identificazione.salvataggio_fallito")}
        tmdb.salva_cache()
        self.dati.attori.pop(sid, None)
        self.dati._attori_quando = 0
        self.dati._ricordo.clear()
        if spostamenti:
            for voci in (getattr(archivio, "attivita", None) or {}).values():
                for v in voci or []:
                    if v.get("percorso") in mappa:
                        v["percorso"] = mappa[v["percorso"]]
            streaming.aggiorna_librerie([(p, "Created") for p in mappa.values()] + [(p, "Deleted") for p in mappa])
            return {"ok": True, "rinominati": len(mappa), "progressi_in_attesa": bool(progresso)}
        return {"ok": True}

    def p_lavori(self, q):
        from core import streaming
        return {"lavori": self.lavori.elenco(), "jellyfin_arrivo": streaming.stato_arrivo()}

    # ================================================================== POST
    # Dal telefono si può fare SOLO quello che è in questo elenco (tutto il resto: «Questa si fa dal PC»).
    # Un'azione nuova è quindi bloccata finché qualcuno non decide che è sicura anche da un altro dispositivo.
    DAL_TELEFONO = {
        "aggiorna_libreria", "libreria_riprova", "lista_aggiungi", "lista_togli", "sonno_ignora", "sonno_torna",
        "sposta", "consigli", "statistiche", "raccogli", "raccolta_conferma", "raccolta_conferma_gruppo",
        "raccolta_ignora", "controlla",
        "streaming_controlla", "aggiorna_librerie", "risveglio_ok", "prepara", "salta_sigla", "tel_chiedi_visti",
        "tel_avvia", "tel_ferma", "tel_differenze", "prova_ntfy", "aggiornamenti", "extra", "saghe", "disco",
        "esito_riavvio_letto", "notifiche_lette", "imposta", "consigli_scarta", "consigli_ripristina",
    }
    # dal telefono solo le preferenze personali, non quelle del PC
    IMPOSTA_DAL_TELEFONO = {"sonno_attivo", "sonno_film", "sonno_quando", "sottotitoli_forzati", "sottotitoli_extra", "impianto", "tel_chiedi_visto", "recupera_nuovi", "ntfy_attivo",
                            "riepilogo_settimana", "uscite_extra", "lingua", "salto_s", "prossimo_dopo", "salta_sigle", "sonno_attesa_s", "consigli_altro"}

    def fai(self, corpo):
        nome = str(corpo.get("azione") or "")
        if corpo.get("_remoto") and (nome not in self.DAL_TELEFONO or
                                     (nome == "imposta" and corpo.get("chiave") not in self.IMPOSTA_DAL_TELEFONO)):
            return _traduci_messaggi_ui({"ok": False, "errore": "Questa si fa dal PC."})
        remoto = corpo.get("_remoto")
        if remoto and _segnaposto_non_valido(corpo):
            return _traduci_messaggi_ui({"ok": False, "errore": "La pagina è vecchia (MyCinema sul PC è stato riavviato): aggiornala e riprova."})
        fn = getattr(self, "a_" + nome, None)
        if not fn:
            return _traduci_messaggi_ui({"ok": False, "errore": "azione sconosciuta"})
        r = fn(dal_remoto(corpo) if remoto else corpo)
        r = r if isinstance(r, dict) else {"ok": True}
        r = _traduci_messaggi_ui(r)
        return ripulisci_remoto(r) if remoto else r

    def _job(self, chiave, titolo, fn, poi=None):
        ok = self.lavori.avvia(chiave, titolo, fn, poi)
        return {"ok": True, "lavoro": chiave} if ok else {"ok": False, "errore": "Ci sto già lavorando"}

    # ------------------------------------------------------------------ generali
    def a_imposta(self, c):
        """Una casella o una scelta delle impostazioni (solo chiavi conosciute)."""
        permesse = {"raccolta_auto", "raccolta_migliora", "sveglio_streaming", "torna_a_dormire", "torna_a_dormire_min", "sonno_attivo",
                    "sonno_film", "sottotitoli_forzati", "sospendi_da_solo", "sfondo", "notifiche", "ntfy_attivo", "riepilogo_settimana",
                    "auto_cancella", "pulizia_cestino", "backup_auto", "recupera_nuovi", "tel_chiedi_visto",
                    "aggiorna_da_solo", "jellyfin_guardiano", "cancella_finiti", "mentre_guardi",
                    "streaming_scheda", "uscite_extra", "lingua", "motore_mycinema",
                    "riposo_min", "impianto", "scorta", "sottotitoli_extra", "sonno_quando", "notte", "notte_min", "notte_da", "notte_a", "trame_tv",
                    "salta_sigle", "riquadro_visione", "consigli_altro", "barra_1", "barra_2", *impostazioni.SCELTE}
        k, v = c.get("chiave"), c.get("valore")
        if k not in permesse:
            return {"ok": False, "errore": "impostazione sconosciuta"}
        if k == "lingua":
            from core import lingua
            try:
                scelta = lingua.imposta_lingua(v)
            except ValueError as exc:
                return {"ok": False, "errore": str(exc)}
            return {"ok": True, "lingua": scelta, "lingua_effettiva": lingua.lingua_attiva()}
        if k == "riposo_min":
            minuti = 0 if v == "Mai" else minuti_riposo(v)
            if minuti is None:
                return {"ok": False, "errore": "Scrivi un numero di minuti tra 1 e 720 (12 ore)."}
            v = "Mai" if not minuti else f"{minuti} min"
        if k == "notte_min":
            if minuti_riposo(v) is None:
                return {"ok": False, "errore": "Scrivi un numero di minuti tra 1 e 720 (12 ore)."}
            v = f"{minuti_riposo(v)} min"
        if k == "impianto" and v not in ("", "casse", "soundbar", "5.1", "7.1", "cuffie"):
            return {"ok": False, "errore": "impostazione sconosciuta"}
        if k == "scorta" and v not in ("auto", "normale", "grande"):
            return {"ok": False, "errore": "impostazione sconosciuta"}
        if k == "sottotitoli_extra":
            if str(v) not in ("0", "1", "2"):
                return {"ok": False, "errore": "impostazione sconosciuta"}
            v = int(v)
        if k in impostazioni.SCELTE:
            if str(v) not in map(str, impostazioni.SCELTE[k]):
                return {"ok": False, "errore": "impostazione sconosciuta"}
            v = int(v)
        if k in ("barra_1", "barra_2") and v not in impostazioni.PAGINE_BARRA:
            return {"ok": False, "errore": "impostazione sconosciuta"}
        if k == "sonno_quando" and v not in ("notte", "sempre"):
            return {"ok": False, "errore": "impostazione sconosciuta"}
        if k == "notte" and v not in ("Sospendi", "Spegni", "Come di giorno") or k in ("notte_da", "notte_a") and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(v)):
            return {"ok": False, "errore": "impostazione sconosciuta"}
        if k == "raccolta_migliora" and type(v) is not bool:
            return {"ok": False, "errore": "impostazione sconosciuta"}
        if k == "trame_tv":
            from core import trame_tv
            v = int(v) if str(v) in {"0", *map(str, trame_tv.LIMITI)} else None
            if v is None:
                return {"ok": False, "errore": "impostazione sconosciuta"}
        impostazioni.imposta(k, v)
        if k == "consigli_altro":
            self._calcola_consigli(False, silenzioso=True)
        if k == "cancella_finiti":
            self.app._pulizia_in_attesa = True   # vale anche per i film già visti: il guardiano li riconsidera
        if k == "trame_tv" and callable(getattr(self.app, "_trame_tv", None)):
            self.app.after(0, lambda: self.app._trame_tv(ripeti=False))
        if k == "riposo_min":
            from core import streaming
            threading.Thread(target=lambda: streaming.imposta_riposo(minuti), daemon=True).start()
        return {"ok": True}

    def a_tema_jellyfin(self, c):
        """Applica o rimuove il tema MyCinema dal branding globale di Jellyfin."""
        from core import tema_jellyfin
        attivo = c.get("valore") is True
        risultato = tema_jellyfin.applica() if attivo else tema_jellyfin.togli()
        if risultato.get("errore"):
            return {"ok": False, "errore": risultato["errore"]}
        return {"ok": True, "testo": "Aspetto MyCinema applicato su Jellyfin." if attivo
                else "Aspetto MyCinema rimosso da Jellyfin."}

    def a_apri_url(self, c):
        url = str(c.get("url") or "")
        if url.startswith(("https://", "http://")):
            webbrowser.open(url)
        return {"ok": True}

    def a_apri_cartella(self, c):
        p = str(c.get("percorso") or "")
        if p and os.path.isdir(p) and hasattr(os, "startfile"):
            os.startfile(p)   # noqa: S606 - cartella scelta dall'utente
        return {"ok": True}

    def a_apri_file(self, c):
        """Apre un film o un episodio della libreria con il lettore del PC."""
        p = self.dati.percorso(c)
        if not p or not os.path.exists(p):
            return {"ok": False, "errore": "File non trovato"}
        if hasattr(os, "startfile"):
            os.startfile(p)   # noqa: S606 - file della libreria
        return {"ok": True}

    def a_aggiorna_libreria(self, c):
        a = self.dati.arc()
        self.app.after(0, lambda: a.carica(forza=True))
        return {"ok": True}

    def a_lista_aggiungi(self, c):
        from core import da_vedere
        voci = c.get("voci") or []
        if c.get("serie"):   # episodi mancanti di una stagione, dalla scheda della serie
            s = self.dati._trova_serie(c["serie"])
            if not s:
                return {"ok": False}
            i = s.get("info") or {}
            voci = [{"tipo": "episodio", "nome": s["nome"], "stagione": int(c["st"]), "episodio": int(e["n"]),
                     "titolo": e.get("titolo") or "", "uscita": e.get("data_iso"), "immagine": i.get("immagine"),
                     "tmdb_id": i.get("id") if i.get("fonte") == "tmdb" else None, "url": i.get("url")}
                    for e in c.get("episodi") or []]
        n = da_vedere.aggiungi(*voci)
        return {"ok": True, "n": n}

    def a_lista_togli(self, c):
        from core import da_vedere
        ids = list(c.get("ids") or [])
        ids.extend(da_vedere.chiave_voce(v) for v in c.get("voci") or [])
        da_vedere.togli(*ids)
        return {"ok": True}

    # ------------------------------------------------------------------ home: sonno, sposta, pulizia
    def a_sonno_ignora(self, c):
        from core import sonno
        sonno.togli_segnalibro(c.get("quando"))
        return {"ok": True}

    def a_sonno_torna(self, c):
        from core import sonno, streaming, visti
        seg = next((s for s in sonno.segnalibri() if s["quando"] == c.get("quando")), None)
        if not seg:
            return {"ok": False, "errore": "Non c'è più"}

        def fn(log):
            if sonno.nostro(seg):
                tolti = self.dati.torna_dove_eri(seg)
            else:
                tolti = streaming.torna_al_segnalibro(seg)
                for percorso, serie, st, ep in tolti:
                    visti.togli_da_jellyfin(percorso, serie, st, ep)
            sonno.togli_segnalibro(seg["quando"])
            self.app.after(0, lambda: self.dati.arc().aggiorna_visti(sempre=True))
            return f"Fatto: riprendi da {seg['titolo']}, i {len(tolti)} episodi andati avanti non sono più visti."
        return self._job("sonno", "Torno dov'eri", fn)

    def a_sposta(self, c):
        from core import dispositivi, streaming
        da, a = str(c.get("da") or ""), str(c.get("a") or "")
        if da.startswith("mc:") or a.startswith("mc:"):
            if not (da.startswith("mc:") and a.startswith("mc:")):
                return {"ok": False, "errore": "Si può spostare solo tra due app MyCinema"}
            try:
                dispositivi.sposta(da[3:], a[3:], self.app.ui.nome_video)
            except RuntimeError as exc:
                return {"ok": False, "errore": str(exc)}
            return {"ok": True}
        try:
            x = next(v for v in streaming.in_riproduzione() if v["sessione"] == c.get("da"))
        except StopIteration:
            return {"ok": False, "errore": "Non sta più guardando"}
        streaming.sposta(x, c.get("a"))
        return {"ok": True}

    def a_pulizia_cancella(self, c):
        from core import pulizia_visti, streaming
        scelti = set(c.get("percorsi") or [])
        voci = [v for v in pulizia_visti.candidati(cartella_media()) if v["percorso"] in scelti]
        # Scelta valida solo per questa richiesta: «pulizia_cestino» governa la quarantena automatica.
        cestino = c.get("cestino", True) is not False

        def fn(log):
            log(f"Cancello {len(voci)} file")
            liberati, falliti = pulizia_visti.cancella(voci, cestino, cartella_media(), logging.info)
            nomi_falliti = {f[0]["percorso"] for f in falliti}
            streaming.aggiorna_librerie([(v["percorso"], "Deleted") for v in voci if v["percorso"] not in nomi_falliti])
            self.dati._ricordo.pop("pulizia", None)
            self.app.after(0, lambda: self.dati.arc().carica())
            testo = f"Liberati {gb(liberati)}"
            if falliti:
                testo += f" · {len(falliti)} non cancellati (forse aperti in un lettore)"
            if cestino and liberati:
                testo += " · lo spazio torna libero quando svuoti il Cestino"
            return testo
        return self._job("pulizia", "Cancello i file già visti", fn)

    def p_pulizia(self, q):
        """File già visti ancora sul disco (Impostazioni › Pulizia automatica)."""
        self.dati._ricordo.pop("pulizia", None)
        return {"pulizia": self.dati._cache("pulizia", 600, self._pulizia)}

    def a_pulizia_tieni(self, c):
        from core import pulizia_visti
        pulizia_visti.tieni(c.get("percorsi") or [])
        self.dati._ricordo.pop("pulizia", None)
        return {"ok": True}

    # ------------------------------------------------------------------ consigliati, statistiche
    def a_consigli_scarta(self, c):
        """«Non mi interessa»: il titolo non viene più consigliato (per questo profilo)."""
        k = str(c.get("chiave") or "")[:80]
        if not k:
            return {"ok": False, "errore": "titolo sconosciuto"}
        scartati = list(impostazioni.carica().get("consigli_scartati") or [])
        if k not in scartati:
            scartati.append(k)
            impostazioni.imposta("consigli_scartati", scartati[-2000:])
        return {"ok": True}

    def a_consigli_ripristina(self, c):
        impostazioni.imposta("consigli_scartati", [])
        return {"ok": True}

    def a_consigli(self, c):
        self.lavori._v.pop("consigli", None)
        return {"ok": bool(self._calcola_consigli(True))}

    def a_statistiche(self, c):
        self.lavori._v.pop("statistiche", None)
        return {"ok": bool(self._calcola_statistiche())}

    # ------------------------------------------------------------------ raccolta
    def _voce_dubbia(self, sorgente):
        from core import raccolta
        return raccolta.stato()["da_controllare"].get(sorgente)

    def _raccogli(self, fn_core, titolo):
        def fn(log):
            from core.compiti import accoda_home_raccolta
            fatti = fn_core(log, lambda voci: accoda_home_raccolta(self.app, voci)) or []
            if fatti:
                from core.compiti import dopo_raccolta
                self.app.after(0, lambda: dopo_raccolta(self.app, fatti, avvisa=False))
            return (f"Fatto: {len(fatti)} file portati nella cartella dei film." if fatti else
                    "Niente di nuovo da portare.")
        return self._job("raccolta", titolo, fn)

    def a_raccogli(self, c):
        from core import raccolta
        dest = raccolta.destinazione(cartella_media())
        if not dest or not os.path.isdir(dest):
            return {"ok": False, "errore": "Scegli prima la cartella di destinazione (Raccolta › Cambia)."}
        if raccolta.in_corso():
            return {"ok": False, "errore": "La Raccolta sta già lavorando"}
        return self._raccogli(lambda log, dopo: raccolta.raccogli(dest, log, stop=getattr(self.app, "_chiusura", None), app=self.app, dopo=dopo)[0], "Raccolta: cerco file nuovi")

    def a_raccolta_aggiungi(self, c):
        from core import raccolta
        p = c.get("percorso") or scegli_cartella(self.app, "Cartella da cui prendere episodi, film e anime")
        if not p:
            return {"ok": False}
        errore = raccolta.conflitto(p, raccolta.destinazione(cartella_media()))
        if errore:
            return {"ok": False, "errore": errore}
        raccolta.aggiungi_cartella(p, "sposta")
        return {"ok": True}

    def a_raccolta_destinazione(self, c):
        """Sceglie dove la Raccolta porta i file (finestra di Windows se non arriva un percorso)."""
        from core import raccolta
        p = c.get("percorso") or scegli_cartella(self.app, "Cartella dove portare episodi, film e anime")
        if not p:
            return {"ok": False}
        p = os.path.normpath(p)
        for x in raccolta.cartelle():
            errore = raccolta.conflitto(x["percorso"], p)
            if errore:
                return {"ok": False, "errore": f"{errore} (Controlla: {x['percorso']})"}
        try:
            os.makedirs(p, exist_ok=True)
        except OSError as exc:
            return {"ok": False, "errore": f"Non riesco a usare questa cartella: {exc.strerror or exc}"}
        try:
            raccolta.imposta_destinazione(p)
        except OSError as exc:
            return {"ok": False, "errore": str(exc)}
        libreria = cartella_media() or ""
        diversa = os.path.normcase(os.path.abspath(p)) != os.path.normcase(os.path.abspath(libreria)) if libreria else True
        return {"ok": True, "chiede_libreria": diversa}

    def a_raccolta_libreria_segue(self, c):
        """La libreria (MyCinema e Jellyfin) usa la cartella di destinazione della Raccolta."""
        from core import raccolta, streaming
        dest = raccolta.destinazione_scelta()
        if not dest or not os.path.isdir(dest):
            return {"ok": False, "errore": "Scegli prima la cartella di destinazione."}
        impostazioni.imposta("cartella_media", dest)
        avviso = ""
        token = streaming.token_attivo()
        if token and streaming.in_esecuzione():
            try:
                streaming.aggiungi_percorso_librerie(dest, token, logging.info)
            except Exception as exc:
                logging.exception("librerie Jellyfin")
                avviso = f"MyCinema usa la nuova cartella, ma Jellyfin no: {exc}"
        self.app.after(0, lambda: self.dati.arc().carica(forza=True))
        return {"ok": True, "avviso": avviso}

    def a_raccolta_destinazione_predefinita(self, c):
        """Torna a usare la cartella della libreria come destinazione."""
        from core import raccolta
        try:
            raccolta.imposta_destinazione("")
        except OSError as exc:
            return {"ok": False, "errore": str(exc)}
        return {"ok": True}

    def a_raccolta_togli(self, c):
        from core import raccolta
        raccolta.togli_cartella(c.get("percorso"))
        return {"ok": True}

    def a_raccolta_modo(self, c):
        from core import raccolta
        raccolta.aggiungi_cartella(c.get("percorso"), "copia" if c.get("modo") == "copia" else "sposta")
        return {"ok": True}

    def a_raccolta_conferma_gruppo(self, c):
        """Una conferma per gli episodi mostrati insieme: ognuno resta legato alla proposta che hai visto."""
        from core import raccolta
        richieste = c.get("voci")
        if not isinstance(richieste, list) or not 1 <= len(richieste) <= 200 or not all(isinstance(r, dict) for r in richieste):
            return {"ok": False, "errore": "Proposta cambiata: aggiorna la lista e ricontrolla il file"}
        dest, voci = raccolta.destinazione(cartella_media()), []
        for r in richieste:
            v = self._voce_dubbia(r.get("sorgente"))
            if (not v or not r.get("revisione") or v.get("revisione") != r["revisione"] or v.get("sostituisce")
                    or v.get("tipo") != "episodio" or not raccolta.confermabile(v, dest)):
                return {"ok": False, "errore": "Proposta cambiata: aggiorna la lista e ricontrolla il file"}
            voci.append(v)
        if len({(v.get("serie"), v.get("stagione")) for v in voci}) != 1 or len({v["sorgente"] for v in voci}) != len(voci):
            return {"ok": False, "errore": "Proposta cambiata: aggiorna la lista e ricontrolla il file"}

        def sposta(log, dopo):
            fatti, errori, stop = [], [], getattr(self.app, "_chiusura", None)
            for v in voci:
                if stop is not None and stop.is_set():
                    break
                try:   # un file in uso non ferma gli altri: resta tra quelli da controllare
                    riusciti = raccolta.conferma(v, stop=stop, app=self.app, dopo=dopo, log=log)
                    fatti += riusciti
                    if not riusciti:
                        errori.append("il file non è stato spostato")
                except Exception as exc:
                    errori.append(str(exc))
            if errori and not fatti and not (stop is not None and stop.is_set()):
                raise RuntimeError(errori[0])
            if errori:
                log(f"{len(errori)} file restano da controllare: {errori[0]}")
            return fatti
        return self._raccogli(sposta, f"Sposto {len(voci)} file")

    def a_raccolta_conferma(self, c):
        from core import raccolta
        v = self._voce_dubbia(c.get("sorgente"))
        if not v:
            return {"ok": False, "errore": "Non c'è più"}
        if v.get("revisione") != c.get("revisione") or not raccolta.confermabile(v, raccolta.destinazione(cartella_media())):
            return {"ok": False, "errore": "Proposta cambiata: aggiorna la lista e ricontrolla il file"}

        def sposta(log, dopo):
            from core import attivita
            righe, stop = [], getattr(self.app, "_chiusura", None)

            def scrivi(testo):
                righe.append(str(testo).strip())
                log(testo)
            fatti = raccolta.conferma(v, stop=stop, app=self.app, dopo=dopo, log=scrivi)
            if not fatti and not (stop is not None and stop.is_set()):
                # «Niente di nuovo da portare» qui sembrerebbe un successo
                partito = bool(righe) and righe[0].startswith(("Sposto ", "Copio "))
                motivo = righe[-1] if len(righe) > partito else "il file non è stato spostato"
                errore = RuntimeError(motivo)
                if partito:
                    attivita.gia_segnalato(errore)   # la riga del trasferimento dice già perché
                raise errore
            return fatti
        return self._raccogli(sposta, "Sposto il file")

    def a_raccolta_sostituisci(self, c):
        """Solo dal PC e su conferma: la copia nuova prende il posto di quella in libreria, che va in quarantena."""
        from core import raccolta
        v = self._voce_dubbia(c.get("sorgente"))
        if (c.get("_remoto") or c.get("conferma") is not True or not v or not v.get("sostituisce")
                or not c.get("revisione") or v.get("revisione") != c["revisione"]):
            return {"ok": False, "errore": "Proposta cambiata: aggiorna la lista e ricontrolla il file"}

        def sostituisci(log, dopo):
            righe = []

            def scrivi(testo):
                righe.append(str(testo).strip())
                log(testo)
            stop = getattr(self.app, "_chiusura", None)
            fatti = raccolta.sostituisci(v, stop=stop, app=self.app, dopo=dopo, log=scrivi)
            if not fatti and not (stop is not None and stop.is_set()):
                raise RuntimeError(righe[-1] if righe else "la copia attuale è rimasta al suo posto")
            return fatti
        return self._raccogli(sostituisci, "Sostituisco il film")

    def a_doppioni(self, c):
        from core import qualita, raccolta
        dest = raccolta.destinazione(cartella_media())
        if c.get("_remoto") or not dest or not os.path.isdir(dest):
            return {"ok": False, "errore": "Scegli prima la cartella di destinazione (Raccolta › Cambia)."}

        def fn(log):
            self.doppioni = qualita.doppioni(dest, getattr(self.app, "_chiusura", None), log)
            return f"Film in più copie: {len(self.doppioni)}"
        return self._job("doppioni", "Cerco i film doppi", fn)

    def _gruppo_doppione(self, percorsi):
        return next((g for g in self.doppioni or [] if {x["percorso"] for x in g["copie"]} == set(percorsi)), None)

    def p_copie_film(self, q):
        """I file dello stesso film: quanti sono e, sul PC, in cosa cambiano dopo il confronto."""
        copie = [p for _, _, p in self.dati.copie_film((q.get("id") or [""])[0])]
        if len(copie) < 2:
            return {"n": len(copie)}
        if q.get("_remoto"):
            return {"n": len(copie), "remoto": True}
        gruppo = self._gruppo_doppione(copie)
        voci = []
        for p in copie:
            x = next((x for x in gruppo["copie"] if x["percorso"] == p), None) if gruppo else None
            try:
                dimensione = os.path.getsize(p)
            except OSError:
                dimensione = 0
            voci.append({"percorso": p, "nome": os.path.basename(p), "peso": gb(dimensione), "byte": dimensione,
                         "descrizione": x["descrizione"] if x else "", "motivi": x["motivi"] if x else [],
                         "superata": bool(x and x["superata_da"]), "identita": [str(n) for n in x["identita"] or []] if x else []})
        return {"n": len(copie), "copie": voci, "confrontato": bool(gruppo and "identici" in gruppo),
                "identici": bool(gruppo and gruppo.get("identici")), "in_corso": self.lavori.in_corso("doppioni")}

    def a_copie_film(self, c):
        """Confronta i file di un film: contenuto se pesano uguale, tracce se sono diversi. Legge soltanto."""
        from core import identificazioni, qualita
        if c.get("_remoto"):
            return {"ok": False, "errore": "Questa si fa dal PC."}
        copie = [p for _, _, p in self.dati.copie_film(c.get("film"))]
        if len(copie) < 2:
            return {"ok": False, "errore": "Di questo film c'è un file solo."}
        solo = {identificazioni.percorso_canonico(p) for p in copie}

        def fn(log):
            trovati = qualita.doppioni(cartella_media(), getattr(self.app, "_chiusura", None), log, solo=solo, contenuto=True)
            if not trovati:
                raise RuntimeError("Non riesco a leggere le due copie: riprova.")
            nuovi = {x["percorso"] for x in trovati[0]["copie"]}
            self.doppioni = [g for g in self.doppioni or [] if not nuovi & {x["percorso"] for x in g["copie"]}] + trovati[:1]
            return "I file sono identici" if trovati[0]["identici"] else "I file sono diversi"
        return self._job("doppioni", "Confronto le copie del film", fn)

    def a_doppione_togli(self, c):
        """Solo dal PC: una copia alla volta, esattamente quella mostrata, e solo se ne resta un'altra che funziona."""
        from core import coordinatore, qualita
        if c.get("_remoto") or c.get("conferma") is not True:
            return {"ok": False, "errore": "Questa si fa dal PC."}
        gruppo = next((g for g in self.doppioni or [] if any(x["percorso"] == c.get("percorso") for x in g["copie"])), None)
        copia = next((x for x in gruppo["copie"] if x["percorso"] == c["percorso"]), None) if gruppo else None
        if not copia or not copia["identita"] or [str(n) for n in copia["identita"]] != c.get("identita"):
            return {"ok": False, "errore": "La lista è cambiata: riprova"}

        def fn(log):
            stop = getattr(self.app, "_chiusura", None)
            with coordinatore.lavoro("Raccolta: doppione in quarantena", self.app, stop):
                qualita.togli_copia(copia, [x for x in gruppo["copie"] if x is not copia], self.app, stop)
            gruppo["copie"].remove(copia)
            self.doppioni = [g for g in self.doppioni if len(g["copie"]) > 1]
            self.app.after(0, lambda: self.dati.arc().carica())
            return f"In quarantena: {os.path.basename(copia['percorso'])}"
        return self._job("doppioni", "Metto da parte un doppione", fn)

    def a_raccolta_ignora(self, c):
        from core import raccolta
        v = self._voce_dubbia(c.get("sorgente"))
        if not v or not c.get("revisione") or v.get("revisione") != c["revisione"] or not raccolta.ignora(v, verifica_revisione=True):
            return {"ok": False, "errore": "Proposta cambiata: aggiorna la lista e ricontrolla il file"}
        return {"ok": True}

    def a_raccolta_nome(self, c):
        from core import raccolta
        v = self._voce_dubbia(c.get("sorgente"))
        nome = str(c.get("nome") or "").strip()
        if not v or not nome or not c.get("revisione") or v.get("revisione") != c["revisione"]:
            return {"ok": False, "errore": "Proposta cambiata: aggiorna la lista e ricontrolla il file"}
        if not raccolta.rinomina_serie(v, nome, verifica_revisione=True):
            return {"ok": False, "errore": "Proposta cambiata: aggiorna la lista e ricontrolla il file"}
        return self.a_raccogli({})

    def a_raccolta_annulla(self, c):
        from core import raccolta, profili
        contesto = profili.contesto_attivo()
        storico = list(reversed(raccolta.stato(strict=True)["storico"]))[:40]
        i = c.get("i")
        revisione = c.get("revisione")
        if (type(i) is not int or not 0 <= i < len(storico)
                or storico[i].get("nuovo") != c.get("nuovo")
                or not isinstance(revisione, str) or not re.fullmatch(r"[0-9a-f]{64}", revisione)
                or not hmac.compare_digest(_revisione_storico_raccolta(storico[i], contesto), revisione)
                or contesto != profili.contesto_attivo()):
            return {"ok": False, "errore": "La lista è cambiata: riprova"}
        try:
            nota = raccolta.annulla(storico[i], stop=getattr(self.app, "_chiusura", None), app=self.app)
        except OSError as exc:
            return {"ok": False, "errore": f"Non riesco a rimetterlo a posto: {exc}"}
        self.app.after(0, lambda: self.dati.arc().carica())
        return {"ok": True, **({"avviso": nota} if nota else {})}

    # ------------------------------------------------------------------ controllo file
    def _voci_controllo(self, percorsi):
        p = set(percorsi or [])
        return [x for x in self.controllo or [] if x["percorso"] in p]

    def _ricontrolla(self, voci):
        from core import controllo_file
        for x in voci:
            try:
                x["info"] = controllo_file.leggi(x["percorso"])
                x["problemi"] = controllo_file.valuta(x["info"], controllo_file.sottotitoli_esterni(x["percorso"]))
            except Exception:
                pass

    def a_controlla(self, c):
        from core import controllo_file
        if not cartella_media():
            return {"ok": False, "errore": "Scegli prima la cartella dei film"}

        def fn(log):
            r = controllo_file.controlla_cartella(cartella_media(), lambda i, n, nome: log(
                f"Controllo {i} di {n}: {nome}", i / n if n else None))
            self.controllo = r
            gravi = sum(1 for x in r if any(p["grave"] for p in x["problemi"]))
            return f"Controllati {len(r)} file: {gravi} da sistemare."
        return self._job("controllo", "Controllo i file", fn)

    def a_sistema_audio(self, c):
        from core import controllo_file, streaming
        voci = self._voci_controllo(c.get("percorsi"))

        def fn(log):
            fatti, errori = 0, []
            for i, x in enumerate(voci, 1):
                try:
                    nuovo = controllo_file.sistema_audio(
                        x["percorso"], log, lambda f, i=i, x=x: log(
                            f"Audio {i} di {len(voci)}: {os.path.basename(x['percorso'])} ({f:.0%})", f))
                    if nuovo:
                        x["percorso"] = nuovo
                        fatti += 1
                except Exception as exc:
                    errori.append(f"{os.path.basename(x['percorso'])}: {exc}")
            self._ricontrolla(voci)
            streaming.aggiorna_librerie()
            return f"Audio sistemato in {fatti} file." + (f" Non riusciti: {len(errori)} ({errori[0]})" if errori else "")
        return self._job("controllo", "Sistemo l'audio", fn)

    def _dove(self, x):
        from core import media, tmdb
        a = catalogo.analizza(x["rel"])
        dove = {}
        if a.get("tipo") == "episodio":
            dove = {"serie": a["serie"], "stagione": a["stagione"], "episodio": a["episodio"]}
            try:
                sc = media.scheda_serie(a["serie"], media._carica_cache())
                if sc and sc.get("stato_it") is not None:
                    dove["tmdb_id"] = sc.get("id")
            except Exception:
                pass
        elif a.get("tipo") == "film":
            dove = {"titolo": a.get("titolo"), "anno": a.get("anno")}
            if tmdb.attivo():
                try:
                    f = tmdb.cerca_film(a.get("titolo", ""), a.get("anno"))
                    if f:
                        dove["tmdb_id"] = f["id"]
                except RuntimeError:
                    pass
        return dove

    def a_sottotitoli(self, c):
        from core import sottotitoli
        if not sottotitoli.configurato():
            return {"ok": False, "errore": "account", "account": True}
        voci = self._voci_controllo(c.get("percorsi"))

        def fn(log):
            fatti, non_trovati, errore = 0, 0, None
            for i, x in enumerate(voci, 1):
                log(f"Sottotitoli {i} di {len(voci)}: {os.path.basename(x['percorso'])}", i / len(voci))
                try:
                    srt, _ = sottotitoli.scarica_migliore(x["percorso"], **self._dove(x))
                except RuntimeError as exc:
                    errore = str(exc)
                    if "download" in errore or "non validi" in errore:
                        break
                    continue
                if srt:
                    fatti += 1
                else:
                    non_trovati += 1
            self._ricontrolla(voci)
            testo = f"Sottotitoli italiani scaricati: {fatti}."
            if non_trovati:
                testo += f" Non trovati: {non_trovati}."
            if errore:
                testo += f" {errore}"
            return testo
        return self._job("controllo", "Scarico i sottotitoli", fn)

    def a_sincronizza_sub(self, c):
        from core import controllo_file, sincronia_sub
        ffmpeg = controllo_file._strumento("ffmpeg")
        if not ffmpeg:
            return {"ok": False, "errore": "Serve Jellyfin (porta con sé ffmpeg): installalo da «TV e streaming»."}
        coppie = []
        for radice, _, nomi in os.walk(cartella_media()):
            for n in nomi:
                if os.path.splitext(n)[1].lower() in catalogo.VIDEO:
                    v = os.path.join(radice, n)
                    for e in controllo_file.sottotitoli_esterni(v):
                        if e["lingua"] in controllo_file.LINGUA_ITA and e["percorso"].lower().endswith(".srt"):
                            coppie.append((v, e["percorso"]))
        if not coppie:
            return {"ok": False, "errore": "Non ci sono sottotitoli italiani esterni (.it.srt) nella libreria."}
        if not c.get("confermato"):
            return {"ok": False, "conferma": f"Controllo e riallineo {len(coppie)} sottotitoli italiani al parlato dei "
                                             "video (circa 20 secondi l'uno). Quelli già giusti restano come sono; degli "
                                             "altri tengo una copia .srt.bak."}

        def fn(log):
            spostati, giusti, dubbi = 0, 0, 0
            for i, (v, srt) in enumerate(coppie, 1):
                log(f"Sottotitoli {i} di {len(coppie)}: {os.path.basename(v)}", i / len(coppie))
                try:
                    esito = sincronia_sub.sincronizza(v, srt, ffmpeg)
                except Exception:
                    dubbi += 1
                    continue
                if esito.startswith("spostato"):
                    spostati += 1
                elif esito.startswith("già"):
                    giusti += 1
                else:
                    dubbi += 1
            return f"Sottotitoli: {spostati} riallineati, {giusti} già giusti, {dubbi} lasciati com'erano."
        return self._job("controllo", "Riallineo i sottotitoli", fn)

    def a_account_sottotitoli(self, c):
        from core import sottotitoli
        imp = impostazioni.carica()
        pw = str(c.get("password") or "").strip()
        if not pw and imp.get("os_password"):
            pw = sottotitoli._password()
        sottotitoli.salva_account(str(c.get("chiave") or ""), str(c.get("utente") or ""), pw)
        try:
            sottotitoli.accedi(forza=True)
        except Exception as exc:
            return {"ok": False, "errore": str(exc)}
        return {"ok": True}

    # ------------------------------------------------------------------ cosa sta facendo
    def a_analizza_spazio(self, c):
        from core import analisi_spazio

        cartella = cartella_media()
        if not cartella or not os.path.isdir(cartella):
            return {"ok": False, "errore": "Scegli prima una cartella della libreria valida."}

        def fn(log):
            log("Analizzo lo spazio della libreria; non modifico né elimino file")
            risultato = analisi_spazio.analizza(
                cartella, avanzamento=lambda n: log(f"Analizzati {n} file"))
            self.analisi_spazio = risultato
            return f"Analizzati {risultato['file_analizzati']} file; spazio occupato {risultato['totale_byte']} byte."

        return self._job("analisi_spazio", "Analizzo lo spazio della libreria", fn)

    def a_disco(self, c):
        from core import attivita

        def fn(log):
            log("Guardo chi sta usando il disco")
            self.disco = attivita.chi_usa_il_disco()
            return "Fatto"
        return self._job("disco", "Guardo chi usa il disco", fn)

    # ------------------------------------------------------------------ TV e streaming
    def a_streaming_controlla(self, c):
        return {"ok": bool(self._controlla_streaming())}

    def _streaming_job(self, chiave, titolo, fn):
        def poi(_):
            self._controlla_streaming(silenzioso=True)
        return self._job("st_" + chiave, titolo, fn, poi)

    def a_aggiorna_librerie(self, c):
        from core import streaming
        threading.Thread(target=streaming.aggiorna_librerie, daemon=True).start()
        return {"ok": True}

    def a_risveglio_ok(self, c):
        impostazioni.imposta("risveglio_confermato", True)
        self._controlla_streaming()
        return {"ok": True}

    def a_prepara(self, c):
        from core import streaming
        cart = cartella_media()
        if not cart or not os.path.isdir(cart):
            return {"ok": False, "errore": "Scegli prima la cartella dei film e delle serie (Impostazioni)."}

        def fn(log):
            installer = None
            if not streaming.percorso_jellyfin():
                installer = streaming.scarica_installer(log)
            sc = streaming.scheda_di_rete()
            log("Windows ti chiede la conferma come amministratore…")
            esito = streaming.esegui_come_amministratore(
                streaming.script_preparazione(installer, sc.get("nome") if sc else None, cart))
            logging.info("preparazione streaming: %s", esito)
            log("Avvio Jellyfin…")
            if not streaming.avvia_server():
                raise RuntimeError("Jellyfin non parte: riavvia il PC e premi «Ricontrolla».")
            streaming.configura(cart, log)
            self.app.notifica("TV e streaming pronto", "Ora installa l'app Jellyfin sulla TV.")
            return "Jellyfin pronto: ora installa l'app Jellyfin sulla TV."
        return self._streaming_job("prepara", "Preparo Jellyfin e il risveglio", fn)

    def a_rete_privata(self, c):
        from core import streaming

        def fn(log):
            log("Segno la rete di casa come privata… conferma la richiesta di Windows")
            esito = streaming.esegui_come_amministratore(streaming.script_rete_privata(), timeout=120)
            return "Rete di casa: privata" if "privata=" in (esito or "") else \
                "Non sono riuscito a cambiare il tipo di rete"
        return self._streaming_job("rete", "Rendo privata la rete", fn)

    def a_sblocca_sospensione(self, c):
        from core import streaming

        def fn(log):
            log("Cerco chi blocca la sospensione… conferma la richiesta di Windows")
            esito = streaming.esegui_come_amministratore(streaming.script_blocchi_sospensione(), timeout=120)
            ignorati = [r.split("=", 1)[1] for r in (esito or "").splitlines() if r.startswith("ignorato=")]
            return ("Sistemato: Windows ora ignora " + ", ".join(ignorati) + ". Prova a sospendere il PC." if ignorati
                    else "Nessun programma blocca la sospensione adesso. Se le ventole restano accese, riprova "
                         "mentre succede.")
        return self._job("st_sospensione", "Cerco chi blocca la sospensione", fn)

    def a_salta_sigla(self, c):
        from core import streaming

        def fn(log):
            log("Installo «Salta intro» in Jellyfin (Jellyfin si riavvia, un minuto)")
            ok = streaming.installa_salta_sigla(log)
            return ("Fatto: Jellyfin sta analizzando gli episodi. Quando ha finito (anche qualche ora per una libreria "
                    "grande) sulla TV compare «Salta intro»." if ok else
                    "Il plugin non risulta installato: riprova tra poco.")
        return self._streaming_job("sigla", "Attivo «Salta intro»", fn)

    def a_precisione(self, c):
        from core import streaming

        def fn(log):
            righe = streaming.precisione_sigle(lambda i, n: log(f"Leggo gli episodi… {i} di {n}", i / n if n else None))
            tot = sum(r["episodi"] for r in righe)
            return {"testo": f"{tot} episodi: sigla riconosciuta in {sum(r['sigla'] for r in righe)}, titoli di coda in "
                             f"{sum(r['coda'] for r in righe)}. (Alcune serie non hanno una sigla vera: lì è normale "
                             "che manchi.)", "righe": righe}
        return self._job("precisione", "Controllo sigle e titoli di coda", fn)

    def p_precisione(self, q):
        r = self.lavori.risultato("precisione")
        v = self.lavori._v.get("precisione")
        return {"in_corso": self.lavori.in_corso("precisione"), "risultato": r,
                "testo": v["testo"] if v else ""}

    def a_correggi_sigle(self, c):
        from core import streaming

        def fn(log):
            log("Controllo dove sono le sigle")
            n = streaming.correggi_sigle(log)
            return f"Sigle corrette in {n} episodi." if n else "Nessuna sigla da correggere."
        return self._job("correggi_sigle", "Correggo le sigle riconosciute male", fn)

    def a_analizza_sigle(self, c):
        from core import streaming
        try:
            n = streaming.analizza_sigle_ora()
        except Exception as exc:
            return {"ok": False, "errore": f"Non sono riuscito a farla partire: {exc}"}
        return {"ok": True, "testo": "Analisi partita: per gli episodi che mancano ci vuole qualche minuto per stagione."
                if n else "L'analisi è già in corso."}

    def a_extra(self, c):
        from core import streaming

        def fn(log):
            note = []
            esito = streaming.installa_plugin(list(streaming.PLUGIN_EXTRA), log)
            note += [f"{n}: {'ok' if v else 'non disponibile'}" for n, v in esito.items()]
            if esito.get("AniList"):
                streaming.anime_con_anilist(log)
            streaming.attiva_anteprime(log)
            note.append("Anteprime: attivate")
            return "Fatto. " + " · ".join(note)
        return self._streaming_job("extra", "Installo gli extra di Jellyfin", fn)

    def a_saghe(self, c):
        from core import media, streaming, tmdb
        a = self.dati.arc()
        if not a.film or not tmdb.attivo() or not streaming.token_disponibile():
            return {"ok": False, "errore": "Per le saghe servono la libreria caricata, la chiave TMDB e Jellyfin."}

        def fn(log):
            n = streaming.crea_collezioni(media.saghe_libreria(a.film), log)
            return f"Saghe sulla TV: {n} collezioni pronte in Jellyfin." if n else \
                "Nessuna saga con almeno due film nella libreria (o Jellyfin non ha ancora letto i film)."
        return self._job("st_saghe", "Creo le saghe", fn)

    def a_nvidia(self, c):
        from core import streaming

        def fn(log):
            streaming.attiva_nvidia()
            return "Fatto: Jellyfin ora usa la scheda video NVIDIA per le conversioni al volo."
        return self._streaming_job("nvidia", "Attivo la scheda video", fn)

    def a_pc_leggero(self, c):
        from core import pc_leggero

        def fn(log):
            pc_leggero.sistema(log)
            impostazioni.imposta("pc_leggero", True)
            return "Scansioni di Jellyfin sistemate."
        return self._streaming_job("leggero", "Sistemo le scansioni di Jellyfin", fn)

    def a_installa_ts(self, c):
        from core import fuori_casa
        winget = fuori_casa.installa()
        return {"ok": True, "testo": "Installo Tailscale: conferma la richiesta di Windows, poi premi «Ricontrolla»."
                if winget else "Ho aperto la pagina di Tailscale: scarica e installa, poi premi «Ricontrolla»."}

    def a_accedi_ts(self, c):
        from core import fuori_casa

        def fn(log):
            log("Apro l'accesso a Tailscale nel browser")
            ok = fuori_casa.accedi()
            return "Entra nel browser, poi premi «Ricontrolla»." if ok else \
                "Usa l'icona di Tailscale vicino all'orologio › Log in, poi «Ricontrolla»."
        return self._job("st_ts", "Accesso a Tailscale", fn)

    # ------------------------------------------------------------------ al telefono
    def a_tel_imposta(self, c):
        """Cambia una casella o una cartella e salva."""
        k, v = c.get("chiave"), c.get("valore")
        if k == "chiedi_visto":
            impostazioni.imposta("tel_chiedi_visto", bool(v))
            return {"ok": True}
        if k not in ("pc", "tel", "auto", "altrove", "prossimi", "togli_visti", "specchio", "doppia", "ordina", "titoli",
                     "ordina_pc"):
            return {"ok": False}
        pg = self._tel()

        def metti():
            getattr(pg, k).set(v)
            pg.salva()
        principale(self.app, metti)
        return {"ok": True}

    def a_tel_chiedi_visti(self, c):
        """Notifiche «✓ L'ho visto» per i video già sul telefono (copiati prima di attivare ntfy) non ancora visti."""
        from core import android, notifiche_tel, sincronizza, visti, visti_telefono
        if not notifiche_tel.attive():
            return {"ok": False, "errore": "Attiva prima le notifiche sul telefono (Impostazioni › Notifiche anche sul telefono)."}
        pg = self._tel()
        pc, tel, ordina, titoli = principale(self.app, lambda: (pg.pc.get(), pg.tel.get(), pg.ordina.get(), pg.titoli.get()))
        ser = pg._telefono(avvisa=False)
        if not ser:
            return {"ok": False, "errore": "Non trovo il telefono: deve essere collegato (cavo o Wi-Fi)."}

        def fn(log):
            log("Guardo cosa c'è sul telefono")
            gia = sincronizza.copiati_prima(android.id_stabile(ser), tel)
            loc = sincronizza.elenco_locale(pc)
            if ordina:
                loc = catalogo.applica_a_locali(loc, titoli, pc)
            d = visti.carica()
            da_chiedere = []
            for rel in sorted(gia):
                if rel not in loc:
                    continue
                a = catalogo.analizza(rel)
                if a.get("tipo") == "episodio":
                    if (a.get("stagione"), a.get("episodio")) in visti.episodi_visti(d, a.get("serie") or ""):
                        continue
                elif a.get("tipo") == "film":
                    if visti.film_visto(d, a.get("titolo") or ""):
                        continue
                else:
                    continue
                da_chiedere.append((rel, loc[rel][1]))
            vecchia = impostazioni.carica().get("tel_chiedi_visto", True)
            impostazioni.imposta("tel_chiedi_visto", True)
            try:
                visti_telefono.chiedi(da_chiedere)
            finally:
                impostazioni.imposta("tel_chiedi_visto", vecchia)
            return (f"Inviate le notifiche per {len(da_chiedere)} video: quando ne finisci uno tocca il suo «✓»."
                    if da_chiedere else "Sul telefono non ci sono video da segnare: risultano già tutti visti.")
        return self._job("tel_chiedi", "Notifiche «L'ho visto» per il telefono", fn)

    def a_tel_scegli_pc(self, c):
        p = scegli_cartella(self.app, "Cartella del PC da copiare sul telefono")
        if p:
            self.a_tel_imposta({"chiave": "pc", "valore": p})
        return {"ok": bool(p), "percorso": p}

    def _tel_valido(self, pg):
        pc, tel = principale(self.app, lambda: (pg.pc.get(), pg.tel.get()))
        if not pc or not os.path.isdir(pc):
            return "Scegli una cartella del PC valida."
        if not tel.startswith("/sdcard/"):
            return "La cartella del telefono deve iniziare con /sdcard/"
        return None

    def a_tel_avvia(self, c):
        pg = self._tel()
        errore = self._tel_valido(pg)
        if errore:
            return {"ok": False, "errore": errore}
        if pg.in_corso:
            return {"ok": False, "errore": "Sto già copiando"}
        principale(self.app, lambda: (setattr(pg, "finito_testo", ""), pg.avvia()))
        return {"ok": True}

    def a_tel_ferma(self, c):
        self._tel().stop.set()
        return {"ok": True}

    def a_tel_differenze(self, c):
        pg = self._tel()
        errore = self._tel_valido(pg)
        if errore:
            return {"ok": False, "errore": errore}
        principale(self.app, pg.differenze)
        return {"ok": True}

    def a_tel_wifi(self, c):
        pg = self._tel()
        principale(self.app, pg.attiva_wifi)
        return {"ok": True}

    def a_tel_associa(self, c):
        from core import android
        pg = self._tel()
        p, k, cod = (str(c.get(x) or "").strip() for x in ("pair", "connetti", "codice"))
        if not (p and k and cod):
            return {"ok": False, "errore": "Compila tutti e tre i campi."}
        try:
            if not android.percorso_adb():
                android.scarica_adb(pg.scrivi)
            android.associa(p, cod, pg.scrivi)
            if not android.connetti(k):
                raise android.ErroreAndroid("associato, ma la connessione non riesce: controlla «Indirizzo IP e porta»")
            principale(self.app, lambda: pg._ricorda_wifi(k))
        except Exception as exc:
            return {"ok": False, "errore": str(exc)}
        return {"ok": True}

    def a_tel_cartelle(self, c):
        """Sottocartelle di una cartella del telefono (per sceglierne una)."""
        import posixpath
        from core import sincronizza
        pg = self._tel()
        ser = pg._telefono(avvisa=False)
        if not ser:
            return {"ok": False, "errore": "Nessun telefono trovato: collegalo con il cavo (Debug USB attivo) oppure "
                                           "configura il Wi-Fi."}
        radice = "/sdcard"
        p = str(c.get("percorso") or radice).rstrip("/") or radice
        if not p.startswith(radice):
            p = radice
        if c.get("nuova"):
            nome = str(c["nuova"]).replace("/", "-").strip(". ")
            if nome:
                p = posixpath.join(p, nome)
                sincronizza.crea_cartella(ser, p)
        try:
            nomi = sincronizza.sottocartelle(ser, p)
        except Exception as exc:
            return {"ok": False, "errore": str(exc), "percorso": p}
        return {"ok": True, "percorso": p, "nomi": nomi, "radice": radice}

    def a_anteprima(self, c):
        from core import media
        pg = self._tel()
        pc, titoli = principale(self.app, lambda: (pg.pc.get(), pg.titoli.get()))
        if not pc or not os.path.isdir(pc):
            return {"ok": False, "errore": "Scegli prima la cartella del PC."}
        self.lavori._v.pop("anteprima", None)
        return self._job("anteprima", "Controllo i nomi online", lambda log: media.verifica_nomi(pc, titoli=titoli))

    def _salva_scelte(self, c):
        from core import media
        voci = self.lavori.risultato("anteprima") or []
        spunte = c.get("spunte") or {}
        nomi = c.get("nomi") or {}
        cor = catalogo.correzioni()
        for v in voci:
            spuntato = bool(spunte.get(v["rel"], v["stato"] == media.SICURO))
            o = v["originale"]
            cor["escludi"].discard(o)
            cor["conferma"].discard(o)
            if not spuntato:
                cor["escludi"].add(o)
            elif v["stato"] != media.SICURO or v["motivo"] == "confermato da te":
                cor["conferma"].add(o)
        for vecchio, nuovo in nomi.items():
            nuovo = str(nuovo).strip()
            if nuovo and nuovo != vecchio:
                cor["serie"][catalogo.chiave(vecchio)] = nuovo
                for v in voci:
                    if v.get("serie") == vecchio and spunte.get(v["rel"], v["stato"] == media.SICURO):
                        cor["conferma"].add(v["originale"])
                    sorgente = catalogo.analizza(v["originale"])
                    if v.get("serie") == vecchio and sorgente.get("serie"):
                        cor["serie"][catalogo.chiave(sorgente["serie"])] = nuovo
        catalogo.salva_correzioni(cor)

    def a_anteprima_salva(self, c):
        self._salva_scelte(c)
        return self.a_anteprima({})

    def a_anteprima_riordina(self, c):
        from core import media, sincronizza
        pg = self._tel()
        pc, titoli = principale(self.app, lambda: (pg.pc.get(), pg.titoli.get()))
        self._salva_scelte(c)
        mappa = media.mappa_sicura(pc, list(sincronizza.elenco_locale(pc)), titoli)
        n = sum(1 for a, b in mappa.items() if a != b)
        if not n:
            return {"ok": False, "errore": "Niente da rinominare con le scelte attuali."}
        if not c.get("confermato"):
            return {"ok": False, "conferma": f"Rinomino e sposto {n} file (solo quelli spuntati) dentro {pc}. Potrai "
                                             "annullare con «Annulla il riordino del PC»."}
        try:
            catalogo.riordina_pc(pc, mappa, pg.scrivi)
        except OSError as exc:
            return {"ok": False, "errore": f"Riordino non completato: {exc}"}
        return {"ok": True, "testo": f"Riordinati {n} file sul PC."}

    def a_anteprima_annulla_pc(self, c):
        pg = self._tel()
        pc = principale(self.app, lambda: pg.pc.get())
        try:
            catalogo.annulla_riordino(pc, pg.scrivi)
        except (OSError, ValueError) as exc:
            return {"ok": False, "errore": f"Non riesco ad annullare: {exc}"}
        return {"ok": True}

    # ------------------------------------------------------------------ MyCinema sul telefono
    def _indirizzi_telefono(self):
        from core import streaming
        porta = self.app.ui.PORTA_TELEFONO if getattr(self.app, "ui", None) else 47672
        out = []
        try:
            out.append({"dove": "A casa (Wi-Fi)", "url": f"http://{streaming.ip_locale()}:{porta}"})
        except Exception:
            pass
        try:
            from core import fuori_casa
            fc = fuori_casa.stato()
            if fc.get("ip"):
                out.append({"dove": "Fuori casa (Tailscale)", "url": f"http://{fc['ip']}:{porta}"})
        except Exception:
            pass
        try:
            ui = getattr(self.app, "ui", None)
            stato = ui.tailscale_stato() if ui else {}
            if impostazioni.carica().get("web_tailscale_https") and stato.get("nome_https"):
                out.insert(0, {"dove": "Indirizzo sicuro (HTTPS)", "url": stato["nome_https"]})
        except Exception:
            pass
        return out

    def p_telefono_web(self, q):
        imp = impostazioni.carica()
        attivo = bool(imp.get("web_telefono")) and bool(getattr(self.app, "ui", None) and self.app.ui.httpd_tel)
        if q.get("_remoto"):
            # al telefono (già entrato col PIN) basta sapere se c'è l'indirizzo sicuro, per proporgli di passarci
            https = ""
            try:
                ui = getattr(self.app, "ui", None)
                stato = ui.tailscale_stato() if ui else {}
                if attivo and imp.get("web_tailscale_https") and stato.get("nome_https"):
                    https = stato["nome_https"]
            except Exception:
                https = ""
            return {"attivo": attivo, "https": https, "mac": self._mac_pc()}
        ui = getattr(self.app, "ui", None)
        ts = ui.tailscale_stato() if ui else {"attivo": False, "errore": "La nuova grafica non è attiva."}
        return {"attivo": attivo, "pin": imp.get("web_pin") or "", "indirizzi": self._indirizzi_telefono() if attivo else [],
                "tailscale_https": bool(imp.get("web_tailscale_https")), "tailscale": ts, "tv": ui.tv.elenco() if ui else [],
                "dispositivi": [{"id": k[:10], "tv": v.get("modo") == "tv", "nome": _descrivi_dispositivo(v.get("nome", ""), v.get("modo", "")),
                                 "creato": v.get("creato", "")}
                                for k, v in (imp.get("web_sessioni") or {}).items()]}

    def a_telefono_tv(self, c):
        """Consente o rifiuta una TV che ha chiesto di collegarsi. Solo dal PC, davanti al codice."""
        ui = getattr(self.app, "ui", None)
        if c.get("_remoto") or not ui:
            return {"ok": False, "errore": "Questa si fa dal PC."}
        consenti = c.get("consenti") is True
        if not ui.tv.decidi(c.get("codice"), consenti, lambda nome: ui._nuova_sessione(nome, "tv", giorni=365)):
            return {"ok": False, "errore": "Il codice è scaduto: chiedine uno nuovo dalla TV."}
        return {"ok": True, "testo": "TV collegata." if consenti else "Richiesta rifiutata."}

    def a_telefono_https(self, c):
        ui = getattr(self.app, "ui", None)
        if not ui or not getattr(ui, "httpd_tel", None):
            return {"ok": False, "errore": "Accendi prima MyCinema sul telefono."}
        esito = ui.tailscale_imposta(bool(c.get("valore")))
        if not esito.get("ok"):
            return esito
        impostazioni.imposta("web_tailscale_https", bool(c.get("valore")))
        return {"ok": True, "testo": "Indirizzo HTTPS aggiornato.", "tailscale": esito}

    def a_telefono_web(self, c):
        """Accende o spegne MyCinema sul telefono. La prima volta apre la porta nel firewall di Windows."""
        import random
        ui = getattr(self.app, "ui", None)
        if not ui:
            return {"ok": False, "errore": "La nuova grafica non è attiva"}
        if not c.get("valore"):
            impostazioni.imposta("web_telefono", False)
            ui.ferma_telefono()
            return {"ok": True, "testo": "MyCinema sul telefono spento."}
        if not impostazioni.carica().get("web_pin"):
            impostazioni.imposta("web_pin", f"{random.SystemRandom().randint(0, 999999):06d}")

        def fn(log):
            from core import streaming
            if not impostazioni.carica().get("web_firewall"):
                log("Apro la porta per il telefono: conferma la richiesta di Windows")
                script = (f'$n = "MyCinema sul telefono"\n'
                          f'Remove-NetFirewallRule -DisplayName $n -ErrorAction SilentlyContinue\n'
                          f'New-NetFirewallRule -DisplayName $n -Direction Inbound -Action Allow -Protocol TCP '
                          f'-LocalPort {ui.PORTA_TELEFONO} -RemoteAddress LocalSubnet,100.64.0.0/10 -Profile Any | Out-Null\n'
                          f'Set-Content -Path $ESITO -Value "firewall=ok"\n')
                esito = streaming.esegui_come_amministratore(script, timeout=120)
                if "firewall=ok" not in (esito or ""):
                    raise RuntimeError("Windows non ha aperto la porta")
                impostazioni.imposta("web_firewall", True)
            if not ui.avvia_telefono():
                raise RuntimeError("la porta 47672 è occupata da un altro programma")
            impostazioni.imposta("web_telefono", True)
            return "MyCinema sul telefono è acceso."
        return self._job("telefono_web", "Accendo MyCinema sul telefono", fn)

    def a_telefono_pin(self, c):
        import random
        impostazioni.imposta("web_pin", f"{random.SystemRandom().randint(0, 999999):06d}")
        return {"ok": True, "testo": "Nuovo PIN creato (i telefoni già collegati restano collegati)."}

    def a_telefono_togli(self, c):
        prefisso = str(c.get("id") or "-")
        impostazioni.aggiorna_sessioni_web(
            lambda sessioni: {k: v for k, v in sessioni.items() if not k.startswith(prefisso)}
        )
        return {"ok": True, "testo": "Dispositivo scollegato."}

    def _mac_pc(self):
        """MAC della scheda via cavo del PC, per far svegliare il PC dall'app Android (Wake on LAN).
        Letto in sottofondo (PowerShell è lento) e tenuto per un'ora; finché non c'è restituisce ""."""
        ora = time.time()
        cache = getattr(self, "_mac_cache", None)
        if cache and ora - cache[1] < 3600:
            return cache[0]
        if not getattr(self, "_mac_in_lettura", False):
            self._mac_in_lettura = True

            def leggi():
                mac = ""
                try:
                    from core import streaming
                    sc = streaming.scheda_di_rete() or {}
                    m = re.sub(r"[^0-9A-Fa-f]", "", str(sc.get("mac") or ""))
                    mac = ":".join(m[i:i + 2] for i in range(0, 12, 2)).upper() if len(m) == 12 else ""
                except Exception:
                    logging.debug("MAC per il risveglio", exc_info=True)
                self._mac_cache = (mac, time.time())
                self._mac_in_lettura = False
            threading.Thread(target=leggi, daemon=True, name="mac-risveglio").start()
        return cache[0] if cache else ""

    def a_telefono_link(self, c):
        from core import notifiche_tel
        ind = self._indirizzi_telefono()
        if not ind:
            return {"ok": False, "errore": "Accendi prima MyCinema sul telefono."}
        if not notifiche_tel.attive():
            return {"ok": False, "errore": "Servono le notifiche sul telefono (ntfy) accese."}
        # niente PIN nella notifica: i canali ntfy li può leggere chiunque ne conosca il nome
        ok = notifiche_tel.invia("Apri MyCinema sul telefono", "Tocca qui per aprirlo. Il PIN lo trovi sul PC "
                                 "in Impostazioni › Telefono.\n" +
                                 "\n".join(f"{x['dove']}: {x['url']}" for x in ind), click=ind[0]["url"], attendi=True)
        return {"ok": bool(ok), "testo": "Link mandato: tocca la notifica sul telefono." if ok else "Invio non riuscito."}

    # ------------------------------------------------------------------ impostazioni
    def a_libreria_riprova(self, c):
        """Riprova a leggere la libreria dopo un errore."""
        a = self.dati.arc()
        a.errore = ""
        a.ultimo_tentativo = 0
        self.app.after(0, a.carica)
        return {"ok": True}

    def p_inizio(self, q):
        """I passi della configurazione iniziale. Dal telefono si legge soltanto."""
        from core import autonomia, raccolta, streaming, tmdb
        if q.get("_remoto"):
            return {"remoto": True}
        cartella = cartella_media()
        a = self.dati.arc()
        return {"cartella": cartella, "cartella_ok": bool(cartella) and os.path.isdir(cartella),
                "libreria": {"pronta": a.analisi is not None, "errore": a.errore or "",
                             "serie": len(a.analisi or []), "film": len(self.dati.film_uniti())},
                "tmdb": tmdb.attivo(), "jellyfin": bool(streaming.token_disponibile()), "senza_jellyfin": autonomia.attiva(),
                "raccolta": len(raccolta.cartelle()), "impianto": impostazioni.carica().get("impianto") or "",
                "telefono": bool(impostazioni.carica().get("web_telefono"))}

    def a_cartella_media(self, c):
        p = scegli_cartella(self.app, "Cartella dei film e delle serie")
        if not p:
            return {"ok": False}
        impostazioni.imposta("cartella_media", p)
        self.app.after(0, lambda: self.dati.arc().carica(forza=True))
        return {"ok": True, "percorso": p}

    def a_tmdb(self, c):
        from core import tmdb
        k = str(c.get("chiave") or "").strip()
        if k and not tmdb.prova_chiave(k):
            return {"ok": False, "errore": "La chiave non funziona: controlla di averla copiata tutta."}
        impostazioni.imposta("tmdb_chiave", k)
        impostazioni.imposta("nomi_italiani", bool(c.get("italiano", True)))
        a = self.dati.arc()

        def ricarica():
            a.analisi = None
            a.carica(forza=True)
        self.app.after(0, ricarica)
        self.lavori._v.pop("consigli", None)
        return {"ok": True, "testo": "Chiave salvata: ora tutto in italiano." if k else "Chiave tolta."}

    def a_avvio(self, c):
        from core import sfondo
        try:
            sfondo.imposta_avvio(bool(c.get("valore")))
        except Exception as exc:
            return {"ok": False, "errore": f"Non riesco a cambiarlo: {exc}"}
        return {"ok": True}

    def a_prova_ntfy(self, c):
        from core import notifiche_tel
        try:
            ok = notifiche_tel.invia("MyCinema", "Prova: le notifiche arrivano anche qui 🎬", sempre=True, attendi=True)
        except Exception as exc:
            return {"ok": False, "errore": f"Invio non riuscito: {exc}"}
        return {"ok": bool(ok), "testo": "Notifica di prova inviata: controlla il telefono." if ok else
                "Invio non riuscito."}

    @staticmethod
    def _agg_breve(info):
        return {"versione": info["versione"], "dimensione": gb(info["dimensione"]) if info.get("dimensione") else "",
                "novita": (info.get("novita") or "Miglioramenti e correzioni.")}

    def p_aggiornamento(self, q):
        from core.versione import VERSIONE
        return {"attuale": VERSIONE, "aggiornamento": self._agg_breve(self.agg_info) if self.agg_info else None,
                "in_corso": self.lavori.in_corso("aggiornamento")}

    def a_aggiornamenti(self, c):
        """Controllo a mano: c'è una versione nuova? Se no, le novità di quella che hai."""
        from core import aggiornamenti
        from core.versione import VERSIONE
        if not aggiornamenti.repo():
            return {"ok": False, "errore": "Manca il repository degli aggiornamenti."}
        try:
            info = aggiornamenti.controlla()
        except aggiornamenti.ControlloNonDisponibile as exc:
            return {"ok": False, "errore": str(exc)}
        except Exception:
            logging.exception("controllo aggiornamenti")
            from core import lingua
            return {"ok": False, "errore": lingua.t("updates.check_failed")}
        if info:
            self.agg_info = info
            return {"ok": True, "aggiornamento": self._agg_breve(info), "attuale": VERSIONE}
        try:
            novita = aggiornamenti.novita_versione()
        except Exception:
            novita = ""
        return {"ok": True, "aggiornamento": None, "attuale": VERSIONE, "novita": novita}

    def a_installa_aggiornamento(self, c):
        from core import aggiornamenti
        info = self.agg_info
        if not info:
            return {"ok": False, "errore": "Nessun aggiornamento da installare"}

        def fn(log):
            cmd = aggiornamenti.installa(info, lambda f: log(f"Scarico la versione {info['versione']}… {f:.0%}", f),
                                         log=log)
            log("Installo e riavvio MyCinema…")
            # Dopo prima_di_aggiornare() il programma è «in chiusura» e app.after ignora i nuovi comandi:
            # _avvia_aggiornamento usa il vero after di Tk (altrimenti MyCinema si chiudeva senza installare).
            avvia = getattr(self.app, "_avvia_aggiornamento", None)
            if avvia is not None:
                self.app.after(0, lambda: avvia(cmd))
            else:
                self.app.after(0, lambda: aggiornamenti.programma_avvio(
                    self.app, cmd, self.app.prima_di_aggiornare, lambda ms, f: self.app.after(ms, f)))
            return "Installo e riavvio MyCinema…"
        return self._job("aggiornamento", f"Aggiorno alla {info['versione']}", fn)

    # ------------------------------------------------------------------ profili
    def _riavvio_compatibile(self):
        from core import streaming
        ui = getattr(self.app, "ui", None)
        player = getattr(ui, "_player", None)
        return (not getattr(self.app, "guardando", False) and
                not (player and player.in_uso()) and not streaming.sta_guardando() and
                not any(l["attivo"] for l in self.lavori.elenco()))

    def a_riavvia_mycinema(self, c):
        from core import lingua
        errore = lingua.t("settings.restart_busy")
        with self.lavori._blocco:
            if getattr(self, "_riavvio_richiesto", False) or not self._riavvio_compatibile():
                return {"ok": False, "errore": errore}
            self._riavvio_richiesto = True
        def annullato():
            self._riavvio_richiesto = False
            self.app.notifica("MyCinema", errore)
        self._riavvia_dopo(lambda: None, "riavvio MyCinema",
                           consenti=self._riavvio_compatibile, annullato=annullato)
        return {"ok": True, "testo": lingua.t("settings.restart_requested")}

    def _riavvia_dopo(self, prepara, descrizione, consenti=None, annullato=None):
        """Ferma i lavori, esegue prepara() e riapre MyCinema (dall'avviatore se c'è). Se prepara() fallisce,
        riapre comunque: nessun dato è stato cambiato a metà (le funzioni dei profili sono reversibili)."""
        from core import aggiornamenti, sfondo

        def esegui():
            if consenti is not None and not consenti():
                if annullato:
                    annullato()
                return
            if self.app.prima_di_aggiornare() is False:
                logging.error("%s annullato: i lavori non si sono fermati in sicurezza.", descrizione)
                if annullato:
                    annullato()
                return
            try:
                prepara()
                esito = {"ok": True, "testo": f"{descrizione[:1].upper()}{descrizione[1:]}: fatto."}
            except Exception as exc:
                logging.exception("%s non riuscito", descrizione)
                esito = {"ok": False, "testo": f"{descrizione[:1].upper()}{descrizione[1:]} non riuscito: {exc}"}
            try:   # lo mostro al prossimo avvio, nella Home
                impostazioni.imposta("esito_riavvio", esito)
            except Exception:
                logging.exception("esito da mostrare al riavvio")
            launcher = sfondo.percorso_launcher() if getattr(sys, "frozen", False) else None
            if launcher:
                cmd = [launcher]
            elif getattr(sys, "frozen", False):
                cmd = [sys.executable]
            else:
                cmd = [sys.executable, os.path.abspath(sys.argv[0])]
            aggiornamenti.avvia_e_chiudi(cmd)
        self.app.after(500, esegui)

    def a_esito_riavvio_letto(self, c):
        impostazioni.imposta("esito_riavvio", None)
        return {"ok": True}

    def a_profilo_crea(self, c):
        from core import streaming
        nome, utente, password = (str(c.get(k) or "") for k in ("nome", "utente", "password"))
        if not utente.strip() and not password:   # un profilo di MyCinema: basta il nome
            from core import profili
            try:
                voce = profili.crea_locale(nome)
            except ValueError as exc:
                return {"ok": False, "errore": str(exc)}
            return {"ok": True, "testo": f"Profilo «{voce['nome']}» pronto"}
        if not nome.strip() or not utente.strip() or not password:
            return {"ok": False, "errore": "Compila nome, utente e password."}

        def fn(log):
            log("Verifico l'account con Jellyfin…")
            voce = streaming.crea_profilo_autenticato(nome, utente, password)
            return f"Profilo «{voce['nome']}» pronto: attivalo dalle Impostazioni"
        return self._job("profilo_crea", "Aggiungo un profilo", fn)

    def a_profilo_attiva(self, c):
        from core import autonomia, profili, streaming
        scelto = str(c.get("id") or "")
        voce = next((v for v in profili.elenco() if v["id"] == scelto), None)
        if voce is None:
            return {"ok": False, "errore": "Profilo non trovato."}
        if scelto == profili.id_attivo():
            return {"ok": True}
        try:
            if voce.get("jellyfin_id") and not autonomia.attiva():
                streaming.verifica_profilo(scelto)
        except Exception as exc:
            return {"ok": False, "errore": f"Non posso attivare questo profilo: {exc}"}
        self._riavvia_dopo(lambda: profili.imposta_attivo(scelto), "cambio profilo")
        return {"ok": True}

    def a_profilo_migra(self, c):
        from core import backup, percorsi_profili, profili
        attivo = profili.attivo()
        if attivo["id"] != "principale" or attivo.get("dati_migrati", False):
            return {"ok": False, "errore": "Non c'è niente da spostare."}
        if not backup.destinazione():
            return {"ok": False, "errore": "Prima scegli dove salvare i backup (Impostazioni › Backup)."}
        self._riavvia_dopo(percorsi_profili.migra_principale, "spostamento degli archivi nel profilo")
        return {"ok": True}

    def a_backup_ripristina_profilo(self, c):
        from core import backup, profili
        nome, pid = str(c.get("nome") or ""), str(c.get("profilo") or "")
        if nome not in backup.elenco() or pid not in {v["id"] for v in profili.elenco()}:
            return {"ok": False, "errore": "Backup o profilo non trovato"}
        self._riavvia_dopo(lambda: backup.ripristina_profilo(nome, pid), "ripristino di un profilo")
        return {"ok": True}

    def a_torna_indietro(self, c):
        """Torna alla versione precedente (e, se chiesto, ai dati di prima della beta), poi riapre MyCinema.
        Come per gli aggiornamenti: prima si fermano tutti i lavori, poi si tocca qualcosa, poi si esce senza
        salvare altro (os._exit), così i dati ripristinati non vengono sovrascritti."""
        from core import aggiornamenti, rollback
        con_dati = bool(c.get("con_dati"))
        st = rollback.stato()
        if not st["disponibile"]:
            return {"ok": False, "errore": st["motivo"]}
        if con_dati and not st.get("backup"):
            return {"ok": False, "errore": "Non trovo il backup fatto prima di installare questa versione."}

        def esegui():
            if self.app.prima_di_aggiornare() is False:
                logging.error("Ritorno annullato: i lavori non si sono fermati in sicurezza.")
                return
            try:
                cmd = rollback.torna_indietro(con_dati, logging.info)
            except Exception:
                # niente è stato cambiato in modo irreversibile (il ripristino dei dati è reversibile):
                # riapro la versione attuale tramite l'avviatore
                logging.exception("Ritorno alla versione precedente non riuscito")
                cmd = [os.path.join(st["radice"], "MyCinemaLauncher.exe")]
            aggiornamenti.avvia_e_chiudi(cmd)

        def fn(log):
            log("Fermo i lavori in corso e torno alla versione precedente…")
            self.app.after(500, esegui)
            return f"Torno alla versione {st['precedente']}: MyCinema si riapre da solo"
        return self._job("ritorno", f"Torno alla versione {st['precedente']}", fn)

    def a_verifica_storico(self, c):
        from core import visti, lingua
        if c.get("_remoto") or c.get("conferma") is not True:
            return {"ok": False, "errore": lingua.t("settings.history_review_error")}
        revisione, contesto = c.get("revisione"), c.get("contesto")
        if type(revisione) is not int or not isinstance(contesto, list) or len(contesto) != 2:
            return {"ok": False, "errore": lingua.t("settings.history_review_error")}
        try:
            if "scelta" in c:
                voci = visti.decidi_conflitto(c["scelta"], revisione=revisione, contesto=tuple(contesto))
                if c["scelta"] == "storico":
                    visti.rifletti(voci, True, poi=self._rileggi_visti)
            else:
                visti.risolvi_conflitto_inventario(conferma=True, revisione=revisione, contesto=tuple(contesto))
        except (OSError, ValueError, RuntimeError, TypeError):
            return {"ok": False, "errore": lingua.t("settings.history_review_error")}
        return {"ok": True}

    def _rileggi_visti(self):
        archivio = getattr(self.app, "archivio_media", None)
        if archivio is not None:
            archivio.aggiorna_visti()

    @staticmethod
    def _quarantena_web(voce):
        """Voce mostrata: identità come testo, perché JavaScript arrotonda gli interi oltre 2^53."""
        verificata = voce.get("verificata") is True
        return {"cartella": voce["cartella"], "verificata": verificata,
                "origine": voce["origine"] if verificata else "",
                "peso": gb(voce["dimensione"]) if verificata else "",
                "identita": [str(x) for x in voce["identita"]] if verificata else []}

    def a_quarantena_elenco(self, c):
        """Solo dal PC: contiene percorsi locali e precede operazioni distruttive."""
        from core import pulizia_visti
        if c.get("_remoto"):
            return {"ok": False, "errore": "Questa si fa dal PC."}
        radice = cartella_media()
        voci = pulizia_visti.inventario_quarantena_windows(radice) if radice else []
        return {"ok": True, "voci": [self._quarantena_web(v) for v in voci],
                "totale": gb(sum(v.get("dimensione", 0) for v in voci if v.get("verificata") is True))}

    def a_quarantena_voce(self, c):
        """Ripristina o elimina una sola voce, esattamente quella mostrata e confermata."""
        from core import lingua, pulizia_visti
        if c.get("_remoto"):
            return {"ok": False, "errore": "Questa si fa dal PC."}
        rifiuto = {"ok": False, "errore": lingua.t("settings.quarantine_error")}
        operazione, radice = c.get("operazione"), cartella_media()
        if c.get("conferma") is not True or operazione not in ("ripristina", "elimina") or not radice:
            return rifiuto
        try:
            # La cartella ricevuta serve solo a scegliere una voce dell'inventario appena riletto.
            voce = next((v for v in pulizia_visti.inventario_quarantena_windows(radice)
                         if v.get("verificata") is True and v["cartella"] == c.get("cartella")), None)
            if voce is None:
                return rifiuto
            mostrata = self._quarantena_web(voce)
            if mostrata["origine"] != c.get("origine") or mostrata["identita"] != c.get("identita"):
                return rifiuto
            attesa = (voce["origine"], voce["identita"])
            if operazione == "elimina":
                liberati = pulizia_visti.svuota_voce_quarantena_windows(voce["cartella"], conferma=True, attesa=attesa)
                return {"ok": True, "liberati": gb(liberati)}
            pulizia_visti.ripristina_e_tieni(voce)
            return {"ok": True}
        except (OSError, ValueError, TypeError, KeyError):
            logging.exception("Quarantena: operazione rifiutata")
            return rifiuto

    def a_backup_ora(self, c):
        from core import attivita, backup, coordinatore

        def fn(log):
            stop = getattr(self.app, "_chiusura", None)
            with coordinatore.lavoro("Backup di MyCinema e Jellyfin", self.app, stop, manuale=True) as i:
                def progresso(f, testo):
                    if coordinatore.limite_backup(self.app):
                        testo += " · piano, per non disturbare la visione"
                    attivita.dettaglio(i, testo, f)
                    log(f"Copio: {testo}", f)
                cart = backup.fai(log, stop=stop, avanzamento=progresso,
                                  limite=lambda: coordinatore.limite_backup(self.app))
            return f"Backup fatto: {cart}"
        return self._job("backup", "Faccio il backup", fn)

    def a_backup_cartella(self, c):
        p = scegli_cartella(self.app, "Dove salvo il backup? (meglio un disco diverso da C:)")
        if p:
            impostazioni.imposta("backup_cartella", p)
        return {"ok": bool(p)}

    def a_backup_ripristina(self, c):
        from core import backup
        nome = str(c.get("nome") or "")
        if nome not in backup.elenco():
            return {"ok": False, "errore": "Backup non trovato"}
        try:
            backup.ripristina_mycinema(nome)
        except Exception as exc:
            return {"ok": False, "errore": f"Ripristino non riuscito: {exc}"}
        self.app.after(1500, self.app.esci)
        return {"ok": True}
