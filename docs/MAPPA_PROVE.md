# MyCinema — test map
Lookup only; authoritative selection: prove/selettore_sviluppo.py (MATRICE, SCRIPT_GRUPPI, prove_selezionate) and .github/workflows/prove.yml. Verified against hardening selector, not a new test plan. All names below are registered there or workflow entry points; prefix test modules with prove/ and suffix .py.
| Area | Key test modules (prove_ prefix omitted) |
|---|---|
| Player/proxy/seek | player (ordered playback sleep-state, worker-owned Windows hold transitions/disabled setting, initial identity connection retry, cancellation/context isolation and single playback POST), player_sessione_web (real JS: drag/single seek, HLS buffered ranges, pending retry position and Play/Pause intent, delayed native PiP state/wake events and detached player; alternate detail/Home display sends canonical play/watched coordinates, watched redraw/rollback preserves current scroll, stale film responses, real DOM stable catalog/genre filters, offline Home memory-only recovery and authorization rejection; Continue Watching progress-only image/focus identity, structural change fallback), passaggio_episodio, ripresa_episodio, titoli_coda |
| Jellyfin/watch state | sincronia, storico_jellyfin, reset_visti, riconciliazione_serie (alternate inventory/detail/Home/classic projection preserves canonical history, progress and paths), arrivo_jellyfin |
| PC fullscreen/window | cornice_web, schermo_intero_pc; screen/web/giro groups |
| Web UI/responsive | accessibilita_web (executable readiness/iframe and HD backdrop selection/fallback regressions), vendor; foto_web.py (41 screenshots + 2 player, 3 desktop detail layout measurements including online-only long seasons, 30 responsive measures per 390/412 including bounded 38-season summary and inner scroll preservation, safe iframe diagnostics), unisci_foto_web.py (exact screenshot/responsive identities, required synthetic series, player JS validation shared with foto_web.py, genre control presence/height), prove_unisci_foto_web.py (390/412 negative regressions, substituted pages/long series/player captures and player JS errors) |
| Web access/security | sicurezza_ui_web, sicurezza_telefono_link, tailscale, nome_dispositivo, amministratore, diagnostica |
| Profiles/data isolation | autenticazione_profili, credenziali, profili, percorsi_profili (SQLite path changes and close-before-temp-cleanup), profili_web, ui_profili, impostazioni_profili |
| Raccolta/transfer | raccolta (independent detection, stability/stop, identical-byte verification, stale partials, no-overwrite collisions, Windows write-through publication/journal flags and native collision regression, reused partial/duplicate fsync failure and retry, native handle identity and stale path rejection, same-volume source fsync failure and retry, same-file aliases/junctions/hard links, unsafe partial links and exclusive creation collisions, adaptive pressure/priority, pause/stop and copy+verification pacing, per-file checkpoints, strict corrupt journal rejection before transfer/recovery and during prepublication, bounded persistent transfer outcomes (completion, collision, stop, crash before journal, verified recovery, retention and diagnostic-write failure), interrupted queue recovery, destination identity, pending review preservation/revalidation on destination change and stale approvals, two-thread atomic admission, owner cancellation/stall and playback/game priority), catalogo, identificazione_tmdb (verified Collection aliases, conflicts (including same-language refresh), requested season/episode recovery (partial refresh preserves verified seasons, episodes and titles; repeated provider ID at a different number rejected), verified alternate TV episode groups, canonical destination and history guards, numbering safety and official-title rename of pending video/subtitles with preference guards), arrivo_jellyfin, basso_regime (Windows background-priority API failure and balanced nested scopes) |
| Library/metadata/search | archivio, catalogo, identificazione_tmdb, stati_locandine (including HD cache compaction), cronologia_copertine, persona, consigli, cerca_globale |
| Calendar/genres | uscite_extra, generi, generi_italiano |
| Language | controlla_traduzioni.py (no prove_ prefix), cataloghi_it_en, lingua_client_web |
| Android/USB copy | android (native media session visibility, session-bound notification actions, bridge playback messages), ripresa_android, visti_telefono; native APK gate separately |
| Backup/restore/data | backup (SQLite handle cleanup, injected failure regression, module-owned archive cleanup, real automatic backup admission, playback and due-state recheck), ripristino (close before temporary-directory cleanup, full/selective malformed or missing pre-beta manifest and hash rejection before mutation, simulated Windows reparse-point refusal, original backup volume after settings replacement, snapshot availability before profile journal, missing credential and copy failure preserve active state and retry), archivio_db, migrazione, impostazioni |
| Cleanup/history | pulizia_visti, residui_serie, pulizia_rimandata, statistiche, riposo_minuti |
| Lifecycle/startup | ciclo_vita (running timer callback tracked until return; cancelled late callbacks refused, including after-wake PiP sleep protection, deferred suspend recheck and fail-closed shutdown, grouped notification deadline/reset/per-group retry/shutdown, malformed persisted groups and mismatched profile completion guard, tracked web jobs/HTTP actions and exact profile-bound undo revision, bounded overflow and independent channel acceptance, verified completion priority, list-arrival deduplication after delivery and external replacement, per-acquisition archive refresh/closure, busy Collection UI recovery, revision-bound phone approval worker, undo caller context and web job callbacks), avvio_windows, launcher, istanza_unica, aggiorna_ora |
| Updates/rollback | rollback, tecnico_beta3, versioni, limite_aggiornamenti, avviso_beta |
| Diagnostics/resources | diagnostica (UTF-8 byte limit, oversized event truncation after redaction, rotation), monitor_risorse, analisi_spazio, centro_controllo |
| CI selection | selettore_sviluppo, sintassi, windows; shadow conditional imports and binding ambiguity regressions (prove_selettore_sviluppo.py); prove_selettore_visuale.py (advisory union, real Git add/delete/rename and ancestry fallback, historical diff inventories; mandatory groups unchanged) |
## Execution
- Development: `gh workflow run prove.yml --ref <branch> -f modalita=sviluppo -f base=<ancestor-SHA>`. Use lot-start SHA for cumulative checks; inspect piano output and individual jobs. Selector includes transitive imports, mock references, asset references and integration groups; deduplicates scripts. Extra groups additive only.
- Visual changes: screen/web/giro as selected; foto_web.py supports MYCINEMA_PARTE_WEB=tutto/schermate/390/412 plus opt-in player/pagine and seven page groups (experimental only; native checks and both responsive widths remain in legacy modes). Opt-in confronta_foto_web.py compares three legacy parts with seven page and responsive groups, player, native and Collection mutation; prove_confronta_foto_web.py validates report identities and negative cases. Isolated fake library; no live data. Read failing page/phase and diagnostics, not all screenshots/logs.
- Invalid diff => complete fallback; unknown path => full development plan. Candidate paths (version, launcher, workflows, android, installer) trigger complete mode. Full release gate unchanged; installer/APK on hardening in complete mode.
- Local tests only per AGENTS.md; inspect module entry point before execution. No physical-test substitution or live-library operations.
## Maintenance
- Release gate: `prove_gate_pubblicazione.py` exercises the embedded publication JS against simulated GitHub responses (push required, complete job/migration matrix, exact SHA/branch/repository and both artifacts; no live publication). Also tests `verifica_apk.py` pinned signer, exact bytes, fail-closed output/tool/exit, release step ordering; APK build executes real signed/tampered/mismatched fixture before upload.

