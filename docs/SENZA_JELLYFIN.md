# MyCinema without Jellyfin
Owner request, 23 Dec 2026: nothing in MyCinema should need Jellyfin. Census of the code the same day, then the lots. Each lot is complete by itself; Jellyfin stays usable until the last one and its data is never deleted.

## What still needs it
| Use | Where | Without Jellyfin today |
|---|---|---|
| Conversion: every video on PC and web app, files the phone or TV cannot read (DTS only, old codecs) | `core/player.py` | No video on the PC; phone and TV play only original files |
| FFmpeg and ffprobe, taken from its folder | `core/controllo_file.py` | No track reading, so no direct play either |
| Login: a MyCinema profile is a Jellyfin account | `core/profili.py`, `core/streaming.py` | Only the main profile |
| Watched marks and resume points made in Jellyfin apps | `core/compiti.py`, `core/visti.py` | Own registers already work; only the Jellyfin apps stay out |
| Intro and credits (Intro Skipper) | `core/streaming.py`, `core/player.py` | No skip buttons |
| Playback statistics (Playback Reporting) | `core/ui_web_pagine.py` | Watched marks only |
| "Watch on another device", sleep mode, move playback | `core/streaming.py` | Missing |
| Seek previews, collections, themes, server care | `core/streaming.py`, `core/pc_leggero.py`, `core/tema_jellyfin.py` | Not needed any more |

## Lots, in order
1. **Own FFmpeg in the installer**: pinned build, checksum, licence notice; the one from Jellyfin only as a fallback.
2. **Own conversion**: segments made on request from the file (copy when the device reads the video, NVIDIA/Intel/AMD or CPU otherwise), audio choice, subtitles, HDR to SDR, stop when nobody watches. First beside Jellyfin with a choice in Settings, then default after the owner check.
3. **PC, web app, phone and TV on lot 2**: same session rules, limits and resume points.
4. **Intro and credits**: chapters first, then audio comparison between episodes of a season, at night and only on new files.
5. **Statistics** from MyCinema's own views; past data copied once from Jellyfin.
6. **Profiles** with a name and a PIN of MyCinema; existing ones keep their data.
7. **Watch on another device** between MyCinema apps (TV, phone, PC), sleep mode included.
8. **Jellyfin optional**: guided setup, texts and pages without it; import once for who comes from there.

## Risks to check
4K HDR conversion speed on the owner PC, seeking in copied video (cuts only on key frames), licences of the codecs in the FFmpeg build, installer size, updates from every version still supported.

## Progress (ships with beta.29, owner decision 23 Dec)
- 23 Dec: lot 1 in the installer workflow (`strumenti/scarica_ffmpeg.py`, one `ffmpeg` folder shared by all versions). Lot 2 engine `core/conversione.py`: pieces listed at once, made from the point watched, copy on the key frames of the MKV index or encoding (NVIDIA, Intel, AMD, CPU), HDR to SDR, subtitles read together with the video. Lot 3: PC and web player, phone and TV use it when Jellyfin is off or absent, or when chosen in TV and streaming > Comfort (off by default). `prove/prova_player_pc.py` plays, jumps, resumes and finishes a movie without Jellyfin.
- To check on the owner PC: 4K HDR on the graphics card, DTS and TrueHD, long sessions, disk use, more devices together. Not done yet: pieces for MP4 and AVI are encoded even when they could be copied.
- 23 Dec, evening (owner: "we must reach the point where Jellyfin is uninstalled"): lots 4 to 8. `core/segmenti.py` (chapters, then sound comparison with Chromaprint, one season at a time when nobody watches), `core/visioni.py` (viewing history per profile, filled by the resume points), `profili.crea_locale` (a profile is a name; no PIN yet), `core/dispositivi.py` with `/api/comandi` (a request kept open by TV, phone and browser: watch here, move, stop, "are you awake?"; an app stops asking when the PC does not answer, so it never keeps it awake), picture subtitles drawn by the engine, `core/autonomia.py` (`senza_jellyfin`: test the videos, copy from Jellyfin, stop calling it; reversible, Jellyfin is never touched).
- Every profile linked to Jellyfin must be copied while it is the active one, before uninstalling. The page names the missing ones.
- Later: the Jellyfin code can go when no supported version needs the way back.
