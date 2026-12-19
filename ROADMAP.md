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
### Continuous test improvement (cross-cutting)
Approved method; gradual technical rollout pending validation. Integrate useful Copilot recovery diagnostics after verification into existing test-quality work (P2.06 responsive); no new feature lot/duplication. Preserve failure payloads, distinguish app/test/infrastructure, isolate, add effective regressions, reuse valid evidence. No reduced thresholds/measurements/gates or unsupported intermittent-fix claims. Rules in AGENTS.md.
Optimization branch: AST and module-reference shadow reports implemented. Audit backlog (before exclusions): A1 cross-module symbols (absolute/relative imports and qualified references implemented in shadow mode; CI validated; broad modules for missing snapshots/global changes; package-init, reexports, dynamic and scope ambiguity deferred to A3); A2 class methods (direct methods, same-module qualified callers, local named inheritance and class structural evidence implemented; CI validated ([50526260990](https://github.com/xeenz99/MyCinema/actions/runs/50526260990), 7/7 blocking development; APK/installer skipped); imported callers, cross-module inheritance, instance dispatch and nested classes remain A3 ambiguity work); A3 aliases, lexical scope, callbacks and dynamic ambiguity (sibling scopes isolated; nested scopes, rebinding, callbacks, dynamic ambiguity, package/reexport evidence and direct imported inheritance implemented in shadow; final ambiguity regression validated (CI 50539528043)); A4 batch Git reads, shared AST cache, bounded diagnostic execution, exception isolation and timing (completed in shadow mode: real Git/cache, timeout, ambiguity and descendant termination validated on Windows and user-run Ubuntu WSL2 (Python 3.14.4, 52 tests OK in 5.879s; exact checkout SHA not visible in screenshot); cleanup failure regression CI 50540321353 passed; follow-up: locate and fix non-blocking invalid escape SyntaxWarning at parsed source line 778); A5 JS/CSS page/component analysis; A6 real Git snapshot integration tests; A7 mutation tests (investigate surviving non-equivalent mutations, strengthen regressions, rerun mutations and verify clean baseline before closure); A8 comparative coverage and timing validation. Preserve original selector and full gate. No savings claimed. A9 deduplication; A10 targeted retry; A11 structured diagnostics; A12 parallelism. Review checkpoints: targeted A1–A4 audit during A4, after A6 (midpoint audit), A8 (technical validation), and A12 (final audit); correct findings before proceeding. Require measured wall-clock and cumulative job duration, selector overhead, mutation detection and comparative coverage before enabling exclusions.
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
