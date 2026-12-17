# MyCinema · roadmap in attesa del nuovo audit

La pianificazione precedente, con le priorità e gli avanzamenti storici, è conservata nell’[archivio](docs/archivio/ROADMAP-fino-a-beta13.md). La [pianificazione condivisa e la lista di riserva](docs/ROADMAP_CONDIVISA.md) restano consultabili come storico.

## Completato

- [1.8.0-beta.13](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.13) pubblicata dopo il collaudo completo. Consegna del Blocco 24, correzione del controllo aggiornamenti e sfumatura nelle schede su PC e telefono.

- **P1 — Identificazione TMDB e protezione della libreria.** Riconoscimento con titoli esatti e alternativi, anno, tipo e verifica della numerazione. Scelta permanente per ID da PC, con ricerca per titolo, anno o ID. Anteprima di file e cartelle, conferma separata, controllo dei conflitti e registro di recupero. Conservare cronologia, preferiti, episodi mancanti, posizioni Jellyfin e preferenze di pulizia. Prove grafiche IT/EN e [collaudo integrale #1086](https://github.com/xeenz99/MyCinema/actions/runs/49958586187) conclusi. Pubblicata nella [beta.14](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.14), con installer e APK verificati.

## P1 — Regressione collaudo reale beta.14: serie duplicata dopo correzione TMDB (17/12/2026)

**Stato: correzione in verifica per la beta.15. Priorità prima del nuovo audit e delle ottimizzazioni P3.** Il catalogo riunisce i gruppi per ID TMDB verificato, conserva gli alias per la cronologia e protegge le cartelle riconciliate dalla pulizia automatica. Il collaudo integrale precede ogni decisione di pubblicazione.

- Su PC, dopo «Correggi identificazione», Attack on Titan appare correttamente come L'attacco dei giganti (2013), ma la pagina Anime mostra due schede con stessi titolo, anno, copertina e quattro stagioni. La prima è «In visione», S1: 2/25 visti, 12 sul PC, Continua S01E03; la seconda «Non iniziato», S1: 0/25 visti, 13 sul PC, Inizia S01E13. La cancellazione automatica è disattivata dall’utente.
- Ipotesi da verificare in sola lettura: due gruppi complementari di episodi (S01E01–12 e S01E13–25) associati alla stessa serie TMDB ma a identità locali distinte. Non assumere che gli insiemi siano disgiunti, che i percorsi siano duplicati o che la rinomina fisica sia stata confermata. Controllare ID TMDB effettivi, file, numerazione, alias, archivio, catalogo, cache e stato Jellyfin prima di intervenire.
- Correggere la riconciliazione delle identità locali della stessa serie verificata: una sola scheda coerente, unione degli episodi univoci per stagione/numero, conservazione delle copie fisiche anche in caso di collisioni, cronologia (anche senza file), preferiti, stato visto/non visto per profilo, posizione di ripresa e associazione permanente. Non unire opere diverse solo per titolo o metadati simili. Se gli insiemi sono davvero complementari, il risultato atteso è S1: 25 episodi sul PC, 2 visti, 23 da vedere, Continua S01E03; non imporre tali conteggi se la libreria reale è cambiata nel frattempo.
- Riparare anche i cataloghi già interessati dalla beta.14, in modo idempotente, persistente dopo riavvio e nuova scansione. Non limitarsi a nascondere la seconda scheda; non cancellare file o record in modo distruttivo, non sovrascrivere progressi, non rinominare senza conferma e non riattivare la pulizia. In caso di ambiguità sospendere l'unificazione e chiedere conferma. Usare backup verificato e dati isolati; nessuna modifica ai dati domestici durante la diagnosi.
- Prove di regressione: due cartelle con episodi complementari; episodi sovrapposti senza perdita di copie; due opere distinte con titoli simili; vecchie identità, storico senza file, più profili, progressi Jellyfin, riavvio/scansione ripetuta, pulizia disattivata e protezione con pulizia attiva. Verifica grafica della scheda unica e dei conteggi. Suite completa obbligatoria prima del rilascio, secondo AGENTS.md. Collaudo reale dell'utente dopo la correzione.

## Prossimo passo

- Nuovo audit sul programma funzionante. La nuova roadmap dovrà basarsi sui risultati verificati, includere la valutazione di AI Doctor Developer Edition e ricevere l’approvazione dell’utente prima dello sviluppo.
- Seguire [lo stato dei lavori](docs/STATO_LAVORI.md) e le [regole operative](AGENTS.md). Nessuna RC avviata.

## Regione dei contenuti — proposta P5 approvata dall’utente (16/12/2026)

Da includere nella nuova roadmap, senza avviare lo sviluppo prima dell’audit e dell’approvazione complessiva. Selettore della regione esclusivamente nella pagina Calendario/Uscite, ben visibile accanto ai filtri, senza duplicarlo nelle Impostazioni. Scelta tra globale e paesi supportati, preferenza persistente dopo riavvio e indipendente da lingua dell’interfaccia e dei contenuti. Obiettivo: uscite e consigli di film popolari pertinenti alla regione scelta. Verificare preventivamente le API TMDB, distinguendo disponibilità/date regionali da effettiva popolarità regionale: non presentare una classifica globale filtrata come popolarità locale se i dati non lo consentono. Prevedere fallback dichiarato, prove di cambio regione e persistenza, PC e telefono. Priorità P5, versione da definire dopo audit.

## Ottimizzazione delle prove locali — P3, approvata dall’utente (17/12/2026)

Stato: da fare dopo la pubblicazione della beta.14; non interrompere il collaudo corrente né modificare la candidata per questo blocco. Inserire nell’audit e nella nuova roadmap, nel rispetto di AGENTS.md. Modello consigliato: Sol Medium; Sol High se emergono problemi di isolamento/concorrenza.

- Misurare la baseline locale su Windows, separando preparazione, prove unitarie, grafiche, compilazioni e collaudo integrale; registrare versione, ambiente, conteggi, esiti e tempi su più esecuzioni comparabili.
- Progettare un esecutore locale con modalità rapida, mirata e completa, parallelizzando solo i gruppi realmente indipendenti. Limitare i processi concorrenti e le risorse in modo configurabile (Ryzen 5 3600, 6 core/12 thread); evitare saturazione durante visione, gaming e transcodifica.
- Isolare per processo database, directory temporanee, variabili di ambiente, porte, log e risorse; mantenere seriali i test con stato globale o risorse esclusive. Nessun accesso in scrittura alla libreria, al database o a Jellyfin domestico; ripulire solo le risorse create dalle prove.
- Evitare preparazioni e compilazioni duplicate solo con chiavi di invalidazione affidabili; non riutilizzare esiti di prove precedenti come sostituto dell’esecuzione corrente.
- Produrre un resoconto aggregato con esiti, tempi, conteggi, test saltati e codice di uscita non zero per errori, timeout o prove obbligatorie mancanti. Verificare anche la propagazione di un fallimento intenzionale e l’assenza di processi residui.
- Confrontare copertura e risultati con la suite seriale di riferimento, ripetere i benchmark a freddo e a caldo e verificare eventuali instabilità. Obiettivo indicativo: riduzione del tempo locale del 50–70%, da misurare e non garantita; privilegiare affidabilità e basso impatto sul PC.
- Nessuna riduzione della copertura, nessuna modifica dei gate di pubblicazione o dei workflow senza autorizzazione. Il collaudo integrale GitHub del commit candidato rimane obbligatorio per i rilasci. Consegnare risultati, rischi, istruzioni d’uso e revisione indipendente.
