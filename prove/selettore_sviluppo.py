"""Piano CI per diff verificati, con fallback integrale e gate candidata invariato."""
import ast
import json
import os
import re
import subprocess
import time
from pathlib import Path, PurePosixPath

GRUPPI = frozenset({
    "tecnico", "sync", "adb", "lifecycle", "backup", "restore",
    "settings", "cleanup", "collection", "sqlite", "screen", "web", "giro",
    "web_security", "web_tailscale", "web_generi",
})
DATI = frozenset({"backup", "restore", "settings", "sqlite"})
STORICO = DATI | {"sync", "lifecycle", "cleanup"}
SICUREZZA_WEB = frozenset({"web_security", "web_tailscale"})
GRAFICA = frozenset({"screen", "web", "giro"})
PLAYER = STORICO | SICUREZZA_WEB
PROFILI = PLAYER | {"tecnico"}
ANDROID = STORICO | SICUREZZA_WEB | {"adb", "collection"}
LIBRERIA = STORICO | {"collection", "web_generi"}
WEB_SERVER = PLAYER | {"web_generi", "tecnico"}
WEB_CLIENT = WEB_SERVER | GRAFICA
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
    "prove/prove_player.py", "prove/prove_player_sessione_web.py",
    "prove/prove_passaggio_episodio.py", "prove/prove_ripresa_episodio.py",
    "prove/prove_titoli_coda.py")
_registra(PLAYER, "core/player.py", "core/streaming.py")
_registra(PROFILI,
    "core/credenziali.py", "core/profili.py", "core/percorsi_profili.py",
    "core/impostazioni.py", "prove/prove_autenticazione_profili.py",
    "prove/prove_credenziali.py", "prove/prove_profili.py",
    "prove/prove_percorsi_profili.py", "prove/prove_profili_web.py",
    "prove/prove_impostazioni_profili.py",
    "prove/prove_sicurezza_telefono_link.py",
    "prove/prove_impostazioni.py", "prove/prove_ciclo_vita.py",
    "core/ciclo_vita.py")
_registra(WEB_SERVER, "core/ui_web.py", "core/ui_web_pagine.py")
_registra(WEB_CLIENT, "ui_web/app.js",
    "ui_web/pagine.js", "ui_web/index.html", "ui_web/accedi.html")
_registra(GRAFICA | {"web_generi"}, "ui_web/app.css", "ui_web/tema_jellyfin.css",
    "prove/prove_accessibilita_web.py", "prove/foto_web.py",
    "prove/unisci_foto_web.py", "prove/prove_unisci_foto_web.py")
_registra(GRAFICA, "prove/schermo.py", "core/giro_di_prova.py",
    "core/cornice_web.py", "prove/prove_cornice_web.py", "prove/prove_schermo_intero_pc.py")
_registra(LIBRERIA | GRAFICA, "core/compiti.py")
_registra(PROFILI | GRAFICA, "MyCinema.py")
_registra(ANDROID | GRAFICA, "core/cavo.py", "core/esterni.py", "core/registri.py")
_registra(DATI | {"lifecycle"},
    "prove/prove_backup.py", "prove/prove_ripristino.py",
    "prove/prove_archivio_db.py", "core/backup.py", "core/archivio_db.py",
    "core/migrazione.py", "prove/prove_migrazione.py")
_registra(LIBRERIA, "core/archivio.py", "core/catalogo.py", "core/media.py", "core/identificazioni.py",
    "core/rinomina_identificazione.py", "core/tmdb.py", "prove/prove_catalogo.py",
    "prove/prove_identificazione_tmdb.py", "prove/prove_arrivo_jellyfin.py",
    "prove/prove_uscite_extra.py", "prove/prove_stati_locandine.py",
    "prove/prove_archivio.py", "prove/prove_cronologia_copertine.py",
    "prove/prove_persona.py", "prove/prove_consigli.py", "prove/prove_cerca_globale.py")
_registra(SICUREZZA_WEB, "core/tailscale.py", "core/fuori_casa.py", "ui_web/sw.js",
    "ui_web/manifest.json", "prove/prove_tailscale.py")
_registra({"web_security"}, "prove/prove_sicurezza_ui_web.py")
_registra({"web_generi"}, "core/generi.py", "prove/prove_generi.py", "prove/prove_generi_italiano.py")
_registra(GRAFICA | {"web_generi"}, "core/lingua.py",
    "prove/controlla_traduzioni.py", "prove/prove_cataloghi_it_en.py",
    "prove/prove_lingua_client_web.py", "ui_web/traduzioni/it.json", "ui_web/traduzioni/en.json")
_registra(GRAFICA | SICUREZZA_WEB, "prove/prove_vendor.py")
_registra(GRUPPI, "prove/prove_windows.py")
_registra({"tecnico"}, "prove/prove_rollback.py", "prove/prove_tecnico_beta3.py",
    "core/rollback.py", "core/aggiornamenti.py", "core/recupero_aggiornamento.py",
    "prove/prove_versioni.py", "prove/prove_limite_aggiornamenti.py", "prove/prove_avviso_beta.py")
_registra({"tecnico", "lifecycle"}, "core/segnale_launcher.py", "core/sfondo.py",
    "prove/prove_avvio_windows.py", "prove/prove_launcher.py", "prove/prove_aggiorna_ora.py",
    "prove/prove_istanza_unica.py")
_registra({"sync"}, "prove/prove_sincronia.py")
_registra(ANDROID,
    "core/android.py", "core/sincronizza.py", "prove/prove_android.py")
