# Beta 22 — note di rilascio (bozza non pubblicata)
Versione correttiva, senza nuove funzioni. Validazione automatica mirata completata nelle sessioni 1–5; collaudo fisico e gate finale ancora necessari.

## Cosa provare
- Player: spostamento della riproduzione, pausa/ripresa e recupero dopo errori.
- Interfaccia: pulsante indietro, filtri, badge, locandine, stagioni, metadati e aggiornamento degli episodi visti.
- Android: navigazione durante rallentamenti di rete e comandi PiP.
- PC: bordo in fullscreen.
- Raccolta: riconoscimento serie e titoli ufficiali, trasferimenti verificati senza sovrascrittura, recupero della coda e aggiornamento Home per acquisizione.

## Checklist fisica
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
- [ ] Sessione 7: gate invariato 12/12, migrazioni/rollback 1.7.3/1.7.9/latest, installer/APK, esclusione AI Doctor e verifica pacchetti.

## Package acceptance (before release)
- Inspect actual Windows installer payload and APK contents; AI Doctor must not be included. Verify hashes, expected signing status and version; retain evidence. Build configuration alone is not proof of exclusion.
- Keep integrated mandatory gate unchanged; no merge or release without authorization.

- [x] Isolated file recovery: 48/48 copied, zero SHA-256 differences, 3/3 SQLite integrity checks OK. Actual application restore and migration still pending.

## Evidence
Mandatory targeted CI: [session 1–2](https://github.com/xeenz99/MyCinema/actions/runs/50588752598), [session 3](https://github.com/xeenz99/MyCinema/actions/runs/50590846373), [session 4](https://github.com/xeenz99/MyCinema/actions/runs/50618046938), [session 5 final](https://github.com/xeenz99/MyCinema/actions/runs/50625488380). Recorded as successful in checkpoint; skipped jobs are not passes. Physical acceptance pending. No release authorization.

## Final package acceptance

Historical Android signing evidence: runs [50484823758](https://github.com/xeenz99/MyCinema/actions/runs/50484823758) and [50616743201](https://github.com/xeenz99/MyCinema/actions/runs/50616743201) both passed signing-key preparation, build and artifact upload; logs show fallback warning only in script, not emitted. Subsequent artifact comparison: embedded APK v2 signer SHA-256 matches between the actual published beta.21 artifact and the earlier development APK (still beta.21): `e135c8efd6d54b0413180539bf1b1a3506c47e47b17300d20a657937ac242255`. Both artifact ZIP hashes match GitHub's digests; this is not full signature verification and does not establish continuity of the final candidate. Historical Windows Setup has no Authenticode certificate table. Final acceptance: inspect candidate APK with apksigner verify --print-certs and compare SHA-256 signer certificate with published beta.21; verify installer/APK SHA-256, actual package inventory including embedded Python modules for AI Doctor exclusion, and unchanged integrated 12/12 gate. Do not uninstall existing Android app to bypass signing mismatch.
