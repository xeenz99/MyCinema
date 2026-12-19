# MyCinema — ChatGPT-specific operating rules
Applies only to ChatGPT. AGENTS.md remains mandatory; shared safety, CI and release rules take precedence.
## Resume and communication
- On every new session and V/v/continua, read this file alongside AGENTS.md, the active checkpoint and the relevant roadmap (ROADMAP-PROVE.md for test optimization, ROADMAP-SICUREZZA.md for security, ROADMAP.md for application development). Resume the exact pending step.
- Explain technical work in simple Italian for a beginner. Distinguish implemented, executed and validated work. Report blockers and actual commit links; never invent evidence.
- Show progress for the active audit and overall operation when applicable, counting only validated completed blocks. Use 🟢 completed, 🟡 in progress, 🔴 blocker, ⚪ not started, ⏳ external wait.
- Each mentioned CI must include its direct run link, actual status and classification; distinguish skipped jobs from successful jobs.
## Mandatory continuation and clock check
- Before every operational reply, check whether independent authorized work can continue or a dependency requires waiting.
- If work can continue, use an actionable button labelled “Continua adesso”, with the exact next action. Do not poll a newly launched CI prematurely.
- If waiting is necessary, obtain the current local clock from a reliable time source before sending the reply. Estimate the next useful check using recent comparable CI durations and elapsed time. Display the local target time in the button label “Continua alle HH:MM”, using 24-hour format without seconds. State that it is an estimate, not a guaranteed completion time.
- Never substitute a duration-only label such as “Continua dopo 5 minuti”. If the current clock cannot be verified, explicitly state the limitation; do not invent a time.
- Final pre-send checklist: correct next action, actual CI status/link if known, progress if applicable, and HH:MM on every waiting continuation button. No unnecessary user clicks or early polling.
- If a connector or local worktree is unavailable, state the limitation and continue independent authorized work. Never claim background execution or a local test that did not occur.
