# MyCinema · roadmap approvata verso la 1.8.0

**Stato: APPROVATA dall’utente il 17/12/2026, con anticipo di installazione guidata; collaudo principalmente su GitHub Actions e ottimizzazione dell'esecutore locale archiviata per decisione utente.** Basata sull’[audit della candidata beta.15](docs/AUDIT-1.8.0.md). Il traguardo A è in corso. La [roadmap precedente](docs/archivio/ROADMAP-prima-audit-1.8.0.md) resta nello storico. Per riprendere, consultare lo [stato dei lavori](docs/STATO_LAVORI.md).


## Operazione beta.20 · 34 interventi approvati (18/12/2026)

Priorità A (storico/dati), B (multiprofilo), C (sicurezza/aggiornamenti), D (player), E (UI/calendario/backup), F (validazione integrale). Sviluppo e pubblicazione beta.20 autorizzati, solo dopo tutti i gate obbligatori. Candidata non ancora preparata. Consegna al 10%: ramo separato codex/beta20-stabilizzazione. Percentuali basate solo sulle attività completate e verificate; il quadro conserva i pendenti fisici. Le altre priorità della roadmap restano pianificate.

| Intervento | Descrizione | Fase | Stato iniziale / evidenza |
|---|---|---|---|
| P1.01 | Integrità storico Jellyfin e identità | A | Parziale: 25b12b2, b73dff5, 9b50bd0; copia positiva, reset, lettura sicura e marcatura accodata. CI finale da fare. |
| P1.02 | Progressi e chiusura sessioni player | A | Integrata in precedenza, nuove regressioni player da convalidare sulla base attuale. |
| P1.03 | Registro TMDB e isolamento SQLite | A | 🟢 Completata: ripristino registro TMDB e isolamento SQLite già collaudati in 73fdcb0 e bc83a89; nessuna regressione specifica segnalata. |
| P1.04 | Profili non attivi | B | Parziale: 939c2e4, 399cd88 e 9b50bd0; storico non attivi, sottrazioni esplicite, pendenti rinomina protetti. Test locali verdi; CI finale pendente. |
| P1.05 | Account Jellyfin per dispositivo | B | Parziale: ce2ec43, db2f1f1; UserId verificato, sessioni per account, priorità a sessioni terminate. Collaudo multiprofilo pendente. |
| P1.06 | Streaming simultaneo e isolamento | B | Parziale: limite sessioni già verde beta.19; nuova protezione per profili e comandi ce2ec43/db2f1f1. Verifica fisica e CI pendenti. |
| P1.07 | Accesso remoto e sessioni web | C | Parziale: sessioni vincolate al profilo, legacy limitato al principale; prove sicurezza locali verdi. Riesame e CI pendenti. |
| P1.08 | WebView Android | C | Integrato AndroidX già compilato; verifica APK candidata/emulatore e dispositivo pendente. |
| P1.09 | Integrità aggiornamenti/pacchetti | C | Parziale: 3792c12; URL vincolato a repository/tag, hash EXE; test locali verdi. Firma APK della candidata da verificare. |
| P1.10 | Recupero aggiornamento dopo arresto | C | Parziale: d317f52; recupero idempotente dopo arresto simulato, test locale verde. CI da acquisire. |
| P1.11 | Junior High non distruttivo | A | 🟢 Completata diagnosi GET 18/12: originale TMDB 1429 con 47 episodi, Junior High 63510 con zero episodi e visto. Entità distinte; nessuna modifica. |
| P1.12 | Episodi indisponibili fino al riavvio | A | Parziale: 7fe7d18; ricerca esatta fallback e nuova lettura libreria su tentativo noto. 67 prove player locali verdi; causa domestica da confermare. |
| P1.13 | Seek e Riprova | A/D | Parziale: d141e1b; generazione flusso e annullamento listener obsoleti; test Node verdi. Riproduzione e seek reali pendenti. |
| P1.14 | Ripresa errata e reset | A | Parziale: precedenti correzioni reset + b73dff5; conferme esplicite e alias, test locali verdi. CI pendente. |
| P1.15 | Progresso Jellyfin → MyCinema | A | Parziale: 25b12b2, 61e279e, 9b50bd0; /api/visione con revisione, lettura ogni 10 s e client 5 s; conflitto del clock sul runner corretto. Riscontro Mr. Robot e CI pendenti. |
| P1.16 | Rimozione dei visti Jellyfin → MyCinema | A | Parziale: 25b12b2, b73dff5; invalidazione dopo perdita ID positivo, sottrazioni provate e marcatura manuale protetta prima della conferma. CI e prova reale pendenti. |
| P2.01 | Diagnostica player e TV | D | Parziale: diagnostica e protezioni esistenti, nuova verifica TV fisica mancante. |
| P2.02 | Fullscreen Safari iPhone | D | Parziale: fallback webkitEnterFullscreen, prova fisica iPhone pendente. |
| P2.03 | Sincronizzazione lingua | E | Integrata sincronizzazione tramite stato e rispetto della riproduzione, test esistenti verdi; verifica interdispositivo pendente. |
| P2.04 | Overlay caricamento/Riprova/player | D | Parziale: esclusione comandi in errore e callback vecchi; fixture corretta db2f1f1, ripetere CI. |
| P2.05 | Flash Home e scheda serie | D | Parziale: nuove revisioni silenziose; controllare flash e scroll in CI e su dispositivi. |
| P2.06 | Intermittenza UI 390 px | E | CI beta.19 390 verde; monitorare nuova suite senza ridurre copertura. |
| P2.07 | Conteggio episodi futuri | E | Parziale: 61e279e; ultimo episodio trasmesso, conteggi e archivio TMDB, test 22/23 verdi localmente. Riesame concorrenza archivio e CI pendenti. |
| P2.08 | Selezione blu e drag PC | D | Parziale: d141e1b; user-select e dragstart bloccati, verifica grafica/PC pendente. |
| P2.09 | PiP Windows indipendente | D | Parziale: 61e279e; PiP video standard e fallback Document PiP senza nuova sessione. WebView2 locale non disponibile (modulo webview assente), verificare supporto reale e implementare fallback host se necessario. |
| P2.10 | Latenza calendario | E | Parziale: 61e279e; dati locali preinseriti, polling 1 s e firma anti-ridisegno, test Node entro 1 s. Misura reale Android pendente. |
| P2.11 | Calendario Android/iPhone | E | Parziale: 61e279e; griglia modale, locandine e badge, controlli per giorno. Grafica reale e CI pendenti. |
| P2.12 | Spazio nero Safari | E | Parziale: db2f1f1; visualViewport Safari standalone. iPhone fisico pendente. |
| P2.13 | Flash fine backup | E | Parziale: 61e279e; aggiornamento del solo esito backup; test Node locale verde. |
| P2.14 | Menu Altro Android tagliato | E | Parziale: 61e279e; foglio Altro con viewport dinamica e offset barra. Android fisico pendente. |
| P2.15 | Filtri e pulsanti mobile | E | Parziale: 61e279e; dimensioni e wrapping filtri/pulsanti. Verifica 390/412 e reale pendente. |
| P4.04 | Stato delle tue serie | E | Parziale: 61e279e; stato produttivo distinto dalla visione, griglia e progresso; test locali verdi. |
| P4.05 | Player PC uniforme | D | Parziale: d141e1b; layout sovrapposto uniforme e auto-hide; prova PC fisica/CI pendente. |
| P5.05 | Riavvia MyCinema | E | Parziale: 61e279e; riavvio PC protetto, duplicati e verifica al momento dell'arresto; test locali verdi. |