Update affected rows when tests change; verify against current branch selector and workflow. This index is non-exhaustive, not proof of coverage or a replacement for dynamic selection. Do not copy the full selector matrix here. New tests must be discovered/classified according to existing rules; no workflow changes without approval.

A7: opt-in `python prove/audit_mutazioni_selettore.py` (commit 9de2b43) adapts the historical isolated-copy harness from 5a74ef7, d6b74ec, dd04a33 and 41e871e. Two targeted mutations: missing Git NUL terminator and ignored UTF-8 errors. Requires clean baseline, assertion failure on mutant and clean restored baseline; original bytes unchanged. Not executed yet; no mutation detection claimed. No workflow/gate changes. Next: run opt-in audit and investigate survivors. Progress 6/8 technical, 6/12 overall.

A9 inventory: SCRIPT_GRUPPI already subtracts dedicated integration scripts in targeted mode; full mode intentionally retains discovery. Workflow web security/Tailscale/genres duplicate textual invocations are mutually exclusive (targeted Windows vs full screenshots); preserve. Separate job setup not proven redundant. Regression 38fd95a exercises each integration group with synthetic dependent scripts, asserting only dedicated scripts removed and diagnostics preserved. Pending CI; no production deduplication change justified yet. Next inspect full-mode execution overlap and setup costs, preserve mandatory gates. A9 open; 8/12 overall.

