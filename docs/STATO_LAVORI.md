# Active checkpoint — 1.8.0-beta.35 validation retry

- Main `hardening/stabilita-1.7.x`, base `d0062ee`. Owner authorized beta.35 only after all release checks. Defer nonblocking changes to beta.36.
- [Full CI 52022006288](https://github.com/xeenz99/MyCinema/actions/runs/52022006288) failed Android film and TV remote tests. Phone skipped. All migrations, installer and iPhone passed. No tag.
- Test-only fix. Reparse Android fixture from immutable text per request to isolate saga mutations. TV checks Down moves focus to the next Home row even when Details and poster share a route.
- 39 local Android/TV Python checks passed, Node focus simulation passed including no movement, lost focus and skipped row. Selector confirms full suite. Native Android and browser TV verification pending GitHub Actions.
- Next verify all push checks and migrations, three artifacts, no severe issues and confirmed separate backup before tagging this corrected candidate. Verify four prerelease packages after official publication. No workflow or runtime changes in this retry.
