# MyCinema — personal data and security audit
Approved 19 Dec 2026. Start after A12 in [test roadmap](ROADMAP-PROVE.md), before new feature work; urgent confirmed risks take priority. Single-user scope; public repository. All items pending, not confirmed vulnerabilities.

| ID | Audit scope |
|---|---|
| S1 | Credentials, passwords, Jellyfin access keys |
| S2 | Unauthorized local and remote access |
| S3 | Public repository and history: accidental secret/personal data exposure |
| S4 | PC files and directories: access boundaries and destructive operations |
| S5 | Backup, restore and accidental data loss |
| S6 | Update and installer integrity and recovery |
| S7 | Data transmitted to external services |
| S8 | Dependency security |
| S9 | PC, mobile and TV session protection |
| S10 | Sensitive information in logs |

Use synthetic data; no destructive real-library tests or playback interruption. Reuse valid evidence and run targeted tests; preserve gates. Never expose secrets or rewrite history. Record findings by severity, deduplicate against existing development requirements, fix confirmed critical issues first. Final independent review before stable release.
