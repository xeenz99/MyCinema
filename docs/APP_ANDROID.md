# Native Android app
Status: complete (23 Dec 2026), no web screen left. Built and tested on GitHub, also on an emulated phone; the check on the owner phone is pending.

## Before (up to beta.28)
The APK is a WebView container (about 1,070 lines of Java): every screen is the web app served by the PC. Native parts: address and Wake-on-LAN, brightness, volume, rotation, picture-in-picture, media notification. Without the PC there is no content, and there is no native download.

## Reusable on the PC
- Data already comes as JSON: `/api/home`, `/api/serie`, `/api/film`, `/api/extra`, `/api/pagina?nome=...`, `/img`, `/api/visto`, `/api/fai`, `/api/dispositivi`, `/api/video/*`. Same permissions as the phone web app: PC-only actions stay refused.
- Texts: `/traduzioni/*.json`, so both apps use the same words.

## To add on the PC
- Player: a device profile per client. The web profile only accepts H.264/VP8/VP9 in MP4/WebM, so MKV and HEVC are converted. A native player can read many of them as they are: the app declares what the phone really decodes, everything else keeps today's conversion.
- Session and origin checks for a client that is not a browser, without weakening the ones for browsers; A1 needed no change: the app sends the same origin and shares the PIN session with the WebView, in the private storage of the app as before.
- Download endpoint with resume and size/hash, limited to library files; "keep only the next episodes" rule already requested by the owner.
- API version, so that an old APK and a new PC (or the reverse) say what to update instead of failing.

## Choices
Kotlin, Jetpack Compose, Media3 (ExoPlayer, MediaSession, downloads). Same package and signing key: it updates the installed app.

## Lots
| Lot | Content | Result |
|---|---|---|
| A1 | Foundation: pairing, PIN, wake, navigation, Home, movie and series pages | First native screens |
| A2 | Player: direct play, audio, subtitles, resume, skip intro, next episode, PiP, notification | No web player on the phone |
| A3 | Film, Series, Anime, search, calendar, watched marks, watch on TV | Daily use fully native |
| A4 | Downloads and offline use, next episodes ready | Works without the PC |
| A5 | Settings and remaining pages, removal of the web screens | Fully native |

Stay on the PC only: library folders, Collection moves, cleanup, backup restore, updates of the PC program.

## Risks to check on the real phone
DTS and Dolby Vision support, HDR colours, 4K bitrate over Wi-Fi and away from home, battery, updating over the installed APK. CI builds the APK and can test logic; the picture needs the phone.

## How it works now
- `AppActivity` holds every page (navigation keys such as `film/<id>`, `serie/<id>`, `titolo/film-<tmdb>`, `calendario`), `PlayerActivity` the video. Only `AppActivity` can be opened by other apps.
- `Pc.kt` is the only place that talks to the PC; the PIN session is kept by the app (`SessioneApp`, taken over once from the old WebView), sent to the chosen address only and redirects are refused.
- Video: the phone declares its decoders to `/api/riproduci`; original file from `/api/scarica` when possible, otherwise conversion by MyCinema. After a decoding error it asks once for a conversion.
- `Scarichi.kt`: system DownloadManager, private folder, resumable. "Next episodes ready" removes only what it downloaded by itself and only after the PC knows it was watched.
- Downloads are chosen on the phone (beta.30; the PC no longer copies videos by itself). For a series the sheet asks: this episode, the next ones, a season. `Cavo.kt`: with the option on (PC Settings › Phone and TV) and USB debugging allowed, the PC opens `adb reverse` 47673 → 47672 and downloads go through the cable; an HMAC handshake proves both ends before any request. Without cable they continue on Wi-Fi.
- Player panels: «Audio and subtitles» (labelled button, always lists both and says when there is only one language or no subtitles) and the gear (picture, camera cutout, speed, orientation, auto skip). Subtitle files next to the video (`core/esterni.py`) are sideloaded, not yet in offline downloads.
- Alerts (`Avvisi.kt`, beta.30): the app shows them itself, no third party. A JobScheduler round every 15 minutes (Android's minimum) asks `/api/avvisi?dopo=<id>`, which does not count as using MyCinema, so the PC may sleep. ntfy is an optional outside service, off by default and never contacted while off; when on, the app does not repeat its alerts. Owner rule (24 Dec): MyCinema stays free of third-party tools, they can only be a choice.
- Camera cutout: `coperta()` moves the picture only when the cutout would cover it; choice shown only on screens that have one.
- `Visioni.kt`: queue of views kept on the phone, sent to `/api/posizioni`; the newest view wins, times are compared with the clock difference.
- Update of the app (beta.38): `AggiornaApp.kt` with `/api/app` and `/api/app_pacchetto`; the package is the one published with the version installed on the PC, checked on both sides, installed by Android after the user confirms.
- "Mark as watched" reaches the PC after the undo time, or at once when leaving the app.

## Tests
- `android/app/src/test`: data, connection against a local server, offline queue, downloads, player rules, real screens drawn without a phone. Every job "App Android".
- `prove/prova_telefono_android.py`: the APK that gets published, on an emulated Android 14 phone with the real PC server and synthetic videos: PIN, playback, resume, unreadable file, download, PC off, sync afterwards. A failure blocks the release, like any other job of the complete run.
- `prove/prove_app_android.py`: fields, actions and texts shared with the PC.
- `immagini=true` writes the pictures in the log.
- Only the real phone can tell: DTS, Dolby Vision, HDR colours, 4K over Wi-Fi, battery, update over the installed APK, Wake-on-LAN.
