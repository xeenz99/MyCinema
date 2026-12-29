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
| Playback, seek, HLS, sessions | core/player.py (sessions of the own engine), core/conversione.py (FFmpeg), core/proporzioni.py (stretches with their own black bars), core/diretto.py (original files), core/prova_motore.py (video check); player handlers in ui_web and core/ui_web.py |
| Watched, progress, sleep | core/visti.py, core/riprese.py (resume points), core/visioni.py (history); core/pc.py (network, wake, sleep, graphics card); core/sonno.py; core/compiti.py (guardian) |
| Raccolta | core/raccolta.py (download detection, verified acquisition, manual review, bounded persistent grouped notifications and completion verification); core/catalogo.py (filename parsing); core/media.py, core/tmdb.py; core/coordinatore.py (heavy-work arbitration, adaptive Raccolta block pacing and Windows disk pressure estimates); core/ui_web_pagine.py, ui/pagine_media.py, ui_web/pagine.js |
| Library, metadata, recommendations | core/media.py (read-only verified season projection), core/sincronizza.py (normal inventory with optional checked observation), core/file_mancanti.py (persistent advisory missing-file identities, intentional-removal marks, bounded recheck/ack), core/catalogo.py, core/tmdb.py (episodi_pubblicati_per_stagione, verified inventory episode groups), core/archivio_db.py (SQLite metadata cache), core/generi.py |
| Activity/background load | core/attivita.py (work registry); core/coordinatore.py (atomic lavoro admission, adaptive disk/decoder pacing, basso_regime); core/compiti.py (background queues); core/segmenti.py (intro/outro fingerprint and film credits, bounded in-memory resumption); MyCinema.py |
| Language | core/lingua.py; ui_web/traduzioni/; ui_web/app.js (caricaLinguaWeb, t); core/impostazioni.py |
| Samsung TV app | tv/ (Tizen web app); core/tv.py (pairing, media ticket) and core/ui_web.py; docs/APP_TV.md; strumenti/pacchetto_tv.py; prove/prove_app_tv.py, prove/prova_app_tv.py |
| Android APK / mobile web | android/app/src/main/AndroidManifest.xml (AppActivity, PlayerActivity); docs/APP_ANDROID.md; shared ui_web and HTTP backend; prove/verifica_apk.py and .github/workflows/pubblica-beta.yml (official APK signature/pin gate), apk.yml (real signed artifact regression) |
| Phone downloads over the USB cable (optional) | core/cavo.py (adb reverse, handshake); core/ui_web.py (`/api/cavo`); android Cavo.kt, Scarichi.kt |
| Profiles, data isolation | core/profili.py; core/percorsi_profili.py (percorso_personale); core/impostazioni.py (atomic JSON); core/ui_web.py (access boundary) |
| Backup/restore/migration | core/backup.py; core/archivio_db.py; core/migrazione.py; MyCinema.py (startup recovery before migration) |
| Android app update from the PC | core/aggiorna_app.py (official package, digest); core/ui_web.py (`/api/app`, `/api/app_pacchetto`); android AggiornaApp.kt, Pc.kt, AppActivity.kt; prove/prove_aggiorna_app.py |
| Samsung TV app update from the PC | core/aggiorna_tv.py; core/aggiorna_app.py (package); core/ui_web_pagine.py (`aggiorna_tv`); ui_web/pagine.js (`telefonoWeb`); prove/prove_aggiorna_tv.py |
| Updates/rollback | core/aggiornamenti.py; core/recupero_aggiornamento.py; launcher.py; core/versione.py; installer/ (locate build files) |
| Subtitle download and alignment | core/sottotitoli.py (provider HTTPS download), core/sincronia_sub.py (audio alignment), core/file_sottotitoli.py (atomic sidecar publication and first backup) |
| Authenticated external API requests | core/rete_sicura.py (HTTPS host validation and same-host redirects), core/tmdb.py, core/sottotitoli.py (explicit validated login base and bounded redacted error response) |
| Diagnostics | core/diagnostica.py (rotating/redacted logs); core/attivita.py |
| Background app (no own UI) | MyCinema.py (hidden Tk loop, tray, updates); core/compiti.py (library, cleanup, collection, sleep guard); core/giro_di_prova.py (packaged-app check) |
## Maintenance
Update affected rows in the same batch when paths, ownership or entry points change. Keep concise; no line numbers, full symbol dumps or duplicate roadmap/test rules. Missing paths: use git ls-files/rg, verify before adding. Native Android internals, installer internals and complete call graphs are not indexed yet. Test selection remains per docs/REGOLE_SVILUPPO.md; separate test map pending.
