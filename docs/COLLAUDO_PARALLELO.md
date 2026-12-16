# Collaudo sperimentale parallelo

Base: 12f68c1b3f1fe61bc96f53d00536d8f901a70091. Ramo isolato, nessuna modifica al prodotto o ai workflow di pubblicazione.

## Intervento

- La selezione delle prove è centralizzata nel job piano; i criteri originali sono conservati. Il confronto Git fallito interrompe la selezione.
- Il job windows esegue ancora tutti i controlli unitari, tecnici, generali e sui dati. I job web e giro eseguono in parallelo i controlli grafici originali su runner Windows distinti, con la stessa preparazione dello schermo quando richiesta.
- Ogni gruppo mantiene il controllo degli esiti; un fallimento rende rosso il workflow. Le parti degli artefatti vengono ricomposte in risultati-prove, come in precedenza. Non cambiano i job installer e Android né i vincoli di pubblicazione.

## Misure

Baseline osservata: run 49898176324 (15m24s complessivi, Edge 8m47s, giro 2m, installer 5m44s). Prima misura attesa: durata circa quella del gruppo più lento, più avvio e raccolta artefatti. Non è un risultato misurato; il costo totale dei runner può aumentare. La suite sul ramo sperimentale non costruisce i pacchetti di release per la restrizione preesistente sul ramo hardening.

Confrontare tempi, nomi dei controlli, esiti, screenshot e artefatti; verificare anche un fallimento intenzionale su un ramo di prova prima dell'integrazione. Non integrare mentre Codex lavora sulla beta.13. La suite completa sul ramo hardening dopo integrazione rimane obbligatoria.

## Seconda fase: suddivisione delle prove Edge

Il primo run 49917613199 è fallito su chiusura WebView2 (9m36s); il retry del solo web è verde (11m16s da inizio job web a raccolta). Baseline beta.13 49915585443: 17m08s. Non è ancora dimostrato un dimezzamento verde in un solo run. Le catture, DOM e finestra reale sono separate dalle misure 390 e 412, con runner isolati. La modalità manuale senza variabile mantiene tutti i controlli originari; 412 solo in collaudo completo. I rapporti separati restano disponibili e il rapporto storico viene ricostruito verificando numero di misure e screenshot, mutazione e finestra. Fallimenti delle parti non vengono ignorati. Il costo dei runner può aumentare. Nessuna modifica al prodotto o pubblicazione. Verificare nuovo run completo e successivamente suite hardening con installer/APK prima di considerare raggiunto l'obiettivo.