Avanzamento conservativo: 2/34 (5,9%) conclusi e verificati (P1.03, P1.11); 14/16 P1, 15/15 P2 e 3/3 miglioramenti restano da completare o convalidare. Numerose modifiche già implementate e passate localmente. Ultimo codice db2f1f1; collaudo del ramo separato da acquisire.

### P2.16 — Descrizioni episodi Jellyfin leggibili su TV (intervento aggiuntivo)

⚪ Da iniziare. Segnalazione utente: descrizioni lunghe nel client nativo Jellyfin Samsung nascondono titolo, numero episodio e altri elementi. Workaround MyCinema tramite aggiornamento dei metadati Jellyfin, non correzione del layout del client. Verificare prima API autorizzata e comportamento del refresh.

- Impostazione facoltativa attivabile/disattivabile, limite 200/300/400 caratteri (predefinito 300); elaborazione deterministica senza AI, Ollama o nuove dipendenze. Preferire frasi iniziali complete, fallback su confine di parola se la prima frase supera il limite; lasciare inalterate le descrizioni brevi.
- Aggiornare automaticamente soltanto descrizioni lunghe nuove o modificate; niente anteprima, conferma per episodio o interfaccia di ripristino. Conservare copia tecnica degli originali per sicurezza; proteggere modifiche concorrenti e non sovrascrivere modifiche più recenti. Usare credenziali autorizzate, preservare altri metadati, storico e file multimediali. Informare che la modifica riguarda tutti i client Jellyfin e che un refresh dei metadati può sovrascriverla.
- Prove isolate di limiti, idempotenza, errori, concorrenza e conservazione dati; collaudo TV reale di titolo, stagione/episodio, pulsanti e descrizione senza clipping, storico invariato. Nessuna modifica invasiva durante la visione domestica.
- Autorizzato soltanto dopo i 34 interventi originali, prima del gate beta.20 se rimangono tempo e quota sufficienti per implementazione, prove e rilascio; altrimenti rinviare alla beta.21. Non alterare il denominatore dei 34 interventi né ritardare il rilascio per questo extra. Gate invariato.

## Beta.19 · stabilizzazione pubblicata (18/12/2026)

