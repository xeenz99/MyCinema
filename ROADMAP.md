# MyCinema — roadmap to 1.8.0
Open work only. Rules: [development rules](docs/REGOLE_SVILUPPO.md). Current status and next step: [checkpoint](docs/STATO_LAVORI.md). Restarted from scratch by the owner on 24 Dec 2026: everything planned before is in the [previous version](https://github.com/xeenz99/MyCinema/blob/fe89517/ROADMAP.md) and comes back only if he asks or the audit finds it.
Separate documents: [tests](ROADMAP-PROVE.md), [security S1–S10](ROADMAP-SICUREZZA.md), [compliance](docs/CONFORMITA.md), [iPhone](docs/APP_IPHONE.md).

| Version | Scope |
|---|---|
| beta.32 | Corrections, published on 25 Dec 2026 |
| Then | Audit of the whole application; correction of what it finds and of any bug reported later |
| beta.33 | New functions decided by the owner, listed under Beta.32. Published on 25 Dec 2026 |
| beta.34 | Audit corrections, TMDB edition recognition and confirmed film/episode quarantine on PC. Published; owner acceptance pending |
| beta.35 | Published; full CI 20/20 and release workflow passed. Physical acceptance pending. |
| beta.36 | Remaining nonblocking work and device follow-up below, per owner. |
| 1.8.0 stable | After the combined owner acceptance, corrections only; final security check, independent review, explicit owner approval (owner, 25 Dec 11:15) |
| 1.9 | Several profiles at the same time and a children's profile |

Findings of the owner come before new features. Security, authentication, data isolation, history and backup take priority in every lot. No merge, tag or release without the owner.

## Beta.36 — remaining work and prior validation

| Finding | Status / next action |
|---|---|
| Paused/preallocated arrival imported too early | Zero-run prepublication gate and persistent failure reasons passed CI 51967125879. Strict sampled FFmpeg decoding before publication passed CI 51969828117. Known damaged library copy now requires explicit replacement confirmation; duplicate cleanup refuses a known damaged or changed survivor and rechecks protection after decoding. Targeted tests and development CI 51986316044 passed. Full-stream decoding coverage and resume/boot recheck remain open. |
| Completed source still open | Copy instead of move when open; actual mode journaled. Windows CI 51938495161 passed; real Windows acceptance pending. |
| Manual Collection request during background validation | Implemented: one shared manual request waits for admission, coalesces taps and respects shutdown and destination changes. PC/web CI 51967125879 passed; Android native validation pending. |
| Adaptive background work during playback | Owner requirement: do not intentionally suspend either playback or adaptive background work merely because streaming is active; use bounded positive work units, reduce load when needed, recover speed when pressure falls, and preserve explicit Pause, shutdown and data safety. Collection block sizing/CPU-disk feedback and paced automatic backup passed CI 51973101470. Deep packet analysis, forced-subtitle scene checks and seek previews passed CI 51975844599. Episode intro/outro and film credits now use the same adaptive priority; alternate job classes, bounded in-memory resumption of completed fingerprints, skip known episode groups. Passed development CI 51978538560. GPU/network telemetry and real Windows startup/throughput measurements remain open. No full integrity scan on player startup. |
| Missing/corrupt media notification | Persist pending fault alerts in existing analysis records; up to three per round, including rounds without new analyses, revalidate file signature and acknowledge successful dispatch. Local tests and development CI 51986316044 passed. Legacy alerts not replayed. Missing-file advisory now reuses the normal library/periodic inventory, persists last known file identities, requires two healthy observations at least 60 s apart and revalidates the same accessible volume/ancestor before dispatch. Suppress successful app removals/quarantine, same-identity rename, incomplete scan and changed/unavailable root. Bound checks/alerts, no playback-path scan. Shared PC/web/phone notification and TV Home toast (no extra poll); development CI 52004323047 failed only two Windows rapid reappearance regressions; equal clock ticks reproduced the failure locally. Use strict process-local operation ordering and process-bound removal marks, preserve the 60 s confirmation threshold. 141 isolated tests passed; development CI 52007277277 green, real disks pending. External move/deletion intent outside the app cannot be proven; uncertain paths are conservatively deferred. |
| Samsung TV repeated +10 s near end | Reproduced old asynchronous callback clearing a newer target (990000 ms then 0 ms). Serialize seek requests, preserve pending target, guard end-of-stream reset and final five seconds; 28 isolated TV tests passed. CI 51983299437: Windows test transport failed on CreateProcess command length, all other jobs passed or skipped. Six JS regressions now sent via stdin unchanged; development CI 51986316044 passed, actual Samsung TV acceptance pending. |
| Samsung TV discovery, launch and standby wake | Open: validate real TV capabilities and explicit pairing, never toggle power blindly. |
| Continue watching — owner regression (high priority) | Solo Leveling E2 and E8 both appeared, E2 took precedence; owner actually reached E11 and E8 may have been manually selected. Shared selector previously prioritized partials over next-episode suggestions regardless of timestamp. Corrected selection by valid chronology, retaining availability, residual/legacy rules, same-episode points and individual history; regression covers E2/E8/E11 and intentional return. [Development CI 52082558166](https://github.com/xeenz99/MyCinema/actions/runs/52082558166) green (11 passed, 3 skipped incl. native Android/iPhone and installer); Windows regression executed. TV/web use shared Home selection; Android online parses it unchanged. Native offline batch: require explicit successful acknowledgement, retain individual retry/malformed responses and concurrent new points, serialize incoming local-copy reconciliation, preserve pending finished marks, and use playable pending local points in cached series detail (canonical coordinates). [Development CI 52085349014](https://github.com/xeenz99/MyCinema/actions/runs/52085349014) green; [native CI 52089623939](https://github.com/xeenz99/MyCinema/actions/runs/52089623939) green (APK, TV, Android 34/28 simulated). Cached Home still reflects last server snapshot, physical tests remain pending. Owner has continued past E11; never restore to a fixed episode. Manual selection undo now requires the original token, unchanged profile context and unchanged series resume/history; wrong tokens do not consume a valid undo, unrelated playback does not invalidate it, restored points retain relative order. [CI 52092649205](https://github.com/xeenz99/MyCinema/actions/runs/52092649205) green, three undo regressions executed. New batch stores one reset time per series/specials scope in the existing resume registry (outside its point limit), rejects older device uploads before watched/statistics updates, returns authoritative zero state when no point exists, and preserves newer playback and profile isolation. Tests include reload, never-recorded episodes, specials, late duplicates and undo. CI pending. Canonical rename/rollback, actual recovery and cached Home remain open; no data restoration assumed. |
| Continue watching | Estimated 120/60 seconds admission and resume/history separation passed CI 52010818770. Reversible removal, undo and reappearance implemented across clients; iPhone CI 52014466118 passed. CI 52014466144 failed on outdated exact menu counts (sole Windows failure); expanded test pending official rerun. Actual viewing is estimated from existing playback points, not exact telemetry. Native Android and physical checks pending. |
| Movie/episode card actions | Local-film queue shortcuts and direct library routes passed Windows/web CI 51943281482; native validation pending. Other card actions still to verify. |
| Queue | Per-profile related-title suggestions default off. Verify empty and populated queue on TV against updated PC after CI. |
| Player | Shared local subtitle preference across films implemented on all clients, separate from series; explicit Off, language/type fallback where supported, no unintended new burn-in. Targeted tests passed; official/native CI pending. Open: overlay overlap, Resume vs Watch, seek thumbnail responsiveness under background work. |
| Devices and shutdown | Watch on: exact requesting device excluded by server and client on PC/web, Android and iPhone; preserve other devices even when names match. Android cancels stale chooser fetch, web ignores responses for replaced/closed dialogs. Development CI 51988909396 and native iPhone CI 51988909424 passed; native Android validation pending. Power warnings now have exact cancellation identity; Android, iPhone and TV show an existing pending warning rather than reporting a new action, and send the displayed identity when cancelling. Development CI 51995264436 and native iPhone CI 51995264317 passed; Android native validation pending. Legacy clients/server without identity retain their older cancellation protocol. |
| Setup | Open: clarify purpose, steps, consequences of skip, backup and power instructions. |
| Physical acceptance | Pending beta.32–34, PC/TV/Android/iPhone/night; verify on owner's devices without remote access. |

## Beta.31 (confirmed by the owner, 24 Dec 2026)
- Calendar in every app: posters for older missing episodes, recommended releases by day. **Done on the branch.**
- iPhone: pages no longer wider than the screen. **Done on the branch.** Other corrections from the beta.30 check.
- **Complete removal of Jellyfin**: code, pages, setup, texts. **Done on the branch**; who still uses it copies history and resume points with beta.30 before updating.
- **Done on the branch.** **Forced subtitles that follow the shot (owner request, 24 Dec; beta.31, owner decision):** keep a foreign scene subtitle until the shot changes (scene detection only around each cue, once per movie, at most about 5 s); reading the sign itself is out of scope.
- **Quality adapted to the network** on every device; a choice made by hand wins. **Done on the branch**: starts with the original unless a measure of the last 30 minutes says the network cannot take it; when playback stops because of the network it goes on lighter from the same point.
- **Downloads made to fit the phone** (HEVC 10 bit, HDR kept, size told in advance) on Android and iPhone. **Done on the branch.**
- Collection: a finished download is moved at once, also while someone watches. **Done on the branch.**
- Add to «To catch up» from the posters of linked titles; «Watch on…» with an icon per device; lock screen commands on iPhone. **Done on the branch.**
- Quarantine: one folder per library instead of one next to every video, «Empty all» (owner request, 24 Dec). **Done on the branch.** It always empties itself after 1, 3, 7, 14 or 30 days (7 unless chosen), with the days left beside each video.
- Owner findings of 24 Dec, **done on the branch**: audio always starts in the language of the app (a manual choice lasts for that video), series tied to the movies in the Marvel row and the others in a row of their own, one-line «Up next» label, no redraw when coming back to a movie page, bell and settings swapped, commands inside the card «playing on another device» (pause, bar, episode before and after).
- Click on a Windows notification opens its page. **Done on the branch**; to check on the owner PC.
- Resource measurement: CPU, RAM and disk, idle and in use (`prove/misura_consumi.py`, also in the runs, with limits). **Done on the branch.**
- TV search like the other platforms (library, then people, series of movies and titles online, to add to the list); arrows on every row of the PC pages; screens checked on small, normal, large and folding phones. **Done on the branch.**

## Audit after beta.31 (owner, 24 Dec)
Reliability, correctness, security, performance, interface on every device, unused code and tests. Every defect gets a test that fails before the correction. Findings are listed here with their priority.

Done 24 Dec, search only: nothing corrected yet. 1104 tests pass, every address refuses requests without PIN, no reachable injection found, and with 8,000 episodes and 1,000 films the pages answer within 0.15 s ("Spazio e pulizia" about 1 s). "Reproduced" = seen happening here; "read" = found in the code only.

**High**
1. PC, resume points (reproduced): when the file is locked for a moment (antivirus, backup), it is taken for empty and the next save wipes every resume point. Same weakness in the watch history, which sets the file aside. Use the retry and copy of `core/registri.py`.

**Medium**
2. TV (reproduced): an episode ended with "next only if I choose", next cancelled or a playback error keeps telling the PC "watching" every 10 s: the PC never sleeps and the TV screen saver stays off.
3. PC, films with the same title and another year (reproduced): the second looks already watched and cannot be marked; the error also stops the other marks sent together. The manual cleanup list can propose the unwatched one (the automatic cleanup checks the year).
4. Phones (read): the PIN session ends after 30 days even with daily use, and background notifications go silent.
5. iPhone (read): downloads queued while the PC restarts are refused, because the ticket changes at every start, and do not restart by themselves.
6. Phones (read): an automatic "keep ready" episode that failed is never tried again.

**Low**
7. iPhone: HEVC whose stream copy fails midway does not fall back to conversion (the MP4 tag is kept; FFmpeg refusal reproduced). Fitted copies needing more than one hour expire (read).
8. Android (read): after one playback error every following episode is converted, and the lighter quality stays, until the player closes.
9. Android and iPhone (read): a failed "add to the list" stays shown as added. At the end of an episode with next cancelled the TV closes, Android stays on the last frame.
10. TV and iPhone (read): the screen stays on while paused. TV: one bad answer stops the orders from other devices until restart.
11. PC (read): a failed black-bar detection is remembered until restart; a prepared copy can be removed while a second phone downloads it; after the last special the next proposed is S1E1; a film leaves the list when a same-title film of another year arrives; PIN errors are only in Italian; wrong data types answer 500 instead of 400 (reproduced).
12. Unused code: seven functions and one action without callers.

**Tests:** the ones removed with Jellyfin left no hole in watched marks (94% of lines run), history (96%) and resume points (93%). Weak: collection and organising (74%), PC pages (59%), Tailscale and diagnostics (0%).


**From the owner's check of beta.31:** TV icon not filling its frame (check the installed version first); vertical dark lines in the gradients next to the TV menu.

## Beta.32
- **Tailscale removed, no access from away (owner decision, 24 Dec 23:39):** downloads on the phones replace it. The earlier plan of a connection without Tailscale is dropped.
- **Film deleted without being watched (owner, 25 Dec 00:14), critical:** a stream cut half way was taken for the end (TV and iPhone: films and episodes; Android: episodes; PC: only the next episode started), the film became watched and the automatic cleanup deleted it for ever (quarantine off, "at once"). Data read on the PC: 3,116 s watched of 8,475. Corrected on the branch: every player goes on from the same point; the cleanup needs the history to show the title was really watched; a title opened again, even for seconds, stays. Restart of the PC as the cause of the cut: likely, not proven.
- **Content of beta.32 (owner decision, 25 Dec 00:27):** corrections only. The new functions listed here (queue of movies, pictures while seeking, rating, story so far, back after a long pause, phone remote, download on more devices, problem reports) go to beta.33.
- **Resume points that could be lost (owner question, 25 Dec 00:27), corrected on the branch, each with a test:** a point sent while the PC was still reading the library was answered «ok» and thrown away; a title marked by hand and watched again was never offered; a wrong PC clock blocked later points; the fixed 90% marked a long film as watched a quarter of an hour early (now the credits, or the last 10 minutes); the TV had no queue when the PC did not answer; the iPhone did not save on pause or in background; a failure after saving left a finished title unmarked. Remaining limit: a device switched off suddenly loses at most about 10 seconds.
- **Shutdown and sleep (owner question, 25 Dec 00:31):** whoever starts watching or uses the PC in the last minute before the shutdown now cancels it. To check on the real PC.
- **Home row «Playing on…» (owner, 25 Dec 00:35):** it stayed at the minute it had when the Home was opened; it now follows the video. The saved point was right. Corrected on the branch.
- **Whole posters in the rows of the PC (owner, 25 Dec 00:44):** no poster cut at the left or right edge; the row ends at the page margins, the cards fill it exactly and an arrow moves one whole block, two quick clicks two blocks. Touch devices keep free scrolling and the TV one title at a time (owner, 00:50). Corrected on the branch.
- **Cancel a download (owner, 25 Dec 00:57), Android and iPhone:** the circle beside an episode and the percentage on a film now ask whether to cancel this one or all; the downloads page has «Annulla» on each and «Annulla tutti», which also stops a season still being queued. Green on GitHub (Android and iPhone).
- **Download from where I am to the end of the season (owner, 25 Dec 00:58), Android and iPhone:** a new choice in the download sheet of a series. Green on GitHub (Android and iPhone).
- **iPhone, options of the downloads (owner, 25 Dec 01:05):** the two menus showed only their value («Only automatic ones», «No limit»); each now has its title above. Written, to run on GitHub.
- **iPhone, picture and camera (owner, 25 Dec 01:21):** «Keep the camera out of the picture» as on Android, on by default. Written, to run on GitHub.
- **Undo of a replaced film:** if the disk refused or the PC went off half way, the previous copy stayed in quarantine and the library without the film; the next round now ends the work. Found by the test with a failure at every operation of replace and undo.
- **Defects 1-11 of the audit above:** corrected on the branch, each with a test; Android and iPhone still to run on GitHub.
- **Queue of movies (owner idea, 24 Dec; beta.32, owner decision):** made on the PC from the library, add, remove and reorder, watched on the chosen device.
- **Pictures while seeking (owner decision, 24 Dec 23:33):** moving on the bar shows the picture of that point on every app. Prepared by the PC when idle, never while watching or gaming; disk space limited and shown.
- **Your rating (owner decision, 24 Dec 23:33):** thumb up or down at the end of a film or series and on its page, per profile; recommendations use it.
- **Story so far (owner decision, 24 Dec 23:37):** on the page of every series, at any time, the story up to the episode reached and nothing after it. Built from the plots of TMDB; no outside service.
- **A few seconds back after a long pause (owner decision, 24 Dec 23:37).**
- **Phone as a remote control for MyCinema on the TV and on the PC (owner idea, 24 Dec 23:37):** the orders between devices already exist; to verify on a real TV: volume from the app.
- **Own player settings on every device (owner decision, 24 Dec 23:43):** they start from the choices of the PC, then each device keeps its own. **Done on the branch.**
- **Download on more devices at once (owner idea, 24 Dec 23:53):** when downloading on a phone, choose which other phones get the episodes too (not from the PC page: owner, 23:54). The PC keeps the request until each phone collects it, also when that app is closed.
- **Stronger tests for the Collection (owner decision, 25 Dec 00:00):** a failure or a power cut at every single disk operation of a round, moving and copying (`prove_raccolta_guasti`): no video lost or half, the next round ends the work. **Done on the branch.** Still to add: replacing a film with a better copy, and undo.
- **Forced shutdown (owner, 25 Dec 01:12; beta.33):** an option, off by default, that lets the automatic shutdown close the programs still open. Clear warning about unsaved documents; same protections and one minute to cancel as today.
- **Shut down the PC from the phones and, if possible, from the TV (owner, 25 Dec 01:15; beta.33):** with confirmation, refused or explained while someone watches or a copy runs.
- **Wake the PC from the iPhone (owner, 25 Dec 01:24; beta.33):** iOS keeps broadcast for apps with an Apple permission. To try: the wake packet sent straight to the last address of the PC, which should not need it; it depends on network card and router. «Wake the PC» and «Retry» where the PC does not answer, and in the downloads page; then the app waits for the PC and reloads, or says after a minute that it did not work (owner, 01:27).
- **Guided setup for inexperienced users (owner, 25 Dec 01:15; beta.33):** the first start of beta.27 (`#/inizio`) grows into a guide that configures everything, PC and devices.
- **PCs with a single disk (owner, 25 Dec 01:15; beta.33):** check every function that assumes more disks: library, Collection, conversions, copies for the phones, quarantine, backup, space limits. Found by reading: a beta update is refused without a backup on another volume (`backup._valida_volume_backup_beta`); automatic cleanup never runs without an independent backup disk and says it only in the log (`compiti`).
- **Collection, films held (owner, 25 Dec 10:15; beta.33):** when TMDB does not answer, the film waits for the full check (every 2 hours) or «Check now»: try again after a few minutes, and say on the page that it retries by itself. «The Avengers - Age of Ultron (2015)» is not recognized because of the added article: accept it alone when it is the only near title of that year and the length of the video agrees (owner, 10:20); numbers and other words that differ («Vol. 2» and «Vol. 3») are never near; with more candidates, an unknown length or no answer, ask and show the candidates. The file takes the official title and the move can be undone.
- **Faster and steadier title search (owner, 25 Dec 10:24; beta.33):** `tmdb.chiama` gives up at the first timeout or server error (only 429 is tried again), so one lost answer holds a film; the Collection looks titles up one at a time. Try again briefly, ask for more titles together within the limits of TMDB, and clean the names better before searching. Measure before and after.
- **Language per device (beta.33):** changing it on the phone web page still changes the PC; the texts and the stored lists of the PC exist in one language at a time.
- TV icon: version 1.8.31 installed but the TV shows the old picture; the file has a new name so the TV reads it again. To check on the TV.
- **Problem reports from every app (owner idea, 25 Dec 00:03):** PC, Android, iPhone and TV note by themselves crashes, videos that do not start, stalls, failed downloads and unanswered requests; the PC keeps them in one list. "Report a problem" adds what the user saw. One report to send, without PIN, sessions, paths or titles unless added by the user; nothing leaves the PC by itself.

- **iPhone screen on all night and PC not shut down (owner, 25 Dec 10:47; beta.33):** a paused video keeps the screen on for a short time only, and an expired session no longer starts playing by itself; Android and TV keep it on only while playing. The PC was asleep before the night began: a wake timer starts it for the shutdown. Done on the branch; to check on the real devices.
- **Title search measured (25 Dec), simulated answers of 0.3 s, 20 films:** 12.1 s before, 3.0 s after; with one request in ten lost, 4.5 s and every film found.

## 1.8.0 stable
- Final security check and independent review.
- The stable 1.7.14 shows neither the TMDB logo nor its notice: 1.8.0 replaces it before TMDB is contacted.

## 1.9
- Several profiles at the same time: own watched marks, resume points and session on more devices together; revocation, separate backup and restore ([study](docs/PROFILI_MULTIPLI.md)).
- Left out for now by the owner: licences, final name, TMDB agreement, trial period. Needed again before any sale or promotion.
