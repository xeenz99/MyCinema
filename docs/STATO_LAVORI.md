# Active checkpoint — beta.25 session 0 closed, session 1 next
Superseded checkpoint with full session 0 history: https://github.com/xeenz99/MyCinema/blob/0b723c18e6a9450238b56ea02f8ddd3df07ad98f/docs/STATO_LAVORI.md

- **Branch/HEAD/base:** `chatgpt/beta25-correzioni`; validated code HEAD `e9a43f4`; batch base `0b723c1`; main `hardening/stabilita-1.7.x`. Target Beta 25. No merge, tag or release authorized.
- **Goal:** close only the residual session 0 security gates recorded at `0b723c1`, then proceed with session 1.

## Completed
- `49293ce` ancestor reparse race: isolate, restore and explicit delete pin every directory from the volume root with handles that deny rename/delete, opened root-first and checked for reparse on the handle itself. Any failure refuses the operation. Automatic permanent deletion keeps same-handle identity verification.
- `e9a43f4` desktop web quarantine management, one entry at a time: PC only (allow-list plus handler guard), strict confirmation, entry re-read from the inventory, identity sent as text because NTFS IDs/nanoseconds exceed JavaScript integer precision.
- `e9a43f4` web IT/EN labels now describe quarantine versus permanent deletion. The per-request Recycle Bin choice in manual cleanup (web and native) no longer overwrites the automatic cleanup preference; previously a manual permanent deletion silently made automatic cleanup permanent.

## Validation (GitHub Actions, job logs inspected)
- Selective [51118980641](https://github.com/xeenz99/MyCinema/actions/runs/51118980641) and full [51120889864](https://github.com/xeenz99/MyCinema/actions/runs/51120889864), both on `e9a43f4`: piano, windows, giro, web 390/412/schermate, risultati green; Android and installer skipped (release branch only).
- Windows executes the real ancestor rename race with positive control, junction refusal, isolation/restore/delete and collisions. Web job executes authorization, stale/rounded identity and preference regressions; Edge executes the dialog fixture.
- Local runs before the owner's CI-only instruction were diagnostic, not acceptance evidence. Owner rule: official tests run on GitHub Actions only.

## Pending, already allocated to existing sessions (not certified by CI)
- Physical acceptance: Windows restore recovery, independent backup disk, native/device checks, real Jellyfin `.ignore` behaviour. Keep automatic deletion disabled on the owner PC until accepted.
- F25.01 (session 9): a restored video still marked watched becomes eligible for quarantine again at the next cleanup cycle; recoverable, but restore should also protect it. Processed quarantine folders remain listed as unverifiable. No unattended purge.
- Libraries reached through junctions, mounted folders or reparse-tagged cloud folders are refused by quarantine (fail-closed).

## Blockers/unknowns
- None for session 1. Local PC/worktree not accessed. No unpublished commits.

## Next action — session 1 player (analysis only so far, no code)
1. 24.03: `core/ui_web.py` series detail assigns `pct` only to the single selected resume episode, so another partially watched episode loses its bar after switching. Expose progress for every unambiguous partial episode of the profile, keep one resume target, add regression.
2. 24.05: cause not confirmed. Candidates: at <=600 CSS px the PC player hides volume and places the settings panel below the clipped viewport; `min_size=(1000, 640)` may exceed half the screen and push controls off-monitor when snapped. Add width regression in CI before correcting.
3. Reuse existing F25.03 regression; then session 2 Home 2.0.
