# Verifica pratica dei profili su Windows

> Scritto quando i profili avevano un account Jellyfin. Dalla beta 31 un profilo è solo un nome in MyCinema: le parti su account, token e credenziali non valgono più.

Stato: procedura preparata; non ancora eseguita sull'installazione dell'utente.
Obiettivo: verificare login, cambio profilo, migrazione protetta e ripristino selettivo senza mettere a rischio i dati del profilo principale.

## Regole di sicurezza

- Non avviare la migrazione del profilo principale finché non esiste una copia indipendente e verificata dei dati.
- Non usare come unica protezione il backup che si trova sullo stesso disco dei dati di MyCinema.
- Non simulare uno spegnimento forzato durante questa verifica: i test automatici coprono già gli stati di interruzione; una prova reale non è necessaria per il primo collaudo.
- Non eseguire il ripristino selettivo sul profilo principale. La prima prova va fatta solo su un profilo secondario sacrificabile.
- Non cancellare manualmente cartelle di staging, journal o backup di sicurezza, anche se sembrano temporanei.

## 1. Preparare una copia indipendente

1. Aprire MyCinema e andare in **Impostazioni → Backup**.
2. Premere **Scegli cartella…** e selezionare una cartella su un secondo disco fisico o su un'unità esterna. Evitare una cartella sullo stesso disco di Windows e dei dati MyCinema.
3. Controllare che la cartella scelta sia quella mostrata nel riquadro Backup.
4. Premere **Fai ora** e attendere il messaggio **Backup fatto**. Se appare un errore, fermarsi: non proseguire con migrazione o ripristini.
5. Premere **Apri** e verificare che sia comparsa una nuova cartella datata contenente almeno `MyCinema` e `LEGGIMI.txt`.
6. Copiare l'intera cartella datata anche su un secondo supporto indipendente, se disponibile. Non modificare la copia originale.
7. Conservare una copia esterna finché tutte le prove non sono concluse.

Il backup applicativo verifica i database SQLite e segnala gli errori di copia; il semplice fatto che esista una cartella non basta se MyCinema ha segnalato un errore.

## 2. Verificare lo stato iniziale

Prima di cambiare qualcosa, annotare:
- versione mostrata in MyCinema;
- profilo attivo e account Jellyfin associato;
- presenza e numero approssimativo di elementi in **Visti**, **Da vedere** e **Raccolta**;
- cartella e data del backup appena creato.

Non condividere screenshot o file che mostrino token, password o dati privati.

## 3. Verificare un profilo secondario

1. In **Impostazioni → Profili**, premere **Aggiungi account Jellyfin**.
2. Inserire un nome riconoscibile e le credenziali di un account Jellyfin secondario già autorizzato sul server.
3. Premere **Verifica e aggiungi**. Procedere solo se MyCinema conferma che l'account è stato verificato e salvato.
4. Selezionare il nuovo profilo e premere **Attiva profilo**; confermare il riavvio.
5. Dopo il riavvio, controllare che il profilo secondario sia attivo e che Visti e Da vedere non mostrino gli archivi personali del profilo principale.
6. Tornare al profilo principale con **Attiva profilo** e verificare che i suoi archivi siano rimasti invariati.

Se non è disponibile un secondo account Jellyfin, fermarsi qui: non creare un account fittizio né usare il profilo principale come bersaglio del ripristino.

## 4. Verificare il ripristino selettivo

Eseguire questa prova soltanto se esiste un profilo secondario sacrificabile e il backup indipendente del punto 1 è stato verificato.

1. Attivare il profilo secondario.
2. Aggiungere un elemento di prova alla sua lista **Da vedere** o modificare un dato personale non importante, annotando il risultato.
3. Tornare in **Impostazioni → Backup → Ripristina solo un profilo…**.
4. Selezionare il backup creato al punto 1 e il solo profilo secondario.
5. Confermare soltanto dopo aver controllato con attenzione nome e ID del profilo.
6. Attendere la conclusione; se l'applicazione richiede di riavviarsi, riaprirla.
7. Verificare che il profilo secondario sia tornato allo stato presente nel backup e che il profilo principale, gli altri profili e le impostazioni macchina siano rimasti invariati.
8. Verificare che nella cartella di backup sia stata conservata la copia **Sicurezza ripristino profilo…**. Non eliminarla.

Se compare un errore, non ripetere subito l'operazione e non cancellare file: annotare il messaggio e conservare tutte le cartelle di backup e recupero.

## 5. Migrazione del profilo principale: prova separata

La migrazione è un passaggio distinto e non va eseguita durante la prima prova del ripristino selettivo.

Prima di autorizzarla devono essere vere tutte queste condizioni:
- backup recente su un disco fisico diverso;
- seconda copia indipendente del backup;
- MyCinema ha confermato il backup senza errori;
- gli archivi personali principali sono leggibili e il profilo Jellyfin principale è quello atteso;
- nessun lavoro o salvataggio è in corso.

Solo allora, in **Impostazioni → Migrazione dei dati personali**, il comando **Migra dopo il backup** avvia la procedura protetta. La migrazione conserva i file legacy originali e crea un nuovo backup prima di copiare gli archivi. Dopo il riavvio, controllare Visti, Da vedere e Raccolta. Se la migrazione fallisce, non cancellare le copie parziali: il profilo deve continuare a usare i file originali.

## 6. Esito da registrare

Per ogni prova annotare: data, versione, profilo coinvolto, operazione, messaggio mostrato ed esito. In caso di errore, allegare soltanto log depurati da credenziali e dati personali.

Questa procedura verifica i flussi già implementati. Non costituisce ancora una prova del rollback completo dell'applicazione beta: il ripristino del pacchetto applicativo precedente deve essere progettato e collaudato separatamente nella Fase 5.
