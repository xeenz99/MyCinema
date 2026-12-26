# Active checkpoint — 1.8.0-beta.35 candidate

- Base `lavoro/1.8` at `9d3992b`, main `hardening/stabilita-1.7.x` at `5b6ed02`. Owner authorized beta.35 only after green CI and release checks. Defer remaining nonblocking work to beta.36 (ROADMAP.md).
- Includes Queue fallback preference, default off. Release metadata, notes and exact beta version registration only. No change to job or artifact requirements.
- [Development tests](https://github.com/xeenz99/MyCinema/actions/runs/52018318665) passed on cf3a00d. Queue diagnostics passed including separate disk-space rerun. Local version and release checks passed 37, real signed APK reserved for CI.
- Before integration verify [Queue CI](https://github.com/xeenz99/MyCinema/actions/runs/52020194506) and [iPhone](https://github.com/xeenz99/MyCinema/actions/runs/52018318673). Before tagging require successful main push and full package checks on the exact candidate, separate-volume backup and no blocking issues. Verify published prerelease and downloads. Physical device acceptance pending.
- No stable release. Do not include unrelated workspace edits.
