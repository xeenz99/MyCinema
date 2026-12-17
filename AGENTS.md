# Regolamento operativo di MyCinema

Questo file è l’unica fonte attiva delle direttive. Riprendi da [STATO_LAVORI.md](docs/STATO_LAVORI.md). Consulta lo storico solo quando serve a una decisione.

## Ruoli e autonomia

Codex sviluppa, corregge, verifica, documenta e pubblica le beta. Claude svolge la revisione indipendente. ChatGPT coordina e pianifica. L’utente approva la roadmap e autorizza la stabile.

Con «continua», «V» o «v», riprendi dal prossimo passo registrato. Completa il blocco assegnato, risolvi gli impedimenti correggibili e registra gli esiti e il prossimo passo. Fermati a obiettivo completato, davanti a una decisione dell’utente o a un impedimento irrisolvibile. Evita conferme, lavoro già concluso e resoconti ripetitivi.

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

Sol Medium è il riferimento. Passa da Luna a Sol Medium se il lavoro autonomo richiede continue sollecitazioni o resta incompleto. Mantieni il modello nel blocco quando adeguato. Se il cambio serve e non puoi farlo, indica all’utente quale selezionare. Leggi solo il contesto pertinente, raggruppa le operazioni e mantieni i documenti sintetici.

## Git e protezione dei dati

Lavora su `hardening/stabilita-1.7.x` e rispetta gli altri rami autorizzati. Verifica lo stato remoto e fai fetch prima dei push. Crea commit piccoli e coerenti. Vietati force-push, riscrittura dello storico e cancellazione di rami, tag o release. Usa `git revert` per annullare un commit pubblicato. Preserva il lavoro degli altri. Modifica workflow e procedure di rilascio solo con autorizzazione.

Proteggi credenziali, token, configurazioni, database, backup e librerie. Non esporre dati personali nel codice, nei log o nei rapporti. Usa dati isolati per le prove e proteggi i file multimediali dell’utente.

## Prove e attesa del collaudo

In locale esegui le prove pertinenti. Raggruppa le correzioni compatibili prima del push. Usa GitHub Actions per le prove che l’ambiente locale non permette. Distingui sempre i risultati locali da quelli di GitHub. Non indebolire i controlli o dichiarare superata una prova che non hai eseguito.

Le prove complete durano normalmente 12–16 minuti. Durante la suite svolgi gli eventuali compiti compatibili. Per la sola attesa usa un processo del terminale che interroghi GitHub ogni 60 secondi e termini appena riceve un esito definitivo. Evita aggiornamenti ripetitivi, chiudi le attese per i commit superati e verifica il riferimento esatto del collaudo. Se l’attesa passiva consuma ancora significativamente i limiti, segnala il problema e proponi un’alternativa. I cambi solo documentali non richiedono un nuovo collaudo del programma già verificato.

## Pubblicazione

### Caricamenti ordinari senza conferme ripetute (decisione utente 17/12/2026)

Per il solo progetto MyCinema, l'utente autorizza preventivamente commit, push non forzati sui rami di lavoro autorizzati e caricamento dei pacchetti delle beta già previste dalla roadmap, quando è il momento previsto e tutti i controlli obbligatori sono superati. Non chiedere un ulteriore consenso per questi caricamenti ordinari; verificare remoto, commit, esiti, artefatti e riportare i link dopo l'operazione. Questa direttiva non autorizza pubblicazioni anticipate, modifiche del gate o dei workflow, eliminazioni, force-push, diffusione di segreti, installazione sul PC durante la visione o pubblicazione della stabile. Conservare tutti i requisiti tecnici, inclusi backup e collaudo; per la beta.15 resta il piano del 18/12 e l'abilitazione del gate tecnico non va aggirata. Per eventuali richieste di permesso del terminale, usare solo approvazioni persistenti e circoscritte ai comandi necessari al repository, non disabilitare globalmente le protezioni. Le precedenti richieste di conferma per il semplice caricamento sono superate da questa direttiva.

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

## Comunicazione

Aggiorna brevemente l’utente sui progressi significativi. Indica quando pertinenti commit, prove, prossimo passo, percentuali verificabili, stima della prossima beta o RC e cambio di modello. Usa 🟢 per completato, 🟡 per in corso, 🔴 per impedimento reale, ⚪ per da iniziare e ⏳ per attesa esterna. Se non serve il suo intervento, dillo e continua. Tieni traccia delle decisioni, anomalie e pubblicazioni in stato, changelog e registro delle revisioni.

## Passaggio di consegne

