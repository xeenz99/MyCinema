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

## Beta 30 review (24 Dec 2026)
Fixed, with tests in `prove/prove_protezioni.py`:
- S4 high: `/img?u=` accepted any URL, so an already connected device could read any file of the PC (also in beta 29). Now only the two catalogues' image hosts.
- S4 high: an unreadable "keep" list counted as empty, so automatic cleanup could remove protected movies. Cleanup now stops; the previous good copy is used elsewhere.
- S2 medium: request bodies had no size limit, also before login.
- S5: sleep bookmarks, watch list and resume points no longer overwritten when damaged; audio conversion checked (length, tracks, file unchanged, free space) before replacing the original; downloaded subtitles validated, existing one kept as `.bak`; undo of the reorganisation cannot leave the library.
Checked, already sound: deletions and Raccolta moves (file identity re-checked), watched history and settings recovery, update installer SHA-256, session and origin checks, no secrets in the current log calls or in the history search.
Not covered yet: S7, S8.
