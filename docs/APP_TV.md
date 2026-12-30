# Samsung TV app
Status: complete for a first test version (23 Dec 2026), shipped with beta.29. Tried with a simulated Samsung player; picture, sound, HDR and speed can only be checked on the owner TV (UE50U8090FUXZT, 2025).

## How it works
- `tv/`: packaged Tizen web app, plain scripts, no framework. Screens: Home, search, Series, Anime, Film, title pages with episodes, settings, player. Remote control only: `js/fuoco.js` moves the focus.
- The TV player (AVPlay) reads the original file from the PC. DTS and TrueHD are not declared, so those files are converted by MyCinema. A file refused by the TV is asked once more, converted.
- Resume points, watched marks, intro and credits are the ones of MyCinema, shared with PC and phone.

## Pairing and access
- The TV looks for port 47672 on its own /24 network, or takes a typed address, then shows a code. The owner allows it on the PC (Settings, Phone), only if the code is the same. Requests: 10 minutes, one per device, at most 5.
- `POST /api/tv` gives code and secret; `GET /api/tv?segreto=` gives the session once, after the approval. The approval is a PC-only action.
- The session is one of the usual revocable ones (fingerprint stored, tied to the profile, 365 days) and travels in `Authorization`, never as a cookie. No credentialed CORS; cookie and Origin rules of browsers are unchanged.
- Videos and posters use a ticket derived from the session: read-only, four paths, ends with the session or when MyCinema restarts.

## Package
`python strumenti/pacchetto_tv.py` makes `MyCinema_TV_<version>.zip`: unsigned `.wgt`, `INSTALLA.cmd`, `ISTRUZIONI.txt`. Samsung wants a certificate tied to the TV and to the owner's Samsung account: the script signs and installs with Tizen Studio on the PC.

## Update from the PC (beta.38)
`core/aggiorna_tv.py`: the TV says its version with `/api/comandi` (older apps do not, and count as old). With the app open and behind, Settings › Phone and TV shows one row with «Update»; a notification says it once per version. PC-only action, never with a video open. It takes the official zip of the version installed on the PC (digest checked), signs the app with the owner's Tizen Studio profile («MyCinema», otherwise the active one), installs it, opens it again and closes the connection it had opened. It never removes the app and never turns developer mode on. The old way (`INSTALLA.cmd`) still works.

## Tests
- `prove/prove_aggiorna_tv.py`: versions, order of the steps, every failure, real `.bat` quoting on Windows. TV and Samsung tools are simulated.
- `prove/prove_app_tv.py`: pairing, what each credential opens, revocation, texts, package.
- `prove/prova_app_tv.py`: the app driven with the remote keys in Chrome, real PC server and real files (job `android / tv`).

## Limits of the Samsung player
- Black bars: apps can fit or stretch the picture, not cut it (`setVideoRoi` is only for commercial displays). When the bars are inside the video, `core/conversione.py` sends the same video with a different visible area (no encoding, HDR kept), so stretching works; "fill" also hides the edges, only if chosen. Twenty moments of the film are checked; when they differ (WandaVision, IMAX scenes) `core/proporzioni.py` looks at every key frame once, in the background, and keeps the stretches with their own bars. Each stretch is sent with its own visible area (`Conversione.ritagli`, one FFmpeg round per stretch, never encoded) and only from a key frame: where the change falls between two of them the smaller bars win, so no real picture is cut. HEVC with open groups holds the last picture for a few frames at a change. Until the video has been examined the largest picture wins, as before. How a real TV handles the change of measures in the middle of a stream still has to be seen.
- Smoothness: the picture is drawn by the TV from the original file, the app only draws the commands. Films have 24 frames a second and this panel has 60 Hz.

## To check on the TV
Installation, 4K HDR, Dolby audio, subtitles inside the file, seek speed, home button and return, a movie with DTS.

## Not included
Calendar, Collection, statistics, trailers, sharpness, external subtitle files for original files, wake of the PC.
