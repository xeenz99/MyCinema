# Compliance inventory and monetization feasibility (23 Dec 2026)

Technical review, not legal advice. Sources read on 23 Dec 2026; recheck before any commercial use.

## Verdict
Do not enable ads or paid features yet. The blocking item is TMDB: free access covers non-commercial use only. Voluntary donations without unlocked features are the lowest-risk option, still to be confirmed with TMDB.

| Item | Finding | State |
|---|---|---|
| TMDB | Commercial use needs a license from its sales team ([FAQ](https://developer.themoviedb.org/docs/faq)); data cannot be cached over 6 months ([terms](https://www.themoviedb.org/api-terms-of-use)) | Notice added in Settings and responses older than 180 days deleted (beta.26). Exact notice in the information page of every app (beta.30). Open: approved logo, file to be downloaded by the owner from TMDB; age of posters and of metadata copied outside the TMDB cache |
| TVmaze | CC BY-SA, commercial reuse allowed with credit ([API](https://www.tvmaze.com/api)) | Credit added (beta.26). Share-alike effect on redistributed data to be reviewed |
| Jellyfin name and logo | Trademarks; third parties need permission, with limited exceptions ([branding](https://jellyfin.org/docs/project/branding)) | Only descriptive use; review store texts and icons. The optional theme changes the user's own server |
| FFmpeg (from beta.29) | GPL v3 build of the Jellyfin project, pinned and checked (`strumenti/scarica_ffmpeg.py`) | Installed as a separate program with its licence and the link to the exact source tag. Codec patents to review before any commercial use |
| Jellyfin software | GPL, commercial use not prevented; the project is openly anti-commercial ([policy](https://jellyfin.org/docs/general/community-standards/commercial-support)) | MyCinema talks to it over HTTP. Review whether installing it on the user's behalf counts as redistribution |
| OpenSubtitles, ntfy, Tailscale | Not reviewed | Open |
| Repository license | No LICENSE file: others have no explicit right to reuse the public code | Owner decision |
| Python packages | Read from package metadata: Pillow MIT-CMU, numpy BSD and others, OpenCV Apache 2.0, psutil BSD, **pystray LGPLv3** | The installer now adds `LICENZE_TERZE_PARTI.txt` with the texts of Python, every bundled package (indirect ones too) and hls.js; the build stops if a license is missing (`strumenti/raccogli_licenze.py`). pystray inside a frozen build carries extra obligations. PyInstaller bootloader and Android libraries (Compose, Media3, OkHttp, Coil, coroutines: Apache 2.0) notices still open |
| hls.js | License file shipped in `ui_web/vendor` | Done |
| Player sharpness | Own shader, no third-party code or model | Done |

## Options
1. **Donations** (link outside the app, nothing unlocked): simplest; ask TMDB for written confirmation.
2. **Premium module**: needs the TMDB license, a repository license decision, entitlement checks, refunds and consumer terms.
3. **Ads**: needs everything in 2 plus consent and privacy work; weakest fit with a local private library.

## Before the public stable release
- Third-party notices in the APK; replacement or compliance plan for pystray.
- Repository license.
- Qualified legal review if any money is involved.
