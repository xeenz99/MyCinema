# Pubblicazione di MyCinema

Seguire le [regole prioritarie](../AGENTS.md). Lavorare su `hardening/stabilita-1.7.x` e conservare tutti i tag e le release esistenti.

## Percorso di aggiornamento

| Passaggio | Condizione |
|---|---|
| 1.8.0-beta.11 → 1.8.0-beta.12 | Pubblicare prima la beta.12 con il nuovo confronto numerico. La beta.11 già distribuita non interpreta i tag RC. |
| 1.8.0-beta.12 → 1.8.0-rc.1 | Verificare che la beta.12 sia effettivamente installata sul PC dell’utente. |
| 1.8.0-rc.1 → 1.8.0-rc.9 | Una RC per traguardo. Se ne servono altre, passare alla 1.8.1 senza creare rc.10. |
| 1.9.0-beta.01 → 1.9.0-beta.02 | Numerare le beta della 1.9.0 con due cifre fino a 99. |

Le beta.10 e .11 restano raggiungibili dai rispettivi link anche se compaiono sotto la beta.3. Usare il collegamento diretto alla beta.12. Dalla rc.1 il nuovo prefisso serve a riportare le prove della 1.8.0 sopra le beta.

## Prima della pubblicazione

1. Confermare la versione installata con un riscontro reale sul PC o una conferma dell’utente. Per la prima RC registrare in [REVISIONE_PER_CLAUDE.md](REVISIONE_PER_CLAUDE.md) la riga `- Installazione verificata di 1.8.0-beta.12 sul PC: AAAA-MM-GG` con la data effettiva e descrivere il riscontro. Il workflow controlla questa registrazione e la presenza della release pubblicata. Un’installazione sul runner non vale come conferma.
2. Aggiornare `core/versione.py`, `NOVITA.md` e il registro. Usare una sezione «COSA PROVARE» con PC, Telefono e TV in grassetto e una sezione «Problemi noti». Per Windows la quarta componente è il progressivo numerico per le beta, 65526–65534 per rc.1–9 e 65535 per la stabile.
3. Prima di ogni beta o RC eseguire il backup tramite `core.backup.fai_pre_beta` con `per_pubblicazione=True` su un altro volume. Verificare il manifest e le impronte SHA-256. Se la copia non è integra o manca, fermare la pubblicazione. Non inviare dati personali a GitHub.
4. Controllare le Issues e i workflow. Sul commit della candidata devono essere verdi la suite completa, l’installer, l’APK e le prove di aggiornamento dalla 1.7.3, dalla 1.7.9, dall’ultima stabile, dall’ultima beta e dall’ultima RC se è la prova più recente.
5. Creare solo un nuovo tag sul commit verificato. Il workflow usa gli allegati dello stesso collaudo e pubblica come pre-release. Controllare la pagina, i pacchetti e le note. Inviare l’avviso secondo AGENTS.md e registrare il risultato. Non cambiare i tag esistenti.

## Stabile e ripristino

Per la 1.8.0 stabile verificare almeno 48 ore senza errori, esito positivo dei controlli, ritorno alla versione precedente e note italiane con problemi noti. Comunicare che la versione è pronta e attendere l’esplicito «pubblica» dell’utente. In caso di guasto ripristinare per prima cosa la precedente, conservare la release guasta come pre-release e usare `git revert` per annullare una modifica.

## Vincoli aggiuntivi per la beta.12

Prima del tag completare in tre commit distinti i comandi del player, il conteggio degli episodi mancanti e gli stati delle locandine con storico. Eseguire prove automatiche e ispezionare il risultato grafico su PC e nei formati smartphone. Completare il collaudo UI e installer sullo stesso commit. Non modificare i workflow per questo blocco. Registrare l’esito in [STATO_LAVORI.md](STATO_LAVORI.md), poi riprendere la roadmap sospesa.
