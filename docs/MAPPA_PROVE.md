# MyCinema — test map
Lookup only; authoritative selection: prove/selettore_sviluppo.py (MATRICE, SCRIPT_GRUPPI, prove_selezionate) and .github/workflows/prove.yml. Verified against hardening selector, not a new test plan. All names below are registered there or workflow entry points; prefix test modules with prove/ and suffix .py.
| Area | Key test modules (prove_ prefix omitted) |
|---|---|
| Player/proxy/seek | player, player_sessione_web (real JS: drag/single seek, HLS buffered ranges, pending retry position and Play/Pause intent, delayed native PiP state/wake events and detached player), passaggio_episodio, ripresa_episodio, titoli_coda |
| Jellyfin/watch state | sincronia, storico_jellyfin, reset_visti, riconciliazione_serie, arrivo_jellyfin |
| PC fullscreen/window | cornice_web, schermo_intero_pc; screen/web/giro groups |
| Web UI/responsive | accessibilita_web (executable readiness/iframe regressions), vendor; foto_web.py (41 screenshots + 2 player, 30 responsive measures per 390/412 including 38-season synthetic series, safe iframe diagnostics), unisci_foto_web.py (exact screenshot/responsive identities, required synthetic series, player JS validation shared with foto_web.py, genre control presence/height), prove_unisci_foto_web.py (390/412 negative regressions, substituted pages/long series/player captures and player JS errors) |
| Web access/security | sicurezza_ui_web, sicurezza_telefono_link, tailscale, nome_dispositivo, amministratore, diagnostica |
| Profiles/data isolation | autenticazione_profili, credenziali, profili, percorsi_profili (SQLite path changes and close-before-temp-cleanup), profili_web, ui_profili, impostazioni_profili |
| Raccolta/transfer | raccolta (independent detection, stability/stop, identical-byte verification, stale partials, no-overwrite collisions, same-file aliases/junctions/hard links, unsafe partial links and exclusive creation collisions, adaptive pressure/priority, pause/stop and copy+verification pacing, per-file checkpoints, interrupted queue recovery, destination identity, two-thread atomic admission, owner cancellation/stall and playback/game priority), catalogo, identificazione_tmdb (verified Collection aliases, conflicts (including same-language refresh), requested season/episode recovery, numbering safety and official-title rename of pending video/subtitles with preference guards), arrivo_jellyfin, basso_regime (Windows background-priority API failure and balanced nested scopes) |
| Library/metadata/search | archivio, catalogo, identificazione_tmdb, stati_locandine, cronologia_copertine, persona, consigli, cerca_globale |
| Calendar/genres | uscite_extra, generi, generi_italiano |
| Language | controlla_traduzioni.py (no prove_ prefix), cataloghi_it_en, lingua_client_web |
| Android/USB copy | android, ripresa_android, visti_telefono; native APK gate separately |
| Backup/restore/data | backup (SQLite handle cleanup, injected failure regression, module-owned archive cleanup, real automatic backup admission, playback and due-state recheck), ripristino (close before temporary-directory cleanup), archivio_db, migrazione, impostazioni |
| Cleanup/history | pulizia_visti, residui_serie, pulizia_rimandata, statistiche, riposo_minuti |
| Lifecycle/startup | ciclo_vita (including per-acquisition archive refresh/closure, busy Collection UI recovery, undo caller context and web job callbacks), avvio_windows, launcher, istanza_unica, aggiorna_ora |
| Updates/rollback | rollback, tecnico_beta3, versioni, limite_aggiornamenti, avviso_beta |
| Diagnostics/resources | diagnostica, monitor_risorse, analisi_spazio, centro_controllo |
| CI selection | selettore_sviluppo, sintassi, windows; shadow conditional imports and binding ambiguity regressions (prove_selettore_sviluppo.py) |
## Execution
- Development: `gh workflow run prove.yml --ref <branch> -f modalita=sviluppo -f base=<ancestor-SHA>`. Use lot-start SHA for cumulative checks; inspect piano output and individual jobs. Selector includes transitive imports, mock references, asset references and integration groups; deduplicates scripts. Extra groups additive only.
- Visual changes: screen/web/giro as selected; foto_web.py supports MYCINEMA_PARTE_WEB=tutto/schermate/390/412. Isolated fake library; no live data. Read failing page/phase and diagnostics, not all screenshots/logs.
- Invalid diff => complete fallback; unknown path => full development plan. Candidate paths (version, launcher, workflows, android, installer) trigger complete mode. Full release gate unchanged; installer/APK on hardening in complete mode.
- Local tests only per AGENTS.md; inspect module entry point before execution. No physical-test substitution or live-library operations.
## Maintenance
- Release gate: `prove_gate_pubblicazione.py` exercises the embedded publication JS against simulated GitHub responses (push required, complete job/migration matrix, exact SHA/branch/repository and both artifacts; no live publication).

Update affected rows when tests change; verify against current branch selector and workflow. This index is non-exhaustive, not proof of coverage or a replacement for dynamic selection. Do not copy the full selector matrix here. New tests must be discovered/classified according to existing rules; no workflow changes without approval.

A7: opt-in `python prove/audit_mutazioni_selettore.py` (commit 9de2b43) adapts the historical isolated-copy harness from 5a74ef7, d6b74ec, dd04a33 and 41e871e. Two targeted mutations: missing Git NUL terminator and ignored UTF-8 errors. Requires clean baseline, assertion failure on mutant and clean restored baseline; original bytes unchanged. Not executed yet; no mutation detection claimed. No workflow/gate changes. Next: run opt-in audit and investigate survivors. Progress 6/8 technical, 6/12 overall.

A9 inventory: SCRIPT_GRUPPI already subtracts dedicated integration scripts in targeted mode; full mode intentionally retains discovery. Workflow web security/Tailscale/genres duplicate textual invocations are mutually exclusive (targeted Windows vs full screenshots); preserve. Separate job setup not proven redundant. Regression 38fd95a exercises each integration group with synthetic dependent scripts, asserting only dedicated scripts removed and diagnostics preserved. Pending CI; no production deduplication change justified yet. Next inspect full-mode execution overlap and setup costs, preserve mandatory gates. A9 open; 8/12 overall.

A9 opt-in comparison harness `prove/audit_deduplicazione.py --compare` added in ae4aa86. Runs full combined, nine isolated module-name unittest workers, and remaining combined in separate subprocesses; compares test ID multisets, skips and expected failures, fails on worker failure or missing modules, reports wall times. Dedicated worker import mode is not exact workflow __main__ execution; line coverage, order effects, failure injection and paired repetitions remain unverified. Run only in isolated audit checkout with test dependencies, no live Jellyfin. Not executed by assistant; pending user Windows validation. No selector/workflow/gate changes; 8/12 overall.
