# Piano per la prima beta — MyCinema 1.8.0-beta.1

> Documento storico. Le direttive operative attuali sono in [AGENTS.md](../AGENTS.md).

**Stato del piano:** bozza, non autorizza la pubblicazione.  
**Base stabile:** 1.7.14, tag `v1.7.14`, commit `1dbe03c`.  
**Branch di preparazione:** `chatgpt/1.8-pre`.  
**Responsabile dell'integrazione e del rilascio:** Claude.

## Obiettivo

Preparare una prima beta affidabile di MyCinema 1.8.0. La beta non si considera pronta solo perché la suite automatica è verde: devono essere dimostrati anche i passaggi reali su PC e smartphone, soprattutto backup, profili, ripristino e accesso mobile.

## Criteri e prove richieste

| Criterio | Stato attuale | Evidenza disponibile | Cosa manca per chiuderlo |
|---|---|---|---|
| Problemi P0 risolti | **Verde sulla 1.7.14** | La 1.7.14 è pubblicata; suite Windows, installer, avviatore, Jellyfin e audit dati risultano verdi sul commit `1dbe03c`. | Claude deve confermare che il collaudo reale non faccia emergere regressioni P0. |
| Backup e rollback end-to-end | **Parziale** | Le prove automatiche della base stabile sono verdi. La guida descrive backup iniziale, backup del profilo Collaudo, ripristino selettivo e ritorno versione. | Eseguire davvero backup, ripristino del solo profilo Collaudo e ritorno alla versione precedente su Windows. Verificare che profilo principale e dati non selezionati restino invariati. |
| Suite completa Windows | **Verde sulla 1.7.14** | CI della release `1dbe03c`. | Rieseguire la suite completa sul commit candidato della beta, non riutilizzare il risultato della 1.7.14 come prova della nuova versione. |
| Installer e avviatore | **Verde sulla 1.7.14** | CI della release `1dbe03c`. | Installazione/aggiornamento e avvio verificati sulla build candidata 1.8.0-beta.1. |
| Profili | **In attesa del collaudo reale** | `docs/COLLAUDO_PROFILI_TELEFONO.md`, sezioni 1–4, contiene la procedura. Non è presente in questo documento un verbale che attesti l'esecuzione. | Creare il profilo Collaudo, cambiare preferenze, verificare la separazione, fare backup e ripristinare solo Collaudo; controllare che il profilo principale non cambi. |
| Web app sul telefono | **In attesa del collaudo reale** | La guida, sezioni 5–8, descrive attivazione, Wi-Fi, Tailscale, PIN e revoca dispositivo. Le prove automatiche sulle pagine remote sono state corrette da Claude: `prove/foto_web.py` verifica 24 pagine reali con valori trappola. | Provare da smartphone reale su Wi-Fi e Tailscale; controllare login, consultazione pagine, revoca sessione e assenza di chiavi, PIN e percorsi locali. |
| Nessuna perdita o corruzione dati nota | **Verde per quanto verificato automaticamente sulla 1.7.14** | Suite Windows e audit dati verdi sulla release; correzioni e prove dei blocchi 4–7 revisionate da Claude. | Confermare nel collaudo reale backup/ripristino e integrità dei dati; rieseguire audit sulla candidata. |
| MyCinema Downloader | **Rinviato dopo la beta** | Decisione dell'utente riportata nella roadmap. | Nessun lavoro richiesto per 1.8.0-beta.1. |

## Collaudo reale: documento di riferimento

Seguire `docs/COLLAUDO_PROFILI_TELEFONO.md` nell'ordine indicato. In particolare:

1. Verificare il profilo principale e annotare le preferenze iniziali.
2. Creare il profilo Collaudo e verificare che le preferenze siano separate.
3. Fare un backup con Collaudo attivo e ripristinare esclusivamente quel profilo.
4. Controllare che il profilo principale sia rimasto invariato.
5. Attivare MyCinema sul telefono e provare l'accesso via Wi-Fi.
6. Ripetere l'accesso tramite Tailscale.
7. Verificare PIN, blocco dei tentativi e scollegamento del dispositivo.
8. Se disponibile, provare il ritorno alla versione precedente seguendo la guida e usando un backup verificato.

Per ogni passaggio registrare data, ora, versione, dispositivo/rete, risultato atteso, risultato effettivo ed eventuale errore. Non allegare PIN, password, token o percorsi privati.

**Stato documentale attuale:** la guida descrive le procedure, ma non contiene un verbale di collaudo completato. Fino alla consegna del verbale, profili, mobile e rollback reale restano criteri aperti.

## Lavoro di sviluppo prima della beta

- **Blocco 8 — protagonista nelle miniserie:** revisionato da Claude sul branch `chatgpt/1.8-pre`, prove eseguite e verificate (falliscono se la funzione è rotta). Claude ha aggiunto: esclusione di comparsate non accreditate e spezzoni d'archivio, ruoli di voce come «(voce)», ricerca senza le chiamate extra alle schede delle serie.
- **Blocco 10 — proposte di hardening web:** decise da Claude. Prima della beta solo il messaggio chiaro quando un segnaposto non è più valido (pagina del telefono aperta da prima di un riavvio del PC). Percorsi con spazi e cookie Secure/HTTPS dopo la beta.

## Gate prima della pubblicazione

La beta può essere proposta a Claude soltanto quando:

- il collaudo reale PC/smartphone è stato eseguito e il suo esito è documentato;
- i problemi emersi sono stati risolti o accettati esplicitamente da Claude;
- Claude ha revisionato e deciso cosa integrare dal branch di preparazione;
- la suite completa Windows, installer, avviatore, Jellyfin e audit dati sono verdi sul commit candidato;
- l'utente ha autorizzato esplicitamente la pubblicazione.

Questo documento è un piano di lavoro: non crea tag, release, merge o autorizzazioni.
