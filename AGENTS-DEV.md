# MyCinema — development agents (Codex and Claude)
Check revisions of AGENTS.md and this file at startup and V/v/continua; read changed or relevant sections only, or reread after context loss. Shared rules take precedence.
## Equivalent development role
- Both agents follow the same roadmap, authorized branches, implementation, testing, review, release and checkpoint requirements. No agent-specific shortcuts or ownership assumptions. Respect active assignments and independent-review requirements; reconcile handoffs before editing.
- Use available tools appropriate to the task; disclose unavailable capabilities and unverified results. Recover pending work before starting new work, without overwriting another agent's changes.
## Technical differences only
- Codex: follow the shared user-only model and reasoning selection rule. After high-consumption blocks, use /new when appropriate after checkpoint; preserve the user-selected model and effort. Never claim an unverified switch.
- Claude: follow the shared user-only model and reasoning selection rule; use equivalent session/context reset when appropriate after checkpoint, preserving the user's selection. Do not assume Codex commands or model names apply.
