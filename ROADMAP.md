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
- **P1** [1.8.0-beta.11](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.11) pubblicata con protezione dei registri, migrazione ripetibile e pubblicazione congiunta dei pacchetti dopo le prove di aggiornamento.

## In sviluppo

- **P1 · Prima della beta.12** Uniformare riduzione e chiusura del player su PC e telefono, verificando entrambi i comandi.
- **P1 · Prima della beta.12** Distinguere gli episodi mancanti da quelli presenti ancora da vedere e verificare il caso Dexter.
- **P1 · Prima della beta.12** Separare stato di visione e disponibilità sulle locandine. Verificare lo storico di Sakamoto Days dopo la rimozione dei file.

La roadmap ordinaria riprende dopo le tre verifiche dal controllo del rollback e dalla pulizia compatibile dei riferimenti a DeviceDesk. Vedi [stato dei lavori](docs/STATO_LAVORI.md).

- **P1** Beta.12 di passaggio per riconoscere le RC, proteggere i file temporanei durante la sincronizzazione e riprovare la chiusura della Raccolta.

- **P1** Monitoraggio della beta.11 e verifica su dispositivi reali. Per la stabile restano da documentare il ritorno alla versione precedente e almeno 48 ore senza segnalazioni.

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

### MyCinema AI Doctor — proposta approvata dall'utente (16/12/2026)

- **P5 · Candidata 1.9.0, da valutare nel nuovo audit.** Stato: proposta approvata per la pianificazione; sviluppo non iniziato. Trasferire questa voce nella nuova roadmap quando si archivia quella precedente, dopo la beta.12 e la beta dedicata al completamento del Blocco 24. Non anticipare lo sviluppo né fissare una versione definitiva prima dell'approvazione della nuova roadmap.
- **Architettura ibrida senza costi API o abbonamenti aggiuntivi:** monitoraggio tradizionale leggero continuo, IA locale facoltativa tramite Ollama (modello 4B quantizzato come base, 8B facoltativo per approfondimenti), esportazione manuale dei rapporti per Codex o Claude tramite gli accessi già disponibili. Nessuna API a pagamento, nessun cloud obbligatorio; diagnostica utilizzabile offline.
- **Funzioni:** raccolta e classificazione di errori, crash e anomalie; deduplicazione e storico dei problemi; analisi dei log, CPU/RAM/GPU/disco, player, Jellyfin, database, backup, aggiornamenti e sincronizzazione; pulsante «Segnala un problema» con contesto tecnico; rapporti esportabili; segnalazioni GitHub facoltative con autorizzazione esplicita; collaudatore automatico in ambiente isolato, inclusi screenshot su richiesta e controlli di regressione.
- **Hardware di riferimento:** RTX 2070 8 GB e Ryzen 5 3600. Misurare il consumo reale di VRAM/RAM, CPU, GPU e latenza. Elaborazioni IA in coda, preferibilmente a PC inattivo; sospenderle durante gaming, visione e transcodifica Jellyfin; liberare il modello dalla VRAM dopo l'analisi. Il monitoraggio leggero continua finché il PC è acceso; non risvegliarlo per l'IA.
- **Privacy e sicurezza:** dati diagnostici locali, minimizzazione e oscuramento di PIN/token/credenziali/percorsi sensibili, limite di spazio e conservazione configurabile. Nessun invio automatico di dati, screenshot o log, nessuna modifica autonoma a codice o dati, nessuna operazione distruttiva. IA facoltativa e disattivabile; distinguere diagnosi ipotetiche dai problemi verificati.
- **Fattibilità e collaudo:** riutilizzare la diagnostica esistente; verificare licenze dei modelli, requisiti, impatto durante lo streaming, funzionamento offline e senza Ollama, classificazione e deduplicazione su errori simulati, redazione dei dati sensibili. Nessun costo aggiuntivo per API/abbonamenti, salvo normale consumo elettrico. Suddividere in traguardi con prove e beta progressive dopo ogni punto importante approvato.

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
