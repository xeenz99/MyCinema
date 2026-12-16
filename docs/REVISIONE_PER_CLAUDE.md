# Rapporto per Claude — MyCinema

Aggiornato: 16/12/2026

## Stato della consegna
È stato consolidato il documento unico delle regole operative in `docs/ISTRUZIONI_AUTONOME.md`. Il registro operativo è `docs/STATO_LAVORI_CHATGPT.md`. Da ora, a ogni ripresa, ChatGPT deve rileggere prima le istruzioni e poi il registro.

## Riepilogo
- Branch documentale: `chatgpt/blocco-24`.
- HEAD di partenza verificato: `fe29cad3d6abd9ac7f6fe20a1fcb8e05d656c1bb`.
- Commit in preparazione: aggiornamento documentale per istruzioni, stato e rapporto.
- Nessun codice applicativo modificato.
- Nessun workflow, player, Android, versione o NOVITA modificato.
- Nessun merge in hardening, tag o release.
- Nessuna prova applicativa eseguita: modifica solo documentale.
- CI: non verificata in questo passaggio.

## Regole principali raccolte
- Ordine: Blocco 24 → Consigliati (Blocco 24 + hardening) → 32 → 33 → 25–31 → 34 → R1–R7.
- Autonomia completa, nessuna richiesta di conferma; dubbi registrati qui e soluzione prudente.
- Non attendere CI; controllo dopo almeno 5 minuti; run oltre 25 minuti ancora attiva = CI bloccata.
- Prova rossa: correggere sul ramo del blocco e propagare la correzione; dopo 3 tentativi falliti annotare e passare oltre.
- Commit frequenti; aggiornare stato a ogni commit; rileggere da GitHub tutti i file modificati dopo ogni commit.
- Claude è responsabile della revisione esterna, integrazione hardening e rilasci. ChatGPT non fa merge in hardening, tag o release.
- Prossimo numero beta libero beta.9; beta.8 è di Claude; solo blocchi revisionati e ammessi possono entrare in beta.
- Divieti: main/sviluppo/rilascio, workflow, Android fuori dai blocchi 32–33, core/versione.py e NOVITA fuori da rilascio, segreti/PIN/password nel codice.
- A lunedì o fine piano, rapporto finale per ogni ramo con SHA, funzione, file, CI/run ID, problemi e dubbi.

## DUBBI — decisioni prudenti adottate

1. **Branch `chatgpt/consigliati` già creato sulla base sbagliata.** Il ramo esisteva ed era basato su `hardening/stabilita-1.7.x`, mentre la nuova istruzione richiede che derivi da `chatgpt/blocco-24` e includa anche l'hardening attuale. Non usare force-push né sovrascrivere la storia. Ricostruire la combinazione con merge commit controllati o con un branch temporaneo verificabile; poi aggiornare il nome richiesto senza riscrivere la storia pubblicata. Se la piattaforma non consente di spostare il ref in sicurezza, conservare il ramo esistente e documentare il limite, senza fingere che la base sia corretta.
2. **Hardening corrente.** Il precedente registro citava SHA `fc9061a6d631892d76b79224eac1a923fe000b00`, ma non va assunto come attuale. Leggere il ref remoto prima di creare ogni ramo e includere lo SHA effettivo.
3. **CI Blocco 24.** La nuova istruzione impone di proseguire senza aspettarla. Se la CI diventa rossa, la correzione va fatta sul ramo Blocco 24 e poi propagata nei rami derivati; se il ramo Consigliati è già in lavorazione, integrare appena la correzione è disponibile.
4. **Revisione e CI.** «Pronto per revisione» significa che il lavoro assegnato è stato implementato e documentato; non equivale ad approvazione e non autorizza una beta. La beta resta vincolata agli esiti del revisore e alle prove verdi previste.

## Richiesta a Claude
Verificare il documento unico e la ricostruzione della base di `chatgpt/consigliati`. Non integrare nulla in hardening fino alla propria decisione. Nessuna beta o release è richiesta da questo aggiornamento.


