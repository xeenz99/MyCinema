# Architettura proposta: beta progressive e rollback completo

## Stato dell'audit

La distribuzione Windows attuale usa:
- PyInstaller `--onedir` per creare `dist/MyCinema`;
- Inno Setup (`installer/MyCinema.iss`) per installare i file in una cartella fissa;
- aggiornamento automatico che scarica il nuovo installer e lo avvia in modalità silenziosa;
- aggiornamento da sorgente che sostituisce i file uno alla volta.

Questa struttura non conserva una versione applicativa ripristinabile. Il backup esistente protegge i dati, ma non il programma installato.

## Stato implementazione (14 dicembre 2026)

Il prototipo presente nel branch usa attualmente `active.txt` (due righe: versione attiva e precedente), non `active.json`. Il launcher legge questo file e lo aggiorna con sostituzione atomica. Il pacchetto Windows e l'installer sono già stati aggiornati per includere il launcher e le cartelle versione, ma restano da chiudere i problemi P0 emersi nell'audit: istanza già aperta, avvio automatico Windows, permessi del manifest, console del launcher e timeout durante avvii lunghi.

Il backup pre-beta controlla già i JSON e l'integrità SQLite. È stato inoltre aggiunto il controllo preventivo dello spazio e l'inventario SHA-256 dei file copiati, registrato nel manifest e verificato prima della pubblicazione del backup. Il ripristino completo dei dati pre-beta non è ancora implementato.

## Decisione architetturale raccomandata

Per le beta progressive non sovrascrivere più la versione attiva. Introdurre un piccolo avviatore stabile e cartelle versione affiancate:

```text
Installazione MyCinema/
  MyCinemaLauncher.exe
  active.txt
  versions/
    1.7.8/
      MyCinema.exe
      _internal/
    1.8.0-beta.1/
      MyCinema.exe
      _internal/
```

- Le scorciatoie Windows puntano sempre a `MyCinemaLauncher.exe`, non direttamente alla versione.
- Ogni installer beta prepara una nuova cartella versione senza toccare quella attiva.
- L'avviatore legge il manifest, avvia la versione selezionata e attende un segnale di avvio riuscito emesso dall'applicazione dopo l'inizializzazione della UI.
- Il manifest viene aggiornato con scrittura atomica e conserva versione attiva e precedente.
- Se il nuovo processo termina o non segnala l'avvio entro il timeout, l'avviatore ripristina la versione precedente e la avvia.
- La versione precedente non viene eliminata dall'installazione di una beta. La pulizia delle vecchie versioni sarà separata, conservativa e mai eseguita se è l'unica versione funzionante.
- La cartella dati in `%LOCALAPPDATA%\MyCinema` resta separata dalle cartelle applicative e non viene sovrascritta dall'installer.

Questa soluzione evita di dipendere dal tentativo di copiare file eseguibili mentre Windows li tiene aperti e mantiene sempre disponibile il programma precedente.

## Backup dati obbligatorio prima di una beta

Il flusso di aggiornamento avviato da MyCinema deve:
1. Fermare lavori, database e processi secondo il normale protocollo di chiusura.
2. Creare un backup completo dei dati utente con la funzione di backup esistente.
3. Verificare che il backup sia leggibile, che i database SQLite superino `PRAGMA integrity_check` e che i file attesi siano presenti.
4. Scrivere un manifest con versione di partenza, versione beta, data/ora, percorso backup e stato delle verifiche.
5. Solo dopo esito positivo, installare la nuova cartella versione.
6. Conservare il backup pre-beta e la versione precedente fino alla decisione dell'utente.

Se il backup fallisce, l'aggiornamento deve essere annullato senza modificare la versione attiva.

## Ripristino manuale completo

Dalla schermata di aggiornamento/diagnostica sarà disponibile un comando esplicito **Torna alla versione precedente**:
1. chiude MyCinema e attende che tutti i processi siano terminati;
2. crea una copia di sicurezza dello stato dati attuale, senza sovrascrivere backup esistenti;
3. seleziona la cartella della versione precedente;
4. ripristina il backup dati pre-beta in staging, lo verifica e lo pubblica con procedura reversibile;
5. aggiorna atomicamente il manifest e riavvia l'avviatore;
6. mostra il risultato e conserva sia il backup pre-beta sia la copia dello stato precedente al rollback.

Non eseguire il ripristino dei dati automaticamente dopo ogni semplice errore di avvio: il ripristino completo è un'azione esplicita, perché potrebbe eliminare le modifiche legittime effettuate dall'utente durante la beta. In caso di mancato avvio, il rollback automatico cambia prima soltanto la versione applicativa; il ripristino dei dati resta disponibile come operazione guidata.

## Canali e numerazione

- Le beta usano tag pre-release come `v1.8.0-beta.1`, `v1.8.0-beta.2`.
- La ricerca aggiornamenti beta deve selezionare esplicitamente le pre-release e non confonderle con `latest` stabile.
- Le beta sono etichettate nell'interfaccia e non diventano release stabile.
- La release `1.8.0` viene pubblicata solo dopo i gate previsti.

## Gate obbligatori prima di distribuire la prima beta

- Test unitari dell'avviatore: manifest mancante/corrotto, versione inesistente, percorso non valido, avvio riuscito, timeout, crash prima del segnale, fallback.
- Test installer Windows: installazione iniziale, aggiornamento affiancato, interruzione durante staging, permessi insufficienti, file in uso, riavvio e collegamenti.
- Test backup: backup fallito, disco non disponibile, SQLite non integro, spazio insufficiente, cartella di destinazione non sicura.
- Test rollback end-to-end: app precedente + dati pre-beta ripristinati; backup di sicurezza conservato; nessuna modifica al profilo sbagliato.
- Suite completa pre-release già prevista: UI, Edge, screenshot, installer e verifiche dati.
- Prova pratica su Windows prima della distribuzione all'utente.

## Vincoli

- Non modificare o cancellare `main` o `sviluppo` durante questa fase.
- Non pubblicare beta finché avviatore, backup pre-beta e rollback end-to-end non sono implementati e verificati.
- Nessun aggiornamento deve procedere se il backup richiesto non è stato completato e validato.
- Non eliminare mai l'unica versione applicativa o l'unico backup dati verificato.