_registra(ANDROID | GRAFICA, "prove/prove_app_android.py")
_registra(ANDROID, "prove/prove_app_iphone.py", "prove/prova_iphone.py", "core/scarico_iphone.py", "prove/prove_scarico_iphone.py")
_registra(ANDROID | GRAFICA | SICUREZZA_WEB, "core/tv.py", "prove/prove_app_tv.py", "prove/prova_app_tv.py", "strumenti/pacchetto_tv.py")
_registra(ANDROID, "prove/prove_cavo.py", "prove/prove_fonti.py", "prove/prove_esterni.py", "prove/prove_protezioni.py")
_registra(LIBRERIA | GRAFICA, "prove/prove_sottotitoli_scaricati.py", "prove/prove_controllo_file.py", "prove/prove_notte_e_guardiano.py",
    "prove/prove_jellyfin_simulato.py", "prove/prove_azioni_pagine.py", "prove/prove_raccolta_dal_vivo.py")
_registra(STORICO, "prove/prove_pulizia_regole.py")
_registra(STORICO, "prove/prove_blocchi.py")
_registra(STORICO, "core/conversione.py", "prove/prove_conversione.py", "prove/prova_player_pc.py", "strumenti/scarica_ffmpeg.py")
_registra(STORICO | ANDROID | GRAFICA, "core/riprese.py", "core/diretto.py", "prove/prove_riprese.py")
_registra(STORICO,
    "prove/prove_pulizia_visti.py", "prove/prove_residui_serie.py",
    "prove/prove_pulizia_rimandata.py", "core/pulizia_visti.py", "core/da_vedere.py",
    "core/visti_telefono.py", "prove/prove_visti_telefono.py", "core/statistiche.py",
    "prove/prove_statistiche.py", "prove/prove_riposo_minuti.py")
_registra(STORICO | {"collection"}, "core/riepilogo.py", "core/notifiche_tel.py", "core/sonno.py",
    "core/notifiche_recenti.py", "prove/prove_notifiche_recenti.py",
    "core/attivita.py", "core/osserva.py", "core/pc_leggero.py", "core/coordinatore.py",
    "prove/prove_basso_regime.py", "prove/prove_backup_in_visione.py", "core/sincronia_sub.py", "core/sottotitoli.py",
    "prove/prove_sottotitoli.py")
_registra(SICUREZZA_WEB, "prove/prove_nome_dispositivo.py", "prove/prove_amministratore.py",
    "core/tema_jellyfin.py", "prove/prove_tema_jellyfin.py", "core/trame_tv.py", "prove/prove_trame_tv.py")
_registra(DATI | {"collection", "lifecycle"},
    "prove/prove_raccolta.py", "core/raccolta.py", "core/qualita.py", "prove/prove_qualita.py",
    "core/analisi_video.py")
_registra(LIBRERIA, "core/controllo_file.py")
_registra(STORICO | GRAFICA | {"collection"}, "prove/prove_callback_errori.py")
# Every open defect must stay visible in the runs that could fix it or hide it.
_registra(LIBRERIA, "prove/difetti_noti.py", "prove/prove_difetti_beta26.py", "prove/prove_difetti_beta27.py",
    "prove/prove_difetti_beta28.py")
_registra(GRAFICA | LIBRERIA, "prove/esplora_app.py", "prove/semi_esplorazione.json", "prove/prove_esplorazione_web.py")
_registra(set(), "prove/prove_sintassi.py", "prove/prove_selettore_sviluppo.py",
    "prove/prove_servizi_simulati.py", "prove/prove_selettore_visuale.py", "prove/prove_confronta_foto_web.py",
    "prove/prove_gate_pubblicazione.py", "prove/audit_deduplicazione.py", "prove/audit_mutazioni_selettore.py",
    "prove/audit_mutazioni.py", "prove/confronta_foto_web.py", "prove/selettore_visuale.py",
    "core/diagnostica.py", "prove/prove_diagnostica.py", "core/monitor_risorse.py",
    "prove/prove_monitor_risorse.py", "core/analisi_spazio.py", "prove/prove_analisi_spazio.py",
    "prove/prove_centro_controllo.py")

# Script eseguiti dai gruppi di integrazione: in sviluppo non ripetere gli stessi unittest.
SCRIPT_GRUPPI = {
    "tecnico": {"prove_rollback", "prove_tecnico_beta3"},
    "adb": {"prove_android"},
    "lifecycle": {"prove_ciclo_vita", "prove_profili_web", "prove_profili", "prove_percorsi_profili"},
    "backup": {"prove_backup"}, "restore": {"prove_ripristino"},
    "settings": {"prove_impostazioni"}, "cleanup": {"prove_pulizia_visti"},
    "collection": {"prove_raccolta"}, "sqlite": {"prove_archivio_db"},
    "sync": {"prove_sincronia"}, "web_security": {"prove_sicurezza_ui_web"},
    "web_tailscale": {"prove_tailscale"}, "web_generi": {"prove_generi"},
}


def _percorso_valido(percorso):
    return (isinstance(percorso, str) and bool(percorso)
            and "\\" not in percorso and not percorso.startswith("/")
            and not any(ord(c) < 32 or ord(c) == 127 for c in percorso)
            and all(p not in ("", ".", "..") for p in percorso.split("/"))
            and str(PurePosixPath(percorso)) == percorso)


def _documentazione(percorso):
    return (percorso in {"AGENTS.md", "ROADMAP.md", "README.md", "NOVITA.md",
                                 "MAPPA_PROGETTO.md", "ROADMAP-DETTAGLI-19-12-2026.md"}
            or percorso.startswith("docs/") and percorso.endswith(".md"))


def _candidata(percorso):
    return (percorso in {"core/versione.py", "launcher.py"}
            or percorso.startswith((".github/workflows/", "android/", "tv/", "installer/")))


