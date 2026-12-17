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