Dopo ogni passaggio significativo aggiorna [STATO_LAVORI.md](docs/STATO_LAVORI.md) e salva su GitHub le modifiche completate. Indica versione in lavorazione e ultima pubblicata, ramo e ultimo commit, blocco e avanzamento misurabile, attività completate e residue, prove passate, fallite o in corso con link, problemi aperti, file interessati, prossimo passo esatto e modello consigliato. Mantieni il documento breve e sufficiente a riprendere senza ripetere operazioni. Non aspettare di esaurire i limiti. L’aggiornamento non interrompe lo sviluppo e non richiede un collaudo completo quando riguarda solo la documentazione.

### Salvataggio anticipato prima dei limiti di utilizzo

Non attendere l'esaurimento della quota. Salva i progressi a ogni piccolo traguardo coerente, anche se il blocco non è concluso. Se il limite residuo è visibile o segnalato dall'utente, intorno al 20% anticipa il passaggio di consegne; al 10% o meno, non avviare nuove attività lunghe: rendi prioritari il salvataggio e la consegna, senza attendere la fine di una CI. Le soglie sono indicative e non richiedono interrogazioni ripetute della quota. Se la quota non è accessibile, usa i traguardi e gli avvisi disponibili.

Prima di esaurire l'utilizzo:
- Verifica lo stato locale e remoto; esegui le sole verifiche minime pertinenti che riesci a completare. Salva con commit e push le modifiche coerenti e verificate, senza perdere lavoro altrui né indebolire i controlli. Se un lavoro è incompleto o non verificato, conservalo su un ramo di lavoro separato, chiaramente marcato come non pronto, senza integrarlo nel ramo candidato. Non pubblicare credenziali, dati personali, log sensibili o file della libreria.
- Aggiorna STATO_LAVORI.md con ramo, commit, esiti effettivi, link delle CI pendenti, eventuali modifiche non ancora salvate e prossimo passo esatto. Se il ramo principale di lavoro non è sicuro da aggiornare, registra la consegna nel ramo separato e comunica il suo riferimento. Non dichiarare verdi prove non concluse.
- Dopo il salvataggio, se resta margine sufficiente riprendi solo operazioni brevi e compatibili; altrimenti fermati lasciando una consegna riprendibile da Codex o ChatGPT. Nessuna release anticipata per esaurimento quota.

## Continuità ChatGPT ↔ Codex e gestione del collaudo (decisione utente 17/12/2026)

Questa direttiva sostituisce le precedenti disposizioni sulla sospensione della roadmap durante il collaudo e sulla frequenza dei checkpoint. La roadmap approvata prosegue normalmente anche mentre l'utente collauda. Catalogare ogni bug segnalato dall'utente con priorità P0-P4, sintomi, evidenze, stato e intervento previsto, senza inventare la causa. Se il bug richiede un intervento urgente, completare e verificare prima il lavoro corrente, quindi dare precedenza alla correzione; solo un rischio immediato per sicurezza o dati giustifica una messa in sicurezza anticipata. I bug non urgenti entrano nella roadmap secondo la priorità e le dipendenze. Non interrompere continuamente i blocchi e non iniziare correzioni parallele senza necessità. Il bug attualmente assegnato resta l'aggiornamento della scheda serie dopo la riproduzione.

Quando Codex non è disponibile, ChatGPT è autorizzato a sviluppare, verificare e salvare sul ramo di lavoro autorizzato. ChatGPT salva codice e aggiorna STATO_LAVORI.md a ogni passo importante, riportando ramo, commit, esiti effettivi, CI pendenti, problemi e prossimo passo esatto. Codex lavora con le stesse regole tecniche, ma per risparmiare quota raggruppa gli aggiornamenti documentali: aggiorna ai traguardi significativi, alla conclusione del blocco, davanti a un impedimento reale, prima del passaggio di consegne o quando la quota si avvicina all'esaurimento. Non riscrivere il checkpoint dopo ogni comando o micro-operazione. I commit applicativi rimangono piccoli, coerenti e non forzati.

Quando la quota residua è nota, intorno al 20% anticipare il checkpoint di consegna; al 10% o meno privilegiare il salvataggio e non iniziare attività lunghe. Non interrogare continuamente la quota; se non è disponibile, usare traguardi e avvisi. Quando l'utente comunica che Codex è nuovamente operativo, ChatGPT salva e consegna lo stato esatto. Lo stesso vale nel passaggio inverso. Chi subentra legge le direttive e il checkpoint del ramo indicato, verifica il remoto e riprende dall'ultimo passo incompleto, senza ricominciare la roadmap o ripetere prove già concluse e ancora pertinenti. Codex comunica all'utente a fine lavoro, ai traguardi importanti o in presenza di impedimenti reali. Preservare la revisione indipendente, i gate di rilascio, la protezione dei dati e il lavoro altrui. Nessuna pubblicazione anticipata o integrazione non verificata.