def seleziona(percorsi, *, manuale=False, base_valida=True):
    """Restituisce flag compatibili con prove.yml, senza eseguire le prove.

    Percorsi relativi alla radice Git; il chiamante dovrà includere anche i
    vecchi nomi per cancellazioni/rinomine (git diff --no-renames).
    Il flag completa della candidata rimane separato dal full di sviluppo.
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
        "completa": completa, "full": full,
        **{nome: nome in gruppi for nome in sorted(GRUPPI)},
    }


def percorsi_git(base, head, *, cwd=None):
    """Nomi letterali UTF-8, inclusi entrambi i lati di una rinomina.

    Un confronto fallito o un nome non decodificabile non può produrre
    un piano parziale. Il chiamante usa il fallback completo.
    """
    if not all(re.fullmatch(r"[0-9a-fA-F]{40}", x or "")
               and x != "0" * 40 for x in (base, head)):
        raise ValueError("Commit non valido")
    subprocess.run(["git", "merge-base", "--is-ancestor", base, head],
                   cwd=cwd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    esito = subprocess.run(
        ["git", "diff", "--no-renames", "--name-only", "-z", base, head, "--"],
        cwd=cwd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        timeout=60,
    )
    if not esito.stdout:
        return []
    if not esito.stdout.endswith(b"\x00"):
        raise ValueError("Diff Git senza terminatore")
    return esito.stdout[:-1].decode("utf-8").split("\x00")


def piano_git(base, head, *, completa=False, cwd=None):
    if completa:
        return seleziona([], manuale=True), []
    try:
        percorsi = percorsi_git(base, head, cwd=cwd)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        print(f"Diff non utilizzabile ({type(exc).__name__}): suite completa")
        return seleziona([], base_valida=False), []
    return seleziona(percorsi), percorsi


def aggiungi_gruppi(piano, richiesti):
    gruppi = {g.strip() for g in richiesti.split(",") if g.strip()}
    if gruppi - GRUPPI:
        raise ValueError("Gruppi CI sconosciuti")
    if gruppi & {"web", "giro"}:
        gruppi.add("screen")
    elif "screen" in gruppi:
        gruppi.add("web")
    return {**piano, **dict.fromkeys(gruppi, True)}


def _modulo(percorso):
    return percorso.removesuffix(".py").replace("/", ".").removesuffix(".__init__")


def _dipendenze_python(testo, modulo):
    """Import diretti, anche locali alle funzioni, e riferimenti qualificati dei mock."""
    dipendenze = set()
    if modulo not in {"prove.selettore_sviluppo", "prove.prove_selettore_sviluppo"}:
        dipendenze.update(re.findall(r"\b(?:core|ui|prove)\.[a-zA-Z_]\w*", testo))
        dipendenze.update(m.replace("/", ".") for m in
                          re.findall(r"\b(?:core|ui|prove)/[a-zA-Z_]\w*(?=\.py\b)", testo))
    for nodo in ast.walk(ast.parse(testo)):
        if isinstance(nodo, ast.Import):
            dipendenze.update(n.name for n in nodo.names)
        elif isinstance(nodo, ast.ImportFrom):
            padre = nodo.module or ""
            if nodo.level:
                parti = modulo.split(".")[:-nodo.level]
                padre = ".".join(parti + ([padre] if padre else []))
            dipendenze.add(padre)
            dipendenze.update(f"{padre}.{n.name}" for n in nodo.names)
    return dipendenze


def prove_selezionate(percorsi, piano, radice):
    """Seleziona gli unittest per dipendenza transitiva e riferimenti agli asset.

    La suite completa mantiene la stessa scoperta automatica. In sviluppo gli
    script già eseguiti da uno step di integrazione sono contati una sola volta.
    """
    radice = Path(radice)
    sorgenti = [*radice.glob("core/*.py"),
                *radice.glob("prove/*.py"), *radice.glob("*.py")]
    testi = {_modulo(f.relative_to(radice).as_posix()): f.read_text(encoding="utf-8-sig")
             for f in sorgenti}
    unitari = {m for m, t in testi.items() if m.startswith("prove.prove_")
               and ("unittest.TestCase" in t or "unittest.main(" in t) and '__name__ == "__main__"' in t}
    if piano["full"]:
        return sorted(unitari), []
    cambiati = {p for p in percorsi if not _documentazione(p)}
    if not cambiati:
        return [], []
    coinvolti = {_modulo(p) for p in cambiati if p.endswith(".py")}
    dipendenze = {m: _dipendenze_python(t, m) for m, t in testi.items()}
    # L'insieme cresce anche attraverso import indiretti: un test di Dati può
    # dipendere dal player, dall'archivio o dalle credenziali senza importarli.
    while True:
        nuovi = {m for m, deps in dipendenze.items() if deps & coinvolti} - coinvolti
        if not nuovi:
            break
        coinvolti.update(nuovi)
    eseguibili = {m for m, t in testi.items() if m.startswith("prove.prove_")
                  and '__name__ == "__main__"' in t} | {"prove.controlla_traduzioni"}
    selezionati = eseguibili & coinvolti
    asset = {PurePosixPath(p).name for p in cambiati if not p.endswith(".py")}
    selezionati.update(m for m in eseguibili if m in testi and m != "prove.prove_selettore_sviluppo"
                        and any(a in testi[m] for a in asset))
    if any(p.startswith("ui_web/traduzioni/") for p in cambiati):
        selezionati.update({"prove.prove_cataloghi_it_en", "prove.prove_lingua_client_web"} & unitari)
    if cambiati & {"core/player.py", "core/streaming.py", "core/ui_web.py"}:
        selezionati.update({"prove.prove_player_sessione_web", "prove.prove_passaggio_episodio"} & unitari)
    if any(p.endswith(".py") for p in cambiati):
        selezionati.update({"prove.prove_sintassi"} & unitari)
    if piano["web_security"]:
        selezionati.add("prove.prove_diagnostica")
    gia_eseguiti = {f"prove.{m}" for gruppo, moduli in SCRIPT_GRUPPI.items()
                    if piano[gruppo] for m in moduli}
    selezionati -= gia_eseguiti | {"prove.prove_windows"}
    return sorted(selezionati & unitari), sorted(selezionati - unitari)


def motivi_selezione(percorsi, piano):
    """Diagnostica deterministica; non modifica il piano né i suoi output."""
    motivi = {g: [] for g in sorted(GRUPPI) if piano[g]}
    for percorso in percorsi:
        if not _percorso_valido(percorso) or _documentazione(percorso):
            continue
        for gruppo in sorted(MATRICE.get(percorso, ())):
            if gruppo in motivi:
                motivi[gruppo].append(percorso)
    for gruppo, cause in motivi.items():
        if piano["full"]:
            cause.append("full-plan")
        elif not cause:
            cause.append("additional-group-or-dependency")
        motivi[gruppo] = sorted(set(cause))
    return motivi


def confronto_componenti(percorsi, piano):
    """Shadow report only: classify paths by existing functional matrix.
    No proposed exclusion is authoritative; shared and unknown paths stay broad.
    """
    componenti = {}
    for percorso in percorsi:
        if not _percorso_valido(percorso):
            continue
        if _documentazione(percorso):
            continue
        gruppi = MATRICE.get(percorso)
        categoria = ("fallback" if gruppi is None or _candidata(percorso)
                     else "shared" if percorso in {
                         "ui_web/app.js", "ui_web/pagine.js", "ui_web/app.css",
                         "ui_web/index.html", "ui_web/accedi.html"
                     } else "registered")
        componenti[percorso] = {
            "category": categoria,
            "groups": sorted(GRUPPI if categoria == "fallback" else gruppi),
        }
    return {"paths": componenti,
            "active_groups": sorted(g for g in GRUPPI if piano[g]),
            "excluded_groups": [], "mode": "shadow-only"}


def confronto_web_shadow(percorso, prima, dopo):
    """Textual anchor evidence only; never infer exclusive page ownership."""
    if percorso not in {"ui_web/app.js", "ui_web/pagine.js", "ui_web/app.css"}:
        return {"category": "fallback", "anchors": [], "excluded_groups": []}
    if not isinstance(prima, str) or not isinstance(dopo, str):
        return {"category": "fallback", "anchors": [], "excluded_groups": []}
    if len(prima) + len(dopo) > 600000:
        return {"category": "fallback", "anchors": [], "excluded_groups": []}
    pattern = (r"^\s*([.#][\w-]+)" if percorso.endswith(".css")
               else r"^(?:async )?function\s+(\w+)\s*\(|^P\.(\w+)\s*=")
    ancore = set()
    for testo in (prima, dopo):
        # Changed-line evidence, not a parser: multiline syntax and shared
        # callers remain unresolved. Never assign a line to a preceding anchor.
        altro = dopo if testo is prima else prima
        presenti = set(altro.splitlines())
        for linea in testo.splitlines():
            if linea in presenti:
                continue
            match = re.match(pattern, linea)
            if match:
                ancore.update(g for g in match.groups() if g)
    # Positional evidence is deliberately separate from direct anchors.
    # A preceding declaration may be unrelated (comments, globals, templates).
    # Common prefix/suffix bounds avoid quadratic diff cost on large assets.
    a, b = prima.splitlines(), dopo.splitlines()
    prefisso = 0
    while prefisso < min(len(a), len(b)) and a[prefisso] == b[prefisso]:
        prefisso += 1
    coda = 0
    while coda < min(len(a), len(b)) - prefisso and a[-1-coda] == b[-1-coda]:
        coda += 1
    vicine = set()
    if prima != dopo:
        for righe in (a, b):
            fine = len(righe) - coda
            for indice in range(min(prefisso, len(righe)-1), -1, -1):
                match = re.match(pattern, righe[indice])
                if match:
                    vicine.update(g for g in match.groups() if g)
                    break
            for linea in righe[prefisso:fine]:
                match = re.match(pattern, linea)
                if match:
                    vicine.update(g for g in match.groups() if g)
    condivise = sorted((ancore | vicine) & {
        "api", "esc", "t", "caricaLinguaWeb", "pagina", "testa", "bp",
        "interr", "segmenti", "apriModale", ".bp", ".etic", ".logo",
    })
    return {"category": "broad" if prima != dopo else "unchanged",
            "anchors": sorted(ancore), "nearby_anchors": sorted(vicine),
            "shared_candidates": condivise, "excluded_groups": [],
            "unresolved": ["shared", "dynamic", "multiline", "ownership"]}


def confronto_web_git(base, head, percorsi):
    """Bounded immutable snapshot reads for optional web evidence."""
    risultati = {}
    deadline = time.monotonic() + 30
    for percorso in sorted(set(percorsi) & {"ui_web/app.js", "ui_web/pagine.js", "ui_web/app.css"}):
        try:
            if not all(re.fullmatch(r"[0-9a-fA-F]{40}", x or "") for x in (base, head)):
                raise ValueError("invalid revision")
            testi = []
            for rev in (base, head):
                residuo = deadline - time.monotonic()
                if residuo <= 0:
                    raise TimeoutError("web shadow budget exhausted")
                dati = subprocess.run(["git", "show", f"{rev}:{percorso}"],
                    check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    timeout=min(10, residuo)).stdout
                testi.append(dati.decode("utf-8-sig"))
            if time.monotonic() >= deadline:
                raise TimeoutError("web shadow budget exhausted")
            rapporto = confronto_web_shadow(percorso, *testi)
            if time.monotonic() >= deadline:
                raise TimeoutError("web shadow budget exhausted")
            risultati[percorso] = rapporto
        except (ValueError, OSError, subprocess.SubprocessError):
            risultati[percorso] = {"category": "fallback", "anchors": [], "excluded_groups": []}
    return risultati


def confronto_ast(prima, dopo):
    """Report top-level Python function changes; never narrow the CI plan."""
    def separa(testo):
        albero = ast.parse(testo)
        funzioni = {}
        resto = []
        for nodo in albero.body:
            if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if nodo.name in funzioni:
                    raise ValueError("duplicate function")
                funzioni[nodo.name] = ast.dump(nodo, include_attributes=False)
            else:
                resto.append(ast.dump(nodo, include_attributes=False))
        return funzioni, resto

    try:
        a, globale_a = separa(prima)
        b, globale_b = separa(dopo)
    except (SyntaxError, ValueError, TypeError):
        return {"category": "fallback", "changed": [], "added": [], "removed": []}
    aggiunte = sorted(b.keys() - a.keys())
    rimosse = sorted(a.keys() - b.keys())
    cambiate = sorted(n for n in a.keys() & b.keys() if a[n] != b[n])
    globale = globale_a != globale_b or list(a) != list(b)
    return {"category": "broad" if globale else "functions",
            "changed": cambiate, "added": aggiunte, "removed": rimosse}


def dipendenze_funzioni(prima, dopo, rapporto):
    """Conservative local name references, including old and new callers.
    Diagnostic evidence only: dynamic and cross-module calls are unresolved.
    """
    if rapporto["category"] == "fallback":
        return {"category": "fallback", "affected": []}
    try:
        grafi = {}
        for testo in (prima, dopo):
            for nodo in ast.parse(testo).body:
                if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    riferimenti = {n.id for n in ast.walk(nodo)
                                   if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
                    grafi.setdefault(nodo.name, set()).update(riferimenti)
        coinvolte = set(rapporto["changed"] + rapporto["added"] + rapporto["removed"])
        while True:
            nuove = {nome for nome, refs in grafi.items() if refs & coinvolte} - coinvolte
            if not nuove:
                break
            coinvolte.update(nuove)
        return {"category": "local-name-evidence", "affected": sorted(coinvolte),
                "unresolved": ["dynamic", "cross-module", "attribute"]}
    except (SyntaxError, ValueError, TypeError):
        return {"category": "fallback", "affected": []}


def confronto_ast_git(base, head, percorsi):
    """Read immutable Git snapshots; missing or invalid input stays broad."""
    risultati = {}
    deadline = time.monotonic() + 30
    def residuo():
        restante = deadline - time.monotonic()
        if restante <= 0:
            raise TimeoutError("AST shadow budget exhausted")
        return min(15, restante)
    validi = all(re.fullmatch(r"[0-9a-fA-F]{40}", x or "") for x in (base, head))
    for percorso in percorsi:
        if not _percorso_valido(percorso) or not percorso.endswith(".py"):
            continue
        try:
            if not validi:
                raise ValueError("invalid revision")
            testi = [subprocess.run(["git", "show", f"{rev}:{percorso}"],
                       check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       timeout=residuo()).stdout.decode("utf-8-sig") for rev in (base, head)]
            rapporto = confronto_ast(*testi)
            rapporto["dependencies"] = dipendenze_funzioni(*testi, rapporto)
            residuo()
            risultati[percorso] = rapporto
        except (ValueError, OSError, subprocess.SubprocessError):
            risultati[percorso] = {"category": "fallback", "changed": [],
                                   "added": [], "removed": []}
    return risultati


def dipendenze_moduli_shadow(prima, dopo, modificati):
    """Union of old/new module references; evidence, not a coverage filter."""
    grafi = {}
    try:
        for snapshot in (prima, dopo):
            for modulo, testo in snapshot.items():
                grafi.setdefault(modulo, set()).update(_dipendenze_python(testo, modulo))
    except (SyntaxError, ValueError, TypeError):
        return {"category": "fallback", "affected": [], "tests": []}
    coinvolti = set(modificati)
    while True:
        nuovi = {m for m, deps in grafi.items() if deps & coinvolti} - coinvolti
        if not nuovi:
            break
        coinvolti.update(nuovi)
    return {"category": "module-reference-evidence", "affected": sorted(coinvolti),
            "tests": sorted(m for m in coinvolti if m.startswith("prove.prove_")),
            "unresolved": ["dynamic", "symbol-binding", "external"]}


def riferimenti_simboli_shadow(prima, dopo, modificati, *, parse=ast.parse):
    """Static import/reference evidence; never a coverage exclusion."""
    grafo = {}
    semi = set()
    ampi = set()
    ambigui = set()
    try:
        for modulo in modificati:
            if modulo not in prima or modulo not in dopo:
                ampi.add(modulo)
                continue
            rapporto = confronto_ast(prima[modulo], dopo[modulo])
            if rapporto["category"] == "fallback":
                return {"category": "fallback", "affected": []}
            if rapporto["category"] == "broad":
                ampi.add(modulo)
            semi.update(f"{modulo}.{n}" for k in ("changed", "added", "removed")
                        for n in rapporto[k])
        for snapshot in (prima, dopo):
            for modulo, testo in snapshot.items():
                albero = parse(testo)
                for n in ast.walk(albero):
                    if (isinstance(n, (ast.Global, ast.Nonlocal, ast.Lambda))
                            or isinstance(n, ast.ImportFrom) and any(x.name == '*' for x in n.names)
                            or isinstance(n, ast.Call) and (
                                isinstance(n.func, ast.Name) and n.func.id in {'getattr', 'setattr', 'eval', 'exec', '__import__'}
                                or isinstance(n.func, ast.Attribute) and n.func.attr == 'import_module')):
                        ambigui.add(modulo)
                for funzione in (n for n in albero.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))):
                    if any(n is not funzione and isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                           for n in ast.walk(funzione)):
                        ambigui.add(modulo)
                def raccogli_import(nodi):
                    imports = {}
                    for nodo in nodi:
                        if isinstance(nodo, ast.ImportFrom):
                            padre = nodo.module or ""
                            if nodo.level:
                                # Package __init__ paths are normalized by _modulo;
                                # their relative bindings remain ambiguous.
                                parti = modulo.split(".")[:-nodo.level]
                                padre = ".".join(parti + ([padre] if padre else []))
                            for nome in nodo.names:
                                if nome.name != "*" and padre:
                                    imports.setdefault(nome.asname or nome.name, set()).add(
                                        f"{padre}.{nome.name}")
                        elif isinstance(nodo, ast.Import):
                            for nome in nodo.names:
                                radice = nome.name.split(".")[0]
                                imports.setdefault(nome.asname or radice, set()).add(
                                    nome.name if nome.asname else radice)
                    return imports

                def ambito_modulo(nodo):
                    yield nodo
                    if not isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
                        for figlio in ast.iter_child_nodes(nodo):
                            yield from ambito_modulo(figlio)

                def nomi_legati(nodi):
                    # Some binding targets are strings in the AST, rather than Name(Store).
                    nomi = set()
                    for n in nodi:
                        if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
                            nomi.add(n.id)
                        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef,
                                            ast.ExceptHandler, ast.MatchAs, ast.MatchStar)):
                            if n.name:
                                nomi.add(n.name)
                        elif isinstance(n, ast.MatchMapping) and n.rest:
                            nomi.add(n.rest)
                    return nomi

                globali = raccogli_import(ambito_modulo(albero))
                # Module-level rebinding and conditional imports invalidate exact binding claims.
                assegnati_modulo = nomi_legati(ambito_modulo(albero))
                import_condizionali = any(isinstance(n, (ast.Import, ast.ImportFrom))
                                          and n not in albero.body for n in ambito_modulo(albero))
                if (assegnati_modulo & globali.keys() or import_condizionali
                        or any(len(v) > 1 for v in globali.values())):
                    ambigui.add(modulo)
                # Package paths lose their __init__ suffix in _modulo.
                if any(m.startswith(modulo + ".") for m in snapshot):
                    ambigui.add(modulo)
                # Import-only public modules may expose implicit reexports.
                if globali and not any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                                       for n in albero.body):
                    ambigui.add(modulo)
                # Public module-level imports may be reexports.
                if any(not nome.startswith("_") for nome in globali):
                    if any(isinstance(n, ast.Name) and n.id == "__all__"
                           for n in ast.walk(albero)):
                        ambigui.add(modulo)

                for nodo in albero.body:
                    if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        imports = {nome: set(valori) for nome, valori in globali.items()}
                        for nome, valori in raccogli_import(ast.walk(nodo)).items():
                            imports.setdefault(nome, set()).update(valori)
                        # Binding collisions are evidence of uncertainty, not exclusions.
                        parametri = {n.arg for n in ast.walk(nodo.args) if isinstance(n, ast.arg)}
                        assegnati = nomi_legati(n for stmt in nodo.body for n in ast.walk(stmt))
                        import_condizionali = any(isinstance(n, (ast.Import, ast.ImportFrom))
                                                  and n not in nodo.body for n in ast.walk(nodo))
                        if ((parametri | assegnati) & imports.keys() or import_condizionali
                                or any(len(v) > 1 for v in imports.values())):
                            ambigui.add(modulo)
                        if any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                               and n.func.id in parametri for n in ast.walk(nodo)):
                            ambigui.add(modulo)
                        refs = grafo.setdefault(f"{modulo}.{nodo.name}", set())
                        for n in ast.walk(nodo):
                            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
                                refs.update(imports.get(n.id, ()))
                                refs.add(f"{modulo}.{n.id}")
                            elif isinstance(n, ast.Attribute):
                                parti = []
                                radice = n
                                while isinstance(radice, ast.Attribute):
                                    parti.append(radice.attr)
                                    radice = radice.value
                                if isinstance(radice, ast.Name):
                                    refs.update(p + "." + ".".join(reversed(parti))
                                                for p in imports.get(radice.id, ()))
        coinvolti = set(semi)
        while True:
            nuovi = {n for n, refs in grafo.items()
                     if refs & coinvolti or any(
                         ref == m or ref.startswith(m + ".")
                         for ref in refs for m in ampi)} - coinvolti
            if not nuovi:
                break
            coinvolti.update(nuovi)
        return {"category": "explicit-symbol-evidence", "affected": sorted(coinvolti),
                "broad_modules": sorted(ampi),
                "ambiguous_modules": sorted(ambigui),
                "unresolved": ["dynamic", "scope", "class-method", "package-init",
                               "module-global", "star-import", "reexport"]}
    except (SyntaxError, ValueError, TypeError):
        return {"category": "fallback", "affected": []}


def metodi_classi_shadow(prima, dopo, modificati, *, simboli=None, parse=ast.parse):
    """Qualified direct method evidence; inheritance/dispatch remain unresolved."""
    def estrai(snapshot):
        metodi, grafo, ambigui, strutture, basi = {}, {}, set(), {}, {}
        for modulo, testo in snapshot.items():
            albero = parse(testo)
            for cls in albero.body:
                if not isinstance(cls, ast.ClassDef):
                    continue
                prefisso = f"{modulo}.{cls.name}"
                strutture[prefisso] = (
                    tuple(ast.dump(n, include_attributes=False) for n in cls.bases + cls.keywords + cls.decorator_list),
                    tuple(ast.dump(n, include_attributes=False) for n in cls.body
                          if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))))
                basi[prefisso] = {f"{modulo}.{n.id}" for n in cls.bases if isinstance(n, ast.Name)}
                # Resolve direct absolute imported bases without guessing instance types.
                for imp in albero.body:
                    if isinstance(imp, ast.ImportFrom) and not imp.level and imp.module:
                        for nome in imp.names:
                            if any(isinstance(base, ast.Name) and base.id == (nome.asname or nome.name)
                                   for base in cls.bases):
                                basi[prefisso].add(f"{imp.module}.{nome.name}")
                    elif isinstance(imp, ast.Import):
                        for nome in imp.names:
                            for base in cls.bases:
                                if (isinstance(base, ast.Attribute) and isinstance(base.value, ast.Name)
                                        and base.value.id == (nome.asname or nome.name)):
                                    basi[prefisso].add(f"{nome.name}.{base.attr}")

                if cls.bases or cls.keywords or cls.decorator_list:
                    ambigui.add(prefisso)
                for nodo in cls.body:
                    if not isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        continue
                    chiave = f"{prefisso}.{nodo.name}"
                    if chiave in metodi:
                        ambigui.add(prefisso)
                    metodi[chiave] = ast.dump(nodo, include_attributes=False)
                    refs = grafo.setdefault(chiave, set())
                    for n in ast.walk(nodo):
                        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name):
                            if n.value.id in {"self", "cls", cls.name}:
                                refs.add(f"{prefisso}.{n.attr}")
                        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
                            refs.add(f"{modulo}.{n.id}")
            for nodo in albero.body:
                if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    refs = grafo.setdefault(f"{modulo}.{nodo.name}", set())
                    for n in ast.walk(nodo):
                        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name):
                            refs.add(f"{modulo}.{n.value.id}.{n.attr}")
        return metodi, grafo, ambigui, strutture, basi
    try:
        a, ga, aa, sa, ba = estrai(prima)
        b, gb, ab, sb, bb = estrai(dopo)
        semi = {k for k in a.keys() | b.keys()
                if any(k.startswith(m + ".") for m in modificati) and a.get(k) != b.get(k)}
        strutturali = {k for k in sa.keys() | sb.keys() if sa.get(k) != sb.get(k)}
        classi = strutturali | {k.rsplit(".", 1)[0] for k in semi}
        while True:
            nuove = {k for k in ba.keys() | bb.keys()
                     if (ba.get(k, set()) | bb.get(k, set())) & classi} - classi
            if not nuove:
                break
            classi.update(nuove)
        semi_strutturali = {k for k in a.keys() | b.keys()
                            if k.rsplit(".", 1)[0] in strutturali or
                            k.rsplit(".", 1)[0] in classi & (aa | ab)}
        funzioni = simboli if simboli is not None else riferimenti_simboli_shadow(prima, dopo, modificati)
        if funzioni["category"] == "fallback":
            return {"category": "fallback", "affected": []}
        coinvolti = semi | semi_strutturali | set(funzioni["affected"])
        while True:
            nuovi = {k for k in ga.keys() | gb.keys()
                     if (ga.get(k, set()) | gb.get(k, set())) & coinvolti} - coinvolti
            if not nuovi:
                break
            coinvolti.update(nuovi)
        return {"category": "method-reference-evidence", "changed": sorted(semi),
                "affected": sorted(coinvolti & (a.keys() | b.keys())),
                "ambiguous_classes": sorted(aa | ab),
                "structural_classes": sorted(strutturali),
                "affected_classes": sorted(classi),
                "external_callers": sorted(coinvolti - (a.keys() | b.keys())),
                "unresolved": ["cross-module-inheritance", "instance-binding", "dynamic",
                               "nested-class", "imported-method-caller", "scope"]}
    except (SyntaxError, ValueError, TypeError):
        return {"category": "fallback", "affected": []}


def dipendenze_moduli_git(base, head, percorsi):
    """Inspect both immutable trees, using the existing selector's source scope."""
    modificati = {_modulo(p) for p in percorsi
                  if _percorso_valido(p) and p.endswith(".py")}
    if not modificati:
        return {"category": "no-python-change", "affected": [], "tests": []}
    try:
        if not all(re.fullmatch(r"[0-9a-fA-F]{40}", x or "") for x in (base, head)):
            raise ValueError("invalid revision")
        deadline = time.monotonic() + 60
        def tempo_residuo():
            residuo = deadline - time.monotonic()
            if residuo <= 0:
                raise TimeoutError("shadow Git budget exhausted")
            return min(30, residuo)
        snapshots = []
        for rev in (base, head):
            raw = subprocess.run(["git", "ls-tree", "-r", "--name-only", "-z", rev],
                                 check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 timeout=tempo_residuo()).stdout.decode("utf-8")
            snapshot = {}
            richieste = []
            for p in raw.split("\x00"):
                parti = PurePosixPath(p).parts
                if not _percorso_valido(p) or not p.endswith(".py"):
                    continue
                if not (len(parti) == 1 or (len(parti) == 2 and parti[0] in {"core", "prove"})):
                    continue
                modulo = _modulo(p)
                if modulo in snapshot or "\n" in p or "\r" in p:
                    raise ValueError("ambiguous module or path")
                snapshot[modulo] = None
                richieste.append((modulo, f"{rev}:{p}"))
            if richieste:
                dati = subprocess.run(
                    ["git", "cat-file", "--batch"],
                    input="".join(ref + "\n" for _, ref in richieste).encode("utf-8"),
                    check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    timeout=tempo_residuo()).stdout
                pos = 0
                for modulo, _ in richieste:
                    fine = dati.index(b"\n", pos)
                    header = dati[pos:fine].split()
                    if len(header) != 3 or header[1] != b"blob":
                        raise ValueError("invalid batch object")
                    size = int(header[2])
                    start = fine + 1
                    end = start + size
                    if size < 0 or dati[end:end + 1] != b"\n":
                        raise ValueError("invalid batch size")
                    snapshot[modulo] = dati[start:end].decode("utf-8-sig")
                    pos = end + 1
                if pos != len(dati):
                    raise ValueError("unexpected batch data")
            snapshots.append(snapshot)
        tempo_residuo()
        rapporto = dipendenze_moduli_shadow(*snapshots, modificati)
        # Cache only within this report; bound retained trees and source strings.
        from functools import lru_cache
        parse = lru_cache(maxsize=256)(ast.parse)
        try:
            tempo_residuo()
            rapporto["symbols"] = riferimenti_simboli_shadow(*snapshots, modificati, parse=parse)
            tempo_residuo()
            rapporto["methods"] = metodi_classi_shadow(*snapshots, modificati, simboli=rapporto["symbols"], parse=parse)
            tempo_residuo()
        finally:
            parse.cache_clear()
        return rapporto
    except (ValueError, OSError, subprocess.SubprocessError):
        return {"category": "fallback", "affected": [], "tests": []}


