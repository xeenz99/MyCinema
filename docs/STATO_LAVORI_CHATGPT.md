# Stato lavori ChatGPT — MyCinema

Ultimo aggiornamento: 2026-12-16

## Fonte delle regole
- Regole operative uniche: `docs/ISTRUZIONI_AUTONOME.md`. A ogni «continua» rileggere prima quel file e poi questo registro.
- Rapporto e dubbi per Claude: `docs/REVISIONE_PER_CLAUDE.md`.

## Branch e commit
- Branch attivo per l'ordine dei lavori: `chatgpt/blocco-24`.
- HEAD aggiornato: `0db73880f65ab6bc1c9464c1d62ed0584c2e6a07` (localizzazione profili; genitore `ef1a9c3c64ada2152f389bc96a9b8eb02a0e8caf`).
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

## Blocco 24 — correzione CI
- Run rossa analizzata: `49788260192`, commit testato `fe29cad3d6abd9ac7f6fe20a1fcb8e05d656c1bb`.
- Causa: due asserzioni obsolete in `prove/prove_accessibilita_web.py` non riconoscevano le etichette accessibili localizzate. Il codice applicativo usa già `web.episode_open_details` e `web.cast`; nessuna regressione funzionale dimostrata.
- Correzione: aggiornate le asserzioni per verificare le nuove stringhe localizzabili, mantenendo i controlli su tastiera, carosello condiviso e descrizione accessibile.
- File modificato: `prove/prove_accessibilita_web.py`.

## Documentazione aggiornata in questo commit
- Creato `docs/ISTRUZIONI_AUTONOME.md` con regole consolidate e ordine lavori.
- Aggiornato `docs/STATO_LAVORI_CHATGPT.md` come registro operativo e fonte di ripresa.
- Creato `docs/REVISIONE_PER_CLAUDE.md` con riepilogo, problemi e DUBBI.

## CI e prove
- Verifica post-commit precedente: i tre documenti sono stati riletti da GitHub; nessun troncamento rilevato.
- Commit `e86b54828d70ce13996f518dd715d52a10fb57ca`: modificati `prove/prove_accessibilita_web.py` e registro. Rilettura GitHub completata: assert allineati a `web.episode_open_details` e `t("web.cast", "Cast")`.
- Commit `ef1a9c3c64ada2152f389bc96a9b8eb02a0e8caf`: localizzati modale uscite, pagina senza cartella e istruzioni di associazione Wi-Fi; aggiunte 12 chiavi IT/EN e prova dedicata. Verificati da GitHub tutti e 5 i file. Il commit successivo ha localizzato anche la gestione profili e aggiunto le relative chiavi.
- Nessuna nuova run CI avviata o verificata da questo commit.
- CI Blocco 24: run `49788260192` sul commit `fe29cad3d6abd9ac7f6fe20a1fcb8e05d656c1bb`, conclusa ROSSA. Log: 548 test, 2 failure entrambe in `prove/prove_accessibilita_web.py`; asserzioni statiche non aggiornate al markup localizzato in `ui_web/app.js` (`episode_open_details` e `t("web.cast", "Cast")`). Le prove di localizzazione cataloghi e invocazione diretta erano verdi. Correzione mirata delle due asserzioni in questo commit; CI sul nuovo SHA da controllare dopo lavoro successivo.
- Nessuna dichiarazione di CI verde.

## Prossimo passo
Verificare il test aggiunto per le nuove stringhe dei profili; proseguire l'audit dei testi residui, in particolare Uscite e impostazioni. Indagare l'audit DOM `foto_web.py` (run 49799038534) e controllare le run 49799413847/49799563485 al prossimo punto utile. Non attendere la CI.
