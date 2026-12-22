# Active checkpoint — beta.25 sessions 0 to 4 closed in CI, session 5 next
Superseded checkpoint with full session 0 history: https://github.com/xeenz99/MyCinema/blob/0b723c18e6a9450238b56ea02f8ddd3df07ad98f/docs/STATO_LAVORI.md

- **Branch/HEAD/base:** `chatgpt/beta25-correzioni`; validated code HEAD `2905990`; session 0 closed at `e9a43f4`; session 1 base `ec90b0f`; main `hardening/stabilita-1.7.x`. Target Beta 25. No merge, tag or release authorized.
- **Goal:** session 4 series detail: 24.10 with 24.04, 24.08, 24.09, compact header, backdrop report.

## Completed
- Session 4 `501b65c`, `2905990`: one season selector for owned and online series (24.10): each tile is summary and button, with year, counts, progress and selected state; more than four seasons become a strip expandable to a bounded grid, no dropdown. Season command aligned at half width and beside the seasons on wide windows (24.04); solid tiles, at least 4.5:1 text contrast measured (24.08). Online seasons selectable through the read-only `titolo_stagione` page (24.09), with English fallback, stale-answer guard and retry. Season rows removed from the header; phone poster beside the title. Next airing date kept in the header.
- Backdrop report (Dragon Ball Super): the adaptive high-resolution backdrop already shipped in beta.23 (`4eb525d`); no code change in this session. Source size for that title not verified from here (provider unreachable). Images are capped at 2560 px, so a 4K screen still upscales them.
- Session 3 `5f5092c`, `61a7916`: Home rows reconcile previous and new markup, so progress, arrivals and removals keep the same cards, images, focus and scroll (24.01, 24.14); arrow shading replaced by a round button and no longer kept by a mouse click (24.02, cause inferred from CSS); returning from a detail, by button or browser history, restores the opened card to the same screen position and focus, while choosing the page from the menu starts at the top (24.06, also lists).
- Session 2 `7dbf869`, `8026280` Home: compact framed hero with trending titles, resume cards (episode and series progress, exact resume minute), recommended row with type filters, online and library trending rows in a separate endpoint, never blocking `/api/home`.
- Card menu (owner choice C): mark watched with 8 s undo sent only afterwards, restart, watch on TV, next episode only when consecutive and on the PC, reversible cleanup protection (PC only), details.
- `c0c0971` desktop menu moved to the top with an "Altro" panel; phone bar unchanged; "Uscite" renamed "Calendario". New icon set, torii for Anime (owner choice).
- `b81369c`, `7430393` bell: last 50 notifications per profile, unread badge, destination links, read-state bound to what was shown. Recorded even when Windows notifications are disabled.
- Session 1 `b58b8c1` (24.03): series detail exposed progress only for the selected resume episode. Every unwatched partial episode of the active profile, unambiguously matched, now keeps its bar; one resume target unchanged.
- Session 1 `e4bebfd` (24.05): minimum window width 1000 to 640, half of Full HD at 150% scaling; PC player keeps volume at <=600 px, settings panel stays above wrapped controls instead of below the clipped viewport, click toggles overlay controls at every PC width.
- `49293ce` ancestor reparse race: isolate, restore and explicit delete pin every directory from the volume root with handles that deny rename/delete, opened root-first and checked for reparse on the handle itself. Any failure refuses the operation. Automatic permanent deletion keeps same-handle identity verification.
- `e9a43f4` desktop web quarantine management, one entry at a time: PC only (allow-list plus handler guard), strict confirmation, entry re-read from the inventory, identity sent as text because NTFS IDs/nanoseconds exceed JavaScript integer precision.
- `e9a43f4` web IT/EN labels now describe quarantine versus permanent deletion. The per-request Recycle Bin choice in manual cleanup (web and native) no longer overwrites the automatic cleanup preference; previously a manual permanent deletion silently made automatic cleanup permanent.

