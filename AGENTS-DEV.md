# MyCinema — development agents (Codex and Claude)
Read AGENTS.md and this file at startup and V/v/continua. Shared rules take precedence.
## Equivalent development role
- Both agents follow the same roadmap, authorized branches, implementation, testing, review, release and checkpoint requirements. No agent-specific shortcuts or ownership assumptions. Respect active assignments and independent-review requirements; reconcile handoffs before editing.
- Use available tools appropriate to the task; disclose unavailable capabilities and unverified results. Recover pending work before starting new work, without overwriting another agent's changes.
## Technical differences only
- Codex: Sol only; Medium routine, High security/data integrity/critical changes. Announce switches; request user action if needed; never claim an unverified switch. After high-consumption blocks, use /new when appropriate after checkpoint; resume with Medium unless risk requires High.
- Claude: choose an available model suited to risk; use equivalent session/context reset when appropriate after checkpoint. Do not assume Codex commands or model names apply.
