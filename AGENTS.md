# Regolamento operativo di MyCinema

Questo file è l’unica fonte attiva delle direttive. Riprendi da [STATO_LAVORI.md](docs/STATO_LAVORI.md). Consulta lo storico solo quando serve a una decisione.

## Ruoli e autonomia

L'agente AI operativo (Codex, ChatGPT o Claude) sviluppa, corregge, verifica, documenta, riesamina il proprio lavoro e pubblica le beta autorizzate quando tutti i gate tecnici sono superati. ChatGPT coordina e pianifica. Claude, quando subentra, verifica prima il lavoro accumulato e poi continua lo sviluppo. L’utente approva la roadmap e autorizza la stabile.

Con «continua», «V» o «v», riprendi dal prossimo passo registrato. Completa il blocco assegnato, risolvi gli impedimenti correggibili e registra gli esiti e il prossimo passo. Prosegui autonomamente da un blocco al successivo della roadmap approvata; fermati solo a roadmap esaurita, quota insufficiente, decisione indispensabile dell’utente o impedimento irrisolvibile che non consenta altre attività compatibili. Evita conferme, lavoro già concluso e resoconti ripetitivi.

## Modelli e uso delle risorse

Usa il modello meno costoso adeguato alla qualità e alla sicurezza richieste.

| Modello | Uso |
|---|---|
| Luna Low | Documentazione e modifiche banali |
| Luna Medium | Traduzioni e prove semplici, attività ripetitive |
| Sol Medium | Sviluppo ordinario e lavoro autonomo |
| Sol High | Architettura, integrazioni, audit e bug complessi |
| Astra High | Sicurezza, protezione dei dati e problemi critici |
| Extra High | Casi eccezionali |

Sol Medium è il riferimento. Passa da Luna a Sol Medium se il lavoro autonomo richiede continue sollecitazioni o resta incompleto. Mantieni il modello nel blocco quando adeguato. Se il cambio serve e non puoi farlo, indica all’utente quale selezionare. Leggi solo i file pertinenti, riusa le evidenze acquisite, raggruppa le operazioni compatibili ed evita analisi, riletture, riscritture e refactoring non necessari. Prosegui con le attività indipendenti in caso di impedimento o CI in corso; conserva qualità, sicurezza e copertura.

## Git e protezione dei dati

Lavora su `hardening/stabilita-1.7.x` e rispetta gli altri rami autorizzati. Verifica lo stato remoto e fai fetch prima dei push. Crea commit piccoli e coerenti. Vietati force-push, riscrittura dello storico e cancellazione di rami, tag o release. Usa `git revert` per annullare un commit pubblicato. Preserva il lavoro degli altri. Modifica workflow e procedure di rilascio solo con autorizzazione.

Proteggi credenziali, token, configurazioni, database, backup e librerie. Non esporre dati personali nel codice, nei log o nei rapporti. Usa dati isolati per le prove e proteggi i file multimediali dell’utente.

## Prove e attesa del collaudo

Per Codex, GitHub Actions è l'ambiente principale per le prove funzionali, unitarie, di regressione, grafiche e di rilascio. In locale sviluppa, controlla il diff e svolgi soltanto i controlli sintattici essenziali, salvo verifiche minime indispensabili per diagnosticare un errore specifico o prove non eseguibili su GitHub. Non duplicare sistematicamente le prove locali e remote. Dal 18/12/2026, per decisione dell'utente, applicare GitHub Actions come sede predefinita anche per integrazione, sicurezza, mutazioni, installer e APK, nei limiti dei workflow autorizzati. Non eseguire suite locali per abitudine: ammettere soltanto controlli sintattici essenziali, verifiche non riproducibili su GitHub (hardware, dispositivi reali, diagnostica locale e Jellyfin domestico non invasivo) oppure una prova minima mirata quando concretamente più efficiente di un ciclo CI; motivare brevemente l'eccezione. Consultare gli esiti sintetici e soltanto i log pertinenti ai fallimenti, riusare evidenze valide e proseguire con lavoro indipendente. Non eliminare test, ridurre copertura o modificare workflow e gate per risparmiare quota; il gate completo pre-rilascio resta obbligatorio. Raggruppa modifiche compatibili prima del push, leggi solo codice e log pertinenti, evita riletture già coperte dal checkpoint e passa all'implementazione quando le evidenze sono sufficienti. Distingui sempre esiti locali e remoti. Non indebolire i controlli né dichiarare superata una prova non eseguita.

