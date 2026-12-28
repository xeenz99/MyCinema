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

## Beta 38 review (27 Dec 2026)
Owner approved stability, file integrity and application security. S7 remaining: image proxy checked the initial catalogue URL only, while automatic redirects could leave that boundary; the downloader itself accepted arbitrary HTTP URLs. Correct the allowlist at the downloader and each intermediate redirect, reject embedded credentials and HTTPS downgrade, and retain valid catalogue redirects. S4 cache integrity: concurrent requests shared the same .part file; each request now owns a unique temporary file until atomic publication, retaining existing HD compression policy. All three new synthetic tests passed [CI 52163370057](https://github.com/xeenz99/MyCinema/actions/runs/52163370057); two existing lifecycle fixtures failed on the old transport and now-disallowed host, corrected with original assertions retained; corrective [CI 52165623504](https://github.com/xeenz99/MyCinema/actions/runs/52165623504) green. No confirmed disclosure, no live external exploit tested. Continue S7 credential/API and other remote-provider review, then S8 dependency audit and remaining file/session/recovery checks.
- S1/S5: subtitle account saving fell back to plaintext on DPAPI failure; reject before any settings write, preserve old account and current token on encryption/write failure, commit all three account fields together under existing lock, reject unreadable saved password without a replacement. Preserve legacy read compatibility for re-saving; historical backups not removed. Added credential and UI action regressions; CI 52165623504 green.
- S7/S1: TMDB and OpenSubtitles automatic redirects could carry current credentials to other destinations. Require approved HTTPS initial host and same effective host on redirects; validate OpenSubtitles login-provided API host before changing the session (API and VIP hosts). Do not surface remote error response bodies; bounded read for existing quota detection. TMDB preserves fallback and does not retry explicit denied targets. Synthetic real redirect transport tests, login host validation and redaction, existing retry/VIP fixture updated. Corrective parent CI and [CI 52166168706](https://github.com/xeenz99/MyCinema/actions/runs/52166168706) green. Public download URL remains separate and without API credentials; further network review pending. No evidence of actual disclosure.
- S7/S4/S5: subtitle downloads validate HTTPS provider domains at each hop and send no API/account headers; live external CDN compatibility remains unverified. Download and alignment share unique temporary files, flushed before publication; preserve first backup and refuse stale file identities, exclusive new file creation. Synthetic redirect, stale work and disk failure regressions passed [CI 52169454022](https://github.com/xeenz99/MyCinema/actions/runs/52169454022), but three existing alignment checks failed in the Windows path versus descriptor identity comparison. Corrected with like-for-like path and native handle ID checks, separate regression; corrective CI pending. Final identity check is not a guarantee against simultaneous external replacement of existing files.
- S10: diagnostic redaction now includes media URL ticket `b`, session fields, ntfy URLs and generated topics, and multiline credential values. Logging write/rotation errors no longer emit unformatted message or arguments through the standard stderr fallback; use generic failure notice. New synthetic positive and failure-path tests pending CI. Does not sanitize historical logs or guarantee redaction of arbitrary unlabelled secrets.

- B38.1/S7: Windows/source update package downloader now validates every HTTPS redirect against separate GitHub release asset and source archive host allowlists. Initial repository/tag validation and installer SHA-256 checks unchanged. Synthetic urllib route regression passed in isolation; full CI and live CDN compatibility pending. GitHub metadata redirect audit remains pending.

- B38.1/S7 GitHub release metadata follows only same-host HTTPS redirects via existing API transport. Denied destinations produce the existing translated check failure, preserve prior good cache and retry interval. Actual synthetic multi-hop regression and all six isolated cache/limit tests passed. Full CI pending; no live service acceptance.

- B38.1 metadata CI 52301410110: all six limit/redirect tests and security job passed; Windows failed on stale transport mock in backup release preference test. Corrected fixture, preserved assertions and verified host/timeout in isolated actual-method test; corrective CI pending. No weakening of transport protection.

- B38.1/S7: metadata corrective [CI 52304785532](https://github.com/xeenz99/MyCinema/actions/runs/52304785532) green. TVmaze search and details now use validated same-host HTTPS redirects; cached data retained on failure. Local simulator guard-aware adaptation and actual urllib redirect regression passed three isolated tests, full CI pending; no live provider acceptance.
- B38.1/S7: ntfy publish and reply polling use validated HTTPS and reject all redirects before the next connection, including same-host routes. Existing other providers' redirect policy unchanged. Eight isolated notification/guard tests and two real-loopback fixture tests passed; full CI and live ntfy acceptance pending.
- P0 B38.2c: protect already acknowledged resume points against PC rollback with independent server and paired-client recovery copies, authenticated scoped reconciliation and conservative conflict handling. Never treat restored progress as proof of watching or deletion permission; preserve resets and newer progress. TV malformed ACK retention implemented, isolated regression passed, full CI pending; durable recovery protocol still pending.
- P0 B38.2c: TV acknowledgement regression validated by CI 52311487313. Scoped revisioned resume snapshot engine now rejects divergent, foreign, corrupt and stale snapshots; complete state preserves reset and Home metadata, without replaying progress. Three isolated filesystem tests passed; live registry/client integration and full CI pending.
- P0 B38.2c: recovery-engine CI 52314953548 green. PC registry now supports independently persisted versioned snapshots and restores newer verified state before mutation; no automatic recovery of ambiguous unversioned history. Configuration uses existing backup directory and locally hashed Windows installation/data-root scope, not transmitted; no physical separation verification on player path. Five isolated tests passed; full CI, backup-outage user feedback, offline retry and clients pending.
