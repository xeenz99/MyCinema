# Samsung TV app
Status: complete for a first test version (23 Dec 2026), shipped with beta.29. Tried with a simulated Samsung player; picture, sound, HDR and speed can only be checked on the owner TV (UE50U8090FUXZT, 2025).

## How it works
- `tv/`: packaged Tizen web app, plain scripts, no framework. Screens: Home, search, Series, Anime, Film, title pages with episodes, settings, player. Remote control only: `js/fuoco.js` moves the focus.
- The TV player (AVPlay) reads the original file from the PC. DTS and TrueHD are not declared, so those files go through the Jellyfin conversion. A file refused by the TV is asked once more, converted.
- Resume points, watched marks, intro and credits are the ones of MyCinema, shared with PC and phone.

## Pairing and access
- The TV looks for port 47672 on its own /24 network, or takes a typed address, then shows a code. The owner allows it on the PC (Settings, Phone), only if the code is the same. Requests: 10 minutes, one per device, at most 5.
- `POST /api/tv` gives code and secret; `GET /api/tv?segreto=` gives the session once, after the approval. The approval is a PC-only action.
- The session is one of the usual revocable ones (fingerprint stored, tied to the profile, 365 days) and travels in `Authorization`, never as a cookie. No credentialed CORS; cookie and Origin rules of browsers are unchanged.
- Videos and posters use a ticket derived from the session: read-only, four paths, ends with the session or when MyCinema restarts.

## Package
`python strumenti/pacchetto_tv.py` makes `MyCinema_TV_<version>.zip`: unsigned `.wgt`, `INSTALLA.cmd`, `ISTRUZIONI.txt`. Samsung wants a certificate tied to the TV and to the owner's Samsung account: the script signs and installs with Tizen Studio on the PC.

## Tests
- `prove/prove_app_tv.py`: pairing, what each credential opens, revocation, texts, package.
- `prove/prova_app_tv.py`: the app driven with the remote keys in Chrome, real PC server and real files (job `android / tv`).

## Limits of the Samsung player
- Black bars: apps can fit or stretch the picture, not cut it (`setVideoRoi` is only for commercial displays). So the formats are original, half stretch and full stretch; cutting the edges needs our own conversion (`SENZA_JELLYFIN.md`). Bars that are part of the video cannot be removed.
- Smoothness: the picture is drawn by the TV from the original file, the app only draws the commands. Films have 24 frames a second and this panel has 60 Hz.

## To check on the TV
Installation, 4K HDR, Dolby audio, subtitles inside the file, seek speed, home button and return, a movie with DTS.

## Not included
Calendar, Collection, statistics, trailers, sharpness, external subtitle files for original files, wake of the PC.
