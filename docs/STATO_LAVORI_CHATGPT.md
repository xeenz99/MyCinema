# Stato lavori ChatGPT — MyCinema

Ultimo aggiornamento: 2026-12-16

## Fonte delle regole
- Regole operative uniche: `docs/ISTRUZIONI_AUTONOME.md`. A ogni «continua» rileggere prima quel file e poi questo registro.
- Rapporto e dubbi per Claude: `docs/REVISIONE_PER_CLAUDE.md`.

## Branch e commit
- Branch attivo per l'ordine dei lavori: `chatgpt/blocco-24`.
- HEAD aggiornato: `e101c523398c2b5a41b55e4786a4341327dbf2e5` (commit documentale; genitore `fe29cad3d6abd9ac7f6fe20a1fcb8e05d656c1bb`).
- Branch `chatgpt/consigliati` esiste già ma era stato creato sulla base hardening prima della correzione delle istruzioni. Non spostarlo con force-push; va ricostruita in sicurezza la storia affinché includa Blocco 24 e hardening attuale, come richiesto. Vedi DUBBI nel rapporto Claude.
- Hardening attuale da includere nei rami di lavoro: `origin/hardening/stabilita-1.7.x`; SHA da riverificare prima della prossima integrazione.
- Il contenuto esistente di questo registro riportava in precedenza un SHA hardening `fc9061a6d631892d76b79224eac1a923fe000b00`; non considerarlo attuale senza nuova verifica.
- Non è stato eseguito alcun merge in hardening, né tag o release.

## Ordine vincolante
1. Blocco 24 — localizzazione completa, in corso.
2. `chatgpt/consigliati` — derivato da Blocco 24 e con hardening attuale unito.
3. Blocco 32 — Continua fuori casa.
4. Blocco 33 — Modalità download.
5. Blocchi 25–31.
6. Blocco 34 — preparazione 1.8.0 stabile.
7. Riserva R1–R7 solo dopo Blocco 34 e fuori dalla 1.8.0.

## Blocco 24 — punto noto
- Il registro precedente documenta selettore lingua, cataloghi IT/EN, molte localizzazioni web/server/player/PWA/notifiche e prove dedicate.
- Restano da verificare i punti finali dell'audit localizzazione e la CI; non dichiarare il blocco completato finché il controllo finale non è documentato.
- Continuare il lavoro senza aspettare la CI. Se rossa, correggere sul ramo Blocco 24, riportare le correzioni nei rami successivi.

## Consigliati per sezione
- Specifica utente: fila «Consigliati per te» sotto la griglia di Serie TV, Anime e Film; titoli non in libreria; recommendations + similar TMDB; peso maggiore per visti/in corso/voto alto; esclusioni da libreria, Da recuperare e titoli visti non più presenti sul PC; filtri di sezione rigorosi; massimo 20; ranking per frequenza e voto; cache server 6 ore; caricamento dopo la griglia; card esistenti e dettaglio TMDB con «Da recuperare»; motivazione «Perché hai X»; test TMDB finti; traduzioni IT/EN; nessuna pagina nuova.
- Riutilizzare `core/media.py`, `core/tmdb.py`, pagina «Consigliati» e `cardTitolo` esistenti.
- Vietato modificare player, `android/`, workflow, `core/versione.py`, `NOVITA.md`.
- Non è ancora stato completato codice di questa funzione. Il ramo va riallineato alla base richiesta in modo controllato prima di iniziare le modifiche.

## Documentazione aggiornata in questo commit
- Creato `docs/ISTRUZIONI_AUTONOME.md` con regole consolidate e ordine lavori.
- Aggiornato `docs/STATO_LAVORI_CHATGPT.md` come registro operativo e fonte di ripresa.
- Creato `docs/REVISIONE_PER_CLAUDE.md` con riepilogo, problemi e DUBBI.

## CI e prove
- Verifica post-commit: i tre file sono stati riletti da GitHub; lunghezze e intestazioni/finali controllate, nessun troncamento rilevato. Nessuna nuova prova applicativa eseguita da questo commit documentale.
- Nessuna nuova run CI avviata o verificata da questo commit.
- CI del Blocco 24: stato da riverificare tramite GitHub; non attendere per proseguire con lavoro indipendente.
- Nessuna dichiarazione di CI verde.

## Prossimo passo
Riprendere il Blocco 24 dal primo punto non completato, senza aspettare la CI. Preparare parallelamente la ricostruzione sicura del ramo Consigliati, senza force-push e senza merge in hardening.
