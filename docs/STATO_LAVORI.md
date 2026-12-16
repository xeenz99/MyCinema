# Stato dei lavori · 17/12/2026

| Campo | Stato |
|---|---|
| Versione corrente e ultima pubblicata | [1.8.0-beta.13](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.13), pubblicata alle 23:20 ora italiana. Nessuna RC. |
| Ramo e ultimo commit applicativo | hardening/stabilita-1.7.x · [b01c128](https://github.com/xeenz99/MyCinema/commit/b01c128b3c6c5905ddaf830eeba5c5d83550b2d3). I commit successivi sono documentali. |
| Blocco corrente | Su richiesta utente, completare ottimizzazione CI prima delle correzioni beta.14. Player P1: analisi iniziata, nessuna modifica applicativa pubblicata. |
| Completato | Localizzazione italiana e inglese delle superfici principali e dell’installer. Correzione del limite GitHub e gestione condivisa della sfumatura nelle schede. |
| Prove | [Suite completa verde](https://github.com/xeenz99/MyCinema/actions/runs/49915585443) su Windows, Edge, installer, APK e aggiornamenti da 1.7.3, 1.7.9, 1.7.14 e beta.12. [Pubblicazione](https://github.com/xeenz99/MyCinema/actions/runs/49919422854) verificata. In locale: cambio lingua e player in Edge, 58 misure responsive e 18 configurazioni di film, serie e anime a 1366, 390 e 412 px. |
| File interessati | core/lingua.py, core/aggiornamenti.py, core/ui_web*.py, ui_web, installer/MyCinema.iss, Android, prove e note. |
| Problemi aperti | Utente conferma persistenza lingua dopo riavvio. In inglese restano testi italiani in attività, controllo file e hero Home; caricamenti da verificare. Screenshot mostrano sfumatura assente dopo cambio lingua: causa non ancora verificata. Telefono e TV fisici da provare. |
| Prossimo passo esatto | Run 49933939520 della PR #5 verde in 5m53s. Verificare esito della sonda negativa `31939e2` sul ramo `chatgpt/verifica-fallimento-ci` (atteso web 390 rosso e workflow rosso, artefatti conservati); poi ripristinare il file sul solo ramo sonda, verificare copertura/tempi a parità di prove e integrare secondo AGENTS.md con collaudo completo. Poi P1 player: indice Jellyfin, errori di lookup e sessioni, con prove di regressione; poi lingua/grafica e audit. |
| Modello consigliato | Sol High per l’audit. Astra High per la revisione di sicurezza e protezione dati. |

[Storico delle prove, delle correzioni e dei tentativi](archivio/STATO-LAVORI-fino-a-beta13.md).

## Segnalazioni beta.13 e prossima consegna

- Localizzare registro, titoli e avanzamento dei lavori, esiti, fasi di lettura libreria e player, motivo hero; preservare nomi dei file e logica interna dei lavori pesanti. Sorgenti individuate: core/ui_web_pagine.py, core/ui_web.py, core/attivita.py, ui_web/app.js, ui/pagine_media.py, MyCinema.py.
- Riprodurre perdita dello sfondo al cambio lingua e correggere senza modificare la persistenza già verificata.
- Note beta.14: seguire nuova regola AGENTS.md con passaggi, risultati attesi e priorità.
- PR #5: primo run 49917613199 fallito su chiusura WebView2, 58 misure responsive verdi; retry del solo job web avviato. Nessuna integrazione effettuata.

## Collaudo manuale beta.13 — aggiornamento utente

- Punto 1: preferenza lingua persistente dopo riavvio; traduzioni dinamiche incomplete e sfumatura persa al cambio lingua.
- Punto 2 (rettifica utente): PC → Android e PC → web app cambiano lingua correttamente; Android → PC e web app → PC non si aggiornano, come confermato dall’utente. Android → web app funziona; web app → Android non si aggiorna, come confermato dall’utente. Collaudo manuale delle sei direzioni completato: tre funzionanti e tre con anomalie. La causa resta da accertare; verificare propagazione in tutte le direzioni senza riavvio. Richiesta sincronizzazione bidirezionale fra PC, web app e Android, anche con interfacce aperte, senza perdere stato grafico. Causa da accertare.
- Punto 3: generi/calendario superato dall’utente.
- Punto 4: controllo aggiornamenti superato dall’utente.
- Punto 5: episodio guardato sulla TV prima dell’aggiornamento; sul telefono ripresa dall’episodio precedente. P1 da investigare, distinguere cache, stato Jellyfin, profilo/account e migrazione; non modificare cronologia reale durante le prove. Verificare anche posizione e ripresa tra dispositivi prima/dopo aggiornamento. Causa non confermata.

- Ulteriore anomalia durante il collaudo lingua: dopo le prove fra dispositivi, selezionando italiano dal PC l’interfaccia rimane inglese. Verificare ripetizione IT→EN→IT, persistenza effettiva lato server e aggiornamento dei client; causa non confermata.

- Esito aggiuntivo del collaudo: dopo il mancato ritorno all’italiano, il riavvio ripristina la lingua corretta sia sul PC sia nell’app Android. La persistenza risulta funzionante in questi casi; indagare aggiornamento del catalogo e rendering dei client già aperti, senza assumere la causa né modificare inutilmente la persistenza. Prove richieste: IT→EN→IT ripetuto e propagazione fra tutti i client senza riavvio.

- Precisazione punto 5: selezionando manualmente l’episodio successivo (quello visto sulla TV) da Continua a guardare sul telefono, la riproduzione riparte dal punto corretto. Nessuna perdita di progresso osservata; anomalia confermata nella scelta automatica dell’episodio. Verificare cache, ordinamento e aggiornamento della cronologia Jellyfin tra dispositivi e dopo aggiornamento; non presumere la causa. Rivalutare priorità dopo diagnosi.

- 17/12/2026, collaudo Android player: ripresa video con attesa percepita di circa 10 secondi (P3, misurare avvio diretto/transcodifica, recupero posizione e primo fotogramma). Successiva interruzione con messaggio «Il video non è più disponibile o la sessione è scaduta», PC riferito acceso e connesso (P1). Screenshot mostra overlay del player sopra ChatGPT, presumibile Picture-in-Picture, con rotella sovrapposta al messaggio di errore e pulsante Riprova (P2 grafica, P1 continuità in background). Speed test PC 1,2 Gbps download, 670 Mbps upload, 14 ms a riposo e sotto carico: non dimostra lo stato del collegamento del telefono. Investigare log anonimizzati, ciclo vita sessione/proxy HLS, transcodifica, sospensione Android, passaggi foreground/background/PiP, recupero posizione e retry senza perdita di progresso. Non presumere causa né disabilitare controlli di sicurezza o scadenze. Aggiungere prove mirate e manuali prima di beta.14.

- Esito retry player Android: l’utente conferma che premendo Riprova la riproduzione è ripartita regolarmente. Continuità dello streaming ancora da diagnosticare; recupero manuale funzionante in questo caso. Valutare riconnessione automatica limitata e sicura per errori transitori, senza perdere posizione, aggirare autenticazione/scadenze o creare loop; mantenere retry manuale per errori persistenti. La causa dell’interruzione non è ancora confermata.

- Ricaduta player Android dopo pochi secondi dal retry riuscito: Death Note S01E33, messaggio «Questo episodio non è ancora disponibile su Jellyfin». Screenshot in modalità orizzontale: messaggio, spinner, Riprova e comandi ±10s sovrapposti; Salta sigla e barra in caricamento ancora visibili durante errore. P1 continuità streaming, P2 stati grafici mutuamente esclusivi. Indagare distinguendo indisponibilità effettiva del media da errore transitorio API/sessione; testare retry seguito da riproduzione prolungata, cambio foreground/PiP e sovrapposizioni in orizzontale. Nessuna causa ancora confermata.

- Lo stesso episodio Death Note S01E33 mostra indisponibilità anche nel player MyCinema su PC, con spinner sovrapposto a Riprova. Problema non esclusivo Android/PiP; indagare prioritariamente backend condiviso, identificazione episodio, disponibilità file e API/sessioni Jellyfin. Confrontare riproduzione diretta nell’interfaccia originale Jellyfin sul PC; esito ancora sconosciuto. P1, nessuna causa confermata.

- Escalation collaudo 17/12: l’utente riferisce che al momento nessun episodio si avvia in MyCinema, non solo Death Note S01E33. P1 bloccante per la prossima beta. Prima di riavviare, confrontare con Jellyfin originale sul PC e raccogliere log anonimizzati; esito del confronto ancora sconosciuto. Indagare disponibilità API, autenticazione, servizi, accesso ai media e sessioni condivise. Non assumere la causa.

- Esito successivo: il riavvio del solo MyCinema ha ripristinato la riproduzione secondo l’utente; Jellyfin non è stato riavviato. Il confronto con Jellyfin originale durante il guasto non è stato eseguito. P1 ancora aperto: indagare stato interno persistente, cache, API, sessioni e rilascio risorse; verificare recupero senza riavvio e riproduzione prolungata. Causa non confermata. Priorità alla diagnosi del player prima delle traduzioni.

- Collaudo positivo: l’utente conferma ripresa della posizione di visione TV → telefono e telefono → TV praticamente immediata e molto precisa (valutazione manuale, non misura strumentale). Preservare il meccanismo di sincronizzazione della posizione; restano aperte la precedente selezione dell’episodio errato e la stabilità del player. Aggiungere una prova di regressione bidirezionale.

- Collaudo punto 2 Android: finestra cambio indirizzo tradotta in inglese (screenshot); italiano da verificare. Menu Altro: intestazioni GUARDA e STRUMENTI rimaste italiane, prima fila parzialmente tagliata nella schermata osservata (verificare scorrimento e altezza). Utente chiede migliore collocazione del comando PC address: proposta spostarlo in Impostazioni → Connessione al server, conservando accesso al cambio indirizzo anche in caso di server irraggiungibile. P2 traduzioni/layout, P4 collocazione. Verificare anche menu web app; nessuna correzione ancora applicata.

## Ottimizzazione CI — 17/12/2026

- Su richiesta utente, anticipata rispetto alle correzioni player. PR #5, commit `bfdf18972f5c450e475776d2c4466af97ba9bba5`, [run #1060 completato](https://github.com/xeenz99/MyCinema/actions/runs/49933939520). Catture, DOM e finestra reale separati da misure 390 e 412; rapporto unico ricomposto con verifica completezza. Modalità manuale preesistente conservata. Nessun codice prodotto modificato. Baseline beta.13 17m08s; primo run parallelo fallito 9m36s, retry web verde 11m16s. Run #1060 verde (7 job riusciti: piano, giro, Windows, web 390, web 412, web schermate, risultati; Android e installer saltati). Sei artefatti disponibili, inclusi cinque parziali e quello aggregato. Durata 5m53s confermata dalla schermata GitHub fornita dall’utente: −11m15s (−65,7%) rispetto ai 17m08s della baseline, ma confronto non omogeneo perché installer/APK esclusi. Il risultato non dimostra ancora il dimezzamento della suite completa. Testare failure gate prima dell’integrazione e confrontare durata e copertura a parità di controlli.
- Vincolo scoperto: `.github/workflows/pubblica-beta.yml` ammette beta.12 e beta.13 della 1.8.0, poi solo RC; beta.14 richiederà allineamento esplicitamente autorizzato del gate, senza indebolire i controlli. Non modificato.
- Analisi player preliminare: `_indice_jellyfin` cache globale di 600s, `_id_di` refresh su miss solo dopo 120s; `_resolve` intercetta ogni eccezione e la confonde con media mancante. Causa del guasto reale non provata. Riprendere da qui dopo ottimizzazione CI.

### Consegna a Codex — sospensione temporanea su richiesta utente

- Codex temporaneamente non disponibile. ChatGPT ha verificato esiti e disponibilità degli artefatti via GitHub; la durata proviene dalla schermata utente. Non sono state eseguite nuove prove, modifiche al prodotto o ai workflow, merge o release.
- Alla ripresa, rileggere AGENTS.md e questo documento. Sul ramo sperimentale verificare con un fallimento controllato che il workflow risulti fallito, anche se il job di raccolta termina positivamente; ripristinare il test intenzionale senza riscrivere lo storico. Verificare anche la completezza effettiva dei rapporti aggregati e la conservazione dei controlli, non soltanto la presenza degli artefatti. Non indebolire i gate.
- Procedere all'integrazione secondo il regolamento soltanto dopo le verifiche richieste; collaudare la suite completa con Windows, Edge, Android/APK, installer e aggiornamenti/rollback, confrontando i tempi a parità di copertura. Nessun nuovo intervento sul prodotto prima di chiudere questo blocco. Poi riprendere P1 player, lingua/grafica e audit secondo le priorità sopra. Ultima release resta beta.13; beta.14 non pubblicata.

### Ripresa temporanea ChatGPT — verifica negativa CI

- Su richiesta dell'utente, durante l'indisponibilità di Codex, creato ramo isolato `chatgpt/verifica-fallimento-ci` dalla candidata PR #5 `bfdf189`. Commit [31939e2](https://github.com/xeenz99/MyCinema/commit/31939e2ff7b2d6b2c39a9f87f5a112897855f9f6) modifica soltanto `prove/foto_web.py`, aggiungendo un'uscita intenzionale non zero dopo il rapporto della matrice 390 (`CI_NEGATIVE_PROBE`). Nessuna modifica alla PR #5, al prodotto o ai workflow.
- Atteso: il passo grafico 390 fallisce intenzionalmente; gli artefatti vengono comunque caricati; il passo `Esito` rende rosso il job web 390 e il workflow complessivo, anche se `risultati` riesce. Gli altri job selezionati devono terminare normalmente. Il push è confermato; al primo controllo non era ancora disponibile un run associato. Verificare esito e artefatti sul commit esatto prima di ripristinare `prove/foto_web.py` con un nuovo commit sul solo ramo sonda. Non integrare la sonda e non cancellare il ramo. La verifica negativa non sostituisce il collaudo completo di release.
