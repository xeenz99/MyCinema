# Storico della lavorazione della beta.13

# Stato dei lavori · 16 dicembre 2026

## Consegna corrente · Blocco 24

| Campo | Stato |
|---|---|
| Versioni | Candidata 1.8.0-beta.13. Ultima pubblicata [1.8.0-beta.12](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.12). |
| Ramo e candidata | hardening/stabilita-1.7.x · [b01c128](https://github.com/xeenz99/MyCinema/commit/b01c128). I commit documentali successivi non cambiano la candidata. |
| Avanzamento | 2 fasi su 4 (50%). Integrazione e verifiche mirate completate. Restano collaudo completo e pubblicazione verificata. |
| Superato in locale | 60 prove mirate e 7 prove Generi. Cambio lingua e player in Edge. 58 misure responsive e 18 combinazioni delle schede con sfondo progressivo. Backup pre-beta di 46 file verificato. Undici prove locali sulla correzione dei profili e sui percorsi correlati superate. |
| GitHub | [Primo collaudo](https://github.com/xeenz99/MyCinema/actions/runs/49905803488) e [secondo collaudo](https://github.com/xeenz99/MyCinema/actions/runs/49908458150) falliti nei controlli Windows. Correzioni incluse in a4a2cb6. [Terzo collaudo](https://github.com/xeenz99/MyCinema/actions/runs/49910704948) fallito in preparazione di una prova sui profili. [Collaudo di e487530](https://github.com/xeenz99/MyCinema/actions/runs/49913024742) fallito in avvio della prova DevTools. Correzione verificata in Edge locale. [Nuova suite](https://github.com/xeenz99/MyCinema/actions/runs/49915585443) in corso. |
| File | core/lingua.py, core/aggiornamenti.py, core/ui_web*.py, ui_web, installer/MyCinema.iss, Android, prove pertinenti e NOVITA.md. |
| Problemi aperti | Il collaudo completo deve confermare le correzioni. Apparecchi fisici non verificati. Le schermate classiche di emergenza e i messaggi di programmi esterni possono mostrare testo italiano. |
| Prossimo passo | Attendere il collaudo 49915585443 di b01c128. Verificare l’esito sul riferimento esatto e le Issue. Solo se verdi inviare il tag v1.8.0-beta.13 e verificare la pre-release, installer e APK. |
| Modello | Sol Medium. Sol High solo se emerge una regressione complessa. |


[Beta.12](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.12) pubblicata come versione di prova alle 21:55 ora italiana dal commit bbcac40. È stato ripetuto l’intero [collaudo](https://github.com/xeenz99/MyCinema/actions/runs/49898176324) dopo le tre correzioni. [Pubblicazione](https://github.com/xeenz99/MyCinema/actions/runs/49902623712) verificata con installer e APK. Notifica accettata da ntfy.

- Backup di 46 file verificato con SHA-256 su un altro volume. Nessuna segnalazione aperta al controllo prima del tag.
- Controlli Windows, interfaccia, installer e Android superati. Aggiornamento dalla 1.7.3 con installazione tradizionale e dalla 1.7.9, 1.7.14 e beta.11. Per le ultime tre è stato avviato anche l’eseguibile precedente in un ambiente isolato.
- Workflow invariati durante le tre correzioni. Le modifiche successive alla candidata sono escluse dai pacchetti.

| Priorità | Intervento | Verifica eseguita |
|---|---|---|
| P1 | Freccia e X del player | Riduci, riapri e chiudi con mouse e tocco. Confronta misure e posizioni su PC e telefono. |
| P1 | Conteggio degli episodi | Dexter con 84 assenti. Escludi visti, doppioni, episodi futuri e file disponibili. |
| P1 | Stati e storico | Sakamoto Days con disponibilità parziale, completa e assente. Controlla che restino le visioni. |

La prova usa dati sintetici e schermate del browser. Lo screenshot originale di Sakamoto Days non era allegato al messaggio. La fase successiva è il Blocco 24. La pulizia di DeviceDesk resta sospesa.

## Verifiche locali della candidata aggiornata

- `1e41cbd` — Freccia e X da 48 × 48 px, allineate a 8 px di distanza. Provati riduzione, ritorno dal mini-player e chiusura.
- `e9eaee1` — Dexter con 96 episodi, 84 mancanti e 12 presenti non visti. Doppioni, episodi futuri e puntate già viste sono esclusi dal badge.
- `d1489c7` — Sakamoto Days con 9 su 22 e 22 su 22 visti, anche senza file. Senza totale noto non si presume il completamento.

Chrome con Playwright, dati locali simulati e chiamate di rete intercettate. Le prove di geometria verificano che le etichette non si sovrappongano. Le schermate rappresentano il layout del browser, senza collaudo fisico del telefono.

| Dimensioni | Comandi | Locandine |
|---|---|---|
| 1366 × 768 | [Player](verifiche-beta12/barra-pc.png) | [Stati](verifiche-beta12/locandine-pc.png) |
| 390 × 844 | [Player](verifiche-beta12/barra-telefono.png) | [Stati](verifiche-beta12/locandine-telefono.png) |
| 844 × 390 | [Player](verifiche-beta12/barra-orizzontale.png) | [Stati](verifiche-beta12/locandine-orizzontale.png) |
| 320 × 640 | [Player](verifiche-beta12/barra-compatto.png) | [Stati](verifiche-beta12/locandine-compatto.png) |

## Blocco 24 · ripresa

La beta.12 e il tag bbcac40 sono verificati. Il ramo di localizzazione termina a b8e9fc0. Il confronto preliminare con l’hardening ha mostrato conflitti nella web app, nel service worker e in alcune prove, oltre a modifiche ai workflow. Si integra per parti, preservando il codice e i controlli della beta.12.

Prima integrazione: motore, cataloghi IT/EN, generi, prime risposte localizzate del server e testi bilingui dell’installer. Verifiche locali di coerenza dei cataloghi e persistenza con impostazioni simulate. I cataloghi sono nel percorso ui_web già compreso nella compilazione Windows. Prossimo passo: integrare selettore lingua, pagine web e service worker, poi completare Windows e Android. Il collaudo dell’installer resta da eseguire. Nessuna RC. Il workflow attuale rifiuta ancora una seconda beta 1.8.0 dopo la beta.12. La regola tecnica va allineata con autorizzazione prima della pubblicazione.

## Candidata beta.13

Integrata la web app di b8e9fc0 recuperando le traduzioni senza rimuovere i comandi e lo storico della beta.12. Verificate 16 rotte in ciascuna lingua in Edge locale. I dialoghi nativi Android hanno risorse IT/EN. Suite locale mirata su cataloghi, interfaccia, generi, accesso remoto e aggiornamenti. L’installer e l’APK devono essere costruiti e collaudati su GitHub.

Controllo aggiornamenti: cache per endpoint con intervallo di cinque minuti, richieste serializzate e sospensione comune dopo il limite. Le prove simulate coprono risposte già disponibili, concorrenza, Retry-After numerico e a data, X-RateLimit-Reset e messaggi IT/EN. La precedente risposta valida resta in memoria.

Lo sblocco autorizzato nel workflow ammette solo beta.13 oltre alla beta.12. Rimangono obbligatori esito del commit, Issue, note e pacchetti. Il nuovo audit segue soltanto dopo la pubblicazione.

Il primo collaudo di a469607 ha superato installer, APK e aggiornamenti. Due prove Windows non erano allineate alla localizzazione del messaggio di arresto dell’installer e all’intervallo della cache. Le prove ora verificano entrambe le traduzioni dell’installer e il rinnovo della cache a intervallo scaduto.

Correzione grafica aggiunta alla candidata: i livelli di sfondo su PC e telefono seguono l’altezza effettiva della testata e sfumano al margine inferiore. Verificate schede film, serie e anime a 390 e 412 px in due lingue, con generi su più righe, descrizioni lunghe e fino a 14 stagioni. La geometria e la sfumatura sono verificate anche a 1366 px.

Nel secondo collaudo la prova Generi partiva prima del caricamento della lingua. È stata messa dopo l’inizializzazione del catalogo. Edge locale ha poi superato il controllo del collegamento e dell’etichetta accessibile e tutte le 58 misure previste a 390 e 412 px. Questi esiti sono locali. La pubblicazione richiede ancora il nuovo collaudo integrale di GitHub.

Nel terzo collaudo la cartella temporanea dei profili era già stata creata quando la prova tentava di crearla. La prova ora espone LOCALAPPDATA solo dopo aver preparato le impostazioni simulate. Le asserzioni di isolamento restano invariate.

Su e487530 Edge ha creato DevToolsActivePort prima di renderlo leggibile e Windows ha negato l’apertura. La prova attende una porta valida entro lo stesso limite di 30 secondi. Il controllo locale del menu, dei pannelli, del backup e della navigazione delle Impostazioni è passato.
