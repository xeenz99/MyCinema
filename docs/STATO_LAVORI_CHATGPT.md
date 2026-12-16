# Stato lavori ChatGPT — MyCinema

Ultimo aggiornamento: 2026-12-16 — istruzioni finali fino a lunedì

## Fonte delle regole
- Regole operative uniche: `docs/ISTRUZIONI_AUTONOME.md`. A ogni «continua» rileggere prima quel file e poi questo registro.
- Rapporto e dubbi per Claude: `docs/REVISIONE_PER_CLAUDE.md`.

## Branch e commit
- Branch attivo per l'ordine dei lavori: `chatgpt/blocco-24`.
- Ultimo commit codice/prove prima del nuovo blocco di localizzazione: `1d75df031cacf85511ac50110f5bb83c4ee5b16b`; documentazione riallineata a beta.10 nei commit `ffeb9e1224c1245cefe3e613ecc5e154bb055cb7` e `6857e9b9476b67163f13ae6c08919cec1c9b664c` (eliminato l'ultimo riferimento hardening beta.9 rimasto nelle istruzioni).
- Branch `chatgpt/consigliati` esiste già ma era stato creato sulla base hardening prima della correzione delle istruzioni. Non spostarlo con force-push; va ricostruita in sicurezza la storia affinché includa Blocco 24 e hardening attuale, come richiesto. Vedi DUBBI nel rapporto Claude.
- Hardening attuale confermato da GitHub: `origin/hardening/stabilita-1.7.x` @ `b14ed86d8f7cb7da017697e97dc8bb7aad20f08e` (beta.10, pubblicata da Claude). Prima di iniziare ogni blocco, riverificare e integrare nuovamente l'hardening aggiornato.
- Non è stato eseguito alcun merge in hardening, né tag o release.

## Ordine vincolante
1. Blocco 24 — localizzazione completa, in corso.
2. `chatgpt/consigliati` — derivato da Blocco 24 e con hardening attuale unito.
3. Blocco 32 — Continua fuori casa.
4. Blocco 33 — Modalità download.
5. Blocchi 25–31.
6. Blocco 34 — preparazione 1.8.0 stabile.
7. Riserva R1–R7 solo dopo Blocco 34 e fuori dalla 1.8.0.

## Specifica Blocco 33 aggiornata — 16/12/2026
- Ricevuta nuova specifica «Download integrati nell'app», che sostituisce integralmente la precedente aggiunta «App Android funzionante offline». Nessuna sezione Download separata: download integrati in Home, schede serie/film e player.
- Serie: modalità «Sempre pronta» con N prossimi episodi (1/2/3/5, predefinito 2), avanzamento automatico a fine episodio, rispetto «Subito / Il giorno dopo», esclusione speciali, interruttore che non cancella i file. Film: solo download manuale, cancellazione manuale o automatica post-visione opt-in.
- Specificati Wi-Fi predefinito, dati mobili opt-in, Tailscale, servizio Android in background con ripresa, limite 10 GB e soglia 2 GB liberi, originale/convertito Jellyfin, UI integrata, player prioritario locale, avvio offline da asset APK, gestione spazio, sincronizzazione visto/posizione senza sovrascrivere posizioni più recenti, compatibilità «Cinema in tasca», cartella privata, sessione PIN, prove richieste e testi IT/EN.
- La specifica è registrata in `docs/ISTRUZIONI_AUTONOME.md`; il Blocco 33 resta da eseguire dopo Consigliati e Blocco 32. Non modificare `android/` prima dei Blocchi 32–33.

## Blocco 24 — punto noto
- Audit `P.persona`/`P.titolo`: localizzate le intestazioni «Da protagonista», «Altri ruoli» e «Regia» e gli stati TMDB di una serie (in corso, conclusa, cancellata, in produzione, annunciata, episodio pilota). Gli errori di rete TMDB ora usano un messaggio generico IT/EN invece di esporre eccezioni non localizzate. Aggiunte 10 chiavi IT/EN e prova dedicata.
- Completato ulteriore controllo della funzione `P.impostazioni`: localizzata anche la nota privacy del nome ntfy (chi lo conosce può leggere gli avvisi), con chiave `settings.ntfy_privacy_note` e prova IT/EN dedicata.
- Audit delle pagine `P.streaming` e `P.impostazioni`: localizzati i messaggi del dialogo di copia indirizzo, il fallback del nome ntfy, l'etichetta versione e la descrizione della provenienza aggiornamenti, più le etichette Cartella/Ultimo riuscito del backup. Aggiunte 7 chiavi IT/EN e prova dedicata.
- Localizzazione residua individuata in `ui_web/app.js` e `ui_web/pagine.js`: fallback player «Riproduzione»/PiP, etichette «al cinema», «nuova serie», «stagione N», intestazione vuota «Usciti e non li hai» e conteggio episodi. Corrette usando chiavi esistenti o aggiungendo `player.pip_unavailable` in entrambi i cataloghi; prova di regressione dedicata aggiunta.
- Il registro precedente documenta selettore lingua, cataloghi IT/EN, molte localizzazioni web/server/player/PWA/notifiche e prove dedicate.
- Restano da verificare i punti finali dell'audit localizzazione e la CI; non dichiarare il blocco completato finché il controllo finale non è documentato.
- Continuare il lavoro senza aspettare la CI. Se rossa, correggere sul ramo Blocco 24, riportare le correzioni nei rami successivi.

## Consigliati per sezione
- Specifica utente: fila «Consigliati per te» sotto la griglia di Serie TV, Anime e Film; titoli non in libreria; recommendations + similar TMDB; peso maggiore per visti/in corso/voto alto; esclusioni da libreria, Da recuperare e titoli visti non più presenti sul PC; filtri di sezione rigorosi; massimo 20; ranking per frequenza e voto; cache server 6 ore; caricamento dopo la griglia; card esistenti e dettaglio TMDB con «Da recuperare»; motivazione «Perché hai X»; test TMDB finti; traduzioni IT/EN; nessuna pagina nuova.
- Riutilizzare `core/media.py`, `core/tmdb.py`, pagina «Consigliati» e `cardTitolo` esistenti.
- Vietato modificare player, `android/`, workflow, `core/versione.py`, `NOVITA.md`.
- Non è ancora stato completato codice di questa funzione. Il ramo va riallineato alla base richiesta in modo controllato prima di iniziare le modifiche.

## Blocco 24 — correzione CI
- Run `49821492894` sul commit `3757abe59008c5ded4e8c5a9ad68789ed6068b01`: ancora in esecuzione oltre 25 minuti al controllo del 16/12/2026; classificata **CI BLOCCATA**. Anche `49819832562`, `49820822614` e `49821292596` superano 25 minuti: tutte BLOCCATE, non attendere e non dichiarare verdi.
- Run `49821292596` sul commit `90da94ed053706f9c0bddb9ea9be684b3640b807`: ancora in esecuzione oltre 25 minuti al controllo del 16/12/2026; classificata **CI BLOCCATA**. Restano BLOCCATE anche `49819832562` e `49820822614`; non attendere e non dichiarare verdi.
- Run `49820822614` sul commit `bbbe53c1735ddaf8976aeea85953334e5530796a`: ancora in esecuzione oltre 25 minuti al controllo del 16/12/2026; classificata **CI BLOCCATA**. Anche la run `49819832562` (commit `1c365f67812a3c3479d08a7f9c97a39fa16b8238`) resta oltre 25 minuti e classificata BLOCCATA. Non attendere né dichiarare verde.
- Run `49819832562` sul commit `1c365f67812a3c3479d08a7f9c97a39fa16b8238`: ancora in esecuzione oltre 25 minuti al controllo del 16/12/2026; classificata **CI BLOCCATA**. Il commit include la correzione delle asserzioni `t(...)`/`tr(...)` che aveva causato la run rossa `49819361363` sul commit precedente. Non dichiarare verde; proseguire con audit localizzazione indipendente.
- Run `49818831215` sul commit `a819b6f756400f3d41147bcc765416e23de64629`, ROSSA per asserzioni statiche che cercavano solo `t(...)` dopo la correzione di shadowing in `tr(...)`. Corrette le verifiche di localizzazione per accettare entrambi gli alias; il test di esecuzione diretta falliva a cascata per gli stessi assert.
- Completata la correzione di shadowing residuo nella card titolo, slide hero, ricerca online e click «Da recuperare» dalla scheda persona. Uniformate le etichette di tipo/possesso in scheda persona e titolo TMDB e il locale della data di nascita.
- Secondo passaggio di localizzazione in scheda persona e titolo TMDB: corretto il richiamo del traduttore anche nel gestore click «Da recuperare»; tradotti i conteggi possesso, prossima puntata, episodi da scaricare, etichette del calendario e messaggi di aggiunta alla lista. La data di nascita usa il locale selezionato.
- Localizzati messaggi di fallback Jellyfin, conferma cancellazione definitiva, descrizioni di uscita, conversione audio e procedura/etichette account OpenSubtitles. Aggiunte 19 chiavi IT/EN e prove catalogo.
- Trovati e corretti altri casi di ombreggiamento del traduttore globale da parte dei dati `t`: `cardTitolo(t)`, le slide dell'hero, l'azione di aggiunta alla lista dai risultati online, le card persona (`cardP(t)`) e la pagina dettaglio TMDB (`let t`). I richiami di traduzione nei rispettivi ambiti ora usano `tr(...)`, evitando errori runtime durante il rendering.
- Localizzati anche i riepiloghi di attori/saghe nella ricerca e le etichette residue della scheda TMDB (tipo, possesso, indietro, trailer, scheda TMDB); la data di nascita segue la lingua dell'interfaccia. Aggiunte 7 chiavi IT/EN e prove catalogo.
- Ulteriore controllo dei template HTML ha trovato tre interpolazioni tradotte racchiuse in stringhe JavaScript singole, quindi mostravano letteralmente `${t(...)}` invece del testo: messaggio «nessun episodio annunciato» nella pagina Uscite e badge possesso/visto/Questo nella pagina persona/titolo. Convertite in template literal e aggiunte asserzioni di regressione.
- Audit localizzazione successivo in `ui_web/app.js` e `ui_web/pagine.js`: localizzati i pulsanti del titolo in evidenza, il tipo serie/anime, la data di uscita degli episodi, le etichette del calendario, il conteggio delle uscite, la legenda e i badge delle uscite TMDB, il pulsante «Da recuperare», l'avviso di aggiunta alla lista e la scheda persona. Corretto anche l'interpolamento HTML letterale dei messaggi TMDB vuoto/in caricamento, trasformandolo in template literal.
- Aggiunte 14 chiavi IT/EN e prove che verificano presenza in codice e cataloghi. Aggiornata l'asserzione statica di `prove_generi.py` per il nuovo aria-label tradotto.
- Run `49816955787` sul commit `04e16a149f5615cfcb48082d86053b94c122336e`, ROSSA: `prove_lingua.py` ha rilevato che il test statico delle chiavi ammetteva solo `t(...)`, mentre la localizzazione corretta usa anche l'alias `tr(...)`; la stessa asserzione ha fatto fallire sia unittest sia esecuzione diretta. Corretto il test per accettare entrambi gli alias e aggiunti controlli che impediscono l'ombreggiamento del traduttore in `metaTitolo(t)` e `riassuntoStagioni(t)`.
- Dopo tre CI rosse con l'audit Edge delle schermate web non renderizzato (`49813806564`, `49814587150`, `49815112561`), registrato il problema come BLOCCATO dopo tre tentativi: gli screenshot di audit lingua mostrano la pagina in stato skeleton nonostante le risposte API server siano presenti; non indebolire i controlli né introdurre un quarto tentativo identico. Raccogliere diagnosi per Claude e proseguire con audit localizzazione indipendente.
- Analisi log run `49815112561` (commit `896f22742f33e67d324a82ea9832a94d850a0edc`): `prove_generi.py` conserva un'asserzione italiana letterale «Azzera filtri» dopo la localizzazione; `prove_sicurezza_ui_web.py` usa una chiave inesistente `server.solo_pc` invece della chiave effettiva `server.action_pc_only`; `foto_web.py` rileva ancora la pagina Impostazioni in stato skeleton, senza `.impostazioni-menu` e `#b-bk-ora` (gli screenshot lingua mostrano lo skeleton, quindi il problema è nel caricamento effettivo, non nella semplice ricerca del testo). Correzioni mirate ai primi due punti; proseguire diagnosi CDP sul terzo.
- Corretto un errore introdotto nella localizzazione di `ui_web/app.js`: `metaTitolo(t)` e `riassuntoStagioni(t)` hanno un parametro locale `t` che ombreggia la funzione traduttrice globale; ora usano `tr(...)`. Corretto anche il frammento di accessibilità genere nella stessa funzione. Aggiornate le asserzioni di localizzazione.
- Run `49813806564` sul commit `1d75df031cacf85511ac50110f5bb83c4ee5b16b`, ROSSA: l'attesa `--timeout=20000` non ha risolto l'audit DOM, che continua a leggere il dump prima del rendering; inoltre la prova sicurezza continuava a non fissare la lingua attiva e quindi poteva confrontare lingue diverse. Correzione successiva: usare il CDP già presente in `foto_web.py` per attendere i selettori reali e leggere `document.body.textContent`; forzare inglese in modo isolato nella prova sicurezza.
- Secondo passaggio di localizzazione in `ui_web/app.js`: completate etichette residue per riepilogo stagioni/episodi, minuti mancanti, link accessibile di sezione, conteggio saga, badge della saga, tipo film e nomi accessibili dei comandi episodio. Aggiunte 9 chiavi IT/EN e ampliate le prove di localizzazione.
- Nuovo lavoro di localizzazione in corso: `ui_web/app.js` aveva ancora testi hardcoded nella pagina di filtro per genere (etichette, ordinamenti, conteggio risultati, stato vuoto e sezione «Da scoprire») e nella scheda episodio (stato, numero episodio e pulsante visto/non visto). Sono stati sostituiti con chiavi `web.*` e aggiunte 16 traduzioni IT/EN; aggiunta prova mirata in `prove/prove_lingua.py`.
- Run `49799838750` sul commit `536ece367258380391c96cc85f93591be601f9e2`, ROSSA per due problemi indipendenti: `prove_sicurezza_ui_web.py` confrontava un messaggio solo italiano mentre il runner Windows usa la lingua inglese; `foto_web.py` eseguiva `--dump-dom` senza attesa esplicita del completamento delle chiamate asincrone, perciò l'audit non vedeva i testi della pagina Impostazioni nel DOM. Il motivo temporale è un'ipotesi: gli screenshot delle pagine Impostazioni sono stati creati, mentre il comando separato `--dump-dom` non attendeva esplicitamente la fine del caricamento. Cataloghi, prove lingua, suite e controlli Tailscale/generi erano verdi.
- Correzione in corso: l'asserzione sicurezza confronta `lingua.t("server.solo_pc")`, verificando la traduzione attiva; l'audit DOM aggiunge un'attesa headless esplicita di 20 secondi prima di controllare il markup renderizzato.
- Run rossa analizzata: `49788260192`, commit testato `fe29cad3d6abd9ac7f6fe20a1fcb8e05d656c1bb`.
- Causa: due asserzioni obsolete in `prove/prove_accessibilita_web.py` non riconoscevano le etichette accessibili localizzate. Il codice applicativo usa già `web.episode_open_details` e `web.cast`; nessuna regressione funzionale dimostrata.
- Correzione: aggiornate le asserzioni per verificare le nuove stringhe localizzabili, mantenendo i controlli su tastiera, carosello condiviso e descrizione accessibile.
- File modificato: `prove/prove_accessibilita_web.py`.

## Documentazione aggiornata in questo commit
- Creato `docs/ISTRUZIONI_AUTONOME.md` con regole consolidate e ordine lavori.
- Aggiornato `docs/STATO_LAVORI_CHATGPT.md` come registro operativo e fonte di ripresa.
- Creato `docs/REVISIONE_PER_CLAUDE.md` con riepilogo, problemi e DUBBI.

## CI e prove
- Run `49817995190` (commit `61c8ab50ee04c8ce20486472b8e3dc82b97d6190`) e `49818218070` (commit `80d470330b47b86c1d482c21eb895d8d09737ca5`) ancora in esecuzione oltre 25 minuti all'ultimo controllo: entrambe classificate **CI BLOCCATA**. Non attendere né dichiarare verde; la nuova run `49818831215` verifica il commit successivo.
- Run `49817481742` sul commit `06ddd82ee164b561a42359c4345c4bf0ebde1637`: ancora `in_progress` oltre 25 minuti al controllo; classificata **CI BLOCCATA** secondo le istruzioni. Nessun esito verde dichiarato. Le correzioni successive sono su commit discendenti e dovranno essere testate da una nuova run.
- Run `49817481742` sul commit `06ddd82ee164b561a42359c4345c4bf0ebde1637`: in esecuzione all'ultimo controllo; non dichiarare esito finché non termina.
- Run `49816955787` ROSSA per un solo difetto nel test di localizzazione: il controllo cercava esclusivamente `t("web.see_all_titles_for"` e non accettava `tr(...)`; fallita anche la prova di esecuzione diretta per la stessa causa. Nessun errore applicativo dimostrato in quel run.
- Run `49815112561` (commit `896f22742f33e67d324a82ea9832a94d850a0edc`) ROSSA. Log: prova sicurezza fallisce perché confrontava `server.solo_pc` anziché la chiave reale `server.action_pc_only`; prova generi fallisce perché cercava la vecchia stringa «Azzera filtri»; `foto_web.py` fallisce perché la pagina Impostazioni resta sullo skeleton e non crea menu/pulsante backup. Artefatto `risultati-prove` ispezionato: gli screenshot web IT/EN mostrano lo skeleton della pagina Impostazioni, confermando che l'attesa CDP non trova i componenti.
- Verifica post-commit precedente: i tre documenti sono stati riletti da GitHub; nessun troncamento rilevato.
- Commit `e86b54828d70ce13996f518dd715d52a10fb57ca`: modificati `prove/prove_accessibilita_web.py` e registro. Rilettura GitHub completata: assert allineati a `web.episode_open_details` e `t("web.cast", "Cast")`.
- Commit `ef1a9c3c64ada2152f389bc96a9b8eb02a0e8caf`: localizzati modale uscite, pagina senza cartella e istruzioni di associazione Wi-Fi; aggiunte 12 chiavi IT/EN e prova dedicata. Verificati da GitHub tutti e 5 i file. Il commit successivo ha localizzato anche la gestione profili e aggiunto le relative chiavi.
- CI Blocco 24: run `49788260192` sul commit `fe29cad3d6abd9ac7f6fe20a1fcb8e05d656c1bb`, ROSSA per due asserzioni statiche obsolete in `prove/prove_accessibilita_web.py`; corrette in `e86b54828d70ce13996f518dd715d52a10fb57ca`.
- Run `49799038534` sul commit `e86b54828d70ce13996f518dd715d52a10fb57ca`, ROSSA: cataloghi, prove lingua, suite unitaria e controlli sicurezza/Tailscale/generi verdi; fallisce l'audit Edge `foto_web.py` perché non trova nel dump DOM di `#/impostazioni/generale` tutte le 9 stringhe attese IT. Ipotesi da verificare: pagina non renderizzata nel dump DOM; non appare un problema di singole traduzioni.
- Run `49799413847` sul commit `ef1a9c3c64ada2152f389bc96a9b8eb02a0e8caf` e run `49799563485` sul commit `0db73880f65ab6bc1c9464c1d62ed0584c2e6a07`: entrambe in esecuzione all'ultimo controllo; non attendere.
- Nessuna run ancora associata al commit `536ece367258380391c96cc85f93591be601f9e2` al controllo.
- Nessuna dichiarazione di CI verde.

## Aggiornamento finale utente — 16/12/2026
- Beta.6, beta.7, beta.8, beta.9 e beta.10 pubblicate da Claude; hardening corrente `b14ed86d8f7cb7da017697e97dc8bb7aad20f08e` (beta.10: zoom col pizzico disattivato in app Android, web app e player).
- Prossimo numero libero per ChatGPT: beta.11; pubblicazione ChatGPT ammessa solo con blocchi revisionati/ammessi e tutte e sei le prove verdi, ramo `rilascio/1.8.0-beta.N`, release pre-release. Se impossibile, fornire link alla release.
- Correzione schermo intero player PC annullata: già presente in beta.9; non toccare l'eventuale branch `chatgpt/schermo-intero-pc`.
- Audit schermate: controlli toccabili ≥40×32 px; testo ≥12 px; usare `::before` per ampliare hit area senza alterare l'aspetto, quando necessario.
- Regole aggiornate in `docs/ISTRUZIONI_AUTONOME.md`; eccezione esplicita ai divieti di branch rilascio/tag per beta.11+ soltanto secondo procedura; Blocco 24 resta il primo lavoro da chiudere.

## Correzioni prove Blocco 24 — commit `1d75df031cacf85511ac50110f5bb83c4ee5b16b`
- `prove/prove_sicurezza_ui_web.py`: l'errore remoto «solo PC» ora è confrontato con `lingua.t("server.solo_pc")`, evitando l'aspettativa fissa italiana su runner Windows in inglese.
- `prove/foto_web.py`: il dump DOM dell'audit impostazioni attende fino a 20 secondi (`--timeout=20000`) oltre al budget virtuale, per consentire il completamento del rendering asincrono.
- Rilettura GitHub dei due file completata; SHA blob: sicurezza `0cd1635484e96841a39a39d099a5780518b54486`, foto `f4d93b3446727f13d6410bbaf6c51d72a122fdec`.
- CI precedente: run `49799838750` ROSSA. Run `49813806564` sul commit `1d75df031cacf85511ac50110f5bb83c4ee5b16b` è in corso; controllo effettuato dopo oltre 5 minuti di lavoro successivo, non ancora conclusa. Non considerarla verde.

## Aggiornamento finale utente — 16/12/2026, beta.10
- Claude ha pubblicato le beta 6–10; hardening remoto `origin/hardening/stabilita-1.7.x` @ `b14ed86d8f7cb7da017697e97dc8bb7aad20f08e`. La beta.10 disattiva lo zoom col pizzico in app, web app e player.
- Prossimo numero beta disponibile a ChatGPT: **beta.11**.
- Confermato annullamento della correzione schermo intero PC: già inclusa nella beta.9; lasciare intatto `chatgpt/schermo-intero-pc`.
- Restano invariati ordine, divieti, audit touch 40×32 px/testo 12 px e procedura beta: pubblicazione beta.11+ solo con blocchi revisionati/ammessi, sei prove verdi e pre-release.
- Aggiornato `docs/ISTRUZIONI_AUTONOME.md` nei commit `9c715a9f9ffe628e234a721a51c88eb5fa2d6914` e `469f4f6a17ba959b4aaa5d0b1cccc0f307d8bcca`; verificata la regola che mantiene `maximum-scale=1`, `user-scalable=no` e `setSupportZoom(false)`.

## Prossimo passo
Proseguire l'audit dei testi UI residui nel helper `esitoBackup()` e nei messaggi generati dal backend per la pagina `P.attivita`; verificare dove vengono prodotti `v.testo`, `v.dettaglio`, `v.esito` e le voci di attesa, localizzando solo le etichette statiche o i messaggi applicativi noti senza tradurre titoli/percorso/dati utente. Aggiungere prove IT/EN mirate. Il commit `e3a07bd494dbf2ea0166e4d2e9b83d281e84e331` ha localizzato il fallback/origine e il tempo in Attività, i nomi delle sezioni Raccolta/Telefono, il breadcrumb Consigliati e l'avviso di rimozione da Da recuperare; `P.anteprima` e `P.raccolta` erano già basate su chiavi. CI non attesa.
