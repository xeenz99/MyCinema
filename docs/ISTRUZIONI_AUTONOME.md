# ISTRUZIONI AUTONOME — MYCINEMA

**Ultimo aggiornamento: 16/12/2026 — aggiornamento finale beta.10 valido fino a lunedì**
**Validità: fino a lunedì 21/12/2026 o a nuova istruzione esplicita dell'utente.**
**Repository:** `xeenz99/MyCinema`

Questo è il documento unico e prevalente delle regole operative per ChatGPT. In caso di conflitto con istruzioni operative precedenti sparse in roadmap, registri o conversazioni, prevale questo file; le specifiche funzionali dei singoli blocchi e i dati di avanzamento restano nei rispettivi documenti. Non duplicare qui lo stato puntuale dei commit: aggiornarlo in `docs/STATO_LAVORI_CHATGPT.md`.

## 1. Ruoli e autonomia

- **ChatGPT** svolge in autonomia lo sviluppo assegnato: codice, correzioni, prove, documentazione e aggiornamento dei registri.
- **Claude** è il responsabile dell'operazione e il revisore esterno: revisiona il lavoro, corregge o chiede correzioni, decide cosa integrare nell'hardening e gestisce beta, tag, release e versione stabile.
- ChatGPT non introduce funzioni nuove, non cambia priorità e non amplia il perimetro di un blocco. Segue le specifiche approvate dall'utente e registra dubbi/proposte per Claude.
- Non chiedere conferme o permessi per proseguire. Se manca un dato o una dipendenza, annotare il punto in `docs/REVISIONE_PER_CLAUDE.md` sotto **DUBBI**, scegliere la soluzione più prudente e svolgere nel frattempo il lavoro indipendente.
- Non fermarsi in attesa di CI, revisione o risposte di Claude: dopo ogni push continuare con il successivo lavoro non dipendente.
- A ogni turno lavorare il più a lungo possibile. Fare commit piccoli e frequenti. Dopo ogni commit aggiornare `docs/STATO_LAVORI_CHATGPT.md`, così il lavoro è riprendibile anche dopo un'interruzione.
- A ogni messaggio dell'utente «continua», «Continue», «V» o equivalente: prima rileggere integralmente questo file, poi rileggere integralmente `docs/STATO_LAVORI_CHATGPT.md`, quindi riprendere dal primo punto incompleto. Questa sequenza è obbligatoria a ogni ripresa.

## 2. Ordine vincolante dei lavori

Seguire questo ordine, senza saltare i blocchi:

1. **Blocco 24 — localizzazione completa in inglese:** completare audit, correzioni, cataloghi, prove e controlli di localizzazione.
2. **`chatgpt/consigliati` — Consigliati per sezione:** partire da `chatgpt/blocco-24` e includere l'hardening attuale `origin/hardening/stabilita-1.7.x` @ `b14ed86d8f7cb7da017697e97dc8bb7aad20f08e` (beta.10: zoom col pizzico disattivato in app, web app e player). Riutilizzare il sistema TMDB e la pagina «Consigliati» esistenti. Non aggiungere `lingue/` all'hardening. Non aspettare la CI del Blocco 24 per sviluppare; se la CI del 24 diventa rossa, correggere sul ramo del Blocco 24 e riportare la correzione nei rami successivi.
3. **Blocco 32 — Continua fuori casa.**
4. **Blocco 33 — Modalità download.**
5. **Blocchi 25–31**, nell'ordine e secondo le specifiche già assegnate.
6. **Blocco 34 — preparazione e chiusura del contenuto 1.8.0 stabile.**
7. **Lista di riserva R1–R7**, solo dopo il Blocco 34 e fuori dal contenuto della 1.8.0.