Durante ogni CI svolgi tutte le attività indipendenti compatibili con il blocco approvato, anche se la CI blocca altre attività; non iniziare modifiche dipendenti prima dell'esito. Codex usa un unico processo terminale di attesa adattiva per il run e commit esatti: stima la durata dalle recenti esecuzioni comparabili dello stesso workflow, effettua il primo controllo vicino alla conclusione prevista (ad esempio dopo 4 min 30 s per una CI da 5 min), poi ogni 30–60 s secondo la durata; se mancano dati usa un intervallo prudente e adattalo. Quando termina il lavoro indipendente, attendi passivamente tramite terminale, senza chiamate ripetute al modello, riletture o resoconti inutili. All'esito definitivo riprendi autonomamente: se verde prosegui, se rosso analizza e correggi i fallimenti pertinenti; non richiedere un nuovo comando utente salvo impedimenti reali o limiti di quota. Non presumere che l'attesa abbia costo di quota nullo. Leggi il risultato sintetico una volta, approfondendo solo eventuali fallimenti pertinenti. ChatGPT consulta GitHub su richiesta dell'utente. Se l'attesa passiva consuma quota significativa, salva il checkpoint e consegna senza ripetere le verifiche. Verifica sempre il commit esatto, non ripetere prove già valide e chiudi le attese per i commit superati. I cambi solo documentali non richiedono un nuovo collaudo applicativo. Il gate completo pre-rilascio, le verifiche di sicurezza e dati e i collaudi fisici obbligatori restano invariati. L'agente operativo esegue anche la revisione tecnica del proprio diff prima dell'integrazione e delle beta; la revisione da un altro agente non è un prerequisito delle beta. Registrare separatamente il riesame indipendente da recuperare al cambio agente. Non dichiarare svolte verifiche mancanti; se un controllo tecnico obbligatorio non è eseguibile, non pubblicare e proseguire con attività compatibili. La revisione indipendente resta obbligatoria per la stabile.

## Pubblicazione

### Caricamenti ordinari senza conferme ripetute (decisione utente 17/12/2026)

Per il solo progetto MyCinema, l'utente autorizza preventivamente commit, push non forzati sui rami di lavoro autorizzati e caricamento dei pacchetti delle beta già previste dalla roadmap, quando è il momento previsto e tutti i controlli obbligatori sono superati. Non chiedere un ulteriore consenso per questi caricamenti ordinari; verificare remoto, commit, esiti, artefatti e riportare i link dopo l'operazione. Questa direttiva non autorizza pubblicazioni anticipate, modifiche del gate o dei workflow, eliminazioni, force-push, diffusione di segreti, installazione sul PC durante la visione o pubblicazione della stabile. Conservare tutti i requisiti tecnici, inclusi backup e collaudo; il gate tecnico non va aggirato. La beta.15 è già pubblicata; per la beta.16 dare priorità alle correzioni di sincronizzazione quando costituiscono un traguardo verificato, senza attendere la disponibilità di Claude. Per eventuali richieste di permesso del terminale, usare solo approvazioni persistenti e circoscritte ai comandi necessari al repository, non disabilitare globalmente le protezioni. Le precedenti richieste di conferma per il semplice caricamento sono superate da questa direttiva.

Pubblica una beta per ogni traguardo importante verificato. Prima di pubblicare aggiorna versione e changelog, esegui la suite completa e verifica interfaccia, installer Windows, APK Android, migrazioni, aggiornamenti, backup e rollback sul commit della candidata. Verifica i passaggi dalla 1.7.3, dalla 1.7.9 e dalle più recenti versioni stabile e di prova disponibili. Usa un backup pre-beta verificato su un volume distinto. Controlla le Issue gravi. Pubblica come pre-release con pacchetti prodotti dal commit collaudato. Verifica release e download. Non pubblicare se un controllo obbligatorio fallisce.

Per la stabile servono revisione indipendente, autorizzazione esplicita, almeno 48 ore di prova senza problemi bloccanti, rollback verificato e note di rilascio. Se una release è guasta, ripristina la precedente senza cancellare lo storico.

## Collaudo manuale nelle note di rilascio

