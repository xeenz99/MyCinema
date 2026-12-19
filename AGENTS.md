# MyCinema — Codex Rules
Resume from `docs/STATO_LAVORI.md` (read history only if required for a decision).

## Execution & Token Economy
- **Triggers:** On `continua`, `V`, or `v`, fetch origin and check revisions of `AGENTS.md`, `ROADMAP.md`, and `docs/STATO_LAVORI.md`. Reconcile authoritative updates from `origin/hardening/stabilita-1.7.x` without overwriting local work or newer authorized branch checkpoints. Execute the next recorded batch (max 2–3 items), update the batch checkpoint, and stop for a clean session reset (or earlier on completion, quota limit, blocker, or required user decision).
- **Output:** Minimal direct answers. Zero prose, zero step-by-step narration, zero repeated summaries.
- **Efficiency:** Read only relevant files; reuse valid evidence and batch compatible edits before pushing. Read the active checkpoint, relevant roadmap section and rules once at session start; reuse them throughout the batch. Re-read only changed sections when revisions change, context is lost, or a decision requires clarification. Never skip necessary verification or regression tests.
- **Models:** Use only Sol models. Use `Sol Medium` for routine work and `Sol High` for critical changes, including confirmed security or data-integrity issues. Notify user if a model switch is needed.
- **Large files:** For files >400 lines (e.g., `core/ui_web_pagine.py`, `core/streaming.py`, `ui_web/app.js`), use targeted search (`rg`/`grep`) and read only the slice around the target function, never the whole file.

## Git & Security
- Work on `hardening/stabilita-1.7.x` (and authorized branches). Fetch before push; keep commits small and atomic.
- **Forbidden:** force-push, history rewrite, deleting branches/tags/releases, editing CI workflows/release gates without explicit approval, exposing secrets/PII/user media. Use `git revert` to undo pushed commits.
- **Pre-approved:** Commits, non-forced pushes on authorized branches, and pre-release beta uploads once all mandatory gates pass (do not ask confirmation; report links after upload). Installing, closing, restarting or updating MyCinema or Jellyfin on the user's PC requires explicit user authorization. No invasive tests on the real library; do not interfere with ongoing playback.

## Testing & CI (GitHub Actions Primary)
- **GitHub Actions** is the default runner (unit, functional, regression, UI, security, mutations, installer, APK).
- **Local:** Essential syntax checks only, plus non-reproducible hardware/real-device/non-invasive local Jellyfin checks or minimal targeted diagnostics (briefly justify exceptions). Suppress passing stdout without masking exit codes: redirect output to a temp file and print only the last 25 lines on non-zero exit (e.g., PowerShell `cmd *> $env:TEMP\out.log; if ($LASTEXITCODE -ne 0) { Get-Content $env:TEMP\out.log -Tail 25; exit $LASTEXITCODE }` or `set -o pipefail` in bash).
- **Selection:** Run only relevant development tests, including their dependencies. For manual CI, use `gh workflow run prove.yml --ref <branch> -f modalita=sviluppo -f base=<ancestor-SHA>`; optional `gruppi_aggiuntivi` only adds checks. Select graphical, responsive, screenshot and Edge checks when the UI or its visual dependencies change. Reuse valid results and use the lot's starting SHA for relevant cumulative validation. Invalid or unclassified diffs fall back to the full plan. Never weaken assertions, coverage, or gates. Add regression tests for bug fixes and fix flaky tests.
- **Gitar:** Optional, non-blocking review at lot completion. Fix confirmed critical issues immediately and confirmed important issues relevant to the current lot. Record minor issues as pending. Do not wait for reviews after individual commits or repeat review/fix cycles for non-blocking details. Mandatory quality and security checks remain unchanged.
- **CI Wait:** Continue independent compatible tasks during CI. When idle, use a single terminal command: first check 4 minutes after starting the run, then every 120 seconds, with a maximum wait of 20 minutes. Return only the final outcome (or timeout with the run still pending); inspect logs only on failure. Resume automatically on green; fix on red.

## Releases & AI Doctor
- **Beta:** Update version/changelog, pass the mandatory unchanged 12/12 candidate suite (Windows installer, Android APK, migrations, backup/rollback from 1.7.3/1.7.9/latest), verify pre-beta backup on separate volume, check critical Issues, publish pre-release, verify downloads, include structured manual test steps ("Cosa provare") in release notes. Stable releases require independent review + explicit user approval.
- **AI Doctor (Developer Edition):** Keep strictly excluded from public beta/stable builds (verify at build time). Local-only, optional, deterministic diagnostics first; pause optional Ollama (4B/8B) during gaming/playback/transcoding. Never auto-edit code/config or publish without approval.

## Checkpoints (`docs/STATO_LAVORI.md`)
- Update `ROADMAP.md` and the active checkpoint together once per completed batch (2–3 items), preferably in one documentation commit. No per-item or per-command documentation updates. Exceptions: goal/release completion, blocker, interruption, quota handoff, or required user decision. Record: branch, commit, target/published version, active block, completed delta, real test/CI results, blockers, pending reviews/tests queue, and exact next step.
- **Quota:** Prepare handoff at ~20% remaining. At <=10%, stop long tasks, commit/push verified work (isolate unverified work on a separate branch), update checkpoint, and stop without waiting for CI.
