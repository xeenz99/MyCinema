# Direttive precedenti · archivio

La fonte attiva è [AGENTS.md](../../AGENTS.md). Consultare questo documento solo per ricostruire decisioni storiche.

# Regole operative di MyCinema

Queste regole sono il riferimento attivo per il repository. Le istruzioni più recenti dell’utente prevalgono. Lo [stato dei lavori](docs/STATO_LAVORI.md) registra il prossimo passo. I piani storici sono elencati nell’[indice delle istruzioni precedenti](docs/ISTRUZIONI_AUTONOME.md).

## Ruoli e ordine di lavoro

- Codex sviluppa, corregge, verifica, documenta e pubblica le beta. Claude svolge una revisione indipendente. ChatGPT coordina e pianifica. L’utente approva la nuova roadmap e autorizza la stabile.
- Prima di riprendere, anche quando l’utente scrive «continua», «V» o «v», esegui il fetch e controlla ramo, commit, versioni pubblicate, Actions, stato dei lavori e ultime revisioni disponibili. Evita di ripetere attività già concluse.
- Completa la beta.12. Poi integra il Blocco 24 da `origin/chatgpt/blocco-24` senza perdere l’hardening. Collauda italiano e inglese su Windows, web, Android, notifiche e installer. Pubblica la prima nuova beta disponibile. Rimanda le RC fino al completamento di questo passaggio.
- Dopo la beta del Blocco 24, archivia roadmap, pianificazione, percentuali e lista di riserva. Conserva codice, dati, documenti, prove, commit e versioni. Non riprendere automaticamente i vecchi blocchi.
- Esegui un audit da zero basato su codice e prove concrete, senza cambiare il prodotto. Copri architettura, stabilità, sicurezza, prestazioni, accessibilità, PC e dispositivi, traduzioni, player, librerie, Jellyfin, TMDB, accesso remoto, automazioni, backup, distribuzione e copertura delle prove. Valuta MyCinema AI Doctor per la 1.9.0, con diagnostica leggera, Ollama opzionale e benchmark su Ryzen 5 3600 e RTX 2070 da 8 GB. Prevedi limiti alle risorse, rapporti anonimizzati, esportazione manuale e autorizzazione prima di creare Issue.
- Proponi una roadmap P0–P6, dai problemi critici alle nuove funzioni. Per ogni voce indica evidenza, soluzione, beneficio, rischio, dipendenze, prove, modello, avanzamento e beta prevista. Distingui cosa serve alla 1.8.0 stabile. Attendi l’approvazione prima di sviluppare le nuove voci.

## Repository, sicurezza e modelli

- Lavora su `hardening/stabilita-1.7.x`. Esegui il fetch prima del push. Evita push diretti su main e interventi sui workflow o sulle regole di rilascio senza autorizzazione. Non forzare il push, non riscrivere la storia e non eliminare rami, tag o release. Usa `git revert` per annullare una modifica pubblicata.
- Proteggi credenziali, token e configurazioni personali. Non esporli nel codice o nei log. Usa dati di prova isolati e non cancellare film, serie o altri dati dell’utente.
- Scrivi in italiano, anche nel codice e nei commenti quando possibile. Mantieni l’italiano come lingua predefinita e completa l’inglese nel Blocco 24.
- Scegli il modello meno costoso adeguato. Luna per documentazione, traduzioni, prove semplici e lavoro ripetitivo. Sol Medium per sviluppo e interfaccia. Sol High per problemi complessi, architettura, integrazioni, prestazioni e pianificazione. Astra High per sicurezza, problemi critici e audit finale. Usa Extra High solo se necessario. Mantieni velocità Standard se disponibile. Se il cambio richiede l’utente, indica il modello consigliato prima del prossimo blocco.

## Sviluppo, prove e resoconti

- Completa il blocco corrente in commit piccoli con messaggi chiari. Raggruppa le correzioni compatibili in un push. In locale esegui solo le prove pertinenti e riusa gli esiti se il codice coperto è invariato. Se il PC limita il collaudo, usa GitHub Actions per Windows, Edge, UI, installer e APK. Distingui gli esiti locali da quelli di GitHub. Non indebolire le prove.
- Durante Actions svolgi il lavoro compatibile ancora utile. Per la sola attesa usa un unico processo del terminale che controlli lo stato ogni 60 secondi. Attendi l’esito senza aggiornamenti intermedi e senza interrogazioni ripetute da parte del modello. Chiudi le attese relative a commit superati.
- Risolvi autonomamente gli impedimenti correggibili. Analizza causa e log e prova fino a tre soluzioni diverse. Se l’errore persiste, annulla con `git revert` la modifica responsabile quando individuata, registra il problema in «Problemi aperti» della roadmap e continua con il lavoro indipendente consentito. Blocca la pubblicazione finché resta un errore irrisolto.
- Registra ogni commit e il suo motivo, ogni modifica ai workflow e ogni beta in [REVISIONE_PER_CLAUDE.md](docs/REVISIONE_PER_CLAUDE.md). Aggiorna [CHANGELOG.md](CHANGELOG.md), roadmap e stato al termine della sessione con prove, correzioni, limiti, pubblicazioni e prossimo passo.
- Dopo le operazioni importanti indica risultato, lavoro in corso, ramo e commit o release pertinenti, impedimenti, modello consigliato e stima della prossima beta o RC comprensiva della pubblicazione. Calcola le percentuali solo da attività verificabili e indica lo stato con 🟢, 🟡, 🔴 o ⚪. Se manca una base per stimare, indica cosa deve essere verificato. Segnala l’inizio e l’esito delle attese con «⏳ IN ATTESA:» e «✅ ATTESA CONCLUSA:». Se serve l’utente usa «👉 SERVE UNA TUA AZIONE:» con passi numerati e link. Altrimenti scrivi «Non devi fare niente: continuo da solo».

