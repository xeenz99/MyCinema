# MyCinema · roadmap in attesa del nuovo audit

La pianificazione precedente, con le priorità e gli avanzamenti storici, è conservata nell’[archivio](docs/archivio/ROADMAP-fino-a-beta13.md). La [pianificazione condivisa e la lista di riserva](docs/ROADMAP_CONDIVISA.md) restano consultabili come storico.

## Completato

- [1.8.0-beta.13](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.13) pubblicata dopo il collaudo completo. Consegna del Blocco 24, correzione del controllo aggiornamenti e sfumatura nelle schede su PC e telefono.

## In sviluppo prima della beta.14

- **P1 — Identificazione TMDB e protezione della libreria.** Riconoscimento con titoli esatti e alternativi, anno, tipo e verifica della numerazione. Scelta permanente per ID da PC, con ricerca per titolo, anno o ID. Anteprima di file e cartelle, conferma separata, controllo dei conflitti e registro di recupero. Conservare cronologia, preferiti, episodi mancanti, posizioni Jellyfin e preferenze di pulizia. Richiedere la pubblicazione soltanto dopo le prove mirate e il collaudo integrale.

## Prossimo passo

- Nuovo audit sul programma funzionante. La nuova roadmap dovrà basarsi sui risultati verificati, includere la valutazione di AI Doctor Developer Edition e ricevere l’approvazione dell’utente prima dello sviluppo.
- Seguire [lo stato dei lavori](docs/STATO_LAVORI.md) e le [regole operative](AGENTS.md). Nessuna RC avviata.

## Regione dei contenuti — proposta P5 approvata dall’utente (16/12/2026)

Da includere nella nuova roadmap, senza avviare lo sviluppo prima dell’audit e dell’approvazione complessiva. Selettore della regione esclusivamente nella pagina Calendario/Uscite, ben visibile accanto ai filtri, senza duplicarlo nelle Impostazioni. Scelta tra globale e paesi supportati, preferenza persistente dopo riavvio e indipendente da lingua dell’interfaccia e dei contenuti. Obiettivo: uscite e consigli di film popolari pertinenti alla regione scelta. Verificare preventivamente le API TMDB, distinguendo disponibilità/date regionali da effettiva popolarità regionale: non presentare una classifica globale filtrata come popolarità locale se i dati non lo consentono. Prevedere fallback dichiarato, prove di cambio regione e persistenza, PC e telefono. Priorità P5, versione da definire dopo audit.
