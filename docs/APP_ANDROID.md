# Native Android app — assessment (23 Dec 2026)
Status: proposal, no code yet. Screens change the look of the phone app: the owner sees them before they replace the current one.

## Today
The APK is a WebView container (about 1,070 lines of Java): every screen is the web app served by the PC. Native parts: address and Wake-on-LAN, brightness, volume, rotation, picture-in-picture, media notification. Without the PC there is no content, and there is no native download.

## Reusable on the PC
- Data already comes as JSON: `/api/home`, `/api/serie`, `/api/film`, `/api/extra`, `/api/pagina?nome=...`, `/img`, `/api/visto`, `/api/fai`, `/api/dispositivi`, `/api/video/*`. Same permissions as the phone web app: PC-only actions stay refused.
- Texts: `/traduzioni/*.json`, so both apps use the same words.

## To add on the PC
- Player: a device profile per client. The web profile only accepts H.264/VP8/VP9 in MP4/WebM, so MKV and HEVC are converted. A native player can read many of them as they are: the app declares what the phone really decodes, everything else keeps today's conversion.
- Session and origin checks for a client that is not a browser, without weakening the ones for browsers; session kept in the Android Keystore.
- Download endpoint with resume and size/hash, limited to library files; "keep only the next episodes" rule already requested by the owner.
- API version, so that an old APK and a new PC (or the reverse) say what to update instead of failing.

## Choices
Kotlin, Jetpack Compose, Media3 (ExoPlayer, MediaSession, downloads). Same package and signing key: it updates the installed app. The current web screens stay reachable inside the app until every screen has a native one.

## Lots
| Lot | Content | Result |
|---|---|---|
| A1 | Foundation: pairing, PIN, wake, navigation, Home, movie and series pages | First native screens |
| A2 | Player: direct play, audio, subtitles, resume, skip intro, next episode, PiP, notification | No web player on the phone |
| A3 | Film, Series, Anime, search, calendar, watched marks, watch on TV | Daily use fully native |
| A4 | Downloads and offline use, next episodes ready | Works without the PC |
| A5 | Settings and remaining pages, removal of the web screens | Fully native |

Stay on the PC only: library folders, Collection moves, cleanup, backup restore, Jellyfin setup, updates of the PC program.

## Risks to check on the real phone
DTS and Dolby Vision support, HDR colours, 4K bitrate over Wi-Fi and away from home, battery, updating over the installed APK. CI builds the APK and can test logic; the picture needs the phone.
