# Backup e ripristino: guida passo per passo

Questa guida spiega come controllare un backup, ripristinare i dati di MyCinema, recuperare un singolo profilo e tornare alla versione precedente del programma.

## Prima di iniziare

- Se MyCinema funziona ancora, crea un backup recente prima di modificare dati o versioni.
- Per una protezione reale, salva il backup su un disco fisico diverso da quello che contiene i dati di MyCinema. Una cartella diversa sullo stesso disco non protegge da un guasto del disco.
- Non cancellare o rinominare cartelle di backup, cartelle «Sicurezza ripristino…», cartelle «prima del ritorno…» o file temporanei di recupero.
- Se un'operazione mostra un errore, fermati e conserva il messaggio. Non ripetere più volte il ripristino e non cancellare manualmente i file coinvolti.

## 1. Controllare che un backup sia riuscito

1. Apri MyCinema e vai in **Impostazioni → Backup**.
2. Controlla **Ultimo backup riuscito**: indica l'ultimo backup completato.
3. Controlla anche **Ultimo tentativo** e il relativo esito:
   - **riuscito**: il tentativo è terminato correttamente;
   - **PARZIALE — non utilizzabile**: alcuni file non sono stati copiati; non usare quel backup;
   - **NON riuscito**: il backup non è stato completato;
   - **interrotto**: il tentativo è stato fermato o ha superato la scadenza.
4. Se è indicato un errore, leggilo e risolvilo prima di affidarti a quel backup.
5. Premi **Apri** nella sezione Backup. La cartella scelta deve contenere una cartella datata con almeno la sottocartella **MyCinema** e il file **LEGGIMI.txt**.
6. Apri il file **LEGGIMI.txt** per vedere cosa contiene il backup e le istruzioni relative a Jellyfin.

La presenza di una cartella non dimostra da sola che il backup sia valido: considera soprattutto l'esito mostrato da MyCinema. Per i backup pre-beta viene eseguita anche una verifica dei file e degli hash SHA-256.

## 2. Creare un backup manuale

1. Collega il disco esterno o verifica che il secondo disco sia disponibile.
2. Apri **Impostazioni → Backup**.
3. Premi **Scegli cartella…** e seleziona una cartella sul disco di destinazione.
4. Controlla che il percorso mostrato sia quello corretto.
5. Premi **Fai ora** e attendi il messaggio **Backup fatto**.
6. Torna alla sezione Backup e controlla che l'ultimo tentativo risulti **riuscito**.
7. Se possibile, conserva anche una seconda copia del backup su un altro supporto.

Non spegnere il PC e non scollegare il disco mentre la copia è in corso.

## 3. Ripristinare tutti i dati di MyCinema

Questa operazione riporta impostazioni, cronologia e dati di MyCinema allo stato contenuto nel backup scelto. I dati attuali vengono sostituiti. Prima di applicare il ripristino, MyCinema crea una copia di sicurezza dello stato corrente.

1. Apri **Impostazioni → Backup**.
2. Premi **Ripristina…**.
3. Seleziona la cartella del backup con la data desiderata.
4. Leggi la richiesta di conferma: il ripristino sostituisce i dati attuali con quelli del giorno scelto.
5. Conferma solo se hai selezionato il backup giusto.
6. Attendi che MyCinema completi l'operazione e si chiuda.
7. Riapri MyCinema e controlla cronologia, liste e impostazioni.

Se il ripristino non riesce, MyCinema tenta di rimettere i dati che erano presenti prima dell'operazione. Se il programma segnala che il recupero sarà ritentato all'avvio, non eliminare le cartelle di sicurezza o di staging: riapri MyCinema e, se compare ancora un errore, conserva il messaggio e chiedi assistenza.

**Attenzione a Jellyfin:** il pulsante **Ripristina…** ripristina i dati di MyCinema, non applica automaticamente la copia di Jellyfin. Il backup può contenere anche configurazione, utenti, cronologia e database di Jellyfin. Per il ripristino manuale di Jellyfin segui esclusivamente le istruzioni nel file **LEGGIMI.txt** presente dentro quel backup; Jellyfin deve essere chiuso prima di sostituire i suoi file. Se non sei sicuro di quali cartelle sostituire, non procedere manualmente.

## 4. Ripristinare un solo profilo

Usa questa funzione quando vuoi recuperare la cronologia e i dati personali di un profilo senza sostituire quelli degli altri.

1. Apri **Impostazioni → Backup**.
2. Premi **Ripristina solo un profilo…**.
3. Seleziona il backup da utilizzare.
4. Seleziona con attenzione il profilo da ripristinare: controlla sia il nome sia l'ID mostrato.
5. Conferma l'operazione.
6. Attendi la conclusione: MyCinema si chiude.
7. Riapri MyCinema e verifica che il profilo scelto sia tornato allo stato del backup e che gli altri profili siano rimasti invariati.

Il ripristino sostituisce i dati personali del solo profilo selezionato e, se presente nel backup, la relativa credenziale protetta. Gli altri profili, il registro dei profili e le impostazioni generali del PC non vengono sostituiti. Prima della modifica viene conservata una copia di sicurezza del profilo attuale.

**Nota sul profilo principale:** il ripristino selettivo del profilo principale è disponibile solo dopo che la migrazione dei suoi dati è stata completata. Se la funzione blocca l'operazione o mostra un errore, non tentare di copiare manualmente le cartelle del profilo.

## 5. Tornare alla versione precedente di MyCinema

Questa funzione è disponibile quando MyCinema è stato installato con il nuovo avviatore e nel PC è ancora presente una versione precedente.

1. Apri la nuova grafica di MyCinema e vai in **Impostazioni → Aggiornamenti**.
2. Se compare il riquadro **Torna alla versione…**, premi **Torna indietro…**.
3. Scegli una delle opzioni disponibili:
   - **Solo il programma**: torna alla versione precedente, mantenendo i dati e le liste attuali. È l'opzione consigliata nella maggior parte dei casi.
   - **Programma e dati di prima**: torna alla versione precedente e ripristina anche i dati del backup verificato creato prima di installare la versione attuale. Le modifiche fatte dopo quel backup non resteranno nei dati attivi; prima del ripristino MyCinema ne conserva una copia di sicurezza.
4. Leggi la conferma e scegli **Torna indietro**.
5. Attendi: MyCinema ferma i lavori in corso, prepara il ritorno e si riapre da solo con la versione precedente.

Se è disponibile solo **Solo il programma**, significa che non è stato trovato un backup pre-versione utilizzabile per ripristinare anche i dati. Non cercare di sostituire manualmente gli eseguibili.

Se il riquadro **Torna alla versione…** non compare, MyCinema non rileva una versione precedente installata oppure l'installazione non supporta questa funzione. Non eliminare cartelle dentro la directory di installazione: chiedi prima assistenza.

## 6. Cosa comunicare in caso di problema

Se un backup o un ripristino fallisce, annota:

- versione di MyCinema;
- operazione eseguita (backup completo, ripristino MyCinema, ripristino profilo o ritorno versione);
- data e nome della cartella di backup selezionata;
- messaggio di errore completo.

Non inviare password, token, file di credenziali o archivi personali. Se condividi un registro, usa una copia depurata da dati personali.