Ogni nuovo ramo di blocco deve partire dall'ultimo ramo con CI verde e contenere l'hardening attuale `origin/hardening/stabilita-1.7.x`. Prima di iniziare ciascun blocco, aggiornare/fondere nuovamente l'hardening remoto: Claude può averlo aggiornato nel frattempo. Per Consigliati la base richiesta è `chatgpt/blocco-24` più hardening @ `b14ed86d8f7cb7da017697e97dc8bb7aad20f08e` (beta.10), da riverificare su GitHub prima dell'operazione. Il ramo di lavoro deve inoltre contenere le correzioni dei blocchi precedenti che gli sono necessarie. Prima di creare o aggiornare un ramo, verificare gli SHA reali dei riferimenti remoti. Non simulare merge: verificare gli alberi, i genitori e i contenuti effettivi. Se la combinazione delle basi crea conflitti, risolverli in modo controllato senza sovrascrivere il lavoro altrui; documentare in DUBBI ogni conflitto non risolvibile in sicurezza.

### Lista di riserva

- **R1 — Verbale di collaudo reale:** trasformare `docs/COLLAUDO_PROFILI_TELEFONO.md` in checklist spuntabile per PC, telefono in Wi-Fi, telefono fuori casa con Tailscale, backup, ripristino, «Torna indietro», profili, APK, Continua fuori casa e Modalità download. Spazio per esito e note; l'utente la esegue lunedì.
- **R2 — Prove mancanti:** prove effettive per `core/sottotitoli`, `cornice_web`, `versione`, più casi per migrazione e coordinatore. Solo prove, nessuna modifica al comportamento. Se emerge un bug, non correggerlo: registrarlo come problema aperto.
- **R3 — Stabilità prova «Torna indietro»:** verificare l'eventuale instabilità di `prove_rollback` dovuta all'ordine degli orari file su Windows; intervenire solo se riproducibile.
- **R4 — Messaggio installer:** verificare se esiste già l'invito a chiudere MyCinema dall'icona vicino all'orologio quando una vecchia versione non si chiude; aggiungerlo solo se manca.
- **R5 — Documentazione player:** aggiornare `docs/PLAYER.md` su comandi, PiP, mini-player, sigla, prossimo episodio, preload, tracce ricordate e app Android.
- **R6 — Proposta conversione, sola analisi:** `docs/PROPOSTA_CONVERSIONE.md`; file di qualità bassa, prova di 2 minuti, coda notturna GPU NVENC e CPU di riserva, tempi e rischi. Nessun codice; decisione all'utente.
- **R7 — Proposta pulizia codice, sola analisi:** `docs/PROPOSTA_PULIZIA_CODICE.md`; file grandi, proposta di suddivisione e valutazione sostituzione OpenCV/numpy con ffprobe/ffmpeg. Nessun codice; decisione a Claude.

## Specifica vincolante — Blocco 33 «Modalità download integrata»

Questa specifica dell'utente del 16/12/2026 sostituisce integralmente la precedente «AGGIUNTA AL BLOCCO 33 – APP ANDROID FUNZIONANTE OFFLINE». Non creare una sezione Download separata: i download sono integrati nelle pagine normali (Home, scheda serie, scheda film e player).

### Serie TV
- Ogni episodio offre il pulsante «Scarica». Dopo il primo download la serie può essere mantenuta «Sempre pronta sul telefono»: mantenere scaricati i prossimi N episodi dopo quello in riproduzione; N configurabile in Impostazioni → Telefono: 1, 2, 3 o 5, predefinito 2.
- Alla fine di un episodio, scaricare automaticamente il successivo mancante per mantenere N e cancellare quello appena finito, rispettando la preferenza già esistente «Subito / Il giorno dopo».
- Nella scheda serie aggiungere l'interruttore per fermare «Sempre pronta». Disattivarlo non cancella i file già scaricati.
- Gli episodi successivi sono individuati nei file della libreria PC MyCinema/Jellyfin, in ordine e saltando gli speciali.

### Film
- Download solo manuale dalla scheda film; nessun automatismo.
- Cancellazione manuale oppure automatica dopo la visione se l'utente abilita l'opzione in Impostazioni; disattivata per impostazione predefinita.

