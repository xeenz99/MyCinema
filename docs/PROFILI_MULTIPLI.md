# Profili multipli: audit e decisioni architetturali

Stato: autenticazione per profilo, credenziali DPAPI, isolamento dei file personali e cambio profilo nell'interfaccia implementati e coperti da prove mirate. Restano migrazione fisica del profilo principale, audit dei dati personali residui e backup/ripristino selettivo.
Obiettivo: permettere a più persone di usare MyCinema sullo stesso PC con account Jellyfin distinti, senza mescolare cronologia, lista personale, credenziali e consigli.

## 1. Stato attuale verificato

MyCinema usa una sola cartella dati, restituita da `core.android.cartella_dati()`:
`%LOCALAPPDATA%/MyCinema`.

L'identità è ora registrata in `profili.json`; password e token sono custoditi separatamente in file DPAPI per profilo tramite `core/credenziali.py`. Le vecchie chiavi globali vengono migrate al profilo principale solo dopo verifica di `/Users/Me`, poi eliminate dalle impostazioni. Il token è risolto da `streaming.token_attivo()`; `_id_utente()` verifica l'ID effettivo restituito da Jellyfin e blocca le operazioni se non coincide con il profilo attivo. Non esiste più il ripiego sul primo utente della lista.

I dati personali sono oggi condivisi:
- `visti.json`: film ed episodi visti, modifiche manuali e contenuti rimossi dai visti.
- `da_vedere.json`: lista personale di film, serie ed episodi da recuperare.
- `pulizia_visti.json`: file tenuti, spazio liberato e ultimo avviso della pulizia automatica.
- Statistiche Playback Reporting: le query usano il token corrente e `ReplaceUserId=True`; il plugin può quindi applicare il filtro dell'utente Jellyfin autenticato. Token e profilo devono sempre corrispondere.

La cache delle statistiche e alcuni ricordi/callback in memoria vivono per tutta la durata del processo: dopo un cambio profilo vanno invalidati e non devono mostrare risultati del profilo precedente.

## 2. Dati da mantenere condivisi sul PC

Questi elementi descrivono il server o la macchina, non la persona:
- Installazione Jellyfin, librerie, percorsi dei media e configurazione del server.
- Cartelle di Raccolta, sorgenti monitorate e storico delle operazioni sui file (`raccolta.json`).
- Configurazione di sincronizzazione Android e registri dei file copiati per dispositivo (`sincronizza.json`, `sync_*.json`).
- Database/cache di metadati TMDB e TVmaze (`mycinema.db` e cache correlate).
- Strumenti ADB, log, locandine, anteprime e cache ricostruibili.
- Impostazioni di sistema come tema, avvio, notifiche, percorsi e manutenzione.
- Impostazioni server Jellyfin che agiscono su tutti gli utenti, ad esempio transcodifica, plugin e scansioni.

Non duplicare né migrare questi dati per ogni profilo.

## 3. Dati da isolare per profilo

Ogni profilo deve avere almeno:
- Identità Jellyfin verificata: ID utente e nome visualizzato.
- Token di accesso custodito separatamente; non password in chiaro nel file profilo.
- `visti.json` personale.
- `da_vedere.json` personale.
- `pulizia_visti.json` personale.
- Preferenze realmente personali, da separare dalle impostazioni macchina dopo una classificazione puntuale.
- Risultati e cache in memoria di statistiche, attività, consigli e contenuti recenti.

Percorso dei dati personali: `%LOCALAPPDATA%/MyCinema/profili/<id-profilo>/`. Il resolver `core/percorsi_profili.py` instrada `visti.json`, `da_vedere.json` e `pulizia_visti.json`; il profilo principale continua a usare i file legacy finché la migrazione non viene confermata, gli altri profili usano cartelle separate.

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

L'installazione attuale diventerà il primo profilo, senza perdere la cronologia già presente:
1. Creare un backup completo verificato prima della migrazione.
2. Preparare una nuova cartella profilo in staging.
3. Copiare `visti.json` e `da_vedere.json` senza alterare gli originali.
4. Validare i JSON e confrontare il contenuto copiato.
5. Registrare il profilo principale e l'identità Jellyfin verificata.
6. Attivare la nuova struttura solo dopo tutte le verifiche.
7. Conservare i file legacy e il backup per il rollback; non cancellare automaticamente le vecchie copie.

Se la migrazione si interrompe, MyCinema deve continuare a usare i dati precedenti e poter riprovare.

## 7. Backup e test richiesti

Il backup attuale copia la cartella dati MyCinema e quindi potrà contenere anche le cartelle profilo; il ripristino attuale lavora però sull'intero spazio dati, non su un singolo profilo. Prima della beta multi-profilo occorre:
- verificare backup e ripristino con almeno due profili;
- dimostrare che ripristino e migrazione non sovrascrivano profili non coinvolti;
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
6. Da fare: migrazione fisica verificata dei dati legacy nella cartella del profilo principale.
7. Da fare: completare l'audit di cache/dati personali e testare backup/ripristino con più profili.
8. Da fare: prove pratiche UI di login, creazione account e cambio profilo su Windows.

I file legacy non vengono spostati né cancellati: il profilo principale li continua a usare finché esistono. La migrazione fisica in una cartella profilo dedicata resta una fase successiva, protetta da backup verificato.
