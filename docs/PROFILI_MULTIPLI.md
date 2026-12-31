# Profili multipli: audit e decisioni architetturali

> Scritto quando i profili avevano un account Jellyfin. Dalla beta 31 un profilo è solo un nome in MyCinema: le parti su account, token e credenziali non valgono più.

Stato: autenticazione per profilo, credenziali DPAPI, isolamento dei dati personali, migrazione protetta e ripristino selettivo sono implementati e coperti da prove automatiche. Resta la prova end-to-end sull'installazione Windows reale; la migrazione del profilo principale non è ancora stata eseguita sull'installazione dell'utente.
Obiettivo: permettere a più persone di usare MyCinema sullo stesso PC con account Jellyfin distinti, senza mescolare cronologia, lista personale, credenziali e consigli.

## 1. Stato attuale verificato

MyCinema usa una sola cartella dati, restituita da `core.android.cartella_dati()`:
`%LOCALAPPDATA%/MyCinema`.

L'identità è ora registrata in `profili.json`; password e token sono custoditi separatamente in file DPAPI per profilo tramite `core/credenziali.py`. Le vecchie chiavi globali vengono migrate al profilo principale solo dopo verifica di `/Users/Me`, poi eliminate dalle impostazioni. Il token è risolto da `streaming.token_attivo()`; `_id_utente()` verifica l'ID effettivo restituito da Jellyfin e blocca le operazioni se non coincide con il profilo attivo. Non esiste più il ripiego sul primo utente della lista.

I dati personali sono ora instradati per profilo:
- `visti.json`: film ed episodi visti, modifiche manuali e contenuti rimossi dai visti.
- `da_vedere.json`: lista personale di film, serie ed episodi da recuperare.
- `pulizia_visti.json`: file tenuti, spazio liberato e ultimo avviso della pulizia automatica.
- `sonno.json`: segnalibri e titoli degli episodi andati avanti mentre l’utente dormiva.
- `andati_da_soli.json`: episodi partiti da soli e mai toccati; la pulizia automatica li cancella solo dopo un sì.
- `tel_da_confermare.json`: conferme dei contenuti visti dal telefono in attesa di risposta.
- `preferenze.json`: preferenze personali per pulizia automatica, modalità sonno, conferme telefono e riepilogo settimanale.
- `raccolta.json`: file già raccolti, ignorati, da controllare e storico operazioni del profilo.
- `sincronizza.json` e `sync_*.json`: preferenze e registro dei file copiati su ciascun dispositivo per profilo.
- Statistiche Playback Reporting: le query usano il token corrente e `ReplaceUserId=True`; il plugin può quindi applicare il filtro dell'utente Jellyfin autenticato. Token e profilo devono sempre corrispondere.

Il cambio profilo riavvia l'intero processo dopo aver fermato i lavori: le cache delle statistiche e i callback in memoria del profilo precedente vengono così eliminati prima di caricare il nuovo account.

## 2. Dati da mantenere condivisi sul PC

Questi elementi descrivono il server o la macchina, non la persona:
- Installazione Jellyfin, librerie, percorsi dei media e configurazione del server.
- Cartelle fisiche di Raccolta, percorsi dei media e destinazioni dei file, che puntano a cartelle condivise sul PC.
- Strumenti ADB e rilevamento dei dispositivi Android; le preferenze e i registri di sincronizzazione restano personali per profilo.
- Database/cache di metadati TMDB e TVmaze (`mycinema.db` e cache correlate).
- Strumenti ADB, log, locandine, anteprime e cache ricostruibili.
- Impostazioni di sistema come tema, avvio, notifiche, percorsi e manutenzione.
- Impostazioni server Jellyfin che agiscono su tutti gli utenti, ad esempio transcodifica, plugin e scansioni.

Non duplicare né migrare questi dati per ogni profilo.

## 3. Dati da isolare per profilo

Ogni profilo deve avere almeno:
- Identità Jellyfin verificata: ID utente e nome visualizzato.
- Token di accesso custodito separatamente; non password in chiaro nel file profilo.
- Preferenze personali in `preferenze.json`, senza duplicare le impostazioni macchina.
- `visti.json` personale.
- `da_vedere.json` personale.
- `pulizia_visti.json`, `sonno.json` e `tel_da_confermare.json` personali.
- `preferenze.json` per le preferenze personali; le impostazioni macchina restano globali.
- `raccolta.json`, `sincronizza.json` e `sync_*.json` personali; le cartelle fisiche e le destinazioni dei media restano condivise.
- Risultati e cache in memoria di statistiche, attività, consigli e contenuti recenti.

Percorso dei dati personali: `%LOCALAPPDATA%/MyCinema/profili/<id-profilo>/`. Il resolver `core/percorsi_profili.py` instrada `visti.json`, `da_vedere.json`, `pulizia_visti.json`, `sonno.json`, `tel_da_confermare.json`, `preferenze.json`, `raccolta.json`, `sincronizza.json` e `sync_*.json`; il profilo principale continua a usare i file legacy finché la migrazione non viene confermata, gli altri profili usano cartelle separate.

Registro globale dei profili:
`%LOCALAPPDATA%/MyCinema/profili.json`, con ID stabile, nome, ID Jellyfin, riferimento alla credenziale e profilo attivo. Non inserire password o token direttamente nel registro.

## 4. Credenziali e privacy: requisiti obbligatori