## Validation (GitHub Actions, job logs inspected)
- Session 4 full suite [51152423339](https://github.com/xeenz99/MyCinema/actions/runs/51152423339) on `2905990`: all jobs green, Android/installer skipped. First full run [51150470564](https://github.com/xeenz99/MyCinema/actions/runs/51150470564) failed the three web jobs: the measuring harness did not know the new horizontal strip, and my layout check assumed at most four seasons while CI gets five from the provider. Harness exemption limited to the closed strip; the open grid is still measured.
- Session 4 test changes: assertions on the removed dropdown/details were replaced by equivalent ones on the new selector, not dropped.
- Correction to session 3: the automatic push run [51145957634](https://github.com/xeenz99/MyCinema/actions/runs/51145957634) on the same `61a7916` was red and had not been reported. Only web 390 failed, in the mutation check, whose page returned no measurement; the full run on the same commit passed that job. Cause not established, probably a page-load timeout; the check now reports the page error instead of a KeyError.
- CI economy (owner request): when a full run is dispatched for a commit, put `[skip ci]` in its message so the redundant automatic run does not start. Keep automatic selective runs for intermediate pushes. No workflow change.
- Session 3 full suite [51145954770](https://github.com/xeenz99/MyCinema/actions/runs/51145954770) on `61a7916`: all jobs green, Android/installer skipped. Edge on the real application returned to the same card with zero pixel difference through both paths; bell content, read state, keyboard and destination covered. First run [51143636973](https://github.com/xeenz99/MyCinema/actions/runs/51143636973) exposed a real 90 px return drift, then corrected.
- Session 2 full suite [51140118657](https://github.com/xeenz99/MyCinema/actions/runs/51140118657) on `c1e6842` (code `7430393`): piano, windows, giro (real Windows window), web 390/412/schermate, risultati green; Android/installer skipped. New session 1 and 2 regressions confirmed in the Windows log. The last selective run [51138405593](https://github.com/xeenz99/MyCinema/actions/runs/51138405593) covered only the final diff, so it is not cumulative evidence. Earlier red runs: test slices including new code, one fixture focus artefact; no existing assertion weakened.
- Local rendering was used only to look at the design with synthetic data, not as acceptance.
- Session 1 selective [51123231121](https://github.com/xeenz99/MyCinema/actions/runs/51123231121) on `e4bebfd`: piano, windows, giro, web 390/412/schermate, risultati green; Android/installer skipped. Windows log confirms the three new regressions and existing F25.03 executed. New regressions were not run against the previous code. Superseded by the session 2 full suite.
- Selective [51118980641](https://github.com/xeenz99/MyCinema/actions/runs/51118980641) and full [51120889864](https://github.com/xeenz99/MyCinema/actions/runs/51120889864), both on `e9a43f4`: piano, windows, giro, web 390/412/schermate, risultati green; Android and installer skipped (release branch only).
- Windows executes the real ancestor rename race with positive control, junction refusal, isolation/restore/delete and collisions. Web job executes authorization, stale/rounded identity and preference regressions; Edge executes the dialog fixture.
- Local runs before the owner's CI-only instruction were diagnostic, not acceptance evidence. Owner rule: official tests run on GitHub Actions only.

## Pending, already allocated to existing sessions (not certified by CI)
- Physical acceptance: Windows restore recovery, independent backup disk, native/device checks, real Jellyfin `.ignore` behaviour. Keep automatic deletion disabled on the owner PC until accepted.
- F25.01 (session 9): a restored video still marked watched becomes eligible for quarantine again at the next cleanup cycle; recoverable, but restore should also protect it. Processed quarantine folders remain listed as unverifiable. No unattended purge.
- Libraries reached through junctions, mounted folders or reparse-tagged cloud folders are refused by quarantine (fail-closed).
- 24.05 physical acceptance: confirm on the owner PC that all controls are visible with the window snapped to either half; the off-monitor cause is inferred from code, not observed. The integrated title bar at 640 px is not covered by CI.
- 24.03: Jellyfin resume requests are limited to the 12 most recent items per profile, so older partial episodes beyond that limit have no bar.
- Session 4 physical check: Dragon Ball Super backdrop full screen, seasons with real artwork on PC and phone. Online episodes cannot be marked watched from their page (unchanged scope).
- Session 3: an empty row that appears or disappears still changes the page height; physical check of flashes during real playback pending.
- Session 2: trending rows require a TMDB key. A restarted title keeps its old Jellyfin position until the player reports the new one. Real artwork, TV hand-off and undo need a physical check. "Continua a guardare" has no "Vedi tutto" link.

## Blockers/unknowns
- None for session 5. Local PC/worktree not accessed. No unpublished commits.

## Next action
Session 5 search and genre (24.07 grouped online results and the items allocated in ROADMAP). No release.
