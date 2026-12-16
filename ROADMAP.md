# MyCinema

Il ramo attivo è hardening/stabilita-1.7.x. Questa roadmap aggiorna il [piano iniziale](PIANO_SVILUPPO.md) e la [roadmap storica](docs/ROADMAP_CONDIVISA.md). Per le regole operative vale [AGENTS.md](AGENTS.md).

P1 stabilità e sicurezza · P2 sincronizzazione · P3 prestazioni · P4 esperienza d’uso · P5 nuove funzioni.

## Completato

- **P1** Backup con verifica di integrità, recupero delle impostazioni e ripristino protetto. Vedi le [procedure](docs/PROCEDURE_BACKUP_RIPRISTINO.md).
- **P1** Avviatore versionato, prove di ritorno alla versione precedente e avviso dell’installer per chiudere MyCinema.
- **P2** Invio della posizione di riproduzione a Jellyfin e aggiornamento degli elenchi dopo la pulizia.
- **P4** Profili, pagina Generi con filtri, impostazioni in sezioni e web app installabile.
- **P4** Schermo intero sul PC e blocco dello zoom involontario su Android, web e player fino alla beta.10.

- **P1** Dodici prove mirate su migrazione, coordinatore, finestra del player e sottotitoli.

## In sviluppo

- **P1** Beta.11 con protezione dei registri, prova completa Windows e pubblicazione congiunta di installer e APK. Aggiornamenti dalla 1.7.3, dalla 1.7.9, dall’ultima stabile e dall’ultima beta.

## Pianificato

- **P1** Verificare la chiusura dei processi e i limiti di attesa.
- **P1** Collaudare profili, revoca delle sessioni e recupero dei dati su PC e telefono reali. Verificare il rollback della candidata e le segnalazioni prima della stabile 1.8.0.
- **P2** Verificare la ripresa della sincronizzazione dopo perdita della rete o interruzione ADB, con controllo di duplicati e progressi.
- **P3** Misurare cache, scansioni e consumi a riposo. Valutare la riduzione delle dipendenze video.
- **P4** Documentare il player e verificare qualità in rete lenta e schermo intero su iPhone. Completare la copertura web prima del ritiro delle vecchie pagine.

## Idee future

- **P5** Sottotitoli italiani dal player, statistiche periodiche e notifiche delle uscite.
- **P5** Telecomando TV, invio DLNA e tema Jellyfin rimovibile.
- **P5** Analisi dei duplicati senza eliminazioni automatiche e download da fonti autorizzate.

## Problemi aperti

- **P1** Le migrazioni già marcate come concluse dalle versioni precedenti non vengono ripetute automaticamente. Valutare una verifica in sola lettura prima di proporre il recupero.

## Resoconti

### 16 dicembre 2026 · Preparazione

- **P1** Regole permanenti inviate, roadmap ricostruita e candidata beta.11 preparata. Nessuna nuova pubblicazione in questa fase. Attesi i risultati del collaudo e della compilazione Android su Windows.
