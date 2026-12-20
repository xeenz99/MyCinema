# MyCinema — roadmap to 1.8.0
Approved 19 Dec 2026. Rules: [AGENTS.md](AGENTS.md). Actual status/branch/next step: [active checkpoint](docs/STATO_LAVORI.md) on latest authorized branch. This index does not replace [full requirements and history](ROADMAP-DETTAGLI-19-12-2026.md). Search relevant IDs in details/checkpoint; don't read all history. Current assignments supersede old numbering.
## Approved plan
| Version | Lot | Scope |
|---|---|---|
| beta.21 — released | beta.20 fixes | BUG-20.01–08; no new features/multiprofile. Preserve P1.02/P1.13, P2.04/P2.05 regressions and positive findings. |
| beta.22 | beta.21 fixes | All items below plus confirmed issues from remaining physical tests; no new features. |
| beta.23 | Player/desktop/mobile/sync | P2.08 PC selection/drag, P2.09 Windows PiP/WebView2 fallback, P4.05 PC player consistency; complete PC P1.02/P1.13/P2.04 checks. P2.02 iPhone fullscreen, P2.03 language, P2.06 UI 390px, P2.12 Safari, P2.14 Android menu, P1.08 WebView, P1.07 general remote access/web sessions. Mobile accessibility, single-user sync. |
| beta.24 | Home 2.0 | Approved design; preserve Continue Watching, next episode, scroll, focus, accessibility, P2.05 regressions. |
| beta.25 | Calendar/series | P2.10 latency, P2.11 mobile calendar, P4.04 series status; preserve P2.07 published episode count and TMDB registry integrity. |
| beta.26 | Backup/restart/update/TV | P2.13 backup-end flash, P5.05 restart, P1.09 package integrity, P1.10 update recovery, P2.01 TV diagnostics, P2.16 TV descriptions; preserve migrations, rollback, backup. |
| beta.27 | Single-user stabilization | Remaining P1.01, P1.03, P1.11, P1.12, P1.14–16, P2.07; essential accessibility, guided setup/pairing after remote access protections; cumulative single-user/data protection validation. |
| beta.28 | Multiprofile | P1.04–06, profile/device-specific P1.07: inactive profiles, account identity, isolated sessions, simultaneous use, revocation, separate backup/restore; preserve general protections. |
| beta.29 | General stabilization | Cumulative review/test of remaining 1.8.0 risks/requirements: multiprofile, performance, accessibility, security, updates. |
| 1.8.0 stable | Final review | Independent review, trial period, full gates, explicit user approval. |
## Physical-test priority
Corrective betas before feature lots; later numbering provisional, no new features until physical resolution. Finish current physical tests before final candidate scope. Security, authentication, package integrity, data isolation, history, credentials and backup take priority in every lot. Gates/testing per AGENTS.md.
## Beta.22 — issue index
| ID | Goal |
|---|---|
| BUG-21.01 | Single seek/drag, Play/Pause, session and Retry; high priority |
| BUG-21.02/P2.15 | Back above poster; all mobile filters/buttons |
| BUG-21.03 | Nuovo badge aligned with rating; search unchanged |
| BUG-21.04 | Compact Da recuperare cards, expandable plot/providers |
| BUG-21.05 | Consigliati posters 2:3, no distortion |
| BUG-21.06 | Compact seasons; background independent of content height |
| BUG-21.07 | Star/rating/metadata alignment |
| BUG-21.08 | Intermittent Android page/filter freeze; high priority |
| BUG-21.09 | Android PiP media notifications |
| BUG-20.04/P2.05 | Episode-list flash on Visto toggle/season change |
| BUG-21.10 | PC fullscreen border; double-click only if already intended |
| BUG-20.07/08 | Raccolta: independent acquisition, safe adaptive transfer, metadata recognition, refresh; high priority |
[Full beta.22 evidence, acceptance criteria and regressions](ROADMAP-DETTAGLI-19-12-2026.md#regola-permanente-di-priorità-del-collaudo-19122026). Implementation status in operational branch checkpoint; index != completion.

### Beta.22 — resumed development sessions (20 Dec)
- Session 1 (reconciliation): isolated `chatgpt/beta22-riconciliazione` from main `ac310ea`; recover Codex `af06e56` and descendant Antigravity `aa4e06b` content without changing original branches. Candidate [eefd82b](https://github.com/xeenz99/MyCinema/commit/eefd82b2d0ff732b44b3aeedac70bc08dc5353b7) includes existing BUG-21.02–07, BUG-20.04/P2.05, BUG-21.10 and matching regressions; no duplicate implementation. Retain the audited 41 captures, two player checks, exact 30 measures per viewport (including synthetic long series), main deadlines, profile cleanup and sanitized diagnostics. Targeted cloud diagnostics: 69 tests discovered, 65 passed, 4 skipped (2 browser, 2 Win32); Mandatory [CI 50588752598](https://github.com/xeenz99/MyCinema/actions/runs/50588752598) passed on `eefd82b2d0ff732b44b3aeedac70bc08dc5353b7` in 4m58s: targeted development (7 jobs passed, Android/installer skipped). Windows 156097910362: 438 discovered tests, OK with 3 skipped, dedicated scripts also passed; all 14 aggregate tests and expanded iframe regression OK. All four cloud-skipped browser/Win32 regressions explicitly passed on CI. Responsive 156097910363/156097910415: 30/30 OK each, including synthetic series. Screenshots 156097910351: both players and genre page `True []`. Results 156099100705: 60 measures, 41 screenshots, 2 player screenshots; report uploaded. Only docs changed since tested code. Session 1 closed; no merge or release, prior responsive intermittency not proven resolved. Next session 2 on candidate branch only on user direction, recommend Sol Medium; preserve pending physical checks.
- Session 2 (graphics technical acceptance): user selected Sol Medium. Reused the existing green [mandatory CI 50588752598](https://github.com/xeenz99/MyCinema/actions/runs/50588752598), because candidate code is unchanged (`eefd82b`; only documentation commits since CI). Reviewed eight bug-specific checks against actual logs: BUG-21.02–07, BUG-20.04/P2.05 and BUG-21.10 all have passing targeted automated coverage. No new code/CI needed. Desktop video double-click is not a fullscreen gesture in main or candidate (title-bar double-click maximizes; touch double-tap seeks); do not add a new feature in corrective beta.22. Real-device acceptance remains pending until user authorizes testing candidate: group scenarios in checkpoint; do not repeat already passed beta.21 physical tests except affected behavior required for regression. Next session 3: BUG-21.08 Android intermittent page/filter freeze and BUG-21.09 Android PiP notifications; same recommended Sol Medium, no autonomous switch. No merge/release.
- Session 3 (Android, user selected Sol Medium): BUG-21.08 mitigates reproducible web failure paths with a 30s deadline on navigation/monitoring GETs only, one status poll at a time, and stale list/genre render/retry guards; writes unchanged, intermittent Samsung root cause not confirmed. BUG-21.09 implements an Android MediaSession and MediaStyle notification only during active PiP, distinct Play/Pause callbacks and release on leave/stop/close/navigation; no new background service, permission or title disclosure. Regressions execute real JS for aborted headers/body, no write interruption, stale success/error/timer, poll recovery and idempotent play/pause; bridge regression extended. Cloud isolated 55 tests discovered, 53 passed, 2 browser skipped; Android SDK absent. Corrections [ff58ed8](https://github.com/xeenz99/MyCinema/commit/ff58ed8a5d783916f86f93c0020c8c65261c5bcb); mandatory [CI 50590456861](https://github.com/xeenz99/MyCinema/actions/runs/50590456861): Windows 763 discovered, 759 passed/3 skipped/1 fixture failure (missing simulated Android bridge in episode-transition test); new session-3 regressions passed. Corrected only the fixture, preserving existing assertions and checking player-close signal before removal; local 1/1 episode-transition and 19/21 player session (2 browser skips) passed. Fixture fix [a062cab](https://github.com/xeenz99/MyCinema/commit/a062cabf7f7938d48865602178c7db8ad457c710); mandatory [CI 50590846373](https://github.com/xeenz99/MyCinema/actions/runs/50590846373) passed (3 jobs passed, 4 skipped by scope). Separate [APK CI 50616743201](https://github.com/xeenz99/MyCinema/actions/runs/50616743201) manually dispatched by user from Termux on `cff6b8c`, passed compilation, signing and artifact upload. Only documentation differs from tested code `a062cab`. Session 3 technical validation closed; physical S24 acceptance remains pending (network slowdown/recovery, filter switching, PiP notification Play/Pause and cleanup). Next session 4 BUG-21.01, recommend Sol High subject to user selection. No merge or release.
- Session 4 (player, user selected Sol High): BUG-21.01 fixes confirmed client-side paths: single/direct/keyboard seek and skip commands now use the same converted-stream buffer check as drag release; direct streams and buffered seeks retain native seeking, intermediate drag positions remain previews. Retry retains the requested seek destination (separate from the confirmed progress snapshot sent on close), including before first playback; late pause/playing events cannot overwrite current Play/Pause intent. Pending native seek clears on completion/flow detach. Three focused regressions failed on the previous source and passed with the correction; isolated player/session and episode transition: 23 discovered, 21 passed, 2 skipped (Chromium absent), JS syntax passed. Mandatory CI and physical Samsung S24 single tap/drag, Play/Pause, rapid seeks and Retry still pending; intermittent device root cause not confirmed. No new native change, workflow/gate change, merge or release.
- Proposed following sessions (model suggestions, user selects effort/model; checkpoint before each switch): 2 graphics/validation (Sol Medium); 3 Android freezes/PiP notifications (Sol Medium); 4 player seek/Play/Pause/session retry (Sol High); 5 Raccolta acquisition/transfer (Sol High); 6 documentation/release notes (Luna Medium); 7 final review, backup, full release gate and authorized publication (Sol High). Physical beta.21 collaudo resumed on user instruction; no new feature scope. Security S1–S10 remains separately paused by user decision.

## Separate technical roadmaps
- [Test optimization A1–A12](ROADMAP-PROVE.md) — current technical operation.
- [Security and personal data S1–S10](ROADMAP-SICUREZZA.md) — after A12, before new features; urgent confirmed risks take priority.
Read only the roadmap relevant to the active task.
### Provisional beta.23 sessions (approved 19 Dec)
| Session | Scope | Codex model |
|---|---|---|
| 1 | P2.08, P2.09, P4.05, PC player checks | Sol Medium; High for complex PiP |
| 2 | P2.02, P2.12, P2.03 iPhone/Safari/language | Sol Medium |
| 3 | P2.06, P2.14 mobile UI/menu | Sol Medium |
| 4 | P1.08, general P1.07 WebView/remote access/sessions | Sol High |
| Final | Backup, full 12/12 gate, security, packages, release | Sol High |
Check existing code/tests/physical findings first; reuse valid work. No new lots without authorization.
## On-demand references
- [Beta.20 physical tests and beta.21 sessions](ROADMAP-DETTAGLI-19-12-2026.md#collaudo-beta20--1010-prove-eseguite-7-superate-2-parziali-1-fallita).
- [P1/P2/P4/P5 inventory, status, original tests](ROADMAP-DETTAGLI-19-12-2026.md#storico-operazione-beta20--34-interventi-originali-13-nel-perimetro-beta20-19122026).
- [P2.16 TV descriptions](ROADMAP-DETTAGLI-19-12-2026.md#p216--descrizioni-episodi-jellyfin-leggibili-su-tv-intervento-aggiuntivo).
- [Stable requirements/user decisions](ROADMAP-DETTAGLI-19-12-2026.md#necessario-per-la-180-stabile), including guided setup, multiprofile, simultaneous playback.
- [Validated development test selection](ROADMAP-DETTAGLI-19-12-2026.md#selezione-delle-prove-di-sviluppo---completata-18122026).
- [History through beta.19](docs/archivio/ROADMAP-fino-a-beta19.md).