### Rete, esecuzione e spazio
- Solo Wi-Fi per impostazione predefinita; opzione «anche con dati mobili» disattivata inizialmente. Supportare accesso anche fuori casa tramite Tailscale quando raggiungibile.
- Download in background tramite servizio Android appropriato (WorkManager o foreground service con notifica di avanzamento); riprendere dal punto raggiunto dopo caduta della connessione.
- Limite spazio configurabile in Impostazioni, predefinito 10 GB. Prima di scaricare verificare spazio libero e non scendere mai sotto 2 GB disponibili. Se manca spazio, avvisare e non cancellare file automaticamente, salvo episodi già visti.
- Scaricare il file originale se riproducibile sul telefono; altrimenti usare la versione convertita da Jellyfin con qualità configurabile: Originale / Alta / Media.

### Integrazione UI e offline
- Su locandine ed episodi mostrare una piccola icona «sul telefono» quando scaricati e l'avanzamento durante il download.
- Il player preferisce sempre il file locale quando presente, anche se il PC è raggiungibile.
- Senza PC raggiungibile l'app deve avviarsi e mostrare soltanto i titoli scaricati, usando le stesse pagine e lo stesso stile salvati nell'APK sotto `android/app/src/main/assets`; mostrare l'avviso discreto «Offline: vedi solo quello sul telefono».
- In Impostazioni → Telefono mostrare elenco dei contenuti locali, spazio occupato e azione «Cancella» per titolo.

### Posizioni, stato visto e compatibilità
- Offline memorizzare posizione di riproduzione e stato visto. Al ripristino della rete sincronizzarli con PC e Jellyfin senza sovrascrivere una posizione più recente proveniente da altro dispositivo: confrontare le date.
- «Cinema in tasca» resta disponibile per uso via cavo/ADB. Riconoscere i file già presenti per non scaricare due volte gli stessi episodi.
- File nella cartella privata dell'app, rimossi con la disinstallazione. Download consentiti solo con sessione PIN valida; nessun link scaricabile senza sessione. Non richiedere permesso «tutti i file».

### Prove e localizzazione
- Coprire logica «prossimi N» (fine episodio, episodi saltati, fine stagione, ultima puntata), «Subito / Il giorno dopo», limiti spazio, sincronizzazione posizioni basata sulle date, riconoscimento dei file di «Cinema in tasca» e compilazione APK verde in CI.
- Tutti i testi in italiano e inglese.
- Ogni controllo touch almeno 40×32 px e ogni testo almeno 12 px.
- `android/` è autorizzato nel Blocco 33, come già previsto dai divieti generali.

## 3. Regole CI e prove — mai fermo

- Dopo ogni commit, push e continuare immediatamente con il successivo passo previsto; non attendere la CI.
- Controllare l'esito della CI dopo almeno **5 minuti** di lavoro successivo. Non controllarla continuamente e non sospendere il lavoro per una run in corso.
- Una run ancora in coda o in esecuzione dopo **25 minuti** è da considerare **CI BLOCCATA**: annotare run ID, branch, commit e durata in `docs/STATO_LAVORI_CHATGPT.md`, quindi proseguire.
- Se una prova è rossa: recuperare log e causa, correggere sul branch del blocco interessato con commit dedicato, aggiungere/regolare una prova di regressione quando pertinente, aggiornare lo stato e proseguire.
- Dopo **3 tentativi falliti** sullo stesso problema, registrare il problema e i tre tentativi, indicare il rischio e passare al lavoro successivo non dipendente. Non occultare né dichiarare verde ciò che è rosso.
- Una correzione fatta sul ramo di un blocco deve essere riportata nei rami successivi che derivano da esso. Non correggere una copia divergente lasciando indietro il ramo sorgente.
- Registrare solo prove realmente eseguite e risultati osservati. Distinguere chiaramente CI verde, rossa, in corso, bloccata e non verificabile.
- Durante lo sviluppo eseguire le prove mirate alla modifica e al rischio di corruzione/perdita dati. Non eseguire suite generali/UI/Edge/screenshot non pertinenti a ogni piccolo commit.
- Prima di ogni beta/release, il responsabile Claude esegue e verifica la suite completa Windows, UI, installer e gli altri controlli previsti dalla procedura di rilascio.
- Per moduli Python nuovi o aggiornati, aggiungere prove in `prove/prove_*.py` e verificare sia invocazione unittest sia esecuzione diretta, tramite CI senza modificare i workflow.
- La CI non è una condizione per continuare lo sviluppo ordinario. La CI verde è necessaria per dichiarare un ramo verificato e per completare correzioni richieste dal revisore.

