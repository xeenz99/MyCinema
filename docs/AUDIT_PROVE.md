# Audit prove — inventario e risultati (17/12/2026)

Stato parziale, non attestazione di copertura. Base applicativa 4fac2ec; audit su rami sperimentali non distribuibili. Nessuna modifica ai gate di rilascio. Prove fisiche separate.

## A1 — inventario preliminare

72 moduli prove_*.py e 9 ausiliari sul ramo applicativo; le nuove prove di mutazione sono su rami separati. Conteggi per metodo/funzione, non per scenario, e righe assert non equivalenti a copertura. Durata per modulo da misurare; nessuna eliminazione autorizzata sulla sola base del conteggio.

| Modulo (prove/) | Metodi / funzioni | Livello e dipendenze osservate | Decisione / approfondimento |
|---|---:|---|---|
| prove_player.py | 65 | Python unittest, HTTP simulato, core.player, sessioni e risorse | Inventario preliminare; mantenere isolamento, proxy, progressi, sicurezza |
| prove_player_sessione_web.py | 3 | Node, app.js reale estratto, mock rete/DOM, app.css | 3 mutazioni rilevate sul recupero; test refresh e CSS da approfondire; Node obbligatorio per audit |
| prove_passaggio_episodio.py | 1 | Node, app.js, video/rete simulati | 3 mutazioni rilevate; mantenere; manca regressione trascinamento/autoplay |
| prove_ripresa_episodio.py | 5 | streaming, Dati, mock Jellyfin e identità | Selezione ultimo episodio, ambiguità, file assente; conservare |
| prove_titoli_coda.py | 5 | streaming, mock | Inventario preliminare |
| prove_sottotitoli.py | 3 | core.sottotitoli, file temporanei/mock | Inventario preliminare |
| prove_ripresa_android.py | 3 | sincronizza, mock | Trasferimenti, non ripresa video; categoria Android |
| prove_reset_visti.py | 6 | visti/catalogo, registro temporaneo | timestamp uguale, legacy, alias e reset manuale; 2 mutazioni rilevate |
| prove_storico_jellyfin.py | 9 | streaming/visti/identificazioni, rete simulata | 1 mutazione rilevata; inventari incompleti e cache da approfondire |
| prove_riconciliazione_serie.py | 9 | archivio, catalogo, identificazioni, media, pulizia, TMDB, visti, Dati/Pagine | fixture temporanee, gruppi e omonimie; inventario preliminare |
| prove_sincronia.py | script autonomo | HTTP locale, streaming/visti/profili | classificare separatamente dagli unittest; non rimuovere |
| prove_autenticazione_profili.py | 16 | credenziali, impostazioni, profili, streaming, mock | inventario preliminare; identità, token, migrazione |
| prove_sicurezza_ui_web.py | 14 funzioni | Server, HTTP, thread, tempfile | script autonomo, PIN/sessioni/origine/segreti; mantenere dipendenza di sicurezza |
| prove_sicurezza_telefono_link.py | 1 | Pagine, mock | inventario preliminare; link senza PIN |
| prove_percorsi_profili.py | 34 | da_vedere, profili, visti, tempfile, mock | migrazione, rollback, isolamento; inventario preliminare |
| prove_backup.py | 50 | backup, aggiornamenti, filesystem, SQLite | inventario preliminare; conservare integrità e recovery |
| prove_ripristino.py | 8 | archivio_db, backup, SQLite, filesystem | inventario preliminare; staging/rollback |
| prove_profili.py | 5 | profili, filesystem temporaneo | registro legacy, isolamento, duplicati e corruzione |
| prove_profili_web.py | 7 | Pagine, aggiornamenti, profili, streaming, mock | arresto lavori, cambio profilo e recupero |
| prove_credenziali.py | 2 | credenziali, filesystem, mock | identificativi e archiviazione cifrata; verificare copertura DPAPI reale |
| prove_impostazioni_profili.py | 3 | impostazioni, profili, tempfile | isolamento notifiche e migrazione |
| prove_ui_profili.py | 6 | PaginaImpostazioni, mock | verifica account, arresto lavori, rollback cambio profilo |
| prove_archivio_db.py | script autonomo | SQLite, tempfile, thread | inventario preliminare; cache e persistenza |
| prove_archivio.py | 5 | archivio, impostazioni, tempfile, mock | metadati e copertine dopo cancellazione |
| prove_impostazioni.py | 6 funzioni | impostazioni, tempfile | recupero JSON, scritture protette, controllo pannelli |
| prove_pulizia_visti.py | 12 funzioni | pulizia_visti, filesystem temporaneo, thread/mock | soglie, file da tenere, interruzione, ultima puntata |
| prove_residui_serie.py | 6 | pulizia_visti, tempfile, mock | residui, file sconosciuti, serie mai viste |
| prove_ciclo_vita.py | 63 metodi test | ciclo_vita, streaming, aggiornamenti, media, UI, thread/mock | arresto, callback, timeout, lavori concorrenti; helper prova_arresto non contato |