A9 opt-in comparison harness `prove/audit_deduplicazione.py --compare` added in ae4aa86. Runs full combined, nine isolated module-name unittest workers, and remaining combined in separate subprocesses; compares test ID multisets, skips and expected failures, fails on worker failure or missing modules, reports wall times. Dedicated worker import mode is not exact workflow __main__ execution; line coverage, order effects, failure injection and paired repetitions remain unverified. Run only in isolated audit checkout with test dependencies, no live Jellyfin. Not executed by assistant; pending user Windows validation. No selector/workflow/gate changes; 8/12 overall.

- Internal episode gaps: `core/media.py::lacune_episodi`, `prove/prove_riconciliazione_serie.py::ProveLacuneEpisodi`.

- Episode gap display projection: ProveLacuneEpisodi, detail API and classic/web warning.

- Experimental paired CSS mutations: `prove/audit_mutazioni_grafiche.py` compares legacy 390 and targeted responsive groups with baseline/mutant/restored controls; settings and shared page width cases added, previous five cases retained in script. No mandatory gate changes.

- Settings responsive regression: explicit seven visible usable tabs, minimum 40px, including scrollable menu; negative report fixtures in prove_unisci_foto_web.py. Overlay interception not yet covered.

- Settings tabs: center-point hit-testing after scroll into view, scroll restoration, negative report fixture and isolated overlay mutation. CI validation pending; not exhaustive hit-area coverage.

- F25.10/11: prove_ripresa_android adds equal-size unrelated remote file, failed replacement preservation and confirmed/unconfirmed mirror deletion cases; CI pending, watched deletion coverage pending.

- Q25.02: `foto_web.py::verifica_impostazioni_dom` exercises actual `P.attivita` on isolated API snapshots: independent activities, progress, explicit errors/success, known premature full bar, duplicate rows and false-ok diagnostics. Edge execution pending.

- Q25.01: responsive catalog filter identity/enabled inventory and genre-chip five-point hit checks in foto_web/unisci_foto_web/prove_unisci_foto_web; existing Edge modal fixture clean/partial-overlay/restored and background interception; disk-check button state in activity snapshot. Actual browser CI pending.

- Q25.03: prove_raccolta.py::prova_arresto_improvviso_copia_e_prepubblicazione, subprocess exit and retry; CI pending.
- Q25.04: `foto_web.py::verifica_impostazioni_dom` covers same-document resize without overflow, empty/large film catalog with long labels and absent poster placeholders, filter/reset counts and repeated browser fullscreen on preview; CI 50956887882 passed these browser checks; 51028784563 failed a fullscreen entry. Real CDP mouse input, hit-test, per-phase browser activation/change/error evidence and the four original state/player/seek assertions retained; revalidation pending, native/Android acceptance separate.
- F25.01: `prove_pulizia_rimandata.py` covers cleanup preference change during playback, protected candidate exclusion, identification-move blocking and explicit retry, and disabling cleanup during scan. Automatic scheduling/resumption still pending; CI validation pending.

- F25.01 additional archive/identification-lock busy tests: no deletion while blocked, explicit retry, diagnostic pending flag; automatic resumption not established.

- Hulk post-Collection fixture: `prove_identificazione_tmdb.py` exercises Jellyfin movie path conversion, watched history, live/archive card projection and verified manual TMDB association; diagnostic for unverified bilingual duplicate, positive verified association and separate 2003 film. Synthetic bytes only.
- F25.01: `prove_pulizia_rimandata.py` executes the real guardian retry branch (active, stopped, resumed, repeated cycle) and the actual web preference action followed by a free-PC guardian cycle; preference-triggered automatic retry remains diagnostic.
- F25.02: `prove_raccolta.py` checks different-sized colliding films with same mocked TMDB identity/duration remain pending and both byte sequences survive direct transfer attempts; actual stream/edition comparison pending.

- F25.01: guardian cycles with actual Collection/phone coordinator reservations and subsequent release, diagnostic scheduling flags; pending cleanup disabled before retry must perform no deletion.
- F25.02: real generated MKV collision fixtures (downgrade, missing audio language, different edition tag) inspected via ffprobe; both files must survive. Explicit skip if ffmpeg/ffprobe missing; application stream comparison not yet implemented.

- F25.03: `prove_passaggio_episodio.py` integrates real seek destination, audio handler, failed close/retry with same position/sequence, next episode and detached-player completion (simulated network/media).
- F25.04: `prove_storico_jellyfin.py` combines actual activity import and history merge across server unavailable, incomplete NextUp and complete recovery; pending manual mark and canonical resume checked. CI pending.

