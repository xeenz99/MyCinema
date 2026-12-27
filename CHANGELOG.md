# Registro delle modifiche

## [1.8.0-beta.36](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.36)

- Ripresa degli episodi in ordine di visione effettiva, senza doppie proposte della stessa serie.
- Progressi Android offline conservati fino alla conferma e Home offline più coerente.
- Protezioni di «Sono arrivato qui», annullamento, riconoscimento serie e backup. [Cosa provare](NOVITA.md).

## [1.8.0-beta.33](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.33)

- Di notte il PC si spegne anche se Windows lo aveva già messo in sospensione, e non chiude più a forza gli altri programmi.
- iPhone: lo schermo si spegne quando il video resta fermo; si può svegliare il PC.
- Setup guidato, coda di film, telecomando, spegnimento del PC dai telefoni e dalla TV, download anche su un altro telefono.
- Storia fin qui, giudizi per i consigli, immagini sulla barra, lingua per dispositivo, segnalazione dei problemi. [Cosa provare](NOVITA.md).

## [1.8.0-beta.32](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.32)

- Un video interrotto a metà non risulta più visto e la pulizia cancella solo ciò che è stato guardato davvero.
- Punti di ripresa: corretti i casi in cui andavano persi su PC, TV e telefoni.
- Download annullabili e scaricabili da dove sei arrivato a fine stagione; impostazioni del player per ogni dispositivo.
- Copertine intere e frecce a blocchi sul PC. Tailscale tolto del tutto. [Cosa provare](NOVITA.md).

## [1.8.0-beta.31](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.31)

- Jellyfin tolto del tutto: chi lo usa ancora copi i suoi dati con la beta.30 prima di aggiornare.
- Qualità secondo la rete su ogni dispositivo; scaricati adatti allo schermo del telefono.
- Un minuto guardato senza rete arriva al PC; la Raccolta sposta i film anche mentre guardi.
- Ricerca online sulla TV e tastiera che non blocca più; frecce in tutte le righe del PC.
- Sottotitoli delle scene straniere fino al cambio di inquadratura; comandi nella schermata di blocco dell'iPhone. [Cosa provare](NOVITA.md).

## [1.8.0-beta.30](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.30)

- App iPhone in versione di prova, da firmare con il proprio Apple ID.
- Stesso player su telefono, TV e PC; audio nella lingua giusta, sottotitoli forzati, titoli di coda nei film.
- Film collegati, "Sono arrivato qui", calendario sulla TV, impianto audio, notte personalizzabile, scorta adattiva per i film pesanti.
- Avvisi dell'app Android senza ntfy; Impostazioni e Raccolta riordinate.
- Corretti la finestrella bianca all'avvio e un difetto di sicurezza delle immagini. [Cosa provare](NOVITA.md).

## [1.8.0-beta.29](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.29)

- App Android rifatta: schermate, player e scaricati sono dell'app, senza più pagine web.
- I punti di ripresa li tiene MyCinema e valgono per tutti i dispositivi, anche dopo aver guardato senza PC.
- I file che il telefono sa leggere arrivano direttamente da MyCinema, senza passare da Jellyfin.
- App per TV Samsung in versione di prova: si collega con un codice da confermare sul PC.
- Dalla beta.28, mai pubblicata: comandi del player sempre visibili sul PC e ripresa più veloce. [Cosa provare](NOVITA.md).

## [1.8.0-beta.27](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.27)

- Una sola scheda per i film con più file, con confronto del contenuto e scelta di quale tenere.
- Primo avvio guidato e uso da tastiera migliorato.
- Le risposte in ritardo non coprono più la pagina aperta; calendario, generi e avvisi della Raccolta corretti.
- La pulizia automatica rimandata riparte da sola. Prove rinforzate con un esploratore automatico. [Cosa provare](NOVITA.md).

## [1.8.0-beta.26](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.26)

- Vecchia grafica eliminata; lavori in sottofondo e copia sul telefono separati dalla grafica.
- Player: formati immagine, nitidezza con la scheda grafica, tracce in una lingua sola.
- Backup a mano durante la visione, trame corte facoltative su Jellyfin, conferme di gruppo nella Raccolta.
- Difetti del checkup Windows della beta.25 e protezione dei visti. Licenze dei componenti nell'installer. [Cosa provare](NOVITA.md).

## [1.8.0-beta.25](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.25)

