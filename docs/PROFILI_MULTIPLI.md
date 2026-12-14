# Profili multipli: audit e decisioni architetturali

Stato: audit completato; fondamenta del multi-profilo in sviluppo, senza ancora cambio account nell'interfaccia.
Obiettivo: permettere a più persone di usare MyCinema sullo stesso PC con account Jellyfin distinti, senza mescolare cronologia, lista personale, credenziali e consigli.

## 1. Stato attuale verificato

MyCinema usa una sola cartella dati, restituita da `core.android.cartella_dati()`:
`%LOCALAPPDATA%/MyCinema`.

L'identità Jellyfin è singola e risiede in `impostazioni.json`:
- `jellyfin_utente`
- `jellyfin_password`
- `jellyfin_token`
- `jellyfin_id`

Il token viene letto da `core.streaming._token()`. L'ID utente viene memorizzato globalmente da `core.streaming._id_utente()`. Se non trova l'utente previsto, il codice attuale può ripiegare sul primo utente restituito da Jellyfin: questo comportamento non è sicuro per un sistema multi-profilo e dovrà essere rimosso.

I dati personali sono oggi condivisi:
- `visti.json`: film ed episodi visti, modifiche manuali e contenuti rimossi dai visti.
- `da_vedere.json`: lista personale di film, serie ed episodi da recuperare.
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
- Preferenze realmente personali, da separare dalle impostazioni macchina dopo una classificazione puntuale.
- Risultati e cache in memoria di statistiche, attività, consigli e contenuti recenti.

Percorso dei dati personali: `%LOCALAPPDATA%/MyCinema/profili/<id-profilo>/`. Il resolver `core/percorsi_profili.py` mantiene temporaneamente i file legacy del profilo principale se esistono; gli altri profili ricevono cartelle separate.

Registro globale dei profili:
`%LOCALAPPDATA%/MyCinema/profili.json`, con ID stabile, nome, ID Jellyfin, riferimento alla credenziale e profilo attivo. Non inserire password o token direttamente nel registro.

## 4. Credenziali e privacy: requisiti obbligatori

L'audit aveva rilevato che la schermata di configurazione Jellyfin preparava un testo contenente nome utente e password e lo inviava alla UI. La prima correzione ha rimosso la password dalla schermata e aggiunto una prova di regressione; la custodia sicura dei token/password nel sistema resta da implementare. Prima del multi-profilo:
1. Non restituire più password o token alle API della UI e non mostrarli in schermata.
2. Custodire le credenziali tramite Windows Credential Manager o protezione DPAPI legata all'utente Windows. È stato aggiunto il modulo iniziale `core/credenziali.py`: cifra JSON con DPAPI, salva in modo atomico e non offre modalità in chiaro; deve ancora essere collegato al login Jellyfin e al registro profili.
3. Verificare che ogni token restituito da Jellyfin corrisponda esattamente all'ID utente previsto tramite `/Users/Me`.
4. Non ripiegare mai sul primo utente Jellyfin se l'identità non è verificabile.
5. Se la credenziale manca, è scaduta o l'ID non coincide, bloccare le operazioni personali e chiedere una nuova autenticazione; non usare un altro profilo come ripiego.

Le impostazioni server-globali e le credenziali dei singoli profili devono avere confini distinti.

## 5. Cambio profilo sicuro

Il cambio profilo non deve essere un semplice aggiornamento del nome visualizzato:
1. Bloccare nuovi lavori che leggono o modificano dati personali.
2. Attendere la conclusione o l'annullamento controllato dei lavori personali attivi.
3. Salvare i dati del profilo corrente e chiudere eventuali archivi collegati.
4. Cambiare l'identità attiva e i percorsi dei dati personali.
5. Svuotare cache, risultati e dati temporanei legati all'utente precedente.
6. Verificare token e ID Jellyfin del nuovo profilo.
7. Ricaricare le pagine e i dati dal nuovo spazio personale.

Se una fase fallisce, mantenere il profilo precedente attivo e non esporre dati parziali del nuovo profilo. Nessun worker deve leggere il token "corrente" dopo essere partito se nel frattempo è cambiato profilo: deve ricevere un contesto immutabile con ID e token del profilo che lo ha avviato.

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

1. Separare le credenziali e rimuovere l'esposizione della password nella UI.
2. Introdurre registro profili, credenziali protette e contesto profilo immutabile.
3. Introdurre il registro `profili.json` (ID Jellyfin verificato, nome, profilo attivo, nessun segreto). È stato aggiunto il modulo iniziale `core/profili.py`, con salvataggio atomico e rifiuto di identità duplicate; non è ancora collegato al cambio account nell'interfaccia. Rendere poi personali i percorsi di `visti.json` e `da_vedere.json`, mantenendo i dati macchina condivisi.
4. Rendere per-profilo token, ID Jellyfin, statistiche e cache.
5. Implementare cambio profilo con blocco/attesa dei worker e invalidazione cache.
6. Migrare l'installazione esistente in modo reversibile.
7. Estendere backup/ripristino e aggiungere i test multi-profilo.
8. Solo dopo i test, aggiungere la gestione profili nell'interfaccia.

I file legacy non vengono spostati né cancellati: il profilo principale li continua a usare finché esistono. La migrazione fisica in una cartella profilo dedicata resta una fase successiva, protetta da backup verificato.