28 moduli esaminati a livello diverso: non tutti con asserzioni riesaminate. Restano 44 moduli e 9 ausiliari da classificare in modo dettagliato.

## A2 — mutazioni isolate

| Mutazione | Prova originale | Esito |
|---|---|---|
| perdita_offset | passaggio episodio | rilevata |
| riuso_posizione | passaggio episodio | rilevata |
| episodio_errato | passaggio episodio | rilevata |
| risposta_obsoleta | recupero/ping sessione | rilevata |
| recupero_dopo_chiusura | recupero/ping sessione | rilevata |
| errore_in_background | recupero/ping sessione | rilevata |
| reset_uguale_accettato | reset stesso giorno | rilevata |
| alias_ambiguo_accettato | grafia ambigua | rilevata |
| copia_vista_sottratta | storico grafie diverse | rilevata |

Player: [5a74ef7 / CI 50132648333](https://github.com/xeenz99/MyCinema/actions/runs/50132648333), Windows 586 test, 3 skip POSIX, baseline e ripristino verdi. Dati: [d6b74ec / CI 50134404016](https://github.com/xeenz99/MyCinema/actions/runs/50134404016), Windows 585 test, 3 skip POSIX, tre mutazioni rilevate con baseline/ripristino. Rami separati: 9 mutazioni su due esperimenti, non unico checkout cumulativo. Nessuna sopravvissuta tra queste nove; non implica copertura completa.

Profili: [dd04a33 / CI 50137018709](https://github.com/xeenz99/MyCinema/actions/runs/50137018709), tre mutazioni rilevate (token legacy altro profilo, identità incoerente, credenziale cambiata); 585 test in 36.603s, 3 skip POSIX, tutti i sette job previsti verdi. Totale 12/12 su tre esperimenti.

Backup: commit 41e871e, tre mutazioni preparate (volume identico, alterazione file, ripristino senza verifica hash), ancoraggi univoci, ambiente dati isolato per subprocess, [CI 50138513740](https://github.com/xeenz99/MyCinema/actions/runs/50138513740) verde 7/7: tre mutazioni rilevate, baseline/ripristino verdi, 585 test in 36.746s, 3 skip POSIX. Totale 15/15 su quattro esperimenti. Nessuna modifica applicativa.

Anomalie: primo esperimento CRLF corretto; timeout lingua Node 10s non riprodotto al rerun; inizializzazione WebView2 e trascinamento finestra non superato, rerun grafica verde. Cause non dimostrate; non aumentate soglie.

## A3 — misurazione selettore

CI completa sviluppo 377s, mirata storico 129s (singolo confronto, -66%); gate integrale invariato, unitari completi mantenuti. Ultima CI dati completa: Windows 285s, schermate 302s, web390 223s, web412 212s, giro 182s, piano 15s, risultati 8s. Job paralleli: non sommare per stimare attesa.

Da fare: matrice precisa per tutti i componenti, separare prove grafiche funzionali e schermate, verificare gli script autonomi, fallback full per ignoti e dipendenze ambigue. A4/A5 non avviate.

### Tempi per fase (cinque CI riuscite, 17/12)

Prove generali Windows: 162, 152, 150, 157, 162 s (media 156,6 s; coda 4–5 s). Edge schermate: 246, 230, 225, 261, 293 s (media 251 s; coda 5–7 s). Calcolare attesa dal passo attivo, non soltanto dall'avvio job; considerare il massimo dei job paralleli e il riepilogo finale. Sono stime, non garanzie.

### Sicurezza web: approfondimento

Le 14 funzioni di prove_sicurezza_ui_web.py usano handler e server simulati, richieste e cookie finti, orologio controllato e filesystem temporanei. Coprono binding locale, chiave, sessione telefonica, scadenze, origine, allowlist azioni, redazione dati, PIN/backoff concorrente e persistenza, percorsi opachi e statici. La prova dispatcher usa handler finti per tutti i p_*; non sostituisce le prove con dati e pagine reali in foto_web.py. Il test statici cerca stringhe sentinella, non dimostra l'assenza di tutti i segreti. Preservare entrambe le categorie nella selezione. Possibile miglioramento: test distinti per scadenza e origine, con controllo positivo e negativo; test end-to-end con server reale e credenziali esclusivamente sintetiche. Nessuna modifica alle protezioni o al codice applicativo.

### Estensione inventario A1 — ricognizione statica dei 44 moduli restanti

Base 65fae62, file letti dal repository. U = unittest; S = script/runner autonomo. Numero = metodi test_ o funzioni prova_ (— = runner con struttura differente, non zero scenari). Classificazione preliminare; fixture, asserzioni e tempi per singolo scenario ancora da approfondire. Nessun test eseguito in questo passaggio.

| Modulo (prefisso prove_) | Tipo / numero | Requisito e dipendenze principali |
|---|---|---|
| accessibilita_web | U 29 | struttura JS/CSS, focus, layout; non sostituisce browser |
| aggiorna_ora | U 6 | aggiornamenti, ui_web_pagine, arresto lavori e installer |
| amministratore | U 3 | streaming, esito PowerShell elevato e cleanup |
| analisi_spazio | S 5 | analisi_spazio, filesystem, limiti e interruzione |
| android | U 15 | android, sincronizza, ADB simulato, timeout e stop |
| arrivo_jellyfin | U 3 | streaming, rilettura libreria per nuovi file |
| avvio_windows | U 8 | sfondo, segnale_launcher, avvio e segnali atomici |
| avviso_beta | U 5 | notifiche_tel, rete simulata, riservatezza |
| basso_regime | U 13 | coordinatore, sincronizza, streaming, attività, carico/stop |
| cataloghi_it_en | U 2 | lingua, generi, controlla_traduzioni, persistenza |
| catalogo | S — | catalogo, JSON e scrittura interrotta |
| centro_controllo | S 5 | streaming, ui_web_pagine, rete e lavori |
| cerca_globale | U 5 | TMDB, ui_web_pagine, ricerca locale/online |
| consigli | U 9 | media, TMDB, impostazioni, raccomandazioni e storico |
| cornice_web | U 4 | ApiFinestra, mock sincroni, trascinamento/fullscreen |
| cronologia_copertine | U 1 | archivio, ui_web_pagine, copertine cronologia |
| diagnostica | S 1 funzione prova_ | diagnostica, log, rotazione e riservatezza |
| generi | S 7 | Dati/Pagine, ricerca bilingue e filtri server |
| generi_italiano | U 4 | generi, normalizzazione e lingua |
| identificazione_tmdb | U 16 | identificazioni, catalogo, media, streaming, visti, rinomina e rollback |
| istanza_unica | U 4 | sfondo, socket/concorrenza, backup distinti |
| limite_aggiornamenti | U 5 | aggiornamenti, lingua, cache/rate limit |
| lingua_client_web | U 1 | JS reale estratto, Node, lingua e player |
| migrazione | U 4 | migrazione DeviceDesk, temporanei, ripresa e precedenze |
| monitor_risorse | S — | monitor_risorse, campionamento simulato |
| nome_dispositivo | U 7 | ui_web, distinzione app/browser e sessioni |
| persona | U 10 | TMDB, Pagine, ruoli e budget richieste |
| pulizia_rimandata | U 4 | pulizia_visti, identificazioni, guardiano e visione |
| raccolta | S 3 | raccolta, trasferimento interrotto e conservazione originale |
| riposo_minuti | U 2 | impostazioni, streaming, Pagine, durata sonno |
| rollback | U 21 | rollback, launcher, backup, profili, UI e recovery |
| schermo_intero_pc | U 2 | ApiFinestra, thread/BeginInvoke simulato, idempotenza |
| sintassi | U 2 | compilazione Python ricorsiva in directory temporanea |
| stati_locandine | U 5 | archivio, catalogo, media, Dati, disponibilità e visti |
| statistiche | U 3 | statistiche, date, durate e dati malformati |
| tailscale | S 9 | tailscale, Pagine, PWA, subprocess simulato |
| tecnico_beta3 | U 2 | Dati, cache Home e testo installer |
| tema_jellyfin | U 9 | tema_jellyfin, Pagine, CSS utente e accesso |
| uscite_extra | U 7 | TMDB, visti, Pagine, filtri e calendario |
| vendor | U 2 | hash e licenze vendor web |
| versioni | U 19 | aggiornamenti, rollback, launcher, canali e tag |
| visti_telefono | U 2 | visti_telefono, notifiche, lingua, streaming |
| windows | S — | integrazione multi-modulo, runner e report Windows |
| launcher | U 35 | launcher, manifest, fallback, segnali, esecuzione |

Ausiliari (9/9 censiti): controlla_pe.py (subsystem EXE), controlla_traduzioni.py (chiavi/segnaposto e CLI), finto_mycinema.py (fixture eseguibile avviatore), foto_web.py (server isolato, Edge, DOM e screenshot), schermo.py (risoluzione Windows), unisci_foto_web.py (aggregazione e completezza report), verifica_grafica.py (Playwright/Chromium), verifica_identificazione_grafica.py (flusso TMDB browser), verifica_riconciliazione_grafica.py (fixture riconciliazione e browser).

Workflow (8/8 censiti): prove.yml (selettore, unitari, script, browser, report); prove-affidabilita-dati.yml (audit separato Windows); prove-ciclo-vita.yml (audit separato sicurezza/dati/lifecycle); prove-avviatore.yml (unitari e binari veri); installer.yml (build e collaudo installazione); apk.yml (build Android); diagnosi.yml (actionlint); pubblica-beta.yml (gate e pubblicazione). Non cambiare gli ultimi sette workflow.

### A3 — duplicazioni e rischi del selettore

- In prove.yml il discovery Windows cerca unittest.TestCase e la guardia __name__ == "__main__". Verificato sui nove file poi richiamati direttamente: rollback, tecnico_beta3, android, ciclo_vita, ui_profili, profili, percorsi_profili, backup, ripristino. Tutti soddisfano il discovery e terminano con unittest.main: candidati a evitare la seconda esecuzione nello stesso job di sviluppo, ma prima dimostrare stessa lista/esito dei casi, isolamento equivalente e reporting in presenza di fallimento; l'esecuzione in processo separato può rivelare contaminazioni. Non eliminare test o passaggi del gate integrale. CI 50126708950, job 154563062605, conferma esecuzione di tutti gli step pertinenti; non ancora misurato risparmio.
- Non sono duplicati del discovery: sincronia, impostazioni, pulizia_visti, raccolta, archivio_db e prove_windows (runner autonomi). Conservare anche sicurezza_ui_web, tailscale e generi eseguiti nel job web. Gli audit separati affidabilita-dati e ciclo-vita ripetono varie suite ma conservano evidenza indipendente; avviatore/installer verificano anche binari reali. Nessun cambio a questi workflow.
- Fullscreen: cornice_web verifica risposta sincrona e comando ignorato; schermo_intero_pc verifica thread asincrono, stato e idempotenza. Sovrapposizione solo parziale: mantenere entrambi. Sintassi: prove_sintassi copre ricorsivamente anche file fuori da core/ui; compileall e py_compile hanno scope diversi: non rimuovere senza confronto. Cataloghi: unitario invoca controlla(), CLI ha contratto di exit code distinto; mantenere il controllo.
- Lacuna selettore: unknownCore attiva generic_core e solo backup/restore/settings/sqlite, non full; core/player.py, core/credenziali.py, core/profili.py e altri non classificati possono quindi saltare script funzionali pertinenti anche con unitari completi. Inoltre il job web lega sicurezza/Tailscale/generi alle schermate; separare logicamente le verifiche di sviluppo solo dopo mappa e test. Non classificare come noto un file senza dipendenze accertate. Modifiche UI mantengono browser e responsive pertinenti; ignoti/misti e candidata devono ricadere nel full secondo AGENTS.
- Prossimo: costruire matrice conservativa e casi di regressione del selettore su ramo separato, includere file ignoti, player/profili, sicurezza, cambi misti e manuale/candidata. Misurare tempi per step e lista test effettiva; non modificare workflow sul ramo applicativo prima della prova. Nessuna CI avviata dal checkpoint documentale.

Inventario preliminare: 72/72 moduli, 9/9 ausiliari, 8/8 workflow. A1 non chiusa (durate e mappa requisito/fixture/asserzioni dettagliata mancanti); A2 mutazioni confermate 15/15 in quattro esperimenti; A3 analisi statica duplicazioni avviata, nessuna deduplicazione integrata. A4/A5 non avviate.

### A3 — prototipo e baseline duplicazioni (17/12/2026)

Ramo sperimentale chatgpt/audit-matrice-prove @ [47a63b8](https://github.com/xeenz99/MyCinema/commit/47a63b88b7aebeacd12a04a36fb666182b474a26), da 933d266. Due file nuovi: prove/selettore_sviluppo.py (funzione pura e flag del workflow) e prove/prove_selettore_sviluppo.py (13 metodi unittest con sottocasi). Non collegato al workflow, nessuna modifica al selettore reale. La matrice mantiene storico mirato, aggiunge web/giro per player, fallback completo per dati applicativi condivisi, profili/accessi, UI, lingua e ignoti anche misti; candidata/manuale/base incerta impongono full e completa. Test per diff misti, documentazione e percorsi malformati. Prossimo riesame: esplicitare invarianti della selezione, trattamento di rinomine/cancellazioni e differenza full/completa; valutare responsive 412 quando pertinente; non integrare prima di dimostrare wiring end-to-end. Nessuna rimozione delle nove riesecuzioni. [CI 50143506265](https://github.com/xeenz99/MyCinema/actions/runs/50143506265) in corso al checkpoint, bloccante per collegamento del prototipo; verifica reale Windows da acquisire.

Baseline dal log del job Windows 154563062605 (CI 50126708950, commit 4fac2ec): discovery 584 test in 33.891 s. Seconda esecuzione per file: rollback 21/0.794 s, tecnico_beta3 2/0.001 s, android 15/2.006 s, ciclo_vita 63/0.143 s, ui_profili 6/0.019 s, profili 5/0.104 s, percorsi_profili 34/1.213 s, backup 50/8.979 s, ripristino 8/0.294 s. Totale 204 esecuzioni di test, 13.553 s di tempo unittest (non include avvio/interpreti e compilazione); non è risparmio misurato dopo ottimizzazione. Prove generali delle funzioni circa 157 s dal log (18:31:55 a 18:34:32 UTC), più pesanti delle riesecuzioni; mantenerle finché non si dimostra copertura equivalente. Nessun cambiamento a gate, applicazione o workflow.

### A1/A2 — script autonomi e diagnosi CI 50143506265

Windows 154622027388 su 47a63b8: tutti i 13 test del prototipo ok; suite 597 test in 58.686 s, 1 errore, 3 skip. Errore ricorrente in prove_lingua_client_web.test_sincronizza_senza_ricaricare_o_interrompere_il_player: subprocess.run Node, timeout 10 s; stesso test dei precedenti timeout. Nessuna modifica applicativa al commit, causa non dimostrata. Run in_progress, conclusion pendente al controllo. Non richiesto: run ancora in corso. Non integrare il selettore prima di Windows e suite verdi.

Riesame del test lingua: script temporaneo .cjs, stdin DEVNULL, capture_output, Node individuato via shutil.which ma eseguito per nome. La funzione estratta e i mock non prevedono rete o timer. Il test verifica exit code, non una sentinella di completamento del percorso async: una promise pendente senza handle potrebbe consentire uscita Node 0 prima delle asserzioni finali. Possibile debolezza distinta dal timeout osservato, non causa accertata. Proposta su ramo isolato: sentinella solo dopo l'ultima asserzione, assert lato Python, percorso assoluto Node e messaggio diagnostico con fase e durata; mantenere timeout 10 s, confrontare con gli altri harness Node e verificare baseline/errore atteso. Non saltare il test, non aumentare soglie alla cieca.

| Script autonomo | Fixture / asserzioni effettive | Decisione |
|---|---|---|
| sincronia | HTTP su loopback, LOCALAPPDATA temporaneo, libreria e token sintetici; visti bidirezionali, omonimi, cache richieste, refresh e identità | Conservare, stato condiviso e mutazione ambiente richiedono processo separato; esito aggregato nonzero se caso fallisce |
| impostazioni | file temporanei, override _file/cache; JSON corrotto preservato, backup e scrittura atomica, stringhe markup | Conservare; setdefault LOCALAPPDATA non garantisce isolamento per ogni import; ripristino esplicito degli override da valutare prima di conversione |
| archivio_db | SQLite temporaneo e thread, override _file/cache; rollback, integrità, LRU, cambio DB e 400 scritture | Conservare; non importare nel discovery senza fixture ripristinate |
| raccolta | file temporanei, stesso disco simulato; arresto prima/durante copia, parziale, ripresa e sorgente intatta fino al completamento | Conservare: controllo dati reale su filesystem, non duplicato degli unitari |
| catalogo | temporanei, errore di scrittura journal; byte originali, riordino e annullamento | Conservare; presente nei workflow specialistici dati e ciclo-vita |
| analisi_spazio | file temporanei, byte, limiti, avanzamento, stop e percorsi non assoluti | Conservare; workflow ciclo-vita |
| monitor_risorse | psutil e orologio mock; CPU/RAM/disco e differenziale rete | Conservare; workflow ciclo-vita, non benchmark reale |
| diagnostica | log temporanei; rotazione, redazione sentinella e consigli errori | Conservare; eseguito in prove.yml e ciclo-vita |
| centro_controllo | mock rete/API/firewall e thread; esiti diagnostici, no comandi di modifica firewall, token non esposto | Conservare; workflow ciclo-vita |

Mappa esecuzione: quattro script autonomi (catalogo, analisi_spazio, monitor_risorse, centro_controllo) non sono invocati direttamente da prove.yml e non rientrano nel discovery unittest; risultano in workflow specialistici. Il gate pubblica-beta verifica il run prove.yml: non assumere che full di prove.yml significhi esecuzione di ogni script censito. Verificare anche i requisiti specialistici al collaudo finale; non cambiare il gate in questo audit. Gli ausiliari verifica_grafica, verifica_identificazione_grafica e verifica_riconciliazione_grafica non sono invocati direttamente dai workflow letti: verificare uso indiretto prima di decidere la loro collocazione. In prove_windows.py gli esiti SALTATA per server esterno non raggiungibile non contano come ERRORE nel riepilogo: riportare separatamente gli skip, non considerare prova superata; approfondire i casi con dipendenza esterna.

Nessun nuovo test eseguito oltre alla CI del prototipo; nessun file applicativo o workflow modificato. Audit statico indipendente completato per questi nove script; A1 ancora aperta per mappa dettagliata e durate, A2 per mutazioni ulteriori, A3 bloccata per wiring.

### A1/A2/A3 — equivalenza preliminare, isolamento e copertura browser

CI 50143506265: primo tentativo concluso failure, solo Windows fallito per timeout lingua; piano, giro, schermate, 390/412 e risultati verdi. Richiesto e accettato il retry dei soli job falliti sullo stesso 47a63b8. Al checkpoint run attempt 2, in_progress/pendente; nessuna integrazione del selettore.

Controllo incrociato del log 154563062605: estratti gli identificativi test completi della fase discovery (584 casi distinti, 58 moduli), includendo righe con output intercalato. Conteggi dei nove moduli duplicati identici a quelli delle invocazioni dirette: 21 rollback, 2 tecnico_beta3, 15 android, 63 ciclo_vita, 6 ui_profili, 5 profili, 34 percorsi_profili, 50 backup, 8 ripristino; totale 204. Non è ancora dimostrata equivalenza dei processi o identità dei singoli casi eseguiti nei runner a output non verbose. Audit fixture: android imposta LOCALAPPDATA a livello import; backup/ripristino usano setdefault; ripristino crea directory mkdtemp senza cleanup esplicito, pur ripristinando i mock. Rollback, profili e percorsi_profili usano directory per test e patch ripristinate in tearDown; tecnico_beta3/ui_profili mock locali; ciclo_vita usa thread e callback. Conservare processi separati per i test sensibili finché un esperimento di equivalenza non dimostra l'assenza di contaminazione; i 13.553 s non giustificano una perdita di affidabilità.

Tre skip reali del discovery: prove_basso_regime.ProveCopiaLenta (copia lenta, ripresa velocità, stop); fixture adb #!/bin/sh, skipIf Windows. prove.yml esegue unitari solo su Windows; Ubuntu è il job aggregatore. Non considerare i tre casi coperti da Windows. Proposta A4: mantenere la prova end-to-end POSIX, aggiungere fixture ADB portabile o controllo mirato equivalente Windows in ambiente temporaneo; nessuna soglia temporale indebolita. La prova veloce <0.4 s può essere sensibile al runner; verificare comportamento tramite orologio/fixture controllati, mantenendo separato il controllo reale.

Riesame runner grafici:
- foto_web.py: server locale e dati sintetici, controllo redazione su pagine reali (sentinelle presenti in locale, assenti in remoto, minimo 15 pagine), DOM impostazioni con CDP (visibilità, ricerca e cronologia), responsive Edge 390/412, geometria e finestra Windows reale. Non è un mero screenshot: il job web contiene controlli funzionali e sicurezza. Separare le catture solo dopo estrazione e parità dei controlli, non saltare intero job web per un cambio server condiviso.
- verifica_grafica.py: Playwright con route simulate, controlli misurabili su player, locandine, sfondo, geometria e campioni colore. verifica_identificazione_grafica.py: input ricerca, anno, conferma rinomina, percorsi del/ins, viewport; verifica_riconciliazione_grafica.py: fixture del test riconciliazione, scheda unica, contatore e ripresa episodio, attributi accessibili. Complementari ai controlli stringa e agli unitari; presenza in CI da dimostrare prima di dichiararli coperti, conservare tutti.
- prove_windows.py: 27 scenari integrati nella baseline 50126708950, tutti con esito OK nel log osservato, inclusi Jellyfin/ffmpeg reali, TVmaze/ntfy e filesystem. Non sostituibili con unitari mock per il solo fatto che toccano gli stessi moduli. Il decoratore considera anche TimeoutError/ConnectionError generici e catene causali come server esterno: possibile mascheramento di errore interno, non dimostrato in quella CI. A4: distinguere endpoint esterno atteso e fallimento interno, conteggiare OK/SALTATA/ERRORE separatamente e non cambiare gate senza autorizzazione.

Stato stimato 50%: A1 93%, A2 73%, A3 80%, A4/A5 0%. Nessuna modifica applicativa, nuova mutazione o workflow; audit statico e retry del job fallito.

### A3 — collegamento sperimentale del selettore

CI 50143506265 attempt 2 su 47a63b8 conclusa success: Windows 154625782518, 597 unitari in 41.046 s, 3 skip POSIX, prova lingua ok, 27 scenari generali OK/0 falliti, tutti i job browser verdi. Il timeout Node del primo tentativo resta un difetto intermittente da indagare (non chiuso dal retry). Nessuna nuova mutazione.

Ramo chatgpt/audit-matrice-prove @ [a0ea8e4](https://github.com/xeenz99/MyCinema/commit/a0ea8e49f0c9dfa221a053543424e4dba615c570): collegato il selettore Python al solo job piano di prove.yml. I job da installer in poi sono byte-identici alla baseline, inclusi condizioni, unitari completi, workflow richiamati, report e gate. Conservato il calcolo completa separato, con --no-renames per non perdere il percorso precedente. Aggiunto trigger lingue/**; gli altri filtri push restano invariati (ignoti fuori dai percorsi di trigger vanno considerati separatamente prima dell'integrazione). Il selettore usa git diff -z --no-renames con SHA validati e timeout, fallback full per diff non utilizzabile; il calcolo candidata originale può ancora bloccare un diff Git fallito, mai degradarlo a parziale. Nomi malformati e ignoti anche misti => full. Core/player.py passa a full per mantenere anche integrazione generale e responsive 412; test player isolati rimangono mirati. Nessuna deduplicazione.
16 metodi unittest complessivi, inclusi nuovi casi su repository Git temporaneo (singolo, misto, ignoto, candidata, manuale, rinomina e confronto fallito), non ancora eseguiti su questo commit. [CI 50145897493](https://github.com/xeenz99/MyCinema/actions/runs/50145897493) in corso, bloccante: cambio workflow deve selezionare full e passare suite. Installer/APK non attesi sul ramo sperimentale. Dopo il verde, prova end-to-end con commit innocui solo nei file test (commenti), verificando diff, output e job effettivi: storico singolo mirato, storico + raccolta misto, file ignoto misto completo; candidata dimostrata dal cambio workflow (completa true), verificare flag e job, non pubblicare. Prima di promuovere riesame differenza full/completa, trigger e sicurezza delle dipendenze; no merge finché non validate. Stima 54% (A1 93%, A2 73%, A3 90%, A4 5%, A5 0%); A4 solo predisposizione struttura del selettore, non riorganizzazione suite completa.

### A2/A3 — regressione del timeout lingua e diagnostica isolata

CI 50145897493 su a0ea8e4 conclusa failure. Piano 154630309503 verde, full True e tutti i 13 gruppi attivi (modifica workflow; installer/APK esclusi sul ramo sperimentale). Tutti i job grafici e risultati verdi. Windows 154630465035: 600 unitari in 46.574 s, 1 errore, 3 skip; tutti i 16 test del selettore superati, incluso Git reale con diff singolo/misto/ignoto/candidata/rinomina. Ricompare TimeoutExpired (10 s) in prova lingua Node, non errore del selettore. Non ripetere ciecamente il job; il blocco va diagnosticato.

Su chatgpt/audit-matrice-prove @ [35cd499](https://github.com/xeenz99/MyCinema/commit/35cd499af4ed2cd11762186c2f4e84f252729a92) modificato solo prove/prove_lingua_client_web.py: risoluzione Node via shutil.which al momento dell'esecuzione, stdout/stderr su file temporanei invece di pipe, registrazione di cinque fasi (inizio, concorrenza, player, modale, completata) e asserzione della sequenza completa oltre a exit code; su timeout/fallimento includere percorso Node, durata, output. Conservate tutte le asserzioni JS e il limite 10 s; nessun retry automatico e nessun nuovo skip. La funzione JS estratta non ha timer o I/O reale, quindi la causa del timeout non è attribuibile con certezza al codice applicativo. Diagnostica da validare; un singolo verde non dimostra l'eliminazione dell'intermittenza. [CI 50147477323](https://github.com/xeenz99/MyCinema/actions/runs/50147477323) in corso sul commit esatto, bloccante prima delle prove end-to-end successive. La precedente CI non è più da ritentare perché superata dal nuovo commit. Nessun workflow/gate/applicazione modificato in questo passo. Nessuna mutazione nuova, nessuna deduplicazione.
Stima 55% (A1 93%, A2 76%, A3 90%, A4 5%, A5 0%).

### Ripresa Codex · verifica della matrice

[50147477323](https://github.com/xeenz99/MyCinema/actions/runs/50147477323) verde su 35cd499. Avviati i confronti reali su push 732a548, 10962bb e 8a01a13, mantenendo lo stesso codice applicativo. Per A4, fb4ba90 sposta le variabili delle fixture ADB, backup e ripristino dal caricamento dei moduli al ciclo di vita unittest. I tre nuovi casi portabili Windows/POSIX della copia lenta verificano pacing, passaggio al regime normale e arresto con orologio simulato. Tre casi verdi in locale. Le prove POSIX end-to-end restano disponibili. Gate di pubblicazione identico.

### Parità dei casi e candidata di verifica integrale

| Sonda | Piano osservato | Risultato |
|---|---|---|
| [Storico singolo](https://github.com/xeenz99/MyCinema/actions/runs/50148820275) | Full falso, unitari e gruppi storico | 3 job verdi, 157 s dalla prima partenza all’ultima fine. |
| [Storico e Raccolta](https://github.com/xeenz99/MyCinema/actions/runs/50148828893) | Full falso, aggiunto arresto sicuro Raccolta | 3 job verdi, 144 s. |
| [Storico e file ignoto](https://github.com/xeenz99/MyCinema/actions/runs/50148838136) | Windows, giro e tutti i gruppi grafici avviati | Windows verde; finestra desktop fallita al primo tentativo. Ritentato solo il job fallito e il relativo aggregatore. |
| [Confronto deduplicazione](https://github.com/xeenz99/MyCinema/actions/runs/50149195987) | Full per cambio workflow | 7 job verdi, 603 unitari, compresi i tre casi portabili aggiunti; restano i tre skip del test POSIX in ambiente Windows. |

Nel confronto sullo stesso commit 3eaf90d, 204 identificativi univoci (classe e metodo) nei nove moduli del discovery coincidono esattamente con i 204 delle invocazioni dirette con -v. Verifiche entrambe verdi. Il tempo unittest delle invocazioni dirette è circa 16 s, esclusi avvio e compilazione. Le due modalità conservano contesti distinti: un processo con import condivisi e nove processi isolati. La corrispondenza dei casi non prova l'equivalenza delle fixture e degli effetti di import. Entrambe le modalità restano attive. I test grafici e funzionali conservano i propri ingressi e le proprie soglie.

La candidata di audit deriva dal ramo hardening e porta esclusivamente otto file di workflow e prove, senza commenti delle sonde, mutazioni, modifiche al prodotto o variazioni al gate di pubblicazione. Il selettore conserva full sui file ignoti inclusi in un evento tracciato e mantiene distinti full di sviluppo e completa di distribuzione. Gli ignoti fuori dai path del trigger, se isolati, non generano un push CI con questo workflow; il collaudo manuale resta completo. Lo script Node è passato sul nuovo harness, anche in Windows con tutti gli unitari. Il limite di 10 s e la verifica delle cinque fasi sono intatti; la causa storica non è confermata.

## Validazione finale · audit completato

- A1/A2: 72 moduli, nove ausiliari, otto workflow censiti e 15 mutazioni rilevate. Il nuovo harness Node è passato su più runner Windows senza riprodurre il timeout. Soglia e cinque sentinelle invariate; causa storica non dimostrata.
- A3: storico e storico/Raccolta hanno rispettato i gruppi attesi. Il piano della sonda ignota ha confermato Full True. Windows è verde, mentre la finestra WebView2 ha fallito anche al retry su quel ramo. Flake distinto, soglie e controlli grafici conservati.
- A4: fixture ADB, backup e ripristino circoscritte alla durata del modulo. Tre prove portabili aggiunte per ritmo, ritorno al regime normale e stop. Conservati i casi POSIX, gli script autonomi e i 204 casi ripetuti in processi dai contesti differenti.
- A5: [suite finale 50150753206](https://github.com/xeenz99/MyCinema/actions/runs/50150753206) su 1623f2a, 12/12 job in 407 s, 603 unitari con tre skip POSIX e zero errori. [Ciclo di vita](https://github.com/xeenz99/MyCinema/actions/runs/50150753212) e [diagnostica](https://github.com/xeenz99/MyCinema/actions/runs/50150753343) verdi. Verificati aggiornamenti da 1.7.3, 1.7.9, 1.7.14 e beta.15. Installer PE e APK ZIP verificati dopo lo scaricamento. Le sonde a 157/144 s e il full a 407 s hanno perimetri diversi. Gate di pubblicazione identico a d3a0468. Revisione indipendente da recuperare per la stabile.

SHA-256 artefatti: installer 23c6f9a8962027c687c6de29b786a3e776e58dd86542ae77606afa34439e9f28, APK 84395f3cb43455bcf106d8a07fc8182fef95f8435709b91665e07812898a5b6f.