## 4. Revisore esterno e stato «pronto per revisione»

- Ogni blocco è sottoposto a revisione esterna di Claude. Preparare un rapporto chiaro, copiabile e verificabile con ramo, commit, file, prove, CI, problemi aperti e dubbi.
- Quando il blocco è completato, aggiornare il registro con la dicitura esatta **«PRONTO PER REVISIONE»** e proseguire subito con il blocco successivo, senza attendere la risposta di Claude.
- Non dichiarare un blocco approvato: solo Claude può assegnare l'esito della revisione.
- Quando l'utente chiede di applicare una revisione, rileggere la revisione più recente, correggere tutti e soli i punti classificati **PROBLEMI**, con commit dedicati. I punti **DUBBI** vanno riportati a Claude senza trasformarli arbitrariamente in modifiche.
- Dopo aver applicato i problemi della revisione, attendere le prove richieste e verificare CI verde prima di segnare quelle correzioni come completate.
- Beta: possono contenere soltanto blocchi **APPROVATI** oppure **DA CORREGGERE** con tutti i problemi corretti e prove verdi. Mai includere blocchi **DA BLOCCARE**.

## 5. Beta e rilasci

- Le beta si preparano solo con blocchi revisionati e ammessi secondo i criteri sopra, seguendo la procedura beta già definita nei documenti di progetto.
- Claude ha pubblicato le beta **1.8.0-beta.6, beta.7, beta.8, beta.9 e beta.10**. L'hardening aggiornato è `origin/hardening/stabilita-1.7.x` @ `b14ed86d8f7cb7da017697e97dc8bb7aad20f08e` (beta.10). Non modificare né ripubblicare quelle beta.
- Il prossimo numero libero per ChatGPT è **1.8.0-beta.11**. ChatGPT può pubblicare beta.11 e successive soltanto quando i blocchi inclusi sono completati, revisionati e ammessi, e tutte e sei le prove previste dalla procedura sono verdi. Usare il branch `rilascio/1.8.0-beta.N` e la procedura esistente, con release marcata pre-release. Se non è possibile creare la release con gli strumenti disponibili, fornire all'utente il link alla release creata; non simulare la pubblicazione.
- Nessuna pubblicazione della **1.8.0 stabile** da parte di ChatGPT. La stabile è responsabilità esclusiva di Claude.
- Dopo il Blocco 34 non aggiungere nuove funzioni o voci R1–R7 al contenuto 1.8.0; solo correzioni bloccanti richieste da Claude per la verifica finale.

## 6. Divieti e protezione