def modulo_shadow_limitato(base, head, percorsi):
    """Run optional module analysis in a killable child, not in the CI planner."""
    import sys
    richiesta = json.dumps([base, head, percorsi], ensure_ascii=True)
    try:
        opzioni = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        with subprocess.Popen(
            [sys.executable, str(Path(__file__).resolve()), "--module-shadow-worker"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            **opzioni,
        ) as processo:
            try:
                stdout, _ = processo.communicate(richiesta.encode("utf-8"), timeout=60)
            except subprocess.TimeoutExpired:
                try:
                    if os.name == "nt":
                        subprocess.run(["taskkill", "/PID", str(processo.pid), "/T", "/F"],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                       timeout=5, check=True)
                    else:
                        import signal
                        os.killpg(processo.pid, signal.SIGKILL)
                except (OSError, subprocess.SubprocessError):
                    processo.kill()
                    processo.wait(timeout=5)
                    return {"category": "fallback", "error_type": "ProcessTreeCleanupFailed"}
                else:
                    processo.kill()
                    processo.wait(timeout=5)
                raise
            if processo.returncode:
                raise subprocess.CalledProcessError(processo.returncode, processo.args)

        rapporto = json.loads(stdout.decode("utf-8"))
        if not isinstance(rapporto, dict):
            raise ValueError("invalid shadow worker report")
        return rapporto
    except (ValueError, OSError, subprocess.SubprocessError) as errore:
        return {"category": "fallback", "error_type": type(errore).__name__}


def diagnostica_shadow(nome, funzione, *args):
    """Optional evidence must not invalidate an already computed test plan."""
    inizio = time.monotonic()
    try:
        payload = json.dumps(funzione(*args), ensure_ascii=True, sort_keys=True)
    except Exception as errore:
        # Report type only: exception messages may contain paths or source data.
        payload = json.dumps({"category": "fallback", "error_type": type(errore).__name__})
    print(f"{nome}: {payload}")
    print(f"{nome} elapsed_ms: {(time.monotonic() - inizio) * 1000:.1f}")


def main():
    completa = os.environ.get("COMPLETA")
    if completa not in ("true", "false"):
        raise ValueError("Flag candidata assente o non valido")
    piano, percorsi = piano_git(
        os.environ.get("BASE"), os.environ.get("GITHUB_SHA"),
        completa=completa == "true",
    )
    piano = aggiungi_gruppi(piano, os.environ.get("GRUPPI_AGGIUNTIVI", ""))
    unitari, script = prove_selezionate(percorsi, piano, Path(__file__).resolve().parents[1])
    esegui = bool(unitari or script or any(piano[g] for g in GRUPPI))
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as uscita:
        for nome, valore in piano.items():
            uscita.write(f"{nome}={str(valore).lower()}\n")
        uscita.write(f"unitari={json.dumps(unitari)}\n")
        uscita.write(f"script={json.dumps(script)}\n")
        uscita.write(f"esegui={str(esegui).lower()}\n")
    print(f"Suite completa: {piano['full']}")
    print(f"File modificati: {percorsi!r}")
    print("Gruppi:", ", ".join(nome for nome in sorted(GRUPPI) if piano[nome]))
    print("Motivi gruppi:", json.dumps(motivi_selezione(percorsi, piano), ensure_ascii=True, sort_keys=True))
    diagnostica_shadow("Component shadow", confronto_componenti, percorsi, piano)
    diagnostica_shadow("Web shadow", confronto_web_git, os.environ.get("BASE"), os.environ.get("GITHUB_SHA"), percorsi)
    diagnostica_shadow("AST shadow", confronto_ast_git, os.environ.get("BASE"), os.environ.get("GITHUB_SHA"), percorsi)
    diagnostica_shadow("Module shadow", modulo_shadow_limitato, os.environ.get("BASE"), os.environ.get("GITHUB_SHA"), percorsi)
    print("Unittest:", ", ".join(unitari))
    print("Script:", ", ".join(script))
    return 0


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["--module-shadow-worker"]:
        richiesta = json.load(sys.stdin)
        print(json.dumps(dipendenze_moduli_git(*richiesta), ensure_ascii=True))
        raise SystemExit(0)
    raise SystemExit(main())
