# Active checkpoint — beta.25 sessions 0 and 1 closed in CI, session 2 next
Superseded checkpoint with full session 0 history: https://github.com/xeenz99/MyCinema/blob/0b723c18e6a9450238b56ea02f8ddd3df07ad98f/docs/STATO_LAVORI.md

- **Branch/HEAD/base:** `chatgpt/beta25-correzioni`; validated code HEAD `e4bebfd`; session 0 closed at `e9a43f4`; session 1 base `ec90b0f`; main `hardening/stabilita-1.7.x`. Target Beta 25. No merge, tag or release authorized.
- **Goal:** session 1 player corrections 24.03 and 24.05 after session 0 closure.

## Completed
- Session 1 `b58b8c1` (24.03): series detail exposed progress only for the selected resume episode. Every unwatched partial episode of the active profile, unambiguously matched, now keeps its bar; one resume target unchanged.
- Session 1 `e4bebfd` (24.05): minimum window width 1000 to 640, half of Full HD at 150% scaling; PC player keeps volume at <=600 px, settings panel stays above wrapped controls instead of below the clipped viewport, click toggles overlay controls at every PC width.
- `49293ce` ancestor reparse race: isolate, restore and explicit delete pin every directory from the volume root with handles that deny rename/delete, opened root-first and checked for reparse on the handle itself. Any failure refuses the operation. Automatic permanent deletion keeps same-handle identity verification.
- `e9a43f4` desktop web quarantine management, one entry at a time: PC only (allow-list plus handler guard), strict confirmation, entry re-read from the inventory, identity sent as text because NTFS IDs/nanoseconds exceed JavaScript integer precision.
- `e9a43f4` web IT/EN labels now describe quarantine versus permanent deletion. The per-request Recycle Bin choice in manual cleanup (web and native) no longer overwrites the automatic cleanup preference; previously a manual permanent deletion silently made automatic cleanup permanent.

## Validation (GitHub Actions, job logs inspected)
- Session 1 selective [51123231121](https://github.com/xeenz99/MyCinema/actions/runs/51123231121) on `e4bebfd`: piano, windows, giro, web 390/412/schermate, risultati green; Android/installer skipped. Windows log confirms the three new regressions and existing F25.03 executed. New regressions were not run against the previous code. No full suite on session 1 yet: required at integrated review.
- Selective [51118980641](https://github.com/xeenz99/MyCinema/actions/runs/51118980641) and full [51120889864](https://github.com/xeenz99/MyCinema/actions/runs/51120889864), both on `e9a43f4`: piano, windows, giro, web 390/412/schermate, risultati green; Android and installer skipped (release branch only).
- Windows executes the real ancestor rename race with positive control, junction refusal, isolation/restore/delete and collisions. Web job executes authorization, stale/rounded identity and preference regressions; Edge executes the dialog fixture.
- Local runs before the owner's CI-only instruction were diagnostic, not acceptance evidence. Owner rule: official tests run on GitHub Actions only.

## Pending, already allocated to existing sessions (not certified by CI)
- Physical acceptance: Windows restore recovery, independent backup disk, native/device checks, real Jellyfin `.ignore` behaviour. Keep automatic deletion disabled on the owner PC until accepted.
- F25.01 (session 9): a restored video still marked watched becomes eligible for quarantine again at the next cleanup cycle; recoverable, but restore should also protect it. Processed quarantine folders remain listed as unverifiable. No unattended purge.
- Libraries reached through junctions, mounted folders or reparse-tagged cloud folders are refused by quarantine (fail-closed).
- 24.05 physical acceptance: confirm on the owner PC that all controls are visible with the window snapped to either half; the off-monitor cause is inferred from code, not observed. The integrated title bar at 640 px is not covered by CI.
- 24.03: Jellyfin resume requests are limited to the 12 most recent items per profile, so older partial episodes beyond that limit have no bar.

## Blockers/unknowns
- Session 2 waits for the owner's screenshot of the approved Home 2.0 design: repository and history contain no image or specification. No session 2 code written. Decided: TMDB trending and library trending in separate rows; online titles must be marked as not on the PC. Local PC/worktree not accessed. No unpublished commits.

## Next action
Session 2 Home 2.0: read approved scope in ROADMAP.md, inventory existing Home tests, then implement preserving focus, scroll, accessibility and P2.05. No release.