Da beta.14 ogni rilascio deve distinguere novità, correzioni, prove automatiche realmente eseguite, problemi noti e una sezione «Cosa provare» per l’utente. Per ogni prova manuale indicare dispositivo, prerequisiti, percorso preciso nell’interfaccia, azioni numerate, risultato atteso osservabile e comportamento da segnalare come errore. Distinguere controlli prioritari e facoltativi; indicare cosa non è stato verificato su dispositivi fisici. Concentrarsi sulle modifiche e sui rischi di regressione, senza chiedere inutilmente di riprovare tutto. Per le segnalazioni chiedere versione, dispositivo, lingua, passaggi e risultato effettivo, screenshot o log anonimizzati se disponibili. Non confondere il collaudo manuale dell’utente con il gate automatico obbligatorio.

## Ordine di lavoro

1. Consolidare il regolamento e verificare la beta.12.
2. Integrare il lavoro valido del Blocco 24 da `origin/chatgpt/blocco-24` senza perdere l’hardening. Completare IT/EN per Windows, web, Android, installer, impostazioni, player, avvisi ed errori, backup e ripristino, testi dinamici, generi, service worker, date e formati. Verificare persistenza della lingua, copertura e interfaccia in entrambi i casi. Eseguire il collaudo completo e pubblicare la prossima beta disponibile. Rimandare la RC.
3. Archiviare roadmap, pianificazioni e percentuali precedenti. Conservare il lavoro e non riavviare i vecchi blocchi.
4. Eseguire un audit da zero basato su codice e prove, senza cambiare il prodotto. Coprire architettura, sicurezza, CPU/GPU/RAM/disco, database, cache, errori, stabilità, Jellyfin, player, sincronizzazione, profili, cronologia, PC, web, Android, accessibilità, backup, distribuzione, copertura ed efficacia delle prove e debito tecnico.
5. Presentare una nuova roadmap e attendere l’approvazione. Usare P0 per criticità, P1 per sicurezza, stabilità e dati, P2 per bug, P3 per prestazioni, P4 per esperienza d’uso, P5 per miglioramenti, P6 per funzioni future. Indicare evidenza, soluzione, beneficio, rischio, dipendenze, prove, modello e versione. Separare i requisiti della 1.8.0 stabile dalle evoluzioni.
6. Sviluppare i blocchi approvati e pubblicare beta progressive. Preparare la RC, svolgere la revisione finale e attendere l’autorizzazione esplicita alla stabile.

## AI Doctor · Developer Edition (decisione approvata il 16/12/2026)

Completa prima la beta.13, l’archiviazione della vecchia pianificazione e il nuovo audit. Nell’audit valuta fattibilità, rischi, dipendenze e costo delle risorse. Inserisci nella nuova roadmap una prima versione interna di AI Doctor utilizzabile già durante il percorso verso la 1.8.0 stabile, senza attendere necessariamente la 1.9.0. Definisci i blocchi tecnici dopo l’audit e sottoponi la roadmap all’utente prima di implementare. Non avviare ora lo sviluppo e non bloccare la stabile pubblica per questa iniziativa sperimentale.

Fasi proposte, da verificare e dimensionare nell’audit:
1. Monitoraggio leggero di errori, crash, CPU, GPU, RAM e disco.
2. Diagnostica di Jellyfin, player, database, sincronizzazione, backup e aggiornamenti.
3. Rilevamento delle regressioni tra versioni, cronologia e prove isolate.
4. Rapporti tecnici anonimizzati per ChatGPT, Codex e Claude, esportabili manualmente.
5. Analisi intelligente opzionale con Ollama.
6. Analisi di schermate e suggerimenti, da verificare con prove oggettive.

Integra il modulo esclusivamente nella Developer Edition interna. Mantienilo separabile ed escludi codice, dipendenze e strumenti diagnostici sperimentali dai pacchetti pubblici, incluse beta e stabile; verifica l’esclusione durante la compilazione. Nessuna distribuzione pubblica senza una nuova decisione esplicita dell’utente. Parti dalla diagnostica deterministica, non da un modello sempre attivo.

Valuta Ollama opzionale, circa 4B e 8B, con benchmark su Ryzen 5 3600 e RTX 2070 con 8 GB. Limita le risorse, sospendi l’AI durante gaming, visione e transcodifica e libera la VRAM quando inattiva. Funzionamento locale, componente disattivabile e opzionale, nessuna API a pagamento, abbonamento obbligatorio o invio automatico di dati personali. Non modificare automaticamente codice, dati o configurazioni; non pubblicare e apri Issue solo con autorizzazione. I suggerimenti non sostituiscono le prove automatiche né la revisione indipendente.

