# iPhone app (ships as a trial with beta.30)
Native SwiftUI + AVPlayer, iOS 16+, no third-party library (`prove_app_iphone.py` checks it). Unsigned IPA from `.github/workflows/ios.yml` (artifact `MyCinema-iPhone`), signed by the owner with his own Apple ID (free: 7 days, renewed by AltStore or Sideloadly).

- `Pc.swift`: address, PIN, session in the Keychain sent as `Authorization: Bearer` (as the TV app), ticket for video and pictures, resume points kept in a file until the PC has them.
- `Player.swift`: one engine (`Motore`) and the shared layout: skip intro/credits, next episode, audio, subtitles, format, speed, mini window, lock.
- PC side: the word `apple` in `dispositivo`. Direct file only for MP4/MOV; otherwise MyCinema's own engine, never Jellyfin. H.264 is copied in MPEG-TS pieces, HEVC in MP4 pieces (`pezzo_mp4`), the rest is converted. AVPlayer gives up after 4 s without an answer: `PezzoInArrivo` sends harmless filler until the piece is ready.
- Test: `prove/prova_iphone.py` on a GitHub Mac: real server, real files, simulator (PIN, H.264, jump, language, subtitles, resume point, HEVC, converted file) and pictures of the screens in the log.

Needs the PC program of beta.30: older ones do not know `apple`.

Also done: calendar, suggestions, people and online titles, downloads (`Scarichi.swift`, prepared by `core/scarico_iphone.py`), orders from other devices and "are you awake?" (`Ascolto.swift`), alerts (`Avvisi.swift`), next connected movie, subtitle files next to the video, signing guide (`INSTALLA_IPHONE.md`).

Open: check on a real iPhone (HDR, sound, background alerts). Not possible without a paid Apple entitlement: waking the PC.
