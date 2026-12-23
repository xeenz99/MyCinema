# MyCinema — code map
Navigation index, not a dependency contract. Verified file headers/imports on hardening (beta.21); recheck current branch/diff before editing. Search relevant symbols with rg; inspect callers and tests. Do not load all modules.
| Area | Entry points / related files |
|---|---|
| Startup, lifecycle | MyCinema.py; core/ciclo_vita.py (safe callbacks); launcher.py (version selection/fallback) |
| Web architecture | core/ui_web.py (HTTP server, Dati, Home/detail JSON, main-thread dispatch); core/ui_web_pagine.py (other page data/actions, principale); ui_web/index.html |
| Home, detail, search, navigation | ui_web/app.js; core/ui_web.py; ui/pagine_media.py (underlying media archive) |
| Recent notifications (bell) | core/notifiche_recenti.py; MyCinema.py `notifica`; ui_web/app.js |
| Other pages, settings, calendar | ui_web/pagine.js; core/ui_web_pagine.py; core/impostazioni.py |
| Visual/responsive | ui_web/app.css, index.html, app.js, pagine.js; core/cornice_web.py (Win32 window frame) |
| Playback, seek, HLS, sessions | core/player.py (GestorePlayer, Jellyfin proxy, session cleanup, worker-owned playback sleep inhibition, final-position callback); core/streaming.py; search player handlers in ui_web and core/ui_web.py |
| Jellyfin/TV, watched/progress | core/streaming.py (Jellyfin API, WOL); core/player.py; core/ui_web.py; core/profili.py; ui/pagine_media.py (streaming guardian, guarded automatic suspend) |
| Raccolta | core/raccolta.py (download detection, verified acquisition, manual review, bounded persistent grouped notifications and completion verification); core/catalogo.py (filename parsing); core/media.py, core/tmdb.py; core/coordinatore.py (heavy-work arbitration, adaptive Raccolta block pacing and Windows disk pressure estimates); core/ui_web_pagine.py, ui/pagine_media.py, ui_web/pagine.js |
| Library, metadata, recommendations | core/media.py (read-only verified season projection), core/catalogo.py, core/tmdb.py (episodi_pubblicati_per_stagione, verified inventory episode groups), core/archivio_db.py (SQLite metadata cache), core/generi.py |
| Activity/background load | core/attivita.py (work registry); core/coordinatore.py (atomic lavoro admission, advisory occupato, basso_regime, limite_telefono); MyCinema.py |
| Language | core/lingua.py; ui_web/traduzioni/; ui_web/app.js (caricaLinguaWeb, t); core/impostazioni.py |
| Samsung TV app | tv/ (Tizen web app); core/tv.py (pairing, media ticket) and core/ui_web.py; docs/APP_TV.md; strumenti/pacchetto_tv.py; prove/prove_app_tv.py, prove/prova_app_tv.py |
| Android APK / mobile web | android/app/src/main/AndroidManifest.xml (AppActivity, PlayerActivity); docs/APP_ANDROID.md; shared ui_web and HTTP backend; core/tailscale.py (private Serve, never Funnel); prove/verifica_apk.py and .github/workflows/pubblica-beta.yml (official APK signature/pin gate), apk.yml (real signed artifact regression) |
| USB phone copy (not playback sync) | core/android.py (ADB/data path); core/sincronizza.py (atomic file copy); MyCinema.py (PaginaSincronizza) |
| Profiles, credentials, data isolation | core/profili.py; core/credenziali.py (DPAPI, no plaintext fallback); core/percorsi_profili.py (percorso_personale); core/impostazioni.py (atomic JSON); core/ui_web.py (access boundary) |
| Backup/restore/migration | core/backup.py; core/archivio_db.py; core/migrazione.py; MyCinema.py (startup recovery before migration) |
| Updates/rollback | core/aggiornamenti.py; core/recupero_aggiornamento.py; launcher.py; core/versione.py; installer/ (locate build files) |
| Diagnostics | core/diagnostica.py (rotating/redacted logs); core/attivita.py |
| Background app (no own UI) | MyCinema.py (hidden Tk loop, tray, updates); core/compiti.py (library, cleanup, collection, sleep guard); core/telefono_sync.py; core/giro_di_prova.py (packaged-app check) |
## Maintenance
Update affected rows in the same batch when paths, ownership or entry points change. Keep concise; no line numbers, full symbol dumps or duplicate roadmap/test rules. Missing paths: use git ls-files/rg, verify before adding. Native Android internals, installer internals and complete call graphs are not indexed yet. Test selection remains per AGENTS.md; separate test map pending.