[Release beta.19](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.19), tag su 1fd8ce8. [CI integrale](https://github.com/xeenz99/MyCinema/actions/runs/50311023617) 12/12 e [gate](https://github.com/xeenz99/MyCinema/actions/runs/50312368275) verdi. Backup su disco F:, firma APK e hash pubblici verificati.

| Priorità | Segnalazione | Stato |
|---|---|---|
| P1 | Jellyfin: Continua a guardare, titoli fantasma, scheda, prossimo episodio | Correzioni 5d6ded0, f850564, cd61283, a313d95; aggiornamento parziale e rilettura dopo conferma, prove automatiche verdi. Collaudo reale pendente. |
| P1 | Backup manuale invisibile e finestra di ripristino | 86ebcab, 25c5d39. Elenco cronologico e aggiornato, modale scorrevole, sezione preservata. 51 prove locali e CI verdi; backup reale delle 14:34:49 presente e riconosciuto in sola lettura (28 file MyCinema, 18 Jellyfin). Collaudo UI reale pendente. |
| P2 | Ricerca iniziale, flash, ritorno, titoli archiviati | 43e53cb, 1fd8ce8. Regressioni su Sakamoto Days e risposte obsolete verdi; riscontro utente pendente. |
| P2 | Da recuperare: aggiunta/rimozione e layout | 651e7f4, da41500 e 7ba6556. Pulsanti sincronizzati, operazioni serializzate, misura 390/412 px verde; collaudo su dispositivi pendente. |
| P4 | Calendario e barra Safari installata | 651e7f4, 8ec33ad, 7ba6556. Misure delle locandine verdi; comportamento WebKit su iPhone fisico da confermare. |
| P2 | Player PC comandi/cursore, volume, sigla e velocità | 5d6ded0, 25c5d39: volume e chiusura confermata verificati in Node/CI; preferenze e controlli da confermare in riproduzione fisica. |

Cinque mutazioni locali rilevate (ordinamento backup, ricerca titoli archiviati, rimozione lista, titoli fantasma e volume). Node.js 24 integrato e collaudato. Il sincronizzatore dei profili non attivi (7bc76d7) è stato rimandato con 4ea1e66: lavoro conservato nella cronologia, da riprendere dopo stabilizzazione. Nessuno storico reale modificato durante le prove.

## Beta.18 · pubblicata, collaudo reale pendente

[Beta.18](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.18) pubblicata il 18/12/2026 su `034fb85`. [CI 12/12](https://github.com/xeenz99/MyCinema/actions/runs/50267194837), [gate verde](https://github.com/xeenz99/MyCinema/actions/runs/50268345282), backup su volume distinto, firma APK e hash pubblici verificati. Collaudo reale secondo NOVITA.md. Successivo intervento: manutenzione Actions Node.js 24 su ramo isolato.

## Correzioni temporanee attive — collaudo beta.17

| Priorità | Correzione | Stato e prossimo passo |
|---|---|---|
| P1 | Attack on Titan: ripresa episodio errato | Collaudo 01:50: Jellyfin TV mostra E05 prima di E01 (quest'ultimo con spunta visto); scheda MyCinema propone E01, 4 min residui. GET conferma E01 visto residuo e NextUp E07; scelta condivisa privilegia ripresa non conclusa o NextUp, conserva riprese residue. 7 regressioni locali e CI verdi; riscontro interfaccia aggiornata pendente. |
| P1 | Dexter in Continua a guardare | CI verde, filtro confermato con dati GET reali; verifica UI della prossima beta pendente. |
| P2 | Ritardo Home e flash grafico | Aggiornamento parziale della sola fila Continua; preservati carosello, scroll e focus. Regressione DOM Edge locale e CI verdi; riscontro sul dispositivo pendente. |
| P2 | Intermittenza grafica 390 px | Retry CI verde. Attesa stile/font e stabilità del nodo, diagnostica stile calcolato. 29 pagine, player e mutazione a 390 px verdi in Edge locale; CI verde; causa intermittente non riprodotta, da monitorare. |
| P3 | Manutenzione CI: Actions con runtime Node.js 20 deprecato | Warning segnalato dall’utente il 18/12/2026 per `actions/checkout@v4`, `actions/download-artifact@v4` e `actions/upload-artifact@v4`. Beta.18 pubblicata. Ramo isolato `chatgpt/ci-node24` @ `f169798`: 7+4+1 job verdi, nessun warning runtime Node 20 nei log, APK firmato e installer scaricato. Integrato in `f1b1cda`; CI integrale su hardening in corso. Verificare versioni ufficiali compatibili con Node.js 24 e runner, aggiornare i soli riferimenti necessari su ramo isolato, verificare suite integrale (inclusi installer/APK, trasferimento artefatti e assenza del warning) prima di integrare. Non modificare ora i workflow né ridurre gate, soglie o copertura. |

Rimuovere le voci dopo risoluzione e collaudo, mantenendo lo storico sottostante. Durante la visione Jellyfin eseguire solo verifiche non invasive; recuperare i collaudi fisici al prossimo avvio di Codex compatibile.

## Candidata beta.15 · decisione separata

La [beta.15](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.15) è stata pubblicata il 17/12 sul commit `bee09f4` con anticipo autorizzato. Comprende la riconciliazione dei duplicati TMDB e tre correzioni del traguardo A. [#1096](https://github.com/xeenz99/MyCinema/actions/runs/50043565802) ha 12/12 job verdi e i download pubblici coincidono con i pacchetti collaudati. La precedente candidata `144dc8b` resta su [archivio/beta.15-pre-traguardo-a](https://github.com/xeenz99/MyCinema/tree/archivio/beta.15-pre-traguardo-a).

- **Storico Jellyfin, player e cache SQLite:** correzioni integrate nella candidata e suite superata. Le prove PC, telefono e TV sui dispositivi domestici restano da svolgere.
- **Backup del registro TMDB:** prova di ripristino isolata passata, salvata sul [ramo dedicato](https://github.com/xeenz99/MyCinema/tree/codex/traguardo-a-backup-tmdb) e già integrata in `73fdcb0`. La prova SQLite con riferimento conservato è integrata in `bc83a89`.
- **Prove locali (archiviate):** [esecutore isolato e prima misura](https://github.com/xeenz99/MyCinema/blob/codex/esecutore-prove-p3/docs/BASELINE-PROVE-LOCALI.md) salvati su ramo separato. 65 casi coincidenti con uno e due esecutori. Il confronto ripetuto in VM e la qualificazione dei gruppi browser e di sistema non sono più attività richieste; conservare i risultati senza proseguire questo progetto.

## Beta.16 · collaudo di sincronizzazione

[Beta.16 pubblicata](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.16) su e0bee6c dopo [12 job verdi](https://github.com/xeenz99/MyCinema/actions/runs/50097682762), backup su volume distinto e verifica degli hash pubblici. Su Edge installato, con video sintetico e server simulato, sono passate chiusura, ripresa, conservazione della stagione e scorrimento. Il menu Altro è passato in emulazione Edge a 390 e 412 px, in italiano e inglese.

Jellyfin domestico in sola lettura ha restituito S01E01 a 304 s in Resume e S01E03 in NextUp. Il primo episodio espone i segmenti Intro e Outro. Restano aperti la verifica del comportamento sul client TV, il passaggio effettivo della ripresa tra dispositivi, Safari iPhone e il menu Altro nell’app Android nativa.

## Beta.17 · pubblicata, collaudo reale pendente

[Beta.17](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.17) pubblicata il 17/12/2026 sul commit `dc2739c`. [CI 12/12](https://github.com/xeenz99/MyCinema/actions/runs/50176471739), [gate verde](https://github.com/xeenz99/MyCinema/actions/runs/50177860372), backup su volume distinto e hash dei download verificati. Priorità al collaudo reale di storico Jellyfin, reset, ripresa, seek/retry e sincronizzazione. Nuovi blocchi sospesi.

### Collaudo reale beta.17 — 18/12/2026

🟢 Superati: ripresa TV ↔ Android S24, avvio circa 2 s, sospensione countdown durante trascinamento, stagione/scroll/ripresa, volume/luminosità/PiP Android, Salta intro e prossimo episodio TV.

| Priorità | Riscontro | Stato/prossimo passo |
|---|---|---|
| P1 | L’attacco dei giganti: 2/25 vs 1/25; ripresa E03 corretta | GET Jellyfin e registro locale in sola lettura: E02 risulta visto su Jellyfin ma ha reset locale datato successivo all’ultima visione. Al nuovo riscontro E01/E03 visti localmente. Conservare il reset; nessun recupero forzato. Eventuale modifica del reset soltanto con scelta esplicita dell’utente. |
| P1 | Dexter S01E01 compare in Continua a guardare senza ripresa Jellyfin | Confermato NextUp con posizione 0 e Played=false, assente da Resume. Filtro condiviso web/desktop: NextUp richiede un episodio precedente visto e non resettato. Riprese reali conservate. 12 prove mirate locali e [CI](https://github.com/xeenz99/MyCinema/actions/runs/50185903842) verdi. |
| P2 | Death Note appare in Continua a guardare con ritardo | Corretto il timer Home che aggiornava solo la cache. Refresh non concorrente e silenzioso. Prove Node e [CI](https://github.com/xeenz99/MyCinema/actions/runs/50186129727) verdi; ritardo effettivo ancora da misurare. |
| P2 | Flash grafico ancora presente dopo chiusura e ritorno in primo piano | Home aggiornata senza azzerare lo scroll, con risposte obsolete scartate. Verifica grafica pendente. Correzione del salto scroll già confermata. |
| P4 | Mettere in pausa temporaneamente il video durante il trascinamento della barra | Implementata pausa con ripresa soltanto se era attiva e stessa sessione. Prove pointercancel e autoplay verdi in locale. [CI cumulativa](https://github.com/xeenz99/MyCinema/actions/runs/50186238952) fallita solo a 390 px per Correggi identificazione alto 21 px. Ripetere solo il job fallito; nessun controllo indebolito. |

**Esito collaudo isolato 18/12:** pausa seek verificata con video WebM sintetico reale in Edge (pausa durante pressione, ripresa al rilascio, nessuna ripresa se già in pausa); CI precedente verde al retry. Voce rimossa dal quadro temporaneo. Colloquio con Jellyfin esclusivamente GET: la scelta aggiornata propone S01E07 con i file disponibili, preservando E01.

## Necessario per la 1.8.0 stabile

P0 è riservata ai problemi critici. L’audit non ne ha confermati. I rischi P1 sotto devono essere riprodotti in sicurezza o esclusi con evidenza documentata. I riferimenti A e B indicano due traguardi di collaudo dopo beta.15, nell’ordine dei blocchi. Tag e numeri verranno scelti in base al gate autorizzato. Ogni traguardo richiede collaudo del commit, backup, verifica di installer/APK, aggiornamento e ritorno alla versione precedente. Per la stabile restano revisione indipendente, periodo di prova e autorizzazione esplicita previsti da AGENTS.md.

| Priorità e intervento | Problema ed evidenza | Soluzione e beneficio | Complessità, rischio e dipendenze | Prove obbligatorie, modello e versione |
|---|---|---|---|---|
| P1 · Storico Jellyfin e identità | Risposte incomplete e cache non visti condivisa. La voce Junior High è un riscontro distinto, senza diagnosi sul server. [Audit](docs/AUDIT-1.8.0.md#rilievi). | Convalida prima della riconciliazione in sottrazione e cache separata per server e profilo. Preserva i visti e isola eventuali orfani con riscontro in sola lettura. | Media. Rischio alto per cronologia e copie. Dipende da fixture Jellyfin e riscontro fisico dopo la visione. | Risposte vuote valide e incomplete, copie con stati diversi, due profili e server, alias, orfano vuoto e spin-off reale. Sol High. Traguardo A. |
| P1 · Progressi e chiusura del player | Notifiche di avanzamento e fine su thread separati. Test attuale non verifica l’ordine con latenza. [Audit](docs/AUDIT-1.8.0.md#rilievi). | Ordinare gli eventi per sessione e gestire fine, seek e retry con limiti. Riduce interruzioni e perdita della posizione. | Alta. Rischio alto per PiP, seek e transcodifica. Dipende dal server finto e dalla misura baseline. | Rete lenta, seek indietro, retry, arresto, episodio successivo e ripresa PC, telefono e TV. Sol High. Traguardo A. |
| P1 · Ripristino del registro TMDB e isolamento SQLite | Verifica hash già presente. Mancano copertura end-to-end degli alias dopo ripristino e verifica di un riferimento SQLite conservato. [Audit](docs/AUDIT-1.8.0.md#rilievi). | Convalidare registro e cache prima di operazioni automatiche. Conservare associazioni e lavoro pendente attraverso ripristini e cambio directory. | Media. Rischio alto sui dati. Dipende da copie isolate, journal esistente e test su profili. | Registro assente e danneggiato, restore stesso percorso, cambio profilo e directory, rollback, attivazione della pulizia soltanto a identità verificata. Astra High. Traguardo A. |
| P1 · Integrità multiprofilo e sincronizzazione Jellyfin | Attualmente la lettura usa il token del profilo MyCinema attivo; cambiare utente sul client TV non cambia il profilo PC. | Associare ogni sessione al suo ID utente Jellyfin verificato e profilo locale, mantenere indipendente la selezione per dispositivo. Sincronizzare anche i profili configurati non attivi con credenziali autorizzate, risorse limitate e senza mescolare dati o cambiare il profilo globale. Riconoscere il cambio account sui client compatibili quando osservabile; nessun accesso implicito a profili sconosciuti. | Alta. Rischio alto per privacy, storico e concorrenza. Prima correzione in corso: revisione del profilo attivo e scarto attività obsoleta dopo A→B→A. Aggiunto binding server/account per attività, ripristino progressi e titoli di coda. Verificata ulteriore lacuna: Playback Reporting senza filtro account (ReplaceUserId sostituisce solo il nome). Query filtrate per GUID autenticato, cache UI con contesto e letture obsolete scartate, prove isolate verdi. Prima sincronizzazione dei profili non attivi in corso: un account verificato ogni 5 minuti, solo conferme positive nel registro personale senza cambio globale. 121 test isolati verdi, CI pendente. Restano sottrazioni confermate per non attivi, contesto per dispositivo e sessioni simultanee. | Due utenti simultanei PC/TV/telefono, cambio durante richieste e riproduzione, chiusura e reset visti, account revocato o sconosciuto, backup/restore e upgrade/rollback con dati e credenziali separati, errori rete, sessioni e cache isolate. Astra High. Obbligatorio prima della RC/stabile. |
| P1 · Accesso remoto e WebView Android | Login e revoche ora aggiornano il registro sotto lo stesso lock; regressione concorrente passata in locale. I salvataggi da snapshot preservano il registro corrente; prove locali di regressione e autenticazione superate. Navigazione della WebView ora confronta l’origine esatta; regressione Java, APK e installer superati nella [CI 12/12 su a08c715](https://github.com/xeenz99/MyCinema/actions/runs/50157096070). Il ponte AndroidX controlla origine e frame; facciata JS verificata localmente. APK compilato, certificato estratto uguale a beta.16 e pagina offline verificata in Node con ponte vecchio e AndroidX. Restano apksigner e collaudo funzionale in emulatore. [Audit](docs/AUDIT-1.8.0.md#rilievi). | Dare una sola transazione al registro delle sessioni e definire per il ponte origini, frame e navigazioni consentite. Usare limiti che preservino HLS. | Alta. Rischio alto per autenticazione, pairing LAN/HTTPS e PiP. Dipende da harness HTTP e da emulatore WebView. | Concorrenza tra creazione e revoca, origini ammesse e rifiutate, scadenze, richieste troppo grandi, LAN/HTTPS, ripristino, PiP e revoca. Astra High. Traguardo B. |
| P1 · Integrità di aggiornamenti e pacchetti | L’EXE viene verificato con SHA-256 prima della scrittura; l’aggiornamento da sorgente prepara i file e ripristina le sostituzioni dopo errori di scrittura. Resta il recupero automatico dopo arresto improvviso. Il workflow Android prevede una chiave temporanea. [Audit](docs/AUDIT-1.8.0.md#rilievi). | Verifica di provenienza e contenuto prima dell’avvio o sostituzione, staging per l’aggiornamento da sorgente, controllo di continuità del certificato APK. Evita installazioni incerte e preserva l’aggiornamento in-place. | Alta. Rischio alto per bootstrap, APK e rollback. Dipende dalla strategia di firma e da autorizzazioni specifiche ai workflow, se occorrono. | EXE e archivio alterati, aggiornamento interrotto, APK firmato con certificato atteso, aggiornamento con dati conservati e migrazioni da 1.7.3, 1.7.9, ultima stabile e ultima pre-release. Astra High. Traguardo B. |
| P2 · Diagnostica player e TV | Segnalati overlay Android durante errori e comandi di sigla/prossimo assenti sul client TV. Nessuna causa comune stabilita. [Audit](docs/AUDIT-1.8.0.md#rilievi). | Distinguere stato del player MyCinema, disponibilità dei segmenti e capacità del client Jellyfin. Correggere le regressioni riprodotte e rendere comprensibili gli errori. | Media. Rischio medio per layout e continuità. Dipende dal blocco player e da prove TV dopo la visione. | Stati errore/caricamento esclusivi in orizzontale, PiP e desktop. Verifica sui segmenti con prova comparativa sul client Jellyfin nativo. Sol High. Traguardo A o B secondo la causa. |
| P4 · Percorsi essenziali accessibili | Zoom limitato su PC/web/Android e gestione del focus non uniforme nei dialoghi. [Audit](docs/AUDIT-1.8.0.md#rilievi). | Rendere installazione, accesso, ricerca, ripresa, backup e dialoghi essenziali leggibili e navigabili. Il restyling generale resta separato. | Media. Rischio medio per player e layout. Dipende da fixture bilingui e test con lettori di schermo. | 320, 390, 412 px e desktop, zoom, contrasto, tastiera, ritorno focus, Narratore/TalkBack e IT/EN. Sol Medium. Traguardo B. |
| P4 · Configurazione guidata e abbinamento | Avvio PC ed Android richiedono passaggi e indirizzo/PIN manuali. [Audit](docs/AUDIT-1.8.0.md#rilievi). | Guida con percorso manuale sempre disponibile e pairing con PIN temporaneo e QR. Controlli di accesso e consenso per passi elevati. | Alta. Rischio medio/alto per sicurezza e configurazioni esistenti. Dipende dal blocco P1 accesso remoto. | Installazione pulita, upgrade, annullamento, scadenza, ripetizione, due dispositivi, LAN e remoto IT/EN. Sol High. Traguardo B, dopo P1 accesso remoto; obbligatorio prima della RC/stabile. |

## Attività archiviata per decisione utente

L'ottimizzazione dell'esecutore di prove locali non fa più parte della roadmap attiva né dei requisiti della 1.8.0 stabile. Il ramo `codex/esecutore-prove-p3` e le prove già prodotte restano conservati, senza ulteriori attività assegnate. Riattivazione solo su nuova richiesta. Le prove funzionali e di rilascio, l'isolamento dei dati e la copertura GitHub non cambiano.

## Misure da avviare presto, interventi successivi

Gli interventi prestazionali applicativi e le altre nuove funzionalità seguono la stabile salvo una regressione misurata che la blocchi. La configurazione guidata con abbinamento resta anticipata. L'esecutore locale non è più un requisito: privilegiare GitHub Actions secondo AGENTS.md.

| Priorità e intervento | Problema ed evidenza | Soluzione e beneficio | Complessità, rischio e dipendenze | Prove obbligatorie, modello e versione |
|---|---|---|---|---|
| P3 · Prestazioni applicative | Limiti cache per voci e coordinamento basato anche sul tempo; baseline CPU/GPU/RAM/disco assente. [Piano benchmark](docs/AUDIT-1.8.0.md#piano-benchmark-e-prove-isolate). | Misurare libreria e riproduzione, poi ottimizzare i percorsi lenti. | Media/alta. Rischio medio di contesa. Dipende dalla baseline. | 1k/10k/50k file, freddo/caldo, reattività durante streaming simulato. Sol High. Baseline in 1.8.0, modifiche da 1.8.1 salvo regressioni bloccanti. |
| P3 · Ripetibilità e inventario della build | Minimi Python aperti, componenti inclusi con procedure diverse. [Audit](docs/AUDIT-1.8.0.md#rilievi). | Risoluzione ripetibile, inventario SBOM e manutenzione controllata delle dipendenze. Aiuta a confrontare pacchetti e regressioni. | Media. Rischio medio di incompatibilità. Dipende dalle verifiche firma e dalla matrice Windows/Android. | Due build pulite, inventario completo, hash delle dipendenze e verifica degli aggiornamenti. Sol Medium. Da 1.8.1, salvo dipendenze necessarie al traguardo B. |
| P5 · Regione in Calendario/Uscite | TMDB supporta disponibilità per paese. Differenza tra disponibilità regionale e popolarità da provare. [Audit](docs/AUDIT-1.8.0.md#rilievi). | Filtro e persistenza distinti dalla lingua, con copertura dati dichiarata. | Media. Rischio medio per calendario e raccomandazioni. Dipende dalla verifica delle API e dai fixture TMDB. | Global/IT/EN con date e risultati distinti, riavvio, fallback dichiarato, PC e telefono. Sol Medium. Da 1.8.1. |
| P5 · Automazioni, notifiche e traduzioni residue | La suite verifica parti di lingua e UI, con flussi di notifica e lifecycle fisico ancora da convalidare. [Audit](docs/AUDIT-1.8.0.md#rilievi). | Mappare eventi e testi dinamici, uniformare esiti e recupero dopo errori senza doppi avvisi. | Media. Rischio medio. Dipende da fixture rete e profili, dopo i P1 di sessione. | Preferenze, assenza di rete, retry, cambio lingua e riavvio del service worker, PC e Android. Sol Medium. Da 1.8.1. |
| P6 · AI Doctor Developer Edition | I registri sono disponibili, la fattibilità della diagnostica deterministica è documentata. Le prestazioni Ollama non sono misurate. [Audit](docs/AUDIT-1.8.0.md#ai-doctor--fattibilità). | Prima versione interna in sola lettura e con rapporti anonimizzati. Ollama 4B/8B opzionale dopo benchmark, con sospensione, limiti e rilascio VRAM. Nessun invio o correzione automatica. | Alta. Rischio medio per risorse e privacy. Dipende da baseline e separazione della Developer Edition. | Redazione, deduplicazione, carico, sospensione e memoria rilasciata, esclusione dei componenti sperimentali da installer e APK pubblici. Sol High, Astra High per la verifica dati. Interna avviabile nel percorso 1.8.0 dopo approvazione, senza bloccare la stabile. |
| P6 · MyCinema-Downloader | Richiesta di coda, progressi, ripresa e integrazione dopo completamento. [Requisiti storici](docs/archivio/ROADMAP-prima-audit-1.8.0.md). | Progetto separato, con sorgenti autorizzate, limiti di banda e integrazione su file completo. | Alta. Rischio medio/alto per I/O, file incompleti e catalogo. Dipende dal coordinamento risorse e dal contratto d’importazione. | Sorgenti simulate o autorizzate, interruzione, ripresa, timeout, collisioni, assenza di scan prematuro e continuità streaming. Sol High. Versione da definire dopo 1.8.0. |

## Decisione utente — 17/12/2026

Approvata la sequenza A → B e confermati tutti i requisiti della 1.8.0 stabile, con l'anticipo della configurazione guidata:
- Ottimizzazione dell'esecutore locale: requisito revocato dall'utente il 17/12/2026. Archiviare il lavoro già svolto, nessuna ulteriore misura VM o implementazione richiesta. Restano obbligatorie le prove e i gate GitHub; nessuna modifica dei workflow o riduzione della copertura.
- Installazione/configurazione guidata per utenti inesperti, comprensiva di abbinamento QR/PIN ove compatibile: traguardo B dopo le protezioni di accesso remoto e WebView; requisito prima della RC. Conservare integralmente i requisiti del wizard e pairing nella [roadmap archiviata](docs/archivio/ROADMAP-prima-audit-1.8.0.md), in particolare configurazione esistente preservata, consenso, percorso manuale, distinzione tra Quick Connect Jellyfin e PIN MyCinema, nessuna esposizione automatica a Internet.

Codex può riprendere i blocchi approvati senza chiedere nuova conferma. Ordine operativo: A — storico Jellyfin/identità, progressi/chiusura player, registro/SQLite, audit multiprofilo e streaming simultaneo; B — accessi/WebView, integrità aggiornamenti/pacchetti, accessibilità e wizard/pairing. Diagnostica player/TV secondo causa; AI Doctor interno facoltativo e non bloccante. Le voci successive alla stabile mantengono le dipendenze e non anticipano automaticamente i rilasci.

Il 17/12 l’utente ha autorizzato la pubblicazione anticipata della beta.15 con backup verificato, gate invariato rispetto alla candidata e collaudo funzionale sui dispositivi a cura dell’utente dopo l’installazione. Revisione indipendente rinviata al 21/12.

### Integrazione approvata dall’utente — 17/12/2026

Controllo multiprofilo obbligatorio prima della stabile: riconoscere l’account Jellyfin per dispositivo, sincronizzare i profili autorizzati anche se non attivi sul PC e consentire utilizzo contemporaneo con profili distinti. Nessun cambio globale automatico causato da altri utenti. Conservare cronologia, reset, progressi, preferenze e credenziali durante aggiornamenti e rollback. Prima audit dei confini delle operazioni asincrone e dei resolver dei file personali, poi implementazione coordinata con P1 accesso remoto; nessun ampliamento dei permessi Jellyfin senza consenso. Non promettere il rilevamento su client non osservabili.

### Riproduzioni domestiche simultanee — requisito utente 17/12/2026

Estensione obbligatoria del P1 multiprofilo prima della RC/stabile: più membri della stessa famiglia devono poter riprodurre contenuti diversi o lo stesso contenuto su TV, smartphone e PC contemporaneamente, con identità, token, sessioni, posizioni, sottotitoli, tracce, risorse HLS, errori, chiusura e revoca indipendenti. Nessuna chiusura di una sessione deve interrompere un'altra. Verificare anche più dispositivi dello stesso account, preservando la semantica Jellyfin dei progressi condivisi per account. Audit dei limiti del player (incluso limite sessioni), code, timeout, cache e risorse Jellyfin; non aumentare indiscriminatamente i limiti e non modificare configurazioni Jellyfin senza consenso. Preferire direct play quando compatibile, limitare e coordinare transcodifiche e lavori pesanti, proteggere streaming e reattività, Gestione saturazione: mantenuto limite di tre, la quarta richiesta viene rifiutata con messaggio IT/EN e arresto esclusivo del proprio encoding; possono essere recuperate le sessioni scadute. Prove locali 75 verdi. Restano test di carico e contesto per dispositivo. Distinguere sessioni MyCinema da client Jellyfin nativi e capacità effettiva del server. Prove isolate con 2–3 utenti simultanei, poi 4 o più sessioni se l'hardware lo consente; mix direct play/transcodifica, rete lenta, seek, cambio episodio, interruzione, cambio profilo, riavvio e upgrade/rollback. Misurare avvio, buffering, latenza, CPU/GPU/VRAM/RAM/I/O/rete, senza soglie promesse prima della baseline. Prove di carico esclusivamente in ambiente isolato, nessuna interferenza con la visione domestica. Baseline e audit in A, correzioni in B con P1 multiprofilo/accesso remoto; eventuali regressioni bloccanti prima della stabile, ottimizzazioni non necessarie rinviabili. Nessuna modifica al gate o pubblicazione anticipata autorizzata da questo requisito.


## Blocco trasversale — audit e riorganizzazione delle prove (approvato 17/12/2026)

Aggiornamento audit: confermati i piani mirati su storico singolo e storico/Raccolta e l’avvio della suite di sviluppo completa per il caso ignoto misto. I 204 casi ripetuti restano in entrambi i contesti di esecuzione. Riorganizzate le fixture ADB, backup e ripristino e aggiunta copertura portabile per la copia lenta. Audit A1–A5 completato al 100% dopo [12 job verdi su 1623f2a](https://github.com/xeenz99/MyCinema/actions/runs/50150753206). La diagnosi storica Node e il flake WebView2 restano tracciati. Prossimo blocco: P1 seek/retry. [Rapporto](docs/AUDIT_PROVE.md#validazione-finale--audit-completato).


Obiettivo: ridurre attese di sviluppo e aumentare capacità di rilevare regressioni, mantenendo integralmente il gate pre-rilascio. Non riattivare l'esecutore locale archiviato. Non riscrivere tutto da zero.

| Fase | Attività | Criterio di completamento |
|---|---|---|
| A1 | Inventario completo di prove e workflow, baseline tempi e mappa requisito/prova/dipendenze | Tutte le prove censite; lacune, duplicati e prove fragili identificati con evidenze |
| A2 | Audit prioritario dati, storico, sicurezza, profili e player; regressioni beta.16 | Asserzioni su risultati reali, fixture isolate, casi errore/concorrenza; mutazioni mirate rilevate oppure motivate |
| A3 | Matrice per componenti e quattro livelli di collaudo; separare funzioni UI da cattura grafica quando possibile | Verifiche singole, miste, ignote e candidate complete; nessun controllo obbligatorio perso |
| A4 | Audit delle altre aree e riorganizzazione progressiva: database, backup, lingua, Android, installer, accessibilità, integrazione | Conservazione o sostituzione con copertura dimostrata; niente eliminazioni basate solo sul tempo |
| A5 | Confronto tempi/efficacia e verifica finale | Baseline e misure comparabili, gate integrale verde sul commit candidato, revisione indipendente registrata per stabile |

Ordine operativo: completare verifica selettore già in corso, provare selezione storico mirata, avviare inventario e audit P1 in parallelo alle correzioni reali solo se indipendenti. Non ritardare inutilmente le correzioni urgenti; nessuna pubblicazione anticipata. Mutazioni solo su copie isolate, mai su codice di rilascio o dati domestici. Rapporti distinguono verde reale, fallimento atteso, non eseguito e sopravvissuto. Modifiche al gate/tag non autorizzate.

## Collaudo reale beta.16 — 17/12/2026

Esito misto, su PC MyCinema, Android MyCinema e TV/browser Jellyfin. Confermati: ripresa S02E04 di The Walking Dead alle posizioni attese (~25 PC→TV, ~28 TV→Android, ~30 Android→PC), avvio PC immediato nell'ultimo passaggio, conservazione stagione e posizione finale dello scroll, aggiornamento automatico della scheda, nuovo visto S02E04 su entrambi i client e conteggio 3/13→4/13, rimozione manuale dei visti di prova S02E04/S02E05 con ritorno a 3/13 e riscontro Jellyfin. Salta intro TV e avviso/autoplay prossimo episodio PC confermati. Non ripetere senza regressioni. Prossimo episodio TV, Safari fullscreen e menu Android nativo restano da confermare.

| Priorità | Evidenza reale e stato | Intervento e regressione richiesta |
|---|---|---|
| P1 | Attack on Titan: Jellyfin S01E01/S01E02 visti, NextUp S01E03, Resume S01E01; MyCinema 0/25, ripresa S01E01 presente. The Walking Dead S1 6/6 e S2 3/13 corretti. | Analizzare associazioni TMDB/alias/percorso e reset legacy, account e riconciliazione. Riprodurre stato su fixture senza scritture domestiche; preservare reset manuali intenzionali, copie, profili e storico. Nessun recupero forzato o riscrittura Jellyfin. |
| P1 | The Walking Dead S02E04: seek seguito da errore video indisponibile/sessione scaduta, Riprova e nuova apertura falliti; S02E05 avvio/seek riusciti. Jellyfin nativo riparte dal minuto ~8 salvato, seek 5 riuscito; poi MyCinema riprende correttamente a 25:04. | Diagnosi dei log anonimizzati se disponibili; prove su sessione/risorsa/seek/retry, mantenere posizione e distinguere errore transitorio da assenza reale. Corretto il retry che perdeva lo zero o usava il tempo del video non pronto. CI cumulativa su ba293e9 verde; aggiunta la conservazione della posizione nelle ripartenze consecutive. Conferma del caso domestico pendente; attività indipendenti in corso. |
| P2 | Autoplay PC durante trascinamento della barra con tasto sinistro premuto vicino ai titoli di coda; S02E05 parte mentre l'utente cerca posizione. | Countdown sospeso durante trascinamento e seek; annullato lontano dai titoli. Regressione Node verde, riscontro grafico pendente. |
| P2 | Flash dopo chiusura player e ritorno in primo piano: pagina salta in cima e torna allo scroll precedente. Stagione conservata. | Refresh silenzioso della scheda serie al ritorno, scroll ripristinato subito e risposte obsolete scartate. Regressione Node verde, riscontro grafico pendente. |
| P2 | Ritardo grafico >10 s percepito; ripresa effettiva corretta; indicatore passa tra E04/E05 dopo refresh, Jellyfin conserva entrambe le riprese. | Distinguere ritardo dati da UI e politica una ripresa per serie; non cancellare altre posizioni. Su fixture, 125 ms di latenza simulata su inventario o NextUp ritardano la conferma di 125 ms. Misura reale ancora pendente. |

Precedenza P1 sopra prima di riprendere la sicurezza sessioni web del traguardo B; preservare rami Codex già verdi. Beta.17 obiettivo successivo, non ancora autorizzato il tag/workflow. Gate invariati. Nessun intervento sui dispositivi domestici senza coordinamento.

## Coda di recupero collaudo — 17/12/2026

Ricognizione delle chat precedenti e confronto con STATO_LAVORI.md, NOVITA.md e roadmap hardening. Non interrompe il P1 attivo della scheda serie. Dopo averlo concluso, verificare i seguenti punti per priorità e dipendenze; non riscrivere correzioni già pubblicate, riprodurre le eventuali regressioni sulla versione corrente.

| Priorità | Segnalazione / stato | Prossimo controllo |
|---|---|---|
| P1 | Tutti gli episodi indisponibili su PC e Android fino al riavvio del solo MyCinema; correzioni di recupero sessione/ID e diagnosi già pubblicate in beta.14, causa del guasto reale non confermata | Ricollaudo prolungato, confronto con Jellyfin nativo se ricapita, log anonimizzati; niente riavvii o modifiche domestiche senza coordinamento |
| P1 | TV riprende episodio precedente; doppia ripresa S01E01/S01E03; reset visti e passaggio episodio #1105 verdi, ramo ancora non integrato | Verifica dopo P1 attivo; preservare posizione bidirezionale già collaudata, non cancellare lo storico; distinguere account e client |
| P1 | Junior High vuota ma vista in Jellyfin, ID TMDB distinto 63510 vs 1429; 47 episodi riscontrati nella serie principale | Diagnosi in sola lettura già pianificata, nessuna cancellazione o riscrittura visti |
| P2 | Safari iPhone fullscreen non funziona in beta.15 | Ramo chatgpt/iphone-fullscreen @ 83e6361, CI #1098 verde; revisione e prova fisica prima di integrazione |
| P2 | TV: Salta intro e Prossimo episodio assenti | Diagnostica player/TV già in roadmap, confronto Jellyfin nativo, segmenti e capacità client |
| P2 | Lingua: tre direzioni problematiche su sei, IT→EN→IT bloccato fino a riavvio, sfondo/etichette residue | Correzione sincronizzazione pubblicata in beta.14, verifica fisica bidirezionale e grafica prima di ulteriori modifiche |
| P2 | Overlay spinner, Riprova e comandi sovrapposti su PC/Android/PiP | Correzione pubblicata in beta.14, ricollaudo stati errore e ripresa; non trattare come sola estetica |
| P3 | Ripresa video percepita ~10 secondi | Misurare separatamente primo fotogramma, direct play e transcodifica, non dedurre causa dalla velocità internet |
| P4 | Menu Altro Android: collocazione cambio indirizzo, intestazioni residue e prima fila parzialmente tagliata | Verificare versione corrente; conservare accesso al cambio server anche offline |
| P4 | Filtri Anime 412 px alti 21 px nella CI 50076816286; precedente anomalia analoga Controllo file nel #1067 poi verde al retry | Verificare ripetibilità e causa, non indebolire soglie o gate |

Restano inoltre in roadmap, senza duplicazione: P1 multiprofilo/streaming simultaneo, sicurezza accessi/WebView, integrità aggiornamenti, wizard QR/PIN e revisione indipendente (differita al 21/12). Il ripristino TMDB ha già una prova integrata sul ramo di lavoro; verificare riferimenti e registri, non risvilupparla. Generi/calendario e controllo aggiornamenti sono stati superati dall'utente nella beta.13; non riaprirli senza nuove evidenze. Nessuna nuova beta autorizzata da questa ricognizione.