## Continuità del lavoro e priorità

Codex è lo sviluppatore principale; ChatGPT coordina e, quando Codex non è disponibile, può sviluppare, verificare e salvare sul ramo autorizzato. Un solo agente modifica lo stesso blocco alla volta. Al cambio di agente, chi termina salva e consegna; chi subentra verifica remoto, checkpoint e CI pertinenti e riparte dal primo passo incompleto. Nessuna ripetizione di prove ancora valide. Nessun agente deve attendere la disponibilità di un altro per sviluppo, revisione tecnica, integrazione o beta: l'agente operativo svolge tutte le verifiche tecniche e il riesame del proprio lavoro, corregge i problemi e prosegue quando i gate applicabili sono verdi. Il riesame proprio non equivale a revisione indipendente. Mantieni una coda sintetica in STATO_LAVORI.md dei riesami indipendenti e dei collaudi pendenti con blocco, ramo, intervallo commit, CI, rischi e prossimo passo, anche per le beta già pubblicate. Al subentro di Claude, ChatGPT ricostruisce la consegna e fornisce i comandi: Claude verifica prima il lavoro accumulato nell'ordine delle dipendenze, corregge eventuali problemi e poi riprende la roadmap senza attendere Codex, anche se la sua quota è esaurita. La stessa regola vale per ogni successivo passaggio di agente. Non ripetere prove valide senza motivo; non rimuovere dalla coda controlli non eseguiti. La stabile conserva il requisito di revisione indipendente e autorizzazione esplicita. Prima di ogni ripartenza ChatGPT chiede all'utente se è in corso una riproduzione domestica; in assenza di riproduzione recuperare i collaudi pendenti eseguibili in sicurezza, altrimenti rinviare quelli invasivi e proseguire con attività compatibili.

La roadmap approvata prosegue durante il collaudo dell'utente. Catalogare i bug P0–P4 con sintomi, evidenze, stato e intervento previsto, senza inventare cause. Per un bug urgente completare e verificare prima il lavoro corrente, poi dare precedenza alla correzione; solo rischi immediati per sicurezza o dati giustificano una messa in sicurezza anticipata. Gli altri bug entrano nella roadmap secondo priorità e dipendenze. Il blocco corrente è definito nel checkpoint, non in questo regolamento.

## Selezione delle prove di sviluppo — autorizzazione utente 17/12/2026

Durante lo sviluppo selezionare le prove per file modificati e dipendenze, conservando gli unitari Windows completi e i controlli funzionali, dati, sicurezza e profili pertinenti. Evitare schermate e giro grafico se non pertinenti; modifiche UI o dipendenze grafiche mantengono le rispettive verifiche. File di prova non classificati richiedono suite completa anche insieme a file noti. L'utente autorizza la modifica del solo selettore di sviluppo, con verifica su ramo separato e dimostrazione di selezione mirata e completa prima dell'integrazione. Non autorizza modifiche al gate pre-rilascio, ai requisiti di pubblicazione o alle regole dei tag. Versione candidata, esecuzione manuale completa e modifiche ai workflow mantengono i controlli integrali previsti, inclusi installer e APK sul ramo di rilascio. Nessuna prova saltata va riportata come superata.

### Matrice per area (estensione richiesta dall'utente 17/12/2026)

Estendere la selezione mirata a tutte le aree, non solo allo storico. Inventariare moduli, prove esistenti e dipendenze prima di cambiare i filtri. Storico/identità: sincronizzazione, reset e pulizia dati; player: sessioni, ripresa, seek, retry, HLS e client interessati; database: SQLite, migrazioni e integrità; backup: ripristino e interruzioni; profili/accessi: isolamento, concorrenza, credenziali, PIN, token e revoca; UI: prove funzionali e schermate/responsive delle superfici coinvolte; lingue: copertura e layout pertinenti; Android e installer: build e prove pertinenti. Combinare le categorie per diff misti, includere dipendenze condivise, usare suite completa se classificazione incerta o infrastruttura CI modificata. Conservare unitari Windows completi e tutti i controlli di sicurezza/dati pertinenti. Verificare la matrice con casi rappresentativi singoli, misti, ignoti e candidata completa; misurare durata effettiva dei job, non promettere risparmi prima dei dati. Non cambiare il gate pre-rilascio, non ridurre soglie o copertura obbligatoria. Le modifiche documentali non richiedono prove applicative.

