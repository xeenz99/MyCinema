# Beta 26 — test system audit (23 Dec 2026)
Read-only baseline for Q26.01–07 at `aff872c`. No test, selector, workflow or gate changed; no CI started. Nothing proposed below is active.

## Measured baseline
- 996 unittest cases in 66 modules, plus 14 standalone scripts, Edge measurements and the classic UI tour. CI log: 996 run, 4 skipped.
- Last 300 `prove.yml` runs since 20 Dec: 247 green, 50 red, 3 cancelled. Causes of the 50 not classified one by one.
- Complete run: about 7–8.5 min. Slowest jobs (five complete runs): `web (schermate)` 362–481 s, `windows` 325–392 s, `web (390/412)` 192–258 s, `giro` 155–174 s. Dependency install costs 22–39 s in each job.
- Inside `windows`: unit tests 100–120 s, `prove_windows.py` 141–160 s.
- Coverage (Linux, line+branch, `prove_windows.py`, Edge and UI tour excluded, so a lower bound): 53% overall; core/visti 91%, player 85%, raccolta 77%, backup 77%, pulizia_visti 55%, streaming 54%, ui_web_pagine 47%, android 31%. Never executed here: core/sincronia_sub, ui/finestra, ui/sincronizza_ui. Unmeasured is not untested.
- Mutation sample: 160 single random mutants on covered lines of 16 core modules (seed 26), run against the test modules that reach the line. 107 detected (67%), 53 survived; survivors confirmed by a second run with a clean bytecode cache; unmutated control green. Some survivors are equivalent or harmless. Weakest: catalogo 3/10, impostazioni 4/10, media 4/10. Strongest: backup 9/10, ui_web_pagine 9/10.

## Findings
| ID | Priority | Finding |
|---|---|---|
| AP26.01 | P0 | A known defect is printed while the run stays green: `test_hulk_post_collection_approval_and_jellyfin_history` logs `single_card: False, watched: False, poster: False`. The duplicate Hulk card was visible in the CI log before the owner saw it. Same pattern in the F25.04 snapshot test. Known defects need an explicit registry that fails when unexpected. |
| AP26.02 | P0 | Safety conditions survive mutation: "it went on while you slept" guard in `pulizia_visti` line 180 (correction: only the list offered for manual deletion; the automatic path was already tested); destination ownership choice in `sincronizza` line 475; JSON validity in `rollback` line 188; principal-profile preferences in `impostazioni` lines 192–249. |
| AP26.03 | P1 | Tests check the attribute, not what is seen: "Next episode" has `hidden` set but CSS keeps it visible for movies (CK26.03). Assert computed visibility for every conditional control. |
| AP26.04 | P1 | About 116 of 996 cases only compare source text (heuristic; highest: backup 28, accessibilita_web 26, percorsi_profili 20). They break on harmless rewrites and can pass with broken behavior. Convert the critical ones; remove none. |
| AP26.05 | P1 | Fixtures are too clean: none of the 25 checkup findings was blocked. Add a "real library" fixture: bilingual duplicates, missing genres, in-progress episode, absolute versus split seasons (Dan Da Dan), provider returning nothing (Solo Leveling), long plots. |
| AP26.06 | P1 | The gate depends on external services: `prove_windows.py` uses real ntfy and TVmaze. Correction (23 Dec): a network error or 5xx already skips the check, so an outage leaves the run green with the check not executed; other replies can still turn it red. |
| AP26.07 | P1 | Unstable measurement: run 51145957634 failed at 390 px (`KeyError: overflowOrizzontale`) while 51145954770 on the same commit passed. |
| AP26.08 | P2 | Why development runs look complete: unclassified files force the full plan (`core/qualita.py`, `controllo_file.py`, `analisi_video.py`, `prove_qualita.py`, `prove_callback_errori.py`), one change in `ui_web/app.js` selects 14 of 16 groups, and most beta.25 runs were launched as complete. |
| AP26.09 | P2 | Seven visual groups run in series inside one job, which decides the total time. Output is buffered (249 s without a line), so the slow page cannot be identified. |
| AP26.10 | P2 | `prove-affidabilita-dati` and `prove-ciclo-vita` repeat scripts already in the main suite. They run in parallel and do not lengthen the wait. |

## Proposed order
1. **Effectiveness (tests only):** AP26.01–05, reproducing CK26 defects before their fixes; repair AP26.07; opt-in mutation script with the same seed.
2. **Selection (tests only):** classify the missing files; print time per page.
3. **Speed (workflow, needs approval):** split `web (schermate)` into parallel groups and give `prove_windows.py` its own job, same tests and gates. Estimate 4.5–5.5 min instead of 7–8.5, not measured; more runner minutes.
4. **Independence (gate, needs approval):** simulated ntfy/TVmaze in the mandatory run, real services in a separate non-blocking check.
5. Compare before and after: test IDs, coverage, mutation sample, duration. Any loss reverts the step.
Not proposed: removing tests, lowering thresholds, automatic exclusions.
