# Active checkpoint — 1.8.0-beta.36

- Branch `lavoro/beta36`; released base `bddb4c9ebb5315669779104ba509b633bcb2316c`; parent `f63d6ff06c15bc3c85eebcda501c163fcac58da2`. Beta.35 publication workflow [52029458044](https://github.com/xeenz99/MyCinema/actions/runs/52029458044) reported green.
- Goal: owner P0 episode resume ordering. Report: E2/E8 both visible, E2 preferred; real progress E11, E8 possibly manually selected.
- Completed in this commit: shared Home/detail selection now compares valid timestamps of partials and next-episode suggestions, preserving availability, residual/legacy rules and the chosen episode's existing point. Regression exercises E2/E8/E11, intentional earlier replay, one Home card and unchanged stored points/history. No storage migration or reset change.
- Validation: source review only; automated GitHub push CI pending, no physical tests. No local worktree changes in this batch.
- Pending: inspect CI jobs, check native/offline and TV/web reconciliation, manual selection/reset and recovery from actual saved history without inferring missing progress. No PC access, merge or publication.
- Next: verify this commit's push CI; fix any failures before progressing. Remaining beta.36 work: ROADMAP.md.