- Home, stagioni, ricerca, generi, calendario e notifica del telefono rinnovati; campanella e menu delle schede.
- Raccolta: confronto delle copie di un film, sostituzione recuperabile, doppioni, nomi in due lingue, una riga per trasferimento.
- Sicurezza dei dati: quarantena gestibile, protezione dei film ripristinati o riguardati, conflitti dello storico risolvibili.
- Tolti codice, stili, testi e documenti non più usati. [Cosa provare](NOVITA.md).

## 1.8.0-beta.23 — candidata non pubblicata

- Player, PiP Windows, Home e schede serie: stabilizzazione del collaudo beta.22 e protezione degli aggiornamenti obsoleti.
- Raccolta: trasferimenti verificati, pendenti persistenti, diagnostica limitata, numerazioni alternative e feedback Jellyfin.
- Notifiche per serie persistenti, ritardo configurabile, priorità a completamenti verificati ed errori/conferme, deduplicazione e retry indipendenti.
- Audit: isolamento dei profili e azioni web, worker/timer coordinati all'arresto, verifiche backup e rollback, apksigner ufficiale nel gate.
- CI mirate verdi fino a 9127b4c; candidata finale, pacchetti, backup e collaudo fisico da validare. [Audit](docs/BETA23-AUDIT.md), [Cosa provare](NOVITA.md).

## 1.8.0-beta.22 — candidata non pubblicata

- Player: seek singolo e trascinamento coerenti con il buffer HLS; Riprova conserva la posizione richiesta e lo stato Play/Pausa.
- Grafica: navigazione indietro, filtri, badge, locandine, stagioni, metadati, aggiornamenti Visto e fullscreen PC.
- Android: recupero da richieste lente e risposte obsolete; controlli multimediali PiP con rimozione della notifica all’uscita.
- Raccolta: verifica del contenuto e protezione dalle sovrascritture, ritmo adattivo, recupero della coda e aggiornamento Home a ogni acquisizione confermata.
- Raccolta: riuso delle identità verificate, recupero di metadati e titoli ufficiali secondo le preferenze; i casi ambigui restano in revisione manuale.
- Correzioni convalidate con CI mirate; gate integrale, backup e collaudo fisico ancora pendenti. [Cosa provare](docs/BETA22-COLLAUDO.md).

## [1.8.0-beta.21](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.21) · 19/12/2026

- Seek con anteprima durante il trascinamento e riapertura controllata HLS fuori buffer; conservazione della pausa.
- Comando Riprendi coerente con l'avanzamento, Salta sigla e Prossimo episodio sopra i controlli PC, aggiornamento della scheda serie senza animazioni ripetute.
- Metadati degli episodi anche senza file locali, schede delle serie archiviate consultabili con lo storico e gli episodi pubblicati.
- Rilevamento indipendente dei file completati e aggiornamento di Appena arrivati senza cambio pagina.
- Otto segnalazioni del collaudo beta.20 convalidate automaticamente. Candidata sottoposta al gate integrale; collaudi fisici pendenti.

## [1.8.0-beta.20](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.20) · 19/12/2026