La schermata di configurazione usa ora le credenziali del profilo attivo custodite con DPAPI. Il modulo `core/credenziali.py` è collegato al login Jellyfin e al registro profili; la UI mostra le credenziali necessarie per accedere dalla TV recuperandole dall'archivio cifrato locale. L'autenticazione controlla `/Users/Me`, rifiuta ID incoerenti e impedisce di associare lo stesso account a due profili. Se le credenziali non sono disponibili o non coincidono, l'operazione viene bloccata senza ripiegare su un altro account.

Le impostazioni server-globali e le credenziali dei singoli profili devono avere confini distinti.

## 5. Cambio profilo sicuro

Il cambio profilo è implementato come riavvio controllato dell'applicazione:
1. Verificare in anticipo credenziali DPAPI e identità Jellyfin del profilo di destinazione.
2. Chiedere conferma all'utente.
3. Fermare worker, listener, servizi e archivi SQLite tramite il normale percorso di arresto sicuro.
4. Salvare il nuovo ID profilo attivo.
5. Avviare una nuova istanza di MyCinema, che ricarica percorsi e cache in un processo pulito.

Se la verifica fallisce, il profilo attivo non cambia. Se il riavvio non parte, il registro viene riportato al profilo precedente e l'applicazione si chiude in sicurezza. Il riavvio del processo evita che cache e callback del vecchio utente restino in memoria.

## 6. Migrazione dell'installazione esistente

La procedura è implementata in `core.percorsi_profili.migra_principale()` e nella sezione Impostazioni:
1. Ferma MyCinema e attende la conclusione dei lavori e il salvataggio degli archivi.
2. Richiede una destinazione backup esterna alla cartella dati.
3. Crea un backup completo tramite il sistema esistente e verifica la cartella risultante, i database SQLite e la copia esatta dei JSON personali.
4. Valida `visti.json`, `da_vedere.json`, `pulizia_visti.json`, `sonno.json` e `tel_da_confermare.json`; un JSON corrotto blocca la procedura prima del backup.
5. Prepara tutte le copie in staging, le valida e le pubblica nella cartella del profilo principale.
6. Attiva il nuovo percorso solo impostando `dati_migrati=true` dopo la verifica finale.
7. Conserva sempre i file legacy e il backup; non li cancella.

Se backup, copia, verifica o aggiornamento del registro falliscono, il flag resta falso e il resolver continua a usare i file originali. Eventuali copie parziali restano inattive. L'interfaccia riavvia MyCinema dopo il tentativo per ripartire con cache e archivi puliti.

La procedura è coperta da prove automatiche di backup riuscito, backup fallito, JSON corrotto, preferenze legacy e conservazione dei file originali. Deve ancora essere eseguita sull'installazione reale dell'utente. Le prove Windows automatizzate coprono inoltre i flussi UI di cambio profilo (verifica account, arresto lavori, riavvio e ripristino del profilo precedente se il riavvio fallisce) e migrazione guidata (backup richiesto, consenso, arresto lavori e avvio della migrazione).

## 7. Backup e test richiesti

Il backup completo include tutte le cartelle profilo e le credenziali DPAPI. È stato aggiunto `backup.ripristina_profilo()` e il comando Impostazioni «Ripristina solo un profilo»: prepara e verifica la copia, conserva il profilo attuale in una cartella di sicurezza e sostituisce soltanto la cartella del profilo selezionato e la relativa credenziale, se presente nel backup. Il registro profili, gli altri profili e le impostazioni macchina non vengono sostituiti. Per il profilo principale il ripristino selettivo richiede che la migrazione sia già completata. Le prove automatiche verificano isolamento, copia di sicurezza, rimozione di credenziali residue non presenti nel backup e rollback se fallisce la pubblicazione delle credenziali. Prima della beta occorre ancora:
- eseguire il ciclo completo su un'installazione Windows reale con almeno due profili;
- provare un backup completo e il ripristino selettivo di A senza modificare B;
- provare profilo A → profilo B → profilo A e verificare cronologie/lista separate;
- provare token scaduto, ID Jellyfin non corrispondente e account eliminato;
- provare cambio profilo mentre un lavoro personale è attivo;
- provare interruzione e ripetizione della migrazione;
- verificare che backup e log non espongano password o token;
- eseguire suite completa pre-beta, inclusi UI e installer.

## 8. Sequenza di implementazione

1. ✓ Archivio credenziali DPAPI e autenticazione Jellyfin con verifica dell'ID utente.
2. ✓ Registro `profili.json` con rifiuto di account duplicati e nessun segreto in chiaro.
3. ✓ Percorsi separati per `visti.json`, `da_vedere.json` e `pulizia_visti.json`; il profilo principale conserva i file legacy.
4. ✓ Risoluzione del token e dell'ID Jellyfin in base al profilo attivo; controlli locali senza chiamate di rete.
5. ✓ Gestione account e cambio profilo dall'interfaccia, con arresto controllato e riavvio del processo.
6. ✓ Procedura e pulsante UI per migrare i dati legacy dopo backup verificato; esecuzione sull'installazione reale ancora da fare.
7. ✓ Audit dei dati persistenti, isolamento di Raccolta/sincronizzazione e prove automatiche di ripristino selettivo; da fare la prova end-to-end sull'installazione Windows reale.
8. ✓ Prove automatiche Windows dei flussi UI di cambio profilo e migrazione guidata; da fare ancora le prove pratiche sull'installazione reale: login, creazione account, cambio profilo, migrazione e ripristino selettivo.

I file legacy non vengono cancellati: la migrazione li copia nella cartella del profilo principale dopo backup verificato e conserva gli originali per il rollback. La migrazione non è ancora stata eseguita sull'installazione reale.
