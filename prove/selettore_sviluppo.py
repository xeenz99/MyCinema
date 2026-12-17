"""Prototipo del selettore di sviluppo; non ancora collegato ai workflow.

Le verifiche unitarie Windows restano sempre attive. I gruppi indicano gli
step aggiuntivi del workflow prove.yml, non singoli test da escludere.
I componenti condivisi o sconosciuti richiedono il collaudo completo.
"""
from pathlib import PurePosixPath

GRUPPI = frozenset({
    "tecnico", "sync", "adb", "lifecycle", "backup", "restore",
    "settings", "cleanup", "collection", "sqlite", "screen", "web", "giro",
})
DATI = frozenset({"backup", "restore", "settings", "sqlite"})
STORICO = DATI | {"sync", "lifecycle", "cleanup"}
PLAYER = STORICO | {"web", "giro"}
WEB = PLAYER | {"tecnico", "screen"}
PROFILI = GRUPPI  # sessioni, credenziali e dati sono dipendenze condivise
ANDROID = GRUPPI  # mantiene tutti i controlli funzionali e grafici
MATRICE = {}


def _registra(gruppi, *percorsi):
    for percorso in percorsi:
        if percorso in MATRICE:
            raise ValueError(f"Classificazione duplicata: {percorso}")
        MATRICE[percorso] = frozenset(gruppi)


_registra(STORICO,
    "core/visti.py", "prove/prove_storico_jellyfin.py",
    "prove/prove_reset_visti.py", "prove/prove_riconciliazione_serie.py")
_registra(PLAYER,
    "core/player.py", "prove/prove_player.py", "prove/prove_player_sessione_web.py",
    "prove/prove_passaggio_episodio.py", "prove/prove_ripresa_episodio.py",
    "prove/prove_titoli_coda.py")
_registra(PROFILI,
    "core/credenziali.py", "core/profili.py", "core/percorsi_profili.py",
    "core/impostazioni.py", "core/streaming.py", "core/ui_web.py",
    "core/ui_web_pagine.py", "prove/prove_autenticazione_profili.py",
    "prove/prove_credenziali.py", "prove/prove_profili.py",
    "prove/prove_percorsi_profili.py", "prove/prove_profili_web.py",
    "prove/prove_ui_profili.py", "prove/prove_impostazioni_profili.py",
    "prove/prove_sicurezza_ui_web.py", "prove/prove_sicurezza_telefono_link.py",
    "prove/prove_impostazioni.py", "prove/prove_ciclo_vita.py",
    "core/ciclo_vita.py", "MyCinema.py")
_registra(DATI | {"lifecycle"},
    "prove/prove_backup.py", "prove/prove_ripristino.py",
    "prove/prove_archivio_db.py")
_registra(GRUPPI,
    "core/backup.py", "core/archivio_db.py", "core/migrazione.py",
    "core/catalogo.py", "core/media.py", "core/identificazioni.py",
    "core/rinomina_identificazione.py", "core/tailscale.py",
    "core/lingua.py", "prove/prove_tailscale.py",
    "prove/prove_generi.py", "prove/prove_windows.py",
    "prove/prove_sincronia.py", "prove/prove_rollback.py",
    "prove/prove_tecnico_beta3.py", "prove/prove_sintassi.py",
    "prove/prove_accessibilita_web.py", "prove/foto_web.py", "prove/schermo.py",
    "prove/controlla_traduzioni.py", "prove/prove_cataloghi_it_en.py",
    "prove/prove_lingua_client_web.py", "prove/prove_vendor.py")
_registra(ANDROID,
    "core/android.py", "core/sincronizza.py", "prove/prove_android.py",
    "prove/prove_ripresa_android.py")
_registra(STORICO,
    "prove/prove_pulizia_visti.py", "prove/prove_residui_serie.py",
    "prove/prove_pulizia_rimandata.py")
_registra(DATI | {"collection", "lifecycle"},
    "prove/prove_raccolta.py")
_registra(GRUPPI, "core/raccolta.py", "core/pulizia_visti.py")


def _percorso_valido(percorso):
    return (isinstance(percorso, str) and bool(percorso)
            and "\\" not in percorso and not percorso.startswith("/")
            and all(p not in ("", ".", "..") for p in percorso.split("/"))
            and str(PurePosixPath(percorso)) == percorso)


def _documentazione(percorso):
    return (percorso in {"AGENTS.md", "ROADMAP.md", "README.md", "NOVITA.md"}
            or percorso.startswith("docs/") and percorso.endswith(".md"))


def _candidata(percorso):
    return (percorso in {"core/versione.py", "launcher.py"}
            or percorso.startswith((".github/workflows/", "android/", "installer/")))


def seleziona(percorsi, *, manuale=False, base_valida=True):
    """Restituisce flag compatibili con prove.yml, senza eseguire le prove.

    Percorsi relativi alla radice Git; il chiamante dovrà includere anche i
    vecchi nomi per cancellazioni/rinomine (git diff --no-renames).
    Il gate integrale non dipende da questa funzione finché non è integrata.
    """
    percorsi = tuple(percorsi)
    completa = bool(manuale or not base_valida or not percorsi)
    full = completa
    gruppi = set()
    for percorso in percorsi:
        if not _percorso_valido(percorso):
            full = completa = True
            continue
        if _documentazione(percorso):
            continue
        if _candidata(percorso):
            full = completa = True
            continue
        if percorso in MATRICE:
            gruppi.update(MATRICE[percorso])
        else:
            # Nuovi file, dipendenze, UI e infrastruttura non classificate:
            # nessuna deduzione dal nome del file o dalla sola estensione.
            full = True
    full = full or gruppi == GRUPPI
    if full:
        gruppi = set(GRUPPI)
    return {
        "completa": completa, "full": full, "generic_core": False,
        **{nome: nome in gruppi for nome in sorted(GRUPPI)},
    }