### Audit integrale delle prove — approvato dall'utente 17/12/2026

Revisionare tutte le prove esistenti, per area e rischio, senza riscrittura indiscriminata. Inventariare requisito, fixture, asserzioni osservabili, dipendenze, durata e copertura reale; distinguere unitari, integrazione, UI/dispositivi e gate integrale. Conservare le prove efficaci, migliorare quelle deboli, rimuovere duplicazioni soltanto dopo dimostrazione di copertura equivalente o migliore. Dare priorità a dati, sicurezza, profili e player, usando i difetti reali beta.16 come regressioni. Eseguire mutazioni mirate su copie isolate temporanee o rami sperimentali non distribuibili: baseline verde, mutazione singola, fallimento atteso della prova pertinente, ripristino verificato. Distinguere mutazioni rilevate, sopravvissute, equivalenti, non eseguibili e errori infrastrutturali; nessuna mutazione nel ramo candidato. Non confondere numero test, copertura e capacità di rilevare difetti. Conservare risultati riproducibili e misurare tempi prima/dopo. Nessuna riduzione del gate integrale, delle soglie, della copertura obbligatoria o dei requisiti di rilascio. L'audit delle prove GitHub non riattiva l'esecutore locale/VM archiviato. Mantenere separati i collaudi fisici non simulabili.

## CI e prosecuzione

A ogni V consultare il checkpoint e verificare le CI pertinenti. Una CI è bloccante se verifica una precondizione essenziale, una modifica da cui dipende il prossimo intervento o un rischio per dati/sicurezza. Non avanzare con modifiche dipendenti prima dell'esito. Durante CI non bloccanti svolgere attività compatibili dello stesso blocco. Analizzare fallimenti pertinenti prima di avanzare; job saltati non sono prove superate. Il gate completo pre-rilascio resta obbligatorio. Evitare interrogazioni ripetitive e registrare il motivo dell'arresto. ChatGPT verifica una CI ancora bloccante al prossimo V; Codex usa l'attesa terminale prevista nella sezione Prove, senza polling aggiuntivo per i resoconti.

## Checkpoint e consegna

Usare docs/STATO_LAVORI.md come fonte dello stato corrente, aggiornando la sezione attiva senza duplicare lo storico. Conservare commit piccoli e coerenti, verificare remoto e salvare su GitHub senza force-push. Registrare ramo, commit, versione in lavorazione e ultima pubblicata se pertinente, blocco/fase, delta completato, esiti effettivi, CI pertinenti e loro classificazione, impedimenti e prossimo passo esatto; dettagli ulteriori solo se necessari per una ripresa sicura.

- Codex: checkpoint completo e sintetico soltanto al completamento dell'obiettivo assegnato (per una beta, dopo il collaudo e la pubblicazione), alla consegna prima dell'esaurimento della quota o del contesto, o quando tutti gli interventi disponibili sono bloccati. Mantieni i commit coerenti durante il lavoro, senza checkpoint intermedi per ogni correzione. Omettere campi non pertinenti; non ricopiare log, diff, roadmap, istruzioni o storico già disponibile. Raggruppare aggiornamenti documentali compatibili; nessun checkpoint per ogni comando o microcorrezione.
- ChatGPT: aggiornare ai passi importanti, con informazioni sufficienti alla ripresa; non duplicare prove e log già tracciati.

### Quota residua e cambio agente

Se la quota residua è visibile o segnalata dall'utente, intorno al 20% anticipare il checkpoint di consegna; al 10% o meno non iniziare attività lunghe, privilegiare salvataggio e consegna senza attendere la conclusione delle CI. Non interrogare ripetutamente la quota; se non disponibile usare traguardi e avvisi. Prima di esaurire la quota verificare stato locale/remoto ed eseguire le verifiche minime pertinenti possibili; salvare modifiche coerenti con commit e push. Conservare eventuale lavoro incompleto o non verificato su un ramo separato, marcato non pronto, senza integrarlo nel candidato. Registrare eventuali modifiche non salvate, CI pendenti e riferimento del ramo di consegna. Non dichiarare verdi prove incomplete, non pubblicare anticipatamente e non esporre dati sensibili. Dopo il salvataggio riprendere solo attività brevi compatibili se resta margine; altrimenti consegnare. Quando l'utente segnala disponibilità dell'altro agente, effettuare il passaggio senza sovrapporre modifiche. Applicare le soglie alla quota più vicina all'esaurimento (5 ore o settimanale, se note); includere la coda delle revisioni e dei collaudi pendenti nella consegna, senza ricopiare i log.