- F25.05: `prove_uscite_extra.py` covers provider date changes/missing dates/window edges and duplicate recommendations, plus real calendar JS reverse-order responses at fixed local dates in two time zones.
- F25.06: `prove_profili_web.py` checks injected atomic publication failure/retry and concurrent preference/session revocation; `prove_impostazioni.py` exercises the real UI change handler for failure/retry, logging checkbox rollback as diagnostic. Backend CI pending.

- F25.07: sicurezza_ui_web reconnect with revoked cookie, GET/POST denied. F25.08: backup post-preflight ENOSPC and previous backup preservation. Execution pending.

- F25.09 consigli: dismissed preference survives refreshed provider snapshot. F25.12 ripresa_android: dual-link failure and USB recovery with exact payload and registry assertions. Execution pending.

- F25.13 `prove_launcher.py`: real synthetic process failure and fallback via launcher.main, profile export, original archive backup and second launch. F25.14 `prove_cornice_web.py`: synthetic Win32 monitor geometry/fullscreen placement round-trip and stale-target diagnostics. Execution pending; real installed Windows and physical DPI/monitor acceptance separate.

- F25.15: prove_diagnostica malformed timestamp diagnostic, missing log, duplicate handler and concurrent rotation/read. Q25.05: foto_web actual acknowledged CDP Tab traversal in settings; CI 51028784563 reached seven sections with no hidden/disabled focused controls. Seven-section inventory asserted, document focus restored; revalidation pending. Modal focus return, clipping and contrast remain open.

- Q25.05: foto_web rendered menu clipping/current language and modal focus-return diagnostics; opaque base-theme contrast assertions. Q25.06: prove_monitor_risorse real process idle/synthetic SHA256 CPU/RSS/I/O baseline. Not executed; bilingual, composited contrast and actual navigation/network measurements remain pending.

- Q25.05: rendered clipping assertion and solid ancestor composited contrast in foto_web; unsupported gradients/opacity reported. Q25.06: high-resolution SHA256 elapsed baseline. Q25.07: prove_monitor_risorse paced synthetic reader versus concurrent verified copy; real playback and bilingual/navigation scopes pending. CI pending.

- CI 51034279975 confirms Q25.05 Italian clipping/solid contrast and Q25.06/07 synthetic baselines; repeated settings navigation metrics added, pending CI. English and actual playback remain open.

- Q25.05 English label geometry stress fixture (not actual catalog switching), pending CI.

- Q25.05 actual catalog loader and bilingual settings rendering fixture, pending CI.

- Q25.07 generated browser clip decode baseline alone and concurrent memory copy, frame/drop/wait/stall counters; pending CI; actual concurrent disk/network streaming remains open.

- Q25.07 concurrent temporary disk copy worker during generated browser playback; SHA256 verified, pending CI.

- Q25.07 disk workload CI 51037993185 failed before fixture execution due to local import shadowing; corrected module imports, validation pending.

- Session 0 final documentary audit (not closure): CI 51039209728 at 3eb7f81, 7 successful jobs, Android/installer skipped. Desktop job 157583062235 Q25.07: 76 verified 16 MiB copies, 1275068416 bytes in 4.6824091 s; both video samples under disk workload, 36 frames each, zero dropped/stalled, one waiting each; second sample additionally 79691776 bytes memory copy. Synthetic cached/temp workload, no physical SSD/HDD or Jellyfin acceptance. F25.15 source reviewed: valid-after-malformed is diagnostic print only, not asserted; latest Windows logs do not establish execution. Preserve as explicit open defect and strengthen assertion with correction in assigned session; do not mark passed. All 22 groups initial coverage, not full acceptance. Q25.01 scoped inventory/validation or explicit documented deferral remains closure gate; reconcile active checkpoint and remaining session assignments before closure. No merge/release or gate changes.

- Session 0 Q25.01: required detail/recommendation controls now require minimum usable count, not just DOM presence; negative fixtures for disabled and partially covered detail controls. Existing catalog/filter and modal checks retained. Scoped inventory remains detail/catalog/recommendation/settings/modal, not exhaustive all UI. F25.15: malformed timestamp skipped per record (including timestamp conversion errors); strict assertion requires subsequent valid SQLite warning, existing redaction/rotation checks retained. Pending CI; verify actual diagnostic script execution and Q25.01 controls before closure. New Windows restore P0 remains tracked separately.