- Protezione dello storico Jellyfin e delle marcature manuali da risposte obsolete, identità ambigue, reset e inventari incompleti.
- Aggiornamento concorrente dei metadati TMDB e conteggio degli episodi pubblicati; recupero degli ID Jellyfin dopo un 404.
- Ordinamento dell'avanzamento e chiusura ripetibile del player; seek assoluto con ripristino dello stato di pausa e recupero dopo errori.
- Diagnostica dei segmenti Jellyfin e aggiornamento silenzioso di Home e scheda serie, con conservazione di scorrimento e focus.
- Le verifiche specifiche di multiprofilo, PiP PC, calendario e mobile rinviate restano pianificate per beta.21.
- Pubblicata come pre-release alle 01:39 CET sul commit `868146d`: [suite integrale 12/12](https://github.com/xeenz99/MyCinema/actions/runs/50418337584), audit e [gate](https://github.com/xeenz99/MyCinema/actions/runs/50419513954) verdi; backup separato verificato, firma APK e hash dei download confermati.

## [1.8.0-beta.19](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.19) · 18/12/2026

- Stabilizzazione delle riprese Jellyfin, aggiornamento parziale scheda serie, protezione dell'ultima attività valida.
- Backup: elenco cronologico e aggiornato, dialogo scorrevole e sezione conservata.
- Ricerca: titoli archiviati, risposte obsolete, ritorno dalla scheda.
- Da recuperare: rimozione diretta, sincronizzazione dei pulsanti e layout.
- Calendario, Safari installato e preferenze del player.
- Pubblicata alle 15:11 CET su 1fd8ce8. Suite completa 12/12 e gate verdi; backup su volume F: e firma APK verificate, download pubblici coincidenti. Corretto anche il fixture rollback che simulava una cartella vuota: ora contiene un registro di prova ripristinabile.


## [1.8.0-beta.16](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.16) · 17/12/2026

- Pubblicata come pre-release dopo la [suite completa](https://github.com/xeenz99/MyCinema/actions/runs/50097682762) con 12 job verdi. Installer e APK pubblici verificati per dimensione e SHA-256.

- Aggiornamento silenzioso della scheda serie dopo la chiusura confermata del player.
- Passaggio episodio con salvataggio della posizione del video uscente e avvio indipendente del successivo.
- I reset manuali restano validi finché Jellyfin documenta una nuova visione.
- Ripresa protetta in caso di titoli omonimi o episodi assenti e associazione dell’account protetta durante il cambio di profilo.

## [1.8.0-beta.15](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.15) · 17/12/2026

- Unificato il catalogo delle serie con lo stesso ID TMDB verificato. Il caso Attack on Titan mantiene una scheda, gli episodi delle due cartelle, il progresso Jellyfin e lo storico per profilo.
- Gli ID precedenti continuano ad aprire la scheda. Le copie e i dati di visione restano sul disco. La pulizia automatica esclude le serie riconciliate.




- Protezione dello storico Jellyfin su inventari incompleti e cache separata per server, profilo e account.
- Invio ordinato dell’avanzamento e della chiusura del player, con ripresa coerente dopo un seek.
- Cache SQLite riallineata al database corrente dopo cambio percorso o ripristino, anche con riferimenti già aperti.

## [1.8.0-beta.14](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.14) · 17/12/2026

- Pubblicata come pre-release dopo il [collaudo completo #1086](https://github.com/xeenz99/MyCinema/actions/runs/49958586187). Verificati i download e gli hash SHA-256 di installer e APK.

- Aggiunta «Correggi identificazione» su PC con scelta di un risultato TMDB e associazione durevole per ID. Ricerca per titolo, anno o ID, con dettagli di stagioni ed episodi. Anteprima dei percorsi, conferma separata, protezione contro sovrascritture e ripristino degli spostamenti interrotti. Identità locale e progressi Jellyfin conservati.
- La rinomina automatica mette in revisione associazioni ambigue e spin-off. La pulizia automatica aspetta la conclusione della correzione e la conferma dei progressi trasferiti, rispettando la preferenza attiva.
- Il controllo dei percorsi riconosce le cartelle Windows con nome abbreviato e continua a rifiutare i collegamenti. Verifiche della pulizia allineate alla funzione effettiva usata durante la rinomina.
- Ripristinata la lettura dei visti di Jellyfin quando l’elenco dei non visti è ancora in cache. Il riaggancio dei progressi filtra soltanto gli elementi che attendono conferma.
- Durante l’indicizzazione Jellyfin, MyCinema recupera stagione ed episodio dal percorso della propria libreria se Jellyfin non li ha ancora restituiti e i dati disponibili coincidono.
- Il riconoscimento automatico delle serie evita la corrispondenza per semplice prefisso: Attack on Titan e Junior High restano distinti.

- Recupero limitato delle sessioni e degli ID Jellyfin su percorso esatto. Errori di rete distinti dai contenuti mancanti. Overlay d’errore separato dagli altri comandi.
- Selezione della visione più recente di Jellyfin prima di deduplicare gli episodi della stessa serie.
- Propagazione della lingua sui client aperti senza ricaricare il player. Tradotte le etichette Home e gli esiti di backup in Attività.

## [1.8.0-beta.13](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.13) · 16/12/2026

- Pubblicata come pre-release dopo il [collaudo completo](https://github.com/xeenz99/MyCinema/actions/runs/49915585443). Verificata la disponibilità di installer e APK.
- Integrati i cataloghi IT/EN, le preferenze di lingua, le pagine web, i dialoghi Android e i testi dell’installer.
- Eliminato il bordo orizzontale dello sfondo dietro i generi nelle schede su PC e telefono.
- I controlli ravvicinati degli aggiornamenti ora condividono l’ultima risposta recente. Attesa automatica dopo un limite GitHub e messaggio localizzato.

## [1.8.0-beta.12](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.12) · 16 dicembre 2026

- [Collaudo completo](https://github.com/xeenz99/MyCinema/actions/runs/49898176324) superato. Installazione Windows dalle versioni 1.7.3, 1.7.9, 1.7.14 e beta.11 e verifica del ritorno alle tre installazioni versionate. Distribuiti insieme installer e APK come pre-release.
- Freccia e X erano sfalsate di 4 px e il titolo poteva coprirle. Ora misurano 48 × 48 px, con 8 px tra loro. Su schermi stretti il titolo si ferma dopo due righe intere. Verificati riduzione, riapertura e chiusura con mouse e tocco simulato.
- Nelle prove mobili, le icone di visione da 10 px e il pulsante delle stagioni da 39 × 31 px durante l’animazione risultavano troppo piccoli. Icone a 13 px e pulsante nominale da 44 × 36 px.
- Il badge sulla locandina si sovrapponeva al contenuto. Ora è sotto l’immagine. I doppioni, gli episodi futuri, quelli già visti e quelli presenti sono esclusi dai mancanti. Una voce distinta indica quanti episodi sul PC sono ancora da vedere.
- Le schede separano lo stato di visione dalla disponibilità. Il totale noto e i visti restano nello storico anche dopo la rimozione dei file. Un totale sconosciuto nello storico non basta per dichiarare conclusa una serie. [Schermate di prova](docs/STATO_LAVORI.md).
- Una chiusura lenta della Raccolta bloccava anche il secondo tentativo. Ora vengono ricontrollati il lavoro attivo e il salvataggio prima dell’uscita.
- I file temporanei di altre app potevano essere scambiati per copie interrotte. Ogni trasferimento Android usa un nome univoco. Dimensione e salvataggio vengono verificati prima di registrare il successo. Una disconnessione può lasciare file temporanei. Al nuovo tentativo la copia riparte dall’inizio.
- La beta.11 distribuita non riconosce le RC. La beta.12 introduce il confronto numerico di beta, RC e stabile anche per Windows. Il passaggio alla rc.1 richiede prima la verifica dell’installazione della beta.12.
- Backup di pubblicazione con controllo SHA-256 senza modificare le preferenze né eliminare le copie precedenti. Aggiunto l’avviso ntfy per le versioni da provare. Notifica accettata da ntfy.
- Prima del blocco grafico, i risultati sono passati agli allegati di Actions per evitare la riscrittura dello storico. Aggiunte le prove di riavvio della versione precedente e i vincoli sui nuovi tag. Nessuna modifica ai workflow durante il blocco grafico.

## [1.8.0-beta.11](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.11) · 16 dicembre 2026

- Pubblicata come pre-release con installer Windows e APK Android. Superati i sette lavori del collaudo, compresi gli aggiornamenti dalla 1.7.3, 1.7.9, 1.7.14 e 1.8.0-beta.10.
- Oscuramento dei dati di accesso riconosciuti prima della scrittura nel registro, comprese le eccezioni. Prove con dati sintetici e rotazione dei file.
- Collaudo su Windows con compilazione, prove e produzione di installer e APK per la stessa revisione. Il tag beta riutilizza i pacchetti verificati. La pubblicazione automatica delle stabili tramite semplice tag è disattivata.
- Aggiunte le regole operative e la roadmap alla radice.
- Un errore di copia durante il passaggio da DeviceDesk poteva sembrare un successo. Ora ogni elemento viene preparato in una cartella temporanea, la conclusione viene registrata solo a lavoro finito e i file di impostazioni illeggibili vengono preservati.
- Prima i due pacchetti potevano essere pubblicati indipendentemente dalle prove. Ora anche gli altri controlli del commit e le segnalazioni gravi bloccano la pubblicazione.
- Aggiunte 12 prove mirate per migrazione, coordinamento, finestra del player e sottotitoli.
- Git non aveva un autore configurato. Per i commit della sessione è stata usata un’identità tecnica temporanea, senza modificare la configurazione personale.
- La verifica degli aggiornamenti copre anche la 1.7.9 e seleziona l’ultima stabile e l’ultima beta per data di pubblicazione. Le note includono prove pratiche per PC, telefono e TV.

Per le versioni precedenti consulta [NOVITA.md](NOVITA.md).
