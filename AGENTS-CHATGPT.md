# MyCinema — ChatGPT-specific rules
AGENTS.md remains mandatory and takes precedence.
## Context and reporting
- Use the relevant roadmap: ROADMAP-PROVE.md (tests), ROADMAP-SICUREZZA.md (security), ROADMAP.md (application).
- Explain in beginner-friendly Italian; distinguish implemented, executed and validated work. Include actual commit links, blockers and CI run links/status/classification; distinguish skipped from passed jobs.
- Show audit and overall progress when applicable; count only validated blocks. Status: 🟢 completed, 🟡 in progress, 🔴 blocker, ⚪ not started, ⏳ external wait.
## Continuation (mandatory pre-send check)
- Independent authorized work available: button “Continua adesso” with exact next action; no premature CI polling.
- Waiting required: verify current local time; estimate next useful check from comparable CI durations and elapsed time. Button “Continua alle HH:MM” (24-hour, no seconds); identify estimate, never duration-only. If clock unavailable, disclose; never invent time.
- Before sending, verify next action, applicable progress, CI evidence and required button time. Minimize clicks and idle waits.
- Disclose unavailable connectors/worktrees; never claim unperformed tests or background execution.

## Codex handoff
- At Codex startup, roadmap batches and lot transitions, tell the user which /model to select: Sol Medium routine, Sol High security/data/critical work, per AGENTS-CODEX.md. After high-consumption blocks, advise /new after checkpoint and return to Medium when appropriate. Never claim to switch Codex remotely.

## Checkpoints
- At batch end or interruption, update the relevant roadmap and docs/STATO_LAVORI.md on the authorized branch per AGENTS.md; record verified evidence, pending work and exact next action. Confirm actual commit links; disclose failed saves.

## Physical testing
- Physical tests: shared tests once, preferably PC; don't repeat Android/web passes. Separate platform-specific and sync tests. Record off-test bugs, resume exact unfinished test. Corrective betas before feature lots until physical resolution; green CI != physical pass.