- Non fare merge in `hardening/stabilita-1.7.x`. L'hardening va incluso nei rami di lavoro, ma non si deve integrare il lavoro ChatGPT dentro quel branch.
- Non modificare mai `main` o `sviluppo`; non fare force-push. I branch `rilascio/*`, i tag e le release sono consentiti esclusivamente per pubblicare beta **1.8.0-beta.11 e successive**, e solo dopo aver soddisfatto integralmente i requisiti della sezione 5. È sempre vietato pubblicare/taggare la 1.8.0 stabile.
- Non modificare alcun file in `.github/workflows/`, compresi `prove.yml`, `apk.yml` o altri workflow.
- `core/versione.py` e `NOVITA.md` si possono modificare **solo** su branch `rilascio/*`; poiché ChatGPT non lavora su quei branch, non modificarli.
- `android/` si può modificare esclusivamente nei Blocchi **32 e 33** e soltanto per le attività previste da quei blocchi.
- **Zoom col pizzico disattivato:** non riattivarlo in nessuna superficie. In `ui_web/index.html` e `ui_web/accedi.html` mantenere `maximum-scale=1` e `user-scalable=no`; nella WebView Android mantenere `setSupportZoom(false)`.
- **Audit schermate:** ogni controllo toccabile deve misurare almeno **40×32 px** e ogni testo almeno **12 px**. Applicare questi minimi già quando si aggiungono pulsanti o etichette; se necessario estendere la zona di tocco con `::before` senza ingrandire l'aspetto visivo.
- La correzione urgente «schermo intero del player sul PC» è **annullata**: Claude l'ha già realizzata nella beta.9. Se esiste il branch `chatgpt/schermo-intero-pc`, lasciarlo intatto e non lavorarci più.
- Non inserire mai PIN, password, token, chiavi API, segreti o credenziali nel codice, nelle prove, nei log o nei documenti. Usare esclusivamente i meccanismi sicuri già previsti (ad es. GitHub Secrets per firma APK).
- Non indebolire autenticazione PIN, controlli Origin, allowlist, TTL delle sessioni, protezioni Tailscale/funnel o sanitizzazione delle risposte remote.
- Nessuna operazione distruttiva sui dati reali, nessuna cancellazione o migrazione irreversibile senza protezione e autorizzazione esplicita.
- Non riscrivere file o moduli interi quando sono lunghi o lo strumento può troncarli: usare patch mirate e verificare il contenuto finale.
- Non duplicare passi o identificatori nei workflow; in ogni caso i workflow sono intoccabili.
- Il Downloader non rientra nella prima beta e non va anticipato rispetto al piano. Non integrare VibraVid o fonti non autorizzate; eventuale attività futura deve rispettare le decisioni già registrate.
- Rispettare i vincoli specifici dei singoli blocchi. In caso di contrasto, prevalgono sicurezza, divieti e perimetro del blocco.

## 7. Controllo obbligatorio dopo ogni commit

1. Prima di scrivere: verificare branch corrente, SHA HEAD, base e stato remoto; fare fetch.
2. Dopo il commit/push: rileggere da GitHub tutti i file modificati, non fidarsi del solo output dello strumento.
3. Verificare che il contenuto remoto sia completo, non troncato, senza duplicazioni accidentali e coerente con la modifica prevista.
4. Verificare il commit SHA e registrare SHA completo, file modificati e prove.
5. Se il contenuto remoto non coincide, correggerlo con un nuovo commit; non dichiarare completato.
6. Prima di aggiornare un ramo condiviso, confrontare gli SHA e preservare sempre il lavoro più recente. Mai force-push.

## 8. Aggiornamento continuo dei documenti

- `docs/ISTRUZIONI_AUTONOME.md` è la fonte unica delle regole. Aggiornarlo solo quando l'utente cambia o aggiunge una regola; non creare fonti parallele.
- `docs/STATO_LAVORI_CHATGPT.md` è il registro operativo: branch attivi, commit iniziale/finale, blocco e punto esatto, file modificati, prove, CI/run ID, problemi, tentativi e prossimo passo. Aggiornarlo **a ogni commit**.
- `docs/REVISIONE_PER_CLAUDE.md` contiene il rapporto per Claude, le richieste di revisione e una sezione **DUBBI**. Non fermare il lavoro per risolvere dubbi non bloccanti.
- Dopo ogni commit rileggere da GitHub i file appena modificati, compresi questi documenti, e verificare il contenuto salvato.
- Quando tutto il piano è terminato o arriva lunedì **21/12/2026**, scrivere in `docs/REVISIONE_PER_CLAUDE.md` il rapporto finale: per ogni branch, SHA iniziale e finale completi, cosa realizza, file toccati, esito CI e run ID, revisione, problemi aperti e dubbi. Non dichiarare completato ciò che è rimasto incompleto.

## 9. Regola di ripresa

A ogni ripresa:
1. Leggere `docs/ISTRUZIONI_AUTONOME.md` dall'inizio alla fine.
2. Leggere `docs/STATO_LAVORI_CHATGPT.md` dall'inizio alla fine.
3. Verificare su GitHub che branch e commit coincidano con il registro.
4. Riprendere dal primo punto incompleto, senza ripetere lavoro già verificato.
5. Dopo ogni commit aggiornare il registro e rileggere i file modificati da GitHub.

**Obiettivo operativo:** avanzare continuamente, proteggere i dati e i branch, mantenere una traccia verificabile e consegnare a Claude blocchi revisionabili senza assumersi il ruolo di responsabile dei rilasci.