## Blocco 24 — audit localizzazione residua (16/12/2026)
- CI `49819361363` sul commit `7ec561ec8358357fc2a235c2566469db9db4837e`: ROSSA nella sola invocazione diretta di `prove_lingua.py`; le asserzioni statiche richiedevano il nome `t(...)`, ma il codice usa correttamente l'alias `tr(...)` per evitare l'ombreggiamento del parametro `t`. Correzione già presente nel commit successivo `1c365f67812a3c3479d08a7f9c97a39fa16b8238`, con le asserzioni che accettano entrambi gli alias.
- Run `49819832562` sul commit `1c365f67812a3c3479d08a7f9c97a39fa16b8238`: ancora in esecuzione oltre 25 minuti al controllo; classificata CI BLOCCATA. Nessun esito verde dichiarato.
- Audit statico indipendente ha individuato etichette italiane residue nella pagina Uscite e nel player: fallback «Riproduzione», avviso PiP, «al cinema», «nuova serie», «stagione N», intestazione vuota «Usciti e non li hai» e conteggio episodi. Corrette nel commit corrente con chiavi IT/EN esistenti e nuova chiave `player.pip_unavailable`; aggiunta prova mirata in `prove/prove_lingua.py`.
- Audit Edge della pagina Impostazioni resta BLOCCATO dopo tre tentativi: gli screenshot mostrano la pagina in stato skeleton; non si ripete un tentativo equivalente né si abbassano i controlli. Si continua con il censimento indipendente delle altre pagine.


## Blocco 24 — localizzazione impostazioni e streaming (16/12/2026)
- Le run `49819832562` (commit `1c365f67812a3c3479d08a7f9c97a39fa16b8238`) e `49820822614` (commit `bbbe53c1735ddaf8976aeea85953334e5530796a`) risultano ancora in esecuzione oltre 25 minuti al controllo: entrambe classificate CI BLOCCATA, nessuna dichiarata verde.
- Audit indipendente di `P.streaming` e `P.impostazioni`: trovati messaggi non localizzati nel dialogo copia indirizzo, fallback nome ntfy, etichetta versione/provenienza aggiornamenti e label cartella/ultimo backup riuscito. Localizzati con chiavi esistenti o 7 nuove chiavi IT/EN; aggiunta prova mirata in `prove/prove_lingua.py`.


## Blocco 24 — privacy ntfy (16/12/2026)
- Run `49821292596` sul commit `90da94ed053706f9c0bddb9ea9be684b3640b807` supera 25 minuti ancora in esecuzione: classificata CI BLOCCATA, come le run `49819832562` e `49820822614`.
- Durante l'audit di `P.impostazioni` è stata localizzata la nota privacy del topic ntfy, prima hardcoded in italiano. Aggiunta chiave `settings.ntfy_privacy_note` in entrambi i cataloghi e prova di regressione.


## Blocco 24 — scheda persona e stati TMDB (16/12/2026)
- Run `49821492894` sul commit `3757abe59008c5ded4e8c5a9ad68789ed6068b01` supera 25 minuti ancora in esecuzione: classificata CI BLOCCATA, come le run `49819832562`, `49820822614` e `49821292596`.
- Localizzate le intestazioni dei gruppi nella scheda persona, gli stati TMDB della scheda titolo e il messaggio generico di errore TMDB. Aggiunte 10 chiavi IT/EN e prova mirata.


## Blocco 24 — Controllo file e accessibilità (16/12/2026)
- Audit delle pagine `P.anteprima`, `P.raccolta` e `P.controllo`: nei primi due template le etichette statiche visibili erano già basate su chiavi IT/EN; nomi, percorsi e motivi mostrati sono dati dinamici del server o della libreria.
- In `P.controllo` localizzati i due nomi accessibili dei pulsanti per singolo file (correzione audio e download sottotitoli) e il breadcrumb «Strumenti», riusando `menu.strumenti` già presente. Aggiunte due chiavi IT/EN e prova mirata.
- Prove non eseguite localmente in questo passaggio; CI non attesa e nessun esito dichiarato.


## Blocco 24 — Attività, Consigliati e Da recuperare (16/12/2026)
- Localizzato il fallback dell'origine e la preposizione temporale nelle righe di attività; i nomi delle sezioni «Raccolta» e «Telefono» ora seguono le chiavi esistenti dei rispettivi moduli. Le descrizioni e gli esiti variabili restano dati dinamici del server.
- Localizzato il breadcrumb della pagina Consigliati usando `menu.scopri` e l'avviso dopo la rimozione di un elemento da «Da recuperare» con la nuova chiave `web.removed_from_list`.
- Aggiunte due chiavi IT/EN (`activity.since`, `web.removed_from_list`) e prova mirata per le tre pagine.
- Prove non eseguite localmente; CI non attesa e nessun esito dichiarato.
