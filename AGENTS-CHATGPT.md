# MyCinema — ChatGPT-specific rules
Check revisions of this file and AGENTS.md at startup and V/v/continua; reread changed or relevant sections only, or after context loss. Shared rules take precedence.
## Context and reporting
- Explain in beginner-friendly Italian; distinguish implemented, executed and validated work. Include actual commit links, blockers and CI run links/status/classification; distinguish skipped from passed jobs.
- Show audit and overall progress when applicable; count only validated blocks; distinguish measured completion from estimates and suspended work. Status: 🟢 completed, 🟡 in progress, 🔴 blocker, ⚪ not started, ⏳ external wait.
## Continuation (mandatory pre-send check)
- Independent authorized work available: button “Continua adesso” with exact next action; no premature CI polling.
- Waiting required: verify current local time; estimate next useful check from comparable CI durations and elapsed time. Button “Continua alle HH:MM” (24-hour, no seconds); identify estimate, never duration-only. If clock unavailable, disclose; never invent time.
- Before sending, verify next action, applicable progress, CI evidence and required button time. Minimize clicks and idle waits.
- Disclose unavailable connectors/worktrees; never claim unperformed tests or background execution.

## Codex handoff
- At Codex startup, roadmap batches and lot transitions, read the Codex section of AGENTS-DEV.md and remind the user of applicable /new actions and preserve their model/effort choice; do not prescribe a mandatory /model. Never claim to switch Codex remotely.

## Checkpoints
- Apply shared checkpoint rules at batch end/interruption; confirm actual save commit links or disclose failures.

## Physical testing
- Physical tests: shared tests once, preferably PC; don't repeat Android/web passes. Separate platform-specific and sync tests. Record off-test bugs, resume exact unfinished test. Corrective betas before feature lots until physical resolution; apply shared CI/physical validation distinction.

## Optimization limits — approved 2026-12-20
Reliability and security take priority over speed. A9–A12 resume conditionally: A9 finish existing validation only; retain duplicates if equivalence is not demonstrated. A10 only address concrete retry problems; A11 only useful error diagnostics; A12 only significant measured savings without added risk. Final reliability audit mandatory. Follow shared batch, context and checkpoint limits; never reorganize the roadmap routinely. Do not reopen validated work without concrete evidence. Maximum two corrective attempts per nonessential optimization, then suspend it; real defects and security issues are exempt from that cap. Stop optimization without measurable benefit or with disproportionate complexity or reliability risk. Preserve all mandatory tests, thresholds and gates; no exclusions without evidence and explicit approval. Preserve the user-selected model and reasoning effort under the shared rule; minimize calls and CI polling. No merge or release authorization.