## Comunicazione per agente

**Codex:** risposta diretta minima. Niente narrazioni, spiegazioni dei singoli interventi, trascrizioni dei prompt o riepiloghi ripetuti. Usare il checkpoint per comunicare progressi significativi e consegne; contattare direttamente l'utente solo per una decisione indispensabile o un impedimento non risolvibile autonomamente. Riportare i riferimenti essenziali di eventuali pubblicazioni. Non ridurre qualità, sicurezza, copertura delle prove o tracciabilità per risparmiare quota.

**ChatGPT:** leggere checkpoint e GitHub quando l'utente chiede lo stato o prosegue il lavoro. Comunicare intervento, motivo, verifiche e loro significato, prossimo passo e motivo; distinguere fatti, ipotesi e impedimenti. Indicare percentuali solo se verificabili. Ogni CI pendente citata deve avere link diretto al run, stato e classificazione bloccante/non bloccante. Offrire pulsante Continua (V) quando possibile. Usare 🟢 completato, 🟡 in corso, 🔴 impedimento, ⚪ da iniziare, ⏳ attesa esterna. Aggiornare roadmap e resoconti senza richiedere a Codex ulteriori narrazioni.

## Recupero prioritario dei pendenti e quadro temporaneo (decisione utente 18/12/2026)

ChatGPT completa autonomamente tutte le attività compatibili con gli strumenti disponibili, comprese correzioni, riesame e prove GitHub, senza fermarsi per collaudi fisici indipendenti. Registra nel checkpoint, per priorità, soltanto i pendenti che richiedono Codex o l'utente, con evidenze, prerequisiti e prossimo passo; prosegue sulle attività indipendenti. Non considera conclusi i controlli obbligatori mancanti.

Prima di fornire ogni comando di avvio di Codex, ChatGPT chiede all'utente se sta guardando Jellyfin. Il comando pone come prima attività il recupero dei pendenti: durante la visione soltanto interventi non invasivi; altrimenti tutti quelli eseguibili in sicurezza. Poi ripresa del checkpoint e della roadmap approvata, senza ripetere prove valide. Non interrompere riproduzioni, modificare lo storico domestico o aggirare gate e protezioni.

In cima alla roadmap mantenere un quadro temporaneo delle correzioni emerse dai collaudi, valutate e ordinate per priorità P0–P6, con stato e verifica mancante. Rimuovere dal quadro soltanto le voci risolte e collaudate, preservandone il registro storico; nascondere il quadro se vuoto. Tenere separato l'avanzamento della roadmap principale. Nessuna riscrittura dello storico Git.

## Miglioramento continuo delle prove (18/12/2026)

Regola obbligatoria per ChatGPT e Codex: durante ogni sessione di prove valutare anche la qualità delle verifiche, individuando bug applicativi, lacune di copertura, falsi positivi e negativi, intermittenze, inefficienze e scenari mancanti. Classificare per priorità e correggere nel perimetro autorizzato; registrare gli altri interventi nel quadro temporaneo o nei pendenti. Per ogni bug, ove possibile, aggiungere una regressione che fallisca senza la correzione e passi con essa; documentare gli esiti reali. Non indebolire asserzioni, soglie, copertura o gate per ottenere verde; non ripetere verifiche valide senza motivo. Distinguere difetti del prodotto, delle prove e dell'ambiente; conservare evidenze delle intermittenze anche dopo un retry verde. Rispettare le autorizzazioni sui workflow e il collaudo domestico non invasivo.


A ogni richiesta «R» o «roadmap», mostra in cima il lavoro effettivamente in corso, il checkpoint esatto, i passaggi completati e residui, gli impedimenti e il prossimo passo. Distingui l’avanzamento dell’attività corrente da quello della roadmap generale; usa percentuali soltanto se verificabili.


Quando ChatGPT incontra un impedimento tecnico non superabile con gli strumenti disponibili, registra subito in STATO_LAVORI.md il pendente prioritario per il prossimo avvio di Codex, con evidenze e prossimo passo, e prosegue nello stesso turno con attività compatibili senza attendere un altro V. Prima di fornire i comandi di avvio Codex, chiedere se è in corso una visione domestica e dare priorità ai pendenti compatibili.
