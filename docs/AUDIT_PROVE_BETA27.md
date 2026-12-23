# Beta 27 — test system audit (23 Dec 2026)
Question: why did 1050 green tests miss the defects seen the same day on the owner PC? Baseline: beta.26 code (`d9cc10c`). Previous audit: [beta.26](AUDIT_PROVE_BETA26.md).

## Findings
| ID | Priority | Finding | Action |
|---|---|---|---|
| AP27.01 | P0 | Every answer in the page tests is immediate and arrives in order: late answers covering another page were impossible to see. | Explorer with slow answers on every page |
| AP27.02 | P0 | Seven tests printed a defect and stayed green (cleanup not rescheduled, stale window command). One explains an owner report of 22 Dec. Same pattern as AP26.01, not fully removed then. | Assertions with an entry in `difetti_noti.py` |
| AP27.03 | P0 | Tests used the data folder of who runs them (75 cases) and the page tests wrote `Backup MyCinema` in the root of the disk, shared between runs. Two parts run together failed for this reason. | `prove/__init__.py`, own backup folder, guard test |
| AP27.04 | P1 | Two backup tests passed for the wrong reason: their fake no longer accepted the arguments of the real function, and the resulting error looked like the expected one. | Fakes accept and forward the real options |
| AP27.05 | P1 | No test opened the interface without a library folder. | Empty-profile exploration |
| AP27.06 | P1 | No rule compared two pages: Calendar said nothing was missing while the lists said 44. | Contradiction test; general rules on duplicates, waiting, broken text, width, JavaScript errors |
| AP27.07 | P2 | About 43 tests only read source text (26 in `accessibilita_web`); 116 by the wider count of the previous audit. | Open: convert when the code they read changes |

No test without any check. No test removed, no threshold lowered.

## Self-improvement: what is automatic
1. `esplora_app.py` reads the pages from the application, so new ones are covered at once. It walks at random with a seed, applies general rules and prints the steps of a failure.
2. A seed that finds a defect goes into `semi_esplorazione.json` and is repeated in every run.
3. `audit_mutazioni.py` breaks the code on purpose and lists what no test notices.
4. A defect stays registered until fixed; a fixed one fails until its entry is removed.

Not automatic, by owner rule Q26.07: changing rules, thresholds or exclusions, removing tests, accepting a failure.

## Result on the beta.26 code
In six new random walks the explorer found, without being told, the duplicated movie card and two pages covered by a late answer. Ten defects are now reproduced: CK27.01, 02, 04, 05 (three forms), 09, 10, 11, B1. Not reproduced here: CK27.03, 06, 07, 08 (tests come with their correction).

Cost: about 75 seconds more in the unit job, measured locally.
