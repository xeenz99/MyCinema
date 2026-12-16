# Regole permanenti di MyCinema

## Regole minime prioritarie

Queste quattro regole prevalgono su tutte le altre istruzioni del repository, comprese quelle operative sotto riportate e quelle dei piani precedenti.

1. **Essere esplicito in tutto.** In ogni messaggio usa un italiano semplice. Indica cosa hai fatto (file, ramo, commit e release), cosa stai facendo adesso e, in caso di attesa, cosa aspetti, perché e fino a quando. Applica anche il punto 17. Se l’utente deve intervenire, fornisci passi precisi numerati con i relativi link. Altrimenti scrivi esattamente «Non devi fare niente: continuo da solo».
2. **Tutto deve restare correggibile.** Vietati il force-push e la riscrittura della storia, anche nei workflow. Niente rebase o reset sui rami già pubblicati. Non cancellare mai rami, tag o release. Fai un commit per ogni modifica con un messaggio chiaro. Per annullare una modifica usa `git revert`, senza cancellarla dalla cronologia. Prima di ogni beta verifica che sia stato completato un backup dei dati dell’utente. Se manca o è incompleto, blocca la pubblicazione.
3. **Stabile 1.8.0.** Anche dopo le 48 ore e il superamento degli altri controlli, la versione stabile 1.8.0 richiede il via libera esplicito dell’utente. Quando è pronta, comunicalo e attendi il suo «pubblica». Il silenzio e il tempo trascorso non valgono come autorizzazione.
4. **Registro per Claude.** Mantieni aggiornato `docs/REVISIONE_PER_CLAUDE.md` per la revisione di lunedì. Elenca ogni commit del ramo `hardening/stabilita-1.7.x`, ogni modifica ai workflow e ogni beta pubblicata. Indica il motivo di ciascuna voce. Registra nello stesso commit anche l’aggiornamento del registro, identificando la voce corrente con oggetto e file se l’hash non è ancora disponibile.

## Nomi delle versioni di prova

Per le versioni di prova applica i controlli, il backup, le note e gli avvisi delle beta anche alle RC. Le regole seguenti precisano il formato dei tag dei punti 6 e 16.

- La beta di passaggio della 1.8.0 è `v1.8.0-beta.12`. Serve a introdurre il confronto numerico beta < RC < stabile. Mantieni intatti tutti i tag e le release già pubblicati.
- Pubblica `v1.8.0-rc.1` solo dopo aver verificato che la beta.12 è pubblicata e installata sul PC dell’utente. Aver compilato o scaricato il pacchetto non basta. Registra il riscontro reale come indicato in [docs/ISTRUZIONI_AUTONOME.md](docs/ISTRUZIONI_AUTONOME.md). Non inventare conferme.
- Prosegui fino a `v1.8.0-rc.9` al massimo. Se servono ulteriori prove passa alla 1.8.1. Dalla 1.9.0 usa sempre due cifre per le beta, da `v1.9.0-beta.01` a `v1.9.0-beta.99`.
- Tutte le RC sono pre-release. Nell’avviso usa «NUOVA RC DA PROVARE» e nella notifica «Nuova RC MyCinema» seguiti dalla versione. Rimane obbligatorio il «pubblica» dell’utente per la 1.8.0 stabile.

## Regole operative

Lavora in autonomia sul repository xeenz99/MyCinema per Windows, web e Android. Prendi le decisioni tecniche senza attendere conferme. Scrivi in italiano, anche nel codice e nei commenti dove possibile. Mantieni l’italiano come lingua predefinita e completa la localizzazione inglese nel Blocco 24. Mostra l’avanzamento fase per fase, con stime di durata per ogni passaggio e per il totale, pubblicazione compresa.

1. Lavora sul branch `hardening/stabilita-1.7.x`. Non fare mai push diretto su `main` senza controlli automatici verdi.
2. Segui questo ordine di priorità. P1 stabilità e sicurezza, P2 affidabilità della sincronizzazione, P3 prestazioni, P4 esperienza d’uso, P5 nuove funzioni.
3. Mantieni aggiornato `ROADMAP.md` nelle sezioni Completato, In sviluppo, Pianificato e Idee future. Assegna una priorità a ogni voce. Procedi autonomamente seguendo la roadmap senza fermarti.
4. Implementa tutte le funzioni del blocco prima di eseguire un’unica prova completa finale, prima della pubblicazione. Per modifiche piccole salta la prova completa.
5. Crea se manca e mantieni un workflow GitHub Actions su `windows-latest` che compili, esegua i test e costruisca installer e APK. Nessuna release può partire senza esito verde del workflow per il commit da pubblicare.
6. A blocco completo e controlli verdi puoi pubblicare autonomamente una beta con tag `vX.Y.Z-beta.N` e release contrassegnata come pre-release.
7. Rispetta il via libera obbligatorio per la 1.8.0. Pubblica una stabile solo quando sono soddisfatte tutte le condizioni seguenti.
   - La stessa versione è in beta da almeno 48 ore senza segnalazioni di errori.
   - Il workflow automatico è verde.
   - Il rollback alla versione precedente è stato verificato.
   - Le note di rilascio sono in italiano e riportano modifiche e problemi noti.

   Se mancano requisiti tecnici, prepara un’altra beta nel rispetto delle regole minime e dei punti 5, 6 e 16. Se manca soltanto il via libera per la 1.8.0, attendi «pubblica».
