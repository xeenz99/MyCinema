# MyCinema — roadmap to 1.8.0
Open work only. Rules: [AGENTS.md](AGENTS.md). Current status and next step: [checkpoint](docs/STATO_LAVORI.md). Rewritten after the 23 Dec 2026 audit: closed findings, CI evidence and superseded plans up to beta.26 are in the [previous version](https://github.com/xeenz99/MyCinema/blob/c8295f8/ROADMAP.md); original requirements in [the details](ROADMAP-DETTAGLI-19-12-2026.md). Search them by ID, don't read them in full.

Separate roadmaps: [tests](ROADMAP-PROVE.md), [security and personal data S1–S10](ROADMAP-SICUREZZA.md), [compliance inventory](docs/CONFORMITA.md).

## Plan
| Version | Scope | State |
|---|---|---|
| beta.21–26 | Corrections, Home 2.0, calendar and series, backup, one interface, player picture | Released; physical checks below |
| beta.27 | Single-user stabilization | Published 23 Dec 2026, physical checks open |
| beta.29 | One release with beta.28 (never published): player controls and resume on the PC, native Android app ([notes](docs/APP_ANDROID.md)), Samsung TV app as a test version ([notes](docs/APP_TV.md)) | Complete on the branch (23 Dec), final run and owner check pending |
| After it, number to confirm | Multiprofile: P1.04–06, device part of P1.07; inactive profiles, account identity, isolated sessions, simultaneous use, revocation, separate backup/restore | Planned |
| After it, number to confirm | General stabilization: remaining 1.8.0 risks, performance, accessibility, security, updates | Planned |
| 1.8.0 stable | Independent review, trial period, full gates, legal review, explicit owner approval | Planned |
| After stable | Linux, then macOS feasibility; version is an owner decision | Idea |

Physical findings come before new features. Security, authentication, package integrity, data isolation, history, credentials and backup take priority in every lot. No merge, tag or release without the owner.

## Beta.27
Order set by the owner (23 Dec): application audit, [test audit](docs/AUDIT_PROVE_BETA27.md), stronger tests on the beta.26 code, then corrections. Done for A–D: every defect that could be reproduced was reported by the tests on the old code and passes on the new one. Physical check open.
### A. Physical check of beta.26 on the owner PC (23 Dec)
- CK27.01 (owner request) One movie kept in two or more files shows one card everywhere: Home, Film, search, collections, counts, phone. The movie page says "identical files" only after comparing the content, otherwise lists the differences; the owner picks which one stays, the other goes to the recoverable quarantine. Never automatic deletion. Join by TMDB ID, never by title alone; watched mark and resume point belong to the movie.
- CK27.02 Calendar says "you have all released episodes" while it only looks at the last 30 days. The text must be true and older missing episodes must be visible.
- CK27.03 Movies no longer on the PC can miss genres (Iron Man 2008, The Avengers): genre filters count 13 of 15.
- CK27.04 Settings, Backup: "Separate disk detected" sits outside its card and arrives late, moving the page.
- CK27.05 A late answer replaces the page opened meanwhile. Seen as "menu Altro does nothing": the TV page opened, then a slow Settings reply covered it. The audit found the same missing check in To catch up, Recommended, Statistics, File check, Name preview, Person and Settings. Also: any background job that ends rebuilds Settings, and the title of a page that finishes loading takes the focus and closes the open menu.
- CK27.06 Collection finishes an interrupted transfer before re-examining pending files: after an update the old reasons stay on screen for minutes without saying so.
- CK27.07 Moving a movie to quarantine leaves its .nfo beside the library.
- CK27.05-menu, CK27.05-percorsi: the same defect seen as a menu that closes by itself and as random walks ending on the wrong page.
- CK27.08 Film, Series and Anime opened while the library is being read never leave the waiting message.
- CK27.09 (test audit) Switching movie cleanup from "next day" to "immediately" does not reconsider movies already watched. Explains the owner report of 22 Dec: the first movie was removed only after finishing the second one.
- CK27.10 (test audit) Automatic cleanup skipped because the library, an identification or a move is busy is not tried again by itself.
- CK27.11 (test audit) A window command queued while the window is being replaced reaches the new window. Low impact.
- Confirmed working: CK26.05 (Dan Da Dan S02E01–12 filed as S01E13–24, Solo Leveling 25 of 25, no pending files).

### B. First start (setup and texts done; clean-Windows acceptance open)
- CK27.B1 Without a library folder Home shows "Reading the library…" forever: guided setup instead (folder, TMDB key, Jellyfin, optional Collection, phone), usable without developer tools.
- Shipped text still names the owner's phone (`streaming.body.phone_backup`): make it generic, and audit defaults for owner-specific paths, addresses and devices.
- Fresh-user acceptance on a clean Windows with a test Jellyfin and synthetic credentials: physical, recorded apart from CI.

### C. Essential accessibility (done; screen reader check open)
- Main paths usable by keyboard and screen reader: skip to content, focus kept inside dialogs and returned on close, first start included.

### D. Cleanup from the audit (23 Dec)
- Done: unused functions, texts and one import removed; time limit on `powercfg /change`.
- `migra_credenziali_legacy` has tests but no caller since `5d2d5c0`: old installations keep the Jellyfin token in the plain settings file. Decide when to run it (touches credentials: owner approval).

### E. Already implemented, physical checks only
P1.01, P1.03, P1.11, P1.12, P1.14–16, P2.07 (history, resume, unwatched marks, series identity, published episode count).

## Native apps (owner request, 23 Dec)
Moved out of beta.27 when the owner closed it. One at a time, Android first.
- **Android** ([assessment and lots](docs/APP_ANDROID.md)): native screens (Home, lists, title page, search, calendar, settings), native player and downloads instead of the web page shown inside the APK. Complete on the branch, to be checked on the owner phone. Later: picture formats and sharpness of the PC player, native views in the statistics.
- **Samsung TV (Tizen), first version in beta.29:** used instead of the Jellyfin app on the TV; the Jellyfin server on the PC stays at first. Owner TV: UE50U8090FUXZT, 2025, 4K, HDR10+. Samsung lists no DTS audio on 2025 TVs ([formats](https://developer.samsung.com/smarttv/develop/specifications/media-specifications/2025-tv-video-specifications.html)), so those tracks need conversion; Dolby Vision is not listed. Installation needs developer mode and a Samsung certificate tied to the TV, created by the owner. Assess remote-control navigation and pairing.
- **MyCinema without Jellyfin (owner, 23 Dec: Jellyfin must become uninstallable; beta.29):** done on the branch, details and owner checks in `docs/SENZA_JELLYFIN.md`. TMDB stays (owner, 23 Dec). **Beta.30 removes Jellyfin completely** (code, pages, setup, texts), after the owner has copied his data with beta.29 and checked PC and TV.
- **Connected movies in viewing order (owner idea, 23 Dec; beta.30):** universes such as the MCU are not TMDB collections: gather them by TMDB keyword, release order only (owner), each movie watched / on the PC / missing, next one to watch also at the end of a movie.
- **Sound systems (owner request, 23 Dec; next betas):** choose in the first setup what each device plays through (TV speakers, headphones, soundbar, 5.1, 7.1) and add later purchases in Settings; the mix, and clearer voices, follow the choice.
- **Italian forced subtitles on by default (owner request, 23 Dec; beta.30):** with Italian audio, on PC, TV and phone, picture ones included; a choice made by hand wins and is remembered.
- **Away from home without Tailscale (owner request, 23 Dec; beta.31, owner decision 24 Dec):** MyCinema handles the remote connection itself. First check the owner line (public IPv4, IPv6 or carrier NAT). Idea to assess: pairing at home exchanges keys, then a direct encrypted connection (IPv6 or a router port), with a pinned certificate and only paired devices accepted; behind carrier NAT a relay is needed, which costs. The PC would be reachable from the internet: threat model and tests before any release. Tailscale stays until the replacement is proven. Owner line: Iliad fibre, public IPv4 shared by port range (MAP-E), full address on request, IPv6; to verify on the line.
- **Forced subtitles that follow the shot (owner request, 24 Dec; beta.31, owner decision):** keep a foreign scene subtitle until the shot changes (scene detection only around each cue, once per movie, at most about 5 s); reading the sign itself is out of scope.
- **Fast SSD folder for heavy movies (owner idea, 24 Dec; parked, no beta: reconsider only if measurements show the disk is the slow part):** the owner adds a small SSD folder with a space limit; MyCinema keeps there a copy of the heaviest movies about to be watched, the original stays in the library, copies no longer needed are removed. To confirm: copy (proposed) or move.
- **iPhone (owner request, 23 Dec; beta.31, owner decision 24 Dec, free signature with automatic renewal; first version working in the simulator, see docs/APP_IPHONE.md):** separate native app, IPA built on GitHub macOS runners. A free Apple ID signature lasts 7 days, the paid program (99 USD a year) one year: owner decision when it starts. The system player does not open MKV, so remuxing or conversion on the PC stays necessary. Until then the web app on the Home screen is the iPhone version.

## Physical checks still open
- **PC:** player picture formats, sharpness, audio names, colours of The Incredible Hulk after the opening; backup while watching; "mark as watched" with undo; quarantine restore; phone copy ("Sincronizza ora"); start with Windows; window snapped to half screen; detached picture-in-picture (P2.09); disk measurement during playback.
- **Phone:** media notification with artwork, seek and 10-second buttons; return from picture-in-picture; lock screen; calendar swipe; offline notice.
- **iPhone:** full screen (P2.02), language (P2.03), black space in Safari (P2.12).
- **TV:** shorter plots (P2.16), diagnostics (P2.01), wake from sleep.
- **Data safety:** recovery after a Windows restore, backup on another physical disk. Watched movies: does automatic cleanup remove all of them after switching from "next day" to "immediately" (F25.01).

## Approved but without a version — owner decision
Found by the audit: these were planned for past betas and never carried over.
- **Integrated secure remote access** (was beta.24): direct HTTPS to the PC without a VPN app, opt-in, no automatic router changes, Tailscale kept until validated, security audit first. Today remote use needs Tailscale.
- **Resource efficiency audit** (was beta.24): CPU, RAM, disk and network when idle and active, on SSD and HDD.
- **Click on a Windows notification** opens the related page (was beta.24); the notification centre is done.
- **Phone notifications without ntfy** (FCM): needs a Firebase project under the owner account.
- **Embedded black bars** and automatic target resolution/performance profile in the player. RTX Video Super Resolution inside WebView2 is unverified.
- **Load limits during playback:** torrents slow while FFmpeg reads. Postponed by the owner; no limiter without the playback measurement.
- **Optional cloud history:** Google sign-in with Supabase as candidate, compare Firebase and personal Drive; watched/reset events, progress, watchlist and non-secret preferences only, never media or Jellyfin credentials; offline use unchanged.
- **Advertising/Premium:** stopped by the TMDB non-commercial license, see [compliance](docs/CONFORMITA.md). No ads in playback, no live ads without explicit approval.

## Before the public stable release
- Security audit S1–S10 closed with evidence.
- License notices in the APK, repository license, approved TMDB logo, plan for pystray (LGPL), name and trademark check, qualified legal review if money is involved.
- Test system: [Q26 continuous improvement](ROADMAP-PROVE.md#beta-26--continuous-test-improvement); no exclusion of checks without approval.
