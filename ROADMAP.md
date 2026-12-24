# MyCinema — roadmap to 1.8.0
Open work only. Rules: [AGENTS.md](AGENTS.md). Current status and next step: [checkpoint](docs/STATO_LAVORI.md). Restarted from scratch by the owner on 24 Dec 2026: everything planned before is in the [previous version](https://github.com/xeenz99/MyCinema/blob/fe89517/ROADMAP.md) and comes back only if he asks or the audit finds it.
Separate documents: [tests](ROADMAP-PROVE.md), [security S1–S10](ROADMAP-SICUREZZA.md), [compliance](docs/CONFORMITA.md), [iPhone](docs/APP_IPHONE.md).

| Version | Scope |
|---|---|
| beta.31 | The list below, in progress |
| Then | Audit of the whole application; correction of what it finds and of any bug reported later |
| beta.32 | Away from home without Tailscale |
| 1.8.0 stable | Several profiles at the same time, final security check, explicit owner approval |

Findings of the owner come before new features. Security, authentication, data isolation, history and backup take priority in every lot. No merge, tag or release without the owner.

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

## Beta.32
- **Away from home without Tailscale (owner request, 23 Dec; beta.32, owner decision 24 Dec 18:02):** MyCinema handles the remote connection itself. First check the owner line (public IPv4, IPv6 or carrier NAT). Idea to assess: pairing at home exchanges keys, then a direct encrypted connection (IPv6 or a router port), with a pinned certificate and only paired devices accepted; behind carrier NAT a relay is needed, which costs. The PC would be reachable from the internet: threat model and tests before any release. Tailscale stays until the replacement is proven. Owner line: Iliad fibre, public IPv4 shared by port range (MAP-E), full address on request, IPv6; to verify on the line.
- **Queue of movies (owner idea, 24 Dec; beta.32, owner decision):** made on the PC from the library, add, remove and reorder, watched on the chosen device.

## 1.8.0 stable
- Several profiles at the same time: own watched marks, resume points and session on more devices together; revocation, separate backup and restore ([study](docs/PROFILI_MULTIPLI.md)).
- Final security check.
- Left out for now by the owner: licences, final name, TMDB agreement, trial period. Needed again before any sale or promotion.