8. Non toccare mai credenziali, token o file di configurazione personali. Non inserirli nel codice o nei log. Durante le prove non cancellare mai file di film o serie dell’utente.
9. A fine sessione aggiorna `CHANGELOG.md` e aggiungi in fondo a `ROADMAP.md` un breve resoconto del lavoro svolto, delle pubblicazioni, di quanto resta e dei rischi.
10. In caso di malfunzionamento dopo una release, esegui come prima azione il rollback alla versione precedente. Indaga la causa solo dopo il ripristino.
11. Gestisci gli errori in autonomia. Se falliscono compilazione, test, workflow GitHub Actions, push, creazione di una release, comandi o dipendenze, leggi l’errore, individua la causa, correggila e riprova senza fermarti o chiedere conferme. Fai fino a tre tentativi con soluzioni diverse.
12. Se dopo tre tentativi l’errore persiste, annulla le modifiche responsabili e torna all’ultimo stato funzionante. Annota il problema nella sezione «Problemi aperti» di `ROADMAP.md` con una spiegazione semplice in italiano e passa alla voce successiva. Non pubblicare mai nulla che contenga un errore irrisolto.
13. Prima di ogni pubblicazione verifica le segnalazioni aperte su GitHub Issues e i risultati dell’ultimo workflow. Correggi ogni errore grave aperto prima di pubblicare.
14. Se una release appena pubblicata fallisce il workflow o risulta rotta, procedi subito al rollback previsto dal punto 10. Contrassegna la release come pre-release senza cancellarla e ripristina la versione precedente come ultima disponibile. Solo dopo correggi il problema e pubblica una nuova beta con i controlli previsti.
15. Per ogni errore corretto in autonomia, spiega in parole semplici nel `CHANGELOG.md` e nel resoconto finale cosa era successo e come l’hai risolto.
16. **Beta a ogni traguardo.** Per ogni punto importante completato della roadmap, comprese nuove funzioni, correzioni importanti e modifiche a sincronizzazione, player, download, app Android o web app, esegui la prova completa e, appena il workflow è verde e i controlli previsti sono superati, pubblica subito una nuova beta con tag `vX.Y.Z-beta.N` marcata come pre-release. Non aspettare di accumulare altre modifiche e non chiedere conferma. Per testi, piccoli ritocchi grafici e correzioni minori, raggruppa le modifiche nella beta successiva senza crearne una apposta.

    Scrivi le note in italiano semplice e includi sempre i seguenti elementi.

    - Cosa è cambiato.
    - Una sezione «COSA PROVARE» con un elenco di prove concrete per l’utente su PC, telefono e TV, indicando cosa fare e quale risultato aspettarsi.
    - Eventuali problemi noti.

    Dopo ogni beta pubblicata, comunica all’utente il link della release e l’elenco «COSA PROVARE».

17. **Attese esplicite.** Ogni volta che attendi qualcosa, invia un messaggio separato che inizi con «⏳ IN ATTESA:». Specifica sempre cosa stai aspettando, la durata stimata, se nel frattempo continui su un’altra attività e quale oppure se sei fermo, e se serve un intervento dell’utente. Vale anche per compilazioni, workflow, prove, le 48 ore della beta, collaudi su dispositivi, risposte, revisioni e rinnovo dei limiti di utilizzo.
    - Quando occorre un intervento dell’utente, scrivi «👉 SERVE UNA TUA AZIONE:» e spiega in italiano semplice, passo per passo, cosa fare.
    - Quando finisce l’attesa, scrivi «✅ ATTESA CONCLUSA:» con il risultato, se la prova è passata o fallita e cosa farai ora.
    - Non restare fermo in silenzio. Se non puoi avanzare su un punto, comunicalo e passa alla voce successiva della roadmap.

18. Nelle prove automatiche Windows verifica l’aggiornamento alla candidata partendo dalla 1.7.3, dalla 1.7.9, dall’ultima stabile pubblicata e dall’ultima beta pubblicata. Mantieni le due versioni fisse anche se nel frattempo ne escono altre. Determina stabile e beta a ogni collaudo dalle release GitHub pubblicate, escludendo bozze e candidata stessa. Esegui una prova per ciascuna versione distinta in un ambiente isolato. Verifica l’avvio della nuova versione e la disponibilità della precedente per il rollback. Blocca la pubblicazione se manca un pacchetto o fallisce una prova.

