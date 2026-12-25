# Beta 22 — note di rilascio (pubblicata)
Versione correttiva, senza nuove funzioni. Validazione automatica integrale 12/12 completata sul main 40b5a2c; collaudo fisico e verifiche residue come da checkpoint.

## Cosa provare
- Player: spostamento della riproduzione, pausa/ripresa e recupero dopo errori.
- Interfaccia: pulsante indietro, filtri, badge, locandine, stagioni, metadati e aggiornamento degli episodi visti.
- Android: navigazione durante rallentamenti di rete e comandi PiP.
- PC: bordo in fullscreen.
- Raccolta: riconoscimento serie e titoli ufficiali, trasferimenti verificati senza sovrascrittura, recupero della coda e aggiornamento Home per acquisizione.

## Checklist fisica originale (historical plan; actual outcomes below)
Eseguire solo dopo autorizzazione e disponibilità del candidato. Registrare dispositivo, versione, esito, evidenza e anomalie. Prove condivise una sola volta, preferibilmente PC; non ripetere prove beta.21 già superate salvo regressioni interessate.
- [ ] PC/shared: indietro sopra copertina, badge Nuovo, Da recuperare, proporzioni Consigliati, stagioni lunghe, stelle/metadati, toggle Visto senza flash.
- [ ] PC: fullscreen senza bordo; nessuna nuova gesture double-click.
- [ ] Android S24: tap/drag seek in play e pausa, seek rapidi, Retry e ripresa corretta.
- [ ] Android S24: navigazione/filtri con rete lenta e recupero; ripetere per intermittenza.
- [ ] Android S24: PiP Play/Pause, notifica coerente dopo seek rapido e cambio video, rimozione notifica all'uscita.
- [ ] TV: completare la prova pendente di sincronizzazione Jellyfin (posizione e Visto).
- [ ] Web/mobile: filtri e controlli specifici, layout orizzontale; verificare sincronizzazione con PC senza ripetere prove condivise.
- [ ] Windows Raccolta: usare copie di prova, verificare collisioni senza perdita (anche file temporanei collegati o comparsi durante la copia), trasferimento interrotto e recupero, acquisizione indipendente durante download.
- [ ] Windows Raccolta: verificare carico NVMe/HDD e impatto playback solo con consenso; nessuna interferenza Jellyfin. Con copie di prova, verificare che due lavori pesanti non procedano contemporaneamente e che lo streaming mantenga la priorità.
- [ ] Raccolta: Solo Leveling e DAN DA DAN, alias/stagioni, titoli ufficiali e sottotitoli secondo preferenze; numerazione ambigua resta in revisione.
- [ ] Home: aggiornamento per singola acquisizione confermata, anche prima della fine della coda.
- [ ] Windows Raccolta: Annulla su copie di prova, collisioni, richieste ripetute e chiusura controllata; nessun file originale coinvolto.
- [x] Sessione 7: backup pre-beta riuscito e cartella presente su volume separato; 48/48 file leggibili e 3/3 database SQLite integri; recupero isolato verificato, copia temporanea rimossa; ripristino tramite applicazione e completezza ancora da verificare.
- [x] Sessione 7: CI obbligatoria integrale 12/12 e diagnostica 1/1 sul main 40b5a2c; migrazioni automatiche 1.7.3/1.7.9/1.7.14/beta.21, integrità pacchetti e firma APK v2 verificata indipendentemente.
- [x] Ispezione diretta installer: 1.249/1.249 SHA-256 interni, 2 archivi PYZ/1.035 moduli, 3 ZIP/323 voci; nessun indicatore diagnostica interna/Developer Edition. APK: nessun indicatore nei contenuti decompressi.
- [x] [Windows CI job 156312006292](https://github.com/xeenz99/MyCinema/actions/runs/50657263515/job/156312006292): backup 55/55, ripristino/rollback 8/8 su dati di prova (non ripristino fisico dei dati dell'utente).
- [ ] Conferma tramite apksigner ufficiale (non disponibile), ripristino tramite applicazione e collaudo fisico; pubblicazione già autorizzata e completata; official apksigner remains pending.

## Package acceptance (before release)
- Inspect actual Windows installer payload and APK contents; internal diagnostics must not be included. Verify hashes, expected signing status and version; retain evidence. Build configuration alone is not proof of exclusion.
- Keep integrated mandatory gate unchanged; no merge or release without authorization.

- [x] Isolated file recovery: 48/48 copied, zero SHA-256 differences, 3/3 SQLite integrity checks OK. Actual application restore and migration still pending.

## Evidence
Mandatory targeted CI: [session 1–2](https://github.com/xeenz99/MyCinema/actions/runs/50588752598), [session 3](https://github.com/xeenz99/MyCinema/actions/runs/50590846373), [session 4](https://github.com/xeenz99/MyCinema/actions/runs/50618046938), [session 5 final](https://github.com/xeenz99/MyCinema/actions/runs/50625488380). Recorded as successful in checkpoint; skipped jobs are not passes. Historical pre-release evidence; publication subsequently authorized and completed.

## Final package acceptance

Historical Android signing evidence: runs [50484823758](https://github.com/xeenz99/MyCinema/actions/runs/50484823758) and [50616743201](https://github.com/xeenz99/MyCinema/actions/runs/50616743201) both passed signing-key preparation, build and artifact upload; logs show fallback warning only in script, not emitted. Subsequent artifact comparison: embedded APK v2 signer SHA-256 matches between the actual published beta.21 artifact and the earlier development APK (still beta.21): `e135c8efd6d54b0413180539bf1b1a3506c47e47b17300d20a657937ac242255`. Both artifact ZIP hashes match GitHub's digests; this is not full signature verification and does not establish continuity of the final candidate. Historical Windows Setup has no Authenticode certificate table. Final acceptance: inspect candidate APK with apksigner verify --print-certs and compare SHA-256 signer certificate with published beta.21; verify installer/APK SHA-256, actual package inventory including embedded Python modules for internal diagnostics exclusion, and unchanged integrated 12/12 gate. Do not uninstall existing Android app to bypass signing mismatch.


## Physical acceptance — 20 Dec 2026, published beta.22
User-reported real-device results and screenshots; not independently executed. 38 examined: 23 pass, 5 partial, 7 fail, 2 deferred/inconclusive, 1 transferred to automated testing. Manual session closed with defects open, not full acceptance.
| # | Device | Result / evidence |
|---|---|---|
| 1 | Windows | PASS update/start |
| 2 | S24 | PARTIAL Back works, oversized; owned/unowned detail placement inconsistent |
| 3 | S24 | PASS Nuovo badge/rating |
| 4 | S24 | PASS Da recuperare cards/providers expand; missing count not verified |
| 5 | S24 | PASS Consigliati poster proportions |
| 6 | S24 | PARTIAL Simpson 38 seasons expanded, no collapse |
| 7 | S24 | PASS rating/metadata alignment |
| 8 | S24 | PARTIAL Visto toggle works, slight scroll displacement |
| 9 | Windows | PASS fullscreen border/controls |
| 10 | S24 | FAIL playing drag slow forward, session error backward; similar PC off-test error |
| 11 | S24 | PASS paused seek and fast Play |
| 12 | S24 | FAIL direct forward tap session error on first tap |
| 13 | S24 | PASS Retry correct position; subsequent seek slow |
| 14 | S24 | PARTIAL navigation/filter flashes; no genre filter in catalog tabs |
| 15 | S24 | PARTIAL offline Home Failed to fetch, TV list retained; automatic recovery works |
| 16 | S24 | PASS PiP Play/Pause |
| 17 | S24 | FAIL media notification absent during normal playback; PiP notification specifically not established |
| 18 | S24 | PASS PiP close stops audio/video |
| 19 | TV/Windows | PASS position sync nearly immediate, correct resume |
| 20 | TV/Windows | PASS Visto ~6s; removal reused prior user-confirmed test |
| 21 | iPhone PWA | PASS horizontal layout per prior user test; native iOS fullscreen player |
| 22 | Windows | DEFERRED collision test not safe on live library; 36 review items disappeared after destination change, returned only after manual Raccogli ora; original settings restored |
| 23 | Windows | FAIL Solo Leveling S1 not found online in Collection |
| 24 | Windows | FAIL Solo Leveling S2 same |
| 25 | Windows | PASS Solo Leveling catalog 12+13 episodes, titles available |
| 26 | Windows | FAIL DAN DA DAN catalog groups 24 episodes as one season |
| 27 | Windows | FAIL catalog episode 12 (2024) / 13 (2025) boundary; provider numbering reconciliation required, not year-only inference |
| 28 | Windows | PASS film acquired after ~5 min, Home immediate after move; no playback |
| 29 | Windows | PASS acquisition/Home update while other download ongoing |
| 30 | Windows | PASS observed fluid playback during download/acquisition; initial Jellyfin unavailable resolved by Retry, cause unknown |
| 31 | Windows | INCONCLUSIVE scan too fast to establish overlapping admission; no overlap observed |
| 32 | Windows | PASS file-check results displayed, 150/150 reported clean; defective detection not tested |
| 33 | Windows | PASS observed .mp4.temp retained in origin; series count 6 to 8 automatically; incomplete final-extension case untested |
| 34 | Windows | PASS Dragon Ball Super official titles/season naming observed |
| 35 | Windows | AUTOMATED ONLY per user; no manual collision/undo/interruption test |
| 36 | S24 | PASS new-arrival notifications |
| 37 | S24 | PASS acquisition count sync with PC |
| 38 | iPhone PWA | PASS acquisition count sync with PC |
Backup (proposed test 39, not counted): existing isolated 48/48 hash comparison and 3/3 SQLite checks; no live application restore. Verify isolated app restore/completeness via automated coverage; no manual live restore. Transfer 22/31 residual safety scenarios to automated coverage review, retain their historical outcomes. No manual duplicate, linked temp, late collision, interruption, undo, repeated requests or controlled shutdown on real media. No physical disk telemetry measurement. No private paths/screenshots committed.