## Pubblicazione e ripristino

- Pubblica autonomamente una pre-release per ogni traguardo importante del piano approvato. Accorpa i ritocchi minori. Usa il primo numero disponibile e conserva i tag pubblicati. Dalla 1.9.0 usa `beta.01` fino a `beta.99`. Dopo il Blocco 24, la prima RC richiede la prova dell’installazione della beta.12 sul PC e la relativa voce datata nel registro. L’installazione sul runner non basta. Usa `rc.1` fino a `rc.9`, poi passa alla 1.8.1 se occorrono altre prove.
- Prima del tag controlla le Issue e gli esiti completi sullo stesso commit. Servono suite Windows, UI, installer, APK pertinente, backup e ripristino, aggiornamenti e rollback. Prova gli aggiornamenti dalla 1.7.3, dalla 1.7.9, dall’ultima stabile e dall’ultima versione di prova pubblicata. Deduplica le versioni e verifica avvio e disponibilità del rollback in ambienti isolati. Blocca il tag se manca un pacchetto, un controllo fallisce o c’è un problema grave aperto.
- Prima di ogni beta o RC esegui il backup di pubblicazione su un altro volume con `core.backup.fai_pre_beta` e `per_pubblicazione=True`. Verifica il manifest e le impronte SHA-256. Aggiorna versione, changelog e note italiane prima di pubblicare. Includi novità, «COSA PROVARE» su PC, telefono e TV e problemi noti. Usa i pacchetti dello stesso collaudo. Verifica la pre-release, entrambi gli allegati e le note dopo la pubblicazione.
- La 1.8.0 stabile richiede almeno 48 ore senza errori sulla corrispondente versione di prova, collaudo positivo, rollback verificato, note italiane, revisione indipendente e «pubblica» esplicito dell’utente. In caso di rottura, ripristina per prima cosa la versione precedente. Conserva la versione guasta come pre-release senza cancellarla, poi correggi e collauda una nuova beta.

## Avvisi di pubblicazione

Inizia il messaggio all’utente direttamente con questo riquadro, senza preambolo.

```text
██████████████████████████████████████████████
██                                          ██
██   ★  NUOVA BETA DA PROVARE: 1.8.0-beta.N ★   ██
██                                          ██
██████████████████████████████████████████████
```

Subito sotto, usa righe brevi con queste sezioni.

- **COSA C'È DI NUOVO** — Da 3 a 5 punti in italiano semplice.
- **COME INSTALLARLA** — Sul PC usa l’avviso di aggiornamento di MyCinema oppure il link all’installer. Sul telefono usa il link all’APK. Includi i link completi verificati della release e dei due allegati.
- **COSA PROVARE** — Al massimo 5 passi numerati, concreti e con risultato atteso, per PC, telefono e TV.
- **PRIMA** — «fai il backup da MyCinema». Questo promemoria precede l’installazione e si aggiunge al backup obbligatorio prima della pubblicazione.

Invia anche una sola notifica al telefono tramite l’argomento ntfy già configurato in MyCinema per l’invio dei link, usando lo stesso sistema di `a_telefono_link` (implementato in `core/ui_web_pagine.py` per la UI web). Dal PC di pubblicazione usa `core.notifiche_tel.avvisa_beta(versione, novita, da_provare=True)` una sola volta, dopo aver verificato la release. Usa esclusivamente una sintesi delle novità pubbliche. Non chiamarla all’avvio dei client. Usa il titolo «Nuova beta MyCinema 1.8.0-beta.N», le novità in una sola riga e il link alla release, con priorità alta. Non inserire mai PIN, chiavi o password. Non esporre l’argomento né leggere o modificare direttamente la configurazione personale. Se l’argomento non è configurato, l’invio non è disponibile o fallisce, dichiaralo chiaramente nel messaggio e prosegui senza bloccare il lavoro. Non dichiarare la consegna senza conferma.

Per le versioni interne usa una riga normale e non inviare ntfy. Per le RC usa «NUOVA RC DA PROVARE» nel riquadro e «Nuova RC MyCinema» nella notifica.