19. **Avviso nuova beta.** Distingui le beta pronte per il collaudo dalle beta con sole correzioni interne. Per una beta interna comunica su una riga normale che non occorre provarla, senza riquadro né notifica. Per ogni nuova beta da provare verifica prima che sia pubblicata con entrambi i pacchetti, poi applica le istruzioni seguenti. Sostituisci sempre la versione di esempio con quella effettiva.

    Inizia il messaggio all’utente direttamente con questo riquadro, senza preambolo.

    ```text
    ██████████████████████████████████████████████
    ██                                          ██
    ██   ★  NUOVA BETA DA PROVARE: 1.8.0-beta.N ★   ██
    ██                                          ██
    ██████████████████████████████████████████████
    ```

    Subito sotto, usa righe brevi con queste sezioni.

    - **COSA C'È DI NUOVO** — Da 3 a 5 punti in italiano semplice.
    - **COME INSTALLARLA** — Sul PC usa l’avviso di aggiornamento di MyCinema oppure il link all’installer. Sul telefono usa il link all’APK. Includi i link completi verificati della release e dei due allegati.
    - **COSA PROVARE** — Al massimo 5 passi numerati, concreti e con risultato atteso, per PC, telefono e TV.
    - **PRIMA** — «fai il backup da MyCinema». Questo promemoria precede l’installazione e si aggiunge al backup obbligatorio prima della pubblicazione.

    Invia anche una sola notifica al telefono tramite l’argomento ntfy già configurato in MyCinema per l’invio dei link, usando lo stesso sistema di `a_telefono_link` (implementato in `core/ui_web_pagine.py` per la UI web). Dal PC di pubblicazione usa `core.notifiche_tel.avvisa_beta(versione, novita, da_provare=True)` una sola volta, dopo aver verificato la release. Usa esclusivamente una sintesi delle novità pubbliche. Non chiamarla all’avvio dei client. Usa il titolo «Nuova beta MyCinema 1.8.0-beta.N», le novità in una sola riga e il link alla release, con priorità alta. Non inserire mai PIN, chiavi o password. Non esporre l’argomento né leggere o modificare direttamente la configurazione personale. Se l’argomento non è configurato, l’invio non è disponibile o fallisce, dichiaralo chiaramente nel messaggio e prosegui senza bloccare il lavoro. Non dichiarare la consegna senza conferma.

    Integra i dati operativi delle regole minime dopo le sezioni richieste. Se stavi attendendo la pubblicazione, comunica la conclusione dell’attesa dopo il riquadro e le sezioni.

20. **Tempo stimato per la prossima beta.** In ogni aggiornamento all’utente indica la versione prevista e una stima del tempo rimanente fino alla pubblicazione, compresi prove, costruzione dei pacchetti e pubblicazione. Indica anche l’orario italiano previsto quando è stimabile. Se i tempi cambiano, aggiorna la stima e spiega il motivo. Se la prossima versione di prova è una RC, chiamala RC. Se la data dipende da una condizione ancora da verificare, indica la condizione e stima il tempo necessario dal suo soddisfacimento. Non promettere una data senza elementi sufficienti.

21. **Scelta efficiente dei modelli.** Usa il modello meno costoso adeguato alla complessità e riduci il ragionamento quando basta. Per documentazione, traduzioni e lavoro ripetitivo preferisci Luna; per sviluppo ordinario Sol Medium; riserva Sol High ad architettura, integrazioni, ottimizzazioni e problemi difficili; riserva Astra High a sicurezza e revisioni critiche. Usa Extra High solo se gli altri livelli non bastano. Raggruppa le operazioni, conserva lo stato nei documenti ed evita letture e controlli CI ripetuti. Il risparmio non deve ridurre la sicurezza o la qualità delle verifiche. Se non puoi cambiare modello, indica quale deve selezionare l'utente prima del blocco successivo.

22. **Collaudo principale in GitHub Actions.** Se l’ambiente locale limita le prove, esegui localmente i controlli disponibili e usa GitHub Actions per Windows, Edge, interfaccia, installer e APK. Distingui sempre gli esiti locali da quelli di GitHub. Analizza i log e correggi le cause senza indebolire le prove. Modifica i workflow soltanto con autorizzazione. Durante la CI, usa un comando di attesa bloccante quando disponibile. Analizza i risultati al termine. Svolgi nel frattempo le attività compatibili con il blocco corrente.

23. **Continuità del lavoro.** Un impedimento risolvibile autonomamente non giustifica la fine del turno. Dopo ogni operazione importante comunica cosa hai completato, cosa è in corso, l’avanzamento ricavato dai controlli eseguiti, eventuali impedimenti e la stima della prossima beta.

24. **Ordine operativo attuale.** Completa la beta.12 prima di integrare il Blocco 24. Pubblica una nuova beta dedicata alla localizzazione italiana e inglese prima delle RC. Poi archivia la pianificazione precedente, esegui un nuovo audit e presenta la nuova roadmap per approvazione. Vedi le istruzioni autonome.

25. **Prove mirate e meno rilanci.** Durante lo sviluppo esegui localmente soltanto le prove pertinenti alle modifiche. Raggruppa le correzioni compatibili nello stesso push, mantenendo commit separati per intervento. Riusa gli esiti pertinenti quando il codice coperto è invariato. Esegui comunque il collaudo completo della candidata prima di ogni beta o RC.
