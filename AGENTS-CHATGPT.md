# MyCinema — ChatGPT-specific rules
Check revisions of this file and AGENTS.md at startup and V/v/continua; reread changed or relevant sections only, or after context loss. Shared rules take precedence.
## Context and reporting
- Explain in beginner-friendly Italian; distinguish implemented, executed and validated work. Include actual commit links, blockers and CI run links/status/classification (use «Controllo obbligatorio» for mandatory checks); distinguish skipped from passed jobs.
- Show audit and overall progress when applicable; count only validated blocks; distinguish measured completion from estimates and suspended work. Status: 🟢 completed, 🟡 in progress, 🔴 blocker, ⚪ not started, ⏳ external wait, ⏸️ suspended.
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

## Optimization limits
Apply the shared optimization limits in AGENTS.md.
