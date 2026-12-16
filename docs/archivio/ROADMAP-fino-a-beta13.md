# Roadmap precedente · archivio

Pianificazione storica sospesa dopo la beta.13. Nessun blocco qui elencato si riavvia automaticamente.

# MyCinema

Il ramo attivo è hardening/stabilita-1.7.x. Questa roadmap aggiorna il [piano iniziale](PIANO_SVILUPPO.md) e la [roadmap storica](docs/ROADMAP_CONDIVISA.md). Per le regole operative vale [AGENTS.md](AGENTS.md).

P1 stabilità e sicurezza · P2 sincronizzazione · P3 prestazioni · P4 esperienza d’uso · P5 nuove funzioni.

## Decisione attiva del 16 dicembre 2026 — AI Doctor interno

L’utente ha approvato l’anticipo di AI Doctor nella Developer Edition privata dopo la beta.13 e il nuovo audit, potenzialmente prima della 1.8.0 stabile. Non è un requisito bloccante della stabile e non va incluso nei pacchetti pubblici. La nuova roadmap dovrà definire e sottoporre ad approvazione i blocchi: diagnostica leggera, controlli dei sottosistemi, regressioni, report, Ollama opzionale e analisi delle schermate. Si applicano i vincoli di risorse, riservatezza, separazione dei pacchetti e verifiche descritti in [AGENTS.md](AGENTS.md).

Stato: da pianificare dopo l’audit; implementazione non avviata. Questa decisione sostituisce la precedente collocazione esclusiva nella 1.9.0 e va conservata durante l’archiviazione della roadmap storica. Le restanti sezioni sotto sono storiche ove in contrasto con AGENTS.md.

## Completato

- **P1** Backup con verifica di integrità, recupero delle impostazioni e ripristino protetto. Vedi le [procedure](docs/PROCEDURE_BACKUP_RIPRISTINO.md).
- **P1** Avviatore versionato, prove di ritorno alla versione precedente e avviso dell’installer per chiudere MyCinema.
- **P2** Invio della posizione di riproduzione a Jellyfin e aggiornamento degli elenchi dopo la pulizia.
- **P4** Profili, pagina Generi con filtri, impostazioni in sezioni e web app installabile.
- **P4** Schermo intero sul PC e blocco dello zoom involontario su Android, web e player fino alla beta.10.
- **P1** Dodici prove mirate su migrazione, coordinatore, finestra del player e sottotitoli.
- **P1** [1.8.0-beta.11](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.11) pubblicata con protezione dei registri, migrazione ripetibile e pubblicazione congiunta dei pacchetti dopo le prove di aggiornamento.
- **P1** [Beta.12](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.12) pubblicata dopo le tre [verifiche prioritarie](docs/STATO_LAVORI.md). Player allineato, mancanti distinti dai presenti da vedere e storico separato dalla disponibilità. Verificati Dexter e Sakamoto Days con dati di prova.
- **P1** Chiusura della Raccolta ripetibile, confronto numerico beta < RC < stabile e [prove di aggiornamento e ritorno](https://github.com/xeenz99/MyCinema/actions/runs/49898176324) su Windows.
- **P2** Copie Android isolate con verifica di dimensione e conferma della scrittura. Ripartenza dopo una disconnessione verificata in simulazione.

## In sviluppo

- **P1** Monitoraggio della beta.12 e collaudo con dispositivi reali. Verificare l’installazione effettiva sul PC prima della prima RC.
- **P5 · Bassa** Blocco 24 sospeso fino al nuovo regolamento operativo dell’utente.

## Pianificato

- **P1** Dopo l’installazione verificata della beta.12 passare a v1.8.0-rc.1 fino a rc.9. Se occorre proseguire passare alla 1.8.1. Per la 1.9.0 usare beta.01, beta.02 e così via. Vedi [procedura](docs/ISTRUZIONI_AUTONOME.md).
- **P1** Per la stabile 1.8.0 attendere anche il «pubblica» dell’utente, oltre ai controlli e alle 48 ore.
- **P5 · Bassa** Rimozione della migrazione da DeviceDesk – 1.9.0, Bassa.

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

### 16 dicembre 2026 · Aggiornamenti

- **P1** Aggiornato AGENTS.md fino al punto 18. Le prove del [collaudo Windows](https://github.com/xeenz99/MyCinema/actions/runs/49831986665) hanno confermato il passaggio dalla 1.7.3, dalla 1.7.9, dalla stabile 1.7.14 e dalla beta.10. Le ultime tre verifiche controllano anche l’impronta dell’eseguibile conservato per il ritorno alla versione precedente.
- **P1** Corrette la registrazione prematura del completamento della migrazione e la scrittura in chiaro dei parametri di accesso riconosciuti nel registro. I registri storici restano invariati.
- **P1** Pubblicata la [beta.11](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.11) dal commit c9d02b6 il 16 dicembre alle 16:38 ora italiana. Verificati entrambi gli allegati e le note. Nessuna Issue aperta al controllo. Nessuna stabile pubblicata.
- **P1** Prossimi controlli su PC, telefono e TV secondo le note di rilascio. Il primo momento utile per valutare la stabile è il 18 dicembre alle 16:38:24 ora italiana, con tutte le altre condizioni soddisfatte. La conservazione del vecchio eseguibile da sola non dimostra l’intero rollback.

### 16 dicembre 2026 · Beta.12

- **P1** [Pre-release](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.12) pubblicata alle 21:55:49 italiane dal commit bbcac40. Controllati backup, segnalazioni, [sette lavori del collaudo](https://github.com/xeenz99/MyCinema/actions/runs/49898176324), [pubblicazione](https://github.com/xeenz99/MyCinema/actions/runs/49902623712), note e pacchetti. Notifica accettata da ntfy.
- **P1** Le tre correzioni prioritarie sono in 1e41cbd, e9eaee1 e d1489c7. Schermate e limiti del collaudo in [STATO_LAVORI.md](docs/STATO_LAVORI.md). Blocco 24 sospeso fino al nuovo regolamento. La vecchia pianificazione non riparte automaticamente.
- **P1** Le 48 ore della beta.12 terminano il 18/12/2026 alle 21:55:49 in Italia. Per la stabile servono anche assenza di errori, controlli superati, rollback verificato, note e il «pubblica» dell’utente. Nessuna RC o stabile pubblicata.
- **P1** Nel primo collaudo la Home a 390 px non aveva restituito la misura. Il controllo aggiornato attende i contenuti. La prova mirata locale ha verificato la Home a 390 e 412 px, il player a 390 px e il rilevamento della Raccolta fuori misura.
- **P2** Restano da provare il telefono e la TV fisici e l’interruzione ADB reale. Dopo una disconnessione possono rimanere file temporanei.
