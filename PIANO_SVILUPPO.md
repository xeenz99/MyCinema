# Piano di sviluppo MyCinema

> Documento storico. Le direttive operative attuali sono in [AGENTS.md](AGENTS.md).

Ramo di lavoro: `hardening/stabilita-1.7.x`
Ramo di partenza: `sviluppo` (1.7.8)

## Obiettivo

Evolvere MyCinema in un centro di controllo multimediale domestico, mantenendo la compatibilità con i dati e le funzioni esistenti. La priorità è affidabilità e basso impatto sulle risorse; le nuove funzioni arrivano solo dopo aver consolidato le fondamenta.

## Principi non negoziabili

- Non modificare o migrare i dati dell'utente senza backup e percorso di ripristino.
- Nessuna cancellazione automatica di contenuti multimediali.
- Un lavoro pesante alla volta; rispettare la riproduzione e la modalità PC leggero.
- Timeout espliciti per rete e processi esterni; errori visibili e recuperabili.
- Modifiche piccole, isolate e verificabili; evitare riscritture estetiche o architetturali senza necessità.
- Compatibilità Windows e mantenimento delle impostazioni esistenti.
- Ogni nuova automazione deve essere disattivabile e spiegare cosa farà.

## Fase 0 — Baseline e protezione

- [x] Creare un ramo dedicato partendo da `sviluppo`.
- [x] Esaminare i moduli principali di interfaccia, Jellyfin, database, backup e coordinamento.
- [x] Inventariare le prove esistenti e agganciare le prove backup alla suite automatica Windows.
- [x] Verificare le prove già presenti per impostazioni in memoria e riapertura SQLite; ampliare i casi di errore nella fase successiva.
- [x] Aggiungere prove di regressione per la copia dei backup.
- [x] Impedire che un backup incompleto venga pubblicato o registrato come riuscito.
- [ ] Documentare procedure di verifica e ripristino.

## Fase 1 — Affidabilità dei dati

- [x] Backup con esito esplicito: completo, parziale o fallito; una copia parziale non viene pubblicata e l'esito resta visibile nelle impostazioni.
- [x] Aggiunto controllo non distruttivo `PRAGMA integrity_check` per SQLite, con esito esplicito.
- [x] Verifica dimensioni e SHA-256 delle copie nei backup pre-beta, con inventario nel manifest.
- [x] Controllo preventivo dello spazio libero con margine prima di avviare la copia pre-beta.
- [x] Protezione da interruzioni durante la creazione del backup.
- [x] Ripristino controllato con copia di sicurezza, journal persistente e recupero/rollback al successivo avvio dopo un'interruzione.
- [x] Salvataggio atomico e recuperabile delle impostazioni: copia .bak, preservazione dei JSON corrotti e recupero senza sovrascrittura durante la lettura.
- Log coerenti, con errori utili e senza segreti. (prossimo controllo)

## Fase 2 — Stabilità e prestazioni

- Inventario dei thread, timer e lavori pianificati.
- Timeout e cancellazione controllata per operazioni lunghe.
- Limiti a cache e memoria; evitare scansioni complete non necessarie.
- Diagnostica del server Jellyfin e delle dipendenze.
- Monitoraggio leggero di CPU, RAM, dischi e rete, senza polling aggressivo.
- Gestione ordinata della chiusura dell'applicazione e dei processi figli.

## Fase 3 — Centro di controllo server

- Dashboard con stato del PC, dischi e Jellyfin.
- Storico essenziale e avvisi configurabili.
- Gestione spazio: duplicati, file non catalogati e contenuti voluminosi, inizialmente solo in modalità analisi.
- Telecomando in rete locale, protetto e disattivabile.

## Fase 4 — Esperienza cinematografica

- Controllo e gestione dei sottotitoli.
- Calendario esteso delle uscite.
- Statistiche di visione e strumenti di organizzazione.
- Profili solo dopo aver definito una migrazione sicura dei dati personali.

## Criteri di accettazione

Una modifica è pronta quando:
1. non rompe le funzioni esistenti;
2. ha prove automatiche o una procedura manuale ripetibile;
3. gestisce rete/disco indisponibili e input non validi;
4. non aumenta sensibilmente il carico in inattività;
5. documenta eventuali nuove impostazioni e come disattivarle;
6. è stata verificata sul ramo di lavoro prima di proporla per l'integrazione.

## Prime criticità da verificare

- Il backup attuale continua dopo alcuni errori di copia e può quindi produrre una cartella incompleta: va distinto chiaramente un backup completo da uno parziale.
- [x] Il recupero delle impostazioni JSON ora preserva una copia diagnostica del file danneggiato, tenta il ripristino da `.bak` e non modifica il file originale durante il caricamento. Se non esiste una copia valida, usa i valori predefiniti solo in memoria.
- [x] Il database SQLite usa WAL e un lock condiviso: `integrity_check` e prove su cache concorrenti, cambio percorso, chiusura, riapertura e salvataggi non serializzabili verificati su Windows.
- Il server HTTP locale usa loopback e token casuale; prima di estendere l'accesso alla LAN andranno progettati autenticazione, origine delle richieste e gestione dei token.