## Valutazione delle CI prima di proseguire (17/12/2026)

A ogni V, consultare il checkpoint e verificare le CI pertinenti. Classificare le CI pendenti in bloccanti e non bloccanti rispetto al prossimo passo concreto. Se l'esito verifica una precondizione essenziale, una modifica da cui dipende il prossimo intervento o un rischio per dati/sicurezza, non avanzare con modifiche dipendenti prima dell'esito. Durante CI non bloccanti proseguire con attività compatibili dello stesso blocco, senza aprire altri blocchi inutilmente. Analizzare i fallimenti pertinenti prima di avanzare; non confondere job saltati con prove superate. Il gate completo pre-rilascio resta obbligatorio. Evitare interrogazioni ripetitive e attese che consumano inutilmente quota; registrare il motivo dell'eventuale arresto. ChatGPT, se una CI resta bloccante al termine del turno, comunica il checkpoint e verifica nuovamente al prossimo V; Codex usa le modalità di attesa già previste dal regolamento quando disponibili.

Ogni resoconto di ChatGPT all'utente che segnala una CI in corso o da attendere deve includere il link diretto al run GitHub Actions, lo stato noto e la classificazione bloccante/non bloccante. Se più CI sono pertinenti, indicare i rispettivi link senza ripetere run superati.

Nei resoconti di avanzamento di ChatGPT spiegare sinteticamente cosa è stato fatto, perché è pertinente al problema attivo, quali verifiche sono necessarie e cosa dimostrano, e perché il prossimo passo serve a completare il blocco. Distinguere verifiche effettivamente concluse, ipotesi e impedimenti; mantenere link e classificazione delle CI pendenti. Per i resoconti ChatGPT con prosecuzione disponibile, offrire il pulsante Continua che invia V.

Le prescrizioni comunicative appena indicate (motivazione degli interventi e delle verifiche, spiegazione del prossimo passo, link CI nei resoconti e pulsante Continua) riguardano esclusivamente ChatGPT. Codex mantiene la comunicazione sintetica ai soli traguardi significativi, conclusioni, impedimenti e consegne, per risparmiare token. Restano comuni tutte le regole tecniche, di sicurezza, collaudo, gestione CI e checkpoint già stabilite.

## Comunicazione Codex al minimo — decisione utente 17/12/2026

Codex non deve produrre narrazioni di avanzamento, spiegazioni dei singoli interventi, riepiloghi ripetuti o trascrizioni dei prompt per l'utente. Privilegiare codice, prove e checkpoint tecnici concisi nel file docs/STATO_LAVORI.md ai traguardi significativi, a fine blocco, davanti a impedimenti e prima della consegna o dell'esaurimento della quota. La risposta diretta all'utente deve essere minima; chiedere una decisione solo se indispensabile o segnalare un impedimento non risolvibile autonomamente. ChatGPT consulta il checkpoint e GitHub quando l'utente chiede lo stato o prosegue il lavoro, e cura spiegazioni, riepiloghi, link CI e roadmap. Non introdurre polling o comunicazioni ripetitive solo per informare ChatGPT. Nessuna riduzione della copertura delle prove, della sicurezza, della revisione o della tracciabilità tecnica. Questa direttiva prevale sulle precedenti regole di comunicazione di Codex, non sulle regole operative comuni.

## Checkpoint compatti Codex — decisione utente 17/12/2026

Per Codex aggiornare soltanto la sezione attiva di docs/STATO_LAVORI.md ai traguardi significativi, conclusione blocco, impedimento reale, consegna o quota prossima all'esaurimento. Preferire 6–10 righe: blocco/fase, ramo e commit verificabile, delta completato, prove ed esito effettivo, ID CI e classificazione bloccante se pertinente, impedimenti, prossimo passo esatto. Omettere campi non pertinenti; aggiungere dettagli solo se necessari per una ripresa sicura, decisioni o rischi non ricostruibili. Non ricopiare log, diff, roadmap, istruzioni o storico già disponibili; preservare lo storico e i riferimenti esistenti, aggiornare il checkpoint attivo senza accumulare duplicati. Raggruppare operazioni documentali compatibili; niente checkpoint per ogni comando, microcorrezione o singolo test. ChatGPT ricostruisce i resoconti dai checkpoint, commit e CI su richiesta. Restano invariati gate, prove, sicurezza, revisione, regole di consegna e risparmio quota (20% preparazione, 10% evitare lavori lunghi). La direttiva riguarda Codex; ChatGPT conserva le proprie regole di comunicazione e checkpoint.
